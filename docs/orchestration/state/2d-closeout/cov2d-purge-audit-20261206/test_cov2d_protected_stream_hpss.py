#!/usr/bin/env python3
"""Tests for cov2d_protected_stream_hpss (purge audit B'). A test copy is built from the template (TEMPLATE may name a
mutant) the way make_stream_script.py builds the real one, with every /pscratch/sd/j/josephrb replaced by a temporary
root (the embedded 36 and their sha re-pinned in the copy), PY pointed at this Python, NA = 0 (macOS has no O_NOATIME;
future atimes, which a read here leaves alone, stand in), and stub hsi (put -/get - streams, a local fake HPSS) and
hpssquota on PATH. Also: the committed script rebuilds byte for byte from the committed list.
Usage: python3 -I -B test_cov2d_protected_stream_hpss.py"""
import hashlib
import json
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = Path(os.environ.get("TEMPLATE", HERE / "cov2d_protected_stream_hpss.template.sh"))
REAL_P = "/pscratch/sd/j/josephrb"
REL = ["fd-f1-20261027/f1b3/prep/ratios/r1.npz", "fd-f1-20261027/f1b3/prep/config-f1.json",
       "s5p-20260926/bank_detector/GEANT_Neutron_0_wr.npy", "cov2d-run-20261104/logs/a.log",
       "cov2d-run-20261104/out/" + "x" * 120 + ".json"]          # one name longer than 100 bytes (a GNU long name)

HSI = r'''#!/bin/bash
[ "$1" = -q ] && shift
echo "HSI $1" >> "$FAKE_HPSS/hsi-args.log"
set -- $1
c=$1; shift
case $c in
  mkdir) [ "$1" = -p ] && shift; mkdir -p "$FAKE_HPSS$1";;
  ls) [ "$1" = -l ] && shift; for p in "$@"; do ls -la "$FAKE_HPSS$p" || exit 64; done;;
  put) src=$1; dst=$3; [ "$src" = - ] || exit 66
       case "$dst" in *put-pilot) [ -n "$STUB_PILOT_FAIL" ] && { cat > /dev/null; exit 72; };; esac
       mkdir -p "$(dirname "$FAKE_HPSS$dst")"; cat > "$FAKE_HPSS$dst" || exit 70
       [ -n "$STUB_TOUCH_ORIG" ] && case "$dst" in *.part) python3 -c 'import os,sys,time; t=time.time()+9*86400; os.utime(sys.argv[1], (t, os.lstat(sys.argv[1]).st_mtime))' "$STUB_TOUCH_ORIG";; esac
       exit 0;;
  get) dst=$1; src=$3; [ "$dst" = - ] || exit 66
       if [ -n "$STUB_GET_CORRUPT" ] && case "$src" in *.part) true;; *) false;; esac; then
         python3 -c 'import sys; b=bytearray(open(sys.argv[1],"rb").read()); b[700]^=1; sys.stdout.buffer.write(bytes(b))' "$FAKE_HPSS$src"
       else cat "$FAKE_HPSS$src" || exit 71; fi;;
  rm) rm -f "$FAKE_HPSS$1";;
  hashcreate) [ -f "$FAKE_HPSS$1" ] && echo "abc (md5) $1";;
  hashverify) [ -n "$STUB_HV_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "$1: (md5) OK";;
  mv) mv "$FAKE_HPSS$1" "$FAKE_HPSS$2";;
  *) exit 65;;
esac
'''
QUOTA = r'''#!/bin/bash
echo "| josephrb usage on HPSS charged to m3246 |  ${STUB_USED:-464.00GiB} |   ${STUB_QUOTA:-512.00GiB} |          90.6% |"
'''


