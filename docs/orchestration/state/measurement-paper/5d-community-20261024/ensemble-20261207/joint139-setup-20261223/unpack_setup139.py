#!/usr/bin/env python3
"""Check the copied products of the setup runs, then unpack them (joint139-setup-20261223; stdlib only).

    python3 -I -B unpack_setup139.py <s.out> <new directory> <the list's sum, from fetch>

s.out must hold exactly the files of the list that fetch printed: the digest and name of every file in the tar, put together as fetch does, must have
that sum. A cut or changed copy doesn't. Everything is checked before anything is written. It hashes the files, opens none, and prints no content.

The half-simulation files (run/pairs/<generator>-half) go to HALF, all others to the new directory. HALF must be on Codex's closed list, and all 80 files
must be there. Before FREEZE.json is bound and the director says so, nobody opens them. Only setup139.py reads them earlier, for the shifts that
FREEZE.json names: it compares the generator with itself and prints nothing about a closure test.
Exit 0 with a PASS line, or 2 with STOP."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

HALF = "/home/agent/ibu-chi-data/joint139-half-closed"
CLOSED = "/home/agent/director-tools/hub/codex-closed.tsv"
NAMES = [f"run/pairs/{g}-half/pair_{g}_half_s{2170000 + 100 * i + k}.npz" for i, g in enumerate(("mnvtune_v1", "genie_cv", "genie_mec", "nuwro_cv", "gibuu_cv")) for k in range(16)]
OURS = re.compile(r"setup\.json|run/(?!logs/|tmp/)[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*")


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
    src, out, half, got = Path(argv[0]), Path(argv[1]), Path(HALF), {}
    try:
        if not {f"must\t{HALF}", f"if-there\t{HALF}"} & set(Path(CLOSED).read_text().splitlines()):
            raise ValueError(f"{HALF} is not on the closed list")
        for d in (out, half):
            if d.exists() or d.is_symlink():
                raise ValueError(f"{d} is there already")
        with tarfile.open(src, "r:") as t:
            for m in t:
                if not m.isreg() or m.name in got or not OURS.fullmatch(m.name) or ".." in m.name.split("/"):
                    raise ValueError(f"{m.name}: not a plain file of the run, or twice")
                got[m.name] = digest(t.extractfile(m))
            rows = "".join(f"{got[p][0]}  {p}\n" for p in sorted(got, key=str.encode))
            if hashlib.sha256(rows.encode()).hexdigest() != argv[2]:
                raise ValueError(f"the {len(got)} files are not the list that was fetched")
            gone = [p for p in NAMES if p not in got]
            if gone:
                raise ValueError(f"{len(gone)} half-simulation files are missing: {gone[0]}")
            out.mkdir(mode=0o700)
            half.mkdir(mode=0o700)
            for p in got:
                f = (half if re.match(r"run/pairs/[^/]*-half/", p) else out) / p
                f.parent.mkdir(parents=True, exist_ok=True)
                with open(f, "xb") as fh:
                    if digest(t.extractfile(p), fh) != got[p]:
                        raise ValueError(f"{p}: changed while unpacking")
                f.chmod(0o400)
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    n = sum(1 for p in got if re.match(r"run/pairs/[^/]*-half/", p))
    print(f"PASS {len(got) - n} files in {out}, {n} half-simulation files in {half}, {sum(n for _, n in got.values())} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
