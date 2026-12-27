"""Tests of pn_fit.py. Fast: against slow loops written here and a stand-in for the regressor. Real: LightGBM on made-up events.

    python3 -B tests/test_pn_fit.py [Fast|Real]          (Real needs LightGBM 4.6.0 and scikit-learn; about a minute)
"""
import contextlib
import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[5]


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F, MK = load("pn_fit"), load("mk_pnext")
CARRIED = Path(tempfile.mkdtemp(prefix="pn-carried-"))
unittest.addModuleCleanup(shutil.rmtree, CARRIED)
for name, (path, _) in MK.CARRIED.items():
    shutil.copyfile(REPO / path, CARRIED / name)
TOOLS = F.Tools(str(CARRIED))
ROWS = [r.split("\t") for r in (PKG / "bins.tsv").read_text().splitlines()[1:]]


class Near:
    """The regressor's stand-in: the weighted mean target of the training events in the same coarse cell of the columns."""
    seen = []

    def fit(self, x, y, w):
        Near.seen.append((x.copy(), y.copy(), w.copy()))
        self.mean, self.of = np.average(y, weights=w), {}
        for k, a, b in zip(self.key(x), y, w):
            s = self.of.setdefault(k, [0.0, 0.0])
            s[0] += a * b
            s[1] += b
        return self

    @staticmethod
    def key(x):
        return list(zip(np.floor(x[:, 2] * 4), np.floor(x[:, 4] * 3), x[:, 5] if x.shape[1] == 6 else x[:, 0] * 0))

    def predict(self, x):
        return np.array([(self.of[k][0] / self.of[k][1]) if k in self.of else self.mean for k in self.key(x)])


