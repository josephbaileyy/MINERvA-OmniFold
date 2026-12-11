"""fs4 T0 fix (ruling A): stage the 4 F-null rho files the T0 entry guard refuses under the forbid root
/pscratch/sd/j/josephrb/s5p-20260926 (a forbid root because it lies ABOVE the protected s5p-20260926/bank_detector;
the 4 files themselves are not among the protected 36) into the fresh $S/ratios/nullsF/, S below.
Run by fs4_stage_connect.sh on a saul login node as
`exec timeout -k 10 600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -` with this file on stdin.

THE READ PATH is remote.py 697e3099's stage as carried byte-identical in the ENSEMBLE staging package's
stage_bank_dtn.py (main, staging-20261208): Stop/say/end, guarded_unlink (cov2d ASK 1), CHUNK, refuse, flags,
stage_one, same, own_dir, rehash and run() are copied from there unchanged (run() changes only its verdict word);
carryover-stage_bank_dtn.txt is the diff and the test recomputes it. The binding is the 2026-12-01 noatime ruling,
pscratch SAFE rows: remote.py stage on login x pscratch (cov2d-noatime-probe-20261201/README.md, ruling item 1),
interpreter /usr/bin/python3 3.6.15 as measured on login (checked first, rc 9).
THE SOURCES: the 4 exact paths of the committed F-null JSONs (docs/orchestration/state/s5p/ratios/nullsF/null-*-F.json,
rho_npz.path and rho_npz.sha256), sizes from staging-20261208 READOUT.txt:19-22. Each is opened by exact name; the
source directory is never listed and nothing else under s5p-20260926 is touched. stage_one refuses on a digest
mismatch or a moved source atime.
WRITES only under $S, which must be fs4-stage-<8 digits> directly under /pscratch/sd/j/josephrb and its own realpath
(taken BEFORE the prefix test). Per file: stage_one copies to $S/.partial/<name>.<host>.<pid> (O_EXCL, left 0444), the
partial is re-read and hashed, then os.link(partial, $S/ratios/nullsF/<name>) (EEXIST is rc 1: a final is never
replaced) and the partial NAME is unlinked only if it is the same inode as the final. NOTHING ELSE IS DELETED. A rerun
skips a final only if it re-hashes to the table; anything else is rc 1. At the end $S/ratios/nullsF is listed (our own
directory) and must hold exactly the 4 names; each final is re-hashed into a `receipt` line.
The last stdout line is `FS4-STAGE-NULLSF DONE files=4 bytes=157927 copied=<n> resume_skips=<m>` or
`FS4-STAGE-NULLSF FAIL <reason>`. Exit 0 = done; 9 = stopped before writing anything; 1 = stopped after."""
import errno, hashlib, json, os, re, stat as st, sys, time

# --- environment-bound constants (the test rewrites only this block)
S = "/pscratch/sd/j/josephrb/fs4-stage-20261210"
ROOTS = ("/pscratch/sd/j/josephrb",)
SRC = "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF"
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
    """$S is ROOTS[0]/fs4-stage-<8 digits> and its realpath (taken first) is that name under ROOTS[0]"""
    real = os.path.realpath(S)
    name = os.path.basename(S)
    ok = S == ROOTS[0] + "/" + name and re.fullmatch(r"fs4-stage-[0-9]{8}", name) is not None \
        and real == ROOTS[0] + "/" + name
    if not ok:
        end(9 if not WROTE[0] else 1, "namespace %s (realpath %s) is not fs4-stage-<date> under %s" % (S, real, ROOTS[0]))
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


# --- TABLE (the committed F-null JSONs' rho_npz rows; sizes from staging-20261208 READOUT.txt:19-22)
NULLSF = json.loads(r'''[["rho-genie_cv-F.npz",37568,"124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b"],["rho-genie_mec-F.npz",37982,"2945a15a54dcf71f7ff495555f3cd0efb6c486232c2ddc18d6bbad46579e09b3"],["rho-nuwro_cv-F.npz",42605,"c5e10bd0edf70b8aced95ab8214630998fd1c903683570be30b85e25c12637fd"],["rho-gibuu_cv-F.npz",39772,"d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491b"]]''')
# --- end of TABLE
TOTAL = 157927


