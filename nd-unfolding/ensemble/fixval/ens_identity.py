#!/usr/bin/env python3
"""The KNOWN_ISSUES 113 fix's reference identity for one replica member (the director's ruling, 2026-12-12).

The fix changes ONLY the completeness a replica divides by: from its own c_b (the resampled MC truth weights over the
un-resampled ``denom_nd``) to the central's c (the un-resampled weights over the same ``denom_nd``). The training
inputs and the Poisson streams are untouched, so the unfolded numerator is unchanged, and per fine cell
(``xsec_nd.py:79-83``: xs = unf * 1e4 / (comp * flux * N * POT * vol)):

    xs_new * c == xs_ref * c_b,   i.e.   xs_new == xs_ref * c_b / c.

The cells fall into three classes, each checked on its own terms, never by a division that could hide a zero:
  (a) c_b > 0 and c > 0:  |xs_new - xs_ref * c_b / c| <= rtol * |xs_new|, with rtol from TOLERANCE by the dtype of
      the compared arrays (the fix PR's table; xsec_flat is float64);
  (b) c_b == 0 < c:       xs_new == 0 and xs_ref == 0 exactly (the ``good`` mask; no resampled weight, unf == 0);
  (c) c == 0:             xs_new == 0 and xs_ref == 0 exactly.
A cell with c_b > 0 == c cannot occur (c_b > 0 needs an MC truth row with weight > 0 there, and then c > 0); it
refuses. Any non-finite value refuses. The result reports the count of each class and max_rel over (a).

c and c_b are inputs here (recomputed on CPU from the member's own experiment and b); this module only compares.
"""
from __future__ import annotations

import numpy as np

# The fix PR's table by compared-array dtype (ibu-chi and the director, 2026-12-12). xsec_flat is always float64.
# A dtype not in the table refuses: a lane never invents a tolerance.
TOLERANCE = {np.dtype("float64"): 1e-12}


class IdentityRefused(Exception):
    pass


def rtol_for(xs_new: np.ndarray, xs_ref: np.ndarray) -> float:
    dt = np.asarray(xs_new).dtype
    if np.asarray(xs_ref).dtype != dt:
        raise IdentityRefused(f"the compared arrays have different dtypes: {dt} and {np.asarray(xs_ref).dtype}")
    if dt not in TOLERANCE:
        raise IdentityRefused(f"no declared tolerance for dtype {dt}")
    return TOLERANCE[dt]


def check(xs_new, xs_ref, c_b, c) -> dict:
    """The identity on every cell. Returns a record; ``passes`` is True only if every cell holds."""
    xs_new, xs_ref = np.asarray(xs_new), np.asarray(xs_ref)
    c_b, c = np.asarray(c_b, np.float64), np.asarray(c, np.float64)
    shapes = {xs_new.shape, xs_ref.shape, c_b.shape, c.shape}
    if len(shapes) != 1 or xs_new.ndim != 1 or xs_new.size == 0:
        raise IdentityRefused(f"shapes differ or are not one flat non-empty array: {sorted(map(str, shapes))}")
    rtol = rtol_for(xs_new, xs_ref)
    for name, v in (("xs_new", xs_new), ("xs_ref", xs_ref), ("c_b", c_b), ("c", c)):
        if not np.all(np.isfinite(v)):
            raise IdentityRefused(f"{name} has a non-finite value")
    if np.any(c_b < 0) or np.any(c < 0):
        raise IdentityRefused("a negative completeness")
    impossible = (c_b > 0) & (c == 0)
    if impossible.any():
        raise IdentityRefused(f"{int(impossible.sum())} cells have c_b > 0 with c == 0")
    a = (c_b > 0) & (c > 0)
    b = (c_b == 0) & (c > 0)
    z = c == 0
    want = np.zeros_like(xs_new, dtype=np.float64)
    want[a] = xs_ref[a].astype(np.float64) * (c_b[a] / c[a])
    diff = np.abs(xs_new[a].astype(np.float64) - want[a])
    scale = np.abs(xs_new[a].astype(np.float64))
    bad_a = diff > rtol * scale
    with np.errstate(divide="ignore", invalid="ignore"):
        rel = np.where(scale > 0, diff / scale, np.where(diff > 0, np.inf, 0.0))
    bad_b = (xs_new[b] != 0) | (xs_ref[b] != 0)
    bad_z = (xs_new[z] != 0) | (xs_ref[z] != 0)
    out = {
        "rtol": rtol, "dtype": str(xs_new.dtype), "cells": int(xs_new.size),
        "n_a": int(a.sum()), "n_b_cb0": int(b.sum()), "n_c0": int(z.sum()),
        "fail_a": int(bad_a.sum()), "fail_b": int(bad_b.sum()), "fail_c0": int(bad_z.sum()),
        "max_rel_a": float(rel.max()) if rel.size else 0.0,
    }
    out["passes"] = out["fail_a"] == out["fail_b"] == out["fail_c0"] == 0
    return out
