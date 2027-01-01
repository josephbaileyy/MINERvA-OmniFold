#!/usr/bin/env python3
"""Tests of ibu5_truths.py on made-up events. No event file and no file of OmniFold's is opened.   python3 -B test_ibu5_truths.py"""
import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu5_truths as N  # noqa: E402
import test_ibu5_grid as TG  # noqa: E402

M, T, F, G = N.M, N.T, N.F, N.G
EVENTS, BACK, EDGES, CELLS, TT = TG.EVENTS, TG.BACK, TG.EDGES, TG.OURS["cells"], TG.TT
RATIO = json.loads(T.pinned(*F.RATIO135[F.FULL]).read_text())                             # November's file for closure_nuwro, in the repository
S1 = TG.BENCH.lib.s1
COARSE = {"2x2x2": S1.H2_EDGES, "3x3x3": S1.J_EDGES}


def coarse_edges(grid):
    return EDGES if grid == "fine" else [EDGES[0], EDGES[1], *(COARSE[grid][k] for k in ("eavail", "q3", "W"))]


def by_hand(grid, r, seed):
    """The textbook update, event by event: IBU and the truth in the 205 bins. ``seed`` None: every event on both sides, without background."""
    d, b, edges = EVENTS, BACK, coarse_edges(grid)
    size, n = int(np.prod([len(e) - 1 for e in edges])), 65856
    true, fine = TT.bins(d["MCgen"], edges), TT.bins(d["MCgen"], EDGES)
    reco, breco = np.where(d["pass_reco"], TT.bins(d["MCreco"], edges, False), -1), TT.bins(b["bkg_reco"], edges, False)
    hist = lambda c, w, m=size: np.bincount(c[c >= 0], weights=np.asarray(w, float)[c >= 0], minlength=m)  # noqa: E731
    everything = np.ones(len(true), bool)
    if seed is None:
        data, mc, scale, y_b, known = everything, everything, 1.0, 0.0, 0.0
    else:
        split = M.ne.s5c_pseudo.split_key_for(seed)
        data = M.ne.s5c_pseudo.half_mask(len(true), split)
        bdata = M.ne.s5c_pseudo.half_mask(len(breco), split ^ M.ne.s5n_pseudo.BKG_SPLIT_SALT)
        mc, scale, y_b, known = ~data, 2.0, hist(breco[bdata], 2 * b["bkg_w"][bdata]), hist(breco[~bdata], 2 * b["bkg_w"][~bdata])
    y = hist(reco[data], scale * (d["w_reco"] * r)[data]) + y_b
    known = known + hist(np.where(true < 0, reco, -1)[mc], scale * d["w_reco"][mc])
    prior, m = hist(true[mc], scale * d["w_truth"][mc]), np.flatnonzero(mc & (reco >= 0) & (true >= 0))
    p = scale * d["w_reco"][m] / prior[true[m]]
    t, eff = prior.copy(), hist(true[m], p)
    for _ in range(5):
        fold = known + hist(reco[m], p * t[true[m]])
        ratio = np.divide(y, fold, out=np.zeros(size), where=fold > 0)
        t = np.where(eff > 0, t * hist(true[m], p * ratio[reco[m]]) / np.where(eff > 0, eff, 1), t)
    factor, muon = np.divide(t, prior, out=np.zeros(size), where=prior > 0), np.arange(n) // 294
    flux, out = np.asarray(d["flux"], float).ravel()[muon // 16] * float(d["data_pot"]) * float(d["n_nucleons"]), []
    for rows, w in ((mc, d["w_truth"] * np.where(true >= 0, factor[np.maximum(true, 0)], 0)), (data, d["w_truth"] * r)):
        x = np.divide(hist(fine[rows], w[rows], n) * np.asarray(d["denom_nd"]).ravel(), hist(fine[rows], d["w_truth"][rows], n), out=np.zeros(n), where=hist(fine[rows], d["w_truth"][rows], n) > 0)
        out.append(np.bincount(muon, weights=x / flux * 1e4, minlength=224)[CELLS])
    return out


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.multiple(T, sample=lambda p, sha: EVENTS, background=lambda p: BACK))
        self.enterContext(mock.patch.object(F, "ratio", lambda name, folder: RATIO))
        self.line, self.choice = self.d / "BOUND.md", self.d / "choice.json"
        self.choose()

    def choose(self, chosen="2x2x2", **line):
        rec = {"schema": "ibu5-grid-choose/1", "rules": M.RULES, "code_sha256": {"nd-unfolding/ibu_5d/ibu5_grid.py": N.GRID_PROGRAM}, "chosen": chosen}
        self.choice.write_text(json.dumps(rec | line.pop("rec", {})))
        x = {"rules": M.RULES, "program": T.file_sha(HERE / "ibu5_truths.py"), "events": T.EVENTS["v2"], "choice": T.file_sha(self.choice), "tilt": "a" * 64, "times": 1} | line
        self.line.write_text("text\n" + f"IBU-5D TRUTHS 2027-01-04 rules {x['rules']} program {x['program']} events {x['events']} choice {x['choice']} tilt {x['tilt']}\n" * x["times"])

    def said(self, what, out, **more):
        given = {"unfold": dict(npz="e", bkg="b", ratio_dir="r"), "read": dict(mine=self.d / "mine.npz", half_dir="h", tilt="t", closure_dir="c")}[what] | more
        args = [str(x) for k, v in given.items() for x in ("--" + k.replace("_", "-"), v)]
        with contextlib.redirect_stdout(io.StringIO()) as text:
            rc = N.main([what, *args, "--bound", str(self.line), "--choice", str(self.choice), "--out", str(out)])
        return rc, text.getvalue()


