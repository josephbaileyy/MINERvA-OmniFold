"""Tests of the stage0fetch package (cloned from tapestage-20261212's): the stager on a synthetic tar and synthetic
pscratch files, the generator on the committed records, the login, job and connect scripts with faked cluster tools,
and the fetch's send and receive steps.

    python3 -I -B test_tapestage.py
"""
import contextlib
import errno
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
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


import make_tapestage as mk  # noqa: E402
import stage_tape as st  # noqa: E402

TOP_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212"
LOCK_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch-submit.lock"
LOCK_PARENTS_REAL = 'LOCK_PARENTS="/pscratch/sd/j/josephrb"'
EPOCH_NOW = int(time.time())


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


# The login starts with HUP, INT, QUIT and TERM at their defaults, as under ssh. A VM campaign runs under
# `nohup setsid ... &`, so it inherits HUP, INT and QUIT IGNORED, and a shell cannot trap a signal ignored on entry
# (the s0f2-mut-6 and s0f2-mut-7 baselines). A small exec trampoline resets them: a default disposition survives exec.
# (Not a child-side hook in subprocess: the repo's guarded-run census refuses that outside its reviewed list.)
DEFAULT_SIGNALS = [sys.executable, "-I", "-c",
                   "import os, signal, sys\n"
                   "for s in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM):\n"
                   "    signal.signal(s, signal.SIG_DFL)\n"
                   "os.execvp(sys.argv[1], sys.argv[1:])\n"]


_UMASK0 = None


def setUpModule():          # the fixtures model the laptop's own dirs, made under its umask 022; the fleet's is 0002,
    global _UMASK0, _TMP    # which made them group-writable, so the launcher's ownership gates refused them (and the
    _UMASK0 = os.umask(0o022)  # result depended on which earlier in-process test had left umask 077 behind)
    # The director (2026-12-14): the suite left ~41 stage0fetch-recv-* dirs in TMPDIR per run (a test that calls
    # self.setUp() again replaced self.d, and tearDown removed only the last one). Every in-process temp dir now goes
    # under one private dir per run, and tearDownModule fails the run if anything is left in it. (fs4: this file had
    # two setUpModule/tearDownModule pairs after a merge, and the later one silently replaced the earlier;
    # ModuleFixtures below now refuses a second definition.)
    _TMP = tempfile.mkdtemp(prefix="s0f-suite-")
    tempfile.tempdir = _TMP


