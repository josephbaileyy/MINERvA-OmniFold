"""ENSEMBLE §7 item 2, the second reader: re-derive, by this file's own code, the 16 reporting cells and the
published-grid projection of one member from its stored files, and compare them with what the writer stored.

Independence. This file imports none of the writers' or graders' cell code (``ensemble_common``, ``s5e_trace``,
``s1_assemble``, ``s5p_stage1_inspect``, ``evw5d``, ``ll5d_b``, ``v2_f2d_grade``, ``fd_1b_score``); a test enforces
that. It takes its conventions from ENSEMBLE-DECLARATION.md §3 and §5 and from the stored files themselves:

* the grids. The union pT edges are §3.3's list. Our pT edges are those minus {0.075, 0.325, 0.475}; MINERvA's
  published pT edges are those minus {0.07, 0.33, 0.47}. The other four axes are the side file's ``union_edges_1..4``.
  The fine and union edges must hash to the side file's ``fine_edges_sha256`` and ``union_edges_sha256``: sha256 over
  each axis as float64 little-endian, prefixed by its length as int64 little-endian;
* the 16 cells (R00-R15). Each fine cell goes, by its centre, into the one reporting cell whose ``box`` in the H2
  definition contains it, or into none. The resulting map, as int32 little-endian, must hash to the definition's own
  ``fine_map_sha256_int32le``. U16 sums value × cell volume over a reporting cell's fine cells;
* the union histogram (§3.3). A row's fine cell f and union cell u come from its five truth coordinates, binned per
  axis with each bin [lo, hi) except the last, which also holds its upper edge. φ_f = xsec_flat_f · vol_f / Σ_{r∈f} w_r
  where xsec_flat_f ≠ 0, and 0 elsewhere. union_xsec_u = Σ_{r∈u} w_r φ_{f(r)} / vol_u;
* the published projection: the union density integrated over the three hadronic axes and over the union pT bins
  inside each published pT bin, divided by ΔpT · Δp∥ (14 × 16); and, per hadronic cell, the 5D grid on the published
  pT edges (14 × 16 × 7 × 7 × 6).

What it checks, each against a named bound:

* IDENTITY. Every input file's sha256. The column's header (C-ROW, by this file's code): ``n_rows``, ``entry_sha256``
  (``entry`` as uint32 LE), ``table_sha256`` (the table file), and ``definition`` and ``input_npz_sha256`` equal the
  table meta's. The column's array dtype equals its meta's ``dtype``. The side file's and the column's
  ``product_identity_sha256`` are equal.
* FINE-INDEX. This file's fine index of every row equals the table's ``fine_index`` exactly.
* UNION-ROWS. The union histogram re-derived from the table and column equals the side file's ``union_xsec`` per cell,
  to 1e-12 relative (§3.3's re-sum; §5's C-UNION bound). Data classes only: they have a column.
* CELLS-16. U16 applied to the product's ``xsec_flat``, to the side file's ``union_xsec`` and, with a column, to the
  re-derived union. All three agree to 1e-12 relative per cell: φ_f re-sums to the fine cell for any row weights.
  The same holds for ``xtrue_flat`` against ``union_xtrue`` where the product saves one.
* PUBLISHED. The published projection from the side file and, with a column, from the re-derived union agree per bin to
  1e-12 relative. Both 2D and 5D are compared. The 2D values are written out for later comparisons (proj5d).

Per class, from the class manifest (``ensemble-class-manifest/2``, the class verifier's, parsed here by this file's
own code). Every file is checked against its manifest sha256 before it is read. Each column's table is found among
``--tables`` by the column's ``table_sha256``; a table is read and binned once per class.

    python3 -I -B second_reader.py --manifest M.tsv --expect-manifest-sha256 SHA --root DIR \
        --definition nd-unfolding/pv-ladder/readouts/h2_definition.json [--tables T.npz ...] --out record.json

With ``--verdicts-only`` the record keeps each check's max_rel and verdict and omits the values (the 16 cells and the
projections), for a run on results whose values are not to be committed.

Exit 0: every member passed. 1: a member failed or was refused, or the class was refused (the record says which).
2: the record file exists. The record is written exclusively.
"""
from __future__ import annotations

import argparse
import hashlib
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


