#!/usr/bin/env python3
"""Tests for eavail139_lstat.py (the MINOS_0 rerun's kept-npz lstat, EAVAIL139-BINDING-2.md 10.13): it never opens
the file; its receipt passes the job driver's own receipt check; the after step exits 3 on any identity change, 2 on
a bad before receipt or usage, 1 on an OSError, and 3 on a path that is not a regular file."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eavail139_b2_job as job  # noqa: E402

TOOL = str(HERE / "eavail139_lstat.py")


def run(*argv):
    p = subprocess.run([sys.executable, "-I", "-B", TOOL, *argv], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class TestLstat(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(prefix="b2-lstat-")
        self.addCleanup(self.td.cleanup)
        self.d = Path(self.td.name).resolve()
        self.npz = self.d / "kept.npz"
        self.npz.write_bytes(b"x" * 100)
        os.utime(self.npz, ns=(1_000_000_000, 2_000_000_000))
        self.out = self.d / "out"
        self.out.mkdir()
        self.before = self.out / "lstat-before.json"
        self.after = self.out / "lstat-after.json"

    def test_before_then_after_unchanged_is_clean_and_never_reads(self):
        rc, so, se = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 0, se)
        rc, so, se = run("--path", str(self.npz), "--out", str(self.after), "--before", str(self.before))
        self.assertEqual(rc, 0, se)
        body = json.loads(so)
        self.assertEqual((body["out"], body["atime_changed"], body["differ"]), (str(self.after), [], []))
        st = os.lstat(self.npz)
        self.assertEqual(st.st_atime_ns, 1_000_000_000)          # never opened: the atime set above stands
        rec = json.loads(self.after.read_text())
        self.assertEqual(rec["lstat"]["size"], 100)
        self.assertEqual(rec["lstat"]["mtime_ns"], 2_000_000_000)
        self.assertEqual(rec["lstat"]["ino"], st.st_ino)
        self.assertEqual(rec["reads"][0]["path"], str(self.npz))

    def test_the_kept_file_is_never_opened(self):
        """read rr0-2 (MINOR): an open of the npz fails this test on any mount (the atime test alone passes on noatime)"""
        import builtins, contextlib, io, unittest.mock  # io.open too: pathlib's read_bytes calls it (read rr0-3)
        sys.path.insert(0, str(HERE))
        import eavail139_lstat as lst
        seen = []
        real_open, real_os_open = builtins.open, os.open
        def spy_open(f, *a, **k):
            seen.append(os.fspath(f) if not isinstance(f, int) else f)
            return real_open(f, *a, **k)
        def spy_os_open(f, *a, **k):
            seen.append(os.fspath(f))
            return real_os_open(f, *a, **k)
        with unittest.mock.patch.object(builtins, "open", spy_open), unittest.mock.patch.object(os, "open", spy_os_open), \
                unittest.mock.patch.object(io, "open", spy_open), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lst.main(["--path", str(self.npz), "--out", str(self.before)]), 0)
            self.assertEqual(lst.main(["--path", str(self.npz), "--out", str(self.after), "--before", str(self.before)]), 0)
        self.assertNotIn(str(self.npz), seen)
        self.assertIn(str(self.before), seen)                # the spy sees the opens the tool does make

    def test_the_receipt_passes_the_drivers_receipt_check(self):
        rc, so, _ = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 0)
        s = {"name": "lstat-before-X", "kind": "tool", "receipt": str(self.before), "inputs": [str(self.npz)],
             "argv": ["--path", str(self.npz), "--out", str(self.before)], "tool_cwd": str(self.d)}
        cfg = {"protected": [str(self.d / "elsewhere")]}
        digest, rec, moved = job.receipt_checks(cfg, s, json.loads(so))
        self.assertEqual((rec["atime_changed"], moved), ([], []))

    def test_each_identity_change_exits_3(self):
        cases = {
            "mtime_ns": lambda: os.utime(self.npz, ns=(1_000_000_000, 3_000_000_000)),
            "size": lambda: self.npz.write_bytes(b"x" * 101),
            # the old file is kept (renamed aside), so the filesystem cannot hand its inode to the new one (ext4
            # reuses a freed inode at once: the VM dry run, 2026-12-11)
            "ino": lambda: (self.npz.rename(self.d / "replaced.npz"), self.npz.write_bytes(b"y" * 100),
                            os.utime(self.npz, ns=(1_000_000_000, 2_000_000_000))),
            "mode": lambda: os.chmod(self.npz, 0o600),
            "nlink": lambda: os.link(self.npz, self.d / "second-link"),
        }
        for k, change in cases.items():
            with self.subTest(field=k):
                self.setUp()
                rc, _, se = run("--path", str(self.npz), "--out", str(self.before))
                self.assertEqual(rc, 0, se)
                change()
                rc, so, se = run("--path", str(self.npz), "--out", str(self.after), "--before", str(self.before))
                self.assertEqual(rc, 3, se)
                self.assertIn(k, json.loads(so)["differ"])
                self.assertIn("changed since the before step", se)
                self.assertTrue(self.after.is_file())       # the receipt of what changed is kept

    def test_ctime_moves_with_a_metadata_change_and_is_compared(self):
        rc, _, _ = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 0)
        rec = json.loads(self.before.read_text())
        rec["lstat"]["ctime_ns"] += 1
        self.before.write_text(json.dumps(rec))
        rc, so, _ = run("--path", str(self.npz), "--out", str(self.after), "--before", str(self.before))
        self.assertEqual((rc, json.loads(so)["differ"]), (3, ["ctime_ns"]))

    def test_an_atime_change_is_recorded_not_compared(self):
        """a read moves only the atime (the kernel's update leaves ctime alone; utime here would move ctime too, so
        the before receipt's atime is moved instead)"""
        rc, _, _ = run("--path", str(self.npz), "--out", str(self.before))
        rec = json.loads(self.before.read_text())
        rec["lstat"]["atime_ns"] += 5
        self.before.write_text(json.dumps(rec))
        rc, so, se = run("--path", str(self.npz), "--out", str(self.after), "--before", str(self.before))
        self.assertEqual((rc, json.loads(so)["differ"]), (0, []), se)
        self.assertEqual(json.loads(self.after.read_text())["lstat"]["atime_ns"], 1_000_000_000)

    def test_a_symlink_or_a_directory_is_not_followed(self):
        link = self.d / "link.npz"
        link.symlink_to(self.npz)
        for p in (link, self.d):
            with self.subTest(p=p.name):
                rc, _, se = run("--path", str(p), "--out", str(self.out / f"r-{p.name}.json"))
                self.assertEqual(rc, 3, se)
                self.assertIn("not a regular file", se)

    def test_a_missing_file_is_an_oserror(self):
        rc, _, se = run("--path", str(self.d / "absent.npz"), "--out", str(self.before))
        self.assertEqual(rc, 1, se)
        self.assertFalse(self.before.exists())

    def test_a_bad_before_receipt_or_usage_refuses_2(self):
        bad = self.out / "bad.json"
        # each case names this path, so the path check (read rr0-1) cannot stand in for the one under test
        for text in ("not json", json.dumps({"no": "lstat", "path": str(self.npz)}),
                     json.dumps({"lstat": [1], "path": str(self.npz)})):
            with self.subTest(text=text):
                bad.write_text(text)
                tgt = self.out / "a.json"
                if tgt.exists():
                    tgt.unlink()
                rc, _, se = run("--path", str(self.npz), "--out", str(tgt), "--before", str(bad))
                self.assertEqual(rc, 2, se)
        for argv in ([], ["--path", str(self.npz)], ["--out", "x", "--path", str(self.npz)],
                     ["--path", "rel.npz", "--out", str(self.before)],
                     ["--path", str(self.npz), "--out", str(self.before), "--after", "x"]):
            with self.subTest(argv=argv):
                self.assertEqual(run(*argv)[0], 2)

    def test_two_samples_that_differ_exit_3(self):
        """read rr0-1 (MAJOR): both lstats of this step are of a regular file and agree in identity (the path changed
        to a link, or was replaced, between them)"""
        import contextlib, io, unittest.mock
        sys.path.insert(0, str(HERE))
        import eavail139_lstat as lst
        real = lst.row(str(self.npz))
        cases = {"replaced": dict(real, ino=real["ino"] + 1), "became a link": dict(real, regular=False)}
        for name, second in cases.items():
            with self.subTest(case=name):
                tgt = self.out / f"{name}.json"
                seq = iter([real, second])
                with unittest.mock.patch.object(lst, "row", lambda p: next(seq)), \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                    rc = lst.main(["--path", str(self.npz), "--out", str(tgt)])
                self.assertEqual(rc, 3, err.getvalue())
                self.assertFalse(tgt.exists())

    def test_a_before_receipt_of_another_path_refuses(self):
        other = self.d / "other.npz"
        other.write_bytes(b"x" * 100)
        os.utime(other, ns=(1_000_000_000, 2_000_000_000))
        rc, _, _ = run("--path", str(other), "--out", str(self.before))
        self.assertEqual(rc, 0)
        rec = json.loads(self.before.read_text())          # the other file's identity, put in this file's place
        rec["lstat"] = {k: v for k, v in json.loads(run("--path", str(self.npz), "--out",
                                                         str(self.out / "x.json"))[1])["lstat"].items()}
        self.before.write_text(json.dumps(rec))
        rc, _, se = run("--path", str(self.npz), "--out", str(self.after), "--before", str(self.before))
        self.assertEqual(rc, 2, se)
        self.assertIn("is of", se)

    def test_a_linked_before_receipt_or_receipt_directory_refuses(self):
        """read rr0-1 (MINOR): the before receipt is never read through a link, and neither receipt's directory may
        hold a link"""
        rc, _, _ = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 0)
        good = self.d / "elsewhere.json"
        good.write_text(self.before.read_text())            # a valid receipt of this path, reached through a link
        link = self.out / "linked-before.json"
        link.symlink_to(good)
        rc, _, se = run("--path", str(self.npz), "--out", str(self.after), "--before", str(link))
        self.assertEqual(rc, 2, se)
        self.assertFalse(self.after.exists())
        ldir = self.d / "linked-out"
        ldir.symlink_to(self.out)
        for argv in (["--path", str(self.npz), "--out", str(ldir / "a.json")],
                     ["--path", str(self.npz), "--out", str(self.out / "b.json"), "--before", str(ldir / self.before.name)]):
            with self.subTest(argv=argv[-1]):
                rc, _, se = run(*argv)
                self.assertEqual(rc, 2, se)
                self.assertIn("does not resolve to itself", se)

    def test_the_driver_refuses_a_before_receipt_changed_since_it_was_written(self):
        """read rr0-1 (MAJOR): the after step consumes the before step, so the driver re-hashes its receipt first"""
        rc, so, _ = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 0)
        import hashlib
        rec = json.loads(self.before.read_text())
        produced = {"lstat-before-X": {"receipt": str(self.before), "record": rec,
                                       "receipt_sha256": hashlib.sha256(self.before.read_bytes()).hexdigest()}}
        s = {"name": "lstat-after-X", "kind": "tool", "consumes": [{"step": "lstat-before-X", "field": "path",
                                                                     "out": str(self.npz)}]}
        self.before.write_text(self.before.read_text() + " ")
        with self.assertRaises(job.Refused) as cm:
            job.step_tool({"out": str(self.out)}, s, produced, [{}])
        self.assertIn("changed since lstat-before-X wrote it", str(cm.exception))

    def test_an_existing_receipt_is_never_overwritten(self):
        self.before.write_text("kept")
        rc, _, se = run("--path", str(self.npz), "--out", str(self.before))
        self.assertEqual(rc, 1, se)
        self.assertEqual(self.before.read_text(), "kept")


if __name__ == "__main__":
    unittest.main()
