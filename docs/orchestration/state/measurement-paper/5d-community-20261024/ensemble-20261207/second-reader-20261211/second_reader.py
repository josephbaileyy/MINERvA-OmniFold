"""ENSEMBLE §7 item 2, the second reader: re-derive, by this file's own code, the 16 reporting cells and the
published-grid projection of one member from its stored files, and compare them with what the writer stored.

Independence. This file imports none of the writers' or graders' cell code (``ensemble_common``, ``s5e_trace``,
``s1_assemble``, ``s5p_stage1_inspect``, ``evw5d``, ``ll5d_b``, ``v2_f2d_grade``, ``fd_1b_score``); a test enforces
that. It takes its conventions from ENSEMBLE-DECLARATION.md §3 and §5 and from the stored files themselves:

* the grids. The union pT edges are §3.3's list. Our pT edges are those minus {0.075, 0.325, 0.475}; MINERvA's
  published pT edges are those minus {0.07, 0.33, 0.47}. The other four axes are pinned here (FINE_REST). Both grids
  must also hash to the side file's ``fine_edges_sha256`` and ``union_edges_sha256``;
* the 16 cells (R00-R15). Each fine cell goes, by its centre, into the one reporting cell whose ``box`` in the H2
  definition contains it, or into none. The map, as int32 little-endian, must hash to the definition's own
  ``fine_map_sha256_int32le``. U16 sums value × cell volume over a reporting cell's fine cells;
* the union histogram (§3.3). Rows are binned per axis, each bin [lo, hi) except the last, which also holds its upper
  edge. φ_f = xsec_flat_f · vol_f / Σ_{r∈f} w_r where xsec_flat_f ≠ 0, and 0 elsewhere;
  union_xsec_u = Σ_{r∈u} w_r φ_{f(r)} / vol_u;
* the published projection: the union density integrated over the three hadronic axes and over the union pT bins
  inside each published pT bin, divided by ΔpT · Δp∥ (14 × 16); and its 5D form per hadronic cell;
* the product identity (§5 C-LINK), recomputed from the product's own arrays and meta.

What it checks, each against 1e-12 in the writers' form max |x/ref − 1| (x exactly 0 where ref is 0), the reference
being the writer's stored value: C-LINK of the side file; the 16 cells from the side file against the product's (and
the xtrue pair); and, for (A) members with a column, the column's identity (C-ROW, C-LINK), the table's fine index,
the union re-derived from the rows against the side file, its 16 cells against the product's, and its published
projection (2D and 5D) against the side file's. A (B) member has no column: its projection is the side file's own,
not re-derived, and its record says ``scope: side-only``. See README.md for what a PASS can and cannot cover.

Per class, from the class manifest (``ensemble-class-manifest/2``, the class verifier's, parsed here by this file's
own code). Every file is read once, hashed, and parsed from those bytes; the digest must be the manifest's.
Each column's table is found among ``--tables`` by the column's ``table_sha256``; a table is read and binned once per
class.

    python3 -I -B second_reader.py --manifest M.tsv --expect-manifest-sha256 SHA --root DIR --kind A|B \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json [--tables T.npz ...] --out record.json

With ``--verdicts-only`` the record keeps each check's max_rel and verdict and omits the values (the 16 cells and the
projections), for a run on results whose values are not to be committed.

Exit 0: every member passed. 1: a member failed or was refused, or the class was refused (the record says which).
2: the record file exists. The record is written exclusively.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

SCHEMA = "ensemble-second-reader/1"
#: ENSEMBLE-DECLARATION.md §3.3, "The grid", the pT edges, as written there.
UNION_PT = (0.0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
OURS_ONLY = (0.07, 0.33, 0.47)          # our edges that MINERvA's do not have
PUBLISHED_ONLY = (0.075, 0.325, 0.475)  # MINERvA's edges that ours do not have
OUR_PT = tuple(x for x in UNION_PT if x not in PUBLISHED_ONLY)
PUB_PT = tuple(x for x in UNION_PT if x not in OURS_ONLY)
AXES = ("pt", "pz", "eavail", "q3", "W")
#: The fine grid's other four axes (s5p_stage1_inspect.FINE; a test checks they are equal). The fine pT axis is OUR_PT.
FINE_REST = ((1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0),
             (0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0),
             (0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0),
             (0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0))
#: ENSEMBLE-DECLARATION.md §5, the six per-run fields, removed from a product's meta before its identity is taken.
PER_RUN = ("slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "refinement.seconds", "peak_rss_kib")
DEFINITIONS = ("135", "139")
TRUTH = tuple(f"truth_{a}" for a in AXES)
DEFINITION_SHA256 = "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"
N_CELLS = 16
RTOL = 1e-12


class Refused(Exception):
    pass


# --------------------------------------------------------------------------------------------------------- files


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def load_npz(path: Path, expect_sha256: str | None = None) -> tuple[str, dict, dict]:
    """(sha256, arrays, meta) of an npz: its bytes are read ONCE, hashed, and parsed from those same bytes, so the
    digest is of what was parsed. No pickle. arrays keeps the ``meta`` member; meta is its JSON, or {}."""
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if expect_sha256 is not None and sha != expect_sha256:
        raise Refused(f"{path.name}: sha256 {sha}, expected {expect_sha256}")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    del raw
    meta = {}
    if "meta" in arrays:
        meta = json.loads(str(arrays["meta"]))
        if not isinstance(meta, dict):
            raise Refused(f"{path.name}: meta is not a JSON object")
    return sha, arrays, meta


def drop_dotted(meta: dict, dotted: str) -> None:
    head, _, rest = dotted.partition(".")
    if head in meta:
        if not rest:
            del meta[head]
        elif isinstance(meta[head], dict):
            drop_dotted(meta[head], rest)


def product_identity(arrays: dict) -> str:
    """C-LINK's product identity, by the declaration's definition (§5 C-LINK; the PER_RUN fields): every non-meta array
    as [name, dtype, shape, byte length] JSON, a NUL and its C-order bytes, in name order; then b"meta\\0" and the
    meta without the per-run fields as compact sorted JSON."""
    h = hashlib.sha256()
    for name in sorted(k for k in arrays if k != "meta"):
        a = np.ascontiguousarray(arrays[name])
        raw = a.tobytes()
        h.update(json.dumps([name, a.dtype.str, list(a.shape), len(raw)]).encode() + b"\0" + raw)
    if "meta" in arrays:
        meta = json.loads(str(arrays["meta"]))
        for f in PER_RUN:
            drop_dotted(meta, f)
        h.update(b"meta\0" + json.dumps(meta, sort_keys=True, separators=(",", ":")).encode())
    return h.hexdigest()


def digest_edges(edges) -> str:
    h = hashlib.sha256()
    for e in edges:
        a = np.ascontiguousarray(np.asarray(e, dtype="<f8"))
        h.update(np.asarray([a.size], dtype="<i8").tobytes())
        h.update(a.tobytes())
    return h.hexdigest()


# --------------------------------------------------------------------------------------------------------- grids


def bin_axis(x: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Bin index per value: [lo, hi) for every bin but the last, which is [lo, hi]; -1 outside."""
    x = np.asarray(x, np.float64)
    e = np.asarray(edges, np.float64)
    i = np.searchsorted(e, x, side="right") - 1
    i[x == e[-1]] = e.size - 2
    i[(x < e[0]) | (x > e[-1]) | ~np.isfinite(x)] = -1
    return i


