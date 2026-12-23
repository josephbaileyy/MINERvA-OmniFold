#!/usr/bin/env python3
"""The class verifier hook: write a production PW's class manifest and repeats TSVs for ensemble_class_verify.py
(or, for the roster-keyed 139 classes, class_verify_roster139.py).

    python3 -I -B class_manifest_arrays_a.py --pw PW --class <universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139> --out DIR

Reads ONLY the driver's records and the members' done markers in the PW; it neither searches for products nor judges
them (that is ensemble_class_verify.py's job, which hashes every file the manifest names):
- every ``main/task-K/arrays-run.json`` (K = 0..n-1, n from the preflight record) must exist, be the main pass of this
  class, and list its members; each member's attempt is ``main/task-K/<member>`` and its done marker
  ``main/task-K/<member>/ensemble_data.done`` (ensemble_data.publish_verdict);
- from the marker's ``products`` (path relative to the attempt -> sha256): the product is ``product/<reference file
  name>``, the side file the ONE ``product/ensemble-union/*.npz``, the column the ONE ``product/ensemble-columns/*.npz``;
  anything else ambiguous refuses (exit 2);
- for EVERY main task with a record, ``repeat/task-K/arrays-run.json`` must exist and be a passing C-REPEAT (pass_all,
  c_repeat.pass) of that task's FIRST member on the same table, plan, preflight and kinematics table, or the hook
  refuses; the witness's row comes from its own marker in ``repeat/task-K/<member>``.
Writes DIR/class-manifest.tsv (``ensemble-class-manifest/2``'s columns) and DIR/class-repeats.tsv
(``ensemble-class-repeats/1``'s), exclusively, and prints their sha256 and the verifier's command. A member the PW has
no record of is LEFT OUT: the verifier then reports the class INCOMPLETE; nothing is substituted. ``rejected_attempts``
is ``-``: the driver refuses an existing task root, so each task runs once. ``rerun_sha256`` is ``-`` (an (A) class).
Exit 0 written; 2 refused.

universes139 (DEF 139 production, reference-free; the director's ruling, 2026-12-11: roster-keyed rows): the same
records and rules, but a member has no saved reference: its row is keyed by its frozen ensemble-roster/1 stem,
``member`` = ``<stem>.npz`` (the product file name), ``reference_sha256`` = ``-``, the product ``product/<stem>.npz``,
the attempt ``main/task-<k>/<stem>``. The first pass's record (which must PASS) includes the 7 C-ANCHOR
reproductions; they are a gate, never rows. The class verifier is fs4-readout's class_verify_roster139.py --kind A
(not ensemble_class_verify.py, which refuses a reference-free row): the hook prints its argv (``roster_argv``, in
``shlex.join`` form) with the roster and input-manifest pins of the table the preflight names (``roster_pins``), or,
when that roster is not in this checkout, a ``VERIFIER: ... waits on a tracked 139 roster`` line that the guard refuses.

cresp135 (C_resp's DEF 135 validation): the same records and rules, ONE member of C_resp's 11 roster rows. The verifier
checks C-COMPLETE against all 11, so it would report the class INCOMPLETE by design: no verifier runs, and the hook
CERTIFIES the validation itself (``certify``; read-cresp-1 BLOCKER), or refuses: every member of the table has a
passing main record (none is left out), and its main attempt and its C-REPEAT witness (on another node) are each a
PASS done marker whose SHA256SUMS, run.json and published files re-hash to it, with run.json's verdict PASS, every
control passing and C-BIND among them. The class's C-COMPLETE comes with its DEF 139 array.

setA139 (set A's DEF 139 production; DIR-RULING-SETA139-SCOPE-20261215 (a)): the 50 C_stat bootstrap rows,
reference-free through ens_data_fix.py --reference-free, roster-keyed exactly as universes139 (no anchors), and the
hook likewise prints class_verify_roster139.py's argv (its roster tables/rosters/setA-139.tsv is generated and is not in
the checkout at M, so the hook prints the waits line until it is).

cresp139 (C_resp's DEF 139 array): all 11 rows, each a DEF 139 reproduction by C-BIND against its U-B 2e product. The
verifier's C-COMPLETE reads the frozen 135 roster's digests, which these references are not, so the hook CERTIFIES the
class the same way as cresp135 (``VALIDATION_MEMBERS``: the 11 rows at their DEF 139 roster digests) and prints
``CERTIFIED``. Each member has its own kinematics table (one per dump, ENSEMBLE §403): the identity every record
carries holds all 11, each re-hashed against the first step's record (``per_member_tables``).

laterals139 and periods139 (the rebind classes; DIR-RULING-INPUTS-139-REBIND-20261216): reference-free and
roster-keyed exactly as setA139, and periods139's one C-ANCHOR (5b_ALL) is a gate in the first pass, never a row, as
universes139's are. Each table step's kinematics table is in the identity (``per_member_tables``): laterals139 has
one per member, periods139 one per period group (PA, PB, PC) and the anchor's, keyed by the step's ``member``.

periods139 and periods139r (``PART_CLASSES``; PERIODS-PARTS-1222): the class C_PL,5D is verified in two parts, on two
code sets, and joined by class_join_roster139.py. Each needs ``--part PART.json --expect-part-sha256 SHA`` (an
``ensemble-class-part/1`` file, class_verify_roster139.py's), and no other class takes one. Every record is read and
judged as without it; then only the part's members and their witnesses are written. A part member the run lacks refuses.
The JSON line also names the part and its sha256 and counts the members and witnesses left out; the printed argv
carries the part file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFIER = HERE.parent / "class-verifier-20261209" / "ensemble_class_verify.py"
ROSTER_VERIFIER = HERE.parent / "class-verifier-20261209" / "class_verify_roster139.py"
#: the reference-free, roster-keyed classes -> their --class: the roster's class column, an (A) key of
#: ensemble_class_verify.KIND (fs4-readout, 2026-12-18). Verified by class_verify_roster139.py --kind A.
ROSTER_CLASSES = {"universes139": "universes", "setA139": "C_stat set A", "setA139b2": "C_stat set A", "setA139b3": "C_stat set A",
                  "setA139b4": "C_stat set A", "laterals139": "laterals",
                  "periods139": "C_PL,5D", "periods139r": "C_PL,5D",
                  "seeds139": "C_seed"}
ROSTER_REL = re.compile(r"docs/orchestration/state/[A-Za-z0-9_./-]+\.tsv")
DONE = "ensemble_data.done"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
REPEATS_COLUMNS = ("member", "attempt", "done", "done_sha256", "product_sha256", "side_sha256", "column_sha256")
MANIFEST_SCHEMA = "ensemble-class-manifest/2"       # ensemble_class_verify.py: line 1 is "# <schema>", line 2 the header
REPEATS_SCHEMA = "ensemble-class-repeats/1"
#: the classes verified as one part of their roster class (PERIODS-PARTS-1222), and the part file's schema
PART_CLASSES = ("periods139", "periods139r")
PART_SCHEMA = "ensemble-class-part/1"               # class_verify_roster139.PART_SCHEMA
NAME = re.compile(r"[A-Za-z0-9_.+-]+")
HEX = re.compile(r"[0-9a-f]{64}")


class Refused(Exception):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def obj(x) -> dict:
    """x if it is a dict, else {}: a field of another type reads as absent and is refused, never crashes (eav139 F5)."""
    return x if isinstance(x, dict) else {}


def load_hashed(path: Path) -> tuple[dict, str]:
    """load(), and the sha256 of the very bytes parsed (read 3 of universes139: one read for the fields and the
    digest)."""
    if path.is_symlink() or not path.is_file():
        raise Refused(f"{path} is not a regular file")
    raw = path.read_bytes()
    d = json.loads(raw)
    if not isinstance(d, dict):
        raise Refused(f"{path} is not a JSON object")
    return d, hashlib.sha256(raw).hexdigest()


def load(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise Refused(f"{path} is not a regular file")
    d = json.loads(path.read_text())
    if not isinstance(d, dict):
        raise Refused(f"{path} is not a JSON object")
    return d


def one(products: dict, pattern: str, what: str, attempt: str) -> tuple[str, str]:
    hits = sorted(k for k in products if re.fullmatch(pattern, k))
    if len(hits) != 1:
        raise Refused(f"{attempt}: {len(hits)} {what} in the done marker's products, not one: {hits}")
    return hits[0], products[hits[0]]


def files_of(pw: Path, attempt: str, reference_name: str | None) -> dict:
    done = pw / attempt / DONE
    marker = load(done)
    products = marker.get("products")
    if not isinstance(products, dict) or not all(isinstance(v, str) and HEX.fullmatch(v) for v in products.values()):
        raise Refused(f"{attempt}: the done marker has no products map of sha256s")
    prod_pat = re.escape(f"product/{reference_name}") if reference_name else r"product/[^/]+\.npz"
    product, product_sha = one(products, prod_pat, "products", attempt)
    side, side_sha = one(products, r"product/ensemble-union/[^/]+\.npz", "side files", attempt)
    column, column_sha = one(products, r"product/ensemble-columns/[^/]+\.npz", "columns", attempt)
    return {"done": f"{attempt}/{DONE}", "done_sha256": sha256(done), "product": f"{attempt}/{product}",
            "product_sha256": product_sha, "side": f"{attempt}/{side}", "side_sha256": side_sha,
            "column": f"{attempt}/{column}", "column_sha256": column_sha, "attempt": attempt}


#: classes whose verdict this hook certifies itself (no class verifier runs on them)
VALIDATION_CLASSES = ("cresp135", "cresp139")
#: a one-member fix validation: no release class of its own, so no class verifier takes it (review of #2581, D5)
NO_VERIFIER = {"periodsfix": "make_periods_fix_table.py reads its PASS from its committed fetch when it builds periods139r"}
#: each validation class's fixed member set, name -> its committed reference's sha256 (read-cresp-2 BLOCKER: a table
#: of no members, or of others, certified nothing); run_arrays_a.CLASSES[cls]["roster_members"] names the same set
#: (test_the_validation_members_are_the_drivers)
VALIDATION_MEMBERS = {"cresp135": {"mp1s1_zero_b-_j-": "f1d5178a86c1aa417d477d205669b642c66760b7e8e65f98b426e1d9d950d195"},
                      # cresp139: all 11 C_resp rows, each at its U-B 2e product (tables/rosters/cresp-139.tsv)
                      "cresp139": {
                             "mp1s1_em_m1_b-_j-": "2fc003a4433506087555395ec77ef882d0056f7e5f7ce82b8bbd8b927ba3caf1",
                             "mp1s1_em_p1_b-_j-": "754e75a23f9dc1328af87393c8981bab7d9cd47ba845f840b2b664fc923ed299",
                             "mp1s1_meson_m1_b-_j-": "f6c49c2853394edd0c6300ee523caa0c1a65cee91d0799ee652d6efa0f34a92e",
                             "mp1s1_meson_p1_b-_j-": "bb36f18d0e10717e766e03a97a736695cedd7be424a158e8ff239371f0239168",
                             "mp1s1_other_m1_b-_j-": "40a6a4697c405be003b849546991ce2f8063d6236a7d3b7d2100fa4b2bc7af73",
                             "mp1s1_other_p1_b-_j-": "be57da2aa8b8bbe1b7b766e0f599aee5bf3c6f2c3f752197b3b4e4e8a9b6238a",
                             "mp1s1_proton_m1_b-_j-": "ca107c992844bfe5a03e2b752ded30c61948c667f0f1841e1114d842a2f0d963",
                             "mp1s1_proton_p1_b-_j-": "fadcfb0628af246e9ecc6a0b7fdab9d299706bc7f1e1e9124922bcda48ec6afa",
                             "mp1s1_xtalk_m1_b-_j-": "7ebe5fff8544db5a75cdc2e37a7b28645eef18d54e48bc113ad911be60e31a5b",
                             "mp1s1_xtalk_p1_b-_j-": "725db84a4db16d9c0b4bbc0041203edb816b9341dfc4f6a3d8c971696758cf15",
                             "mp1s1_zero_b-_j-": "c894183386ed3f2aab17297a5665b1e230a9854232a7834190e2b6819dc42771"}}
#: classes with ONE kinematics table per member (run_arrays_a.CLASSES[cls]["per_member_tables"]; ENSEMBLE §403)
PER_MEMBER_TABLES = ("cresp139", "laterals139", "periods139", "periods139r")
REL = re.compile(r"[A-Za-z0-9_.+-]+(?:/[A-Za-z0-9_.+-]+)*")


def read_plain(pw: Path, f: Path) -> bytes:
    """``f``'s bytes, read once, with no symlink at ``f`` or at any directory between it and the PW (read-cresp-2)."""
    if pw not in f.parents or any(q.is_symlink() for q in (f, *f.parents) if pw in q.parents) or not f.is_file():
        raise Refused(f"{f} is not a plain file under the PW with no link on its path")
    return f.read_bytes()


