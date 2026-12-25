#!/usr/bin/env python3
"""Hashes the results of K1 again and writes the list of their sha256s for the public record. Names and sums only.

    python3 -I result_sums.py FOLDER OUT

FOLDER is one of the two closed folders below. Every file its SHA256SUMS names is read as bytes, hashed and compared; OUT gets the same lines
in the same order. If anything differs, nothing is written. It prints the number of files and OUT's sha256.
"""
import hashlib
import os
import re
import sys
from pathlib import Path

FOLDERS = {"/home/agent/estimators-private/c3p-dev/products": 120, "/home/agent/estimators-private/c4-dev/products": 260}
LINE = re.compile(r"([0-9a-f]{64})  (dev/[A-Za-z0-9._-]+/k1/nominal_a0_s\d{6}\.npz(?:\.loss\.json)?)")


def main(argv):
    if len(argv) != 2 or argv[0] not in FOLDERS:
        sys.exit("STOP: usage: result_sums.py FOLDER OUT, with one of the two folders")
    folder, out = Path(argv[0]), Path(argv[1]).resolve()
    if out.is_relative_to(folder.resolve()) or out.exists():
        sys.exit("STOP: OUT exists or is inside the folder")
    lines, names = [], set()
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        m = LINE.fullmatch(line)
        if not m or m[2] in names:
            sys.exit("STOP: a line of SHA256SUMS isn't as expected")
        names.add(m[2])
        f = folder / m[2]
        if not f.is_file() or f.is_symlink():
            sys.exit(f"STOP: missing: {m[2]}")
        got = hashlib.sha256(f.read_bytes()).hexdigest()
        if got != m[1]:
            sys.exit(f"STOP: another sha256: {m[2]}")
        lines.append(f"{got}  {m[2]}\n")
    if len(lines) != FOLDERS[argv[0]]:
        sys.exit("STOP: another number of files")
    text = "".join(lines).encode()
    with os.fdopen(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644), "wb") as h:
        h.write(text)
    print(len(lines), "files,", hashlib.sha256(text).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1:])
