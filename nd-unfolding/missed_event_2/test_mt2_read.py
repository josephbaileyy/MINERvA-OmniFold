"""Tests of the second missed-event test's final reader (mt2_read.py).

Run: python3 -B nd-unfolding/missed_event_2/test_mt2_read.py (no LightGBM, no ROOT, no cluster, no real product). Rules: numbers
typed here, with the answer known by hand. Reading: the 214 made-up products of test_mt2_probe.py's run, beside 21 that the
first test's program writes in the same made-up deploy.
"""
import contextlib
import copy
import io
import json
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
    sys.path.insert(1, str(HERE))
import test_mt2_probe as TP  # noqa: E402  (first: it puts the stand-ins in place)
import mt2_read as R  # noqa: E402

M, EIGHT, OLD, FOUR, SEEDS = TP.M, TP.EIGHT, TP.OLD, TP.FOUR, TP.B.SEEDS
UP8, UP4 = np.array([1, -1, 1, -1, 1, -1, 1, -1.0]), np.array([1, -1, 1, -1.0])
SD8, SD4 = np.sqrt(8 / 7), np.sqrt(4 / 3)  # their sample standard deviations


def flat(small=0.01):
    """Every product's numbers, all errors tiny."""
    q = {}
    for t in sorted(TP.DECLARED | {("B0", x, s) for x in ("q3", "nuwro") for s in FOUR} | {("OD", x, s) for x in OLD for s in FOUR}):
        q[t] = {k: np.full(16, small) for k in ("whole", "transfer", "inherited", "unsupported")} | {"share": np.zeros(16)}
    return q


def plant(q, arm, truth, what, cell, x, sd=0.0):
    seeds = [s for s in SEEDS if (arm, truth, s) in q]
    up, unit = (UP8, SD8) if len(seeds) == 8 else (UP4, SD4)
    for i, s in enumerate(seeds):
        q[arm, truth, s][what][cell] = x + sd * up[i] / unit


def set_all(q, arm, truths, x):
    """The whole error of an arm in all cells; ``x`` is a number or one for each of the four splits."""
    for t in truths:
        for i, s in enumerate(FOUR):
            q[arm, t, s]["whole"][:] = np.broadcast_to(x, 4)[i]