def parse_sums(raw: bytes, attempt: str) -> dict:
    """SHA256SUMS exactly as ensemble_data writes it: sorted `<sha256>  <path>` LF lines, no repeats."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise Refused(f"{attempt}: SHA256SUMS is not ASCII") from None
    out = {}
    if not text.endswith("\n") or "\r" in text:
        raise Refused(f"{attempt}: SHA256SUMS is not LF-terminated")
    for line in text[:-1].split("\n"):
        digest, sep, path = line.partition("  ")
        if not sep or not HEX.fullmatch(digest) or not path or path in out:
            raise Refused(f"{attempt}: SHA256SUMS line {line!r} is malformed or repeated")
        out[path] = digest
    if list(out) != sorted(out):
        raise Refused(f"{attempt}: SHA256SUMS is not sorted")
    return out


def certify(pw: Path, attempt: str, name: str, reference_sha256: str, node) -> dict:
    """A validation attempt's chain, each file read ONCE and hashed and parsed from those bytes (read-cresp-2): a PASS
    done marker; its SHA256SUMS at the marker's digest, listing exactly the marker's products; every product a plain
    file (no link from the PW down, no "." or ".." segment) at its digest; run.json a PASS with every control passing,
    C-BIND included, bound to THIS member (stem, reference), to the product at the marker's digest, and to the node
    its pass record names, with a Slurm job. Returns the marker's digest and products and run.json."""
    root = pw / attempt
    raw = read_plain(pw, root / DONE)
    try:
        marker = json.loads(raw)
    except ValueError:
        raise Refused(f"{attempt}: the done marker is not JSON") from None
    products = marker.get("products") if isinstance(marker, dict) else None
    if not (isinstance(marker, dict) and marker.get("verdict") == "PASS" and isinstance(products, dict)
            and "run.json" in products and all(isinstance(v, str) and HEX.fullmatch(v) for v in products.values())):
        raise Refused(f"{attempt}: the done marker is not a PASS naming run.json")
    done_sha = hashlib.sha256(raw).hexdigest()
    sums = read_plain(pw, root / "SHA256SUMS")
    if hashlib.sha256(sums).hexdigest() != marker.get("sha256sums_sha256") or parse_sums(sums, attempt) != products:
        raise Refused(f"{attempt}: SHA256SUMS is not the done marker's, listing exactly its products")
    body = {}
    for rel, digest in sorted(products.items()):
        if not (isinstance(rel, str) and REL.fullmatch(rel) and not {".", ".."} & set(rel.split("/"))):
            raise Refused(f"{attempt}: {rel!r} is not a plain file at the done marker's digest")
        got = read_plain(pw, root / rel)
        if hashlib.sha256(got).hexdigest() != digest:
            raise Refused(f"{attempt}: {rel!r} is not a plain file at the done marker's digest")
        body[rel] = got
    try:
        run = json.loads(body["run.json"])
    except ValueError:
        raise Refused(f"{attempt}: run.json is not JSON") from None
    controls = run.get("controls") if isinstance(run, dict) else None
    if not (isinstance(run, dict) and run.get("verdict") == "PASS" and isinstance(controls, dict) and controls
            and all(isinstance(c, dict) and c.get("pass") is True for c in controls.values())
            and obj(controls.get("C-BIND")).get("pass") is True):
        raise Refused(f"{attempt}: run.json is not a PASS with every control, C-BIND included, passing")
    product = f"product/{name}.npz"
    want = {"stem": name, "reference_sha256": reference_sha256, "product_sha256": products.get(product),
            "node": node}
    got = {k: run.get(k) for k in want}
    if products.get(product) is None or not (isinstance(node, str) and node) or got != want:
        bad = sorted(k for k in want if got[k] != want[k]) or ["product", "node"]
        raise Refused(f"{attempt}: run.json is not bound to member {name}, its reference, its product and its pass "
                      f"record's node: {bad}")
    if not (isinstance(run.get("slurm_job"), str) and run["slurm_job"]
            and HEX.fullmatch(str(run.get("product_identity_sha256")))):
        raise Refused(f"{attempt}: run.json names no Slurm job or product identity")
    return {"done_sha256": done_sha, "products": products, "run": run}


