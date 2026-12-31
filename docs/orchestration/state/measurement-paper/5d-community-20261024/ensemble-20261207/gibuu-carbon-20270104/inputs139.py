#!/usr/bin/env python3
"""What the job reads, checked before the first event (gibuu-carbon-20270104).

    inputs139.py pins   <PW>                      every file of INPUTS-139.sha256 has its sum; files on scratch are read with O_NOATIME
    inputs139.py copy   <GiBUU's own folder> <new folder> <new list>
                                                  a fresh copy of GiBUU's input files; names and sizes are compared, and the sums written into the list
    inputs139.py check  <folder> <list>           the copy still has these files with these sums
    inputs139.py packed <folder> <list>           which of the packed .bz2 files have been opened since copy (from their access times)

`copy` gives every file an old access time, older than its last change, so that the first reading moves it. `packed` first tries this on a file of its own;
if the node doesn't keep access times, it says so instead of guessing.   Exit: 0, 3 a check failed, 2 usage."""
import concurrent.futures
import hashlib
import os
import sys
from pathlib import Path

N_FILES, N_PACKED = 238, 12                       # GiBUU 2019's buuinput2019 (cov2d's look, 2026-12-28)
MAX_PATH = 27                                     # the length of the old short link: GiBUU cuts off long file names
OLD_ACCESS, OLD_CHANGE = 1_000_000_000, 1_100_000_000


def stop(why):
    print(f"STOP {why}", flush=True)
    raise SystemExit(3)


def digest(path, noatime=False):
    h = hashlib.sha256()
    with open(os.open(path, os.O_RDONLY | (os.O_NOATIME if noatime else 0)), "rb") as fh:
        while b := fh.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def rows(path):
    return [ln.split("  ", 1) for ln in Path(path).read_text().splitlines()]


def listing(folder):
    """{relative name: size} of every file below folder."""
    out = {}

    def fail(e):
        stop(f"cannot list {e.filename}")
    for d, _, names in os.walk(folder, followlinks=True, onerror=fail):
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, folder)] = os.stat(p).st_size
    return out


def pins(pw):
    todo = [(h, p.replace("@PW@", str(pw))) for h, p in rows(Path(pw) / "INPUTS-139.sha256")]

    def one(x):
        try:
            return digest(x[1], noatime=x[1].startswith("/pscratch/")) == x[0]
        except OSError as e:
            return str(e)
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        bad = [(p, r) for (_, p), r in zip(todo, ex.map(one, todo)) if r is not True]
    for p, r in bad:
        print("DIFFERS" if r is False else f"UNREADABLE ({r})", p)
    if bad or not todo:
        stop(f"{len(bad)} of {len(todo)} pinned inputs aren't the pinned ones")
    print(f"pinned inputs: all {len(todo)} sums agree", flush=True)


def copy(own, new, out):
    own, new = Path(own), Path(new)
    if len(str(new)) > MAX_PATH:
        stop(f"the path {new} is longer than {MAX_PATH} characters")
    want = listing(own)
    packed = sum(n.endswith(".bz2") for n in want)
    if (len(want), packed) != (N_FILES, N_PACKED):
        stop(f"GiBUU's own folder has {len(want)} files, {packed} of them .bz2, not {N_FILES} and {N_PACKED}")
    new.mkdir()
    sums = {}
    for n in sorted(want):
        raw = (own / n).read_bytes()
        (new / n).parent.mkdir(parents=True, exist_ok=True)
        with open(new / n, "xb") as fh:
            fh.write(raw)
        sums[n] = hashlib.sha256(raw).hexdigest()
    if listing(new) != want:
        stop("the copy has other names or sizes than GiBUU's own folder")
    with open(out, "x") as fh:
        fh.writelines(f"{h}  {n}\n" for n, h in sums.items())
    check(new, out)
    for n in sums:
        os.utime(new / n, (OLD_ACCESS, OLD_CHANGE))
    print(f"GiBUU's input files: {len(want)} copied from {own} to {new}, {sum(want.values())} bytes, {packed} of them .bz2; names, sizes and sums agree", flush=True)


def check(folder, out):
    want = dict(r[::-1] for r in rows(out))
    if set(listing(folder)) != set(want):
        stop("the copy of GiBUU's input files has other names")
    if bad := [n for n, h in want.items() if digest(Path(folder) / n) != h]:
        stop(f"the copy of GiBUU's input files changed: {bad[:5]}")


def packed(folder, out):
    probe = Path(f"{folder}-access")
    probe.write_text("x")
    os.utime(probe, (OLD_ACCESS, OLD_CHANGE))
    probe.read_text()
    if os.stat(probe).st_atime == OLD_ACCESS:
        print("PACKED can't be told from access times: this node doesn't keep them")
        probe.unlink()
        return
    probe.unlink()
    names = [n for _, n in rows(out)]
    opened = {n for n in names if os.stat(Path(folder) / n).st_atime != OLD_ACCESS}
    for n in names:
        if n.endswith(".bz2"):
            print("PACKED", "opened    " if n in opened else "not opened", n)
    print(f"PACKED {sum(n.endswith('.bz2') for n in opened)} of the .bz2 files and {len(opened)} of all {len(names)} input files were opened so far", flush=True)


def main(argv):
    n = {"pins": (pins, 2), "copy": (copy, 4), "check": (check, 3), "packed": (packed, 3)}
    if not argv or argv[0] not in n or len(argv) != n[argv[0]][1]:
        print(__doc__)
        return 2
    n[argv[0]][0](*argv[1:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
