"""Tests of the ENSEMBLE staging tape removal (local; no NERSC). Run: python3 -B test_tape_removal.py [-v]

Static: the table regenerates equal from the committed records; its digests, sizes and part names are the records';
the script's TABLE block equals it; the carried code is byte-identical to the merged connect B (stage_tape_login.py
b7d47cb8: lines 26-101, and run() with only its tag), and carryover-b7d47cb8.txt is the whole-file diff;
launcher-diff-f6efe2cc.txt is the launcher's diff from the flux addendum's merged launcher; the launcher pins the
script's sha; no protected, CFS or HPSS path in the code; the only listing is of $S/.tape, the only unlink is
guarded_unlink's, and nothing renames, removes a directory, opens a tar or runs a program.
Run cases use the merged harness (test_ensemble_stage.py's RUNNER: macOS has no O_NOATIME, so it is set to 0) on a
fixture $S whose .tape holds the 5 tars, each with its part name on the same inode, as connects B and D leave it;
the launcher runs with fake ssh, pmset, ssh-keygen and stat.
"""
import difflib, hashlib, json, os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, PKG)
import test_ensemble_stage as T           # the merged harness: RUNNER and the substitution helpers only

REPO = T.REPO
E = os.path.join(HERE, "remove_tape_login.py")
L = os.path.join(HERE, "connect_ensemble_tape_removal.sh")
TABLE = json.load(open(os.path.join(HERE, "tables", "tape-table.json")))
MERGED_B = "f91d85bec105a3a46c1b12be54d819f7a6e52fa6"   # the merge whose launcher ran the staging (GO ...-f91d85be)
MERGED_D = "75cd07c3a2394060338b1e9f77283ff93105b1cf"   # the merge of #1869 (the flux addendum)
REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
SB_SHA = "b7d47cb8378147cca5b9dd2869524811dced45e0d66a0bc63de677ae4805e2aa"
LD_SHA = "f6efe2cc892c0783733fb9b8f8661eb5ef8a761d4acd6ac0c32348ea4becfc56"
PROT = "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
TS = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
PART5 = "cov2d-stage5-20261207.tar.part.saul01.4242"      # the fixture's stage-5 part name until D's fills the table
sha = T.sha


def at(commit, name, want):
    b = subprocess.run(["git", "-C", REPO, "show", commit + ":" + REL + name], capture_output=True, check=True).stdout
    assert sha(b) == want, (name, sha(b))
    return b.decode()


def seg(text, a, b):
    return "\n".join(text.split("\n")[a - 1:b]) + "\n"


def carry_diff():
    old = at(MERGED_B, "stage_tape_login.py", SB_SHA)
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), open(E).read().splitlines(keepends=True),
                                        "stage_tape_login.py@%s (b7d47cb8)" % MERGED_B[:8],
                                        "tape-removal-20261208/remove_tape_login.py", n=0))


def launcher_diff():
    old = at(MERGED_D, "flux-addendum-20261208/connect_ensemble_flux_addendum.sh", LD_SHA)
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), open(L).read().splitlines(keepends=True),
                                        "connect_ensemble_flux_addendum.sh@%s (f6efe2cc)" % MERGED_D[:8],
                                        "tape-removal-20261208/connect_ensemble_tape_removal.sh", n=0))


def code_of(path):
    """the source with its docstring and its embedded TABLE removed"""
    src = open(path).read()
    if src.startswith('"""'):
        src = src.split('"""', 2)[2]
    return re.sub(r"^TABLE = json\.loads\(r'''.*'''\)$", "", src, flags=re.M)


