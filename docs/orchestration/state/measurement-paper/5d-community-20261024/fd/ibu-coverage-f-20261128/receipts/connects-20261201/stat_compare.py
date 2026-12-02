"""Compare a fresh IBUCOV-F purge stat.tsv with the 11-29 one: kind, size, mtime_ns, ino per path.

usage: python3 -I stat_compare.py OLD_STAT NEW_STAT
Prints one line per path (SAME / DIFF with the changed fields) and a summary. Exit 0 only if every path is in both
files exactly once and kind, size, mtime_ns and ino are all identical; 1 otherwise. atime is reported, never judged.
"""
import sys


def load(p):
    rows = {}
    for ln in open(p, encoding="utf-8").read().splitlines():
        if not ln.strip():
            continue
        f = ln.split("\t")
        if len(f) != 6:
            sys.exit(f"BAD ROW in {p}: {ln!r}")
        if f[0] in rows:
            sys.exit(f"DUPLICATE path in {p}: {f[0]}")
        rows[f[0]] = dict(zip(("kind", "size", "mtime_ns", "atime_ns", "ino"), f[1:]))
    return rows


def main(old_p, new_p):
    old, new = load(old_p), load(new_p)
    bad = 0
    for p in sorted(set(old) | set(new)):
        if p not in old or p not in new:
            print(f"ONLY-IN-{'NEW' if p in new else 'OLD'} {p}")
            bad += 1
            continue
        diff = [k for k in ("kind", "size", "mtime_ns", "ino") if old[p][k] != new[p][k]]
        at = "atime same" if old[p]["atime_ns"] == new[p]["atime_ns"] else f"atime {old[p]['atime_ns']} -> {new[p]['atime_ns']}"
        if diff:
            bad += 1
            print(f"DIFF {p} " + " ".join(f"{k}:{old[p][k]}->{new[p][k]}" for k in diff) + f" ({at})")
        else:
            print(f"SAME {p} ({at})")
    print(f"paths old={len(old)} new={len(new)} differing={bad}")
    return 0 if bad == 0 and len(old) == len(new) == 19 else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