def protected_text():
    src = (HERE / "cov2d_protected_hpss.sh").read_text()
    return src.split("PROTECTED='", 1)[1].split("'", 1)[0]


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
            f.write_bytes(os.urandom(300 + 7 * len(r)))
            os.utime(f, (future, os.lstat(f).st_mtime))
            self.orig.append(f)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        import shutil
        realtar = shutil.which("tar")
        TAR = ("#!/bin/bash\n# GNU-style `tar -tvf -` (macOS bsdtar prints another layout); anything else is the real tar\n"
               'if [ "$1" = -tvf ] && [ "$2" = - ]; then\n'
               f'  exec {sys.executable} -c "import sys,tarfile,time,os\n'
               'drop = os.environ.get(\'STUB_TVF_DROP\'); bump = os.environ.get(\'STUB_TVF_SIZE\')\n'
               'with tarfile.open(fileobj=sys.stdin.buffer, mode=\'r|\') as tf:\n'
               '    for k, m in enumerate(tf):\n'
               '        if drop and k == 0: continue\n'
               '        print(\'-rw-r----- %d/%d %10d %s %s\' % (m.uid, m.gid, m.size + (1 if bump and k == 0 else 0), time.strftime(\'%Y-%m-%d %H:%M\', time.gmtime(m.mtime)), m.name))"\n'
               'fi\n'
               f'exec {realtar} "$@"\n')
        for n, body in {"hsi": HSI, "hpssquota": QUOTA, "tar": TAR}.items():
            f = self.bin / n
            f.write_text(body)
            f.chmod(f.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        self.t.cleanup()

    def rows(self):
        return [[str(f), os.lstat(f).st_size, os.lstat(f).st_mtime_ns] for f in self.orig]

    def build(self, rows=None, tamper_list=False, repin=True):
        rows = self.rows() if rows is None else rows
        text = json.dumps(rows, separators=(",", ":"))
        t = TEMPLATE.read_text()
        prot = protected_text().replace(REAL_P, str(self.P))
        lst_sha = hashlib.sha256((text + "\n").encode()).hexdigest()
        t = t.replace("__LIST_SHA__", lst_sha).replace("__PROTECTED__", prot)
        t = t.replace("__LIST__", text if not tamper_list else text.replace('"', '"', 1) + " ")
        t = t.replace("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PY={sys.executable}\n")
        t = t.replace("H=/home/j/josephrb/cov2d-protected-stream-20261206\n", "H=/home/j/josephrb/test-stream\n")
        t = t.replace('NA = getattr(os, "O_NOATIME", None)\n', "NA = 0   # the test host has no O_NOATIME\n")
        t = t.replace(REAL_P, str(self.P))
        if repin:
            sha = hashlib.sha256((prot + "\n").encode()).hexdigest()
            old = t.split("PROTECTED_SHA256=", 1)[1].split("\n", 1)[0]
            t = t.replace("PROTECTED_SHA256=" + old, "PROTECTED_SHA256=" + sha, 1)
        f = self.base / "s.sh"
        f.write_text(t)
        return f

    def run_it(self, env=None, **kw):
        e = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", FAKE_HPSS=str(self.hpss), **(env or {}))
        p = subprocess.run(["bash", str(self.build(**kw))], capture_output=True, text=True, env=e, timeout=180)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / "home/j/josephrb/test-stream/cov2d-protected-stream-20261206.tar"

    def part(self):
        return self.hpss / "home/j/josephrb/test-stream/cov2d-protected-stream-20261206.tar.part"

    def lane(self):
        return self.P / "cov2d-protected-stream-20261206"


class TestHappyPath(Harness):
    def test_archive_streamed_verified_renamed(self):
        before = [os.lstat(f).st_atime_ns for f in self.orig]
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.final().exists())
        self.assertFalse(self.part().exists())
        self.assertIn("pilot: hsi put - / get - round trip OK", out)
        self.assertIn("read-back: %d of %d members equal to the manifest" % (len(REL), len(REL)), out)
        self.assertIn("EQUAL", out)
        self.assertIn("tar -tvf: %d members; EQUAL to the manifest (names, sizes, order)" % len(REL), out)
        self.assertIn("originals after: %d of %d unchanged" % (len(REL), len(REL)), out)
        self.assertEqual(before, [os.lstat(f).st_atime_ns for f in self.orig])
        with tarfile.open(self.final()) as tf:
            ms = tf.getmembers()
            self.assertEqual([m.name for m in ms], [str(f).lstrip("/") for f in self.orig])
            for m, f in zip(ms, self.orig):
                self.assertEqual(tf.extractfile(m).read(), f.read_bytes())
        self.assertFalse((self.hpss / "home/j/josephrb/test-stream/.cov2d-protected-stream-20261206.put-pilot").exists())

    def test_hsi_never_names_an_original(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        log = (self.hpss / "hsi-args.log").read_text()
        for f in self.orig:
            self.assertNotIn(str(f), log)

    def test_stream_sha_recorded_and_equal_to_the_archive(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        rec = (self.lane() / "hpss/stream.sha256").read_text().strip()
        self.assertEqual(rec, hashlib.sha256(self.final().read_bytes()).hexdigest())


class TestPass1(Harness):
    def assert_stopped(self, rc, out, why):
        self.assertEqual(rc, 9, out)
        self.assertIn(why, out)
        self.assertFalse(self.part().exists())
        self.assertFalse(self.final().exists())

    def test_size_changed(self):
        rows = self.rows(); rows[1][1] += 1
        rc, out = self.run_it(rows=rows)
        self.assert_stopped(rc, out, "changed since the listing")

    def test_mtime_changed(self):
        rows = self.rows(); rows[2][2] += 1
        rc, out = self.run_it(rows=rows)
        self.assert_stopped(rc, out, "changed since the listing")

    def test_missing(self):
        rows = self.rows(); rows[0][0] = str(self.P / "fd-f1-20261027/f1b3/prep/gone.npz")
        rc, out = self.run_it(rows=rows)
        self.assert_stopped(rc, out, "missing")

    def test_hard_link(self):
        os.link(self.orig[3], self.base / "second-name")
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "changed since the listing")

    def test_unprotected(self):
        x = self.P / "elsewhere/a.npz"; x.parent.mkdir(parents=True); x.write_bytes(b"a")
        rows = self.rows() + [[str(x), 1, os.lstat(x).st_mtime_ns]]
        rc, out = self.run_it(rows=rows)
        self.assert_stopped(rc, out, "not under a protected path")

    def test_repeated(self):
        rows = self.rows(); rows.append(list(rows[0]))
        rc, out = self.run_it(rows=rows)
        self.assert_stopped(rc, out, "not canonical or repeated")

    def test_symlinked_component(self):
        d = self.P / "cov2d-run-20261104/logs"
        real = self.P / "cov2d-run-20261104/logs-real"
        d.rename(real); d.symlink_to(real)
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "a symlinked component")

    def test_list_tampered(self):
        rc, out = self.run_it(tamper_list=True)
        self.assertEqual(rc, 9, out)
        self.assertIn("the embedded list is", out)

    def test_protected_list_tampered(self):
        rc, out = self.run_it(repin=False)
        self.assertEqual(rc, 9, out)
        self.assertIn("differs from its pinned sha256", out)

    def test_existing_lane(self):
        self.lane().mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)

    def test_existing_partial_lane(self):
        Path(str(self.lane()) + ".partial").mkdir()
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertFalse(self.lane().exists())

    def test_quota(self):
        rc, out = self.run_it(env={"STUB_USED": "512.00GiB"})
        self.assert_stopped(rc, out, "does not fit the HPSS quota")

    def test_pilot_failure(self):
        rc, out = self.run_it(env={"STUB_PILOT_FAIL": "1"})
        self.assert_stopped(rc, out, "pilot failed")

    def test_existing_name(self):
        d = self.hpss / "home/j/josephrb/test-stream"; d.mkdir(parents=True)
        (d / "cov2d-protected-stream-20261206.tar.part").write_bytes(b"old")
        rc, out = self.run_it()
        self.assertEqual(rc, 9, out)
        self.assertIn("already holds an archive or pilot name", out)


