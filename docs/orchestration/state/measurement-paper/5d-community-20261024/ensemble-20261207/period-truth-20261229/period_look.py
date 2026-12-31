#!/usr/bin/env python3
"""The simulated true counts of the three run periods, with what turns them into a cross section: a read-only look at three files.

    python3 -I -B period_look.py <absolute path of an .npz> <its recorded sha256> [<path> <sha256> ...]

For each file it prints the sha256 of the file, and then, for the seven small arrays in ARRAYS, shape, type, the sha256 of the numbers and the whole .npy
member in base64, so that read_look.py can write the same bytes at home. It calculates nothing and never reads the arrays with one row per event.
connect_period_look.sh sends it to NERSC on stdin. It needs only Python's standard library (3.6 or later).

Each file is opened once, read only, with O_NOATIME. If that is refused, the program stops and doesn't read in the ordinary way. It writes nothing.
Exit 0: every file is described. 3: STOP, with the reason.
"""
import ast
import base64
import hashlib
import os
import re
import stat
import struct
import sys
import zipfile

ARRAYS = ("denom_nd", "edges_0", "edges_1", "nedges", "flux", "data_pot", "n_nucleons")
LIMIT = 1000000000           # bytes of a file; the largest has 471,830,794
SMALL = 20000                # bytes of an array's .npy; the largest should have about 2,000


def stop(why):
    print("STOP " + why)
    sys.exit(3)


def describe(npy):
    """(shape, dtype, order, the array's bytes) of one .npy file; ValueError if it isn't a plain array of numbers."""
    if npy[:6] != b"\x93NUMPY" or npy[6] not in (1, 2, 3):
        raise ValueError("no .npy header")
    fmt, start = ("<H", 10) if npy[6] == 1 else ("<I", 12)
    end = start + struct.unpack(fmt, npy[8:start])[0]
    head = ast.literal_eval(npy[start:end].decode("utf-8" if npy[6] == 3 else "latin1").strip())
    shape, dtype, fortran = head["shape"], head["descr"], head["fortran_order"]
    m = re.match(r"[<>|=][biufc]([0-9]+)\Z", dtype) if isinstance(dtype, str) else None
    if not m:
        raise ValueError("not a plain array of numbers")
    size = int(m.group(1))
    for n in shape:
        size *= n
    if size != len(npy) - end:
        raise ValueError("%d bytes of data, the header says %d" % (len(npy) - end, size))
    return shape, dtype, "F" if fortran else "C", npy[end:]


def look(path, want):
    """The lines for one file. The same descriptor is looked at before and after."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    except OSError as e:
        stop("cannot open %s with O_NOATIME: %s" % (path, e.strerror))
    a = os.fstat(fd)
    if not stat.S_ISREG(a.st_mode) or a.st_size > LIMIT:
        stop("%s is not a regular file of at most %d bytes" % (path, LIMIT))
    lines, whole = [], hashlib.sha256()
    with os.fdopen(fd, "rb") as f:
        for part in iter(lambda: f.read(1 << 22), b""):
            whole.update(part)
        if whole.hexdigest() != want:
            stop("%s has sha256 %s, not the recorded %s" % (path, whole.hexdigest(), want))
        try:
            with zipfile.ZipFile(f) as z:
                for name in ARRAYS:
                    if z.getinfo(name + ".npy").file_size > SMALL:
                        raise ValueError("%s has more than %d bytes" % (name, SMALL))
                    npy = z.read(name + ".npy")                               # this checks the zip's own CRC
                    shape, dtype, order, data = describe(npy)
                    lines.append("array %s shape=%s dtype=%s order=%s sha256=%s npy=%s" % (
                        name, "x".join(map(str, shape)) or "-", dtype, order, hashlib.sha256(data).hexdigest(), base64.b64encode(npy).decode()))
        except (KeyError, ValueError, SyntaxError, struct.error, zipfile.BadZipFile) as e:
            stop("%s: %s: %s" % (path, type(e).__name__, e))
        b = os.fstat(f.fileno())
    moved = [k for k in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_size") if getattr(a, k) != getattr(b, k)]
    if moved:
        stop("%s changed while it was read: %s" % (path, " ".join(moved)))
    return ["file %s sha256=%s bytes=%d" % (path, want, a.st_size)] + lines


def main(argv):
    if not argv or len(argv) % 2 or not all(p.startswith("/") for p in argv[::2]) or not all(re.match(r"[0-9a-f]{64}\Z", s) for s in argv[1::2]):
        stop("usage: <absolute path> <sha256> [<path> <sha256> ...]")
    for path, want in zip(argv[::2], argv[1::2]):
        print("\n".join(look(path, want)))
    print("DONE files=%d" % (len(argv) // 2))


if __name__ == "__main__":
    main(sys.argv[1:])
