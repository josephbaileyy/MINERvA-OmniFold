"""cov2d: stage the final-members job's run-period member P (GO DIR-GO-PERIODSTAGE-20261210 on LR's PERIOD-STAGE-SPEC.md
44ac9a21, lane/final-members-20261210 @675893f2) into the NEW D=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods.
Order: the tape member first, then files 1-2, then D. Run by period_stage_connect.sh on a saul login node as
`exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -` with this file on stdin.

THE THREE FILES (spec table; sources are cov2d's choice):
  1 lat_ALL.npz      6ca02c3d.. 1548311762  <- /pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_ALL.npz (check_ALL.json files.lat_npz)
  2 lat_ALL_bkg.npz  a52b8069..   28494515  <- /pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_ALL_bkg.npz (files.lat_bkg)
  3 5b_ALL_b-_j-.npz 573effcb..      95555  <- HPSS /home/j/josephrb/mnv-at-risk-20261111/cpl.tar, member
    pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b-_j-.npz: ONE `hsi -q "get <local> : <tar>"` to a fresh
    local name under $S/.partial (stdin /dev/null), the local tar checked against its archive record (3934720 B, md5
    51e7492b..), then Python tarfile (never htar).
THE READ PATH for 1-2 is remote.py 697e3099's stage as carried byte-identical in fs4-stage-nullsF/stage_nullsF_login.py
(46583f54; itself carried from staging-20261208/stage_bank_dtn.py): Stop/say/end, guarded_unlink, CHUNK, refuse,
flags, stage_one, same, own_dir, rehash and run() unchanged except run()'s verdict word. Binding: the 2026-12-01
noatime ruling, pscratch SAFE row (login x pscratch x remote.py stage), /usr/bin/python3 3.6.15 (checked first, rc 9).
Each source is opened by exact name; no source directory is listed. None of the sources, $S or D is EQUAL/UNDER/ABOVE
any of cov2d's 36 protected paths.
WRITES: $S=/pscratch/sd/j/josephrb/period-stage-<8 digits> (own, realpath checked) holds the partials and the local tar
copy; D is created ONLY after all 3 partials re-hash to the table, by os.mkdir (EEXIST = rc 1: D is never reused), and
then gets exactly 3 hard links (os.link: EEXIST = rc 1, a final is never replaced); each partial NAME is unlinked only if
it is the same inode as its final. The local tar copy stays in $S/.partial. NOTHING ELSE IS DELETED. No resume: D or a
partial name already present stops the run.
RECEIPT: D must list exactly the 3 names; per file `RECEIPT<TAB><abs path><TAB><bytes><TAB><mtime_ns><TAB><sha256>` with
os.stat after the chmod and the sha256 re-hashed from D. The last stdout line is
`PERIOD-STAGE DONE files=3 bytes=1576901832 ...` or `PERIOD-STAGE FAIL <reason>`. Exit 0 = done; 9 = stopped before
writing anything; 1 = stopped after."""
import errno, hashlib, json, os, pwd, re, stat as st, subprocess, sys, tarfile, time

# --- environment-bound constants (the test rewrites only this block)
S = "/pscratch/sd/j/josephrb/period-stage-20261210"
ROOTS = ("/pscratch/sd/j/josephrb",)
D = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods"
SRC = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps"
HSI = "/usr/bin/hsi"
HPSS_TAR = "/home/j/josephrb/mnv-at-risk-20261111/cpl.tar"
HOOK = None
PY_WANT = (3, 6, 15)          # login /usr/bin/python3 as measured (noatime probe README: login and compute 3.6.15)
# --- end of the block
TAG = "%s.%d" % (os.uname()[1], os.getpid())
WROTE = [False]


class Stop(Exception):
    def __init__(self, rc, msg):
        Exception.__init__(self, msg)
        self.rc, self.msg = rc, msg


