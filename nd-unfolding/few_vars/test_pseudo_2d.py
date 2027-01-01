#!/usr/bin/env python3
"""Tests of pseudo_2d.py on made-up events: is every number that both unfoldings use the same, and is everything else in its place?
    python3 -B test_pseudo_2d.py            (without LightGBM the last test is skipped; a stand-in unfolds)"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pseudo_2d as p  # noqa: E402
import s5e_deform  # noqa: E402
import s5e_trace  # noqa: E402

try:
    import lightgbm  # noqa: F401
    LGBM = True
except ImportError:
    LGBM = False
mc, toys, sp, lb, ll5d = p.mc, p.toys, p.sp, p.lb, p.ll5d
N, NB, SEED, STAT = 40000, 3000, 777001, 900
EDGES = [np.asarray(p.common.OUR_PT, float), np.array([1.5, 3., 5., 60.]), np.array([0., .4, 3.]), np.array([0., .8, 5.]), np.array([0., 1.8, 5.])]
SEEN = {}
OWN_LIST = p.HERE.parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/own139.json"


def made_up():
    g = np.random.default_rng(1)

    def events(n):
        return np.column_stack([g.gamma(2., .35, n), 1.5 + g.gamma(2., 2., n), g.exponential(.8, n), g.gamma(2., .6, n), .9 + g.exponential(.8, n)]).astype(np.float32)
    gen = events(N)
    reco = (gen * g.normal(1, .1, gen.shape)).astype(np.float32)
    truth, seen = g.random(N) < .95, g.random(N) < .8
    gen[np.flatnonzero(truth)[600:900], 3:] = -9999.             # events without a true q3 or W
    gen[~truth], reco[~seen] = -9999., -9999.
    w = np.where(truth, g.uniform(.2, .4, N), 0.)
    inputs = dict(MCgen=gen, MCreco=reco, measured=events(2000), pass_reco=seen, pass_truth=truth, w_truth=w, w_reco=np.where(seen, g.uniform(.2, .4, N), 0.), measured_weights=np.ones(2000),
                  flux=np.full(len(EDGES[0]) - 1, 6e-8), data_pot=1e21, n_nucleons=3e30, edges=EDGES)
    inputs["denom_nd"] = five_sums(inputs, w)
    bkg = dict(bkg_reco=events(NB), bkg_w=g.uniform(.1, .9, NB), bkg_nd=np.zeros(1))
    ratio = dict(axes=[2, 3, 4], edges=[e.tolist() for e in EDGES[2:]], shape_ratio=g.uniform(.6, 1.5, 8).tolist())
    return inputs, bkg, s5e_deform.ratio_weight(gen, EDGES, w, ratio, 1.), np.exp(.3 * g.normal(size=N))


def five_sums(i, w):
    m = i["pass_truth"]
    return np.histogramdd(i["MCgen"][m].astype(float), bins=EDGES, weights=w[m])[0]


INPUTS, BKG, R, FACTOR = made_up()
OWN = INPUTS["w_truth"] * FACTOR                                 # a variation's weights, every event with its own
UI = dict(INPUTS, w_truth=OWN, w_reco=INPUTS["w_reco"] * FACTOR, denom_nd=five_sums(INPUTS, OWN))
UB = dict(BKG, bkg_w=BKG["bkg_w"] * 1.1)


def stand_in(d, config, seed, threads, iters):
    """Instead of the unfolding: some push weights, then its own way from weights to a cross section."""
    m = d["pass_truth"]
    push = p.onc.omnifold_loop(d)[1]
    unf = np.histogramdd(d["MCgen"][m].astype(float), bins=d["edges"], weights=push * d["w_truth"][m])[0]
    own = np.histogramdd(d["MCgen"][m].astype(float), bins=d["edges"], weights=p.driver.completeness_weights(d)[m])[0]
    comp = np.divide(own, d["denom_nd"], out=np.zeros_like(own), where=d["denom_nd"] > 0)
    return p.driver.extract_cross_section_nd(unf, comp, d["flux"], float(d["data_pot"]), float(d["n_nucleons"]), d["edges"])[0], []


def stand_in_loop(d):
    x = d["MCgen"][d["pass_truth"]]
    push = 1 + .2 * np.sin(3 * x[:, 0]) + 1e-6 * d["measured_weights"].sum()
    SEEN["weights"] = (push * d["w_truth"][d["pass_truth"]]).astype(np.float32)
    return None, push


def stand_in_side(exp, seed, threads, refine, dtype):
    """Instead of the refinement: the observed events with their counts."""
    SEEN["dtype"] = dtype
    return exp["obs"].astype(np.float32), exp["obs_counts"].copy(), {}


def counts(exp):
    """{(pT, p-parallel): number} of the observed events; the two tell an event from the others. The clipping's experiment names an event twice."""
    out = {}
    for x, n in zip(exp["obs"][:, :2].tolist(), exp["obs_counts"].tolist()):
        out[tuple(x)] = out.get(tuple(x), 0.) + n
    return out


