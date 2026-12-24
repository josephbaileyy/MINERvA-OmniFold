#!/usr/bin/env python3
"""Tests of ens_ll5d_lat (the Δ_b^∪ builder and C-LAT) and of its hand-off to the grader's C-SURR.

The producer modules (fd_1b_score, s1_assemble, s5p_stage1_inspect) and tier3-design's grader v2_f2d_grade are taken
from ONE commit, GRADER_COMMIT, extracted with ``git archive`` into a temporary directory; the grader's blob is checked
against GRADER_BLOB before anything is imported. No producer file is copied into the drafts.
Run: python3 -B test_ens_ll5d_lat.py (LR_REPO: a checkout whose .git holds GRADER_COMMIT; default the shared one)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import tarfile
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np

_ENS = Path(__file__).resolve().parents[1] / "ensemble"
sys.path.insert(0, str(_ENS))
import ens_ll5d_lat as lat  # noqa: E402
import ensemble_common as ec  # noqa: E402

REPO = Path(os.environ.get("LR_REPO") or subprocess.run(
    ["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
    capture_output=True, text=True, check=True).stdout.strip())     # the checkout holding this test
GRADER_COMMIT = "40112a3e7"                                  # tier3-design, 2026-12-08: pin this, not 95361000
GRADER_BLOB = "2fa3c6376be84771bb386ac60751b3af5d3eaa52"     # git rev-parse 40112a3e7:nd-unfolding/v2_f2d_grade.py

_TMP = tempfile.TemporaryDirectory()


def _git(*args) -> bytes:
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {args[0]}: {r.stderr.decode()[:300]}")
    return r.stdout


def _blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def producer_snapshot() -> Path:
    root = Path(_TMP.name) / "producer"
    names = [n for n in _git("ls-tree", "--name-only", GRADER_COMMIT, "nd-unfolding/").decode().split("\n")
             if n.endswith(".py")]
    names += [n for n in _git("ls-tree", "-r", "--name-only", GRADER_COMMIT, "2d-unfolding/").decode().split("\n")
              if n.endswith(".py")]
    with tarfile.open(fileobj=io.BytesIO(_git("archive", GRADER_COMMIT, *names))) as t:
        t.extractall(root, filter="data")
    grader = (root / "nd-unfolding" / "v2_f2d_grade.py").read_bytes()
    if _blob_sha1(grader) != GRADER_BLOB:
        raise RuntimeError(f"v2_f2d_grade.py at {GRADER_COMMIT} is not blob {GRADER_BLOB}")
    return root


_ROOT = producer_snapshot()
sys.path.insert(0, str(_ROOT / "nd-unfolding"))
import fd_1b_score as fs  # noqa: E402
import s1_assemble as sa  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402
import v2_f2d_grade as g  # noqa: E402

FE = [np.asarray(s1.FINE[a], float) for a in s1.AXES]
UE = ec.union_edges(FE)
USHAPE = tuple(len(e) - 1 for e in UE)
BANDS = sa.LATERAL_BANDS


def c16_map() -> np.ndarray:
    """test_v2_f2d_grade.c16_stand_in @ 40112a3e7, verbatim: a 16-cell map with Omega's domain."""
    om = g.omega_mask(g.FINE)
    idx = g.axis_indices(g.FINE)
    return np.where(om, (idx[0] % 4) * 4 + (idx[1] % 4), -1)


FM = c16_map()
U16 = sa.functional_matrix(FM)                                 # s1_assemble's own rows: fine volume inside the cell


def reference_delta(band, x0u, x1u, scale):
    """fd_1b_score.lateral_deltas' Δ_b (fd_1b_score.py:169-176), on the fine operands that C-UNION (a) guarantees:
    U x(1) − U x(0), each MINOS endpoint rescaled by scale[i][pt_index()] first. (lateral_deltas itself needs the real
    files under their digests, so its three lines are mirrored, not called.)"""
    pti = sa.pt_index()
    X = []
    for i, xu in enumerate((x0u, x1u)):
        x = lat.union_to_fine(xu, UE, FE)
        x = x * scale[i][pti] if band == sa.MINOS else x
        X.append(U16 @ x)
    return X[1] - X[0]


