#!/usr/bin/env python3
"""Tests of the login step, the launchers, the fetch and the unpacking of the second round's first tests. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_round2.py [-v]     (LOOP_REPO, LOOP_PYPATH and LOOP_REAL as in loop-tests-20261224/launch/tests/test_loop_launch.py,
                                              whose stand-ins it uses)

The login step runs for real on a made-up scratch against a made-up repository that holds the real files of commit C. LOOP_REAL names the test
files that run for real in one test (default: the shortest); elsewhere a stand-in answers for them. A stand-in also answers for the job's own
preflight in an old folder, because it hashes real inputs: test_sr_probe.py and test_sbatch_sr.py of the code test it.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import mk_round2 as MK  # noqa: E402
sys.path.insert(0, str(MK.LOOP / "launch/tests"))
import test_loop_launch as TL  # noqa: E402

REPO, GIT, PS, VERS = TL.REPO, TL.GIT, TL.PS, TL.VERS
REAL = os.environ.get("LOOP_REAL", "test_sr_columns")
GOOD, OTHER = "round2-20270102T080000Z", "loop139-20261230T080000Z"
GEN = MK.generate(REPO)
SUBMIT = GEN["submit_remote.sh"].decode()
TL.TESTS = TESTS = dict(x.split(":") for x in MK.TESTS.split())  # the stand-in for python3 answers with these
NEW, LATER = (20971520, 1300), (8388608, 700)  # the room that the two forms ask for
CASES = {"all": (43, "01:30:00", "all"), "3": (15, "00:48:00", "3 alone"), "3-13": (32, "01:12:00", "3 and 1 + 3")}
ASK = """import json, sys
import sr_probe as Q
print(json.dumps({j: [str(Q.product_path(Q.Path("runs"), t)) for t in Q.tasks_of(j, "all")] for j in Q.JOBS}))"""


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
        r = subprocess.run([sys.executable, "-B", "-c", ASK], cwd=cls.repo / MK.CODE, capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONPATH": TL.PYPATH})
        cls.products = json.loads(r.stdout)

    @classmethod
    def git(cls, *a):
        return subprocess.run([GIT, "-C", str(cls.repo), *a], capture_output=True, text=True, check=True).stdout.strip()

    @classmethod
    def commit(cls):
        cls.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--allow-empty")

    def setUp(self):
        super().setUp()
        py = self.d / "bin/python3"
        first = '\ncase "$*" in *"sr_probe.py preflight"*) echo "$*" >> "$T/preflights"; echo "refusing: made up"; exit "${PRE:-0}" ;; esac\n'
        if TL.FAKE_LGB:  # as on GitHub: there the stand-in also answers the job script's own import line
            first += 'case "$*" in "-c import lightgbm, scipy, numpy") exit 0 ;; esac\n'
        py.write_text(py.read_text().replace("\n", first, 1))
        self.stored = self.d / "stored"  # the inputs, and test D's stored runs
        self.stored.mkdir()
        for x in ("input", "clouds", "run"):
            (self.stored / x).write_text(f"made up {x}\n")

    def script(self, *edits):
        ready = ("import os, sr_probe as Q\n", f"import os, sr_probe as Q\nQ.L.SOURCES, Q.CLOUDS = [dict(src=\"{self.stored}/input\")], \"{self.stored}/clouds\"\n"
                 f"Q.D_RUNS = {{(\"gibuu\", 1): \"{sha(b'made up run' + bytes([10]))}\"}}\nQ.L.product_path = lambda *a: Q.Path(\"{self.stored}/run\")\n"
                 "Q.np.load = lambda *a, **k: open(os.devnull)\nQ.stored = (lambda old: lambda *k: sha_only(old, k))(Q.stored)\n"
                 "def sha_only(old, k):\n    try: old(*k)\n    except AttributeError: pass  # the bytes carried their pin; a made-up file has no arrays\n")
        return TL.subst(SUBMIT, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                        (f"\nC={MK.C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                        ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"), ready, *edits)

    def submit(self, *a, src=None, **env):
        a = a or ("test0",)
        job, limit = f"sr_{a[0]}", "01:00:00" if a[0] == "test0" else "01:30:00"
        need = NEW if len(a) == 1 else LATER
        return self.sh(src or self.script(), "submit", *a, **{"JN": job, "TLIM": limit, "KIB": str(TL.MAX_KIB - need[0]), "FILES": str(TL.MAX_FILES - need[1]), **env})

    def forget(self):
        for x in ("calls", "asked", "paths", "preflights"):
            (self.d / x).unlink(missing_ok=True)

    def folder(self):
        """A folder as sr_test0 leaves it: a real first submit, then the job's marks."""
        r = self.submit("test0")
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1000:])
        pw, = self.ps.iterdir()
        out = pw / "run"
        (out / "stage.json").write_text("{}\n")
        (out / "prep").mkdir()
        (out / "prep/columns.json").write_text("{}\n")
        (out / "log-test0").mkdir()
        (out / "log-test0/DONE").write_text('{"job": "test0", "controls_pass": true}\n')
        self.forget()
        return pw, out


