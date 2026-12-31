#!/usr/bin/env python3
"""Unpack the tar that home_remote.sh sent, only if it holds exactly the 33 products of files.tsv at their sha256 (w-products-20270102).

    python3 -I -B unpack.py <OUT>/s.out <new folder>

Prints counts and checksums, nothing of the products. Exit 0: all 33 are in the new folder; 2: nothing usable was written.
"""
import hashlib
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PW = "wstudy-20261226T020924Z"


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, out = Path(argv[0]), Path(argv[1])
    try:
        want = {f"{PW}/products/{n}": (s, int(b)) for s, b, n in (r.split("\t") for r in (HERE / "files.tsv").read_text().splitlines())}
        got = {}
        with tarfile.open(src, "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got or m.name not in want:
                    raise ValueError(f"{m.name}: not a plain file, twice, or not in the list")
                got[m.name] = t.extractfile(m).read()
        if set(got) != set(want) or len(want) != 33:
            raise ValueError(f"{len(got)} files, not the 33 of the list")
        for n, b in got.items():
            if (hashlib.sha256(b).hexdigest(), len(b)) != want[n]:
                raise ValueError(f"{n}: not the recorded file")
        out.mkdir(mode=0o700)
        for n, b in got.items():
            with open(out / Path(n).name, "xb") as f:
                f.write(b)
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    print(f"PASS {len(got)} files, {sum(map(len, got.values()))} bytes, in {out}; tar sha256 {hashlib.sha256(src.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
