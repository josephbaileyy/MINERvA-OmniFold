"""Tests of the tape-stage package: the stager on synthetic tars, the generator on the committed records, and the
login, job and connect scripts with faked cluster tools.

    python3 -I -B test_tapestage.py
"""
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
import importlib.util as _fts_ilu  # noqa: E402  the fleet VM's launcher-test support (docs/orchestration/fleet-power)
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = _fts_ilu.spec_from_file_location("fleet_test_support", _fts_path)
fts = _fts_ilu.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))


def setUpModule():
    # The fixtures assume the laptop's umask 022; omni-fleet's default is 0002 (group-writable fixture dirs, which the
    # gates correctly refuse). Pinned here so the suite means the same on every host (director, 2026-12-14). The
    # launchers' own umask is not this: login/stager pin 077 themselves, connect's comes from the portability sweep.
    global _UMASK, _TMP
    _UMASK = os.umask(0o022)
    # The director (2026-12-14), found in stage0fetch: a test that calls self.setUp() again replaced self.d, and
    # tearDown removed only the last one, so dirs were left in TMPDIR. Every in-process temp dir now goes under one
    # private dir per run, and tearDownModule fails the run if anything is left in it.
    _TMP = tempfile.mkdtemp(prefix="tps-suite-")
    tempfile.tempdir = _TMP


def tearDownModule():
    os.umask(_UMASK)
    tempfile.tempdir = None
    left = sorted(os.listdir(_TMP))
    if left:
        raise AssertionError(f"the suite left {len(left)} temp entries in {_TMP}: {left[:5]}")
    os.rmdir(_TMP)
import make_tapestage as mk  # noqa: E402
import stage_tape as st  # noqa: E402

TOP_REAL = "/pscratch/sd/j/josephrb/ensemble-tapestage-20261212"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def sums_rows(script_text):
    block = re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", script_text, re.S)[1]
    return [line.split("  ", 1) for line in block.splitlines()]


def make_tar(path, members, extra=(), fmt=tarfile.GNU_FORMAT):
    """members: {name: bytes}; extra: (name, type, linkname) link or special entries."""
    with tarfile.open(path, "w", format=fmt) as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        for name, typ, link in extra:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = typ, link
            tf.addfile(info)
    return path.read_bytes()


def unlock(d):
    for root, dirs, _ in os.walk(d):
        for x in dirs:
            os.chmod(os.path.join(root, x), 0o755)


def remove_conn_dir(d):
    """A Launcher setUp's cleanup: runs even when setUp raises (tearDown does not), and opens 0500 dirs first."""
    if os.path.lexists(d):
        unlock(d)
        shutil.rmtree(d)


def scrub(d):
    """remove a fixture dir as the tearDowns do (dirs 0755, files 0644, links untouched); a dir already gone is fine.
    Login.setUp registers it for its own self.d, so a test that calls self.setUp() again leaves nothing behind."""
    if not os.path.lexists(d):
        return
    unlock(d)
    for root, _, fs in os.walk(d):
        for f in fs:
            if not os.path.islink(os.path.join(root, f)):
                os.chmod(os.path.join(root, f), 0o644)
    shutil.rmtree(d)


