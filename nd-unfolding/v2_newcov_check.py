#!/usr/bin/env python3
"""Version 2's new covariance (missed events with their own weights): the second calculation, arithmetic only.

Written by limitation-resolver from hub/new-covariance-rules-20261227/RULES.md (RULES_SHA256 below) and the texts it names:
FORMAT.md (sixteen cells), DECLARATION V2-PROJ rev 2 (the other bins), vf-carry-20261222/README.md (the fluctuation term).
Not from ens-build's assembler or projection. It builds on this lane's own v2_projection_check.py and v2_projection_check_run.py.
It opens no file and has no command line.

``z`` holds the arrays by the names of v2_projection_check_run.views. ``new`` holds, for each of the 34 bands made again,
    universe/<band>  (n, 17, 16, 7, 7, 6)  the union histograms of the new members
    added/<band>     (n, 17, 16)           per muon bin of the union grid, the events without a true q3 or W, cm^2/nucleon

MEASURES: arithmetic. CANNOT AUTHORIZE: a covariance, a release, a claim or note text.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_projection_check as V  # noqa: E402
import v2_projection_check_run as R  # noqa: E402

need = V.need
RULES_SHA256 = "1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204"
PHI = ((4, 1.0912132646494956), (4, 1.29239214321498), (8, 2.977418559678081))      # eigenmodes 1-4, 5-8, 9-16
MODEL_BANDS = tuple(
    "AGKYxF1pi AhtBY BhtBY CCQEPauliSupViaKF CV1uBY CV2uBY EtaNCEL FrAbs_N FrAbs_pi FrCEx_N FrCEx_pi FrElas_N FrElas_pi FrInel_N FrPiProd_N "
    "FrPiProd_pi HighQ2 LowQ2 MaCCQE MaNCEL MaRES MFP_N MFP_pi MvRES NormDISCC NormNCRES RDecBR1gamma Rvn1pi Rvn2pi Rvp2pi "
    "Theta_Delta2Npi VecFFCCQEshape".split())
AGAIN = {"Flux": 100, "2p2h": 3, **dict.fromkeys(MODEL_BANDS, 2)}                    # 167 members in 34 bands
LIMIT_BLOCK, LIMIT_MATRIX, LIMIT_VALUE = 1e-13, 1e-10, 1e-12


def mirror(C) -> np.ndarray:
    """The lower triangle over the upper one (FORMAT.md section 4)."""
    L = np.tril(np.atleast_2d(np.asarray(C, float)))
    return L + np.tril(L, -1).T


def check_new(new: dict) -> None:
    want = {f"{a}/{b}" for a in ("universe", "added") for b in AGAIN}
    need(set(new) == want, f"the new members are not the 34 bands: {sorted(set(new) ^ want)[:4]}")
    for b, n in AGAIN.items():
        for a, shape in (("universe", V.SHAPE), ("added", V.SHAPE[:2])):
            x = np.asarray(new[f"{a}/{b}"])
            need(x.dtype == np.float64 and x.shape == (n, *shape) and np.isfinite(x).all() and (x >= 0).all(),
                 f"{a}/{b}: not {n} finite, non-negative float64 arrays of {shape}")


def added_integrals(total, flux, n_nucleons, data_pot) -> np.ndarray:
    """A run's plain sums of unfolding weight x own truth weight -> bin integrals: sum x 1e4 / (flux of the pT bin x nucleons x
    POT). ``flux`` is the run's own, m^-2 per POT, on the 14 fine pT bins."""
    s, phi = np.asarray(total), np.asarray(flux, float)
    need(s.dtype == np.float64 and s.shape == V.SHAPE[:2] and np.isfinite(s).all() and (s >= 0).all(), "not 17 x 16 sums")
    need(phi.shape == (14,) and np.isfinite(phi).all() and (phi > 0).all() and n_nucleons > 0 and data_pot > 0, "not one positive flux per pT bin")
    return s * 1e4 / (phi[V.PARENT_PT][:, None] * float(n_nucleons) * float(data_pot))


def inflate(C_e) -> tuple[np.ndarray, np.ndarray]:
    """(L C_e L^T, the falling eigenvalues). L = 1 + sum over the bands of (sqrt(phi) - 1) x the projector on its eigenvectors."""
    C = np.asarray(C_e, float)
    need(C.shape == (16, 16) and np.isfinite(C).all() and np.array_equal(C, C.T), "C_e is not a symmetric 16 x 16 matrix")
    unit = 2.0 ** np.floor(np.log2(np.abs(C).max()))                 # a power of two, so exact
    lam, U = np.linalg.eigh(C / unit)
    lam, U = lam[::-1], U[:, ::-1]
    need(lam[-1] > 0, "C_e has an eigenvalue that is not positive")
    factor = np.concatenate([np.full(n, np.sqrt(phi)) for n, phi in PHI])
    L = np.eye(16) + (U * (factor - 1)) @ U.T
    return mirror(L @ (C / unit) @ L.T * unit), lam * unit