def witness_matches(main: dict, wit: dict, attempt: str) -> None:
    """C-REPEAT on the certified bytes (read-cresp-2 BLOCKER; the verifier's check_witness, without its numerics): the
    witness ran as another Slurm job on another node, by the same writer in the same mode, to the same product
    identity, and its side file and column are the main attempt's bit for bit."""
    m, w = main["run"], wit["run"]
    if w["slurm_job"] == m["slurm_job"] or w["node"] == m["node"]:
        raise Refused(f"{attempt}: the witness is the main attempt's own Slurm job or node")
    for key in ("writer", "mode", "product_identity_sha256"):
        if w.get(key) != m.get(key):
            raise Refused(f"{attempt}: the witness's {key} is not the main attempt's")
    for pat in (r"product/ensemble-union/[^/]+\.npz", r"product/ensemble-columns/[^/]+\.npz"):
        if one(wit["products"], pat, "files", attempt)[1] != one(main["products"], pat, "files", attempt)[1]:
            raise Refused(f"{attempt}: the witness's side file or column is not the main attempt's bit for bit")


def product_name(m: dict) -> str:
    """The member's product file name: its reference's (135), or ``<stem>.npz`` (DEF 139, reference-free)."""
    return Path(m["reference"]).name if "reference" in m else f"{m['name']}.npz"


