#!/usr/bin/env python3
"""Tests of a0n_coverage.py (local, synthetic; no NERSC). The driver under test is A0N_COVERAGE_PATH (default beside
this file), so mutants can run against a copy. The world is test_a0n_job.World's: a synthetic of_inputs, a replay copy
whose input pin is the synthetic npz's, and a synthetic fine rho npz for A7_genie_cv.
- Clean case: every truth PASS, RESULT ok.
- A planted zero: rho = 0 on a block of fine cells (the A7_nuwro situation) gives A7_genie_cv FAIL, with the count of
  required rows and their first indices computed independently here.
- An undeclared fine rho (its readset row removed) trips the fence: RESULT fence-stop.
- coverage_row's rule: required = pass_reco OR pass_truth; r <= 0 or not finite on a required row is counted; zeros
  elsewhere are allowed.
Run: python3 -I -B test_a0n_coverage.py
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
COV = Path(os.environ.get("A0N_COVERAGE_PATH", HERE / "a0n_coverage.py"))
sys.path.insert(0, str(HERE))
import test_a0n_job as TJ  # noqa: E402

TRUTHS = "nominal,W1,W2,A7_mnvtune,A7_genie_cv,closure_nuwro"


def load_cov():
    spec = importlib.util.spec_from_file_location("a0n_coverage_under_test", COV)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(world, drop_roles=()):
    rp, rs = world.root / "replay.json", world.root / "readset-job.tsv"
    rp.write_text(json.dumps(world.replay))
    lines = ["truth\trole\tread_mode\tpath\tsha256"]
    for t, role, mode, path, pin in world.rows:
        if role in drop_roles:
            continue
        pin = pin if pin else TJ.sha(path)
        lines.append("\t".join((t, role, mode, path, pin)))
    rs.write_text("\n".join(lines) + "\n")
    p = subprocess.run([sys.executable, "-I", "-B", str(COV), "--deploy", str(TJ.REPO), "--ns", str(world.ns),
                        "--replay", str(rp), "--readset", str(rs), "--truths", TRUTHS],
                       capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(world.root)},
                       cwd=str(TJ.REPO), timeout=900)
    out = world.ns / "out" / "coverage.jsonl"
    rows = [json.loads(l) for l in out.read_text().splitlines()] if out.exists() else []
    return p, {x["truth"]: x for x in rows if x["row"] == "truth"}, [x for x in rows if x["row"] == "summary"]


def plant_zero_rho(world, fraction=0.3):
    """rho = 0 on the first `fraction` of fine cells of A7_genie_cv; repins the hypothesis file and the replay."""
    with np.load(world.rho) as z:
        rho = np.array(z["rho"], float)
    rho[: int(fraction * rho.size)] = 0.0
    np.savez(world.rho, rho=rho)
    hyp = Path(world.replay["truths"]["A7_genie_cv"]["source"])
    fine = json.loads(hyp.read_text())
    fine["rho_npz"] = {"path": str(world.rho), "sha256": TJ.sha(world.rho)}
    hyp.write_text(json.dumps(fine))
    world.replay["truths"]["A7_genie_cv"]["hypothesis_sha256"] = TJ.sha(hyp)
    world.rows = [r if r[1] != "fine-rho" else (r[0], r[1], r[2], r[3], TJ.sha(world.rho)) for r in world.rows]
    return rho


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.w = TJ.World(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def test_clean_world_passes(self):
        p, truths, summ = run(self.w)
        self.assertIn("RESULT ok", p.stdout, p.stderr[-3000:])
        self.assertEqual(set(truths), set(TRUTHS.split(",")))
        for t, x in truths.items():
            self.assertEqual((x["verdict"], x["required_r_le_0_or_nonfinite"]), ("PASS", 0), (t, x))
        self.assertEqual(summ[0]["verdicts"], {"PASS": 6, "FAIL": 0, "ERROR": 0})
        out = self.w.ns / "out"
        self.assertEqual((out / "fence-trips.log").read_text(), "")
        for line in (out / "SHA256SUMS").read_text().splitlines():
            want, name = line.split("  ", 1)
            self.assertEqual(TJ.sha(out / name), want, name)
        self.assertNotIn("xsec_flat", (out / "coverage.jsonl").read_text())

    def test_a_planted_zero_rho_fails_its_truth_with_an_independent_count(self):
        rho = plant_zero_rho(self.w)
        p, truths, summ = run(self.w)
        self.assertIn("RESULT fail", p.stdout, p.stderr[-3000:])
        x = truths["A7_genie_cv"]
        self.assertEqual(x["verdict"], "FAIL")
        # independent: which synthetic MC rows sit in a zeroed fine cell, among the required rows
        import s5p_stage1_inspect as s5p
        with np.load(self.w.npz, allow_pickle=True) as z:
            gen, req = np.asarray(z["MCgen"], float), np.asarray(z["pass_reco"], bool) | np.asarray(z["pass_truth"], bool)
        fine = json.loads(Path(self.w.replay["truths"]["A7_genie_cv"]["source"]).read_text())
        fe = [np.asarray(e, float) for e in fine["fine_edges"]]
        idx = [np.searchsorted(e, gen[:, k], side="right") - 1 for k, e in enumerate(fe)]
        ok = np.all([(i >= 0) & (i < len(e) - 1) for i, e in zip(idx, fe)], axis=0)
        flat = np.full(gen.shape[0], -1)
        flat[ok] = np.ravel_multi_index([i[ok] for i in idx], [len(e) - 1 for e in fe])
        zero_rows = ok & (rho[np.clip(flat, 0, None)] == 0.0)
        want = np.flatnonzero(req & zero_rows)
        self.assertGreater(len(want), 0)
        self.assertEqual(x["required_r_le_0_or_nonfinite"], len(want))
        self.assertEqual(x["first_row_indices"], [int(i) for i in want[:10]])
        self.assertEqual(truths["W1"]["verdict"], "PASS")

    def test_an_undeclared_fine_rho_trips_the_fence(self):
        p, truths, summ = run(self.w, drop_roles=("fine-rho",))
        self.assertIn("RESULT fence-stop", p.stdout)
        self.assertTrue(any(l.startswith("[STOP] fence:") and str(self.w.rho) in l for l in p.stdout.splitlines()))

    def test_inputs_pin_mismatch_refuses(self):
        self.w.replay["input_npz_sha256"] = "0" * 64
        p, truths, summ = run(self.w)
        self.assertIn("RESULT refused", p.stdout)
        self.assertEqual(truths, {})


class Rule(unittest.TestCase):
    def test_required_rows_only(self):
        C = load_cov()
        r = np.array([1.0, 0.0, 0.0, -1.0, np.nan, 2.0])
        req = np.array([True, True, False, False, True, True])
        x = C.coverage_row("T", r, req)
        self.assertEqual((x["required"], x["required_r_le_0_or_nonfinite"], x["required_nonfinite"]), (4, 2, 1))
        self.assertEqual(x["first_row_indices"], [1, 4])
        self.assertEqual(x["all_r_le_0"], 3)
        self.assertEqual((x["required_r_min"], x["verdict"]), (0.0, "FAIL"))
        y = C.coverage_row("T", np.array([1.0, 0.0, 3.0]), np.array([True, False, True]))
        self.assertEqual((y["verdict"], y["required_r_le_0_or_nonfinite"], y["required_r_min"]), ("PASS", 0, 1.0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
