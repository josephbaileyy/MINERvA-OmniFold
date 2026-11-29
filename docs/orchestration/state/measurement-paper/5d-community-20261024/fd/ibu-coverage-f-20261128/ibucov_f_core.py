#!/usr/bin/env python3
"""IBUCOV-F's local core (IBUCOV-F-DECLARATION.md sections 2-4): IBU's covariance at a tune from its unit vectors, the
nulls, the grades, the labels and the comparison. Pure functions on arrays; no file is opened here except through the
callers' pinned reads.

ROOT is not available where the readout runs, so ``re2c_rollup.universe_block`` / ``band_cov`` / ``wcov`` (which import
ROOT through build_repair) are re-implemented here as MAT's CalcCovMx. Control C-RECON-OF ties the re-implementation
to the committed construction: on OmniFold's own band arrays in ``blocks_g2r_<T>.npz`` it must reproduce that file's
C_univ, C_lat and C_norm to 1e-12 relative.

``re2c_rollup.flux_weights`` and ``re2c_rollup.x01`` are never called (declaration sections 2, 8 row 11): w_flux and
rep come from blocks_g2r_<T>.npz, and X01 is x01's own last line applied with minos_rescaled.npz's scale.
"""
from __future__ import annotations

import copy

import numpy as np

NORM = 0.014
TOL_RECON = 1e-12
N_CELLS = 205
NX, NY = 14, 16
C08_SEEDS = (42, 45, 48, 51, 54)
C08_REPLICAS = 20
SIGMA_W = (211.01200325082078, 19.060534772246488)   # C-FLUX: sum and n_eff of the 100 Flux constraint weights


class Refusal(Exception):
    """A control failed; the tune is INVALID."""


