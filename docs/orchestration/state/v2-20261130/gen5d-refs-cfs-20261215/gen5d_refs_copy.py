"""CFS copy of the 8 gen5d validation references (the director's milestone "gen5d validation refs package", 2026-12-14;
route ruled 2026-12-15: cfs_fdct5b's login route). The 8 files of /pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/
genie/ that gen5d-build.json's validation_references pin (118,998 B; no HPSS or CFS copy: order 3's stage refs.json) go
to the NEW directory /global/cfs/cdirs/m3246/josephrb/gen5d-validation-refs-20261215/.
It is cfs_fdct5b_copy.py (../../2d-closeout/cov2d-purge-audit-20261206/cfs-fdct5b/, sha256 e80c8332, run DONE twice on
2026-12-08) with: the 8 sources flat in one directory, each pinned by size and mtime (whole seconds, as order 3's stage
refs.json recorded them) and by sha256 (gen5d-build.json); two modes instead of a resume; new names.
Run on a Perlmutter login node by connect_gen5d_refs.sh: `python3 -I -B -S - <mode>` with this file on stdin.
MODES (argv[1]):
- copy: DEST must NOT exist (the director, 2026-12-15: a fresh DEST). It is made, every file is copied and verified, and
  SOURCE.SHA256SUMS is written. There is no resume: after a partial copy DEST exists and copy refuses (rc 9); a human looks.
- verify: DEST must exist and hold exactly the copy's 18 names (8 finals, 8 records, SOURCE.SHA256SUMS, the lock). Each
  final is re-read from CFS against its record and the pin, each source key is re-checked, and SOURCE.SHA256SUMS must be
  the expected bytes. It writes nothing.
CFS: the only CFS paths this opens, lists or writes are DEST and the names inside it. DEST_PARENT is lstat'ed (never
opened or listed) and DEST is made in it. None of the 8 sources, DEST or DEST_PARENT is a cov2d-protected path, under one
or above one (the test checks the 36 and the union at M). Login x CFS is banned for PROTECTED reads (the director,
2026-12-01, job 62363884); this script reads no protected path.
SOURCE ATIMES: unchanged by intent (every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback; login x pscratch
read_noatime under root_6_28's python 3.11.14 is SAFE at 2 GiB/39 days: cov2d-noatime-probe-20261201, rev 3.1 table, the
director's lift of 2026-12-01). The 8 sources are not cov2d-protected, so a move is RECORDED (step "atime-moved") and
counted in the final line, NOT fatal: the sha256 carries integrity. A change of ino, dev, size, mtime or ctime is fatal.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED: an exclusive fcntl lock on DEST/.gen5d-refs.lock is held for the
process lifetime. Each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp
name; a final name is taken with os.link(partial, final) then unlink(partial), never a rename, so an existing final is
never replaced (EEXIST is rc 1). A "verified" line before the record and the link makes a dead ssh pipe end the process
(BrokenPipeError) before it can take a final name.
Each final's record `<name>.sha256` holds two lines: `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns>
<ctime_ns>`. Nothing gets its final name unless source sha256 == pin == CFS sha256.
The last stdout line is `CFS-GEN5DREFS DONE mode=<mode> files=8 bytes=118998 atime_moved=<n>` or `CFS-GEN5DREFS FAIL
<reason>`. Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after (a partial or
the last state is left), or a verify mismatch; 2 = usage."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
UID = os.getuid()          # the owner the 8 sources and DEST must have
# (name in SRC_DIR, size bytes, mtime whole seconds) from order 3's stage refs.json (binding-order3/receipts/
# stage-20261212T075510Z/refs.json), sha256 from gen5d-build.json validation_references; the test checks every row
# against both committed records
FILES = [
    ('genie_cv_xsec3d.root', 17220, 1780192066, '13249535e95581ef16462617b776652356d09ae4042f651958b3d644f3fbdfbe'),
    ('genie_cv_xsec_eavailW.root', 5656, 1780948254, 'b01613297e9a7759b50ac7cce0bfa142dfb14f9467c5365383e2d595ec328a10'),
    ('genie_mec_cv_xsec3d.root', 18120, 1780490265, '4787e0b2aa34d5db7e2ed4a1ad9a6617608a4a06836b07c1266a8e49ac310569'),
    ('genie_mec_xsec_eavailW.root', 5665, 1780949049, '99a3ec767a4607d27f9c8d9f8dc282cce78c3b44e8fe98707c6fbbf054533961'),
    ('gibuu_cv_xsec3d.root', 29486, 1780487402, 'e6b9d02f87113a41fdd96221ad09964863ff111263e1e2fda64ca3d8032bc8d6'),
    ('gibuu_cv_xsec_eavailW.root', 5631, 1781027269, '2461bdfdd522d207d9b73804a98cd07b263324bbce07b655c02e0a3088522856'),
    ('nuwro_cv_xsec3d.root', 31202, 1780204791, 'b9e4b801365467c7a38e2c0a18f83898dfe70d49060bcc98ddd4d2a72dd34451'),
    ('nuwro_cv_xsec_eavailW.root', 6018, 1780949064, '86b3da58c2f346dd0899ca80e61a177e60c36ed48db8eb3fded91e990c4f2c50'),
]
TOTAL = 118998
# --- end of the block
DEST = DEST_PARENT + "/gen5d-validation-refs-20261215"
CAP = 10 ** 6        # 1 MB: these are small histogram files
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
LOCKNAME = ".gen5d-refs.lock"
SUMSNAME = "SOURCE.SHA256SUMS"
assert sum(f[1] for f in FILES) == TOTAL <= CAP and len(FILES) == 8 and len(set(f[0] for f in FILES)) == 8
assert all("/" not in f[0] and f[0] not in ("", ".", "..") and f[0].endswith(".root")
           and len(f[3]) == 64 and all(c in "0123456789abcdef" for c in f[3]) for f in FILES)
assert all(not f[0].endswith(".sha256") and ".partial" not in f[0] and ".tmp." not in f[0]
           and f[0] not in (LOCKNAME, SUMSNAME) for f in FILES)   # never a name the script's own sidecars could take
WROTE = [False]
ATIME_MOVED = [0]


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


def read_small(p, limit, what):
    """a regular file of at most `limit` bytes, lstat'ed before the open (a FIFO would block it); else rc 1"""
    if not stat.S_ISREG(os.lstat(p).st_mode):
        end(1, "%s is not a regular file (a human looks)" % p)
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as e:
        end(1, "%s cannot be opened as %s (%s; a human looks)" % (p, what, e))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file (a human looks)" % p)
        raw = b""
        while len(raw) <= limit:            # up to limit+1 bytes: one more than it may hold
            b = os.read(fd, limit + 1 - len(raw))
            if not b:
                break
            raw += b
    finally:
        os.close(fd)
    if len(raw) > limit:
        end(1, "%s is longer than %d bytes: malformed (a human looks)" % (p, limit))
    return raw


