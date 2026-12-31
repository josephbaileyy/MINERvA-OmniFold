#!/usr/bin/env python3
"""Send one file home: the per-event weights of version 2's central value in pT and p-parallel alone. Read only.

    python3 -I -B send_weights.py <absolute path> <its recorded size> <its recorded sha256>

connect_weights_home.sh sends this program to NERSC on stdin. It needs only Python's standard library (3.6 or later). The file is opened once, with O_NOATIME, and read
whole; if that is refused, or if its size or its sha256 isn't the recorded one, the program stops and sends nothing of it. It prints

    file <path> bytes=<n> sha256=<sum> lines=<k>
    <k lines of base64, PIECE bytes each, the last one shorter>
    DONE

It lists no folder and writes nothing. Exit 0: the file was sent. 3: STOP, with the reason."""
import base64
import hashlib
import os
import re
import stat
import sys

LIMIT = 200000000            # bytes; the file has 131,399,588
PIECE = 3 << 20              # a multiple of 3, so that only the last line can end with "="


def stop(why):
    print("STOP " + why)
    sys.exit(3)


def whole(path, size, want):
    """The file's bytes, checked."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    except OSError as e:
        stop("cannot open %s with O_NOATIME: %s" % (path, e.strerror))
    a = os.fstat(fd)
    if not stat.S_ISREG(a.st_mode) or a.st_size != size or size > LIMIT:
        stop("%s is not a regular file of %d bytes, at most %d" % (path, size, LIMIT))
    with os.fdopen(fd, "rb") as f:
        raw = f.read(size + 1)
        b = os.fstat(f.fileno())
    if any(getattr(a, k) != getattr(b, k) for k in ("st_mtime_ns", "st_ctime_ns", "st_size")):
        stop("%s changed while it was read" % path)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != want:
        stop("%s has other contents than recorded: %d bytes, sha256 %s" % (path, len(raw), hashlib.sha256(raw).hexdigest()))
    return raw


def main(argv):
    if len(argv) != 3 or not argv[0].startswith("/") or not re.match(r"[1-9][0-9]*\Z", argv[1]) or not re.match(r"[0-9a-f]{64}\Z", argv[2]):
        stop("usage: <absolute path> <bytes> <sha256>")
    raw = whole(argv[0], int(argv[1]), argv[2])
    print("file %s bytes=%d sha256=%s lines=%d" % (argv[0], len(raw), argv[2], (len(raw) + PIECE - 1) // PIECE))
    for i in range(0, len(raw), PIECE):
        print(base64.b64encode(raw[i:i + PIECE]).decode())
    print("DONE")


if __name__ == "__main__":
    main(sys.argv[1:])
