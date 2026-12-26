#!/usr/bin/env python3
"""sha256sum -c without moving an access time: python3 -I -B sums139.py <folder of noatime139.py> <list of "sha256  path">. Prints names, OK or not."""
import hashlib
import os
import sys

sys.path.insert(0, sys.argv[1])
import noatime139  # noqa: E402


def main(rows) -> bool:
    ok = True
    for row in rows:
        want, path = row.split("  ", 1)
        try:
            before, h = os.stat(path), hashlib.sha256()
            with open(path, "rb") as f:
                while b := f.read(1 << 24):
                    h.update(b)
            after = os.stat(path)
            said = "OK" if h.hexdigest() == want else "NOT THE PINNED FILE"
            if [getattr(before, k) for k in ("st_atime_ns", "st_mtime_ns", "st_size", "st_ino")] != [getattr(after, k) for k in ("st_atime_ns", "st_mtime_ns", "st_size", "st_ino")]:
                said = "CHANGED WHILE IT WAS READ, or its access time moved"
        except OSError as e:
            said = f"UNREADABLE ({e.strerror})"
        print(f"{path}: {said}", flush=True)
        ok &= said == "OK"
    return ok


if __name__ == "__main__":
    noatime139.install()
    with open(sys.argv[2]) as f:
        rows = f.read().splitlines()
    sys.exit(0 if rows and main(rows) else 1)
