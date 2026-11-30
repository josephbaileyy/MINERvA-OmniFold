"""Read-only size survey under /pscratch/sd/j/josephrb (run on a NERSC login node, script on stdin). Version 2.

One pass per root with os.scandir and lstat only: no file is opened, nothing is written, symlinks are never followed.
For every directory it sums the apparent size (st_size of every non-directory entry beneath it), the count of those
entries, and the newest mtime with its path. It prints a row for the root (depth 0), for every directory down to
DEPTH, and below DEPTH for every child of a printed directory whose own size exceeds EXPAND_GIB (so a large directory
is followed down until its children are small or it has none). Directory reads may update directory atimes; file
atimes are not touched (no file is opened).

usage: python3 -I -B - --depth DEPTH --expand-gib GIB ROOT [ROOT ...]
  each ROOT a normalized absolute path under /pscratch/sd/j/josephrb (the area itself allowed), a real directory.

An EXCLUDED path is never listed: it is reported as an EXCL row with no size, and its contents are in no total.

Output (stdout): first the exclusion list as held here, then one tab-separated row per printed directory, unsorted:
  EXCLUDE  path  no-descent      PROTECTED  path  lstat-only      (the lists above, always printed first)
  EXCL  depth  path  kind        (an EXCLUDED path met in a listing; not descended; no size)
  ROW  depth  apparent_bytes  entries  newest_mtime_utc  newest_path  path
  ERR  path  error            (an entry that could not be listed or lstat'ed; counted, never fatal)
  END  rows  errors  elapsed_s
"""
import os
import stat
import sys
import time

AREA = "/pscratch/sd/j/josephrb"
GIB = 1 << 30
# cov2d's protected entries under the survey roots (cov2d, 2026-11-30, from cov2d_protected_paths and the atime lists):
# no scandir, readdir or open beneath an EXCLUDED directory (its own lstat, from its parent's listing, is allowed);
# the PROTECTED files are lstat'ed by their parent's listing only, as every file is, and are never candidates.
EXCLUDED = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware",
            "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux")
PROTECTED = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
             "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root",
             "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root")


def utc(ns):
    return "-" if ns < 0 else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ns // 10**9))


def parse(argv):
    depth = gib = None
    roots = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--depth", "--expand-gib") and i + 1 < len(argv):
            v = argv[i + 1]
            if not v.isdigit():
                raise SystemExit("REFUSED: %s %r is not a non-negative integer" % (a, v))
            if a == "--depth":
                depth = int(v)
            else:
                gib = int(v)
            i += 2
            continue
        if a.startswith("-"):
            raise SystemExit("REFUSED: unknown option %r" % a)
        roots.append(a)
        i += 1
    if depth is None or gib is None or not roots:
        raise SystemExit("REFUSED: usage: --depth DEPTH --expand-gib GIB ROOT [ROOT ...]")
    if depth > 12 or gib < 1:
        raise SystemExit("REFUSED: depth %d or expand-gib %d out of range" % (depth, gib))
    for r in roots:
        if any(r == x or r.startswith(x + "/") for x in EXCLUDED):
            raise SystemExit("REFUSED: root %r is or lies under an excluded directory" % r)
        if not os.path.isabs(r) or os.path.normpath(r) != r or not (r == AREA or r.startswith(AREA + "/")):
            raise SystemExit("REFUSED: root %r is not a normalized path under %s" % (r, AREA))
    if len(set(roots)) != len(roots):
        raise SystemExit("REFUSED: a repeated root")
    return depth, gib, roots


def survey(root, errs, excl):
    """{dir path: [bytes, entries, newest_ns, newest_path, depth]} for root and every directory under it. An EXCLUDED
    path met in a listing is appended to ``excl`` as (depth, path, kind) and neither descended nor counted."""
    st = os.lstat(root)
    if not stat.S_ISDIR(st.st_mode):
        raise SystemExit("REFUSED: root %r is not a directory" % root)
    agg = {root: [0, 0, -1, "", 0]}
    order = [root]
    stack = [root]
    parent = {}
    while stack:
        d = stack.pop()
        try:
            it = os.scandir(d)
        except OSError as e:
            errs.append((d, e.strerror or type(e).__name__))
            continue
        with it:
            for ent in it:
                try:
                    s = ent.stat(follow_symlinks=False)
                except OSError as e:
                    errs.append((ent.path, e.strerror or type(e).__name__))
                    continue
                if ent.path in EXCLUDED:
                    excl.append((agg[d][4] + 1, ent.path, "dir" if stat.S_ISDIR(s.st_mode) else "non-dir"))
                    continue
                if stat.S_ISDIR(s.st_mode):
                    agg[ent.path] = [0, 0, -1, "", agg[d][4] + 1]
                    parent[ent.path] = d
                    order.append(ent.path)
                    stack.append(ent.path)
                    continue
                a = agg[d]
                a[0] += s.st_size
                a[1] += 1
                if s.st_mtime_ns > a[2]:
                    a[2], a[3] = s.st_mtime_ns, ent.path
    for d in reversed(order):              # children before parents: fold each directory into its parent
        if d in parent:
            a, p = agg[d], agg[parent[d]]
            p[0] += a[0]
            p[1] += a[1]
            if a[2] > p[2]:
                p[2], p[3] = a[2], a[3]
    return agg, parent


def chosen(agg, parent, depth, gib):
    """The printed directories: depth <= DEPTH, or a printed parent larger than GIB."""
    out = set()
    for d in sorted(agg, key=lambda x: agg[x][4]):
        lvl = agg[d][4]
        if lvl <= depth or (parent.get(d) in out and agg[parent[d]][0] > gib * GIB):
            out.add(d)
    return out


def main(argv):
    t0 = time.time()
    depth, gib, roots = parse(argv)
    rows = 0
    errs = []
    for x in EXCLUDED:
        print("EXCLUDE\t%s\tno-descent" % x)
    for x in PROTECTED:
        print("PROTECTED\t%s\tlstat-only" % x)
    for root in roots:
        excl = []
        agg, parent = survey(root, errs, excl)
        for lvl, x, kind in excl:
            print("EXCL\t%d\t%s\t%s" % (lvl, x, kind))
        for d in sorted(chosen(agg, parent, depth, gib)):
            a = agg[d]
            print("ROW\t%d\t%d\t%d\t%s\t%s\t%s" % (a[4], a[0], a[1], utc(a[2]), a[3], d))
            rows += 1
        sys.stdout.flush()
    for p, m in errs:
        print("ERR\t%s\t%s" % (p, m))
    print("END\t%d\t%d\t%.0f" % (rows, len(errs), time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
