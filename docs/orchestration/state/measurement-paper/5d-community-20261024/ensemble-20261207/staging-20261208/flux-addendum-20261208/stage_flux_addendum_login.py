"""ENSEMBLE staging ADDENDUM, connect D (a saul login node): ONE tape member into the staged root $S of 2026-12-08.
Run by connect_ensemble_flux_addendum.sh as `<root_6_28>/bin/python3 -I -B -S -` with this file on stdin, under the
login environment (hsi needs HOME and its token); hsi is called by absolute path, htar never.

WHAT (the committed table, make_flux_table.py, from cov2d's stage-5 tape record at 8079aee5): from the HPSS tar
/home/j/josephrb/cov2d-stage5-hpss-20261207/cov2d-stage5-20261207.tar (264,284,160 B, sha256 08986cca), the member
ibucov-f-run2/stage/flux_integral_universes_MEFHC.root (6,396 B, sha256 5eecae84) -> $S/inputs-flux/ (a NEW sibling
directory: $S/inputs/ keeps exactly the names the merged receipt recorded). NO PROTECTED PATH, NO CFS PATH AND NO
ORIGINAL IS OPENED, LISTED OR LSTAT'ED: every byte comes from tape.
HOW: $S, $S/.tape and $S/.partial must already exist as our own directories (the merged staging run made them; this
step never creates $S). The helpers are connect B's (stage_tape_login.py b7d47cb8), carried byte-identical:
`hsi -q "get $S/.tape/<tar>.part.<host>.<pid> : <hpss path>"` (stdin /dev/null; the part name checked absent first),
its exit status and size checked, os.link to $S/.tape/<tar> (the part NAME is kept: hsi made it). ADDED: the whole
tar must hash to the record's sha256 before it is opened. Then Python's tarfile lists EVERY member: the tar must
hold exactly the record's 5 regular members and no link, symlink or other member; the wanted member must be exactly
one regular file of the table's size, its name relative with no "..". It is streamed into an O_EXCL partial,
hashed, fsync'ed, re-read, left 0444 and os.link'ed to its final name (EEXIST is rc 1: nothing is replaced); a final
that exists is accepted only if it re-hashes to the table's sha256. THE RECEIPT (in-process; the director's ruling of
2026-12-08 for this one file): connect C's measure(), carried byte-identical (stage_receipt_login.py bdd3d1cc): a
regular file, 0444, nlink 1, ours, the table's size, read with O_NOATIME to EOF with inode, size and mtime_ns
unchanged; one `RECEIPT<TAB>path<TAB>size<TAB>mtime_ns<TAB>sha256` line; and $S/inputs-flux/ must hold exactly that
one name. NOTHING ELSE IS DELETED. The last stdout line is
`ENS-STAGE-D DONE tars=1 members=1 extracted=<n> resume_skips=<m> receipt=1` or `ENS-STAGE-D FAIL <reason>`.
Exit 0 = done; 9 = stopped before writing anything; 1 = stopped after."""
import base64, hashlib, io, json, os, re, stat as st, subprocess, sys, tarfile, time
from pathlib import PurePosixPath

# --- environment-bound constants (the test rewrites only this block)
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
ROOTS = ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb")
HSI = "/usr/bin/hsi"
HOOK = None
# --- end of the block
TAG = "%s.%d" % (os.uname()[1], os.getpid())
WROTE = [False]
CHUNK = 1 << 22
NOATIME = os.O_RDONLY | getattr(os, "O_NOATIME", 0) | os.O_NOFOLLOW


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
    """unlink PATH only if it lies in a directory under $S and is the inode MADE; otherwise leave it and say so"""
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


