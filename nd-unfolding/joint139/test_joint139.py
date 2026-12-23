#!/usr/bin/env python3
"""Tests of ratios139.py and cells139.py on made-up grids and events (no NERSC, no real event file).

    python3 -B nd-unfolding/joint139/test_joint139.py [-v]
"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cells139 as C  # noqa: E402
import ratios139 as R  # noqa: E402

LABEL = "CVUniverse::GetEAvailableTrue: gamma +E, pi+- +E-%s, pi0 +E, p +E-0.93827 GeV"


def grid_edges():
    """14 x 16 x 7 x 7 x 6 bins that contain every coarse edge."""
    out = []
    for a, n in zip(R.AXES, (14, 16, 7, 7, 6)):
        e = list(map(float, R.s5p_stage1_inspect.J_EDGES[a]))
        while len(e) < n + 1:                                       # split the widest bin (the last one stays as it is)
            k = int(np.argmax(np.diff(e[:-1])))
            e.insert(k + 1, (e[k] + e[k + 1]) / 2)
        out.append(np.array(e))
    return out


EDGES = grid_edges()
SHAPE = tuple(len(e) - 1 for e in EDGES)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Grids(unittest.TestCase):
    """Six made-up grids and a receipt that names them."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        self.grids, self.out = self.d / "grids", self.d / "out"
        self.out.mkdir()
        rng = np.random.default_rng(3)
        self.x = {}
        for rel in (R.MNVTUNE, *(R.FULL[g] for g in ("genie_cv", "genie_mec", "nuwro_cv")), R.GIBUU_BEFORE):
            self.x[rel] = rng.uniform(0.5, 2.0, SHAPE)
            meta = {"schema": "s5p-mc-truth-pred/1", "npz_sha256": R.EVENTS_SHA} if rel == R.MNVTUNE else {"definitions": {"eavail": LABEL % "0.13957"}}
            self.write(rel, meta)
        self.x[R.GIBUU] = self.x[R.GIBUU_BEFORE] * 1.1
        self.write(R.GIBUU, {"pre_fix_product": {"sha256": sha(self.grids / R.GIBUU_BEFORE)}})
        self.receipt = self.d / "receipt.json"
        self.bind()
        self.cells = self.d / "cells.json"
        self.cell_doc = {"schema": R.CELLS_SCHEMA, "eavail_definition": R.MASS, "events_sha256": R.EVENTS_SHA, "control_135": "PASS",
                         "edges": R.s5p_stage1_inspect.J_EDGES, "supported_cells": list(range(0, 243, 3))}
        self.cells.write_text(json.dumps(self.cell_doc))

    def write(self, rel, meta, edges=EDGES):
        p = self.grids / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(p, xsec_flat=self.x[rel].ravel(), sumw2_flat=self.x[rel].ravel() * 1e-4, nevt_flat=np.full(self.x[rel].size, 1000.0),
                 meta_json=np.asarray(json.dumps(meta)), **{f"edges_{a}": e for a, e in zip(R.AXES, edges)})

    def bind(self):
        """Point the program at a receipt that names the grids as they are now."""
        rows = [{"path": f"/x/{p.parent.name}/{p.name}", "sha256": sha(p)} for p in sorted(self.grids.glob("*/*.npz"))]
        self.receipt.write_text(json.dumps({"products": rows}))
        for k, v in (("RECEIPT", self.receipt), ("RECEIPT_SHA", sha(self.receipt)), ("REPO", self.d)):
            p = mock.patch.object(R, k, v)
            p.start()
            self.addCleanup(p.stop)

    def build(self, name, cells=True):
        return R.build(name, self.grids, self.out, self.cells if cells else None)

    def refused(self, name, text, cells=True):
        with self.assertRaisesRegex(R.Stop, text):
            self.build(name, cells)
        self.assertEqual(list(self.out.iterdir()), [], "a refused build must leave nothing")


