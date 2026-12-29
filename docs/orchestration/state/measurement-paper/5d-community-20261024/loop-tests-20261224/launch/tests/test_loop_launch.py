#!/usr/bin/env python3
"""Tests of the loop tests' login and fetch scripts. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_loop_launch.py [-v]     (outside the repository: LOOP_REPO=<a clone with main>;
                                                   LOOP_PYPATH=<folders with scikit-learn and others that this Python lacks>)

After the larger-tree test's and the missed-event test's (launch-lt-sizes/tests, launch-rest/tests). The login scripts run for real on a made-up
scratch with stand-in Slurm commands, against a made-up repository that holds the real files of commit C. Only the scratch path, the address of
the repository, C, the inputs, the networks' library, the Python's folder and its versions are changed. LOOP_REAL names the test files that
run for real in one test (default: two short ones, or one where PyTorch is missing); elsewhere a stand-in answers for them.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = os.environ.get("LOOP_REPO") or str(PKG.parents[6])
PYPATH = os.environ.get("LOOP_PYPATH", "")
sys.path.insert(0, str(PKG))
import mk_loop as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
LP = "nd-unfolding/loop_tests"
VERS = subprocess.run([sys.executable, "-c", 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", '
                       'numpy.__version__, "lightgbm", lightgbm.__version__)'], capture_output=True, text=True,
                      env={**os.environ, "PYTHONPATH": PYPATH}).stdout.strip()
FAKE_LGB = not VERS  # LightGBM may be missing here, as on GitHub: then the stand-in answers for the versions
VERS = VERS or "python 0 numpy 0 lightgbm 0"
TORCH = subprocess.run([sys.executable, "-c", "import torch"], capture_output=True, env={**os.environ, "PYTHONPATH": PYPATH}).returncode == 0
REAL = os.environ.get("LOOP_REAL", "test_lp_prep test_net_estimator" if TORCH else "test_lp_prep")
GIT = shutil.which("git")
LIMIT = {"trees": "02:00:00", "nets": "01:30:00"}  # each other's in lp_design.py: loop_trees also repairs test D
HEAD, TAIL = (PKG / "submit_head.sh").read_text(), (PKG / "submit_tail.sh").read_text()
C = re.search(r"\nC=([0-9a-f]{40}) ", HEAD).group(1)
TESTS = dict(x.split(":") for x in re.search(r"\nfor t in (.*); do\n", TAIL).group(1).split())
MAX_KIB, MAX_FILES = 19756849561, 9200000
GOOD = "loop139-20261230T080000Z"


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


def blob(path):
    return subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{C}:{path}"], capture_output=True, check=True).stdout


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.repo = cls.base / "repo"
        cls.repo.mkdir()
        files = (PKG / "files.txt").read_text().split()
        tar = subprocess.run([GIT, "-C", REPO, "archive", C, "--", *files], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(cls.repo)], input=tar, check=True)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), *a], check=True)
        cls.fake_c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        cls.gen = MK.generate(REPO)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm, self.torch, self.clouds = self.d / "ps", self.d / "shm", self.d / "torch", self.d / "clouds.npz"
        for x in (self.ps, self.shm, self.torch, self.d / "bin", self.d / "in"):
            x.mkdir()
        self.clouds.write_text("made up")
        n = len((PKG / "inputs.txt").read_text().split())
        for i in range(n):
            (self.d / "in" / str(i)).write_text("made up")
        self.inputs = "".join(f"{self.d}/in/{i}\n" for i in range(n))
        row = ('echo "JobId=777 JobName=${JN:-loop_first} Account=m5425 TimeLimit=${TLIM:-01:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} '
               'JobState=PENDING Reason=${WHY:-JobHeldUser} x"')
        counts = " ".join(f"*{t}) n={k} ;;" for t, k in TESTS.items())
        for name, b in {
                "squeue": 'echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then printf "%s" "$SQ2"; else printf "%s" "${SQ:-}"; fi',
                "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                "lfs": f'echo "      /pscratch ${{KIB:-{MAX_KIB - 6815744}}}  21474836480 32212254720       - ${{FILES:-{MAX_FILES - 950}}}  10000000 11000000       -"',
                "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
                "scancel": 'echo "scancel $*" >> "$T/calls"',
                "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{RELRC:-0}}"; fi; [ -z "${{SIG:-}}" ] || kill -TERM "$(cat "$T/pid")"; {row}',
                "python3": 'case "$*" in *run_tests.py*) echo "$PYTHONPATH|$MKL_DYNAMIC|${*: -1}" >> "$T/paths"; case " ${REAL:-} " in *" ${*: -1} "*) ;; *) '
                           f'case "$*" in {counts} esac; [ -z "${{LITTER:-}}" ] || echo x > litter.txt; [ -z "${{TBODY:-}}" ] || echo "$TBODY"; '
                           'echo "Ran ${NTEST:-$n} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;; esac ;; esac\n'
                           + (f'case "$*" in *"numpy, scipy, lightgbm"*) echo "{VERS}"; exit 0 ;; esac\n' if FAKE_LGB else "") +
                           f'export PYTHONPATH="${{PYTHONPATH:+$PYTHONPATH:}}{PYPATH}"\nexec {sys.executable} "$@"'}.items():
            (self.d / "bin" / name).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / name).chmod(0o755)

    def script(self):
        old, new = (PKG / "inputs.txt").read_bytes(), self.inputs.encode()
        return subst(self.gen["submit_remote.sh"].decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"),
                     ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"), (f"\nC={C} ", f"\nC={self.fake_c} "),
                     ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                     ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                     ("\nTORCH=/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311 ", f"\nTORCH={self.torch} "),
                     (f"\nCLOUDS={PS}/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz ", f"\nCLOUDS={self.clouds} "),
                     (MK.sha(old), MK.sha(new)), (old.decode(), new.decode()))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "LT_", "MET_", "LP_", "LOOP_", "MKL_", "OMP_"))}
        return subprocess.run(["bash", "-s", *argv], input=f"echo $$ > {self.d}/pid\n{src}", capture_output=True, text=True, timeout=600,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def stopped(self, r, why, cancelled=None):
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])


class First(Base):
    def clear(self):  # two trials in one second would get the same folder name
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        for x in ("calls", "asked", "paths"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, src=None, keep=False, **env):
        if not keep:
            self.clear()
        r = self.sh(src or self.script(), "submit", **env)
        self.stopped(r, why, cancelled)
        return r

    def test_a_good_submit_then_the_job_script(self):
        """The test files of LOOP_REAL run for real, from the clone. The job script takes the pin, name, limit, fence, manifest and queue, and
        refuses at the missing inputs."""
        r = self.sh(self.script(), "submit", REAL=REAL, SQ="1 other_job RUNNING\n", LP_SMOKE="1", OMP_NUM_THREADS="7")
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        for t, n in TESTS.items():
            self.assertRegex(r.stdout, rf"TEST {t} rc=0 seconds=\d+: Ran {n} tests in \S+ OK\n")
        self.assertIn("login env: LP_SMOKE unset here\n", r.stdout)
        self.assertIn("login env: OMP_NUM_THREADS unset here\n", r.stdout)
        self.assertIn(f"cluster file bytes=7 {self.clouds}\n", r.stdout)
        got = {x.split("|")[2]: x.split("|")[:2] for x in (self.d / "paths").read_text().splitlines()}  # torch is on the path of the networks' tests alone
        self.assertEqual({t: v[1] for t, v in got.items()}, {t: "FALSE" if t in ("test_net_estimator", "test_lp_net") else "" for t in TESTS})
        self.assertEqual({t for t, v in got.items() if str(self.torch) in v[0].split(":")}, {"test_net_estimator", "test_lp_net"})
        pw, = self.ps.iterdir()
        w, out = pw / "code", pw / "run"
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "-q regular", "-t 01:00:00", "-J loop_first", f"--chdir {pw} ",
                  f"{w}/{LP}/sbatch_lp.sh first {w} {self.fake_c} {out}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|loop_first|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertFalse((w / "not-listed.txt").exists())
        self.assertEqual(list(self.shm.iterdir()), [])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw}\n")  # what the job inherits: its temporary files stay in PW
        self.assertEqual(sorted(str(x.relative_to(out)) for x in out.rglob("*") if x.is_file()),
                         ["fence.txt", "manifest.json", "queues/first.tsv", "queues/trees.tsv"])
        job, env = (w / LP / "sbatch_lp.sh").read_text(), {"LP_SMOKE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        j = self.sh(job, "first", str(w), self.fake_c, str(out), **env)
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[lp] refusing: the preflight", j.stderr)
        self.assertIn(f"FileNotFoundError: [Errno 2] No such file or directory: '{(PKG / 'inputs.txt').read_text().split()[0]}'", j.stderr)
        j = self.sh(job, "first", str(w), self.fake_c, str(out), SQ="met_main|PENDING|5\n", **env)
        self.assertIn("refusing: fenced jobs (met_*) are queued or running", j.stderr)

    def test_without_the_cluster_file(self):
        """Only test D needs it: its absence is said and stops nothing."""
        self.clouds.unlink()
        r = self.sh(self.script(), "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn("cluster file: NOT THERE, test D will stop", r.stdout)

    def test_the_queue_and_the_room(self):
        for name in ("met_main", "cov2d_x", "loop_first", "loop_nets"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 4.5 node-h is above half", USED="10092")
        self.stops("the scratch room is under", FILES="9999051")
        self.stops("with this run, scratch would be above", FILES=str(MAX_FILES - 949))
        self.stops("with this run, scratch would be above", KIB=str(MAX_KIB - 6815743))
        self.assertEqual(list(self.ps.iterdir()), [])  # each stops before it makes a folder
        self.stops("fenced jobs are queued or running: 6 met_dry", SQ2="6 met_dry PENDING\n")  # it came during the tests
        self.assertEqual(len((self.d / "asked").read_text().split()), 2)
        self.clear()
        (self.ps / "loop139-20261228T000000Z/run/log-first").mkdir(parents=True)
        self.stops("a first job of these tests has already started", keep=True)

    def test_the_test_files_and_the_environment(self):
        every = f"not passed: {' '.join(TESTS)}; nothing was submitted"
        r = self.stops(every, TRC="1", TOUT="FAILED (failures=1)", TBODY="FAIL: test_a (m.A.test_a)\n======\nFAIL: test_a (m.A.test_a)\nwhy a")
        self.assertEqual(r.stdout.count("why a"), len(TESTS))
        self.stops(every, NTEST="1")
        self.stops(every, TOUT="OK (skipped=1)")  # such as the networks' test without torch
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("the environment is not version 2's central's", src=subst(self.script(), (f'ENV_WANT="{VERS}"', 'ENV_WANT="python 3.9"')))
        self.torch.rmdir()
        self.stops(f"no {self.torch}")

    def test_a_missing_input_or_changed_code(self):
        (self.d / "in/3").unlink()
        self.stops("no input ")
        (self.d / "in/3").write_text("x")
        self.stops("code.sha256 is ", src=self.script().replace("  nd-unfolding/xsec_nd.py\n", "  nd-unfolding/xsec_ne.py\n"))

    def test_the_submission(self):
        for x in (" ", "777"):  # whatever a failed sbatch prints, the cancel is by name
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n loop_first", SBRC="1", SBOUT=x)
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="02:00:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_constants(self):
        """What the login scripts name is what the code at C names."""
        probe, job = blob(f"{LP}/lp_probe.py").decode(), blob(f"{LP}/sbatch_lp.sh").decode()
        self.assertEqual(re.search(r'\nCLOUDS = "([^"]+)"', probe).group(1), re.search(r"\nCLOUDS=(\S+)", HEAD).group(1))
        self.assertEqual(re.search(r"\nTORCH=(\S+)", job).group(1), re.search(r"\nTORCH=(\S+)", HEAD).group(1))
        r = subprocess.run([sys.executable, "-B", "-c", "import lp_probe as L, json; print(json.dumps([e['src'] for e in L.SOURCES]))"], check=True,
                           cwd=self.repo / LP, env={**os.environ, "PYTHONPATH": PYPATH}, capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout), (PKG / "inputs.txt").read_text().split())
        for t, n in TESTS.items():
            self.assertEqual(len(re.findall(r"^    def test_", blob(f"{LP}/{t}.py").decode(), re.M)), int(n), t)

    def test_the_generated_files(self):
        for n, b in self.gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        old = blob(MK.SMALL).decode().replace("small139", "loop139").splitlines()
        new = self.gen["connect_loop_first.sh"].decode().splitlines()
        self.assertEqual(len(old), len(new))
        self.assertEqual([b.strip()[:7] for a, b in zip(old, new) if a != b], ["# The l", "#   con", "#   con", "SL_SHA=", "SF_SHA=", 'RCMD="e'])


class Rest(Base):
    def setUp(self):
        super().setUp()
        r = self.sh(self.script(), "submit")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
        self.pw, = self.ps.iterdir()
        self.w, self.out = self.pw / "code", self.pw / "run"
        self.log = self.out / "log-first"
        (self.log / "tasks").mkdir(parents=True)
        self.first = self.queue("first")
        for t in self.first:
            (self.log / f"{t}.end").write_text("2\n")
        (self.log / "todo.txt").write_text("".join(t + "\n" for t in self.first))
        (self.log / "DONE").write_text('{"job": "first", "controls_pass": true}\n')
        (self.out / "stage.json").write_text("{}\n")
        self.seeds(3)
        self.reset()

    def queue(self, job):
        return [x.split("\t")[0] for x in (self.out / f"queues/{job}.tsv").read_text().splitlines() if not x.startswith("#")]

    def seeds(self, n):  # as lp_probe.py writes it
        (self.out / "rates.json").write_text(json.dumps({"seconds": {"today": 1.0}, "net_seeds": n, "peak_gib": 1.0, "pass": bool(n)}, indent=1) + "\n")

    def reset(self):
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        for m in LIMIT:
            (self.pw / f"job-{m}.jobid").unlink(missing_ok=True)

    def rest(self, name="submit_rest.sh"):
        t = subst((self.gen.get(name) or (PKG / name).read_bytes()).decode(), (f"\nP={PS}\n", f"\nP={self.ps}\n"))
        if name == "submit_rest.sh":
            t = subst(t, (f"\nC={C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                      ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"\n', f'\nENV_WANT="{VERS}"\n'))
        return t

    def submit(self, m, **env):
        return self.sh(self.rest(), "submit", self.pw.name, m, **{"JN": f"loop_{m}", "TLIM": LIMIT[m], **env})

    def files(self):
        return sorted(str(x) for x in self.pw.rglob("*") if ".git" not in x.parts)

    def stops(self, m, why, cancelled=None, writes=False, **env):
        self.reset()
        before = self.files()
        r = self.submit(m, **env)
        self.stopped(r, why, cancelled)
        if not (cancelled or writes):
            self.assertEqual(self.files(), before)

    def test_a_good_submit_of_each_and_the_job_script(self):
        for m, beside in (("trees", "loop_nets"), ("nets", "loop_trees")):
            (self.d / "calls").unlink(missing_ok=True)
            r = self.submit(m, SQ=f"1 other_job RUNNING\n2 {beside} PENDING\n")
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
            c = self.calls()
            self.assertEqual((len(c), c[1]), (2, "release 777"))
            for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "--exclusive", "-q regular", f"-t {LIMIT[m]}", f"-J loop_{m}", f"--chdir {self.pw} ",
                      f"{self.pw}/job-{m}.sh {m} {self.w} {self.fake_c} {self.out}"):
                self.assertIn(x, c[0])
            self.assertIn(f"777|loop_{m}|PENDING\nSUBMITTED job=777 PW={self.pw}\n", r.stdout)
            self.assertEqual((self.pw / f"job-{m}.jobid").read_text(), "777\n")
            self.assertIn(f"runs={ {'trees': 61, 'nets': 16}[m]} training seeds=3\n", r.stdout)
        # the real job script takes both calls: name, limit, fence, the first job's records and the queue's length pass; it refuses at the made-up stage record
        job = (self.pw / "job-trees.sh").read_text()  # sent along: newer than the clone's
        self.assertEqual([(self.pw / f"job-{m}.sh").read_bytes() for m in LIMIT], [(PKG.parents[6] / LP / "sbatch_lp.sh").read_bytes()] * 2)
        self.assertNotEqual(job, (self.w / LP / "sbatch_lp.sh").read_text())
        self.assertEqual((self.pw / "lp_repair.py").read_bytes(), (PKG.parents[6] / LP / "lp_repair.py").read_bytes())
        self.assertIn(f"\nREPAIR_SHA={MK.sha((self.pw / 'lp_repair.py').read_bytes())}\n", job)
        (self.log / "DONE").write_text(json.dumps({"controls_pass": True, "declaration_sha256": re.search(r"\nDECL=(\S+)", job).group(1)}))
        for m in LIMIT:
            j = self.sh(job, m, str(self.w), self.fake_c, str(self.out), LP_SMOKE="1", PYTHONDONTWRITEBYTECODE="1")
            self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
            self.assertIn("[lp] refusing: the preflight", j.stderr)
            self.assertFalse((self.out / f"log-{m}").exists())

    def test_two_seeds_and_no_test_d(self):
        self.seeds(2)
        (self.out / "prep").mkdir()
        (self.out / "prep/NO-D").write_text("made up\n")
        (self.log / "DONE").write_text('{"job": "first", "controls_pass": true, "tests_stopped": ["D"]}\n')
        self.stops("trees", "the first job had 9 runs, not 8")
        left = [t for t in self.first if "clusters" not in t]
        (self.log / "todo.txt").write_text("".join(t + "\n" for t in left))
        r = self.submit("nets")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn("test D stopped in the first job: made up\n", r.stdout)
        self.assertIn("runs=10 training seeds=2\n", r.stdout)
        self.assertFalse((self.pw / "lp_repair.py").exists())  # it goes with loop_trees only
        self.assertEqual(len(self.queue("nets")), 10)
        self.reset()
        (self.out / "prep/NO-D").rename(self.out / "prep/NO-D.first")  # loop_trees, submitted earlier, has repaired test D
        r = self.submit("nets")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn("test D stopped in the first job: made up\n", r.stdout)
        self.seeds(3)  # the queue of an earlier submit stays; with another number of seeds it stops
        self.stops("nets", "the nets queue is not 16 runs", writes=True)
        self.seeds(0)
        for m in LIMIT:
            self.stops(m, "rates.json allows [0] training seeds")

    def test_the_queue_and_the_room(self):
        for m, other in (("trees", "loop_trees"), ("nets", "loop_nets")):
            for name in ("met_main", "cov2d_x", "loop_first", other):
                self.stops(m, "fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
            self.stops(m, "with this run, scratch would be above", FILES=str(MAX_FILES - 649))
            self.stops(m, "with this run, scratch would be above", KIB=str(MAX_KIB - 1572863))
        self.stops("trees", "fenced jobs are queued or running: 6 met_dry", writes=True, SQ2="6 met_dry PENDING\n")
        self.stops("trees", "a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("trees", "iris: 2 node-h is above half", USED="10097")
        self.stops("nets", "iris: 1.5 node-h is above half", USED="10098")

    def test_the_job_script_that_is_sent(self):
        """Of an earlier submit that stopped after writing it, the file is there already; another one stops the submit."""
        js = self.pw / "job-nets.sh"
        js.write_text("x\n")
        self.stops("nets", f"{js} is not the reviewed job script", writes=True)
        self.assertEqual(js.read_text(), "x\n")
        js.write_bytes((PKG.parents[6] / LP / "sbatch_lp.sh").read_bytes())
        (self.pw / "lp_repair.py").write_text("x\n")
        self.stops("trees", f"{self.pw}/lp_repair.py is not the reviewed repair", writes=True)
        self.reset()
        r = self.submit("nets")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])

    def test_the_first_jobs_folder(self):
        def broken(m, why, path, text=None):
            keep = path.read_bytes() if path.exists() else None
            path.unlink(missing_ok=True) if text is None else path.write_text(text)
            self.stops(m, why)
            path.unlink(missing_ok=True) if keep is None else path.write_bytes(keep)
        broken("trees", f"{self.pw}/code.sha256 is not the first job's", self.pw / "code.sha256", "x\n")
        broken("trees", f"{self.out}/fence.txt is not the first job's", self.out / "fence.txt", "cov2d\n")
        broken("nets", "before: the clone is not clean", self.w / LP / "lp_probe.py", "x\n")
        broken("nets", f"no {self.pw}/job.jobid", self.pw / "job.jobid")  # the first submit stopped at its tests
        for m in LIMIT:
            broken(m, "the first job did not end well", self.log / "DONE", '{"controls_pass": false}\n')
        broken("trees", "the first job did not end well", self.log / "DONE")
        broken("trees", "the first job did not end well", self.log / "STOP", "x\n")
        broken("trees", "the first job did not end well", self.log / "FAILED", "x\n")
        broken("trees", "the first job did not end well", self.out / "stage.json")
        broken("nets", f"the first job's run {self.first[3]} never ended", self.log / f"{self.first[3]}.end")
        broken("trees", "rates.json allows [] training seeds", self.out / "rates.json")
        broken("trees", "no trees queue", self.out / "queues/trees.tsv")
        two = self.ps / "loop139-20200101T000000Z"  # another folder of this test, where this job was submitted
        two.mkdir()
        (two / "job-nets.jobid").write_text("5\n")
        self.stops("nets", f"this job was submitted before: {two}/job-nets.jobid")
        r = self.submit("trees")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])
        r = self.submit("trees")  # and nothing is submitted twice
        self.assertIn(f"STOP this job was submitted before: {self.pw}/job-trees.jobid", r.stdout)
        self.assertEqual(sum(c.startswith("sbatch ") for c in self.calls()), 1)

    def test_the_arguments_and_the_submission(self):
        for a in ((), ("submit",), ("submit", self.pw.name), ("submit", self.pw.name, "first"), ("submit", "loop139-x", "trees"), ("fetch", self.pw.name, "trees")):
            r = self.sh(self.rest(), *a)
            self.assertEqual((r.returncode, "STOP usage" in r.stdout), (2, True), a)
        for m in LIMIT:
            self.stops(m, "sbatch failed", cancelled=f"scancel -u josephrb -n loop_{m}", SBRC="1")
            self.stops(m, f"job 777 does not show TimeLimit={LIMIT[m]}", cancelled="scancel 777", TLIM="03:00:00")
        self.stops("trees", "job 777 is not one held regular CPU node", cancelled="scancel 777", WHY="Priority")

    STOP = "run lp_opL_nominal_s997000 stopped at a check or a fault in the code (rc=2)\n"

    def stopped_trees(self):
        """What loop_trees left at NERSC on 27 December 2026, made up."""
        self.log2 = self.out / "log-trees"
        (self.log2 / "tasks").mkdir(parents=True)
        (self.log2 / "STOP").write_text(self.STOP)
        (self.log2 / "SHA256SUMS").write_text("made up\n")
        (self.pw / "job-trees.jobid").write_text("5\n")
        (self.out / "prep").mkdir()
        (self.out / "prep/extras.npz.sha256").write_text("made up\n")

    def again(self, **env):
        return self.sh(self.rest(), "submit", self.pw.name, "trees2", **{"JN": "loop_trees2", "TLIM": "02:00:00", **env})

    def test_the_second_trees_job(self):
        self.stopped_trees()
        prep = self.out / "prep"

        def stops(why, cancelled=None, writes=False, **env):
            (self.d / "calls").unlink(missing_ok=True)
            (self.d / "asked").unlink(missing_ok=True)
            before = self.files()
            self.stopped(self.again(**env), why, cancelled)
            if not (cancelled or writes):
                self.assertEqual(self.files(), before)
        for f, text, why in ((self.log2 / "STOP", self.STOP + "run lp_x stopped\n", "loop_trees did not stop at the known check alone"),
                             (self.log2 / "STOP", None, "loop_trees did not stop at the known check alone"),
                             (self.log2 / "DONE", "x\n", "loop_trees did not stop at the known check alone"),
                             (self.log2 / "SHA256SUMS", None, "loop_trees did not stop at the known check alone"),
                             (self.pw / "job-trees.jobid", None, f"no {self.pw}/job-trees.jobid"),
                             (prep / "NO-D", "x\n", "test D was not repaired"), (prep / "extras.npz.sha256", None, "test D was not repaired")):
            keep = f.read_bytes() if f.exists() else None
            f.unlink(missing_ok=True) if text is None else f.write_text(text)
            stops(why)
            f.unlink(missing_ok=True) if keep is None else f.write_bytes(keep)
        for name in ("loop_trees", "loop_trees2", "loop_first", "met_x"):
            stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
        moved = self.out / "log-trees-first"
        moved.mkdir()
        stops(f"this job was submitted before: {moved}")
        moved.rmdir()
        (self.pw / "lp_from_one.py").write_text("x\n")
        stops(f"{self.pw}/lp_from_one.py is not the reviewed check", writes=True)
        (self.pw / "lp_from_one.py").unlink()
        stops("sbatch failed", cancelled="scancel -u josephrb -n loop_trees2", SBRC="1")
        (self.d / "calls").unlink()
        r = self.again(SQ="1 other_job RUNNING\n2 loop_nets PENDING\n")
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-800:])
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("-t 02:00:00", "-J loop_trees2 ", f"{self.pw}/job-trees2.sh trees {self.w} {self.fake_c} {self.out} again"):
            self.assertIn(x, c[0])
        self.assertIn("runs=61 training seeds=3\n", r.stdout)
        self.assertEqual((self.pw / "job-trees2.jobid").read_text(), "777\n")
        self.assertEqual((self.pw / "lp_from_one.py").read_bytes(), (PKG.parents[6] / LP / "lp_from_one.py").read_bytes())
        self.assertFalse((self.pw / "lp_repair.py").exists())
        self.assertIn(f"STOP this job was submitted before: {self.pw}/job-trees2.jobid", self.again().stdout)
        # the real job script takes the call; it refuses at the made-up stage record
        job = (self.pw / "job-trees2.sh").read_text()
        (self.log / "DONE").write_text(json.dumps({"controls_pass": True, "declaration_sha256": re.search(r"\nDECL=(\S+)", job).group(1)}))
        j = self.sh(job, "trees", str(self.w), self.fake_c, str(self.out), "again", LP_SMOKE="1", PYTHONDONTWRITEBYTECODE="1")
        # sent on stdin the script looks for lp_from_one.py beside <OUT>, where the login step put it
        self.assertEqual(j.returncode, 2, j.stdout + j.stderr)
        self.assertIn("[lp] refusing: the preflight", j.stderr)

    def test_the_fetch_of_the_second_trees_job(self):
        self.stopped_trees()
        self.log2.rename(self.out / "log-trees-first")
        (self.log2 / "tasks").mkdir(parents=True)
        (self.pw / "job-trees2.jobid").write_text("9\n")
        said = '[lp] from one: {"task": "made up"}\n'
        for x, text in (("out", said), ("err", "")):
            (self.pw / f"logs/job-9.{x}").write_text(text)
        (self.log2 / "finished.log").write_text("made up: finished\n")
        t = self.queue("trees")[0]
        (self.log2 / f"{t}.start").write_text("1\n")
        (self.log2 / "tasks" / f"{t}.log").write_text("the last error\n")
        r = self.sh(self.rest("fetch_rest.sh"), "fetch", self.pw.name, "trees2")
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        for x in ("job=loop_trees2\n", said, "made up: finished\n", f"-- {t}, last lines of its log\nthe last error\n", "== ABSENT run/log-trees/STOP\n",
                  " run/log-trees-first/STOP\n"):
            self.assertIn(x, r.stdout)

    def test_the_fetch(self):
        old, new, secret = self.rest("fetch_remote.sh"), self.rest("fetch_rest.sh"), "NOT PRINTED\n"
        (self.out / "queues/nets.tsv").write_text("# made up\nlp_a\tx\nlp_b\tx\n")
        time = "\tMaximum resident set size (kbytes): 123\n\tExit status: 0\n"
        for m, job in (("first", "777"), ("trees", "778"), ("nets", "779")):
            log = self.out / f"log-{m}"
            (log / "tasks").mkdir(parents=True, exist_ok=True)
            (self.pw / ("job.jobid" if m == "first" else f"job-{m}.jobid")).write_text(job + "\n")
            for x in ("out", "err"):
                (self.pw / f"logs/job-{job}.{x}").write_text(f"[lp] {m} {x}\n")
            (log / "controls.log").write_text(f"the controls of {m}\n")
            (log / "controls.json").write_text(secret)  # the names of the runs that failed stay there until the director rules
            ids = self.queue(m)
            for t in ids:
                (log / f"{t}.start").write_text("1\n")
                (log / f"{t}.end").write_text("2\n")
                (log / "tasks" / f"{t}.time").write_text(time)
                (log / "tasks" / f"{t}.log").write_text(secret)
            (log / f"{ids[-1]}.end").unlink()
            (log / "tasks" / f"{ids[-1]}.log").write_text("the last error\n")
        for x in ("run/runs/today/gibuu/a.npz", "run/prep/extras.npz", "run/stage/a.npz"):
            (self.pw / x).parent.mkdir(parents=True)
            (self.pw / x).write_text(secret)
        (self.out / "prep/NO-D").write_text("why D stopped\n")
        for m in ("first", "trees", "nets"):
            r = self.sh(old if m == "first" else new, "fetch", self.pw.name, m)
            if m != "first":  # the later jobs' own one prints what the first one's did, and finished.log
                was = self.sh(old, "fetch", self.pw.name, m)
                cut = lambda t: [x for x in t.splitlines() if not x.startswith(("host=", "end=20")) and "finished.log" not in x]  # noqa: E731
                self.assertEqual((was.returncode, cut(was.stdout)), (0, cut(r.stdout)))
            self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
            self.assertNotIn(secret.strip(), r.stdout)
            self.assertEqual(r.stdout.count("start=1 end=2 Maximum resident set size (kbytes)=123;Exit status=0;\n"), len(self.queue(m)) - 1)
            for x in (f"the controls of {m}\n", f"[lp] {m} err\n", f"-- {self.queue(m)[-1]}, last lines of its log\nthe last error\n", "\n12 run/runs/today/gibuu/a.npz\n"):
                self.assertIn(x, r.stdout)
            for x in ("why D stopped\n", '"net_seeds": 3', "== FILE sent.sha256 "):
                self.assertEqual(x in r.stdout, m == "first", x)
        (self.pw / "logs/job-778.err").unlink()
        self.assertEqual(self.sh(new, "fetch", self.pw.name, "trees").returncode, 3)
        (self.pw / "job-nets.jobid").unlink()
        self.assertIn("STOP no job id", self.sh(new, "fetch", self.pw.name, "nets").stdout)
        self.assertEqual([self.sh(x, "fetch", self.pw.name, m).returncode for x, m in ((old, "all"), (new, "all"), (new, "first"), (old, "trees2"))], [2] * 4)


@unittest.skipUnless(sys.platform == "linux", "the stand-ins are for the fleet's launcher")
class Launchers(unittest.TestCase):
    CALLS = {"connect_loop_first.sh": [(("submit",), "submit_remote.sh", "submit", 60), (("fetch", GOOD), "fetch_remote.sh", f"fetch {GOOD} first", 10)],
             "connect_loop_rest.sh": [((s, GOOD, m), {"submit": "submit_rest.sh", "fetch": "fetch_rest.sh"}[s], f"{s} {GOOD} {m}", k)
                                      for s, k in (("submit", 60), ("fetch", 10)) for m in (*LIMIT, "trees2")]}

    def setUp(self):
        """A stand-in for ssh, the certificate, the window, the host list and the folder check: the rest is the real launcher."""
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.q, self.out = self.d / "launch", self.d / "out"
        for x in (self.q / "docs/orchestration", self.d / "psu", self.d / "bin"):
            x.mkdir(parents=True)
        (self.d / "mid").write_text("0" * 32 + "\n")
        (self.d / "lock").write_text("token=ACK-COV2D-TEST\n")
        (self.q / "docs/orchestration/fleet-hosts.txt").write_text("0" * 32 + "\ta\tb\tc\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(self.q), *a], check=True)
        for n, b in {"ssh": f'printf "%s\\n" "$@" | tail -n 2 > {self.d}/sent-args; cat > {self.d}/sent-script; echo x >> {self.d}/connects',
                     "ssh-keygen": 'echo "        Valid: from 2020-01-01T00:00:00 to 2099-01-01T00:00:00"'}.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        for x in ("submit_remote.sh", "submit_rest.sh", "fetch_remote.sh", "fetch_rest.sh"):
            shutil.copy(PKG / x, self.q / x)

    def launcher(self, name):
        t = (PKG / name).read_text()
        for k, v in {"SSH": "bin/ssh", "LOCK": "lock", "OUTROOT": "out", "SNAPROOT": "snap", "PP_MID": "mid", "PP_PSU": "psu"}.items():
            t, n = re.subn(rf"\n{k}=/\S+\n", f"\n{k}={self.d}/{v}\n", t)
            self.assertEqual(n, 1, k)
        t, n = re.subn(r"\nSTOPFILE=/\S+\n", f"\nSTOPFILE={self.d}/stop\n", t)
        self.assertEqual(n, name != "connect_loop_first.sh")  # the first job was sent before the stop file came; every later launcher has it
        self.assertEqual(t.count("bad=$(safe_dir "), 2)  # it refuses /tmp, where this test lives
        (self.q / name).write_text(t.replace("bad=$(safe_dir ", "bad=$(true "))
        return self.q / name

    def call(self, con, *a, token="ACK-COV2D-TEST"):
        return subprocess.run(["bash", str(con), MK.sha(con.read_bytes()), token, *a], capture_output=True, text=True, timeout=60,
                              env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}"})

    def test_what_each_sends(self):
        n = 0
        for name, calls in self.CALLS.items():
            con = self.launcher(name)
            for a, script, sent, kill in calls:
                r = self.call(con, *a, "--check-only")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(f", script {MK.sha((PKG / script).read_bytes())}, ", r.stdout)
                self.assertEqual(len((self.d / "connects").read_text().split()) if n else 0, n)  # it didn't connect
                r = self.call(con, *a)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                n += 1
                self.assertEqual(len((self.d / "connects").read_text().split()), n)
                self.assertEqual((self.d / "sent-args").read_text(), f"saul.nersc.gov\nexec timeout -k {kill} 900 nice -n 19 bash -s {sent}\n")
                self.assertEqual((self.d / "sent-script").read_bytes(), (PKG / script).read_bytes())
                shutil.rmtree(self.out)  # two calls in one second would get the same folder name

    def test_what_each_refuses(self):
        for name, calls in self.CALLS.items():
            con = self.launcher(name)
            for a, *_ in calls:
                self.assertIn("REFUSED: the token is not a cov2d ack token", self.call(con, *a, token="NO-TOKEN").stdout)
                self.assertIn("REFUSED: no held cov2d window", self.call(con, *a, token="ACK-COV2D-OTHER").stdout)
                self.assertIn("REFUSED: usage", self.call(con, *a, "x", "y").stdout)
        first, rest = (self.launcher(n) for n in self.CALLS)
        self.assertIn("not a loop139 PW name", self.call(first, "fetch", "loop139-x; ls").stdout)
        self.assertIn("not a loop139 PW name", self.call(rest, "submit", "loop139-x; ls", "nets").stdout)
        self.assertIn("the job is trees, nets or trees2", self.call(rest, "submit", GOOD, "first").stdout)
        (self.d / "stop").touch()
        for s in ("submit", "fetch"):
            self.assertIn(f"REFUSED: {self.d}/stop exists", self.call(rest, s, GOOD, "nets").stdout)
        self.assertFalse((self.d / "connects").exists())
        both = [(PKG / n).read_text().splitlines() for n in ("connect_loop_rest.sh", "../copy-home/connect_loop_copy.sh")]
        self.assertEqual([[x for x in t if "STOPFILE" in x] for t in both], [[MK.STOPFILE, MK.STOPCHECK]] * 2)


if __name__ == "__main__":
    unittest.main()
