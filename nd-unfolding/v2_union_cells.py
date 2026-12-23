#!/usr/bin/env python3
"""v2 assembly, the reader: from an ensemble member's union-grid side file to its values on a chosen binning.

The specification is ``docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/
v2-assembly-20261222/FORMAT.md`` (sections 2 and 3). This module holds

* the binning, as a PARAMETER: a ``v2-binning/1`` file, either the 16 reporting cells (``h2-cells``) or a projection onto
  any subset of the union grid's axes and edges (``grid``);
* ``read_member``: one member's product and side file, parsed from the very bytes hashed, with C-LINK and C-UNION (a)
  recomputed;
* ``Binning.project``: sum of union_xsec x volume over each output cell, divided by the cell's divisor.

A ``grid`` binning is refused unless the committed declaration it names is in ``ACCEPTED_DECLARATIONS`` (the director's
V2-PROJECTION-DECLARE, 2026-12-22: no projected version-2 value is computed before its declaration is committed), and
unless it is one of the binnings that declaration lists.

MEASURES: one member's values on a binning. CANNOT AUTHORIZE: a projection, a covariance or a claim.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
for _p in (_ND, _ND / "ensemble"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import ensemble_common as common  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402

AXES = s1.AXES
FINE_EDGES = [np.asarray(s1.FINE[a], np.float64) for a in AXES]
UNION_EDGES = common.union_edges(FINE_EDGES)
FINE_SHAPE = tuple(e.size - 1 for e in FINE_EDGES)
UNION_SHAPE = tuple(e.size - 1 for e in UNION_EDGES)
N_FINE, N_UNION = int(np.prod(FINE_SHAPE)), int(np.prod(UNION_SHAPE))
SCHEMA_BINNING = "v2-binning/1"
N_CELLS16 = 16
# MINERvA's published p_T edges, and in each of those 14 p_T bins the first reported p-parallel bin: the 19 bins before
# them lie outside the 20-degree limit, which leaves 205 of 224.
PUBLISHED_PT = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]
FIRST_REPORTED_PZ = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 5, 8]


def v2_proj_binnings() -> dict[str, dict]:
    """The binnings of DECLARATION V2-PROJ (rev 2), section 1: each one's edges, restriction and reported grid cells
    (None: all of them). Every value is an integral."""
    fine = {a: e.tolist() for a, e in zip(AXES, FINE_EDGES)}
    muon = {"pt": PUBLISHED_PT, "pz": fine["pz"]}
    m205 = [16 * i + j for i, first in enumerate(FIRST_REPORTED_PZ) for j in range(first, 16)]
    inside = {"edges": muon, "keep": m205}

    def one(edges, restrict=None, reported=None):
        return {"edges": edges, "value": "integral", "restrict": restrict, "reported": reported}
    out = {"M205": one(muon, None, m205), "P-pT": one({"pt": PUBLISHED_PT}, inside), "P-pz": one({"pz": fine["pz"]}, inside),
           "TOT": one({}, inside)}
    for name, axes in (("P-Eav", ("eavail",)), ("P-q3", ("q3",)), ("P-W", ("W",)), ("J-Eav-q3", ("eavail", "q3")),
                       ("J-Eav-W", ("eavail", "W"))):
        out[name] = one({a: fine[a] for a in axes})
    out["LR"] = one({"eavail": [0.0, 0.4], "q3": [0.4, 0.6, 1.2]}, {"edges": {"pz": [1.5, 20.0]}})
    return out


# Every committed declaration that allows ``grid`` binnings: its sha256, and the binnings it lists. The one entry is
# DECLARATION V2-PROJ (rev 2), docs/orchestration/state/v2-20261130/v2-projection-20261222/DECLARATION.md.
ACCEPTED_DECLARATIONS: dict[str, dict[str, dict]] = {
    "b73eef13fe91a705cc7223468fce8b555b72e6390974afe913ab1738634d89ae": v2_proj_binnings()}


class Refused(SystemExit):
    """A check failed: exit 1 with the reason, nothing written."""


def refuse(msg: str):
    raise Refused(f"refused: {msg}")


def is_sha256(v) -> bool:
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


def strict_json(raw: bytes, what: str):
    """JSON with no repeated key and no NaN or Infinity."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise ValueError("a repeated key")
        return dict(items)

    def constant(c):
        raise ValueError(f"the constant {c}")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeDecodeError, ValueError) as exc:
        refuse(f"{what} is not strict JSON ({exc})")


def exact_keys(d, keys, what: str) -> None:
    if not isinstance(d, dict) or set(d) != set(keys):
        got = sorted(d) if isinstance(d, dict) else type(d).__name__
        refuse(f"{what} has keys {got}, not {sorted(keys)}")