def tearDownModule():
    os.umask(_UMASK0)
    tempfile.tempdir = None
    left = sorted(os.listdir(_TMP))
    if left:
        raise AssertionError(f"the suite left {len(left)} temp entries in {_TMP}: {left[:5]}")
    os.rmdir(_TMP)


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
    Each setUp registers it for its own self.d, so a test that calls self.setUp() again leaves nothing behind."""
    if not os.path.lexists(d):
        return
    unlock(d)
    for root, _, fs in os.walk(d):
        for f in fs:
            if not os.path.islink(os.path.join(root, f)):
                os.chmod(os.path.join(root, f), 0o644)
    shutil.rmtree(d)


class Stager(unittest.TestCase):
    """stage_tape.py on a synthetic Stage 0 tar served by a fake hsi (s0) and synthetic pscratch files (a3)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-")).resolve()
        self.top = self.d / "top"
        self.top.mkdir()
        self.hpss = self.d / "hpss"
        self.log = self.d / "hsi.log"
        self.a3dir = self.d / "a3src"
        fake_bin(self.d, "hsi", f'''echo "hsi $*" >> {self.log}
[ "$1" = -q ] || exit 7
case "$2" in "get - : "/*) p=${{2#get - : }} ;; *) exit 8 ;; esac
cat "{self.hpss}$p" || exit 9
[ -n "${{T_HSI_EXTRA:-}}" ] && printf extra
exit ${{T_HSI_RC:-0}}''')
        # the subprocess runs a copy whose only change is A3_DIR; in-process runs patch the module's constant
        src = (HERE / "stage_tape.py").read_text()
        line = f'A3_DIR = "{mk.A3_DIR}"'
        self.assertEqual(src.count(line), 1)
        self.stager = self.d / "stage_tape.py"
        root = f'A3_ROOT = "{st.A3_ROOT}"'
        self.assertEqual(src.count(root), 1)
        rreal = re.findall(r"^A3_ROOT_REAL = .*$", src, re.M)
        self.assertEqual(len(rreal), 1)
        self.stager.write_text(src.replace(line, f'A3_DIR = "{self.a3dir}/"').replace(root, f'A3_ROOT = "{self.d}/"')
                               .replace(rreal[0], f'A3_ROOT_REAL = ("{self.d}",)'))
        for k, v in (("A3_DIR", f"{self.a3dir}/"), ("A3_ROOT", f"{self.d}/"), ("A3_ROOT_REAL", (str(self.d),))):
            patcher = unittest.mock.patch.object(st, k, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.s0 = {"pscratch/s/data_b1_j101.npz": os.urandom(3001), "pscratch/s/data_b-_j-.npz": os.urandom(2500),
                   "pscratch/nd/of_inputs_5d.npz": os.urandom(70000)}
        self.unlisted = {"pscratch/s/other.npz": os.urandom(900)}
        self.extra = [("pscratch/s/dup.npz", tarfile.LNKTYPE, "pscratch/s/other.npz")]   # an unlisted hard link
        self.a3 = {"data_R_upcast.npz": os.urandom(1500), "boot/boot_b1.npz": os.urandom(1100),
                   "boot/boot_b2.npz": os.urandom(1200)}
        for rel, data in self.a3.items():
            (self.a3dir / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.a3dir / rel).write_bytes(data)
        self.build()

    def build(self, mutate=None):
        tar = self.hpss / "home/s0.tar"
        tar.parent.mkdir(parents=True, exist_ok=True)
        raw = make_tar(tar, {**self.s0, **self.unlisted}, self.extra)
        self.tar = raw
        s0 = {"source": {"hpss": "/home/s0.tar", "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(),
                         "sha256": sha(raw), "pscratch_copy": None},
              "members": [{"member": n, "dest": f"s0/{n.split('/')[-1]}", "sha256": sha(b), "bytes": len(b),
                           "pin": f"inv:{i}"} for i, (n, b) in enumerate(self.s0.items(), 1)]}
        a3 = {"source": {"kind": "pscratch-files"},
              "members": [{"member": f"{self.a3dir}/{rel}", "dest": f"a3/{rel}", "sha256": sha(b), "bytes": len(b),
                           "pin": "a3:inputs"} for rel, b in self.a3.items()]}
        self.table = {"schema": "stage0fetch/1", "dest_top": str(self.top), "quota_factor": 1.5,
                      "groups": {"s0": s0, "a3": a3}}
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

    def run_stage(self, groups="s0,a3", spec=None, top=None, **env):
        e = dict(os.environ, **env)
        e.pop("PYTHONPATH", None)
        return subprocess.run([sys.executable, "-I", "-B", str(self.stager), "--table", spec or self.spec,
                               "--groups", groups, "--dest-top", str(top or self.top), "--hsi",
                               str(self.d / "bin/hsi")], capture_output=True, text=True, env=e, timeout=120)

    def argv(self):
        return ["--table", self.spec, "--groups", "s0,a3", "--dest-top", str(self.top), "--hsi",
                str(self.d / "bin/hsi")]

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
        self.assertEqual(stat.S_IMODE((self.top / "a3/boot").stat().st_mode), 0o555)
        self.assertFalse(any("other" in p or "dup" in p for p in self.staged()), "unlisted members are never written")
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PASS", len(want), 0))
        src = rec["groups"]["s0"]["source"]
        self.assertEqual((src["kind"], src["bytes"], src["hsi_rc"], src["links_skipped"]), ("hsi", len(self.tar), 0, 1))
        self.assertEqual(rec["groups"]["a3"]["unstaged"], [])
        sums = (self.top / "SHA256SUMS").read_text().splitlines()
        ms = sorted((m for g in self.table["groups"].values() for m in g["members"]), key=lambda m: m["dest"])
        self.assertEqual(sums, [f"{m['sha256']}  {m['dest']}" for m in ms])
        self.assertEqual(stat.S_IMODE((self.top / "RECEIPT.json").stat().st_mode), 0o444)
        self.assertEqual(self.log.read_text().splitlines(), ["hsi -q get - : /home/s0.tar"])
        self.assertIn("PASS staged 6 files", r.stdout)
        for rel, data in self.a3.items():
            self.assertEqual((self.a3dir / rel).read_bytes(), data, "the a3 sources are only read")

    def test_groups_argument(self):
        for g in ("s0", "a3", "s0,a3,a3", "s0,cstat", "cstat,cresp", ""):
            r = self.run_stage(groups=g)
            self.assertEqual(r.returncode, 2, g)
            self.assertIn("--groups", r.stderr)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.run_stage(groups="a3,s0").returncode, 0)

    def test_a_missing_a3_file_is_unstaged_and_the_rest_proceeds(self):
        (self.a3dir / "boot/boot_b1.npz").unlink()
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"], rec["files"]), ("PARTIAL", 1, 5))
        u = rec["groups"]["a3"]["unstaged"]
        self.assertEqual([(x["dest"], x["reason"]) for x in u], [("a3/boot/boot_b1.npz", "MISSING: not on pscratch")])
        self.assertNotIn("a3/boot/boot_b1.npz", self.staged())
        self.assertIn("a3/boot/boot_b2.npz", self.staged())
        self.assertIn("s0/of_inputs_5d.npz", self.staged())
        self.assertNotIn("a3/boot/boot_b1.npz", (self.top / "SHA256SUMS").read_text())
        self.assertIn("PARTIAL staged 5 files", r.stdout)
        self.assertIn("a3 unstaged 1", r.stdout)

    def test_a3_files_of_another_size_or_sha256_or_a_link_are_unstaged(self):
        (self.a3dir / "data_R_upcast.npz").write_bytes(os.urandom(1499))              # another size
        b1 = bytearray(self.a3["boot/boot_b1.npz"])
        b1[0] ^= 1
        (self.a3dir / "boot/boot_b1.npz").write_bytes(bytes(b1))                     # same size, another sha256
        (self.d / "elsewhere.npz").write_bytes(self.a3["boot/boot_b2.npz"])
        (self.a3dir / "boot/boot_b2.npz").unlink()
        os.symlink(self.d / "elsewhere.npz", self.a3dir / "boot/boot_b2.npz")          # a link: never followed
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 3))
        why = {x["dest"]: x["reason"] for x in rec["groups"]["a3"]["unstaged"]}
        self.assertTrue(why["a3/data_R_upcast.npz"].startswith("BAD: not a regular file of 1500 bytes"))
        self.assertTrue(why["a3/boot/boot_b1.npz"].startswith("BAD: hashes to"))
        self.assertTrue(why["a3/boot/boot_b2.npz"].startswith("BAD: a link on its path below"), why)
        self.assertIn("a3/boot/boot_b1.npz.REFUSED", self.staged(), "a copy of the wrong bytes is set aside")
        self.assertEqual([p for p in self.staged() if p.startswith("a3/") and p.endswith(".npz")], [])
        self.assertEqual(len([p for p in self.staged() if p.startswith("s0/")]), 3)

    def test_an_a3_read_error_is_unstaged_and_the_rest_proceeds(self):
        real = st.open_a3
        class EIO:                                          # opens at the pinned size, then fails while read
            def __init__(self, f):
                self.f = f
            def fileno(self):
                return self.f.fileno()
            def read(self, n=-1):
                raise OSError(errno.EIO, "Input/output error")
            def __enter__(self):
                return self
            def __exit__(self, *a):
                self.f.close()
        def failing(path):
            f = real(path)
            return EIO(f) if str(path).endswith("a3src/boot/boot_b1.npz") else f
        with unittest.mock.patch.object(st, "open_a3", failing):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 1))
        u = rec["groups"]["a3"]["unstaged"][0]
        self.assertEqual(u["dest"], "a3/boot/boot_b1.npz")
        self.assertTrue(u["reason"].startswith("UNREADABLE:") and "Input/output error" in u["reason"], u)
        self.assertIn("a3/boot/boot_b1.npz.REFUSED", self.staged())
        self.assertIn("s0/of_inputs_5d.npz", self.staged())

    def test_an_a3_fifo_is_unstaged_without_blocking(self):
        (self.a3dir / "boot/boot_b1.npz").unlink()
        os.mkfifo(self.a3dir / "boot/boot_b1.npz")
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 1))
        self.assertTrue(rec["groups"]["a3"]["unstaged"][0]["reason"].startswith("BAD: not a regular file"))

    def test_an_a3_path_through_a_linked_directory_is_unstaged(self):
        os.rename(self.a3dir / "boot", self.d / "bootreal")
        os.symlink(self.d / "bootreal", self.a3dir / "boot")           # the basename is no link; a directory is
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 2))
        for u in rec["groups"]["a3"]["unstaged"]:
            self.assertIn("BAD: a link on its path below", u["reason"])
        self.assertEqual([p for p in self.staged() if p.startswith("a3/boot")], [])
        self.assertIn("a3/data_R_upcast.npz", self.staged())
        self.assertEqual(len([p for p in self.staged() if p.startswith("s0/")]), 3, "group (b) never blocks (a)")
        self.assertIn("s0/of_inputs_5d.npz", (self.top / "SHA256SUMS").read_text())

    def test_an_a3_dir_that_resolves_outside_its_root_is_unstaged_and_recorded(self):
        other = Path(tempfile.mkdtemp(prefix="stage0fetch-elsewhere-")).resolve()
        self.addCleanup(shutil.rmtree, other)
        os.rename(self.a3dir, other / "a3")
        os.symlink(other / "a3", self.a3dir)                              # a link AT A3_DIR, to outside the root
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 3))
        self.assertEqual(rec["groups"]["a3"]["a3_dir_real"], str(other / "a3"))
        for u in rec["groups"]["a3"]["unstaged"]:
            self.assertIn("BAD: a link on its path below", u["reason"])
        self.assertEqual([p for p in self.staged() if p.startswith("a3/")], [])
        self.assertEqual(len([p for p in self.staged() if p.startswith("s0/")]), 3)

    def test_the_a3_root_is_the_owners_pscratch_home(self):
        # a literal, read from the stager's source: every other test replaces A3_ROOT, so only this sees its value
        self.assertEqual(re.findall(r'^A3_ROOT = "(.*)"', (HERE / "stage_tape.py").read_text(), re.M),
                         ["/pscratch/sd/j/josephrb/"])
        # read 3: the only namespace it may resolve to (the login nodes' real path; no /global literal: cov2d D01)
        self.assertEqual(re.findall(r"^A3_ROOT_REAL = (.*)$", (HERE / "stage_tape.py").read_text(), re.M),
                         ['("/pscratch/sd/j/josephrb",)'])
        for f in sorted(HERE.glob("*.sh")) + sorted(HERE.glob("*.py")):
            if f.name not in ("test_tapestage.py", "mutants_tapestage.py"):
                with self.subTest(f=f.name):
                    self.assertNotIn("/global/pscratch", f.read_text())
        self.assertTrue(mk.A3_DIR.startswith("/pscratch/sd/j/josephrb/") and mk.DEST_TOP.startswith(
            "/pscratch/sd/j/josephrb/"))

    def test_an_a3_directory_swapped_for_a_link_during_the_walk_is_not_followed(self):
        # read 2: the old code checked the resolved directory, then opened the PATH; a swap in between was followed
        (self.d / "evil/boot").mkdir(parents=True)
        (self.d / "evil/boot/boot_b1.npz").write_bytes(os.urandom(1100))   # other bytes, outside: never read
        real_open = os.open
        swapped = []
        def opening(path, flags, *a, **kw):
            if path == "boot_b1.npz" and not swapped:                     # the walk has the boot fd: swap now
                os.rename(self.a3dir / "boot", self.d / "boot.moved")
                os.symlink(self.d / "evil/boot", self.a3dir / "boot")
                swapped.append(1)
            return real_open(path, flags, *a, **kw)
        with unittest.mock.patch.object(st.os, "open", opening):
            self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(swapped, [1])
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "PARTIAL")
        b1 = [m for m in rec["groups"]["a3"]["members"] if m["dest"] == "a3/boot/boot_b1.npz"]
        self.assertEqual(len(b1), 1, "boot_b1 read through the directory fd the walk already held, not the link")
        # boot_b2 is walked after the swap: its boot/ is now a link, refused
        u = rec["groups"]["a3"]["unstaged"]
        self.assertEqual([x["dest"] for x in u], ["a3/boot/boot_b2.npz"])
        self.assertIn("BAD: a link on its path below", u[0]["reason"])

    def test_the_receipt_records_where_a3_dir_resolves(self):
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.receipt()["groups"]["a3"]["a3_dir_real"], str(self.a3dir))

    def test_an_a3_dir_that_resolves_into_a_tape_tree_is_unstaged(self):
        (self.d / ".tape").mkdir()
        os.rename(self.a3dir, self.d / ".tape/a3")
        os.symlink(self.d / ".tape/a3", self.a3dir)                       # A3_DIR itself names no .tape component
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["unstaged"]), ("PARTIAL", 3))
        for u in rec["groups"]["a3"]["unstaged"]:
            self.assertIn("BAD: a link on its path below", u["reason"])         # never followed into .tape
        self.assertEqual([p for p in self.staged() if p.startswith("a3/")], [])

    def test_an_s0_stop_promotes_no_a3_file_either(self):
        self.table["groups"]["s0"]["members"][0]["sha256"] = "1" * 64
        self.write_table()
        (self.a3dir / "data_R_upcast.npz").write_bytes(os.urandom(1500))         # an a3 file off its pin too
        self.assert_stopped(self.run_stage(), "hashes to")
        self.assertEqual(self.receipt()["cleanup_errors"], [], "the a3 file set aside earlier is not set aside twice")
        self.assertIn("a3/data_R_upcast.npz.REFUSED", self.staged())
        refused = [p for p in self.staged() if p.endswith(".REFUSED")]
        self.assertIn("s0/data_b1_j101.npz.REFUSED", refused)
        self.assertIn("a3/boot/boot_b1.npz.REFUSED", refused, "the earlier group's verified files are not promoted")

    def test_an_s0_member_without_recorded_bytes_is_gated_by_its_sha256(self):
        self.table["groups"]["s0"]["members"][2]["bytes"] = None
        self.write_table()
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        m = [x for x in self.receipt()["groups"]["s0"]["members"] if x["dest"] == "s0/of_inputs_5d.npz"][0]
        self.assertEqual((m["bytes"], m["bytes_pinned"]), (70000, None))
        self.reset_top()
        self.table["groups"]["s0"]["members"][2]["sha256"] = "4" * 64
        self.write_table()
        self.assert_stopped(self.run_stage(), "hashes to")

    def test_stream_md5_mismatch_stops(self):
        self.table["groups"]["s0"]["source"]["md5"] = "0" * 32
        self.write_table()
        self.assert_stopped(self.run_stage(), "s0: the stream is")

    def test_stream_sha256_mismatch_stops(self):
        self.table["groups"]["s0"]["source"]["sha256"] = "0" * 64
        self.write_table()
        self.assert_stopped(self.run_stage(), "s0: the stream is")

    def test_stream_size_mismatch_stops(self):
        self.table["groups"]["s0"]["source"]["bytes"] += 1
        self.write_table()
        self.assert_stopped(self.run_stage(), "s0: the stream is")

    def test_trailing_bytes_after_the_archive_are_hashed(self):
        self.assert_stopped(self.run_stage(T_HSI_EXTRA="1"), "s0: the stream is")

    def test_hsi_failure_stops_even_with_good_bytes(self):
        self.assert_stopped(self.run_stage(T_HSI_RC="3"), "s0: hsi exited 3")

    def test_the_member_is_re_read_from_disk_after_it_is_written(self):
        for target in ("of_inputs_5d.npz.partial", "boot_b2.npz.partial"):
            with self.subTest(target=target):
                self.reset_top()
                real = st.open_nofollow
                def changed_in_place(path, real=real, target=target):     # same inode, other bytes
                    if str(path).endswith(target):
                        with open(path, "r+b") as f:
                            first = f.read(1)
                            f.seek(0)
                            f.write(bytes([first[0] ^ 0xFF]))     # always other bytes (a fixed b"X" was a no-op 1 in 256)
                    return real(path)
                with unittest.mock.patch.object(st, "open_nofollow", changed_in_place):
                    rc = st.main(self.argv())
                rec = self.receipt()
                if target.startswith("of_inputs"):
                    self.assertEqual((rc, rec["verdict"]), (2, "STOP"))
                    self.assertIn("(re-read ", rec["reason"])
                    self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])
                else:
                    self.assertEqual((rc, rec["verdict"]), (0, "PARTIAL"))
                    why = rec["groups"]["a3"]["unstaged"][0]["reason"]
                    self.assertIn("(re-read ", why)

    def test_a_partial_replaced_by_another_inode_stops(self):
        real = st.open_nofollow
        def swapped(path):
            if str(path).endswith("of_inputs_5d.npz.partial"):
                data = Path(path).read_bytes()
                os.link(path, str(path) + ".keep")            # the old inode stays allocated: Linux cannot reuse it
                os.unlink(path)
                Path(path).write_bytes(data)                  # the same bytes, a new inode
            return real(path)
        with unittest.mock.patch.object(st, "open_nofollow", swapped):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertIn("is not the file this run wrote", self.receipt()["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_an_a3_partial_replaced_by_another_inode_is_unstaged(self):
        real = st.open_nofollow
        def swapped(path):
            if str(path).endswith("boot_b1.npz.partial"):
                data = Path(path).read_bytes()
                os.link(path, str(path) + ".keep")            # the old inode stays allocated: Linux cannot reuse it
                os.unlink(path)
                Path(path).write_bytes(data)
            return real(path)
        with unittest.mock.patch.object(st, "open_nofollow", swapped):
            self.assertEqual(st.main(self.argv()), 0)
        u = self.receipt()["groups"]["a3"]["unstaged"]
        self.assertEqual(len(u), 1)
        self.assertIn("is not the file this run wrote", u[0]["reason"])
        self.assertNotIn("a3/boot/boot_b1.npz", self.staged())

    def test_a_partial_swapped_after_verification_is_not_promoted(self):
        real = st.stage_group
        def swap_after(group, *a):
            out = real(group, *a)
            p = self.top / "a3/boot/boot_b1.npz.partial"                 # an a3 file verified earlier
            data = p.read_bytes()
            os.link(p, str(p) + ".keep")                  # the old inode stays allocated: Linux cannot reuse it
            p.unlink()
            p.write_bytes(data)                           # the verified bytes, a new inode
            return out
        with unittest.mock.patch.object(st, "stage_group", swap_after):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertIn("is not the inode this run verified", self.receipt()["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_partial_that_is_a_link_stops(self):
        real = st.open_nofollow
        def linked(path):
            if str(path).endswith("of_inputs_5d.npz.partial"):
                os.rename(path, str(path) + ".moved")
                os.symlink(str(path) + ".moved", path)
            return real(path)
        with unittest.mock.patch.object(st, "open_nofollow", linked):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual(self.receipt()["verdict"], "STOP")
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_a_failure_after_promotion_rolls_back_every_promoted_name(self):
        real = st.write_ro
        def fail_receipt(path, text, created=None):
            if path.endswith("RECEIPT.json") and '"PASS"' in text:
                raise OSError("planted: the receipt cannot be written")
            return real(path, text, created)
        with unittest.mock.patch.object(st, "write_ro", fail_receipt):
            self.assertEqual(st.main(self.argv()), 2)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn("planted", rec["reason"])
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [], "promoted names are removed")
        self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual(stat.S_IMODE((self.top / "s0").stat().st_mode), 0o755)
        self.assertEqual(stat.S_IMODE((self.top / "a3/boot").stat().st_mode), 0o755)

    def test_a_pass_receipt_that_cannot_be_published_leaves_no_pass(self):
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
                    self.assertEqual(st.main(self.argv()), 2)
                rec = self.receipt()
                self.assertEqual(rec["verdict"], "STOP")
                self.assertIn("planted", rec["reason"])
                self.assertEqual(rec["cleanup_errors"], [])
                self.assertEqual([p for p in self.staged() if p.endswith((".npz", ".tmp", ".partial"))], [])
                self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual((len(seen), len(n)), (1, 3))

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
        self.assertIn("s0/of_inputs_5d.npz", self.staged())
        self.assertIn("RECEIPT.json.tmp", self.staged(), "a leftover, never a rollback")

    def test_a_failed_tmp_cleanup_of_the_stop_receipt_is_reported(self):
        self.table["groups"]["s0"]["members"][0]["sha256"] = "1" * 64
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
        self.table["groups"]["s0"]["members"][0]["sha256"] = "1" * 64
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

    def test_a_failed_a3_set_aside_is_listed_in_the_receipt(self):
        b1 = bytearray(self.a3["boot/boot_b1.npz"])
        b1[0] ^= 1
        (self.a3dir / "boot/boot_b1.npz").write_bytes(bytes(b1))
        real = os.link
        def link(src, dst, **k):
            if str(dst).endswith("boot_b1.npz.REFUSED"):
                raise OSError("planted: the set-aside fails")
            return real(src, dst, **k)
        with unittest.mock.patch.object(st.os, "link", link):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "PARTIAL")
        self.assertTrue(any("boot_b1.npz.partial" in x and "planted" in x for x in rec["leftovers"]), rec["leftovers"])

    def test_an_unreadable_final_name_after_its_link_is_rolled_back(self):
        real = os.lstat
        def lstat(path, *a, **k):
            if str(path).endswith("s0/data_b-_j-.npz"):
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
        self.assertIn("s0/of_inputs_5d.npz", self.staged())

    def test_the_trailer_after_the_end_marker_is_recorded(self):
        self.assertEqual(st.main(self.argv()), 0)
        src = self.receipt()["groups"]["s0"]["source"]
        self.assertIs(src["trailer_zero"], True)
        raw = self.tar
        self.assertEqual(src["trailer_bytes"], len(raw) - src["end_of_archive"])
        self.assertEqual(set(raw[src["end_of_archive"]:]), {0})
        later = self.d / "later.tar"
        make_tar(later, {}, [("hidden", tarfile.FIFOTYPE, "")])
        for name, cut, tail_of in (("in tarfile's buffer", src["end_of_archive"] + 1024, later),
                                   ("after it", len(raw), later),
                                   ("no end marker", src["end_of_archive"], None)):
            with self.subTest(name=name):
                self.reset_top()
                tail = raw[:cut] + (tail_of.read_bytes() if tail_of else b"")
                (self.hpss / "home/s0.tar").write_bytes(tail)
                s = self.table["groups"]["s0"]["source"]
                s["bytes"], s["md5"], s["sha256"] = len(tail), hashlib.md5(tail).hexdigest(), sha(tail)
                self.write_table()
                self.assertEqual(st.main(self.argv()), 0)
                got = self.receipt()["groups"]["s0"]["source"]
                self.assertIs(got["trailer_zero"], False)
                self.assertEqual(got["end_of_archive"], src["end_of_archive"])

    def test_a_failed_second_link_rolls_back_the_first(self):
        real, n = os.link, []
        def link_once(src, dst, **k):
            n.append(dst)
            if len(n) == 2:
                raise OSError("planted: the second link fails")
            return real(src, dst, **k)
        with unittest.mock.patch.object(st.os, "link", link_once):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual([p for p in self.staged() if p.endswith(".npz")], [])

    def test_an_existing_refused_name_is_not_replaced(self):
        self.table["groups"]["s0"]["members"][2]["sha256"] = "1" * 64
        self.write_table()
        real = st.stage_group
        def plant(group, *a):
            (self.top / "s0/of_inputs_5d.npz.REFUSED").write_bytes(b"sentinel")
            return real(group, *a)
        with unittest.mock.patch.object(st, "stage_group", plant):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual((self.top / "s0/of_inputs_5d.npz.REFUSED").read_bytes(), b"sentinel")
        self.assertTrue((self.top / "s0/of_inputs_5d.npz.partial").exists())

    def test_a_linked_intermediate_directory_stops(self):
        outside = self.d / "outside"
        outside.mkdir()
        real = st.make_dirs
        def plant(top, rel):
            if rel == "a3/boot":
                os.rename(os.path.join(top, "a3"), str(self.d / "a3-moved"))
                os.symlink(outside, os.path.join(top, "a3"))
            return real(top, rel)
        with unittest.mock.patch.object(st, "make_dirs", plant):
            self.assertEqual(st.main(self.argv()), 2)
        self.assertEqual(list(outside.iterdir()), [], "nothing is written through the link")
        self.assertIn("is a link", self.receipt()["reason"])

    def test_member_size_mismatch_stops(self):
        self.table["groups"]["s0"]["members"][1]["bytes"] += 1
        self.write_table()
        self.assert_stopped(self.run_stage(), "is not a regular file of")

    def test_a_listed_member_missing_from_the_tar_stops(self):
        self.table["groups"]["s0"]["members"].append(
            {"member": "pscratch/s/data_b99_j199.npz", "dest": "s0/data_b99_j199.npz", "sha256": "2" * 64,
             "bytes": 5, "pin": "x"})
        self.write_table()
        self.assert_stopped(self.run_stage(), "1 listed members not in the tar")

    def test_special_members_anywhere_stop(self):
        for typ in (tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.BLKTYPE):
            with self.subTest(typ=typ):
                self.extra = [("pscratch/s/unlisted", typ, "")]
                self.build()
                self.reset_top()
                self.assert_stopped(self.run_stage(), "is a special file")

    def test_unlisted_links_are_skipped_and_counted(self):
        self.extra = [("pscratch/s/dup.npz", tarfile.LNKTYPE, "pscratch/s/other.npz"),
                      ("pscratch/s/sym.npz", tarfile.SYMTYPE, "/etc/passwd"),
                      ("pscratch/s/dup2.npz", tarfile.LNKTYPE, "pscratch/s/data_b1_j101.npz")]
        self.build()
        r = self.run_stage()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.receipt()["groups"]["s0"]["source"]["links_skipped"], 3)
        self.assertFalse(any("dup" in p or "sym" in p for p in self.staged()))

    def test_a_listed_member_that_is_a_link_stops(self):
        for typ in (tarfile.LNKTYPE, tarfile.SYMTYPE):
            with self.subTest(typ=typ):
                self.s0.pop("pscratch/s/data_b-_j-.npz", None)
                self.extra = [("pscratch/s/data_b-_j-.npz", typ, "pscratch/s/other.npz")]
                self.build(mutate=lambda t: t["groups"]["s0"]["members"].append(
                    {"member": "pscratch/s/data_b-_j-.npz", "dest": "s0/data_b-_j-.npz", "sha256": "3" * 64,
                     "bytes": None, "pin": "x"}))
                self.reset_top()
                self.assert_stopped(self.run_stage(), "listed member 'pscratch/s/data_b-_j-.npz' is a link")

    def test_a_member_twice_in_the_tar_stops(self):
        tar = self.hpss / "home/s0.tar"
        data = self.s0["pscratch/s/data_b-_j-.npz"]
        with tarfile.open(tar, "w", format=tarfile.GNU_FORMAT) as tf:
            for _ in range(2):
                info = tarfile.TarInfo("pscratch/s/data_b-_j-.npz")
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        raw = tar.read_bytes()
        self.table["groups"]["s0"]["source"].update(bytes=len(raw), md5=hashlib.md5(raw).hexdigest(), sha256=sha(raw))
        self.write_table()
        self.assert_stopped(self.run_stage(), "appears twice")

    def test_a_truncated_stream_stops(self):
        (self.hpss / "home/s0.tar").write_bytes(self.tar[:40000])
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
        for g in ("a3", "s0"):
            with self.subTest(g=g):
                self.reset_top()
                (self.top / g).mkdir()
                r = self.run_stage()
                self.assertEqual(r.returncode, 2)
                self.assertIn(f"{self.top}/{g} exists", r.stderr)

    def test_the_table_is_pinned(self):
        r = self.run_stage(spec=f"{self.tpath}:{'0' * 64}")
        self.assertEqual(r.returncode, 2)
        self.assertIn(" is not 000", r.stderr)
        self.assertFalse((self.top / "logs-stage").exists())

    def test_table_validation(self):
        s0m = lambda t: t["groups"]["s0"]["members"][0]          # noqa: E731
        a3m = lambda t: t["groups"]["a3"]["members"][1]          # noqa: E731 (boot/boot_b1.npz)
        bad = [
            (lambda t: s0m(t).update(member="/abs/path"), "is not a safe relative path"),
            (lambda t: s0m(t).update(dest="s0/../x"), "is not a safe relative path"),
            (lambda t: s0m(t).update(dest="a3/x.npz"), "must lie under s0/"),
            (lambda t: a3m(t).update(dest="s0/x.npz"), "must lie under a3/"),
            (lambda t: s0m(t).update(dest="s0/x.partial"), "must lie under"),
            (lambda t: s0m(t).update(sha256="x"), "no sha256 pin"),
            (lambda t: a3m(t).update(sha256="x"), "no sha256 pin"),
            (lambda t: s0m(t).update(bytes=0), "positive integer or null"),
            (lambda t: s0m(t).update(bytes=True), "positive integer or null"),
            (lambda t: s0m(t).pop("bytes"), "positive integer or null"),
            (lambda t: a3m(t).update(bytes=None), "bytes must be a positive integer"),
            (lambda t: a3m(t).update(bytes=0), "bytes must be a positive integer"),
            (lambda t: a3m(t).update(member="/etc/passwd"), "an a3 path must lie under"),
            (lambda t: a3m(t).update(member="relative/x.npz"), "an a3 path must lie under"),
            (lambda t: a3m(t).update(member=a3m(t)["member"].replace("boot/", "../")), "not a safe relative"),
            (lambda t: a3m(t).update(member=a3m(t)["member"].replace("boot/", ".tape/")), ".tape component"),
            (lambda t: t["groups"]["s0"]["source"].update(sha256=None), "bytes, md5 and sha256"),
            (lambda t: t["groups"]["s0"]["source"].pop("sha256"), "bytes, md5 and sha256"),
            (lambda t: t["groups"]["s0"]["source"].update(hpss="/home/x.tar; put a : b.tar"), "hpss path matching"),
            (lambda t: t["groups"]["s0"]["source"].update(hpss="/home/x/../y.tar"), "not a safe relative"),
            (lambda t: t["groups"]["s0"]["source"].update(hpss="/home/.tape/y.tar"), ".tape component"),
            (lambda t: t["groups"]["s0"]["source"].update(pscratch_copy="/p/stage0.tar"), "HPSS only"),
            (lambda t: s0m(t).update(member="a/.tape/b.npz"), ".tape component"),
            (lambda t: s0m(t).update(dest="s0/.tape/b.npz"), ".tape component"),
            (lambda t: t["groups"]["s0"]["members"].append(dict(s0m(t))), "listed twice"),
            (lambda t: t["groups"]["a3"]["members"].append(dict(a3m(t))), "listed twice"),
            (lambda t: t["groups"]["s0"]["source"].update(md5="x"), "hpss path matching"),
            (lambda t: t["groups"]["s0"]["source"].update(hpss="rel.tar"), "hpss path matching"),
            (lambda t: t["groups"]["a3"]["source"].update(kind="hsi"), "kind must be pscratch-files"),
            (lambda t: t["groups"].pop("a3"), "with groups"),
            (lambda t: t["groups"].update(cstat=t["groups"]["s0"]), "with groups"),
            (lambda t: t.update(schema="tapestage/1"), "not a stage0fetch/1 table"),
            (lambda t: t["groups"]["a3"].update(members=[]), "no members"),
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
                tar = self.hpss / "home/s0.tar"
                raw = make_tar(tar, dict(self.s0), fmt=fmt)
                self.table["groups"]["s0"]["source"].update(bytes=len(raw), md5=hashlib.md5(raw).hexdigest(),
                                                            sha256=sha(raw))
                self.write_table()
                self.reset_top()
                r = self.run_stage()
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
        self.assertEqual((len(g["s0"]["members"]), len(g["a3"]["members"])), (53, 103))
        names = [m["member"].rsplit("/", 1)[1] for m in g["s0"]["members"]]
        sets = sorted(int(re.fullmatch(r"data_b(\d+)_j(\d+)\.npz", n)[1]) for n in names
                      if re.fullmatch(r"data_b(\d+)_j(\d+)\.npz", n))
        self.assertEqual(sets, list(range(1, 51)))
        for n in names:
            m = re.fullmatch(r"data_b(\d+)_j(\d+)\.npz", n)
            if m:
                self.assertEqual(int(m[2]), 100 + int(m[1]), n)
        self.assertIn("data_b-_j-.npz", names)
        self.assertIn("of_inputs_5d.npz", names)
        self.assertIn("bkg_dump.npz", names)
        self.assertEqual(len({m["dest"] for m in g["s0"]["members"]}), 53)
        self.assertTrue(all(m["member"].startswith("pscratch/sd/j/josephrb/") for m in g["s0"]["members"]))
        a3 = g["a3"]["members"]
        self.assertEqual(sum(m["bytes"] for m in a3), 12293996)
        boots = sorted(int(re.fullmatch(r"a3/boot/boot_b(\d+)\.npz", m["dest"])[1]) for m in a3 if "/boot/" in m["dest"])
        self.assertEqual(boots, list(range(1, 101)))
        self.assertEqual(sorted(m["dest"] for m in a3 if "/boot/" not in m["dest"]),
                         ["a3/data_R_jitteredge1.npz", "a3/data_R_jitteredge2.npz", "a3/data_R_upcast.npz"])
        self.assertEqual(g["a3"]["source"]["kind"], "pscratch-files")

    def test_every_pin_matches_its_record_independently(self):
        inv = (REPO / mk.INV).read_text().splitlines()
        self.assertEqual(len(inv), 425)
        man = [l.split("\t") for l in (REPO / mk.MANIFEST).read_text().splitlines()]
        msize = {}
        for r in man[1:]:
            msize.setdefault(r[man[0].index("sha256")], set()).add(int(r[man[0].index("bytes")]))
        pscr = (REPO / mk.PSCR).read_text()
        lines = []
        for m in self.table["groups"]["s0"]["members"]:
            path, line = m["pin"].rsplit(":", 1)
            self.assertEqual(path, mk.INV)
            lines.append(int(line))
            self.assertEqual(inv[int(line) - 1], f"{m['sha256']}  /{m['member']}")
            if m["member"].endswith("of_inputs_5d.npz"):
                self.assertIn(f"FILE /{m['member']} bytes={m['bytes']} sha256={m['sha256']} ", pscr)
            elif m["member"].endswith("bkg_dump.npz"):
                self.assertEqual(m["member"], "pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz")
                self.assertIn(f"HTAR: v {m['member']}, {m['bytes']} bytes, ", (REPO / mk.HTARLOG).read_text())
                self.assertIn(f"{m['sha256']}  /{m['member']}\n", (REPO / mk.HSUMS).read_text())
                self.assertEqual((m["sha256"][:8], m["bytes"]), ("2addac8f", 16017201))   # the director's request
            else:
                self.assertEqual(msize[m["sha256"]], {m["bytes"]})
        want = list(range(148, 159)) + list(range(160, 171)) + list(range(172, 200)) + [220, 424, 425]
        self.assertEqual(sorted(lines), want)          # ibu-chi's derivation (2026-12-12), checked by hand
        inputs = json.loads((REPO / mk.A3).read_text())["inputs"]
        self.assertEqual(len(inputs), 103)
        for m in self.table["groups"]["a3"]["members"]:
            self.assertEqual((inputs[m["member"]]["sha256"], inputs[m["member"]]["bytes"]), (m["sha256"], m["bytes"]))
            self.assertEqual(m["dest"], "a3/" + m["member"][len(mk.A3_DIR):])

    def test_the_tar_record(self):
        s = self.table["groups"]["s0"]["source"]
        self.assertEqual((s["hpss"], s["bytes"], s["sha256"], s["md5"], s["pscratch_copy"]),
                         ("/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar", 3303587840,
                          "5bd51c146f59356335b5213818ace82dc6d393b4e07a24ced10369a5e5d85f26",
                          "cb72a4b1fb32d75895bc26e0b07b7322", None))
        self.assertEqual(s["records"], [mk.PLOG])

    def test_need_kib_and_the_member_bound(self):
        login = (HERE / "login_tapestage.sh").read_text()
        g = self.table["groups"]
        want = math.ceil(1.5 * (g["s0"]["source"]["bytes"] + sum(m["bytes"] for m in g["a3"]["members"])) / 1024)
        self.assertEqual(int(re.search(r"^NEED_KIB_SUBMIT=(\d+)$", login, re.M)[1]), want)
        self.assertNotIn("NEED_KIB_CENTRAL", login)
        self.assertLess(sum(m["bytes"] for m in g["s0"]["members"]), g["s0"]["source"]["bytes"])

    def test_the_login_has_one_sums_block_and_no_path_pinned_twice(self):
        # check_login_pins (hosted record-checks) refuses a path pinned twice in one login; run 2's second block did
        login = (HERE / "login_tapestage.sh").read_text()
        self.assertEqual(len(re.findall(r"<<\s*'?SUMS'?\s*$", login, re.M)), 1, "one SUMS heredoc (check_login_pins' SUMS_OPEN)")
        blocks = re.findall(r"<<\s*'?SUMS'?\s*\n(.*?)\nSUMS\n", login, re.S)
        self.assertEqual(len(blocks), 1, "one SUMS block for both runs")
        paths = [l.split("  ", 1)[1] for b in blocks for l in b.splitlines()]
        self.assertEqual(len(paths), len(set(paths)), "a path is pinned twice")
        self.assertEqual(paths, [f"{REL}/{b}" for b in mk.BOUND])
        self.assertNotIn("write_bound2", login)
        conn = (HERE / "connect_tapestage.sh").read_text()
        self.assertEqual(re.findall(r"BLOCK=\S+", conn), ["BLOCK=write_bound"])

    def test_check_login_pins_passes_at_head(self):
        # the director (2026-12-12): the repo's own gate on this package. --rev HEAD reads the committed blobs; a tree
        # with no git (a mutant copy) skips, the one-block test above covers the rule there.
        if subprocess.run(["git", "-C", str(REPO), "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
            self.skipTest("no git checkout")
        r = subprocess.run([sys.executable, "-I", "-B", str(REPO / "docs/orchestration/check_login_pins.py"),
                            "--rev", "HEAD"], capture_output=True, text=True, cwd=REPO, timeout=300)
        self.assertNotIn(f"{REL}/", "".join(l for l in r.stdout.splitlines(True) if l.startswith("FAIL")), r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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
        self.assertIn(f"SS_SHA={sha((HERE / 'send_stage0.sh').read_bytes())}\n", conn)
        self.assertIn(f"SR_SHA={sha((HERE / 'recv_stage0.py').read_bytes())}\n", conn)
        self.assertIn(f'TABLE_SPEC="{spec}"\n', conn)

    def test_a_record_drift_is_caught(self):
        d = Path(tempfile.mkdtemp(prefix="stage0fetch-gen-"))
        try:
            pkg = d / REL
            pkg.mkdir(parents=True)
            for f in HERE.iterdir():
                if f.is_file():
                    shutil.copy(f, pkg / f.name)
            shutil.copytree(HERE / "tables", pkg / "tables")
            for rel in ("docs/orchestration/fleet-power/render_power.py", "docs/orchestration/fleet-power/power_linux.sh",
                        "docs/orchestration/fleet-power/render_portable.py", "docs/orchestration/fleet-power/portable.sh",
                        "docs/orchestration/fleet-power/awake_linux.sh", "docs/orchestration/fleet-power/ledger_linux.sh", mk.INV, mk.PLOG, mk.MANIFEST, mk.PSCR, mk.A3, mk.HTARLOG, mk.HSUMS, mk.RPD_TSV, mk.RPD_SUMS, mk.RPD_HTARLOG, mk.RB_SUMS, mk.RB_DECL, mk.G5_BUILD, mk.G5_SUMS, mk.A9_OUT, *mk.RECORDS4):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)
            run = lambda: subprocess.run([sys.executable, "-I", "-B", str(pkg / "make_tapestage.py"), "--check"],
                                         capture_output=True, text=True, timeout=120)
            r = run()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)           # the copy is complete
            p = d / mk.INV
            text = p.read_text()
            p.write_text(text.replace("f352de6f71bfa4d9", "f352de6f71bfa4d8", 1))    # data_b10_j110's pin drifts
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("DRIFT", r.stdout + r.stderr)
            p.write_text("\n".join(l for l in text.splitlines() if "data_b10_j110" not in l) + "\n")
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not 425", r.stdout + r.stderr)
            p.write_text(text.replace("/data_b10_j110.npz", "/data_b10_j111.npz", 1))  # j must be 100+b
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("52 INVENTORY rows selected, not 53", r.stdout + r.stderr)
            shutil.copy(REPO / mk.INV, p)
            self.assertEqual(run().returncode, 0)
            j = d / mk.A3
            data = json.loads(j.read_text())
            first = sorted(data["inputs"])[0]
            data["inputs"].pop(first)
            j.write_text(json.dumps(data))
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("102 a3 inputs, not 103", r.stdout + r.stderr)
            shutil.copy(REPO / mk.A3, j)
            lg = d / mk.PLOG                                   # the tar's md5 line is gone
            lg.write_text("\n".join(l for l in lg.read_text().splitlines() if "(md5) /home" not in l) + "\n")
            r = run()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("the stage0 md5: 0 matches", r.stdout + r.stderr)
            shutil.copy(REPO / mk.PLOG, lg)
            self.assertEqual(run().returncode, 0)
            lgs = pkg / "login_tapestage.sh"                  # a CRLF rewrite drifts the raw bytes
            lgs.write_bytes(lgs.read_bytes().replace(b"\n", b"\r\n"))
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
        self.top = self.d / "ps/ensemble-stage0fetch-20261212"
        src = src.replace(f"TOP={TOP_REAL}\n", f"TOP={self.top}\n", 1)
        self.lock = self.d / "ps/ensemble-stage0fetch-submit.lock"
        self.assertEqual(src.count(f"LOCK={LOCK_REAL} "), 1)
        src = src.replace(f"LOCK={LOCK_REAL} ", f"LOCK={self.lock} ", 1)
        self.assertEqual(src.count(LOCK_PARENTS_REAL + " "), 1)
        src = src.replace(LOCK_PARENTS_REAL + " ", f'LOCK_PARENTS="{self.d}/ps" ', 1)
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
[ "$1" = show ] && echo "JobId=${{T_RECID:-${{@: -1}}}} ${{T_REC:-JobName=enss0_fetch QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser StdErr=$T_WK/logs/enss0_fetch_$3.err StdOut=$T_WK/logs/enss0_fetch_$3.out}}"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; exit ${{T_SC_RC:-0}}')
        fake_bin(self.d, "hostname", "echo login01")

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, mode, **env):
        # read 5: a submit that PASSES keeps the lock for its job; only the unlock mode (under a GO) removes it. The
        # next call of the same test plays that unlock. A lock the test made itself is never touched.
        if getattr(self, "handed", False) and self.lock.is_dir() and not self.lock.is_symlink():
            shutil.rmtree(self.lock)
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", GIT_DIR="/nonexistent-inherited",
                 T_WK=str(self.top / "work"), **env)
        r = subprocess.run([*DEFAULT_SIGNALS, "bash", str(self.script), self.M, mode], capture_output=True, text=True,
                           env=e, timeout=120)
        self.handed = "lock: kept for job" in r.stdout
        return r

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
                             f"-J enss0_fetch --chdir {wk} -o {wk}/logs/%x_%j.out -e {wk}/logs/%x_%j.err "
                             f"{wk}/sbatch_tapestage.sh {self.top} {self.M} submit {spec} {ssha} "
                             f"{sha((HERE / 'sbatch_tapestage.sh').read_bytes())}")
        self.assertEqual(stat.S_IMODE(self.top.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(wk.stat().st_mode), 0o700, "the login umask is 077")
        self.assertIn("squeue --all --me -h -t all ", self.calls())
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
               if l.startswith("JobId=101 ") and " JobName=enss0_fetch " in l and " StdOut=" in l]
        self.assertEqual(len(raw), 1, "one raw NERSC line naming the job and its name, for cov2d's --register")
        self.assertIn("scontrol show job -o 101", self.calls())
        self.assertLess(calls.index("scontrol release 101"), self.calls().index("scontrol show job -o 101"))
        self.assertFalse((self.top / "s0").exists() or (self.top / "a3").exists(), "the login stages nothing")

    def test_submit_central_is_not_a_mode(self):
        r = self.go("submit-central")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("STOP mode must be submit", r.stdout)
        self.assertEqual(self.calls(), "")

    def test_refusals_before_any_write(self):
        for mode, env, msg in (
                ("smoke", {}, "STOP mode must be submit"),
                ("submit", {"T_QUEUED": "enss0_fetch"}, "an enss0_* job is not ended"),
                ("submit", {"T_QUEUED": "enss0_fetch", "T_QSTATE": "SUSPENDED"}, "an enss0_* job is not ended"),
                ("submit", {"T_QUEUED": "enss0_fetch", "T_QSTATE": "PENDING"}, "an enss0_* job is not ended"),
                ("submit", {"T_QUEUED": "enss0_fetch", "T_QSTATE": "COMPLETED"}, None),
                ("submit", {"T_QUEUED": "enss0_retry COMPLETED"}, "an enss0_* job is not ended"),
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
        ok = (f"JobName=enss0_fetch QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser "
              f"StdErr={wk}/logs/enss0_fetch_101.err StdOut={wk}/logs/enss0_fetch_101.out")
        for rec, msg, env in ((ok.replace("QOS=xfer", "QOS=regular"), "record lacks", {}),
                              (ok.replace("01:00:00", "12:00:00"), "record lacks", {}),
                              (ok.replace("JobName=enss0_fetch", "JobName=other"), "record lacks", {}),
                              (ok.replace("PENDING", "RUNNING"), "record lacks", {}),
                              (ok.replace("Reason=JobHeldUser", "Reason=Priority"), "record lacks", {}),
                              (ok, "record lacks JobId=101", {"T_RECID": "999"}),
                              (ok + " JobId=101", "printed not exactly one record", {}),
                              (ok.replace("QOS=xfer", "QOS=regular") + " Comment=note QOS=xfer", "record lacks QOS=xfer", {}),
                              (ok.replace(f"StdOut={wk}/logs/", "StdOut=/elsewhere/"), "StdOut is not exactly one of", {}),
                              (ok.replace(f"StdErr={wk}/logs/", "StdErr=/elsewhere/"), "StdErr is not exactly one of", {}),
                              (ok.replace(f"StdOut={wk}/logs/", f"StdOut={wk}/logs/../"), "StdOut is not exactly one of", {}),
                              (ok.replace(f"StdOut={wk}/logs/enss0_fetch_101.out", f"StdOut={wk}/logs/"),
                               "StdOut is not exactly one of", {}),
                              (ok + f" StdOut={wk}/logs/b.out", "StdOut is not exactly one of", {}),
                              (ok.replace("enss0_fetch_101.out", "enss0_fetch_101.out /../../outside.out"),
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
        rec = (f"JobName=enss0_fetch QOS=xfer TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser "
               f"StdErr={wk}/logs/%x_%j.err StdOut={wk}/logs/%x_%j.out")
        r = self.go("submit", T_REC=rec)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("scontrol release 101", self.calls())
        shutil.rmtree(self.top)                                # the multi-line layout, StdOut on its own line
        rec = (f"JobName=enss0_fetch QOS=xfer\n   TimeLimit=01:00:00 JobState=PENDING Reason=JobHeldUser  \n"
               f"   StdErr={wk}/logs/enss0_fetch_101.err\n   StdIn=/dev/null\n   StdOut={wk}/logs/enss0_fetch_101.out  \n"
               f"   Power=")
        r = self.go("submit", T_REC=rec)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_xfer_submit_without_the_cron_constraint_is_refused(self):
        # submit2 at M 2b54c033 (2026-12-13, login35): NERSC refused the xfer sbatch with no -C ("No architecture
        # specified, cannot estimate job costs"); run 1 (2026-12-12) had been routed to Partition=cron Features=cron.
        # The fake sbatch refuses the same way, so the login must name -C cron on every xfer submit.
        src = self.script.read_text()
        calls = [l for l in src.splitlines() if re.search(r"(^|[^a-z_])sbatch --", l)]
        self.assertTrue(calls, "the login submits with sbatch")
        for l in calls:
            self.assertIn(" -q xfer -C cron ", l, l)
        r = self.go("submit")                                # one sbatch line serves both modes (submit2: Login2)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(" -q xfer -C cron ", self.sbatch_line())
        self.assertNotIn("No architecture specified", r.stdout + r.stderr)
        self.log.unlink()
        broken = self.d / "login_nocron.sh"
        broken.write_text(src.replace(" -q xfer -C cron ", " -q xfer "))
        broken.chmod(0o700)
        self.script, keep = broken, self.script
        try:
            shutil.rmtree(self.top, ignore_errors=True)
            r = self.go("submit")
        finally:
            self.script = keep
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 1, printed []", r.stdout)
        self.assertNotIn("scontrol release", self.calls())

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
        rows = [(self.jsha if b.endswith("/sbatch_tapestage.sh") else a, b) for a, b in rows
                if "/tables/" not in b or b.endswith("/tables/stage.json")]   # the login leaves run 1's 3 rows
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
                                           f"--groups s0,a3 --dest-top {self.top} --hsi {self.d}/bin/hsi"])
        self.assertIn("PYTHONPATH removed in the job: [/opt/nersc/pymon]", r.stdout)
        r = self.go(str(self.top), self.M, "submit-central", self.spec, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP mode must be submit", r.stdout)
        self.assertEqual(len(self.py_calls()), 1)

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
        for f in ("login_tapestage.sh", "fetch_tapestage.sh", "send_stage0.sh", "recv_stage0.py"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_tapestage.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""', GIT=f"{self.d}/bin/git",
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo", PY=sys.executable,
                         STAT=f"{self.d}/bin/stat",
                         DEST_S0=f"{self.d}/dest/stage0", DEST_A3=f"{self.d}/dest/a3",
                         DEST_RPD=f"{self.d}/dest/rpd", DEST_RB=f"{self.d}/dest/rb").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        src = src[:b0] + blk + src[b1:]
        (self.pkg / "connect_tapestage.sh").write_text(src)
        self.sha = sha(src.encode())
        (self.d / "priv").mkdir(mode=0o700)
        shutil.copytree(HERE / "tables", self.d / "repo" / REL / "tables")
        (self.d / "dest").mkdir(mode=0o700)
        (self.d / "dest/stage0").mkdir()
        (self.d / "dest/a3").mkdir()
        (self.d / "dest/rpd").mkdir()
        (self.d / "dest/rb").mkdir()
        os.chmod(self.d / "dest", 0o700)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from '${T_POWER:-AC Power}'\"")
        # portable stand-ins (the VM is Linux): the cert's end, BSD `date -j -f`, BSD `stat -f`
        fake_bin(self.d, "ssh-keygen", f'''end=$({sys.executable} -c "import datetime,sys; print((datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=int(sys.argv[1]))).strftime('%Y-%m-%dT%H:%M:%S'))" "$(if [ -n "${{T_CERT_LATER:-}}" ] && [ -e {self.d}/cert.called ]; then echo "$T_CERT_LATER"; else touch {self.d}/cert.called; echo "${{T_CERT_S:-20000}}"; fi)")
echo "        Valid: from 2026-01-01T00:00:00 to $end"''')
        real_date = shutil.which("date")
        fake_bin(self.d, "date", f'''if [ "$1" = -j ]; then
  exec {sys.executable} -c "import calendar,sys,time; print(calendar.timegm(time.strptime(sys.argv[1], '%Y-%m-%dT%H:%M:%S')))" "$4"
fi
exec {real_date} "$@"''')
        fake_bin(self.d, "stat", f'''if [ "$1 $2 $3" = "-c %u %a --" ]; then   # GNU, as pf_stat_* call it on Linux
  exec {sys.executable} -c "import os, sys; st = os.stat(sys.argv[1]); print(st.st_uid, format(st.st_mode & 0o7777, 'o'))" "$4"
fi
[ "$1" = -f ] || exit 9
exec {sys.executable} -c "
import os, sys
st = os.stat(sys.argv[2])
m = st.st_mode
out = sys.argv[1].replace('%u', str(st.st_uid)).replace('%Mp', str((m >> 9) & 7)).replace('%Lp', format(m & 0o777, '03o'))
print(out)" "$2" "$3"''')
        fake_bin(self.d, "ssh", f'''printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin
case "$*" in *" -s send"|*" -s send2") cp {self.d}/stdin {self.d}/send-stdin; [ -n "${{T_SEND:-}}" ] && cat "$T_SEND"; exit ${{T_SEND_RC:-0}} ;; esac
exit 0''')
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
        r = self.go("submit", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("blinding: 5 bound table files", r.stdout)
        self.assertIn("pins: the 7 bound files are their blobs at M", r.stdout)
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("pins:", r.stdout)
        self.assertIn("send gates: sender ", r.stdout)
        self.assertIn("destinations empty", r.stdout)
        r = self.go("submit", self.M, T_CHANGED=f"{REL}/stage_tape.py")
        self.assertEqual(r.returncode, 7, r.stdout)
        r = self.go("submit", "f" * 40, "--check-only")
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_usage_and_gates(self):
        for args, rc in ((("smoke", self.M), 2), (("submit",), 2), (("submit", "abc"), 2), (("fetch", "submit"), 2),
                         (("submit", self.M, "--other"), 2), (("submit-central", self.M), 2)):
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

    def use_synthetic_table(self):
        """Points the connect copy's TABLE_SPEC at a small synthetic table (re-pinning the copy) and returns
        (table, files) for make_stream."""
        table, files = syn_table(self.d / "syn-a3")
        raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
        rel = f"{REL}/tables/syn.json"
        (self.d / "repo" / rel).write_bytes(raw)
        c = (self.pkg / "connect_tapestage.sh").read_text()
        c, n = re.subn(r'^TABLE_SPEC=".*"$', lambda _: f'TABLE_SPEC="{rel}:{sha(raw)}"', c, flags=re.M)
        self.assertEqual(n, 1)
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        return table, files

    def test_sends_the_login_and_the_fetch(self):
        r = self.go("submit", self.M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} submit", (self.d / "ssh.log").read_text())
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_tapestage.sh").read_bytes())
        table, files = self.use_synthetic_table()
        stream = self.d / "stream.tar"
        make_stream(stream, table, files)
        r = self.go("fetch", T_SEND=str(stream))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        calls = (self.d / "ssh.log").read_text().splitlines()
        self.assertTrue(calls[-2].endswith("bash -s fetch"))
        self.assertTrue(calls[-1].endswith(" exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s send"), calls[-1])     # env -i: read 2, B2
        fetch_out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith("fetch-")][-1]
        rc_lines = (fetch_out / "remote-commands.txt").read_text().splitlines()
        self.assertEqual(rc_lines[-1].split(" ", 2)[2], "exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s send")
        self.assertEqual((self.d / "send-stdin").read_bytes(), (HERE / "send_stage0.sh").read_bytes())
        self.assertIn("step t ssh_rc=0 recv_rc=0", r.stdout)
        self.assertNotIn("NUMPY", r.stdout + r.stderr, "the stream never reaches the terminal")
        outs = sorted((self.d / "out").iterdir(), key=lambda p: not p.name.startswith("submit-"))
        self.assertEqual([p.name.split("-")[0] for p in outs], ["submit", "fetch"])
        self.assertEqual(sorted(p.name for p in outs[1].iterdir()),
                         sorted(["s.out", "s.err", "s-rc.txt", "script-sha256.txt", "launcher-sha256.txt",
                                 "remote-commands.txt", "window.txt", "utc.txt", "t.err", "t-rc.txt", "r.out",
                                 "r.err", "r-rc.txt", "recv.json", "remote-RECEIPT.json", "remote-SHA256SUMS"]))
        rec = json.loads((outs[1] / "recv.json").read_text())
        self.assertEqual((rec["verdict"], rec["files"]), ("PASS", len(files)))
        for dest, data in files.items():
            g, rel = dest.split("/", 1)
            p = self.d / "dest" / ("stage0" if g == "s0" else "a3") / rel
            self.assertEqual(p.read_bytes(), data)
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o444)
        self.assertEqual(len((outs[1] / "remote-commands.txt").read_text().splitlines()), 2)

    def test_a_failed_receive_or_send_exits_5(self):
        table, files = self.use_synthetic_table()
        stream = self.d / "stream.tar"
        bad = dict(files)
        first = sorted(bad)[0]
        bad[first] = b"other bytes"
        make_stream(stream, table, bad)
        r = self.go("fetch", T_SEND=str(stream))
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("recv_rc=2", r.stdout)
        out = sorted((self.d / "out").iterdir())[-1]
        self.assertEqual(json.loads((out / "recv.json").read_text())["verdict"], "STOP")
        for d in ("stage0", "a3"):                      # a second try needs empty destinations again
            unlock(self.d / "dest" / d)
            for p in (self.d / "dest" / d).rglob("*"):
                if p.is_file():
                    p.chmod(0o644)
            shutil.rmtree(self.d / "dest" / d)
            (self.d / "dest" / d).mkdir()
        time.sleep(1.1)                                 # the OUT name has a one-second resolution
        make_stream(stream, table, files)
        r = self.go("fetch", T_SEND=str(stream), T_SEND_RC="3")
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("ssh_rc=3 recv_rc=0", r.stdout)

    def test_fetch_refuses_before_any_connect(self):
        self.use_synthetic_table()
        (self.d / "dest/a3/x").write_text("x")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("dest/a3 is not empty", r.stdout)
        (self.d / "dest/a3/x").unlink()
        os.chmod(self.d / "dest", 0o755)
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("has group/other access (not owner-only)", r.stdout)
        os.chmod(self.d / "dest", 0o500)                       # read 7 MINOR 1: owner-only but not 0700
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not mode exactly 0700", r.stdout)
        os.chmod(self.d / "dest", 0o1700)                      # read 8: a special bit is not 0700 either
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not mode exactly 0700", r.stdout)
        os.chmod(self.d / "dest", 0o700)
        os.chmod(self.d / "dest/stage0", 0o775)
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not ours without group/other write", r.stdout)
        os.chmod(self.d / "dest/stage0", 0o755)
        (self.d / "dest/a3").rmdir()
        os.symlink(self.d / "priv", self.d / "dest/a3")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not a directory, or is a link", r.stdout)
        os.unlink(self.d / "dest/a3")
        (self.d / "dest/a3").mkdir()
        self.assertEqual(self.go("fetch", "--check-only").returncode, 0)
        syn = self.d / "repo" / REL / "tables/syn.json"
        syn.write_text(syn.read_text() + " ")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn(", not the pinned ", r.stdout)
        self.use_synthetic_table()
        (self.pkg / "recv_stage0.py").write_text((HERE / "recv_stage0.py").read_text() + "\n")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("recv_stage0.py is ", r.stdout)
        shutil.copy(HERE / "recv_stage0.py", self.pkg / "recv_stage0.py")
        (self.pkg / "send_stage0.sh").write_text((HERE / "send_stage0.sh").read_text() + "\n")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("send_stage0.sh is ", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def repin(self, **kv):
        c = (self.pkg / "connect_tapestage.sh").read_text()
        for k, v in kv.items():
            c, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", c, flags=re.M)
            self.assertEqual(n, 1, k)
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())

    def test_fetch_destinations_must_be_physical_paths_and_listable(self):
        self.use_synthetic_table()
        os.symlink(self.d, self.d / "up")                     # a link above the parent: neither -L test sees it
        self.repin(DEST_S0=f"{self.d}/up/dest/stage0", DEST_A3=f"{self.d}/up/dest/a3")
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("is not its own physical path", r.stdout)
        self.repin(DEST_S0=f"{self.d}/dest/stage0", DEST_A3=f"{self.d}/dest/a3")
        self.assertEqual(self.go("fetch", "--check-only").returncode, 0)
        if os.geteuid() != 0:                                 # root lists any directory
            (self.d / "dest/a3/x").write_text("x")
            os.chmod(self.d / "dest/a3", 0o300)
            try:
                r = self.go("fetch", "--check-only")
            finally:
                os.chmod(self.d / "dest/a3", 0o755)
            self.assertEqual(r.returncode, 3, r.stdout)
            self.assertIn("cannot list", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_the_fetch_cert_gate_covers_step_t(self):
        self.use_synthetic_table()
        # fetch: WALL 1200 + step t's 1800 + 900 = 3900; submit needs only 1800 + 900 = 2700
        self.assertEqual(self.go("fetch", "--check-only", T_CERT_S="3800").returncode, 4)
        self.assertEqual(self.go("fetch", "--check-only", T_CERT_S="4000").returncode, 0)
        self.assertEqual(self.go("submit", self.M, "--check-only", T_CERT_S="3000").returncode, 0)

    def test_a_cert_spent_since_the_preflight_stops_before_step_s(self):
        # a laptop suspended after the preflight: 4,000 s at the gate, 2,000 s just before step s (read 2)
        self.use_synthetic_table()
        r = self.go("fetch", T_CERT_S="4000", T_CERT_LATER="2000")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("STOP before step s", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists(), "no connect at all")
        (self.d / "cert.called").unlink()
        self.assertEqual(self.go("fetch", "--check-only", T_CERT_S="4000", T_CERT_LATER="2000").returncode, 0)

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


FIND_PY = r'''import fnmatch, os, stat, sys
# GNU find, for exactly: find TOP -path PRUNE -prune -o (! -type d | -type d) -printf FMT
# and (read 8) find TOP ( -name A -o -name B ) -print -quit
a = sys.argv[1:]
if a[1:3] == ["(", "-name"]:
    assert a[4:6] == ["-o", "-name"] and a[7:] == [")", "-print", "-quit"], a
    for root, ds, fs in os.walk(a[0]):
        ds.sort()
        for n in sorted(ds) + sorted(fs):
            if fnmatch.fnmatchcase(n, a[3]) or fnmatch.fnmatchcase(n, a[6]):
                print(os.path.join(root, n))
                sys.exit(0)
    sys.exit(0)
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
        (self.top / "work/logs/enss0_fetch_101.out").write_text("PASS staged\n")
        (self.top / "s0").mkdir()
        (self.top / "s0/data_b21_j121.npz").write_bytes(b"\x93NUMPY data")
        (self.top / "RECEIPT.json").write_text('{"verdict": "PASS"}\n')
        (self.top / "SHA256SUMS").write_text("x  s0/data_b21_j121.npz\n")
        src = (HERE / "fetch_tapestage.sh").read_text().replace(f"TOP={TOP_REAL}\n", f"TOP={self.top}\n", 1)
        self.script = self.d / "fetch.sh"
        self.script.write_text(src)
        fake_bin(self.d, "sacct", 'echo "sacct $*"')
        fake_bin(self.d, "hostname", "echo login01")
        if subprocess.run(["stat", "-c", "%s", "/"], capture_output=True).returncode != 0:
            # macOS has BSD stat and find: stand-ins for exactly the GNU calls the fetch makes (the login has GNU)
            fake_bin(self.d, "stat", f'''if [ "$1 $2 $3" = "-c %h --" ]; then   # read 8: the link count
  exec {sys.executable} -c "import os,sys; print(os.stat(sys.argv[1]).st_nlink)" "$4"
fi
[ "$1 $2" = "-c %s" ] || exit 9; exec {sys.executable} -c "import os,sys; print(os.stat(sys.argv[1]).st_size)" "$3"''')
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
        self.assertIn("== FILE work/logs/enss0_fetch_101.out", r.stdout)
        self.assertNotIn("NUMPY", r.stdout)
        self.assertNotIn("secret.npz", r.stdout)
        self.assertIn(sha(b"\x93NUMPY data") + "\ts0/data_b21_j121.npz", r.stdout)
        self.assertRegex(r.stdout, r"(?m)^-rw-r--r--\t\d+\t[0-9a-f]{64}\tRECEIPT.json$")

    def test_usage(self):
        r = subprocess.run(["bash", str(self.script), "fetch", "x"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)


def syn_table(a3dir):
    """A small stage0fetch/1 table and the bytes of each dest (s0: 2 files; a3: 2 files, one in boot/)."""
    files = {"s0/data_b1_j101.npz": b"\x93NUMPY s0 " + os.urandom(3000), "s0/of_inputs_5d.npz": os.urandom(9000),
             "a3/data_R_upcast.npz": b"\x93NUMPY a3 " + os.urandom(500), "a3/boot/boot_b1.npz": os.urandom(800)}
    s0 = [{"member": f"pscratch/x/{d.split('/', 1)[1]}", "dest": d, "sha256": sha(b), "bytes": len(b), "pin": "inv"}
          for d, b in files.items() if d.startswith("s0/")]
    a3 = [{"member": f"{a3dir}/{d.split('/', 1)[1]}", "dest": d, "sha256": sha(b), "bytes": len(b), "pin": "a3"}
          for d, b in files.items() if d.startswith("a3/")]
    table = {"schema": "stage0fetch/1", "dest_top": "/x", "quota_factor": 1.5,
             "groups": {"s0": {"source": {"hpss": "/home/s0.tar", "bytes": 1, "md5": "0" * 32, "sha256": "0" * 64,
                                          "pscratch_copy": None}, "members": s0},
                        "a3": {"source": {"kind": "pscratch-files"}, "members": a3}}}
    return table, files


def make_stream(path, table, files, unstaged=(), extra=(), receipt=None, verdict=None, sums=None):
    """The send step's stream: RECEIPT.json, SHA256SUMS, then each file; extra: (name, type, linkname); sums: None
    for the files' own rows, False for no SHA256SUMS, or its text."""
    rec = receipt if receipt is not None else {
        "verdict": verdict or ("PARTIAL" if unstaged else "PASS"),
        "groups": {"a3": {"unstaged": [{"dest": d, "reason": "MISSING: not on pscratch"} for d in unstaged]}}}
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as tf:
        def add(name, data):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        add("RECEIPT.json", (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode())
        if sums is not False:
            add("SHA256SUMS", (sums if sums is not None else
                               "".join(f"{sha(b)}  {d}\n" for d, b in sorted(files.items()))).encode())
        for dn in ("s0", "a3", "a3/boot"):
            info = tarfile.TarInfo(dn)
            info.type = tarfile.DIRTYPE
            tf.addfile(info)
        for d, b in files.items():
            add(d, b)
        for name, typ, link in extra:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = typ, link
            tf.addfile(info)


class Recv(unittest.TestCase):
    """recv_stage0.py on synthetic send streams."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-recv-")).resolve()
        self.addCleanup(scrub, self.d)
        self.table, self.files = syn_table(self.d / "a3src")
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "t.json").write_bytes(raw)
        self.spec = f"{self.d}/t.json:{sha(raw)}"
        (self.d / "dest").mkdir(mode=0o700)
        (self.d / "dest/s0").mkdir()
        (self.d / "dest/a3").mkdir()
        (self.d / "out").mkdir()
        self.stream = self.d / "stream.tar"

    def tearDown(self):
        unlock(self.d)
        for root, _, fs in os.walk(self.d):
            for f in fs:
                os.chmod(os.path.join(root, f), 0o644)
        shutil.rmtree(self.d)

    def recv(self, spec=None, s0=None, a3=None):
        with open(self.stream, "rb") as fh:
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", spec or self.spec,
                                "--dest-s0", str(s0 or self.d / "dest/s0"), "--dest-a3", str(a3 or self.d / "dest/a3"),
                                "--out", str(self.d / "out")], stdin=fh, capture_output=True, text=True, timeout=60)
        rec = json.loads((self.d / "out/recv.json").read_text()) if (self.d / "out/recv.json").exists() else None
        return r, rec

    def test_pass_writes_every_file_read_only_and_checks_it(self):
        make_stream(self.stream, self.table, self.files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 4))
        self.assertIn("PASS received 4 files", r.stdout)
        for dest, data in self.files.items():
            g, rel = dest.split("/", 1)
            p = self.d / "dest" / g / rel
            self.assertEqual(p.read_bytes(), data)
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o444)
        self.assertEqual(json.loads((self.d / "out/remote-RECEIPT.json").read_text())["verdict"], "PASS")
        self.assertTrue((self.d / "out/remote-SHA256SUMS").exists())
        self.assertEqual(rec["missing"], {"s0": [], "a3": []})

    def test_missing_a3_files_pass_as_partial_only_when_the_stager_listed_them(self):
        files = dict(self.files)
        files.pop("a3/boot/boot_b1.npz")
        make_stream(self.stream, self.table, files, unstaged=["a3/boot/boot_b1.npz"])
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((rec["verdict"], rec["missing"]["a3"]), ("PARTIAL", ["a3/boot/boot_b1.npz"]))
        for name, kw, msg in (("not listed", {}, "are not the stager's unstaged"),
                              ("listed, verdict PASS", {"unstaged": ["a3/boot/boot_b1.npz"], "verdict": "PASS"},
                               "are not the stager's unstaged")):
            with self.subTest(name=name):
                self.setUp()                                  # new tables and bytes: rebuild the files from them
                files = dict(self.files)
                files.pop("a3/boot/boot_b1.npz")
                make_stream(self.stream, self.table, files, **kw)
                r, rec = self.recv()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(rec["verdict"], "STOP")
                self.assertIn(msg, rec["reason"])
                self.assertEqual((rec["bad"], rec["files"]), ([], 3), "every other file arrived at its pin")
        self.setUp()
        make_stream(self.stream, self.table, self.files, unstaged=["a3/boot/boot_b1.npz"])   # listed, yet arrived
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))

    def test_an_unstaged_a3_file_that_arrives_off_its_pin_stops(self):
        # the stager listed it as unstaged, yet a copy of other bytes arrives and SHA256SUMS omits it: only `bad` is left
        # to catch it (everything else would read PARTIAL)
        files = dict(self.files)
        files["a3/boot/boot_b1.npz"] = b"other bytes"
        good = "".join(f"{sha(b)}  {d}\n" for d, b in sorted(self.files.items()) if d != "a3/boot/boot_b1.npz")
        make_stream(self.stream, self.table, files, unstaged=["a3/boot/boot_b1.npz"], sums=good)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("0 s0 files missing, 1 files not at their pin", rec["reason"])
        self.assertTrue((self.d / "dest/a3/boot/boot_b1.npz.REFUSED").exists())

    def test_a_missing_s0_file_stops(self):
        files = dict(self.files)
        files.pop("s0/of_inputs_5d.npz")
        make_stream(self.stream, self.table, files)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("1 s0 files missing", rec["reason"])

    def test_a_file_off_its_pin_is_set_aside_and_stops(self):
        for dest in ("s0/data_b1_j101.npz", "a3/boot/boot_b1.npz"):
            with self.subTest(dest=dest):
                self.setUp()
                files = dict(self.files)
                files[dest] = files[dest][:-1] + bytes([files[dest][-1] ^ 1])
                make_stream(self.stream, self.table, files)
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
                g, rel = dest.split("/", 1)
                self.assertFalse((self.d / "dest" / g / rel).exists())
                self.assertTrue((self.d / "dest" / g / (rel + ".REFUSED")).exists())
                self.assertEqual([b["dest"] for b in rec["bad"]], [dest])

    def test_stream_refusals(self):
        cases = [
            ("a link", dict(extra=[("s0/x.npz", tarfile.SYMTYPE, "/etc/passwd")]), "is a link or special file"),
            ("a hard link", dict(extra=[("a3/y.npz", tarfile.LNKTYPE, "s0/of_inputs_5d.npz")]), "link or special"),
            ("a fifo", dict(extra=[("s0/f", tarfile.FIFOTYPE, "")]), "is a link or special file"),
            ("an unknown name", dict(extra=[]), "is not a table dest"),
            ("a directory elsewhere", dict(extra=[("etc", tarfile.DIRTYPE, "")]), "an unexpected directory"),
        ]
        for name, kw, msg in cases:
            with self.subTest(name=name):
                self.setUp()
                files = dict(self.files)
                if name == "an unknown name":
                    files["s0/extra.npz"] = b"x"
                make_stream(self.stream, self.table, files, **kw)
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                self.assertIn(msg, rec["reason"])

    def test_a_file_twice_stops(self):
        make_stream(self.stream, self.table, self.files)
        with tarfile.open(self.stream, "a") as tf:
            data = self.files["s0/of_inputs_5d.npz"]
            info = tarfile.TarInfo("s0/of_inputs_5d.npz")
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("s0/of_inputs_5d.npz appears twice", rec["reason"])

    def test_destinations_and_table(self):
        make_stream(self.stream, self.table, self.files)
        (self.d / "dest/a3/x").write_text("x")
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("is not empty", rec["reason"])
        (self.d / "dest/a3/x").unlink()
        (self.d / "out/recv.json").unlink()
        r, rec = self.recv(spec=f"{self.d}/t.json:{'0' * 64}")
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn(" is not 000", rec["reason"])
        (self.d / "out/recv.json").unlink()
        r, rec = self.recv(a3=self.d / "dest/s0")
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("one directory", rec["reason"])
        (self.d / "out/recv.json").unlink()
        os.chmod(self.d / "dest/a3", 0o777)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("without group/other write", rec["reason"])
        os.chmod(self.d / "dest/a3", 0o755)
        (self.d / "out/recv.json").unlink()
        self.assertEqual(self.recv()[0].returncode, 0)

    def test_an_oversized_or_repeated_receipt_stops(self):
        make_stream(self.stream, self.table, self.files, receipt={"verdict": "PASS", "pad": "x" * (1 << 20),
                                                                  "groups": {"a3": {"unstaged": []}}})
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("over 1048576 bytes", rec["reason"])

    def test_a_stream_without_the_receipt_stops(self):
        with tarfile.open(self.stream, "w", format=tarfile.PAX_FORMAT) as tf:
            for d, b in self.files.items():
                info = tarfile.TarInfo(d)
                info.size = len(b)
                tf.addfile(info, io.BytesIO(b))
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("no RECEIPT.json or no SHA256SUMS in the stream", rec["reason"])

    def test_a_table_with_null_bytes_is_refused(self):
        self.table["groups"]["s0"]["members"][0]["bytes"] = None
        raw = json.dumps(self.table).encode()
        (self.d / "t2.json").write_bytes(raw)
        make_stream(self.stream, self.table, self.files)
        r, rec = self.recv(spec=f"{self.d}/t2.json:{sha(raw)}")
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("malformed or repeated dest", rec["reason"])

    def test_an_ancestor_swapped_for_a_link_after_the_checks_cannot_redirect_a_write(self):
        # read 2, B1: after check_dest, a directory above the destinations is renamed and a link put in its place
        import recv_stage0 as rv
        make_stream(self.stream, self.table, self.files)
        evil = self.d / "evil"
        (evil / "s0").mkdir(parents=True)
        (evil / "a3").mkdir()
        raw = self.stream.read_bytes()
        d = self.d
        class Swapping(io.BytesIO):
            done = False
            def read(self, n=-1):
                if not Swapping.done:                                     # the first read: checks are done
                    Swapping.done = True
                    os.rename(d / "dest", d / "dest.moved")
                    os.symlink(evil, d / "dest")
                return super().read(n)
        stdin = unittest.mock.Mock()
        stdin.buffer = Swapping(raw)
        umask = os.umask(0o022)                                           # main sets 077: restore it after
        try:
            with unittest.mock.patch.object(sys, "stdin", stdin), \
                    unittest.mock.patch.object(sys, "stdout", io.StringIO()):
                rc = rv.main(["--table", self.spec, "--dest-s0", str(d / "dest/s0"), "--dest-a3",
                              str(d / "dest/a3"), "--out", str(d / "out")])
        finally:
            os.umask(umask)
        self.assertTrue(Swapping.done)
        self.assertEqual(rc, 0)
        self.assertEqual(sorted(str(p.relative_to(evil)) for p in evil.rglob("*")), ["a3", "s0"], "nothing written via the link")
        for dest, data in self.files.items():
            g, rel = dest.split("/", 1)
            self.assertEqual((d / "dest.moved" / g / rel).read_bytes(), data)

    def test_a_destination_reached_through_a_link_stops(self):
        make_stream(self.stream, self.table, self.files)
        os.symlink(self.d / "dest", self.d / "lnk")
        r, rec = self.recv(s0=self.d / "lnk/s0")
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("is not its own physical path", rec["reason"])
        self.assertEqual(os.listdir(self.d / "dest/s0"), [])

    def test_a_parent_with_group_or_other_access_stops(self):
        make_stream(self.stream, self.table, self.files)
        os.chmod(self.d / "dest", 0o750)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertIn("the parent of", rec["reason"])

    def test_a_stream_cut_inside_a_file_leaves_only_a_partial_and_keeps_the_record(self):
        make_stream(self.stream, self.table, self.files)
        raw = self.stream.read_bytes()
        data = self.files["s0/of_inputs_5d.npz"]
        off = raw.find(data[:256])
        self.assertGreater(off, 0)
        self.stream.write_bytes(raw[: off + 4000])
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
        self.assertEqual([x["dest"] for x in rec["received"]], ["s0/data_b1_j101.npz"])
        self.assertEqual(rec["files"], 1)
        self.assertEqual(rec["incomplete"], str(self.d / "dest/s0/of_inputs_5d.npz.partial"))
        self.assertFalse((self.d / "dest/s0/of_inputs_5d.npz").exists())
        self.assertLess((self.d / "dest/s0/of_inputs_5d.npz.partial").stat().st_size, len(data))
        self.assertEqual((self.d / "dest/s0/data_b1_j101.npz").read_bytes(), self.files["s0/data_b1_j101.npz"])

    def test_sha256sums_must_arrive_and_list_exactly_the_received_files(self):
        cases = [("absent", lambda rows: False, "no RECEIPT.json or no SHA256SUMS"),
                 ("stale row", lambda rows: "".join(rows.values()).replace(
                     sha(self.files["a3/data_R_upcast.npz"]), "0" * 64), "not exactly the 4 received"),
                 ("a row short", lambda rows: "".join(list(rows.values())[1:]), "not exactly the 4 received"),
                 ("an extra row", lambda rows: "".join(rows.values()) + f"{'1' * 64}  a3/x.npz\n",
                  "not exactly the 4 received"),
                 ("a repeated row", lambda rows: "".join(rows.values()) + list(rows.values())[0],
                  "malformed or repeated row"),
                 ("a malformed row", lambda rows: "".join(rows.values()) + "junk\n", "malformed or repeated row")]
        for name, sums, msg in cases:
            with self.subTest(name=name):
                self.setUp()                                  # new bytes: the rows are built from them
                rows = {d: f"{sha(b)}  {d}\n" for d, b in sorted(self.files.items())}
                make_stream(self.stream, self.table, self.files, sums=sums(rows))
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                self.assertIn(msg, rec["reason"])

    def test_a_table_dest_named_like_a_work_file_is_refused(self):
        for suffix in (".partial", ".REFUSED", ".verified"):          # .verified: run 3's held name (read 7)
            with self.subTest(suffix=suffix):
                self.table["groups"]["s0"]["members"][0]["dest"] = "s0/data_b1_j101.npz" + suffix
                raw = json.dumps(self.table).encode()
                (self.d / "t3.json").write_bytes(raw)
                make_stream(self.stream, self.table, self.files)
                if (self.d / "out/recv.json").exists():
                    (self.d / "out/recv.json").unlink()
                r, rec = self.recv(spec=f"{self.d}/t3.json:{sha(raw)}")
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"))
                self.assertIn("malformed or repeated dest", rec["reason"])


class Send(unittest.TestCase):
    """send_stage0.sh: one tar stream on stdout, only after a PASS or PARTIAL receipt."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-send-")).resolve()
        self.top = self.d / "top"
        (self.top / "s0").mkdir(parents=True)
        (self.top / "a3/boot").mkdir(parents=True)
        (self.top / "s0/data_b1_j101.npz").write_bytes(b"s0")
        (self.top / "a3/boot/boot_b1.npz").write_bytes(b"a3")
        (self.top / "work").mkdir()
        (self.top / "work/secret").write_text("deploy")
        (self.top / "a3/boot/boot_b1.npz.REFUSED").write_bytes(b"refused")
        (self.top / "SHA256SUMS").write_text(f"{sha(b'a3')}  a3/boot/boot_b1.npz\n{sha(b's0')}  s0/data_b1_j101.npz\n")
        src = (HERE / "send_stage0.sh").read_text()
        self.assertEqual(src.count(f"TOP={TOP_REAL}\n"), 1)
        self.script = self.d / "send.sh"
        self.script.write_text(src.replace(f"TOP={TOP_REAL}\n", f"TOP={self.top}\n", 1))

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_send(self, *args, **env):
        # COPYFILE_DISABLE: macOS bsdtar would add AppleDouble entries (the login's GNU tar never does)
        return subprocess.run(["bash", str(self.script), *(args or ("send",))], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1", **env))

    def receipt(self, verdict="PASS", **more):
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": verdict, **more}, indent=1, sort_keys=True)
                                               + "\n")

    def names(self, r):
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
            return [i.name for i in tf]

    def test_sends_receipt_sums_and_the_two_trees_only(self):
        for verdict in ("PASS", "PARTIAL"):
            with self.subTest(verdict=verdict):
                (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": verdict, "z": 1}, indent=1,
                                                                  sort_keys=True) + "\n")
                r = self.run_send()
                self.assertEqual(r.returncode, 0, r.stderr)
                with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
                    names = [i.name for i in tf]
                self.assertEqual(names, ["RECEIPT.json", "SHA256SUMS", "a3/boot/boot_b1.npz", "s0/data_b1_j101.npz"])
                self.assertIn(b"tar rc=0", r.stderr)

    def test_refusals(self):
        r = self.run_send()
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"RECEIPT.json is missing", r.stderr)
        self.assertEqual(r.stdout, b"")
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": "STOP"}, indent=1) + "\n")
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"not PASS or PARTIAL", r.stderr)
        (self.top / "RECEIPT.json").write_text('{\n "verdict": "PASS", "x": "y"\n}\n')   # the line, not a part
        self.assertEqual(self.run_send().returncode, 2)
        self.assertEqual(self.run_send("send", "x").returncode, 2)
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": "PASS"}, indent=1) + "\n")
        os.rename(self.top / "a3", self.d / "a3real")
        os.symlink(self.d / "a3real", self.top / "a3")
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"a3 is missing or a link", r.stderr)

    def test_a_nested_verdict_key_refuses(self):
        self.receipt("PASS", groups={"a3": {"verdict": "STOP"}})
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b'2 "verdict" lines, not 1', r.stderr)

    def test_only_well_formed_sha256sums_rows_of_regular_unlinked_files_are_sent(self):
        good = (self.top / "SHA256SUMS").read_text()
        for name, sums, msg in (("an unlisted tree", good + f"{'0' * 64}  work/secret\n", b"malformed row"),
                                ("a dot component", good + f"{'0' * 64}  a3/../work/secret\n", b"malformed row"),
                                ("a short digest", good + "abc  s0/data_b1_j101.npz\n", b"malformed row"),
                                ("empty", "", b"SHA256SUMS is empty")):
            with self.subTest(name=name):
                self.receipt()
                (self.top / "SHA256SUMS").write_text(sums)
                r = self.run_send()
                self.assertEqual((r.returncode, r.stdout), (2, b""))
                self.assertIn(msg, r.stderr)
        (self.top / "SHA256SUMS").write_text(good)
        os.rename(self.top / "a3/boot", self.d / "bootreal")
        os.symlink(self.d / "bootreal", self.top / "a3/boot")
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"a link on the path of a3/boot/boot_b1.npz", r.stderr)
        os.unlink(self.top / "a3/boot")
        os.rename(self.d / "bootreal", self.top / "a3/boot")
        os.rename(self.top / "a3/boot/boot_b1.npz", self.d / "b1")
        os.symlink(self.d / "b1", self.top / "a3/boot/boot_b1.npz")
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"is not a regular file, or is a link", r.stderr)

    def test_a_readonly_tar_options_from_bash_env_stops(self):
        self.receipt()
        env_file = self.d / "bashenv"
        env_file.write_text(f"export TAR_OPTIONS=--index-file={self.d}/idx\nreadonly TAR_OPTIONS\n")
        r = self.run_send(BASH_ENV=str(env_file))
        self.assertEqual((r.returncode, r.stdout), (2, b""), r.stderr)
        self.assertIn(b"TAR_OPTIONS cannot be unset (readonly)", r.stderr)
        self.assertFalse((self.d / "idx").exists())

    def test_a_unicode_escape_in_the_receipt_refuses(self):
        # an escaped top-level key (verd\u0069ct = STOP) hides from grep; a nested literal PASS line would pass
        (self.top / "RECEIPT.json").write_text('{\n "groups": {\n  "x": 1\n },\n "verd\\u0069ct": "STOP",\n'
                                                ' "y": [\n 1\n ],\n "z": {\n "verdict": "PASS",\n "w": 1\n }\n}\n')
        self.assertEqual(json.loads((self.top / "RECEIPT.json").read_text())["verdict"], "STOP")
        r = self.run_send()
        self.assertEqual((r.returncode, r.stdout), (2, b""), r.stderr)
        self.assertIn(b"holds a \\u escape", r.stderr)

    def test_sha256sums_is_read_once(self):
        # a SHA256SUMS swapped after its rows were checked (here: when cut runs) must not change what is sent
        self.receipt()
        real = shutil.which("cut")
        swapped = (self.top / "SHA256SUMS").read_text() + f"{'0' * 64}  work/secret\n"
        (self.d / "swapped").write_text(swapped)
        fake_bin(self.d, "cut", f'cp {self.d}/swapped {self.top}/SHA256SUMS; exec {real} "$@"')
        r = self.run_send(PATH=f"{self.d}/bin:" + os.environ["PATH"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.names(r), ["RECEIPT.json", "SHA256SUMS", "a3/boot/boot_b1.npz", "s0/data_b1_j101.npz"])

    def test_tar_options_from_the_environment_are_cleared(self):
        self.receipt()
        real = shutil.which("tar")
        log = self.d / "tar.log"
        fake_bin(self.d, "tar", f'echo "[${{TAR_OPTIONS-unset}}]" >> {log}; exec {real} "$@"')
        r = self.run_send(PATH=f"{self.d}/bin:" + os.environ["PATH"], TAR_OPTIONS=f"--index-file={self.d}/idx")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(log.read_text(), "[unset]\n")
        self.assertFalse((self.d / "idx").exists())
        self.assertEqual(len(self.names(r)), 4)


# ---------------------------------------------------------------------------------------------------------------------
# RUN 2 (groups rpd and rb; the director, 2026-12-12)
TOP2_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213"


class Stager2(unittest.TestCase):
    """stage_tape.py on a stage0fetch-run2/1 table: synthetic pscratch trees laid out as the real ones, in-process."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch2-")).resolve()
        self.addCleanup(scrub, self.d)
        self.top = self.d / "top"
        self.top.mkdir()
        self.rpd = self.d / "fd-rpd-20261103"
        self.rb = self.d / "MINERvA-OmniFold/nd-unfolding/boot_nd_5d"
        (self.d / "MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz").parent.mkdir(parents=True)
        (self.d / "MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz").write_bytes(b"protected sibling")
        for k, v in (("A3_ROOT", f"{self.d}/"), ("A3_ROOT_REAL", (str(self.d),)),
                     ("PS_DIRS", {"rpd": f"{self.rpd}/", "rb": f"{self.rb}/"})):
            patcher = unittest.mock.patch.object(st, k, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.files = {"rpd/dumps/lat_1A.npz": os.urandom(2000), "rpd/dumps/lat_1P.npz": os.urandom(2100),
                      "rpd/unf/1A/rpd_1A_b-_j-.npz": os.urandom(300), "rpd/unf/1A/rpd_1A_b4101_j-.npz": os.urandom(310),
                      "rpd/truth/truth_1A.npz": os.urandom(400),
                      "rb/res_boot_1.npz": os.urandom(500), "rb/res_boot_2.npz": os.urandom(510),
                      "rb/res_boot_100.npz": os.urandom(520)}
        self.pinned = {"rpd/dumps/lat_1A.npz", "rpd/dumps/lat_1P.npz", "rb/res_boot_1.npz"}
        for dest, data in self.files.items():
            p = self.src(dest)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        self.build()

    def src(self, dest):
        g, rel = dest.split("/", 1)
        return (self.rpd if g == "rpd" else self.rb) / rel

    def build(self, mutate=None):
        groups = {"rpd": {"source": {"kind": "pscratch-files"}, "members": []},
                  "rb": {"source": {"kind": "pscratch-files"}, "members": []}}
        for dest, data in self.files.items():
            pin = dest in self.pinned
            groups[dest.split("/")[0]]["members"].append(
                {"member": str(self.src(dest)), "dest": dest, "sha256": sha(data) if pin else None,
                 "bytes": len(data) if pin else None, "pin": "rec" if pin else "unpinned"})
        self.table = {"schema": "stage0fetch-run2/1", "dest_top": str(self.top), "quota_factor": 1.5,
                      "unpinned_budget": st.UNPINNED_BUDGET, "groups": groups}
        if mutate:
            mutate(self.table)
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "stage2.json").write_bytes(raw)
        self.spec = f"{self.d}/stage2.json:{sha(raw)}"

    def tearDown(self):
        unlock(self.d)
        shutil.rmtree(self.d)

    def argv(self, groups="rpd,rb"):
        return ["--table", self.spec, "--groups", groups, "--dest-top", str(self.top)]

    def receipt(self):
        return json.loads((self.top / "RECEIPT.json").read_text())

    def reset_top(self):
        unlock(self.top)
        shutil.rmtree(self.top)
        self.top.mkdir()

    def test_pass_stages_every_file_and_records_the_unpinned_digests(self):
        with unittest.mock.patch.object(os, "listdir", side_effect=AssertionError("listdir")), \
                unittest.mock.patch.object(os, "scandir", side_effect=AssertionError("scandir")):
            self.assertEqual(st.main(self.argv()), 0)         # cov2d: no directory is ever listed
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PASS", 8, 0))
        self.assertEqual(rec["unpinned_bytes"], sum(len(b) for d, b in self.files.items() if d not in self.pinned))
        for dest, data in self.files.items():
            self.assertEqual((self.top / dest).read_bytes(), data)
            self.assertEqual(stat.S_IMODE((self.top / dest).stat().st_mode), 0o444)
        members = {m["dest"]: m for g in ("rpd", "rb") for m in rec["groups"][g]["members"]}
        for dest, data in self.files.items():
            self.assertEqual((members[dest]["sha256"], members[dest]["bytes"]), (sha(data), len(data)))
            self.assertEqual(members[dest]["pinned"], dest in self.pinned)
            self.assertEqual(members[dest]["bytes_pinned"], len(data) if dest in self.pinned else None)
        self.assertEqual((self.top / "SHA256SUMS").read_text(),
                         "".join(f"{sha(b)}  {d}\n" for d, b in sorted(self.files.items())))
        self.assertNotIn("a3_dir_real", json.dumps(rec))

    def test_a_missing_or_off_pin_file_is_unstaged_and_the_run_is_partial(self):
        cases = (("an unpinned file missing", "rb/res_boot_2.npz", lambda p: p.unlink(), "MISSING"),
                 ("a pinned file off its pin", "rpd/dumps/lat_1A.npz",
                  lambda p: p.write_bytes(os.urandom(2000)), "not the pin"),
                 ("a pinned file of another size", "rb/res_boot_1.npz", lambda p: p.write_bytes(b"x"),
                  "not a regular file of 500 bytes"),
                 ("an unpinned file that is a link", "rpd/truth/truth_1A.npz",
                  lambda p: (p.unlink(), p.symlink_to(self.d / "MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz")),
                  "BAD"),
                 ("an unpinned fifo", "rb/res_boot_2.npz", lambda p: (p.unlink(), os.mkfifo(p)),
                  "not a regular file of at most"),
                 ("an unpinned directory that is a link", "rpd/unf/1A/rpd_1A_b-_j-.npz",
                  lambda p: (shutil.move(str(p.parent), str(self.d / "moved")), p.parent.symlink_to(self.d / "moved")),
                  "a link on its path"))
        for name, dest, change, reason in cases:
            with self.subTest(name=name):
                self.setUp()
                change(self.src(dest))
                self.assertEqual(st.main(self.argv()), 0)
                rec = self.receipt()
                unstaged = [u for g in ("rpd", "rb") for u in rec["groups"][g]["unstaged"]]
                self.assertEqual([u["dest"] for u in unstaged][:1], [dest])
                self.assertIn(reason, unstaged[0]["reason"])
                self.assertEqual(rec["verdict"], "PARTIAL")
                self.assertFalse((self.top / dest).exists())
                self.assertNotIn(dest, (self.top / "SHA256SUMS").read_text())
                self.assertEqual(rec["files"], 8 - len(unstaged))
                self.tearDown()
        self.setUp()

    def test_an_unpinned_file_over_the_file_cap_is_unstaged(self):
        with unittest.mock.patch.object(st, "MAX_UNPINNED_FILE", 400):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        over = sorted(d for d, b in self.files.items() if d not in self.pinned and len(b) > 400)
        unstaged = sorted(u["dest"] for g in ("rpd", "rb") for u in rec["groups"][g]["unstaged"])
        self.assertEqual(unstaged, over)
        self.assertNotIn("rpd/truth/truth_1A.npz", unstaged)       # exactly 400 bytes is within the cap
        self.assertEqual(rec["verdict"], "PARTIAL")

    def test_the_unpinned_budget_is_shared_by_both_groups(self):
        with unittest.mock.patch.object(st, "UNPINNED_BUDGET", 1000):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        staged = [m for g in ("rb", "rpd") for m in rec["groups"][g]["members"] if not m["pinned"]]
        self.assertLessEqual(sum(m["bytes"] for m in staged), 1000)
        self.assertEqual(rec["unpinned_bytes"], sum(m["bytes"] for m in staged))
        # rb first: res_boot_2 (510) fits, res_boot_100 (520) not; then rpd: 300 fits, 310 and 400 not
        self.assertEqual([m["dest"] for m in staged], ["rb/res_boot_2.npz", "rpd/unf/1A/rpd_1A_b-_j-.npz"])
        unstaged = [u for g in ("rb", "rpd") for u in rec["groups"][g]["unstaged"]]
        self.assertTrue(all("unpinned budget" in u["reason"] for u in unstaged))
        self.assertEqual(sorted(u["dest"] for u in unstaged),
                         ["rb/res_boot_100.npz", "rpd/truth/truth_1A.npz", "rpd/unf/1A/rpd_1A_b4101_j-.npz"])
        pinned = [m for g in ("rb", "rpd") for m in rec["groups"][g]["members"] if m["pinned"]]
        self.assertEqual(len(pinned), 3, "pinned files never count against the budget")

    def test_a_file_that_grows_while_copied_is_unstaged(self):
        dest = "rb/res_boot_2.npz"
        real_open = st.open_a3

        class Growing(io.BytesIO):
            def __init__(self, fd_file, data):
                super().__init__(data)
                self.f = fd_file

            def fileno(self):
                return self.f.fileno()

            def close(self):
                self.f.close()
                super().close()

        def fake(path):
            f = real_open(path)
            return Growing(f, f.read() + b"more") if path == str(self.src(dest)) else f
        with unittest.mock.patch.object(st, "open_a3", side_effect=fake):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        u = [u for u in rec["groups"]["rb"]["unstaged"]]
        self.assertEqual([x["dest"] for x in u], [dest])
        self.assertIn("grew past its size", u[0]["reason"])
        self.assertTrue((self.top / "rb/res_boot_2.REFUSED").exists() or (self.top / f"{dest[:-4]}.npz.REFUSED").exists())

    def test_an_unpinned_file_whose_reread_differs_is_unstaged(self):
        dest = "rpd/truth/truth_1A.npz"
        real = st.open_nofollow

        class Other(io.BytesIO):
            def __init__(self, f):
                super().__init__(os.urandom(len(f.read())))
                self.f = f

            def fileno(self):
                return self.f.fileno()

            def close(self):
                self.f.close()
                super().close()

        def fake(path):
            f = real(path)
            return Other(f) if path == str(self.top / dest) + ".partial" else f
        with unittest.mock.patch.object(st, "open_nofollow", side_effect=fake):
            self.assertEqual(st.main(self.argv()), 0)
        u = self.receipt()["groups"]["rpd"]["unstaged"]
        self.assertEqual([x["dest"] for x in u], [dest])
        self.assertIn("re-reads to", u[0]["reason"])

    def test_an_empty_unpinned_file_is_staged(self):
        self.src("rb/res_boot_2.npz").write_bytes(b"")
        self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        m = [x for x in rec["groups"]["rb"]["members"] if x["dest"] == "rb/res_boot_2.npz"][0]
        self.assertEqual((m["bytes"], m["sha256"], rec["verdict"]), (0, sha(b""), "PASS"))

    def test_table_validation(self):
        def m(t, dest):
            return next(x for g in t["groups"].values() for x in g["members"] if x["dest"] == dest)
        cases = (
            (lambda t: m(t, "rpd/dumps/lat_1A.npz").update(member=str(self.rpd / "dumps/lat_1H.npz")), "exact names"),
            (lambda t: m(t, "rpd/unf/1A/rpd_1A_b-_j-.npz").update(member=str(self.rpd / "unf/1A/rpd_1B_b-_j-.npz")),
             "exact names"),
            (lambda t: m(t, "rpd/unf/1A/rpd_1A_b4101_j-.npz").update(member=str(self.rpd / "unf/1A/rpd_1A_b41011_j-.npz")),
             "exact names"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(member=str(self.rb / "res_boot_101.npz")), "exact names"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(member=str(self.rb / "res_boot_0.npz")), "exact names"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(member=str(self.rb / "res_boot_02.npz")), "exact names"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(member=str(self.rb.parent / "of_inputs_5d.npz")),
             "must lie under"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(member=str(self.rpd / "truth/truth_1A.npz")), "must lie under"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(bytes=510), "no sha256 pin"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(sha256="0" * 64), "positive integer"),
            (lambda t: m(t, "rb/res_boot_1.npz").update(sha256=None), "no sha256 pin"),
            (lambda t: m(t, "rb/res_boot_2.npz").update(dest="rpd/res_boot_2.npz"), "must lie under rb/"),
            (lambda t: t.update(schema="stage0fetch/1"), "not a stage0fetch/1 table"),
            (lambda t: t["groups"].update(a3=t["groups"].pop("rb")), "not a stage0fetch/1 table"),
        )
        for mutate, msg in cases:
            with self.subTest(msg=msg):
                self.build(mutate)
                with self.assertRaisesRegex(st.Refused, msg):
                    st.load_table(self.spec)
        self.build()
        st.load_table(self.spec)

    def test_the_groups_must_be_the_runs(self):
        for groups in ("s0,a3", "rpd", "rpd,rb,s0", "rpd,a3"):
            with self.subTest(groups=groups):
                self.reset_top()
                self.assertEqual(st.main(self.argv(groups)), 2)
                self.assertFalse((self.top / "logs-stage").exists())
        self.reset_top()
        self.assertEqual(st.main(self.argv("rb,rpd")), 0)

    def test_the_real_directories_and_names(self):
        self.assertEqual(st.RPD_DIR, mk.RPD_DIR)
        self.assertEqual(st.RB_DIR, mk.RB_DIR)
        self.assertEqual(st.RPD_DIR, "/pscratch/sd/j/josephrb/fd-rpd-20261103/")
        self.assertEqual(st.RB_DIR, "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/boot_nd_5d/")
        self.assertEqual(st.PLAYLISTS, "(1A|1B|1C|1D|1E|1F|1G|1L|1M|1N|1O|1P)")
        self.assertEqual((st.MAX_UNPINNED_FILE, st.UNPINNED_BUDGET), (64 << 20, 2 << 30))
        table = json.loads((HERE / "tables/stage2.json").read_text())
        for g, gdir in (("rpd", st.RPD_DIR), ("rb", st.RB_DIR)):
            for x in table["groups"][g]["members"]:
                self.assertTrue(re.fullmatch(re.escape(gdir) + st.NAMES[g], x["member"]), x["member"])


def _an_unpinned_a3_member_is_refused(self):
    self.build(lambda t: t["groups"]["a3"]["members"][0].update(sha256=None, bytes=None))
    with self.assertRaisesRegex(st.Refused, "positive integer"):
        st.load_table(self.spec)


Stager.test_an_unpinned_a3_member_is_refused = _an_unpinned_a3_member_is_refused   # run 2's null pins are not a3's


class Generator2(unittest.TestCase):
    """make_tapestage.py's run-2 table, against the committed records."""

    @classmethod
    def setUpClass(cls):
        cls.table = json.loads((HERE / "tables/stage2.json").read_text())

    def test_the_committed_table_is_generated(self):
        self.assertEqual((HERE / "tables/stage2.json").read_bytes(), mk.table2_bytes())

    def test_groups_counts_and_pins(self):
        t = self.table
        self.assertEqual((t["schema"], t["dest_top"]), ("stage0fetch-run2/1", TOP2_REAL))
        rpd, rb = t["groups"]["rpd"]["members"], t["groups"]["rb"]["members"]
        self.assertEqual((len(rpd), len(rb)), (396, 100))
        tsv = (REPO / mk.RPD_TSV).read_bytes()
        self.assertEqual(sha(tsv), "bec325c8b088f66e992dede2d2e14803824223f0681b84d34da7e0a8c5a35d53")
        rows = [l.split("\t") for l in tsv.decode().splitlines()[1:]]
        self.assertEqual([m["member"] for m in rpd], [r[2] for r in rows])
        sums = (REPO / mk.RPD_SUMS).read_text()
        htar = (REPO / mk.RPD_HTARLOG).read_text()
        pinned = [m for m in rpd if m["sha256"]]
        self.assertEqual(len(pinned), 12)
        for m, r in zip(rpd, rows):
            if r[0] == "input":
                self.assertEqual(m["sha256"], r[1])
                self.assertIn(f"{m['sha256']}  {m['member']}\n", sums)
                self.assertIn(f"HTAR: v {m['member'][1:]}, {m['bytes']} bytes, ", htar)
            else:
                self.assertEqual((r[1], m["sha256"], m["bytes"]), ("-", None, None))
            self.assertEqual(m["dest"], "rpd/" + m["member"][len(mk.RPD_DIR):])
        self.assertEqual([m["member"] for m in rb], [f"{mk.RB_DIR}res_boot_{i}.npz" for i in range(1, 101)])
        self.assertEqual((rb[0]["sha256"], rb[0]["bytes"]),
                         ("5e1c42d2607171e90c798811f5a9e07439c88fe8a20779c60180333b3ab69930", 92051))
        self.assertTrue(all(m["sha256"] is None and m["bytes"] is None for m in rb[1:]))
        self.assertEqual(t["unpinned_budget"], st.UNPINNED_BUDGET)

    def test_the_run2_quota_need(self):
        login = (HERE / "login_tapestage.sh").read_text()
        need = int(re.search(r"^NEED_KIB_SUBMIT2=(\d+)$", login, re.M)[1])
        pinned = sum(m["bytes"] for g in self.table["groups"].values() for m in g["members"] if m["sha256"])
        self.assertEqual(need, math.ceil(1.5 * (pinned + st.UNPINNED_BUDGET) / 1024))
        spec = re.search(r'^TABLE2="([^"]+)"$', login, re.M)[1]
        self.assertEqual(spec, f"{REL}/tables/stage2.json:{sha((HERE / 'tables/stage2.json').read_bytes())}")
        block = re.search(r"^write_bound\(\) \{\ncat > \"\$1\" <<'SUMS'\n(.*?)\nSUMS\n\}$", login, re.S | re.M)[1]
        self.assertEqual([l.split("  ")[1] for l in block.splitlines()],
                         [f"{REL}/stage_tape.py", f"{REL}/sbatch_tapestage.sh", f"{REL}/tables/stage.json",
                          f"{REL}/tables/stage2.json", f"{REL}/tables/stage3.json", f"{REL}/tables/stage3h.json",
                          f"{REL}/tables/stage4.json"])
        conn = (HERE / "connect_tapestage.sh").read_text()
        self.assertIn(f'TABLE_SPEC2="{spec}"\n', conn)

    def test_the_rpd_row_counts_are_checked(self):
        d = Path(tempfile.mkdtemp(prefix="stage0fetch-gen2c-"))
        try:
            for rel in (mk.RPD_SUMS, mk.RPD_HTARLOG):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)
            lines = (REPO / mk.RPD_TSV).read_text().splitlines(keepends=True)
            for name, keep in (("an unfold row dropped", lines[:20] + lines[21:]),
                               ("a truth row dropped", lines[:-1]),
                               ("an unfold row doubled", lines + [lines[20]])):
                with self.subTest(name=name):
                    raw = "".join(keep).encode()
                    (d / mk.RPD_TSV).parent.mkdir(parents=True, exist_ok=True)
                    (d / mk.RPD_TSV).write_bytes(raw)
                    with unittest.mock.patch.object(mk, "REPO", d), \
                            unittest.mock.patch.object(mk, "RPD_TSV_SHA", sha(raw)):
                        with self.assertRaisesRegex(SystemExit, "is not 12 input \\+ 372 unfold \\+ 12 truth rows"):
                            mk.rpd_group()
        finally:
            shutil.rmtree(d)

    def test_a_drifted_rpd_record_is_caught(self):
        d = Path(tempfile.mkdtemp(prefix="stage0fetch-gen2-"))
        try:
            pkg = d / REL
            pkg.mkdir(parents=True)
            for f in HERE.iterdir():
                if f.is_file():
                    shutil.copy(f, pkg / f.name)
            shutil.copytree(HERE / "tables", pkg / "tables")
            for rel in ("docs/orchestration/fleet-power/render_power.py", "docs/orchestration/fleet-power/power_linux.sh",
                        "docs/orchestration/fleet-power/render_portable.py", "docs/orchestration/fleet-power/portable.sh",
                        "docs/orchestration/fleet-power/awake_linux.sh", "docs/orchestration/fleet-power/ledger_linux.sh", mk.INV, mk.PLOG, mk.MANIFEST, mk.PSCR, mk.A3, mk.HTARLOG, mk.HSUMS, mk.RPD_TSV, mk.RPD_SUMS,
                        mk.RPD_HTARLOG, mk.RB_SUMS, mk.RB_DECL, mk.G5_BUILD, mk.G5_SUMS, mk.A9_OUT, *mk.RECORDS4):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)
            run = lambda: subprocess.run([sys.executable, "-I", "-B", str(pkg / "make_tapestage.py"), "--check"],
                                         capture_output=True, text=True, timeout=120)
            self.assertEqual(run().returncode, 0)
            for rel, old, new, msg in (
                    (mk.RPD_TSV, "unfold\t-\t", "unfold\t" + "0" * 64 + "\t", "not ibu-chi's"),
                    (mk.RPD_SUMS, "ed08f44d", "ed08f44e", "not SHA256SUMS.rpd_dumps' row"),
                    (mk.RPD_HTARLOG, "dumps/lat_1A.npz, ", "dumps/lat_1A.npy, ", "or no size"),
                    (mk.RB_SUMS, "5e1c42d2", "5e1c42d3", "DECLARATION.md:62"),
                    (mk.RB_DECL, "| 92,051 |", "| 92,052 |", "DRIFT"),
                    (pkg.relative_to(d) / "stage_tape.py", "UNPINNED_BUDGET = 2147483648", "UNPINNED_BUDGET = 2 << 30",
                     "not a positive integer literal")):
                with self.subTest(rel=rel):
                    p = d / rel
                    text = p.read_text()
                    self.assertEqual(text.count(old), 1 if rel != mk.RPD_TSV else text.count(old))
                    p.write_text(text.replace(old, new, 1))
                    r = run()
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn(msg, r.stdout + r.stderr)
                    p.write_text(text)
            self.assertEqual(run().returncode, 0)
        finally:
            shutil.rmtree(d)


def syn_table2(root):
    """A small stage0fetch-run2/1 table and the bytes of each dest: one pinned and one unpinned file per group."""
    files = {"rpd/dumps/lat_1A.npz": b"\x93NUMPY lat " + os.urandom(900),
             "rpd/unf/1A/rpd_1A_b-_j-.npz": os.urandom(300), "rb/res_boot_1.npz": os.urandom(500),
             "rb/res_boot_2.npz": os.urandom(510)}
    pinned = {"rpd/dumps/lat_1A.npz", "rb/res_boot_1.npz"}
    groups = {g: {"source": {"kind": "pscratch-files"}, "members": []} for g in ("rpd", "rb")}
    for d, b in files.items():
        groups[d.split("/")[0]]["members"].append(
            {"member": f"{root}/{d}", "dest": d, "sha256": sha(b) if d in pinned else None,
             "bytes": len(b) if d in pinned else None, "pin": "x"})
    return {"schema": "stage0fetch-run2/1", "dest_top": "/x", "quota_factor": 1.5, "unpinned_budget": 1 << 30,
            "groups": groups}, files


def make_stream2(path, files, unstaged=(), sizes=None, verdict=None, sums=None, order=("RECEIPT.json", "SHA256SUMS"),
                 shas=None):
    """Run 2's send stream: RECEIPT.json (with each staged member's dest, sha256 and bytes, as the stager records them,
    and each group's unstaged list), SHA256SUMS, then each file. sizes overrides a member's recorded bytes, shas its
    recorded sha256; sums overrides the SHA256SUMS text."""
    sizes, shas = sizes or {}, shas or {}
    rec = {"verdict": verdict or ("PARTIAL" if unstaged else "PASS"),
           "groups": {g: {"members": [{"dest": d, "bytes": sizes.get(d, len(b)), "sha256": shas.get(d, sha(b))}
                                      for d, b in files.items() if d.split("/")[0] == g],
                          "unstaged": [{"dest": d, "reason": "MISSING"} for d in unstaged if d.split("/")[0] == g]}
                      for g in ("rpd", "rb")}}
    small = {"RECEIPT.json": (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode(),
             "SHA256SUMS": (sums if sums is not None else
                            "".join(f"{sha(b)}  {d}\n" for d, b in sorted(files.items()))).encode()}
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as tf:
        def add(name, data):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        for name in order:
            if name in small:
                add(name, small[name])
        for d, b in files.items():
            add(d, b)
        for name in small:
            if name not in order:
                add(name, small[name])


class Recv2(unittest.TestCase):
    """recv_stage0.py on run-2 streams: pinned files against the table, unpinned ones against the stager's record."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-recv2-")).resolve()
        self.addCleanup(scrub, self.d)
        self.table, self.files = syn_table2(self.d / "src")
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "t.json").write_bytes(raw)
        self.spec = f"{self.d}/t.json:{sha(raw)}"
        (self.d / "dest").mkdir(mode=0o700)
        (self.d / "dest/rpd").mkdir()
        (self.d / "dest/rb").mkdir()
        (self.d / "out").mkdir()
        self.stream = self.d / "stream.tar"

    def tearDown(self):
        unlock(self.d)
        for root, _, fs in os.walk(self.d):
            for f in fs:
                os.chmod(os.path.join(root, f), 0o644)
        shutil.rmtree(self.d)

    def recv(self, dests=None):
        dests = dests or ["--dest-rpd", str(self.d / "dest/rpd"), "--dest-rb", str(self.d / "dest/rb")]
        with open(self.stream, "rb") as fh:
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", self.spec, *dests,
                                "--out", str(self.d / "out")], stdin=fh, capture_output=True, text=True, timeout=60)
        rec = json.loads((self.d / "out/recv.json").read_text()) if (self.d / "out/recv.json").exists() else None
        return r, rec

    def test_pass_checks_pinned_files_and_records_unpinned_ones(self):
        make_stream2(self.stream, self.files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 4))
        got = {x["dest"]: x for x in rec["received"]}
        for d, b in self.files.items():
            g, rel = d.split("/", 1)
            self.assertEqual((self.d / "dest" / g / rel).read_bytes(), b)
            self.assertEqual(got[d]["sha256"], sha(b))
            self.assertEqual(got[d].get("pinned", True), d in ("rpd/dumps/lat_1A.npz", "rb/res_boot_1.npz"))
        self.assertEqual(rec["missing"], {"rpd": [], "rb": []})

    def test_an_unpinned_file_off_the_stagers_record_is_bad(self):
        for name, kw in (("another sha256 in the stager's record (receipt and SHA256SUMS agree)", lambda f: {
                             "shas": {"rb/res_boot_2.npz": "0" * 64}, "sums": "".join(
                             f"{sha(b) if d != 'rb/res_boot_2.npz' else '0' * 64}  {d}\n" for d, b in sorted(f.items()))}),
                         ("another size in the receipt", lambda f: {"sizes": {"rb/res_boot_2.npz": 509}})):
            with self.subTest(name=name):
                self.setUp()
                make_stream2(self.stream, self.files, **kw(self.files))
                r, rec = self.recv()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual([b["dest"] for b in rec["bad"]], ["rb/res_boot_2.npz"])
                self.assertFalse(rec["bad"][0]["pinned"])
                self.assertTrue((self.d / "dest/rb/res_boot_2.npz.REFUSED").exists())
                self.tearDown()
        self.setUp()

    def test_the_receipts_size_must_be_a_non_negative_integer(self):
        for size in (True, "510", -1, None):
            with self.subTest(size=size):
                self.setUp()
                make_stream2(self.stream, self.files, sizes={"rb/res_boot_2.npz": size})
                r, rec = self.recv()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("is not a non-negative integer", rec["reason"])
                self.tearDown()
        self.setUp()
        files = dict(self.files, **{"rb/res_boot_2.npz": b""})
        make_stream2(self.stream, files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_pinned_file_off_its_pin_is_bad_even_if_the_stager_agrees(self):
        files = dict(self.files)
        files["rb/res_boot_1.npz"] = os.urandom(500)
        make_stream2(self.stream, files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual([b["dest"] for b in rec["bad"]], ["rb/res_boot_1.npz"])

    def test_an_unpinned_file_before_the_record_stops(self):
        make_stream2(self.stream, self.files, order=("RECEIPT.json",))
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("arrived before RECEIPT.json and SHA256SUMS", rec["reason"])

    def test_an_unpinned_file_absent_from_the_record_stops(self):
        make_stream2(self.stream, self.files, sums="".join(
            f"{sha(b)}  {d}\n" for d, b in sorted(self.files.items()) if d != "rpd/unf/1A/rpd_1A_b-_j-.npz"))
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("not in the stream's SHA256SUMS and RECEIPT.json", rec["reason"])

    def test_missing_files_pass_as_partial_only_when_the_stager_listed_them(self):
        def without(dest):
            self.setUp()                                  # new table and bytes: take the files from them
            return {d: b for d, b in self.files.items() if d != dest}
        for g, dest in (("rb", "rb/res_boot_2.npz"), ("rpd", "rpd/dumps/lat_1A.npz")):
            with self.subTest(dest=dest):
                files = without(dest)
                make_stream2(self.stream, files, unstaged=[dest])
                r, rec = self.recv()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual((rec["verdict"], rec["missing"][g]), ("PARTIAL", [dest]))
                self.tearDown()
                files = without(dest)
                make_stream2(self.stream, files)                 # not listed by the stager
                r, rec = self.recv()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(f"the {g} files missing here", rec["reason"])
                self.tearDown()
                files = without(dest)
                make_stream2(self.stream, files, unstaged=[dest], verdict="PASS")
                r, rec = self.recv()
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("is not PARTIAL", rec["reason"])
                self.tearDown()
        self.setUp()

    def test_the_destinations_must_be_the_runs(self):
        make_stream2(self.stream, self.files)
        (self.d / "dest/s0").mkdir()
        (self.d / "dest/a3").mkdir()
        for dests in (["--dest-s0", str(self.d / "dest/s0"), "--dest-a3", str(self.d / "dest/a3")],
                      ["--dest-rpd", str(self.d / "dest/rpd")],
                      ["--dest-rpd", str(self.d / "dest/rpd"), "--dest-rb", str(self.d / "dest/rb"),
                       "--dest-s0", str(self.d / "dest/s0")],
                      ["--dest-rpd", str(self.d / "dest/rpd"), "--dest-rb", str(self.d / "dest/rpd")]):
            with self.subTest(dests=dests):
                for p in (self.d / "out").iterdir():
                    p.unlink()
                r, rec = self.recv(dests)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(rec["files"], 0)

    def test_a_run1_stream_with_run2_destinations_stops(self):
        t1, files1 = syn_table(self.d / "a3src")
        raw = (json.dumps(t1, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "t.json").write_bytes(raw)
        self.spec = f"{self.d}/t.json:{sha(raw)}"
        make_stream(self.stream, t1, files1)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("needs exactly --dest-s0 and --dest-a3", rec["reason"])


class Send2(unittest.TestCase):
    """send_stage0.sh send2: run 2's TOP and groups."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-send2-")).resolve()
        self.top = self.d / "top2"
        (self.top / "rpd/unf/1A").mkdir(parents=True)
        (self.top / "rb").mkdir(parents=True)
        (self.top / "rpd/unf/1A/rpd_1A_b-_j-.npz").write_bytes(b"rpd")
        (self.top / "rb/res_boot_1.npz").write_bytes(b"rb")
        (self.top / "SHA256SUMS").write_text(f"{sha(b'rb')}  rb/res_boot_1.npz\n{sha(b'rpd')}  rpd/unf/1A/rpd_1A_b-_j-.npz\n")
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": "PASS"}, indent=1) + "\n")
        src = (HERE / "send_stage0.sh").read_text()
        self.assertEqual(src.count(f"TOP2={TOP2_REAL}\n"), 1)
        self.script = self.d / "send.sh"
        self.script.write_text(src.replace(f"TOP2={TOP2_REAL}\n", f"TOP2={self.top}\n", 1))

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_send(self, *args):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1"))

    def test_send2_sends_run2s_tree(self):
        r = self.run_send("send2")
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
            self.assertEqual([i.name for i in tf], ["RECEIPT.json", "SHA256SUMS", "rb/res_boot_1.npz",
                                                    "rpd/unf/1A/rpd_1A_b-_j-.npz"])
        r = self.run_send("send")
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(f"no {TOP_REAL}".encode(), r.stderr)

    def test_send2_refuses_a_run1_row_and_a_missing_group(self):
        (self.top / "s0").mkdir()
        (self.top / "s0/x.npz").write_bytes(b"s0")
        with open(self.top / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(b's0')}  s0/x.npz\n")
        r = self.run_send("send2")
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"malformed row", r.stderr)
        shutil.rmtree(self.top / "rb")
        r = self.run_send("send2")
        self.assertIn(b"rb is missing or a link", r.stderr)
        for args in (("send5",), ("send2", "x"), ()):
            self.assertEqual(self.run_send(*args).returncode, 2)


class Login2(unittest.TestCase):
    """login_tapestage.sh submit2: run 2's TOP, table, bound rows and quota gate."""
    M = Login.M
    tearDown, calls, sbatch_line = Login.tearDown, Login.calls, Login.sbatch_line

    def setUp(self):
        Login.setUp(self)
        src = self.script.read_text()
        self.top2 = self.d / "ps/ensemble-stage0fetch2r-20261213"
        self.assertEqual(src.count(f"TOP2={TOP2_REAL}\n"), 1)
        self.script.write_text(src.replace(f"TOP2={TOP2_REAL}\n", f"TOP2={self.top2}\n", 1))
        block = re.search(r"^write_bound\(\) \{\ncat > \"\$1\" <<'SUMS'\n(.*?)\nSUMS\n", src, re.S | re.M)[1]
        for line in block.splitlines():
            r = line.split("  ", 1)[1]
            (self.clone_src / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.clone_src / r)

    def go2(self, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", GIT_DIR="/nonexistent-inherited",
                 T_WK=str(self.top2 / "work"), **env)
        return subprocess.run(["bash", str(self.script), self.M, "submit2"], capture_output=True, text=True, env=e,
                              timeout=120)

    def test_submit2(self):
        r = self.go2()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit2 job=101", r.stdout)
        src = self.script.read_text()
        need = int(re.search(r"^NEED_KIB_SUBMIT2=(\d+)$", src, re.M)[1])
        self.assertIn(f"need_kib={need} ", r.stdout)
        self.assertFalse(self.top.exists(), "run 1's TOP is untouched")
        wk = self.top2 / "work"
        spec = re.search(r'^TABLE2="([^"]+)"$', src, re.M)[1]
        self.assertEqual(self.sbatch_line(),
                         f"sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue -t 01:00:00 "
                         f"-J enss0_fetch --chdir {wk} -o {wk}/logs/%x_%j.out -e {wk}/logs/%x_%j.err "
                         f"{wk}/sbatch_tapestage.sh {self.top2} {self.M} submit2 {spec} "
                         f"{sha((HERE / 'stage_tape.py').read_bytes())} {sha((HERE / 'sbatch_tapestage.sh').read_bytes())}")
        bound = (wk / "bound.sha256").read_text()
        self.assertEqual([l.split("  ")[1] for l in bound.splitlines()],
                         [f"{REL}/stage_tape.py", f"{REL}/sbatch_tapestage.sh", f"{REL}/tables/stage2.json"])

    def test_submit2_quota_gate_uses_the_run2_need(self):
        src = self.script.read_text()
        need2 = int(re.search(r"^NEED_KIB_SUBMIT2=(\d+)$", src, re.M)[1])
        lim = 21474836480
        r = self.go2(T_LFS=f"/pscratch {lim - need2 + 1} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(f"is under {need2}", r.stdout)
        r = self.go2(T_LFS=f"/pscratch {lim - need2} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_submit2_refuses_when_its_top_exists(self):
        self.top2.mkdir()
        r = self.go2()
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"STOP {self.top2} exists", r.stdout)


class Job2(unittest.TestCase):
    """sbatch_tapestage.sh submit2: run 2's TOP, its table and groups rb,rpd."""
    M = Job.M
    tearDown, go, py_calls = Job.tearDown, Job.go, Job.py_calls

    def setUp(self):
        Job.setUp(self)
        login = (HERE / "login_tapestage.sh").read_text()
        block = re.search(r"^write_bound\(\) \{\ncat > \"\$1\" <<'SUMS'\n(.*?)\nSUMS\n", login, re.S | re.M)[1]
        rows = [l.split("  ", 1) for l in block.splitlines()]
        for _, r in rows:
            (self.w / r).parent.mkdir(parents=True, exist_ok=True)
            if not r.endswith("/sbatch_tapestage.sh"):
                shutil.copy(REPO / r, self.w / r)
        src = self.job.read_text()
        top2 = "/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213"
        self.assertEqual(src.count(f'[ "$TOP" = {top2} ]'), 1)
        src = src.replace(f'[ "$TOP" = {top2} ]', f'[ "$TOP" = {self.top} ]', 1)
        src = src.replace(f'[ "$TOP" = {self.top} ] || stop "TOP is not this package\'s" ;;',
                          f'[ "$TOP" = /nowhere ] || stop "TOP is not this package\'s" ;;', 1)
        self.job.write_text(src)
        self.jsha = sha(src.encode())
        (self.w / REL / "sbatch_tapestage.sh").write_text(src)
        self.spec2 = re.search(r'^TABLE2="([^"]+)"$', login, re.M)[1]
        rows = [(self.jsha if b.endswith("/sbatch_tapestage.sh") else a, b) for a, b in rows
                if "/tables/" not in b or b.endswith("/tables/stage2.json")]  # the login leaves run 2's 3 rows
        (self.top / "work/bound.sha256").write_text("".join(f"{a}  {b}\n" for a, b in rows))

    def test_submit2_runs_the_stager_on_run2s_groups(self):
        r = self.go(str(self.top), self.M, "submit2", self.spec2, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.py_calls(), [f"py -I -B -u {self.top}/work/stage_tape.py --table {self.w}/{self.spec2} "
                                           f"--groups rb,rpd --dest-top {self.top} --hsi {self.d}/bin/hsi"])

    def test_submit2_refuses_another_top(self):
        r = self.go(str(self.d / "elsewhere"), self.M, "submit2", self.spec2, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("TOP is not this package's run-2 TOP", r.stdout)
        self.assertEqual(self.py_calls(), [])

    def test_submit2_refuses_run1s_table_and_run1s_top(self):
        r = self.go(str(self.top), self.M, "submit2", self.spec, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("tables/stage2.json:<sha256>", r.stdout)
        r = self.go(str(self.top), self.M, "submit", self.spec, self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("TOP is not this package's", r.stdout)
        self.assertEqual(self.py_calls(), [])


class Fetch2(unittest.TestCase):
    """fetch_tapestage.sh fetch2: run 2's TOP."""
    setUp, tearDown = Fetch.setUp, Fetch.tearDown

    def test_fetch2_reads_run2s_top_only(self):
        src = self.script.read_text()
        top2 = self.d / "top2"
        (top2 / "work").mkdir(parents=True)
        (top2 / "RECEIPT.json").write_text('{"verdict": "RUN2"}\n')
        self.assertEqual(src.count(f"TOP2={TOP2_REAL}\n"), 1)
        self.script.write_text(src.replace(f"TOP2={TOP2_REAL}\n", f"TOP2={top2}\n", 1))
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])
        r = subprocess.run(["bash", str(self.script), "fetch2"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('{"verdict": "RUN2"}', r.stdout)
        self.assertNotIn("data_b21_j121", r.stdout)
        r = subprocess.run(["bash", str(self.script), "fetch5"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 2)


class Launcher2(unittest.TestCase):
    """connect_tapestage.sh submit2 / fetch2."""
    M = Launcher.M
    setUp, tearDown, go = Launcher.setUp, Launcher.tearDown, Launcher.go

    def test_both_runs_check_the_one_bound_block(self):
        r = self.go("submit2", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("blinding: 5 bound table files", r.stdout)
        self.assertIn("pins: the 7 bound files are their blobs at M", r.stdout)
        r = self.go("submit2", self.M, T_CHANGED=f"{REL}/tables/stage2.json")
        self.assertEqual(r.returncode, 7, r.stdout)                 # stage2.json at M is run 2's bound blob
        self.assertIn(f"pins: {REL}/tables/stage2.json at M is ", r.stdout)
        r = self.go("submit", self.M, T_CHANGED=f"{REL}/tables/stage2.json")
        self.assertEqual(r.returncode, 7, r.stdout)                 # ONE block: run 1 checks run 2's table too
        self.assertIn(f"pins: {REL}/tables/stage2.json at M is ", r.stdout)
        r = self.go("submit", self.M)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"bash -s {self.M} submit\n", (self.d / "ssh.log").read_text() + "\n")
        r = self.go("submit2", self.M)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith(f"bash -s {self.M} submit2"))
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_tapestage.sh").read_bytes())
        out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith("submit2-")]
        self.assertEqual(len(out), 1)

    def use_synthetic_table2(self):
        table, files = syn_table2("/src")
        raw = (json.dumps(table, indent=1, sort_keys=True) + "\n").encode()
        rel = f"{REL}/tables/syn2.json"
        (self.d / "repo" / rel).write_bytes(raw)
        c = (self.pkg / "connect_tapestage.sh").read_text()
        c, n = re.subn(r'^TABLE_SPEC2=".*"$', lambda _: f'TABLE_SPEC2="{rel}:{sha(raw)}"', c, flags=re.M)
        self.assertEqual(n, 1)
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        return table, files

    def test_fetch2_sends_fetch2_then_send2_into_run2s_destinations(self):
        table, files = self.use_synthetic_table2()
        stream = self.d / "stream.tar"
        make_stream2(stream, files)
        (self.d / "dest/stage0/keep").write_text("run 1's destination is not run 2's")
        r = self.go("fetch2", T_SEND=str(stream))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        calls = (self.d / "ssh.log").read_text().splitlines()
        self.assertTrue(calls[-2].endswith("bash -s fetch2"), calls[-2])
        self.assertTrue(calls[-1].endswith(" exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 "
                                           "/usr/bin/nice -n 19 /bin/bash --noprofile --norc -s send2"), calls[-1])
        out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith("fetch2-")][-1]
        rec = json.loads((out / "recv.json").read_text())
        self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 4))
        for dest, data in files.items():
            g, rel = dest.split("/", 1)
            self.assertEqual((self.d / "dest" / g / rel).read_bytes(), data)
        self.assertEqual(sorted(p.name for p in (self.d / "dest/a3").iterdir()), [])

    def test_fetch2_refuses_a_nonempty_run2_destination(self):
        self.use_synthetic_table2()
        (self.d / "dest/rb/x").write_text("x")
        r = self.go("fetch2", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("dest/rb is not empty", r.stdout)
        (self.d / "dest/rb/x").unlink()
        (self.d / "dest/a3/x").write_text("run 1's destination may hold files")
        r = self.go("fetch2", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.go("fetch", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)


class Stager2Read3(unittest.TestCase):
    """Read 3 (codex-school2, 2026-12-12) on the stager: M1 (no copy past its size; refused unpinned bytes are
    charged), M2 (A3_ROOT reached without links but a listed namespace alias; hard links refused before an open),
    M4's producer side (a run that stages nothing writes an empty SHA256SUMS and PARTIAL)."""
    setUp, tearDown, src, build, argv, receipt, reset_top = (Stager2.setUp, Stager2.tearDown, Stager2.src,
                                                             Stager2.build, Stager2.argv, Stager2.receipt,
                                                             Stager2.reset_top)

    def unstaged(self, rec):
        return {u["dest"]: u["reason"] for g in ("rpd", "rb") for u in rec["groups"][g]["unstaged"]}

    def test_a_growing_copy_is_never_written_past_its_size(self):
        dest = "rb/res_boot_2.npz"                                         # unpinned, 510 bytes at its fstat
        real_open = st.open_a3

        class Growing(io.BytesIO):
            def __init__(self, f, data):
                super().__init__(data)
                self.f = f

            def fileno(self):
                return self.f.fileno()

            def close(self):
                self.f.close()
                super().close()

        def fake(path):
            f = real_open(path)
            return Growing(f, f.read() + b"more") if path == str(self.src(dest)) else f
        with unittest.mock.patch.object(st, "open_a3", side_effect=fake):
            self.assertEqual(st.main(self.argv()), 0)
        self.assertIn("grew past its size 510", self.unstaged(self.receipt())[dest])
        refused = self.top / "rb/res_boot_2.npz.REFUSED"
        self.assertTrue(refused.exists())
        self.assertLessEqual(refused.stat().st_size, 510, "no byte past the fstat size is ever written")

    def test_refused_unpinned_copies_are_charged_to_the_budget(self):
        dest = "rb/res_boot_2.npz"                                         # unpinned, 510 bytes: copied, then refused
        real = st.open_nofollow

        def other(path):
            f = real(path)
            if path.endswith("res_boot_2.npz.partial"):
                data = f.read()
                f.close()
                return io.BytesIO(bytes(255 - x for x in data))            # its re-read differs: refused
            return f
        budget = 1340
        with unittest.mock.patch.object(st, "open_nofollow", side_effect=other), \
                unittest.mock.patch.object(st, "UNPINNED_BUDGET", budget):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertIn(dest, self.unstaged(rec))
        refused = self.top / "rb/res_boot_2.npz.REFUSED"
        self.assertEqual(refused.stat().st_size, 510)
        self.assertEqual(rec["unpinned_refused_bytes"], 510)
        staged = [m for g in ("rb", "rpd") for m in rec["groups"][g]["members"] if not m["pinned"]]
        self.assertEqual(rec["unpinned_bytes"], sum(m["bytes"] for m in staged))
        on_disk = sum((self.top / m["dest"]).stat().st_size for m in staged) + refused.stat().st_size
        self.assertLessEqual(on_disk, budget, "unpinned bytes left on disk, staged or .REFUSED, stay in the budget")
        # charged: 510 refused leaves 830; res_boot_100 (520) and rpd_1A_b- (300) fit, then nothing else
        self.assertEqual(sorted(m["dest"] for m in staged), ["rb/res_boot_100.npz", "rpd/unf/1A/rpd_1A_b-_j-.npz"])

    def test_a_hard_linked_source_is_unstaged_without_being_opened(self):
        protected = self.d / "MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
        for dest in ("rb/res_boot_2.npz", "rb/res_boot_1.npz"):            # unpinned and pinned
            self.src(dest).unlink()
            os.link(protected, self.src(dest))
        opened = []
        real_open = os.open

        def recording(path, flags, *a, **kw):
            opened.append(os.path.basename(str(path)))
            return real_open(path, flags, *a, **kw)
        with unittest.mock.patch.object(st.os, "open", recording):
            self.assertEqual(st.main(self.argv()), 0)
        u = self.unstaged(self.receipt())
        for dest in ("rb/res_boot_2.npz", "rb/res_boot_1.npz"):
            self.assertIn("BAD: a hard link (3 names)", u[dest])
            self.assertNotIn(os.path.basename(dest), opened, "refused from its lstat, never opened")
        self.assertIn("res_boot_100.npz", opened)

    def test_a_source_replaced_between_its_lstat_and_its_open_is_unstaged(self):
        dest = "rb/res_boot_2.npz"
        (self.d / "other.npz").write_bytes(os.urandom(510))
        real_stat = os.stat
        done = []

        def swapping(path, *a, **kw):
            out = real_stat(path, *a, **kw)
            if path == "res_boot_2.npz" and not done:
                os.replace(self.d / "other.npz", self.src(dest))            # another inode, one name, same size
                done.append(1)
            return out
        with unittest.mock.patch.object(st.os, "stat", swapping):
            self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(done, [1])
        self.assertIn("replaced or given another name", self.unstaged(self.receipt())[dest])

    def test_the_root_must_resolve_to_a_listed_namespace(self):
        self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(self.receipt()["a3_root_real"], str(self.d))
        self.reset_top()
        with unittest.mock.patch.object(st, "A3_ROOT_REAL", ("/pscratch/sd/j/josephrb",)):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"]), ("PARTIAL", 0))
        self.assertTrue(all("resolves to" in r for r in self.unstaged(rec).values()))
        self.assertEqual(len(self.unstaged(rec)), len(self.files))

    def test_the_root_is_walked_from_slash_without_following_a_link(self):
        # a component of the real path swapped for a link after realpath read it: the walk must not follow it
        alias = self.d.parent / (self.d.name + "-alias")
        os.symlink(self.d, alias)
        self.addCleanup(os.unlink, alias)
        real_rp = os.path.realpath

        def rp(p, *a, **kw):
            return str(alias) if p == st.A3_ROOT else real_rp(p, *a, **kw)
        with unittest.mock.patch.object(st, "A3_ROOT_REAL", (str(alias),)), \
                unittest.mock.patch.object(st.os.path, "realpath", rp):
            self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"]), ("PARTIAL", 0))
        self.assertTrue(all("a link on its path" in r for r in self.unstaged(rec).values()), self.unstaged(rec))

    def test_a_run_that_stages_nothing_writes_an_empty_sums_and_partial(self):
        for dest in self.files:
            self.src(dest).unlink()
        self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PARTIAL", 0, len(self.files)))
        self.assertEqual((self.top / "SHA256SUMS").read_bytes(), b"")
        self.assertTrue((self.top / "rpd").is_dir() and (self.top / "rb").is_dir(), "send2 needs both group dirs")


class Recv2Read3(unittest.TestCase):
    """Read 3 on the receiver: B2 (the receipt's digest and the SHA256SUMS row must agree) and M4 (a zero-file
    PARTIAL is received as PARTIAL)."""
    setUp, tearDown, recv = Recv2.setUp, Recv2.tearDown, Recv2.recv

    def test_an_unpinned_file_substituted_with_its_sums_row_rewritten_stops(self):
        files = dict(self.files, **{"rb/res_boot_2.npz": os.urandom(510)})      # other bytes, the same length
        make_stream2(self.stream, files, shas={"rb/res_boot_2.npz": sha(self.files["rb/res_boot_2.npz"])})
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn("rb/res_boot_2.npz: RECEIPT.json records sha256", rec["reason"])
        self.assertFalse((self.d / "dest/rb/res_boot_2.npz").exists())

    def test_a_pinned_only_stream_with_a_disagreeing_receipt_digest_stops(self):
        # read 4: every unpinned file unstaged, so no unpinned payload triggers the check; it must run anyway
        for bad in (True, False):                                           # False: the control, a PARTIAL
            with self.subTest(bad=bad):
                self.tearDown()
                self.setUp()                                                # new files, new pins
                pinned = {d: b for d, b in self.files.items() if d in ("rpd/dumps/lat_1A.npz", "rb/res_boot_1.npz")}
                make_stream2(self.stream, pinned, unstaged=sorted(set(self.files) - set(pinned)),
                             shas={"rb/res_boot_1.npz": "0" * 64} if bad else None)
                r, rec = self.recv()
                if bad:
                    self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                    self.assertIn("rb/res_boot_1.npz: RECEIPT.json records sha256", rec["reason"])
                else:
                    self.assertEqual((r.returncode, rec["verdict"]), (0, "PARTIAL"), r.stdout)

    def test_a_run_that_staged_nothing_is_received_as_partial(self):
        make_stream2(self.stream, {}, unstaged=sorted(self.files), sums="")
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((rec["verdict"], rec["files"]), ("PARTIAL", 0))
        self.assertEqual(rec["remote_unstaged"], sorted(self.files))


class Send2Read3(unittest.TestCase):
    """Read 3 on send2 (M4): an EMPTY SHA256SUMS is sent under a PARTIAL receipt only."""
    setUp, tearDown, run_send = Send2.setUp, Send2.tearDown, Send2.run_send

    def empty(self, verdict, sums=""):
        for p in (self.top / "rpd/unf/1A/rpd_1A_b-_j-.npz", self.top / "rb/res_boot_1.npz"):
            p.unlink()
        (self.top / "SHA256SUMS").write_text(sums)
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": verdict}, indent=1) + "\n")

    def test_an_empty_sha256sums_under_partial_sends_the_receipt_and_the_sums(self):
        self.empty("PARTIAL")
        r = self.run_send("send2")
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
            got = [(i.name, i.size) for i in tf]
        self.assertEqual([n for n, _ in got], ["RECEIPT.json", "SHA256SUMS"])
        self.assertEqual(dict(got)["SHA256SUMS"], 0)

    def test_an_empty_sha256sums_under_pass_refuses(self):
        self.empty("PASS")
        r = self.run_send("send2")
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"SHA256SUMS is empty and the receipt is not PARTIAL", r.stderr)

    def test_a_sha256sums_of_blank_lines_refuses(self):
        self.empty("PARTIAL", sums="\n\n")
        r = self.run_send("send2")
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn(b"SHA256SUMS holds only blank lines", r.stderr)


class LoginRead3(unittest.TestCase):
    """Read 3 on the login: B1 (squeue is read again after sbatch, before the release: another unended enss0_* job
    cancels this one, never released) and B3 (git status reads no directory for untracked files)."""
    M = Login.M
    setUp, tearDown, calls, go = Login.setUp, Login.tearDown, Login.calls, Login.go

    def race_squeue(self):
        # before sbatch: an empty queue (both submits pass the first check); after it: this job, and T_RACE if set
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; [ -e "$T_WK/job.jobid" ] || exit 0; '
                                   f'echo "101 PENDING enss0_fetch"; [ -n "${{T_RACE:-}}" ] && echo "$T_RACE"; exit 0')

    def test_another_unended_job_at_the_recheck_cancels_this_one(self):
        self.race_squeue()
        for race in ("202 PENDING enss0_fetch", "202 RUNNING enss0_fetch", "202 PENDING enss0_other"):
            with self.subTest(race=race):
                r = self.go("submit", T_RACE=race)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("another enss0_* job is not ended at the re-check before release", r.stdout)
                calls = self.calls()
                self.assertIn("scancel 101", calls)
                self.assertNotIn("scontrol release", calls)
                self.assertEqual(calls.count("squeue --all --me -h -t all"), 2)
                shutil.rmtree(self.top)
                self.log.unlink()

    def test_this_job_and_ended_jobs_pass_the_recheck(self):
        self.race_squeue()
        for race in (None, "202 COMPLETED enss0_fetch", "202 RUNNING other_job"):
            with self.subTest(race=race):
                r = self.go("submit", **({"T_RACE": race} if race else {}))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                calls = self.calls()
                second = calls.index("squeue", calls.index("sbatch"))
                self.assertLess(second, calls.index("scontrol release 101"), "the re-check precedes the release")
                self.assertIn("squeue before release: [101 PENDING enss0_fetch", r.stdout)
                shutil.rmtree(self.top)
                self.log.unlink()

    def test_a_failed_squeue_at_the_recheck_cancels_this_one(self):
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; [ -e "$T_WK/job.jobid" ] && exit 1; exit 0')
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("squeue (the re-check before release) failed", r.stdout)
        self.assertIn("scancel 101", self.calls())
        self.assertNotIn("scontrol release", self.calls())

    def test_a_held_lock_refuses_before_any_squeue_and_is_left_alone(self):
        # read 4: the other mode's submit is between its squeue and its release (its TOP does not exclude this one)
        self.lock.mkdir()
        for mode in ("submit", "submit2"):
            with self.subTest(mode=mode):
                r = self.go(mode)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(f"STOP {self.lock} exists: another submit", r.stdout)
                self.assertNotIn("squeue", self.calls())
                self.assertNotIn("sbatch", self.calls())
                self.assertFalse(self.top.exists())
                self.assertTrue(self.lock.is_dir(), "a refusal never removes another submit's lock")

    def test_the_lock_is_held_from_the_first_squeue_to_the_release_and_dropped_at_a_stop(self):
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; [ -d {self.lock} ] && echo lock-held >> {self.log}; '
                                   f'[ -n "${{T_QUEUED:-}}" ] && echo "1 RUNNING $T_QUEUED"; exit 0')
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls().count("lock-held"), 2, "both squeue reads inside the lock")
        self.assertTrue(self.lock.is_dir(), "read 5: at a PASS the login hands the lock to the job (it does not drop it)")
        shutil.rmtree(self.lock)                                        # the job's end
        shutil.rmtree(self.top)
        self.log.unlink()
        r = self.go("submit", T_QUEUED="enss0_fetch")                      # a STOP after the lock was taken
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse(self.lock.exists(), "dropped at a STOP too")

    def test_squeue_reads_every_partition(self):
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sq = [l for l in self.calls().splitlines() if l.startswith("squeue ")]
        self.assertEqual(len(sq), 2)
        self.assertTrue(all(l.startswith("squeue --all --me -h -t all -o ") for l in sq), sq)

    def test_padded_or_tab_separated_rows_are_read(self):
        for row in ("  202 PENDING enss0_fetch", "202\tPENDING\tenss0_fetch", " \t202  RUNNING   enss0_x y"):
            with self.subTest(row=row):
                fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; [ -e "$T_WK/job.jobid" ] || exit 0; '
                                           f'printf "101 PENDING enss0_fetch\\n{row}\\n"; exit 0')
                r = self.go("submit")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("another enss0_* job is not ended at the re-check", r.stdout)
                self.assertNotIn("scontrol release", self.calls())
                shutil.rmtree(self.top)
                self.log.unlink()

    def test_git_status_reads_no_untracked_files(self):
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        st_calls = [l for l in self.calls().splitlines() if l.startswith("git ") and " status " in l]
        self.assertEqual(len(st_calls), 1)
        self.assertTrue(st_calls[0].endswith(" status --porcelain --untracked-files=no"), st_calls[0])


class Login2Read3(unittest.TestCase):
    """B1 for submit2 (the mode whose TOP does not exclude run 1's)."""
    M = Login.M
    setUp, tearDown, calls, go2, race_squeue = (Login2.setUp, Login2.tearDown, Login.calls, Login2.go2,
                                                LoginRead3.race_squeue)

    def test_a_run1_job_queued_at_the_recheck_cancels_submit2(self):
        self.race_squeue()
        r = self.go2(T_RACE="202 PENDING enss0_fetch")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("another enss0_* job is not ended at the re-check before release", r.stdout)
        self.assertIn("scancel 101", self.calls())
        self.assertNotIn("scontrol release", self.calls())


JOB_GIT_LOGGING = '''echo "git $*" >> {log}; dir=$2; shift 2
case "$1" in rev-parse) cat "$dir/.head" ;; status) exit 0 ;; esac'''


class JobRead3(unittest.TestCase):
    """B3 in the job: git status reads no directory for untracked files."""
    M = Job.M
    setUp, tearDown, go = Job.setUp, Job.tearDown, Job.go

    def test_git_status_reads_no_untracked_files(self):
        fake_bin(self.d, "git", JOB_GIT_LOGGING.format(log=self.log))
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        st_calls = [l for l in self.log.read_text().splitlines() if l.startswith("git ") and " status " in l]
        self.assertEqual(len(st_calls), 1)
        self.assertTrue(st_calls[0].endswith(" status --porcelain --untracked-files=no"), st_calls[0])



class LockRead5(unittest.TestCase):
    """Read 5 (the director's SIMPLIFY ruling): the lock names its owner; once the job id is written (after the login
    has dropped its EXIT trap and ignores signals) only the unlock mode, under a director GO, removes it."""
    M = Login.M
    setUp, tearDown, calls, go = Login.setUp, Login.tearDown, Login.calls, Login.go

    def owner(self):
        return dict(l.split("=", 1) for l in (self.lock / "owner").read_text().splitlines())

    def test_a_submit_hands_the_lock_to_its_job_with_the_owner_and_job_id(self):
        real = self.d / "bin/scontrol.real"
        os.rename(self.d / "bin/scontrol", real)
        fake_bin(self.d, "scontrol", f'[ "$1" = release ] && {{ grep -qx "jobid=$2" {self.lock}/owner && '
                                     f'echo jobid-recorded-before-release >> {self.log}; }}; exec {real} "$@"')
        before = int(time.time())
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("jobid-recorded-before-release", self.calls())
        self.assertTrue(self.lock.is_dir(), "the lock is kept for the job after the release")
        o = self.owner()
        self.assertEqual(sorted(o), ["M", "epoch", "host", "jobid", "mode", "pid"])
        self.assertEqual((o["host"], o["mode"], o["M"], o["jobid"]), ("login01", "submit", self.M, "101"))
        self.assertTrue(o["pid"].isdigit())
        self.assertTrue(before <= int(o["epoch"]) <= int(time.time()))
        self.assertIn("lock: kept for job 101", r.stdout)
        self.assertIn(f"epoch={o['epoch']}", r.stdout, "the OUT records the owner (the unlock mode needs its epoch)")

    def test_any_stop_after_the_lock_drops_it(self):
        for env in ({"T_QUEUED": "enss0_fetch"},                        # before sbatch
                    {"T_REC": "JobName=other QOS=xfer"},                 # after sbatch: a record that is not ours
                    {"T_SB_RC": "1"}):                                   # sbatch failed
            with self.subTest(env=env):
                r = self.go("submit", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertFalse(self.lock.exists(), "a STOP before the release drops the lock")
                if self.top.exists():
                    shutil.rmtree(self.top)
                if self.log.exists():
                    self.log.unlink()

    def test_a_refused_submit_prints_the_owner_and_leaves_the_lock(self):
        self.lock.mkdir()
        (self.lock / "owner").write_text("host=login07\npid=4242\nepoch=1797070000\nmode=submit2\nM=" + "d" * 40 +
                                         "\njobid=777\n")
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("owner: [host=login07;pid=4242;epoch=1797070000;mode=submit2;", r.stdout)
        self.assertIn("only the unlock mode removes it", r.stdout)
        self.assertEqual((self.lock / "owner").read_text().count("jobid=777"), 1)

    def test_a_linked_lock_path_refuses_and_its_target_is_untouched(self):
        target = self.d / "elsewhere"
        target.mkdir()
        (target / "owner").write_text("keep\n")
        os.symlink(target, self.lock)                                   # (iii): a link where the lock goes
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("exists", r.stdout)
        self.assertNotIn("owner: [keep", r.stdout, "nothing is read through a linked lock")
        self.assertEqual((target / "owner").read_text(), "keep\n")
        self.assertNotIn("squeue", self.calls())

    # --- the unlock mode
    def unlock(self, epoch, *extra, **env):
        if not (self.d / "bin/sacct").exists():
            fake_bin(self.d, "sacct", f'echo "sacct $*" >> {self.log}; printf "%s\\n" "${{T_SACCT-COMPLETED}}"; '
                                      f'exit ${{T_SA_RC:-0}}')
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_WK=str(self.top / "work"), **env)
        return subprocess.run(["bash", str(self.script), self.M, "unlock", str(epoch), *extra], capture_output=True,
                              text=True, env=e, timeout=60)

    def stale(self, epoch=1797070000, jobid=777):
        self.lock.mkdir()
        (self.lock / "owner").write_text(f"host=login07\npid=4242\nepoch={epoch}\nmode=submit2\nM={'d' * 40}\n"
                                         + (f"jobid={jobid}\n" if jobid is not None else ""))

    def test_unlock_removes_a_stale_lock_of_that_epoch_when_no_job_is_live(self):
        self.stale()
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"UNLOCKED {self.lock} (epoch 1797070000)", r.stdout)
        self.assertIn("owner: [host=login07;", r.stdout)
        self.assertFalse(self.lock.exists())
        self.assertIn("squeue --all --me -h -t all", self.calls())
        self.assertIn("sacct -X -n -P -j 777 -o State", self.calls(), "cov2d (4d): the owner's job, by sacct")
        self.assertNotIn("sbatch", self.calls())
        self.assertFalse(self.top.exists(), "unlock writes nothing else")

    def test_unlock_refusals_leave_the_lock(self):
        for name, prep, epoch, env, msg in (
                ("another epoch", self.stale, 1797070001, {}, "the owner's epoch (or, with no owner, the lock's mtime) is not 1797070001"),
                ("a live enss0 job", self.stale, 1797070000, {"T_QUEUED": "enss0_fetch"}, "an enss0_* job is not ended"),
                ("a pending one", self.stale, 1797070000, {"T_QUEUED": "enss0_fetch", "T_QSTATE": "PENDING"},
                 "an enss0_* job is not ended"),
                ("squeue fails", lambda: (self.stale(), fake_bin(self.d, "squeue", "exit 1")), 1797070000, {},
                 "squeue failed"),
                ("no owner file, another mtime", lambda: self.lock.mkdir(), 1797070000, {}, "with no owner, the lock's mtime) is not 1797070000"),
                ("no owner file, too young", lambda: (self.lock.mkdir(), os.utime(self.lock, (EPOCH_NOW, EPOCH_NOW))),
                 EPOCH_NOW, {}, "is not more than 7200 s old"),
                ("no job named, too young", lambda: self.stale(EPOCH_NOW, jobid=None), EPOCH_NOW, {},
                 "is not more than 7200 s old"),
                ("squeue still shows the owner's job", lambda: self.stale(jobid=1), 1797070000,
                 {"T_QUEUED": "enss0_fetch", "T_QSTATE": "COMPLETED"}, "squeue still shows job 1"),
                ("the lock changes while it is checked",
                 lambda: (self.stale(), fake_bin(self.d, "sacct", f'sed -i.bak "s/^epoch=.*/epoch=1797079999/" {self.lock}/owner; '
                                                                  f'rm -f {self.lock}/owner.bak; echo COMPLETED')),
                 1797070000, {}, "the lock changed while it was checked"),
                ("two epoch lines", lambda: (self.stale(), (self.lock / "owner").open("a").write("epoch=1797070000\n")),
                 1797070000, {}, "is not 1797070000"),
                ("an owner that is a link", lambda: (self.lock.mkdir(), (self.d / "o").write_text("epoch=1797070000\n"),
                                                     os.symlink(self.d / "o", self.lock / "owner")),
                 1797070000, {}, "owner is not a regular file, or a link"),
                ("a bad epoch argument", self.stale, "17970x", {}, "usage: <M> unlock <owner epoch>"),
                ("the owner's job is running in sacct", self.stale, 1797070000, {"T_SACCT": "RUNNING"},
                 "job 777 is not in one terminal state in sacct"),
                ("sacct shows no row", self.stale, 1797070000, {"T_SACCT": ""},
                 "job 777 is not in one terminal state in sacct"),
                ("sacct shows two rows", self.stale, 1797070000, {"T_SACCT": "COMPLETED\nRUNNING"},
                 "job 777 is not in one terminal state in sacct"),
                ("sacct fails", self.stale, 1797070000, {"T_SA_RC": "1"}, "sacct of job 777 failed"),
                ("two jobid lines", lambda: (self.stale(), (self.lock / "owner").open("a").write("jobid=778\n")),
                 1797070000, {}, "jobid line is not one job id")):
            with self.subTest(name=name):
                prep()
                r = self.unlock(epoch, **env)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(msg, r.stdout)
                self.assertTrue(self.lock.is_dir(), "a refused unlock leaves the lock")
                unlock(self.lock)
                shutil.rmtree(self.lock)
                if (self.d / "o").exists():
                    (self.d / "o").unlink()
                (self.d / "bin/sacct").unlink(missing_ok=True)
                fake_bin(self.d, "squeue", f'echo "squeue $* SQUEUE_STATES=${{SQUEUE_STATES-unset}}" >> {self.log}; '
                                           f'[ -n "${{T_QUEUED:-}}" ] && echo "1 ${{T_QSTATE:-RUNNING}} $T_QUEUED"; exit 0')

    def test_unlock_without_a_job_line_or_with_a_cancelled_job(self):
        self.lock.mkdir()                                               # a submit that died before its sbatch
        (self.lock / "owner").write_text("host=login07\npid=4242\nepoch=1797070000\nmode=submit\nM=" + "d" * 40 + "\n")
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("sacct", self.calls())
        self.assertFalse(self.lock.exists())
        self.stale()
        r = self.unlock(1797070000, T_SACCT="CANCELLED by 12345")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.lock.exists())

    def test_unlock_of_an_old_ownerless_lock_by_its_mtime(self):
        self.lock.mkdir()                                               # a submit killed between mkdir and owner write
        os.utime(self.lock, (1797070000, 1797070000))
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("owner: none (absent or empty); lock mtime 1797070000", r.stdout, "a refused submit prints what unlock needs")
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("owner: none (absent or empty); lock mtime 1797070000", r.stdout)
        self.assertNotIn("sacct", self.calls())
        self.assertFalse(self.lock.exists())

    # --- the handoff
    def test_signals_at_the_release_neither_stop_the_login_nor_drop_the_lock(self):
        real = self.d / "bin/scontrol.real"
        os.rename(self.d / "bin/scontrol", real)
        fake_bin(self.d, "scontrol", f'[ "$1" = release ] && {{ p=$(sed -n "s/^pid=//p" {self.lock}/owner); '
                                     f'kill -TERM "$p"; kill -HUP "$p"; kill -INT "$p"; sleep 0.3; kill -INT $$; }}; exec {real} "$@"')
        # (the release itself is sent INT too: bash lets a child that exits normally absorb an INT, so only a child
        # that inherits an IGNORED INT shows the login ignores it)
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit job=101", r.stdout)
        self.assertEqual(self.owner()["jobid"], "101")

    def test_a_signal_before_the_handoff_cancels_the_held_job_and_drops_the_lock(self):
        real = self.d / "bin/scontrol.real"
        os.rename(self.d / "bin/scontrol", real)
        fake_bin(self.d, "scontrol", f'[ "$1" = show ] && [ "$2" = job ] && [ "$#" = 3 ] && '
                                     f'kill -$T_SIG "$(sed -n "s/^pid=//p" {self.lock}/owner)"; exec {real} "$@"')
        for sig in ("TERM", "HUP", "INT"):
            with self.subTest(sig=sig):
                r = self.go("submit", T_SIG=sig)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("STOP signal before the handoff", r.stdout)
                self.assertIn("scancel 101", self.calls())
                self.assertNotIn("scontrol release", self.calls())
                self.assertFalse(self.lock.exists())
                shutil.rmtree(self.top)
                self.log.unlink()

    def test_a_signal_before_sbatch_drops_the_lock_and_submits_nothing(self):
        # s0f2-mut-8 survivor L68: the trap set right after the lock (before sbatch) had no test of its own
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; '
                                   f'kill -$T_SIG "$(sed -n "s/^pid=//p" {self.lock}/owner)"; sleep 0.3; exit 0')
        for sig in ("TERM", "HUP", "INT"):
            with self.subTest(sig=sig):
                r = self.go("submit", T_SIG=sig)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("STOP signal before the handoff", r.stdout)
                self.assertNotIn("sbatch", self.calls())
                self.assertFalse(self.lock.exists())
                if self.top.exists():
                    shutil.rmtree(self.top)
                self.log.unlink()

    def test_a_signal_while_sbatch_runs_waits_for_the_job_then_cancels_it(self):
        # read 6 (MAJOR): a signal after Slurm accepted the held job, before its id was registered, cancelled nothing
        real = self.d / "bin/sbatch.real"
        os.rename(self.d / "bin/sbatch", real)
        fake_bin(self.d, "sbatch", f'kill -$T_SIG "$(sed -n "s/^pid=//p" {self.lock}/owner)"; sleep 0.3; exec {real} "$@"')
        for sig in ("TERM", "HUP", "INT"):
            with self.subTest(sig=sig):
                r = self.go("submit", T_SIG=sig)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("STOP signal while sbatch ran", r.stdout)
                self.assertIn("scancel 101", self.calls())
                self.assertFalse(self.lock.exists())
                shutil.rmtree(self.top)
                self.log.unlink()

    def test_a_failed_scancel_keeps_the_lock(self):
        r = self.go("submit", T_REC="JobName=other QOS=xfer", T_SC_RC="1")   # a STOP after sbatch; scancel fails
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("scancel 101 rc=1", r.stdout)
        self.assertIn("lock kept: scancel failed", r.stdout)
        self.assertTrue((self.lock / "owner").is_file())

    def test_unlock_of_an_old_lock_whose_owner_file_is_empty(self):
        self.lock.mkdir()                                               # killed between the owner's creation and write
        (self.lock / "owner").write_text("")
        os.utime(self.lock, (1797070000, 1797070000))
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("owner: none (absent or empty); lock mtime 1797070000", r.stdout)
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.lock.exists())

    def test_the_age_gate_is_two_hours(self):
        self.assertEqual(re.findall(r"^AGE_MIN=(\d+) ", (HERE / "login_tapestage.sh").read_text(), re.M), ["7200"])
        self.stale(EPOCH_NOW - 3600, jobid=None)                        # an hour old: refused (clocks may disagree)
        r = self.unlock(EPOCH_NOW - 3600)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("is not more than 7200 s old", r.stdout)
        self.assertTrue(self.lock.is_dir())

    def test_unlock_clears_the_slurm_client_environment(self):
        # read 6 (BLOCKER): an inherited SLURM_CONF could point squeue/sacct at another cluster
        fake_bin(self.d, "squeue", f'echo "squeue-env [${{SLURM_CONF-}}${{SQUEUE_X-}}${{SACCT_X-}}${{SCONTROL_X-}}]" >> {self.log}; exit 0')
        fake_bin(self.d, "sacct", f'echo "sacct-env [${{SLURM_CONF-}}${{SACCT_X-}}]" >> {self.log}; echo COMPLETED')
        self.stale()
        r = self.unlock(1797070000, SLURM_CONF="/other/slurm.conf", SQUEUE_X="1", SACCT_X="1", SCONTROL_X="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("squeue-env []", self.calls())
        self.assertIn("sacct-env []", self.calls())
        cl = [l for l in r.stdout.splitlines() if l.startswith("cleared:")]
        self.assertEqual(len(cl), 1, r.stdout)
        self.assertEqual(sorted(cl[0].split()[1:]), ["SACCT_X", "SCONTROL_X", "SLURM_CONF", "SQUEUE_X"])

    def test_a_failed_job_id_write_or_release_cancels_and_keeps_the_lock(self):
        n = self.d / "n"
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; echo x >> {n}; '
                                   f'[ "$(wc -l < {n})" -eq 2 ] && [ -n "${{T_RO:-}}" ] && chmod 0400 {self.lock}/owner; exit 0')
        r = self.go("submit", T_RO="1")                                # the job id cannot be written
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("could not record job 101", r.stdout)
        self.assertIn("scancel 101", self.calls())
        self.assertTrue((self.lock / "owner").is_file(), "after the handoff began, the lock stays")
        os.chmod(self.lock / "owner", 0o600)
        shutil.rmtree(self.lock)
        shutil.rmtree(self.top)
        n.unlink()
        self.log.unlink()
        real = self.d / "bin/scontrol.real"
        os.rename(self.d / "bin/scontrol", real)
        fake_bin(self.d, "scontrol", f'[ "$1" = release ] && {{ echo "scontrol $*" >> {self.log}; exit 1; }}; exec {real} "$@"')
        r = self.go("submit")                                          # the release fails (or its reply is lost)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("release 101 (cancelled; the lock stays", r.stdout)
        self.assertIn("scancel 101", self.calls())
        self.assertEqual(self.owner()["jobid"], "101")

    def test_unlock_never_removes_through_a_lock_swapped_for_a_link_after_its_checks(self):
        # s0f2-mut-8 survivor L65: the removal's own guard. After every check (during sacct), the lock is moved aside
        # and its path made a link to a directory with the same owner: the removal must refuse and touch neither.
        self.stale()
        aside, target = self.d / "aside", self.d / "elsewhere"
        target.mkdir()
        (target / "owner").write_text((self.lock / "owner").read_text())
        fake_bin(self.d, "sacct", f'mv {self.lock} {aside} && ln -s {target} {self.lock}; echo COMPLETED')
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("STOP", r.stdout)
        self.assertNotIn("UNLOCKED", r.stdout)
        self.assertEqual((target / "owner").read_text(), (aside / "owner").read_text(), "nothing removed through the link")
        self.assertTrue(self.lock.is_symlink())

    def test_unlock_of_no_lock_or_a_linked_lock_refuses(self):
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("no lock directory", r.stdout)
        target = self.d / "elsewhere"
        target.mkdir()
        (target / "owner").write_text("epoch=1797070000\n")
        os.symlink(target, self.lock)
        r = self.unlock(1797070000)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("or it is a link", r.stdout)
        self.assertEqual((target / "owner").read_text(), "epoch=1797070000\n")


class JobLockRead5(unittest.TestCase):
    """Read 5 (the director's SIMPLIFY ruling): the job never touches the submit lock."""

    def test_the_job_script_never_names_the_lock(self):
        src = (HERE / "sbatch_tapestage.sh").read_text()
        for word in ("submit.lock", "LOCK", "rmdir", "rm -f"):
            self.assertNotIn(word, src)


class LauncherUnlockRead5(unittest.TestCase):
    """Read 5: connect_tapestage.sh unlock <M> <epoch> sends the login as `bash -s <M> unlock <epoch>`."""
    setUp, tearDown, go = Launcher.setUp, Launcher.tearDown, Launcher.go
    M = Launcher.M

    def test_unlock_sends_the_login_in_unlock_mode(self):
        r = self.go("unlock", self.M, "1797070000")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"bash -s {self.M} unlock 1797070000", (self.d / "ssh.log").read_text())
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "login_tapestage.sh").read_bytes())

    def test_unlock_usage(self):
        for args in (("unlock", self.M), ("unlock", self.M, "12x"), ("unlock", "x" * 40, "1797070000"),
                     ("unlock", self.M, "1797070000", "--other")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertTrue("REFUSED: usage: <sha> <token> unlock <M> <owner epoch>" in r.stdout or
                                "REFUSED: M is not 40 hex" in r.stdout or
                                "REFUSED: the owner epoch is not 9-11 digits" in r.stdout, r.stdout)


class LockParentRead5(unittest.TestCase):
    """Read 5 (iii): the lock's parent, with its links resolved, must be the account's scratch (a listed path)."""
    M = Login.M
    setUp, tearDown, calls, go = Login.setUp, Login.tearDown, Login.calls, Login.go

    def test_a_linked_or_lookalike_parent_refuses_before_any_squeue_or_mkdir(self):
        elsewhere = self.d / "elsewhere"
        elsewhere.mkdir()
        shutil.rmtree(self.d / "ps")
        os.symlink(elsewhere, self.d / "ps")                            # the parent is a link to another directory
        for mode in ("submit", "unlock"):
            with self.subTest(mode=mode):
                r = (self.go(mode) if mode == "submit" else
                     subprocess.run(["bash", str(self.script), self.M, "unlock", "1797070000"], capture_output=True,
                                    text=True, env=dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin"),
                                    timeout=60))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(f"resolves to {elsewhere}, not one of: {self.d}/ps", r.stdout)
                self.assertEqual(list(elsewhere.iterdir()), [])
                self.assertNotIn("squeue", self.calls())
        os.unlink(self.d / "ps")
        nl = self.d / "ps\n"                                            # a sibling whose name ends in a newline
        nl.mkdir()
        os.symlink(nl, self.d / "ps")
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("resolves to", r.stdout, "pwd's stripped newline does not make it compare equal")
        self.assertEqual(list(nl.iterdir()), [])
        os.unlink(self.d / "ps")
        nl.rmdir()
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP cannot resolve", r.stdout)

    def test_the_constant_lists_only_the_real_scratch_path(self):
        src = (HERE / "login_tapestage.sh").read_text()
        self.assertEqual(src.count(LOCK_PARENTS_REAL + " "), 1)
        self.assertEqual(src.count("\nLOCK=" + LOCK_REAL + " "), 1)
        self.assertNotIn(LOCK_REAL, (HERE / "sbatch_tapestage.sh").read_text())


class SlurmEnvRead6(unittest.TestCase):
    """Read 6 (the director's D01): every script of the package that runs at NERSC clears the Slurm client
    environment with ONE function, the same text in each, called before any Slurm client call; so does the stager."""
    REMOTE = ("login_tapestage.sh", "sbatch_tapestage.sh", "fetch_tapestage.sh", "send_stage0.sh")
    CALL = re.compile(r"(^|[^A-Za-z0-9_.$/-])(squeue|sacct|scontrol|sbatch|scancel|srun|salloc)([^A-Za-z0-9_]|$)")

    def func(self, src):
        m = re.search(r"^clear_slurm_env\(\) \{.*?^\}\n", src, re.M | re.S)
        self.assertIsNotNone(m)
        return m

    def test_one_function_the_same_text_in_each_script(self):
        texts = {f: self.func((HERE / f).read_text())[0] for f in self.REMOTE}
        self.assertEqual(len(set(texts.values())), 1, texts)
        t = texts["login_tapestage.sh"]
        for p in ("SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_"):
            self.assertIn(f"$(compgen -e {p})", t)

    def test_every_slurm_call_follows_the_clearing(self):
        for f in sorted(p.name for p in HERE.glob("*.sh")):
            src = (HERE / f).read_text()
            lines = src.splitlines()
            code = [(i, l) for i, l in enumerate(lines) if l.strip() and not l.lstrip().startswith("#")]
            hits = [(i, l) for i, l in code if self.CALL.search(l.split(" #")[0]) or re.search(r"\$\{?SLURM_", l)]
            with self.subTest(f=f):
                if f == "connect_tapestage.sh":                     # the laptop: no Slurm client, no Slurm variable
                    self.assertEqual(hits, [])
                    continue
                self.assertIn(f, self.REMOTE)
                m = self.func(src)
                end = src[:m.end()].count("\n")                    # the line after the function
                self.assertEqual(lines[end], "clear_slurm_env", "called right after its definition")
                early = [l for i, l in hits if i <= end]
                allowed = ["SJOB=${SLURM_JOB_ID:-}                                  # read before the clearing below"]
                self.assertEqual(early, allowed if f == "sbatch_tapestage.sh" else [],
                                 "a Slurm call or variable before the clearing")

    def test_the_stager_clears_first(self):
        src = (HERE / "stage_tape.py").read_text()
        self.assertIn("def main(argv=None):\n    clear_slurm_env()\n", src)
        self.assertIn('SLURM_ENV_PREFIXES = ("SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_")', src)
        code = ("import os, sys; sys.path.insert(0, sys.argv[1]); import stage_tape as st; "
                "print(st.clear_slurm_env()); print(sorted(k for k in os.environ if k.startswith(st.SLURM_ENV_PREFIXES)))")
        e = dict(os.environ, SLURM_CONF="/x", SACCT_FORMAT="y", SCONTROL_Z="z", SLURMX="kept")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE)], capture_output=True, text=True, env=e,
                           timeout=60)
        self.assertEqual(r.stdout.splitlines(), ["['SACCT_FORMAT', 'SCONTROL_Z', 'SLURM_CONF']", "[]"], r.stderr)



class LoginD01(unittest.TestCase):
    """D01 (the director, 2026-12-13): a STOP after the login made TOP and before sbatch printed anything sets that TOP
    aside (renamed, never deleted), so a retry is not blocked; once sbatch printed anything, TOP stays."""
    M = Login.M
    setUp, tearDown, go, calls = Login.setUp, Login.tearDown, Login.go, Login.calls

    def asides(self):
        return sorted(p for p in self.top.parent.iterdir() if p.name.startswith(self.top.name + ".stopped-"))

    def test_a_failed_sbatch_that_printed_nothing_sets_top_aside_and_the_retry_passes(self):
        sb = (self.d / "bin/sbatch").read_text()
        self.assertEqual(sb.count('echo "${T_ID:-101}"'), 1)
        (self.d / "bin/sbatch").write_text(sb.replace('echo "${T_ID:-101}"', 'printf %s "${T_ID-101}"', 1))
        r = self.go("submit", T_ID="", T_SB_RC="1")              # as the 05:17Z refusal: rc 1, nothing on stdout
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 1, printed []", r.stdout)
        self.assertFalse(self.top.exists() or self.top.is_symlink())
        a = self.asides()
        self.assertEqual(len(a), 1)
        self.assertRegex(a[0].name, r"\.stopped-\d{8}T\d{6}Z-\d+$")
        self.assertIn(f"TOP set aside (no job id): {self.top} -> {a[0]}", r.stdout)
        self.assertIn("STOP sbatch rc 1", (a[0] / "work/logs/login.log").read_text())   # the evidence is kept
        self.assertTrue((a[0] / "work/deploy/wrapper").is_dir())
        self.assertFalse(self.lock.exists(), "no job: the lock is dropped")
        self.assertNotIn("scancel", self.calls())
        r = self.go("submit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)          # the retry is not blocked
        self.assertIn("SUBMITTED mode=submit job=101", r.stdout)
        self.assertEqual(self.asides(), a)

    def silent_sbatch(self, after_sbatch):   # sbatch rc 1 with nothing on stdout; squeue runs `after_sbatch` once it ran
        sb = (self.d / "bin/sbatch").read_text()
        self.assertEqual(sb.count('echo "${T_ID:-101}"'), 1)
        (self.d / "bin/sbatch").write_text(sb.replace('echo "${T_ID:-101}"', 'printf %s "${T_ID-101}"', 1))
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {self.log}; grep -q "^sbatch " {self.log} || exit 0; {after_sbatch}')
        return self.go("submit", T_ID="", T_SB_RC="1")

    def test_a_silent_sbatch_failure_with_a_held_job_by_name_keeps_top_and_the_lock(self):
        # the director (2026-12-13): sbatch exits non-zero, prints nothing, yet squeue shows a held job by the name
        r = self.silent_sbatch('echo "102 PENDING enss0_fetch"; exit 0')
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 1, printed []", r.stdout)
        self.assertIn("TOP NOT set aside, lock kept: sbatch ran and printed nothing, and squeue shows: 102 PENDING "
                      "enss0_fetch", r.stdout)
        self.assertTrue(self.top.is_dir() and not self.top.is_symlink())       # the held job's chdir is left in place
        self.assertTrue((self.top / "work/logs").is_dir())
        self.assertEqual(self.asides(), [])
        self.assertTrue(self.lock.is_dir(), "a held job may remain: the lock stays")
        self.assertNotIn("scancel", self.calls())                             # no id: nothing is cancelled by guess
        sq = [l for l in self.calls().splitlines() if l.startswith("squeue ")]
        self.assertEqual(len(sq), 2, sq)                                        # read again after sbatch

    def test_a_silent_sbatch_failure_with_a_failed_squeue_keeps_top_and_the_lock(self):
        r = self.silent_sbatch("exit 1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("TOP NOT set aside, lock kept: sbatch ran and printed nothing, and squeue failed", r.stdout)
        self.assertTrue(self.top.is_dir())
        self.assertEqual(self.asides(), [])
        self.assertTrue(self.lock.is_dir())

    def test_a_silent_sbatch_failure_whose_named_job_ended_or_is_another_sets_top_aside(self):
        for row in ("102 CANCELLED enss0_fetch", "103 PENDING other_job"):
            with self.subTest(row=row):
                self.setUp()
                r = self.silent_sbatch(f'echo "{row}"; exit 0')
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("TOP set aside (no job id)", r.stdout)
                self.assertFalse(self.top.exists())
                self.assertEqual(len(self.asides()), 1)
                self.assertFalse(self.lock.exists())
                self.tearDown()
        self.setUp()

    def test_a_stop_before_sbatch_sets_top_aside(self):
        r = self.go("submit", T_DIRTY="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("the wrapper is not clean at M", r.stdout)
        self.assertFalse(self.top.exists())
        self.assertEqual(len(self.asides()), 1)

    def test_once_sbatch_printed_anything_top_stays(self):
        for env, msg in (({"T_SB_RC": "1"}, "sbatch rc 1, printed [101]"),           # a job id: cancelled
                         ({"T_ID": "garbled"}, "sbatch printed [garbled], not a job id"),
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
        self.top.parent.mkdir(parents=True, exist_ok=True)
        r = self.go("submit", T_LFS="/pscratch 21474000000 21474836480 32212254720 - 1 10000000 11000000 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("pscratch headroom 836480 KiB is under", r.stdout)
        self.assertNotIn("set aside", r.stdout)
        self.assertEqual(self.asides(), [])

    def test_a_top_replaced_after_it_was_made_is_not_set_aside(self):
        g = (self.d / "bin/git").read_text()
        self.assertEqual(g.count('  status) [ -n "${T_DIRTY:-}" ] && echo " M x"; exit 0 ;;'), 1)
        (self.d / "bin/git").write_text(g.replace(
            '  status) [ -n "${T_DIRTY:-}" ] && echo " M x"; exit 0 ;;',
            f'  status) mv {self.top} {self.top}.moved && mkdir {self.top} && echo replacement > {self.top}/mark; '
            'echo " M x"; exit 0 ;;', 1))
        r = self.go("submit")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("TOP NOT set aside", r.stdout)
        self.assertEqual((self.top / "mark").read_text(), "replacement\n")   # another's directory is left as it is
        self.assertEqual(self.asides(), [])


# ---------------------------------------------------------------------------------------------------------------------
# RUN 3 (the director, 2026-12-13): the gen5d group g5 (pscratch, pinned by sha256 with no recorded size) and its
# fallback g5h (the same files from the A9 HPSS tar).
TOP3_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213"
TOP3H_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213"
G5_RELS = ("gen5d/genie_cv_xsec5d.npz", "gen5d/genie_mec_xsec5d.npz", "gen5d/gibuu_cv_xsec5d.npz",
           "gen5d/nuwro_cv_xsec5d.npz", "gen5d_fluxfix/genie_cv_xsec5d_full.npz")


class Stager3(unittest.TestCase):
    """stage_tape.py on a stage0fetch-run3/1 table: five synthetic gen5d files under a synthetic s5p-20260926/."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch3-")).resolve()
        self.addCleanup(scrub, self.d)
        self.top = self.d / "top"
        self.top.mkdir()
        self.s5p = self.d / "s5p-20260926"
        (self.d / "other.npz").write_bytes(b"a sibling outside the group")
        for k, v in (("A3_ROOT", f"{self.d}/"), ("A3_ROOT_REAL", (str(self.d),)), ("PS_DIRS", {"g5": f"{self.s5p}/"})):
            patcher = unittest.mock.patch.object(st, k, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.files = {f"g5/{rel}": os.urandom(600 + 10 * i) for i, rel in enumerate(G5_RELS)}
        for dest, data in self.files.items():
            self.src(dest).parent.mkdir(parents=True, exist_ok=True)
            self.src(dest).write_bytes(data)
        self.build()

    def src(self, dest):
        return self.s5p / dest.split("/", 1)[1]

    def build(self, mutate=None):
        members = [{"member": str(self.src(d)), "dest": d, "sha256": sha(b), "bytes": None, "pin": "rec"}
                   for d, b in self.files.items()]
        self.table = {"schema": "stage0fetch-run3/1", "dest_top": str(self.top), "quota_factor": 1.5,
                      "unpinned_budget": st.UNPINNED_BUDGET,
                      "groups": {"g5": {"source": {"kind": "pscratch-files"}, "members": members}}}
        if mutate:
            mutate(self.table)
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "stage3.json").write_bytes(raw)
        self.spec = f"{self.d}/stage3.json:{sha(raw)}"

    def tearDown(self):
        unlock(self.d)
        shutil.rmtree(self.d)

    def argv(self, groups="g5"):
        return ["--table", self.spec, "--groups", groups, "--dest-top", str(self.top)]

    def receipt(self):
        return json.loads((self.top / "RECEIPT.json").read_text())

    def test_pass_stages_every_file_at_its_pin_and_records_its_size(self):
        with unittest.mock.patch.object(os, "listdir", side_effect=AssertionError("listdir")), \
                unittest.mock.patch.object(os, "scandir", side_effect=AssertionError("scandir")):
            self.assertEqual(st.main(self.argv()), 0)         # cov2d: no directory is ever listed
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PASS", 5, 0))
        self.assertEqual(rec["unpinned_bytes"], sum(len(b) for b in self.files.values()))   # charged to the budget
        members = {m["dest"]: m for m in rec["groups"]["g5"]["members"]}
        for dest, data in self.files.items():
            self.assertEqual((self.top / dest).read_bytes(), data)
            self.assertEqual(stat.S_IMODE((self.top / dest).stat().st_mode), 0o444)
            self.assertEqual((members[dest]["sha256"], members[dest]["bytes"], members[dest]["bytes_pinned"],
                              members[dest]["pinned"]), (sha(data), len(data), None, True))
        self.assertEqual((self.top / "SHA256SUMS").read_text(),
                         "".join(f"{sha(b)}  {d}\n" for d, b in sorted(self.files.items())))

    def test_an_off_pin_missing_or_linked_file_is_unstaged_and_the_run_is_partial(self):
        dest = "g5/gen5d/gibuu_cv_xsec5d.npz"
        cases = (("off its pin, same size", lambda p: p.write_bytes(os.urandom(len(self.files[dest]))), "not the pin"),
                 ("missing", lambda p: p.unlink(), "MISSING"),
                 ("a link", lambda p: (p.unlink(), p.symlink_to(self.d / "other.npz")), "BAD"),
                 ("a fifo", lambda p: (p.unlink(), os.mkfifo(p)), "no recorded size, and not a regular file"))
        for name, change, reason in cases:
            with self.subTest(name=name):
                self.setUp()
                change(self.src(dest))
                self.assertEqual(st.main(self.argv()), 0)
                rec = self.receipt()
                self.assertEqual([u["dest"] for u in rec["groups"]["g5"]["unstaged"]], [dest])
                self.assertIn(reason, rec["groups"]["g5"]["unstaged"][0]["reason"])
                self.assertEqual((rec["verdict"], rec["files"]), ("PARTIAL", 4))
                self.assertFalse((self.top / dest).exists())
                self.tearDown()
        self.setUp()

    def test_a_file_over_the_file_cap_or_the_budget_is_unstaged(self):
        big = "g5/gen5d_fluxfix/genie_cv_xsec5d_full.npz"            # the largest synthetic file (640 bytes)
        with unittest.mock.patch.object(st, "MAX_UNPINNED_FILE", 639):
            self.assertEqual(st.main(self.argv()), 0)
        u = self.receipt()["groups"]["g5"]["unstaged"]
        self.assertEqual([x["dest"] for x in u], [big])
        self.assertIn("no recorded size, and not a regular file of at most 639 bytes (size 640)", u[0]["reason"])
        self.tearDown()
        self.setUp()
        order = sorted(self.files)                                   # the stager's order is the table's (sorted)
        first4 = sum(len(self.files[d]) for d in order[:4])
        with unittest.mock.patch.object(st, "UNPINNED_BUDGET", first4 + len(self.files[order[4]]) - 1):
            self.assertEqual(st.main(self.argv()), 0)
        u = self.receipt()["groups"]["g5"]["unstaged"]
        self.assertEqual([x["dest"] for x in u], [order[4]])
        self.assertIn("exceed the", u[0]["reason"])

    def test_a_pinned_file_of_another_size_is_checked_by_its_sha256_only(self):
        dest = "g5/gen5d/genie_cv_xsec5d.npz"
        self.files[dest] += b"more bytes"                            # its pin follows: bytes null, the sha is the gate
        self.src(dest).write_bytes(self.files[dest])
        self.build()
        self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(self.receipt()["verdict"], "PASS")

    def test_table_validation(self):
        def m(t, dest):
            return [x for x in t["groups"]["g5"]["members"] if x["dest"] == dest][0]
        cases = (
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(sha256=None), "bytes must be a positive integer"),
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(sha256=None, bytes=5), "no sha256 pin"),
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(member=f"{self.s5p}/gen5d/mnvtune_v1_xsec5d.npz"),
             "exact names"),
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(member=f"{self.d}/other.npz"), "must lie under"),
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(bytes=0), "positive integer"),
            (lambda t: m(t, "g5/gen5d/genie_cv_xsec5d.npz").update(dest="a3/gen5d/genie_cv_xsec5d.npz"),
             "must lie under g5/"),
            (lambda t: t.update(schema="stage0fetch-run2/1"), "not a stage0fetch/1 table"),
            (lambda t: t.update(schema="stage0fetch-run3h/1"), "not a stage0fetch/1 table"),
            (lambda t: t["groups"].update(g5h=t["groups"]["g5"]), "not a stage0fetch/1 table"),
        )
        for mutate, msg in cases:
            with self.subTest(msg=msg):
                self.build(mutate)
                with self.assertRaisesRegex(st.Refused, msg):
                    st.load_table(self.spec)
        self.build()
        for groups in ("g5,g5h", "g5h", "rb,rpd", ""):
            with self.subTest(groups=groups):
                self.assertEqual(st.main(self.argv(groups)), 2)
                self.assertFalse((self.top / "logs-stage").exists())

    def test_a_sizeless_pin_is_run_3s_alone(self):
        """bytes null with a sha256 is accepted only in g5 and g5h: a pinned rb member without a size refuses."""
        rb = self.d / "rb"
        rb.mkdir()
        (rb / "res_boot_1.npz").write_bytes(b"rb")
        t = {"schema": "stage0fetch-run2/1", "dest_top": str(self.top), "quota_factor": 1.5,
             "unpinned_budget": st.UNPINNED_BUDGET, "groups": {
                 "rb": {"source": {"kind": "pscratch-files"}, "members": [
                     {"member": f"{rb}/res_boot_1.npz", "dest": "rb/res_boot_1.npz", "sha256": sha(b"rb"),
                      "bytes": None}]},
                 "rpd": {"source": {"kind": "pscratch-files"}, "members": [
                     {"member": f"{rb}/x", "dest": "rpd/x", "sha256": None, "bytes": None}]}}}
        raw = (json.dumps(t) + "\n").encode()
        (self.d / "t2.json").write_bytes(raw)
        with unittest.mock.patch.object(st, "PS_DIRS", {"rb": f"{rb}/", "rpd": f"{rb}/"}), \
                unittest.mock.patch.object(st, "NAMES", {}):
            with self.assertRaisesRegex(st.Refused, "bytes must be a positive integer"):
                st.load_table(f"{self.d}/t2.json:{sha(raw)}")


class Stager3H(unittest.TestCase):
    """stage_tape.py on a stage0fetch-run3h/1 table: the five files as members of a synthetic A9 tar (fake hsi)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch3h-")).resolve()
        self.addCleanup(scrub, self.d)
        self.top = self.d / "top"
        self.top.mkdir()
        self.hpss = self.d / "hpss"
        fake_bin(self.d, "hsi", f'''[ "$1" = -q ] || exit 7