def sixteen(z, new: dict) -> dict[str, np.ndarray]:
    """Every block in the sixteen cells under FORMAT.md's names, made from the members, and C_e, C_e_infl, C_rep."""
    check_new(new)
    m = np.asarray(z["cell16_of_union"])

    def x(member, scale=None):
        u = np.asarray(member, float).ravel() * V.VOLUME
        return V.total(m, u if scale is None else u * scale)
    f = x(z["central"])
    need(f.shape == (16,) and (f > 0).all(), "the central does not fill sixteen cells")
    X = np.array([x(s) for s in z["stat"]])
    S = np.array([np.mean([x(s) for s in seed], axis=0) for seed in z["seed"]])
    B = {"C_stat": np.cov(X, rowvar=False, ddof=1), "C_seed": np.cov(S, rowvar=False, ddof=1),
         "C_normalization": np.outer(float(z["normalization"]) * f, float(z["normalization"]) * f)}
    for b in AGAIN:
        B[f"C_band_{b}"] = R.band([x(u) for u in new[f"universe/{b}"]], z["flux_weights"] if b == "Flux" else None)
    for b in R.DETECTOR:
        B[f"C_band_{b}"] = R.band([x(u) for u in z[f"universe/{b}"]])
    for b in R.LATERAL:
        scale = [_minos(z["minos_scale"][i]) if b == "Muon_Energy_MINOS" else None for i in (0, 1)]
        B[f"C_lat_{b}"] = R.band([x(u, s) for u, s in zip(z[f"lateral/{b}"], scale)])
    B = {k: mirror(c) for k, c in B.items()}
    need(len(B) == 46, f"{len(B)} blocks in C_e, not 46")            # 38 universe bands, 5 laterals, stat, seed, normalization
    out = {"f": f, "X_stat": X, "X_seed_means": S, **B, "C_e": mirror(sum(B[k] for k in sorted(B)))}
    out["C_e_infl"], out["eigenvalues"] = inflate(out["C_e"])
    out["C_model_abs"] = mirror(V.c_model(f, {k: x(z[f"model/{k}"]) for k in ("tune_v1", *V.VERTICES)})[1])
    out["C_resp"] = mirror(V.c_resp({s: (x(z[f"cresp/{s}_m1"]), x(z[f"cresp/{s}_p1"])) for s in V.SPECIES}))
    P = V.PERIODS
    out["C_PL5D"] = mirror(V.c_periods({p: x(z[f"period/{p}"]) for p in P}, {p: x(z[f"period_truth/{p}"]) for p in P},
                                       {p: float(z[f"exposure_share/{p}"]) for p in P}, f))
    out["C_total"] = mirror(out["C_e"] + out["C_model_abs"])
    out["C_rep"] = mirror(out["C_e_infl"] + out["C_model_abs"] + out["C_resp"] + out["C_PL5D"])
    return out


def _minos(scale14) -> np.ndarray:
    return np.broadcast_to(np.asarray(scale14, float)[V.PARENT_PT].reshape(-1, 1, 1, 1, 1), V.SHAPE).ravel()


def taken_over(now: dict, v2: dict) -> dict:
    """The sixteen cells with version 2's own bits for f and every block that the rules take over. Each of those must first be
    reproduced from the members within FORMAT.md's limit. C_e, C_e_infl, C_total and C_rep are then made again from the result."""
    kept = [k for k in now if k.startswith("C_") and k not in ("C_e", "C_e_infl", "C_total", "C_rep")
            and k.removeprefix("C_band_") not in AGAIN]
    need(len(kept) == 15, f"{len(kept)} blocks are taken over, not 15")
    f, out = np.asarray(v2["f"]), dict(now)
    need(np.all(np.abs(now["f"] - f) <= LIMIT_BLOCK * np.abs(f)), "f is not version 2's")
    out["f"] = f.copy()
    for k in kept:
        worst = over_block(now[k], v2[k], f)
        need(worst <= 1, f"{k}, taken over, is {worst:.3g} times the limit from version 2's")
        out[k] = np.asarray(v2[k]).copy()
    made = [k for k in out if k.startswith(("C_band_", "C_lat_"))] + ["C_stat", "C_seed", "C_normalization"]
    out["C_e"] = mirror(sum(out[k] for k in sorted(made)))
    out["C_e_infl"], out["eigenvalues"] = inflate(out["C_e"])
    out["C_total"] = mirror(out["C_e"] + out["C_model_abs"])
    out["C_rep"] = mirror(out["C_e_infl"] + out["C_model_abs"] + out["C_resp"] + out["C_PL5D"])
    return out


