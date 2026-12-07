"""cov2d CFS copy, set 2 (DECISION-20261207-cfs-copy-three-sets.md; the director's set-2 source ruling of 2026-12-07): the
protected 2D merge's exact bytes (171,117,087,867 B, sha256 220c479e...) to
/global/cfs/cdirs/m3246/josephrb/universes-2d-merge-20261207/, read from tier3-design's 12-02 STAGE COPY
/pscratch/sd/j/josephrb/ibucov-f-run2/stage/runEventLoopOmniFold_MEFHC_universes_full.root, not from protected path 7.
The stage copy is not cov2d-protected and nothing here names path 7: the copy is proven to be path 7's bytes by its
streamed sha256 equal to PIN (path 7's sha256 in stageF/methods/re2/run/partb_readout/preflight/inputs.stat:2).
Run on a Perlmutter login node by connect_cfs_set2.sh: `python3 -I -B -S -` with this file on stdin. The stage directory
is never listed: the file is opened by exact path only.
LSTAT GATE (pass 1, before anything is opened or written; a miss exits 9 and is an INCIDENT to the director first): every
component of SRC_DIR is a directory, not a symlink (each lstat'ed, none followed, before any lookup inside it); the source is a regular file, owned by the running uid, nlink 1 (a hard link to path 7 would have nlink 2), the listed size
and mtime (run2-list-20261207T131558Z/raw.tsv), its own realpath (no symlink anywhere on its path), and its inode is not
P7_INO (path 7's inode, inputs.stat:2).
PIN GATE: the streamed source sha256 must equal PIN, else FAIL rc 1 before the verify, the record and the link (an
INCIDENT to the director first; the fallback to a path-7 design is not automatic). A resume refuses a record whose sha256
is not PIN.
SOURCE KEY: a change of ino, dev, size, mtime or ctime between pass 1 and the open, during the stream, or before the link
is rc 1 with no final. An atime move alone is RECORDED (step "atime-moved"), not fatal: the stage copy is not protected.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED (carried from set 1): an exclusive fcntl lock on DEST/.cfs-set2.lock;
each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp name; a final name is
taken with os.link(partial, final) then unlink(partial), never a rename (EEXIST is rc 1); leftover partial and temp files
of other instances are removed by exact listed names of DEST and logged. A heartbeat line every PROGRESS_EVERY (256 MiB)
read and a "verified" line before the record and the link make a dead ssh pipe end the process before a final name.
ATTACHED AND RESUMABLE: a drop leaves only a partial file or a verified final. The final's record `<name>.sha256` holds
`<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns> <ctime_ns>`. A rerun skips a final only if it is a
regular file whose re-hash equals the record, the record's sha256 is PIN, and the source's current key equals the
recorded key; anything else is rc 1 ("a human looks"). A second launch over the complete final is the from-disk
verification (W-B): a resume-skip and DONE.
Steps: pass 1 (the lstat gate); DEST_PARENT must be a directory and its own realpath (lstat recorded before and at the
end, not gating); copy with a streaming sha256 -> fsync -> source lstat (key) -> the pin gate -> re-read the CFS partial
and hash it -> equal: the "verified" line, source lstat (key), write the record, source lstat (key), link, unlink the partial; then a
last lstat of the source and SOURCE.SHA256SUMS. The last stdout line is `CFS-SET2 DONE files=1 bytes=171117087867
sha256=<PIN> atime_moved=<n>` or `CFS-SET2 FAIL <reason>`.
Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/ibucov-f-run2/stage"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
PROGRESS_EVERY = 256 << 20  # a heartbeat line every 256 MiB read
UID = os.getuid()          # the owner the source and DEST must have
# (name, size bytes, mtime s) of the stage copy from run2-list-20261207T131558Z/raw.tsv; the test checks this row, PIN and
# P7_INO against their committed records before it rewrites them for its small fixtures
FILES = [("runEventLoopOmniFold_MEFHC_universes_full.root", 171117087867, 1796218097)]
TOTAL = 171117087867
PIN = "220c479efa9751116fd396ea32398de5631f8b755e6b16a94ce090975f011418"   # path 7's sha256 (inputs.stat:2)
P7_INO = 882725391507234642   # path 7's inode (inputs.stat:2): the source must not be it
# --- end of the block
DEST = DEST_PARENT + "/universes-2d-merge-20261207"
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
assert sum(f[1] for f in FILES) == TOTAL and len(FILES) == 1 and len(PIN) == 64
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


def atime_check(p, before, after, when):
    if after.st_atime_ns != before.st_atime_ns:
        ATIME_MOVED[0] += 1
        say(step="atime-moved", file=os.path.basename(p), when=when, before_ns=before.st_atime_ns, after_ns=after.st_atime_ns)


def hash_file(p, what):
    h = hashlib.sha256(); n = 0; last = 0
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file" % p)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
            if n - last >= PROGRESS_EVERY:
                say(step="progress", file=os.path.basename(p), phase=what, bytes=n); last = n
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
    os.rename(t, p)


def read_record(shaf, n):
    """the per-file record: ('<sha256>', (ino, dev, size, mtime_ns, ctime_ns)); anything malformed is rc 1"""
    if not stat.S_ISREG(os.lstat(shaf).st_mode):       # before the open: a FIFO would block it
        end(1, "%s is not a regular file (a human looks)" % shaf)
    try:
        fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        end(1, "%s cannot be opened as a record (%s; a human looks)" % (shaf, e))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file (a human looks)" % shaf)
        raw = b""
        while len(raw) <= 4096:            # up to 4097 bytes: one more than a record may hold
            b = os.read(fd, 4097 - len(raw))
            if not b:
                break
            raw += b
    finally:
        os.close(fd)
    if len(raw) > 4096:
        end(1, "%s is longer than 4096 bytes: malformed (a human looks)" % shaf)
    lines = raw.decode("ascii", "replace").splitlines()
    ok = len(lines) == 2 and len(lines[0].split()) == 2 and lines[0].split()[1] == n and len(lines[0].split()[0]) == 64 \
        and all(c in "0123456789abcdef" for c in lines[0].split()[0]) and lines[1].startswith("source-key ") \
        and len(lines[1].split()) == 6 and all(x.isdigit() for x in lines[1].split()[1:])
    if not ok:
        end(1, "%s is empty or malformed (a human looks)" % shaf)
    return lines[0].split()[0], tuple(int(x) for x in lines[1].split()[1:])


def clean(prefixes, exact=()):
    """remove leftover partial/temp files of earlier or other instances, by exact listed names, each logged"""
    for x in sorted(os.listdir(DEST)):
        if x in exact or any(x.startswith(q) for q in prefixes):
            q = DEST + "/" + x
            s = os.lstat(q)
            if not stat.S_ISREG(s.st_mode):
                end(1, "%s is a leftover name but not a regular file (a human looks)" % q)
            os.unlink(q); WROTE[0] = True
            say(step="removed-leftover", file=x, size=s.st_size, mtime_ns=s.st_mtime_ns)


def dparent(when):
    d = os.lstat(DEST_PARENT)   # recorded, not gating: an mkdir moves its mtime/ctime; nothing here lists or reads it
    say(step="dest-parent", when=when, atime_ns=d.st_atime_ns, mtime_ns=d.st_mtime_ns, ctime_ns=d.st_ctime_ns, ino=d.st_ino)


def main():
    say(step="start", host=os.uname()[1], pid=os.getpid(), src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL, pin=PIN)
    before = {}
    uid = UID
    parts = SRC_DIR.strip("/").split("/")   # before any lookup inside SRC_DIR: lstat each component, follow none
    for i in range(1, len(parts) + 1):
        q = "/" + "/".join(parts[:i])
        try:
            cs = os.lstat(q)
        except OSError as e:
            end(9, "LSTAT GATE: lstat %s: %s (an incident: the director first)" % (q, e))
        if not stat.S_ISDIR(cs.st_mode):
            end(9, "LSTAT GATE: %s is not its own realpath: %s is not a directory (mode %o; an incident: the director first)" % (SRC_DIR, q, cs.st_mode))
    for n, size, mtime in FILES:           # pass 1, the lstat gate: no open, nothing written
        p = SRC_DIR + "/" + n
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "LSTAT GATE: lstat %s: %s (an incident: the director first)" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != uid or s.st_nlink != 1 or s.st_size != size or s.st_mtime_ns // 10**9 != mtime:
            end(9, "LSTAT GATE: %s: mode %o uid %d nlink %d size %d mtime %d, expected regular, uid %d, nlink 1, %d, %d"
                " (an incident: the director first)" % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, s.st_mtime_ns // 10**9, uid, size, mtime))
        if s.st_ino == P7_INO:
            end(9, "LSTAT GATE: %s has inode %d, protected path 7's (an incident: the director first)" % (p, s.st_ino))
        if os.path.realpath(p) != p:
            end(9, "LSTAT GATE: %s is not its own realpath (an incident: the director first)" % p)
        before[n] = s
        say(step="pass1", file=n, size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, nlink=s.st_nlink,
            mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    try:
        dp = os.lstat(DEST_PARENT)
    except OSError as e:
        end(9, "no %s (%s)" % (DEST_PARENT, e))
    if not stat.S_ISDIR(dp.st_mode) or os.path.realpath(DEST_PARENT) != DEST_PARENT:
        end(9, "%s is not a directory that is its own realpath" % DEST_PARENT)
    dparent("before")
    if os.path.lexists(DEST):
        d = os.lstat(DEST)
        if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:
            end(9, "%s exists and is not our directory" % DEST)
        say(step="dest", state="exists (resume)")
    else:
        os.mkdir(DEST, 0o750); WROTE[0] = True
        say(step="dest", state="created")
    lockp = DEST + "/.cfs-set2.lock"   # one instance at a time, held for the process lifetime
    try:
        lk = os.open(lockp, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640); WROTE[0] = True
    except FileExistsError:
        lk = os.open(lockp, os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.lockf(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        if e.errno in (errno.EAGAIN, errno.EACCES):
            end(9, "another instance holds %s (%s)" % (lockp, e))
        end(9, "lockf on %s failed: %s" % (lockp, e))
    say(step="lock", file=lockp)
    sums = {}
    for n, size, mtime in FILES:
        src = SRC_DIR + "/" + n
        final, part, shaf = DEST + "/" + n, DEST + "/" + n + ".partial." + TAG, DEST + "/" + n + ".sha256"
        clean((n + ".partial.", n + ".sha256.tmp."), exact=(n + ".partial",))
        if os.path.lexists(final):        # resume: the final against its record and the pin, the source against the recorded key
            fs = os.lstat(final)
            if not stat.S_ISREG(fs.st_mode):
                end(1, "%s exists and is not a regular file (a human looks)" % final)
            if not os.path.lexists(shaf):
                end(1, "%s exists without its .sha256 record (a human looks)" % final)
            want, rec_key = read_record(shaf, n)
            if want != PIN:
                end(1, "%s records %s, not the pin %s (a human looks)" % (shaf, want, PIN))
            if rec_key != key(before[n]):
                end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[n]), rec_key))
            got, got_n = hash_file(final, "resume-rehash")
            if got != want or got_n != size:
                end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
            sums[n] = want
            say(step="resume-skip", file=n, sha256=want)
            continue
        if HOOK:
            HOOK("before-open", src)
        fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW
        fd = os.open(src, fl)
        try:
            f = os.fstat(fd)
            if key(f) != key(before[n]):
                end(1, "%s changed between pass 1 and the open" % src)
            h = hashlib.sha256(); copied = 0; last = 0
            out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640); WROTE[0] = True
            try:
                while True:
                    b = os.read(fd, CHUNK)
                    if not b:
                        break
                    h.update(b); copied += len(b)
                    write_all(out, b)
                    if copied - last >= PROGRESS_EVERY:
                        say(step="progress", file=n, phase="copy", bytes=copied); last = copied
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
        atime_check(src, before[n], after, "after-read")
        before[n] = after
        src_sha = h.hexdigest()
        if copied != size:
            end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
        if src_sha != PIN:
            end(1, "PIN MISMATCH: %s streamed sha256 %s, not the pin %s; no link (an incident: the director first)" % (src, src_sha, PIN))
        say(step="pin", file=n, sha256=src_sha, equal=True)
        if HOOK:
            HOOK("before-verify", part)
        dst_sha, dst_n = hash_file(part, "verify")
        if dst_sha != src_sha or dst_n != size:
            end(1, "%s: CFS copy %s (%d bytes) differs from the source %s" % (part, dst_sha, dst_n, src_sha))
        say(step="verified", file=n, sha256=src_sha)   # a dead pipe ends the process here, before any final name
        if HOOK:
            HOOK("before-record", part)
        s2 = os.lstat(src)
        if key(s2) != key(before[n]):
            end(1, "%s: the source changed after the verify, before the record (before %s, now %s); no record, no link" % (src, key(before[n]), key(s2)))
        write_small(shaf, "%s  %s\nsource-key %d %d %d %d %d\n" % ((src_sha, n) + key(after)))
        if HOOK:
            HOOK("before-link", part)
        s3 = os.lstat(src)
        if key(s3) != key(before[n]):
            end(1, "%s: the source changed after the record, before the link (before %s, now %s); no link" % (src, key(before[n]), key(s3)))
        try:
            os.link(part, final)                # never replaces an existing final (os.rename would)
        except FileExistsError:
            end(1, "%s exists: another instance finished this file; a human looks" % final)
        os.unlink(part)
        sums[n] = src_sha
        say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=dst_sha)
    for n, size, mtime in FILES:           # the last lstat: the source unchanged (an atime move recorded)
        s = os.lstat(SRC_DIR + "/" + n)
        if key(s) != key(before[n]):
            end(1, "%s changed after the copy" % n)
        atime_check(SRC_DIR + "/" + n, before[n], s, "end")
        say(step="source-after", file=n, size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    clean(("SOURCE.SHA256SUMS.tmp.",))
    write_small(DEST + "/SOURCE.SHA256SUMS", "".join("%s  %s\n" % (sums[n], n) for n, _, _ in FILES))
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    end(0, "files=%d bytes=%d sha256=%s atime_moved=%d" % (len(FILES), TOTAL, PIN, ATIME_MOVED[0]))


def run():
    try:
        main()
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
        print("CFS-SET2 %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
