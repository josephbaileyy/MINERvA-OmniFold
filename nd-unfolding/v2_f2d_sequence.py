#!/usr/bin/env python3
"""V2-F2D section 4.6's coverage sequence, steps 2-5, for one binning, branch, tune and reading. It runs at step 5 of
section 6's order, before any toy error or residual, and freezes the reference probabilities and the
simulated-matrix probabilities with their divisors.

2. C_T must be finite (otherwise a STOP). The gradable bins are those whose diagonal is positive and finite.
3. If any bin is gradable, the fixed-C_T reference is drawn (``v2_f2d_grade.fixed_reference``), and pi_m(T) is kept
   for the gradable bins only. If none is, the per-bin family is INCONCLUSIVE: no reference is drawn and
   ``check_matched`` is not called.
4. A joint family that exists (its count gate N - K - 2 >= 30, ``v2_f2d_grade.coverage_joint_exists``, which the
   committed ledger must agree with) is INCONCLUSIVE unless C_T passes the full-rank and correlation-eigenvalue rules;
   a zero diagonal fails the correlation rule. q(T) is formed only if both pass, from the same draws as step 3. Both
   gates are properties of the delivered C_T, decided before step 3's single draw (drawing nothing themselves), so
   that one draw serves both steps; the record states step 3's outcome first.
5. If step 3 found no gradable bin and step 4 left no joint statistic, no simulated matrix is drawn. Otherwise the
   estimation-noise diagnostic is drawn (``v2_f2d_grade.noise_diagnostic``). Its per-bin contents exist for the
   gradable bins only (a STOP otherwise), and its joint contents are formed only if step 4 passed.

The streams are section 4.3's: child 0 of the root seeds the reference, child 1 the matrices and child 2 the error
vectors. ``bound_freeze`` takes K, N, the joint family's existence and the root from the committed support receipt
(section 6's order: it is committed before this step), checking the root's state digest against the receipt's; a
binning with K = 0 has no family and is skipped there, drawing nothing. ``record`` turns the result into the strict
JSON the phase driver commits (arrays as lists, NaN as null).

MEASURES: the frozen reference and diagnostic contents. CANNOT AUTHORIZE: a grade; no toy error is read here.
"""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_f2d_grade as g  # noqa: E402
import ll5d  # noqa: E402


class SequenceStop(RuntimeError):
    pass


def coverage_freeze(C_T: np.ndarray, laws, gauss: np.ndarray, gauss_rest: np.ndarray, C_stat: np.ndarray, N: int,
                    root: np.random.SeedSequence, n_mc: int = g.REF_N, n_mat: int = g.DIAG_MATRICES,
                    n_vec: int = g.DIAG_VECTORS) -> dict:
    C_T = np.asarray(C_T, float)
    if C_T.ndim != 2 or C_T.shape[0] != C_T.shape[1] or C_T.shape[0] < 1:
        raise SequenceStop(f"step 2: C_T has shape {C_T.shape}, not K x K with K >= 1")
    if not np.all(np.isfinite(C_T)):
        raise SequenceStop("step 2: C_T has a non-finite entry")
    K = int(C_T.shape[0])
    d = np.diag(C_T)
    gradable = np.isfinite(d) & (d > 0)
    seed, rng_mat, rng_vec = g.streams(root)
    out = {"K": K, "N": int(N), "gradable": gradable.tolist(), "per_bin": None, "joint": None,
           "reference": None, "diagnostic": None, "reasons": []}
    exists = g.coverage_joint_exists(int(N), K)                 # the count gate, from K and N alone
    joint = exists and g.joint_conditioned(C_T)                 # the matrix gates: properties of C_T, no draw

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

    # step 4
    if not exists:
        out["joint"] = "absent"
    elif joint:
        out["joint"] = "formed"
    else:
        out["joint"] = "INCONCLUSIVE"
        out["reasons"].append("joint: C_T fails the full-rank or correlation-eigenvalue rule; no q(T), no joint "
                              "diagnostic")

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


SUPPORT_SCHEMA = "v2-f2d-support/1"


def from_support(support: dict, binning: str, key: str, branch: str) -> dict:
    """K, N, the coverage-joint family's existence and the stream root for one (binning, tune/reading, branch), from
    the committed support receipt. The receipt's ledger must agree with the count gate, and the root's state digest
    with the receipt's stream-root entry."""
    if not isinstance(support, dict) or support.get("schema") != SUPPORT_SCHEMA:
        raise SequenceStop("the support record is not a v2-f2d-support/1 receipt")
    if binning not in g.BINNINGS or key not in ll5d.NULL_SEED:
        raise SequenceStop(f"no binning {binning!r} or tune/reading {key!r}")
    branches = list(support["ledger"]["N_by_branch"])
    if branch not in branches:
        raise SequenceStop(f"no branch {branch!r} in the receipt's ledger")
    K, N = int(support["K"][binning]), int(support["ledger"]["N_by_branch"][branch])
    i, j = g.BINNINGS.index(binning), branches.index(branch)
    listed = [f for f in support["ledger"]["families"] if f["binning"] == binning and f["kind"] == "coverage-joint"
              and f["set"].lower() == key and f["branch"] == branch]
    if len(listed) > 1 or bool(listed) != (K > 0 and g.coverage_joint_exists(N, K)):
        raise SequenceStop(f"{binning} {key} {branch}: the ledger's coverage-joint family disagrees with the count "
                           f"gate at K = {K}, N = {N}")
    entries = [e for e in support["stream_roots"] if (e["key"], e["binning_index"], e["branch_index"]) == (key, i, j)]
    root = g.stream_root(ll5d.NULL_SEED[key], i, j)
    state = hashlib.sha256(root.generate_state(8, np.uint32).tobytes()).hexdigest()
    if len(entries) != 1 or entries[0]["state_sha256"] != state:
        raise SequenceStop(f"{binning} {key} {branch}: the stream root is not the receipt's")
    return {"K": K, "N": N, "joint_exists": bool(listed), "root": root}


def bound_freeze(support: dict, binning: str, key: str, branch: str, C_T: np.ndarray, laws, gauss: np.ndarray,
                 gauss_rest: np.ndarray, C_stat: np.ndarray, **kw) -> dict:
    """coverage_freeze with K, N and the root from the committed support receipt. K = 0: no family, nothing drawn."""
    b = from_support(support, binning, key, branch)
    if b["K"] == 0:
        return {"K": 0, "N": b["N"], "skipped": "no tested bin: the binning has no family (section 4.6)"}
    C = np.asarray(C_T, float)
    if C.shape != (b["K"], b["K"]):
        raise SequenceStop(f"{binning}: C_T has shape {C.shape}, not the receipt's K = {b['K']}")
    return coverage_freeze(C, laws, gauss, gauss_rest, C_stat, b["N"], b["root"], **kw)


def record(obj):
    """The result as strict JSON values: arrays and tuples as lists, numpy scalars as Python ones, NaN as null. An
    infinite value is a STOP (none is produced by a passing sequence)."""
    if isinstance(obj, dict):
        return {str(k): record(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [record(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return record(obj.tolist())
    if isinstance(obj, np.generic):
        return record(obj.item())
    if isinstance(obj, float):
        if math.isnan(obj):
            return None
        if math.isinf(obj):
            raise SequenceStop("an infinite value in the coverage record")
        return obj
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    raise SequenceStop(f"a {type(obj).__name__} in the coverage record")
