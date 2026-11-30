"""Tests for the RE1F fetch package: the remote reader on a fake tree (O_NOATIME injected by the harness only, since
macOS has none), the verifier, and the wrapper end to end. The wrapper runs unmodified against a fake `ssh` placed
first on PATH, a real OpenSSH user certificate made by ssh-keygen in a temporary HOME, and a temporary git repository
whose local bare `origin` carries the four pin files at their committed paths. Git blob ids depend only on content, so
the real pins keep their real blob ids there. The wrapper has no test door; everything fake lives in this file.
Nothing here connects anywhere.

run: python3 -I -B test_re1f.py   (the repo root is found from this file's location)
"""
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# RE1F_REPO (tests only) names the repository when this file runs from a copy outside it (receipts/mutants_spot.py)
REPO = os.environ.get("RE1F_REPO") or os.path.abspath(os.path.join(HERE, *[".."] * 4))
PKG_REL = "docs/orchestration/state/re1-3d4d-fetch-20261129"   # where the package sits in a repository
REMOTE = os.path.join(HERE, "re1f_remote.py")
VERIFY = os.path.join(HERE, "re1f_verify.py")
FENCE = os.path.join(HERE, "re1f_fence.py")
WRAPPER = os.path.join(HERE, "re1f_fetch.sh")
PKG_FILES = ["re1f_fetch.sh", "re1f_remote.py", "re1f_verify.py", "re1f_fence.py"]
BASE = "/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out"
NAMES = ["3d/p3.npz", "4d/p4.npz", "f/new/xsec_3d_p3.root", "f/new/xsec_4d_p4.root"]
R = "docs/orchestration/state/2d-closeout/stageF/methods/re1/run2"
PIN_PATHS = [R + "/receipts/SHA256SUMS.nd", R + "/f/SHA256SUMS.f1", R + "/f/new/conv3.json", R + "/f/new/conv4.json"]
PIN_NAMES = ["SHA256SUMS.nd", "SHA256SUMS.f1", "conv3.json", "conv4.json"]
SACCT_CMD = "sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State"
SQUEUE_CMD = 'squeue -h -u josephrb -o "%i|%j|%T"'
FETCH_CMD = ("env -i PATH=/usr/bin:/bin HOME=$HOME OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 "
             "nice -n 19 ionice -c 3 /usr/bin/python3 -I -B - " + BASE)
INJECT = ("import os, sys; os.O_NOATIME = 0; %s sys.argv = ['re1f_remote.py'] + sys.argv[1:]; "
          "p = %r; exec(compile(open(p).read(), p, 'exec'))")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def readtext(path):
    with open(path) as f:
        return f.read()


