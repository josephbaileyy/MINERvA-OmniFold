"""CFS copy of the 9 F1 GENIE v3 inputs (DIR-ACCEPT-F1-SURVIVAL-20261215: "pull the copy request forward"; the F1 copy
design accepted on tier3-design's defaults, 2026-12-15). The 9 files of /pscratch/sd/j/josephrb/fd-f1-20261027/ that
the F1 survival stat found (ALL-FOUND 9/9, login24 2026-12-14T06:08:21Z, ../f1-survival-20261214/f1-survival-session.txt):
6 under f1b3/gen5d and f1b3/gst, 3 under f1a, 1,210,079,023 B, pinned by size (that receipt) and by sha256 (the committed
../receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS and ../receipts-f1/run/cluster/f1a/f1a-SHA256SUMS), go flat (the 9
basenames are distinct) to the NEW directory /global/cfs/cdirs/m3246/josephrb/f1-genie-v3-copy-20261215/.
It is LR's gen5d_refs_copy.py (../../../v2-20261130/gen5d-refs-cfs-20261215/, PR #2211) with: 3 source directories under
one root instead of 1; no mtime pin (no committed record holds whole-second mtimes: the survival receipt has days); a
1.5 GiB cap instead of 1 MB; new names. The diff is in README.md.
SOURCE WALK (read 1): SRC_ROOT is walked ONCE; each parent of a source directory (f1b3) is descended ONCE from that
descriptor (O_PATH, never read or listed), and each source directory is opened once O_RDONLY through its parent's, so
the 3 directories belong to one tree as opened. The closing check walks SRC_ROOT again and requires every parent and
source directory name to still be the directory this run opened (a tree renamed or rebuilt mid-run is rc 1). Nothing
lists fd-f1-20261027, f1b3 or any ancestor, and nothing names the sibling of gen5d and gst that is on cov2d's protected list (the test
checks it is the only protected path under SRC_ROOT, and traces every open, lstat and listing of a fixture run).
PRE-COPY HASH (read 1, copy mode): after pass 1 and before DEST is made, every source is read once (O_NOATIME) and its
sha256 must be the pin; a mismatch is rc 9 with nothing written. The copy then hashes each source again as it copies.
Run on a Perlmutter login node by connect_f1_copy.sh: `python3 -I -B -S - <mode>` with this file on stdin.
MODES (argv[1]):
- copy: DEST must NOT exist (the director, 2026-12-15: a fresh DEST). It is made, every file is copied and verified, and
  SOURCE.SHA256SUMS is written; then the whole verify pass below runs on what copy wrote, closing check included.
  There is no resume: after a partial copy DEST exists and copy refuses (rc 9); a human looks.
- verify: DEST must exist and hold exactly the copy's 20 names (9 finals, 9 records, SOURCE.SHA256SUMS, the lock). Each
  final is re-read from CFS against its record and the pin, each source key is re-checked, and SOURCE.SHA256SUMS must be
  the expected bytes. It writes nothing: a missing lock is refused, never recreated.
- the closing check (both modes): DEST is listed again and every final, record and the sums file must still have the
  identity, size and times of the DESCRIPTOR that was read (each read also re-lstats its name against that descriptor
  when it ends); then DEST_PARENT is walked again and DEST must still name the directory descriptor everything went
  through (a DEST renamed away mid-run, or replaced, is rc 1, never DONE).
CFS: the only CFS paths this opens, lists or writes are DEST and the names inside it. DEST_PARENT and its ancestors
are opened O_PATH (no read, no listing) one component at a time; DEST is made in DEST_PARENT through that descriptor.
DESCRIPTORS: every directory is reached by a walk from "/" that opens each component with O_NOFOLLOW|O_DIRECTORY
through the previous one's descriptor (intermediates O_PATH), so a symlink at, or a swap of, any component refuses
instead of redirecting; the 3 source directories and DEST are then opened once (O_RDONLY) through their parents' descriptors, and every
later lstat, open, listing, link and unlink goes through those descriptors. Every DEST file is checked on its
descriptor (regular, ours, one link) before a byte is read, so a hard link at one of our names to another inode is
refused unread. NOT COVERED (disclosed): a same-uid process racing this one inside its own fresh 0750 DEST (for example
an alias created at a sidecar name and removed between the open and the fstat); every check here bounds an accident
or a stale state, not an adversary with our uid. None of the 9 sources, DEST or DEST_PARENT is on cov2d's protected list, under one
or above one (the test checks the 36 and the union at M; cov2d confirms at its fence). Login x CFS is banned for PROTECTED reads (the director,
2026-12-01, job 62363884); this script reads no protected path.
SOURCE ATIMES: unchanged by intent (every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback; login x pscratch
read_noatime under root_6_28's python 3.11.14 is SAFE at 2 GiB/39 days: the noatime probe of 2026-12-01, rev 3.1 table, the
director's lift of 2026-12-01). The 9 sources are not on cov2d's protected list, so a move is RECORDED (step "atime-moved") and
counted in the final line, NOT fatal: the sha256 carries integrity. A change of ino, dev, size, mtime or ctime is fatal.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED: an exclusive fcntl lock on DEST/.f1-copy.lock is held for the
process lifetime. Each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp
name; a final name is taken with os.link(partial, final) then unlink(partial), never a rename, so an existing final is
never replaced (EEXIST is rc 1). A "verified" line before the record and the link makes a dead ssh pipe end the process
(BrokenPipeError) before it can take a final name.
Each final's record `<name>.sha256` holds two lines: `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns>
<ctime_ns>`. Nothing gets its final name unless source sha256 == pin == CFS sha256, and after the link the final is
re-read: it must be the pin, the size and the inode that was verified (else rc 1; if the name still holds the inode
this process verified, that final is withdrawn, i.e. unlinked, so no wrong bytes stay under a final name).
The last stdout line is `CFS-F1COPY DONE mode=<mode> files=9 bytes=1210079023 atime_moved=<n>` or `CFS-F1COPY FAIL
<reason>`. Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after (a partial or
the last state is left), or a verify mismatch; 2 = usage."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_ROOT = "/pscratch/sd/j/josephrb/fd-f1-20261027"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
UID = os.getuid()          # the owner the 9 sources and DEST must have
# (directory under SRC_ROOT, name, size bytes, sha256): sizes from the F1 survival receipt
# (../f1-survival-20261214/f1-survival-session.txt), sha256 from f1b3-SHA256SUMS (f1b3/*) and f1a-SHA256SUMS (f1a);
# the test checks every row against all three committed records
FILES = [
    ('f1b3/gen5d', 'genie_v3_ar23_xsec5d.meta.json', 10597, 'd7d136e5cd2708617fb7fa5c0fe7333f39a1d9e3f21cff60e7f1df2578fd9579'),
    ('f1b3/gen5d', 'genie_v3_ar23_xsec5d.npz', 1619792, '8105f5b28073e5b34880d31b0908397a4afd53aa8d8b66821f3419f9096d56fe'),
    ('f1b3/gen5d', 'genie_v3_g18_xsec5d.meta.json', 10655, '4fe333b8a2a220e37925a2989dfe38a95700197b98e6d8ecd130d7bc7d7d1963'),
    ('f1b3/gen5d', 'genie_v3_g18_xsec5d.npz', 1620024, '218832c68faedba958efaa4c50de5754f9d37d5b15e0d028839dc0ad82577a8a'),
    ('f1b3/gst', 'genie_v3_ar23_ALL.gst.root', 603130246, '65cde05dc6ffc303e02ebf6934b7cef1e162e968939d62daae6384dec30a027b'),
    ('f1b3/gst', 'genie_v3_g18_ALL.gst.root', 597980640, 'ef41d4e4eeff51c916299382193e0fbaec58295b4f8c3bf0274b77319014c508'),
    ('f1a', 'flux_phi_t_0_100.root', 5453, '06089d468525f9fe0a65f5d1f96094b3a918f288d8336dd29a40a2e8733fffbf'),
    ('f1a', 'graphs_AR23_20i_00_000.root', 2851022, '5afa412be71e5d9517336b5e5af860066d4034bd6b6b9f6423caa022f6226fd0'),
    ('f1a', 'graphs_G18_10a_02_11b.root', 2850594, 'f5840cb8970cff7554e3ea67873e6a6a70a49fdbc4dc49bd22f4978c5fd10d3d'),
]
TOTAL = 1210079023
# --- end of the block
DEST = DEST_PARENT + "/f1-genie-v3-copy-20261215"
CAP = 3 << 29        # 1.5 GiB: under the 2 GiB at which login read_noatime was cleared SAFE
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
LOCKNAME = ".f1-copy.lock"
SUMSNAME = "SOURCE.SHA256SUMS"
SUBDIRS = ("f1b3/gen5d", "f1b3/gst", "f1a")
assert sum(f[2] for f in FILES) == TOTAL <= CAP and len(FILES) == 9 and len(set(f[1] for f in FILES)) == 9
assert all(f[0] in SUBDIRS for f in FILES) and set(f[0] for f in FILES) == set(SUBDIRS)
assert all("/" not in f[1] and f[1] not in ("", ".", "..") and f[1].endswith((".root", ".npz", ".meta.json"))
           and len(f[3]) == 64 and all(c in "0123456789abcdef" for c in f[3]) for f in FILES)
assert all(not f[1].endswith(".sha256") and ".partial" not in f[1] and ".tmp." not in f[1]
           and f[1] not in (LOCKNAME, SUMSNAME) for f in FILES)   # never a name the script's own sidecars could take
WROTE = [False]
DFD = [None]    # DEST's directory descriptor: every DEST access after the mkdir goes through it
SFD = {}        # each source directory's (by SUBDIRS entry): every source lstat and open goes through it
RFD = [None]    # SRC_ROOT's (O_PATH), walked once
PAR = {}        # each source directory's parent (O_PATH): "" is SRC_ROOT, "f1b3" is descended once from RFD
PFD = [None]    # DEST_PARENT's (O_PATH): the mkdir, DEST's open and the closing check go through it
ATIME_MOVED = [0]
OPATH = getattr(os, "O_PATH", 0)   # Linux: a component that is searched, never read or listed
LEAF = DEST.rsplit("/", 1)[1]


class Stop(Exception):
    def __init__(self, rc, msg):
        Exception.__init__(self, msg); self.rc = rc; self.msg = msg


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


def end(rc, msg):
    raise Stop(rc, msg)


def key(s):   # fatal if it changes: identity, size, content times (an atime move alone is recorded, not fatal)
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def atime_check(n, before, after, when):
    if after.st_atime_ns != before.st_atime_ns:
        ATIME_MOVED[0] += 1
        say(step="atime-moved", file=n, when=when, before_ns=before.st_atime_ns, after_ns=after.st_atime_ns)


def opened_regular(fd, what):
    """an opened DEST file must be one regular file of ours with one link: checked on the descriptor, before any read
    (a hard link to an unrelated inode at one of our names is refused unread)"""
    s = os.fstat(fd)
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:
        end(1, "%s is not one regular file of ours with one link (a human looks)" % what)
    return s


def read_small(name, limit, what):
    """DEST/<name>: at most `limit` bytes, read through DEST's descriptor; anything else is rc 1"""
    p = DEST + "/" + name
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
    except OSError as e:
        end(1, "%s cannot be opened as %s (%s; a human looks)" % (p, what, e))
    try:
        k = key(opened_regular(fd, p))
        raw = b""
        while len(raw) <= limit:            # up to limit+1 bytes: one more than it may hold
            b = os.read(fd, limit + 1 - len(raw))
            if not b:
                break
            raw += b
        still(name, fd, k)
    finally:
        os.close(fd)
    if len(raw) > limit:
        end(1, "%s is longer than %d bytes: malformed (a human looks)" % (p, limit))
    return raw, k