def load_npz(path: Path) -> tuple[dict, dict]:
    """(arrays, meta) of an npz, with no pickle; meta is the JSON in its 0-d ``meta`` member, or {}."""
    with np.load(path, allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    meta = {}
    if "meta" in arrays:
        meta = json.loads(str(arrays.pop("meta")))
        if not isinstance(meta, dict):
            raise Refused(f"{path.name}: meta is not a JSON object")
    return arrays, meta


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
    """A table, read once and binned once onto both grids; shared by every member whose column names its sha256."""
    arrays, meta = load_npz(table)
    entry = np.asarray(arrays["entry"])
    if entry.dtype.kind not in "ui" or (entry.size and (entry.min() < 0 or entry.max() >= 2 ** 32)):
        raise Refused(f"{table.name}: entry is not uint32-representable")
    coords = np.stack([np.asarray(arrays[c], np.float64) for c in TRUTH], axis=1)
    fi = flat_bins(coords, fine)
    ui = flat_bins(coords, union)
    if np.any((fi >= 0) != (ui >= 0)):
        raise Refused(f"{table.name}: a row is inside one grid and outside the other")
    differ = int(np.count_nonzero(fi != np.asarray(arrays["fine_index"], np.int64)))
    return {"path": str(table), "sha256": file_sha256(table), "meta": meta, "n_rows": int(entry.size),
            "entry_sha256": hashlib.sha256(entry.astype("<u4").tobytes()).hexdigest(),
            "grids_sha256": [digest_edges(fine), digest_edges(union)], "fi": fi, "ui": ui,
            "fine_index": {"rows": int(fi.size), "differ": differ, "pass": differ == 0}}


def union_from_rows(rows: dict, w, xsec_flat, fine, union) -> np.ndarray:
    """§3.3's union histogram from the table's rows and a column's weights, by this file's binning."""
    fi, ui = rows["fi"], rows["ui"]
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


def compare(a, b, rtol=RTOL) -> dict:
    """Per-element relative difference |a − b| / max(|a|, |b|) over elements where either is non-zero."""
    a = np.asarray(a, np.float64).ravel()
    b = np.asarray(b, np.float64).ravel()
    if a.shape != b.shape:
        return {"pass": False, "why": f"shapes {a.shape} and {b.shape}"}
    scale = np.maximum(np.abs(a), np.abs(b))
    nz = scale > 0
    rel = np.zeros_like(scale)
    rel[nz] = np.abs(a - b)[nz] / scale[nz]
    worst = float(rel.max()) if rel.size else 0.0
    finite = bool(np.all(np.isfinite(a)) and np.all(np.isfinite(b)))
    return {"max_rel": worst, "rtol": rtol, "n_nonzero": int(nz.sum()), "pass": finite and worst <= rtol}


# ------------------------------------------------------------------------------------------------------- one member


def read_member(side: Path, product: Path, definition: Path, column: Path | None = None,
                tables: dict | None = None) -> dict:
    """One member. tables maps a table's sha256 to load_rows' result (or to its Path, loaded on first use); the column's
    meta names its table by table_sha256."""
    rec = {"schema": SCHEMA, "inputs": {}, "checks": {}, "cells16": {}, "published_2d": {}}
    for name, p in (("side", side), ("product", product), ("definition", definition), ("column", column)):
        if p is not None:
            rec["inputs"][name] = {"path": str(p), "sha256": file_sha256(p)}
    if column is not None and not tables:
        raise Refused("a column needs its table")
    s_arr, s_meta = load_npz(side)
    p_arr, p_meta = load_npz(product)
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

    c_prod = sixteen(xs, vol_f, cell_of)
    c_side = sixteen(U.ravel(), vol_u, cell_of_union)
    rec["cells16"] = {"product": c_prod.tolist(), "side": c_side.tolist()}
    rec["checks"]["CELLS-16 side vs product"] = compare(c_side, c_prod)
    p_side = published_2d(U, union)
    rec["published_2d"] = {"pt_edges": list(PUB_PT), "pz_edges": union[1].tolist(), "side": p_side.tolist()}

    if "xtrue_flat" in p_arr or "union_xtrue" in s_arr:
        if not ("xtrue_flat" in p_arr and "union_xtrue" in s_arr):
            raise Refused("one of xtrue_flat and union_xtrue is saved without the other")
        xt = np.asarray(p_arr["xtrue_flat"], np.float64).ravel()
        Ut = np.asarray(s_arr["union_xtrue"], np.float64)
        rec["cells16"]["product_xtrue"] = sixteen(xt, vol_f, cell_of).tolist()
        rec["cells16"]["side_xtrue"] = sixteen(Ut.ravel(), vol_u, cell_of_union).tolist()
        rec["checks"]["CELLS-16 xtrue side vs product"] = compare(rec["cells16"]["side_xtrue"],
                                                                  rec["cells16"]["product_xtrue"])
        rec["published_2d"]["side_xtrue"] = published_2d(Ut, union).tolist()

    if column is not None:
        c_arr, c_meta = load_npz(column)
        rows = tables.get(c_meta.get("table_sha256"))
        if rows is None:
            raise Refused(f"no table given has the column's table_sha256 {c_meta.get('table_sha256')}")
        if isinstance(rows, Path):
            rows = tables[c_meta["table_sha256"]] = load_rows(rows, fine, union)
        if rows["grids_sha256"] != [digest_edges(fine), digest_edges(union)]:
            raise Refused("the table was binned on other grids than this side file's")
        rec["inputs"]["table"] = {"path": rows["path"], "sha256": rows["sha256"]}
        rec["checks"]["IDENTITY column"] = check_column(rows, c_arr, c_meta, s_meta)
        w = np.asarray(c_arr["w"], np.float64)
        rec["checks"]["FINE-INDEX"] = rows["fine_index"]
        H = union_from_rows(rows, w, xs, fine, union)
        rec["checks"]["UNION-ROWS rows vs side"] = compare(H, U)
        c_rows = sixteen(H.ravel(), vol_u, cell_of_union)
        rec["cells16"]["rows"] = c_rows.tolist()
        rec["checks"]["CELLS-16 rows vs product"] = compare(c_rows, c_prod)
        p_rows = published_2d(H, union)
        rec["published_2d"]["rows"] = p_rows.tolist()
        rec["checks"]["PUBLISHED-2D rows vs side"] = compare(p_rows, p_side)
        rec["checks"]["PUBLISHED-5D rows vs side"] = compare(published_5d(H, union), published_5d(U, union))
    rec["pass"] = all(c["pass"] for c in rec["checks"].values())
    return rec


def check_column(rows, c_arr, c_meta, s_meta) -> dict:
    """C-ROW and C-LINK by this file's code; the column's dtype against its meta."""
    if set(c_arr) != {"w"}:
        raise Refused(f"the column holds {sorted(c_arr)}, not w and meta")
    w, t_meta = c_arr["w"], rows["meta"]
    got = {
        "n_rows": rows["n_rows"] == int(c_meta.get("n_rows", -1)) == int(w.size),
        "entry_sha256": rows["entry_sha256"] == c_meta.get("entry_sha256"),
        "table_sha256": rows["sha256"] == c_meta.get("table_sha256"),
        "definition": c_meta.get("definition") == t_meta.get("definition"),
        "input_npz_sha256": c_meta.get("input_npz_sha256") == t_meta.get("input_npz_sha256"),
        "dtype": str(w.dtype) == c_meta.get("dtype"),
        "product_identity_sha256": c_meta.get("product_identity_sha256") == s_meta.get("product_identity_sha256"),
    }
    return {"fields": got, "pass": all(got.values())}


# ---------------------------------------------------------------------------------------------------- one class

MANIFEST_SCHEMA = "ensemble-class-manifest/2"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")


def is_hex64(x: str) -> bool:
    return len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def manifest_rows(raw: bytes) -> list[dict]:
    """The class manifest's rows (the class verifier's format, read by this file's own parser)."""
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not text.endswith("\n") or "\r" in text or lines[0] != f"# {MANIFEST_SCHEMA}":
        raise Refused(f"the manifest does not start with '# {MANIFEST_SCHEMA}' or is not LF-terminated")
    if lines[1] != "\t".join(MANIFEST_COLUMNS):
        raise Refused("the manifest's header is not " + " ".join(MANIFEST_COLUMNS))
    rows, seen = [], set()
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


def pinned(root: Path, rel: str, sha: str) -> Path:
    p = under_root(root, rel)
    got = file_sha256(p)
    if got != sha:
        raise Refused(f"{rel}: sha256 {got}, the manifest says {sha}")
    return p


VALUES = ("cells16", "published_2d")


def read_class(manifest: Path, expect_sha: str, root: Path, definition: Path, tables: list[Path],
               verdicts_only: bool = False) -> dict:
    raw = manifest.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != expect_sha:
        raise Refused(f"the manifest is {got}, not the expected {expect_sha}")
    rows = manifest_rows(raw)
    by_sha = {}
    for t in tables:
        by_sha.setdefault(file_sha256(t), t)
    rec = {"schema": SCHEMA + " class", "manifest": {"path": str(manifest), "sha256": got}, "root": str(root),
           "definition": {"path": str(definition), "sha256": file_sha256(definition)}, "members": {}}
    for row in rows:
        try:
            column = None if row["column"] == "-" else pinned(root, row["column"], row["column_sha256"])
            rec["members"][row["member"]] = read_member(
                pinned(root, row["side"], row["side_sha256"]), pinned(root, row["product"], row["product_sha256"]),
                definition, column, by_sha)
            if verdicts_only:
                for key in VALUES:
                    rec["members"][row["member"]].pop(key)
        except (Refused, KeyError, ValueError, OSError) as exc:
            rec["members"][row["member"]] = {"pass": False, "refused": f"{type(exc).__name__}: {exc}"}
    rec["tables"] = [{"path": v["path"], "sha256": k, "fine_index": v["fine_index"]}
                     for k, v in sorted(by_sha.items()) if isinstance(v, dict)]
    rec["n_members"] = len(rows)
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
    ap.add_argument("--tables", type=Path, nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--verdicts-only", action="store_true",
                    help="keep each check's max_rel and verdict; omit the 16 cells and the projections")
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"REFUSED: {a.out} exists")
        return 2
    try:
        rec = read_class(a.manifest, a.expect_manifest_sha256, a.root, a.definition, a.tables, a.verdicts_only)
    except (Refused, KeyError, ValueError, OSError) as exc:
        rec = {"schema": SCHEMA + " class", "pass": False, "refused": f"{type(exc).__name__}: {exc}"}
    with open(a.out, "x") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
        fh.write("\n")
    if "refused" in rec:
        print(f"second reader: REFUSED {rec['refused']}")
    else:
        print(f"second reader: {'PASS' if rec['pass'] else 'FAIL'} {rec['n_members'] - len(rec['failed'])} of "
              f"{rec['n_members']} members" + (f" failed {rec['failed']}" if rec["failed"] else ""))
    return 0 if rec["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
