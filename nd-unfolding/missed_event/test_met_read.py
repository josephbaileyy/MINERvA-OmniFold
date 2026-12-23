#!/usr/bin/env python3
"""Tests of the missed-event test's final reader (met_read.py).

Run: python3 -B nd-unfolding/missed_event/test_met_read.py (no LightGBM, no ROOT, no cluster, no real file). All data are
made up. Most tests give arrays or numbers to one function. The end-to-end ones read the 89 products that
test_met_probe.py's made-up run writes (built once), beside a made-up Part B product and a made-up uncertainty file.
"""
import ast
import contextlib
import copy
import hashlib
import io
import json
import math
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import test_met_probe as TP  # noqa: E402  (first: it puts its stand-ins for LightGBM and ROOT on the path)
import met_arms as MA  # noqa: E402
import met_partb as B  # noqa: E402
import met_probe as M  # noqa: E402
import met_read as R  # noqa: E402

CELLS = ["R00", "R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08", "R09", "R10", "R11", "R12", "R13", "R14", "R15"]
SEEDS, TRUTHS, F = TP.SEEDS, TP.TRUTHS, TP.N_FINE
FM = TP.T._fine_map()
DECLARATION = R.DECLARATION.read_text()
SIGMA = np.linspace(0.05, 0.2, 16)  # made up
UP = np.array([1, -1, 1, -1, 1, -1, 1, -1.0])  # eight splits around 0, sample standard deviation sqrt(8 / 7)


def two_per_cell(n, rng):
    """``reported_cells`` with at least two fine cells in each reporting cell."""
    at = np.unravel_index(np.arange(F), TP.SHAPE)
    near = (FM >= 0) & (at[1] < 12) & (at[2] < 6) & (at[3] < 6) & (at[4] < 5)
    out = []
    for c in range(16):
        own = np.flatnonzero(near & (FM == c))
        out += list(rng.choice(own if len(own) > 1 else np.flatnonzero(FM == c), 2, replace=False))
    return np.array(out + list(rng.choice(np.setdiff1d(np.flatnonzero(near), out), n - 32, replace=False)))


# ============================================================================================ one product, by hand
def product(seed=1, iters=5):
    """A made-up product with four fine cells per reporting cell: 40, 20, 19 and 0 detected events. The weights given are
    the true ones, and the true weight's mean differs between detected and missed events."""
    rng = np.random.default_rng(seed)
    fine = np.array([np.flatnonzero(FM == c)[:4] for c in range(16)])
    p = {k: np.zeros(F) for k in ("wt_det", "wt_miss", "wtr_det", "wtr_miss", "completeness")}
    p["n_det"], p["n_miss"] = np.zeros((2, F), np.int64)
    p["n_det"][fine], p["n_miss"][fine] = [40, 20, 19, 0], 10
    at = fine.ravel()
    p["completeness"][at] = rng.uniform(0.3, 0.9, 64)
    p["wt_det"][at] = p["n_det"][at] * rng.uniform(0.8, 1.2, 64)
    p["wt_miss"][at] = 10 * rng.uniform(0.8, 1.2, 64)
    p["wtr_det"][at] = p["wt_det"][at] * rng.uniform(0.7, 1.4, 64)
    p["wtr_miss"][at] = p["wt_miss"][at] * rng.uniform(0.7, 1.4, 64)
    p["wtpull_det"], p["wtpull_miss"] = (np.tile(p[k], (iters, 1)) for k in ("wtr_det", "wtr_miss"))
    p.update(flux=rng.uniform(1, 2, 14) * 1e-4, data_pot=np.array(1e21), n_nucleons=np.array(1e30),
             cell_of_fine=FM.astype(np.int64))
    p["X16_push"] = np.tile(true16(p), (iters, 1))
    return p, fine


def true16(p):
    return MA.to_cells(p, p["wtr_det"] + p["wtr_miss"])


def percent16(p, s):
    return 100 * MA.to_cells(p, s) / true16(p)


def raise_missed(p, cell, by, i=slice(None), fine=None):
    """The fault of section 6: the missed weights up by ``by`` percent of a cell's true cross section, over its supported
    fine cells in proportion to their missed weight. Returns what was added per fine cell."""
    on = (FM == cell) & (p["n_det"] >= 20) if fine is None else np.isin(np.arange(F), fine)
    add = np.where(on, p["wt_miss"], 0.0)
    add *= by / percent16(p, add)[cell]
    p["wtpull_miss"][i] += add
    return add


class Quantities(unittest.TestCase):
    def only(self, got, cell, want, tol=1e-9, base=None):
        """``got`` (iterations, 16) is ``want`` in one cell and unmoved in the others."""
        expect = np.zeros_like(got) if base is None else base.copy()
        expect[:, cell] += want
        np.testing.assert_allclose(got, expect, rtol=0, atol=tol)

    def test_events_with_their_own_true_mean_have_no_error(self):
        """(f): t_M differs from t_D, and the transfer part is 0 all the same."""
        p, _ = product()
        q = R.quantities(p, "p")
        gap = p["wtr_miss"][FM == 3][:2] / p["wt_miss"][FM == 3][:2] - p["wtr_det"][FM == 3][:2] / p["wt_det"][FM == 3][:2]
        self.assertGreater(np.min(np.abs(gap)), 0.01)
        for k in ("whole", "transfer", "inherited", "unsupported", "supported"):
            self.assertEqual(q[k].shape, (5, 16))
            np.testing.assert_allclose(q[k], 0, atol=1e-12)
        np.testing.assert_allclose(q["push"], 0, atol=1e-12)

    def test_a_planted_transfer_error_keeps_its_sign_and_cell(self):
        """(c), (d), (e): B0's and OD's readings use the same two quantities."""
        for cell, by in ((2, 2.0), (9, -2.0)):
            p, _ = product(cell)
            raise_missed(p, cell, by)
            q = R.quantities(p, "p")
            for k in ("whole", "transfer", "supported"):
                self.only(q[k], cell, by)
            for k in ("inherited", "unsupported"):
                self.only(q[k], cell, 0.0)

    def test_a_planted_inherited_error_keeps_its_sign_and_cell(self):
        """Detected and missed events off by the same mean weight: nothing of it is transfer."""
        for cell, sign in ((5, 1), (14, -1)):
            p, _ = product(cell)
            on = (FM == cell) & (p["n_det"] >= 20)
            for s in ("det", "miss"):
                p[f"wtpull_{s}"] += np.where(on, 0.03 * sign * p[f"wt_{s}"], 0)
            want = percent16(p, np.where(on, 0.03 * sign * p["wt_miss"], 0))[cell]
            self.assertGreater(want * sign, 0.1)
            q = R.quantities(p, "p")
            for k, v in (("whole", want), ("inherited", want), ("transfer", 0.0), ("unsupported", 0.0)):
                self.only(q[k], cell, v)

    def test_an_error_of_the_detected_events_alone_is_inherited_and_undone_by_the_transfer(self):
        p, _ = product()
        p["wtpull_det"] += np.where(FM == 7, 0.03 * p["wt_det"], 0)
        q = R.quantities(p, "p")
        self.assertGreater(q["inherited"][0, 7], 0.1)
        self.only(q["transfer"], 7, -q["inherited"][0, 7])
        self.only(q["whole"], 7, 0.0)

    def test_the_fault_of_section_6_reads_two_percent(self):
        """(e), [P14]: a B0 file with errors of its own, and an OD file."""
        rng = np.random.default_rng(8)
        for arm, reading in (("B0", "transfer"), ("OD", "whole")):
            p, _ = product(4)
            for k in ("wtpull_miss", *(("wtpull_det",) if arm == "B0" else ())):
                p[k] *= rng.uniform(0.95, 1.05, p[k].shape)
            before, share = R.quantities(p, arm), percent16(p, np.where(p["n_det"] < 20, p["wtr_miss"], 0))
            raise_missed(p, 11, 2.0)
            after = R.quantities(p, arm)
            self.only(after[reading], 11, 2.0, base=before[reading])
            for k in ("transfer", "whole", "supported"):
                self.only(after[k], 11, 2.0, base=before[k])
            for k in ("inherited", "unsupported"):
                np.testing.assert_array_equal(after[k], before[k])
            for k in ("share", "push"):
                np.testing.assert_array_equal(after[k], before[k])
            np.testing.assert_allclose(after["share"], share, rtol=1e-12)

    def test_19_20_and_21_detected_events(self):
        """(b): only the fine cell with 19 is unsupported."""
        for n, inside in ((19, False), (20, True), (21, True)):
            p, fine = product()
            f = fine[6, 0]
            p["n_det"][f] = n
            raise_missed(p, 6, 1.5, fine=[f])
            q = R.quantities(p, "p")
            self.only(q["transfer"], 6, 1.5 * inside)
            self.only(q["supported"], 6, 1.5 * inside)
            self.only(q["unsupported"], 6, 1.5 * (not inside))
            thin = [f, *fine[6, 2:]] if n == 19 else fine[6, 2:]
            want = percent16(p, np.where(np.isin(np.arange(F), thin), p["wtr_miss"], 0))[6]
            self.assertAlmostEqual(q["share"][6], want, delta=1e-10)

    def test_the_two_parts_of_ods_whole_error(self):
        """(f): a planted error in each kind of fine cell shows in its own part, and the parts add up."""
        p, fine = product()
        raise_missed(p, 1, 0.7, fine=fine[1, :2])
        raise_missed(p, 1, -1.9, fine=fine[1, 2:])
        q = R.quantities(p, "p")
        self.only(q["supported"], 1, 0.7)
        self.only(q["unsupported"], 1, -1.9)
        self.only(q["whole"], 1, -1.2)
        np.testing.assert_allclose(q["supported"] + q["unsupported"], q["whole"], atol=1e-12)

    def test_each_iteration_is_its_own(self):
        p, _ = product()
        for i in range(5):
            raise_missed(p, 3, i + 1.0, i=i)
        np.testing.assert_allclose(R.quantities(p, "p")["transfer"][:, 3], [1, 2, 3, 4, 5], atol=1e-9)

    def test_a_supported_cell_without_missed_events_adds_nothing(self):
        p, fine = product()
        for k in ("wt_miss", "wtr_miss", "n_miss"):
            p[k][fine[4, 0]] = 0
        p["wtpull_miss"][:, fine[4, 0]] = 0
        p["wtpull_det"][:, fine[4, 0]] *= 1.1
        q = R.quantities(p, "p")
        np.testing.assert_allclose(q["transfer"], 0, atol=1e-12)
        np.testing.assert_allclose(q["inherited"], 0, atol=1e-12)

    def test_the_closure(self):
        """(f), refusal 13: each of the four terms, off by a little more and a little less than the limit."""
        p, _ = product()
        raise_missed(p, 2, 1.0)
        q = R.quantities(p, "p")
        for k in ("whole", "transfer", "inherited", "unsupported"):
            for by, ok in ((0.9e-8, True), (1.1e-8, False), (-1.1e-8, False)):
                bad = {**q, k: q[k].copy()}
                bad[k][3, 10] += by
                with contextlib.nullcontext() if ok else self.assertRaisesRegex(R.Refused, "closure.*p1"):
                    R.check_closure(bad, "p1")
        real = R.MA.to_cells
        p["wtpull_miss"] *= 1.05
        p["wtpull_det"] *= 1.02
        R.quantities(p, "p")
        for n in (1, 2, 3, 4):  # and inside the program: iteration 1's four sums, one by one (call 0 is the true one)
            calls = iter(range(100))
            with mock.patch.object(R.MA, "to_cells", lambda p_, s: real(p_, s) * (1.001 if next(calls) == n else 1)):
                with self.assertRaisesRegex(R.Refused, "closure"):
                    R.quantities(p, "p")

    def test_the_context_of_the_push_weights(self):
        p, _ = product()
        p["X16_push"][-1, 8] *= 1.03
        p["X16_push"][0, 9] *= 1.5  # not the last iteration
        got = R.quantities(p, "p")["push"]
        np.testing.assert_allclose(got, 3.0 * (np.arange(16) == 8), atol=1e-9)

    def test_weights_that_are_not_positive_or_not_finite(self):
        """Refusals 11 and 12."""
        for value in (0.0, -1.0):
            p, fine = product()
            p["wt_det"][fine[3, 1]] = value
            with self.assertRaisesRegex(R.Refused, "sum of w_truth: name"):
                R.quantities(p, "name")
        p, fine = product()
        p["wt_det"][fine[3, 2]] = 0.0  # 19 detected events: not supported, so not asked for
        R.quantities(p, "name")
        for value in (0.0, -1.0):
            p, fine = product()
            for k in ("wtr_det", "wtr_miss"):
                p[k][fine[12]] = value
            with self.assertRaisesRegex(R.Refused, "true cross section is not positive: name"):
                R.quantities(p, "name")
        p, fine = product()
        p["wtr_det"][fine[12, 2]] = 1e305  # finite, but not as a cross section: every error there would read 0
        with np.errstate(over="ignore"), self.assertRaisesRegex(R.Refused, "not finite: a cell's true cross section in name"):
            R.quantities(p, "name")
        for k in ("wt_det", "wtr_miss", "wtpull_miss", "completeness", "flux", "X16_push"):
            for value in (np.nan, np.inf, -np.inf):
                p, fine = product()
                p[k].reshape(-1)[-1] = value
                with self.assertRaisesRegex(R.Refused, f"not finite: {k} in name"):
                    R.quantities(p, "name")


