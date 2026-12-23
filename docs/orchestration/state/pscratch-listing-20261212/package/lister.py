#!/usr/bin/python3 -I -B
"""Read-only pscratch listing (GO DIR-GO-PSCRATCHLIST-20261212; the director's ruling: Option B with conditions).

Metadata only: os.scandir + DirEntry.stat(follow_symlinks=False) / os.lstat. No file is opened, no link is followed.
A protected path (one of the prot list's entries under the root) or anything under it is NEVER scandir'd: it is lstat'd only
and reported protected-unmeasured. Ancestors of protected paths ARE scandir'd (Option B); each ancestor's atime/mtime
is lstat'd before its scandir and again after the whole walk (condition (c)). A wall cap stops the walk cleanly.

Clone roots (ops' addition): a listed directory is a clone root when its scandir listing has an entry named .git whose
own lstat type is a directory or a regular file (a worktree). Only the entry's NAME and its lstat type are used; .git is
never opened and never followed. A directory whose name matches ^(deploy|wt)[-_] is tagged deploy-like, with or without
.git. Every counted inode belongs to exactly one OWNER: the innermost clone/deploy-like root above it, or "not in any
root". OWN totals of a root exclude nested roots; INCLUSIVE totals add every nested root's own totals. A protected path
is never listed, so a clone root inside one cannot be seen: such paths are flagged from the prot strings only, no counts.

  nice -n 19 /usr/bin/python3 -I -B lister.py --root /pscratch/sd/j/josephrb --prot PROT --ancestors ANC \
      --cap-s 4800 --out DIR
Python 3.6-compatible, stdlib only.
"""
import argparse
import json
import os
import re
import socket
import stat
import sys
import time

ROOT = "/pscratch/sd/j/josephrb"
HOME_PREFIX = "/global/homes/j/josephrb/"   # the lister's own inputs/outputs live only here
PROT_LINES = 36
DEPLOY_LIKE = re.compile(r"^(deploy|wt)[-_]")
SUMS = ("bytes_apparent", "bytes_alloc", "inodes")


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
        self.roots = {}                        # clone/deploy-like root path -> its OWN totals
        self.loose = new_acc("(not in any clone or deploy-like root)", 0)

    def owner_acc(self, owner):
        return self.loose if owner is None else self.roots[owner]

    def git_marker(self, ents):
        """The .git entry's lstat type (dir or file), from the DirEntry name and stat(follow_symlinks=False) only."""
        for e in ents:
            if e.name == ".git":
                m = e.stat(follow_symlinks=False).st_mode
                if stat.S_ISDIR(m):
                    return "dir"
                if stat.S_ISREG(m):
                    return "file"
                return None
        return None

    def enter(self, d, ents, parent, s, fresh):
        """Called once per listed directory d (ents is None if its scandir failed). Returns the owner for d's
        entries: d itself if d is a clone or deploy-like root, else the parent's owner."""
        git = self.git_marker(ents) if ents is not None else None
        deploy = DEPLOY_LIKE.match(os.path.basename(d)) is not None
        if git is None and not deploy:
            return parent
        r = new_acc(d, d.count("/") - self.root.count("/"))
        r.update({"git": git or ("unknown(scandir error)" if ents is None else "none"), "deploy_like": deploy,
                  "parent_root": parent})
        self.roots[d] = r
        if fresh:                              # d's own inode moves from the parent's owner to d
            self.move(s, self.owner_acc(parent), r)
        return d

    @staticmethod
    def move(s, frm, to):
        frm["inodes"] -= 1; frm["bytes_apparent"] -= s.st_size; frm["bytes_alloc"] -= s.st_blocks * 512
        to["inodes"] += 1; to["bytes_apparent"] += s.st_size; to["bytes_alloc"] += s.st_blocks * 512
        if s.st_mtime_ns > to["newest_mtime_ns"]:
            to["newest_mtime_ns"] = s.st_mtime_ns

    def partial(self, owner):
        a = self.owner_acc(owner)
        a["status"] = "partial(cap)"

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

    def subtree(self, d, acc, owner, sd, fresh_d):
        """Accumulate everything below directory d (d itself already counted by the caller under owner)."""
        stack = [(d, owner, sd, fresh_d)]
        while stack:
            if self.over():
                acc["status"] = "partial(cap)"
                for item in stack:
                    self.partial(item[1])
                return
            cur, parent, scur, fresh_cur = stack.pop()
            try:
                ents = self.scan(cur)
            except OSError as e:
                self.err(acc, "scandir %s: %s" % (cur, e))
                self.enter(cur, None, parent, scur, fresh_cur)
                continue
            own = self.enter(cur, ents, parent, scur, fresh_cur)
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
                fresh = self.add(acc, s, own)
                if stat.S_ISDIR(s.st_mode):
                    stack.append((p, own, s, fresh))

    def add(self, acc, s, owner):
        """Count s once per (st_dev, st_ino), in the row acc and in its owner's OWN totals. True if counted now."""
        key = (s.st_dev, s.st_ino)
        if key in self.seen:
            return False
        self.seen.add(key)
        for a in (acc, self.owner_acc(owner)):
            a["inodes"] += 1
            a["bytes_apparent"] += s.st_size
            a["bytes_alloc"] += s.st_blocks * 512
            if s.st_mtime_ns > a["newest_mtime_ns"]:
                a["newest_mtime_ns"] = s.st_mtime_ns
        return True

    @staticmethod
    def err(acc, msg):
        acc["errors"] += 1
        if len(acc["error_msgs"]) < 5:
            acc["error_msgs"].append(msg)


