#!/usr/bin/env python3
"""Unpack the fetched results of both tests (sec44-20261230) inside the closed folder. It prints names and no number.

    python3 -B unpack139.py FETCH SERR      FETCH: fetch-<UTC>, the folder with s.out in the closed folder; SERR: the same fetch's s.err

The tar's result files must give the list of sums and names whose sha256 the fetch wrote into s.err (LIST). They go into <closed>/FETCH/unpacked/, a new folder,
with the logs. Of a job that failed there are logs only. Nothing is overwritten or deleted, and no array and no number is opened.
Exit: 0, or 1 with the reason.
"""
import hashlib
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

CLOSED = Path("/home/agent/ibu-chi-data/sec44-closed")
RES = ("nothing", "angle_minus", "angle_plus", "repeat", "momentum_minus", "momentum_plus", "both_minus", "both_plus")
EAV = ("today", "larger", "more", "first_step", "all_exact", "repeat", "ibu")
WANT = [*(f"out-eav/{n}.npz" for n in EAV), "out-eav/numbers.json", *(f"out-res/{n}.npz" for n in RES), "out-res/numbers.json"]
MAY = {*WANT, *(f"out-res/{x}" for n in RES for x in (f"{n}.log", f"check_{n}.json", f"check_{n}.log")), *(f"out-eav/{n}.log" for n in (*EAV, "lane1", "lane2", "lane3", "lane4"))}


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
    want = re.findall(r"(?m)^LIST sha256=([0-9a-f]{64})$", Path(serr).read_text())
    need(len(want) == 1, "the fetch's log does not hold one LIST line")
    got = {}
    with os.fdopen(os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW), "rb") as fh, tarfile.open(fileobj=fh, mode="r:") as tar:
        for m in tar:
            if m.isdir() and m.name in ("out-eav", "out-res", "logs"):
                continue
            need(m.isreg() and m.name not in got and (m.name in MAY or re.fullmatch(r"logs/job-[0-9]+\.(out|err)", m.name)), f"the tar holds {m.name!r}")
            got[m.name] = tar.extractfile(m).read()
    rows = "".join(f"{hashlib.sha256(got[n]).hexdigest()}  {n}\n" for n in sorted(got) if n.startswith("out-"))
    need(hashlib.sha256(rows.encode()).hexdigest() == want[0], "the result files are not those that the fetch listed")
    to = root / name / "unpacked"
    for d in (to, to / "out-eav", to / "out-res", to / "logs"):
        d.mkdir(mode=0o700)
    for n, b in got.items():
        with os.fdopen(os.open(to / n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
            fh.write(b)
        need((to / n).read_bytes() == b, f"{n}: not the same after the copy")
    lost = [n for n in WANT if n not in got]
    print(f"{len(got)} files in {to}\nnot there: {', '.join(lost) or 'nothing'}")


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
