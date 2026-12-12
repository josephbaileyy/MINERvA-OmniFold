#!/usr/bin/python3 -I -B
"""Read-only pscratch listing (GO DIR-GO-PSCRATCHLIST-20261212; the director's ruling: Option B with conditions).

Metadata only: os.scandir + DirEntry.stat(follow_symlinks=False) / os.lstat. No file is opened, no link is followed.
A protected path (one of the prot list's /pscratch entries) or anything under it is NEVER scandir'd: it is lstat'd only
and reported protected-unmeasured. Ancestors of protected paths ARE scandir'd (Option B); each ancestor's atime/mtime
is lstat'd before its scandir and again after the whole walk (condition (c)). A wall cap stops the walk cleanly.

  nice -n 19 /usr/bin/python3 -I -B lister.py --root /pscratch/sd/j/josephrb --prot PROT --ancestors ANC \
      --cap-s 4800 --out DIR
Python 3.6-compatible, stdlib only.
"""
import argparse
import json
import os
import socket
import stat
import sys
import time

ROOT = "/pscratch/sd/j/josephrb"
HOME_PREFIX = "/global/homes/j/josephrb/"   # the lister's own inputs/outputs live only here
PROT_LINES = 36


class Refusal(Exception):
    pass


def utc(ns=None):
    t = time.time() if ns is None else ns / 1e9
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def own_path(path, what):
    """The lister's own files (its inputs and outputs) must sit in the private temp dir under HOME_PREFIX."""
    p = os.path.abspath(path)
    if not p.startswith(HOME_PREFIX) or "/../" in p + "/" or os.path.islink(os.path.dirname(p)):
        raise Refusal("%s %s is not under %s" % (what, path, HOME_PREFIX))
    return p


def load_list(path, what):
    path = own_path(path, what)
    if not os.path.isfile(path) or os.path.islink(path):
        raise Refusal("%s %s is not a regular file" % (what, path))
    with open(path) as fh:            # the lister's own inputs (in its private temp dir), never a pscratch file
        return [l.strip() for l in fh.read().splitlines() if l.strip()]


def is_under(p, q):
    return p == q or p.startswith(q + "/")


class Walk(object):
    def __init__(self, root, protected, ancestors, cap_s):
        self.root = root
        self.protected = protected
        self.ancestors = set(ancestors)
        self.deadline = time.monotonic() + cap_s
        self.timed_out = False
        self.anc_before = {}
        self.seen = set()
        self.entries = 0
        self.prot_seen = []

    def protected_or_under(self, p):
        return any(is_under(p, q) for q in self.protected)

    def over(self):
        if time.monotonic() >= self.deadline:
            self.timed_out = True
        return self.timed_out

    def lstat_anc(self, p):
        s = os.lstat(p)
        return {"atime_ns": s.st_atime_ns, "mtime_ns": s.st_mtime_ns}

    def scan(self, d):
        """List ONE directory that is neither protected nor under a protected path. Returns DirEntry list."""
        if self.protected_or_under(d):
            raise Refusal("internal: scandir asked for protected %s" % d)
        if d in self.ancestors and d not in self.anc_before:
            self.anc_before[d] = self.lstat_anc(d)
        with os.scandir(d) as it:
            return list(it)

    def subtree(self, d, acc):
        """Accumulate everything below directory d (d itself already counted by the caller)."""
        stack = [d]
        while stack:
            if self.over():
                acc["status"] = "partial(cap)"
                return
            cur = stack.pop()
            try:
                ents = self.scan(cur)
            except OSError as e:
                self.err(acc, "scandir %s: %s" % (cur, e))
                continue
            for e in ents:
                self.entries += 1
                p = os.path.join(cur, e.name)
                try:
                    s = e.stat(follow_symlinks=False)
                except OSError as x:
                    self.err(acc, "lstat %s: %s" % (p, x))
                    continue
                if self.protected_or_under(p):
                    self.prot_seen.append(p)
                    acc["protected"].append(p)
                    if acc["status"] == "complete":
                        acc["status"] = "contains-protected"
                    continue
                self.add(acc, s)
                if stat.S_ISDIR(s.st_mode):
                    stack.append(p)

    def add(self, acc, s):
        key = (s.st_dev, s.st_ino)
        if key in self.seen:
            return
        self.seen.add(key)
        acc["inodes"] += 1
        acc["bytes_apparent"] += s.st_size
        acc["bytes_alloc"] += s.st_blocks * 512
        if s.st_mtime_ns > acc["newest_mtime_ns"]:
            acc["newest_mtime_ns"] = s.st_mtime_ns

    @staticmethod
    def err(acc, msg):
        acc["errors"] += 1
        if len(acc["error_msgs"]) < 5:
            acc["error_msgs"].append(msg)


