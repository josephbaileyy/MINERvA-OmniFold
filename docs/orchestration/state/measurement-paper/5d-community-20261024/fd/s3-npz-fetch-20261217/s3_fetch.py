"""Read back the two GENIE v3 xsec5d npz files from the F1 CFS copy, for S3 (DIR-RULING-S3-ROWS-OWNER-20261217;
the director's route (A) ruling of 2026-12-17: "ported from connect_f1_copy.sh, full package path").
The F1 copy (../f1-copy-20261215/, COPY DONE and VERIFY DONE 2026-12-17) holds the 9 F1 inputs flat in
/global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/, each final beside its record `<name>.sha256`, plus
SOURCE.SHA256SUMS. This script reads two of those finals and their records and sends the bytes back over the ssh pipe;
the local unpacker (s3_unpack.py) checks them again and writes them.
Run on a Perlmutter login node by connect_s3_fetch.sh: `python3 -I -B -S - fetch` with this file on stdin.
READ-ONLY: it creates, writes, renames, links or removes nothing anywhere. It opens no pscratch path and no path
outside DEST: DEST_PARENT and its ancestors are walked O_PATH (no read, no listing) one component at a time with
O_NOFOLLOW, from "/" (the walk is made twice: at the start and again in the closing check). Every name in DEST, DEST
included, is first opened O_PATH | O_NOFOLLOW (no data access, no atime) and checked on that descriptor (DEST: a
directory of ours; a file: one regular file of ours with one link, within its size bound) BEFORE it is reopened for
reading through /proc/self/fd/<n>, which reopens that same inode (a name swapped between the two opens cannot redirect
the read). Reads use O_NOATIME (our own files and directory). The only accesses not through DEST's descriptor are the
two walks, the closing check's lstat of DEST's own name through DEST_PARENT's descriptor, and the /proc/self/fd/<n>
reopens, each of an inode already opened O_PATH and checked. DEST is listed twice (it is our own copy directory, not a
protected path). The threat model is README.md's: stale, partial, mis-pinned or concurrently changing files and any path
outside DEST, not a hostile process running as the same user.
For each of the two files (FILES, the pins: name, size, sha256, as committed in f1b3-SHA256SUMS and in
../f1-copy-20261215/f1_copy.py):
- its record `<name>.sha256` (through DEST's descriptor; one regular file of ours with one link, at most 4096 bytes by
  its descriptor's size, refused unread if larger)
  must name the pin on line 1; line 2 is the copy's source-key line, which is recorded but not compared (the sources
  are pscratch files this script never opens);
- SOURCE.SHA256SUMS must hold exactly the line "<pin>  <name>";
- the final is opened through DEST's descriptor, checked on the descriptor (regular, ours, one link, the pinned size)
  before it is reopened for reading, read in full (never past the pinned size), and its sha256 must be the pin; the descriptor's
  identity, size and times and the name's must be unchanged after the read (a replacement or edit mid-read is rc 1);
- then one line `{"step": "file", "name", "size", "sha256", "b64"}` carries the bytes (base64), after the checks.
DEST's listing must hold exactly the F1 copy's 20 names (its 9 finals, 9 records, SOURCE.SHA256SUMS and .f1-copy.lock)
before any read and again at the end, and DEST must still be the directory opened (a fresh walk).
ATIME: these CFS finals are not on cov2d's protected list (they are our F1 copy); a read may move their atime. Login x
CFS is banned for PROTECTED reads only (the director, 2026-12-01). The final's atime before and after is recorded.
The last stdout line is `CFS-S3FETCH DONE files=2 bytes=<n>` or `CFS-S3FETCH FAIL <reason>`. Exit 0 = done; 1 = a
check failed (nothing is written anywhere, so there is nothing to undo); 2 = usage."""
import base64, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
HOOK = None
UID = os.getuid()          # the owner the copy's files must have
# (name, size bytes, sha256): the F1 copy's pins for the two gen5d npz (f1b3-SHA256SUMS; ../f1-copy-20261215/f1_copy.py);
# the test checks every row against both
FILES = [
    ('genie_v3_ar23_xsec5d.npz', 1619792, '8105f5b28073e5b34880d31b0908397a4afd53aa8d8b66821f3419f9096d56fe'),
    ('genie_v3_g18_xsec5d.npz', 1620024, '218832c68faedba958efaa4c50de5754f9d37d5b15e0d028839dc0ad82577a8a'),
]
# the F1 copy's other 7 finals: never opened here, only expected in DEST's listing
OTHER = ['genie_v3_ar23_xsec5d.meta.json', 'genie_v3_g18_xsec5d.meta.json', 'genie_v3_ar23_ALL.gst.root',
         'genie_v3_g18_ALL.gst.root', 'flux_phi_t_0_100.root', 'graphs_AR23_20i_00_000.root',
         'graphs_G18_10a_02_11b.root']
