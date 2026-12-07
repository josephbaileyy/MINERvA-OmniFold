"""Tests of ibucovf_run2_list.py and its driver, limited by the director's proportion ruling (2026-12-07, item f) to:
nothing outside the root is listed or followed, no file is opened, the output check (the manifest handling), and the
driver's gates (the director's review, items 1 and 2), plus the fixes of the agy read (the director's ruling, 12-07).

    python3 -I -B test_ibucovf_run2_list.py
"""
import ast
import builtins
import errno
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
    a name with a tab and one with non-ASCII bytes. The outside dir holds secret.root and lane1/secret2."""
    root = os.path.join(os.path.realpath(base), "ibucov-f-run2")
    out = os.path.join(os.path.realpath(base), "outside")
    os.makedirs(os.path.join(root, "out-bulk", "lane1"))
    os.makedirs(os.path.join(root, "stage"))
    os.makedirs(os.path.join(out, "lane1"))
    Path(out, "secret.root").write_bytes(b"x" * 7)
    Path(out, "lane1", "secret2").write_bytes(b"y")
    Path(root, "stage", "a.root").write_bytes(b"abc")
    Path(root, "out-bulk", "lane1", "u.npz").write_bytes(b"12345")
    Path(root, "out-bulk", "tab\there.txt").write_bytes(b"t")
    Path(root, "out-bulk", "caf\xe9.txt").write_bytes(b"c")
    os.symlink(out, os.path.join(root, "link-out"))
    os.symlink("stage/a.root", os.path.join(root, "link-in"))
    return root, out


def run(root):
    buf = io.StringIO()
    n, nd, ne, nx = lst.walk(root, buf)
    return buf.getvalue() + "END\t%d\t%d\t%d\t%d\t0\n" % (n, nd, ne, nx)


def epaths(raw):
    return [lst.dec(f.split("\t")[5], f.split("\t")[6]) for f in raw.splitlines() if f.startswith("E\t")]


class Patch:
    """Replace lst.os.<name> for the duration of a with-block."""

    def __init__(self, name, fn):
        self.name, self.fn = name, fn

    def __enter__(self):
        self.real = getattr(lst.os, self.name)
        setattr(lst.os, self.name, self.fn)
        return self.real

    def __exit__(self, *a):
        setattr(lst.os, self.name, self.real)
        return False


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
        self.assertEqual((s["errors"], s["xdev"]), (0, 0))
        self.assertFalse(any(p.startswith(self.out) for p in epaths(raw)))   # the outside dir is only a link TARGET
        self.assertNotIn("secret", raw)
        self.assertEqual(s["links_outside_root"], 1)

    def test_symlinked_directory_is_not_descended(self):
        paths = epaths(run(self.root))
        self.assertTrue(all(p.startswith(self.root + "/") for p in paths))
        self.assertFalse(any(p.startswith(self.root + "/link-out/") for p in paths))

    def test_only_directories_are_opened_by_name_under_a_parent_descriptor(self):
        """builtins.open is trapped; every os.open must carry O_DIRECTORY and O_NOFOLLOW, the first is the root by
        path, and every later one is a bare name relative to a parent descriptor."""
        calls = []
        real_open = builtins.open

        def trap(*a, **k):
            raise AssertionError("a file was opened: %r" % (a[:1],))
        with Patch("open", None) as real_osopen:
            def spy(path, flags, mode=0o777, *, dir_fd=None):
                calls.append((path, flags, dir_fd))
                return real_osopen(path, flags, mode, dir_fd=dir_fd)
            lst.os.open = spy
            builtins.open = trap
            try:
                run(self.root)
            finally:
                builtins.open = real_open
        self.assertEqual(len(calls), 4)              # the root, out-bulk, lane1, stage
        for path, flags, dir_fd in calls:
            self.assertEqual(flags & (os.O_DIRECTORY | os.O_NOFOLLOW), os.O_DIRECTORY | os.O_NOFOLLOW, path)
        self.assertEqual((calls[0][0], calls[0][2]), (self.root, None))
        for path, flags, dir_fd in calls[1:]:
            self.assertNotIn("/", path)
            self.assertIsInstance(dir_fd, int)

    def swap_on_open(self, name, victim, link_to):
        """os.open that, on the first open of ``name``, moves the directory ``victim`` aside (inside the root) and puts
        a symlink to ``link_to`` in its place, then opens as asked."""
        state = {"done": False}
        real = os.open

        def racer(path, flags, mode=0o777, *, dir_fd=None):
            if not state["done"] and os.path.basename(path) == name:
                state["done"] = True
                os.rename(victim, os.path.join(self.root, ".moved-" + os.path.basename(victim)))
                os.symlink(link_to, victim)
            return real(path, flags, mode, dir_fd=dir_fd)
        return racer, state

    def test_directory_swapped_for_a_symlink_before_its_open_is_an_err_not_followed(self):
        victim = os.path.join(self.root, "stage")
        racer, state = self.swap_on_open("stage", victim, self.out)
        with Patch("open", racer):
            raw = run(self.root)
        self.assertTrue(state["done"])
        self.assertNotIn("secret", raw)
        self.assertFalse(any(p.startswith(victim + "/") for p in epaths(raw)))
        s = lst.check(raw, self.root)
        self.assertEqual(s["errors"], 1)
        self.assertIn("ERR\traw\t%s\t" % victim, raw)

    def test_parent_swapped_for_a_symlink_after_its_open_does_not_redirect_the_child(self):
        """out-bulk is open when lane1 is opened; swapping out-bulk for a symlink to the outside dir (which has its own
        lane1/secret2) must not list the outside lane1: the child opens relative to the parent's descriptor."""
        victim = os.path.join(self.root, "out-bulk")
        racer, state = self.swap_on_open("lane1", victim, self.out)
        with Patch("open", racer):
            raw = run(self.root)
        self.assertTrue(state["done"])
        self.assertNotIn("secret", raw)
        self.assertIn("u.npz", raw)                  # the real lane1, reached through the pinned descriptor
        self.assertEqual(lst.check(raw, self.root)["errors"], 0)

    def test_unreadable_link_is_an_err_row_and_the_listing_still_checks(self):
        real = os.readlink

        def rl(path, *, dir_fd=None):
            if path == "link-in":
                raise OSError(errno.EACCES, "Permission denied")
            return real(path, dir_fd=dir_fd)
        with Patch("readlink", rl):
            raw = run(self.root)
        s = lst.check(raw, self.root)
        self.assertEqual((s["entries"], s["errors"], s["links"]), (8, 1, 1))
        self.assertNotIn(self.root + "/link-in", epaths(raw))
        self.assertIn("ERR\traw\t%s/link-in\tPermission denied" % self.root, raw)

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

    def test_root_whose_open_is_not_its_lstat_refuses(self):
        real = os.fstat

        class Other:
            def __init__(self, s):
                self.st_dev, self.st_ino = s.st_dev, s.st_ino + 1
        buf = io.StringIO()
        with Patch("fstat", lambda fd: Other(real(fd))):
            with self.assertRaises(SystemExit) as c:
                lst.walk(self.root, buf)
        self.assertIn("changed between its lstat and its open", str(c.exception))
        self.assertEqual(buf.getvalue(), "")

    def test_awkward_names_round_trip(self):
        raw = run(self.root)
        s = lst.check(raw, self.root)
        self.assertEqual(s["entries"], 9)
        self.assertIn("hex\t", raw)                  # the tab name and the non-ASCII name are hex-encoded
        for line in raw.splitlines():
            self.assertIn(len(line.split("\t")), (5, 6, 7, 9), line)

    def test_walk_refuses_an_entry_outside_the_root(self):
        with Patch("listdir", lambda fd: ["../escape"]):
            with self.assertRaises(SystemExit) as c:
                lst.walk(self.root, io.StringIO())
        self.assertIn("is not under", str(c.exception))

    def test_link_to_the_root_itself_is_not_outside(self):
        os.symlink("..", os.path.join(self.root, "stage", "up"))
        s = lst.check(run(self.root), self.root)
        self.assertEqual((s["links"], s["links_outside_root"]), (3, 1))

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
        self.lines = self.raw.splitlines(True)

    def tearDown(self):
        self.td.cleanup()

    def refuses(self, raw):
        with self.assertRaises(SystemExit) as c:
            lst.check(raw, self.root)
        self.assertIn("REFUSED", str(c.exception))

    def bumped(self, lines, de=0, dd=0, dr=0, dx=0):
        """``lines`` with the END counts (entries, dirs, errors, xdev) moved by the deltas: keeps END consistent so
        that only the rule under test can refuse."""
        f = lines[-1].rstrip("\n").split("\t")
        for i, d in zip((1, 2, 3, 4), (de, dd, dr, dx)):
            f[i] = str(int(f[i]) + d)
        return "".join(lines[:-1] + ["\t".join(f) + "\n"])

    def with_row(self, row, **deltas):
        return self.bumped(self.lines[:1] + [row] + self.lines[1:], **deltas)

    def test_good_output_passes(self):
        self.assertEqual(lst.check(self.raw, self.root)["errors"], 0)

    def test_truncated_output_refuses(self):
        self.refuses("".join(self.lines[:-1]))                          # no END: the walk did not finish
        self.refuses("".join(self.lines[:-2] + self.lines[-1:]))        # a row lost

    def test_wrong_root_line_refuses(self):
        self.refuses(self.raw.replace("ROOT\t" + self.root, "ROOT\t" + self.root + "x", 1))

    def test_root_line_fields_are_checked(self):
        r = self.lines[0].rstrip("\n").split("\t")
        self.refuses("\t".join(r[:4]) + "\n" + "".join(self.lines[1:]))            # four fields
        self.refuses("\t".join(r + ["9"]) + "\n" + "".join(self.lines[1:]))         # six fields
        self.refuses("\t".join(r[:2] + ["x"] + r[3:]) + "\n" + "".join(self.lines[1:]))   # not an integer
        self.refuses("\t".join(r[:2] + ["\u00b2"] + r[3:]) + "\n" + "".join(self.lines[1:]))   # a Unicode digit

    def test_path_outside_root_refuses(self):
        self.refuses(self.with_row("E\tf\t1\t0\t1\traw\t/pscratch/sd/j/josephrb/other/x\n", de=1))

    def test_dotdot_path_refuses(self):
        self.refuses(self.with_row("E\tf\t1\t0\t1\traw\t%s/stage/../../outside/x\n" % self.root, de=1))

    def test_repeated_path_refuses(self):
        e = next(l for l in self.lines if l.startswith("E\t"))
        self.refuses(self.with_row(e))

    def test_orphan_path_refuses(self):
        kept = [l for l in self.lines if not (l.startswith("E\td\t") and l.rstrip("\n").endswith("/lane1"))]
        self.refuses(self.bumped(kept, de=-1, dd=-1))

    def test_dotdot_path_with_listed_parent_refuses(self):
        self.refuses(self.with_row("E\tf\t1\t0\t1\traw\t%s/stage/..\n" % self.root, de=1))   # stage IS listed

    def test_two_end_lines_refuse(self):
        self.refuses(self.raw + self.lines[-1])

    def test_unparseable_line_refuses(self):
        self.refuses(self.with_row("garbage\n"))

    def test_empty_kind_refuses(self):
        self.refuses(self.with_row("E\t\t1\t0\t1\traw\t%s/stage/new\n" % self.root, de=1))

    def test_malformed_values_refuse_not_crash(self):
        self.refuses(self.with_row("E\tf\t1\t0\t1\thex\t%s\n" % "abc", de=1))                 # odd-length hex
        self.refuses(self.with_row("E\tf\t1\t0\t1\tb64\t%s/stage/new\n" % self.root, de=1))  # unknown encoding
        self.refuses(self.with_row("E\tf\t\u00b2\t0\t1\traw\t%s/stage/new\n" % self.root, de=1))   # a Unicode digit
        end = self.lines[-1].rstrip("\n").split("\t")
        self.refuses("".join(self.lines[:-1]) + "\t".join(end[:5] + ["x"]) + "\n")           # END elapsed
        self.refuses("".join(self.lines[:-1]) + "\t".join(end[:5]) + "\n")                   # END without xdev

    def test_xdev_row_that_is_a_listed_dir_passes(self):
        s = lst.check(self.with_row("XDEV\traw\t%s/stage\n" % self.root, dx=1), self.root)
        self.assertEqual(s["xdev"], 1)

    def test_lost_xdev_row_refuses(self):
        self.refuses(self.bumped(self.lines, dx=1))           # END says one XDEV; none is in the rows

    def test_xdev_path_outside_root_refuses(self):
        self.refuses(self.with_row("XDEV\traw\t/pscratch/sd/j/josephrb/other\n", dx=1))

    def test_xdev_path_that_is_not_a_listed_dir_refuses(self):
        self.refuses(self.with_row("XDEV\traw\t%s/stage/a.root\n" % self.root, dx=1))    # a listed FILE
        self.refuses(self.with_row("XDEV\traw\t%s/nowhere\n" % self.root, dx=1))         # not listed at all

    def test_repeated_xdev_refuses(self):
        x = "XDEV\traw\t%s/stage\n" % self.root
        self.refuses(self.bumped(self.lines[:1] + [x, x] + self.lines[1:], dx=2))

    def test_err_path_at_or_under_root_passes(self):
        s = lst.check(self.with_row("ERR\traw\t%s\tPermission denied\n" % self.root, dr=1), self.root)
        self.assertEqual(s["errors"], 1)

    def test_err_path_outside_root_refuses(self):
        self.refuses(self.with_row("ERR\traw\t/pscratch/sd/j/josephrb/other\tPermission denied\n", dr=1))
        self.refuses(self.with_row("ERR\traw\t%s/stage/../..\tPermission denied\n" % self.root, dr=1))

    def test_main_check_refuses_non_utf8_and_writes_nothing(self):
        raw = Path(self.td.name, "raw.tsv")
        raw.write_bytes(self.raw.encode() + b"\xff\n")
        summ = Path(self.td.name, "summary.json")
        with self.assertRaises(SystemExit) as c:
            lst.main(["check", str(raw), str(summ)])
        self.assertIn("REFUSED", str(c.exception))
        self.assertFalse(summ.exists())


