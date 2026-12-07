"""Tests of the set-2 CFS copy: cfs_set2_copy.py run locally on a small fixture, and connect_cfs_set2.sh's gates with a
fake ssh. No network, no NERSC.
The copy script under test is a copy whose environment-bound block is rewritten (SRC_DIR, DEST_PARENT, NOATIME=0
because macOS has no O_NOATIME, HOOK, PROGRESS_EVERY, UID, FILES/TOTAL for one small file, PIN = the fixture's sha256,
P7_INO = the inode of a fixture standing for protected path 7); every other byte is the original's. The original block's
FILES row, PIN and P7_INO are first checked against their committed records (run2-list raw.tsv, preflight inputs.stat:2,
the 12-02 staged.txt), and its live values of NOATIME, HOOK, PROGRESS_EVERY and UID are checked statically.
The director's set-2 conditions are cases here: the stage path a symlink or a hard link to path 7 (refused, nothing
read), the file changing size or mtime between the lstat and the end of the stream (FAIL, no link), and a pin mismatch.
usage: /usr/bin/python3 -I -B test_cfs_set2.py [copy.py] [connect.sh]   (exit 0 = all pass)"""
import ast, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cfs_set2_copy.py")
SH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "connect_cfs_set2.sh")
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/receipts/"
LISTING = FD + "connects-20261207/run2-list-20261207T131558Z/raw.tsv"
STAGED = FD + "connects-20261202/stage-20261202T130521Z/staged.txt"
INPUTS = "docs/orchestration/state/2d-closeout/stageF/methods/re2/run/partb_readout/preflight/inputs.stat"
P7 = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
NAME = "runEventLoopOmniFold_MEFHC_universes_full.root"
DESTN = "universes-2d-merge-20261207"
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else " :: " + str(detail)[-1500:]), flush=True)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.isfile(p) else "missing:" + p


def rewrite(src, block):
    s = open(src).read()
    a = s.index(B0) + len(B0); b = s.index(B1)
    t = s[:a] + block + s[b:]
    assert t[:a] == s[:a] and t[a + len(block):] == s[b:]
    return t


# the watch: os.open, os.stat, os.lstat, os.listdir, os.scandir, os.access, os.readlink, builtin open and io.open are
# wrapped. A path is decoded (bytes) and normalised ('..' resolved textually), and a dir_fd call is itself a hit. Every
# call on a path in the case's path-7 fixture directory (any kind, lookups included: realpath goes through os.lstat), and
# every call other than an lstat on a path under SRC_DIR, is appended to the case's hits file as "<kind> <path>". The
# watch's own self-test (below) proves that each wrapper records; the dir_fd call is asserted by its own hit line
# ("open <name>") and the open count is exact (the probe's three plus the script's one open of the source).
WATCH = ("import builtins as _b, io as _io\n_bo = _b.open\n_W = %r\n"
         "def _hit(p, kind, k):\n    q = os.fsdecode(p) if isinstance(p, (bytes, str)) else str(p)\n"
         "    if '..' in q.split('/'):\n        q = os.path.normpath(q)\n"
         "    if k.get('dir_fd') is not None or q == _W or q.startswith(_W + '/') or (kind != 'lstat' and q.startswith(SRC_DIR + '/')):\n"
         "        f = _bo(%r, 'a'); f.write(kind + ' ' + q + '\\n'); f.close()\n"
         "def _wrap(name):\n    f = getattr(os, name)\n    def g(p, *a, **k):\n        _hit(p, name, k); return f(p, *a, **k)\n"
         "    setattr(os, name, g)\n"
         "for _n in ('open', 'stat', 'lstat', 'listdir', 'scandir', 'access', 'readlink'):\n    _wrap(_n)\n"
         "def _bopen(p, *a, **k):\n    _hit(p, 'builtin-open', k); return _bo(p, *a, **k)\n_b.open = _bopen\n_io.open = _bopen\n")


class Case:
    def __init__(self, base, label, size=50000, hook="HOOK = None", progress="2 << 30", uid="os.getuid()", pin=None, p7ino=None,
                 watch=False):
        self.d = os.path.join(base, label); os.makedirs(self.d)
        self.src = os.path.join(self.d, "src"); os.makedirs(self.src)
        self.parent = os.path.join(self.d, "cfs"); os.makedirs(self.parent)
        self.dest = os.path.join(self.parent, DESTN)
        self.srcp = os.path.join(self.src, NAME)
        data = os.urandom(size)
        open(self.srcp, "wb").write(data)
        self.mt = 1796218097
        os.utime(self.srcp, (self.mt + 10 ** 7, self.mt))     # atime far after mtime: no relatime update on read
        self.p7 = os.path.join(self.d, "p7", NAME); os.makedirs(os.path.dirname(self.p7))
        open(self.p7, "wb").write(data); os.utime(self.p7, (self.mt + 10 ** 7, self.mt))   # path 7: the same bytes
        self.size = size
        self.flag = os.path.join(self.d, "hits")
        self.hook, self.progress, self.uid, self.pin, self.p7ino, self.watch = hook, progress, uid, pin, p7ino, watch

    def script(self, files=None):
        f = files if files is not None else [(NAME, self.size, self.mt)]
        pin = self.pin if self.pin is not None else sha(self.srcp if os.path.isfile(self.srcp) else self.p7)
        p7ino = self.p7ino if self.p7ino is not None else os.lstat(self.p7).st_ino
        block = ("SRC_DIR = %r\nDEST_PARENT = %r\nNOATIME = 0\n%s\nPROGRESS_EVERY = %s\nUID = %s\nFILES = %r\nTOTAL = %d\n"
                 "PIN = %r\nP7_INO = %d\n" % (self.src, self.parent,
                                             (WATCH % (os.path.dirname(self.p7), self.flag) if self.watch else "") + self.hook,
                                             self.progress, self.uid, f, sum(x[1] for x in f), pin, p7ino))
        p = os.path.join(self.d, "copy.py")
        open(p, "w").write(rewrite(PY, block))
        return p

    def run(self, files=None, timeout=300):
        p = self.script(files)
        try:
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", "-S", "-"], stdin=open(p), capture_output=True, text=True,
                               timeout=timeout)
        except subprocess.TimeoutExpired:
            return None, "TIMEOUT after %d s" % timeout
        return r.returncode, r.stdout + r.stderr

    def popen(self, stdout):
        p = self.script()
        return subprocess.Popen(["/usr/bin/python3", "-I", "-B", "-S", "-"], stdin=open(p), stdout=stdout,
                                stderr=open(os.path.join(self.d, "popen.err"), "w"))

    def hits(self):
        """the watch's hits since the last call (the file is consumed)"""
        if not os.path.exists(self.flag):
            return []
        h = open(self.flag).read().splitlines(); os.remove(self.flag)
        return h

    def finals(self):
        return sorted(x for x in os.listdir(self.dest)) if os.path.isdir(self.dest) else None

    def dstp(self, ext=""):
        return os.path.join(self.dest, NAME + ext)


