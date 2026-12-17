"""Tests for stage_periods_login.py, meta_ls.sh's receipt assembly and period_stage_connect.sh (cov2d, period stage).
Fixtures in a private temp tree; only the constants block and the TABLE (+ TOTAL/TAR_BYTES/TAR_MD5/the DONE bytes) are
rewritten. macOS has no O_NOATIME: the runner sets os.O_NOATIME = 0. hsi is a fake that copies a fixture tar and logs
its argv, env and stdin. Usage: python3 -I test_stage_periods.py   (T_BASE = a private temp base)"""
import hashlib, io, json, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.environ.get("T_SCRIPT") or os.path.join(HERE, "stage_periods_login.py")
# The carried code's reference, tracked in the repo (the sibling ../fs4-stage-nullsF/ copy existed only in a removed
# worktree). Its sha256 is the fence's pin (fence_period.py NULLSF_SHA, 46583f54).
NULLSF = os.path.join(HERE, "../../fix-study-20261209/step4/t0-run/stage-nullsF-20261210/stage_nullsF_login.py")
NULLSF_SHA = "46583f5417c98931f355409c484133723177277d4fc59242e01d940433295258"
DRIVER = os.path.join(HERE, "period_stage_connect.sh")
SRC_TEXT = open(SCRIPT).read()
MEMBER = "pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b-_j-.npz"

RUNNER = r'''
import os, sys
if not hasattr(os, "O_NOATIME"):
    os.O_NOATIME = 0
mode = os.environ.get("T_ATIME")
if mode:
    _read, n = os.read, [0]
    import stat as _st
    def read(fd, k):
        if _st.S_ISREG(os.fstat(fd).st_mode):   # regular files only (hsi's pipes are read too)
            n[0] += 1
        if n[0] == 1 and _st.S_ISREG(os.fstat(fd).st_mode):
            p = os.environ["T_ATIME"]; s = os.stat(p)
            os.utime(p, ns=(s.st_atime_ns + 5 * 10**9, s.st_mtime_ns))
        return _read(fd, k)
    os.read = read
src = open(sys.argv[1]).read(); sys.argv = [sys.argv[1]]
exec(compile(src, "stage_periods_login.py", "exec"), {"__name__": "__main__"})
'''
FAKE_HSI = r'''#!/bin/bash
T_LOG=@LOG@; T_TAR=@TAR@   # the script runs hsi under a fixed env: the fake's config is baked in
printf '%s\n' "$@" > "$T_LOG.argv"; env > "$T_LOG.env"; if [ -t 0 ]; then echo tty; else cat > "$T_LOG.stdin"; fi
[ -f "$T_LOG.rc" ] && exit "$(cat "$T_LOG.rc")"
spec=$2; local=${spec#get }; local=${local%% : *}; remote=${spec##* : }
[ "$remote" = "/home/j/josephrb/mnv-at-risk-20261111/cpl.tar" ] || exit 64
cp "$T_TAR" "$local"
'''


def block(src, a, b):
    i = src.index(a); return src[i:src.index(b, i)]