class Build(Grids):
    def test_the_table_has_the_sixteen_files(self):
        self.assertEqual(len(R.FILES), 16)
        self.assertEqual([n for n, row in R.FILES.items() if row[3] == 4], ["M4-genie_cv", "M4-genie_mec", "M4-nuwro_cv", "M4-gibuu_cv"])

    def test_every_file_builds_and_reads_back(self):
        for name, (kind, num, den, merge) in R.FILES.items():
            with self.subTest(name):
                hyp = kind in ("coarse", "fine")
                got = R.read_ratio(self.build(name, hyp))
                self.assertEqual(got["schema"].split("/")[1], "1")
                self.assertEqual((got["numerator"]["sha256"], got["denominator"]["sha256"]), (sha(self.grids / num), sha(self.grids / den)))
                if hyp:
                    self.assertLessEqual(got["test_cell_integral_error_max"], 1e-9)
                if merge:
                    self.assertEqual(R.s5p_truths.load_fine_rho(got).size, int(np.prod(SHAPE)))

    def test_the_values_are_those_of_the_unchanged_programs(self):
        got = R.read_ratio(self.build("P1", False))
        with contextlib.redirect_stdout(io.StringIO()):
            R.s5p_alt_ratios.main(["--kind", "pt_pz_eavail", "--numerator", str(self.grids / R.FULL["nuwro_cv"]), "--denominator",
                                   str(self.grids / R.FULL["genie_cv"]), "--label", "x", "--out", str(self.d / "old.json")])
        self.assertEqual(got["shape_ratio"], json.loads((self.d / "old.json").read_text())["shape_ratio"])

    def test_a_135_label_is_refused(self):
        for label in (LABEL % "0.135", LABEL % "0.139", LABEL % "0.13957" + " pi+- +E-0.135", "no mass here"):
            self.write(R.FULL["nuwro_cv"], {"definitions": {"eavail": label}})
            self.bind()
            self.refused("P1", "label names pion masses", False)
            self.refused("F-nuwro_cv", "label names pion masses")

    def test_a_denominator_is_checked_too(self):
        self.write(R.FULL["genie_cv"], {"definitions": {"eavail": LABEL % "0.135"}})
        self.bind()
        self.refused("P3", "label names pion masses", False)

    def test_a_grid_without_a_label_is_refused(self):
        self.write(R.FULL["genie_mec"], {})
        self.bind()
        self.refused("P3", "no E_avail label", False)

    def test_mnvtune_must_come_from_the_139_event_file(self):
        for meta in ({"schema": "s5p-mc-truth-pred/1", "npz_sha256": "0" * 64}, {"npz_sha256": R.EVENTS_SHA}):
            self.write(R.MNVTUNE, meta)
            self.bind()
            self.refused("J-mnvtune_v1", "not from the 139.57 event file")

    def test_gibuu_must_name_a_labelled_grid(self):
        self.write(R.GIBUU, {"pre_fix_product": {"sha256": "0" * 64}})
        self.bind()
        self.refused("F-gibuu_cv", "does not name")
        self.write(R.GIBUU_BEFORE, {"definitions": {"eavail": LABEL % "0.135"}})
        self.write(R.GIBUU, {"pre_fix_product": {"sha256": sha(self.grids / R.GIBUU_BEFORE)}})
        self.bind()
        self.refused("F-gibuu_cv", "label names pion masses")

    def test_a_grid_the_receipt_does_not_name_is_refused(self):
        self.x[R.FULL["nuwro_cv"]] = self.x[R.FULL["nuwro_cv"]] * 1.01
        self.write(R.FULL["nuwro_cv"], {"definitions": {"eavail": LABEL % "0.13957"}})
        self.refused("P1", "order 3's receipt has", False)

    def test_two_swapped_grids_are_refused(self):
        a, b = (self.grids / R.FULL[g] for g in ("nuwro_cv", "genie_mec"))
        x, y = a.read_bytes(), b.read_bytes()
        a.write_bytes(y)
        b.write_bytes(x)
        self.refused("P1", "order 3's receipt has", False)

    def test_another_receipt_is_refused(self):
        self.receipt.write_text(self.receipt.read_text() + " ")
        self.refused("P1", "not order 3's receipt", False)

    def test_a_grid_changed_after_its_check_is_refused(self):
        real = R.s5p_alt_ratios.main

        def swap(args):
            self.x[R.FULL["nuwro_cv"]] = self.x[R.FULL["nuwro_cv"]] * 2
            self.write(R.FULL["nuwro_cv"], {})
            return real(args)
        with mock.patch.object(R.s5p_alt_ratios, "main", swap):
            self.refused("P1", "changed between", False)

    def test_a_lost_integral_is_refused(self):
        real = R.s5p_truths.load_fine_rho
        with mock.patch.object(R.s5p_truths, "load_fine_rho", lambda r: real(r) * (1 + 1e-8)):
            self.refused("F-genie_cv", "misses the generator's integral")

    def test_the_cell_list_must_be_the_139_one(self):
        for key, bad in (("eavail_definition", {"name": "135", "mass_pi_pm_gev": 0.135}), ("events_sha256", "0" * 64), ("schema", "x/1"), ("control_135", "FAIL"),
                         ("supported_cells", [3, 1]), ("supported_cells", [1, 243]), ("supported_cells", []), ("edges", {})):
            self.cells.write_text(json.dumps(self.cell_doc | {key: bad}))
            self.refused("J-mnvtune_v1", "cell")

    def test_cells_are_required_or_refused(self):
        self.refused("F-genie_cv", "needs --cells", False)
        self.refused("P1", "takes no --cells")
        self.refused("P4", "not one of the 16")

    def test_no_overwrite(self):
        self.build("P1", False)
        with self.assertRaisesRegex(R.Stop, "refusing to overwrite"):
            self.build("P1", False)


    def test_nothing_stays_if_a_file_cannot_be_read_back(self):
        with mock.patch.object(R, "read_ratio", side_effect=ValueError("no")):
            self.assertRaises(ValueError, self.build, "F-genie_cv")
            self.assertRaises(ValueError, self.build, "P1", False)
        self.assertEqual(list(self.out.iterdir()), [])