def pinned_bytes(pin: dict, base: Path, what: str) -> bytes:
    """The bytes of a pinned file, refused unless they hash to the pin."""
    if not is_sha256(pin.get("sha256")) or not isinstance(pin.get("path"), str):
        refuse(f"{what}: not a pinned file: {pin!r}")
    path = Path(pin["path"])
    path = path if path.is_absolute() else Path(base) / path
    try:
        raw = path.read_bytes()
    except OSError as exc:
        refuse(f"{what}: cannot read {path} ({exc.strerror})")
    got = hashlib.sha256(raw).hexdigest()
    if got != pin["sha256"]:
        refuse(f"{what} {path}: sha256 {got} != {pin['sha256']}")
    return raw


# ------------------------------------------------------------------------------------------------------ the grids

def parent_pt() -> np.ndarray:
    """Each union pT bin's parent fine pT bin."""
    return common.union_to_fine_pt(UNION_EDGES, FINE_EDGES)


def parent_fine() -> np.ndarray:
    """Each union cell's parent fine cell (flat, C order)."""
    idx = list(np.unravel_index(np.arange(N_UNION), UNION_SHAPE))
    idx[0] = parent_pt()[idx[0]]
    return np.ravel_multi_index(idx, FINE_SHAPE)


def union_volume() -> np.ndarray:
    return common.volume(UNION_EDGES).ravel(order="C")


def union_pt_index() -> np.ndarray:
    """Each union cell's PARENT fine pT bin: X01's per-pT index (ENSEMBLE section 3.3)."""
    return parent_pt()[np.unravel_index(np.arange(N_UNION), UNION_SHAPE)[0]]


# ---------------------------------------------------------------------------------------------------- the binning

class Binning:
    """An assignment of union cells to output cells (-1 = none) and a divisor per output cell."""

    def __init__(self, name: str, kind: str, cell_of_union, divisor, labels: list[str]):
        self.name, self.kind, self.labels = name, kind, labels
        self.cell_of_union = np.asarray(cell_of_union, np.int32)
        self.divisor = np.asarray(divisor, np.float64)
        self.n = self.divisor.size
        if self.cell_of_union.shape != (N_UNION,) or self.cell_of_union.min() < -1 or self.cell_of_union.max() >= self.n:
            refuse(f"binning {name}: the map does not take the {N_UNION} union cells into {self.n} cells")
        self._inside = self.cell_of_union >= 0
        if np.unique(self.cell_of_union[self._inside]).size != self.n:
            refuse(f"binning {name}: an output cell holds no union cell")
        self._cells = self.cell_of_union[self._inside]
        self._volume = union_volume()[self._inside]

    def project(self, union_xsec) -> np.ndarray:
        """x_c = sum over the union cells in c of union_xsec x volume, divided by the divisor."""
        x = np.asarray(union_xsec, np.float64).ravel(order="C")
        if x.size != N_UNION:
            refuse(f"binning {self.name}: {x.size} union values, not {N_UNION}")
        return np.bincount(self._cells, weights=x[self._inside] * self._volume, minlength=self.n) / self.divisor


def fine_map16(definition_raw: bytes, fine_map_sha256: str) -> np.ndarray:
    """The fine cell -> R00-R15 map of the H2 definition, checked against the pin and the definition's own digest."""
    d = strict_json(definition_raw, "the H2 definition")
    cmap, n = s1.coarse_map(s1.H2_EDGES)
    m = np.asarray(d["h2_to_reporting_cell"], int)
    if m.shape != (n,) or int(d["n_reporting_cells"]) != N_CELLS16 or sorted(set(m[m >= 0])) != list(range(N_CELLS16)):
        refuse("the H2 definition does not map its boxes onto R00-R15")
    fm = m[cmap].astype("<i4")
    got = hashlib.sha256(fm.tobytes()).hexdigest()
    if got != fine_map_sha256 or got != d["fine_map_sha256_int32le"]:
        refuse(f"fine map sha256 {got} is not the pinned one or not the definition's")
    return fm


def cells16(name: str, definition_raw: bytes, fine_map_sha256: str) -> Binning:
    fm = fine_map16(definition_raw, fine_map_sha256)
    return Binning(name, "h2-cells", fm[parent_fine()], np.ones(N_CELLS16), [f"R{c:02d}" for c in range(N_CELLS16)])


