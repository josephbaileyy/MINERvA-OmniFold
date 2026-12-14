#!/usr/bin/env python3
"""IMD readout: the inverse-muon-decay term for the comparison with Ref. [7] (director ruling (a'), 2026-12-10).

The 1,327 rows of ν_μ e⁻ → μ⁻ ν_e have no true q3, so they enter no fine cell and no union-grid side file
(ensemble_common.union_histogram uses fine_index >= 0 only). Ref. [7]'s definitions count IMD as signal
(../ref7-imd/README.md). This script turns one set of per-event unfolded weights into the IMD term on Ref. [7]'s
published (pT, p∥) grid. Each row contributes

    cm2_per_m2 * w_r / (flux[fine pT bin of r] * n_nucleons * data_pot),

and each published bin is divided by its area. That is the EVW5D cross-section formula (EVW5D constants.json
"formula") with completeness 1: on the EVW5D central, completeness is 0.99959-1.00037 on all 10,694 good cells.
The result is in cm^2 / (GeV/c)^2 per nucleon, the unit of Ref. [7]'s data release.

Rows are the committed list imd-rows.txt. Its sha256 as sorted little-endian int64 must equal
ROW_PINS["q3_undefined"] (imd-query/imd_remote.py). They are never selected by fine_index < 0, which also holds the
1,474 W-undefined rows. Each row must also carry the q3 sentinel (-9999), have fine_index < 0, and reproduce the
pinned float32 (pT, p∥) digest. The q3-sentinel population must be exactly these rows.

Sources (one per run):
  --evw5d WEIGHTS.npz --weights-sha S       an EVW5D-style weights.npz (truth_pt, truth_pz, truth_q3, fine_index,
                                            w_unfolded, entry), e.g. the EVW5D central;
  --table T.npz --table-sha S --column C.npz=SHA [...]
                                            a v2 kinematics table (ensemble-kinematics/1) and one or more per-event
                                            columns (ensemble-column/1) over its rows.
Always: --rows imd-rows.txt --constants CONSTANTS.npz --constants-sha S --out OUT.json

Exit: 0 OK; 2 usage; 3 refused (a control failed; no output is written). Writes only --out, which must not exist.
MEASURES: the IMD term per weight set. CANNOT AUTHORIZE: any change to a writer, product, pin or the note.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

SCHEMA = "imd-term/1"
SENTINEL = -9999.0
ROW_PIN = (1327, "d8482094f24c861579f8a56be6504d2b104b5236b3c37c2ea943b83a3414c6f9",
           "d812c221b3c8237fa6b49e774aeb9b1799d6afb0a9cb87386f73a9f141150628")
OUR_PT = (0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
PUB_PT = (0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
PUB_PZ = (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0)
TABLE_SCHEMA = "ensemble-kinematics/1"
COLUMN_SCHEMA = "ensemble-column/1"


class Refused(Exception):
    """A control failed: nothing is written."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def pinned(path: Path, digest: str) -> Path:
    got = sha256_file(path)
    if got != digest:
        raise Refused(f"{path} is {got}, not the pinned {digest}")
    return path


def read_meta(arr) -> dict:
    """ensemble_data.meta_array stores the meta as a 0-d string array holding JSON."""
    a = np.asarray(arr)
    if a.ndim != 0 or a.dtype.kind != "U":
        raise Refused("meta is not a 0-d string array")
    try:
        meta = json.loads(str(a))
    except (ValueError, TypeError) as e:
        raise Refused(f"meta is not JSON: {e}")
    if not isinstance(meta, dict):
        raise Refused("meta is not a JSON object")
    return meta


def load_rows(path: Path) -> np.ndarray:
    """The committed row list: one non-negative integer per line, strictly increasing, reproducing ROW_PIN."""
    text = path.read_text()
    lines = text.splitlines()
    if not text.endswith("\n") or any(not ln.isdigit() for ln in lines):
        raise Refused("the rows file must hold one non-negative integer per line")
    rows = np.asarray([int(ln) for ln in lines], dtype="<i8")
    if rows.size != ROW_PIN[0] or np.any(np.diff(rows) <= 0):
        raise Refused(f"the rows file has {rows.size} rows or is not strictly increasing")
    if hashlib.sha256(rows.tobytes()).hexdigest() != ROW_PIN[1]:
        raise Refused("the rows file does not reproduce ROW_PINS['q3_undefined']")
    return rows