def git(*args, cwd=None, check=True):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t.invalid", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")
    r = subprocess.run(["git"] + list(args), cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and r.returncode:
        raise RuntimeError("git %s: %s" % (args, r.stderr.decode()))
    return r.stdout.decode().strip()


def real_pin(path):
    return subprocess.run(["git", "-C", REPO, "show", "origin/main:" + path], stdout=subprocess.PIPE,
                          check=True).stdout


def freeze_atimes(root):
    """Harness only: macOS has no O_NOATIME, so give every file an atime after its mtime, which macOS then leaves
    alone on a read. The reader's own atime check is unchanged and still runs."""
    for d, _, fs in os.walk(root):
        for n in fs:
            p = os.path.join(d, n)
            st = os.lstat(p)
            os.utime(p, ns=(st.st_mtime_ns + 3600 * 10**9, st.st_mtime_ns), follow_symlinks=False)


def make_blobs(tag=b"real-ish"):
    return {n: (b"%s %s " % (tag, n.encode())) * (100 + 37 * i) for i, n in enumerate(NAMES)}


def write_tree(root, blobs):
    for n, b in blobs.items():
        os.makedirs(os.path.dirname(os.path.join(root, n)), exist_ok=True)
        with open(os.path.join(root, n), "wb") as f:
            f.write(b)
    freeze_atimes(root)


def pins_for(blobs):
    """Pin files in the committed formats, pinning these blobs."""
    h = {n: sha(b) for n, b in blobs.items()}
    nd = ("%s  5d/k1_p5_rerun.npz\n%s  3d/p3.npz\n%s  3d/p3c.npz\n%s  4d/p4.npz\n"
          % ("1" * 64, h["3d/p3.npz"], "2" * 64, h["4d/p4.npz"]))
    f1 = "%s  new/xsec_3d_p3.root\n%s  new/xsec_4d_p4.root\n" % (h["f/new/xsec_3d_p3.root"], h["f/new/xsec_4d_p4.root"])
    c = {}
    for d in (3, 4):
        c[d] = json.dumps({"dim": d, "product": "%s/%dd/p%d.npz" % (BASE, d, d), "readback_bitwise": True,
                           "product_sha256": h["%dd/p%d.npz" % (d, d)],
                           "out_sha256": h["f/new/xsec_%dd_p%d.root" % (d, d)]}, indent=1).encode()
    return {"SHA256SUMS.nd": nd.encode(), "SHA256SUMS.f1": f1.encode(), "conv3.json": c[3], "conv4.json": c[4]}


def run_remote(base, out_tar, extra="", inject=True, argv=None):
    args = [base] if argv is None else argv
    cmd = ([sys.executable, "-I", "-B", "-c", INJECT % (extra, REMOTE)] + args if inject
           else [sys.executable, "-I", "-B", REMOTE] + args)
    with open(out_tar, "wb") as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
    return r.returncode, r.stderr.decode()


def tar_names(path):
    with tarfile.open(path, "r:") as t:
        return [m.name for m in t]


ROOT = tempfile.mkdtemp(prefix="re1f-test-")


class Remote(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=ROOT)
        self.blobs = make_blobs()
        self.base = os.path.join(self.d, "out")
        write_tree(self.base, self.blobs)
        self.tar = os.path.join(self.d, "fetch.tar")

    def test_good_tree_streams_four_and_a_manifest(self):
        rc, err = run_remote(self.base, self.tar)
        self.assertEqual(rc, 0, err)
        self.assertEqual(err.splitlines()[-1], "FETCH-DONE 4 files")
        self.assertEqual(tar_names(self.tar), NAMES + ["MANIFEST.tsv"])
        with tarfile.open(self.tar, "r:") as t:
            m = t.extractfile("MANIFEST.tsv").read().decode().splitlines()
            for n in NAMES:
                self.assertEqual(t.extractfile(n).read(), self.blobs[n])
        rows = {ln.split("\t")[0]: ln.split("\t") for ln in m[2:]}
        for n in NAMES:
            self.assertEqual(rows[n][2], sha(self.blobs[n]))
            self.assertEqual(rows[n][3], rows[n][4], "atime before/after")

    def _refuses(self, needle, **kw):
        rc, err = run_remote(self.base, self.tar, **kw)
        self.assertEqual(rc, 9, err)
        self.assertIn(needle, err)
        self.assertNotIn("FETCH-DONE", err)
        names = tar_names(self.tar) if os.path.getsize(self.tar) else []
        self.assertNotIn("MANIFEST.tsv", names)

    def test_missing_file_refuses_without_manifest(self):
        os.unlink(os.path.join(self.base, "4d/p4.npz"))
        self._refuses("lstat")

    def test_symlink_refuses(self):
        p = os.path.join(self.base, "f/new/xsec_3d_p3.root")
        os.rename(p, p + ".real")
        os.symlink(p + ".real", p)
        self._refuses("not a regular file")

    def test_directory_in_place_of_a_file_refuses(self):
        p = os.path.join(self.base, "3d/p3.npz")
        os.unlink(p)
        os.mkdir(p)
        self._refuses("not a regular file")

    def test_empty_file_refuses(self):
        open(os.path.join(self.base, "3d/p3.npz"), "wb").close()
        self._refuses("is empty")

    def test_foreign_owner_refuses(self):
        self._refuses("is owned by uid", extra="os.getuid = lambda: os.lstat(%r).st_uid + 1;" % self.base)

    def test_no_noatime_refuses(self):
        rc, err = run_remote(self.base, self.tar, inject=False)
        self.assertEqual(rc, 9, err)
        self.assertIn("O_NOATIME is not available", err)

    def test_wrong_argc_refuses(self):
        rc, err = run_remote(self.base, self.tar, argv=[])
        self.assertEqual(rc, 9)
        self.assertIn("usage", err)
        rc, err = run_remote(self.base, self.tar, argv=[self.base, "extra"])
        self.assertEqual(rc, 9)

    def test_atime_moved_during_the_read_refuses(self):
        target = os.path.join(self.base, "4d/p4.npz")
        extra = textwrap.dedent("""
            _lstat = os.lstat; _n = {'k': 0}
            class St:
                def __init__(s, st, bump): s._st, s._b = st, bump
                def __getattr__(s, a): return (s._st.st_atime_ns + 1) if (a == 'st_atime_ns' and s._b) else getattr(s._st, a)
            def fake(p, *a, **k):
                st = _lstat(p, *a, **k)
                if p == %r:
                    _n['k'] += 1
                    return St(st, _n['k'] > 1)
                return st
            os.lstat = fake
            """ % target).replace("\n", "\n")
        # run as a multi-line prelude: exec the prelude, then the reader
        cmd = [sys.executable, "-I", "-B", "-c",
               "import os, sys\nos.O_NOATIME = 0\n" + extra + "\nsys.argv = ['re1f_remote.py'] + sys.argv[1:]\n"
               "p = %r\nexec(compile(open(p).read(), p, 'exec'))" % REMOTE, self.base]
        with open(self.tar, "wb") as f:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 9, r.stderr.decode())
        self.assertIn("atime moved", r.stderr.decode())

    def _changed_after_read(self, attr):
        """The post-read lstat of one file reports attr + 1; everything else is the real lstat."""
        target = os.path.join(self.base, "3d/p3.npz")
        cmd = [sys.executable, "-I", "-B", "-c",
               "import os, sys\nos.O_NOATIME = 0\n_l = os.lstat\n_n = {'k': 0}\n"
               "class St:\n  def __init__(s, st): s._st = st\n"
               "  def __getattr__(s, a): return getattr(s._st, a) + 1 if a == %r else getattr(s._st, a)\n"
               "def fake(p, *a, **k):\n  st = _l(p, *a, **k)\n"
               "  if p == %r:\n    _n['k'] += 1\n    return St(st) if _n['k'] > 1 else st\n  return st\n"
               "os.lstat = fake\nsys.argv = ['re1f_remote.py'] + sys.argv[1:]\n"
               "p = %r\nexec(compile(open(p).read(), p, 'exec'))" % (attr, target, REMOTE), self.base]
        with open(self.tar, "wb") as f:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 9, r.stderr.decode())
        self.assertIn("changed during the fetch", r.stderr.decode())
        with open(self.tar, "rb") as f:
            self.assertNotIn(b"MANIFEST.tsv", f.read())   # the stream stops before the manifest (it may be truncated)

    def test_size_changed_during_the_fetch_refuses(self):
        self._changed_after_read("st_size")

    def test_mtime_only_changed_during_the_fetch_refuses(self):
        self._changed_after_read("st_mtime_ns")

    def test_inode_only_changed_during_the_fetch_refuses(self):
        self._changed_after_read("st_ino")

    def test_device_only_changed_during_the_fetch_refuses(self):
        self._changed_after_read("st_dev")

    def test_every_open_uses_rdonly_noatime_nofollow(self):
        """Harness only: O_NOATIME is a fake bit (macOS has none), stripped before the real open; every flags value
        the reader passes must carry O_RDONLY, the fake bit and O_NOFOLLOW, and no write or create bit."""
        log = os.path.join(self.d, "flags.json")
        fake = 1 << 28
        cmd = [sys.executable, "-I", "-B", "-c",
               "import os, sys, json, atexit\nos.O_NOATIME = %d\nseen = []\n_o = os.open\n"
               "def op(p, fl, *a):\n  seen.append(fl)\n  return _o(p, fl & ~%d, *a)\nos.open = op\n"
               "_x = os._exit\n"
               "def ex(c):\n  json.dump(seen, open(%r, 'w')); _x(c)\nos._exit = ex\n"
               "sys.argv = ['re1f_remote.py'] + sys.argv[1:]\np = %r\n"
               "try:\n  exec(compile(open(p).read(), p, 'exec'))\nfinally:\n  json.dump(seen, open(%r, 'w'))"
               % (fake, fake, log, REMOTE, log), self.base]
        with open(self.tar, "wb") as f:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        seen = json.load(open(log))
        self.assertEqual(len(seen), 4)
        for fl in seen:
            self.assertTrue(fl & fake, "an open without the noatime bit")
            self.assertTrue(fl & os.O_NOFOLLOW)
            self.assertEqual(fl & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND), 0)

    def test_reader_writes_nothing_beside_its_tree(self):
        def tree():
            return sorted((os.path.relpath(os.path.join(dp, n), self.base), os.lstat(os.path.join(dp, n)).st_mtime_ns)
                          for dp, ds, fs in os.walk(self.base) for n in ds + fs)
        before = tree()
        rc, err = run_remote(self.base, self.tar)
        self.assertEqual(rc, 0, err)
        self.assertEqual(tree(), before)
        found = sorted(os.path.relpath(os.path.join(dp, f), self.base) for dp, _, fs in os.walk(self.base) for f in fs)
        self.assertEqual(found, sorted(NAMES))


