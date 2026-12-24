"""Tests for fix study step (iii)'s rerun: the derived runner (tests/pfb_s_rerun_derived.py) and
fb_pilot_s_rerun_read.py (the read with the rerun's root, and the witness that the rerun repeats job 62947303)."""
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
sys.path.insert(0, str(ND / "tests"))
import fb_pilot_s_rerun_read as R  # noqa: E402
import pfb_s_rerun_derived as T  # noqa: E402


def derived_lines() -> list:
    return (ND / T.DERIVED).read_text().split("\n")


def line_with(text: str) -> str:
    hits = [ln for ln in derived_lines() if text in ln]
    if len(hits) != 1:
        raise AssertionError(f"{len(hits)} derived lines contain {text!r}")
    return hits[0]


class Derived(unittest.TestCase):
    def test_parent_is_the_bound_file(self):
        self.assertEqual(hashlib.sha256((ND / T.PARENT).read_bytes()).hexdigest(), T.PARENT_SHA256)

    def test_derived_file_is_the_parent_with_only_the_table_changed(self):
        rebuilt = T.derive((ND / T.PARENT).read_text())
        self.assertEqual((ND / T.DERIVED).read_text(), rebuilt)

    def test_the_table_changes_exactly_the_declared_parent_lines(self):
        self.assertEqual(sorted(T.CHANGES), [1, 8, 122, 126, 181, 182, 266, 267])
        parent = (ND / T.PARENT).read_text().split("\n")
        for n in (1, 126):  # the two insertions keep their parent line first
            self.assertEqual(T.CHANGES[n][0], parent[n - 1])

    def test_the_values(self):
        self.assertIn("#SBATCH --time=1:15:00", derived_lines())
        self.assertIn("ROOT_DECLARED=/pscratch/sd/j/josephrb/pfbs-20261210", derived_lines())
        self.assertEqual(R.ROOT_RERUN, T.ROOT_RERUN)
        self.assertEqual(T.TL_S, 75 * 60)

    def test_bash_syntax(self):
        subprocess.run(["bash", "-n", str(ND / T.DERIVED)], check=True)

    def test_executable_like_its_parent(self):
        self.assertEqual(os.stat(ND / T.DERIVED).st_mode & 0o777, os.stat(ND / T.PARENT).st_mode & 0o777)


class Rules(unittest.TestCase):
    """Each changed rule, run as the derived file's own text."""

    def tl(self, value: str) -> int:
        a, b = line_with('[ "$TL" = "01:15:00" ]'), line_with("is not --time=1:15:00")
        script = f'preflight() {{ exit 2; }}; TL={value}\n{a}\n{b}\nexit 0\n'
        return subprocess.run(["bash", "-c", script]).returncode

    def test_timelimit_preflight(self):
        self.assertEqual(self.tl("01:15:00"), 0)
        for bad in ("00:50:00", "01:15:01", "02:00:00", "1-01:15:00", "''"):
            self.assertEqual(self.tl(bad), 2, bad)

    def projection(self, before_round1: int, w1: int) -> int:
        lim = line_with("PROJ_LIMIT=$((")
        cond = line_with('-gt "$PROJ_LIMIT"')
        script = f"JOBT0=1000; t0=$((1000 + {before_round1})); w1={w1}\n{lim}\n{cond}\n exit 7\nfi\nexit 0\n"
        return subprocess.run(["bash", "-c", script]).returncode

    def test_projection_limit_is_tl_minus_prep_minus_margin(self):
        # 62947303's measured numbers: 609 s before round 1, w1 = 977 s: 2,931 <= 4,500 - 609 - 300 = 3,591
        self.assertEqual(self.projection(609, 977), 0)
        self.assertEqual(self.projection(609, 1197), 0)   # 3,591 exactly: allowed
        self.assertEqual(self.projection(609, 1198), 7)   # 3,594 > 3,591: the stop
        self.assertEqual(self.projection(1500, 977), 7)   # a slow prep: 2,931 > 2,700


def write_npz(path: Path, arrays: dict, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **arrays, meta=json.dumps(meta))


META = {"schema": "s5p-numerics/1", "pseudo_seed": 991000, "jitter_seed": 1, "slurm_job": "62947303",
        "slurm_step": "0", "seconds_load": 1.5, "seconds_unfold": 600.0,
        "pilot_fb": {"set": "E1", "gate_seconds": 160.1, "gates_pass": {"G2": True}}}


def make_root(root: Path, job: str, seconds: float, mutate=None) -> None:
    arrays = {"xsec_flat": np.arange(12, dtype=np.float64) / 7.0, "shape": np.array([3, 4])}
    meta = json.loads(json.dumps(META))
    meta.update(slurm_job=job, seconds_unfold=seconds)
    meta["pilot_fb"]["gate_seconds"] = seconds / 4
    side = {"schema": "pfb", "product": "pfb_E1_b-_j1.npz", "product_sha256": job * 2, "gate_seconds": seconds,
            "gates": {"G3": {"pass": True}}}
    trace = {"arm": "A0", "jitter_seed": None, "seconds_load": seconds}
    if mutate:
        mutate(arrays, meta, side, trace)
    write_npz(root / "runs/E1/pfb_E1_b-_j1.npz", arrays, meta)
    (root / "runs/E1/pfb_E1_b-_j1.pfb.json").write_text(json.dumps(side))
    (root / "runs/A0R").mkdir(parents=True, exist_ok=True)
    with gzip.open(root / "runs/A0R/rs1_A0_b-_j-.trace.json.gz", "wt") as fh:
        json.dump(trace, fh)
    (root / "edges").mkdir(parents=True, exist_ok=True)
    (root / "edges/INDEX.json").write_text('{"schema": "pfb-edges/1"}\n')
    (root / "edges/E1_clf1.json").write_text("[0.5, 1.5]\n")


