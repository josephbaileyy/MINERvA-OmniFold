"""C6 M6 (K1, the recording srun shim) for the ll5d_b launch package. TEST-ONLY; changes no bound file.

    python3 -I -B c6/test_c6_srun.py

The REAL ``run_ll5d_launch.run_members`` (the committed driver, imported from the tree under test) launches each
member through the REAL ``launch`` -> ``run_pilot.launch``; only ``srun`` is the shim on PATH, as the node's srun is
replaced, with SHIM_GPU_NODE=1 (the job runs on ``-C gpu --gpus-per-node=4``, ``ll5d_login.sh:212``). The class table
is regenerated here by the bound ``make_launch_tables.py`` at the login's COMMIT/PRODUCER and must equal
``tables/SHA256SUMS`` before it is used. What it proves: every member step carries the driver's own ``SRUN``
(with ``--gres=none``), each wave of ``run_pilot.LANES`` members is launched concurrently (62927881 and §8's run 2
ran their steps one at a time), and a launcher without ``--gres=none`` is refused by the driver and by the node.
What it cannot prove: Slurm's grant (AllocTRES); that is K4's (design §1).
"""
import importlib.util
import json
import os
import re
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
REL = PKG.relative_to(REPO).as_posix()
READS = (f"{REL}/run_ll5d_launch.py", f"{REL}/make_launch_tables.py", f"{REL}/sbatch_ll5d.sh",
         f"{REL}/tables/SHA256SUMS", f"{REL}/tables/rerun-manifest.tsv",
         "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py",
         "nd-unfolding/ensemble/ens_ll5d_b.py")
STATE = {}


def setUpModule():
    kit.assert_bound("connect_ll5d.sh", "ll5d_login.sh", READS)
    sys.path.insert(0, str(PKG))
    sys.path.insert(0, str(PKG.parent / "pilot-20261208"))
    spec = importlib.util.spec_from_file_location("c6_rll", PKG / "run_ll5d_launch.py")
    rll = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rll)
    STATE["rll"] = rll
    login = (PKG / "ll5d_login.sh").read_text()
    commit = re.search(r"^COMMIT=([0-9a-f]{40})\b", login, re.M).group(1)
    producer = re.search(r"^PRODUCER=([0-9a-f]{40})\b", login, re.M).group(1)
    STATE["tmp"] = tempfile.TemporaryDirectory()
    out = Path(STATE["tmp"].name) / "tables"
    r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "make_launch_tables.py"), "--repo", str(REPO),
                        "--commit", commit, "--producer", producer, "--out", str(out)],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise AssertionError(f"make_launch_tables rc {r.returncode}: {r.stderr[-500:]}")
    sums = (PKG / "tables/SHA256SUMS").read_text().split("\n")
    for line in filter(None, sums):
        digest, name = line.split("  ", 1)
        if kit.sha256(out / name) != digest:
            raise AssertionError(f"the regenerated {name} is not tables/SHA256SUMS'")
    STATE["table"] = json.loads((out / "ll5d-launch.json").read_text())


def tearDownModule():
    STATE["tmp"].cleanup()


