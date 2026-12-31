#!/usr/bin/env python3
"""Tests of pseudo_ibu_readout.py on made-up products in the real files' form, against the tests' own functions and, for N and M, against sets made one by one.
    python3 -B test_pseudo_ibu_readout.py"""
import dataclasses
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "few_vars")]
import pseudo_ibu_readout as q  # noqa: E402
import test_pseudo_readout as tr  # noqa: E402

pr, pb, c2, ib, sha, npz, N, SETS = q.pr, q.pb, q.c2, q.ib, tr.sha, tr.npz, tr.N, tr.SETS
NOT_REPORTED = next(b for b in range(224) if b not in c2.KEEP)
OFTEN = {"g18": {c2.KEEP[3]: 16, c2.KEEP[4]: 15, NOT_REPORTED: 300}, "ar23": {c2.KEEP[7]: 299}}             # below zero: published bin -> in how many experiments
BELOW = "published bins below zero after the subtraction"
q.SEES, REAL_SEES = 60, q.SEES
run = tr.run


class World(tr.World):
    """All 1,204 products of two made-up tunes, and the other inputs."""

    def __init__(self, **kw):
        with ib.ours():
            super().__init__(**kw)

    @staticmethod
    def beside():
        return {"run periods": .02 ** 2 * np.eye(N), "scale factors": np.zeros((N, N))}

    def product(self, m):
        raw = super().product(m)
        a = c2.arrays(raw)
        meta, i = json.loads(str(a.pop("meta"))), int(m["item"].rpartition("_")[2]) if m["role"] in ("toy", "stat") else 0
        zero = [int(b) for b, n in OFTEN[m["truth"]].items() if m["role"] == "toy" and i - pb.TOYS[m["truth"]] < n]
        meta["ibu"] = {"facts": {BELOW: zero}} | ({"rounding": {"true": {"can": i, "moved": 50 - i}, "background": {"can": 0, "moved": 0}}} if m["role"] == "stat" else {})
        return npz(**a, meta=json.dumps(meta))

    def write(self, d, **change):
        d = Path(d)
        (d / "same.json").write_text(json.dumps({"schema": "pibu-same/1", "verdict": "PASS", "differ": {}, "compared": {"g18": 350, "ar23": 350}} | change.pop("same", {})))
        checked = {"schema": "pibu-check/1", "products": 1204, "pseudo_ibu_sha256": q.pi.programs()} | change.pop("checked", {})
        pin = {"path": "same.json", "sha256": sha((d / "same.json").read_bytes())}
        return super().write(d, checked=checked, **{"schema": "pibu-inputs/1", "same": pin} | change)


def limits(d, i, h, name="lim.json"):
    return run_q("limits", "--inputs", i, "--expect-inputs-sha256", h, "--out", Path(d) / name, "--workers", 1)


def run_q(*a):
    with mock.patch.object(tr, "q", q):
        return run(*a)


def both(world, d, **change):
    d = Path(d)
    i, h = world.write(d, **change)
    rc, said = limits(d, i, h)
    assert rc == 0, said
    rc, said = run_q("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", d / "lim.json", "--expect-limits-sha256", sha((d / "lim.json").read_bytes()), "--out", d / "read.json", "--workers", 1)
    assert rc == 0, said
    return json.loads((d / "read.json").read_text()), json.loads((d / "lim.json").read_text()), said


GOOD, CHANCE = World(), pr.ChanceOfCount()                         # pr.ChanceOfCount is test_pseudo_readout.py's kept one


class Temp(tr.Temp):
    pass