def new_acc(path, depth):
    return {"path": path, "depth": depth, "bytes_apparent": 0, "bytes_alloc": 0, "inodes": 0, "newest_mtime_ns": 0,
            "errors": 0, "error_msgs": [], "status": "complete", "protected": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--prot", required=True)
    ap.add_argument("--ancestors", required=True)
    ap.add_argument("--cap-s", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.root != ROOT:
        raise Refusal("root %r is not exactly %s" % (a.root, ROOT))
    prot_all = load_list(a.prot, "prot list")
    if len(prot_all) != PROT_LINES:
        raise Refusal("prot list has %d non-empty lines, not %d" % (len(prot_all), PROT_LINES))
    protected = [p.rstrip("/") for p in prot_all if is_under(p.rstrip("/"), ROOT)]
    ancestors = [p.rstrip("/") for p in load_list(a.ancestors, "ancestor list")]
    for q in ancestors:
        if not is_under(q, ROOT) or not any(p.startswith(q + "/") for p in protected):
            raise Refusal("ancestor %s is not a proper ancestor of a protected path under the root" % q)
        if any(is_under(q, p) for p in protected):
            raise Refusal("ancestor %s is itself protected or under a protected path" % q)
    if not 60 <= a.cap_s <= 4800:
        raise Refusal("cap %d s is outside 60..4800" % a.cap_s)
    a.out = own_path(a.out, "out dir")
    if os.path.lexists(a.out):
        raise Refusal("out %s exists" % a.out)
    os.mkdir(a.out, 0o700)

    t0, start = time.monotonic(), utc()
    w = Walk(ROOT, protected, ancestors, a.cap_s)
    rows = []
    top = w.scan(ROOT)
    for e1 in sorted(top, key=lambda e: e.name):
        p1 = os.path.join(ROOT, e1.name)
        w.entries += 1
        try:
            s1 = e1.stat(follow_symlinks=False)
        except OSError as x:
            r = new_acc(p1, 1); Walk.err(r, "lstat %s: %s" % (p1, x)); rows.append(r)
            continue
        r1 = new_acc(p1, 1)
        if w.protected_or_under(p1):
            r1["status"] = "protected-unmeasured"
            r1["protected"].append(p1)
            w.prot_seen.append(p1)
            rows.append(r1)
            continue
        w.add(r1, s1)
        rows.append(r1)
        if not stat.S_ISDIR(s1.st_mode):
            continue
        if w.over():
            r1["status"] = "partial(cap)"
            continue
        try:
            sub = w.scan(p1)
        except OSError as x:
            Walk.err(r1, "scandir %s: %s" % (p1, x))
            continue
        for e2 in sorted(sub, key=lambda e: e.name):
            p2 = os.path.join(p1, e2.name)
            w.entries += 1
            try:
                s2 = e2.stat(follow_symlinks=False)
            except OSError as x:
                Walk.err(r1, "lstat %s: %s" % (p2, x))
                continue
            if not stat.S_ISDIR(s2.st_mode) and not w.protected_or_under(p2):
                w.add(r1, s2)          # a depth-2 file: counted in its depth-1 root, no row of its own
                continue
            r2 = new_acc(p2, 2)
            if w.protected_or_under(p2):
                r2["status"] = "protected-unmeasured"
                r2["protected"].append(p2)
                w.prot_seen.append(p2)
                r1["protected"].append(p2)
                if r1["status"] == "complete":
                    r1["status"] = "contains-protected"
                rows.append(r2)
                continue
            w.add(r2, s2)
            w.subtree(p2, r2)
            rows.append(r2)
            for k in ("bytes_apparent", "bytes_alloc", "inodes", "errors"):
                r1[k] += r2[k]
            r1["newest_mtime_ns"] = max(r1["newest_mtime_ns"], r2["newest_mtime_ns"])
            if r2["status"] == "partial(cap)":
                r1["status"] = "partial(cap)"
            elif r2["status"] == "contains-protected" and r1["status"] == "complete":
                r1["status"] = "contains-protected"
            r1["protected"].extend(r2["protected"])

    anc_rows = []
    for q in sorted(ancestors):
        b = w.anc_before.get(q)
        try:
            after = w.lstat_anc(q)
        except OSError as x:
            after = {"error": str(x)}
        anc_rows.append({"path": q, "scanned": b is not None,
                         "atime_before": utc(b["atime_ns"]) if b else None,
                         "atime_after": utc(after["atime_ns"]) if "atime_ns" in after else None,
                         "atime_before_ns": b["atime_ns"] if b else None, "atime_after_ns": after.get("atime_ns"),
                         "changed": (b is not None and after.get("atime_ns") != b["atime_ns"])})
    dur = time.monotonic() - t0
    meta = {"schema": "pscratch-listing/1", "root": ROOT, "host": socket.gethostname(), "start_utc": start,
            "end_utc": utc(), "duration_s": round(dur, 1), "cap_s": a.cap_s, "timed_out": w.timed_out,
            "entries": w.entries, "inodes_counted": len(w.seen), "protected_paths": len(protected),
            "protected_flagged": sorted(set(w.prot_seen))}
    for r in rows:
        r["newest_mtime"] = utc(r["newest_mtime_ns"]) if r["newest_mtime_ns"] else None
        r["protected"] = sorted(set(r["protected"]))
    with open(os.path.join(a.out, "listing.json"), "w") as fh:
        json.dump({"meta": meta, "rows": rows, "ancestors": anc_rows}, fh, indent=1, sort_keys=True)
    with open(os.path.join(a.out, "listing.txt"), "w") as fh:
        fh.write("pscratch listing %s host %s start %s end %s duration %.1f s cap %d s timed_out %s entries %d\n"
                 % (ROOT, meta["host"], start, meta["end_utc"], dur, a.cap_s, w.timed_out, w.entries))
        fh.write("depth\tbytes_alloc\tbytes_apparent\tinodes\tnewest_mtime\terrors\tstatus\tpath\n")
        for r in sorted(rows, key=lambda r: (-r["bytes_alloc"], r["path"])):
            fh.write("%d\t%d\t%d\t%d\t%s\t%d\t%s\t%s\n" % (r["depth"], r["bytes_alloc"], r["bytes_apparent"],
                     r["inodes"], r["newest_mtime"] or "-", r["errors"], r["status"], r["path"]))
            for m in r["error_msgs"]:
                fh.write("\t\terror: %s\n" % m)
    with open(os.path.join(a.out, "ancestors-atime.txt"), "w") as fh:
        fh.write("path\tscanned\tatime_before\tatime_after\tchanged\n")
        for r in anc_rows:
            fh.write("%s\t%s\t%s\t%s\t%s\n" % (r["path"], r["scanned"], r["atime_before"], r["atime_after"],
                                              r["changed"]))
    print("pscratch listing done: %d entries, %.1f s, timed_out %s" % (w.entries, dur, w.timed_out))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refusal as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        sys.exit(3)
