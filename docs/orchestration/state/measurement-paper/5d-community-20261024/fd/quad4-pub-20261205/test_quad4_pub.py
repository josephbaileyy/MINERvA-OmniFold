#!/usr/bin/env python3
"""Tests for quad4_pub.py. Every control is shown to fail on a mutated copy, never on the live tree, and the
published quadrant sums are never formed from the real release (published_side is tested on synthetic values).

Run: QUAD4_REPO=<worktree> python3 -I test_quad4_pub.py
"""
from __future__ import annotations

import copy
import importlib.util
import json
import math
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("QUAD4_REPO", HERE.parents[6])).resolve()
spec = importlib.util.spec_from_file_location("quad4_pub", HERE / "quad4_pub.py")
Q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(Q)


def real(key: str) -> Path:
    return REPO / Q.PINS[key][0]


class TestRule(unittest.TestCase):
    """The rule, against values worked out by hand (s16 = 3, slow = 4: lo = 2, hi = 10)."""

    def test_agree(self):
        self.assertEqual(Q.rule(2.0, 3.0, 4.0)["outcome"], "agree")
        self.assertEqual(Q.rule(-2.0, 3.0, 4.0)["outcome"], "agree")

    def test_below(self):
        r = Q.rule(6.0, 3.0, 4.0)
        self.assertEqual(r["outcome"], "agree below a correlation")
        self.assertAlmostEqual(r["rho_star"], (9 + 16 - 9) / 24)
        self.assertAlmostEqual(r["z_rho0"], 6.0 / 5.0)
        self.assertEqual(Q.rule(10.0, 3.0, 4.0)["outcome"], "agree below a correlation")

    def test_differ(self):
        self.assertEqual(Q.rule(10.0001, 3.0, 4.0)["outcome"], "differ")
        self.assertEqual(Q.rule(-11.0, 3.0, 4.0)["outcome"], "differ")


class TestPrintedTol(unittest.TestCase):
    def test_tol(self):
        self.assertAlmostEqual(Q.printed_tol("9.83e-41") / 0.5e-43, 1, places=6)
        self.assertAlmostEqual(Q.printed_tol("3.734961e-82") / 0.5e-88, 1, places=6)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="quad4-test-"))

    def tearDown(self):
        shutil.rmtree(self.td)

    def copy(self, key: str) -> Path:
        dst = self.td / Path(Q.PINS[key][0]).name
        shutil.copyfile(real(key), dst)
        return dst


class TestPins(Tmp):
    def test_real_pass(self):
        self.assertEqual(set(Q.check_pins(REPO)), set(Q.PINS))

    def test_one_byte_fails(self):
        fake = self.td / "repo"
        for key, (rel, _) in Q.PINS.items():
            (fake / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, fake / rel)
        p = fake / Q.PINS["TOT"][0]
        p.write_bytes(p.read_bytes() + b" ")
        with self.assertRaisesRegex(Q.Stop, "C-IN TOT"):
            Q.check_pins(fake)

    def test_missing_fails(self):
        with self.assertRaisesRegex(Q.Stop, "C-IN"):
            Q.check_pins(self.td)


