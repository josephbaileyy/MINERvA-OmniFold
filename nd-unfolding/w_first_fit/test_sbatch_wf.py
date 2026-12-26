"""Tests of sbatch_wf.sh, run locally (LP_SMOKE) in the made-up deploy of test_wf_probe.py: its refusals, and a job that fails
once and is repeated.

Run: python3 -B nd-unfolding/w_first_fit/test_sbatch_wf.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import test_wf_probe as TW  # noqa: E402

LINES = [*TW.ALLOWED, re.compile(r"\[wf\] job= host=\S+ pin=[0-9a-f]{40} limit=0:36:00 start=[0-9TZ:-]+"),
         re.compile(r"\[wf\] queue rc=[0-9]+ end=[0-9TZ:-]+"), re.compile(r"\[wf\] done")]
LAST = "lp_round2_nuwro_s997000"
NOTE = "bc51091890d15c535640e3766577644f2aca0dbc66e1d94c6ec8df60f3a00579"


def state(folder):
    return {str(f.relative_to(folder)): (f.stat().st_size, f.stat().st_mtime_ns) for f in folder.rglob("*") if f.is_file()}


class JobScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = TW.deploy()
        cls.loop = TW.loop_folder(cls.d)
        cls.loop_was = state(cls.loop)

    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=TW.ROOT)
        self.addCleanup(t.cleanup)
        self.out, self.bin = Path(t.name).resolve() / "out", Path(t.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.failing = self.bin / "fail"  # a run named in it fails once
        self.slow = self.bin / "slow"  # a run named in it is still going when the other one fails, and ends two seconds later
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", f'id=$(basename "$3" .time)\nif [ "$id" = "$(cat {self.failing} 2>/dev/null)" ]; then\n'
                          f'  while [ -e {self.slow} ] && [ ! -e {self.slow}.on ]; do sleep 0.05; done; rm {self.failing}; exit $(cat {self.bin}/rc)\nfi\n'
                          f'if [ "$id" = "$(cat {self.slow} 2>/dev/null)" ]; then touch {self.slow}.on; while [ -e {self.failing} ]; do sleep 0.05; done; sleep 2; fi\n'
                          'echo "Maximum resident set size (kbytes): 1000" > "$3"; shift 3; exec "$@"')
        (self.bin / "rc").write_text("137")  # killed by a signal
        self.squeue("")

    def tearDown(self):
        self.assertEqual(state(self.loop), self.loop_was)  # the job only reads the loop tests' folder

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, *more, pin=None, **env):
        e = {**os.environ, "LP_SMOKE": "1", "LP_LANES": "2", "LP_TIME_BIN": str(self.bin / "time"), "PYTHONPATH": str(TW.TL.SMOKE),
             "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["LP_SMOKE"]:
            del e["LP_SMOKE"]
        before = state(self.out)
        p = subprocess.run(["bash", str(self.d.deploy / TW.NEW / "sbatch_wf.sh"), str(self.d.deploy), pin or self.d.pin, str(self.out), *more],
                           capture_output=True, text=True, env=e, timeout=100)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(state(self.out), before)
        return p

    def refused(self, why, *more, **kw):
        p = self.sh(*more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def ready(self):
        self.d.call("manifest", "--run-dir", self.out, "--loop", self.loop)
        self.d.call("tasks", "--run-dir", self.out)
        (self.out / "fence.txt").write_text("other_\n")

    def queue(self):
        """The runs in the order in which the job starts them."""
        return [x.split("\t")[0] for x in (self.out / "queues/w.tsv").read_text().splitlines() if x.startswith("lp_")]

    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_wf.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n#SBATCH --constraint=cpu\n", text)
        self.assertIn(f"NOTE={NOTE}\n", text)
        for word in ("ssh", "sbatch", "srun", "salloc", "scancel", "rm"):
            self.assertEqual(re.findall(rf"(?<![\w/]){word}(?![\w.])", text), [], word)

    def test_refusals_before_the_run_folder_is_ready(self):
        self.refused("deploy HEAD", pin="0" * 40)
        self.refused("fourth argument", "again")
        self.refused("not inside a Slurm job", LP_SMOKE="")
        self.refused("job name", LP_NAME="loop_trees")
        self.refused("exceeds", LP_TIMELIMIT="36:01")
        self.refused("could not read", LP_TIMELIMIT="abc")
        self.refused("naming the fenced job-name prefixes")
        (self.out / "fence.txt").write_text("other_\n")
        self.refused("manifest.json")

    def test_refusals_after_it(self):
        self.ready()
        self.squeue("other_x|PENDING|1")
        self.refused("fenced jobs")
        self.squeue("loop_w|RUNNING|7")
        self.refused("another loop_w job")
        self.squeue("", rc=1)
        self.refused("squeue failed")
        self.squeue("loop_ws|RUNNING|7")
        self.refused("there is no first job", "repeat")
        for x in ("ref", "runs"):
            (self.out / x).mkdir()
            self.refused(f"{x} exists")
            (self.out / x).rmdir()
        q = self.out / "queues/w.tsv"
        text = q.read_text()
        q.write_text(text.replace("lp_round2", "lp_round1"))
        self.refused("the queue is not the declared one")
        q.write_text(text)
        many = self.out / "many"
        many.mkdir()
        for i in range(2150):
            (many / str(i)).touch()
        self.refused("could pass the limit of 2200")

    def test_the_loop_tests_must_have_ended(self):
        """The preflight, before anything is written: both jobs' receipts and the six sums."""
        self.ready()
        f = self.loop / "log-trees" / "DONE"
        good, at = f.read_text(), f.stat()
        try:
            f.write_text(json.dumps({**json.loads(good), "ended": 60}))
            self.refused("loop_trees has not ended cleanly")
            f.unlink()
            self.refused("loop_trees has not ended cleanly")
        finally:
            f.write_text(good)
            os.utime(f, ns=(at.st_atime_ns, at.st_mtime_ns))

    def test_a_check_inside_a_run_is_no_technical_failure(self):
        self.ready()
        (self.bin / "rc").write_text("2")
        self.failing.write_text("lp_wless_q3_s997000")
        self.assertEqual(self.sh().returncode, 1)
        self.assertIn("stopped at a check or a fault in the code (rc=2)", (self.out / "log-w/STOP").read_text())
        self.assertFalse((self.out / "log-w/DONE").exists())
        self.refused("stopped at a check: ask the director", "repeat")

    def test_the_gate_counts_with_a_shorter_limit(self):
        self.ready()
        self.assertEqual(self.sh(LP_TIMELIMIT="20:00").returncode, 1)  # two rounds need 22.5 minutes
        self.assertIn("ask the director", (self.out / "log-w/STOP").read_text())
        self.assertEqual(list(self.out.glob("runs/**/*.npz")), [])

    def test_after_a_failure_nothing_starts_and_what_is_going_ends(self):
        self.ready()
        ids = self.queue()
        self.failing.write_text(ids[0])
        self.slow.write_text(ids[1])
        self.assertEqual(self.sh().returncode, 1)
        log = self.out / "log-w"
        self.assertEqual((log / "ABORT").read_text(), f"{ids[0]}: rc=137\n")
        self.assertEqual((log / "FAILED").read_text(), f"rc=123 ended=1 of {len(ids)}; first: {ids[0]}: rc=137\n")
        self.assertEqual((sorted(f.stem for f in log.glob("*.start")), [f.stem for f in log.glob("*.end")]), (sorted(ids[:2]), [ids[1]]))
        self.assertFalse((log / "STOP").exists() or (log / "DONE").exists())

    def test_a_job_that_fails_and_is_repeated(self):
        self.ready()
        self.assertEqual(self.queue()[-1], LAST)
        self.failing.write_text(LAST)
        self.slow.write_text(self.queue()[-2])  # the job must wait for it, although nothing is left to start
        p = self.sh()
        log = self.out / "log-w"
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual((log / "FAILED").read_text(), f"rc=123 ended=15 of 16; first: {LAST}: rc=137\n")
        self.refused("exists")
        half = self.out / "runs/round2/nuwro"
        half.mkdir(parents=True, exist_ok=True)
        (half / f"{LAST}.npz.partial-77").write_text("x")
        p2 = self.sh("repeat")
        self.assertEqual((p2.returncode, p2.stderr), (0, ""), p2.stdout)
        self.assertTrue((self.out / "log-w-first/leftovers" / f"{LAST}.npz.partial-77").exists())
        self.assertEqual([f.stem for f in (log / "tasks").glob("*.log")], [LAST])  # only the failed run was run again
        self.assertEqual(json.loads((log / "DONE").read_text()),
                         {"job": "w", "tasks": 16, "ended": 16, "controls_pass": True, "slurm_job": "", "note_sha256": NOTE})
        self.assertEqual(len((log / "SHA256SUMS").read_text().splitlines()), 22)
        self.refused("the job finished", "repeat")
        for line in (p.stdout + p2.stdout).splitlines():
            self.assertTrue(any(x.fullmatch(line) for x in LINES), line)


if __name__ == "__main__":
    unittest.main()