class Stager(unittest.TestCase):
    """stage_tape.py on three synthetic tars served by a fake hsi (or a pscratch copy)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tapestage-")).resolve()
        self.top = self.d / "top"
        self.top.mkdir()
        self.hpss = self.d / "hpss"
        self.log = self.d / "hsi.log"
        fake_bin(self.d, "hsi", f'''echo "hsi $*" >> {self.log}
[ "$1" = -q ] || exit 7
case "$2" in "get - : "/*) p=${{2#get - : }} ;; *) exit 8 ;; esac
cat "{self.hpss}$p" || exit 9
[ -n "${{T_HSI_EXTRA:-}}" ] && printf extra
exit ${{T_HSI_RC:-0}}''')
        self.data = {
            "cstat": {f"pscratch/s/data_b{i}.npz": os.urandom(3000 + i) for i in (21, 22, 23)},
            "central": {"pscratch/s/data_b-_j-.npz": os.urandom(2500)},
            "cresp": {"pscratch/mp1/lateral/lat_em_m1.npz": os.urandom(70000),
                      "pscratch/mp1/unf/mp1s1_em_m1_b-_j-.npz": os.urandom(1200),
                      "pscratch/w2b/lateral/lat_w2b_rr0.npz": os.urandom(900)},     # unlisted (W2b)
        }
        self.extra = {g: [] for g in self.data}
        self.extra["cstat"] = [("tmp/HTAR_CF_CHK_1", tarfile.REGTYPE, "")]
        self.build()

    def build(self, skip=(), mutate=None):
        self.tars, groups = {}, {}
        for g, members in self.data.items():
            tar = self.hpss / f"home/{g}.tar"
            tar.parent.mkdir(parents=True, exist_ok=True)
            m = dict(members)
            for name, typ, _ in self.extra[g]:
                if typ == tarfile.REGTYPE:
                    m[name] = b"check"
            raw = make_tar(tar, m, [e for e in self.extra[g] if e[1] != tarfile.REGTYPE])
            self.tars[g] = raw
            listed = [n for n in members if "w2b" not in n]
            groups[g] = {"source": {"hpss": f"/home/{g}.tar", "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(),
                                    "sha256": sha(raw) if g == "cresp" else None,
                                    "pscratch_copy": str(self.d / "copy/stage0.tar") if g == "cresp" else None},
                         "members": [{"member": n, "dest": f"{g}/{n.split('/')[-2]}/{n.split('/')[-1]}"
                                      if g == "cresp" else f"{g}/{n.split('/')[-1]}",
                                      "sha256": sha(members[n]),
                                      "bytes": len(members[n]), "pin": f"rec:{i}"}
                                     for i, n in enumerate(listed, 1) if n not in skip]}
        self.table = {"schema": "tapestage/1", "dest_top": str(self.top), "quota_factor": 1.5, "groups": groups}
        if mutate:
            mutate(self.table)
        self.write_table()

    def write_table(self):
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        self.tpath = self.d / "stage.json"
        self.tpath.write_bytes(raw)
        self.spec = f"{self.tpath}:{sha(raw)}"

    def tearDown(self):
        unlock(self.d)
        shutil.rmtree(self.d)

    def reset_top(self):
        unlock(self.top)
        shutil.rmtree(self.top)
        self.top.mkdir()

    def run_stage(self, groups="cstat,cresp,central", spec=None, top=None, **env):
        e = dict(os.environ, **env)
        e.pop("PYTHONPATH", None)
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "stage_tape.py"), "--table", spec or self.spec,
                               "--groups", groups, "--dest-top", str(top or self.top), "--hsi",
                               str(self.d / "bin/hsi")], capture_output=True, text=True, env=e, timeout=120)

    def receipt(self):
        return json.loads((self.top / "RECEIPT.json").read_text())

    def staged(self):
        return sorted(str(p.relative_to(self.top)) for p in self.top.rglob("*") if p.is_file()
                      and "logs-stage" not in p.parts)

    def assert_stopped(self, r, reason):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(reason, r.stderr)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn(reason, rec["reason"])
        promoted = [p for p in self.staged() if p.endswith(".npz")]
        self.assertEqual(promoted, [], "nothing is promoted on a STOP")
        self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual([p for p in self.staged() if p.endswith(".partial")], [])

    def test_pass_stages_every_listed_member_read_only(self):
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        want = sorted(m["dest"] for g in self.table["groups"].values() for m in g["members"])
        self.assertEqual(self.staged(), sorted(want + ["RECEIPT.json", "SHA256SUMS"]))
        for g, grp in self.table["groups"].items():
            for m in grp["members"]:
                p = self.top / m["dest"]
                self.assertEqual(sha(p.read_bytes()), m["sha256"])
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o444)
            self.assertEqual(stat.S_IMODE((self.top / g).stat().st_mode), 0o555)
        self.assertEqual(stat.S_IMODE((self.top / "cresp/lateral").stat().st_mode), 0o555)
        self.assertFalse(any("w2b" in p or "HTAR" in p for p in self.staged()), "unlisted members are never written")
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "PASS")
        self.assertEqual(rec["files"], len(want))
        self.assertEqual({g: rec["groups"][g]["source"]["kind"] for g in rec["groups"]},
                         {"cstat": "hsi", "central": "hsi", "cresp": "hsi"})
        for g in rec["groups"]:
            self.assertEqual(rec["groups"][g]["source"]["bytes"], len(self.tars[g]))
            self.assertEqual(rec["groups"][g]["source"]["hsi_rc"], 0)
        sums = (self.top / "SHA256SUMS").read_text().splitlines()
        ms = sorted((m for g in self.table["groups"].values() for m in g["members"]), key=lambda m: m["dest"])
        self.assertEqual(sums, [f"{m['sha256']}  {m['dest']}" for m in ms])
        self.assertEqual(stat.S_IMODE((self.top / "RECEIPT.json").stat().st_mode), 0o444)
        calls = self.log.read_text().splitlines()
        self.assertEqual(calls, [f"hsi -q get - : /home/{g}.tar" for g in ("cstat", "central", "cresp")])
        unf = [m for m in rec["groups"]["cresp"]["members"] if "unf" in m["dest"]][0]
        self.assertEqual((unf["bytes"], unf["bytes_pinned"]), (1200, 1200))

    def test_default_groups_leave_central_out(self):
        r = self.run_stage(groups="cstat,cresp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.top / "central").exists())
        self.assertNotIn("central", self.log.read_text())
        self.assertEqual(self.receipt()["requested"], ["cstat", "cresp"])

    def test_groups_argument(self):
        for g in ("cstat", "cresp", "central", "cstat,central", "cstat,cresp,cresp", "cstat,cresp,w2b", ""):
            r = self.run_stage(groups=g)
            self.assertEqual(r.returncode, 2, g)
            self.assertIn("--groups", r.stderr)
        self.assertFalse(self.log.exists())

    def test_pscratch_copy_of_the_exact_size_is_read_instead_of_hsi(self):
        (self.d / "copy").mkdir()
        (self.d / "copy/stage0.tar").write_bytes(self.tars["cresp"])
        r = self.run_stage(groups="cstat,cresp")
        self.assertEqual(r.returncode, 0, r.stderr)
        src = self.receipt()["groups"]["cresp"]["source"]
        self.assertEqual((src["kind"], src["path"], src["hsi_rc"]), ("pscratch-copy", str(self.d / "copy/stage0.tar"), None))
        self.assertNotIn("cresp", self.log.read_text())

    def test_a_pscratch_copy_of_another_size_or_a_link_falls_back_to_hsi(self):
        (self.d / "copy").mkdir()
        (self.d / "copy/stage0.tar").write_bytes(self.tars["cresp"] + b"\0" * 512)
        r = self.run_stage(groups="cstat,cresp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.receipt()["groups"]["cresp"]["source"]["kind"], "hsi")
        self.reset_top()
        (self.d / "copy/stage0.tar").unlink()
        (self.d / "real.tar").write_bytes(self.tars["cresp"])
        os.symlink(self.d / "real.tar", self.d / "copy/stage0.tar")
        r = self.run_stage(groups="cstat,cresp")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.receipt()["groups"]["cresp"]["source"]["kind"], "hsi")

    def test_a_pscratch_copy_with_other_bytes_stops_and_does_not_fall_back(self):
        (self.d / "copy").mkdir()
        bad = bytearray(self.tars["cresp"])
        bad[-1] ^= 1                                       # in the end padding: the members still hash right
        (self.d / "copy/stage0.tar").write_bytes(bytes(bad))
        r = self.run_stage(groups="cstat,cresp")
        self.assert_stopped(r, "cresp: the stream is")
        self.assertNotIn("cresp", self.log.read_text())

    def test_stream_md5_mismatch_stops(self):
        self.table["groups"]["cstat"]["source"]["md5"] = "0" * 32
        self.write_table()
        self.assert_stopped(self.run_stage(), "cstat: the stream is")

    def test_stream_sha256_mismatch_stops(self):
        self.table["groups"]["cresp"]["source"]["sha256"] = "0" * 64
        self.write_table()
        self.assert_stopped(self.run_stage(), "cresp: the stream is")

    def test_stream_size_mismatch_stops(self):
        self.table["groups"]["central"]["source"]["bytes"] += 1
        self.write_table()
        self.assert_stopped(self.run_stage(), "central: the stream is")

    def test_trailing_bytes_after_the_archive_are_hashed(self):
        self.assert_stopped(self.run_stage(T_HSI_EXTRA="1"), "cstat: the stream is")

    def test_hsi_failure_stops_even_with_good_bytes(self):
        self.assert_stopped(self.run_stage(T_HSI_RC="3"), "cstat: hsi exited 3")

    def test_member_pin_mismatch_stops_and_leaves_refused_files(self):
        self.table["groups"]["cresp"]["members"][0]["sha256"] = "1" * 64
        self.write_table()
        self.assert_stopped(self.run_stage(), "hashes to")
        refused = [p for p in self.staged() if p.endswith(".REFUSED")]
        self.assertIn("cresp/lateral/lat_em_m1.npz.REFUSED", refused)
        self.assertIn("cstat/data_b21.npz.REFUSED", refused, "an earlier group's verified members are not promoted")

    def test_the_member_is_re_read_from_disk_after_it_is_written(self):
        # a file whose bytes change on disk after the write-time hash: only the re-read can catch it
        real = st.open_nofollow
        def changed_in_place(path):                        # same inode, other bytes
            if str(path).endswith("lat_em_m1.npz.partial"):
                with open(path, "r+b") as f:
                    first = f.read(1)
                    assert first, "the member is empty"
                    f.seek(0)
                    f.write(bytes([first[0] ^ 0xFF]))      # always another byte (b"X" was a no-op 1 time in 256)
            return real(path)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "open_nofollow", changed_in_place):
            rc = st.main(argv)
        self.assertEqual(rc, 2)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn("(re-read ", rec["reason"])
        self.assertNotIn("is not the file this run wrote", rec["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_partial_replaced_by_another_inode_stops(self):
        real = st.open_nofollow
        def swapped(path):
            if str(path).endswith("lat_em_m1.npz.partial"):
                data = Path(path).read_bytes()
                os.link(path, str(path) + ".keep")            # the old inode stays alive, so the new one differs (ext4 reuses)
                os.unlink(path)
                Path(path).write_bytes(data)                  # the same bytes, a new inode
            return real(path)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "open_nofollow", swapped):
            self.assertEqual(st.main(argv), 2)
        self.assertIn("is not the file this run wrote", self.receipt()["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_partial_swapped_after_verification_is_not_promoted(self):
        real = st.stage_group
        def swap_after(group, *a):
            out = real(group, *a)
            if group == "cresp":
                p = self.top / "cresp/lateral/lat_em_m1.npz.partial"
                data = p.read_bytes()
                os.link(p, str(p) + ".keep")                  # the old inode stays alive, so the new one differs (ext4 reuses)
                p.unlink()
                p.write_bytes(data)                           # the verified bytes, a new inode
            return out
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "stage_group", swap_after):
            self.assertEqual(st.main(argv), 2)
        self.assertIn("is not the inode this run verified", self.receipt()["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_partial_that_is_a_link_stops(self):
        real = st.open_nofollow
        def linked(path):
            if str(path).endswith("lat_em_m1.npz.partial"):
                os.rename(path, str(path) + ".moved")
                os.symlink(str(path) + ".moved", path)
            return real(path)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "open_nofollow", linked):
            self.assertEqual(st.main(argv), 2)
        self.assertEqual(self.receipt()["verdict"], "STOP")
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_failure_after_promotion_rolls_back_every_promoted_name(self):
        real = st.write_ro
        def fail_receipt(path, text, created=None):
            if path.endswith("RECEIPT.json") and '"PASS"' in text:
                raise OSError("planted: the receipt cannot be written")
            return real(path, text, created)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "write_ro", fail_receipt):
            self.assertEqual(st.main(argv), 2)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn("planted", rec["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [], "promoted names are removed")
        self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual(stat.S_IMODE((self.top / "cstat").stat().st_mode), 0o755)

    def test_a_pass_receipt_that_cannot_be_published_leaves_no_pass(self):
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        real_link, real_fchmod = os.link, os.fchmod
        seen = []
        def link_fails_once(src, dst, **k):
            if str(dst).endswith("RECEIPT.json") and not seen:
                seen.append(dst)
                raise OSError("planted: the receipt link fails")
            return real_link(src, dst, **k)
        n = []
        def fchmod_fails_second(fd, mode):                    # 1: SHA256SUMS, 2: the PASS receipt, 3: the STOP one
            n.append(fd)
            if len(n) == 2:
                raise OSError("planted: the receipt chmod fails")
            return real_fchmod(fd, mode)
        for name, fake in (("link", link_fails_once), ("fchmod", fchmod_fails_second)):
            with self.subTest(name=name):
                self.reset_top()
                with unittest.mock.patch.object(os, name, fake):
                    self.assertEqual(st.main(argv), 2)
                rec = self.receipt()
                self.assertEqual(rec["verdict"], "STOP")
                self.assertIn("planted", rec["reason"])
                self.assertEqual(rec["cleanup_errors"], [])
                self.assertEqual([p for p in self.staged() if p.endswith((".npz", ".tmp", ".partial"))], [])
                self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual((len(seen), len(n)), (1, 3))

    def argv(self):
        return ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]

    def test_the_stager_writes_owner_only_under_any_inherited_umask(self):
        old = os.umask(0o022)
        try:
            self.assertEqual(st.main(self.argv()), 0)
        finally:
            os.umask(old)
        self.assertEqual(stat.S_IMODE((self.top / "logs-stage").stat().st_mode), 0o700)
        for p in (self.top / "logs-stage").iterdir():
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600, p.name)

    def test_a_failed_tmp_cleanup_after_the_pass_receipt_keeps_the_pass(self):
        real = os.unlink
        def unlink(path, *a, **k):
            if str(path).endswith("RECEIPT.json.tmp"):
                raise OSError("planted: EIO")
            return real(path, *a, **k)
        with unittest.mock.patch.object(os, "unlink", unlink):
            self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(self.receipt()["verdict"], "PASS")
        self.assertIn("cresp/lateral/lat_em_m1.npz", self.staged())
        self.assertIn("RECEIPT.json.tmp", self.staged(), "a leftover, never a rollback")

    def test_a_failed_tmp_cleanup_of_the_stop_receipt_is_reported(self):
        self.table["groups"]["cresp"]["members"][0]["sha256"] = "1" * 64
        self.write_table()
        real = os.unlink
        def unlink(path, *a, **k):
            if str(path).endswith("RECEIPT.json.tmp"):
                raise OSError("planted: EIO")
            return real(path, *a, **k)
        err = io.StringIO()
        with unittest.mock.patch.object(os, "unlink", unlink), unittest.mock.patch.object(sys, "stderr", err):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual(self.receipt()["verdict"], "STOP")
        self.assertIn("note: kept ", err.getvalue())
        self.assertIn("RECEIPT.json.tmp", err.getvalue())

    def test_a_failing_stderr_on_a_stop_still_exits_2(self):
        self.table["groups"]["cresp"]["members"][0]["sha256"] = "1" * 64
        self.write_table()
        real = os.unlink
        def unlink(path, *a, **k):                            # a cleanup note is produced ...
            if str(path).endswith("RECEIPT.json.tmp"):
                raise OSError("planted: EIO")
            return real(path, *a, **k)
        class Broken:                                         # ... and only its write fails
            out = []
            def write(self, text):
                if text.startswith("note:"):
                    raise OSError("planted: EPIPE")
                self.out.append(text)
                return len(text)
            def flush(self):
                pass
        err = Broken()
        with unittest.mock.patch.object(os, "unlink", unlink), unittest.mock.patch.object(sys, "stderr", err):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual(self.receipt()["verdict"], "STOP")
        self.assertIn("STOP: ", "".join(err.out))

    def test_a_failed_tmp_cleanup_of_sha256sums_is_listed_in_the_receipt(self):
        real = os.unlink
        def unlink(path, *a, **k):
            if str(path).endswith("SHA256SUMS.tmp"):
                raise OSError("planted: EIO")
            return real(path, *a, **k)
        with unittest.mock.patch.object(os, "unlink", unlink):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "PASS")
        self.assertEqual(len(rec["leftovers"]), 1)
        self.assertIn("SHA256SUMS.tmp", rec["leftovers"][0])

    def test_an_unreadable_final_name_after_its_link_is_rolled_back(self):
        real = os.lstat
        def lstat(path, *a, **k):
            if str(path).endswith("cstat/data_b22.npz"):
                raise OSError("planted: lstat fails")
            return real(path, *a, **k)
        with unittest.mock.patch.object(os, "lstat", lstat):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertIn("planted", self.receipt()["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [], "the linked name is removed too")

    def test_a_broken_stdout_after_the_pass_receipt_is_still_a_pass(self):
        class Broken:                                         # stdout fails at the PASS line, after the commit
            def write(self, text):
                if "PASS staged" in text:
                    raise OSError("planted: EPIPE")
                return len(text)
            def flush(self):
                pass
        with unittest.mock.patch.object(sys, "stdout", Broken()):
            rc = st.main(self.argv())
        self.assertEqual(rc, 0)
        self.assertEqual(self.receipt()["verdict"], "PASS")
        self.assertIn("cresp/lateral/lat_em_m1.npz", self.staged())

    def test_the_trailer_after_the_end_marker_is_recorded(self):
        self.assertEqual(st.main(self.argv()), 0)
        src = self.receipt()["groups"]["cstat"]["source"]
        self.assertIs(src["trailer_zero"], True)
        raw = self.tars["cstat"]
        self.assertEqual(src["trailer_bytes"], len(raw) - src["end_of_archive"])
        self.assertEqual(set(raw[src["end_of_archive"]:]), {0})
        later = self.d / "later.tar"
        make_tar(later, {}, [("hidden", tarfile.SYMTYPE, "/etc/passwd")])
        for name, cut, tail_of in (("in tarfile's buffer", src["end_of_archive"] + 1024, later),
                                   ("after it", len(raw), later),
                                   ("no end marker", src["end_of_archive"], None)):
            with self.subTest(name=name):
                self.reset_top()
                tail = raw[:cut] + (tail_of.read_bytes() if tail_of else b"")
                (self.hpss / "home/cstat.tar").write_bytes(tail)
                s = self.table["groups"]["cstat"]["source"]
                s["bytes"], s["md5"] = len(tail), hashlib.md5(tail).hexdigest()
                self.write_table()
                self.assertEqual(st.main(self.argv()[:1] + [self.spec] + self.argv()[2:]), 0)
                got = self.receipt()["groups"]["cstat"]["source"]
                self.assertIs(got["trailer_zero"], False)
                self.assertEqual(got["end_of_archive"], src["end_of_archive"])

    def test_a_failed_second_link_rolls_back_the_first(self):
        real, n = os.link, []
        def link_once(src, dst, **k):
            n.append(dst)
            if len(n) == 2:
                raise OSError("planted: the second link fails")
            return real(src, dst, **k)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st.os, "link", link_once):
            self.assertEqual(st.main(argv), 2)
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_an_existing_refused_name_is_not_replaced(self):
        self.table["groups"]["cresp"]["members"][0]["sha256"] = "1" * 64
        self.write_table()
        real = st.stage_group
        def plant(group, *a):
            if group == "cresp":
                (self.top / "cresp/lateral/lat_em_m1.npz.REFUSED").write_bytes(b"sentinel")
            return real(group, *a)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "stage_group", plant):
            self.assertEqual(st.main(argv), 2)
        self.assertEqual((self.top / "cresp/lateral/lat_em_m1.npz.REFUSED").read_bytes(), b"sentinel")
        self.assertTrue((self.top / "cresp/lateral/lat_em_m1.npz.partial").exists())

    def test_a_linked_intermediate_directory_stops(self):
        outside = self.d / "outside"
        outside.mkdir()
        real = st.make_dirs
        def plant(top, rel):
            if rel == "cresp/unf":
                os.rename(os.path.join(top, "cresp"), str(self.d / "cresp-moved"))
                os.symlink(outside, os.path.join(top, "cresp"))
            return real(top, rel)
        argv = ["--table", self.spec, "--groups", "cstat,cresp", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]
        with unittest.mock.patch.object(st, "make_dirs", plant):
            self.assertEqual(st.main(argv), 2)
        self.assertEqual(list(outside.iterdir()), [], "nothing is written through the link")
        self.assertIn("is a link", self.receipt()["reason"])

    def test_a_pscratch_copy_reaching_a_tape_path_is_not_read(self):
        (self.d / ".tape").mkdir()
        (self.d / ".tape/stage0.tar").write_bytes(self.tars["cresp"])
        (self.d / "copy").mkdir()
        os.symlink(self.d / ".tape", self.d / "copy/real")
        self.table["groups"]["cresp"]["source"]["pscratch_copy"] = str(self.d / "copy/real/stage0.tar")
        self.write_table()
        r = self.run_stage(groups="cstat,cresp")
        self.assert_stopped(r, "has a .tape component")

    def test_member_size_mismatch_stops(self):
        self.table["groups"]["cstat"]["members"][1]["bytes"] += 1
        self.write_table()
        self.assert_stopped(self.run_stage(), "is not a regular file of")

    def test_a_listed_member_missing_from_the_tar_stops(self):
        self.table["groups"]["cstat"]["members"].append(
            {"member": "pscratch/s/data_b99.npz", "dest": "cstat/data_b99.npz", "sha256": "2" * 64, "bytes": 5,
             "pin": "x"})
        self.write_table()
        self.assert_stopped(self.run_stage(), "1 listed members not in the tar")

    def test_link_and_special_members_anywhere_stop(self):
        for typ, link in ((tarfile.SYMTYPE, "/etc/passwd"), (tarfile.LNKTYPE, "pscratch/s/data_b21.npz"),
                          (tarfile.FIFOTYPE, ""), (tarfile.CHRTYPE, "")):
            with self.subTest(typ=typ):
                self.extra["cstat"] = [("pscratch/s/unlisted", typ, link)]
                self.build()
                self.reset_top()
                self.assert_stopped(self.run_stage(), "is a link or special file")

    def test_a_listed_member_that_is_a_link_stops(self):
        self.extra["central"] = [("pscratch/s/data_b-_j-.npz", tarfile.SYMTYPE, "/x")]
        self.data["central"] = {"pscratch/s/other.npz": b"o"}
        self.build(mutate=lambda t: t["groups"]["central"]["members"].append(
            {"member": "pscratch/s/data_b-_j-.npz", "dest": "central/data_b-_j-.npz", "sha256": "3" * 64,
             "bytes": 1, "pin": "x"}))
        self.assert_stopped(self.run_stage(), "is a link or special file")

    def test_a_member_twice_in_the_tar_stops(self):
        tar = self.hpss / "home/central.tar"
        data = self.data["central"]["pscratch/s/data_b-_j-.npz"]
        with tarfile.open(tar, "w", format=tarfile.GNU_FORMAT) as tf:
            for _ in range(2):
                info = tarfile.TarInfo("pscratch/s/data_b-_j-.npz")
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        raw = tar.read_bytes()
        self.table["groups"]["central"]["source"].update(bytes=len(raw), md5=hashlib.md5(raw).hexdigest())
        self.write_table()
        self.assert_stopped(self.run_stage(), "appears twice")

    def test_a_truncated_stream_stops(self):
        tar = self.hpss / "home/cresp.tar"
        tar.write_bytes(self.tars["cresp"][:40000])
        r = self.run_stage()
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.receipt()["verdict"], "STOP")
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_the_top_must_exist_be_no_link_and_hold_no_earlier_run(self):
        r = self.run_stage(top=self.d / "absent")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not the table's", r.stderr)
        self.table["dest_top"] = str(self.d / "absent")
        self.write_table()
        r = self.run_stage(top=self.d / "absent")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not a directory", r.stderr)
        os.symlink(self.top, self.d / "absent")
        r = self.run_stage(top=self.d / "absent")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is a link", r.stderr)
        self.table["dest_top"] = str(self.top)
        self.write_table()
        self.assertEqual(self.run_stage().returncode, 0)
        r = self.run_stage()
        self.assertEqual(r.returncode, 2)
        self.assertRegex(r.stderr, r"File exists: .*logs-stage")       # refused at the lock, before any group
        self.assertEqual(self.receipt()["verdict"], "PASS", "a second run touches nothing")

    def test_a_group_directory_that_exists_stops(self):
        (self.top / "cstat").mkdir()
        r = self.run_stage()
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"{self.top}/cstat exists", r.stderr)

    def test_the_table_is_pinned(self):
        r = self.run_stage(spec=f"{self.tpath}:{'0' * 64}")
        self.assertEqual(r.returncode, 2)
        self.assertIn(" is not 000", r.stderr)
        self.assertFalse((self.top / "logs-stage").exists())

    def test_table_validation(self):
        cases = {
            "member": ("/abs/path", "is not a safe relative path"),
            "dest": ("cstat/../x", "is not a safe relative path"),
        }
        for key, (val, msg) in cases.items():
            with self.subTest(key=key):
                t = json.loads(json.dumps(self.table))
                t["groups"]["cstat"]["members"][0][key] = val
                with self.assertRaisesRegex(st.Refused, re.escape(msg)):
                    self.check_table(t)
        bad = [
            (lambda t: t["groups"]["cstat"]["members"][0].update(dest="cresp/x.npz"), "must lie under cstat/"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(dest="cstat/x.partial"), "must lie under"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(sha256="x"), "no sha256 pin"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(bytes=0), "positive integer"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(bytes=None), "positive integer"),
            (lambda t: t["groups"]["cstat"]["members"][0].pop("bytes"), "positive integer"),
            (lambda t: t["groups"]["cresp"]["source"].update(sha256=None), "missing or malformed source sha256"),
            (lambda t: t["groups"]["cresp"]["source"].pop("sha256"), "missing or malformed source sha256"),
            (lambda t: t["groups"]["cstat"]["source"].update(hpss="/home/x.tar; put a : b.tar"), "hpss path matching"),
            (lambda t: t["groups"]["cstat"]["source"].update(hpss="/home/x/../y.tar"), "not a safe relative"),
            (lambda t: t["groups"]["cstat"]["source"].update(hpss="/home/.tape/y.tar"), ".tape component"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(member="a/.tape/b.npz"), ".tape component"),
            (lambda t: t["groups"]["cstat"]["members"][0].update(dest="cstat/.tape/b.npz"), ".tape component"),
            (lambda t: t["groups"]["cresp"]["source"].update(pscratch_copy="/p/.tape/s.tar"), ".tape component"),
            (lambda t: t["groups"]["cstat"]["members"].append(dict(t["groups"]["cstat"]["members"][0])), "listed twice"),
            (lambda t: t["groups"]["cstat"]["source"].update(md5="x"), "hpss path matching"),
            (lambda t: t["groups"]["cstat"]["source"].update(hpss="rel.tar"), "hpss path matching"),
            (lambda t: t["groups"]["cresp"]["source"].update(sha256="x"), "missing or malformed source sha256"),
            (lambda t: t["groups"]["cresp"]["source"].update(pscratch_copy="rel"), "pscratch_copy"),
            (lambda t: t["groups"].pop("central"), "with groups"),
            (lambda t: t.update(schema="other"), "not a tapestage/1 table"),
            (lambda t: t["groups"]["central"].update(members=[]), "no members"),
        ]
        for f, msg in bad:
            with self.subTest(msg=msg):
                t = json.loads(json.dumps(self.table))
                f(t)
                with self.assertRaisesRegex(st.Refused, re.escape(msg)):
                    self.check_table(t)

    def check_table(self, t):
        raw = json.dumps(t).encode()
        p = self.d / "t.json"
        p.write_bytes(raw)
        return st.load_table(f"{p}:{sha(raw)}")

    def test_pax_and_ustar_tars_read_alike(self):
        for fmt in (tarfile.PAX_FORMAT, tarfile.USTAR_FORMAT):
            with self.subTest(fmt=fmt):
                tar = self.hpss / "home/cstat.tar"
                m = dict(self.data["cstat"])
                raw = make_tar(tar, m, fmt=fmt)
                self.table["groups"]["cstat"]["source"].update(bytes=len(raw), md5=hashlib.md5(raw).hexdigest())
                self.write_table()
                self.reset_top()
                r = self.run_stage(groups="cstat,cresp")
                self.assertEqual(r.returncode, 0, r.stderr)


class Generator(unittest.TestCase):
    """make_tapestage.py on the committed records."""

    @classmethod
    def setUpClass(cls):
        cls.table = json.loads((HERE / "tables/stage.json").read_text())

    def test_check_is_clean(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_tapestage.py"), "--check"],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("make_tapestage --check: OK", r.stdout)

    def test_the_groups_and_their_counts(self):
        g = self.table["groups"]
        self.assertEqual(self.table["dest_top"], TOP_REAL)
        self.assertEqual([len(g[k]["members"]) for k in ("cstat", "cresp", "central")], [30, 33, 1])
        lat = [m for m in g["cresp"]["members"] if "/lateral/" in m["member"]]
        unf = [m for m in g["cresp"]["members"] if "/unf/" in m["member"]]
        self.assertEqual((len(lat), len(unf)), (22, 11))
        self.assertTrue(all(isinstance(m["bytes"], int) and m["bytes"] > 0 for m in g["cresp"]["members"]))
        self.assertEqual(sum(m["bytes"] for m in lat), 17344851598)
        self.assertTrue(all(90000 < m["bytes"] < 100000 for m in unf), [m["bytes"] for m in unf])
        self.assertFalse(any("w2b" in m["member"] or "w2-recoil" in m["member"] for m in g["cresp"]["members"]))
        self.assertEqual(sorted(int(re.search(r"data_b(\d+)_", m["member"])[1]) for m in g["cstat"]["members"]),
                         list(range(21, 51)))
        self.assertEqual(g["central"]["members"][0]["dest"], "central/data_b-_j-.npz")

    def test_every_pin_matches_its_record_independently(self):
        inv = (REPO / mk.PRES / "INVENTORY.sha256").read_text().splitlines()
        for m in self.table["groups"]["cresp"]["members"]:
            path, line = m["pin"].rsplit(":", 1)
            self.assertEqual(inv[int(line) - 1].split(), [m["sha256"], "/" + m["member"]])
        man = (REPO / mk.MANIFEST).read_text().splitlines()
        for g in ("cstat", "central"):
            for m in self.table["groups"][g]["members"]:
                row = man[int(m["pin"].rsplit(":", 1)[1]) - 1].split("\t")
                self.assertIn(m["sha256"], row)
                self.assertIn(f"hpss:{self.table['groups'][g]['source']['hpss']}#{m['member']}", row)
                self.assertIn(str(m["bytes"]), row)

    def test_the_tar_records(self):
        g = self.table["groups"]
        self.assertEqual((g["cresp"]["source"]["bytes"], g["cresp"]["source"]["sha256"], g["cresp"]["source"]["md5"]),
                         (22076692480, "32c8b826da5c9b9d72b0a502ef683709770d651b966d67bd37c4e07b5ffd6ef5",
                          "2e1b9b2b5599c00576d7859f4b0dad6f"))
        self.assertEqual((g["cstat"]["source"]["bytes"], g["cstat"]["source"]["md5"]),
                         (2849280, "d8461e0d46272b8df0baaefac61934ab"))
        self.assertEqual((g["central"]["source"]["bytes"], g["central"]["source"]["md5"]),
                         (99328, "0017162253774879618d912649788c4e"))
        self.assertEqual(g["cresp"]["source"]["pscratch_copy"],
                         "/pscratch/sd/j/josephrb/fd-ct-preserve-20261028/stage0-inputs.tar")

    def test_need_kib_and_the_member_bound(self):
        login = (HERE / "login_tapestage.sh").read_text()
        g = self.table["groups"]
        for key, groups in (("NEED_KIB_SUBMIT", ("cstat", "cresp")), ("NEED_KIB_CENTRAL", ("cstat", "cresp", "central"))):
            want = math.ceil(1.5 * sum(g[k]["source"]["bytes"] for k in groups) / 1024)
            self.assertEqual(int(re.search(rf"^{key}=(\d+)$", login, re.M)[1]), want)
        for k in g:                                       # the recorded members fit inside their tar
            self.assertLess(sum(m["bytes"] or 0 for m in g[k]["members"]), g[k]["source"]["bytes"])

    def test_the_login_and_connect_pins(self):
        login = (HERE / "login_tapestage.sh").read_text()
        rows = sums_rows(login)
        self.assertEqual([r for _, r in rows], [f"{REL}/{b}" for b in mk.BOUND])
        for want, rel in rows:
            self.assertEqual(sha((REPO / rel).read_bytes()), want, rel)
        spec = re.search(r'^TABLE="([^"]+)"$', login, re.M)[1]
        self.assertEqual(spec, f"{REL}/tables/stage.json:{sha((HERE / 'tables/stage.json').read_bytes())}")
        conn = (HERE / "connect_tapestage.sh").read_text()
        self.assertIn(f"SL_SHA={sha(login.encode())}\n", conn)
        self.assertIn(f"SF_SHA={sha((HERE / 'fetch_tapestage.sh').read_bytes())}\n", conn)

    def test_a_record_drift_is_caught(self):
        d = Path(tempfile.mkdtemp(prefix="tapestage-gen-"))
        try:
            pkg = d / REL
            pkg.mkdir(parents=True)
            for f in HERE.iterdir():
                if f.is_file():
                    shutil.copy(f, pkg / f.name)
            shutil.copytree(HERE / "tables", pkg / "tables")
            for rel in ("docs/orchestration/fleet-power/render_power.py", "docs/orchestration/fleet-power/power_linux.sh",
                        "docs/orchestration/fleet-power/render_portable.py", "docs/orchestration/fleet-power/portable.sh",
                        "docs/orchestration/fleet-power/awake_linux.sh", "docs/orchestration/fleet-power/ledger_linux.sh", mk.MANIFEST, f"{mk.PRES}/INVENTORY.sha256", f"{mk.PRES}/preserve.log", mk.EAVAIL, mk.VFCHECK,
                        f"{mk.RET}/hsi-ls-after.txt", f"{mk.RET}/hashcreate-cstat.log.txt",
                        f"{mk.RET}/hashcreate-central.log.txt"):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)
            pins = re.findall(r"\t(docs/\S+/manifests/SHA256SUMS\.\w+):\d+\t", (REPO / mk.MANIFEST).read_text())
            for rel in set(pins):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)
            run = lambda: subprocess.run([sys.executable, "-I", "-B", str(pkg / "make_tapestage.py"), "--check"],
                                         capture_output=True, text=True, timeout=120)
            r = run()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)           # the copy is complete
            p = d / mk.PRES / "INVENTORY.sha256"
            p.write_text(p.read_text().replace("c68351c9a093d167", "c68351c9a093d168", 1))
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("sha256 is not INVENTORY's", r.stdout + r.stderr)
            shutil.copy(REPO / mk.PRES / "INVENTORY.sha256", p)
            self.assertEqual(run().returncode, 0)
            q = d / sorted(set(pins))[0]                     # a manifest row whose pin line says other bytes
            first = q.read_text().splitlines()[0]
            q.write_text(q.read_text().replace(first, ("0" if first[0] != "0" else "1") + first[1:], 1))
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not its pin line", r.stdout + r.stderr)
            shutil.copy(REPO / sorted(set(pins))[0], q)
            self.assertEqual(run().returncode, 0)
            v = d / mk.VFCHECK                                # the vf record's found sha drifts; INVENTORY does not
            text = v.read_text()
            row = [l for l in text.splitlines() if "mp1s1_zero_b-_j-.npz" in l][0]
            cells = row.split("\t")
            cells[5] = "0" * 64
            v.write_text(text.replace(row, "\t".join(cells)))
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("the vf input check is not", r.stdout + r.stderr)
            shutil.copy(REPO / mk.VFCHECK, v)
            lg = pkg / "login_tapestage.sh"                   # a CRLF rewrite drifts the raw bytes
            lg.write_bytes(lg.read_bytes().replace(b"\n", b"\r\n"))
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertRegex(r.stdout + r.stderr, r"DRIFT|not exactly one")
        finally:
            shutil.rmtree(d)


class Login(unittest.TestCase):
    M = "c" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tapestage-login-")).resolve()
        self.addCleanup(scrub, self.d)
        src = (HERE / "login_tapestage.sh").read_text()
        self.top = self.d / "ps/ensemble-tapestage-20261212"
        src = src.replace(f"TOP={TOP_REAL}\n", f"TOP={self.top}\n", 1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        self.log = self.d / "calls.log"
        self.clone_src = self.d / "src"
        for _, r in sums_rows(src):
            (self.clone_src / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.clone_src / r)
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then [ -z "${{GIT_DIR+x}}" ] || exit 9; dst=${{@: -1}}; mkdir -p "$dst"; (cd {self.clone_src} && tar cf - .) | (cd "$dst" && tar xf -); exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) cat "$dir/.head" ;;
  status) [ -n "${{T_DIRTY:-}}" ] && echo " M x"; exit 0 ;;
esac''')
        fake_bin(self.d, "squeue", f'echo "squeue $* SQUEUE_STATES=${{SQUEUE_STATES-unset}}" >> {log}; [ -n "${{T_QUEUED:-}}" ] && echo "1 ${{T_QSTATE:-RUNNING}} $T_QUEUED"; exit 0')
        fake_bin(self.d, "lfs", 'printf "%b\\n" "${T_LFS:-/pscratch 18980818016 21474836480 32212254720 - 8011188 10000000 11000000 -}"')
        fake_bin(self.d, "sbatch", f'echo "sbatch $*" >> {log}; case " $* " in *" -q xfer "*) case " $* " in *" -C cron "*) ;; *) echo "sbatch: error: No architecture specified, cannot estimate job costs." >&2; echo "sbatch: error: Batch job submission failed: Unspecified error" >&2; exit 1;; esac;; esac; [ -n "${{T_JOBID_DIR:-}}" ] && mkdir "$T_WK/job.jobid"; env | grep -E "^(SBATCH|SLURM)_" | sed "s/^/sbatch-env /" >> {log}; echo "${{T_ID:-101}}"; exit ${{T_SB_RC:-0}}')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = show ] && echo "JobId=${{T_RECID:-${{@: -1}}}} ${{T_REC:-JobName=enstape_stage QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser StdErr=$T_WK/logs/enstape_stage_$3.err StdOut=$T_WK/logs/enstape_stage_$3.out}}"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; exit ${{T_SC_RC:-0}}')
        fake_bin(self.d, "hostname", "echo login01")

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, mode, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", GIT_DIR="/nonexistent-inherited",
                 T_WK=str(self.top / "work"), **env)
        return subprocess.run(["bash", str(self.script), self.M, mode], capture_output=True, text=True, env=e,
                              timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def sbatch_line(self):
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 1)
        return sb[0]

    def test_submit(self):
        r = self.go("submit", PYTHONPATH="/opt/nersc/pymon")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit job=101", r.stdout)
        self.assertIn("PYTHONPATH removed at the login: [/opt/nersc/pymon]", r.stdout)
        need = int(re.search(r"^NEED_KIB_SUBMIT=(\d+)$", self.script.read_text(), re.M)[1])
        self.assertIn(f"headroom_kib={21474836480 - 18980818016} need_kib={need} files_headroom={10000000 - 8011188}",
                      r.stdout)
        sb = self.sbatch_line()
        wk = self.top / "work"
        spec = re.search(r'^TABLE="([^"]+)"$', self.script.read_text(), re.M)[1]
        ssha = sha((HERE / "stage_tape.py").read_bytes())
        self.assertEqual(sb, f"sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue -t 01:00:00 "
                             f"-J enstape_stage --chdir {wk} -o {wk}/logs/%x_%j.out -e {wk}/logs/%x_%j.err "
                             f"{wk}/sbatch_tapestage.sh {self.top} {self.M} submit {spec} {ssha} "
                             f"{sha((HERE / 'sbatch_tapestage.sh').read_bytes())}")
        self.assertEqual(stat.S_IMODE(self.top.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(wk.stat().st_mode), 0o700, "the login umask is 077")
        self.assertIn("squeue --me -h -t all ", self.calls())
        self.assertEqual((wk / "stage_tape.py").read_bytes(), (HERE / "stage_tape.py").read_bytes())
        self.assertEqual(stat.S_IMODE((wk / "stage_tape.py").stat().st_mode), 0o400)
        calls = self.calls()
        self.assertLess(calls.index("scontrol show job 101"), calls.index("scontrol release 101"))
        self.assertNotIn("scancel", calls)
        self.assertEqual((wk / "job.jobid").read_text(), "101\n")
        self.assertEqual((wk / "sbatch_tapestage.sh").read_bytes(), (HERE / "sbatch_tapestage.sh").read_bytes())
        self.assertEqual(stat.S_IMODE((wk / "sbatch_tapestage.sh").stat().st_mode), 0o500)
        self.assertIn("SUBMITTED", (wk / "logs/login.log").read_text())
        raw = [l for l in r.stdout.splitlines()                # the unfiltered record (the summary has no StdOut)
               if l.startswith("JobId=101 ") and " JobName=enstape_stage " in l and " StdOut=" in l]
        self.assertEqual(len(raw), 1, "one raw NERSC line naming the job and its name, for cov2d's --register")
        self.assertIn("scontrol show job -o 101", self.calls())
        self.assertLess(calls.index("scontrol release 101"), self.calls().index("scontrol show job -o 101"))
        self.assertFalse((self.top / "cstat").exists(), "the login stages nothing")

    def test_submit_central_passes_its_mode_and_need(self):
        r = self.go("submit-central")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        need = int(re.search(r"^NEED_KIB_CENTRAL=(\d+)$", self.script.read_text(), re.M)[1])
        self.assertIn(f" need_kib={need} ", r.stdout)
        self.assertIn(f" {self.M} submit-central ", self.sbatch_line())

    def test_refusals_before_any_write(self):
        for mode, env, msg in (
                ("smoke", {}, "STOP mode must be submit or submit-central"),
                ("submit", {"T_QUEUED": "enstape_stage"}, "an enstape_* job is not ended"),
                ("submit", {"T_QUEUED": "enstape_stage", "T_QSTATE": "SUSPENDED"}, "an enstape_* job is not ended"),
                ("submit", {"T_QUEUED": "enstape_stage", "T_QSTATE": "PENDING"}, "an enstape_* job is not ended"),
                ("submit", {"T_QUEUED": "enstape_stage", "T_QSTATE": "COMPLETED"}, None),
                ("submit", {"T_QUEUED": "enstape_retry COMPLETED"}, "an enstape_* job is not ended"),
                ("submit", {"T_LFS": "/pscratch 1*2* 21474836480 32212254720 - 1 10000000 11000000 -"},
                 "could not read the pscratch quota"),
                ("submit", {"T_LFS": "/pscratch 1 21474836480 32212254720 - 1*2 10000000 11000000 -"},
                 "could not read the pscratch quota"),
                ("submit", {"T_LFS": "/pscratch 21474000000 21474836480 32212254720 - 1 10000000 11000000 -"},
                 "pscratch headroom 836480 KiB is under"),
                ("submit", {"T_LFS": "/pscratch 1000 21474836480 32212254720 - 9999500 10000000 11000000 -"},
                 "pscratch file headroom 500 is under 1000"),
                ("submit", {"T_LFS": "/pscratch 18980818016* 21474836480 32212254720 - 1 10000000 11000000 -"}, None),
                ("submit", {"T_LFS": "garbled"}, "not exactly one /pscratch row"),
                ("submit", {"T_LFS": "/pscratch 10 0 0 - 1 10000000 11000000 -"}, "could not read the pscratch quota")):
            with self.subTest(env=env, mode=mode):
                r = self.go(mode, **env)
                if msg is None:                           # an over-quota '*' is read as a number, not a refusal
                    self.assertEqual(r.returncode, 0, r.stdout)
                    shutil.rmtree(self.top)
                    self.log.unlink()
                    continue
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
                self.assertFalse(self.top.exists())
        self.assertNotIn("sbatch", self.calls())
        self.log.unlink(missing_ok=True)
        self.top.mkdir()
        r = self.go("submit")
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"STOP {self.top} exists", r.stdout)
        self.assertNotIn("squeue", self.calls())                  # refused before the first cluster call
        self.assertNotIn("sbatch", self.calls())

    def test_the_need_is_checked_at_the_boundary(self):
        need = int(re.search(r"^NEED_KIB_SUBMIT=(\d+)$", self.script.read_text(), re.M)[1])
        r = self.go("submit", T_LFS=f"/pscratch {21474836480 - need + 1} 21474836480 0 - 1 10000000 0 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        r = self.go("submit", T_LFS=f"/pscratch {21474836480 - need} 21474836480 0 - 1 10000000 0 -")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_deploy_failures_stop_before_sbatch(self):
        r = self.go("submit", T_DIRTY="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP the wrapper is not clean at M", r.stdout)
        self.assertFalse(self.top.exists(), "D01: the login set its TOP aside")
        (self.clone_src / REL / "stage_tape.py").write_text("# another revision\n")
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP bound blobs differ", r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_a_job_record_that_is_not_the_request_is_cancelled(self):
        wk = self.top / "work"
        ok = (f"JobName=enstape_stage QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser "
              f"StdErr={wk}/logs/enstape_stage_101.err StdOut={wk}/logs/enstape_stage_101.out")
        for rec, msg, env in ((ok.replace("QOS=xfer", "QOS=regular"), "record lacks", {}),
                              (ok.replace("01:00:00", "12:00:00"), "record lacks", {}),
                              (ok.replace("JobName=enstape_stage", "JobName=other"), "record lacks", {}),
                              (ok.replace("PENDING", "RUNNING"), "record lacks", {}),
                              (ok.replace("Reason=JobHeldUser", "Reason=Priority"), "record lacks", {}),
                              (ok, "record lacks JobId=101", {"T_RECID": "999"}),
                              (ok + " JobId=101", "printed not exactly one record", {}),
                              (ok.replace("QOS=xfer", "QOS=regular") + " Comment=note QOS=xfer", "record lacks QOS=xfer", {}),
                              (ok.replace(f"StdOut={wk}/logs/", "StdOut=/elsewhere/"), "StdOut is not exactly one of", {}),
                              (ok.replace(f"StdErr={wk}/logs/", "StdErr=/elsewhere/"), "StdErr is not exactly one of", {}),
                              (ok.replace(f"StdOut={wk}/logs/", f"StdOut={wk}/logs/../"), "StdOut is not exactly one of", {}),
                              (ok.replace(f"StdOut={wk}/logs/enstape_stage_101.out", f"StdOut={wk}/logs/"),
                               "StdOut is not exactly one of", {}),
                              (ok + f" StdOut={wk}/logs/b.out", "StdOut is not exactly one of", {}),
                              (ok.replace("enstape_stage_101.out", "enstape_stage_101.out /../../outside.out"),
                               "StdOut is not exactly one of", {}),
                              (ok + "\n   /../../outside.out", "StdOut is not exactly one of", {}),
                              (ok + "\n\n  /../../outside.out  ", "StdOut is not exactly one of", {}),
                              (ok + " ArrayJobId=101 ArrayTaskId=0-3", "is an array job", {})):
            with self.subTest(rec=rec, env=env):
                self.log.unlink(missing_ok=True)
                r = self.go("submit", T_REC=rec, **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
                self.assertIn("scancel 101", self.calls())
                self.assertNotIn("scontrol release", self.calls())
                shutil.rmtree(self.top)

    def test_the_unexpanded_stdio_form_is_accepted(self):
        wk = self.top / "work"
        rec = (f"JobName=enstape_stage QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser "
               f"StdErr={wk}/logs/%x_%j.err StdOut={wk}/logs/%x_%j.out")
        r = self.go("submit", T_REC=rec)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("scontrol release 101", self.calls())
        shutil.rmtree(self.top)                                # the multi-line layout, StdOut on its own line
        rec = (f"JobName=enstape_stage QOS=xfer\n   TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser  \n"
               f"   StdErr={wk}/logs/enstape_stage_101.err\n   StdIn=/dev/null\n   StdOut={wk}/logs/enstape_stage_101.out  \n"
               f"   Power=")
        r = self.go("submit", T_REC=rec)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_sbatch_failures(self):
        r = self.go("submit", T_SB_RC="1", T_ID="102")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 102", self.calls())
        shutil.rmtree(self.top)
        r = self.go("submit", T_ID="102;perlmutter")
        self.assertEqual(r.returncode, 2)
        self.assertIn("a cluster-routed job", r.stdout)
        self.assertIn("scancel -M perlmutter 102", self.calls())
        self.assertNotIn("scontrol release", self.calls())
        self.assertEqual((self.top / "work/job.jobid").read_text(), "102;perlmutter\nscancel -M perlmutter 102 rc=0\n")
        shutil.rmtree(self.top)
        self.log.unlink()
        r = self.go("submit", T_JOBID_DIR="1")                  # the record cannot be written: cancelled, not released
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("could not record sbatch's output [101] in job.jobid", r.stdout)
        self.assertIn("scancel 101", self.calls())
        self.assertNotIn("scontrol", self.calls())
        shutil.rmtree(self.top)
        r = self.go("submit", T_JOBID_DIR="1", T_ID="103;perlmutter")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("scancel -M perlmutter 103", self.calls())
        shutil.rmtree(self.top)
        r = self.go("submit", T_ID="102;perlmutter", T_SC_RC="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel -M perlmutter 102 FAILED rc 1: the held job may remain", r.stdout)
        self.assertNotIn("scontrol release", self.calls())
        shutil.rmtree(self.top)
        r = self.go("submit", T_ID="garbage")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not a job id", r.stdout)
        self.assertEqual((self.top / "work/job.jobid").read_text(), "garbage\n")   # as printed, kept for the record

    def test_a_private_copy_that_is_not_the_bound_file_stops(self):
        for name, msg in (("stage_tape.py", "the stager copy is not the bound one"),
                          ("sbatch_tapestage.sh", "the job script copy is not the bound one")):
            with self.subTest(name=name):
                fake_bin(self.d, "cp", f'case "$2" in */{name}) echo other > "$2"; exit 0 ;; esac; exec /bin/cp "$@"')
                self.log.unlink(missing_ok=True)
                r = self.go("submit")
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
                self.assertNotIn("sbatch ", self.calls())
                self.assertFalse(self.top.exists(), "D01: the login set its TOP aside")
        (self.d / "bin/cp").unlink()

    def test_inherited_slurm_variables_are_cleared(self):
        r = self.go("submit", SBATCH_ERROR="/elsewhere/e.txt", SBATCH_ARRAY_INX="0-3", SLURM_CLUSTERS="other",
                    SQUEUE_STATES="RUNNING", SACCT_FORMAT="x", SCANCEL_STATE="x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("cleared: SBATCH_ARRAY_INX SBATCH_ERROR SLURM_CLUSTERS SQUEUE_STATES SACCT_FORMAT SCANCEL_STATE",
                      r.stdout)
        calls = self.calls()
        self.assertNotIn("sbatch-env ", calls)
        self.assertIn("SQUEUE_STATES=unset", calls)

    def test_the_quota_row_is_the_pscratch_row(self):
        good = "/pscratch 18980818016 21474836480 32212254720 - 8011188 10000000 11000000 -"
        r = self.go("submit", T_LFS=f"some diagnostic line\n{good}\nuid 112498 is using default block quota setting")
        self.assertEqual(r.returncode, 0, r.stdout)
        shutil.rmtree(self.top)
        for out in (f"{good}\n{good}", good.replace("/pscratch", "/global/cfs"), "/global/homes 1 2 3 - 1 2 3 -"):
            with self.subTest(out=out):
                r = self.go("submit", T_LFS=out)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("not exactly one /pscratch row", r.stdout)


class Job(unittest.TestCase):
    """sbatch_tapestage.sh: the deploy checks, then exactly one stager call with the package's arguments."""
    M = "e" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tapestage-job-")).resolve()
        self.top = self.d / "top"
        self.w = self.top / "work/deploy/wrapper"
        login = (HERE / "login_tapestage.sh").read_text()
        rows = sums_rows(login)
        for _, r in rows:
            (self.w / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.w / r)
        (self.w / ".git").mkdir()
        (self.w / ".head").write_text(self.M + "\n")
        self.spec = re.search(r'^TABLE="([^"]+)"$', login, re.M)[1]
        shutil.copy(HERE / "stage_tape.py", self.top / "work/stage_tape.py")
        self.ssha = sha((HERE / "stage_tape.py").read_bytes())
        src = (HERE / "sbatch_tapestage.sh").read_text()
        src = src.replace(f'[ "$TOP" = {TOP_REAL} ]', f'[ "$TOP" = {self.top} ]', 1)
        src = src.replace("PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PY={self.d}/bin/fakepy", 1)
        self.job = self.d / "job.sh"
        self.job.write_text(src)
        self.jsha = sha(src.encode())                     # the test's copy is what Slurm runs, and the bound blob
        (self.w / REL / "sbatch_tapestage.sh").write_text(src)
        rows = [(self.jsha if b.endswith("/sbatch_tapestage.sh") else a, b) for a, b in rows]
        (self.top / "work/bound.sha256").write_text("".join(f"{a}  {b}\n" for a, b in rows))
        self.log = self.d / "calls.log"
        fake_bin(self.d, "git", f'''dir=$2; shift 2
case "$1" in rev-parse) cat "$dir/.head" ;; status) [ -n "${{T_DIRTY:-}}" ] && echo " M x"; exit 0 ;; esac''')
        fake_bin(self.d, "hsi", "exit 0")
        fake_bin(self.d, "fakepy", f'[ -n "${{PYTHONPATH+x}}" ] && echo PYTHONPATH-SEEN >> {self.log}; echo "py $*" >> {self.log}; exit ${{T_PY_RC:-0}}')
        fake_bin(self.d, "hostname", "echo nid1")

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", PYTHONPATH="/opt/nersc/pymon", **env)
        args = args or (str(self.top), self.M, "submit", self.spec, self.ssha, self.jsha)
        return subprocess.run(["bash", str(self.job), *args], capture_output=True, text=True, env=e, timeout=60)

    def py_calls(self):
        return [l for l in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_runs_the_stager_once(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.py_calls(), [f"py -I -B -u {self.top}/work/stage_tape.py --table {self.w}/{self.spec} "
                                           f"--groups cstat,cresp --dest-top {self.top} --hsi {self.d}/bin/hsi"])
        self.assertIn("PYTHONPATH removed in the job: [/opt/nersc/pymon]", r.stdout)
        r = self.go(str(self.top), self.M, "submit-central", self.spec, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 0)
        self.assertIn("--groups cstat,cresp,central", self.py_calls()[-1])

    def test_the_stager_rc_is_the_job_rc(self):
        self.assertEqual(self.go(T_PY_RC="2").returncode, 2)

    def test_refusals(self):
        t, base = str(self.top), self.spec.rsplit(":", 1)[0]
        j = self.jsha
        cases = [((str(self.d / "other"), self.M, "submit", self.spec, self.ssha, j), "TOP is not this package's"),
                 ((t, "x" * 40, "submit", self.spec, self.ssha, j), "M is not 40 hex"),
                 ((t, self.M, "smoke", self.spec, self.ssha, j), "mode must be"),
                 ((t, self.M, "submit", "other/stage.json:" + "0" * 64, self.ssha, j), "is not"),
                 ((t, self.M, "submit", base + ":x:" + self.spec.rsplit(":", 1)[1], self.ssha, j), "is not"),
                 ((t, self.M, "submit", base + ":" + "0" * 64, self.ssha, j), "is not exactly the stager"),
                 ((t, self.M, "submit", self.spec, "0" * 64, j), "is not exactly the stager"),
                 ((t, self.M, "submit", self.spec, "short", j), "not 64 hex"),
                 ((t, self.M, "submit", self.spec, self.ssha, "short"), "not 64 hex"),
                 ((t, self.M, "submit", self.spec, self.ssha, "0" * 64), f"this script is {j}, not " + "0" * 64),
                 ((t, self.M, "submit", self.spec, self.ssha), "usage")]
        for args, msg in cases:
            with self.subTest(args=args[2:]):
                r = self.go(*args)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
        r = self.go(T_DIRTY="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not clean at M", r.stdout)
        (self.w / REL / "stage_tape.py").write_text("# changed\n")
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("bound blobs differ", r.stdout)
        self.assertEqual(self.py_calls(), [])

    def test_the_bound_rows_and_the_stager_copy_are_exact(self):
        b = self.top / "work/bound.sha256"
        rows = b.read_text().splitlines(True)
        swapped = rows[1].replace(self.jsha, sha((HERE / "sbatch_tapestage.sh").read_bytes()))
        for text, msg in (("".join(rows[1:]), "is not exactly"), ("".join(rows) + rows[0], "is not exactly"),
                          (rows[0] + "\n" + rows[2], "is not exactly"),
                          (rows[0] + swapped + rows[2], "is not exactly")):
            with self.subTest(msg=msg, n=len(text)):
                b.write_text(text)
                r = self.go()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
        b.write_text("".join(rows))
        (self.top / "work/stage_tape.py").write_text("# another stager\n")
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("the stager copy is ", r.stdout)
        self.assertEqual(self.py_calls(), [])

    def test_a_linked_bound_file_refuses(self):
        b = self.top / "work/bound.sha256"
        b.rename(self.d / "b")
        os.symlink(self.d / "b", b)
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("is a link", r.stdout)


class Launcher(unittest.TestCase):
    M = "d" * 40

    def setUp(self):
        self.d = Path(fts.mkdtemp("tapestage-conn-")).resolve()
        self.addCleanup(remove_conn_dir, self.d)    # before anything that can raise: a failed setUp skips tearDown, and 1097
        fts.fleet_checkout(self.d)       # empty tapestage-conn-* dirs were left in /run/user (12-14..16)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_tapestage.sh", "fetch_tapestage.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_tapestage.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""', GIT=f"{self.d}/bin/git",
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        src = src[:b0] + blk + src[b1:]
        (self.pkg / "connect_tapestage.sh").write_text(src)
        self.sha = sha(src.encode())
        (self.d / "priv").mkdir(mode=0o700)
        shutil.copytree(HERE / "tables", self.d / "repo" / REL / "tables")
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from '${T_POWER:-AC Power}'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT_S:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT_S:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit 0')
        fake_bin(self.d, "git", f'''[ "$1" = -C ] && shift 2
case "$1 $2" in
  "cat-file -t") [ "$3" = {self.M} ] && echo commit || exit 128 ;;
  "cat-file blob") [ "${{3%%:*}}" = "{self.M}" ] || exit 128; f={REPO}/${{3#*:}}; [ -f "$f" ] || exit 128
                   if [ "${{3#*:}}" = "${{T_CHANGED:-}}" ]; then echo changed; else cat "$f"; fi ;;
  *) exit 2 ;;
esac''')

    def tearDown(self):                          # the setUp-registered cleanup removes self.d
        pass

    def go(self, *args, sha_=None, token="ACK-COV2D-T1", **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_tapestage.sh"), sha_ or self.sha, token, *args],
                              capture_output=True, text=True, env=e, timeout=120)

    def test_modes_pins_and_blinding(self):
        for mode in ("submit", "submit-central"):
            r = self.go(mode, self.M, "--check-only")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("blinding: 1 bound table files", r.stdout)
            self.assertIn("pins: the 3 bound files are their blobs at M", r.stdout)
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("pins:", r.stdout)
        r = self.go("submit", self.M, T_CHANGED=f"{REL}/stage_tape.py")
        self.assertEqual(r.returncode, 7, r.stdout)
        r = self.go("submit", "f" * 40, "--check-only")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_usage_and_gates(self):
        for args, rc in ((("smoke", self.M), 2), (("submit",), 2), (("submit", "abc"), 2), (("fetch", "submit"), 2),
                         (("submit", self.M, "--other"), 2)):
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, rc)
        self.assertEqual(self.go("submit", self.M, sha_="0" * 64).returncode, 3)
        self.assertEqual(self.go("submit", self.M, token="ACK-COV2D-OTHER").returncode, 3)
        self.assertEqual(self.go("submit", self.M, token="nope").returncode, 2)
        self.assertEqual(self.go("submit", self.M, T_CERT_S="100").returncode, 4)
        # between the step's margin (WALL+300) and the gate's (WALL+900): only the gate refuses
        self.assertEqual(self.go("submit", self.M, "--check-only", T_CERT_S="2300").returncode, 4)
        self.assertEqual(self.go("submit", self.M, "--check-only", T_CERT_S="2800").returncode, 0)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_login_and_the_fetch(self):
        r = self.go("submit", self.M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} submit", (self.d / "ssh.log").read_text())
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_tapestage.sh").read_bytes())
        r = self.go("submit-central", self.M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} submit-central", (self.d / "ssh.log").read_text().splitlines()[-1])
        r = self.go("fetch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith("bash -s fetch"))
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "fetch_tapestage.sh").read_bytes())
        outs = sorted((self.d / "out").iterdir())
        self.assertEqual(len(outs), 3)
        self.assertEqual(sorted(p.name for p in outs[0].iterdir()),
                         sorted(["s.out", "s.err", "s-rc.txt", "script-sha256.txt", "launcher-sha256.txt",
                                 "remote-commands.txt", "window.txt", "utc.txt"]))

    def test_a_changed_or_tape_naming_table_refuses(self):
        p = self.d / "repo" / REL / "tables/stage.json"
        p.write_text(p.read_text() + " ")
        r = self.go("submit", self.M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn(", not the bound ", r.stdout)
        # re-pin the table in the login copy and the login in the connect copy: only the tape scan can refuse now
        rel = f"{REL}/tables/stage.json"
        p.write_text((HERE / "tables/stage.json").read_text().replace('"pin": "', '"pin": "/x/.tape/y ', 1))
        login = self.pkg / "login_tapestage.sh"
        text = login.read_text()
        old = sha((HERE / "tables/stage.json").read_bytes())
        self.assertEqual(text.count(f"{old}  {rel}\n"), 1)
        lold = sha(login.read_bytes())
        login.write_text(text.replace(f"{old}  {rel}\n", f"{sha(p.read_bytes())}  {rel}\n"))
        c = (self.pkg / "connect_tapestage.sh").read_text()
        self.assertEqual(c.count(lold), 1)
        c = c.replace(lold, sha(login.read_bytes()))
        (self.pkg / "connect_tapestage.sh").write_text(c)
        r = self.go("submit", self.M, "--check-only", sha_=sha(c.encode()))
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("tables/stage.json names a .tape path", r.stdout)


FIND_PY = r'''import os, stat, sys
# GNU find, for exactly: find TOP -path PRUNE -prune -o (! -type d | -type d) -printf FMT
a = sys.argv[1:]
top, prune = a[0], a[2]
assert a[1] == "-path" and a[3:5] == ["-prune", "-o"], a
dirs = a[5:7] == ["-type", "d"]
assert dirs or a[5:8] == ["!", "-type", "d"], a
fmt = a[-1]
for root, ds, fs in os.walk(top):
    ds[:] = sorted(d for d in ds if os.path.join(root, d) != prune)
    for n in (ds if dirs else fs):
        p = os.path.join(root, n)
        st = os.lstat(p)
        line = fmt.replace("%M", stat.filemode(st.st_mode)).replace("%s", str(st.st_size)).replace("%P", os.path.relpath(p, top))
        sys.stdout.write(line.replace("\\t", "\t").replace("\\n", "\n"))
'''


class Fetch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tapestage-fetch-")).resolve()
        self.addCleanup(os.umask, os.umask(0o022))     # the laptop's umask: the listing pins -rw-r--r-- (the fleet's is 0002)
        self.top = self.d / "top"
        (self.top / "work/logs").mkdir(parents=True)
        (self.top / "work/deploy/wrapper").mkdir(parents=True)
        (self.top / "work/deploy/wrapper/secret.npz").write_text("deploy")
        (self.top / "work/job.jobid").write_text("101\n")
        (self.top / "work/logs/enstape_stage_101.out").write_text("PASS staged\n")
        (self.top / "cstat").mkdir()
        (self.top / "cstat/data_b21_j121.npz").write_bytes(b"\x93NUMPY data")
        (self.top / "RECEIPT.json").write_text('{"verdict": "PASS"}\n')
        (self.top / "SHA256SUMS").write_text("x  cstat/data_b21_j121.npz\n")
        src = (HERE / "fetch_tapestage.sh").read_text().replace(f"TOP={TOP_REAL}\n", f"TOP={self.top}\n", 1)
        self.script = self.d / "fetch.sh"
        self.script.write_text(src)
        fake_bin(self.d, "sacct", 'echo "sacct $*"')
        fake_bin(self.d, "hostname", "echo login01")
        if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
            # macOS has BSD stat and find: stand-ins for exactly the GNU calls the fetch makes (the login has GNU)
            fake_bin(self.d, "stat", f'[ "$1 $2" = "-c %s" ] || exit 9; exec {sys.executable} -c "import os,sys; print(os.stat(sys.argv[1]).st_size)" "$3"')
            (self.d / "bin/find.py").write_text(FIND_PY)
            fake_bin(self.d, "find", f'exec {sys.executable} {self.d}/bin/find.py "$@"')

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_prints_records_and_a_manifest_but_no_npz(self):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])
        r = subprocess.run(["bash", str(self.script), "fetch"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 101 ", r.stdout)
        self.assertIn("== FILE RECEIPT.json sha256=", r.stdout)
        self.assertIn("== FILE work/logs/enstape_stage_101.out", r.stdout)
        self.assertNotIn("NUMPY", r.stdout)
        self.assertNotIn("secret.npz", r.stdout)
        self.assertIn(sha(b"\x93NUMPY data") + "\tcstat/data_b21_j121.npz", r.stdout)
        self.assertRegex(r.stdout, r"(?m)^-rw-r--r--\t\d+\t[0-9a-f]{64}\tRECEIPT.json$")

    def test_usage(self):
        r = subprocess.run(["bash", str(self.script), "fetch", "x"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)




class LoginD01(unittest.TestCase):
    """D01 (the director, 2026-12-13; found in stage0fetch, cloned from this login): a STOP after the login made TOP
    and before sbatch printed anything sets that TOP aside (renamed, never deleted); once sbatch printed anything, TOP
    stays."""
    M = Login.M
    setUp, tearDown, go, calls = Login.setUp, Login.tearDown, Login.go, Login.calls

    def asides(self):
        return sorted(p for p in self.top.parent.iterdir() if p.name.startswith(self.top.name + ".stopped-"))

    def test_a_failed_sbatch_that_printed_nothing_sets_top_aside_and_the_retry_passes(self):
        sb = (self.d / "bin/sbatch").read_text()
        self.assertEqual(sb.count('echo "${T_ID:-101}"'), 1)
        (self.d / "bin/sbatch").write_text(sb.replace('echo "${T_ID:-101}"', 'printf %s "${T_ID-101}"', 1))
        r = self.go("submit", T_ID="", T_SB_RC="1")              # rc 1 and nothing on stdout, as a refused submit
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 1, printed []", r.stdout)
        self.assertFalse(self.top.exists() or self.top.is_symlink())
        a = self.asides()
        self.assertEqual(len(a), 1)
        self.assertRegex(a[0].name, r"\.stopped-\d{8}T\d{6}Z-\d+$")
        self.assertIn(f"TOP set aside (no job id): {self.top} -> {a[0]}", r.stdout)
        self.assertIn("STOP sbatch rc 1", (a[0] / "work/logs/login.log").read_text())   # the evidence is kept
        self.assertNotIn("scancel", self.calls())
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)          # the retry is not blocked
        self.assertEqual(self.asides(), a)

    def silent_sbatch(self, after_sbatch):   # sbatch rc 1 with nothing on stdout; squeue runs `after_sbatch` once it ran
        sb = (self.d / "bin/sbatch").read_text()
        self.assertEqual(sb.count('echo "${T_ID:-101}"'), 1)
        (self.d / "bin/sbatch").write_text(sb.replace('echo "${T_ID:-101}"', 'printf %s "${T_ID-101}"', 1))
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; grep -q "^sbatch " {self.log} || exit 0; {after_sbatch}')
        return self.go("submit", T_ID="", T_SB_RC="1")

    def test_a_silent_sbatch_failure_with_a_held_job_by_name_keeps_top(self):
        # the director (2026-12-13, on stage0fetch's D01): sbatch exits non-zero, prints nothing, yet a held job exists
        r = self.silent_sbatch('echo "102 PENDING enstape_stage"; exit 0')
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 1, printed []", r.stdout)
        self.assertIn("TOP NOT set aside: sbatch ran and printed nothing, and squeue shows: 102 PENDING enstape_stage",
                      r.stdout)
        self.assertTrue(self.top.is_dir() and not self.top.is_symlink())
        self.assertEqual(self.asides(), [])
        self.assertNotIn("scancel", self.calls())
        self.assertEqual(len([l for l in self.calls().splitlines() if l.startswith("squeue ")]), 2)

    def test_a_silent_sbatch_failure_with_a_failed_squeue_keeps_top(self):
        r = self.silent_sbatch("exit 1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("TOP NOT set aside: sbatch ran and printed nothing, and squeue failed", r.stdout)
        self.assertTrue(self.top.is_dir())
        self.assertEqual(self.asides(), [])

    def test_a_silent_sbatch_failure_whose_named_job_ended_or_is_another_sets_top_aside(self):
        for row in ("102 CANCELLED enstape_stage", "103 PENDING other_job"):
            with self.subTest(row=row):
                self.setUp()
                r = self.silent_sbatch(f'echo "{row}"; exit 0')
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("TOP set aside (no job id)", r.stdout)
                self.assertFalse(self.top.exists())
                self.assertEqual(len(self.asides()), 1)
                self.tearDown()
        self.setUp()

    def test_a_stop_before_sbatch_sets_top_aside(self):
        r = self.go("submit", T_DIRTY="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse(self.top.exists())
        self.assertEqual(len(self.asides()), 1)

    def test_once_sbatch_printed_anything_top_stays(self):
        for env, msg in (({"T_SB_RC": "1"}, "sbatch rc 1, printed [101]"),
                         ({"T_ID": "garbled"}, "not a job id"),
                         ({"T_ID": "101;perlmutter"}, "a cluster-routed job")):
            with self.subTest(msg=msg):
                self.setUp()
                r = self.go("submit", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(msg, r.stdout)
                self.assertTrue(self.top.is_dir())
                self.assertEqual(self.asides(), [])
                self.assertNotIn("set aside", r.stdout)
                self.tearDown()
        self.setUp()

    def test_a_stop_before_top_was_made_touches_no_top(self):
        r = self.go("submit", T_LFS="/pscratch 21474000000 21474836480 32212254720 - 1 10000000 11000000 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertNotIn("set aside", r.stdout)
        self.assertEqual(self.asides(), [])

    def test_a_top_replaced_after_it_was_made_is_not_set_aside(self):
        g = (self.d / "bin/git").read_text()
        old = '  status) [ -n "${T_DIRTY:-}" ] && echo " M x"; exit 0 ;;'
        self.assertEqual(g.count(old), 1)
        (self.d / "bin/git").write_text(g.replace(
            old, f'  status) mv {self.top} {self.top}.moved && mkdir {self.top} && echo replacement > {self.top}/mark; '
                 'echo " M x"; exit 0 ;;', 1))
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("TOP NOT set aside", r.stdout)
        self.assertEqual((self.top / "mark").read_text(), "replacement\n")
        self.assertEqual(self.asides(), [])


class ModuleFixtures(unittest.TestCase):
    def test_each_module_fixture_is_defined_once(self):
        import ast
        body = ast.parse(Path(__file__).read_text()).body
        for name in ("setUpModule", "tearDownModule"):
            n = sum(1 for x in body if isinstance(x, ast.FunctionDef) and x.name == name)
            self.assertEqual(n, 1, f"{name} is defined {n} times: a later definition silently replaces an earlier one")


class MainBlockIsLast(unittest.TestCase):
    """A TestCase defined after the __main__ block never runs when this file is executed directly, as the mutant runner
    does (mutants_tapestage.py): LoginD01's 8 tests sat after it and no D0 mutant met them (fs4, 2026-12-14)."""

    def test_the_main_block_is_the_files_last_statement(self):
        import ast
        body = ast.parse(Path(__file__).read_text()).body
        mains = [n for n in body if isinstance(n, ast.If) and "__name__" in ast.unparse(n.test)]
        self.assertEqual(len(mains), 1, "exactly one __main__ block")
        self.assertIs(body[-1], mains[0], "the __main__ block must be the file's last statement")


class RunnerVerdicts(unittest.TestCase):
    """KI-125 (the director, 2026-12-16): only a failing suite KILLS a mutant. A generator refusal and a suite timeout
    are BAD, for a mutant and for the baseline. Planted: run_case with the tree build and both subprocesses faked."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("mutants_tapestage_under_test", HERE / "mutants_tapestage.py")
        cls.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.m)

    def case(self, fname, gen_rc=0, gen_err="", suite="ok"):
        m = self.m

        def build(root):
            (root / m.REL).mkdir(parents=True)
            (root / m.REL / "x.py").write_text("A\n")

        def run(argv, **kw):
            if str(argv[-1]).endswith(m.G):
                return subprocess.CompletedProcess(argv, gen_rc, "", gen_err)
            if suite == "timeout":
                raise subprocess.TimeoutExpired(argv, 900)
            if suite == "fail":
                return subprocess.CompletedProcess(argv, 1, "", "FAIL: test_x (T.test_x)\nRan 1 test\n\nFAILED (failures=1)\n")
            if suite == "crash":      # KI-174: the suite dies before unittest reports (an import error, say)
                return subprocess.CompletedProcess(argv, 1, "", "Traceback (most recent call last):\nImportError: boom\n")
            if suite == "cut":        # KI-174: a FAIL line, then the run dies before unittest's FAILED summary
                return subprocess.CompletedProcess(argv, -9, "", "FAIL: test_x (T.test_x)\nKilled\n")
            if suite == "silent":     # KI-174: rc != 0 with no output at all
                return subprocess.CompletedProcess(argv, 1, "", "")
            return subprocess.CompletedProcess(argv, 0, "", "Ran 1 test in 0.1s\n\nOK\n")

        with tempfile.TemporaryDirectory() as tb, unittest.mock.patch.object(m, "build_tree", build), \
                unittest.mock.patch.object(m.subprocess, "run", run):
            return m.run_case("T", fname, "A" if fname else None, "B" if fname else None, Path(tb))

    def test_a_generator_refusal_is_bad_not_killed(self):
        v, why = self.case("x.py", gen_rc=1, gen_err="Traceback\nSystemExit: make_tapestage: it refused\n")
        self.assertEqual((v, why), ("BAD", "the generator refused: SystemExit: make_tapestage: it refused"))

    def test_a_baseline_generator_refusal_is_bad(self):
        self.assertEqual(self.case(None, gen_rc=1, gen_err="boom\n"), ("BAD", "baseline: the generator refused: boom"))

    def test_a_suite_timeout_is_bad_not_killed(self):
        self.assertEqual(self.case("x.py", suite="timeout"), ("BAD", "TIMEOUT: the suite did not end in 900 s"))

    def test_a_baseline_timeout_is_bad(self):
        self.assertEqual(self.case(None, suite="timeout"), ("BAD", "TIMEOUT: the suite did not end in 900 s (baseline)"))

    def test_only_a_failing_suite_kills_and_a_passing_one_survives(self):
        self.assertEqual(self.case("x.py", suite="fail"), ("KILLED", "FAIL: test_x (T.test_x)"))
        self.assertEqual(self.case("x.py", suite="ok"), ("SURVIVED", ""))

    def test_a_harness_crash_is_bad_not_killed(self):
        """KI-174 (the director, 2026-12-20): rc != 0 with no FAIL:/ERROR: line is BAD, never KILLED."""
        self.assertEqual(self.case("x.py", suite="crash"),
                         ("BAD", "the suite failed without unittest's FAIL/ERROR report: ImportError: boom"))

    def test_a_fail_line_without_the_failed_summary_is_bad(self):
        """KI-174: a FAIL: line alone, cut off before unittest's FAILED (failures=...) summary, is BAD."""
        self.assertEqual(self.case("x.py", suite="cut"),
                         ("BAD", "the suite failed without unittest's FAIL/ERROR report: Killed"))

    def test_a_silent_nonzero_suite_is_bad(self):
        """KI-174: rc != 0 and no output is BAD (the old code indexed an empty list and raised)."""
        self.assertEqual(self.case("x.py", suite="silent"),
                         ("BAD", "the suite failed without unittest's FAIL/ERROR report: (no output)"))

    def test_a_baseline_harness_crash_is_bad(self):
        """KI-174: the same for the baseline: not SURVIVED, so main() stops at BASELINE FAIL."""
        self.assertEqual(self.case(None, suite="crash"),
                         ("BAD", "the suite failed without unittest's FAIL/ERROR report: ImportError: boom"))


class RetiredNamedGuard(unittest.TestCase):
    """KI-125 (b): each RETIRED_NAMED_GUARD mutant, planted in memory into the generator, refuses with exactly its
    named message; unmutated, the same call stages the 33 MP-1 S1 rows."""

    def test_each_retired_mutant_refuses_with_its_named_message(self):
        spec = importlib.util.spec_from_file_location("mutants_tapestage_under_test", HERE / "mutants_tapestage.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual([r[0] for r in m.RETIRED_NAMED_GUARD], ["G01 W2b is staged"])   # any other: a ruling first
        self.assertNotIn("G01 W2b is staged", [x[0] for x in m.MUTANTS])
        src = (HERE / "make_tapestage.py").read_text()
        for name, fname, old, new, refusal in m.RETIRED_NAMED_GUARD:
            with self.subTest(name):
                self.assertEqual(fname, "make_tapestage.py")
                self.assertEqual(src.count(old), 1)
                for text, mutated in ((src, False), (src.replace(old, new), True)):
                    ns = {"__name__": "make_tapestage_planted", "__file__": str(HERE / "make_tapestage.py")}
                    exec(compile(text, str(HERE / "make_tapestage.py"), "exec"), ns)
                    if mutated:
                        with self.assertRaises(SystemExit) as cm:
                            ns["cresp_group"]()
                        self.assertEqual(str(cm.exception), refusal)
                    else:
                        self.assertEqual(len(ns["cresp_group"]()["members"]), 33)


if __name__ == "__main__":
    unittest.main(verbosity=1)
