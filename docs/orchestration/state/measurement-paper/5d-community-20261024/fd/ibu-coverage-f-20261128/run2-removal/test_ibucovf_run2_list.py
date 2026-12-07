"""Tests of ibucovf_run2_list.py and its driver, limited by the director's proportion ruling (2026-12-07, item f) to:
nothing outside the root is listed or followed, no file is opened, the output check (the manifest handling), and the
driver's GO-sha and window gates (the director's review, items 1 and 2).

    python3 -I -B test_ibucovf_run2_list.py
"""
import ast
import builtins
import hashlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lst", HERE / "ibucovf_run2_list.py")
lst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lst)


def tree(base):
    """A small tree: files, a nested dir, a symlink to a directory OUTSIDE the root, a symlink to a file inside,
    a name with a tab and one with non-ASCII bytes."""
    root = os.path.join(os.path.realpath(base), "ibucov-f-run2")
    out = os.path.join(os.path.realpath(base), "outside")
    os.makedirs(os.path.join(root, "out-bulk", "lane1"))
    os.makedirs(os.path.join(root, "stage"))
    os.makedirs(out)
    Path(out, "secret.root").write_bytes(b"x" * 7)
    Path(root, "stage", "a.root").write_bytes(b"abc")
    Path(root, "out-bulk", "lane1", "u.npz").write_bytes(b"12345")
    Path(root, "out-bulk", "tab\there.txt").write_bytes(b"t")
    Path(root, "out-bulk", "caf\xe9.txt").write_bytes(b"c")
    os.symlink(out, os.path.join(root, "link-out"))
    os.symlink("stage/a.root", os.path.join(root, "link-in"))
    return root, out


def run(root):
    buf = io.StringIO()
    n, nd, ne = lst.walk(root, buf)
    return buf.getvalue() + "END\t%d\t%d\t%d\t0\n" % (n, nd, ne)


