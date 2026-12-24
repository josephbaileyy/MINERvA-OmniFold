"""Tests of lt_shapes.py on made-up events (no LightGBM, no cluster, no real file).

Run: python3 -B nd-unfolding/larger_trees/test_lt_shapes.py
The expected weights and sizes are worked out here a second way, not read from the code under test.
"""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
_TMP = tempfile.TemporaryDirectory(prefix="lt-test-")
Path(_TMP.name, "ROOT.py").write_text("class gROOT:\n    SetBatch = staticmethod(lambda flag: None)\n")
for _p in (_TMP.name, HERE, ND, ND / "tier3", ND / "pv-ladder"):
    sys.path.insert(1, str(_p))
import lt_shapes as S  # noqa: E402
import pvl_lib  # noqa: E402
import s5n_pseudo  # noqa: E402

AXES = ("pt", "pz", "eavail", "q3", "W")
EDGES = [np.asarray(pvl_lib.FINE[a], float) for a in AXES]
SHAPE = tuple(len(e) - 1 for e in EDGES)
N_FINE = int(np.prod(SHAPE))
NAMES = ["tilt_W", "prod_pt_eavail", "prod_pz_w", "tilt_eavail", "tilt_q3_neg", "bump_low_q3"]
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def made_up(n=60000, seed=3, rho=0.8):
    """Correlated, skewed events: some off the grid, some with the -9999 sentinel, some not signal."""
    rng = np.random.default_rng(seed)
    u = rng.standard_normal((n, 5))
    for k in range(1, 5):
        u[:, k] = rho * u[:, 0] + np.sqrt(1 - rho ** 2) * u[:, k]
    gen = np.column_stack([0.6 * np.exp(0.5 * u[:, 0]), 5.0 * np.exp(0.5 * u[:, 1]), 0.35 * np.exp(0.9 * u[:, 2]),
                           0.7 * np.exp(0.5 * u[:, 3]), 1.4 * np.exp(0.3 * u[:, 4])])
    gen[:50] = -9999.0
    signal = np.ones(n, bool)
    signal[50:80] = False
    w = rng.uniform(0.5, 1.5, n)
    return {"MCgen": gen.astype(np.float32), "pass_truth": signal, "w_truth": w, "edges": EDGES,
            "denom_nd": np.full(SHAPE, 7.0), "flux": np.linspace(1.0, 2.0, SHAPE[0]), "data_pot": 3.0, "n_nucleons": 5.0}


def on_grid(inp):
    g = np.asarray(inp["MCgen"], float)
    return np.all([(g[:, k] >= e[0]) & (g[:, k] <= e[-1]) for k, e in enumerate(EDGES)], axis=0)


def fine_map(inp, n_cells=16):
    """Sixteen made-up reporting cells, each with many events: bands of W and available energy."""
    idx = np.unravel_index(np.arange(N_FINE), SHAPE)
    return np.where(True, (idx[2] % 4) * 4 + idx[4] % 4, -1)


