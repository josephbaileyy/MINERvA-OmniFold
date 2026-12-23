#!/usr/bin/env python3
"""Do two background files hold the same events? This prints what is needed to compare them, and no value.

    python3 -I -B bkg_look.py <absolute path of the .npz> <its recorded sha256>

Prints the file's sha256, then shape, dtype, memory order and sha256 of the arrays bkg_reco and bkg_w. The sha256 of an array is that of its bytes
behind the .npy header. A last line has the number of rows and one sha256 more: each row of bkg_reco joined with its weight, the joined rows sorted by their
bytes. If the arrays differ and this one is the same, both files hold the same events in another order.
The same program runs at NERSC (connect_bkg_look.sh sends it on stdin) and here. It needs only Python's standard library (3.6 or later).

It opens one file, once, read only, with O_NOATIME: jobs of the coverage test watch this file's access time. If that is refused, it stops and never reads in
the ordinary way. It writes nothing. Exit 0: both arrays are described. 3: STOP, with the reason; the file's sha256 is printed first if it could be read.
"""
import ast
import hashlib
import io
import os
import re
import stat
import struct
import sys
import zipfile

ARRAYS = ("bkg_reco", "bkg_w")
LIMIT = 200000000            # bytes; the copy at home has 16,017,201


def stop(why):
    print("STOP " + why)
    sys.exit(3)


def read(path):
    """The file's bytes. One open; the same descriptor is looked at before and after."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    except OSError as e:
        stop("cannot open the file with O_NOATIME: " + e.strerror)
    a = os.fstat(fd)
    if not stat.S_ISREG(a.st_mode) or a.st_size > LIMIT:
        stop("not a regular file of at most %d bytes" % LIMIT)
    parts, n = [], 0
    while n <= LIMIT:
        part = os.read(fd, 1 << 22)
        if not part:
            break
        parts.append(part)
        n += len(part)
    b = os.fstat(fd)
    moved = [k for k in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_size") if getattr(a, k) != getattr(b, k)]
    print("during the read: access, modification and change time and size " + ("CHANGED: " + " ".join(moved) if moved else "unchanged"))
    if moved or n != a.st_size:
        stop("the file or its times changed while it was read")
    return b"".join(parts)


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


def joined(reco, w):
    """What the last line says: the rows of both arrays joined and sorted by their bytes, so their order in the file doesn't matter."""
    n = reco[0][0] if reco[0] else 0
    if not n or w[0] != (n,) or reco[2] != "C":
        return "not computed: the arrays aren't n rows (order C) and n weights"
    a, b = len(reco[3]) // n, len(w[3]) // n
    rows = sorted(reco[3][i * a:(i + 1) * a] + w[3][i * b:(i + 1) * b] for i in range(n))
    return "rows=%d sha256=%s" % (n, hashlib.sha256(b"".join(rows)).hexdigest())


def main(argv):
    if len(argv) != 2 or not argv[0].startswith("/") or not re.match(r"[0-9a-f]{64}\Z", argv[1]):
        stop("usage: <absolute path> <sha256>")
    raw = read(argv[0])
    got = hashlib.sha256(raw).hexdigest()
    print("file sha256=%s bytes=%d" % (got, len(raw)))
    if got != argv[1]:
        stop("this is not the recorded file " + argv[1])
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            got = [describe(z.read(n + ".npy")) for n in ARRAYS]      # read() checks the zip's own CRC
    except (KeyError, ValueError, SyntaxError, struct.error, zipfile.BadZipFile) as e:
        stop("%s: %s" % (type(e).__name__, e))
    for name, (shape, dtype, order, data) in zip(ARRAYS, got):
        print("array %s shape=%s dtype=%s order=%s sha256=%s" % (name, shape, dtype, order, hashlib.sha256(data).hexdigest()))
    print("joined and sorted: " + joined(*got))
    print("DONE")


if __name__ == "__main__":
    main(sys.argv[1:])