def reference_sha(m: dict) -> str:
    return m["reference_sha256"] if "reference" in m else "-"


def want_identity(pw: Path, pre: dict, cls: str, pre_sha: str) -> dict:
    """The (class, table, plan, preflight, kinematics table) every main and repeat record must carry, derived from
    the PW's own passing preflight and first-step records (read 3 of the package, #6), as run_arrays_a's
    ``preflight_and_table`` derives them: never from the first main record."""
    dbg = obj(obj(pre.get("gates")).get("debug_run"))
    job = dbg.get("job") if isinstance(dbg, dict) else None
    if not (isinstance(job, dict) and job.get("pass") is True and isinstance(job.get("job"), str) and job["job"]):
        raise Refused("the preflight record has no passing debug sacct job")
    # run_arrays_a.first_table's identity: the debug job AND the digest of the preflight record's bytes (read 1 of
    # universes139, #3; read 2's BLOCKER: the hook must derive the same digest, from the same file)
    pf = {"pass": True, "job": job["job"], "sha256": pre_sha}             # of the SAME bytes parsed (read 3)
    first = load(pw / "first" / "arrays-run.json")
    if cls in PER_MEMBER_TABLES:
        return {"class": cls, "table": pre["table"], "plan": pre["plan"], "preflight": pf,
                "kinematics_table": per_member_tables(pw, pre, first, pf)}
    ts = first.get("table_step") if isinstance(first.get("table_step"), dict) else {}
    ttab = obj(obj(json.loads(Path(pre["table"]["path"]).read_bytes())).get("table")).get("path")
    if not (first.get("pass_all") is True and first.get("table") == pre["table"] and first.get("plan") == pre["plan"]
            and first.get("preflight") == pf and HEX.fullmatch(str(ts.get("sha256"))) and isinstance(ttab, str)):
        raise Refused("the first step's record is not a PASS on the preflight's table, plan and job with a table step")
    kpath = pw / "first" / ttab
    if kpath.is_symlink() or not kpath.is_file() or sha256(kpath) != ts["sha256"]:
        raise Refused(f"{kpath} is not the kinematics table the first step recorded")
    return {"class": cls, "table": pre["table"], "plan": pre["plan"], "preflight": pf,
            "kinematics_table": {"path": str(kpath), "sha256": ts["sha256"]}}


