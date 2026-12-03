# FDBIAS V3E package (a) v2, remote side: hash the installed GENIE TuneId.h / TuneId.cxx of v3_00_04a (cov2d condition (a)).
# Fed on stdin to `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -` by connect-tid.sh
# (DESIGN-v2-20261202.md). Python 3.6 compatible. It writes nothing, lists nothing and searches nothing.
# - The walk: from "/" (or, harness only, the root given as argv[1]), every component of the release path, each flavour and
#   each candidate's directories is opened with O_RDONLY|O_DIRECTORY|O_NOFOLLOW relative to its parent's fd, after an
#   lstat on the same parent fd. A link is LINK and is never followed. The leaf must be a regular file at its lstat (so
#   no socket, device or FIFO is ever opened), then is opened O_RDONLY|O_NOFOLLOW|O_NONBLOCK, fstat'ed (still a regular
#   file) and hashed from that same fd.
# - Errors are distinct verdicts, never "absent": ENOENT on a candidate's own components is ABSENT (the only absence);
#   ENOENT on the release path is MISSING-RELEASE and on a flavour FLAVOURS; ELOOP or a link is LINK; ENOTDIR or a
#   non-directory is NOT-DIR; a non-regular leaf is NOT-REGULAR; any other errno (from stat, open, fstat, read or close)
#   is ACCESS-ERROR; an operation past its
#   alarm (argv[2] seconds, harness only; default 20) is TIMEOUT; anything else is INTERNAL.
# - stderr goes to /dev/null first. stdout carries only the closed list, in a fixed order, and always ends `TID END`:
#   TID HDR v2 <python major.minor> | TID FLAVOUR <f> | TID FILE <f> <rel> <sha256> | TID ABSENT <f> <rel> | TID MATCH <f> h|cxx yes|no|absent |
#   TID VERDICT PASS - | TID VERDICT HEADER-ONLY - | TID VERDICT FAIL <reason> | TID END
import errno
import hashlib
import os
import signal
import stat
import sys

H_PIN = "61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af"   # TuneId.h at GENIE tag R-3_00_04
C_PIN = "269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2"   # TuneId.cxx at GENIE tag R-3_00_04
RELEASE = ("cvmfs", "larsoft.opensciencegrid.org", "products", "genie", "v3_00_04a")
FLAVOURS = ("Linux64bit+3.10-2.17-c2-prof", "Linux64bit+3.10-2.17-e17-prof")
CANDIDATES = ("GENIE-Generator/src/Framework/Utils/TuneId.h", "include/GENIE/Framework/Utils/TuneId.h",
              "GENIE-Generator/src/Framework/Utils/TuneId.cxx")
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
LEAF_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Stop(Exception):
    """A verdict that ends the walk: FAIL <reason>."""


class Absent(Exception):
    """ENOENT on a candidate's own path."""


class Late(Exception):
    """An operation outlived its alarm."""


def say(*words):
    sys.stdout.write("TID " + " ".join(words) + "\n")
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


def open_dir(parent, name, t, enoent):
    """Open one directory component under parent's fd, never following a link. enoent: the verdict for ENOENT."""
    try:
        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISLNK(st.st_mode):
            raise Stop("LINK")
        if not stat.S_ISDIR(st.st_mode):
            raise Stop("NOT-DIR")
        fd = timed(t, os.open, name, DIR_FLAGS, dir_fd=parent)
    except OSError as e:
        r = reason_of(e, enoent)
        if r == "ABSENT":
            raise Absent()
        raise Stop(r)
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


def hash_leaf(parent, name, t):
    """sha256 of one candidate file, opened without following a link and hashed from that fd."""
    try:
        st = timed(t, os.stat, name, dir_fd=parent, follow_symlinks=False)
        if stat.S_ISLNK(st.st_mode):
            raise Stop("LINK")
        if not stat.S_ISREG(st.st_mode):
            raise Stop("NOT-REGULAR")
        fd = timed(t, os.open, name, LEAF_FLAGS, dir_fd=parent)
    except OSError as e:
        r = reason_of(e, "ABSENT")
        if r == "ABSENT":
            raise Absent()
        raise Stop(r)
    try:
        try:
            regular = stat.S_ISREG(timed(t, os.fstat, fd).st_mode)
        except OSError:
            raise Stop("ACCESS-ERROR")
        if not regular:
            raise Stop("NOT-REGULAR")
        h = hashlib.sha256()

        def read_all():
            while True:
                b = os.read(fd, 1 << 16)
                if not b:
                    return
                h.update(b)
        try:
            timed(t, read_all)
        except OSError as e:
            raise Stop(reason_of(e, "ACCESS-ERROR"))
        return h.hexdigest()
    finally:
        close(fd)


def candidate(flavour_fd, rel, t):
    """The candidate's sha256, or None if it is absent at its one nominated path."""
    parts = rel.split("/")
    fds = []
    try:
        d = flavour_fd
        for name in parts[:-1]:
            d = open_dir(d, name, t, "ABSENT")
            fds.append(d)
        return hash_leaf(d, parts[-1], t)
    except Absent:
        return None
    finally:
        for fd in fds:
            close(fd)


def verdict(found):
    """(MATCH lines, verdict) from {flavour: {rel: sha256 or None}}."""
    lines, hm, cm = [], {}, {}
    for f in FLAVOURS:
        hs = [found[f][r] for r in CANDIDATES if r.endswith(".h") and found[f][r] is not None]
        c = found[f][CANDIDATES[2]]
        hm[f] = "absent" if not hs else ("yes" if all(h == H_PIN for h in hs) else "no")
        cm[f] = "absent" if c is None else ("yes" if c == C_PIN else "no")
        lines += [(f, "h", hm[f]), (f, "cxx", cm[f])]
    if "absent" in hm.values():
        return lines, "FAIL NO-CANDIDATE"
    if "no" in hm.values() or "no" in cm.values():
        return lines, "FAIL MISMATCH"
    if all(v == "yes" for v in cm.values()):
        return lines, "PASS -"
    if all(v == "absent" for v in cm.values()):
        return lines, "HEADER-ONLY -"
    return lines, "FAIL CXX-PARTIAL"


def main(argv):
    null = os.open("/dev/null", os.O_WRONLY)
    os.dup2(null, 2)
    os.close(null)
    root = argv[1] if len(argv) > 1 else "/"
    t = int(argv[2]) if len(argv) > 2 else 20
    say("HDR", "v2", "%d.%d" % tuple(sys.version_info[:2]))
    try:
        try:
            d = timed(t, os.open, root, os.O_RDONLY | os.O_DIRECTORY)
        except OSError as e:
            raise Stop(reason_of(e, "MISSING-RELEASE"))
        for name in RELEASE:
            nxt = open_dir(d, name, t, "MISSING-RELEASE")
            close(d)
            d = nxt
        flavour_fds = {}
        for f in FLAVOURS:
            flavour_fds[f] = open_dir(d, f, t, "FLAVOURS")
            say("FLAVOUR", f)
        found = {}
        for f in FLAVOURS:
            found[f] = {}
            for rel in CANDIDATES:
                h = candidate(flavour_fds[f], rel, t)
                found[f][rel] = h
                if h is None:
                    say("ABSENT", f, rel)
                else:
                    say("FILE", f, rel, h)
        lines, v = verdict(found)
        for f, kind, m in lines:
            say("MATCH", f, kind, m)
        say("VERDICT", v)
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
