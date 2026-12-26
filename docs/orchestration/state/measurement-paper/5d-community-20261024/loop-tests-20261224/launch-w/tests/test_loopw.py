#!/usr/bin/env python3
"""Tests of the test without W's login step, fetch and unpacking. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_loopw.py [-v]     (LOOP_REPO, LOOP_PYPATH and LOOP_REAL as in ../launch/tests/test_loop_launch.py, whose stand-ins it uses)

The login step runs for real on a made-up scratch against a made-up repository that holds the real files of commit C. The loop tests' folder is
made up too, but passes the program's own preflight. LOOP_REAL names the test files that run for real in one test (default: the shortest);
elsewhere a stand-in answers for them.
"""
import hashlib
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
sys.path[:0] = [str(PKG), str(PKG.parent / "launch/tests")]
import mk_loopw as MK  # noqa: E402
import test_loop_launch as TL  # noqa: E402

REPO, GIT, PS, VERS = TL.REPO, TL.GIT, TL.PS, TL.VERS
REAL = os.environ.get("LOOP_REAL", "test_wf_rules")
WF = "nd-unfolding/w_first_fit"
LOOP, GOOD = "loop139-20261230T080000Z", "loopw-20270102T080000Z"
DECL = "89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2"
KIB, FILES = 1572864, 600  # what the login step asks for
SMALL = ("manifest.json", "refs.json", "log-w/DONE", "log-w/SHA256SUMS", "log-w/controls.json")
SUBMIT = MK.generate(REPO)["submit_remote.sh"].decode()
TL.TESTS = TESTS = dict(x.split(":") for x in re.search(r"\nfor t in (.*); do\n", SUBMIT).group(1).split())  # the stand-in for python3 answers with these
ASK = """import json, sys
import wf_probe as P
W, r = P.W, lambda t: str(P.product_path(P.Path("runs"), t))
print(json.dumps({"sources": P.LP.SOURCES, "runs": [r(t) for t in W.tasks()], "refs": {r(t): j for t, j in W.references().items()}, "limit": W.LIMIT_MIN}))"""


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
        r = subprocess.run([sys.executable, "-B", "-c", ASK], cwd=cls.repo / WF, capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONPATH": TL.PYPATH})
        cls.code = json.loads(r.stdout)

    @classmethod
    def git(cls, *a):
        return subprocess.run([GIT, "-C", str(cls.repo), *a], capture_output=True, text=True, check=True).stdout.strip()

    @classmethod
    def commit(cls):
        cls.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--allow-empty")

    def setUp(self):
        super().setUp()
        if TL.FAKE_LGB:  # as on GitHub: there the stand-in also answers the job script's own import line
            py = self.d / "bin/python3"
            py.write_text(py.read_text().replace("\n", '\ncase "$*" in "-c import lightgbm, scipy, numpy") exit 0 ;; esac\n', 1))
        self.loop = self.ps / LOOP / "run"
        self.made_up_loop()

    def made_up_loop(self):
        """What the job needs of the loop tests' folder: the record of the copied inputs, today's six runs, two jobs' records and the times."""
        shutil.rmtree(self.loop, ignore_errors=True)
        (self.loop / "stage").mkdir(parents=True)
        files = [{**e, "copy": str(self.loop / "stage" / e["name"])} for e in self.code["sources"]]
        for e in files:
            Path(e["copy"]).parent.mkdir(exist_ok=True)
            Path(e["copy"]).write_text("made up\n")
        (self.loop / "stage.json").write_text(json.dumps({"declaration_sha256": DECL, "dest": str(self.loop / "stage"), "files": files}))
        rows = {"first": "", "trees": ""}
        for f, job in self.code["refs"].items():
            (self.loop / f).parent.mkdir(parents=True, exist_ok=True)
            (self.loop / f).write_text(f"made up {f}\n")
            rows[job] += f"{sha((self.loop / f).read_bytes())}  {f}\n"
        for job, n in (("first", 9), ("trees", 61)):
            (self.loop / f"log-{job}").mkdir()
            (self.loop / f"log-{job}/SHA256SUMS").write_text(rows[job])
            (self.loop / f"log-{job}/DONE").write_text(json.dumps({"job": job, "tasks": n, "ended": n, "controls_pass": True, "declaration_sha256": DECL}))
        (self.loop / "rates.json").write_text('{"seconds": {"today": 527.0}}\n')

    def script(self, *edits):
        return TL.subst(SUBMIT, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                        (f"\nC={MK.C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), *edits)

    def submit(self, src=None, **env):
        return self.sh(src or self.script(), "submit", LOOP, **{"JN": "loop_w", "TLIM": "00:36:00", **env})


class Submit(Base):
    def clear(self):
        for x in self.ps.glob("loopw-*"):
            shutil.rmtree(x)
        for x in ("calls", "asked", "paths"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, src=None, keep=False, made=None, **env):
        if not keep:
            self.clear()
        r = self.submit(src, **env)
        self.stopped(r, why, cancelled)
        if made is not None:
            self.assertEqual(bool(list(self.ps.glob("loopw-*"))), made)
        return r

    def test_a_good_submit_then_the_job_script(self):
        """The job script takes the pin, name, limit, fence, manifest and queue, copies the six runs by their sums, and stops at the made-up inputs."""
        before = {f: (f.stat().st_mtime_ns, f.read_bytes()) for f in self.loop.rglob("*") if f.is_file()}
        r = self.submit(REAL=REAL, SQ="1 other_job RUNNING\n", LP_SMOKE="1", OMP_NUM_THREADS="7")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        for t, n in TESTS.items():
            self.assertRegex(r.stdout, rf"TEST {t} rc=0 seconds=\d+: Ran {n} tests in \S+ OK\n")
        for v in ("LP_SMOKE", "OMP_NUM_THREADS"):
            self.assertIn(f"login env: {v} unset here\n", r.stdout)
        pw, = self.ps.glob("loopw-*")
        w, out = pw / "code", pw / "run"
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "--no-requeue", "-q regular", "-t 00:36:00", "-J loop_w", f"--chdir {pw} ",
                  f"{w}/{WF}/sbatch_wf.sh {w} {self.fake_c} {out}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|loop_w|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw}\n")
        self.assertEqual(sorted(str(x.relative_to(out)) for x in out.rglob("*") if x.is_file()), ["fence.txt", "manifest.json", "queues/w.tsv"])
        self.assertEqual(json.loads((out / "manifest.json").read_text())["loop"], str(self.loop))
        job, env = (w / WF / "sbatch_wf.sh").read_text(), {"LP_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in ("met_main", "cov2d_x"):
            j = self.sh(job, str(w), self.fake_c, str(out), SQ=f"{name}|PENDING|5\n", **env)
            self.assertEqual((j.returncode, "refusing: fenced jobs" in j.stderr), (2, True))
        j = self.sh(job, str(w), self.fake_c, str(out), **env)
        self.assertEqual(j.returncode, 1, j.stdout + j.stderr)
        self.assertIn("[wf] STOP: a copied input changed", j.stderr)
        self.assertEqual({x.name for x in (out / "ref").iterdir()}, {Path(f).name for f in self.code["refs"]})
        self.assertEqual({f: (f.stat().st_mtime_ns, f.read_bytes()) for f in self.loop.rglob("*") if f.is_file()}, before)
        n = sum(1 for _ in pw.rglob("*")) + 1  # with what the job still writes: 5 marks and logs for each run, 16 products, their folders, the lists
        print(f"\nfiles and folders: {n} after the submit and the job's start; at most {n + 5 * 16 + 16 + 16 + 8} at the end", file=sys.stderr)
        self.assertLess(n + 5 * 16 + 16 + 16 + 8, FILES)

    def test_the_queue_and_the_room(self):
        for name in ("met_main", "cov2d_x", "loop_trees", "loop_nets", "loop_w"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n", made=False)
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n", made=False)
        self.stops("iris: 0.6 node-h is above half", USED="10099", made=False)
        self.stops("with this run, scratch would be above", FILES=str(TL.MAX_FILES - FILES + 1), made=False)
        self.stops("with this run, scratch would be above", KIB=str(TL.MAX_KIB - KIB + 1), made=False)
        self.stops("fenced jobs are queued or running: 6 loop_nets", SQ2="6 loop_nets PENDING\n", made=True)  # it came during the tests
        self.clear()
        r = self.submit(FILES=str(TL.MAX_FILES - FILES), KIB=str(TL.MAX_KIB - KIB))
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.clear()
        (self.ps / "loopw-20261228T000000Z/run/log-w").mkdir(parents=True)
        self.stops("this test's job has already started", keep=True)

    def test_the_loop_tests_folder(self):
        for job in ("first", "trees"):
            for mark in ("STOP", "FAILED"):
                (self.loop / f"log-{job}/{mark}").write_text("x\n")
                self.stops(f"loop_{job} has not ended cleanly in {self.loop}", made=False)
                (self.loop / f"log-{job}/{mark}").unlink()
            (self.loop / f"log-{job}/DONE").unlink()
            self.stops(f"loop_{job} has not ended cleanly in {self.loop}", made=False)
            self.made_up_loop()
        shutil.rmtree(self.loop)
        self.stops("loop_first has not ended cleanly", made=False)
        ref = next(f for f, j in self.code["refs"].items() if j == "trees")

        def failed_controls():
            (self.loop / "log-trees/DONE").write_text((self.loop / "log-trees/DONE").read_text().replace("true", "false"))

        def no_sum():
            (self.loop / "log-trees/SHA256SUMS").write_text("".join(x for x in (self.loop / "log-trees/SHA256SUMS").read_text().splitlines(True) if ref not in x))
        for broken in (failed_controls, no_sum, (self.loop / ref).unlink, (self.loop / "stage.json").unlink, (self.loop / "rates.json").unlink):
            self.made_up_loop()
            broken()
            self.stops("the preflight", made=True)

    def test_the_tests_the_environment_and_the_code(self):
        every = f"not passed: {' '.join(TESTS)}; nothing was submitted"
        self.stops(every, TRC="1", TOUT="FAILED (failures=1)")
        self.stops(every, NTEST="1")
        self.stops(every, TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("the environment is not version 2's central's", src=TL.subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')))
        self.stops("code.sha256 is ", src=self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"))

    def test_the_code_must_be_on_main(self):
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
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n loop_w", SBRC="1", SBOUT=x)
        self.stops("job 777 does not show TimeLimit=00:36:00", cancelled="scancel 777", TLIM="01:00:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.clear()
        for a in ((), ("submit",), ("submit", "loop139-x"), ("submit", GOOD), ("submit", LOOP, "x"), ("fetch", LOOP)):
            r = self.sh(self.script(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        self.assertEqual(list(self.ps.glob("loopw-*")), [])

    def test_the_constants_and_the_generated_files(self):
        self.assertEqual({t: int(n) for t, n in TESTS.items()},
                         {f.stem: len(re.findall(r"^    def test_", f.read_text(), re.M)) for f in (self.repo / WF).glob("test_*.py")})
        for x in (f"\nTL=00:{self.code['limit']}:00; NODE_H=0.6 ", f"\nNEED_KIB={KIB}; NEED_INODES={FILES} ", f"\nC={MK.C} "):
            self.assertEqual(SUBMIT.count(x), 1, x)
        gen = MK.generate(REPO)
        for n, b in gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        self.assertIn(f"\nSL_SHA={sha(gen['submit_remote.sh'])}\n", gen["connect_loopw.sh"].decode())
        self.assertIn(f"\nSR_SHA={sha((PKG / 'fetch_remote.sh').read_bytes())}\n", gen["connect_loopw_fetch.sh"].decode())
        for n, words in {"submit_remote.sh": r"sbatch_lp|log-nets|TORCH|CLOUDS|inputs\.txt", "connect_loopw.sh": r"fetch_remote|SF_SHA|loop139$", "connect_loopw_fetch.sh": r"loop139|copy_remote"}.items():
            code = re.sub(r"(^|\s)#.*", "", gen[n].decode(), flags=re.M)
            self.assertIsNone(re.search(words, code, re.M), n)


class Fetch(Base):
    def setUp(self):
        super().setUp()
        self.pw = self.ps / GOOD
        self.run_ = self.pw / "run"
        (self.pw / "code").mkdir(parents=True)
        self.tids = [Path(f).stem for f in self.code["runs"]]
        products = [*self.code["runs"], *(f"ref/{Path(f).name}" for f in self.code["refs"])]
        self.put = {n: f"SECRET {n}\n".encode() for n in (*products, "refs.json", "log-w/controls.json")}
        self.put |= {"manifest.json": b'{"made": "up"}\n', "log-w/DONE": b'{"controls_pass": true}\n'}
        self.put["log-w/SHA256SUMS"] = "".join(f"{sha(self.put[n])}  {n}\n" for n in products).encode()
        self.some = products[3]
        for n, b in self.put.items():
            self.write(f"run/{n}", b)
        self.write("job.jobid", b"777\n")
        self.write("sent.sha256", b"0  fence.txt\n")
        self.write("logs/job-777.out", b"[wf] out\n== TAR\nOK a line of the job\n")
        self.write("logs/job-777.err", b"[wf] err\n")
        self.write("run/queues/w.tsv", ("# made up\n" + "".join(f"{t}\tx\n" for t in self.tids)).encode())
        self.write("run/log-w/controls.log", b'{"control": "sums", "failed": 0}\n')
        self.write("run/log-w/todo.txt", b"todo\n")
        for t in self.tids:
            self.write(f"run/log-w/{t}.start", b"1\n")
            self.write(f"run/log-w/{t}.end", b"2\n")
            self.write(f"run/log-w/tasks/{t}.time", b"\tMaximum resident set size (kbytes): 123\n\tExit status: 0\n")
            self.write(f"run/log-w/tasks/{t}.log", b"SECRET\n")
        self.n = 0

    def write(self, name, b):
        f = self.pw / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)

    def fetch(self, *a, ps=None, edits=()):
        """The remote script on the made-up scratch; returns the launcher's OUT folder with what it keeps."""
        t = TL.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={ps or self.ps}\n"), *edits)
        self.n += 1
        out = self.d / f"out{self.n}"
        out.mkdir()
        r = subprocess.run(["bash", "-s", *(a or ("fetch", GOOD))], input=t.encode(), capture_output=True, timeout=120,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        for n, b in (("s.out", r.stdout), ("s.err", r.stderr), ("s-rc.txt", f"{r.returncode}\n".encode())):
            (out / n).write_bytes(b)
        return out, r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, out, pw=GOOD):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_loopw.py"), str(out), pw], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def nothing(self, why, **kw):
        out, rc, tar, log = self.fetch(**kw)
        self.assertEqual((rc, tar), (3, b""), log[-1500:])
        self.assertIn(f"FETCH-ERROR {why}", log)
        rc, said = self.unpack(out)
        self.assertEqual((rc, said.splitlines()[-1]), (2, "STOP the fetch did not end well (rc 3)"))
        self.assertIn(f"\n| FETCH-ERROR {why}", said)
        self.assertFalse((out / "files").exists())

    def comes_home(self):
        out, rc, tar, log = self.fetch()
        self.assertEqual(rc, 0, log[-1500:])
        rc, said = self.unpack(out)
        self.assertEqual(rc, 0, said[-1500:])
        new = out / "files" / GOOD / "run"
        self.assertEqual({str(f.relative_to(new)): f.read_bytes() for f in new.rglob("*") if f.is_file()}, self.put)
        return out, tar, log, said

    def test_it_round_trips(self):
        before = {f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}
        for f, m in before.items():
            os.utime(f, ns=(10**18, m))
        out, tar, log, said = self.comes_home()
        self.assertEqual({f.stat().st_atime_ns for f in before if f.suffix == ".npz"}, {10**18})
        self.assertEqual({f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}, before)  # nothing new, nothing changed
        self.assertNotIn("SECRET", log + said)
        self.assertEqual(log.split("\n== TAR\n")[-1].count("\nOK ") + 1, 27)
        self.assertRegex(said, r"\nPASS 27 files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 [0-9a-f]{64}\n\Z")
        self.assertIn(sha(tar), said)
        self.assertEqual({f.stat().st_mode & 0o777 for f in (out / "files").rglob("*") if f.is_file()}, {0o400})
        self.assertEqual((out / "files").stat().st_mode & 0o777, 0o700)
        self.assertNotRegex(said, r"\| OK [0-9a-f]{64} ")
        for x in ("| [wf] out\n", "| OK a line of the job\n", "| [wf] err\n", '| {"control": "sums", "failed": 0}\n', "| == ABSENT run/log-w/STOP\n", f"| 7 run/log-w/tasks/{self.tids[0]}.log\n"):
            self.assertIn(x, said)
        self.assertEqual(said.count("start=1 end=2 Maximum resident set size (kbytes)=123;Exit status=0;\n"), 16)
        rc, said = self.unpack(out)  # only once
        self.assertEqual((rc, said.endswith(f"'{out}/files'\n")), (2, True), said[-300:])

    def test_a_failed_control_still_comes_home(self):
        self.put["log-w/DONE"] = b'{"controls_pass": false}\n'
        self.write("run/log-w/DONE", self.put["log-w/DONE"])
        self.comes_home()

    def test_a_job_that_did_not_end_sends_its_logs_only(self):
        (self.run_ / "log-w/DONE").unlink()
        (self.run_ / f"log-w/{self.tids[2]}.end").unlink()
        self.write(f"run/log-w/tasks/{self.tids[2]}.log", b"the last error\n")
        for mark in (None, "STOP", "FAILED"):
            if mark:
                self.write(f"run/log-w/{mark}", b"why it stopped\n")
            out, rc, tar, log = self.fetch()
            self.assertEqual((rc, tar), (5, b""), log[-800:])
            rc, said = self.unpack(out)
            self.assertEqual((rc, said.splitlines()[-1]), (5, "LOGS ONLY: the job has no DONE, no product came home"))
            self.assertIn(f"| -- {self.tids[2]}, last lines of its log\n| the last error\n", said)
            self.assertEqual("| why it stopped\n" in said, bool(mark))
            self.assertNotIn("SECRET", said)
            self.assertFalse((out / "files").exists())
        shutil.rmtree(self.run_ / "log-w")  # it never started
        self.assertEqual(self.fetch()[1:3], (5, b""))

    def test_anything_else_sends_nothing(self):
        for mark in ("STOP", "FAILED"):
            self.write(f"run/log-w/{mark}", b"x\n")
            self.nothing("DONE beside STOP or FAILED")
            (self.run_ / f"log-w/{mark}").unlink()
        f = self.run_ / self.some
        f.write_bytes(b"changed\n")
        self.nothing(f"{self.some}: sha256 {sha(b'changed' + bytes([10]))}, not the listed ")
        f.unlink()
        self.nothing("runs/ and ref/ do not hold exactly the listed files")
        self.write("elsewhere", self.put[self.some])
        f.symlink_to(self.pw / "elsewhere")
        self.nothing(f"{self.some}: not a regular file")
        f.unlink()
        f.write_bytes(self.put[self.some])
        for x in ("runs/more.npz", "ref/more.npz"):
            self.write(f"run/{x}", b"x")
            self.nothing("runs/ and ref/ do not hold exactly the listed files")
            (self.run_ / x).unlink()
        for x in ("manifest.json", "refs.json", "log-w/controls.json"):
            (self.run_ / x).unlink()
            self.nothing(f"{'run/' if x == 'manifest.json' else ''}{x}: not a re")
            self.write(f"run/{x}", self.put[x])
        (self.run_ / "ref").rename(self.pw / "ref2")
        (self.run_ / "ref").symlink_to(self.pw / "ref2")
        self.nothing(f"{self.run_}/ref: not a folder")
        (self.run_ / "ref").unlink()
        (self.pw / "ref2").rename(self.run_ / "ref")
        text = self.put["log-w/SHA256SUMS"].decode()
        row = text.splitlines(keepends=True)[0]
        for new in (text + row, text.replace("runs/", "runs/../", 1), text.replace("  ", " ", 1), text + "x\n"):
            self.write("run/log-w/SHA256SUMS", new.encode())
            self.nothing("SHA256SUMS: a bad row, or a name twice")
        self.write("run/log-w/SHA256SUMS", text.replace(row, "").encode())
        self.nothing("the job's list names 21 files, not 22")
        self.write("run/log-w/SHA256SUMS", text.encode())
        (self.pw / "logs/job-777.err").unlink()
        self.nothing("logs/job-777.err: not a readable plain file")
        self.write("logs/job-777.err", b"[wf] err\n")
        self.comes_home()

    def test_the_limit_and_a_failure_of_tar(self):
        n = sum(len(b) for b in self.put.values())
        self.assertEqual(self.fetch(edits=[("\nLIMIT=400000000\n", f"\nLIMIT={n}\n")])[1], 0)
        self.nothing(f"the total is over {n - 1} bytes", edits=[("\nLIMIT=400000000\n", f"\nLIMIT={n - 1}\n")])
        out, rc, tar, log = self.fetch(edits=[("\nset -o pipefail\n", "\nset -o pipefail\ntar() { command tar \"$@\" | head -c 5000; return 2; }\n")])
        self.assertEqual((rc, len(tar)), (3, 5000))
        self.assertIn("FETCH-ERROR tar\n", log)
        self.assertEqual(self.unpack(out)[0], 2)

    def test_usage_and_no_writing_command(self):
        for a in (("fetch",), ("fetch", "loopw-x"), ("fetch", LOOP), ("fetch", GOOD, "x"), ("submit", GOOD), ("fetch", "loopw-20270103T080000Z")):
            out, rc, tar, log = self.fetch(*a)
            self.assertEqual((rc, tar), (2, b""))
            self.assertIn("STOP ", log)
        (self.pw / "job.jobid").write_text("x\n")
        self.assertIn("STOP no job id", self.fetch()[3])
        code = re.sub(r"(^|\s)#.*", "", (PKG / "fetch_remote.sh").read_text(), flags=re.M)
        self.assertNotRegex(code, r"\b(rm|mv|cp|mkdir|touch|tee|sbatch|scancel|srun|chmod|ln|git|python3?)\b")
        self.assertEqual(set(re.findall(r">[^\s;|)]*", re.sub(r'"[^"]*"|\'[^\']*\'', '""', code))), {">&1", ">&2", ">&3", ">/dev/null"})

    def test_unpack_refuses_anything_else(self):
        good, rc, tar, log = self.fetch()
        self.assertEqual(rc, 0)

        def refused(why, tar=tar, log=log, rc="0\n", pw=GOOD):
            self.n += 1
            out = self.d / f"out{self.n}"
            out.mkdir()
            for n, b in (("s.out", tar), ("s.err", log.encode()), ("s-rc.txt", rc.encode())):
                (out / n).write_bytes(b)
            got = self.unpack(out, pw)
            self.assertEqual(got[0], 2, got[1][-500:])
            self.assertIn(why, got[1].splitlines()[-1])
            self.assertFalse((out / "files").exists())

        def remade(change):
            src, new = self.d / "x.tar", self.d / "y.tar"
            src.write_bytes(tar)
            with tarfile.open(src) as a, tarfile.open(new, "w", format=tarfile.USTAR_FORMAT) as b:
                for i, m in enumerate(a):
                    change(i, m, a.extractfile(m), b)
            return new.read_bytes()

        def link(i, m, fh, b):
            if i == 3:
                m.type, m.linkname, m.size = tarfile.SYMTYPE, "/etc/passwd", 0
            b.addfile(m, fh)

        def twice(i, m, fh, b):
            b.addfile(m, fh)
            if i == 3:
                fh.seek(0)
                b.addfile(m, fh)

        def more(i, m, fh, b):
            b.addfile(m, fh)
            if i == 3:
                b.addfile(tarfile.TarInfo(f"{GOOD}/run/more"))

        def renamed(i, m, fh, b):
            m.name = "../../x" if i == 3 else m.name
            b.addfile(m, fh)
        head, rows = log.rsplit("\n== TAR\n", 1)
        refused("did not end well (rc 3)", rc="3\n")
        refused("did not end well (rc 5)", rc="5\n")  # a tar came although the job has no DONE
        refused("the log has no list of files", log="")
        refused("the log has no list of files", log=log.replace("== TAR", "== TAX"))
        refused("a bad line in the log's list", log=log[:log.rindex("end=")])
        refused("a bad line in the log's list", log=log.replace("rc=0\n", "rc=3\n"))
        refused("a bad line in the log's list", log=head + "\n== TAR\n" + re.sub(r"OK \S+ \d+ runs/\S+\n", "", rows, count=1))
        refused("a bad line in the log's list", log=head + "\n== TAR\n" + re.sub(r"(OK \S+ \d+ )runs/", r"\1runs/ ", rows, count=1))
        refused("a bad line in the log's list", log=re.sub(r"(OK \S+ \d+ )runs/", r"\1runs/../", log, count=1))
        refused("the log's list is not 22 products", log=re.sub(r"(OK \S+ \d+ )refs\.json", r"\1stage.json", log, count=1))
        one = re.search(r"OK \S+ \d+ runs/\S+\n", rows).group(0)
        fewer = rows.replace(one, "").replace("files=27", "files=26")
        refused("the log's list is not 22 products", log=head + "\n== TAR\n" + fewer)
        refused("the log's list is not 22 products", log=head + "\n== TAR\n" + one + rows.replace("files=27", "files=28"))
        refused("the log's list is not 22 products", log=head + "\n== TAR\n" + rows.replace(re.findall(r"OK \S+ \d+ runs/\S+\n", rows)[1], one))
        refused("STOP", tar=tar[:len(tar) // 2])
        refused("not the bytes that were read at NERSC", tar=tar.replace(f"SECRET {self.some}".encode(), f"SECREX {self.some}".encode(), 1))
        refused("not a plain file, or twice", tar=remade(link))
        refused("not a plain file, or twice", tar=remade(twice))
        refused("the tar does not hold the listed files", tar=remade(renamed))
        refused("the tar does not hold the listed files", tar=remade(more))
        for x in (tar.rstrip(b"\0") + b"\0" * 512, tar + b"junk" * 1000, tar + tar, tar[:-4] + b"junk"):
            refused("the tar does not end as it should", tar=x)
        a, b = self.put[self.some], self.put[self.some].replace(b"SECRET", b"SECREX")
        refused("a product is not the one that the job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        for x in (LOOP, "loopw-x"):
            self.assertEqual(self.unpack(good, x)[0], 2)
        self.assertFalse((good / "files").exists())

    def test_the_reader_gives_the_same_answer_on_the_copy(self):
        """test_wf_read.py's made-up run (products of the real shapes), fetched and unpacked. The controls are its stand-in, which opens no file."""
        sys.path.insert(0, f"{REPO}/{WF}")
        import test_wf_read as TR
        run, loop = TR.write(self.d / "whole", {"wless": 0.2})
        for x in ("refs.json", "log-w/controls.json"):
            (run / x).write_text("{}\n")
        for x in ("queues", "log-w/tasks"):
            shutil.copytree(self.run_ / x, run / x, dirs_exist_ok=True)
        ps = self.d / "ps-whole"
        shutil.copytree(self.pw, ps / GOOD, ignore=lambda d, n: ["run"] if Path(d) == self.pw else [])
        shutil.copytree(run, ps / GOOD / "run")
        out, rc, tar, log = self.fetch(ps=ps)
        self.assertEqual(rc, 0, log[-1500:])
        rc, said = self.unpack(out)
        self.assertEqual(rc, 0, said[-1500:])
        with mock.patch.object(TR.WP, "controls", TR.controls):
            a, b = (TR.Q.read(r, TR.CELLS, TR.SPECTRA, loop) for r in (run, out / "files" / GOOD / "run"))
        self.assertEqual((TR.Q.text(a), a["outcome"]), (TR.Q.text(b), 3))


@unittest.skipUnless(sys.platform == "linux", "the stand-ins are for the fleet's launcher")
class Launchers(TL.Launchers):
    CALLS = {"connect_loopw.sh": [(("submit", LOOP), "submit_remote.sh", f"submit {LOOP}", 60)],
             "connect_loopw_fetch.sh": [(("fetch", GOOD), "fetch_remote.sh", f"fetch {GOOD}", 10)]}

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
        t = con.read_text()
        for k, v in {"STOPFILE": "stop", **({"CLOSED": "closed.tsv"} if name == "connect_loopw_fetch.sh" else {})}.items():
            t, n = re.subn(rf"\n{k}=/\S+\n", f"\n{k}={self.d}/{v}\n", t)
            self.assertEqual(n, 1, k)
        con.write_text(t)
        return con

    def test_what_each_sends(self):
        with mock.patch.object(TL, "PKG", PKG):
            super().test_what_each_sends()

    def test_what_each_refuses(self):
        for name, ((a, *_),) in self.CALLS.items():
            con = self.launcher(name)
            for why, kw, b in (("the token is not a cov2d ack token", {"token": "NO-TOKEN"}, a), ("no held cov2d window", {"token": "ACK-COV2D-OTHER"}, a), ("usage", {}, (*a, "x", "y")),
                               ("usage", {}, a[:1]), ("not a loop", {}, (a[0], f"{a[1]}; ls")), ("not a loop", {}, (a[0], GOOD if name == "connect_loopw.sh" else LOOP)),
                               ("usage", {}, ("results", a[1]))):
                r = self.call(con, *b, **kw)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"REFUSED: {why}", r.stdout)
            (self.d / "stop").touch()
            self.assertIn(f"REFUSED: {self.d}/stop exists", self.call(con, *a).stdout)
            (self.d / "stop").unlink()
        fetch, a = con, a
        for f, text, why in (("free", "19531249", "[19531249] KiB free at home, under 19531250 (20 GB)"),
                             ("closed.tsv", f"must\t{self.out}-2\n", f"{self.out} is not on the closed list")):
            keep = (self.d / f).read_text() if (self.d / f).exists() else None
            (self.d / f).write_text(text)
            self.assertIn(f"REFUSED: {why}", self.call(fetch, *a).stdout)
            (self.d / f).unlink() if keep is None else (self.d / f).write_text(keep)
        self.assertFalse((self.d / "connects").exists() or self.out.exists())
        both = [(PKG / n).read_text().splitlines() for n in (*self.CALLS, "../copy-home/connect_loop_copy.sh")]
        self.assertEqual([[x for x in t if "STOPFILE" in x] for t in both], [[MK.STOPFILE, MK.STOPCHECK]] * 3)
        real = (PKG / "connect_loopw_fetch.sh").read_text()
        for x in ("OUTROOT=/home/agent/ibu-chi-data/loopw-closed", "CLOSED=/home/agent/director-tools/hub/codex-closed.tsv"):
            self.assertEqual(real.count(f"\n{x}\n"), 1, x)
        self.assertGreaterEqual(19531250 * 1024, 20_000_000_000)


if __name__ == "__main__":
    unittest.main()