class Question1(unittest.TestCase):
    def one(self, q, blocked=()):
        return {r["truth"]: r for r in R.question_1(q, blocked)}

    def said(self, arm, truth, what, x, sd=0.0, share=0.0):
        q = flat()
        plant(q, arm, truth, what, 7, x, sd)
        for s in SEEDS:
            q[arm, truth, s]["share"][7] = share
        got = self.one(q)
        for (t, a) in ((t, a) for t in EIGHT for a in ("OD", "B0")):
            if (t, a) != (truth, arm):
                self.assertEqual((got[t][a]["outcome"], got[t][a]["cells"]), ("works", []))
        return got[truth][arm]["outcome"], got[truth][arm]["cells"]

    def test_the_three_outcomes(self):
        for arm, what in (("OD", "whole"), ("B0", "transfer")):
            for sign in (1, -1):
                self.assertEqual(self.said(arm, "W2", what, 0.99 * sign), ("works", []))
                self.assertEqual(self.said(arm, "W2", what, 1.01 * sign), ("doesn't work", ["R07"]))
                # the half-width is 2.51 spreads: 0.2 x 2.51 = 0.502
                self.assertEqual(self.said(arm, "nuwro_cv", what, 0.49 * sign, 0.2), ("works", []))
                self.assertEqual(self.said(arm, "nuwro_cv", what, 0.51 * sign, 0.2), ("can't tell", []))
                self.assertEqual(self.said(arm, "nuwro_cv", what, 1.49 * sign, 0.2), ("can't tell", []))
                self.assertEqual(self.said(arm, "nuwro_cv", what, 1.51 * sign, 0.2), ("doesn't work", ["R07"]))

    def test_one_clear_cell_decides_beside_an_open_one(self):
        q = flat()
        plant(q, "OD", "W1", "whole", 2, 1.0, 0.3)
        plant(q, "OD", "W1", "whole", 11, -3.0)
        plant(q, "OD", "W1", "whole", 14, 3.0)
        got = self.one(q)["W1"]["OD"]
        self.assertEqual((got["outcome"], got["cells"]), ("doesn't work", ["R11", "R14"]))
        self.assertEqual([x["cell"] for x in got["readings"] if x["verdict"] == "can't tell"], ["R02"])

    def test_the_share_in_poor_fine_cells_concerns_b0_only(self):
        self.assertEqual(self.said("B0", "W3", "transfer", 0.1, share=1.01), ("can't tell", []))
        self.assertEqual(self.said("B0", "W3", "transfer", 0.1, share=0.99), ("works", []))
        self.assertEqual(self.said("B0", "W3", "transfer", 1.6, share=1.01), ("doesn't work", ["R07"]))
        self.assertEqual(self.said("OD", "W3", "whole", 0.1, share=5.0), ("works", []))

    def test_the_other_quantity_of_an_arm_is_not_read(self):
        q = flat()
        for t in EIGHT:
            plant(q, "OD", t, "transfer", 3, 9.0)
            plant(q, "B0", t, "whole", 3, 9.0)
        self.assertEqual({r[a]["outcome"] for r in self.one(q).values() for a in ("OD", "B0")}, {"works"})

    def test_all_eight_splits_and_the_order(self):
        rows = R.question_1(flat(), ())
        self.assertEqual([r["truth"] for r in rows][:3], ["stage0c_gibuu", "W1", "W2"])
        self.assertEqual({r["truth"] for r in rows if r["scatter"]}, set(TP.FINE))
        self.assertEqual({r["truth"] for r in rows}, set(EIGHT))
        q = flat()
        q["OD", "W1", 994007]["whole"][0] += 8  # the last split alone: mean 1.01, wide error bar
        self.assertEqual(self.one(q)["W1"]["OD"]["outcome"], "can't tell")

    def test_a_blocked_arm_is_not_read(self):
        got = self.one(flat(), {"B0": ["sums"]})
        self.assertEqual({r["B0"]["outcome"] for r in got.values()}, {"no reading"})
        self.assertEqual({r["OD"]["outcome"] for r in got.values()}, {"works"})
        self.assertNotIn("readings", got["W1"]["B0"])


class Question2(unittest.TestCase):
    def two(self, q, blocked=()):
        return {r["truth"]: r for r in R.question_2(q, blocked)}

    def s(self, each, b0=2.0):
        q = flat()
        set_all(q, "B0", ["q3"], b0)
        set_all(q, "CA", ["q3"], [b0 * (1 - x) for x in each])  # CA leaves 1 - S of it
        return self.two(q)["q3"]

    def test_s_and_its_words(self):
        most, less = "a better transfer recovers most of it", "a better transfer recovers less than half"
        for each, words in ((0.51, most), (0.49, less), (1.0, most), (-0.3, less)):
            got = self.s([each] * 4)
            self.assertEqual(got["text"], words)
            self.assertAlmostEqual(got["mean"], each)
        # spread 0.1: the half-width is 3.182 / 2 x 0.1 = 0.1591
        for mean, words in ((0.66, most), (0.65, "not resolved"), (0.35, "not resolved"), (0.34, less)):
            got = self.s(mean + 0.1 * UP4 / SD4)
            self.assertEqual(got["text"], words)
            self.assertAlmostEqual(got["half_width"], 0.1591, places=6)

    def test_a_small_error_is_given_and_s_is_not(self):
        got = self.s([1.0] * 4, b0=0.499)
        self.assertEqual((got["text"], got["mean"], got["per_split"]), (R.SMALL, None, None))
        self.assertAlmostEqual(got["rms"], 0.499)
        self.assertIsNotNone(self.s([1.0] * 4, b0=0.501)["mean"])

    def test_what_ca_leaves_to_the_regressor(self):
        q = flat()
        q["CA", "W1", 994002]["share"][4] = 0.32
        got = self.two(q)["W1"]["left_to_regressor"]
        self.assertAlmostEqual(got["largest"], 0.32)
        self.assertAlmostEqual(got["mean"][4], 0.08)

    def test_the_ten_truths_on_the_four_splits(self):
        q = flat()
        for s in set(SEEDS) - set(FOUR):
            for t in EIGHT:
                q["B0", t, s]["whole"][:] = 50.0
        got = self.two(q)
        self.assertEqual(set(got), set(EIGHT) | {"q3", "nuwro"})
        self.assertLess(max(r["rms"] for r in got.values()), 0.02)
        for arm in ("B0", "CA"):
            self.assertEqual({r["text"] for r in self.two(flat(), {arm: ["x"]}).values()}, {"no reading"})