class Tree(unittest.TestCase):
    def test_only_the_driver_class_is_skipped_off_macos(self):
        """TEST-FIX-20261214: the module-level guard (run at import too, so it holds even if this class is skipped)"""
        _skip_guard()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE"))
        self.d = os.path.realpath(self.tmp.name)
        self.root = self.d + "/pscratch/sd/j/josephrb"
        self.src = self.root + "/fd-ct-5b-20261030/dumps"
        os.makedirs(self.src); os.makedirs(self.root + "/ensemble-stage-20261208")
        self.D = self.root + "/ensemble-stage-20261208/inputs-periods"
        self.S = self.root + "/period-stage-20261210"
        self.rows = []
        for n, k in (("lat_ALL.npz", 300001), ("lat_ALL_bkg.npz", 20011)):
            b = os.urandom(k); p = self.src + "/" + n
            open(p, "wb").write(b)
            s = os.stat(p); os.utime(p, ns=(s.st_mtime_ns + 3600 * 10**9, s.st_mtime_ns))
            self.rows.append([n, k, hashlib.sha256(b).hexdigest()])
        self.mb = os.urandom(9555)
        self.rows.append(["5b_ALL_b-_j-.npz", len(self.mb), hashlib.sha256(self.mb).hexdigest()])
        self.tar = self.d + "/cpl.tar"
        self.make_tar(self.mb)
        self.hsi = self.d + "/hsi"
        open(self.hsi, "w").write(FAKE_HSI.replace("@LOG@", self.d + "/hsi").replace("@TAR@", self.tar)); os.chmod(self.hsi, 0o755)
        open(self.d + "/runner.py", "w").write(RUNNER)

    def make_tar(self, member_bytes, name=MEMBER):
        with tarfile.open(self.tar, "w") as tf:
            x = tarfile.TarInfo("pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/other.npz"); x.size = 5
            tf.addfile(x, io.BytesIO(b"other"))
            i = tarfile.TarInfo(name); i.size = len(member_bytes); tf.addfile(i, io.BytesIO(member_bytes))
        b = open(self.tar, "rb").read()
        self.tar_bytes, self.tar_md5 = len(b), hashlib.md5(b).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def prog(self, S=None, py=None, rows=None, hook=None, tar_md5=None):
        t = SRC_TEXT
        blk = block(t, "# --- environment-bound constants", "# --- end of the block"); new = blk
        for k, v in (("S", repr(S or self.S)), ("ROOTS", repr((self.root,))), ("D", repr(self.D)), ("SRC", repr(self.src)),
                     ("HSI", repr(self.hsi)), ("PY_WANT", repr(py or tuple(sys.version_info[:3]))), ("HOOK", hook or "None")):
            new, k_n = re.subn(r"(?m)^%s = .*$" % k, lambda m: "%s = %s" % (k, v), new, count=1)
            self.assertEqual(k_n, 1, k)
        t = t.replace(blk, new)
        tb = block(t, "FILES = [", "MEMBER = ")
        rows = self.rows if rows is None else rows
        t = t.replace(tb, "FILES = %s\n" % json.dumps(rows))
        tot = sum(r[1] for r in rows)
        for a, b in (("TOTAL = 1576901832", "TOTAL = %d" % tot),
                     ('TAR_BYTES, TAR_MD5 = 3934720, "51e7492bd4631add73e330c51238ffec"', 'TAR_BYTES, TAR_MD5 = %d, "%s"' % (self.tar_bytes, tar_md5 or self.tar_md5))):
            self.assertEqual(t.count(a), 1, a); t = t.replace(a, b)
        p = self.d + "/s.py"; open(p, "w").write(t); return p

    def run_it(self, env=None, **k):
        p = self.prog(**k)
        e = dict(os.environ, T_TAR=self.tar, T_LOG=self.d + "/hsi"); e.update(env or {})
        r = subprocess.run([sys.executable, "-B", self.d + "/runner.py", p], capture_output=True, text=True, env=e,
                           input="LEFTOVER-STDIN\n")   # hsi must not inherit the session's stdin
        return r.returncode, r.stdout.splitlines(), r.stderr

    def atimes(self):
        return [os.stat(self.src + "/" + r[0]).st_atime_ns for r in self.rows[:2]]

    def test_happy(self):
        a0 = self.atimes()
        rc, out, err = self.run_it()
        self.assertEqual(rc, 0, out[-3:] + [err])
        self.assertEqual(out[-1], "PERIOD-STAGE DONE files=3 bytes=%d" % sum(r[1] for r in self.rows))
        self.assertEqual(sorted(os.listdir(self.D)), sorted(r[0] for r in self.rows))
        rec = [l.split("\t") for l in out if l.startswith("RECEIPT\t")]
        self.assertEqual(len(rec), 3)
        for (tag, p, size, mt, sha), (n, k, want) in zip(rec, self.rows):
            s = os.stat(self.D + "/" + n)
            self.assertEqual((p, int(size), int(mt), sha), (self.D + "/" + n, k, s.st_mtime_ns, want))
            self.assertEqual(hashlib.sha256(open(p, "rb").read()).hexdigest(), want)
            self.assertEqual(stat.S_IMODE(s.st_mode), 0o444)
            self.assertEqual(s.st_nlink, 1)
        self.assertEqual(self.atimes(), a0)
        left = os.listdir(self.S + "/.partial")
        self.assertEqual(len(left), 1); self.assertTrue(left[0].startswith("cpl.tar."))
        self.assertEqual(open(self.d + "/hsi.argv").read().splitlines(),
                         ["-q", "get %s/.partial/%s : /home/j/josephrb/mnv-at-risk-20261111/cpl.tar" % (self.S, left[0])])
        env = dict(l.split("=", 1) for l in open(self.d + "/hsi.env").read().splitlines() if "=" in l)
        self.assertIn("HOME", env); self.assertEqual(open(self.d + "/hsi.stdin").read(), "")

    def test_dest_exists_stops_before_writing(self):
        os.mkdir(self.D)
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 9, out[-1]); self.assertIn("never reused", out[-1])
        self.assertFalse(os.path.exists(self.S)); self.assertEqual(os.listdir(self.D), [])

    def test_wrong_python(self):
        rc, out, _ = self.run_it(py=(3, 6, 15) if sys.version_info[:3] != (3, 6, 15) else (3, 6, 14))
        self.assertEqual(rc, 9); self.assertFalse(os.path.exists(self.S))

    def test_bad_namespace(self):
        rc, out, _ = self.run_it(S=self.root + "/fs4-stage-20261210")
        self.assertEqual(rc, 9); self.assertIn("namespace", out[-1])

    def test_missing_parent(self):
        shutil.rmtree(self.root + "/ensemble-stage-20261208")
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 9); self.assertFalse(os.path.exists(self.S))

    def test_source_size_off(self):
        rows = [list(r) for r in self.rows]; rows[1][1] += 1
        rc, out, _ = self.run_it(rows=rows)
        self.assertEqual(rc, 9); self.assertFalse(os.path.exists(self.S))

    def test_source_sha_off_no_dest(self):
        rows = [list(r) for r in self.rows]; rows[0][2] = "0" * 64
        rc, out, err = self.run_it(rows=rows)
        self.assertEqual(rc, 1); self.assertFalse(os.path.exists(self.D)); self.assertIn("REFUSED", err)
        self.assertEqual([x for x in os.listdir(self.S + "/.partial") if x.startswith("lat_")], [])

    def test_tar_md5_off(self):
        rc, out, _ = self.run_it(tar_md5="0" * 32)
        self.assertEqual(rc, 1); self.assertIn("md5", out[-1]); self.assertFalse(os.path.exists(self.D))

    def test_member_sha_off(self):
        self.make_tar(os.urandom(len(self.mb)))
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 1); self.assertIn("tar member sha256", out[-1]); self.assertFalse(os.path.exists(self.D))
        self.assertEqual([x for x in os.listdir(self.S + "/.partial") if x.startswith("5b_")], [])

    def test_member_missing(self):
        self.make_tar(self.mb, name="pscratch/x/5b_ALL_b-_j-.npz")
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 1); self.assertFalse(os.path.exists(self.D))

    def test_hsi_fails(self):
        open(self.d + "/hsi.rc", "w").write("71\n")
        rc, out, _ = self.run_it()
        self.assertEqual(rc, 1); self.assertIn("hsi get rc 71", out[-1]); self.assertFalse(os.path.exists(self.D))
        self.assertEqual([x for x in os.listdir(self.S + "/.partial") if x.startswith("lat_")], [])   # tape first

    def test_atime_moved(self):
        rc, out, err = self.run_it(env={"T_ATIME": self.src + "/lat_ALL.npz"})
        self.assertEqual(rc, 1); self.assertIn("atime moved", err); self.assertFalse(os.path.exists(self.D))

    def test_partial_swapped_before_link(self):
        hook = ("lambda w, p: (open(p + '.new', 'wb').write(open(p, 'rb').read()), os.rename(p + '.new', p)) "
                "if w == 'before-link' and p.endswith('_bkg.npz.' + TAG) else None")
        rc, out, _ = self.run_it(hook=hook)
        self.assertEqual(rc, 1); self.assertIn("no longer the inode", out[-1])
        self.assertNotIn("lat_ALL_bkg.npz", os.listdir(self.D))

    def test_partial_modified_in_place_after_verify(self):
        hook = "lambda w, p: (os.chmod(p, 0o644), open(p, 'ab').write(b'x')) if w == 'before-link' and p.endswith('_bkg.npz.' + TAG) else None"
        rc, out, _ = self.run_it(hook=hook)
        self.assertEqual(rc, 1); self.assertIn("in the receipt", out[-1])
        self.assertFalse(any(l.startswith("RECEIPT\t") and "_bkg" in l for l in out))

    # The hook flips the partial's first byte (x ^ 0xFF), so the bytes always change. Until 2026-12-17 it wrote b'Z',
    # which changed nothing when the random member began with 'Z' (1 run in 256): the stage then verified, made D and
    # refused only at the receipt (mode 644), whose message also says "re-hashes" (hosted run 50025251422, #2262).
    CORRUPT = ("lambda w, p: (os.chmod(p, 0o644), open(p, 'r+b').write(bytes(x ^ 0xFF for x in open(p, 'rb').read(1)))) "
               "if w == 'before-verify' and '5b_ALL' in p else None")

    def corrupted_before_verify(self):
        rc, out, _ = self.run_it(hook=self.CORRUPT)
        self.assertEqual(rc, 1); self.assertIn("the partial re-hashes", out[-1]); self.assertFalse(os.path.exists(self.D))

    def test_partial_corrupted_before_verify(self):
        self.corrupted_before_verify()

    def test_partial_corrupted_before_verify_when_the_member_begins_with_z(self):
        """TEST-FIX-20261217: the member whose first byte the old hook's b'Z' did not change"""
        self.mb = b"Z" + self.mb[1:]
        self.rows[2] = ["5b_ALL_b-_j-.npz", len(self.mb), hashlib.sha256(self.mb).hexdigest()]
        self.make_tar(self.mb)
        self.corrupted_before_verify()

    def test_extra_name_in_dest(self):
        hook = "lambda w, p: open(D + '/stray', 'w').close() if w == 'before-unlink' and '5b_ALL' in p else None"
        rc, out, _ = self.run_it(hook=hook)
        self.assertEqual(rc, 1); self.assertIn("not the 3", out[-1])

    def test_rerun_refuses(self):
        rc, out, _ = self.run_it(); self.assertEqual(rc, 0)
        rc, out, _ = self.run_it(); self.assertEqual(rc, 9); self.assertIn("never reused", out[-1])

    def test_carried_code_identical(self):
        raw = open(NULLSF, "rb").read()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), NULLSF_SHA, "the reference is not the fenced 46583f54")
        a, b = raw.decode(), SRC_TEXT
        for x, y in (("class Stop", "def ns_check"), ("def own_dir", "# --- TABLE")):
            self.assertEqual(block(a, x, y), block(b, x, y), x)
        ra, rb = a[a.index("def run():"):], b[b.index("def run():"):]
        self.assertEqual(ra.replace("FS4-STAGE-NULLSF", "PERIOD-STAGE"), rb)

    def test_spec_table(self):
        t = SRC_TEXT
        for n, k, sha in (("lat_ALL.npz", 1548311762, "6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f"),
                          ("lat_ALL_bkg.npz", 28494515, "a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef"),
                          ("5b_ALL_b-_j-.npz", 95555, "573effcbb1f7b350c55fba89fe007066df2dd01dc4ae665d2d55cfbda3192bab")):
            self.assertIn('["%s", %d, "%s"]' % (n, k, sha), t)
        self.assertEqual(1548311762 + 28494515 + 95555, 1576901832)
        self.assertIn('MEMBER = "%s"' % MEMBER, t)
        self.assertIn('D = "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods"', t)


