"""ENSEMBLE's class verifier (declaration §7 item 6): C-COMPLETE for one class against its FROZEN roster and its
class manifest (§5), with C-LINK recomputed for every side file and column.

    python3 -I -B ensemble_class_verify.py --class laterals --manifest M.tsv --expect-manifest-sha256 SHA \\
        --root DIR [--expect-code-sha256 CODE.json] [--repeats R.tsv --expect-repeats-sha256 SHA] --report OUT.json

THE ROSTER is release-finegrid-20261207/RELEASE-MANIFEST.tsv (c4b08f33...), its `fine-grid unfold` rows by `ensemble`
(declaration §1). The class's members are exactly those rows: (file_name, sha256). No option replaces it.

THE CLASS MANIFEST is a TSV written after the class's runs. Its schema is `ensemble-class-manifest/2` (the V2-F2D
pin-manifest schema rev 3, (1), bound by DECISION-20261209c), and its header line is exactly MANIFEST_COLUMNS. It has
one row per member: the member's roster file_name and reference sha256, and the relative paths (under --root) and
sha256s of the member's done marker, product, side file and, for an (A) class, its column ("-" otherwise). Version 2
adds three columns:
- `attempt`: the accepted attempt id, which must be the directory of `done` (an attempt is one --out directory;
  several rows may name one attempt, since one invocation can write several members);
- `rejected_attempts`: comma-separated attempt ids, or "-". Each is a directory holding STOP.json, or a done marker
  whose verdict is not PASS, and no PASS marker. An attempt both accepted and rejected, or named twice, is refused;
- `rerun_sha256`: the sha256 of the member's `ensemble-rerun/1` result (control 9) for a (B) member in the
  reproduction mode, "-" otherwise. (A)'s control 9 is in its run record's controls; a reference-free member has none.
The verifier never searches for a file: it reads the paths the manifest names (and, for a rejected attempt, the
directory's own listing).

C-COMPLETE PASSES when every roster member of the class has a manifest row, and when for every row:
- the member and its reference sha256 are a roster row of this class (a member outside the roster is REFUSED);
- the row's product file is named the member: one run cannot stand for another member's row;
- every named file is a regular file inside --root (no symlink, no `..`, no absolute path; read with O_NOFOLLOW at
  every component), and its sha256 is the manifest's;
- the done marker is its kind's, with verdict PASS and no repeated key, laid out as its wrapper writes it:
  (A) `ensemble_data.done`, `SHA256SUMS` and `run.json` (ensemble_data.publish_verdict); (B) `<stem>.done`, whose
  `sha256sums` is `<stem>.SHA256SUMS` and whose `run_record` is `ensemble-union/<stem>.json`
  (ens_capture.finish_run). The SUMS hash to `sha256sums_sha256` and list exactly the marker's `products`; the list
  holds the product, the side file, the column (A) and the run record, each at the manifest's digest; and EVERY
  listed file is opened and hashed;
- the run record has verdict PASS and a named node (C-REPEAT needs it). Its product record (the record itself for
  (A); for (B) the ONE `side_files` entry of this product, with this side file, and a passing `complete`) has the
  product's sha256, identity and stem;
- the product holds no 0-d array but its meta (C-LINK's identity cannot tell 0-d from length one);
- the side file is `ensemble-union/1` and carries the product's identity, recomputed from the product (C-LINK). For
  (A), the column is `ensemble-column/1`: it carries the same identity, its array `w` has the meta's dtype and n_rows,
  and its input and table digests are the side file's.

Each verified member's report entry also carries its `attempt`, its `run_record_sha256` (the done marker's listed digest,
re-hashed), its run record's `writer` and `mode` (`reproduction` or `reference-free`) and `reference_free`.

C-REPEAT (ENSEMBLE §0.1; schema rev 3, (2)), from a pinned --repeats TSV, `ensemble-class-repeats/1`, with columns
REPEATS_COLUMNS. Each row is one witness: a separate attempt of a verified member, in the member's own layout (it is
verified as the member is, with the product, side file and column found in its marker's listing by the row's digests),
on ANOTHER node, by the same writer in the same mode, whose product equals the member's under `check_rerun` and whose
side file and column are the member's bit for bit. C-REPEAT PASSES when every witness passes and every node, and every
writer, that produced an accepted reference-free member has a passing witness of a reference-free member.

C-SAMECODE's evidence: the side file's meta records the wrapper's code digests (`code_sha256`; ensemble_data.py
`wrapper_code_digests()`, ens_capture.py `code_digests()`). They must be one set across the class; that set is in the
report, and with --expect-code-sha256 (a JSON object, path -> sha256) it must equal the given set exactly.

The class is INCOMPLETE if a member is missing or fails; it is never filled by substitution. Exit 0 when C-COMPLETE and
C-REPEAT pass; 3 when either does not; 2 refused (bad inputs: a pin, the manifest's form, a member outside the roster). The report is written
either way, exclusively (it refuses an existing --report).

(A) or (B) is fixed per class from the declaration: §3.2 gives weight columns to the data classes only, and §4's
(A) count of 2,310 captures is those seven classes (1 + 2,000 + 80 + 175 + 10 + 11 + 34 = 2,311, the central shared).
A (B) member's evidence is ens_capture.finish_run's (the reference-free revision, #1900); one (B) marker may hold
several members of one invocation.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import zipfile
import zlib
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
ROSTER_COLUMNS = ("ensemble", "set", "replica_id", "content", "file_name", "sha256", "bytes", "location", "verification",
                  "pin", "bytes_record")
A_DONE = "ensemble_data.done"          # ensemble_data.DONE
B_SIDE_DIR = "ensemble-union"          # ens_capture.SIDE_DIR
MANIFEST_SCHEMA = "ensemble-class-manifest/2"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
REPEATS_SCHEMA = "ensemble-class-repeats/1"
REPEATS_COLUMNS = ("member", "attempt", "done", "done_sha256", "product_sha256", "side_sha256", "column_sha256")
INPUTS_SCHEMA = "ensemble-class-inputs/1"
INPUTS_COLUMNS = ("member", "input_npz_sha256", "rerun")
RERUN_SCHEMA = "ensemble-rerun/1"
# (c)'s accepted per-member rerun results: the wrapper's rerun-check (ensemble-rerun/1) and the LL5D set-rerun routes'
# checkers, tier3's ens_ll5d_fix.py --fix-validation (ensemble-fixval/1) and ens_ll5d_cbind.py (ensemble-cbind/1). The
# real LL5D fetch (ll5d-launch-run-20261217, PW ensemble-ll5d-rerun-20261217T142204Z) holds 4 + 4 of the last two and
# none of the first; each is n_checked 1, member_set empty, one row of product/pass/saved_sha256/remade_sha256.
RERUN_SCHEMAS = ("ensemble-rerun/1", "ensemble-fixval/1", "ensemble-cbind/1")
B_DEFINITION = "135"                           # the release roster's definition: every (B) class verified here
MODES = ("reproduction", "reference-free")   # ensemble_data.MODES; RunMode.record()'s `mode`
# A (B) member's run record may also be an LL5D writer's (ens-build, 2026-12-18): ens_ll5d_fix.FixValidationMode.record()
# sets mode fixval_core.MODE "fix-validation", ens_ll5d_cbind's record sets MODE "cbind-code-delta" (FixFreeMode keeps
# "reference-free"). Each of these reproduces a saved reference, so (c) binds its rerun result. (A) keeps MODES.
B_RERUN_MODES = ("reproduction", "fix-validation", "cbind-code-delta")
B_MODES = B_RERUN_MODES + ("reference-free",)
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
    """The frozen roster's ``fine-grid unfold`` rows of ``klass``: file_name -> sha256. The header is exactly
    ROSTER_COLUMNS, lines are LF and every row has every cell (#1899 read 1, Q3). A file_name appears once in a class;
    one product may be a member of two classes (L-5D-PV_e_closure_nuwro, L-5D-PV_e_genie_mec: closure and model
    spread, the director's pvl ruling of 2026-12-09)."""
    text = raw.decode("utf-8")
    if "\r" in text or not text.endswith("\n"):
        raise Refused("the roster is not LF-terminated")
    lines = text[:-1].split("\n")
    if tuple(lines[0].split("\t")) != ROSTER_COLUMNS:
        raise Refused("the roster's header is not " + " ".join(ROSTER_COLUMNS))
    members = {}
    for n, line in enumerate(lines[1:], start=2):
        cells = line.split("\t")
        if len(cells) != len(ROSTER_COLUMNS):
            raise Refused(f"roster line {n}: {len(cells)} cells")
        r = dict(zip(ROSTER_COLUMNS, cells))
        if r["content"] != ROSTER_CONTENT or r["ensemble"] != klass:
            continue
        if r["file_name"] in members:
            raise Refused(f"the roster lists {r['file_name']} twice in {klass}")
        if "/" in r["file_name"] or not r["file_name"].endswith(".npz"):
            raise Refused(f"roster line {n}: {r['file_name']!r} is not a product file name")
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
        row["rejected"] = attempt_columns(row, f"manifest line {n}")
        if row["rerun_sha256"] != "-" and not HEX64.fullmatch(row["rerun_sha256"]):
            raise Refused(f"manifest line {n}: rerun_sha256 is neither 64 hex nor -")
        rows[row["member"]] = row
    accepted = {r["attempt"] for r in rows.values()}
    for name, row in sorted(rows.items()):        # conflicting evidence: an attempt both accepted and rejected
        both = sorted(accepted & set(row["rejected"]))
        if both:
            raise Refused(f"{name}: rejected attempt(s) {both} are also an accepted attempt (conflicting evidence)")
    return rows


def attempt_of(done, what):
    """An attempt's id: the directory of its done marker, relative to --root (schema rev 3, (1))."""
    if not isinstance(done, str) or "/" not in done:
        raise Refused(f"{what}: done {done!r} is not inside an attempt directory")
    return done.rsplit("/", 1)[0]


def plain_id(rel, what):
    try:
        return plain(rel)
    except Incomplete:
        raise Refused(f"{what}: attempt {rel!r} is not a plain relative path") from None


def attempt_columns(row, what):
    """The row's accepted attempt (the directory of its done) and its rejected attempts, as text."""
    if plain_id(row["attempt"], what) != attempt_of(row["done"], what):
        raise Refused(f"{what}: attempt {row['attempt']!r} is not the directory of done {row['done']!r}")
    if row["rejected_attempts"] == "-":
        return []
    rejected = row["rejected_attempts"].split(",")
    for rel in rejected:
        plain_id(rel, what)
    if len(set(rejected)) != len(rejected):
        raise Refused(f"{what}: a rejected attempt is named twice")
    if row["attempt"] in rejected:
        raise Refused(f"{what}: the accepted attempt is also rejected (conflicting evidence)")
    return rejected


def repeats_rows(raw, kind, rows):
    """--repeats, ``ensemble-class-repeats/1``: one row per witness of a manifest member, at an attempt that is no
    manifest row's accepted or rejected attempt, named once per member."""
    text = raw.decode("utf-8")
    lines = text.split("\n")
    if not text.endswith("\n") or "\r" in text or lines[0] != f"# {REPEATS_SCHEMA}":
        raise Refused(f"the repeats table does not start with '# {REPEATS_SCHEMA}' or is not LF-terminated")
    if lines[1] != "\t".join(REPEATS_COLUMNS):
        raise Refused("the repeats table's header is not " + " ".join(REPEATS_COLUMNS))
    taken = {r["attempt"] for r in rows.values()} | {a for r in rows.values() for a in r["rejected"]}
    out, seen = [], set()
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) != len(REPEATS_COLUMNS):
            raise Refused(f"repeats line {n}: {len(cells)} cells")
        row = dict(zip(REPEATS_COLUMNS, cells))
        what = f"repeats line {n}"
        if row["member"] not in rows:
            raise Refused(f"{what}: {row['member']} is not a manifest member")
        if plain_id(row["attempt"], what) != attempt_of(row["done"], what):
            raise Refused(f"{what}: attempt {row['attempt']!r} is not the directory of done {row['done']!r}")
        if row["attempt"] in taken:
            raise Refused(f"{what}: attempt {row['attempt']} is a manifest row's own attempt, not a separate one")
        if (row["member"], row["attempt"]) in seen:
            raise Refused(f"{what}: {row['member']} at {row['attempt']} is listed twice")
        seen.add((row["member"], row["attempt"]))
        for key in ("done_sha256", "product_sha256", "side_sha256"):
            if not HEX64.fullmatch(row[key]):
                raise Refused(f"{what}: {key} is not 64 hex")
        if (kind == "A") != bool(HEX64.fullmatch(row["column_sha256"])) or (kind == "B" and row["column_sha256"] != "-"):
            raise Refused(f"{what}: column_sha256 is 64 hex for an (A) class and - for a (B) class")
        out.append(row)
    return out


def plain(rel):
    if not isinstance(rel, str) or not rel or rel.startswith("/") or any(
            part in ("", ".", "..") for part in rel.split("/")):
        raise Incomplete(f"{rel!r} is not a plain relative path")
    return rel


def inside(root, rel):
    """The file a manifest path names: relative, no `..`, no symlink at any level, a regular file under root."""
    path = root
    for part in plain(rel).split("/"):
        path = path / part
        if path.is_symlink():
            raise Incomplete(f"{rel} passes through a symlink")
    if not path.is_file():
        raise Incomplete(f"{rel} is not a regular file")
    return path


DIR_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_DIRECTORY", 0)


class Root:
    """--root, opened ONCE as a directory descriptor (never resolved through a symlink): every read walks down from
    this descriptor, so replacing --root or an ancestor of it later cannot redirect a read (#1899 read 2, Q2 MAJOR)."""

    def __init__(self, path):
        self.path = Path(os.path.abspath(path))
        if self.path.is_symlink():
            raise Refused(f"--root {path} is a symlink")
        self.fd = os.open(self.path, DIR_FLAGS)

    def close(self):
        os.close(self.fd)


def read_inside(root, rel):
    """Open the file ``rel`` names under root with O_NOFOLLOW at every component, walking down from root's ONE
    descriptor, so a component renamed into a symlink after ``inside`` checked it cannot redirect the read outside
    root (#1899 read 1, M7; read 2). ``root`` is a Root, or a path opened for this one read."""
    anchor = root if isinstance(root, Root) else Root(root)
    try:
        inside(anchor.path, rel)
        fd = anchor.fd
        try:
            parts = rel.split("/")
            for part in parts[:-1]:
                nxt = os.open(part, DIR_FLAGS, dir_fd=fd)
                if fd != anchor.fd:
                    os.close(fd)
                fd = nxt
            leaf = os.open(parts[-1], os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=fd)
        finally:
            if fd != anchor.fd:
                os.close(fd)
    finally:
        if anchor is not root:
            anchor.close()
    with os.fdopen(leaf, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise Incomplete(f"{rel} is not a regular file")
        return fh.read()


def list_inside(root, rel):
    """The entries of the directory ``rel`` under root, walked down from root's one descriptor with O_NOFOLLOW at every
    component: name -> whether it is a regular file (lstat, never followed)."""
    plain(rel)
    fd = root.fd
    try:
        for part in rel.split("/"):
            try:
                nxt = os.open(part, DIR_FLAGS, dir_fd=fd)
            except OSError:
                raise Incomplete(f"{rel} is not a directory (or passes through a symlink)") from None
            if fd != root.fd:
                os.close(fd)
            fd = nxt
        return {name: stat.S_ISREG(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode)
                for name in os.listdir(fd)}
    finally:
        if fd != root.fd:
            os.close(fd)


def is_marker(name, kind):
    """A done marker's file name: (A) ``ensemble_data.done``; (B) ``<record stem>.done``."""
    return name == A_DONE if kind == "A" else name.endswith(".done") and name != ".done"


def one_invocation(markers, rel):
    """One invocation per --out (the director's ruling on #1918, 2026-12-09): an attempt id is a directory, so a
    directory holding two invocations' markers would make one id both accepted and rejected. A package that shares an
    out directory is refused, never resolved per member."""
    if len(markers) > 1:
        raise Refused(f"attempt {rel} holds {len(markers)} done markers {markers}: every invocation needs its own --out")


def check_rejected(root, rel, kind):
    """A rejected attempt (schema rev 3, (1)): a directory holding STOP.json, or a done marker of its kind whose
    verdict is not PASS, and NO marker whose verdict is PASS (that would make it an accepted attempt too)."""
    entries = list_inside(root, rel)
    markers = sorted(n for n in entries if is_marker(n, kind))
    one_invocation(markers, rel)
    verdicts = {}
    for name in markers:
        if not entries[name]:
            raise Incomplete(f"rejected attempt {rel}: {name} is not a regular file")
        verdicts[name] = strict_json(read_inside(root, f"{rel}/{name}"), f"{rel}/{name}").get("verdict")
    passed = sorted(n for n, verdict in verdicts.items() if verdict == "PASS")
    if passed:
        raise Incomplete(f"rejected attempt {rel} holds a PASS done marker {passed}")
    if not entries.get("STOP.json") and not verdicts:
        raise Incomplete(f"rejected attempt {rel} holds neither STOP.json nor a non-PASS done marker")
    return {"stop": bool(entries.get("STOP.json")), "markers": verdicts}


def load_hashed(root, rel, digest, what, cache=None):
    """The bytes of ``rel`` under root, which must hash to ``digest``. ``cache`` (rel -> sha256) spares a re-hash of
    a file another member of the same invocation already checked; the bytes are read either way when returned."""
    raw = read_inside(root, rel)
    got = hashlib.sha256(raw).hexdigest()
    if cache is not None:
        cache[rel] = got
    if got != digest:
        raise Incomplete(f"{what} {rel} is {got}, not the manifest's {digest}")
    return raw


def strict_json(raw, what):
    """A JSON object with no repeated key (a marker with two ``verdict`` keys is refused; #1899 read 1, M5)."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(keys) != len(set(keys)):
            raise Incomplete(f"{what} repeats a key")
        return dict(items)
    doc = json.loads(raw, object_pairs_hook=pairs)
    if not isinstance(doc, dict):
        raise Incomplete(f"{what} is not a JSON object")
    return doc


def npz(raw, what):
    z = np.load(io.BytesIO(raw), allow_pickle=False)
    if not isinstance(z, np.lib.npyio.NpzFile):
        raise Incomplete(f"{what} is not an npz archive")
    with z:
        return {k: np.array(z[k]) for k in z.files}


def meta_of(arrays, what):
    if "meta" not in arrays or arrays["meta"].ndim != 0:
        raise Incomplete(f"{what} has no scalar meta")
    meta = json.loads(str(arrays["meta"]))
    if not isinstance(meta, dict):
        raise Incomplete(f"{what}'s meta is not a JSON object")
    return meta


def layout(kind, done_rel, marker):
    """The run evidence's file names, as each wrapper writes them. (A) ``publish_verdict``: ``ensemble_data.done``,
    ``SHA256SUMS``, ``run.json``. (B) ``ens_capture.finish_run``: ``<stem>.done``, the marker's ``sha256sums`` =
    ``<stem>.SHA256SUMS`` and ``run_record`` = ``ensemble-union/<stem>.json`` (#1899 read 1, B2)."""
    name = done_rel.rsplit("/", 1)[-1]
    if kind == "A":
        if name != A_DONE:
            raise Incomplete(f"an (A) done marker is {A_DONE}, not {name}")
        return "SHA256SUMS", "run.json"
    if not name.endswith(".done") or len(name) == len(".done"):
        raise Incomplete(f"a (B) done marker is <record stem>.done, not {name}")
    stem = name[:-len(".done")]
    want = (f"{stem}.SHA256SUMS", f"{B_SIDE_DIR}/{stem}.json")
    got = (marker.get("sha256sums"), marker.get("run_record"))
    if got != want:
        raise Incomplete(f"the (B) marker names {got}, not finish_run's {want}")
    return want


def check_member(root, row, kind, cache):
    member = row["member"]
    stem = member[:-len(".npz")]
    names = ("done", "product", "side") + (("column",) if kind == "A" else ())
    rels = {k: plain(row[k]) for k in names}
    raw = {k: load_hashed(root, rels[k], row[f"{k}_sha256"], k) for k in names}
    if rels["product"].rsplit("/", 1)[-1] != member:          # the row's own product (#1899 read 1, B1)
        raise Incomplete(f"the row's product {rels['product']} is not the member {member}")
    done = strict_json(raw["done"], "the done marker")
    if done.get("schema") != DONE_SCHEMA[kind] or done.get("verdict") != "PASS":
        raise Incomplete(f"the done marker is {done.get('schema')!r} with verdict {done.get('verdict')!r}")
    ddir = rels["done"].rsplit("/", 1)[0] if "/" in rels["done"] else ""
    sums_name, record_name = layout(kind, rels["done"], done)
    one_invocation(sorted(n for n in list_inside(root, ddir) if is_marker(n, kind)), ddir)

    def under(rel):
        return f"{ddir}/{plain(rel)}" if ddir else plain(rel)
    products = done.get("products")
    if not isinstance(products, dict) or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in products.values()):
        raise Incomplete("the done marker lists no products")
    sums = load_hashed(root, under(sums_name), done.get("sha256sums_sha256") or "", sums_name)
    if common_parse_sums(sums) != products:
        raise Incomplete(f"{sums_name} does not list exactly the done marker's products")
    if record_name not in products:
        raise Incomplete(f"the done marker does not list its run record {record_name}")
    for k in names:
        if k == "done":
            continue
        prefix = f"{ddir}/" if ddir else ""
        if not rels[k].startswith(prefix):
            raise Incomplete(f"the {k} is not in the done marker's directory")
        if products.get(rels[k][len(prefix):]) != row[f"{k}_sha256"]:
            raise Incomplete(f"the done marker does not list the {k} {rels[k]} at the manifest's digest")
    for rel, digest in sorted(products.items()):              # every listed file is opened and hashed (M5)
        full = under(rel)
        if cache.get(full) != digest:
            load_hashed(root, full, digest, "a listed file", cache)
    # the record is parsed from the bytes it was hashed in, never a second open (#1899 read 2, BLOCKER 2)
    run = strict_json(load_hashed(root, under(record_name), products[record_name], "the run record"), "the run record")
    product = npz(raw["product"], "the product")
    meta_of(product, "the product")
    zero_d = sorted(k for k, a in product.items() if k != "meta" and a.ndim == 0)
    if zero_d:                                                # C-LINK's identity cannot tell 0-d from (1,) (M4)
        raise Incomplete(f"the product's arrays {zero_d} are 0-d")
    identity = common.product_identity_sha256(product)
    if run.get("verdict") != "PASS":
        raise Incomplete(f"the run record's verdict is {run.get('verdict')!r}")
    if not isinstance(run.get("node"), str) or not run["node"]:
        raise Incomplete("the run record names no node")
    modes = B_MODES if kind == "B" else MODES
    if run.get("mode") not in modes:
        raise Incomplete(f"the run record's mode is {run.get('mode')!r}, not one of {modes}")
    want_rerun = kind == "B" and run["mode"] in B_RERUN_MODES
    if want_rerun != bool(HEX64.fullmatch(row["rerun_sha256"])):
        raise Incomplete(f"rerun_sha256 is {row['rerun_sha256']!r}: a (B) reproduction member binds its "
                         f"ensemble-rerun/1 result, any other member has none (-)")
    if kind == "A":
        entry = run
        if run.get("reference_sha256") != row["reference_sha256"]:     # C-BIND against THIS member's reference
            raise Incomplete(f"the run record's reference_sha256 {run.get('reference_sha256')!r} is not the member's "
                             f"roster reference (#1899 read 2, BLOCKER 1)")
    else:                                                     # finish_run: the product's record in side_files (B2)
        entries = [e for e in run.get("side_files") or () if isinstance(e, dict) and e.get("product") == member]
        if len(entries) != 1:
            raise Incomplete(f"the run record has {len(entries)} side_files records of {member}, not one")
        entry = entries[0]
        side_name = rels["side"].rsplit("/", 1)[-1]
        prefix = f"{ddir}/" if ddir else ""
        if (rels["product"], rels["side"]) != (prefix + member, f"{prefix}{B_SIDE_DIR}/{side_name}"):
            raise Incomplete(f"the product and side are not where finish_run lists them: {member} and "
                             f"{B_SIDE_DIR}/{side_name} beside the marker (#1899 read 2, Q3)")
        if (entry.get("side"), entry.get("side_sha256")) != (side_name, row["side_sha256"]):
            raise Incomplete(f"the run record's side file of {member} is not {side_name} at the manifest's digest")
        if not (isinstance(run.get("complete"), dict) and run["complete"].get("pass") is True):
            raise Incomplete("the run record's complete() did not pass")
    want = {"product_sha256": row["product_sha256"], "product_identity_sha256": identity, "stem": stem}
    for key, value in want.items():
        if entry.get(key) != value:
            raise Incomplete(f"the run record's {key} is {entry.get(key)!r}, not {value!r}")
    side = npz(raw["side"], "the side file")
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
              "code_sha256": code, "attempt": ddir, "run_record_sha256": products[record_name],
              "writer": run.get("writer"), "mode": run["mode"], "reference_free": run["mode"] == "reference-free",
              "rejected_attempts": list(row.get("rejected") or ()), "rerun_sha256": row["rerun_sha256"]}
    if kind == "A":
        col = npz(raw["column"], "the column")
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


def listed(products, digest, what):
    """The one path the done marker lists at ``digest`` (check_member then binds the product's name to the member)."""
    hits = [p for p, d in products.items() if d == digest]
    if len(hits) != 1:
        raise Incomplete(f"the witness's marker lists {len(hits)} {what}s at the row's digest, not one")
    return hits[0]


def check_witness(root, rep, kind, member_row, member, cache):
    """One C-REPEAT witness: verified as a member is, then equal to the member's run (check_rerun on the product,
    bit for bit on the side file and column), on another node, by the same writer in the same mode."""
    done = strict_json(load_hashed(root, rep["done"], rep["done_sha256"], "the witness's done marker"),
                       "the witness's done marker")
    products = done.get("products")
    if not isinstance(products, dict):
        raise Incomplete("the witness's done marker lists no products")
    prefix = rep["attempt"] + "/"
    pseudo = {"member": rep["member"], "reference_sha256": member_row["reference_sha256"], "done": rep["done"],
              "done_sha256": rep["done_sha256"], "product_sha256": rep["product_sha256"],
              "side_sha256": rep["side_sha256"], "column_sha256": rep["column_sha256"],
              "rerun_sha256": member_row["rerun_sha256"], "rejected": []}
    pseudo["product"] = prefix + listed(products, rep["product_sha256"], "product")
    pseudo["side"] = prefix + listed(products, rep["side_sha256"], "side file")
    pseudo["column"] = prefix + listed(products, rep["column_sha256"], "column") if kind == "A" else "-"
    got = check_member(root, pseudo, kind, cache)
    # the side file carries the code set (C-SAMECODE) and the identity: equal bytes bind both to the member's
    if (rep["side_sha256"], rep["column_sha256"]) != (member_row["side_sha256"], member_row["column_sha256"]):
        raise Incomplete("the witness's side file or column is not the member's bit for bit")
    if got["node"] == member["node"]:
        raise Incomplete(f"the witness ran on the member's own node {got['node']}")
    if (got["writer"], got["mode"]) != (member["writer"], member["mode"]):
        raise Incomplete(f"the witness is {got['writer']}/{got['mode']}, the member {member['writer']}/{member['mode']}")
    saved = npz(load_hashed(root, member_row["product"], member_row["product_sha256"], "the member's product"),
                "the member's product")
    remade = npz(load_hashed(root, pseudo["product"], rep["product_sha256"], "the witness's product"),
                 "the witness's product")
    rerun = common.check_rerun(remade, saved)
    if not rerun["pass"]:
        raise Incomplete(f"check_rerun fails: {rerun}")
    return {"member": rep["member"], "node": member["node"], "witness_node": got["node"], "attempt": rep["attempt"]}


def c_repeat(root, a, kind, rows, report, cache, bind=None):
    """C-REPEAT's coverage (schema rev 3, (2)): every node and every writer of an accepted reference-free member has a
    passing witness of a reference-free member; every listed witness must pass. ``bind(rep)``, if given, is run on
    each witness that passes check_witness (the release (B) bindings); a failure fails the witness."""
    free = {n: m for n, m in report["members"].items() if m["reference_free"]}
    out = {"pass": False, "witnesses": [], "failed": {}}
    if a.repeats is not None:
        reps = repeats_rows(pinned(a.repeats, a.expect_repeats_sha256, "the repeats table"), kind, rows)
        out["repeats"] = {"path": str(a.repeats), "sha256": a.expect_repeats_sha256, "rows": len(reps)}
        for rep in reps:
            key = f"{rep['member']}@{rep['attempt']}"
            member = report["members"].get(rep["member"])
            if member is None:
                out["failed"][key] = "its member did not verify"
                continue
            try:
                got = check_witness(root, rep, kind, rows[rep["member"]], member, cache)
                if bind is not None:
                    bind(rep)
                out["witnesses"].append(got)
            except MEMBER_ERRORS as exc:
                out["failed"][key] = f"{type(exc).__name__}: {exc}" if not isinstance(exc, Incomplete) else str(exc)
    covered = [w for w in out["witnesses"] if w["member"] in free]
    out["missing_nodes"] = sorted({m["node"] for m in free.values()} - {w["node"] for w in covered})
    out["missing_writers"] = sorted({str(m["writer"]) for m in free.values()}
                                    - {str(free[w["member"]]["writer"]) for w in covered})
    out["n_reference_free"] = len(free)
    out["pass"] = not out["failed"] and not out["missing_nodes"] and not out["missing_writers"]
    return out


def inputs_rows(raw, rows):
    """The caller-pinned per-member input table (``ensemble-class-inputs/1``; DIR-RULING-RELEASE-B-GAP-1218 (b)):
    exactly one row per manifest member; ``input_npz_sha256`` 64 hex; ``rerun`` the root-relative path of the member's
    ``ensemble-rerun/1`` result for a reproduction member (read at its manifest ``rerun_sha256``), or "-"."""
    if b"\r" in raw:                         # read 1 (b07ffa70) MAJOR: LF only; a CRLF row is refused, never parsed
        raise Refused("the input table has a carriage return: its lines must end in LF alone")
    lines = raw.decode("utf-8").split("\n")
    if lines[0] != f"# {INPUTS_SCHEMA}" or len(lines) < 3 or lines[-1] != "":
        raise Refused(f"the input table is not an {INPUTS_SCHEMA} TSV ending in a newline")
    if lines[1] != "\t".join(INPUTS_COLUMNS):
        raise Refused("the input table's header is not " + " ".join(INPUTS_COLUMNS))
    out = {}
    for n, line in enumerate(lines[2:-1], start=3):
        cells = line.split("\t")
        if len(cells) != len(INPUTS_COLUMNS):
            raise Refused(f"input table line {n} has {len(cells)} cells, not {len(INPUTS_COLUMNS)}")
        row = dict(zip(INPUTS_COLUMNS, cells))
        if row["member"] in out:
            raise Refused(f"input table line {n}: {row['member']} is listed twice")
        if not HEX64.fullmatch(row["input_npz_sha256"]):
            raise Refused(f"input table line {n}: input_npz_sha256 is not 64 hex")
        if row["rerun"] != "-":
            try:
                plain(row["rerun"])
            except Incomplete as exc:
                raise Refused(f"input table line {n}: rerun {exc}") from None
        out[row["member"]] = row
    if set(out) != set(rows):
        raise Refused(f"the input table's members are not the manifest's: missing {sorted(set(rows) - set(out))[:5]}, "
                      f"extra {sorted(set(out) - set(rows))[:5]}")
    return out


def bind_b(root, row, klass, entry, what="the run record", witness=False):
    """The release (B) bindings of one member or witness (DIR-RULING-RELEASE-B-GAP-1218), read at the manifest's or
    repeats table's digests:
    (a) the run record's definition is 135 and its class is ``klass``; the side meta's definition is the record's;
    (b) the side meta's input_npz_sha256 is the caller's input table row's;
    (c) a reproduction member's ensemble-rerun/1 result, at the manifest's rerun_sha256, is a PASS of ONE product,
        this member, whose saved_sha256 is its roster reference and whose remade_sha256 is its product.
    A witness (``witness``): (a)'s record half only. Its side file is the member's bit for bit (check_witness), and
    its C-RERUN is check_rerun against the member's product."""
    done = strict_json(load_hashed(root, row["done"], row["done_sha256"], f"{what}'s done marker"),
                       f"{what}'s done marker")
    ddir = row["done"].rsplit("/", 1)[0] if "/" in row["done"] else ""
    name, products = done.get("run_record"), done.get("products")
    if not isinstance(name, str) or not isinstance(products, dict) or not isinstance(products.get(name), str):
        raise Incomplete(f"{what}'s done marker does not list its run_record")
    run = strict_json(load_hashed(root, f"{ddir}/{name}" if ddir else name, products[name], what), what)
    if run.get("definition") != B_DEFINITION or run.get("class") != klass:
        raise Incomplete(f"{what} is definition {run.get('definition')!r} class {run.get('class')!r}, not "
                         f"{B_DEFINITION!r} {klass!r}")
    if witness:
        return
    side = meta_of(npz(load_hashed(root, row["side"], row["side_sha256"], "the side file"), "the side file"),
                   "the side file")
    if side.get("definition") != run["definition"]:
        raise Incomplete(f"the side file's definition {side.get('definition')!r} is not {what}'s {run['definition']!r}")
    if side.get("input_npz_sha256") != entry["input_npz_sha256"]:
        raise Incomplete(f"the side file's input_npz_sha256 {side.get('input_npz_sha256')!r} is not the input "
                         f"table's {entry['input_npz_sha256']}")
    if run.get("mode") in B_RERUN_MODES:      # check_member has already refused any mode outside B_MODES
        if entry["rerun"] == "-":
            raise Incomplete("the input table names no rerun result for this reproduction member")
        doc = strict_json(load_hashed(root, entry["rerun"], row["rerun_sha256"], "the rerun result"),
                          "the rerun result")
        ms = doc.get("member_set") if isinstance(doc.get("member_set"), dict) else {}
        rr = doc.get("rows")
        if (doc.get("schema") not in RERUN_SCHEMAS or doc.get("pass") is not True
                or type(doc.get("n_checked")) is not int or doc.get("n_checked") != 1
                or ms.get("missing") != [] or ms.get("extra") != [] or not isinstance(rr, list) or len(rr) != 1
                or not isinstance(rr[0], dict)):
            raise Incomplete(f"the rerun result is not a passing {'/'.join(RERUN_SCHEMAS)} of ONE product")
        got = (rr[0].get("product"), rr[0].get("pass") is True, rr[0].get("saved_sha256"), rr[0].get("remade_sha256"))
        want = (row["member"], True, row["reference_sha256"], row["product_sha256"])
        if got != want:
            raise Incomplete(f"the rerun result's row (product, pass, saved, remade) is {got}, not {want}")


MEMBER_ERRORS = (Incomplete, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
                 zipfile.BadZipFile, EOFError, zlib.error, RecursionError)      # KNOWN_ISSUES 170


def verify(a):
    if a.klass not in KIND:
        raise Refused(f"class {a.klass!r} is not one of the declaration's: {sorted(KIND)}")
    kind = KIND[a.klass]
    members = roster_members(pinned(ROSTER, ROSTER_SHA, "the roster"), a.klass)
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
    if (a.repeats is None) != (a.expect_repeats_sha256 is None):
        raise Refused("--repeats and --expect-repeats-sha256 go together")
    table, it, it_sha = None, getattr(a, "input_table", None), getattr(a, "expect_input_table_sha256", None)
    if kind == "B":                           # DIR-RULING-RELEASE-B-GAP-1218 (b): required for every (B) class
        if it is None or it_sha is None:
            raise Refused("a (B) class needs --input-table and --expect-input-table-sha256")
        table = inputs_rows(pinned(it, it_sha, "the input table"), rows)
    elif (it, it_sha) != (None, None):
        raise Refused("--input-table is for a (B) class")
    root = Root(a.root)
    report = {"schema": "ensemble-class-verify/1", "class": a.klass, "kind": kind,
              "roster": {"path": str(ROSTER), "sha256": ROSTER_SHA, "members": len(members)},
              "manifest": {"path": str(a.manifest), "sha256": a.expect_manifest_sha256, "rows": len(rows)},
              "missing": sorted(set(members) - set(rows)), "failed": {}, "members": {}}
    if table is not None:
        report["input_table"] = {"path": str(it), "sha256": it_sha, "rows": len(table)}
    cache = {}
    try:
        for name in sorted(rows):
            try:
                result = check_member(root, rows[name], kind, cache)
                if kind == "B":
                    bind_b(root, rows[name], a.klass, table[name])
                result["rejected"] = {rel: check_rejected(root, rel, kind) for rel in rows[name]["rejected"]}
                report["members"][name] = result
            except MEMBER_ERRORS as exc:
                report["failed"][name] = f"{type(exc).__name__}: {exc}" if not isinstance(exc, Incomplete) else str(exc)
        # One run, one member: no two members may count the same product, side file, column or product identity
        # (#1899 read 2, BLOCKER 1). Every member sharing one fails.
        shared = {}
        for name, row in rows.items():
            for key in ("product_sha256", "side_sha256", "column_sha256"):
                if row[key] != "-":
                    shared.setdefault((key, row[key]), []).append(name)
        for name, m in report["members"].items():
            shared.setdefault(("product_identity_sha256", m["product_identity_sha256"]), []).append(name)
        for (key, _), names in sorted(shared.items()):
            if len(set(names)) > 1:
                for name in sorted(set(names)):
                    report["members"].pop(name, None)
                    report["failed"].setdefault(name, f"its {key} is also member(s) {sorted(set(names) - {name})}'s")
        bind = None
        if kind == "B":
            def bind(rep):
                bind_b(root, rep, a.klass, table[rep["member"]], "the witness's run record", witness=True)
        repeat = c_repeat(root, a, kind, rows, report, cache, bind)    # only members that survived the one-run check
    finally:
        root.close()
    codes = {json.dumps(m["code_sha256"], sort_keys=True) for m in report["members"].values()}
    report["code_sha256"] = json.loads(codes.pop()) if len(codes) == 1 else None
    report["code_uniform"] = len(codes) == 0 and report["code_sha256"] is not None
    if report["members"] and not report["code_uniform"]:
        report["code_error"] = "the members' side files record more than one code set (C-SAMECODE)"
    elif expect_code is not None and report["code_sha256"] != expect_code:
        report["code_error"] = "the class's code set is not --expect-code-sha256's (C-SAMECODE)"
    report["C-REPEAT"] = repeat
    report["repeats"] = repeat["witnesses"]
    report["C-COMPLETE"] = {"pass": not report["missing"] and not report["failed"] and "code_error" not in report,
                            "n_roster": len(members), "n_verified": len(report["members"]),
                            "n_missing": len(report["missing"]), "n_failed": len(report["failed"])}
    return report


def parse(argv):
    """The roster is the frozen one, ROSTER at ROSTER_SHA: no option replaces it (#1899 read 1, B3)."""
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--class", dest="klass", required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--expect-manifest-sha256", required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--expect-code-sha256", type=Path, help="JSON object path -> sha256 the class's code set must equal")
    ap.add_argument("--repeats", type=Path, help="ensemble-class-repeats/1 TSV of C-REPEAT witnesses")
    ap.add_argument("--expect-repeats-sha256")
    ap.add_argument("--input-table", type=Path, help="(B) ensemble-class-inputs/1 TSV: member, input_npz_sha256, rerun")
    ap.add_argument("--expect-input-table-sha256")
    ap.add_argument("--report", type=Path, required=True)
    return ap.parse_args(argv)


def publish_report(path, text):
    """The report, exclusively (M6): ``path`` is created with open "x", so an existing report, or one that appeared after
    main's check, is never replaced. It is written, flushed, fsynced and closed INSIDE the handler, so a write, flush,
    fsync or close failure unlinks the report this call created and re-raises: no report is left after REFUSED
    (read 2, Q4; KNOWN_ISSUES 159: the close used to run outside the handler). No os.link and no descriptor open, which
    verify_guard's audit hook refuses (class_verify_fixfree.py's writer; DIR, 2026-12-18)."""
    fh = open(path, "x")
    try:
        with fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
    except BaseException:
        os.unlink(path)
        raise


def main(argv=None):
    a = parse(argv)
    try:
        if os.path.lexists(a.report):
            raise Refused(f"{a.report} exists")
        report = verify(a)
        publish_report(a.report, json.dumps(report, indent=1, sort_keys=True) + "\n")   # M6, read 2 Q4, KI 159
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError,
            zipfile.BadZipFile, EOFError, zlib.error, RecursionError) as exc:      # KNOWN_ISSUES 170
        print(f"REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    c, r = report["C-COMPLETE"], report["C-REPEAT"]
    print(f"C-COMPLETE {'PASS' if c['pass'] else 'INCOMPLETE'}: {a.klass} {c['n_verified']}/{c['n_roster']} verified, "
          f"{c['n_missing']} missing, {c['n_failed']} failed")
    print(f"C-REPEAT {'PASS' if r['pass'] else 'FAIL'}: {len(r['witnesses'])} witness(es), {len(r['failed'])} failed, "
          f"nodes missing {r['missing_nodes']}, writers missing {r['missing_writers']}")
    return 0 if c["pass"] and r["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
