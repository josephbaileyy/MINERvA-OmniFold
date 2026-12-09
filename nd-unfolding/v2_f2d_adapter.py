#!/usr/bin/env python3
"""V2-F2D's manifest adapter: the pre-pilot pin manifest's formats, read into what the driver modules take.

The formats are those of PIN-MANIFEST-SCHEMA-DRAFT.md rev 3 (sha256 755d423c…), which DECISION-20261209c binds as
a FORMAT only. The driver's score phase stays fenced (``v2_f2d_driver.BOUND_MANIFEST``) until the FILLED pre-pilot
pin manifest in these formats is committed and named there, at its sha256, in the same change as this adapter.

- (3) ``v2f2d-receipts/1``: the post-production receipt manifest, ``kind class path sha256``, with exactly one
  ``dtype`` row. ``authenticate_receipts`` checks it against its pinned sha256, then every row's file under the
  stage against the row's sha256, before anything is read from those files.
- (1) ``ensemble-class-manifest/2``: the class manifest, one row per member, its receipt. ``class_attempts`` gives
  ``v2_f2d_admit.classify`` its ``accepted`` and ``rejected``, from AUTHENTICATED manifests only.
- (4) ``v2f2d-mapping/1``: ``path member attempt owner evidence mode``. ``read_mapping`` gives classify's
  ``mapping`` and ``owners`` and control 1(a)'s ``mapped``.
- (5) ``v2f2d-comparator/1``: one object per writer and role; ``read_comparator`` refuses any other key set, a
  ``per_run`` that is not ``ensemble_common.PER_RUN``, or a ``meta_field`` outside {meta, meta_json}.
- (7) ``v2f2d-saved-schema/1``: ``file_name writer writer_version arrays meta_keys``.

Every parser refuses (``AdapterRefusal``) a missing or wrong header line, a wrong column list, a short or long row,
an empty field, and a duplicate key. Nothing is defaulted.

MEASURES: nothing. CANNOT AUTHORIZE: a grade, or a format change (the schema binds the formats).
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
from pathlib import Path, PurePosixPath

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_f2d_admit as ad  # noqa: E402

#: ensemble_common.PER_RUN (nd-unfolding/ensemble/ensemble_common.py:42), read from the module, never retyped.
sys.path.insert(1, str(_ND / "ensemble"))
import ensemble_common as ec  # noqa: E402

RECEIPTS = ("# v2f2d-receipts/1", ("kind", "class", "path", "sha256"))
MAPPING = ("# v2f2d-mapping/1", ("path", "member", "attempt", "owner", "evidence", "mode"))
SAVED_SCHEMA = ("# v2f2d-saved-schema/1", ("file_name", "writer", "writer_version", "arrays", "meta_keys"))
CLASS_MANIFEST_FMT = "# ensemble-class-manifest/2"   # the first line, as ensemble_class_verify writes and requires
CLASS_MANIFEST_2 = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
RECEIPT_KINDS = ("class-manifest", "class-report", "class-repeats")
DTYPES = ("float32", "float64")
OWNERS = {"required": ("required", None), "shared": ("shared", None), "C_resp": ("block", "C_resp"),
          "C_PL5D": ("block", "C_PL5D"), "nuwro": ("nuwro", None), "nuwro-saved": ("nuwro-saved", None)}
MODES = ("saved-reference", "reference-free")
COMPARATOR_KEYS = ("writer", "role", "meta_field", "arrays", "per_run", "relocation", "beside_sha",
                   "lateral_exception", "pins_pair")
META_FIELDS = ("meta", "meta_json")


class AdapterRefusal(RuntimeError):
    pass


def _hex64(x: str) -> bool:
    return len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def _rel(path: str, what: str) -> str:
    p = PurePosixPath(path)
    if not path or p.is_absolute() or any(x in ("", ".", "..") for x in path.split("/")):
        raise AdapterRefusal(f"{what}: {path!r} is not a relative path inside the stage")
    return path


def _table(text: str, fmt: tuple[str, tuple[str, ...]] | None, columns: tuple[str, ...], what: str) -> list[dict]:
    """Rows of a tab-separated table: an optional format line, then the header, then rows of exactly its columns,
    none empty. Blank lines are refused, as is a trailing tab."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if fmt is not None:
        if not lines or lines[0] != fmt[0]:
            raise AdapterRefusal(f"{what}: the first line is not {fmt[0]!r}")
        lines = lines[1:]
    if not lines or tuple(lines[0].split("\t")) != columns:
        raise AdapterRefusal(f"{what}: the header is not {columns}")
    rows = []
    for n, line in enumerate(lines[1:], start=2 + (fmt is not None)):
        cells = line.split("\t")
        if len(cells) != len(columns) or any(c == "" for c in cells):
            raise AdapterRefusal(f"{what} line {n}: {len(cells)} cells or an empty one, not {len(columns)}")
        rows.append(dict(zip(columns, cells)))
    return rows