def say(**k):
    k["utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(json.dumps(k, sort_keys=True), flush=True)


def end(rc, msg):
    raise Stop(rc, msg)


def guarded_unlink(path, made):
    """unlink PATH only if it lies directly in a directory under $S and is the inode MADE (a stat of the descriptor
    this process created with O_EXCL); otherwise leave it and say so (cov2d ASK 1)"""
    real_s = os.path.realpath(S)
    parent = os.path.realpath(os.path.dirname(path))
    try:
        cur = os.lstat(path)
    except FileNotFoundError:
        say(step="unlink-refused", file=path, why="gone")
        return False
    if not (parent == real_s or parent.startswith(real_s + "/")) or not st.S_ISREG(cur.st_mode) \
            or (cur.st_dev, cur.st_ino) != (made.st_dev, made.st_ino):
        say(step="unlink-refused", file=path, why="not the inode this process created under $S")
        return False
    os.unlink(path)
    return True


# --- carried from remote.py 697e3099 (877e85ac); changed: `made = os.fstat(fd_out)` added, `guarded_unlink(dst, made)`
CHUNK = 1 << 22
def refuse(msg: str) -> int:
    print(f"REFUSED: {msg}", file=sys.stderr)
    return 9


def flags() -> int:
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise RuntimeError("O_NOATIME is not available on this host")
    return os.O_RDONLY | na | os.O_NOFOLLOW


def stage_one(fl: int, src: str, dst: str, want: str) -> int:
    before = os.lstat(src)              # a link, or anything but a regular file, refuses at the O_NOFOLLOW open/read
    fd_in = os.open(src, fl)
    try:
        try:
            fd_out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            return refuse(f"{dst} exists; nothing is overwritten")
        made = os.fstat(fd_out)
        ok = False
        try:
            h = hashlib.sha256()
            while True:
                b = os.read(fd_in, CHUNK)
                if not b:
                    break
                h.update(b)
                view = memoryview(b)
                while view:
                    view = view[os.write(fd_out, view):]
            os.close(fd_in)
            fd_in = -1
            after = os.lstat(src)
            if h.hexdigest() != want:
                return refuse(f"{src} sha256 {h.hexdigest()} is not {want}; {dst} removed")
            if after.st_atime_ns != before.st_atime_ns:
                return refuse(f"{src} atime moved ({before.st_atime_ns} -> {after.st_atime_ns}); {dst} removed")
            os.fchmod(fd_out, 0o444)
            ok = True
        finally:
            os.close(fd_out)
            if not ok:
                guarded_unlink(dst, made)
    finally:
        if fd_in >= 0:
            os.close(fd_in)
    print(f"STAGED\t{src}\t{dst}\t{want}\t{after.st_size}")
    return 0
# --- end of the carried code


def same(a, b):
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def ns_check(when):
    """$S is ROOTS[0]/period-stage-<8 digits> and its realpath (taken first) is that name under ROOTS[0]"""
    real = os.path.realpath(S)
    name = os.path.basename(S)
    ok = S == ROOTS[0] + "/" + name and re.fullmatch(r"period-stage-[0-9]{8}", name) is not None \
        and real == ROOTS[0] + "/" + name
    if not ok:
        end(9 if not WROTE[0] else 1, "namespace %s (realpath %s) is not period-stage-<date> under %s" % (S, real, ROOTS[0]))
    say(step="namespace", when=when, path=S, realpath=real)


def own_dir(p):
    """create P (mode 0750) or accept it if it is our directory and its own realpath under realpath($S)"""
    if not os.path.lexists(p):
        os.mkdir(p, 0o750)
        WROTE[0] = True
        say(step="mkdir", path=p)
    s = os.lstat(p)
    rs = os.path.realpath(S)
    want = rs + p[len(S):]
    if not st.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or os.path.realpath(p) != want:
        end(9 if not WROTE[0] else 1, "%s is not our own directory" % p)


def rehash(p, size):
    s = os.lstat(p)
    if not st.S_ISREG(s.st_mode) or s.st_size != size:
        return None
    fd = os.open(p, flags())
    try:
        h = hashlib.sha256()
        n = 0
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    finally:
        os.close(fd)
    return h.hexdigest() if n == size else None


# --- TABLE (PERIOD-STAGE-SPEC.md 44ac9a21, "The three files")
FILES = [["lat_ALL.npz", 1548311762, "6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f"],
         ["lat_ALL_bkg.npz", 28494515, "a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef"],
         ["5b_ALL_b-_j-.npz", 95555, "573effcbb1f7b350c55fba89fe007066df2dd01dc4ae665d2d55cfbda3192bab"]]
MEMBER = "pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b-_j-.npz"
TAR_BYTES, TAR_MD5 = 3934720, "51e7492bd4631add73e330c51238ffec"   # hpss-20261111 hsi-ls-after.txt:5, hashcreate-cpl.log.txt:1
# --- end of TABLE
TOTAL = 1576901832


def hsi_get(local):
    """ONE hsi get of HPSS_TAR to LOCAL (a fresh name); returns the lstat of what hsi wrote"""
    if os.path.lexists(local):
        end(1, "%s exists before the hsi get" % local)
    pw = pwd.getpwuid(os.getuid())
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": pw.pw_dir, "USER": pw.pw_name}
    r = subprocess.run([HSI, "-q", "get %s : %s" % (local, HPSS_TAR)], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=600)
    say(step="hsi-get", rc=r.returncode, tar=HPSS_TAR, local=local, stderr_tail=r.stderr.decode("utf-8", "replace")[-300:])
    if r.returncode != 0:
        end(1, "hsi get rc %d" % r.returncode)
    s = os.lstat(local)
    if not st.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_size != TAR_BYTES:
        end(1, "%s: mode %o uid %d size %d, expected our regular file of %d" % (local, s.st_mode, s.st_uid, s.st_size, TAR_BYTES))
    h = hashlib.md5()
    with open(local, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    if h.hexdigest() != TAR_MD5:
        end(1, "%s md5 %s is not the archive record %s" % (local, h.hexdigest(), TAR_MD5))
    say(step="tar-verified", local=local, bytes=s.st_size, md5=TAR_MD5)
    return s


def tar_member(local, dst, size, want):
    """stream MEMBER of the local tar into DST (O_EXCL, 0600 -> 0444), hashing as it goes"""
    with tarfile.open(local, "r:") as tf:
        info = tf.getmember(MEMBER)
        if not info.isreg() or info.size != size:
            end(1, "tar member %s: type %r size %d, expected a regular file of %d" % (MEMBER, info.type, info.size, size))
        fd_out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        made = os.fstat(fd_out)
        ok = False
        try:
            h = hashlib.sha256()
            src = tf.extractfile(info)
            while True:
                b = src.read(CHUNK)
                if not b:
                    break
                h.update(b)
                view = memoryview(b)
                while view:
                    view = view[os.write(fd_out, view):]
            if h.hexdigest() != want:
                end(1, "tar member sha256 %s is not %s; %s removed" % (h.hexdigest(), want, dst))
            os.fchmod(fd_out, 0o444)
            ok = True
        finally:
            os.close(fd_out)
            if not ok:
                guarded_unlink(dst, made)
    return 0


def main():
    assert len(FILES) == 3 and sum(b[1] for b in FILES) == TOTAL and len({b[0] for b in FILES}) == 3
    if tuple(sys.version_info[:3]) != PY_WANT:
        end(9, "python %s is not the measured login %s" % (sys.version_info[:3], PY_WANT))
    say(step="start", host=os.uname()[1], pid=os.getpid(), src=SRC, tape=HPSS_TAR + "#" + MEMBER, dest=D,
        files=len(FILES), bytes=TOTAL, python=".".join(map(str, sys.version_info[:3])))
    ns_check("before")
    c = os.lstat(SRC)
    if not st.S_ISDIR(c.st_mode) or os.path.realpath(SRC) != SRC:
        end(9, "%s is not a directory that is its own realpath" % SRC)
    for n, size, _sha in FILES[:2]:            # pass 1: lstat only, nothing written
        s = os.lstat(SRC + "/" + n)
        if not st.S_ISREG(s.st_mode) or s.st_size != size:
            end(9, "%s/%s: mode %o size %d, expected a regular file of %d" % (SRC, n, s.st_mode, s.st_size, size))
        say(step="pass1", file=n, size=s.st_size, mtime_ns=s.st_mtime_ns, atime_ns=s.st_atime_ns)
    dp = os.path.dirname(D)
    p = os.lstat(dp)
    if not st.S_ISDIR(p.st_mode) or p.st_uid != os.getuid() or os.path.realpath(dp) != dp:
        end(9, "%s is not our own directory that is its own realpath" % dp)
    if os.path.lexists(D):
        end(9, "%s exists; D is never reused (a human looks)" % D)
    if not os.path.isfile(HSI):
        end(9, "no %s" % HSI)
    say(step="pass1-dest", parent=dp, dest_absent=True, hsi=HSI)
    for d in (S, S + "/.partial"):
        own_dir(d)
    ns_check("after-mkdir")
    fl = flags()
    parts = {}
    # the tape member first (3.9 MB): an hsi failure stops the run before the 1.5 GB copy
    n, size, sha = FILES[2]
    local = S + "/.partial/cpl.tar." + TAG
    WROTE[0] = True
    hsi_get(local)
    part = S + "/.partial/" + n + "." + TAG
    if os.path.lexists(part):
        end(1, "%s exists" % part)
    tar_member(local, part, size, sha)
    parts[n] = part
    for n, size, sha in FILES[:2]:
        part = S + "/.partial/" + n + "." + TAG
        if os.path.lexists(part):
            end(1, "%s exists" % part)
        WROTE[0] = True
        if stage_one(fl, SRC + "/" + n, part, sha):
            end(1, "stage_one refused %s (its REFUSED line is on stderr)" % n)
        parts[n] = part
    made = {}
    for n, size, sha in FILES:                 # every partial re-hashed from disk before D exists
        made[n] = os.lstat(parts[n])
        if HOOK:
            HOOK("before-verify", parts[n])
        got = rehash(parts[n], size)
        if got != sha:
            end(1, "%s: the partial re-hashes to %s, not %s (left in place; a human looks)" % (parts[n], got, sha))
        say(step="verified", file=n, sha256=sha)
    try:
        os.mkdir(D, 0o750)
    except FileExistsError:
        end(1, "%s appeared during the run; nothing linked (a human looks)" % D)
    say(step="mkdir", path=D)
    for n, size, sha in FILES:
        if HOOK:
            HOOK("before-link", parts[n])
        if not same(os.lstat(parts[n]), made[n]):
            end(1, "%s is no longer the inode that was verified (left in place; a human looks)" % parts[n])
        final = D + "/" + n
        try:
            os.link(parts[n], final)
        except FileExistsError:
            end(1, "%s appeared before its link (another instance?); a human looks" % final)
        f = os.lstat(final)
        if not same(f, made[n]):
            end(1, "%s is not the verified inode after the link (nothing unlinked; a human looks)" % final)
        if HOOK:
            HOOK("before-unlink", parts[n])
        guarded_unlink(parts[n], made[n])
        say(step="linked", file=n, bytes=f.st_size, mode="%o" % st.S_IMODE(f.st_mode), mtime_ns=f.st_mtime_ns)
    names = sorted(os.listdir(D))
    if names != sorted(b[0] for b in FILES):
        end(1, "%s holds %d names, not the 3 (extra %s)" % (D, len(names), sorted(set(names) - {b[0] for b in FILES})[:5]))
    for n, size, sha in FILES:                 # the receipt: every final re-hashed from D
        p = D + "/" + n
        f = os.stat(p)
        got = rehash(p, size)
        if got != sha or st.S_IMODE(f.st_mode) != 0o444:
            end(1, "%s re-hashes to %s / mode %o in the receipt, not %s / 444" % (p, got, st.S_IMODE(f.st_mode), sha))
        print("RECEIPT\t%s\t%d\t%d\t%s" % (p, f.st_size, f.st_mtime_ns, got), flush=True)
    for n, size, _sha in FILES[:2]:
        s = os.lstat(SRC + "/" + n)
        say(step="source-after", file=n, size=s.st_size, mtime_ns=s.st_mtime_ns, atime_ns=s.st_atime_ns)
    left = sorted(os.listdir(S + "/.partial"))
    say(step="end", names=len(names), partial_dir=left[:20])
    end(0, "files=3 bytes=%d" % TOTAL)


def run():
    try:
        main()
        rc, msg = 1, "main returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except BrokenPipeError:
        os._exit(1)
    except (OSError, RuntimeError) as e:
        rc, msg = 9, "%s: %s" % (type(e).__name__, e)
    except Exception as e:                  # anything else: a FAIL line, no traceback
        rc, msg = 1, "%s: %s" % (type(e).__name__, e)
    if rc == 9 and WROTE[0]:
        rc = 1
    try:
        print("PERIOD-STAGE %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