def load_constants(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as c:
        need = ("edges_0", "edges_1", "flux", "n_nucleons", "data_pot", "cm2_per_m2")
        if any(k not in c.files for k in need):
            raise Refused("the constants file lacks one of " + ", ".join(need))
        k = {key: np.asarray(c[key], np.float64) for key in need}
    if not np.array_equal(k["edges_0"], np.asarray(OUR_PT)) or not np.array_equal(k["edges_1"], np.asarray(PUB_PZ)):
        raise Refused("the constants' pT or p∥ edges are not the fine grid's")
    if k["flux"].shape != (len(OUR_PT) - 1,) or not np.all(np.isfinite(k["flux"])) or np.any(k["flux"] <= 0):
        raise Refused("flux must be finite and positive, one value per fine pT bin")
    for key in ("n_nucleons", "data_pot"):
        if k[key].shape != () or not np.isfinite(k[key]) or k[key] <= 0:
            raise Refused(f"{key} must be a finite positive scalar")
    if k["cm2_per_m2"].shape != () or float(k["cm2_per_m2"]) != 1e4:
        raise Refused("cm2_per_m2 must be 1e4")
    return k


def check_rows(rows, pt, pz, q3, fine_index) -> None:
    """The pinned rows are exactly the q3-sentinel population, outside every fine cell, with the pinned (pT, p∥)."""
    n = pt.size
    if rows[-1] >= n:
        raise Refused(f"a pinned row ({int(rows[-1])}) lies beyond the {n} rows")
    if not np.all(q3[rows] == SENTINEL):
        raise Refused("a pinned row does not carry the q3 sentinel")
    if int(np.count_nonzero(q3 == SENTINEL)) != rows.size:
        raise Refused("the q3-sentinel population is not exactly the pinned rows")
    if not np.all(np.asarray(fine_index)[rows] < 0):
        raise Refused("a pinned row has a fine cell")
    pp = np.column_stack([pt[rows], pz[rows]]).astype("<f4")
    if hashlib.sha256(pp.tobytes()).hexdigest() != ROW_PIN[2]:
        raise Refused("the pinned rows' float32 (pT, p∥) do not reproduce ROW_PINS")


def bins(edges, x) -> np.ndarray:
    """The half-open bin [e_i, e_i+1) of each x, compared in float64. The truth columns are float32: a value whose bin
    changes when the edges are compared in float32 instead is refused, as its bin would hang on that convention."""
    e = np.asarray(edges, np.float64)
    b = np.searchsorted(e, x, side="right") - 1
    b32 = np.searchsorted(e.astype(np.float32), np.asarray(x, np.float32), side="right") - 1
    if np.any(b != b32):
        raise Refused("a pinned row's bin depends on whether the edges are compared in float32 or float64")
    return b


def imd_term(rows, pt, pz, w, k) -> dict:
    """The IMD density on Ref. [7]'s grid from the weights w at the pinned rows (completeness 1)."""
    pt_r = np.asarray(pt[rows], np.float64)
    pz_r = np.asarray(pz[rows], np.float64)
    w_r = np.asarray(w[rows], np.float64)
    if not np.all(np.isfinite(w_r)) or np.any(w_r < 0):
        raise Refused("a pinned row's weight is not finite and non-negative")
    pub_pt, pub_pz = np.asarray(PUB_PT), np.asarray(PUB_PZ)
    if np.any(pt_r < pub_pt[0]) or np.any(pt_r >= pub_pt[-1]) or np.any(pz_r < pub_pz[0]) or np.any(pz_r >= pub_pz[-1]):
        raise Refused("a pinned row lies outside the published (pT, p∥) grid")
    fine_ip = bins(OUR_PT, pt_r)
    contrib = k["cm2_per_m2"] * w_r / (k["flux"][fine_ip] * k["n_nucleons"] * k["data_pot"])
    ip = bins(pub_pt, pt_r)
    iz = bins(pub_pz, pz_r)
    shape = (len(PUB_PT) - 1, len(PUB_PZ) - 1)
    integral = np.zeros(shape)
    count = np.zeros(shape, np.int64)
    np.add.at(integral, (ip, iz), contrib)
    np.add.at(count, (ip, iz), 1)
    area = np.multiply.outer(np.diff(pub_pt), np.diff(pub_pz))
    return {"density_cm2_per_GeV2_per_nucleon": (integral / area).tolist(),
            "integral_cm2_per_nucleon": float(integral.sum()), "rows_per_bin": count.tolist(),
            "sum_w": float(w_r.sum()), "n_rows": int(rows.size)}


def from_evw5d(path: Path):
    with np.load(path, allow_pickle=False) as a:
        need = ("entry", "truth_pt", "truth_pz", "truth_q3", "fine_index", "w_unfolded")
        if any(k not in a.files for k in need):
            raise Refused("the weights file lacks one of " + ", ".join(need))
        d = {k: a[k] for k in need}
    if not np.array_equal(d["entry"], np.arange(d["entry"].size)):
        raise Refused("the weights file's entry is not its row position")
    return d


def table_and_columns(table: Path, columns: list) -> tuple:
    with np.load(table, allow_pickle=False) as a:
        need = ("entry", "truth_pt", "truth_pz", "truth_q3", "fine_index", "meta")
        if any(k not in a.files for k in need):
            raise Refused("the table lacks one of " + ", ".join(need))
        t = {k: a[k] for k in need}
    tmeta = read_meta(t.pop("meta"))
    if tmeta.get("schema") != TABLE_SCHEMA or tmeta.get("n_rows") != int(t["entry"].size):
        raise Refused("the table's schema or row count is not ensemble-kinematics/1's")
    entry_sha = hashlib.sha256(np.asarray(t["entry"]).astype("<u4").tobytes()).hexdigest()
    if tmeta.get("entry_sha256") != entry_sha:
        raise Refused("the table's entry digest differs from its meta")
    out = []
    for path, digest in columns:
        with np.load(pinned(path, digest), allow_pickle=False) as a:
            if sorted(a.files) != ["meta", "w"]:
                raise Refused(f"{path}: a column holds exactly w and meta")
            w, cmeta = a["w"], read_meta(a["meta"])
        if cmeta.get("schema") != COLUMN_SCHEMA or cmeta.get("n_rows") != int(t["entry"].size) \
                or cmeta.get("entry_sha256") != entry_sha or w.shape != t["entry"].shape:
            raise Refused(f"{path}: the column is not over this table's rows")
        if cmeta.get("dtype") != w.dtype.name:
            raise Refused(f"{path}: the column's dtype {w.dtype.name} is not its meta's {cmeta.get('dtype')}")
        # make_column writes 0 where the member's MC lacks a row (ensemble_common.make_column). A dumper-class member
        # (laterals, C_resp, run periods: s5p_input_dumps.py drops the sentinel rows) would give an IMD term of 0, so
        # it is refused here. Its IMD term is declared unvaried, taken from the central (director ruling, 2026-12-10).
        if cmeta.get("n_rows_present") != int(t["entry"].size) or cmeta.get("row_set_sha256") != entry_sha:
            raise Refused(f"{path}: the column lacks rows of the table (n_rows_present {cmeta.get('n_rows_present')}"
                          f" of {t['entry'].size}); a dumper-class member's IMD term is the central's, not computed")
        out.append((path, digest, w, cmeta))
    return t, tmeta, out


def run(args) -> dict:
    rows = load_rows(Path(args.rows))
    k = load_constants(pinned(Path(args.constants), args.constants_sha))
    res = {"schema": SCHEMA, "row_pin": list(ROW_PIN), "rows_file_sha256": sha256_file(Path(args.rows)),
           "constants_sha256": args.constants_sha, "published_pt": list(PUB_PT), "published_pz": list(PUB_PZ),
           "formula": "cm2_per_m2 * w / (flux[fine pT bin] * n_nucleons * data_pot) per row, / bin area; completeness 1",
           "terms": []}
    if args.evw5d:
        d = from_evw5d(pinned(Path(args.evw5d), args.weights_sha))
        check_rows(rows, d["truth_pt"], d["truth_pz"], d["truth_q3"], d["fine_index"])
        term = imd_term(rows, d["truth_pt"], d["truth_pz"], d["w_unfolded"], k)
        res["source"] = {"kind": "evw5d", "weights_sha256": args.weights_sha}
        res["terms"].append({"weights": "w_unfolded", **term})
    else:
        cols = []
        for spec in args.column:
            path, sep, digest = spec.rpartition("=")
            if not sep or len(digest) != 64:
                raise Refused(f"--column takes PATH=SHA256, not {spec}")
            cols.append((Path(path), digest))
        t, tmeta, columns = table_and_columns(pinned(Path(args.table), args.table_sha), cols)
        check_rows(rows, t["truth_pt"], t["truth_pz"], t["truth_q3"], t["fine_index"])
        res["source"] = {"kind": "ensemble", "table_sha256": args.table_sha, "definition": tmeta.get("definition")}
        for path, digest, w, cmeta in columns:
            res["terms"].append({"column": path.name, "column_sha256": digest,
                                 "definition": cmeta.get("definition"), **imd_term(rows, t["truth_pt"], t["truth_pz"], w, k)})
    return res


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rows", required=True)
    p.add_argument("--constants", required=True)
    p.add_argument("--constants-sha", required=True)
    p.add_argument("--evw5d")
    p.add_argument("--weights-sha")
    p.add_argument("--table")
    p.add_argument("--table-sha")
    p.add_argument("--column", action="append", default=[])
    p.add_argument("--out", required=True)
    try:
        a = p.parse_args(argv)
    except SystemExit:
        return 2
    evw = bool(a.evw5d or a.weights_sha)
    ens = bool(a.table or a.table_sha or a.column)
    if evw == ens or (evw and not (a.evw5d and a.weights_sha)) or (ens and not (a.table and a.table_sha and a.column)):
        print("usage: give either --evw5d with --weights-sha, or --table with --table-sha and --column", file=sys.stderr)
        return 2
    out = Path(a.out)
    if out.exists() or out.is_symlink():
        print(f"REFUSED: {out} exists", file=sys.stderr)
        return 3
    try:
        res = run(a)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    text = json.dumps(res, indent=1, allow_nan=False) + "\n"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    print(f"IMD-READOUT OK terms={len(res['terms'])} sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
