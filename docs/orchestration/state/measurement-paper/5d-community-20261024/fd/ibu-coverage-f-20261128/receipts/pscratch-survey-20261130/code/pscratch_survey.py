"""Read-only size survey of /pscratch/sd/j/josephrb (run on a NERSC login node, script on stdin).

One pass with os.scandir and lstat only: no file is opened, nothing is written, symlinks are never followed.
For each top-level entry, and each second-level directory, it prints the apparent size (sum of st_size), the
file count, and the newest mtime with its path. Directory reads may update directory atimes; file atimes are
not touched (no file is opened).

Output (stdout), one tab-separated row per entry, unsorted:
  ROW  depth  apparent_bytes  files  newest_mtime_utc  newest_path  path
  ERR  path  error            (an entry that could not be listed or lstat'ed; counted, never fatal)
  END  rows  errors  elapsed_s
"""
import os
import stat
import sys
import time

ROOT = "/pscratch/sd/j/josephrb"


def walk(top):
    """Return (bytes, files, newest_mtime_ns, newest_path, errors) for a tree, by lstat only."""
    size = files = 0
    newest, newest_path = -1, ""
    errs = []
    stack = [top]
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
                if stat.S_ISDIR(s.st_mode):
                    stack.append(ent.path)
                    continue
                size += s.st_size
                files += 1
                if s.st_mtime_ns > newest:
                    newest, newest_path = s.st_mtime_ns, ent.path
    return size, files, newest, newest_path, errs


def utc(ns):
    return "-" if ns < 0 else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ns // 10**9))


def main():
    t0 = time.time()
    rows = errors = 0
    top = sorted(os.scandir(ROOT), key=lambda e: e.name)
    for ent in top:
        s = ent.stat(follow_symlinks=False)
        if not stat.S_ISDIR(s.st_mode):
            print(f"ROW\t1\t{s.st_size}\t1\t{utc(s.st_mtime_ns)}\t{ent.path}\t{ent.path}")
            rows += 1
            continue
        tot = [0, 0, -1, ""]
        try:
            subs = sorted(os.scandir(ent.path), key=lambda e: e.name)
        except OSError as e:
            print(f"ERR\t{ent.path}\t{e.strerror}")
            errors += 1
            continue
        for sub in subs:
            try:
                ss = sub.stat(follow_symlinks=False)
            except OSError as e:
                print(f"ERR\t{sub.path}\t{e.strerror}")
                errors += 1
                continue
            if stat.S_ISDIR(ss.st_mode):
                b, n, nw, np_, errs = walk(sub.path)
                for p, m in errs:
                    print(f"ERR\t{p}\t{m}")
                errors += len(errs)
                print(f"ROW\t2\t{b}\t{n}\t{utc(nw)}\t{np_}\t{sub.path}")
                rows += 1
            else:
                b, n, nw, np_ = ss.st_size, 1, ss.st_mtime_ns, sub.path
            tot[0] += b
            tot[1] += n
            if nw > tot[2]:
                tot[2], tot[3] = nw, np_
        print(f"ROW\t1\t{tot[0]}\t{tot[1]}\t{utc(tot[2])}\t{tot[3]}\t{ent.path}")
        rows += 1
        sys.stdout.flush()
    print(f"END\t{rows}\t{errors}\t{time.time() - t0:.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