class Question3(unittest.TestCase):
    def three(self, new, old, change=None, blocked=(), od=0.8):
        """OW's error over OD's: at the eight new truths and at the three old ones, one number or one per split."""
        q = flat()
        set_all(q, "OD", EIGHT + OLD, od)
        set_all(q, "OW", EIGHT, od * np.asarray(new))
        set_all(q, "OW", OLD, od * np.asarray(old))
        if change:
            change(q)
        return R.question_3(q, blocked, R.question_1(q, blocked), R.question_2(q, blocked))

    def test_every_line_of_the_table(self):
        self.assertEqual(self.three(0.74, 0.74)["result"], "better")
        self.assertEqual(self.three(0.76, 0.76)["result"], "no clear gain")
        self.assertEqual(self.three(0.8, 0.1)["result"], "better only with the old truths included")
        self.assertEqual(self.three(0.7, 1.2)["result"], "no clear gain")  # the new ones pass, all together don't
        self.assertEqual(self.three(1.01, 1.01)["result"], "worse")
        self.assertEqual(self.three(1.0, 1.0)["result"], "no clear gain")

    def test_q_is_one_ratio_over_all_truths_and_cells(self):
        got = self.three(0.5, 1.0)
        self.assertAlmostEqual(got["Q_new"]["mean"], 0.5)
        self.assertAlmostEqual(got["Q"]["mean"], np.sqrt((8 * 0.25 + 3) / 11))
        self.assertEqual({t: round(x["mean"], 9) for t, x in got["Q_by_truth"].items()}, dict.fromkeys(EIGHT, 0.5) | dict.fromkeys(OLD, 1.0))

    def test_the_interval_has_to_lie_below_one(self):
        # mean 0.7; the half-width is 1.591 spreads
        for sd, words in ((0.188, "better"), (0.189, "no clear gain")):
            x = 0.7 + sd * UP4 / SD4
            self.assertEqual(self.three(x, x)["result"], words)
        for sd, words in ((0.062, "worse"), (0.064, "no clear gain")):
            x = 1.1 + sd * UP4 / SD4
            got = self.three(x, x)
            self.assertEqual((got["result"], got["Q_new"]["wholly_above_1"]), (words, words == "worse"))

    def test_harm(self):
        def cell(od, ow, truth="W3"):
            def change(q):
                plant_four(q, "OD", truth, 5, od)
                plant_four(q, "OW", truth, 5, ow)
            return change

        def plant_four(q, arm, truth, c, x):
            for s in FOUR:
                q[arm, truth, s]["whole"][c] = x
        for od, ow, harmed, near in ((0.8, 1.01, True, True), (0.8, 0.99, False, True), (0.8, -1.01, True, True), (1.0, 1.24, False, True),
                                     (2.0, 2.49, False, True), (2.0, 2.51, True, True), (2.0, 2.9, True, False), (2.0, 2.1, False, False),
                                     (0.1, 0.74, False, False), (0.1, 0.76, False, True), (-1.5, 1.8, False, True)):
            for truth in ("W3", "gibuu"):
                got = self.three(0.5, 0.5, cell(od, ow, truth))
                where = [{"truth": truth, "cell": "R05", "od": od, "ow": ow}]
                self.assertEqual([[{**x, "od": round(x["od"], 9), "ow": round(x["ow"], 9)} for x in got[k]] for k in ("harmed", "near_a_limit")],
                                 [where if harmed else [], where if near else []], (od, ow))
                self.assertEqual(got["result"], "better on average, but worse in" if harmed else "better")
        self.assertEqual(self.three(0.8, 0.1, cell(0.5, 1.5))["result"], "better only with the old truths included")

    def test_only_better_with_something_to_repair_allows_a_proposal(self):
        def b0(q):
            plant(q, "B0", "genie_cv", "transfer", 1, 2.0)

        def ca(q):
            set_all(q, "B0", ["W2"], 2.0)
        self.assertFalse(self.three(0.5, 0.5)["a_proposal_is_allowed"])
        self.assertTrue(self.three(0.5, 0.5, b0)["a_proposal_is_allowed"])
        self.assertTrue(self.three(0.5, 0.5, ca)["a_proposal_is_allowed"])
        self.assertFalse(self.three(0.9, 0.9, ca)["a_proposal_is_allowed"])

    def test_a_blocked_arm(self):
        for arm in ("OD", "OW"):
            self.assertEqual(self.three(0.5, 0.5, blocked={arm: ["x"]}), {"result": "no reading"})
        self.assertEqual(self.three(0.5, 0.5, blocked={"CA": ["x"]})["result"], "better")


