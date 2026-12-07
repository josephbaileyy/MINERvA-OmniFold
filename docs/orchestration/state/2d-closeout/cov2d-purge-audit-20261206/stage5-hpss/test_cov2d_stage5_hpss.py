#!/usr/bin/env python3
"""Tests for cov2d_stage5_hpss.sh and connect_stage5_hpss.sh (cov2d's small tape job; adapted from purge audit B's
test_cov2d_protected_hpss.py). A copy of the script runs under bash with every /pscratch/sd/j/josephrb replaced by a
temporary root, the PINS block (and TOTAL) rewritten for the test's small files (the embedded 36 re-pinned in the copy
only), PY pointed at this Python, and stub hsi / hpssquota / sha256sum / tar (and a GNU `stat -c %s` shim on macOS) on
PATH. macOS has no O_NOATIME, so the copy uses NA = 0, and the FILES' atimes are set in the FUTURE, which a read here
leaves unchanged; a PAST atime is moved by a read, which is how the atime STOP is tested. The stub hsi logs whether its
stdin is /dev/null-like (empty): a remote tool that could read the rest of the piped script fails the run.
The launcher's gates run with a fake ssh and pmset and real ssh-keygen certificates (as test_cfs_set2.py does).
The static checks compare the real PINS block with the committed records at pinned commits (git, read-only).
Usage: python3 -I -B test_cov2d_stage5_hpss.py   (SRC may name a mutant copy of the script, LSRC of the launcher;
REPO a checkout holding the records, by default this file's own)"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("SRC", HERE / "cov2d_stage5_hpss.sh"))
LSRC = Path(os.environ.get("LSRC", HERE / "connect_stage5_hpss.sh"))
REAL_P = "/pscratch/sd/j/josephrb"
NAMES = ["flux_integral_universes_MEFHC.root", "libRooUnfold.so", "data_5731000.root", "data_5721000.root",
         "g2r_map_uni-staged.npz"]
REL = ["ibucov-f-run2/stage/" + n for n in NAMES]
# the committed records (read-only, by git): staged.txt / remap.txt at ce1ccc80, raw.tsv at b36d6929, HELD and the
# removal manifest at main c5398758 (#1824's merge)
C_STAGE = "ce1ccc808aeba669e991320f487c6d791b3b7215"
C_LIST = "b36d692904413568372cc2b8140b4821c7d137d9"
C_MAIN = "c539875867909e222510852ed131d202ec67ba0a"
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128"
STAGE_REC = FD + "/receipts/connects-20261202/stage-20261202T130521Z"
RAW = FD + "/receipts/connects-20261207/run2-list-20261207T131558Z/raw.tsv"
PKG = FD + "/run2-removal/package"

HSI = r'''#!/bin/bash
# stub hsi -q "<cmd> <args>"; HPSS paths map under $FAKE_HPSS; every call is logged
[ "$1" = -q ] && shift
echo "HSI $1 CWD $(pwd)" >> "$FAKE_HPSS/hsi-args.log"
[ -n "$(cat)" ] && echo "STDIN-NOT-EMPTY $1" >> "$FAKE_HPSS/hsi-args.log"   # a stdin that is not /dev/null is read whole
set -- $1
c=$1; shift
case $c in
  mkdir) [ "$1" = -p ] && shift; mkdir -p "$FAKE_HPSS$1";;
  ls) [ "$1" = -l ] && shift; for p in "$@"; do ls -l "$FAKE_HPSS$p" || exit 64; done;;
  put) [ -n "$STUB_PUT_FAIL" ] && exit 72; src=$1; dst=$3; mkdir -p "$(dirname "$FAKE_HPSS$dst")"; cp "$src" "$FAKE_HPSS$dst" || exit 70
       [ -n "$STUB_TOUCH_ORIG" ] && python3 -c 'import os,sys,time; t=time.time()+7*86400; os.utime(sys.argv[1], (t, os.lstat(sys.argv[1]).st_mtime))' "$STUB_TOUCH_ORIG"
       echo "put '$src' : '$dst'";;
  get) dst=$1; src=$3; cp "$FAKE_HPSS$src" "$dst" || exit 71
       [ -n "$STUB_GET_RC" ] && exit 3   # the bytes arrived whole, but hsi reports a failure
       [ -n "$STUB_GET_CORRUPT" ] && printf 'x' >> "$dst"
       echo "get '$dst' : '$src'";;
  hashcreate) [ -n "$STUB_HC_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "abc (md5) $1";;
  hashverify) [ -n "$STUB_HV_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "$1: (md5) OK";;
  mv) [ -n "$STUB_MV_FAIL" ] && exit 1; mv "$FAKE_HPSS$1" "$FAKE_HPSS$2";;
  *) exit 65;;
esac
'''
QUOTA = r'''#!/bin/bash
if [ -n "$(cat)" ]; then echo STDIN-NOT-EMPTY; else echo STDIN-EMPTY; fi >> "$FAKE_HPSS/quota-stdin.log"
echo "| josephrb usage on HPSS charged to m3246 |  ${STUB_USED:-446.01GiB} |   ${STUB_QUOTA:-512.00GiB} |          87.1% |"
'''
STAT = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
assert a[:2] == ["-c", "%s"], a
print(os.lstat([x for x in a[2:] if x != "--"][0]).st_size)
'''




def pins_block(pins):
    return "\n".join("%s %s %s rec:%d" % (p, s, h, i + 1) for i, (p, s, h) in enumerate(pins))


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
            f.write_bytes(os.urandom(200 + 7 * len(r)))
            os.utime(f, (future, os.lstat(f).st_mtime))
            self.orig.append(f)
        self.pins = [(REAL_P + '/' + r, f.stat().st_size, hashlib.sha256(f.read_bytes()).hexdigest()) for r, f in zip(REL, self.orig)]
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

    def script(self, extra=(), repin=True, pins=None, total=None):
        s = SRC.read_text()
        pins = self.pins if pins is None else pins
        blk = s.split("PINS='", 1)[1].split("'", 1)[0]
        self.assertEqual(s.count("PINS='" + blk + "'\n"), 1)
        s = s.replace("PINS='" + blk + "'\n", "PINS='" + pins_block(pins) + "'\n")
        old_total = s.split("\nTOTAL=", 1)[1].split("\n", 1)[0]
        s = s.replace("\nTOTAL=" + old_total + "\n", "\nTOTAL=%d\n" % (sum(p[1] for p in self.pins) if total is None else total), 1)
        for old, new in (("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PY={sys.executable}\n"),
                         ("H=/home/j/josephrb/cov2d-stage5-hpss-20261207\n", "H=/home/j/josephrb/test-hpss\n"),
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

    def run_it(self, env=None, extra=(), repin=True, pins=None, total=None):
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss),
                 COPYFILE_DISABLE="1", **(env or {}))    # macOS bsdtar: no AppleDouble ._ members (GNU tar has none)
        sp = self.script(extra, repin, pins, total)
        with open(sp) as stdin:    # as on saul: the script arrives on bash's stdin (bash -s)
            p = subprocess.run(["bash", "-s"], stdin=stdin, capture_output=True, text=True, env=e, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / "home/j/josephrb/test-hpss/cov2d-stage5-20261207.tar"

    def part(self):
        return self.hpss / "home/j/josephrb/test-hpss/cov2d-stage5-20261207.tar.part"

    def lane(self):
        return self.P / "cov2d-stage5-hpss-20261207"

    def assert_nothing_on_hpss(self):
        self.assertFalse(self.part().exists())
        self.assertFalse(self.final().exists())


class TestHappyPath(Harness):
    def test_archive_verified_and_renamed(self):
        before = [os.lstat(f) for f in self.orig]
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.final().exists())
        self.assertFalse(self.part().exists())
        self.assertIn("retrieval cmp: identical", out)
        self.assertIn("staged 5 FILES with O_NOATIME, every atime unchanged, every pin equal", out)
        self.assertIn("retrieved and equal to the pinned digests: 5 of 5; files extracted: 5", out)
        after = [os.lstat(f) for f in self.orig]
        self.assertEqual([s.st_atime_ns for s in before], [s.st_atime_ns for s in after])
        rec = json.loads((self.lane() / "hpss/originals.json").read_text())
        self.assertEqual([r["path"] for r in rec], [str(f) for f in self.orig])
        for r, f in zip(rec, self.orig):
            self.assertEqual(r["sha256"], hashlib.sha256(f.read_bytes()).hexdigest())
            self.assertEqual(r["atime_before_ns"], r["atime_after_ns"])
        self.assertEqual((self.lane() / "hpss/originals-after.txt").read_text().count("UNCHANGED"), 5)

    def test_retrieval_is_checked_against_the_pins_file(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        pins = (self.lane() / "hpss/pins.sha256").read_text().splitlines()
        self.assertEqual(pins, ["%s  %s" % (h, r) for (p, s, h), r in zip(self.pins, REL)])
        self.assertEqual((self.lane() / "hpss/retrieve.log").read_text().count(": OK"), 5)

    def test_hsi_and_sha256sum_never_name_an_original(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        logs = (self.hpss / "hsi-args.log").read_text() + self.shalog.read_text()
        for f in self.orig:
            self.assertNotIn(str(f), logs)
        listed = (self.lane() / "hpss/files.txt").read_text().split()
        self.assertEqual(sorted(listed), sorted(REL))
        with tarfile.open(self.final()) as tf:
            self.assertEqual(sorted(tf.getnames()), sorted(REL))

    def test_remote_tools_never_read_the_piped_script(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("STDIN-NOT-EMPTY", (self.hpss / "hsi-args.log").read_text())
        self.assertNotIn("STDIN-NOT-EMPTY", (self.hpss / "quota-stdin.log").read_text())
        self.assertEqual((self.hpss / "quota-stdin.log").read_text().count("STDIN-EMPTY"), 2)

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
    def test_moved_atime_stops_before_hpss(self):
        past = time.time() - 3 * 86400
        os.utime(self.orig[1], (past, os.lstat(self.orig[1]).st_mtime))
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("staged copy step refused", out)
        self.assert_nothing_on_hpss()

    def test_pin_sha_mismatch_stops_before_hpss(self):
        pins = list(self.pins)
        p, s, h = pins[2]
        pins[2] = (p, s, ("0" if h[-1] != "0" else "1").join([h[:-1], ""]))
        rc, out = self.run_it(pins=pins)
        self.assertEqual(rc, 9, out)
        self.assertIn("PIN MISMATCH", out)
        self.assertIn("staged copy step refused", out)
        self.assert_nothing_on_hpss()

    def test_pin_size_mismatch_stops_before_hpss(self):
        pins = list(self.pins)
        p, s, h = pins[4]
        pins[4] = (p, s + 1, h)
        rc, out = self.run_it(pins=pins, total=sum(x[1] for x in pins))
        self.assertEqual(rc, 9, out)
        self.assertIn("PIN MISMATCH", out)
        self.assert_nothing_on_hpss()

    def test_pins_count_refused_before_mkdir(self):
        rc, out = self.run_it(pins=self.pins[:4], total=sum(x[1] for x in self.pins[:4]))
        self.assertEqual(rc, 9, out)
        self.assertIn("PINS does not hold 5 lines", out)
        self.assertFalse(self.lane().exists())

    def test_pins_field_count_refused_before_mkdir(self):
        rc, out = self.run_it(extra=((" rec:3\n", " rec:3 extra\n"),))
        self.assertEqual(rc, 9, out)
        self.assertIn("a PINS line does not hold 4 fields", out)
        self.assertFalse(self.lane().exists())

    def test_pins_size_not_digits_refused_before_mkdir(self):
        pins = list(self.pins)
        p, s, h = pins[1]
        pins[1] = (p, "%dx" % s, h)
        rc, out = self.run_it(pins=pins)
        self.assertEqual(rc, 9, out)
        self.assertIn("a PINS size is not digits or a sha256 is not 64 lowercase hex", out)
        self.assertFalse(self.lane().exists())

    def test_pins_sha_not_lowercase_hex_refused_before_mkdir(self):
        for bad in (lambda h: h.upper(), lambda h: h[:-1], lambda h: h[:-1] + "g"):
            with self.subTest(bad=bad(self.pins[3][2])):
                pins = list(self.pins)
                p, s, h = pins[3]
                pins[3] = (p, s, bad(h))
                rc, out = self.run_it(pins=pins)
                self.assertEqual(rc, 9, out)
                self.assertIn("a PINS size is not digits or a sha256 is not 64 lowercase hex", out)
                self.assertFalse(self.lane().exists())

    def test_directory_file_refused_before_hpss(self):
        f = self.orig[1]
        f.unlink()
        f.mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("is not a regular file", out)
        self.assert_nothing_on_hpss()

    def test_protected_list_of_35_refused_before_mkdir(self):
        rc, out = self.run_it(extra=(("/pscratch/sd/j/josephrb/ll5d-null-r1\n", ""),))
        self.assertEqual(rc, 9, out)
        self.assertIn("the protected list does not hold 36 paths", out)
        self.assertFalse(self.lane().exists())

    def test_unreadable_quota_line_refused(self):
        rc, out = self.run_it(env={"STUB_USED": "lots"})
        self.assertEqual(rc, 9, out)
        self.assertIn("cannot read the HPSS line of hpssquota", out)
        self.assert_nothing_on_hpss()

    def test_duplicate_file_refused_before_mkdir(self):
        pins = list(self.pins)
        pins[3] = pins[2]
        rc, out = self.run_it(pins=pins, total=sum(x[1] for x in pins))
        self.assertEqual(rc, 9, out)
        self.assertIn("PINS names a FILE twice", out)
        self.assertFalse(self.lane().exists())

    def test_total_mismatch_refused_before_mkdir(self):
        rc, out = self.run_it(total=sum(x[1] for x in self.pins) + 1)
        self.assertEqual(rc, 9, out)
        self.assertIn("the PINS sizes do not sum to", out)
        self.assertFalse(self.lane().exists())

    def test_protected_file_refused_before_mkdir(self):
        # a test-only protected list naming one stage FILE (one of the 36 swapped for it; the copy is re-pinned)
        rc, out = self.run_it(extra=(("/pscratch/sd/j/josephrb/ll5d-null-r1\n", "/pscratch/sd/j/josephrb/ibucov-f-run2/stage/data_5731000.root\n"),))
        self.assertEqual(rc, 9, out)
        self.assertIn("is a protected path or under one", out)
        self.assertFalse(self.lane().exists())

    def test_file_under_a_protected_directory_refused_before_mkdir(self):
        rc, out = self.run_it(extra=(("/pscratch/sd/j/josephrb/ll5d-null-r1\n", "/pscratch/sd/j/josephrb/ibucov-f-run2\n"),))
        self.assertEqual(rc, 9, out)
        self.assertIn("is a protected path or under one", out)
        self.assertFalse(self.lane().exists())

    def test_file_outside_stage_refused_before_mkdir(self):
        x = self.P / "elsewhere/a.npz"
        x.parent.mkdir(parents=True)
        x.write_bytes(b"a")
        pins = list(self.pins)
        pins[0] = (REAL_P + "/elsewhere/a.npz", 1, hashlib.sha256(b"a").hexdigest())
        rc, out = self.run_it(pins=pins, total=sum(p[1] for p in pins))
        self.assertEqual(rc, 9, out)
        self.assertIn("is not under", out)
        self.assertFalse(self.lane().exists())

    def test_file_in_a_stage_subdirectory_refused_before_mkdir(self):
        x = self.P / "ibucov-f-run2/stage/laterals/a.root"
        x.parent.mkdir(parents=True)
        x.write_bytes(b"a")
        pins = list(self.pins)
        pins[0] = (REAL_P + "/ibucov-f-run2/stage/laterals/a.root", 1, hashlib.sha256(b"a").hexdigest())
        rc, out = self.run_it(pins=pins, total=sum(p[1] for p in pins))
        self.assertEqual(rc, 9, out)
        self.assertIn("is not a direct child of", out)
        self.assertFalse(self.lane().exists())

    def test_symlinked_component_refused_before_mkdir(self):
        d = self.P / "ibucov-f-run2/stage"
        real = self.P / "ibucov-f-run2/stage-real"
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

    def test_existing_partial_lane_refused(self):
        Path(str(self.lane()) + ".partial").mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertFalse(self.lane().exists())

    def test_changed_protected_list_refused(self):
        rc, out = self.run_it(repin=False, extra=(("/pscratch/sd/j/josephrb/ll5d-null-r1\n", "/pscratch/sd/j/josephrb/ll5d-null-r2\n"),))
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
        (d / "cov2d-stage5-20261207.tar.part").write_bytes(b"old")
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

    def test_hashverify_failure_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HV_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())
        self.assertTrue(self.part().exists())

    def test_hashcreate_failure_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HC_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())
        self.assertTrue(self.part().exists())

    def test_get_rc_failure_not_renamed_even_with_whole_bytes(self):
        rc, out = self.run_it(env={"STUB_GET_RC": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("retrieval cmp: identical", out)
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


class TestLauncher(unittest.TestCase):
    """connect_stage5_hpss.sh's gates, with a fake ssh and pmset (the env block rewritten in a temp copy)."""

    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        L = cls.L = os.path.realpath(cls.t.name)
        os.makedirs(os.path.join(L, "bin"))
        cls.ssh = os.path.join(L, "bin", "ssh")
        Path(cls.ssh).write_text("#!/bin/bash\nprintf '%s\\n' \"$@\" > \"$FAKE_ARGS\"\ncat > \"$FAKE_STDIN\"\necho 'hpss rc=0'\n")
        cls.pm = os.path.join(L, "bin", "pmset")
        Path(cls.pm).write_text("#!/bin/bash\nif [ \"${FAKE_BATT:-}\" = 1 ]; then echo \"Now drawing from 'Battery Power'\"; else echo \"Now drawing from 'AC Power'\"; fi\n")
        os.chmod(cls.ssh, 0o755); os.chmod(cls.pm, 0o755)
        kd = os.path.join(L, "k"); os.makedirs(kd)
        for n in ("ca", "key"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(kd, n)], check=True)
        cls.certs = {}
        for n, v in (("good", "-5m:+2h"), ("short", "-5m:+50m")):
            shutil.copy(os.path.join(kd, "key.pub"), os.path.join(kd, n + ".pub"))
            subprocess.run(["ssh-keygen", "-q", "-s", os.path.join(kd, "ca"), "-I", "t", "-n", "j", "-V", v, os.path.join(kd, n + ".pub")], check=True)
            cls.certs[n] = os.path.join(kd, n + "-cert.pub")
        cls.lock = os.path.join(L, "window.lock"); cls.outroot = os.path.join(L, "out")

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def launch(self, cert="good", lockok=True, gosha=None, batt="", extra=(), script_edit=False, token="ACK-COV2D-STAGE5-TEST"):
        L = self.L
        s = LSRC.read_text()
        a, b = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
        self.assertEqual((s.count(a), s.count(b)), (1, 1))
        blk = 'SSH=%s\nPMSET=%s\nLOCK=%s\nCERT=%s\nOUTROOT=%s\nCAFF=""\n' % (self.ssh, self.pm, self.lock, self.certs.get(cert, cert), self.outroot)
        s = s.split(a)[0] + a + blk + b + s.split(b, 1)[1]
        # the copy pins SRC (a mutant copy of the script must not be killed by the launcher's pin alone; the real
        # launcher's pin of the real script is test_launcher_pins_this_script)
        pin = re.findall(r"\nSCRIPT_SHA=([0-9a-f]{64})\n", s)
        self.assertEqual(len(pin), 1)
        s = s.replace("\nSCRIPT_SHA=%s\n" % pin[0], "\nSCRIPT_SHA=%s\n" % hashlib.sha256(SRC.read_bytes()).hexdigest())
        sp = os.path.join(L, "connect_stage5_hpss.sh"); Path(sp).write_text(s)
        shutil.copy(SRC, os.path.join(L, "cov2d_stage5_hpss.sh"))
        if script_edit:
            with open(os.path.join(L, "cov2d_stage5_hpss.sh"), "a") as fh:
                fh.write("\n")
        if lockok == "other":
            Path(self.lock).write_text("token=ACK-COV2D-OTHER\n")
        elif lockok:
            Path(self.lock).write_text("token=ACK-COV2D-STAGE5-TEST\n")
        elif os.path.exists(self.lock):
            os.remove(self.lock)
        env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": L, "FAKE_ARGS": os.path.join(L, "args.txt"),
               "FAKE_STDIN": os.path.join(L, "stdin.bin"), "FAKE_BATT": batt}
        for f in ("args.txt", "stdin.bin"):
            if os.path.exists(os.path.join(L, f)):
                os.remove(os.path.join(L, f))
        gs = gosha or hashlib.sha256(Path(sp).read_bytes()).hexdigest()
        r = subprocess.run(["/bin/bash", sp, gs, token] + list(extra), capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr, os.path.exists(os.path.join(L, "args.txt"))

    def outs(self):
        return sorted(os.listdir(self.outroot)) if os.path.isdir(self.outroot) else []

    def test_happy_connect(self):
        rc, o, called = self.launch()
        self.assertEqual(rc, 0, o)
        self.assertTrue(called, o)
        self.assertEqual(Path(self.L, "stdin.bin").read_bytes(), SRC.read_bytes())
        od = os.path.join(self.outroot, self.outs()[-1])
        args = Path(self.L, "args.txt").read_text().splitlines()
        self.assertEqual(args[-1], Path(od, "remote-command.txt").read_text().rstrip("\n"))
        self.assertEqual(args[-1], "exec timeout -k 10 2400 nice -n 19 bash -s")
        self.assertEqual(args[-2], "saul.nersc.gov")
        self.assertEqual(Path(od, "ssh-rc.txt").read_text(), "0\n")
        for f in ("script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt", "hpss-stdout.txt", "hpss-stderr.txt"):
            self.assertTrue(os.path.exists(os.path.join(od, f)), f)
        self.assertEqual(Path(od, "window.txt").read_text(), "token ACK-COV2D-STAGE5-TEST\n")

    def test_refusals(self):
        for label, kw, code, msg in (("check-only", dict(extra=["--check-only"]), 0, "check-only: no connect made"),
                                     ("wrong GO sha", dict(gosha="0" * 64), 3, "not the GO's"),
                                     ("script edited", dict(script_edit=True), 3, "not the pinned"),
                                     ("battery", dict(batt="1"), 3, "not on AC power"),
                                     ("no window lock", dict(lockok=False), 3, "no held cov2d window"),
                                     ("lock holds another token", dict(lockok="other"), 3, "no held cov2d window"),
                                     ("cert under 3600 s", dict(cert="short"), 4, "under 3600"),
                                     ("GO sha not 64 hex", dict(gosha="xyz"), 2, "not 64 hex"),
                                     ("token not a cov2d ack token", dict(token="ACK-OTHER-1"), 2, "not a cov2d ack token"),
                                     ("cert unreadable", dict(cert=os.path.join(self.L, "no-such-cert.pub")), 4, "could not be read")):
            with self.subTest(label):
                n0 = len(self.outs())
                rc, o, called = self.launch(**kw)
                self.assertEqual(rc, code, o)
                self.assertIn(msg, o)
                if code:
                    self.assertNotIn("gates passed", o)
                self.assertFalse(called, o)
                self.assertEqual(len(self.outs()), n0)


def git_show(commit, path):
    return subprocess.run(["git", "-C", os.environ.get("REPO", str(HERE)), "show", "%s:%s" % (commit, path)], capture_output=True, text=True, check=True).stdout


class TestStatic(unittest.TestCase):
    def setUp(self):
        self.s = SRC.read_text()
        self.pins = [l.split() for l in self.s.split("PINS='", 1)[1].split("'", 1)[0].splitlines()]

    def test_files_opened_only_with_noatime_and_nofollow(self):
        s = self.s
        self.assertEqual(s.count("fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)"), 1)
        self.assertNotIn("except PermissionError", s)          # no fallback open
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
        self.assertIsNone(re.search(r"(^|[;&|(]\s*)htar\s", code, re.M))      # htar is never invoked
        self.assertNotIn("tar -h", s); self.assertNotIn("--dereference", s)

    def test_every_remote_tool_reads_dev_null(self):
        code = [l for l in self.s.splitlines() if not l.lstrip().startswith("#")]
        calls = [l for l in code if re.search(r"\bhsi -q |^\s*hpssquota |[;&|]\s*hpssquota ", l)]
        self.assertEqual(sum(l.count("hsi -q") + l.count("hpssquota <") for l in calls), 10, calls)
        for l in calls:
            self.assertEqual(l.count("hsi -q") + l.count("hpssquota <"), l.count("< /dev/null"), l)

    def test_pins_are_the_committed_records(self):
        staged = git_show(C_STAGE, STAGE_REC + "/staged.txt").splitlines()
        remap = git_show(C_STAGE, STAGE_REC + "/remap.txt").splitlines()
        raw = git_show(C_LIST, RAW).splitlines()
        want = []
        for i in (1, 3, 4, 5):
            f = staged[i - 1].split("\t")
            want.append([f[2], f[4], f[3], "staged.txt:%d" % i])
        f = remap[0].split("\t")
        rows = [l.split("\t") for l in raw if l.split("\t")[-1] == f[3]]
        self.assertEqual(len(rows), 1)
        want.append([f[3], rows[0][2], f[4], "remap.txt:1"])
        self.assertEqual(self.pins, want)
        self.assertEqual([p[0] for p in self.pins], [REAL_P + "/" + r for r in REL])
        self.assertIn("\nN_PINS=5\n", self.s)
        self.assertIn("\nTOTAL=%d\n" % sum(int(p[1]) for p in self.pins), self.s)

    def test_pins_are_held_and_not_in_the_removal_manifest(self):
        held = {l.split("\t")[2]: l.split("\t")[1] for l in git_show(C_MAIN, PKG + "/HELD.tsv").splitlines() if l}
        rm = {l.split("\t")[2] for l in git_show(C_MAIN, PKG + "/REMOVAL-MANIFEST.tsv").splitlines() if l}
        root = REAL_P + "/ibucov-f-run2/"
        for p, size, sha, rec in self.pins:
            rel = p[len(root):]
            self.assertEqual(held.get(rel), size, rel)
            self.assertNotIn(rel, rm)

    def test_no_pin_is_protected(self):
        prot = [l for l in self.s.split("PROTECTED='", 1)[1].split("'", 1)[0].splitlines() if l and not l.startswith("#")]
        self.assertEqual(len(prot), 36)
        for p, *_ in self.pins:
            for q in prot:
                self.assertFalse(p == q or p.startswith(q + "/"), (p, q))

    def test_launcher_pins_this_script(self):
        real = HERE / "cov2d_stage5_hpss.sh"
        self.assertIn("\nSCRIPT_SHA=%s\n" % hashlib.sha256(real.read_bytes()).hexdigest(), (HERE / "connect_stage5_hpss.sh").read_text())


if __name__ == "__main__":
    unittest.main(verbosity=1)