def per_member_tables(pw: Path, pre: dict, first: dict, pf: dict) -> dict:
    """run_arrays_a.first_table's per-dump identity: {member: {path, sha256}} of every member's table, each re-hashed
    against the first step's record of it, the members exactly the table's ``tables``."""
    specs = obj(json.loads(Path(pre["table"]["path"]).read_bytes())).get("tables")
    steps = obj(first.get("table_steps"))
    if not (first.get("pass_all") is True and first.get("table") == pre["table"] and first.get("plan") == pre["plan"]
            and first.get("preflight") == pf and isinstance(specs, list) and specs
            and all(isinstance(t, dict) and isinstance(t.get("member"), str) and isinstance(t.get("path"), str)
                    for t in specs) and set(steps) == {t["member"] for t in specs} and len(steps) == len(specs)):
        raise Refused("the first step's record is not a PASS on the preflight's table, plan and job with one table "
                      "step per member")
    out = {}
    for t in specs:
        digest = obj(steps[t["member"]]).get("sha256")
        kpath = pw / "first" / t["path"]
        if obj(steps[t["member"]]).get("rc") != 0 or not HEX.fullmatch(str(digest)) or kpath.is_symlink() or not kpath.is_file() or sha256(kpath) != digest:
            raise Refused(f"{kpath} is not the kinematics table the first step recorded for {t['member']}")
        out[t["member"]] = {"path": str(kpath), "sha256": digest}
    return out


def identity(rec: dict, want: dict) -> None:
    """A record carries exactly the wanted identity: present, and the PW's own (reads 2 and 3 of the package)."""
    got = {k: rec.get(k) for k in want}
    if got != want:
        bad = sorted(k for k in want if got[k] != want[k])
        raise Refused(f"a {rec.get('pass')!r} record of task {rec.get('task')!r} differs from the PW's own {bad}")


def bound_row(cert: dict, row: dict, attempt: str) -> dict:
    """The TSV row's digests are the certified marker's: the same bytes (files_of reads the marker again)."""
    p = cert["products"]
    if (row["done_sha256"], row["product_sha256"], row["side_sha256"], row["column_sha256"]) != (
            cert["done_sha256"], *(p.get(row[c][len(attempt) + 1:]) for c in ("product", "side", "column"))):
        raise Refused(f"{attempt}: the row's digests are not the certified done marker's")
    return cert


