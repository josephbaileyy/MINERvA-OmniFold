"""Tests of the set-1 CFS copy: cfs_set1_copy.py run locally on small fixtures, and connect_cfs_set1.sh's gates with a
fake ssh. No network, no NERSC.
The copy script under test is a copy whose environment-bound block is rewritten (SRC_DIR, DEST_PARENT, NOATIME=0
because macOS has no O_NOATIME, HOOK, and FILES/TOTAL for 12 small files); every other byte is the original's. The
original block's FILES rows are first checked against the committed 11-10 retention record.
usage: /usr/bin/python3 -I -B test_cfs_set1.py [copy.py] [connect.sh]   (exit 0 = all pass)"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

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
    def __init__(self, base, label, sizes=None, hook="HOOK = None"):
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
        self.hook = hook

    def script(self, files=None):
        f = files if files is not None else self.files
        block = ("SRC_DIR = %r\nDEST_PARENT = %r\nNOATIME = 0\n%s\nFILES = %r\nTOTAL = %d\n"
                 % (self.src, self.parent, self.hook, f, sum(x[1] for x in f)))
        p = os.path.join(self.d, "copy.py")
        open(p, "w").write(rewrite(PY, block))
        return p

    def run(self, files=None):
        p = self.script(files)
        r = subprocess.run(["/usr/bin/python3", "-I", "-B", "-S", "-"], stdin=open(p), capture_output=True, text=True,
                           timeout=300)
        return r.returncode, r.stdout + r.stderr

    def finals(self):
        return sorted(x for x in os.listdir(self.dest)) if os.path.isdir(self.dest) else None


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
        check("the block keeps O_NOATIME and no HOOK in the live script", "NOATIME = os.O_NOATIME\nHOOK = None\n" in blk)
        check("the source read opens with NOATIME and O_NOFOLLOW (static)", src.count("fl = os.O_RDONLY | NOATIME | os.O_NOFOLLOW") == 1
              and src.count("fd = os.open(src, fl)") == 1)

        c = Case(base, "happy"); before = {pl: os.lstat(os.path.join(c.src, NAME % pl)) for pl in PLS}
        rc, o = c.run()
        check("happy: rc 0 and the DONE line", rc == 0 and o.rstrip().splitlines()[-1].startswith("CFS-SET1 DONE files=12"), o)
        ok = all(sha(os.path.join(c.dest, NAME % pl)) == sha(os.path.join(c.src, NAME % pl)) for pl in PLS)
        check("happy: 12 finals equal their sources", ok, c.finals())
        names = sorted([NAME % pl for pl in PLS] + [NAME % pl + ".sha256" for pl in PLS] + ["SOURCE.SHA256SUMS"])
        check("happy: no .partial or .tmp left; 12 .sha256 records and SOURCE.SHA256SUMS", c.finals() == names, c.finals())
        sums = open(os.path.join(c.dest, "SOURCE.SHA256SUMS")).read()
        check("happy: SOURCE.SHA256SUMS lists the 12 source sha256 in order",
              sums == "".join("%s  %s\n" % (sha(os.path.join(c.src, NAME % pl)), NAME % pl) for pl in PLS), sums)
        after = {pl: os.lstat(os.path.join(c.src, NAME % pl)) for pl in PLS}
        check("happy: source atimes and mtimes unchanged", all((before[p].st_atime_ns, before[p].st_mtime_ns) == (after[p].st_atime_ns, after[p].st_mtime_ns) for p in PLS))

        def stop9(label, prep, extra=""):
            c = Case(base, label); files = prep(c)
            rc, o = c.run(files)
            check(label + ": rc 9, nothing written (no DEST)" + extra, rc == 9 and not os.path.lexists(c.dest) and "CFS-SET1 FAIL" in o, o)

        stop9("size differs", lambda c: [(pl, s + (1 if pl == "1D" else 0), m) for pl, s, m in c.files])
        stop9("mtime differs", lambda c: [(pl, s, m + (5 if pl == "1M" else 0)) for pl, s, m in c.files])
        stop9("a source missing", lambda c: (os.remove(os.path.join(c.src, NAME % "1G")), c.files)[1])
        def mklink(c):
            p = os.path.join(c.src, NAME % "1B"); real = os.path.join(c.d, "real1B"); os.rename(p, real); os.symlink(real, p); return c.files
        stop9("a source is a symlink", mklink)
        stop9("a source has nlink 2", lambda c: (os.link(os.path.join(c.src, NAME % "1C"), os.path.join(c.d, "extra")), c.files)[1])
        stop9("DEST parent missing", lambda c: (shutil.rmtree(c.parent), c.files)[1])

        c = Case(base, "src-dir-symlink"); real = c.src + "-real"; os.rename(c.src, real); os.symlink(real, c.src)
        rc, o = c.run()
        check("SRC_DIR reached through a symlink: rc 9 (not its own realpath), nothing written",
              rc == 9 and "realpath" in o and not os.path.lexists(c.dest), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and '_1P_' in p:\n"
                "        q = p.replace('.partial', '').replace(DEST, SRC_DIR).replace('_1P_', '_1A_'); s = os.lstat(q)\n"
                "        os.utime(q, ns=(s.st_atime_ns + 10**9, s.st_mtime_ns))")
        c = Case(base, "changed-after-copy", hook=hook); rc, o = c.run()
        check("a source copied earlier changes before the end: rc 1, no SOURCE.SHA256SUMS",
              rc == 1 and "changed after the copy" in o and "SOURCE.SHA256SUMS" not in (c.finals() or []), o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and '_1A_' in p:\n"
                "        q = p.replace('_1A_', '_1B_'); b = open(q, 'rb').read(); open(q, 'wb').write(b[::-1])")
        c = Case(base, "changed-before-open", hook=hook); rc, o = c.run()
        check("a source changes between pass 1 and its open: rc 1, no final for it",
              rc == 1 and "changed between pass 1 and the open" in o and NAME % "1B" not in (c.finals() or []), o)

        c = Case(base, "dest-is-file"); open(c.dest, "w").write("x"); rc, o = c.run()
        check("DEST exists as a file: rc 9, untouched", rc == 9 and open(c.dest).read() == "x", o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and p.endswith('_1E_universes_full.root'):\n"
                "        s = os.lstat(p); os.utime(p, ns=(s.st_atime_ns + 10**9, s.st_mtime_ns))")
        c = Case(base, "atime-moved", hook=hook); rc, o = c.run()
        f = c.finals() or []
        check("a source atime moves during the read: rc 1, its .partial left, no final for it, earlier finals kept",
              rc == 1 and "atime moved" in o and NAME % "1E" + ".partial" in f and NAME % "1E" not in f and NAME % "1D" in f, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'before-verify' and '_1F_' in p:\n"
                "        fd = os.open(p, os.O_WRONLY); os.pwrite(fd, b'Z', 7); os.close(fd)")
        c = Case(base, "cfs-corrupt", hook=hook); rc, o = c.run()
        f = c.finals() or []
        check("the CFS copy differs from the source: rc 1, no final, no .sha256 for it",
              rc == 1 and "differs from the source" in o and NAME % "1F" not in f and NAME % "1F" + ".sha256" not in f, o)

        hook = ("def HOOK(stage, p):\n    if stage == 'after-copy' and '_1G_' in p and not os.path.exists(%r):\n"
                "        open(%r, 'w').close(); os._exit(137)")
        c = Case(base, "drop"); flag = os.path.join(c.d, "dropped"); c.hook = hook % (flag, flag)
        rc1, o1 = c.run(); f1 = c.finals() or []
        check("a drop mid-file (killed after 1G's copy): only finals 1A-1F and 1G's .partial exist",
              rc1 == 137 and NAME % "1G" + ".partial" in f1 and NAME % "1G" not in f1 and NAME % "1F" in f1, o1)
        rc2, o2 = c.run(); f2 = c.finals() or []
        check("the rerun resumes: 6 resume-skips, rc 0, every final equals its source, no .partial",
              rc2 == 0 and o2.count('"step": "resume-skip"') == 6 and not any(x.endswith(".partial") for x in f2)
              and all(sha(os.path.join(c.dest, NAME % pl)) == sha(os.path.join(c.src, NAME % pl)) for pl in PLS), o2)

        c = Case(base, "resume-tampered"); rc, o = c.run()
        p = os.path.join(c.dest, NAME % "1L"); b = open(p, "rb").read(); open(p, "wb").write(b[:-1] + bytes([b[-1] ^ 1]))
        rc2, o2 = c.run()
        check("a rerun finds a final that does not match its record: rc 1, the final is not overwritten",
              rc == 0 and rc2 == 1 and "does not match its .sha256 record" in o2 and open(p, "rb").read() != open(os.path.join(c.src, NAME % "1L"), "rb").read(), o2)

        c = Case(base, "final-no-record"); rc, o = c.run(); os.remove(os.path.join(c.dest, NAME % "1N" + ".sha256"))
        rc2, o2 = c.run()
        check("a rerun finds a final without its .sha256: rc 1", rc2 == 1 and "without its .sha256" in o2, o2)

        c = Case(base, "stale-partial"); os.makedirs(c.dest); open(os.path.join(c.dest, NAME % "1A" + ".partial"), "w").write("junk" * 999)
        rc, o = c.run()
        check("a stale .partial is truncated and rewritten: rc 0, 1A equals its source",
              rc == 0 and sha(os.path.join(c.dest, NAME % "1A")) == sha(os.path.join(c.src, NAME % "1A")), o)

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