def hash_file(p):
    h = hashlib.sha256(); n = 0
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file" % p)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
    finally:
        os.close(fd)
    return h.hexdigest(), n


def write_all(fd, data):
    v = memoryview(data)
    while v:
        k = os.write(fd, v); v = v[k:]


def write_small(p, text):
    t = p + ".tmp." + TAG
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640); WROTE[0] = True
    try:
        write_all(fd, text.encode()); os.fsync(fd)
    finally:
        os.close(fd)
    if os.path.lexists(p):
        end(1, "%s appeared during the run (a human looks)" % p)
    os.link(t, p)                            # never replaces an existing name
    os.unlink(t)


def read_record(shaf, n):
    """the per-file record: ('<sha256>', (ino, dev, size, mtime_ns, ctime_ns)); anything malformed is rc 1"""
    lines = read_small(shaf, 4096, "a record").decode("ascii", "replace").splitlines()
    ok = len(lines) == 2 and len(lines[0].split()) == 2 and lines[0].split()[1] == n and len(lines[0].split()[0]) == 64 \
        and all(c in "0123456789abcdef" for c in lines[0].split()[0]) and lines[1].startswith("source-key ") \
        and len(lines[1].split()) == 6 and all(x.isdigit() for x in lines[1].split()[1:])
    if not ok:
        end(1, "%s is empty or malformed (a human looks)" % shaf)
    return lines[0].split()[0], tuple(int(x) for x in lines[1].split()[1:])