def has_partial(f):
    """this process's own partial: <name>.partial.<host>.<pid>"""
    return any(re.match(re.escape(NAME + ".partial.") + r".+\.[0-9]+$", x) for x in f)


def last(o):
    return (o or "").rstrip().splitlines()[-1] if (o or "").strip() else ""


def steps(o):
    return [json.loads(l) for l in (o or "").splitlines() if l.startswith("{")]


def wait_for(p, secs=60):
    t = time.time()
    while not os.path.exists(p) and time.time() - t < secs:
        time.sleep(0.05)
    return os.path.exists(p)


# a HOOK that, at STAGE, creates FLAG and waits (up to 60 s) until REL exists
BLOCK_HOOK = ("def HOOK(stage, p):\n    if stage == %r and not os.path.exists(%r):\n"
              "        open(%r, 'w').close(); t = time.time()\n"
              "        while not os.path.exists(%r) and time.time() - t < 60:\n            time.sleep(0.05)")


def git_show(path):
    return subprocess.run(["git", "-C", REPO, "show", "origin/main:" + path], capture_output=True, text=True, check=True).stdout


def main():
    base = os.path.realpath(tempfile.mkdtemp(prefix="cfs2-test-"))   # /var -> /private/var: the script needs real paths
    try:
        # the live block against the committed records
        src = open(PY).read(); blk = src[src.index(B0):src.index(B1)]
        ns = {"os": os}; exec(blk.replace("os.O_NOATIME", "0"), ns)
        rows = [l.split("\t") for l in git_show(LISTING).splitlines() if l.startswith("E\t")]
        stage = [r for r in rows if r[6] == ns["SRC_DIR"] + "/" + NAME]
        check("the listing holds the stage copy once, a regular file with nlink 1", len(stage) == 1 and stage[0][1] == "f" and stage[0][4] == "1", stage)
        check("FILES is the one row (name, size, mtime s) of the stage copy in run2-list-20261207T131558Z/raw.tsv",
              stage and ns["FILES"] == [(NAME, int(stage[0][2]), int(stage[0][3]) // 10 ** 9)] and ns["TOTAL"] == 171117087867, (ns["FILES"], stage))
        i2 = git_show(INPUTS).splitlines()[1].split()
        prot = [l.strip() for l in open("/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt") if l.strip()]
        check("inputs.stat:2 is protected path 7 (prot.txt line 7), 171,117,087,867 B", i2[4] == P7 == prot[6] and i2[1] == "171117087867", i2)
        check("PIN is inputs.stat:2's sha256 (path 7's)", ns["PIN"] == i2[0], (ns["PIN"], i2[0]))
        check("P7_INO is inputs.stat:2's inode (path 7's)", ns["P7_INO"] == int(i2[3]), (ns["P7_INO"], i2[3]))
        st = [l.split("\t") for l in git_show(STAGED).splitlines() if l.startswith("STAGED\t") and l.split("\t")[2] == ns["SRC_DIR"] + "/" + NAME]
        check("the 12-02 stager recorded the stage copy from path 7 at the pin and size", len(st) == 1 and st[0][1] == P7
              and st[0][3] == ns["PIN"] and st[0][4] == "171117087867", st)
        live = [l.split("#")[0].strip() for l in blk.splitlines()]
        check("the live block keeps NOATIME = os.O_NOATIME, HOOK = None, PROGRESS_EVERY = 256 << 20, UID = os.getuid()",
              all(x in live for x in ("NOATIME = os.O_NOATIME", "HOOK = None", "PROGRESS_EVERY = 256 << 20", "UID = os.getuid()")), live)
        check("the source read opens with NOATIME and O_NOFOLLOW (static)", src.count("fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW") == 1
              and src.count("fd = os.open(src, fl)") == 1)
        check("the script names neither path 7 nor its directory (static)", "2d-unfolding" not in src and P7 not in src
              and "MINERvA-OmniFold/" not in src, [l for l in src.splitlines() if "2d-unfolding" in l])

        calls = sorted({ast.get_source_segment(src, x.func) for x in ast.walk(ast.parse(src)) if isinstance(x, ast.Call)})
        check("the script lists only DEST and never calls builtin open, io.open, os.stat, scandir, walk, glob or str.replace (static)",
              re.findall(r'os\.(?:listdir|scandir|walk)\(([^)]*)\)', src) == ["DEST"] and not re.search(r"\bglob\b|fnmatch", src)
              and not [x for x in calls if x in ("open", "io.open", "os.stat", "os.scandir", "os.walk") or x.endswith(".replace")], calls)

        # the watch's self-test: every wrapped call on the path-7 fixture (by str, bytes and '..' paths) records a hit
        probe = ("def HOOK(stage, p):\n    if stage == 'before-open':\n"
                 "        import io\n        w = os.path.dirname(SRC_DIR) + '/p7'; f = w + '/' + FILES[0][0]\n"
                 "        os.close(os.open(f, os.O_RDONLY)); os.stat(f); os.lstat(SRC_DIR + '/../p7/' + FILES[0][0]); os.listdir(w)\n"
                 "        list(os.scandir(w)); os.access(f, os.R_OK); open(f, 'rb').close(); io.open(f, 'rb').close()\n"
                 "        os.lstat(os.fsencode(f))\n        try:\n            os.readlink(f)\n        except OSError:\n            pass\n"
                 "        d = os.open(w, os.O_RDONLY); os.close(os.open(FILES[0][0], os.O_RDONLY, dir_fd=d)); os.close(d)")
        c = Case(base, "watch-self-test", hook=probe, watch=True); rc, o = c.run(); h = c.hits()
        kinds = sorted({x.split(" ", 1)[0] for x in h})
        check("the watch's self-test: open, stat, lstat (via '..' and bytes), listdir, scandir, access, readlink, builtin open, io.open and dir_fd each record",
              kinds == sorted(["open", "stat", "lstat", "listdir", "scandir", "access", "readlink", "builtin-open"])
              and sum(x.startswith("lstat ") for x in h) == 2 and sum(x.startswith("builtin-open ") for x in h) == 2
              and ("open " + os.path.basename(c.srcp)) in h and sum(x.startswith("open ") for x in h) == 4, (kinds, h))

        c = Case(base, "happy", watch=True); before = os.lstat(c.srcp)
        rc, o = c.run()
        check("happy: rc 0 and the DONE line with the pin and atime_moved=0",
              rc == 0 and last(o) == "CFS-SET2 DONE files=1 bytes=%d sha256=%s atime_moved=0" % (c.size, sha(c.srcp)), o)
        check("happy: the final equals the source and the pin", sha(c.dstp()) == sha(c.srcp), c.finals())
        names = sorted([NAME, NAME + ".sha256", "SOURCE.SHA256SUMS", ".cfs-set2.lock"])
        check("happy: no partial or temp file left; the record, SOURCE.SHA256SUMS and the lock file", c.finals() == names, c.finals())
        s1 = [r for r in steps(o) if r["step"] == "start"]
        check("happy: the start line carries the host, the pid and the pin", len(s1) == 1 and "pid" in s1[0] and "host" in s1[0]
              and s1[0].get("pin") == sha(c.srcp), s1)
        order = [r["step"] for r in steps(o) if r["step"] in ("pin", "verified", "copied")]
        check("happy: pin, then verified, then copied", order == ["pin", "verified", "copied"], order)
        check("happy: SOURCE.SHA256SUMS lists the source sha256", open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read()
              == "%s  %s\n" % (sha(c.srcp), NAME))
        after = os.lstat(c.srcp)
        check("happy: the record is '<sha256>  <name>' and 'source-key ino dev size mtime_ns ctime_ns'",
              open(c.dstp(".sha256")).read() == "%s  %s\nsource-key %d %d %d %d %d\n" % (sha(c.srcp), NAME, after.st_ino, after.st_dev,
                                                                                       after.st_size, after.st_mtime_ns, after.st_ctime_ns))
        check("happy: source atime and mtime unchanged", (before.st_atime_ns, before.st_mtime_ns) == (after.st_atime_ns, after.st_mtime_ns))
        check("happy: no heartbeat line at the live 2 GiB spacing", '"step": "progress"' not in o, o)
        p1 = [r for r in steps(o) if r["step"] == "pass1"]; sa = [r for r in steps(o) if r["step"] == "source-after"]
        check("happy: the source's size, inode, device, nlink, mtime, ctime and atime recorded before (pass1) and after (source-after)",
              len(p1) == 1 and (p1[0]["size"], p1[0]["ino"], p1[0]["dev"], p1[0]["nlink"], p1[0]["mtime_ns"], p1[0]["ctime_ns"], p1[0]["atime_ns"])
              == (before.st_size, before.st_ino, before.st_dev, 1, before.st_mtime_ns, before.st_ctime_ns, before.st_atime_ns)
              and len(sa) == 1 and (sa[0]["ino"], sa[0]["mtime_ns"], sa[0]["atime_ns"]) == (after.st_ino, after.st_mtime_ns, after.st_atime_ns), (p1, sa))
        dp = [r for r in steps(o) if r["step"] == "dest-parent"]
        check("happy: DEST_PARENT's lstat recorded before and after", [r["when"] for r in dp] == ["before", "after"], dp)
        h = c.hits()
        check("happy (watched): the only call under SRC_DIR other than an lstat is the one open of the source; path 7's fixture never touched",
              h == ["open " + c.srcp], h)
        rc2, o2 = c.run()
        h2 = c.hits()
        check("the W-B run (watched) opens nothing under SRC_DIR and never touches path 7's fixture", h2 == [], h2)
        check("a second run over the complete final (the W-B verification): one resume-skip, rc 0, DONE, nothing rewritten",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 1 and '"step": "copied"' not in o2
              and last(o2).startswith("CFS-SET2 DONE files=1") and c.finals() == names, o2)
        c.pin = "f" * 64; rc3, o3 = c.run()
        check("a resume whose record is not the pin: rc 1 'not the pin', the final kept",
              rc3 == 1 and "not the pin" in last(o3) and sha(c.dstp()) == sha(c.srcp) and '"step": "copied"' not in o3, o3)

        c = Case(base, "heartbeat", progress="1000"); rc, o = c.run()
        ph = [r for r in steps(o) if r["step"] == "progress"]
        check("heartbeat: progress lines in the copy and in the CFS verify (PROGRESS_EVERY 1000)",
              rc == 0 and any(r["phase"] == "copy" for r in ph) and any(r["phase"] == "verify" for r in ph), o)
        rc2, o2 = c.run()
        check("heartbeat: the resume re-hash also beats", rc2 == 0 and '"phase": "resume-rehash"' in o2, o2)

        def gate9(label, prep, msg="LSTAT GATE", **kw):
            c = Case(base, label, watch=True, **kw)
            files = prep(c)
            rc, o = c.run(files); h = c.hits()
            check(label + ": rc 9 '" + msg + "' (an incident), nothing opened under SRC_DIR, path 7's fixture never touched, nothing written (no DEST)",
                  rc == 9 and msg in last(o) and "incident" in last(o) and h == [] and not os.path.lexists(c.dest), (h, o))
            return c, o

        gate9("size differs", lambda c: [(NAME, c.size + 1, c.mt)])
        gate9("mtime differs", lambda c: [(NAME, c.size, c.mt + 5)])
        gate9("the source missing", lambda c: (os.remove(c.srcp), None)[1])
        def to_other(c):
            real = os.path.join(c.d, "other"); os.rename(c.srcp, real); os.symlink(real, c.srcp)
        gate9("the source is a symlink", lambda c: to_other(c))
        gate9("the source has nlink 2", lambda c: (os.link(c.srcp, os.path.join(c.d, "extra")), None)[1])
        c, o = gate9("the source not owned by UID (UID = getuid()+1)", lambda c: None, uid="os.getuid() + 1")
        check("non-owner: the refusal names the uid", "expected regular, uid %d" % (os.getuid() + 1) in o, o)
        # the director's condition 2: the stage path is a symlink or a hard link to path 7
        def sym_p7(c):
            os.remove(c.srcp); os.symlink(c.p7, c.srcp)
        gate9("the stage path is a symlink to path 7", sym_p7)
        def hard_p7(c):
            os.remove(c.srcp); os.link(c.p7, c.srcp)
        c, o = gate9("the stage path is a hard link to path 7", hard_p7)
        check("hard link to path 7: refused at nlink 2 before the inode test", "nlink 2" in last(o), o)
        c, o = gate9("the stage path has path 7's inode (nlink 1; P7_INO = the source's inode)", lambda c: setattr(c, "p7ino", os.lstat(c.srcp).st_ino))
        check("path 7's inode: the refusal names it", "protected path 7's" in last(o), o)
        def src_dir_link(c):
            real = c.src + "-real"; os.rename(c.src, real); os.symlink(real, c.src)
        gate9("SRC_DIR reached through a symlink", src_dir_link, msg="not its own realpath")
        def src_dir_p7(c):
            shutil.rmtree(c.src); os.symlink(os.path.dirname(c.p7), c.src)
        c, o = gate9("SRC_DIR is a symlink to path 7's directory", src_dir_p7, msg="not its own realpath")
        check("SRC_DIR -> path 7's directory: refused on SRC_DIR itself, before any lookup inside it (no pass1 line)",
              (c.src + " is not its own realpath") in last(o) and '"step": "pass1"' not in o, o)

        def stop9(label, prep, **kw):
            c = Case(base, label, **kw); files = prep(c)
            rc, o = c.run(files)
            check(label + ": rc 9, nothing written (no DEST)", rc == 9 and not os.path.lexists(c.dest) and "CFS-SET2 FAIL" in o, o)
            return o
        stop9("DEST parent missing", lambda c: (shutil.rmtree(c.parent), None)[1])
        def parent_link(c):
            real = c.parent + "-real"; os.rename(c.parent, real); os.symlink(real, c.parent)
        o = stop9("DEST_PARENT is a symlink", parent_link)
        check("DEST_PARENT symlink: refused as not its own realpath, the real dir untouched",
              "is not a directory that is its own realpath" in o and os.listdir(os.path.join(base, "DEST_PARENT is a symlink", "cfs-real")) == [], o)
        c = Case(base, "parent-ancestor-link"); anc = os.path.join(c.d, "anc-real"); os.makedirs(anc)
        os.rename(c.parent, os.path.join(anc, "cfs")); os.symlink(anc, os.path.join(c.d, "anc"))
        c.parent = os.path.join(c.d, "anc", "cfs"); c.dest = os.path.join(c.parent, DESTN)
        rc, o = c.run()
        check("DEST_PARENT a real directory reached through a symlinked ancestor: rc 9, not its own realpath, nothing written",
              rc == 9 and "is not a directory that is its own realpath" in o and os.listdir(os.path.join(anc, "cfs")) == [], o)
        def parent_file(c):
            os.rmdir(c.parent); open(c.parent, "w").write("x")
        o = stop9("DEST_PARENT is a file", parent_file)
        check("DEST_PARENT file: refused as not a directory", "is not a directory that is its own realpath" in o, o)

        # the pin gate
        c = Case(base, "pin-mismatch", pin="0" * 64, progress="1000", watch=True); rc, o = c.run(); f = c.finals() or []; h = c.hits()
        check("a pin mismatch: rc 1 'PIN MISMATCH' (an incident), the CFS verify never started (no verify heartbeat at 1000), no record, no final; its partial left",
              rc == 1 and last(o).startswith("CFS-SET2 FAIL PIN MISMATCH") and "incident" in last(o) and '"step": "verified"' not in o
              and '"phase": "verify"' not in o and '"phase": "copy"' in o and NAME not in f and NAME + ".sha256" not in f and has_partial(f), (f, o))
        check("a pin mismatch (watched): the one open of the source; path 7's fixture never touched", h == ["open " + c.srcp], h)
        c = Case(base, "pin-last-digit"); t = sha(c.srcp); c.pin = t[:-1] + ("1" if t[-1] == "0" else "0")
        rc, o = c.run(); f = c.finals() or []
        check("a pin that differs from the streamed sha256 only in its last hex digit: rc 1 'PIN MISMATCH', no record, no final",
              rc == 1 and last(o).startswith("CFS-SET2 FAIL PIN MISMATCH") and NAME not in f and NAME + ".sha256" not in f, (f, o))

        # the director's condition 2: size or mtime changes between the lstat and the end of the stream: FAIL, no link
        def nolink(label, hook, msg, rec=None, **kw):
            c = Case(base, label, hook=hook, **kw); rc, o = c.run(); f = c.finals() or []
            check(label + ": rc 1 '" + msg + "', no final, no copied line" + ("" if rec is None else ", record " + ("left" if rec else "absent")),
                  rc == 1 and msg in last(o) and NAME not in f and '"step": "copied"' not in o
                  and (rec is None or (NAME + ".sha256" in f) == rec), (f, o))
        nolink("size grows between pass 1 and the open",
               "def HOOK(stage, p):\n    if stage == 'before-open':\n        open(p, 'ab').write(b'x')", "changed between pass 1 and the open")
        nolink("mtime moves between pass 1 and the open",
               "def HOOK(stage, p):\n    if stage == 'before-open':\n        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))",
               "changed between pass 1 and the open")
        # mid-stream: reads return at most 1000 bytes; after the source's first read the file grows (or its mtime moves)
        MID = ("_rr = os.read\n_n = [0]\ndef _r(fd, k):\n    b = _rr(fd, min(k, 1000))\n    _n[0] += 1\n"
               "    if _n[0] == 1:\n%s\n    return b\nos.read = _r\nHOOK = None")
        nolink("size grows mid-stream (after the first 1000 bytes)",
               MID % "        open(SRC_DIR + '/' + FILES[0][0], 'ab').write(b'y' * 5000)", "the source changed during the read")
        nolink("mtime moves mid-stream (after the first 1000 bytes)",
               MID % "        q = SRC_DIR + '/' + FILES[0][0]; s = os.lstat(q); os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))",
               "the source changed during the read")
        nolink("mtime moves at the end of the stream (after the fsync, before the lstat)",
               "def HOOK(stage, p):\n    if stage == 'after-copy':\n        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))",
               "the source changed during the read")
        for stage, what, msg in (("before-record", "after the verify, before the record", "no record, no link"),
                                 ("before-link", "after the record, before the link", "the source changed after the record, before the link")):
            nolink("mtime moves " + what,
                   "def HOOK(stage, p):\n    if stage == %r:\n        q = SRC_DIR + '/' + FILES[0][0]; s = os.lstat(q); os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))" % stage,
                   msg, rec=(stage == "before-link"))
            nolink("size grows " + what,
                   "def HOOK(stage, p):\n    if stage == %r:\n        open(SRC_DIR + '/' + FILES[0][0], 'ab').write(b'z')" % stage,
                   msg, rec=(stage == "before-link"))

        # an atime move is recorded, not fatal (the stage copy is not protected)
        hook = ("_moved = set()\n_real_lstat = os.lstat\n"
                "class _S:\n    def __init__(self, r): self._r = r\n"
                "    def __getattr__(self, k): return getattr(self._r, k) + (10**9 if k == 'st_atime_ns' else 0)\n"
                "def _lstat(p, *a, **k):\n    r = _real_lstat(p, *a, **k)\n    return _S(r) if p in _moved else r\n"
                "os.lstat = _lstat\n"
                "def HOOK(stage, p):\n    if stage == 'after-copy':\n        _moved.add(p)")
        c = Case(base, "atime-moved", hook=hook); rc, o = c.run()
        mv = [r for r in steps(o) if r["step"] == "atime-moved"]
        check("an atime move during the read: rc 0, DONE atime_moved=1, recorded with before/after",
              rc == 0 and last(o).endswith("atime_moved=1") and len(mv) == 1 and mv[0]["when"] == "after-read"
              and mv[0]["after_ns"] == mv[0]["before_ns"] + 10 ** 9 and sha(c.dstp()) == sha(c.srcp), o)
        hook2 = hook.replace("stage == 'after-copy'", "stage == 'before-link'").replace("_moved.add(p)", "_moved.add(SRC_DIR + '/' + FILES[0][0])")
        c = Case(base, "atime-moved-end", hook=hook2); rc, o = c.run()
        mv = [r for r in steps(o) if r["step"] == "atime-moved"]
        check("an atime move after the read: rc 0, DONE atime_moved=1, recorded at the end", rc == 0 and last(o).endswith("atime_moved=1")
              and len(mv) == 1 and mv[0]["when"] == "end", o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify':\n"
                "        fd = os.open(p, os.O_WRONLY); os.pwrite(fd, b'Z', 7); os.close(fd)")
        c = Case(base, "cfs-corrupt", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("the CFS copy differs from the source: rc 1, no final, no .sha256",
              rc == 1 and "differs from the source" in o and NAME not in f and NAME + ".sha256" not in f, o)

        hook = "def HOOK(stage, p):\n    if stage == 'after-copy':\n        raise OSError(5, 'injected EIO')"
        c = Case(base, "oserror", hook=hook); rc, o = c.run()
        check("an OSError mid-run: rc 1 and the last line is 'CFS-SET2 FAIL OSError: ...' (no traceback)",
              rc == 1 and last(o).startswith("CFS-SET2 FAIL OSError: ") and "injected EIO" in last(o) and "Traceback" not in o, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "drop"); fl = os.path.join(c.d, "dropped"); c.hook = hook % (fl, fl)
        rc1, o1 = c.run(); f1 = c.finals() or []
        check("a drop mid-file (killed after the copy): its own partial <name>.partial.<host>.<pid>, no final",
              rc1 == 137 and has_partial(f1) and NAME not in f1, (f1, o1))
        rc2, o2 = c.run(); f2 = c.finals() or []
        check("the rerun: the leftover partial removed and logged, copied, rc 0, the final equals the source",
              rc2 == 0 and not any(".partial" in x for x in f2) and sum(r["step"] == "removed-leftover" and r["file"].startswith(NAME + ".partial.")
                                                                         for r in steps(o2)) == 1 and sha(c.dstp()) == sha(c.srcp), o2)

        c = Case(base, "drop-before-link", watch=True); fl = os.path.join(c.d, "dropped"); c.hook = hook.replace("'after-copy'", "'before-link'") % (fl, fl)
        rc1, o1 = c.run(); f1 = c.finals() or []; c.hits()
        check("a drop after the record, before the link: the record and the partial left, no final",
              rc1 == 137 and NAME + ".sha256" in f1 and has_partial(f1) and NAME not in f1, (f1, o1))
        rc2, o2 = c.run(); f2 = c.finals() or []; h2 = c.hits(); a2 = os.lstat(c.srcp)
        check("its rerun: the partial removed, the source copied again, the record rewritten, rc 0, the final equals the source",
              rc2 == 0 and '"step": "copied"' in o2 and not any(".partial" in x for x in f2) and sha(c.dstp()) == sha(c.srcp)
              and open(c.dstp(".sha256")).read() == "%s  %s\nsource-key %d %d %d %d %d\n" % (sha(c.srcp), NAME, a2.st_ino, a2.st_dev, a2.st_size, a2.st_mtime_ns, a2.st_ctime_ns)
              and h2 == ["open " + c.srcp], (f2, h2, o2))

        c = Case(base, "lock-race"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("after-copy", fl, fl, rel)
        p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
        held = wait_for(fl)
        rc2, o2 = c.run(timeout=60)
        open(rel, "w").close(); rc1 = p1.wait(timeout=120); o1 = open(os.path.join(c.d, "first.out")).read()
        check("a second instance while the first holds the lock: rc 9 'another instance holds', nothing of its own written",
              held and rc2 == 9 and "another instance holds" in o2 and '"step": "copied"' not in o2, o2)
        check("the first instance then completes: rc 0, DONE, the final equals the source",
              rc1 == 0 and last(o1).startswith("CFS-SET2 DONE files=1") and sha(c.dstp()) == sha(c.srcp), o1)

        for label, prog, what in (("broken-pipe", "1000", "at its next heartbeat"), ("broken-pipe-verified", "2 << 30", "at the 'verified' line (no heartbeat)")):
            c = Case(base, label, progress=prog); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
            c.hook = BLOCK_HOOK % ("before-verify", fl, fl, rel)
            p1 = c.popen(subprocess.PIPE)
            held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
            try:
                rc1 = p1.wait(timeout=60)
            except subprocess.TimeoutExpired:
                p1.kill(); rc1 = "TIMEOUT"
            f = c.finals() or []
            check("stdout closed before the verify: rc 1 %s; only the partial, no final, no record" % what,
                  held and rc1 == 1 and has_partial(f) and NAME not in f and NAME + ".sha256" not in f, (rc1, f))

        def resumed(label, damage, msg, timeout=300):
            c = Case(base, label); rc, o = c.run()
            damage(c)
            snap = {x: sha(os.path.join(c.dest, x)) for x in c.finals() if os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x))}
            rc2, o2 = c.run(timeout=timeout)
            kept = all(sha(os.path.join(c.dest, x)) == h for x, h in snap.items() if os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x)))
            check(label + ": rc 1 '" + msg + "', no final overwritten", rc == 0 and rc2 == 1 and msg in o2 and kept and '"step": "copied"' not in o2, o2)

        def tamper(c):
            p = c.dstp(); b = open(p, "rb").read(); open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        resumed("resume: the final does not match its record", tamper, "does not match its .sha256 record")
        resumed("resume: the final without its record", lambda c: os.remove(c.dstp(".sha256")), "without its .sha256")
        resumed("resume: the source key changed (chmod moves ctime)", lambda c: os.chmod(c.srcp, 0o600), "is not the recorded")
        def final_link(c):
            os.remove(c.dstp()); os.symlink(c.srcp, c.dstp())
        resumed("resume: the final is a symlink", final_link, NAME + " exists and is not a regular file")
        def final_fifo(c):
            os.remove(c.dstp()); os.mkfifo(c.dstp())
        resumed("resume: the final is a FIFO", final_fifo, NAME + " exists and is not a regular file", timeout=30)
        resumed("resume: an empty record", lambda c: open(c.dstp(".sha256"), "w").close(), "is empty or malformed")
        resumed("resume: a one-line record", lambda c: open(c.dstp(".sha256"), "w").write(sha(c.srcp) + "  " + NAME + "\n"), "is empty or malformed")
        def rec_link(c):
            r = c.dstp(".sha256"); keep = os.path.join(c.d, "rec-copy"); shutil.copy(r, keep); os.remove(r); os.symlink(keep, r)
        resumed("resume: the record is a symlink (to a valid copy)", rec_link, NAME + ".sha256 is not a regular file")
        def rec_dir(c):
            os.remove(c.dstp(".sha256")); os.mkdir(c.dstp(".sha256"))
        resumed("resume: the record is a directory", rec_dir, NAME + ".sha256 is not a regular file")
        resumed("resume: the record is a FIFO", lambda c: (os.remove(c.dstp(".sha256")), os.mkfifo(c.dstp(".sha256"))),
                NAME + ".sha256 is not a regular file", timeout=30)
        def rec_long(c):
            r_ = c.dstp(".sha256"); t_ = open(r_).read().rstrip("\n"); open(r_, "w").write(t_ + " " * 5000 + "\n")
        resumed("resume: a valid record padded past 4096 bytes", rec_long, "is longer than 4096 bytes")

        c = Case(base, "dest-is-file"); open(c.dest, "w").write("x"); rc, o = c.run()
        check("DEST exists as a file: rc 9 'exists and is not our directory', untouched",
              rc == 9 and "exists and is not our directory" in o and open(c.dest).read() == "x", o)

        c = Case(base, "stale-partial"); os.makedirs(c.dest)
        junk = [NAME + ".partial", NAME + ".partial.otherhost.123", NAME + ".sha256.tmp.otherhost.9", "SOURCE.SHA256SUMS.tmp.otherhost.7"]
        for j in junk:
            open(os.path.join(c.dest, j), "w").write("junk" * 999)
        open(c.dstp(".sha256.tmp"), "w").write("old-style temp name, not ours")
        rc, o = c.run(); f = c.finals() or []
        rm = sorted(r["file"] for r in steps(o) if r["step"] == "removed-leftover")
        check("leftover partial and temp files of other instances are removed by exact name and logged; rc 0, the final equals the source",
              rc == 0 and rm == sorted(junk) and not any(j in f for j in junk) and sha(c.dstp()) == sha(c.srcp), (rm, f, o))
        check("an unrelated name is left alone", NAME + ".sha256.tmp" in f, f)
        c = Case(base, "leftover-not-regular"); os.makedirs(os.path.join(c.dest, NAME + ".partial.otherhost.5"))
        rc, o = c.run()
        check("a leftover name that is not a regular file: rc 1, a human looks", rc == 1 and "is a leftover name but not a regular file" in o, o)

        NOLOCK = "fcntl.lockf = lambda *a, **k: None\n"
        for stage, label in (("before-verify", "first held mid-file, before its verify"), ("before-link", "first held after its verify and record, before its link")):
            c = Case(base, "nolock-" + stage); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
            c.hook = NOLOCK + BLOCK_HOOK % (stage, fl, fl, rel)
            p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
            held = wait_for(fl)
            first_part = [x for x in (c.finals() or []) if x.startswith(NAME + ".partial.")]
            rc2, o2 = c.run(timeout=120)
            open(rel, "w").close()
            try:
                rc1 = p1.wait(timeout=120)
            except subprocess.TimeoutExpired:
                p1.kill(); rc1 = "TIMEOUT"
            o1 = open(os.path.join(c.d, "first.out")).read(); f = c.finals() or []
            check("no lock, %s: the second removes the first's partial (logged) and finishes rc 0, DONE" % label,
                  held and len(first_part) == 1 and rc2 == 0 and last(o2).startswith("CFS-SET2 DONE")
                  and any(r["step"] == "removed-leftover" and r["file"] == first_part[0] for r in steps(o2)), (first_part, o2))
            check("no lock, %s: the first then fails rc 1 and takes no final; the final equals the source, no partial left" % label,
                  rc1 == 1 and '"step": "copied"' not in o1 and sha(c.dstp()) == sha(c.srcp) and not any(".partial" in x for x in f), (rc1, o1[-800:], f))

        hook = "def HOOK(stage, p):\n    if stage == 'before-link':\n        open(p.split('.partial.')[0], 'w').write('another instance')"
        c = Case(base, "final-appears", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a final appears before the link (EEXIST): rc 1 'another instance finished this file', that final not replaced",
              rc == 1 and "another instance finished this file" in o and open(c.dstp()).read() == "another instance" and has_partial(f), (f, o))

        c = Case(base, "lockf-enolck", hook="def _nolck(*a, **k):\n    raise OSError(errno.ENOLCK, 'injected ENOLCK')\nfcntl.lockf = _nolck\nHOOK = None")
        rc, o = c.run()
        check("lockf fails with ENOLCK: its own FAIL text (not 'another instance holds'), rc 1 after the mkdir",
              rc == 1 and "lockf on" in last(o) and "injected ENOLCK" in last(o) and "another instance holds" not in o, o)
        c = Case(base, "oserror-nothing-written", hook=("_ro = os.open\ndef _o(p, *a, **k):\n    if str(p).endswith('.cfs-set2.lock'):\n"
                                                        "        raise PermissionError(13, 'injected EACCES on the lock file')\n    return _ro(p, *a, **k)\n"
                                                        "os.open = _o\nHOOK = None"))
        os.makedirs(c.dest)
        rc, o = c.run()
        check("an uncaught OSError before anything is written: rc 9 and 'CFS-SET2 FAIL PermissionError: ...'",
              rc == 9 and last(o).startswith("CFS-SET2 FAIL PermissionError: ") and os.listdir(c.dest) == [], o)

        # the launcher's gates, with a fake ssh
        L = os.path.join(base, "launcher"); os.makedirs(os.path.join(L, "bin"))
        ssh = os.path.join(L, "bin", "ssh")
        open(ssh, "w").write("#!/bin/bash\nprintf '%s\\n' \"$@\" > \"$FAKE_ARGS\"\ncat > \"$FAKE_STDIN\"\necho 'CFS-SET2 DONE files=1 bytes=171117087867'\n")
        pm = os.path.join(L, "bin", "pmset")
        open(pm, "w").write("#!/bin/bash\nif [ \"${FAKE_BATT:-}\" = 1 ]; then echo \"Now drawing from 'Battery Power'\"; else echo \"Now drawing from 'AC Power'\"; fi\n")
        os.chmod(ssh, 0o755); os.chmod(pm, 0o755)
        kd = os.path.join(L, "k"); os.makedirs(kd)
        for n in ("ca", "key"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(kd, n)], check=True)
        certs = {}
        for n, v in (("good", "-5m:+4h"), ("short", "-5m:+2h")):
            shutil.copy(os.path.join(kd, "key.pub"), os.path.join(kd, n + ".pub"))
            subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(kd, "ca"), "-I", "t", "-n", "j", "-V", v, os.path.join(kd, n + ".pub")], check=True)
            certs[n] = os.path.join(kd, n + "-cert.pub")
        lock = os.path.join(L, "window.lock"); outroot = os.path.join(L, "out")

        def launch(cert="good", lockok=True, gosha=None, batt="", extra=(), script_edit=False):
            blk = 'SSH=%s\nPMSET=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nCAFF=""\n' % (ssh, pm, lock, certs[cert], outroot)
            sp = os.path.join(L, "connect_cfs_set2.sh"); open(sp, "w").write(rewrite(SH, blk))
            shutil.copy(PY, os.path.join(L, "cfs_set2_copy.py"))
            if script_edit:
                open(os.path.join(L, "cfs_set2_copy.py"), "a").write("\n")
            if lockok == "other": open(lock, "w").write("token=ACK-COV2D-OTHER\n")
            elif lockok: open(lock, "w").write("token=ACK-COV2D-CFS2-TEST\n")
            elif os.path.exists(lock): os.remove(lock)
            env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": L, "FAKE_ARGS": os.path.join(L, "args.txt"),
                   "FAKE_STDIN": os.path.join(L, "stdin.bin"), "FAKE_BATT": batt}
            for f in ("args.txt", "stdin.bin"):
                if os.path.exists(os.path.join(L, f)): os.remove(os.path.join(L, f))
            r = subprocess.run(["/bin/bash", sp, gosha or sha(sp), "ACK-COV2D-CFS2-TEST"] + list(extra), capture_output=True, text=True, env=env, timeout=120)
            return r.returncode, r.stdout + r.stderr, os.path.exists(os.path.join(L, "args.txt"))

        rc, o, called = launch()
        outs = sorted(os.listdir(outroot)) if os.path.isdir(outroot) else []
        od = os.path.join(outroot, outs[-1]) if outs else ""
        check("launcher happy: rc 0, ssh called once with the pinned script on stdin",
              rc == 0 and called and open(os.path.join(L, "stdin.bin"), "rb").read() == open(PY, "rb").read(), o)
        args = open(os.path.join(L, "args.txt")).read().splitlines() if called else []
        check("launcher happy: the remote command is exactly remote-command.txt (nice 19, timeout 7200, python -I -B -S -)",
              od and args and args[-1] == open(os.path.join(od, "remote-command.txt")).read().rstrip("\n")
              and "nice -n 19" in args[-1] and "timeout -k 10 7200" in args[-1] and args[-2] == "saul.nersc.gov", args)
        check("launcher happy: OUT holds ssh-rc 0, both shas, window, utc", od and open(os.path.join(od, "ssh-rc.txt")).read() == "0\n"
              and all(os.path.exists(os.path.join(od, f)) for f in ("script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt", "copy.jsonl", "copy.err")), o)
        for label, kw, code, msg in (("check-only", dict(extra=["--check-only"]), 0, "check-only: no connect made"),
                                     ("wrong GO sha", dict(gosha="0" * 64), 3, "not the GO's"),
                                     ("script edited", dict(script_edit=True), 3, "not the pinned"),
                                     ("battery", dict(batt="1"), 3, "not on AC power"),
                                     ("no window lock", dict(lockok=False), 3, "no held cov2d window"),
                                     ("lock holds another token", dict(lockok="other"), 3, "no held cov2d window"),
                                     ("cert under 9000 s", dict(cert="short"), 4, "under 9000")):
            n0 = len(os.listdir(outroot)) if os.path.isdir(outroot) else 0
            rc, o, called = launch(**kw)
            n1 = len(os.listdir(outroot)) if os.path.isdir(outroot) else 0
            check("launcher %s: rc %d with its own message, no ssh, no new OUT" % (label, code),
                  rc == code and msg in o and (code == 0 or "gates passed" not in o) and not called and n1 == n0, o)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = [n for n, ok in results if not ok]
    print("%d checks, %d FAIL%s" % (len(results), len(bad), "" if not bad else ": " + "; ".join(bad)))
    print("ALL PASS" if not bad else "FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