def build(pw: Path, cls: str) -> tuple[list[dict], list[dict]]:
    pre, pre_sha = load_hashed(pw / "preflight" / "preflight.json")
    # the table and plan the preflight passed on, re-hashed here; the task count derived from THEM, never read from a
    # summary (read 2 of the package, #7)
    def bound(ref, what):
        if not (isinstance(ref, dict) and isinstance(ref.get("path"), str) and HEX.fullmatch(str(ref.get("sha256")))
                and sha256(Path(ref["path"])) == ref["sha256"]):
            raise Refused(f"the preflight's {what} {ref!r} is not a path at its sha256")
        return json.loads(Path(ref["path"]).read_bytes())
    if pre.get("pass") != "preflight" or pre.get("pass_all") is not True or pre.get("class") != cls:
        raise Refused(f"the preflight record is not a passing class {cls} preflight")
    table, plan = bound(pre.get("table"), "table"), bound(pre.get("plan"), "plan")
    if not isinstance(table, dict) or table.get("class") != cls or not isinstance(table.get("members"), list):
        raise Refused("the preflight's table is not readable as this class's table")
    per = obj(obj(obj(plan).get("classes")).get(cls)).get("members_per_task")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):
        raise Refused(f"the preflight's plan has no members_per_task for {cls}")
    if cls in VALIDATION_CLASSES and {m.get("name"): m.get("reference_sha256") for m in table["members"]
                                       if isinstance(m, dict)} != VALIDATION_MEMBERS[cls] \
            or cls in VALIDATION_CLASSES and len(table["members"]) != len(VALIDATION_MEMBERS[cls]):
        raise Refused(f"the table's members are not {cls}'s fixed set {sorted(VALIDATION_MEMBERS[cls])} at their "
                      "references (read-cresp-2)")
    n_tasks = -(-len(table["members"]) // per)
    want = want_identity(pw, pre, cls, pre_sha)
    roster = [m["name"] for m in table["members"]]
    refs = {m["name"]: m for m in table["members"]}
    rows, reps, seen, certs = [], [], set(), {}
    for k in range(n_tasks):
        rec_path = pw / "main" / f"task-{k}" / "arrays-run.json"
        validation = cls in VALIDATION_CLASSES
        if not rec_path.exists():
            if validation:                             # no verifier would report it INCOMPLETE: refused here
                raise Refused(f"{rec_path} is missing: a validation class certifies every member")
            continue                                   # a missing task: its members are left out (INCOMPLETE)
        rec = load(rec_path)
        if rec.get("pass") != "main" or rec.get("task") != k:
            raise Refused(f"{rec_path} is not main task {k}")
        if validation and rec.get("pass_all") is not True:
            raise Refused(f"{rec_path} is not a passing main record")
        identity(rec, want)
        if rec.get("members") != roster[k * per:(k + 1) * per]:          # the committed slice (read 3, #6)
            raise Refused(f"{rec_path}: its members are not the roster's slice for task {k}")
        for name in rec.get("members") or []:
            if not (isinstance(name, str) and NAME.fullmatch(name)) or name in seen or name not in refs:
                raise Refused(f"{rec_path}: member {name!r} is not a plain, unique roster name of the table")
            seen.add(name)
            # a validation attempt is certified (each file read once) BEFORE files_of reads its marker for the row
            cert = certify(pw, f"main/task-{k}/{name}", name, refs[name]["reference_sha256"], rec.get("node")) \
                if validation else None
            row = files_of(pw, f"main/task-{k}/{name}", product_name(refs[name]))
            if validation:
                certs[name] = bound_row(cert, row, f"main/task-{k}/{name}")
            rows.append({"member": product_name(refs[name]), "reference_sha256": reference_sha(refs[name]), **row,
                         "rejected_attempts": "-", "rerun_sha256": "-"})
        # C-REPEAT is this package's own requirement (one witness per main task, run_arrays_a's repeat pass); the
        # verifier demands witnesses only of reference-free members, so a missing or failed one is refused HERE
        # (read 1 of the package, F7), never left out.
        rep_path = pw / "repeat" / f"task-{k}" / "arrays-run.json"
        first = (rec.get("members") or [None])[0]
        if not rep_path.exists():
            raise Refused(f"main task {k} has no repeat record {rep_path}: C-REPEAT is incomplete")
        rep = load(rep_path)
        wit = rep.get("members") or []
        identity(rep, want)
        if not (rep.get("pass") == "repeat" and rep.get("task") == k and wit == [first]
                and rep.get("pass_all") is True and obj(rep.get("c_repeat")).get("pass") is True):
            raise Refused(f"{rep_path} is not a passing C-REPEAT of main task {k}'s first member {first!r} on the same "
                          "table, plan, preflight and kinematics table")
        attempt = f"repeat/task-{k}/{wit[0]}"
        if validation:
            if not (isinstance(rec.get("node"), str) and isinstance(rep.get("node"), str) and rec["node"]
                    and rep["node"] and rec["node"] != rep["node"]):
                raise Refused(f"{rep_path}: the witness did not run on a node other than main task {k}'s")
            cert = certify(pw, attempt, wit[0], refs[wit[0]]["reference_sha256"], rep.get("node"))
        row = files_of(pw, attempt, product_name(refs[wit[0]]))
        if validation:
            witness_matches(certs[wit[0]], bound_row(cert, row, attempt), attempt)
        reps.append({"member": product_name(refs[wit[0]]),
                     **{c: row[c] for c in REPEATS_COLUMNS if c != "member"}})
    if cls in VALIDATION_CLASSES and seen != set(roster):
        raise Refused(f"the validation certified {sorted(seen)}, not the table's members {sorted(roster)}")
    return rows, reps


def repo_root() -> Path:
    """This checkout's root (the roster-139 verifier's TRACKED_REPO), resolved when a roster class needs it, never at
    import: a copy of this module at a shallow path has no HERE.parents[6]."""
    try:
        return HERE.parents[6]
    except IndexError as exc:
        raise Refused(f"no checkout root above {HERE}") from exc


def roster_pins(pw: Path, cls: str) -> tuple[str, str, str]:
    """A roster-keyed class's (roster path relative to the checkout, its sha256, the input manifest's sha256), from the
    table the passing preflight names, re-hashed at the preflight's sha256. The table must be this class's at
    definition 139; the roster path a plain tracked-tree path (no '..', no absolute path)."""
    pre = load(pw / "preflight" / "preflight.json")
    ref = obj(pre.get("table"))
    if not (pre.get("pass") == "preflight" and pre.get("pass_all") is True and pre.get("class") == cls
            and isinstance(ref.get("path"), str) and isinstance(ref.get("sha256"), str) and HEX.fullmatch(ref["sha256"])):
        raise Refused(f"the preflight record is not a passing class {cls} preflight naming its table")
    table, tsha = load_hashed(Path(ref["path"]))
    if tsha != ref["sha256"]:
        raise Refused(f"the preflight's table {ref['path']} is {tsha}, not {ref['sha256']}")
    roster, inputs = obj(table.get("roster")), obj(table.get("input_manifest"))
    rel, rsha, isha = roster.get("path"), roster.get("sha256"), inputs.get("sha256")
    if table.get("class") != cls or obj(table.get("definition")).get("def") != "139":
        raise Refused(f"the table is not class {cls} at definition 139")
    if not (isinstance(rel, str) and ROSTER_REL.fullmatch(rel)
            and all(p not in ("", ".", "..") for p in rel.split("/"))):
        raise Refused(f"the table's roster path {rel!r} is not a plain path in the tracked tree")
    if not (isinstance(rsha, str) and HEX.fullmatch(rsha) and isinstance(isha, str) and HEX.fullmatch(isha)):
        raise Refused("the table's roster or input manifest has no sha256")
    return rel, rsha, isha


def part_rows(path: Path, want_sha: str, pw: Path, cls: str, rows: list, reps: list) -> tuple[list, list, dict]:
    """(the part's rows, the part's witnesses, what to print) for the part file at ``want_sha``. The verifier checks the
    part file in full; here its class and PW must be this run's, and every member it names must have a row."""
    doc, sha = load_hashed(path)
    if sha != want_sha:
        raise Refused(f"the part file {path} is {sha}, not {want_sha}")
    doc, names = obj(doc), obj(doc).get("members")
    if doc.get("schema") != PART_SCHEMA or doc.get("class") != ROSTER_CLASSES[cls] or doc.get("pw") != pw.name:
        raise Refused(f"{path} is not an {PART_SCHEMA} file of class {ROSTER_CLASSES[cls]} on {pw.name}")
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names) \
            or names != sorted(set(names)):
        raise Refused(f"{path}'s members are not a sorted list of distinct names")
    missing = sorted(set(names) - {r["member"] for r in rows})
    if missing:
        raise Refused(f"{len(missing)} part member(s) have no row in this run: {missing[:5]}")
    kept, wits = [r for r in rows if r["member"] in names], [r for r in reps if r["member"] in names]
    return kept, wits, {"part": doc.get("part"), "part_sha256": sha, "left_out_members": len(rows) - len(kept),
                        "left_out_witnesses": len(reps) - len(wits)}


