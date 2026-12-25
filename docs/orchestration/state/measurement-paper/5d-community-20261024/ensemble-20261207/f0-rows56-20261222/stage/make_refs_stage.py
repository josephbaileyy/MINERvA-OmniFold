#!/usr/bin/env python3
"""F0 rows 5-6: the two login steps that stage the 8,323 references (eav139, 2026-12-22).

    python3 -I -B make_refs_stage.py --emit table|b1|b2     (to stdout)
    python3 -I -B make_refs_stage.py --pins [--check]       (the three sha256 lines of connect_refs56.sh)

Both steps are the programs that staged rows 1-4's references on 2026-12-15 (../../f0-20261213/stage/), with the edits
in B1 and B2 below and no others. Each edit must match exactly once. They are generated, not committed: the table is
2.6 MB and says nothing that tables/rows56-members.tsv does not. The launcher hashes what this file emits against its
own pins before it sends a byte.

    table  every reference: its member name in f0b.tar, its place under REFROOT, its sha256 and its size. The tar's own
           record (path, bytes, md5) is the one in rows 1-4's stage table.
    b1     put_table_login.py: makes REFROOT (0750) if it is absent, then writes the table there, read-only.
    b2     stage_tape_f0.py with one group: reads f0b.tar once as a stream, writes the listed members, checks each
           against its sha256, and promotes them only when all 8,323 have passed.

REFROOT is new: rows 1-4's root already holds a receipt and a log folder, and that program never runs twice in a root.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import make_rows56_tables as M  # noqa: E402

need, Refused = M.need, M.Refused
OLD = os.path.join(HERE, "..", "..", "f0-20261213", "stage")
TABLES = os.path.join(HERE, "..", "tables")
LAUNCHER = os.path.join(HERE, "connect_refs56.sh")
OLDROOT = M.T.ROOT
NAME = "f0-refs56-table.json"
SOURCES = {"put_table_login.py": "f320956f2e13716881c8284d0c37b1429bbe572760242f40c4589243fc36bbc3",
           "stage_tape_f0.py": "f99b0dc15e45a6e6b0ad5f7cca2707cd3b292da06b7527620f4af7bf042496aa",
           "tables/f0-stage-table.json": "fca211005f73493748e809b14d51b0b5514d9db1a40fc0b3ce58376c9dd55703"}
B1 = [(f'ROOT = "{OLDROOT}"\n', f'ROOT = "{M.REFROOT}"\n'),
      ('NAME = "f0-stage-table.json"\n', f'NAME = "{NAME}"\n'),
      ("    r = os.lstat(ROOT) if os.path.lexists(ROOT) else None\n",
       "    if not os.path.lexists(ROOT):\n        os.mkdir(ROOT, 0o750)\n"
       "    r = os.lstat(ROOT) if os.path.lexists(ROOT) else None\n")]
B2 = [('GROUPS = ("inputs", "f0b", "bank_detector")    # the staging order: the smaller tars first\n', 'GROUPS = ("f0b",)\n'),
      ('SHA_REQUIRED = {"bank_detector"}                # B\' record: a stream sha256, no md5 value\n', "SHA_REQUIRED = set()\n"),
      ("exactly inputs, f0b and bank_detector", "exactly f0b")]


def source(name):
    with open(os.path.join(OLD, name), "rb") as fh:
        raw = fh.read()
    need(hashlib.sha256(raw).hexdigest() == SOURCES[name], f"{name} is not the program or table of 2026-12-15")
    return raw.decode()


def edit(text, edits, name):
    for old, new in edits:
        need(text.count(old) == 1, f"{name}: {old!r} is there {text.count(old)} times, not once")
        text = text.replace(old, new)
    return text


def table():
    with open(os.path.join(TABLES, "rows56-groups.json"), encoding="utf-8") as fh:
        groups = json.load(fh)
    with open(os.path.join(TABLES, "rows56-members.tsv"), encoding="utf-8") as fh:
        rows = M.read_members(fh.read())
    members = []
    for row in rows:
        ref = M.expand(groups, row)["reference"]
        need(ref["staged"].startswith(M.REFROOT + "/f0b/"), f"{row['name']}: staged outside {M.REFROOT}/f0b")
        members.append({"member": ref["original"][1:], "dest": ref["staged"][len(M.REFROOT) + 1:], "sha256": ref["sha256"],
                        "bytes": ref["bytes"]})
    need(len(members) == 8323 == len({m["dest"] for m in members}) == len({m["member"] for m in members}), "not 8,323 distinct references")
    src = json.loads(source("tables/f0-stage-table.json"))["groups"]["f0b"]["source"]
    doc = {"schema": "tapestage/1", "dest_top": M.REFROOT, "groups": {"f0b": {"source": src, "members": members}}}
    return json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n"


def b1():
    text, tab = source("put_table_login.py"), table()
    need("'''" not in tab and "\\" not in tab, "the table cannot be embedded in a raw string")
    start = text.index("\n", text.index("# --- TABLE")) + 1
    stop = text.index("# --- end of TABLE")
    head = edit(text[:start], B1[:2], "put_table_login.py")
    tail = edit(text[stop:], B1[2:], "put_table_login.py")
    return head + "TABLE = r'''" + tab + "'''\nTABLE_SHA = \"" + hashlib.sha256(tab.encode()).hexdigest() + "\"\n" + tail


def b2():
    return edit(source("stage_tape_f0.py"), B2, "stage_tape_f0.py")


EMIT = {"table": table, "b1": b1, "b2": b2}
PINS = {"TABLE_SHA": "table", "SB1_SHA": "b1", "SB2_SHA": "b2"}


def pinned(text):
    for key, what in PINS.items():
        text, n = re.subn(rf"^{key}=[0-9a-f]*$", f"{key}={hashlib.sha256(EMIT[what]().encode()).hexdigest()}", text, flags=re.M)
        need(n == 1, f"the launcher has {n} {key} lines")
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    one = ap.add_mutually_exclusive_group(required=True)
    one.add_argument("--emit", choices=sorted(EMIT))
    one.add_argument("--pins", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.emit:
            sys.stdout.buffer.write(EMIT[a.emit]().encode())
            return 0
        with open(LAUNCHER, encoding="utf-8") as fh:
            old = fh.read()
        new = pinned(old)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    if a.check:
        print("pins " + ("OK" if old == new else "DIFFER"))
        return int(old != new)
    with open(LAUNCHER, "w", encoding="utf-8") as fh:
        fh.write(new)
    print("pins written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