def still(name, fd, k):
    """after a read: the descriptor is unchanged AND the name still holds it (a replacement or an edit during the read
    is rc 1)"""
    if key(os.fstat(fd)) != k or key(os.lstat(name, dir_fd=DFD[0])) != k:
        end(1, "%s/%s was replaced or changed while it was read (a human looks)" % (DEST, name))


def hash_file(name):
    """sha256, byte count and identity of DEST/<name>, read through DEST's descriptor"""
    h = hashlib.sha256(); n = 0
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
    try:
        k = key(opened_regular(fd, DEST + "/" + name))
        if HOOK:
            HOOK("in-hash", name)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
        still(name, fd, k)
    finally:
        os.close(fd)
    return h.hexdigest(), n, k


def write_all(fd, data):
    v = memoryview(data)
    while v:
        k = os.write(fd, v); v = v[k:]


def write_small(name, text):
    t = name + ".tmp." + TAG
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
    try:
        write_all(fd, text.encode()); os.fsync(fd)
    finally:
        os.close(fd)
    os.link(t, name, src_dir_fd=DFD[0], dst_dir_fd=DFD[0], follow_symlinks=False)   # never replaces an existing name
    os.unlink(t, dir_fd=DFD[0])


def read_record(n):
    """the per-file record: ('<sha256>', (ino, dev, size, mtime_ns, ctime_ns)); anything malformed is rc 1"""
    shaf = n + ".sha256"
    raw, k = read_small(shaf, 4096, "a record")
    lines = raw.decode("ascii", "replace").splitlines()
    ok = len(lines) == 2 and len(lines[0].split()) == 2 and lines[0].split()[1] == n and len(lines[0].split()[0]) == 64 \
        and all(c in "0123456789abcdef" for c in lines[0].split()[0]) and lines[1].startswith("source-key ") \
        and len(lines[1].split()) == 6 and all(x.isdigit() for x in lines[1].split()[1:])
    if not ok:
        end(1, "%s/%s is empty or malformed (a human looks)" % (DEST, shaf))
    return lines[0].split()[0], tuple(int(x) for x in lines[1].split()[1:]), k


