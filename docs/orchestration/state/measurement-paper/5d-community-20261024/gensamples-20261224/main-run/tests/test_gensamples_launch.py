#!/usr/bin/env python3
"""Tests of the main run's login and fetch scripts and of unpack_main.py. Local: no NERSC, no real input, no generator.

    python3 -B tests/test_gensamples_launch.py        (with FILL_PY=<a Python with ROOT> the filling program's tests run from the clone, too)

The login script runs for real on a made-up scratch with stand-in Slurm commands, against a made-up repository that holds the listed files, and runs the
job's own tests from its clone. Then the fetch and the unpacking, with made-up files. The job itself is tested by test_gensamples.py."""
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
ROOT = PKG.parents[6]
REPO = os.environ.get("GS_REPO") or str(ROOT)
sys.path.insert(0, str(PKG))
import mk_gensamples as MK  # noqa: E402
import unpack_main as UNPACK  # noqa: E402

PS = "/pscratch/sd/j/josephrb"
GIT = shutil.which("git")
STANDINS = {
    "squeue": 'case "$*" in *"%j %l"*) echo "${ME:-gensamples 3:00:00}" ;; *) echo x >> "$T/asked"; if [ -n "${SQ2:-}" ] && [ "$(wc -l < "$T/asked")" -ge 2 ]; then echo "$SQ2"; else echo "${SQ:-other_job}"; fi ;; esac',
    "sacct": 'printf "%s" "${SA:-}"',
    "iris": 'echo "m5425 0.0 10100.0 ${USED:-638.6} 10100.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19858980864}  21474836480 32212254720       - ${NFILES:-9199700}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; echo "$SCRATCH ${OMP_NUM_THREADS:-unset}" > "$T/scratch"; echo "${SBOUT:-777}"; exit "${SBRC:-0}"',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${RELRC:-0}"; fi; [ -z "${SIG:-}" ] || kill -TERM "$(cat "$T/pid")"; '
                'echo "JobId=777 JobName=gensamples Account=m5425 TimeLimit=${TLIM:-03:00:00} QOS=${QOS:-regular_1} NumNodes=${NN:-1-1} JobState=PENDING Reason=${WHY:-JobHeldUser} x"',
    "python3": '''case "$*" in
  *test_gensamples.py*|*test_fill_sums.py*) n=10; q=${FILL_PY:-}; case "$*" in *test_gensamples.py*) n=13; q=$PY ;; esac; [ -z "${REAL:-}" ] || [ -z "$q" ] || exec "$q" "$@"; [ -z "${LITTER:-}" ] || echo x > "$(dirname "$3")/litter.txt"; echo "why"; echo "Ran ${NTEST:-$n} tests in 1s"; echo "${TOUT:-OK}"; exit "${TRC:-0}" ;;
  *) exec "$PY" "$@" ;;
esac'''}


