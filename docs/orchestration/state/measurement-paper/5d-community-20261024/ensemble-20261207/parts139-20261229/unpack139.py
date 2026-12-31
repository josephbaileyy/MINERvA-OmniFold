#!/usr/bin/env python3
"""Unpack the fetched products of parts139 inside the closed folder. It opens no product: it hashes and copies bytes.

    python3 -B unpack139.py FETCH SERR      FETCH: fetch-<UTC>, the folder with s.out in the closed folder; SERR: the same fetch's s.err

The tar must hold products.sha256, at the sum that the fetch printed in SERR, and exactly the 321 products that tasks-139.tsv names, each at its sum in it. They go into
<closed>/FETCH/unpacked/, a new folder. Nothing is overwritten or deleted. Exit: 0, or 1 with the reason.
"""
import hashlib
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLOSED = Path("/home/agent/ibu-chi-data/parts139-closed")
LIST = "products.sha256"


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def names():
    """The 321 products, from the task list."""
    out = []
    for line in (HERE / "tasks-139.tsv").read_text().splitlines():
        a = line.split("\t")
        to = a[a.index("--out") + 1].removeprefix("@PW@/")
        if a[2] == "--rounding":
            pairs, = [x.removeprefix("--pairs=") for x in a if x.startswith("--pairs=")]
            out += [f"{to}/round_b{p.replace(':', '_j')}.npz" for p in pairs.split(",")]
            continue
        val = {k: a[a.index(k) + 1] for k in ("--bootstrap-seeds", "--out")}
        first, last = map(int, val["--bootstrap-seeds"].split(":"))
        out += [f"{val['--out'].removeprefix('@PW@/')}/boot_b{s}.npz" for s in range(first, last + 1)]
    need(len(set(out)) == len(out) == 321, "the task list does not name 321 products")
    return out


def folder(p):
    st = os.lstat(p)
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, f"{p} is not a plain folder of ours with mode 700")


def unpack(root, name, serr):
    need(re.fullmatch(r"fetch-[0-9]{8}T[0-9]{6}Z", name), f"{name!r} is not a fetch folder's name")
    folder(root)
    folder(root / name)
    want = re.findall(r"(?m)^== FILE products\.sha256 sha256=([0-9a-f]{64}) ", Path(serr).read_text())
    need(len(want) == 1, "the fetch's log does not give one sum for products.sha256")
    got = {}
    with os.fdopen(os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW), "rb") as fh, tarfile.open(fileobj=fh, mode="r:") as tar:
        for m in tar:
            need(m.isreg() and m.name not in got, f"the tar holds {m.name!r} twice, or it is not a plain file")
            got[m.name] = tar.extractfile(m).read()
    need(set(got) == {LIST, *names()}, "the tar does not hold exactly products.sha256 and the 321 products")
    need(hashlib.sha256(got[LIST]).hexdigest() == want[0], "products.sha256 is not the one that the fetch printed")
    sums = dict(ln.split("  ", 1)[::-1] for ln in got[LIST].decode().splitlines())
    need(set(sums) == set(names()), "products.sha256 does not list exactly the 321 products")
    for n, h in sums.items():
        need(hashlib.sha256(got[n]).hexdigest() == h, f"{n} is not at its sum")
    to = root / name / "unpacked"
    for d in (to, to / "out", to / "out/819000", to / "out/819200", *sorted({(to / n).parent for n in sums})):
        d.mkdir(mode=0o700)
    for n, b in got.items():
        with os.fdopen(os.open(to / n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
            fh.write(b)
        need((to / n).read_bytes() == b, f"{n}: not the same after the copy")
    print(f"321 products and {LIST} in {to}")


def main(argv, root=CLOSED):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        unpack(root, *argv)
    except (Refused, OSError, tarfile.TarError) as e:
        print(f"REFUSED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