def _sha256_regular(path: Path) -> str:
    """The sha256 of a regular file reached without a symlink at any component below the stage."""
    if not stat.S_ISREG(os.lstat(path).st_mode):
        raise AdapterRefusal(f"{path} is not a regular file")
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def _no_symlink_below(stage: Path, rel: str) -> Path:
    p = stage
    for part in rel.split("/"):
        p = p / part
        if p.is_symlink():
            raise AdapterRefusal(f"{rel}: {p} is a symlink")
    return p


# ------------------------------------------------------------------------------------------------- (3) receipts
def read_receipts(text: str) -> dict:
    """``v2f2d-receipts/1``: {"dtype": str, "rows": [{kind, class, path, sha256}]}."""
    rows = _table(text, (RECEIPTS[0], None), RECEIPTS[1], "v2f2d-receipts/1")
    dtypes = [r for r in rows if r["kind"] == "dtype"]
    if len(dtypes) != 1 or dtypes[0]["class"] != "-" or dtypes[0]["path"] != "-" \
            or dtypes[0]["sha256"] not in DTYPES:
        raise AdapterRefusal(f"v2f2d-receipts/1: not exactly one dtype row `dtype - - <{'|'.join(DTYPES)}>`")
    out, paths = [], set()
    for r in rows:
        if r is dtypes[0]:
            continue
        if r["kind"] not in RECEIPT_KINDS:
            raise AdapterRefusal(f"v2f2d-receipts/1: unknown kind {r['kind']!r}")
        _rel(r["path"], "v2f2d-receipts/1")
        if r["path"] in paths:
            raise AdapterRefusal(f"v2f2d-receipts/1: {r['path']} listed twice")
        if not _hex64(r["sha256"]):
            raise AdapterRefusal(f"v2f2d-receipts/1: {r['path']}'s sha256 is not 64 hex")
        paths.add(r["path"])
        out.append(r)
    return {"dtype": dtypes[0]["sha256"], "rows": out}


def authenticate_receipts(stage: Path, receipts: Path, expect_sha256: str) -> dict:
    """The receipt manifest by its pinned sha256, then each row's file under the stage by the row's sha256. A
    mismatch is a STOP: the manifest is the root of failure rule (i)'s authentication."""
    raw = receipts.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expect_sha256:
        raise ad.Stop(f"the receipt manifest {receipts} is not the pinned {expect_sha256}")
    try:
        parsed = read_receipts(raw.decode("utf-8"))
    except (UnicodeDecodeError, AdapterRefusal) as exc:
        raise ad.Stop(f"the pinned receipt manifest does not parse: {exc}")
    for r in parsed["rows"]:
        got = _sha256_regular(_no_symlink_below(Path(stage), r["path"]))
        if got != r["sha256"]:
            raise ad.Stop(f"{r['path']} has sha256 {got}, not the receipt manifest's {r['sha256']}")
    return parsed


# ----------------------------------------------------------------------------------- (1) the class manifest, /2
def read_class_manifest(text: str) -> list[dict]:
    """``ensemble-class-manifest/2`` rows, after its format line. ``rejected_attempts`` becomes a list (a repeated id is kept, so that
    classify sees conflicting evidence); ``-`` is the empty list. The accepted attempt must be the directory of
    ``done``."""
    rows = _table(text, (CLASS_MANIFEST_FMT, None), CLASS_MANIFEST_2, "ensemble-class-manifest/2")
    seen = set()
    for r in rows:
        if r["member"] in seen:
            raise AdapterRefusal(f"ensemble-class-manifest/2: member {r['member']} listed twice")
        seen.add(r["member"])
        _rel(r["attempt"], "ensemble-class-manifest/2 attempt")
        if str(PurePosixPath(r["done"]).parent) != r["attempt"]:
            raise AdapterRefusal(f"{r['member']}: attempt {r['attempt']!r} is not the directory of done "
                                 f"{r['done']!r}")
        r["rejected_attempts"] = [] if r["rejected_attempts"] == "-" else r["rejected_attempts"].split(",")
        if any(not a for a in r["rejected_attempts"]):
            raise AdapterRefusal(f"{r['member']}: an empty rejected attempt id")
        if r["rerun_sha256"] != "-" and not _hex64(r["rerun_sha256"]):
            raise AdapterRefusal(f"{r['member']}: rerun_sha256 is neither 64 hex nor -")
    return rows


