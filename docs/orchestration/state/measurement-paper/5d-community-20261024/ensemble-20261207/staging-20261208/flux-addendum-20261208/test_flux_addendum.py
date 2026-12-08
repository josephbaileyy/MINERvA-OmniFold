"""Tests of the ENSEMBLE staging flux addendum (local; no NERSC). Run: python3 -B test_flux_addendum.py [-v]

Static: the table regenerates equal from the committed stage-5 record; the script's TABLE block equals it; the
carried code is byte-identical to the merged connect B (stage_tape_login.py b7d47cb8: lines 26-231 and 236-242,
and run() with only its tag) and connect C (stage_receipt_login.py bdd3d1cc: measure(), lines 66-89), and
carryover-b7d47cb8.txt is the whole-file diff; launcher-diff-f491032b.txt is the launcher's diff from the merged
launcher; the launcher pins the script's sha; no protected or CFS path in the code, and no destination related to a
protected path; the only listing is of $S/inputs-flux.
Run cases use the merged harness (test_ensemble_stage.py's RUNNER: macOS has no O_NOATIME, so it is set to 0) on a
fixture $S that already holds .tape, .partial and inputs/, with a fake hsi; the launcher runs with fake ssh, pmset,
ssh-keygen and stat.
"""
import difflib, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)
import test_ensemble_stage as T           # the merged harness: RUNNER and the substitution helpers only

REPO = T.REPO
D = os.path.join(HERE, "stage_flux_addendum_login.py")
L = os.path.join(HERE, "connect_ensemble_flux_addendum.sh")
TABLE = json.load(open(os.path.join(HERE, "tables", "flux-table.json")))
MERGED = "f91d85bec105a3a46c1b12be54d819f7a6e52fa6"     # the merge whose launcher ran the staging (GO ...-f91d85be)
REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
SB_SHA = "b7d47cb8378147cca5b9dd2869524811dced45e0d66a0bc63de677ae4805e2aa"
SC_SHA = "bdd3d1ccd64236a9b3e7d9b2fd724e33e1d4355c83f5241b760361ef9fcd3f2f"
L0_SHA = "f491032b1f079ce1cd288f0036accc5d49ba039efb08506521d364f8dc810332"
PROT = "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
TS = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
NAME = "flux_integral_universes_MEFHC.root"
sha = T.sha


def merged(name, want):
    b = subprocess.run(["git", "-C", REPO, "show", MERGED + ":" + REL + name], capture_output=True, check=True).stdout
    assert sha(b) == want, (name, sha(b))
    return b.decode()


def seg(text, a, b):
    return "\n".join(text.split("\n")[a - 1:b]) + "\n"


def carry_diff():
    old = merged("stage_tape_login.py", SB_SHA)
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), open(D).read().splitlines(keepends=True),
                                        "stage_tape_login.py@%s (b7d47cb8)" % MERGED[:8],
                                        "flux-addendum-20261208/stage_flux_addendum_login.py", n=0))


def launcher_diff():
    old = merged("connect_ensemble_stage.sh", L0_SHA)
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), open(L).read().splitlines(keepends=True),
                                        "connect_ensemble_stage.sh@%s (f491032b)" % MERGED[:8],
                                        "flux-addendum-20261208/connect_ensemble_flux_addendum.sh", n=0))


