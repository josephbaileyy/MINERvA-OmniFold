"""Convert limitation-resolver's committed rows for members 5-7 into the pilot's attempt table.

    python3 -I make_lr_tables.py --repo <checkout> --commit <40-hex> --rows <repo path of lr-members.json> --out tables

The rows file (limitation-resolver's lr-members/1, 2026-12-08: {"members": [rows]}, each row with member, writer,
wrapper, argv, producer_commit, reference, reads, product, threads, record (a glob matching exactly one run record),
products, bitwise, stop_file, note) is read with `git show <commit>:<rows>`. Each argv token's placeholders map to the
driver's: $DD -> {W}, $PR -> {PROD}, $OUT -> {OUT}, $REF -> {REF}, $S -> the staged root; any other "$" is refused.

Refused also (second read 1, B4/B5):
- a read, an argv path (also the value of an --option=value token) or a reference tar under a cov2d protected path;
- a read under the staged root that is not a RECEIPT row of the merged staging receipt with that sha256;
- an absolute argv path that is neither a declared read nor a directory holding one (so no input escapes the reads);
- an argv without exactly one token holding {OUT}, or an empty record, product or bitwise list.
The rows go to wave 2 (declaration §6: two waves, 1-4 then 5-7), with verdict_rule "ens-stdout" (the wrappers' records
carry no verdict: run_pilot.read_record) and make_out (the wrappers take a new or empty --out directory). Writes
tables/lr-members.json (refused if it exists).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I drops the script's directory
import make_pilot_tables as mpt  # noqa: E402

MAP = (("$DD", "{W}"), ("$PR", "{PROD}"), ("$OUT", "{OUT}"), ("$REF", "{REF}"), ("$S", mpt.S))
KEYS = {"member", "writer", "wrapper", "argv", "producer_commit", "reference", "reads", "product", "threads",
        "record", "products", "bitwise"}


def convert(repo, commit, rows_path):
    doc = json.loads(mpt.show(repo, commit, rows_path))
    if not isinstance(doc, dict) or doc.get("schema") != "lr-members/1":
        raise mpt.Refused("the rows file is not lr-members/1")
    rows = doc["members"]
    receipt = mpt.receipt(repo, commit)
    roots = mpt.fence(repo, commit)
    if not isinstance(rows, list) or sorted(r.get("member") for r in rows) != [5, 6, 7]:
        raise mpt.Refused("the rows must be exactly members 5, 6 and 7")
    attempts = []
    for r in rows:
        missing = KEYS - set(r)
        if missing:
            raise mpt.Refused(f"member {r['member']}: missing {sorted(missing)}")
        if not re.fullmatch(r"nd-unfolding/ensemble/ens_[a-z0-9_]+\.py", r["wrapper"]):
            raise mpt.Refused(f"member {r['member']}: wrapper {r['wrapper']!r}")
        if not re.fullmatch(r"[0-9a-f]{40}", r["producer_commit"]):
            raise mpt.Refused(f"member {r['member']}: producer_commit is not 40 hex")
        mpt.git(repo, "cat-file", "-e", f"{r['producer_commit']}^{{commit}}")
        argv = []
        for tok in r["argv"]:
            for old, new in MAP:
                tok = tok.replace(old, new)
            if "$" in tok:
                raise mpt.Refused(f"member {r['member']}: unmapped placeholder in {tok}")
            argv.append(tok)
        reads = {}
        for read in r["reads"]:
            path = read["path"]
            for old, new in MAP:
                path = path.replace(old, new)
            if "$" in path or not mpt.HEX64.fullmatch(read["sha256"]):
                raise mpt.Refused(f"member {r['member']}: read {read}")
            if mpt.fenced(path, roots):
                raise mpt.Refused(f"member {r['member']}: {path} lies under a cov2d protected path")
            if path.startswith(mpt.S + "/"):
                row = receipt.get(path)
                if row is None or row["sha256"] != read["sha256"]:
                    raise mpt.Refused(f"member {r['member']}: {path} is not a staging RECEIPT row with that sha256")
            reads[path] = read["sha256"]
        if sum("{OUT}" in tok for tok in argv) != 1:
            raise mpt.Refused(f"member {r['member']}: the argv must name {{OUT}} exactly once")
        for tok in argv:
            for value in {tok, tok.split("=", 1)[-1]}:
                if not value.startswith("/"):
                    continue
                if mpt.fenced(value, roots):
                    raise mpt.Refused(f"member {r['member']}: {value} lies under a cov2d protected path")
                if not any(p == value or p.startswith(value.rstrip("/") + "/") for p in reads):
                    raise mpt.Refused(f"member {r['member']}: {value} is not a declared read nor holds one")
        if not (r["record"] and r["products"] and r["bitwise"]):
            raise mpt.Refused(f"member {r['member']}: C-REPEAT needs a record and non-empty product and bitwise lists")
        ref = r["reference"]
        if mpt.fenced(ref["hpss_tar"], roots) or not mpt.HEX64.fullmatch(ref["sha256"]):
            raise mpt.Refused(f"member {r['member']}: reference {ref}")
        attempts.append({
            "attempt": f"m{r['member']}", "member": r["member"], "writer": r["writer"], "wave": 2, "gate": None,
            "deferred": None, "producer_commit": r["producer_commit"], "dtype": None,
            "cmd": [f"{{W}}/{r['wrapper']}", *argv], "inputs_sha256": {}, "make_out": True,
            "verdict_rule": "ens-stdout", "stop_file": r.get("stop_file"),
            "reference_tape": {k: ref[k] for k in ("hpss_tar", "member", "sha256", "bytes")},
            "reads": reads, "product": r["product"], "threads": r["threads"],
            "repeat": {"record": r["record"], "products": r["products"], "bitwise": r["bitwise"]},
            **({"note": r["note"]} if "note" in r else {})})
    return {"schema": mpt.SCHEMA, "commit": commit, "rows": rows_path,
            "rows_sha256": hashlib.sha256(mpt.show(repo, commit, rows_path, binary=True)).hexdigest(),
            "table": None, "attempts": attempts}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    target = a.out / "lr-members.json"
    if target.exists():
        raise SystemExit(f"REFUSED: {target} exists")
    try:
        table = convert(a.repo, a.commit, a.rows)
    except mpt.Refused as exc:
        raise SystemExit(f"REFUSED: {exc}")
    data = json.dumps(table, indent=1, sort_keys=True) + "\n"
    with open(target, "x") as fh:
        fh.write(data)
    print(f"{hashlib.sha256(data.encode()).hexdigest()}  {target}  attempts={len(table['attempts'])}")


if __name__ == "__main__":
    sys.exit(main())