def sums_text():
    return "".join("%s  %s\n" % (pin, n) for _, n, _, pin in FILES)


def dparent(when):
    d = os.fstat(PFD[0])   # recorded, not gating: an mkdir moves its mtime/ctime; nothing here lists or reads it
    say(step="dest-parent", when=when, atime_ns=d.st_atime_ns, mtime_ns=d.st_mtime_ns, ctime_ns=d.st_ctime_ns, ino=d.st_ino)


def walk(path):
    """an O_PATH descriptor for the directory `path`, opened one component at a time from "/" with O_NOFOLLOW through
    the previous component's descriptor: a symlink at any component, or one swapped in mid-walk, refuses (ELOOP or
    ENOTDIR) instead of redirecting. Nothing is read or listed (O_PATH). The path is checked lexically only (read 2:
    no realpath(), which would stat a link's target before the walk refuses it)"""
    parts = path.strip("/").split("/")
    if not path.startswith("/") or path.endswith("/") or any(c in ("", ".", "..") for c in parts):
        end(9, "%s is not a plain absolute path" % path)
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


def descend(base, rel):
    """an O_PATH descriptor for <base>/<rel>, each component of `rel` opened O_NOFOLLOW|O_DIRECTORY through the
    previous one's descriptor (as walk() does from "/"); `base` stays open. Nothing is read or listed (O_PATH)"""
    fd = os.dup(base)
    for c in rel.split("/"):
        try:
            nxt = os.open(c, OPATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        finally:
            os.close(fd)
        fd = nxt
    return fd


def open_sources():
    """SRC_ROOT walked once, each parent descended once from it, each source directory opened through its parent"""
    RFD[0] = walk(SRC_ROOT)
    PAR[""] = RFD[0]
    for sub in SUBDIRS:
        par, _, leaf = sub.rpartition("/")
        if HOOK:
            HOOK("before-open-dir", SRC_ROOT + "/" + sub)
        if par not in PAR:
            PAR[par] = descend(RFD[0], par)
        SFD[sub] = open_dir(PAR[par], leaf, SRC_ROOT + "/" + sub)


def still_src():
    """closing: a fresh walk to SRC_ROOT, each parent descended again, must reach the directory PAR holds, and each
    source directory's name in it must be the directory SFD holds (a tree renamed or rebuilt during the run is rc 1)"""
    fresh = {}
    try:
        try:
            fresh[""] = walk(SRC_ROOT)
            for sub in SUBDIRS:
                par, _, leaf = sub.rpartition("/")
                if par not in fresh:
                    fresh[par] = descend(fresh[""], par)
                a, b = os.fstat(fresh[par]), os.fstat(PAR[par])
                if (a.st_ino, a.st_dev) != (b.st_ino, b.st_dev):
                    end(1, "%s is no longer the directory this run opened (a human looks)" % (SRC_ROOT + "/" + par).rstrip("/"))
                s = os.lstat(leaf, dir_fd=fresh[par])
                o = os.fstat(SFD[sub])
                if (s.st_ino, s.st_dev) != (o.st_ino, o.st_dev):
                    end(1, "%s/%s is no longer the directory this run read (a human looks)" % (SRC_ROOT, sub))
        except OSError as e:
            end(1, "%s: the source tree changed during the run: %s (a human looks)" % (SRC_ROOT, e))
    finally:
        for x in fresh.values():
            os.close(x)


def open_dir(pfd, leaf, path, want=None):
    """the directory `leaf` in the directory `pfd` (= `path`), opened through that descriptor: ours, and, for copy,
    the one just made"""
    fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=pfd)
    s = os.fstat(fd)
    if s.st_uid != UID or (want is not None and (s.st_ino, s.st_dev) != want):
        os.close(fd)
        end(9, "%s is not our directory, the one just checked" % path)
    return fd