def roster_argv(cls, man, ms, pw, rel, rsha, isha, rep, rs, report, part=None) -> list[str]:
    """class_verify_roster139.py's (A) argv for a roster-keyed class (fs4-readout's answers, 2026-12-18): --kind A,
    --class the roster's class, the roster as a path in this checkout, --repeats required for C-REPEAT; ``part``, a
    (path, sha256), for PART_CLASSES."""
    return ["python3", "-I", "-B", str(ROSTER_VERIFIER), "--kind", "A", "--class", ROSTER_CLASSES[cls],
            "--manifest", str(man), "--expect-manifest-sha256", ms, "--root", str(pw),
            "--roster-139", str(repo_root() / rel), "--expect-roster-sha256", rsha, "--definition", "139",
            "--expect-input-manifest-sha256", isha, "--repeats", str(rep), "--expect-repeats-sha256", rs,
            "--report", str(report),
            *(["--part", str(part[0]), "--expect-part-sha256", part[1]] if part else [])]


def tsv(schema, columns, rows) -> str:
    for r in rows:
        if any("\t" in str(r[c]) or "\n" in str(r[c]) for c in columns):
            raise Refused(f"a cell of {r.get('member')} holds a tab or newline")
    return f"# {schema}\n" + "".join("\t".join(map(str, line)) + "\n"
                                   for line in [columns, *([r[c] for c in columns] for r in rows)])


