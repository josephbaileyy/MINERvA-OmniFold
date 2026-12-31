"""send_weights.py and read_home.py on made-up files, and the launcher against a stand-in for ssh. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/weights-home-20261231/tests/test_weights_home.py
"""
import ast
import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path[:0] = [str(REPO / "docs/orchestration/fleet-power"), str(PKG)]
import fleet_test_support as fts  # noqa: E402
import mk_connect as mk  # noqa: E402
import read_home as rh  # noqa: E402

TOKEN = "ACK-COV2D-T1"
PUB = (0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5)
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Sent(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="weights-home-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.raw = np.random.default_rng(1).bytes(2 * (3 << 20) + 100)                      # three lines
        self.f = self.d / "data_b-_j-.w.npz"
        self.f.write_bytes(self.raw)

    def send(self, *args, src=None):
        """As at NERSC: the program on stdin, python3 -I -B -."""
        return subprocess.run([sys.executable, "-I", "-B", "-", *map(str, args)], input=src or (PKG / "send_weights.py").read_text(), capture_output=True, text=True, timeout=60)

    def write(self, text, target=None, folder="new"):
        """read_home.py write, in a copy of the package whose fixed file is the made-up one."""
        pkg, out = self.d / "pkg", self.d / "s.out"
        pkg.mkdir(exist_ok=True)
        shutil.copy(PKG / "read_home.py", pkg)
        (pkg / "mk_connect.py").write_text(f"TARGET = {target or (str(self.f), len(self.raw), sha(self.raw))!r}\n")
        out.write_text(text)
        return subprocess.run([sys.executable, "-I", "-B", str(pkg / "read_home.py"), "write", str(out), str(self.d / folder)], capture_output=True, text=True, timeout=60)

    def test_there_and_back(self):
        r = self.send(self.f, len(self.raw), sha(self.raw))
        self.assertEqual((r.returncode, r.stderr, len(r.stdout.splitlines())), (0, "", 5))
        w = self.write(r.stdout)
        self.assertEqual((w.returncode, w.stderr), (0, ""), w.stdout)
        self.assertEqual((self.d / "new" / self.f.name).read_bytes(), self.raw)
        self.assertNotEqual(self.write(r.stdout).returncode, 0)                            # the folder is there already: nothing is overwritten

    def test_a_damaged_output_or_another_file_writes_nothing(self):
        text = self.send(self.f, len(self.raw), sha(self.raw)).stdout
        x = text.splitlines(keepends=True)
        other = x[1][:7] + ("A" if x[1][7] != "A" else "B") + x[1][8:]
        for bad in ("".join(x[:-1]), "".join(x[:2] + x[3:]), "".join([x[0], x[2], x[1], *x[3:]]), "".join([x[0], other, *x[2:]]), "note\n" + text, text + "x\n", "STOP no\n", ""):
            r = self.write(bad)
            self.assertEqual((r.returncode, "REFUSED" in r.stdout, r.stderr), (2, True, ""), r.stdout[:300])
        for t in (("/elsewhere", len(self.raw), sha(self.raw)), (str(self.f), 7, sha(self.raw)), (str(self.f), len(self.raw), "0" * 64)):
            self.assertEqual(self.write(text, t).returncode, 2)
        self.assertFalse((self.d / "new").exists())

    def test_the_program_stops_and_sends_nothing(self):
        link, n, good = self.d / "link", len(self.raw), sha(self.raw)
        link.symlink_to(self.f)
        for args, why in (((), "usage"), ((self.f, n), "usage"), (("x.npz", n, good), "usage"), ((self.f, "x", good), "usage"), ((self.f, n, "x"), "usage"), ((self.d / "none", n, good), "O_NOATIME"),
                          ((link, n, good), "O_NOATIME"), ((self.d, n, good), "regular file"), ((self.f, n + 1, good), "regular file"), ((self.f, n, "0" * 64), "other contents")):
            with self.subTest(why=why, args=args):
                r = self.send(*args)
                self.assertEqual((r.returncode, r.stderr, len(r.stdout.splitlines())), (3, "", 1), r.stdout[:300])
                self.assertRegex(r.stdout, "^STOP .*" + why)

    def test_a_file_that_changes_stops_it(self):
        src = (PKG / "send_weights.py").read_text().replace("raw = f.read(size + 1)\n", "raw = f.read(size + 1)\n        os.utime(path, (1, 1))\n", 1)
        r = self.send(self.f, len(self.raw), sha(self.raw), src=src)
        self.assertEqual((r.returncode, len(r.stdout.splitlines())), (3, 1))
        self.assertIn("changed while it was read", r.stdout)

    def test_one_open_and_always_noatime(self):
        src = (PKG / "send_weights.py").read_text()
        self.assertEqual(re.findall(r"\bopen\([^)]*\)", src), ["open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)"])
        self.assertEqual(re.findall(r"fdopen\([^)]*\)", src), ['fdopen(fd, "rb")'])
        ast.parse(src, feature_version=(3, 6))                                              # a login node's /usr/bin/python3
        for word in ("import subprocess", "import numpy", "os.system", "O_WRONLY", "O_CREAT", "os.write", ".write(", ":=", "listdir", "glob"):
            self.assertNotIn(word, src)


class Checked(unittest.TestCase):
    """The check at home, on made-up events whose cross section is known."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="weights-home-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(2)
        i, k = rng.integers(0, 14, 60000), rng.integers(0, 16, 60000)
        pt, pz = np.array(PUB), np.array(rh.PZ, float)
        self.pt = (pt[i] + rng.uniform(.02, .98, i.size) * np.diff(pt)[i]).astype(np.float32)
        self.pz = (pz[k] + rng.uniform(.02, .98, k.size) * np.diff(pz)[k]).astype(np.float32)
        self.w = rng.uniform(.5, 1.5, i.size).astype(np.float32)
        self.our = np.histogram2d(self.pt.astype(float), self.pz.astype(float), [rh.OUR_PT, pz], weights=self.w.astype(float))[0]      # numpy's own way of binning
        self.pub = np.histogram2d(self.pt.astype(float), self.pz.astype(float), [pt, pz], weights=self.w.astype(float))[0]
        self.c = 3e-45

    def check(self, w=None, product=None, values=None, pt=None, digest=None, rows=None, dtype=np.float32):
        w = np.asarray(self.w if w is None else w, dtype)
        np.savez(self.d / "w.npz", w=w)
        np.savez(self.d / "table.npz", truth_pt=self.pt if pt is None else pt, truth_pz=self.pz)
        area = np.outer(np.diff(rh.OUR_PT), np.diff(rh.PZ))
        np.savez(self.d / "product.npz", xsec_flat=((self.c * self.our / area) if product is None else product).ravel())
        x = self.c * self.pub / np.outer(np.diff(PUB), np.diff(rh.PZ)) if values is None else values
        with open(self.d / "values.csv", "w", newline="") as f:
            o = csv.writer(f)
            o.writerow(["cell_id", "pt_lo_GeV/c", "pt_hi_GeV/c", "ppar_lo_GeV/c", "ppar_hi_GeV/c", rh.VALUE])
            for n in (range(19, 224) if rows is None else rows):
                i, k = divmod(n, 16)
                o.writerow([n, PUB[i], PUB[i + 1], rh.PZ[k], rh.PZ[k + 1], repr(float(x[i, k]))])
        args = [f"--{k}={self.d / v}" for k, v in (("weights", "w.npz"), ("table", "table.npz"), ("product", "product.npz"), ("values", "values.csv"))]
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "read_home.py"), "check", *args, "--w-sha256", digest or sha(w.tobytes())], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stderr, "")
        return r.returncode, [x[5:] for x in r.stdout.splitlines() if x.startswith("BAD")], r.stdout

    def test_good(self):
        rc, bad, text = self.check()
        self.assertEqual((rc, bad, text.count("OK  ")), (0, [], 5), text)
        self.assertNotIn("e-45", text)                                                      # no value is printed

    def test_what_is_wrong_is_named(self):
        area = np.outer(np.diff(rh.OUR_PT), np.diff(rh.PZ))
        x, y = self.c * self.our / area, self.c * self.pub / np.outer(np.diff(PUB), np.diff(rh.PZ))
        x2, y2, w2 = x.copy(), y.copy(), self.w.copy()
        x2[3, 4] *= 1 + 3e-6
        y2[13, 15] *= 1 - 3e-6
        w2[5] *= 1.5
        moved = self.pt.copy()
        moved[7] += .1                                                                      # one event in another bin
        for args, what in ((dict(product=x2), ["one number"]), (dict(values=y2), ["the central values"]), (dict(values=y * 1.00001), ["the central values"]), (dict(w=w2), ["one number", "the central values"]),
                           (dict(pt=moved), ["one number", "the central values"]), (dict(digest="0" * 64), ["the digest"]), (dict(pt=self.pt[:-1]), ["one weight for each row"])):
            with self.subTest(what=what):
                rc, bad, text = self.check(**args)
                self.assertEqual((rc, [b.startswith(a) for a, b in zip(what, bad)], len(bad)), (1, [True] * len(what), len(what)), text)
        w2[5] = -1
        self.assertEqual(self.check(w=w2)[1], ["finite, none below zero"])
        for args in (dict(rows=range(18, 224)), dict(dtype=np.float64)):
            self.assertEqual(self.check(**args)[0], 2)

    def test_the_bins_edges(self):
        x = np.array([-1e-9, 0, .0699, .25, 2.5, 4.5, 4.6], np.float64)
        self.assertEqual(rh.index(x, np.array(rh.OUR_PT, float)).tolist(), [-1, 0, 0, 3, 13, 13, -1])      # the lower edge is inside, the upper one isn't, but for the last

    def on_an_edge(self, value, i, more=1, elsewhere=1.0):
        """The unfolding had ``more`` times the weight of the event at ``value`` on the other side of that edge, between our bins i - 1 and i. Its published values carry
        our bins' own numbers, as version 2's do. ``elsewhere``: a factor for another bin."""
        pt = self.pt.copy()
        pt[0] = value
        x, z, w, area = pt.astype(float), self.pz.astype(float), self.w.astype(float), np.outer(np.diff(rh.OUR_PT), np.diff(rh.PZ))
        k = int(np.searchsorted(rh.PZ, self.pz[0], side="right")) - 1
        fine = np.histogram2d(x, z, [rh.OUR_PT, rh.PZ], weights=w)[0]
        moved = fine.copy()
        moved[i - 1, k] += more * w[0]
        moved[i, k] -= more * w[0]
        moved[9, 9] *= elsewhere
        own = (moved / fine)[np.searchsorted(rh.OUR_PT, x, side="right") - 1, np.searchsorted(rh.PZ, z, side="right") - 1]
        pub = np.histogram2d(x, z, [PUB, rh.PZ], weights=w * own)[0]
        return self.check(pt=pt, product=self.c * moved / area, values=self.c * pub / np.outer(np.diff(PUB), np.diff(rh.PZ)))

    def test_an_event_on_an_edge(self):
        """Allowed for the bins it touches, and only for the size of an event."""
        for value, i in ((.15, 2), (.07, 1), (.25, 3)):                                     # edges of both grids, and one of ours alone
            rc, bad, text = self.on_an_edge(np.float32(value), i)
            self.assertEqual((rc, bad), (0, []), text)
            self.assertIn("2 bins touch an event on an edge", text)
            self.assertEqual(text.count(" 0 bins above it"), 0, text)                       # both results differ by more than LIMIT there
            self.assertEqual([b[:10] for b in self.on_an_edge(np.float32(value), i, more=9)[1]], ["one number", "the centra"])
            self.assertEqual([b[:10] for b in self.on_an_edge(np.float32(value), i, elsewhere=1 + 1e-5)[1]], ["one number", "the centra"])


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("weightshome-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "send_weights.py", self.pkg)
        src = (PKG / "connect_weights_home.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.con = self.pkg / "connect_weights_home.sh"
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
        for rc, *args in ((3, "0" * 64, TOKEN, "look"), (2, self.sha, "nope", "look"), (3, self.sha, "ACK-COV2D-T2", "look"), (2, self.sha, TOKEN), (2, self.sha, TOKEN, "submit"),
                          (2, self.sha, TOKEN, "look", "/x"), (2, self.sha, TOKEN, "look", "--check-only", "x"), (0, self.sha, TOKEN, "look", "--check-only")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertIn("check-only: no connect made", r.stdout)
        self.assertEqual(self.go(self.sha, TOKEN, "look", T_CERT="1700").returncode, 4)     # 900 s for the step and 900 s to spare
        (self.d / "NERSC-STOP").touch()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        (self.d / "window.lock").unlink()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.pkg / "send_weights.py").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connection_with_the_fixed_command(self):
        for rc in (0, 3):
            (self.d / "ssh.log").unlink(missing_ok=True)
            shutil.rmtree(self.d / "out", ignore_errors=True)
            r = self.go(self.sha, TOKEN, "look", T_RC=str(rc))
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            (line,) = (self.d / "ssh.log").read_text().splitlines()
            self.assertTrue(line.endswith(" saul.nersc.gov exec timeout -k 30 600 nice -n 19 /usr/bin/python3 -I -B - /global/cfs/cdirs/m3246/josephrb/unfold2d-20261226/fv2d-central-20261228T145151Z/"
                                          "data_b-_j-.w.npz 131399588 eac8434105b75f47e29d54929c7a0df31d63397bc179649740626dde2395cccc"), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "send_weights.py").read_bytes())
            self.assertNotIn("remote", r.stdout.replace("remote-commands", ""))             # its output is kept, not shown
            (out,) = (self.d / "out").iterdir()
            self.assertEqual((out / "s.out").read_text(), "remote\n")


class Committed(unittest.TestCase):
    def test_the_launcher_is_the_generators(self):
        self.assertEqual((PKG / "connect_weights_home.sh").read_bytes(), mk.connect())


if __name__ == "__main__":
    unittest.main()
