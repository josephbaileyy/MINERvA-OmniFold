#!/usr/bin/env python3
"""Put the four files that LL5D-139's clipping check reads at home into the closed folder:

    python3 -B closed139.py v2            version 2's s1_assembly.npz and cresp.npz, copied from where pins139.json names them
    python3 -B closed139.py clip FETCH    the clip file that a gate sealed, out of the tar in the folder FETCH (fetch-<UTC>, put there by connect_closed139.sh)

    v2/s1/s1_assembly.npz, v2/cresp.npz, clip/gate-g18.clipprep.npz, clip/gate-ar23.clipprep.npz      (the check's --staged is v2/)

Each file is compared with its sha256 in pins139.json or world139.json before it is written and after, read back; version 2's own files are compared once
more at the end. Nothing is overwritten or deleted, and no array is opened. It prints names and sha256 only.
The closed folder must be there already, ours and with mode 700: it goes on both closed lists first (the director, 2026-12-23).
Exit: 0, or 1 with the reason. After a refusal, look at what is there before anything is run again.
"""
import hashlib
import json
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[7]
CLOSED = Path("/home/agent/ibu-chi-data/ll5d139-closed")
C = REPO / "nd-unfolding/ensemble/ll5d139"
V2 = {"assembly": "v2/s1/s1_assembly.npz", "cresp": "v2/cresp.npz"}


class Refused(Exception):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Refused(why)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def plain(p: Path) -> bytes:
    """A plain file's bytes; a link is refused."""
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh:
        need(stat.S_ISREG(os.fstat(fh.fileno()).st_mode), f"{p} is not a plain file")
        return fh.read()


def folder(p: Path) -> None:
    st = os.lstat(p)
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, f"{p} is not a plain folder of ours with mode 700")


def put(b: bytes, want: str, to: Path, root: Path) -> None:
    """``b``, already at its sha256 ``want``, into the new file ``to``, and read back."""
    need(sha(b) == want, f"{to.name}: not at its sha256 before the copy")
    for d in reversed([x for x in to.parents if root in x.parents]):
        if not d.exists():
            d.mkdir(mode=0o700)
        folder(d)
    with os.fdopen(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
        fh.write(b)
        fh.flush()
        os.fsync(fh.fileno())
    need(sha(plain(to)) == want, f"{to}: not at its sha256 after the copy")
    print(f"{want}  {to}")


def v2(root: Path, pins: dict) -> None:
    folder(root)
    got = {k: plain(Path(pins[k]["path"])) for k in V2}
    need(all(sha(got[k]) == pins[k]["sha256"] for k in V2), "one of version 2's two files is not at its sha256")
    need(not any(os.path.lexists(root / x) for x in V2.values()), "one of the two copies is there already")
    for k, x in V2.items():
        put(got[k], pins[k]["sha256"], root / x, root)
    need(all(sha(plain(Path(pins[k]["path"]))) == pins[k]["sha256"] for k in V2), "one of version 2's own files changed meanwhile")


def clip(root: Path, name: str, world: dict) -> None:
    folder(root)
    need(re.fullmatch(r"fetch-[0-9]{8}T[0-9]{6}Z", name), f"{name!r} is not a fetch folder's name")
    folder(root / name)
    fd = os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as fh, tarfile.open(fileobj=fh, mode="r:") as tar:
        hits = [(t, m) for m in tar for t in ("g18", "ar23") if m.name == f"step/gate-{t}/gate-{t}.clipprep.npz"]
        need(len(hits) == 1 and hits[0][1].isreg(), "the tar does not hold one gate's clip file")
        t, m = hits[0]
        want = world["clip_prep"][t]
        need(Path(want["path"]).name == Path(m.name).name, f"{t}: world139.json names another file")
        put(tar.extractfile(m).read(), want["sha256"], root / f"clip/gate-{t}.clipprep.npz", root)


def main(argv: list[str], root: Path = CLOSED) -> int:
    if argv != ["v2"] and not (len(argv) == 2 and argv[0] == "clip"):
        print(__doc__)
        return 2
    try:
        if argv[0] == "v2":
            v2(root, json.loads((C / "pins139.json").read_text())["pins"])
        else:
            clip(root, argv[1], json.loads((C / "world139.json").read_text()))
    except (Refused, OSError, tarfile.TarError) as exc:
        print(f"REFUSED: {exc}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
