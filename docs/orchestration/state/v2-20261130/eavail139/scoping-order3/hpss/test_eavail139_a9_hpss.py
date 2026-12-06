#!/usr/bin/env python3
"""Tests for eavail139_a9_hpss.sh: a copy of the script with P, LANE and H pointed at a temporary tree, run under
bash with stub htar / hsi / hpssquota on PATH (and a GNU-style `stat -c %s` shim on macOS). The stub htar prints
member lines in the REAL format (receipts-ct/retention/ret6.out:4); hsi maps HPSS paths into a local directory.
Each failure mode is checked for its exit code and for what is (not) written to the fake HPSS."""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "eavail139_a9_hpss.sh"
G = "MINERvA-OmniFold/3d-unfolding/genie"

HTAR = r'''#!/bin/bash
# stub htar: -Hcrc -Hverify=1 -cvf T -L list | -tf T | -xf T -L list ; T maps under $FAKE_HPSS
mode=""; T=""; L=""
while [ $# -gt 0 ]; do case "$1" in
  -cvf) mode=c; T=$2; shift;; -tf) mode=t; T=$2; shift;; -xf) mode=x; T=$2; shift;; -L) L=$2; shift;; esac; shift; done
F=$FAKE_HPSS$T
case $mode in
  c) [ -n "$STUB_HTAR_FAIL" ] && { echo "HTAR: HTAR FAILED"; exit 72; }
     mkdir -p "$(dirname "$F")"; tar -cf "$F" -T "$L" || exit 70; : > "$F.idx"
     echo "HTAR: Verify complete. 0 total errors"; echo "HTAR: HTAR SUCCESSFUL";;
  t) [ -f "$F" ] && [ -f "$F.idx" ] || { echo "ERROR: Fatal error opening index file: $T.idx"; echo "HTAR: HTAR FAILED"; exit 72; }
     echo "HTAR: -rw-------  josephrb/josephrb        256 2026-10-08 17:17  /tmp/HTAR_CF_CHK_1538613_1791505070"
     tar -tf "$F" | { [ -n "$STUB_TF_DROP" ] && sed '1d' || cat; } | while IFS= read -r n; do
       echo "HTAR: -rw-rw----  josephrb/josephrb        9 2026-10-08 17:17  $n"; done
     echo "HTAR: HTAR SUCCESSFUL";;
  x) tar -xf "$F" -T "$L" || exit 71
     [ -n "$STUB_X_CORRUPT" ] && { f=$(head -1 "$L"); printf 'corrupt' >> "$f"; }
     echo "HTAR: HTAR SUCCESSFUL";;
esac
'''

HSI = r'''#!/bin/bash
# stub hsi -q "<cmd> <args>"
[ "$1" = -q ] && shift
set -- $1
c=$1; shift
case $c in
  mkdir) [ "$1" = -p ] && shift; mkdir -p "$FAKE_HPSS$1";;
  ls) [ "$1" = -l ] && shift; for p in "$@"; do ls -l "$FAKE_HPSS$p" || exit 64; done;;
  hashcreate) [ -f "$FAKE_HPSS$1" ] && echo "abc (md5) $1";;
  hashverify) [ -f "$FAKE_HPSS$1" ] && echo "$1: (md5) OK";;
  mv) mv "$FAKE_HPSS$1" "$FAKE_HPSS$2";;
  *) exit 65;;
esac
'''

QUOTA = r'''#!/bin/bash
echo "|                             File system | Space used | Space quota | Space used (%) |"
echo "|                                pscratch |   17.06TiB |    20.00TiB |          85.3% |"
echo "| josephrb usage on HPSS charged to m3246 |  ${STUB_USED:-446.01GiB} |   ${STUB_QUOTA:-512.00GiB} |          87.1% |          - |           - |              - |"
'''

