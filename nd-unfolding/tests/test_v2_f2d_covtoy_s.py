"""Tests for v2_f2d_covtoy_s: the (S) toys' added blocks (COVTOY-S-DECLARATION.md rev 4, sections 2-4 and 6).

B1/B3 (the director's ruling on read 1): the construction's error covariance is Cov(E_0) + S, exactly, and the
reference's laws match it under check_matched. B2: the reader's one-cell example gives the additive model's 0.7500
both in the reference simulator and in the construction, not the product model's 0.5040."""
from __future__ import annotations

import hashlib
import itertools
import math
import sys
import unittest
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_covtoy_s as cs  # noqa: E402  (first, so the module under test is the one beside these tests)
import fd_1b_null as fn  # noqa: E402
import fd_1b_score as fs  # noqa: E402
import v2_f2d_grade as vg  # noqa: E402

BANDS = fs.sa.LATERAL_BANDS
E_SHARES = {"PA": 0.45, "PB": 0.35, "PC": 0.20}


def fixture(K=3, seed=11):
    """A synthetic binning: positive U f, U x_hat_T, period unfolds and truths; species endpoints; lateral v_b."""
    rng = np.random.default_rng(seed)
    Uf = rng.uniform(1.0, 2.0, K)
    Ux_T = Uf * rng.uniform(0.8, 1.2, K)
    UTP = {P: rng.uniform(1.0, 2.0, K) for P in cs.PERIODS}
    UxP = {P: UTP[P] * rng.uniform(0.9, 1.1, K) for P in cs.PERIODS}
    lo = {s: rng.normal(0, 0.05, K) for s in cs.SPECIES}
    hi = {s: lo[s] + rng.normal(0, 0.1, K) for s in cs.SPECIES}
    delta = {b: rng.normal(0, 0.06, K) for b in BANDS}
    eps = {b: (None if i == len(BANDS) - 1 else (1 if i % 2 else -1)) for i, b in enumerate(BANDS)}
    gamma = cs.transfer(Ux_T, Uf)
    d = cs.species_halfspans(lo, hi)
    pt = cs.period_terms(UxP, UTP, E_SHARES)
    return {"K": K, "Uf": Uf, "Ux_T": Ux_T, "gamma": gamma, "d": d, "eps": eps, "delta": delta, "k": pt["k"],
            "g": pt["g"],
            "T": Ux_T * rng.uniform(0.95, 1.05, K), "base": rng.normal(0, 0.04, K)}


def weighted_cov(rows, w):
    rows, w = np.asarray(rows), np.asarray(w)
    mu = w @ rows
    c = rows - mu
    return (c * w[:, None]).T @ c


def enumerate_errors(fx, z_values, added=True):
    """Every combination of the base toy's discrete draws (two raw outcomes, the first lateral band's sign, z in
    z_values at equal weight) and the added draws (16 sign patterns, 3 periods at e_P), with its probability."""
    rows, w = [], []
    for raw_sign, s0, z in itertools.product((1, -1), (1, -1), z_values):
        X_raw = fx["T"] + raw_sign * fx["base"]
        lat = {b: (s0 if i == 0 else 1) for i, b in enumerate(BANDS)}
        p_base = 0.25 / len(z_values)
        combos = itertools.product(itertools.product((1, -1), repeat=4), cs.PERIODS) if added else [(None, None)]
        for t, P in combos:
            if added:
                shift = cs.added_shift({"t": list(t), "period": P}, fx["d"], fx["gamma"], fx["k"], fx["Ux_T"],
                                       fx["g"])
                p = p_base * E_SHARES[P] / 16
            else:
                shift, p = np.zeros(fx["K"]), p_base
            rows.append(one(fx, X_raw, lat, z, shift) - fx["T"])
            w.append(p)
    return np.array(rows), np.array(w)


def one(fx, X_raw, lat, z, shift):
    """surrogate_s for a single toy."""
    return cs.surrogate_s(np.asarray(X_raw, float)[None, :], {b: [lat[b]] for b in BANDS}, [z], fx["eps"],
                          fx["delta"], fx["Uf"], fx["Ux_T"], np.asarray(shift, float)[None, :])[0]