class Reads(Temp):
    def test_the_same_numbers_as_in_memory(self):
        got, lim, said = both(GOOD, self.d)
        self.assertEqual((got["verdict"], got["status"], got["schema"], lim["schema"], got["outcome"]["row"]), ("READ", "TRIAL", "pibu-reading/1", "pibu-limits/1", "A"))
        self.assertEqual(lim["seeds"], {"g18": 2027012201, "ar23": 2027012202, "error of k": 2027012203, "sees": 2027012204})
        for n, t in enumerate(pb.TUNES):
            x, one = tr.as_read(GOOD, t), got["tunes"][t]
            r, count, _, _ = pr.summary(x, *GOOD.toys[t], x.stat)
            np.testing.assert_allclose(one["ratio"], r, rtol=1e-9)
            self.assertEqual(one["count"], count.tolist())
            want = pr.limits(pr.simulate(x, q.SEEDS[t], SETS), CHANCE)
            for k in pr.NAMES:
                self.assertAlmostEqual(lim["tunes"][t]["limits"][k] / want["limits"][k], 1, 8)
            self.assertAlmostEqual(one["error_of_k"], pr.error_of_k(x, *GOOD.toys[t][:2], want["mean_r"], seed=2027012203), 8)
            np.testing.assert_allclose(lim["clipping"][t]["shift_over_C_e"], 1e-3 * (x.M @ x.centre) / np.sqrt(x.variances(x.stat)[2]), rtol=1e-6)
            more = .02 ** 2 * np.diag(x.M @ np.diag(x.centre ** 2) @ x.M.T)
            self.assertEqual(one["count_beside"], {"with the run periods": pr.summary(x, *GOOD.toys[t], x.stat, more=more)[1].tolist()})
            y = pr.Tune(x.centre, x.bands | GOOD.newer[t], x.flux_p, x.stat, x.lateral, x.models, x.sums)
            np.testing.assert_allclose(one["C_e_with_version_2_detector_weights_over_C_e"], y.variances(y.stat)[2] / x.variances(x.stat)[2], rtol=1e-9)
            name = lambda b: f"pT {b // 16}, p-parallel {b % 16}"  # noqa: E731
            self.assertEqual(one["below_zero"], {name(b): k for b, k in OFTEN[t].items()})
            self.assertEqual(one["below_zero_often"], [name(b) for b, k in OFTEN[t].items() if k > 15 and b in c2.KEEP])
            self.assertEqual(one["rounding"], {"true": {"can": 50, "moved": 49}, "background": {"can": 0, "moved": 0}})
            sees = q.sees(x, [2027012204, n], want, CHANCE, np.ones(pr.ALL, bool), sets=q.SEES)
            self.assertEqual((lim["sees"][t]["N"], lim["sees"][t]["M"]), (sees["N"], sees["M"]))
        self.assertEqual(got["sees_both"], lim["sees_both"])
        self.assertNotIn("row", said)

    def test_two_processes_give_the_same(self):
        x = tr.as_read(GOOD, "g18")
        lim, used = pr.limits(pr.simulate(x, 1, SETS), CHANCE), np.arange(pr.ALL) != 100
        with mock.patch.object(pr, "ChanceOfCount", type(CHANCE)):                             # the other processes look it up by its name
            a, b = (q.sees(x, [5, 0], lim, CHANCE, used, w, sets=120) for w in (1, 2))
        self.assertEqual((a["N"], a["M"]), (b["N"], b["M"]))
        np.testing.assert_array_equal(a["share"], b["share"])

    def test_the_other_rows(self):
        got, _, _ = both(World(scatter=1.35), self.d)
        self.assertEqual((got["outcome"]["row"], got["enlargement"]["for_IBU"]), ("B", max(got["tunes"][t]["k"] for t in pb.TUNES)))
        self.assertTrue(got["enlargement"]["holds_at_both"])
        x, w = tr.as_read(GOOD, "g18"), got["enlargement"]["checks"]["g18"]
        self.assertAlmostEqual(w["with"], got["tunes"]["ar23"]["k"], 12)
        want = pr.limits(pr.simulate(x, q.SEEDS["g18"], SETS, k=w["with"]), CHANCE)
        for k in pr.NAMES:
            self.assertAlmostEqual(w["limits"][k] / want["limits"][k], 1, 8)
        (self.d / "c").mkdir()
        got, _, _ = both(World(offset=6), self.d / "c")
        self.assertEqual(got["outcome"]["row"], "C")

    def test_clipping(self):
        ratio = np.ones(pr.ALL)
        ratio[100] = 1.3
        got, lim, _ = both(GOOD, self.d, clip={"ratio": ratio})
        self.assertEqual([lim["clipping"][t]["left_out"] for t in pb.TUNES], [[100], [100]])
        x, used = tr.as_read(GOOD, "ar23"), np.arange(pr.ALL) != 100
        want = q.sees(x, [2027012204, 1], pr.limits(pr.simulate(x, q.SEEDS["ar23"], SETS), CHANCE, used), CHANCE, used, sets=q.SEES)
        self.assertEqual((lim["sees"]["ar23"]["N"], lim["sees"]["ar23"]["M"]), (want["N"], want["M"]))
        (self.d / "c").mkdir()
        ratio[0] = 1.3
        got, lim, _ = both(GOOD, self.d / "c", clip={"ratio": ratio})
        self.assertEqual((got["verdict"], lim["verdict"], "sees" in lim, "outcome" in got), ("NOT EVALUATED: clipping",) * 2 + (False, False))