# ============================================================================================ from numbers to verdicts
def results(small=0.01):
    """Made-up ``quantities`` of the 88 traced products: every error 0 +- small, every share 0. B0's whole error at GiBUU is
    1 in every cell and CA's is 0.2, so S is 0.8."""
    out = {}
    for arm, truth, seed in M.all_tasks():
        if arm != "B0u":
            k, d = MA.ITERS[arm], small * UP[SEEDS.index(seed)]
            out[arm, truth, seed] = {**{x: np.full((k, 16), d) for x in (*R.QUANTITIES, "supported")},
                                     "share": np.zeros(16), "push": np.zeros(16)}
            if truth == "gibuu" and arm in ("B0", "CA"):
                out[arm, truth, seed]["whole"] = np.full((k, 16), 1.0 if arm == "B0" else 0.2)
    return out


def plant(q, arm, truth, quantity, cell, x, s=0.0):
    """Eight splits with mean x and sample standard deviation s, in one cell at the last iteration."""
    for seed, up in zip(SEEDS, UP):
        q[arm, truth, seed][quantity][-1, CELLS.index(cell)] = x + s * up / math.sqrt(8 / 7)


def words(a):
    return {(r["arm"], r["truth"], r["cell"]): r["verdict"] for r in a["readings"]}


class PartA(unittest.TestCase):
    def read(self, q, sigma=SIGMA):
        return R.part_a(q, sigma, DECLARATION)

    def test_limits_of_a_reading(self):
        """(b), exactly at them: 0.75, 0.25 and 1.25 have no rounding."""
        up, down = np.nextafter(0.25, 1), np.nextafter(0.25, 0)
        for sign in (1, -1):
            for x, h, want in ((0.75, 0.25, "works"), (0.75, down, "works"), (0.75, 0.2500001, "can't tell"),
                               (1.25, 0.25, "can't tell"), (1.25, up, "can't tell"), (1.25, 0.2499999, "doesn't"),
                               (1.0, 0.0, "works"), (0.0, 1.0, "works"), (0.0, 1.0000001, "can't tell")):
                self.assertEqual(R.word_a(sign * x, h), want, (x, h))
        for share, want in ((1.0, "works"), (np.nextafter(1, 2), "can't tell"), (0.0, "works")):
            self.assertEqual(R.word_a(0.5, 0.1, share), want)
        self.assertEqual(R.word_a(3.0, 0.1, 50.0), "doesn't")

    def test_works(self):
        q = results()
        a = self.read(q)
        self.assertEqual((a["verdict"], a["label"], a["nominal_control"]["failed"]), ("works", None, False))
        self.assertEqual(len(a["readings"]), 128)
        self.assertEqual({(r["arm"], r["quantity"]) for r in a["readings"]}, {("OD", "whole"), ("B0", "transfer")})
        self.assertEqual({(r["truth"], r["cell"]) for r in a["readings"]}, {(t, c) for t in TRUTHS for c in CELLS})
        self.assertEqual([r["cell"] for r in a["nominal_control"]["readings"]], CELLS)
        self.assertEqual({r["truth"] for r in a["nominal_control"]["readings"]}, {"nominal"})

    def test_one_reading_decides(self):
        """(a) and (d): each fault is in one named cell, another one each time, and nowhere else."""
        for (arm, what), truth, cell, x, s, word in (
                (("OD", "whole"), "gibuu", "R03", 2.0, 0.1, "doesn't"), (("OD", "whole"), "nuwro", "R15", -2.0, 0.1, "doesn't"),
                (("B0", "transfer"), "q3", "R08", 2.0, 0.1, "doesn't"), (("B0", "transfer"), "genie_mec", "R00", -2.0, 0.1, "doesn't"),
                (("OD", "whole"), "q3", "R05", 0.9, 0.2, "can't tell"), (("B0", "transfer"), "gibuu", "R12", 0.0, 0.6, "can't tell")):
            q = results()
            plant(q, arm, truth, what, cell, x, s)
            a = self.read(q)
            self.assertEqual(a["verdict"], word)
            self.assertEqual({k for k, w in words(a).items() if w != "works"}, {(arm, truth, cell)})
            r = next(r for r in a["readings"] if (r["arm"], r["truth"], r["cell"]) == (arm, truth, cell))
            self.assertAlmostEqual(r["x"], x, delta=1e-12)  # (c): with its sign
            self.assertAlmostEqual(r["s"], s, delta=1e-12)
            self.assertAlmostEqual(r["h"], 2.24 * s, delta=1e-12)
            self.assertAlmostEqual(r["size_over_uncertainty_135MeV"], abs(x) / (100 * SIGMA[CELLS.index(cell)]), delta=1e-10)

    def test_doesnt_beside_cant_tell_is_doesnt(self):
        q = results()
        plant(q, "OD", "gibuu", "whole", "R01", 0.9, 0.2)
        plant(q, "B0", "nuwro", "transfer", "R02", 1.9, 0.2)
        self.assertEqual(self.read(q)["verdict"], "doesn't")

    def test_quantities_without_a_rule_decide_nothing(self):
        q = results()
        for (arm, _, _), v in q.items():
            v["push"] += 50
            v["inherited"] += 50
            v["unsupported"] += 50
            v["supported"] += 50
            v["transfer"][:-1] += 50  # earlier iterations
            v["whole"][:-1] += 50
            if arm == "OD":
                v["transfer"] += 50
            if arm in ("MO", "OP", "CA"):
                v["whole"] += 50
                v["transfer"] += 50
        self.assertEqual(self.read(q)["verdict"], "works")

    def test_the_rule_on_unsupported_cells(self):
        """[P2]: the largest of the eight splits, B0 only, a "doesn't" stays; [P3]: not for OD."""
        q = results()
        for arm in ("B0", "OD"):
            q[arm, "nuwro", SEEDS[5]]["share"][9] = 1.001  # one split of eight
            q[arm, "q3", SEEDS[2]]["share"][4] = 1.0  # at the limit
        a = self.read(q)
        self.assertEqual(a["verdict"], "can't tell")
        self.assertEqual({k for k, w in words(a).items() if w != "works"}, {("B0", "nuwro", "R09")})
        self.assertEqual({r["share"] for r in a["readings"] if r["truth"] == "nuwro" and r["cell"] == "R09"}, {1.001})
        plant(q, "B0", "nuwro", "transfer", "R09", 2.0, 0.1)
        self.assertEqual(self.read(q)["verdict"], "doesn't")

    def test_the_nominal_control(self):
        """(h), [P4] and section 11, item 1."""
        for x, s, share, elsewhere, want in (
                (0.0, 0.1, 0.0, 0.0, "works"), (0.9, 0.2, 0.0, 0.0, "can't tell"), (0.9, 0.2, 0.0, 2.0, "doesn't"),
                (0.0, 0.1, 1.1, 0.0, "can't tell"), (0.0, 0.1, 1.1, 2.0, "doesn't"),
                (-2.0, 0.1, 0.0, 0.0, "no reading"), (2.0, 0.1, 1.1, 2.0, "no reading")):
            q = results()
            plant(q, "B0", "nominal", "transfer", "R06", x, s)
            q["B0", "nominal", SEEDS[7]]["share"][6] = share
            plant(q, "OD", "genie_mec", "whole", "R13", elsewhere, 0.01)
            a = self.read(q)
            self.assertEqual(a["verdict"], want, (x, s, share, elsewhere))
            failed = want == "no reading"
            self.assertEqual(a["nominal_control"]["failed"], failed)
            self.assertEqual(a["label"], "no reading: the nominal control failed" if failed else None)
            self.assertEqual(a["S"]["status"], "not read" if failed else "read")
            r = next(r for r in a["readings"] if (r["arm"], r["truth"], r["cell"]) == ("OD", "genie_mec", "R13"))
            self.assertAlmostEqual(r["x"], elsewhere, delta=1e-12)  # the numbers are written all the same
            if failed:
                self.assertEqual(set(words(a).values()), {"no reading"})
                self.assertEqual([r["cell"] for r in a["nominal_control"]["readings"] if r["verdict"] == "doesn't"], ["R06"])
                self.assertEqual({a["S"][k] for k in ("rms", "per_split", "mean", "half_width")}, {None})
                self.assertIn("no row", a["declaration_row"])
                self.assertNotIn("not tested", a["S"]["text"])

    def test_the_half_width_by_hand(self):
        """(g): seven zeros and 0.8. Mean 0.1, sum of squares 0.56, over 7 is 0.08 (over 8 it would be 0.07)."""
        q = results()
        for i, seed in enumerate(SEEDS):
            q["OD", "q3", seed]["whole"][-1, 7] = 0.8 * (i == 3)
        r = next(r for r in self.read(q)["readings"] if (r["arm"], r["truth"], r["cell"]) == ("OD", "q3", "R07"))
        self.assertAlmostEqual(r["x"], 0.1, delta=1e-14)
        self.assertAlmostEqual(r["s"], 0.28284271247461906, delta=1e-14)
        self.assertAlmostEqual(r["h"], 0.6335676759431467, delta=1e-13)

    def test_s_by_hand(self):
        """(g): S of seven splits is 0 and of one 0.8, so the half-width is 2.365 / sqrt(8) x sqrt(0.08) = 0.2365."""
        b0, ca = np.ones((8, 16)), np.ones((8, 16))
        ca[2] = 0.2
        s = R.s_reading(b0, ca)
        self.assertAlmostEqual(s["mean"], 0.1, delta=1e-14)
        self.assertAlmostEqual(s["half_width"], 0.2365, delta=1e-13)
        self.assertEqual((s["status"], s["text"]), ("read", "a better transfer recovers less than half"))
        b0, ca = np.random.default_rng(1).normal(2, 1, (2, 8, 16))  # weighted by E_B0, over the cells of one split
        want = [sum((b0[k, c] - ca[k, c]) * b0[k, c] for c in range(16)) / sum(b0[k, c] ** 2 for c in range(16)) for k in range(8)]
        np.testing.assert_allclose(R.s_reading(b0, ca)["per_split"], want, rtol=1e-12)

    def test_s_and_its_limits(self):
        """(b): an interval that ends at one half isn't resolved; an rms of exactly 0.5 is read."""
        most, less = "a better transfer recovers most of it", "a better transfer recovers less than half"
        for mean, half, want in ((0.75, 0.25, "not resolved"), (0.75, 0.2499999, most), (0.25, 0.25, "not resolved"),
                                 (0.25, 0.2499999, less), (0.5, 0.0, "not resolved"), (0.5, 0.1, "not resolved")):
            self.assertEqual(R.word_s(mean, half), want)
        for size, status in ((0.5, "read"), (np.nextafter(0.5, 0), "not read"), (-0.5, "read"), (0.4, "not read")):
            s = R.s_reading(np.full((8, 16), size), np.zeros((8, 16)))
            self.assertEqual(s["status"], status, size)
            if status == "not read":
                self.assertEqual(s["text"], "S not read. The note's GiBUU loss was not tested.")
                self.assertEqual((s["per_split"], s["mean"], s["half_width"]), (None, None, None))
        # the splits are averaged first: errors of +-3 that cancel over the splits are no error
        self.assertEqual(R.s_reading(3 * UP[:, None] * np.ones(16), np.zeros((8, 16)))["status"], "not read")
        # and the cells aren't: +-3 between cells is one
        self.assertAlmostEqual(R.s_reading(np.tile(3 * np.tile(UP, 2), (8, 1)), np.zeros((8, 16)))["rms"], 3)

    def test_s_uses_b0_and_ca_the_right_way_round(self):
        """(c): 1 and 0.2 give 0.8; swapped they give -4."""
        s = self.read(results())["S"]
        self.assertAlmostEqual(s["mean"], 0.8, delta=1e-12)
        self.assertAlmostEqual(s["rms"], 1.0, delta=1e-12)
        self.assertEqual(s["text"], "a better transfer recovers most of it")

    def test_the_row_of_the_declaration(self):
        for ca, x, first in ((0.2, 0, "| A works, and a better transfer recovers most of it |"),
                             (0.9, 0, "| A works, and a better transfer recovers less than half |"),
                             (0.5, 0, "| A works, S not resolved or not read |"),
                             (0.2, 2, "| A fails |"), (0.2, 1, "| can't tell (either part) |")):
            q = results()
            for s in SEEDS:
                q["CA", "gibuu", s]["whole"][:] = ca
            plant(q, "OD", "q3", "whole", "R10", x, 0.1)
            row = self.read(q)["declaration_row"]
            self.assertTrue(row.startswith(first), row)
            self.assertIn(f"\n{row}\n", DECLARATION)
        q = results()
        for s in SEEDS:
            q["B0", "gibuu", s]["whole"][:] = 0.1
        self.assertTrue(self.read(q)["declaration_row"].startswith("| A works, S not resolved or not read |"))
        for text in (DECLARATION.replace("| B works |", "| B |"), DECLARATION.replace("| B fails |", "| B works |")):
            with self.assertRaisesRegex(R.Refused, "rows 'B works'"):
                R.row_b(text, "works")

    def test_the_tables_without_a_rule(self):
        q = results()
        for i, s in enumerate(SEEDS):
            q["B0", "q3", s]["inherited"][2, 5] = i
            q["CA", "gibuu", s]["share"][3] = i
            q["OD", "nuwro", s]["push"][1] = i
            q["OD", "nuwro", s]["supported"][-1, 2], q["OD", "nuwro", s]["unsupported"][-1, 2] = i, -i
        q["OP", "nuwro", SEEDS[0]]["whole"][1, 4] = 7.0
        a = self.read(q)
        t = {(r["arm"], r["truth"], r["quantity"], r["iteration"]): r for r in a["by_iteration"]}
        self.assertEqual(len(t), 4 * (5 * (5 + 4 + 1 + 4) + 2 * 4))
        sd = math.sqrt(6)  # of 0 ... 7, over 7
        hit = t["B0", "q3", "inherited", 3]
        self.assertAlmostEqual(hit["mean"][5], 3.5)
        self.assertAlmostEqual(hit["sd"][5], sd)
        self.assertEqual((t["OP", "nuwro", "whole", 2]["mean"][4], t["OP", "nuwro", "whole", 2]["sd"]), (7.0, None))
        self.assertEqual((t["OP", "nuwro", "whole", 2]["splits"], hit["splits"]), (1, 8))
        for r in t.values():  # section 2: beside each error, its size over the cell's uncertainty
            for c, (x, size) in enumerate(zip(r["mean"], r["size_over_uncertainty_135MeV"], strict=True)):
                self.assertAlmostEqual(size, abs(x) / (100 * SIGMA[c]), delta=1e-10)
        self.assertAlmostEqual(a["ca_left_to_regressor"]["mean"][3], 3.5)
        self.assertAlmostEqual(a["ca_left_to_regressor"]["sd"][3], sd)
        push = {(r["arm"], r["truth"]): r for r in a["push_context"]}
        self.assertEqual({k[0] for k in push}, {"B0", "OD", "CA", "MO", "OP"})
        self.assertAlmostEqual(push["OD", "nuwro"]["mean"][1], 3.5)
        r = next(r for r in a["readings"] if (r["arm"], r["truth"], r["cell"]) == ("OD", "nuwro", "R02"))
        for k, v in (("supported_mean", 3.5), ("supported_sd", sd), ("unsupported_mean", -3.5), ("unsupported_sd", sd)):
            self.assertAlmostEqual(r[k], v)
        self.assertEqual(sum("supported_mean" in r for r in a["readings"]), 64)