class TestPublished(Tmp):
    @classmethod
    def setUpClass(cls):
        cls.x, cls.V = Q.load_pub(real("PUB"))

    def test_text_pass(self):
        r = Q.check_pub_text(self.x, self.V, real("PUBTXT"), real("PUBCOV"))
        self.assertEqual(r["data_rows"], 224)
        self.assertEqual(r["cov_elements_checked"], 224 * 224)

    def test_text_value_mutated(self):
        p = self.copy("PUBTXT")
        s = p.read_text()
        self.assertIn("\n1,3,1.37e-39,", s)
        p.write_text(s.replace("\n1,3,1.37e-39,", "\n1,3,1.38e-39,", 1))
        with self.assertRaisesRegex(Q.Stop, "C-AX: value"):
            Q.check_pub_text(self.x, self.V, p, real("PUBCOV"))

    def test_layout_transposed_fails(self):
        x2 = np.array([self.x[iz * Q.N_PT + ip] if iz * Q.N_PT + ip < self.x.size else 0.0
                       for ip in range(Q.N_PT) for iz in range(Q.N_PZ)])
        with self.assertRaises(Q.Stop):
            Q.check_pub_text(x2, self.V, real("PUBTXT"), real("PUBCOV"))

    def test_cov_element_mutated(self):
        V2 = self.V.copy()
        V2[0, 1] *= 1.01
        with self.assertRaisesRegex(Q.Stop, r"C-AX: V\[0,1\]"):
            Q.check_pub_text(self.x, V2, real("PUBTXT"), real("PUBCOV"))

    def test_corners_pass(self):
        r, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        self.assertEqual(r["n"], 19)
        self.assertEqual(len(corners), 19)
        t = math.tan(math.radians(20))
        for i in corners:
            ip, iz = divmod(i, Q.N_PZ)
            self.assertGreaterEqual(Q.PUB_PT_EDGES[ip], t * Q.PUB_PZ_EDGES[iz + 1])
        self.assertGreater(r["min_margin_pt_lo_minus_tan_pz_hi_GeV"], 0.0)

    def test_corner_with_variance_fails(self):
        _, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        i = min(corners)
        V2 = self.V.copy()
        V2[i, i] = 1e-82
        with self.assertRaisesRegex(Q.Stop, "C-CORNER"):
            Q.check_corners(self.x, V2, real("TUNE"))

    def test_corner_offdiag_fails(self):
        _, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        i = min(corners)
        V2 = self.V.copy()
        V2[i, 0] = 1e-90
        with self.assertRaisesRegex(Q.Stop, "C-CORNER: a corner bin"):
            Q.check_corners(self.x, V2, real("TUNE"))

    def test_tune_extra_zero_fails(self):
        p = self.copy("TUNE")
        s = p.read_text()
        self.assertIn("\n1,1,1.09e-40", s)
        p.write_text(s.replace("\n1,1,1.09e-40", "\n1,1,0.00e+00", 1))
        with self.assertRaisesRegex(Q.Stop, "C-CORNER"):
            Q.check_corners(self.x, self.V, p)

    def test_total_pass_and_scaled_fails(self):
        _, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        self.assertEqual(Q.check_total(self.x, corners)["n_bins"], 205)
        with self.assertRaisesRegex(Q.Stop, "C-TOT"):
            Q.check_total(self.x * 1.001, corners)

    def test_quadrant_bins_tile(self):
        n = {k: len(Q.quadrant_bins(q)) for k, q in Q.QUADRANTS.items()}
        self.assertEqual(n, {"QA": 48, "QB": 80, "QC": 36, "QD": 60})

    def test_published_side_synthetic(self):
        """Synthetic: x = 1 off the corners, 0 on them; V = I off the corners. Then S_q is the quadrant's
        non-corner area and the 4x4 covariance is diagonal with the sums of squared areas."""
        _, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        xs = np.array([0.0 if i in corners else 1.0 for i in range(224)])
        Vs = np.diag(xs)
        r = Q.published_side(xs, Vs, corners)
        for name, q in Q.QUADRANTS.items():
            bins = [(ip, iz) for ip, iz in Q.quadrant_bins(q) if Q.gidx(ip, iz) not in corners]
            area = sum(Q.bin_area(ip, iz) for ip, iz in bins)
            self.assertAlmostEqual(r["quadrants"][name]["S"] / area, 1.0, places=12)
            self.assertAlmostEqual(r["cov4"][list(Q.QUADRANTS).index(name)] [list(Q.QUADRANTS).index(name)]
                                   / sum(Q.bin_area(ip, iz) ** 2 for ip, iz in bins), 1.0, places=12)
        self.assertEqual({k: v["n_corner_bins"] for k, v in r["quadrants"].items()},
                         {"QA": 0, "QB": 0, "QC": 17, "QD": 2})

    def test_published_side_nonzero_corner_fails(self):
        _, corners = Q.check_corners(self.x, self.V, real("TUNE"))
        xs = np.ones(224)
        with self.assertRaisesRegex(Q.Stop, "C-CORNER"):
            Q.published_side(xs, np.eye(224), corners)