class Sees(unittest.TestCase):
    """N and M, against sets that pseudo_read.one_set makes, one at a time, with the offset put in."""

    def test_a_set_before_its_offset(self):
        x = tr.as_read(GOOD, "g18")
        x = dataclasses.replace(x, models=10 * x.models)           # large, so that the normalization's part of the offset shows
        for s in range(5):
            r, count, _, h = pr.one_set(x, np.random.default_rng(s))
            base = q.base_set(x, np.random.default_rng(s))
            *_, h2, normal = base
            self.assertEqual(q.count_of(base, normal @ x.mod @ x.M.T).tolist(), count.tolist())
            np.testing.assert_allclose(h, h2, rtol=1e-12)
        a = q.offsets(np.array([.1, .2, .3]))
        self.assertEqual(a.shape, (3, 2, 19, 3))
        self.assertEqual((a[1, 0, 0].tolist(), a[1, 1, 18].tolist(), a[2, 1, 1].tolist()), ([.1, -1, .3], [.1, 10, .3], [.1, .2, 1.5]))

    def one_by_one(self, x, lim, used, sets, seed):
        """The shares, by giving one_set a stream whose first three normal numbers are the wanted ones."""
        class Stream:
            def __init__(self, s, j, m):
                self.g, self.first, self.j, self.m = np.random.default_rng(s), True, j, m

            def normal(self, size):
                v = self.g.normal(size=size)
                if self.first:
                    v[self.j], self.first = self.m, False
                return v

            def __getattr__(self, k):
                return getattr(self.g, k)
        seeds, out = np.random.SeedSequence(seed).spawn(sets), {}
        for j in range(3):
            for m in (-7., -1.5, 2., 10.):
                out[j, m] = np.mean([any(pr.tests(pr.one_set(x, Stream(s, j, m)), lim, CHANCE, used)["beyond"][k] for k in pr.NAMES[3:]) for s in seeds])
        N = 100 * np.mean([any(pr.tests(pr.one_set(x, np.random.default_rng(s), wrong={"scatter": 1.12}), lim, CHANCE, used)["beyond"][k] for k in pr.NAMES[:3]) for s in seeds])
        return N, out

    def test_against_sets_one_by_one(self):
        x, used = tr.as_read(GOOD, "ar23"), np.arange(pr.ALL) != 60
        lim = pr.limits(pr.simulate(x, 3, SETS), CHANCE, used)
        got = q.sees(x, [9, 1], lim, CHANCE, used, sets=30)
        N, want = self.one_by_one(x, lim, used, 30, [9, 1])
        self.assertAlmostEqual(got["N"], N, 12)
        self.assertGreater(N, 0)
        for (j, m), v in want.items():
            self.assertAlmostEqual(got["share"][j, int(m > 0), int(2 * abs(m)) - 2], v, 12)
        self.assertGreater(len(set(want.values())), 2)
        for j in range(3):
            for s in (0, 1):
                y = got["share"][j, s]
                self.assertEqual(got["M"][j][s], (np.flatnonzero(y >= .5)[0] / 2 + 1) if (y >= .5).any() else None)

    def test_bins_that_are_left_out(self):
        """The generators move four bins only, so that no spectrum changes: M sees it only if they count."""
        x, all_, where = tr.as_read(GOOD, "g18"), np.ones(pr.ALL, bool), {int(b): i for i, b in enumerate(c2.KEEP)}
        four, move, used = [where[b] for b in (100, 101, 116, 117)], np.full(pr.N_BIN, 1e-9), all_.copy()
        move[four] = .04 * np.array([1, -1, -1, 1]) * x.centre[four[0]] / x.centre[four]
        used[np.array(four) + 30] = False
        x = dataclasses.replace(x, models=np.outer([1, 0, 0], move))
        sim = pr.simulate(x, 3, SETS)
        with_them, without = (q.sees(x, [9, 1], pr.limits(sim, CHANCE, u), CHANCE, u, sets=10)["share"] for u in (all_, used))
        self.assertEqual((with_them[0, :, -1].tolist(), without.max() < .5), ([1, 1], True), without)

    def test_the_sentence_s_rule(self):
        one = lambda N, *m: {"N": N, "M": [[m[0], m[1]], [m[2], m[3]], [m[4], m[5]]]}  # noqa: E731
        a, b = q.both_tunes({"g18": one(40., 2., 3, 4, 5, 6, 7), "ar23": one(60., 3, 3, 3, 3, 3, 9.5)}), q.both_tunes({"g18": one(51., 1.5, None, 4, 5, 6, 7), "ar23": one(60., 3, 3, 3, 3, 3, 3)})
        self.assertEqual(list(a.values()), [40., 2., 9.5, True, True])
        self.assertEqual(list(b.values()), [51., 1.5, "more than 10", False, False])
        self.assertEqual(list(q.both_tunes({"g18": one(50., *[None] * 6)}).values()), [50., "more than 10", "more than 10", True, True])

    def test_the_declaration_s_numbers(self):
        self.assertEqual((REAL_SEES, q.WIDER, q.SHARE, q.STEPS[0], q.STEPS[-1], len(q.STEPS), q.OFTEN, q.NUMBER), (2000, 1.12, .5, 1., 10., 19, 15, 1204))