# ============================================================================================ Part B's product
def totals_by_hand(z):
    """The formulas of the declaration, one number at a time."""
    groups = {}
    for i, v in enumerate(z["variations"].tolist()):
        groups.setdefault(v.rsplit("_", 1)[0], []).append(i)
    out = {k: np.zeros(16) for k in R.TOTALS}
    for c in range(16):
        square = noise = both = 0.0
        for name in sorted(groups):
            g = groups[name]
            square += sum(z["B_u"][i, c] ** 2 for i in g) / len(g)
            noise += sum(z["var_B_u"][i, c] for i in g) / len(g)
            both += sum(abs(z["B_u"][i, c]) * math.sqrt(z["var_B_u"][i, c]) for i in g) / len(g)
        raw = math.sqrt(square)
        se = both / raw if raw else math.sqrt(noise)
        for k, v in (("B_tot_raw", raw), ("B_tot", math.sqrt(max(0, square - noise))), ("noise", noise), ("B_tot_se", se),
                     ("B_tot_half_width", 2.95 * se)):
            out[k][c] = v
    return out


NAMES = B.bank_pins(M.REPO / M.INPUTS_139)[0]
ZERO = [NAMES.index(f"{p}_{i}") for p in ("EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES") for i in (0, 1)]


def partb(size=0.02, big=(), code_root=HERE.parents[1]):
    """A made-up Part B product. ``big``: (cell, B_u, var_B_u) entries of one variation that isn't a zero one."""
    rng = np.random.default_rng(17)
    z = {"variations": np.array(NAMES), "parameters": np.array([n.rsplit("_", 1)[0] for n in NAMES]),
         "zero_parameters": np.array(["EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES"]),
         "zero_variations": np.array([NAMES[i] for i in ZERO]), "schema": np.array("met-partb/2"),
         "declaration_sha256": np.array(M.DECLARATION_SHA256), "atime_moved": np.array("[]"),
         "B_u": rng.normal(0, size, (67, 16)), "var_B_u": rng.uniform(0, size ** 2 / 10, (67, 16)),
         "shift": rng.normal(0, 1, (67, 16))}
    other = next(i for i in range(67) if i not in ZERO)
    for cell, b, v in big:
        z["B_u"][other, CELLS.index(cell)], z["var_B_u"][other, CELLS.index(cell)] = b, v
    z["B_u"][ZERO], z["var_B_u"][ZERO] = 0.0, 0.0
    z["shift"][ZERO[0]] = 0.0
    with np.errstate(all="ignore"):
        z["error_over_shift"] = np.where(z["shift"] == 0, np.nan, z["B_u"] / z["shift"])
    z.update({k: np.zeros(67, np.int64) for k in R.COUNTS})
    z.update({k: np.array(1, np.int64) for k in ("mc_rows", "sentinel_rows", "event_off_grid", "truth_off_grid")})
    z.update({k: np.array(1e-9) for k in ("completeness_max", "proxy_weight_max", "proxy_fine_max",
                                          "proxy_total_deviation", "zero_control_max")})
    z.update(detected_fine=np.full(F, 30, np.int64), unsupported_missed_weight=np.ones(16),
             unsupported_missed_percent=np.linspace(0.1, 0.4, 16))
    sha = {f"nd-unfolding/{n}": hashlib.sha256((code_root / "nd-unfolding" / n).read_bytes()).hexdigest()
           for n in ("missed_event/met_partb.py", *B.CODE_SHA256)}
    z["code_sha256"] = np.array(json.dumps(sha))
    z["input_sha256"] = np.array(json.dumps({"event": B.EVENT_SHA256, "cv": B.CV_SHA256, "manifest": B.MANIFEST_SHA256,
                                             "h2_definition": B.H2_SHA256}))
    return {**z, **totals_by_hand(z)}