case "$2" in "get - : "/*) p=${{2#get - : }} ;; *) exit 8 ;; esac
cat "{self.hpss}$p" || exit 9
exit ${{T_HSI_RC:-0}}''')
        self.files = {f"s5p-20260926/{rel}": os.urandom(700 + 10 * i) for i, rel in enumerate(G5_RELS)}
        self.unlisted = {"s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz": os.urandom(800),
                         "s5p-20260926/gen5d/genie_cv_xsec5d.log": b"log"}
        self.build()

    def build(self, mutate=None, files=None):
        tar = self.hpss / "home/a9.tar"
        tar.parent.mkdir(parents=True, exist_ok=True)
        raw = make_tar(tar, {**self.unlisted, **(files if files is not None else self.files)})
        self.raw = raw
        members = [{"member": n, "dest": "g5h/" + n.split("/", 1)[1], "sha256": sha(b), "bytes": None, "pin": "rec"}
                   for n, b in self.files.items()]
        self.table = {"schema": "stage0fetch-run3h/1", "dest_top": str(self.top), "quota_factor": 1.5,
                      "unpinned_budget": st.UNPINNED_BUDGET,
                      "groups": {"g5h": {"source": {"hpss": "/home/a9.tar", "bytes": len(raw), "md5": None,
                                                    "sha256": sha(raw), "pscratch_copy": None},
                                         "members": members}}}
        if mutate:
            mutate(self.table)
        raw_t = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "stage3h.json").write_bytes(raw_t)
        self.spec = f"{self.d}/stage3h.json:{sha(raw_t)}"

    def tearDown(self):
        unlock(self.d)
        shutil.rmtree(self.d)

    def argv(self, groups="g5h"):
        return ["--table", self.spec, "--groups", groups, "--dest-top", str(self.top), "--hsi", str(self.d / "bin/hsi")]

    def receipt(self):
        return json.loads((self.top / "RECEIPT.json").read_text())

    def stopped(self, reason):
        self.assertEqual(st.main(self.argv()), 2)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn(reason, rec["reason"])
        self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertFalse(any(p.suffix == ".npz" for p in self.top.rglob("*.npz")))

    def test_pass_streams_the_tar_and_stages_the_five_files(self):
        self.assertEqual(st.main(self.argv()), 0)
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 5))
        src = rec["groups"]["g5h"]["source"]
        self.assertEqual((src["bytes"], src["sha256"], src["md5"]), (len(self.raw), sha(self.raw),
                                                                     hashlib.md5(self.raw).hexdigest()))
        self.assertEqual(rec["unpinned_bytes"], sum(len(b) for b in self.files.values()))
        for n, data in self.files.items():
            self.assertEqual((self.top / "g5h" / n.split("/", 1)[1]).read_bytes(), data)
        self.assertFalse((self.top / "g5h/gen5d/mnvtune_v1_xsec5d.npz").exists())

    def test_the_stream_is_checked_on_bytes_and_sha256(self):
        self.build(lambda t: t["groups"]["g5h"]["source"].update(sha256="0" * 64))
        self.stopped("g5h: the stream is")
        self.tearDown()
        self.setUp()
        self.build(lambda t: t["groups"]["g5h"]["source"].update(bytes=t["groups"]["g5h"]["source"]["bytes"] + 1))
        self.stopped("g5h: the stream is")

    def test_a_recorded_md5_is_still_checked(self):
        self.build(lambda t: t["groups"]["g5h"]["source"].update(md5="0" * 32))
        self.stopped("g5h: the stream is")

    def test_an_off_pin_or_absent_member_stops_the_run(self):
        n = "s5p-20260926/gen5d/nuwro_cv_xsec5d.npz"
        self.build(files={**self.files, n: os.urandom(len(self.files[n]))})
        self.stopped("hashes to")
        self.tearDown()
        self.setUp()
        self.build(files={k: v for k, v in self.files.items() if k != n})
        self.stopped("1 listed members not in the tar")

    def test_a_member_over_the_file_cap_or_the_budget_stops_the_run(self):
        with unittest.mock.patch.object(st, "MAX_UNPINNED_FILE", 739):           # the largest member is 740 bytes
            self.stopped("has no recorded size, and its 740 bytes exceed 739")
        self.tearDown()
        self.setUp()
        with unittest.mock.patch.object(st, "UNPINNED_BUDGET", sum(len(b) for b in self.files.values()) - 1):
            self.stopped("left of the run's budget")

    def test_md5_null_and_exact_names_hold_for_g5h_alone(self):
        for mutate, msg in (
                (lambda t: t["groups"]["g5h"]["source"].update(md5="zz"), "bytes, md5 and sha256"),
                (lambda t: t["groups"]["g5h"]["members"][0].update(member="s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"),
                 "exact names"),
                (lambda t: t["groups"]["g5h"]["source"].update(pscratch_copy="/x"), "HPSS only"),
                (lambda t: t["groups"]["g5h"]["members"][0].update(sha256=None), "no sha256 pin")):
            with self.subTest(msg=msg):
                self.build(mutate)
                with self.assertRaisesRegex(st.Refused, msg):
                    st.load_table(self.spec)
        # run 1's s0 must still carry an md5
        t = {"schema": "stage0fetch/1", "dest_top": "/x", "quota_factor": 1.5, "groups": {
            "s0": {"source": {"hpss": "/home/s0.tar", "bytes": 1, "md5": None, "sha256": "0" * 64,
                              "pscratch_copy": None},
                   "members": [{"member": "a/b.npz", "dest": "s0/b.npz", "sha256": "1" * 64, "bytes": 1}]},
            "a3": {"source": {"kind": "pscratch-files"},
                   "members": [{"member": st.A3_DIR + "x.npz", "dest": "a3/x.npz", "sha256": "2" * 64, "bytes": 1}]}}}
        raw = (json.dumps(t) + "\n").encode()
        (self.d / "t1.json").write_bytes(raw)
        with self.assertRaisesRegex(st.Refused, "s0: the source needs an hpss path"):
            st.load_table(f"{self.d}/t1.json:{sha(raw)}")
        # and an s0 member of no recorded size is NOT capped (run 1's rule is unchanged)
        self.assertNotIn("s0", st.SIZELESS_GROUPS)


def make_stream3(path, group, files, unstaged=(), verdict=None, sizes=None, spec=None, dest_top="/x", append=None,
                 unstaged_key=False):
    """A one-group run-3 send stream: RECEIPT.json, SHA256SUMS, then each file. spec: the table the stager ran on
    (its receipt's "table", the remote path:sha256), dest_top its TOP; append: bytes added after the tar's end."""
    sizes = sizes or {}
    rec = {"verdict": verdict or ("PARTIAL" if unstaged else "PASS"), "table": f"/remote/{spec}", "dest_top": dest_top,
           "groups": {group: {"members": [{"dest": d, "bytes": sizes.get(d, len(b)), "sha256": sha(b)}
                                          for d, b in files.items()],
                              **({"unstaged": [{"dest": d, "reason": "MISSING"} for d in unstaged]}
                                 if group == "g5" or unstaged_key else {})}}}
    small = {"RECEIPT.json": (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode(),
             "SHA256SUMS": "".join(f"{sha(b)}  {d}\n" for d, b in sorted(files.items())).encode()}
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as tf:
        for name, data in [*small.items(), *files.items()]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    if append is not None:
        with open(path, "ab") as fh:
            fh.write(append)


class Recv3(unittest.TestCase):
    """recv_stage0.py on run-3 streams: one group, each file pinned by sha256 with no recorded size."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-recv3-")).resolve()
        self.addCleanup(scrub, self.d)
        (self.d / "dest").mkdir(mode=0o700)
        (self.d / "dest/g5").mkdir()
        (self.d / "dest/g5h").mkdir()
        (self.d / "out").mkdir()
        self.stream = self.d / "stream.tar"
        self.use("g5")

    def use(self, group):
        self.group = group
        self.files = {f"{group}/{rel}": os.urandom(500 + i) for i, rel in enumerate(G5_RELS)}
        members = [{"member": f"/src/{d}", "dest": d, "sha256": sha(b), "bytes": None, "pin": "x"}
                   for d, b in self.files.items()]
        t = {"schema": "stage0fetch-run3/1" if group == "g5" else "stage0fetch-run3h/1", "dest_top": "/x",
             "quota_factor": 1.5, "unpinned_budget": 1 << 30, "groups": {group: {"source": {}, "members": members}}}
        raw = (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "t.json").write_bytes(raw)
        self.spec = f"{self.d}/t.json:{sha(raw)}"

    def tearDown(self):
        unlock(self.d)
        for root, _, fs in os.walk(self.d):
            for f in fs:
                os.chmod(os.path.join(root, f), 0o644)
        shutil.rmtree(self.d)

    def stream3(self, *args, **kw):
        make_stream3(self.stream, *args, **dict(dict(spec=self.spec), **kw))

    def recv(self, dests=None):
        dests = dests or [f"--dest-{self.group}", str(self.d / "dest" / self.group)]
        with open(self.stream, "rb") as fh:
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", self.spec, *dests,
                                "--out", str(self.d / "out")], stdin=fh, capture_output=True, text=True, timeout=60)
        rec = json.loads((self.d / "out/recv.json").read_text()) if (self.d / "out/recv.json").exists() else None
        return r, rec

    def test_pass_for_each_one_group_run(self):
        for group in ("g5", "g5h"):
            with self.subTest(group=group):
                self.use(group)
                self.stream3(group, self.files)
                r, rec = self.recv()
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 5))
                for d, b in self.files.items():
                    self.assertEqual((self.d / "dest" / d).read_bytes(), b)
                got = {x["dest"]: x for x in rec["received"]}
                self.assertEqual({d: (x["sha256"], x["bytes"]) for d, x in got.items()},
                                 {d: (sha(b), len(b)) for d, b in self.files.items()})
                self.assertNotIn("pinned", json.dumps(rec["received"]))
                self.tearDown()
                self.setUp()

    def test_a_file_off_its_sha256_is_bad(self):
        d = f"g5/{G5_RELS[2]}"
        good = dict(self.files)
        self.files[d] = os.urandom(len(good[d]))
        self.stream3("g5", self.files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual([(b["dest"], b["pin"], b["bytes_pinned"]) for b in rec["bad"]], [(d, sha(good[d]), None)])
        self.assertTrue((self.d / "dest" / (d + ".REFUSED")).exists())

    def test_g5_may_be_partial_on_the_stagers_unstaged_list_and_g5h_may_not(self):
        d = f"g5/{G5_RELS[0]}"
        self.stream3("g5", {k: v for k, v in self.files.items() if k != d}, unstaged=[d])
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (0, "PARTIAL"), r.stdout)
        self.tearDown()
        self.setUp()
        self.use("g5h")
        d = f"g5h/{G5_RELS[0]}"
        self.stream3("g5h", {k: v for k, v in self.files.items() if k != d}, verdict="PARTIAL")
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("1 g5h files missing", rec["reason"])

    def test_the_destination_options_are_exactly_the_runs(self):
        self.stream3("g5", self.files)
        for dests in ([], ["--dest-g5h", str(self.d / "dest/g5h")],
                      ["--dest-g5", str(self.d / "dest/g5"), "--dest-g5h", str(self.d / "dest/g5h")]):
            with self.subTest(dests=dests):
                r, rec = self.recv(dests or ["--dest-rb", str(self.d / "dest/g5h")])
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("needs exactly --dest-g5", rec["reason"])

    def test_a_sizeless_pin_is_run_3s_alone(self):
        t = {"schema": "stage0fetch-run2/1", "dest_top": "/x", "quota_factor": 1.5, "unpinned_budget": 1, "groups": {
            "rpd": {"source": {}, "members": [{"member": "/s/a", "dest": "rpd/a", "sha256": None, "bytes": None}]},
            "rb": {"source": {}, "members": [{"member": "/s/b", "dest": "rb/b", "sha256": "1" * 64, "bytes": None}]}}}
        raw = (json.dumps(t) + "\n").encode()
        (self.d / "t2.json").write_bytes(raw)
        import recv_stage0 as rv
        with self.assertRaisesRegex(rv.Refused, "a malformed or repeated dest 'rb/b'"):
            rv.load_table(f"{self.d}/t2.json:{sha(raw)}")

    def test_the_receipt_and_sums_must_agree_on_a_run3_stream(self):
        self.stream3("g5", self.files)
        with tarfile.open(self.stream) as tf:
            parts = {i.name: tf.extractfile(i).read() for i in tf}
        rec = json.loads(parts["RECEIPT.json"])
        rec["groups"]["g5"]["members"][0]["sha256"] = "0" * 64
        parts["RECEIPT.json"] = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
        with tarfile.open(self.stream, "w", format=tarfile.PAX_FORMAT) as tf:
            for name, data in parts.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        r, out = self.recv()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("RECEIPT.json records sha256", out["reason"])


class Recv3Read7(unittest.TestCase):
    """Read 7 (2026-12-15): the receiver's provenance, end-of-stream, publish-together and path checks."""
    setUp, tearDown, use, stream3, recv = Recv3.setUp, Recv3.tearDown, Recv3.use, Recv3.stream3, Recv3.recv

    def receipt_variant(self, **change):
        self.stream3("g5", self.files)
        with tarfile.open(self.stream) as tf:
            parts = {i.name: tf.extractfile(i).read() for i in tf}
        rec = json.loads(parts["RECEIPT.json"])
        for k, v in change.items():
            rec[k] = v(rec) if callable(v) else v
        parts["RECEIPT.json"] = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
        with tarfile.open(self.stream, "w", format=tarfile.PAX_FORMAT) as tf:
            for name, data in parts.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))

    def test_another_runs_receipt_stops(self):
        # MAJOR 3: a receipt for another table, TOP or group set, or listing another group's dest
        cases = {"table": dict(table="/remote/t2.json:" + "1" * 64),
                 "dest_top": dict(dest_top="/pscratch/other"),
                 "groups": dict(groups=lambda r: {"rpd": {"members": [], "unstaged": []}}),
                 # read 8: the group-set gate itself, with this run's g5 intact beside an extra empty group (V17)
                 "groups+": dict(groups=lambda r: dict(r["groups"], rpd={"members": [], "unstaged": []})),
                 "no table": dict(table=None),
                 "member": dict(groups=lambda r: {"g5": {"members": r["groups"]["g5"]["members"]
                                                          + [{"dest": "rpd/x", "bytes": 1, "sha256": "2" * 64}],
                                                          "unstaged": []}})}
        for name, change in cases.items():
            with self.subTest(case=name):
                self.tearDown()
                self.setUp()
                self.receipt_variant(**change)
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                self.assertIn("the stager's receipt", rec["reason"])
                if name == "groups+":
                    self.assertIn("holds groups", rec["reason"])
                self.assertFalse(list((self.d / "dest/g5").rglob("*.npz")), "nothing under a final name")

    def test_an_appended_archive_stops(self):
        # MAJOR 3: a second tar after the first one's end marker
        extra = io.BytesIO()
        with tarfile.open(fileobj=extra, mode="w", format=tarfile.PAX_FORMAT) as tf:
            info = tarfile.TarInfo("g5/extra.npz")
            info.size = 3
            tf.addfile(info, io.BytesIO(b"abc"))
        self.stream3("g5", self.files, append=extra.getvalue())
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("not the tar's end marker", rec["reason"])
        self.assertFalse(list((self.d / "dest/g5").rglob("*.npz")))
        # the same archive right after the end marker, inside the record tarfile has already buffered
        self.tearDown()
        self.setUp()
        self.stream3("g5", self.files)
        raw = self.stream.read_bytes()
        body = raw.rstrip(b"\0")
        body += bytes(-len(body) % 512) + bytes(1024)               # the members, then the two-block end marker
        self.assertNotEqual(len(body) % 10240, 0, "the extra archive's header must start inside a record")
        self.stream.write_bytes(body + extra.getvalue())
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("not the tar's end marker", rec["reason"])
        self.tearDown()
        self.setUp()
        self.stream3("g5", self.files, append=bytes(4096))       # zero padding alone is fine
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (0, "PASS"), r.stdout)

    def test_a_failed_g5h_fetch_leaves_nothing_under_a_final_name(self):
        # MAJOR 4: four good members, the fifth off its pin: STOP, and the four stay as .verified
        self.use("g5h")
        files = dict(self.files)
        bad = sorted(files)[4]
        files[bad] = os.urandom(len(files[bad]))
        self.stream3("g5h", files)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        dest = self.d / "dest/g5h"
        self.assertEqual(sorted(p.name for p in dest.rglob("*") if p.is_file() and p.suffix == ".npz"), [])
        self.assertEqual(len(list(dest.rglob("*.verified"))), 4)
        self.assertEqual(len(rec["held_unpublished"]), 4)
        self.assertTrue(all(x.endswith(".verified") for x in rec["held_unpublished"]))

    def test_a_pass_publishes_every_file_and_holds_none(self):
        for group in ("g5", "g5h"):
            with self.subTest(group=group):
                self.tearDown()
                self.setUp()
                self.use(group)
                self.stream3(group, self.files)
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (0, "PASS"), r.stdout)
                self.assertEqual(list((self.d / "dest" / group).rglob("*.verified")), [])
                self.assertNotIn("held_unpublished", rec)
                self.assertTrue(all(Path(x["path"]).exists() and not x["path"].endswith(".verified")
                                    for x in rec["received"]))

    def test_a_coherent_g5h_partial_stops(self):
        # MINOR 3: a g5h receipt that is PARTIAL with the missing member on its unstaged list, everything else coherent:
        # g5h is a stream group, so every member must arrive (U13, g5h dropped from STRICT, must die on THIS)
        self.use("g5h")
        d = sorted(self.files)[0]
        self.stream3("g5h", {k: v for k, v in self.files.items() if k != d}, unstaged=[d], unstaged_key=True)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("1 g5h files missing", rec["reason"])

    def test_the_parent_must_be_exactly_0700(self):
        # MINOR 1: an owner-only 0500 parent passed the old check
        self.stream3("g5", self.files)
        os.chmod(self.d / "dest", 0o500)
        try:
            r, rec = self.recv()
        finally:
            os.chmod(self.d / "dest", 0o700)
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("mode exactly 0700", rec["reason"])

    def test_a_link_on_the_path_refuses_even_past_the_realpath_check(self):
        # MINOR 1: the walk from / opens each component O_NOFOLLOW, so a link swapped in after realpath() refuses
        import recv_stage0 as rv
        (self.d / "real").mkdir(mode=0o700)
        (self.d / "real/g5").mkdir()
        os.symlink(self.d / "real", self.d / "via")
        target = str(self.d / "via/g5")
        with unittest.mock.patch.object(rv.os.path, "realpath", lambda p: p):
            with self.assertRaisesRegex(rv.Refused, "via on its path is not a directory, or is a link"):
                rv.check_dest(target)


class Recv3Read8(unittest.TestCase):
    """Read 8 (2026-12-16): the receipt accounts for exactly the files received; the tar end marker sits where tar's
    next header would; publishing is all or nothing (k of n links made, then a failure: 0 final names)."""
    setUp, tearDown, use, stream3, recv = Recv3.setUp, Recv3.tearDown, Recv3.use, Recv3.stream3, Recv3.recv
    receipt_variant = Recv3Read7.receipt_variant

    def finals(self, group):
        return sorted(p.name for p in (self.d / "dest" / group).rglob("*.npz"))

    def test_a_receipt_that_accounts_for_other_files_stops(self):
        first = sorted(self.files)[0]
        cases = {"no members": lambda r: {"g5": {"members": [], "unstaged": []}},
                 "a size off": lambda r: {"g5": {"members": [dict(x, bytes=x["bytes"] + 1) if x["dest"] == first else x
                                                             for x in r["groups"]["g5"]["members"]], "unstaged": []}},
                 "one fewer": lambda r: {"g5": {"members": [x for x in r["groups"]["g5"]["members"]
                                                            if x["dest"] != first], "unstaged": []}}}
        for name, change in cases.items():
            with self.subTest(case=name):
                self.tearDown()
                self.setUp()
                self.receipt_variant(groups=change)
                r, rec = self.recv()
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                self.assertIn("the stager's receipt lists", rec["reason"])
                self.assertEqual(self.finals("g5"), [])

    def test_an_empty_g5h_receipt_beside_all_five_stops(self):
        # read 8's own case: the right table and TOP, PASS, members [], all five files and their sums
        self.use("g5h")
        self.stream3("g5h", self.files)
        with tarfile.open(self.stream) as tf:
            parts = {i.name: tf.extractfile(i).read() for i in tf}
        rec = json.loads(parts["RECEIPT.json"])
        rec["groups"] = {"g5h": {"members": []}}
        parts["RECEIPT.json"] = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
        with tarfile.open(self.stream, "w", format=tarfile.PAX_FORMAT) as tf:
            for name, data in parts.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("lists 0 g5h members, not exactly the 5 received", rec["reason"])
        self.assertEqual(self.finals("g5h"), [])

    def test_a_g5h_receipt_listing_an_unstaged_file_stops(self):
        self.use("g5h")
        self.stream3("g5h", self.files, unstaged=[sorted(self.files)[0]], unstaged_key=True, verdict="PASS")
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("lists unstaged g5h files", rec["reason"])
        self.assertEqual(self.finals("g5h"), [])

    def marker_offset(self):
        with tarfile.open(self.stream, "r|") as tf:
            for _ in tf:
                pass
            return tf.offset

    def test_the_end_marker_must_sit_at_the_next_header(self):
        self.stream3("g5", self.files)
        raw = self.stream.read_bytes()
        off = self.marker_offset()
        self.assertEqual(raw[off:], bytes(len(raw) - off), "the fixture's tail is the marker and padding")
        cases = {"a junk block for the marker": (raw[:off] + b"X" * 512, 2),
                 "a junk block, then zeros": (raw[:off] + b"X" * 512 + bytes(9216), 2),
                 "cut right before the marker": (raw[:off], 2),
                 "one zero block only": (raw[:off] + bytes(512), 2),
                 "the marker alone": (raw[:off] + bytes(1024), 0),
                 "the marker and padding": (raw, 0)}
        for name, (data, rc) in cases.items():
            with self.subTest(case=name):
                for sub in ("dest/g5", "out"):                    # the same table and files: reset dest and out only
                    scrub(self.d / sub)
                    (self.d / sub).mkdir()
                self.stream.write_bytes(data)
                r, rec = self.recv()
                self.assertEqual(r.returncode, rc, r.stdout)
                if rc:
                    self.assertEqual(rec["verdict"], "STOP")
                    self.assertTrue("end marker" in rec["reason"] or "unexpected end" in rec["reason"], rec["reason"])
                    self.assertEqual(self.finals("g5"), [])
                else:
                    self.assertEqual(rec["verdict"], "PASS")
                    self.assertEqual(len(self.finals("g5")), 5)

    def recv_in_process(self, link=None, write_new=None):
        import recv_stage0 as rv
        data = self.stream.read_bytes()
        argv = ["--table", self.spec, f"--dest-{self.group}", str(self.d / "dest" / self.group),
                "--out", str(self.d / "out")]
        stdin = io.TextIOWrapper(io.BytesIO(data))
        with unittest.mock.patch.object(sys, "stdin", stdin), \
                unittest.mock.patch.object(rv.os, "link", link or os.link), \
                unittest.mock.patch.object(rv, "write_new", write_new or rv.write_new), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = rv.main(argv)
        out = self.d / "out/recv.json"
        return rc, (json.loads(out.read_text()) if out.exists() else None), err.getvalue()

    def test_a_publish_failing_after_k_of_n_links_leaves_no_final_name(self):
        real = os.link
        for group in ("g5", "g5h"):
            for k in range(5):
                with self.subTest(group=group, k=k):
                    self.tearDown()
                    self.setUp()
                    self.use(group)
                    self.stream3(group, self.files)
                    n = [0]

                    def link(src, dst, *a, **kw):
                        if str(src).endswith(".verified"):        # a final name
                            n[0] += 1
                            if n[0] == k + 1:
                                raise OSError(28, "planted: no space")
                        return real(src, dst, *a, **kw)
                    rc, rec, _ = self.recv_in_process(link=link)
                    self.assertEqual((rc, rec["verdict"]), (2, "STOP"))
                    self.assertIn("planted", rec["reason"])
                    self.assertEqual(n[0], k + 1, "k final names were made before the failure")
                    self.assertEqual(self.finals(group), [], "the k final names were taken back")
                    self.assertEqual(len(list((self.d / "dest" / group).rglob("*.verified"))), 5)
                    self.assertEqual(len(rec["held_unpublished"]), 5)

    def test_a_record_that_cannot_be_written_leaves_no_final_name(self):
        import recv_stage0 as rv
        real = rv.write_new

        def write_new(path, data):
            if str(path).endswith("recv.json"):
                raise OSError(28, "planted: no space")
            return real(path, data)
        for group in ("g5", "g5h"):
            with self.subTest(group=group):
                self.tearDown()
                self.setUp()
                self.use(group)
                self.stream3(group, self.files)
                rc, rec, err = self.recv_in_process(write_new=write_new)
                self.assertEqual((rc, rec), (2, None))
                self.assertIn("recv.json not written", err)
                self.assertEqual(self.finals(group), [])
                self.assertEqual(len(list((self.d / "dest" / group).rglob("*.verified"))), 5)

    def test_the_dest_opens_relative_to_its_checked_parent(self):
        # read 8 (MINOR): the parent is swapped for a link to another directory right after the walk checked it; the
        # destination must still be the one under the checked parent (opened through its fd), not the link's
        import recv_stage0 as rv
        parent = self.d / "dest"
        want = os.stat(parent / "g5")
        other = self.d / "elsewhere"
        (other / "g5").mkdir(parents=True)
        os.chmod(other, 0o700)
        real, done = os.fstat, []

        def fstat(fd):
            if not done:
                done.append(1)
                os.rename(parent, self.d / "dest.away")
                os.symlink(other, parent)
            return real(fd)
        with unittest.mock.patch.object(rv.os, "fstat", fstat):
            fd = rv.check_dest(str(parent / "g5"))
        try:
            self.assertTrue(done, "the swap happened")
            self.assertTrue(os.path.samestat(os.fstat(fd), want), "the checked parent's g5, not the link's")
        finally:
            os.close(fd)
            os.unlink(parent)
            os.rename(self.d / "dest.away", parent)

    def test_a_pass_keeps_no_held_name(self):
        rc, rec, _ = (self.stream3("g5", self.files), *self.recv_in_process())[1:]
        self.assertEqual((rc, rec["verdict"]), (0, "PASS"))
        self.assertEqual(len(self.finals("g5")), 5)
        self.assertEqual(list((self.d / "dest/g5").rglob("*.verified")), [])
        self.assertTrue(all(not x["path"].endswith(".verified") for x in rec["received"]))


class Send3(unittest.TestCase):
    """send_stage0.sh send3 / send3h: run 3's TOPs, one group each, each sender bound to its table's pins (read 7)."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-send3-")).resolve()
        src = (HERE / "send_stage0.sh").read_text()
        self.tops, self.files, pins = {}, {}, {}
        for mode, var, real, g in (("send3", "TOP3", TOP3_REAL, "g5"), ("send3h", "TOP3H", TOP3H_REAL, "g5h")):
            top = self.tops[mode] = self.d / mode
            self.files[mode] = {f"{g}/{rel}": f"{g}:{rel}".encode() for rel in G5_RELS}
            for dst, b in self.files[mode].items():
                (top / dst).parent.mkdir(parents=True, exist_ok=True)
                (top / dst).write_bytes(b)
            self.write_sums(mode, self.files[mode])
            (top / "RECEIPT.json").write_text(json.dumps({"verdict": "PASS"}, indent=1) + "\n")
            pins[mode] = "\n".join(f"{sha(b)}  {dst}" for dst, b in self.files[mode].items())
            self.assertEqual(src.count(f"{var}={real}\n"), 1)
            src = src.replace(f"{var}={real}\n", f"{var}={top}\n", 1)
        block = re.compile(r"(?ms)^PINS3='.*?'\nPINS3H='.*?'\n")
        self.assertEqual(len(block.findall(src)), 1)
        src = block.sub(lambda _: f"PINS3='{pins['send3']}'\nPINS3H='{pins['send3h']}'\n", src)
        self.script = self.d / "send.sh"
        self.script.write_text(src)

    def write_sums(self, mode, files):
        (self.tops[mode] / "SHA256SUMS").write_text("".join(f"{sha(b)}  {d}\n" for d, b in sorted(files.items())))

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_send(self, *args):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1"))

    def refused(self, mode, why):
        r = self.run_send(mode)
        self.assertEqual((r.returncode, r.stdout), (2, b""), r.stderr)
        self.assertIn(why, r.stderr)

    def test_send3_and_send3h_send_their_own_tree(self):
        for mode in ("send3", "send3h"):
            r = self.run_send(mode)
            self.assertEqual(r.returncode, 0, r.stderr)
            with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
                self.assertEqual([i.name for i in tf], ["RECEIPT.json", "SHA256SUMS", *sorted(self.files[mode])])

    def test_the_shipped_pins_are_the_tables(self):
        src = (HERE / "send_stage0.sh").read_text()
        for var, table in (("PINS3", "stage3.json"), ("PINS3H", "stage3h.json")):
            t = json.loads((HERE / "tables" / table).read_text())
            rows = "\n".join(f"{m['sha256']}  {m['dest']}" for g in t["groups"].values() for m in g["members"])
            self.assertEqual(src.count(f"\n{var}='{rows}'\n"), 1, var)

    def test_send3_refuses_another_groups_row_and_a_missing_group(self):
        top = self.tops["send3"]
        (top / "g5h/gen5d").mkdir(parents=True)
        (top / "g5h/gen5d/genie_cv_xsec5d.npz").write_bytes(b"g5h")
        with open(top / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(b'g5h')}  g5h/gen5d/genie_cv_xsec5d.npz\n")
        self.refused("send3", b"malformed row")
        shutil.rmtree(self.tops["send3h"] / "g5h")
        self.refused("send3h", b"g5h is missing or a link")
        for args in (("send5",), ("send3", "x")):
            self.assertEqual(self.run_send(*args).returncode, 2)

    def test_a_row_off_the_table_or_a_partial_is_not_sent(self):
        # read 7 BLOCKER: a SHA256SUMS row whose file is real but not the table's pin, or an added .partial row
        top, d = self.tops["send3"], f"g5/{G5_RELS[1]}"
        files = dict(self.files["send3"], **{d: b"other bytes"})
        (top / d).write_bytes(files[d])
        self.write_sums("send3", files)
        self.refused("send3", b"not one of the send3 table's pins")
        self.write_sums("send3", self.files["send3"])
        (top / (d + ".partial")).write_bytes(b"half")
        with open(top / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(b'half')}  {d}.partial\n")
        self.refused("send3", b"not one of the send3 table's pins")

    def test_a_row_twice_is_not_sent(self):
        d = f"g5/{G5_RELS[0]}"
        with open(self.tops["send3"] / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(self.files['send3'][d])}  {d}\n")
        self.refused("send3", b"lists a row twice")

    def test_a_staged_file_whose_bytes_changed_is_not_sent(self):
        # the row is the pin, the file on disk is not: the sender's own re-hash stops it
        for mode in ("send3", "send3h"):
            d = sorted(self.files[mode])[2]
            (self.tops[mode] / d).write_bytes(b"changed after staging")
            self.refused(mode, b"not its pinned sha256")

    def test_send3h_needs_a_pass_receipt_and_all_five(self):
        top = self.tops["send3h"]
        (top / "RECEIPT.json").write_text(json.dumps({"verdict": "PARTIAL"}, indent=1) + "\n")
        self.refused("send3h", b"send3h needs a PASS receipt")
        (top / "RECEIPT.json").write_text(json.dumps({"verdict": "PASS"}, indent=1) + "\n")
        self.write_sums("send3h", dict(sorted(self.files["send3h"].items())[:4]))
        self.refused("send3h", b"not exactly the table's pinned members")

    def test_read8_a_fifo_receipt_or_sums_refuses_and_does_not_hang(self):
        # read 8 (BLOCKER a, V26): RECEIPT.json and SHA256SUMS must be regular files. A FIFO would block the sender's
        # grep or cat with nothing sent (the later reads refuse a directory by themselves, not a FIFO).
        for name in ("RECEIPT.json", "SHA256SUMS"):
            with self.subTest(name=name):
                f = self.tops["send3"] / name
                keep = f.read_bytes()
                f.unlink()
                os.mkfifo(f)
                try:
                    r = subprocess.run(["bash", str(self.script), "send3"], capture_output=True, timeout=20,
                                       env=dict(os.environ, COPYFILE_DISABLE="1"))
                except subprocess.TimeoutExpired:
                    self.fail(f"the sender blocked on a FIFO {name}")
                finally:
                    f.unlink()
                    f.write_bytes(keep)
                self.assertEqual((r.returncode, r.stdout), (2, b""), r.stderr)
                self.assertIn(b"is not a regular file", r.stderr)

    def test_send3_may_send_a_partial_subset(self):
        top = self.tops["send3"]
        (top / "RECEIPT.json").write_text(json.dumps({"verdict": "PARTIAL"}, indent=1) + "\n")
        part = dict(sorted(self.files["send3"].items())[:3])
        self.write_sums("send3", part)
        r = self.run_send("send3")
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
            self.assertEqual([i.name for i in tf], ["RECEIPT.json", "SHA256SUMS", *sorted(part)])


class EndToEnd3(unittest.TestCase):
    """Read 7 MINOR 2: the real sender's stream into the real receiver, for g5 and g5h."""
    setUp, write_sums, run_send = Send3.setUp, Send3.write_sums, Send3.run_send

    def tearDown(self):
        unlock(self.d)
        for root, _, fs in os.walk(self.d):
            for f in fs:
                os.chmod(os.path.join(root, f), 0o644)
        shutil.rmtree(self.d)

    def prepare(self, mode, files, verdict="PASS", unstaged=(), receipt_files=None):
        group = "g5" if mode == "send3" else "g5h"
        top = self.tops[mode]
        members = [{"member": f"/src/{d}", "dest": d, "sha256": sha(b), "bytes": None, "pin": "x"}
                   for d, b in sorted(self.files[mode].items())]
        t = {"schema": "stage0fetch-run3/1" if group == "g5" else "stage0fetch-run3h/1", "dest_top": str(top),
             "quota_factor": 1.5, "unpinned_budget": 1 << 30, "groups": {group: {"source": {}, "members": members}}}
        raw = (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()
        (self.d / f"t-{mode}.json").write_bytes(raw)
        rf = files if receipt_files is None else receipt_files
        rec = {"verdict": verdict, "table": f"/remote/stage3.json:{sha(raw)}", "dest_top": str(top),
               "groups": {group: {"members": [{"dest": d, "bytes": len(b), "sha256": sha(b)} for d, b in rf.items()],
                                  **({"unstaged": [{"dest": d, "reason": "MISSING"} for d in unstaged]}
                                     if group == "g5" else {})}}}
        (top / "RECEIPT.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        self.write_sums(mode, files)
        dest = self.d / "dest" / group
        dest.mkdir(parents=True)
        os.chmod(self.d / "dest", 0o700)
        (self.d / "out").mkdir(exist_ok=True)
        return f"{self.d}/t-{mode}.json:{sha(raw)}", group, dest

    def receive(self, spec, group, dest, data):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", spec,
                            f"--dest-{group}", str(dest), "--out", str(self.d / "out")], input=data,
                           capture_output=True, timeout=60)
        return r, json.loads((self.d / "out/recv.json").read_text())

    def test_a_full_run_passes_end_to_end(self):
        for mode in ("send3", "send3h"):
            with self.subTest(mode=mode):
                if mode == "send3h":
                    self.tearDown()
                    self.setUp()
                spec, group, dest = self.prepare(mode, self.files[mode])
                s = self.run_send(mode)
                self.assertEqual(s.returncode, 0, s.stderr)
                r, rec = self.receive(spec, group, dest, s.stdout)
                self.assertEqual((r.returncode, rec["verdict"], rec["files"]), (0, "PASS", 5), r.stdout)
                for d, b in self.files[mode].items():
                    self.assertEqual((self.d / "dest" / d).read_bytes(), b)

    def test_a_g5_partial_passes_end_to_end_as_partial(self):
        part = dict(sorted(self.files["send3"].items())[:3])
        spec, group, dest = self.prepare("send3", part, verdict="PARTIAL",
                                         unstaged=sorted(set(self.files["send3"]) - set(part)))
        s = self.run_send("send3")
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec = self.receive(spec, group, dest, s.stdout)
        self.assertEqual((r.returncode, rec["verdict"], rec["files"]), (0, "PARTIAL", 3), r.stdout)

    def test_a_truncated_g5h_transfer_stops_and_publishes_nothing(self):
        spec, group, dest = self.prepare("send3h", self.files["send3h"])
        s = self.run_send("send3h")
        self.assertEqual(s.returncode, 0, s.stderr)
        cut = len(s.stdout.rstrip(b"\0")) // 2      # inside the members' data, not the tar's zero padding
        r, rec = self.receive(spec, group, dest, s.stdout[:cut])
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual([p for p in dest.rglob("*.npz")], [])

    def test_a_same_group_extra_file_or_a_wrong_g5h_hash_is_never_sent(self):
        files = dict(self.files["send3"], **{"g5/gen5d/extra.npz": b"extra"})
        (self.tops["send3"] / "g5/gen5d/extra.npz").write_bytes(b"extra")
        self.prepare("send3", files)
        s = self.run_send("send3")
        self.assertEqual((s.returncode, s.stdout), (2, b""), s.stderr)
        self.assertIn(b"not one of the send3 table's pins", s.stderr)
        files = dict(self.files["send3h"])
        d = sorted(files)[1]
        files[d] = b"other g5h bytes"
        (self.tops["send3h"] / d).write_bytes(files[d])
        shutil.rmtree(self.d / "dest")
        self.prepare("send3h", files)                       # the receipt and sums both carry the wrong hash
        s = self.run_send("send3h")
        self.assertEqual((s.returncode, s.stdout), (2, b""), s.stderr)
        self.assertIn(b"not one of the send3h table's pins", s.stderr)


class _Chain3:
    """Read 7 MINOR 2: the real stager (stage_tape.py), then the real sender (send_stage0.sh), then the real receiver
    (recv_stage0.py), on one table. The sender is bound to that table's pins; the receiver reads the stager's own
    RECEIPT.json and SHA256SUMS out of the stream."""
    MODE = GROUP = VAR = REAL = None

    def tearDown(self):
        scrub(self.d)

    def sender(self, path=None):
        src = (HERE / "send_stage0.sh").read_text()
        self.assertEqual(src.count(f"{self.VAR}={self.REAL}\n"), 1)
        src = src.replace(f"{self.VAR}={self.REAL}\n", f"{self.VAR}={self.top}\n", 1)
        pins = "\n".join(f"{m['sha256']}  {m['dest']}" for m in self.table["groups"][self.GROUP]["members"])
        block = re.compile(r"(?ms)^PINS3='.*?'\nPINS3H='.*?'\n")
        self.assertEqual(len(block.findall(src)), 1)
        mine = "PINS3" if self.VAR == "TOP3" else "PINS3H"           # the other run's pins stay empty here
        src = block.sub(lambda _: "".join(f"{v}='{pins if v == mine else ''}'\n" for v in ("PINS3", "PINS3H")), src)
        p = self.d / "send.sh"
        p.write_text(src)
        return subprocess.run(["bash", str(p), self.MODE], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1", **({"PATH": path} if path else {})))

    def receive(self, data):
        dest = self.d / "laptop" / self.GROUP
        dest.mkdir(parents=True)
        os.chmod(self.d / "laptop", 0o700)
        (self.d / "out").mkdir()
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", self.spec,
                            f"--dest-{self.GROUP}", str(dest), "--out", str(self.d / "out")], input=data,
                           capture_output=True, timeout=60)
        return r, json.loads((self.d / "out/recv.json").read_text()), dest

    def test_staged_sent_and_received_whole(self):
        self.assertEqual(st.main(self.argv()), 0)
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"], rec["files"]), (0, "PASS", 5), r.stdout)
        for m in self.table["groups"][self.GROUP]["members"]:
            self.assertEqual(sha((self.d / "laptop" / m["dest"]).read_bytes()), m["sha256"])
        self.assertEqual(list(dest.rglob("*.verified")), [])

    def test_a_truncated_transfer_stops_and_publishes_nothing(self):
        self.assertEqual(st.main(self.argv()), 0)
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout[:len(s.stdout.rstrip(b"\0")) // 2])
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual(list(dest.rglob("*.npz")), [])

    def blocker(self, s):
        """read 8 BLOCKER: the sender refuses, and whatever it wrote reaches the receiver, which publishes nothing."""
        self.assertEqual((s.returncode, s.stdout), (2, b""), s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual(list(dest.rglob("*.npz")), [])

    def test_read8_a_sums_swapped_for_a_directory_after_the_checks_is_not_recursed(self):
        # (a) a sha256sum that, after checking, swaps SHA256SUMS for a directory holding an extra file (a same-owner race)
        self.assertEqual(st.main(self.argv()), 0)
        real = shutil.which("sha256sum")
        fake_bin(self.d, "sha256sum", f'''"{real}" "$@"; rc=$?
if [ "$1" = -c ] && [ -f "{self.top}/SHA256SUMS" ]; then
  chmod u+w "{self.top}" && mv "{self.top}/SHA256SUMS" "{self.d}/sums.away" && mkdir "{self.top}/SHA256SUMS" \\
    && printf 'EXTRA-UNPINNED-PAYLOAD' > "{self.top}/SHA256SUMS/extra.npz"
fi
exit $rc''')
        s = self.sender(path=f"{self.d}/bin:" + os.environ["PATH"])
        self.assertNotIn(b"EXTRA-UNPINNED-PAYLOAD", s.stdout, "tar recursed into the swapped-in directory")
        self.assertTrue((self.top / "SHA256SUMS/extra.npz").exists(), "the swap happened")
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual(list(dest.rglob("*.npz")), [])

    def test_read8_a_trailing_blank_row_in_sums_is_not_sent(self):
        # (b) the shell's $(cat) drops trailing newlines; tar would send the file as it is
        self.assertEqual(st.main(self.argv()), 0)
        os.chmod(self.top / "SHA256SUMS", 0o644)
        with open(self.top / "SHA256SUMS", "a") as fh:
            fh.write("\n\n")
        s = self.sender()
        self.assertIn(b"not exactly its checked rows", s.stderr)
        self.blocker(s)

    def test_read8_a_nested_verdict_is_not_the_receipts(self):
        # (c) {"nested": {"verdict": "PASS"}} at one-space indent, and no top-level verdict
        self.assertEqual(st.main(self.argv()), 0)
        r = json.loads((self.top / "RECEIPT.json").read_text())
        r.pop("verdict")
        body = json.dumps(r, indent=1, sort_keys=True)
        os.chmod(self.top, 0o755)
        os.chmod(self.top / "RECEIPT.json", 0o644)
        (self.top / "RECEIPT.json").write_text('{"nested": {\n "verdict": "PASS"\n},\n' + body[2:] + "\n")
        s = self.sender()
        self.assertIn(b"top-level verdict is not PASS or PARTIAL", s.stderr)
        self.blocker(s)

    def test_a_same_group_file_off_the_table_is_never_sent(self):
        self.assertEqual(st.main(self.argv()), 0)
        extra = self.top / self.GROUP / "gen5d/extra.npz"
        os.chmod(extra.parent, 0o755)
        extra.write_bytes(b"extra")
        os.chmod(self.top, 0o755)
        os.chmod(self.top / "SHA256SUMS", 0o644)
        with open(self.top / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(b'extra')}  {self.GROUP}/gen5d/extra.npz\n")
        s = self.sender()
        self.assertEqual((s.returncode, s.stdout), (2, b""), s.stderr)
        self.assertIn(f"not one of the {self.MODE} table's pins".encode(), s.stderr)


class Chain3(_Chain3, unittest.TestCase):
    MODE, GROUP, VAR, REAL = "send3", "g5", "TOP3", TOP3_REAL
    setUp, src, build, argv = Stager3.setUp, Stager3.src, Stager3.build, Stager3.argv

    def test_a_g5_partial_is_staged_sent_and_received_as_partial(self):
        gone = sorted(self.files)[2]
        self.src(gone).unlink()
        self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(json.loads((self.top / "RECEIPT.json").read_text())["verdict"], "PARTIAL")
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"], rec["files"]), (0, "PARTIAL", 4), r.stdout)
        self.assertFalse((self.d / "laptop" / gone).exists())


class Chain3H(_Chain3, unittest.TestCase):
    MODE, GROUP, VAR, REAL = "send3h", "g5h", "TOP3H", TOP3H_REAL
    setUp, build, argv = Stager3H.setUp, Stager3H.build, Stager3H.argv


class Login3(unittest.TestCase):
    """login_tapestage.sh submit3 / submit3h: run 3's TOPs, tables, bound rows and quota gate."""
    M = Login.M
    tearDown, calls, sbatch_line = Login.tearDown, Login.calls, Login.sbatch_line

    def setUp(self):
        Login.setUp(self)
        src = self.script.read_text()
        self.tops = {"submit3": self.d / "ps/ensemble-stage0fetch3-20261213",
                     "submit3h": self.d / "ps/ensemble-stage0fetch3h-20261213"}
        for var, real, mode in (("TOP3", TOP3_REAL, "submit3"), ("TOP3H", TOP3H_REAL, "submit3h")):
            self.assertEqual(src.count(f"{var}={real}\n"), 1)
            src = src.replace(f"{var}={real}\n", f"{var}={self.tops[mode]}\n", 1)
        self.script.write_text(src)
        block = re.search(r"^write_bound\(\) \{\ncat > \"\$1\" <<'SUMS'\n(.*?)\nSUMS\n", src, re.S | re.M)[1]
        for line in block.splitlines():
            r = line.split("  ", 1)[1]
            (self.clone_src / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / r, self.clone_src / r)

    def go3(self, mode, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", GIT_DIR="/nonexistent-inherited",
                 T_WK=str(self.tops[mode] / "work"), **env)
        return subprocess.run(["bash", str(self.script), self.M, mode], capture_output=True, text=True, env=e,
                              timeout=120)

    def test_submit3_and_submit3h(self):
        src = self.script.read_text()
        for mode, var, need_var, tn in (("submit3", "TABLE3", "NEED_KIB_SUBMIT3", "stage3"),
                                        ("submit3h", "TABLE3H", "NEED_KIB_SUBMIT3H", "stage3h")):
            with self.subTest(mode=mode):
                if mode == "submit3h":
                    self.tearDown()
                    self.setUp()
                    src = self.script.read_text()
                r = self.go3(mode)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(f"SUBMITTED mode={mode} job=101", r.stdout)
                need = int(re.search(rf"^{need_var}=(\d+)$", src, re.M)[1])
                self.assertEqual(need, math.ceil(1.5 * st.UNPINNED_BUDGET / 1024))
                self.assertIn(f"need_kib={need} ", r.stdout)
                self.assertFalse(self.top.exists(), "run 1's TOP is untouched")
                top = self.tops[mode]
                wk = top / "work"
                spec = re.search(rf'^{var}="([^"]+)"$', src, re.M)[1]
                self.assertEqual(spec, f"{REL}/tables/{tn}.json:{sha((HERE / 'tables' / (tn + '.json')).read_bytes())}")
                self.assertEqual(self.sbatch_line(),
                                 f"sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue "
                                 f"-t 01:00:00 -J enss0_fetch --chdir {wk} -o {wk}/logs/%x_%j.out "
                                 f"-e {wk}/logs/%x_%j.err {wk}/sbatch_tapestage.sh {top} {self.M} {mode} {spec} "
                                 f"{sha((HERE / 'stage_tape.py').read_bytes())} "
                                 f"{sha((HERE / 'sbatch_tapestage.sh').read_bytes())}")
                bound = (wk / "bound.sha256").read_text()
                self.assertEqual([l.split("  ")[1] for l in bound.splitlines()],
                                 [f"{REL}/stage_tape.py", f"{REL}/sbatch_tapestage.sh", f"{REL}/tables/{tn}.json"])

    def test_submit3_quota_gate_uses_the_run3_need(self):
        need = int(re.search(r"^NEED_KIB_SUBMIT3=(\d+)$", self.script.read_text(), re.M)[1])
        lim = 21474836480
        r = self.go3("submit3", T_LFS=f"/pscratch {lim - need + 1} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(f"is under {need}", r.stdout)
        r = self.go3("submit3", T_LFS=f"/pscratch {lim - need} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_held_lock_refuses_every_run3_mode(self):
        # read 7 MINOR 2: the ONE submit lock spans the runs: run 1 or 2's held lock refuses submit3 and submit3h
        self.lock.mkdir()
        for mode in ("submit3", "submit3h"):
            with self.subTest(mode=mode):
                r = self.go3(mode)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(f"STOP {self.lock} exists: another submit", r.stdout)
                self.assertNotIn("sbatch", self.calls())
                self.assertFalse(self.tops[mode].exists())
                self.assertTrue(self.lock.is_dir(), "a refusal never removes another submit's lock")

    def test_submit3_refuses_when_its_top_exists(self):
        self.tops["submit3"].mkdir(parents=True)
        r = self.go3("submit3")
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"STOP {self.tops['submit3']} exists", r.stdout)


class Job3(unittest.TestCase):
    """sbatch_tapestage.sh submit3 / submit3h: run 3's TOPs, tables and groups."""
    M = Job.M
    tearDown, go, py_calls = Job.tearDown, Job.go, Job.py_calls

    def setUp(self):
        Job.setUp(self)
        login = (HERE / "login_tapestage.sh").read_text()
        block = re.search(r"^write_bound\(\) \{\ncat > \"\$1\" <<'SUMS'\n(.*?)\nSUMS\n", login, re.S | re.M)[1]
        self.rows = [l.split("  ", 1) for l in block.splitlines()]
        for _, r in self.rows:
            (self.w / r).parent.mkdir(parents=True, exist_ok=True)
            if not r.endswith("/sbatch_tapestage.sh"):
                shutil.copy(REPO / r, self.w / r)
        self.base = self.job.read_text()
        self.specs = {"submit3": re.search(r'^TABLE3="([^"]+)"$', login, re.M)[1],
                      "submit3h": re.search(r'^TABLE3H="([^"]+)"$', login, re.M)[1]}

    def use(self, mode):
        real = TOP3_REAL if mode == "submit3" else TOP3H_REAL
        src = self.base
        self.assertEqual(src.count(f'[ "$TOP" = {real} ]'), 1)
        src = src.replace(f'[ "$TOP" = {real} ]', f'[ "$TOP" = {self.top} ]', 1)
        src = src.replace(f'[ "$TOP" = {self.top} ] || stop "TOP is not this package\'s" ;;',
                          f'[ "$TOP" = /nowhere ] || stop "TOP is not this package\'s" ;;', 1)
        self.job.write_text(src)
        self.jsha = sha(src.encode())
        (self.w / REL / "sbatch_tapestage.sh").write_text(src)
        tn = self.specs[mode].split(":")[0]
        rows = [(self.jsha if b.endswith("/sbatch_tapestage.sh") else a, b) for a, b in self.rows
                if "/tables/" not in b or b == tn]
        (self.top / "work/bound.sha256").write_text("".join(f"{a}  {b}\n" for a, b in rows))

    def test_submit3_and_submit3h_run_the_stager_on_their_one_group(self):
        for mode, g in (("submit3", "g5"), ("submit3h", "g5h")):
            with self.subTest(mode=mode):
                self.use(mode)
                (self.d / "calls.log").unlink(missing_ok=True)
                r = self.go(str(self.top), self.M, mode, self.specs[mode], self.ssha, self.jsha)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.py_calls(), [f"py -I -B -u {self.top}/work/stage_tape.py --table "
                                                   f"{self.w}/{self.specs[mode]} --groups {g} --dest-top {self.top} "
                                                   f"--hsi {self.d}/bin/hsi"])

    def test_submit3_refuses_another_top_and_another_runs_table(self):
        self.use("submit3")
        r = self.go(str(self.d / "elsewhere"), self.M, "submit3", self.specs["submit3"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("TOP is not this package's run-3 TOP", r.stdout)
        r = self.go(str(self.top), self.M, "submit3", self.specs["submit3h"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("tables/stage3.json:<sha256>", r.stdout)
        self.use("submit3h")
        r = self.go(str(self.d / "elsewhere"), self.M, "submit3h", self.specs["submit3h"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("TOP is not this package's run-3h TOP", r.stdout)
        self.assertEqual(self.py_calls(), [])


class Fetch3(unittest.TestCase):
    """fetch_tapestage.sh fetch3 / fetch3h: run 3's TOPs."""
    setUp, tearDown = Fetch.setUp, Fetch.tearDown

    def test_fetch3_and_fetch3h_read_their_own_top_only(self):
        src = self.script.read_text()
        for mode, var, real in (("fetch3", "TOP3", TOP3_REAL), ("fetch3h", "TOP3H", TOP3H_REAL)):
            top = self.d / mode
            (top / "work").mkdir(parents=True)
            (top / "RECEIPT.json").write_text(f'{{"verdict": "{mode.upper()}"}}\n')
            self.assertEqual(src.count(f"{var}={real}\n"), 1)
            src = src.replace(f"{var}={real}\n", f"{var}={top}\n", 1)
        self.script.write_text(src)
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])
        for mode, other in (("fetch3", "FETCH3H"), ("fetch3h", "FETCH3\"")):
            r = subprocess.run(["bash", str(self.script), mode], capture_output=True, text=True, env=e, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f'{{"verdict": "{mode.upper()}"}}', r.stdout)
            self.assertNotIn(other, r.stdout)
            self.assertNotIn("data_b21_j121", r.stdout)
        r = subprocess.run(["bash", str(self.script), "fetch5"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 2)

    def test_a_link_inside_top_is_not_followed(self):
        # read 7 MAJOR 1: TOP3 real, but its work/ (or work/logs/, logs-stage/, job.jobid) links into run 2's TOP
        src = self.script.read_text()
        other = self.d / "run2"
        (other / "work/logs").mkdir(parents=True)
        (other / "work/job.jobid").write_text("424242\n")
        (other / "work/logs/s.out").write_text("RUN2-LOG\n")
        (other / "logs-stage").mkdir()
        top = self.d / "fetch3"
        self.assertEqual(src.count(f"TOP3={TOP3_REAL}\n"), 1)
        self.script.write_text(src.replace(f"TOP3={TOP3_REAL}\n", f"TOP3={top}\n", 1))
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])
        bare = self.d / "run2bare"                        # read 8 (V07): a work/ with job.jobid and NO logs/
        (bare / "work").mkdir(parents=True)
        (bare / "work/job.jobid").write_text("424242\n")
        cases = {"work": lambda: os.symlink(other / "work", top / "work"),
                 "work (no logs/)": lambda: os.symlink(bare / "work", top / "work"),
                 "work/logs": lambda: ((top / "work").mkdir(), os.symlink(other / "work/logs", top / "work/logs")),
                 "logs-stage": lambda: os.symlink(other / "logs-stage", top / "logs-stage"),
                 "work/job.jobid": lambda: ((top / "work").mkdir(), os.symlink(other / "work/job.jobid",
                                                                              top / "work/job.jobid"))}
        for name, plant in cases.items():
            with self.subTest(link=name):
                shutil.rmtree(top, ignore_errors=True)
                top.mkdir()
                plant()
                r = subprocess.run(["bash", str(self.script), "fetch3"], capture_output=True, text=True, env=e,
                                   timeout=60)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("STOP", r.stdout)
                self.assertNotIn("424242", r.stdout)
                self.assertNotIn("RUN2-LOG", r.stdout)
                self.assertNotIn("sacct", r.stdout)

    def test_read8_a_hard_link_or_a_newline_name_stops(self):
        src = self.script.read_text()
        other = self.d / "run2"
        (other / "work/logs").mkdir(parents=True)
        (other / "work/job.jobid").write_text("424242\n")
        (other / "work/logs/s.out").write_text("RUN2-LOG\n")
        top = self.d / "fetch3"
        self.script.write_text(src.replace(f"TOP3={TOP3_REAL}\n", f"TOP3={top}\n", 1))
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])

        def forged():           # a DIRECTORY name whose newline and tabs, with the path below it, forge a MANIFEST row
            f = top / "x\n-rw-r--r--\t1\t.." / "run2/work/logs/s.out"   # its row's 2nd line: ../run2/work/logs/s.out
            f.parent.mkdir(parents=True)
            f.write_text("x")
        cases = {"job.jobid hard link": lambda: ((top / "work").mkdir(), os.link(other / "work/job.jobid",
                                                                                top / "work/job.jobid")),
                 "log hard link": lambda: ((top / "work/logs").mkdir(parents=True),
                                           os.link(other / "work/logs/s.out", top / "work/logs/s.out")),
                 "newline name": forged,
                 "tab name": lambda: (top / "a\tb").write_text("x")}
        for name, plant in cases.items():
            with self.subTest(case=name):
                shutil.rmtree(top, ignore_errors=True)
                top.mkdir()
                plant()
                r = subprocess.run(["bash", str(self.script), "fetch3"], capture_output=True, text=True, env=e,
                                   timeout=60)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("STOP", r.stdout)
                self.assertNotIn("424242", r.stdout)
                self.assertNotIn("RUN2-LOG", r.stdout)
                self.assertNotIn("../run2", r.stdout)


class Launcher3(unittest.TestCase):
    """connect_tapestage.sh submit3 / fetch3 / submit3h / fetch3h."""
    M = Launcher.M
    tearDown, go = Launcher.tearDown, Launcher.go

    def setUp(self):
        Launcher.setUp(self)
        c = (self.pkg / "connect_tapestage.sh").read_text()
        for k, g in (("DEST_G5", "g5"), ("DEST_G5H", "g5h")):
            c, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={self.d}/dest/{g}", c, flags=re.M)
            self.assertEqual(n, 1, k)
            (self.d / "dest" / g).mkdir()
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        s = (self.d / "bin/ssh").read_text()
        self.assertEqual(s.count('*" -s send"|*" -s send2")'), 1)
        (self.d / "bin/ssh").write_text(s.replace('*" -s send"|*" -s send2")',
                                                  '*" -s send"|*" -s send2"|*" -s send3"|*" -s send3h")', 1))

    def test_submit3_and_submit3h_check_the_one_bound_block(self):
        for mode in ("submit3", "submit3h"):
            with self.subTest(mode=mode):
                r = self.go(mode, self.M, "--check-only")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("blinding: 5 bound table files", r.stdout)
                self.assertIn("pins: the 7 bound files are their blobs at M", r.stdout)
                r = self.go(mode, self.M, T_CHANGED=f"{REL}/tables/{'stage3' if mode == 'submit3' else 'stage3h'}.json")
                self.assertEqual(r.returncode, 7, r.stdout)
                r = self.go(mode, self.M)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith(f"bash -s {self.M} {mode}"))
        r = self.go("submit", self.M, T_CHANGED=f"{REL}/tables/stage3h.json")
        self.assertEqual(r.returncode, 7, r.stdout)                 # ONE block: run 1 checks run 3's tables too

    def use_synthetic_table3(self, group):
        files = {f"{group}/{rel}": os.urandom(400 + i) for i, rel in enumerate(G5_RELS)}
        members = [{"member": f"/src/{d}", "dest": d, "sha256": sha(b), "bytes": None, "pin": "x"}
                   for d, b in files.items()]
        t = {"schema": "stage0fetch-run3/1" if group == "g5" else "stage0fetch-run3h/1", "dest_top": "/x",
             "quota_factor": 1.5, "unpinned_budget": 1 << 30, "groups": {group: {"source": {}, "members": members}}}
        raw = (json.dumps(t, indent=1, sort_keys=True) + "\n").encode()
        rel = f"{REL}/tables/syn3.json"
        (self.d / "repo" / rel).write_bytes(raw)
        var = "TABLE_SPEC3" if group == "g5" else "TABLE_SPEC3H"
        c = (self.pkg / "connect_tapestage.sh").read_text()
        c, n = re.subn(rf'^{var}=".*"$', lambda _: f'{var}="{rel}:{sha(raw)}"', c, flags=re.M)
        self.assertEqual(n, 1)
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        self.syn3_spec = f"{rel}:{sha(raw)}"
        return files

    def test_fetch3_and_fetch3h_send_into_their_one_destination(self):
        for mode, send, group in (("fetch3", "send3", "g5"), ("fetch3h", "send3h", "g5h")):
            with self.subTest(mode=mode):
                files = self.use_synthetic_table3(group)
                stream = self.d / f"stream-{group}.tar"
                make_stream3(stream, group, files, spec=self.syn3_spec)
                (self.d / "dest/rb/keep").write_text("run 2's destination is not run 3's")
                r = self.go(mode, T_SEND=str(stream))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                calls = (self.d / "ssh.log").read_text().splitlines()
                self.assertTrue(calls[-2].endswith(f"bash -s {mode}"), calls[-2])
                self.assertTrue(calls[-1].endswith(f"/bin/bash --noprofile --norc -s {send}"), calls[-1])
                out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith(f"{mode}-")][-1]
                rec = json.loads((out / "recv.json").read_text())
                self.assertEqual((rec["verdict"], rec["files"]), ("PASS", 5))
                for dest, data in files.items():
                    self.assertEqual((self.d / "dest" / dest).read_bytes(), data)

    def test_fetch3_refuses_a_nonempty_run3_destination_only(self):
        self.use_synthetic_table3("g5")
        (self.d / "dest/g5/x").write_text("x")
        r = self.go("fetch3", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("dest/g5 is not empty", r.stdout)
        (self.d / "dest/g5/x").unlink()
        (self.d / "dest/g5h/x").write_text("the fallback's destination is not run 3's")
        r = self.go("fetch3", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.go("fetch3h", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        for args in (("fetch3", "x"), ("submit3",), ("submit5", self.M)):
            self.assertEqual(self.go(*args).returncode, 2)


class Generator3(unittest.TestCase):
    """make_tapestage.py's run-3 tables: every pin from a committed record, and drift caught."""

    def test_the_tables_are_the_generated_ones(self):
        self.assertEqual((HERE / "tables/stage3.json").read_bytes(), mk.table3_bytes())
        self.assertEqual((HERE / "tables/stage3h.json").read_bytes(), mk.table3_bytes(fallback=True))

    def test_the_pins_are_the_records(self):
        gens = json.loads((REPO / mk.G5_BUILD).read_text())["generators"]
        sums = {p: s for s, p in re.findall(r"^([0-9a-f]{64})  (\S+)$", (REPO / mk.G5_SUMS).read_text(), re.M)}
        want = {f"gen5d/{g}_xsec5d.npz": gens[g]["npz_sha256"] for g in ("genie_cv", "genie_mec", "gibuu_cv",
                                                                         "nuwro_cv")}
        want[mk.G5_FLUX] = sums[mk.G5_FLUX]
        t3 = json.loads((HERE / "tables/stage3.json").read_text())
        t3h = json.loads((HERE / "tables/stage3h.json").read_text())
        self.assertEqual({m["member"][len(mk.S5P_DIR):]: m["sha256"] for m in t3["groups"]["g5"]["members"]}, want)
        self.assertEqual({m["member"][len("s5p-20260926/"):]: m["sha256"] for m in t3h["groups"]["g5h"]["members"]},
                         want)
        for t in (t3, t3h):
            self.assertEqual({m["bytes"] for g in t["groups"].values() for m in g["members"]}, {None})
        a9 = (REPO / mk.A9_OUT).read_text().splitlines()
        lines = sorted(int(m["pin"].split(";")[0].rsplit(":", 1)[1]) for m in t3h["groups"]["g5h"]["members"])
        self.assertEqual(lines, [315, 318, 321, 325, 357])          # the director's line refs, 2026-12-13
        for m in t3h["groups"]["g5h"]["members"]:
            n = int(m["pin"].split(";")[0].rsplit(":", 1)[1])
            self.assertEqual(a9[n - 1], f"{m['sha256']}  {m['member']}")
        src = t3h["groups"]["g5h"]["source"]
        self.assertEqual((src["hpss"], src["md5"], src["pscratch_copy"]), (mk.A9_TAR, None, None))
        self.assertIn(f"stream equals the put stream: {src['sha256']}", a9[9])
        self.assertIn(f" {src['bytes']} ", a9[83])

    def test_a_drifted_record_is_caught(self):
        with tempfile.TemporaryDirectory(prefix="make3-") as tmp:
            d = Path(tmp)
            pkg = d / REL
            shutil.copytree(HERE, pkg, ignore=shutil.ignore_patterns("__pycache__"))
            for rel in ("docs/orchestration/fleet-power/render_power.py", "docs/orchestration/fleet-power/power_linux.sh",
                        "docs/orchestration/fleet-power/render_portable.py", "docs/orchestration/fleet-power/portable.sh",
                        "docs/orchestration/fleet-power/awake_linux.sh", "docs/orchestration/fleet-power/ledger_linux.sh",
                        mk.INV, mk.PLOG, mk.MANIFEST, mk.PSCR, mk.A3, mk.HTARLOG, mk.HSUMS, mk.RPD_TSV, mk.RPD_SUMS,
                        mk.RPD_HTARLOG, mk.RB_SUMS, mk.RB_DECL, mk.G5_BUILD, mk.G5_SUMS, mk.A9_OUT, *mk.RECORDS4):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)

            def run():
                return subprocess.run([sys.executable, "-I", "-B", str(pkg / "make_tapestage.py"), "--check"],
                                      capture_output=True, text=True, timeout=120)
            self.assertEqual(run().returncode, 0)                    # the copy is complete
            g = json.loads((REPO / mk.G5_BUILD).read_text())["generators"]
            cases = ((mk.G5_BUILD, g["gibuu_cv"]["npz_sha256"], "f" * 64, "not its run-3 pin"),   # the A9 cross-check
                     (mk.G5_SUMS, "  " + mk.G5_FLUX + "\n", "  " + mk.G5_FLUX + "x\n", "in "),
                     (mk.A9_OUT, f"{g['nuwro_cv']['npz_sha256']}  s5p-20260926/gen5d/nuwro_cv_xsec5d.npz",
                      f"{'e' * 64}  s5p-20260926/gen5d/nuwro_cv_xsec5d.npz", "not its run-3 pin"),
                     (mk.A9_OUT, " 7463485440 Dec", " 7463485441 Dec", "DRIFT"),
                     (mk.A9_OUT, "===== back.sha256\n3352e242", "===== back.sha256\n4352e242", "is not the (a) line"))
            for rel, old, new, msg in cases:
                with self.subTest(rel=rel, msg=msg):
                    text = (REPO / rel).read_text()
                    self.assertGreaterEqual(text.count(old), 1, old)
                    (d / rel).write_text(text.replace(old, new))
                    try:
                        r = run()
                        self.assertNotEqual(r.returncode, 0)
                        self.assertIn(msg, r.stdout + r.stderr)
                    finally:
                        shutil.copy(REPO / rel, d / rel)
            self.assertEqual(run().returncode, 0)
            # the A9 cross-check alone: drop it and a drifted gen5d-build pin is a table DRIFT
            text = (REPO / mk.G5_BUILD).read_text()
            (d / mk.G5_BUILD).write_text(text.replace(g["gibuu_cv"]["npz_sha256"], "f" * 64))
            mk_src = (pkg / "make_tapestage.py").read_text()
            hook = '    tb, tb2, tb3, tb3h = table_bytes(), table2_bytes(), table3_bytes(), table3_bytes(fallback=True)\n'
            self.assertEqual(mk_src.count(hook), 1)
            (pkg / "make_tapestage.py").write_text(mk_src.replace(
                hook, hook.replace("table3_bytes(fallback=True)", "(HERE / 'tables/stage3h.json').read_bytes()")))
            r = run()
            self.assertIn("DRIFT", r.stdout)
            self.assertIn("tables/stage3.json", r.stdout)


# RUN 4 (the director, 2026-12-21: DIR-RULING-KI113-ITEM5-1221, DIR-RULING-FDCT5B-NO-PUT-1221): KI-113 item 5, the 5B
# period products. e5b: 36 members of the 5B Stage 0 HPSS tar (sha-gated, sizeless, a stream group); elat: the six lat
# dumps on pscratch (strict sized pins; a missing or bad one is NAMED, and the run is then not PASS).
TOP4_REAL = "/pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221"
E5B_PREFIX = "pscratch/sd/j/josephrb/fd-ct-5b-20261030/"
E5B_RELS = tuple([f"truth/truth_{p}.npz" for p in ("PA", "PB", "PC")]
                 + [f"unf/{p}/5b_{p}_b{b}_j-.npz" for p, base in (("PA", 1000), ("PB", 2000), ("PC", 3000))
                    for b in ["-"] + [str(base + i) for i in range(1, 11)]])
ELAT_RELS = tuple(f"dumps/lat_{p}{s}.npz" for p in ("PA", "PB", "PC") for s in ("", "_bkg"))


def table4(e5b, elat, elat_dir, tar=None, dest_top="/x"):
    """A synthetic stage0fetch-run4/1 table: e5b {rel: bytes} as tar members, elat {rel: bytes} under elat_dir."""
    raw = tar if tar is not None else b"tar"
    return {"schema": "stage0fetch-run4/1", "dest_top": dest_top, "quota_factor": 1.5,
            "unpinned_budget": st.UNPINNED_BUDGET, "groups": {
                "e5b": {"source": {"hpss": "/home/5b.tar", "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(),
                                   "sha256": sha(raw), "pscratch_copy": None},
                        "members": [{"member": E5B_PREFIX + rel, "dest": "e5b/" + rel, "sha256": sha(b), "bytes": None,
                                     "pin": f"INVENTORY.sha256:{i}"} for i, (rel, b) in enumerate(e5b.items(), 1)]},
                "elat": {"source": {"kind": "pscratch-files"},
                         "members": [{"member": f"{elat_dir}/{rel}", "dest": "elat/" + rel, "sha256": sha(b),
                                      "bytes": len(b), "pin": f"check_x.json:files.{rel}"} for rel, b in elat.items()]}}}


def make_stream4(path, files, spec, unstaged=(), verdict=None, dest_top="/x", receipt_files=None, extra=None):
    """A run-4 send stream: RECEIPT.json, SHA256SUMS, then each file ({dest: bytes}). unstaged: elat dests the stager
    could not stage; extra: {dest: bytes} sent and summed but not in the receipt."""
    rf = files if receipt_files is None else receipt_files
    rec = {"verdict": verdict or ("PARTIAL" if unstaged else "PASS"), "table": f"/remote/{spec}", "dest_top": dest_top,
           "groups": {"e5b": {"members": [{"dest": d, "bytes": len(b), "sha256": sha(b)} for d, b in rf.items()
                                          if d.startswith("e5b/")]},
                      "elat": {"members": [{"dest": d, "bytes": len(b), "sha256": sha(b)} for d, b in rf.items()
                                           if d.startswith("elat/")],
                               "unstaged": [{"dest": d, "reason": "MISSING: not on pscratch"} for d in unstaged]}}}
    sent = dict(files, **(extra or {}))
    small = {"RECEIPT.json": (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode(),
             "SHA256SUMS": "".join(f"{sha(b)}  {d}\n" for d, b in sorted(sent.items())).encode()}
    with tarfile.open(path, "w", format=tarfile.PAX_FORMAT) as tf:
        for name, data in [*small.items(), *sent.items()]:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))


class Stager4(unittest.TestCase):
    """stage_tape.py on a stage0fetch-run4/1 table: e5b from a synthetic 5B tar (fake hsi), elat from synthetic
    pscratch files under a synthetic fd-ct-5b-20261030/."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch4-")).resolve()
        self.addCleanup(scrub, self.d)
        self.top = self.d / "top"
        self.top.mkdir()
        self.hpss = self.d / "hpss"
        self.fd = self.d / "fd-ct-5b-20261030"
        (self.d / "other.npz").write_bytes(b"a file outside the group")
        for k, v in (("A3_ROOT", f"{self.d}/"), ("A3_ROOT_REAL", (str(self.d),)),
                     ("PS_DIRS", dict(st.PS_DIRS, elat=f"{self.fd}/"))):
            patcher = unittest.mock.patch.object(st, k, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        fake_bin(self.d, "hsi", f'''[ "$1" = -q ] || exit 7
case "$2" in "get - : "/*) p=${{2#get - : }} ;; *) exit 8 ;; esac
cat "{self.hpss}$p" || exit 9
exit ${{T_HSI_RC:-0}}''')
        self.e5b = {rel: os.urandom(300 + 7 * i) for i, rel in enumerate(E5B_RELS)}
        self.elat = {rel: os.urandom(900 + 11 * i) for i, rel in enumerate(ELAT_RELS)}
        for rel, b in self.elat.items():
            (self.fd / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.fd / rel).write_bytes(b)
        # unlisted tar entries: the ALL products (one of them an unlisted hard link, as GNU tar writes one)
        self.unlisted = {E5B_PREFIX + "unf/ALL/5b_ALL_b-_j-.npz": os.urandom(500),
                         E5B_PREFIX + "dumps/lat_ALL.npz": os.urandom(700)}
        self.links = ((E5B_PREFIX + "dumps/nn_ALL.npz", tarfile.LNKTYPE, E5B_PREFIX + "dumps/lat_ALL.npz"),)
        self.build()

    def build(self, mutate=None, files=None, links=None):
        tar = self.hpss / "home/5b.tar"
        tar.parent.mkdir(parents=True, exist_ok=True)
        members = {E5B_PREFIX + rel: b for rel, b in (files if files is not None else self.e5b).items()}
        self.raw = make_tar(tar, {**self.unlisted, **members}, extra=self.links if links is None else links)
        self.table = table4(self.e5b, self.elat, str(self.fd), tar=self.raw, dest_top=str(self.top))
        if mutate:
            mutate(self.table)
        raw_t = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "stage4.json").write_bytes(raw_t)
        self.spec = f"{self.d}/stage4.json:{sha(raw_t)}"

    def tearDown(self):
        scrub(self.d)

    def argv(self, groups="e5b,elat"):
        return ["--table", self.spec, "--groups", groups, "--dest-top", str(self.top), "--hsi", str(self.d / "bin/hsi")]

    def receipt(self):
        return json.loads((self.top / "RECEIPT.json").read_text())

    def stopped(self, reason):
        self.assertEqual(st.main(self.argv()), 2)
        rec = self.receipt()
        self.assertEqual(rec["verdict"], "STOP")
        self.assertIn(reason, rec["reason"])
        self.assertFalse((self.top / "SHA256SUMS").exists())
        self.assertEqual(sorted(p for p in self.top.rglob("*.npz")), [], "a STOP promotes nothing, elat included")

    def test_pass_stages_both_groups_at_their_pins(self):
        with unittest.mock.patch.object(os, "listdir", side_effect=AssertionError("listdir")), \
                unittest.mock.patch.object(os, "scandir", side_effect=AssertionError("scandir")):
            self.assertEqual(st.main(self.argv()), 0)          # cov2d: no directory is ever listed
        rec = self.receipt()
        self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PASS", 42, 0))
        self.assertEqual(rec["groups"]["e5b"]["source"]["links_skipped"], 1)
        self.assertEqual(rec["unpinned_bytes"], sum(len(b) for b in self.e5b.values()))   # e5b only: elat is sized
        for rel, b in self.e5b.items():
            self.assertEqual((self.top / "e5b" / rel).read_bytes(), b)
        for rel, b in self.elat.items():
            self.assertEqual((self.top / "elat" / rel).read_bytes(), b)
            self.assertEqual(stat.S_IMODE((self.top / "elat" / rel).stat().st_mode), 0o444)
        self.assertFalse((self.top / "e5b/unf/ALL").exists(), "an unlisted member is never written")
        self.assertEqual(len((self.top / "SHA256SUMS").read_text().splitlines()), 42)
        self.assertEqual(rec["groups"]["elat"]["unstaged"], [])

    def test_a_missing_or_bad_elat_file_is_named_and_the_run_is_partial(self):
        dest = "elat/dumps/lat_PB.npz"
        cases = (("missing", lambda p: p.unlink(), "MISSING"),
                 ("off its size", lambda p: p.write_bytes(self.elat["dumps/lat_PB.npz"] + b"x"), "not a regular file of"),
                 ("off its pin", lambda p: p.write_bytes(os.urandom(len(self.elat["dumps/lat_PB.npz"]))), "not the pin"),
                 ("a link", lambda p: (p.unlink(), p.symlink_to(self.d / "other.npz")), "BAD"),
                 ("a hard link", lambda p: os.link(p, self.d / "second-name.npz"), "a hard link"))
        for name, change, reason in cases:
            with self.subTest(name=name):
                self.setUp()
                change(self.fd / "dumps/lat_PB.npz")               # this setUp's own fixture
                self.assertEqual(st.main(self.argv()), 0)
                rec = self.receipt()
                self.assertEqual((rec["verdict"], rec["files"], rec["unstaged"]), ("PARTIAL", 41, 1))
                self.assertEqual([u["dest"] for u in rec["groups"]["elat"]["unstaged"]], [dest])
                self.assertIn(reason, rec["groups"]["elat"]["unstaged"][0]["reason"])
                self.assertFalse((self.top / dest).exists())
                self.assertEqual(len(rec["groups"]["e5b"]["members"]), 36, "e5b is never affected")
                self.tearDown()
        self.setUp()

    def test_an_e5b_member_off_its_pin_or_absent_stops_the_run(self):
        rel = "unf/PB/5b_PB_b2004_j-.npz"
        self.build(files=dict(self.e5b, **{rel: os.urandom(len(self.e5b[rel]))}))
        self.stopped("hashes to")
        self.tearDown()
        self.setUp()
        self.build(files={k: v for k, v in self.e5b.items() if k != rel})
        self.stopped("1 listed members not in the tar")

    def test_a_listed_e5b_member_that_is_a_link_stops(self):
        rel = "truth/truth_PC.npz"
        self.build(files={k: v for k, v in self.e5b.items() if k != rel},
                   links=self.links + ((E5B_PREFIX + rel, tarfile.LNKTYPE, E5B_PREFIX + "dumps/lat_ALL.npz"),))
        self.stopped("is a link")

    def test_an_e5b_member_over_the_cap_or_the_md5_stops(self):
        with unittest.mock.patch.object(st, "MAX_UNPINNED_FILE", max(len(b) for b in self.e5b.values()) - 1):
            self.stopped("has no recorded size")
        self.tearDown()
        self.setUp()
        self.build(lambda t: t["groups"]["e5b"]["source"].update(md5="0" * 32))
        self.stopped("e5b: the stream is")

    def test_an_e5b_member_off_the_table_is_never_written_and_a_table_name_off_the_list_refuses(self):
        # an off-table member in the tar (the ALL products, a boot past the ten) is read past and never written
        self.unlisted[E5B_PREFIX + "unf/PA/5b_PA_b1011_j-.npz"] = b"an eleventh boot"
        self.build()
        self.assertEqual(st.main(self.argv()), 0)
        self.assertFalse((self.top / "e5b/unf/PA/5b_PA_b1011_j-.npz").exists())
        self.assertEqual(self.receipt()["verdict"], "PASS")

        def m(t, g, dest):
            return [x for x in t["groups"][g]["members"] if x["dest"] == dest][0]
        e, lat = "e5b/truth/truth_PA.npz", "elat/dumps/lat_PA.npz"
        cases = (
            (lambda t: m(t, "e5b", e).update(member=E5B_PREFIX + "unf/PA/5b_PA_b1011_j-.npz"), "exact names"),
            (lambda t: m(t, "e5b", e).update(member=E5B_PREFIX + "unf/ALL/5b_ALL_b-_j-.npz"), "exact names"),
            (lambda t: m(t, "e5b", e).update(member=E5B_PREFIX + "unf/PA/5b_PA_b2001_j-.npz"), "exact names"),
            (lambda t: m(t, "e5b", e).update(member=E5B_PREFIX + "truth/truth_ALL.npz"), "exact names"),
            (lambda t: m(t, "e5b", e).update(sha256=None), "no sha256 pin"),
            (lambda t: t["groups"]["e5b"]["source"].update(md5=None), "bytes, md5 and sha256"),
            (lambda t: m(t, "elat", lat).update(bytes=None), "bytes must be a positive integer"),
            (lambda t: m(t, "elat", lat).update(member=f"{self.fd}/dumps/lat_ALL.npz"), "exact names"),
            (lambda t: m(t, "elat", lat).update(member=f"{self.fd}/dumps/nn_PA.npz"), "exact names"),
            (lambda t: m(t, "elat", lat).update(member=f"{self.d}/other.npz"), "must lie under"),
            (lambda t: m(t, "elat", lat).update(dest="e5b/dumps/lat_PA.npz"), "must lie under elat/"),
            (lambda t: t["groups"].pop("elat"), "not a stage0fetch/1 table"),
            (lambda t: t.update(schema="stage0fetch-run3h/1"), "not a stage0fetch/1 table"),
        )
        for mutate, msg in cases:
            with self.subTest(msg=msg, case=cases.index((mutate, msg))):
                self.build(mutate)
                with self.assertRaisesRegex(st.Refused, msg):
                    st.load_table(self.spec)
        self.build()
        for groups in ("e5b", "elat", "e5b,elat,g5", "g5h"):
            with self.subTest(groups=groups):
                scrub(self.top)
                self.top.mkdir()
                self.assertEqual(st.main(self.argv(groups)), 2)
                self.assertFalse((self.top / "logs-stage").exists())


class Recv4(unittest.TestCase):
    """recv_stage0.py on run-4 streams: two groups, ONE destination (--dest-e), each file's source and pin recorded."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-recv4-")).resolve()
        self.addCleanup(scrub, self.d)
        (self.d / "dest").mkdir(mode=0o700)
        (self.d / "dest/e").mkdir()
        (self.d / "out").mkdir()
        self.stream = self.d / "stream.tar"
        self.e5b = {rel: os.urandom(200 + i) for i, rel in enumerate(E5B_RELS)}
        self.elat = {rel: os.urandom(400 + i) for i, rel in enumerate(ELAT_RELS)}
        self.build()

    def build(self, mutate=None):
        self.table = table4(self.e5b, self.elat, "/pscratch/sd/j/josephrb/fd-ct-5b-20261030")
        if mutate:
            mutate(self.table)
        raw = (json.dumps(self.table, indent=1, sort_keys=True) + "\n").encode()
        (self.d / "t.json").write_bytes(raw)
        self.spec = f"{self.d}/t.json:{sha(raw)}"
        self.files = {**{"e5b/" + r: b for r, b in self.e5b.items()}, **{"elat/" + r: b for r, b in self.elat.items()}}

    def stream4(self, files, **kw):
        make_stream4(self.stream, files, self.spec, **kw)

    def recv(self, dests=None):
        dests = dests if dests is not None else ["--dest-e", str(self.d / "dest/e")]
        with open(self.stream, "rb") as fh:
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", self.spec, *dests,
                                "--out", str(self.d / "out")], stdin=fh, capture_output=True, text=True, timeout=60)
        rec = json.loads((self.d / "out/recv.json").read_text()) if (self.d / "out/recv.json").exists() else None
        return r, rec

    def finals(self):
        return sorted(str(p.relative_to(self.d / "dest/e")) for p in (self.d / "dest/e").rglob("*.npz"))

    def src_of(self, dest):
        m = [x for g in self.table["groups"].values() for x in g["members"] if x["dest"] == dest][0]
        g = dest.split("/")[0]
        src = {"hpss_tar": "/home/5b.tar", "member": m["member"]} if g == "e5b" else {"pscratch": m["member"]}
        return src, m["pin"]

    def test_pass_lands_both_groups_under_the_one_destination_with_sources_and_pins(self):
        self.stream4(self.files)
        r, rec = self.recv()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((rec["verdict"], rec["files"], rec["counts_for_item5"], rec["unreceived"]), ("PASS", 42, True, []))
        for rel, b in {**self.e5b, **self.elat}.items():          # the 5B run directory's own layout
            self.assertEqual((self.d / "dest/e" / rel).read_bytes(), b)
        self.assertFalse((self.d / "dest/e/e5b").exists() or (self.d / "dest/e/elat").exists())
        self.assertEqual(list((self.d / "dest/e").rglob("*.verified")), [])
        for x in rec["received"]:
            src, pin = self.src_of(x["dest"])
            self.assertEqual((x["source"], x["pin_provenance"]), (src, pin))
        self.assertEqual(rec["received"][0]["source"]["member"], E5B_PREFIX + "truth/truth_PA.npz")   # the tar name
        self.assertEqual({x["source"].get("pscratch") for x in rec["received"] if x["dest"].startswith("elat/")},
                         {f"/pscratch/sd/j/josephrb/fd-ct-5b-20261030/{r}" for r in ELAT_RELS})

    def test_an_unstaged_elat_file_is_named_partial_and_does_not_count(self):
        gone = "elat/dumps/lat_PC_bkg.npz"
        self.stream4({k: v for k, v in self.files.items() if k != gone}, unstaged=[gone])
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"], rec["counts_for_item5"]), (3, "PARTIAL", False), r.stdout)
        src, pin = self.src_of(gone)
        self.assertEqual(rec["unreceived"], [{"dest": gone, "source": src, "pin_provenance": pin,
                                              "stager_reason": "MISSING: not on pscratch"}])
        self.assertEqual(rec["missing"]["elat"], [gone])
        self.assertEqual(len(self.finals()), 41)
        self.assertNotIn("dumps/lat_PC_bkg.npz", self.finals())

    def test_an_elat_file_missing_off_the_stagers_unstaged_list_stops(self):
        gone = "elat/dumps/lat_PA.npz"
        self.stream4({k: v for k, v in self.files.items() if k != gone}, verdict="PARTIAL")
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"], rec["counts_for_item5"]), (2, "STOP", False), r.stdout)
        self.assertIn("not the stager's unstaged", rec["reason"])
        self.assertEqual([x["dest"] for x in rec["unreceived"]], [gone])
        self.assertEqual(self.finals(), [], "a STOP publishes nothing")

    def test_a_missing_e5b_file_stops_named_and_publishes_nothing(self):
        gone = "e5b/unf/PB/5b_PB_b2007_j-.npz"
        self.stream4({k: v for k, v in self.files.items() if k != gone})
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("1 e5b files missing", rec["reason"])
        src, pin = self.src_of(gone)
        self.assertEqual(rec["unreceived"], [{"dest": gone, "source": src, "pin_provenance": pin}])
        self.assertEqual(self.finals(), [])
        self.assertEqual(len(rec["held_unpublished"]), 41, "elat is held with e5b")

    def test_a_bad_elat_file_stops_and_is_named_with_its_source(self):
        bad = "elat/dumps/lat_PB.npz"
        files = dict(self.files, **{bad: os.urandom(len(self.files[bad]))})
        self.stream4(files)
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        src, pin = self.src_of(bad)
        self.assertEqual([(b["dest"], b["source"], b["pin_provenance"], b["pin"]) for b in rec["bad"]],
                         [(bad, src, pin, sha(self.files[bad]))])          # "pin" stays the sha256 checked against
        self.assertTrue((self.d / "dest/e/dumps/lat_PB.npz.REFUSED").exists())
        self.assertEqual(self.finals(), [])
        self.assertEqual([x["dest"] for x in rec["unreceived"]], [bad])

    def test_a_dest_off_the_table_stops(self):
        # the e5b-member-off-table case at the receiver: an ALL unfold (in the 5B tar, not on the table) is refused
        self.stream4(self.files, extra={"e5b/unf/ALL/5b_ALL_b-_j-.npz": b"the ALL unfold"})
        r, rec = self.recv()
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("is not a table dest", rec["reason"])
        self.assertEqual(self.finals(), [])

    def test_the_destination_option_is_exactly_dest_e(self):
        self.stream4(self.files)
        for dests in ([], ["--dest-g5", str(self.d / "dest/e")],
                      ["--dest-e", str(self.d / "dest/e"), "--dest-s0", str(self.d / "dest/e")]):
            with self.subTest(dests=dests):
                r, rec = self.recv(dests)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("needs exactly --dest-e", rec["reason"])
                (self.d / "out/recv.json").unlink()
        # and --dest-e is run 4's alone: a run-3 table refuses it
        t = {"schema": "stage0fetch-run3/1", "dest_top": "/x", "quota_factor": 1.5, "unpinned_budget": 1, "groups": {
            "g5": {"source": {}, "members": [{"member": "/s/a", "dest": "g5/a", "sha256": "1" * 64, "bytes": None}]}}}
        raw = (json.dumps(t) + "\n").encode()
        (self.d / "t3.json").write_bytes(raw)
        self.spec = f"{self.d}/t3.json:{sha(raw)}"
        r, rec = self.recv()
        self.assertEqual(r.returncode, 2)
        self.assertIn("needs exactly --dest-g5", rec["reason"])

    def test_the_destination_parent_must_be_exactly_0700(self):
        self.stream4(self.files)
        for mode in (0o750, 0o500, 0o1700):
            with self.subTest(mode=oct(mode)):
                os.chmod(self.d / "dest", mode)
                try:
                    r, rec = self.recv()
                finally:
                    os.chmod(self.d / "dest", 0o700)
                self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
                self.assertIn("mode exactly 0700", rec["reason"])
                self.assertEqual(len(rec["unreceived"]), 42, "every file is still named")
                (self.d / "out/recv.json").unlink()

    def test_two_dests_landing_on_one_path_refuse(self):
        import recv_stage0 as rv

        def clash(t):
            t["groups"]["e5b"]["members"][0]["dest"] = "e5b/dumps/lat_PA.npz"
        self.build(clash)
        with self.assertRaisesRegex(rv.Refused, "land on one path under --dest-e"):
            rv.load_table(self.spec)

    def test_another_runs_receipt_or_a_receipt_missing_a_group_stops(self):
        self.stream4(self.files)
        with tarfile.open(self.stream) as tf:
            parts = {i.name: tf.extractfile(i).read() for i in tf}
        rec = json.loads(parts["RECEIPT.json"])
        rec["groups"].pop("elat")
        parts["RECEIPT.json"] = (json.dumps(rec, indent=1, sort_keys=True) + "\n").encode()
        with tarfile.open(self.stream, "w", format=tarfile.PAX_FORMAT) as tf:
            for name, data in parts.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        r, out = self.recv()
        self.assertEqual((r.returncode, out["verdict"]), (2, "STOP"), r.stdout)
        self.assertIn("the stager's receipt", out["reason"])
        self.assertEqual(self.finals(), [])


class Send4(unittest.TestCase):
    """send_stage0.sh send4: run 4's TOP, groups e5b and elat, bound to PINS4."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="stage0fetch-send4-")).resolve()
        self.addCleanup(scrub, self.d)
        self.top = self.d / "top4"
        self.files = {**{"e5b/" + r: f"e5b:{r}".encode() for r in E5B_RELS},
                      **{"elat/" + r: f"elat:{r}".encode() for r in ELAT_RELS}}
        for dst, b in self.files.items():
            (self.top / dst).parent.mkdir(parents=True, exist_ok=True)
            (self.top / dst).write_bytes(b)
        self.write_sums(self.files)
        self.verdict("PASS")
        src = (HERE / "send_stage0.sh").read_text()
        self.assertEqual(src.count(f"TOP4={TOP4_REAL}\n"), 1)
        src = src.replace(f"TOP4={TOP4_REAL}\n", f"TOP4={self.top}\n", 1)
        block = re.compile(r"(?ms)^PINS4='.*?'\n")
        self.assertEqual(len(block.findall(src)), 1)
        pins = "\n".join(f"{sha(b)}  {d}" for d, b in self.files.items())
        self.script = self.d / "send.sh"
        self.script.write_text(block.sub(lambda _: f"PINS4='{pins}'\n", src))

    def write_sums(self, files):
        (self.top / "SHA256SUMS").write_text("".join(f"{sha(b)}  {d}\n" for d, b in sorted(files.items())))

    def verdict(self, v):
        (self.top / "RECEIPT.json").write_text(json.dumps({"verdict": v}, indent=1) + "\n")

    def run_send(self, *args):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1"))

    def refused(self, why):
        r = self.run_send("send4")
        self.assertEqual((r.returncode, r.stdout), (2, b""), r.stderr)
        self.assertIn(why, r.stderr)

    def test_send4_sends_its_own_tree(self):
        r = self.run_send("send4")
        self.assertEqual(r.returncode, 0, r.stderr)
        with tarfile.open(fileobj=io.BytesIO(r.stdout), mode="r|") as tf:
            self.assertEqual([i.name for i in tf], ["RECEIPT.json", "SHA256SUMS", *sorted(self.files)])

    def test_the_shipped_pins_are_the_tables(self):
        src = (HERE / "send_stage0.sh").read_text()
        t = json.loads((HERE / "tables/stage4.json").read_text())
        rows = "\n".join(f"{m['sha256']}  {m['dest']}" for g in t["groups"].values() for m in g["members"])
        self.assertEqual(src.count(f"\nPINS4='{rows}'\n"), 1)
        self.assertEqual(len(rows.splitlines()), 42)

    def test_a_partial_may_lack_elat_rows_only(self):
        self.verdict("PARTIAL")
        self.write_sums({k: v for k, v in self.files.items() if k != "elat/dumps/lat_PA.npz"})
        r = self.run_send("send4")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.write_sums({k: v for k, v in self.files.items() if k != "e5b/truth/truth_PB.npz"})
        self.refused(b"every e5b pinned member")

    def test_a_pass_needs_all_42_pins(self):
        self.write_sums({k: v for k, v in self.files.items() if k != "elat/dumps/lat_PC.npz"})
        self.refused(b"a PASS receipt, and SHA256SUMS is not all of the table's pins")
        self.write_sums({k: v for k, v in self.files.items() if k != "e5b/unf/PC/5b_PC_b3010_j-.npz"})
        self.refused(b"every e5b pinned member")

    def test_a_row_off_the_table_or_another_groups_row_is_not_sent(self):
        extra = "e5b/unf/ALL/5b_ALL_b-_j-.npz"
        (self.top / extra).parent.mkdir(parents=True)
        (self.top / extra).write_bytes(b"ALL")
        self.write_sums(dict(self.files, **{extra: b"ALL"}))
        self.refused(b"not one of the send4 table's pins")
        (self.top / "g5").mkdir()
        (self.top / "g5/x.npz").write_bytes(b"g5")
        self.write_sums(dict(self.files, **{"g5/x.npz": b"g5"}))
        self.refused(b"malformed row")

    def test_a_staged_file_whose_bytes_changed_is_not_sent(self):
        (self.top / "elat/dumps/lat_PB_bkg.npz").write_bytes(b"changed after staging")
        self.refused(b"not its pinned sha256")


class _Chain4:
    """The real stager, then the real sender (send4, bound to the table's pins), then the real receiver (--dest-e)."""

    def sender(self):
        src = (HERE / "send_stage0.sh").read_text()
        self.assertEqual(src.count(f"TOP4={TOP4_REAL}\n"), 1)
        src = src.replace(f"TOP4={TOP4_REAL}\n", f"TOP4={self.top}\n", 1)
        pins = "\n".join(f"{m['sha256']}  {m['dest']}" for g in self.table["groups"].values() for m in g["members"])
        src = re.compile(r"(?ms)^PINS4='.*?'\n").sub(lambda _: f"PINS4='{pins}'\n", src)
        p = self.d / "send.sh"
        p.write_text(src)
        return subprocess.run(["bash", str(p), "send4"], capture_output=True, timeout=60,
                              env=dict(os.environ, COPYFILE_DISABLE="1"))

    def receive(self, data):
        dest = self.d / "laptop/e"
        dest.mkdir(parents=True)
        os.chmod(self.d / "laptop", 0o700)
        (self.d / "out").mkdir()
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "recv_stage0.py"), "--table", self.spec,
                            "--dest-e", str(dest), "--out", str(self.d / "out")], input=data,
                           capture_output=True, timeout=60)
        return r, json.loads((self.d / "out/recv.json").read_text()), dest


class Chain4(_Chain4, unittest.TestCase):
    setUp, tearDown, build, argv = Stager4.setUp, Stager4.tearDown, Stager4.build, Stager4.argv

    def test_staged_sent_and_received_whole(self):
        self.assertEqual(st.main(self.argv()), 0)
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"], rec["files"], rec["counts_for_item5"]), (0, "PASS", 42, True),
                         r.stdout)
        for rel, b in {**self.e5b, **self.elat}.items():
            self.assertEqual((dest / rel).read_bytes(), b)
        self.assertEqual(list(dest.rglob("*.verified")), [])

    def test_a_missing_elat_file_is_staged_sent_and_received_as_a_named_partial(self):
        (self.fd / "dumps/lat_PA_bkg.npz").unlink()
        self.assertEqual(st.main(self.argv()), 0)
        self.assertEqual(json.loads((self.top / "RECEIPT.json").read_text())["verdict"], "PARTIAL")
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"], rec["files"], rec["counts_for_item5"]),
                         (3, "PARTIAL", 41, False), r.stdout)
        self.assertEqual([(x["dest"], x["source"]["pscratch"]) for x in rec["unreceived"]],
                         [("elat/dumps/lat_PA_bkg.npz", f"{self.fd}/dumps/lat_PA_bkg.npz")])
        self.assertIn("MISSING", rec["unreceived"][0]["stager_reason"])
        self.assertFalse((dest / "dumps/lat_PA_bkg.npz").exists())

    def test_an_e5b_file_off_the_table_is_never_sent(self):
        self.assertEqual(st.main(self.argv()), 0)
        extra = self.top / "e5b/unf/ALL/5b_ALL_b-_j-.npz"
        os.chmod(self.top, 0o755)
        os.chmod(self.top / "e5b", 0o755)
        os.chmod(self.top / "e5b/unf", 0o755)
        extra.parent.mkdir()
        extra.write_bytes(b"ALL")
        os.chmod(self.top / "SHA256SUMS", 0o644)
        with open(self.top / "SHA256SUMS", "a") as fh:
            fh.write(f"{sha(b'ALL')}  e5b/unf/ALL/5b_ALL_b-_j-.npz\n")
        s = self.sender()
        self.assertEqual((s.returncode, s.stdout), (2, b""), s.stderr)
        self.assertIn(b"not one of the send4 table's pins", s.stderr)
        r, rec, dest = self.receive(s.stdout)
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual(list(dest.rglob("*.npz")), [])
        self.assertEqual(len(rec["unreceived"]), 42)

    def test_a_truncated_transfer_stops_and_publishes_nothing(self):
        self.assertEqual(st.main(self.argv()), 0)
        s = self.sender()
        self.assertEqual(s.returncode, 0, s.stderr)
        r, rec, dest = self.receive(s.stdout[:len(s.stdout.rstrip(b"\0")) // 2])
        self.assertEqual((r.returncode, rec["verdict"]), (2, "STOP"), r.stdout)
        self.assertEqual(list(dest.rglob("*.npz")), [])


class Login4(unittest.TestCase):
    """login_tapestage.sh submit4: run 4's TOP, table, bound rows and quota gate."""
    M = Login.M
    tearDown, calls, sbatch_line = Login.tearDown, Login.calls, Login.sbatch_line

    def setUp(self):
        Login.setUp(self)
        src = self.script.read_text()
        self.top4 = self.d / "ps/ensemble-stage0fetch4-20261221"
        self.assertEqual(src.count(f"TOP4={TOP4_REAL}\n"), 1)
        self.script.write_text(src.replace(f"TOP4={TOP4_REAL}\n", f"TOP4={self.top4}\n", 1))

    def go4(self, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", GIT_DIR="/nonexistent-inherited",
                 T_WK=str(self.top4 / "work"), **env)
        return subprocess.run([*DEFAULT_SIGNALS, "bash", str(self.script), self.M, "submit4"], capture_output=True,
                              text=True, env=e, timeout=120)

    def test_submit4(self):
        src = self.script.read_text()
        r = self.go4()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED mode=submit4 job=101", r.stdout)
        t = json.loads((HERE / "tables/stage4.json").read_text())
        need = int(re.search(r"^NEED_KIB_SUBMIT4=(\d+)$", src, re.M)[1])
        self.assertEqual(need, math.ceil(1.5 * (sum(m["bytes"] for m in t["groups"]["elat"]["members"])
                                                + st.UNPINNED_BUDGET) / 1024))
        self.assertIn(f"need_kib={need} ", r.stdout)
        self.assertFalse(self.top.exists(), "run 1's TOP is untouched")
        wk = self.top4 / "work"
        spec = re.search(r'^TABLE4="([^"]+)"$', src, re.M)[1]
        self.assertEqual(spec, f"{REL}/tables/stage4.json:{sha((HERE / 'tables/stage4.json').read_bytes())}")
        self.assertEqual(self.sbatch_line(),
                         f"sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue "
                         f"-t 01:00:00 -J enss0_fetch --chdir {wk} -o {wk}/logs/%x_%j.out "
                         f"-e {wk}/logs/%x_%j.err {wk}/sbatch_tapestage.sh {self.top4} {self.M} submit4 {spec} "
                         f"{sha((HERE / 'stage_tape.py').read_bytes())} "
                         f"{sha((HERE / 'sbatch_tapestage.sh').read_bytes())}")
        self.assertEqual([l.split("  ")[1] for l in (wk / "bound.sha256").read_text().splitlines()],
                         [f"{REL}/stage_tape.py", f"{REL}/sbatch_tapestage.sh", f"{REL}/tables/stage4.json"])

    def test_submit4_quota_gate_uses_the_run4_need(self):
        need = int(re.search(r"^NEED_KIB_SUBMIT4=(\d+)$", self.script.read_text(), re.M)[1])
        lim = 21474836480
        r = self.go4(T_LFS=f"/pscratch {lim - need + 1} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(f"is under {need}", r.stdout)
        self.assertNotIn("sbatch", self.calls())
        r = self.go4(T_LFS=f"/pscratch {lim - need} {lim} 32212254720 - 8011188 10000000 11000000 -")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_held_lock_or_an_existing_top_refuses_submit4(self):
        self.lock.mkdir()
        r = self.go4()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP {self.lock} exists: another submit", r.stdout)
        self.assertFalse(self.top4.exists())
        self.lock.rmdir()
        self.top4.mkdir(parents=True)
        r = self.go4()
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"STOP {self.top4} exists", r.stdout)
        self.assertNotIn("sbatch", self.calls())


class Job4(unittest.TestCase):
    """sbatch_tapestage.sh submit4: run 4's TOP, table and groups."""
    M = Job.M
    tearDown, go, py_calls = Job.tearDown, Job.go, Job.py_calls

    def setUp(self):
        Job3.setUp(self)
        self.specs["submit4"] = re.search(r'^TABLE4="([^"]+)"$', (HERE / "login_tapestage.sh").read_text(), re.M)[1]
        src = self.base
        self.assertEqual(src.count(f'[ "$TOP" = {TOP4_REAL} ]'), 1)
        src = src.replace(f'[ "$TOP" = {TOP4_REAL} ]', f'[ "$TOP" = {self.top} ]', 1)
        src = src.replace(f'[ "$TOP" = {self.top} ] || stop "TOP is not this package\'s" ;;',
                          f'[ "$TOP" = /nowhere ] || stop "TOP is not this package\'s" ;;', 1)
        self.job.write_text(src)
        self.jsha = sha(src.encode())
        (self.w / REL / "sbatch_tapestage.sh").write_text(src)
        tn = self.specs["submit4"].split(":")[0]
        rows = [(self.jsha if b.endswith("/sbatch_tapestage.sh") else a, b) for a, b in self.rows
                if "/tables/" not in b or b == tn]
        (self.top / "work/bound.sha256").write_text("".join(f"{a}  {b}\n" for a, b in rows))

    def test_submit4_runs_the_stager_on_both_groups(self):
        r = self.go(str(self.top), self.M, "submit4", self.specs["submit4"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.py_calls(), [f"py -I -B -u {self.top}/work/stage_tape.py --table "
                                           f"{self.w}/{self.specs['submit4']} --groups e5b,elat --dest-top {self.top} "
                                           f"--hsi {self.d}/bin/hsi"])

    def test_submit4_refuses_another_top_and_another_runs_table(self):
        r = self.go(str(self.d / "elsewhere"), self.M, "submit4", self.specs["submit4"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("TOP is not this package's run-4 TOP", r.stdout)
        r = self.go(str(self.top), self.M, "submit4", self.specs["submit3h"], self.ssha, self.jsha)
        self.assertEqual(r.returncode, 2)
        self.assertIn("tables/stage4.json:<sha256>", r.stdout)
        self.assertEqual(self.py_calls(), [])


class Fetch4(unittest.TestCase):
    """fetch_tapestage.sh fetch4: run 4's TOP."""
    setUp, tearDown = Fetch.setUp, Fetch.tearDown

    def test_fetch4_reads_its_own_top_only(self):
        src = self.script.read_text()
        top = self.d / "fetch4"
        (top / "work").mkdir(parents=True)
        (top / "RECEIPT.json").write_text('{"verdict": "RUN4"}\n')
        self.assertEqual(src.count(f"TOP4={TOP4_REAL}\n"), 1)
        self.script.write_text(src.replace(f"TOP4={TOP4_REAL}\n", f"TOP4={top}\n", 1))
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"])
        r = subprocess.run(["bash", str(self.script), "fetch4"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('{"verdict": "RUN4"}', r.stdout)
        self.assertNotIn("data_b21_j121", r.stdout)
        r = subprocess.run(["bash", str(self.script), "fetch5"], capture_output=True, text=True, env=e, timeout=60)
        self.assertEqual(r.returncode, 2)


class Launcher4(unittest.TestCase):
    """connect_tapestage.sh submit4 / fetch4: ONE destination, DEST_E, for both run-4 groups."""
    M = Launcher.M
    tearDown, go = Launcher.tearDown, Launcher.go

    def setUp(self):
        Launcher.setUp(self)
        c = (self.pkg / "connect_tapestage.sh").read_text()
        c, n = re.subn(r"^DEST_E=.*$", lambda _: f"DEST_E={self.d}/dest/e", c, flags=re.M)
        self.assertEqual(n, 1)
        (self.d / "dest/e").mkdir()
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        s = (self.d / "bin/ssh").read_text()
        self.assertEqual(s.count('*" -s send"|*" -s send2")'), 1)
        (self.d / "bin/ssh").write_text(s.replace('*" -s send"|*" -s send2")', '*" -s send"|*" -s send2"|*" -s send4")', 1))

    def use_synthetic_table4(self):
        e5b = {rel: os.urandom(100 + i) for i, rel in enumerate(E5B_RELS)}
        elat = {rel: os.urandom(150 + i) for i, rel in enumerate(ELAT_RELS)}
        raw = (json.dumps(table4(e5b, elat, "/pscratch/sd/j/josephrb/fd-ct-5b-20261030"), indent=1, sort_keys=True)
               + "\n").encode()
        rel = f"{REL}/tables/syn4.json"
        (self.d / "repo" / rel).write_bytes(raw)
        c = (self.pkg / "connect_tapestage.sh").read_text()
        c, n = re.subn(r'^TABLE_SPEC4=".*"$', lambda _: f'TABLE_SPEC4="{rel}:{sha(raw)}"', c, flags=re.M)
        self.assertEqual(n, 1)
        (self.pkg / "connect_tapestage.sh").write_text(c)
        self.sha = sha(c.encode())
        self.syn4_spec = f"{rel}:{sha(raw)}"
        return {**{"e5b/" + r: b for r, b in e5b.items()}, **{"elat/" + r: b for r, b in elat.items()}}

    def test_submit4_checks_the_one_bound_block(self):
        r = self.go("submit4", self.M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("blinding: 5 bound table files", r.stdout)
        self.assertIn("pins: the 7 bound files are their blobs at M", r.stdout)
        r = self.go("submit4", self.M, T_CHANGED=f"{REL}/tables/stage4.json")
        self.assertEqual(r.returncode, 7, r.stdout)
        r = self.go("submit", self.M, T_CHANGED=f"{REL}/tables/stage4.json")
        self.assertEqual(r.returncode, 7, r.stdout)                 # ONE block: run 1 checks run 4's table too
        r = self.go("submit4", self.M)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue((self.d / "ssh.log").read_text().splitlines()[-1].endswith(f"bash -s {self.M} submit4"))

    def test_fetch4_sends_into_the_one_destination(self):
        files = self.use_synthetic_table4()
        stream = self.d / "stream4.tar"
        make_stream4(stream, files, self.syn4_spec)
        r = self.go("fetch4", T_SEND=str(stream))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        calls = (self.d / "ssh.log").read_text().splitlines()
        self.assertTrue(calls[-2].endswith("bash -s fetch4"), calls[-2])
        self.assertTrue(calls[-1].endswith("/bin/bash --noprofile --norc -s send4"), calls[-1])
        out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith("fetch4-")][-1]
        rec = json.loads((out / "recv.json").read_text())
        self.assertEqual((rec["verdict"], rec["files"], rec["counts_for_item5"]), ("PASS", 42, True))
        for dest, data in files.items():
            self.assertEqual((self.d / "dest/e" / dest.split("/", 1)[1]).read_bytes(), data)

    def test_a_fetch4_partial_exits_5(self):
        files = self.use_synthetic_table4()
        gone = "elat/dumps/lat_PB_bkg.npz"
        stream = self.d / "stream4.tar"
        make_stream4(stream, {k: v for k, v in files.items() if k != gone}, self.syn4_spec, unstaged=[gone])
        r = self.go("fetch4", T_SEND=str(stream))
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertIn("step t ssh_rc=0 recv_rc=3", r.stdout)
        out = [p for p in sorted((self.d / "out").iterdir()) if p.name.startswith("fetch4-")][-1]
        rec = json.loads((out / "recv.json").read_text())
        self.assertEqual((rec["verdict"], rec["counts_for_item5"], [x["dest"] for x in rec["unreceived"]]),
                         ("PARTIAL", False, [gone]))

    def test_fetch4_refuses_a_nonempty_destination_or_a_parent_not_exactly_0700(self):
        self.use_synthetic_table4()
        (self.d / "dest/e/x").write_text("x")
        r = self.go("fetch4", "--check-only")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("dest/e is not empty", r.stdout)
        (self.d / "dest/e/x").unlink()
        self.assertEqual(self.go("fetch4", "--check-only").returncode, 0)
        for mode in (0o750, 0o500, 0o1700):
            with self.subTest(mode=oct(mode)):
                os.chmod(self.d / "dest", mode)
                try:
                    r = self.go("fetch4", "--check-only")
                finally:
                    os.chmod(self.d / "dest", 0o700)
                self.assertEqual(r.returncode, 3, r.stdout)
        (self.d / "dest/g5").mkdir()
        (self.d / "dest/g5/x").write_text("run 3's destination is not run 4's")
        self.assertEqual(self.go("fetch4", "--check-only").returncode, 0)
        for args in (("fetch4", "x"), ("submit4",), ("submit5", self.M)):
            self.assertEqual(self.go(*args).returncode, 2)


class Generator4(unittest.TestCase):
    """make_tapestage.py's run-4 table: every pin and size from a committed record, the cross-checks, and drift."""

    def setUp(self):
        self.t = json.loads((HERE / "tables/stage4.json").read_text())

    def test_the_table_is_the_generated_one(self):
        self.assertEqual((HERE / "tables/stage4.json").read_bytes(), mk.table4_bytes())

    def test_the_e5b_pins_are_the_inventory_rows_and_cross_checked(self):
        inv = (REPO / mk.INV5B).read_text().splitlines()
        e5b = self.t["groups"]["e5b"]
        self.assertEqual(sorted(m["dest"] for m in e5b["members"]), sorted("e5b/" + r for r in E5B_RELS))
        rpd = json.loads((REPO / mk.RPD_STAGE0).read_text())["inputs_sha256"]
        crossed = 0
        for m in e5b["members"]:
            first = m["pin"].split("; ")[0]
            self.assertEqual(first.rsplit(":", 1)[0], mk.INV5B)
            self.assertEqual(inv[int(first.rsplit(":", 1)[1]) - 1], f"{m['sha256']}  /{m['member']}")
            self.assertIsNone(m["bytes"])
            rel = m["dest"][len("e5b/"):]
            if "5b/" + rel in rpd:
                crossed += 1
                self.assertEqual(rpd["5b/" + rel], m["sha256"])
                self.assertIn(f"{mk.RPD_STAGE0}:inputs_sha256.5b/{rel}", m["pin"])
            if rel.startswith("truth/"):
                p = rel[len("truth/truth_"):-len(".npz")]
                files = json.loads((REPO / mk.CHECK5B[p]).read_text())["files"]
                self.assertEqual(files["truth"], [mk.FD5B_DIR + rel, m["sha256"]])
                self.assertIn(f"{mk.CHECK5B[p]}:files.truth", m["pin"])
        self.assertEqual(crossed, 25)                               # RPD's PA/PB unfolds and the 3 truths
        log = (REPO / mk.PLOG5B).read_text()
        src = e5b["source"]
        self.assertIn(f"tar {src['sha256']}  /pscratch/", log)
        self.assertIn(f" bytes={src['bytes']}\n", log)
        self.assertIn(f"{src['md5']} (md5) {mk.TAR5B}\n", log)
        self.assertTrue((REPO / mk.TSHA5B).read_text().startswith(src["sha256"] + "  "))
        self.assertEqual((src["hpss"], src["pscratch_copy"]), (mk.TAR5B, None))
        self.assertIn("Removing leading `/' from member names", log)          # members drop the leading /
        self.assertTrue(all(not m["member"].startswith("/") for m in e5b["members"]))

    def test_the_elat_pins_and_sizes_are_the_records(self):
        line = json.loads((REPO / mk.EAV_INV).read_text().splitlines()[mk.EAV_LINE - 1])
        self.assertEqual(line["path"], mk.FD5B_DIR + "dumps")
        elat = self.t["groups"]["elat"]["members"]
        self.assertEqual(sorted(m["dest"] for m in elat), sorted("elat/" + r for r in ELAT_RELS))
        for m in elat:
            name = m["dest"].rsplit("/", 1)[1]
            p = name.split("_")[1].split(".")[0]
            key = "lat_bkg" if "_bkg" in name else "lat_npz"
            self.assertEqual(json.loads((REPO / mk.CHECK5B[p]).read_text())["files"][key], [m["member"], m["sha256"]])
            self.assertEqual((m["bytes"], m["sha256"]), (line["entries"][name]["stat"]["size"],
                                                         line["entries"][name]["sha256"]))
        tsv = (REPO / "docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv").read_text()
        for m in elat:                                               # INPUTS.tsv lists the same bytes and sha256
            self.assertIn(f"\t{m['member']}\t{m['bytes']}\t{mk.EAV_INV}:{mk.EAV_LINE}\t{m['sha256']}\t", tsv)

    def test_the_bound_and_the_quota_need(self):
        line = json.loads((REPO / mk.EAV_INV).read_text().splitlines()[mk.EAV_LINE - 1])["entries"]
        src = self.t["groups"]["e5b"]["source"]
        self.assertEqual(src["non_lat_all_bytes_at_most"],
                         src["bytes"] - line["lat_ALL.npz"]["stat"]["size"] - line["lat_ALL_bkg.npz"]["stat"]["size"])
        self.assertLess(src["non_lat_all_bytes_at_most"], st.UNPINNED_BUDGET)
        login = (HERE / "login_tapestage.sh").read_text()
        need = int(re.search(r"^NEED_KIB_SUBMIT4=(\d+)$", login, re.M)[1])
        elat = sum(m["bytes"] for m in self.t["groups"]["elat"]["members"])
        self.assertEqual(need, math.ceil(1.5 * (elat + st.UNPINNED_BUDGET) / 1024))
        spec = f"{REL}/tables/stage4.json:{sha((HERE / 'tables/stage4.json').read_bytes())}"
        self.assertIn(f'TABLE4="{spec}"\n', login)
        self.assertIn(f'TABLE_SPEC4="{spec}"\n', (HERE / "connect_tapestage.sh").read_text())
        self.assertEqual((self.t["schema"], self.t["dest_top"]), ("stage0fetch-run4/1", TOP4_REAL))

    def test_the_stager_and_the_receiver_accept_the_generated_table(self):
        import recv_stage0 as rv
        spec = f"{HERE}/tables/stage4.json:{sha((HERE / 'tables/stage4.json').read_bytes())}"
        t = st.load_table(spec)                                     # the real FD5B_DIR, exact names and md5 rules
        self.assertEqual({g: len(x["members"]) for g, x in t["groups"].items()}, {"e5b": 36, "elat": 6})
        self.assertEqual(st.RUNS["stage0fetch-run4/1"], ("elat", "e5b"))
        groups, pins = rv.load_table(spec)
        self.assertEqual((sorted(groups), len(pins)), (["e5b", "elat"], 42))
        self.assertEqual(sorted(rv.run4_sources(spec)), sorted(pins))

    def test_a_drifted_record_is_caught(self):
        with tempfile.TemporaryDirectory(prefix="make4-") as tmp:
            d = Path(tmp)
            pkg = d / REL
            shutil.copytree(HERE, pkg, ignore=shutil.ignore_patterns("__pycache__"))
            for rel in ("docs/orchestration/fleet-power/render_power.py", "docs/orchestration/fleet-power/power_linux.sh",
                        "docs/orchestration/fleet-power/render_portable.py", "docs/orchestration/fleet-power/portable.sh",
                        "docs/orchestration/fleet-power/awake_linux.sh", "docs/orchestration/fleet-power/ledger_linux.sh",
                        mk.INV, mk.PLOG, mk.MANIFEST, mk.PSCR, mk.A3, mk.HTARLOG, mk.HSUMS, mk.RPD_TSV, mk.RPD_SUMS,
                        mk.RPD_HTARLOG, mk.RB_SUMS, mk.RB_DECL, mk.G5_BUILD, mk.G5_SUMS, mk.A9_OUT, *mk.RECORDS4):
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, d / rel)

            def run():
                return subprocess.run([sys.executable, "-I", "-B", str(pkg / "make_tapestage.py"), "--check"],
                                      capture_output=True, text=True, timeout=120)
            self.assertEqual(run().returncode, 0)                    # the copy is complete
            t = self.t["groups"]
            truth = [m for m in t["e5b"]["members"] if m["dest"] == "e5b/truth/truth_PB.npz"][0]["sha256"]
            pc = [m for m in t["e5b"]["members"] if m["dest"] == "e5b/unf/PC/5b_PC_b3003_j-.npz"][0]["sha256"]
            lat = [m for m in t["elat"]["members"] if m["dest"] == "elat/dumps/lat_PB.npz"][0]
            src = t["e5b"]["source"]
            ent = json.loads((REPO / mk.EAV_INV).read_text().splitlines()[mk.EAV_LINE - 1])["entries"]["lat_ALL.npz"]
            size_all = ent["stat"]["size"]
            cases = (
                (mk.INV5B, f"{truth}  /", f"{'a' * 64}  /", "not "),             # stage0.json / check_PB cross-checks
                (mk.INV5B, f"{pc}  /", f"{'b' * 64}  /", "DRIFT"),               # an INVENTORY-only pin: the table drifts
                (mk.INV5B, "/unf/PC/5b_PC_b3003_j-.npz\n", "/unf/PC/5b_PC_b3011_j-.npz\n", "35 5B INVENTORY rows"),
                (mk.CHECK5B["PB"], lat["sha256"], "c" * 64, "is not"),         # check vs the eavail inventory
                (mk.EAV_INV, f'"size": {lat["bytes"]},', f'"size": {lat["bytes"] + 1},', "DRIFT"),
                (mk.RPD_STAGE0, truth, "d" * 64, "not "),
                (mk.PLOG5B, f"{src['md5']} (md5)", f"{'e' * 32}x(md5)", "the 5B tar's md5: 0 matches"),
                (mk.TSHA5B, src["sha256"], "f" * 64, "disagrees"),
                (mk.PLOG5B, f"( {src['bytes']} bytes,", f"( {src['bytes'] + 1} bytes,", "disagrees"),
                (mk.CHECK5B["PB"], truth, "9" * 64, "files.truth is"),          # check_PB's truth alone
                (mk.INV5B, f"{ent['sha256']}  /", f"{'7' * 64}  /", "lat_ALL.npz is not its"),
                (mk.EAV_INV, f'"size": {size_all},', f'"size": {size_all + 8000000000},', "do not fit"),
                (mk.CHECK5B["PB"], "/dumps/lat_PB.npz", "/dumps/lat_PB2.npz", "files.lat_npz is not"),
                (mk.EAV_INV, '"path": "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps"',
                 '"path": "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps2"', "is not the"),
            )
            for rel, old, new, msg in cases:
                with self.subTest(rel=rel, msg=msg):
                    text = (REPO / rel).read_text()
                    self.assertGreaterEqual(text.count(old), 1, old)
                    (d / rel).write_text(text.replace(old, new))
                    try:
                        r = run()
                        self.assertNotEqual(r.returncode, 0)
                        self.assertIn(msg, r.stdout + r.stderr)
                    finally:
                        shutil.copy(REPO / rel, d / rel)
            self.assertEqual(run().returncode, 0)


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


if __name__ == "__main__":
    unittest.main(verbosity=1)
