#!/usr/bin/env python3
"""Tests of pseudo_clip.py on made-up events: the short way against the experiments' own functions, the limits' rate of false alarms, and what clipping does to a scatter.
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -B test_pseudo_clip.py"""
import contextlib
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
import pseudo_clip as q  # noqa: E402

p2d, pr, c2, lb, ll5d, mc, toys, sa = q.p2d, q.pr, q.c2, q.lb, q.ll5d, q.mc, q.toys, q.sa
N, DRAWS, SETS = 30000, 600, 400
EDGES = [np.asarray(c2.OWN_PT, float), np.asarray(c2.PZ, float), np.array([0., .4, 3.]), np.array([0., .8, 5.]), np.array([0., 1.8, 5.])]
TAGS = ll5d.layout("all")[2]


def sums(gen, w):
    return np.histogramdd(gen.astype(float), bins=EDGES, weights=w)[0]


class Made:
    """``size``: how large the bands' variations of a single event's weight are. With 0.35, many experiments have negative weights."""

    def __init__(self, size):
        g = np.random.default_rng(1)
        n = N
        gen = np.column_stack([g.uniform(0, 4.7, n), 1.5 + 60 * g.random(n) ** 2, g.uniform(0, 3, n), g.uniform(0, 5, n), g.uniform(0, 5, n)]).astype(np.float32)
        truth = g.random(n) < .95
        gen[~truth & (g.random(n) < .5)] = -9999.                   # some events outside the true sample have coordinates and a weight: they mustn't count
        w = g.uniform(.2, .4, n)
        edge = np.asarray(EDGES[0])
        self.inputs = dict(MCgen=gen, MCreco=gen, measured=gen[:50], pass_reco=truth, pass_truth=truth, w_truth=w, w_reco=w, measured_weights=np.ones(50), flux=6e-8 * (1 + .1 * np.arange(edge.size - 1) / edge.size),
                           data_pot=1e21, n_nucleons=3e30, edges=EDGES, denom_nd=sums(gen[truth], w[truth]))
        self.bkg = dict(bkg_reco=gen[truth][:200], bkg_w=np.full(200, .3), bkg_nd=np.zeros(1))
        self.w = {}
        for b, k in sa.EXPECT.items():
            for i in range(k):
                self.w[f"{b}_{i}"] = w * (1 + .02 * g.normal() + size * g.normal(size=n) * (gen[:, 0] > 1))
        self.flux = np.asarray(self.inputs["flux"])[None] * (1 + .05 * g.normal(size=(110, 1)))
        self.flux_p = np.exp(-(self.flux[:100, 0] / 6e-8 - 1) ** 2 / .03 ** 2)            # far from equal: the central ones are drawn most
        self.flux_p /= self.flux_p.sum()
        self.groups = {b: [f"{b}_{i}" for i in range(sa.EXPECT[b])] for b in toys.INTERACTION_BANDS}
        self.r = {"g18": g.uniform(.6, 1.5, n), "ar23": g.uniform(1.2, 3, n)}
        td = dict(zip(("td_pt", "td_pz", "td_ea", "td_q3", "td_w"), gen[truth].T))
        self.world = dict(inputs=self.inputs, bkg=self.bkg, bank_cv=td, tdw_ref=w[truth], flux=self.flux, groups=self.groups, npz_sha="n")

    def both(self, tag):
        z = {"wt": self.w[tag], "wr": self.w[tag], "bkgw": self.bkg["bkg_w"], "tdw": self.w[tag][self.inputs["pass_truth"]]}
        return z, z

    def go(self, d, sets=SETS, n=DRAWS, processes=2):
        out = Path(d) / "new"
        said = q.work(self.world, self.r, self.flux_p, lambda t: self.w[t], n, out, processes, sets)
        return out, said, {t: c2.arrays((out / f"clip-{t}.npz").read_bytes()) for t in self.r}


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.many, cls.few = Made(.35), Made(.015)
        cls.d = Path(t.name)
        cls.seen = {t: [] for t in ("g18", "ar23")}                  # what each made-up set of ``few`` gave, in order
        real = q.pr.limit_of

        def limit_of(x, share, large):
            cls.columns.append(x)
            return real(x, share, large)
        cls.columns = []
        with mock.patch.object(q.pr, "limit_of", limit_of):
            few = cls.few.go(cls.d / "few")
        for t, i in (("g18", 0), ("ar23", 2)):
            cls.seen[t] = [(t, np.array(x)) for x in zip(cls.columns[i], cls.columns[i + 1])]
        cls.got = {"few": few} | {k: x.go(cls.d / k) for k, x in (("many", cls.many),)}

    def test_the_truths_of_the_experiments_themselves(self):
        """The coverage test's own functions, then the choice of the variables and the side grid as in the unfolding's program."""
        w = self.many
        for t in w.r:
            z = self.got["many"][2][t]
            for i in (0, 7, 299):
                tags = mc.draw_universes(toys.draw_for_seed(ll5d.TOY_SEEDS[t][0] + i, w.flux_p, w.groups))
                ui, ub, acc, _ = lb.nature_inputs(w.world, w.both, tags, w.r[t])
                self.assertGreater((acc["wt"] < 0).sum(), 100)
                small, sb = p2d.chosen(ui, ub)
                x = toys.build_full(small, sb, w.r[t], np.ones(N), np.ones(200), 1, expectation=False)[1]
                m = ui["pass_truth"]
                side = p2d.on_side_grid(small["MCgen"][m], (ui["w_truth"] * w.r[t])[m], x, small["edges"], "truth")
                np.testing.assert_allclose(z["truth_clipped"][i], c2.bins(side), rtol=1e-9)

    def test_ratio_and_shift_the_long_way(self):
        w, t = self.many, "ar23"
        z, inp = self.got["many"][2][t], w.inputs
        m = inp["pass_truth"]
        gen = inp["MCgen"][m].astype(float)
        area = np.outer(np.diff(c2.SIDE_PT), np.diff(c2.PZ))
        bins = lambda v, flux: np.concatenate([q.pq.views(), np.eye(205)]) @ c2.bins(np.histogram2d(gen[:, 0], gen[:, 1], bins=[c2.SIDE_PT, c2.PZ], weights=v * w.r[t][m])[0]     # noqa: E731
                                                                                   / area * 1e4 / (1e21 * 3e30) / flux[c2.own_parent()][:, None])
        draws = [mc.draw_universes(toys.draw_for_seed(s, w.flux_p, w.groups)) for s in range(ll5d.TOY_SEEDS[t][0], ll5d.TOY_SEEDS[t][0] + DRAWS)]
        a, b = [], []
        for tags in draws:
            v = inp["w_truth"] + sum(w.w[x] - inp["w_truth"] for x in tags)
            flux = w.flux[int(next(x for x in tags if x.startswith("Flux_"))[5:])]
            a.append(bins(np.maximum(v, 0)[m], flux))
            b.append(bins(v[m], flux))
        a, b = np.array(a), np.array(b)
        predicted = 0
        for band, k in sa.EXPECT.items():
            x = np.array([bins(w.w[f"{band}_{i}"][m], w.flux[i] if band == "Flux" else inp["flux"]) for i in range(k)])
            predicted = predicted + (np.average((x - np.average(x, axis=0, weights=w.flux_p)) ** 2, axis=0, weights=w.flux_p) if band == "Flux" else x.var(0))
        np.testing.assert_allclose(z["ratio"], a.var(0, ddof=1) / predicted, rtol=1e-6)
        np.testing.assert_allclose(z["ratio_unclipped"], b.var(0, ddof=1) / predicted, rtol=1e-6)
        np.testing.assert_allclose(z["truth_shift"], (a - b)[:300].mean(0), rtol=1e-6)
        self.assertGreater(np.max(z["truth_shift"] / a.mean(0)), .01)

    def test_what_it_says(self):
        out, said, z = self.got["many"]
        self.assertEqual(sorted(x.name for x in out.iterdir()), ["clip-ar23.npz", "clip-g18.npz", "limits.json"])
        lim = json.loads((out / "limits.json").read_text())
        self.assertEqual((lim["sets"], lim["draws"], lim["share"]), (SETS, DRAWS, .0025))
        for t in ("g18", "ar23"):
            m = json.loads(str(z[t]["meta"]))
            self.assertEqual((m["mean_log_limit"], m["limits_sha256"], m["truth"], m["draws"], m["first_seed"]), (lim["mean_log_limit"][t], said["limits.json"], t, DRAWS, ll5d.TOY_SEEDS[t][0]))
            self.assertEqual(set(m["mean_log_limit"]), {"spectra", "single bins"})
            self.assertEqual((z[t]["ratio"].shape, z[t]["truth_shift"].shape, z[t]["truth_clipped"].shape), ((235,), (235,), (300, 205)))
        self.assertLess(said["of them can become negative"], said["true events in the bins"])
        self.assertGreater(said["of them can become negative"], 1000)
        self.assertEqual(self.got["few"][1]["of them can become negative"], 0)
        np.testing.assert_array_equal(self.got["few"][2]["g18"]["truth_shift"], 0)
        np.testing.assert_array_equal(self.got["few"][2]["g18"]["ratio"], self.got["few"][2]["g18"]["ratio_unclipped"])

    def test_the_limits(self):
        """The same sets, calculated variation by variation. The limit is the second largest of 400: one quarter of 1% go beyond. A scatter without clipping stays inside."""
        w, (out, _, z) = self.few, self.got["few"]
        lim = json.loads((out / "limits.json").read_text())["mean_log_limit"]
        inp, m = w.inputs, w.inputs["pass_truth"]
        gen, unit = inp["MCgen"][m].astype(float), 1e4 / (1e21 * 3e30)
        for t in w.r:
            wide = {k: np.histogram2d(gen[:, 0], gen[:, 1], bins=[c2.SIDE_PT, c2.PZ], weights=(v * w.r[t])[m])[0] for k, v in (("", inp["w_truth"]), *w.w.items())}
            per = lambda x, flux: q.SUMS @ (x * unit / flux[c2.own_parent()][:, None]).ravel()  # noqa: E731
            predicted = 0
            for b, k in sa.EXPECT.items():
                x, p = np.array([per(wide[f"{b}_{i}"], w.flux[i] if b == "Flux" else inp["flux"]) for i in range(k)]), w.flux_p if b == "Flux" else np.full(k, 1 / k)
                predicted = predicted + p @ (x - p @ x) ** 2
            off = {b: np.array([wide[f"{b}_{i}"] - wide[""] for i in range(k)]) for b, k in sa.EXPECT.items()}
            logs = []
            for seed in np.random.SeedSequence(q.SEEDS[t]).spawn(SETS)[:40]:
                rng, x = np.random.default_rng(seed), wide[""][None]
                for b in ll5d.layout("all")[0]:
                    i = rng.choice(sa.EXPECT[b], size=DRAWS, p=w.flux_p if b == "Flux" else np.full(sa.EXPECT[b], 1 / sa.EXPECT[b]))
                    x = x + off[b][i]
                    flux = i if b == "Flux" else flux if b != ll5d.layout("all")[0][0] else None
                x = np.array([per(y, w.flux[f]) for y, f in zip(x, flux)])
                ratio = np.log(x.var(0, ddof=1) / predicted)
                logs.append((abs(ratio[:30].mean()), abs(ratio[30:].mean())))
            # the program's own values of these sets, and its limits from all of them
            np.testing.assert_allclose([x for _, x in self.seen[t][:40]], logs, rtol=1e-6)
            for i, (g, part) in enumerate((("spectra", slice(0, 30)), ("single bins", slice(30, 235)))):
                self.assertEqual(lim[t][g], sorted((x[i] for _, x in self.seen[t]), reverse=True)[1])
                self.assertLess(abs(np.log(z[t]["ratio"][part]).mean()), lim[t][g])

    def test_the_number_of_processes_changes_nothing(self):
        """Nor do the sizes of the pieces."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(q, "CHUNK", 7000), mock.patch.object(q, "ROWS", 900):
            _, said, z = self.many.go(d, processes=3)
        self.assertEqual(said["limits.json"], self.got["many"][1]["limits.json"])
        np.testing.assert_allclose(z["g18"]["ratio"], self.got["many"][2]["g18"]["ratio"], rtol=1e-12)

    def test_the_limits_come_first(self):
        """If the draws can't be made, the limits are already there; and nothing of a draw is."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(q, "experiments", side_effect=ValueError("no draws")):
            with self.assertRaisesRegex(ValueError, "no draws"):
                self.few.go(d, sets=200, processes=1)
            self.assertEqual([x.name for x in (Path(d) / "new").iterdir()], ["limits.json"])

    def test_refusals(self):
        w = self.few
        with tempfile.TemporaryDirectory() as d:
            for change, words in ((dict(edges=[EDGES[0], EDGES[1][:-1]] + EDGES[2:]), "other bins"), (dict(edges=[EDGES[0] * 1.01] + EDGES[1:]), "other bins")):
                with self.assertRaisesRegex(p2d.Stop, words):
                    q.work(dict(w.world, inputs=dict(w.inputs, **change)), w.r, w.flux_p, w.w.get, DRAWS, Path(d) / words.replace(" ", str(len(change["edges"][1]))) / str(change["edges"][0][1]), 1, 10)
            with self.assertRaisesRegex(p2d.Stop, "isn't finite"):
                q.work(w.world, w.r, w.flux_p, lambda t: w.w[t] * np.nan, DRAWS, Path(d) / "nan", 1, 10)
            real = q.unclipped
            with mock.patch.object(q, "unclipped", lambda *x: real(*x) * 1.00001), self.assertRaisesRegex(p2d.Stop, "isn't the long one"):
                self.many.go(d, sets=200, processes=1)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            base = [x for k in ("npz", "bkg", "bank", "detector-dir", "pins", "flux-constraint", "flux-table", "prep", "manifest") for x in (f"--{k}", "x")]
            base += [x for k in ("pins", "flux-table", "manifest", "own") for x in (f"--expect-{k}-sha256", "h")] + ["--own", "o", "--map", "m", "--processes", "2"]

            def go(out, n, threads="1"):
                said = io.StringIO()
                with contextlib.redirect_stdout(said), mock.patch.dict("os.environ", {k: threads for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}):
                    return q.main([*base, "--out", str(out), "--draws", str(n)]), said.getvalue()
            self.assertIn("exists", go(d, 9000)[1])
            self.assertIn("300 to 9,000", go(Path(d) / "a", 9001)[1])
            self.assertIn("300 to 9,000", go(Path(d) / "a", 299)[1])
            self.assertIn("one thread", go(Path(d) / "a", 300, "2")[1])
            seen = []
            own = {"map": {"sha256": "x"}}

            def work(world, r, flux_p, load, n, out, processes):
                seen.append((ll5d.TOY_SEEDS["g18"][0], n, processes, sorted(r), load("T_0"), sa.INPUT_NPZ_SHA256[:8]))
                return {"done": 1}

            def weights(run, world, a, tag):
                self.assertEqual(run.role, "toy")
                return {"wt": "with nan"}, {"wt": f"weights of {tag}"}
            with mock.patch.object(p2d.own139, "read_list", lambda *a: own), mock.patch.object(p2d.own139, "read_map", lambda *a: None), mock.patch.object(p2d.own139, "bytes_of", lambda f: b""), \
                    mock.patch.object(ll5d, "load_world", lambda a: ({}, {})), mock.patch.object(ll5d, "truths_r", lambda w, prep, ts: (dict.fromkeys(ts), dict.fromkeys(ts, {"passes": True}))), \
                    mock.patch.object(mc, "via_noatime", lambda f, x: None), mock.patch.object(p2d.Run, "verified_weights", weights), mock.patch.object(q, "work", work):
                steps, bound = [], p2d.bind139.bound
                with mock.patch.object(p2d.bind139, "bound", lambda step: steps.append(step) or bound(step)):
                    rc, said = go(Path(d) / "a", 9000)
                self.assertEqual(steps, ["unfold"])
                self.assertEqual((rc, seen), (0, [(4_821_000, 9000, 2, ["ar23", "g18"], "weights of T_0", "3fcf34c2")]), said)
                with mock.patch.object(ll5d, "truths_r", lambda w, prep, ts: (dict.fromkeys(ts), dict.fromkeys(ts, {"passes": False}))):
                    self.assertIn("isn't positive", go(Path(d) / "a", 9000)[1])

    def test_seeds(self):
        self.assertFalse(set(q.SEEDS.values()) & set(pr.SEEDS.values()))
        with p2d.bind139.bound("unfold"):
            a, b = (set(range(ll5d.TOY_SEEDS[t][0], ll5d.TOY_SEEDS[t][0] + 9000)) for t in ("g18", "ar23"))
        self.assertFalse(a & b)


if __name__ == "__main__":
    unittest.main()