class PartB(unittest.TestCase):
    def test_limits_of_a_reading(self):
        """(b): strict on both sides, unlike Part A."""
        for b, h, share, want in ((0.75, 0.25, 0, "can't tell"), (0.75, 0.2499999, 0, "works"), (1.25, 0.25, 0, "can't tell"),
                                  (1.25, 0.2499999, 0, "doesn't"), (0.5, 0.1, 1.0, "works"),
                                  (0.5, 0.1, np.nextafter(1, 2), "can't tell"), (3.0, 0.1, 50.0, "doesn't")):
            self.assertEqual(R.word_b(b, h, share), want, (b, h, share))

    def test_the_verdict_and_the_cell(self):
        """(a), (d). The parameter's other variation is about 0, so B_tot is about |B_u| / sqrt(2)."""
        for big, share, want in (((), None, {}), ((("R04", 3.0, 0.001),), None, {"R04": "doesn't"}),
                                 ((("R11", -3.0, 0.001),), None, {"R11": "doesn't"}),
                                 ((("R14", 1.4, 0.02),), None, {"R14": "can't tell"}), ((), "R07", {"R07": "can't tell"}),
                                 ((("R02", 3.0, 0.001), ("R09", 1.4, 0.02)), None, {"R02": "doesn't", "R09": "can't tell"}),
                                 ((("R07", 3.0, 0.001),), "R07", {"R07": "doesn't"})):
            z = partb(big=big)
            if share:
                z["unsupported_missed_percent"][CELLS.index(share)] = 1.2
            R.check_partb(z, M, "partb")
            b = R.part_b(z, DECLARATION)
            self.assertEqual({r["cell"]: r["verdict"] for r in b["readings"] if r["verdict"] != "works"}, want)
            word = "works" if not want else "doesn't" if "doesn't" in want.values() else "can't tell"
            self.assertEqual(b["verdict"], word)
            first = {"works": "| B works |", "doesn't": "| B fails |", "can't tell": "| can't tell (either part) |"}[word]
            self.assertTrue(b["declaration_row"].startswith(first))
            self.assertIn(f"\n{b['declaration_row']}\n", DECLARATION)

    def test_the_total_after_the_noise_subtraction_is_judged(self):
        """[P6]: 1.5 before the subtraction and sqrt(2.25 - 2) = 0.5 after it. The noise is another parameter's, whose
        error is 0, so the half-width stays 0."""
        z = partb()
        z["B_u"][:], z["var_B_u"][:] = 0.0, 0.0
        z["B_u"][[NAMES.index(f"LowQ2_{i}") for i in (0, 1)], 5] = 1.5
        z["var_B_u"][[NAMES.index(f"HighQ2_{i}") for i in (0, 1)], 5] = 2.0
        b = R.part_b(z, DECLARATION)
        self.assertEqual([b["readings"][5][k] for k in ("b", "h", "b_raw", "verdict")], [0.5, 0.0, 1.5, "works"])
        self.assertEqual(b["verdict"], "works")

    def test_the_computed_totals_are_judged(self):
        """A stored B_tot of 1 - 5e-13 passes the comparison. The computed one is exactly 1, which is not below the limit."""
        z = partb()
        z["B_u"][:], z["var_B_u"][:] = 0.0, 0.0
        z["B_u"][[NAMES.index(f"LowQ2_{i}") for i in (0, 1)], 4] = 1.0
        z["error_over_shift"] = np.where(z["shift"] == 0, np.nan, z["B_u"] / np.where(z["shift"] == 0, 1, z["shift"]))
        z.update(totals_by_hand(z))
        for k, by in (("B_tot", -5e-13), ("B_tot_raw", 5e-13), ("B_tot_half_width", 5e-13)):
            z[k][4] += by
        R.check_partb(z, M, "partb")
        b = R.part_b(z, DECLARATION)
        self.assertEqual([b["readings"][4][k] for k in ("b", "h", "b_raw", "verdict")], [1.0, 0.0, 1.0, "can't tell"])
        self.assertEqual(b["verdict"], "can't tell")

    def test_the_totals_by_hand(self):
        """(k), (g): P has 3 and 1, Q has 2 and 2: 5 + 4 = 9."""
        t = R.totals(np.array([[3.0], [2.0], [1.0], [-2.0]]), np.array([[0.5], [0.2], [0.1], [0.2]]), ["P", "Q", "P", "Q"])
        self.assertAlmostEqual(t["B_tot_raw"][0], 3.0, delta=1e-14)
        self.assertAlmostEqual(t["noise"][0], 0.5, delta=1e-14)
        self.assertAlmostEqual(t["B_tot"][0], math.sqrt(8.5), delta=1e-14)
        se = ((3 * math.sqrt(0.5) + math.sqrt(0.1)) / 2 + 2 * math.sqrt(0.2)) / 3
        self.assertAlmostEqual(t["B_tot_se"][0], se, delta=1e-14)
        self.assertAlmostEqual(t["B_tot_half_width"][0], 2.95 * se, delta=1e-13)
        t = R.totals(np.zeros((2, 1)), np.array([[0.5], [0.3]]), ["P", "P"])
        self.assertEqual((t["B_tot_raw"][0], t["B_tot"][0]), (0.0, 0.0))
        self.assertAlmostEqual(t["B_tot_se"][0], math.sqrt(0.4), delta=1e-14)

    def test_what_is_printed_without_a_rule(self):
        z = partb()
        z["negative_wt"][NAMES.index("LowQ2_1")] = 4
        z["variance_fallback"][NAMES.index("HighQ2_1")] = 2
        b = R.part_b(z, DECLARATION)
        v = {x["variation"]: x for x in b["variations"]}
        self.assertEqual(list(v), NAMES)
        self.assertEqual(v[NAMES[ZERO[0]]]["error_over_shift"], [None] * 16)
        self.assertEqual(v["LowQ2_1"]["error_over_shift"], z["error_over_shift"][NAMES.index("LowQ2_1")].tolist())
        self.assertEqual((v["LowQ2_1"]["negative_wt"], v["HighQ2_1"]["variance_fallback"], v["HighQ2_1"]["negative_wt"]), (4, 2, 0))
        self.assertEqual(b["zero_parameters"], ["EtaNCEL", "MaNCEL", "NormDISCC", "NormNCRES"])

    def test_the_arrays_are_those_of_the_docstring(self):
        """met_read's table against met_partb's text."""
        found = re.findall(r"(?m)^(\w+) +\(([0-9, ]*)\) +(str|int64|float64)\b", B.__doc__)
        want = {n: ({"str": "U", "int64": "i", "float64": "f"}[t], tuple(int(x) for x in s.replace(" ", "").split(",") if x))
                for n, s, t in found}
        self.assertEqual(len(want), 36)
        self.assertEqual(R.PARTB_ARRAYS, want)


