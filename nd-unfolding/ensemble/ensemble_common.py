#!/usr/bin/env python3
"""ENSEMBLE: the shared helpers of every ensemble wrapper (ENSEMBLE-DECLARATION.md §3 and §5, 2026-12-07).

A wrapper runs a bound writer's ``main`` unchanged under pass-through wrappers. It then writes the following beside
the writer's own product:

* a UNION-GRID side file, for every product. It holds the unfolded result, and for a pseudo-experiment the truth, on
  a muon grid holding both our pT edges and MINERvA's published ones. The p∥ edges and the three hadronic fine edges
  are ours, unchanged.
* for a data unfolding only, ONE per-event weight column over the shared kinematics file's rows.

The estimator, its fine grid and its per-cell completeness are untouched. Each row carries its own fine cell's
correction, phi_f = xsec_flat_f * vol_f / sum_{rows in f} w (the proj5d tool's construction, in a form that needs no
per-writer constants). So the union histogram re-sums exactly to the fine grid (C-UNION (a)). The within-cell
approximation at the three shifted pT edges is what closure on the published edges then measures.

The tools here import only numpy (and run git for C-INPUT's receipts). A wrapper passes in the writer's ``flat_index`` (s5e_trace.flat_index) so that its
binning convention (last edge inclusive) is the estimator's own.

MEASURES: nothing by itself. CANNOT AUTHORIZE: any change to a writer, a product or a reported number.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

SCHEMA_UNION = "ensemble-union/1"
SCHEMA_COLUMN = "ensemble-column/1"
# the truth definitions a kinematics table, column or side file is written under (declaration §0.1, DEF)
DEFINITIONS = ("135", "139")
OUR_PT = (0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
PUB_PT = (0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
UNION_PT = tuple(sorted(set(OUR_PT) | set(PUB_PT)))      # 18 edges, 17 bins
# the three shifted edges split these of OUR pT bins into two union slivers (ENSEMBLE-DECLARATION.md §5, C-UNION)
SLIVER_PAIRS = ((0.07, 0.075, 0.15), (0.25, 0.325, 0.33), (0.47, 0.475, 0.55))
# meta fields that differ on a perfect rerun (the s5p recovery criterion; ess_capture.PER_RUN; refinement.seconds and
# peak_rss_kib as the LL5D rc-129 rerun recorded them)
PER_RUN = ("slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "refinement.seconds", "peak_rss_kib")
UNION_RTOL = 1e-12
# C-F per non-zero fine cell, by stored dtype. float64 is EVW5D's FLOW_RTOL (1e-12), the bound for a per-row
# re-sum in another order than the driver's histogramdd (2.83e-14 measured on the central result, premise receipt);
# float32 is 18x the measured float32 effect (5.50e-8, receipts/f32).
F_RTOL = {"float64": 1e-12, "float32": 1e-6}
# C-F on the 16 cells: float64 is EVW5D's F_RTOL (1e-14); float32 is 30x the measured effect (3.08e-11).
F16_RTOL = {"float64": 1e-14, "float32": 1e-9}


class Refused(Exception):
    """A control or a premise failed: the caller writes STOP.json and no side file or column."""


class DryRunStop(BaseException):
    """ENS_DRY_RUN's stop at the writer's first estimator step (LR's spec (a), the director, 2026-12-09). A
    BaseException, so neither a writer's nor a wrapper's ``except Exception`` takes it, and not one of the STOP errors:
    only ``ens_capture.call_writer`` catches it. ``step`` is the hook that fired."""

    def __init__(self, step: str):
        super().__init__(step)
        self.step = step


# ----------------------------------------------------------------------------------------------- digests and files


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


NOATIME = getattr(os, "O_NOATIME", 0)
NEED_NOATIME = sys.platform.startswith("linux")     # where the jobs run: never a silent plain read there


def open_noatime(p: Path):
    """A binary file object on ``p`` opened O_RDONLY | O_NOATIME, for a wrapper's own reads of a SHARED input: a plain
    read moves the input's atime under a sibling member's atime guard (LL5D re-smoke 3, 2026-12-11: each member's
    recheck_inputs re-hashed of_inputs_5d.npz plainly after its writer ended, and the two members still running
    exited 8). On Linux a python without os.O_NOATIME refuses; an EPERM (a file the caller does not own) is raised,
    never retried as a plain read. Off Linux (the laptop's tests) the flag does not exist and the read is plain."""
    if NEED_NOATIME and not NOATIME:
        raise Refused("no os.O_NOATIME on Linux: refusing a plain read of a shared input")
    return os.fdopen(os.open(p, os.O_RDONLY | NOATIME), "rb")


def sha256_file_noatime(p: Path) -> str:
    """sha256_file through open_noatime."""
    h = hashlib.sha256()
    with open_noatime(p) as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def read_bytes_noatime(p: Path) -> bytes:
    """Path.read_bytes through open_noatime."""
    with open_noatime(p) as fh:
        return fh.read()


def edges_sha256(edges) -> str:
    """sha256 over the edges as float64 little-endian, axis by axis, each prefixed by its length (int64 LE)."""
    h = hashlib.sha256()
    for e in edges:
        a = np.asarray(e, "<f8")
        h.update(np.int64(a.size).astype("<i8").tobytes())
        h.update(a.tobytes())
    return h.hexdigest()


def entry_sha256(entry) -> str:
    """The C-ROW digest of a shared entry column: its bytes as uint32 little-endian."""
    a = np.asarray(entry)
    if a.dtype.kind not in "ui" or (a.size and (int(a.min()) < 0 or int(a.max()) >= 2 ** 32)):
        raise Refused("entry is not a uint32-representable integer column")
    return sha256_bytes(a.astype("<u4").tobytes())


def write_npz_x(path: Path, arrays: dict) -> str:
    """np.savez into a NEW file (refuses an existing one); returns the sha256 of the bytes written."""
    with open(path, "xb") as fh:
        np.savez(fh, **arrays)
    return sha256_file(path)


def read_npz_hashed(path: Path) -> tuple[str, dict]:
    """Parse an npz from the very bytes hashed (allow_pickle off)."""
    import io
    raw = Path(path).read_bytes()
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return sha256_bytes(raw), {k: np.array(z[k]) for k in z.files}


def write_json_atomic(path: Path, obj) -> None:
    """Write-then-rename, as evw5d.done and ess_capture.write_json."""
    tmp = Path(str(path) + f".partial-{os.getpid()}")
    with open(tmp, "x") as fh:
        fh.write(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------------- the union grid


def union_edges(fine_edges) -> list:
    """The union grid: UNION_PT, then the fine grid's own p∥ and three hadronic edges. The fine pT edges must be ours,
    so that every union pT bin lies inside exactly one fine pT bin."""
    fe = [np.asarray(e, float) for e in fine_edges]
    if len(fe) != 5:
        raise Refused(f"the fine grid has {len(fe)} axes, not 5")
    if not np.array_equal(fe[0], np.asarray(OUR_PT)):
        raise Refused("the fine grid's pT edges are not ours (0.07/0.33/0.47)")
    return [np.asarray(UNION_PT, float)] + fe[1:]


def union_to_fine_pt(uedges, fine_edges) -> np.ndarray:
    """For each union pT bin, the index of the fine pT bin that contains it (refuses if one straddles)."""
    u, f = np.asarray(uedges[0], float), np.asarray(fine_edges[0], float)
    lo = np.searchsorted(f, u[:-1], side="right") - 1
    hi = np.searchsorted(f, u[1:], side="left") - 1
    if np.any(lo != hi) or np.any(lo < 0) or np.any(lo >= f.size - 1):
        raise Refused("a union pT bin straddles a fine pT edge")
    return lo


def volume(edges) -> np.ndarray:
    """The outer product of bin widths, C order, in the grid's shape."""
    widths = [np.diff(np.asarray(e, float)) for e in edges]
    v = widths[0]
    for w in widths[1:]:
        v = np.multiply.outer(v, w)
    return v


def cell_factors(w, fine_index, xsec_flat, vol_flat, good_flat=None) -> np.ndarray:
    """phi_f = xsec_flat_f * vol_f / S_f, where S_f is the sum of w over the rows in fine cell f.

    phi is 0 where xsec_flat_f is 0. A cell with xsec_flat_f != 0 but S_f == 0 cannot carry its value on rows, so it
    is refused. good_flat, if given, zeroes cells outside the estimator's good mask, which must already be 0 in
    xsec_flat."""
    w = np.asarray(w, np.float64)
    fi = np.asarray(fine_index, np.int64)
    xs = np.asarray(xsec_flat, np.float64)
    vol = np.asarray(vol_flat, np.float64)
    inside = fi >= 0
    S = np.bincount(fi[inside], weights=w[inside], minlength=xs.size)
    if S.size != xs.size:
        raise Refused("a fine index exceeds the grid")
    nz = xs != 0
    if good_flat is not None and np.any(nz & ~np.asarray(good_flat, bool)):
        raise Refused("xsec_flat is non-zero outside the good mask")
    if np.any(nz & (S == 0)):
        raise Refused(f"{int((nz & (S == 0)).sum())} fine cells have a value but no row weight")
    phi = np.zeros(xs.size)
    phi[nz] = xs[nz] * vol[nz] / S[nz]
    return phi


def union_histogram(coords, w, fine_index, xsec_flat, fine_edges, flat_index, good_flat=None) -> tuple[np.ndarray, list]:
    """The union-grid density: sum over rows of phi_{f(r)} w_r in each union cell, divided by the union cell volume.

    coords: (rows, 5) truth coordinates in the fine grid's axis order; w: the rows' weights (w_unfolded for the
    result; the experiment's truth weights for the truth); fine_index: each row's fine cell (-1 outside)."""
    fe = [np.asarray(e, float) for e in fine_edges]
    ue = union_edges(fe)
    vol_f = volume(fe).ravel(order="C")
    phi = cell_factors(w, fine_index, xsec_flat, vol_f, good_flat)
    fi = np.asarray(fine_index, np.int64)
    ui = np.asarray(flat_index(np.asarray(coords), ue), np.int64)
    rows = (fi >= 0) & (ui >= 0)
    if np.any((fi >= 0) & (ui < 0)):
        raise Refused("a row inside the fine grid falls outside the union grid")
    contrib = np.zeros(fi.size)
    contrib[rows] = np.asarray(w, np.float64)[rows] * phi[fi[rows]]
    shape = tuple(len(e) - 1 for e in ue)
    H = np.bincount(ui[rows], weights=contrib[rows], minlength=int(np.prod(shape))).reshape(shape)
    return H / volume(ue), ue


def check_union(H, ue, xsec_flat, fine_edges) -> dict:
    """C-UNION (a): the union histogram x volume, summed over the union pT bins inside each fine pT bin (the three
    sliver pairs and every unsplit bin), equals xsec_flat x vol of the same unfolding, bin by bin over (p∥, Eavail,
    q3, W), to UNION_RTOL relative (exact zero where the fine value is zero)."""
    fe = [np.asarray(e, float) for e in fine_edges]
    fshape = tuple(len(e) - 1 for e in fe)
    fine = np.asarray(xsec_flat, np.float64).reshape(fshape) * volume(fe)
    m = union_to_fine_pt(ue, fe)
    U = np.asarray(H, np.float64) * volume(ue)
    agg = np.zeros(fshape)
    np.add.at(agg, m, U)
    nz = fine != 0
    rel = np.abs(agg[nz] / fine[nz] - 1) if nz.any() else np.zeros(0)
    zero_ok = bool(np.all(agg[~nz] == 0))
    pairs = {}
    for lo, mid, hi in SLIVER_PAIRS:
        k = int(np.searchsorted(fe[0], lo))
        sel = nz[k]
        r = np.abs(agg[k][sel] / fine[k][sel] - 1) if sel.any() else np.zeros(0)
        pairs[f"[{lo:g},{mid:g})+[{mid:g},{hi:g})"] = float(r.max()) if r.size else 0.0
    out = {"max_rel": float(rel.max()) if rel.size else 0.0, "zero_cells_exact": zero_ok,
           "sliver_pairs_max_rel": pairs, "n_nonzero_fine_cells": int(nz.sum()), "rtol": UNION_RTOL}
    out["pass"] = bool(out["max_rel"] <= UNION_RTOL and zero_ok)
    return out


def project_pt_pz(H, ue, pt_edges) -> np.ndarray:
    """The union density projected onto a (pT, p∥) grid whose pT edges are a subset of the union's: the
    integral over the hadronic axes and the union pT bins inside each target bin, divided by ΔpT·Δp∥."""
    u = np.asarray(ue[0], float)
    t = np.asarray(pt_edges, float)
    if not np.all(np.isin(t, u)):
        raise Refused("the target pT edges are not union edges")
    U = (np.asarray(H, np.float64) * volume(ue)).sum(axis=(2, 3, 4))        # (17, 16) integrals
    which = np.searchsorted(t, u[:-1], side="right") - 1
    out = np.zeros((t.size - 1, U.shape[1]))
    np.add.at(out, which, U)
    return out / np.outer(np.diff(t), np.diff(np.asarray(ue[1], float)))


# ------------------------------------------------------------------------------------------------ weight columns


def make_column(shared_entry, entry, w, dtype: str) -> np.ndarray:
    """One weight column over the shared kinematics file's rows: row k gets w of the unfolding row whose entry equals
    shared_entry[k], and 0 where the unfolding's MC has no such row. Refuses an unfolding row with no shared row."""
    se = np.asarray(shared_entry, np.int64)
    e = np.asarray(entry, np.int64)
    if se.size and np.any(np.diff(se) <= 0):
        raise Refused("the shared entry column is not strictly increasing")
    if e.size and np.any(np.diff(e) <= 0):
        raise Refused("the unfolding's entry column is not strictly increasing")
    pos = np.searchsorted(se, e)
    if np.any(pos >= se.size) or np.any(se[np.minimum(pos, se.size - 1)] != e):
        raise Refused("an unfolding row has no row in the shared kinematics file")
    col = np.zeros(se.size, np.float64)
    col[pos] = np.asarray(w, np.float64)
    if dtype not in F_RTOL:
        raise Refused(f"dtype {dtype} is not declared")
    return col.astype(dtype)


def column_meta(shared_entry, entry, dtype: str, **fields) -> dict:
    return {"schema": SCHEMA_COLUMN, "n_rows": int(np.asarray(shared_entry).size),
            "entry_sha256": entry_sha256(shared_entry),
            "row_set_sha256": sha256_bytes(np.sort(np.asarray(entry, np.int64)).astype("<u4").tobytes()),
            "n_rows_present": int(np.asarray(entry).size), "dtype": dtype, **fields}


def check_entry(meta: dict, shared_entry) -> None:
    """The row count and entry digest in meta are this entry column's."""
    if int(meta.get("n_rows", -1)) != int(np.asarray(shared_entry).size):
        raise Refused(f"C-ROW: the meta has n_rows {meta.get('n_rows')}, the kinematics file "
                      f"{np.asarray(shared_entry).size}")
    if meta.get("entry_sha256") != entry_sha256(shared_entry):
        raise Refused("C-ROW: the meta's entry_sha256 is not the kinematics file's")


def _is_sha256(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def check_row(meta: dict, table_meta: dict, table_sha256: str, shared_entry) -> None:
    """C-ROW, on every read of a weight column: it was written against THIS kinematics table. Equal entries are not
    enough: the 139 patch can change truth E_avail and keep the same selected rows (second read 3, finding 4), so the
    definition, the signal dump's digest and the table file's own digest must match too. Missing or malformed digests
    are refused, never compared as equal."""
    check_entry(meta, shared_entry)
    check_entry(table_meta, shared_entry)
    for name, value in (("input_npz_sha256", meta.get("input_npz_sha256")),
                        ("table input_npz_sha256", table_meta.get("input_npz_sha256")),
                        ("table_sha256", meta.get("table_sha256")), ("the table file's sha256", table_sha256)):
        if not _is_sha256(value):
            raise Refused(f"C-ROW: {name} is not a sha256: {value!r}")
    definition = meta.get("definition")
    if definition not in DEFINITIONS or definition != table_meta.get("definition"):
        raise Refused(f"C-ROW: definition {definition!r} is not the table's {table_meta.get('definition')!r}")
    if meta.get("input_npz_sha256") != table_meta.get("input_npz_sha256"):
        raise Refused("C-ROW: the input_npz_sha256 is not the table's")
    if meta.get("table_sha256") != table_sha256:
        raise Refused("C-ROW: the table_sha256 is not this table file's")


def check_f(column, dtype: str, rehist, xsec_flat, cells) -> dict:
    """C-F for a stored column: ``rehist(col64)`` returns the fine-grid result the driver would make from the
    stored weights widened to float64. It must equal the unfolding's xsec_flat to F_RTOL[dtype] per non-zero cell,
    and its 16 cell integrals ``cells(x)`` to F16_RTOL[dtype]."""
    x = np.asarray(rehist(np.asarray(column).astype(np.float64)), np.float64).ravel(order="C")
    ref = np.asarray(xsec_flat, np.float64).ravel(order="C")
    nz = ref != 0
    rel = float(np.max(np.abs(x[nz] / ref[nz] - 1))) if nz.any() else 0.0
    c_x, c_ref = np.asarray(cells(x), float), np.asarray(cells(ref), float)
    rel16 = float(np.max(np.abs(c_x / c_ref - 1)))
    out = {"dtype": dtype, "fine_max_rel": rel, "cells16_max_rel": rel16, "zero_cells_exact": bool(np.all(x[~nz] == 0)),
           "rtol_fine": F_RTOL[dtype], "rtol_16": F16_RTOL[dtype]}
    out["pass"] = bool(rel <= F_RTOL[dtype] and rel16 <= F16_RTOL[dtype] and out["zero_cells_exact"])
    return out


# ------------------------------------------------------------------------------------------ normalization

NORMALIZATION_FIELDS = frozenset({"source", "input_npz_sha256", "data_pot", "n_nucleons", "flux_cv_sha256",
                                  "flux_cv_dtype", "flux_cv_shape", "extraction"})
EXTRACTION_FIELDS = frozenset({"source", "universes", "flux_universe", "flux_table_sha256", "pins_sha256"})
# The extraction used the --npz's CV flux and denominator (every wrapper but ens_ll5d_b; LR, 2026-12-09).
NPZ_EXTRACTION = {"source": "--npz", "universes": [], "flux_universe": None, "flux_table_sha256": None,
                  "pins_sha256": None}


def normalization_of(d, input_npz_sha256: str | None = None) -> dict:
    """The extraction's normalization inputs as the --npz holds them (LR's spec, the director, 2026-12-09), for every
    side file's and run record's meta: ``data_pot``, ``n_nucleons`` and the --npz's (CV) flux array's sha256 over its
    little-endian, C-order bytes (with its dtype and shape), named ``flux_cv_*`` so it is never read as the flux an
    extraction used. ``extraction`` says which flux and denominator the extraction used: the --npz's here
    (``NPZ_EXTRACTION``); a writer that composes universes replaces it per product (ens_capture.extraction_of). ``d`` is the open --npz or the writer's own ``load_inputs`` dict; only
    these three members are read. ``input_npz_sha256`` binds the values to the file they came from (the C-INPUT pin or
    the recorded digest); with None the caller fills it in. Missing or unreadable members are refused."""
    try:
        flux = np.asarray(d["flux"])
        if flux.dtype.kind not in "fiu":                # an object array's bytes are pointers, not values
            raise TypeError(f"flux is {flux.dtype}, not a numeric array")
        data_pot, n_nucleons = float(d["data_pot"]), float(d["n_nucleons"])
        little = flux.dtype.newbyteorder("<")
        flux_sha = sha256_bytes(np.ascontiguousarray(flux).astype(little).tobytes(order="C"))
    except (KeyError, TypeError, ValueError) as exc:
        raise Refused(f"normalization: the --npz's flux, data_pot or n_nucleons cannot be read "
                      f"({type(exc).__name__}: {exc})") from exc
    out = {"source": "--npz", "data_pot": data_pot, "n_nucleons": n_nucleons, "flux_cv_sha256": flux_sha,
           "flux_cv_dtype": little.str, "flux_cv_shape": list(flux.shape), "extraction": dict(NPZ_EXTRACTION)}
    if input_npz_sha256 is not None:
        if not _is_sha256(input_npz_sha256):
            raise Refused(f"normalization: {input_npz_sha256!r} is not a sha256")
        out["input_npz_sha256"] = input_npz_sha256
    return out


def normalization_of_npz(path, input_npz_sha256: str | None = None) -> dict:
    """``normalization_of`` on the --npz file itself, read once and lazily (only the three members are inflated)."""
    with np.load(path, allow_pickle=False) as d:
        return normalization_of(d, input_npz_sha256)


def check_extraction(ex) -> bool:
    """An extraction sub-block is well formed: its exact fields; universes a list of tags; the table and pins digests
    present exactly when it names universes; its flux universe one of them, or null."""
    if not isinstance(ex, dict) or set(ex) != EXTRACTION_FIELDS or ex["source"] not in ("--npz", "product-meta"):
        return False
    u = ex["universes"]
    if not isinstance(u, list) or not all(isinstance(t, str) and t for t in u):
        return False
    digests = [ex["flux_table_sha256"], ex["pins_sha256"]]
    named = all(_is_sha256(d) for d in digests) if u else all(d is None for d in digests)
    return named and (ex["flux_universe"] is None or ex["flux_universe"] in u)


def check_normalization(norm, input_npz_sha256) -> bool:
    """A recorded normalization is complete and bound to the product's input digest."""
    return (isinstance(norm, dict) and set(norm) == NORMALIZATION_FIELDS and norm["source"] == "--npz"
            and _is_sha256(norm["input_npz_sha256"]) and norm["input_npz_sha256"] == input_npz_sha256
            and _is_sha256(norm["flux_cv_sha256"]) and isinstance(norm["flux_cv_shape"], list)
            and all(isinstance(norm[k], float) for k in ("data_pot", "n_nucleons"))
            and check_extraction(norm["extraction"]))


# ------------------------------------------------------------------------------------------ rerun reproduction


def _drop(meta: dict, dotted: str) -> None:
    head, _, rest = dotted.partition(".")
    if head not in meta:
        return
    if rest:
        if isinstance(meta[head], dict):
            _drop(meta[head], rest)
    else:
        del meta[head]


def _has(meta: dict, dotted: str) -> bool:
    head, _, rest = dotted.partition(".")
    if not isinstance(meta, dict) or head not in meta:
        return False
    return _has(meta[head], rest) if rest else True


def per_run_presence(meta: dict) -> dict:
    """Which PER_RUN key paths this meta holds. A rerun may change a per-run value, never add or drop the key."""
    return {f: _has(meta, f) for f in PER_RUN}


def strip_per_run(meta: dict) -> dict:
    m = json.loads(json.dumps(meta))
    for f in PER_RUN:
        _drop(m, f)
    return m


def product_identity_sha256(arrays: dict, meta_field: str = "meta") -> str:
    """A product's identity across reruns, for the side files' link to it (C-REPEAT): every non-meta array (name,
    dtype, shape, length and bytes, in name order) and the meta with exactly the PER_RUN fields removed, as canonical
    JSON. Two products equal in check_rerun's sense have the same identity; the raw file sha256, which changes with
    slurm_job (s5p_numerics.py:203-217), stays in run.json.

    ``meta_field`` names the member holding the JSON meta: "meta" for every ensemble writer, "meta_json" for the
    period-truth writer (V2-F2D §3.5: its identity parses meta_json and removes the per-run fields). Whatever the
    member's name, the meta is hashed under the same tag, b"meta\\0", so a product's identity does not depend on what
    its meta member is called (tier3-design, 2026-12-09). The default leaves every identity unchanged.
    Note: np.ascontiguousarray makes a 0-d array shape (1,), so a 0-d array and a length-one vector hash equal."""
    h = hashlib.sha256()
    for name in sorted(k for k in arrays if k != meta_field):
        a = np.ascontiguousarray(arrays[name])
        raw = a.tobytes()
        h.update(json.dumps([name, a.dtype.str, list(a.shape), len(raw)]).encode() + b"\0" + raw)
    if meta_field in arrays:
        meta = strip_per_run(json.loads(str(arrays[meta_field])))
        h.update(b"meta\0" + json.dumps(meta, sort_keys=True, separators=(",", ":")).encode())
    return h.hexdigest()


def check_product_link(side_meta: dict, product_arrays: dict, meta_field: str = "meta") -> None:
    """A side file belongs to this product: its product_identity_sha256 is the product's, recomputed."""
    if side_meta.get("product_identity_sha256") != product_identity_sha256(product_arrays, meta_field):
        raise Refused("C-LINK: the side file's product_identity_sha256 is not this product's")


# ------------------------------------------------------------------------- the reference-free mode (§0.1, §7 item 5)

SCHEMA_INPUTS = "ensemble-inputs/1"
SCHEMA_ROSTER = "ensemble-roster/1"
ROSTER_COLUMNS = ("definition", "class", "writer", "stem", "task_argv_sha256")


def _strict_json(raw: bytes):
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise Refused("a JSON object repeats a key")
        return dict(items)
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    except (UnicodeDecodeError, ValueError) as exc:
        raise Refused(f"not strict UTF-8 JSON: {exc}") from None


def input_manifest(raw: bytes, definition: str) -> list[dict]:
    """C-INPUT's pins: an ``ensemble-inputs/1`` JSON of the definition's inputs, each ``{name, sha256, receipt}``.
    ``name`` is a relative path suffix (no ``..``, no leading ``/``), unique in the manifest. On ``139`` every entry
    cites a ``receipt`` (a repository path), checked by ``check_receipts``; on ``135`` it may be null."""
    doc = _strict_json(raw)
    if not isinstance(doc, dict) or set(doc) != {"schema", "definition", "inputs"} or doc["schema"] != SCHEMA_INPUTS:
        raise Refused(f"C-INPUT: the input manifest is not an {SCHEMA_INPUTS} object of schema, definition, inputs")
    if doc["definition"] not in DEFINITIONS or doc["definition"] != definition:
        raise Refused(f"C-INPUT: the input manifest is for definition {doc['definition']!r}, the run is {definition!r}")
    entries = doc["inputs"]
    if not isinstance(entries, list) or not entries:
        raise Refused("C-INPUT: the input manifest lists no inputs")
    names = set()
    for e in entries:
        if not isinstance(e, dict) or set(e) != {"name", "sha256", "receipt"}:
            raise Refused(f"C-INPUT: entry {e!r} is not {{name, sha256, receipt}}")
        parts = Path(e["name"]).parts if isinstance(e["name"], str) else ()
        if not parts or Path(e["name"]).is_absolute() or ".." in parts or e["name"] in names:
            raise Refused(f"C-INPUT: entry name {e['name']!r} is empty, absolute, dotted or repeated")
        names.add(e["name"])
        if not _is_sha256(e["sha256"]):
            raise Refused(f"C-INPUT: entry {e['name']} has no sha256")
        receipt = e["receipt"]
        if receipt is None and definition == "139":
            raise Refused(f"C-INPUT: the 139 pin {e['name']} cites no binding receipt: the class is held")
        if receipt is not None and (not isinstance(receipt, str) or not receipt or Path(receipt).is_absolute()
                                    or ".." in Path(receipt).parts):
            raise Refused(f"C-INPUT: entry {e['name']} has a malformed receipt {receipt!r}")
    return entries


def match_input(path, entries: list[dict]) -> dict:
    """The ONE manifest entry whose name is a component-wise suffix of ``path`` (lexical, absolute). None or two is a
    refusal; the caller then pins the file to that entry's sha256."""
    parts = Path(os.path.abspath(path)).parts
    hits = [e for e in entries if parts[-len(Path(e["name"]).parts):] == Path(e["name"]).parts]
    if len(hits) != 1:
        raise Refused(f"C-INPUT: {path} matches {len(hits)} input manifest entries, not one")
    return hits[0]


def check_receipts(entries: list[dict], repo: Path) -> dict:
    """Each matched entry's receipt is a file tracked in ``repo`` whose bytes contain the entry's sha256."""
    import subprocess
    out = {}
    for e in entries:
        if e["receipt"] is None:
            continue
        # --literal-pathspecs: a receipt named ``receipts/a*.txt`` is that file, never a glob (read 1, B4)
        r = subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", "ls-files", "-z", "--error-unmatch", "--",
                            e["receipt"]], capture_output=True)
        path = Path(repo) / e["receipt"]
        listed = r.stdout.decode(errors="replace").split("\0")
        if r.returncode != 0 or listed[:1] != [e["receipt"]] or path.is_symlink() or not path.is_file():
            raise Refused(f"C-INPUT: the receipt {e['receipt']} of {e['name']} is not a tracked regular file")
        if e["sha256"].encode() not in path.read_bytes():
            raise Refused(f"C-INPUT: the receipt {e['receipt']} does not record {e['name']}'s sha256")
        out[e["name"]] = e["receipt"]
    return out


def check_tracked(paths, repo: Path) -> None:
    """Each path is a file tracked in ``repo`` whose bytes are its tracked blob (``git ls-files -s``, literal
    pathspecs): a matching untracked copy is a refusal (read 1, M5)."""
    import subprocess
    repo = Path(repo).resolve()
    rels = [Path(os.path.abspath(p)).relative_to(repo).as_posix() for p in paths]
    r = subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--", *rels],
                       capture_output=True)
    if r.returncode != 0:
        raise Refused(f"{repo}: git ls-files rc={r.returncode}")
    blobs = {}
    for line in r.stdout.decode().split("\0"):
        if line:
            head, rel = line.split("\t", 1)
            blobs[rel] = head.split()[1]
    for rel in rels:
        raw = (repo / rel).read_bytes()
        if blobs.get(rel) != hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest():
            raise Refused(f"C-PINS: {rel} is not a tracked file of {repo} at its tracked blob")


def roster_row(raw: bytes, definition: str, writer: str, stem: str, task_argv_sha256: str) -> dict:
    """The ONE ``ensemble-roster/1`` row of a reference-free member: its definition, writer, product stem and the
    sha256 of its task argv, frozen before its array. A repeated row, or none, is a refusal."""
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not text.endswith("\n") or "\r" in text or lines[0] != f"# {SCHEMA_ROSTER}" \
            or lines[1] != "\t".join(ROSTER_COLUMNS):
        raise Refused(f"the roster is not an LF-terminated {SCHEMA_ROSTER} TSV of {' '.join(ROSTER_COLUMNS)}")
    rows, hits = set(), []
    for n, line in enumerate(lines[2:-1], start=3):
        cells = tuple(line.split("\t"))
        if len(cells) != len(ROSTER_COLUMNS) or cells in rows or not _is_sha256(cells[4]):
            raise Refused(f"roster line {n} is malformed or repeated")
        rows.add(cells)
        if (cells[0], cells[2], cells[3]) == (definition, writer, stem):
            hits.append(dict(zip(ROSTER_COLUMNS, cells)))
    if len(hits) != 1 or hits[0]["task_argv_sha256"] != task_argv_sha256:
        raise Refused(f"{stem} ({writer}, {definition}) with this argv is not exactly one row of the frozen roster")
    return hits[0]


def parse_sums(raw: bytes) -> dict:
    """SHA256SUMS as evw5d.sums_text writes it: sorted ``<sha256>  <path>`` lines, LF, no repeats."""
    text = raw.decode("ascii")
    if not text.endswith("\n") or "\r" in text:
        raise Refused("SHA256SUMS is not LF-terminated")
    out = {}
    for line in text[:-1].split("\n"):
        digest, sep, path = line.partition("  ")
        if not sep or not _is_sha256(digest) or not path or path in out:
            raise Refused(f"SHA256SUMS line {line!r} is malformed or repeated")
        out[path] = digest
    if list(out) != sorted(out):
        raise Refused("SHA256SUMS is not sorted")
    return out


def done_chain(done: Path, expect_sha256: str, schema: str, record: str | None = None) -> tuple[dict, dict]:
    """A finished attempt's records, each hashed against the one before it: the done marker against
    ``expect_sha256``; its schema and a PASS verdict; SHA256SUMS against the marker's digest, listing exactly its
    products; and the run record (``record``, or the marker's ``run_record``) against its listed digest. Returns
    (marker, run record)."""
    done = Path(done)
    raw = done.read_bytes()
    if sha256_bytes(raw) != expect_sha256:
        raise Refused(f"{done} is not the pinned done marker")
    marker = _strict_json(raw)
    if not isinstance(marker, dict) or marker.get("schema") != schema or marker.get("verdict") != "PASS":
        raise Refused(f"{done} is not a {schema} marker with verdict PASS")
    products = marker.get("products")
    # (A) writes SHA256SUMS; a (B) invocation names its own (ens_capture.finish_run), in the marker's directory
    sums_name = marker.get("sha256sums", "SHA256SUMS")
    if not isinstance(sums_name, str) or Path(sums_name).name != sums_name or not sums_name:
        raise Refused(f"{done}: the marker's sha256sums {sums_name!r} is not a file name beside it")
    sums = done.parent / sums_name
    if not isinstance(products, dict) or sha256_file(sums) != marker.get("sha256sums_sha256") \
            or parse_sums(sums.read_bytes()) != products:
        raise Refused(f"{done}: SHA256SUMS is not the marker's, or does not list exactly its products")
    rel = record if record is not None else marker.get("run_record")
    if not isinstance(rel, str) or rel not in products or ".." in Path(rel).parts or Path(rel).is_absolute():
        raise Refused(f"{done}: the marker lists no run record {rel!r}")
    run_raw = (done.parent / rel).read_bytes()
    if sha256_bytes(run_raw) != products[rel]:
        raise Refused(f"{done}: the run record {rel} is not the bytes the marker lists")
    run = _strict_json(run_raw)
    if not isinstance(run, dict):
        raise Refused(f"{done}: the run record is not a JSON object")
    return marker, run


def check_rerun(remade: dict, saved: dict) -> dict:
    """C-RERUN / C-BIND: the same members; every non-meta array equal bit for bit, dtype and shape included; the meta
    (a JSON string member) equal after removing exactly the PER_RUN fields, each of which must be present on both
    sides or on neither (A3 §6; V2-F2D control 9 (a))."""
    out = {"members_equal": sorted(remade) == sorted(saved), "arrays": {}}
    for k in sorted(set(remade) & set(saved)):
        if k == "meta":
            continue
        a, b = remade[k], saved[k]
        out["arrays"][k] = bool(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes())
    meta_ok = None
    if "meta" in remade and "meta" in saved:
        ma, mb = json.loads(str(remade["meta"])), json.loads(str(saved["meta"]))
        pa, pb = per_run_presence(ma), per_run_presence(mb)
        out["per_run_presence_differs"] = sorted(f for f in PER_RUN if pa[f] != pb[f])
        meta_ok = strip_per_run(ma) == strip_per_run(mb) and not out["per_run_presence_differs"]
    out["meta_equal_minus_per_run"] = meta_ok
    out["pass"] = bool(out["members_equal"] and all(out["arrays"].values()) and meta_ok is not False)
    return out