class NoOpenAudit(unittest.TestCase):
    """The walk under a child interpreter with an audit hook: any open event without O_DIRECTORY and O_NOFOLLOW in its
    flags aborts it (the kernel refuses a non-directory under O_DIRECTORY, so no regular file can be opened)."""

    def test_walk_opens_no_regular_file(self):
        with tempfile.TemporaryDirectory() as td:
            root, _ = tree(td)
            code = ("import sys, io, os, importlib.util\n"
                    "spec = importlib.util.spec_from_file_location('lst', sys.argv[1])\n"
                    "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
                    "need = os.O_DIRECTORY | os.O_NOFOLLOW\n"
                    "seen = []\n"
                    "def hook(ev, args):\n"
                    "    if ev == 'open':\n"
                    "        seen.append(args[0])\n"
                    "        if not isinstance(args[2], int) or args[2] & need != need:\n"
                    "            sys.stderr.write('OPEN %r\\n' % (args,)); sys.stderr.flush(); os._exit(9)\n"
                    "sys.addaudithook(hook)\n"
                    "m.walk(sys.argv[2], io.StringIO())\n"
                    "sys.stdout.write('%d\\n' % len(seen))\n")
            r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "ibucovf_run2_list.py"), root],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "4")    # the root and its three real directories, nothing else