class Stream(unittest.TestCase):
    def test_the_stream_constant_is_its_definition(self):
        self.assertEqual(cs.STREAM_TAG, "COVTOY-ALLBLOCK-20261209")
        self.assertEqual(cs.stream_constant(),
                         int(hashlib.sha256(b"COVTOY-ALLBLOCK-20261209").hexdigest()[:16], 16))

    def test_a_draw_is_a_pure_function_of_truth_and_seed(self):
        a, b = cs.added_draw(0, 12345, E_SHARES), cs.added_draw(0, 12345, E_SHARES)
        self.assertEqual(a, b)
        self.assertNotEqual([cs.added_draw(0, s, E_SHARES) for s in range(40)],
                            [cs.added_draw(1, s, E_SHARES) for s in range(40)])
        self.assertTrue(set(a["t"]) <= {1, -1} and len(a["t"]) == 4 and a["period"] in cs.PERIODS)

    def test_the_draws_follow_their_laws(self):
        n = 20000
        draws = [cs.added_draw(1, s, E_SHARES) for s in range(n)]
        for i in range(4):
            frac = sum(d["t"][i] == 1 for d in draws) / n
            self.assertLess(abs(frac - 0.5), 5 * math.sqrt(0.25 / n))
        for P, e in E_SHARES.items():
            frac = sum(d["period"] == P for d in draws) / n
            self.assertLess(abs(frac - e), 5 * math.sqrt(e * (1 - e) / n))

    def test_the_period_uses_the_normalized_shares(self):
        e = {"PA": 0.5 + 5e-13, "PB": 0.3, "PC": 0.2}
        n = cs._shares(e)
        u = (n["PA"] + e["PA"]) / 2
        self.assertTrue(n["PA"] < u < e["PA"], "the fixture must separate the raw and normalized boundaries")
        self.assertEqual(cs.period_of(u, e), "PB")
        self.assertEqual(cs.period_of(0.0, e), "PA")
        self.assertEqual(cs.period_of(np.nextafter(1.0, 0.0), e), "PC")

    def test_u_above_the_last_cumulative_share_is_pc(self):
        e = {"PA": 0.341, "PB": 0.553, "PC": 0.106}      # normalized cumulative sum ends at 1 - 2^-53
        n = cs._shares(e)
        last = np.cumsum([n[P] for P in cs.PERIODS])[-1]
        u = np.nextafter(1.0, 0.0)
        self.assertTrue(last <= u < 1.0, "the fixture must leave u at or above the last cumulative share")
        self.assertEqual(cs.period_of(u, e), "PC")

    def test_the_first_child_and_its_order(self):
        child = np.random.SeedSequence(entropy=[cs.stream_constant(), 1, 777]).spawn(1)[0]
        u = np.random.default_rng(child).random(5)
        d = cs.added_draw(1, 777, E_SHARES)
        self.assertEqual(d["t"], [1 if x < 0.5 else -1 for x in u[:4]])
        cum = np.cumsum([E_SHARES[P] for P in cs.PERIODS])
        self.assertEqual(d["period"], cs.PERIODS[int(np.argmax(u[4] < cum))])