def remade_deltas(blocks: dict) -> dict:
    """ll5d_b.py:445-449: k = argmax diag B, v = B[:, k] / sqrt(B_kk) (zero if B_kk = 0), deltas = 2 v."""
    out = {}
    for b, B in blocks.items():
        k = int(np.argmax(np.diag(B)))
        v = B[:, k] / math.sqrt(B[k, k]) if B[k, k] > 0 else np.zeros(B.shape[0])
        out[b] = 2 * v
    return out


class World:
    """Union-grid ingredients: two endpoints per lateral band, the central at T, the data central f, toys. ``flip``
    makes that band's 16-cell pivot negative; ``vanish`` makes that band's endpoints equal (Δ = 0)."""

    def __init__(self, seed=5, flip=None, vanish=None, n_toys=5):
        rng = np.random.default_rng(seed)
        om = g.omega_mask(g.UNION).reshape(USHAPE)
        dens = lambda lo, hi: np.where(om, rng.uniform(lo, hi, USHAPE), 0.0)  # noqa: E731
        self.scale = rng.uniform(0.9, 1.1, (2, len(FE[0]) - 1))
        self.ends = {}
        for b in BANDS:
            x0 = dens(1.0, 2.0)
            x1 = x0.copy() if b == vanish else x0 * np.where(om, rng.uniform(0.97, 1.03, USHAPE), 0.0)
            if b == sa.MINOS:                                         # the scaled endpoints differ by +0..6 %:
                par = ec.union_to_fine_pt(UE, FE)                     # otherwise the random X01 factors set the
                lift = (slice(None),) + (None,) * (len(USHAPE) - 1)   # pivot's sign, not the endpoints
                x1 = x0 * (self.scale[0] / self.scale[1])[par][lift] * rng.uniform(1.0, 1.06, USHAPE)
            if b == vanish and b == sa.MINOS:
                raise ValueError("a vanished MINOS band needs scale-compensated endpoints")
            for _ in range(4):                                       # set the pivot's sign: swap the endpoints
                d16 = reference_delta(b, x0, x1, self.scale)        # (MINOS: the scales make a swap not a pure
                k = int(np.argmax(np.abs(d16)))                       # negation, so check again after it)
                if not np.any(d16) or (b == flip) == (d16[k] < 0):
                    break
                x0, x1 = x1, x0
            else:
                raise ValueError(f"{b}: no endpoint order gives the wanted pivot sign")
            self.ends[b] = (x0, x1)
        self.xT, self.f = dens(1.0, 2.0), dens(0.8, 1.2)
        self.raw = np.stack([dens(1.0, 2.0) for _ in range(n_toys)])
        self.s = {b: rng.choice([-1.0, 1.0], n_toys) for b in BANDS}
        self.z = rng.normal(0.0, 1.0, n_toys)
        self.delta16 = {b: reference_delta(b, *self.ends[b], self.scale) for b in BANDS}
        self.blocks = {b: 0.25 * np.outer(d, d) for b, d in self.delta16.items()}
        self.rm_deltas = remade_deltas(self.blocks)

    def delta_u(self, b):
        return lat.lateral_delta_union(b, *self.ends[b], UE, FE, self.scale if b == sa.MINOS else None)

    def reference_surrogate(self):
        """fd_1b_score.surrogate called as ll5d_b.py:613 calls it, on the 16-cell operands."""
        P = lambda xu: U16 @ lat.union_to_fine(xu, UE, FE)  # noqa: E731
        draws = [{"lateral_s": {b: self.s[b][t] for b in BANDS}, "normalization_z": self.z[t]}
                 for t in range(self.z.size)]
        return fs.surrogate(np.stack([P(r) for r in self.raw]), draws, self.rm_deltas, P(self.f), P(self.xT))

    def ours(self, eps, delta_u=None):
        du = delta_u or {b: self.delta_u(b).ravel() for b in BANDS}
        flat = lambda a: np.asarray(a).reshape(a.shape[0], -1) if a.ndim > len(USHAPE) else a.ravel()  # noqa: E731
        return g.surrogate_union(g.c16_union(FM), flat(self.raw), self.s, self.z, eps, du, flat(self.xT),
                                 flat(self.f), sa.NORM_FRACTION)

    def eps(self):
        return g.lateral_signs({b: d / 2 for b, d in self.rm_deltas.items()}, self.delta16)


