"""period_look.py and read_look.py on made-up files, and the launcher against a stand-in for ssh. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/period-truth-20261229/tests/test_period_look.py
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
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
FOLDER = "/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z/out"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Programs(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="period-look-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(1)
        self.a = {p: {"denom_nd": rng.random((3, 4)) * 1e5, "edges_0": np.arange(4.), "edges_1": np.arange(5.), "nedges": np.array(2), "flux": rng.random(3) + 1,
                      "data_pot": np.array(1e20 * i), "n_nucleons": np.array(3e30), "w_truth": rng.random(9000), "axes": np.array([], dtype=object)}
                  for i, p in enumerate(("PA", "PB", "PC"), 1)}

    def file(self, p, **edit):
        path = self.d / f"period_{p}_2v.npz"
        np.savez_compressed(path, **{k: v for k, v in {**self.a[p], **edit}.items() if v is not None})
        return path

    def look(self, *args, src=None):
        """As at NERSC: the program on stdin, python3 -I -B -."""
        return subprocess.run([sys.executable, "-I", "-B", "-", *map(str, args)], input=src or (PKG / "period_look.py").read_text(), capture_output=True, text=True, timeout=60)

    def all_three(self, **edits):
        paths = [self.file(p, **edits.get(p, {})) for p in ("PA", "PB", "PC")]
        r = self.look(*(x for p in paths for x in (p, sha(p.read_bytes()))))
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        return r.stdout

    def read(self, text, name="new", table=None):
        """In a copy of the package beside a made-up table of files."""
        out = self.d / (name + ".out")
        out.write_text(text)
        for x in ("pkg", "inputs2d-20261226"):
            (self.d / x).mkdir(exist_ok=True)
        shutil.copy(PKG / "read_look.py", self.d / "pkg")
        if table is None:
            table = [f"{f}\t{f.stat().st_size}\t{sha(f.read_bytes())}" for f in sorted(self.d.glob("period_P?_2v.npz"))]
        (self.d / "inputs2d-20261226/products.tsv").write_text("\n".join(["path\tbytes\tsha256", *table]) + "\n")
        return subprocess.run([sys.executable, "-I", "-B", str(self.d / "pkg/read_look.py"), str(out), str(self.d / name)], capture_output=True, text=True, timeout=60)

    def test_there_and_back(self):
        text = self.all_three()
        r = self.read(text)
        self.assertEqual((r.returncode, r.stderr, r.stdout.count("OK  "), "BAD" in r.stdout), (0, "", 18, False), r.stdout)
        for p in self.a:
            with np.load(self.d / "new" / f"period_{p}_truth.npz", allow_pickle=False) as z:
                self.assertEqual(sorted(z.files), sorted(["denom_nd", "edges_0", "edges_1", "nedges", "flux", "data_pot", "n_nucleons", "source", "source_sha256"]))
                for k in z.files[:7]:
                    self.assertEqual((z[k].dtype, z[k].shape, z[k].tobytes()), (self.a[p][k].dtype, self.a[p][k].shape, self.a[p][k].tobytes()), k)
                self.assertEqual(str(z["source_sha256"]), sha((self.d / f"period_{p}_2v.npz").read_bytes()))
        self.assertNotIn("w_truth", text)
        self.assertNotIn(repr(float(self.a["PA"]["denom_nd"][0, 0]))[:8], text + r.stdout)
        self.assertNotEqual(self.read(text).returncode, 0)                     # the folder is there already: nothing is overwritten

    def test_a_bad_table_writes_nothing(self):
        a = self.a["PB"]
        minus = a["denom_nd"].copy()
        minus[1, 1] = -1
        for edit, what in ((dict(denom_nd=a["denom_nd"].T.copy("C"), flux=np.ones(4)), "fits its bin edges"), (dict(edges_0=a["edges_0"] + 1), "the edges rise"), (dict(denom_nd=minus), "counts finite"),
                           (dict(flux=a["flux"] * np.nan), "flux, exposure"), (dict(data_pot=np.array(0.)), "flux, exposure"), (dict(n_nucleons=np.array(2e30)), "number of nucleons the same"),
                           (dict(flux=np.ones(4)), "one flux value"), (dict(flux=np.array(1.)), "one flux value"), (dict(data_pot=np.ones(3)), "one flux value")):
            with self.subTest(what=what):
                r = self.read(self.all_three(PB=edit))
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual([re.search(what, x) is not None for x in r.stdout.splitlines() if x.startswith("BAD")], [True])
                self.assertFalse((self.d / "new").exists())

    def test_a_damaged_output_writes_nothing(self):
        text = self.all_three()
        rows = text.splitlines(keepends=True)
        other = re.sub(r"sha256=[0-9a-f]{64} npy", "sha256=" + "0" * 64 + " npy", text, count=1)
        for bad in ("".join(rows[:-1]), "".join(rows[:3] + rows[4:]), "".join(rows[:2] + rows[1:]), "".join(rows[8:]), "note\n" + text, other):
            r = self.read(bad)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("ValueError", r.stderr)
            self.assertFalse((self.d / "new").exists())

    def test_other_files_than_the_tables_write_nothing(self):
        text = self.all_three()
        rows = [[str(f), str(f.stat().st_size), sha(f.read_bytes())] for f in sorted(self.d.glob("period_P?_2v.npz"))]
        for i, other in ((0, "/elsewhere/period_PB_2v.npz"), (1, "7"), (2, "0" * 64)):
            table = [list(x) for x in rows]
            table[1][i] = other
            r = self.read(text, table=["\t".join(x) for x in table])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("isn't in the table of files", r.stderr)
            self.assertFalse((self.d / "new").exists())
        self.assertEqual(self.read(text, table=["\t".join(x) for x in rows]).returncode, 0)

    def test_the_look_stops(self):
        p = self.file("PA")
        good, link, junk = sha(p.read_bytes()), self.d / "link.npz", self.d / "junk.npz"
        link.symlink_to(p)
        junk.write_bytes(b"no zip")
        big, missing, objects = self.d / "big.npz", self.d / "missing.npz", self.d / "objects.npz"
        np.savez(big, **{**self.a["PA"], "denom_nd": np.zeros(9000)})
        np.savez(missing, **{k: v for k, v in self.a["PA"].items() if k != "flux"})
        np.savez(objects, **{**self.a["PA"], "flux": np.array([{}])})
        for args, why in (((p, "0" * 64), "not the recorded"), ((), "usage"), ((p,), "usage"), (("x.npz", good), "usage"), ((p, "x"), "usage"), ((self.d / "none", good), "O_NOATIME"),
                          ((link, good), "O_NOATIME"), ((self.d, good), "regular file"), ((junk, sha(b"no zip")), "BadZipFile"), ((big, sha(big.read_bytes())), "more than 20000"),
                          ((missing, sha(missing.read_bytes())), "KeyError"), ((objects, sha(objects.read_bytes())), "plain array"), ((p, good, p, "0" * 64), "not the recorded")):
            with self.subTest(why=why):
                r = self.look(*args)
                self.assertEqual((r.returncode, r.stderr), (3, ""), r.stdout)
                self.assertRegex(r.stdout, "STOP .*" + why)
                self.assertNotIn("DONE", r.stdout)

    def test_a_moved_time_stops(self):
        """A stand-in for fstat: the last look sees another access time."""
        p = self.file("PA")
        src = (PKG / "period_look.py").read_text().replace("import zipfile\n", """import zipfile