STAT = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
assert a[:2] == ["-c", "%s"], a
print(os.stat([x for x in a[2:] if x != "--"][0]).st_size)
'''


class Harness(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.base = Path(os.path.realpath(self.t.name))
        self.P = self.base / "p"
        self.hpss = self.base / "hpss"
        self.hpss.mkdir()
        g = self.P / G
        g.mkdir(parents=True)
        for n in ("genie_mefhc_cv_ALL.gst.root", "genie_mefhc_mec_ALL.gst.root", "xsec_graphs.root",
                  "flux_mefhc_numu.root", "flux_mefhc_numu_nuwro.root"):
            (g / n).write_bytes(os.urandom(64))
        for i in range(1, 9):
            w = g / f"work_nuwro_p{i}"
            w.mkdir()
            for n in (f"nuwro_p{i}.root", f"nuwro_p{i}.root.par", "params.txt", f"flat_p{i}.log", "random_seed"):
                (w / n).write_bytes(os.urandom(32))
        for k in (1, 2):
            (g / "work_gibuu_arr" / f"task{k}").mkdir(parents=True)
            (g / "work_gibuu_arr" / f"task{k}" / "FinalEvents.dat").write_bytes(os.urandom(48))
        (self.P / "s5p-20260926/gen5d/nuwro_flat5d").mkdir(parents=True)
        (self.P / "s5p-20260926/gen5d/nuwro_flat5d/nuwro_flat5d_p1.root").write_bytes(os.urandom(40))
        (self.P / "s5p-20260926/gen5d/genie_cv.meta.json").write_text("{}")
        (self.P / "s5p-20260926/gen5d_fluxfix/supp/nuwro").mkdir(parents=True)
        (self.P / "s5p-20260926/gen5d_fluxfix/supp/nuwro/nuwro_supp.root.par").write_text("par")
        self.bin = self.base / "bin"
        self.bin.mkdir()
        stubs = {"htar": HTAR, "hsi": HSI, "hpssquota": QUOTA}
        if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
            stubs["stat"] = STAT
        for n, body in stubs.items():
            f = self.bin / n
            f.write_text(body)
            f.chmod(f.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        self.t.cleanup()

    def script(self, extra=()):
        s = SRC.read_text()
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.P}\n"),
                         ("H=/home/j/josephrb/mnv-eav139-a9-hpss-20261206\n", "H=/home/j/josephrb/mnv-test\n"),
                         *extra):
            self.assertEqual(s.count(old), 1, old)
            s = s.replace(old, new)
        f = self.base / "a9.sh"
        f.write_text(s)
        return f

    def run_it(self, env=None, extra=()):
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss), **(env or {}))
        p = subprocess.run(["bash", str(self.script(extra))], capture_output=True, text=True, env=e, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / "home/j/josephrb/mnv-test/eav139-a9-raw-20261206.tar"

    def part(self):
        return self.hpss / "home/j/josephrb/mnv-test/eav139-a9-raw-20261206.tar.part"


class TestHappyPath(Harness):
    def test_archive_verified_and_renamed(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.final().is_file() and Path(str(self.final()) + ".idx").is_file())
        self.assertFalse(self.part().exists())
        O = self.P / "eav139-a9-hpss-20261206/hpss"
        files = (O / "htar_files.txt").read_text().split()
        self.assertEqual(len(files), 5 + 8 * 5 + 2 + 2 + 1)
        self.assertIn(f"{G}/work_nuwro_p3/nuwro_p3.root.par", files)
        self.assertIn("s5p-20260926/gen5d_fluxfix/supp/nuwro/nuwro_supp.root.par", files)
        self.assertEqual((O / "htar-tf-compare.txt").read_text(), "")
        sample = (O / "sample.txt").read_text().split()
        self.assertEqual(len(sample), 8 + 8 + 8 + 1 + 1 + 1 + 1)   # .par x9 (incl. supp), params x8, flat logs x8, ...
        self.assertIn("renamed to", out)
        self.assertEqual([p.name for p in (self.P / "eav139-a9-hpss-20261206").iterdir()], ["hpss"])  # sample removed
        self.assertIn("===== pinned.sha256", out)


class TestRefusalsBeforeWriting(Harness):
    def assert_nothing_archived(self, rc, out, why):
        self.assertEqual(rc, 9, out)
        self.assertIn("STOP (nothing archived)", out)
        self.assertIn(why, out)
        self.assertFalse(any(self.hpss.rglob("*.tar*")), "something reached the fake HPSS")

    def test_symlink_inside_a_root(self):
        os.symlink("/etc", self.P / G / "work_nuwro_p2" / "link")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "a link or a special file")
        self.assertFalse((self.P / "eav139-a9-hpss-20261206").exists())

    def test_symlinked_root_component(self):
        real = self.base / "elsewhere"
        shutil.move(str(self.P / "s5p-20260926"), str(real))
        os.symlink(real, self.P / "s5p-20260926")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "symlinked component")

    def test_protected_relation(self):
        # the real P, plus a protected root: refused by the lexical pass before any root is looked up
        s_extra = (("$G/work_gibuu_arr s5p-20260926/gen5d", "$G/work_gibuu_arr cov2d-run-20261104 s5p-20260926/gen5d"),)
        s = SRC.read_text()
        for old, new in s_extra:
            s = s.replace(old, new)
        f = self.base / "prot.sh"
        f.write_text(s)
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss))
        p = subprocess.run(["bash", str(f)], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(p.returncode, 9, p.stdout)
        self.assertIn("EQUAL protected /pscratch/sd/j/josephrb/cov2d-run-20261104", p.stdout)

    def test_edited_protected_list(self):
        rc, out = self.run_it(extra=(("/pscratch/sd/j/josephrb/ll5d-null-r1\n", "/pscratch/sd/j/josephrb/ll5d-null-r2\n"),))
        self.assert_nothing_archived(rc, out, "differs from its pinned sha256")

    def test_quota_does_not_fit(self):
        rc, out = self.run_it(env={"STUB_USED": "512.00GiB"})          # used == quota: any byte overflows
        self.assert_nothing_archived(rc, out, "does not fit the HPSS quota")

    def test_unreadable_quota_line(self):
        rc, out = self.run_it(env={"STUB_USED": "lots"})
        self.assert_nothing_archived(rc, out, "cannot read the HPSS line")

    def test_target_name_exists(self):
        d = self.hpss / "home/j/josephrb/mnv-test"
        d.mkdir(parents=True)
        (d / "eav139-a9-raw-20261206.tar.part").write_text("old")
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("already holds an archive name", out)
        self.assertEqual((d / "eav139-a9-raw-20261206.tar.part").read_text(), "old")

    def test_missing_tool(self):
        (self.bin / "hpssquota").unlink()
        e = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin", FAKE_HPSS=str(self.hpss))
        p = subprocess.run(["bash", str(self.script())], capture_output=True, text=True, env=e, timeout=60)
        rc, out = p.returncode, p.stdout + p.stderr
        self.assertEqual(rc, 9, out)
        self.assertIn("no hpssquota", out)

    def test_existing_lane_refused(self):
        (self.P / "eav139-a9-hpss-20261206").mkdir()
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, f"STOP (nothing archived): {self.P}/eav139-a9-hpss-20261206 exists")

    def test_whitespace_name_refused(self):
        (self.P / G / "work_nuwro_p1" / "a b.txt").write_text("x")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "holds whitespace")


class TestFailuresAfterWriting(Harness):
    def test_listing_mismatch_keeps_part_name(self):
        rc, out = self.run_it(env={"STUB_TF_DROP": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("listing differs", out)
        self.assertTrue(self.part().is_file())
        self.assertFalse(self.final().exists())

    def test_retrieved_sample_mismatch_keeps_part_name(self):
        rc, out = self.run_it(env={"STUB_X_CORRUPT": "1"})
        self.assertEqual(rc, 1, out)
        self.assertTrue(self.part().is_file())
        self.assertFalse(self.final().exists())

    def test_htar_failure(self):
        rc, out = self.run_it(env={"STUB_HTAR_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP: htar rc 72", out)
        self.assertFalse(self.final().exists())

    def test_scratch_changed_before_htar(self):
        # a file edited between the manifest and htar: the pre-htar re-hash refuses (rc 9, nothing archived)
        s_extra = (('hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"\n',
                    'hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"\n'
                    'printf x >> "' + str(self.P / G / "xsec_graphs.root") + '"\n'),)
        rc, out = self.run_it(extra=s_extra)
        self.assertEqual(rc, 9, out)
        self.assertIn("scratch differs from the manifest", out)
        self.assertFalse(any(self.hpss.rglob("*.tar*")))


if __name__ == "__main__":
    unittest.main()
