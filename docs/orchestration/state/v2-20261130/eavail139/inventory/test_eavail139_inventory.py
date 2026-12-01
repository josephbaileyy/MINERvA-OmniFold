"""Tests for eavail139_inventory.py on a temporary tree (no NERSC). The module's path constants are pointed at the
tree; the policy, the refusals and the records are checked. A protected or no-hash file must never be opened."""
import builtins
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load():
    spec = importlib.util.spec_from_file_location("inv", HERE / "eavail139_inventory.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Tree(unittest.TestCase):
    def setUp(self):
        self.m = load()
        self.t = Path(tempfile.mkdtemp(prefix="inv-")).resolve()
        t = self.t
        (t / "prot").write_bytes(b"protected bytes")
        (t / "pdir").mkdir()
        (t / "pdir" / "cv.npz").write_bytes(b"bank cv")
        (t / "never").mkdir()
        (t / "never" / "nue.txt").write_bytes(b"nue")
        (t / "big").write_bytes(b"x" * 64)
        (t / "small").write_bytes(b"hello")
        (t / "d").mkdir()
        (t / "d" / "a").write_bytes(b"aaa")
        (t / "d" / "sub").mkdir()
        os.symlink(t / "small", t / "d" / "link")
        self.m.NEVER = (str(t / "never"),)
        self.m.PROTECTED = (str(t / "prot"), str(t / "pdir"))
        self.m.NO_HASH = (str(t / "big"),)
        self.m.HASH_MAX = 1024
        # macOS has no O_NOATIME. On Linux it is a real flag. Here the tests use 0, so the open logic runs;
        # test_refuses_without_o_noatime keeps the real refusal.
        self.m.noatime = lambda: getattr(os, "O_NOATIME", 0)
        self.opened = []
        real = os.open

        def spy(path, flags, *a, **k):
            self.opened.append((str(path), k.get("dir_fd")))
            return real(path, flags, *a, **k)
        self.m.os.open = spy
        self.addCleanup(setattr, self.m.os, "open", real)

    def run_main(self, entries):
        self.m.ENTRIES = entries
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = self.m.main()
        return rc, [json.loads(l) for l in buf.getvalue().splitlines()]

    def rec(self, recs, path):
        return next(r for r in recs if r.get("path") == path)

    def test_hashes_a_small_file_and_checks_the_recorded_sha(self):
        p = str(self.t / "small")
        want = hashlib.sha256(b"hello").hexdigest()
        rc, recs = self.run_main([{"path": p, "step": "x", "sha256": want}])
        self.assertEqual(rc, 0)
        r = self.rec(recs, p)
        self.assertTrue(r["hashed"] and r["sha256"] == want and r["sha256_match"])

    def test_a_wrong_recorded_sha_fails_the_entry(self):
        p = str(self.t / "small")
        rc, recs = self.run_main([{"path": p, "sha256": "0" * 64}])
        self.assertEqual(rc, 4)
        self.assertIs(self.rec(recs, p)["sha256_match"], False)

    def test_a_sha_prefix_matches(self):
        p = str(self.t / "small")
        rc, recs = self.run_main([{"path": p, "sha256": hashlib.sha256(b"hello").hexdigest()[:8]}])
        self.assertEqual(rc, 0)

    def test_protected_files_and_dirs_are_never_opened(self):
        rc, recs = self.run_main([{"path": str(self.t / "prot")}, {"path": str(self.t / "pdir")}])
        self.assertEqual(rc, 0)
        self.assertFalse(self.rec(recs, str(self.t / "prot"))["hashed"])
        d = self.rec(recs, str(self.t / "pdir"))
        self.assertEqual(d["entries"]["cv.npz"]["why_not"], "protected")
        self.assertNotIn("sha256", d["entries"]["cv.npz"])
        files_opened = [p for p, dfd in self.opened if dfd is not None or not Path(p).is_dir()]
        self.assertEqual(files_opened, [], "a protected file was opened")

    def test_no_hash_and_oversize_are_stat_only(self):
        (self.t / "huge").write_bytes(b"y" * 2048)
        rc, recs = self.run_main([{"path": str(self.t / "big")}, {"path": str(self.t / "huge")}])
        self.assertEqual(rc, 0)
        self.assertEqual(self.rec(recs, str(self.t / "big"))["why_not"], "nohash")
        self.assertIn("larger than", self.rec(recs, str(self.t / "huge"))["why_not"])
        self.assertEqual([p for p, _ in self.opened], [])

    def test_a_never_path_refuses_before_anything(self):
        for p in (self.t / "never", self.t / "never" / "nue.txt", self.t):
            rc, recs = self.run_main([{"path": str(self.t / "small")}, {"path": str(p)}])
            self.assertEqual(rc, 3, p)
            self.assertIn("never-path", recs[0]["refused"])
            self.assertEqual(self.opened, [])

    def test_directory_entries_follow_the_rule_and_links_are_not_followed(self):
        rc, recs = self.run_main([{"path": str(self.t / "d")}])
        self.assertEqual(rc, 0)
        e = self.rec(recs, str(self.t / "d"))["entries"]
        self.assertEqual(e["a"]["sha256"], hashlib.sha256(b"aaa").hexdigest())
        self.assertTrue(e["sub"]["not_descended"])
        self.assertEqual(e["link"]["why_not"], "not a regular file")
        self.assertEqual(e["link"]["stat"]["type"], "link")

    def test_a_missing_path_fails_that_entry_and_the_run_continues(self):
        rc, recs = self.run_main([{"path": str(self.t / "nope")}, {"path": str(self.t / "small")}])
        self.assertEqual(rc, 4)
        self.assertFalse(self.rec(recs, str(self.t / "nope"))["ok"])
        self.assertTrue(self.rec(recs, str(self.t / "small"))["hashed"])
        self.assertEqual(recs[-1]["failed"], 1)

    def test_refuses_without_o_noatime(self):
        m = load()
        m.ENTRIES = [{"path": str(self.t / "small")}]
        real = getattr(m.os, "O_NOATIME", None)
        if real is not None:
            delattr(m.os, "O_NOATIME")
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = m.main()
        finally:
            if real is not None:
                m.os.O_NOATIME = real
        self.assertEqual(rc, 3)
        self.assertIn("O_NOATIME", buf.getvalue())

    def test_bad_entries_refuse(self):
        for e in ({"path": "rel/path"}, {"path": str(self.t) + "/../x"}, {"path": str(self.t / "small"), "sha256": "XYZ"}):
            rc, recs = self.run_main([e])
            self.assertEqual(rc, 3, e)
        rc, _ = self.run_main([{"path": str(self.t / "small")}, {"path": str(self.t / "small")}])
        self.assertEqual(rc, 3)

    def test_a_file_changing_during_the_read_fails(self):
        p = self.t / "small"
        real_read = self.m.os.read
        state = {"done": False}

        def read(fd, n):
            b = real_read(fd, n)
            if b and not state["done"]:
                state["done"] = True
                with open(p, "ab") as fh:
                    fh.write(b"!")
            return b
        self.m.os.read = read
        try:
            rc, recs = self.run_main([{"path": str(p)}])
        finally:
            self.m.os.read = real_read
        self.assertEqual(rc, 4)
        self.assertIn("changed during the read", self.rec(recs, str(p))["error"])

    def test_the_shipped_path_list_is_valid_and_never_hashes_a_protected_or_no_hash_path(self):
        m = load()
        m.check_entries(m.ENTRIES)
        pols = {e["path"]: m.policy(e["path"]) for e in m.ENTRIES}
        for q in m.PROTECTED:   # each protected path is an entry, or has entries under it, all of them protected
            under = [p for p in pols if m.under(p, q)]
            self.assertTrue(under, q)
            self.assertEqual({pols[p] for p in under}, {"protected"}, q)
        for q in m.NO_HASH:
            self.assertEqual(pols.get(q), "nohash", q)
        self.assertNotIn("never", pols.values())
        self.assertTrue(any("bkg_dump.npz" in q for q in m.PROTECTED))
        for frag in ("s5p-20260926/bank_detector", "fd-f1-20261027/f1b3/prep", "2d-unfolding/baseline_flux"):
            hits = [e["path"] for e in m.ENTRIES if frag in e["path"]]
            self.assertTrue(hits, frag)
            for h in hits:
                self.assertEqual(m.policy(h), "protected", h)   # cov2d 12-01: these are never opened


if __name__ == "__main__":
    unittest.main()