def flat_bins(coords: np.ndarray, edges) -> np.ndarray:
    """C-order flat cell index of each row (rows x 5 coordinates), -1 if outside on any axis."""
    shape = tuple(len(e) - 1 for e in edges)
    per_axis = [bin_axis(coords[:, k], edges[k]) for k in range(len(edges))]
    inside = np.all(np.stack(per_axis) >= 0, axis=0)
    out = np.full(coords.shape[0], -1, np.int64)
    if inside.any():
        out[inside] = np.ravel_multi_index(tuple(p[inside] for p in per_axis), shape)
    return out


def cell_volume(edges) -> np.ndarray:
    """Cell volumes in the grid's shape (C order)."""
    v = np.ones(())
    for e in edges:
        v = np.multiply.outer(v, np.diff(np.asarray(e, np.float64)))
    return v


def grids(side_arrays: dict, side_meta: dict) -> tuple[list, list]:
    """(fine edges, union edges), each checked against the side file's recorded digests."""
    union = [np.asarray(side_arrays[f"union_edges_{k}"], np.float64) for k in range(5)]
    if not np.array_equal(union[0], np.asarray(UNION_PT)):
        raise Refused("the side file's union pT edges are not §3.3's")
    for k, want in enumerate(FINE_REST, start=1):
        if not np.array_equal(union[k], np.asarray(want)):
            raise Refused(f"the side file's {AXES[k]} edges are not the fine grid's")
    fine = [np.asarray(OUR_PT, np.float64)] + union[1:]
    for name, edges in (("fine", fine), ("union", union)):
        got = digest_edges(edges)
        if got != side_meta.get(f"{name}_edges_sha256"):
            raise Refused(f"the {name} edges hash to {got}, not the side file's {name}_edges_sha256")
    return fine, union


