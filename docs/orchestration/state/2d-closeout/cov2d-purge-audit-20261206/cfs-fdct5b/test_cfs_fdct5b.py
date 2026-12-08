"""Tests of the fd-ct-5b CFS copy: cfs_fdct5b_copy.py run locally on small fixtures, and connect_cfs_fdct5b.sh's gates
with a fake ssh. No network, no NERSC. A port of ../cfs-set1/test_cfs_set1.py: the twelve playlists become the 20
relative paths (dumps/, merged/), hooks match exact paths (some names are prefixes of others: .root and .root.json), and
new cases cover the sha256 pin, the resume against the pin, a subdirectory that is not ours, and the 40 GB cap.
The copy script under test is a copy whose environment-bound block is rewritten (SRC_DIR, DEST_PARENT, NOATIME=0
because macOS has no O_NOATIME, HOOK, PROGRESS_EVERY, UID, and FILES/TOTAL for 20 small files with their real sha256);
every other byte is the original's. The original block's FILES rows are first checked against the committed at-risk
listing (size, mtime_ns) and eavail139's committed inventory (sha256), and its live NOATIME, HOOK, PROGRESS_EVERY and UID
are checked statically.
usage: /usr/bin/python3 -I -B test_cfs_fdct5b.py [copy.py] [connect.sh]   (exit 0 = all pass; REPO may name the checkout)"""
import gzip, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cfs_fdct5b_copy.py")
SH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "connect_cfs_fdct5b.sh")
REPO = os.environ.get("REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True,
                                                 text=True).stdout.strip()
LISTING = "docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/atrisk-listing/listing-20261207T224313Z/listing.json.gz"
INVENTORY = "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"
SRCROOT = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
RELS = ["dumps/lat_ALL.npz", "dumps/lat_ALL_bkg.npz", "dumps/lat_PA.npz", "dumps/lat_PA_bkg.npz", "dumps/lat_PB.npz",
        "dumps/lat_PB_bkg.npz", "dumps/lat_PC.npz", "dumps/lat_PC_bkg.npz", "dumps/nn_ALL.npz", "dumps/nn_PA.npz",
        "dumps/nn_PB.npz", "dumps/nn_PC.npz", "merged/runEventLoopOmniFold_5D_ALL_zero.root",
        "merged/runEventLoopOmniFold_5D_ALL_zero.root.json", "merged/runEventLoopOmniFold_5D_PA_zero.root",
        "merged/runEventLoopOmniFold_5D_PA_zero.root.json", "merged/runEventLoopOmniFold_5D_PB_zero.root",
        "merged/runEventLoopOmniFold_5D_PB_zero.root.json", "merged/runEventLoopOmniFold_5D_PC_zero.root",
        "merged/runEventLoopOmniFold_5D_PC_zero.root.json"]
PLS = RELS
A, B_, C, D, E, F, G, L, M, N = RELS[:10]
P = RELS[-1]


def NAME_(r):
    return r


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()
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


class Case:
    def __init__(self, base, label, sizes=None, hook="HOOK = None", progress="2 << 30", uid="os.getuid()"):
        self.d = os.path.join(base, label); os.makedirs(self.d)
        self.src = os.path.join(self.d, "src"); os.makedirs(self.src)
        self.parent = os.path.join(self.d, "cfs"); os.makedirs(self.parent)
        self.dest = os.path.join(self.parent, "fd-ct-5b-20261030-inputs-20261207")
        self.files = []
        for sd in ("dumps", "merged"):
            os.makedirs(os.path.join(self.src, sd))
        for i, pl in enumerate(PLS):
            size = (sizes or {}).get(pl, 3000 + 977 * i)
            p = os.path.join(self.src, pl)
            data = os.urandom(size)
            open(p, "wb").write(data)
            mt = (1793349000 + i) * 10 ** 9
            os.utime(p, ns=(mt + 10 ** 16, mt))     # atime far after mtime: no relatime update on read
            self.files.append((pl, size, mt, sha_bytes(data)))
        self.hook, self.progress, self.uid = hook, progress, uid

    def script(self, files=None):
        f = files if files is not None else self.files
        block = ("SRC_DIR = %r\nDEST_PARENT = %r\nNOATIME = 0\n%s\nPROGRESS_EVERY = %s\nUID = %s\nFILES = %r\nTOTAL = %d\n"
                 % (self.src, self.parent, self.hook, self.progress, self.uid, f, sum(x[1] for x in f)))
        if os.environ.get("TEST_EXTRA_BLOCK"):
            block += os.environ["TEST_EXTRA_BLOCK"]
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
        """every non-directory entry under DEST (files, links, FIFOs) as a relative path, and any unexpected directory"""
        if not os.path.isdir(self.dest):
            return None
        out = []
        for root, dirs, files in os.walk(self.dest):
            rel = os.path.relpath(root, self.dest)
            for d in dirs:
                if rel != "." or d not in ("dumps", "merged"):
                    out.append(os.path.normpath(os.path.join(rel, d)) + "/")
            out += [os.path.normpath(os.path.join(rel, x)) for x in files]
        return sorted(out)

    def srcp(self, pl):
        return os.path.join(self.src, pl)

    def dstp(self, pl, ext=""):
        return os.path.join(self.dest, pl + ext)


def has_partial(f, pl):
    """this process's own partial: <name>.partial.<host>.<pid>"""
    return any(re.match(re.escape(pl + ".partial.") + r".+\.[0-9]+$", x) for x in f)


def last(o):
    return (o or "").rstrip().splitlines()[-1] if (o or "").strip() else ""


def wait_for(p, secs=60):
    t = time.time()
    while not os.path.exists(p) and time.time() - t < secs:
        time.sleep(0.05)
    return os.path.exists(p)