def template(exp, small, b, ub=BKG):
    n = np.full(NB, -1.)
    n[small] = exp["tmpl_w"] / ub["bkg_w"][small]
    return n


class Case(unittest.TestCase):
    def setUp(self):
        self.run = p.Run({"universes": {}}, None, {})
        self.run.composed = (UI, 1)                              # the made-up experiment is one variation; the tests below that add up many go through nature_inputs
        self.five, self.small = p.inside(BKG["bkg_reco"], EDGES)

    def stops(self, words, call, *a, **kw):
        with self.assertRaises((p.Stop, RuntimeError)) as e:
            call(*a, **kw)
        self.assertRegex(str(e.exception), words)


class Draws(Case):
    def test_a_simulated_experiment(self):
        five, x5 = mc.toy_experiment(INPUTS, BKG, UI, UB, R, SEED)
        with p.replaced(self.run):
            two, x2 = mc.toy_experiment(INPUTS, BKG, UI, UB, R, SEED)
        self.assertEqual((two["obs"].shape[1], two["MCgen"].shape[1], x2.shape, len(two["edges"])), (2, 2, (len(EDGES[0]) - 1, 3), 2))
        a, b = counts(five), counts(two)
        self.assertTrue(all(b.get(k) == v for k, v in a.items()))                            # every observed event of the five-variable test, with its number
        self.assertGreater(len(b), len(a))
        for k in ("w_truth", "w_reco"):                                                       # the simulated events, too
            np.testing.assert_array_equal(five[k], two[k])
        n = template(two, self.small, SEED)
        np.testing.assert_allclose(n[self.five], five["tmpl_w"] / BKG["bkg_w"][self.five], atol=1e-12)      # and the background template
        rest = self.small & ~self.five
        np.testing.assert_allclose(n[rest], np.random.default_rng(SEED + 30_000_000).poisson(1., int(rest.sum())), atol=1e-12)
        said = self.run.said
        self.assertEqual(said["seeds"], {"simulation": SEED + 10_000_000, "background": SEED + 20_000_000, "others": SEED + 30_000_000})
        self.assertEqual(said["background_rows"], {"five_variables": int(self.five.sum()), "only_fewer_variables": int(rest.sum())})
        self.assertEqual(said["observed_rows"]["five_variables"], five["obs"].shape[0])
        self.assertEqual(said["observed_five_sha256"], p.digest(five["obs_counts"].astype("<f8")))
        # the unfolding's own simulation is the central one, not the experiment's
        np.testing.assert_allclose(two["denom_nd"].sum(), INPUTS["w_truth"][self.in_two()].sum(), rtol=1e-12)

    def in_two(self):
        g = INPUTS["MCgen"].astype(float)
        return INPUTS["pass_truth"] & np.all([(g[:, k] >= EDGES[k][0]) & (g[:, k] <= EDGES[k][-1]) for k in (0, 1)], axis=0)

    def test_the_truth_by_hand(self):
        """The true cross section in two variables counts the events outside the other three's range and those without a true q3 or W, with the variation's weight and the tune's ratio."""
        with p.replaced(self.run):
            _, x = mc.toy_experiment(INPUTS, BKG, UI, UB, R, SEED)
        m = INPUTS["pass_truth"]
        h = np.histogramdd(INPUTS["MCgen"][m][:, :2].astype(float), bins=EDGES[:2], weights=(OWN * R)[m])[0]
        width = np.outer(np.diff(EDGES[0]), np.diff(EDGES[1]))
        np.testing.assert_allclose(x, h / (6e-8 * 1e21 * 3e30 * width) * 1e4, rtol=1e-12)
        self.assertEqual(int(np.sum(INPUTS["MCgen"][m][:, 3] < 0)), 300)

    def test_a_replica(self):
        for b in (5, 50):
            five = mc.stat_experiment(INPUTS, BKG, R, STAT, b)
            with p.replaced(self.run):
                two = mc.stat_experiment(INPUTS, BKG, R, STAT, b)
            a, c = counts(five), counts(two)
            self.assertTrue(all(c.get(k) == v for k, v in a.items()))
            for k in ("w_truth", "w_reco"):
                np.testing.assert_array_equal(five[k], two[k])
            np.testing.assert_array_equal(five["MCreco"][:, :2], two["MCreco"])               # the same shift of the coordinates
            np.testing.assert_allclose(template(two, self.small, b)[self.five], five["tmpl_w"] / BKG["bkg_w"][self.five], atol=1e-12)
            # the stream of the others: the data first, then the background
            others = np.random.default_rng(b + 30_000_000)
            ji, jb = p.num.jittered(INPUTS, BKG, 100 + b)
            rows, k = p.observed_rows(ji, jb, R, STAT)
            f, s = p.inside(rows, EDGES)
            np.testing.assert_array_equal(two["obs_counts"][~f[s]], others.poisson(k[s & ~f]))
            np.testing.assert_allclose(template(two, self.small, b)[self.small & ~self.five], others.poisson(1., int((self.small & ~self.five).sum())), atol=1e-12)
            self.assertEqual(self.run.said["seeds"], {"data": b, "simulation": b + 10_000_000, "background": b + 20_000_000, "others": b + 30_000_000})
            self.assertIn(p.driver.COMP_KEY, two)                                              # a replica's efficiency comes from the undrawn weights
        self.stops("isn't made here", self.run.stat_experiment, INPUTS, BKG, None, None, 1)

    def test_the_comparison_with_five_variables(self):
        for name, call in (("toy_experiment", lambda: mc.toy_experiment(INPUTS, BKG, UI, UB, R, SEED)[0]), ("stat_experiment", lambda: mc.stat_experiment(INPUTS, BKG, R, STAT, 7))):
            five = call()
            with p.replaced(self.run):
                plain = call()
            run = p.Run({"universes": {}}, None, {}, True)
            run.composed = (UI, 1)
            with p.replaced(run):
                two = call()
                self.assertTrue(all(getattr(m, k) == getattr(run, k) for m, k in p.PLACES))        # and afterwards the replacements are there again
            for k in ("obs", "obs_counts", "w_truth", "w_reco", "tmpl_w"):
                np.testing.assert_array_equal(plain[k], two[k])                                    # the comparison changes nothing
            self.assertNotIn("compared_with_five_variables", self.run.said)
            got = run.said["compared_with_five_variables"]
            self.assertEqual((got["observed_rows"], got["background_rows"], got["simulated_events"], len(got["same"])), (five["obs"].shape[0], five["tmpl_w"].size, N, 6))
            # each of the six kinds of number, changed in one event of the five-variable experiment
            for k in ("obs", "obs_counts", "w_truth", "w_reco", "MCreco", "tmpl_w"):
                def changed(*x, real=self.run.real[name], key=k):
                    out = real(*x)
                    e = out[0] if isinstance(out, tuple) else out
                    e[key] = np.array(e[key], copy=True)
                    e[key].reshape(-1)[0] += 1
                    return out
                bad = p.Run({"universes": {}}, None, {}, True)
                bad.real[name], bad.composed = changed, (UI, 1)
                with p.replaced(bad):
                    self.stops("not the five-variable test's numbers", call)

    def test_the_mean_experiment_and_a_variation(self):
        five, _ = mc.mean_experiment(INPUTS, BKG, R)
        with p.replaced(self.run):
            two, _ = mc.mean_experiment(INPUTS, BKG, R)
            varied = mc.with_mc(two, UI, UB)
        a, b = counts(five), counts(two)
        self.assertTrue(all(b.get(k) == v for k, v in a.items()))
        np.testing.assert_array_equal(varied["obs_counts"], two["obs_counts"])
        np.testing.assert_array_equal(varied["w_truth"], OWN)
        np.testing.assert_array_equal(varied["tmpl_w"], UB["bkg_w"][self.small])
        np.testing.assert_allclose(varied["denom_nd"].sum(), OWN[self.in_two()].sum(), rtol=1e-12)

    def test_the_clipping_experiment(self):
        g = np.random.default_rng(3)
        cp = {"signal_negative_lambda_sum_all": g.uniform(0, 3, N), "background_negative_lambda_sum_all": g.uniform(0, 3, NB)}
        five, _ = lb.clipmean_experiment(INPUTS, BKG, R, cp, "all")
        with p.replaced(self.run):
            two, x = lb.clipmean_experiment(INPUTS, BKG, R, cp, "all")
        a, b = counts(five), counts(two)
        self.assertTrue(all(abs(b[k] - v) < 1e-12 for k, v in a.items()))
        self.assertGreater(len(b), len(a))
        np.testing.assert_array_equal(self.run.truth[2], x)

    def test_missed_events_with_another_weight_are_refused(self):
        bank = np.where(INPUTS["pass_reco"], OWN, INPUTS["w_truth"])
        with p.replaced(self.run):
            wrong = dict(UI, w_truth=bank)
            self.run.composed = (wrong, 1)
            self.stops("truth denominator", mc.toy_experiment, INPUTS, BKG, wrong, UB, R, SEED)

    def a_sum_of(self, n, spoil=None):
        """An experiment from ll5d_b.nature_inputs itself: n variations in single precision, in cells that hold few events. ``spoil`` changes what one variation's file says."""
        edges = [EDGES[0], np.linspace(1.5, 60, 17), np.linspace(0, 3, 6), np.linspace(0, 5, 6), np.linspace(0, 5, 6)]
        x, t, single = INPUTS["MCgen"].astype(float), INPUTS["pass_truth"], lambda a: np.asarray(a, np.float32).astype(float)
        inputs = dict(INPUTS, edges=edges, denom_nd=np.histogramdd(x[t], bins=edges, weights=INPUTS["w_truth"][t])[0])
        world = dict(inputs=inputs, bkg=BKG, bank_cv={k: x[t][:, j] for j, k in enumerate(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"))}, tdw_ref=single(INPUTS["w_truth"][t]), flux=None)
        tags = [f"Made{i}_0" for i in range(n)]

        def load(tag):
            g = np.random.default_rng([3, tags.index(tag)])
            f = np.maximum(1 + .25 * np.sin(x[:, 0] * g.uniform(1, 9) + g.uniform(0, 6)) + g.normal(0, .1, N), 0)
            w = {"wt": single(INPUTS["w_truth"] * f), "wr": single(INPUTS["w_reco"] * f), "tdw": single(INPUTS["w_truth"] * f)[t], "bkgw": single(BKG["bkg_w"])}
            if spoil and tag == tags[-1]:
                spoil(w, t)
            return w, w
        self.run.compare, one = True, lambda tag: (self.run.seen.append(tag), load(tag))[1]      # as verified_weights notes it
        with p.replaced(self.run), mock.patch.object(lb, "nature_record", lambda *a: {}):
            ui, ub, _, _ = lb.nature_inputs(world, one, tags, R)
            return inputs, ui, ub, mc.toy_experiment(inputs, BKG, ui, ub, R, SEED)

    def test_a_sum_of_many_variations(self):
        """The stop of 1 January 2027: 38 variations added up, and their rounding with them."""
        real = p.cv.check_denominator
        inputs, ui, ub, (two, x) = self.a_sum_of(38)
        self.assertEqual(len(self.run.said["compared_with_five_variables"]["same"]), 6)
        self.stops("cells differ by more than 1e-06", p.chosen, ui, ub)                        # the check for one variation refuses it
        self.assertIs(p.cv.check_denominator, real)
        # the experiment itself is the one that comes out without any check
        with p.replaced(self.run), mock.patch.object(p, "check_of_a_sum", lambda *a: mock.patch.object(p.cv, "check_denominator", lambda *b: [])):
            free, y = mc.toy_experiment(inputs, BKG, ui, ub, R, SEED)
        np.testing.assert_array_equal(x, y)
        for k in ("obs", "obs_counts", "w_truth", "w_reco", "tmpl_w", "denom_nd"):
            np.testing.assert_array_equal(two[k], free[k])

    def test_the_number_belongs_to_one_experiment(self):
        """Two experiments one after the other, and then weights that nobody counted."""
        said, real = [], p.check_of_a_sum
        with mock.patch.object(p, "check_of_a_sum", lambda n, central: said.append(n) or real(n, central)):
            _, first, ub, _ = self.a_sum_of(38)
            inputs, second, _, _ = self.a_sum_of(3)
            self.assertEqual((said, len(self.run.seen)), ([38, 3], 41))
            with p.replaced(self.run):
                self.stops("aren't the ones whose variations were counted", mc.toy_experiment, inputs, BKG, first, ub, R, SEED)
                self.stops("aren't the ones whose variations were counted", mc.toy_experiment, inputs, BKG, dict(second), ub, R, SEED)
        for loads in (["A_0"], ["A_0", "B_0", "B_0"], ["A_0", "C_0"]):                           # one is missing, one twice, another one
            self.run = p.Run({"universes": {}}, None, {})
            self.run.real["nature_inputs"] = lambda w, load, tags, r: (self.run.seen.extend(loads), (UI, UB, {}, {}))[1]
            self.stops("were loaded, or others", self.run.nature_inputs, None, None, ["A_0", "B_0"], R)
            self.assertIsNone(self.run.composed[0])

    def test_each_limit_of_the_sum(self):
        """One limit at a time, just inside and just outside, for 38 variations in 400 cells."""
        def check(change, n=38, central=1., own=1.):
            d, c = np.full(400, float(own)), np.full(400, float(central))
            r = d.copy()
            change(r, d, c)
            with p.check_of_a_sum(n, c):
                p.cv.check_denominator(r, d)

        def pairs(k, by):                                        # k cells, up and down in turn, so that the sum stays
            return lambda r, d, c: r.__setitem__(slice(k), 1 + by * (-1.) ** np.arange(k))

        def put(*what):
            return lambda r, d, c: [x.__setitem__(0, v) for x, v in zip((r, d, c), what)]
        for inside, outside, words, more in (
                (pairs(400, 37e-6), pairs(102, 39e-6), "102 cells differ by more than 38 x 1e-06", {}), (pairs(100, 39e-6), pairs(102, 39e-6), "102 cells", {}),
                (pairs(400, .9e-6), pairs(102, 1.1e-6), "102 cells differ by more than 1 x 1e-06", {"n": 1}),
                (pairs(2, .9e-3), pairs(2, 1.1e-3), r"the largest by 0.0011 \(limit 0.001\)", {}), (lambda r, d, c: np.multiply(r, 1 + .9e-6, out=r), lambda r, d, c: np.multiply(r, 1 + 1.1e-6, out=r), "sums over all cells", {}),
                (put(3e-5, 1e-5, 1.), put(3e-5, 1e-5, 1e-5), "the largest by 2 ", {}),                                       # nearly cancelled: its central content is the measure, if there is any
                (put(1e-5, 0., 1.), put(1e-5, 0., 0.), "filled that is empty in both", {}), (put(1., 1., 1.), put(np.nan, 1., 1.), "sums over all cells", {})):
            with self.subTest(words):
                check(inside, **more)
                self.stops(words, check, outside, **more)
        with p.check_of_a_sum(2, np.ones(3)):
            self.stops("another shape", p.cv.check_denominator, np.ones(4), np.ones(4))

    def test_a_sum_with_a_fault_is_refused(self):
        def missed_events_keep_the_central_weight(w, t):
            k = t & ~INPUTS["pass_reco"]
            w["wt"][k] = INPUTS["w_truth"][k]

        def one_event_is_missing(w, t):
            w["wt"][np.flatnonzero(t)[7]] = 0.

        def one_percent_for_a_few(w, t):
            w["wt"][np.flatnonzero(t)[:20]] *= 1.01
        for spoil in (missed_events_keep_the_central_weight, one_event_is_missing, one_percent_for_a_few):
            with self.subTest(spoil.__name__):
                self.stops("not the file's truth denominator", self.a_sum_of, 38, spoil)
        self.assertEqual(p.cv.check_denominator.__name__, "check_denominator")

    def test_the_ranges(self):
        with mock.patch.object(sp, "fid_mask", lambda x, e: np.full(len(x), x.shape[1] == 5)):
            self.stops("outside the smaller one", p.inside, BKG["bkg_reco"], EDGES)

    def test_everything_is_put_back(self):
        before = [getattr(m, k) for m, k in p.PLACES]
        with contextlib.suppress(ZeroDivisionError), p.replaced(self.run):
            self.assertTrue(all(getattr(m, k) == getattr(self.run, k) for m, k in p.PLACES))
            1 / 0
        self.assertEqual(before, [getattr(m, k) for m, k in p.PLACES])


class Weights(Case):
    """The variations' weight files, small and made up."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        for x in ("bank", "det", "new"):
            (self.d / x).mkdir()
        g = np.random.default_rng(4)
        self.a = {"MaRES_0": {k: g.uniform(1, 2, 6 if k != "tdw" else 5).astype(np.float32) for k in ("wt", "wr", "bkgw", "tdw")},
                  "GEANT_Pion_0": {k: g.uniform(1, 2, 6).astype(np.float32) for k in ("wt", "wr", "bkgw")}}
        self.new = {k: g.uniform(1, 2, 6).astype(np.float32) for k in ("wt", "wr")}
        self.new["wr"][2] = np.nan
        files = {}
        for tag, x in self.a.items():
            for k, v in x.items():
                f = self.d / ("bank" if tag == "MaRES_0" else "det") / f"{tag}_{k}.npy"
                files[str(f)] = {"sha256": self.save(f, v)}
        self.world = {"pins": {"files": files}}
        self.args = types.SimpleNamespace(bank=self.d / "bank", detector_dir=self.d / "det")
        self.map = (6, np.array([1, 4]), np.array([3, 0]))
        self.want = self.a["MaRES_0"]["wt"].copy()
        self.want[[1, 4]] = self.a["MaRES_0"]["tdw"][[3, 0]]
        sha = lambda tag: files[str(self.d / ("bank" if tag == "MaRES_0" else "det") / f"{tag}_wt.npy")]["sha256"]  # noqa: E731
        self.own = {"universes": {"MaRES_0": {"kind": "own", "wt_sha256": sha("MaRES_0"), "own_wt_sha256": p.own139.npy_sha256(self.want)},
                                  "GEANT_Pion_0": {"kind": "detector", "wt_sha256": sha("GEANT_Pion_0"), "own_wt_sha256": None}}}
        self.made = {("GEANT_Pion_0", k): (self.d / "new" / f"GEANT_Pion_0_{k}.npy", self.save(self.d / "new" / f"GEANT_Pion_0_{k}.npy", v)) for k, v in self.new.items()}

    def save(self, f, v):
        np.save(f, v)
        return hashlib.sha256(f.read_bytes()).hexdigest()

    def load(self, tag, role, **kw):
        run = p.Run(kw.get("own", self.own), self.map, kw.get("made", self.made))
        run.role = role
        with mock.patch.object(ll5d.s5p_universe, "weight_keys", lambda d, tag: list(self.a[tag])), \
                mock.patch.object(mc, "universe_dir", lambda tag, bank, det: bank if tag == "MaRES_0" else det):
            return *run.verified_weights(self.world, self.args, tag), run

    def test_missed_events_get_their_own(self):
        for role in ("block", "toy"):
            keep, zero, run = self.load("MaRES_0", role)
            np.testing.assert_array_equal(keep["wt"], self.want)
            np.testing.assert_array_equal(zero["wt"], self.want)
            np.testing.assert_array_equal(zero["wr"], self.a["MaRES_0"]["wr"])                 # what the draws use stays
            self.assertEqual(run.seen, ["MaRES_0"])

    def test_detector_variations(self):
        """The coverage test's files, unless version 2's were asked for."""
        for role in ("block", "toy"):
            keep, zero, _ = self.load("GEANT_Pion_0", role, made={})
            for k in ("wt", "wr", "bkgw"):
                np.testing.assert_array_equal(keep[k], self.a["GEANT_Pion_0"][k])
                np.testing.assert_array_equal(zero[k], self.a["GEANT_Pion_0"][k])
        keep, zero, _ = self.load("GEANT_Pion_0", "block")
        np.testing.assert_array_equal(keep["wr"], self.new["wr"])
        np.testing.assert_array_equal(zero["wr"], np.nan_to_num(self.new["wr"], nan=0.))
        np.testing.assert_array_equal(zero["wt"], self.new["wt"])
        np.testing.assert_array_equal(zero["bkgw"], self.a["GEANT_Pion_0"]["bkgw"])
        self.stops("only for a variation", self.load, "GEANT_Pion_0", "toy")

    def test_refusals(self):
        change = lambda tag, **kw: {"universes": {**self.own["universes"], tag: {**self.own["universes"][tag], **kw}}}  # noqa: E731
        self.stops("another weight file", self.load, "MaRES_0", "toy", own=change("MaRES_0", wt_sha256="0" * 64))
        self.stops("aren't those of the earlier runs", self.load, "MaRES_0", "toy", own=change("MaRES_0", own_wt_sha256="0" * 64))
        path, _ = self.made["GEANT_Pion_0", "wt"]
        self.stops("not the recorded file", self.load, "GEANT_Pion_0", "block", made={**self.made, ("GEANT_Pion_0", "wt"): (path, "0" * 64)})
        short = self.save(path, self.new["wt"][1:])
        self.stops("another number of events", self.load, "GEANT_Pion_0", "block", made={**self.made, ("GEANT_Pion_0", "wt"): (path, short)})

    def test_the_list_of_detector_files(self):
        names = [f"GEANT_{a}_{i}_{k}.npy" for a in ("Pion", "Proton", "Neutron") for i in (0, 1) for k in ("wt", "wr")] + [f"MinosEfficiency_{i}_{k}.npy" for i in (0, 1) for k in ("wt", "wr")]
        rows = [f"/x/out/detector/{n}\t9\t{i:064x}" for i, n in enumerate(names)] + ["/x/out/period_PA_2v.npz\t9\t" + "f" * 64]
        raw = "\n".join(["path\tbytes\tsha256", *rows]).encode()
        got = p.detector_list(raw, hashlib.sha256(raw).hexdigest(), Path("/here"))
        self.assertEqual(got["MinosEfficiency_1", "wr"], (Path("/here/MinosEfficiency_1_wr.npy"), f"{15:064x}"))
        self.assertEqual(len(got), 16)
        self.stops("isn't at its sha256", p.detector_list, raw, "0" * 64, Path("/here"))
        less = "\n".join(["path\tbytes\tsha256", *rows[1:]]).encode()
        self.stops("names 15", p.detector_list, less, hashlib.sha256(less).hexdigest(), Path("/here"))
        other = raw.replace(b"GEANT_Pion_0_wt", b"GEANT_Kaon_0_wt")
        self.stops("not the 16", p.detector_list, other, hashlib.sha256(other).hexdigest(), Path("/here"))
        self.assertEqual({u for u, x in p.own139.read_list(OWN_LIST.read_bytes(), hashlib.sha256(OWN_LIST.read_bytes()).hexdigest())["universes"].items() if x["kind"] == "detector"}, set(p.DETECTOR))


class Items(Case):
    """ll5d_b.run_item itself, with made-up weights and a stand-in for the unfolding."""

    def world(self):
        return {"inputs": INPUTS, "bkg": BKG, "bank_cv": None, "tdw_ref": None, "flux": None, "groups": None}

    def item(self, role, item, truth="g18", made=None):
        a = types.SimpleNamespace(truth=truth, prep=None, threads=1, flux_constraint=None, clip_prep=None, expect_clip_prep_sha256=None)
        cp = {"signal_negative_lambda_sum_all": np.full(N, .5), "background_negative_lambda_sum_all": np.full(NB, .5)}
        with mock.patch.object(ll5d, "truths_r", lambda w, prep, ts: ({ts[0]: R}, {ts[0]: {"passes": True}})), \
                mock.patch.object(mc, "compose", lambda *x: (UI, UB, {"universes": [item]})), \
                mock.patch.object(lb, "nature_inputs", lambda w, load, tags, r: ([load(t) for t in tags], (UI, UB, {}, {"arrays": {}, "record": {}}))[1]), \
                mock.patch.object(p.Run, "verified_weights", lambda run, w, a, tag: run.seen.append(tag)), \
                mock.patch.object(toys, "flux_probabilities", lambda *x: None), mock.patch.object(mc, "via_noatime", lambda f, x: None), \
                mock.patch.object(toys, "draw_for_seed", lambda *x: {}), mock.patch.object(mc, "draw_universes", lambda d: ["Flux_3"]), \
                mock.patch.object(ll5d, "reading_draws", lambda d, r: d), mock.patch.object(lb, "read_clip_prep", lambda *x: cp):
            return p.two_variables({"universes": {}}, None, made or {})(a, self.world(), role, item)

    def stand_ins(self):
        return mock.patch.multiple(p.driver, unfold=stand_in), mock.patch.object(p.onc, "omnifold_loop", stand_in_loop), mock.patch.object(s5e_trace, "measured_side", stand_in_side), \
            mock.patch.object(sp, "refine", lambda feat, w, seed, threads, fn=None: (np.maximum(w, 0.), {}))

    def every_item(self):
        first = ll5d.layout("all")[2][0]
        reading = lb.READINGS[0]
        cases = {("central", "T"): True, ("seed", "T"): True, ("block", first): True, ("stat", "7"): False, ("toy", f"{reading}_{ll5d.TOY_SEEDS['g18'][0]}"): True, ("clipmean", "all"): True}
        for (role, item), has_truth in cases.items():
            with self.subTest(role=role):
                arrays, meta = self.item(role, item)
                self.assertEqual((arrays["xsec_flat"].size, arrays["side_xsec"].shape), ((len(EDGES[0]) - 1) * 3, (len(p.common.UNION_PT) - 1, 3)))
                self.assertEqual("side_xtrue" in arrays, has_truth)
                wide = np.diff(np.asarray(p.common.UNION_PT))[:, None] * np.diff(EDGES[1])
                total = lambda x: (x.reshape(-1, 3) * np.outer(np.diff(EDGES[0]), np.diff(EDGES[1]))).sum()  # noqa: E731
                self.assertAlmostEqual((arrays["side_xsec"] * wide).sum() / total(arrays["xsec_flat"]), 1, 6)
                if has_truth:
                    self.assertAlmostEqual((arrays["side_xtrue"] * wide).sum() / total(arrays["xtrue_flat"]), 1, 9)
                self.assertEqual((meta["two_variables"]["variables"], meta["two_variables"]["detector_weights"]), (["pt", "pz"], "five-variable test"))
                self.assertEqual(meta["two_variables"]["drawn"] is None, role in ("central", "seed", "block", "clipmean"))
                json.dumps(meta["two_variables"])

    def test_every_item(self):
        with contextlib.ExitStack() as s:
            for x in self.stand_ins():
                s.enter_context(x)
            self.every_item()
            arrays, meta = self.item("control", "central2d", "data")
            self.assertNotIn("side_xtrue", arrays)
            self.assertIs(SEEN["dtype"], np.float32)                                          # as version 2's central value
            self.assertEqual(meta["two_variables"]["w_sha256"], p.digest(SEEN["weights"]))
            self.stops("the only control", self.item, "control", "setA_b1", "data")
            made = {("GEANT_Pion_0", "wt"): None}
            self.assertEqual(self.item("block", "GEANT_Pion_0", made=made)[1]["two_variables"]["detector_weights"], "version 2")
            for role, item in (("block", "MaRES_0"), ("central", "T"), ("stat", "7"), ("toy", "GEANT_Pion_0")):
                self.stops("only for a detector variation", self.item, role, item, made=made)

    def test_the_comparison_belongs_to_draws(self):
        run_item = p.two_variables({"universes": {}}, None, {}, True)
        self.stops("has draws to compare", run_item, types.SimpleNamespace(), {}, "central", "T")

    def test_the_side_grid_by_hand(self):
        with contextlib.ExitStack() as s:
            for x in self.stand_ins():
                s.enter_context(x)
            arrays, meta = self.item("toy", f"{lb.READINGS[0]}_{ll5d.TOY_SEEDS['g18'][0]}")
        m = INPUTS["pass_truth"]
        ue = [np.asarray(p.common.UNION_PT, float), EDGES[1]]
        h = np.histogramdd(INPUTS["MCgen"][m][:, :2].astype(float), bins=ue, weights=(OWN * R)[m])[0]
        np.testing.assert_allclose(arrays["side_xtrue"], h / (6e-8 * 1e21 * 3e30 * np.outer(np.diff(ue[0]), np.diff(ue[1]))) * 1e4, rtol=1e-9)

    def test_a_wrong_product_is_refused(self):
        real = lb.run_item
        with contextlib.ExitStack() as s:
            for x in self.stand_ins():
                s.enter_context(x)
            for change, words in ((lambda a, m: ({**a, "xsec_flat": a["xsec_flat"] * 2}, m), "isn't the unfolding's"), (lambda a, m: ({**a, "xtrue_flat": a["xtrue_flat"] * 2}, m), "isn't the one")):
                with mock.patch.object(lb, "run_item", lambda *x: change(*real(*x))):
                    self.stops(words, self.item, "central", "T")
            with mock.patch.object(p, "chosen", lambda i, b: (i, b)):
                self.stops("before the choice", self.item, "central", "T")
            grid = p.fm.side_grid
            with mock.patch.object(p.fm, "side_grid", lambda *x: (*grid(*x)[:2], {"pass": False})):
                self.stops("doesn't sum to our bins", self.item, "central", "T")

    @unittest.skipUnless(LGBM, "no LightGBM here")
    def test_with_the_real_unfolding(self):
        import s5e_candidate
        s5e_candidate.install(toys.CONFIG)
        self.every_item()


class Command(Case):
    def go(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(io.StringIO()):
            return p.main(list(argv)), said.getvalue()

    def test_the_command(self):
        five, two = "pt,pz,eavail,q3,W", "pt,pz"
        self.assertEqual(self.go("--variables", two)[0], 2)
        with tempfile.TemporaryDirectory() as d:
            rest = ("--", "unfold", "--role", "toy", "--out")
            for argv, words in ((("--variables", five, *rest, d), "exists"), (("--variables", two, *rest, d + "/new"), "belong to two variables"),
                                (("--variables", two, "--own", "a", "--expect-own-sha256", "h", "--map", "m", "--detector-2d", "d", *rest, d + "/new"), "all three options"),
                                (("--variables", five, "--detector-2d", "d", "--detector-2d-list", "l", "--expect-detector-2d-list-sha256", "h", *rest, d + "/new"), "all three options"),
                                (("--variables", five, "--map", "x", *rest, d + "/new"), "belong to two variables"), (("--variables", five, "--compare-draws", *rest, d + "/new"), "in two variables")):
                rc, said = self.go(*argv)
                self.assertEqual(rc, 1)
                self.assertIn(words, said)
            seen, steps = [], []
            real, bound = lb.run_item, p.bind139.bound

            def ll5d_main(rest):
                seen.append((rest, lb.run_item is real, lb.TAG + " " + lb.SCHEMA, s5e_trace.unf_inputs.__qualname__ != "unf_inputs", lb.sa.INPUT_NPZ_SHA256[:8]))
                return 0
            with mock.patch.object(lb, "main", ll5d_main), mock.patch.object(p.bind139, "bound", lambda step: steps.append(step) or bound(step)):
                for role in ("toy", "block"):
                    self.assertEqual(self.go("--variables", five, "--", "unfold", "--role", role, "--out", d + "/new")[0], 0)
                m = {"map": {"sha256": "x"}}
                with mock.patch.object(p.own139, "read_list", lambda *a: m), mock.patch.object(p.own139, "read_map", lambda *a: None), mock.patch.object(p.own139, "bytes_of", lambda f: b""), \
                        mock.patch.object(p, "detector_list", lambda *a: {"some": "files"}), mock.patch.object(p, "two_variables", wraps=p.two_variables) as made:
                    for more, want in ((("--compare-draws",), (m, None, {}, True)), (("--detector-2d", "d", "--detector-2d-list", "l", "--expect-detector-2d-list-sha256", "h"), (m, None, {"some": "files"}, False))):
                        rc, said = self.go("--variables", two, "--own", "a", "--expect-own-sha256", "h", "--map", "m", *more, "--", "unfold", "--role", "block", "--out", d + "/new")
                        self.assertEqual(rc, 0, said)
                        self.assertEqual(made.call_args.args, want)
                self.assertEqual(self.go("--variables", five, "--", "unfold", "--role", "control", "--out", d + "/new")[0], 0)
                self.assertEqual(steps, ["unfold"] * 4 + ["unfold-control"])
            self.assertEqual([x[1:] for x in seen], [(True, "ll5d ll5d-b/1", True, "3fcf34c2"), (True, "ll5d ll5d-b/1", False, "3fcf34c2"), (False, "p2d p2d/1", False, "3fcf34c2"), (False, "p2dv2 p2d/1", False, "3fcf34c2"), (True, "ll5d ll5d-b/1", False, "3fcf34c2")])
            self.assertEqual((lb.run_item is real, lb.TAG, lb.SCHEMA), (True, "ll5d", "ll5d-b/1"))


if __name__ == "__main__":
    unittest.main()