def union_parent(fine: list, union: list) -> np.ndarray:
    """For each union cell (flat), its parent fine cell (flat): the fine pT bin holding the union pT bin; the other
    four axes are shared."""
    u, f = union[0], fine[0]
    parent_pt = np.array([int(np.searchsorted(f, lo, side="right")) - 1 for lo in u[:-1]])
    if np.any(f[parent_pt] > u[:-1]) or np.any(f[parent_pt + 1] < u[1:]):
        raise Refused("a union pT bin is not inside one fine pT bin")
    ushape = tuple(len(e) - 1 for e in union)
    fshape = tuple(len(e) - 1 for e in fine)
    idx = np.unravel_index(np.arange(int(np.prod(ushape))), ushape)
    return np.ravel_multi_index((parent_pt[idx[0]],) + idx[1:], fshape)


# ------------------------------------------------------------------------------------------------- the 16 cells


def reporting_map(definition: Path, fine: list) -> np.ndarray:
    """Fine cell -> reporting cell (−1 = none), by fine-cell centre in each reporting cell's box; checked against the
    definition's own fine_map_sha256_int32le."""
    raw = definition.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DEFINITION_SHA256:
        raise Refused(f"the H2 definition is not {DEFINITION_SHA256}")
    d = json.loads(raw)
    cells = d["reporting_cells"]
    if int(d["n_reporting_cells"]) != N_CELLS or sorted(c["id"] for c in cells) != list(range(N_CELLS)):
        raise Refused("the H2 definition does not list R00-R15")
    shape = tuple(len(e) - 1 for e in fine)
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    centres = [0.5 * (fine[k][:-1] + fine[k][1:])[idx[k]] for k in range(5)]
    out = np.full(int(np.prod(shape)), -1, np.int64)
    for c in cells:
        inside = np.ones(out.size, bool)
        for k, a in enumerate(AXES):
            lo, hi = c["box"][a]
            inside &= (centres[k] >= lo) & (centres[k] < hi)
        if np.any(inside & (out >= 0)):
            raise Refused(f"reporting cell {c['id']} overlaps another")
        out[inside] = c["id"]
    got = hashlib.sha256(out.astype("<i4").tobytes()).hexdigest()
    if got != d["fine_map_sha256_int32le"]:
        raise Refused(f"the reporting map hashes to {got}, not the definition's fine_map_sha256_int32le")
    return out


def sixteen(values_flat: np.ndarray, vol_flat: np.ndarray, cell_of: np.ndarray) -> np.ndarray:
    """U16: per reporting cell, Σ value × volume over its cells."""
    keep = cell_of >= 0
    return np.bincount(cell_of[keep], weights=(values_flat * vol_flat)[keep], minlength=N_CELLS)


# -------------------------------------------------------------------------------------------- the row re-derivation


def load_rows(table: Path, fine: list, union: list) -> dict:
    """A table, read once and binned once onto both grids; shared by every member whose column names its sha256.
    Its sha256 is of the bytes parsed here."""
    sha, arrays, meta = load_npz(table)
    entry = np.asarray(arrays["entry"])
    if entry.dtype.kind not in "ui" or (entry.size and (entry.min() < 0 or entry.max() >= 2 ** 32)):
        raise Refused(f"{table.name}: entry is not uint32-representable")
    coords = np.stack([np.asarray(arrays[c], np.float64) for c in TRUTH], axis=1)
    fi = flat_bins(coords, fine)
    ui = flat_bins(coords, union)
    if np.any((fi >= 0) != (ui >= 0)):
        raise Refused(f"{table.name}: a row is inside one grid and outside the other")
    differ = int(np.count_nonzero(fi != np.asarray(arrays["fine_index"], np.int64)))
    return {"path": str(table), "sha256": sha, "meta": meta, "n_rows": int(entry.size),
            "entry_sha256": hashlib.sha256(entry.astype("<u4").tobytes()).hexdigest(),
            "grids_sha256": [digest_edges(fine), digest_edges(union)], "fi": fi.astype(np.int32),
            "ui": ui.astype(np.int32),
            "fine_index": {"rows": int(fi.size), "differ": differ, "pass": differ == 0}}


