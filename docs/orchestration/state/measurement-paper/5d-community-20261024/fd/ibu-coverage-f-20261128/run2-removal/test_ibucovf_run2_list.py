"""Tests of ibucovf_run2_list.py, limited by the director's proportion ruling (2026-12-07, item f) to: nothing outside
the root is listed or followed, no file is opened, and the output check (the manifest handling).

    python3 -I -B test_ibucovf_run2_list.py
"""
import builtins
import importlib.util
import io
import os
import tempfile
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

    def test_orphan_path_refuses(self):
        lines = self.raw.splitlines(True)
        kept = [l for l in lines if not (l.startswith("E\td\t") and l.rstrip("\n").endswith("/lane1"))]
        self.refuses("".join(kept))

    def test_two_end_lines_refuse(self):
        self.refuses(self.raw + self.raw.splitlines(True)[-1])

    def test_unparseable_line_refuses(self):
        lines = self.raw.splitlines(True)
        self.refuses("".join(lines[:1] + ["garbage\n"] + lines[1:]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
