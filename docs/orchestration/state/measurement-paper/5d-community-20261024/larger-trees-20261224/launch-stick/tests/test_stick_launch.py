#!/usr/bin/env python3
"""Tests of the measuring stick's login, job and fetch scripts. Local: no NERSC, no real input, no real fit.

    python3 -B tests/test_stick_launch.py [-v]        (outside the repository: STICK_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the 57 real files
of commit C. Only the scratch path, the address of the repository, C, the Python's folder and its versions are changed. In one test the
stick's own 33 tests run for real; elsewhere a stand-in answers for them. The job script runs with a stand-in for stick.py.
"""
import base64
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = os.environ.get("STICK_REPO") or str(PKG.parents[6])
sys.path.insert(0, str(PKG))
import mk_stick as K  # noqa: E402

MK = K.MK
PS = "/pscratch/sd/j/josephrb"
VERS = subprocess.run([sys.executable, "-c", 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", '
                       'numpy.__version__, "lightgbm", lightgbm.__version__)'], capture_output=True, text=True).stdout.strip()
FAKE_LGB = not VERS  # lightgbm may be missing here: then the stand-in answers for the versions
VERS = VERS or "python 0 numpy 0 lightgbm 0"
GIT = shutil.which("git")


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.base)
        cls.repo = cls.base / "repo"
        cls.repo.mkdir()
        files = (PKG / "files.txt").read_text().split()
        tar = subprocess.run([GIT, "-C", REPO, "archive", K.C, "--", *files], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(cls.repo)], input=tar, check=True)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), *a], check=True)
        cls.fake_c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        cls.good = K.generate(REPO)["submit_remote.sh"].decode()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm = self.d / "ps", self.d / "shm"
        for x in (self.ps, self.shm, self.d / "bin", self.d / "in"):
            x.mkdir()
        n = len((PKG / "inputs.txt").read_text().split())
        for i in range(n):
            (self.d / "in" / str(i)).write_text("made up")
        self.inputs = "".join(f"{self.d}/in/{i}\n" for i in range(n))
        row = 'echo "JobId=777 JobName=stick_fit Account=m5425 TimeLimit=${TLIM:-01:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"'
        versions = f'*"numpy, scipy, lightgbm"*) echo "{VERS}"; exit 0 ;;' if FAKE_LGB else ""
        for n, b in {"squeue": 'case "$*" in *%l*) echo "${JL:-1:00:00}"; exit 0 ;; esac; echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then printf "%s" "$SQ2"; else printf "%s" "${SQ:-}"; fi',
                     "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch ${KIB:-19754752409}  21474836480 32212254720       - ${FILES:-9199600}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
                     "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{RELRC:-0}}"; fi; {row}',
                     "python3": f'case "$*" in {versions} *run_tests.py*) [ -n "${{REAL:-}}" ] || {{ echo "Ran ${{NTEST:-33}} tests in 1s"; echo "${{TOUT:-OK}}"; exit "${{TRC:-0}}"; }} ;; '
                                f'*stick.py\\ fit*|*stick.py\\ read*) echo "$PWD|$*" >> "$T/stick"; exec {sys.executable} "$T/fake.py" "$@" ;; esac\n'
                                f'exec {sys.executable} "$@"'}.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)
        (self.d / "fake.py").write_text('''import os, sys
from pathlib import Path
a = sys.argv[1:]; a = a[1:] if a[0] == "-B" else a
out = Path(a[a.index("--out") + 1])
if a[1] == "fit":
    if os.environ.get("FITRC"):
        sys.exit(int(os.environ["FITRC"]))
    (out / "parts").mkdir(parents=True); (out / "parts/T2__q3__two.npz").write_bytes(b"one fit"); (out / "fit.npz").write_bytes(bytes(range(256)) * 9); (out / "fit.json").write_text('{"fits": 66}\\n'); print('{"cmd": "fit"}')
else:
    if os.environ.get("READRC") != "2":
        out.write_text('{"outcome": "made up"}\\n')
    sys.exit(int(os.environ.get("READRC", 0)))
''')

    def script(self):
        old, new = (PKG / "inputs.txt").read_bytes(), self.inputs.encode()
        return subst(self.good, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n"),
                     (f"\nC={K.C} ", f"\nC={self.fake_c} "), ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                     ('\nENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0" ', f'\nENV_WANT="{VERS}" '), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                     (MK.sha(old), MK.sha(new)), (old.decode(), new.decode()))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "LT_", "MET_", "PRR_", "STICK_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=600,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def stops(self, why, cancelled=None, keep=False, **env):
        if not keep:
            for x in self.ps.iterdir():  # two trials in one second would get the same folder name
                shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)
        r = self.sh(self.script(), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def submitted(self, **env):
        r = self.sh(self.script(), "submit", **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        pw, = self.ps.iterdir()
        return r, pw

    def test_a_good_submit_with_the_real_tests(self):
        r, pw = self.submitted(REAL="1", SQ="1 other_job RUNNING\n2 lt_dry PENDING\n")
        self.assertRegex(r.stdout, r"TEST test_stick rc=0 seconds=\d+: Ran 33 tests in \S+ OK\n")
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 01:00:00", "-J stick_fit", f"{pw}/sbatch_stick.sh {pw}/code {self.fake_c} {pw}"):
            self.assertIn(x, c[0])
        self.assertIn(f"777|stick_fit|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertEqual((pw / "sbatch_stick.sh").read_bytes(), (PKG / "sbatch_stick.sh").read_bytes())
        self.assertEqual(list(self.shm.iterdir()), [])

    def job(self, pw, **env):
        """The sent job script, with a made-up FD-PRR folder."""
        fd = self.d / "fd"
        (fd / "queues").mkdir(parents=True, exist_ok=True)
        names = [ln.split("  ")[1] for ln in (PKG / "records.sha256").read_text().splitlines()]
        lines = []
        for n in names:
            f = fd / n.split("fd-prr-20261108/")[1]
            f.write_text(f"made up {f.name}\n")
            lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f}\n")
        (fd / "stage-a4.json").write_text("made up, no committed sha256\n")
        (pw / "records.sha256").write_text("".join(lines))
        src = subst((pw / "sbatch_stick.sh").read_text(), (f"\nFD={PS}/fd-prr-20261108\n", f"\nFD={fd}\n"))
        return self.sh(src, str(pw / "code"), self.fake_c, str(pw), **{"SLURM_JOB_ID": "777", "SLURM_JOB_NAME": "stick_fit", "PYTHONDONTWRITEBYTECODE": "1", **env})

    def test_the_job_and_the_fetch(self):
        _, pw = self.submitted()
        r = self.job(pw)
        self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (0, "[stick] done"), r.stdout + r.stderr)
        fit, read = (self.d / "stick").read_text().splitlines()
        self.assertEqual(fit, f"{pw}/code|-B nd-unfolding/stick_fit/stick.py fit --queue-dir {self.d}/fd/queues --stage {self.d}/fd/stage.json --out {pw}/run/fit --workers 66")
        rel = read.split("--readout ")[1].split(" ")[0]
        self.assertIn("9238f22bfe29685e33c1d5bb46da3938a3ebfdc93a54575a4fe99de3a7af9ead", hashlib.sha256((pw / "code" / rel).read_bytes()).hexdigest())
        self.assertTrue((pw / "run/log/DONE").exists())
        r = self.job(pw)
        self.assertEqual(r.returncode, 2)
        self.assertIn("holds an earlier run", r.stderr)
        src = subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"))
        for x in ("out", "err"):
            (pw / f"logs/job-777.{x}").write_text("")
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        self.assertIn("== ABSENT run/log/STOP", r.stdout)
        self.assertNotIn("run/fit/parts/", r.stdout.split("== SIZES")[0])
        for n in ("stage.json", "stage-a4.json"):
            b = (self.d / "fd" / n).read_bytes()
            self.assertIn(f"{len(b)} {n}\n", r.stdout)
            self.assertIn(f"{hashlib.sha256(b).hexdigest()}  {n}\n", r.stdout)
        self.assertIn('{"outcome": "made up"}', r.stdout)
        text = r.stdout.split("== FILE run/fit/fit.npz ")[1].split("\n", 1)[1].split("\n== END run/fit/fit.npz")[0]
        self.assertEqual(base64.b64decode(text), bytes(range(256)) * 9)
        (pw / "run/fit/fit.npz").rename(self.d / "whole.npz")  # as a job that hit its limit leaves it
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr)
        text = r.stdout.split("== FILE run/fit/parts/T2__q3__two.npz ")[1].split("\n", 1)[1].split("\n== END")[0]
        self.assertEqual(base64.b64decode(text), b"one fit")
        (pw / "run/fit/fit.npz").write_bytes(b"x" * 2000001)
        r = self.sh(src, "fetch", pw.name)
        self.assertEqual(r.returncode, 3)
        self.assertIn("too many to print", r.stdout)
        self.assertEqual(self.sh(src, "fetch", "stick135-x").returncode, 2)

    def test_the_job_refuses_or_stops(self):
        _, pw = self.submitted()
        for why, env in (("the job's name", {"SLURM_JOB_NAME": "x"}), ("the job's limit", {"JL": "30:00"})):
            r = self.job(pw, **env)
            self.assertEqual(r.returncode, 2)
            self.assertIn(why, r.stderr)
        (pw / "code/new.txt").write_text("x")
        self.assertIn("the clone is not clean", self.job(pw).stderr)
        (pw / "code/new.txt").unlink()
        src = (pw / "sbatch_stick.sh").read_text()
        (pw / "sbatch_stick.sh").write_text(src.replace('( cd "$PW" && sha256sum', '( echo x >> "$FD/stage.json"; cd "$PW" && sha256sum'))
        self.assertIn("a record of FD-PRR is missing or changed", self.job(pw).stderr)
        (pw / "sbatch_stick.sh").write_text(src)
        self.assertEqual([x.name for x in (pw / "run").iterdir()], [])  # no refusal wrote anything
        self.assertFalse((self.d / "stick").exists())
        for env, name, text in (({"FITRC": "2"}, "FAILED", "fit rc=2"), ({"READRC": "1"}, "STOP", "read rc=1"), ({"READRC": "2"}, "FAILED", "a result file is missing; read rc=2")):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, (pw / "run/log" / name).read_text().strip()), (1, text))
            self.assertFalse((pw / "run/log/DONE").exists())
            shutil.rmtree(pw / "run")
            (pw / "run").mkdir()

    def test_the_queue_and_the_room(self):
        for name in ("cov2d_x", "stick_fit"):
            self.stops("fenced jobs are queued or running: 5 " + name, SQ=f"5 {name} PENDING\n")
            self.assertEqual(list(self.ps.iterdir()), [])  # the fence is checked before anything is written
        self.stops("fenced jobs are queued or running: 6 cov2d_a", SQ2="6 cov2d_a PENDING\n")  # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 1.0 node-h is above half", USED="10099.5")
        self.stops("the scratch room is under", FILES="9999700")
        self.stops("with this run, scratch would be above", FILES="9199601")
        self.stops("with this run, scratch would be above", KIB="19754752410")
        self.assertEqual(list(self.ps.iterdir()), [])
        (self.ps / "stick135-20261228T000000Z/run/log").mkdir(parents=True)
        self.stops("a first round of the stick has already started", keep=True)

    def test_the_tests_the_inputs_and_the_submission(self):
        for env in ({"TRC": "1", "TOUT": "FAILED (failures=1)"}, {"NTEST": "30"}, {"TOUT": "OK (skipped=1)"}):
            self.stops("not passed: test_stick; nothing was submitted", **env)
        for x in (" ", "777"):  # whatever a failed sbatch prints, the cancel is by name
            self.stops(f"sbatch failed and printed [{x}]", cancelled="scancel -u josephrb -n stick_fit", SBRC="1", SBOUT=x)
        self.stops("job 777 does not show TimeLimit=01:00:00", cancelled="scancel 777", TLIM="00:30:00")
        self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", QOS="debug")
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        (self.d / "in/15").unlink()
        self.stops("no input ")

    def test_the_generated_files(self):
        gen = K.generate(REPO)
        for n, b in gen.items():
            self.assertEqual((PKG / n).read_bytes(), b, n)
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{K.C}:{MK.SMALL}"], capture_output=True).stdout.decode().splitlines()
        new = gen["connect_stick135.sh"].decode().splitlines()
        self.assertEqual(len(old), len(new))
        rest = [b for a, b in zip(old, new) if a.replace("small139", "stick135") != b]
        self.assertEqual([b[:7] for b in rest], ["# The m", "SL_SHA=", "SF_SHA="])
        for n in ("submit_head.sh", "submit_tail.sh", "sbatch_stick.sh", "connect_stick135.sh"):
            self.assertNotRegex(gen.get(n, (PKG / n).read_bytes()).decode(), r"lt139|lt_probe|sbatch_lt|larger_trees")


if __name__ == "__main__":
    unittest.main()
