# FDBIAS Amendment A, R1 item 2: fetch closure_nuwro's ratio file, pv-ladder's prep ratios/L-5D-PV/nuwro.json, once,
# read-only, from a NERSC login node (pscratch, never CFS). Fed on stdin to
# `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -` by connect-cnf.sh.
# Python 3.6 compatible. It writes nothing on NERSC, lists nothing and searches nothing.
# - The walk is as in package (a): from "/" (or, harness only, the root given as argv[1]), every ancestor is lstat'ed on
#   its parent's fd and opened O_RDONLY|O_DIRECTORY|O_NOFOLLOW only if it is a directory. No ancestor is ever listed.
# - The target: lstat (no follow) records the GUARDED fields (atime, mtime, ctime in ns, size, ino, dev). It must be a
#   regular file of at most MAX_BYTES. It is opened O_RDONLY|O_NOFOLLOW|O_NOATIME|O_NONBLOCK, fstat'ed (still regular, the
#   same ino and dev), read whole into memory and closed. Then it is lstat'ed again. Without os.O_NOATIME it refuses
#   before opening.
# - Any change in a guarded field is a FAIL, and no data line is written. An atime change is ATIME-MOVED, an incident to
#   report to cov2d and the director. Then the sha256 of the bytes read must equal PIN, or it is MISMATCH and no data
#   line is written. Only after both checks pass are the bytes written, base64 in lines of at most 76 characters.
# - stderr goes to /dev/null first. stdout carries only the closed list, in a fixed order, and always ends `CNF END`:
#   CNF HDR v1 <python major.minor> | CNF STAT before|after <atime_ns> <mtime_ns> <ctime_ns> <size> <ino> <dev> |
#   CNF SHA <sha256> | CNF DATA <base64> | CNF VERDICT PASS - | CNF VERDICT FAIL <reason> | CNF END
import base64
import errno
import hashlib
import os
import signal
import stat
import sys

PIN = "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"   # pv-ladder/prep-SHA256SUMS:25
ANCESTORS = ("pscratch", "sd", "j", "josephrb", "pv-ladder-20261024", "prep", "ratios", "L-5D-PV")
TARGET = "nuwro.json"
MAX_BYTES = 64 * 1024 * 1024
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class Stop(Exception):
    """A verdict that ends the run: FAIL <reason>."""


class Late(Exception):
    """An operation outlived its alarm."""


def say(*words):
    sys.stdout.write("CNF " + " ".join(words) + "\n")
    sys.stdout.flush()


def timed(seconds, fn, *args, **kw):
    """fn(*args, **kw) under signal.alarm(seconds)."""
    def late(signum, frame):
        raise Late()
    old = signal.signal(signal.SIGALRM, late)
    signal.alarm(seconds)
    try:
        return fn(*args, **kw)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def close(fd):
    try:
        os.close(fd)
    except OSError:
        raise Stop("ACCESS-ERROR")


def reason_of(err, enoent):
    if err.errno == errno.ENOENT:
        return enoent
    if err.errno == errno.ELOOP:
        return "LINK"
    if err.errno == errno.ENOTDIR:
        return "NOT-DIR"
    return "ACCESS-ERROR"


def open_dir(parent, name, t):
    """Open one ancestor under parent's fd, never following a link and never listing it."""
    try:
        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISLNK(st.st_mode):
            raise Stop("LINK")
        if not stat.S_ISDIR(st.st_mode):
            raise Stop("NOT-DIR")
        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)
    except OSError as e:
        raise Stop(reason_of(e, "MISSING"))
    try:
        if not stat.S_ISDIR(timed(t, os.fstat, fd).st_mode):
            raise Stop("NOT-DIR")
    except OSError:
        close(fd)
        raise Stop("ACCESS-ERROR")
    except BaseException:
        close(fd)
        raise
    return fd


def guarded(st):
    return (st.st_atime_ns, st.st_mtime_ns, st.st_ctime_ns, st.st_size, st.st_ino, st.st_dev)


def lstat_target(parent, t):
    try:
        return timed(t, os.stat, TARGET, dir_fd=parent, follow_symlinks=False)
    except OSError as e:
        raise Stop(reason_of(e, "MISSING"))


def read_target(parent, t):
    """(guarded before, the bytes, guarded after). It writes nothing to stdout."""
    noatime = getattr(os, "O_NOATIME", None)
    if noatime is None:
        raise Stop("NO-NOATIME")
    st0 = lstat_target(parent, t)
    if stat.S_ISLNK(st0.st_mode):
        raise Stop("LINK")
    if not stat.S_ISREG(st0.st_mode):
        raise Stop("NOT-REGULAR")
    if st0.st_size > MAX_BYTES:
        raise Stop("TOO-LARGE")
    try:
        fd = timed(t, os.open, TARGET, os.O_RDONLY | os.O_NOFOLLOW | noatime | os.O_NONBLOCK, dir_fd=parent)
    except OSError as e:
        raise Stop(reason_of(e, "MISSING"))
    try:
        try:
            fs = timed(t, os.fstat, fd)
        except OSError:
            raise Stop("ACCESS-ERROR")
        if not stat.S_ISREG(fs.st_mode) or (fs.st_ino, fs.st_dev) != (st0.st_ino, st0.st_dev):
            raise Stop("NOT-REGULAR")
        chunks, total = [], 0

        def read_all():
            nonlocal total
            while True:
                b = os.read(fd, 1 << 16)
                if not b:
                    return
                total += len(b)
                if total > MAX_BYTES:
                    raise Stop("TOO-LARGE")
                chunks.append(b)
        try:
            timed(t, read_all)
        except OSError as e:
            raise Stop(reason_of(e, "ACCESS-ERROR"))
    finally:
        close(fd)
    st1 = lstat_target(parent, t)
    return guarded(st0), b"".join(chunks), guarded(st1)


def main(argv):
    null = os.open("/dev/null", os.O_WRONLY)
    os.dup2(null, 2)
    os.close(null)
    root = argv[1] if len(argv) > 1 else "/"
    t = int(argv[2]) if len(argv) > 2 else 20
    say("HDR", "v1", "%d.%d" % tuple(sys.version_info[:2]))
    try:
        try:
            d = timed(t, os.open, root, os.O_RDONLY | os.O_DIRECTORY)
        except OSError as e:
            raise Stop(reason_of(e, "MISSING"))
        for name in ANCESTORS:
            nxt = open_dir(d, name, t)
            close(d)
            d = nxt
        before, data, after = read_target(d, t)
        close(d)
        say("STAT", "before", *[str(x) for x in before])
        say("STAT", "after", *[str(x) for x in after])
        if after[0] != before[0]:
            raise Stop("ATIME-MOVED")
        if after != before or len(data) != before[3]:
            raise Stop("GUARD-CHANGED")
        h = hashlib.sha256(data).hexdigest()
        say("SHA", h)
        if h != PIN:
            raise Stop("MISMATCH")
        enc = base64.b64encode(data).decode("ascii")
        for i in range(0, len(enc), 76):
            say("DATA", enc[i:i + 76])
        say("VERDICT", "PASS", "-")
    except Stop as s:
        say("VERDICT", "FAIL", str(s))
    except Late:
        say("VERDICT", "FAIL", "TIMEOUT")
    except Exception:
        say("VERDICT", "FAIL", "INTERNAL")
    say("END")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