class Submit(Base):
    def stops(self, why, *a, cancelled=None, src=None, made=False, **env):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        self.forget()
        self.stopped(self.submit(*a, src=src, **env), why, cancelled)
        self.assertEqual(bool(list(self.ps.iterdir())), made)

    def test_a_good_first_submit_then_the_job_script(self):
        """The job script takes the pin, name, limit, fence, manifest and queue, and stops at the preflight."""
        r = self.submit(REAL=REAL, SQ="1 other_job RUNNING\n", SR_SMOKE="1", OMP_NUM_THREADS="7")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        for t, n in TESTS.items():
            self.assertRegex(r.stdout, rf"TEST {t} rc=0 seconds=\d+: Ran {n} tests in \S+ OK\n")
        for v in ("SR_SMOKE", "OMP_NUM_THREADS"):
            self.assertIn(f"login env: {v} unset here\n", r.stdout)
        self.assertIn(f"input bytes=14 {self.stored}/input\ninput bytes=15 {self.stored}/clouds\ntest D: 1 stored runs, each at its pinned sha256\n", r.stdout)
        self.assertIn('{"queued": {"test0": 58}}\n', r.stdout)
        pw, = self.ps.iterdir()
        w, out, c = pw / "code", pw / "run", self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "--no-requeue", "--licenses=scratch,cfs", "-q regular", "-t 01:00:00", "-J sr_test0", f"--chdir {pw} "):
            self.assertIn(x, c[0])
        self.assertTrue(c[0].endswith(f"{w}/{MK.CODE}/sbatch_sr.sh test0 {w} {self.fake_c} {out}"), c[0])
        self.assertIn(f"777|sr_test0|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertEqual((pw / "job-test0.jobid").read_text(), "777\n")
        self.assertNotIn('"case"', (out / "manifest.json").read_text())
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw}\n")
        self.assertFalse((self.d / "preflights").exists())
        self.assertEqual(sorted(str(x.relative_to(out)) for x in out.rglob("*") if x.is_file()), ["fence.txt", "manifest.json", "queues/test0.tsv"])
        job, env = (w / MK.CODE / "sbatch_sr.sh").read_text(), {"SR_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1", "PRE": "2"}
        for name in ("met_main", "cov2d_x"):
            j = self.sh(job, "test0", str(w), self.fake_c, str(out), SQ=f"{name}|PENDING|5\n", **env)
            self.assertEqual((j.returncode, "refusing: fenced jobs" in j.stderr), (2, True))
        for m, why in (("test0", "the preflight"), ("methods", "no limit for methods: is there a case.json?")):
            j = self.sh(job, m, str(w), self.fake_c, str(out), **env)
            self.assertEqual((j.returncode, j.stderr.splitlines()[-1]), (2, f"[sr] refusing: {why}"), j.stdout + j.stderr)
        n = sum(1 for _ in pw.rglob("*")) + 1  # and what the jobs write: start, end, log, time and product of each run, the columns, the weights, folders and lists
        most = n + 5 * (58 + 43) + 7 + 7 + 17 + 60 + 2 * 14
        print(f"\nfiles and folders: {n} after the submit; at most {most} at the end", file=sys.stderr)
        self.assertLess(most, NEW[1])
        self.assertLess(5 * 58 + 7 + 60 + 14 + 40, LATER[1])

    def test_each_case_and_the_second_job(self):
        for code, (runs, limit, name) in CASES.items():
            pw, out = self.folder()
            before = {f: f.read_bytes() for f in pw.rglob("*") if f.is_file() and ".git" not in f.parts and f.parent != pw / "logs"}
            r = self.submit("methods", pw.name, code, TLIM=limit)
            self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1000:])
            self.assertEqual(json.loads((out / "case.json").read_text())["case"], name)
            self.assertEqual(sum(not x.startswith("#") for x in (out / "queues/methods.tsv").read_text().splitlines()), runs)
            self.assertNotIn('"queued"', r.stdout)  # the number would name the case
            self.assertNotIn("TEST ", r.stdout)
            self.assertIn(f"-t {limit} -J sr_methods ", self.calls()[0])
            self.assertTrue(self.calls()[0].endswith(f"/sbatch_sr.sh methods {pw}/code {self.fake_c} {out}"))
            self.assertIn(f"preflight --job methods --run-dir {out}", (self.d / "preflights").read_text())
            after = {f: f.read_bytes() for f in pw.rglob("*") if f.is_file() and ".git" not in f.parts and f.parent != pw / "logs"}
            self.assertEqual({f: b for f, b in after.items() if f.name not in ("job-methods.jobid", "case.json", "methods.tsv")}, before)
            self.assertEqual((pw / "job-methods.jobid").read_text(), "777\n")
            self.forget()
            self.stopped(self.submit("methods", pw.name, code), "methods was submitted before: job 777")
            shutil.rmtree(pw)
            self.forget()

    def test_what_the_second_job_asks_of_the_first(self):
        pw, out = self.folder()
        z = out / "log-test0"

        def stops(why, *a, cancelled=None, **env):
            self.forget()
            self.stopped(self.submit(*(a or ("methods", pw.name, "all")), **env), why, cancelled)
            self.assertFalse((pw / "job-methods.jobid").exists())
        good = (z / "DONE").read_text()
        for text in (None, good.replace("true", "false")):
            (z / "DONE").unlink() if text is None else (z / "DONE").write_text(text)
            stops("sr_test0 neither ended well nor stopped at its time check")
        (z / "DONE").unlink()
        (z / "STOP").write_text("run t0_x stopped at a check or a fault in the code (rc=2)\n")
        stops("sr_test0 neither ended well nor stopped at its time check")
        (z / "STOP").write_text('{\n "reason": "projected 1.20 h exceeds",\n "projected_h": 1.2\n}\n')
        self.assertFalse((out / "case.json").exists())  # nothing above came as far as the case
        stops("sbatch failed", cancelled="scancel -u josephrb -n sr_methods", SBRC="1", SBOUT=" ")
        for x in ("case.json", "queues/methods.tsv"):
            self.assertTrue((out / x).exists())
        stops("the case", "methods", pw.name, "3")
        r = self.submit("methods", pw.name, "all")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        (pw / "job-methods.jobid").unlink()
        for x in ("run/prep/columns.json", "run/stage.json"):
            keep = (pw / x).read_bytes()
            (pw / x).unlink()
            stops("the columns were never finished")
            (pw / x).write_bytes(keep)
        (pw / "job-test0.jobid").rename(pw / "x")
        stops("no " + str(pw / "job-test0.jobid"))
        (pw / "x").rename(pw / "job-test0.jobid")
        (out / "log-methods").mkdir()
        stops(f"{out}/log-methods exists")
        (out / "log-methods").rmdir()
        stops("the preflight", PRE="2")
        stops("fenced jobs are queued or running: 5 sr_test0", SQ="5 sr_test0 RUNNING\n")
        stops("no folder", "methods", GOOD, "all")
        (pw / "fence.txt").write_text("other\n")
        stops("fence.txt is ")
        shutil.copy(MK.LOOP / "launch/fence.txt", pw / "fence.txt")
        (out / "fence.txt").write_text("other\n")
        stops("the job's fence.txt is another one")
        shutil.copy(MK.LOOP / "launch/fence.txt", out / "fence.txt")
        f = pw / "code" / MK.CODE / "sr_read.py"
        f.write_text(f.read_text() + "# x\n")
        stops("at the start: the clone is not clean")

    def test_a_repeat(self):
        pw, out = self.folder()
        z = out / "log-test0"
        for a in (("test0", pw.name, "repeat"), ("methods", pw.name, "repeat")):  # the one finished, the other never started
            self.stopped(self.submit(*a), f"sr_{a[0]} is not a job that may be repeated")
        (z / "DONE").unlink()
        (z / "FAILED").write_text("rc=1\n")
        for x in (z / "STOP", out / "log-test0-first"):
            x.write_text("x\n")
            self.stopped(self.submit("test0", pw.name, "repeat"), "sr_test0 is not a job that may be repeated")
            x.unlink()
        r = self.submit("test0", pw.name, "repeat")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        self.assertTrue(self.calls()[0].endswith(f"sbatch_sr.sh test0 {pw}/code {self.fake_c} {out} repeat"))
        self.assertEqual([(pw / f"job-test0{x}.jobid").read_text() for x in ("", "-repeat")], ["777\n"] * 2)
        self.forget()
        self.stopped(self.submit("test0", pw.name, "repeat"), "test0-repeat was submitted before")

    def test_the_queue_and_the_room(self):
        for name in ("met_main", "cov2d_x", "sr_test0", "sr_methods"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 2.5 node-h is above half", USED="10096")
        self.stops("with this run, scratch would be above", FILES=str(TL.MAX_FILES - NEW[1] + 1))
        self.stops("with this run, scratch would be above", KIB=str(TL.MAX_KIB - NEW[0] + 1))
        self.stops("fenced jobs are queued or running: 6 met_x", SQ2="6 met_x PENDING\n", made=True)  # it came during the tests
        shutil.rmtree(next(self.ps.iterdir()))
        pw, _ = self.folder()
        self.stopped(self.submit(), "these tests have a folder already: " + str(pw))
        self.stopped(self.submit("methods", pw.name, "all", USED="10098"), "iris: 1.5 node-h is above half")
        self.stopped(self.submit("methods", pw.name, "all", FILES=str(TL.MAX_FILES - LATER[1] + 1)), "with this run, scratch would be above")
        self.stopped(self.submit("methods", pw.name, "all", KIB=str(TL.MAX_KIB - LATER[0] + 1)), "with this run, scratch would be above")

    def test_the_tests_the_environment_the_code_and_the_inputs(self):
        every = f"not passed: {' '.join(TESTS)}; nothing was submitted"
        self.stops(every, TRC="1", TOUT="FAILED (failures=1)", made=True)
        self.stops(every, NTEST="1", made=True)
        self.stops(every, TOUT="OK (skipped=1)", made=True)
        self.stops("after the tests: the clone is not clean", LITTER="1", made=True)
        self.stops("the environment is not version 2's central's", src=TL.subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')), made=True)
        self.stops("code.sha256 is ", src=self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"), made=True)
        for x in ("input", "clouds", "run"):
            (self.stored / x).rename(self.stored / "away")
            self.stops("an input or a stored run of test D is missing or another one", made=True)
            (self.stored / "away").rename(self.stored / x)
        (self.stored / "run").write_text("another\n")
        self.stops("an input or a stored run of test D is missing or another one", made=True)

    def test_the_code_must_be_on_main(self):
        self.git("checkout", "-q", "-b", "side")
        try:
            self.commit()
            c = self.git("rev-parse", "HEAD")
            self.git("checkout", "-q", "main")
            self.stops(f"{c} is not on main", src=self.script().replace(self.fake_c, c), made=True)
        finally:
            self.git("checkout", "-q", "main")
            self.git("branch", "-D", "side")

    def test_the_submission_and_the_arguments(self):
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n sr_test0", SBRC="1", SBOUT=x, made=True)
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="01:30:00", made=True)
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug", made=True)
        self.stops("release 777", cancelled="scancel 777", RELRC="1", made=True)
        self.stops("signal", cancelled="scancel 777", SIG="1", made=True)
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        for a in ((), ("submit",), ("submit", "test0", "all"), ("submit", "methods"), ("submit", "methods", "all"), ("submit", "methods", GOOD), ("submit", "test0", GOOD),
                  ("submit", "methods", OTHER, "all"), ("submit", "methods", GOOD, "1"), ("submit", "test0", GOOD, "all"), ("submit", "methods", GOOD, "all", "repeat"),
                  ("submit", "methods", GOOD, "repeat", "x"), ("fetch", "methods", GOOD)):
            r = self.sh(self.script(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        self.assertEqual(list(self.ps.iterdir()), [])

    def test_the_constants_and_the_generated_files(self):
        self.assertEqual({t: int(n) for t, n in TESTS.items()},
                         {f.stem: len(re.findall(r"^    def test_", f.read_text(), re.M)) for f in (self.repo / MK.CODE).glob("test_*.py")})
        for n, b in GEN.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        self.assertIn(f"\nSL_SHA={sha(GEN['submit_remote.sh'])}\n", GEN["connect_round2.sh"].decode())
        self.assertIn(f"\nSR_SHA={sha(GEN['fetch_remote.sh'])}\n", GEN["connect_round2_fetch.sh"].decode())
        self.assertEqual(SUBMIT.count(f"\nC={MK.C} "), 1)
        copy, probe = MK.LOOP / "cluster-copy-20261226", (self.repo / MK.CODE / "sr_probe.py").read_text()   # the cluster file's path and sum against the copy's own records
        to = re.search(r"^DEST=(\S+)$", (copy / "submit_remote.sh").read_text(), re.M).group(1)
        row = dict(zip(*(x.split("\t") for x in (copy / "files.tsv").read_text().splitlines())))
        self.assertEqual(re.findall(r'^CLOUDS = "(.*)"$', probe, re.M), [f"{to}/{row['path']}"])
        self.assertIn(f'\nCLOUDS_SHA256 = "{row["sha256"]}"', (self.repo / "nd-unfolding/loop_tests/lp_probe.py").read_text())
        for n, b in GEN.items():
            code = re.sub(r"(^|\s)#.*", "", b.decode(), flags=re.M).replace("W's unpack_loopw.py; do not hand-edit", "")
            self.assertIsNone(re.search(r"loopw|loop_w|wf_|log-w|w_first_fit|@[A-Z]+@|…", code), n)
        code = re.sub(r"(^|\s)#.*", "", GEN["fetch_remote.sh"].decode(), flags=re.M)
        self.assertNotRegex(code, r"\b(rm|mv|cp|mkdir|touch|tee|sbatch|scancel|srun|chmod|ln|git|python3?)\b")
        self.assertEqual(set(re.findall(r">[^\s;|)]*", re.sub(r'"[^"]*"|\'[^\']*\'', '""', code))), {">&1", ">&2", ">&3", ">/dev/null"})


class Fetch(Base):
    def setUp(self):
        super().setUp()
        self.pw, self.n = self.ps / GOOD, 0
        self.run_ = self.pw / "run"
        (self.pw / "code").mkdir(parents=True)
        self.write("sent.sha256", b"0  fence.txt\n")
        self.put = {}
        for j, products in self.products.items():
            log, tids = f"log-{j}", [Path(f).stem for f in products]
            put = {n: f"SECRET {n}\n".encode() for n in (*products, f"{log}/controls.json")}
            put |= {"manifest.json": b'{"made": "up"}\n', "prep/columns.json": b'{"made": "up"}\n', f"{log}/DONE": b'{"controls_pass": true}\n', f"{log}/todo.txt": "".join(f"{t}\n" for t in tids).encode()}
            if j == "methods":
                put["case.json"] = b'{"case": "made up"}\n'
            put[f"{log}/SHA256SUMS"] = "".join(f"{sha(put[n])}  {n}\n" for n in products).encode()
            self.put[j] = put
            for n, b in put.items():
                self.write(f"run/{n}", b)
            self.write(f"job-{j}.jobid", b"777\n")
            self.write(f"run/queues/{j}.tsv", ("# made up\n" + "".join(f"{t}\tx\n" for t in tids)).encode())
            self.write(f"run/{log}/controls.log", b'{"control": "sums", "failed": 0}\n')
            for t in tids:
                self.write(f"run/{log}/{t}.start", b"1\n")
                self.write(f"run/{log}/{t}.end", b"2\n")
                self.write(f"run/{log}/tasks/{t}.time", b"\tMaximum resident set size (kbytes): 123\n\tExit status: 0\n")
                self.write(f"run/{log}/tasks/{t}.log", b"SECRET\n")
        self.write("run/prep/columns.npz", b"SECRET columns\n")
        for n in (777, 778):
            self.write(f"logs/job-{n}.out", f"[sr] out {n}\n== TAR\nOK a line of the job\n".encode())
            self.write(f"logs/job-{n}.err", b"[sr] err\n")

    def write(self, name, b):
        f = self.pw / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)

    def fetch(self, job="methods", *a, ps=None, edits=()):
        """The remote script on the made-up scratch; returns the launcher's OUT folder with what it keeps."""
        t = TL.subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={ps or self.ps}\n"), *edits)
        self.n += 1
        out = self.d / f"out{self.n}"
        out.mkdir()
        r = subprocess.run(["bash", "-s", *(a or ("fetch", GOOD, job))], input=t.encode(), capture_output=True, timeout=120,
                           env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d)})
        for n, b in (("s.out", r.stdout), ("s.err", r.stderr), ("s-rc.txt", f"{r.returncode}\n".encode())):
            (out / n).write_bytes(b)
        return out, r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, out, job="methods", pw=GOOD):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_round2.py"), str(out), pw, job], capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode, r.stdout

    def nothing(self, why, job="methods", **kw):
        out, rc, tar, log = self.fetch(job, **kw)
        self.assertEqual((rc, tar), (3, b""), log[-1500:])
        self.assertIn(f"FETCH-ERROR {why}", log)
        rc, said = self.unpack(out, job)
        self.assertEqual((rc, said.splitlines()[-1]), (2, "STOP the fetch did not end well (rc 3)"))
        self.assertFalse((out / "files").exists())

    def test_each_job_round_trips(self):
        for f in self.pw.rglob("*"):
            if f.is_file():
                os.utime(f, ns=(10**18, f.stat().st_mtime_ns))
        before = {f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}
        for j, n in (("test0", 58), ("methods", 43)):
            out, rc, tar, log = self.fetch(j)
            self.assertEqual(rc, 0, log[-1500:])
            self.assertIn(f"job=sr_{j}\n", log)
            rc, said = self.unpack(out, j)
            self.assertEqual(rc, 0, said[-1500:])
            new = out / "files" / GOOD / "run"
            self.assertEqual({str(f.relative_to(new)): f.read_bytes() for f in new.rglob("*") if f.is_file()}, self.put[j])
            self.assertNotIn("SECRET", log + said)
            self.assertRegex(said, rf"\nPASS {n + 6 + (j == 'methods')} files, \d+ bytes, the same sha256 at both ends, in \S+/files; tar sha256 {sha(tar)}\n\Z")
            self.assertEqual({f.stat().st_mode & 0o777 for f in (out / "files").rglob("*") if f.is_file()}, {0o400})
            self.assertEqual(said.count("start=1 end=2 Maximum resident set size (kbytes)=123;Exit status=0;\n"), n)
            self.assertIn("| [sr] out 777\n", said)
            self.assertEqual(self.unpack(out, j)[0], 2)  # only once
            other = "test0" if j == "methods" else "methods"
            shutil.rmtree(out / "files")
            self.assertEqual(self.unpack(out, other)[0], 2)  # not under the other job's name
        self.assertEqual({f.stat().st_atime_ns for f in before if f.suffix == ".npz"}, {10**18})
        self.assertEqual({f: f.stat().st_mtime_ns for f in self.pw.rglob("*") if f.is_file()}, before)  # nothing new, nothing changed

    def test_a_job_that_did_not_end_sends_its_logs_only(self):
        t = Path(self.products["methods"][2]).stem
        (self.run_ / "log-methods/DONE").unlink()
        (self.run_ / f"log-methods/{t}.end").unlink()
        self.write(f"run/log-methods/tasks/{t}.log", b"the last error\n")
        self.write("run/log-methods/STOP", b"why it stopped\n")
        self.write("job-methods-repeat.jobid", b"778\n")
        out, rc, tar, log = self.fetch()
        self.assertEqual((rc, tar), (5, b""), log[-800:])
        rc, said = self.unpack(out)
        self.assertEqual((rc, said.splitlines()[-1]), (5, "LOGS ONLY: the job has no DONE, no product came home"))
        for x in (f"| -- {t}, last lines of its log\n| the last error\n", "| why it stopped\n", "| [sr] out 778\n"):
            self.assertIn(x, said)
        self.assertNotIn("SECRET", said)
        self.assertEqual(self.fetch("test0")[1], 0)  # the other job's products are its own

    def test_anything_else_sends_nothing(self):
        some, log = self.products["methods"][3], self.run_ / "log-methods"
        f = self.run_ / some
        for mark in ("STOP", "FAILED"):
            (log / mark).write_text("x\n")
            self.nothing("DONE beside STOP or FAILED")
            (log / mark).unlink()
        f.write_bytes(b"changed\n")
        self.nothing(f"{some}: sha256 {sha(b'changed' + bytes([10]))}, not the listed ")
        f.unlink()
        self.nothing(f"{some}: not a regular file")
        self.write("elsewhere", self.put["methods"][some])
        f.symlink_to(self.pw / "elsewhere")
        self.nothing(f"{some}: a link")
        f.unlink()
        f.write_bytes(self.put["methods"][some])
        for x in ("prep/columns.json", "case.json", "log-methods/controls.json"):
            (self.run_ / x).unlink()
            self.nothing(f"{x}: not a re")
            self.write(f"run/{x}", self.put["methods"][x])
        text = self.put["methods"]["log-methods/SHA256SUMS"].decode()
        row = text.splitlines(keepends=True)[0]
        for new in (text + row, text.replace("runs/", "runs/../", 1), text.replace("  ", " ", 1), text + "x\n"):
            (log / "SHA256SUMS").write_text(new)
            self.nothing("SHA256SUMS: a bad row, or a name twice")
        (log / "SHA256SUMS").write_text(text.replace(row, ""))
        self.nothing("the job's list names 42 files, not the 43 of its runs")
        (log / "SHA256SUMS").write_text(text)
        n = sum(len(b) for b in self.put["methods"].values())
        self.assertEqual(self.fetch(edits=[("\nLIMIT=900000000\n", f"\nLIMIT={n}\n")])[1], 0)
        self.nothing(f"the total is over {n - 1} bytes", edits=[("\nLIMIT=900000000\n", f"\nLIMIT={n - 1}\n")])

    def test_usage_and_what_unpack_refuses(self):
        for a in (("fetch", GOOD), ("fetch", GOOD, "x"), ("fetch", OTHER, "test0"), ("fetch", GOOD, "test0", "x"), ("submit", GOOD, "test0"), ("fetch", "round2-20270103T080000Z", "test0")):
            _, rc, tar, log = self.fetch("", *a)
            self.assertEqual((rc, tar), (2, b""), a)
            self.assertIn("STOP ", log)
        some = self.products["methods"][3]
        out, _, tar, log = self.fetch()

        def refused(why, tar=tar, log=log):
            self.n += 1
            new = self.d / f"out{self.n}"
            new.mkdir()
            for n, b in (("s.out", tar), ("s.err", log.encode()), ("s-rc.txt", b"0\n")):
                (new / n).write_bytes(b)
            rc, said = self.unpack(new)
            self.assertEqual(rc, 2, said[-500:])
            self.assertIn(why, said.splitlines()[-1])
            self.assertFalse((new / "files").exists())
        head, rows = log.rsplit("\n== TAR\n", 1)
        one = re.search(r"OK \S+ \d+ log-methods/todo\.txt\n", rows).group(0)
        n = len(self.put["methods"])
        refused("the log's list is not the job's products and its small files", log=head + "\n== TAR\n" + rows.replace(one, "").replace(f"files={n}", f"files={n - 1}"))
        refused("not the bytes that were read at NERSC", tar=tar.replace(f"SECRET {some}".encode(), f"SECREX {some}".encode(), 1))
        a, b = self.put["methods"][some], self.put["methods"][some].replace(b"SECRET", b"SECREX")
        refused("a product is not the one that the job listed", tar=tar.replace(a, b), log=log.replace(f"OK {sha(a)} ", f"OK {sha(b)} "))
        for x in ((GOOD, "x"), (OTHER, "methods")):
            self.assertEqual(self.unpack(out, x[1], x[0])[0], 2)

    def test_the_reader_gives_the_same_answer_on_the_copy(self):
        """The made-up runs of the code's own tests, fetched and unpacked, then read by the real reader."""
        sys.path.insert(0, f"{REPO}/{MK.CODE}")
        import test_sr_read as TR
        R = TR.Read
        R.setUpClass()
        ps, run = self.d / "ps-whole", R.out
        for j in self.products:
            (run / f"log-{j}/todo.txt").write_text(self.put[j][f"log-{j}/todo.txt"].decode())
        shutil.copytree(self.pw, ps / GOOD, ignore=lambda d, n: ["run"] if Path(d) == self.pw else [])
        shutil.copytree(run, ps / GOOD / "run")
        for j in self.products:
            out, rc, _, log = self.fetch(j, ps=ps)
            self.assertEqual(rc, 0, log[-1500:])
            rc, said = self.unpack(out, j)
            self.assertEqual(rc, 0, said[-1500:])
            self.assertEqual(R.read(j, self.d / f"read-{j}", run=out / "files" / GOOD / "run"), (0, f"read: {self.d}/read-{j}/result.txt\n"))
            for n in ("result.txt", "result.json"):
                self.assertEqual((self.d / f"read-{j}" / n).read_bytes(), (R.to / j / n).read_bytes())