class Static(unittest.TestCase):
    def test_table_regenerates(self):
        cmd = [sys.executable, "-I", os.path.join(HERE, "make_tape_table.py"), "--repo", REPO, "--check"]
        if TABLE["d_out"]:
            cmd += ["--d-out", TABLE["d_out"]]
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_table_values(self):
        # cov2d's message of 2026-12-08 (from the member records) and B's run record agree with the table
        got = {t["key"]: (t["name"], t["size"], t["algo"], t["digest"]) for t in TABLE["tars"]}
        self.assertEqual(got, {
            "b": ("cov2d-protected-20261206.tar", 153600, "sha256",
                  "2df419ff9c781b713f152186df48c5b828dbb4bcc10ab7ae0d82cbd9e71d1ff6"),
            "bprime": ("cov2d-protected-stream-20261206.tar", 4785049600, "sha256",
                       "65baa6a1ca09991f0dde14243cafebbd086bf9905dbd79b008da7c42609e61d2"),
            "shared": ("shared_inputs.tar", 1564460032, "md5", "678b4c4300169eefa5940e368d1f23dc"),
            "f0b": ("f0b.tar", 1590736896, "md5", "c95d3c2b87639ca09009b628ed396056"),
            "stage5": ("cov2d-stage5-20261207.tar", 264284160, "sha256",
                       "08986cca1b8affbd6a5a9013390809fd0ca7d40f92b7a6a5b614d02482faef37")})
        for t in TABLE["tars"][:4]:
            self.assertEqual(t["part"], t["name"] + ".part.login01.1735054")
        self.assertEqual(TABLE["dir"], TS + "/.tape")
        self.assertEqual([t["key"] for t in TABLE["tars"]], ["b", "bprime", "shared", "f0b", "stage5"])
        if TABLE["d_out"] is None:
            self.assertIsNone(TABLE["tars"][4]["part"])
            self.assertEqual(len(TABLE["names"]), 9)
        else:
            self.assertRegex(TABLE["tars"][4]["part"], r"^cov2d-stage5-20261207\.tar\.part\.[A-Za-z0-9-]+\.[0-9]+$")
            self.assertEqual(len(TABLE["names"]), 10)

    def test_embedded_table(self):
        m = re.search(r"^TABLE = json\.loads\(r'''(.*)'''\)$", open(E).read(), re.M)
        self.assertEqual(json.loads(m.group(1)), TABLE)

    def test_carried_code(self):
        sb, src = at(MERGED_B, "stage_tape_login.py", SB_SHA), open(E).read()
        self.assertIn(seg(sb, 26, 101), src)
        self.assertTrue(seg(sb, 26, 26).startswith("import base64"))
        self.assertTrue(seg(sb, 87, 87).startswith("def own_dir(p):"))
        self.assertTrue(seg(sb, 102, 102).startswith("def rehash("))
        run = seg(sb, 277, 300)
        self.assertEqual(run.count('print("ENS-STAGE-B '), 1)
        self.assertTrue(src.endswith(run.replace('print("ENS-STAGE-B ', 'print("ENS-STAGE-E ').rstrip("\n") + "\n"))

    def test_carryover_record(self):
        rec = open(os.path.join(HERE, "carryover-b7d47cb8.txt")).read()
        self.assertTrue(rec.endswith(carry_diff()), "carryover-b7d47cb8.txt does not end with the computed diff")
        old = at(MERGED_B, "stage_tape_login.py", SB_SHA).split("\n")
        for h in re.finditer(r"^@@ -(\d+)(?:,(\d+))? ", carry_diff(), re.M):
            a, n = int(h.group(1)), int(h.group(2) if h.group(2) is not None else 1)
            for k in range(a, a + n):
                self.assertTrue(k <= 25 or 102 <= k <= 276 or k == 294, (k, old[k - 1][:60]))

    def test_launcher_diff_record(self):
        rec = open(os.path.join(HERE, "launcher-diff-f6efe2cc.txt")).read()
        self.assertTrue(rec.endswith(launcher_diff()), "launcher-diff-f6efe2cc.txt does not end with the computed diff")
        d = launcher_diff()
        for g in ('[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]', '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]]',
                  'bad=$(safe_dir "${SNAPROOT%/*}")', 'case "$batt" in "Now drawing from \'AC Power\'"*)',
                  '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"', "-o ProxyJump=none -o ProxyCommand=none",
                  'snapcheck() {', 'certleft() {', 'set -o noclobber', '[ "$left" -ge 2400 ]',
                  'if [ "$lft" -lt $(( wall + 300 )) ]; then'):
            self.assertIn(g, open(L).read(), g)
            self.assertNotIn("\n-" + g, d, g)

    def test_launcher_pin(self):
        m = re.search(r"^SE_SHA=([0-9a-f]{64})$", open(L).read(), re.M)
        self.assertTrue(m)
        self.assertEqual(m.group(1), sha(open(E, "rb").read()))

    def test_no_protected_cfs_or_hpss_path(self):
        raw = open(PROT, "rb").read()
        self.assertEqual(hashlib.sha256(raw).hexdigest()[:8], "9de02274")
        norm = lambda p: "/pscratch" + p[len("/global/pscratch"):] if p.startswith("/global/pscratch/") else p
        prot = [norm(l.strip().rstrip("/")) for l in raw.decode().splitlines() if l.strip()]
        self.assertEqual(len(prot), 36)
        for path in (E, L):
            code = code_of(path)
            for bad in ("/global/cfs", "/home/j/josephrb"):
                self.assertNotIn(bad, code, (path, bad))
            for q in prot:
                self.assertNotIn(q, code, (path, q))
        rel = lambda a, b: a == b or a.startswith(b + "/") or b.startswith(a + "/")
        paths = [TS, TS + "/.tape"] + [TS + "/.tape/" + n for n in TABLE["names"]]
        self.assertEqual([(a, q) for a in paths for q in prot if rel(norm(a), q)], [])
        self.assertTrue(any(rel(prot[2] + "/x", q) for q in prot))          # the check itself fires

    def test_fence_paths_current(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "make_fence_paths.py")], capture_output=True,
                           text=True, check=True)
        self.assertEqual(open(os.path.join(HERE, "fence-paths.txt")).read(), r.stdout)
        self.assertIn("#   E saul.nersc.gov exec timeout -k 10 1500 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 ",
                      r.stdout)
        rows = [l.split(" ", 4) for l in r.stdout.splitlines() if l.startswith("E saul ")]
        self.assertEqual(sum(op == "UNLINK" for _, _, op, _, _ in rows), 10)
        self.assertEqual([p for _, _, op, p, _ in rows if op == "LIST"], [TS + "/.tape"])
        for _, _, op, p, _ in rows:
            if op in ("UNLINK", "LIST"):
                self.assertTrue(p == TS + "/.tape" or p.startswith(TS + "/.tape/"), p)
        self.assertNotIn("/global/cfs", r.stdout)
        self.assertNotIn("dtn01", r.stdout)

    def test_only_these_effects(self):
        code = code_of(E)
        self.assertEqual(re.findall(r"os\.listdir\([^)]*\)", code), ["os.listdir(tape)"] * 3)
        self.assertEqual(code.count("os.unlink("), 1)                     # guarded_unlink's, carried
        self.assertIn("    os.unlink(path)\n    return True\n", code)
        for bad in ("os.walk(", "glob.", "import glob", "os.scandir(", "os.rename(", "os.replace(", "shutil.",
                    "os.remove(", "os.rmdir(", "os.removedirs(", "rmtree", "tarfile.open(", "subprocess.run(",
                    "subprocess.Popen(", "os.system(", "hsi -q", "os.chmod(", "os.link(", "os.symlink(", "O_WRONLY",
                    "O_CREAT", '"w")', '"wb")', "rm -r"):
            self.assertNotIn(bad, code.split("# --- TABLE", 1)[1], bad)   # nothing after the carried helpers
        self.assertNotIn("HSI", code.split("# --- TABLE", 1)[1])
        self.assertIn('RCMD_E="exec timeout -k 10 1500 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"',
                      open(L).read())


