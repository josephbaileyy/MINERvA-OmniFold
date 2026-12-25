#!/usr/bin/env python3
"""Tests of the login, job, fetch and unpack scripts. Local: no NERSC, no real input, no unfold.

    python3 -B tests/test_pn_launch.py        (outside the repository: PN_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files. Then the job
script runs from that clone: srun runs its command, and a stand-in answers for the programs. Then the fetch and the unpacking."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parents[6]
REPO = os.environ.get("PN_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_pn as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
VERS = "python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"
GIT = shutil.which("git")
ARMS = [f"Norm_{i}" for i in range(4)]
STANDINS = {
    "squeue": 'case "$*" in *"%j %l"*) echo "${ME:-pn139 30:00}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 4000.0 ${USED:-319.3} 4000.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19752655257}  21474836480 32212254720       - ${NFILES:-9199750}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=pn139 Account=m5425 TimeLimit=${TLIM:-00:30:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "srun": 'echo "srun $*" >> "$T/calls"; while [ "${1#-}" != "$1" ]; do if [ "$1" = -c ] || [ "$1" = --mem ]; then shift; fi; shift; done; exec "$@"',
    "python3": '''case "$*" in
  *test_prior_norm.py*) [ -z "${REAL:-}" ] || exec "$PY" "$@"; [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; echo "Ran ${NTEST:-8} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *"import sys, numpy, lightgbm, ROOT"*) echo "${VERS:-''' + VERS + '''}" ;;
  *norm_weights.py*) echo "$*" >> "$T/calls"; mkdir "${9}" && echo "{}" > "${9}/weights.json"; exit "${WRC:-0}" ;;
  *s5p_universe.py*) a=("$@"); u=${a[-1]}; o=${a[-3]}; mkdir -p "$o"; [ "${NOFILE:-}" = "$u" ] || echo "product $u" > "$o/PN_${u/:/_}.npz"; [ -z "${EXTRA:-}" ] || echo x > "$o/other"; [ "${BADARM:-}" != "$u" ] || { echo "why it failed" >&2; exit 5; } ;;
  *) exec "$PY" "$@" ;;
esac'''}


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
        cls.text = (PKG / "submit_remote.sh").read_text()
        cls.files = re.search(r'\nFILES="([^"]*)"\n', cls.text)[1].split()
        cls.repo = cls.base / "repo"
        cls.pin = re.search(r"\nC=([0-9a-f]{40}) ", cls.text)[1]
        for f in cls.files:                                                        # the bytes that the job will run, not this checkout's
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            (cls.repo / f).write_bytes(subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{cls.pin}:{f}"], capture_output=True, check=True).stdout)
        (cls.repo / "not-listed.txt").write_text("the clone must not hold this file\n")
        (cls.repo / ".gitignore").write_text("__pycache__/\n")
        for a in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run([GIT, "-C", str(cls.repo), "-c", "core.hooksPath=/dev/null", *a], check=True)
        cls.c = subprocess.run([GIT, "-C", str(cls.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.base))
        self.ps, self.shm = self.d / "ps", self.d / "shm"
        for x in (self.ps, self.shm, self.d / "bin"):
            x.mkdir()
        for f in ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz", "eav139-b1-run2/out/bank_v2/cv.npz"):
            (self.ps / f).parent.mkdir(parents=True, exist_ok=True)
            (self.ps / f).write_text("made up")
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(self.text, (f"\nP={PS}\n", f"\nP={self.ps}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob("pn139-*"))

    def clear(self):
        for x in self.runs():
            shutil.rmtree(x)
        for x in ("calls", "asked"):
            (self.d / x).unlink(missing_ok=True)

    def stops(self, why, cancelled=None, keep=False, src=None, **env):
        if not keep:
            self.clear()
        r = self.sh(f"echo $$ > {self.d}/pid\n" + (src or self.script()), "submit", **env)
        self.assertEqual(r.returncode, 2, r.stdout[-1500:] + r.stderr[-800:])
        self.assertIn(f"STOP {why}", r.stdout)
        self.assertNotIn("SUBMITTED", r.stdout)
        self.assertEqual([c for c in self.calls() if not c.startswith(("sbatch ", "release "))], [cancelled] if cancelled else [])
        if not cancelled:
            self.assertEqual(self.calls(), [])
        self.assertEqual(list(self.shm.iterdir()), [])
        return r

    def submitted(self, **env):
        self.clear()
        r = self.sh(self.script(), "submit", **env)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        pw, = self.runs()
        return r, pw

    def job(self, pw, **env):
        src = subst((pw / "code/nd-unfolding/prior_norm/sbatch_pn.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n"),
                    ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"))
        return self.sh(src, str(pw / "code"), self.c, str(pw / "run"), SLURM_JOB_ID="777", **env)

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_from_the_submit_to_the_files_at_home(self):
        """The programs' own tests run for real, from the clone."""
        r, pw = self.submitted(REAL="1")
        self.assertRegex(r.stdout, r"Ran 8 tests in \S+\n\nOK\n")
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:30:00", "-J pn139", f"sbatch_pn.sh {pw}/code {self.c} {pw}/run"):
            self.assertIn(x, c[0])
        self.assertEqual((self.d / "scratch").read_text(), f"{pw} unset\n")          # what the job inherits: its folder, and no thread setting
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertIn(f"777|pn139|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        (self.d / "calls").unlink()
        inputs = [self.ps / x for x in ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz", "eav139-b1-run2/out/bank_v2/cv.npz")]
        for x in inputs:
            os.utime(x, (1e9, 1.1e9))                                              # last read before the last change: a normal read would move it
        j = self.job(pw)
        self.assertEqual(j.returncode, 0, j.stdout + j.stderr)
        self.assertEqual([x.stat().st_atime for x in inputs], [1e9] * 3)
        self.assertEqual(list(self.shm.iterdir()), [])                             # the copies are gone
        self.assertNotIn(str(self.ps / "eav139"), "\n".join(self.calls()))        # no program was given an original
        steps = [x for x in self.calls() if x.startswith("srun ")]
        self.assertEqual(len(steps), 4)
        for x in steps:
            self.assertRegex(x, rf"--npz {self.shm}/pn139-in\.\w+/of_inputs_5d_v2\.npz --bkg {self.shm}/pn139-in\.\w+/bkg_dump\.npz --bank {self.shm}/pn139-in\.\w+ ")
        for i, x in enumerate(sorted(steps, key=lambda s: s[-1])):
            for y in ("--exact -n1 -c 32 --mem 56G", f"--weights-dir {pw}/run/weights", "--iters 5 --estimator-seed 42 --threads 32", f"--universes Norm:{i}"):
                self.assertIn(y, x)
        again = self.job(pw)
        self.assertEqual(again.returncode, 2)
        self.assertIn("a run is never continued", again.stdout)
        self.stops("this test's job has already started", keep=True, src=self.script()) if not (self.d / "calls").unlink() else None
        (pw / "logs/job-777.out").write_text(j.stdout)
        (pw / "logs/job-777.err").write_text(j.stderr)
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        self.assertNotIn("product Norm", f.stdout)
        out = self.d / "s.out"
        out.write_text(f.stdout)
        home = self.d / "home"
        run = [sys.executable, "-I", "-B", str(PKG / "unpack.py"), str(out)]
        self.assertEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)
        self.assertEqual({p.name: p.read_text() for p in (home / "products").iterdir()}, {f"PN_{a}.npz": f"product {a.replace('_', ':')}\n" for a in ARMS})
        self.assertNotEqual(subprocess.run([*run, str(home)], capture_output=True).returncode, 0)         # an existing folder
        i = f.stdout.index("== base64 run/products/PN_Norm_2.npz")
        k = f.stdout.index("\n", i) + 1
        for bad in (f.stdout[:k] + ("A" if f.stdout[k] != "A" else "B") + f.stdout[k + 1:], f.stdout[:i]):  # a changed byte; two files missing
            out.write_text(bad)
            self.assertNotEqual(subprocess.run([*run, str(self.d / "home2")], capture_output=True).returncode, 0)
            self.assertFalse((self.d / "home2").exists())

    def test_the_job_refuses_or_stops(self):
        for why, env, started in (("this job is [pn139 1:00:00]", {"ME": "pn139 1:00:00"}, False), ("a job small139* is queued", {"SQ": "small139"}, False),
                                  ("the Python is not", {"VERS": "python 3.9"}, True), ("the weight files", {"WRC": "1"}, True),
                                  ("failed: Norm_2", {"BADARM": "Norm:2"}, True), ("failed: Norm_1", {"NOFILE": "Norm:1"}, True),
                                  ("the products folder holds other files", {"EXTRA": "1"}, True)):
            _, pw = self.submitted()
            j = self.job(pw, **env)
            self.assertEqual(j.returncode, 2, why + j.stdout + j.stderr)
            self.assertIn(f"STOP {why}", j.stdout)
            self.assertEqual((pw / "run/log/STOP").exists(), started, why)
            self.assertFalse((pw / "run/log/DONE").exists())
            for x in ("out", "err"):
                (pw / f"logs/job-777.{x}").write_text("x\n")
            f = self.fetch(pw)
            self.assertIn("no DONE: no product is sent", f.stdout)
            self.assertNotIn("== base64", f.stdout)
            if "BADARM" in env:
                self.assertIn("why it failed", f.stdout)
        _, pw = self.submitted()
        (self.ps / "eav139-b1-run2/out/bank_v2/cv.npz").rename(self.d / "cv")
        j = self.job(pw)
        (self.d / "cv").rename(self.ps / "eav139-b1-run2/out/bank_v2/cv.npz")
        self.assertIn("STOP copy ", j.stdout)
        self.assertEqual(list(self.shm.iterdir()), [])
        _, pw = self.submitted()
        (pw / "code/nd-unfolding/x.py").write_text("x")
        self.assertIn("not clean", self.job(pw).stdout)

    def test_the_queue_and_the_room(self):
        for name in ("small139", "purity139", "cov2d_x", "met_main", "pn139"):
            self.stops(f"a job {name.split('_x')[0].split('main')[0]}* is queued", SQ=name)
            self.assertEqual(self.runs(), [])
        self.stops("a job small139* is queued", SQ2="small139")                     # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 0.5 node-h is above half", USED="3999.5")
        self.stops("the scratch room is under", NFILES="9999800")
        self.stops("with this run, scratch would be above", NFILES="9199751")
        self.stops("with this run, scratch would be above", KIB="19752655258")
        self.assertEqual(self.runs(), [])

    def test_the_clone_the_inputs_and_the_tests(self):
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="7")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=subst(self.script(), ("nd-unfolding/writer_temp.py\n", "nd-unfolding/writer_tamp.py\n")))
        (self.ps / "eav139-u1a/lane4/out/bkg/bkg_dump.npz").unlink()
        self.stops("no input ")

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n pn139"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:30:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_launcher_is_small139s(self):
        body = MK.generate(REPO)
        self.assertEqual((PKG / "connect_pn139.sh").read_bytes(), body)
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{self.pin}:{MK.SMALL}"], capture_output=True, check=True).stdout.decode()
        old, new = old.replace("small139", "pn139").splitlines(), body.decode().splitlines()
        extra = [x for x in new if "STOPFILE" in x]
        self.assertEqual([x[:9] for x in extra], ["STOPFILE=", "[ ! -e \"$"])
        rest = [b for a, b in zip(old, [x for x in new if x not in extra], strict=True) if a != b]
        self.assertEqual([x[:7] for x in rest], ["# The s", "# by mk", "# submi", "OUTROOT", "SL_SHA=", "SF_SHA="])
        self.assertEqual(rest[3], "OUTROOT=/Users/josephbailey/ens-build-data/pn139")
        self.assertLess(new.index(extra[1]), next(i for i, x in enumerate(new) if x.startswith("step s ")))


if __name__ == "__main__":
    unittest.main()