@unittest.skipUnless(sys.platform == "linux", "the stand-ins are for the fleet's launcher")
class Launchers(TL.Launchers):
    S, F = "connect_round2.sh", "connect_round2_fetch.sh"
    CASE = "3-13\n" + "0a" * 16 + "\n"
    SIGNED = sha(CASE.encode())
    CALLS = {S: [(("submit", "methods", GOOD, SIGNED), "submit_remote.sh", f"submit methods {GOOD} 3-13", 60)] + [(("submit", *a), "submit_remote.sh", " ".join(("submit", *a)), 60) for a in
                 (("test0",), ("test0", GOOD, "repeat"), ("methods", GOOD, "repeat"))],
             F: [(("fetch", GOOD, j), "fetch_remote.sh", f"fetch {GOOD} {j}", 10) for j in ("test0", "methods")]}

    def setUp(self):
        super().setUp()
        for x in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / x, self.q / x)
        (self.d / "bin/df").write_text(f'#!/bin/bash\n[ "$*" = "-P -k {self.d}" ] || exit 1\necho head\necho "x 1 1 $(cat {self.d}/free) 1% /"\n')
        (self.d / "bin/df").chmod(0o755)
        (self.d / "free").write_text("19531250\n")
        (self.d / "case.txt").write_text(self.CASE)
        (self.d / "closed.tsv").write_text(f"must\t/x\nif-there\t{self.out}\n")

    def launcher(self, name):
        with mock.patch.object(TL, "PKG", PKG):
            con = super().launcher(name)  # it points the stop file into the test's folder, and asks that there is one
        k, f = ("CLOSED", "closed.tsv") if name == self.F else ("CASEFILE", "case.txt")
        t, n = re.subn(rf"\n{k}=/\S+\n", f"\n{k}={self.d}/{f}\n", con.read_text())
        self.assertEqual(n, 1)
        con.write_text(t)
        return con

    def test_what_each_sends(self):
        with mock.patch.object(TL, "PKG", PKG):
            super().test_what_each_sends()

    def test_the_case_is_sent_and_nowhere_recorded(self):
        con, salt = self.launcher(self.S), "\n" + "5b" * 20 + "\n"
        for case in CASES:
            (self.d / "case.txt").write_text(case + salt)
            signed = sha((case + salt).encode())
            said = [self.call(con, "submit", "methods", GOOD, signed, *more) for more in (("--check-only",), ())]
            self.assertEqual([r.returncode for r in said], [0, 0], said[0].stdout)
            self.assertTrue((self.d / "sent-args").read_text().endswith(f" bash -s submit methods {GOOD} {case}\n"))
            kept = {f.name: f.read_text() for f in self.out.rglob("*") if f.is_file()}
            self.assertEqual(kept["remote-commands.txt"], f"s saul.nersc.gov exec timeout -k 60 900 nice -n 19 bash -s submit methods {GOOD} {signed} (the case in the file with this sha256)\n")
            for text in (*kept.values(), *(r.stdout + r.stderr for r in said)):
                self.assertNotRegex(text, rf"{GOOD} {case}\s")
                self.assertNotIn(salt.strip(), text)
            shutil.rmtree(self.out)
        (self.d / "connects").unlink()
        for text in ("1" + salt, "all\n", "all\n" + "5b" * 15 + "\n", "all" + salt + "x\n", "all; ls" + salt, "all" + salt[:-1]):
            (self.d / "case.txt").write_text(text)
            self.assertIn("REFUSED: the case file is not a case and a random line", self.call(con, "submit", "methods", GOOD, sha(text.encode())).stdout, text)
            self.assertIn("REFUSED: the case file is missing or not the signed one", self.call(con, "submit", "methods", GOOD, self.SIGNED).stdout)
        (self.d / "case.txt").unlink()
        self.assertIn("REFUSED: the case file is missing or not the signed one", self.call(con, "submit", "methods", GOOD, self.SIGNED).stdout)
        self.assertFalse((self.d / "connects").exists())
        r = self.call(con, "submit", "test0")  # the first job needs no case file
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("only the small .txt files may go into git; s.out and s.err stay here", r.stdout.splitlines()[-1])
        self.assertIn("only the small .txt files may, s.err may not", (PKG / self.F).read_text())
        self.assertEqual((PKG / self.S).read_text().count("\nCASEFILE=/home/agent/ibu-chi-data/round2-closed/case.txt\n"), 1)

    def test_what_each_refuses(self):
        for name, calls in self.CALLS.items():
            con = self.launcher(name)
            a = calls[0][0]
            for why, kw, b in (("the token is not a cov2d ack token", {"token": "NO-TOKEN"}, a), ("no held cov2d window", {"token": "ACK-COV2D-OTHER"}, a),
                               *(("usage", {}, b) for b in ((*a, "x"), a[:1], a[:2], (*a, "--check-only", "--check-only"), ("--check-only",), ("submit", "methods", OTHER, self.SIGNED), ("submit", "test0", GOOD),
                                                            ("submit", "methods", GOOD, "all"), ("submit", "methods", GOOD, self.SIGNED, "repeat"), ("submit", "test0", self.SIGNED), ("submit", "methods", GOOD), ("submit", "methods", GOOD, "again"), ("fetch", OTHER, "test0"), ("fetch", GOOD, "x"),
                                                            ("fetch", f"{GOOD}; ls", "test0"), ("results", GOOD, "test0")))):
                r = self.call(con, *b, **kw)
                self.assertNotEqual(r.returncode, 0, b)
                self.assertIn(f"REFUSED: {why}", r.stdout, b)
            (self.d / "stop").touch()
            self.assertIn(f"REFUSED: {self.d}/stop exists", self.call(con, *a).stdout)
            (self.d / "stop").unlink()
        for f, text, why in (("free", "19531249", "[19531249] KiB free at home, under 19531250 (20 GB)"),
                             ("closed.tsv", f"must\t{self.out}-2\n", f"{self.out} is not on the closed list")):
            keep = (self.d / f).read_text()
            (self.d / f).write_text(text)
            self.assertIn(f"REFUSED: {why}", self.call(con, *a).stdout)
            (self.d / f).write_text(keep)
        self.assertFalse((self.d / "connects").exists() or self.out.exists())
        self.assertEqual((PKG / self.F).read_text().count("\nOUTROOT=/home/agent/ibu-chi-data/round2-closed\n"), 1)


if __name__ == "__main__":
    unittest.main()