class Recipes(unittest.TestCase):
    def test_period_mean_is_zero_and_k_is_the_release_recipe(self):
        fx = fixture()
        resid = np.max(np.abs(sum(E_SHARES[P] * fx["g"][P] for P in cs.PERIODS)))
        self.assertLessEqual(resid, 1e-12)
        V2 = sum(e * e for e in E_SHARES.values())
        self.assertEqual(fx["k"], V2 / (1 - V2))

    def test_a_non_positive_period_truth_is_refused(self):
        UTP = {P: np.ones(2) for P in cs.PERIODS}
        UTP["PB"] = np.array([1.0, 0.0])
        with self.assertRaisesRegex(cs.Refusal, "U T_PB"):
            cs.period_terms({P: np.ones(2) for P in cs.PERIODS}, UTP, E_SHARES)

    def test_a_non_positive_mean_ratio_is_refused(self):
        UxP = {P: np.array([1.0, -1.0]) for P in cs.PERIODS}
        with self.assertRaisesRegex(cs.Refusal, "m_bar"):
            cs.period_terms(UxP, {P: np.ones(2) for P in cs.PERIODS}, E_SHARES)

    def test_shares_off_by_more_than_1e_12_absolute_are_refused(self):
        for bad in ({"PA": 0.45, "PB": 0.35, "PC": 0.20 + 5e-10}, {"PA": 0.45, "PB": 0.35, "PC": 0.20 + 2e-12},
                    {"PA": 0.45, "PB": 0.55, "PC": 0.0}, {"PA": 0.45, "PB": 0.35}):
            with self.assertRaises(cs.Refusal):
                cs.period_terms({P: np.ones(2) for P in cs.PERIODS}, {P: np.ones(2) for P in cs.PERIODS}, bad)

    def test_one_normalized_probability_vector_everywhere(self):
        e = {"PA": 0.45, "PB": 0.35, "PC": 0.20 + 8e-13}
        n = cs._shares(e)
        self.assertLessEqual(abs(sum(n.values()) - 1.0), 2e-16)
        fx = fixture()
        laws = cs.added_laws(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], e)
        np.testing.assert_array_equal(laws[-1].probs, [n[P] for P in cs.PERIODS])
        S = cs.added_cov(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], e)
        S_n = cs.added_cov(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], n)
        np.testing.assert_array_equal(S, S_n)

    def test_the_transfer_needs_positive_finite_inputs(self):
        for Ux_T, Uf in (([1.0, 0.0], [1.0, 1.0]), ([1.0, 1.0], [1.0, -2.0]), ([1.0, np.nan], [1.0, 1.0]),
                         ([1.0, 1.0], [np.inf, 1.0])):
            with self.assertRaises(cs.Refusal):
                cs.transfer(np.array(Ux_T), np.array(Uf))

    def test_species_half_span(self):
        lo = {s: np.array([1.0, 2.0]) for s in cs.SPECIES}
        hi = {s: np.array([3.0, 2.5]) for s in cs.SPECIES}
        for s, d in cs.species_halfspans(lo, hi).items():
            np.testing.assert_array_equal(d, [1.0, 0.25])


class BaseCheck(unittest.TestCase):
    def setUp(self):
        self.fx = fx = fixture(K=5)
        rng = np.random.default_rng(3)
        self.X_raw = fx["T"] + rng.normal(0, 0.05, (4, 5))
        self.s = {b: rng.choice([-1, 1], 4) for b in BANDS}
        self.z = rng.normal(size=4)

    def test_with_no_added_shift_the_surrogate_is_v2_f2ds_bitwise(self):
        fx = self.fx
        X_raw, z = self.X_raw.copy(), self.z.copy()
        X_raw[0, 2], z[0] = 0.0, -100.0            # 1 + 0.014 z < 0: the base holds a -0.0 in bin 2 if no lateral moves it
        delta = {b: v.copy() for b, v in fx["delta"].items()}
        for v in delta.values():
            v[2] = 0.0
        got = cs.surrogate_s(X_raw, self.s, z, fx["eps"], delta, fx["Uf"], fx["Ux_T"], np.zeros((4, 5)))
        ref = vg.surrogate(X_raw, self.s, z, fx["eps"], delta, fx["Uf"], fx["Ux_T"], 0.014)
        self.assertTrue(np.signbit(ref[0, 2]) and ref[0, 2] == 0.0, "the fixture must hold a -0.0")
        self.assertEqual(got.tobytes(), ref.tobytes())

    def test_and_ll5ds_at_control_5c_tolerance(self):
        fx = self.fx
        got = cs.surrogate_s(self.X_raw, self.s, self.z, fx["eps"], fx["delta"], fx["Uf"], fx["Ux_T"],
                             np.zeros((4, 5)))
        draws = [{"lateral_s": {b: int(self.s[b][t]) for b in BANDS}, "normalization_z": float(self.z[t])}
                 for t in range(4)]
        deltas = {b: (0.0 * fx["delta"][b] if e is None else e * fx["delta"][b]) for b, e in fx["eps"].items()}
        ref = fs.surrogate(self.X_raw, draws, deltas, fx["Uf"], fx["Ux_T"])
        self.assertLessEqual(vg.surrogate_c16_check(got, ref), 1e-12)

    def test_a_non_finite_surrogate_value_is_refused(self):
        fx = self.fx
        z = self.z.copy()
        z[1] = np.nan
        with self.assertRaisesRegex(cs.Refusal, "not finite"):
            cs.surrogate_s(self.X_raw, self.s, z, fx["eps"], fx["delta"], fx["Uf"], fx["Ux_T"], np.ones((4, 5)))

    def test_a_non_finite_or_misshapen_shift_is_refused(self):
        fx = self.fx
        for bad in (np.zeros((4, 4)), np.full((4, 5), np.nan)):
            with self.assertRaises(cs.Refusal):
                cs.surrogate_s(self.X_raw, self.s, self.z, fx["eps"], fx["delta"], fx["Uf"], fx["Ux_T"], bad)

    def test_the_transfer_is_checked_on_the_surrogates_inputs(self):
        fx = self.fx
        Uf = fx["Uf"].copy()
        Uf[2] = 0.0
        with self.assertRaises(cs.Refusal):
            cs.surrogate_s(self.X_raw, self.s, self.z, fx["eps"], fx["delta"], Uf, fx["Ux_T"], np.zeros((4, 5)))


