"""Tests of sbatch_lt.sh, run locally (LT_SMOKE) in the made-up deploy of test_lt_probe.py: its refusals, and one dry
job that fails once in each part and is repeated once.

Run: python3 -B nd-unfolding/larger_trees/test_sbatch_lt.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_lt_probe as TL
import lt_probe as L

HERE = Path(__file__).resolve().parent
LINES = [*TL.ALLOWED, re.compile(r"\[lt\] mode=dry job= host=\S+ pin=[0-9a-f]{40} limit=2:15:00 start=[0-9TZ:-]+"),
         re.compile(r"\[lt\] dry[12] queue rc=[0-9]+ end=[0-9TZ:-]+"), re.compile(r"\[lt\] done"),
         re.compile(r'\{"slowdown": [0-9.]+\}')]


class JobScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = TL.deploy()
        cls.pin = cls.d.commit()

    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=TL.ROOT)
        self.addCleanup(t.cleanup)
        self.out, self.bin = Path(t.name).resolve() / "out", Path(t.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.failing = self.bin / "fail"  # a task named in it fails once
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", f'id=$(basename "$3" .time)\nif [ "$id" = "$(cat {self.failing} 2>/dev/null)" ]; then rm {self.failing}; exit $(cat {self.bin}/rc); fi\n'
                          'echo "Maximum resident set size (kbytes): 1000" > "$3"; shift 3; exec "$@"')
        (self.bin / "rc").write_text("137")  # killed by a signal
        self.squeue("")

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, mode, *more, pin=None, **env):
        e = {**os.environ, "LT_SMOKE": "1", "LT_LANES": "1", "LT_TIME_BIN": str(self.bin / "time"),
             "PYTHONPATH": str(TL.TM.STUBS), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["LT_SMOKE"]:
            del e["LT_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_lt.sh"), mode, str(self.d.deploy), pin or self.pin, str(self.out), *more],
                           capture_output=True, text=True, env=e, timeout=100)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, mode, why, *more, **kw):
        p = self.sh(mode, *more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def ready(self):
        self.d.prepare(self.out)
        (self.out / "fence.txt").write_text("other_\n")

    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_lt.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n", text)
        self.assertIn(f"DECL={L.DECLARATION_SHA256}\n", text)
        for word in ("ssh", "sbatch", "srun", "salloc", "scancel", "rm"):
            self.assertEqual(re.findall(rf"(?<![\w/]){word}(?![\w.])", text), [], word)

    def test_refusals_before_anything_is_written(self):
        self.refused("dry", "deploy HEAD", pin="0" * 40)
        self.refused("main", "mode main")
        self.refused("dry", "fifth argument", "again")
        self.refused("sizes", "not repeated", "repeat")
        self.refused("dry", "not inside a Slurm job", LT_SMOKE="")
        self.refused("dry", "job name", LT_NAME="lt_mainA")
        self.refused("dry", "exceeds", LT_TIMELIMIT="2:15:01")
        self.refused("dry", "could not read", LT_TIMELIMIT="abc")
        self.refused("dry", "naming the fenced job-name prefixes")
        self.ready()
        self.squeue("other_x|PENDING|1")
        self.refused("dry", "fenced jobs")
        self.squeue("lt_dry|RUNNING|7")
        self.refused("dry", "another lt_dry job")
        self.squeue("", rc=1)
        self.refused("dry", "squeue failed")
        self.squeue("lt_dryer|RUNNING|7")
        self.refused("dry", "there is no first dry job", "repeat")
        for m in ("mainA", "mainB"):
            self.refused(m, "no dry job whose controls passed")
        (self.out / "log-dry2").mkdir()
        self.refused("dry", "log-dry2 exists")
        (self.out / "rates.json").write_text("{}")
        (self.out / "log-dry2" / "DONE").write_text(json.dumps({"controls_pass": False, "declaration_sha256": L.DECLARATION_SHA256}))
        self.refused("mainA", "no dry job whose controls passed")

    def test_a_check_inside_a_run_is_no_technical_failure(self):
        self.ready()
        self.failing.write_text("lt_B0L_gibuu_s991000")
        for rc in ("1", "2"):
            (self.bin / "rc").write_text(rc)
            with tempfile.TemporaryDirectory(dir=TL.ROOT) as t:
                keep, self.out = self.out, Path(t).resolve() / "out"
                self.out.mkdir()
                self.ready()
                self.failing.write_text("lt_B0L_gibuu_s991000")
                self.assertEqual(self.sh("dry").returncode, 1)
                self.assertIn(f"stopped at a check or a fault in the code (rc={rc})", (self.out / "log-dry1/STOP").read_text())
                self.refused("dry", "stopped at a check: ask the director", "repeat")
                self.out = keep

    def test_the_gate_counts_with_a_shorter_limit(self):
        self.ready()
        self.assertEqual(self.sh("dry", LT_TIMELIMIT="30:00").returncode, 1)  # part 1 alone needs about 48 minutes
        self.assertIn("limit 0.5 h", (self.out / "log-dry1/STOP").read_text())

    def test_strengths_that_are_not_committed(self):
        def git(*a):
            subprocess.run(["git", "-C", str(self.d.deploy), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, timeout=60)
        self.ready()
        git("rm", "-q", "--cached", "nd-unfolding/larger_trees/draw.json")
        git("commit", "-qm", "without the draw")
        try:
            pin = subprocess.run(["git", "-C", str(self.d.deploy), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60).stdout.strip()
            self.refused("dry", "not both committed", pin=pin)
        finally:
            git("reset", "-q", "--soft", self.pin)
            git("reset", "-q")

    def test_a_changed_queue(self):
        self.ready()
        q = self.out / "queues/dry2.tsv"
        q.write_text(q.read_text().replace("lt_B0S", "lt_B0T"))
        self.refused("dry", "the dry2 queue is not the declared 14 tasks")

    def test_a_dry_job_that_fails_and_is_repeated_once(self):
        self.ready()
        a, b = "lt_OPL_gibuu_s991000", "lt_ODL_gibuu_s994001"
        self.failing.write_text(a)
        p = self.sh("dry")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        one = self.out / "log-dry1"
        self.assertIn("ended=3 of 4", (one / "FAILED").read_text())  # OPL is the shortest: three runs end before it
        self.assertFalse((one / "DONE").exists() or (self.out / "log-dry2").exists())
        self.refused("dry", "exists")
        half = self.out / "runs/OPL/gibuu"
        half.mkdir(parents=True, exist_ok=True)
        (half / f"{a}.npz.partial-77").write_text("x")
        self.failing.write_text(b)
        p = self.sh("dry", "repeat")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertTrue((one / "DONE").exists())
        self.assertTrue((self.out / "log-dry1-first/leftovers" / f"{a}.npz.partial-77").exists())
        self.assertEqual(len(list((one / "tasks").glob("*.log"))), 1)  # only the failed run was run again
        self.assertTrue((self.out / "log-dry2/FAILED").exists())
        self.assertEqual(len((one / "SHA256SUMS").read_text().splitlines()), 4)
        # part 2's own repeat
        p = self.sh("dry", "repeat")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        done = json.loads((self.out / "log-dry2/DONE").read_text())
        self.assertEqual((done["job"], done["tasks"], done["ended"], done["controls_pass"]), ("dry2", 14, 14, True))
        self.assertEqual(set(json.loads((self.out / "rates.json").read_text())["seconds"]), set(L.SECONDS))
        self.assertEqual(len(list((self.out / "runs").rglob("*"))) - len(list((self.out / "runs").rglob("*/"))), 18)
        logs = [f for f in self.out.rglob("*.log")]
        for text in (p.stdout, *(f.read_text() for f in logs)):
            for line in text.splitlines():
                self.assertTrue(any(x.fullmatch(line) for x in LINES), line)
        self.refused("dry", "finished", "repeat")


if __name__ == "__main__":
    unittest.main(verbosity=1)