def union_from_rows(rows: dict, w, xsec_flat, fine, union) -> np.ndarray:
    """§3.3's union histogram from the table's rows and a column's weights, by this file's binning."""
    fi, ui = rows["fi"].astype(np.int64), rows["ui"].astype(np.int64)
    if w.shape != fi.shape:
        raise Refused(f"the column has {w.size} rows, the table {fi.size}")
    vol_f = cell_volume(fine).ravel()
    xs = np.asarray(xsec_flat, np.float64)
    inside = fi >= 0
    S = np.bincount(fi[inside], weights=w[inside], minlength=xs.size)
    carry = xs != 0
    if np.any(carry & (S == 0)):
        raise Refused(f"{int(np.count_nonzero(carry & (S == 0)))} fine cells have a value but no row weight")
    phi = np.zeros(xs.size)
    phi[carry] = xs[carry] * vol_f[carry] / S[carry]
    ushape = tuple(len(e) - 1 for e in union)
    H = np.bincount(ui[inside], weights=w[inside] * phi[fi[inside]], minlength=int(np.prod(ushape)))
    return H.reshape(ushape) / cell_volume(union)


# ------------------------------------------------------------------------------------------------ the projections


def published_2d(H: np.ndarray, union: list) -> np.ndarray:
    pub = np.asarray(PUB_PT, np.float64)
    integral = (np.asarray(H, np.float64) * cell_volume(union)).sum(axis=(2, 3, 4))
    which = np.searchsorted(pub, union[0][:-1], side="right") - 1
    out = np.zeros((pub.size - 1, integral.shape[1]))
    for j in range(integral.shape[0]):
        out[which[j]] += integral[j]
    return out / np.outer(np.diff(pub), np.diff(union[1]))


def published_5d(H: np.ndarray, union: list) -> np.ndarray:
    pub = np.asarray(PUB_PT, np.float64)
    integral = np.asarray(H, np.float64) * cell_volume(union)
    which = np.searchsorted(pub, union[0][:-1], side="right") - 1
    out = np.zeros((pub.size - 1,) + integral.shape[1:])
    for j in range(integral.shape[0]):
        out[which[j]] += integral[j]
    return out / cell_volume([pub] + list(union[1:]))


def compare(x, ref, rtol=RTOL) -> dict:
    """max |x/ref − 1| over elements where the reference is non-zero, the writers' form (evw5d.max_rel); x must be
    exactly 0 where ref is 0. The reference is the writer's stored value."""
    x = np.asarray(x, np.float64).ravel()
    ref = np.asarray(ref, np.float64).ravel()
    if x.shape != ref.shape:
        return {"pass": False, "why": f"shapes {x.shape} and {ref.shape}"}
    nz = ref != 0        # a NaN or inf anywhere makes worst NaN or inf, or is a stray value, and fails
    stray = int(np.count_nonzero(x[~nz] != 0))
    worst = float(np.max(np.abs(x[nz] / ref[nz] - 1))) if nz.any() else 0.0
    return {"max_rel": worst if not stray else float("inf"), "rtol": rtol, "n_nonzero": int(nz.sum()),
            "nonzero_where_reference_is_zero": stray, "pass": bool(not stray and worst <= rtol)}


# ------------------------------------------------------------------------------------------------------- one member


