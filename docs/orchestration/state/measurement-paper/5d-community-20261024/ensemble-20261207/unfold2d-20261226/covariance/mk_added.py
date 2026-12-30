#!/usr/bin/env python3
"""The matrix that cov_2d.py adds for the covariance "with the scale factors": the five-variable result's added part, carried over to the 205 muon bins.

    python3 -B mk_added.py --with NPZ --with-json JSON --without NPZ --central UNION_NPZ --definition JSON --out NEW.npz

The rule (RULE.md, sha256 in RULE; bound by the director on 30 December 2026) says C_B = C_A + E with E_ij = f_i f_j (W D W^T)_ij / (g_i g_j).
  D         what the three factors add to version 2's covariance of its sixteen regions: that covariance with them minus the same without them
  W[b, R]   the share of region R's cross section that lies in bin b, in version 2's central result
  g         that result's sum over the regions in each bin, without the events that have no true q3 or W
  f         the 2D result. This program doesn't read it: it writes (W D W^T)_ij / (g_i g_j), a relative covariance, and cov_2d.py (scale "added") multiplies by f_i f_j

  --with, --with-json   version 2's printed projection.npz and the projection.json beside it
  --without     projection.npz of the second set, without the factors
  --central     version 2's central result on the union grid
  --definition  the sixteen regions' definition (h2_definition.json)
Each file must have the sha256 in PINS. NEW.npz gets "matrix" (205 x 205) and "cells", and NEW.npz.json the checks. It stops, and writes nothing, if
  - a bin's f or g isn't positive, or more than 1% of its cross section lies outside the sixteen regions: the rule gives such a bin no C_B, and cov_2d.py can't leave out a bin
  - the matrix isn't symmetric to 1e-12 of its largest entry, or has an eigenvalue below -1e-10 of the largest
  - it isn't the difference of version 2's two covariances in these bins, to 1e-10 of the uncertainties: the same matrix, made another way
  - the two results' lists of error sources differ by more than the differences named in KNOWN"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cov_2d as c  # noqa: E402
import v2_projection as pj  # noqa: E402

sa, uc, va, refuse = c.sa, c.uc, c.va, c.refuse
RULE = "bd7453b7c853c7ae30433f7b4a00f4ae27a357f30967a67386c912a9efc3f665"
PINS = {"with": "c1b5257fbf3ed2c8300acbf23f54afd66fdfa3230b14f17fd96cf9241151a748", "with_json": "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7",
        "without": "c8a4cf5cd4e8b9d4b5bff1d766aae0bca237b0298182a22d980858b978a3d2fa", "central": pj.PINS["central_union"],
        "definition": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
CELLS = c.KEEP
OUTSIDE = .01                                                   # the rule's limit for a bin's share outside the sixteen regions
SAME = 1e-10
KNOWN = {"C_seed": "only in the five-variable result: the training seed. It changes nothing in the 2D settings",
         "inflation": "only in the five-variable result: what the three factors add, D itself"}


def sources() -> set:
    """cov_2d.py's error sources, under version 2's names."""
    return {"C_stat", "C_normalization", "C_model", "C_resp", "C_PL5D", *(f"C_band_{b}" for b in sa.EXPECT), *(f"C_lat_{b}" for b in sa.LATERAL_BANDS)}


def off(A: np.ndarray, B: np.ndarray, sigma: np.ndarray) -> float:
    return float(np.max(np.abs(A - B) / np.outer(sigma, sigma)))


def added(w: dict, view: dict, wo: dict, union: np.ndarray, definition: bytes) -> tuple[np.ndarray, dict]:
    """(W D W^T / (g g), the checks)."""
    f, g = w["M205/f"], w["M205/g"]
    if not np.array_equal(w["M205/cells"], CELLS) or view["cells"] != CELLS.tolist() or not np.array_equal(view["f_B"], f) \
            or any(not np.array_equal(w[k], wo[k]) for k in ("f16", "M205/f", "M205/g", "M205/cells")):
        refuse("the two projections and projection.json are not of one central value on the reported bins")
    # the bins that the rule leaves out
    regions = uc.cells16("cells16", definition, pj.strict_json(definition, "the definition")["fine_map_sha256_int32le"]).cell_of_union
    if union.shape != uc.UNION_SHAPE or not np.isfinite(union).all() or union.min() < 0:
        refuse("the central result is not on the union grid, or has a value that is negative or not finite")
    content = union.ravel(order="C") * uc.union_volume()
    bins = uc.grid("M205", uc.v2_proj_binnings()["M205"]["edges"], "integral", CELLS.tolist()).cell_of_union
    inside = (bins >= 0) & (regions >= 0)
    part = np.zeros((CELLS.size, 16))
    np.add.at(part, (bins[inside], regions[inside]), content[inside])
    whole = np.bincount(bins[bins >= 0], weights=content[bins >= 0], minlength=CELLS.size)
    per_region = np.bincount(regions[regions >= 0], weights=content[regions >= 0], minlength=16)
    with np.errstate(divide="ignore", invalid="ignore"):
        share = 1 - part.sum(1) / whole
    bad = ~((f > 0) & (g > 0) & (share <= OUTSIDE))
    if bad.any():
        refuse(f"no C_B by the rule for the bins {CELLS[bad].tolist()}: not positive, or more than 1% outside the sixteen regions")
    if np.max(np.abs(whole / g - 1)) > SAME or np.max(np.abs(per_region / w["f16"] - 1)) > SAME:
        refuse("the central result on the union grid does not sum to the projection's values")
    # the matrix
    W = part / per_region
    D = w["C16_total"] - wo["C16_total"]
    E = W @ D @ W.T / np.outer(g, g)
    top = np.abs(E).max()
    if not np.isfinite(E).all() or top == 0 or np.abs(E - E.T).max() > 1e-12 * top:
        refuse("the matrix is not finite, zero or not symmetric")
    E = va.mirrored(E)
    e = np.linalg.eigvalsh(E)
    if e[0] < -1e-10 * e[-1]:
        refuse(f"the matrix has a negative eigenvalue, {e[0] / e[-1]:.1e} of the largest")
    two = off((w["M205/V"] - wo["M205/V"]) / np.outer(f, f), E, np.sqrt(np.diag(w["M205/V"])) / f)
    if two > SAME:
        refuse(f"the matrix is not the difference of version 2's two covariances in these bins: {two:.1e} of the uncertainties")
    # the error sources
    five, own = set(view["sigma_of_each_block"]), sources()
    if five ^ own != set(KNOWN):
        refuse(f"the two results' error sources differ by {sorted(five ^ own)}, not by {sorted(KNOWN)}")
    return E, {"bins": int(CELLS.size), "bins_without_C_B": [], "largest_share_outside_the_sixteen_regions": float(share.max()),
               "smallest_over_largest_eigenvalue": float(e[0] / e[-1]), "eigenvalues_above_1e-10_of_the_largest": int((e > 1e-10 * e[-1]).sum()),
               "off_the_difference_of_the_two_covariances_over_sigma": two, "error_sources_in_both": len(five & own), "error_sources_that_differ": KNOWN,
               "one_name_each": {"C_PL5D": "C_PL in cov_2d.py: the run periods"},
               "zero_in_2D": "C_resp: the detector response for E_avail; cov_2d.py checks that it changes nothing"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k in PINS:
        ap.add_argument("--" + k.replace("_", "-"), type=Path, required=True, dest=k)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    note = Path(f"{a.out}.json")
    for p in (a.out, note):
        if os.path.lexists(p):
            refuse(f"{p} exists")
    raw = {k: c.pinned_bytes({"path": str(getattr(a, k).resolve()), "sha256": s}, Path("/"), f"--{k.replace('_', '-')}") for k, s in PINS.items()}
    w, wo, central = (c.arrays(raw[k]) for k in ("with", "without", "central"))
    E, checks = added(w, c.strict_json(raw["with_json"], "projection.json")["views"]["M205"], wo, central["union_xsec"], raw["definition"])
    buf = io.BytesIO()
    np.savez(buf, matrix=E, cells=CELLS)
    doc = {"schema": "cov2d-added/1", "status": "PRELIMINARY", "what": "relative covariance that the scale factors of the five-variable result add, carried over to the 205 muon bins by assumption",
           "rule_sha256": RULE, "inputs_sha256": PINS, "program_sha256": c.sha(Path(__file__).read_bytes()), "matrix_file_sha256": c.sha(buf.getvalue()), "checks": checks}
    for p, b in ((a.out, buf.getvalue()), (note, (json.dumps(doc, indent=1, allow_nan=False) + "\n").encode())):
        with open(p, "xb") as h:
            h.write(b)
        print(c.sha(b), p)
    print(f"pass: {CELLS.size} bins, all with an added part")
    return 0


if __name__ == "__main__":
    sys.exit(main())
