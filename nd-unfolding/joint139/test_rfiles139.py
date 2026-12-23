#!/usr/bin/env python3
"""Tests of rfiles139.py on the made-up grids of test_joint139.OneValue (no NERSC).

    python3 -B nd-unfolding/joint139/test_rfiles139.py [-v]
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
import rfiles139 as B  # noqa: E402
import test_joint139 as J  # noqa: E402

R, T = J.R, J.R.s5p_truths


class Changed(J.OneValue):
    G = "nuwro_cv"

    def setUp(self):
        super().setUp()
        for g, rel in R.FULL.items():                                          # the other generators, like NuWro, have nothing where cell 12 has no events
            if g == self.G:
                continue
            for r in ([R.GIBUU_BEFORE, R.GIBUU] if g == "gibuu_cv" else [rel]):
                self.x[r].ravel()[self.outside] = 0
                self.write(r, {"pre_fix_product": {"sha256": J.sha(self.grids / R.GIBUU_BEFORE)}} if r == R.GIBUU else {"definitions": {"eavail": J.LABEL % "0.13957"}})
        self.bind()
        for k in B.KINDS:
            self.build(f"{k}-{self.G}")
        self.new = self.d / "new"
        self.new.mkdir()

    def make(self, G=None):
        return B.build(G or self.G, self.cells, self.grids, self.out, self.new)

    def lists(self, k):
        v = json.loads((self.out / f"{k}-{self.G}-139.json").read_text())["one_value_cells"]
        return set(v["set_back"]) | set(v["none_resolved"])

    def test_the_count(self):
        a = B.affected(self.G, self.out, self.cells)
        F, M2, M4 = map(self.lists, B.KINDS)
        self.assertEqual((F, M4), ({3, 6, 9, 15, 18}, {3, 6, 15}))
        self.assertEqual(a["one_value_cells"]["M4"]["set_back_one_bin"], [18])
        self.assertEqual((a["affected"], a["count"], a["tested_cells"], a["no_claim"]), (sorted(F | M2 | M4), len(F | M2 | M4), 81, False))
        self.assertEqual((a["fine_has_one_value"], a["fine_and_merged_by_2"]), (sorted(F), sorted(F & M2)))
        self.assertEqual(a["ratio_sha256"], {k: J.sha(self.out / f"{k}-{self.G}-139.json") for k in B.KINDS})

    def test_the_limit_is_one_fifth(self):
        real = R.read_ratio
        for n, over in ((16, False), (17, True)):                              # of 81
            with mock.patch.object(B.R, "read_ratio", lambda p: real(p) | {"one_value_cells": {"set_back": self.cell_doc["supported_cells"][:n], "none_resolved": [], "set_back_one_bin": []}}):
                a = B.affected(self.G, self.out, self.cells)
                self.assertEqual((a["count"], a["no_claim"]), (n, over))
                if over:
                    self.assertRaisesRegex(R.Stop, "more than one fifth", self.make)
        self.assertEqual(list(self.new.iterdir()), [])

    def listed(self, **by_kind):
        """The files as they are, but with these cells on the list ``set_back`` of each kind."""
        real = R.read_ratio
        return mock.patch.object(B.R, "read_ratio", lambda p: real(p) | {"one_value_cells": {"set_back": by_kind.get(Path(p).name.split("-")[0], []), "none_resolved": [], "set_back_one_bin": []}})

    def test_the_limit_counts_the_tested_cells(self):
        cells, rec = R.load_cells(self.cells)
        for n, over in ((16, False), (17, True)):                              # exactly one fifth of 80 cells is not above it
            with mock.patch.object(B.R, "load_cells", lambda p: (cells[:80], rec)), mock.patch.object(B.R, "one_list"), self.listed(F=cells[:n]):
                a = B.affected(self.G, self.out, self.cells)
            self.assertEqual((a["count"], a["tested_cells"], a["no_claim"]), (n, 80, over))
        for k in B.KINDS:
            self.build(f"{k}-gibuu_cv")
        own = B.tested("gibuu_cv", cells)
        self.assertEqual(len(own), 54)
        for n, over in ((10, False), (11, True)):                              # GiBUU's limit is a fifth of its own cells
            with self.listed(F=own[:n]):
                self.assertIs(B.affected("gibuu_cv", self.out, self.cells)["no_claim"], over)

    def test_a_cell_in_any_of_the_three_files_counts(self):
        cells = self.cell_doc["supported_cells"]
        for k in B.KINDS:
            with self.listed(**{k: cells[5:7]}):
                self.assertEqual(B.affected(self.G, self.out, self.cells)["affected"], cells[5:7], k)

    def test_other_files_are_refused(self):
        with mock.patch.object(B.R, "one_list", side_effect=R.Stop("another list")) as asked:
            self.assertRaises(R.Stop, B.affected, self.G, self.out, self.cells)
        asked.assert_called_once_with([self.out / f"F-{self.G}-139.json"], self.cells)
        p = self.out / f"M4-{self.G}-139.json"
        p.write_bytes((self.out / f"M2-{self.G}-139.json").read_bytes())
        self.assertRaisesRegex(R.Stop, f"is M2-{self.G}", B.affected, self.G, self.out, self.cells)

    def test_a_cell_set_back_with_one_bin_does_not_count(self):
        real = R.read_ratio
        with mock.patch.object(B.R, "read_ratio", lambda p: real(p) | {"one_value_cells": {"set_back": [], "none_resolved": [6], "set_back_one_bin": [18]}}):
            self.assertEqual(B.affected(self.G, self.out, self.cells)["affected"], [6])

    def test_only_tested_cells_count(self):
        for k in B.KINDS:
            self.build(f"{k}-gibuu_cv")
        real = R.read_ratio
        cells = self.cell_doc["supported_cells"]
        with mock.patch.object(B.R, "read_ratio", lambda p: real(p) | {"one_value_cells": {"set_back": [], "none_resolved": cells, "set_back_one_bin": []}}):
            a = B.affected("gibuu_cv", self.out, self.cells)
        self.assertEqual(a["affected"], [c for c in cells if (c // 27) % 3 < 2])
        self.assertEqual(a["tested_cells"], 54)

    def test_the_values(self):
        a = B.affected(self.G, self.out, self.cells)["affected"]
        inside = np.isin(self.where, a)
        vol = T.volumes(J.EDGES).ravel()
        N, D = self.x[R.FULL[self.G]].ravel() * vol, self.x[R.MNVTUNE].ravel() * vol
        for k, p in zip(B.KINDS, self.make()):
            old, new = T.load_fine_rho(R.read_ratio(self.out / f"{k}-{self.G}-139.json")), T.load_fine_rho(R.read_ratio(p, for_r=True))
            self.assertTrue(np.array_equal(old[~inside], new[~inside]))
            for c in a:
                i = self.where == c
                np.testing.assert_allclose(new[i], N[i].sum() / D[i].sum(), rtol=1e-12)
            self.assertFalse(np.array_equal(old, new))
            for c in self.cell_doc["supported_cells"]:                           # the generator's integral stays in every test cell
                i = self.where == c
                self.assertAlmostEqual((new * D)[i].sum() / N[i].sum(), 1, places=9)

    def test_only_a_fit_for_r_reads_them(self):
        p = self.make()[0]
        self.assertRaisesRegex(ValueError, "a changed file for r only", R.read_ratio, p)
        self.assertRaisesRegex(ValueError, "not a changed file", R.read_ratio, self.out / f"F-{self.G}-139.json", True)
        self.assertRaises(ValueError, R.one_list, [p], self.cells)

    def test_an_unaffected_generator_gets_no_file(self):
        for k in B.KINDS:
            self.build(f"{k}-genie_cv")
        real = R.read_ratio
        with mock.patch.object(B.R, "read_ratio", lambda p: real(p) | {"one_value_cells": {"set_back": [], "none_resolved": [], "set_back_one_bin": []}}):
            self.assertRaisesRegex(R.Stop, "no cell is affected", self.make, "genie_cv")

    def test_check_refuses_another_file(self):
        p, old, cells = self.make()[1], self.out / f"M2-{self.G}-139.json", B.affected(self.G, self.out, self.cells)["affected"]
        self.assertEqual(B.check(p, old, self.grids, cells), J.sha(p))
        self.assertRaisesRegex(R.Stop, "not made from", B.check, p, old, self.grids, cells[1:])
        self.assertRaisesRegex(R.Stop, "not made from", B.check, p, self.out / f"F-{self.G}-139.json", self.grids, cells)
        body = json.loads(p.read_text())
        for key, bad in (("from_sha256", "0" * 64), ("rule", {"name": "x"})):
            p.write_text(json.dumps(body | {R.FOR_R: body[R.FOR_R] | {key: bad}}))
            self.assertRaisesRegex(R.Stop, "not made from", B.check, p, old, self.grids, cells)
        rho = T.load_fine_rho(R.read_ratio(old))
        for where in (0, int(np.flatnonzero(self.where == cells[0])[0])):       # one number outside the affected cells, or inside one
            x = B.changed_array(f"M2-{self.G}", self.grids, rho, cells)
            x[where] *= 1 + 1e-12
            np.savez(self.new / "rho.npz", rho=x)
            p.write_text(json.dumps(body | {"rho_npz_def139": {"path": "rho.npz", "sha256": J.sha(self.new / "rho.npz")}}))
            self.assertRaisesRegex(R.Stop, "another value", B.check, p, old, self.grids, cells)

    def test_another_grid_is_refused(self):
        rel = R.FULL[self.G]
        good = (self.grids / rel).read_bytes()
        self.x[rel] = self.x[rel] * 1.0000001
        self.write(rel, {"definitions": {"eavail": J.LABEL % "0.13957"}})
        self.assertNotEqual((self.grids / rel).read_bytes(), good)
        self.assertRaisesRegex(R.Stop, "but order 3's receipt has", self.make)
        self.assertEqual(list(self.new.iterdir()), [])

    def test_nothing_stays_after_a_stop(self):
        real, n = B.check, []

        def third(*a):
            n.append(1)
            if len(n) == 3:
                raise R.Stop("x")
            return real(*a)
        with mock.patch.object(B, "check", third):
            self.assertRaises(R.Stop, self.make)
        self.assertEqual(list(self.new.iterdir()), [])
        with mock.patch.object(B, "changed_array", lambda name, grids, rho, cells: rho * (1 + 1e-8)):
            self.assertRaisesRegex(R.Stop, "misses the generator's integral", self.make)
        self.make()
        self.assertRaisesRegex(R.Stop, "already has files", self.make)
        self.assertEqual(len(list(self.new.iterdir())), 6)

    def test_the_commands(self):
        for g in R.FULL:
            for k in B.KINDS:
                if not (self.out / f"{k}-{g}-139.json").exists():
                    self.build(f"{k}-{g}")

        def go(*a):
            with contextlib.redirect_stdout(io.StringIO()) as t:
                rc = B.main([*a, "--cells", str(self.cells), "--ratios", str(self.out)])
            return rc, t.getvalue()
        rc, text = go("count")
        n = B.affected(self.G, self.out, self.cells)["count"]
        self.assertEqual((rc, len(text.splitlines())), (0, 4), text)
        self.assertIn(f"nuwro_cv: {n} of 81 cells affected (F 2 set back + 3 none resolved, 0 set back with one bin", text)
        rc, text = go("build", self.G, "--grids", str(self.grids), "--out-dir", str(self.new))
        self.assertEqual((rc, text.count("OK ")), (0, 3), text)
        self.assertEqual(go("build", self.G, "--grids", str(self.grids), "--out-dir", str(self.new))[0], 3)


for _n in [n for n in dir(J.OneValue) if n.startswith("test_")]:
    setattr(Changed, _n, None)


if __name__ == "__main__":
    unittest.main()
