#!/usr/bin/env python3
"""The class verifier hook: write a production PW's class manifest and repeats TSVs for ensemble_class_verify.py.

    python3 -I -B class_manifest_arrays_a.py --pw PW --class <universes|seeds|universes139|cresp135> --out DIR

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
reproductions; they are a gate, never rows. The class VERDICT waits on ens-build's verifier --roster mode: the hook
prints the roster it would be checked against instead of a verifier command.

cresp135 (C_resp's DEF 135 validation): the same records and rules, ONE member of C_resp's 11 roster rows. The verifier
checks C-COMPLETE against all 11, so it would report the class INCOMPLETE by design: no verifier runs, and the hook
CERTIFIES the validation itself (``certify``; read-cresp-1 BLOCKER), or refuses: every member of the table has a
passing main record (none is left out), and its main attempt and its C-REPEAT witness (on another node) are each a
PASS done marker whose SHA256SUMS, run.json and published files re-hash to it, with run.json's verdict PASS, every
control passing and C-BIND among them. The class's C-COMPLETE comes with its DEF 139 array.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFIER = HERE.parent / "class-verifier-20261209" / "ensemble_class_verify.py"
DONE = "ensemble_data.done"
MANIFEST_COLUMNS = ("member", "reference_sha256", "done", "done_sha256", "product", "product_sha256", "side",
                    "side_sha256", "column", "column_sha256", "attempt", "rejected_attempts", "rerun_sha256")
REPEATS_COLUMNS = ("member", "attempt", "done", "done_sha256", "product_sha256", "side_sha256", "column_sha256")
MANIFEST_SCHEMA = "ensemble-class-manifest/2"       # ensemble_class_verify.py: line 1 is "# <schema>", line 2 the header
REPEATS_SCHEMA = "ensemble-class-repeats/1"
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
VALIDATION_CLASSES = ("cresp135",)
REL = re.compile(r"[A-Za-z0-9_.+-]+(?:/[A-Za-z0-9_.+-]+)*")


def certify(pw: Path, attempt: str) -> dict:
    """A validation attempt's chain, re-hashed: a PASS done marker; its SHA256SUMS at the marker's digest; every file the
    marker names (run.json among them) a plain file under the attempt at its digest; run.json's verdict PASS with every
    control passing, C-BIND included. Returns run.json."""
    root = pw / attempt
    marker = load(root / DONE)
    products = marker.get("products")
    if marker.get("verdict") != "PASS" or not isinstance(products, dict) or "run.json" not in products:
        raise Refused(f"{attempt}: the done marker is not a PASS naming run.json")
    if not (root / "SHA256SUMS").is_file() or (root / "SHA256SUMS").is_symlink() \
            or sha256(root / "SHA256SUMS") != marker.get("sha256sums_sha256"):
        raise Refused(f"{attempt}: SHA256SUMS is not the done marker's")
    for rel, digest in sorted(products.items()):
        f = root / rel
        if not (isinstance(rel, str) and REL.fullmatch(rel) and ".." not in rel.split("/")) \
                or any(q.is_symlink() for q in (f, *f.parents) if q != root and root in q.parents) \
                or not f.is_file() or sha256(f) != digest:
            raise Refused(f"{attempt}: {rel!r} is not a plain file at the done marker's digest")
    run = load(root / "run.json")
    controls = run.get("controls")
    if not (run.get("verdict") == "PASS" and isinstance(controls, dict) and controls
            and all(isinstance(c, dict) and c.get("pass") is True for c in controls.values())
            and obj(controls.get("C-BIND")).get("pass") is True):
        raise Refused(f"{attempt}: run.json is not a PASS with every control, C-BIND included, passing")
    return run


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


def identity(rec: dict, want: dict) -> None:
    """A record carries exactly the wanted identity: present, and the PW's own (reads 2 and 3 of the package)."""
    got = {k: rec.get(k) for k in want}
    if got != want:
        bad = sorted(k for k in want if got[k] != want[k])
        raise Refused(f"a {rec.get('pass')!r} record of task {rec.get('task')!r} differs from the PW's own {bad}")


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
    n_tasks = -(-len(table["members"]) // per)
    want = want_identity(pw, pre, cls, pre_sha)
    roster = [m["name"] for m in table["members"]]
    refs = {m["name"]: m for m in table["members"]}
    rows, reps, seen = [], [], set()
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
            row = files_of(pw, f"main/task-{k}/{name}", product_name(refs[name]))
            if validation:
                certify(pw, f"main/task-{k}/{name}")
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
        row = files_of(pw, f"repeat/task-{k}/{wit[0]}", product_name(refs[wit[0]]))
        if validation:
            certify(pw, f"repeat/task-{k}/{wit[0]}")
            if not (isinstance(rec.get("node"), str) and isinstance(rep.get("node"), str) and rec["node"]
                    and rep["node"] and rec["node"] != rep["node"]):
                raise Refused(f"{rep_path}: the witness did not run on a node other than main task {k}'s")
        reps.append({"member": product_name(refs[wit[0]]),
                     **{c: row[c] for c in REPEATS_COLUMNS if c != "member"}})
    if cls in VALIDATION_CLASSES and seen != set(roster):
        raise Refused(f"the validation certified {sorted(seen)}, not the table's members {sorted(roster)}")
    return rows, reps


def tsv(schema, columns, rows) -> str:
    for r in rows:
        if any("\t" in str(r[c]) or "\n" in str(r[c]) for c in columns):
            raise Refused(f"a cell of {r.get('member')} holds a tab or newline")
    return f"# {schema}\n" + "".join("\t".join(map(str, line)) + "\n"
                                   for line in [columns, *([r[c] for c in columns] for r in rows)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pw", type=Path, required=True)
    ap.add_argument("--class", dest="cls", required=True, choices=("universes", "seeds", "universes139", "cresp135"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        pw = a.pw.resolve()
        name = pw.name
        if name.startswith("ensemble-debug-") or (pw / "ENS-DEBUG-PW.json").exists():
            raise Refused(f"{pw} is a debug PW: the class is verified from production only")
        rows, reps = build(pw, a.cls)
        a.out.mkdir(parents=True, exist_ok=True)
        man, rep = a.out / "class-manifest.tsv", a.out / "class-repeats.tsv"
        for path, text in ((man, tsv(MANIFEST_SCHEMA, MANIFEST_COLUMNS, rows)), (rep, tsv(REPEATS_SCHEMA, REPEATS_COLUMNS, reps))):
            with path.open("x", encoding="ascii") as fh:
                fh.write(text)
        ms, rs = sha256(man), sha256(rep)
        print(json.dumps({"members": len(rows), "witnesses": len(reps), "manifest": f"{man}:{ms}",
                          "repeats": f"{rep}:{rs}"}))
        if a.cls == "universes139":
            pre = load(pw / "preflight" / "preflight.json")
            roster = obj(json.loads(Path(pre["table"]["path"]).read_bytes())).get("roster")
            print(f"VERIFIER: waits on ens-build's --roster mode (ensemble_class_verify.py has none); roster "
                  f"{obj(roster).get('path')}:{obj(roster).get('sha256')}")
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