def class_attempts(manifests: list[list[dict]]) -> tuple[dict[str, str], dict[str, object]]:
    """classify's ``accepted`` and ``rejected`` from authenticated class manifests. A rejected list with a repeated
    id is passed as a list, which classify takes as conflicting evidence; otherwise as a set."""
    accepted, rejected = {}, {}
    for rows in manifests:
        for r in rows:
            if r["member"] in accepted:
                raise ad.Stop(f"member {r['member']} has receipts in two class manifests")
            accepted[r["member"]] = r["attempt"]
            rej = r["rejected_attempts"]
            if rej:
                rejected[r["member"]] = set(rej) if len(set(rej)) == len(rej) else list(rej)
    return accepted, rejected


# --------------------------------------------------------------------------------------------------- (4) mapping
def read_mapping(text: str) -> dict:
    """``v2f2d-mapping/1``: {"mapping": {path: Located}, "owners": {member: Owner}, "mapped": paths,
    "modes": {member: mode}}. One owner and one mode per member; ``evidence`` = yes only for a block's class output,
    whose member is ``<block>:class``."""
    rows = _table(text, (MAPPING[0], None), MAPPING[1], "v2f2d-mapping/1")
    mapping, owners, modes = {}, {}, {}
    for r in rows:
        path = _rel(r["path"], "v2f2d-mapping/1")
        if path in mapping:
            raise AdapterRefusal(f"v2f2d-mapping/1: {path} listed twice")
        if r["owner"] not in OWNERS:
            raise AdapterRefusal(f"v2f2d-mapping/1: {path}: unknown owner {r['owner']!r}")
        if r["evidence"] not in ("yes", "no"):
            raise AdapterRefusal(f"v2f2d-mapping/1: {path}: evidence is {r['evidence']!r}, not yes or no")
        if r["mode"] not in MODES + ("-",):
            raise AdapterRefusal(f"v2f2d-mapping/1: {path}: unknown mode {r['mode']!r}")
        kind, block = OWNERS[r["owner"]]
        evidence = r["evidence"] == "yes"
        if evidence and (kind != "block" or r["member"] != f"{block}:class"):
            raise AdapterRefusal(f"v2f2d-mapping/1: {path}: evidence is a block's class output, member "
                                 f"<block>:class")
        if not evidence and kind == "block" and r["member"].endswith(":class"):
            raise AdapterRefusal(f"v2f2d-mapping/1: {path}: a class output must be marked evidence")
        attempt = None if r["attempt"] == "-" else r["attempt"]
        if attempt is not None:
            _rel(attempt, "v2f2d-mapping/1 attempt")
        owner = ad.Owner(kind, r["member"], block, evidence)
        if owners.setdefault(r["member"], owner) != owner:
            raise AdapterRefusal(f"v2f2d-mapping/1: member {r['member']} has two owners")
        if modes.setdefault(r["member"], r["mode"]) != r["mode"]:
            raise AdapterRefusal(f"v2f2d-mapping/1: member {r['member']} has two modes")
        mapping[path] = ad.Located(r["member"], attempt)
    return {"mapping": mapping, "owners": owners, "mapped": frozenset(mapping), "modes": modes}


# ------------------------------------------------------------------------------------------------ (5) comparator
def read_comparator(obj) -> dict:
    """One ``v2f2d-comparator/1`` object, checked: exactly its keys, per_run = ensemble_common.PER_RUN,
    meta_field in META_FIELDS, the map and list types, and pins_pair null or {old, new} of 64 hex."""
    if not isinstance(obj, dict) or tuple(sorted(obj)) != tuple(sorted(COMPARATOR_KEYS)):
        raise AdapterRefusal(f"v2f2d-comparator/1: keys {sorted(obj) if isinstance(obj, dict) else obj!r}, not "
                             f"{sorted(COMPARATOR_KEYS)}")
    who = f"{obj['writer']}/{obj['role']}"
    if not (isinstance(obj["writer"], str) and obj["writer"] and isinstance(obj["role"], str) and obj["role"]):
        raise AdapterRefusal("v2f2d-comparator/1: writer and role must be non-empty strings")
    if obj["meta_field"] not in META_FIELDS:
        raise AdapterRefusal(f"{who}: meta_field {obj['meta_field']!r} is not one of {META_FIELDS}")
    if tuple(obj["per_run"]) != tuple(ec.PER_RUN) or not isinstance(obj["per_run"], list):
        raise AdapterRefusal(f"{who}: per_run is not ensemble_common.PER_RUN {list(ec.PER_RUN)}")
    if not (isinstance(obj["arrays"], list) and obj["arrays"] and all(isinstance(a, str) and a for a in obj["arrays"])
            and len(set(obj["arrays"])) == len(obj["arrays"])):
        raise AdapterRefusal(f"{who}: arrays must be a non-empty list of distinct names")
    for k in ("relocation", "beside_sha"):
        if not isinstance(obj[k], dict):
            raise AdapterRefusal(f"{who}: {k} is not a map")
    if not all(isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)
               for v in obj["relocation"].values()):
        raise AdapterRefusal(f"{who}: relocation maps a key path to [saved spelling, rerun spelling]")
    if not all(isinstance(k, str) and isinstance(v, str) and k and v for k, v in obj["beside_sha"].items()):
        raise AdapterRefusal(f"{who}: beside_sha maps a path key to a sha key")
    if not (isinstance(obj["lateral_exception"], list) and all(isinstance(x, str) for x in obj["lateral_exception"])):
        raise AdapterRefusal(f"{who}: lateral_exception is a list of key paths")
    pp = obj["pins_pair"]
    if pp is not None and not (isinstance(pp, dict) and sorted(pp) == ["new", "old"]
                               and all(isinstance(v, str) and _hex64(v) for v in pp.values())):
        raise AdapterRefusal(f"{who}: pins_pair is null or {{old, new}} of 64 hex")
    return obj


