"""bkg_look.py on made-up files, and its launcher against a stand-in for ssh. Nothing connects anywhere.

    python3 -B docs/orchestration/state/v2-20261130/bkg-same-events-20261223/tests/test_bkg_look.py
"""
import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[4]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Program(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="bkg-look-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(1)
        self.a = {"bkg_reco": rng.random((7, 5)).astype("f4"), "bkg_w": rng.random(7), "bkg_nd": np.arange(7), "meta": np.array("secret-meta")}

    def file(self, name="f.npz", save=np.savez_compressed, **edit):
        p = self.d / name
        save(p, **{k: v for k, v in {**self.a, **edit}.items() if v is not None})
        return p

    def run_on(self, p, want=None):
        """As at NERSC: the program on stdin, python3 -I -B -."""
        want = want or sha(Path(p).read_bytes())
        return subprocess.run([sys.executable, "-I", "-B", "-", str(p), want], input=(PKG / "bkg_look.py").read_text(), capture_output=True, text=True, timeout=60)

    def arrays(self, r):
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return [x for x in r.stdout.splitlines() if x.startswith("array ")]

    def test_the_whole_output(self):
        p = self.file()
        r = self.run_on(p)
        w, x = self.a["bkg_w"], self.a["bkg_reco"]
        self.assertEqual(r.stdout.splitlines(), [
            "during the read: access, modification and change time and size unchanged", f"file sha256={sha(p.read_bytes())} bytes={p.stat().st_size}",
            f"array bkg_reco shape=(7, 5) dtype=<f4 order=C sha256={sha(x.tobytes())}",
            f"array bkg_w shape=(7,) dtype=<f8 order=C sha256={sha(w.tobytes())}",
            "joined and sorted: rows=7 sha256=" + sha(b"".join(sorted(x[i].tobytes() + w[i].tobytes() for i in range(7)))), "DONE"])

    def test_same_arrays_in_different_files(self):
        """What the step asks: another compression and other members change the file's sha256 and nothing else; one changed event changes its array's."""
        p, q = self.file(), self.file("g.npz", np.savez, meta=np.array("other"), bkg_nd=None)
        self.assertNotEqual(sha(p.read_bytes()), sha(q.read_bytes()))
        self.assertEqual(self.arrays(self.run_on(p)), self.arrays(self.run_on(q)))
        for name in ("bkg_reco", "bkg_w"):
            v = self.a[name].copy()
            v.flat[3] = np.nextafter(v.flat[3], 9, dtype=v.dtype)
            got, was = self.arrays(self.run_on(self.file("h.npz", **{name: v}))), self.arrays(self.run_on(p))
            self.assertEqual([a != b for a, b in zip(got, was)], [name == "bkg_reco", name == "bkg_w"])
        f = self.arrays(self.run_on(self.file("h.npz", bkg_reco=np.asfortranarray(self.a["bkg_reco"]))))
        self.assertIn(" order=F ", f[0])

    def test_the_same_events_in_another_order(self):
        def last(**edit):
            r = self.run_on(self.file("h.npz", **edit))
            arrays = self.arrays(r)
            return arrays, r.stdout.splitlines()[-2]
        x, w = self.a["bkg_reco"], self.a["bkg_w"]
        o = np.random.default_rng(2).permutation(7)
        self.assertFalse((o == np.arange(7)).all())
        was, now = last(), last(bkg_reco=x[o], bkg_w=w[o])
        self.assertTrue(was[0][0] != now[0][0] and was[0][1] != now[0][1])
        self.assertEqual(was[1], now[1])
        self.assertNotEqual(was[1], last(bkg_w=w[o])[1])                       # the weights belong to other events
        self.assertNotEqual(was[1], last(bkg_reco=x[:6], bkg_w=w[:6])[1])
        self.assertNotEqual(was[1], last(bkg_w=np.r_[w[:6], np.nextafter(w[6], 9)])[1])
        for edit in (dict(bkg_w=w[:6]), dict(bkg_reco=np.asfortranarray(x)), dict(bkg_reco=x[:0], bkg_w=w[:0]), dict(bkg_reco=np.float32(1))):
            self.assertIn("not computed", last(**edit)[1])

    def test_stops(self):
        p = self.file()
        link = self.d / "link.npz"
        link.symlink_to(p)
        junk = self.d / "junk.npz"
        junk.write_bytes(b"no zip")
        broken = self.d / "broken.npz"                                          # a member's bytes don't match the zip's CRC
        self.file("broken.npz", np.savez)
        raw = bytearray(broken.read_bytes())
        raw[raw.index(self.a["bkg_w"].tobytes())] ^= 1
        broken.write_bytes(raw)
        short = self.d / "short.npz"                                            # a header that promises more than there is
        with zipfile.ZipFile(p) as z, zipfile.ZipFile(short, "w") as y:
            for n in z.namelist():
                y.writestr(n, z.read(n)[:-8] if n == "bkg_w.npy" else z.read(n))
        for q, want, why in ((p, "0" * 64, "not the recorded file"), (p, "x", "usage"), (self.d / "none.npz", "0" * 64, "O_NOATIME"), (link, "0" * 64, "O_NOATIME"),
                             (self.d, "0" * 64, "regular file"), (junk, None, "BadZipFile"), (broken, None, "BadZipFile"), (short, None, "the header says"),
                             (self.file("a.npz", bkg_w=None), None, "KeyError"), (self.file("o.npz", bkg_w=np.array([{}])), None, "plain array")):
            with self.subTest(why=why):
                r = self.run_on(q, want)
                self.assertEqual((r.returncode, r.stderr), (3, ""), r.stdout)
                self.assertRegex(r.stdout, "STOP .*" + why)
                self.assertNotRegex(r.stdout, "(?m)^array ")
                self.assertNotIn("DONE", r.stdout)

    def test_a_moved_time_stops(self):
        """A fake fstat: the second look sees another access time."""
        p = self.file()
        src = (PKG / "bkg_look.py").read_text().replace("import zipfile\n", """import zipfile
real, seen = os.fstat, []
class Moved:
    def __init__(self, s): self.s = s
    def __getattr__(self, k): return getattr(self.s, k) + (k == "st_atime_ns")
def fstat(fd):
    seen.append(1)
    return Moved(real(fd)) if len(seen) == 2 else real(fd)
os.fstat = fstat
""", 1)
        r = subprocess.run([sys.executable, "-I", "-B", "-", str(p), sha(p.read_bytes())], input=src, capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stderr), (3, ""), r.stdout)
        self.assertIn("CHANGED: st_atime_ns", r.stdout)
        self.assertNotIn("sha256=", r.stdout)

    def test_one_open_and_always_noatime(self):
        src = (PKG / "bkg_look.py").read_text()
        self.assertEqual(re.findall(r"open\([^)]*\)", src), ["open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)"])
        ast.parse(src, feature_version=(3, 6))                                  # a login node's /usr/bin/python3 (cov2d, 2026-12-10)
        for word in ("import subprocess", "import numpy", "os.system", "O_WRONLY", "O_CREAT", "os.write", ".write(", ":="):
            self.assertNotIn(word, src)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("bkglook-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "bkg_look.py", self.pkg)
        src = (PKG / "connect_bkg_look.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.con = self.pkg / "connect_bkg_look.sh"
        self.con.write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.con.read_bytes())
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        self.fake("pmset", "echo \"Now drawing from 'AC Power'\"")
        self.fake("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        self.fake("ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def fake(self, name, body):
        (self.d / "bin").mkdir(exist_ok=True)
        (self.d / "bin" / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.d / "bin" / name).chmod(0o755)

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.con), *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                              env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        for rc, *args in ((3, "0" * 64, TOKEN, "look"), (2, self.sha, "nope", "look"), (3, self.sha, "ACK-COV2D-T2", "look"), (2, self.sha, TOKEN), (2, self.sha, TOKEN, "login"),
                          (2, self.sha, TOKEN, "look", "/x"), (2, self.sha, TOKEN, "look", "--check-only", "x"), (0, self.sha, TOKEN, "look", "--check-only")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertIn("check-only: no connect made", r.stdout)
        self.assertEqual(self.go(self.sha, TOKEN, "look", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        r = self.go(self.sha, TOKEN, "look")
        self.assertEqual((r.returncode, "no new NERSC step" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.d / "window.lock").unlink()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.pkg / "bkg_look.py").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connection_with_the_fixed_command(self):
        for rc in (0, 3):
            (self.d / "ssh.log").unlink(missing_ok=True)
            shutil.rmtree(self.d / "out", ignore_errors=True)
            r = self.go(self.sha, TOKEN, "look", T_RC=str(rc))
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            (line,) = (self.d / "ssh.log").read_text().splitlines()
            self.assertTrue(line.endswith(" saul.nersc.gov exec timeout -k 30 300 nice -n 19 /usr/bin/python3 -I -B - "
                                          "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "bkg_look.py").read_bytes())
            self.assertNotIn("remote", r.stdout.replace("remote-commands", ""))                 # its output is kept, not shown
            (out,) = (self.d / "out").iterdir()
            self.assertEqual((out / "s.out").read_text(), "remote\n")


class Committed(unittest.TestCase):
    def test_the_launcher_is_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_connect.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
