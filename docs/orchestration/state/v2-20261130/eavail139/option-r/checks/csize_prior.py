#!/usr/bin/env python3
"""C-SIZE, prior level (EAVAIL139-V1-DECLARATION.md r4, section 4): binding 1's patched truth denominator against
step0.json, cell by cell.

For each reporting cell c in R00-R15 (the committed cell order):
    P135_c  = step0.json truth_denom.cells_135[c]          (the 135 prior-level cell integral, > 0)
    P139_c  = the cell integral of A1's patched denom_nd     (of_inputs_5d_v2.npz, binding 1 run2)
    r_c     = (P139_c - P135_c) / P135_c
    r0_c    = step0.json truth_denom.cells_rel_change[c]
    PASS iff |r_c - r0_c| <= 1e-12 for all 16 cells (an absolute test on the relative shift; the five cells with
    stored residuals of order 1e-16 are tested like every other cell).

The cell integral uses the committed H2 map: s1_assemble.fine_map(h2_definition.json), which checks the definition's
sha256 (b6790761...) and the fine map's (930326a3...). The 135 operand is step0.json's, so the protected
of_inputs_5d.npz is never opened.

Fail-closed: every pin is checked first; a missing, non-finite or non-positive operand is an OPERAND failure, never a
pass. Exit 0 = PASS, 1 = BREACH (a STOP and a report to the director), 2 = OPERAND failure or usage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

A1_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"      # fetch-run2-20261203/manifest.txt
STEP0_SHA256 = "c284a6b3092610f297e0e511cdfd0dc1ba59b19183eea5ab26df959b6897895e"   # V1 declaration section 4, C-SIZE
DEFINITION_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"  # s1_assemble.DEFINITION_SHA256
FINE_MAP_SHA256 = "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c"    # s1_assemble.FINE_MAP_SHA256
FINE_SHAPE = (14, 16, 7, 7, 6)
N_CELLS = 16
TOL = 1e-12
FINE = [  # eavail_step0.FINE (= s5p_stage1_inspect.FINE), axis order pt, pz, eavail, q3, W
    [0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],
    [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],
    [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0],
    [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0],
    [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0],
]


class OperandError(Exception):
    """A missing, malformed, non-finite or non-positive operand: the control has failed, not passed."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def require_sha(path: Path, want: str, what: str) -> None:
    if not path.is_file():
        raise OperandError(f"{what}: {path} is not a file")
    got = sha256_file(path)
    if got != want:
        raise OperandError(f"{what}: sha256 {got} != pinned {want}")


def cell_integrals(fine: np.ndarray, fm: np.ndarray) -> np.ndarray:
    """Sum the fine truth denominator into R00-R15 by the fine map (-1 = not reported)."""
    fine = np.asarray(fine, np.float64).ravel(order="C")
    fm = np.asarray(fm).ravel()
    if fine.size != fm.size:
        raise OperandError(f"fine denominator has {fine.size} entries, fine map {fm.size}")
    if not np.all(np.isfinite(fine)):
        raise OperandError("fine denominator has a non-finite entry")
    sel = fm >= 0
    return np.bincount(fm[sel], weights=fine[sel], minlength=N_CELLS)


def prior_check(p139, p135, r0, tol: float = TOL) -> dict:
    """The per-cell test. Raises OperandError on a malformed operand; returns the verdict record otherwise."""
    p139, p135, r0 = (np.asarray(x, np.float64) for x in (p139, p135, r0))
    for name, x in (("P139", p139), ("P135", p135), ("r0", r0)):
        if x.shape != (N_CELLS,):
            raise OperandError(f"{name} has shape {x.shape}, expected ({N_CELLS},): a missing cell is a breach")
        if not np.all(np.isfinite(x)):
            raise OperandError(f"{name} has a non-finite cell")
    if not np.all(p135 > 0):
        raise OperandError("a 135 prior-level cell integral is not positive")
    r = (p139 - p135) / p135
    dev = np.abs(r - r0)
    ok = bool(np.all(dev <= tol))
    return {
        "verdict": "PASS" if ok else "BREACH",
        "tol_abs_on_rel": tol,
        "max_abs_dev": float(dev.max()),
        "cells": [{"cell": f"R{c:02d}", "P135": float(p135[c]), "P139": float(p139[c]), "r": float(r[c]),
                   "r0": float(r0[c]), "abs_dev": float(dev[c]), "pass": bool(dev[c] <= tol)}
                  for c in range(N_CELLS)],
    }


