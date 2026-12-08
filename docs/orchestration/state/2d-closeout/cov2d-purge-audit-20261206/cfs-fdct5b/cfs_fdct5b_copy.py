"""cov2d CFS copy of the fd-ct-5b run-period inputs (the director's ruling of 2026-12-07,
../atrisk-listing/director-ruling-20261207.txt; up to 40 GB): the 20 files of /pscratch/sd/j/josephrb/fd-ct-5b-20261030/{dumps,merged}/ (15,932,943,152 B; inputs the
planned per-event rerun must read; no off-scratch copy) to /global/cfs/cdirs/m3246/josephrb/fd-ct-5b-20261030-inputs-20261207/
{dumps,merged}/. It is the set-1 copy (../cfs-set1/cfs_set1_copy.py a2ea1ede) with: the 20 sources in two subdirectories,
each pinned by size and mtime_ns (the 12-07 at-risk listing) and by sha256 (eavail139's committed 12-01 inventory); the
source sha256 must equal the pin before any final name is taken; a 40 GB cap; new names.
Run on a Perlmutter login node by connect_cfs_fdct5b.sh: `python3 -I -B -S -` with this file on stdin. None of these 20
is a cov2d-protected path or under or above one. eavail139's binding-3 submit record (binding3/receipts/submit-20261206/atime.txt)
holds a purge-age stat of 8 of them; every source is opened by exact path only (no source directory is listed).
SOURCE ATIMES: unchanged by intent (every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback); a move is RECORDED
(step "atime-moved", before and after) and counted in the final line, NOT fatal (as in set 1: integrity is carried by
the sha256). A change of ino, dev, size, mtime or ctime is fatal.
ONE INSTANCE, AND SAFE IF THE LOCK IS NOT HONOURED: an exclusive fcntl lock on DEST/.cfs-fdct5b.lock is held for the process
lifetime and is the first refusal (a second instance exits 9, or 1 if it wrote something). The copy does not rely on it:
each process writes its own `<name>.partial.<host>.<pid>` (O_CREAT|O_EXCL) and its own record temp name, so no instance
can truncate another's file; a final name is taken with os.link(partial, final) then unlink(partial), never a rename,
so an existing final is never replaced (EEXIST is rc 1, "another instance finished this file"); before each file, the
leftover `<name>.partial*` and record temp files of earlier or other instances in its subdirectory are removed by exact
listed names and logged (an orphan whose partial is removed fails at its own verify or link). A heartbeat line every
PROGRESS_EVERY (256 MiB) read (copy, verify, resume re-hash) and a "verified" line before the record and the link make a
dead ssh pipe end the process (BrokenPipeError) before it can take a final name.
ATTACHED AND RESUMABLE: a drop leaves only partial files or verified finals. Each final's record `<name>.sha256` holds
two lines: `<sha256>  <name>` and `source-key <ino> <dev> <size> <mtime_ns> <ctime_ns>`. A rerun skips a final only if it
is a regular file whose re-hash equals the record and the pin (the record a regular file of at most 4096 bytes, checked
by lstat before it is opened) AND the source's current key equals the recorded key; anything else is rc 1 ("a human
looks"), and a final is never overwritten. Nothing gets its final name unless source sha256 == pin == CFS sha256. A
second launch over complete finals is the from-disk verification: 20 resume-skips and DONE.
Steps: pass 1 lstat of all 20 (regular, ours, nlink 1, size and mtime_ns equal to the pins, own realpath; any mismatch
exits 9 before anything is written); DEST_PARENT must be a directory and its own realpath (its lstat is recorded before
and at the end, not gating); DEST made (or, on a resume, our own directory); the lock; the two subdirectories, both checked before either is made (each our own directory on a resume); per file:
copy with a streaming sha256 -> fsync -> source lstat again -> the sha256 against the pin -> re-read the CFS partial and
hash it -> equal: the "verified" line, write the record, link the partial to the final name, unlink the partial; then a
last lstat of all 20 and SOURCE.SHA256SUMS. Each source's size, inode, device, mtime, ctime and atime are printed in pass
1 (step pass1) and at the end (step source-after). The last stdout line is `CFS-FDCT5B DONE files=20 bytes=15932943152
atime_moved=<n>` or `CFS-FDCT5B FAIL <reason>`; an uncaught OSError prints `CFS-FDCT5B FAIL <type: message>`.
Exit 0 = done; 9 = stopped before writing anything (an uncaught OSError too); 1 = stopped after (a partial or the last
state is left)."""
import errno, fcntl, hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
PROGRESS_EVERY = 256 << 20  # a heartbeat line every 256 MiB read
UID = os.getuid()          # the owner the 20 sources and DEST must have
# (path under SRC_DIR, size bytes, mtime_ns) from the 12-07 at-risk listing (listing-20261207T224313Z), sha256 from
# eavail139's inventory run-20261201/inventory.jsonl; the test checks every row against both committed records
FILES = [
    ('dumps/lat_ALL.npz', 1548311762, 1793350302000000000,
     '6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f'),
    ('dumps/lat_ALL_bkg.npz', 28494515, 1793350304000000000,
     'a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef'),
    ('dumps/lat_PA.npz', 799215024, 1793349986000000000,
     'b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3'),
    ('dumps/lat_PA_bkg.npz', 14310842, 1793349987000000000,
     '5742f52b42b3d215711602bc1a12703c924544d3f98eacb0908b38917fb54cc8'),
    ('dumps/lat_PB.npz', 478955123, 1793349853000000000,
     '33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f'),
    ('dumps/lat_PB_bkg.npz', 8936843, 1793349853000000000,
     '842622acf2b399205f189e0ba3605cfac4ddcd889ecd081212115289a54736ca'),
    ('dumps/lat_PC.npz', 270149780, 1793349757000000000,
     '1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2'),
    ('dumps/lat_PC_bkg.npz', 5363360, 1793349758000000000,
     '69c3114448d8e69dbe30915cbae3b98cb5aeb852e125018ed787af52e607e6d5'),
    ('dumps/nn_ALL.npz', 1548311762, 1793349868000000000,
     '6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f'),
    ('dumps/nn_PA.npz', 799215024, 1793349705000000000,
     'b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3'),
    ('dumps/nn_PB.npz', 478955123, 1793349627000000000,
     '33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f'),
    ('dumps/nn_PC.npz', 270149780, 1793349586000000000,
     '1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2'),
    ('merged/runEventLoopOmniFold_5D_ALL_zero.root', 4841279316, 1793349376000000000,
     'd44966d21727ade9dc7e7dac9c8a9130c29311f37734fa56d89f3f3a12518e72'),
    ('merged/runEventLoopOmniFold_5D_ALL_zero.root.json', 3788, 1793349438000000000,
     '4b1b7ff0333a2b16f3185c1841190f0c7deb73429657e8c556b6c11d956db9be'),
    ('merged/runEventLoopOmniFold_5D_PA_zero.root', 2489987585, 1793349373000000000,
     'a9be297e071affd74c8df0b7a7205556eaf12d3082081f4cd8355034ce3359ff'),
    ('merged/runEventLoopOmniFold_5D_PA_zero.root.json', 2364, 1793349432000000000,
     '668c07754a14295fad693cd50d067b8669a3c8ec3b80e1be19e9251ef051ef1a'),
    ('merged/runEventLoopOmniFold_5D_PB_zero.root', 1500873366, 1793349372000000000,
     'ee004a4cd42f552512265d66012825dabb447467a9f072739a8200b56004679b'),
    ('merged/runEventLoopOmniFold_5D_PB_zero.root.json', 1653, 1793349429000000000,
     'f801bd124106aaa41fa0ea6ba93332eb95c5e93046ed1bf8b4d3314b10ac08fd'),
    ('merged/runEventLoopOmniFold_5D_PC_zero.root', 850424490, 1793349371000000000,
     '9fcc8dee823d901f94bcbb018b31f37a3b430fb056cbcd56eec75119a6218129'),
    ('merged/runEventLoopOmniFold_5D_PC_zero.root.json', 1652, 1793349429000000000,
     '1f59e579652f67a6561d82defab0f0edf2dbb8ba9ca6ac591924b7efaae9b02c'),
]
TOTAL = 15932943152
# --- end of the block
DEST = DEST_PARENT + "/fd-ct-5b-20261030-inputs-20261207"
CAP = 40 * 10 ** 9   # the director's ruling: up to 40 GB in total
CHUNK = 8 << 20
TAG = "%s.%d" % (os.uname()[1], os.getpid())   # this process's own partial and temp names
SUBDIRS = ("dumps", "merged")
assert sum(f[1] for f in FILES) == TOTAL <= CAP and len(FILES) == 20 and len(set(f[0] for f in FILES)) == 20
assert all(f[0].count("/") == 1 and f[0].split("/")[0] in SUBDIRS and f[0].split("/")[1] not in ("", ".", "..")
           and len(f[3]) == 64 and all(c in "0123456789abcdef" for c in f[3]) for f in FILES)