class Verify(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=ROOT)
        self.blobs = make_blobs()
        base = os.path.join(self.d, "src")
        write_tree(base, self.blobs)
        self.out = os.path.join(self.d, "OUT")
        os.makedirs(os.path.join(self.out, "pins"))
        rc, err = run_remote(base, os.path.join(self.out, "fetch.tar"))
        self.assertEqual(rc, 0, err)
        self.write_pins(pins_for(self.blobs))

    def write_pins(self, pins):
        for n, b in pins.items():
            with open(os.path.join(self.out, "pins", n), "wb") as f:
                f.write(b)

    def verify(self):
        r = subprocess.run([sys.executable, "-I", "-B", VERIFY, self.out], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode()

    def assertRefused(self, needle):
        rc, out = self.verify()
        self.assertEqual(rc, 9, out)
        self.assertIn("VERIFY-REFUSED", out)
        self.assertIn(needle, out)
        self.assertFalse(os.path.exists(os.path.join(self.out, "data")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "SHA256SUMS")))

    def rewrite_tar(self, members):
        p = os.path.join(self.out, "fetch.tar")
        with open(p, "wb") as f, tarfile.open(fileobj=f, mode="w") as t:
            for name, b in members:
                ti = tarfile.TarInfo(name)
                ti.size = len(b)
                t.addfile(ti, io.BytesIO(b))

    def members(self):
        with tarfile.open(os.path.join(self.out, "fetch.tar"), "r:") as t:
            return [(m.name, t.extractfile(m).read()) for m in t]

    def test_good_fetch_verifies_and_writes_data(self):
        rc, out = self.verify()
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.strip().splitlines()[-1], "VERIFY OK 4")
        for n in NAMES:
            self.assertEqual(open(os.path.join(self.out, "data", n), "rb").read(), self.blobs[n])
        sums = open(os.path.join(self.out, "SHA256SUMS")).read().splitlines()
        self.assertEqual(sums, ["%s  data/%s" % (sha(self.blobs[n]), n) for n in sorted(NAMES)])
        r = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=self.out, stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 0)

    def test_no_manifest_refuses(self):
        self.rewrite_tar([m for m in self.members() if m[0] != "MANIFEST.tsv"])
        self.assertRefused("no MANIFEST.tsv")

    def test_file_differing_from_its_pin_refuses(self):
        other = make_blobs(b"other")
        self.write_pins(pins_for(other))
        self.assertRefused("is not its committed pin")

    def test_sums_and_conversion_record_disagree_refuses(self):
        p = pins_for(self.blobs)
        c = json.loads(p["conv4.json"])
        c["out_sha256"] = "f" * 64
        p["conv4.json"] = json.dumps(c).encode()
        self.write_pins(p)
        self.assertRefused("disagree")

    def test_conversion_record_of_the_wrong_dim_refuses(self):
        p = pins_for(self.blobs)
        p["conv3.json"], p["conv4.json"] = p["conv4.json"], p["conv3.json"]
        self.write_pins(p)
        self.assertRefused("dim-3")

    def test_conversion_record_without_bitwise_readback_refuses(self):
        p = pins_for(self.blobs)
        c = json.loads(p["conv3.json"])
        c["readback_bitwise"] = False
        p["conv3.json"] = json.dumps(c).encode()
        self.write_pins(p)
        self.assertRefused("bitwise readback")

    def test_conversion_record_of_another_product_path_refuses(self):
        p = pins_for(self.blobs)
        c = json.loads(p["conv3.json"])
        c["product"] = "/pscratch/sd/j/josephrb/elsewhere/3d/p3.npz"
        p["conv3.json"] = json.dumps(c).encode()
        self.write_pins(p)
        self.assertRefused("product path")

    def test_sums_naming_a_file_twice_refuses(self):
        p = pins_for(self.blobs)
        p["SHA256SUMS.f1"] += p["SHA256SUMS.f1"].splitlines(True)[0]
        self.write_pins(p)
        self.assertRefused("twice")

    def test_sums_missing_a_file_refuses(self):
        p = pins_for(self.blobs)
        p["SHA256SUMS.nd"] = b"".join(l for l in p["SHA256SUMS.nd"].splitlines(True) if b"4d/p4.npz" not in l)
        self.write_pins(p)
        self.assertRefused("no pin")

    def test_member_bytes_differ_from_manifest_refuses(self):
        ms = [(n, (b[:-1] + bytes([b[-1] ^ 1])) if n == "3d/p3.npz" else b) for n, b in self.members()]
        self.rewrite_tar(ms)
        self.assertRefused("differs from the remote manifest")

    def test_atime_moved_refuses(self):
        ms = []
        for n, b in self.members():
            if n == "MANIFEST.tsv":
                lines = b.decode().splitlines()
                p = lines[3].split("\t")
                p[4] = str(int(p[4]) + 1)
                lines[3] = "\t".join(p)
                b = ("\n".join(lines) + "\n").encode()
            ms.append((n, b))
        self.rewrite_tar(ms)
        self.assertRefused("atime moved")

    def test_extra_member_refuses(self):
        self.rewrite_tar(self.members() + [("3d/p3c.npz", b"x")])
        self.assertRefused("unexpected tar member")

    def test_existing_data_dir_refuses(self):
        os.mkdir(os.path.join(self.out, "data"))
        rc, out = self.verify()
        self.assertEqual(rc, 9, out)
        self.assertFalse(os.path.exists(os.path.join(self.out, "SHA256SUMS")))

    def test_usage(self):
        r = subprocess.run([sys.executable, "-I", "-B", VERIFY], stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 9)

    def test_a_write_that_fails_part_way_leaves_no_data_dir(self):
        open(os.path.join(self.out, "SHA256SUMS"), "w").close()   # the exclusive create of SHA256SUMS will fail
        rc, out = self.verify()
        self.assertEqual(rc, 9, out)
        self.assertFalse(os.path.exists(os.path.join(self.out, "data")))
        self.assertTrue([n for n in os.listdir(self.out) if n.startswith("data.partial-")])