# --- end of the block
DEST = DEST_PARENT + "/f1-genie-v3-copy-20261215"
LEAF = DEST.rsplit("/", 1)[1]
SUMSNAME = "SOURCE.SHA256SUMS"
LOCKNAME = ".f1-copy.lock"
CAP = 4 << 20        # each file: at most 4 MiB (the pins are ~1.6 MB)
OPATH = os.O_PATH          # Linux (a Perlmutter login node): no O_PATH, no run
NOATIME = os.O_NOATIME
DFD = [None]
PFD = [None]
TOTAL = sum(f[1] for f in FILES)
assert len(FILES) == 2 and len(set(f[0] for f in FILES)) == 2 and all(f[1] <= CAP for f in FILES)
assert all(f[0].endswith("_xsec5d.npz") and "/" not in f[0] and len(f[2]) == 64
           and all(c in "0123456789abcdef" for c in f[2]) for f in FILES)
assert len(OTHER) == 7 and not set(OTHER) & set(f[0] for f in FILES)
WANT = sorted([f[0] for f in FILES] + OTHER + [n + ".sha256" for n in [f[0] for f in FILES] + OTHER]
              + [SUMSNAME, LOCKNAME])


class Stop(Exception):
    def __init__(self, rc, msg):
        Exception.__init__(self, msg); self.rc = rc; self.msg = msg


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


def end(rc, msg):
    raise Stop(rc, msg)


def key(s):
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def walk(path):
    """an O_PATH descriptor for the directory `path`, opened one component at a time from "/" with O_NOFOLLOW through
    the previous component's descriptor: a symlink at any component refuses instead of redirecting"""
    parts = path.strip("/").split("/")
    if not path.startswith("/") or path.endswith("/") or any(c in ("", ".", "..") for c in parts):
        end(1, "%s is not a plain absolute path" % path)
    if HOOK:
        HOOK("before-walk", path)
    fd = os.open("/", OPATH | os.O_DIRECTORY)
    for c in parts:
        try:
            nfd = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        finally:
            os.close(fd)
        fd = nfd
    return fd


def opened_regular(fd, what, limit, size=None):
    """a DEST file's O_PATH descriptor must be one regular file of ours with one link, within `limit` bytes (and, for a
    final, the pinned size): checked before the file is reopened for reading"""
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:
        end(1, "%s is not one regular file of ours with one link" % what)
    if size is not None and s.st_size != size:
        end(1, "%s is %d bytes, not the pinned %d" % (what, s.st_size, size))
    if s.st_size > limit:
        end(1, "%s is %d bytes, over its %d-byte bound (not read)" % (what, s.st_size, limit))
    return s


def reopen(pfd, flags):
    """the inode behind the O_PATH descriptor `pfd`, opened for reading (Linux: /proc/self/fd/<n> reopens that inode)"""
    return os.open("/proc/self/fd/%d" % pfd, flags)


def still(name, fd, k):
    """after a read: the descriptor is unchanged AND the name still holds it"""
    if key(os.fstat(fd)) != k or key(os.lstat(name, dir_fd=DFD[0])) != k:
        end(1, "%s/%s was replaced or changed while it was read" % (DEST, name))


def read_named(name, limit, size=None):
    """DEST/<name> through DEST's descriptor: checked on an O_PATH descriptor, then that inode reopened and at most
    `limit` bytes read (the descriptor's size was checked against `limit` first; a file that grows changes its key)"""
    p = DEST + "/" + name
    try:
        pfd = os.open(name, OPATH | os.O_NOFOLLOW, dir_fd=DFD[0])
    except OSError as e:
        end(1, "%s cannot be opened (%s)" % (p, e))
    try:
        s = opened_regular(pfd, p, limit, size)
        k = key(s)
        if HOOK:
            HOOK("before-reopen", name)
        try:
            fd = reopen(pfd, os.O_RDONLY | NOATIME | os.O_NONBLOCK)
        except OSError as e:
            end(1, "%s cannot be reopened for reading (%s)" % (p, e))
        try:
            if key(os.fstat(fd)) != k:     # the same inode; a write or growth since the check moves its key
                end(1, "%s changed between its check and its reopen" % p)
            if HOOK:
                HOOK("in-read", name)
            raw = b""
            while len(raw) < limit:
                b = os.read(fd, limit - len(raw))
                if not b:
                    break
                raw += b
            still(name, fd, k)
            a = os.fstat(fd)
        finally:
            os.close(fd)
    finally:
        os.close(pfd)
    return raw, k, s.st_atime_ns, a.st_atime_ns


