"""Tests of the set-1 CFS copy: cfs_set1_copy.py run locally on small fixtures, and connect_cfs_set1.sh's gates with a
fake ssh. No network, no NERSC.
The copy script under test is a copy whose environment-bound block is rewritten (SRC_DIR, DEST_PARENT, NOATIME=0
because macOS has no O_NOATIME, HOOK, PROGRESS_EVERY, UID, and FILES/TOTAL for 12 small files); every other byte is the
original's. The original block's FILES rows are first checked against the committed 11-10 retention record, and its
live values of NOATIME, HOOK, PROGRESS_EVERY and UID are checked statically.
usage: /usr/bin/python3 -I -B test_cfs_set1.py [copy.py] [connect.sh]   (exit 0 = all pass)"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "cfs_set1_copy.py")
SH = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "connect_cfs_set1.sh")
REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
RECORD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/receipts/session.txt"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
PLS = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
NAME = "runEventLoopOmniFold_%s_universes_full.root"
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
        self.dest = os.path.join(self.parent, "universes-2d-per-playlist-20261207")
        self.files = []
        for i, pl in enumerate(PLS):
            size = (sizes or {}).get(pl, 3000 + 977 * i)
            p = os.path.join(self.src, NAME % pl)
            open(p, "wb").write(os.urandom(size))
            mt = 1783500000 + i
            os.utime(p, (mt + 10 ** 7, mt))        # atime far after mtime: no relatime update on read
            self.files.append((pl, size, mt))
        self.hook, self.progress, self.uid = hook, progress, uid

    def script(self, files=None):
        f = files if files is not None else self.files
        block = ("SRC_DIR = %r\nDEST_PARENT = %r\nNOATIME = 0\n%s\nPROGRESS_EVERY = %s\nUID = %s\nFILES = %r\nTOTAL = %d\n"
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

    def srcp(self, pl):
        return os.path.join(self.src, NAME % pl)

    def dstp(self, pl, ext=""):
        return os.path.join(self.dest, NAME % pl + ext)


def has_partial(f, pl):
    """this process's own partial: <name>.partial.<host>.<pid>"""
    return any(re.match(re.escape(NAME % pl + ".partial.") + r".+\.[0-9]+$", x) for x in f)