def product_cells(name: str, edges: dict, what: str) -> tuple[np.ndarray, list, list, list]:
    """Each union cell's cell on the product grid of the named axes (C order, -1 outside), with the grid's shape, widths
    and axis names. No axis at all is one cell that holds everything."""
    if not isinstance(edges, dict) or not set(edges) <= set(AXES):
        refuse(f"binning {name}: {what} must name axes among {list(AXES)}")
    idx = np.unravel_index(np.arange(N_UNION), UNION_SHAPE)
    cell, inside, shape, widths = np.zeros(N_UNION, np.int64), np.ones(N_UNION, bool), [], []
    names = [a for a in AXES if a in edges]
    for a in names:
        k, raw = AXES.index(a), edges[a]
        if not isinstance(raw, list) or len(raw) < 2 or not all(type(v) in (int, float) for v in raw):
            refuse(f"binning {name}: the {a} edges are not a list of at least two numbers")
        e = np.asarray(raw, np.float64)
        if np.any(np.diff(e) <= 0) or not np.all(np.isin(e, UNION_EDGES[k])):
            refuse(f"binning {name}: the {a} edges are not increasing union edges")
        c = (np.searchsorted(e, UNION_EDGES[k][:-1], side="right") - 1)[idx[k]]
        inside &= (c >= 0) & (c < e.size - 1)
        cell = cell * (e.size - 1) + c
        shape.append(e.size - 1)
        widths.append(np.diff(e))
    return np.where(inside, cell, -1), shape, widths, names


def kept_cells(name: str, keep, n: int, what: str) -> np.ndarray:
    """The kept cells' numbers on a grid of n cells: every one when the list is not given."""
    if keep is None:
        return np.arange(n)
    if not isinstance(keep, list) or not keep or not all(type(v) is int and 0 <= v < n for v in keep) \
            or any(b <= a for a, b in zip(keep, keep[1:])):
        refuse(f"binning {name}: {what} is not an increasing list of cell numbers below {n}")
    return np.array(keep)


def grid(name: str, edges: dict, value: str, keep: list | None = None, restrict: dict | None = None) -> Binning:
    """A projection onto the named axes; each named edge is a union edge, each unnamed axis is summed whole. ``keep`` lists
    the grid cells that are reported. ``restrict`` is a second grid with its own kept cells: union cells outside them are
    left out before the sum."""
    if value not in ("density", "integral") or (value == "density" and edges == {}):
        refuse(f"binning {name}: value {value!r} is not density or integral, or a density names no axis")
    cell, shape, widths, names = product_cells(name, edges, "edges")
    n = int(np.prod(shape, dtype=np.int64))
    if restrict is not None:
        r_cell, r_shape, _, r_names = product_cells(name, restrict["edges"], "restrict")
        if not r_names:
            refuse(f"binning {name}: restrict names no axis")
        r_keep = kept_cells(name, restrict.get("keep"), int(np.prod(r_shape, dtype=np.int64)), "restrict's keep")
        cell = np.where(np.isin(r_cell, r_keep), cell, -1)
    kept = kept_cells(name, keep, n, "keep")
    number = np.full(n + 1, -1)                               # the last entry serves cell -1
    number[kept] = np.arange(kept.size)
    divisor = np.ones(1)
    if value == "density":
        for w in widths:
            divisor = np.multiply.outer(divisor, w)
    divisor = np.broadcast_to(divisor.ravel(order="C"), (n,))
    labels = ["/".join(f"{a}{i}" for a, i in zip(names, np.unravel_index(c, shape))) if names else "all" for c in kept]
    return Binning(name, "grid", number[cell], divisor[kept], labels)


def check_declared(d: dict, listed: dict[str, dict]) -> None:
    """The file is one of the declaration's binnings, unchanged. The only cells it may leave out of the reported ones are
    those it names as ``empty``."""
    if d["name"] not in listed:
        refuse(f"binning {d['name']}: the declaration lists only {sorted(listed)}")
    want = listed[d["name"]]
    for k in ("edges", "value", "restrict"):
        if d.get(k) != want[k]:
            refuse(f"binning {d['name']}: its {k} is not the declared one")
    n = int(np.prod([len(e) - 1 for e in want["edges"].values()], dtype=np.int64))
    reported = list(range(n)) if want["reported"] is None else want["reported"]
    empty = kept_cells(d["name"], d["empty"], n, "empty").tolist() if "empty" in d else []
    if not set(empty) <= set(reported):
        refuse(f"binning {d['name']}: an empty cell is not a reported one")
    if d.get("keep", list(range(n))) != [c for c in reported if c not in empty]:
        refuse(f"binning {d['name']}: keep is not the declared cells without the empty ones")


