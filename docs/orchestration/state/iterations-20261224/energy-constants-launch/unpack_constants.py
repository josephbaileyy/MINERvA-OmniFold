#!/usr/bin/env python3
"""Unpack the fetched files of the energy-constants job inside the closed folder. It hashes and copies bytes, and prints names, sizes and sums only.

    python3 -B unpack_constants.py FETCH SERR      FETCH: fetch-<UTC>, the folder with s.out in the closed folder; SERR: the same fetch's s.err

The tar must hold exactly the files that the fetch printed in SERR, each at its size and sum. They go into <closed>/FETCH/unpacked/, a new folder.
Nothing is overwritten or deleted. Exit: 0, or 1 with the reason.
"""
import hashlib
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

CLOSED = Path("/home/agent/ibu-chi-data/energy-constants-closed")
NAMES = {"SHA256SUMS", "config.json", "logs/python.txt", "logs/rc", "logs/run.log", "logs/time.txt", "out/q0-table.json", "out/result.json"}


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def folder(p):
    st = os.lstat(p)
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, f"{p} is not a plain folder of ours with mode 700")


def unpack(root, name, serr):
    need(re.fullmatch(r"fetch-[0-9]{8}T[0-9]{6}Z", name), f"{name!r} is not a fetch folder's name")
    folder(root)
    folder(root / name)
    log = Path(serr).read_text()
    want = {n: (h, int(b)) for n, h, b in re.findall(r"(?m)^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)$", log)}
    need(want and all(n in NAMES or re.fullmatch(r"slurm-\d+\.(out|err)", n) for n in want), "the fetch's log does not list the job's files")
    need(len(re.findall(r"(?m)^== FILE ", log)) == len(want) and re.search(rf"(?m)^SENT {len(want)} of 10 files$", log), "the fetch's log is not that of a finished fetch")
    got = {}
    with os.fdopen(os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW), "rb") as fh, tarfile.open(fileobj=fh, mode="r:") as tar:
        for m in tar:
            need(m.isreg() and m.name not in got, "the tar holds a file twice, or not a plain file")
            got[m.name] = tar.extractfile(m).read()
    need(set(got) == set(want), "the tar does not hold exactly the files that the log names")
    for n, b in got.items():
        need((hashlib.sha256(b).hexdigest(), len(b)) == want[n], f"{n} is not at its sum")
    to = root / name / "unpacked"
    for d in (to, *sorted({(to / n).parent for n in got} - {to})):
        d.mkdir(mode=0o700)
    for n, b in sorted(got.items()):
        with os.fdopen(os.open(to / n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
            fh.write(b)
        need((to / n).read_bytes() == b, f"{n}: not the same after the copy")
        print(f"{want[n][0]}  {len(b)}  {n}")
    print(f"{len(got)} files in {to}")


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
