#!/usr/bin/env python3
"""The (S) coverage toys' added blocks: their draws, their shift, the surrogate and the reference's laws.

COVTOY-S-DECLARATION.md rev 4 (state/measurement-paper/5d-community-20261024/covtoy-s-20261209/), sections 2-4.
Per toy, four C_resp signs and one run period are drawn on a stream of their own. Their shift is added to the
toy's estimate AFTER LL5D's normalization factor, in the additive model's form:

    X_hat = (U x_raw + sum_b s_b v_b o gamma) (1 + 0.014 z) + sum_s t_s (d_s o gamma) + sqrt(k) (U x_hat_T) o g_P

The first part is V2-F2D's surrogate, ``v2_f2d_grade.surrogate``, called unchanged (v_b = eps_b Delta_b / 2). The reference
gains one two-point law per species and one three-point period law (``fd_1b_null.Discrete``), whose covariances sum
to C_resp(T) + C_PL,5D(T).

This module holds the construction only. The grader mode's orchestration (admission, the sequence, the readout) is
not here yet; it follows the declaration's binding.
"""
from __future__ import annotations

import hashlib
import math

import numpy as np

import fd_1b_null as fn
import fd_1b_score as fs
import v2_f2d_grade as vg

STREAM_TAG = "COVTOY-ALLBLOCK-20261209"
SPECIES = ("proton", "meson", "em", "other")    # C_resp's four primary species (build_cresp.py:11-12)
PERIODS = ("PA", "PB", "PC")
TRUTHS = ("g18", "ar23")
NORM = fs.NORM                                   # 0.014, LL5D's normalization fraction
SHARE_TOL = 1e-12                                # |sum_P e_P - 1|, absolute


class Refusal(RuntimeError):
    pass


def stream_constant() -> int:
    """C = int(sha256(STREAM_TAG)[:16], 16), the stream's first entropy word."""
    return int(hashlib.sha256(STREAM_TAG.encode()).hexdigest()[:16], 16)


def added_draw(truth_index: int, seed: int, e: dict[str, float]) -> dict:
    """One toy's added draws: u = 5 uniforms from the first child of SeedSequence([C, truth_index, seed]).
    t_s = +1 if u[s] < 1/2 else -1, in SPECIES order; the period is the first P with u[4] < sum of e up to P."""
    if truth_index not in range(len(TRUTHS)):
        raise Refusal(f"truth index {truth_index} is not one of {list(range(len(TRUTHS)))}")
    child = np.random.SeedSequence(entropy=[stream_constant(), truth_index, int(seed)]).spawn(1)[0]
    u = np.random.default_rng(child).random(len(SPECIES) + 1)
    signs = [1 if x < 0.5 else -1 for x in u[:len(SPECIES)]]
    return {"t": signs, "period": period_of(float(u[-1]), e)}


def period_of(u: float, e: dict[str, float]) -> str:
    """The first period whose cumulative normalized share exceeds u (u in [0, 1)); PC if roundoff leaves u above
    the last cumulative sum."""
    e = _shares(e)
    cum = np.cumsum([e[P] for P in PERIODS])
    return PERIODS[min(int(np.searchsorted(cum, u, side="right")), len(PERIODS) - 1)]


def _shares(e: dict[str, float]) -> dict[str, float]:
    """The shares, checked (finite, positive, |sum - 1| <= SHARE_TOL absolute) and normalized to sum to 1. Every
    caller uses the returned shares, so the draw, the reference law and S share one probability vector."""
    if set(e) != set(PERIODS):
        raise Refusal(f"exposure shares for {sorted(e)}, not {list(PERIODS)}")
    v = np.array([e[P] for P in PERIODS], float)
    if not np.all(np.isfinite(v)) or np.any(v <= 0) or abs(float(v.sum()) - 1.0) > SHARE_TOL:
        raise Refusal(f"the exposure shares must be finite, positive and sum to 1 within {SHARE_TOL:g}")
    v = v / v.sum()
    return {P: float(x) for P, x in zip(PERIODS, v)}


def _positive(name: str, x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, float)
    if not np.all(np.isfinite(x)) or np.any(x <= 0):
        raise Refusal(f"{name}: every bin must be finite and > 0")
    return x


def transfer(Ux_T: np.ndarray, Uf: np.ndarray) -> np.ndarray:
    """gamma = U x_hat_T / U f, after projection; both must be finite and positive in every bin."""
    return _positive("U x_hat_T", Ux_T) / _positive("U f", Uf)