# ============================================================================================ the code itself
class Code(unittest.TestCase):
    def test_no_number_or_file_of_the_uncertainties_is_in_the_code(self):
        """(m): every decimal number in the code is one of the rules', and the only digest is the pinned one."""
        text = (HERE / "met_read.py").read_text()
        numbers = {n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and isinstance(n.value, float)}
        self.assertEqual(numbers, {0.0, 0.5, 1.0, 2.24, 2.365, 2.95, 1e-8, 1e-3, 1.2e-7, 1e-6, 1e-4, 1e-12})
        text_numbers = {float(x) for x in re.findall(r"(?<![\w.<>])\d*\.\d+(?![\w.])|(?<![\w.])\d[\d.]*e-?\d+(?!\w)", text)}
        self.assertEqual(text_numbers - numbers, {139.57, 1e-10})  # in strings and comments too
        self.assertNotIn("f0b", text.lower())  # no path to the file, not even its name
        self.assertEqual(re.findall(r"[0-9a-f]{40,}", text), ["b9db935a3187646ba2accaf3865cf4aa26ad72676063c58e7f5e6220224ef17b"])
        old = [e[k] for e in M.P.SOURCES for k in ("src", "sha256")]
        self.assertEqual([x for x in old if x in text], [])

    def test_only_the_allowed_parts_of_met_partb_are_used(self):
        used = set(re.findall(r"\bB\.(\w+)", (HERE / "met_read.py").read_text()))
        self.assertEqual({u for u in used if u != u.upper()}, {"bank_pins", "parameter"})


# ============================================================================================ end to end
BASE: dict = {}


def base():
    """The 89 made-up products and the result of one whole read of them, made once."""
    if not BASE:
        with mock.patch.object(TP, "reported_cells", two_per_cell):
            deploy, out, said = TP.full_run()
        assert not [s for s in said if s[0]]
        BASE.update(M=deploy.M, out=out, deploy=deploy.deploy, controls=deploy.M.controls(out, "main"))
        digests = {str(f.relative_to(out)): deploy.M.sha256_path(f) for f in (out / "runs").rglob("*.npz")}
        BASE["q"], BASE["jobs"] = R.read_products(out, digests, deploy.M)
    return BASE