def wcov(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    """MAT CalcCovMx with universe weights: mu = sum w X / sum w; sum w (X - mu)(X - mu)^T / sum w."""
    X, w = np.asarray(X, np.float64), np.asarray(w, np.float64)
    mu = (w[:, None] * X).sum(axis=0) / w.sum()
    R = X - mu
    return (w[:, None] * R).T @ R / w.sum()


def flux_check(w_flux: np.ndarray) -> dict:
    w = np.asarray(w_flux, np.float64)
    s, ne = float(w.sum()), float(w.sum() ** 2 / (w ** 2).sum())
    ok = w.shape == (100,) and s == SIGMA_W[0] and ne == SIGMA_W[1]
    return {"pass": bool(ok), "sum": s, "n_eff": ne}


def x01(H_full: np.ndarray, scale: np.ndarray, rep: np.ndarray) -> np.ndarray:
    """re2c_rollup.x01's last line (re2c_rollup.py:253): (H_u * scale[u][:, None]).ravel(C)[rep], H_u the full 14 x 16
    hXSec2D of MINOS unit u, scale[u] one value per pT bin (minos_rescaled.npz's ``scale``)."""
    H = np.asarray(H_full, np.float64).reshape(2, NX, NY)
    s = np.asarray(scale, np.float64)
    if s.shape != (2, NX):
        raise Refusal(f"C-X01: scale is {s.shape}, not (2, {NX})")
    return np.stack([(H[u] * s[u][:, None]).ravel(order="C")[np.asarray(rep, bool)] for u in (0, 1)])


def universe_blocks(x_T, bands: dict, w_flux, minos_x, order, laterals, flux: str, minos: str) -> dict:
    """re2c_rollup.universe_block's arithmetic: Flux weighted by w_flux, MINOS replaced by minos_x, every other band at
    weight 1, then the normalization (0.014 x)(0.014 x)^T."""
    out = {}
    for b in sorted(set(order) | set(laterals)):
        X = minos_x if b == minos else bands[b]
        X = np.asarray(X, np.float64)
        out[b] = wcov(X, w_flux if b == flux else np.ones(X.shape[0]))
    v = NORM * np.asarray(x_T, np.float64)
    out["__Normalization_flat"] = np.outer(v, v)
    return out


def c08_block(Y: np.ndarray) -> np.ndarray:
    """C08_R's definition (re2c_rollup.py:34-36, 513-518): ddof-1 covariance over the seeds of the per-seed mean of the
    20 replicas. Y is (5 seeds, 20 replicas, 205), seeds in C08_SEEDS order, row 0 the statistical block's n = 1..20."""
    Y = np.asarray(Y, np.float64)
    if Y.shape != (len(C08_SEEDS), C08_REPLICAS, N_CELLS):
        raise Refusal(f"C08: Y is {Y.shape}")
    return np.cov(Y.mean(axis=1), rowvar=False)


def assemble(x_T, bands: dict, minos_x, w_flux, X_rep, Y_c08, C_model, order, laterals, flux, minos) -> dict:
    """IBU's C_T at one K (declaration section 2): C_univ + C_lat + C_norm + C_stat + C08 (remade) + C_model_abs
    (OmniFold's relative C_model, carried)."""
    x_T = np.asarray(x_T, np.float64)
    ub = universe_blocks(x_T, bands, w_flux, minos_x, order, laterals, flux, minos)
    C_univ = sum(ub[b] for b in sorted(order))
    C_lat = sum(ub[b] for b in sorted(laterals))
    C_norm = ub["__Normalization_flat"]
    X_rep = np.asarray(X_rep, np.float64)
    if X_rep.shape != (300, N_CELLS):
        raise Refusal(f"C_stat: X_rep is {X_rep.shape}")
    C_stat = np.cov(X_rep, rowvar=False)
    C08 = c08_block(Y_c08)
    if not np.array_equal(np.asarray(Y_c08)[0], X_rep[:C08_REPLICAS]):
        raise Refusal("C08: the seed-42 column is not the statistical block's n = 1..20")
    C_model_abs = x_T[:, None] * np.asarray(C_model, np.float64) * x_T[None, :]
    C_T = C_univ + C_lat + C_norm + C_stat + C08 + C_model_abs
    return {"C_univ": C_univ, "C_lat": C_lat, "C_norm": C_norm, "C_stat": C_stat, "C08": C08,
            "C_model_abs": C_model_abs, "C_T": C_T}


def recon_of(B: dict, order, laterals, flux, minos) -> dict:
    """C-RECON-OF: the re-implementation on OmniFold's blocks_g2r band arrays reproduces its C_univ, C_lat and C_norm."""
    bands = {k[len("band__"):]: v for k, v in B.items() if k.startswith("band__")}
    ub = universe_blocks(B["x_T"], bands, B["w_flux"], B["minos_x"], order, laterals, flux, minos)
    got = {"C_univ": sum(ub[b] for b in sorted(order)), "C_lat": sum(ub[b] for b in sorted(laterals)),
           "C_norm": ub["__Normalization_flat"]}
    rel = {k: float(np.abs(got[k] - B[k]).max() / np.abs(B[k]).max()) for k in got}
    return {"pass": all(v <= TOL_RECON for v in rel.values()), "rel": rel, "tol": TOL_RECON}


def psd(C: np.ndarray) -> dict:
    lam = np.linalg.eigvalsh((C + C.T) / 2)
    return {"pass": bool(lam.min() >= -1e-12 * lam.max()), "min_eig": float(lam.min()), "max_eig": float(lam.max())}


def reduced(blocks: dict) -> dict:
    """Grade R's matrix (declaration section 3): from a copy, C_T - C_model_abs first, then C_model_abs := 0, and no
    C_T_minus, so null_at_T's leave-out-MEC branch cannot run on a half-updated dict."""
    r = copy.deepcopy({k: v for k, v in blocks.items() if k != "C_T_minus"})
    r["C_T"] = np.asarray(blocks["C_T"], np.float64) - np.asarray(blocks["C_model_abs"], np.float64)
    r["C_model_abs"] = np.zeros_like(r["C_T"])
    return r


def label(m: str, grade_name: str, g: dict) -> str:
    """Declaration section 4. Every label prints the cell flags beside the joint flag."""
    v = g.get("verdict")
    cells = len(g.get("flagged_cells") or [])
    tail = " (C_model carried from OmniFold)" if grade_name == "F" else ""
    if v == "COVERS":
        weak = g.get("weakened_pass") or []
        return f"{m} COVERS (grade {grade_name}" + (f"; weakened cells {weak}" if weak else "") + ")" + tail
    if v == "UNDER-COVERS":
        return f"{m} UNDER-COVERS (grade {grade_name}; joint {bool(g.get('joint_flag'))}, cells {cells})" + tail
    return "INVALID" + tail


def comparison(per_tune: dict, ibu: str = "IBU10") -> dict:
    """The comparison on grade R (declaration section 4). ``per_tune[T]`` = {"OF": grade, ibu: grade, "invalid": bool}.
    A reading is made only if neither grade is INVALID at either tune and no control failed there."""
    tunes = sorted(per_tune)
    bad = [T for T in tunes if per_tune[T].get("invalid") or any(per_tune[T][m].get("verdict") == "INVALID"
                                                                 for m in ("OF", ibu))]
    detail = {T: {m: {"joint_flag": bool(per_tune[T][m].get("joint_flag")), "verdict": per_tune[T][m].get("verdict"),
                      "flagged_cells": list(per_tune[T][m].get("flagged_cells") or [])} for m in ("OF", ibu)}
              for T in tunes}
    if bad or len(tunes) != 2:
        return {"reading": "NO READING", "invalid_tunes": bad, "detail": detail}
    of_j = all(per_tune[T]["OF"].get("joint_flag") for T in tunes)
    ibu_j = all(per_tune[T][ibu].get("joint_flag") for T in tunes)
    ibu_covers = all(per_tune[T][ibu].get("verdict") == "COVERS" for T in tunes)
    if of_j and ibu_j:
        reading = "THE JOINT UNDER-COVERAGE IS ALSO SEEN WITH IBU"
    elif of_j and ibu_covers:
        reading = "SEEN WITH OMNIFOLD, NOT WITH IBU"
    else:
        reading = "MIXED"
    return {"reading": reading, "invalid_tunes": [], "detail": detail}