def new_acc(path, depth):
    return {"path": path, "depth": depth, "bytes_apparent": 0, "bytes_alloc": 0, "inodes": 0, "newest_mtime_ns": 0,
            "errors": 0, "error_msgs": [], "status": "complete", "protected": []}


def clone_table(w):
    kids = dict((p, []) for p in w.roots)
    for p, r in w.roots.items():
        if r["parent_root"] in kids:
            kids[r["parent_root"]].append(p)
    out = []
    for p, r in w.roots.items():
        incl = dict((k, r[k]) for k in SUMS)
        newest, status, nested, stack = r["newest_mtime_ns"], r["status"], [], list(kids[p])
        while stack:
            q = stack.pop()
            nested.append(q)
            for k in SUMS:
                incl[k] += w.roots[q][k]
            newest = max(newest, w.roots[q]["newest_mtime_ns"])
            if w.roots[q]["status"] == "partial(cap)":
                status = "partial(cap)"
            stack.extend(kids[q])
        row = {"path": p, "git": r["git"], "deploy_like": r["deploy_like"], "parent_root": r["parent_root"],
               "status": status, "own_status": r["status"], "nested": sorted(nested), "errors": r["errors"],
               "own_newest_mtime": utc(r["newest_mtime_ns"]) if r["newest_mtime_ns"] else None,
               "incl_newest_mtime": utc(newest) if newest else None}
        for k in SUMS:
            row["own_" + k] = r[k]
            row["incl_" + k] = incl[k]
        out.append(row)
    return sorted(out, key=lambda c: (-c["incl_inodes"], c["path"]))