def read_comparators(text: str) -> dict[tuple[str, str], dict]:
    """A JSON list of comparator objects, keyed by (writer, role); a repeated (writer, role) is refused."""
    try:
        objs = json.loads(text)
    except ValueError as exc:
        raise AdapterRefusal(f"v2f2d-comparator/1: not JSON: {exc}")
    if not isinstance(objs, list) or not objs:
        raise AdapterRefusal("v2f2d-comparator/1: not a non-empty list of objects")
    out = {}
    for o in objs:
        c = read_comparator(o)
        key = (c["writer"], c["role"])
        if key in out:
            raise AdapterRefusal(f"v2f2d-comparator/1: {key} listed twice")
        out[key] = c
    return out


# ------------------------------------------------------------------------------------------- (7) saved schemas
def read_saved_schema(text: str) -> dict[str, dict]:
    """``v2f2d-saved-schema/1`` by file name: arrays as [(name, dtype, shape tuple)], meta_keys as a list."""
    rows = _table(text, (SAVED_SCHEMA[0], None), SAVED_SCHEMA[1], "v2f2d-saved-schema/1")
    out = {}
    for r in rows:
        if r["file_name"] in out:
            raise AdapterRefusal(f"v2f2d-saved-schema/1: {r['file_name']} listed twice")
        arrays = []
        for e in r["arrays"].split(";"):
            parts = e.split(":")
            if len(parts) != 3 or not parts[0] or not parts[1]:
                raise AdapterRefusal(f"{r['file_name']}: array entry {e!r} is not name:dtype:shape")
            try:
                shape = tuple(int(x) for x in parts[2].split(",")) if parts[2] else ()
            except ValueError:
                raise AdapterRefusal(f"{r['file_name']}: array {parts[0]} has shape {parts[2]!r}")
            if any(n < 0 for n in shape):
                raise AdapterRefusal(f"{r['file_name']}: array {parts[0]} has a negative extent")
            arrays.append((parts[0], parts[1], shape))
        if len({a[0] for a in arrays}) != len(arrays):
            raise AdapterRefusal(f"{r['file_name']}: an array listed twice")
        keys = r["meta_keys"].split(";")
        if any(not k for k in keys) or len(set(keys)) != len(keys):
            raise AdapterRefusal(f"{r['file_name']}: meta_keys has an empty or repeated key")
        out[r["file_name"]] = {"writer": r["writer"], "writer_version": r["writer_version"], "arrays": arrays,
                               "meta_keys": keys}
    return out


# -------------------------------------------------------------------------------------- what the driver takes
def admission_inputs(stage: Path, receipts: Path, receipts_sha256: str, mapping_text: str,
                     fetched: list[str]) -> dict:
    """Failure rule (i), in its order: the receipt manifest and every file it lists authenticated; then the class
    manifests read from those authenticated bytes; then classify over the fetched files with the mapping's owners.
    Returns classify's (kept, aside, conflicts), the owners, the mapped paths, the modes and the dtype."""
    auth = authenticate_receipts(Path(stage), Path(receipts), receipts_sha256)
    manifests = []
    for r in auth["rows"]:
        if r["kind"] == "class-manifest":
            try:
                manifests.append(read_class_manifest((Path(stage) / r["path"]).read_text()))
            except AdapterRefusal as exc:
                raise ad.Stop(f"the authenticated class manifest {r['path']} does not parse: {exc}")
    m = read_mapping(mapping_text)
    accepted, rejected = class_attempts(manifests)
    kept, aside, conflicts = ad.classify(fetched, m["mapping"], m["owners"], accepted, rejected)
    return {"kept": kept, "aside": aside, "conflicts": conflicts, "owners": m["owners"], "mapped": m["mapped"],
            "modes": m["modes"], "dtype": auth["dtype"]}