class Producer(unittest.TestCase):
    def test_constants_are_the_producers(self):
        self.assertEqual(lat.MINOS, sa.MINOS)
        self.assertEqual(lat.LAT_RTOL, 1e-12)
        self.assertEqual(lat.N_CELLS, 16)
        self.assertEqual(U16.shape[0], lat.N_CELLS)
        self.assertEqual(tuple(len(e) - 1 for e in UE), g.shape_of(g.UNION))
        for k, a in enumerate(s1.AXES):                      # the wrapper's union grid is the grader's, axis by axis
            self.assertTrue(np.array_equal(UE[k], np.asarray(g.UNION[a], float)), a)

    def test_union_to_fine_is_the_graders_parent_map(self):
        """union_to_fine (C-UNION (a)'s parent conservation) equals the grader's union_to_fine() aggregation."""
        rng = np.random.default_rng(1)
        xu = rng.uniform(0, 1, USHAPE)
        vu, vf = g.volume(g.UNION), g.volume(g.FINE)
        theirs = np.bincount(g.union_to_fine(), weights=xu.ravel() * vu, minlength=vf.size) / vf
        self.assertTrue(np.allclose(lat.union_to_fine(xu, UE, FE), theirs, rtol=1e-14, atol=0))


class Lat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()

    def test_c_lat_passes_every_band(self):
        for b in BANDS:
            rec = lat.check_lat(b, self.w.delta_u(b), UE, FE, U16, self.w.delta16[b])
            self.assertTrue(rec["pass"], rec)
            self.assertLessEqual(rec["max_rel"], 1e-12)

    def test_minos_each_endpoint_scaled_before_the_difference(self):
        """Read 5: equal endpoints, scales 1.1 and 0.9: a shift (0.2 x), not zero; scaling the difference is wrong."""
        x = self.w.ends["BeamAngleX"][0]
        scale = np.vstack([np.full(len(FE[0]) - 1, 1.1), np.full(len(FE[0]) - 1, 0.9)])
        d = lat.lateral_delta_union(sa.MINOS, x, x, UE, FE, scale)
        self.assertTrue(np.allclose(d, (0.9 - 1.1) * x, rtol=1e-14, atol=0))
        self.assertTrue(np.any(d))
        ref = reference_delta(sa.MINOS, x, x, scale)
        self.assertTrue(lat.check_lat(sa.MINOS, d, UE, FE, U16, ref)["pass"])
        wrong = (x - x) * 1.0                               # the difference, then scaled: zero
        self.assertFalse(lat.check_lat(sa.MINOS, wrong, UE, FE, U16, ref)["pass"])

    def test_minos_uses_the_parent_fine_pt_bin(self):
        """The scale varies by fine pT bin; the union slivers take their PARENT's factor. Indexing the scale by the
        union pT bin (a neighbour's factor for the bins after a sliver) fails C-LAT."""
        x0, x1 = self.w.ends[sa.MINOS]
        ref = self.w.delta16[sa.MINOS]
        u = len(UE[0]) - 1
        lift = (slice(None),) + (None,) * (len(USHAPE) - 1)
        par = ec.union_to_fine_pt(UE, FE)
        built = lat.lateral_delta_union(sa.MINOS, x0, x1, UE, FE, self.w.scale)       # the builder itself
        self.assertTrue(np.array_equal(built, x1 * self.w.scale[1][par][lift] - x0 * self.w.scale[0][par][lift]))
        self.assertTrue(lat.check_lat(sa.MINOS, built, UE, FE, U16, ref)["pass"])
        s_union = np.vstack([np.resize(self.w.scale[i], u) for i in (0, 1)])
        shifted = x1 * s_union[1][lift] - x0 * s_union[0][lift]
        self.assertFalse(lat.check_lat(sa.MINOS, shifted, UE, FE, U16, ref)["pass"])

    def test_scale_rules(self):
        x0, x1 = self.w.ends["BeamAngleY"]
        with self.assertRaises(ec.Refused):
            lat.lateral_delta_union(sa.MINOS, x0, x1, UE, FE, None)
        with self.assertRaises(ec.Refused):
            lat.lateral_delta_union("BeamAngleY", x0, x1, UE, FE, self.w.scale)
        with self.assertRaises(ec.Refused):                           # one factor too many: indexes without error
            lat.lateral_delta_union(sa.MINOS, x0, x1, UE, FE, np.hstack([self.w.scale, self.w.scale[:, :1]]))
        with self.assertRaises(ec.Refused):
            lat.lateral_delta_union(sa.MINOS, x0, x1, UE, FE, self.w.scale[:, :-1])

    def test_reversed_endpoints_fail_c_lat(self):
        b = "MuonResolution"
        rec = lat.check_lat(b, -self.w.delta_u(b), UE, FE, U16, self.w.delta16[b])
        self.assertFalse(rec["pass"])

    def test_miss_above_1e12_fails(self):
        b = "BeamAngleX"
        d = self.w.delta_u(b).copy()
        ref = self.w.delta16[b]
        k = int(np.argmax(np.abs(ref)))
        cell = np.flatnonzero(FM == k)[0]                   # a fine cell of the pivot's reporting cell
        idx = np.unravel_index(cell, tuple(len(e) - 1 for e in FE))
        pt_u = int(np.flatnonzero(ec.union_to_fine_pt(UE, FE) == idx[0])[0])
        uidx = (pt_u,) + idx[1:]
        vol_u, vol_f = ec.volume(UE)[uidx], ec.volume(FE)[idx]
        near, far = d.copy(), d.copy()
        near[uidx] += 1e-14 * abs(ref[k]) * vol_f / (vol_u * U16[k, cell])
        far[uidx] += 1e-10 * abs(ref[k]) * vol_f / (vol_u * U16[k, cell])
        self.assertTrue(lat.check_lat(b, near, UE, FE, U16, ref)["pass"])
        self.assertFalse(lat.check_lat(b, far, UE, FE, U16, ref)["pass"])

    def shifted(self, b, k, amount):
        """Δ_b^∪ with reporting cell k's 16-cell value moved by ``amount`` (one union cell of one of its fine cells)."""
        d = self.w.delta_u(b).copy()
        cell = np.flatnonzero(FM == k)[0]
        idx = np.unravel_index(cell, tuple(len(e) - 1 for e in FE))
        uidx = (int(np.flatnonzero(ec.union_to_fine_pt(UE, FE) == idx[0])[0]),) + idx[1:]
        d[uidx] += amount * ec.volume(FE)[idx] / (ec.volume(UE)[uidx] * U16[k, cell])
        return d

    def test_tolerance_is_1e12_at_the_edge(self):
        """Half the tolerance passes and twice it fails, and max_rel reports the miss: a 10x looser gate is caught."""
        b = "BeamAngleX"
        ref = self.w.delta16[b]
        k = int(np.argmax(np.abs(ref)))
        top = float(np.max(np.abs(ref)))
        self.assertTrue(lat.check_lat(b, self.shifted(b, k, 0.5e-12 * top), UE, FE, U16, ref)["pass"])
        rec = lat.check_lat(b, self.shifted(b, k, 2e-12 * top), UE, FE, U16, ref)
        self.assertFalse(rec["pass"])
        self.assertTrue(1.9e-12 < rec["max_rel"] < 2.1e-12, rec)

    def test_relative_is_max_miss_over_max_reference(self):
        """The grader's convention: max |ours - ref| / max |ref|. A miss of 0.8e-12 of the LARGEST cell, placed on the
        smallest nonzero cell, passes; a per-cell or mean-based denominator would fail it."""
        b = "BeamAngleX"
        ref = self.w.delta16[b]
        a = np.abs(ref)
        self.assertLess(a.mean(), 0.5 * a.max())                      # the premise that makes a mean denominator fail
        k = int(np.flatnonzero(a == a[a > 0].min())[0])
        rec = lat.check_lat(b, self.shifted(b, k, 0.8e-12 * a.max()), UE, FE, U16, ref)
        self.assertTrue(rec["pass"], rec)
        self.assertTrue(0.7e-12 < rec["max_rel"] < 0.9e-12, rec)

    def test_shapes_must_match(self):
        b = "BeamAngleX"
        with self.assertRaises(ec.Refused):                           # would broadcast against 16 cells
            lat.check_lat(b, self.w.delta_u(b), UE, FE, U16, self.w.delta16[b][:1])
        with self.assertRaises(ec.Refused):
            lat.check_lat(b, self.w.delta_u(b), UE, FE, U16, self.w.delta16[b][:-1])
        with self.assertRaises(ec.Refused):                           # empty: would pass vacuously
            lat.check_lat(b, self.w.delta_u(b), UE, FE, U16[:0], np.zeros(0))


