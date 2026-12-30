"""Tests of pp_fit.py. PATH with LightGBM 4.6.0 (no scikit-learn needed): python -B -m unittest test_pp_fit[.Fast|.Whole]     Whole takes about 20 seconds"""
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import numpy as np

import local_lgbm
import pp_fit as F
import pp_lists as L

HERE = os.path.dirname(os.path.abspath(F.__file__))
TOOLS = F.Tools(HERE + "/carried", 2)
TOOLS.core.make_estimators = local_lgbm.make_estimators
FINE = [np.array(e) for e in L.FINE]


def events(n=6000, seed=3):
    """made-up events with all columns of pp_read.py"""
    ev = F.made_up(n, seed=seed)
    rng = np.random.default_rng(seed + 1)
    d = ev["detected"]
    ev["proton"] = rng.random(n) < .5
    kind = rng.integers(0, 3, n)
    for i, p in enumerate(F.PARTS):
        ev[p] = ev["pion"] & (kind == i)
    for t in F.TARGETS:
        names = [s for g in F.SIGN_GROUPS[t].values() for s in g]
        ev["signs_" + t] = np.array(names)
        for k, s in enumerate(names):
            v = np.where(rng.random(n) < np.where(ev[t], .6, .1), rng.random(n) + k, -1. if s in F.SCORES else 0.)
            ev[s] = np.where(d, v, -1.)
    ev["mc_run"], ev["mc_subrun"] = np.arange(n) // 1200, np.arange(n) // 30 % 40
    ev["definition"] = np.array("A")
    return ev