class Witness(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old, self.new = Path(self.tmp.name) / "old", Path(self.tmp.name) / "new"
        make_root(self.old, "62947303", 600.0)

    def tearDown(self):
        self.tmp.cleanup()

    def run_witness(self, mutate=None) -> dict:
        make_root(self.new, "63000001", 655.5, mutate)
        return R.witness(self.old, self.new)

    def test_a_pure_repeat_is_equal(self):
        rec = self.run_witness()
        self.assertEqual(rec["witness"], "EQUAL", rec["diffs"])
        self.assertEqual(rec["compared"], 5)

    def test_an_array_bit_is_a_stop(self):
        def m(arrays, meta, side, trace):
            arrays["xsec_flat"][3] = np.nextafter(arrays["xsec_flat"][3], 1.0)
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_an_array_dtype_is_a_stop(self):
        def m(arrays, meta, side, trace):
            arrays["shape"] = arrays["shape"].astype(np.int32)
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_a_meta_field_outside_volatile_is_a_stop(self):
        def m(arrays, meta, side, trace):
            meta["pseudo_seed"] = 991001
        rec = self.run_witness(m)
        self.assertEqual(rec["witness"], "STOP")
        self.assertTrue(any("pseudo_seed" in d for d in rec["diffs"]))

    def test_a_nested_gate_bit_is_a_stop(self):
        def m(arrays, meta, side, trace):
            meta["pilot_fb"]["gates_pass"]["G2"] = False
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_an_extra_meta_key_is_a_stop(self):
        def m(arrays, meta, side, trace):
            meta["host"] = "nid001"
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_a_sidecar_gate_record_is_a_stop(self):
        def m(arrays, meta, side, trace):
            side["gates"]["G3"]["pass"] = False
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_a_trace_field_is_a_stop(self):
        def m(arrays, meta, side, trace):
            trace["arm"] = "A1"
        self.assertEqual(self.run_witness(m)["witness"], "STOP")

    def test_an_edge_byte_is_a_stop(self):
        make_root(self.new, "63000001", 655.5)
        (self.new / "edges/E1_clf1.json").write_text("[0.5, 1.50001]\n")
        self.assertEqual(R.witness(self.old, self.new)["witness"], "STOP")

    def test_a_missing_product_is_a_stop(self):
        make_root(self.new, "63000001", 655.5)
        (self.new / "runs/E1/pfb_E1_b-_j1.npz").unlink()
        rec = R.witness(self.old, self.new)
        self.assertEqual(rec["witness"], "STOP")
        self.assertTrue(any("missing" in d for d in rec["diffs"]))

    def test_an_empty_old_root_is_a_stop(self):
        make_root(self.new, "63000001", 655.5)
        rec = R.witness(Path(self.tmp.name) / "nothing", self.new)
        self.assertEqual(rec["witness"], "STOP")

    def test_volatile_is_the_closed_list(self):
        self.assertEqual(R.VOLATILE, {"slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "gate_seconds"})

    def test_the_cli_exit_codes(self):
        make_root(self.new, "63000001", 655.5)
        self.assertEqual(R.main(["witness", "--old", str(self.old), "--new", str(self.new)]), 0)
        (self.new / "edges/INDEX.json").write_text("{}\n")
        self.assertEqual(R.main(["witness", "--old", str(self.old), "--new", str(self.new)]), 3)


class Read(unittest.TestCase):
    def test_the_read_passes_the_rerun_root_to_the_bound_analyzer(self):
        seen = {}
        fake = types.SimpleNamespace(
            UNREADABLE=(OSError, ValueError), out_problem=lambda out, stage, runs: None,
            analyze=lambda *a, **k: seen.update(k) or {"outcome": {"outcome": "X"}},
            write_new=lambda p, t: Path(p).write_text(t))
        with tempfile.TemporaryDirectory() as d:
            st = Path(d) / "job-status.json"
            st.write_text("{}")
            orig = R.bound_analyzer
            R.bound_analyzer = lambda deploy: fake
            try:
                R.main(["read", "--runs", d, "--stage", d, "--job-status", str(st), "--job", "1", "--deploy", d,
                        "--pin", "x", "--out", str(Path(d) / "o.json")])
            finally:
                R.bound_analyzer = orig
        self.assertEqual(seen.get("root_declared"), "/pscratch/sd/j/josephrb/pfbs-20261210")

    def test_the_bound_analyzer_takes_root_declared(self):
        import inspect
        sys.path.insert(0, str(ND))
        import fb_pilot_s_analyze as fb
        self.assertIn("root_declared", inspect.signature(fb.analyze).parameters)
        self.assertEqual(fb.ROOT_DECLARED, "/pscratch/sd/j/josephrb/pfbs-20261209")


if __name__ == "__main__":
    unittest.main(verbosity=2)
