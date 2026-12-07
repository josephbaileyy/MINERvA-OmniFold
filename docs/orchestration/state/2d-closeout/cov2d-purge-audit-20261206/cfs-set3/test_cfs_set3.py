"""Tests of the set-3 CFS copy: cfs_set3_copy.py run locally on small fixtures, and connect_cfs_set3.sh's gates with a
fake ssh. No network, no NERSC.
The copy script under test is a copy whose environment-bound block is rewritten (SRC_DIR, DEST_PARENT, os.O_NOATIME = 0
because macOS has none, HOOK, PROGRESS_EVERY, UID, and FILES/TOTAL for 6 small files); every other byte is the
original's. Statically: the original block's 701 FILES rows are checked against the committed A rev 2 listing, its live
HOOK, PROGRESS_EVERY and UID values are checked, and the carried read_noatime block is checked byte-identical to
nd-unfolding/eavail139_patch.py at eadd05eb (file sha256 9a502665...).
A read-driven atime update moves atime ONLY, while utime would also move ctime (fatal by design), so the atime cases wrap
os.lstat in the rewritten block: a path added to _moved reports its atime 1 s later, everything else unchanged.
Revision 2 (the director's ruling on agy's read, 2026-12-07) adds: an atime move together with a read refusal, an
OSError on the write, a key change at the end loop, any other exception, and a stop before any write (each rc 7 through
run()'s sweep); the sweep's own lstat error; the heartbeat's lstat before its line; an lstat error on a final at resume
(rc 1, the source not opened); the name-prefix assert; check_vs_listing_set3.py; the launcher's earlier-OUT gate.
usage: /usr/bin/python3 -I -B test_cfs_set3.py [copy.py] [connect.sh] [check.py]   (exit 0 = all pass)"""
import gzip, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cfs_set3_copy.py")
SH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "connect_cfs_set3.sh")
CHK = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else os.path.join(HERE, "check_vs_listing_set3.py")
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
LISTING = "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/listing-20261206T181445Z/listing.json.gz"
LROOT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
CARRY_COMMIT, CARRY_FILE = "eadd05eb", "nd-unfolding/eavail139_patch.py"
CARRY_SHA = "9a502665ed7ae4daaf9fc7d7112b0c3cebefeda2d18d91c5829082f2085daf06"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
C0 = "# --- carried verbatim from nd-unfolding/eavail139_patch.py at eadd05eb (sha256 9a502665...); the test checks it\n"
C1 = "# --- end of the carried code\n"
NAMES = ["2p2h_0_bkgw.npy", "2p2h_0_tdw.npy", "cv.npz", "flux_3_bkgw.npy", "mec_1_tdw.npy", "zexp_2_bkgw.npy"]
DESTN = "bank-sweep-5d-bkgaware-20261207"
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


# os.lstat wrapped: a path in _moved reports its atime 1 s later (ctime unchanged), as a read-driven atime update would
MOVER = ("_moved = set()\n_real_lstat = os.lstat\n"
         "class _S:\n    def __init__(self, r): self._r = r\n"
         "    def __getattr__(self, k): return getattr(self._r, k) + (10**9 if k == 'st_atime_ns' else 0)\n"
         "def _lstat(p, *a, **k):\n    r = _real_lstat(p, *a, **k)\n    return _S(r) if p in _moved else r\n"
         "os.lstat = _lstat\n")


class Case:
    def __init__(self, base, label, sizes=None, hook="HOOK = None", progress="2 << 30", uid="os.getuid()"):
        self.d = os.path.join(base, label); os.makedirs(self.d)
        self.src = os.path.join(self.d, "src"); os.makedirs(self.src)
        self.parent = os.path.join(self.d, "cfs"); os.makedirs(self.parent)
        self.dest = os.path.join(self.parent, DESTN)
        for i, n in enumerate(NAMES):
            size = (sizes or {}).get(n, 3000 + 977 * i)
            p = os.path.join(self.src, n)
            open(p, "wb").write(os.urandom(size))
            mt = 1783500000 + i
            os.utime(p, (mt + 10 ** 7, mt))        # atime far after mtime: no relatime update on read
        self.hook, self.progress, self.uid = hook, progress, uid
        self.files = self.rows()

    def rows(self):
        out = []
        for n in NAMES:
            s = os.lstat(self.srcp(n)) if os.path.lexists(self.srcp(n)) else None
            out.append((n, s.st_size, s.st_mtime_ns, s.st_ctime_ns) if s else (n, 1, 1, 1))
        return out

    def script(self, files=None):
        f = files if files is not None else self.files
        block = ("SRC_DIR = %r\nDEST_PARENT = %r\nos.O_NOATIME = 0\n%s\nPROGRESS_EVERY = %s\nUID = %s\nFILES = %r\nTOTAL = %d\n"
                 % (self.src, self.parent, self.hook, self.progress, self.uid, f, sum(x[1] for x in f)))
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

    def finals(self):
        return sorted(x for x in os.listdir(self.dest)) if os.path.isdir(self.dest) else None

    def srcp(self, n):
        return os.path.join(self.src, n)

    def dstp(self, n, ext=""):
        return os.path.join(self.dest, n + ext)


def has_partial(f, n):
    """this process's own partial: <name>.partial.<host>.<pid>"""
    return any(re.match(re.escape(n + ".partial.") + r".+\.[0-9]+$", x) for x in f)


def last(o):
    return (o or "").rstrip().splitlines()[-1] if (o or "").strip() else ""


def recs(o):
    return [json.loads(l) for l in (o or "").splitlines() if l.startswith("{")]


def wait_for(p, secs=60):
    t = time.time()
    while not os.path.exists(p) and time.time() - t < secs:
        time.sleep(0.05)
    return os.path.exists(p)


# a HOOK that, at STAGE for the file whose path holds TAG, creates FLAG and waits (up to 60 s) until REL exists
BLOCK_HOOK = ("def HOOK(stage, p):\n    if stage == %r and %r in p and not os.path.exists(%r):\n"
              "        open(%r, 'w').close(); t = time.time()\n"
              "        while not os.path.exists(%r) and time.time() - t < 60:\n            time.sleep(0.05)")


