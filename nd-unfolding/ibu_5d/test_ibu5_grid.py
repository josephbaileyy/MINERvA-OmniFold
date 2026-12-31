#!/usr/bin/env python3
"""Tests of ibu5_grid.py on made-up events. No event file is opened; of our result only its uncertainties.   python3 -B test_ibu5_grid.py"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "ibu_truths139"), str(HERE.parent / "pv-ladder")]
import bin_migration_139 as BM  # noqa: E402
import ibu5_grid as M  # noqa: E402
import test_ibu_truths139 as TT  # noqa: E402

T, ne = M.T, M.ne
OURS = M.our_result()


def made_up(n=60_000):
    """Events over all of the 14 x 16 muon bins, uniform within a bin, with a smeared reconstruction; some fail it, some are measured outside the grid."""
    rng, edges = np.random.default_rng(5), TT.EDGES
    d, b = {k: copy.copy(v) for k, v in TT.EVENTS.items()}, dict(TT.BACK)
    high = [e[-1] if e[-1] < 100 else 1.5 * e[-2] for e in map(np.asarray, edges)]

    def spread(m):
        x = np.empty((m, 5))
        for k, e in enumerate(edges):
            e = np.append(np.asarray(e, float)[:-1], high[k])
            i = rng.integers(0, e.size - 1, m)
            x[:, k] = e[i] + (e[i + 1] - e[i]) * rng.random(m)
        return x
    gen = spread(n)
    reco = gen * (1 + 0.1 * rng.standard_normal(gen.shape))
    gen[:50, 3] = -9999.0                                                            # no true q3
    d |= {"MCgen": gen, "MCreco": reco, "pass_reco": rng.random(n) < 0.7, "pass_truth": np.ones(n, bool), "w_truth": 1 + rng.random(n)}
    d["w_reco"] = d["w_truth"] * (0.9 + 0.2 * rng.random(n))
    b |= {"bkg_reco": spread(4000), "bkg_w": 0.5 + rng.random(4000)}
    counts, _ = np.histogramdd(gen, bins=edges, weights=d["w_truth"])
    return d | {"denom_nd": counts * (1 + rng.random(counts.shape))}, b


EVENTS, BACK = made_up()
EDGES = [np.asarray(e, float) for e in EVENTS["edges"]]
BENCH = M.Bench(EVENTS, BACK, OURS["cells"])
R = T.weights(EVENTS, T.hypothesis("gibuu_cv"), False)
SEED = 4_854_003


def by_hand(kind, coarse_edges):
    """The textbook update event by event, with the same bins for true and measured values: the 205 bins and the truth."""
    d, b = EVENTS, BACK
    split = ne.s5c_pseudo.split_key_for(SEED)
    data = ne.s5c_pseudo.half_mask(len(d["w_truth"]), split)
    bdata = ne.s5c_pseudo.half_mask(len(b["bkg_w"]), split ^ ne.s5n_pseudo.BKG_SPLIT_SALT)
    rng = np.random.default_rng(SEED)
    seen = np.flatnonzero(data & d["pass_reco"])
    y_w, y_b = 2 * (d["w_reco"] * R)[seen], 2 * b["bkg_w"][bdata]
    if kind == "with":
        y_w, y_b = rng.poisson(y_w), rng.poisson(y_b)
    mc, scale = np.flatnonzero(~data), 2.0
    if kind == "quarter":
        mc, scale = mc[ne.s5c_pseudo.half_mask(len(mc), split + 7777)], 4.0
    size = int(np.prod([len(e) - 1 for e in coarse_edges]))
    hist = lambda c, w: np.bincount(c[c >= 0], weights=np.asarray(w, float)[c >= 0], minlength=size)  # noqa: E731
    true, reco = TT.bins(d["MCgen"], coarse_edges), np.where(d["pass_reco"], TT.bins(d["MCreco"], coarse_edges, False), -1)
    breco = TT.bins(b["bkg_reco"], coarse_edges, False)
    y = hist(reco[seen], y_w) + hist(breco[bdata], y_b)
    known = hist(breco[~bdata], 2 * b["bkg_w"][~bdata]) + hist(np.where(true < 0, reco, -1)[mc], scale * d["w_reco"][mc])
    prior = hist(true[mc], scale * d["w_truth"][mc])
    m = mc[(reco[mc] >= 0) & (true[mc] >= 0)]
    p = scale * d["w_reco"][m] / prior[true[m]]
    t, eff = prior.copy(), hist(true[m], p)
    for _ in range(5):
        fold = known + hist(reco[m], p * t[true[m]])
        ratio = np.divide(y, fold, out=np.zeros(size), where=fold > 0)
        t = np.where(eff > 0, t * hist(true[m], p * ratio[reco[m]]) / np.where(eff > 0, eff, 1), t)
    # each event of the unfolding sample carries its true bin's correction; then the cross section, bin by bin of 65,856
    factor = np.divide(t, prior, out=np.zeros(size), where=prior > 0)
    n = 65856
    fine = TT.bins(d["MCgen"], EDGES)
    f = lambda rows, w: np.bincount(fine[rows][fine[rows] >= 0], weights=w[fine[rows] >= 0], minlength=n)  # noqa: E731
    muon = np.arange(n) // 294
    flux = np.asarray(d["flux"], float).ravel()[muon // 16]
    out = []
    for up, down in ((f(mc, scale * d["w_truth"][mc] * factor[np.maximum(true[mc], 0)]), f(mc, scale * d["w_truth"][mc])),
                     (f(np.flatnonzero(data), 2 * (d["w_truth"] * R)[data]), f(np.flatnonzero(data), 2 * d["w_truth"][data]))):
        x = np.divide(up * d["denom_nd"].ravel(), down, out=np.zeros(n), where=down > 0) / (flux * float(d["data_pot"]) * float(d["n_nucleons"])) * 1e4
        out.append(np.bincount(muon, weights=x, minlength=224)[OURS["cells"]])
    return out


def runs(value):
    """20 made-up experiments per truth. ``value(grid, truth, rng)`` gives (pull, added scatter) in units of our uncertainty."""
    out, n = {}, OURS["cells"].size
    for truth in M.TRUTHS:
        rng, out[truth] = np.random.default_rng(3), []
        z = rng.standard_normal((2, 20, n + 16))
        z = (z - z.mean(1, keepdims=True)) / z.std(1, ddof=1, keepdims=True)
        z[1] -= z[0] * (z[0] * z[1]).sum(0) / (z[0] ** 2).sum(0)                       # so that the two kinds of scatter add exactly
        z[1] /= z[1].std(0, ddof=1)
        u = np.append(OURS["u"], np.ones(16))
        for e in range(20):
            x = {"truth": np.linspace(1, 3, n + 16) * (1 + e), "closes": np.array(0.0)}
            base = 1 + 0.5 * u * z[0, e]
            x |= {"muon__with": base * x["truth"], "muon__without": x["truth"], M.OWN: x["truth"]}
            for g in M.GRIDS:
                pull, scatter = value(g, truth)
                x |= {f"{g}__without": 1.1 * x["truth"], f"{g}__quarter": (1.1 + pull * u / 2) * x["truth"], f"{g}__with": (base + 0.1 + pull * u / 2 + scatter * u * z[1, e]) * x["truth"]}
            out[truth].append(x)
    return out


class Unfold(unittest.TestCase):
    def test_against_the_textbook_event_by_event(self):
        s1 = BENCH.lib.s1
        edges = {"2x2x2": [EDGES[0], EDGES[1], *(s1.H2_EDGES[k] for k in ("eavail", "q3", "W"))], "3x3x3": [EDGES[0], EDGES[1], *(s1.J_EDGES[k] for k in ("eavail", "q3", "W"))],
                 "fine": EDGES, "muon": [EDGES[0], EDGES[1], *([e[0], e[-1]] for e in EDGES[2:])]}
        self.assertEqual({k: n for k, (_, n) in BENCH.grids.items()}, {"fine": 65856, "3x3x3": 6048, "2x2x2": 1792, "muon": 224})
        with mock.patch.object(M, "CLOSES", 1e-8):
            got = BENCH.experiment(R, SEED, True)
        for grid, e in edges.items():
            for kind in M.KINDS:
                if (grid, kind) == ("muon", "quarter"):
                    self.assertNotIn("muon__quarter", got)
                    continue
                want, true = by_hand(kind, e)
                np.testing.assert_allclose(got[f"{grid}__{kind}"][:205], want, rtol=1e-9, err_msg=f"{grid} {kind}")
                np.testing.assert_allclose(got["truth"][:205], true, rtol=1e-10)
        self.assertLess(got["closes"], 1e-10)
        self.assertTrue(got["same_ibu"])
        for a, b in (("2x2x2__with", "2x2x2__without"), ("fine__quarter", "fine__without"), ("fine__with", "3x3x3__with"), ("muon__with", "2x2x2__with")):
            self.assertFalse(np.allclose(got[a], got[b], rtol=1e-4, atol=0))

    def test_ref_g1s_own_grid(self):
        """With 65,856 measured bins and that test's true bins the unfolding is ibu1's, bit for bit; the sixteen regions stand behind the 205 bins."""
        with mock.patch.object(M, "KINDS", ("with", "without")):
            got = BENCH.experiment(R, SEED, True)
            self.assertNotIn(M.OWN, BENCH.experiment(R, SEED, False))
        old = T.Bench(M.R.load_config(M.R.CONFIGS["v2"]), EVENTS, BACK)
        want = old.experiment(R, SEED)
        np.testing.assert_array_equal(got[M.OWN][205:], want["F_fold"][T.KS.index(5)])
        np.testing.assert_array_equal(got["truth"][205:], want["X_true"])

    def test_a_failed_control_stops(self):
        with mock.patch.object(M.Bench, "closes", lambda *_: 1e-9), self.assertRaisesRegex(M.Stop, "CONTROL FAILED"):
            BENCH.experiment(R, SEED, False)
        real = M.unfold
        with mock.patch.object(M, "unfold", lambda w, s, true, *a: real(w, s, true, *a) * (1 + 1e-15 * (true is BENCH.own))), self.assertRaisesRegex(M.Stop, "CONTROL FAILED"):
            BENCH.experiment(R, SEED, True)

    def test_the_simulation_has_to_give_itself_back_in_every_grid(self):
        exp, _, _ = BENCH.build(R, SEED, True, "half")
        s, real = M.Sums(BENCH.world, M.ibu1.half_from_experiment(BENCH.world, exp, BENCH.is_b(SEED))), M.unfold
        self.assertLess(BENCH.closes(s), 1e-10)
        for name, g in BENCH.grids.items():
            with mock.patch.object(M, "unfold", lambda w, s, true, *a, g=g: real(w, s, true, *a) * (1 + 1e-6 * (true is g))):
                self.assertAlmostEqual(BENCH.closes(s), 1e-6, places=9, msg=name)

    def test_the_bins(self):
        have = BM.grids({"h2_to_reporting_cell": list(range(32)), "n_reporting_cells": 32})
        for mine, theirs in (("fine", "fine"), ("3x3x3", "muon_3x3x3"), ("2x2x2", "muon_2x2x2")):
            np.testing.assert_array_equal(BENCH.grids[mine][0], have[theirs][0])
            self.assertEqual(BENCH.grids[mine][1], have[theirs][1])
        np.testing.assert_array_equal(BENCH.grids["muon"][0], np.arange(65856) // 294)
        self.assertEqual((OURS["cells"].size, len(set(OURS["cells"].tolist())), OURS["cells"].max() < 224), (205, 205, True))
        view = json.loads(M.RESULT.read_text())["views"]["M205"]
        np.testing.assert_allclose(OURS["u"] * np.array(view["f_B"]), view["sigma"], rtol=1e-12)
        self.assertTrue(0.03 < OURS["u_total"] < 0.06 and (OURS["u"] > OURS["u_total"] / 2).all())


class Choice(unittest.TestCase):
    def picked(self, value):
        return M.judge(runs(value), OURS)

    def test_each_number(self):
        got = self.picked(lambda g, t: (0.2, 0.15))["grids"]["fine"]["numbers"]
        self.assertEqual(set(got), {f"{t}, {w}" for t in M.TRUTHS for w in ("bins", "total")})
        x = got["gibuu_cv, bins"]
        self.assertAlmostEqual(x["rms_pull_over_u"], 0.2, places=9)
        self.assertAlmostEqual(x["scatter2"], 0.15 ** 2, places=9)
        self.assertAlmostEqual(x["pull2"], 0.2 ** 2 - (0.5 ** 2 + 0.15 ** 2) / 20, places=9)   # the sums' own statistical part, over 20, is off
        self.assertAlmostEqual(x["value"], np.sqrt(x["pull2"] + x["scatter2"]), places=12)
        n = OURS["cells"].size
        truth = np.linspace(1, 3, n + 16)[:n]                                              # the total is that of the 205 bins, without the sixteen regions
        self.assertAlmostEqual(got["gibuu_cv, total"]["mean_pull_over_u"], 0.2 * (truth @ OURS["u"]) / truth.sum() / OURS["u_total"], places=9)

    def test_numbers_by_hand(self):
        shift, full, muon, u = np.array([[1., 2], [3, 4]]), np.array([[1., 1], [3, 5]]), np.array([[1., 1], [2, 2]]), np.array([2., 4])
        x = M.numbers(shift, full, muon, u)
        self.assertAlmostEqual(x["pull2"], (1 + (3 / 4) ** 2) / 2 - (1 / 4 + 1 / 16) / 2)
        self.assertAlmostEqual(x["scatter2"], ((2 - 0.5) / 4 + (8 - 0.5) / 16) / 2)
        y = M.numbers(np.array([[1., 1], [-1, -1]]), muon, full, u)                           # both parts negative count as zero
        self.assertLess(max(y["pull2"], y["scatter2"]), 0)
        self.assertEqual(y["value"], 0)
        z = M.numbers(shift, muon, full, u)                                                    # a negative part doesn't help the other one
        self.assertLess(z["scatter2"], 0)
        self.assertAlmostEqual(z["value"], np.sqrt(z["pull2"]))

    def test_both_sides_of_the_limit(self):
        sign = np.where(np.arange(OURS["cells"].size + 16) % 2, 1, -1)                      # so that the total stays within its limit
        shape = lambda v: (sign * np.sqrt(v ** 2 * 0.5 + (0.25 + v ** 2 * 0.5) / 20), v * np.sqrt(0.5))  # noqa: E731
        for v, want in ((0.3199, "fine"), (0.3201, None)):
            got = self.picked(lambda g, t: shape(v))
            self.assertAlmostEqual(got["grids"]["fine"]["numbers"]["nuwro_cv, bins"]["value"], v, places=9)
            self.assertEqual(got["grids"]["fine"]["passes"], v < 0.32)
        self.assertIsNone(self.picked(lambda g, t: (0.4, 0))["chosen"])

    def test_the_finest_that_passes_for_both_truths(self):
        self.assertEqual(self.picked(lambda g, t: (0.0, 0))["chosen"], "fine")
        self.assertEqual(self.picked(lambda g, t: (0.6 if g == "fine" else 0, 0))["chosen"], "3x3x3")
        self.assertEqual(self.picked(lambda g, t: (0.6 if g == "fine" or (g, t) == ("3x3x3", "nuwro_cv") else 0, 0))["chosen"], "2x2x2")
        self.assertEqual(self.picked(lambda g, t: (0, 0.5 if g != "3x3x3" else 0))["chosen"], "3x3x3")

    def test_the_total_alone_can_fail(self):
        """A pull of one sign in every bin is 0.32 of the bins' uncertainty and more of the total's."""
        got = self.picked(lambda g, t: (0.3, 0))["grids"]["fine"]
        self.assertLess(got["numbers"]["gibuu_cv, bins"]["value"], 0.32)
        self.assertGreater(got["numbers"]["gibuu_cv, total"]["value"], 0.32)
        self.assertFalse(got["passes"])


class Files(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.line = self.d / "BOUND.md"
        self.write_line()

    def write_line(self, rules=M.RULES, program=None, events=T.EVENTS["v2"], times=1):
        self.line.write_text("text\n" + f"IBU-5D GRID 2026-12-31 rules {rules} program {program or T.file_sha(HERE / 'ibu5_grid.py')} events {events}\n" * times)

    def said(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = M.main([str(a) for a in args])
        return rc, out.getvalue()

    def go(self, experiments="1-2", truth="nuwro_cv"):
        seen = []
        fake = mock.Mock(d=EVENTS, experiment=lambda r, seed, own: seen.append((seed, own)) or {"x": np.zeros(1)})
        with mock.patch.multiple(T, sample=lambda p, sha: seen.append(sha) or EVENTS, background=lambda p: BACK), mock.patch.object(M, "Bench", lambda *_: fake):
            return *self.said("run", "--npz", "e", "--bkg", "b", "--bound", self.line, "--truth", truth, "--experiments", experiments, "--out", self.d), seen

    def test_run_needs_the_directors_line(self):
        for bad in (dict(rules="0" * 64), dict(program="0" * 64), dict(events="0" * 64), dict(times=0), dict(times=2)):
            self.write_line(**bad)
            rc, out, seen = self.go()
            self.assertEqual((rc, seen), (3, []), bad)
            self.assertIn("not exactly one line of the director's", out)

    def test_a_changed_program_stops(self):
        for path in (*M.CODE, *T.CODE):
            real = T.file_sha
            with self.subTest(path), mock.patch.object(T, "file_sha", lambda p, path=path: "0" * 64 if Path(p) == T.REPO / path else real(p)):
                rc, out, _ = self.go()
                self.assertEqual((rc, path in out), (3, True), out)

    def test_run_writes_one_file_per_experiment_and_never_again(self):
        rc, out, seen = self.go()
        self.assertEqual((rc, seen), (0, [T.EVENTS["v2"], (4_854_100, True), (4_854_101, False)]), out)
        self.assertEqual(sorted(p.name for p in self.d.glob("*.npz")), ["nuwro_cv-01.npz", "nuwro_cv-02.npz"])
        self.assertIn("never made again", self.go("2-3")[1])
        self.assertIn("experiments 1 to 20", self.go("20-21")[1])
        self.assertEqual(self.go("20-20", "gibuu_cv")[2][1:], [(4_854_019, False)])

    def forty(self, value=lambda g, t: (0.0, 0.0)):
        head = {"schema": "ibu5-grid/1", "rules": M.RULES, "code_sha256": M.code()}
        for truth, xs in runs(value).items():
            for e, x in enumerate(xs, 1):
                T.write_npz(self.d / f"{truth}-{e:02d}.npz", x, head | {"truth": truth, "experiment": e, "seed": M.TRUTHS[truth] + e - 1})

    def test_choose_then_describe(self):
        self.forty(lambda g, t: (0.6 if g == "fine" else 0, 0))
        out = self.d / "choice.json"
        rc, said = self.said("choose", "--runs", self.d, "--out", out)
        self.assertEqual((rc, "the grid is 3x3x3" in said, T.file_sha(out) in said), (0, True, True), said)
        rec = json.loads(out.read_text())
        self.assertEqual((rec["chosen"], rec["limit"], len(rec["files"])), ("3x3x3", 0.32, 40))
        self.assertNotIn("truth_minus_1", out.read_text())                               # the choice says nothing about the distance from the truth
        self.assertIn("exists", self.said("choose", "--runs", self.d, "--out", out)[1])
        rc, said = self.said("describe", "--runs", self.d, "--choice", out, "--choice-sha256", "0" * 64, "--out", self.d / "d.json")
        self.assertEqual((rc, (self.d / "d.json").exists()), (3, False))
        rc, said = self.said("describe", "--runs", self.d, "--choice", out, "--choice-sha256", T.file_sha(out), "--out", self.d / "d.json")
        self.assertEqual(rc, 0, said)
        got = json.loads((self.d / "d.json").read_text())["gibuu_cv"]
        self.assertAlmostEqual(got["without_fluctuations_over_truth_minus_1"]["fine"]["rms_over_bins"], 0.1, places=9)
        self.assertEqual({k: len(v) for k, v in got["sixteen_regions_over_truth_minus_1"].items()}, {"chosen grid": 16, "REF-G1-139's own grid": 16})
        np.testing.assert_allclose(got["sixteen_regions_over_truth_minus_1"]["chosen grid"], 0.1, rtol=1e-9)

    def test_choose_needs_all_forty_from_this_program(self):
        self.forty()
        p = self.d / "gibuu_cv-07.npz"
        keep = p.read_bytes()
        p.unlink()
        self.assertEqual(self.said("choose", "--runs", self.d, "--out", self.d / "c.json")[0], 3)
        with np.load(self.d / "gibuu_cv-08.npz") as z:
            other = {k: z[k] for k in z.files}
        for change in (dict(), dict(experiment=7), dict(experiment=7, seed=4_854_006, code_sha256={}), dict(experiment=7, seed=4_854_006, rules="x")):
            p.unlink(missing_ok=True)
            np.savez(p, **other | {"meta": json.dumps(json.loads(str(other["meta"])) | change)})
            rc, said = self.said("choose", "--runs", self.d, "--out", self.d / "c.json")
            self.assertEqual((rc, "not made by this program" in said), (3, True), said)
        p.write_bytes(keep)
        self.assertEqual(self.said("choose", "--runs", self.d, "--out", self.d / "c.json")[0], 0)

    def test_a_choice_from_other_files(self):
        self.forty()
        c = self.d / "c.json"
        self.said("choose", "--runs", self.d, "--out", c)
        rec = json.loads(c.read_text())
        rec["files"]["gibuu_cv-01.npz"] = "0" * 64
        c.write_text(json.dumps(rec))
        self.assertIn("wasn't made from these files", self.said("describe", "--runs", self.d, "--choice", c, "--choice-sha256", T.file_sha(c), "--out", self.d / "d.json")[1])


if __name__ == "__main__":
    unittest.main()