class OneValue(Grids):
    """Amendment 2, part 1, on NuWro's grid. Cell 3: every ratio is about 100, over the limit of 10, so the cell is set back. Cell 6: too few events in any
    bin of any grid. Cell 9: five events in each fine bin, too few only until bins are merged. Cell 12: both have cross section in one merged-by-4 bin only.
    Cell 18: MnvTune has it in one merged-by-4 bin only, NuWro in the whole cell.
    Cell 15: like cell 9, but one merged-by-4 bin has a ratio of about 30: only the two merged files set the cell back. In cell 6 one bin is empty."""
    NAMES = ("F-nuwro_cv", "M2-nuwro_cv", "M4-nuwro_cv")

    def setUp(self):
        super().setUp()
        where = self.where = R.s5p_truths.fine_cell_of_fine_grid(EDGES, R.CEDGES)
        num, den = R.FULL["nuwro_cv"], R.MNVTUNE
        merged = self.merged = R.s5p_truths.fine_cell_of_fine_grid(EDGES, R.s5p_truths.merged_edges(EDGES, R.CEDGES, 4))
        inside = np.flatnonzero(where == 12)
        first = inside[merged[inside] == merged[inside[0]]]
        self.assertTrue(1 < len(first) < len(inside))                          # one merged bin of several fine ones, and the cell has more
        self.outside = np.setdiff1d(inside, first)
        cell = np.flatnonzero(where == 18)
        only_nuwro = cell[merged[cell] != merged[cell[0]]]
        self.assertTrue(0 < len(only_nuwro) < len(cell) - 1)
        empty = np.r_[self.outside, np.flatnonzero(where == 6)[0]]
        parts = [np.flatnonzero((where == 15) & (merged == m)) for m in np.unique(merged[where == 15])]
        size = R.s5p_truths.volumes(EDGES).ravel() * self.x[den].ravel()
        high = min(parts, key=lambda i: size[i].sum())
        n = {rel: np.full(where.size, 1000.0) for rel in (num, den)}
        for rel in (num, den):
            x = self.x[rel].ravel()
            x[empty] = 0
            n[rel][empty] = 0
            if rel == den:
                x[only_nuwro] = 0
                n[rel][only_nuwro] = 0
            if rel == num:
                x[where == 3] *= 100
                x[high] *= 30
                n[rel][where == 6], n[rel][(where == 9) | (where == 15)] = 0, 5
            self.x[rel] = x.reshape(SHAPE)
            self.write(rel, {"schema": "s5p-mc-truth-pred/1", "npz_sha256": R.EVENTS_SHA} if rel == den else {"definitions": {"eavail": LABEL % "0.13957"}})
            with np.load(self.grids / rel) as z:
                a = {k: z[k] for k in z.files} | {"nevt_flat": n[rel]}
            np.savez(self.grids / rel, **a)
        self.bind()

    def test_the_cells_are_sorted_by_the_way_it_happened(self):
        got = {name: json.loads(self.build(name).read_text())["one_value_cells"] for name in self.NAMES}
        self.assertEqual(got["F-nuwro_cv"], {"set_back": [3, 18], "none_resolved": [6, 9, 15], "set_back_one_bin": []})
        self.assertEqual(got["M4-nuwro_cv"], {"set_back": [3, 15], "none_resolved": [6], "set_back_one_bin": [18]})
        self.assertTrue({3, 15} <= set(got["M2-nuwro_cv"]["set_back"]) and 6 in got["M2-nuwro_cv"]["none_resolved"])
        rho = R.s5p_truths.load_fine_rho(R.read_ratio(self.out / "M4-nuwro_cv-139.json"))
        cell = np.setdiff1d(np.flatnonzero(self.where == 12), self.outside)
        self.assertEqual(np.ptp(rho[cell]), 0)                                  # one value, but this grid has one bin there: not such a cell
        for c in np.setdiff1d(self.cell_doc["supported_cells"], [3, 6, 12, 15, 18]):  # everywhere else: several values, or only one bin of the grid in the cell
            self.assertEqual(np.ptp(rho[self.where == c]) == 0, len(set(self.merged[self.where == c])) == 1, c)

    def test_only_test_cells_are_listed(self):
        self.cells.write_text(json.dumps(self.cell_doc | {"supported_cells": [0, 9, 12]}))
        self.assertEqual(json.loads(self.build("F-nuwro_cv").read_text())["one_value_cells"], {"set_back": [], "none_resolved": [9], "set_back_one_bin": []})

    def test_another_number_than_s5p_truths_counted_is_refused(self):
        real = R.s5p_truths.main

        def other(args):
            rc = real(args)
            p = Path(args[args.index("--out") + 1])
            r = json.loads(p.read_text())
            r["stats"]["coarse_cells_reverted_to_coarse"] += 1
            p.write_text(json.dumps(r))
            return rc
        with mock.patch.object(R.s5p_truths, "main", other):
            self.refused("F-nuwro_cv", r"2 \+ 0 cells were set back .* but s5p_truths counted 3")
            self.refused("M4-nuwro_cv", r"2 \+ 1 cells were set back .* but s5p_truths counted 4")

    def test_a_single_value_without_a_reason_is_refused(self):
        rho = np.ones(self.where.size)
        with self.assertRaisesRegex(R.Stop, "neither way"):
            R.one_value_cells("F-nuwro_cv", self.grids / R.FULL["nuwro_cv"], self.grids / R.MNVTUNE, rho, [0], 0)

    def test_a_file_without_its_list_is_refused(self):
        p = self.build("F-nuwro_cv")
        r = json.loads(p.read_text())
        good = r["one_value_cells"]
        for bad in (None, {}, {"set_back": [3, 18]}, {"set_back": [3, 18], "none_resolved": [6, 9, 15]}, good | {"set_back": [3]}, good | {"set_back_one_bin": [12]}):
            p.write_text(json.dumps(r | {"one_value_cells": bad}))
            self.assertRaisesRegex(ValueError, "no lists of the cells", R.read_ratio, p)
        p.write_text(json.dumps(r))
        R.read_ratio(p)


