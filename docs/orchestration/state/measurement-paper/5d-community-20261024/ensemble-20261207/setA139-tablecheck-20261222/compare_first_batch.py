#!/usr/bin/env python3
"""List EVERY difference between the first batch's table (setA139, b1-b50) and the batch tables b2-b4 (the director, 2026-12-22).

    python3 -B compare_first_batch.py --rev <commit> [--repo DIR]

check_batch_tables.py compares the batches' rows with each other, so an option wrong in all of them at once passes it. This prints, raw and
in full, what differs between b1's row and each batch's first row, and between the tables without their members. It judges nothing: a
reader does. Run it after check_batch_tables.py has passed, which makes each batch's first row stand for all its rows. The first batch's own
50 rows are compared here with their names, pairs and digests removed; any that differ are listed too. Exit 0 means the list is complete.
"""
import argparse
import difflib
import json
import re
import subprocess
import sys

TABLES = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables"
ABSENT = "(absent)"


def show(x):
    return x if x is ABSENT else json.dumps(x, sort_keys=True)


def diff(a, b, at=""):
    """Every difference as (where, first batch's value, this batch's value); lists are aligned, so one added option is one difference."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [d for k in sorted(set(a) | set(b)) for d in diff(a.get(k, ABSENT), b.get(k, ABSENT), f"{at}/{k}")]
    if isinstance(a, list) and isinstance(b, list):
        ka, kb = [json.dumps(x, sort_keys=True) for x in a], [json.dumps(x, sort_keys=True) for x in b]
        ops = difflib.SequenceMatcher(None, ka, kb, autojunk=False).get_opcodes()
        return [(f"{at}[{i}:{j}]" + (f" (after {a[i - 1]})" if i and isinstance(a[i - 1], str) else ""), a[i:j], b[k:m])
                for op, i, j, k, m in ops if op != "equal"]
    return [] if show(a) == show(b) else [(at, a, b)]


def normal(m):
    """A first-batch row with its own name, pair and argv digest removed wherever they stand."""
    s = json.dumps(m, sort_keys=True)
    for old, new in ((m["name"], "<NAME>"), (m["task_argv_sha256"], "<ARGV SHA256>"), (f'"{m["pair"]}"', '"<PAIR>"'), (f'"--pairs={m["pair"]}"', '"--pairs=<PAIR>"')):
        s = s.replace(old, new)
    # its s2-num-tasks line number, one per member, if the row holds one
    return json.loads(re.sub(r'("task_line": "[^"]*:)[0-9]+"', r'\1<LINE>"', s))


def report(first, batches):
    rows = [normal(m) for m in first["members"]]
    lines = [f"first batch: {len(rows)} rows, {first['members'][0]['name']} to {first['members'][-1]['name']}"]
    for m, r in zip(first["members"], rows):
        lines += [f"  FIRST BATCH ROW {m['name']} differs from {first['members'][0]['name']} at {w}: {show(x)} -> {show(y)}" for w, x, y in diff(rows[0], r)]
    for t in batches:
        for what, a, b in ((f"row {first['members'][0]['name']} -> {t['members'][0]['name']}", first["members"][0], t["members"][0]),
                           ("table without members", *({k: v for k, v in x.items() if k != "members"} for x in (first, t)))):
            found = diff(a, b)
            lines.append(f"== {t['class']}, {what}: {len(found)} differences")
            for w, x, y in found:
                lines += [f"  {w}", f"    first batch: {show(x)}", f"    this batch:  {show(y)}"]
    return lines + ["== END OF LIST"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--rev", required=True, help="a full 40-hex commit")
    ap.add_argument("--repo", default=".")
    a = ap.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", a.rev):
        ap.error("--rev must be a full 40-hex commit")

    def table(cls):
        t = json.loads(subprocess.run(["git", "-C", a.repo, "show", f"{a.rev}:{TABLES}/arrays-a-{cls}.json"], check=True, capture_output=True).stdout)
        if t["class"] != cls or not t["members"]:
            sys.exit(f"STOP {cls}: not that class's table")
        return t
    first = table("setA139")
    if [m["name"] for m in first["members"]] != [f"data_b{b}_j{100 + b}" for b in range(1, 51)]:
        sys.exit("STOP setA139: its members are not b1-b50")
    print(f"comparing at {a.rev}")
    print("\n".join(report(first, [table(f"setA139{b}") for b in ("b2", "b3", "b4")])))


if __name__ == "__main__":
    main()
