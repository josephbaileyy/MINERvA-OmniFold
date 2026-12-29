"""Tests of sbatch_sr.sh, run locally (SR_SMOKE) in the made-up deploy of test_sr_probe.py: its refusals, a job that fails once and is repeated, and the
second job after it in the same folder.

Run: python3 -B test_sbatch_sr.py
"""
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sr_probe as TP  # noqa: E402

TL = TP.TL
LINES = [*TP.ALLOWED, re.compile(r"\[sr\] job=(test0|methods) slurm= host=\S+ pin=[0-9a-f]{40} limit=(1:00:00|0:48:00) start=[0-9TZ:-]+"),
         re.compile(r"\[sr\] (test0|methods) queue rc=[0-9]+ end=[0-9TZ:-]+"), re.compile(r"\[sr\] done")]
STUBS = TP.ROOT / "stubs"  # this file's stand-ins, for the job's own processes
STUBS.mkdir()
for f in TL.SMOKE.iterdir():
    if f.is_file():
        (STUBS / f.name).write_bytes(f.read_bytes())
with open(STUBS / "lightgbm.py", "a") as fh:
    fh.write("\n\n" + inspect.getsource(TP._x) + "\n\n" + inspect.getsource(TP._Booster).replace("TL._Booster", "_Booster") + "\n\n" + inspect.getsource(TP._wrap) + """

_Linear._x = _x
_Linear.booster_ = property(_Booster)
early_stopping = lambda n, verbose: None
_wrap(LGBMClassifier)
_wrap(LGBMRegressor)
""")


class Script(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = TP.deploy()
        cls.pin = TL.MadeUp.commit(cls.d)

    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=TP.ROOT)
        self.addCleanup(t.cleanup)
        self.out, self.bin = Path(t.name).resolve() / "out", Path(t.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.failing = self.bin / "fail"  # a run named in it fails once, with the code in rc
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", f'id=$(basename "$3" .time)\nif [ "$id" = "$(cat {self.failing} 2>/dev/null)" ]; then rm {self.failing}; exit $(cat {self.bin}/rc); fi\n'
                          'echo "Maximum resident set size (kbytes): 1000" > "$3"; shift 3; exec "$@"')
        (self.bin / "rc").write_text("137")
        self.squeue("")

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, job, *more, pin=None, **env):
        e = {**os.environ, "SR_SMOKE": "1", "SR_TIME_BIN": str(self.bin / "time"), "PYTHONPATH": str(STUBS), "PATH": f"{self.bin}:{os.environ['PATH']}", "OPENBLAS_NUM_THREADS": "1", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["SR_SMOKE"]:
            del e["SR_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_sr.sh"), job, str(self.d.deploy), pin or self.pin, str(self.out), *more], capture_output=True, text=True, env=e, timeout=170)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, job, why, *more, **kw):
        p = self.sh(job, *more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def ready(self, *case):
        self.assertEqual(self.d.call("manifest", "--run-dir", self.out)[0], 0)
        if case:
            self.assertEqual(self.d.call("case", "--run-dir", self.out, "--case", *case)[0], 0)
        for j in ("test0", *(("methods",) if case else ())):
            self.assertEqual(self.d.call("tasks", "--run-dir", self.out, "--job", j)[0], 0)
        (self.out / "fence.txt").write_text("other_\n")

    def test_refusals(self):
        self.refused("test0", "no " + str(self.out / "manifest.json"))
        self.ready()
        self.refused("methods", "is there a case.json")
        self.refused("test0", "deploy HEAD", pin="0" * 40)
        self.refused("other", "job other")
        self.refused("test0", "repeat or nothing", "again")
        self.refused("test0", "there is no first test0 job", "repeat")
        self.refused("test0", "not inside a Slurm job", SR_SMOKE="")
        self.refused("test0", "is not sr_test0", SR_NAME="sr_methods")
        self.refused("test0", "exceeds 1:00:00", SR_TIMELIMIT="1:00:01")
        self.refused("test0", "could not read", SR_TIMELIMIT="UNLIMITED")
        self.squeue("other_job|RUNNING|7\n")
        self.refused("test0", "fenced jobs")
        self.squeue("sr_methods|PENDING|7\n")
        self.refused("test0", "another job of this study")
        self.squeue("", rc=1)
        self.refused("test0", "squeue failed")
        self.squeue("")
        (self.out / "fence.txt").write_text(" \n")
        self.refused("test0", "naming the fenced")
        (self.out / "fence.txt").write_text("other_\n")
        (self.out / "prep").mkdir()
        self.refused("test0", "never finished")
        (self.out / "prep").rmdir()
        q = self.out / "queues/test0.tsv"
        q.write_text(q.read_text().replace("five2", "five", 1))
        self.refused("test0", "the preflight")

    def test_a_stop_at_a_check_is_not_repeated(self):
        self.ready("3 alone")
        self.failing.write_text("sr_m3_nuwro_s997000")
        (self.bin / "rc").write_text("2")
        p = self.sh("methods")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("sr_m3_nuwro_s997000 stopped at a check", (self.out / "log-methods/STOP").read_text())
        self.assertFalse((self.out / "log-methods/DONE").exists())
        self.refused("methods", "stopped at a check", "repeat")
        self.refused("methods", "exists")

    def test_test_0_fails_once_is_repeated_and_the_methods_follow(self):
        self.ready("3 alone")
        self.failing.write_text("t0_first_q3_s997001")
        p = self.sh("test0")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertTrue((self.out / "log-test0/FAILED").exists() and not (self.out / "log-test0/STOP").exists())
        self.assertFalse(list((self.out / "runs").glob("five15/*/*.npz")))  # nothing of the later waves started
        n = len(list((self.out / "runs").rglob("*.npz")))
        left = self.out / "prep/weights/r_q3_s997001.npz"  # as if the run had died after it wrote its weights
        left.write_bytes(b"x")
        p = self.sh("test0", "repeat")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertGreater(n, 0)
        self.assertEqual((self.out / "log-test0-first/leftovers/r_q3_s997001.npz").read_bytes(), b"x")
        self.assertEqual(json.loads((self.out / "log-test0/DONE").read_text())["ended"], 58)
        self.refused("test0", "finished", "repeat")
        q = self.sh("methods")
        self.assertEqual(q.returncode, 0, q.stdout + q.stderr)
        d = json.loads((self.out / "log-methods/DONE").read_text())
        self.assertEqual((d["tasks"], d["ended"], d["controls_pass"], d["rules_sha256"]), (15, 15, True, TP.D.RULES_SHA256))
        for line in (p.stdout + q.stdout).splitlines():
            self.assertTrue(any(x.fullmatch(line) for x in LINES), line)
        self.assertEqual(p.stderr + q.stderr, "")
        first = {i: float((self.out / f"log-test0/{i}.start").read_text()) for i in (self.out / "log-test0/todo.txt").read_text().split()}
        ends = {i: float((self.out / f"log-test0/{i}.end").read_text()) for i in first}
        timed = "t0_five15_q3_s997000"
        self.assertLessEqual(max(ends[i] for i in first if "_first_" in i), first[timed])
        self.assertLessEqual(ends[timed], min(first[i] for i in first if "_first_" not in i and i != timed))


if __name__ == "__main__":
    unittest.main()
