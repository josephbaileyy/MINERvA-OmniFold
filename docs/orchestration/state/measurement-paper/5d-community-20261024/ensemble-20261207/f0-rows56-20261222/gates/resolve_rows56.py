#!/usr/bin/env python3
"""F0 rows 5-6: one producer for all 8,323 members, shown from their own code records (eav139, 2026-12-22).

    python3 -I -B resolve_rows56.py --repo <checkout> --postrefs <the committed login output> --out <producers.json>

Reads the output of `rows56_gates.py postrefs` (the block between the one line "== postrefs" and the one line
"postrefs rc=0"). It passes only if the block is the PASS verdict over exactly this package's 8,323 members, each once and in
its class; every member of a row carries the same whole code record; that record holds exactly the nine files, each with a
full sha256, and the two settings that s5p_nullexp.py writes at PRODUCER, at candidate R's values; and at PRODUCER each file is the one tracked file
with that name, at that sha256 (the wrapper's own rule, resolve_producers.verify). Anything else, such as a second record in
either row, is REFUSED and goes to the director, as it did for row 4.

The result (f0-rows56-producers/1) goes into the tables by make_rows56_tables.py --producers. Exit 0, or 2 refused."""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "f0-20261213", "gates")]
import make_rows56_tables as M  # noqa: E402
import resolve_producers as R  # noqa: E402

need, Refused = M.need, M.Refused
FILES = {"omnifold_nn_core.py", "s5c_pseudo.py", "s5c_unfold.py", "s5e_candidate.py", "s5e_deform.py", "s5n_pseudo.py", "s5p_nullexp.py",
         "unfold_2d_omnifold_unbinned.py", "xsec_nd.py"}
SETTINGS = {"candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}}      # the table's --config, and s5e_candidate.CANDIDATES' values for it


def block(text):
    lines = text.splitlines()
    a = [i for i, x in enumerate(lines) if x == "== postrefs"]
    b = [i for i, x in enumerate(lines) if x.startswith("postrefs rc=")]
    need(len(a) == 1 and len(b) == 1 and a[0] < b[0] and lines[b[0]] == "postrefs rc=0", "the output does not hold one postrefs block that ended rc=0")
    return lines[a[0] + 1:b[0]]


def records(lines, rows):
    """{class: its one whole code record}; rows are the package's members."""
    need(len(lines) > 1, "the block is empty")
    v = json.loads(lines[-1])
    need(v.get("postrefs") == "PASS" and v.get("n") == len(rows) and v.get("failed") == 0, "the last line is not a PASS over every member")
    recs, seen = {}, []
    for x in lines[:-1]:
        if x.startswith("{"):
            d = json.loads(x)
            need(set(d) == {"record", "code_sha256"} and d["record"] not in recs, "a line that is not one new code record")
            recs[d["record"]] = d["code_sha256"]
        else:
            seen.append(tuple(x.split("\t")))
    need(all(len(s) == 3 and s[2] in recs for s in seen), "a member line without its class and a printed record")
    need([s[:2] for s in seen] == [(r["name"], "f0r5" if r["name"].startswith("cal_") else "f0r6") for r in rows], "the lines are not the package's members, each once and in order")
    out = {}
    for c in M.CLASSES:
        used = sorted({s[2] for s in seen if s[1] == c})
        need(len(used) == 1, f"{c}: {len(used)} different code records {used}: back to the director")
        out[c] = recs[used[0]]
    need(len(recs) == len({s[2] for s in seen}), "a record that no member carries")
    return out


def digests(c, rec):
    """{file: sha256} of a record that holds exactly FILES and SETTINGS, the settings at the values given there."""
    need(isinstance(rec, dict) and set(rec) == FILES | set(SETTINGS), f"{c}: the code record does not name exactly the nine files and two settings")
    need(all(rec[k] == v for k, v in SETTINGS.items()), f"{c}: the code record is of another candidate: { {k: rec[k] for k in SETTINGS} }")
    bad = sorted(k for k in FILES if not (isinstance(rec[k], str) and R.HEX64.fullmatch(rec[k])))
    need(not bad, f"{c}: the code record has no full sha256 for {bad}")
    return {k: rec[k] for k in FILES}


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for n in ("--repo", "--postrefs", "--out"):
        ap.add_argument(n, required=True)
    a = ap.parse_args(argv)
    try:
        with open(a.postrefs, "rb") as fh:
            raw = fh.read()
        with open(os.path.join(HERE, "..", "tables", "rows56-members.tsv"), encoding="utf-8") as fh:
            rows = M.read_members(fh.read())
        got = {}
        for c, rec in records(block(raw.decode()), rows).items():
            need(R.verify(a.repo, M.PRODUCER, digests(c, rec)), f"{c}: {M.PRODUCER} does not hold this record's files: back to the director")
            got[c] = {"producer_commit": M.PRODUCER, "n_members": M.CLASSES[c]["n"], "code_sha256": rec}
        text = json.dumps({"schema": "f0-rows56-producers/1", "postrefs_sha256": hashlib.sha256(raw).hexdigest(), "classes": got}, indent=1, sort_keys=True) + "\n"
        with open(a.out, "x", encoding="utf-8") as fh:
            fh.write(text)
    except (Refused, R.Refused, OSError, ValueError, KeyError, TypeError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