FAKE_SSH = r'''#!/usr/bin/env python3
"""Fake ssh for test_re1f.py only. Logs each call, answers sacct/squeue from files, and runs the streamed reader
against a fake base with O_NOATIME injected. Environment: FAKE_DIR (log, answers, base)."""
import json, os, subprocess, sys
d = os.environ["FAKE_DIR"]
a = sys.argv[1:]
opts = []
while a and a[0] == "-o":
    opts.append(a[1]); a = a[2:]
host, cmd = a[0], " ".join(a[1:])
with open(os.path.join(d, "ssh.log"), "a") as f:
    f.write(json.dumps({"opts": opts, "host": host, "cmd": cmd}) + "\n")
cfg = json.load(open(os.path.join(d, "cfg.json")))
for o in cfg["need_opts"]:
    if o not in opts:
        sys.stderr.write("fake ssh: option %r missing\n" % o); sys.exit(96)
if a[1:] != [cmd]:
    sys.stderr.write("fake ssh: the remote command is not one argument\n"); sys.exit(95)
if cmd == cfg["sacct_cmd"]:
    sys.stdout.write(cfg.get("sacct", "")); sys.exit(cfg.get("sacct_rc", 0))
if cmd == cfg["squeue_cmd"]:
    sys.stdout.write(cfg.get("squeue", "")); sys.exit(cfg.get("squeue_rc", 0))
if cmd == cfg["fetch_cmd"]:
    if cfg.get("fetch_rc") is not None:
        sys.exit(cfg["fetch_rc"])
    src = sys.stdin.buffer.read()
    p = os.path.join(d, "streamed_remote.py")
    open(p, "wb").write(src)
    inj = "import os, sys; os.O_NOATIME = 0; sys.argv = ['re1f_remote.py', sys.argv[1]]; exec(compile(open(%r).read(), %r, 'exec'))" % (p, p)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", inj, cfg["fake_base"]], stdout=subprocess.PIPE)
    out = r.stdout
    if cfg.get("corrupt"):
        i = out.find(b"real-ish") + 2
        out = out[:i] + b"X" + out[i + 1:]
    sys.stdout.buffer.write(out)
    sys.exit(r.returncode)
sys.stderr.write("fake ssh: unexpected command %r\n" % cmd)
sys.exit(97)
'''


