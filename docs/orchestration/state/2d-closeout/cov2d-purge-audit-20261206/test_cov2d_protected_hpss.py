#!/usr/bin/env python3
"""Tests for cov2d_protected_hpss.sh (purge audit B). A copy of the script runs under bash with every
/pscratch/sd/j/josephrb replaced by a temporary root (the embedded 36 and their sha re-pinned in the copy only),
PY pointed at this Python, and stub htar / hsi / hpssquota / sha256sum (and a GNU `stat -c %s` shim on macOS) on PATH.
macOS has no O_NOATIME, so the copy uses NA = 0, and the originals' atimes are set in the FUTURE, which a read here
leaves unchanged; a PAST atime is moved by a read, which is how the atime STOP is tested.
The stub htar and hsi follow ibu-chi's A9 harness (the real `htar -t` member-line format).
Usage: python3 -I -B test_cov2d_protected_hpss.py   (SRC may name a mutant copy)"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("SRC", HERE / "cov2d_protected_hpss.sh"))
REAL_P = "/pscratch/sd/j/josephrb"
REL = ["MINERvA-OmniFold/2d-unfolding/baseline_flux/playlist_flux_audit.root",
       "fd-1b-staged-20261102/stage1/in/flux_universes.npz", "fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz"]

HSI = r'''#!/bin/bash
# stub hsi -q "<cmd> <args>"; HPSS paths map under $FAKE_HPSS; every call is logged
[ "$1" = -q ] && shift
echo "HSI $1 CWD $(pwd)" >> "$FAKE_HPSS/hsi-args.log"
set -- $1
c=$1; shift
case $c in
  mkdir) [ "$1" = -p ] && shift; mkdir -p "$FAKE_HPSS$1";;
  ls) [ "$1" = -l ] && shift; for p in "$@"; do ls -l "$FAKE_HPSS$p" || exit 64; done;;
  put) [ -n "$STUB_PUT_FAIL" ] && exit 72; src=$1; dst=$3; mkdir -p "$(dirname "$FAKE_HPSS$dst")"; cp "$src" "$FAKE_HPSS$dst" || exit 70
       [ -n "$STUB_TOUCH_ORIG" ] && python3 -c 'import os,sys,time; t=time.time()+7*86400; os.utime(sys.argv[1], (t, os.lstat(sys.argv[1]).st_mtime))' "$STUB_TOUCH_ORIG"
       echo "put '$src' : '$dst'";;
  get) dst=$1; src=$3; cp "$FAKE_HPSS$src" "$dst" || exit 71
       [ -n "$STUB_GET_CORRUPT" ] && printf 'x' >> "$dst"
       echo "get '$dst' : '$src'";;
  hashcreate) [ -f "$FAKE_HPSS$1" ] && echo "abc (md5) $1";;
  hashverify) [ -n "$STUB_HV_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "$1: (md5) OK";;
  mv) [ -n "$STUB_MV_FAIL" ] && exit 1; mv "$FAKE_HPSS$1" "$FAKE_HPSS$2";;
  *) exit 65;;
esac
'''
QUOTA = r'''#!/bin/bash
echo "| josephrb usage on HPSS charged to m3246 |  ${STUB_USED:-446.01GiB} |   ${STUB_QUOTA:-512.00GiB} |          87.1% |"
'''
STAT = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
assert a[:2] == ["-c", "%s"], a
print(os.lstat([x for x in a[2:] if x != "--"][0]).st_size)
'''


class Harness(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.t.name))
        self.P = self.base / "p"
        self.hpss = self.base / "hpss"
        self.hpss.mkdir()
        future = time.time() + 30 * 86400
        self.orig = []
        for r in REL:
            f = self.P / r
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(os.urandom(200 + len(r)))
            os.utime(f, (future, os.lstat(f).st_mtime))
            self.orig.append(f)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        stubs = {"hsi": HSI, "hpssquota": QUOTA}
        if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
            stubs["stat"] = STAT
        realtar = shutil.which("tar")
        stubs["tar"] = ("#!/bin/bash\n# real tar; with STUB_TAR_EXTRA set, a create also appends one extra member\n"
                        f'{realtar} "$@" || exit $?\n'
                        'if [ -n "$STUB_TAR_EXTRA" ] && [ "$1" = -cf ]; then echo extra > EXTRA.txt; '
                        f'{realtar} -rf "$2" EXTRA.txt; rm -f EXTRA.txt; fi\n')
        real = shutil.which("sha256sum")
        self.shalog = self.base / "sha256sum-args.log"
        stubs["sha256sum"] = ("#!/bin/bash\n"
                              f'for a in "$@"; do echo "ARG $a CWD $(pwd)" >> {self.shalog}; done\n'
                              f'exec {real} "$@"\n')
        for n, body in stubs.items():
            f = self.bin / n
            f.write_text(body)
            f.chmod(f.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        for root, dirs, files in os.walk(self.base):
            for n in files:
                try:
                    os.chmod(os.path.join(root, n), 0o600)
                except OSError:
                    pass
        self.t.cleanup()

    def script(self, extra=(), repin=True):
        s = SRC.read_text()
        for old, new in (("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PY={sys.executable}\n"),
                         ("H=/home/j/josephrb/cov2d-protected-hpss-20261206\n", "H=/home/j/josephrb/test-hpss\n"),
                         ('NA = getattr(os, "O_NOATIME", None)\n', "NA = 0   # the test host has no O_NOATIME\n"),
                         *extra):
            self.assertEqual(s.count(old), 1, old)
            s = s.replace(old, new)
        s = s.replace(REAL_P, str(self.P))
        if repin:
            prot = s.split("PROTECTED='", 1)[1].split("'", 1)[0]
            sha = hashlib.sha256((prot + "\n").encode()).hexdigest()
            old = s.split("PROTECTED_SHA256=", 1)[1].split("\n", 1)[0]
            s = s.replace("PROTECTED_SHA256=" + old, "PROTECTED_SHA256=" + sha, 1)
        f = self.base / "b.sh"
        f.write_text(s)
        return f

    def run_it(self, env=None, extra=(), repin=True):
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss),
                 COPYFILE_DISABLE="1", **(env or {}))    # macOS bsdtar: no AppleDouble ._ members (GNU tar has none)
        p = subprocess.run(["bash", str(self.script(extra, repin))], capture_output=True, text=True, env=e, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / "home/j/josephrb/test-hpss/cov2d-protected-20261206.tar"

    def part(self):
        return self.hpss / "home/j/josephrb/test-hpss/cov2d-protected-20261206.tar.part"

    def lane(self):
        return self.P / "cov2d-protected-hpss-20261206"


class TestHappyPath(Harness):
    def test_archive_verified_and_renamed(self):
        before = [os.lstat(f) for f in self.orig]
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.final().exists())
        self.assertFalse(self.part().exists())
        self.assertIn("retrieval cmp: identical", out)
        self.assertIn("staged 3 originals with O_NOATIME, every atime unchanged", out)
        self.assertIn("retrieved and equal to the staged digests: 3 of 3; files extracted: 3", out)
        after = [os.lstat(f) for f in self.orig]
        self.assertEqual([s.st_atime_ns for s in before], [s.st_atime_ns for s in after])
        rec = json.loads((self.lane() / "hpss/originals.json").read_text())
        self.assertEqual([r["path"] for r in rec], [str(f) for f in self.orig])
        for r, f in zip(rec, self.orig):
            self.assertEqual(r["sha256"], hashlib.sha256(f.read_bytes()).hexdigest())
            self.assertEqual(r["atime_before_ns"], r["atime_after_ns"])
        self.assertEqual((self.lane() / "hpss/originals-after.txt").read_text().count("UNCHANGED"), 3)

    def test_hsi_and_sha256sum_never_name_an_original(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        logs = (self.hpss / "hsi-args.log").read_text() + self.shalog.read_text()
        for f in self.orig:
            self.assertNotIn(str(f), logs)
        listed = (self.lane() / "hpss/files.txt").read_text().split()
        self.assertEqual(sorted(listed), sorted(REL))
        import tarfile
        with tarfile.open(self.final()) as tf:
            self.assertEqual(sorted(tf.getnames()), sorted(REL))

    def test_sha256sum_never_runs_in_the_originals_tree(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        cwds = {l.rsplit(" CWD ", 1)[1] for l in self.shalog.read_text().splitlines() if " CWD " in l}
        self.assertIn(f"{self.lane()}/stage", cwds)
        self.assertNotIn(str(self.P), cwds)

    def test_staged_copies_are_byte_equal_and_read_only(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        for r, f in zip(REL, self.orig):
            st = self.lane() / "stage" / r
            self.assertEqual(st.read_bytes(), f.read_bytes())
            self.assertEqual(stat.S_IMODE(os.lstat(st).st_mode), 0o400)


class TestStops(Harness):
    def assert_nothing_on_hpss(self):
        self.assertFalse(self.part().exists())
        self.assertFalse(self.final().exists())

    def test_moved_atime_stops_before_hpss(self):
        past = time.time() - 3 * 86400
        os.utime(self.orig[1], (past, os.lstat(self.orig[1]).st_mtime))
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("staged copy step refused", out)
        self.assert_nothing_on_hpss()

    def test_unprotected_file_refused_before_mkdir(self):
        x = self.P / "elsewhere/a.npz"
        x.parent.mkdir(parents=True)
        x.write_bytes(b"a")
        rc, out = self.run_it(extra=((f'$P/fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz"\n', '$P/elsewhere/a.npz"\n'),))
        self.assertEqual(rc, 9, out)
        self.assertIn("is not a protected path or under one", out)
        self.assertFalse(self.lane().exists())

    def test_symlinked_component_refused_before_mkdir(self):
        d = self.P / "fd-1b-staged-20261102/stage1"
        real = self.P / "fd-1b-staged-20261102/stage1-real"
        d.rename(real)
        d.symlink_to(real)
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("has a symlinked component", out)
        self.assertFalse(self.lane().exists())

    def test_link_file_refused(self):
        f = self.orig[0]
        tgt = f.with_name("real.root")
        f.rename(tgt)
        f.symlink_to(tgt)
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assert_nothing_on_hpss()

    def test_existing_lane_refused(self):
        self.lane().mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("exists", out)

    def test_changed_protected_list_refused(self):
        rc, out = self.run_it(repin=False)
        self.assertEqual(rc, 9, out)
        self.assertIn("differs from its pinned sha256", out)
        self.assertFalse(self.lane().exists())

    def test_quota_refused(self):
        rc, out = self.run_it(env={"STUB_USED": "512.00GiB", "STUB_QUOTA": "512.00GiB"})
        self.assertEqual(rc, 9, out)
        self.assertIn("does not fit the HPSS quota", out)
        self.assert_nothing_on_hpss()

    def test_existing_archive_name_refused(self):
        d = self.hpss / "home/j/josephrb/test-hpss"
        d.mkdir(parents=True)
        (d / "cov2d-protected-20261206.tar.part").write_bytes(b"old")
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("already holds an archive name", out)

    def test_local_tar_with_an_extra_member_stops_before_hpss(self):
        rc, out = self.run_it(env={"STUB_TAR_EXTRA": "1"})
        self.assertEqual(rc, 9, out)
        self.assertIn("the local tar does not list exactly the staged files", out)
        self.assert_nothing_on_hpss()

    def test_put_failure_stops(self):
        rc, out = self.run_it(env={"STUB_PUT_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP: hsi put rc", out)
        self.assertFalse(self.final().exists())

    def test_rename_failure_reported(self):
        rc, out = self.run_it(env={"STUB_MV_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())

    def test_existing_partial_lane_refused(self):
        Path(str(self.lane()) + ".partial").mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertFalse(self.lane().exists())

    def test_hashverify_failure_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HV_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())
        self.assertTrue(self.part().exists())

    def test_corrupt_retrieval_not_renamed(self):
        rc, out = self.run_it(env={"STUB_GET_CORRUPT": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP: the retrieved tar differs", out)
        self.assertFalse(self.final().exists())
        self.assertTrue(self.part().exists())

    def test_original_atime_moved_during_archive_not_renamed(self):
        rc, out = self.run_it(env={"STUB_TOUCH_ORIG": str(self.orig[2])})
        self.assertEqual(rc, 1, out)
        self.assertIn("CHANGED", (self.lane() / "hpss/originals-after.txt").read_text())
        self.assertFalse(self.final().exists())


class TestStatic(unittest.TestCase):
    def test_originals_opened_only_with_noatime_and_nofollow(self):
        s = SRC.read_text()
        self.assertEqual(s.count("fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)"), 1)
        self.assertNotIn("except PermissionError", s)          # no fallback open
        import re
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
        self.assertIsNone(re.search(r"(^|[;&|(]\s*)htar\s", code, re.M))      # htar is never invoked
        self.assertNotIn("tar -h", s); self.assertNotIn("--dereference", s)

    def test_files_are_the_three(self):
        s = SRC.read_text()
        block = s.split('FILES="', 1)[1].split('"', 1)[0].split()
        self.assertEqual(block, ["$P/" + r for r in REL])


if __name__ == "__main__":
    unittest.main(verbosity=1)
