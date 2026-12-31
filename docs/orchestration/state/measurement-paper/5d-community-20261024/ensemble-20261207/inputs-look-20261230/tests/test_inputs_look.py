"""inputs_look.py and read_inputs_look.py on made-up files, and the launcher against a stand-in for ssh. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-look-20261230/tests/test_inputs_look.py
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

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

TOKEN = "ACK-COV2D-T1"
SRC = (PKG / "inputs_look.py").read_text()
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


class Programs(unittest.TestCase):
    """Six made-up files with a list of their own, looked at and read as the real ones will be."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="inputs-look-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.f = [self.d / f"f{i}.npy" for i in range(6)]
        for i, p in enumerate(self.f):
            p.write_bytes(bytes([i]) * (9_000_000 if i == 1 else 1000 + i))
            os.utime(p, (1_790_000_000 + i, 1_795_000_000 + i))
        self.rows = [["runs" if i < 4 else "samples", str(p), str(p.stat().st_size) if i != 2 else "-", sha(p.read_bytes()) if i != 0 else sha(bytes([0]) * 1000)] for i, p in enumerate(self.f)]
        for i, p in enumerate(self.f):
            os.utime(p, (1_790_000_000 + i, 1_795_000_000 + i))
        pkg = self.d / "pkg"
        pkg.mkdir()
        shutil.copy(PKG / "read_inputs_look.py", pkg)
        self.table()

    def table(self):
        with open(self.d / "pkg/files.tsv", "w") as f:
            f.write("number\tuse\tbytes\tsha256\tpath\trecorded_in\n" + "".join(f"{i}\t{u}\t{n}\t{s}\t{p}\twhere\n" for i, (u, p, n, s) in enumerate(self.rows, 1)))
        self.text = "".join(f"{i} {n} {s} {p}\n" for i, (_, p, n, s) in enumerate(self.rows, 1))

    def look(self, text=None, src=SRC, args=()):
        """As at NERSC: the program with its list on stdin, python3 -I -B -."""
        src = src.replace('LIST = ""', f'LIST = """{self.text if text is None else text}"""', 1)
        return subprocess.run([sys.executable, "-I", "-B", "-", *args], input=src, capture_output=True, text=True, timeout=60)

    def read(self, out):
        (self.d / "s.out").write_text(out)
        return subprocess.run([sys.executable, "-I", "-B", str(self.d / "pkg/read_inputs_look.py"), str(self.d / "s.out")], capture_output=True, text=True, timeout=60)

    def test_all_there(self):
        r = self.look()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], f"LIST files=6 sha256={sha(self.text.encode())}")
        self.assertEqual(lines[1], "S 1 1000 2026-11-18T11:06:40Z 2026-09-21T14:13:20Z")
        self.assertEqual([x.split()[:2] for x in lines[1:7]], [["S", str(i)] for i in range(1, 7)])
        self.assertEqual(sorted(lines[7:13]), [f"H {i} {x[3]} SAME" for i, x in enumerate(self.rows, 1)])
        self.assertEqual(lines[13:], ["DONE listed=6 there=6 other_size=0 same_sum=6 other_sum=0 not_read=0"])
        r = self.read(r.stdout)
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        self.assertIn("ALL 6 FILES ARE THERE AND UNCHANGED", r.stdout)
        self.assertIn("runs: 4 of 4 files there and unchanged, 0.0 GB; last read between 2026-09-21T14:13:20Z and 2026-09-21T14:13:23Z, last changed between 2026-11-18T11:06:40Z and", r.stdout)

    def test_the_last_read_stays(self):
        """The look leaves the time of the last read as it was; an ordinary read here moves it, so the test can tell."""
        self.look()
        self.assertEqual([int(p.stat().st_atime) for p in self.f], [1_790_000_000 + i for i in range(6)])
        self.f[0].read_bytes()
        if int(self.f[0].stat().st_atime) == 1_790_000_000:
            self.skipTest("this file system doesn't record reads")

    def test_what_is_wrong_is_named_and_the_rest_goes_on(self):
        self.f[0].unlink()
        self.f[1].write_bytes(b"\x01" * 8_999_999 + b"\x02")                        # same size, other content
        self.f[2].write_bytes(b"other")                                             # its size isn't recorded
        self.f[3].write_bytes(b"short")
        self.f[4].unlink()
        self.f[4].symlink_to(self.f[5])
        r = self.look()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout)
        for want in ("S 1 MISSING", "S 5 NOT-A-FILE", f"H 2 {sha(self.f[1].read_bytes())} OTHER", f"H 3 {sha(b'other')} OTHER", f"H 4 {sha(b'short')} OTHER", f"H 6 {self.rows[5][3]} SAME",
                     "DONE listed=6 there=4 other_size=1 same_sum=1 other_sum=3 not_read=0"):
            self.assertIn(want, r.stdout.splitlines())
        r = self.read(r.stdout)
        self.assertEqual((r.returncode, r.stderr), (1, ""))
        for i, words in ((0, "MISSING"), (1, "SUM .* OTHER"), (2, "SUM .* OTHER"), (3, f"OTHER SIZE 5, not {self.rows[3][2]}"), (4, "NOT-A-FILE")):
            self.assertRegex(r.stdout, rf"(?m)^{words}: {re.escape(str(self.f[i]))}$")
        self.assertIn("runs: 0 of 4 files", r.stdout)
        self.assertIn("samples: 1 of 2 files", r.stdout)
        self.assertNotIn("ALL ", r.stdout)

    def test_a_refused_file_is_not_read_another_way(self):
        """A stand-in for os.open that refuses O_NOATIME for one file."""
        src = SRC.replace("LOCK = threading.Lock()", """LOCK = threading.Lock()
real = os.open
def refuse(path, flags):
    if path.endswith("f3.npy") and flags & os.O_NOATIME:
        raise PermissionError(1, "Operation not permitted")
    return real(path, flags)
os.open = refuse""", 1)
        r = self.look(src=src)
        self.assertIn("H 4 REFUSED Operation not permitted", r.stdout.splitlines())
        self.assertIn("DONE listed=6 there=6 other_size=0 same_sum=5 other_sum=0 not_read=1", r.stdout)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        r = self.read(r.stdout)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"SUM REFUSED Operation not permitted: {self.f[3]}", r.stdout)

    def test_a_file_that_changes_while_it_is_read(self):
        src = SRC.replace("LOCK = threading.Lock()", """LOCK = threading.Lock()
real, seen = os.fstat, {}
class Moved:
    def __init__(self, s): self.s = s
    def __getattr__(self, k): return getattr(self.s, k) + (k == "st_mtime_ns")
def fstat(fd):
    s = real(fd)
    seen[s.st_ino] = seen.get(s.st_ino, 0) + 1
    return Moved(s) if s.st_size == 1005 and seen[s.st_ino] > 1 else s
os.fstat = fstat""", 1)
        r = self.look(src=src)
        self.assertIn("H 6 CHANGED-WHILE-READ", r.stdout.splitlines())
        self.assertIn("same_sum=5 other_sum=0 not_read=1", r.stdout)
        self.assertEqual(self.read(r.stdout).returncode, 1)

    def test_a_bad_list_stops_before_any_look(self):
        rows = self.text.splitlines(keepends=True)
        for bad in ("", rows[0] + rows[0].replace("1 ", "2 ", 1), rows[1], "".join(rows[:2]) + "\n", rows[0].replace(str(self.d), "relative"), rows[0].replace("/f0", "/../f0"),
                    rows[0].replace("/f0", "/f*"), rows[0].replace(self.rows[0][3], "0" * 63)):
            r = self.look(text=bad)
            self.assertEqual((r.returncode, r.stdout[:5], r.stdout.count("\n"), r.stderr), (3, "STOP ", 1, ""), bad)
        self.assertEqual(self.look(args=["x"]).returncode, 3)

    def test_an_output_that_is_not_whole(self):
        out = self.look().stdout
        rows = out.splitlines(keepends=True)
        for bad in (out[:-20], "".join(rows[:-1]), "".join(rows[:9] + rows[10:]), "".join(rows[:3] + rows[4:]), "".join(rows[1:]), out.replace(rows[0], "LIST files=6 sha256=" + "0" * 64 + "\n"),
                    out.replace("S 1 1000", "S 1 1001"), rows[0] + "note\n" + "".join(rows[1:]), rows[0] + "S 1 MISSING\n" + "".join(rows[1:]), "", out.replace("there=6", "there=5"),
                    "".join(rows[:-1]) + "H 1 REFUSED reason\n" + rows[-1], rows[0] + "S 7 MISSING\n" + "".join(rows[1:]), out.replace(self.rows[4][3] + " SAME", "0" * 64 + " SAME")):
            r = self.read(bad)
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("ALL 6", r.stdout)
            self.assertNotIn("Traceback", r.stderr)

    def test_only_one_way_to_open_and_no_way_to_write(self):
        self.assertEqual(re.findall(r"\bopen\([^)]*\)", SRC), ["open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK)"])
        ast.parse(SRC, feature_version=(3, 6))                                       # a login node's /usr/bin/python3
        for word in ("subprocess", "os.system", "O_WRONLY", "O_RDWR", "O_CREAT", "os.write", "listdir", "scandir", "glob", "walk", "utime", "unlink", "remove", "rename", ":="):
            self.assertNotIn(word, SRC)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("inputslook-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "inputs_look_sent.py", self.pkg)
        src = (PKG / "connect_inputs_look.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.con = self.pkg / "connect_inputs_look.sh"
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
        (self.pkg / "inputs_look_sent.py").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "look").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_one_connection_with_the_fixed_command(self):
        for rc in (0, 3):
            (self.d / "ssh.log").unlink(missing_ok=True)
            shutil.rmtree(self.d / "out", ignore_errors=True)
            r = self.go(self.sha, TOKEN, "look", T_RC=str(rc))
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            (line,) = (self.d / "ssh.log").read_text().splitlines()
            self.assertTrue(line.endswith(" saul.nersc.gov exec timeout -k 30 1500 nice -n 19 /usr/bin/python3 -I -B -"), line)
            self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "inputs_look_sent.py").read_bytes())
            self.assertNotIn("remote", r.stdout.replace("remote-commands", ""))                 # its output is kept, not shown
            (out,) = (self.d / "out").iterdir()
            self.assertEqual((out / "s.out").read_text(), "remote\n")