class TestSixteen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dp = json.loads(real("DP").read_text())
        cls.cr = json.loads(real("CR").read_text())
        cls.h2 = json.loads(real("H2").read_text())

    def test_pass(self):
        r = Q.sixteen_side(self.dp, self.h2, self.cr)
        self.assertEqual(r["quadrants"]["QC"]["label"], "complete")
        self.assertEqual(sorted(r["quadrants"]["QA"]["unreported_boxes_P5"]), ["2", "6"])

    def test_cr_s16_shift_fails(self):
        cr = copy.deepcopy(self.cr)
        cr["quadrants"]["QB"]["S16"] *= 1 + 1e-10
        with self.assertRaisesRegex(Q.Stop, "C-16: QB S16"):
            Q.sixteen_side(self.dp, self.h2, cr)

    def test_cr_sigma_shift_fails(self):
        cr = copy.deepcopy(self.cr)
        cr["quadrants"]["QD"]["sigma16_reported"] *= 1 + 1e-7
        with self.assertRaisesRegex(Q.Stop, "C-16: QD sigma16"):
            Q.sixteen_side(self.dp, self.h2, cr)

    def test_wrong_matrix_fails(self):
        dp = copy.deepcopy(self.dp)
        dp["matrices"][Q.REP] = dp["matrices"][Q.NOPL]
        with self.assertRaisesRegex(Q.Stop, "sigma16"):
            Q.sixteen_side(dp, self.h2, self.cr)

    def test_cell_moved_fails(self):
        dp = copy.deepcopy(self.dp)
        dp["cells"][3]["box"]["pz"] = [4.5, 60.0]
        with self.assertRaisesRegex(Q.Stop, "C-16: QA cells"):
            Q.sixteen_side(dp, self.h2, self.cr)

    def test_box_dropped_fails(self):
        cr = copy.deepcopy(self.cr)
        del cr["quadrants"]["QA"]["unreported_boxes_P5"]["6"]
        with self.assertRaisesRegex(Q.Stop, "C-16: QA boxes"):
            Q.sixteen_side(self.dp, self.h2, cr)


class TestPsdAndMain(Tmp):
    def test_psd(self):
        self.assertTrue(Q.psd("ok", np.eye(4))["pass"])
        with self.assertRaisesRegex(Q.Stop, "C-PSD"):
            Q.psd("neg", np.diag([1.0, 1.0, 1.0, -1e-3]))
        A = np.eye(4)
        A[0, 1] = 0.1
        with self.assertRaisesRegex(Q.Stop, "not symmetric"):
            Q.psd("asym", A)

    def test_out_not_empty(self):
        (self.td / "x").write_text("x")
        self.assertEqual(Q.main(["--repo", str(REPO), "--out", str(self.td)]), 2)

    def test_stop_path_writes_record(self):
        out = self.td / "out"
        rc = Q.main(["--repo", str(self.td / "no-repo"), "--out", str(out)])
        self.assertEqual(rc, 3)
        rec = json.loads((out / "quad4.json").read_text())
        self.assertIn("C-IN", rec["stop"])
        self.assertTrue((out / "stdout.txt").read_text().startswith("QUAD4-EXIT rc=3 STOP"))


