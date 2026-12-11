#!/usr/bin/env python3
"""Tests for the post-v2 readout DRAFT skeleton, on synthetic fixtures only (no real-data run in the draft)."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import post_v2_readout as pv  # noqa: E402

sa, s1, cr = pv.sa, pv.s1, pv.cr
RNG = np.random.default_rng(20261211)


def fine_edges():
    return [s1.FINE[a] for a in s1.AXES]


class ClassVerdictGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.rows = []
        for name in ("universes", "central"):
            cc = f"C-COMPLETE PASS: {name} 3/3 verified, 0 missing, 0 failed"
            cu = f"C-UNION (b) PASS: {name} 3/3 re-derived from rows, max_rel 0.0"
            for kind, line in (("cc", cc), ("cu", cu)):
                (self.root / f"{name}-{kind}.txt").write_text(f"verdict record\n  {line}\nend\n")
            self.rows.append({"class": name,
                              "c_complete_file": f"{name}-cc.txt", "c_complete_line": cc,
                              "c_complete_sha256": self.sha(f"{name}-cc.txt"),
                              "c_union_file": f"{name}-cu.txt", "c_union_line": cu,
                              "c_union_sha256": self.sha(f"{name}-cu.txt")})

    def tearDown(self):
        self.tmp.cleanup()

    def sha(self, rel):
        return hashlib.sha256((self.root / rel).read_bytes()).hexdigest()

    def table(self, rows=None):
        return {"schema": "post-v2-class-verdicts/1", "classes": self.rows if rows is None else rows}

    def test_good_table_and_required_classes(self):
        v = pv.load_verdicts(self.root, self.table())
        pv.require_classes(v, ("universes", "central"))

    def test_a_class_without_a_verdict_is_refused_by_name(self):
        v = pv.load_verdicts(self.root, self.table())
        with self.assertRaisesRegex(pv.Refused, "no class verdict for: stat set A, seeds"):
            pv.require_classes(v, ("universes", "stat set A", "seeds"))

    def test_the_band_needs_every_one_of_its_classes(self):
        v = pv.load_verdicts(self.root, self.table())
        with self.assertRaises(pv.Refused) as cm:
            pv.require_classes(v, pv.BAND_CLASSES)
        for c in ("stat set A", "seeds", "laterals", "C_resp", "run periods", "model spread"):
            self.assertIn(c, str(cm.exception))
        self.assertNotIn("universes", str(cm.exception))

    def test_bad_rows_are_refused(self):
        cases = {
            "sha": lambda r: r.update(c_complete_sha256="0" * 64),
            "union sha": lambda r: r.update(c_union_sha256="0" * 64),
            "line not in file": lambda r: r.update(c_complete_line="C-COMPLETE PASS: universes 9/9 verified"),
            "a FAIL": lambda r: r.update(c_complete_line="C-COMPLETE FAIL: universes 2/3 verified"),
            "another class's line": lambda r: r.update(c_complete_line=self.rows[1]["c_complete_line"]),
            "C-UNION fail": lambda r: r.update(c_union_line="C-UNION (b) FAIL: universes"),
            "missing field": lambda r: r.pop("c_union_file"),
        }
        for name, edit in cases.items():
            rows = [dict(r) for r in self.rows]
            edit(rows[0])
            with self.subTest(name=name), self.assertRaises(pv.Refused):
                pv.load_verdicts(self.root, self.table(rows))

    def test_duplicate_row_and_symlink_are_refused(self):
        with self.assertRaises(pv.Refused):
            pv.load_verdicts(self.root, self.table(self.rows + [dict(self.rows[0])]))
        (self.root / "link.txt").symlink_to(self.root / "universes-cc.txt")
        rows = [dict(self.rows[0], c_complete_file="link.txt"), self.rows[1]]
        with self.assertRaisesRegex(pv.Refused, "not a regular file"):
            pv.load_verdicts(self.root, self.table(rows))


class Projection(unittest.TestCase):
    def test_fine_grid_equals_the_coarse_map_sum(self):
        x = RNG.random(int(np.prod(s1.fine_shape())))
        cmap, n = s1.coarse_map({a: ([s1.FINE[a][0], s1.FINE[a][-1]] if a != "eavail" else s1.FINE[a])
                                 for a in s1.AXES})
        ref = s1.cell_xsec(x, cmap, n, s1.fine_volume())
        np.testing.assert_allclose(pv.eavail_integrals(x, fine_edges()), ref, rtol=1e-12, atol=0)

    def test_a_split_grid_gives_the_same_integrals(self):
        # the union grid splits pT cells into slivers; the same density on the split grid integrates the same
        x = RNG.random(int(np.prod(s1.fine_shape()))).reshape(s1.fine_shape())
        pt = np.asarray(s1.FINE["pt"])
        pt2 = np.sort(np.concatenate([pt, 0.5 * (pt[:-1] + pt[1:])]))
        x2 = np.repeat(x, 2, axis=0)
        e2 = fine_edges()
        e2[0] = pt2
        np.testing.assert_allclose(pv.eavail_integrals(x2.ravel(), e2), pv.eavail_integrals(x.ravel(), fine_edges()),
                                   rtol=1e-12, atol=0)

    def test_wrong_eavail_edges_shape_or_nan_are_refused(self):
        x = np.ones(int(np.prod(s1.fine_shape())))
        e = fine_edges()
        e[2] = [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 50.0]
        for name, args in (("edges", (x, e)), ("shape", (x[:-1], fine_edges())),
                           ("nan", (np.where(np.arange(x.size) == 7, np.nan, x), fine_edges()))):
            with self.subTest(name=name), self.assertRaises(pv.Refused):
                pv.eavail_integrals(*args)

    def test_density_is_per_gev(self):
        np.testing.assert_allclose(pv.eavail_density(np.diff(pv.EAVAIL_EDGES)), np.ones(7))


class Blocks(unittest.TestCase):
    def test_called_blocks_are_the_cited_functions(self):
        X = RNG.random((9, 7))
        w = RNG.random(9)
        np.testing.assert_array_equal(pv.band_block(X, w), sa.mat_cov(X, w))
        np.testing.assert_array_equal(pv.seed_block(X[:5]), sa.seed_block(X[:5]))
        np.testing.assert_array_equal(pv.stat_block(X), np.cov(X, rowvar=False, ddof=1))
        f = RNG.random(7) + 1
        np.testing.assert_array_equal(pv.norm_block(f), np.outer(0.014 * f, 0.014 * f))
        Cm = np.cov(X, rowvar=False)
        np.testing.assert_array_equal(pv.model_abs(f, Cm), sa.model_abs(f, Cm))

    def test_lateral_and_cresp_are_half_span_outer_products(self):
        lo, hi = RNG.random(7), RNG.random(7)
        d = (hi - lo) / 2
        np.testing.assert_allclose(pv.lateral_block(lo, hi), np.outer(d, d), rtol=1e-12, atol=1e-15)
        ends = {s: (RNG.random(7), RNG.random(7)) for s in cr.PRIMARY}
        want = sum(np.outer((h - l) / 2, (h - l) / 2) for l, h in ends.values())
        np.testing.assert_allclose(pv.cresp_block(ends), want, rtol=1e-12, atol=1e-15)
        with self.assertRaises(pv.Refused):
            pv.cresp_block({s: ends[s] for s in cr.PRIMARY[:3]})

    def test_cpl_block_properties(self):
        e = {"PA": 0.533, "PB": 0.295, "PC": 0.172}
        x = {P: RNG.random(7) + 1 for P in pv.PERIODS}
        T = {P: RNG.random(7) + 1 for P in pv.PERIODS}
        C = pv.cpl_block(x, T, e)
        self.assertTrue(np.allclose(C, C.T) and np.all(np.linalg.eigvalsh(C) > -1e-15))
        # a common factor on every period's unfold leaves the block unchanged (5B's own test of the same lines)
        np.testing.assert_allclose(pv.cpl_block({P: 3.0 * v for P, v in x.items()}, T, e), C, rtol=1e-12, atol=1e-18)
        # consistent periods (x_P proportional to T_P with one factor) give no block
        np.testing.assert_allclose(pv.cpl_block({P: 2.0 * T[P] for P in pv.PERIODS}, T, e), 0.0, atol=1e-15)
        with self.assertRaises(pv.Refused):
            pv.cpl_block(x, T, {"PA": 0.5, "PB": 0.3, "PC": 0.3})

    def test_cmodel_is_the_sum_of_outer_products(self):
        X0 = RNG.random(7) + 1
        X = {k: X0 * (1 + 0.1 * RNG.standard_normal(7)) for k in ("genie_mec", "nuwro", "gibuu")}
        S = np.array([X[k] / X0 - 1 for k in X])
        np.testing.assert_allclose(pv.cmodel_fractional(X, X0), S.T @ S, rtol=1e-12, atol=1e-18)

    def test_reported_is_the_d3a_sum_and_refuses_other_modes(self):
        blocks = {k: (i + 1) * np.eye(7) for i, k in enumerate(("C_e", "C_model_abs", "C_resp", "C_PL5D_abs"))}
        np.testing.assert_array_equal(pv.reported(blocks, "omit"), 10 * np.eye(7))
        for mode in (None, "scale_max_phi", "L7"):
            with self.subTest(mode=mode), self.assertRaisesRegex(pv.Refused, "D3"):
                pv.reported(blocks, mode)
        with self.assertRaises(pv.Refused):
            pv.reported({"C_e": np.eye(7)}, "omit")


class FigureAndPeriods(unittest.TestCase):
    def test_band_spec_has_the_label_and_no_chi2(self):
        f = RNG.random(7) + 1
        spec = pv.band_spec(f, np.diag(f * 0.01), RNG.random(7))
        self.assertEqual(spec["band"]["label"], "five-observable result, projected")
        self.assertEqual(spec["band"]["colour"], "grey")
        self.assertIsNone(spec["red_points"]["errors"])
        self.assertTrue(any("understates the uncertainty" in r for r in spec["caption_requirements"]))
        flat = json.dumps(spec).lower()
        for word in ("chi2", "chi^2", "p_value", "signific", "sigma_"):
            self.assertNotIn(word, flat)

    def test_band_spec_refuses_bad_inputs(self):
        f = np.ones(7)
        for C in (np.ones((6, 6)), np.diag(-np.ones(7)), np.triu(np.ones((7, 7)))):
            with self.subTest(C=C.shape), self.assertRaises(pv.Refused):
                pv.band_spec(f, C, f)

    def test_period_residuals_need_every_group_and_generator(self):
        cells = {X: RNG.random(16) + 1 for X in pv.GROUPS}
        full = {g: {X: RNG.random(16) + 1 for X in pv.GROUPS} for g in ("genie_cv", "genie_mec", "mnvtune_v1")}
        out = pv.period_residuals(cells, full)
        np.testing.assert_allclose(out["genie_cv"]["PB"], (full["genie_cv"]["PB"] - cells["PB"]) / cells["PB"])
        with self.assertRaisesRegex(pv.Refused, "any generator"):
            pv.period_residuals(cells, {})
        only_all = {g: {"ALL": v["ALL"]} for g, v in full.items()}
        with self.assertRaisesRegex(pv.Refused, "genie_cv:PA, genie_cv:PB, genie_cv:PC"):
            pv.period_residuals(cells, only_all)

    def test_main_refuses_with_nothing_on_stdout(self):
        p = subprocess.run([sys.executable, str(HERE / "post_v2_readout.py")], capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, "")
        self.assertIn("DRAFT", p.stderr)


if __name__ == "__main__":
    unittest.main()
