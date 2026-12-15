"""Tests for stage_nullsF_login.py and fs4_stage_connect.sh (cov2d, T0 fix ruling A).

The remote script runs on small fixtures in a temp tree: only its environment-bound constants block (and, for the
fixture cases, the TABLE) is rewritten. macOS has no O_NOATIME, so the runner sets os.O_NOATIME = 0, as the ENSEMBLE
staging test does; a moved source atime is modelled by wrapping os.read. The carried code is checked byte-identical to
stage_bank_dtn.py at the given commit. The driver runs with its lock path, ssh and script path rewritten in a copy.
Usage: python3 -I test_stage_nullsF.py <repo> <commit-with-staging-20261208>
"""
import hashlib, json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO, COMMIT = sys.argv[1], sys.argv[2]
del sys.argv[1:3]
SCRIPT = os.path.join(HERE, "stage_nullsF_login.py")
DRIVER = os.path.join(HERE, "fs4_stage_connect.sh")
# TEST-FIX-20261214: the committed connect names the login where it ran (a cov2d scratch dir), not this package dir. The
# Driver tests take that path from the committed bytes; _driver_script_line() refuses an empty or ambiguous match.


def _driver_script_line():
    lines = [ln for ln in open(DRIVER).read().splitlines() if ln.startswith("SCRIPT=")]
    if len(lines) != 1 or len(lines[0]) <= len("SCRIPT=") or not lines[0].endswith("/stage_nullsF_login.py"):
        raise AssertionError("TEST-FIX-20261214: the connect's SCRIPT= line is %r, not one non-empty login path" % lines)
    return lines[0]


DRIVER_SCRIPT_LINE = _driver_script_line()
ENS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
       "stage_bank_dtn.py")
JSONS = "docs/orchestration/state/s5p/ratios/nullsF/null-%s-F.json"
SRC_TEXT = open(SCRIPT).read()
SIZES = {"rho-genie_cv-F.npz": 37568, "rho-genie_mec-F.npz": 37982, "rho-nuwro_cv-F.npz": 42605,
         "rho-gibuu_cv-F.npz": 39772}   # staging-20261208 run-20261208T094415Z/READOUT.txt:19-22


def git_show(path):
    return subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (COMMIT, path)], capture_output=True, check=True).stdout