def sums_text():
    return "".join("%s  %s\n" % (pin, n) for n, _, _, pin in FILES)


def dparent(when):
    d = os.lstat(DEST_PARENT)   # recorded, not gating: an mkdir moves its mtime/ctime; nothing here lists or reads it
    say(step="dest-parent", when=when, atime_ns=d.st_atime_ns, mtime_ns=d.st_mtime_ns, ctime_ns=d.st_ctime_ns, ino=d.st_ino)


def lock():
    lockp = DEST + "/" + LOCKNAME   # one instance at a time, held for the process lifetime
    try:
        lk = os.open(lockp, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640); WROTE[0] = True
    except FileExistsError:
        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW)
    if not stat.S_ISREG(os.fstat(lk).st_mode):
        end(9, "%s is not a regular file" % lockp)
    try:
        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in (errno.EAGAIN, errno.EACCES):
            end(9, "another instance holds %s (%s)" % (lockp, e))
        end(9, "lockf on %s failed: %s" % (lockp, e))
    say(step="lock", file=lockp)
    return lk


def copy_one(n, size, pin, before):
    src, final = SRC_DIR + "/" + n, DEST + "/" + n
    part, shaf = final + ".partial." + TAG, final + ".sha256"
    for q in (final, shaf):
        if os.path.lexists(q):
            end(1, "%s exists in a fresh DEST: another instance; a human looks" % q)
    if HOOK:
        HOOK("before-open", src)
    fd = os.open(src, os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        f = os.fstat(fd)
        if key(f) != key(before[n]):
            end(1, "%s changed between pass 1 and the open" % src)
        if HOOK:
            HOOK("after-open", src)
        h = hashlib.sha256(); copied = 0
        out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640); WROTE[0] = True
        try:
            ps = os.fstat(out); pkey = (ps.st_dev, ps.st_ino)   # the partial this process wrote
            while True:
                b = os.read(fd, CHUNK)
                if not b:
                    break
                if copied + len(b) > size:      # never write past the pin: the partial stays <= size
                    end(1, "%s grew during the read: more than the pinned %d bytes" % (src, size))
                h.update(b); copied += len(b)
                write_all(out, b)
            os.fsync(out)
        finally:
            os.close(out)
    finally:
        os.close(fd)
    if HOOK:
        HOOK("after-copy", src)
    after = os.lstat(src)
    if key(after) != key(before[n]):
        end(1, "%s: the source changed during the read (before %s, after %s)" % (src, key(before[n]), key(after)))
    atime_check(n, before[n], after, "after-read")
    before[n] = after
    src_sha = h.hexdigest()
    if copied != size:
        end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
    if src_sha != pin:
        end(1, "%s: sha256 %s differs from the committed pin %s" % (src, src_sha, pin))
    if HOOK:
        HOOK("before-verify", part)
    dst_sha, dst_n = hash_file(part)
    if dst_sha != src_sha or dst_n != size:
        end(1, "%s: CFS copy %s (%d bytes) differs from the source %s" % (part, dst_sha, dst_n, src_sha))
    say(step="verified", file=n, sha256=src_sha)   # a dead pipe ends the process here, before any final name
    write_small(shaf, "%s  %s\nsource-key %d %d %d %d %d\n" % ((src_sha, n) + key(after)))
    if HOOK:
        HOOK("before-link", part)
    q = os.lstat(part)
    if (q.st_dev, q.st_ino) != pkey or not stat.S_ISREG(q.st_mode):
        end(1, "%s is not the partial this process wrote and verified (a human looks)" % part)
    try:
        os.link(part, final)                # never replaces an existing final (os.rename would)
    except FileExistsError:
        end(1, "%s exists: another instance finished this file; a human looks" % final)
    q = os.lstat(final)
    if (q.st_dev, q.st_ino) != pkey:
        end(1, "%s is not the partial this process verified (a human looks)" % final)
    os.unlink(part)
    say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=dst_sha)