# a HOOK that, at STAGE for the file whose path holds TAG (a "/<rel>" source or "/<rel>.partial." partial), creates
# FLAG and waits (up to 60 s) until REL exists
BLOCK_HOOK = ("def HOOK(stage, p):\n    if stage == %r and %r in p and not os.path.exists(%r):\n"
              "        open(%r, 'w').close(); t = time.time()\n"
              "        while not os.path.exists(%r) and time.time() - t < 60:\n            time.sleep(0.05)")


def main():
    base = os.path.realpath(tempfile.mkdtemp(prefix="cfs1-test-"))   # /var -> /private/var: the script needs real paths
    try:
        # the real rows against the two committed records
        def gshow(path):
            return subprocess.run(["git", "-C", REPO, "show", "HEAD:" + path], capture_output=True, check=True).stdout
        lst = json.loads(gzip.decompress(gshow(LISTING)))
        want = []
        for sd in ("dumps", "merged"):
            for r in lst["roots"][SRCROOT + "/" + sd]["rows"]:
                want.append([sd + "/" + r[0], r[2], r[3], r[1], r[6]])
        inv, invst = {}, {}
        for line in gshow(INVENTORY).decode().splitlines():
            d_ = json.loads(line)
            if d_.get("path", "").startswith(SRCROOT + "/"):
                for n_, e_ in d_.get("entries", {}).items():
                    inv[d_["path"][len(SRCROOT) + 1:] + "/" + n_] = e_.get("sha256")
                    invst[d_["path"][len(SRCROOT) + 1:] + "/" + n_] = (e_.get("stat", {}).get("size"), e_.get("stat", {}).get("mtime_ns"))
        src = open(PY).read(); blk = src[src.index(B0):src.index(B1)]
        ns = {"os": os}; exec(blk.replace("os.O_NOATIME", "0"), ns)
        check("the listing holds 20 regular files with nlink 1 under the two roots, and no missing root",
              len(want) == 20 and all(w[3] == "file" and w[4] == 1 for w in want), want)
        check("FILES rows equal the listing (path, size, mtime_ns) and the inventory (sha256), in listing order",
              ns["FILES"] == [(w[0], w[1], w[2], inv.get(w[0])) for w in want] and [f[0] for f in ns["FILES"]] == RELS, ns["FILES"])
        check("TOTAL is 15,932,943,152, the listing's sum, and under the 40 GB cap",
              ns["TOTAL"] == 15932943152 == sum(w[1] for w in want) and ns["TOTAL"] <= 40 * 10 ** 9)
        check("the inventory holds a 64-hex sha256 for each of the 20", all(re.fullmatch(r"[0-9a-f]{64}", inv.get(w[0]) or "") for w in want), inv)
        check("the inventory's stat (size, mtime_ns) of each of the 20 equals the listing's: the hashed bytes are the listed file",
              all(invst.get(w[0]) == (w[1], w[2]) for w in want), invst)
        live = [l.split("#")[0].strip() for l in blk.splitlines()]
        check("the live block keeps NOATIME = os.O_NOATIME, HOOK = None, PROGRESS_EVERY = 256 << 20, UID = os.getuid()",
              all(x in live for x in ("NOATIME = os.O_NOATIME", "HOOK = None", "PROGRESS_EVERY = 256 << 20", "UID = os.getuid()")), live)
        check("the source read opens with NOATIME and O_NOFOLLOW (static)", src.count("fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW") == 1
              and src.count("fd = os.open(src, fl)") == 1)

        c = Case(base, "happy"); before = {pl: os.lstat(c.srcp(pl)) for pl in PLS}
        rc, o = c.run()
        check("happy: rc 0 and the DONE line with atime_moved=0",
              rc == 0 and last(o) == "CFS-FDCT5B DONE files=20 bytes=%d atime_moved=0" % sum(x[1] for x in c.files), o)
        check("happy: 20 finals equal their sources", all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), c.finals())
        names = sorted([pl for pl in PLS] + [pl + ".sha256" for pl in PLS] + ["SOURCE.SHA256SUMS", ".cfs-fdct5b.lock"])
        check("happy: no partial or temp file left; 20 records, SOURCE.SHA256SUMS and the lock file", c.finals() == names, c.finals())
        st = [l for l in o.splitlines() if '"step": "start"' in l]
        check("happy: the start line carries the host and the pid", len(st) == 1 and '"pid": ' in st[0] and '"host": ' in st[0], st)
        order = [(l.split('"step": "')[1].split('"')[0], l.split('"file": "')[1].split('"')[0]) for l in o.splitlines()
                 if '"step": "verified"' in l or '"step": "copied"' in l]
        check("happy: each file's 'verified' line comes before its 'copied' line (before the record and the link)",
              order == [(s_, pl) for pl in PLS for s_ in ("verified", "copied")], order)
        sums = open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read()
        check("happy: SOURCE.SHA256SUMS lists the 20 source sha256 in order, by relative path",
              sums == "".join("%s  %s\n" % (sha(c.srcp(pl)), pl) for pl in PLS), sums)
        after = {pl: os.lstat(c.srcp(pl)) for pl in PLS}
        recs_ok = all(open(c.dstp(pl, ".sha256")).read() == "%s  %s\nsource-key %d %d %d %d %d\n"
                      % (sha(c.srcp(pl)), pl.split("/")[1], after[pl].st_ino, after[pl].st_dev, after[pl].st_size,
                         after[pl].st_mtime_ns, after[pl].st_ctime_ns) for pl in PLS)
        check("happy: each record is two lines, '<sha256>  <name>' and 'source-key ino dev size mtime_ns ctime_ns'", recs_ok,
              open(c.dstp(A, ".sha256")).read())
        check("happy: source atimes and mtimes unchanged", all((before[p].st_atime_ns, before[p].st_mtime_ns) == (after[p].st_atime_ns, after[p].st_mtime_ns) for p in PLS))
        check("happy: no heartbeat line at the live 2 GiB spacing", '"step": "progress"' not in o, o)
        _j = json
        recs = [_j.loads(l) for l in o.splitlines() if l.startswith("{")]
        def stat_rows(step):
            return {r["file"]: (r["size"], r["ino"], r["dev"], r["mtime_ns"], r["ctime_ns"], r["atime_ns"]) for r in recs if r.get("step") == step}
        want_b = {pl: (before[pl].st_size, before[pl].st_ino, before[pl].st_dev, before[pl].st_mtime_ns, before[pl].st_ctime_ns, before[pl].st_atime_ns) for pl in PLS}
        want_a = {pl: (after[pl].st_size, after[pl].st_ino, after[pl].st_dev, after[pl].st_mtime_ns, after[pl].st_ctime_ns, after[pl].st_atime_ns) for pl in PLS}
        check("happy: each source's size, inode, device, mtime, ctime and atime recorded before (pass1) and after (source-after)",
              stat_rows("pass1") == want_b and stat_rows("source-after") == want_a, (stat_rows("pass1"), stat_rows("source-after")))
        dp = [l for l in o.splitlines() if '"step": "dest-parent"' in l]
        check("happy: DEST_PARENT's lstat recorded before and after", len(dp) == 2 and '"when": "before"' in dp[0] and '"when": "after"' in dp[1], dp)
        ids = {x: (os.lstat(os.path.join(c.dest, x)).st_ino, os.lstat(os.path.join(c.dest, x)).st_mtime_ns)
               for x in names if x not in ("SOURCE.SHA256SUMS", ".cfs-fdct5b.lock")}
        sums0 = open(os.path.join(c.dest, "SOURCE.SHA256SUMS"), "rb").read()
        rc2, o2 = c.run()
        ids2 = {x: (os.lstat(os.path.join(c.dest, x)).st_ino, os.lstat(os.path.join(c.dest, x)).st_mtime_ns) for x in ids}
        check("a second run over complete finals (the verification launch): 20 resume-skips, rc 0, DONE; no final or record "
              "rewritten (same inode and mtime_ns); SOURCE.SHA256SUMS rewritten with the same bytes",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 20 and '"step": "copied"' not in o2
              and last(o2).startswith("CFS-FDCT5B DONE files=20") and c.finals() == names and ids2 == ids
              and open(os.path.join(c.dest, "SOURCE.SHA256SUMS"), "rb").read() == sums0, o2)

        c = Case(base, "heartbeat", progress="1000"); rc, o = c.run()
        ph = [l for l in o.splitlines() if '"step": "progress"' in l]
        check("heartbeat: a progress line per file in the copy and in the CFS verify (PROGRESS_EVERY 1000)",
              rc == 0 and sum('"phase": "copy"' in l for l in ph) == 20 and sum('"phase": "verify"' in l for l in ph) == 20, o)
        rc2, o2 = c.run()
        check("heartbeat: the resume re-hash also beats", rc2 == 0 and o2.count('"phase": "resume-rehash"') == 20, o2)

        def stop9(label, prep, extra="", **kw):
            c = Case(base, label, **kw); files = prep(c)
            rc, o = c.run(files)
            check(label + ": rc 9, nothing written (no DEST)" + extra, rc == 9 and not os.path.lexists(c.dest) and "CFS-FDCT5B FAIL" in o, o)
            return o

        stop9("size differs", lambda c: [(pl, s + (1 if pl == D else 0), m, h) for pl, s, m, h in c.files])
        stop9("mtime differs (1 s)", lambda c: [(pl, s, m + (5 * 10 ** 9 if pl == M else 0), h) for pl, s, m, h in c.files])
        stop9("mtime differs (1 ns: the pin is mtime_ns, not seconds)", lambda c: [(pl, s, m + (1 if pl == M else 0), h) for pl, s, m, h in c.files])
        stop9("a source missing", lambda c: (os.remove(c.srcp(G)), c.files)[1])
        def mklink(c):
            p = c.srcp(B_); real = os.path.join(c.d, "realB"); os.rename(p, real); os.symlink(real, p); return c.files
        stop9("a source is a symlink", mklink)
        stop9("a source has nlink 2", lambda c: (os.link(c.srcp(C), os.path.join(c.d, "extra")), c.files)[1])
        stop9("DEST parent missing", lambda c: (shutil.rmtree(c.parent), c.files)[1])
        o = stop9("a source not owned by UID (UID = getuid()+1)", lambda c: c.files, uid="os.getuid() + 1")
        check("non-owner: the refusal names the uid", "expected regular, uid %d" % (os.getuid() + 1) in o, o)
        def parent_link(c):
            real = c.parent + "-real"; os.rename(c.parent, real); os.symlink(real, c.parent); return c.files
        o = stop9("DEST_PARENT is a symlink", parent_link)
        check("DEST_PARENT symlink: refused as not its own realpath, the real dir untouched",
              "is not a directory that is its own realpath" in o and os.listdir(os.path.join(base, "DEST_PARENT is a symlink", "cfs-real")) == [], o)
        c = Case(base, "parent-ancestor-link"); anc = os.path.join(c.d, "anc-real"); os.makedirs(anc)
        os.rename(c.parent, os.path.join(anc, "cfs")); os.symlink(anc, os.path.join(c.d, "anc"))
        c.parent = os.path.join(c.d, "anc", "cfs"); c.dest = os.path.join(c.parent, "fd-ct-5b-20261030-inputs-20261207")
        rc, o = c.run()
        check("DEST_PARENT a real directory reached through a symlinked ancestor: rc 9, not its own realpath, nothing written",
              rc == 9 and "is not a directory that is its own realpath" in o and os.listdir(os.path.join(anc, "cfs")) == [], o)
        def parent_file(c):
            os.rmdir(c.parent); open(c.parent, "w").write("x"); return c.files
        o = stop9("DEST_PARENT is a file", parent_file)
        check("DEST_PARENT file: refused as not a directory", "is not a directory that is its own realpath" in o, o)

        c = Case(base, "src-dir-symlink"); real = c.src + "-real"; os.rename(c.src, real); os.symlink(real, c.src)
        rc, o = c.run()
        check("SRC_DIR reached through a symlink: rc 9 (not its own realpath), nothing written",
              rc == 9 and "realpath" in o and not os.path.lexists(c.dest), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and %r in p:\n"
                "        q = SRC_DIR + '/' + %r; s = os.lstat(q)\n"
                "        os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))") % ("/" + P + ".partial.", A)
        c = Case(base, "changed-after-copy", hook=hook); rc, o = c.run()
        check("a source copied earlier changes (mtime) before the end: rc 1, no SOURCE.SHA256SUMS",
              rc == 1 and "changed after the copy" in o and "SOURCE.SHA256SUMS" not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith(%r):\n"
                "        q = SRC_DIR + '/' + %r; b = open(q, 'rb').read(); open(q, 'wb').write(b[::-1])") % ("/" + A, B_)
        c = Case(base, "changed-before-open", hook=hook); rc, o = c.run()
        check("a source changes between pass 1 and its open: rc 1, no final for it",
              rc == 1 and "changed between pass 1 and the open" in o and B_ not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith(%r):\n"
                "        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))") % ("/" + E,)
        c = Case(base, "changed-during-read", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a source's mtime changes during its read: rc 1, its partial left, no final for it, earlier finals kept",
              rc == 1 and "changed during the read" in o and has_partial(f, E)
              and E not in f and D in f, o)

        # a read-driven atime update moves atime ONLY (utime would also move ctime, which is fatal by design), so the
        # block wraps os.lstat: from the HOOK's call on, the named source reports its atime 1 s later, ctime unchanged
        hook = ("_moved = set()\n_real_lstat = os.lstat\n"
                "class _S:\n    def __init__(self, r): self._r = r\n"
                "    def __getattr__(self, k): return getattr(self._r, k) + (10**9 if k == 'st_atime_ns' else 0)\n"
                "def _lstat(p, *a, **k):\n    r = _real_lstat(p, *a, **k)\n    return _S(r) if p in _moved else r\n"
                "os.lstat = _lstat\n"
                "def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith(%r):\n        _moved.add(p)\n"
                "    if stage == 'before-verify' and %r in p:\n"
                "        _moved.add(SRC_DIR + '/' + %r)") % ("/" + E, "/" + P + ".partial.", A)
        c = Case(base, "atime-moved", hook=hook); rc, o = c.run()
        mv = [l for l in o.splitlines() if '"step": "atime-moved"' in l]
        check("atime moves (E during its read, A after it): rc 0, DONE atime_moved=2, both recorded with before/after",
              rc == 0 and last(o).endswith("atime_moved=2") and len(mv) == 2
              and any('"file": "%s"' % E in l and '"when": "after-read"' in l for l in mv)
              and any('"file": "%s"' % A in l and '"when": "end"' in l for l in mv) and all('"before_ns"' in l and '"after_ns"' in l for l in mv), o)
        check("atime moves: all 20 finals equal their sources", all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), c.finals())

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and %r in p:\n"
                "        fd = os.open(p, os.O_RDWR); b = os.pread(fd, 1, 7); os.pwrite(fd, bytes([b[0] ^ 1]), 7); os.close(fd)") % ("/" + F + ".partial.",)
        c = Case(base, "cfs-corrupt", hook=hook); rc, o = c.run()
        f = c.finals() or []
        check("the CFS copy differs from the source: rc 1, no final, no .sha256 for it",
              rc == 1 and "differs from the source" in o and F not in f and F + ".sha256" not in f, o)

        hook = "def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith(%r):\n        raise OSError(5, 'injected EIO')" % ("/" + C,)
        c = Case(base, "oserror", hook=hook); rc, o = c.run()
        check("an OSError mid-run: rc 1 and the last line is 'CFS-FDCT5B FAIL OSError: ...' (no traceback)",
              rc == 1 and last(o).startswith("CFS-FDCT5B FAIL OSError: ") and "injected EIO" in last(o) and "Traceback" not in o, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith('/" + G + "') and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "drop"); flag = os.path.join(c.d, "dropped"); c.hook = hook % (flag, flag)
        rc1, o1 = c.run(); f1 = c.finals() or []
        check("a drop mid-file (killed after G's copy, the 7th): finals of the first 6 and G's own partial <name>.partial.<host>.<pid>",
              rc1 == 137 and has_partial(f1, G) and G not in f1 and F in f1, (f1, o1))
        rc2, o2 = c.run(); f2 = c.finals() or []
        check("the rerun resumes: 6 resume-skips, the leftover partial removed and logged, rc 0, every final equals its source",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 6 and not any(".partial" in x for x in f2)
              and sum('"step": "removed-leftover"' in l and G + ".partial." in l for l in o2.splitlines()) == 1
              and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), o2)

        # one instance: a second launch while the first holds the lock
        c = Case(base, "lock-race"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("after-copy", "/" + A, fl, fl, rel)
        p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
        held = wait_for(fl)
        rc2, o2 = c.run(timeout=60)
        open(rel, "w").close(); rc1 = p1.wait(timeout=120); o1 = open(os.path.join(c.d, "first.out")).read()
        check("a second instance while the first holds the lock: rc 9 'another instance holds', nothing of its own written",
              held and rc2 == 9 and "another instance holds" in o2 and '"step": "copied"' not in o2, o2)
        check("the first instance then completes: rc 0, DONE, 20 finals equal their sources",
              rc1 == 0 and last(o1).startswith("CFS-FDCT5B DONE files=20") and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), o1)

        # a dead ssh pipe: the next heartbeat ends the process, leaving only a .partial
        c = Case(base, "broken-pipe", progress="1000"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "/" + A + ".partial.", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed mid-file (A's verify): the process ends rc 1 at its next heartbeat; only A's partial, no final, no record",
              held and rc1 == 1 and has_partial(f, A) and A not in f and A + ".sha256" not in f
              and not any(x.startswith(B_) for x in f), (rc1, f, open(os.path.join(c.d, "popen.err")).read()))

        # resume refusals: each leaves every final as it was
        def resumed(label, damage, msg, timeout=300):
            c = Case(base, label); rc, o = c.run()
            damage(c)
            snap = {x: sha(os.path.join(c.dest, x)) for x in c.finals() if os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x))}
            rc2, o2 = c.run(timeout=timeout)
            kept = all(os.path.isfile(os.path.join(c.dest, x)) and not os.path.islink(os.path.join(c.dest, x))
                       and sha(os.path.join(c.dest, x)) == h for x, h in snap.items())
            check(label + ": rc 1 '" + msg + "', no final overwritten", rc == 0 and rc2 == 1 and msg in o2 and kept and '"step": "copied"' not in o2, o2)
            return c

        def tamper(c):
            p = c.dstp(L); b = open(p, "rb").read(); open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        resumed("resume: a final does not match its record", tamper, "does not match its .sha256 record")
        resumed("resume: a final without its record", lambda c: os.remove(c.dstp(N, ".sha256")), "without its .sha256")
        resumed("resume: the source key changed (chmod moves ctime)", lambda c: os.chmod(c.srcp(M), 0o600), "is not the recorded")
        def final_link(c):
            os.remove(c.dstp(B_)); os.symlink(c.srcp(B_), c.dstp(B_))
        resumed("resume: a final is a symlink", final_link, B_.split("/")[1] + " exists and is not a regular file")
        def final_fifo(c):
            os.remove(c.dstp(C)); os.mkfifo(c.dstp(C))
        resumed("resume: a final is a FIFO", final_fifo, C.split("/")[1] + " exists and is not a regular file", timeout=30)
        resumed("resume: an empty record", lambda c: open(c.dstp(D, ".sha256"), "w").close(), "is empty or malformed")
        resumed("resume: a one-line (old-format) record",
                lambda c: open(c.dstp(E, ".sha256"), "w").write(sha(c.srcp(E)) + "  " + E.split("/")[1] + "\n"), "is empty or malformed")
        def rec_link(c):
            r = c.dstp(F, ".sha256"); keep = os.path.join(c.d, "rec-copy"); shutil.copy(r, keep); os.remove(r); os.symlink(keep, r)
        resumed("resume: a record is a symlink (to a valid copy)", rec_link, F + ".sha256 is not a regular file")
        def rec_dir(c):
            os.remove(c.dstp(G, ".sha256")); os.mkdir(c.dstp(G, ".sha256"))
        resumed("resume: a record is a directory", rec_dir, G + ".sha256 is not a regular file")

        c = Case(base, "dest-is-file"); open(c.dest, "w").write("x"); rc, o = c.run()
        check("DEST exists as a file: rc 9 'exists and is not our directory', untouched",
              rc == 9 and "exists and is not our directory" in o and open(c.dest).read() == "x", o)

        c = Case(base, "stale-partial"); os.makedirs(os.path.join(c.dest, "dumps"))
        junk = [A + ".partial", A + ".partial.otherhost.123", B_ + ".sha256.tmp.otherhost.9",
                "SOURCE.SHA256SUMS.tmp.otherhost.7"]
        for j in junk:
            open(os.path.join(c.dest, j), "w").write("junk" * 999)
        open(c.dstp(C, ".sha256.tmp"), "w").write("old-style temp name, not ours")
        rc, o = c.run(); f = c.finals() or []
        rm = sorted(l.split('"file": "')[1].split('"')[0] for l in o.splitlines() if '"step": "removed-leftover"' in l)
        check("leftover partial and temp files of other instances are removed by exact name and logged; rc 0, 1A equals its source",
              rc == 0 and rm == sorted(junk) and not any(j in f for j in junk) and sha(c.dstp(A)) == sha(c.srcp(A)), (rm, f, o))
        check("an unrelated name is left alone and does not block the own unique temp name",
              C + ".sha256.tmp" in f and sha(c.dstp(C)) == sha(c.srcp(C)), f)
        c = Case(base, "leftover-not-regular"); os.makedirs(os.path.join(c.dest, A + ".partial.otherhost.5"))
        rc, o = c.run()
        check("a leftover name that is not a regular file: rc 1, a human looks", rc == 1 and "is a leftover name but not a regular file" in o, o)

        # the lock not honoured (as on a filesystem whose fcntl locks are node-local): two live instances over one file
        NOLOCK = "fcntl.lockf = lambda *a, **k: None\n"
        for stage, label in (("before-verify", "first held mid-file, before its verify"), ("before-link", "first held after its verify and record, before its link")):
            c = Case(base, "nolock-" + stage); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
            c.hook = NOLOCK + BLOCK_HOOK % (stage, "/" + A + ".partial.", fl, fl, rel)
            p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
            held = wait_for(fl)
            first_part = [x for x in (c.finals() or []) if x.startswith(A + ".partial.")]
            rc2, o2 = c.run(timeout=120)
            open(rel, "w").close()
            try:
                rc1 = p1.wait(timeout=120)
            except subprocess.TimeoutExpired:
                p1.kill(); rc1 = "TIMEOUT"
            o1 = open(os.path.join(c.d, "first.out")).read(); f = c.finals() or []
            check("no lock, %s: the second removes the first's partial (logged) and finishes rc 0, DONE" % label,
                  held and len(first_part) == 1 and rc2 == 0 and last(o2).startswith("CFS-FDCT5B DONE")
                  and any('"step": "removed-leftover"' in l and first_part[0] in l for l in o2.splitlines()), (first_part, o2))
            check("no lock, %s: the first then fails rc 1 and takes no final; all 20 finals equal their sources, no partial left" % label,
                  rc1 == 1 and '"step": "copied"' not in o1 and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS)
                  and not any(".partial" in x for x in f), (rc1, o1[-800:], f))

        hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and %r in p:\n"
                "        open(p.split('.partial.')[0], 'w').write('another instance')") % ("/" + A + ".partial.",)
        c = Case(base, "final-appears", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a final appears before the link (EEXIST): rc 1 'another instance finished this file', that final not replaced",
              rc == 1 and "another instance finished this file" in o and open(c.dstp(A)).read() == "another instance"
              and has_partial(f, A), (f, o))

        # the verified line: a dead pipe ends the process before the record and the link, even with no heartbeat
        c = Case(base, "broken-pipe-verified"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "/" + A + ".partial.", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed before A's verify, no heartbeat (live spacing): rc 1 at the 'verified' line; no record, no final for A",
              held and rc1 == 1 and has_partial(f, A) and A not in f and A + ".sha256" not in f, (rc1, f))

        # records: a FIFO (lstat before open) and one longer than 4096 bytes
        resumed("resume: a record is a FIFO", lambda c: (os.remove(c.dstp(L, ".sha256")), os.mkfifo(c.dstp(L, ".sha256"))),
                L + ".sha256 is not a regular file", timeout=30)
        def rec_long(c):
            r_ = c.dstp(M, ".sha256"); t_ = open(r_).read().rstrip("\n"); open(r_, "w").write(t_ + " " * 5000 + "\n")
        resumed("resume: a valid record padded past 4096 bytes", rec_long, "is longer than 4096 bytes")

        # errors: lockf other than EAGAIN/EACCES, and an OSError before anything is written
        c = Case(base, "lockf-enolck", hook="def _nolck(*a, **k):\n    raise OSError(errno.ENOLCK, 'injected ENOLCK')\nfcntl.lockf = _nolck\nHOOK = None")
        rc, o = c.run()
        check("lockf fails with ENOLCK: its own FAIL text (not 'another instance holds'), rc 1 after the mkdir",
              rc == 1 and "lockf on" in last(o) and "injected ENOLCK" in last(o) and "another instance holds" not in o, o)
        c = Case(base, "oserror-nothing-written", hook=("_ro = os.open\ndef _o(p, *a, **k):\n    if str(p).endswith('.cfs-fdct5b.lock'):\n"
                                                        "        raise PermissionError(13, 'injected EACCES on the lock file')\n    return _ro(p, *a, **k)\n"
                                                        "os.open = _o\nHOOK = None"))
        os.makedirs(c.dest)
        rc, o = c.run()
        check("an uncaught OSError before anything is written: rc 9 and 'CFS-FDCT5B FAIL PermissionError: ...'",
              rc == 9 and last(o).startswith("CFS-FDCT5B FAIL PermissionError: ") and os.listdir(c.dest) == [], o)

        # rev 2 (the codex-school read): growth, the partial's identity, resume freshness and single links
        hook = ("def HOOK(stage, p):\n    if stage == 'after-open' and p.endswith(%r):\n"
                "        open(p, 'ab').write(b'x' * 100)") % ("/" + D,)
        c = Case(base, "grow", hook=hook); rc, o = c.run(); f = c.finals() or []
        dparts = [x for x in f if x.startswith(D + ".partial.")]
        check("a source that grows after the open: rc 1 'grew during the read', no final for it, its partial no larger than the pin",
              rc == 1 and "grew during the read" in last(o) and D not in f and len(dparts) == 1
              and os.lstat(os.path.join(c.dest, dparts[0])).st_size <= dict((x[0], x[1]) for x in c.files)[D], (f, o))
        hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and %r in p:\n"
                "        b = open(p, 'rb').read(); open(p + '.new', 'wb').write(b); os.rename(p + '.new', p)") % ("/" + B_ + ".partial.",)
        c = Case(base, "partial-swapped", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("the verified partial replaced by another file (same bytes) before the link: rc 1, no final for it",
              rc == 1 and "is not the partial this process wrote and verified" in last(o) and B_ not in f, (f, o))
        c = Case(base, "resume-fresh"); rc0, o0 = c.run()
        c.hook = "def HOOK(stage, p):\n    if stage == 'before-resume' and p.endswith(%r):\n        os.chmod(p, 0o600)" % ("/" + G,)
        rc, o = c.run()
        check("resume: a source changed after pass 1 (before its resume check): rc 1 'changed since pass 1', no resume-skip for it",
              rc0 == 0 and rc == 1 and "changed since pass 1" in last(o) and '"file": "%s", "sha256"' % G not in o
              and o.count('"step": "resume-skip"') == 6, o)
        resumed("resume: a final with a second hard link", lambda c: os.link(c.dstp(B_), os.path.join(c.d, "extra-final")), "links, not 1")
        resumed("resume: a record with a second hard link", lambda c: os.link(c.dstp(C, ".sha256"), os.path.join(c.d, "extra-rec")), "links, not 1")

        # B only: the committed sha256 pin, the two subdirectories, the cap, the relative paths
        c = Case(base, "pin-mismatch")
        bad = [(pl, sz, m, ("0" * 64 if pl == F else h)) for pl, sz, m, h in c.files]
        rc, o = c.run(bad); f = c.finals() or []
        check("the source's sha256 is not the committed pin: rc 1 'differs from the committed pin', no final and no record for it; earlier finals kept",
              rc == 1 and "differs from the committed pin" in last(o) and F not in f and F + ".sha256" not in f and has_partial(f, F)
              and E in f and '"step": "verified", "file": "%s"' % F not in o, (f, o))
        c = Case(base, "resume-pin-changed"); rc0, o0 = c.run()
        bad = [(pl, sz, m, ("f" * 64 if pl == G else h)) for pl, sz, m, h in c.files]
        rc, o = c.run(bad)
        check("resume where a final's record is not the (changed) pin: rc 1 'is not the pin', the final untouched",
              rc0 == 0 and rc == 1 and "its record" in last(o) and "is not the pin" in last(o) and sha(c.dstp(G)) == sha(c.srcp(G)), o)
        for sd in ("dumps", "merged"):
            c = Case(base, "subdir-file-" + sd); os.makedirs(c.dest); open(os.path.join(c.dest, sd), "w").write("x")
            rc, o = c.run()
            check("DEST/%s is a file: rc 9 'exists and is not our directory', nothing else written but the lock" % sd,
                  rc in (1, 9) and "exists and is not our directory" in last(o) and sorted(os.listdir(c.dest)) == sorted([sd, ".cfs-fdct5b.lock"]), (rc, o))
        c = Case(base, "subdir-symlink"); os.makedirs(c.dest); os.symlink(c.parent, os.path.join(c.dest, "dumps"))
        rc, o = c.run()
        check("DEST/dumps is a symlink to a directory: refused (lstat), nothing copied",
              rc in (1, 9) and "exists and is not our directory" in last(o) and not os.path.exists(os.path.join(c.parent, "lat_ALL.npz")), (rc, o))
        c = Case(base, "over-cap")
        big = [(pl, (2 * 10 ** 9 + 1), m, h) for pl, sz, m, h in c.files]
        rc, o = c.run(big)
        check("FILES summing past the 40 GB cap: refused at load (AssertionError), DEST never made, no source opened",
              rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest) and '"step"' not in o, o)
        for k_, (label, mut) in enumerate((("a '..' name", lambda r: "dumps/.."), ("a third subdir", lambda r: "other/" + r.split("/")[1]),
                                           ("a nested path", lambda r: "dumps/x/" + r.split("/")[1]), ("an absolute path", lambda r: "/" + r),
                                           ("a .sha256 name", lambda r: r + ".sha256"), ("a .partial name", lambda r: r + ".partial"),
                                           ("a .tmp. name", lambda r: r + ".tmp.x"))):
            c = Case(base, "rel-%d" % k_)
            badf = [((mut(pl) if pl == C else pl), sz, m, h) for pl, sz, m, h in c.files]
            rc, o = c.run(badf)
            check("FILES with %s: refused at load (AssertionError), DEST never made" % label,
                  rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest) and '"step"' not in o, o)
        c = Case(base, "pin-not-hex")
        rc, o = c.run([(pl, sz, m, (h.upper() if pl == A else h)) for pl, sz, m, h in c.files])
        check("a pin that is not lower-case 64-hex: refused at load", rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest), o)
        c = Case(base, "nineteen-files")
        rc, o = c.run(c.files[:-1])
        check("19 FILES rows: refused at load (exactly 20)", rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest), o)
        c = Case(base, "duplicate-in-twenty")
        rc, o = c.run(c.files[:19] + [c.files[0]])
        check("20 FILES rows with one path twice (19 unique): refused at load", rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest), o)
        c = Case(base, "twenty-one")
        rc, o = c.run(c.files + [c.files[0]])
        check("21 FILES rows (20 unique, one repeated): refused at load (exactly 20 rows)", rc == 1 and "AssertionError" in o and not os.path.lexists(c.dest), o)

        # the launcher's gates, with a fake ssh
        LD = os.path.join(base, "launcher"); os.makedirs(os.path.join(LD, "bin"))
        shutil.copy(PY, os.path.join(LD, "cfs_fdct5b_copy.py"))
        ssh = os.path.join(LD, "bin", "ssh")
        open(ssh, "w").write("#!/bin/bash\necho call >> \"$FAKE_CALLS\"\nls -A \"$TMPDIR\" > \"$FAKE_TMPLS\"\nprintf '%s\\n' \"$@\" > \"$FAKE_ARGS\"\ncat > \"$FAKE_STDIN\"\necho 'CFS-FDCT5B DONE files=20 bytes=15932943152 atime_moved=0'\n")
        pm = os.path.join(LD, "bin", "pmset")
        open(pm, "w").write("#!/bin/bash\n[ -n \"${FAKE_SWAP:-}\" ] && printf '\\n# swapped after the hash\\n' >> \"$FAKE_SWAP\"\n"
                            "if [ \"${FAKE_BATT:-}\" = 1 ]; then echo \"Now drawing from 'Battery Power'\"; else echo \"Now drawing from 'AC Power'\"; fi\n")
        os.chmod(ssh, 0o755); os.chmod(pm, 0o755)
        shim = os.path.join(LD, "shim"); os.makedirs(shim)   # a shasum that swaps the script if anything hashes it by its path
        open(os.path.join(shim, "shasum"), "w").write(
            "#!/bin/bash\nfor a in \"$@\"; do if [ -n \"${FAKE_SWAP_AT_HASH:-}\" ] && [ \"$a\" = \"$FAKE_SWAP_AT_HASH\" ]; then "
            "printf '\\n# swapped at the hash\\n' >> \"$a\"; fi; done\nexec /usr/bin/shasum \"$@\"\n")
        os.chmod(os.path.join(shim, "shasum"), 0o755)
        kd = os.path.join(LD, "k"); os.makedirs(kd)
        for n in ("ca", "key"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(kd, n)], check=True)
        certs = {}
        for n, v in (("good", "-5m:+4h"), ("short", "-5m:+80m")):
            shutil.copy(os.path.join(kd, "key.pub"), os.path.join(kd, n + ".pub"))
            subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(kd, "ca"), "-I", "t", "-n", "j", "-V", v, os.path.join(kd, n + ".pub")], check=True)
            certs[n] = os.path.join(kd, n + "-cert.pub")
        lock = os.path.join(LD, "window.lock"); outroot = os.path.join(LD, "out")

        def launch(cert="good", lockok=True, gosha=None, batt="", extra=(), script_edit=False, swap=False, hashswap=False):
            blk = 'SSH=%s\nPMSET=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nCAFF=""\n' % (ssh, pm, lock, certs[cert], outroot)
            t = rewrite(SH, blk)
            t2 = t.replace("SCRIPT_SHA=__SCRIPT_SHA__", "SCRIPT_SHA=" + sha(PY)) if "__SCRIPT_SHA__" in t else t
            sp = os.path.join(LD, "connect_cfs_fdct5b.sh"); open(sp, "w").write(t2)
            if script_edit:
                open(os.path.join(LD, "cfs_fdct5b_copy.py"), "a").write("\n")
            else:
                shutil.copy(PY, os.path.join(LD, "cfs_fdct5b_copy.py"))
            if lockok == "other": open(lock, "w").write("token=ACK-COV2D-OTHER\n")
            elif lockok: open(lock, "w").write("token=ACK-COV2D-FDCT5B-TEST\n")
            elif os.path.exists(lock): os.remove(lock)
            env = {"PATH": shim + ":/usr/bin:/bin:/usr/sbin:/sbin", "HOME": LD, "FAKE_TMPLS": os.path.join(LD, "tmpls.txt"),
                   "FAKE_SWAP_AT_HASH": os.path.join(LD, "cfs_fdct5b_copy.py") if hashswap else "", "FAKE_ARGS": os.path.join(LD, "args.txt"),
                   "FAKE_STDIN": os.path.join(LD, "stdin.bin"), "FAKE_BATT": batt, "FAKE_CALLS": os.path.join(LD, "calls.txt"),
                   "FAKE_SWAP": os.path.join(LD, "cfs_fdct5b_copy.py") if swap else "", "TMPDIR": os.path.join(LD, "tmp")}
            os.makedirs(env["TMPDIR"], exist_ok=True)
            for f in ("args.txt", "stdin.bin", "calls.txt", "tmpls.txt"):
                if os.path.exists(os.path.join(LD, f)): os.remove(os.path.join(LD, f))
            r = subprocess.run(["/bin/bash", sp, gosha or sha(sp), "ACK-COV2D-FDCT5B-TEST"] + list(extra), capture_output=True, text=True, env=env, timeout=120)
            return r.returncode, r.stdout + r.stderr, os.path.exists(os.path.join(LD, "args.txt"))

        rc, o, called = launch()
        outs = sorted(os.listdir(outroot)) if os.path.isdir(outroot) else []
        od = os.path.join(outroot, outs[-1]) if outs else ""
        check("launcher: the perl wall is 3900 s and the cert gate 5400 s (wall plus margin)",
              "alarm 3900; exec" in open(SH).read() and '-ge 5400 ]' in open(SH).read())
        check("launcher happy: rc 0, ssh called exactly once with the pinned script on stdin",
              rc == 0 and called and open(os.path.join(LD, "calls.txt")).read() == "call\n"
              and open(os.path.join(LD, "stdin.bin"), "rb").read() == open(PY, "rb").read(), o)
        during = open(os.path.join(LD, "tmpls.txt")).read().split() if called else []
        check("launcher happy: the snapshot exists in TMPDIR while ssh runs (one cfsb.* file) and is removed on exit",
              len(during) == 1 and during[0].startswith("cfsb.") and os.listdir(os.path.join(LD, "tmp")) == [],
              (during, os.listdir(os.path.join(LD, "tmp"))))
        args = open(os.path.join(LD, "args.txt")).read().splitlines() if called else []
        check("launcher happy: the remote command is exactly remote-command.txt (nice 19, timeout 3600, python -I -B -S -)",
              od and args and args[-1] == open(os.path.join(od, "remote-command.txt")).read().rstrip("\n")
              and "nice -n 19" in args[-1] and "timeout -k 10 3600" in args[-1] and args[-2] == "saul.nersc.gov", args)
        check("launcher happy: ssh pinned to no proxy, no agent forwarding, and the gated cert",
              all(x in args for x in ("ProxyJump=none", "ProxyCommand=none", "ForwardAgent=no", "CertificateFile=" + certs["good"])), args)
        time.sleep(1.1)                    # OUT is copy-<UTC second>: a second launch in the same second would collide
        rc, o, called = launch(hashswap=True)
        check("launcher: the hash is of the snapshot, never of the script by its path (a shasum that swaps that path changes nothing)",
              rc == 0 and called and open(os.path.join(LD, "stdin.bin"), "rb").read() == open(PY, "rb").read(), o)
        time.sleep(1.1)
        rc, o, called = launch(swap=True)
        check("launcher: the script changed on disk after its hash (by the pmset step): ssh still reads the hashed bytes",
              rc == 0 and called and open(os.path.join(LD, "stdin.bin"), "rb").read() == open(PY, "rb").read()
              and open(os.path.join(LD, "cfs_fdct5b_copy.py"), "rb").read() != open(PY, "rb").read(), o)
        check("launcher happy: OUT holds ssh-rc 0, both shas, window, utc", od and open(os.path.join(od, "ssh-rc.txt")).read() == "0\n"
              and all(os.path.exists(os.path.join(od, f)) for f in ("script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt", "copy.jsonl", "copy.err")), o)
        # each refusal must come from ITS gate (its own message), not from a later one such as an OUT name collision
        for label, kw, code, msg in (("check-only", dict(extra=["--check-only"]), 0, "check-only: no connect made"),
                                     ("wrong GO sha", dict(gosha="0" * 64), 3, "not the GO's"),
                                     ("script edited", dict(script_edit=True), 3, "not the pinned"),
                                     ("battery", dict(batt="1"), 3, "not on AC power"),
                                     ("no window lock", dict(lockok=False), 3, "no held cov2d window"),
                                     ("lock holds another token", dict(lockok="other"), 3, "no held cov2d window"),
                                     ("cert under 5400 s", dict(cert="short"), 4, "under 5400")):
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
