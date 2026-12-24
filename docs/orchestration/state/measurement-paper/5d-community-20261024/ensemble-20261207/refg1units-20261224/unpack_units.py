#!/usr/bin/env python3
"""Unpack the fetched IBU units of REF-G1-139 inside their closed folder (refg1units-20261224).

    python3 -B unpack_units.py FETCH SERR [FETCH SERR]      FETCH: fetch-<UTC>, the folder with s.out in the closed folder; SERR: the same fetch's s.err

s.out must be the tar whose sha256 the fetch wrote into s.err (LIST). Its files go into <closed>/FETCH/units, a new folder, which is the --run folder of
ref_g1_139_read.py. If a second job made the units that the first one had not, both fetches are named, and the units of both go into the last one's folder.
Only plain files units/<name>.npz and units/<name>.done are taken, each name once. It prints how many units there are, opens no array and shows no value.
Exit: 0, or 1 with the reason."""
import hashlib
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

CLOSED = Path("/home/agent/ibu-chi-data/refg1u-closed")


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def folder(p):
    st = os.lstat(p)
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, f"{p} is not a plain folder of ours with mode 700")


def read(root, name, serr, got):
    """One fetch's files into ``got``."""
    need(re.fullmatch(r"fetch-[0-9]{8}T[0-9]{6}Z", name), f"{name!r} is not a fetch folder's name")
    folder(root / name)
    want = re.findall(r"(?m)^LIST sha256=([0-9a-f]{64})$", Path(serr).read_text())
    need(len(want) == 1, "the fetch's log does not hold one LIST line")
    with os.fdopen(os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW), "rb") as fh:
        need(hashlib.file_digest(fh, "sha256").hexdigest() == want[0], "s.out is not the tar that the fetch sent")
        fh.seek(0)
        with tarfile.open(fileobj=fh, mode="r:") as tar:
            for m in tar:
                need(m.isreg() and m.name not in got and re.fullmatch(r"units/[A-Za-z0-9_]+\.(npz|done)", m.name), f"the tar holds {m.name!r}")
                got[m.name] = tar.extractfile(m).read()


def unpack(root, *fetches):
    folder(root)
    got, name = {}, fetches[-2]
    for k in range(0, len(fetches), 2):
        read(root, fetches[k], fetches[k + 1], got)
    stems = {n.rsplit(".", 1)[0] for n in got}
    need(got and len(got) == 2 * len(stems), "a unit lacks its product or its marker")
    (root / name / "units").mkdir(mode=0o700)
    for n, b in got.items():
        with os.fdopen(os.open(root / name / n, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
            fh.write(b)
    print(f"{len(stems)} units in {root / name / 'units'}")


def main(argv, root=CLOSED):
    if len(argv) not in (2, 4):
        print(__doc__)
        return 2
    try:
        unpack(root, *argv)
    except (Refused, OSError, tarfile.TarError) as e:
        print(f"REFUSED: {e}")
        return 1
    except ValueError:                                                           # its own text could show a byte of the file
        print("REFUSED: a file is not what it should be; is SERR the fetch's s.err?")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