class Wrapper(unittest.TestCase):
    """The wrapper, unmodified, in a temporary repo, against the fake ssh above."""

    @classmethod
    def setUpClass(cls):
        cls.top = tempfile.mkdtemp(dir=ROOT, prefix="wrap-")
        # a CA and a user key; certificates are signed per test
        cls.keys = os.path.join(cls.top, "keys")
        os.mkdir(cls.keys)
        for n in ("ca", "user"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(cls.keys, n)], check=True)

    def setUp(self):
        self.t = tempfile.mkdtemp(dir=self.top)
        self.home = os.path.join(self.t, "home")
        os.makedirs(os.path.join(self.home, ".ssh"))
        self.cert("+2h")
        shutil.copyfile(os.path.join(self.keys, "user"), os.path.join(self.home, ".ssh", "nersc"))
        self.fake = os.path.join(self.t, "fake")
        os.mkdir(self.fake)
        self.bin = os.path.join(self.t, "bin")
        os.mkdir(self.bin)
        with open(os.path.join(self.bin, "ssh"), "w") as f:
            f.write(FAKE_SSH.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        os.chmod(os.path.join(self.bin, "ssh"), 0o755)
        self.blobs = make_blobs()
        self.fake_base = os.path.join(self.fake, "base")
        write_tree(self.fake_base, self.blobs)
        self.cfg = {"real_base": BASE, "fake_base": self.fake_base, "sacct": "1|re1-nd|COMPLETED\n2|other|RUNNING\n",
                    "squeue": "3|other|RUNNING\n", "sacct_cmd": SACCT_CMD, "squeue_cmd": SQUEUE_CMD,
                    "fetch_cmd": FETCH_CMD,
                    "need_opts": ["IdentitiesOnly=yes", "IdentityFile=%s/.ssh/nersc" % self.home,
                                  "CertificateFile=%s/.ssh/nersc-cert.pub" % self.home]}

    def cert(self, validity):
        u = os.path.join(self.keys, "user.pub")
        c = os.path.join(self.keys, "user-cert.pub")
        if os.path.exists(c):
            os.unlink(c)
        subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(self.keys, "ca"), "-I", "test", "-n", "u",
                        "-V", validity, u], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        dst = os.path.join(self.home, ".ssh", "nersc-cert.pub")
        if os.path.exists(dst):
            os.unlink(dst)
        shutil.copyfile(c, dst)

    def make_repo(self, pins=None, wrapper_blobs=None, tamper=None):
        """A repo whose origin/main has the package and the four pin files (real ones unless given)."""
        bare = os.path.join(self.t, "origin.git")
        work = os.path.join(self.t, "repo")
        git("init", "-q", "--bare", bare)
        git("init", "-q", "-b", "main", work)
        pins = pins or {n: real_pin(p) for n, p in zip(PIN_NAMES, PIN_PATHS)}
        for n, p in zip(PIN_NAMES, PIN_PATHS):
            os.makedirs(os.path.dirname(os.path.join(work, p)), exist_ok=True)
            with open(os.path.join(work, p), "wb") as f:
                f.write(pins[n])
        pkg = os.path.join(work, PKG_REL)
        os.makedirs(pkg)
        for n in PKG_FILES:
            shutil.copyfile(os.path.join(HERE, n), os.path.join(pkg, n))
        if wrapper_blobs:
            w = os.path.join(pkg, "re1f_fetch.sh")
            text = open(w).read()
            old = [ln for ln in text.splitlines() if ln.startswith("PIN_BLOBS=(")]
            self.assertEqual(len(old), 1)
            open(w, "w").write(text.replace(old[0], "PIN_BLOBS=(%s)" % " ".join(wrapper_blobs)))
        if tamper:
            with open(os.path.join(pkg, tamper), "a") as f:
                f.write("\n# tampered\n")
        git("add", "-A", cwd=work)
        git("commit", "-q", "-m", "fixture", cwd=work)
        git("remote", "add", "origin", bare, cwd=work)
        git("push", "-q", "origin", "main", cwd=work)
        return work

    def run_wrapper(self, repo, args):
        with open(os.path.join(self.fake, "cfg.json"), "w") as f:
            json.dump(self.cfg, f)
        env = {"PATH": self.bin + os.pathsep + os.path.dirname(sys.executable) + os.pathsep + "/usr/bin:/bin",
               "HOME": self.home, "FAKE_DIR": self.fake, "GIT_CONFIG_GLOBAL": "/dev/null",
               "GIT_CONFIG_SYSTEM": "/dev/null", "LANG": "C"}
        r = subprocess.run(["bash", os.path.join(repo, PKG_REL, "re1f_fetch.sh")] + args, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode()

    def ssh_calls(self):
        p = os.path.join(self.fake, "ssh.log")
        return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

    def fake_pinned_repo(self, **kw):
        """A repo whose pins pin the fake blobs; the wrapper copy's PIN_BLOBS line (only) names their blob ids."""
        pins = pins_for(self.blobs)
        blobs = []
        for n in PIN_NAMES:
            r = subprocess.run(["git", "hash-object", "--stdin"], input=pins[n], stdout=subprocess.PIPE, check=True)
            blobs.append(r.stdout.decode().strip())
        return self.make_repo(pins=pins, wrapper_blobs=blobs, **kw)

    ACK = "COV2D-ACK:test@2026-11-29"

    def assertFailedStamp(self, code):
        p = os.path.join(self.t, "OUT", "FAILED")
        self.assertTrue(os.path.isfile(p), "no FAILED stamp after a refusal past the claim")
        self.assertTrue(readtext(p).startswith("exit %d: " % code), readtext(p))

    # --- usage (2)
    def test_usage_refusals(self):
        repo = self.make_repo()
        for args in ([], ["/x"], ["/x", self.ACK, "--go"], ["/x", self.ACK, "--check-only", "more"], ["/x", "short"],
                     ["/x", "has space ack"], ["", self.ACK]):
            rc, out = self.run_wrapper(repo, args)
            self.assertEqual(rc, 2, (args, out))
        self.assertEqual(self.ssh_calls(), [])

    # --- local gates (3)
    def test_each_tampered_helper_refuses_before_any_connect(self):
        for n in ("re1f_remote.py", "re1f_verify.py", "re1f_fence.py"):
            self.setUp()
            repo = self.make_repo(tamper=n)
            rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
            self.assertEqual(rc, 3, out)
            self.assertIn(n, out)
            self.assertEqual(self.ssh_calls(), [])
            self.assertFalse(os.path.exists(os.path.join(self.t, "OUT")))

    def test_a_changed_pin_on_origin_refuses(self):
        pins = {n: real_pin(p) for n, p in zip(PIN_NAMES, PIN_PATHS)}
        pins["conv3.json"] = pins["conv3.json"] + b"\n"
        repo = self.make_repo(pins=pins)
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertIn("conv3.json is not blob", out)
        self.assertEqual(self.ssh_calls(), [])

    def test_existing_out_dir_refuses_before_any_connect(self):
        repo = self.make_repo()
        out_dir = os.path.join(self.t, "OUT")
        os.mkdir(out_dir)
        rc, out = self.run_wrapper(repo, [out_dir, self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertEqual(os.listdir(out_dir), [])
        self.assertEqual(self.ssh_calls(), [])

    # --- the cert (4)
    def test_cert_under_thirty_minutes_refuses(self):
        self.cert("+20m")
        repo = self.make_repo()
        for args in ([os.path.join(self.t, "OUT"), self.ACK], [os.path.join(self.t, "OUT"), self.ACK, "--check-only"]):
            rc, out = self.run_wrapper(repo, args)
            self.assertEqual(rc, 4, out)
        self.assertEqual(self.ssh_calls(), [])
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT")))

    def test_expired_or_missing_cert_refuses(self):
        self.cert("-2h:-1h")
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 4, out)
        with open(os.path.join(self.home, ".ssh", "nersc-cert.pub"), "w") as f:
            f.write("not a certificate\n")
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 4, out)
        os.unlink(os.path.join(self.home, ".ssh", "nersc-cert.pub"))
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertIn("is missing", out)
        self.assertEqual(self.ssh_calls(), [])
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT")))

    def test_missing_key_refuses(self):
        os.unlink(os.path.join(self.home, ".ssh", "nersc"))
        rc, out = self.run_wrapper(self.make_repo(), [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertEqual(self.ssh_calls(), [])

    def test_ssh_keygen_failing_after_a_valid_line_refuses(self):
        """MAJOR 2: ssh-keygen prints a far-future Valid line and exits 1; the cert gate must not open."""
        with open(os.path.join(self.bin, "ssh-keygen"), "w") as f:
            f.write("#!/bin/sh\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\nexit 1\n")
        os.chmod(os.path.join(self.bin, "ssh-keygen"), 0o755)
        rc, out = self.run_wrapper(self.make_repo(), [os.path.join(self.t, "OUT"), self.ACK, "--check-only"])
        self.assertEqual(rc, 4, out)
        self.assertIn("ssh-keygen -L failed", out)

    def test_check_only_passes_with_the_real_pins_and_connects_nowhere(self):
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK, "--check-only"])
        self.assertEqual(rc, 0, out)
        self.assertIn("check-only: every local gate passed; no connect made", out)
        self.assertEqual(self.ssh_calls(), [])
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT")))

    # --- the fence (5)
    def _fence_refuses(self, needle):
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 5, out)
        self.assertIn(needle, out)
        self.assertFalse(any(c["cmd"].startswith("env -i") for c in self.ssh_calls()), "fetched past a fence refusal")
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "fetch.tar")))
        self.assertFailedStamp(5)

    def test_fence_refuses_a_live_family_row_in_sacct(self):
        for fam in ("re1-nd", "geanttw_p2_c2pre", "cov2d_x", "ptmc_a", "covfix_b", "CENTER2D", "ibucovf_j1",
                    "a3r16_fetch"):
            self.setUp()
            self.cfg["sacct"] = "9|%s|RUNNING\n" % fam
            self._fence_refuses("refusing row")

    def test_fence_family_list_is_the_bound_one(self):
        line = [l for l in open(WRAPPER).read().splitlines() if l.startswith("FAMILIES=")]
        self.assertEqual(line, ['FAMILIES="re1 cov2d t2a rpd precharge_c geanttw_ oofvc_ covfix_ ibuchi_ ptmc_ rdx_ '
                                'center2d ibucovf_ a3r16"'])

    def test_fence_refuses_a_family_row_in_squeue(self):
        self.cfg["squeue"] = "9|re1-f2|PENDING\n"
        self._fence_refuses("refusing row")

    def test_fence_refuses_an_unknown_state_and_a_malformed_row(self):
        self.cfg["sacct"] = "9|t2a_x|REQUEUED_HOLD\n"
        self._fence_refuses("refusing row")
        self.setUp()
        self.cfg["sacct"] = "garbage line\n"
        self._fence_refuses("refusing row")

    def test_fence_refuses_when_sacct_or_squeue_fails(self):
        self.cfg["sacct_rc"] = 1
        self._fence_refuses("sacct fence failed")
        self.setUp()
        self.cfg["squeue_rc"] = 255
        self._fence_refuses("squeue fence failed")

    # --- the connect (6)
    def test_connect_failure_refuses(self):
        self.cfg["fetch_rc"] = 255
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 6, out)
        self.assertEqual(open(os.path.join(self.t, "OUT", "rc.txt")).read().strip(), "255")
        self.assertFailedStamp(6)
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "data")))

    def test_remote_refusal_refuses(self):
        os.unlink(os.path.join(self.fake_base, "4d/p4.npz"))
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 6, out)
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "data")))

    # --- the verifier (7)
    def test_real_pins_refuse_other_bytes(self):
        repo = self.make_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 7, out)
        self.assertIn("is not its committed pin", out)
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "data")))
        self.assertFailedStamp(7)
        for n, p in zip(PIN_NAMES, PIN_PATHS):   # the pins written are the committed bytes
            self.assertEqual(open(os.path.join(self.t, "OUT", "pins", n), "rb").read(), real_pin(p))

    def test_a_pin_written_differently_from_its_blob_refuses(self):
        """MAJOR 1 and the second read's MINOR 3: the bytes written to pins/ are re-hashed in Python. A git (a fake one
        first on PATH, wrapping the real one) whose `cat-file blob` output gains a byte AND whose `hash-object` vouches
        for it (it prints the id of the bytes without that byte) must stop the run at the local gate."""
        real = shutil.which("git")
        with open(os.path.join(self.bin, "git"), "w") as f:
            f.write("#!%s\nimport subprocess, sys\nreal = %r\na = sys.argv[1:]\n"
                    "if 'cat-file' in a:\n"
                    "    r = subprocess.run([real] + a, stdout=subprocess.PIPE)\n"
                    "    sys.stdout.buffer.write(r.stdout + b'\\n'); sys.exit(r.returncode)\n"
                    "if 'hash-object' in a:\n"
                    "    b = open(a[-1], 'rb').read()[:-1]\n"
                    "    r = subprocess.run([real, 'hash-object', '--stdin'], input=b, stdout=subprocess.PIPE)\n"
                    "    sys.stdout.buffer.write(r.stdout); sys.exit(r.returncode)\n"
                    "sys.exit(subprocess.run([real] + a).returncode)\n" % (sys.executable, real))
        os.chmod(os.path.join(self.bin, "git"), 0o755)
        rc, out = self.run_wrapper(self.make_repo(), [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertIn("hashes to", out)
        self.assertEqual(self.ssh_calls(), [])
        self.assertFailedStamp(3)

    def test_a_sender_refusal_stops_before_ssh(self):
        """The second read's MINOR 1: the sender runs to completion before ssh starts. A sender that refuses (here a
        python3 shim, first on PATH, that fails only the sender's code) stops the run at 3 with no fetch connect."""
        with open(os.path.join(self.bin, "python3"), "w") as f:
            f.write('#!/bin/sh\nfor a in "$@"; do case "$a" in *SEND-REFUSED*) echo shim-refused >&2; exit 9;; esac; done\n'
                    'exec "%s" "$@"\n' % sys.executable)
        os.chmod(os.path.join(self.bin, "python3"), 0o755)
        rc, out = self.run_wrapper(self.fake_pinned_repo(), [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 3, out)
        self.assertIn("the sender refused", out)
        self.assertEqual([c["cmd"] for c in self.ssh_calls()], [SACCT_CMD, SQUEUE_CMD])
        self.assertFailedStamp(3)
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "fetch.tar")))

    def test_a_replace_ref_does_not_change_the_pins_written(self):
        """MAJOR 1: a local `git replace` of a pin blob must not change the bytes written to pins/."""
        repo = self.make_repo()
        blob = git("rev-parse", "origin/main:" + PIN_PATHS[2], cwd=repo)
        other = subprocess.run(["git", "-C", repo, "hash-object", "-w", "--stdin"], input=b'{"dim": 3}\n',
                               stdout=subprocess.PIPE, check=True).stdout.decode().strip()
        git("replace", blob, other, cwd=repo)
        self.assertEqual(git("cat-file", "blob", blob, cwd=repo), '{"dim": 3}')   # the replacement is live
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 7, out)   # gates passed with the real pins; fake bytes refused by the verifier
        self.assertEqual(open(os.path.join(self.t, "OUT", "pins", "conv3.json"), "rb").read(), real_pin(PIN_PATHS[2]))

    def test_bytes_corrupted_in_transit_refuse(self):
        self.cfg["corrupt"] = True
        repo = self.fake_pinned_repo()
        rc, out = self.run_wrapper(repo, [os.path.join(self.t, "OUT"), self.ACK])
        self.assertEqual(rc, 7, out)
        self.assertFalse(os.path.exists(os.path.join(self.t, "OUT", "data")))

    # --- the whole path (0)
    def test_good_fetch_lands_verified_with_its_records(self):
        repo = self.fake_pinned_repo()
        out_dir = os.path.join(self.t, "OUT")
        rc, out = self.run_wrapper(repo, [out_dir, self.ACK])
        self.assertEqual(rc, 0, out)
        last = out.strip().splitlines()[-1]
        self.assertTrue(last.startswith("RE1F FETCH OK: 4 files, fetch.tar "), last)
        for n in NAMES:
            self.assertEqual(open(os.path.join(out_dir, "data", n), "rb").read(), self.blobs[n])
        r = subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=out_dir, stdout=subprocess.PIPE)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(open(os.path.join(out_dir, "ack.txt")).read().startswith("cov2d=%s utc=" % self.ACK))
        for n in ("start_utc.txt", "end_utc.txt", "rc.txt", "code.txt", "fence_sacct.txt", "fence_squeue.txt",
                  "verify.out", "shasum-c.txt", "MANIFEST.tsv"):
            self.assertTrue(os.path.exists(os.path.join(out_dir, n)), n)
        self.assertEqual(sorted(os.listdir(os.path.join(out_dir, "pins"))), sorted(PIN_NAMES))
        calls = self.ssh_calls()
        self.assertEqual([c["cmd"] for c in calls], [SACCT_CMD, SQUEUE_CMD, FETCH_CMD])
        for c in calls:
            self.assertEqual(c["host"], "saul.nersc.gov")
            for o in ["ControlPath=none", "BatchMode=yes"] + self.cfg["need_opts"]:
                self.assertIn(o, c["opts"])
        self.assertFalse(os.path.exists(os.path.join(out_dir, "FAILED")))
        self.assertFalse([n for n in os.listdir(out_dir) if n.startswith("data.partial")])
        self.assertEqual(open(os.path.join(self.fake, "streamed_remote.py"), "rb").read(), open(REMOTE, "rb").read())
        self.assertEqual(open(os.path.join(out_dir, "sent_remote.py"), "rb").read(), open(REMOTE, "rb").read())
        # the files are owner-only (umask 077)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(out_dir, "data", NAMES[0])).st_mode) & 0o077, 0)