class Members(unittest.TestCase):
    def run_set(self, which, srun, n_waves=2):
        rll = STATE["rll"]
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            kit.write_srun_shim(t / "bin")
            env = {"PATH": f"{t / 'bin'}:{os.environ['PATH']}", "SHIM_LOG": str(t / "shim.jsonl"),
                   "SHIM_GPU_NODE": "1", "SHIM_SLEEP": "0.5"}
            old = {k: os.environ.get(k) for k in env}
            os.environ.update(env)
            try:
                members = rll.set_members(STATE["table"], which)[: n_waves * rll.rp.LANES]
                (t / "prod").mkdir()
                (t / "refs").mkdir()
                a = types.SimpleNamespace(producer=t / "prod", refs=t / "refs", srun=list(srun), python=sys.executable)
                # the driver's g since ens-build's 12-12 re-pin: a plan (its check_concurrency bounds the wave's
                # checks; the bound plan binds 1) and, for set new, the reference-free members' census and RS5
                # validation, here the same stand-ins the driver's own check_reads uses (only argv is under test)
                g = {"table": STATE["table"], "wrapper": REPO, "relocation_verdict": "PASS",
                     "plan": {"check_concurrency": 1}}
                if which == "new":
                    stand_in = {"path": "/ROOT/stand-in", "sha256": "0" * 64}
                    g["free"] = {"census": stand_in, "validation": {"done": stand_in, "fixval": stand_in}}
                (t / "root").mkdir()
                record = {"attempts": {}}
                rll.run_members(g, a, t / "root", members, record)
                return members, record, kit.shim_rows(t / "shim.jsonl")
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

    def check(self, which):
        rll = STATE["rll"]
        members, record, rows = self.run_set(which, rll.SRUN)
        self.assertEqual(len(rows), len(members), "one srun step per member")
        self.assertFalse(any(r["refused"] for r in rows))
        by_name = {}
        for r in rows:
            o = r["opts"]
            self.assertEqual(o[:len(rll.SRUN) - 1], rll.SRUN[1:], "the step carries the driver's own SRUN")
            self.assertIn("--gres=none", o)
            self.assertEqual(o[len(rll.SRUN) - 1:], ["--job-name", o[-1]])
            by_name[o[-1]] = r
        self.assertEqual(sorted(by_name), sorted(m["name"] for m in members))
        for row in record["attempts"].values():
            self.assertEqual(row["rc"], 0)
        lanes = rll.rp.LANES
        for w0 in range(0, len(members), lanes):
            wave = [by_name[m["name"]] for m in members[w0:w0 + lanes]]
            self.assertTrue(kit.overlapping(wave), f"wave {w0 // lanes + 1} was not launched concurrently")
        waves = [[by_name[m["name"]] for m in members[w0:w0 + lanes]] for w0 in range(0, len(members), lanes)]
        self.assertLessEqual(max(r["t1"] for r in waves[0]), min(r["t0"] for r in waves[1]),
                             "wave 2 starts only after wave 1 ended")

    def test_rerun_set_steps_carry_srun_and_pack(self):
        self.check("rerun")

    def test_new_set_steps_carry_srun_and_pack(self):
        self.check("new")

    def test_the_job_passes_no_other_launcher(self):
        """sbatch_ll5d.sh gives no --srun-json, so parse()'s default (SRUN) is what the node runs."""
        self.assertNotIn("--srun-json", (PKG / "sbatch_ll5d.sh").read_text())
        rll = STATE["rll"]
        src = (PKG / "run_ll5d_launch.py").read_text()
        self.assertEqual(src.count('ap.add_argument("--srun-json", default=json.dumps(SRUN))'), 1)
        self.assertEqual(rll.SRUN[0], "srun")


class Negatives(unittest.TestCase):
    """Each twin must fail, so the positive tests are known to reach the checks."""

    def test_driver_refuses_a_launcher_without_gres_none(self):
        rll = STATE["rll"]
        bare = [x for x in rll.SRUN if x != rll.GRES_NONE]
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(rll.Refused, "lacks --gres=none"):
                rll.launch(["-c", "pass"], Path(t) / "x", bare, sys.executable, "x")

    def test_parser_refuses_a_launcher_without_gres_none(self):
        rll = STATE["rll"]
        bare = json.dumps([x for x in rll.SRUN if x != rll.GRES_NONE])
        with self.assertRaises(SystemExit):
            rll.parse(["--pass", "first", "--set", "rerun", "--pw", "/x", "--wrapper", "/x", "--producer", "/x",
                       "--refs", "/x", "--table", "t:s", "--plan", "p:s", "--debug-receipt", "/r:s",
                       "--srun-json", bare])

    def test_the_node_shim_refuses_a_step_without_gres_none(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            shim = kit.write_srun_shim(t / "bin")
            env = {**os.environ, "SHIM_LOG": str(t / "l"), "SHIM_GPU_NODE": "1"}
            r = subprocess.run([str(shim), "--exact", "-n1", "-c", "32", "--mem", "56G", "true"], env=env,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 98)
            r = subprocess.run([str(shim), "--bogus", "true"], env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 97)

    def test_a_serial_launcher_fails_the_overlap_check(self):
        rows = [{"t0": 0.0, "t1": 1.0}, {"t0": 1.0, "t1": 2.0}]
        self.assertFalse(kit.overlapping(rows))
        self.assertTrue(kit.overlapping([{"t0": 0.0, "t1": 1.0}, {"t0": 0.5, "t1": 2.0}]))


if __name__ == "__main__":
    unittest.main()