class Shapes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inp = made_up()
        cls.fm = fine_map(cls.inp)
        cls.rec = S.measure(cls.inp, cls.fm)
        cls.on = on_grid(cls.inp) & cls.inp["pass_truth"]
        cls.w = cls.inp["w_truth"][cls.on]
        cls.x = {a: np.asarray(cls.inp["MCgen"], float)[cls.on, k] for k, a in enumerate(AXES)}

    def z(self, a):
        m = np.average(self.x[a], weights=self.w)
        return (self.x[a] - m) / np.sqrt(np.average((self.x[a] - m) ** 2, weights=self.w))

    def up(self):
        """The known tilt at +0.3, worked out here: q3 standardized in each cell of available energy and W."""
        ie = np.clip(np.searchsorted(EDGES[2], self.x["eavail"], side="right") - 1, 0, SHAPE[2] - 1)
        iw = np.clip(np.searchsorted(EDGES[4], self.x["W"], side="right") - 1, 0, SHAPE[4] - 1)
        r = np.ones(len(self.w))
        for c in np.unique(ie * 100 + iw):
            on = ie * 100 + iw == c
            q, w = self.x["q3"][on], self.w[on]
            m = np.average(q, weights=w)
            sd = np.sqrt(np.average((q - m) ** 2, weights=w))
            z = np.clip((q - m) / (sd if sd > 0 else 1), -2, 2)
            r[on] = 1 + 0.3 * (z - np.average(z, weights=w))
        return r

    def test_known_tilt_agrees_with_the_projects_when_all_are_signal(self):
        inp = dict(self.inp, pass_truth=np.ones(len(self.inp["w_truth"]), bool))
        on = on_grid(inp)
        want = S.s5c_pseudo.truth_weight("q3_given_eavail_w", inp["MCgen"], EDGES, 0.3, w_truth=inp["w_truth"])
        np.testing.assert_array_equal(S.known_tilt(inp, on, 0.3), want[on])

    def expected(self, name, a):
        if name == "bump_low_q3":
            r = 1 + a * np.exp(-0.5 * ((self.x["q3"] - 0.6) / 0.2) ** 2 - 0.5 * ((self.x["eavail"] - 0.25) / 0.15) ** 2)
            return r / np.average(r, weights=self.w)
        s = {"tilt_W": lambda: self.z("W"), "tilt_eavail": lambda: self.z("eavail"),
             "prod_pt_eavail": lambda: self.z("pt") * self.z("eavail"), "prod_pz_w": lambda: self.z("pz") * self.z("W")}[name]()
        s = np.clip(s, -2, 2)
        return 1 + a * (s - np.average(s, weights=self.w))

    def size_of(self, r_on):
        """The rms change of the cells, from each cell's flux-weighted mean of r (the denominator is flat here)."""
        g = np.asarray(self.inp["MCgen"], float)[self.on]
        idx = [np.clip(np.searchsorted(e, g[:, k], side="right") - 1, 0, len(e) - 2) for k, e in enumerate(EDGES)]
        cell = (idx[2] % 4) * 4 + idx[4] % 4
        # completeness_f = ofin_f / 7, so a cell's sum is 7 x (sum over its filled fine cells of the mean r / flux)
        flat = np.ravel_multi_index(idx, SHAPE)
        den = np.bincount(flat, self.w, N_FINE)
        mean_r = np.divide(np.bincount(flat, self.w * r_on, N_FINE), den, out=np.zeros(N_FINE), where=den > 0)
        flux = np.repeat(self.inp["flux"], N_FINE // SHAPE[0])
        top = np.bincount(self.fm, mean_r / flux, 16)
        bot = np.bincount(self.fm, (den > 0) / flux, 16)
        self.assertEqual(set(cell), set(range(16)))
        return np.sqrt(np.mean((top / bot - 1) ** 2))

    def test_the_six_names_in_order(self):
        self.assertEqual(list(self.rec["shapes"]), NAMES)
        self.assertEqual(S.check_record(json.loads(json.dumps(self.rec))), self.rec["shapes"])

    def test_weights_worked_out_again(self):
        for name in NAMES:
            if name == "tilt_q3_neg":
                continue
            c = self.rec["shapes"][name]
            r = S.weight(name, self.inp, c)
            np.testing.assert_allclose(r[self.on], self.expected(name, c["strength"]), rtol=1e-12, err_msg=name)
            self.assertTrue(np.all(r[~self.on] == 1.0))

    def test_known_tilt_is_mirrored(self):
        r = S.weight("tilt_q3_neg", self.inp, self.rec["shapes"]["tilt_q3_neg"])
        np.testing.assert_allclose(r[self.on] - 1, -(self.up() - 1), atol=1e-12)
        self.assertTrue(np.all(r[~self.on] == 1.0))
        self.assertEqual(self.rec["shapes"]["tilt_q3_neg"]["strength"], -0.3)

    def test_total_weight_and_positive(self):
        for name in NAMES:
            r = S.weight(name, self.inp, self.rec["shapes"][name])
            self.assertAlmostEqual(np.sum(self.w * r[self.on]) / np.sum(self.w), 1.0, delta=1e-9)
            self.assertGreater(r.min(), 0, name)

    def test_sizes(self):
        self.assertAlmostEqual(self.rec["target_size"], self.size_of(self.up()), delta=1e-12)
        for name in NAMES[:4] + NAMES[5:]:
            c = self.rec["shapes"][name]
            self.assertAlmostEqual(c["size"], self.size_of(self.expected(name, c["strength"])), delta=1e-12, msg=name)
            if c["at_limit"]:
                self.assertLess(c["size"], self.rec["target_size"] * 1.01)
            else:  # rounding the strength moves the size by less than half a unit of the third decimal
                self.assertAlmostEqual(c["size"] / self.rec["target_size"], 1, delta=0.6e-3 / c["strength"] * 1.1)

    def test_at_least_two_shapes_are_free_of_their_limit(self):
        """Otherwise the size rule wouldn't be tested above."""
        self.assertGreaterEqual(sum(not self.rec["shapes"][n].get("at_limit", True) for n in NAMES), 2)

    def test_limits_keep_every_weight_above_a_tenth(self):
        """Strongly correlated observables plus a few events that go the other way: the products' shift is large and
        some events sit at -2, so 0.45 alone would give negative weights."""
        inp = made_up(rho=0.97)
        rng = np.random.default_rng(5)
        for k, v in ((0, 2.5), (1, 20.0), (2, 0.02), (4, 0.95)):  # high pT and p_parallel, low E_avail and W
            inp["MCgen"][100:300, k] = v * rng.uniform(0.98, 1.02, 200)
        rec = S.measure(inp, np.zeros(N_FINE, int) + np.arange(N_FINE) % 16)
        for name in ("tilt_W", "tilt_eavail", "prod_pt_eavail", "prod_pz_w"):
            c = dict(rec["shapes"][name])
            c["strength"] = c["limit"]
            r = S.weight(name, inp, c)
            self.assertGreaterEqual(r.min(), 0.1 - 1e-12, name)
        for name in ("prod_pt_eavail", "prod_pz_w"):
            c = dict(rec["shapes"][name])
            self.assertLess(c["limit"], 0.45, name)
            with self.assertRaisesRegex(S.ShapeError, "not positive", msg=name):
                S.weight(name, inp, dict(c, strength=0.45))

    def test_refuses_a_negative_weight(self):
        c = dict(self.rec["shapes"]["tilt_W"], strength=0.9)
        with self.assertRaisesRegex(S.ShapeError, "not positive"):
            S.weight("tilt_W", self.inp, c)

    def test_refuses_a_changed_total(self):
        c = dict(self.rec["shapes"]["tilt_W"])
        c["shift"] += 1e-6
        with self.assertRaisesRegex(S.ShapeError, "total weight"):
            S.weight("tilt_W", self.inp, c)

    def test_refuses_another_shapes_constants(self):
        with self.assertRaises(S.ShapeError):
            S.weight("tilt_W", self.inp, self.rec["shapes"]["tilt_eavail"])

    def test_record_is_checked(self):
        def broken(change):
            rec = copy.deepcopy(self.rec)
            change(rec)
            with self.assertRaises(S.ShapeError):
                S.check_record(rec)
        broken(lambda r: r["shapes"].pop("tilt_W"))
        broken(lambda r: r["shapes"]["tilt_W"].update(strength=0.46, limit=0.46))
        broken(lambda r: r["shapes"]["tilt_W"].update(strength=0.4001))
        broken(lambda r: r["shapes"]["tilt_W"].update(strength=-0.1))
        broken(lambda r: r["shapes"]["tilt_W"].update(axes=["pt"]))
        broken(lambda r: r["shapes"]["bump_low_q3"].update(strength=2.5, limit=2.5))
        broken(lambda r: r["shapes"]["tilt_q3_neg"].update(strength=0.3))
        broken(lambda r: r.update(schema="x"))
        broken(lambda r: r.update(target_size=0))

    def test_counts(self):
        self.assertEqual(self.rec["events_in_grid"], int(self.on.sum()))
        self.assertEqual(self.rec["in_grid_not_signal"], int(np.sum(on_grid(self.inp) & ~self.inp["pass_truth"])))
        self.assertGreater(self.rec["in_grid_not_signal"], 0)


class Draw(unittest.TestCase):
    def test_against_sha256_worked_out_here(self):
        key = {n: hashlib.sha256((COMMIT + ":" + n).encode()).hexdigest() for n in NAMES}
        order = sorted(NAMES, key=key.get)
        d = S.draw(COMMIT)
        self.assertEqual(d["held_back"], order[:2])
        self.assertEqual(d["development"], dict(zip(("D1", "D2", "D3", "D4"), order[2:])))

    def test_every_shape_can_be_held_back(self):
        seen = set()
        for i in range(60):
            seen.update(S.draw(f"{i:040x}")["held_back"])
        self.assertEqual(seen, set(NAMES))

    def test_only_a_full_lowercase_commit(self):
        for bad in (COMMIT[:12], COMMIT.upper(), COMMIT + "\n", COMMIT + "0", ""):
            with self.assertRaises(S.ShapeError, msg=repr(bad)):
                S.draw(bad)


class Weak(unittest.TestCase):
    def setUp(self):
        self.rec = copy.deepcopy(Shapes.rec) if hasattr(Shapes, "rec") else S.measure(made_up(), fine_map(None))
        self.d = S.draw(COMMIT)
        for c in self.rec["shapes"].values():
            c["size"] = self.rec["target_size"]

    def shrink(self, names, part):
        for n in names:
            self.rec["shapes"][n]["size"] = part * self.rec["target_size"]

    def test_one_weak_goes_on_two_stop(self):
        dev = list(self.d["development"].values())
        self.shrink(dev[:1], 0.49)
        S.check_strong(self.rec, self.d)
        self.shrink(dev[1:2], 0.49)
        with self.assertRaisesRegex(S.ShapeError, "ask the director"):
            S.check_strong(self.rec, self.d)

    def test_exactly_half_is_not_weak(self):
        self.shrink(self.d["development"].values(), 0.5)
        S.check_strong(self.rec, self.d)

    def test_held_back_ones_do_not_count(self):
        self.shrink(self.d["held_back"], 0.1)
        S.check_strong(self.rec, self.d)


class Truth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inp = made_up(20000)
        cls.rec = S.measure(cls.inp, fine_map(None))
        cls.d = S.draw(COMMIT)

    def call(self, name, amplitude=None, rec=None):
        rec = self.rec if rec is None else rec
        a = rec["shapes"].get(name, {}).get("strength") if amplitude is None else amplitude
        with S.shape_truth(COMMIT):
            return s5n_pseudo.truth_weight("lt_shape:" + name, self.inp, a, rec)

    def test_a_development_truth(self):
        n = self.d["development"]["D1"]
        np.testing.assert_array_equal(self.call(n), S.weight(n, self.inp, self.rec["shapes"][n]))

    def test_refusals(self):
        for n in self.d["held_back"]:
            with self.assertRaisesRegex(S.ShapeError, "held back"):
                self.call(n)
        with self.assertRaisesRegex(S.ShapeError, "not a development truth"):
            self.call("tilt_pt", 0.1)
        with self.assertRaisesRegex(S.ShapeError, "not the committed"):
            self.call(self.d["development"]["D1"], 0.123456)

    def test_other_truths_pass_through_and_it_is_taken_out(self):
        before = s5n_pseudo.truth_weight
        with S.shape_truth(COMMIT):
            got = s5n_pseudo.truth_weight("q3_given_eavail_w", self.inp, 0.3, None)
            self.assertIsNot(s5n_pseudo.truth_weight, before)
        self.assertIs(s5n_pseudo.truth_weight, before)
        np.testing.assert_array_equal(got, before("q3_given_eavail_w", self.inp, 0.3, None))


if __name__ == "__main__":
    unittest.main(verbosity=1)