def same(a, b):
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def ns_check(when):
    real = os.path.realpath(S)
    name = os.path.basename(S)
    ok = S == ROOTS[0] + "/" + name and re.fullmatch(r"ensemble-stage-[0-9]{8}", name) is not None \
        and real in [r + "/" + name for r in ROOTS]
    if not ok:
        end(9 if not WROTE[0] else 1, "namespace %s (realpath %s) is not ensemble-stage-<date> under %s" % (S, real, ROOTS))
    say(step="namespace", when=when, path=S, realpath=real)


def own_dir(p):
    """create P (0750; parents first, each under $S) or accept it if it is our directory and its own realpath"""
    rs = os.path.realpath(S)
    parts = PurePosixPath(p[len(S):]).parts if p != S else ()
    need = [S] + [S + "/" + "/".join(parts[1:i + 1]) for i in range(1, len(parts))]
    for q in need:
        if not os.path.lexists(q):
            os.mkdir(q, 0o750)
            WROTE[0] = True
            say(step="mkdir", path=q)
        s = os.lstat(q)
        if not st.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or os.path.realpath(q) != rs + q[len(S):]:
            end(9 if not WROTE[0] else 1, "%s is not our own directory" % q)


def rehash(p, size):
    s = os.lstat(p)
    if not st.S_ISREG(s.st_mode) or s.st_size != size:
        return None
    fd = os.open(p, NOATIME)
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