class Surr(unittest.TestCase):
    """The hand-off: Δ_b^∪ from this module, into the grader's C-SURR (40112a3e7), against fd_1b_score.surrogate."""

    def test_c_surr_from_union_ingredients(self):
        w = World()
        eps = w.eps()
        self.assertEqual(set(eps.values()), {1})
        self.assertLessEqual(g.surrogate_c16_check(w.ours(eps), w.reference_surrogate()), 1e-12)

    def test_negative_pivot_c_lat_blind_c_surr_needs_the_sign(self):
        b0 = "BeamAngleY"
        w = World(seed=7, flip=b0)
        d16 = w.delta16[b0]
        self.assertLess(d16[int(np.argmax(np.abs(d16)))], 0)
        self.assertTrue(lat.check_lat(b0, w.delta_u(b0), UE, FE, U16, d16)["pass"])     # C-LAT: sign-blind
        eps = w.eps()
        self.assertEqual(eps[b0], -1)
        self.assertLessEqual(g.surrogate_c16_check(w.ours(eps), w.reference_surrogate()), 1e-12)
        with self.assertRaises(g.Refusal):
            g.surrogate_c16_check(w.ours({b: 1 for b in eps}), w.reference_surrogate())

    def test_vanished_band(self):
        b0 = "Muon_Energy_MINERvA"
        w = World(seed=9, vanish=b0)
        self.assertFalse(np.any(w.delta16[b0]))
        rec = lat.check_lat(b0, w.delta_u(b0), UE, FE, U16, w.delta16[b0])
        self.assertTrue(rec["pass"] and rec["vanished"])
        eps = w.eps()
        self.assertIsNone(eps[b0])
        self.assertLessEqual(g.surrogate_c16_check(w.ours(eps), w.reference_surrogate()), 1e-12)
        bad = w.delta_u(b0).copy()
        bad.flat[np.flatnonzero(g.omega_mask(g.UNION))[0]] = 1e-30           # not exactly zero
        self.assertFalse(lat.check_lat(b0, bad, UE, FE, U16, w.delta16[b0])["pass"])


class SideFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, x, ue=UE, fe=FE, **meta_over):
        meta = {"schema": "stand-in", "union_edges_sha256": ec.edges_sha256(ue), "fine_edges_sha256": ec.edges_sha256(fe),
                **meta_over}
        arr = {"union_xsec": x, "meta": np.array(json.dumps(meta, sort_keys=True))}
        arr.update({f"union_edges_{k}": np.asarray(e, float) for k, e in enumerate(ue)})
        p = self.dir / name
        np.savez(p, **arr)
        return p

    def test_reads_back_and_feeds_c_lat(self):
        w = World(seed=2)
        b = "BeamAngleX"
        p0, p1 = self.write("e0.npz", w.ends[b][0]), self.write("e1.npz", w.ends[b][1])
        (x0, ue), (x1, _) = lat.side_union(p0, FE), lat.side_union(p1, FE)
        d = lat.lateral_delta_union(b, x0, x1, ue, FE)
        self.assertTrue(lat.check_lat(b, d, ue, FE, U16, w.delta16[b])["pass"])

    def test_other_edges_refused(self):
        x = np.zeros(USHAPE)
        with self.assertRaises(ec.Refused):
            lat.side_union(self.write("a.npz", x, union_edges_sha256="0" * 64), FE)
        with self.assertRaises(ec.Refused):
            lat.side_union(self.write("b.npz", x, fine_edges_sha256="0" * 64), FE)
        moved = [e.copy() for e in UE]
        moved[1][3] += 0.01
        p = self.write("c.npz", x)
        _, side = ec.read_npz_hashed(p)
        arr = dict(side)
        arr["union_edges_1"] = moved[1]
        np.savez(p, **arr)
        with self.assertRaises(ec.Refused):
            lat.side_union(p, FE)
        with self.assertRaises(ec.Refused):
            lat.side_union(self.write("d.npz", np.zeros(USHAPE[:-1])), FE)

    def test_missing_members_refused(self):
        """A side file without union_xsec or one union_edges_k is a controlled refusal, not a KeyError."""
        for drop in ("union_xsec", f"union_edges_{len(UE) - 1}", "meta"):
            p = self.write(f"m-{drop}.npz", np.zeros(USHAPE))
            _, side = ec.read_npz_hashed(p)
            arr = {k: v for k, v in side.items() if k != drop}
            np.savez(p, **arr)
            with self.assertRaises(ec.Refused, msg=drop):
                lat.side_union(p, FE)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=1)
    finally:
        _TMP.cleanup()