class Static(unittest.TestCase):
    def test_table_regenerates(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "make_flux_table.py"), "--repo", REPO, "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_table_values(self):
        # the director's message of 2026-12-08 and the stage-5 record agree
        self.assertEqual(TABLE["member"]["sha256"], "5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb")
        self.assertEqual(TABLE["member"]["size"], 6396)
        self.assertEqual(TABLE["tar"]["sha256"], "08986cca1b8affbd6a5a9013390809fd0ca7d40f92b7a6a5b614d02482faef37")
        self.assertEqual(TABLE["tar"]["size"], 264284160)
        self.assertEqual(TABLE["tar"]["hpss"], "/home/j/josephrb/cov2d-stage5-hpss-20261207/cov2d-stage5-20261207.tar")
        self.assertEqual(TABLE["member"]["dest"], TS + "/inputs-flux/" + NAME)

    def test_embedded_table(self):
        m = re.search(r"^TABLE = json\.loads\(r'''(.*)'''\)$", open(D).read(), re.M)
        self.assertEqual(json.loads(m.group(1)), TABLE)

    def test_carried_code(self):
        sb, sc, src = merged("stage_tape_login.py", SB_SHA), merged("stage_receipt_login.py", SC_SHA), open(D).read()
        for a, b in ((26, 231), (236, 242)):
            self.assertIn(seg(sb, a, b), src, (a, b))
        self.assertTrue(seg(sb, 26, 26).startswith("import base64"))
        self.assertTrue(seg(sb, 236, 236).startswith("TABLE_S = "))
        self.assertIn("\n# --- carried from stage_receipt_login.py bdd3d1cc (measure, lines 66-89)\n" + seg(sc, 66, 89)
                      + "# --- end of the carried receipt code\n", src)
        self.assertTrue(seg(sc, 66, 66).startswith("def measure(p, size):"))
        self.assertTrue(seg(sc, 89, 89).startswith("    return s, h.hexdigest()"))
        run = seg(sb, 277, 300)
        self.assertEqual(run.count('print("ENS-STAGE-B '), 1)
        self.assertTrue(src.endswith(run.replace('print("ENS-STAGE-B ', 'print("ENS-STAGE-D ').rstrip("\n") + "\n"))

    def test_carryover_record(self):
        rec = open(os.path.join(HERE, "carryover-b7d47cb8.txt")).read()
        self.assertTrue(rec.endswith(carry_diff()), "carryover-b7d47cb8.txt does not end with the computed diff")
        # every removed line of SB is in its docstring, TABLE, FLUX_B64 or main(), or the run() tag
        old = merged("stage_tape_login.py", SB_SHA).split("\n")
        for h in re.finditer(r"^@@ -(\d+)(?:,(\d+))? ", carry_diff(), re.M):
            a, n = int(h.group(1)), int(h.group(2) if h.group(2) is not None else 1)
            for k in range(a, a + n):
                self.assertTrue(k <= 25 or 232 <= k <= 235 or 243 <= k <= 276 or k == 294, (k, old[k - 1][:60]))

    def test_launcher_diff_record(self):
        rec = open(os.path.join(HERE, "launcher-diff-f491032b.txt")).read()
        self.assertTrue(rec.endswith(launcher_diff()), "launcher-diff-f491032b.txt does not end with the computed diff")
        d = launcher_diff()
        # every gate line of the merged launcher survives unchanged
        for g in ('[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]', '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]]',
                  'bad=$(safe_dir "${SNAPROOT%/*}")', 'case "$batt" in "Now drawing from \'AC Power\'"*)',
                  '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"', "-o ProxyJump=none -o ProxyCommand=none",
                  'snapcheck() {', 'certleft() {', 'set -o noclobber'):
            self.assertIn(g, open(L).read(), g)
            self.assertNotIn("\n-" + g, d, g)

    def test_launcher_pin(self):
        m = re.search(r"^SD_SHA=([0-9a-f]{64})$", open(L).read(), re.M)
        self.assertTrue(m)
        self.assertEqual(m.group(1), sha(open(D, "rb").read()))

    def test_no_protected_or_cfs_path(self):
        raw = open(PROT, "rb").read()
        self.assertEqual(hashlib.sha256(raw).hexdigest()[:8], "9de02274")
        norm = lambda p: "/pscratch" + p[len("/global/pscratch"):] if p.startswith("/global/pscratch/") else p
        prot = [norm(l.strip().rstrip("/")) for l in raw.decode().splitlines() if l.strip()]
        self.assertEqual(len(prot), 36)
        for path in (D, L):
            src = open(path).read()
            for code in re.split(r"^.*json\.loads\(r'''.*$", src, flags=re.M):
                self.assertNotIn("/global/cfs", code, path)
                for q in prot:
                    self.assertNotIn(q, code, (path, q))
        rel = lambda a, b: a == b or a.startswith(b + "/") or b.startswith(a + "/")
        paths = [TS, TS + "/.tape", TS + "/.partial", TS + "/inputs-flux", TABLE["member"]["dest"],
                 TS + "/.tape/" + os.path.basename(TABLE["tar"]["hpss"])]
        self.assertEqual([(a, q) for a in paths for q in prot if rel(norm(a), q)], [])
        self.assertTrue(any(rel(prot[2] + "/x", q) for q in prot))          # the check itself fires

    def test_fence_paths_current(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "make_fence_paths.py")], capture_output=True,
                           text=True, check=True)
        self.assertEqual(open(os.path.join(HERE, "fence-paths.txt")).read(), r.stdout)
        self.assertIn("#   D saul.nersc.gov exec timeout -k 10 1500 nice -n 19 ", r.stdout)
        self.assertNotIn("/global/cfs", r.stdout)
        self.assertNotIn("dtn01", r.stdout)

    def test_listing_calls(self):
        src = open(D).read()
        self.assertEqual(re.findall(r"os\.listdir\([^)]*\)", src), ['os.listdir(S + "/" + DEST_DIR)'])
        for bad in ("os.walk(", "glob.", "import glob", "os.scandir(", "os.rename(", "os.replace(", "shutil.", "htar"):
            code = src.split('"""', 2)[2]
            self.assertNotIn(bad, code, bad)


