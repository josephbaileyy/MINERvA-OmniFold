#!/usr/bin/env python3
"""Check the copied products of truew139, then unpack them beside the copy (stdlib only; it opens no product).

    python3 -I -B unpack_truew.py <OUT, the folder that connect_truew139.sh made for results> <PW name> <three sha256: products-first, -tilt, -splits>

The last four are the results step's own arguments. OUT/s.err is NERSC's log, with one line "OK <sha256> <bytes> <path>" for each file; OUT/s.out is the tar.
The tar must hold exactly the files of that log, each a plain file, once, with the same size and sha256, and after them only its closing zeros.
The three lists must have the pinned digests, and each product the digest that they give it. Everything is checked before anything is written. Then it writes OUT/files/<PW name>/..., read-only, and checks each file again
from the disk. It shows no content. Exit 0 with a PASS line, or 2 with STOP; a second start stops, because OUT/files is there. Derived from
missed-event-20261222/copy-home/unpack_met.py."""
import hashlib
import re
import sys
import tarfile
from pathlib import Path

JOBS = ("first", "tilt", "splits")
N = 39  # 36 products and three lists


def digest(fh, to=None):
    h, n = hashlib.sha256(), 0
    while b := fh.read(1 << 22):
        h.update(b)
        n += len(b)
        if to:
            to.write(b)
    return h.hexdigest(), n


def sent(out, pw, *lists):
    """{path in the tar: (sha256, bytes)}, from NERSC's log of a copy that ended well."""
    log = (out / "s.err").read_text().splitlines()
    if (out / "s-rc.txt").read_text() != "0\n" or not log or not re.fullmatch(rf"end=\S+ files={N} rc=0", log[-1]):
        raise ValueError("the copy did not end well")
    rows = [re.fullmatch(r"OK ([0-9a-f]{64}) (\d+) ((?:run/runs/|products-)[A-Za-z0-9_/.-]+)", ln) for ln in log if ln.startswith("OK ")]
    if not all(rows) or any(".." in m[3] for m in rows):
        raise ValueError("a bad line in s.err")
    want = {f"{pw}/{m[3]}": (m[1], int(m[2])) for m in rows}
    if not len(want) == len(rows) == N:
        raise ValueError(f"s.err lists {len(rows)} files, not {N} different ones")
    for job, sha in zip(JOBS, lists, strict=True):
        if want.get(f"{pw}/products-{job}.sha256", ("",))[0] != sha:
            raise ValueError(f"the {job} job's list is not the pinned one")
    return want


def main(argv):
    if len(argv) != 5 or not re.fullmatch(r"truew139-\d{8}T\d{6}Z", argv[1]) or not all(re.fullmatch(r"[0-9a-f]{64}", x) for x in argv[2:]):
        print(__doc__)
        return 2
    out, pw = Path(argv[0]), argv[1]
    new = out / "files"
    try:
        want, got = sent(out, pw, *argv[2:]), {}
        with tarfile.open(out / "s.out", "r:") as t:
            end = 0
            for m in t:
                if not m.isreg() or m.name in got:
                    raise ValueError(f"{m.name}: not a plain file, or twice")
                got[m.name] = digest(t.extractfile(m))
                end = m.offset_data + (m.size + 511) // 512 * 512
            if set(got) != set(want):
                raise ValueError(f"the tar does not hold the listed files: {sorted(set(got) ^ set(want))[:5]}")
            for p in want:
                if got[p] != want[p]:
                    raise ValueError(f"{p}: not the bytes that were read at NERSC")
            listed = [ln.split("  ") for job in JOBS for ln in t.extractfile(f"{pw}/products-{job}.sha256").read().decode().splitlines()]
            if {f"{pw}/{name}": sha for sha, name in listed} != {p: s for p, (s, _) in want.items() if p.endswith(".npz")}:
                raise ValueError("a product is not the one that its job listed")
            with open(out / "s.out", "rb") as fh:
                fh.seek(end)
                rest = fh.read(1 << 20)  # two zero blocks of 512, then zeros up to a multiple of 10,240 in all
            if not 1024 <= len(rest) < 1024 + 10240 or rest.strip(b"\0"):
                raise ValueError("the tar does not end as it should")
            new.mkdir(mode=0o700)
            for p in want:
                f = new / p
                f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with open(f, "xb") as fh:
                    digest(t.extractfile(p), fh)
                f.chmod(0o400)
                with open(f, "rb") as fh:
                    if digest(fh) != want[p]:
                        raise ValueError(f"{p}: changed while unpacking")
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"STOP {e}")
        return 2
    with open(out / "s.out", "rb") as fh:
        print(f"PASS {len(want)} files, {sum(n for _, n in want.values())} bytes, the same sha256 at both ends, in {new}; tar sha256 {digest(fh)[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