real = os.fstat
class Moved:
    def __init__(self, s): self.s = s
    def __getattr__(self, k): return getattr(self.s, k) + (k == "st_atime_ns")
seen = []
def fstat(fd):
    seen.append(1)
    return real(fd) if len(seen) == 1 else Moved(real(fd))
os.fstat = fstat
""", 1)
        r = self.look(p, sha(p.read_bytes()), src=src)
        self.assertEqual((r.returncode, r.stderr), (3, ""), r.stdout)
        self.assertIn("changed while it was read: st_atime_ns", r.stdout)
        self.assertNotIn("array ", r.stdout)

    def test_one_open_and_always_noatime(self):
        src = (PKG / "period_look.py").read_text()
        self.assertEqual(re.findall(r"\bopen\([^)]*\)", src), ["open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)"])
        self.assertEqual(re.findall(r"fdopen\([^)]*\)", src), ['fdopen(fd, "rb")'])
        ast.parse(src, feature_version=(3, 6))                                  # a login node's /usr/bin/python3
        for word in ("import subprocess", "import numpy", "os.system", "O_WRONLY", "O_CREAT", "os.write", ".write(", ":="):
            self.assertNotIn(word, src)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("periodlook-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "period_look.py", self.pkg)
        src = (PKG / "connect_period_look.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.con = self.pkg / "connect_period_look.sh"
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
        self.assertEqual(self.go(self.sha, TOKEN, "look", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").touch()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "NERSC-STOP").unlink()
        (self.d / "window.lock").unlink()
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        (self.pkg / "period_look.py").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connection_with_the_fixed_command(self):
        products = {x.split("\t")[0]: x.split("\t")[2] for x in (PKG.parent / "inputs2d-20261226/products.tsv").read_text().splitlines()[1:]}
        files = " ".join(f"{p} {products[p]}" for p in (f"{FOLDER}/period_{x}_2v.npz" for x in ("PA", "PB", "PC")))
        for rc in (0, 3):
            (self.d / "ssh.log").unlink(missing_ok=True)
            shutil.rmtree(self.d / "out", ignore_errors=True)
            r = self.go(self.sha, TOKEN, "look", T_RC=str(rc))
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            (line,) = (self.d / "ssh.log").read_text().splitlines()
            self.assertTrue(line.endswith(f" saul.nersc.gov exec timeout -k 30 300 nice -n 19 /usr/bin/python3 -I -B - {files}"), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "period_look.py").read_bytes())
            self.assertNotIn("remote", r.stdout.replace("remote-commands", ""))                 # its output is kept, not shown
            (out,) = (self.d / "out").iterdir()
            self.assertEqual((out / "s.out").read_text(), "remote\n")


class Committed(unittest.TestCase):
    def test_the_launcher_is_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_connect.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