class NothingLeft(Grids):
    """Amendment 2, clarification 2. In cell 36, one of the real ones, a third of the merged-by-4 bins has too few generator events, and the generator has no cross section there, so nothing is left for them."""
    CELL = 36

    def setUp(self):
        super().setUp()
        where = R.s5p_truths.fine_cell_of_fine_grid(EDGES, R.CEDGES)
        merged = R.s5p_truths.fine_cell_of_fine_grid(EDGES, R.s5p_truths.merged_edges(EDGES, R.CEDGES, 4))
        self.here = where == self.CELL
        ids = np.unique(merged[self.here])
        self.assertGreater(len(ids), 3)
        self.few = self.here & np.isin(merged, ids[::3])
        self.vol = R.s5p_truths.volumes(EDGES).ravel()
        self.only = np.zeros(243, bool)
        self.only[[self.CELL, 9]] = True
        self.n = np.where(self.few, 5.0, 1000.0)

    def grids_with(self, left, share=1.0, seed=0):
        """The two predictions and their counts; ``left``: what one bin of the few has, as a part of the cell. ``share``: a factor on the simulation in the few bins."""
        x, y = self.x[R.FULL["nuwro_cv"]].ravel() * np.random.default_rng(seed).uniform(0.9, 1.1, self.few.size), self.x[R.MNVTUNE].ravel().copy()
        x[self.few] = 0
        y[self.few] *= share
        i = np.flatnonzero(self.few)[0]
        x[i] = left * (x * self.vol)[self.here].sum() / self.vol[i]
        return x.reshape(SHAPE), y.reshape(SHAPE), self.n.reshape(SHAPE), np.full(SHAPE, 1000.0), EDGES, R.CEDGES, self.only

    def both(self, merge, args):
        """(this program's, s5p_truths' own) ratio and statistics."""
        run = lambda: R.s5p_truths.fine_ratio(*args) if merge == 1 else R.s5p_truths.mid_ratio(*args, merge)  # noqa: E731
        old = run()
        with R.nothing_left_is_zero():
            return run(), old

    def shape_is_kept(self, rho, args):
        self.assertTrue((rho[self.few] == 0).all())
        self.assertGreater(np.ptp(rho[self.here & ~self.few]), 0.01)
        got, want = ((v * self.vol)[self.here].sum() for v in (rho * args[1].ravel(), args[0].ravel()))
        self.assertLess(abs(got / want - 1), 2e-12)

    def test_inside_and_outside_the_tolerance_on_both_sides(self):
        for merge in (1, 2, 4):
            for left in (0.9e-12, -0.9e-12, 1.1e-12, -1.1e-12):
                with self.subTest(merge=merge, left=left):
                    args = self.grids_with(left)
                    (rho, acc), (old, was) = self.both(merge, args)
                    if abs(left) < 1e-12:
                        self.shape_is_kept(rho, args)
                        self.assertEqual((acc["coarse_cells_reverted_to_coarse"], acc["remainder_counted_as_0"]), (0, [self.CELL]))
                        self.assertEqual(acc["changed_by_the_remainder_rule"], [self.CELL] if left < 0 else [])
                        np.testing.assert_array_equal(rho[~self.here], old[~self.here])
                        self.assertEqual(acc["coarse_cells_carrying"], was["coarse_cells_carrying"])
                        self.assertEqual((acc["rho_min"], acc["rho_max"]), (0, rho.max()))
                        self.assertEqual(acc["fraction_of_N_in_resolved_fine_cells"], acc["N_in_resolved_fine_cells"] / acc["N_in_carrying_cells"])
                        self.assertAlmostEqual(acc["fraction_of_N_in_resolved_fine_cells"], 1, places=11)
                    else:
                        np.testing.assert_array_equal(rho, old)
                        self.assertEqual(acc, was | {"remainder_counted_as_0": [], "changed_by_the_remainder_rule": []})
                    self.assertEqual(was["coarse_cells_reverted_to_coarse"], int(left < 0))

    def test_a_difference_that_is_only_rounding(self):
        """As in the real files: exactly nothing is left, and the two sums differ in their last digit. On every grid some cells come out below 0."""
        for merge in (1, 2, 4):
            below = 0
            for seed in range(40):
                args = self.grids_with(0.0, seed=seed)
                (rho, acc), (old, was) = self.both(merge, args)
                self.shape_is_kept(rho, args)
                self.assertEqual((acc["coarse_cells_reverted_to_coarse"], acc["remainder_counted_as_0"]), (0, [self.CELL]))
                self.assertEqual(acc["changed_by_the_remainder_rule"], [self.CELL] * was["coarse_cells_reverted_to_coarse"])
                if was["coarse_cells_reverted_to_coarse"]:
                    below += 1
                    self.assertLess(np.ptp(old[self.here]), 1e-12)
                else:
                    np.testing.assert_allclose(rho, old, rtol=0, atol=1e-9)
            self.assertTrue(0 < below < 40, (merge, below))

    def test_the_statistics_are_of_both_parts(self):
        """s5p_truths runs once on the cells with nothing left and once on the others."""
        for cell, top in ((self.CELL, 9.0), (9, 9.0)):
            args = list(self.grids_with(0.0))
            i = np.flatnonzero((R.s5p_truths.fine_cell_of_fine_grid(EDGES, R.CEDGES) == cell) & ~self.few)[0]
            args[0] = args[0].copy()
            args[0].ravel()[i] = top * args[1].ravel()[i]
            (rho, acc), _ = self.both(1, args)
            self.assertEqual((acc["rho_max"], acc["coarse_cells_carrying"]), (rho.max(), 2))
            self.assertAlmostEqual(acc["rho_max"], top)

    def test_the_two_programs_must_agree_on_the_bins(self):
        real = R.s5p_truths.fine_ratio
        for wrong in ({"fine_cells_resolved": 1}, {"coarse_cells_reverted_to_coarse": 1}):
            def other(*a, wrong=wrong, **k):
                rho, acc = real(*a, **k)
                return rho, acc | wrong
            self.assertRaisesRegex(R.Stop, "not s5p_truths' own", R.fine_ratio, *self.grids_with(0.0), real=other)

    def test_a_remainder_of_0_over_almost_no_simulation(self):
        (rho, acc), (_, was) = self.both(1, args := self.grids_with(0.5e-12, share=1e-15))
        self.shape_is_kept(rho, args)
        self.assertEqual((acc["changed_by_the_remainder_rule"], was["coarse_cells_reverted_to_coarse"]), ([self.CELL], 1))      # the shared ratio was above 10

    def test_the_file(self):
        """The whole way: the ratio, the count and the lists of a file, and s5p_truths is itself again afterwards."""
        real, name, rel = R.s5p_truths.fine_ratio, "M2-nuwro_cv", R.FULL["nuwro_cv"]
        seed = next(s for s in range(40) if self.both(2, self.grids_with(0.0, seed=s))[1][1]["coarse_cells_reverted_to_coarse"])
        self.x[rel] = self.grids_with(0.0, seed=seed)[0]
        self.write(rel, {"definitions": {"eavail": LABEL % "0.13957"}})
        with np.load(self.grids / rel) as z:
            a = {k: z[k] for k in z.files} | {"nevt_flat": self.n}
        np.savez(self.grids / rel, **a)
        self.bind()
        p = self.build(name)
        r = json.loads(p.read_text())
        self.assertEqual((r["stats"]["coarse_cells_reverted_to_coarse"], r["stats"]["remainder_counted_as_0"], r["stats"]["changed_by_the_remainder_rule"]), (0, [36], [36]))
        self.assertEqual(r["one_value_cells"], {"set_back": [], "none_resolved": [], "set_back_one_bin": []})
        self.assertTrue((R.s5p_truths.load_fine_rho(R.read_ratio(p))[self.few] == 0).all())
        self.assertIs(R.s5p_truths.fine_ratio, real)
        for k in ("remainder_counted_as_0", "changed_by_the_remainder_rule"):
            p.write_text(json.dumps(r | {"stats": {x: v for x, v in r["stats"].items() if x != k}}))
            self.assertRaisesRegex(ValueError, "made before a remainder", R.read_ratio, p)