def species_halfspans(lo: dict[str, np.ndarray], hi: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """d_s = (U x_s(+1) - U x_s(-1)) / 2 per species (build_cresp.species_block's half-span), at one binning."""
    if set(lo) != set(SPECIES) or set(hi) != set(SPECIES):
        raise Refusal(f"species endpoints for {sorted(lo)} / {sorted(hi)}, not {list(SPECIES)}")
    d = {s: (np.asarray(hi[s], float) - np.asarray(lo[s], float)) / 2.0 for s in SPECIES}
    if not all(np.all(np.isfinite(v)) for v in d.values()):
        raise Refusal("a species half-span is not finite")
    return d


def period_terms(UxP: dict[str, np.ndarray], UTP: dict[str, np.ndarray], e: dict[str, float]) -> dict:
    """The release recipe at one binning: r_P = U x_P / U T_P, m = sum e_P r_P, g_P = r_P / m - 1,
    V2 = sum e_P^2, k = V2 / (1 - V2), on the normalized shares. Refuses a non-finite U x_P, a non-positive U T_P
    or m. sum_P e_P g_P = 1 - sum_P e_P vanishes by construction; its residual is returned for the record."""
    e = _shares(e)
    if set(UxP) != set(PERIODS) or set(UTP) != set(PERIODS):
        raise Refusal(f"period unfolds/truths for {sorted(UxP)} / {sorted(UTP)}, not {list(PERIODS)}")
    r = {}
    for P in PERIODS:
        x = np.asarray(UxP[P], float)
        if not np.all(np.isfinite(x)):
            raise Refusal(f"U x_{P}: a non-finite bin")
        r[P] = x / _positive(f"U T_{P}", UTP[P])
    m = _positive("m_bar", sum(e[P] * r[P] for P in PERIODS))
    g = {P: r[P] / m - 1.0 for P in PERIODS}
    resid = float(np.max(np.abs(sum(e[P] * g[P] for P in PERIODS))))
    V2 = sum(e[P] ** 2 for P in PERIODS)
    return {"g": g, "k": V2 / (1.0 - V2), "m_bar": m, "mean_resid": resid}


def added_shift(draw: dict, d: dict[str, np.ndarray], gamma: np.ndarray, k: float, Ux_T: np.ndarray,
                g: dict[str, np.ndarray]) -> np.ndarray:
    """A = sum_s t_s (d_s o gamma) + sqrt(k) (U x_hat_T) o g_P, for one toy's draw."""
    A = sum(t * d[s] * gamma for t, s in zip(draw["t"], SPECIES))
    return A + math.sqrt(k) * np.asarray(Ux_T, float) * g[draw["period"]]


def surrogate_s(X_raw: np.ndarray, s: dict, z: np.ndarray, eps: dict, delta: dict, F: np.ndarray, X_T: np.ndarray,
                shifts: np.ndarray) -> np.ndarray:
    """Per toy t: V2-F2D's surrogate (``v2_f2d_grade.surrogate``, called as it is, so the base part is its bytes)
    plus the added shift, which the factor (1 + NORM z) does NOT scale:
    X_hat[t] = (X_raw[t] + sum_b s_b eps_b Delta_b o gamma / 2) (1 + NORM z[t]) + shifts[t].
    With every shift zero the base array itself is returned (bitwise, signed zeros included)."""
    transfer(X_T, F)
    shifts = np.asarray(shifts, float)
    if shifts.shape != np.shape(X_raw) or not np.all(np.isfinite(shifts)):
        raise Refusal(f"the added shifts have shape {shifts.shape}, not {np.shape(X_raw)}, or a non-finite entry")
    base = vg.surrogate(X_raw, s, z, eps, delta, F, X_T, NORM)
    if not np.any(shifts):
        return base
    out = base + shifts
    if not np.all(np.isfinite(out)):
        raise Refusal("a surrogate value is not finite")
    return out


def toy_errors(X_hat: np.ndarray, T: np.ndarray) -> np.ndarray:
    """e_i = X_hat_i - T_i, the scoring boundary: every X_hat finite, every scored truth T_i finite and > 0
    (V2-F2D section 4.6's inherited checks), with equal shapes."""
    X_hat, T = np.asarray(X_hat, float), np.asarray(T, float)
    if X_hat.shape != T.shape:
        raise Refusal(f"X_hat has shape {X_hat.shape}, the truths {T.shape}")
    if not np.all(np.isfinite(X_hat)):
        raise Refusal("a surrogate value is not finite")
    _positive("T_i", T)
    return X_hat - T


def added_laws(d: dict[str, np.ndarray], gamma: np.ndarray, k: float, Ux_T: np.ndarray,
               g: dict[str, np.ndarray], e: dict[str, float]) -> list[fn.Discrete]:
    """The reference's added laws: two_point(2 d_s o gamma) per species, and one centred period law with values
    sqrt(k) (U x_hat_T) o g_P at probabilities e_P (the normalized shares)."""
    e = _shares(e)
    laws = [fn.Discrete.two_point(2.0 * d[s] * gamma) for s in SPECIES]
    vals = np.stack([math.sqrt(k) * np.asarray(Ux_T, float) * g[P] for P in PERIODS])
    return laws + [fn.Discrete.centred(vals, [e[P] for P in PERIODS])]


def added_cov(d: dict[str, np.ndarray], gamma: np.ndarray, k: float, Ux_T: np.ndarray,
              g: dict[str, np.ndarray], e: dict[str, float]) -> np.ndarray:
    """C_resp(T) + C_PL,5D(T) = sum_s (d_s o gamma)(d_s o gamma)^T + diag(U x_hat_T) P_rel diag(U x_hat_T),
    P_rel = k sum_P e_P g_P g_P^T, on the normalized shares. Formed from the formulas, not from the laws, so
    check_matched compares the two."""
    e = _shares(e)
    C_resp = sum(np.outer(d[s] * gamma, d[s] * gamma) for s in SPECIES)
    P_rel = k * sum(e[P] * np.outer(g[P], g[P]) for P in PERIODS)
    x = np.asarray(Ux_T, float)
    return C_resp + x[:, None] * P_rel * x[None, :]