def main():
    base = os.path.realpath(tempfile.mkdtemp(prefix="cfs3-test-"))   # /var -> /private/var: the script needs real paths
    try:
        src = open(PY).read(); blk = src[src.index(B0):src.index(B1)]
        # the real rows against the committed listing
        raw = subprocess.run(["git", "-C", REPO, "show", "origin/main:" + LISTING], capture_output=True, check=True).stdout
        L = json.loads(gzip.decompress(raw))["roots"][LROOT]["rows"]
        LSELF = json.loads(gzip.decompress(raw))["roots"][LROOT]["self"]
        LROWS = L          # L is reused below for the launcher's directory
        lfile = os.path.join(base, "listing.json.gz"); open(lfile, "wb").write(raw)
        want = sorted((r[0], r[2], r[3], r[5]) for r in L)
        ns = {"os": os}; exec(blk, ns)
        check("FILES rows equal A rev 2's listing (701 rows: name, size, mtime_ns, ctime_ns; all regular, nlink 1)",
              ns["FILES"] == want and len(want) == 701 and all(r[1] == "file" and r[6] == 1 for r in L), (len(ns["FILES"]), len(want)))
        check("TOTAL is 71,581,937,610 and the listing's sum", ns["TOTAL"] == 71581937610 == sum(w[1] for w in want))
        live = [l.split("#")[0].strip() for l in blk.splitlines()]
        check("the live block keeps SRC_DIR, DEST_PARENT, HOOK = None, PROGRESS_EVERY = 256 << 20, UID = os.getuid()",
              all(x in live for x in ('SRC_DIR = "%s"' % LROOT, 'DEST_PARENT = "/global/cfs/cdirs/m3246/josephrb"', "HOOK = None",
                                      "PROGRESS_EVERY = 256 << 20", "UID = os.getuid()")), live)
        check("the live block does not touch os.O_NOATIME", "O_NOATIME" not in blk, blk[:400])
        # the carried read path, byte-identical to eadd05eb
        orig = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (CARRY_COMMIT, CARRY_FILE)], capture_output=True, check=True).stdout
        check("eadd05eb's eavail139_patch.py is the probed file (sha256 9a502665...)", hashlib.sha256(orig).hexdigest() == CARRY_SHA)
        o_ = orig.decode(); a = o_.index("def noatime_flags() -> int:"); b = o_.index("\n\n\ndef sha256(path) -> str:")
        carried = src[src.index(C0) + len(C0):src.index(C1)]
        check("the carried block is byte-identical to eadd05eb's noatime_flags .. read_noatime (with GUARDED and READS)",
              carried == o_[a:b].rstrip("\n") + "\n" and carried.count("\ndef ") == 4, (len(carried), b - a))
        cur = subprocess.run(["git", "-C", REPO, "show", "origin/main:" + CARRY_FILE], capture_output=True, check=True).stdout.decode()
        check("the same block is unchanged at origin/main", carried in cur)
        check("the source is read only through read_noatime(src, sink), once; DEST is the only directory listed",
              src.count("read_noatime(src, sink)") == 1 and src.count("os.listdir(") == 1 and "os.listdir(dfd)" in src
              and "os.rename" not in src and "os.replace" not in src and "scandir" not in src and "glob" not in src.replace("/global", ""))

        c = Case(base, "happy"); before = {n: os.lstat(c.srcp(n)) for n in NAMES}; sd_b = os.lstat(c.src)
        rc, o = c.run()
        tot = sum(x[1] for x in c.files)
        check("happy: rc 0 and the DONE line", rc == 0 and last(o) == "CFS-SET3 DONE files=6 bytes=%d copied=6 resume_skips=0" % tot, o)
        check("happy: 6 finals equal their sources", all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES), c.finals())
        names = sorted(NAMES + [n + ".sha256" for n in NAMES] + ["SOURCE.SHA256SUMS", ".cfs-set3.lock"])
        check("happy: no partial or temp file left; 6 records, SOURCE.SHA256SUMS and the lock file", c.finals() == names, c.finals())
        R = recs(o)
        st = [r for r in R if r["step"] == "start"]
        check("happy: the start line carries the host and the pid", len(st) == 1 and "pid" in st[0] and "host" in st[0], st)
        order = [(r["step"], r["file"]) for r in R if r["step"] in ("verified", "copied")]
        check("happy: each file's 'verified' line comes before its 'copied' line (the verified line precedes the link)",
              order == [(s_, n) for n in NAMES for s_ in ("verified", "copied")], order)
        check("happy: each verified line carries its source's sha256", all(r["sha256"] == sha(c.srcp(r["file"])) for r in R if r["step"] == "verified"))
        sums = open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read()
        check("happy: SOURCE.SHA256SUMS lists the 6 source sha256 in order",
              sums == "".join("%s  %s\n" % (sha(c.srcp(n)), n) for n in NAMES), sums)
        after = {n: os.lstat(c.srcp(n)) for n in NAMES}
        recs_ok = all(open(c.dstp(n, ".sha256")).read() == "%s  %s\nsource-key %d %d %d %d %d\n"
                      % (sha(c.srcp(n)), n, after[n].st_ino, after[n].st_dev, after[n].st_size,
                         after[n].st_mtime_ns, after[n].st_ctime_ns) for n in NAMES)
        check("happy: each record is two lines, '<sha256>  <name>' and 'source-key ino dev size mtime_ns ctime_ns'", recs_ok,
              open(c.dstp("cv.npz", ".sha256")).read())
        check("happy: source atimes, mtimes and ctimes unchanged", all(key4(before[p]) == key4(after[p]) for p in NAMES))
        check("happy: no heartbeat line at the live 2 GiB spacing", '"step": "progress"' not in o, o)
        def stat_rows(step):
            return {r["file"]: (r["size"], r["ino"], r["dev"], r["mtime_ns"], r["ctime_ns"], r["atime_ns"]) for r in R if r["step"] == step}
        want_b = {n: (before[n].st_size, before[n].st_ino, before[n].st_dev, before[n].st_mtime_ns, before[n].st_ctime_ns, before[n].st_atime_ns) for n in NAMES}
        check("happy: each source's size, inode, device, mtime, ctime and atime recorded in pass1 and source-after",
              stat_rows("pass1") == want_b and stat_rows("source-after") == want_b, (stat_rows("pass1"), stat_rows("source-after")))
        sd = [r for r in R if r["step"] == "src-dir"]
        check("happy: the source directory's atime, mtime and ctime are recorded before and after",
              [r["when"] for r in sd] == ["before", "after"] and all((r["atime_ns"], r["mtime_ns"], r["ctime_ns"]) ==
                                                                     (sd_b.st_atime_ns, sd_b.st_mtime_ns, sd_b.st_ctime_ns) for r in sd), sd)
        dp = [r for r in R if r["step"] == "dest-parent"]
        check("happy: DEST_PARENT's lstat recorded before and after", [r["when"] for r in dp] == ["before", "after"], dp)
        rc2, o2 = c.run()
        check("a second run over complete finals (the verify-only launch): 6 resume-skips, rc 0, DONE, sums equal, nothing rewritten",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 6 and '"step": "copied"' not in o2 and '"state": "exists, equal"' in o2
              and last(o2) == "CFS-SET3 DONE files=6 bytes=%d copied=0 resume_skips=6" % tot and c.finals() == names, o2)

        c = Case(base, "heartbeat", progress="1000"); rc, o = c.run()
        ph = [r for r in recs(o) if r["step"] == "progress"]
        check("heartbeat: progress lines in the copy and in the CFS verify (of its partial) of every file (PROGRESS_EVERY 1000)",
              rc == 0 and {r["file"] for r in ph if r["phase"] == "copy"} == set(NAMES) and {r["file"].split(".partial.")[0] for r in ph if r["phase"] == "verify"} == set(NAMES)
              and all(".partial." in r["file"] for r in ph if r["phase"] == "verify"), o)
        rc2, o2 = c.run()
        check("heartbeat: the resume re-hash also beats", rc2 == 0 and {r["file"] for r in recs(o2) if r.get("phase") == "resume-rehash"} == set(NAMES), o2)

        def stop9(label, prep, extra="", **kw):
            c = Case(base, label, **kw); files = prep(c)
            rc, o = c.run(files)
            check(label + ": rc 9, nothing written (no DEST)" + extra, rc == 9 and not os.path.lexists(c.dest) and "CFS-SET3 FAIL" in o, o)
            return o

        stop9("size differs", lambda c: [(n, s + (1 if n == "cv.npz" else 0), m, t) for n, s, m, t in c.files])
        stop9("mtime_ns differs", lambda c: [(n, s, m + (1 if n == "mec_1_tdw.npy" else 0), t) for n, s, m, t in c.files])
        stop9("ctime_ns differs (chmod after the rows were taken)", lambda c: (os.chmod(c.srcp("2p2h_0_tdw.npy"), 0o600), c.files)[1])
        stop9("a source missing", lambda c: (os.remove(c.srcp("flux_3_bkgw.npy")), c.files)[1])
        def mklink(c):
            p = c.srcp("cv.npz"); real = os.path.join(c.d, "realcv"); os.rename(p, real); os.symlink(real, p); return c.files
        stop9("a source is a symlink", mklink)
        stop9("a source has nlink 2", lambda c: (os.link(c.srcp("zexp_2_bkgw.npy"), os.path.join(c.d, "extra")), c.rows())[1])
        stop9("DEST parent missing", lambda c: (shutil.rmtree(c.parent), c.files)[1])
        o = stop9("a source not owned by UID (UID = getuid()+1)", lambda c: c.files, uid="os.getuid() + 1")
        check("non-owner: the refusal names the uid", "expected regular, uid %d" % (os.getuid() + 1) in o, o)
        def parent_link(c):
            real = c.parent + "-real"; os.rename(c.parent, real); os.symlink(real, c.parent); return c.files
        o = stop9("DEST_PARENT is a symlink", parent_link)
        check("DEST_PARENT symlink: refused as not its own realpath", "is not a directory that is its own realpath" in o, o)
        def parent_file(c):
            os.rmdir(c.parent); open(c.parent, "w").write("x"); return c.files
        o = stop9("DEST_PARENT is a file", parent_file)
        check("DEST_PARENT file: refused as not a directory", "is not a directory that is its own realpath" in o, o)
        c = Case(base, "src-dir-symlink"); real = c.src + "-real"; os.rename(c.src, real); os.symlink(real, c.src)
        rc, o = c.run()
        check("SRC_DIR reached through a symlink: rc 9 (not its own realpath), nothing written",
              rc == 9 and "is not a directory that is its own realpath" in o and not os.path.lexists(c.dest), o)
        c = Case(base, "src-dir-under-link"); lk = os.path.join(base, "src-dir-under-link-L"); os.symlink(c.d, lk)
        c.src = os.path.join(lk, "src"); rc, o = c.run()
        check("SRC_DIR a real directory reached through a symlinked ancestor: rc 9 (not its own realpath), nothing written",
              rc == 9 and "%s is not a directory that is its own realpath" % c.src in o and not os.path.lexists(c.dest), o)
        c = Case(base, "dest-parent-under-link"); lk = os.path.join(base, "dest-parent-under-link-L"); os.symlink(c.d, lk)
        c.parent = os.path.join(lk, "cfs"); c.dest = os.path.join(c.parent, DESTN); rc, o = c.run()
        check("DEST_PARENT a real directory reached through a symlinked ancestor: rc 9 (not its own realpath), nothing written",
              rc == 9 and "%s is not a directory that is its own realpath" % c.parent in o and not os.listdir(os.path.join(c.d, "cfs")), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and 'zexp_2' in p:\n"
                "        q = SRC_DIR + '/cv.npz'; s = os.lstat(q); os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c = Case(base, "changed-after-copy", hook=hook); rc, o = c.run()
        check("a source copied earlier changes (mtime) before the end: rc 1, no SOURCE.SHA256SUMS",
              rc == 1 and "changed after the copy" in o and "SOURCE.SHA256SUMS" not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-read' and p.endswith('/cv.npz'):\n"
                "        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c = Case(base, "changed-before-read", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a source changes between pass 1 and its read: rc 1, its partial kept, no final for it",
              rc == 1 and "changed between pass 1 and its read" in o and has_partial(f, "cv.npz") and "cv.npz" not in f, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'heartbeat' and p.endswith('/mec_1_tdw.npy'):\n"
                "        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c = Case(base, "changed-during-read", hook=hook, progress="1000"); rc, o = c.run(); f = c.finals() or []
        check("a source's mtime changes during its read (read_noatime refuses): rc 1, its partial kept, earlier finals kept",
              rc == 1 and "changed during the read" in o and has_partial(f, "mec_1_tdw.npy") and "mec_1_tdw.npy" not in f
              and "flux_3_bkgw.npy" in f and last(o).startswith("CFS-SET3 FAIL ") and last(o).endswith("(the partial is kept)")
              and "Traceback" not in o, o)

        def atime_case(label, hook, progress, file_, when, finals_all=False):
            c = Case(base, label, hook=MOVER + hook, progress=progress); rc, o = c.run(); f = c.finals() or []
            pa = [l for l in o.splitlines() if l.startswith("PROTECTED-ATIME-MOVED ")]
            ok = rc == 7 and len(pa) == 1 and pa[0].split()[1].endswith(file_) and int(pa[0].split()[3]) - int(pa[0].split()[2]) == 10**9 \
                and last(o).startswith("CFS-SET3 FAIL a protected atime moved") and ("%s)" % when) in last(o) and "DONE" not in o \
                and "SOURCE.SHA256SUMS" not in f
            return c, rc, o, f, ok

        c, rc, o, f, ok = atime_case("atime-heartbeat", "def HOOK(stage, p):\n    if stage == 'heartbeat' and p.endswith('/flux_3_bkgw.npy'):\n        _moved.add(p)",
                                     "1000", "/flux_3_bkgw.npy", "heartbeat")
        check("a protected atime moves mid-read (at a heartbeat): rc 7, one PROTECTED-ATIME-MOVED line, its partial kept, no final "
              "or record for it, earlier finals kept", ok and has_partial(f, "flux_3_bkgw.npy") and "flux_3_bkgw.npy" not in f
              and "flux_3_bkgw.npy.sha256" not in f and "cv.npz" in f, (rc, f, o[-1500:]))
        c, rc, o, f, ok = atime_case("atime-before-open", "def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('cv.npz'):\n"
                                     "        _moved.add(SRC_DIR + '/flux_3_bkgw.npy')", "2 << 30", "/flux_3_bkgw.npy", "before-open")
        check("a protected atime moved before its open: rc 7 before any partial of that file", ok and not any(x.startswith("flux_3_bkgw.npy") for x in f)
              and "cv.npz" in f, (rc, f, o[-1500:]))
        c, rc, o, f, ok = atime_case("atime-before-read", "def HOOK(stage, p):\n    if stage == 'before-read' and p.endswith('/cv.npz'):\n"
                                     "        _moved.add(p)", "2 << 30", "/cv.npz", "before-read")
        check("a protected atime moved after the before-open check, before the read (seen by read_noatime's opening lstat): rc 7, "
              "its (empty) partial kept, no final", ok and has_partial(f, "cv.npz") and "cv.npz" not in f, (rc, f, o[-1500:]))
        hook = ("_ro = os.open\ndef _o(p, *a, **k):\n    fd = _ro(p, *a, **k)\n"
                "    if isinstance(p, str) and p == SRC_DIR + '/mec_1_tdw.npy':\n        _moved.add(p)\n    return fd\nos.open = _o\nHOOK = None")
        c, rc, o, f, ok = atime_case("atime-after-read", hook, "2 << 30", "/mec_1_tdw.npy", "after-read")
        check("a protected atime moved during a read with no heartbeat (seen by read_noatime's closing lstat): rc 7, partial kept, no final",
              ok and has_partial(f, "mec_1_tdw.npy") and "mec_1_tdw.npy" not in f, (rc, f, o[-1500:]))
        c, rc, o, f, ok = atime_case("atime-end", "def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('zexp_2'):\n"
                                     "        _moved.add(SRC_DIR + '/2p2h_0_bkgw.npy')", "2 << 30", "/2p2h_0_bkgw.npy", "end")
        check("a protected atime moved after its copy (the end check): rc 7, all 6 finals kept and equal, no sums",
              ok and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES), (rc, f, o[-1500:]))
        c, rc, o, f, ok = atime_case("atime-src-dir", "def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('zexp_2'):\n"
                                     "        _moved.add(SRC_DIR)", "2 << 30", "/src", "src-dir")
        check("the protected source DIRECTORY's atime moved: rc 7 even though all 6 copied and equal, no sums",
              ok and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES) and o.count('"step": "copied"') == 6, (rc, f, o[-1500:]))
        hook = ("def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('zexp_2'):\n"
                "        open(SRC_DIR + '/added-after-the-listing.npy', 'w').write('x')")
        c = Case(base, "src-dir-entry-added", hook=hook); rc, o = c.run()
        check("an entry added to the source directory during the run (its mtime moves): rc 1, no sums",
              rc == 1 and "changed during the run" in o and "SOURCE.SHA256SUMS" not in (c.finals() or []), o)

        # revision 2: every way out after pass 1 compares the atimes (run()'s sweep); rc 7 outranks 1 and 9
        hook = ("_ro = os.open\ndef _o(p, *a, **k):\n    if isinstance(p, str) and p == SRC_DIR + '/mec_1_tdw.npy':\n"
                "        _moved.add(p); s = _real_lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))\n"
                "    return _ro(p, *a, **k)\nos.open = _o\nHOOK = None")
        c, rc, o, f, ok = atime_case("atime-with-refusal", hook, "2 << 30", "/mec_1_tdw.npy", "sweep")
        check("(i) an atime move together with a read_noatime refusal: rc 7 from the sweep, one PROTECTED-ATIME-MOVED line, "
              "the refusal named, partial kept, no final", ok and "the run had stopped with rc 1" in last(o) and "changed between its lstat and its open" in last(o)
              and has_partial(f, "mec_1_tdw.npy") and "mec_1_tdw.npy" not in f, (rc, f, o[-1500:]))
        hook = ("_ro = os.open\ndef _o(p, *a, **k):\n    if isinstance(p, str) and p == SRC_DIR + '/mec_1_tdw.npy':\n        _moved.add(p)\n"
                "    return _ro(p, *a, **k)\nos.open = _o\n_rw = os.write\ndef _w(fd, b):\n    if _moved:\n"
                "        raise OSError(errno.EDQUOT, 'injected EDQUOT')\n    return _rw(fd, b)\nos.write = _w\nHOOK = None")
        c, rc, o, f, ok = atime_case("atime-with-write-error", hook, "2 << 30", "/mec_1_tdw.npy", "sweep")
        check("(ii) an atime move together with an OSError on the CFS write: rc 7 from the sweep, the OSError named, partial kept, no final",
              ok and "the run had stopped with rc 1: OSError" in last(o) and "injected EDQUOT" in last(o)
              and has_partial(f, "mec_1_tdw.npy") and "mec_1_tdw.npy" not in f, (rc, f, o[-1500:]))
        hook = ("def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('zexp_2'):\n"
                "        q = SRC_DIR + '/2p2h_0_bkgw.npy'; _moved.add(q); s = _real_lstat(q); os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c, rc, o, f, ok = atime_case("atime-with-end-key", hook, "2 << 30", "/2p2h_0_bkgw.npy", "end")
        check("(iii) an atime move together with a key change at the end loop: rc 7 at the end check itself (the atime before the key), no sums",
              ok and "changed after the copy" not in o, (rc, f, o[-1500:]))
        hook = ("_rw = os.write\n_g = [0]\nTGT = SRC_DIR + '/mec_1_tdw.npy'\n_ro = os.open\ndef _o(p, *a, **k):\n"
                "    if isinstance(p, str) and p == TGT:\n        _moved.add(p)\n    return _ro(p, *a, **k)\nos.open = _o\n"
                "def _w(fd, b):\n    if _moved:\n        _g[0] = 1; raise OSError(errno.EIO, 'injected EIO')\n    return _rw(fd, b)\nos.write = _w\n"
                "_ml = os.lstat\ndef _l2(p, *a, **k):\n    if p == TGT and _g[0]:\n        _g[0] += 1\n"
                "        if _g[0] > 2:\n            raise FileNotFoundError(2, 'injected: gone')\n    return _ml(p, *a, **k)\nos.lstat = _l2\nHOOK = None")
        c, rc, o, f, ok = atime_case("atime-sweep-lstat-error", hook, "2 << 30", "/mec_1_tdw.npy", "sweep")
        check("the sweep's own lstat fails but the read's closing lstat (READS) holds the move: rc 7, and the lstat error is on the FAIL line",
              ok and "the atime sweep could not lstat 1 path(s)" in last(o) and "injected: gone" in last(o), (rc, f, o[-1500:]))
        hook = ("_g = set()\n_pl = os.lstat\ndef _l4(p, *a, **k):\n    if p in _g:\n        raise FileNotFoundError(2, 'injected: gone')\n"
                "    return _pl(p, *a, **k)\nos.lstat = _l4\n"
                "def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('cv.npz'):\n"
                "        q = SRC_DIR + '/flux_3_bkgw.npy'; _moved.add(q); _am = globals()['atime_moved']\n"
                "        def _w(*a):\n            _g.add(q); _am(*a)\n        globals()['atime_moved'] = _w")
        c, rc, o, f, ok = atime_case("atime-sweep-blind", hook, "2 << 30", "/flux_3_bkgw.npy", "before-open")
        check("a move caught before the open whose file the sweep then cannot lstat (no read of it in READS): the handler's own "
              "rc 7 stands, the lstat error on the FAIL line", ok and "the run had stopped with rc" not in last(o)
              and "the atime sweep could not lstat 1 path(s)" in last(o) and "injected: gone" in last(o)
              and not any(x.startswith("flux_3_bkgw.npy") for x in f), (rc, f, o[-1500:]))
        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and p.startswith('zexp_2'):\n"
                "        _moved.add(SRC_DIR); raise ValueError('injected ValueError')")
        c, rc, o, f, ok = atime_case("atime-with-exception", hook, "2 << 30", "/src", "sweep")
        check("any other exception with the source DIRECTORY's atime moved: rc 7 from the sweep, the exception named, no traceback",
              ok and "the run had stopped with rc 1: ValueError: injected ValueError" in last(o) and "Traceback" not in o, (rc, f, o[-1500:]))
        hook = ("_c = [0]\n_pl = os.lstat\ndef _l3(p, *a, **k):\n    if p == SRC_DIR + '/cv.npz':\n"
                "        _c[0] += 1\n        if _c[0] > 1:\n            _moved.add(p)\n    return _pl(p, *a, **k)\nos.lstat = _l3\nHOOK = None")
        c = Case(base, "atime-with-stop9", hook=MOVER + hook); shutil.rmtree(c.parent); rc, o = c.run()
        pa = [l for l in o.splitlines() if l.startswith("PROTECTED-ATIME-MOVED ")]
        check("an atime move with a stop before any write (DEST_PARENT missing, rc 9): rc 7 outranks 9, one line, nothing written",
              rc == 7 and len(pa) == 1 and pa[0].split()[1].endswith("/cv.npz") and "the run had stopped with rc 9" in last(o)
              and not os.path.lexists(c.parent), o)
        hook = "def HOOK(stage, p):\n    if stage == 'before-verify' and p.startswith('cv.npz'):\n        raise ValueError('injected ValueError')"
        c = Case(base, "other-exception", hook=hook); rc, o = c.run()
        check("any other exception (no atime move): rc 1, 'CFS-SET3 FAIL ValueError: ...', no traceback",
              rc == 1 and last(o) == "CFS-SET3 FAIL ValueError: injected ValueError" and "Traceback" not in o, o)
        # the heartbeat's lstat comes before its line: a move with a dead pipe still exits 7
        c = Case(base, "broken-pipe-atime", progress="1000"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = MOVER + ("def HOOK(stage, p):\n    if stage == 'before-read' and p.endswith('/cv.npz') and not os.path.exists(%r):\n"
                          "        open(%r, 'w').close(); t = time.time()\n        while not os.path.exists(%r) and time.time() - t < 60:\n"
                          "            time.sleep(0.05)\n        _moved.add(p)") % (fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed and an atime moved before a heartbeat: the heartbeat's lstat (before its line) sees it: exit 7, partial kept, no final",
              held and rc1 == 7 and has_partial(f, "cv.npz") and "cv.npz" not in f, (rc1, f))
        # an lstat error on an existing final at resume: rc 1, the source never opened
        c = Case(base, "resume-lstat-error"); rc0, o0 = c.run(); flag = os.path.join(c.d, "source-opened")
        c.hook = ("_rl = os.lstat\ndef _l(p, *a, **k):\n    if (p == 'cv.npz' and 'dir_fd' in k) or p == DEST + '/cv.npz':\n"
                  "        raise PermissionError(13, 'injected EACCES on the final')\n    return _rl(p, *a, **k)\nos.lstat = _l\n"
                  "_ro = os.open\ndef _o(p, *a, **k):\n    if p == SRC_DIR + '/cv.npz':\n        open(%r, 'w').close()\n"
                  "    return _ro(p, *a, **k)\nos.open = _o\nHOOK = None") % flag
        rc, o = c.run()
        check("(iv) an lstat error (EACCES) on an existing final at resume: rc 1 naming it, the source not opened, nothing copied",
              rc0 == 0 and rc == 1 and "lstat %s/cv.npz: " % c.dest in last(o) and "injected EACCES on the final" in last(o)
              and not os.path.exists(flag) and '"step": "copied"' not in o, o)
        # the name-prefix assert: a name that is another's plus a dot never starts
        c = Case(base, "name-prefix"); rc, o = c.run(files=c.files + [("cv.npz.1", 1, 1, 1)])
        check("FILES with a name that is another's plus a dot: refused at start (AssertionError), nothing written",
              rc != 0 and "AssertionError" in o and not os.path.lexists(c.dest) and '"step": "start"' not in o, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and p.startswith('flux_3'):\n"
                "        fd = os.open(DEST + '/' + p, os.O_WRONLY); os.pwrite(fd, b'Z', 7); os.close(fd)")
        c = Case(base, "cfs-corrupt", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("the CFS copy differs from the source: rc 1, no final, no .sha256 for it",
              rc == 1 and "differs from the source" in o and "flux_3_bkgw.npy" not in f and "flux_3_bkgw.npy.sha256" not in f, o)

        hook = "def HOOK(stage, p):\n    if stage == 'before-verify' and p.startswith('cv.npz'):\n        raise OSError(5, 'injected EIO')"
        c = Case(base, "oserror", hook=hook); rc, o = c.run()
        check("an OSError mid-run: rc 1 and the last line is 'CFS-SET3 FAIL OSError: ...' (no traceback)",
              rc == 1 and last(o).startswith("CFS-SET3 FAIL OSError: ") and "injected EIO" in last(o) and "Traceback" not in o, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and p.startswith('flux_3') and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "drop"); flag = os.path.join(c.d, "dropped"); c.hook = hook % (flag, flag)
        rc1, o1 = c.run(); f1 = c.finals() or []
        check("a drop after a verify, before the link: earlier finals and that file's own verified partial, no final",
              rc1 == 137 and has_partial(f1, "flux_3_bkgw.npy") and "flux_3_bkgw.npy" not in f1 and "cv.npz" in f1, (f1, o1))
        rc2, o2 = c.run(); f2 = c.finals() or []
        check("the rerun resumes: 3 resume-skips, the leftover partial removed and logged, rc 0, every final equals its source",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 3 and not any(".partial" in x for x in f2)
              and sum(r["step"] == "removed-leftover" and r["file"].startswith("flux_3_bkgw.npy.partial.") for r in recs(o2)) == 1
              and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES), o2)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('cv.npz') and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "crash-before-record"); flag = os.path.join(c.d, "dropped"); c.hook = hook % (flag, flag)
        rc1, o1 = c.run(); f1 = c.finals() or []
        vl = [r for r in recs(o1) if r["step"] == "verified" and r["file"] == "cv.npz"]
        check("a crash after the link, before the record: the final exists without a record; the run log's verified line holds its sha256",
              rc1 == 137 and "cv.npz" in f1 and "cv.npz.sha256" not in f1 and len(vl) == 1 and vl[0]["sha256"] == sha(c.srcp("cv.npz")), (f1, o1))
        rc2, o2 = c.run()
        check("the rerun refuses that final: rc 1 'without its .sha256 record' naming the verified line; the source is not re-read",
              rc2 == 1 and "without its .sha256 record" in o2 and "verified line" in o2 and '"step": "copied"' not in o2, o2)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-record' and p.startswith('cv.npz'):\n"
                "        open(DEST + '/' + p, 'w').write('another instance')")
        c = Case(base, "record-appears", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a record appears before its no-clobber link (EEXIST): rc 1, that record not replaced, the final kept",
              rc == 1 and "appeared before its link" in o and open(c.dstp("cv.npz", ".sha256")).read() == "another instance" and "cv.npz" in f, (f, o))
        hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and p.startswith('cv.npz'):\n"
                "        open(DEST + '/cv.npz', 'w').write('another instance')")
        c = Case(base, "final-appears", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a final appears before the link (EEXIST): rc 1 'another instance finished this file', that final not replaced, partial kept",
              rc == 1 and "another instance finished this file" in o and open(c.dstp("cv.npz")).read() == "another instance"
              and has_partial(f, "cv.npz"), (f, o))

        # one instance: a second launch while the first holds the lock
        c = Case(base, "lock-race"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "2p2h_0_bkgw", fl, fl, rel)
        p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
        held = wait_for(fl)
        rc2, o2 = c.run(timeout=60)
        open(rel, "w").close(); rc1 = p1.wait(timeout=120); o1 = open(os.path.join(c.d, "first.out")).read()
        check("a second instance while the first holds the lock: rc 9 'another instance holds', nothing of its own written",
              held and rc2 == 9 and "another instance holds" in o2 and '"step": "copied"' not in o2, o2)
        check("the first instance then completes: rc 0, DONE, 6 finals equal their sources",
              rc1 == 0 and last(o1).startswith("CFS-SET3 DONE files=6") and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES), o1)

        # a dead ssh pipe: the next heartbeat ends the process, leaving only a .partial
        c = Case(base, "broken-pipe", progress="1000"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "2p2h_0_bkgw", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed mid-file (its verify): the process ends rc 1 at its next heartbeat; only its partial, no final, no record",
              held and rc1 == 1 and has_partial(f, "2p2h_0_bkgw.npy") and "2p2h_0_bkgw.npy" not in f and "2p2h_0_bkgw.npy.sha256" not in f
              and not any(x.startswith("2p2h_0_tdw") for x in f), (rc1, f, open(os.path.join(c.d, "popen.err")).read()))
        c = Case(base, "broken-pipe-verified"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "2p2h_0_bkgw", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed before a verify, no heartbeat (live spacing): rc 1 at the 'verified' line; no final, no record",
              held and rc1 == 1 and has_partial(f, "2p2h_0_bkgw.npy") and "2p2h_0_bkgw.npy" not in f and "2p2h_0_bkgw.npy.sha256" not in f, (rc1, f))

        # resume refusals: each leaves every final as it was
        def resumed(label, damage, msg, timeout=300):
            c = Case(base, label); rc, o = c.run()
            damage(c)
            snap = {x: sha(os.path.join(c.dest, x)) for x in c.finals() if os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x))}
            rc2, o2 = c.run(timeout=timeout)
            kept = all(sha(os.path.join(c.dest, x)) == h for x, h in snap.items() if os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x)))
            check(label + ": rc 1 '" + msg + "', no final overwritten", rc == 0 and rc2 == 1 and msg in o2 and kept and '"step": "copied"' not in o2, o2)
            return c

        def tamper(c):
            p = c.dstp("mec_1_tdw.npy"); b = open(p, "rb").read(); open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        resumed("resume: a final does not match its record", tamper, "does not match its .sha256 record")
        resumed("resume: a final without its record", lambda c: os.remove(c.dstp("zexp_2_bkgw.npy", ".sha256")), "without its .sha256")
        def rekey(c):
            r = c.dstp("cv.npz", ".sha256"); t_ = open(r).read().splitlines(); k = t_[1].split(); k[5] = str(int(k[5]) + 1)
            open(r, "w").write(t_[0] + "\n" + " ".join(k) + "\n")
        resumed("resume: the recorded source key differs from the source's", rekey, "is not the recorded")
        def final_link(c):
            os.remove(c.dstp("2p2h_0_tdw.npy")); os.symlink(c.srcp("2p2h_0_tdw.npy"), c.dstp("2p2h_0_tdw.npy"))
        resumed("resume: a final is a symlink", final_link, "2p2h_0_tdw.npy exists and is not a regular file")
        def final_fifo(c):
            os.remove(c.dstp("cv.npz")); os.mkfifo(c.dstp("cv.npz"))
        resumed("resume: a final is a FIFO", final_fifo, "cv.npz exists and is not a regular file", timeout=30)
        resumed("resume: an empty record", lambda c: open(c.dstp("flux_3_bkgw.npy", ".sha256"), "w").close(), "is empty or malformed")
        resumed("resume: a one-line record",
                lambda c: open(c.dstp("mec_1_tdw.npy", ".sha256"), "w").write(sha(c.srcp("mec_1_tdw.npy")) + "  mec_1_tdw.npy\n"), "is empty or malformed")
        def rec_link(c):
            r = c.dstp("zexp_2_bkgw.npy", ".sha256"); keep = os.path.join(c.d, "rec-copy"); shutil.copy(r, keep); os.remove(r); os.symlink(keep, r)
        resumed("resume: a record is a symlink (to a valid copy)", rec_link, "zexp_2_bkgw.npy.sha256 is not a regular file")
        def rec_dir(c):
            os.remove(c.dstp("2p2h_0_bkgw.npy", ".sha256")); os.mkdir(c.dstp("2p2h_0_bkgw.npy", ".sha256"))
        resumed("resume: a record is a directory", rec_dir, "2p2h_0_bkgw.npy.sha256 is not a regular file")
        resumed("resume: a record is a FIFO", lambda c: (os.remove(c.dstp("cv.npz", ".sha256")), os.mkfifo(c.dstp("cv.npz", ".sha256"))),
                "cv.npz.sha256 is not a regular file", timeout=30)
        def rec_long(c):
            r_ = c.dstp("2p2h_0_tdw.npy", ".sha256"); t_ = open(r_).read().rstrip("\n"); open(r_, "w").write(t_ + " " * 5000 + "\n")
        resumed("resume: a valid record padded past 4096 bytes", rec_long, "is longer than 4096 bytes")
        c = Case(base, "sums-differ"); rc, o = c.run(); open(os.path.join(c.dest, "SOURCE.SHA256SUMS"), "a").write("x\n"); rc2, o2 = c.run()
        check("resume over complete finals with a SOURCE.SHA256SUMS that differs: rc 1, the file kept",
              rc == 0 and rc2 == 1 and "differs from this run's sums" in o2 and open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read().endswith("x\n"), o2)

        c = Case(base, "dest-is-file"); open(c.dest, "w").write("x"); rc, o = c.run()
        check("DEST exists as a file: rc 9 'exists and is not our directory', untouched",
              rc == 9 and "exists and is not our directory" in o and open(c.dest).read() == "x", o)

        # leftovers: only `<name>.<kind>.<host>.<pid>` is removed (and logged); any other `<name>.` name stops the run
        c = Case(base, "stale-leftovers"); os.makedirs(c.dest)
        junk = ["cv.npz.partial.otherhost.123", "cv.npz.partial.login22.nersc.gov.9", "flux_3_bkgw.npy.sha256.tmp.otherhost.9",
                "SOURCE.SHA256SUMS.tmp.otherhost.7"]
        for j in junk:
            open(os.path.join(c.dest, j), "w").write("junk" * 999)
        rc, o = c.run(); f = c.finals() or []
        rm = sorted(r["file"] for r in recs(o) if r["step"] == "removed-leftover")
        check("leftover partials and temps with a valid <host>.<pid> tag are removed and logged; rc 0, every final equals its source",
              rc == 0 and rm == sorted(junk) and not any(j in f for j in junk) and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES), (rm, f, o))
        for label, bad in (("an untagged partial", "cv.npz.partial"), ("a partial without a pid", "cv.npz.partial.otherhost"),
                           ("an untagged record temp", "cv.npz.sha256.tmp"), ("another name under the file's prefix", "cv.npz.bak"),
                           ("a tag with a slash-free but invalid character", "cv.npz.partial.host_x.12"),
                           ("a valid tag followed by more", "cv.npz.partial.otherhost.12~")):
            c = Case(base, "tag-" + label.replace(" ", "-")); os.makedirs(c.dest); open(os.path.join(c.dest, bad), "w").write("x")
            rc, o = c.run(); f = c.finals() or []
            check("%s (%s): rc 1 'not a name this tool writes', it is left, no final for that file" % (label, bad),
                  rc == 1 and "not a name this tool writes" in o and bad in f and "cv.npz" not in f, o)
        c = Case(base, "leftover-not-regular"); os.makedirs(os.path.join(c.dest, "cv.npz.partial.otherhost.5"))
        rc, o = c.run()
        check("a leftover name that is not a regular file: rc 1, a human looks", rc == 1 and "is a leftover name but not a regular file" in o, o)
        hook = ("_rl = os.lstat\ndef _l(p, *a, **k):\n    if isinstance(p, str) and p.endswith('.partial.gone.1') and 'dir_fd' in k:\n"
                "        os.unlink(p, dir_fd=k['dir_fd'])\n    return _rl(p, *a, **k)\nos.lstat = _l\nHOOK = None")
        c = Case(base, "leftover-gone", hook=hook); os.makedirs(c.dest); open(os.path.join(c.dest, "cv.npz.partial.gone.1"), "w").write("x")
        rc, o = c.run()
        check("a listed leftover removed by another instance before its lstat (ENOENT): logged 'leftover-gone', the run goes on, rc 0",
              rc == 0 and any(r["step"] == "leftover-gone" and r["file"] == "cv.npz.partial.gone.1" for r in recs(o)) and last(o).startswith("CFS-SET3 DONE"), o)

        # the lock not honoured (as on a filesystem whose fcntl locks are node-local): two live instances over one file
        NOLOCK = "fcntl.lockf = lambda *a, **k: None\n"
        for stage, label in (("before-verify", "first held mid-file, before its verify"), ("before-link", "first held after its verify, before its link")):
            c = Case(base, "nolock-" + stage); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
            c.hook = NOLOCK + BLOCK_HOOK % (stage, "2p2h_0_bkgw", fl, fl, rel)
            p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
            held = wait_for(fl)
            first_part = [x for x in (c.finals() or []) if x.startswith("2p2h_0_bkgw.npy.partial.")]
            rc2, o2 = c.run(timeout=120)
            open(rel, "w").close()
            try:
                rc1 = p1.wait(timeout=120)
            except subprocess.TimeoutExpired:
                p1.kill(); rc1 = "TIMEOUT"
            o1 = open(os.path.join(c.d, "first.out")).read(); f = c.finals() or []
            check("no lock, %s: the second removes the first's partial (logged) and finishes rc 0, DONE" % label,
                  held and len(first_part) == 1 and rc2 == 0 and last(o2).startswith("CFS-SET3 DONE")
                  and any(r["step"] == "removed-leftover" and r["file"] == first_part[0] for r in recs(o2)), (first_part, o2))
            check("no lock, %s: the first then fails rc 1 and takes no final; all 6 finals equal their sources, no partial left" % label,
                  rc1 == 1 and '"step": "copied"' not in o1 and all(sha(c.dstp(n)) == sha(c.srcp(n)) for n in NAMES)
                  and not any(".partial" in x for x in f), (rc1, o1[-800:], f))

        # errors: lockf other than EAGAIN/EACCES, and an OSError before anything is written
        c = Case(base, "lockf-enolck", hook="def _nolck(*a, **k):\n    raise OSError(errno.ENOLCK, 'injected ENOLCK')\nfcntl.lockf = _nolck\nHOOK = None")
        rc, o = c.run()
        check("lockf fails with ENOLCK: its own FAIL text (not 'another instance holds'), rc 1 after the mkdir, no partial",
              rc == 1 and "lockf on" in last(o) and "injected ENOLCK" in last(o) and "another instance holds" not in o
              and not any(".partial" in x for x in (c.finals() or [])), o)
        c = Case(base, "oserror-nothing-written", hook=("_ro = os.open\ndef _o(p, *a, **k):\n    if str(p).endswith('.cfs-set3.lock'):\n"
                                                        "        raise PermissionError(13, 'injected EACCES on the lock file')\n    return _ro(p, *a, **k)\n"
                                                        "os.open = _o\nHOOK = None"))
        os.makedirs(c.dest)
        rc, o = c.run()
        check("an uncaught OSError before anything is written: rc 9 and 'CFS-SET3 FAIL PermissionError: ...'",
              rc == 9 and last(o).startswith("CFS-SET3 FAIL PermissionError: ") and os.listdir(c.dest) == [], o)

        # check_vs_listing_set3.py: each OUT's recorded atimes against the listing
        def chk(label, lines, listing=None, make=True, tail="CFS-SET3 FAIL x\n", mkdir=True):
            od_ = os.path.join(base, "chk-" + label)
            if mkdir:
                os.makedirs(od_)
            if make:
                open(os.path.join(od_, "copy.jsonl"), "w").write("".join(json.dumps(x) + "\n" for x in lines) + tail)
            r = subprocess.run(["/usr/bin/python3", "-I", "-B", CHK, od_] + ([listing] if listing else [lfile]), capture_output=True, text=True, timeout=120)
            return r.returncode, r.stdout + r.stderr
        P = [{"step": "pass1", "file": r[0], "atime_ns": r[4]} for r in L]
        SA = [{"step": "source-after", "file": r[0], "atime_ns": r[4]} for r in L]
        SD = [{"step": "src-dir", "when": w, "atime_ns": LSELF[4], "mtime_ns": LSELF[3], "ctime_ns": LSELF[5]} for w in ("before", "after")]
        rc, o = chk("ok", SD[:1] + P + SA + SD[1:])
        check("atime check: 701 pass1 + 701 source-after + 2 src-dir equal to the listing: exit 0, OK with the counts",
              rc == 0 and last(o).startswith("ATIME-CHECK OK") and "file_records=1402 dir_records=2" in last(o), o)
        bad = [dict(x) for x in P]; bad[300]["atime_ns"] += 1
        rc, o = chk("one-differs", SD[:1] + bad)
        check("atime check: one planted pass1 difference: exit 1, an ATIME-DIFFERS line naming that file, DIFFERS",
              rc == 1 and ("ATIME-DIFFERS %s/%s listed %d recorded %d" % (LROOT, L[300][0], L[300][4], L[300][4] + 1)) in o
              and o.count("ATIME-DIFFERS ") == 1 and last(o).startswith("ATIME-CHECK DIFFERS 1 record"), o)
        bad = [dict(x) for x in SA]; bad[0]["atime_ns"] -= 1
        rc, o = chk("after-differs", P + bad)
        check("atime check: one planted source-after difference: exit 1", rc == 1 and ("ATIME-DIFFERS %s/%s" % (LROOT, L[0][0])) in o, o)
        d2 = [dict(x) for x in SD]; d2[1]["atime_ns"] += 5
        rc, o = chk("dir-atime", P + d2)
        check("atime check: the directory's atime differs: exit 1 naming the directory", rc == 1 and ("ATIME-DIFFERS %s listed" % LROOT) in o, o)
        d3 = [dict(x) for x in SD]; d3[1]["mtime_ns"] += 5
        rc, o = chk("dir-mtime", P + d3)
        check("atime check: only the directory's mtime differs: exit 3, DIR-CHANGED", rc == 3 and last(o).startswith("ATIME-CHECK DIR-CHANGED"), o)
        rc, o = chk("empty", [])
        check("atime check: an OUT that stopped before pass 1 (no records): exit 0 with zero counts",
              rc == 0 and "file_records=0 dir_records=0" in last(o), o)
        rc, o = chk("missing", [], make=False)
        check("atime check: an OUT without copy.jsonl (failed before ssh): nothing to compare, exit 0, copy_jsonl=absent",
              rc == 0 and "file_records=0 dir_records=0 truncated_last_line=0 copy_jsonl=absent" in last(o), o)
        rc, o = chk("no-out-dir", [], make=False, mkdir=False)
        check("atime check: no OUT directory at all: exit 2", rc == 2 and last(o).startswith("ATIME-CHECK ERROR no OUT directory"), o)
        rc, o = chk("partial", SD[:1] + P[:299])
        check("atime check: a run stopped in pass 1 (299 pass1 lines, equal): exit 0, counts 299 + 1",
              rc == 0 and "file_records=299 dir_records=1 truncated_last_line=0" in last(o), o)
        bad = [dict(x) for x in P[:299]]; bad[150]["atime_ns"] += 3
        rc, o = chk("partial-differs", bad)
        check("atime check: a partial log still fails on a difference it shows: exit 1 naming that file",
              rc == 1 and ("ATIME-DIFFERS %s/%s" % (LROOT, L[150][0])) in o, o)
        cut = '{"step": "pass1", "file": "' + L[10][0] + '", "atime_'
        rc, o = chk("truncated", P[:10], tail=cut)
        check("atime check: the last line cut mid-line (a dead pipe): skipped and counted, exit 0, 10 compared",
              rc == 0 and "file_records=10 dir_records=0 truncated_last_line=1" in last(o), o)
        bad = [dict(x) for x in P[:10]]; bad[2]["atime_ns"] += 1
        rc, o = chk("truncated-differs", bad, tail=cut)
        check("atime check: a cut last line does not hide a difference before it: exit 1", rc == 1 and "truncated_last_line=1" in last(o), o)
        rc, o = chk("garbage-mid", P[:3], tail="{not json\n" + json.dumps(P[3]) + "\n")
        check("atime check: an unparsable line that is not the last: exit 2", rc == 2 and "(not the last) does not parse" in o, o)
        rc, o = chk("unknown", [{"step": "pass1", "file": "cv.npz.other", "atime_ns": 1}])
        check("atime check: a file not in the listing: exit 2", rc == 2 and "not a listed file" in o, o)
        wrongl = os.path.join(base, "wrong-listing.json.gz"); open(wrongl, "wb").write(raw + b"\0")
        rc, o = chk("wrong-listing", P, listing=wrongl)
        check("atime check: a listing whose sha256 is not the pinned one: exit 2", rc == 2 and "is missing or not sha256" in o, o)

        # the launcher's gates, with a fake ssh
        L = os.path.join(base, "launcher"); os.makedirs(os.path.join(L, "bin"))
        ssh = os.path.join(L, "bin", "ssh")
        open(ssh, "w").write("#!/bin/bash\nprintf '%s\\n' \"$@\" > \"$FAKE_ARGS\"\ncat > \"$FAKE_STDIN\"\necho 'CFS-SET3 DONE files=701 bytes=71581937610'\n")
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
        shtxt = open(SH).read()
        check("the launcher pins this script's sha256 and the atime check's", "SCRIPT_SHA=%s\n" % sha(PY) in shtxt
              and "CHECK_SHA=%s\n" % sha(CHK) in shtxt, re.findall(r"(?:SCRIPT|CHECK)_SHA=\S+", shtxt))

        def launch(cert="good", lockok=True, gosha=None, batt="", extra=(), script_edit=False, check_edit=False):
            blk = 'SSH=%s\nPMSET=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nCAFF=""\nLISTING=%s\n' % (ssh, pm, lock, certs[cert], outroot, lfile)
            t = rewrite(SH, blk)
            sp = os.path.join(L, "connect_cfs_set3.sh"); open(sp, "w").write(t)
            shutil.copy(PY, os.path.join(L, "cfs_set3_copy.py"))
            shutil.copy(CHK, os.path.join(L, "check_vs_listing_set3.py"))
            if script_edit:
                open(os.path.join(L, "cfs_set3_copy.py"), "a").write("\n")
            if check_edit:
                open(os.path.join(L, "check_vs_listing_set3.py"), "a").write("\n")
            if lockok == "other": open(lock, "w").write("token=ACK-COV2D-OTHER\n")
            elif lockok: open(lock, "w").write("token=ACK-COV2D-CFS3-TEST\n")
            elif os.path.exists(lock): os.remove(lock)
            env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": L, "FAKE_ARGS": os.path.join(L, "args.txt"),
                   "FAKE_STDIN": os.path.join(L, "stdin.bin"), "FAKE_BATT": batt}
            for f in ("args.txt", "stdin.bin"):
                if os.path.exists(os.path.join(L, f)): os.remove(os.path.join(L, f))
            r = subprocess.run(["/bin/bash", sp, gosha or sha(sp), "ACK-COV2D-CFS3-TEST"] + list(extra), capture_output=True, text=True, env=env, timeout=120)
            return r.returncode, r.stdout + r.stderr, os.path.exists(os.path.join(L, "args.txt"))

        rc, o, called = launch()
        outs = sorted(os.listdir(outroot)) if os.path.isdir(outroot) else []
        od = os.path.join(outroot, outs[-1]) if outs else ""
        check("launcher happy: rc 0, ssh called once with the pinned script on stdin",
              rc == 0 and called and open(os.path.join(L, "stdin.bin"), "rb").read() == open(PY, "rb").read(), o)
        args = open(os.path.join(L, "args.txt")).read().splitlines() if called else []
        check("launcher happy: the remote command is exactly remote-command.txt (root_6_28 python, nice 19, timeout 7200, -I -B -S -)",
              od and args and args[-1] == open(os.path.join(od, "remote-command.txt")).read().rstrip("\n")
              and "nice -n 19" in args[-1] and "timeout -k 10 7200" in args[-1] and "/envs/root_6_28/bin/python3 -I -B -S -" in args[-1]
              and args[-2] == "saul.nersc.gov", args)
        check("launcher happy: OUT holds ssh-rc 0, both shas, window, utc", od and open(os.path.join(od, "ssh-rc.txt")).read() == "0\n"
              and all(os.path.exists(os.path.join(od, f)) for f in ("script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt", "copy.jsonl", "copy.err")), o)
        for label, kw, code, msg in (("check-only", dict(extra=["--check-only"]), 0, "check-only: no connect made"),
                                     ("wrong GO sha", dict(gosha="0" * 64), 3, "not the GO's"),
                                     ("script edited", dict(script_edit=True), 3, "not the pinned"),
                                     ("atime check edited", dict(check_edit=True), 3, "the atime check is"),
                                     ("battery", dict(batt="1"), 3, "not on AC power"),
                                     ("no window lock", dict(lockok=False), 3, "no held cov2d window"),
                                     ("lock holds another token", dict(lockok="other"), 3, "no held cov2d window"),
                                     ("cert under 9000 s", dict(cert="short"), 4, "under 9000")):
            n0 = len(os.listdir(outroot)) if os.path.isdir(outroot) else 0
            rc, o, called = launch(**kw)
            n1 = len(os.listdir(outroot)) if os.path.isdir(outroot) else 0
            check("launcher %s: rc %d with its own message, no ssh, no new OUT" % (label, code),
                  rc == code and msg in o and (code == 0 or "gates passed" not in o) and not called and n1 == n0, o)
        rc, o, called = launch(extra=["--check-only"])
        check("launcher check-only after one OUT: its atime check ran (OK, 1 earlier OUT)", rc == 0 and "ATIME-CHECK OK" in o and "on 1 earlier OUT(s)" in o, o)
        # short or partial earlier OUTs never block a later launch (the director, 2026-12-07)
        short = {"copy-20990101T000001Z": None,                                              # failed before ssh: no copy.jsonl
                 "copy-20990101T000002Z": "",                                                # failed at ssh: empty log
                 "copy-20990101T000003Z": "".join(json.dumps({"step": "pass1", "file": r[0], "atime_ns": r[4]}) + "\n" for r in LROWS[:299])
                                          + "CFS-SET3 FAIL x\n",                             # stopped rc 9 at file 300
                 "copy-20990101T000004Z": json.dumps({"step": "pass1", "file": LROWS[0][0], "atime_ns": LROWS[0][4]}) + "\n"
                                          + '{"step": "pass1", "file": "' + LROWS[1][0] + '", "atime_'}     # cut mid-line
        for k, v in short.items():
            os.makedirs(os.path.join(outroot, k))
            if v is not None:
                open(os.path.join(outroot, k, "copy.jsonl"), "w").write(v)
        rc, o, called = launch(extra=["--check-only"])
        check("launcher check-only over 4 short earlier OUTs (no copy.jsonl, empty, 299 pass1 lines, cut mid-line): each checks OK, gates pass",
              rc == 0 and "on 5 earlier OUT(s)" in o and o.count("ATIME-CHECK OK") == 5 and "file_records=299 " in o
              and "truncated_last_line=1" in o and "copy_jsonl=absent" in o, o)
        for k in short:
            shutil.rmtree(os.path.join(outroot, k))
        for label, content, code_ in (("an earlier OUT whose pass1 atime differs from the listing", json.dumps({"step": "pass1", "file": LROWS[5][0], "atime_ns": LROWS[5][4] + 7}) + "\n", 1),
                                      ("an earlier OUT with an unparsable line before its last", "{not json\n" + json.dumps({"step": "lock"}) + "\n", 2)):
            pd = os.path.join(outroot, "copy-20990101T000000Z"); os.makedirs(pd)
            open(os.path.join(pd, "copy.jsonl"), "w").write(content)
            n0 = len(os.listdir(outroot)); rc, o, called = launch(); n1 = len(os.listdir(outroot))
            check("launcher refuses after %s: rc 5 naming the check's exit %d, no ssh, no new OUT" % (label, code_),
                  rc == 5 and ("the atime check of %s exited %d" % (pd, code_)) in o and "gates passed" not in o and not called and n1 == n0, o)
            shutil.rmtree(pd)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    bad = [n for n, ok in results if not ok]
    print("%d checks, %d FAIL%s" % (len(results), len(bad), "" if not bad else ": " + "; ".join(bad)))
    print("ALL PASS" if not bad else "FAILED")
    sys.exit(1 if bad else 0)


def key4(s):
    return (s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_atime_ns)


if __name__ == "__main__":
    main()