def load_binning(pin: dict, base: Path, definition_raw: bytes, fine_map_sha256: str) -> Binning:
    raw = pinned_bytes(pin, base, "the binning")
    d = strict_json(raw, "the binning")
    kind = d.get("kind") if isinstance(d, dict) else None
    if kind == "h2-cells":
        exact_keys(d, ("schema", "name", "kind"), "the binning")
    elif kind == "grid":
        exact_keys({k: v for k, v in d.items() if k not in ("keep", "restrict", "empty")},
                   ("schema", "name", "kind", "edges", "value", "declaration"), "the binning")
        if "restrict" in d:
            if not isinstance(d["restrict"], dict):
                refuse("the binning's restrict is not an object")
            exact_keys({k: v for k, v in d["restrict"].items() if k != "keep"}, ("edges",), "the binning's restrict")
        if any(k in x and x[k] is None for x in (d, d.get("restrict", {})) for k in ("keep", "empty")):
            refuse("the binning's keep or empty is null; leave it out instead")
    else:
        refuse(f"the binning's kind {kind!r} is not h2-cells or grid")
    if d["schema"] != SCHEMA_BINNING or not isinstance(d["name"], str) or not d["name"]:
        refuse(f"the binning is not a named {SCHEMA_BINNING}")
    if kind == "h2-cells":
        return cells16(d["name"], definition_raw, fine_map_sha256)
    exact_keys(d["declaration"], ("path", "sha256"), "the binning's declaration")
    if d["declaration"]["sha256"] not in ACCEPTED_DECLARATIONS:
        refuse(f"binning {d['name']}: no accepted declaration allows this projection (V2-PROJECTION-DECLARE)")
    pinned_bytes(d["declaration"], base, "the binning's declaration")
    check_declared(d, ACCEPTED_DECLARATIONS[d["declaration"]["sha256"]])
    return grid(d["name"], d["edges"], d["value"], d.get("keep"), d.get("restrict"))


# ---------------------------------------------------------------------------------------------------- one member

PRODUCT_ARRAYS = ("xsec_flat", "meta")
SIDE_ARRAYS = tuple(f"union_edges_{i}" for i in range(len(AXES))) + ("union_xsec", "meta")


def _npz(path: Path, expect_sha256: str, what: str) -> dict:
    """An npz's arrays, parsed from the bytes that were hashed; pickled objects are refused."""
    try:
        got, arrays = common.read_npz_hashed(path)
    except Exception as exc:  # a missing, truncated or pickled file: name it and stop
        refuse(f"{what} {path}: cannot be read as a plain npz ({type(exc).__name__}: {exc})")
    if got != expect_sha256:
        refuse(f"{what} {path}: sha256 {got} != the manifest's {expect_sha256}")
    return arrays


def read_member(name: str, product: Path, product_sha256: str, side: Path, side_sha256: str, definition: str) -> dict:
    """FORMAT.md section 3, checks 1-5. Returns {union_xsec, meta, side_meta, union_max_rel}."""
    p, s = _npz(product, product_sha256, f"{name}: product"), _npz(side, side_sha256, f"{name}: side file")
    if not set(PRODUCT_ARRAYS) <= set(p):
        refuse(f"{name}: the product lacks {sorted(set(PRODUCT_ARRAYS) - set(p))}")
    if not set(SIDE_ARRAYS) <= set(s):                         # a closure's side file also has union_xtrue; it is not read
        refuse(f"{name}: the side file lacks {sorted(set(SIDE_ARRAYS) - set(s))}")
    side_meta = strict_json(str(s["meta"]).encode(), f"{name}: the side meta")
    meta = strict_json(str(p["meta"]).encode(), f"{name}: the product meta")
    if side_meta.get("schema") != common.SCHEMA_UNION or side_meta.get("definition") != definition:
        refuse(f"{name}: side schema {side_meta.get('schema')!r}, definition {side_meta.get('definition')!r}")
    for i, e in enumerate(UNION_EDGES):
        if s[f"union_edges_{i}"].dtype != np.float64 or not np.array_equal(s[f"union_edges_{i}"], e):
            refuse(f"{name}: union_edges_{i} is not the union grid's {AXES[i]} axis")
    u, x = s["union_xsec"], p["xsec_flat"]
    if u.dtype != np.float64 or u.shape != UNION_SHAPE or x.shape != (N_FINE,):
        refuse(f"{name}: union_xsec {u.dtype} {u.shape} or xsec_flat {x.shape} has the wrong form")
    for what, a in (("union_xsec", u), ("xsec_flat", x)):
        if not np.all(np.isfinite(a)) or np.any(a < 0):
            refuse(f"{name}: {what} has a non-finite or negative value")
    if side_meta.get("product_identity_sha256") != common.product_identity_sha256(p):
        refuse(f"{name}: C-LINK: the side file belongs to another product")
    c = common.check_union(u, UNION_EDGES, x, FINE_EDGES)
    if not c["pass"]:
        refuse(f"{name}: C-UNION (a): max rel {c['max_rel']:.3e}, zero cells exact {c['zero_cells_exact']}")
    return {"union_xsec": u, "xsec_flat": x, "meta": meta, "side_meta": side_meta, "union_max_rel": c["max_rel"]}