class TestV11(Tmp):
    """v1.1 (after read r1): corner columns, exact printed zeros, the entry count, an off-diagonal synthetic
    projection checked against independently computed areas, and negative tests for the axes and the tiling."""

    @classmethod
    def setUpClass(cls):
        cls.x, cls.V = Q.load_pub(real("PUB"))
        _, cls.corners = Q.check_corners(cls.x, cls.V, real("TUNE"))

    def test_corner_column_fails(self):
        i = min(self.corners)
        V2 = self.V.copy()
        V2[0, i] = 1e-90
        with self.assertRaisesRegex(Q.Stop, "C-CORNER: a corner bin"):
            Q.check_corners(self.x, V2, real("TUNE"))

    def test_printed_zero_must_be_exact(self):
        i = min(self.corners)
        V2 = self.V.copy()
        V2[i, 5] = 1e-90           # far below the old 5e-7 absolute tolerance on a printed 0.000000e+00
        with self.assertRaisesRegex(Q.Stop, "printed exact zero"):
            Q.check_pub_text(self.x, V2, real("PUBTXT"), real("PUBCOV"))
        x2 = self.x.copy()
        x2[i] = 1e-60
        with self.assertRaisesRegex(Q.Stop, "printed exact zero"):
            Q.check_pub_text(x2, self.V, real("PUBTXT"), real("PUBCOV"))

    def test_cov_text_count_and_uniqueness(self):
        lines = real("PUBCOV").read_text().splitlines()
        p = self.td / "cov-missing.txt"
        p.write_text("\n".join(lines[:-1]) + "\n")
        with self.assertRaisesRegex(Q.Stop, "covariance text entries"):
            Q.check_pub_text(self.x, self.V, real("PUBTXT"), p)
        p2 = self.td / "cov-dup.txt"
        p2.write_text("\n".join(lines[:-1] + [lines[1]]) + "\n")
        with self.assertRaisesRegex(Q.Stop, "repeated"):
            Q.check_pub_text(self.x, self.V, real("PUBTXT"), p2)
        p3 = self.td / "cov-range.txt"
        p3.write_text("\n".join(lines[:-1] + ["224,0,0.000000e+00"]) + "\n")
        with self.assertRaisesRegex(Q.Stop, "out of range"):
            Q.check_pub_text(self.x, self.V, real("PUBTXT"), p3)

    def test_offdiagonal_projection_independent(self):
        """Random PSD V (zero on the corners) and random x: S and the 4x4 must equal sums written out here from
        the edges, without bin_area or quadrant_bins."""
        rng = np.random.default_rng(7)
        keep = np.array([i not in self.corners for i in range(224)])
        A = rng.normal(size=(224, 224)) * keep[:, None]
        Vs = A @ A.T
        xs = np.where(keep, rng.uniform(1, 2, 224), 0.0)
        r = Q.published_side(xs, Vs, self.corners)
        pt, pz = np.array(Q.PUB_PT_EDGES), np.array(Q.PUB_PZ_EDGES)
        W = np.zeros((4, 224))
        for k, (lo_t, hi_t, lo_z, hi_z) in enumerate([(0, .7, 1.5, 4.5), (0, .7, 4.5, 60), (.7, 4.5, 1.5, 4.5),
                                                       (.7, 4.5, 4.5, 60)]):
            for ip in range(14):
                for iz in range(16):
                    if pt[ip] >= lo_t and pt[ip + 1] <= hi_t and pz[iz] >= lo_z and pz[iz + 1] <= hi_z:
                        W[k, ip * 16 + iz] = (pt[ip + 1] - pt[ip]) * (pz[iz + 1] - pz[iz])
        np.testing.assert_allclose([r["quadrants"][q]["S"] for q in Q.QUADRANTS], W @ xs, rtol=1e-12)
        np.testing.assert_allclose(r["cov4"], W @ Vs @ W.T, rtol=1e-10)
        self.assertGreater(abs((W @ Vs @ W.T)[0, 3]), 0)   # the off-diagonal terms are exercised

    def test_axes_mismatch_fails(self):
        saved = Q.PUB_PZ_EDGES
        Q.PUB_PZ_EDGES = saved[:-1] + (61.0,)
        try:
            with self.assertRaisesRegex(Q.Stop, "C-AX: axes"):
                Q.load_pub(real("PUB"))
        finally:
            Q.PUB_PZ_EDGES = saved

    def test_tiling_fails_off_edge(self):
        with self.assertRaisesRegex(Q.Stop, "bins cover"):
            Q.quadrant_bins({"pt": (0.0, 0.6), "pz": (1.5, 4.5)})

    def test_pins_include_rule_and_sig(self):
        self.assertIn("RULE", Q.PINS)
        self.assertIn("SIG", Q.PINS)

    def test_per_box_shares(self):
        dp = json.loads(real("DP").read_text())
        cr = json.loads(real("CR").read_text())
        h2 = json.loads(real("H2").read_text())
        r = Q.sixteen_side(dp, h2, cr)["quadrants"]
        self.assertEqual(sorted(r["QA"]["unreported_box_share"]), ["2", "6"])
        self.assertEqual(r["QC"]["unreported_box_share"], {})
        self.assertAlmostEqual(sum(r["QA"]["unreported_box_share"].values()), r["QA"]["unreported_share"], places=15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