def events(n=3000, seed=5, blocks=240):
    """events with weights, missed ones, some outside the grid, in no order"""
    rng = np.random.default_rng(seed)
    ev = F.made_up(seed, 1, n=n)
    ev.update(sim_pass=rng.random(n) < 0.8, w_truth=rng.uniform(0.5, 2, n), w_reco=rng.uniform(0.5, 2, n), mc_nthEvtInFile=rng.permutation(n),
              mc_run=rng.integers(0, 6, n), mc_subrun=rng.integers(0, blocks // 6, n), MC_nproton=np.minimum(ev["stored_protons"], 2) + (rng.random(n) < 0.2))
    ev["MC_W"][:20], ev["sim"][20:60] = -9999, 9.0
    ok, seen = ev["sim_pass"], rng.integers(0, 3, n)
    ev["n_secondary"] = seen[ok]
    k = int(ev["n_secondary"].sum())
    ev[F.LEAD] = np.where(rng.random(ok.sum()) < 0.7, rng.random(ok.sum()), -9999.0)
    ev[F.SEC], ev[F.SEC_PION] = rng.random(k), rng.random(k)
    ev[F.LEAD_PDG], ev[F.SEC_PDG] = rng.choice([2212, 211], ok.sum()), rng.choice([2212, 211], k)
    return ev


class Base(unittest.TestCase):
    def setUp(self):
        Near.seen = []
        p = mock.patch.object(TOOLS, "fit", lambda x, y, w: Near().fit(x, y, w))
        p.start()
        self.addCleanup(p.stop)

    def study(self, target="stored", train="h1", measure="h2", **kw):
        self.ev = events(**kw)
        self.s = F.Sample(TOOLS, self.ev)
        return F.Study(TOOLS, self.s, train, measure, target)


def slow_errors(study, pred, times=None):
    """section 9's error, event by event: ([d of each bin], ...) and the three root mean squares"""
    s, out, rms = study.s, {}, []
    for name in F.SETS:
        d = []
        for k in range(F.SETS[name]):
            r = [x for x in ROWS if x[0] == name][k]
            lo, hi = np.array(r[2:12:2], float), np.array(r[3:12:2], float)
            num = den = 0.0
            for j, i in enumerate(study.measure):
                row = s.true[i]
                if s.fine_true[i] >= 0 and ((row >= lo) & ((row < hi) | ((row == hi) & (hi == [4.5, 60, 100, 100, 100])))).all():
                    t = 1 if times is None else times[study.block[j]]
                    num += t * s.w_truth[i] * (pred[j] - study.target[i])
                    den += t * s.w_truth[i]
            d.append(num / den / float(r[12]) if den else np.nan)
        out[name] = np.array(d)
        rms.append(np.sqrt(np.nanmean(out[name] ** 2)))
    return out, np.array(rms)


class Fast(Base):
    def test_the_bins(self):
        rng = np.random.default_rng(1)
        x = np.stack([rng.choice(TOOLS.grid.FINE[a] + [0.05, 1.7, 5.5], 4000) for a in F.AXES], 1)
        fine = TOOLS.grid.fine_index(x)
        self.assertTrue((fine >= 0).any() and (fine < 0).any())
        for s in F.SETS:
            mine = [r for r in ROWS if r[0] == s]
            self.assertEqual((TOOLS.names[s], TOOLS.sigma[s].tolist()), ([r[1] for r in mine], [float(r[12]) for r in mine]))
            for row, f in zip(x, fine):
                if f < 0:
                    continue
                hit = [k for k, r in enumerate(mine) if all(
                    float(r[2 + 2 * a]) <= row[a] and (row[a] < float(r[3 + 2 * a]) or row[a] == float(r[3 + 2 * a]) == TOOLS.grid.FINE[F.AXES[a]][-1])
                    for a in range(5))]
                self.assertEqual(hit, [] if TOOLS.label[s][f] < 0 else [TOOLS.label[s][f]])

    def test_changed_bins_stop(self):
        text = (PKG / "bins.tsv").read_text()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bins.tsv"
            p.write_text(text + "\n")
            with self.assertRaisesRegex(F.Stop, "another sha256"):
                F.Tools(d)
            lines = text.splitlines()
            head, first, last = lines[0], lines[1].split("\t"), lines[-1].split("\t")

            def swap(row, at, value):
                return "\t".join(row[:at] + [value] + row[at + 1:])
            cases = {"other columns": [head + "x"] + lines[1:], "other rows": lines + [swap(last, 0, "more")], "has 33 bins": lines[:-1],
                     "isn't positive": lines[:-1] + [swap(last, 12, "0.0")], "isn't one of the fine grid": [head, swap(first, 3, "0.71")] + lines[2:],
                     "empty or overlaps": [head, swap(first, 3, "0.85")] + lines[2:], "aren't the committed map": [head, lines[2], lines[1]] + lines[3:]}
            for why, body in cases.items():
                p.write_text("\n".join(body) + "\n")
                with self.subTest(why), mock.patch.object(F, "BINS_SHA", F.sha(p)), self.assertRaisesRegex(F.Stop, why):
                    F.Tools(d)

    def test_more_protons_keeps_every_cell(self):
        ev = events()
        fine = TOOLS.grid.fine_index(np.stack([ev[b] for b in F.TRUE5], 1))
        t = F.more_protons(TOOLS, ev["stored_protons"], ev["w_truth"], fine)
        self.assertTrue((t[fine < 0] == 1).all() and (fine < 0).sum() >= 20)
        for c in np.unique(fine[fine >= 0]):
            k = fine == c
            self.assertAlmostEqual((ev["w_truth"][k] * t[k]).sum() / ev["w_truth"][k].sum(), 1, 12)
            r = t[k] / 1.3 ** ev["stored_protons"][k]
            self.assertLess(np.ptp(r) / r[0], 1e-12)
        self.assertTrue((~ev["sim_pass"]).any())                    # the missed ones count in the cells
        w = ev["w_truth"].copy()
        w[fine == fine[100]] *= -1
        with self.assertRaisesRegex(F.Stop, "control 3"):
            F.more_protons(TOOLS, ev["stored_protons"], w, fine)
        real, calls = np.bincount, []

        def last_is_off(a, w=None, minlength=0):
            calls.append(1)
            return real(a, w, minlength) * (1 + 2e-9 * (len(calls) == 4))
        with mock.patch.object(np, "bincount", last_is_off), self.assertRaisesRegex(F.Stop, "changed its total"):
            F.more_protons(TOOLS, ev["stored_protons"], ev["w_truth"], fine)

    def test_the_count(self):
        ev = {F.LEAD: np.array([-9999.0, 0.5, 0.51, 0.9, 0.9]), "n_secondary": np.array([1, 1, 2, 0, 4]),
              F.SEC: np.array([0.8, 0.6, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]), F.SEC_PION: np.array([0.1, 0.6, 0.1, 0.5, 0.1, 0.1, 0.1, 0.1])}
        c = F.counts(ev, 0.5)
        self.assertEqual((c["full"].tolist(), c["one_or_none"].tolist()), ([1, 0, 2, 1, 3], [0, 0, 1, 1, 1]))

    def test_an_undefined_score_does_not_count(self):
        ev = {F.LEAD: np.array([np.nan, 0.9, 0.9, 0.9]), "n_secondary": np.array([1, 1, 1, 0]),
              F.SEC: np.array([0.8, np.nan, 0.8]), F.SEC_PION: np.array([0.1, 0.1, np.nan])}
        self.assertEqual(F.counts(ev, 0.0)["full"].tolist(), [1, 1, 1, 1])

    def test_the_sample(self):
        ev = events()
        s = F.Sample(TOOLS, ev)
        ok = ev["sim_pass"]
        want = sorted((ev["mc_run"][i], ev["mc_subrun"][i], ev["mc_nthEvtInFile"][i], i) for i in np.flatnonzero(ok) if 0 <= ev["sim"][i] <= 4.5)
        rows = [w[3] for w in want]
        self.assertTrue(s.n_outside > 0 and s.n_outside == ok.sum() - len(rows) and s.n_selected == ok.sum())
        np.testing.assert_array_equal(s.x, np.stack([ev[b][rows] for b in F.SIM5], 1))
        for a, b in ((s.w_fit, "w_reco"), (s.w_truth, "w_truth"), (s.stored, "stored_protons"), (s.above, "MC_nproton")):
            np.testing.assert_array_equal(a, ev[b][rows])
        among = np.cumsum(ok) - 1
        np.testing.assert_array_equal(s.count[0.3]["full"], F.counts(ev, 0.3)["full"][among[rows]])
        fine = TOOLS.grid.fine_index(np.stack([ev[b] for b in F.TRUE5], 1))
        np.testing.assert_array_equal(s.target["MC_nproton"], F.more_protons(TOOLS, ev["MC_nproton"], ev["w_truth"], fine)[rows])
        blocks = sorted({w[:2] for w in want})
        number = [blocks.index(w[:2]) for w in want]
        self.assertEqual((s.block.tolist(), s.n_blocks), (number, len(blocks)))
        parts = {k: [i for i, b in enumerate(number) if b % 4 in m] for k, m in (("q1", (0,)), ("q2", (1,)), ("h1", (0, 1)), ("h2", (2, 3)))}
        self.assertEqual({k: v.tolist() for k, v in s.parts.items()}, parts)
        self.assertTrue((s.bins["cells16"][s.fine_true < 0] == -1).all() and (s.fine_true < 0).any())

    def test_samples_that_stop(self):
        with self.assertRaisesRegex(F.Stop, "blocks are too few"):
            F.Sample(TOOLS, events(blocks=90))
        for b in ("w_reco", "w_truth"):
            for bad in (-1e-9, np.nan):
                ev = events()
                ev[b][np.flatnonzero(ev["sim_pass"])[5]] = bad
                with self.assertRaisesRegex(F.Stop, "negative or undefined weight"):
                    F.Sample(TOOLS, ev)

    def test_a_weight_of_zero_is_a_weight(self):
        ev = events()
        ev["w_reco"][np.flatnonzero(ev["sim_pass"])[5]] = ev["w_truth"][np.flatnonzero(ev["sim_pass"])[6]] = 0
        s = F.Sample(TOOLS, ev)
        self.assertEqual(((s.w_fit == 0).sum(), (s.w_truth == 0).sum()), (1, 1))

    def test_undefined_values_are_outside_the_grid(self):
        """the event loop's NaN gives the same sample as a number outside the grid"""
        a, b = events(), events()
        b["MC_W"][:20], b["sim"][20:60] = np.nan, np.nan
        b["MC_W"][5] = np.inf
        a, b = F.Sample(TOOLS, a), F.Sample(TOOLS, b)
        for k in ("row", "x", "w_fit", "w_truth", "fine_true", "block"):
            np.testing.assert_array_equal(getattr(a, k), getattr(b, k))
        for k in a.target:
            np.testing.assert_array_equal(a.target[k], b.target[k])
        self.assertTrue((b.fine_true < 0).any() and (b.target["stored"][b.fine_true < 0] == 1).all() and b.n_outside == a.n_outside > 0)

    def with_truth(self, study):
        ok = np.flatnonzero(self.ev["sim_pass"])[study.s.row]
        study.s.true = np.stack([self.ev[b][ok] for b in F.TRUE5], 1)
        return study

    def test_the_errors_against_loops(self):
        st = self.with_truth(self.study(n=1200))
        d, rms = slow_errors(st, st.plain)
        got = st.d(st.sums(st.plain))
        for s in F.SETS:
            np.testing.assert_allclose(got[s][0], d[s], rtol=1e-9)
            self.assertEqual(st.left_out[s], [n for n, x in zip(TOOLS.names[s], d[s]) if np.isnan(x)])
        self.assertTrue(st.left_out["eavail_W"])
        np.testing.assert_allclose(st.error(st.plain)[0], rms, rtol=1e-9)
        self.assertAlmostEqual(float(F.gmean(rms)), float(np.prod(rms) ** (1 / 3)), 12)
        times = st.draw()
        self.assertEqual((times.shape, set(times.sum(1))), ((200, st.blocks.size), {st.blocks.size}))
        rng = np.random.default_rng(201)
        first = [np.bincount(rng.integers(0, st.blocks.size, st.blocks.size), minlength=st.blocks.size) for _ in range(3)]
        np.testing.assert_array_equal(times[:3], first)
        np.testing.assert_allclose(st.error(st.plain, times)[2], slow_errors(st, st.plain, times[2])[1], rtol=1e-9)

    def test_the_fits_get_the_training_part_only(self):
        st, s = self.study(), self.s
        n = s.count[0.3]["full"]
        pred = st.predict(n)
        (x5, y5, w5), (x6, y6, w6) = Near.seen
        tr = s.parts["h1"]
        for x, y, w in ((x5, y5, w5), (x6[:, :5], y6, w6)):
            np.testing.assert_array_equal(x, s.x[tr])
            np.testing.assert_array_equal(y, s.target["stored"][tr])
            np.testing.assert_array_equal(w, s.w_fit[tr])
        np.testing.assert_array_equal(x6[:, 5], n[tr])
        np.testing.assert_array_equal(pred, Near().fit(x6, y6, w6).predict(np.column_stack([s.x, n])[s.parts["h2"]]))

    def test_the_shufflings(self):
        st, s = self.study(), self.s
        n = s.count[0.3]["full"]
        fit = Near().fit(s.x[st.train], st.target[st.train], s.w_fit[st.train])
        for some in (None, n >= 1):
            rng, want = np.random.default_rng(4), n.copy()
            for part in (s.parts["h1"], s.parts["h2"]):
                p = fit.predict(s.x[part])
                order = sorted(range(part.size), key=lambda i: p[i])
                if some is not None:
                    order = [i for i in order if some[part[i]]]
                for g in np.array_split(np.array(order), 100):
                    want[part[g]] = rng.permutation(n[part[g]])
            got = st.shuffled(n, 4, some)
            np.testing.assert_array_equal(got, want)
            self.assertFalse((got == n).all())
            if some is not None:
                np.testing.assert_array_equal(got[~some], n[~some])
        self.assertEqual((F.SHUFFLES, F.SHUFFLES_1), (tuple(range(1, 21)), tuple(range(101, 121))))

    def test_one_count(self):
        st = self.with_truth(self.study(n=1200))
        n = self.s.count[0.3]["full"]
        t = F.Tried(st, n, draw=True)
        sh = [st.predict(st.shuffled(n, k)) for k in range(1, 21)]
        g = lambda e: np.prod(e, axis=-1) ** (1 / 3)
        err, errs = g(st.error(t.pred)[0]), np.array([g(st.error(p)[0]) for p in sh])
        self.assertAlmostEqual(t.E, err / np.prod(errs) ** (1 / 20), 10)
        np.testing.assert_allclose(t.E_sets, st.error(t.pred)[0] / np.prod([st.error(p)[0] ** (1 / 20) for p in sh], axis=0), rtol=1e-9)
        np.testing.assert_allclose(t.errors_shuffled, errs)
        times = st.draw()
        for i, s in enumerate(F.SETS):
            d, one = st.d(st.sums(t.pred), times)[s], st.d(st.sums(t.pred))[s][0]
            var = np.array([np.var(c[~np.isnan(c)]) if (~np.isnan(c)).any() else np.nan for c in d.T])
            np.testing.assert_allclose(t.sd[s], np.sqrt(var))
            self.assertAlmostEqual(t.stat[i], np.nansum(var) / np.nansum(one ** 2), 10)
        want = [g(st.error(t.pred, times[k:k + 1])[0]) / np.prod([g(st.error(p, times[k:k + 1])[0]) ** (1 / 20) for p in sh]) for k in range(5)]
        np.testing.assert_allclose(t.E_drawn[:5], want)

    def fake(self, own, shuffled, stat=(0, 0, 0)):
        """a Tried whose error is ``own`` and whose shufflings' errors are ``shuffled``, in all three sets"""
        st = mock.Mock()
        st.predict = lambda n: n
        st.shuffled = lambda n, seed, some=None: "s%d" % seed
        st.error = lambda p, times=None: np.full((1 if times is None else 200, 3), own if p == "own" else shuffled[(int(p[1:]) - 1) % 100])
        one = {s: np.ones((1, 2)) for s in F.SETS}
        drawn = {s: np.array([[1 + np.sqrt(2 * v), 1], [1 - np.sqrt(2 * v), 1]]) for s, v in zip(F.SETS, stat)}
        st.d = lambda sums, times=None: one if times is None else drawn
        st.rms = lambda d: np.ones((200, 3))
        return st

    def test_passed_and_decidable(self):
        for own, sh, passed in ((0.9, [1.0] * 20, True), (0.9001, [1.0] * 20, False), (0.5, [1.0] * 19 + [0.5], False), (0.5, [1.0] * 19 + [0.501], True)):
            with self.subTest(own=own, sh=sh[-1]):
                self.assertEqual(F.Tried(self.fake(own, sh), "own").passed, passed)
        for stat, decidable in (((0.3, 0.3, 0), False), ((0.3, 0.2, 0.2), True), ((0, 0.26, 0.26), False), ((0.24, 0.24, 9), True)):
            with self.subTest(stat=stat):
                t = F.Tried(self.fake(0.9, [1.0] * 20, stat), "own", draw=True)
                np.testing.assert_allclose(t.stat, stat, atol=1e-12)
                self.assertEqual(t.decidable, decidable)

    def test_better_than_a_proton_or_none(self):
        full, one = mock.Mock(error=0.95), mock.Mock(error=1.0)
        n = np.array([0, 1, 2])
        for f, sh, better in ((0.95, 0.96, True), (0.951, 0.96, False), (0.95, 0.95, False)):
            full.error = f
            st = self.fake(1, [1.0] * 19 + [sh])
            calls = []
            st.shuffled = lambda c, seed, some=None: calls.append((seed, some.tolist())) or "s%d" % (seed - 100)
            got, ratio, errors = F.two_from_one(st, full, one, n)
            self.assertEqual((got, ratio, errors.size), (better, f, 20))
            self.assertEqual(calls, [(k, [False, True, True]) for k in range(101, 121)])

    def test_the_cut(self):
        E = dict(zip(F.CUTS, (1.0, 0.9, 0.505, 0.51, 0.5, 0.5, 0.7, 0.7, 0.7, 0.7)))
        n = {c: {"full": np.array([c, 1, 2, 3, 4.0])} for c in F.CUTS}
        n[0.4]["full"] = np.array([7, 1, 1, 1, 1.0])               # only an event of neither part differs
        st = mock.Mock(train=np.array([1, 2]), measure=np.array([3, 4]))
        st.s.count = n
        with mock.patch.object(F, "Tried", lambda study, c: mock.Mock(E=E[c[0]])):
            cut, tried = F.choose_cut(st, "full")
            self.assertEqual((cut, [c for c, t in tried.items() if t is None]), (0.2, [0.4]))
            E[0.2] = 0.5051
            self.assertEqual(F.choose_cut(st, "full")[0], 0.5)
            for c in F.CUTS:
                n[c]["full"][1:] = 1
            self.assertEqual(F.choose_cut(st, "full")[0], None)

    def test_the_outcomes(self):
        P, Q, U = (True, True), (False, True), (False, False)
        big = [0.5, 0.5, 0.5]
        for args, want in (
                ((P, P, True, big, 0.5), "FULL COUNT"), ((P, Q, True, big, 0.5), "FULL COUNT"),
                ((P, P, False, big, 0.5), "A PROTON OR NONE: this input can't tell one proton from two"),
                ((P, Q, False, big, 0.5), "FULL COUNT, not shown to tell two protons from one"),
                ((Q, P, True, big, 0.5), "A PROTON OR NONE: this input can't tell one proton from two"),
                ((Q, P, False, big, 0.5), "A PROTON OR NONE: this input can't tell one proton from two"),
                ((Q, Q, True, big, 0.5), "THE COUNT IS OUT"), ((Q, Q, None, big, 0.5), "THE COUNT IS OUT"),
                ((U, P, True, big, 0.5), "A PROTON OR NONE: this input can't tell one proton from two (not decided, read as no: full)"),
                ((P, U, False, big, 0.5), "FULL COUNT, not shown to tell two protons from one (not decided, read as no: one_or_none)"),
                ((U, Q, False, big, 0.5), "NOT DECIDED: full; the director decides"), ((Q, U, False, big, 0.5), "NOT DECIDED: one_or_none; the director decides"),
                (((True, False), P, True, big, 0.5), "FULL COUNT"),
                ((P, Q, None, big, 0.5), "NOT JUDGED: nothing to compare the full count with; the director decides"),
                ((P, P, True, [0.19, 0.19, 0.19], 0.5), "NOT JUDGED: hardly anything to repair; the director decides"),
                ((P, P, True, [0.19, 0.19, 0.2], 0.5), "FULL COUNT"), ((P, P, True, big, 0.90), "FULL COUNT"),
                ((P, P, True, big, 0.901), "NOT JUDGED: even the stored protons don't help; the director decides")):
            with self.subTest(args):
                self.assertEqual(F.outcome(*args), want)

    def test_two_or_more(self):
        st, s = self.study(), self.s
        n = s.count[0.1]["full"]
        cells = {}
        for i in s.parts["h2"]:
            if s.above[i] >= 1:
                c = cells.setdefault(tuple(np.searchsorted(TOOLS.grid.FINE[a], s.x[i, k], "right") for k, a in enumerate(F.AXES)), [0.0] * 4)
                k = 0 if s.above[i] >= 2 else 2
                c[k] += s.w_truth[i]
                c[k + 1] += s.w_truth[i] * (n[i] >= 2)
        both = [c for c in cells.values() if c[0] and c[2]]
        two = sum(c[0] for c in both)
        frac, se = F.two_or_more(st, n)
        np.testing.assert_allclose(frac, [sum(c[1] for c in both) / two, sum(c[0] * c[3] / c[2] for c in both) / two,
                                          1 - two / sum(c[0] for c in cells.values())], rtol=1e-9)
        self.assertTrue(all(0 < e < 0.2 for e in se))

    def test_the_tables(self):
        self.assertEqual(F.cross(np.array([0, 1, 5, 3, 2]), np.array([0, 2, 3, 9, 2])).tolist(), [[1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 1, 0], [0, 0, 0, 2]])
        ev = events()
        s = F.Sample(TOOLS, ev)
        ok = np.flatnonzero(ev["sim_pass"])
        want, at = [0, 0, 0, 0], 0
        for i, r in enumerate(ok):
            for j in range(at, at + ev["n_secondary"][i]):
                if ev["sim"][r] <= 4.5 and ev[F.SEC][j] > 0.3 and ev[F.SEC][j] > ev[F.SEC_PION][j]:
                    want[2] += 1
                    want[3] += ev[F.SEC_PDG][j] == 2212
            at += ev["n_secondary"][i]
            if ev["sim"][r] <= 4.5 and ev[F.LEAD][i] > 0.3:
                want[0] += 1
                want[1] += ev[F.LEAD_PDG][i] == 2212
        self.assertEqual(list(F.true_protons(ev, s, 0.3)), want)

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for argv in ([], ["--events", "a", "--out", "b"], ["--events", "a", "--out", "b", "--carry", "c"]):
                self.assertEqual(F.main(argv), 2)


class Whole(Base):
    """run() with the stand-in regressor; control 4 is replaced, because it needs the real one"""

    def go(self, change=None, version=F.LIGHTGBM, control=lambda t, e: None, n=None, **patch):
        ev = events(n=2500)
        if change:
            change(ev)
        with tempfile.TemporaryDirectory() as d:
            np.savez(Path(d) / "ev.npz", **ev)
            self.log = []
            with mock.patch.dict(sys.modules, lightgbm=mock.Mock(__version__=version)), mock.patch.object(F, "Tools", lambda c: TOOLS), \
                    mock.patch.object(F, "control_4", control), mock.patch.multiple(F, SHUFFLES=(1, 2, 3), SHUFFLES_1=(101, 102), **patch):
                rc = F.run(str(Path(d) / "ev.npz"), "carried", str(Path(d) / "out"), n or int(ev["sim_pass"].sum()), self.log.append)
            self.text = (Path(d) / "out").read_text()
        return rc

    def test_all_lines_come_and_the_log_has_no_result(self):
        self.assertEqual(self.go(), 0, self.text)
        lines = [x.split("\t") for x in self.text.splitlines()]
        tags = [x[0] for x in lines]
        self.assertEqual((tags.count("T"), tags.count("C"), tags.count("D"), tags.count("O"), tags.count("N")), (21, 22, 93, 1, 4))
        self.assertTrue(lines[0][0].startswith("== PN-FIT v1") and lines[-1][0] == "== PN-FIT-END rc=0")
        for line in self.log:
            self.assertRegex(line, r"^(controls 1, 2, 3, 5, 6, 7|control 4|cut full|cut one_or_none|errors full|errors one_or_none|two from one|rc=0), \d+ s$")
        self.assertIn("a higher cut wasn't tried" if "chosen=0.9" in self.text else "chosen=", self.text)

    def test_the_mean_of_the_weight_in_a_bin(self):
        st = self.study()
        none = {s: np.full(n, np.nan) for s, n in F.SETS.items()}
        rows = list(F.bin_table(st, [(st.plain, none)]))
        self.assertEqual(len(rows), 92)
        for r in rows[:16]:
            k = st.label["cells16"] == TOOLS.names["cells16"].index(r[1])
            self.assertEqual(r[2], "n=%d" % k.sum())
            if k.any():
                self.assertEqual(r[4].split("/")[2], "%.4g" % (np.average(st.plain[k], weights=st.w[k]) - 1))

    def test_each_line_comes_from_its_own_part_and_target(self):
        self.assertEqual(self.go(), 0, self.text)
        rows = [r.split("\t") for r in self.text.splitlines()]
        s = F.Sample(TOOLS, events(n=2500))
        with mock.patch.multiple(F, SHUFFLES=(1, 2, 3)):
            quarters, halves = F.Study(TOOLS, s, "q1", "q2", "stored"), F.Study(TOOLS, s, "h1", "h2", "stored")
            for v in F.VERSIONS:
                got = {r[2]: r[3] for r in rows if r[:2] == ["C", v] and r[2].startswith("cut=")}
                for c in (0.0, 0.5):
                    t = F.Tried(quarters, s.count[c][v])
                    self.assertEqual(got["cut=%.1f" % c], "E=%.4f sets=%s" % (t.E, F.three(t.E_sets)))
                cut, = [r[2].split("=")[1] for r in rows if r[:2] == ["C", v] and r[2].startswith("chosen")]
                n = s.count[float(cut)][v]
                want = {v: F.Tried(halves, n).E, v + ", MC_nproton in the weight": F.Tried(F.Study(TOOLS, s, "h1", "h2", "MC_nproton"), n).E,
                        "stored protons as the count": F.Tried(halves, s.stored.astype(float)).E}
                for name, E in want.items():
                    self.assertIn("E=%.4f" % E, [r[2] for r in rows if r[:2] == ["E", name]])
        self.assertIn("error=%.4f" % F.gmean(halves.error(halves.plain)[0]), [r[2] for r in rows if r[:2] == ["E", "no count"]])

    def test_no_pdg_list(self):
        self.assertEqual(self.go(lambda ev: ev.pop(F.SEC_PDG)), 0, self.text)
        self.assertIn("left out: no PDG list", self.text)

    def test_no_cut_left_for_one_version(self):
        self.assertEqual(self.go(lambda ev: ev.update({F.LEAD: np.full(ev[F.LEAD].size, -9999.0)})), 0, self.text)
        self.assertIn("E\tone_or_none\tno cut left: not passed", self.text)
        self.assertNotIn("B\tfull / one_or_none", self.text)

    def test_a_stop_gives_no_result(self):
        def fails(t, e):
            raise F.Stop("control 4: x")

        class Off(Near):
            def predict(self, x):
                return super().predict(x) + 1e-4

        cases = {"control 7": dict(version="4.5.0"), "control 1": dict(n=17), "control 4": dict(control=fails),
                 "control 2": dict(change=lambda ev: ev["no_particle"].__setitem__(slice(0, 40), True)),
                 "KeyError": dict(change=lambda ev: ev.pop("w_reco")), "RuntimeError: late": dict(outcome=mock.Mock(side_effect=RuntimeError("late")))}
        for why, kw in cases.items():
            with self.subTest(why):
                self.assertEqual(self.go(**kw), 1)
                self.assertIn("# stopped: nothing is read. " + why, self.text)
                self.assertFalse({x.split("\t")[0] for x in self.text.splitlines()} & set("NTCEBDO"))
                self.assertTrue(self.text.endswith("== PN-FIT-END rc=1\n"))
        with mock.patch.object(TOOLS, "fit", lambda x, y, w: Off().fit(x, y, w)):
            self.assertEqual(self.go(), 1)
            self.assertIn("control 5", self.text)

    def test_control_4_sees_a_wrong_answer(self):
        good = {("nothing", 1): 1.0, ("perfect", 1): 0.2, ("one_or_none", 1): 0.5, ("perfect", 0): 1.5}

        def control(E, better=False):
            def tried(study, count):
                return mock.Mock(E=E[study], passed=E[study] <= 0.9)
            with mock.patch.object(F, "made_up", lambda seed, reacts, candidates: (candidates, reacts)), \
                    mock.patch.object(F, "Sample", lambda t, key: mock.MagicMock(key=key)), \
                    mock.patch.object(F, "Study", lambda t, s, *a: mock.MagicMock(key=s.key, __hash__=lambda x: hash(s.key), __eq__=lambda x, y: s.key == y)), \
                    mock.patch.object(F, "Tried", lambda st, n: tried(st.key, n)), mock.patch.object(F, "two_from_one", lambda *a: (better, 1.0, None)):
                F.control_4(TOOLS, lambda *f: None)
        control(good)
        for key, value, why in ((("nothing", 1), 0.96, "without news"), (("nothing", 1), 1.04, "without news"), (("perfect", 1), 0.95, "a perfect count"),
                                (("perfect", 0), 0.9, "doesn't react")):
            with self.subTest(why), self.assertRaisesRegex(F.Stop, why):
                control({**good, key: value})
        with self.assertRaisesRegex(F.Stop, "a proton or none"):
            control(good, better=True)


try:
    import lightgbm
    import sklearn  # noqa: F401
    HAVE = lightgbm.__version__ == F.LIGHTGBM
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, "needs LightGBM 4.6.0 and scikit-learn")
class Real(unittest.TestCase):
    def test_the_regressor(self):
        rng = np.random.default_rng(1)
        x, w = rng.random((500, 5)), rng.uniform(0.1, 3, 500)
        y = x[:, 0] + (w > 1)
        est = TOOLS.fit(x, y, w)
        p = est.get_params()
        want = dict(n_estimators=100, num_leaves=8, learning_rate=0.1, random_state=42, num_threads=F.THREADS, deterministic=True, force_row_wise=True,
                    bin_construct_sample_cnt=2 ** 31 - 1)
        self.assertEqual({k: p[k] for k in want}, want)
        self.assertEqual(F.THREADS, 16)
        self.assertIsInstance(est, lightgbm.LGBMRegressor)
        own = lightgbm.LGBMRegressor(verbose=-1, **want).fit(x, y, sample_weight=w)
        np.testing.assert_array_equal(est.predict(x), own.predict(x))

    def test_the_command_finds_its_modules(self):
        with tempfile.TemporaryDirectory() as d:
            np.savez(Path(d) / "ev.npz", **events(n=500))
            r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "pn_fit.py"), "--events", "ev.npz", "--carried", str(CARRIED), "--out", "o.txt"],
                               capture_output=True, text=True, cwd=d)
            self.assertEqual((r.returncode, r.stderr), (1, ""))
            self.assertIn("control 1: ", (Path(d) / "o.txt").read_text())
            self.assertIn("not 471121", (Path(d) / "o.txt").read_text())

    def test_control_4(self):
        lines = []
        with mock.patch.dict(TOOLS.settings, num_threads=4):
            F.control_4(TOOLS, lambda *f: lines.append(f))
        self.assertEqual(len(lines), 3)
        print(*lines, sep="\n")


if __name__ == "__main__":
    unittest.main()
