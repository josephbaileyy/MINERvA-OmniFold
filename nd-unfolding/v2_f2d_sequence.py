#!/usr/bin/env python3
"""V2-F2D section 4.6's coverage sequence, steps 2-5, for one binning, branch, tune and reading. It runs at step 5 of
section 6's order, before any toy error or residual, and freezes the reference probabilities and the
simulated-matrix probabilities with their divisors.

2. C_T must be finite (otherwise a STOP). The gradable bins are those whose diagonal is positive and finite.
3. If any bin is gradable, the fixed-C_T reference is drawn (``v2_f2d_grade.fixed_reference``), and pi_m(T) is kept
   for the gradable bins only. If none is, the per-bin family is INCONCLUSIVE: no reference is drawn and
   ``check_matched`` is not called.
4. A joint family that exists (its count gate, from the ledger) is INCONCLUSIVE unless C_T passes the full-rank and
   correlation-eigenvalue rules; a zero diagonal fails the correlation rule. q(T) is formed only if both pass, from
   the same draws as step 3.
5. If step 3 found no gradable bin and step 4 left no joint statistic, no simulated matrix is drawn. Otherwise the
   estimation-noise diagnostic is drawn (``v2_f2d_grade.noise_diagnostic``). Its per-bin contents exist for the
   gradable bins only (a STOP otherwise), and its joint contents are formed only if step 4 passed.

The streams are section 4.3's: child 0 of the root seeds the reference, child 1 the matrices and child 2 the error
vectors.

MEASURES: the frozen reference and diagnostic contents. CANNOT AUTHORIZE: a grade; no toy error is read here.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_f2d_grade as g  # noqa: E402


class SequenceStop(RuntimeError):
    pass


def coverage_freeze(C_T: np.ndarray, laws, gauss: np.ndarray, gauss_rest: np.ndarray, C_stat: np.ndarray, N: int,
                    root: np.random.SeedSequence, joint_exists: bool, n_mc: int = g.REF_N,
                    n_mat: int = g.DIAG_MATRICES, n_vec: int = g.DIAG_VECTORS) -> dict:
    C_T = np.asarray(C_T, float)
    if C_T.ndim != 2 or C_T.shape[0] != C_T.shape[1] or C_T.shape[0] < 1:
        raise SequenceStop(f"step 2: C_T has shape {C_T.shape}, not K x K with K >= 1")
    if not np.all(np.isfinite(C_T)):
        raise SequenceStop("step 2: C_T has a non-finite entry")
    d = np.diag(C_T)
    gradable = np.isfinite(d) & (d > 0)
    seed, rng_mat, rng_vec = g.streams(root)
    out = {"K": int(C_T.shape[0]), "gradable": gradable.tolist(), "per_bin": None, "joint": None,
           "reference": None, "diagnostic": None, "reasons": []}

    # step 4's gates are decided on the delivered matrix before any draw, so step 3's draws can serve both
    if not joint_exists:
        out["joint"] = "absent"
        joint = False
    elif g.joint_conditioned(C_T):
        out["joint"] = "formed"
        joint = True
    else:
        out["joint"] = "INCONCLUSIVE"
        out["reasons"].append("joint: C_T fails the full-rank or correlation-eigenvalue rule; no q(T), no joint "
                              "diagnostic")
        joint = False

    # step 3
    if gradable.any():
        ref = g.fixed_reference(laws, gauss, C_T, seed, joint=joint, n_mc=n_mc)
        for k in ("p_cell", "se_cell", "p_used"):
            ref[k] = np.where(gradable, ref[k], np.nan)
        out["reference"] = ref
        out["per_bin"] = "formed"
    else:
        out["per_bin"] = "INCONCLUSIVE"
        out["reasons"].append("per-bin: no gradable bin; no reference drawn, check_matched not called")
        if joint:
            raise SequenceStop("step 4: a joint statistic on a matrix with no gradable bin")

    # step 5
    if not gradable.any() and not joint:
        out["reasons"].append("diagnostic: nothing to estimate; no simulated matrix drawn")
        return out
    # noise_diagnostic leaves pi NaN wherever a simulated diagonal is zero, which every ungradable bin's is (C_T's
    # diagonal is C_rest's plus C_stat's, and a sample variance of a zero-variance stat bin is zero), and q NaN
    # throughout unless joint
    diag = g.noise_diagnostic(laws, gauss_rest, C_stat, N, rng_mat, rng_vec, joint, n_mat=n_mat, n_vec=n_vec)
    if np.any(np.isfinite(diag["pi"][:, ~gradable])):
        raise SequenceStop("step 5: a simulated content in a bin C_T cannot grade")
    diag["cell_divisor"] = np.isfinite(diag["pi"]).sum(axis=0)
    diag["joint_divisor"] = int(np.isfinite(diag["q"]).sum())
    diag["digest"] = g.freeze_digest(diag)
    out["diagnostic"] = diag
    return out