class Fixture:
    """ROOT/pscratch/sd/j/josephrb/ensemble-stage-20261208 as connects B and D leave it: .tape holding the 5 tars,
    each with hsi's part name on the same inode, and inputs/ (which must stay untouched)"""

    def __init__(self, skip_link=None):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="enstape-"))
        self.root = self.d + "/pscratch/sd/j/josephrb"
        self.S = self.root + "/ensemble-stage-20261208"
        self.tape = self.S + "/.tape"
        for p in (self.tape, self.S + "/inputs", self.S + "/.partial"):
            os.makedirs(p, mode=0o750)
        open(self.S + "/inputs/of_inputs_5d.npz", "wb").write(b"inputs")
        self.table = json.loads(json.dumps(TABLE))
        if self.table["tars"][4]["part"] is None:
            self.table["tars"][4]["part"] = PART5
        self.bytes = {}
        for t in self.table["tars"]:
            b = ("%s bytes " % t["key"]).encode() * (37 + len(t["key"]))
            self.bytes[t["key"]] = b
            open(self.tape + "/" + t["name"], "wb").write(b)
            os.chmod(self.tape + "/" + t["name"], 0o640)
            if t["key"] != skip_link:
                os.link(self.tape + "/" + t["name"], self.tape + "/" + t["part"])
            t["size"] = len(b)
            t["digest"] = hashlib.new(t["algo"], b).hexdigest()
        self.table["names"] = sorted([t["name"] for t in self.table["tars"]] + [t["part"] for t in self.table["tars"]])
        self.inputs_before = self.snapshot(self.S + "/inputs")

    @staticmethod
    def snapshot(d):
        return sorted((n, os.lstat(d + "/" + n).st_mtime_ns, os.lstat(d + "/" + n).st_ino) for n in os.listdir(d))

    def script(self, hook=None, table=None, S=None, roots=None):
        src = open(E).read()
        src = T.sub_const(src, S=repr(S or self.S), ROOTS=repr(roots or (self.root, self.d + "/global/pscratch/sd/j/josephrb")),
                          HSI=repr(self.d + "/no-hsi"), HOOK=hook or "None")
        src = T.sub_table(src, "TABLE", table or self.table)
        p = self.d + "/" + os.path.basename(E)
        open(p, "w").write(src)
        return p

    def run(self, spec=None, hook=None, table=None, **kw):
        p = self.script(hook, table, **kw)
        open(self.d + "/runner.py", "w").write(T.RUNNER)
        env = dict(os.environ, T_SPEC=json.dumps(spec or {}))
        return subprocess.run([sys.executable, "-B", self.d + "/runner.py", p], capture_output=True, text=True,
                              env=env, timeout=120)

    def names(self):
        return sorted(os.listdir(self.tape))

    def close(self):
        T.Fixture.close(self)


