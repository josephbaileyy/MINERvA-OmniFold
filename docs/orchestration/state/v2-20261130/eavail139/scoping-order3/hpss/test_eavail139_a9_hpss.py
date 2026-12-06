#!/usr/bin/env python3
"""Tests for eavail139_a9_hpss.sh (rev 3: a GNU tar stream piped to `hsi put -`): a copy of the script with P and H
pointed at a temporary tree, run under bash with stub hsi / hpssquota / tar / sha256sum on PATH (and a GNU-style
`stat -c %s` shim on macOS). hsi maps HPSS paths into a local directory and streams put/get through stdin/stdout; the
tar stub maps --format=gnu onto the platform tar and records its arguments; sha256sum records every path it is given.
Each failure mode is checked for its exit code and for what is (not) left on the fake HPSS."""
import hashlib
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

TAR = r'''#!/bin/bash
# stub tar: GNU flags onto the platform tar; records argv; optional faults
echo "ARGS $*" >> "$FAKE_HPSS/tar-args.log"
a=(); mode=""; list=""
for x in "$@"; do case "$x" in
  --format=gnu) a+=("$GNUFMT");; --files-from=*) list=${x#--files-from=}; a+=("$x");;
  -cf) mode=c; a+=("$x");; -tf) mode=t; a+=("$x");; -xf) mode=x; a+=("$x");; *) a+=("$x");; esac; done
if [ "$mode" = c ] && [ -n "$STUB_TAR_SKIP_FIRST" ]; then
  sed '1d' "$list" > "$FAKE_HPSS/skip.list"; a=("${a[@]/--files-from=$list/--files-from=$FAKE_HPSS/skip.list}"); fi
"$REALTAR" "${a[@]}"; r=$?
if [ "$mode" = x ] && [ -n "$STUB_X_CORRUPT" ]; then f=$(head -1 "$list"); printf 'corrupt' >> "$f"; fi
exit $r
'''