def read_member(side: Path, product: Path, definition: Path, column: Path | None = None,
                tables: dict | None = None, pins: dict | None = None) -> dict:
    """One member. tables maps a table's sha256 to load_rows' result (or to its Path, loaded on first use); the column's
    meta names its table by table_sha256. pins, if given, holds the expected sha256 of side, product and column: each
    is compared with the digest of the very bytes parsed."""
    pins = pins or {}
    rec = {"schema": SCHEMA, "inputs": {}, "checks": {}, "cells16": {}, "published_2d": {},
           "scope": "rows" if column is not None else "side-only"}
    if column is not None and not tables:
        raise Refused("a column needs its table")
    s_sha, s_arr, s_meta = load_npz(side, pins.get("side"))
    p_sha, p_arr, p_meta = load_npz(product, pins.get("product"))
    rec["inputs"]["side"] = {"path": str(side), "sha256": s_sha}
    rec["inputs"]["product"] = {"path": str(product), "sha256": p_sha}
    rec["inputs"]["definition"] = {"path": str(definition), "sha256": DEFINITION_SHA256}
    identity = product_identity(p_arr)
    rec["checks"]["C-LINK side"] = {"product_identity_sha256": identity,
                                    "pass": s_meta.get("product_identity_sha256") == identity}
    fine, union = grids(s_arr, s_meta)
    fshape = tuple(len(e) - 1 for e in fine)
    ushape = tuple(len(e) - 1 for e in union)
    xs = np.asarray(p_arr["xsec_flat"], np.float64).ravel()
    if xs.size != int(np.prod(fshape)):
        raise Refused(f"xsec_flat has {xs.size} cells, the fine grid {int(np.prod(fshape))}")
    U = np.asarray(s_arr["union_xsec"], np.float64)
    if U.shape != ushape:
        raise Refused(f"union_xsec has shape {U.shape}, the union grid {ushape}")
    cell_of = reporting_map(definition, fine)
    parent = union_parent(fine, union)
    cell_of_union = cell_of[parent]
    vol_f, vol_u = cell_volume(fine).ravel(), cell_volume(union).ravel()

    n_fine = int(np.prod(fshape))
    rec["checks"]["FINE-CELLS side vs product"] = compare(
        np.bincount(parent, weights=U.ravel() * vol_u, minlength=n_fine), xs * vol_f)
    c_prod = sixteen(xs, vol_f, cell_of)
    c_side = sixteen(U.ravel(), vol_u, cell_of_union)
    rec["cells16"] = {"product": c_prod.tolist(), "side": c_side.tolist()}
    rec["checks"]["CELLS-16 side vs product"] = compare(c_side, c_prod)
    p_side = published_2d(U, union)
    # side-only: these are the side file's own values, NOT re-derived (no rows; see the README, read 1's BLOCK)
    rec["published_2d"] = {"pt_edges": list(PUB_PT), "pz_edges": union[1].tolist(), "side": p_side.tolist()}

    if "xtrue_flat" in p_arr or "union_xtrue" in s_arr:
        if not ("xtrue_flat" in p_arr and "union_xtrue" in s_arr):
            raise Refused("one of xtrue_flat and union_xtrue is saved without the other")
        xt = np.asarray(p_arr["xtrue_flat"], np.float64).ravel()
        Ut = np.asarray(s_arr["union_xtrue"], np.float64)
        if Ut.shape != ushape or xt.size != n_fine:
            raise Refused("union_xtrue or xtrue_flat is not on the grids")
        rec["checks"]["FINE-CELLS xtrue side vs product"] = compare(
            np.bincount(parent, weights=Ut.ravel() * vol_u, minlength=n_fine), xt * vol_f)
        rec["cells16"]["product_xtrue"] = sixteen(xt, vol_f, cell_of).tolist()
        rec["cells16"]["side_xtrue"] = sixteen(Ut.ravel(), vol_u, cell_of_union).tolist()
        rec["checks"]["CELLS-16 xtrue side vs product"] = compare(rec["cells16"]["side_xtrue"],
                                                                  rec["cells16"]["product_xtrue"])
        rec["published_2d"]["side_xtrue"] = published_2d(Ut, union).tolist()

    if column is not None:
        c_sha, c_arr, c_meta = load_npz(column, pins.get("column"))
        rec["inputs"]["column"] = {"path": str(column), "sha256": c_sha}
        rows = tables.get(c_meta.get("table_sha256"))
        if rows is None:
            raise Refused(f"no table given has the column's table_sha256 {c_meta.get('table_sha256')}")
        if isinstance(rows, Path):
            rows = load_rows(rows, fine, union)
            if rows["sha256"] != c_meta["table_sha256"]:
                raise Refused(f"{rows['path']}: its parsed bytes are {rows['sha256']}, not the {c_meta['table_sha256']} "
                              f"it was found under")
            tables[c_meta["table_sha256"]] = rows
        if rows["grids_sha256"] != [digest_edges(fine), digest_edges(union)]:
            raise Refused("the table was binned on other grids than this side file's")
        rec["inputs"]["table"] = {"path": rows["path"], "sha256": rows["sha256"]}
        rec["checks"]["IDENTITY column"] = check_column(rows, c_arr, c_meta, identity, s_meta, fine)
        w = np.asarray(c_arr["w"], np.float64)
        rec["checks"]["FINE-INDEX"] = rows["fine_index"]
        H = union_from_rows(rows, w, xs, fine, union)
        rec["checks"]["UNION-ROWS rows vs side"] = compare(H, U)
        c_rows = sixteen(H.ravel(), vol_u, cell_of_union)
        rec["cells16"]["rows"] = c_rows.tolist()
        rec["checks"]["CELLS-16 rows vs product"] = compare(c_rows, c_prod)
        p_rows = published_2d(H, union)
        rec["published_2d"]["rows"] = p_rows.tolist()
        # the reference is the row-derived projection, as in the writer's C-UNION (b) (projected side vs direct rows)
        rec["checks"]["PUBLISHED-2D rows vs side"] = compare(p_side, p_rows)
        rec["checks"]["PUBLISHED-5D rows vs side"] = compare(published_5d(U, union), published_5d(H, union))
    rec["pass"] = all(c["pass"] for c in rec["checks"].values())
    return rec


