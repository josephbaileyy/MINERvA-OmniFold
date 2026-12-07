"""cov2d CFS copy, set 1 (the director's decision, 2026-12-07): the twelve 2D per-playlist universe event loops
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_<PL>_universes_full.root (171,136,616,965 B;
the only inputs of the protected 2D merge; exposed to purge from 2026-12-09; no other copy) to
/global/cfs/cdirs/m3246/josephrb/universes-2d-per-playlist-20261207/.
Run on a Perlmutter login node by connect_cfs_set1.sh: `python3 -I -B -S -` with this file on stdin. These twelve are
not cov2d-protected and are not read by any protected-atime record; their directory is an ANCESTOR of protected paths,
so it is never listed: each file is opened by exact path only (a path lookup moves no directory atime).
SOURCE ATIMES ARE LEFT UNCHANGED BY INTENT: every source read is O_RDONLY|O_NOATIME|O_NOFOLLOW with no fallback, and each
file's atime is checked after. Nothing is touched to evade the purge; once the CFS copies are verified the pscratch
originals may purge from 12-09, and RPL (i) is told its inputs live on CFS.
ATTACHED AND RESUMABLE (the director's option ii): a dropped session leaves only `<name>.partial` files (or verified
finals). A rerun re-hashes any final already present against its `.sha256` record and skips it only if equal; a
leftover `.partial` is truncated and rewritten. Nothing gets its final name unless source sha256 == CFS sha256.
Steps: pass 1 lstat of all twelve (regular, nlink 1, size and mtime equal to the 11-10 retention stat; any mismatch
exits 9 before anything is written); per file: copy with a streaming sha256 -> fsync -> source lstat again (atime, size,
mtime, ctime, ino unchanged) -> re-read the CFS .partial and hash it -> equal: write <name>.sha256, rename .partial to
the final name; then a last lstat of all twelve sources and SOURCE.SHA256SUMS. The last stdout line is
`CFS-SET1 DONE files=12 bytes=171136616965` or `CFS-SET1 FAIL <reason>`.
Exit 0 = done; 9 = stopped before writing anything; 1 = stopped after (the .partial or the last state is left)."""
import hashlib, json, os, stat, sys, time

# --- environment-bound constants (the test rewrites only this block)
SRC_DIR = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding"
DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"
NOATIME = os.O_NOATIME
HOOK = None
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
assert sum(f[1] for f in FILES) == TOTAL and len(FILES) == 12
WROTE = [False]


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


def end(rc, msg):
    if rc == 9 and WROTE[0]:
        rc = 1
    print("CFS-SET1 %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    sys.exit(rc)


def name(pl):
    return "runEventLoopOmniFold_%s_universes_full.root" % pl


def key(s):
    return (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_atime_ns)


def hash_file(p):
    h = hashlib.sha256(); n = 0
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b); n += len(b)
    finally:
        os.close(fd)
    return h.hexdigest(), n


def write_small(p, text):
    t = p + ".tmp"
    fd = os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640)
    try:
        os.write(fd, text.encode()); os.fsync(fd)
    finally:
        os.close(fd)
    os.rename(t, p)


def main():
    say(step="start", host=os.uname()[1], src=SRC_DIR, dest=DEST, files=len(FILES), bytes=TOTAL)
    before = {}
    for pl, size, mtime in FILES:          # pass 1: no open, nothing written
        p = SRC_DIR + "/" + name(pl)
        try:
            s = os.lstat(p)
        except OSError as e:
            end(9, "lstat %s: %s" % (p, e))
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size != size or int(s.st_mtime) != mtime:
            end(9, "%s: mode %o nlink %d size %d mtime %d, expected regular, nlink 1, %d, %d"
                % (p, s.st_mode, s.st_nlink, s.st_size, int(s.st_mtime), size, mtime))
        if os.path.realpath(p) != p:
            end(9, "%s is not its own realpath" % p)
        before[pl] = s
        say(step="pass1", file=name(pl), size=s.st_size, atime_ns=s.st_atime_ns)
    if os.path.lexists(DEST):
        d = os.lstat(DEST)
        if not stat.S_ISDIR(d.st_mode) or d.st_uid != os.getuid():
            end(9, "%s exists and is not our directory" % DEST)
        say(step="dest", state="exists (resume)")
    else:
        if not os.path.isdir(DEST_PARENT):
            end(9, "no %s" % DEST_PARENT)
        os.mkdir(DEST, 0o750); WROTE[0] = True
        say(step="dest", state="created")
    sums = {}
    for pl, size, mtime in FILES:
        n = name(pl); src = SRC_DIR + "/" + n
        final, part, shaf = DEST + "/" + n, DEST + "/" + n + ".partial", DEST + "/" + n + ".sha256"
        if os.path.lexists(final):        # resume: re-hash what is there against its own record
            if not os.path.isfile(shaf) or os.path.islink(final):
                end(1, "%s exists without its .sha256 record (a human looks)" % final)
            want = open(shaf).read().split()[0]
            got, got_n = hash_file(final)
            if got != want or got_n != size:
                end(1, "%s does not match its .sha256 record (%s, %d bytes)" % (final, got, got_n))
            sums[n] = want
            say(step="resume-skip", file=n, sha256=want)
            continue
        fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW
        fd = os.open(src, fl)
        try:
            f = os.fstat(fd)
            if key(f)[:5] != key(before[pl])[:5]:
                end(1, "%s changed between pass 1 and the open" % src)
            h = hashlib.sha256(); copied = 0
            out = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o640); WROTE[0] = True
            try:
                while True:
                    b = os.read(fd, CHUNK)
                    if not b:
                        break
                    h.update(b); copied += len(b)
                    v = memoryview(b)
                    while v:
                        k = os.write(out, v); v = v[k:]
                os.fsync(out)
            finally:
                os.close(out)
        finally:
            os.close(fd)
        if HOOK:
            HOOK("after-copy", src)
        after = os.lstat(src)
        if key(after) != key(before[pl]):
            end(1, "%s: the source changed or its atime moved during the read (before %s, after %s)"
                % (src, key(before[pl]), key(after)))
        src_sha = h.hexdigest()
        if copied != size:
            end(1, "%s: copied %d bytes, expected %d" % (src, copied, size))
        if HOOK:
            HOOK("before-verify", part)
        dst_sha, dst_n = hash_file(part)
        if dst_sha != src_sha or dst_n != size:
            end(1, "%s: CFS copy %s (%d bytes) differs from the source %s" % (part, dst_sha, dst_n, src_sha))
        write_small(shaf, "%s  %s\n" % (src_sha, n))
        os.rename(part, final)
        sums[n] = src_sha
        say(step="copied", file=n, bytes=copied, sha256=src_sha, cfs_sha256=dst_sha)
    for pl, size, mtime in FILES:          # the last lstat: every source unchanged, atime included
        s = os.lstat(SRC_DIR + "/" + name(pl))
        if key(s) != key(before[pl]):
            end(1, "%s changed after the copy" % name(pl))
    write_small(DEST + "/SOURCE.SHA256SUMS", "".join("%s  %s\n" % (sums[name(pl)], name(pl)) for pl, _, _ in FILES))
    say(step="sources-after", unchanged=len(FILES))
    end(0, "files=12 bytes=%d" % TOTAL)


main()
