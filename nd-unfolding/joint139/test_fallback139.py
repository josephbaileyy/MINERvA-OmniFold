#!/usr/bin/env python3
"""Tests of fallback139.py and of the two later additions to ratios139.py, on made-up grids (no NERSC).

    python3 -B nd-unfolding/joint139/test_fallback139.py [-v]
"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fallback139 as B  # noqa: E402
import test_joint139 as J  # noqa: E402

R = J.R
WHERE = R.s5p_truths.fine_cell_of_fine_grid(J.EDGES, R.CEDGES)


class Fallback(J.Grids):
    """NuWro's grid gets one cell that must take one value (a hundredfold bin that is not resolved, more than the limit of 10), and one where no bin is
    resolved but the shared value is within the limits."""
    TAKES_ONE, NONE_RESOLVED = 3, 6

    def setUp(self):
        super().setUp()
        x = self.x[R.FULL["nuwro_cv"]].ravel()
        x[WHERE == self.TAKES_ONE] *= 100
        self.x[R.FULL["nuwro_cv"]] = x.reshape(J.SHAPE)
        self.write(R.FULL["nuwro_cv"], {"definitions": {"eavail": J.LABEL % "0.13957"}})
        p = self.grids / R.FULL["nuwro_cv"]
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        a["nevt_flat"] = np.where(WHERE == self.NONE_RESOLVED, 0.0, a["nevt_flat"])
        np.savez(p, **a)
        self.bind()
        for g in R.FULL:
            for k in B.KINDS:
                self.build(f"{k}-{g}")

    def go(self, out="f.json", cells=None):
        with contextlib.redirect_stdout(io.StringIO()) as text:
            rc = B.main(["--cells", str(cells or self.cells), "--grids", str(self.grids), "--ratios", str(self.out), "--out", str(self.d / out)])
        return rc, text.getvalue()

    def test_the_cells_are_named(self):
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        d = json.loads((self.d / "f.json").read_text())
        for g in R.FULL:
            for k in B.KINDS:
                v, r = d["files"][g][k], R.read_ratio(self.out / f"{k}-{g}-139.json")
                self.assertEqual(len(v["reverted"]), r["stats"]["coarse_cells_reverted_to_coarse"])
                rho = R.s5p_truths.load_fine_rho(r)
                one = [c for c in self.cell_doc["supported_cells"] if np.ptp(rho[WHERE == c]) == 0]
                self.assertEqual(sorted(v["reverted"] + v["one_value"]), one, (g, k))
                self.assertEqual(v["ratio_sha256"], J.sha(self.out / f"{k}-{g}-139.json"))
        n = d["files"]["nuwro_cv"]["F"]
        self.assertEqual((n["reverted"], n["one_value"]), ([self.TAKES_ONE], [self.NONE_RESOLVED]))
        self.assertEqual(d["files"]["genie_cv"]["F"]["reverted"], [])
        self.assertEqual(d["below_6"], [c for c in self.cell_doc["supported_cells"] if (c // 27) % 3 < 2])
        self.assertEqual(d["test_cells"], {g: 54 if g == "gibuu_cv" else 81 for g in R.FULL})
        self.assertIn("F-nuwro_cv: 1 reverted, 1 more with one value", text)
        self.assertEqual(self.go()[0], 3)                                       # no overwrite

    def test_a_count_that_differs_from_the_file_is_refused(self):
        p = self.out / "F-nuwro_cv-139.json"
        r = json.loads(p.read_text())
        r["stats"]["coarse_cells_reverted_to_coarse"] += 1
        p.write_text(json.dumps(r))
        rc, text = self.go()
        self.assertEqual((rc, "1 cells found, 2 in the file" in text, (self.d / "f.json").exists()), (3, True, False), text)

    def test_more_than_one_value_is_refused(self):
        real = R.s5p_truths.load_fine_rho

        def other(r):
            rho = real(r)
            rho[np.flatnonzero(WHERE == self.TAKES_ONE)[0]] *= 1.5
            return rho
        with mock.patch.object(R.s5p_truths, "load_fine_rho", other):
            rc, text = self.go()
        self.assertEqual((rc, "should have one value" in text), (3, True), text)

    def test_files_of_two_cell_lists_are_refused(self):
        other = self.d / "other.json"
        other.write_text(json.dumps(self.cell_doc | {"supported_cells": list(range(0, 240, 3))}))
        self.assertIn("not a hypothesis made with the cell list", self.go(cells=other)[1])
        for n in ("F-genie_cv-139.json", "rho-F-genie_cv-139.npz"):
            (self.out / n).unlink()
        R.build("F-genie_cv", self.grids, self.out, other)
        self.assertEqual(self.go()[0], 3)
        with self.assertRaises(R.Stop):
            R.one_list([self.out / "M2-genie_cv-139.json", self.out / "F-genie_cv-139.json"], self.cells)
        R.one_list([self.out / "M2-genie_cv-139.json"], self.cells)
        self.build("P1", False)
        self.assertRaises(R.Stop, R.one_list, [self.out / "P1-139.json"], self.cells)

    def test_a_swapped_file_is_refused(self):
        p = self.out / "F-genie_cv-139.json"
        p.write_bytes((self.out / "F-genie_mec-139.json").read_bytes())
        self.assertIn("is F-genie_mec", self.go()[1])


class NothingStays(J.Grids):
    def test_a_file_that_cannot_be_read_back_is_removed(self):
        with mock.patch.object(R, "read_ratio", side_effect=ValueError("no")):
            self.assertRaises(ValueError, self.build, "F-genie_cv")
            self.assertRaises(ValueError, self.build, "P1", False)
        self.assertEqual(list(self.out.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
