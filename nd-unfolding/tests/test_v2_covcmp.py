"""Tests of V2-COVCMP's projection half on made-up numbers. No pseudo-experiment, truth or covariance file is opened."""
import hashlib
import io
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import fd_1b_mc as mc  # noqa: E402
import fd_1b_score as fs  # noqa: E402
import ll5d_b  # noqa: E402
import s1_assemble as s1  # noqa: E402
import v2_covcmp as v  # noqa: E402

BANDS = s1.LATERAL_BANDS


def mask205(seed=0):
    m = np.ones(224, bool)
    free = np.setdiff1d(np.arange(224), [r * 16 + c for r, c in v.NOT_JUDGED])
    changed = np.isin(free // 16, [0, 1, 3, 4, 5, 6])                     # rows with a different pT edge: 96 bins, all reported
    m[np.random.default_rng(seed).choice(free[~changed], 19, replace=False)] = False
    return m.reshape(14, 16)


def made_up(k, seed, n_stat=60, n_toys=300):
    r = np.random.default_rng(seed)
    x = 10 ** r.uniform(-41, -39, k)
    pull = lambda n, s: x * (1 + s * r.normal(size=(n, k)))  # noqa: E731
    w = r.uniform(0.2, 2, 100)
    a = {"X_T": x, "bands": {b: pull(n, 0.02) for b, n in s1.EXPECT.items()}, "w": w, "replicas": pull(n_stat, 0.02), "F": x * r.uniform(0.8, 1.2, k),
         "lateral": {b: 0.01 * x * r.normal(size=k) for b in BANDS}, "varied": {g: pull(1, 0.03)[0] for g in ("a", "b", "c")}, "toys": pull(n_toys, 0.05), "truths": pull(n_toys, 0.01),
         "draws": [{"lateral_s": {b: int(r.choice((-1, 1))) for b in BANDS}, "normalization_z": float(r.normal())} for _ in range(n_toys)]}
    a["fraction"] = v.model_fraction(x, a["varied"])
    return a


def rebuilt(a, **k):
    return v.rebuild(**{"X_T": a["X_T"], "seed45": a["X_T"], "bands": a["bands"], "w_flux": a["w"], "replicas": a["replicas"], "data_central": a["F"],
                        "lateral": a["lateral"], "fraction": a["fraction"], "n_stat": len(a["replicas"]), **k})


class Bins(unittest.TestCase):
    def setUp(self):
        self.cells = v.reported_cells(mask205())

    def test_the_declaration_and_the_shared_file(self):
        self.assertEqual(hashlib.sha256((v.REPO / v.DECLARATION).read_bytes()).hexdigest(), v.DECLARATION_SHA256)
        text = (v.REPO / v.DECLARATION).read_text()
        for (t, e), s in v.SEEDS.items():
            row = next(ln for ln in text.splitlines() if ln.startswith(f"| {t.upper()} |"))
            self.assertEqual(row.split("|")[2 if e == "own" else 3].strip(), f"{s:,}")
        self.assertIn("mean(X - T) / mean(T)", v.shared_stats().bias.__doc__)
        with mock.patch.object(v, "STATS_SHA256", "0" * 64), self.assertRaises(v.Stop):
            v.shared_stats()

    def test_the_declared_limits(self):
        """Section 4's own numbers: 174 or fewer, 188 or fewer, and the chances to flag."""
        k = max(c for c in range(301) if v.low_probability(c, math.erf(1 / math.sqrt(2))) < v.ALPHA_BINS)
        self.assertEqual((k, v.ALPHA_BINS), (174, 0.025 / 198))
        self.assertEqual(max(c for c in range(301) if v.low_probability(c, math.erf(1 / math.sqrt(2))) < v.ALPHA_JOINT), 188)
        self.assertAlmostEqual(v.low_probability(k, 0.60), 0.26, places=2)
        self.assertAlmostEqual(v.low_probability(k, 0.55), 0.86, places=2)

    def test_the_bins(self):
        self.assertEqual((self.cells.size, v.judged(self.cells).sum(), v.same_edges(self.cells).sum()), (205, 198, 109))
        # section 2's list, from its GeV ranges on the published edges
        want = {(lo, z) for lo, zs in ((0, (10, 15, 20, 40)), (0.075, (15, 20, 40))) for z in zs}
        self.assertEqual({(v.PUBLISHED_PT[c // 16], v.FINE[1][c % 16]) for c in self.cells[~v.judged(self.cells)]}, want)
        for bad in (np.ones((14, 16)), mask205().T):
            with self.assertRaises(v.Stop):
                v.reported_cells(bad)
        m = mask205()
        m[tuple(np.argwhere(~m)[0])], m[0, 12] = True, False
        with self.assertRaisesRegex(v.Stop, "section 2"):
            v.reported_cells(m)

    def test_minervas_own_reported_bins(self):
        """The published result's 205 bins hold section 2's seven bins, and 109 of them have the same edges on both sets."""
        import uproot
        raw = (v.REPO / "docs/orchestration/state/precharge-20261125/inputs/replay/release.root").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3")
        with uproot.open(io.BytesIO(raw)) as f:
            h = f["pt_pl_cross_section"]
            x, edges = h.values(), [h.axis(i).edges() for i in (0, 1)]
        x = x if x.shape == (14, 16) else x.T
        self.assertTrue(any(e.size == 15 and np.allclose(e, v.PUBLISHED_PT) for e in edges))
        cells = v.reported_cells(x != 0)
        self.assertEqual((v.judged(cells).sum(), v.same_edges(cells).sum()), (198, 109))

    def test_projection_against_loops(self):
        u = np.random.default_rng(1).uniform(size=v.SHAPE)
        vol = [np.diff(e) for e in v.UNION]
        for edges in v.EDGE_SETS:
            got = v.project(u.ravel(), edges, self.cells)
            for i in (0, 13, 77, 204):
                r, c = divmod(self.cells[i], 16)
                lo, hi = v.PT[edges][r], v.PT[edges][r + 1]
                want = sum(vol[0][p] * vol[1][c] * np.einsum("ijk,i,j,k", u[p, c], *vol[2:]) for p in range(17) if v.UNION[0][p] >= lo and v.UNION[0][p + 1] <= hi)
                self.assertAlmostEqual(got[i] / want, 1, places=12)
        with self.assertRaises(v.Stop):
            v.project(np.full(v.SHAPE, np.nan), "own", self.cells)

    def test_the_unreported_boxes_are_included(self):
        u = np.zeros(v.SHAPE)
        u[0, 5, 2, 6, 0] = 1                                                # pT < 0.7, q3 above 2, W below 1.8
        self.assertGreater(v.project(u, "own", np.arange(224)).sum(), 0)

    def test_control_3(self):
        u = np.random.default_rng(2).uniform(size=v.SHAPE)
        u[:, 3] = 0
        fine = np.zeros((14, *v.SHAPE[1:]))
        w = np.diff(v.UNION[0])
        for p in range(17):
            q = int(np.searchsorted(v.FINE[0], v.UNION[0][p], side="right")) - 1
            fine[q] += u[p] * w[p] / (v.FINE[0][q + 1] - v.FINE[0][q])
        self.assertLess(v.resum(u, fine.ravel()), 1e-14)
        for at, new in (((4, 4, 1, 1, 1), fine[4, 4, 1, 1, 1] * (1 + 1e-10)), ((4, 3, 1, 1, 1), 1e-9), ((0, 0, 0, 0, 0), np.nan)):
            bad = fine.copy()
            bad[at] = new
            with self.assertRaisesRegex(v.Stop, "control 3"):
                v.resum(u, bad)
        full = u.copy()
        full[4, 3] = 1e-9                                                   # content where the fine histogram is empty
        with self.assertRaisesRegex(v.Stop, "holds content"):
            v.resum(full, fine)


class Covariance(unittest.TestCase):
    def test_against_ll5ds_own_code(self):
        """Control 2's route: the sixteen cells through ll5d_b.remade, fd_1b_score.surrogate and fd_1b_mc's counts, beside these functions."""
        a = made_up(16, 5, n_stat=50)
        signs = dict(zip(BANDS, (1, -1, 1, -1, 1)))
        at = {("central", "T"): a["X_T"], ("seed", "T"): a["X_T"], **{("stat", str(i + 1)): x for i, x in enumerate(a["replicas"])},
              **{("block", f"{b}_{i}"): x for b, X in a["bands"].items() for i, x in enumerate(X)}}
        blocks16 = {b: np.outer(a["lateral"][b], a["lateral"][b]) for b in BANDS}
        with mock.patch.object(ll5d_b, "_cells", lambda unfolds, truth, role, items, U: np.array([at[role, i] for i in items])):
            rm = ll5d_b.remade(Path("."), "g18", {"f": a["F"], "blocks": {f"lat:{b}": B for b, B in blocks16.items()}}, None, a["w"], a["fraction"], "all")
        vec = v.s1_lateral_vectors(blocks16)
        eps = v.lateral_signs(vec, {b: 2 * signs[b] * vec[b] for b in BANDS})
        self.assertEqual(eps, signs)
        mine = rebuilt(a, lateral=vec)
        np.testing.assert_allclose(mine["C"], rm["C_T"], rtol=1e-11, atol=1e-13 * np.abs(rm["C_T"]).max())
        X = v.after_the_steps(a["toys"], a["draws"], mine["shifts"])
        np.testing.assert_allclose(X, fs.surrogate(a["toys"], a["draws"], rm["deltas"], a["F"], rm["X_T"]), rtol=1e-13)
        E = X - a["truths"]
        got, sigma = v.counts(E, mine["C"], True), np.sqrt(np.diag(rm["C_T"]))
        self.assertEqual(got["bins"].tolist(), (np.abs(E) <= sigma).sum(0).tolist())
        chi2, ndf = v.null.chi2_nonnull(E, rm["C_T"])
        self.assertEqual((got["joint"], ndf), (int((chi2 <= v.null.chi2_ppf(v.null.P0, 16)).sum()), 16))
        self.assertTrue(0 < got["joint"] < 300)
        # the targets are LL5D's null at the same seed, block by block and draw by draw
        n = v.null.null_contents(mine["laws"], mine["gauss"], mine["C"], n_mc=250_000, seed=9)
        t = v.targets(mine, 9, True, n_mc=250_000)
        np.testing.assert_array_equal(t["bins"], n["p_cell"])
        self.assertAlmostEqual(t["joint"], n["q_joint"], places=9)
        np.testing.assert_allclose(t["bins_used"], n["p_cell"] - 3 * n["se_cell"], rtol=1e-12)
        self.assertAlmostEqual(t["joint_used"], n["q_joint"] - 3 * n["se_joint"], places=9)

    def test_blocks_written_out(self):
        a = made_up(6, 6)
        got = rebuilt(a)
        X, w = a["bands"]["Flux"], a["w"] / a["w"].sum()
        mean = sum(p * x for p, x in zip(w, X))
        np.testing.assert_allclose(got["blocks"]["band:Flux"], sum(p * np.outer(x - mean, x - mean) for p, x in zip(w, X)), rtol=1e-10)
        A, B = a["bands"]["GEANT_Proton"]
        np.testing.assert_allclose(got["blocks"]["band:GEANT_Proton"], np.outer(A - B, A - B) / 4, rtol=1e-10)
        g = a["X_T"] / a["F"]
        np.testing.assert_allclose(got["blocks"]["lat:BeamAngleX"], np.outer(a["lateral"]["BeamAngleX"] * g, a["lateral"]["BeamAngleX"] * g), rtol=1e-12)
        d = [x / a["X_T"] - 1 for x in a["varied"].values()]
        np.testing.assert_allclose(got["blocks"]["model"], sum(np.outer(q, q) for q in d) * np.outer(a["X_T"], a["X_T"]), rtol=1e-12)
        np.testing.assert_allclose(got["C"], sum(got["blocks"].values()), rtol=0)
        self.assertEqual(len(got["blocks"]), len(s1.EXPECT) + 8)

    def test_what_it_refuses(self):
        a = made_up(6, 7)
        short = {**a["bands"], "2p2h": a["bands"]["2p2h"][:2]}
        for k, text in (({"seed45": a["X_T"] * (1 + 1e-15 * np.arange(6))}, "seeds 42 and 45"), ({"bands": short}, "2p2h"), ({"bands": {b: x for b, x in a["bands"].items() if b != "GEANT_Proton"}}, "declared"),
                        ({"n_stat": 61}, "61 finite"), ({"data_central": -a["F"]}, "positive"), ({"w_flux": a["w"][:-1]}, "Flux")):
            with self.assertRaisesRegex(v.Stop, text):
                rebuilt(a, **k)
        for bad in ({"lateral_s": {b: 1 for b in BANDS[:-1]}, "normalization_z": 0.0}, {"lateral_s": {b: 2 for b in BANDS}, "normalization_z": 0.0}, {"lateral_s": {b: 1 for b in BANDS}, "normalization_z": math.nan}):
            with self.assertRaises(v.Stop):
                v.after_the_steps(a["toys"][:1], [bad], {b: a["X_T"] for b in BANDS})

    def test_signs(self):
        r = np.random.default_rng(8)
        vec = {b: r.normal(size=16) for b in BANDS}
        delta = {b: 2 * x for b, x in vec.items()}
        z = np.zeros(16)
        self.assertIsNone(v.lateral_signs({**vec, BANDS[0]: z}, {**delta, BANDS[0]: z})[BANDS[0]])
        for d in ({**delta, BANDS[1]: delta[BANDS[1]] * (1 + 1e-6)}, {**delta, BANDS[1]: z}):
            with self.assertRaises(v.Stop):
                v.lateral_signs(vec, d)
        with self.assertRaisesRegex(v.Stop, "zero"):
            v.lateral_signs({**vec, BANDS[0]: z}, delta)

    def test_conditioning(self):
        self.assertTrue(v.conditioning(np.eye(205), 2000)["holds"])
        self.assertTrue(v.conditioning(np.eye(16), 48)["holds"])
        self.assertFalse(v.conditioning(np.eye(16), 47)["holds"])
        C = np.ones((3, 3)) + 1e-11 * np.eye(3)
        self.assertFalse(v.conditioning(C, 2000)["holds"])
        self.assertTrue(v.conditioning(C + 1e-8 * np.eye(3), 2000)["holds"])


class Rules(unittest.TestCase):
    def setUp(self):
        self.may = np.array([True] * 7 + [False])

    def a(self, b5, b2, se=0.001, sigma=0.04):
        same = lambda x: {t: np.broadcast_to(np.asarray(x, float), (8,)) for t in v.TUNES}  # noqa: E731
        return v.rule_a(b5 if isinstance(b5, dict) else same(b5), same(se), same(b2), same(se), same(sigma), self.may)

    def test_rule_a(self):
        # 0.25 sigma is 0.01; three combined errors are 0.0042
        self.assertEqual(self.a([0.0101, 0.0099, -0.0101, 0, 0, 0, 0, 0.5], 0).tolist(), [1, 0, 1, 0, 0, 0, 0, 0])
        self.assertEqual(self.a(0, [0.0101, 0.0099, -0.0101, 0, 0, 0, 0, 0.5]).tolist(), [-1, 0, -1, 0, 0, 0, 0, 0])
        self.assertEqual(self.a([0.03] * 8, [-0.025] * 8).tolist(), [0] * 8)              # sizes are compared, not signs
        self.assertEqual(self.a([0.0101] * 8, 0, se=0.0025).tolist(), [0] * 8)            # 3 x sqrt(2) x 0.0025 = 0.0106
        self.assertEqual(self.a([0.0101] * 8, 0, se=0.0023).tolist(), [1] * 7 + [0])
        one = {"g18": np.full(8, 0.02), "ar23": np.zeros(8)}
        self.assertEqual(self.a(one, 0).tolist(), [0] * 8)                                # both tunes are needed
        with self.assertRaises(v.Stop):
            self.a([np.nan] * 8, 0)

    def test_rules_b_and_c(self):
        p = {t: np.full(8, v.null.P0) for t in v.TUNES}
        ok = np.full(8, 205)
        low = ok.copy()
        low[[0, 7]] = 174
        low[1] = 175
        for at in v.TUNES:                                                                # either tune is enough
            self.assertEqual(np.flatnonzero(v.rule_b({**{t: ok for t in v.TUNES}, at: low}, p, self.may)).tolist(), [0])
            q = {t: v.null.P0 for t in v.TUNES}
            self.assertEqual(v.rule_c({**{t: 189 for t in v.TUNES}, at: 188}, q), "low")
            self.assertEqual(v.rule_c({**{t: 189 for t in v.TUNES}, at: None}, q), "not evaluated")
        self.assertEqual(v.rule_c({t: 189 for t in v.TUNES}, q), "not low")

    def test_control_5_and_that_it_can_fail(self):
        may = v.judged(v.reported_cells(mask205()))
        ten = v.control5(may)
        self.assertEqual((len(set(ten)), may[ten].all()), (10, True))
        for name, x in (("SIGMA_SHARE", 1.2), ("SIGMA_SHARE", 0.0), ("COMBINED_ERRORS", 20.0)):
            with mock.patch.object(v, name, x), mock.patch.object(v, "COMBINED_ERRORS", 0.0 if x == 0 else x if name == "COMBINED_ERRORS" else 3.0):
                with self.assertRaisesRegex(v.Stop, "control 5"):
                    v.control5(may)

    def test_control_4(self):
        cells = v.reported_cells(mask205())
        r = np.random.default_rng(4)
        a = {"X": r.uniform(1, 2, (300, 205)), "T": r.uniform(1, 2, (300, 205)), "sigma": r.uniform(1, 2, 205)}
        b = {k: x.copy() for k, x in a.items()}
        same = v.same_edges(cells)
        for x in b.values():
            x[..., ~same] *= 2                                                            # the other 96 bins may differ
        self.assertEqual(v.control4(a, b, cells), {"X": 0, "T": 0, "sigma": 0})
        i = np.flatnonzero(same)[3]
        for k, tol in (("X", 1e-12), ("T", 1e-12), ("sigma", 1e-9)):
            bad = {**b, k: b[k].copy()}
            bad[k][..., i] *= 1 + 3 * tol
            with self.assertRaisesRegex(v.Stop, f"control 4: {k}"):
                v.control4(a, bad, cells)

    def test_reading(self):
        a = np.array([1, 0, -1, 1, 0])
        d, f = {"g18": np.array([.1, .9, -.3, -.2, 0]), "ar23": np.array([.15, 0, .1, .1, 0])}, {t: np.array([.5, .7, .7, .4, .7]) for t in v.TUNES}
        got = v.reading(a, a == 1, "low", d, f)
        self.assertEqual(got, {"less_accurate": [0, 3], "largest_difference_less": 0.2, "more_accurate": [2], "largest_difference_more": 0.3, "more_than_one_fifth": False,
                               "low_coverage": [0, 3], "lowest_fraction": 0.4, "joint_coverage": "low"})
        none = v.reading(a * 0, a == 9, "not low", d, f)
        self.assertEqual((none["less_accurate"], none["largest_difference_less"], none["lowest_fraction"]), ([], None, None))
        for n, want in ((39, False), (40, True)):
            z = np.r_[np.ones(n), np.zeros(205 - n)]
            self.assertIs(v.reading(z, z == 9, "low", {t: z for t in v.TUNES}, {t: z for t in v.TUNES})["more_than_one_fifth"], want)


if __name__ == "__main__":
    unittest.main()