def still_dest():
    """closing: a fresh walk to DEST_PARENT reaches the directory PFD holds, and DEST in it is the directory DFD holds
    (a DEST renamed away or replaced during the run is rc 1)"""
    fd = walk(DEST_PARENT)
    try:
        p, q, d = os.fstat(fd), os.fstat(PFD[0]), os.fstat(DFD[0])
        if (p.st_ino, p.st_dev) != (q.st_ino, q.st_dev):
            end(1, "%s is no longer the directory this run opened (a human looks)" % DEST_PARENT)
        try:
            t = os.lstat(LEAF, dir_fd=fd)
        except FileNotFoundError:
            end(1, "%s is gone: the directory this run wrote is no longer at DEST (a human looks)" % DEST)
        if (t.st_ino, t.st_dev) != (d.st_ino, d.st_dev):
            end(1, "%s is no longer the directory this run read and wrote (a human looks)" % DEST)
    finally:
        os.close(fd)


def lock(mode):
    """one instance at a time, held for the process lifetime: copy creates the lock; verify needs it (writes nothing)"""
    p = DEST + "/" + LOCKNAME
    if mode == "copy":
        lk = os.open(LOCKNAME, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
    else:
        try:
            lk = os.open(LOCKNAME, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=DFD[0])
        except OSError as e:
            end(1, "%s cannot be opened (%s): verify creates nothing; a human looks" % (p, e))
    opened_regular(lk, p)
    try:
        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in (errno.EAGAIN, errno.EACCES):
            end(9, "another instance holds %s (%s)" % (p, e))
        end(9, "lockf on %s failed: %s" % (p, e))
    say(step="lock", file=p)
    return lk


def read_source(sub, n, size, before, out_open=None, rc=1):
    """one read of a source through its directory's descriptor (O_NOATIME, never followed): its key must be pass 1's at
    the open and after the read, and it may not grow past the pin. out_open (copy): called after the open's checks,
    returns the descriptor every byte is also written to (closed here after an fsync); None for the pre-copy hash.
    Returns (sha256, bytes read)"""
    src = SRC_ROOT + "/" + sub + "/" + n
    if HOOK and out_open:
        HOOK("before-open", src)
    fd = os.open(n, os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=SFD[sub])
    try:
        if key(os.fstat(fd)) != key(before[n]):
            end(rc, "%s changed between pass 1 and the open" % src)
        if HOOK and out_open:
            HOOK("after-open", src)
        h = hashlib.sha256(); got = 0
        out = out_open() if out_open else None
        try:
            while True:
                b = os.read(fd, CHUNK)
                if not b:
                    break
                if got + len(b) > size:      # never write past the pin: the partial stays <= size
                    end(rc, "%s grew during the read: more than the pinned %d bytes" % (src, size))
                h.update(b); got += len(b)
                if out is not None:
                    write_all(out, b)
            if out is not None:
                os.fsync(out)
        finally:
            if out is not None:
                os.close(out)
    finally:
        os.close(fd)
    if HOOK and out_open:
        HOOK("after-copy", src)
    after = os.lstat(n, dir_fd=SFD[sub])
    if key(after) != key(before[n]):
        end(rc, "%s: the source changed during the read (before %s, after %s)" % (src, key(before[n]), key(after)))
    atime_check(n, before[n], after, "after-read" if out_open else "after-prehash")
    before[n] = after
    return h.hexdigest(), got


def copy_one(sub, n, size, pin, before):
    src, final = SRC_ROOT + "/" + sub + "/" + n, DEST + "/" + n
    part, shaf = n + ".partial." + TAG, n + ".sha256"
    for q in (n, shaf):
        try:
            os.lstat(q, dir_fd=DFD[0])
            end(1, "%s/%s exists in a fresh DEST: another instance; a human looks" % (DEST, q))
        except FileNotFoundError:
            pass
    made = {}

    def mkpart():
        out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640, dir_fd=DFD[0]); WROTE[0] = True
        ps = os.fstat(out); made["k"] = (ps.st_ino, ps.st_dev)   # the partial this process wrote
        return out
    src_sha, copied = read_source(sub, n, size, before, mkpart)
    pkey = made["k"]
    after = before[n]
    if copied != size:
        end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
    if src_sha != pin:                  # backs the pre-copy hash: the same bytes, read again under the same key
        end(1, "%s: sha256 %s differs from the committed pin %s at the copy" % (src, src_sha, pin))
    if HOOK:
        HOOK("before-verify", DEST + "/" + part)
    dst_sha, dst_n, dkey = hash_file(part)
    if dst_sha != src_sha or dst_n != size or dkey[:2] != pkey:
        end(1, "%s/%s: CFS copy %s (%d bytes) differs from the source %s" % (DEST, part, dst_sha, dst_n, src_sha))
    say(step="verified", file=n, sha256=src_sha)   # a dead pipe ends the process here, before any final name
    write_small(shaf, "%s  %s\nsource-key %d %d %d %d %d\n" % ((src_sha, n) + key(after)))
    if HOOK:
        HOOK("before-link", DEST + "/" + part)
    q = os.lstat(part, dir_fd=DFD[0])
    if (q.st_ino, q.st_dev) != pkey or not stat.S_ISREG(q.st_mode):
        end(1, "%s/%s is not the partial this process wrote and verified (a human looks)" % (DEST, part))
    try:
        os.link(part, n, src_dir_fd=DFD[0], dst_dir_fd=DFD[0], follow_symlinks=False)   # never replaces a final
    except FileExistsError:
        end(1, "%s exists: another instance finished this file; a human looks" % final)
    os.unlink(part, dir_fd=DFD[0])
    if HOOK:
        HOOK("after-link", final)
    try:
        got, got_n, gkey = hash_file(n)      # the final, re-read after the link: the pin, its size, the verified inode
        ok = got == pin and got_n == size and gkey[:2] == pkey
    except Stop:
        ok = False
    if not ok:
        q = os.lstat(n, dir_fd=DFD[0])
        if (q.st_ino, q.st_dev) == pkey:     # our verified inode, changed after its link: withdrawn
            os.unlink(n, dir_fd=DFD[0])
            end(1, "%s changed after its link: withdrawn (unlinked); a human looks" % final)
        end(1, "%s is not the verified copy after its link (a human looks)" % final)
    say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=got)


