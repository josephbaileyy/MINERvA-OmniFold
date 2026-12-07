#!/usr/bin/env python3
"""C-SIZE, unfolded (EAVAIL139-V1-DECLARATION.md r4 section 4, :271-312), and the O5 eav-cellmax of
DECISION-20261206-eavail139-v1-stays-135-o5-diagnostic.md (ruling 2, gate 3).

Operands (every one pinned by sha256 and checked before use):
    f139   O5 = U-A's 2c' product data_b-_j-.npz (job 62732369, lane 4; s5p-numerics/1, seed 42, config R, iters 5,
           construction data, input A1 = of_inputs_5d_v2.npz), mapped to R00-R15 as X = xsec_flat * vol through the
           committed H2 map: s1_assemble.fine_map(h2_definition.json) (definition b6790761..., map 930326a3...), with
           vol the fine-bin volumes of eavail_step0b.vol() (pinned by digest; equal to s5p_stage1_inspect.fine_volume()).
    f135   step0b.json a_unfolded_cells_135: the 135 central (fb5cc679...) through the same map and volumes (the
           director's choice (b), 2026-12-06). It must equal the data product's printed f to TOL_F (relative), or the
           run refuses.
    Delta_first  step0b.json a_unfolded_cells_rel_change (a fraction).
    C      the 135 matrix C_total + C_resp, fd_data_product_C_total_plus_C_resp.csv (20a4b9d8...); it must equal
           fd_data_product.json's matrix of the same name (b79556f0...) to TOL_F, or the run refuses.

The test, per cell c (all 16, in the committed order):
    Delta_exact = (f139 - f135) / f135;  s = sqrt(C_cc) / f135
    if |Delta_first| > 0.05 s:  sign(Delta_exact) == sign(Delta_first)  and
                                |Delta_exact - Delta_first| <= max(0.5 |Delta_first|, 0.05 s)
    else:                       |Delta_exact| <= 0.1 s
PASS iff every cell passes; otherwise BREACH (a STOP and a report to the director; it blocks only the v1 use of O5).

Gate 3 (stated, no verdict): for each arm of the V_F data product (1a37b082..., the matrices make_values_fived16.py
:1197 uses), cellmax = max_c |f139_c - f_c| / sqrt(M_cc), f the printed central value, ceiled to two decimals.

Fail-closed: a missing, malformed, non-finite or non-positive operand is an OPERAND failure, never a pass.
Exit 0 = PASS, 1 = BREACH, 2 = OPERAND failure or usage.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

O5_SHA256 = "5beac1b52a25df38e227a4114b79f82116bd23f240dd77020742bc1166c255ec"  # binding-u1/receipts/fetch-ua-20261206/out/lane4/out/steps.json, rerun-o5's output
A1_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"  # O5's --expect-npz-sha256
BKG_SHA256 = "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"  # lane 4's rerun-bkg output (the same steps.json), O5's --expect-bkg-sha256
SLURM_JOB = "62732369"
STEP0B_SHA256 = "d0ea2797fc1f8db4757acb0dab543e4df1a4f0a52586329493fa7bfbd3253877"  # V1 declaration :275
CSV_SHA256 = "20a4b9d8e41c2b53a65b20beebf7abcb2bf46d5fb4de2a30af1ca8e327361ad8"  # V1 declaration :277
DP_SHA256 = "b79556f0538c81942c0ddd3770ae55e5c6fe9ad53df47e470d306f727d7e7072"  # V1 declaration :278
VF_SHA256 = "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8"  # DECISION-20261206 gate 3; make_values_fived16.py READOUTS["dp"]
DEFINITION_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"  # s1_assemble.DEFINITION_SHA256
FINE_MAP_SHA256 = "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c"  # s1_assemble.FINE_MAP_SHA256
VOL_SHA256 = "ac3c8e0b488dcdb3c28ac84ea3fe1c2a04e27ef105d3bc49f3b162f740410961"  # sha256 of vol() as little-endian float64
CSV_NAME = "C_total_plus_C_resp"
ARMS = {"with": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "without": "C_total_plus_C_resp_plus_DeltaC_e"}
FINE_SHAPE = (14, 16, 7, 7, 6)
N_CELLS = 16
CELLS = [f"R{c:02d}" for c in range(N_CELLS)]
TOL_F = 1e-12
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


def vol() -> np.ndarray:
    """eavail_step0b.vol(): the fine-bin volumes in C order."""
    shape = [len(e) - 1 for e in FINE]
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    v = np.ones(idx[0].size)
    for k, e in enumerate(FINE):
        v *= np.diff(np.asarray(e))[idx[k]]
    return v


def vector(x, name: str, positive: bool = False) -> np.ndarray:
    x = np.asarray(x, np.float64)
    if x.shape != (N_CELLS,):
        raise OperandError(f"{name} has shape {x.shape}, expected ({N_CELLS},): a missing cell is a breach")
    if not np.all(np.isfinite(x)):
        raise OperandError(f"{name} has a non-finite cell")
    if positive and not np.all(x > 0):
        raise OperandError(f"{name} has a non-positive cell")
    return x


def matrix(m, name: str) -> np.ndarray:
    m = np.asarray(m, np.float64)
    if m.shape != (N_CELLS, N_CELLS):
        raise OperandError(f"{name} has shape {m.shape}, expected ({N_CELLS}, {N_CELLS})")
    if not np.all(np.isfinite(m)):
        raise OperandError(f"{name} has a non-finite entry")
    if not np.all(np.diag(m) > 0):
        raise OperandError(f"{name} has a non-positive diagonal")
    return m


def same(a: np.ndarray, b: np.ndarray, what: str, tol: float = TOL_F) -> float:
    """Max relative difference |a - b| / max(|b|, tiny); refuses above tol."""
    scale = np.maximum(np.abs(b), np.finfo(float).tiny)
    d = float(np.max(np.abs(a - b) / scale))
    if not d <= tol:
        raise OperandError(f"{what}: max relative difference {d:.3e} > {tol:g}")
    return d


def cells_of(xsec_flat, fm: np.ndarray, v: np.ndarray) -> np.ndarray:
    """X = xsec_flat * vol summed into R00-R15 by the fine map (-1 = not reported)."""
    xs = np.asarray(xsec_flat, np.float64).ravel(order="C")
    fm = np.asarray(fm).ravel()
    if xs.size != fm.size or xs.size != v.size:
        raise OperandError(f"xsec_flat has {xs.size} entries, fine map {fm.size}, volumes {v.size}")
    if not np.all(np.isfinite(xs)):
        raise OperandError("xsec_flat has a non-finite entry")
    sel = fm >= 0
    return np.bincount(fm[sel], weights=(xs * v)[sel], minlength=N_CELLS)


def unfolded_check(f139, f135, d_first, sigma) -> dict:
    """The declaration's per-cell rule; sigma = sqrt(C_cc) in cross-section units."""
    f139, d_first = vector(f139, "f139"), vector(d_first, "Delta_first")
    f135, sigma = vector(f135, "f135", positive=True), vector(sigma, "sigma", positive=True)
    d_exact = (f139 - f135) / f135
    s = sigma / f135
    rows, ok_all = [], True
    for c in range(N_CELLS):
        big = abs(d_first[c]) > 0.05 * s[c]
        if big:
            bound = max(0.5 * abs(d_first[c]), 0.05 * s[c])
            dev = abs(d_exact[c] - d_first[c])
            ok = bool(np.sign(d_exact[c]) == np.sign(d_first[c]) and dev <= bound)
            row = {"branch": "first-order", "sign_match": bool(np.sign(d_exact[c]) == np.sign(d_first[c])),
                   "abs_dev": float(dev), "bound": float(bound)}
        else:
            bound = 0.1 * s[c]
            ok = bool(abs(d_exact[c]) <= bound)
            row = {"branch": "small", "abs_exact": float(abs(d_exact[c])), "bound": float(bound)}
        ok_all &= ok
        rows.append({"cell": CELLS[c], "f135": float(f135[c]), "f139": float(f139[c]), "delta_first": float(d_first[c]),
                     "delta_exact": float(d_exact[c]), "s": float(s[c]), **row, "pass": ok})
    return {"verdict": "PASS" if ok_all else "BREACH", "n_pass": sum(r["pass"] for r in rows), "cells": rows}


