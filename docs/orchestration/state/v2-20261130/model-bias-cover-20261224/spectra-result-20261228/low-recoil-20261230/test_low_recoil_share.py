"""Tests on made-up numbers; no committed result is opened. usage: python3 -B test_low_recoil_share.py"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import low_recoil_share as L


def made_up():
    rng = np.random.default_rng(3)
    views = {}
    for name, n in (("P-Eav", 7), ("J-Eav-q3", 49)):
        a = rng.normal(size=(n, 2 * n))
        c = a @ a.T
        d = np.sqrt(np.diag(c))
        f = rng.uniform(1, 2, n)
        views[name] = {"cells": list(range(n)), "f_B": f.tolist(), "sigma": (0.05 * f).tolist(), "correlation": (c / np.outer(d, d)).tolist(), "prior_tune_v1": rng.uniform(1, 2, n).tolist()}
    truths = {}
    for t in L.NAMES:
        shares = {}
        for s in ("S1", "S3", "S4"):
            view, cells = L.CELLS[s]
            u, v = rng.uniform(.1, .2, 2)
            shares[s] = {"unfolded": u, "true": v, "shift_over_uncertainty": (u - v) / L.share(views[view], cells)[1]}
        truths[t] = {"shares": shares}
    return {"truths": truths}, {"views": views}


class Tests(unittest.TestCase):
    def test_uncertainty_against_random_draws(self):
        _, p = made_up()
        v = p["views"]["J-Eav-q3"]
        f, s = np.array(v["f_B"]), np.array(v["sigma"]) / 20
        x = np.random.default_rng(5).multivariate_normal(f, np.array(v["correlation"]) * np.outer(s, s), 200000)
        cells = list(L.CELLS["S3+S4"][1])
        self.assertAlmostEqual((x[:, cells].sum(1) / x.sum(1)).std() * 20 / L.share(v, cells)[1], 1, delta=.01)

    def test_region(self):
        want = {e * 7 + q for e in range(3) for q in (2, 3, 4)}
        self.assertEqual(set(L.CELLS["S3+S4"][1]), want)
        self.assertEqual(len(L.CELLS["S3+S4"][1]), 9)

    def test_sum_and_part_found(self):
        r, p = made_up()
        o = L.calculate(r, p)["S3+S4"]
        x, a = o["truths"]["gibuu_cv"], r["truths"]["gibuu_cv"]["shares"]
        u, t = a["S3"]["unfolded"] + a["S4"]["unfolded"], a["S3"]["true"] + a["S4"]["true"]
        self.assertAlmostEqual(x["shift"], (u - t) / o["sigma"], 12)
        self.assertAlmostEqual(x["found"], (u - o["prior"]) / (t - o["prior"]), 12)
        self.assertIsNone(o["truths"]["mnvtune_v1"]["found"])

    def test_stops(self):
        r, p = made_up()
        a = copy.deepcopy(r)
        a["truths"]["nuwro_cv"]["shares"]["S4"]["shift_over_uncertainty"] += 1e-4
        b = copy.deepcopy(r)
        del b["truths"]["nuwro_cv"]
        c = copy.deepcopy(p)
        for k in ("cells", "f_B", "sigma", "prior_tune_v1"):
            del c["views"]["J-Eav-q3"][k][17]
        c["views"]["J-Eav-q3"]["correlation"] = np.delete(np.delete(np.array(p["views"]["J-Eav-q3"]["correlation"]), 17, 0), 17, 1).tolist()
        for x, y, words in ((a, p, "is not the committed"), (b, p, "not the five truths")):
            with self.assertRaisesRegex(SystemExit, words):
                L.calculate(x, y)
        for name in ("S4", "S3+S4"):
            with self.assertRaisesRegex(SystemExit, "is missing"):
                L.share(c["views"]["J-Eav-q3"], L.CELLS[name][1])
        with self.assertRaises(SystemExit):
            L.calculate(r, c)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.json"
            f.write_text(json.dumps(r))
            with self.assertRaisesRegex(SystemExit, "STOP"):
                L.pinned(f, L.RESULT)


if __name__ == "__main__":
    unittest.main()
