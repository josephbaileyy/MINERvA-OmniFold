#!/usr/bin/env python3
"""Tests for cov2d_protected_listing.py (purge audit A). macOS has no O_NOATIME, so the walk tests set the module's
NOATIME to 0 (the remote refuses without the real flag; test_main_refuses_without_noatime). The audit hook cannot be
removed once installed, so every guarded case runs in a fresh subprocess.
Usage: python3 -I -B test_cov2d_protected_listing.py   (MOD may name a mutant copy)"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.environ.get("MOD", os.path.join(HERE, "cov2d_protected_listing.py"))


def load():
    spec = importlib.util.spec_from_file_location("lst", MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tree(base):
    """root/{a.txt, sub/{b.npz, deep/c.root}, link_dir -> sub, link_file -> a.txt, outside -> <elsewhere>}"""
    r = os.path.join(base, "root")
    os.makedirs(os.path.join(r, "sub", "deep"))
    for p, n in (("a.txt", 3), ("sub/b.npz", 5), ("sub/deep/c.root", 7)):
        with open(os.path.join(r, p), "wb") as f:
            f.write(b"x" * n)
    os.makedirs(os.path.join(base, "elsewhere"))
    with open(os.path.join(base, "elsewhere", "secret.npz"), "wb") as f:
        f.write(b"s")
    os.symlink(os.path.join(r, "sub"), os.path.join(r, "link_dir"))
    os.symlink(os.path.join(r, "a.txt"), os.path.join(r, "link_file"))
    os.symlink(os.path.join(base, "elsewhere"), os.path.join(r, "outside"))
    return os.path.realpath(r)


def pinned(m, bump_stat=(), bump_root_after=False):
    """Patch the module's os.stat/os.lstat so every directory atime reads the same value, except: a dir_fd stat of a
    name in bump_stat reads +1 on its second call (after the listing); the root's second lstat reads +1."""
    real_stat, real_lstat = os.stat, os.lstat
    seen = {}
    def fix(st, bump):
        return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, st.st_uid, st.st_gid, st.st_size,
                               1000 + bump, st.st_mtime, st.st_ctime),
                              {"st_atime_ns": (1000 + bump) * 10**9, "st_mtime_ns": st.st_mtime_ns,
                               "st_ctime_ns": st.st_ctime_ns})
    def fstat_(path, *a, **k):
        st = real_stat(path, *a, **k)
        key = ("stat", path, k.get("dir_fd") is not None)
        seen[key] = seen.get(key, 0) + 1
        return fix(st, 1 if (path in bump_stat and key[2] and seen[key] == 2) else 0)
    def flstat(path, *a, **k):
        st = real_lstat(path, *a, **k)
        key = ("lstat", path)
        seen[key] = seen.get(key, 0) + 1
        return fix(st, 1 if (bump_root_after and seen[key] == 2) else 0)
    return mock.patch.multiple(m.os, stat=fstat_, lstat=flstat)


GUARDED = textwrap.dedent("""
    import importlib.util, json, os, sys
    spec = importlib.util.spec_from_file_location("lst", sys.argv[1]); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.NOATIME = 0
    m.guard()
    rows, moved = [], []
    m.list_root(sys.argv[2], rows, 1000, moved)
    res = {"rows": rows, "moved": moved, "trips": len(m.TRIPS)}
    probes = {}
    for name, fn in (("open", lambda: open(os.path.join(sys.argv[2], "a.txt"), "rb")),
                     ("os_open_file", lambda: os.open(os.path.join(sys.argv[2], "a.txt"), os.O_RDONLY)),
                     ("listdir", lambda: os.listdir(sys.argv[2])),
                     ("scandir_path", lambda: os.scandir(sys.argv[2])),
                     ("dir_open_write", lambda: os.open(sys.argv[2], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_WRONLY))):
        try:
            fn(); probes[name] = "allowed"
        except PermissionError:
            probes[name] = "refused"
        except OSError as e:
            probes[name] = "oserror"
    res["probes"] = probes
    sys.stdout.write(json.dumps(res))
""")