def check_column(rows, c_arr, c_meta, identity: str, s_meta: dict, fine: list) -> dict:
    """C-ROW and C-LINK by this file's code; the column's dtype against its meta. A missing or malformed field fails;
    two absent fields never compare equal. The column's table_sha256 is the parsed table's by construction: the table
    is found under it, and one whose parsed bytes differ is refused (read_member)."""
    if set(c_arr) != {"w", "meta"}:
        raise Refused(f"the column holds {sorted(c_arr)}, not w and meta")
    w, t_meta = c_arr["w"], rows["meta"]
    got = {
        "n_rows": rows["n_rows"] == int(c_meta.get("n_rows", -1)) == int(w.size),
        "entry_sha256": rows["entry_sha256"] == c_meta.get("entry_sha256"),
        "definition": c_meta.get("definition") in DEFINITIONS and c_meta.get("definition") == t_meta.get("definition"),
        "input_npz_sha256": (is_hex64(c_meta.get("input_npz_sha256"))
                             and c_meta.get("input_npz_sha256") == t_meta.get("input_npz_sha256")),
        "dtype": str(w.dtype) == c_meta.get("dtype"),
        "product_identity_sha256": c_meta.get("product_identity_sha256") == identity,
        # the side file's own header names the same table, input and definition (it was written with them)
        "side_table_sha256": s_meta.get("table_sha256") == rows["sha256"],
        "side_input_npz_sha256": s_meta.get("input_npz_sha256") == t_meta.get("input_npz_sha256"),
        "side_definition": s_meta.get("definition") == t_meta.get("definition"),
        # the table's own header describes its own rows and the fine grid
        "table_n_rows": t_meta.get("n_rows") == rows["n_rows"],
        "table_entry_sha256": t_meta.get("entry_sha256") == rows["entry_sha256"],
        "table_edges_sha256": t_meta.get("edges_sha256") == digest_edges(fine),
    }
    return {"fields": got, "pass": all(got.values())}


# ---------------------------------------------------------------------------------------------------- one class

MANIFEST_SCHEMA = "ensemble-class-manifest/2"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")


def is_hex64(x) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def manifest_rows(raw: bytes, kind: str) -> list[dict]:
    """The class manifest's rows (the class verifier's format, read by this file's own parser). kind "A": every row has
    a column; "B": none has. A file (by path or by digest) named in two rows is refused."""
    if kind not in ("A", "B"):
        raise Refused(f"the kind is {kind!r}, not A or B")
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not text.endswith("\n") or "\r" in text or lines[0] != f"# {MANIFEST_SCHEMA}":
        raise Refused(f"the manifest does not start with '# {MANIFEST_SCHEMA}' or is not LF-terminated")
    if lines[1] != "\t".join(MANIFEST_COLUMNS):
        raise Refused("the manifest's header is not " + " ".join(MANIFEST_COLUMNS))
    rows, seen, files = [], set(), {}
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) != len(MANIFEST_COLUMNS):
            raise Refused(f"manifest line {n}: {len(cells)} cells")
        row = dict(zip(MANIFEST_COLUMNS, cells))
        if row["member"] in seen:
            raise Refused(f"manifest line {n}: {row['member']} is listed twice")
        seen.add(row["member"])
        for key in ("product_sha256", "side_sha256"):
            if not is_hex64(row[key]):
                raise Refused(f"manifest line {n}: {key} is not 64 hex")
        if (row["column"] == "-") != (row["column_sha256"] == "-") or not (
                row["column_sha256"] == "-" or is_hex64(row["column_sha256"])):
            raise Refused(f"manifest line {n}: column and column_sha256 do not agree")
        if (row["column"] != "-") != (kind == "A"):
            raise Refused(f"manifest line {n}: a ({kind}) member {'needs' if kind == 'A' else 'has no'} column")
        for key in ("product", "side", "column"):
            for named in (("path", row[key]), ("sha256", row[f"{key}_sha256"])):
                if named[1] != "-" and named in files:
                    raise Refused(f"manifest line {n}: its {key} {named[0]} is also line {files[named]}'s")
                files[named] = n
        rows.append(row)
    if not rows:
        raise Refused("the manifest lists no member")
    return rows


