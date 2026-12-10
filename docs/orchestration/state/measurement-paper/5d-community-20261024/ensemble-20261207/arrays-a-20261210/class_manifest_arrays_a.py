#!/usr/bin/env python3
"""The class verifier hook: write a production PW's class manifest and repeats TSVs for ensemble_class_verify.py.

    python3 -I -B class_manifest_arrays_a.py --pw PW --class universes --out DIR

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


def identity(rec: dict, pre: dict, cls: str) -> tuple:
    """A record's (table, plan, preflight, kinematics table), each PRESENT and well formed, its table and plan the
    preflight's: an absent field never matches another absent one (read 2 of the package, #7)."""
    pf, kt = rec.get("preflight"), rec.get("kinematics_table")
    if not (rec.get("class") == cls and rec.get("table") == pre["table"] and rec.get("plan") == pre["plan"]
            and isinstance(pf, dict) and pf.get("pass") is True and pf.get("job")
            and isinstance(kt, dict) and isinstance(kt.get("path"), str) and HEX.fullmatch(str(kt.get("sha256")))):
        raise Refused(f"a {rec.get('pass')!r} record of task {rec.get('task')!r} lacks the class, the preflight's "
                      "table and plan, a passing preflight or a kinematics table")
    return (json.dumps(rec["table"], sort_keys=True), json.dumps(rec["plan"], sort_keys=True),
            json.dumps(pf, sort_keys=True), json.dumps(kt, sort_keys=True))


def build(pw: Path, cls: str) -> tuple[list[dict], list[dict]]:
    pre = load(pw / "preflight" / "preflight.json")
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
    per = ((plan.get("classes") or {}).get(cls) or {}).get("members_per_task")
    if not (isinstance(per, int) and not isinstance(per, bool) and per >= 1):
        raise Refused(f"the preflight's plan has no members_per_task for {cls}")
    n_tasks = -(-len(table["members"]) // per)
    ident = None                                       # the one (table, plan, preflight, kinematics) every record shares
    refs = {m["name"]: m for m in table["members"]}
    rows, reps, seen = [], [], set()
    for k in range(n_tasks):
        rec_path = pw / "main" / f"task-{k}" / "arrays-run.json"
        if not rec_path.exists():
            continue                                   # a missing task: its members are left out (INCOMPLETE)
        rec = load(rec_path)
        if rec.get("pass") != "main" or rec.get("task") != k:
            raise Refused(f"{rec_path} is not main task {k}")
        mine = identity(rec, pre, cls)
        if ident is None:
            ident = mine
        if mine != ident:
            raise Refused(f"{rec_path} ran on another table, plan, preflight or kinematics table than task 0's")
        for name in rec.get("members") or []:
            if not (isinstance(name, str) and NAME.fullmatch(name)) or name in seen or name not in refs:
                raise Refused(f"{rec_path}: member {name!r} is not a plain, unique roster name of the table")
            seen.add(name)
            row = files_of(pw, f"main/task-{k}/{name}", Path(refs[name]["reference"]).name)
            rows.append({"member": Path(refs[name]["reference"]).name,
                         "reference_sha256": refs[name]["reference_sha256"], **row,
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
        same = identity(rep, pre, cls) == ident
        if not (rep.get("pass") == "repeat" and rep.get("task") == k and wit == [first] and same
                and rep.get("pass_all") is True and (rep.get("c_repeat") or {}).get("pass") is True):
            raise Refused(f"{rep_path} is not a passing C-REPEAT of main task {k}'s first member {first!r} on the same "
                          "table, plan, preflight and kinematics table")
        row = files_of(pw, f"repeat/task-{k}/{wit[0]}", Path(refs[wit[0]]["reference"]).name)
        reps.append({"member": Path(refs[wit[0]]["reference"]).name,
                     **{c: row[c] for c in REPEATS_COLUMNS if c != "member"}})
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
    ap.add_argument("--class", dest="cls", required=True, choices=("universes",))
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
        print(" ".join(["python3", "-I", "-B", str(VERIFIER), "--class", a.cls, "--manifest", str(man),
                        "--expect-manifest-sha256", ms, "--root", str(pw), "--repeats", str(rep),
                        "--expect-repeats-sha256", rs, "--report", str(a.out / "class-verify.json")]))
        return 0
    except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