def block(src, a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


RUNNER = r'''
import os, sys
if not hasattr(os, "O_NOATIME"):
    os.O_NOATIME = 0
mode = os.environ.get("T_ATIME")
if mode:
    _read, n = os.read, [0]
    def read(fd, k):
        n[0] += 1
        if n[0] == 1:
            p = os.environ["T_ATIME"]
            s = os.stat(p)
            os.utime(p, ns=(s.st_atime_ns + 5 * 10**9, s.st_mtime_ns))
        return _read(fd, k)
    os.read = read
src = open(sys.argv[1]).read()
sys.argv = [sys.argv[1]]
exec(compile(src, "stage_nullsF_login.py", "exec"), {"__name__": "__main__"})
'''


class Tree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE"))
        self.d = os.path.realpath(self.tmp.name)
        self.root = self.d + "/pscratch/sd/j/josephrb"
        self.src = self.root + "/s5p-20260926/ratios/nullsF"
        os.makedirs(self.src)
        os.makedirs(self.root + "/s5p-20260926/bank_detector")
        self.rows = []
        for n in SIZES:
            b = os.urandom(SIZES[n])
            p = self.src + "/" + n
            with open(p, "wb") as f:
                f.write(b)
            s = os.stat(p)            # atime an hour ahead of mtime: relatime then leaves it alone on a read
            os.utime(p, ns=(s.st_mtime_ns + 3600 * 10**9, s.st_mtime_ns))
            self.rows.append([n, len(b), hashlib.sha256(b).hexdigest()])
        self.S = self.root + "/fs4-stage-20261210"
        with open(self.d + "/runner.py", "w") as f:
            f.write(RUNNER)

    def tearDown(self):
        self.tmp.cleanup()

    def prog(self, S=None, py=None, rows=None, hook=None, roots=None):
        t = SRC_TEXT
        blk = block(t, "# --- environment-bound constants", "# --- end of the block")
        new = blk
        for k, v in (("S", repr(S or self.S)), ("ROOTS", repr((roots or self.root,))), ("SRC", repr(self.src)),
                     ("PY_WANT", repr(py or tuple(sys.version_info[:3]))), ("HOOK", hook or "None")):
            new, k_n = re.subn(r"(?m)^%s = .*$" % k, lambda m: "%s = %s" % (k, v), new, count=1)
            self.assertEqual(k_n, 1, k)
        t = t.replace(blk, new)
        tb = block(t, "NULLSF = json.loads(", "\n")
        rows = self.rows if rows is None else rows
        t = t.replace(tb, "NULLSF = json.loads(r'''%s''')" % json.dumps(rows, separators=(",", ":")))
        t = t.replace("TOTAL = 157927", "TOTAL = %d" % sum(r[1] for r in rows))
        t = t.replace("bytes=157927", "bytes=%d" % sum(r[1] for r in rows))
        p = self.d + "/s.py"
        with open(p, "w") as f:
            f.write(t)
        return p

    def run_it(self, env=None, **k):
        p = self.prog(**k)
        e = dict(os.environ)
        e.update(env or {})
        r = subprocess.run([sys.executable, "-B", self.d + "/runner.py", p], capture_output=True, text=True, env=e)
        return r.returncode, r.stdout.strip().splitlines(), r.stderr

    def finals(self):
        d = self.S + "/ratios/nullsF"
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    # --- the remote script
    def test_happy_then_resume(self):
        rc, out, err = self.run_it()
        self.assertEqual(rc, 0, out[-3:] + [err])
        self.assertTrue(out[-1].startswith("FS4-STAGE-NULLSF DONE files=4 "), out[-1])
        self.assertIn("copied=4 resume_skips=0", out[-1])
        self.assertEqual(self.finals(), sorted(SIZES))
        for n, size, sha in self.rows:
            b = open(self.S + "/ratios/nullsF/" + n, "rb").read()
            self.assertEqual(hashlib.sha256(b).hexdigest(), sha)
            self.assertEqual(oct(os.stat(self.S + "/ratios/nullsF/" + n).st_mode & 0o777), "0o444")
        self.assertEqual(os.listdir(self.S + "/.partial"), [])
        rec = [json.loads(l) for l in out if l.startswith("{") and '"receipt"' in l]
        self.assertEqual(len(rec), 4)
        self.assertTrue(all(r["sha256"] == r["want"] for r in rec))
        self.assertEqual(sorted(os.listdir(self.src)), sorted(SIZES))      # sources untouched
        rc, out, err = self.run_it()
        self.assertEqual(rc, 0, out[-1])
        self.assertIn("copied=0 resume_skips=4", out[-1])

    def test_digest_mismatch_leaves_no_final(self):
        rows = [list(r) for r in self.rows]
        rows[1][2] = "0" * 64
        rc, out, err = self.run_it(rows=rows)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL stage_one refused rho-genie_mec-F.npz", out[-1])
        self.assertIn("sha256", err)
        self.assertEqual(self.finals(), ["rho-genie_cv-F.npz"])
        self.assertEqual(os.listdir(self.S + "/.partial"), [])

    def test_size_mismatch_refuses_before_writing(self):
        rows = [list(r) for r in self.rows]
        rows[2][1] += 1
        rc, out, err = self.run_it(rows=rows)
        self.assertEqual(rc, 9, out[-1])
        self.assertFalse(os.path.lexists(self.S))

    def test_symlinked_source_refuses(self):
        p = self.src + "/rho-nuwro_cv-F.npz"
        os.rename(p, self.d + "/elsewhere.npz")
        os.symlink(self.d + "/elsewhere.npz", p)
        rc, out, err = self.run_it()
        self.assertEqual(rc, 9, out[-1])
        self.assertFalse(os.path.lexists(self.S))

    def test_atime_moved_refuses(self):
        rc, out, err = self.run_it(env={"T_ATIME": self.src + "/rho-genie_cv-F.npz"})
        self.assertEqual(rc, 1, out[-1])
        self.assertIn("atime moved", err)
        self.assertEqual(self.finals(), [])

    def test_wrong_python_refuses(self):
        rc, out, err = self.run_it(py=(3, 6, 15) if tuple(sys.version_info[:3]) != (3, 6, 15) else (3, 9, 25))
        self.assertEqual(rc, 9, out[-1])
        self.assertIn("is not the measured login", out[-1])
        self.assertFalse(os.path.lexists(self.S))

    def test_bad_namespace_refuses(self):
        for S in (self.root + "/ensemble-stage-20261210", self.root + "/fs4-stage-2026121", self.root + "/x/fs4-stage-20261210"):
            rc, out, err = self.run_it(S=S)
            self.assertEqual(rc, 9, (S, out[-1]))
            self.assertFalse(os.path.lexists(S))

    def test_symlinked_root_refuses(self):
        # fs4-readout 2026-12-15, the 12-10 survivor "namespace no realpath" (mutants-out.txt:4): ROOTS[0] is a symlink
        # to the real root, so $S passes the name and prefix tests while its realpath lies under the link's target.
        # The realpath clause must stop it before anything is written there (rc 9).
        link = self.d + "/rootlink"
        os.symlink(self.root, link)
        rc, out, err = self.run_it(S=link + "/fs4-stage-20261210", roots=link)
        self.assertEqual(rc, 9, out[-1:] + [err[-300:]])
        self.assertIn("namespace", out[-1])
        self.assertFalse(os.path.lexists(self.S))      # realpath($S): nothing was created at the link's target

    def test_symlinked_stage_dir_refuses(self):
        os.makedirs(self.root + "/s5p-20260926/x")
        os.symlink(self.root + "/s5p-20260926/x", self.S)
        rc, out, err = self.run_it()
        self.assertEqual(rc, 9, out[-1])
        self.assertEqual(os.listdir(self.root + "/s5p-20260926/x"), [])

    def test_wrong_existing_final_refuses(self):
        os.makedirs(self.S + "/ratios/nullsF")
        with open(self.S + "/ratios/nullsF/rho-genie_cv-F.npz", "wb") as f:
            f.write(b"x")
        rc, out, err = self.run_it()
        self.assertEqual(rc, 1, out[-1])
        self.assertIn("is not the table's file", out[-1])

    def test_extra_name_in_final_dir_refuses(self):
        os.makedirs(self.S + "/ratios/nullsF")
        open(self.S + "/ratios/nullsF/stray.npz", "w").close()
        rc, out, err = self.run_it()
        self.assertEqual(rc, 1, out[-1])
        self.assertIn("not the 4", out[-1])

    # --- static
    def test_table_is_the_committed_jsons(self):
        tb = json.loads(block(SRC_TEXT, "NULLSF = json.loads(r'''", "''')")[len("NULLSF = json.loads(r'''"):])
        for n, size, sha in tb:
            g = re.fullmatch(r"rho-(.+)-F\.npz", n).group(1)
            j = json.loads(git_show(JSONS % g))["rho_npz"]
            self.assertEqual(j["path"], "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/" + n)
            self.assertEqual(j["sha256"], sha)
            self.assertEqual(SIZES[n], size)
        self.assertEqual(sorted(r[0] for r in tb), sorted(SIZES))
        self.assertIn("TOTAL = %d" % sum(SIZES.values()), SRC_TEXT)

    def test_carried_code_is_byte_identical(self):
        ens = git_show(ENS).decode()
        for a, b in (("class Stop(Exception):", "def same(a, b):"), ("def same(a, b):", "\n\n\ndef "),
                     ("def own_dir(p):", "# --- TABLE")):
            self.assertEqual(block(SRC_TEXT, a, b), block(ens, a, b), a)
        r_mine = SRC_TEXT[SRC_TEXT.index("def run():"):]
        r_ens = ens[ens.index("def run():"):]
        self.assertEqual(r_mine.replace("FS4-STAGE-NULLSF", "ENS-STAGE-A"), r_ens)

    def test_no_other_mutating_call(self):
        calls = re.findall(r"\bos\.(unlink|remove|rename|replace|rmdir|removedirs|link|symlink|mkdir|makedirs|"
                           r"chmod|fchmod|truncate|utime|listdir|scandir|walk)\(([^)]*)\)", SRC_TEXT)
        got = sorted(set("%s(%s)" % c for c in calls))
        self.assertEqual(got, sorted({'fchmod(fd_out, 0o444)', 'link(part, final)', 'listdir(S + "/.partial")',
                                      'listdir(S + "/ratios/nullsF")', 'mkdir(p, 0o750)', 'unlink(path)',
                                      'link(partial, $S/ratios/nullsF/<name>)'}), got)
        self.assertNotIn("shutil", SRC_TEXT)
        self.assertNotIn("subprocess", SRC_TEXT)
        self.assertEqual(SRC_TEXT.count("os.open("), 3)


@unittest.skipUnless(sys.platform == "darwin", "fs4_stage_connect.sh is an already-run one-shot macOS connect "
                     "(run-20261210T210614Z; its sha is fenced in SHA256SUMS.txt): BSD date -j and getconf "
                     "DARWIN_USER_TEMP_DIR. Off macOS this skip hides test_fail_verdict_is_exit_6, "
                     "test_gates_refuse_before_contact and test_pass_sends_the_hashed_bytes (TEST-FIX-20261214.txt)")
class Driver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE"))
        self.d = os.path.realpath(self.tmp.name)
        self.lock = self.d + "/lock"
        self.tok = "ACK-COV2D-FS4STAGE-20261210T000000Z"
        with open(self.lock, "w") as f:
            f.write("token=%s\nlaunch_by_utc=2099-01-01T00:00:00Z\n" % self.tok)
        with open(self.d + "/ssh", "w") as f:       # stub: record the remote command and the bytes on stdin
            f.write('#!/bin/bash\nfor a; do last="$a"; done\nprintf "%%s" "$last" > %s/remote-cmd\ncat > %s/sent\n'
                    'echo "FS4-STAGE-NULLSF ${STUB_VERDICT:-DONE files=4 bytes=157927 copied=4 resume_skips=0}"\n'
                    % (self.d, self.d))
        os.chmod(self.d + "/ssh", 0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def drv(self, script=SCRIPT):
        t = open(DRIVER).read()
        for a, b in (("LOCK=/Users/josephbailey/.cov2d/window.lock", "LOCK=" + self.lock),
                     ('/usr/bin/ssh -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov "$RCMD"', self.d + '/ssh -o ControlPath=none -o BatchMode=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=8 saul.nersc.gov "$RCMD"'),
                     (DRIVER_SCRIPT_LINE, "SCRIPT=" + script)):
            self.assertEqual(t.count(a), 1, a)
            t = t.replace(a, b)
        p = self.d + "/drv.sh"
        with open(p, "w") as f:
            f.write(t)
        return p

    def go(self, tok=None, out=None, script=SCRIPT, env=None):
        e = dict(os.environ)
        e.update(env or {})
        r = subprocess.run(["bash", self.drv(script), tok or self.tok, out or self.d + "/OUT"], capture_output=True,
                           text=True, env=e)
        return r.returncode, r.stdout

    def test_pass_sends_the_hashed_bytes(self):
        rc, out = self.go()
        self.assertEqual(rc, 0, out)
        self.assertIn("STAGE PASS", out)
        self.assertEqual(open(self.d + "/sent", "rb").read(), open(SCRIPT, "rb").read())
        self.assertEqual(open(self.d + "/remote-cmd").read(),
                         "exec timeout -k 10 600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -")
        sha = hashlib.sha256(open(SCRIPT, "rb").read()).hexdigest()
        self.assertTrue(open(self.d + "/OUT/script-sha256.txt").read().startswith(sha))
        self.assertEqual([x for x in os.listdir(os.path.realpath(subprocess.run(
            ["getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True).stdout.strip()))
            if x.startswith("fs4stage.")], [])

    def test_fail_verdict_is_exit_6(self):
        rc, out = self.go(env={"STUB_VERDICT": "FAIL x"})
        self.assertEqual(rc, 6, out)

    def test_gates_refuse_before_contact(self):
        bad = self.d + "/bad.py"
        with open(bad, "wb") as f:
            f.write(open(SCRIPT, "rb").read() + b"\n")
        os.makedirs(self.d + "/EXISTS")
        for kw in ({"tok": "ACK-COV2D-FS4FULLFETCH-20261210T000000Z"}, {"tok": "ACK-COV2D-FS4STAGE-20261210T000001Z"},
                   {"out": self.d + "/EXISTS"}, {"script": bad}):
            rc, out = self.go(**kw)
            self.assertEqual(rc, 3, (kw, out))
            self.assertFalse(os.path.exists(self.d + "/sent"), kw)
        with open(self.lock, "w") as f:
            f.write("token=%s\nlaunch_by_utc=2000-01-01T00:00:00Z\n" % self.tok)
        rc, out = self.go()
        self.assertEqual(rc, 3, out)


class DriverScriptLine(unittest.TestCase):
    """TEST-FIX-20261214, runs on every OS: the value the Driver tests derive is the committed connect's one SCRIPT=
    line, a non-empty login path whose bytes are this package's login (the connect's SCRIPT_SHA)."""

    def test_the_derived_script_line_is_the_committed_one(self):
        t = open(DRIVER).read()
        self.assertTrue(DRIVER_SCRIPT_LINE.startswith("SCRIPT=/"))
        self.assertGreater(len(DRIVER_SCRIPT_LINE), len("SCRIPT=/stage_nullsF_login.py"))
        self.assertEqual(t.count("\n" + DRIVER_SCRIPT_LINE + "\n"), 1)
        sha = re.search(r"(?m)^SCRIPT_SHA=([0-9a-f]{64})$", t).group(1)
        self.assertEqual(hashlib.sha256(open(SCRIPT, "rb").read()).hexdigest(), sha)


def _skip_guard():
    """TEST-FIX-20261214: Driver is the one skip, and only off macOS. Any other skipped class or test raises. Run at
    import, so it holds under unittest and pytest even if a class holding a test of it were skipped."""
    g = globals()
    classes = {n for n, c in g.items() if isinstance(c, type) and issubclass(c, unittest.TestCase)}
    if classes != {"Tree", "Driver", "DriverScriptLine"}:
        raise AssertionError("TEST-FIX-20261214 skip guard: test classes are %s" % sorted(classes))
    skipped = {n for n in classes if getattr(g[n], "__unittest_skip__", False)}
    if skipped != (set() if sys.platform == "darwin" else {"Driver"}):
        raise AssertionError("TEST-FIX-20261214 skip guard: skipped classes are %s" % sorted(skipped))
    for n in classes:
        for a in vars(g[n]):
            if a.startswith("test") and getattr(getattr(g[n], a), "__unittest_skip__", False):
                raise AssertionError("TEST-FIX-20261214 skip guard: %s.%s is skipped" % (n, a))


_skip_guard()


if __name__ == "__main__":
    unittest.main(verbosity=2)
