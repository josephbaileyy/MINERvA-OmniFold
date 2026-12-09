"""Tests of ensemble_hpss.sh + ensemble_hpss.py: the class verifier's fixture is listed (ensemble_copy_list.py) and
copied (ensemble_copy.py), then the filled shell runs under bash with stub hsi / hpssquota (a fake HPSS directory)
and a GNU-style `tar -tvf -` (macOS bsdtar prints another layout). The model is cov2d's
test_cov2d_protected_stream_hpss.py.

    python3 -B test_ensemble_hpss.py
"""
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ensemble_copy as ec  # noqa: E402
import test_ensemble_copy as tec  # noqa: E402

SCRIPT = HERE / "ensemble_hpss.sh"
H = "/home/j/josephrb/test-ens"
R = "ens-copy-test"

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
       [ -n "$STUB_PUT_FAIL" ] && case "$dst" in *.part) exit 73;; esac
       [ -n "$STUB_TOUCH" ] && case "$dst" in *.part) "$STUB_PY" -c 'import os,sys; s=os.lstat(sys.argv[1]); os.utime(sys.argv[1], ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))' "$STUB_TOUCH";; esac
       exit 0;;
  get) dst=$1; src=$3; [ "$dst" = - ] || exit 66
       if [ -n "$STUB_GET_CORRUPT" ] && case "$src" in *.part) true;; *) false;; esac; then
         "$STUB_PY" -c 'import sys; b=bytearray(open(sys.argv[1],"rb").read()); b[700]^=1; sys.stdout.buffer.write(bytes(b))' "$FAKE_HPSS$src"
       else cat "$FAKE_HPSS$src" || exit 71; fi;;
  rm) rm -f "$FAKE_HPSS$1";;
  hashcreate) [ -n "$STUB_HC_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "abc (md5) $1";;
  hashverify) [ -n "$STUB_HV_FAIL" ] && exit 1; [ -f "$FAKE_HPSS$1" ] && echo "$1: (md5) OK";;
  mv) mv "$FAKE_HPSS$1" "$FAKE_HPSS$2";;
  *) exit 65;;