class _Without:
    """``z`` without the 167 old members, and with the new C_e and C_e_infl."""

    def __init__(self, z, C_e, C_e_infl):
        old = {f"universe/{b}" for b in AGAIN}
        self.files = [k for k in getattr(z, "files", z) if k not in old]
        self._z, self._new, self._old = z, {"C_e": C_e, "C_e_infl": C_e_infl}, old

    def __iter__(self):
        return iter(self.files)

    def __getitem__(self, k):
        need(k not in self._old, f"{k}: an old member was asked for")
        return self._new[k] if k in self._new else self._z[k]


def projections(z, new: dict, C_e, C_e_infl) -> dict[str, np.ndarray]:
    """Every binning's f, g, covariance and uncertainties by block. In the four muon binnings the 34 blocks made again come
    straight from the variations' values: union histogram plus events without q3 or W. Everything else is scaled by f_B / g_B."""
    check_new(new)
    for i, e in enumerate(V.UNION):
        need(np.array_equal(z[f"union_edges_{i}"], e), f"axis {i} is not the union grid's")
    reported = np.arange(V.MUON[1])[None, :] >= np.asarray(z["first_reported_pz"])[:, None]
    V.check_mask(reported)
    number205 = np.flatnonzero(reported.ravel())
    pt, pz = z["event_xyz"][:, 0], z["event_xyz"][:, 1]
    factor = V.event_factor(pt, z["flux"], float(z["n_nucleons"]), float(z["data_pot"]))
    rest, out = _Without(z, C_e, C_e_infl), {}
    for name in V.BINNINGS:
        m, key, masked = V.union_map(name, reported), R.OUT_NAME.get(name, name), name in V.MASKED
        g_all = V.project(m, z["central"])
        take = np.flatnonzero(g_all > 0)
        g = g_all[take]
        f = V.f_events(name, reported, pt, pz, z["event_w"], factor)[take] if masked else g
        r = V.ratio(f, g)
        B = {k: V.rescale(c, r) for k, c in R.blocks_at(rest, m, take, z["cell16_of_union"]).items()}
        need(not B["flux"].any() and not B["interaction"].any(), "an old member of the 167 was used")
        muon = V._muon_map(name, reported)[np.searchsorted(V.PUB_PT, V.UNION[0][:-1], side="right") - 1] if masked else None

        def value(u, a):
            v = V.project(m, u)
            if masked:
                v = v + np.bincount(muon[muon >= 0], weights=np.asarray(a, float)[muon >= 0], minlength=v.size)
            return v[take]
        again = {b: R.band([value(u, a) for u, a in zip(new[f"universe/{b}"], new[f"added/{b}"])],
                           z["flux_weights"] if b == "Flux" else None) for b in AGAIN}
        B["flux"] = again["Flux"]
        B["interaction"] = sum(c for b, c in again.items() if b != "Flux")
        C = mirror(sum(B.values()))
        V.control7(C, key)
        out |= {f"{key}/cells": number205[take] if name == "M205" else take, f"{key}/f": f, f"{key}/g": g, f"{key}/V": C}
        out |= {f"{key}/sigma/{k}": np.sqrt(np.diag(c)) for k, c in B.items()}
        out |= {f"{key}/again/{b}": mirror(c) for b, c in again.items()}
    return out


# ------------------------------------------------------------------------------------------------- the agreed limits

def _worst(diff, lim) -> float:
    if not (np.isfinite(diff).all() and np.isfinite(lim).all()):
        return float("inf")
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.max(np.where(diff == 0, 0.0, diff / lim), initial=0.0))


def _pair(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    need(a.shape == b.shape, f"two shapes: {a.shape} and {b.shape}")
    return a, b


def over_block(a, b, f) -> float:
    a, b = _pair(a, b)
    return _worst(np.abs(a - b), LIMIT_BLOCK * np.abs(np.outer(f, f)))


def over_matrix(a, b, C) -> float:
    a, b = _pair(a, b)
    s = np.sqrt(np.diag(np.asarray(C, float)))
    return _worst(np.abs(a - b), LIMIT_MATRIX * np.outer(s, s))


def over_value(a, b) -> float:
    a, b = _pair(a, b)
    return _worst(np.abs(a - b), LIMIT_VALUE * np.abs(a))