class Fixture:
    """ROOT/pscratch/sd/j/josephrb/ensemble-stage-20261208 as the staging run left it (.tape, .partial, inputs/),
    ROOT/hpss/<the stage-5 tar> with 5 regular members, ROOT/bin/hsi (fake)"""

    def __init__(self, members=None, extra=None):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="ensflux-"))
        self.root = self.d + "/pscratch/sd/j/josephrb"
        self.S = self.root + "/ensemble-stage-20261208"
        for p in (self.S + "/.tape", self.S + "/.partial", self.S + "/inputs", self.d + "/hpss", self.d + "/bin"):
            os.makedirs(p, mode=0o750)
        for n in ("flux_universes.npz", "of_inputs_5d.npz"):
            p = self.S + "/inputs/" + n
            open(p, "wb").write(n.encode())
            os.chmod(p, 0o444)
        self.inputs_before = self.snapshot(self.S + "/inputs")
        self.data = b"flux universes " * 400
        names = ["ibucov-f-run2/stage/" + x for x in (NAME, "libRooUnfold.so", "data_5731000.root",
                                                      "data_5721000.root", "g2r_map_uni-staged.npz")]
        self.tar = self.d + "/hpss/" + os.path.basename(TABLE["tar"]["hpss"])
        with tarfile.open(self.tar, "w", format=tarfile.GNU_FORMAT) as t:
            for n in (members if members is not None else names):
                b = self.data if n.endswith(NAME) else n.encode()
                ti = tarfile.TarInfo(n); ti.size = len(b)
                t.addfile(ti, io.BytesIO(b))
            if extra:
                extra(t)
        self.table = {"tar": dict(TABLE["tar"], size=os.path.getsize(self.tar), sha256=sha(open(self.tar, "rb").read())),
                      "member": dict(TABLE["member"], size=len(self.data), sha256=sha(self.data))}
        self.hsilog = self.d + "/hsi.log"
        self.write_hsi()

    @staticmethod
    def snapshot(d):
        return sorted((n, os.lstat(d + "/" + n).st_mtime_ns, os.lstat(d + "/" + n).st_ino) for n in os.listdir(d))

    def write_hsi(self, rc=0, trunc=False):
        T.Fixture.write_hsi(self, rc, trunc)

    def script(self, hook=None, table=None):
        src = open(D).read()
        src = T.sub_const(src, S=repr(self.S), ROOTS=repr((self.root, self.d + "/global/pscratch/sd/j/josephrb")),
                          HSI=repr(self.d + "/bin/hsi"), HOOK=hook or "None")
        src = T.sub_table(src, "TABLE", table or self.table)
        p = self.d + "/" + os.path.basename(D)
        open(p, "w").write(src)
        return p

    def run(self, spec=None, hook=None, table=None):
        p = self.script(hook, table)
        open(self.d + "/runner.py", "w").write(T.RUNNER)
        env = dict(os.environ, T_SPEC=json.dumps(spec or {}))
        return subprocess.run([sys.executable, "-B", self.d + "/runner.py", p], capture_output=True, text=True,
                              env=env, timeout=120)

    @property
    def final(self):
        return self.S + "/inputs-flux/" + NAME

    def close(self):
        T.Fixture.close(self)


