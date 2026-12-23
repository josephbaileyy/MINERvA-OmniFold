#!/usr/bin/env python3
"""Check the event file that connect_events139.sh brought home, and give it its name (copyhome-20261222; stdlib only).

    python3 -I -B unpack_events139.py <OUT>/s.out <new directory>

s.out must be the 139.57 MeV event file at its pinned sha256. It is hashed and never opened as an archive: it also holds the data events. The new
directory gets of_inputs_5d_v2.npz as a second name (a hard link) of the same bytes, so the disk holds them once. Both names are made read-only.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import os
import sys
from pathlib import Path

SHA = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
MAX = 6_000_000_000
NAME = "of_inputs_5d_v2.npz"


def main(argv):
    if len(argv) != 2:
        print("STOP usage: unpack_events139.py <s.out> <new directory>")
        return 2
    src, new = map(Path, argv)
    if src.is_symlink() or not src.is_file() or not 0 < src.stat().st_size <= MAX:
        print(f"STOP {src} is not a regular file of 1 to {MAX} bytes")
        return 2
    if new.exists() or new.is_symlink():
        print(f"STOP {new} exists")
        return 2
    h = hashlib.sha256()
    with open(src, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    if h.hexdigest() != SHA:
        print(f"STOP {src} has sha256 {h.hexdigest()}, not {SHA}")
        return 2
    new.mkdir(mode=0o755)
    os.link(src, new / NAME)
    os.chmod(src, 0o444)
    print(f"PASS {new / NAME} {src.stat().st_size} bytes sha256 {SHA}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