class Scoring(unittest.TestCase):
    def test_errors_are_estimate_minus_truth(self):
        np.testing.assert_array_equal(cs.toy_errors([[2.0, 3.0]], [[1.5, 1.0]]), [[0.5, 2.0]])

    def test_the_scoring_boundary_refuses(self):
        for X, T in (([[np.nan, 1.0]], [[1.0, 1.0]]), ([[1.0, 1.0]], [[1.0, 0.0]]), ([[1.0, 1.0]], [[1.0, -2.0]]),
                     ([[1.0, 1.0]], [[np.inf, 1.0]]), ([[1.0, 1.0]], [[1.0, 1.0, 1.0]])):
            with self.assertRaises(cs.Refusal):
                cs.toy_errors(X, T)


class CovarianceB1B3(unittest.TestCase):
    """The construction's error covariance, exhaustively enumerated, exceeds the base's by exactly S (to 1e-10 of
    max|S|). The fixture's normalization draws are z = +-50, so that a shift scaled by (1 + 0.014 z) would carry
    E[(1 + 0.014 z)^2] = 1.49 times S, a miss of 0.49 max|S|. At z = +-1 the same miss is 1.96e-4 max|S|: still
    resolved by exact enumeration, but a sampled check would need the covariance's relative error well below 1e-4,
    of order 1e9 draws per element (the relative SE of a variance is about sqrt(2/n)). The large z keeps the
    margin wide; it is a fixture value, not the toys' law."""
    TOL = 1e-10
    Z = (-50.0, 50.0)

    def test_the_construction_covariance_is_base_plus_S(self):
        fx = fixture()
        S = cs.added_cov(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], E_SHARES)
        C0 = weighted_cov(*enumerate_errors(fx, self.Z, added=False))
        C = weighted_cov(*enumerate_errors(fx, self.Z, added=True))
        rel = np.max(np.abs(C - C0 - S)) / np.max(np.abs(S))
        self.assertLessEqual(rel, self.TOL, f"Cov(E) - Cov(E_0) misses S by {rel:.3e} of max|S|")

    def test_the_added_shift_does_not_move_with_z(self):
        fx = fixture()
        A = cs.added_shift({"t": [1, -1, 1, 1], "period": "PC"}, fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"])
        lat = {b: 1 for b in BANDS}
        for z in (-50.0, 0.0, 3.0, 50.0):
            diff = one(fx, fx["T"], lat, z, A) - one(fx, fx["T"], lat, z, np.zeros(3))
            np.testing.assert_allclose(diff, A, rtol=1e-12, atol=1e-15)

    def test_check_matched_passes_on_the_construction(self):
        fx = fixture()
        laws = cs.added_laws(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], E_SHARES)
        S = cs.added_cov(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], E_SHARES)
        self.assertLessEqual(fn.check_matched(laws, np.zeros((3, 3)), S), fn.MATCH_TOL)
        C0 = weighted_cov(*enumerate_errors(fx, self.Z, added=False))
        self.assertLessEqual(fn.check_matched(laws, C0, C0 + S), fn.MATCH_TOL)
        C = weighted_cov(*enumerate_errors(fx, self.Z, added=True))
        self.assertLessEqual(fn.check_matched(laws, C0, C), 1e-10)

    def test_a_law_set_that_misses_S_is_refused(self):
        fx = fixture()
        laws = cs.added_laws(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], E_SHARES)[:-1]
        S = cs.added_cov(fx["d"], fx["gamma"], fx["k"], fx["Ux_T"], fx["g"], E_SHARES)
        with self.assertRaises(fn.Refusal):
            fn.check_matched(laws, np.zeros((3, 3)), S)


