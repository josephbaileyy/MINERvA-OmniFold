#!/usr/bin/env python3
"""Unpack a fetch of binned IBU's coverage test inside its closed folder (cover139-20261231).

    python3 -I -B unpack_cover139.py FETCH SERR      FETCH: fetch-<UTC>, the folder with s.out in the closed folder; SERR: the same fetch's s.err

The archives in s.out must have the sha256 that the fetch wrote into s.err (LIST). The trial's files and the main job's go into one folder, <closed>/products, which is R of
ibu_cover139_read.py; a name may come once only. nodes.json keeps on which node each file was made, and refuses a repeat from the node of its first run.
It prints how many files there are, opens no array and shows no value. Exit: 0, or 1 with the reason."""
import hashlib
import io
import json
import os
import re
import stat
import sys
import tarfile
from pathlib import Path

CLOSED = Path("/home/agent/ibu-chi-data/cover139-closed")
FIRST = {"again": "main", "again-own": "own"}
NAME = re.compile(r"(main|own|again|again-own|control|shifted)/[A-Za-z0-9_]+\.npz")


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def folder(p):
    st = os.lstat(p)
    need(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, f"{p} is not a plain folder of ours with mode 700")


def write(p, raw):
    with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as fh:
        fh.write(raw)


def archive(raw, k):
    """One part's files, checked against its own list, and its node."""
    got = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
        for m in t:
            need(m.isreg() and m.name not in got and (NAME.fullmatch(m.name) or m.name in (f"part-{k}.tsv", f"node-{k}.txt")), f"part {k} holds {m.name!r}")
            got[m.name] = t.extractfile(m).read()
    node, rows = got.pop(f"node-{k}.txt").decode().strip(), [x.split("\t") for x in got.pop(f"part-{k}.tsv").decode().splitlines()]
    need(node and [(n, hashlib.sha256(b).hexdigest(), str(len(b))) for n, b in sorted(got.items())] == [tuple(r) for r in rows], f"part {k}'s files aren't the ones of its list")
    return got, node


def unpack(root, name, serr):
    need(re.fullmatch(r"fetch-[0-9]{8}T[0-9]{6}Z", name), f"{name!r} is not a fetch folder's name")
    folder(root)
    folder(root / name)
    want = dict(re.findall(r"(?m)^LIST (part-[01]\.tar) sha256=([0-9a-f]{64})$", Path(serr).read_text()))
    need(want, "the fetch's log lists no archive")
    out, files, nodes = root / "products", {}, {}
    old = json.loads((out / "nodes.json").read_text()) if out.exists() else {}
    with os.fdopen(os.open(root / name / "s.out", os.O_RDONLY | os.O_NOFOLLOW), "rb") as fh, tarfile.open(fileobj=fh, mode="r:") as t:
        for m in t:
            need(m.isreg() and m.name in want, f"s.out holds {m.name!r}")
            raw = t.extractfile(m).read()
            need(hashlib.sha256(raw).hexdigest() == want.pop(m.name), f"{m.name} is not the archive that the fetch listed")
            got, node = archive(raw, m.name[5])
            need(not set(got) & {*files, *old}, "a file comes twice")
            files |= got
            nodes |= dict.fromkeys(got, node)
    need(not want, f"s.out lacks {sorted(want)}")
    every = old | nodes
    for n, node in every.items():
        kind, _, rest = n.partition("/")
        first = f"{FIRST.get(kind, kind)}/{rest}"
        need(kind not in FIRST or first not in every or every[first] != node, f"{n} was made on the node of its first run")
    out.mkdir(mode=0o700, exist_ok=True)
    for kind in sorted({n.partition("/")[0] for n in files}):
        (out / kind).mkdir(mode=0o700, exist_ok=True)
    for n, raw in files.items():
        write(out / n, raw)
    write(out / "nodes.json.new", (json.dumps(every, indent=0, sort_keys=True) + "\n").encode())
    os.replace(out / "nodes.json.new", out / "nodes.json")
    print(f"{len(files)} files from {len(set(nodes.values()))} nodes; {len(every)} in {out}")


def main(argv, root=CLOSED):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        unpack(root, *argv)
    except (Refused, OSError, tarfile.TarError, KeyError) as e:
        print(f"REFUSED: {e}")
        return 1
    except ValueError:                                                           # its own text could show a byte of the file
        print("REFUSED: a file is not what it should be; is SERR the fetch's s.err?")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