def verify_one(sub, n, size, pin, before):
    src, final = SRC_ROOT + "/" + sub + "/" + n, DEST + "/" + n
    if HOOK:
        HOOK("before-verify-one", src)
    if key(os.lstat(n, dir_fd=SFD[sub])) != key(before[n]):
        end(1, "%s changed since pass 1 (a human looks)" % src)
    want, rec_key, kr = read_record(n)
    if want != pin:
        end(1, "%s: its record %s is not the pin %s (a human looks)" % (n, want, pin))
    if rec_key != key(before[n]):
        end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[n]), rec_key))
    got, got_n, kf = hash_file(n)
    if got != want or got_n != size:
        end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
    say(step="verify-ok", file=n, sha256=want)
    return kf, kr       # the keys of the DESCRIPTORS read: the closing check compares the names against these


def main(mode):
    say(step="start", mode=mode, host=os.uname()[1], pid=os.getpid(), src=SRC_ROOT, dest=DEST, files=len(FILES), bytes=TOTAL)
    try:
        open_sources()
    except OSError as e:
        end(9, "%s: %s" % (SRC_ROOT, e))
    before = {}
    for sub, n, size, pin in FILES:       # pass 1: no open, nothing written
        p = SRC_ROOT + "/" + sub + "/" + n
        try:
            s = os.lstat(n, dir_fd=SFD[sub])
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != UID or s.st_nlink != 1 or s.st_size != size:
            end(9, "%s: mode %o uid %d nlink %d size %d, expected regular, uid %d, nlink 1, %d"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, UID, size))
        before[n] = s
        say(step="pass1", file=n, size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    if mode == "copy":
        for sub, n, size, pin in FILES:   # pass 2: every source against its pin BEFORE DEST exists (rc 9, nothing written)
            got, got_n = read_source(sub, n, size, before, rc=9)
            if got_n != size or got != pin:
                end(9, "%s/%s/%s: sha256 %s (%d bytes) differs from the committed pin %s (%d bytes); nothing written"
                    % (SRC_ROOT, sub, n, got, got_n, pin, size))
            say(step="prehash", file=n, sha256=got)
    try:
        PFD[0] = walk(DEST_PARENT)
    except OSError as e:
        end(9, "%s: %s" % (DEST_PARENT, e))
    dparent("before")
    try:
        os.lstat(LEAF, dir_fd=PFD[0]); there = True
    except FileNotFoundError:
        there = False
    if mode == "copy":
        if there:
            end(9, "%s exists: copy needs a fresh DEST (there is no resume; a human looks)" % DEST)
        os.mkdir(LEAF, 0o750, dir_fd=PFD[0]); WROTE[0] = True
        made = os.lstat(LEAF, dir_fd=PFD[0])
        DFD[0] = open_dir(PFD[0], LEAF, DEST, (made.st_ino, made.st_dev))
        say(step="dest", state="created")
    else:
        if not there:
            end(9, "%s does not exist: nothing to verify" % DEST)
        DFD[0] = open_dir(PFD[0], LEAF, DEST)
        say(step="dest", state="exists (verify)")
    lk = lock(mode)
    if mode == "copy":
        for sub, n, size, pin in FILES:
            copy_one(sub, n, size, pin, before)
        write_small(SUMSNAME, sums_text())
    # verify (and copy, on what it just wrote): exactly the 20 names, each final and record re-read, the sums file
    want = sorted([n for _, n, _, _ in FILES] + [n + ".sha256" for _, n, _, _ in FILES] + [SUMSNAME, LOCKNAME])
    got = sorted(os.listdir(DFD[0]))     # our own DEST only, through its descriptor
    if got != want:
        end(1, "%s holds %s, not exactly the copy's %d names (a human looks)" % (DEST, sorted(set(got) ^ set(want)), len(want)))
    seen = {n: verify_one(sub, n, size, pin, before) for sub, n, size, pin in FILES}
    raw, ks = read_small(SUMSNAME, 4096, "the sums file")
    if raw.decode("ascii", "replace") != sums_text():
        end(1, "%s/%s is not the expected 9 lines (a human looks)" % (DEST, SUMSNAME))
    if HOOK:
        HOOK("before-reverify", DEST)
    # the closing check: the same names, each still the descriptor that was read, and DEST still this directory
    if sorted(os.listdir(DFD[0])) != want or key(os.lstat(SUMSNAME, dir_fd=DFD[0])) != ks or any(
            (key(os.lstat(n, dir_fd=DFD[0])), key(os.lstat(n + ".sha256", dir_fd=DFD[0]))) != seen[n] for n in seen):
        end(1, "%s changed while it was verified (a human looks)" % DEST)
    still_dest()
    still_src()
    for sub, n, size, pin in FILES:       # the last lstat: every source unchanged (an atime move recorded)
        s = os.lstat(n, dir_fd=SFD[sub])
        if key(s) != key(before[n]):
            end(1, "%s changed after the %s" % (n, mode))
        atime_check(n, before[n], s, "end")
        say(step="source-after", file=n, size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    os.close(lk)
    end(0, "mode=%s files=9 bytes=%d atime_moved=%d" % (mode, TOTAL, ATIME_MOVED[0]))


def run():
    if sys.argv[1:] not in (["copy"], ["verify"]):
        print("CFS-F1COPY FAIL usage: python3 -I -B -S - copy|verify", flush=True)
        sys.exit(2)
    try:
        main(sys.argv[1])
        rc, msg = 1, "main returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except BrokenPipeError:
        os._exit(1)                        # the ssh pipe is gone: nothing can be reported; stop at once
    except OSError as e:
        rc, msg = 9, "%s: %s" % (type(e).__name__, e)   # 9 if nothing was written, else 1 (below)
    if rc == 9 and WROTE[0]:
        rc = 1
    try:
        print("CFS-F1COPY %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
