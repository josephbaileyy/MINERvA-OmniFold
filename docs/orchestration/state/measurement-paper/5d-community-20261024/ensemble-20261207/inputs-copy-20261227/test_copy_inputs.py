#!/usr/bin/env python3
"""Tests of copy_inputs.py with made-up files of a few kilobytes: python3 -I -B test_copy_inputs.py. They run here and again on the login node, in its
memory, before the job is submitted. Nothing outside the test's own folder is read or written; the quota command is a stand-in."""
import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import signal
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("copy_inputs", HERE / "copy_inputs.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
QUOTA = "Project   Usage  Quota  Percent  Usage  Quota  Percent\n-----  ----\nm3246   {used}   102400   92   {files}   75000000   52\n"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Copy(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(self.clean)
        self.src, self.out, self.dest = self.d / "scratch", self.d / "run", self.d / "project/new"
        for x in (self.src, self.out, self.dest.parent):
            x.mkdir()
        self.files = {"b/z/first.npz": b"1" * 9000, "a/out/second.npz": b"two" * 5000, "a/out/third.json": b"3\n"}
        for n, b in self.files.items():
            (self.src / n).parent.mkdir(parents=True, exist_ok=True)
            (self.src / n).write_bytes(b)
            os.utime(self.src / n, ns=(10**18, 15 * 10**17))                       # read before it was written: any ordinary read would move the time
        self.lines = ["\t".join(C.COLUMNS)] + ["\t".join([str(i), "g", n, str(len(b)), sha(b), "docs/record.json"]) for i, (n, b) in enumerate(self.files.items(), 1)]
        self.quota, self.job = {"used": 94350, "files": 39302257}, 100
        self.addCleanup(setattr, C, "CHUNK", C.CHUNK)
        C.CHUNK = 4096
        self.addCleanup(setattr, C.subprocess, "run", subprocess.run)
        C.subprocess.run = self.cfsquota

    def clean(self):
        subprocess.Popen(["chmod", "-R", "u+w", str(self.d)]).wait()
        shutil.rmtree(self.d)

    def cfsquota(self, argv, **k):
        self.assertEqual(argv, ["cfsquota", "m3246"])
        return subprocess.CompletedProcess(argv, self.quota.get("rc", 0), QUOTA.format(**self.quota), "")

    def go(self, mode="first", want=None):
        raw = ("\n".join(self.lines) + "\n").encode()
        (self.d / "files.tsv").write_bytes(raw)
        self.job += 1
        C.WROTE, text = False, io.StringIO()
        with contextlib.redirect_stdout(text):
            rc = C.main([mode, str(self.d / "files.tsv"), want or sha(raw), str(self.src), str(self.dest), str(self.out), str(self.job)])
        return rc, text.getvalue()

    def stops(self, rc, why, mode="first", **k):
        got, text = self.go(mode, **k)
        self.assertEqual(got, rc, text)
        self.assertIn(why, text.splitlines()[-1])
        self.assertTrue(text.splitlines()[-1].startswith("STOP "))
        return text

    def tree(self, top):
        return {str(p.relative_to(top)): p.read_bytes() for p in sorted(top.rglob("*")) if p.is_file()}

    def state(self):
        out = {}
        for n in self.files:
            s = os.lstat(self.src / n)
            out[n] = (s.st_ino, s.st_size, s.st_mode, s.st_atime_ns, s.st_mtime_ns, s.st_ctime_ns)
        return out

    def killed(self, writes):
        """A first run in a process of its own, killed at its write number `writes`."""
        pid = os.fork()
        if pid == 0:
            real, n = os.write, [0]

            def write(fd, b):
                n[0] += 1
                if n[0] == writes:
                    os.kill(os.getpid(), signal.SIGKILL)
                return real(fd, b)
            C.os.write = write
            with contextlib.suppress(BaseException):
                self.go()
            os._exit(1)
        self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), -signal.SIGKILL)

    def test_a_first_run(self):
        before = self.state()
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        self.assertRegex(text.splitlines()[-1], r"^DONE files=3 bytes=24002 copied=3 already_there=0 access_times_moved=0 temporary_left=0 report_sha256=[0-9a-f]{64}$")
        self.assertEqual(self.state(), before)                                    # the source: same files, same times, also the access times
        got = self.tree(self.dest)
        report = got.pop("REPORT-101.tsv")
        self.assertEqual(got, self.files)
        self.assertEqual(self.tree(self.out), {"REPORT-101.tsv": report})
        rows = [x.split("\t") for x in report.decode().splitlines()]
        self.assertEqual(rows[0], C.REPORT)
        for i, (r, (n, b)) in enumerate(zip(rows[1:], self.files.items(), strict=True), 1):
            self.assertEqual(r, [str(i), "g", n, str(len(b)), f"{self.src}/{n}", f"{self.dest}/{n}", sha(b), sha(b), sha(b), "docs/record.json", "copied"])
        self.assertEqual([x for x in text.splitlines() if '"copied"' in x][0].split('"path": "')[1].split('"')[0], "b/z/first.npz")   # the list's order
        self.stops(9, "exists; a first run needs a new folder")

    def test_nothing_is_written_when_a_check_before_fails(self):
        def nothing(why, mode="first", **k):
            self.stops(9, why, mode, **k)
            self.assertEqual((self.tree(self.dest.parent), self.dest.exists(), self.tree(self.out)), ({}, False, {}))
        nothing("the list does not have the given sha256", want="0" * 64)
        for q in ({"used": 97280, "files": 1}, {"used": 1, "files": 74249895}, {"used": 1, "files": 1, "rc": 1}):
            self.quota = q
            nothing("cfsquota gave no" if "rc" in q else "the project space has")
        self.quota = {"used": 97279, "files": 74249894}                            # just enough room, so the next checks decide
        for bad in ("../x.npz", "/a/x.npz", "a//x.npz", "a/./x.npz", "a/x y.npz"):
            keep, self.lines[2] = self.lines[2], self.lines[2].replace("a/out/second.npz", bad)
            nothing("is not a plain relative path")
            self.lines[2] = keep
        self.lines.append(self.lines[1].replace("1\t", "4\t", 1))
        nothing("names a path twice")
        self.lines.pop()
        (self.dest.parent / C.OLD_COPY).mkdir()
        self.stops(9, C.OLD_COPY + " exists")
        (self.dest.parent / C.OLD_COPY).rmdir()
        third = self.src / "a/out/third.json"
        third.write_bytes(b"3\n4")
        nothing("has 3 bytes, not 2")
        third.rename(self.d / "elsewhere")
        nothing("No such file")
        third.symlink_to(self.d / "elsewhere")
        nothing("is not a plain file")
        third.unlink()
        (self.d / "elsewhere").write_bytes(b"3\n")
        (self.d / "elsewhere").rename(third)
        rc, text = self.go()
        self.assertEqual(rc, 0, text)

    def test_a_wrong_sum_at_the_source(self):
        (self.src / "a/out/second.npz").write_bytes(b"TWO" * 5000)
        self.stops(1, "the sha256 read at the source is")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})     # no final name for it, no later file
        self.assertEqual(self.tree(self.out), {})

    def test_a_copy_that_reads_back_differently(self):
        real = os.write

        def write(fd, b):                                                          # one byte goes wrong on its way to the disk
            return real(fd, b"X" + bytes(b)[1:] if bytes(b[:3]) == b"two" else b)
        self.addCleanup(setattr, C.os, "write", real)
        C.os.write = write
        self.stops(1, "the copy reads back as")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})

    def test_a_copy_that_changes_before_the_second_reading(self):
        real = C.copy_one

        def copy_one(r, *a):
            got = real(r, *a)
            if r["order"] == "3":
                p = self.dest / "b/z/first.npz"
                p.chmod(0o640)
                p.write_bytes(b"0" * 9000)
            return got
        self.addCleanup(setattr, C, "copy_one", real)
        C.copy_one = copy_one
        self.stops(1, "the second reading gives")
        self.assertEqual(self.tree(self.out), {})

    def test_a_repeat_after_a_kill_in_the_middle_of_a_file(self):
        before = self.state()
        self.killed(5)                                                             # three writes for the first file, then inside the second
        there = self.tree(self.dest)
        self.assertEqual(set(there), {"b/z/first.npz", "a/out/second.npz.part-101"})
        self.assertLess(len(there["a/out/second.npz.part-101"]), 15000)
        kept = os.lstat(self.dest / "b/z/first.npz")
        self.stops(9, "a first run needs a new folder")
        self.job += 1
        rc, text = self.go("repeat")
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=2 already_there=1 access_times_moved=0 temporary_left=1 ", text.splitlines()[-1])
        got = self.tree(self.dest)
        self.assertEqual({n: got[n] for n in self.files}, self.files)
        self.assertEqual(got["a/out/second.npz.part-101"], there["a/out/second.npz.part-101"])           # neither used nor deleted
        self.assertEqual(os.lstat(self.dest / "b/z/first.npz"), kept)
        results = [x.split("\t")[-1] for x in got[f"REPORT-{self.job}.tsv"].decode().splitlines()[1:]]
        self.assertEqual(results, ["already there", "copied", "copied"])
        self.assertEqual(self.state(), before)

    def test_a_repeat_with_a_wrong_file_there(self):
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        p = self.dest / "a/out/third.json"
        p.unlink()
        q = self.dest / "a/out/second.npz"
        for bad, why in ((b"TWO" * 5000, "is already there with a wrong sha256"), (b"two", "has 3 bytes, not 15000")):
            q.chmod(0o640)
            q.write_bytes(bad)
            self.stops(9, why, "repeat")
            self.assertFalse(p.exists())                                           # it stops before it copies the missing one
            self.assertEqual(q.read_bytes(), bad)

    def test_a_repeat_when_the_first_run_wrote_nothing(self):
        rc, text = self.go("repeat")
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=3 already_there=0", text)
        rc, text = self.go("repeat")                                               # and once more, when all is there
        self.assertEqual(rc, 0, text)
        self.assertIn("copied=0 already_there=3", text)


if __name__ == "__main__":
    unittest.main()
