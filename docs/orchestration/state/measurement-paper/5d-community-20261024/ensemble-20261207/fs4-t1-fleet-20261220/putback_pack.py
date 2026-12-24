#!/usr/bin/env python3
"""The tar putback_t1.sh reads: the committed copy receipt COPY.tsv, then the 121 at-risk files copied home, in its order.

    python3 -I -B putback_pack.py <the copy's folder at home> <repo root>

Every file must be a regular file at the receipt's size and sha256; otherwise every bad one is named and nothing is
written (exit 1). connect_fs4_t1.sh appends the tar to putback_t1.sh's verified snapshot.
"""
import hashlib
import io
import sys
import tarfile
from pathlib import Path

RECEIPT = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
           "t1-atrisk-copy-20261222/receipts/files-20261222/COPY.tsv")


def main(home: Path, repo: Path) -> int:
    receipt = (repo / RECEIPT).read_bytes()
    members, bad = [("COPY.tsv", receipt)], []
    for line in receipt.decode().splitlines()[1:]:
        _, want, size, _, _, rel = line.split("\t")
        p = home / rel
        b = p.read_bytes() if p.is_file() and not p.is_symlink() else None
        if b is None or len(b) != int(size) or hashlib.sha256(b).hexdigest() != want:
            bad.append(rel)
        else:
            members.append((rel, b))
    if bad or len(members) == 1:
        print(f"putback_pack: {len(bad)} file(s) at home are missing or not the receipt's: {' '.join(bad)}", file=sys.stderr)
        return 1
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for name, b in members:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(b), 0o640
            t.addfile(info, io.BytesIO(b))
    sys.stdout.buffer.write(out.getvalue())
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: putback_pack.py <home folder> <repo root>")
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
