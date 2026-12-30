#!/usr/bin/env python3
"""Tests of the smooth fits' login step, fetch and unpacking. Local: no NERSC, no real input, no fit.

    python3 -B tests/test_sf_launch.py [-v]     (LOOP_REPO and LOOP_PYPATH as in the loop tests' launch/tests/test_loop_launch.py, whose stand-ins it uses)

The login step runs for real on a made-up scratch, against a made-up repository that holds the real files of commit C. The program's preflight and its
tests are answered by a stand-in, except where a test says otherwise. Then the real job script starts from the clone. SF_REAL names test files that
run for real in one test, for example SF_REAL="test_smooth_fits test_sf_probe test_sf_read" (about ten seconds more).
"""
import contextlib
import hashlib
import io
import json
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
import mk_sf as MK  # noqa: E402
import test_loop_launch as TL  # noqa: E402

REPO, GIT, PS, VERS = TL.REPO, TL.GIT, TL.PS, TL.VERS
SF = "nd-unfolding/smooth_fits"
LOOP, GOOD = "loop139-20261230T080000Z", "smooth-20270108T080000Z"
KIB, FILES = 26214400, 600  # what the login step asks for
GEN = MK.generate(REPO)
SUBMIT = GEN["submit_remote.sh"].decode()
TL.TESTS = TESTS = dict(x.split(":") for x in re.search(r"\nfor t in (.*); do\n", SUBMIT).group(1).split())  # the stand-in for python3 answers with these
JOB = "log-smooth_first"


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
        py.write_text(py.read_text().replace("\n", '\ncase "$*" in *"sf_probe.py preflight"*) echo "$*" >> "$T/asked-preflight"; [ -n "${PRE_REAL:-}" ] || exit "${PRE:-0}" ;; esac\n', 1))
        self.loop = self.ps / LOOP / "run"
        for j in ("first", "trees", "nets"):
            (self.loop / f"log-{j}").mkdir(parents=True)
            (self.loop / f"log-{j}/DONE").write_text("{}\n")

    def script(self, *edits):
        return TL.subst(SUBMIT, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                        (f"\nC={MK.C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), *edits)

    def submit(self, src=None, **env):
        return self.sh(src or self.script(), "submit", LOOP, **{"JN": "smooth_first", "TLIM": "02:00:00", "KIB": str(TL.MAX_KIB - KIB), **env})


class Submit(Base):
    def clear(self):
        for x in self.ps.glob("smooth-*"):
            shutil.rmtree(x)
        for x in ("calls", "asked", "paths"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, src=None, keep=False, made=None, **env):
        if not keep:
            self.clear()
        r = self.submit(src, **env)
        self.stopped(r, why, cancelled)
        if made is not None:
            self.assertEqual(bool(list(self.ps.glob("smooth-*"))), made)
        return r

    def test_a_good_submit_then_the_job_script(self):
        """The job script takes the pin, name, limit and fence, starts the queue, and stops at the made-up loop folder with STOP and no run."""
        before = {f: f.read_bytes() for f in self.loop.rglob("*") if f.is_file()}
        r = self.submit(SQ="1 other_job RUNNING\n", OMP_NUM_THREADS="7", REAL=os.environ.get("SF_REAL", ""))
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        for t, n in TESTS.items():
            self.assertRegex(r.stdout, rf"TEST {t} rc=0 seconds=\d+: Ran {n} tests in \S+ OK\n")
        pw, = self.ps.glob("smooth-*")
        w, out = pw / "code", pw / "run"
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "--no-requeue", "-q regular", "-t 02:00:00", "-J smooth_first", f"--chdir {pw} ",
                  f"{w}/{SF}/sbatch_sf.sh {w} {self.fake_c} {out} {self.loop}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|smooth_first|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertEqual((self.d / "asked-preflight").read_text(), f"-B {SF}/sf_probe.py preflight --inputs {self.loop}\n")
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw}\n")
        self.assertEqual([str(x.relative_to(out)) for x in out.rglob("*")], ["fence.txt"])
        (self.d / "bin/squeue").write_text('#!/bin/bash\ncase "${@: -1}" in %l) echo 2:00:00 ;; %S) date +%FT%T ;; *) printf "%s\\n" "smooth_first|RUNNING|777" "${SQ:-}" ;; esac\n')
        job, env = (w / SF / "sbatch_sf.sh").read_text(), {"SLURM_JOB_ID": "777", "SLURM_JOB_NAME": "smooth_first", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in ("met_main", "cov2d_x"):
            j = self.sh(job, str(w), self.fake_c, str(out), str(self.loop), SQ=f"{name}|PENDING|5", **env)
            self.assertEqual((j.returncode, "refusing: fenced jobs" in j.stderr), (2, True), j.stderr)
        j = self.sh(job, str(w), self.fake_c, str(out), str(self.loop), **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertEqual((out / "job.log").read_text(), '{"control": "reference D", "pass": false}\n', j.stderr)
        self.assertEqual({x.name for x in (out / JOB).iterdir()}, {"STOP", "SHA256SUMS"})
        self.assertFalse((out / "status").exists())
        self.assertEqual({f: f.read_bytes() for f in self.loop.rglob("*") if f.is_file()}, before)
        n = sum(1 for _ in pw.rglob("*")) + 1 + 23 + 4 * 14 + 12  # 23 products and audit files; three marks and a temporary file each; records and lists
        print(f"\nfiles and folders: at most {n} at the end", file=sys.stderr)
        self.assertLess(n, FILES)
        (self.d / "calls").unlink()
        self.stops("this test's job has already started", keep=True)

    def test_the_queue_and_the_room(self):
        for name in ("met_main", "cov2d_x", "loop_trees", "smooth_first"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n", made=False)
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n", made=False)
        self.stops("iris: 2.0 node-h is above half", USED="10096.5", made=False)
        self.stops("with this run, scratch would be above", FILES=str(TL.MAX_FILES - FILES + 1), made=False)
        self.stops("with this run, scratch would be above", KIB=str(TL.MAX_KIB - KIB + 1), made=False)
        self.stops("fenced jobs are queued or running: 6 loop_nets", SQ2="6 loop_nets PENDING\n", made=True)  # it came during the tests

    def test_the_loop_tests_folder(self):
        for job in ("first", "trees", "nets"):
            for mark in ("STOP", "FAILED"):
                (self.loop / f"log-{job}/{mark}").write_text("x\n")
                self.stops(f"loop_{job} has not ended cleanly in {self.loop}", made=False)
                (self.loop / f"log-{job}/{mark}").unlink()
            (self.loop / f"log-{job}/DONE").unlink()
            self.stops(f"loop_{job} has not ended cleanly in {self.loop}", made=False)
            (self.loop / f"log-{job}/DONE").write_text("{}\n")
        self.stops("the preflight", PRE="2", made=True)
        r = self.stops("the preflight", PRE_REAL="1", made=True)  # the real one, at a folder without products
        self.assertRegex(r.stdout, r"\npreflight: \w+: ")

    def test_the_tests_the_environment_and_the_code(self):
        every = f"not passed: {' '.join(TESTS)}; nothing was submitted"
        self.stops(every, TRC="1", TOUT="FAILED (failures=1)")
        self.stops(every, NTEST="1")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("the environment is not version 2's central's", src=TL.subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')))
        self.stops("code.sha256 is ", src=self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"))
        self.stops("the job script's limit is not 01:00:00", src=TL.subst(self.script(), ("\nTL=02:00:00; ", "\nTL=01:00:00; ")))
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
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n smooth_first", SBRC="1", SBOUT=x)
        self.stops("job 777 does not show TimeLimit=02:00:00", cancelled="scancel 777", TLIM="01:00:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.clear()
        for a in ((), ("submit",), ("submit", "loop139-x"), ("submit", GOOD), ("submit", LOOP, "x"), ("fetch", LOOP)):
            r = self.sh(self.script(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        self.assertEqual(list(self.ps.glob("smooth-*")), [])

    def test_the_constants_and_the_generated_files(self):
        self.assertEqual({t: int(n) for t, n in TESTS.items()},
                         {f.stem: len(re.findall(r"^    def test_", f.read_text(), re.M)) for f in (self.repo / SF).glob("test_*.py")})
        for n, b in GEN.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        self.assertIn(f"\nSL_SHA={sha(GEN['submit_remote.sh'])}\n", GEN["connect_sf.sh"].decode())
        self.assertIn(f"\nSR_SHA={sha((PKG / 'fetch_remote.sh').read_bytes())}\n", GEN["connect_sf_fetch.sh"].decode())
        for n in ("submit_remote.sh", "connect_sf.sh", "connect_sf_fetch.sh"):
            code = re.sub(r"(^|\s)#.*", "", GEN[n].decode(), flags=re.M)
            self.assertIsNone(re.search(r"loopw|w_first_fit|wf_|loop_w\b", code), n)


class Fetch(Base):
    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(self.repo / SF))
        import sf_design as D
        import sf_read as SR
        self.D, self.SR, self.n = D, SR, 0
        self.pw = self.ps / GOOD
        self.run_ = self.pw / "run"
        (self.pw / "code").mkdir(parents=True)
        names = [n for n in D.QUEUE if n != D.TOY]
        self.audits = [f"products/{r.name}.audit.npz" for r in D.RUNS if r != D.TREES]
        self.put = {n: f"SECRET {n}\n".encode() for n in (*(f"products/{n}.npz" for n in names), "made-up.json", "controls.json", *(f"status/{n}.json" for n in D.QUEUE),
                                                          *(sorted(SR.RECORDS - {"controls.json", *(f"status/{n}.json" for n in D.QUEUE)})))}
        for n in self.audits:
            self.write(f"run/{n}", f"SECRET {n}\n".encode())
        self.listed()
        self.put |= {"job.log": b'{"control": "inputs", "pass": true}\n', f"{JOB}/DONE": b"job=777\n", f"{JOB}/gradients.log": b"152 gradients\n", "gradients.json": b"SECRET g\n"}
        for n, b in self.put.items():
            self.write(f"run/{n}", b)
        self.write(f"run/status/{names[0]}.started", b"")
        for n, b in (("job.jobid", b"777\n"), ("sent.sha256", b"0  fence.txt\n"), ("logs/job-777.out", b"[sf] out\n== TAR\nOK a line of the job\n"), ("logs/job-777.err", b"")):
            self.write(n, b)
        self.some = f"products/{names[3]}.npz"

    def listed(self):
        """The job's list, as sbatch_sf.sh writes it."""
        rows = {n: sha(b) for n, b in self.put.items() if n.endswith((".npz", ".json")) and n != "gradients.json"}
        rows |= {n: sha((self.run_ / n).read_bytes()) for n in self.audits if (self.run_ / n).exists()}
        self.put[f"{JOB}/SHA256SUMS"] = "".join(f"{s}  {n}\n" for n, s in rows.items()).encode()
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
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_sf.py"), str(out), pw], capture_output=True, text=True)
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
        return out, tar, log, said

    def reading(self, copy, rc):
        """sf_read.py's own main on what came home, to its end: a crash after reading.json would cost the one reading."""
        self.assertEqual({str(f.relative_to(copy)) for f in copy.rglob("*") if f.is_file() and f.stat().st_mode & 0o222}, {"job.log"})
        out, said = copy.parent / "reading", io.StringIO()
        args = [x for n in ("reference", "reference-read", "uncertainty", "gradients") for x in (f"--{n}", str(copy / "absent"))]
        with contextlib.redirect_stdout(said):
            self.assertEqual(self.SR.main(["--run-dir", str(copy), "--out", str(out), *args]), rc)
        self.assertEqual(said.getvalue(), (out / "result.txt").read_text())
        self.assertEqual(json.loads((copy / "reading.json").read_text()), {"out": str(out)})
        return json.loads((out / "result.json").read_text())

    def test_it_comes_home_without_the_audit_files_and_the_reader_takes_the_copy(self):
        before = {f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}
        for f, m in before.items():
            os.utime(f, ns=(10**18, m))
        out, tar, log, said = self.comes_home()
        self.assertEqual({f.stat().st_atime_ns for f in before if f.suffix == ".npz"}, {10**18})
        self.assertEqual({f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}, before)
        self.assertNotIn("SECRET", log + said)
        self.assertNotIn(b"audit.npz\n", tar.split(b"SHA256SUMS")[0])
        self.assertEqual(len(re.findall(r"\nSTAYS \d+ products/sf_\w+\.audit\.npz", log)), 10)
        self.assertRegex(said, r"\nPASS 36 files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 [0-9a-f]{64}\n\Z")
        self.assertNotRegex(said, r"\| OK [0-9a-f]{64} ")
        for x in ("| [sf] out\n", "| OK a line of the job\n", "| 152 gradients\n", '| {"control": "inputs", "pass": true}\n', f"| == ABSENT run/{JOB}/STOP\n"):
            self.assertIn(x, said)
        copy = out / "files" / GOOD / "run"
        self.assertEqual(len(self.SR.check_copy(copy)), 41)  # sf_read.py's own check of a copy, on what came home
        self.assertEqual(self.unpack(out)[0], 2)  # only once

        def read(root, *_):  # made-up products have no numbers to read; everything after them is the real program
            self.SR.check_copy(root)
            return {"verdict": self.SR.R.IN, "why": ["made up"], "controls": {"inputs": [], "same loop": []}}
        with mock.patch.object(self.SR, "read", read):
            self.reading(copy, 0)
        self.assertEqual((copy / "job.log").read_bytes(), self.put["job.log"] + b'{"control": "inputs", "pass": true}\n{"control": "same loop", "pass": true}\n')

    def test_a_job_that_stopped_comes_home_too(self):
        """The reading needs the copy to write "no result". What the job didn't make isn't asked for."""
        first = self.D.FIRST.name
        for n in [n for n in self.put if n.startswith(("products/", "status/")) and first not in n] + ["controls.json", "gradients.json", f"{JOB}/DONE", f"{JOB}/gradients.log"]:
            del self.put[n]
            (self.run_ / n).unlink()
        for n in self.audits:
            (self.run_ / n).unlink()
        self.put |= {f"status/{first}.failed.json": b'{"why": "why it stopped"}\n', f"{JOB}/STOP": b"job=777 rc=3\n"}
        for n in (f"status/{first}.failed.json", f"{JOB}/STOP"):
            self.write(f"run/{n}", self.put[n])
        self.listed()
        out, _, _, said = self.comes_home()
        self.assertIn('| {"why": "why it stopped"}\n', said)
        res = self.reading(out / "files" / GOOD / "run", 1)  # nothing replaced here
        self.assertEqual(res["verdict"], self.SR.R.NONE)
        self.assertIn("why it stopped", " ".join(res["why"]))

    def test_a_job_without_an_end_sends_its_logs_only(self):
        (self.run_ / JOB / "DONE").unlink()
        out, rc, tar, log = self.fetch()
        self.assertEqual((rc, tar), (5, b""), log[-800:])
        rc, said = self.unpack(out)
        self.assertEqual((rc, said.splitlines()[-1]), (5, "LOGS ONLY: the job has neither DONE nor STOP, no product came home"))
        self.assertNotIn("SECRET", said)
        shutil.rmtree(self.run_)  # it never started
        self.assertEqual(self.fetch()[1:3], (5, b""))

    def test_anything_else_sends_nothing(self):
        self.write(f"run/{JOB}/STOP", b"x\n")
        self.nothing("DONE beside STOP")
        (self.run_ / JOB / "STOP").unlink()
        f = self.run_ / self.some
        f.write_bytes(b"changed\n")
        self.nothing(f"{self.some}: sha256 ")
        f.unlink()
        self.nothing("products/ and status/ do not hold exactly the listed files")
        self.write("elsewhere", self.put[self.some])
        f.symlink_to(self.pw / "elsewhere")
        self.nothing(f"{self.some}: not a regular file")
        f.unlink()
        f.write_bytes(self.put[self.some])
        audit = self.run_ / self.audits[0]
        keep = audit.read_bytes()
        audit.unlink()
        self.nothing("products/ and status/ do not hold exactly the listed files")
        audit.write_bytes(keep)
        self.write("run/products/more.npz", b"x")
        self.nothing("products/ and status/ do not hold exactly the listed files")
        (self.run_ / "products/more.npz").unlink()
        text = self.put[f"{JOB}/SHA256SUMS"].decode()
        row = text.splitlines(keepends=True)[0]
        for new in (text + row, text.replace("products/", "products/../", 1), text.replace("  ", " ", 1), text + "x\n"):
            self.write(f"run/{JOB}/SHA256SUMS", new.encode())
            self.nothing("SHA256SUMS: a bad row, or a name twice")
        self.write(f"run/{JOB}/SHA256SUMS", text.replace(row, "").encode())
        self.nothing("the job's list names 40 files, not 41")
        self.write(f"run/{JOB}/SHA256SUMS", text.encode())
        self.nothing("the total is over 10 bytes", edits=[("\nLIMIT=800000000\n", "\nLIMIT=10\n")])
        self.comes_home()

    def test_usage_and_no_writing_command(self):
        for a in (("fetch",), ("fetch", "smooth-x"), ("fetch", LOOP), ("fetch", GOOD, "x"), ("submit", GOOD), ("fetch", "smooth-20270109T080000Z")):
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
                    fh = a.extractfile(m)
                    if i == 3:
                        change(m, fh, b)
                    else:
                        b.addfile(m, fh)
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
        refused("the log has no list of files", log="")
        refused("a bad line in the log's list", log=log.replace("rc=0\n", "rc=3\n"))
        refused("a bad line in the log's list", log=head + "\n== TAR\n" + re.sub(r"OK \S+ \d+ products/\S+\n", "", rows, count=1))
        refused("a bad name", log=re.sub(r"(OK \S+ \d+ )products/", r"\1products/../", log, count=1))
        refused("not a plain file, or twice", tar=remade(link))
        refused("not a plain file, or twice", tar=remade(twice))
        refused("the tar does not hold the listed files", tar=remade(renamed))
        refused("not the bytes that were read at NERSC", tar=tar.replace(f"SECRET {self.some}".encode(), f"SECREX {self.some}".encode(), 1))
        for x in (tar.rstrip(b"\0") + b"\0" * 512, tar + b"junk" * 1000, tar + tar):
            refused("the tar does not end as it should", tar=x)
        a, b = self.put[self.some], self.put[self.some].replace(b"SECRET", b"SECREX")
        refused("a file is not the one that the job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        self.assertEqual(self.unpack(good, LOOP)[0], 2)


@unittest.skipUnless(sys.platform == "linux", "the stand-ins are for the fleet's launcher")
class Launchers(TL.Launchers):
    CALLS = {"connect_sf.sh": [(("submit", LOOP), "submit_remote.sh", f"submit {LOOP}", 60)],
             "connect_sf_fetch.sh": [(("fetch", GOOD), "fetch_remote.sh", f"fetch {GOOD}", 10)]}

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
        if name == "connect_sf_fetch.sh":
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
            other = GOOD if name == "connect_sf.sh" else LOOP
            for why, kw, b in (("the token is not a cov2d ack token", {"token": "NO-TOKEN"}, a), ("no held cov2d window", {"token": "ACK-COV2D-OTHER"}, a), ("usage", {}, (*a, "x", "y")),
                               ("usage", {}, a[:1]), ("not a ", {}, (a[0], f"{a[1]}; ls")), ("not a ", {}, (a[0], other)), ("usage", {}, ("results", a[1]))):
                r = self.call(con, *b, **kw)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"REFUSED: {why}", r.stdout)
            (self.d / "stop").touch()
            self.assertIn(f"REFUSED: {self.d}/stop exists", self.call(con, *a).stdout)
            (self.d / "stop").unlink()
        (self.d / "free").write_text("19531249")
        self.assertIn("REFUSED: [19531249] KiB free at home", self.call(con, *a).stdout)
        (self.d / "free").write_text("19531250")
        (self.d / "closed.tsv").write_text(f"must\t{self.out}-2\n")
        self.assertIn(f"REFUSED: {self.out} is not on the closed list", self.call(con, *a).stdout)
        self.assertFalse((self.d / "connects").exists() or self.out.exists())
        real = (PKG / "connect_sf_fetch.sh").read_text()
        for x in ("OUTROOT=/home/agent/ibu-chi-data/smooth-closed", "CLOSED=/home/agent/director-tools/hub/codex-closed.tsv"):
            self.assertEqual(real.count(f"\n{x}\n"), 1, x)


if __name__ == "__main__":
    unittest.main()
