# FDBIAS V3E package (b) v1.1, remote side: hash the installed GENIE v3_00_04a G18_02b cards and config/CommonParam.xml
# against the public tag R-3_00_04's (step 0, commit 15f29561), as package (a) hashed TuneId. Built from package (a)'s
# bound tid-remote.py: the walk, open and hash functions are unchanged. Fed on stdin to
# `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -` by connect-crd.sh.
# Python 3.6 compatible. It writes nothing and searches nothing. The one listing is of config/G18_02b/ itself: its
# non-directory entries are COUNTED (lstat on its fd), and no name leaves the process.
# - v1.1: every candidate path and the count directory are tag-relative (as in GENIE R-3_00_04's source tree) and
#   resolve under <flavour>/GENIE-Generator/ (TREE), the install's source-tree root that package (a)'s run 1 hashed
#   under. TREE is walked like every other component (lstat, no-follow, O_DIRECTORY). Transcript paths stay
#   tag-relative. v1's run 1 looked directly under <flavour>/ and found nothing (NO-CANDIDATE).
# - The walk is as in package (a): no-follow directory-relative opens after an lstat; a link is LINK; a leaf must be a
#   regular file at its lstat and fstat, and is hashed from that fd.
# - Errors are distinct verdicts, as in (a). ENOENT on a candidate's own components is ABSENT (the only absence).
#   The count's own errors use the same mapping, with ENOENT as NO-CANDIDATE.
# - stderr goes to /dev/null first. stdout carries only the closed list, in a fixed order, and always ends `CRD END`:
#   CRD HDR v1 <python major.minor> | CRD FLAVOUR <f> | CRD FILE <f> <rel> <sha256> | CRD ABSENT <f> <rel> |
#   CRD COUNT <f> <n> | CRD MATCH <f> <rel> yes|no|absent | CRD VERDICT PASS - | CRD VERDICT FAIL <reason> | CRD END
#   It never prints a card's contents, a name from the listing, or a size.
import errno
import hashlib
import os
import signal
import stat
import sys

PINS = {   # GENIE R-3_00_04 (commit 15f29561) at these paths: v3e/card-read/step0/run/stdout.txt (31ef09d8)
    "config/CommonParam.xml": "36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4eda",
    "config/G18_02b/ModelConfiguration.xml": "b84eec936d4a6378925b57cb279eec2effad002906bea407bc7a1cb218368a00",
    "config/G18_02b/TuneGeneratorList.xml": "8b805efc5d0f98200b7ff7509ca2a8c75686da1a83bab3aba920ed59e0c64f0c",
}
RELEASE = ("cvmfs", "larsoft.opensciencegrid.org", "products", "genie", "v3_00_04a")
FLAVOURS = ("Linux64bit+3.10-2.17-c2-prof", "Linux64bit+3.10-2.17-e17-prof")
CANDIDATES = ("config/CommonParam.xml", "config/G18_02b/ModelConfiguration.xml", "config/G18_02b/TuneGeneratorList.xml")
COUNT_DIR = ("config", "G18_02b")
TREE = ("GENIE-Generator",)   # the source-tree root under each flavour; CANDIDATES and COUNT_DIR are relative to it
EXPECT_COUNT = 2   # the tag's config/G18_02b/ holds exactly these two regular files (step 0)
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
LEAF_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


class Stop(Exception):
    """A verdict that ends the walk: FAIL <reason>."""


class Absent(Exception):
    """ENOENT on a candidate's own path."""


class Late(Exception):
    """An operation outlived its alarm."""


def say(*words):
    sys.stdout.write("CRD " + " ".join(words) + "\n")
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
        for name in TREE + tuple(parts[:-1]):
            d = open_dir(d, name, t, "ABSENT")
            fds.append(d)
        return hash_leaf(d, parts[-1], t)
    except Absent:
        return None
    finally:
        for fd in fds:
            close(fd)


def count(flavour_fd, t):
    """The number of non-directory entries directly in GENIE-Generator/config/G18_02b/ (lstat on its fd). No name is
    returned."""
    fds = []
    try:
        d = flavour_fd
        for name in TREE + COUNT_DIR:
            d = open_dir(d, name, t, "NO-CANDIDATE")
            fds.append(d)
        try:
            names = timed(t, os.listdir, d)
        except OSError as e:
            raise Stop(reason_of(e, "NO-CANDIDATE"))
        n = 0
        for name in names:
            try:
                st = timed(t, os.stat, name, dir_fd=d, follow_symlinks=False)
            except OSError as e:
                raise Stop(reason_of(e, "ACCESS-ERROR"))
            if not stat.S_ISDIR(st.st_mode):
                n += 1
        return n
    finally:
        for fd in fds:
            close(fd)


def verdict(found, counts):
    """(MATCH lines, verdict) from {flavour: {rel: sha256 or None}} and {flavour: count}."""
    lines, ms = [], []
    for f in FLAVOURS:
        for rel in CANDIDATES:
            h = found[f][rel]
            m = "absent" if h is None else ("yes" if h == PINS[rel] else "no")
            lines.append((f, rel, m))
            ms.append(m)
    if "absent" in ms:
        return lines, "FAIL NO-CANDIDATE"
    if "no" in ms:
        return lines, "FAIL MISMATCH"
    if any(counts[f] != EXPECT_COUNT for f in FLAVOURS):
        return lines, "FAIL COUNT"
    return lines, "PASS -"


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
            raise Stop(reason_of(e, "MISSING-RELEASE"))
        for name in RELEASE:
            nxt = open_dir(d, name, t, "MISSING-RELEASE")
            close(d)
            d = nxt
        flavour_fds = {}
        for f in FLAVOURS:
            flavour_fds[f] = open_dir(d, f, t, "FLAVOURS")
            say("FLAVOUR", f)
        found, counts = {}, {}
        for f in FLAVOURS:
            found[f] = {}
            for rel in CANDIDATES:
                h = candidate(flavour_fds[f], rel, t)
                found[f][rel] = h
                if h is None:
                    say("ABSENT", f, rel)
                else:
                    say("FILE", f, rel, h)
            counts[f] = count(flavour_fds[f], t)
            say("COUNT", f, str(counts[f]))
        lines, v = verdict(found, counts)
        for f, rel, m in lines:
            say("MATCH", f, rel, m)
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
