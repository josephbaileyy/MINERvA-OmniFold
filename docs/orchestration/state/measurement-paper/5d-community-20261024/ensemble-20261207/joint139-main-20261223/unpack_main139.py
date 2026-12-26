#!/usr/bin/env python3
"""Check the copied products of the power and calibration run, then unpack them (joint139-main-20261223; stdlib only).

    python3 -I -B unpack_main139.py <s.out> <new directory> <the list's sum, from fetch>

s.out must hold exactly the files of the list that fetch printed: the digest and name of every file in the tar, put together as fetch does, must have
that sum. A cut or changed copy doesn't. Everything is checked before anything is written. It hashes the files, opens none, and prints no content.
The new directory gets run.json and run/. For the evaluation, code/ (a clone at the frozen commit) and inputs/ go beside run/.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

OURS = re.compile(r"run\.json|run/(?!logs/|tmp/)[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*")


def digest(fh, to=None):
    h, n = hashlib.sha256(), 0
    while b := fh.read(1 << 22):
        h.update(b)
        n += len(b)
        if to:
            to.write(b)
    return h.hexdigest(), n


def main(argv):
    if len(argv) != 3 or not re.fullmatch(r"[0-9a-f]{64}", argv[2]):
        print(__doc__)
        return 2
    out, got = Path(argv[1]), {}
    try:
        if out.exists() or out.is_symlink():
            raise ValueError(f"{out} is there already")
        with tarfile.open(argv[0], "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got or not OURS.fullmatch(m.name) or ".." in m.name.split("/"):
                    raise ValueError(f"{m.name}: not a plain file of the run, or twice")
                got[m.name] = digest(t.extractfile(m))
            rows = "".join(f"{got[p][0]}  {p}\n" for p in sorted(got, key=str.encode))
            if hashlib.sha256(rows.encode()).hexdigest() != argv[2]:
                raise ValueError(f"the {len(got)} files are not the list that was fetched")
            out.mkdir(mode=0o700)
            for p in got:
                (out / p).parent.mkdir(parents=True, exist_ok=True)
                with open(out / p, "xb") as fh:
                    if digest(t.extractfile(p), fh) != got[p]:
                        raise ValueError(f"{p}: changed while unpacking")
                (out / p).chmod(0o400)
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    print(f"PASS {len(got)} files in {out}, {sum(n for _, n in got.values())} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