HSI = r'''#!/bin/bash
# stub hsi -q "<cmd> <args>"; "put - : X" reads stdin, "get - : X" writes stdout
[ "$1" = -q ] && shift
set -- $1
c=$1; shift
case $c in
  mkdir) [ "$1" = -p ] && shift; mkdir -p "$FAKE_HPSS$1";;
  ls) [ "$1" = -l ] && shift; for p in "$@"; do ls -l "$FAKE_HPSS$p" || exit 64; done;;
  put) [ "$1 $2" = "- :" ] || exit 66; X=$3
       case "$X" in *put-pilot) [ -n "$STUB_PILOT_FAIL" ] && { cat > /dev/null; exit 72; };; esac
       case "$X" in *.part) [ -n "$STUB_PUT_FAIL" ] && { head -c 100 > "$FAKE_HPSS$X"; cat > /dev/null; exit 73; };; esac
       cat > "$FAKE_HPSS$X";;
  get) [ "$1 $2" = "- :" ] || exit 66; X=$3; [ -f "$FAKE_HPSS$X" ] || exit 64
       if [ -n "$STUB_GET_CORRUPT" ] && [ "${X%.part}" != "$X" ]; then
         python3 -c 'import sys; b=bytearray(open(sys.argv[1],"rb").read()); b[600]^=1; sys.stdout.buffer.write(b)' "$FAKE_HPSS$X"
       else cat "$FAKE_HPSS$X"; fi;;
  rm) rm -f "$FAKE_HPSS$1";;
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
print(os.lstat([x for x in a[2:] if x != "--"][0]).st_size)   # GNU stat without -L is lstat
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
        stubs = {"tar": TAR, "hsi": HSI, "hpssquota": QUOTA}
        self.realtar = shutil.which("tar")
        v = subprocess.run([self.realtar, "--version"], capture_output=True, text=True).stdout
        self.gnufmt = "--format=gnu" if "GNU tar" in v else "--format=gnutar"
        if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
            stubs["stat"] = STAT
        real = shutil.which("sha256sum")
        self.shalog = self.base / "sha256sum-args.log"
        stubs["sha256sum"] = ("#!/bin/bash\n# records every path it is given (argv, and the names in a -c manifest)\n"
                              f'for a in "$@"; do echo "ARG $a" >> {self.shalog}; done\n'
                              'for a in "$@"; do case "$a" in -*) ;; *) [ -f "$a" ] && grep -q "  " "$a" 2>/dev/null && '
                              f'cut -c67- "$a" | sed "s/^/CHECK /" >> {self.shalog};; esac; done\n'
                              f'exec {real} "$@"\n')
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
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss), REALTAR=self.realtar,
                 GNUFMT=self.gnufmt, **(env or {}))
        p = subprocess.run(["bash", str(self.script(extra))], capture_output=True, text=True, env=e, timeout=120)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / "home/j/josephrb/mnv-test/eav139-a9-raw-20261206d.tar"

    def part(self):
        return self.hpss / "home/j/josephrb/mnv-test/eav139-a9-raw-20261206d.tar.part"


class TestHappyPath(Harness):
    def test_archive_verified_and_renamed(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.final().is_file())
        self.assertFalse(self.part().exists())
        self.assertFalse(list(self.hpss.rglob("*put-pilot*")), "the pilot object was not removed")
        O = self.P / "eav139-a9-hpss-20261206d/hpss"
        files = (O / "htar_files.txt").read_text().split()
        self.assertEqual(len(files), 5 + 8 * 5 + 2 + 2 + 1)
        self.assertIn(f"{G}/work_nuwro_p3/nuwro_p3.root.par", files)
        self.assertIn("s5p-20260926/gen5d_fluxfix/supp/nuwro/nuwro_supp.root.par", files)
        self.assertEqual((O / "tf-compare.txt").read_text(), "")
        members = subprocess.run([self.realtar, "-tf", str(self.final())], capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(members), sorted(files))                  # the archive holds exactly the list
        self.assertEqual((O / "stream.sha256").read_text().strip(),
                         hashlib.sha256(self.final().read_bytes()).hexdigest())   # the in-flight sha is the object's
        sample = (O / "sample.txt").read_text().split()
        self.assertEqual(len(sample), 8 + 8 + 8 + 1 + 1 + 1 + 1)
        self.assertIn("renamed to", out)
        self.assertIn("pilot: hsi put - / get - round trip OK", out)
        self.assertEqual([p.name for p in (self.P / "eav139-a9-hpss-20261206d").iterdir()], ["hpss"])  # sample removed
        self.assertIn("===== pinned.sha256", out)
        cargs = [a for a in (self.hpss / "tar-args.log").read_text().splitlines() if " -cf " in f" {a} "]
        self.assertEqual(len(cargs), 1)
        for flag in ("--format=gnu", "--no-recursion", "--numeric-owner", "--files-from="):
            self.assertIn(flag, cargs[0])


class TestLinksInsideRoots(Harness):
    def test_file_and_directory_links_recorded_not_followed(self):
        outside = self.base / "outside"
        (outside / "deep").mkdir(parents=True)
        (outside / "secret.root").write_text("s")
        (outside / "deep" / "hidden.txt").write_text("h")
        os.symlink(outside, self.P / "s5p-20260926/gen5d/dirlink")                       # a link to a directory
        os.symlink(outside / "secret.root", self.P / G / "work_nuwro_p1" / "filelink")  # a link to a file
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        O = self.P / "eav139-a9-hpss-20261206d/hpss"
        files = (O / "htar_files.txt").read_text().split()
        self.assertFalse([f for f in files if "dirlink" in f or "filelink" in f], "a link or its contents was listed")
        links = (O / "links.txt").read_text()
        self.assertIn(f"s5p-20260926/gen5d/dirlink -> {outside} (lexical: {outside}; lstat size", links)
        self.assertIn(f"{G}/work_nuwro_p1/filelink -> {outside / 'secret.root'} (lexical:", links)
        log = self.shalog.read_text()
        self.assertTrue(log, "the recording sha256sum saw nothing")
        self.assertFalse([l for l in log.splitlines() if "dirlink" in l or "filelink" in l or "secret" in l
                          or "hidden" in l], "a link path reached sha256sum")
        members = subprocess.run(["tar", "-tf", str(self.final())], capture_output=True, text=True).stdout.split()
        self.assertFalse([m for m in members if "dirlink" in m or "filelink" in m or "secret" in m or "hidden" in m])
        self.assertIn("links recorded (not followed, not archived): 2", out)


class TestRefusalsBeforeWriting(Harness):
    def assert_nothing_archived(self, rc, out, why):
        self.assertEqual(rc, 9, out)
        self.assertIn("STOP (nothing archived)", out)
        self.assertIn(why, out)
        self.assertFalse(any(self.hpss.rglob("*.tar*")), "something reached the fake HPSS")

    def test_special_file_inside_a_root(self):
        os.mkfifo(self.P / G / "work_nuwro_p2" / "fifo")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "a special file")
        self.assertFalse((self.P / "eav139-a9-hpss-20261206d").exists())

    def test_link_into_a_protected_path(self):
        os.symlink("/pscratch/sd/j/josephrb/cov2d-run-20261104/x.root", self.P / G / "work_nuwro_p2" / "bad")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "UNDER protected /pscratch/sd/j/josephrb/cov2d-run-20261104")

    def test_dotdot_target_normalized_lexically_into_a_protected_path(self):
        # "/pscratch/sd/j/josephrb/x/../cov2d-run-20261104" normalizes (no lookup) to a protected directory
        os.symlink("/pscratch/sd/j/josephrb/x/../cov2d-run-20261104", self.P / G / "work_nuwro_p2" / "dotdot")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "points at /pscratch/sd/j/josephrb/cov2d-run-20261104, EQUAL protected")

    def test_relative_link_is_made_absolute_against_its_directory(self):
        os.symlink("../work_nuwro_p1/params.txt", self.P / G / "work_nuwro_p2" / "sib")
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        links = (self.P / "eav139-a9-hpss-20261206d/hpss/links.txt").read_text()
        self.assertIn(f"(lexical: {self.P}/{G}/work_nuwro_p1/params.txt;", links)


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
        (d / "eav139-a9-raw-20261206d.tar.part").write_text("old")
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("already holds an archive name", out)
        self.assertEqual((d / "eav139-a9-raw-20261206d.tar.part").read_text(), "old")

    def test_missing_tool(self):
        (self.bin / "hpssquota").unlink()
        e = dict(os.environ, PATH=f"{self.bin}:/usr/bin:/bin", FAKE_HPSS=str(self.hpss))
        p = subprocess.run(["bash", str(self.script())], capture_output=True, text=True, env=e, timeout=60)
        rc, out = p.returncode, p.stdout + p.stderr
        self.assertEqual(rc, 9, out)
        self.assertIn("no hpssquota", out)

    def test_existing_lane_refused(self):
        (self.P / "eav139-a9-hpss-20261206d").mkdir()
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, f"STOP (nothing archived): {self.P}/eav139-a9-hpss-20261206d exists")

    def test_whitespace_name_refused(self):
        (self.P / G / "work_nuwro_p1" / "a b.txt").write_text("x")
        rc, out = self.run_it()
        self.assert_nothing_archived(rc, out, "holds whitespace")


class TestFailuresAfterWriting(Harness):
    def test_listing_mismatch_keeps_part_name(self):
        rc, out = self.run_it(env={"STUB_TAR_SKIP_FIRST": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("(b) the archive's member list differs", out)
        self.assertTrue(self.part().is_file())
        self.assertFalse(self.final().exists())

    def test_stream_sha_mismatch_keeps_part_name(self):
        rc, out = self.run_it(env={"STUB_GET_CORRUPT": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("(a) the read-back stream sha256", out)
        self.assertTrue(self.part().is_file())
        self.assertFalse(self.final().exists())

    def test_retrieved_sample_mismatch_keeps_part_name(self):
        rc, out = self.run_it(env={"STUB_X_CORRUPT": "1"})
        self.assertEqual(rc, 1, out)
        self.assertTrue(self.part().is_file())
        self.assertFalse(self.final().exists())

    def test_put_failure(self):
        rc, out = self.run_it(env={"STUB_PUT_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP: the streamed put failed", out)
        self.assertFalse(self.final().exists())

    def test_pilot_failure_refuses_before_the_archive(self):
        rc, out = self.run_it(env={"STUB_PILOT_FAIL": "1"})
        self.assertEqual(rc, 9, out)
        self.assertIn("the hsi put/get pilot failed", out)
        self.assertFalse(list(self.hpss.rglob("*.tar*")))
        self.assertFalse(list(self.hpss.rglob("*put-pilot*")))

    def test_scratch_changed_before_the_put(self):
        # a file edited between the manifest and the put: the pre-put re-hash refuses (rc 9, nothing archived)
        s_extra = (('hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"\n',
                    'hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"\n'
                    'printf x >> "' + str(self.P / G / "xsec_graphs.root") + '"\n'),)
        rc, out = self.run_it(extra=s_extra)
        self.assertEqual(rc, 9, out)
        self.assertIn("scratch differs from the manifest", out)
        self.assertFalse(any(self.hpss.rglob("*.tar*")))


if __name__ == "__main__":
    unittest.main()