class Pieces(unittest.TestCase):
    def test_which_arms_a_failed_control_takes(self):
        def said(**failed):
            names = {k.replace("_", "-"): v for k, v in failed.items()}
            return R.blocked_arms({"controls": {k: {"pass": k not in names, "failed": names.get(k, [])} for k in TP.M2.CONTROLS}})
        self.assertEqual(said(), {})
        self.assertEqual(said(sums=["met_CA_q3_s991000"]), {"CA": ["sums"]})
        self.assertEqual(said(OD=["met_OW_W1_s991000"], sums=["met_OD_W1_s994001"]), {"OW": ["OD"], "OD": ["sums"]})
        self.assertEqual(said(same_odds=["met_OW_W1_s991000"]), {"OW": ["same-odds"]})
        for x in ({"same_truth": ["met_OW_W1_s991000"]}, {"zero_weights": ["met_OW_W1_s991000"]}, {"inputs_139": ["inputs"]}, {"sums": []},
                  {"product": ["met_OW_W1_s991000", "3 files that no task writes"]}):
            self.assertEqual(set(said(**x)), {"B0", "OD", "CA", "OW"}, x)

    def test_by_fraction_by_hand(self):
        """Four fine cells of one reporting cell: no detected event, 5%, 50%, and one without missed events."""
        fine_map = M.T._fine_map()
        at = np.flatnonzero(fine_map == 6)[:4]
        rest = np.array([np.flatnonzero(fine_map == c)[0] for c in range(16) if c != 6])
        p = {k: np.zeros(len(fine_map)) for k in ("wt_det", "wt_miss", "wtr_det", "wtr_miss")}
        p["wt_det"][at], p["wt_miss"][at] = [0, 5, 50, 10], [10, 95, 50, 0]
        p["wt_det"][rest] = 1e4
        ratio = np.array([1.2, 1.1, 0.5, 1.0])
        p["wtr_det"], p["wtr_miss"] = p["wt_det"].copy(), p["wt_miss"].copy()
        p["wtr_det"][at] *= ratio
        p["wtr_miss"][at] *= ratio
        p.update(cell_of_fine=fine_map, flux=np.ones(14), data_pot=np.array(1.0), n_nucleons=np.array(1.0), completeness=np.ones(len(fine_map)))
        p["wtpull_miss"] = np.tile(p["wtr_miss"], (5, 1))
        p["wtpull_miss"][-1, at] = np.array([1.1, 1.15, 0.75, 1.0]) * p["wt_miss"][at]
        got = R.by_fraction(p, -1, [(0, 1e-12), (0.01, 0.1), (0.3, 0.6), (0.6, 1.01), (0.0, 0.1), (0.0, 1.01)])
        self.assertIsNone(got[3])
        for g, change, error, held in ((got[0], 0.2, 0.1, 10 / 155), (got[1], 0.1, 0.05, 95 / 155), (got[2], 0.5, 0.25, 50 / 155),
                                       (got[4], np.sqrt((10 * 0.04 + 95 * 0.01) / 105), np.sqrt((10 * 0.01 + 95 * 0.0025) / 105), 105 / 155)):
            np.testing.assert_allclose([g["change"], g["error"], g["relative"], g["missed_weight"]], [change, error, error / change, held])
        self.assertLess(got[0]["net"][6], 0)
        self.assertGreater(got[1]["net"][6], 0)
        self.assertEqual(np.flatnonzero(got[5]["net"]).tolist(), [6])
        self.assertEqual({g["error"] for g in R.by_fraction(p, 0, [(0.0, 1.01)])}, {0.0})

    def test_the_old_files_are_the_21_that_the_rules_need(self):
        names = [ln.split("  ") for ln in R.OLD_LIST.read_text().splitlines()]
        want = {("B0", t, s) for t in ("q3", "nuwro") for s in FOUR} | {("OD", t, s) for t in OLD for s in FOUR} | {("B0", "gibuu", 991000)}
        self.assertEqual({n for _, n in names}, {f"runs/{a}/{t}/met_{a}_{t}_s{s}.npz" for a, t, s in want})
        self.assertEqual(len(names), 21)
        self.assertEqual(R.old_list(), {n: s for s, n in names})
        for (a, t, s), sha in TP.M2.STORED.items():
            self.assertIn([sha, f"runs/{a}/{t}/met_{a}_{t}_s{s}.npz"], names)

    def test_the_needed_products_are_all_there(self):
        """The three questions ask for nothing that neither test makes."""
        q = flat()
        self.assertEqual(R.question_3(q, (), R.question_1(q, ()), R.question_2(q, ()))["result"], "no clear gain")