def record(n, pin):
    raw, k, _, _ = read_named(n + ".sha256", 4096)
    lines = raw.decode("ascii", "replace").splitlines()
    ok = len(lines) == 2 and lines[0] == "%s  %s" % (pin, n) and lines[1].startswith("source-key ") \
        and len(lines[1].split()) == 6 and all(x.isdigit() for x in lines[1].split()[1:])
    if not ok:
        end(1, "%s/%s.sha256 is not the record of the pin %s" % (DEST, n, pin))
    return k


def still_dest():
    fd = walk(DEST_PARENT)
    try:
        p, q, d = os.fstat(fd), os.fstat(PFD[0]), os.fstat(DFD[0])
        if (p.st_ino, p.st_dev) != (q.st_ino, q.st_dev):
            end(1, "%s is no longer the directory this run opened" % DEST_PARENT)
        try:
            t = os.lstat(LEAF, dir_fd=fd)
        except FileNotFoundError:
            end(1, "%s is gone" % DEST)
        if (t.st_ino, t.st_dev) != (d.st_ino, d.st_dev):
            end(1, "%s is no longer the directory this run read" % DEST)
    finally:
        os.close(fd)


def main():
    say(step="start", host=os.uname()[1], pid=os.getpid(), dest=DEST, files=len(FILES), bytes=TOTAL)
    try:
        PFD[0] = walk(DEST_PARENT)
        lfd = os.open(LEAF, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=PFD[0])
    except OSError as e:
        end(1, "%s: %s" % (DEST, e))
    try:
        s = os.fstat(lfd)
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != UID:
            end(1, "%s is not our directory" % DEST)
        DFD[0] = reopen(lfd, os.O_RDONLY | os.O_DIRECTORY | NOATIME)
    finally:
        os.close(lfd)
    got = sorted(os.listdir(DFD[0]))
    if got != WANT:
        end(1, "%s holds %s beyond or short of the F1 copy's %d names" % (DEST, sorted(set(got) ^ set(WANT)), len(WANT)))
    sums, ks, _, _ = read_named(SUMSNAME, 4096)
    lines = sums.decode("ascii", "replace").splitlines()
    seen, out = {}, []
    for n, size, pin in FILES:
        if lines.count("%s  %s" % (pin, n)) != 1:
            end(1, "%s/%s does not hold the line of the pin for %s exactly once" % (DEST, SUMSNAME, n))
        kr = record(n, pin)
        raw, kf, a0, a1 = read_named(n, size, size)
        h = hashlib.sha256(raw).hexdigest()
        if len(raw) != size or h != pin:
            end(1, "%s/%s: %d bytes sha256 %s, not the pinned %d bytes %s" % (DEST, n, len(raw), h, size, pin))
        seen[n] = (kf, kr)
        say(step="verified", name=n, size=size, sha256=h, atime_before_ns=a0, atime_after_ns=a1)
        out.append((n, size, h, raw))
    if HOOK:
        HOOK("before-close", DEST)
    if sorted(os.listdir(DFD[0])) != WANT or key(os.lstat(SUMSNAME, dir_fd=DFD[0])) != ks or any(
            (key(os.lstat(n, dir_fd=DFD[0])), key(os.lstat(n + ".sha256", dir_fd=DFD[0]))) != seen[n] for n in seen):
        end(1, "%s changed while it was read" % DEST)
    still_dest()
    for n, size, h, raw in out:          # the bytes leave only after every check of both files has passed
        say(step="file", name=n, size=size, sha256=h, b64=base64.b64encode(raw).decode("ascii"))
    end(0, "files=%d bytes=%d" % (len(FILES), TOTAL))


def run():
    if sys.argv[1:] != ["fetch"]:
        print("CFS-S3FETCH FAIL usage: python3 -I -B -S - fetch", flush=True)
        sys.exit(2)
    try:
        main()
        rc, msg = 1, "main returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except BrokenPipeError:
        os._exit(1)
    except OSError as e:
        rc, msg = 1, "%s: %s" % (type(e).__name__, e)
    try:
        print("CFS-S3FETCH %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
