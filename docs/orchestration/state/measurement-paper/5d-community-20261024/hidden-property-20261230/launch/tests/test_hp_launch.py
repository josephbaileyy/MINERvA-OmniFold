#!/usr/bin/env python3
"""Tests of the hidden-property job's login step, fetch and unpacking. Local: no NERSC, no real input, no count.

    python3 -B tests/test_hp_launch.py [-v]     (LOOP_REPO and LOOP_PYPATH as in the loop tests' launch/tests/test_loop_launch.py, whose stand-ins it uses)

The login step runs for real on a made-up scratch, against a made-up repository that holds the real files of commit C. The look at the inputs and the
program's tests are answered by a stand-in, except where a test says otherwise. Then the real job script starts from the clone. HP_REAL names test files
that run for real in one test, for example HP_REAL="test_hp_cost test_hp_count test_hp_sim test_hp_gen test_hp_job" (about a minute more).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PKG), str(PKG.parents[1] / "loop-tests-20261224/launch/tests")]
import mk_hp as MK  # noqa: E402
import test_loop_launch as TL  # noqa: E402

REPO, GIT, PS, VERS = TL.REPO, TL.GIT, TL.PS, TL.VERS
HP = "nd-unfolding/hidden_property"
GOOD = "hidden-20270108T080000Z"
KIB, FILES = 4194304, 400  # what the login step asks for
GEN = MK.generate(REPO)
SUBMIT = GEN["submit_remote.sh"].decode()
TL.TESTS = TESTS = dict(x.split(":") for x in re.search(r"\nfor t in (.*); do\n", SUBMIT).group(1).split())  # the stand-in for python3 answers with these
JOB = "log-hidden_count"
NAMES = ("sim", "genie_cv", "genie_mec", "nuwro", "gibuu")


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Base(TL.Base):
    @classmethod
    def setUpClass(cls):
        """As there, with this package's files, and a branch main as the clone at NERSC sees it."""
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.repo = cls.base / "repo"
        cls.repo.mkdir()
        tar = subprocess.run([GIT, "-C", REPO, "archive", MK.C, "--", *(PKG / "files.txt").read_text().split()], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(cls.repo)], input=tar, check=True)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        cls.git("init", "-q", "-b", "main")
        cls.git("add", "-A")
        cls.commit()
        cls.fake_c = cls.git("rev-parse", "HEAD")
        cls.gen = {"submit_remote.sh": SUBMIT.encode()}

    @classmethod
    def git(cls, *a):
        return subprocess.run([GIT, "-C", str(cls.repo), *a], capture_output=True, text=True, check=True).stdout.strip()

    @classmethod
    def commit(cls):
        cls.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--allow-empty")

    def setUp(self):
        super().setUp()
        py = self.d / "bin/python3"
        py.write_text(py.read_text().replace("\n", '\ncase "$*" in *"hp_inputs.py --look"*) echo "$*" >> "$T/asked-look"; [ -n "${LOOK_REAL:-}" ] || exit "${LOOK:-0}" ;; esac\n', 1))

    def script(self, *edits):
        return TL.subst(SUBMIT, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                        (f"\nC={MK.C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), *edits)

    def submit(self, src=None, *a, **env):
        return self.sh(src or self.script(), *(a or ("submit",)), **{"JN": "hidden_count", "TLIM": "01:30:00", "KIB": str(TL.MAX_KIB - KIB), **env})


class Submit(Base):
    def clear(self):
        for x in self.ps.glob("hidden-*"):
            shutil.rmtree(x)
        for x in ("calls", "asked", "paths"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, src=None, keep=False, made=None, **env):
        if not keep:
            self.clear()
        r = self.submit(src, **env)
        self.stopped(r, why, cancelled)
        if made is not None:
            self.assertEqual(bool(list(self.ps.glob("hidden-*"))), made)
        return r

    def test_a_good_submit_then_the_job_script(self):
        """The job script takes the pin, name and fence, and stops at the missing conda with STOP and no table."""
        r = self.submit(SQ="1 other_job RUNNING\n2 smooth_first RUNNING\n", OMP_NUM_THREADS="7", REAL=os.environ.get("HP_REAL", ""))
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        for t, n in TESTS.items():
            self.assertRegex(r.stdout, rf"TEST {t} rc=0 seconds=\d+: Ran {n} tests in \S+ OK\n")
        pw, = self.ps.glob("hidden-*")
        w, out = pw / "code", pw / "run"
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "--no-requeue", "--licenses=scratch,cfs", "-q regular", "-t 01:30:00", "-J hidden_count", f"--chdir {pw} "):
            self.assertIn(x, c[0])
        self.assertTrue(c[0].endswith(f" {w}/{HP}/sbatch_hp.sh {w} {self.fake_c} {out}"), c[0])
        self.assertIn(f"777|hidden_count|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertEqual((self.d / "asked-look").read_text(), f"-B {HP}/hp_inputs.py --look\n")
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        self.assertEqual([str(x.relative_to(out)) for x in out.rglob("*")], ["fence.txt"])
        n = sum(1 for _ in pw.rglob("*")) + 1 + 5 + 2 + 20  # five tables, two folders, the logs
        print(f"\nfiles and folders: about {n} at the end", file=sys.stderr)
        self.assertLess(n, FILES)
        (self.d / "bin/squeue").write_text('#!/bin/bash\nprintf "%s\\n" "hidden_count|RUNNING|777" "${SQ:-}"\n')
        job = TL.subst((w / HP / "sbatch_hp.sh").read_text(), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        env = {"SLURM_JOB_ID": "777", "SLURM_JOB_NAME": "hidden_count", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in ("met_main", "cov2d_x"):
            j = self.sh(job, str(w), self.fake_c, str(out), SQ=f"{name}|PENDING|5", **env)
            self.assertEqual((j.returncode, "refusing: fenced jobs" in j.stderr), (2, True), j.stderr)
        j = self.sh(job, str(w), self.fake_c, str(out), **env)
        self.assertEqual(j.returncode, 3, j.stdout + j.stderr)
        self.assertIn("no conda environment", j.stdout)
        self.assertEqual({x.name for x in (out / JOB).iterdir()}, {"STOP", "SHA256SUMS", "inputs.log", "memory.log"})
        self.assertEqual((list((out / "tables").iterdir()), list(self.shm.iterdir())), ([], []))
        (self.d / "calls").unlink()
        self.stops("this test's job has already started", keep=True)

    def test_the_queue_and_the_room(self):
        for name in ("met_main", "cov2d_x", "hidden_count"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n", made=False)
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n", made=False)
        self.stops("iris: 1.5 node-h is above half", USED="10097.5", made=False)
        self.stops("with this run, scratch would be above", FILES=str(TL.MAX_FILES - FILES + 1), made=False)
        self.stops("with this run, scratch would be above", KIB=str(TL.MAX_KIB - KIB + 1), made=False)
        self.stops("fenced jobs are queued or running: 6 met_main", SQ2="6 met_main PENDING\n", made=True)  # it came during the tests

    def test_the_inputs(self):
        self.stops("an input file is missing", LOOK="2", made=True)
        r = self.stops("an input file is missing", LOOK_REAL="1", made=True)  # the real program: none of the files is here
        self.assertIn("refusing: Refused: sim/event.npz: no file\n", r.stdout)

    def test_the_tests_the_environment_and_the_code(self):
        every = f"not passed: {' '.join(TESTS)}; nothing was submitted"
        self.stops(every, TRC="1", TOUT="FAILED (failures=1)")
        self.stops(every, NTEST="1")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("the environment is not version 2's central's", src=TL.subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')))
        self.stops("code.sha256 is ", src=self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"))
        self.stops("the job script's limit is not 01:00:00", src=TL.subst(self.script(), ("\nTL=01:30:00; ", "\nTL=01:00:00; ")))
        self.git("checkout", "-q", "-b", "side")
        try:
            self.commit()
            c = self.git("rev-parse", "HEAD")
            self.git("checkout", "-q", "main")
            self.stops(f"{c} is not on main", src=self.script().replace(self.fake_c, c))
        finally:
            self.git("checkout", "-q", "main")
            self.git("branch", "-D", "side")

    def test_the_submission_and_the_arguments(self):
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n hidden_count", SBRC="1", SBOUT=x)
        self.stops("job 777 does not show TimeLimit=01:30:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.clear()
        for a in ((), ("submit", "x"), ("submit", GOOD), ("fetch",)):
            r = self.sh(self.script(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        self.assertEqual(list(self.ps.glob("hidden-*")), [])

    def test_the_constants_and_the_generated_files(self):
        self.assertEqual({t: int(n) for t, n in TESTS.items()},
                         {f.stem: len(re.findall(r"^    def test_", f.read_text(), re.M)) for f in (self.repo / HP).glob("test_*.py")})
        for n, b in GEN.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        self.assertIn(f"\nSL_SHA={sha(GEN['submit_remote.sh'])}\n", GEN["connect_hp.sh"].decode())
        self.assertIn(f"\nSR_SHA={sha((PKG / 'fetch_remote.sh').read_bytes())}\n", GEN["connect_hp_fetch.sh"].decode())
        for n in ("submit_remote.sh", "connect_hp.sh", "connect_hp_fetch.sh"):
            code = re.sub(r"(^|\s)#.*", "", GEN[n].decode(), flags=re.M)
            self.assertIsNone(re.search(r"smooth|sf_|loop|LOOP|PWN(?!\" =~ \^hidden)(?=.*submit)", code), n)


class Fetch(Base):
    def setUp(self):
        super().setUp()
        self.n = 0
        self.pw = self.ps / GOOD
        self.run_ = self.pw / "run"
        (self.pw / "code").mkdir(parents=True)
        self.put = {f"tables/{n}.npz": f"SECRET {n}\n".encode() for n in NAMES}
        self.listed()
        self.put[f"{JOB}/DONE"] = b"job=777\n"
        for n, b in self.put.items():
            self.write(f"run/{n}", b)
        for n, b in (("job.jobid", b"777\n"), ("sent.sha256", b"0  fence.txt\n"), ("logs/job-777.out", b"[hp] out\n== TAR\nOK a line of the job\n"), ("logs/job-777.err", b""),
                     (f"run/{JOB}/sim.log", b"written; controls pass\n"), (f"run/{JOB}/memory.log", b"12:00 MemAvailable: 400 GB\n")):
            self.write(n, b)

    def listed(self):
        """The job's list, as sbatch_hp.sh writes it."""
        self.put[f"{JOB}/SHA256SUMS"] = "".join(f"{sha(b)}  {n}\n" for n, b in self.put.items() if n.startswith("tables/")).encode()
        self.write(f"run/{JOB}/SHA256SUMS", self.put[f"{JOB}/SHA256SUMS"])

    def write(self, name, b):
        f = self.pw / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)

    def fetch(self, *a, edits=()):
        t = TL.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"), *edits)
        self.n += 1
        out = self.d / f"out{self.n}"
        out.mkdir()
        r = subprocess.run(["bash", "-s", *(a or ("fetch", GOOD))], input=t.encode(), capture_output=True, timeout=120,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        for n, b in (("s.out", r.stdout), ("s.err", r.stderr), ("s-rc.txt", f"{r.returncode}\n".encode())):
            (out / n).write_bytes(b)
        return out, r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, out, pw=GOOD):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_hp.py"), str(out), pw], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def nothing(self, why, **kw):
        out, rc, tar, log = self.fetch(**kw)
        self.assertEqual((rc, tar), (3, b""), log[-1500:])
        self.assertIn(f"FETCH-ERROR {why}", log)
        self.assertEqual(self.unpack(out)[0], 2)
        self.assertFalse((out / "files").exists())

    def comes_home(self):
        out, rc, tar, log = self.fetch()
        self.assertEqual(rc, 0, log[-1500:])
        rc, said = self.unpack(out)
        self.assertEqual(rc, 0, said[-1500:])
        new = out / "files" / GOOD / "run"
        self.assertEqual({str(f.relative_to(new)): f.read_bytes() for f in new.rglob("*") if f.is_file()}, self.put)
        self.assertEqual({f.stat().st_mode & 0o777 for f in new.rglob("*") if f.is_file()}, {0o400})
        return out, tar, log, said

    def test_it_comes_home(self):
        before = {f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}
        for f, m in before.items():
            os.utime(f, ns=(10**18, m))
        out, tar, log, said = self.comes_home()
        self.assertEqual({f.stat().st_atime_ns for f in before if f.suffix == ".npz"}, {10**18})
        self.assertEqual({f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}, before)
        self.assertNotIn("SECRET", log + said)
        self.assertRegex(said, r"\nPASS 7 files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 [0-9a-f]{64}\n\Z")
        self.assertNotRegex(said, r"\| OK [0-9a-f]{64} ")
        for x in ("| [hp] out\n", "| OK a line of the job\n", "| written; controls pass\n", "| 12:00 MemAvailable: 400 GB\n", f"| == ABSENT run/{JOB}/STOP\n"):
            self.assertIn(x, said)
        self.assertEqual(self.unpack(out)[0], 2)  # only once

    def test_a_job_that_stopped_comes_home_too(self):
        for gone in (("nuwro",), NAMES):
            for n in gone:
                self.put.pop(f"tables/{n}.npz", None)
                (self.run_ / f"tables/{n}.npz").unlink(missing_ok=True)
            self.put.pop(f"{JOB}/DONE", None)
            (self.run_ / JOB / "DONE").unlink(missing_ok=True)
            self.put[f"{JOB}/STOP"] = b"job=777 rc=1\n"
            self.write(f"run/{JOB}/STOP", self.put[f"{JOB}/STOP"])
            self.listed()
            self.comes_home()

    def test_a_job_without_an_end_sends_its_logs_only(self):
        (self.run_ / JOB / "DONE").unlink()
        out, rc, tar, log = self.fetch()
        self.assertEqual((rc, tar), (5, b""), log[-800:])
        rc, said = self.unpack(out)
        self.assertEqual((rc, said.splitlines()[-1]), (5, "LOGS ONLY: the job has neither DONE nor STOP, no table came home"))
        self.assertNotIn("SECRET", said)
        shutil.rmtree(self.run_)  # it never started
        self.assertEqual(self.fetch()[1:3], (5, b""))

    def test_anything_else_sends_nothing(self):
        self.write(f"run/{JOB}/STOP", b"x\n")
        self.nothing("DONE beside STOP")
        (self.run_ / JOB / "STOP").unlink()
        f = self.run_ / "tables/nuwro.npz"
        f.write_bytes(b"changed\n")
        self.nothing("tables/nuwro.npz: sha256 ")
        f.unlink()
        self.nothing("tables/ does not hold exactly the listed files")
        self.write("elsewhere", self.put["tables/nuwro.npz"])
        f.symlink_to(self.pw / "elsewhere")
        self.nothing("tables/nuwro.npz: not a regular file")
        f.unlink()
        f.write_bytes(self.put["tables/nuwro.npz"])
        self.write("run/tables/more.npz", b"x")
        self.nothing("tables/ does not hold exactly the listed files")
        (self.run_ / "tables/more.npz").unlink()
        text = self.put[f"{JOB}/SHA256SUMS"].decode()
        row = text.splitlines(keepends=True)[0]
        for new in (text + row, text.replace("tables/", "tables/../", 1), text.replace("  ", " ", 1), text + "x\n", text.replace("nuwro", "other")):
            self.write(f"run/{JOB}/SHA256SUMS", new.encode())
            self.nothing("SHA256SUMS: a bad row, or a name twice")
        self.write(f"run/{JOB}/SHA256SUMS", text.replace(row, "").encode())
        self.nothing("the job's list names 4 files, not 5")
        self.write(f"run/{JOB}/SHA256SUMS", text.encode())
        self.nothing("the total is over 10 bytes", edits=[("\nLIMIT=800000000\n", "\nLIMIT=10\n")])
        (self.run_ / "tables").rename(self.run_ / "t")
        (self.run_ / "tables").symlink_to("t")
        self.nothing(f"{self.run_}/tables: a link")
        (self.run_ / "tables").unlink()
        (self.run_ / "t").rename(self.run_ / "tables")
        self.comes_home()

    def test_usage_and_no_writing_command(self):
        for a in (("fetch",), ("fetch", "hidden-x"), ("fetch", GOOD, "x"), ("submit", GOOD), ("fetch", "hidden-20270109T080000Z")):
            out, rc, tar, log = self.fetch(*a)
            self.assertEqual((rc, tar), (2, b""))
        code = re.sub(r"(^|\s)#.*", "", (PKG / "fetch_remote.sh").read_text(), flags=re.M)
        self.assertNotRegex(code, r"\b(rm|mv|cp|mkdir|touch|tee|sbatch|scancel|srun|chmod|ln|git|python3?)\b")
        self.assertEqual(set(re.findall(r">[^\s;|)]*", re.sub(r'"[^"]*"|\'[^\']*\'', '""', code))), {">&1", ">&2", ">&3"})

    def test_unpack_refuses_anything_else(self):
        good, rc, tar, log = self.fetch()
        self.assertEqual(rc, 0)

        def refused(why, tar=tar, log=log, rc="0\n"):
            self.n += 1
            out = self.d / f"out{self.n}"
            out.mkdir()
            for n, b in (("s.out", tar), ("s.err", log.encode()), ("s-rc.txt", rc.encode())):
                (out / n).write_bytes(b)
            got = self.unpack(out)
            self.assertEqual(got[0], 2, got[1][-500:])
            self.assertIn(why, got[1].splitlines()[-1])
            self.assertFalse((out / "files").exists())

        def remade(change):
            src, new = self.d / "x.tar", self.d / "y.tar"
            src.write_bytes(tar)
            with tarfile.open(src) as a, tarfile.open(new, "w", format=tarfile.USTAR_FORMAT) as b:
                for i, m in enumerate(a):
                    (change if i == 3 else lambda m, fh, b: b.addfile(m, fh))(m, a.extractfile(m), b)
            return new.read_bytes()

        def link(m, fh, b):
            m.type, m.linkname, m.size = tarfile.SYMTYPE, "/etc/passwd", 0
            b.addfile(m)

        def twice(m, fh, b):
            b.addfile(m, fh)
            fh.seek(0)
            b.addfile(m, fh)

        def renamed(m, fh, b):
            m.name = "../../x"
            b.addfile(m, fh)
        head, rows = log.rsplit("\n== TAR\n", 1)
        refused("did not end well (rc 3)", rc="3\n")
        refused("did not end well (rc 5)", rc="5\n")
        refused("the log has no list of files", log=head.replace("== TAR", "") + "\n")
        refused("a bad line in the log's list", log=log.replace(" rc=0\n", " rc=3\n"))
        refused("a bad line in the log's list", log=head + "\n== TAR\n" + rows.replace("OK ", "OK x", 1))
        refused("not a plain file, or twice", tar=remade(link))
        refused("not a plain file, or twice", tar=remade(twice))
        refused("does not hold the listed files", tar=remade(renamed))
        refused("not the bytes that were read", tar=tar.replace(b"SECRET nuwro", b"SECRET NUWRO"))
        for x in (tar.rstrip(b"\0") + b"\0" * 512, tar + b"junk" * 1000, tar + tar):
            refused("the tar does not end as it should", tar=x)
        refused("a bad name", log=re.sub(r"(OK \S+ \d+ )tables/", r"\1tables/../", log, count=1))
        a, b = b"SECRET nuwro\n", b"SECREX nuwro\n"
        refused("a file is not the one that the job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        self.assertEqual(self.unpack(good, "smooth-20270108T080000Z")[0], 2)


@unittest.skipUnless(sys.platform == "linux", "the stand-ins are for the fleet's launcher")
class Launchers(TL.Launchers):
    CALLS = {"connect_hp.sh": [(("submit",), "submit_remote.sh", "submit", 60)],
             "connect_hp_fetch.sh": [(("fetch", GOOD), "fetch_remote.sh", f"fetch {GOOD}", 10)]}

    def setUp(self):
        super().setUp()
        for x in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / x, self.q / x)
        (self.d / "bin/df").write_text(f'#!/bin/bash\n[ "$*" = "-P -k {self.d}" ] || exit 1\necho head\necho "x 1 1 $(cat {self.d}/free) 1% /"\n')
        (self.d / "bin/df").chmod(0o755)
        (self.d / "free").write_text("19531250\n")
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{self.out}\n")

    def launcher(self, name):
        with mock.patch.object(TL, "PKG", PKG):
            con = super().launcher(name)
        if name == "connect_hp_fetch.sh":
            t, n = re.subn(r"\nCLOSED=/\S+\n", f"\nCLOSED={self.d}/closed.tsv\n", con.read_text())
            self.assertEqual(n, 1)
            con.write_text(t)
        return con

    def test_what_each_sends(self):
        with mock.patch.object(TL, "PKG", PKG):
            super().test_what_each_sends()

    def test_what_each_refuses(self):
        for name, ((a, *_),) in self.CALLS.items():
            con = self.launcher(name)
            bad = [(*a, "x", "y"), (*a, "x"), ("results", *a[1:]), ()] + ([("fetch",), ("fetch", f"{GOOD}; ls"), ("fetch", "smooth-20270108T080000Z")] if len(a) > 1 else [("submit", GOOD)])
            for why, kw, b in [("the token is not a cov2d ack token", {"token": "NO-TOKEN"}, a), ("no held cov2d window", {"token": "ACK-COV2D-OTHER"}, a)] + [("", {}, b) for b in bad]:
                r = self.call(con, *b, **kw)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"REFUSED: {why}" if why else "REFUSED: ", r.stdout)
                self.assertTrue(why or "usage" in r.stdout or "not a hidden PW name" in r.stdout, r.stdout)
            (self.d / "stop").touch()
            self.assertIn(f"REFUSED: {self.d}/stop exists", self.call(con, *a).stdout)
            (self.d / "stop").unlink()
        (self.d / "free").write_text("19531249")
        self.assertIn("REFUSED: [19531249] KiB free at home", self.call(con, *a).stdout)
        (self.d / "free").write_text("19531250")
        (self.d / "closed.tsv").write_text(f"must\t{self.out}-2\n")
        self.assertIn(f"REFUSED: {self.out} is not on the closed list", self.call(con, *a).stdout)
        self.assertFalse((self.d / "connects").exists() or self.out.exists())
        real = (PKG / "connect_hp_fetch.sh").read_text()
        for x in ("OUTROOT=/home/agent/ibu-chi-data/hidden-closed", "CLOSED=/home/agent/director-tools/hub/codex-closed.tsv"):
            self.assertEqual(real.count(f"\n{x}\n"), 1, x)


if __name__ == "__main__":
    unittest.main(verbosity=1)