def write_new(path: Path, text: str) -> None:
    """Create path ("x": an existing file refuses and is never touched) and write text. If the write OR the close
    fails, the partial file this call created is removed (KI 159 / D01, fs4-readout 2026-12-18). No os.link: the
    verify guard refuses it, and this hook runs under the guard."""
    fh = path.open("x", encoding="ascii")
    try:
        try:
            fh.write(text)
        finally:
            fh.close()
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def write_pair(pairs) -> None:
    """Both manifests or neither: a failure on the second removes the first."""
    done = []
    try:
        for path, text in pairs:
            write_new(path, text)
            done.append(path)
    except BaseException:
        for path in done:
            path.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True,
                    choices=("universes", "seeds", "universes139", "cresp135", "setA", "cresp139", "setA139", "setA139b2", "setA139b3", "setA139b4", "laterals139", "periods139", "periods139r", "periodsfix", "seeds139"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--part", type=Path, help="the ensemble-class-part/1 file of a PART_CLASSES run")
    ap.add_argument("--expect-part-sha256")
    a = ap.parse_args(argv)
    try:
        if a.cls in NO_VERIFIER:                          # by name, before anything of the PW is looked at
            raise Refused(f"{a.cls} has no class verifier and no class manifest: {NO_VERIFIER[a.cls]}")
        pw = a.pw.resolve()
        name = pw.name
        if name.startswith("ensemble-debug-") or (pw / "ENS-DEBUG-PW.json").exists():
            raise Refused(f"{pw} is a debug PW: the class is verified from production only")
        if (a.part is None) != (a.expect_part_sha256 is None) or (a.part is not None) != (a.cls in PART_CLASSES):
            raise Refused(f"--part and --expect-part-sha256 go together, and exactly {PART_CLASSES} take them")
        rows, reps = build(pw, a.cls)
        said = {}
        if a.part is not None:
            rows, reps, said = part_rows(a.part, a.expect_part_sha256, pw, a.cls, rows, reps)
        pins = roster_pins(pw, a.cls) if a.cls in ROSTER_CLASSES else None    # before any write (read r139-1 M7)
        a.out.mkdir(parents=True, exist_ok=True)
        man, rep = a.out / "class-manifest.tsv", a.out / "class-repeats.tsv"
        write_pair(((man, tsv(MANIFEST_SCHEMA, MANIFEST_COLUMNS, rows)), (rep, tsv(REPEATS_SCHEMA, REPEATS_COLUMNS, reps))))
        ms, rs = sha256(man), sha256(rep)
        print(json.dumps({"members": len(rows), "witnesses": len(reps), "manifest": f"{man}:{ms}",
                          "repeats": f"{rep}:{rs}", **said}))
        if a.cls in ROSTER_CLASSES:                       # reference-free, roster-keyed: the (A) roster-139 verifier
            rel, rsha, isha = pins
            if not (repo_root() / rel).is_file():
                print(f"VERIFIER: class_verify_roster139.py (fs4-readout) --kind A; waits on a tracked 139 roster for "
                      f"{a.cls} ({rel} is not in this checkout); C-PINS refuses an untracked roster")
                return 0
            print(shlex.join(roster_argv(a.cls, man, ms, pw, rel, rsha, isha, rep, rs, a.out / "class-verify.json",
                                         (a.part, a.expect_part_sha256) if a.part else None)))
            return 0
        if a.cls == "cresp139":
            print(f"CERTIFIED: cresp139, {len(rows)} of 11 C_resp rows certified here (DEF 139 C-BIND against each "
                  f"U-B 2e product in each main attempt, C-REPEAT witnesses on other nodes, every chain re-hashed); no "
                  f"class verifier (its references are the DEF 139 roster's, not the frozen 135 roster's); repeats {rs}")
            return 0
        if a.cls in VALIDATION_CLASSES:
            print(f"VALIDATION PASS: {a.cls}, {len(rows)} member(s) certified here (C-BIND in each main attempt, C-REPEAT "
                  f"witnesses on other nodes, every chain re-hashed); no class verifier (C-COMPLETE comes with the DEF "
                  f"139 array); repeats {rs}")
            return 0
        print(" ".join(["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", str(man),
                        "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                        "--expect-repeats-sha256", rs, "--report", str(a.out / "class-verify.json")]))
        return 0
    except (Refused, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