class OneCellB2(unittest.TestCase):
    """The reader's example: sign amplitudes 1, 0.01, 0.01, 0; no period shift; U x_hat_T = U f = 1e-4 (gamma = 1).
    The additive model covers 0.7500; the product model would cover 0.5040."""
    AMP = {"proton": 1.0, "meson": 0.01, "em": 0.01, "other": 0.0}
    X = 1e-4

    def setup(self):
        d = {s: np.array([a]) for s, a in self.AMP.items()}
        x = np.array([self.X])
        gamma = cs.transfer(x, x)
        pt = cs.period_terms({P: np.ones(1) for P in cs.PERIODS}, {P: np.ones(1) for P in cs.PERIODS}, E_SHARES)
        S = cs.added_cov(d, gamma, pt["k"], x, pt["g"], E_SHARES)
        gauss = np.array([[(cs.NORM * self.X) ** 2]])
        return d, x, gamma, pt, S, gauss

    def test_the_product_models_value_is_the_readers(self):
        """e = (X + A)(1 + 0.014 z) - X = A + 0.014 z (X + A): conditional sd 0.014 |X + A| (read 2's correction)."""
        sig = math.sqrt((cs.NORM * self.X) ** 2 + 1 + 2e-4)
        Phi = lambda u: 0.5 * (1 + math.erf(u / math.sqrt(2)))  # noqa: E731
        cov = 0.0
        for t in itertools.product((1, -1), repeat=3):
            A = t[0] + 0.01 * t[1] + 0.01 * t[2]
            c = cs.NORM * (self.X + A)
            lo, hi = sorted(((-sig - A) / c, (sig - A) / c))
            cov += (Phi(hi) - Phi(lo)) / 8
        self.assertAlmostEqual(cov, 0.5040, delta=5e-4)

    def test_the_reference_simulator_gives_0_75(self):
        d, x, gamma, pt, S, gauss = self.setup()
        laws = cs.added_laws(d, gamma, pt["k"], x, pt["g"], E_SHARES)
        n = 400_000
        ref = vg.fixed_reference(laws, gauss, gauss + S, seed=20261209, joint=False, n_mc=n)
        self.assertLess(abs(ref["p_cell"][0] - 0.75), 5 * math.sqrt(0.75 * 0.25 / n))

    def test_the_construction_gives_0_75(self):
        d, x, gamma, pt, S, gauss = self.setup()
        sig = math.sqrt(float(gauss[0, 0] + S[0, 0]))
        M = 20001
        zq = np.array([math.sqrt(2) * _erfinv(2 * (j + 0.5) / M - 1) for j in range(M)])
        s = {b: np.ones(M) for b in BANDS}
        eps = {b: 1 for b in BANDS}
        delta = {b: np.zeros(1) for b in BANDS}
        inside = 0
        for t in itertools.product((1, -1), repeat=4):
            A = cs.added_shift({"t": list(t), "period": "PA"}, d, gamma, pt["k"], x, pt["g"])
            X_raw = np.full((M, 1), self.X)
            e = cs.surrogate_s(X_raw, s, zq, eps, delta, x, x, np.tile(A, (M, 1)))[:, 0] - self.X
            inside += int(np.sum(np.abs(e) <= sig))
        self.assertAlmostEqual(inside / (16 * M), 0.75, delta=1e-3)


def _erfinv(y: float) -> float:
    """Inverse error function by Newton's method on math.erf (to ~1e-15)."""
    x = 0.0 if y == 0 else math.copysign(math.sqrt(-math.log((1 - abs(y)) / 2)), y)
    for _ in range(60):
        step = (math.erf(x) - y) / (2 / math.sqrt(math.pi) * math.exp(-x * x))
        x -= step
        if abs(step) < 1e-16:
            break
    return x


if __name__ == "__main__":
    unittest.main()