class StepE(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.close()

    def assertFail(self, r, rc, text):
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertTrue(T.last(r).startswith("ENS-STAGE-E FAIL"), T.last(r))
        self.assertIn(text, T.last(r))

    def assertUntouched(self, r):
        self.assertEqual(self.f.names(), self.f.table["names"], r.stdout)
        self.assertEqual(T.steps(r, "unlink"), [])

    def test_happy(self):
        inos = {t["key"]: os.lstat(self.f.tape + "/" + t["name"]).st_ino for t in self.f.table["tars"]}
        r = self.f.run(spec={"forbid_prefix": self.f.S + "/inputs"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(T.last(r), "ENS-STAGE-E DONE tars=5 names=10 verified=5 unlinked=10 dir_kept=1")
        self.assertTrue(os.path.isdir(self.f.tape))
        self.assertEqual(os.listdir(self.f.tape), [])
        if TABLE["d_out"] is not None:          # the committed names themselves, not stand-ins
            self.assertEqual(self.f.table["names"], TABLE["names"])
        self.assertEqual(self.f.snapshot(self.f.S + "/inputs"), self.f.inputs_before)
        before = [l.split("\t") for l in r.stdout.splitlines() if l.startswith("BEFORE\t")]
        self.assertEqual([b[1] for b in before], [t["name"] for t in self.f.table["tars"]])
        for b, t in zip(before, self.f.table["tars"]):
            self.assertEqual((int(b[2]), int(b[3]), int(b[4]), b[6], b[7]),
                             (inos[t["key"]], 2, t["size"], t["algo"], t["digest"]))
        self.assertTrue(all(s["equal"] for s in T.steps(r, "before")))
        un = T.steps(r, "unlink")
        self.assertEqual([os.path.basename(u["file"]) for u in un],
                         [n for t in self.f.table["tars"] for n in (t["part"], t["name"])])
        self.assertEqual([u["nlink_before"] for u in un], [2, 1] * 5)
        self.assertEqual(T.steps(r, "listing")[-1]["names"], [])
        self.assertLess(r.stdout.index('"step": "before"'), r.stdout.index('"step": "unlink"'))

    def test_rerun_after_success_refuses(self):
        self.assertEqual(self.f.run().returncode, 0)
        self.assertFail(self.f.run(), 9, "not exactly the table's 10 names")

    def test_extra_or_missing_name(self):
        open(self.f.tape + "/other.tar", "w").write("x")
        r = self.f.run()
        self.assertFail(r, 9, "not exactly")
        self.assertEqual(len(self.f.names()), 11)
        self.assertEqual(T.steps(r, "unlink"), [])
        os.unlink(self.f.tape + "/other.tar")
        os.unlink(self.f.tape + "/" + self.f.table["tars"][1]["part"])
        r = self.f.run()
        self.assertFail(r, 9, "not exactly")
        self.assertEqual(len(self.f.names()), 9)

    def test_pair_not_one_inode(self):
        g = Fixture(skip_link="f0b")
        try:
            t = g.table["tars"][3]
            shutil.copy(g.tape + "/" + t["name"], g.tape + "/" + t["part"])       # equal bytes, another inode
            r = g.run()
            self.assertFail(r, 9, "not one regular inode of ours with nlink 2")
            self.assertEqual(g.names(), g.table["names"])
            self.assertEqual(T.steps(r, "unlink"), [])
            # two inodes that EACH have nlink 2 (a second link outside .tape): still not one inode
            os.link(g.tape + "/" + t["name"], g.d + "/outside-1")
            os.link(g.tape + "/" + t["part"], g.d + "/outside-2")
            r = g.run()
            self.assertFail(r, 9, "same False, nlink 2")
            self.assertEqual(g.names(), g.table["names"])
        finally:
            g.close()

    def test_nlink_3(self):
        os.link(self.f.tape + "/" + self.f.table["tars"][0]["name"], self.f.d + "/third-name")
        r = self.f.run()
        self.assertFail(r, 9, "are not one regular inode of ours with nlink 2")
        self.assertUntouched(r)
        self.assertEqual(T.steps(r, "before"), [])                      # refused at the pair, before any hash

    def test_symlink_part(self):
        g = Fixture(skip_link="shared")
        try:
            t = g.table["tars"][2]
            os.symlink(t["name"], g.tape + "/" + t["part"])
            r = g.run()
            self.assertFail(r, 9, "not one regular inode")
            self.assertEqual(g.names(), g.table["names"])
        finally:
            g.close()

    def test_size_mismatch(self):
        t = json.loads(json.dumps(self.f.table))
        t["tars"][2]["size"] += 1
        r = self.f.run(table=t)
        self.assertFail(r, 9, "bytes")
        self.assertUntouched(r)

    def test_digest_mismatch_each_algorithm(self):
        for k in (1, 3, 4):              # sha256 (stream), md5 (f0b), sha256 (stage5: the last, after 4 passed)
            t = json.loads(json.dumps(self.f.table))
            t["tars"][k]["digest"] = "0" * len(t["tars"][k]["digest"])
            r = self.f.run(table=t)
            self.assertFail(r, 9, "not the record's")
            self.assertUntouched(r)
            self.assertEqual(T.steps(r, "before")[-1]["equal"], False)
            self.assertEqual(len(T.steps(r, "before")), k + 1)

    def test_incomplete_table_refuses(self):
        for change in ("part", "count", "dir", "algo"):
            t = json.loads(json.dumps(self.f.table))
            if change == "part":
                t["tars"][4]["part"] = None          # the committed table before connect D's OUT
            elif change == "count":
                t["tars"] = t["tars"][:4]
            elif change == "dir":
                t["dir"] = TS + "/inputs"
            else:
                t["tars"][0]["algo"] = "sha1"
            r = self.f.run(table=t)
            self.assertFail(r, 9, "not complete")
            self.assertUntouched(r)

    def test_committed_table_refuses_until_d(self):
        if TABLE["d_out"] is not None:
            self.skipTest("the table is complete")
        r = self.f.run(table=TABLE)
        self.assertFail(r, 9, "not complete")
        self.assertUntouched(r)

    def test_table_names_must_match(self):
        for names in (lambda n: n[:-1] + ["x.tar"], lambda n: sorted(n[:-1] + [n[0]])):
            t = json.loads(json.dumps(self.f.table))
            t["names"] = names(t["names"])
            r = self.f.run(table=t)
            self.assertFail(r, 9, "distinct plain names")
            self.assertUntouched(r)
        t = json.loads(json.dumps(self.f.table))
        t["tars"][0]["part"] = "../escape.tar"
        t["names"] = sorted([x["name"] for x in t["tars"]] + [x["part"] for x in t["tars"]])
        self.assertFail(self.f.run(table=t), 9, "distinct plain names")

    def test_missing_dirs(self):
        shutil.rmtree(self.f.tape)
        r = self.f.run()
        self.assertFail(r, 9, "does not exist")
        self.assertFalse(os.path.lexists(self.f.tape))
        g = Fixture()
        try:
            shutil.rmtree(g.S)
            r = g.run()
            self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
            self.assertFalse(os.path.lexists(g.S))
        finally:
            g.close()

    def test_tape_symlink_refused(self):
        os.rename(self.f.tape, self.f.S + "/real-tape")
        os.symlink(self.f.S + "/real-tape", self.f.tape)
        r = self.f.run()
        self.assertFail(r, 9, "is not our own directory")
        self.assertEqual(len(os.listdir(self.f.S + "/real-tape")), 10)

    def test_namespace_refused(self):
        r = self.f.run(S=self.f.root + "/elsewhere-20261208", roots=(self.f.root, self.f.root))
        self.assertEqual(r.returncode, 9, r.stdout)
        self.assertIn("namespace", T.last(r))
        self.assertUntouched(r)

    def test_change_during_hash(self):
        r = self.f.run(spec={"grow_on_read": self.f.table["tars"][2]["name"]})
        self.assertFail(r, 9, "changed while it was hashed")
        self.assertUntouched(r)

    def test_name_added_after_checks(self):
        hook = "lambda w, p: open(p + '/late.tar', 'w').write('x') if w == 'after-checks' else None"
        r = self.f.run(hook=hook)
        self.assertFail(r, 9, "changed during the checks")
        self.assertEqual(T.steps(r, "unlink"), [])
        self.assertEqual(len(self.f.names()), 11)

    def test_swap_before_unlink(self):
        # the first tar's part name is replaced by another file just before its unlink: refused, the decoy stays
        p0 = self.f.tape + "/" + self.f.table["tars"][0]["part"]
        hook = ("lambda w, p: (os.unlink(p), open(p, 'w').write('decoy')) if w == 'before-unlink' and p == %r "
                "else None" % p0)
        r = self.f.run(hook=hook)
        self.assertFail(r, 9, "no longer the checked inode")
        self.assertEqual(open(p0).read(), "decoy")
        self.assertEqual(T.steps(r, "unlink"), [])

    def test_swap_mid_removal_is_rc1(self):
        # after the first tar's two names are gone, the second tar's tar name is swapped before its unlink
        t1 = self.f.table["tars"][1]
        p1 = self.f.tape + "/" + t1["name"]
        hook = ("lambda w, p: (os.unlink(p), open(p, 'w').write('decoy')) if w == 'before-unlink' and p == %r "
                "else None" % p1)
        r = self.f.run(hook=hook)
        self.assertFail(r, 1, "no longer the checked inode")
        self.assertEqual(len(T.steps(r, "unlink")), 3)                  # tar 0's two names, tar 1's part name
        self.assertEqual(open(p1).read(), "decoy")

    def test_name_appears_during_removal(self):
        # a new name is created in .tape just before the LAST unlink: the final listing is not empty, rc 1
        last = self.f.tape + "/" + self.f.table["tars"][4]["name"]
        hook = ("lambda w, p: open(%r, 'w').write('late') if w == 'before-unlink' and p == %r else None"
                % (self.f.tape + "/late.tar", last))
        r = self.f.run(hook=hook)
        self.assertFail(r, 1, "still holds ['late.tar']")
        self.assertEqual(len(T.steps(r, "unlink")), 10)
        self.assertEqual(self.f.names(), ["late.tar"])

    def test_nlink_changes_before_unlink(self):
        # an extra hard link appears on the second tar before its part unlink: its nlink is 3, refused
        t1 = self.f.table["tars"][1]
        p1 = self.f.tape + "/" + t1["part"]
        hook = ("lambda w, p: os.link(p, %r) if w == 'before-unlink' and p == %r else None"
                % (self.f.d + "/extra-link", p1))
        r = self.f.run(hook=hook)
        self.assertFail(r, 1, "no longer the checked inode with nlink 2")
        self.assertTrue(os.path.lexists(p1))


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="enstapel-"))
        self.pkg = self.d + "/pkg"
        os.makedirs(self.pkg)
        shutil.copy(E, self.pkg)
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
        open(self.pkg + "/remove_tape_login.py", "a").write("\n")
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
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 1500 env -i PATH=/usr/bin:/bin LC_ALL=C "
                                        "nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S -"),
                        log[0])
        self.assertTrue(log[0].startswith("-F /dev/null "), log[0])
        for o in ("-o ProxyJump=none", "-o ProxyCommand=none", "-o ForwardAgent=no", "-o StdinNull=no",
                  "-o SessionType=default", "-o User=josephrb", "-o IdentityFile=/Users/josephbailey/.ssh/nersc",
                  "-o CertificateFile=%s/cert.pub" % self.d, "-o IdentitiesOnly=yes", "-o ControlPath=none",
                  "-o BatchMode=yes"):
            self.assertIn(o + " ", log[0])
        self.assertNotIn("dtn01", log[0])
        out = [os.path.join(self.d, "out", x) for x in os.listdir(self.d + "/out")]
        self.assertEqual(len(out), 1)
        self.assertTrue(os.path.basename(out[0]).startswith("tape-removal-run-"))
        for x in ("e-rc.txt", "e.out", "e.err", "remote-commands.txt", "script-sha256.txt", "window.txt",
                  "launcher-sha256.txt", "utc.txt"):
            self.assertTrue(os.path.exists(out[0] + "/" + x), x)
        self.assertEqual(open(out[0] + "/remote-commands.txt").read().count("\n"), 1)
        self.assertTrue(open(out[0] + "/remote-commands.txt").read().startswith("E saul.nersc.gov exec timeout"))

    def test_sends_the_hashed_snapshot(self):
        orig = open(self.pkg + "/remove_tape_login.py", "rb").read()
        self.fake("pmset", 'echo "# changed after the hash" >> %s/remove_tape_login.py\n'
                  'echo "Now drawing from \'AC Power\'"' % self.pkg)
        r = self.go(self.sha, "ACK-COV2D-T1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(open(self.d + "/stdin-1", "rb").read(), orig)
        self.assertNotEqual(open(self.pkg + "/remove_tape_login.py", "rb").read(), orig)
        self.assertEqual(os.listdir(self.snap), [])

    def test_step_failure_propagates(self):
        r = self.go(self.sha, "ACK-COV2D-T1", T_RC1="7")
        self.assertEqual(r.returncode, 7)
        out = [os.path.join(self.d, "out", x) for x in os.listdir(self.d + "/out")][0]
        self.assertEqual(open(out + "/e-rc.txt").read().strip(), "7")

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