def load_step0(path: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    d = json.loads(path.read_text())
    td = d.get("truth_denom")
    if not isinstance(td, dict) or "cells_135" not in td or "cells_rel_change" not in td:
        raise OperandError("step0.json lacks truth_denom.cells_135 or truth_denom.cells_rel_change")
    if d.get("fine_map_sha256") != FINE_MAP_SHA256:
        raise OperandError(f"step0.json fine_map_sha256 {d.get('fine_map_sha256')} != {FINE_MAP_SHA256}")
    extra = {"cells_139p57": td.get("cells_139p57"), "dm_GeV": d.get("dm_GeV")}
    return np.asarray(td["cells_135"], np.float64), np.asarray(td["cells_rel_change"], np.float64), extra


def load_a1_denom(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        for k in ["denom_nd"] + [f"edges_{i}" for i in range(5)]:
            if k not in z.files:
                raise OperandError(f"A1 lacks {k}")
        for i in range(5):
            if not np.array_equal(np.asarray(z[f"edges_{i}"], np.float64), np.asarray(FINE[i], np.float64)):
                raise OperandError(f"A1 edges_{i} differ from the fine edges")
        dn = np.asarray(z["denom_nd"], np.float64)
    if dn.shape != FINE_SHAPE:
        raise OperandError(f"A1 denom_nd has shape {dn.shape}, expected {FINE_SHAPE}")
    return dn


def load_fine_map(nd_dir: Path, definition: Path) -> np.ndarray:
    require_sha(definition, DEFINITION_SHA256, "H2 definition")
    sys.path.insert(0, str(nd_dir))
    import s1_assemble  # noqa: E402  (checks DEFINITION_SHA256 and FINE_MAP_SHA256 itself)
    if s1_assemble.FINE_MAP_SHA256 != FINE_MAP_SHA256 or s1_assemble.DEFINITION_SHA256 != DEFINITION_SHA256:
        raise OperandError("s1_assemble's pinned digests differ from this checker's")
    fm = s1_assemble.fine_map(definition)
    if hashlib.sha256(np.asarray(fm, "<i4").tobytes()).hexdigest() != FINE_MAP_SHA256:
        raise OperandError("fine map digest")
    return fm


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a1", required=True, type=Path, help="binding 1's of_inputs_5d_v2.npz (local fetched copy)")
    ap.add_argument("--step0", required=True, type=Path)
    ap.add_argument("--definition", required=True, type=Path, help="nd-unfolding/pv-ladder/readouts/h2_definition.json")
    ap.add_argument("--nd-dir", required=True, type=Path, help="nd-unfolding (for s1_assemble.fine_map)")
    ap.add_argument("--out", required=True, type=Path, help="result JSON (must not exist)")
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"C-SIZE-PRIOR :: OPERAND out {a.out} exists", flush=True)
        return 2
    if os.path.basename(str(a.a1)) == "of_inputs_5d.npz":
        print("C-SIZE-PRIOR :: OPERAND refusing the protected original of_inputs_5d.npz", flush=True)
        return 2
    rec = {"schema": "eavail139-csize-prior/1", "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "code_sha256": sha256_file(Path(__file__)),
           "pins": {"a1": A1_SHA256, "step0": STEP0_SHA256, "definition": DEFINITION_SHA256,
                    "fine_map": FINE_MAP_SHA256}}
    try:
        require_sha(a.step0, STEP0_SHA256, "step0.json")
        require_sha(a.a1, A1_SHA256, "A1 of_inputs_5d_v2.npz")
        p135, r0, extra = load_step0(a.step0)
        fm = load_fine_map(a.nd_dir, a.definition)
        p139 = cell_integrals(load_a1_denom(a.a1), fm)
        res = prior_check(p139, p135, r0)
    except OperandError as e:
        rec.update({"verdict": "OPERAND", "error": str(e)})
        a.out.write_text(json.dumps(rec, indent=1) + "\n")
        print(f"C-SIZE-PRIOR :: OPERAND {e}", flush=True)
        return 2
    rec.update(res)
    # diagnostic only (not the test): step0's own 139.57 cells, as a relative difference from A1's
    if extra.get("cells_139p57") is not None and len(extra["cells_139p57"]) == N_CELLS:
        s139 = np.asarray(extra["cells_139p57"], np.float64)
        rec["diagnostic_rel_diff_vs_step0_cells_139p57"] = [float(x) for x in (p139 - s139) / s139]
    a.out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"C-SIZE-PRIOR :: {rec['verdict']} max_abs_dev={rec['max_abs_dev']:.3e} tol={TOL:g}", flush=True)
    return 0 if rec["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