class Fast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = events()
        cls.s = F.Sample(TOOLS, cls.ev)

    def test_the_same_grid_as_the_other_programs(self):
        self.assertEqual([list(TOOLS.grid.FINE[a]) for a in F.AXES], [list(map(float, e)) for e in L.FINE])

    def test_bins(self):
        """each set's bin of a fine cell, by its edges in the file; no bin overlaps another"""
        rows = [r.split("\t") for r in open(HERE + "/carried/bins.tsv").read().splitlines()[1:]]
        rng = np.random.default_rng(0)
        for i in rng.integers(0, TOOLS.label["cells16"].size, 300):
            k = np.unravel_index(i, TOOLS.grid.fine_shape())
            mid = [(FINE[a][k[a]] + FINE[a][k[a] + 1]) / 2 for a in range(5)]
            for s in F.SETS:
                hit = [r[1] for r in rows if r[0] == s and all(float(r[2 + 2 * a]) < mid[a] < float(r[3 + 2 * a]) for a in range(5))]
                got = TOOLS.label[s][i]
                self.assertEqual(hit, [TOOLS.names[s][got]] if got >= 0 else [])
        self.assertTrue((TOOLS.label["eavail_W"] >= 0).all())
        text = open(HERE + "/carried/bins.tsv").read()
        t = F.Tools.__new__(F.Tools)
        t.grid = TOOLS.grid
        lines = text.splitlines()
        for bad, words in ((text.replace("\t4.5\t", "\t4.4\t"), "edge"), ("\n".join(lines[:-1]), "33 bins"), ("\n".join(lines[:2] + lines[1:2] + lines[3:]), "overlaps"),
                           ("\n".join(lines[:-1] + [lines[-1].rsplit("\t", 1)[0] + "\t0.0"]), "isn't positive")):
            with self.assertRaisesRegex(F.Stop, words):
                t.read_bins(bad)

    def test_bins_sum(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for f in os.listdir(HERE + "/carried"):
            if os.path.isfile(HERE + "/carried/" + f):
                shutil.copy(HERE + "/carried/" + f, d)
        open(d + "/bins.tsv", "a").write("\n")
        with self.assertRaisesRegex(F.Stop, "another sha256"):
            F.Tools(d, 2)

    def test_factors(self):
        fine, change = np.array([0, 0, 0, 2, 2, 3, 3]), np.array([1, 0, 0, 1, 1, 0, 0])
        w = np.array([1., 2., 3., 1., 5., 2., 0.])
        out = F.factors(change, w, fine, 5)
        k = 6 / 6.3
        np.testing.assert_allclose(out, [1.3 * k, k, k, 1, 1, 1, 1], rtol=1e-14)
        out = F.factors(-change, w, fine, 5)
        self.assertAlmostEqual(out[0] / out[1], 1 / 1.3, 14)
        self.assertAlmostEqual((out * w)[:3].sum(), 6, 12)
        with mock.patch.object(F.np, "divide", lambda a, b, out, where: np.where(where, 1.0, out)), self.assertRaisesRegex(F.Stop, "control 3"):
            F.factors(change, w, fine, 5)

    def test_halves(self):
        s = self.s
        self.assertEqual(s.n_blocks, 200)
        a, b = s.half(1), s.half(2)
        for h in (a, b):
            per = {}
            for r, sub, x in zip(self.ev["mc_run"], self.ev["mc_subrun"], h):
                per.setdefault((int(r), int(sub)), set()).add(bool(x))
            self.assertTrue(all(len(v) == 1 for v in per.values()))
            self.assertTrue(.35 < h.mean() < .65)
        self.assertTrue((a != b).any())
        self.assertTrue((a == s.half(1)).all())

    def test_half_of_the_events(self):
        s = self.s
        a, b = s.parts(3)
        c, d = s.parts(3, True)
        self.assertTrue((a == s.half(3)).all() and (b == ~a).all())
        self.assertFalse((c & ~a).any() or (d & ~b).any())
        self.assertTrue(.35 < (c | d).mean() < .65)
        self.assertEqual(len(np.unique(s.block[c | d])) + len(np.unique(s.block[~(c | d)])), s.n_blocks)      # whole blocks
        e, f = s.parts(4, True)
        self.assertTrue(((e | f) != (c | d)).any())                      # another half of the blocks in each division
        w = s.data_weight("pion", 3, "up", True)
        self.assertTrue((w[~d] == 1).all())
        self.assertAlmostEqual((w * s.w_truth)[d].sum(), s.w_truth[d].sum(), 8)
        self.assertGreater(w[d].std(), .01)
        seen = {}

        def loop(gen, reco, data, pass_reco, *a, **kw):
            seen.update(n=gen.shape[0], data=data.shape[0], w=kw["measured_weights"])
            return None, np.ones(gen.shape[0])
        with mock.patch.object(TOOLS.core, "omnifold_loop", loop):
            cells, _ = s.unfold(("pion", 3, "signs", "up", 5, "half"))
        self.assertEqual((seen["n"], seen["data"]), (c.sum(), (d & s.detected).sum()))
        np.testing.assert_array_equal(seen["w"], (s.w_reco * w)[d & s.detected])
        self.assertAlmostEqual(cells.sum(), s.w_truth[c].sum(), 8)
        self.assertAlmostEqual(F.GROW, 2.0565, 4)

    def test_data_weight(self):
        s, h = self.s, self.s.half(3)
        self.assertTrue((s.data_weight("pion", 3, "none") == 1).all())
        for change, who, f in (("up", "pion", 1.3), ("down", "pion", 1 / 1.3), ("positive:up", "positive", 1.3), ("neutral_only:down", "neutral_only", 1 / 1.3), ("negative_only:up", "negative_only", 1.3)):
            w = s.data_weight("pion", 3, change)
            self.assertTrue((w[h] == 1).all())
            for c in np.argsort(-np.bincount(s.fine[~h]))[:60]:                    # the fullest cells
                m = ~h & (s.fine == c)
                self.assertAlmostEqual((w * s.w_truth)[m].sum(), s.w_truth[m].sum(), 9)
                x, y = w[m & self.ev[who]], w[m & ~self.ev[who]]
                if x.size and y.size:
                    np.testing.assert_allclose(x / y[0], f, rtol=1e-12)
                    np.testing.assert_allclose(y, y[0], rtol=1e-12)               # the other pions don't change
        w = s.data_weight("proton", 3, "up")
        m = ~h & (s.fine == np.bincount(s.fine[~h & self.ev["proton"]]).argmax())
        self.assertGreater(w[m & self.ev["proton"]].min(), w[m & ~self.ev["proton"]].max())

    def test_the_loop_gets_what_the_rule_says(self):
        s, h, d = self.s, self.s.half(2), self.ev["detected"]
        seen = {}

        def loop(gen, reco, data, pass_reco, pass_truth, pass_data, n, kind, **kw):
            seen.update(gen=gen, reco=reco, data=data, pass_reco=pass_reco, n=n, kind=kind, both=(pass_truth.all(), pass_data.all(), pass_data.size), **kw)
            return None, np.arange(gen.shape[0]) % 7 + 1.
        with mock.patch.object(TOOLS.core, "omnifold_loop", loop):
            cells, bins = s.unfold(("proton", 2, "signs", "down", 3))
        np.testing.assert_array_equal(seen["gen"], np.column_stack([self.ev["true"], self.ev["proton"]])[h])
        signs = np.column_stack([self.ev["proton_score"], self.ev["largest_second_proton_score"]])
        np.testing.assert_array_equal(seen["reco"], np.column_stack([self.ev["measured"], signs])[h])
        np.testing.assert_array_equal(seen["data"], np.column_stack([self.ev["measured"], signs])[~h & d])
        np.testing.assert_array_equal(seen["pass_reco"], d[h])
        self.assertEqual((seen["n"], seen["kind"], seen["seed"], seen["both"]), (3, "lgbm", 42, (True, True, int((~h & d).sum()))))
        np.testing.assert_array_equal(seen["MCgen_weights"], self.ev["w_truth"][h])
        np.testing.assert_array_equal(seen["MCreco_weights"], self.ev["w_reco"][h])
        np.testing.assert_allclose(seen["measured_weights"], (self.ev["w_reco"] * s.data_weight("proton", 2, "down"))[~h & d])
        w = (np.arange(h.sum()) % 7 + 1.) * self.ev["w_truth"][h]
        want, want16, wantq = np.zeros((7, 2)), np.zeros(16), np.zeros(34)
        for t, p, x in zip(self.ev["true"][h].astype(float), self.ev["proton"][h], w):
            want[np.searchsorted(FINE[2], t[2], side="right") - 1, int(p)] += x
            i = np.ravel_multi_index([np.searchsorted(FINE[a], t[a], side="right") - 1 for a in range(5)], TOOLS.grid.fine_shape())
            if TOOLS.label["cells16"][i] >= 0:                      # the sixteen regions don't cover everything
                want16[TOOLS.label["cells16"][i]] += x
            if TOOLS.label["eavail_q3"][i] >= 0:
                wantq[TOOLS.label["eavail_q3"][i]] += x
        np.testing.assert_allclose(cells, want)
        np.testing.assert_allclose(bins["cells16"], want16)
        np.testing.assert_allclose(bins["eavail_q3"], wantq)

    def test_signs(self):
        s = self.s
        p = [n for g in F.SIGN_GROUPS["pion"].values() for n in g]
        for inputs, names in (("signs", p), ("both sets", p + list(F.SCORES[2:])), ("only track", ["pion_score", "largest_pion_fit_score"])):
            np.testing.assert_array_equal(s.signs("pion", inputs), np.column_stack([self.ev[n] for n in names]))
        self.assertEqual(s.signs("pion", "none").shape, (6000, 0))
        np.testing.assert_array_equal(s.signs("proton", "true answer")[:, 0], self.ev["proton"])

    def test_groups_and_shuffling(self):
        s, h, d = self.s, self.s.half(1), self.ev["detected"]
        with TOOLS.settings():
            s.make_groups("pion")
        g = s.groups["pion"]
        self.assertEqual(len(g), 200)
        self.assertEqual(sorted(np.concatenate(g)), np.flatnonzero(d).tolist())
        self.assertLessEqual(max(map(len, g[:100])) - min(map(len, g[:100])), 1)
        self.assertTrue(all((h[x] == (k < 100)).all() for k, x in enumerate(g)))
        share = [self.ev["pion"][x].mean() for x in g[:100]]             # the groups follow the probability of a pion
        self.assertLess(np.mean(share[:20]), .25)
        self.assertGreater(np.mean(share[-20:]), .85)
        x, y, z = s.signs("pion", "signs"), s.signs("pion", "shuffled 1"), s.signs("pion", "shuffled 2")
        self.assertTrue((y != x).any() and (y != z).any())
        np.testing.assert_array_equal(y[~d], x[~d])
        for i in g[::20]:
            self.assertEqual(sorted(map(tuple, y[i])), sorted(map(tuple, x[i])))
        np.testing.assert_array_equal(x, s.signs("pion", "signs"))

    def test_groups_by_hand(self):
        """the fit sees the simulation's detected events only, with w_reco; the proton's groups follow the proton"""
        seen = []

        class Fit:
            def fit(self, x, y, sample_weight):
                seen.append((x, y, sample_weight))

            def predict_proba(self, x):
                return np.column_stack([1 - x[:, 0], x[:, 0]])
        s, m = F.Sample(TOOLS, self.ev), self.s.half(1) & self.ev["detected"]
        with mock.patch.object(TOOLS.core, "make_estimators", lambda kind, n, seed: (Fit(), None, None)):
            s.make_groups("proton")
        x, y, w = seen[0]
        np.testing.assert_array_equal(x, self.ev["measured"][m])
        np.testing.assert_array_equal(y, self.ev["proton"][m])
        np.testing.assert_array_equal(w, self.ev["w_reco"][m])
        pt = self.ev["measured"][:, 0]
        self.assertTrue(all(pt[a].max() <= pt[b].min() for a, b in zip(s.groups["proton"][:99], s.groups["proton"][1:100])))

    def test_recovered(self):
        true = {"none": np.full((7, 2), 10.), "up": np.full((7, 2), 10.) + [-1, 1], "down": np.full((7, 2), 10.) - [-1, 1]}
        found = {k: 100 + v for k, v in true.items()}
        self.assertAlmostEqual(F.recovered(found, true)[0], 1, 12)
        found["up"] = found["none"] + np.array([-.5, .5])
        found["down"] = found["none"].copy()
        r, share = F.recovered(found, true)
        self.assertAlmostEqual(r, .25, 12)                                # 0.5 and 0
        np.testing.assert_allclose(share, .25)
        found["up"] = found["none"] + np.array([0, 1.])                   # half of the cells right: R = 0.5, though the share with is 1
        self.assertAlmostEqual(F.recovered(found, true)[0], .25, 12)
        self.assertAlmostEqual(F.recovered(found, true)[1][0], .5, 12)

    def test_verdict(self):
        v = lambda r, s, c, t, far=None, far_s=0: F.verdict(r, s, c, t, r if far is None else far, far_s).split(":")[0]
        for a, want in (((.60, .013, .05, .95), "GOOD ENOUGH TO GO ON"), ((.60, .014, .05, .95), "TOO CLOSE TO THE LIMIT TO CALL"), ((.50, .021, .05, .95), "TOO CLOSE TO THE LIMIT TO CALL"),
                        ((.50, .019, .05, .95), "THE DETECTOR SAYS SOMETHING, BUT NOT ENOUGH"), ((.09, .01, .05, .95), "NOTHING BEYOND THE FIVE QUANTITIES"),
                        ((.105, .01, .05, .95), "THE DETECTOR SAYS SOMETHING, BUT NOT ENOUGH"), ((.70, .001, .66, .95), "NOTHING BEYOND THE FIVE QUANTITIES"), ((.70, .001, .05, .89), "NO VERDICT"),
                        ((.70, .001, .05, float("nan")), "NO VERDICT"), ((.50, .01, .05, .95, .54, .006), "THE DETECTOR SAYS SOMETHING, BUT NOT ENOUGH"),
                        ((.50, .01, .05, .95, .54, .007), "TOO CLOSE TO THE LIMIT TO CALL"), ((.50, .01, .05, .95, .60, .001), "TOO CLOSE TO THE LIMIT TO CALL"),
                        ((.55, .01, .05, .95, .50, .001), "TOO CLOSE TO THE LIMIT TO CALL"), ((.60, .013, .05, .95, .50, .02), "GOOD ENOUGH TO GO ON")):
            self.assertEqual(v(*a), want, a)

    def test_tasks(self):
        for t, n in (("pion", 109), ("proton", 100)):
            x = F.tasks(self.s, t)
            self.assertEqual((len(x), len(set(x))), (n, n))
        s = F.Sample(TOOLS, {**self.ev, "signs_proton": np.array(["proton_score"])})
        self.assertFalse([k for k in F.tasks(s, "proton") if k[2].startswith("only")])
        s = F.Sample(TOOLS, {**self.ev, "signs_proton": np.array([], dtype="U4")})
        self.assertFalse([k for k in F.tasks(s, "pion") if k[2] == "both sets"])

    def judged(self, find, target="pion", sample=None, letter="A", spoil=None):
        """judge() with invented unfoldings that find the share find(task) of the true change"""
        s, got = sample or self.s, {}
        rng = np.random.default_rng(1)
        size = {k: rng.uniform(50, 90, n) for k, n in F.SETS.items()}
        for k in F.tasks(s, target):
            t, div, inputs, change = k[:4]
            small = k[5:] == ("half",)
            data = s.parts(div, small)[1]
            true = lambda c: s.cells(t, (s.w_truth * s.data_weight(t, div, c, small))[data], data)
            up = {"none": 0, "up": 1, "down": -1}[change.rpartition(":")[2]]
            bins = {n: v * (1 + up * TOOLS.sigma[n] * ({"signs": .3, "none": .1}.get(inputs, 0) if n == "eavail_W" else {"signs": .2}.get(inputs, .15))) for n, v in size.items()}
            got[k] = (500 + 1.1 * true("none") + find(k) * (true(change) - true("none")), bins)
        if spoil:
            spoil(got)
        out = []
        F.judge(s, target, got, lambda *f: out.append("\t".join(map(str, f))), letter)
        return out

    def test_judge(self):
        def find(k):
            t, d, inputs, change, n = k[:5]
            if k[5:] == ("half",):
                return .65 + .02 * (d % 2)
            if inputs == "signs":
                return {3: .3, 10: .8}[n] if n != 5 else {"": .70 + .01 * (d % 2), "neutral_only": .2, "positive": .6, "negative_only": .5}[change.rpartition(":")[0]]
            return {"true answer": .95, "none": .06, "both sets": .75, "only track": .4, "only late electrons": .5, "only separate deposits": .3}.get(inputs) or .01 * int(inputs[9:])
        out = self.judged(find)
        text = "\n".join(out)
        self.assertIn("O\tpion\tGOOD ENOUGH TO GO ON\tasked: a pion", text)
        self.assertIn("signs\tR=0.7050\ts=0.0053\tR-3s=0.6890\tR+3s=0.7210\tdivisions=0.710,0.700,0.710", text)
        far = [.70 + .01 * (d % 2) + 2.0565 * (.05 - .01 * (d % 2)) for d in range(1, 9)]
        self.assertIn("signs, half of the events\tR=0.6600\tdivisions=0.670,0.650", text)
        self.assertIn("signs, estimate for all twelve periods\tR=%.4f\ts=%.4f\tR+3s=%.4f" % (np.mean(far), np.std(far, ddof=1), np.mean(far) + 3 * np.std(far, ddof=1)), text)
        self.assertIn("chance=0.1000\tnone=0.0600\tbest_shuffled=0.1000\tshuffled=0.010,0.020", text)
        for a, b in (("true answer", .95), ("both sets", .75), ("only track", .4), ("only late electrons", .5), ("only separate deposits", .3), ("signs, 3 iterations", .3), ("signs, 10 iterations", .8),
                     ("signs, first division", .71), ("only events changed: neutral_only", .2), ("only events changed: positive", .6), ("only events changed: negative_only", .5)):
            self.assertIn("R\tpion\t%s\tR=%.4f" % (a, b), text)
        b = [x.split("\t") for x in out if x.startswith("B")]
        self.assertEqual([x[2] for x in b][:2], ["E_avail 0-0.1", "E_avail 0.1-0.2"])
        some = [x for x in b if x[4] != "true_change=0.0000"]                # among 6,000 events, some bins hold only one kind
        self.assertGreater(len(some), 4)
        self.assertTrue(all(x[5:9] == ["found: signs=0.705", "none=0.060", "shuffled=0.055", "true answer=0.950"] for x in some), b)
        s, h = self.s, ~self.s.half(1)
        for k, x in enumerate(b):
            m = h & (s.eavail == k)
            self.assertEqual(x[3], "with=%.4f" % (s.w_truth[m & self.ev["pion"]].sum() / s.w_truth[m].sum()))
            up = s.w_truth * s.data_weight("pion", 1, "up")
            c = (up[m & self.ev["pion"]].sum() - s.w_truth[m & self.ev["pion"]].sum()) / s.w_truth[m].sum()
            self.assertEqual((x[4], x[9]), ("true_change=%.4f" % c, "hardly any change to find" if c < .01 else ""))
        self.assertIn("D\tpion\teavail_W\tsigns\trms=0.3000\tlargest=0.300", text)
        self.assertIn("D\tpion\teavail_W\tnone\trms=0.1000", text)
        self.assertIn("D\tpion\teavail_W\tNAMED", text)
        self.assertEqual(text.count("NAMED"), 1)
        d, p, w = self.ev["detected"], self.ev["pion"], self.ev["w_truth"]
        self.assertIn("detected\twith=%.4f\twithout=%.4f" % (w[p & d].sum() / w[p].sum(), w[~p & d].sum() / w[~p].sum()), text)

    def test_judge_other_ways(self):
        flat = lambda k: {"true answer": .95, "signs": .4}.get(k[2], .05)
        grows = lambda k: .4 if k[5:] == ("half",) else {"true answer": .95, "signs": .5}.get(k[2], .05)       # 0.71 with all periods
        self.assertIn("O\tpion\tTOO CLOSE", "\n".join(self.judged(grows)))
        text = "\n".join(self.judged(flat, "proton"))
        self.assertIn("O\tproton\tTHE DETECTOR SAYS SOMETHING, BUT NOT ENOUGH\tasked: a proton above 110 MeV", text)
        self.assertIn("below 0.56", text)
        self.assertNotIn("only events changed", text)
        self.assertIn("asked: a meson, a strange or charmed baryon, or a photon above 10 MeV", "\n".join(self.judged(flat, letter="B")))
        none = lambda k: {"true answer": .95, "none": .5, "signs": .52}.get(k[2], .05)            # no signs at all find as much
        self.assertIn("O\tpion\tNOTHING BEYOND", "\n".join(self.judged(none)))

        eight = lambda k: {"true answer": .95, "signs": .575 if k[1] == 1 else .60}.get(k[2], .05)     # the mean of the eight counts, not the first
        self.assertIn("O\tpion\tGOOD ENOUGH", "\n".join(self.judged(eight)))

        def other_cell(got):
            got["pion", 1, "signs", "none", 5, "again"][0][3, 1] += 1e-9

        def other_bin(got):
            got["pion", 1, "signs", "none", 5, "again"][1]["eavail_q3"][5] += 1e-9
        for spoil in (other_cell, other_bin):
            with self.assertRaisesRegex(F.Stop, "control 4"):
                self.judged(flat, spoil=spoil)

    def test_appears(self):
        s, ev = self.s, self.ev
        got = {x[0]: x[1:] for x in F.appears(s, "pion")}
        fine = {i: TOOLS.grid.fine_index(ev["measured"][i:i + 1].astype(float))[0] for i in np.flatnonzero(ev["detected"])}
        for name in ("n_blobs", "pion_score"):
            a, b, x, y = ({} for _ in range(4))
            for i, c in fine.items():
                if c < 0:
                    continue
                there = ev[name][i] > (-.5 if name == "pion_score" else 0)
                n, m = (a, x) if ev["pion"][i] else (b, y)
                n[c] = n.get(c, 0) + ev["w_reco"][i]
                m[c] = m.get(c, 0) + ev["w_reco"][i] * there
            both = [c for c in a if c in b]
            total = sum(a[c] for c in both)
            want = sum(x[c] for c in both) / total, sum(a[c] * y[c] / b[c] for c in both) / total, 1 - total / sum(a.values())
            np.testing.assert_allclose(got[name], want, atol=1e-12)
            self.assertTrue(.5 < want[0] < .7 and .03 < want[1] < .2)

    def test_stops_of_the_sample(self):
        for key, change, words in (("true", lambda x: np.where(np.arange(6000)[:, None] == 5, 200, x), "outside the fine grid"), ("mc_run", lambda x: x * 0, "too few")):
            with self.assertRaisesRegex(F.Stop, words):
                F.Sample(TOOLS, {**self.ev, key: change(self.ev[key])})


class Whole(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.log = []

    def go(self, ev, **patches):
        with open(self.d + "/ev.npz", "wb") as fh:
            np.savez(fh, **ev)
        out = self.d + "/%d.txt" % len(os.listdir(self.d))
        with mock.patch.multiple(F, DIVISIONS=(1, 2), SHUFFLES=(1, 2), **patches):
            rc = F.run(self.d + "/ev.npz", HERE + "/carried", out, 2, 2, 20000, self.log.append)
        with open(out) as fh:
            text = fh.read()
        self.assertTrue(text.startswith("== PP-FIT v1\n") and text.endswith("== PP-FIT-END rc=%d\n" % rc))
        return rc, text

    def test_from_file_to_file(self):
        ev = events(20000)
        ev["mc_run"] = np.arange(20000) // 4000
        ev["mc_subrun"] = np.arange(20000) // 100 % 40
        ev["signs_proton"] = np.array([], dtype="U4")
        with mock.patch.object(F, "control_5"):               # it needs 720,000 events to pass; test_control_5 and c5_whole.py cover it
            rc, text = self.go(ev)
        self.assertEqual(rc, 0, text)
        self.assertIn("O\tproton\tNO VERDICT: none of its branches is filled", text)
        self.assertIn("\tsettings=2\n", text)
        r = {m[1]: float(m[2]) for m in re.finditer(r"R\tpion\t([^\t]+)\tR=([-\d.]+)", text)}
        self.assertGreater(r["true answer"], .2)               # so few events scatter a lot
        self.assertGreater(r["signs"], .2)
        self.assertFalse(any("GOOD" in x or "R=" in x for x in self.log))            # the log names no result

    def test_stops(self):
        def judged_then_stopped(sample, target, got, emit, letter):
            emit("O", target, "GOOD")                     # a result that was already there must not be written
            raise F.Stop("control 4")

        ev = events(8000)
        for patches, words in ((dict(LIGHTGBM="4.6.1"), "LightGBM 4.6.0, not 4.6.1"), (dict(TRUTH=.999), "control 5"), (dict(judge=judged_then_stopped), "control 4"),
                               (dict(BINS_SHA="0"), "another sha256")):
            with mock.patch.object(F, "unfold_all", (lambda s, todo, w: self.quick(s, todo)) if "judge" in patches else F.unfold_all):
                rc, text = self.go(ev, **patches)
            self.assertEqual(rc, 1)
            self.assertIn(words, text)
            self.assertIn("nothing is read", text)
            self.assertNotIn("\nO\t", text)
            self.assertNotIn("\nR\t", text)

    @staticmethod
    def quick(s, todo):
        """unfoldings that find a fixed share"""
        out = {}
        for k in todo:
            data = s.parts(k[1])[1]
            true = lambda c: s.cells(k[0], (s.w_truth * s.data_weight(k[0], k[1], c))[data], data)
            out[k] = (true("none") + {"true answer": .95, "signs": .5}.get(k[2], .05) * (true(k[3]) - true("none")), {n: np.ones(m) for n, m in F.SETS.items()})
        return out

    def test_control_5_reads_each_part(self):
        for share, ok in (({"true answer": .95, "signs": .5, "none": .05, "shuffled 1": .06}, True), ({"true answer": .89, "signs": .5, "none": .05, "shuffled 1": .06}, False),
                          ({"true answer": .95, "signs": .5, "none": .05, "shuffled 1": .11}, False), ({"true answer": .95, "signs": .055, "none": .05, "shuffled 1": .06}, False),
                          ({"true answer": .95, "signs": .96, "none": .05, "shuffled 1": .06}, False)):
            def fake(s, todo, w):
                out = {}
                for k in todo:
                    data = ~s.half(k[1])
                    true = lambda c: s.cells(k[0], (s.w_truth * s.data_weight(k[0], k[1], c))[data], data)
                    out[k] = (true("none") + share[k[2]] * (true(k[3]) - true("none")), {})
                return out
            with mock.patch.object(F, "unfold_all", fake), TOOLS.settings():
                if ok:
                    F.control_5(TOOLS, 1, lambda *f: None, 20000)
                else:
                    with self.assertRaisesRegex(F.Stop, "control 5"):
                        F.control_5(TOOLS, 1, lambda *f: None, 20000)

    def test_usage_and_no_overwriting(self):
        self.assertEqual(F.main(["--out", "x"]), 2)
        self.assertEqual(F.main(["--events", "x", "--carried", "y", "--out", "z", "--other", "1"]), 2)
        open(self.d + "/x", "w").close()
        with self.assertRaises(FileExistsError):
            F.run("a", "b", self.d + "/x")


if __name__ == "__main__":
    unittest.main()