class Py36Grammar(unittest.TestCase):
    """The login node's /usr/bin/python3 is 3.6.15 (cov2d-noatime-probe-20261201/README.md:122): parse with 3.6's grammar."""

    def test_parses_under_3_6_grammar(self):
        src = (HERE / "ibucovf_run2_list.py").read_text()
        ast.parse(src, feature_version=(3, 6))
        self.assertNotIn("scandir", src)             # os.scandir(fd) is 3.7+


FAKE_LISTING = "ROOT\t/pscratch/sd/j/josephrb/ibucov-f-run2\t1\t2\t3\nEND\t0\t0\t0\t0\t0\n"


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
        self.fake_ssh(0)
        (w / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        (w / "ioreg").write_text("#!/bin/bash\necho '    | \"AppleClamshellState\" = No'\n")
        for f in ("pmset", "ioreg"):
            os.chmod(w / f, 0o755)
        (w / "out").mkdir()
        self.lock = w / "window.lock"
        d = w / "pkg"
        d.mkdir()
        (d / "ibucovf_run2_list.py").write_bytes((HERE / "ibucovf_run2_list.py").read_bytes())
        src = (HERE / "ibucovf_run2_list.sh").read_text()
        head, rest = src.split("# --- environment-bound constants (the test rewrites only this block)\n", 1)
        _, tail = rest.split("# --- end of the block\n", 1)
        block = ("SSH=%s\nPMSET=%s\nIOREG=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nPY3=%s\nSSH_WALL_S=3\n"
                 % (w / "ssh", w / "pmset", w / "ioreg", self.lock, self.cert, w / "out", sys.executable))
        self.sh = d / "ibucovf_run2_list.sh"
        self.sh.write_text(head + "# --- environment-bound constants (the test rewrites only this block)\n" + block
                           + "# --- end of the block\n" + tail)
        self.sha = hashlib.sha256(self.sh.read_bytes()).hexdigest()
        self.tok = "ACK-COV2D-RUN2LIST-20261207T0500Z"
        self.out = w / "out"

    def fake_ssh(self, sleep_s):
        f = Path(self.w.name, "ssh")
        f.write_text("#!/bin/bash\ncat > /dev/null\ntouch %s\nsleep %d\nprintf '%s'\n"
                     % (self.called, sleep_s, FAKE_LISTING.replace("\t", "\\t").replace("\n", "\\n")))
        os.chmod(f, 0o755)

    def tearDown(self):
        self.w.cleanup()

    def lockfile(self, token, minutes=30):
        when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 60 * minutes))
        self.lock.write_text("token=%s\nlane=tier3-design\nissued_utc=x\nlaunch_by_utc=%s\n" % (token, when))

    def run_sh(self, *args):
        return subprocess.run(["/bin/bash", str(self.sh), *args], capture_output=True, text=True, timeout=120)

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

    def test_hung_connect_is_ended_by_the_local_wall(self):
        self.fake_ssh(30)
        self.lockfile(self.tok)
        t0 = time.time()
        r = self.run_sh(self.sha, self.tok)
        self.assertLess(time.time() - t0, 20)
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("returned 142", r.stdout)
        self.assertNotIn("listing OK", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
