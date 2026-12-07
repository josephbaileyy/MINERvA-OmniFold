"""cov2d CFS copy, set 1 (DECISION-20261207-cfs-copy-three-sets.md): the twelve 2D per-playlist universe event loops
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_<PL>_universes_full.root (171,136,616,965 B;
the only inputs of the protected 2D merge; exposed to purge from 2026-12-09; no other copy) to
/global/cfs/cdirs/m3246/josephrb/universes-2d-per-playlist-20261207/.
Run on a Perlmutter login node by connect_cfs_set1.sh: `python3 -I -B -S -` with this file on stdin. These twelve are
not cov2d-protected and are not read by any protected-atime record; their directory is an ANCESTOR of protected paths,
so it is never listed: each file is opened by exact path only (a path lookup moves no directory atime).
SOURCE ATIMES: unchanged by intent (every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback); a move is RECORDED
(step "atime-moved", before and after) and counted in the final line, NOT fatal, because these files are not protected
and integrity is carried by the sha256 (the director's review). A change of ino, dev, size, mtime or ctime is fatal.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED: an exclusive fcntl lock on DEST/.cfs-set1.lock is held for the process
lifetime and is the first refusal (a second instance exits 9, or 1 if it wrote something). The copy does not rely on it:
each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp name, so no instance
can truncate another's file; a final name is taken with os.link(partial, final) then unlink(partial), never a rename,
so an existing final is never replaced (EEXIST is rc 1, "another instance finished this file"); before each file, the
leftover `<name>.partial*` and record temp files of earlier or other instances are removed by exact listed names and
logged (an orphan whose partial is removed fails at its own verify or link). So two live instances can at worst both copy
a file, and only a verified partial of one process becomes a final. A heartbeat line every PROGRESS_EVERY (256 MiB) read
(copy, verify, resume re-hash) and a "verified" line before the record and the link make a dead ssh pipe end the process
(BrokenPipeError) before it can take a final name.
ATTACHED AND RESUMABLE (the director's option ii): a drop leaves only partial files or verified finals. Each final's
record `<name>.sha256` holds two lines: `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns> <ctime_ns>`, the
source state that was hashed. A rerun skips a final only if it is a regular file whose re-hash equals the record (a
regular file of at most 4096 bytes, checked by lstat before it is opened) AND the source's current key equals the
recorded key; anything else is rc 1 ("a human looks"), and a final is never overwritten. Nothing gets its final name
unless source sha256 == CFS sha256. A second launch over complete finals is the from-disk verification: 12 resume-skips
and DONE.
Steps: pass 1 lstat of all twelve (regular, ours, nlink 1, size and mtime equal to the 11-10 retention stat, own
realpath; any mismatch exits 9 before anything is written); DEST_PARENT must be a directory and its own realpath (its
lstat is recorded before and at the end, not gating); per file: copy with a streaming sha256 -> fsync -> source lstat
again -> re-read the CFS partial and hash it -> equal: the "verified" line, write the record, link the partial to the
final name, unlink the partial; then a last lstat of all twelve and SOURCE.SHA256SUMS. Each source's size, inode, device, mtime, ctime and atime are
printed in pass 1 (step pass1) and at the end (step source-after). The last stdout line is `CFS-SET1 DONE files=12 bytes=171136616965
atime_moved=<n>` or `CFS-SET1 FAIL <reason>`; an uncaught OSError prints `CFS-SET1 FAIL <type: message>`.
Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after (a partial or the last
state is left)."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
PROGRESS_EVERY = 256 << 20  # a heartbeat line every 256 MiB read
UID = os.getuid()          # the owner the twelve sources and DEST must have
# (playlist, size bytes, mtime s) from retention-20261110/receipts/session.txt (FOUND univ2d_per_playlist rows);
# the test checks these rows against that record before it rewrites them for its small fixtures
FILES = [
    ("1A", 13967417576, 1783521544), ("1B", 3754793236, 1783489737), ("1C", 7169588316, 1783491073),
    ("1D", 20851499421, 1783499001), ("1E", 17441223965, 1783497653), ("1F", 24243358082, 1783502605),
    ("1G", 20516184032, 1783501371), ("1L", 2004991684, 1783498312), ("1M", 30899666424, 1783509033),
    ("1N", 17753623260, 1783505619), ("1O", 5408394362, 1783501594), ("1P", 7125876607, 1783504062),
]
TOTAL = 171136616965
# --- end of the block
DEST = DEST_PARENT + "/universes-2d-per-playlist-20261207"
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
assert sum(f[1] for f in FILES) == TOTAL and len(FILES) == 12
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


def name(pl):
    return "runEventLoopOmniFold_%s_universes_full.root" % pl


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
    say(step="start", host=os.uname()[1], pid=os.getpid(), src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL)
    before = {}
    uid = UID
    for pl, size, mtime in FILES:          # pass 1: no open, nothing written
        p = SRC_DIR + "/" + name(pl)
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != uid or s.st_nlink != 1 or s.st_size != size or int(s.st_mtime) != mtime:
            end(9, "%s: mode %o uid %d nlink %d size %d mtime %d, expected regular, uid %d, nlink 1, %d, %d"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, int(s.st_mtime), uid, size, mtime))
        if os.path.realpath(p) != p:
            end(9, "%s is not its own realpath" % p)
        before[pl] = s
        say(step="pass1", file=name(pl), size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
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
    lockp = DEST + "/.cfs-set1.lock"   # one instance at a time, held for the process lifetime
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
    for pl, size, mtime in FILES:
        n = name(pl); src = SRC_DIR + "/" + n
        final, part, shaf = DEST + "/" + n, DEST + "/" + n + ".partial." + TAG, DEST + "/" + n + ".sha256"
        clean((n + ".partial.", n + ".sha256.tmp."), exact=(n + ".partial",))
        if os.path.lexists(final):        # resume: the final against its record, the source against the recorded key
            fs = os.lstat(final)
            if not stat.S_ISREG(fs.st_mode):
                end(1, "%s exists and is not a regular file (a human looks)" % final)
            if not os.path.lexists(shaf):
                end(1, "%s exists without its .sha256 record (a human looks)" % final)
            want, rec_key = read_record(shaf, n)
            if rec_key != key(before[pl]):
                end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[pl]), rec_key))
            got, got_n = hash_file(final, "resume-rehash")
            if got != want or got_n != size:
                end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
            sums[n] = want
            say(step="resume-skip", file=n, sha256=want)
            continue
        fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW
        fd = os.open(src, fl)
        try:
            f = os.fstat(fd)
            if key(f) != key(before[pl]):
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
        if key(after) != key(before[pl]):
            end(1, "%s: the source changed during the read (before %s, after %s)" % (src, key(before[pl]), key(after)))
        atime_check(src, before[pl], after, "after-read")
        before[pl] = after
        src_sha = h.hexdigest()
        if copied != size:
            end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
        if HOOK:
            HOOK("before-verify", part)
        dst_sha, dst_n = hash_file(part, "verify")
        if dst_sha != src_sha or dst_n != size:
            end(1, "%s: CFS copy %s (%d bytes) differs from the source %s" % (part, dst_sha, dst_n, src_sha))
        say(step="verified", file=n, sha256=src_sha)   # a dead pipe ends the process here, before any final name
        write_small(shaf, "%s  %s\nsource-key %d %d %d %d %d\n" % ((src_sha, n) + key(after)))
        if HOOK:
            HOOK("before-link", part)
        try:
            os.link(part, final)                # never replaces an existing final (os.rename would)
        except FileExistsError:
            end(1, "%s exists: another instance finished this file; a human looks" % final)
        os.unlink(part)
        sums[n] = src_sha
        say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=dst_sha)
    for pl, size, mtime in FILES:          # the last lstat: every source unchanged (an atime move recorded)
        s = os.lstat(SRC_DIR + "/" + name(pl))
        if key(s) != key(before[pl]):
            end(1, "%s changed after the copy" % name(pl))
        atime_check(SRC_DIR + "/" + name(pl), before[pl], s, "end")
        say(step="source-after", file=name(pl), size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    clean(("SOURCE.SHA256SUMS.tmp.",))
    write_small(DEST + "/SOURCE.SHA256SUMS", "".join("%s  %s\n" % (sums[name(pl)], name(pl)) for pl, _, _ in FILES))
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    end(0, "files=12 bytes=%d atime_moved=%d" % (TOTAL, ATIME_MOVED[0]))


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
        print("CFS-SET1 %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
