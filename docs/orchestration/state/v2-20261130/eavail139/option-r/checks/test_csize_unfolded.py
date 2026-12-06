#!/usr/bin/env python3
"""Tests for csize_unfolded.py: the per-cell rule and its branch edges, gate 3's size, fail-closed operands, and main
on the REAL committed 135 operands (step0b.json, the matrix CSV, both data products, the H2 definition) with a
synthetic O5 whose pin is patched to its own digest."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import csize_unfolded as cu  # noqa: E402

# a mutant copy outside the checkout names the checkout holding the real operands
REPO = Path(os.environ["CSIZE_TEST_REPO"]) if os.environ.get("CSIZE_TEST_REPO") else Path(
    subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                   check=True).stdout.strip())
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
REAL = ["docs/orchestration/state/eavail-switch-pricing-20261031/step0/step0b.json",
        f"{FD}/data-product/fd_data_product_C_total_plus_C_resp.csv", f"{FD}/data-product/fd_data_product.json",
        f"{FD}/with-vf/data-product/fd_data_product_vf.json", "nd-unfolding/pv-ladder/readouts/h2_definition.json",
        "nd-unfolding/s1_assemble.py", "nd-unfolding/s5p_stage1_inspect.py"]


def base():
    f135 = np.linspace(1.0, 2.5, 16)
    sigma = 0.1 * f135                       # s = 0.1 in every cell
    d_first = np.full(16, 0.02)              # 0.02 > 0.05 s = 0.005: the first-order branch
    d_first[[3, 9]] = 0.001                  # <= 0.005: the small branch
    f139 = f135 * (1.0 + d_first)
    return f139, f135, d_first, sigma


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def o5_npz(path: Path, xs=None, **meta_over):
    meta = {"schema": "s5p-numerics/1", "config": "R", "iters": 5, "construction": "data", "truth": "nominal",
            "estimator_seed": 42, "input_npz_sha256": cu.A1_SHA256, "bkg_dump_sha256": cu.BKG_SHA256,
            "slurm_job": cu.SLURM_JOB}
    meta.update(meta_over)
    if xs is None:
        xs = np.full(int(np.prod(cu.FINE_SHAPE)), 1e-40, np.float32)
    np.savez_compressed(path, xsec_flat=xs, shape=np.array(cu.FINE_SHAPE), meta=json.dumps(meta))
    return path


class TestUnfoldedCheck(unittest.TestCase):
    def test_exact_first_order_passes(self):
        res = cu.unfolded_check(*base())
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual([r["branch"] for r in res["cells"]].count("small"), 2)
        self.assertEqual(res["cells"][15]["cell"], "R15")

    def test_sign_flip_breaches(self):
        f139, f135, d, s = base()
        f139[4] = f135[4] * (1.0 - 0.001)    # opposite sign, |dev| 0.021 > bound 0.01
        res = cu.unfolded_check(f139, f135, d, s)
        self.assertEqual(res["verdict"], "BREACH")
        self.assertFalse(res["cells"][4]["pass"])
        self.assertFalse(res["cells"][4]["sign_match"])

    def test_zero_exact_shift_breaches_in_the_first_order_branch(self):
        # In this branch a sign mismatch implies |exact - first| >= |first| > max(0.5 |first|, 0.05 s), so the sign
        # clause can never be the only failing clause (dropping it is an equivalent mutant). Pin both edges anyway.
        f139, f135, d, s = base()
        d[4] = 0.006                          # bound = max(0.003, 0.005) = 0.005
        f139[4] = f135[4]                     # exact 0: sign 0 != +1, dev 0.006 > 0.005
        r = cu.unfolded_check(f139, f135, d, s)["cells"][4]
        self.assertFalse(r["pass"])
        self.assertFalse(r["sign_match"])
        f139[4] = f135[4] * (1.0 + 0.0011)    # same sign, dev 0.0049 <= 0.005
        self.assertTrue(cu.unfolded_check(f139, f135, d, s)["cells"][4]["pass"])

    def test_half_first_order_bound(self):
        f139, f135, d, s = base()
        d[6] = 0.04                           # bound = max(0.02, 0.005) = 0.02
        f139[6] = f135[6] * (1.0 + 0.04 + 0.0199)
        self.assertTrue(cu.unfolded_check(f139, f135, d, s)["cells"][6]["pass"])
        f139[6] = f135[6] * (1.0 + 0.04 + 0.0201)
        self.assertFalse(cu.unfolded_check(f139, f135, d, s)["cells"][6]["pass"])
        f139[6] = f135[6] * (1.0 + 0.04 + 0.02 * (1 - 1e-6))   # just inside: the bound is inclusive and not shrunk
        self.assertTrue(cu.unfolded_check(f139, f135, d, s)["cells"][6]["pass"])

    def test_floor_bound_is_005_s_when_larger(self):
        f139, f135, d, s = base()
        d[7] = 0.006                          # 0.5 |d| = 0.003 < 0.05 s = 0.005: bound 0.005
        f139[7] = f135[7] * (1.0 + 0.006 + 0.0045)
        self.assertTrue(cu.unfolded_check(f139, f135, d, s)["cells"][7]["pass"])
        f139[7] = f135[7] * (1.0 + 0.006 + 0.0055)
        self.assertFalse(cu.unfolded_check(f139, f135, d, s)["cells"][7]["pass"])

    def test_branch_threshold_is_strict(self):
        f139, f135, d, s = base()
        d[2] = 0.05 * (s[2] / f135[2])        # == 0.05 s bit for bit, computed as the checker does: the small branch
        f139[2] = f135[2] * (1.0 - 0.009)     # opposite sign but |exact| <= 0.1 s: passes only in the small branch
        res = cu.unfolded_check(f139, f135, d, s)
        self.assertEqual(res["cells"][2]["branch"], "small")
        self.assertTrue(res["cells"][2]["pass"])

    def test_small_branch_bound(self):
        f139, f135, d, s = base()
        f139[3] = f135[3] * (1.0 + 0.0099)
        self.assertTrue(cu.unfolded_check(f139, f135, d, s)["cells"][3]["pass"])
        f139[3] = f135[3] * (1.0 + 0.0101)
        self.assertFalse(cu.unfolded_check(f139, f135, d, s)["cells"][3]["pass"])

    def test_s_uses_f135_not_f139(self):
        f139, f135, d, s = base()
        d[3] = 0.0
        f139[3] = f135[3] * 1.0099            # |exact| 0.0099 <= 0.1 * sigma / f135 = 0.01
        self.assertAlmostEqual(cu.unfolded_check(f139, f135, d, s)["cells"][3]["s"], 0.1)

    def test_missing_nonfinite_nonpositive_fail(self):
        f139, f135, d, s = base()
        with self.assertRaises(cu.OperandError):
            cu.unfolded_check(f139[:15], f135, d, s)
        bad = f139.copy(); bad[1] = np.inf
        with self.assertRaises(cu.OperandError):
            cu.unfolded_check(bad, f135, d, s)
        bad = f135.copy(); bad[0] = 0.0
        with self.assertRaises(cu.OperandError):
            cu.unfolded_check(f139, bad, d, s)
        bad = s.copy(); bad[5] = -1.0
        with self.assertRaises(cu.OperandError):
            cu.unfolded_check(f139, f135, d, bad)


class TestCellmax(unittest.TestCase):
    def test_ceil_and_argmax(self):
        f = np.ones(16); m = np.diag(np.full(16, 0.01))   # sigma 0.1
        f139 = f.copy(); f139[11] = 1.0 - 0.0161             # |z| = 0.161 -> 0.17
        r = cu.cellmax(f139, f, m)
        self.assertEqual(r["ceil2"], "0.17")
        self.assertEqual(r["argmax"], "R11")
        self.assertAlmostEqual(r["max_abs_over_sigma"], 0.161)

    def test_uses_the_diagonal_only(self):
        f = np.ones(16); m = np.full((16, 16), 0.005); np.fill_diagonal(m, 0.04)   # sigma 0.2
        f139 = f + 0.02
        self.assertAlmostEqual(cu.cellmax(f139, f, m)["max_abs_over_sigma"], 0.1)

    def test_bad_matrix_fails(self):
        f = np.ones(16)
        with self.assertRaises(cu.OperandError):
            cu.cellmax(f, f, np.eye(15))
        m = np.eye(16); m[4, 4] = 0.0
        with self.assertRaises(cu.OperandError):
            cu.cellmax(f, f, m)


class TestCellsAndLoaders(unittest.TestCase):
    def test_cells_of_weights_by_volume_and_skips_unmapped(self):
        fm = np.array([0, 0, 1, -1] + [15] * 12)
        v = np.arange(1.0, 17.0)
        xs = np.ones(16)
        c = cu.cells_of(xs, fm, v)
        self.assertEqual(c[0], 3.0)           # volumes 1 + 2
        self.assertEqual(c[1], 3.0)
        self.assertEqual(c[15], sum(range(5, 17)))
        self.assertEqual(c.sum(), v.sum() - 4.0)

    def test_cells_of_size_and_finite(self):
        with self.assertRaises(cu.OperandError):
            cu.cells_of(np.ones(15), np.zeros(16, int), np.ones(16))
        xs = np.ones(16); xs[2] = np.nan
        with self.assertRaises(cu.OperandError):
            cu.cells_of(xs, np.zeros(16, int), np.ones(16))

    def test_vol_matches_the_shared_fine_volume(self):
        sys.path.insert(0, str(REPO / "nd-unfolding"))
        import s5p_stage1_inspect as s1
        self.assertTrue(np.array_equal(cu.vol(), np.asarray(s1.fine_volume()).ravel()))
        cu.load_vol()
        with mock.patch.object(cu, "VOL_SHA256", "0" * 64), self.assertRaises(cu.OperandError):
            cu.load_vol()

    def test_o5_meta_each_field_checked(self):
        with tempfile.TemporaryDirectory() as t:
            ok = o5_npz(Path(t) / "ok.npz")
            self.assertEqual(cu.load_o5(ok).size, int(np.prod(cu.FINE_SHAPE)))
            for k, v in (("schema", "s5p-universe/1"), ("config", "S"), ("iters", 4), ("construction", "pseudo"),
                         ("truth", "alt"), ("estimator_seed", 45), ("input_npz_sha256", "0" * 64),
                         ("bkg_dump_sha256", "0" * 64), ("slurm_job", "1")):
                with self.subTest(k=k), self.assertRaises(cu.OperandError):
                    cu.load_o5(o5_npz(Path(t) / f"{k}.npz", **{k: v}))
            with self.assertRaises(cu.OperandError):
                cu.load_o5(o5_npz(Path(t) / "short.npz", xs=np.ones(10, np.float32)))

    def test_csv_layout_checked(self):
        with tempfile.TemporaryDirectory() as t:
            good = [["cell"] + cu.CELLS] + [[c] + ["1.0" if i == j else "0.0" for j in range(16)]
                                             for i, c in enumerate(cu.CELLS)]
            def write(rows, name):
                p = Path(t) / name
                p.write_text("\n".join(",".join(r) for r in rows) + "\n")
                return p
            self.assertEqual(cu.load_csv(write(good, "g.csv")).shape, (16, 16))
            swapped = [list(r) for r in good]; swapped[0][1], swapped[0][2] = swapped[0][2], swapped[0][1]
            badlab = [list(r) for r in good]; badlab[5][0] = "R99"
            text = [list(r) for r in good]; text[3][3] = "x"
            for rows, n in ((swapped, "s.csv"), (badlab, "l.csv"), (text, "t.csv"), (good[:-1], "m.csv")):
                with self.subTest(n=n), self.assertRaises(cu.OperandError):
                    cu.load_csv(write(rows, n))

    def test_same_refuses_above_tol(self):
        a = np.ones(16)
        self.assertEqual(cu.same(a, a, "x"), 0.0)
        with self.assertRaises(cu.OperandError):
            cu.same(a * (1 + 2e-12), a, "x")


class TestMainOnRealOperands(unittest.TestCase):
    """main against the committed 135 operands; O5 is synthetic, its pin patched to its own digest."""

    def run_main(self, repo: Path, o5: Path, out: Path, **pins) -> int:
        with mock.patch.multiple(cu, O5_SHA256=sha(o5), **pins):
            return cu.main(["--o5", str(o5), "--repo", str(repo), "--out", str(out)])

    def test_real_controls_and_both_arms(self):
        with tempfile.TemporaryDirectory() as t:
            o5 = o5_npz(Path(t) / "data_b-_j-.npz")
            rc = self.run_main(REPO, o5, Path(t) / "r.json")
            rec = json.loads((Path(t) / "r.json").read_text())
            self.assertEqual(rec["verdict"], "BREACH", rec.get("error"))   # a flat synthetic O5 is far from f135
            self.assertEqual(rc, 1)
            for k, v in rec["controls"].items():
                self.assertLessEqual(v, cu.TOL_F, k)
            g3 = rec["gate3_eav_cellmax"]
            self.assertEqual(g3["with"]["matrix"], "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e")
            self.assertEqual(g3["without"]["matrix"], "C_total_plus_C_resp_plus_DeltaC_e")
            self.assertEqual(rec["pins"]["o5"], sha(o5))
            self.assertEqual(len(rec["cells"]), 16)

    def test_unpinned_o5_is_operand(self):
        with tempfile.TemporaryDirectory() as t:
            o5 = o5_npz(Path(t) / "data_b-_j-.npz")
            rc = cu.main(["--o5", str(o5), "--repo", str(REPO), "--out", str(Path(t) / "r.json")])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads((Path(t) / "r.json").read_text())["verdict"], "OPERAND")

    def test_edited_step0b_cells_refused_by_the_f_control(self):
        with tempfile.TemporaryDirectory() as t:
            repo = Path(t) / "repo"
            for rel in REAL:
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, repo / rel)
            p = repo / REAL[0]
            d = json.loads(p.read_text())
            d["a_unfolded_cells_135"][8] *= 1 + 1e-9
            p.write_text(json.dumps(d))
            o5 = o5_npz(Path(t) / "data_b-_j-.npz")
            rc = self.run_main(repo, o5, Path(t) / "r.json", STEP0B_SHA256=sha(p))
            rec = json.loads((Path(t) / "r.json").read_text())
            self.assertEqual(rc, 2)
            self.assertIn("f135 (step0b)", rec["error"])

    def test_edited_csv_refused_by_the_matrix_control(self):
        with tempfile.TemporaryDirectory() as t:
            repo = Path(t) / "repo"
            for rel in REAL:
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO / rel, repo / rel)
            p = repo / REAL[1]
            rows = [r.split(",") for r in p.read_text().splitlines()]
            rows[4][4] = repr(float(rows[4][4]) * (1 + 1e-9))
            p.write_text("\n".join(",".join(r) for r in rows) + "\n")
            o5 = o5_npz(Path(t) / "data_b-_j-.npz")
            rc = self.run_main(repo, o5, Path(t) / "r.json", CSV_SHA256=sha(p))
            self.assertEqual(rc, 2)
            self.assertIn("matrix CSV", json.loads((Path(t) / "r.json").read_text())["error"])

    def test_refuses_protected_basename_and_existing_out(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "r.json"
            self.assertEqual(cu.main(["--o5", str(Path(t) / "of_inputs_5d.npz"), "--repo", str(REPO),
                                      "--out", str(out)]), 2)
            self.assertFalse(out.exists())
            out.write_text("{}")
            self.assertEqual(cu.main(["--o5", "x.npz", "--repo", str(REPO), "--out", str(out)]), 2)
            self.assertEqual(out.read_text(), "{}")


if __name__ == "__main__":
    unittest.main()