def main():
    assert len(NULLSF) == 4 and sum(b[1] for b in NULLSF) == TOTAL and len({b[0] for b in NULLSF}) == 4
    if tuple(sys.version_info[:3]) != PY_WANT:
        end(9, "python %s is not the measured login %s" % (sys.version_info[:3], PY_WANT))
    say(step="start", host=os.uname()[1], pid=os.getpid(), src=SRC, dest=S + "/ratios/nullsF", files=len(NULLSF),
        bytes=TOTAL, python=".".join(map(str, sys.version_info[:3])))
    ns_check("before")
    c = os.lstat(SRC)
    if not st.S_ISDIR(c.st_mode) or os.path.realpath(SRC) != SRC:
        end(9, "%s is not a directory that is its own realpath" % SRC)
    for n, size, _sha in NULLSF:               # pass 1: lstat only, nothing written
        if "/" in n or n in ("", ".", ".."):
            end(9, "%r is not a plain name" % n)
        s = os.lstat(SRC + "/" + n)
        if not st.S_ISREG(s.st_mode) or s.st_size != size:
            end(9, "%s/%s: mode %o size %d, expected a regular file of %d" % (SRC, n, s.st_mode, s.st_size, size))
        say(step="pass1", file=n, size=s.st_size, mtime_ns=s.st_mtime_ns, atime_ns=s.st_atime_ns)
    for d in (S, S + "/ratios", S + "/ratios/nullsF", S + "/.partial"):
        own_dir(d)
    ns_check("after-mkdir")
    fl = flags()
    copied = skipped = 0
    for n, size, sha in NULLSF:
        src, final = SRC + "/" + n, S + "/ratios/nullsF/" + n
        if os.path.lexists(final):
            got = rehash(final, size)
            if got != sha:
                end(1, "%s exists and is not the table's file (%s; a human looks)" % (final, got))
            skipped += 1
            say(step="resume-skip", file=n, sha256=sha)
            continue
        part = S + "/.partial/" + n + "." + TAG
        WROTE[0] = True
        if stage_one(fl, src, part, sha):
            end(1, "stage_one refused %s (its REFUSED line is on stderr)" % n)
        made = os.lstat(part)               # the inode stage_one created (O_EXCL) and left 0444
        if HOOK:
            HOOK("before-verify", part)
        got = rehash(part, size)
        if got != sha:
            end(1, "%s: the staged partial re-hashes to %s, not %s (left in place; a human looks)" % (part, got, sha))
        say(step="verified", file=n, sha256=sha)
        if HOOK:
            HOOK("before-link", part)
        if not same(os.lstat(part), made):
            end(1, "%s is no longer the inode that was verified (left in place; a human looks)" % part)
        try:
            os.link(part, final)
        except FileExistsError:
            end(1, "%s appeared before its link (another instance?); a human looks" % final)
        f = os.lstat(final)
        if not same(f, made):
            end(1, "%s is not the verified inode after the link (nothing unlinked; a human looks)" % final)
        if HOOK:
            HOOK("before-unlink", part)
        guarded_unlink(part, made)
        copied += 1
        say(step="copied", file=n, bytes=f.st_size, sha256=sha, mtime_ns=f.st_mtime_ns)
    names = sorted(os.listdir(S + "/ratios/nullsF"))
    if names != sorted(b[0] for b in NULLSF):
        extra = sorted(set(names) - {b[0] for b in NULLSF})
        end(1, "%s/ratios/nullsF holds %d names, not the 4 (extra %s)" % (S, len(names), extra[:5]))
    for n, size, sha in NULLSF:                # the receipt: every final re-hashed, plus its source's lstat after
        p = S + "/ratios/nullsF/" + n
        f = os.lstat(p)
        s = os.lstat(SRC + "/" + n)
        say(step="receipt", file=p, sha256=rehash(p, size), want=sha, size=f.st_size, mode="%o" % st.S_IMODE(f.st_mode),
            src_atime_ns=s.st_atime_ns, src_mtime_ns=s.st_mtime_ns)
        if rehash(p, size) != sha:
            end(1, "%s re-hashes off the table in the receipt" % p)
    left = sorted(x for x in os.listdir(S + "/.partial") if any(x.startswith(b[0] + ".") for b in NULLSF))
    say(step="end", names=len(names), partials_left=len(left), partials=left[:20])
    end(0, "files=4 bytes=%d copied=%d resume_skips=%d" % (TOTAL, copied, skipped))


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
        print("FS4-STAGE-NULLSF %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
