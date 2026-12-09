"""ENSEMBLE's class verifier (declaration §7 item 6): C-COMPLETE for one class against its FROZEN roster and its
class manifest (§5), with C-LINK recomputed for every side file and column.

    python3 -I -B ensemble_class_verify.py --class laterals --manifest M.tsv --expect-manifest-sha256 SHA \\
        --root DIR [--roster RELEASE-MANIFEST.tsv --expect-roster-sha256 SHA] [--expect-code-sha256 CODE.json] \\
        --report OUT.json

THE ROSTER is release-finegrid-20261207/RELEASE-MANIFEST.tsv (c4b08f33...), its `fine-grid unfold` rows by `ensemble`
(declaration §1). The class's members are exactly those rows: (file_name, sha256).

THE CLASS MANIFEST is a TSV written after the class's runs. Its schema is `ensemble-class-manifest/1`, and its header
line is exactly MANIFEST_COLUMNS. It has one row per member: the member's roster file_name and reference sha256, and
the relative paths (under --root) and sha256s of the member's done marker, product, side file and, for an (A) class,
its column ("-" otherwise). The verifier never searches for a file: it reads the paths the manifest names.

C-COMPLETE PASSES when every roster member of the class has a manifest row, and when for every row:
- the member and its reference sha256 are a roster row of this class (a member outside the roster is REFUSED);
- every named file is a regular file inside --root (no symlink, no `..`, no absolute path), and its sha256 is the
  manifest's;
- the done marker is its kind's (`ensemble-data/1` for (A), `ensemble-capture/1` for (B)) with verdict PASS. Its SHA256SUMS (in the done marker's directory) hashes to
  `sha256sums_sha256` and lists exactly its `products`. That list holds the product, the side file, the column (A) and
  run.json, each at the manifest's digest;
- run.json has verdict PASS, a named node (C-REPEAT needs it), and the product's sha256, identity and stem;
- the side file is `ensemble-union/1` and carries the product's identity, recomputed from the product (C-LINK). For
  (A), the column is `ensemble-column/1`: it carries the same identity, its array `w` has the meta's dtype and n_rows,
  and its input and table digests are the side file's.

C-SAMECODE's evidence: the side file's meta records the wrapper's code digests (`code_sha256`; ensemble_data.py
`wrapper_code_digests()`, ens_capture.py `code_digests()`). They must be one set across the class; that set is in the
report, and with --expect-code-sha256 (a JSON object, path -> sha256) it must equal the given set exactly.

The class is INCOMPLETE if a member is missing or fails; it is never filled by substitution. Exit 0 complete; 3
incomplete; 2 refused (bad inputs: a pin, the manifest's form, a member outside the roster). The report is written
either way, exclusively (it refuses an existing --report).

(A) or (B) is fixed per class from the declaration: §3.2 gives weight columns to the data classes only, and §4's
(A) count of 2,310 captures is those seven classes (1 + 2,000 + 80 + 175 + 10 + 11 + 34 = 2,311, the central shared).
A (B) class's done marker is `ensemble-capture/1`, in the same shape as ensemble_data's (run.json, SHA256SUMS, the
marker), written by ens_capture.py in the reference-free revision (agreed with limitation-resolver, 2026-12-09). Until
that lands no (B) member has one, so a (B) class is incomplete; this verifier does not guess.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import ensemble_common as common  # noqa: E402

ROSTER = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
ROSTER_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"
ROSTER_CONTENT = "fine-grid unfold"
MANIFEST_SCHEMA = "ensemble-class-manifest/1"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256")
DONE_SCHEMA = {"A": "ensemble-data/1", "B": "ensemble-capture/1"}
KIND = {"central (CV) result": "A", "C_stat set A": "A", "C_seed": "A", "universes": "A", "laterals": "A",
        "C_resp": "A", "C_PL,5D": "A",
        "closure and coverage (F0, 8,545)": "B", "model spread": "B", "LL5D null roles": "B", "LL5D toys": "B",
        "LL5D extras": "B"}
HEX64 = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    """The inputs themselves are wrong: exit 2, no verdict on the class."""


class Incomplete(Exception):
    """One member fails: the class is incomplete."""


def pinned(path, digest, what):
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != digest:
        raise Refused(f"{what} {path} is {got}, not {digest}")
    return raw


def roster_members(raw, klass):
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t"))
    members = {}
    for r in rows:
        if r["content"] != ROSTER_CONTENT or r["ensemble"] != klass:
            continue
        if r["file_name"] in members:
            raise Refused(f"the roster lists {r['file_name']} twice in {klass}")
        members[r["file_name"]] = r["sha256"]
    if not members:
        raise Refused(f"the roster has no {ROSTER_CONTENT!r} rows for class {klass!r}")
    return members


def manifest_rows(raw, kind):
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not text.endswith("\n") or "\r" in text or lines[0] != f"# {MANIFEST_SCHEMA}":
        raise Refused(f"the manifest does not start with '# {MANIFEST_SCHEMA}' or is not LF-terminated")
    if lines[1] != "\t".join(MANIFEST_COLUMNS):
        raise Refused("the manifest's header is not " + " ".join(MANIFEST_COLUMNS))
    rows = {}
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) != len(MANIFEST_COLUMNS):
            raise Refused(f"manifest line {n}: {len(cells)} cells")
        row = dict(zip(MANIFEST_COLUMNS, cells))
        if row["member"] in rows:
            raise Refused(f"manifest line {n}: {row['member']} is listed twice")
        for key in ("reference_sha256", "done_sha256", "product_sha256", "side_sha256"):
            if not HEX64.fullmatch(row[key]):
                raise Refused(f"manifest line {n}: {key} is not 64 hex")
        if kind == "A" and not HEX64.fullmatch(row["column_sha256"]):
            raise Refused(f"manifest line {n}: an (A) member needs its column")
        if kind == "B" and (row["column"], row["column_sha256"]) != ("-", "-"):
            raise Refused(f"manifest line {n}: a (B) member has no column")
        rows[row["member"]] = row
    return rows


def inside(root, rel):
    """The file a manifest path names: relative, no `..`, no symlink at any level, a regular file under root."""
    if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):
        raise Incomplete(f"{rel!r} is not a plain relative path")
    path = root
    for part in rel.split("/"):
        path = path / part
        if path.is_symlink():
            raise Incomplete(f"{rel} passes through a symlink")
    if not path.is_file():
        raise Incomplete(f"{rel} is not a regular file")
    return path


def load_hashed(path, digest, what):
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != digest:
        raise Incomplete(f"{what} {path.name} is {got}, not the manifest's {digest}")
    return raw


def npz(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: np.array(z[k]) for k in z.files}


def meta_of(arrays, what):
    if "meta" not in arrays:
        raise Incomplete(f"{what} has no meta")
    return json.loads(str(arrays["meta"]))


def check_member(root, row, kind):
    files = {k: inside(root, row[k]) for k in ("done", "product", "side") + (("column",) if kind == "A" else ())}
    raw = {k: load_hashed(files[k], row[f"{k}_sha256"], k) for k in files}
    done = json.loads(raw["done"])
    if done.get("schema") != DONE_SCHEMA[kind] or done.get("verdict") != "PASS":
        raise Incomplete(f"the done marker is {done.get('schema')!r} with verdict {done.get('verdict')!r}")
    ddir = files["done"].parent
    products = done.get("products")
    if not isinstance(products, dict):
        raise Incomplete("the done marker lists no products")
    sums = load_hashed(inside(root, os.path.relpath(ddir / "SHA256SUMS", root)), done.get("sha256sums_sha256") or "",
                       "SHA256SUMS")
    listed = common_parse_sums(sums)
    if listed != products:
        raise Incomplete("SHA256SUMS does not list exactly the done marker's products")
    for k in files:
        if k == "done":
            continue
        try:
            rel = files[k].relative_to(ddir).as_posix()
        except ValueError:
            raise Incomplete(f"the {k} is not in the done marker's directory") from None
        if products.get(rel) != row[f"{k}_sha256"]:
            raise Incomplete(f"the done marker does not list the {k} {rel} at the manifest's digest")
    run_raw = load_hashed(inside(root, os.path.relpath(ddir / "run.json", root)), products.get("run.json") or "",
                          "run.json")
    run = json.loads(run_raw)
    product = npz(raw["product"])
    identity = common.product_identity_sha256(product)
    want = {"verdict": "PASS", "product_sha256": row["product_sha256"], "product_identity_sha256": identity,
            "stem": files["product"].name[:-len(".npz")] if files["product"].name.endswith(".npz") else None}
    for key, value in want.items():
        if run.get(key) != value:
            raise Incomplete(f"run.json {key} is {run.get(key)!r}, not {value!r}")
    if not isinstance(run.get("node"), str) or not run["node"]:
        raise Incomplete("run.json names no node")
    side = npz(raw["side"])
    side_meta = meta_of(side, "the side file")
    if side_meta.get("schema") != common.SCHEMA_UNION or "union_xsec" not in side:
        raise Incomplete("the side file is not an ensemble-union/1 file with union_xsec")
    try:
        common.check_product_link(side_meta, product)
    except common.Refused as exc:
        raise Incomplete(f"side file: {exc}") from None
    code = side_meta.get("code_sha256")
    if not isinstance(code, dict) or not code or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in code.values()):
        raise Incomplete("the side file records no code_sha256 (C-SAMECODE)")
    result = {"product_identity_sha256": identity, "node": run["node"], "slurm_job": run.get("slurm_job"),
              "code_sha256": code}
    if kind == "A":
        col = npz(raw["column"])
        col_meta = meta_of(col, "the column")
        if col_meta.get("schema") != common.SCHEMA_COLUMN or set(col) != {"w", "meta"}:
            raise Incomplete("the column is not an ensemble-column/1 file of w and meta")
        if col_meta.get("product_identity_sha256") != identity:
            raise Incomplete("column: C-LINK: its product_identity_sha256 is not this product's")
        w = col["w"]
        if w.ndim != 1 or w.dtype.name != col_meta.get("dtype") or w.size != col_meta.get("n_rows"):
            raise Incomplete(f"column: w is {w.dtype.name}[{w.size}], meta says {col_meta.get('dtype')}"
                             f"[{col_meta.get('n_rows')}]")
        for key in ("input_npz_sha256", "table_sha256", "definition"):
            if col_meta.get(key) != side_meta.get(key):
                raise Incomplete(f"column and side file disagree on {key}")
        result["dtype"] = w.dtype.name
    return result


def common_parse_sums(raw):
    """SHA256SUMS in exactly the form evw5d.sums_text writes: `<sha256>  <path>` lines, sorted, LF, no duplicates."""
    text = raw.decode("ascii", errors="strict")
    if not text.endswith("\n") or "\r" in text:
        raise Incomplete("SHA256SUMS is not LF-terminated")
    out = {}
    for line in text[:-1].split("\n"):
        digest, sep, path = line.partition("  ")
        if not sep or not HEX64.fullmatch(digest) or not path or path in out:
            raise Incomplete(f"SHA256SUMS line {line!r} is malformed or repeated")
        out[path] = digest
    if list(out) != sorted(out):
        raise Incomplete("SHA256SUMS is not sorted")
    return out


def verify(a):
    if a.klass not in KIND:
        raise Refused(f"class {a.klass!r} is not one of the declaration's: {sorted(KIND)}")
    kind = KIND[a.klass]
    members = roster_members(pinned(a.roster, a.expect_roster_sha256, "the roster"), a.klass)
    rows = manifest_rows(pinned(a.manifest, a.expect_manifest_sha256, "the manifest"), kind)
    outside = sorted(m for m in rows if members.get(m) != rows[m]["reference_sha256"])
    if outside:
        raise Refused(f"{len(outside)} manifest member(s) are not roster members of {a.klass} at their reference "
                      f"sha256 (C-COMPLETE refuses them): {outside[:5]}")
    expect_code = None
    if a.expect_code_sha256 is not None:
        expect_code = json.loads(Path(a.expect_code_sha256).read_text())
        if not isinstance(expect_code, dict) or not expect_code or not all(
                isinstance(v, str) and HEX64.fullmatch(v) for v in expect_code.values()):
            raise Refused("--expect-code-sha256 is not a JSON object of path -> sha256")
    root = Path(a.root).resolve()
    report = {"schema": "ensemble-class-verify/1", "class": a.klass, "kind": kind,
              "roster": {"path": str(a.roster), "sha256": a.expect_roster_sha256, "members": len(members)},
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}}
    for name in sorted(rows):
        try:
            report["members"][name] = check_member(root, rows[name], kind)
        except (Incomplete, OSError, ValueError, KeyError, UnicodeDecodeError) as exc:
            report["failed"][name] = str(exc)
    codes = {json.dumps(m["code_sha256"], sort_keys=True) for m in report["members"].values()}
    report["code_sha256"] = json.loads(codes.pop()) if len(codes) == 1 else None
    report["code_uniform"] = len(codes) == 0 and report["code_sha256"] is not None
    if report["members"] and not report["code_uniform"]:
        report["code_error"] = "the members' side files record more than one code set (C-SAMECODE)"
    elif expect_code is not None and report["code_sha256"] != expect_code:
        report["code_error"] = "the class's code set is not --expect-code-sha256's (C-SAMECODE)"
    report["C-COMPLETE"] = {"pass": not report["missing"] and not report["failed"] and "code_error" not in report,
                            "n_roster": len(members), "n_verified": len(report["members"]),
                            "n_missing": len(report["missing"]), "n_failed": len(report["failed"])}
    return report


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--roster", type=Path, default=ROSTER)
    ap.add_argument("--expect-roster-sha256", default=ROSTER_SHA)
    ap.add_argument("--expect-code-sha256", type=Path, help="JSON object path -> sha256 the class's code set must equal")
    ap.add_argument("--report", type=Path, required=True)
    return ap.parse_args(argv)


def main(argv=None):
    a = parse(argv)
    try:
        if os.path.lexists(a.report):
            raise Refused(f"{a.report} exists")
        report = verify(a)
    except (Refused, OSError, ValueError, KeyError, UnicodeDecodeError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    with open(a.report, "x") as fh:
        fh.write(json.dumps(report, indent=1, sort_keys=True) + "\n")
    c = report["C-COMPLETE"]
    print(f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} {c['n_verified']}/{c['n_roster']} verified, "
          f"{c['n_missing']} missing, {c['n_failed']} failed")
    return 0 if c["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
