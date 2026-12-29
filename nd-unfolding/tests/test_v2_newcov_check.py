#!/usr/bin/env python3
"""Tests of v2_newcov_check.py on made-up members. No version-2 file is opened."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v2_newcov_check as N  # noqa: E402
V, R = N.V, N.R
FIRST = np.array([0] * 9 + [1, 2, 3, 5, 8])
PUB = np.searchsorted(V.PUB_PT, V.UNION[0][:-1], side="right") - 1      # each union pT bin's published bin
Z = NEW = None


def made_up():
    g = np.random.default_rng(7)
    base = g.uniform(0.5, 1.5, V.SHAPE) * 1e-39
    wave = [np.sin((k + 1) * np.arange(V.N_UNION) / 9001.0).reshape(V.SHAPE) for k in range(6)]

    def member(size):
        return base * (1 + size * sum(g.normal() * w for w in wave) + size * g.normal(0, 0.3, V.SHAPE))
    z = {f"union_edges_{i}": e for i, e in enumerate(V.UNION)}
    z |= {"published_pt": V.PUB_PT, "first_reported_pz": FIRST, "central": base, "normalization": 0.014}
    pt, pz = np.indices(V.SHAPE)[:2]
    ea, q3, w = np.indices(V.SHAPE)[2:]
    z["cell16_of_union"] = (8 * (pt >= 9) + 4 * (pz >= 6) + 2 * (ea >= 3) + (q3 + w >= 6)).ravel()
    z["stat"] = np.array([member(0.02) for _ in range(40)])
    z["seed"] = np.array([[member(0.004) for _ in range(3)] for _ in range(5)])
    z["flux_weights"] = g.uniform(0.2, 2, 100)
    for b, n in {**N.AGAIN, **dict.fromkeys(R.DETECTOR, 2)}.items():
        z[f"universe/{b}"] = np.array([member(0.01) for _ in range(n)])
    z |= {f"lateral/{b}": np.array([member(0.01) for _ in range(2)]) for b in R.LATERAL}
    z["minos_scale"] = g.uniform(0.98, 1.02, (2, 14))
    z |= {f"model/{k}": member(0.03) for k in ("tune_v1", *V.VERTICES)}
    z |= {f"cresp/{s}_{e}": member(0.01) for s in V.SPECIES for e in ("m1", "p1")}
    z |= {f"{a}/{p}": member(0.02) for a in ("period", "period_truth") for p in V.PERIODS}
    z |= {f"exposure_share/{p}": s for p, s in zip(V.PERIODS, (0.2, 0.3, 0.5))}
    # events: one per union cell at its middle, plus some without q3 and W, weights so that g_B comes back
    mid = [(e[:-1] + e[1:]) / 2 for e in V.UNION]
    xyz = np.stack(np.meshgrid(*mid, indexing="ij"), -1).reshape(-1, 5)
    z |= {"flux": g.uniform(1, 2, 14) * 1e-8, "n_nucleons": 3e30, "data_pot": 1e21}
    lost = np.array([[a, b, 0.1, 1e9, 1e9] for a in (V.PUB_PT[:-1] + V.PUB_PT[1:]) / 2 for b in (V.PUB_PZ[:-1] + V.PUB_PZ[1:]) / 2])
    both = np.vstack([xyz, lost])
    fac = V.event_factor(both[:, 0], z["flux"], z["n_nucleons"], z["data_pot"])
    c = np.concatenate([base.ravel() * V.VOLUME, np.zeros(len(lost))])
    area = np.outer(np.diff(V.PUB_PT), np.diff(V.PUB_PZ)).ravel()
    c[len(xyz):] = 1e-3 * base.mean() * V.VOLUME.sum() * area / area.sum() * g.uniform(0.5, 1.5, len(lost))
    z |= {"event_xyz": both, "event_w": c / fac, "event_prior": c / fac}
    z["event_fine_index"] = np.where(V.has_hadronic(both), 0, -1)
    return z


def as_assumed(z):
    """New members = the old ones, and added sums that make the present assumption true in every single reported muon bin."""
    rep = np.arange(V.MUON[1])[None, :] >= FIRST[:, None]
    m = V.union_map("M205", rep)
    fac = V.event_factor(z["event_xyz"][:, 0], z["flux"], z["n_nucleons"], z["data_pot"])
    f = V.f_events("M205", rep, z["event_xyz"][:, 0], z["event_xyz"][:, 1], z["event_w"], fac)
    r = f / V.project(m, z["central"])
    new = {}
    for b in N.AGAIN:
        new[f"universe/{b}"] = z[f"universe/{b}"].copy()
        a = np.zeros((N.AGAIN[b], *V.MUON))
        for i, u in enumerate(z[f"universe/{b}"]):
            a[i][rep] = (r - 1) * V.project(m, u)
        up = np.where(rep, a, 7e-30)[:, PUB]                           # unreported bins: a value that must never be used
        new[f"added/{b}"] = np.where(rep[PUB], up / np.bincount(PUB)[PUB][:, None], up)      # split over the finer pT bins
    return new


def setUpModule():
    global Z, NEW
    Z = made_up()
    NEW = as_assumed(Z)


class Sixteen(unittest.TestCase):
    def test_same_members_same_total(self):
        a = N.sixteen(Z, NEW)
        z = {**Z, "C_e": a["C_e"], "C_e_infl": a["C_e_infl"]}
        want = sum(R.blocks_at(z, Z["cell16_of_union"], np.arange(16), Z["cell16_of_union"]).values())
        self.assertLess(np.max(np.abs(want / a["C_rep"] - 1)), 1e-10)

    def test_a_new_band_changes_its_block_only(self):
        new = {**NEW, "universe/MaRES": NEW["universe/MaRES"] * np.array([1.1, 0.9]).reshape(2, 1, 1, 1, 1, 1)}
        a, b = N.sixteen(Z, NEW), N.sixteen(Z, new)
        moved = {k for k in a if not np.array_equal(a[k], b[k])}
        self.assertEqual(moved, {"C_band_MaRES", "C_e", "C_e_infl", "C_total", "C_rep", "eigenvalues"})

    def test_two_universes_give_a_quarter_of_the_squared_difference(self):
        a = N.sixteen(Z, NEW)
        x = [V.project(Z["cell16_of_union"], u) for u in NEW["universe/2p2h"][:2]]
        d = x[1] - x[0]
        got = R.band(x)
        self.assertTrue(np.allclose(got, np.outer(d, d) / 4, rtol=1e-9))
        self.assertEqual(len([k for k in a if k.startswith("C_band_")]), 38)

    def test_flux_uses_its_weights(self):
        x = np.array([V.project(Z["cell16_of_union"], u) for u in NEW["universe/Flux"]])
        want = np.cov(x, rowvar=False, aweights=Z["flux_weights"], ddof=0)
        self.assertTrue(np.allclose(N.sixteen(Z, NEW)["C_band_Flux"], want, rtol=1e-9))

    def test_taken_over_bits(self):
        a = N.sixteen(Z, NEW)
        v2 = {k: v * (1 + 1e-15) if k in ("f", "C_stat") else v for k, v in a.items()}
        got = N.taken_over(a, v2)
        self.assertTrue(np.array_equal(got["f"], v2["f"]) and np.array_equal(got["C_stat"], v2["C_stat"]))
        with self.assertRaisesRegex(N.V.Stop, "C_resp"):
            N.taken_over(a, {**v2, "C_resp": a["C_resp"] * 1.001})


class Inflation(unittest.TestCase):
    def test_a_known_matrix(self):
        q = np.linalg.qr(np.random.default_rng(3).normal(size=(16, 16)))[0]
        lam = 2.0 ** -np.arange(16) * 1e-78
        C = N.mirror((q * lam) @ q.T)
        got, seen = N.inflate(C)
        phi = np.repeat([1.0912132646494956, 1.29239214321498, 2.977418559678081], [4, 4, 8])
        s = np.sqrt(np.diag(got))
        self.assertLess(np.max(np.abs(got - (q * lam * phi) @ q.T) / np.outer(s, s)), 1e-12)
        self.assertTrue(np.allclose(seen, lam, rtol=1e-9))

    def test_refusals(self):
        with self.assertRaises(N.V.Stop):
            N.inflate(np.diag([1.0] * 15 + [-1e-3]))
        with self.assertRaises(N.V.Stop):
            N.inflate(np.eye(16) + np.triu(np.full((16, 16), 1e-9), 1))


class OtherBins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        a = N.sixteen(Z, NEW)
        cls.a, cls.z = a, {**Z, "C_e": a["C_e"], "C_e_infl": a["C_e_infl"]}
        cls.old, cls.now = R.views(cls.z)[0], N.projections(Z, NEW, a["C_e"], a["C_e_infl"])

    def test_the_old_assumption_gives_the_old_matrix(self):
        """In M205 and the bins without a muon axis. The sums over muon bins differ on purpose: there the assumption is per summed bin."""
        for k in ("M205", "P-Eav", "P-q3", "P-W", "J-Eav-q3", "J-Eav-W", "LR"):
            self.assertLess(N.over_matrix(self.now[f"{k}/V"], self.old[f"{k}/V"], self.old[f"{k}/V"]), 1, k)
        for k in ("M205", "P-pT", "P-pz", "TOT"):
            self.assertEqual(N.over_value(self.now[f"{k}/f"], self.old[f"{k}/f"]), 0)

    def test_the_muon_binnings_are_sums_of_the_205(self):
        rep = np.arange(V.MUON[1])[None, :] >= FIRST[:, None]
        ip, iz = np.nonzero(rep)
        for k, row in (("P-pT", ip), ("P-pz", iz), ("TOT", 0 * ip)):
            A = np.equal.outer(np.arange(row.max() + 1), row).astype(float)
            for b in ("Flux", "MaRES", "2p2h"):
                C = self.now[f"{k}/again/{b}"]
                self.assertLess(N.over_matrix(A @ self.now[f"M205/again/{b}"] @ A.T, C, C), 1, (k, b))

    def test_added_events_count_only_where_they_should(self):
        new = {**NEW, "added/MaRES": NEW["added/MaRES"].copy()}
        new["added/MaRES"][0, 3, 4] *= 2
        got = N.projections(Z, new, self.a["C_e"], self.a["C_e_infl"])
        moved = {k for k in got if not np.array_equal(got[k], self.now[k])}
        self.assertEqual(moved, {f"{n}/{x}" for n in ("M205", "P-pT", "P-pz", "TOT") for x in ("V", "sigma/interaction", "again/MaRES")})

    def test_the_new_fluctuation_term_is_used(self):
        got = N.projections(Z, NEW, self.a["C_e"], 2 * self.a["C_e_infl"] - self.a["C_e"])
        k = "P-Eav/sigma/inflation"
        self.assertTrue(np.allclose(got[k] ** 2, 2 * self.now[k] ** 2, rtol=1e-9))

    def test_refusals(self):
        short = dict(NEW)
        del short["added/2p2h"]
        for bad in (short, {**NEW, "added/Flux": NEW["added/Flux"][:, :14]}, {**NEW, "universe/2p2h": -NEW["universe/2p2h"]},
                    {**NEW, "universe/GEANT_Pion": Z["universe/GEANT_Pion"]}):
            with self.assertRaises(N.V.Stop):
                N.check_new(bad)


    def test_units_agree_with_the_per_event_factor(self):
        """One event of weight w per muon bin: the converted sum is the event route's f_B part."""
        g = np.random.default_rng(5)
        w, phi = g.uniform(1, 2, V.SHAPE[:2]), g.uniform(1, 2, 14) * 1e-8
        pt = (V.UNION[0][:-1] + V.UNION[0][1:]) / 2
        want = w * V.event_factor(pt, phi, 3e30, 1e21)[:, None]
        self.assertTrue(np.allclose(N.added_integrals(w, phi, 3e30, 1e21), want, rtol=1e-14, atol=0))
        with self.assertRaises(N.V.Stop):
            N.added_integrals(w[:14], phi, 3e30, 1e21)


class Limits(unittest.TestCase):
    def test_just_inside_and_just_outside(self):
        f, C = np.array([1.0, 2.0]), np.array([[4.0, 1.0], [1.0, 9.0]])
        E = np.array([[0.0, 1.0], [1.0, 0.0]])
        for fn, size, args in ((N.over_block, 2e-13, (f,)), (N.over_matrix, 6e-10, (C,))):
            self.assertLess(fn(C + 0.9 * size * E, C, *args), 1)
            self.assertGreater(fn(C + 1.1 * size * E, C, *args), 1)
        self.assertLess(N.over_value(f, f * (1 + 9e-13)), 1)
        self.assertGreater(N.over_value(f, f * (1 + 2e-12)), 1)
        self.assertEqual(N.over_value(f, f * np.nan), float("inf"))


if __name__ == "__main__":
    unittest.main()