class OneList(Grids):
    def test_every_hypothesis_must_have_this_cell_list(self):
        other = self.d / "other.json"
        other.write_text(json.dumps(self.cell_doc | {"supported_cells": list(range(0, 240, 3))}))
        a, b, p1 = self.build("M2-genie_cv"), R.build("F-genie_cv", self.grids, self.out, other), self.build("P1", False)
        R.one_list([a], self.cells)
        R.one_list([b], other)
        for paths, cells in (([a, b], self.cells), ([a], other), ([p1], self.cells)):
            self.assertRaisesRegex(R.Stop, "not a hypothesis made with the cell list", R.one_list, paths, cells)

    def test_the_file_name_says_which_hypothesis_it_is(self):
        a = Path(self.build("M2-genie_cv"))
        other = a.with_name("M4-genie_cv-139.json")
        other.write_bytes(a.read_bytes())
        self.assertRaisesRegex(R.Stop, "is M2-genie_cv", R.one_list, [other], self.cells)


class Reader(Grids):
    def test_what_the_old_programs_write_is_refused(self):
        with contextlib.redirect_stdout(io.StringIO()):
            R.s5p_truths.main(["--kind", "cond", "--numerator", str(self.grids / R.FULL["nuwro_cv"]), "--denominator",
                               str(self.grids / R.FULL["genie_cv"]), "--label", "x", "--out", str(self.d / "old.json")])
        with self.assertRaisesRegex(ValueError, "is not a 139.57 MeV ratio"):
            R.read_ratio(self.d / "old.json")

    def test_the_old_readers_refuse_a_139_file(self):
        gen = np.array([[0.3, 5.0, 0.2, 0.5, 1.2]])
        for name in ("P1", "P2", "F-genie_cv", "J-mnvtune_v1"):
            r = json.loads(self.build(name, name[0] != "P").read_text())
            weight = {"P1": R.s5p_alt_ratios.sd.ratio_weight, "P2": R.s5p_truths.cond_weight}.get(name, R.s5p_truths.hypothesis_weight)
            with self.assertRaises((KeyError, ValueError, SystemExit)):
                weight(gen, EDGES, np.ones(1), r, 1.0)
            weight(gen, EDGES, np.ones(1), R.read_ratio(self.out / f"{name}-139.json"), 1.0)      # the same call works through the reader

    def edit(self, which="P2", **kw):
        p = self.out / f"{which}-139.json"
        p.unlink(missing_ok=True)
        (self.out / f"rho-{which}-139.npz").unlink(missing_ok=True)
        self.build(which, which[0] != "P")
        r = json.loads(p.read_text())
        r.update(kw)
        p.write_text(json.dumps(r))
        return p

    def test_an_edited_file_is_refused(self):
        for k, kw in enumerate(({"eavail_definition": {"name": "135", "mass_pi_pm_gev": 0.135}}, {"rho": [1.0]}, {"order3_receipt": {"sha256": "0" * 64}},
                                {"name": "P1"}, {"name": "zz"}, {"schema": "s5p-cond-ratio/1"}, {"numerator": {"sha256": "0" * 64}}, {R.MARK: {}})):
            with self.subTest(k):
                p = self.edit(**kw)
                self.assertRaises(ValueError, R.read_ratio, p)

    def test_another_name_on_the_same_grids_is_refused(self):
        for name, other in (("P2", "P1"), ("F-genie_cv", "M2-genie_cv"), ("M2-genie_cv", "M4-genie_cv"), ("M4-genie_cv", "M2-genie_cv")):
            for more in ({}, {"build": {"kind": R.FILES[other][0], "merge": R.FILES[other][3]}}):
                with self.subTest(name=name, other=other, more=more):
                    self.assertRaisesRegex(ValueError, "does not belong", R.read_ratio, self.edit(name, **{"name": other}, **more))

    def test_the_array_must_be_there_and_unchanged(self):
        p = self.build("M2-genie_cv")
        npz = self.out / "rho-M2-genie_cv-139.npz"
        body = npz.read_bytes()
        npz.write_bytes(body + b"x")
        with self.assertRaises((ValueError, SystemExit)):
            R.read_ratio(p)
        npz.write_bytes(body)
        r = json.loads(p.read_text())
        r["rho_npz_def139"]["path"] = str(npz)
        p.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError, "beside it"):
            R.read_ratio(p)