class StepD(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.close()

    def assertFail(self, r, rc, text):
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertTrue(T.last(r).startswith("ENS-STAGE-D FAIL"), T.last(r))
        self.assertIn(text, T.last(r))

    def test_happy_and_resume(self):
        r = self.f.run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(T.last(r), "ENS-STAGE-D DONE tars=1 members=1 extracted=1 resume_skips=0 receipt=1")
        self.assertEqual(open(self.f.final, "rb").read(), self.f.data)
        s = os.lstat(self.f.final)
        self.assertEqual((s.st_mode & 0o7777, s.st_nlink), (0o444, 1))
        rows = [l for l in r.stdout.splitlines() if l.startswith("RECEIPT\t")]
        self.assertEqual(rows, ["RECEIPT\t%s\t%d\t%d\t%s" % (TS + "/inputs-flux/" + NAME, len(self.f.data),
                                                             s.st_mtime_ns, sha(self.f.data))])
        self.assertEqual(T.steps(r, "tar-sha256")[0]["equal"], True)
        self.assertEqual(os.listdir(self.f.S + "/inputs-flux"), [NAME])
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])
        self.assertEqual(self.f.snapshot(self.f.S + "/inputs"), self.f.inputs_before)    # inputs/ untouched
        calls = open(self.f.hsilog).read().splitlines()
        self.assertEqual(len(calls), 1)
        self.assertRegex(calls[0], r"^-q get %s/\.tape/cov2d-stage5-20261207\.tar\.part\.[^ ]+\.[0-9]+ : %s$"
                         % (re.escape(self.f.S), re.escape(TABLE["tar"]["hpss"])))
        tape = sorted(os.listdir(self.f.S + "/.tape"))
        self.assertEqual(len(tape), 2)                       # the tar and hsi's part name (never unlinked)
        r = self.f.run()                                     # resume: the tar is reused, the final re-hashed
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(T.last(r), "ENS-STAGE-D DONE tars=1 members=1 extracted=0 resume_skips=1 receipt=1")
        self.assertEqual(len(open(self.f.hsilog).read().splitlines()), 1)
        self.assertEqual(len(T.steps(r, "tape-reuse")), 1)

    def test_inputs_never_touched(self):
        r = self.f.run(spec={"forbid_prefix": self.f.S + "/inputs"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FORBIDDEN", r.stderr)

    def test_no_staged_root_nothing_created(self):
        for gone in (".tape", ".partial"):
            g = Fixture()
            try:
                os.rmdir(g.S + "/" + gone)
                r = g.run()
                self.assertFail(r, 9, "does not exist")
                self.assertFalse(os.path.lexists(g.S + "/inputs-flux"))
                self.assertFalse(os.path.exists(g.hsilog))
            finally:
                g.close()
        g = Fixture()
        try:
            shutil.rmtree(g.S)
            r = g.run()
            self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
            self.assertFalse(os.path.lexists(g.S))
        finally:
            g.close()

    def test_tar_sha_mismatch(self):
        t = json.loads(json.dumps(self.f.table))
        t["tar"]["sha256"] = "0" * 64
        r = self.f.run(table=t)
        self.assertFail(r, 1, "not the record's")
        self.assertFalse(os.path.lexists(self.f.final))
        self.assertEqual(T.steps(r, "tar-sha256")[0]["equal"], False)

    def test_tar_size_mismatch(self):
        t = json.loads(json.dumps(self.f.table))
        t["tar"]["size"] += 512
        self.assertFail(self.f.run(table=t), 1, "the archiving record says")
        self.assertFalse(os.path.lexists(self.f.final))

    def test_member_count_and_kinds(self):
        for members, extra in ((None, lambda t: t.addfile(tarfile.TarInfo("x/extra"), io.BytesIO(b""))),
                               (["ibucov-f-run2/stage/" + NAME, "a", "b", "c"], None)):
            g = Fixture(members=members, extra=extra)
            try:
                self.assertFail(g.run(), 1, "not the record's 5 regular files")
                self.assertFalse(os.path.lexists(g.final))
            finally:
                g.close()

        def dirm(t):                     # B's check_members accepts a directory member; this step refuses it
            ti = tarfile.TarInfo("ibucov-f-run2/stage/sub"); ti.type = tarfile.DIRTYPE
            t.addfile(ti)
        g = Fixture(members=["ibucov-f-run2/stage/" + NAME, "a", "b", "c"], extra=dirm)
        try:
            self.assertFail(g.run(), 1, "not the record's 5 regular files")
            self.assertFalse(os.path.lexists(g.final))
        finally:
            g.close()

        def sym(t):
            ti = tarfile.TarInfo("ibucov-f-run2/stage/link"); ti.type = tarfile.SYMTYPE; ti.linkname = "/etc/passwd"
            t.addfile(ti)
        g = Fixture(members=["ibucov-f-run2/stage/" + NAME, "a", "b", "c"], extra=sym)
        try:
            self.assertFail(g.run(), 1, "regular")
            self.assertFalse(os.path.lexists(g.final))
        finally:
            g.close()

    def test_member_missing_or_duplicate(self):
        g = Fixture(members=["a", "b", "c", "d", "e"])
        try:
            self.assertFail(g.run(), 1, "expected one regular file")
        finally:
            g.close()
        n = "ibucov-f-run2/stage/" + NAME
        g = Fixture(members=[n, n, "c", "d", "e"])
        try:
            self.assertFail(g.run(), 1, "expected one regular file")
        finally:
            g.close()

    def test_member_digest_and_size(self):
        t = json.loads(json.dumps(self.f.table))
        t["member"]["sha256"] = "1" * 64
        self.assertFail(self.f.run(table=t), 1, "expected")
        self.assertFalse(os.path.lexists(self.f.final))
        self.assertEqual(os.listdir(self.f.S + "/.partial"), [])           # its own partial is unlinked
        t = json.loads(json.dumps(self.f.table))
        t["member"]["size"] += 1
        self.assertFail(self.f.run(table=t), 1, "expected one regular file")

    def test_hsi_fails_or_short(self):
        self.f.write_hsi(rc=72)
        self.assertFail(self.f.run(), 1, "hsi get")
        g = Fixture()
        try:
            g.write_hsi(trunc=True)
            self.assertFail(g.run(), 1, "the archiving record says")
        finally:
            g.close()

    def test_no_hsi(self):
        os.chmod(self.f.d + "/bin/hsi", 0o644)
        self.assertFail(self.f.run(), 9, "is not executable")
        self.assertFalse(os.path.lexists(self.f.S + "/inputs-flux"))

    def test_existing_final_differs(self):
        os.makedirs(self.f.S + "/inputs-flux", mode=0o750)
        open(self.f.final, "wb").write(b"x" * len(self.f.data))
        self.assertFail(self.f.run(), 1, "exists and is not the table's file")

    def test_extra_name_in_inputs_flux(self):
        os.makedirs(self.f.S + "/inputs-flux", mode=0o750)
        open(self.f.S + "/inputs-flux/other", "w").write("o")
        self.assertFail(self.f.run(), 1, "not exactly")

    def test_receipt_refuses_nlink_2(self):
        self.assertEqual(self.f.run().returncode, 0)
        os.link(self.f.final, self.f.d + "/second-name")
        self.assertFail(self.f.run(), 1, "nlink 2")

    def test_receipt_refuses_change_during_read(self):
        # a fresh run first reads the FINAL name in measure() (place() re-reads the partial name): an mtime change
        # during that read is refused
        r = self.f.run(spec={"grow_on_read": NAME})
        self.assertFail(r, 1, "changed while it was measured")
        self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("RECEIPT")], [])

    def test_dest_must_be_inputs_flux(self):
        for dest in (TS + "/inputs/" + NAME, TS + "/inputs-flux/other.root", "/elsewhere/" + NAME):
            t = json.loads(json.dumps(self.f.table))
            t["member"]["dest"] = dest
            r = self.f.run(table=t)
            self.assertEqual(r.returncode, 9, (dest, r.stdout))
            self.assertFalse(os.path.lexists(self.f.S + "/inputs-flux"))
            self.assertEqual(self.f.snapshot(self.f.S + "/inputs"), self.f.inputs_before)

    def test_namespace_refused(self):
        src = T.sub_const(open(D).read(), S=repr(self.f.root + "/elsewhere-20261208"),
                          ROOTS=repr((self.f.root, self.f.root)), HSI=repr(self.f.d + "/bin/hsi"), HOOK="None")
        p = self.f.d + "/ns.py"
        open(p, "w").write(T.sub_table(src, "TABLE", self.f.table))
        open(self.f.d + "/runner.py", "w").write(T.RUNNER)
        r = subprocess.run([sys.executable, "-B", self.f.d + "/runner.py", p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 9, r.stdout)
        self.assertIn("namespace", T.last(r))

    def test_partial_swapped_before_link(self):
        hook = "lambda w, p: (os.unlink(p), open(p, 'wb').write(b'flux universes ' * 400)) if w == 'before-link' else None"
        r = self.f.run(hook=hook)
        self.assertFail(r, 1, "no longer the inode")
        self.assertFalse(os.path.lexists(self.f.final))

    def test_tape_part_exists(self):
        hook = "lambda w, p: open(p, 'w').write('old') if w == 'before-hsi' else None"
        self.assertFail(self.f.run(hook=hook), 1, "exists (a human looks)")
        self.assertFalse(os.path.exists(self.f.hsilog))


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="ensfluxl-"))
        self.pkg = self.d + "/pkg"
        os.makedirs(self.pkg)
        shutil.copy(D, self.pkg)
        os.makedirs(self.d + "/bin")
        self.lock = self.d + "/window.lock"
        open(self.lock, "w").write("token=ACK-COV2D-T1\n")
        src = T.sub_bash(open(L).read(), SSH=self.d + "/bin/ssh", PMSET=self.d + "/bin/pmset", LOCK=self.lock,
                         CERT=self.d + "/cert.pub", OUTROOT=self.d + "/out", CAFF='""', SNAPROOT=self.d + "/priv/snap",
                         STAT=self.d + "/bin/stat")
        os.makedirs(self.d + "/priv", mode=0o700)
        self.snap = self.d + "/priv/snap"
        self.fake("stat", 'for a; do last="$a"; done\n[ -n "${T_FOREIGN:-}" ] && [ "$last" = "$T_FOREIGN" ] && '
                          '{ /usr/bin/stat "$@" | sed "s/^[0-9]*/4242/"; exit; }\nexec /usr/bin/stat "$@"')
        self.L = self.pkg + "/" + os.path.basename(L)
        open(self.L, "w").write(src)
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+%sS +%%Y-%%m-%%dT%%H:%%M:%%S)"'
                  % "${T_CERT:-20000}")
        self.fake("ssh", 'printf "%s\\n" "$*" >> ' + self.d + '/ssh.log\nn=$(wc -l < ' + self.d +
                  '/ssh.log | tr -d " ")\ncat > ' + self.d + '/stdin-$n\neval "rc=\\${T_RC$n:-0}"\nexit $rc')
        self.sha = sha(open(self.L, "rb").read())

    def tearDown(self):
        shutil.rmtree(self.d)

    def fake(self, name, body):
        T.Launcher.fake(self, name, body)

    def go(self, *args, **env):
        return T.Launcher.go(self, *args, **env)

    def test_gates(self):
        self.assertEqual(self.go("0" * 64, "ACK-COV2D-T1").returncode, 3)
        self.assertEqual(self.go("abc", "ACK-COV2D-T1").returncode, 2)
        self.assertEqual(self.go(self.sha, "nope").returncode, 2)
        self.assertEqual(self.go(self.sha).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--other").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2").returncode, 3)
        r = self.go(self.sha, "ACK-COV2D-T1", T_CERT="2300")
        self.assertEqual(r.returncode, 4, r.stdout)
        r = self.go(self.sha, "ACK-COV2D-T1", T_CERT="3000")     # over the first gate and the step's 1800 + 300
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        shutil.rmtree(self.d + "/out"); os.unlink(self.d + "/ssh.log")
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only", T_CERT="2500")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.d + "/out"))
        self.assertFalse(os.path.exists(self.d + "/ssh.log"))
        open(self.pkg + "/stage_flux_addendum_login.py", "a").write("\n")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3)

    def test_lock_and_battery(self):
        self.fake("pmset", "echo \"Now drawing from 'Battery Power'\"")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1").returncode, 3)
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        os.unlink(self.lock)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "--check-only").returncode, 3)
        self.assertFalse(os.path.exists(self.d + "/ssh.log"))

    def test_one_connect_exact_command_and_options(self):
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = open(self.d + "/ssh.log").read().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 1500 nice -n 19 /global/homes/j/josephrb/"
                                        ".conda/envs/root_6_28/bin/python3 -I -B -S -"), log[0])
        self.assertTrue(log[0].startswith("-F /dev/null "), log[0])
        for o in ("-o ProxyJump=none", "-o ProxyCommand=none", "-o ForwardAgent=no", "-o StdinNull=no",
                  "-o SessionType=default", "-o User=josephrb", "-o IdentityFile=/Users/josephbailey/.ssh/nersc",
                  "-o CertificateFile=%s/cert.pub" % self.d, "-o IdentitiesOnly=yes", "-o ControlPath=none",
                  "-o BatchMode=yes"):
            self.assertIn(o + " ", log[0])
        self.assertNotIn("dtn01", log[0])
        out = [os.path.join(self.d, "out", x) for x in os.listdir(self.d + "/out")]
        self.assertEqual(len(out), 1)
        self.assertTrue(os.path.basename(out[0]).startswith("flux-addendum-run-"))
        for x in ("d-rc.txt", "remote-commands.txt", "script-sha256.txt", "window.txt", "launcher-sha256.txt", "utc.txt"):
            self.assertTrue(os.path.exists(out[0] + "/" + x), x)
        self.assertEqual(open(out[0] + "/remote-commands.txt").read().count("\n"), 1)

    def test_sends_the_hashed_snapshot(self):
        orig = open(self.pkg + "/stage_flux_addendum_login.py", "rb").read()
        self.fake("pmset", 'echo "# changed after the hash" >> %s/stage_flux_addendum_login.py\n'
                  'echo "Now drawing from \'AC Power\'"' % self.pkg)
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(open(self.d + "/stdin-1", "rb").read(), orig)
        self.assertNotEqual(open(self.pkg + "/stage_flux_addendum_login.py", "rb").read(), orig)
        self.assertEqual(os.listdir(self.snap), [])

    def test_step_failure_propagates(self):
        r = self.go(self.sha, "ACK-COV2D-T1", T_RC1="7")
        self.assertEqual(r.returncode, 7)
        out = [os.path.join(self.d, "out", x) for x in os.listdir(self.d + "/out")][0]
        self.assertEqual(open(out + "/d-rc.txt").read().strip(), "7")

    def test_snapshot_parent_checked(self):
        os.chmod(self.d + "/priv", 0o777)
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("REFUSED: %s/priv is not a plain directory" % self.d, r.stdout)
        os.chmod(self.d + "/priv", 0o700)
        r = self.go(self.sha, "ACK-COV2D-T1", "--check-only", T_FOREIGN=self.d + "/priv")
        self.assertEqual(r.returncode, 3, r.stdout)


if __name__ == "__main__":
    unittest.main()
