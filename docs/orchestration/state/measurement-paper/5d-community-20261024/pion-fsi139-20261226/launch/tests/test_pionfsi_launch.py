#!/usr/bin/env python3
"""Tests of the login and fetch scripts. Local: no NERSC, no real input, no generator.

    python3 -B tests/test_pionfsi_launch.py        (outside the repository: PF_REPO=<a clone with main>)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files, and runs the
job's own tests from its clone. Then the fetch, with made-up logs. The job itself is tested by test_pionfsi.py."""
import importlib.util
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
REPO = os.environ.get("PF_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_pionfsi as MK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
CFS = "/global/cfs/cdirs/m3246/josephrb/genie-splines-copy-20261229T084428Z"
GIT = shutil.which("git")
STANDINS = {
    "squeue": 'case "$*" in *"%j %l"*) echo "${ME:-pionfsi 30:00}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 4000.0 ${USED:-319.3} 4000.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19751606681}  21474836480 32212254720       - ${NFILES:-9199700}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=pionfsi Account=m5425 TimeLimit=${TLIM:-00:30:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "python3": '''case "$*" in
  *test_pionfsi.py*) [ -z "${REAL:-}" ] || exec "$PY" "$@"; [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; echo "Ran ${NTEST:-10} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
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
        for f in cls.files:
            (cls.repo / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, cls.repo / f)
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
        (self.d / "cfs").mkdir()
        (self.d / "cfs/gxspl_CH.xml.gz").write_text("made up")
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(self.text, (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f'\nINPUTS="{CFS}/', f'\nINPUTS="{self.d}/cfs/'), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob("pionfsi-*"))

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

    def fetch(self, pw):
        return self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={PS}\n", f"\nP={self.ps}\n")), "fetch", pw.name)

    def test_from_the_submit_to_the_fetch(self):
        """The job's own tests run for real, from the clone. Without PyROOT one of them is skipped, and then nothing may be submitted."""
        if importlib.util.find_spec("ROOT"):
            r, pw = self.submitted(REAL="1")
            self.assertRegex(r.stdout, r"Ran 10 tests in \S+\n\nOK\n")
        else:
            r = self.stops("the tests did not pass", REAL="1")
            self.assertRegex(r.stdout, r"Ran 10 tests in \S+\n\nOK \(skipped=1\)\n")
            r, pw = self.submitted()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 00:30:00", "-J pionfsi", f"pion_fsi139/sbatch_pionfsi.sh {pw}/code {self.c} {pw}/run"):
            self.assertIn(x, c[0])
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertIn(f"777|pionfsi|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        f = self.fetch(pw)                                                         # before the job has started
        self.assertIn("== ABSENT run/log/DONE", f.stdout)
        (pw / "run/log").mkdir()
        (pw / "run/log/table.tsv").write_text("a\ttable\n")
        (pw / "run/log/DONE").write_text("job=777\n")
        (pw / "logs/job-777.out").write_text("the job's log\n")
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout + f.stderr)
        self.assertRegex(f.stdout, r"== cat run/log/table\.tsv sha256=[0-9a-f]{64} bytes=8\na\ttable\n== END run/log/table\.tsv\n")
        self.assertRegex(f.stdout, r"\n8 run/log/table\.tsv\n")
        self.assertNotIn(" code/", f.stdout)
        (self.d / "calls").unlink()
        self.stops("this test's job has already started", keep=True)

    def test_the_queue_and_the_room(self):
        for name in ("cov2d_x", "pionfsi"):
            self.stops(f"a job {name.split('_x')[0]}* is queued", SQ=name)
            self.assertEqual(self.runs(), [])
        self.stops("a job cov2d* is queued", SQ2="cov2d_y")                        # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 0.5 node-h is above half", USED="3999.5")
        self.stops("the scratch room is under", NFILES="9999800")
        self.stops("with this run, scratch would be above", NFILES="9199701")
        self.stops("with this run, scratch would be above", KIB="19751606682")
        self.assertEqual(self.runs(), [])

    def test_the_clone_the_inputs_and_the_tests(self):
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="9")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=subst(self.script(), ("3d-unfolding/genie/setup_genie.sh\n", "3d-unfolding/genie/setup_genia.sh\n")))
        (self.d / "cfs/gxspl_CH.xml.gz").unlink()
        self.stops("no input ")

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n pionfsi"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=00:30:00", cancelled="scancel 777", TLIM="01:00:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_launcher_is_small139s(self):
        if "@@COMMIT@@" in self.text:
            self.skipTest("the commit isn't filled in yet")
        body = MK.generate(REPO)
        self.assertEqual((PKG / "connect_pionfsi.sh").read_bytes(), body)
        c = re.search(r"\nC=([0-9a-f]{40}) ", self.text)[1]
        old = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{c}:{MK.SMALL}"], capture_output=True).stdout.decode().splitlines()
        rest = [b[:7] for a, b in zip(old, body.decode().splitlines(), strict=True) if a.replace("small139", "pionfsi") != b]
        self.assertEqual(rest, ["# The t", "OUTROOT", "SL_SHA=", "SF_SHA="])
        for f in self.files:                                                       # the listed files at the commit are the tested ones
            blob = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{c}:{f}"], capture_output=True, check=True).stdout
            self.assertEqual(blob, (ROOT / f).read_bytes(), f)


if __name__ == "__main__":
    unittest.main()