class Committed(unittest.TestCase):
    def test_the_files_are_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_look.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_list(self):
        with open(PKG / "files.tsv", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        uses = [x["use"] for x in rows]
        self.assertEqual({u: uses.count(u) for u in uses}, {"pseudo-experiments": 752, "unfolding in pT and p-parallel": 17, "split replicas": 2, "larger generator samples": 6})
        paths = [x["path"] for x in rows]
        self.assertEqual(len(set(paths)), 777)
        self.assertTrue(all(p.startswith("/pscratch/sd/j/josephrb/") for p in paths))
        self.assertGreaterEqual(sum(int(x["bytes"]) for x in rows if x["bytes"] != "-"), 70_534_981_936)
        have = dict(zip(paths, (x["sha256"] for x in rows)))
        self.assertEqual(have["/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz"], "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
        self.assertEqual(have["/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz"], "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a")
        # the program that is sent reads exactly this list
        sent = {}
        exec(compile((PKG / "inputs_look_sent.py").read_text().replace('if __name__ == "__main__":', "if False:"), "sent", "exec"), sent)
        self.assertEqual(sent["rows"](sent["LIST"]), [(i, None if x["bytes"] == "-" else int(x["bytes"]), x["sha256"], x["path"]) for i, x in enumerate(rows, 1)])


if __name__ == "__main__":
    unittest.main()
