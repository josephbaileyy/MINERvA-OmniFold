"""ENSEMBLE staging, connect E (a saul login node): REMOVE the five tape tars from $S/.tape, after connect D (the
flux addendum). The director's terms of 2026-12-08: $S/.tape holds banned bytes (COV2D and G2R in the B-prime
stream tar, IBUCOV-F and G2R in the stage-5 tar), so no job may read it, and the tars go.
Run by connect_ensemble_tape_removal.sh as `env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 <root_6_28>/bin/python3
-I -B -S -` with this file on stdin. No hsi, no tarfile, no write but the unlinks.

WHAT: exactly the 10 names of tables/tape-table.json (each tar and hsi's target <tar>.part.<host>.<pid>, which
fetch_tar linked and never unlinked), in $S/.tape and nowhere else. Nothing else is opened, listed or unlinked.
HOW, in order; any refusal before the first unlink is rc 9 and nothing has changed:
1. O_NOATIME, the namespace, a complete table (5 tars, each with its part name; the 10 names distinct and plain);
   $S and $S/.tape must already exist and be our own directories.
2. The listing of $S/.tape must equal the 10 names exactly. Any other name, or a missing one, refuses.
3. For each tar: both names lstat to ONE regular inode of ours with nlink 2 and the record's size. Its bytes are
   hashed (O_NOATIME, to EOF, inode, size and mtime_ns unchanged across the read) with the record's algorithm (sha256
   for the three cov2d tars, md5 for the two htar tars, against HPSS's hashcreate) and must equal the record. One
   BEFORE row per inode is printed: name, ino, nlink, size, mtime_ns, algorithm, digest.
4. The listing again: unchanged.
5. Only then, per tar: the part name, then the tar name, each re-lstat'ed as the checked inode (with the expected
   nlink) and unlinked by guarded_unlink (B's: under $S, regular, that inode). Neither name may remain.
6. The listing of $S/.tape must be empty. $S/.tape itself is kept (never rmdir, never rm -r).
The last line is `ENS-STAGE-E DONE tars=5 names=10 verified=5 unlinked=10 dir_kept=1` or `ENS-STAGE-E FAIL <reason>`.
0 = done; 9 = stopped before anything was unlinked; 1 = stopped after (a human looks). A rerun after a partial
removal refuses at step 2 (the listing is no longer the 10): by design, a human looks.
Carried byte-identical from connect B (stage_tape_login.py b7d47cb8, lines 26-101: imports, the environment block,
Stop, say, end, guarded_unlink, same, ns_check, own_dir) and its run() with the tag ENS-STAGE-E;
carryover-b7d47cb8.txt is the whole-file diff."""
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