def under_root(root: Path, rel: str) -> Path:
    """rel as a regular file under root: relative, no '..', no symlink at any component."""
    parts = rel.split("/")
    if rel.startswith("/") or any(x in ("", ".", "..") for x in parts):
        raise Refused(f"{rel!r} is not a plain relative path")
    p = root
    for x in parts:
        p = p / x
        if p.is_symlink():
            raise Refused(f"{rel!r} passes through a symlink")
    if not p.is_file():
        raise Refused(f"{rel!r} is not a regular file under the root")
    return p


VALUES = ("cells16", "published_2d")
ATTESTED = "C-UNION(b) attested by writer, not re-derived"
DONE_SCHEMA_B = "ensemble-capture/1"      # ens_capture.SCHEMA_DONE
RUN_SCHEMA = "ensemble-run/1"             # the wrappers' run record


def strict_json(raw: bytes):
    """JSON with a repeated key refused (a repeated key would let two readers see two values)."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise Refused("a JSON object repeats a key")
        return dict(items)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)


def attest_union_b(root: Path, row: dict, member: dict) -> dict:
    """For a (B) member (the director's ruling, 2026-12-11): the writer's own capture-time C-UNION (b) verdict, read
    from its committed run record and bound to this member's files. Nothing is re-derived. The chain: the manifest's
    done marker (at done_sha256) -> its run_record (at the marker's own digest for it) -> the ONE side_files entry with
    this member's product_sha256 and side_sha256, whose product_identity_sha256 is the identity recomputed here ->
    controls.result_union_b PASS, and truth_union_b PASS exactly when the side file has a union_xtrue."""
    out = {"attested_by": "writer", "re_derived": False}
    if not is_hex64(row["done_sha256"]):
        raise Refused("a (B) member needs its done marker's sha256")
    done_path = under_root(root, row["done"])
    raw = done_path.read_bytes()
    out["done_sha256"] = hashlib.sha256(raw).hexdigest()
    if out["done_sha256"] != row["done_sha256"]:
        raise Refused(f"{row['done']}: sha256 {out['done_sha256']}, expected {row['done_sha256']}")
    done = strict_json(raw)
    rr = done.get("run_record") if isinstance(done, dict) else None
    if not (isinstance(rr, str) and done.get("schema") == DONE_SCHEMA_B and isinstance(done.get("products"), dict)):
        raise Refused(f"{row['done']}: not an {DONE_SCHEMA_B} done marker with a run record")
    parent = row["done"].rsplit("/", 1)[0] + "/" if "/" in row["done"] else ""
    raw = under_root(root, parent + rr).read_bytes()
    out["run_record_sha256"] = hashlib.sha256(raw).hexdigest()
    if out["run_record_sha256"] != done["products"].get(rr):
        raise Refused(f"{rr}: sha256 {out['run_record_sha256']}, the done marker lists {done['products'].get(rr)}")
    record = strict_json(raw)
    if not isinstance(record, dict) or record.get("schema") != RUN_SCHEMA:
        raise Refused(f"{rr}: not an {RUN_SCHEMA} run record")
    entries = [e for e in record.get("side_files") or [] if isinstance(e, dict)
               and e.get("product_sha256") == member["inputs"]["product"]["sha256"]
               and e.get("side_sha256") == member["inputs"]["side"]["sha256"]]
    if len(entries) != 1:
        raise Refused(f"{rr}: {len(entries)} side_files entries name this member's product and side file")
    e, has_truth = entries[0], "CELLS-16 xtrue side vs product" in member["checks"]
    controls = e.get("controls") if isinstance(e.get("controls"), dict) else {}
    out["fields"] = {
        "done_verdict": done.get("verdict") == "PASS",
        "run_verdict": record.get("verdict") == "PASS",
        "product_identity_sha256": e.get("product_identity_sha256") == member["checks"]["C-LINK side"]["product_identity_sha256"],
        "result_union_b": (controls.get("result_union_b") or {}).get("pass") is True,
        "truth_union_b": ((controls.get("truth_union_b") or {}).get("pass") is True) if has_truth
                         else "truth_union_b" not in controls,
    }
    out["writer_max_rel"] = {k: (controls.get(k) or {}).get("max_rel") for k in ("result_union_b", "truth_union_b")
                             if k in controls}
    out["pass"] = all(out["fields"].values())
    return out


def read_class(manifest: Path, expect_sha: str, root: Path, definition: Path, tables: list[Path], kind: str,
               verdicts_only: bool = False) -> dict:
    raw = manifest.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != expect_sha:
        raise Refused(f"the manifest is {got}, not the expected {expect_sha}")
    rows = manifest_rows(raw, kind)
    by_sha = {}
    for t in tables:
        by_sha.setdefault(file_sha256(t), t)
    rec = {"schema": SCHEMA + " class", "manifest": {"path": str(manifest), "sha256": got}, "root": str(root),
           "kind": kind, "definition": {"path": str(definition), "sha256": DEFINITION_SHA256,
                                        "note": "the bytes parsed are checked against this digest at each use"},
           "members": {}}
    identities = {}
    for row in rows:
        try:
            column = None if row["column"] == "-" else under_root(root, row["column"])
            pins = {k: row[f"{k}_sha256"] for k in ("side", "product", "column") if row[f"{k}_sha256"] != "-"}
            rec["members"][row["member"]] = read_member(
                under_root(root, row["side"]), under_root(root, row["product"]), definition, column, by_sha, pins)
            member = rec["members"][row["member"]]
            ident = member["checks"]["C-LINK side"]["product_identity_sha256"]
            if ident in identities:
                raise Refused(f"its product identity {ident} is also member {identities[ident]}'s")
            identities[ident] = row["member"]
            if kind == "B":
                member["checks"][ATTESTED] = attest_union_b(root, row, member)
                member["pass"] = all(c["pass"] for c in member["checks"].values())
            if verdicts_only:
                for key in VALUES:
                    rec["members"][row["member"]].pop(key)
        except (Refused, KeyError, ValueError, OSError) as exc:
            rec["members"][row["member"]] = {"pass": False, "refused": f"{type(exc).__name__}: {exc}"}
    rec["tables"] = [{"path": v["path"], "sha256": v["sha256"], "fine_index": v["fine_index"]}
                     for k, v in sorted(by_sha.items()) if isinstance(v, dict)]
    rec["n_members"] = len(rows)
    rec["scopes"] = {s: sum(m.get("scope") == s for m in rec["members"].values()) for s in ("rows", "side-only")}
    rec["values"] = "omitted (--verdicts-only)" if verdicts_only else "kept"
    rec["failed"] = sorted(k for k, v in rec["members"].items() if not v["pass"])
    rec["pass"] = not rec["failed"]
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--definition", type=Path, required=True)
    ap.add_argument("--kind", choices=("A", "B"), required=True,
                    help="A: every member has a column; B: none has (the class verifier's KIND)")
    ap.add_argument("--tables", type=Path, nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--verdicts-only", action="store_true",
                    help="keep each check's max_rel and verdict; omit the 16 cells and the projections")
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"REFUSED: {a.out} exists")
        return 2
    try:
        rec = read_class(a.manifest, a.expect_manifest_sha256, a.root, a.definition, a.tables, a.kind, a.verdicts_only)
    except (Refused, KeyError, ValueError, OSError) as exc:
        rec = {"schema": SCHEMA + " class", "pass": False, "refused": f"{type(exc).__name__}: {exc}"}
    with open(a.out, "x") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
        fh.write("\n")
    if "refused" in rec:
        print(f"second reader: REFUSED {rec['refused']}")
    else:
        print(f"second reader: {'PASS' if rec['pass'] else 'FAIL'} {rec['n_members'] - len(rec['failed'])} of "
              f"{rec['n_members']} members ({rec['scopes']['rows']} re-derived from rows, "
              f"{rec['scopes']['side-only']} side-only"
              # the attestation clause describes side-only members; with none, it would misstate an (A) class's scope
              + (f": 16 cells re-derived, {ATTESTED})" if rec["scopes"]["side-only"] else ")")
              + (f" failed {rec['failed']}" if rec["failed"] else ""))
    return 0 if rec["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