def events(path, n=60000, seed=1):
    """Made-up simulated events; `measured` is a broken member, so opening it raises an error."""
    rng = np.random.default_rng(seed)
    k = [rng.integers(0, len(e) - 1, n) for e in EDGES]                # every fine bin equally often, so the thirds are three different bins
    gen = np.stack([e[i] + rng.random(n) * (e[i + 1] - e[i]) for e, i in zip(EDGES, k)], 1).astype(np.float32)
    reco = gen * rng.normal(1, 0.05, gen.shape).astype(np.float32)
    np.savez(path, MCgen=gen, MCreco=reco, pass_reco=rng.random(n) < 0.7, w_truth=rng.uniform(0, 60, n), w_reco=rng.uniform(0, 80, n),
             nedges=np.int64(5), **{f"edges_{i}": e for i, e in enumerate(EDGES)})
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("measured.npy", b"not an array")
    return Path(path)


class Cells(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        self.npz = events(self.d / "e.npz")
        p = mock.patch.object(R, "EVENTS_SHA", sha(self.npz))
        p.start()
        self.addCleanup(p.stop)

    def test_the_control_gives_the_109_committed_cells(self):
        self.assertEqual(len(C.control()), 109)

    def test_a_failed_control_stops_before_the_event_file_is_opened(self):
        with mock.patch.object(C, "MIN", 2000.0), mock.patch.object(C, "file_sha", side_effect=AssertionError("opened")):
            with self.assertRaisesRegex(R.Stop, "CONTROL FAILED"):
                C.make(self.npz, self.d / "o.json")

    def test_a_changed_scan_or_contract_is_refused(self):
        with mock.patch.dict(C.SCANS, {"b1/partition_scan_2.json": "0" * 64}):
            self.assertRaisesRegex(R.Stop, "not the committed file", C.control)
        with mock.patch.object(C, "CONTRACT_SHA", "0" * 64):
            self.assertRaisesRegex(R.Stop, "not the committed file", C.control)

    def test_the_counts_are_those_of_s5c_partition(self):
        """In the edges that s5c_partition.py chooses itself, both programs count the same."""
        with contextlib.redirect_stdout(io.StringIO()):
            C.s5c_partition.main(["--npz", str(self.npz), "--out", str(self.d / "scan.json")])
        level = json.loads((self.d / "scan.json").read_text())["levels"]["H3"]
        reco, truth = C.counts(C.Simulation(self.npz), level["edges"])
        self.assertEqual((reco.tolist(), truth.tolist()), (level["per_cell"]["expected_reco_signal"], level["per_cell"]["truth"]))

    def test_the_list_uses_the_old_edges(self):
        r = C.make(self.npz, self.d / "o.json")
        self.assertFalse(r["edges_unchanged"])                      # these events would give other edges
        self.assertEqual(r["edges"], C.J_EDGES)
        reco, truth = C.counts(C.Simulation(self.npz), C.J_EDGES)
        self.assertEqual(r["supported_cells"], [c for c in range(243) if reco[c] >= 1000 and truth[c] >= 1000])
        self.assertTrue(0 < r["n"] < 243)
        old = C.committed_cells()
        self.assertEqual(sorted(set(old) - set(r["dropped_since_135"]) | set(r["added_since_135"])), r["supported_cells"])
        self.assertEqual(R.load_cells(self.d / "o.json")[0], r["supported_cells"])

    def test_both_counts_must_reach_1000(self):
        a, b = np.full(243, 1000.0), np.full(243, 1000.0)
        a[5], b[7] = 999.9, 999.9
        self.assertEqual(C.rule(a, b), [c for c in range(243) if c not in (5, 7)])

    def test_no_data_array_is_read(self):
        sim = C.Simulation(self.npz)
        for name in ("measured", "measured_weights", "edges_5", "pass_truth"):
            self.assertRaises(PermissionError, sim.__getitem__, name)
        with self.assertRaises(Exception):                          # the fixture would notice
            np.load(self.npz, allow_pickle=False)["measured"].sum()

    def test_another_event_file_is_refused(self):
        with mock.patch.object(R, "EVENTS_SHA", "0" * 64):
            self.assertRaisesRegex(R.Stop, "not the 139.57 event file", C.make, self.npz, self.d / "o.json")

    def test_no_overwrite(self):
        (self.d / "o.json").write_text("x")
        self.assertRaisesRegex(R.Stop, "refusing to overwrite", C.make, self.npz, self.d / "o.json")


class Committed(unittest.TestCase):
    def test_the_receipt_names_every_grid_of_the_table(self):
        products = R.receipt_products()
        self.assertEqual(len(products), 13)
        self.assertLessEqual({p for row in R.FILES.values() for p in row[1:3]} | {R.GIBUU_BEFORE}, set(products))


if __name__ == "__main__":
    unittest.main()