# --- TABLE (generated by make_tape_table.py; the test checks it against tables/tape-table.json)
TABLE = json.loads(r'''{"d_out":"8bad8b2585a9ebddf5e04757a5e79e1822ded508:docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/flux-addendum-20261208/run-20261208T163624Z/d.out","dir":"/pscratch/sd/j/josephrb/ensemble-stage-20261208/.tape","names":["cov2d-protected-20261206.tar","cov2d-protected-20261206.tar.part.login01.1735054","cov2d-protected-stream-20261206.tar","cov2d-protected-stream-20261206.tar.part.login01.1735054","cov2d-stage5-20261207.tar","cov2d-stage5-20261207.tar.part.login13.1418235","f0b.tar","f0b.tar.part.login01.1735054","shared_inputs.tar","shared_inputs.tar.part.login01.1735054"],"records_at":"75cd07c3a2394060338b1e9f77283ff93105b1cf","schema":"tape-removal/1","tars":[{"algo":"sha256","digest":"2df419ff9c781b713f152186df48c5b828dbb4bcc10ab7ae0d82cbd9e71d1ff6","hpss":"/home/j/josephrb/cov2d-protected-hpss-20261206/cov2d-protected-20261206.tar","key":"b","name":"cov2d-protected-20261206.tar","part":"cov2d-protected-20261206.tar.part.login01.1735054","size":153600,"source":{"digest":"docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/protected-hpss-20261206T171351Z/hpss-stdout.txt line 3","part":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/b.out hsi-get b","size":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/tables/stage-tables.json tars.b"}},{"algo":"sha256","digest":"65baa6a1ca09991f0dde14243cafebbd086bf9905dbd79b008da7c42609e61d2","hpss":"/home/j/josephrb/cov2d-protected-stream-20261206/cov2d-protected-stream-20261206.tar","key":"bprime","name":"cov2d-protected-stream-20261206.tar","part":"cov2d-protected-stream-20261206.tar.part.login01.1735054","size":4785049600,"source":{"digest":"docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/hpss-stdout.txt 'stream:' line (read-back EQUAL)","part":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/b.out hsi-get bprime","size":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/tables/stage-tables.json tars.bprime"}},{"algo":"md5","digest":"678b4c4300169eefa5940e368d1f23dc","hpss":"/home/j/josephrb/mnv-at-risk-20261111/shared_inputs.tar","key":"shared","name":"shared_inputs.tar","part":"shared_inputs.tar.part.login01.1735054","size":1564460032,"source":{"digest":"docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hashcreate-shared_inputs.log.txt (HPSS hashcreate)","part":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/b.out hsi-get shared","size":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/tables/stage-tables.json tars.shared"}},{"algo":"md5","digest":"c95d3c2b87639ca09009b628ed396056","hpss":"/home/j/josephrb/mnv-at-risk-20261111/f0b.tar","key":"f0b","name":"f0b.tar","part":"f0b.tar.part.login01.1735054","size":1590736896,"source":{"digest":"docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/hashcreate-f0b.log.txt (HPSS hashcreate)","part":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/b.out hsi-get f0b","size":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/tables/stage-tables.json tars.f0b"}},{"algo":"sha256","digest":"08986cca1b8affbd6a5a9013390809fd0ca7d40f92b7a6a5b614d02482faef37","hpss":"/home/j/josephrb/cov2d-stage5-hpss-20261207/cov2d-stage5-20261207.tar","key":"stage5","name":"cov2d-stage5-20261207.tar","part":"cov2d-stage5-20261207.tar.part.login13.1418235","size":264284160,"source":{"digest":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/flux-addendum-20261208/tables/flux-table.json tar (docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/hpss-20261207T211916Z/hpss-stdout.txt@8079aee5 lines 1, 3 and tar.sha256)","part":"8bad8b2585a9ebddf5e04757a5e79e1822ded508:docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/flux-addendum-20261208/run-20261208T163624Z/d.out hsi-get stage5","size":"docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/flux-addendum-20261208/tables/flux-table.json tar"}}]}''')
# --- end of TABLE
TABLE_S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
N_TARS = 5
ALGOS = {"sha256": hashlib.sha256, "md5": hashlib.md5}


def pair(t, d):
    """both names of one tar: ONE regular inode of ours, nlink 2, the record's size"""
    a, b = os.lstat(d + "/" + t["name"]), os.lstat(d + "/" + t["part"])
    if not (st.S_ISREG(a.st_mode) and st.S_ISREG(b.st_mode)) or not same(a, b) or a.st_nlink != 2 \
            or a.st_uid != os.getuid() or a.st_size != t["size"]:
        end(9, "%s and %s are not one regular inode of ours with nlink 2 and %d bytes (same %s, nlink %d, size %d)"
            % (t["name"], t["part"], t["size"], same(a, b), a.st_nlink, a.st_size))
    return a


def digest(p, algo, s):
    """hash P's bytes to EOF with O_NOATIME; its inode, size and mtime_ns must stay those of S across the read"""
    fd = os.open(p, NOATIME)
    try:
        a = os.fstat(fd)
        h = ALGOS[algo]()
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
    if key(a) != key(s) or key(z) != key(s) or n != s.st_size:
        end(9, "%s changed while it was hashed" % p)
    return h.hexdigest()