@unittest.skipUnless(sys.platform == "darwin", "period_stage_connect.sh is an already-run one-shot macOS connect "
                     "(run-20261210T223530Z; its sha is fenced history in SHA256SUMS.txt): BSD date -j and getconf "
                     "DARWIN_USER_TEMP_DIR, not ported (TEST-FIX-20261214.txt)")
class Driver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("T_BASE")); self.d = os.path.realpath(self.tmp.name)
        t = open(DRIVER).read()
        self.lock = self.d + "/window.lock"
        self.tok = "ACK-COV2D-PERIODSTAGE-20261210T230000Z"
        open(self.lock, "w").write("token=ACK-COV2D-EAV139B2PRD-20261210T222143Z\nlane=eav139\nissued_utc=x\nlaunch_by_utc=2020-01-01T00:00:00Z\nreserve=r\nfence=f\n"
                                   "token=%s\nlane=limitation-resolver\nissued_utc=x\nlaunch_by_utc=2099-01-01T00:00:00Z\nreserve=r\nfence=f\n" % self.tok)
        self.ssh = self.d + "/ssh"
        for a, b in (("LOCK=/Users/josephbailey/.cov2d/window.lock", "LOCK=" + self.lock), ("SSH=/usr/bin/ssh", "SSH=" + self.ssh)):
            self.assertEqual(t.count(a), 1, a); t = t.replace(a, b)
        self.drv = self.d + "/drv.sh"; open(self.drv, "w").write(t)

    def tearDown(self):
        self.tmp.cleanup()

    def fake_ssh(self, s_out, m_out, rc1=0, rc2=0):
        open(self.d + "/s.txt", "w").write(s_out); open(self.d + "/m.txt", "w").write(m_out)
        open(self.ssh, "w").write('#!/bin/bash\ncat > /dev/null\nn=$(cat %s/n 2>/dev/null || echo 0); echo $((n+1)) > %s/n\n'
                                  'if [ "$n" = 0 ]; then cat %s/s.txt; exit %d; else cat %s/m.txt; exit %d; fi\n' % (self.d, self.d, self.d, rc1, self.d, rc2))
        os.chmod(self.ssh, 0o755)

    def run_drv(self, tok=None):
        out = self.d + "/OUT"
        r = subprocess.run(["bash", self.drv, tok or self.tok, out], capture_output=True, text=True)
        return r.returncode, r.stdout, out

    GOOD_S = "{}\nRECEIPT\t/p/a\t1\t2\taa\nRECEIPT\t/p/b\t1\t2\tbb\nRECEIPT\t/p/c\t1\t2\tcc\nPERIOD-STAGE DONE files=3 bytes=1576901832\n"
    GOOD_M = "== ls\ntotal 1\n-r--r--r-- a\n== ls rc 0\n== meta\n{\"k\": 1}\n== meta rc 0\n== end\n"

    def test_pass_and_receipt(self):
        self.fake_ssh(self.GOOD_S, self.GOOD_M)
        rc, so, out = self.run_drv()
        self.assertEqual(rc, 0, so)
        self.assertEqual(open(out + "/RECEIPT.txt").read(),
                         "RECEIPT\t/p/a\t1\t2\taa\nRECEIPT\t/p/b\t1\t2\tbb\nRECEIPT\t/p/c\t1\t2\tcc\nMETA\t{\"k\": 1}\ntotal 1\n-r--r--r-- a\n")

    def test_stage_fail_no_meta_call(self):
        self.fake_ssh("PERIOD-STAGE FAIL x\n", self.GOOD_M, rc1=0)
        rc, so, out = self.run_drv()
        self.assertEqual(rc, 6); self.assertEqual(open(self.d + "/n").read().strip(), "1")

    def test_ssh_rc_passthrough(self):
        self.fake_ssh(self.GOOD_S, self.GOOD_M, rc1=1)
        rc, so, out = self.run_drv(); self.assertEqual(rc, 1)

    def test_meta_fail(self):
        self.fake_ssh(self.GOOD_S, self.GOOD_M.replace("== meta rc 0", "== meta rc 1"))
        rc, so, out = self.run_drv(); self.assertEqual(rc, 7)
        self.assertFalse(os.path.exists(out + "/RECEIPT.txt"))

    def test_meta_two_lines(self):
        self.fake_ssh(self.GOOD_S, self.GOOD_M.replace("{\"k\": 1}\n", "{\"k\": 1}\nwarn\n"))
        rc, so, out = self.run_drv(); self.assertEqual(rc, 7)

    def test_receipt_lines_short(self):
        self.fake_ssh(self.GOOD_S.replace("RECEIPT\t/p/c\t1\t2\tcc\n", ""), self.GOOD_M)
        rc, so, out = self.run_drv(); self.assertEqual(rc, 7)

    def test_refusals_before_contact(self):
        self.fake_ssh(self.GOOD_S, self.GOOD_M)
        rc, so, _ = self.run_drv(tok="ACK-COV2D-FS4STAGE-20261210T230000Z"); self.assertEqual(rc, 3)
        rc, so, _ = self.run_drv(tok="ACK-COV2D-PERIODSTAGE-20261210T230001Z"); self.assertEqual(rc, 3); self.assertIn("no lock", so)
        os.mkdir(self.d + "/OUT"); rc, so, _ = self.run_drv(); self.assertEqual(rc, 3); self.assertIn("exists", so)
        self.assertFalse(os.path.exists(self.d + "/n"))

    def test_expired_window(self):
        t = open(self.lock).read().replace("launch_by_utc=2099-01-01T00:00:00Z", "launch_by_utc=2020-01-02T00:00:00Z")
        open(self.lock, "w").write(t); self.fake_ssh(self.GOOD_S, self.GOOD_M)
        rc, so, _ = self.run_drv(); self.assertEqual(rc, 3); self.assertIn("launch_by", so)

    def test_script_pin(self):
        t = open(self.drv).read()
        t = re.sub(r"SCRIPT_SHA=[0-9a-f]{64}", "SCRIPT_SHA=" + "0" * 64, t); open(self.drv, "w").write(t)
        self.fake_ssh(self.GOOD_S, self.GOOD_M); rc, so, _ = self.run_drv()
        self.assertEqual(rc, 3); self.assertIn("script sha", so)


def _skip_guard():
    """TEST-FIX-20261214: Driver (the already-run macOS connect) is the one skip, and only off macOS. Any other skip,
    of a class or of a single test, raises; it runs at import, so a skip cannot grow silently under either runner."""
    g = globals()
    classes = {n for n, c in g.items() if isinstance(c, type) and issubclass(c, unittest.TestCase)}
    if classes != {"Tree", "Driver"}:
        raise AssertionError(f"TEST-FIX-20261214 skip guard: test classes are {sorted(classes)}, not Tree and Driver")
    skipped = {n for n in classes if getattr(g[n], "__unittest_skip__", False)}
    if skipped != (set() if sys.platform == "darwin" else {"Driver"}):
        raise AssertionError(f"TEST-FIX-20261214 skip guard: skipped classes are {sorted(skipped)}")
    for n in classes:
        for t in (a for a in vars(g[n]) if a.startswith("test")):
            if getattr(getattr(g[n], t), "__unittest_skip__", False):
                raise AssertionError(f"TEST-FIX-20261214 skip guard: {n}.{t} is skipped")


_skip_guard()


if __name__ == "__main__":
    unittest.main(verbosity=2)
