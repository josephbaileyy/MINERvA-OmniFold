#!/usr/bin/env python3
"""Check, BEFORE an OUT is read, that a launcher OUT directory was committed whole and byte-equal.

    out_commit_check.py OUTDIR RELDIR [--extra NAME]...     (run from the repository checkout that holds the commit)

OUTDIR is the launcher's OUT on this host. RELDIR is the receipt directory in the repository, relative to the top.
Every regular file under OUTDIR (recursively) must be in HEAD at RELDIR/<its relative path>, renamed as receipts are:
`*.out` -> `*.out.txt`, `*.err` -> `*.err.txt` (.gitignore matches *.out and *.err; `git add <dir>` skips them with no
message: the MS139 smoke OUT 974122f4, 2026-12-20). The HEAD blob must hash to the OUT file's sha256. RELDIR in HEAD
must hold nothing else, except the names given with --extra (for example console.txt, written beside the OUT).
`git status --porcelain --ignored -- RELDIR` must be empty, so nothing is staged, changed, untracked or ignored there.
A symlink, a non-regular file or an unreadable file under OUTDIR refuses. Nothing is printed from any file's contents.

exit 0 and `OUT-COMMIT OK files=<n> head=<sha>` only if all of that holds; otherwise exit 1 with one line per problem
and `OUT-COMMIT REFUSED`; usage errors exit 2.
"""
import hashlib
import os
import stat
import subprocess
import sys


def git(*a):
    p = subprocess.run(["git", *a], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("git %s: rc %d" % (" ".join(a[:2]), p.returncode))
    return p.stdout


def renamed(rel):
    if rel.endswith(".out") or rel.endswith(".err"):
        return rel + ".txt"
    return rel


def out_files(outdir, bad):
    got = {}
    for root, dirs, files in os.walk(outdir):
        for d in list(dirs):
            if os.path.islink(os.path.join(root, d)):
                bad.append("%s is a symlink" % os.path.join(root, d))
                dirs.remove(d)
        for f in files:
            p = os.path.join(root, f)
            s = os.lstat(p)
            if not stat.S_ISREG(s.st_mode):
                bad.append("%s is not a regular file" % p)
                continue
            try:
                with open(p, "rb") as fh:
                    h = hashlib.sha256(fh.read()).hexdigest()
            except OSError as e:
                bad.append("%s: %s" % (p, e.strerror))
                continue
            rel = os.path.relpath(p, outdir)
            if renamed(rel) in got:
                bad.append("%s and its renamed form are both in the OUT" % rel)
            got[renamed(rel)] = h
    return got


def main(argv):
    extras, pos = set(), []
    i = 0
    while i < len(argv):
        if argv[i] == "--extra" and i + 1 < len(argv):
            extras.add(argv[i + 1]); i += 2
        else:
            pos.append(argv[i]); i += 1
    if len(pos) != 2 or any(a.startswith("-") for a in pos):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    outdir, reldir = pos[0].rstrip("/"), pos[1].strip("/")
    if not os.path.isdir(outdir) or os.path.islink(outdir):
        print("OUT-COMMIT REFUSED: %s is not a directory" % outdir)
        return 1
    bad = []
    want = out_files(outdir, bad)
    if not want:
        bad.append("%s holds no files" % outdir)
    head = git("rev-parse", "HEAD").decode().strip()
    tree = {}
    for line in git("ls-tree", "-r", "-z", "HEAD", "--", reldir + "/").split(b"\0"):
        if not line:
            continue
        meta, path = line.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        tree[os.path.relpath(path.decode(), reldir)] = (mode, kind, blob)
    for rel, h in sorted(want.items()):
        if rel not in tree:
            bad.append("%s/%s is not in HEAD" % (reldir, rel))
            continue
        mode, kind, blob = tree[rel]
        if kind != "blob" or mode not in ("100644", "100755"):
            bad.append("%s/%s is %s %s in HEAD, not a file" % (reldir, rel, mode, kind))
            continue
        if hashlib.sha256(git("cat-file", "blob", blob)).hexdigest() != h:
            bad.append("%s/%s in HEAD is not byte-equal to the OUT" % (reldir, rel))
    for rel in sorted(set(tree) - set(want) - extras):
        bad.append("%s/%s is in HEAD but not in the OUT (not --extra)" % (reldir, rel))
    for rel in sorted(extras - set(tree)):
        bad.append("--extra %s is not in HEAD" % rel)
    st = git("status", "--porcelain", "--ignored", "--", reldir + "/").decode()
    if st:
        bad.append("git status --ignored is not empty under %s (%d lines)" % (reldir, len(st.splitlines())))
    for b in bad:
        print(b)
    if bad:
        print("OUT-COMMIT REFUSED")
        return 1
    print("OUT-COMMIT OK files=%d head=%s" % (len(want), head))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
