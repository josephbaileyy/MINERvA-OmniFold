"""C6 M3 (K1, the recording srun shim) for the FINAL-MEMBERS job package. TEST-ONLY; changes no bound file.

    python3 -I -B c6/test_c6_srun.py

The job runs pilot-c's driver (``login_f.sh:152`` passes ``run_pilot_c.py``; ``login_f.sh`` pins it and
``sbatch_c.sh``). Here the REAL ``run_pilot_c.run_waves`` (``:286``) launches every attempt of the package's committed
tables through the REAL ``launch`` (``:237``); only ``srun`` is the shim on PATH, with SHIM_GPU_NODE=1 (the job runs
on ``-C gpu --gpus-per-node=4``, ``login_f.sh:164``). Producer clones are empty ``producer-<commit>`` directories,
since no payload runs. It proves that every step carries the driver's own ``SRUN`` (``:62``, with ``--gres=none``),
that each wave is launched concurrently, and that the step count is the table's; it also proves that a launcher
without ``--gres=none`` is refused. Slurm's grant (AllocTRES) is K4's (design §1).
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c6_kit as kit  # noqa: E402

PKG, REPO = kit.PKG, kit.REPO
PC = PKG.parent / "pilot-c-20261209"
TABLES = ("tables/smoke-final.json", "tables/period-members.json")
READS = (*(f"{PKG.relative_to(REPO).as_posix()}/{t}" for t in TABLES),
         f"{PC.relative_to(REPO).as_posix()}/run_pilot_c.py", f"{PC.relative_to(REPO).as_posix()}/sbatch_c.sh",
         "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py")
STATE = {}


def setUpModule():
    kit.assert_bound("connect_f.sh", "login_f.sh", READS)
    sys.path.insert(0, str(PC))
    spec = importlib.util.spec_from_file_location("c6_rpc", PC / "run_pilot_c.py")
    rpc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rpc)
    STATE["rpc"] = rpc


class Waves(unittest.TestCase):
    def run_table(self, rel, srun):
        rpc = STATE["rpc"]
        attempts = json.loads((PKG / rel).read_text())["attempts"]
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            kit.write_srun_shim(t / "bin")
            env = {"PATH": f"{t / 'bin'}:{os.environ['PATH']}", "SHIM_LOG": str(t / "shim.jsonl"),
                   "SHIM_GPU_NODE": "1", "SHIM_SLEEP": "0.5"}
            old = {k: os.environ.get(k) for k in env}
            os.environ.update(env)
            try:
                for x in attempts:
                    (t / "producers" / f"producer-{x['producer_commit']}").mkdir(parents=True, exist_ok=True)
                a = types.SimpleNamespace(producers=t / "producers", srun=list(srun), python=sys.executable)
                (t / "root").mkdir()
                (t / "refs").mkdir()
                values = {"W": REPO, "REF": t / "refs", "ROOT": t / "root", "TABLE": t / "root/table.npz"}
                record = {"attempts": {}}
                rpc.run_waves(attempts, values, a, t / "root", record)
                return attempts, record, kit.shim_rows(t / "shim.jsonl")
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

    def check(self, rel):
        rpc = STATE["rpc"]
        attempts, record, rows = self.run_table(rel, rpc.SRUN)
        live = [x for x in attempts if not x.get("deferred")]
        self.assertTrue(live)
        self.assertEqual(len(rows), len(live), "one srun step per attempt")
        self.assertFalse(any(r["refused"] for r in rows))
        by_name = {}
        for r in rows:
            o = r["opts"]
            self.assertEqual(o[:len(rpc.SRUN) - 1], rpc.SRUN[1:], "the step carries the driver's own SRUN")
            self.assertIn("--gres=none", o)
            self.assertEqual(o[len(rpc.SRUN) - 1:], ["--job-name", o[-1]])
            self.assertEqual(r["payload"][:2], [sys.executable, "-B"])
            by_name[o[-1]] = r
        self.assertEqual(sorted(by_name), sorted(x["attempt"] for x in live))
        for x in live:
            self.assertEqual(record["attempts"][x["attempt"]]["rc"], 0)
        for wave in sorted({x["wave"] for x in live}):
            steps = [by_name[x["attempt"]] for x in live if x["wave"] == wave]
            self.assertLessEqual(len(steps), rpc.LANES)
            self.assertTrue(kit.overlapping(steps), f"wave {wave} was not launched concurrently")

    def test_smoke_final_steps_carry_srun_and_pack(self):
        self.check("tables/smoke-final.json")

    def test_period_members_steps_carry_srun(self):
        self.check("tables/period-members.json")

    def test_the_job_passes_no_other_launcher(self):
        """sbatch_c.sh gives no --srun-json, so parse()'s default (SRUN) is what the node runs."""
        self.assertNotIn("--srun-json", (PC / "sbatch_c.sh").read_text())
        src = (PC / "run_pilot_c.py").read_text()
        self.assertEqual(src.count('ap.add_argument("--srun-json", default=json.dumps(SRUN)'), 1)


class Negatives(unittest.TestCase):
    def test_driver_refuses_a_launcher_without_gres_none(self):
        rpc = STATE["rpc"]
        bare = [x for x in rpc.SRUN if x != "--gres=none"]
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(rpc.Refused, "lacks --gres=none"):
                rpc.launch(["-c", "pass"], Path(t) / "x", bare, sys.executable, "x")

    def test_the_node_shim_refuses_a_step_without_gres_none(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            shim = kit.write_srun_shim(t / "bin")
            env = {**os.environ, "SHIM_LOG": str(t / "l"), "SHIM_GPU_NODE": "1"}
            r = subprocess.run([str(shim), "--exact", "-n1", "-c", "32", "--mem", "56G", "true"], env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 98)

    def test_a_serial_launcher_fails_the_overlap_check(self):
        self.assertFalse(kit.overlapping([{"t0": 0.0, "t1": 1.0}, {"t0": 1.0, "t1": 2.0}]))


if __name__ == "__main__":
    unittest.main()
