#!/usr/bin/env python3
"""Tests of read_purity139.py: the cells' definition, a planted bias at each limit of the rules, and a changed or misfiled product."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_purity139 as rp  # noqa: E402
import project_cov_nd as pc  # noqa: E402

NAMES = [f"EW{i}" for i in range(42)]
AT = [NAMES.index(c) for c in rp.SIX]


def planted(low, spread, without):
    """Nine and four experiments: the six cells `low` percent low with this standard error, and `without` percent low without background."""
    z = np.arange(9) - 4.0
    r = {"bkg": np.zeros((9, 42)), "nobkg": np.zeros((4, 42))}
    r["bkg"][:, AT] = -low + (z / z.std(ddof=1) * spread * 3)[:, None]
    r["bkg"][:4] = r["bkg"][:4][::-1]
    r["nobkg"][:, AT] = -without
    return r


class Rules(unittest.TestCase):
    def test_three_standard_errors(self):
        self.assertTrue(rp.verdict(NAMES, planted(3.1, 1.0, 0))["six_low_by_more_than_3_se"])
        self.assertFalse(rp.verdict(NAMES, planted(2.9, 1.0, 0))["six_low_by_more_than_3_se"])
        self.assertFalse(rp.verdict(NAMES, planted(-9, 1.0, 0))["six_low_by_more_than_3_se"])

    def test_one_cell_of_the_six_decides(self):
        r = planted(4, 0.1, 0)
        r["bkg"][:, AT[3]] = np.linspace(-1, 1, 9)
        v = rp.verdict(NAMES, r)
        self.assertFalse(v["six_low_by_more_than_3_se"])
        self.assertEqual(v["cause"], "no statement about the cause")

    def test_the_cause(self):
        base = planted(4, 1e-6, 0)
        for share, text in ((0.09, "the background causes it"), (0.11, "the background causes most of it"), (0.51, "no statement about the cause")):
            r = {k: v.copy() for k, v in base.items()}
            r["nobkg"][:, AT] = -4 * share
            self.assertEqual(rp.verdict(NAMES, r)["cause"], text)
            r["nobkg"][:, AT] = 4 * share                                   # an excess of the same size counts the same
            self.assertEqual(rp.verdict(NAMES, r)["cause"], text)

    def test_the_four_are_compared_with_the_same_seeds(self):
        r = planted(4, 1e-6, 0.3)
        r["bkg"][4:, AT] = -5
        v = rp.verdict(NAMES, r)
        self.assertAlmostEqual(v["ratio_without_over_with"]["EW5"], 0.3 / 4, places=5)


class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contract = json.loads((rp.REPO / "docs/orchestration/state/s5c/contract.json").read_text())
        U, names = rp.s5c_coverage.reported_functionals(contract)
        cls.U = U[[names.index(n) for n in NAMES]]

    def test_a_cell_is_the_sum_over_the_other_three_variables(self):
        x = np.random.default_rng(1).random(65856)
        w = [np.diff(np.asarray(pc.AXIS_EDGES[a], float)) for a in ("pt", "pz", "eavail", "q3", "W")]
        plain = np.einsum("ijklm,i,j,l->km", x.reshape(14, 16, 7, 7, 6), w[0], w[1], w[3]).ravel()
        ratio = (self.U @ x) / plain                                        # a constant per cell drops out of a residual
        one = (self.U @ np.ones(65856)) / np.einsum("ijklm,i,j,l->km", np.ones((14, 16, 7, 7, 6)), w[0], w[1], w[3]).ravel()
        np.testing.assert_allclose(ratio, one, rtol=1e-12)

    def folder(self, change=None, meta=None):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, d)
        t, lines = np.random.default_rng(2).random(65856) + 1, []
        for kind, seeds in rp.SEEDS.items():
            (d / "out" / kind).mkdir(parents=True)
            for s in seeds:
                m = rp.META | {"pseudo_seed": s, "split_key": s, "no_background": kind == "nobkg"} | ((meta or {}) if (kind, s) == ("bkg", 73002) else {})
                p = d / "out" / kind / f"{kind}_s{s}.npz"
                np.savez(p, xsec_flat=t * (0.96 if kind == "bkg" else 1.0), xtrue_flat=t, meta=json.dumps(m))
                lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  out/{kind}/{p.name}")
        (d / "products.sha256").write_text("\n".join(lines) + "\n")
        if change:
            np.savez(d / change, xsec_flat=t, xtrue_flat=t, meta="{}")
        return d

    def test_a_planted_bias_comes_back(self):
        r = rp.residuals(self.folder(), self.U)
        np.testing.assert_allclose(r["bkg"], -4, atol=1e-9)
        np.testing.assert_allclose(r["nobkg"], 0, atol=1e-9)

    def test_a_changed_product_stops_it(self):
        with self.assertRaisesRegex(SystemExit, "another sha256"):
            rp.residuals(self.folder(change="out/bkg/bkg_s73005.npz"), self.U)

    def test_a_misfiled_fit_stops_it(self):
        for wrong in ({"no_background": True}, {"split_key": 0}, {"iters": 4}, {"input_npz_sha256": "0" * 64}):
            with self.assertRaisesRegex(SystemExit, next(iter(wrong))):
                rp.residuals(self.folder(meta=wrong), self.U)


if __name__ == "__main__":
    unittest.main()