def prot_table(protected, met):
    """Protected paths under the root: flags from the path STRINGS only (a .git component, a deploy-like component)."""
    met = set(met)
    out = []
    for p in sorted(protected):
        parts = p[len(ROOT) + 1:].split("/") if p != ROOT else []
        clone = None
        if ".git" in parts:
            clone = "/".join([ROOT] + parts[:parts.index(".git")])
        dl = [x for x in parts if DEPLOY_LIKE.match(x)]
        out.append({"path": p, "clone_root_in_path": clone, "deploy_like_in_path": "/".join(dl) or None,
                    "met_in_walk": p in met})
    return out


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
    o0 = w.enter(ROOT, top, None, os.lstat(ROOT), False)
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
        f1 = w.add(r1, s1, o0)
        rows.append(r1)
        if not stat.S_ISDIR(s1.st_mode):
            continue
        if w.over():
            r1["status"] = "partial(cap)"
            w.partial(o0)
            continue
        try:
            sub = w.scan(p1)
        except OSError as x:
            Walk.err(r1, "scandir %s: %s" % (p1, x))
            w.enter(p1, None, o0, s1, f1)
            continue
        o1 = w.enter(p1, sub, o0, s1, f1)
        for e2 in sorted(sub, key=lambda e: e.name):
            p2 = os.path.join(p1, e2.name)
            w.entries += 1
            try:
                s2 = e2.stat(follow_symlinks=False)
            except OSError as x:
                Walk.err(r1, "lstat %s: %s" % (p2, x))
                continue
            if not stat.S_ISDIR(s2.st_mode) and not w.protected_or_under(p2):
                w.add(r1, s2, o1)      # a depth-2 file: counted in its depth-1 root, no row of its own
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
            f2 = w.add(r2, s2, o1)
            w.subtree(p2, r2, o1, s2, f2)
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
    clone_rows = clone_table(w)
    owned = dict((k, sum(r[k] for r in w.roots.values()) + w.loose[k]) for k in SUMS)
    depth1 = dict((k, sum(r[k] for r in rows if r["depth"] == 1)) for k in SUMS)
    totals = {"depth1_rows": depth1, "roots_own_plus_loose": owned, "loose": dict((k, w.loose[k]) for k in SUMS),
              "inodes_seen": len(w.seen), "equal": owned == depth1 and depth1["inodes"] == len(w.seen)}
    prot_flags = prot_table(protected, w.prot_seen)
    dur = time.monotonic() - t0
    meta = {"schema": "pscratch-listing/1", "root": ROOT, "host": socket.gethostname(), "start_utc": start,
            "end_utc": utc(), "duration_s": round(dur, 1), "cap_s": a.cap_s, "timed_out": w.timed_out,
            "entries": w.entries, "inodes_counted": len(w.seen), "protected_paths": len(protected),
            "protected_flagged": sorted(set(w.prot_seen)), "totals_check": totals,
            "clone_columns": "own_* = the root's subtree EXCLUDING nested clone/deploy-like roots; incl_* = own plus "
                             "every nested root's own; each inode is counted once, under its innermost root"}
    for r in rows:
        r["newest_mtime"] = utc(r["newest_mtime_ns"]) if r["newest_mtime_ns"] else None
        r["protected"] = sorted(set(r["protected"]))
    with open(os.path.join(a.out, "listing.json"), "w") as fh:
        json.dump({"meta": meta, "rows": rows, "ancestors": anc_rows, "clone_roots": clone_rows,
                   "protected_clone_flags": prot_flags}, fh, indent=1, sort_keys=True)
    with open(os.path.join(a.out, "listing.txt"), "w") as fh:
        fh.write("pscratch listing %s host %s start %s end %s duration %.1f s cap %d s timed_out %s entries %d\n"
                 % (ROOT, meta["host"], start, meta["end_utc"], dur, a.cap_s, w.timed_out, w.entries))
        fh.write("depth\tbytes_alloc\tbytes_apparent\tinodes\tnewest_mtime\terrors\tstatus\tpath\n")
        for r in sorted(rows, key=lambda r: (-r["bytes_alloc"], r["path"])):
            fh.write("%d\t%d\t%d\t%d\t%s\t%d\t%s\t%s\n" % (r["depth"], r["bytes_alloc"], r["bytes_apparent"],
                     r["inodes"], r["newest_mtime"] or "-", r["errors"], r["status"], r["path"]))
            for m in r["error_msgs"]:
                fh.write("\t\terror: %s\n" % m)
        fh.write("\nclone roots (.git entry by name + lstat type) and deploy-like dirs, %d, sorted by incl_inodes desc.\n"
                 "own_* = the root's subtree EXCLUDING nested roots; incl_* = own + nested roots' own.\n"
                 % len(clone_rows))
        fh.write("incl_inodes\town_inodes\tincl_bytes_alloc\town_bytes_alloc\tincl_bytes_apparent\town_bytes_apparent\t"
                 "incl_newest_mtime\tgit\tdeploy_like\tstatus\tnested\tparent_root\tpath\n")
        for c in clone_rows:
            fh.write("%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s\t%s\t%s\t%d\t%s\t%s\n" % (
                c["incl_inodes"], c["own_inodes"], c["incl_bytes_alloc"], c["own_bytes_alloc"], c["incl_bytes_apparent"],
                c["own_bytes_apparent"], c["incl_newest_mtime"] or "-", c["git"], c["deploy_like"], c["status"],
                len(c["nested"]), c["parent_root"] or "-", c["path"]))
        fh.write("not in any root: inodes %d bytes_alloc %d bytes_apparent %d\n"
                 % (w.loose["inodes"], w.loose["bytes_alloc"], w.loose["bytes_apparent"]))
        fh.write("totals check (roots' own + not-in-any-root == depth-1 rows == inodes seen): %s\n" % totals["equal"])
        fh.write("\nprotected paths met or listed (never scandir'd; a clone root inside one cannot be seen; flags come "
                 "from the prot path strings only, no counts):\n")
        for f in prot_flags:
            fh.write("%s\tclone_root_in_path=%s\tdeploy_like_in_path=%s\tmet_in_walk=%s\n"
                     % (f["path"], f["clone_root_in_path"] or "-", f["deploy_like_in_path"] or "-", f["met_in_walk"]))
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