class Case:
    """A run folder of links to the made-up products, with receipts, a Part B product and an uncertainty file."""

    def __init__(self, root: Path):
        self.M, self.run, self.out, self.unc = base()["M"], root / "run", root / "result", root / "unc.json"
        self.root = root
        for t in self.M.all_tasks():
            f = self.M.product_path(self.run / "runs", *t)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.symlink_to(self.M.product_path(BASE["out"] / "runs", *t))
        (self.run / "partb").mkdir()
        for job, n in (("dry", 8), ("main", 81), ("partb", 1)):
            (self.run / f"log-{job}").mkdir()
            self.done(job, tasks=n, ended=n)
            if job != "partb":
                shutil.copyfile(BASE["out"] / f"controls-{job}.json", self.run / f"log-{job}/controls.json")
        self.z = partb(code_root=BASE["deploy"])
        self.uncertainty = {"cells": CELLS, "relative_sigma": {"C_total": SIGMA.tolist()}}
        self.sums()
        self.save()

    def done(self, job, **change):
        rec = {"mode": job, "tasks": 0, "ended": 0, "rc": 0, "job": {"dry": "101", "main": "102", "partb": "103"}[job],
               "declaration_sha256": self.M.DECLARATION_SHA256}
        f = self.run / f"log-{job}/DONE"
        if f.exists():
            rec = json.loads(f.read_text())
        f.write_text(json.dumps({**rec, **change}) + "\n")

    def sums(self):
        for job, tasks in (("dry", self.M.job_tasks("dry")), ("main", self.M.all_tasks())):
            names = sorted(str(self.M.product_path(Path("runs"), *t)) for t in tasks)
            text = "".join(f"{self.M.sha256_path(self.run / n)}  {n}\n" for n in names)
            (self.run / f"log-{job}/SHA256SUMS").write_text(text)

    def save(self):
        """Part B's product with its list, and the uncertainty file."""
        f = self.run / "partb/met_partb.npz"
        np.savez(f, **self.z)
        (self.run / "log-partb/SHA256SUMS").write_text(f"{self.M.sha256_path(f)}  partb/met_partb.npz\n")
        self.unc.write_text(json.dumps(self.uncertainty))

    def product(self, task, change=None, meta_change=None):
        """Changes one product and lists its new digest."""
        f = self.M.product_path(self.run / "runs", *task)
        p, meta = self.M.load_product(f)
        if change:
            change(p)
        if meta_change:
            meta_change(meta)
        f.unlink()
        np.savez(f, **p, meta=json.dumps(meta))
        self.sums()

    def main(self, quick=True, pin=True):
        """(exit code, standard output, standard error). ``quick`` answers the two slow steps, the controls and the
        products' arithmetic, with what they gave for the unchanged products; "controls" answers the first only."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as st:
            if pin:
                sha = hashlib.sha256(self.unc.read_bytes()).hexdigest()
                st.enter_context(mock.patch.object(R, "UNCERTAINTY_SHA256", sha))
            if quick:
                st.enter_context(mock.patch.object(self.M, "controls", lambda *a: copy.deepcopy(BASE["controls"])))
            if quick is True:
                st.enter_context(mock.patch.object(R, "read_products", lambda *a: (BASE["q"], BASE["jobs"])))
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = R.main(["--run-dir", str(self.run), "--uncertainty", str(self.unc), "--out", str(self.out)], self.M)
        return rc, out.getvalue(), err.getvalue()

    def result(self, **kw):
        """The two files of a run that must succeed."""
        rc, out, err = self.main(**kw)
        assert (rc, err) == (0, ""), err
        got = json.loads((self.out / "readout.json").read_text())
        assert out == f"{self.out}\n{got['part_a']['verdict']}\n{got['part_b']['verdict']}\n", out  # (l): and nothing else
        assert sorted(p.name for p in self.root.iterdir()) == ["result", "run", "unc.json"]
        text = (self.out / "readout.txt").read_text()
        shutil.rmtree(self.out)
        return got, text


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.c = Case(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def refused(self, why, file, **kw):
        """(i), (l): exit code 2, nothing written, one line with the check and the file, and no result in it."""
        before = sorted(self.root.rglob("*"))
        rc, out, err = self.c.main(**kw)
        self.assertEqual((rc, out), (2, ""), err)
        self.assertEqual(sorted(self.root.rglob("*")), before)
        self.assertRegex(err, r"\Arefusing: [^\n]+\n\Z")
        self.assertIn(why, err)
        self.assertIn(file, err)
        self.assertNotRegex(err, r"\d\.\d|\de[-+]\d|\bnan\b|\binf\b|unexpected")
        for word in ("works", "doesn't", "can't tell", "no reading"):
            self.assertNotIn(word, err)

    def fresh(self):
        self.tearDown()
        self.setUp()

    # -- whole reads -----------------------------------------------------------------------------------------------
    def test_a_whole_read(self):
        """Nothing replaced. Every reading is compared with a loop over single fine cells, from the files."""
        got, text = self.c.result(quick=False)
        by = {(r["arm"], r["truth"], r["cell"]): r for r in got["part_a"]["readings"] + got["part_a"]["nominal_control"]["readings"]}
        self.assertEqual(len(by), 144)
        for arm, truth in [(a, t) for a in ("OD", "B0") for t in TRUTHS] + [("B0", "nominal")]:
            xs, shares = [], []
            for seed in SEEDS:
                p, _ = M.load_product(M.product_path(BASE["out"] / "runs", arm, truth, seed))
                err, thin, true = np.zeros(16), np.zeros(16), np.zeros(16)
                for f in np.flatnonzero((FM >= 0) & (p["n_det"] + p["n_miss"] > 0)):
                    k = 1 / (p["completeness"][f] * p["flux"][f // (F // 14)])
                    wd, wm, td, tm = (float(p[x][f]) for x in ("wt_det", "wt_miss", "wtr_det", "wtr_miss"))
                    gd, gm = float(p["wtpull_det"][4, f]), float(p["wtpull_miss"][4, f])
                    true[FM[f]] += k * (td + tm)
                    if p["n_det"][f] < 20:
                        thin[FM[f]] += k * tm
                    if arm == "OD":
                        err[FM[f]] += k * (gm - tm)
                    elif p["n_det"][f] >= 20 and wm:
                        err[FM[f]] += k * wm * ((gm / wm - gd / wd) - (tm / wm - td / wd))
                xs.append(100 * err / true)
                shares.append(100 * thin / true)
            for c, cell in enumerate(CELLS):
                r, x = by[arm, truth, cell], [v[c] for v in xs]
                mean = sum(x) / 8
                s = math.sqrt(sum((v - mean) ** 2 for v in x) / 7)
                self.assertAlmostEqual(r["x"], mean, delta=1e-9)
                self.assertAlmostEqual(r["s"], s, delta=1e-9)
                self.assertAlmostEqual(r["h"], 2.24 * s, delta=1e-9)
                self.assertAlmostEqual(r["share"], max(v[c] for v in shares), delta=1e-9)
                self.assertAlmostEqual(r["size_over_uncertainty_135MeV"], abs(mean) / (100 * SIGMA[c]), delta=1e-9)
        self.assertGreater(max(r["share"] for r in by.values()), 0)
        pr = got["provenance"]
        self.assertEqual(pr["met_read_sha256"], hashlib.sha256((HERE / "met_read.py").read_bytes()).hexdigest())
        self.assertEqual((pr["declaration_sha256"], pr["jobs"]), (M.DECLARATION_SHA256, {"dry": "101", "main": "102", "partb": "103"}))
        self.assertEqual(pr["product_jobs"], {"dry": ["None"], "main": ["None"]})  # the made-up run was no Slurm job
        self.assertEqual(pr["partb_sha256"], M.sha256_path(self.c.run / "partb/met_partb.npz"))
        self.assertEqual(pr["uncertainty_sha256"], M.sha256_path(self.c.unc))
        self.assertEqual(pr["product_sha256"], {str(f.relative_to(self.c.run)): M.sha256_path(f)
                                                for f in (self.c.run / "runs").rglob("*.npz")})
        self.assertEqual(len(pr["product_sha256"]), 89)
        for sha in [*pr["product_sha256"].values(), pr["partb_sha256"], pr["uncertainty_sha256"], pr["met_read_sha256"]]:
            self.assertIn(sha, text)
        self.assertIn("\nThis GiBUU truth is not the note's.\n", text)
        self.assertNotRegex(text, r"\d[eE]-\d\d")  # a cross section in cm^2 per nucleon would need an exponent

    def test_a_fault_in_two_products_is_read_in_its_cells(self):
        """(d), (e) through the files, with the controls run again: B0 in R05 and OD in R10, one split of eight each, so
        the means rise by 2 / 8. Tier 3's sixteen cells are changed with them, as a real weight would."""
        def fault(cell):
            def change(p):
                raise_missed(p, cell, 2.0, i=4)
                pull, miss = (MA.to_cells(p, x) for x in (p["wtpull_det"][4] + p["wtpull_miss"][4], p["wtpull_miss"][4]))
                p["X16_pull"][4], p["miss_share16"][4] = pull, miss / pull
            return change
        before, _ = self.c.result()
        self.c.product(("B0", "nuwro", 994003), fault(5))
        self.c.product(("OD", "genie_mec", 994006), fault(10), lambda m: m.update(slurm_job="102"))
        self.c.product(("B0u", "gibuu", 991000), None, lambda m: m.update(slurm_job="77"))
        after, text = self.c.result(quick=False)
        self.assertEqual(after["provenance"]["product_jobs"], {"dry": ["77", "None"], "main": ["102", "None"]})
        self.assertIn("\njob number in the dry job's products: 77, None\njob number in the main job's products: 102, None\n", text)
        moved = {}
        for a, b in zip(after["part_a"]["readings"], before["part_a"]["readings"]):
            if abs(a["x"] - b["x"]) > 1e-9:
                moved[a["arm"], a["truth"], a["cell"]] = a["x"] - b["x"]
        self.assertEqual(set(moved), {("B0", "nuwro", "R05"), ("OD", "genie_mec", "R10")})
        for v in moved.values():
            self.assertAlmostEqual(v, 0.25, delta=1e-9)

    def written(self, q, z=None):
        """The two files for made-up Part A numbers."""
        with mock.patch.dict(BASE, q=q):
            if z:
                self.c.z = z
                self.c.save()
            return self.c.result()

    def test_the_text_says_what_the_json_says(self):
        """(d): both files, every reading and every table, in the right cell."""
        q = results()
        for i, v in enumerate(q.values()):  # every number of the tables is another one
            for k in ("inherited", "unsupported", "supported", "push", "share"):
                v[k] = v[k] + 0.001 * i + 0.01 * np.arange(16)
        plant(q, "OD", "q3", "whole", "R13", 2.0, 0.1)
        plant(q, "B0", "gibuu", "transfer", "R04", -3.0, 0.1)
        z = partb(big=(("R12", 3.0, 0.001),), code_root=BASE["deploy"])
        z["negative_wt"][NAMES.index("LowQ2_1")] = 4
        got, text = self.written(q, z)
        self.assertEqual((got["part_a"]["verdict"], got["part_b"]["verdict"]), ("doesn't", "doesn't"))
        a, b = got["part_a"], got["part_b"]
        lines = text.splitlines()
        cols = [ln.split() for ln in lines]
        for r in a["readings"] + a["nominal_control"]["readings"]:
            row = next(ln for ln in lines if ln.split()[:4] == [r["arm"], r["quantity"], r["truth"], r["cell"]])
            nums = [r[k] for k in ("x", "s", "h", "share")]
            tail = [r["size_over_uncertainty_135MeV"], *(r[k] for k in ("supported_mean", "supported_sd", "unsupported_mean",
                                                                      "unsupported_sd") if k in r)]
            self.assertEqual(" ".join(row.split()[4:]), " ".join([*(f"{x:.4f}" for x in nums), r["verdict"], *(f"{x:.4f}" for x in tail)]))
        at = lines.index("PART B")
        for r in b["readings"]:
            row = next(c for c in cols[at:] if c[:1] == [r["cell"]])
            self.assertEqual(" ".join(row), " ".join([r["cell"], *(f"{r[k]:.4f}" for k in ("b", "h", "share")), r["verdict"], f"{r['b_raw']:.4f}"]))
        heads = [c for c in cols if c[-16:] == CELLS]
        self.assertEqual(len(heads), 4)
        for r in a["by_iteration"]:
            name = [r["arm"], r["truth"], r["quantity"], "iteration", str(r["iteration"])]
            rows = [c[5:] for c in cols if c[:5] == name]
            want = [[("mean" if r["splits"] > 1 else "value"), *(f"{x:.4f}" for x in r["mean"])]]
            want += [["sd", *(f"{x:.4f}" for x in r["sd"])]] if r["sd"] else []
            want += [["/unc", *(f"{x:.4f}" for x in r["size_over_uncertainty_135MeV"])]]
            self.assertEqual(rows, want)
        for r in a["push_context"]:
            rows = [c[3:] for c in cols if c[:2] == [r["arm"], r["truth"]] and c[2:3] in (["mean"], ["value"])]
            self.assertIn([f"{x:.4f}" for x in r["mean"]], rows)
        self.assertIn(["CA", "gibuu", "mean", *(f"{x:.4f}" for x in a["ca_left_to_regressor"]["mean"])], cols)
        for v in b["variations"]:
            self.assertIn([v["variation"], *("null" if x is None else f"{x:.4f}" for x in v["error_over_shift"])], cols)
        self.assertEqual(sum("135 MeV (no rule)" in ln for ln in lines), 3)
        for phrase in ("Zero by construction: EtaNCEL, MaNCEL, NormDISCC, NormNCRES", "LowQ2_1: negative_wt 4",
                       f"Declaration, section 5: {a['declaration_row']}", f"Declaration, section 5: {b['declaration_row']}"):
            self.assertIn(phrase, lines)
        self.assertIn("a better transfer recovers most of it", lines)
        flat = " ".join(text.split())  # a sentence may run over two lines
        table = " " + " ".join(CELLS)
        for sentence in (
                " ".join(got["notes"]) + " Numbers here are rounded. The verdict words come from the full numbers in "
                "readout.json. ACCESS TIMES THAT MOVED",
                "No rule: CA, the missed weight left to the regressor inside the sixteen cells, percent, true weights" + table,
                "No rule: each variation's error over its shift (null: no shift). Where a shift is only rounding noise, this "
                "ratio means nothing." + table):
            self.assertEqual(flat.count(sentence), 1, sentence)
        self.assertEqual(sum(ln.startswith("Context, no rule") for ln in lines), 1)

    def test_the_two_verdicts_stay_apart(self):
        """(a): A works and B doesn't, and the other way round. No line or field has both."""
        fails = partb(big=(("R12", 3.0, 0.001),), code_root=BASE["deploy"])
        broken = results()
        plant(broken, "OD", "q3", "whole", "R00", 2.0, 0.1)
        nominal = results()
        plant(nominal, "B0", "nominal", "transfer", "R00", 2.0, 0.1)
        for q, z, a, b in ((results(), fails, "works", "doesn't"), (broken, partb(code_root=BASE["deploy"]), "doesn't", "works"),
                           (nominal, partb(code_root=BASE["deploy"]), "no reading", "works")):
            got, text = self.written(q, z)
            self.assertEqual((got["part_a"]["verdict"], got["part_b"]["verdict"]), (a, b))
            self.assertEqual(set(got), {"schema", "notes", "atime_moved", "provenance", "part_a", "part_b"})
            self.assertEqual([ln for ln in text.splitlines() if ln.startswith("Verdict")], [f"Verdict: {a}", f"Verdict: {b}"])
            self.assertEqual("no reading: the nominal control failed" in text.splitlines(), a == "no reading")

    def test_every_field_is_explained_at_the_top(self):
        def keys(x, own=True):
            if isinstance(x, dict):
                for k, v in x.items():
                    if own:
                        yield k
                    yield from keys(v, k != "product_sha256")
            elif isinstance(x, list):
                for v in x:
                    yield from keys(v)
        got, _ = self.c.result()
        for k in sorted(set(keys(got))):
            self.assertRegex(R.__doc__.split("readout.json. ")[1], rf"\b{k}\b", k)

    def test_the_access_times_that_moved(self):
        """(j): reported near the top, never a refusal."""
        _, text = self.c.result()
        self.assertRegex(text, r"ACCESS TIMES THAT MOVED[^\n]*\nnone\n")
        moved = [{"path": "/x/bank_v2/A_0_wt.npy", "before": 1766000000000000001, "after": 1766000000000000002},
                 {"path": "/x/of_inputs.npz", "before": 1766000000000000003, "after": 1766000000000000004}]
        self.c.z["atime_moved"] = np.array(json.dumps(moved))
        self.c.save()
        got, text = self.c.result()
        self.assertEqual(got["atime_moved"], moved)
        lines = text.splitlines()
        at = next(i for i, ln in enumerate(lines) if ln.startswith("ACCESS TIMES THAT MOVED"))
        self.assertLess(at, 8)
        for e, ln in zip(moved, lines[at + 1:]):
            for v in e.values():
                self.assertIn(str(v), ln)
        self.assertEqual(lines[at + 3], "")
        for bad in ("", "{}", "null", "[1]", '["x"]', '[{"path": "x", "before": 1}]', '[{"path": 3, "before": 1, "after": 2}]',
                    '[{"path": "x", "before": 1.5, "after": 2}]', '[{"path": "x", "before": 1, "after": true}]',
                    '[{"path": "x", "before": 1, "after": 2, "more": 3}]', '[{"path": "x", "before": "1", "after": 2}]'):
            self.c.z["atime_moved"] = np.array(bad)
            self.c.save()
            self.refused("atime_moved is not a list", "met_partb.npz")
        del self.c.z["atime_moved"]
        self.c.save()
        self.refused("atime_moved is missing", "met_partb.npz")

    # -- the uncertainty file --------------------------------------------------------------------------------------
    def test_the_uncertainty_file(self):
        """(m), (d): only its two entries are read, and it has to be the pinned file."""
        self.assertEqual(R.UNCERTAINTY_SHA256, "b9db935a3187646ba2accaf3865cf4aa26ad72676063c58e7f5e6220224ef17b")
        self.refused("not the pinned one", "unc.json", pin=False)
        got, text = self.c.result()
        good = copy.deepcopy(self.c.uncertainty)
        self.c.uncertainty = {"verdict": 98765.4321, "cells": CELLS, "x": [None, float("nan")],
                              "relative_sigma": {"C_stat": "98765.4321", "C_total": SIGMA.tolist(), "z": {}}}
        self.c.save()
        odd, odd_text = self.c.result()
        self.assertNotIn("98765.4321", odd_text + json.dumps(odd))
        sha = [x["provenance"].pop("uncertainty_sha256") for x in (got, odd)]
        self.assertEqual(got, odd)
        self.assertEqual(text.replace(sha[0], ""), odd_text.replace(sha[1], ""))
        self.c.uncertainty = copy.deepcopy(good)  # one cell's number doubled halves that cell's column only
        self.c.uncertainty["relative_sigma"]["C_total"][6] *= 2
        self.c.save()
        twice, _ = self.c.result()
        for a, b in zip(twice["part_a"]["readings"], got["part_a"]["readings"]):
            f = 0.5 if a["cell"] == "R06" else 1
            self.assertAlmostEqual(a["size_over_uncertainty_135MeV"], f * b["size_over_uncertainty_135MeV"], delta=1e-12)
        swapped = CELLS[:3] + [CELLS[4], CELLS[3]] + CELLS[5:]
        for change, why in (({"cells": swapped}, "not R00 to R15"), ({"cells": CELLS[:15]}, "not R00 to R15"),
                            ({"cells": None}, "not R00 to R15"), ({"relative_sigma": {}}, "lacks its two entries"),
                            *(({"relative_sigma": {"C_total": [x, *SIGMA[1:]]}}, w) for x, w in (
                                (float("nan"), "not finite"), (float("inf"), "not finite"), (0.0, "not positive"),
                                ("0.1", "not sixteen numbers"))),
                            ({"relative_sigma": {"C_total": SIGMA[:15].tolist()}}, "not sixteen numbers")):
            self.c.uncertainty = {**good, **change}
            self.c.save()
            self.refused(why, "unc.json")
        self.c.unc.write_text("{")
        self.refused("lacks its two entries", "unc.json")

    # -- the refusals of Part 3 ------------------------------------------------------------------------------------
    def test_an_existing_output(self):
        """1."""
        for make in (lambda: self.c.out.mkdir(), lambda: self.c.out.write_text("x"), lambda: self.c.out.symlink_to("nowhere")):
            make()
            with mock.patch.object(R, "read", side_effect=AssertionError("nothing may be read")):
                self.refused("--out exists", str(self.c.out))
            self.c.out.rmdir() if self.c.out.is_dir() else self.c.out.unlink()
        real = R.as_text
        with mock.patch.object(R, "as_text", lambda r: self.c.out.mkdir() or real(r)):  # made by another run meanwhile
            rc, out, err = self.c.main()
        self.assertEqual((rc, out, err), (2, "", f"refusing: --out exists: {self.c.out}\n"))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["result", "run", "unc.json"])
        self.c.out.rmdir()  # still empty
        self.c.main()
        first = {p.name: p.read_bytes() for p in self.c.out.iterdir()}
        self.assertEqual(set(first), {"readout.json", "readout.txt"})
        self.refused("--out exists", str(self.c.out))
        self.assertEqual({p.name: p.read_bytes() for p in self.c.out.iterdir()}, first)
        self.c.out = self.root / "no" / "result"
        self.refused("no parent folder", str(self.c.out))

    def test_a_job_that_is_not_finished(self):
        """2."""
        for job in ("dry", "main", "partb"):
            f = self.c.run / f"log-{job}/DONE"
            keep = f.read_text()
            f.unlink()
            self.refused("can't be read", f"log-{job}/DONE")
            n = float(json.loads(keep)["tasks"])
            for change in ({"mode": "x"}, {"rc": 1}, {"tasks": 3}, {"ended": 0}, {"declaration_sha256": "0" * 64},
                           {"rc": False}, {"tasks": n}, {"ended": n}):  # equal in Python, but not what the job writes
                f.write_text(json.dumps({**json.loads(keep), **change}))
                self.refused("not a finished job's", f"log-{job}/DONE")
            f.write_text(json.dumps({**json.loads(keep), "job": ""}))
            self.refused("no job number", f"log-{job}/DONE")
            f.write_text("")
            self.refused("not a JSON object", f"log-{job}/DONE")
            f.write_text(keep)
            for bad in ("STOP", "FAILED"):
                (f.parent / bad).touch()
                self.refused("stopped or failed", f"log-{job}/{bad}")
                (f.parent / bad).unlink()

    def test_the_files(self):
        """3: 88 products, or a file too many."""
        f = self.c.M.product_path(self.c.run / "runs", "OD", "q3", 994002)
        f.rename(self.root / "away")
        self.refused("a product is missing", f.name)
        (self.root / "away").rename(f)
        for extra in ("runs/B0/gibuu/met_B0_gibuu_s994008.npz", "runs/.hidden", "partb/other.npz"):
            (self.c.run / extra).touch()
            self.refused("a file too many", extra)
            (self.c.run / extra).unlink()
        (self.c.run / "partb/met_partb.npz").unlink()
        self.refused("a product is missing", "partb/met_partb.npz")

    def test_the_lists(self):
        """4: a wrong digest, a missing or extra line, and lists that disagree."""
        for job, name in (("dry", "met_CA_gibuu_s991000"), ("main", "met_MO_q3_s991000"), ("partb", "met_partb")):
            f = self.c.run / f"log-{job}/SHA256SUMS"
            keep = f.read_text()
            line = next(ln for ln in keep.splitlines(True) if name in ln)
            f.write_text(keep.replace(line, "0" * 64 + line[64:]))
            self.refused("lists disagree" if job == "dry" else "not the one its job listed", name)
            for bad in (keep.replace(line, ""), keep + line, keep + f"{'0' * 64}  runs/x.npz\n"):
                f.write_text(bad)
                self.refused("does not name the job's products", f"log-{job}/SHA256SUMS")
            f.write_text(keep + "x\n")
            self.refused("not a sha256 and a path", f"log-{job}/SHA256SUMS")
            f.unlink()
            self.refused("can't be read", f"log-{job}/SHA256SUMS")
            f.write_text(keep)
        f = self.c.M.product_path(self.c.run / "runs", "B0", "nuwro", 994002)  # the file, and not its line
        text = f.read_bytes()
        f.unlink()
        f.write_bytes(text + b"x")
        self.refused("not the one its job listed", f.name)

    def test_a_file_that_changes_after_the_lists_were_checked(self):
        """4: the digest in the result is that of the bytes that were read. Both replacements pass every other check."""
        def then(name, change):
            real = getattr(R, name)

            def do(*a):
                out = real(*a)
                change()
                return out
            return mock.patch.object(R, name, do)

        def other_partb():
            np.savez(self.c.run / "partb/met_partb.npz", **partb(big=(("R04", 3.0, 0.001),), code_root=BASE["deploy"]))
        with then("check_files", other_partb):
            self.refused("not the one its job listed", "met_partb.npz")
        self.fresh()
        task = ("B0", "gibuu", 991000)
        f = self.c.M.product_path(self.c.run / "runs", *task)

        def other_product():
            p, meta = self.c.M.load_product(f)
            f.unlink()
            np.savez(f, **p, meta=json.dumps(meta))
        with then("check_controls", other_product):
            self.refused("not the one its job listed", f.name, quick="controls")

    def test_a_product_that_cannot_be_opened(self):
        """The refusal names the file, also where the system and not a check says no."""
        f = self.c.M.product_path(self.c.run / "runs", "OD", "nuwro", 994002)
        f.unlink()
        f.symlink_to(f.name)  # a link to itself
        self.refused("OSError", f.name)

    def test_the_jobs_own_controls(self):
        """5: a control that the job's record says failed, for each job and control."""
        for job in ("dry", "main"):
            f = self.c.run / f"log-{job}/controls.json"
            keep = f.read_text()
            for name in M.CONTROLS:
                for bad in (False, "true", None):
                    r = json.loads(keep)
                    r["controls"][name]["pass"] = bad
                    f.write_text(json.dumps(r))
                    self.refused(f"a control did not pass ['{name}']", f"log-{job}/controls.json")
            for change in ({"pass": False}, {"controls": {}}, {"job": "x"}, {"tasks": 7}, {"declaration_sha256": "x"}):
                f.write_text(json.dumps({**json.loads(keep), **change}))
                self.refused("control", f"log-{job}/controls.json")
            f.write_text(keep)

    def test_the_controls_run_again(self):
        """5: only this program's own run of the controls finds these. They run on the 89 files each time."""
        def move(p):  # from detected to missed events: their sum stays
            f = np.flatnonzero((FM >= 0) & (p["wtpull_det"][2] > 0))[0]
            by = 1e-3 * p["wtpull_det"][2, f]
            p["wtpull_det"][2, f] -= by
            p["wtpull_miss"][2, f] += by
        self.c.product(("B0", "gibuu", 994001), move)
        self.refused("run again, did not pass ['sums']", "met_B0_gibuu_s994001", quick=False)
        self.fresh()
        self.c.product(("MO", "q3", 991000), None,  # a product from another version of the programs
                       lambda m: m["met"]["code_sha256"].update({"nd-unfolding/missed_event/met_arms.py": "0" * 64}))
        self.refused("run again, did not pass ['MO-OP', 'product', 'same-truth', 'sums']", "met_MO_q3_s991000", quick=False)

    def test_a_checkout_with_another_file(self):
        """5: controls() compares a product with the pins; the files behind the pins are compared here."""
        f = BASE["deploy"] / "nd-unfolding/tier3/t3p_arms.py"
        keep = f.read_bytes()
        try:
            f.write_bytes(keep + b"\n")
            self.refused("C-PINS", "t3p_arms.py")
        finally:
            f.write_bytes(keep)
        other = self.root / "DECLARATION.md"
        other.write_text(DECLARATION + "\n")
        with mock.patch.object(R, "DECLARATION", other):
            self.refused("not the bound declaration", "DECLARATION.md")
            other.write_bytes(DECLARATION.encode().replace(b"\n", b"\r\n"))  # the bytes count, not the text
            self.refused("not the bound declaration", "DECLARATION.md")

    def test_a_product_with_two_cells_swapped(self):
        """6, (d): Tier 3's sixteen numbers are swapped with them, so that the controls still pass."""
        def swap(p):
            fm = p["cell_of_fine"].copy()
            p["cell_of_fine"][fm == 3], p["cell_of_fine"][fm == 8] = 8, 3
            for k in ("X16_pull", "X16_push", "miss_share16"):
                p[k][:, [3, 8]] = p[k][:, [8, 3]]
        self.c.product(("B0", "gibuu", 991000), swap)
        self.assertTrue(self.c.M.controls(self.c.run, "main")["pass"])
        self.refused("not the study's cell map", "met_B0_gibuu_s991000", quick="controls")

    def test_a_products_numbers(self):
        """11, 12 and 13. The controls run on the changed files and pass: no other product shares a nominal one's truth. Only
        for NaN and infinity, which they find first, their answer is replaced by the unchanged products'."""
        task = ("B0", "nominal", 991000)

        def at(k, value, where):
            def change(p):
                f = np.flatnonzero((FM >= 0) & (p["n_det"] >= 20))[0]
                p[k][{"fine": f, "last": (4, f)}[where]] = value
            return change

        def no_missed(p):  # no missed events by weight, but a pull weight: whole isn't 0 and the parts are
            f = np.flatnonzero((FM >= 0) & (p["n_det"] >= 20))[0]
            p["wt_miss"][f] = p["wtr_miss"][f] = 0

        def empty(p):
            for k in ("wtr_det", "wtr_miss"):
                p[k][FM == 5] = 0
        for change, why, quick in (
                (at("wtpull_miss", np.nan, "last"), "not finite", "controls"), (at("wtpull_det", np.inf, "last"), "not finite", "controls"),
                (at("wtpull_miss", np.nan, "last"), "did not pass", False), (at("wt_det", 0.0, "fine"), "no positive sum of w_truth", False),
                (at("wtr_det", 1e305, "fine"), "not finite: a cell's true cross section", False),
                (empty, "true cross section is not positive", False), (no_missed, "closure", False)):
            self.c.product(task, change)
            self.refused(why, "met_B0_nominal_s991000", quick=quick)
            self.fresh()

    def bad_partb(self, why, **change):
        keep = self.c.z
        self.c.z = {k: v for k, v in {**keep, **change}.items() if v is not None}
        self.c.save()
        self.refused(why, "met_partb.npz")
        self.c.z = keep

    def test_part_bs_record(self):
        """7."""
        z = self.c.z
        self.bad_partb("the schema", schema=np.array("met-partb/1"))
        self.bad_partb("another declaration", declaration_sha256=np.array("0" * 64))
        self.bad_partb("not the documented ones", noise=None)
        self.bad_partb("not the documented ones", more=np.zeros(3))
        self.bad_partb("another type or shape", B_u=z["B_u"].astype(np.float32))
        self.bad_partb("another type or shape", shift=z["shift"].T)
        self.bad_partb("another type or shape", mc_rows=np.array(1.0))
        self.bad_partb("another type or shape", variations=z["variations"].astype("S"))
        code, inputs = (json.loads(str(z[k])) for k in ("code_sha256", "input_sha256"))
        self.assertEqual((len(code), len(inputs)), (12, 4))
        for key, rec in (("code_sha256", code), ("input_sha256", inputs)):
            for name in rec:
                self.bad_partb(key, **{key: np.array(json.dumps({**rec, name: "0" * 64}))})
                self.bad_partb(key, **{key: np.array(json.dumps({k: v for k, v in rec.items() if k != name}))})
            self.bad_partb(key, **{key: np.array(json.dumps({**rec, "x": "0" * 64}))})
            self.bad_partb(key, **{key: np.array("x")})
        f = self.c.run / "partb/met_partb.npz"
        f.write_bytes(b"x")
        (self.c.run / "log-partb/SHA256SUMS").write_text(f"{M.sha256_path(f)}  partb/met_partb.npz\n")
        self.refused("can't be read", "met_partb.npz")

    def test_part_bs_variations(self):
        """8."""
        z = self.c.z
        rows = [k for k, v in z.items() if v.shape[:1] == (67,)]
        self.bad_partb("another type or shape", **{k: z[k][:66] for k in rows})
        self.bad_partb("another type or shape", **{k: np.concatenate([z[k], z[k][-1:]]) for k in rows})
        i = NAMES.index("LowQ2_1")
        for old, new in ((i, "LowQ3_1"), (i, "LowQ2_7"), (0, "0" + NAMES[0])):
            v, p = z["variations"].tolist(), z["parameters"].tolist()
            v[old], p[old] = new, new.rsplit("_", 1)[0]
            self.bad_partb("not the 67", variations=np.array(v), parameters=np.array(p))
        turned = np.r_[1, 0, 2:67]
        self.bad_partb("not the 67", **{k: z[k][turned] for k in rows})
        p = z["parameters"].tolist()
        p[i] = p[0]
        self.bad_partb("parameter labels", parameters=np.array(p))

    def test_part_bs_controls(self):
        """9, from both sides of each limit."""
        limits = {"completeness_max": 1e-3, "proxy_weight_max": 1.2e-7, "proxy_fine_max": 1e-3, "proxy_total_deviation": 1e-6}
        for k, most in limits.items():
            self.bad_partb(k, **{k: np.array(np.nextafter(most, 1))})
        self.bad_partb("zero_control_max", zero_control_max=np.array(1e-4))
        self.c.z.update({k: np.array(v) for k, v in limits.items()}, zero_control_max=np.array(np.nextafter(1e-4, 0)))
        self.c.save()
        self.c.result()
        for k in ("B_u", "var_B_u"):
            for i in ZERO:
                x = self.c.z[k].copy()
                x[i, 4] = 1e-30  # too small for any total to show it
                self.bad_partb("a zero variation is not zero", **{k: x})
        self.bad_partb("not the declared ones", zero_parameters=np.array(["EtaNCEL", "MaNCEL", "NormDISCC", "LowQ2"]))
        self.bad_partb("not the declared ones", zero_variations=np.array(NAMES[:8]))

    def test_part_bs_totals(self):
        """10, (k): off by 1e-9 is refused, by 1e-13 isn't."""
        for k in R.TOTALS:
            x = self.c.z[k].copy()
            x[7] += 1e-9
            self.bad_partb(f"the stored {k}", **{k: x})
        for k in R.TOTALS:
            self.c.z[k] = self.c.z[k] + 1e-13
        self.c.save()
        self.c.result()
        x = self.c.z["B_u"].copy()
        x[NAMES.index("LowQ2_1"), 3] *= 1.01
        self.bad_partb("the stored B_tot_raw", B_u=x)

    def test_part_bs_numbers(self):
        """11, in each decimal array; error_over_shift may be NaN exactly where the shift is 0."""
        z = self.c.z
        for k in [k for k, v in z.items() if v.dtype.kind == "f"]:
            for bad in (np.nan, np.inf):
                x = z[k].copy()
                x.reshape(-1)[-1] = bad
                self.bad_partb("not finite", **{k: x})
        x = z["error_over_shift"].copy()
        x[ZERO[0], 2] = 0.5
        self.bad_partb("not finite", error_over_shift=x)
        for by in (1 + 1e-9, -1):
            x = z["error_over_shift"].copy()
            x[NAMES.index("LowQ2_1"), 8] *= by
            self.bad_partb("not B_u / shift", error_over_shift=x)
        x = z["unsupported_missed_percent"].copy()
        x[3] = -2.0  # below the limit of 1, but no share
        self.bad_partb("is negative", unsupported_missed_percent=x)

    # -- what could still go wrong ---------------------------------------------------------------------------------
    def test_a_crash_shows_no_result_and_leaves_nothing(self):
        def broken(*a, **k):
            raise ValueError("x = 1.2345")
        for where, name in ((R, "part_a"), (R, "as_text"), (R.os, "rename")):
            with mock.patch.object(where, name, broken):
                rc, out, err = self.c.main()
            self.assertEqual((rc, out), (2, ""))
            self.assertRegex(err, r"\Arefusing: unexpected ValueError at test_met_read\.py, line \d+\n\Z")
            self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["run", "unc.json"])
        q = results()
        q["B0", "q3", SEEDS[0]]["inherited"][1, 1] = np.inf
        with mock.patch.dict(BASE, q=q):  # JSON without NaN or infinity
            rc, out, err = self.c.main()
        self.assertEqual((rc, out), (2, ""))
        self.assertRegex(err, r"\Arefusing: unexpected ValueError at encoder\.py, line \d+\n\Z")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["run", "unc.json"])


if __name__ == "__main__":
    unittest.main()
