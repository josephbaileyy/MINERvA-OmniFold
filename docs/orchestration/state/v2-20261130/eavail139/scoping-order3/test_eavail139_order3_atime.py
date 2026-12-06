#!/usr/bin/env python3
"""Tests for eavail139_order3_atime.py on a synthetic tree (roots patched): depth limits, links recorded and not
followed, no file opened, the warn/purge flags from set atimes, and every refusal (protected relation, edited list,
missing root, overflow)."""
import builtins
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail139_order3_atime as oa  # noqa: E402

DAY = 86400


def run(roots):
    buf = io.StringIO()
    with mock.patch.object(oa, "ROOTS", roots), redirect_stdout(buf):
        rc = oa.main()
    return rc, json.loads(buf.getvalue())


class TestListing(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        r = Path(os.path.realpath(self.t.name))      # macOS: /var -> /private/var; roots must resolve to themselves
        now = time.time()
        (r / "work" / "task1" / "deep").mkdir(parents=True)
        (r / "work" / "task1" / "a.root").write_bytes(b"x" * 10)
        (r / "work" / "task1" / "deep" / "hidden.txt").write_text("y")
        (r / "work" / "old.root").write_bytes(b"z" * 3)
        os.utime(r / "work" / "old.root", (now - 60 * DAY, now - 200 * DAY))     # atime 60 d: past purge
        os.utime(r / "work" / "task1" / "a.root", (now - 50 * DAY, now - 70 * DAY))  # 50 d: warn only
        (r / "work" / "fresh.root").write_text("f")
        os.utime(r / "work" / "fresh.root", (now - 1 * DAY, now - 300 * DAY))    # old mtime, fresh atime: no flag
        (r / "outside").mkdir()
        (r / "outside" / "secret.root").write_text("s")
        os.symlink(r / "outside", r / "work" / "link")
        (r / "single.gst.root").write_bytes(b"g" * 7)
        self.r = r

    def tearDown(self):
        self.t.cleanup()

    def test_depth_links_and_flags(self):
        rc, rec = run([(str(self.r / "work"), 2), (str(self.r / "single.gst.root"), 0)])
        self.assertEqual(rc, 0)
        w = rec["roots"][str(self.r / "work")]
        rels = {row[0]: row for row in w["rows"]}
        self.assertIn("task1/a.root", rels)
        self.assertIn("task1/deep", rels)                  # listed at depth 2 ...
        self.assertNotIn("task1/deep/hidden.txt", rels)    # ... but not descended
        self.assertEqual(rels["link"][1], "lnk")
        self.assertFalse(any(k.startswith("link/") for k in rels), "a symlink was followed")
        self.assertIn("old.root", w["past_purge"])
        self.assertIn("old.root", w["warn"])
        self.assertIn("task1/a.root", w["warn"])
        self.assertNotIn("task1/a.root", w["past_purge"])
        self.assertNotIn("fresh.root", w["warn"])           # purge follows atime, not mtime
        self.assertEqual(rels["old.root"][2], 3)
        s = rec["roots"][str(self.r / "single.gst.root")]
        self.assertEqual((s["n"], s["n_reg"], s["bytes_reg"]), (1, 1, 7))
        self.assertGreaterEqual(w["oldest_atime_days"], 59.9)

    def test_no_file_is_opened(self):
        def boom(*a, **k):
            raise AssertionError(f"opened {a[:1]}")
        with mock.patch.object(builtins, "open", boom), mock.patch.object(os, "open", boom):
            rc, _ = run([(str(self.r / "work"), 2)])
        self.assertEqual(rc, 0)

    def test_atime_is_not_moved(self):
        before = os.lstat(self.r / "work" / "old.root").st_atime_ns
        run([(str(self.r / "work"), 2)])
        self.assertEqual(os.lstat(self.r / "work" / "old.root").st_atime_ns, before)

    def test_missing_root_is_rc6_and_others_still_listed(self):
        rc, rec = run([(str(self.r / "nope"), 1), (str(self.r / "single.gst.root"), 0)])
        self.assertEqual(rc, 6)
        self.assertTrue(rec["roots"][str(self.r / "nope")]["missing"])
        self.assertEqual(rec["roots"][str(self.r / "single.gst.root")]["n_reg"], 1)

    def test_symlinked_ancestor_refused_before_any_listing(self):
        os.symlink(self.r / "work", self.r / "alias")
        # realpath itself lstat()s path components; what must not happen first is any listing or walk of a root
        with mock.patch.object(os, "scandir", side_effect=AssertionError("listed before the refusal")), \
                mock.patch.object(oa, "walk", side_effect=AssertionError("walked before the refusal")):
            rc, rec = run([(str(self.r / "single.gst.root"), 0), (str(self.r / "alias" / "task1"), 1)])
        self.assertEqual(rc, 3)
        self.assertEqual(rec["refused"], "a root has a symlinked component")
        self.assertEqual(rec["pairs"][0][0], str(self.r / "alias" / "task1"))

    def test_overflow_is_rc5(self):
        with mock.patch.object(oa, "MAX_ENTRIES", 3):
            rc, rec = run([(str(self.r / "work"), 2)])
        self.assertEqual(rc, 5)
        self.assertTrue(rec["roots"][str(self.r / "work")]["overflow"])


class TestRefusals(unittest.TestCase):
    def test_protected_relations_refused_before_any_stat(self):
        prot = oa.protected_paths()
        with mock.patch.object(os, "lstat", side_effect=AssertionError("stat before the refusal")):
            for root in (prot[4], prot[4] + "/x.root", os.path.dirname(prot[4])):
                with self.subTest(root=root):
                    rc, rec = run([(root, 1)])
                    self.assertEqual(rc, 3)
                    self.assertEqual(rec["refused"], "protected relation")

    def test_edited_protected_list_refused(self):
        with mock.patch.object(oa, "PROTECTED", oa.PROTECTED.replace("/ll5d-null-r1\n", "/ll5d-null-r2\n")):
            rc, rec = run([("/nonexistent", 0)])
        self.assertEqual(rc, 3)
        self.assertIn("pinned sha256", rec["refused"])

    def test_real_roots_relate_to_no_protected_path(self):
        prot = oa.protected_paths()
        self.assertEqual(len(prot), 36)
        self.assertEqual([(r, q) for r, _ in oa.ROOTS for q in prot if oa.relation(r, q)], [])

    def test_relation(self):
        self.assertEqual(oa.relation("/a/b", "/a/b/"), "EQUAL")
        self.assertEqual(oa.relation("/a/b/c", "/a/b"), "UNDER")
        self.assertEqual(oa.relation("/a", "/a/b"), "ABOVE")
        self.assertIsNone(oa.relation("/a/bc", "/a/b"))


if __name__ == "__main__":
    unittest.main()