class Static(unittest.TestCase):
    def test_wrapper_pins_are_the_helpers_and_the_committed_records(self):
        text = open(WRAPPER).read()
        for var, path in (("REMOTE_SHA", REMOTE), ("VERIFY_SHA", VERIFY), ("FENCE_SHA", FENCE)):
            self.assertIn("%s=%s\n" % (var, sha(open(path, "rb").read())), text)
        blobs = [subprocess.run(["git", "-C", REPO, "rev-parse", "origin/main:" + p], stdout=subprocess.PIPE,
                                check=True).stdout.decode().strip() for p in PIN_PATHS]
        self.assertIn("PIN_BLOBS=(%s)\n" % " ".join(blobs), text)

    def test_the_real_pins_are_the_four_recorded_shas_and_agree(self):
        nd = real_pin(PIN_PATHS[0]).decode()
        f1 = real_pin(PIN_PATHS[1]).decode()
        c3, c4 = json.loads(real_pin(PIN_PATHS[2])), json.loads(real_pin(PIN_PATHS[3]))
        rows = dict(ln.split("  ")[::-1] for ln in (nd + f1).splitlines() if ln)
        self.assertEqual(rows["3d/p3.npz"], c3["product_sha256"])
        self.assertEqual(rows["4d/p4.npz"], c4["product_sha256"])
        self.assertEqual(rows["new/xsec_3d_p3.root"], c3["out_sha256"])
        self.assertEqual(rows["new/xsec_4d_p4.root"], c4["out_sha256"])
        for h, prefix in ((c3["product_sha256"], "8bc7e2d3"), (c4["product_sha256"], "2a18599f"),
                          (c3["out_sha256"], "c16b622b"), (c4["out_sha256"], "ece4055e")):
            self.assertTrue(h.startswith(prefix), h)
        sys.path.insert(0, HERE)
        import re1f_verify
        sys.path.pop(0)
        for c, d in ((c3, 3), (c4, 4)):   # the verifier's predicates hold on the committed records
            self.assertEqual(c["dim"], d)
            self.assertIs(c["readback_bitwise"], True)
            self.assertEqual(c["product"], re1f_verify.BASE + "%dd/p%d.npz" % (d, d))

    def test_the_sender_writes_only_the_hashed_bytes(self):
        text = open(WRAPPER).read()
        m = re.search(r"^SEND='(.*?)'$", text, re.S | re.M)
        self.assertIsNotNone(m)
        src = m.group(1)
        good = subprocess.run([sys.executable, "-I", "-c", src, REMOTE, sha(open(REMOTE, "rb").read())],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(good.returncode, 0)
        self.assertEqual(good.stdout, open(REMOTE, "rb").read())
        bad = subprocess.run([sys.executable, "-I", "-c", src, REMOTE, "0" * 64], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE)
        self.assertEqual(bad.returncode, 9)
        self.assertEqual(bad.stdout, b"")
        self.assertIn('python3 -I -c "$SEND" "$REMOTE" "$REMOTE_SHA"', text)
        self.assertIn('> "$OUT/sent_remote.py" 2> "$OUT/send.err"', text)
        self.assertIn('< "$OUT/sent_remote.py" > "$OUT/fetch.tar"', text)
        self.assertNotIn("hash-object", "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#")))

    def test_name_lists_agree(self):
        sys.path.insert(0, HERE)
        import re1f_verify
        sys.path.pop(0)
        self.assertEqual(re1f_verify.EXPECTED, NAMES)
        self.assertEqual(re1f_verify.BASE, BASE + "/")
        import ast
        tree = ast.parse(open(REMOTE).read())
        names = [ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "NAMES"]
        self.assertEqual(names, [NAMES])
        self.assertIn("BASE=%s\n" % BASE, open(WRAPPER).read())

    def test_fence_is_center2d_fence_byte_for_byte(self):
        c = subprocess.run(["git", "-C", REPO, "show", "origin/main:docs/orchestration/state/measurement-paper/"
                            "5d-community-20261024/fd/center2d-v2-20261128/center2d_fence.py"],
                           stdout=subprocess.PIPE, check=True).stdout
        self.assertEqual(open(FENCE, "rb").read(), c)

    def test_no_signals_traps_or_cluster_writes(self):
        w = open(WRAPPER).read()
        code = "\n".join(l for l in w.splitlines() if not l.lstrip().startswith("#"))
        for bad in ("trap ", "kill ", "sbatch", "scp ", "rsync", "mkdir -p", " rm ", "rm -"):
            self.assertNotIn(bad, code, bad)
        import ast
        tree = ast.parse(open(REMOTE).read())
        imported = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        self.assertEqual(imported, {"hashlib", "io", "os", "socket", "stat", "sys", "tarfile", "time"})
        attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        for bad in ("O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND", "kill", "killpg", "mkdir", "makedirs",
                    "unlink", "remove", "rename", "replace", "rmdir", "utime", "chmod", "system", "popen"):
            self.assertNotIn(bad, attrs, bad)
        calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertNotIn("open", calls, "a builtin open() in the reader")


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