def last(o):
    return (o or "").rstrip().splitlines()[-1] if (o or "").strip() else ""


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
    base = os.path.realpath(tempfile.mkdtemp(prefix="cfs1-test-"))   # /var -> /private/var: the script needs real paths
    try:
        # the real rows against the record
        rec = subprocess.run(["git", "-C", REPO, "show", "origin/main:" + RECORD], capture_output=True, text=True, check=True).stdout
        rows = [l.split() for l in rec.splitlines() if l.startswith("FOUND univ2d_per_playlist ")]
        want = [(re.search(r"_(1[A-P])_universes_full", r[5]).group(1), int(r[2]), int(r[4])) for r in rows]
        src = open(PY).read(); blk = src[src.index(B0):src.index(B1)]
        ns = {"os": os}; exec(blk.replace("os.O_NOATIME", "0"), ns)
        check("FILES rows equal the 11-10 retention record (12 rows, size, mtime)", ns["FILES"] == want and len(want) == 12, (ns["FILES"], want))
        check("TOTAL is 171,136,616,965 and the record's sum", ns["TOTAL"] == 171136616965 == sum(w[1] for w in want))
        live = [l.split("#")[0].strip() for l in blk.splitlines()]
        check("the live block keeps NOATIME = os.O_NOATIME, HOOK = None, PROGRESS_EVERY = 256 << 20, UID = os.getuid()",
              all(x in live for x in ("NOATIME = os.O_NOATIME", "HOOK = None", "PROGRESS_EVERY = 256 << 20", "UID = os.getuid()")), live)
        check("the source read opens with NOATIME and O_NOFOLLOW (static)", src.count("fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW") == 1
              and src.count("fd = os.open(src, fl)") == 1)

        c = Case(base, "happy"); before = {pl: os.lstat(c.srcp(pl)) for pl in PLS}
        rc, o = c.run()
        check("happy: rc 0 and the DONE line with atime_moved=0",
              rc == 0 and last(o) == "CFS-SET1 DONE files=12 bytes=%d atime_moved=0" % sum(x[1] for x in c.files), o)
        check("happy: 12 finals equal their sources", all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), c.finals())
        names = sorted([NAME % pl for pl in PLS] + [NAME % pl + ".sha256" for pl in PLS] + ["SOURCE.SHA256SUMS", ".cfs-set1.lock"])
        check("happy: no partial or temp file left; 12 records, SOURCE.SHA256SUMS and the lock file", c.finals() == names, c.finals())
        st = [l for l in o.splitlines() if '"step": "start"' in l]
        check("happy: the start line carries the host and the pid", len(st) == 1 and '"pid": ' in st[0] and '"host": ' in st[0], st)
        order = [(l.split('"step": "')[1].split('"')[0], l.split('"file": "')[1].split('"')[0]) for l in o.splitlines()
                 if '"step": "verified"' in l or '"step": "copied"' in l]
        check("happy: each file's 'verified' line comes before its 'copied' line (before the record and the link)",
              order == [(s_, NAME % pl) for pl in PLS for s_ in ("verified", "copied")], order)
        sums = open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read()
        check("happy: SOURCE.SHA256SUMS lists the 12 source sha256 in order",
              sums == "".join("%s  %s\n" % (sha(c.srcp(pl)), NAME % pl) for pl in PLS), sums)
        after = {pl: os.lstat(c.srcp(pl)) for pl in PLS}
        recs_ok = all(open(c.dstp(pl, ".sha256")).read() == "%s  %s\nsource-key %d %d %d %d %d\n"
                      % (sha(c.srcp(pl)), NAME % pl, after[pl].st_ino, after[pl].st_dev, after[pl].st_size,
                         after[pl].st_mtime_ns, after[pl].st_ctime_ns) for pl in PLS)
        check("happy: each record is two lines, '<sha256>  <name>' and 'source-key ino dev size mtime_ns ctime_ns'", recs_ok,
              open(c.dstp("1A", ".sha256")).read())
        check("happy: source atimes and mtimes unchanged", all((before[p].st_atime_ns, before[p].st_mtime_ns) == (after[p].st_atime_ns, after[p].st_mtime_ns) for p in PLS))
        check("happy: no heartbeat line at the live 2 GiB spacing", '"step": "progress"' not in o, o)
        import json as _j
        recs = [_j.loads(l) for l in o.splitlines() if l.startswith("{")]
        def stat_rows(step):
            return {r["file"]: (r["size"], r["ino"], r["dev"], r["mtime_ns"], r["ctime_ns"], r["atime_ns"]) for r in recs if r.get("step") == step}
        want_b = {NAME % pl: (before[pl].st_size, before[pl].st_ino, before[pl].st_dev, before[pl].st_mtime_ns, before[pl].st_ctime_ns, before[pl].st_atime_ns) for pl in PLS}
        want_a = {NAME % pl: (after[pl].st_size, after[pl].st_ino, after[pl].st_dev, after[pl].st_mtime_ns, after[pl].st_ctime_ns, after[pl].st_atime_ns) for pl in PLS}
        check("happy: each source's size, inode, device, mtime, ctime and atime recorded before (pass1) and after (source-after)",
              stat_rows("pass1") == want_b and stat_rows("source-after") == want_a, (stat_rows("pass1"), stat_rows("source-after")))
        dp = [l for l in o.splitlines() if '"step": "dest-parent"' in l]
        check("happy: DEST_PARENT's lstat recorded before and after", len(dp) == 2 and '"when": "before"' in dp[0] and '"when": "after"' in dp[1], dp)
        rc2, o2 = c.run()
        check("a second run over complete finals (the verification launch): 12 resume-skips, rc 0, DONE, nothing rewritten",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 12 and '"step": "copied"' not in o2
              and last(o2).startswith("CFS-SET1 DONE files=12") and c.finals() == names, o2)

        c = Case(base, "heartbeat", progress="1000"); rc, o = c.run()
        ph = [l for l in o.splitlines() if '"step": "progress"' in l]
        check("heartbeat: a progress line per file in the copy and in the CFS verify (PROGRESS_EVERY 1000)",
              rc == 0 and sum('"phase": "copy"' in l for l in ph) == 12 and sum('"phase": "verify"' in l for l in ph) == 12, o)
        rc2, o2 = c.run()
        check("heartbeat: the resume re-hash also beats", rc2 == 0 and o2.count('"phase": "resume-rehash"') == 12, o2)

        def stop9(label, prep, extra="", **kw):
            c = Case(base, label, **kw); files = prep(c)
            rc, o = c.run(files)
            check(label + ": rc 9, nothing written (no DEST)" + extra, rc == 9 and not os.path.lexists(c.dest) and "CFS-SET1 FAIL" in o, o)
            return o

        stop9("size differs", lambda c: [(pl, s + (1 if pl == "1D" else 0), m) for pl, s, m in c.files])
        stop9("mtime differs", lambda c: [(pl, s, m + (5 if pl == "1M" else 0)) for pl, s, m in c.files])
        stop9("a source missing", lambda c: (os.remove(c.srcp("1G")), c.files)[1])
        def mklink(c):
            p = c.srcp("1B"); real = os.path.join(c.d, "real1B"); os.rename(p, real); os.symlink(real, p); return c.files
        stop9("a source is a symlink", mklink)
        stop9("a source has nlink 2", lambda c: (os.link(c.srcp("1C"), os.path.join(c.d, "extra")), c.files)[1])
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
        c.parent = os.path.join(c.d, "anc", "cfs"); c.dest = os.path.join(c.parent, "universes-2d-per-playlist-20261207")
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

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and '_1P_' in p:\n"
                "        q = p.split('.partial.')[0].replace(DEST, SRC_DIR).replace('_1P_', '_1A_'); s = os.lstat(q)\n"
                "        os.utime(q, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c = Case(base, "changed-after-copy", hook=hook); rc, o = c.run()
        check("a source copied earlier changes (mtime) before the end: rc 1, no SOURCE.SHA256SUMS",
              rc == 1 and "changed after the copy" in o and "SOURCE.SHA256SUMS" not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and '_1A_' in p:\n"
                "        q = p.replace('_1A_', '_1B_'); b = open(q, 'rb').read(); open(q, 'wb').write(b[::-1])")
        c = Case(base, "changed-before-open", hook=hook); rc, o = c.run()
        check("a source changes between pass 1 and its open: rc 1, no final for it",
              rc == 1 and "changed between pass 1 and the open" in o and NAME % "1B" not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith('_1E_universes_full.root'):\n"
                "        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))")
        c = Case(base, "changed-during-read", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a source's mtime changes during its read: rc 1, its partial left, no final for it, earlier finals kept",
              rc == 1 and "changed during the read" in o and has_partial(f, "1E")
              and NAME % "1E" not in f and NAME % "1D" in f, o)

        # a read-driven atime update moves atime ONLY (utime would also move ctime, which is fatal by design), so the
        # block wraps os.lstat: from the HOOK's call on, the named source reports its atime 1 s later, ctime unchanged
        hook = ("_moved = set()\n_real_lstat = os.lstat\n"
                "class _S:\n    def __init__(self, r): self._r = r\n"
                "    def __getattr__(self, k): return getattr(self._r, k) + (10**9 if k == 'st_atime_ns' else 0)\n"
                "def _lstat(p, *a, **k):\n    r = _real_lstat(p, *a, **k)\n    return _S(r) if p in _moved else r\n"
                "os.lstat = _lstat\n"
                "def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith('_1E_universes_full.root'):\n        _moved.add(p)\n"
                "    if stage == 'before-verify' and '_1P_' in p:\n"
                "        _moved.add(p.split('.partial.')[0].replace(DEST, SRC_DIR).replace('_1P_', '_1A_'))")
        c = Case(base, "atime-moved", hook=hook); rc, o = c.run()
        mv = [l for l in o.splitlines() if '"step": "atime-moved"' in l]
        check("atime moves (1E during its read, 1A after it): rc 0, DONE atime_moved=2, both recorded with before/after",
              rc == 0 and last(o).endswith("atime_moved=2") and len(mv) == 2
              and any(NAME % "1E" in l and '"when": "after-read"' in l for l in mv)
              and any(NAME % "1A" in l and '"when": "end"' in l for l in mv) and all('"before_ns"' in l and '"after_ns"' in l for l in mv), o)
        check("atime moves: all 12 finals equal their sources", all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), c.finals())

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and '_1F_' in p:\n"
                "        fd = os.open(p, os.O_WRONLY); os.pwrite(fd, b'Z', 7); os.close(fd)")
        c = Case(base, "cfs-corrupt", hook=hook); rc, o = c.run()
        f = c.finals() or []
        check("the CFS copy differs from the source: rc 1, no final, no .sha256 for it",
              rc == 1 and "differs from the source" in o and NAME % "1F" not in f and NAME % "1F" + ".sha256" not in f, o)

        hook = "def HOOK(stage, p):\n    if stage == 'after-copy' and '_1C_' in p:\n        raise OSError(5, 'injected EIO')"
        c = Case(base, "oserror", hook=hook); rc, o = c.run()
        check("an OSError mid-run: rc 1 and the last line is 'CFS-SET1 FAIL OSError: ...' (no traceback)",
              rc == 1 and last(o).startswith("CFS-SET1 FAIL OSError: ") and "injected EIO" in last(o) and "Traceback" not in o, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and '_1G_' in p and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "drop"); flag = os.path.join(c.d, "dropped"); c.hook = hook % (flag, flag)
        rc1, o1 = c.run(); f1 = c.finals() or []
        check("a drop mid-file (killed after 1G's copy): finals 1A-1F and 1G's own partial <name>.partial.<host>.<pid>",
              rc1 == 137 and has_partial(f1, "1G") and NAME % "1G" not in f1 and NAME % "1F" in f1, (f1, o1))
        rc2, o2 = c.run(); f2 = c.finals() or []
        check("the rerun resumes: 6 resume-skips, the leftover partial removed and logged, rc 0, every final equals its source",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 6 and not any(".partial" in x for x in f2)
              and sum('"step": "removed-leftover"' in l and NAME % "1G" + ".partial." in l for l in o2.splitlines()) == 1
              and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), o2)

        # one instance: a second launch while the first holds the lock
        c = Case(base, "lock-race"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("after-copy", "_1A_", fl, fl, rel)
        p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
        held = wait_for(fl)
        rc2, o2 = c.run(timeout=60)
        open(rel, "w").close(); rc1 = p1.wait(timeout=120); o1 = open(os.path.join(c.d, "first.out")).read()
        check("a second instance while the first holds the lock: rc 9 'another instance holds', nothing of its own written",
              held and rc2 == 9 and "another instance holds" in o2 and '"step": "copied"' not in o2, o2)
        check("the first instance then completes: rc 0, DONE, 12 finals equal their sources",
              rc1 == 0 and last(o1).startswith("CFS-SET1 DONE files=12") and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS), o1)

        # a dead ssh pipe: the next heartbeat ends the process, leaving only a .partial
        c = Case(base, "broken-pipe", progress="1000"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "_1A_", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed mid-file (1A's verify): the process ends rc 1 at its next heartbeat; only 1A's partial, no final, no record",
              held and rc1 == 1 and has_partial(f, "1A") and NAME % "1A" not in f and NAME % "1A" + ".sha256" not in f
              and not any(x.startswith("runEventLoopOmniFold_1B") for x in f), (rc1, f, open(os.path.join(c.d, "popen.err")).read()))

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
            p = c.dstp("1L"); b = open(p, "rb").read(); open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        resumed("resume: a final does not match its record", tamper, "does not match its .sha256 record")
        resumed("resume: a final without its record", lambda c: os.remove(c.dstp("1N", ".sha256")), "without its .sha256")
        resumed("resume: the source key changed (chmod moves ctime)", lambda c: os.chmod(c.srcp("1M"), 0o600), "is not the recorded")
        def final_link(c):
            os.remove(c.dstp("1B")); os.symlink(c.srcp("1B"), c.dstp("1B"))
        resumed("resume: a final is a symlink", final_link, NAME % "1B" + " exists and is not a regular file")
        def final_fifo(c):
            os.remove(c.dstp("1C")); os.mkfifo(c.dstp("1C"))
        resumed("resume: a final is a FIFO", final_fifo, NAME % "1C" + " exists and is not a regular file", timeout=30)
        resumed("resume: an empty record", lambda c: open(c.dstp("1D", ".sha256"), "w").close(), "is empty or malformed")
        resumed("resume: a one-line (old-format) record",
                lambda c: open(c.dstp("1E", ".sha256"), "w").write(sha(c.srcp("1E")) + "  " + NAME % "1E" + "\n"), "is empty or malformed")
        def rec_link(c):
            r = c.dstp("1F", ".sha256"); keep = os.path.join(c.d, "rec-copy"); shutil.copy(r, keep); os.remove(r); os.symlink(keep, r)
        resumed("resume: a record is a symlink (to a valid copy)", rec_link, NAME % "1F" + ".sha256 is not a regular file")
        def rec_dir(c):
            os.remove(c.dstp("1G", ".sha256")); os.mkdir(c.dstp("1G", ".sha256"))
        resumed("resume: a record is a directory", rec_dir, NAME % "1G" + ".sha256 is not a regular file")

        c = Case(base, "dest-is-file"); open(c.dest, "w").write("x"); rc, o = c.run()
        check("DEST exists as a file: rc 9 'exists and is not our directory', untouched",
              rc == 9 and "exists and is not our directory" in o and open(c.dest).read() == "x", o)

        c = Case(base, "stale-partial"); os.makedirs(c.dest)
        junk = [NAME % "1A" + ".partial", NAME % "1A" + ".partial.otherhost.123", NAME % "1B" + ".sha256.tmp.otherhost.9",
                "SOURCE.SHA256SUMS.tmp.otherhost.7"]
        for j in junk:
            open(os.path.join(c.dest, j), "w").write("junk" * 999)
        open(c.dstp("1C", ".sha256.tmp"), "w").write("old-style temp name, not ours")
        rc, o = c.run(); f = c.finals() or []
        rm = sorted(l.split('"file": "')[1].split('"')[0] for l in o.splitlines() if '"step": "removed-leftover"' in l)
        check("leftover partial and temp files of other instances are removed by exact name and logged; rc 0, 1A equals its source",
              rc == 0 and rm == sorted(junk) and not any(j in f for j in junk) and sha(c.dstp("1A")) == sha(c.srcp("1A")), (rm, f, o))
        check("an unrelated name is left alone and does not block the own unique temp name",
              NAME % "1C" + ".sha256.tmp" in f and sha(c.dstp("1C")) == sha(c.srcp("1C")), f)
        c = Case(base, "leftover-not-regular"); os.makedirs(os.path.join(c.dest, NAME % "1A" + ".partial.otherhost.5"))
        rc, o = c.run()
        check("a leftover name that is not a regular file: rc 1, a human looks", rc == 1 and "is a leftover name but not a regular file" in o, o)

        # the lock not honoured (as on a filesystem whose fcntl locks are node-local): two live instances over one file
        NOLOCK = "fcntl.lockf = lambda *a, **k: None\n"
        for stage, label in (("before-verify", "first held mid-file, before its verify"), ("before-link", "first held after its verify and record, before its link")):
            c = Case(base, "nolock-" + stage); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
            c.hook = NOLOCK + BLOCK_HOOK % (stage, "_1A_", fl, fl, rel)
            p1 = c.popen(open(os.path.join(c.d, "first.out"), "w"))
            held = wait_for(fl)
            first_part = [x for x in (c.finals() or []) if x.startswith(NAME % "1A" + ".partial.")]
            rc2, o2 = c.run(timeout=120)
            open(rel, "w").close()
            try:
                rc1 = p1.wait(timeout=120)
            except subprocess.TimeoutExpired:
                p1.kill(); rc1 = "TIMEOUT"
            o1 = open(os.path.join(c.d, "first.out")).read(); f = c.finals() or []
            check("no lock, %s: the second removes the first's partial (logged) and finishes rc 0, DONE" % label,
                  held and len(first_part) == 1 and rc2 == 0 and last(o2).startswith("CFS-SET1 DONE")
                  and any('"step": "removed-leftover"' in l and first_part[0] in l for l in o2.splitlines()), (first_part, o2))
            check("no lock, %s: the first then fails rc 1 and takes no final; all 12 finals equal their sources, no partial left" % label,
                  rc1 == 1 and '"step": "copied"' not in o1 and all(sha(c.dstp(pl)) == sha(c.srcp(pl)) for pl in PLS)
                  and not any(".partial" in x for x in f), (rc1, o1[-800:], f))

        hook = ("def HOOK(stage, p):\n    if stage == 'before-link' and '_1A_' in p:\n"
                "        open(p.split('.partial.')[0], 'w').write('another instance')")
        c = Case(base, "final-appears", hook=hook); rc, o = c.run(); f = c.finals() or []
        check("a final appears before the link (EEXIST): rc 1 'another instance finished this file', that final not replaced",
              rc == 1 and "another instance finished this file" in o and open(c.dstp("1A")).read() == "another instance"
              and has_partial(f, "1A"), (f, o))

        # the verified line: a dead pipe ends the process before the record and the link, even with no heartbeat
        c = Case(base, "broken-pipe-verified"); fl, rel = os.path.join(c.d, "held"), os.path.join(c.d, "release")
        c.hook = BLOCK_HOOK % ("before-verify", "_1A_", fl, fl, rel)
        p1 = c.popen(subprocess.PIPE)
        held = wait_for(fl); p1.stdout.close(); open(rel, "w").close()
        try:
            rc1 = p1.wait(timeout=60)
        except subprocess.TimeoutExpired:
            p1.kill(); rc1 = "TIMEOUT"
        f = c.finals() or []
        check("stdout closed before 1A's verify, no heartbeat (live spacing): rc 1 at the 'verified' line; no record, no final for 1A",
              held and rc1 == 1 and has_partial(f, "1A") and NAME % "1A" not in f and NAME % "1A" + ".sha256" not in f, (rc1, f))

        # records: a FIFO (lstat before open) and one longer than 4096 bytes
        resumed("resume: a record is a FIFO", lambda c: (os.remove(c.dstp("1L", ".sha256")), os.mkfifo(c.dstp("1L", ".sha256"))),
                NAME % "1L" + ".sha256 is not a regular file", timeout=30)
        def rec_long(c):
            r_ = c.dstp("1M", ".sha256"); t_ = open(r_).read().rstrip("\n"); open(r_, "w").write(t_ + " " * 5000 + "\n")
        resumed("resume: a valid record padded past 4096 bytes", rec_long, "is longer than 4096 bytes")

        # errors: lockf other than EAGAIN/EACCES, and an OSError before anything is written
        c = Case(base, "lockf-enolck", hook="def _nolck(*a, **k):\n    raise OSError(errno.ENOLCK, 'injected ENOLCK')\nfcntl.lockf = _nolck\nHOOK = None")
        rc, o = c.run()
        check("lockf fails with ENOLCK: its own FAIL text (not 'another instance holds'), rc 1 after the mkdir",
              rc == 1 and "lockf on" in last(o) and "injected ENOLCK" in last(o) and "another instance holds" not in o, o)
        c = Case(base, "oserror-nothing-written", hook=("_ro = os.open\ndef _o(p, *a, **k):\n    if str(p).endswith('.cfs-set1.lock'):\n"
                                                        "        raise PermissionError(13, 'injected EACCES on the lock file')\n    return _ro(p, *a, **k)\n"
                                                        "os.open = _o\nHOOK = None"))
        os.makedirs(c.dest)
        rc, o = c.run()
        check("an uncaught OSError before anything is written: rc 9 and 'CFS-SET1 FAIL PermissionError: ...'",
              rc == 9 and last(o).startswith("CFS-SET1 FAIL PermissionError: ") and os.listdir(c.dest) == [], o)

        # the launcher's gates, with a fake ssh
        L = os.path.join(base, "launcher"); os.makedirs(os.path.join(L, "bin"))
        shutil.copy(PY, os.path.join(L, "cfs_set1_copy.py"))
        ssh = os.path.join(L, "bin", "ssh")
        open(ssh, "w").write("#!/bin/bash\nprintf '%s\\n' \"$@\" > \"$FAKE_ARGS\"\ncat > \"$FAKE_STDIN\"\necho 'CFS-SET1 DONE files=12 bytes=171136616965'\n")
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
            t = rewrite(SH, blk)
            t2 = t.replace("SCRIPT_SHA=__SCRIPT_SHA__", "SCRIPT_SHA=" + sha(PY)) if "__SCRIPT_SHA__" in t else t
            sp = os.path.join(L, "connect_cfs_set1.sh"); open(sp, "w").write(t2)
            if script_edit:
                open(os.path.join(L, "cfs_set1_copy.py"), "a").write("\n")
            else:
                shutil.copy(PY, os.path.join(L, "cfs_set1_copy.py"))
            if lockok == "other": open(lock, "w").write("token=ACK-COV2D-OTHER\n")
            elif lockok: open(lock, "w").write("token=ACK-COV2D-CFS1-TEST\n")
            elif os.path.exists(lock): os.remove(lock)
            env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": L, "FAKE_ARGS": os.path.join(L, "args.txt"),
                   "FAKE_STDIN": os.path.join(L, "stdin.bin"), "FAKE_BATT": batt}
            for f in ("args.txt", "stdin.bin"):
                if os.path.exists(os.path.join(L, f)): os.remove(os.path.join(L, f))
            r = subprocess.run(["/bin/bash", sp, gosha or sha(sp), "ACK-COV2D-CFS1-TEST"] + list(extra), capture_output=True, text=True, env=env, timeout=120)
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
        # each refusal must come from ITS gate (its own message), not from a later one such as an OUT name collision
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