def place(final, size, sha, stream):
    """write STREAM's bytes (a file object, or bytes) to a fresh partial, verify, and link it to FINAL; returns
    'extracted' or 'resume-skip'"""
    if os.path.lexists(final):
        got = rehash(final, size)
        if got != sha:
            end(1, "%s exists and is not the table's file (%s; a human looks)" % (final, got))
        return "resume-skip"
    if isinstance(stream, bytes):
        stream = io.BytesIO(stream)
    part = S + "/.partial/" + os.path.basename(final) + "." + TAG
    fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    WROTE[0] = True
    made = os.fstat(fd)
    h = hashlib.sha256()
    n = 0
    try:
        while True:
            b = stream.read(CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
            v = memoryview(b)
            while v:
                v = v[os.write(fd, v):]
        os.fsync(fd)
        os.fchmod(fd, 0o444)
    finally:
        os.close(fd)
    if h.hexdigest() != sha or n != size:
        guarded_unlink(part, made)
        end(1, "%s: %d bytes, sha256 %s, expected %d, %s" % (final, n, h.hexdigest(), size, sha))
    if HOOK:
        HOOK("before-verify", part)
    got = rehash(part, size)
    if got != sha:
        end(1, "%s re-hashes to %s, not %s (left in place; a human looks)" % (part, got, sha))
    say(step="verified", file=final, sha256=sha)
    if HOOK:
        HOOK("before-link", part)
    if not same(os.lstat(part), made):
        end(1, "%s is no longer the inode this process wrote (left in place; a human looks)" % part)
    try:
        os.link(part, final)
    except FileExistsError:
        end(1, "%s appeared before its link (another instance?); a human looks" % final)
    if not same(os.lstat(final), made):
        end(1, "%s is not the verified inode after the link (nothing unlinked; a human looks)" % final)
    guarded_unlink(part, made)
    return "extracted"


def fetch_tar(key, spec):
    local = S + "/.tape/" + os.path.basename(spec["hpss"])
    if os.path.lexists(local):
        s = os.lstat(local)
        if not st.S_ISREG(s.st_mode) or s.st_size != spec["size"]:
            end(1, "%s exists and is not a regular file of %d bytes (a human looks)" % (local, spec["size"]))
        say(step="tape-reuse", tar=key, path=local, size=s.st_size)
        return local
    part = local + ".part." + TAG
    if HOOK:
        HOOK("before-hsi", part)
    if os.path.lexists(part):
        end(1, "%s exists (a human looks)" % part)
    WROTE[0] = True
    t0 = time.time()
    r = subprocess.run([HSI, "-q", "get %s : %s" % (part, spec["hpss"])], stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail = r.stdout.decode("utf-8", "replace").splitlines()[-5:]
    say(step="hsi-get", tar=key, hpss=spec["hpss"], rc=r.returncode, seconds=round(time.time() - t0, 1), tail=tail)
    if r.returncode != 0:
        end(1, "hsi get %s rc %d" % (spec["hpss"], r.returncode))
    s = os.lstat(part)
    if not st.S_ISREG(s.st_mode) or s.st_size != spec["size"]:
        end(1, "%s: %d bytes, the archiving record says %d (left in place)" % (part, s.st_size, spec["size"]))
    try:
        os.link(part, local)                # the part NAME stays (hsi, not this process, created it: never unlinked)
    except FileExistsError:
        end(1, "%s appeared before its link; a human looks" % local)
    if not same(os.lstat(local), s):
        end(1, "%s is not the size-checked inode after the link; a human looks" % local)
    return local


def check_members(key, tf, rows):
    ms = tf.getmembers()
    kinds = {}
    for m in ms:
        k = "reg" if m.isreg() else "dir" if m.isdir() else "link" if m.islnk() else "sym" if m.issym() else "other"
        kinds[k] = kinds.get(k, 0) + 1
    say(step="tar-members", tar=key, members=len(ms), kinds=kinds)
    if kinds.get("link") or kinds.get("sym"):
        end(1, "%s holds a link or symlink member (%s); nothing is extracted from it" % (key, kinds))
    by = {}
    for m in ms:
        by.setdefault(m.name, []).append(m)
    out = []
    for r in rows:
        nm = r["member"]
        if nm.startswith("/") or ".." in PurePosixPath(nm).parts:
            end(1, "member name %r" % nm)
        got = by.get(nm, [])
        if len(got) != 1 or not got[0].isreg() or got[0].size != r["size"]:
            end(1, "%s: member %s is %s, expected one regular file of %d bytes"
                % (key, nm, [(g.type, g.size) for g in got], r["size"]))
        out.append((r, got[0]))
    return out


# --- TABLE (generated by make_flux_table.py; the test checks it against tables/flux-table.json)
TABLE = json.loads(r'''{"member":{"dest":"/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/flux_integral_universes_MEFHC.root","member":"ibucov-f-run2/stage/flux_integral_universes_MEFHC.root","orig":"/pscratch/sd/j/josephrb/ibucov-f-run2/stage/flux_integral_universes_MEFHC.root","sha256":"5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb","size":6396,"source":"docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/hpss-20261207T211916Z/hpss-stdout.txt@8079aee5 originals.json + pins.sha256 + staged.sha256"},"tar":{"hpss":"/home/j/josephrb/cov2d-stage5-hpss-20261207/cov2d-stage5-20261207.tar","sha256":"08986cca1b8affbd6a5a9013390809fd0ca7d40f92b7a6a5b614d02482faef37","size":264284160,"source":"docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/hpss-20261207T211916Z/hpss-stdout.txt@8079aee5 lines 1, 3 and tar.sha256"}}''')
# --- end of TABLE
TABLE_S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"


def dest(p):
    if not p.startswith(TABLE_S + "/"):
        end(9, "table destination %s is not under %s" % (p, TABLE_S))
    return S + p[len(TABLE_S):]


# --- carried from stage_receipt_login.py bdd3d1cc (measure, lines 66-89)
def measure(p, size):
    s = os.lstat(p)
    if not st.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.getuid() or s.st_size != size \
            or st.S_IMODE(s.st_mode) != 0o444:
        end(1, "%s: mode %o nlink %d uid %d size %d, expected a regular file 0444, nlink 1, uid %d, %d"
            % (p, s.st_mode, s.st_nlink, s.st_uid, s.st_size, os.getuid(), size))
    fd = os.open(p, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        h = hashlib.sha256()
        n = 0
        while True:
            b = os.read(fd, CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
        z = os.fstat(fd)
    finally:
        os.close(fd)
    key = lambda x: (x.st_ino, x.st_dev, x.st_size, x.st_mtime_ns)
    if key(a) != key(s) or key(z) != key(s) or n != size:
        end(1, "%s changed while it was measured" % p)
    return s, h.hexdigest()
# --- end of the carried receipt code


N_TAR_MEMBERS = 5
DEST_DIR = "inputs-flux"


def main():
    tar, mem = TABLE["tar"], TABLE["member"]
    say(step="start", host=os.uname()[1], pid=os.getpid(), dest=S, tars=1, members=1)
    if not (os.path.isfile(HSI) and os.access(HSI, os.X_OK)):
        end(9, "%s is not executable here" % HSI)
    if not hasattr(os, "O_NOATIME"):
        end(9, "O_NOATIME is not available")
    ns_check("before")
    final = dest(mem["dest"])
    if os.path.dirname(final) != S + "/" + DEST_DIR or os.path.basename(final) != os.path.basename(mem["member"]):
        end(9, "the table's destination %s is not $S/%s/<the member's name>" % (final, DEST_DIR))
    for d in (S, S + "/.tape", S + "/.partial"):
        if not os.path.lexists(d):
            end(9, "%s does not exist: this addendum only adds to the staged root of 2026-12-08" % d)
    for d in (S, S + "/.tape", S + "/.partial", S + "/" + DEST_DIR):
        own_dir(d)
    ns_check("after-mkdir")
    local = fetch_tar("stage5", tar)
    got = rehash(local, tar["size"])
    say(step="tar-sha256", tar="stage5", path=local, sha256=got, expected=tar["sha256"], equal=got == tar["sha256"])
    if got != tar["sha256"]:
        end(1, "%s hashes to %s, not the record's %s (left in place; a human looks)" % (local, got, tar["sha256"]))
    with tarfile.open(local, "r:") as tf:
        ms = tf.getmembers()
        if len(ms) != N_TAR_MEMBERS or not all(m.isreg() for m in ms):
            end(1, "the tar holds %d members (%d regular), not the record's %d regular files"
                % (len(ms), sum(m.isreg() for m in ms), N_TAR_MEMBERS))
        [(r, m)] = check_members("stage5", tf, [mem])
        how = place(final, r["size"], r["sha256"], tf.extractfile(m))
    say(step=how, tar="stage5", member=r["member"], file=final, sha256=r["sha256"], provenance=r["source"])
    s, got = measure(final, mem["size"])
    print("RECEIPT\t%s\t%d\t%d\t%s" % (mem["dest"], s.st_size, s.st_mtime_ns, got), flush=True)
    say(step="receipt", path=mem["dest"], size=s.st_size, mtime_ns=s.st_mtime_ns, sha256=got, expected=mem["sha256"],
        equal=got == mem["sha256"])
    if got != mem["sha256"]:
        end(1, "%s re-measures to %s, not %s" % (final, got, mem["sha256"]))
    names = sorted(os.listdir(S + "/" + DEST_DIR))
    if names != [os.path.basename(final)]:
        end(1, "%s/%s holds %s, not exactly %s" % (S, DEST_DIR, names[:5], os.path.basename(final)))
    say(step="exact", dirs=[DEST_DIR])
    end(0, "tars=1 members=1 extracted=%d resume_skips=%d receipt=1" % (how == "extracted", how == "resume-skip"))


def run():
    try:
        main()
        rc, msg = 1, "main returned without a verdict"
    except Stop as e:
        rc, msg = e.rc, e.msg
    except BrokenPipeError:
        os._exit(1)
    except (OSError, RuntimeError, tarfile.TarError) as e:
        rc, msg = 9, "%s: %s" % (type(e).__name__, e)
    except Exception as e:
        rc, msg = 1, "%s: %s" % (type(e).__name__, e)
    if rc == 9 and WROTE[0]:
        rc = 1
    try:
        print("ENS-STAGE-D %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