class Unfold(Case):
    def test_against_the_textbook_in_every_grid(self):
        tune, tilted, nuwro = (T.weights(EVENTS, T.hypothesis(T.PRIOR), True), T.weights(EVENTS, T.hypothesis("gibuu_cv"), False), F.weights(EVENTS, F.FULL, RATIO))
        for grid in M.GRIDS:
            bench = N.Bench(EVENTS, BACK, CELLS, grid)
            for r, seed in ((tune, 2170400), (tilted, 2170300), (nuwro, None)):
                got, (ibu, truth) = bench.full(r) if seed is None else bench.half(r, seed), by_hand(grid, r, seed)
                np.testing.assert_allclose(got["ibu"], ibu, rtol=1e-9, atol=0, err_msg=f"{grid} {seed}")
                np.testing.assert_allclose(got["truth"], truth, rtol=1e-10, atol=0)
                self.assertGreater(np.abs(ibu / truth - 1).max(), 1e-3)
                self.assertLess(got["closes"], 1e-10)
                mc = np.ones(len(r), bool) if seed is None else ~bench.is_b(seed)
                cell = TT.bins(EVENTS["MCgen"], coarse_edges(grid))[mc]
                size = int(np.prod([len(e) - 1 for e in coarse_edges(grid)]))
                self.assertEqual(got["empty"], size - len(np.unique(cell[cell >= 0])))

    def test_the_seven_truths_each_with_its_own_weights(self):
        self.assertEqual(N.NAMES, ("mnvtune_v1", "genie_cv", "genie_mec", "nuwro_cv", "gibuu_cv", "tilt", "closure_nuwro"))
        self.assertEqual(N.HALVES, {"mnvtune_v1": 2170000, "genie_cv": 2170100, "genie_mec": 2170200, "nuwro_cv": 2170300, "gibuu_cv": 2170400, "tilt": 2170400})
        seen = []
        with mock.patch.object(N.Bench, "half", lambda self, r, seed: seen.append((r, seed)) or {"x": np.array(seed)}), mock.patch.object(N.Bench, "full", lambda self, r: seen.append((r, None)) or {"x": np.array(0)}):
            got = N.unfold(argparse.Namespace(npz="e", bkg="b", ratio_dir="r"), "2x2x2")
        self.assertEqual(list(got), [f"{n}__x" for n in N.NAMES])
        self.assertEqual([s for _, s in seen], [*N.HALVES.values(), None])
        for (r, _), n in zip(seen, N.NAMES):
            want = F.weights(EVENTS, F.FULL, RATIO) if n == F.FULL else T.weights(EVENTS, T.hypothesis("mnvtune_v1" if n == "tilt" else n), n == "tilt")
            np.testing.assert_array_equal(r, want)

    def test_failed_controls_stop(self):
        bench, r = N.Bench(EVENTS, BACK, CELLS, "2x2x2"), np.ones(len(EVENTS["w_truth"]))
        with mock.patch.object(N.Bench, "closes", lambda *_: 1e-9), self.assertRaisesRegex(N.Stop, "CONTROL FAILED"):
            bench.full(r)
        with mock.patch.object(M, "unfold", lambda *_: np.zeros(221)), mock.patch.object(N.Bench, "closes", lambda *_: 0.0), self.assertRaisesRegex(N.Stop, "not positive"):
            bench.full(r)