class TestListing(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = tree(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def guarded(self):
        p = subprocess.run([sys.executable, "-I", "-B", "-c", GUARDED, MOD, self.root], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_rows_under_the_guard(self):
        res = self.guarded()
        got = {r[0]: r[1] for r in res["rows"]}
        self.assertEqual(got, {"a.txt": "file", "sub": "dir", "sub/b.npz": "file", "sub/deep": "dir",
                               "sub/deep/c.root": "file", "link_dir": "link", "link_file": "link", "outside": "link"})
        self.assertEqual(res["trips"], 0)

    def test_links_never_followed(self):
        res = self.guarded()
        names = [r[0] for r in res["rows"]]
        self.assertFalse(any(n.startswith("link_dir/") or n.startswith("outside/") for n in names))
        sizes = {r[0]: r[2] for r in res["rows"]}
        self.assertEqual(sizes["link_file"], os.lstat(os.path.join(self.root, "link_file")).st_size)   # the link's own

    def test_guard_refuses_file_opens_and_path_listings(self):
        probes = self.guarded()["probes"]
        self.assertEqual(probes, {"open": "refused", "os_open_file": "refused", "listdir": "refused",
                                  "scandir_path": "refused", "dir_open_write": "refused"})

    def test_row_fields(self):
        res = self.guarded()
        r = next(x for x in res["rows"] if x[0] == "sub/deep/c.root")
        st = os.lstat(os.path.join(self.root, "sub/deep/c.root"))
        self.assertEqual(r, ["sub/deep/c.root", "file", 7, st.st_mtime_ns, st.st_atime_ns, st.st_ctime_ns, st.st_nlink])

    def test_no_atime_move_reported_when_none(self):
        m = load(); m.NOATIME = 0
        rows, moved = [], []
        with pinned(m):
            m.list_root(self.root, rows, 1000, moved)
        self.assertEqual(moved, [])

    def test_real_moves_are_detected_where_the_os_moves_them(self):
        # without O_NOATIME (this test host) readdir may move directory atimes; whatever the guarded run reports must
        # be exactly the listed directories whose atime is now different from before (never a file, never a link)
        moved = self.guarded()["moved"]
        self.assertTrue(set(moved) <= {".", "sub", "sub/deep"}, moved)

    def test_moved_directory_atime_is_reported(self):
        m = load(); m.NOATIME = 0
        rows, moved = [], []
        with pinned(m, bump_stat=("deep",)):
            m.list_root(self.root, rows, 1000, moved)
        self.assertEqual(moved, ["sub/deep"])

    def test_root_atime_move_is_reported(self):
        m = load(); m.NOATIME = 0
        rows, moved = [], []
        with pinned(m, bump_root_after=True):
            m.list_root(self.root, rows, 1000, moved)
        self.assertEqual(moved, ["."])

    def test_guard_self_test_refuses_a_hook_that_lets_opens_through(self):
        code = textwrap.dedent("""
            import importlib.util, sys
            spec = importlib.util.spec_from_file_location("lst", sys.argv[1]); m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            m._hook = lambda event, args: None
            try:
                m.guard(); print("NO-REFUSAL")
            except m.Refusal:
                print("REFUSED")
        """)
        p = subprocess.run([sys.executable, "-I", "-B", "-c", code, MOD], capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "REFUSED", p.stderr)

    def test_overflow(self):
        m = load(); m.NOATIME = 0
        with self.assertRaises(OverflowError):
            m.list_root(self.root, [], 3, [])

    def test_root_not_a_directory_refused(self):
        m = load(); m.NOATIME = 0
        with self.assertRaises(m.Refusal):
            m.list_root(os.path.join(self.root, "a.txt"), [], 100, [])

    def test_hook_requires_noatime_and_directory(self):
        m = load(); m.NOATIME = 0x40000000                     # a stand-in bit (the hook only compares flags)
        need = m.dir_open_flags()
        m._hook("open", ("/x", "r", need))                     # allowed
        for flags in (need & ~0x40000000, need & ~os.O_DIRECTORY, need & ~os.O_NOFOLLOW, need | os.O_WRONLY,
                      need | os.O_CREAT, os.O_RDONLY):
            with self.assertRaises(PermissionError, msg=hex(flags)):
                m._hook("open", ("/x", "r", flags))
        with self.assertRaises(PermissionError):
            m._hook("open", ("/x", "rb", None))               # builtins.open of a file passes no flags
        m._hook("os.scandir", (3,))
        with self.assertRaises(PermissionError):
            m._hook("os.scandir", ("/x",))
        with self.assertRaises(PermissionError):
            m._hook("os.listdir", ("/x",))


class TestMain(unittest.TestCase):
    def run_main(self, patches):
        m = load()
        for k, v in patches.items():
            setattr(m, k, v)
        out = []
        with mock.patch.object(m, "guard", lambda: True), mock.patch("builtins.print", lambda s: out.append(s)):
            rc = m.main()
        return rc, json.loads(out[-1])

    def test_main_refuses_without_noatime(self):
        rc, rec = self.run_main({"NOATIME": None})
        self.assertEqual((rc, rec["refused"]), (3, "O_NOATIME is not available on this host"))

    def test_main_refuses_a_changed_list(self):
        m = load()
        rc, rec = self.run_main({"NOATIME": 0, "PROTECTED": m.PROTECTED.replace("/fd-f1-", "/fd-f2-")})
        self.assertEqual(rc, 3)
        self.assertIn("pinned sha256", rec["refused"])

    def test_main_refuses_a_root_outside_the_list(self):
        m = load()
        rc, rec = self.run_main({"NOATIME": 0, "ROOTS": m.ROOTS + [m.P + "/ll5d-unfolds-r2"]})
        self.assertEqual((rc, rec["refused"]), (3, "a root is not exactly one protected path"))

    def test_main_refuses_a_duplicate_root(self):
        m = load()
        rc, rec = self.run_main({"NOATIME": 0, "ROOTS": m.ROOTS + [m.ROOTS[0]]})
        self.assertEqual(rc, 3)

    def test_main_refuses_a_symlinked_root(self):
        m = load()
        with mock.patch.object(m.os.path, "realpath", lambda p: p + "-real"):
            rc, rec = self.run_main({"NOATIME": 0})
        self.assertEqual((rc, rec["refused"]), (3, "a root has a symlinked component"))

    def test_constants(self):
        m = load()
        self.assertEqual(len(m.ROOTS), 27)
        self.assertTrue(all(r in m.protected_paths() for r in m.ROOTS))
        self.assertEqual(len(m.protected_paths()), 36)
        self.assertNotIn("/global/cfs/", " ".join(m.ROOTS))


if __name__ == "__main__":
    unittest.main(verbosity=1)