INPUTS = ["project/gxspl_CH.xml.gz", *(f"measurement-paper/phase1/mp5/run/pool/pool_b{i}.npy" for i in range(6))]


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
        for f in INPUTS:
            (self.ps / f).parent.mkdir(parents=True, exist_ok=True)
            (self.ps / f).write_text("made up")
        for n, b in STANDINS.items():
            (self.d / "bin" / n).write_text(f"#!/bin/bash\n{b}\n")
            (self.d / "bin" / n).chmod(0o755)

    def script(self):
        return re.sub(r"\nC=\S+ ", f"\nC={self.c} ", subst(self.text, (f"\nP={PS}\n", f"\nP={self.ps}\n"), (f"\nSPLINES={MK.SPLINES}\n", f"\nSPLINES={self.ps}/{INPUTS[0]}\n"), ("\nSHM=/dev/shm\n", f"\nSHM={self.shm}\n"),
                                                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={self.repo}\n")))

    def sh(self, src, *argv, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_", "PYTHON", "OMP_", "MKL_", "OPENBLAS_"))}
        return subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), "HOME": str(self.d), "PY": sys.executable, **env})

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def runs(self):
        return sorted(self.ps.glob("gensamples-*"))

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

    def unpack(self, text, name, good=True):
        out = self.d / (name + ".out")
        out.write_text(text)
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "unpack_main.py"), str(out), str(self.d / name)], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, good, r.stdout + r.stderr)
        self.assertEqual((self.d / name).exists(), good)
        return self.d / name

    def test_from_the_submit_to_the_fetch(self):
        """The job's own tests run for real, from the clone."""
        r, pw = self.submitted(REAL="1")
        self.assertRegex(r.stdout, r"Ran 13 tests in \S+\n\nOK\n")
        self.assertRegex(r.stdout, r"Ran 10 tests in \S+\n+OK\n")
        self.assertEqual(r.stdout.count("input bytes="), 7)
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for x in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 03:00:00", "-J gensamples", "--licenses=scratch,cfs", f"larger_samples/sbatch_gensamples.sh {pw}/code {self.c} {pw}/run"):
            self.assertIn(x, c[0])
        self.assertFalse((pw / "code/not-listed.txt").exists())
        self.assertIn(f"777|gensamples|PENDING\nSUBMITTED job=777 PW={pw}\n", r.stdout)
        f = self.fetch(pw)                                                         # before the job has started
        self.assertEqual(f.returncode, 3)
        self.assertIn("== ABSENT run/log/DONE", f.stdout)
        self.unpack(f.stdout, "early", good=False)
        (pw / "run/log/failed").mkdir(parents=True)
        files = {n: os.urandom(3000 + i) for i, n in enumerate(UNPACK.WANT)}
        for n, raw in files.items():
            (pw / "run" / n).write_bytes(raw)
            if n.endswith(".npz"):
                (pw / f"run/log/merge-{n[:-4]}.txt").write_text(f"slice {n}\n")
        (pw / "run/log/slices.sha256").write_text("".join(f"{hashlib.sha256(files[n]).hexdigest()}  {n}\n" for n in [*sorted(UNPACK.WANT[:9]), "graphs.root"]))
        (pw / "run/log/table.tsv").write_text("a\ttable\n")
        (pw / "run/log/DONE").write_text("job=777 commit=x end=y\n")
        (pw / "logs/job-777.out").write_text("the job's log\n")
        for i in range(25):
            (pw / f"run/log/failed/nuwro.10-50.{i}.txt").write_text("why\n")
        ended = "777|gensamples|m5425|regular_1|COMPLETED|0:0|a|b|100|nid1|\n777.batch|batch|m5425||COMPLETED|0:0|a|b|100|nid1|5K\n"
        os.environ["SA"] = ended
        self.addCleanup(os.environ.pop, "SA", None)
        f = self.fetch(pw)
        self.assertEqual(f.returncode, 0, f.stdout[-2000:] + f.stderr)
        self.assertRegex(f.stdout, r"== cat run/log/table\.tsv sha256=[0-9a-f]{64} bytes=8\na\ttable\n== END run/log/table\.tsv\n")
        self.assertEqual((f.stdout.count("== cat run/log/failed/"), f.stdout.count("== cat run/log/merge-"), f.stdout.count("== base64 ")), (20, 9, 10))
        self.assertRegex(f.stdout, r"\n8 run/log/table\.tsv\n")
        self.assertNotIn(" code/", f.stdout)
        self.assertEqual([x for x in re.findall(r"== ABSENT (\S+)", f.stdout)], ["logs/job-777.err", "run/log/STOP", "run/log/inputs.txt", "run/log/genie-setup.log", "run/log/nuwro-setup.log", "run/log/fill-setup.log",
                                                                              "run/log/slices.txt", "run/log/fill-start.txt", "run/log/graphs.log"])
        new = self.unpack(f.stdout, "home")
        self.assertEqual({x.name: x.read_bytes() for x in new.iterdir()}, files)
        cut = f.stdout.index("== END run/nuwro.10-50.npz")
        line = f.stdout.index("\n", f.stdout.index("== base64 run/genie_mec.10-50.npz")) + 1
        other = "B" if f.stdout[line] == "A" else "A"
        listed = f.stdout.index("  genie_cv.10-50.npz\n") - 1
        for i, bad in enumerate((f.stdout[:cut], f.stdout[:line] + other + f.stdout[line + 1:], f.stdout[:listed] + ("0" if f.stdout[listed] != "0" else "1") + f.stdout[listed + 1:],
                                 f.stdout.replace("== base64 run/graphs.root", "== ABSENT run/graphs.root"), f.stdout.replace("  nuwro.50-100.npz\n", "  nuwro.50-101.npz\n"),
                                 f.stdout.replace("COMPLETED", "RUNNING", 1), f.stdout.replace("|0:0|", "|1:0|", 1), f.stdout.replace("== cat run/log/DONE", "== ABSENT run/log/DONE"),
                                 f.stdout.replace("== ABSENT run/log/STOP\n", "== cat run/log/STOP sha256=0 bytes=1\nSTOP\n== END run/log/STOP\n"),
                                 f.stdout.replace("== ABSENT run/log/STOP\n", "== ABSENT run/log/STOP\n== cat run/log/STOP sha256=0 bytes=1\nSTOP\n== END run/log/STOP\n"), f.stdout.replace("== ABSENT run/log/STOP\n", ""),
                                 f.stdout.replace("== END run/log/DONE\n", ""), f.stdout.replace("job=777 commit", "job=778 commit"), f.stdout.replace("777|gensamples", "999|gensamples"), f.stdout.replace("777|gensamples|", "777|gensize|"),
                                 f.stdout.replace("== END run/log/DONE\n", "== END run/log/DONE\n" + f.stdout[f.stdout.index("== cat run/log/DONE"):f.stdout.index("== END run/log/DONE")] + "== END run/log/DONE\n"),
                                 f.stdout.replace("777.batch|batch|m5425||COMPLETED", "777.batch|batch|m5425||FAILED"), f.stdout[:f.stdout.index("== SIZES")], f.stdout.replace(" rc=0\n", " rc=3\n"),
                                 re.sub(r"(cat run/log/slices.sha256 sha256=)[0-9a-f]{64}", r"\g<1>" + "0" * 64, f.stdout))):
            self.unpack(bad, f"bad{i}", good=False)
        (self.d / "calls").unlink()
        self.stops("this test's job has already started", keep=True)

    def test_the_queue_and_the_room(self):
        for name in ("cov2d_x", "gensamples"):
            self.stops(f"a job {name.split('_x')[0]}* is queued", SQ=name)
            self.assertEqual(self.runs(), [])
        self.stops("a job cov2d* is queued", SQ2="cov2d_y")                        # it came during the tests
        self.stops("a cov2d job is unended", SA="9|cov2d_a|RUNNING\n")
        self.stops("iris: 3.0 node-h is above half", USED="10095")
        self.stops("the scratch room is under", NFILES="9999800")
        self.stops("with this run, scratch would be above", NFILES="9199701")
        self.stops("with this run, scratch would be above", KIB="19858980865")
        self.assertEqual(self.runs(), [])

    def test_the_clone_the_inputs_and_the_tests(self):
        self.stops("the tests did not pass", TRC="1")
        self.stops("the tests did not pass", NTEST="8")
        self.stops("the tests did not pass", TOUT="OK (skipped=1)")
        self.stops("after the tests: the clone is not clean", LITTER="1")
        self.stops("after the checkout: the clone's files are not the listed ones", src=subst(self.script(), ("3d-unfolding/genie/setup_nuwro.sh\n", "3d-unfolding/genie/setup_nuwra.sh\n")))
        for f in (INPUTS[0], INPUTS[4]):
            (self.ps / f).rename(self.d / "away")
            self.stops("no input ")
            (self.d / "away").rename(self.ps / f)

    def test_the_submission(self):
        by_name = "scancel -u josephrb -n gensamples"
        for x in (" ", "777"):
            self.stops(f"sbatch failed and printed [{x}]", cancelled=by_name, SBRC="1", SBOUT=x)
        self.stops("sbatch printed", cancelled=by_name, SBOUT="error")
        self.stops("job 777 does not show TimeLimit=03:00:00", cancelled="scancel 777", TLIM="00:30:00")
        for x in ({"QOS": "gpu_regular"}, {"NN": "2"}, {"WHY": "Priority"}):
            self.stops("job 777 is not one held regular CPU node", cancelled="scancel 777", **x)
        self.stops("release 777", cancelled="scancel 777", RELRC="1")
        self.stops("signal", cancelled="scancel 777", SIG="1")

    def test_the_scripts_are_the_measuring_jobs(self):
        sub = MK.submit(REPO)
        self.assertEqual((PKG / "submit_remote.sh").read_bytes(), sub)
        body = MK.connect(REPO, sub)
        self.assertEqual((PKG / "connect_gensamples.sh").read_bytes(), body)
        old = MK.before(REPO, "connect_gensize.sh").splitlines()
        rest = [b.strip()[:7] for a, b in zip(old, body.decode().splitlines(), strict=True) if a.replace("gensize", "gensamples") != b]
        self.assertEqual(rest, ["# The l", "# submi", "SL_SHA=", "SF_SHA="])
        for f in self.files:                                                       # the listed files at the pinned commit are the tested ones
            blob = subprocess.run([GIT, "-C", REPO, "cat-file", "blob", f"{MK.PIN}:{f}"], capture_output=True, check=True).stdout
            self.assertEqual(blob, (ROOT / f).read_bytes(), f)

    def test_the_jobs_limits_fit(self):
        """The time limits of the login step and of the job are the same, and the plan is the one of plan_pieces.py."""
        job = (ROOT / "3d-unfolding/genie/larger_samples/sbatch_gensamples.sh").read_text()
        self.assertIn("\nLIMIT=3:00:00; LAST=9000 ", job)
        self.assertIn(f"\nSPLINES={MK.SPLINES}\n", job)                         # the job reads the table whose size the login step printed
        self.assertIn("TL=03:00:00; NODE_H=3.0\n", self.text)
        text = (PKG.parent / "measure/receipts/fetch-20261229T034728Z/s.out.txt").read_text()
        table = re.search(r"\n== cat run/log/table\.tsv sha256=([0-9a-f]{64}) bytes=\d+\n(.*?)== END run/log/table\.tsv\n", text, re.S)
        self.assertEqual(hashlib.sha256(table[2].encode()).hexdigest(), table[1])
        (self.d / "table.tsv").write_text(table[2])
        r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "3d-unfolding/genie/larger_samples/plan_pieces.py"), str(self.d / "table.tsv")], capture_output=True, text=True)
        self.assertEqual(r.stdout, (ROOT / "3d-unfolding/genie/larger_samples/plan.tsv").read_text())


if __name__ == "__main__":
    unittest.main()