def cellmax(f139, f, m) -> dict:
    """Gate 3's size: max_c |f139_c - f_c| / sqrt(M_cc), ceiled to two decimals (and the per-cell values)."""
    f139, f, m = vector(f139, "f139"), vector(f, "f", positive=True), matrix(m, "M")
    z = (f139 - f) / np.sqrt(np.diag(m))
    mx = float(np.max(np.abs(z)))
    return {"max_abs_over_sigma": mx, "ceil2": f"{math.ceil(100 * mx) / 100:.2f}",
            "argmax": CELLS[int(np.argmax(np.abs(z)))], "per_cell_over_sigma": [float(x) for x in z]}


def load_o5(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        for k in ("xsec_flat", "shape", "meta"):
            if k not in z.files:
                raise OperandError(f"O5 lacks {k}")
        m = json.loads(str(z["meta"]))
        shape = tuple(int(x) for x in z["shape"])
        xs = np.asarray(z["xsec_flat"], np.float64)
    want = {"schema": "s5p-numerics/1", "config": "R", "iters": 5, "construction": "data", "truth": "nominal",
            "estimator_seed": 42, "input_npz_sha256": A1_SHA256, "bkg_dump_sha256": BKG_SHA256, "slurm_job": SLURM_JOB}
    bad = {k: m.get(k) for k, v in want.items() if m.get(k) != v}
    if bad:
        raise OperandError(f"O5 meta differs from the 2c' settings: {bad}")
    if shape != FINE_SHAPE or xs.size != int(np.prod(FINE_SHAPE)):
        raise OperandError(f"O5 shape {shape} (size {xs.size}), expected {FINE_SHAPE}")
    return xs


def load_step0b(path: Path) -> tuple[np.ndarray, np.ndarray]:
    d = json.loads(path.read_text())
    if d.get("central_sha256_ok") is not True:
        raise OperandError("step0b.json does not record central_sha256_ok true")
    for k in ("a_unfolded_cells_135", "a_unfolded_cells_rel_change"):
        if k not in d:
            raise OperandError(f"step0b.json lacks {k}")
    return vector(d["a_unfolded_cells_135"], "f135", positive=True), vector(d["a_unfolded_cells_rel_change"], "Delta_first")


def load_csv(path: Path) -> np.ndarray:
    with open(path, newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows or rows[0] != ["cell"] + CELLS or [r[0] for r in rows[1:]] != CELLS:
        raise OperandError("the matrix CSV's header or row labels are not cell, R00-R15 in order")
    if any(len(r) != N_CELLS + 1 for r in rows[1:]):
        raise OperandError("the matrix CSV has a short or long row")
    try:
        return matrix([[float(x) for x in r[1:]] for r in rows[1:]], CSV_NAME + " (CSV)")
    except ValueError as e:
        raise OperandError(f"the matrix CSV has a non-numeric entry: {e}") from None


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


def load_vol() -> np.ndarray:
    v = vol()
    if hashlib.sha256(v.astype("<f8").tobytes()).hexdigest() != VOL_SHA256:
        raise OperandError("fine-bin volume digest")
    return v


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--o5", required=True, type=Path, help="U-A's fetched lane4/out/o5/data_b-_j-.npz")
    ap.add_argument("--repo", required=True, type=Path, help="a checkout holding the committed 135 operands")
    ap.add_argument("--out", required=True, type=Path, help="result JSON (must not exist)")
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"C-SIZE-UNFOLDED :: OPERAND out {a.out} exists", flush=True)
        return 2
    if os.path.basename(str(a.o5)) == "of_inputs_5d.npz":
        print("C-SIZE-UNFOLDED :: OPERAND refusing the protected original of_inputs_5d.npz", flush=True)
        return 2
    fd = a.repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
    paths = {"step0b": a.repo / "docs/orchestration/state/eavail-switch-pricing-20261031/step0/step0b.json",
             "csv": fd / "data-product/fd_data_product_C_total_plus_C_resp.csv",
             "dp": fd / "data-product/fd_data_product.json",
             "vf": fd / "with-vf/data-product/fd_data_product_vf.json",
             "definition": a.repo / "nd-unfolding/pv-ladder/readouts/h2_definition.json"}
    rec = {"schema": "eavail139-csize-unfolded/1", "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "code_sha256": sha256_file(Path(__file__)),
           "pins": {"o5": O5_SHA256, "a1": A1_SHA256, "bkg": BKG_SHA256, "step0b": STEP0B_SHA256, "csv": CSV_SHA256,
                    "dp": DP_SHA256, "vf": VF_SHA256, "definition": DEFINITION_SHA256, "fine_map": FINE_MAP_SHA256,
                    "vol": VOL_SHA256}}
    try:
        for k, want in (("step0b", STEP0B_SHA256), ("csv", CSV_SHA256), ("dp", DP_SHA256), ("vf", VF_SHA256)):
            require_sha(paths[k], want, k)
        require_sha(a.o5, O5_SHA256, "O5")
        fm = load_fine_map(a.repo / "nd-unfolding", paths["definition"])
        v = load_vol()
        f139 = cells_of(load_o5(a.o5), fm, v)
        f135, d_first = load_step0b(paths["step0b"])
        dp, vf = json.loads(paths["dp"].read_text()), json.loads(paths["vf"].read_text())
        f_dp = vector(dp["f"], "data product f", positive=True)
        f_vf = vector(vf["f"], "V_F data product f", positive=True)
        C = load_csv(paths["csv"])
        rec["controls"] = {
            "f135_vs_data_product_f_max_rel": same(f135, f_dp, "f135 (step0b) against the data product's f"),
            "vf_f_vs_data_product_f_max_rel": same(f_vf, f_dp, "the V_F product's f against the data product's f"),
            "csv_vs_data_product_matrix_max_rel": same(C, matrix(dp["matrices"][CSV_NAME], CSV_NAME),
                                                       "the matrix CSV against fd_data_product.json"),
        }
        res = unfolded_check(f139, f135, d_first, np.sqrt(np.diag(C)))
        gate3 = {arm: {"matrix": name, **cellmax(f139, f_vf, matrix(vf["matrices"][name], name))}
                 for arm, name in ARMS.items()}
    except (OperandError, KeyError) as e:
        rec.update({"verdict": "OPERAND", "error": f"{type(e).__name__}: {e}"})
        a.out.write_text(json.dumps(rec, indent=1) + "\n")
        print(f"C-SIZE-UNFOLDED :: OPERAND {type(e).__name__}: {e}", flush=True)
        return 2
    rec.update(res)
    rec["gate3_eav_cellmax"] = gate3
    a.out.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"C-SIZE-UNFOLDED :: {rec['verdict']} {rec['n_pass']}/{N_CELLS} cells; eav-cellmax with "
          f"{gate3['with']['ceil2']} without {gate3['without']['ceil2']}", flush=True)
    return 0 if rec["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