assert all(not f[0].split("/")[1].endswith(".sha256") and ".partial" not in f[0].split("/")[1]
           and ".tmp." not in f[0].split("/")[1] for f in FILES)   # never a name the script's own sidecars could take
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


def name(rel):
    return rel.split("/")[1]


def key(s):   # fatal if it changes: identity, size, content times (an atime move alone is recorded, not fatal)
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def atime_check(p, before, after, when):
    if after.st_atime_ns != before.st_atime_ns:
        ATIME_MOVED[0] += 1
        say(step="atime-moved", file=os.path.relpath(p, SRC_DIR), when=when, before_ns=before.st_atime_ns, after_ns=after.st_atime_ns)


def hash_file(p, what):
    h = hashlib.sha256(); n = 0; last = 0
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            end(1, "%s is not a regular file" % p)
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
            if n - last >= PROGRESS_EVERY:
                say(step="progress", file=os.path.relpath(p, DEST if p.startswith(DEST + "/") else SRC_DIR), phase=what, bytes=n); last = n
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
        fd = os.open(shaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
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


def clean(d, prefixes, exact=()):
    """remove leftover partial/temp files of earlier or other instances in directory d, by exact listed names, logged"""
    for x in sorted(os.listdir(d)):
        if x in exact or any(x.startswith(q) for q in prefixes):
            q = d + "/" + x
            s = os.lstat(q)
            if not stat.S_ISREG(s.st_mode):
                end(1, "%s is a leftover name but not a regular file (a human looks)" % q)
            os.unlink(q); WROTE[0] = True
            say(step="removed-leftover", file=os.path.relpath(q, DEST), size=s.st_size, mtime_ns=s.st_mtime_ns)


def dparent(when):
    d = os.lstat(DEST_PARENT)   # recorded, not gating: an mkdir moves its mtime/ctime; nothing here lists or reads it
    say(step="dest-parent", when=when, atime_ns=d.st_atime_ns, mtime_ns=d.st_mtime_ns, ctime_ns=d.st_ctime_ns, ino=d.st_ino)


def main():
    say(step="start", host=os.uname()[1], pid=os.getpid(), src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL)
    before = {}
    uid = UID
    for pl, size, mtime, pin in FILES:     # pass 1: no open, nothing written
        p = SRC_DIR + "/" + pl
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_uid != uid or s.st_nlink != 1 or s.st_size != size or s.st_mtime_ns != mtime:
            end(9, "%s: mode %o uid %d nlink %d size %d mtime %d, expected regular, uid %d, nlink 1, %d, %d"
                % (p, s.st_mode, s.st_uid, s.st_nlink, s.st_size, s.st_mtime_ns, uid, size, mtime))
        if os.path.realpath(p) != p:
            end(9, "%s is not its own realpath" % p)
        before[pl] = s
        say(step="pass1", file=pl, size=s.st_size, uid=s.st_uid, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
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
    lockp = DEST + "/.cfs-fdct5b.lock"   # one instance at a time, held for the process lifetime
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
    # the two subdirectories, under the lock: both checked before either is made
    for sd in SUBDIRS:
        q = DEST + "/" + sd
        if os.path.lexists(q):
            d = os.lstat(q)
            if not stat.S_ISDIR(d.st_mode) or d.st_uid != uid:
                end(9, "%s exists and is not our directory" % q)
    for sd in SUBDIRS:
        q = DEST + "/" + sd
        if not os.path.lexists(q):
            os.mkdir(q, 0o750); WROTE[0] = True
            say(step="dest-subdir", dir=sd, state="created")
    sums = {}
    for pl, size, mtime, pin in FILES:
        n = name(pl); src = SRC_DIR + "/" + pl; dd = DEST + "/" + pl.split("/")[0]
        final, part, shaf = dd + "/" + n, dd + "/" + n + ".partial." + TAG, dd + "/" + n + ".sha256"
        clean(dd, (n + ".partial.", n + ".sha256.tmp."), exact=(n + ".partial",))
        if os.path.lexists(final):        # resume: the final against its record, the source against the recorded key
            fs = os.lstat(final)
            if not stat.S_ISREG(fs.st_mode):
                end(1, "%s exists and is not a regular file (a human looks)" % final)
            if fs.st_nlink != 1:
                end(1, "%s has %d links, not 1 (a human looks)" % (final, fs.st_nlink))
            if not os.path.lexists(shaf):
                end(1, "%s exists without its .sha256 record (a human looks)" % final)
            rs = os.lstat(shaf)                 # a non-regular record is refused by read_record, below
            if stat.S_ISREG(rs.st_mode) and rs.st_nlink != 1:
                end(1, "%s has %d links, not 1 (a human looks)" % (shaf, rs.st_nlink))
            if HOOK:
                HOOK("before-resume", src)
            if key(os.lstat(src)) != key(before[pl]):
                end(1, "%s changed since pass 1 (a human looks)" % src)
            want, rec_key = read_record(shaf, n)
            if want != pin:
                end(1, "%s: its record %s is not the pin %s (a human looks)" % (pl, want, pin))
            if rec_key != key(before[pl]):
                end(1, "%s: the source's key %s is not the recorded %s (a human looks)" % (n, key(before[pl]), rec_key))
            got, got_n = hash_file(final, "resume-rehash")
            if got != want or got_n != size:
                end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
            sums[pl] = want
            say(step="resume-skip", file=pl, sha256=want)
            continue
        fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(src, fl)
        try:
            f = os.fstat(fd)
            if key(f) != key(before[pl]):
                end(1, "%s changed between pass 1 and the open" % src)
            if HOOK:
                HOOK("after-open", src)
            h = hashlib.sha256(); copied = 0; last = 0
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
                    if copied - last >= PROGRESS_EVERY:
                        say(step="progress", file=pl, phase="copy", bytes=copied); last = copied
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
        if src_sha != pin:
            end(1, "%s: sha256 %s differs from the committed pin %s" % (src, src_sha, pin))
        if HOOK:
            HOOK("before-verify", part)
        dst_sha, dst_n = hash_file(part, "verify")
        if dst_sha != src_sha or dst_n != size:
            end(1, "%s: CFS copy %s (%d bytes) differs from the source %s" % (part, dst_sha, dst_n, src_sha))
        say(step="verified", file=pl, sha256=src_sha)   # a dead pipe ends the process here, before any final name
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
        sums[pl] = src_sha
        say(step="copied", file=pl, bytes=copied, sha256=src_sha, cfs_sha256=dst_sha)
    for pl, size, mtime, pin in FILES:     # the last lstat: every source unchanged (an atime move recorded)
        s = os.lstat(SRC_DIR + "/" + pl)
        if key(s) != key(before[pl]):
            end(1, "%s changed after the copy" % pl)
        atime_check(SRC_DIR + "/" + pl, before[pl], s, "end")
        say(step="source-after", file=pl, size=s.st_size, ino=s.st_ino, dev=s.st_dev, mtime_ns=s.st_mtime_ns,
            ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)
    clean(DEST, ("SOURCE.SHA256SUMS.tmp.",))
    write_small(DEST + "/SOURCE.SHA256SUMS", "".join("%s  %s\n" % (sums[pl], pl) for pl, _, _, _ in FILES))
    say(step="sources-after", unchanged=len(FILES), atime_moved=ATIME_MOVED[0])
    dparent("after")
    end(0, "files=20 bytes=%d atime_moved=%d" % (TOTAL, ATIME_MOVED[0]))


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
        print("CFS-FDCT5B %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
