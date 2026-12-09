#!/usr/bin/env python3
"""V2-F2D's reading of a union side file (DECLARATION.md rev 16, sections 3.4 and 3.5; control 10's member and
conservation checks; ENSEMBLE section 3.3's layout).

A side file ``<product-stem>.union.npz`` holds ``union_edges_0..4``, ``union_xsec`` (and ``union_xtrue`` where its
product has ``xtrue_flat``) and ``meta``. ``read_side`` opens it from the very bytes it hashes and refuses, naming
the check, unless all of the following hold:
- its sha256 is the staged one;
- its members are exactly those, with no pickled object;
- each edge member equals the union grid's own edges (``v2_f2d_grade.UNION``), and the meta's fine and union
  edge digests equal digests recomputed here;
- the meta is a JSON object with schema ``ensemble-union/1``, definition ``135`` and no per-run field;
- the meta is bound to the member's mode and pins: ``code_sha256`` is a non-empty map of full sha256s;
  ``input_manifest_sha256`` is present in reference-free mode only (section 3.4); ``input_npz_sha256`` and
  ``table_sha256``, where present, are full sha256s; and every key the caller pins for the member (``expect``, from
  the inputs revision) has its pinned value;
- its ``product_identity_sha256`` equals the identity recomputed here from the product it is paired with, whose
  metadata member is ``meta`` or, for the period-truth writer, ``meta_json`` (section 3.5), parsed either way;
- each union array is float64 with shape (17, 16, 7, 7, 6), C order;
- each one conserves its product's fine array, parent by parent, to 1e-12 relative, with exact zeros under a zero
  parent: every daughter, not only their sum (``v2_f2d_grade.cf_check``). Every union bin has a parent, so a
  non-finite entry fails this check;
- each one, summed inside Omega_u on the full 16-cell map, equals its product summed inside Omega, cell by cell, to
  1e-12 of the largest absolute cell (``v2_f2d_grade.c16_side_check``, control 10's 16-cell check).

The lateral re-sum (C-LAT) needs control 5's Delta_b and is ``v2_f2d_grade.lateral_resum_check``, at step 3.

The identity and the edge digests are computed here independently of ``ensemble_common``. The tests compare them
with ensemble_common's on fixtures.

MEASURES: one side file against its product. CANNOT AUTHORIZE: a grade.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_f2d_grade as g  # noqa: E402

SCHEMA = "ensemble-union/1"
MODES = ("saved-reference", "reference-free")
META_FIELDS = ("meta", "meta_json")
DEFINITION = "135"
RTOL = 1e-12
PER_RUN = ("slurm_job", "slurm_step", "seconds_load", "seconds_unfold", "refinement.seconds", "peak_rss_kib")
UNION_SHAPE = tuple(len(g.UNION[a]) - 1 for a in g.AXES)
UNION_EDGES = [np.asarray(g.UNION[a], np.float64) for a in g.AXES]
FINE_EDGES = [np.asarray(g.FINE[a], np.float64) for a in g.AXES]


class SideRefusal(RuntimeError):
    pass


def edges_digest(edges) -> str:
    """Each axis as float64 little-endian, prefixed by its length as int64 little-endian (ENSEMBLE section 3.3)."""
    h = hashlib.sha256()
    for e in edges:
        a = np.asarray(e, "<f8")
        h.update(np.int64(a.size).astype("<i8").tobytes() + a.tobytes())
    return h.hexdigest()


def _strict(raw: str):
    def pairs(kv):
        keys = [k for k, _ in kv]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate JSON keys")
        return dict(kv)
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite JSON number {c}")))


def _without_per_run(meta: dict) -> dict:
    m = json.loads(json.dumps(meta))
    for path in PER_RUN:
        *parents, leaf = path.split(".")
        node = m
        for p in parents:
            node = node.get(p) if isinstance(node, dict) else None
        if isinstance(node, dict):
            node.pop(leaf, None)
    return m


_ABSENT = object()


def _has_per_run(meta: dict) -> list[str]:
    found = []
    for path in PER_RUN:
        node = meta
        for p in path.split("."):
            node = node.get(p, _ABSENT) if isinstance(node, dict) else _ABSENT
            if node is _ABSENT:
                break
        else:
            found.append(path)
    return found


def product_identity(arrays: dict, meta_field: str = "meta") -> str:
    """ENSEMBLE section 3.3's product identity: every array but the metadata member (name, dtype, shape, byte length
    and bytes, in name order), then the metadata, parsed, with exactly the per-run fields removed, as compact sorted
    JSON. ``meta_field`` is the writer's metadata member: ``meta``, or ``meta_json`` for the period-truth writer
    (section 3.5; its ``npz`` path stays in). The metadata is hashed under the same tag either way."""
    if meta_field not in META_FIELDS:
        raise SideRefusal(f"metadata member {meta_field!r} is not one of {META_FIELDS}")
    h = hashlib.sha256()
    for name in sorted(k for k in arrays if k != meta_field):
        a = np.ascontiguousarray(arrays[name])
        raw = a.tobytes()
        h.update(json.dumps([name, a.dtype.str, list(a.shape), len(raw)]).encode() + b"\0" + raw)
    if meta_field in arrays:
        meta = _without_per_run(_strict(str(arrays[meta_field])))
        h.update(b"meta\0" + json.dumps(meta, sort_keys=True, separators=(",", ":")).encode())
    return h.hexdigest()


def _hex64(x) -> bool:
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def _bind_meta(path: Path, meta: dict, mode: str, expect: dict) -> None:
    if mode not in MODES:
        raise SideRefusal(f"{path}: mode {mode!r} is not one of {MODES}")
    code = meta.get("code_sha256")
    if not (isinstance(code, dict) and code and all(isinstance(k, str) and _hex64(v) for k, v in code.items())):
        raise SideRefusal(f"{path}: code_sha256 is not a non-empty map of full sha256s: {code!r}")
    has_manifest = "input_manifest_sha256" in meta
    if mode == "reference-free" and not _hex64(meta.get("input_manifest_sha256")):
        raise SideRefusal(f"{path}: a reference-free side file without a full input_manifest_sha256")
    if mode == "saved-reference" and has_manifest:
        raise SideRefusal(f"{path}: input_manifest_sha256 in a saved-reference side file")
    for k in ("input_npz_sha256", "table_sha256"):
        if k in meta and not _hex64(meta[k]):
            raise SideRefusal(f"{path}: {k} is not a full sha256: {meta[k]!r}")
    for k in sorted(expect):
        if k not in meta or meta[k] != expect[k]:
            raise SideRefusal(f"{path}: meta {k} is not the member's pinned value")


def read_side(path: Path, expect_sha256: str, product: dict, c16_fine_map: np.ndarray, mode: str,
              expect: dict | None = None, meta_field: str = "meta") -> dict:
    """Read and check one side file against its paired product's arrays. ``mode`` is the member's mode as the inputs
    revision records it; ``expect`` the meta values it pins for the member; ``meta_field`` its product's metadata
    member; ``c16_fine_map`` the checked 16-cell map. Returns {sha256, meta, union_xsec[, union_xtrue],
    conservation, c16}."""
    raw = Path(path).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != expect_sha256:
        raise SideRefusal(f"{path}: sha256 {sha} is not the staged {expect_sha256}")
    try:
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            arrays = {k: np.array(z[k]) for k in z.files}
    except (ValueError, OSError) as exc:
        raise SideRefusal(f"{path}: not a plain npz: {exc}")
    want_true = "xtrue_flat" in product
    members = {f"union_edges_{i}" for i in range(len(g.AXES))} | {"union_xsec", "meta"}
    if want_true:
        members.add("union_xtrue")
    if set(arrays) != members:
        raise SideRefusal(f"{path}: members {sorted(arrays)} are not {sorted(members)}")
    for i, e in enumerate(UNION_EDGES):
        got = arrays[f"union_edges_{i}"]
        if got.dtype != np.float64 or got.shape != e.shape or not np.array_equal(got, e):
            raise SideRefusal(f"{path}: union_edges_{i} is not the union grid's {g.AXES[i]} edges")
    try:
        meta = _strict(str(arrays["meta"]))
    except ValueError as exc:
        raise SideRefusal(f"{path}: meta is not strict JSON: {exc}")
    if not isinstance(meta, dict):
        raise SideRefusal(f"{path}: meta is not a JSON object")
    if meta.get("schema") != SCHEMA or meta.get("definition") != DEFINITION:
        raise SideRefusal(f"{path}: schema {meta.get('schema')!r} / definition {meta.get('definition')!r}")
    if _has_per_run(meta):
        raise SideRefusal(f"{path}: per-run fields in the side file: {_has_per_run(meta)}")
    if meta.get("fine_edges_sha256") != edges_digest(FINE_EDGES) or \
            meta.get("union_edges_sha256") != edges_digest(UNION_EDGES):
        raise SideRefusal(f"{path}: the meta's edge digests are not the fine and union grids'")
    _bind_meta(Path(path), meta, mode, dict(expect or {}))
    if meta.get("product_identity_sha256") != product_identity(product, meta_field):
        raise SideRefusal(f"{path}: paired with another product (product_identity_sha256 differs)")
    out = {"sha256": sha, "meta": meta, "conservation": {}, "c16": {}}
    for name, parent in (("union_xsec", "xsec_flat"), ("union_xtrue", "xtrue_flat")):
        if name not in arrays:
            continue
        a = arrays[name]
        if a.dtype != np.float64 or a.shape != UNION_SHAPE or not a.flags.c_contiguous:
            raise SideRefusal(f"{path}: {name} is {a.dtype} {a.shape}, not float64 {UNION_SHAPE} C order")
        cons = g.cf_check(a, product[parent], RTOL)
        if not cons["pass"]:
            raise SideRefusal(f"{path}: {name} does not conserve {parent} ({cons})")
        c16 = g.c16_side_check(a, product[parent], c16_fine_map, RTOL)
        if not c16["pass"]:
            raise SideRefusal(f"{path}: {name} misses {parent} at the 16 cells ({c16})")
        out[name] = a
        out["conservation"][name] = cons
        out["c16"][name] = c16
    return out
