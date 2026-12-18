#!/usr/bin/python3 -I -B
"""Laptop: build the FIX-UP inputs from a delete run's receipt (acting-director rulings of 2026-12-12).

  make_fixup_inputs.py --receipt-dir RUN/delete --list delete-list.tsv --repo <laptop clone> --out NEWDIR

  fixup-list-16.tsv  exactly the INCOMPLETE rows of RUN/delete/delete-receipt.tsv, in receipt order:
                     n, kind (fixup), path, head (the delete list's head column), inodes, basis, delete_n, cutoff_utc
                     (the delete run's start_utc from RUN/delete/deleter.json.txt; no file may be newer)
  fixup-tracked.tsv  the identity set: for each fix-up row n, every path of `git ls-tree -r --name-only -z <head>`
                     in the laptop clone (header n, rel; sorted). The deleter checks every remaining path against it.
Refuses (exit 2) if the receipt, the list or a HEAD is malformed or missing. Read-only except the new dir.
"""
import argparse
import json
import os
import re
import subprocess
import sys

FIX_COLS = ["n", "kind", "path", "head", "inodes", "basis", "delete_n", "cutoff_utc"]
LIST_HEAD, LIST_PATH, LIST_INODES, LIST_BASIS = 3, 2, 10, 13


def die(msg):
    print("FIXUP INPUTS REFUSED: %s" % msg)
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    for x in ("--receipt-dir", "--list", "--repo", "--out"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    rec = open(os.path.join(a.receipt_dir, "delete-receipt.tsv")).read().splitlines()
    if not rec or rec[0] != "n\tpath\tverdict\treason\tinodes\tutc\tbasis":
        die("receipt header")
    start = json.load(open(os.path.join(a.receipt_dir, "deleter.json.txt")))["meta"]["start_utc"]
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", start):
        die("deleter.json start_utc %r" % start)
    lst = [l.split("\t") for l in open(a.list).read().splitlines()[1:]]
    by_path = dict((f[LIST_PATH], f) for f in lst)
    rows = []
    for l in rec[1:]:
        f = l.split("\t")
        if len(f) != 7:
            die("receipt row %r" % l[:120])
        if f[2] != "INCOMPLETE":
            continue
        if f[1] not in by_path:
            die("%s is not in the delete list" % f[1])
        L = by_path[f[1]]
        if not re.fullmatch(r"[0-9a-f]{40}", L[LIST_HEAD]):
            die("head of %s" % f[1])
        rows.append([str(len(rows) + 1), "fixup", f[1], L[LIST_HEAD], L[LIST_INODES], L[LIST_BASIS], f[0], start])
    if not rows:
        die("no INCOMPLETE row in the receipt")
    tracked = []
    for r in rows:
        head = r[3]
        p = subprocess.run(["/usr/bin/git", "-C", a.repo, "ls-tree", "-r", "--name-only", "-z", head], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        names = [x.decode("utf-8") for x in p.stdout.split(b"\0") if x]
        if p.returncode or not names:
            die("git ls-tree %s failed (rc %d): %s" % (head, p.returncode, p.stderr.decode()[:200]))
        if any("\t" in x or "\n" in x for x in names):
            die("a tracked path of %s holds a tab or newline" % head)
        tracked += [(int(r[0]), x) for x in names]
    os.mkdir(a.out)
    with open(os.path.join(a.out, "fixup-list-16.tsv"), "x") as fh:
        fh.write("\t".join(FIX_COLS) + "\n" + "".join("\t".join(r) + "\n" for r in rows))
    with open(os.path.join(a.out, "fixup-tracked.tsv"), "x") as fh:
        fh.write("n\trel\n" + "".join("%d\t%s\n" % t for t in sorted(tracked)))
    print("FIXUP INPUTS OK: %d roots, %d tracked paths, cutoff %s, listing inodes %d"
          % (len(rows), len(tracked), start, sum(int(r[4]) for r in rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