def main():
    tars = TABLE["tars"]
    tape = S + "/.tape"
    say(step="start", host=os.uname()[1], pid=os.getpid(), dir=tape, tars=len(tars))
    if not hasattr(os, "O_NOATIME"):
        end(9, "O_NOATIME is not available")
    ns_check("before")
    if TABLE["dir"] != TABLE_S + "/.tape" or len(tars) != N_TARS or not all(t.get("part") for t in tars) \
            or not all(t["algo"] in ALGOS for t in tars):
        end(9, "the table is not complete (dir %s, %d tars, every part name and algorithm known)" % (TABLE["dir"], len(tars)))
    want = sorted([t["name"] for t in tars] + [t["part"] for t in tars])
    if want != TABLE["names"] or len(set(want)) != 2 * N_TARS or any("/" in n or n in (".", "..") for n in want):
        end(9, "the table's names are not %d distinct plain names" % (2 * N_TARS))
    for d in (S, tape):
        if not os.path.lexists(d):
            end(9, "%s does not exist" % d)
        own_dir(d)
    ns_check("after-dir")
    got = sorted(os.listdir(tape))
    say(step="listing", when="before", names=got)
    if got != want:
        end(9, "%s holds %s, not exactly the table's %d names" % (tape, got, len(want)))
    made = {}
    for t in tars:
        s = pair(t, tape)
        h = digest(tape + "/" + t["name"], t["algo"], s)
        say(step="before", tar=t["key"], name=t["name"], part=t["part"], ino=s.st_ino, dev=s.st_dev, nlink=s.st_nlink,
            size=s.st_size, mtime_ns=s.st_mtime_ns, algo=t["algo"], digest=h, expected=t["digest"], equal=h == t["digest"])
        print("BEFORE\t%s\t%d\t%d\t%d\t%d\t%s\t%s" % (t["name"], s.st_ino, s.st_nlink, s.st_size, s.st_mtime_ns,
                                                     t["algo"], h), flush=True)
        if h != t["digest"]:
            end(9, "%s hashes (%s) to %s, not the record's %s: nothing is unlinked" % (t["name"], t["algo"], h,
                                                                                       t["digest"]))
        made[t["key"]] = s
    if HOOK:
        HOOK("after-checks", tape)
    got = sorted(os.listdir(tape))
    if got != want:
        end(9, "%s changed during the checks: %s" % (tape, got))
    for t in tars:
        s = made[t["key"]]
        for n, nlink in ((t["part"], 2), (t["name"], 1)):
            p = tape + "/" + n
            if HOOK:
                HOOK("before-unlink", p)
            cur = os.lstat(p)
            if not same(cur, s) or (cur.st_size, cur.st_mtime_ns) != (s.st_size, s.st_mtime_ns) or cur.st_nlink != nlink:
                end(9 if not WROTE[0] else 1, "%s is no longer the checked inode with nlink %d" % (p, nlink))
            WROTE[0] = True
            if not guarded_unlink(p, s):
                end(1, "%s was not unlinked" % p)
            say(step="unlink", tar=t["key"], file=p, ino=s.st_ino, nlink_before=nlink)
        if os.path.lexists(tape + "/" + t["part"]) or os.path.lexists(tape + "/" + t["name"]):
            end(1, "a name of %s remains after its unlink" % t["name"])
    got = sorted(os.listdir(tape))
    say(step="listing", when="after", names=got)
    if got:
        end(1, "%s still holds %s" % (tape, got[:5]))
    end(0, "tars=%d names=%d verified=%d unlinked=%d dir_kept=1" % (len(tars), len(want), len(made), 2 * len(made)))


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
        print("ENS-STAGE-E %s %s" % ("DONE" if rc == 0 else "FAIL", msg), flush=True)
    except BrokenPipeError:
        os._exit(1)
    sys.exit(rc)


run()