# ============================================================================================ end to end
BASE: dict = {}


def two_per_cell(n, rng):
    """``reported_cells`` with at least two fine cells in each reporting cell (as in the first reader's tests)."""
    fine_map = M.T._fine_map()
    at = np.unravel_index(np.arange(TP.N_FINE), TP.B.SHAPE)
    near = (fine_map >= 0) & (at[1] < 12) & (at[2] < 6) & (at[3] < 6) & (at[4] < 5)
    out = []
    for c in range(16):
        own = np.flatnonzero(near & (fine_map == c))
        out += list(rng.choice(own if len(own) > 1 else np.flatnonzero(fine_map == c), 2, replace=False))
    return np.array(out + list(rng.choice(np.setdiff1d(np.flatnonzero(near), out), n - 32, replace=False)))


def base():
    if not BASE:
        with mock.patch.object(TP.B, "reported_cells", two_per_cell):  # events in all sixteen cells
            d, out, said = TP.full_run()
        assert not [x for x in said if x[0]]
        old = d.root / "first"
        for cmd in ("tasks", "manifest", "stage"):
            assert d.call(cmd, "--run-dir", old, first=True)[0] == 0
        lines = {**d.lines(old, "dry"), **d.lines(old, "main")}
        names = [n for n in R.old_list()]
        for n in names:
            rc, text = d.call(*lines[Path(n).stem], first=True)
            assert rc == 0, text
        BASE.update(d=d, out=out, old=old, names=names, controls=d.M2.controls(out, "main"))
    return BASE