class Refuses(Temp):
    def stops(self, why, **change):
        i, h = GOOD.write(self.d, **change)
        rc, said = limits(self.d, i, h)
        self.assertEqual(rc, 2, said)
        self.assertIn(why, said)
        self.assertFalse((self.d / "lim.json").exists())

    def put(self, name, raw):
        (self.d / name).write_bytes(raw)
        return {"path": name, "sha256": sha(raw)}

    def test_inputs(self):
        self.stops("a REAL reading needs the bound declaration", status="REAL", sets=pr.SETS, declaration=self.put("d.md", b"bound"))          # none is bound yet
        with mock.patch.object(q, "DECLARATION", sha(b"bound")), mock.patch.object(pr, "SETS", SETS):
            for bad in ({}, {"declaration": self.put("e.md", b"other")}, {"sets": SETS + 1}):
                self.stops("a REAL reading needs the bound declaration", status="REAL", **{"declaration": None if not bad else self.put("d.md", b"bound")} | bad)
            real = {"status": "REAL", "declaration": self.put("d.md", b"bound")}
            with mock.patch.object(World, "beside", staticmethod(lambda: {"run periods": np.zeros((N, N)), "scale factors": np.zeros((N, N))})):
                self.stops("with the run periods", **real)
            i, h = GOOD.write(self.d, **real)
            self.assertEqual(limits(self.d, i, h)[0], 0)
            lim = json.loads((self.d / "lim.json").read_text())
            self.assertEqual(lim["status"], "REAL")
            (self.d / "lim.json").unlink()
        self.stops("not pibu-inputs/1", schema="p2d-inputs/1")
        self.stops("not pibu-inputs/1", sets=199)
        with mock.patch.object(World, "beside", staticmethod(tr.World.beside)):
            self.stops("holds scale factors")

    def test_the_checks(self):
        for bad in ({"verdict": "FAIL"}, {"schema": "p2d-check/1"}, {"products": 1206}):
            self.stops("isn't a PASS of all 1,204", checked=bad)
        for bad in ({"pseudo_2d_sha256": "0" * 64}, {"pseudo_ibu_sha256": q.pi.programs() | {"ibu2.py": "0"}}):
            self.stops("made by another program", checked=bad)
        for bad in ({"verdict": "FAIL"}, {"schema": "x"}, {"differ": {"a": ["truth"]}}):
            self.stops("comparison with the 2D test's draws", same=bad)
        self.stops("isn't the checked product", raw={"pibu_g18_stat_7": GOOD.raw["pibu_g18_stat_8"]})
        self.stops("exactly the checked products", raw={"pibu_g18_stat_51": GOOD.raw["pibu_g18_stat_8"]})

    def test_the_order(self):
        i, h = GOOD.write(self.d)
        with mock.patch.object(q.Files, "product", autospec=True, side_effect=q.Files.product) as f:
            self.assertEqual(limits(self.d, i, h)[0], 0)
        names = {c.args[1] for c in f.call_args_list}
        self.assertEqual((len(names), [n for n in names if "_toy_" in n]), (2 * (1 + 175 + 50 + 1), []))
        with mock.patch.object(q.Files, "clipping", lambda self, t, x: self.product("pibu_g18_toy_all_4821000") and {"stop": ["x"]}):
            self.assertIn("opened before the limits exist", limits(self.d, i, h, "other.json")[1])
        lim = json.loads((self.d / "lim.json").read_text())
        for change in ({"sets": 7}, {"schema": "p2d-limits/1"}, {"code_sha256": {}}, {"inputs_sha256": "0"}):
            raw = json.dumps(lim | change).encode()
            (self.d / "l2.json").write_bytes(raw)
            rc, said = run_q("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", self.d / "l2.json", "--expect-limits-sha256", sha(raw), "--out", self.d / "r.json", "--workers", 1)
            self.assertEqual((rc, "from other inputs" in said, (self.d / "r.json").exists()), (2, True, False))
        lim["tunes"]["ar23"]["first_sets_sha256"] = "0"
        raw = json.dumps(lim).encode()
        (self.d / "l3.json").write_bytes(raw)
        self.assertIn("ar23: the simulated sets don't come out again", run_q("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", self.d / "l3.json", "--expect-limits-sha256", sha(raw), "--out", self.d / "r.json", "--workers", 1)[1])

    def test_everything_is_put_back(self):
        self.assertIs(q.pq.Files, q.Files.__mro__[1])
        self.assertEqual((pb.p2d.TAG, q.pq.make_limits.__module__), ("p2d", "pseudo_readout"))


if __name__ == "__main__":
    unittest.main()