class Walk(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root, self.out = tree(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_lists_every_entry_and_nothing_outside(self):
        raw = run(self.root)
        s = lst.check(raw, self.root)
        self.assertEqual(s["entries"], 9)           # 3 dirs (out-bulk, lane1, stage), 4 files, 2 links
        self.assertEqual(s["kinds"], {"d": 3, "f": 4, "l": 2})
        paths = [lst.dec(f.split("\t")[5], f.split("\t")[6]) for f in raw.splitlines() if f.startswith("E\t")]
        self.assertFalse(any(p.startswith(self.out) for p in paths))   # the outside dir is only a link TARGET
        self.assertNotIn("secret.root", raw)
        self.assertEqual(s["links_outside_root"], 1)

    def test_symlinked_directory_is_not_descended(self):
        raw = run(self.root)
        paths = [lst.dec(f.split("\t")[5], f.split("\t")[6]) for f in raw.splitlines() if f.startswith("E\t")]
        self.assertTrue(all(p.startswith(self.root + "/") for p in paths))
        self.assertFalse(any(p.startswith(self.root + "/link-out/") for p in paths))

    def test_no_file_is_opened(self):
        calls = []
        real_open, real_osopen = builtins.open, os.open

        def trap(*a, **k):
            calls.append(a[0] if a else None)
            raise AssertionError("a file was opened: %r" % (a[:1],))
        builtins.open, os.open = trap, trap
        try:
            run(self.root)
        finally:
            builtins.open, os.open = real_open, real_osopen
        self.assertEqual(calls, [])

    def test_root_that_is_a_symlink_refuses(self):
        alias = os.path.join(os.path.dirname(self.root), "alias")
        os.symlink(self.root, alias)
        with self.assertRaises(SystemExit) as c:
            lst.walk(alias, io.StringIO())
        self.assertIn("REFUSED", str(c.exception))

    def test_root_reached_through_a_symlinked_parent_refuses(self):
        alias = os.path.join(os.path.dirname(self.root), "parent-alias")
        os.symlink(os.path.dirname(self.root), alias)
        with self.assertRaises(SystemExit):
            lst.walk(os.path.join(alias, "ibucov-f-run2"), io.StringIO())

    def test_awkward_names_round_trip(self):
        raw = run(self.root)
        s = lst.check(raw, self.root)
        self.assertEqual(s["entries"], 9)
        self.assertIn("hex\t", raw)                  # the tab name and the non-ASCII name are hex-encoded
        for line in raw.splitlines():
            self.assertEqual(len(line.split("\t")) in (5, 7, 9, 4), True, line)

    def test_walk_refuses_an_entry_outside_the_root(self):
        class Ent:
            name, path = "x", "/somewhere/else/x"

            def stat(self, follow_symlinks=True):
                return os.lstat(self.path)

        class It(list):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        real = lst.os.scandir
        lst.os.scandir = lambda d: It([Ent()])
        try:
            with self.assertRaises(SystemExit) as c:
                lst.walk(self.root, io.StringIO())
        finally:
            lst.os.scandir = real
        self.assertIn("is not under", str(c.exception))

    def test_remote_mode_refuses_any_argument_but_check(self):
        with self.assertRaises(SystemExit):
            lst.main(["--root", self.root])
        with self.assertRaises(SystemExit):
            lst.main(["check"])


class Check(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root, _ = tree(self.td.name)
        self.raw = run(self.root)

    def tearDown(self):
        self.td.cleanup()

    def refuses(self, raw):
        with self.assertRaises(SystemExit) as c:
            lst.check(raw, self.root)
        self.assertIn("REFUSED", str(c.exception))

    def test_good_output_passes(self):
        self.assertEqual(lst.check(self.raw, self.root)["errors"], 0)

    def test_truncated_output_refuses(self):
        self.refuses("\n".join(self.raw.splitlines()[:-1]) + "\n")      # no END: the walk did not finish
        self.refuses("\n".join(self.raw.splitlines()[:-2] + self.raw.splitlines()[-1:]) + "\n")   # a row lost

    def test_wrong_root_line_refuses(self):
        self.refuses(self.raw.replace("ROOT\t" + self.root, "ROOT\t" + self.root + "x", 1))

    def test_path_outside_root_refuses(self):
        bad = "E\tf\t1\t0\t1\traw\t/pscratch/sd/j/josephrb/other/x\n"
        lines = self.raw.splitlines(True)
        self.refuses("".join(lines[:1] + [bad] + lines[1:]))

    def test_dotdot_path_refuses(self):
        bad = "E\tf\t1\t0\t1\traw\t%s/stage/../../outside/x\n" % self.root
        lines = self.raw.splitlines(True)
        self.refuses("".join(lines[:1] + [bad] + lines[1:]))

    def test_repeated_path_refuses(self):
        lines = self.raw.splitlines(True)
        e = next(l for l in lines if l.startswith("E\t"))
        self.refuses("".join(lines[:1] + [e] + lines[1:]))

    def bump_end(self, lines, de, dd):
        f = lines[-1].rstrip("\n").split("\t")
        f[1], f[2] = str(int(f[1]) + de), str(int(f[2]) + dd)
        return lines[:-1] + ["\t".join(f) + "\n"]

    def test_orphan_path_refuses(self):
        lines = self.raw.splitlines(True)
        kept = [l for l in lines if not (l.startswith("E\td\t") and l.rstrip("\n").endswith("/lane1"))]
        self.refuses("".join(self.bump_end(kept, -1, -1)))     # END kept consistent: only the orphan rule can refuse

    def test_dotdot_path_with_listed_parent_refuses(self):
        lines = self.raw.splitlines(True)
        bad = "E\tf\t1\t0\t1\traw\t%s/stage/..\n" % self.root     # its directory (stage) IS listed
        self.refuses("".join(self.bump_end(lines[:1] + [bad] + lines[1:], 1, 0)))

    def test_two_end_lines_refuse(self):
        self.refuses(self.raw + self.raw.splitlines(True)[-1])

    def test_unparseable_line_refuses(self):
        lines = self.raw.splitlines(True)
        self.refuses("".join(lines[:1] + ["garbage\n"] + lines[1:]))


class NoOpenAudit(unittest.TestCase):
    """The walk under a child interpreter with an audit hook that aborts on any open event (the 11-29 survey's test)."""

    def test_walk_raises_no_open_event(self):
        with tempfile.TemporaryDirectory() as td:
            root, _ = tree(td)
            code = ("import sys, io, importlib.util\n"
                    "spec = importlib.util.spec_from_file_location('lst', sys.argv[1])\n"
                    "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
                    "def hook(ev, args):\n"
                    "    if ev == 'open':\n"
                    "        sys.stderr.write('OPEN %r\\n' % (args[:1],)); sys.stderr.flush(); import os; os._exit(9)\n"
                    "sys.addaudithook(hook)\n"
                    "m.walk(sys.argv[2], io.StringIO())\n")
            r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "ibucovf_run2_list.py"), root],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


class Py36Grammar(unittest.TestCase):
    """The login node's /usr/bin/python3 is 3.6.15 (cov2d-noatime-probe-20261201/README.md:122): parse with 3.6's grammar."""

    def test_parses_under_3_6_grammar(self):
        src = (HERE / "ibucovf_run2_list.py").read_text()
        ast.parse(src, feature_version=(3, 6))


FAKE_LISTING = "ROOT\t/pscratch/sd/j/josephrb/ibucov-f-run2\t1\t2\t3\nEND\t0\t0\t0\t0\n"


class Driver(unittest.TestCase):
    """The driver's gates, on a copy whose constants block points at fakes (ssh, pmset, ioreg, the lock, a test cert)."""

    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        b = Path(cls.td.name)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(b / "ca")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(b / "user")], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", str(b / "ca"), "-I", "t", "-n", "u", "-V", "+2h",
                        str(b / "user.pub")], check=True, capture_output=True)
        cls.cert = b / "user-cert.pub"

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def setUp(self):
        self.w = tempfile.TemporaryDirectory()
        w = Path(self.w.name)
        self.called = w / "ssh-called"
        fake_ssh = w / "ssh"
        fake_ssh.write_text("#!/bin/bash\ncat > /dev/null\ntouch %s\nprintf '%s'\n" % (self.called, FAKE_LISTING.replace("\t", "\\t").replace("\n", "\\n")))
        (w / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        (w / "ioreg").write_text("#!/bin/bash\necho '    | \"AppleClamshellState\" = No'\n")
        for f in ("ssh", "pmset", "ioreg"):
            os.chmod(w / f, 0o755)
        (w / "out").mkdir()
        self.lock = w / "window.lock"
        d = w / "pkg"
        d.mkdir()
        (d / "ibucovf_run2_list.py").write_bytes((HERE / "ibucovf_run2_list.py").read_bytes())
        src = (HERE / "ibucovf_run2_list.sh").read_text()
        head, rest = src.split("# --- environment-bound constants (the test rewrites only this block)\n", 1)
        _, tail = rest.split("# --- end of the block\n", 1)
        block = ("SSH=%s\nPMSET=%s\nIOREG=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nPY3=%s\n"
                 % (w / "ssh", w / "pmset", w / "ioreg", self.lock, self.cert, w / "out", sys.executable))
        self.sh = d / "ibucovf_run2_list.sh"
        self.sh.write_text(head + "# --- environment-bound constants (the test rewrites only this block)\n" + block
                           + "# --- end of the block\n" + tail)
        self.sha = hashlib.sha256(self.sh.read_bytes()).hexdigest()
        self.tok = "ACK-COV2D-RUN2LIST-20261207T0500Z"
        self.out = w / "out"

    def tearDown(self):
        self.w.cleanup()

    def lockfile(self, token, minutes=30):
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 60 * minutes))
        self.lock.write_text("token=%s\nlane=tier3-design\nissued_utc=x\nlaunch_by_utc=%s\n" % (token, when))

    def run_sh(self, *args):
        return subprocess.run(["/bin/bash", str(self.sh), *args], capture_output=True, text=True)

    def test_go_sha_mismatch_refuses_before_any_connect(self):
        self.lockfile(self.tok)
        r = self.run_sh("0" * 64, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse(self.called.exists())
        self.assertEqual(list(self.out.iterdir()), [])

    def test_bad_token_refuses(self):
        r = self.run_sh(self.sha, "ack-cov2d-lower")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse(self.called.exists())

    def test_no_lock_refuses(self):
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("no held cov2d window", r.stdout)
        self.assertFalse(self.called.exists())

    def test_lock_with_another_token_refuses(self):
        self.lockfile("ACK-COV2D-OTHER-1")
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertFalse(self.called.exists())

    def test_lapsed_launch_by_refuses(self):
        self.lockfile(self.tok, minutes=-5)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("launch_by_utc", r.stdout)
        self.assertFalse(self.called.exists())

    def test_check_only_needs_no_lock_and_never_connects(self):
        r = self.run_sh(self.sha, self.tok, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(self.called.exists())
        self.assertEqual(list(self.out.iterdir()), [])

    def test_held_window_connects_once_and_prints_counts(self):
        self.lockfile(self.tok)
        r = self.run_sh(self.sha, self.tok)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.called.exists())
        self.assertTrue(r.stdout.rstrip().endswith("entries 0 errors 0 xdev 0"), r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