def verify_one(n, size, pin, before):
    src, final, shaf = SRC_DIR + "/" + n, DEST + "/" + n, DEST + "/" + n + ".sha256"
    for q in (final, shaf):
        if not os.path.lexists(q):
            end(1, "%s is missing (a human looks)" % q)
        s = os.lstat(q)
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != UID:
            end(1, "%s is not one regular file of ours with one link (a human looks)" % q)
    if HOOK:
        HOOK("before-verify-one", src)
    if key(os.lstat(src)) != key(before[n]):
        end(1, "%s changed since pass 1 (a human looks)" % src)
    want, rec_key = read_record(shaf, n)
    if want != pin:
        end(1, "%s: its record %s is not the pin %s (a human looks)" % (n, want, pin))
    if rec_key != key(before[n]):
        end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[n]), rec_key))
    got, got_n = hash_file(final)
    if got != want or got_n != size:
        end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
    say(step="verify-ok", file=n, sha256=want)


def main(mode):
    say(step="start", mode=mode, host=os.uname()[1], pid=os.getpid(), src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL)
    before = {}
    for n, size, mtime, pin in FILES:     # pass 1: no open, nothing written
        p = SRC_DIR + "/" + n
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != UID or s.st_nlink != 1 or s.st_size != size \
                or s.st_mtime_ns // 10 ** 9 != mtime:
            end(9, "%s: mode %o uid %d nlink %d size %d mtime_ns %d, expected regular, uid %d, nlink 1, %d, %d s"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, s.st_mtime_ns, UID, size, mtime))
        if os.path.realpath(p) != p:
            end(9, "%s is not its own realpath" % p)
        before[n] = s
        say(step="pass1", file=n, size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    try:
        dp = os.lstat(DEST_PARENT)
    except OSError as e:
        end(9, "no %s (%s)" % (DEST_PARENT, e))
    if not stat.S_ISDIR(dp.st_mode) or os.path.realpath(DEST_PARENT) != DEST_PARENT:
        end(9, "%s is not a directory that is its own realpath" % DEST_PARENT)
    dparent("before")
    if mode == "copy":
        if os.path.lexists(DEST):
            end(9, "%s exists: copy needs a fresh DEST (there is no resume; a human looks)" % DEST)
        os.mkdir(DEST, 0o750); WROTE[0] = True
        say(step="dest", state="created")
    else:
        if not os.path.lexists(DEST):
            end(9, "%s does not exist: nothing to verify" % DEST)
        d = os.lstat(DEST)
        if not stat.S_ISDIR(d.st_mode) or d.st_uid != UID:
            end(9, "%s exists and is not our directory" % DEST)
        say(step="dest", state="exists (verify)")
    lk = lock()
    if mode == "copy":
        for n, size, mtime, pin in FILES:
            copy_one(n, size, pin, before)
        write_small(DEST + "/" + SUMSNAME, sums_text())
    else:
        want = sorted([n for n, _, _, _ in FILES] + [n + ".sha256" for n, _, _, _ in FILES] + [SUMSNAME, LOCKNAME])
        got = sorted(os.listdir(DEST))     # our own DEST only
        if got != want:
            end(1, "%s holds %s, not exactly the copy's %d names (a human looks)" % (DEST, sorted(set(got) ^ set(want)), len(want)))
        for n, size, mtime, pin in FILES:
            verify_one(n, size, pin, before)
        if read_small(DEST + "/" + SUMSNAME, 4096, "the sums file").decode("ascii", "replace") != sums_text():
            end(1, "%s/%s is not the expected 8 lines (a human looks)" % (DEST, SUMSNAME))
    for n, size, mtime, pin in FILES:     # the last lstat: every source unchanged (an atime move recorded)
        s = os.lstat(SRC_DIR + "/" + n)
        if key(s) != key(before[n]):
            end(1, "%s changed after the %s" % (n, mode))
        atime_check(n, before[n], s, "end")
        say(step="source-after", file=n, size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    os.close(lk)
    end(0, "mode=%s files=8 bytes=%d atime_moved=%d" % (mode, TOTAL, ATIME_MOVED[0]))


def run():
    if sys.argv[1:] not in (["copy"], ["verify"]):
        print("CFS-GEN5DREFS FAIL usage: python3 -I -B -S - copy|verify", flush=True)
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
        print("CFS-GEN5DREFS %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
