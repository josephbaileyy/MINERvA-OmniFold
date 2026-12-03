"""IBUCOV-F, read-only: the state of ONE path, run on a NERSC login node as `python3 -I -B - PATH` with this file on
stdin. Prints exactly one line:
  ABSENT
  LINK
  OTHER <octal mode>
  REGULAR <size> <mtime_ns> <ino> <sha256> atime_same=<True|False>
REGULAR reads the file through O_RDONLY|O_NOATIME|O_NOFOLLOW, hashing it, with an lstat before and after. It writes
nothing and lists nothing. Exit 0 with a state line; 9 if O_NOATIME is unavailable or the file changed during the read.
"""
import hashlib
import os
import stat
import sys


def main(p):
    try:
        s = os.lstat(p)
    except FileNotFoundError:
        print("ABSENT")
        return 0
    if stat.S_ISLNK(s.st_mode):
        print("LINK")
        return 0
    if not stat.S_ISREG(s.st_mode):
        print("OTHER %o" % s.st_mode)
        return 0
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        print("REFUSED: O_NOATIME is not available on this host", file=sys.stderr)
        return 9
    fd = os.open(p, os.O_RDONLY | na | os.O_NOFOLLOW)
    h, n = hashlib.sha256(), 0
    try:
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            h.update(b)
            n += len(b)
    finally:
        os.close(fd)
    a = os.lstat(p)
    if (a.st_ino, a.st_size, a.st_mtime_ns) != (s.st_ino, s.st_size, s.st_mtime_ns) or n != a.st_size:
        print("REFUSED: %s changed while it was read" % p, file=sys.stderr)
        return 9
    print("REGULAR %d %d %d %s atime_same=%s" % (a.st_size, a.st_mtime_ns, a.st_ino, h.hexdigest(),
                                                a.st_atime_ns == s.st_atime_ns))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("REFUSED: usage: jobfile_state.py PATH", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