class Line(Case):
    def test_only_the_directors_line_for_exactly_this(self):
        for bad in ({"rules": "0" * 64}, {"program": "0" * 64}, {"events": "0" * 64}, {"choice": "0" * 64}, {"times": 0}, {"times": 2}, {"rec": {"schema": "x"}}, {"rec": {"rules": "x"}},
                    {"rec": {"code_sha256": {}}}, {"rec": {"chosen": None}}, {"rec": {"chosen": "own"}}):
            self.choose(**bad)
            with mock.patch.object(N, "unfold", side_effect=AssertionError("went on")):
                rc, text = self.said("unfold", self.d / "x.npz")
            self.assertEqual((rc, text[:4]), (3, "STOP"), bad)
        self.choose("3x3x3")
        self.assertEqual(N.allowed(self.line, self.choice), ("3x3x3", "a" * 64))

    def test_a_changed_program_stops(self):
        for path in N.CODE:
            with self.subTest(path), mock.patch.dict(N.CODE, {path: "0" * 64}):
                self.assertIn(Path(path).name, self.said("unfold", self.d / "x.npz")[1])


class Read(Case):
    def setUp(self):
        super().setUp()
        rng = np.random.default_rng(1)
        self.fine = {n: 1 + rng.random(65856) for n in N.NAMES}                               # OmniFold's results on the fine grid
        self.true = {n: 1 + rng.random(65856) for n in N.NAMES}
        self.U = M.bin_sums(EDGES, CELLS)
        self.ibu = {n: self.U @ x * (1 + 0.1 * rng.random(205)) for n, x in self.true.items()}
        self.sums = {n: np.arange(1.0 if n == F.FULL else 8.0) for n in N.NAMES}

    def write_mine(self, **meta):
        (self.d / "mine.npz").unlink(missing_ok=True)
        arrays = {f"{n}__{k}": v for n in N.NAMES for k, v in {"ibu": self.ibu[n], "truth": self.U @ self.true[n], "xtrue_flat": self.true[n], "sums": self.sums[n], "empty": np.array(3)}.items()}
        T.write_npz(self.d / "mine.npz", arrays, {"schema": "ibu5-truths/1", "rules": M.RULES, "code_sha256": N.code(), "grid": "2x2x2", "choice": T.file_sha(self.choice)} | meta)

    def go(self, name="read.json", change=lambda n, x: x):
        with mock.patch.object(N, "omnifold", lambda n, a, sha: change(n, (self.fine[n], self.true[n], self.sums[n]))):
            return self.said("read", self.d / name)

    def test_the_numbers(self):
        self.write_mine()
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        self.assertNotIn("0.", text)
        rec, d = json.loads((self.d / "read.json").read_text()), {}
        for n in N.NAMES:
            of, true, ibu = self.U @ self.fine[n], self.U @ self.true[n], self.ibu[n]
            for key, a, b in (("omnifold_over_ibu", of, ibu), ("omnifold_over_truth", of, true), ("ibu_over_truth", ibu, true)):
                np.testing.assert_allclose(rec["truths"][n][key]["bins"], np.log(a / b), rtol=1e-9)
                self.assertAlmostEqual(rec["truths"][n][key]["total"], np.log(a.sum() / b.sum()), places=12)
                self.assertAlmostEqual(rec["sizes"][n][key]["rms_over_bins"], np.sqrt(np.mean(np.log(a / b) ** 2)), places=12)
                self.assertAlmostEqual(rec["sizes"][n][key]["largest"], np.abs(np.log(a / b)).max(), places=12)
            d[n] = np.append(np.log(of / ibu), np.log(of.sum() / ibu.sum()))
        every = np.array(list(d.values()))
        for k, want in (("lowest", every.min(0)), ("highest", every.max(0))):
            np.testing.assert_allclose([*rec["range"][k]["bins"], rec["range"][k]["total"]], want, rtol=1e-9)
        self.assertEqual(rec["true_bins_without_simulated_events"], dict.fromkeys(N.NAMES, 3))
        self.assertEqual(set(rec["same_simulated_data"].values()), {"equal bit by bit"})
        self.assertIn("never repeated", self.go()[1])

    def test_from_the_events_through_the_file_to_the_numbers(self):
        """`unfold` as it runs, its own file, then `read`; what comes out is the textbook's. OmniFold's files are stood in for by the file's own truth."""
        folders = []
        with mock.patch.object(F, "ratio", lambda name, folder: folders.append((name, str(folder))) or RATIO):
            rc, text = self.said("unfold", self.d / "mine.npz", ratio_dir="the-ratios")
        self.assertEqual((rc, set(folders)), (0, {(F.FULL, "the-ratios")}), text)
        with np.load(self.d / "mine.npz") as z:
            meta, mine = json.loads(str(z["meta"])), {k: z[k] for k in z.files if k != "meta"}
        self.assertEqual((meta["grid"], meta["choice"], meta["events"], meta["background"], meta["splits"]), ("2x2x2", T.file_sha(self.choice), T.EVENTS["v2"], T.BKG, N.HALVES))
        for name in ("ibu5_grid.py", "ibu5_truths.py"):
            self.assertEqual(meta["code_sha256"][f"nd-unfolding/ibu_5d/{name}"], T.file_sha(HERE / name))
        change = lambda n, _: (mine[f"{n}__xtrue_flat"], mine[f"{n}__xtrue_flat"], mine[f"{n}__sums"])  # noqa: E731
        self.fine = self.true = self.sums = dict.fromkeys(N.NAMES)
        rc, text = self.go(change=change)
        self.assertEqual(rc, 0, text)
        rec = json.loads((self.d / "read.json").read_text())
        for n in N.NAMES:
            r = F.weights(EVENTS, F.FULL, RATIO) if n == F.FULL else T.weights(EVENTS, T.hypothesis("mnvtune_v1" if n == "tilt" else n), n == "tilt")
            ibu, truth = by_hand("2x2x2", r, N.HALVES.get(n))
            np.testing.assert_allclose(rec["truths"][n]["ibu_over_truth"]["bins"], np.log(ibu / truth), rtol=0, atol=1e-9)
            np.testing.assert_allclose(rec["truths"][n]["omnifold_over_ibu"]["bins"], np.log(truth / ibu), rtol=0, atol=1e-9)

    def test_other_simulated_data_stop_the_reading(self):
        self.write_mine()
        for n, change in (("tilt", lambda x: (x[0], x[1] * (1 + 1e-9), x[2])), (F.FULL, lambda x: (x[0], x[1], x[2] + 1))):
            rc, text = self.go(change=lambda m, x, n=n, change=change: change(x) if m == n else x)
            self.assertEqual((rc, "CONTROL FAILED" in text, n in text, (self.d / "read.json").exists()), (3, True, True, False))

    def test_only_this_programs_file_in_this_grid(self):
        for meta in ({"grid": "3x3x3"}, {"choice": "0"}, {"code_sha256": {}}, {"rules": "0"}, {"schema": "x"}):
            self.write_mine(**meta)
            self.assertIn("not made by this program", self.go()[1])

    def test_omnifolds_files(self):
        a = argparse.Namespace(half_dir="h", tilt="t", closure_dir="c")
        with mock.patch.object(T, "omnifold", lambda *x: x):
            self.assertEqual(N.omnifold("tilt", a, "s"), ("tilt", 2170400, "h", ("t", "s")))
        meta = {"closure": True, "ratio_sha256": G.CLOSURE_RATIO[1], "iters": 5, "input_npz_sha256": T.EVENTS["v2"], "experiment": {"n_pseudo_rows": 7}}
        for change in ({}, {"closure": False}, {"ratio_sha256": "0"}, {"iters": 4}, {"input_npz_sha256": "0"}):
            with mock.patch.object(G.rn, "read_product", lambda *x, change=change: ([1.0], [2.0], [], meta | change)):
                if change:
                    with self.assertRaisesRegex(N.Stop, "isn't OmniFold's file"):
                        N.omnifold(F.FULL, a, "s")
                else:
                    self.assertEqual([x.tolist() for x in N.omnifold(F.FULL, a, "s")], [[1.0], [2.0], [7.0]])

    def test_inside_the_range(self):
        rec = {"range": {"lowest": {"bins": [-1.0, 0.0, 0.0], "total": -0.1}, "highest": {"bins": [1.0, 0.5, 0.5], "total": 0.1}}}
        self.assertEqual(N.inside(np.array([1.0, -1e-9, 0.6]), 0.1, rec), {"bins": 1, "of": 3, "total": True})
        self.assertEqual(N.inside(np.array([-1.0, 0.0, 0.2]), -0.11, rec), {"bins": 3, "of": 3, "total": False})


if __name__ == "__main__":
    unittest.main()
