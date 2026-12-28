"""Tests of own_change.py on made-up results, plus the controls on the committed files. Prints no number per bin."""
import contextlib
import importlib.util
import io
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

SRC = Path(os.environ.get("OWN", Path(__file__).resolve().parents[1] / "own_change.py"))
spec = importlib.util.spec_from_file_location("own_change", SRC)
O = importlib.util.module_from_spec(spec)
spec.loader.exec_module(O)


def metric(empty=(5, 200)):
    s = np.full(224, 0.1)
    s[list(empty)] = 0
    return O.T.Metric(np.diag(s ** 2))


class Change(unittest.TestCase):
    def setUp(self):
        self.m, self.old, self.area = metric(), np.linspace(1, 2, 224), np.linspace(3, 1, 224)

    def go(self, **cells):
        new = self.old.copy()
        for k, v in cells.items():
            new[int(k[1:])] += v
        return O.change(self.old, new, self.m, self.area)

    def test_each_number(self):
        r = self.go(c0=0.04, c33=-0.049, c100=0.02)
        old, k = self.old, self.m.cells
        self.assertEqual(r["reading"], "SMALL")
        self.assertEqual((r["largest"]["cell"], r["largest_in_published_uncertainties"]["cell"]), ([2, 1], [2, 1]))
        self.assertAlmostEqual(r["largest"]["change"], -0.049 / old[33], places=12)
        self.assertAlmostEqual(r["largest_in_published_uncertainties"]["value"], -0.49, places=12)
        self.assertAlmostEqual(r["total"], (0.04 * self.area[0] - 0.049 * self.area[33] + 0.02 * self.area[100]) / (self.area * old)[k].sum(), places=12)
        self.assertEqual(r["cells_above"], {"0.01": 3, "0.02": 2, "0.05": 0})
        self.assertAlmostEqual(r["chi2_of_the_change_per_cell"], (0.4 ** 2 + 0.49 ** 2 + 0.2 ** 2) / 222, places=12)
        col = k[k % 16 == 1]
        self.assertAlmostEqual(r["columns"]["1"], -0.049 * self.area[33] / (self.area * old)[col].sum(), places=12)
        self.assertEqual((len(r["cells"]), len(r["columns"]), r["median_size"]), (222, 16, 0.0))
        np.testing.assert_allclose(r["cells"]["2,1"], [-0.049 / old[33], -0.49], rtol=1e-9)

    def test_the_largest_in_uncertainties_is_another_cell(self):
        r = self.go(c0=0.03, c223=0.04)
        self.assertEqual((r["largest"]["cell"], r["largest_in_published_uncertainties"]["cell"]), ([0, 0], [13, 15]))

    def test_the_median_is_of_sizes(self):
        new = self.old * (1 + 0.01 * np.where(np.arange(224) % 2, 1, -1))
        self.assertAlmostEqual(O.change(self.old, new, self.m, self.area)["median_size"], 0.01, places=12)

    def test_the_readings(self):
        r = self.go(c7=-0.051)
        self.assertEqual((r["reading"], r["cells_above_half_uncertainty"], r["cells_above_one_uncertainty"]), ("MATTERS", 1, 0))
        self.assertEqual(self.go(c7=0.101)["cells_above_one_uncertainty"], 1)
        for f, want in ((0.989, "MATTERS"), (0.991, "SMALL"), (1.011, "MATTERS")):
            with self.subTest(f):
                self.assertEqual(O.change(self.old, self.old * f, metric(()) if f != 1 else None, self.area)["reading"], want)

    def test_cells_that_are_not_reported_dont_count(self):
        r = self.go(c5=1.0, c200=1.0)
        self.assertEqual((r["total"], r["largest"]["change"], r["reading"]), (0.0, 0.0, "SMALL"))
        self.assertNotIn("0,5", r["cells"])
        self.old[5] = 0
        self.go()
        self.old[6] = 0
        with self.assertRaisesRegex(SystemExit, "is empty"):
            self.go()


class Real(unittest.TestCase):
    """The committed files. Nothing per bin is printed or compared here."""

    @classmethod
    def setUpClass(cls):
        cls.data = O.load()

    def go(self, *argv):
        with mock.patch.object(O, "load", lambda: self.data), contextlib.redirect_stdout(io.StringIO()) as said:
            rc = O.main(argv)
        return rc, json.loads(said.getvalue())

    def test_the_controls_pass(self):
        rc, out = self.go("--controls")
        self.assertEqual((rc, sorted(out), len(out["controls"])), (0, ["controls", "schema"], 6))
        self.assertTrue(all(c["pass"] for c in out["controls"].values()))

    def test_the_pairs(self):
        self.assertEqual(O.PAIRS, {"separate 2D unfolding, R": ("er_off", "er_R"), "binned IBU, R": ("ibu_off", "ibu_R"), "binned IBU, R and N": ("ibu_off", "ibu_RN")})
        rc, out = self.go()
        self.assertEqual((rc, sorted(out["changes"]), {len(c["cells"]) for c in out["changes"].values()}), (0, sorted(O.PAIRS), {205}))

    def test_a_swapped_result_stops_everything(self):
        x, *rest = self.data
        for a, b in (("er_off", "er_R"), ("ibu_R", "ibu_RN"), ("ibu_off", "ibu_R")):
            with self.subTest(a), mock.patch.object(self.__class__, "data", (x | {a: x[b], b: x[a]}, *rest)):
                rc, out = self.go()
                self.assertEqual((rc, "changes" in out, out["controls"][a]["pass"], out["controls"][b]["pass"]), (8, False, False, False))

    def test_each_control_needs_both_numbers(self):
        for i in (0, 1):
            k = list(O.KNOWN["er_R"])
            k[i] *= 1 + 1e-8
            with self.subTest(i), mock.patch.dict(O.KNOWN, {"er_R": tuple(k)}):
                self.assertEqual(self.go()[0], 8)


if __name__ == "__main__":
    unittest.main()