class Reading(unittest.TestCase):
    def setUp(self):
        b = base()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.M2, self.run_dir, self.old, self.out = b["d"].M2, self.root / "run", self.root / "old", self.root / "result"
        for t in self.M2.all_tasks():
            self.link(b["out"], self.run_dir, t)
        for n in b["names"]:
            arm, truth, seed = n.split("/")[1], n.split("/")[2], int(n[-10:-4])
            self.link(b["old"], self.old, (arm, truth, seed))
        for job, n in (("dry", 8), ("main", 206)):
            (self.run_dir / f"log-{job}").mkdir()
            self.done(job, mode=job, tasks=n, ended=n, rc=0, job="1", rules_sha256=TP.MA2.RULES_SHA256)
        self.controls = copy.deepcopy(b["controls"])
        self.sums()

    @staticmethod
    def link(src, dst, t):
        f = M.product_path(dst / "runs", *t)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.symlink_to(M.product_path(src / "runs", *t))

    def done(self, which, **change):
        f = self.run_dir / f"log-{which}/DONE"
        f.write_text(json.dumps({**(json.loads(f.read_text()) if f.exists() else {}), **change}))

    def sums(self):
        for job, tasks in (("dry", self.M2.job_tasks("dry")), ("main", self.M2.all_tasks())):
            files = [M.product_path(self.run_dir / "runs", *t) for t in tasks]
            (self.run_dir / f"log-{job}/SHA256SUMS").write_text("".join(f"{M.sha256_path(f)}  {f.relative_to(self.run_dir)}\n" for f in files))
        self.listed = "".join(f"{M.sha256_path(self.old / n)}  {n}\n" for n in BASE["names"])

    def change(self, folder, t, how=None, meta_how=None):
        f = M.product_path(folder / "runs", *t)
        p, meta = M.load_product(f)
        if how:
            how(p)
        if meta_how:
            meta_how(meta)
        f.unlink()
        np.savez(f, **p, meta=json.dumps(meta))
        self.sums()

    def main(self, quick=True, listed=None):
        """(exit code, standard output, standard error); ``quick`` doesn't run the controls again."""
        text = self.listed if listed is None else listed
        f = self.root / "listed"
        f.write_text(text)
        stored = {t: M.sha256_path(M.product_path(self.old / "runs", *t)) for t in TP.M2.STORED}
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as st:
            st.enter_context(mock.patch.object(R, "mt2_probe", self.M2))
            st.enter_context(mock.patch.object(R, "OLD_LIST", f))
            st.enter_context(mock.patch.object(R, "OLD_LIST_SHA256", M.sha256_path(f)))
            st.enter_context(mock.patch.object(self.M2, "STORED", stored))
            if quick:
                st.enter_context(mock.patch.object(self.M2, "controls", lambda *a: copy.deepcopy(self.controls)))
            st.enter_context(contextlib.redirect_stdout(out))
            st.enter_context(contextlib.redirect_stderr(err))
            rc = R.main(["--run-dir", str(self.run_dir), "--old", str(self.old), "--out", str(self.out)])
        f.unlink()
        return rc, out.getvalue(), err.getvalue()

    def refused(self, why, **kw):
        rc, out, err = self.main(**kw)
        self.assertEqual((rc, out), (2, ""), err)
        self.assertRegex(err, r"\Arefusing: [^\n]*" + why + r"[^\n]*\n\Z")
        self.assertNotRegex(err, r"\d\.\d")  # no result in it
        self.assertEqual({p.name for p in self.root.iterdir()}, {"run", "old"})

    def result(self, **kw):
        rc, out, err = self.main(**kw)
        self.assertEqual((rc, out, err), (0, f"{self.out}\n", ""))
        got, text = json.loads((self.out / "readout.json").read_text()), (self.out / "readout.txt").read_text()
        self.assertEqual({p.name for p in self.root.iterdir()}, {"run", "old", "result"})
        shutil.rmtree(self.out)
        return got, text

    def test_a_whole_read_with_the_controls_run_again(self):
        got, text = self.result(quick=False)
        self.assertEqual(got["blocked"], {})
        self.assertEqual((len(got["question_1"]), len(got["question_2"]), len(got["question_3"]["Q_by_truth"])), (8, 10, 11))
        self.assertEqual(set(got["odds"]), {str(s) for s in FOUR})
        for x in ("QUESTION 1", "QUESTION 2", "QUESTION 3", *EIGHT, *OLD, got["question_3"]["result"]):
            self.assertIn(x, text)
        # one reading, one S and Q, made again from the files alone
        def whole(folder, *t):
            p, _ = M.load_product(M.product_path(folder / "runs", *t))
            c = lambda x: M.MA.to_cells(p, x)  # noqa: E731
            return 100 * (c(p["wtpull_miss"][-1]) - c(p["wtr_miss"])) / c(p["wtr_det"] + p["wtr_miss"])
        x = np.array([whole(self.run_dir, "OD", "W1", s) for s in SEEDS])
        rows = next(r for r in got["question_1"] if r["truth"] == "W1")["OD"]["readings"]
        np.testing.assert_allclose([r["x"] for r in rows], x.mean(0), rtol=1e-9)
        np.testing.assert_allclose([r["h"] for r in rows], 2.51 * x.std(0, ddof=1), rtol=1e-9)
        b0, ca = (np.array([whole(f, a, "q3", s) for s in FOUR]) for f, a in ((self.old, "B0"), (self.run_dir, "CA")))
        two = next(r for r in got["question_2"] if r["truth"] == "q3")
        self.assertAlmostEqual(two["rms"], np.sqrt((b0.mean(0) ** 2).mean()), places=9)
        if two["mean"] is not None:
            self.assertAlmostEqual(two["mean"], np.mean(((b0 - ca) * b0).sum(1) / (b0 ** 2).sum(1)), places=9)
        ow, od = (np.array([[whole(self.old if a == "OD" and t in OLD else self.run_dir, a, t, s) for t in EIGHT + OLD] for s in FOUR])
                  for a in ("OW", "OD"))
        np.testing.assert_allclose(got["question_3"]["Q"]["per_split"], [np.sqrt((a ** 2).mean() / (b ** 2).mean()) for a, b in zip(ow, od)], rtol=1e-9)

    def test_only_the_listed_old_files_are_opened(self):
        extra = self.old / "runs/CA/gibuu/met_CA_gibuu_s991000.npz"
        extra.parent.mkdir(parents=True)
        extra.write_bytes(b"not to be opened")
        seen, real = [], R.R.read_bytes
        with mock.patch.object(R.R, "read_bytes", lambda f: seen.append(Path(f)) or real(f)):
            self.result()
        self.assertEqual({str(f.relative_to(self.old)) for f in seen if f.is_relative_to(self.old)}, set(BASE["names"]))

    def test_a_failed_control_stops_only_its_arm(self):
        self.controls["controls"]["sums"].update({"pass": False, "failed": ["met_CA_W1_s991000"]})
        (self.run_dir / "log-main/DONE").unlink()
        (self.run_dir / "log-main/STOP").write_text("controls rc=1\n")
        got, text = self.result()
        self.assertEqual(got["blocked"], {"CA": ["sums"]})
        self.assertEqual({r["text"] for r in got["question_2"]}, {"no reading"})
        self.assertNotIn("no reading", [r[a]["outcome"] for r in got["question_1"] for a in ("OD", "B0")] + [got["question_3"]["result"]])
        self.assertIn('{"CA": ["sums"]}', text)
        self.assertNotIn("CA", {e["arm"] for e in got["errors"]})
        self.controls["controls"]["same-truth"].update({"pass": False, "failed": ["met_OD_W1_s991000"]})
        got, _ = self.result()
        self.assertEqual({r[a]["outcome"] for r in got["question_1"] for a in ("OD", "B0")} | {got["question_3"]["result"]}, {"no reading"})

    def test_what_the_job_could_not_compare(self):
        """CA at q3 and OW at gibuu have no other arm in this run: they are held against the first test's file."""
        def bump(p):
            p["wtr_miss"] = p["wtr_miss"].copy()
            i = np.flatnonzero(p["wtr_miss"])[0]
            p["wtr_miss"][i] = np.nextafter(p["wtr_miss"][i], np.inf)
        self.change(self.run_dir, ("OW", "gibuu", 994001), bump)
        got, _ = self.result()
        self.assertEqual(got["blocked"], {"OW": ["the first test's events and truth"]})
        self.assertEqual(got["question_3"], {"result": "no reading"})
        self.assertEqual(got["by_fraction"] and {r["arm"] for r in got["by_fraction"]}, {"B0", "OD"})

    def test_a_repeat_that_differs_stops_the_whole_read(self):
        def bump(p):
            p["wtpull_miss"] = p["wtpull_miss"].copy()
            i = np.flatnonzero(p["wtpull_miss"][4])[0]
            p["wtpull_miss"][4, i] = np.nextafter(p["wtpull_miss"][4, i], np.inf)
        self.change(self.run_dir, ("OD", "gibuu", 991000), bump)
        self.refused("goes to the director before anything is read")

    def test_the_files_and_receipts(self):
        f = M.product_path(self.run_dir / "runs", "OW", "W1", 994003)
        keep = f.readlink()
        f.unlink()
        self.refused("1 products are missing and 0 files are too many")
        f.symlink_to(keep)
        (self.run_dir / "runs/more.txt").write_text("x")
        self.refused("0 products are missing and 1 files are too many")
        (self.run_dir / "runs/more.txt").unlink()
        for job, name, text, why in (("main", "FAILED", "rc=1", "the main job failed"), ("dry", "STOP", "controls rc=1", "the dry job stopped"),
                                     ("main", "STOP", "staging refused", "not on a control")):
            g = self.run_dir / f"log-{job}/{name}"
            g.write_text(text)
            self.refused(why)
            g.unlink()
        for change in ({"ended": 205}, {"rc": 1}, {"rules_sha256": "0" * 64}, {"tasks": 214}):
            before = (self.run_dir / "log-main/DONE").read_text()
            self.done("main", **change)
            self.refused("not a finished job's")
            (self.run_dir / "log-main/DONE").write_text(before)
        first = M.task_id(*next(t for t in self.M2.all_tasks() if t not in TP.M2.STORED and t not in self.M2.job_tasks("dry")))
        g = self.run_dir / "log-main/SHA256SUMS"
        text, n = re.subn(rf"(?m)^[0-9a-f]{{64}}(  runs/\S*/{first}\.npz)$", "0" * 64 + r"\1", g.read_text())
        self.assertEqual(n, 1)
        g.write_text(text)
        self.refused(first)

    def test_an_old_file_that_is_another_one(self):
        good = self.listed
        self.change(self.old, ("OD", "q3", 994001), lambda p: p.update(wtpull_miss=p["wtpull_miss"] * 1.0001))
        self.refused("", listed=good)
        with mock.patch.object(R, "OLD_LIST_SHA256", "0" * 64), self.assertRaises(R.Refused):
            R.old_list()

    def test_an_existing_output_and_a_crash(self):
        self.out.mkdir()
        rc, _, err = self.main()
        self.assertEqual((rc, "exists" in err), (2, True))
        self.assertEqual(list(self.out.iterdir()), [])
        self.out.rmdir()

        def broken(*a):
            raise ValueError("a result: 1.234")
        with mock.patch.object(R, "question_2", broken):
            self.refused("unexpected ValueError")
        with mock.patch.object(R, "as_text", broken):
            self.refused("unexpected ValueError")


if __name__ == "__main__":
    unittest.main()