esac
'''
QUOTA = r'''#!/bin/bash
[ -n "$STUB_Q_TOUCH" ] && "$STUB_PY" -c 'import os,sys; s=os.lstat(sys.argv[1]); os.utime(sys.argv[1], ns=(s.st_atime_ns, s.st_mtime_ns + 10**9))' "$STUB_Q_TOUCH"
echo "| josephrb usage on HPSS charged to m3246 |  ${STUB_USED:-464.00GiB} |   ${STUB_QUOTA:-512.00GiB} |          90.6% |"
'''


def make_stubs(bindir):
    """hsi and hpssquota against $FAKE_HPSS, and a GNU-style `tar -tvf -` (any other tar call is the real tar)."""
    bindir.mkdir(exist_ok=True)
    realtar = shutil.which("tar")
    tar = ("#!/bin/bash\n"
           'if [ "$1" = -tvf ] && [ "$2" = - ]; then\n'
           f'  exec {sys.executable} -c "import sys,tarfile,time,os\n'
           'drop = os.environ.get(\'STUB_TVF_DROP\'); bump = os.environ.get(\'STUB_TVF_SIZE\')\n'
           'with tarfile.open(fileobj=sys.stdin.buffer, mode=\'r|\') as tf:\n'
           '    for k, m in enumerate(tf):\n'
           '        if drop and k == 0: continue\n'
           '        print(\'-rw-r----- %d/%d %10d %s %s\' % (m.uid, m.gid, m.size + (1 if bump and k == 0 else 0), '
           'time.strftime(\'%Y-%m-%d %H:%M\', time.gmtime(m.mtime)), m.name))"\n'
           'fi\n'
           f'exec {realtar} "$@"\n')
    for n, body in {"hsi": HSI, "hpssquota": QUOTA, "tar": tar}.items():
        f = bindir / n
        f.write_text(body)
        f.chmod(f.stat().st_mode | stat.S_IXUSR)


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Harness(tec.Base):
    def setUp(self):
        super().setUp()
        self.list = self.make_list()
        self.dest, _ = self.copy(self.list)
        self.hpss = self.d / "hpss"
        self.hpss.mkdir()
        self.bin = self.d / "bin"
        make_stubs(self.bin)
        self.lane = self.d / "lane"

    def values(self, **over):
        v = {"DEST": str(self.dest), "LIST": str(self.list), "LIST_SHA": sha(self.list.read_bytes()),
             "SUMS_SHA": sha((self.dest / "COPY.SHA256SUMS").read_bytes()), "HPSS_DIR": H, "ARCHIVE_NAME": R,
             "LANE": str(self.lane), "PY": sys.executable, "CODE_DIR": str(HERE),
             "HPSS_PY_SHA": sha((HERE / "ensemble_hpss.py").read_bytes()),
             "COPY_PY_SHA": sha((HERE / "ensemble_copy.py").read_bytes())}
        v.update(over)
        return v

    def build(self, values):
        t = SCRIPT.read_text()
        for k, val in values.items():
            if val is not None:
                t = t.replace("=__%s__\n" % k, "=%s\n" % val, 1)
        f = self.d / "s.sh"
        f.write_text(t)
        return f

    def run_it(self, env=None, unset=(), **over):
        e = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ["PATH"]), FAKE_HPSS=str(self.hpss),
                 SLURM_JOB_ID="4242", STUB_PY=sys.executable, **(env or {}))
        for k in unset:
            e.pop(k, None)
        p = subprocess.run(["bash", str(self.build(self.values(**over)))], capture_output=True, text=True, env=e,
                           timeout=180)
        return p.returncode, p.stdout + p.stderr

    def final(self):
        return self.hpss / H.lstrip("/") / (R + ".tar")

    def part(self):
        return self.hpss / H.lstrip("/") / (R + ".tar.part")

    def members(self):
        rows = self.rows(self.list)
        return [R + "/" + r[1] for r in rows] + [R + "/COPY.SHA256SUMS", R + "/COPY-RECORD.json"]

    def assert_stopped(self, rc, out, why):
        self.assertEqual(rc, 9, out)
        self.assertIn(why, out)
        self.assertFalse(self.part().exists())
        self.assertFalse(self.final().exists())

    def assert_not_renamed(self, rc, out, why=None):
        self.assertEqual(rc, 1, out)
        if why:
            self.assertIn(why, out)
        self.assertFalse(self.final().exists())
        self.assertIn("ENS-HPSS FAIL archive=%s/%s.tar.part" % (H, R), out)


class Happy(Harness):
    def test_the_copy_is_streamed_verified_and_renamed(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        n = len(self.members())
        self.assertTrue(self.final().exists())
        self.assertFalse(self.part().exists())
        self.assertFalse((self.hpss / H.lstrip("/") / (".%s.put-pilot" % R)).exists())
        for needle in ("pilot: hsi put - / get - round trip OK",
                       "read-back: %d members, %d equal to the manifest of %d" % (n, n, n),
                       "tar -tvf: %d members; EQUAL to the manifest (names, sizes, order)" % n,
                       "members after: %d of %d unchanged" % (n, n), "renamed to %s/%s.tar and listed" % (H, R)):
            self.assertIn(needle, out)
        with tarfile.open(self.final()) as tf:
            ms = tf.getmembers()
            self.assertEqual([m.name for m in ms], self.members())
            for m in ms:
                self.assertEqual(tf.extractfile(m).read(), (self.dest / m.name.split("/", 1)[1]).read_bytes())
        archive = self.final().read_bytes()
        rec = (self.lane / "hpss" / "stream.sha256").read_text().strip()
        self.assertEqual(rec, sha(archive))
        self.assertEqual(out.strip().split("\n")[-1],
                         "ENS-HPSS DONE archive=%s/%s.tar stream_sha256=%s" % (H, R, sha(archive)))
        man = (self.lane / "hpss" / "manifest.tsv").read_text().splitlines()
        sums = dict(reversed(l.split("  ", 1)) for l in (self.dest / "COPY.SHA256SUMS").read_text().splitlines())
        for line in man[:-2]:
            digest, size, name = line.split("\t")
            self.assertEqual(digest, sums[name.split("/", 1)[1]])

    def test_hsi_never_names_a_cfs_or_stage_path(self):
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        log = (self.hpss / "hsi-args.log").read_text()
        self.assertNotIn(str(self.d), log)

    def test_nothing_is_written_under_the_copy(self):
        before = sorted((str(p), p.lstat().st_mtime_ns) for p in self.dest.rglob("*"))
        rc, out = self.run_it()
        self.assertEqual(rc, 0, out)
        self.assertEqual(before, sorted((str(p), p.lstat().st_mtime_ns) for p in self.dest.rglob("*")))


class BeforeHpss(Harness):
    def test_an_unfilled_value_refuses(self):
        for k in ("DEST", "SUMS_SHA", "COPY_PY_SHA"):
            with self.subTest(k=k):
                rc, out = self.run_it(**{k: None})
                self.assert_stopped(rc, out, "an unfilled launcher value")
                self.assertFalse(self.lane.exists())

    def test_a_filled_value_holding_a_double_underscore_is_not_unfilled(self):
        rc, out = self.run_it(ARCHIVE_NAME="ens__copy")
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.hpss / H.lstrip("/") / "ens__copy.tar").exists())

    def test_the_code_must_be_at_its_pins(self):
        rc, out = self.run_it(HPSS_PY_SHA="0" * 64)
        self.assert_stopped(rc, out, "ensemble_hpss.py is %s, not its pin" % sha((HERE / "ensemble_hpss.py").read_bytes()))
        rc, out = self.run_it(COPY_PY_SHA="1" * 64)
        self.assert_stopped(rc, out, "ensemble_copy.py is")
        self.assertFalse(self.lane.exists())

    def test_outside_a_slurm_job_refuses(self):
        rc, out = self.run_it(unset=("SLURM_JOB_ID",))
        self.assert_stopped(rc, out, "not inside a Slurm job")
        self.assertFalse(self.lane.exists())

    def test_an_existing_lane_refuses(self):
        self.lane.mkdir()
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "%s exists" % self.lane)
        Path(str(self.lane) + ".partial").mkdir()
        self.lane.rmdir()
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "%s.partial exists" % self.lane)
        self.assertFalse(self.lane.exists())

    def test_the_pins_of_the_list_and_the_sums(self):
        rc, out = self.run_it(LIST_SHA="0" * 64)
        self.assert_stopped(rc, out, "pass 1 refused")
        self.assertIn("ENS-HPSS check FAIL: Fail: the list", out)
        shutil.rmtree(self.lane)
        rc, out = self.run_it(SUMS_SHA="0" * 64)
        self.assert_stopped(rc, out, "ENS-HPSS check FAIL: Fail: COPY.SHA256SUMS")

    def test_sums_must_list_exactly_the_lists_paths(self):
        sums = self.dest / "COPY.SHA256SUMS"
        os.chmod(sums, 0o600)
        sums.write_text("".join(sums.read_text().splitlines(True)[1:]))
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "does not list exactly the list's paths")

    def test_the_record_must_be_this_copys(self):
        rec = self.dest / "COPY-RECORD.json"
        os.chmod(rec, 0o600)
        doc = json.loads(rec.read_text())
        doc["list_sha256"] = "0" * 64
        rec.write_text(json.dumps(doc))
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "is not this copy's record")

    def test_sums_must_agree_with_the_lists_digests(self):
        """A record forged to name another list (one digest changed) is refused on that digest."""
        rows = self.rows(self.list)
        k = next(i for i, r in enumerate(rows) if r[3] != "-")
        rows[k] = rows[k][:3] + ("f" * 64,)
        list2 = self.d / "list2.tsv"
        list2.write_text(ec.list_text(rows))
        rec = self.dest / "COPY-RECORD.json"
        os.chmod(rec, 0o600)
        doc = json.loads(rec.read_text())
        doc["list_sha256"] = sha(list2.read_bytes())
        rec.write_text(json.dumps(doc))
        rc, out = self.run_it(LIST=str(list2), LIST_SHA=sha(list2.read_bytes()))
        self.assert_stopped(rc, out, "%s: COPY.SHA256SUMS says" % rows[k][1])

    def test_a_changed_or_linked_member_refuses(self):
        rows = self.rows(self.list)
        f = self.dest / rows[3][1]
        os.chmod(f, 0o600)
        with open(f, "ab") as fh:
            fh.write(b" ")
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "pass 1: %s" % f)
        shutil.rmtree(self.lane)
        with open(f, "rb+") as fh:
            fh.truncate(rows[3][2])
        os.link(f, self.d / "second-name")
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "nlink 2")

    def test_a_symlinked_member_refuses(self):
        f = self.dest / self.rows(self.list)[0][1]
        real = self.d / "elsewhere"
        f.rename(real)
        f.symlink_to(real)
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "pass 1")

    def test_a_symlinked_directory_component_refuses(self):
        """lstat of the member follows a linked parent; its realpath does not equal its path."""
        rel = next(r[1] for r in self.rows(self.list) if "/" in r[1])
        sub = self.dest / rel.split("/")[0]
        real = self.d / "moved-dir"
        sub.rename(real)
        sub.symlink_to(real)
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "is not its own realpath")

    def test_a_dest_under_a_protected_path_refuses(self):
        """The fence runs on DEST with the real 36: a DEST spelled under one of them is refused before any open."""
        p = ec.protected_paths()[0]
        rc, out = self.run_it(DEST=p + "/ens-copy-test")
        self.assert_stopped(rc, out, "ENS-HPSS check FAIL: Stop")

    def test_the_quota(self):
        rc, out = self.run_it(env={"STUB_USED": "512.00GiB"})
        self.assert_stopped(rc, out, "does not fit the HPSS quota")
        shutil.rmtree(self.lane)
        rc, out = self.run_it(env={"STUB_USED": "lots"})
        self.assert_stopped(rc, out, "cannot read the HPSS line")

    def test_the_pilot(self):
        rc, out = self.run_it(env={"STUB_PILOT_FAIL": "1"})
        self.assert_stopped(rc, out, "pilot failed")

    def test_an_unsafe_archive_name_or_hpss_dir_refuses(self):
        for over, needle in (({"ARCHIVE_NAME": "a+b"}, "is not [A-Za-z0-9._-]"), ({"ARCHIVE_NAME": "-x"}, "is not [A-Za-z0-9._-]"),
                             ({"HPSS_DIR": "/home/j/a+b"}, "not a plain absolute path"),
                             ({"HPSS_DIR": "home/j"}, "not a plain absolute path")):
            with self.subTest(over=over):
                rc, out = self.run_it(**over)
                self.assertEqual(rc, 9, out)
                self.assertIn(needle, out)
                self.assertFalse(self.lane.exists())

    def test_a_dot_in_the_archive_name_matches_only_a_dot(self):
        """The name check escapes '.', so an existing 'ensXcopy.tar' is not taken for 'ens.copy.tar' (and the reverse
        miss, an existing 'ens.copy.tar' unseen, cannot happen)."""
        d = self.hpss / H.lstrip("/")
        d.mkdir(parents=True)
        (d / "ensXcopy.tar").write_bytes(b"other")
        rc, out = self.run_it(ARCHIVE_NAME="ens.copy")
        self.assertEqual(rc, 0, out)
        (d / "ens.copy.tar").unlink()
        shutil.rmtree(self.lane)
        (d / "ens.copy.tar.part").write_bytes(b"old")
        rc, out = self.run_it(ARCHIVE_NAME="ens.copy")
        self.assertEqual(rc, 9, out)
        self.assertIn("already holds an archive or pilot name", out)

    def test_an_existing_name_refuses(self):
        for name in (R + ".tar", R + ".tar.part", "." + R + ".put-pilot"):
            with self.subTest(name=name):
                d = self.hpss / H.lstrip("/")
                d.mkdir(parents=True, exist_ok=True)
                (d / name).write_bytes(b"old")
                rc, out = self.run_it()
                self.assertEqual(rc, 9, out)
                self.assertIn("already holds an archive or pilot name", out)
                (d / name).unlink()
                shutil.rmtree(self.lane)


class AfterTheStream(Harness):
    def test_a_failed_put_is_not_renamed(self):
        rc, out = self.run_it(env={"STUB_PUT_FAIL": "1"})
        self.assert_not_renamed(rc, out, "STOP: the stream or the put failed")

    def test_a_corrupt_read_back_is_not_renamed(self):
        rc, out = self.run_it(env={"STUB_GET_CORRUPT": "1"})
        self.assert_not_renamed(rc, out)
        self.assertTrue(self.part().exists())

    def test_the_standard_readers_listing_must_equal_the_manifest(self):
        for env in ({"STUB_TVF_DROP": "1"}, {"STUB_TVF_SIZE": "1"}):
            with self.subTest(env=env):
                rc, out = self.run_it(env=env)
                self.assert_not_renamed(rc, out, "DIFFERENT from the manifest")
                self.part().unlink()
                shutil.rmtree(self.lane)

    def test_a_hashverify_failure_is_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HV_FAIL": "1"})
        self.assert_not_renamed(rc, out, "hashverify rc=1")

    def test_a_member_changed_between_pass_1_and_the_stream_aborts_it(self):
        f = self.dest / self.rows(self.list)[4][1]
        rc, out = self.run_it(env={"STUB_Q_TOUCH": str(f)})        # hpssquota runs between check and stream
        self.assert_not_renamed(rc, out, "%s changed between pass 1 and the open" % f)
        self.assertIn("STOP: the stream or the put failed", out)

    def test_a_member_changed_during_the_archive_is_not_renamed(self):
        f = self.dest / self.rows(self.list)[5][1]
        rc, out = self.run_it(env={"STUB_TOUCH": str(f)})
        n = len(self.members())
        self.assert_not_renamed(rc, out, "members after: %d of %d unchanged; first changed %s" % (n - 1, n, f))


class Stream(Harness):
    """ensemble_hpss.py's stream step, in process: a member whose bytes differ from COPY.SHA256SUMS aborts it."""

    def test_a_member_whose_bytes_differ_from_the_sums_aborts(self):
        import ensemble_hpss as eh
        o = self.d / "o"
        o.mkdir()
        v = self.values()
        argv = ["--dest", v["DEST"], "--list", v["LIST"], "--expect-list-sha256", v["LIST_SHA"],
                "--expect-sums-sha256", v["SUMS_SHA"], "--out", str(o)]
        with mock.patch("sys.stdout", new_callable=tec._Buf):
            self.assertEqual(eh.main(["check"] + argv), 0)
        doc = json.loads((o / "members.json").read_text())
        doc["members"][2][3] = "0" * 64                    # the digest the stream must reproduce
        (o / "members.json").unlink()
        (o / "members.json").write_text(json.dumps(doc))
        a = eh.parse(["stream"] + argv)
        sink = open(os.devnull, "wb")
        with self.assertRaisesRegex(eh.Fail, "streamed %d bytes" % doc["members"][2][2]):
            eh.stream(a, sink)
        sink.close()
        self.assertFalse((o / "stream.sha256").exists())


class Read1Hpss(Harness):
    """Read 1 (codex-school, abe194e3): F4, F5 and the split of H9 and S8."""

    def test_f4_a_dest_that_is_a_symlink_refuses_before_its_sums_are_read(self):
        link = self.d / "dest-link"
        link.symlink_to(self.dest)
        rc, out = self.run_it(DEST=str(link))
        self.assert_stopped(rc, out, "dest-link is not a directory, or is a symlink (--dest)")

    def test_f4_a_record_naming_another_dest_refuses(self):
        rec = self.dest / "COPY-RECORD.json"
        os.chmod(rec, 0o600)
        doc = json.loads(rec.read_text())
        doc["dest"] = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/other"
        rec.write_text(json.dumps(doc))
        rc, out = self.run_it()
        self.assert_stopped(rc, out, "is not this copy's record")

    def test_f5_an_hpss_dir_with_a_dot_dotdot_or_tape_component_refuses(self):
        for h in ("/home/j/../x", "/home/j/./x", "/home/j/.tape/x", "/home/j/.."):
            with self.subTest(h=h):
                rc, out = self.run_it(HPSS_DIR=h)
                self.assertEqual(rc, 9, out)
                self.assertIn("has a '.', '..' or .tape component", out)
                self.assertFalse(self.lane.exists())

    def test_s8_a_failed_hashcreate_alone_is_not_renamed(self):
        rc, out = self.run_it(env={"STUB_HC_FAIL": "1"})
        self.assert_not_renamed(rc, out, "hashcreate rc=1")
        self.assertIn("hashverify rc=0", out)


class Read1Verify(Harness):
    """H9 split: the member manifest and the whole-stream digest are each enforced alone."""

    def streamed(self):
        import ensemble_hpss as eh
        o = self.d / "o"
        o.mkdir()
        v = self.values()
        argv = ["--dest", v["DEST"], "--list", v["LIST"], "--expect-list-sha256", v["LIST_SHA"],
                "--expect-sums-sha256", v["SUMS_SHA"], "--out", str(o)]
        with mock.patch("sys.stdout", new_callable=tec._Buf):
            self.assertEqual(eh.main(["check"] + argv), 0)
        sink = io.BytesIO()
        eh.stream(eh.parse(["stream"] + argv), sink)
        return eh, eh.parse(["verify"] + argv), sink.getvalue(), o

    def test_h9a_a_stream_differing_only_in_its_padding_is_refused(self):
        eh, a, raw, o = self.streamed()
        b = bytearray(raw)
        self.assertEqual(b[-1], 0)
        b[-1] = 1                                   # the record padding after the end blocks: no member changes
        with mock.patch("sys.stdout", new_callable=tec._Buf) as so:
            with self.assertRaisesRegex(eh.Fail, "the read-back is not the stream"):
                eh.verify(a, io.BytesIO(bytes(b)))
        self.assertIn("%d equal to the manifest" % len(self.members()), so.text)
        self.assertIn("DIFFERS", so.text)
        with mock.patch("sys.stdout", new_callable=tec._Buf):
            eh.verify(a, io.BytesIO(raw))           # the stream as written passes

    def test_h9b_a_manifest_not_matching_an_intact_stream_is_refused(self):
        eh, a, raw, o = self.streamed()
        man = (o / "manifest.tsv").read_text().split("\n")
        man[1] = "0" * 64 + man[1][64:]
        (o / "manifest.tsv").write_text("\n".join(man))
        with mock.patch("sys.stdout", new_callable=tec._Buf) as so:
            with self.assertRaisesRegex(eh.Fail, "the read-back is not the stream"):
                eh.verify(a, io.BytesIO(raw))
        self.assertIn("EQUAL", so.text)


class Read2Hpss(Harness):
    def test_n3_a_list_in_a_symlinked_directory_refuses(self):
        real = self.d / "real-list"
        real.mkdir()
        shutil.copyfile(self.list, real / "list.tsv")
        os.symlink(real, self.d / "list-dir-link")
        rc, out = self.run_it(LIST=str(self.d / "list-dir-link/list.tsv"))
        self.assert_stopped(rc, out, "(--list's directory)")

    def test_n3_a_protected_dest_refuses_without_a_realpath(self):
        import ensemble_hpss as eh
        q = ec.protected_paths()
        o = self.d / "o"
        o.mkdir()
        v = self.values(DEST=q[0] + "/ens-copy-test")
        a = eh.parse(["check", "--dest", v["DEST"], "--list", v["LIST"], "--expect-list-sha256", v["LIST_SHA"],
                      "--expect-sums-sha256", v["SUMS_SHA"], "--out", str(o)])
        with mock.patch("os.path.realpath", side_effect=AssertionError("realpath on --dest")):
            with self.assertRaisesRegex(ec.Stop, "is UNDER protected"):
                eh.members(a, q)


class Read2Dest(Harness):
    def test_n3_a_symlinked_dest_is_lstat_refused_before_any_realpath(self):
        import ensemble_hpss as eh
        link = self.d / "dest-link"
        link.symlink_to(self.dest)
        o = self.d / "o"
        o.mkdir()
        v = self.values(DEST=str(link))
        a = eh.parse(["check", "--dest", v["DEST"], "--list", v["LIST"], "--expect-list-sha256", v["LIST_SHA"],
                      "--expect-sums-sha256", v["SUMS_SHA"], "--out", str(o)])
        with mock.patch("os.path.realpath", side_effect=AssertionError("realpath on --dest")):
            with self.assertRaisesRegex(ec.Stop, "dest-link is not a directory, or is a symlink"):
                eh.members(a, ec.protected_paths())


if __name__ == "__main__":
    unittest.main(verbosity=1)