class TestAfterTheStream(Harness):
    def test_atime_moved_by_the_read_aborts_the_stream(self):
        os.utime(self.orig[2], (time.time() - 3 * 86400, os.lstat(self.orig[2]).st_mtime))
        rc, out = self.run_it()
        self.assertEqual(rc, 1, out)
        self.assertIn("STOP: the stream or the put failed", out)
        self.assertFalse(self.final().exists())

    def test_corrupt_read_back_not_renamed(self):
        rc, out = self.run_it(env={"STUB_GET_CORRUPT": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())
        self.assertTrue(self.part().exists())

    def test_standard_reader_mismatch_not_renamed(self):
        rc, out = self.run_it(env={"STUB_TVF_DROP": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("DIFFERENT from the manifest", out)
        self.assertFalse(self.final().exists())

    def test_standard_reader_size_mismatch_not_renamed(self):
        rc, out = self.run_it(env={"STUB_TVF_SIZE": "1"})
        self.assertEqual(rc, 1, out)
        self.assertIn("DIFFERENT from the manifest", out)
        self.assertFalse(self.final().exists())

    def test_hashverify_failure_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HV_FAIL": "1"})
        self.assertEqual(rc, 1, out)
        self.assertFalse(self.final().exists())

    def test_original_touched_during_the_archive_not_renamed(self):
        rc, out = self.run_it(env={"STUB_TOUCH_ORIG": str(self.orig[4])})
        self.assertEqual(rc, 1, out)
        self.assertIn("originals after: %d of %d unchanged; first changed" % (len(REL) - 1, len(REL)), out)
        self.assertFalse(self.final().exists())


class TestCommitted(unittest.TestCase):
    def test_script_rebuilds_from_the_committed_list(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_stream_script.py"), str(HERE / "stream-list.json"),
                            str(HERE / "cov2d_protected_stream_hpss.sh"), "--check"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_committed_list_is_protected_and_has_no_deploy_or_pseudo(self):
        rows = json.loads((HERE / "stream-list.json").read_text())
        prot = [l for l in protected_text().splitlines() if l and not l.startswith("#")]
        under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
        self.assertTrue(all(any(under(r[0], q) for q in prot) for r in rows))
        self.assertFalse(any("/deploy/" in r[0] or "/cov2d-run-20261104/pseudo/" in r[0] or "cov2d-g2r-deploy-j1" in r[0] for r in rows))
        self.assertEqual(len({r[0] for r in rows}), len(rows))

    def test_static_open_flags(self):
        s = TEMPLATE.read_text()
        self.assertEqual(s.count("fd = os.open(p, os.O_RDONLY | NA | os.O_NOFOLLOW)"), 1)
        self.assertNotIn("except PermissionError", s)


if __name__ == "__main__":
    unittest.main(verbosity=1)
