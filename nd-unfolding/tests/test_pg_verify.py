"""Controls for COVFIX PG's slot-1 verification (state/2d-closeout/covfix-20261122/pg/PLAN-SLOT1-PROBE.md, approved,
with the director's rulings): pg_verify.py (members-check, tool-check, trace-check), the record builder's tarball
member listing, and run_gevgen_v3.sh's open-trace prefix. No GENIE, ROOT, CVMFS or real strace is used.

Run: python3 -B -m pytest -q nd-unfolding/tests/test_pg_verify.py
"""
import hashlib
import importlib.util
import io
import json
import re
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
GENIE = REPO / "3d-unfolding" / "genie"
RECORD_DIR = REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/record"
sys.path.insert(1, str(GENIE))
import pg_verify as V  # noqa: E402

_spec = importlib.util.spec_from_file_location("build_record", RECORD_DIR / "build_record.py")
BR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BR)
F1_RUN = subprocess.run(["git", "-C", os.environ.get("PG_GIT_ROOT") or str(REPO), "show",   # a sandbox has no git
                         "54a5c71b7^:3d-unfolding/genie/run_gevgen_v3.sh"],
                        capture_output=True, text=True, check=True).stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="pgv-", dir="/tmp")))
        self.addCleanup(self.clean)

    def clean(self):
        for d, _, _ in os.walk(self.tmp):
            os.chmod(d, 0o755)
        shutil.rmtree(self.tmp, ignore_errors=True)


# ------------------------------------------------------------------------------------------------ members, the listing

def make_tar(path, entries):
    """entries: [(name, kind, data_or_target)] with kind file, dir, sym or hard."""
    with tarfile.open(path, "w:bz2") as tf:
        for name, kind, x in entries:
            ti = tarfile.TarInfo(name)
            if kind == "file":
                ti.size = len(x)
                ti.mode = 0o644
                tf.addfile(ti, io.BytesIO(x))
                continue
            ti.type = {"dir": tarfile.DIRTYPE, "sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE,
                       "fifo": tarfile.FIFOTYPE}[kind]
            ti.mode = 0o755
            if kind in ("sym", "hard"):
                ti.linkname = x
            tf.addfile(ti)


GOOD = [("genie_xsec/v3_04_00", "dir", None),                                       # the real shape: no container member
        ("genie_xsec/v3_04_00/NULL", "dir", None), ("genie_xsec/v3_04_00/NULL/Q", "dir", None),
        ("genie_xsec/v3_04_00/NULL/Q/data", "dir", None),
        ("genie_xsec/v3_04_00/NULL/Q/data/gxspl-NUsmall.xml", "file", b"<spl/>\n"),
        ("genie_xsec/v3_04_00/NULL/Q/data/gxspl-FNALsmall.xml", "sym", "gxspl-NUsmall.xml"),
        ("genie_xsec/v3_04_00/NULL/Q/data/README", "file", b"version v3_04_00 qualifier Q\n")]


class Members(Tmp):
    def test_listing_records_types_shas_and_link_targets(self):
        make_tar(self.tmp / "t.tar.bz2", GOOD)
        m = BR.members(str(self.tmp / "t.tar.bz2"))
        self.assertEqual(m["genie_xsec/v3_04_00/NULL/Q/data/gxspl-NUsmall.xml"]["sha256"], sha(b"<spl/>\n"))
        self.assertEqual(m["genie_xsec/v3_04_00/NULL/Q/data/gxspl-FNALsmall.xml"],
                         {"type": "symlink", "target": "gxspl-NUsmall.xml", "mode": "0o755"})
        self.assertEqual(m["genie_xsec/v3_04_00"]["type"], "dir")
        self.assertNotIn("genie_xsec", m)

    def test_listing_refusals(self):
        for i, bad in enumerate(([("/abs", "file", b"x")], [("a/../b", "file", b"x")],
                                 [("a", "dir", None), ("a/l", "sym", "../../etc/passwd")],
                                 [("a", "dir", None), ("a/l", "sym", "/etc/passwd")],
                                 [("a/h", "hard", "nowhere")], [("a/f", "fifo", None)],
                                 [("a", "file", b"x"), ("a", "file", b"y")])):
            with self.subTest(i):
                make_tar(self.tmp / f"b{i}.tar.bz2", bad)
                with self.assertRaises(BR.RecordError):
                    BR.members(str(self.tmp / f"b{i}.tar.bz2"))
        make_tar(self.tmp / "ok.tar.bz2", [("a", "dir", None), ("a/b", "dir", None), ("a/b/l", "sym", "../x")])
        self.assertEqual(BR.members(str(self.tmp / "ok.tar.bz2"))["a/b/l"]["target"], "../x")   # inside the tree

    def install(self):
        make_tar(self.tmp / "t.tar.bz2", GOOD)
        root = self.tmp / "products"
        root.mkdir()
        with tarfile.open(self.tmp / "t.tar.bz2") as tf:
            tf.extractall(root)
        for d, dirs, files in os.walk(root / "genie_xsec"):
            for f in files:
                if not os.path.islink(os.path.join(d, f)):
                    os.chmod(os.path.join(d, f), 0o444)
            os.chmod(d, 0o555)
        (root / ".upsfiles").mkdir()
        (root / ".upsfiles/dbconfig").write_text("db\n")
        os.chmod(root / ".upsfiles/dbconfig", 0o444)
        os.chmod(root / ".upsfiles", 0o555)
        return root, BR.members(str(self.tmp / "t.tar.bz2"))

    def test_members_check(self):
        root, m = self.install()
        self.assertEqual(V.members_check(str(root), m), [])
        data = root / "genie_xsec/v3_04_00/NULL/Q/data"
        for change, want in (("extra", "members-extra: "), ("missing", "members-missing: "), ("bytes", "members-sha: "),
                             ("writable", "members-writable: "), ("retarget", "members-link: "), ("type", "members-type: ")):
            with self.subTest(change):
                self.clean()
                self.tmp.mkdir(parents=True)
                root, m = self.install()
                os.chmod(data, 0o755)
                f = data / "README"
                if change == "extra":
                    (data / "ModelConfiguration.xml").write_text("x")
                elif change == "missing":
                    os.chmod(f, 0o644); f.unlink()
                elif change == "bytes":
                    os.chmod(f, 0o644); f.write_text("other\n"); os.chmod(f, 0o444)
                elif change == "writable":
                    os.chmod(f, 0o644)
                elif change == "retarget":
                    (data / "gxspl-FNALsmall.xml").unlink(); (data / "gxspl-FNALsmall.xml").symlink_to("README")
                elif change == "type":
                    os.chmod(f, 0o644); f.unlink(); f.mkdir()
                os.chmod(data, 0o555)
                self.assertTrue(any(p.startswith(want) for p in V.members_check(str(root), m)), V.members_check(str(root), m))


# ---------------------------------------------------------------------------------------------------------- tool-check

FAKE_STRACE = r'''#!/bin/sh
# a stand-in for strace: -f -q -e SET -o OUT CMD ARG; writes one open of ARG, as strace would
while [ "$1" != "-o" ]; do shift; done; out=$2; shift 2
"$@" > /dev/null; rc=$?
MODE
exit $rc
'''
MODES = {"good": 'printf \'4242 openat(AT_FDCWD, "%s", O_RDONLY) = 3\\n4242 +++ exited with 0 +++\\n\' "$2" > "$out"',
         "no-open": 'printf \'4242 +++ exited with 0 +++\\n\' > "$out"',
         "killed": 'printf \'4242 openat(AT_FDCWD, "%s", O_RDONLY) = 3\\n4242 +++ killed by SIGKILL +++\\n\' "$2" > "$out"',
         "truncated": 'printf \'4242 openat(AT_FDCWD, "%s", O_RDONLY) = 3\\n4242 +++ exited with 0 +++\' "$2" > "$out"',
         "empty": ': > "$out"', "none": ':',
         "rc": 'printf \'4242 openat(AT_FDCWD, "%s", O_RDONLY) = 3\\n4242 +++ exited with 0 +++\\n\' "$2" > "$out"; exit 3'}


def fd_farm(d, target):
    """A stand-in for /proc/self/fd on macOS, which cannot exec /dev/fd/N: a link per descriptor number to target.
    Real descriptor execution is a Linux fact, exercised on the node by the probe's own strace self-test."""
    d.mkdir(exist_ok=True)
    for n in range(3, 256):
        q = d / str(n)
        if q.is_symlink():
            q.unlink()
        q.symlink_to(target)
    return str(d)


class ToolCheck(Tmp):
    def tool(self, mode):
        p = self.tmp / f"strace-{mode}"
        p.write_text(FAKE_STRACE.replace("MODE", MODES[mode]))
        p.chmod(0o755)
        return p

    def run_check(self, path, pin, self_test=True):
        out = io.StringIO()
        import contextlib
        orig = V.FD_DIR
        if not os.path.isdir("/proc/self/fd") and Path(path).exists():
            V.FD_DIR = fd_farm(self.tmp / "fd", Path(path).resolve())
        try:
            with contextlib.redirect_stdout(out):
                rc = V.main(["tool-check", "--path", str(path), "--sha256", pin] + (["--self-test"] if self_test else []))
        finally:
            V.FD_DIR = orig
        return rc, json.loads(out.getvalue())

    def test_pin_and_self_test(self):
        p = self.tool("good")
        rc, rec = self.run_check(p, sha(p.read_bytes()))
        self.assertEqual((rc, rec["problems"]), (0, []))
        rc, rec = self.run_check(p, "0" * 64)
        self.assertEqual(rc, 1)
        self.assertIn("tool-sha: the sha256 differs from the pin", rec["problems"])
        for mode, want in (("no-open", "the self-test's open is not in the trace"), ("killed", "was killed"),
                           ("truncated", "last line is truncated"), ("empty", "the trace is empty"),
                           ("none", "the trace is empty"), ("rc", "strace exited 3")):
            with self.subTest(mode):
                p = self.tool(mode)
                rc, rec = self.run_check(p, sha(p.read_bytes()))
                self.assertEqual(rc, 1)
                self.assertTrue(any(want in x for x in rec["problems"]), rec["problems"])

    def test_a_link_or_missing_tool_is_refused(self):
        p = self.tool("good")
        (self.tmp / "link").symlink_to(p)
        self.assertEqual(self.run_check(self.tmp / "link", sha(p.read_bytes()))[0], 1)
        self.assertEqual(self.run_check(self.tmp / "nothing", "0" * 64)[0], 1)

    def test_the_hashed_descriptor_is_the_executed_one(self):
        p = self.tool("good")
        seen = []
        orig = V.subprocess.run

        def spy(argv, **kw):
            seen.append((argv[0], kw.get("pass_fds")))
            return orig(argv, **kw)
        V.subprocess.run = spy
        try:
            self.assertEqual(self.run_check(p, sha(p.read_bytes()))[0], 0)
        finally:
            V.subprocess.run = orig
        exe, fds = seen[0]
        self.assertEqual(exe.rsplit("/", 1)[1], str(fds[0]))                     # the descriptor that was hashed


# --------------------------------------------------------------------------------------------------------- trace-check

class Trace(Tmp):
    """A stub CVMFS repository with a genie product and a ROOT product, a private product and a W."""

    def setUp(self):
        super().setUp()
        t = self.tmp
        self.repo = t / "cvmfs"
        self.genie = self.repo / "products/genie/v3_04_00"
        self.rootp = self.repo / "products/root/v6_22_08d"
        self.priv = t / "products"
        self.W = t / "Wgenie"                      # a W whose own path contains "genie"
        cfg = self.genie / "Linux64bit+3.10-2.17-e20-prof/GENIE-Generator/config"
        lib = self.genie / "Linux64bit+3.10-2.17-e20-prof/lib"
        for d in (cfg / "G21_11a", cfg / "G18_01a", lib, self.genie / "Linux64bit+3.10-2.17-e20-prof/bin",
                  self.rootp / "etc", self.priv / "genie_xsec/data", self.W / "splines"):
            d.mkdir(parents=True)
        self.files = {}
        C = "Linux64bit+3.10-2.17-e20-prof/GENIE-Generator/config"
        for rel in (f"{C}/G21_11a/ModelConfiguration.xml", f"{C}/G21_11a/EventGenerator.xml",
                    f"{C}/G21_11a/TuneGeneratorList.xml", f"{C}/master_config.xml", f"{C}/SuSAv2MECPXSec.xml",
                    "Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG-3.04.00.so", f"{C}/CommonParam.xml",
                    f"{C}/G18_01a/CommonParam.xml", "Linux64bit+3.10-2.17-e20-prof/bin/gevgen",
                    "Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.rootmap"):
            (self.genie / rel).write_text(rel)
            self.files[rel] = str(self.genie / rel)
        (lib / "libGFwEG.so").symlink_to("libGFwEG-3.04.00.so")
        (self.rootp / "etc/system.rootrc").write_text("rootrc")
        self.spline = self.W / "splines/G21_11a_00_000_CH.xml.gz"
        self.spline.write_bytes(b"spline")
        (self.W / "flux.root").write_bytes(b"flux")
        self.manifest = {"genie/v3_04_00/" + k: {"type": "file", "sha256": sha(Path(v).read_bytes())}
                         for k, v in self.files.items()}
        self.manifest["genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.so"] = {
            "type": "symlink", "target": "libGFwEG-3.04.00.so"}
        # the tune's own directory, so GENIE walks it (a custom tune's list); Round9 removes it, as for G21_11a_00_000
        self.manifest[f"genie/v3_04_00/{C}/G21_11a/G21_11a_00_000"] = {"type": "dir", "mode": "0o755"}
        self.record = {"tunes": {"G21_11a_00_000": {
            "model_configuration": f"{C}/G21_11a/ModelConfiguration.xml", "event_generator": f"{C}/G21_11a/EventGenerator.xml",
            "tune_generator_list": f"{C}/G21_11a/TuneGeneratorList.xml",
            "ccqe": {"registry": {"file": f"{C}/SuSAv2MECPXSec.xml"}},
            "2p2h": {"registry": {"file": f"{C}/SuSAv2MECPXSec.xml"}},
            "search_dirs": [f"{C}/G21_11a/G21_11a_00_000", f"{C}/G21_11a", C]}}}
        self.private = {}
        self.xdata = str(self.priv / "genie_xsec/data")
        self.C = C

    def search_list(self, tuned=True):
        """GENIE R-3_04_00's XML search list (XmlParserUtils GetXMLPathList): GXMLPATH, the tune's and its CMC
        directory once the tune is configured, $GENIE/config, then $GENIE/src/Tools/Flux/GNuMINtuple."""
        cfg = f"{self.genie}/{self.C}"
        own = [f"{cfg}/G21_11a/G21_11a_00_000"] if getattr(self, "own_dir", True) else []   # only a custom tune's
        mid = own + [f"{cfg}/G21_11a"] if tuned else []
        return [self.xdata] + mid + [cfg, f"{self.genie}/Linux64bit+3.10-2.17-e20-prof/GENIE-Generator/src/Tools/Flux/GNuMINtuple"]

    def xml(self, path, pid=100, tuned=True, recheck=True, fd=4):
        """The real lookup of one XML file: GetXMLFilePath's access(F_OK) walk to the first directory that has it,
        AlgConfigPool's AccessPathName of the chosen path, then libxml2's open."""
        d, b = path.rsplit("/", 1)
        out = []
        for x in self.search_list(tuned):
            if x == d:
                out.append(f'{pid} access("{path}", F_OK) = 0')
                break
            out.append(f'{pid} access("{x}/{b}", F_OK) = -1 ENOENT (No such file or directory)')
        else:
            raise AssertionError(f"{path} is not on GENIE's list")
        if recheck:
            out.append(f'{pid} access("{path}", F_OK) = 0')
        return out + [f'{pid} openat(AT_FDCWD, "{path}", O_RDONLY) = {fd}']

    def good_lines(self):
        g, C = self.genie, self.C
        return ([f'100 execve("{g}/Linux64bit+3.10-2.17-e20-prof/bin/gevgen", ["gevgen", "-n", "1"], 0x7ffd /* 40 vars */) = 0',
                 f'100 openat(AT_FDCWD, "{self.spline}", O_RDONLY) = 3']
                + self.xml(f"{g}/{C}/G21_11a/ModelConfiguration.xml")
                + self.xml(f"{g}/{C}/G21_11a/EventGenerator.xml")
                + self.xml(f"{g}/{C}/G21_11a/TuneGeneratorList.xml")
                + self.xml(f"{g}/{C}/master_config.xml")[:-1]
                + [f'100 openat(AT_FDCWD, "{g}/{C}/master_config.xml", O_RDONLY <unfinished ...>',
                   '101 openat(AT_FDCWD, "/etc/ld.so.cache", O_RDONLY|O_CLOEXEC) = 5',
                   '100 <... openat resumed>) = 4']
                + self.xml(f"{g}/{C}/SuSAv2MECPXSec.xml")
                + [f'100 openat(AT_FDCWD, "{g}/Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.so", O_RDONLY|O_CLOEXEC) = 6',
                   f'100 openat(AT_FDCWD, "{g}/Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.rootmap", O_RDONLY) = 6',
                   f'100 openat(AT_FDCWD, "{self.rootp}/etc/system.rootrc", O_RDONLY) = 7',
                   f'100 openat(AT_FDCWD, "{self.W}/flux.root", O_RDONLY) = 8',
                   '100 openat(AT_FDCWD, "genie-mcjob-123456789.status", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 9',
                   '101 +++ exited with 0 +++', '100 +++ exited with 0 +++'])

    def check(self, lines=None, rc=0, role="gevgen", spline_sha=None, text=None, cwd=None, gxmlpath=None, **kw):
        text = text if text is not None else "\n".join(lines if lines is not None else self.good_lines()) + "\n"
        return V.trace_check(text, rc, role, "G21_11a_00_000", str(self.spline), spline_sha or sha(b"spline"),
                             cwd or str(self.W), self.record, self.manifest, self.private, str(self.W),
                             {str(self.spline): sha(b"spline")}, genie_root=str(self.genie), repo=str(self.repo),
                             private_root=str(self.priv), gxmlpath=self.xdata if gxmlpath is None else gxmlpath,
                             xsec_data=self.xdata, **kw)

    def assert_fails(self, rec, want):
        self.assertFalse(rec["pass"])
        self.assertTrue(any(p.startswith(want) for p in rec["problems"]), rec["problems"])

    def test_a_good_trace_passes(self):
        rec = self.check()
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertTrue(rec["initial_opened_spline"])
        gated = {x["path"] for x in rec["gated"]}
        self.assertIn(self.files[f"{self.C}/master_config.xml"], gated)          # joined from unfinished + resumed
        self.assertIn(str(self.genie / "Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.so"), gated)   # via the manifest link
        self.assertNotIn(str(self.W / "flux.root"), gated)                       # W's own "genie" does not gate it
        self.assertEqual([x["path"] for x in rec["root_config"]], [str(self.rootp / "etc/system.rootrc")])
        self.assertIn({"call": "access", "path": f"{self.priv}/genie_xsec/data/ModelConfiguration.xml", "ok": False,
                       "errno": "ENOENT", "initial": True}, rec["probes"])
        self.assertEqual([(x["bound_by"], x["path"].rsplit("/", 1)[1]) for x in rec["execs"]], [("genie manifest", "gevgen")])
        self.assertFalse([x for x in rec["probes"] if "genie-mcjob" in x["path"]])      # W's seed-named files stay out
        self.assertEqual(len(rec["defining_files"]), 5)

    def test_completeness(self):
        g = self.good_lines()
        self.assert_fails(self.check(text=""), "empty:")
        self.assert_fails(self.check(rc=1), "strace-rc:")
        self.assert_fails(self.check(g + ["100 +++ killed by SIGKILL +++"]), "killed:")
        self.assert_fails(self.check(text="\n".join(g)), "truncated:")
        self.assert_fails(self.check(g[:-1]), "initial-exit:")
        self.assert_fails(self.check(g + [f'100 openat(AT_FDCWD, "/x", O_RDONLY <unfinished ...>']), "unresumed:")

    def test_the_initial_process_must_open_the_spline(self):
        g = self.good_lines()
        g[0] = g[0].replace("100 ", "101 ", 1)
        self.assert_fails(self.check(["99 access(\"/x\", R_OK) = 0", "99 +++ exited with 0 +++"] + g),
                          "spline-not-opened:")
        self.assert_fails(self.check(spline_sha="0" * 64), "spline-sha:")

    def test_gated_files_match_their_pins_at_their_own_path(self):
        Path(self.files[f"{self.C}/SuSAv2MECPXSec.xml"]).write_text("changed")
        self.assert_fails(self.check(), "gated-mismatch:")

    def test_config_files_from_outside_the_roots(self):
        for path, code in (("/home/u/.rootrc", "config-outside-roots:"),
                           (f"{self.tmp}/x/ModelConfiguration.xml", "config-outside-roots:"),
                           ("/tmp/rootlogon.C", "config-outside-roots:"), (f"{self.tmp}/lib/libGFwEG.so", "so-outside-roots:")):
            with self.subTest(path):
                g = self.good_lines()
                g.insert(1, f'100 openat(AT_FDCWD, "{path}", O_RDONLY) = 3')
                self.assert_fails(self.check(g), code)
        g = self.good_lines()
        g.insert(1, '100 openat(AT_FDCWD, "/etc/localtime", O_RDONLY|O_CLOEXEC) = 3')   # a system file, not config
        self.assertTrue(self.check(g)["pass"])

    def test_search_order(self):
        # read at the first existing path of GXMLPATH, then the tune's search_dirs (the manifest says what exists)
        g = self.good_lines()
        g.insert(2, f'100 newfstatat(AT_FDCWD, "{self.tmp}/elsewhere/master_config.xml", {{st_mode=S_IFREG}}, 0) = 0')
        self.assertTrue(self.check(g)["pass"])                         # a probe that found a duplicate is not a read
        self.private = {"genie_xsec/data/EventGenerator.xml": {"type": "file", "sha256": "0" * 64}}
        self.assert_fails(self.check(), "search-order: EventGenerator.xml read at")      # GXMLPATH shadows the tune's
        self.private = {}
        g = self.good_lines()                                          # another tune's CommonParam.xml (codex B3)
        g.insert(5, f'100 openat(AT_FDCWD, "{self.genie}/{self.C}/G18_01a/CommonParam.xml", O_RDONLY) = 4')
        self.assert_fails(self.check(g), "search-probes: CommonParam.xml read at")       # no search reaches it
        g = self.good_lines()
        g[5:5] = self.xml(f"{self.genie}/{self.C}/CommonParam.xml")
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])

    def test_gxmlpath_must_be_the_tunes_data_dir(self):
        for v in ("", f"{self.xdata}:", f"/elsewhere:{self.xdata}", "/elsewhere"):
            with self.subTest(v):
                self.assert_fails(self.check(gxmlpath=v), "gxmlpath:")

    def test_defining_files(self):
        g = [ln for ln in self.good_lines() if "TuneGeneratorList" not in ln]
        self.assert_fails(self.check(g), "defining-not-opened:")
        mc = Path(self.files[f"{self.C}/G21_11a/ModelConfiguration.xml"])     # a link on disk, followed by the kernel
        mc.rename(mc.with_name("real.xml"))
        mc.symlink_to("real.xml")
        self.assert_fails(self.check(), "defining-link:")
        mc.unlink()
        mc.with_name("real.xml").rename(mc)
        awk = os.path.realpath("/usr/bin/awk")
        g = [ln for ln in self.good_lines() if "TuneGeneratorList" not in ln]
        g[0] = '100 execve("/usr/bin/awk", ["awk"], 0x1 /* 3 vars */) = 0'      # the reduce role's own program
        self.assertTrue(self.check(g, role="reduce", system_pins={awk: V.sha_path(awk)})["pass"])

    def test_relative_paths(self):
        g = [ln for ln in self.good_lines() if "mcjob" not in ln]           # its cwd here is not W
        rel = os.path.relpath(self.W / "flux.root", self.tmp)                   # no '..'
        i = next(k for k, ln in enumerate(g) if "flux.root" in ln)
        g[i] = f'100 openat(AT_FDCWD, "{rel}", O_RDONLY) = 8'
        self.assertTrue(self.check(g, cwd=str(self.tmp))["pass"])                 # against the initial cwd
        g.insert(i, f'100 chdir("{self.W}") = 0')
        self.assert_fails(self.check(g, cwd=str(self.tmp)), "cwd-unknown:")      # after any chdir, relative is unknown
        g = self.good_lines()
        g.insert(1, '100 openat(7, "ModelConfiguration.xml", O_RDONLY) = 3')
        self.assert_fails(self.check(g), "dirfd-relative:")

    def test_escapes_and_writes(self):
        self.assertEqual(V._unescape(r"a\"b\\c\x41\101\n"), 'a"b\\cAA\n')
        ev, _ = V.parse_trace('7 openat(AT_FDCWD, "/a/genie.root", O_WRONLY|O_CREAT, 0644) = 3\n')
        self.assertTrue(ev[0]["write_only"] and ev[0]["creat"])


class Exe(Tmp):
    def test_programs_against_the_manifest(self):
        root = self.tmp / "genie/v3_04_00"
        b = root / "Linux64bit+3.10-2.17-e20-prof/bin"
        b.mkdir(parents=True)
        (b / "gevgen").write_text("gevgen")
        (b / "gspl2root-real").write_text("gspl")
        (b / "gspl2root").symlink_to("gspl2root-real")
        man = {"genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/bin/gevgen": {"type": "file", "sha256": sha(b"gevgen")},
               "genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/bin/gspl2root-real": {"type": "file", "sha256": sha(b"gspl")},
               "genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/bin/gspl2root": {"type": "symlink", "target": "gspl2root-real"}}
        ok = [str(b / "gevgen"), str(b / "gspl2root")]
        self.assertEqual(V.exe_problems(ok, man, genie_root=str(root)), [])
        (self.tmp / "gevgen").write_text("gevgen")                                                   # same bytes, outside
        self.assertTrue(V.exe_problems([str(self.tmp / "gevgen")], man, genie_root=str(root)))
        self.assertTrue(V.exe_problems(["gevgen"], man, genie_root=str(root)))                        # not absolute
        self.assertTrue(V.exe_problems([str(b)], man, genie_root=str(root)))                          # a directory
        (b / "extra").write_text("x")
        self.assertTrue(V.exe_problems([str(b / "extra")], man, genie_root=str(root)))               # not in the manifest
        (b / "gevgen").write_text("changed")
        self.assertTrue(V.exe_problems(ok, man, genie_root=str(root)))                               # other bytes
        (b / "gevgen").write_text("gevgen")
        (self.tmp / "gspl-copy").write_text("gspl")                       # same bytes, but the link leaves the product
        (b / "gspl2root").unlink()
        (b / "gspl2root").symlink_to(self.tmp / "gspl-copy")
        self.assertEqual([p.split(":")[0] for p in V.exe_problems(ok, man, genie_root=str(root))], ["exe-not-manifest"])


# ------------------------------------------------------------------------------------- run_gevgen_v3.sh's trace prefix

STUB = '#!/bin/sh\nprintf "NAME %s\\n" "$(printf "%s " "$@" | tr "\\n" "~")" >> "$PG_ARGV_LOG"\nEXTRA\n'
SETUP = '''export GENIE=/g GENIE_SPLINES_V3="$2/${1}_CH.xml.gz" GENIE_XSEC_TUNE="$1"
export PATH="$PG_STUB_BIN:$PATH"
'''
TRACER = '''#!/bin/sh
printf "strace %s\\n" "$(printf "%s " "$@" | tr "\\n" "~")" >> "$PG_ARGV_LOG"
while [ "$1" != "-o" ]; do shift; done; shift 2
exec "$@"
'''


class Prefix(Tmp):
    def setUp(self):
        super().setUp()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for name, extra in (("gevgen", ""), ("gspl2root", ""), ("gntpc", ""), ("awk", ""),
                            ("sha256sum", ""), ("gzip", 'touch "$2".gz')):
            (self.bin / name).write_text(STUB.replace("NAME", name).replace("EXTRA", extra))
            (self.bin / name).chmod(0o755)
        self.tracer = self.tmp / "tracer"
        self.tracer.write_text(TRACER)
        self.tracer.chmod(0o755)
        self.log = self.tmp / "argv.log"

    def script(self, body, sub):
        d = self.tmp / sub
        d.mkdir()
        if not os.path.isdir("/proc/self/fd"):                 # macOS: see fd_farm
            assert body.count("fdd=/dev/fd") <= 1
            body = body.replace("fdd=/dev/fd", f"fdd={fd_farm(self.tmp / 'fd', self.tracer)}")
        (d / "run_gevgen_v3.sh").write_text(body)
        (d / "setup_genie_v3.sh").write_text(SETUP)
        return d / "run_gevgen_v3.sh"

    def go(self, script, mode, tune="G18_10a_02_11b", fd=None, **env):
        if self.log.exists():
            self.log.unlink()
        w = self.tmp / f"w-{mode}-{len(list(self.tmp.iterdir()))}"
        w.mkdir()
        args = {"reduce": [tune, str(w / "spl")], "graphs": [tune, str(w / "spl"), str(w / "g.root")],
                "genie": [tune, str(w / "spl"), "100", "123456789", str(w / "work"), str(w / "flux.root")],
                "coverage": [tune, str(w / "spl"), str(self.tmp / "cov"), str(w / "flux.root"),
                             str(RECORD_DIR / "Messenger_laconic.xml")]}[mode]
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "PG_ARGV_LOG": str(self.log), "PG_STUB_BIN": str(self.bin)}
        e.update(env)
        kw = {}
        if fd is not None:                       # a real descriptor of the tracer, at whatever number it gets
            fd = os.open(self.tracer, os.O_RDONLY)
            kw["pass_fds"] = (fd,)
            self.addCleanup(os.close, fd)
            e.update({k: (str(fd) if v == "FD" else v) for k, v in env.items()})
        p = subprocess.run(["bash", str(script), mode] + args, env=e, capture_output=True, text=True, cwd=self.tmp, **kw)
        argv = [ln.replace(str(w), "W") for ln in self.log.read_text().splitlines()] if self.log.exists() else []
        return p, argv

    def test_no_inputs_give_f1s_argv_exactly(self):
        f1, pg = self.script(F1_RUN, "f1"), self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        for mode in ("reduce", "graphs", "genie"):
            with self.subTest(mode):
                a, b = self.go(f1, mode)[1], self.go(pg, mode)[1]
                want = {"reduce": "awk", "graphs": "gspl2root", "genie": "gevgen"}[mode]
                self.assertTrue([x for x in a if x.startswith(want + " ")], a)
                self.assertEqual(a, b)

    def test_an_exported_scalar_pg_trace_has_no_effect(self):
        f1, pg = self.script(F1_RUN, "f1"), self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        evil = self.tmp / "evil"
        evil.write_text('#!/bin/sh\necho EVIL >> "$PG_ARGV_LOG"\n"$@"\n')
        evil.chmod(0o755)
        for mode in ("reduce", "graphs", "genie"):
            with self.subTest(mode):
                a = self.go(f1, mode)[1]
                b = self.go(pg, mode, PG_TRACE=str(evil))[1]
                self.assertEqual(a, b)
                self.assertNotIn("EVIL", b)

    def test_valid_inputs_trace_the_command_directly(self):
        pg = self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        f1 = self.script(F1_RUN, "f1")
        tdir = self.tmp / "traces"
        tdir.mkdir()
        for mode, traced in (("genie", (("gevgen", "gevgen"), ("gntpc", "gntpc"))),
                             ("graphs", (("graphs_G18_10a_02_11b", "gspl2root"),)),
                             ("reduce", (("reduce_G18_10a_02_11b", "awk"),))):
            with self.subTest(mode):
                plain = self.go(f1, mode)[1]
                p, argv = self.go(pg, mode, fd=True, PG_STRACE_FD="FD", PG_TRACE_DIR=str(tdir))
                st = [x for x in argv if x.startswith("strace ")]
                self.assertEqual(len(st), len(traced), argv)                    # gntpc too (D1)
                for line, (name, cmd) in zip(st, traced):
                    self.assertEqual(line, f"strace -f -q -e {V.TRACE_SET} -o {tdir}/{name}.trace "
                                           + next(x for x in plain if x.startswith(cmd + " ")))
                    i = argv.index(line)
                    self.assertTrue(argv[i + 1].startswith(cmd + " "))         # strace exec'd the command directly
                self.assertEqual([x for x in argv if not x.startswith("strace ")], plain)

    def test_invalid_inputs_refuse(self):
        pg = self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        tdir = self.tmp / "traces"
        tdir.mkdir()
        (self.tmp / "fd").mkdir(exist_ok=True)
        (self.tmp / "okdir").mkdir()                    # clean: only the rule under test can refuse
        (tdir / "gevgen.trace").write_text("old")
        for i, env in enumerate(({"PG_STRACE_FD": "FD"}, {"PG_TRACE_DIR": str(self.tmp)},
                                 {"PG_STRACE_FD": "x9", "PG_TRACE_DIR": str(self.tmp)},
                                 {"PG_STRACE_FD": "FD", "PG_TRACE_DIR": "okdir"},              # exists, from cwd
                                 {"PG_STRACE_FD": "FD", "PG_TRACE_DIR": f"{self.tmp}/fd/../okdir"},    # exists
                                 {"PG_STRACE_FD": "FD", "PG_TRACE_DIR": f"{self.tmp}/missing"},
                                 {"PG_STRACE_FD": "FD", "PG_TRACE_DIR": str(tdir)},           # gevgen.trace exists
                                 {"PG_STRACE_FD": "999", "PG_TRACE_DIR": str(self.tmp)},
                                 {"PG_STRACE_FD": "2", "PG_TRACE_DIR": str(self.tmp)},       # stdio is never strace
                                 {"PG_STRACE_FD": "0", "PG_TRACE_DIR": str(self.tmp)},
                                 {"PG_STRACE_FD": "02", "PG_TRACE_DIR": str(self.tmp)})):
            with self.subTest(i):
                p, argv = self.go(pg, "genie", fd=True if env.get("PG_STRACE_FD") == "FD" else None, **env)
                self.assertEqual(p.returncode, 2, p.stderr)
                if env.get("PG_STRACE_FD") in ("2", "0", "02", "x9"):
                    self.assertIn("refusing: PG_STRACE_FD is not a descriptor above 2", p.stderr)
                self.assertFalse([x for x in argv if x.startswith("gevgen ")])
        p, argv = self.go(pg, "reduce", fd=True, PG_STRACE_FD="FD", PG_TRACE_DIR="okdir")   # reduce stays in the cwd
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertFalse([x for x in argv if x.startswith("strace ")])

    def test_the_coverage_mode_keeps_stderr_apart(self):                  # round 10: no ROOT line inside a record
        pg = self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        gv = self.bin / "gevgen"
        gv.write_text(gv.read_text() + 'echo "1764271685 NOTICE GEVGDriver : [n] <G.cxx::F (1)> : rec"\n'
                      'echo "Warning in <TFile::Init>: x" >&2\n')
        p, argv = self.go(pg, "coverage")
        self.assertEqual(p.returncode, 0, p.stderr)
        cov = self.tmp / "cov"
        self.assertIn("rec", (cov / "gevgen.log").read_text())
        self.assertNotIn("Warning in", (cov / "gevgen.log").read_text())
        self.assertEqual((cov / "gevgen.err").read_text(), "Warning in <TFile::Init>: x\n")
        (cov / "gevgen.log").unlink()                                       # an earlier stderr file alone refuses
        p, argv = self.go(pg, "coverage")
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIn("refusing to overwrite", p.stderr)
        self.assertFalse([x for x in argv if x.startswith("gevgen ")])

    def test_slot1_reads_its_private_source(self):
        pg = self.script((GENIE / "run_gevgen_v3.sh").read_text(), "pg")
        p, argv = self.go(pg, "reduce", tune="G21_11a_00_000")
        awk = next(x for x in argv if x.startswith("awk "))
        self.assertTrue(awk.rstrip().endswith(" /pscratch/sd/j/josephrb/covfix-pg/products/genie_xsec/v3_04_00/NULL/"
                                     "G2111a00000-k250-e1000/data/gxspl-NUsmall.xml"), awk)
        p, argv = self.go(pg, "reduce", tune="G18_02a_00_000")
        awk = next(x for x in argv if x.startswith("awk "))
        self.assertTrue(awk.rstrip().endswith(" /cvmfs/larsoft.opensciencegrid.org/products/genie_xsec/v3_04_00/NULL/"
                                     "G1802a00000-k250-e1000/data/gxspl-NUsmall.xml"), awk)


if __name__ == "__main__":
    unittest.main()


# ------------------------------------------------------------------ agy's read of 135571b9: real shapes and the gaps

REAL_MEMBERS = json.loads((RECORD_DIR / "G2111a-members.json").read_text())["members"]


def real_shape_tree(root):
    """A tree with the real G2111a listing's names, types and link targets, synthetic bytes; and its pins."""
    pins = {}
    for n, m in sorted(REAL_MEMBERS.items()):
        p = Path(root) / n
        if m["type"] == "dir":
            p.mkdir(parents=True, exist_ok=True)
            pins[n] = {"type": "dir"}
        elif m["type"] == "file":
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(n.encode())
            pins[n] = {"type": "file", "sha256": sha(n.encode())}
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.symlink_to(m["target"])
            pins[n] = {"type": "symlink", "target": m["target"]}
    for d, dirs, files in os.walk(Path(root) / "genie_xsec", topdown=False):
        for f in files:
            if not os.path.islink(os.path.join(d, f)):
                os.chmod(os.path.join(d, f), 0o444)
        os.chmod(d, 0o555)
    up = Path(root) / ".upsfiles"
    up.mkdir()
    (up / "dbconfig").write_text("db\n")
    os.chmod(up / "dbconfig", 0o444)
    os.chmod(up, 0o555)
    return pins


class RealShapes(Tmp):
    def test_the_real_listing_has_no_top_container_member_and_passes(self):
        self.assertNotIn("genie_xsec", REAL_MEMBERS)                          # the shape the stub fixtures missed
        pins = real_shape_tree(self.tmp / "p")
        self.assertEqual(V.members_check(str(self.tmp / "p"), pins), [])

    def test_upsfiles_must_hold_only_a_read_only_dbconfig(self):
        pins = real_shape_tree(self.tmp / "p")
        up = self.tmp / "p/.upsfiles"
        os.chmod(up, 0o755)
        (up / "extra").write_text("x")
        self.assertTrue(any(p.startswith("upsfiles:") for p in V.members_check(str(self.tmp / "p"), pins)))

    def test_tool_check_by_descriptor(self):
        p = self.tmp / "tool"
        p.write_text("#!/bin/sh\n")
        fd = os.open(p, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        import contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(["tool-check", "--fd", str(fd), "--sha256", sha(p.read_bytes())])
        self.assertEqual(rc, 0, out.getvalue())

    @unittest.skipUnless(os.path.isdir("/proc/self/fd"), "untested on this host: no /proc/self/fd (macOS)")
    def test_proc_self_fd_is_a_magic_link(self):
        fd = os.open(__file__, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        with self.assertRaises(OSError):                                       # why tool-check takes --fd, not a path
            os.open(f"/proc/self/fd/{fd}", os.O_RDONLY | os.O_NOFOLLOW)


class TraceGaps(Trace):
    """codes: each failing case names its reason code, so a crash-STOP can never satisfy it."""

    def codes(self, rec):
        return {p.split(":", 1)[0] for p in rec["problems"]}

    def test_a_real_directory_open_is_recorded_not_gated(self):
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.genie}/Linux64bit+3.10-2.17-e20-prof/lib", '
                    'O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 9')
        rec = self.check(g)
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertEqual(rec["directories_opened"], 1)

    def test_slot2_reduce_at_its_real_cvmfs_path(self):
        src = "/cvmfs/larsoft.opensciencegrid.org/products/genie_xsec/v3_04_00/NULL/G1802a00000-k250-e1000/data/gxspl-NUsmall.xml"
        awk = os.path.realpath("/usr/bin/awk")
        text = (f'7 execve("/usr/bin/awk", ["awk"], 0x1 /* 3 vars */) = 0\n7 openat(AT_FDCWD, "{src}", O_RDONLY) = 3\n'
                '7 +++ exited with 0 +++\n')
        args = dict(genie_root=str(self.genie), repo="/cvmfs/larsoft.opensciencegrid.org", private_root=str(self.priv),
                    sha=lambda p: "f" * 64 if p == src else V.sha_path(p), system_pins={awk: V.sha_path(awk)})
        rec = V.trace_check(text, 0, "reduce", "G18_02a_00_000", src, "f" * 64, str(self.W), self.record, self.manifest,
                            {}, str(self.W), {src: "f" * 64}, **args)
        self.assertTrue(rec["pass"], rec["problems"])
        rec = V.trace_check(text, 0, "reduce", "G18_02a_00_000", src, "f" * 64, str(self.W), self.record, self.manifest,
                            {}, str(self.W), {}, **args)
        self.assertIn("gated-mismatch", self.codes(rec))

    def test_flags_parsed_after_the_path(self):
        for line, code in ((f'100 openat(AT_FDCWD, "{self.tmp}/evil.xml", O_RDWR) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.tmp}/evil.xml", O_RDONLY|O_CREAT, 0644) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.tmp}/O_WRONLY.xml", O_RDONLY) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.tmp}/x) = -1.xml", O_RDONLY) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.tmp}/a, O_WRONLY.xml", O_RDONLY) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.tmp}/a,O_PATH,b.xml", O_RDONLY) = 3', "gated-mismatch")):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                self.assertIn(code, self.codes(self.check(g)))

    def test_outputs_under_w_are_not_reads(self):
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.W}/genie-out.root", O_RDWR|O_CREAT|O_TRUNC, 0644) = 3')
        self.assertTrue(self.check(g)["pass"])
        for line, code in ((f'100 openat(AT_FDCWD, "{self.W}/evil.xml", O_RDWR|O_CREAT, 0644) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.W}/evil.xml", O_RDWR|O_CREAT|O_TRUNC, 0644) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.W}/.rootrc", O_RDONLY|O_CREAT, 0644) = 3', "config-unpinned"),
                           (f'100 openat(AT_FDCWD, "{self.W}/genie-x.root", O_RDWR|O_CREAT, 0644) = 3', "gated-mismatch"),
                           (f'100 openat(AT_FDCWD, "{self.W}/evil.so", O_RDWR|O_CREAT|O_TRUNC, 0755) = 3', "so-outside-roots"),
                           (f'100 openat(AT_FDCWD, "{self.W}/x.root", O_RDONLY|O_CREAT, 0644) = 3', None)):
            with self.subTest(line):                                   # O_CREAT alone may open an existing file
                g = self.good_lines()
                g.insert(1, line)
                rec = self.check(g)
                if code:
                    self.assertIn(code, self.codes(rec))
                else:
                    self.assertTrue(rec["pass"], rec["problems"])

    def test_unresumed_calls_and_child_exits(self):
        g = self.good_lines()
        g.insert(1, f'101 openat(AT_FDCWD, "{self.tmp}/evil.xml", O_RDONLY <unfinished ...>')
        self.assertIn("unresumed", self.codes(self.check(g)))
        g = self.good_lines()
        g[-2] = "101 +++ exited with 1 +++"
        self.assertIn("child-exit", self.codes(self.check(g)))

    def test_fchdir_and_unknown_cwds(self):
        g = self.good_lines()
        g.insert(1, "100 fchdir(7) = 0")
        self.assertIn("fchdir", self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(1, f'101 chdir("{self.tmp}") = 0')
        g.insert(2, '101 openat(AT_FDCWD, "ModelConfiguration.xml", O_RDONLY) = 3')
        self.assertIn("cwd-unknown", self.codes(self.check(g)))

    def test_dotdot_and_dirfd(self):
        # a '..' path is resolved on the node (realpath of its directory), recorded raw and resolved, then gated
        lib = f"{self.genie}/Linux64bit+3.10-2.17-e20-prof/lib"
        g = self.good_lines()
        g.insert(2, f'100 openat(AT_FDCWD, "{lib}/../lib/libGFwEG.rootmap", O_RDONLY) = 3')
        rec = self.check(g)
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertEqual(rec["dotdot"], [{"raw": f"{lib}/../lib/libGFwEG.rootmap",
                                          "resolved": os.path.realpath(self.files["Linux64bit+3.10-2.17-e20-prof/lib/libGFwEG.rootmap"])}])
        (self.genie / "alias").symlink_to(f"Linux64bit+3.10-2.17-e20-prof/lib")             # the kernel follows it
        g = self.good_lines()
        g.insert(2, f'100 openat(AT_FDCWD, "{self.genie}/alias/../lib/libGFwEG.rootmap", O_RDONLY) = 3')
        rec = self.check(g)
        self.assertTrue(rec["pass"], rec["problems"])              # lexically it would be {genie}/GENIE-Generator/...
        g = self.good_lines()
        g.insert(2, f'100 openat(AT_FDCWD, "{self.tmp}/lnk/../x.xml", O_RDONLY) = 3')          # no such directory
        self.assertIn("resolve-failed", self.codes(self.check(g)))
        (self.tmp / "sub").mkdir()
        g = self.good_lines()
        g.insert(2, f'100 openat(AT_FDCWD, "{self.tmp}/sub/../rootlogon.C", O_RDONLY) = 3')
        self.assertIn("dotdot-outside-roots", self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(2, f'100 access("{self.tmp}/lnk/../x.xml", R_OK) = -1 ENOENT (No such file or directory)')
        self.assertTrue(self.check(g)["pass"])                            # a failed probe is only recorded
        for raw in ("libGFwEG.so", "etc/custom.conf", "ModelConfiguration.xml"):
            with self.subTest(raw):
                g = self.good_lines()
                g.insert(1, f'100 openat(7, "{raw}", O_RDONLY) = 3')
                self.assertIn("dirfd-relative", self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(1, '100 newfstatat(7, "ModelConfiguration.xml", {st_mode=S_IFREG}, 0) = 0')
        self.assertIn("dirfd-relative", self.codes(self.check(g)))

    def test_a_manifest_link_retargeted_on_disk(self):
        lib = self.genie / "Linux64bit+3.10-2.17-e20-prof/lib"
        (lib / "evil.so").write_text("so")
        (lib / "libGFwEG.so").unlink()
        (lib / "libGFwEG.so").symlink_to("evil.so")
        self.assertIn("gated-mismatch", self.codes(self.check()))

    def test_libraries_from_outside_the_roots(self):
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.tmp}/home/.genie_compatlibs/libssl.so.10", O_RDONLY|O_CLOEXEC) = 3')
        self.assertIn("so-outside-roots", self.codes(self.check(g)))

    def test_another_spline_and_defining_files_by_another_pid(self):
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.W}/splines/other_CH.xml.gz", O_RDONLY) = 3')
        self.assertIn("other-spline", self.codes(self.check(g)))
        g = [ln.replace("100 openat", "101 openat") if "TuneGeneratorList" in ln else ln for ln in self.good_lines()]
        self.assertIn("defining-not-opened", self.codes(self.check(g)))

    def test_utf8_escapes(self):
        self.assertEqual(V._unescape(r"\303\251.xml"), "é.xml")

    def test_a_crash_is_its_own_reason(self):
        rec = V.trace_check("1 x\n", 0, "gevgen", "G21_11a_00_000", "/s", "0", "/w", None, {}, {}, "/w", {})
        self.assertEqual(self.codes(rec), {"internal-error"})
        self.assertFalse(rec["pass"])


class Shapes(Tmp):
    S2 = V.SLOT2_SPLINE

    def good(self):
        members = {"genie_xsec/v3_04_00": {"type": "dir"}}
        slot2 = {"pass": True, "spline": self.S2, "initial_opened_spline": True,
                 "gated": [{"path": self.S2, "pinned_by": "exact pin", "match": True}]}
        return [7, members, {"pass": True, "n_pinned": 1}, {"pass": True, "fd": 7},
                [{"pass": True, "role": "reduce", "directories": []},
                 {"pass": True, "role": "gevgen", "directories": [{"path": "/elsewhere", "initial": True},
                                                                  {"path": V.GENIE_LIB, "initial": True}]}], slot2]

    def test_each_shape_fails_alone(self):
        fd = os.open(__file__, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        a = self.good()
        a[0], a[3]["fd"] = fd, fd
        c, why = V.shape_checks(*a, fd_dir="/proc/self/fd" if os.path.isdir("/proc/self/fd") else "/dev/fd")
        self.assertEqual({k for k, v in c.items() if v}, {"real_members_listing", "directory_open_recorded",
                                                          "slot2_reduce_real_path"} | (
            {"proc_fd_magic_link"} if os.path.isdir("/proc/self/fd") else set()))
        if not os.path.isdir("/proc/self/fd"):
            self.assertEqual(why, {"proc_fd_magic_link": "untested-host: no /proc/self/fd"})
        for name, change in (("real_members_listing", lambda a: a[1].update({"genie_xsec": {"type": "dir"}})),
                             ("real_members_listing", lambda a: a[2].update({"n_pinned": 2})),
                             ("directory_open_recorded", lambda a: a[4][1].update({"directories": []})),
                             ("directory_open_recorded", lambda a: a[4][1]["directories"][1].update({"initial": False})),
                             ("directory_open_recorded", lambda a: a[4][1].update({"role": "graphs"})),
                             ("real_members_listing", lambda a: a[2].update({"pass": False})),
                             ("directory_open_recorded", lambda a: a[4][0].update({"pass": False})),
                             ("slot2_reduce_real_path", lambda a: a[5].update({"spline": "/elsewhere/gxspl-NUsmall.xml"})),
                             ("slot2_reduce_real_path", lambda a: a[5]["gated"][0].update({"pinned_by": "genie manifest"})),
                             ("slot2_reduce_real_path", lambda a: a[5]["gated"][0].update({"match": False}))):
            with self.subTest(name):
                b = self.good()
                b[0], b[3]["fd"] = fd, fd
                change(b)
                c, why = V.shape_checks(*b, fd_dir="/dev/fd")
                self.assertFalse(c[name])
                self.assertEqual(why[name], f"shape-{name.replace('_', '-')}: failed")

    def test_system_tools(self):
        self.assertEqual(V.system_tool_problems(["/bin/sh"]), [])
        p = self.tmp / "awk"
        p.write_text("x")
        self.assertTrue(V.system_tool_problems([str(p)])[0].startswith("system-tool:"))

    def test_ld_library_path(self):
        self.assertEqual(V.exe_problems([], {}, ld_library_path="/usr/lib64:/cvmfs/larsoft.opensciencegrid.org/x"), [])
        for v in ("/usr/lib64::/cvmfs/larsoft.opensciencegrid.org/x", "/usr/lib64:", ":/usr/lib64"):
            with self.subTest(v):                                       # an empty entry is the working directory
                self.assertEqual([p.split(":")[0] for p in V.exe_problems([], {}, ld_library_path=v)],
                                 ["ld-library-path-empty"])
        probs = V.exe_problems([], {}, ld_library_path=f"/usr/lib64:{self.tmp}")
        self.assertEqual(len(probs), 1)
        self.assertTrue(probs[0].startswith("ld-library-path:"))


class MoreRules(Trace):
    def codes(self, rec):
        return {p.split(":", 1)[0] for p in rec["problems"]}

    def test_a_writable_container_fails(self):
        pins = real_shape_tree(self.tmp / "p")
        os.chmod(self.tmp / "p/genie_xsec", 0o755)
        self.assertIn("members-type: genie_xsec is not a read-only directory", V.members_check(str(self.tmp / "p"), pins))

    def test_a_genie_library_name_is_gated_anywhere(self):
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.repo}/other/lib/libGFwEG.so", O_RDONLY|O_CLOEXEC) = 3')
        self.assertIn("gated-mismatch", self.codes(self.check(g)))

    def test_a_root_owned_tool_outside_the_system_bins(self):
        self.assertTrue(any(p.startswith("system-tool:") for p in V.system_tool_problems(["/etc/hosts"])))

    def test_stdio_is_never_a_tool_descriptor(self):
        import contextlib
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            V.main(["tool-check", "--fd", "2", "--sha256", "0" * 64])
        self.assertEqual(cm.exception.code, 2)

    def test_an_unpinned_config_file_in_w_or_the_private_product(self):
        for path, code in ((f"{self.W}/.rootrc", "config-unpinned"), (f"{self.W}/rootlogon.C", "config-unpinned"),
                           (f"{self.priv}/genie_xsec/rootlogon.C", "gated-mismatch")):   # genie_xsec: gated by name
            with self.subTest(path):
                g = self.good_lines()
                g.insert(1, f'100 openat(AT_FDCWD, "{path}", O_RDONLY) = 3')
                self.assertIn(code, self.codes(self.check(g)))


# ------------------------------------------------------------------- round 3: agy and codex-school reads of 5f141f7a

class Round3(Trace):
    def codes(self, rec):
        return {p.split(":", 1)[0] for p in rec["problems"]}

    def test_every_exec_is_bound(self):
        g = self.good_lines()
        g.insert(1, f'101 execve("{self.tmp}/bin/sh", ["sh"], 0x1 /* 3 vars */) = 0')
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/sh").write_text("sh")
        self.assertIn("exec-unbound", self.codes(self.check(g)))
        rec = self.check(g, system_pins={os.path.realpath(self.tmp / "bin/sh"): sha(b"sh")})
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertIn("system pin", [x["bound_by"] for x in rec["execs"]])
        self.assertIn("exec-unbound", self.codes(self.check(g, system_pins={str(self.tmp / "bin/sh"): "0" * 64})))
        g = self.good_lines()
        g.insert(1, f'101 execve("{self.tmp}/nope", ["x"], 0x1 /* 3 vars */) = -1 ENOENT (No such file or directory)')
        self.assertNotIn("exec-unbound", self.codes(self.check(g)))     # a failed exec ran nothing
        Path(self.files["Linux64bit+3.10-2.17-e20-prof/bin/gevgen"]).write_text("other")
        self.assertIn("exec-unbound", self.codes(self.check()))

    def test_o_path_and_openat2_resolve(self):
        g = self.good_lines()
        g[1] = f'100 openat(AT_FDCWD, "{self.spline}", O_RDONLY|O_PATH) = 3'
        self.assertIn("spline-not-opened", self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(2, f'100 openat2(AT_FDCWD, "{self.tmp}/x", {{flags=O_RDONLY, resolve=RESOLVE_IN_ROOT}}, 24) = 3')
        self.assertIn("openat2-resolve", self.codes(self.check(g)))

    def test_strict_parsing(self):
        for extra, code in (('100 openat(AT_FDCWD, "/x", O_RDONLY', "undecodable"),
                            ('100 mmap(NULL, 4096, PROT_READ) = 0x7f', "undecodable"),
                            ('100 <... openat resumed>) = 3', "resume-mismatch"),
                            ('100 chmod("/a", 0755) = 0', "undecodable")):
            with self.subTest(extra):
                g = self.good_lines()
                g.insert(2, extra)
                self.assertIn(code, self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(2, '101 stat("/x" <unfinished ...>')
        g.insert(3, '101 <... access resumed>) = 0')
        self.assertIn("resume-mismatch", self.codes(self.check(g)))
        g = self.good_lines()
        g.insert(2, '102 access("/etc/hosts", R_OK) = 0')                   # 102 never exits
        self.assertIn("no-terminal", self.codes(self.check(g)))

    def test_any_chdir_makes_relative_paths_unknown(self):
        g = self.good_lines()                                               # a CLONE_FS thread moves everyone
        g.insert(2, f'101 chdir("{self.tmp}") = 0')
        g.insert(3, '100 openat(AT_FDCWD, "ModelConfiguration.xml", O_RDONLY) = 4')
        self.assertIn("cwd-unknown", self.codes(self.check(g)))

    def test_other_reads_under_a_data_dir(self):
        g = self.good_lines()
        g.insert(2, f'100 openat(AT_FDCWD, "{self.priv}/genie_xsec/data/isotopes.cfg", O_RDONLY) = 3')
        self.assertIn("other-spline", self.codes(self.check(g)))

    def test_gntpc_and_coverage_roles(self):
        P = "Linux64bit+3.10-2.17-e20-prof"
        (self.genie / P / "bin/gntpc").write_text("gntpc")
        self.manifest[f"genie/v3_04_00/{P}/bin/gntpc"] = {"type": "file", "sha256": sha(b"gntpc")}
        g = [f'200 execve("{self.genie}/{P}/bin/gntpc", ["gntpc"], 0x1 /* 3 vars */) = 0',     # gntpc's real shape
             '200 openat(AT_FDCWD, "gntp.123.ghep.root", O_RDONLY) = 3',
             '200 access("genie_v3.gst.root", F_OK) = -1 ENOENT (No such file or directory)',
             '200 openat(AT_FDCWD, "genie_v3.gst.root", O_RDWR|O_CREAT, 0644) = 4', "200 +++ exited with 0 +++"]
        run = lambda lines: V.trace_check("\n".join(lines) + "\n", 0, "gntpc", "G21_11a_00_000", None, None, str(self.W),
                                          self.record, self.manifest, {}, str(self.W), {}, genie_root=str(self.genie),
                                          repo=str(self.repo), private_root=str(self.priv),
                                          ghep_in=str(self.W / "gntp.123.ghep.root"))
        rec = run(g)
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertIn("other-spline", self.codes(run(g[:1] + [f'200 openat(AT_FDCWD, "{self.spline}", O_RDONLY) = 5'] + g[1:])))
        msg = self.W / "Messenger_pg.xml"                                  # gntpc reads no spline; coverage its messenger
        msg.write_bytes(V.messenger((RECORD_DIR / "Messenger_laconic.xml").read_bytes()))
        c = self.good_lines()
        c.insert(1, f'100 openat(AT_FDCWD, "{msg}", O_RDONLY) = 3')
        self.assertTrue(self.check(c, role="coverage", messenger=str(msg))["pass"])
        self.assertIn("defining-not-opened", self.codes(
            self.check([ln for ln in c if "TuneGeneratorList" not in ln], role="coverage", messenger=str(msg))))

    def test_root_config_bound_by_real_path_and_hash(self):
        (self.tmp / "elsewhere").mkdir()
        (self.tmp / "elsewhere/system.rootrc").write_text("x")
        rc = self.rootp / "etc/system.rootrc"
        rc.unlink()
        rc.symlink_to(self.tmp / "elsewhere/system.rootrc")
        self.assertIn("config-outside-roots", self.codes(self.check()))
        rc.unlink()
        rc.write_text("rootrc")

        def sha_no_root(p):
            if p.endswith("system.rootrc"):
                raise OSError("unreadable")
            return V.sha_path(p)
        self.assertIn("root-config-unhashed", self.codes(self.check(sha=sha_no_root)))

    def test_a_system_tool_by_its_own_path(self):
        (self.tmp / "bin").mkdir()
        (self.tmp / "bin/awk").symlink_to("/bin/sh")
        self.assertTrue(V.system_tool_problems([str(self.tmp / "bin/awk")])[0].startswith("system-tool:"))
        self.assertEqual(V.system_tool_problems(["/bin/sh"]), [])
        self.assertTrue(V.system_tool_problems([""])[0].startswith("system-tool:"))

    def test_the_products_top_level_is_exact(self):
        pins = real_shape_tree(self.tmp / "p")
        os.chmod(self.tmp / "p", 0o755)
        (self.tmp / "p/genie").mkdir()
        self.assertIn("members-top", {x.split(":")[0] for x in V.members_check(str(self.tmp / "p"), pins)})


class Coverage(Tmp):
    LACONIC = RECORD_DIR / "Messenger_laconic.xml"

    def test_the_messenger_differs_from_laconic_by_exactly_the_two_raised_lines(self):
        lac = self.LACONIC.read_bytes()
        self.assertEqual(sha(lac), V.LACONIC_SHA256)
        man = json.loads((RECORD_DIR / "genie-manifest.json").read_text())["members"]
        self.assertEqual(man["genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/GENIE-Generator/config/Messenger_laconic.xml"]
                         ["sha256"], V.LACONIC_SHA256)
        out = V.messenger(lac)
        self.assertEqual(sha(out), V.MESSENGER_SHA256)
        a, b = lac.split(b"\n"), out.split(b"\n")
        self.assertEqual(len(a), len(b))
        diff = [(x, y) for x, y in zip(a, b) if x != y]
        self.assertEqual(diff, list(V.MESSENGER_LINES))
        self.assertEqual([y.split(b'"')[1] for _, y in diff], [b"GEVGDriver", b"XSecSplLst"])
        self.assertTrue(all(b"DEBUG" in y and b"WARN" in x for x, y in diff))
        for bad, code in ((lac + b" ", "messenger-laconic"),):
            with self.subTest(code), self.assertRaises(V.Fail) as cm:
                V.messenger(bad)
            self.assertTrue(str(cm.exception).startswith(code))

    def test_the_messenger_cli_writes_once(self):
        import contextlib
        out = self.tmp / "m.xml"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(V.main(["messenger", "--laconic", str(self.LACONIC), "--out", str(out)]), 0)
            self.assertEqual(V.main(["messenger", "--laconic", str(self.LACONIC), "--out", str(out)]), 1)
        self.assertEqual(sha(out.read_bytes()), V.MESSENGER_SHA256)


class Rev12Coverage(Tmp):
    """D3′(ii) as adopted (DESIGN-D3PRIME-II.md §3, Joseph 2026-11-27): logs in GENIE R-3_04_00's record layout
    (b3-run4-diag3.out), built from the format strings the note cites."""
    TUNE = "G21_11a_00_000"
    TGTS = ("1000060120", "1000010010")
    PROCS = ("N:2112;proc:Weak[CC],QES;", "N:2212;proc:Weak[NC],QES;", "N:2112;proc:Weak[CC],RES;res:0;")

    @staticmethod
    def rec(prio, stream, where, text="", *cont, line=1):
        tag = "n" if "::" in where else "s"
        return [f"1764271685 {prio} {stream} : [{tag}] <{where} ({line})> : {text}", *cont]

    def code(self, tgt, i):
        return f"nu:14;tgt:{tgt};{self.PROCS[i]}"

    def key(self, tgt, i, cfg="Default"):
        return f"genie::Alg{i}XSec/{cfg}/{self.code(tgt, i)}"

    def lookup(self, k, found="YES", tune=None):   # BoolAsYNString: "YES" or "NO" (PrintUtils.cxx:108-112)
        t = tune or self.TUNE
        return (self.rec("DEBUG", "XSecSplLst", "SplineExists", f"Checking for spline: {k} in tune: {t}", line=103)
                + self.rec("DEBUG", "XSecSplLst", "SplineExists", f"Spline found?....{found}", line=115))

    def group(self, tgt, i, label="*interpolated*", get=True, k=None):
        k = k or self.key(tgt, i)
        return (self.rec("DEBUG", "GEVGDriver", "XSecSum", "Compute cross section for interaction: ",
                         self.code(tgt, i), line=398) + self.lookup(k)
                + (self.rec("DEBUG", "XSecSplLst", "GetSpline", f"Getting spline: {k} in tune: {self.TUNE}", line=135)
                   if get else [])
                + self.rec("DEBUG", "GEVGDriver", "GEVGDriver.cxx::XSecSum", "", f"Interaction   = {self.code(tgt, i)}",
                           f"Cross Section {label} = 1.2e-39 cm2", line=419))

    def configure(self, tgt, keys=None):
        # GEVGDriver.cxx:149-156 through PrintFramedMesg(mesg, 0, '*') (PrintUtils.cxx:164-177): "\n", a frame of
        # 4 + len(mesg) '*', "  " + mesg + "  ", the frame; mesg holds InitialState::AsString (InitialState.cxx:420-422)
        mesg = (f"Configuring event generation driver for initial state: `nu-pdg:14;tgt-pdg:{tgt};' using event "
                "generator list: `Default'.")
        frame = "*" * (4 + len(mesg))
        lines = self.rec("NOTICE", "GEVGDriver", "GEVGDriver.cxx::Configure", "", frame, f"  {mesg}  ", frame, line=155)
        lines += self.rec("INFO", "GEVGDriver", "GEVGDriver.cxx::BuildInteractionGeneratorMap",
                          "Building the interaction -> generator associations...", line=194)
        for k in (keys if keys is not None else [self.key(tgt, i) for i in range(len(self.PROCS))]):
            lines += self.lookup(*k) if isinstance(k, tuple) else self.lookup(k)
        return lines

    def summation(self, tgt, n, blocks=None, group=None):
        lines = self.rec("INFO", "GEVGDriver", "GEVGDriver.cxx::CreateXSecSumSpline",
                         f"Creating spline (sum-xsec = f(logE) in E = [0.001, 110] using {n} knots", line=449)
        for b in range(n if blocks is None else blocks):
            lines += self.rec("DEBUG", "GEVGDriver", "GEVGDriver.cxx::XSecSum", "Computing the cross section sum", line=378)
            for i in range(len(self.PROCS)):
                lines += (group or self.group)(tgt, i) if group is None or b == 0 else self.group(tgt, i)
            lines += self.rec("INFO", "GEVGDriver", "GEVGDriver.cxx::XSecSum",
                              f"SumXSec(nu_mu+C12->X, E = {b + 1} GeV)*interpolated* = 3.4e-38 cm2", line=429)
        return lines

    def log(self, n=4, parts=None):
        """A passing log: banner, preamble, both drivers configured, both sum splines, then event-time records."""
        pre = ["", "*" * 60, "*   GENIE banner", "*" * 60]
        pre += self.rec("NOTICE", "Messenger", "SetPrioritiesFromXmlFile", "Reading msg stream priorities", line=136)
        pre += self.rec("NOTICE", "XSecSplLst", "XSecSplineList.cxx::LoadFromXml", "Loading spline: x", line=461)
        parts = parts or {}
        body = (parts.get("config", lambda: self.configure(self.TGTS[0]) + self.configure(self.TGTS[1]))()
                + parts.get("sum", lambda: self.summation(self.TGTS[0], n) + self.summation(self.TGTS[1], n))())
        post = self.rec("DEBUG", "XSecSplLst", "GetSpline", f"Getting spline: {self.key(self.TGTS[0], 0)} in tune: "
                        f"{self.TUNE}", line=135)
        post += self.rec("NOTICE", "gevgen", "gEvGen.cxx::GenerateEventsUsingFluxOrTgtMix", "Generated event: 0")
        post += ["Warning in <TTree::Bronch>: a ROOT message on stderr"]
        return pre + body + post

    def reduced(self, extra=(), tune=None):
        names = [self.key(t, i) for t in self.TGTS for i in range(len(self.PROCS))] + list(extra)
        body = (f'<genie_xsec_spline_list>\n<genie_tune name="{tune or self.TUNE}">\n'
                + "".join(f'<spline name="{k}" nknots="1">\n<knot> <E> 1 </E> <xsec> 2 </xsec> </knot>\n</spline>\n'
                          for k in names) + "</genie_tune>\n</genie_xsec_spline_list>\n")
        p = self.tmp / f"red{len(list(self.tmp.iterdir()))}.xml"
        p.write_text(body)
        return str(p)

    def scan(self, lines, red=None, raw=None):
        p = self.tmp / f"g{len(list(self.tmp.iterdir()))}.log"
        p.write_bytes(raw if raw is not None else ("\n".join(lines) + "\n").encode())
        return V.coverage_scan(str(p), *V.coverage_inputs(str(GENIE / "run_gevgen_v3.sh"), red or self.reduced()))

    def codes(self, lines, red=None):
        return {q.split(":")[0] for q in self.scan(lines, red).probs}

    def test_a_correct_log_passes_on_both_tunes(self):
        self.assertEqual(self.scan(self.log()).probs, [])
        self.TUNE = "G18_02a_00_000"
        self.assertEqual(self.scan(self.log(), self.reduced(tune="G18_02a_00_000")).probs, [])

    def test_n_is_the_drivers_own_and_the_blocks_must_match_it(self):
        self.assertEqual(self.scan(self.log(n=50)).probs, [])                     # not a literal 100
        more = self.log(parts={"sum": lambda: self.summation(self.TGTS[0], 50, 51) + self.summation(self.TGTS[1], 50)})
        self.assertIn("coverage-blocks", self.codes(more))
        less = self.log(parts={"sum": lambda: self.summation(self.TGTS[0], 50, 49) + self.summation(self.TGTS[1], 50)})
        self.assertIn("coverage-blocks", self.codes(less))
        nonum = [ln.replace("using 4 knots", "using knots") for ln in self.log()]
        self.assertIn("coverage-phase", self.codes(nonum))                        # no N: no sum spline at all
        self.assertIn("coverage-knots", self.codes(self.log(n=2)))                # nk > 2 (GEVGDriver.cxx:457)

    def test_the_inventory_is_the_drivers_and_every_key_is_the_reduced_splines(self):
        t = self.TGTS[0]
        self.assertEqual(self.scan(self.log(), self.reduced(extra=[self.key(t, 0, "Unused")])).probs, [])  # unused: fine
        other_cfg = lambda: self.configure(t, [self.key(t, 0, "Other"), self.key(t, 1), self.key(t, 2)]) + self.configure(self.TGTS[1])
        self.assertIn("coverage-key", self.codes(self.log(parts={"config": other_cfg})))
        tune = lambda: self.configure(t, [(self.key(t, 0), "YES", "G18_02a_00_000"), self.key(t, 1), self.key(t, 2)]) \
            + self.configure(self.TGTS[1])
        self.assertIn("coverage-key", self.codes(self.log(parts={"config": tune})))
        dup = lambda: self.configure(t, [self.key(t, 0), self.key(t, 0), self.key(t, 1), self.key(t, 2)]) + self.configure(self.TGTS[1])
        self.assertIn("coverage-inventory", self.codes(self.log(parts={"config": dup})))
        notfound = lambda: self.configure(t, [(self.key(t, 0), "NO"), self.key(t, 1), self.key(t, 2)]) + self.configure(self.TGTS[1])
        self.assertIn("coverage-lookup", self.codes(self.log(parts={"config": notfound})))
        short = lambda: self.configure(t, [self.key(t, 0), self.key(t, 1)]) + self.configure(self.TGTS[1])
        self.assertIn("coverage-blocks", self.codes(self.log(parts={"config": short})))   # blocks evaluate a third
        self.assertIn("coverage-key", self.codes(self.log(), self.reduced_without(t, 2)))   # an inventory key gone

    def reduced_without(self, tgt, i):
        p = self.reduced()
        body = open(p).read().replace(f'<spline name="{self.key(tgt, i)}"', '<spline name="genie::Gone/Default/x"')
        open(p, "w").write(body)
        return p

    def test_one_driver_and_one_sum_spline_per_pair(self):
        t0, t1 = self.TGTS
        twice = lambda: self.configure(t0) + self.configure(t0) + self.configure(t1)
        self.assertIn("coverage-phase", self.codes(self.log(parts={"config": twice})))
        once = lambda: self.configure(t0)
        self.assertIn("coverage-phase", self.codes(self.log(parts={"config": once})))
        late = self.log()
        late[-3:-3] = self.configure(t0)
        self.assertIn("coverage-phase", self.codes(late))
        nosum = lambda: self.summation(t0, 4)
        self.assertIn("coverage-phase", self.codes(self.log(parts={"sum": nosum})))

    def test_every_found_lookup_is_evaluated_from_its_spline(self):
        t0 = self.TGTS[0]
        noget = lambda: self.summation(t0, 4, group=lambda tg, i: self.group(tg, i, get=i != 1)) + self.summation(self.TGTS[1], 4)
        self.assertIn("coverage-order", self.codes(self.log(parts={"sum": noget})))
        other = self.log()
        k = self.key(t0, 1)
        idx = next(n for n, ln in enumerate(other) if ln.endswith(f"Getting spline: {k} in tune: {self.TUNE}"))
        other[idx] = other[idx].replace(k, self.key(t0, 2))
        self.assertIn("coverage-lookup", self.codes(other))
        comp = lambda: self.summation(t0, 4, group=lambda tg, i: self.group(tg, i, label="*computed*")) + self.summation(self.TGTS[1], 4)
        self.assertIn("coverage-computed", self.codes(self.log(parts={"sum": comp})))
        nf = self.log()
        idx = next(n for n, ln in enumerate(nf) if "Spline found?....YES" in ln and n > nf.index(next(x for x in nf if "Creating spline" in x)))
        nf[idx] = nf[idx].replace("....YES", "....NO")
        self.assertIn("coverage-lookup", self.codes(nf))

    def test_damage_and_truncation_stop(self):
        lines = self.log()
        idx = next(n for n, ln in enumerate(lines) if ln.startswith("Interaction   = ") and n > 60)
        split = lines[:idx + 1] + ["Warning in <TDirectoryFile::Append>: Replacing existing TH1"] + lines[idx + 1:]
        self.assertIn("coverage-damage", self.codes(split))
        foreign = lines[:idx - 2] + self.rec("WARN", "Spline", "Spline.cxx::Evaluate", "x") + lines[idx - 2:]
        self.assertIn("coverage-damage", self.codes(foreign))
        cut = lines[:idx]
        self.assertIn("coverage-truncated", self.codes(cut))
        self.assertEqual(self.scan(lines[:-1] + ["Warning in <TTree>: after the bootstrap"]).probs, [])   # event time

    def test_genies_missing_spline_messages_and_the_old_path_stop(self):
        for text, code in (("*** At least a spline (algorithm: A, interaction: X doesn't exist. Reverting back to not "
                            "using splines", "coverage-revert"), ("You haven't loaded any splines!! ", "coverage-unloaded"),
                           ("Couldn't find spline: K in tune: T", "coverage-missing"), ("No splines for tune T were found!",
                            "coverage-tune"), ("Need xsec spline for nu:14;", "coverage-path"),
                           ("Spline was found", "coverage-path"), ("Spline requested while CurrentTune not set",
                            "coverage-tune"), ("The spline wasn't loaded at initialization. I can build it",
                            "coverage-path")):
            with self.subTest(code):
                lines = self.log()
                lines[-3:-3] = self.rec("WARN", "GEVGDriver", "GEVGDriver.cxx::UseSplines", text)
                self.assertIn(code, self.codes(lines))

    def test_an_ignored_messenger_stops(self):
        quiet = [ln for ln in self.log() if " DEBUG " not in ln and " INFO " not in ln and " NOTICE GEVGDriver " not in ln]
        self.assertIn("coverage-none", self.codes([ln for ln in quiet if not ln.startswith(("Interaction", "Cross", "nu:", "*"))]))

    def test_the_log_is_hashed_as_raw_bytes(self):
        raw = ("\n".join(self.log()) + "\n").encode().replace(b"GENIE banner", b"GENIE \xff\r banner")
        sc = self.scan(None, raw=raw)
        self.assertEqual((sc.h.hexdigest(), sc.size), (sha(raw), len(raw)))
        self.assertEqual(sc.probs, [])

    SPLICE = "Warning in <TDirectoryFile::Append>: Replacing existing TH1: mec_cc (Potential memory leak)."  # diag3

    def err(self, text=SPLICE + "\n"):
        p = self.tmp / f"e{len(list(self.tmp.iterdir()))}.err"
        p.write_text(text)
        return p

    def test_a_root_warning_spliced_into_a_record_stops_merged_and_passes_split(self):
        """b3-run4-diag3.out: stdout is buffered and stderr is not, so under `2>&1` ROOT's warning landed in the middle
        of a GENIE record. GENIE's one appender writes to cout (Messenger.cxx:62): with stderr apart, no record breaks."""
        import contextlib
        lines = self.log()
        first = lines.index(next(x for x in lines if "Creating spline" in x))
        i = next(n for n, ln in enumerate(lines) if ln.endswith("<GEVGDriver.cxx::XSecSum (419)> : ") and n > first)
        merged = lines[:i] + [lines[i][:40] + self.SPLICE, lines[i][40:]] + lines[i + 1:]
        self.assertIn("coverage-damage", self.codes(merged))                   # the old merged form: a STOP
        p, e = self.tmp / "split.log", self.err()
        p.write_text("\n".join(lines) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(["coverage-log", "--log", str(p), "--err", str(e), "--script", str(GENIE / "run_gevgen_v3.sh"),
                         "--reduced", self.reduced()])
        rec = json.loads(out.getvalue())
        self.assertEqual((rc, rec["pass"]), (0, True), rec)                     # split: a pass
        self.assertEqual(rec["err"], {"sha256": sha(e.read_bytes()), "bytes": e.stat().st_size, "lines": 1,
                                      "counts": {"Warning": 1}})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(["coverage-log", "--log", str(p), "--err", str(self.tmp / "absent.err"), "--script",
                         str(GENIE / "run_gevgen_v3.sh"), "--reduced", self.reduced()])
        self.assertEqual(rc, 1)                                                 # no stderr file: fails closed
        self.assertTrue(json.loads(out.getvalue())["problems"][0].startswith("coverage-unreadable: absent.err"))

    def test_the_cli(self):
        import contextlib
        p = self.tmp / "gevgen.log"
        p.write_text("\n".join(self.log()) + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(["coverage-log", "--log", str(p), "--err", str(self.err()), "--script", str(GENIE / "run_gevgen_v3.sh"),
                         "--reduced", self.reduced()])
        rec = json.loads(out.getvalue())
        self.assertEqual((rc, rec["pass"], rec["log_sha256"], rec["log_size"]), (0, True, sha(p.read_bytes()),
                                                                                 p.stat().st_size))

    def test_each_record_is_checked_where_it_stands(self):
        t0, t1 = self.TGTS
        L = self.log
        nofound = lambda: self.configure(t0)[:-1] + self.configure(t1)      # a lookup, then the next driver
        self.assertIn("coverage-damage", self.codes(L(parts={"config": nofound})))
        orphan = lambda: self.configure(t0) + self.rec("DEBUG", "XSecSplLst", "SplineExists", "Spline found?....YES") \
            + self.configure(t1)
        self.assertIn("coverage-damage", self.codes(L(parts={"config": orphan})))
        getcfg = lambda: self.configure(t0) + self.rec("DEBUG", "XSecSplLst", "GetSpline",
                                                       f"Getting spline: {self.key(t0, 0)} in tune: {self.TUNE}") \
            + self.configure(t1)
        self.assertIn("coverage-phase", self.codes(L(parts={"config": getcfg})))
        nosum = [ln for ln in L() if not ln.endswith("Computing the cross section sum")]
        self.assertIn("coverage-blocks", self.codes(nosum))                  # a block that never opened
        mixed = lambda: self.summation(t0, 4, group=lambda tg, i: self.group(t1 if i == 2 else tg, i)) \
            + self.summation(t1, 4)
        self.assertIn("coverage-pair", self.codes(L(parts={"sum": mixed})))
        lines = L()
        i = next(n for n, ln in enumerate(lines) if "Checking for spline" in ln and n > lines.index(
            next(x for x in lines if "Creating spline" in x)))
        bad = lines[:i] + [lines[i].replace(self.key(t0, 0), self.key(t0, 1))] + lines[i + 1:]
        self.assertIn("coverage-key", self.codes(bad))                       # a lookup for another interaction
        tune = lines[:i] + [lines[i].replace(f"in tune: {self.TUNE}", "in tune: G18_02a_00_000")] + lines[i + 1:]
        self.assertIn("coverage-key", self.codes(tune))
        j = next(n for n, ln in enumerate(lines) if "Getting spline" in ln and n > i)
        gtune = lines[:j] + [lines[j].replace(f"in tune: {self.TUNE}", "in tune: G18_02a_00_000")] + lines[j + 1:]
        self.assertIn("coverage-lookup", self.codes(gtune))
        k = next(n for n, ln in enumerate(lines) if ln.startswith("Interaction   = ") and n > i)
        xs = lines[:k] + [f"Interaction   = {self.code(t0, 2)}"] + lines[k + 1:]
        self.assertIn("coverage-order", self.codes(xs))                      # the record names another interaction

    def test_the_pairs_and_the_inventory(self):
        t0, t1 = self.TGTS
        L = self.log
        nu12 = lambda: self.configure(t0) + self.configure(t1) + self.rec(
            "NOTICE", "GEVGDriver", "GEVGDriver.cxx::Configure", "", "* Configuring event generation driver for initial "
            "state: `nu-pdg:12;tgt-pdg:1000060120;' using x.")
        self.assertIn("coverage-phase", self.codes(L(parts={"config": nu12})))
        empty = lambda: self.configure(t0, []) + self.configure(t1)
        self.assertIn("coverage-inventory", self.codes(L(parts={"config": empty})))
        cross = lambda: self.configure(t0, [self.key(t0, 0), self.key(t0, 1), self.key(t0, 2), self.key(t1, 0)]) \
            + self.configure(t1)
        self.assertIn("coverage-key", self.codes(L(parts={"config": cross})))
        two = self.reduced()
        open(two, "a").write("")
        body = open(two).read().replace("</genie_xsec_spline_list>",
                                        f'<genie_tune name="G18_02a_00_000">\n<spline name="{self.key(t0, 0)}" '
                                        'nknots="1">\n<knot> <E> 1 </E> <xsec> 2 </xsec> </knot>\n</spline>\n</genie_tune>\n'
                                        "</genie_xsec_spline_list>")
        open(two, "w").write(body)
        with self.assertRaises(V.Fail) as cm:
            V.coverage_inputs(str(GENIE / "run_gevgen_v3.sh"), two)
        self.assertTrue(str(cm.exception).startswith("coverage-tune"))

    def test_problems_are_unique_and_capped(self):
        comp = lambda: self.summation(self.TGTS[0], 4, group=lambda tg, i: self.group(tg, i, label="*computed*")) \
            + self.summation(self.TGTS[1], 4)
        probs = self.scan(self.log(parts={"sum": comp})).probs
        self.assertEqual(len(probs), len(set(probs)))
        t0 = self.TGTS[0]
        bogus = [f"genie::Bogus/Default/nu:14;tgt:{t0};k:{n};" for n in range(V.COVERAGE_CAP + 5)]
        many = self.log(parts={"config": lambda: self.configure(t0, bogus) + self.configure(self.TGTS[1])})
        probs = self.scan(many).probs                                           # each key a problem of its own
        self.assertEqual(len(probs), V.COVERAGE_CAP + 1)
        self.assertTrue(probs[-1].startswith("coverage-more: "))

    def test_coverage_keep_writes_only_the_recognized_records_once(self):
        import contextlib
        lines = self.log()
        lines[4:4] = self.rec("NOTICE", "gevgen", "gEvGen.cxx::Main", "GHEP record", "|  0 | nu_mu | SEED-123456789")
        lines[-3:-3] = self.rec("WARN", "GEVGDriver", "GEVGDriver.cxx::UseSplines", "first line",
                                "Reverting back to not using splines")
        lines[-3:-3] = self.rec("DEBUG", "GEVGDriver", "GEVGDriver.cxx::XSecSum", "", "Interaction   = x",
                                "Cross Section *interpolated* = 1 cm2", "DAMAGED-TEXT")      # a damaged record
        lines[-3:-3] = self.rec("ERROR", "GHepRecord", "GHepRecord.cxx::Print", "other-stream line",
                                "No splines for tune G21_11a_00_000")      # a marker in another stream's record
        p, k = self.tmp / "gevgen.log", self.tmp / "coverage_kept.json"
        p.write_text("\n".join(lines) + "\n")
        args = ["coverage-keep", "--log", str(p), "--out", str(k)]
        e = self.err(self.SPLICE + "\nError in <TFile>: x\nplain\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(V.main(args + ["--err", str(e), "--script", str(GENIE / "run_gevgen_v3.sh"),
                                            "--reduced", self.reduced()]), 0)
            self.assertEqual(V.main(args), 1)                                     # once: O_EXCL
        self.assertEqual(k.stat().st_mode & 0o777, 0o600)
        d = json.loads(k.read_text())
        self.assertEqual((d["log_sha256"], d["log_size"]), (sha(p.read_bytes()), p.stat().st_size))
        self.assertEqual(d["err"], {"sha256": sha(e.read_bytes()), "bytes": e.stat().st_size, "lines": 3,
                                    "counts": {"Warning": 1, "Error": 1, "other": 1}})
        self.assertNotIn("TDirectoryFile", k.read_text())                        # stderr's text is not kept
        self.assertNotIn("SEED-123456789", k.read_text())                        # no other record's text
        self.assertNotIn("other-stream line", k.read_text())                      # another stream's marker: that line only
        self.assertIn("No splines for tune G21_11a_00_000", k.read_text())
        # round 12 (B3 run 6): a GEVGDriver or XSecSplLst record that no type reads is kept whole, and still counted
        unrec = [r for r in d["records"] if r["t"] == "unrecognized"]
        self.assertIn(["first line", "Reverting back to not using splines"], [r["x"] for r in unrec])
        self.assertIn(["", "Interaction   = x", "Cross Section *interpolated* = 1 cm2", "DAMAGED-TEXT"],
                      [r["x"] for r in unrec])
        self.assertIn(["Loading spline: x"], [r["x"] for r in unrec])           # XSecSplLst NOTICE, spline load
        self.assertEqual(d["other"].get("GEVGDriver DEBUG damaged"), 1)
        self.assertEqual(d["other"].get("GEVGDriver WARN damaged"), 1)
        self.assertEqual(d["other"].get("XSecSplLst NOTICE damaged"), 1)
        self.assertNotIn("Reading msg stream priorities", k.read_text())         # Messenger: counted only
        self.assertEqual(d["other"].get("Messenger NOTICE"), 1)
        self.assertNotIn("GHepRecord ERROR", d["other"])                         # kept for its marker: not counted
        types = {r["t"] for r in d["records"]}
        self.assertEqual(types, {"configure", "check", "found", "get", "create", "sum", "compute", "xsec", "sumxsec",
                                 "marker", "unrecognized"})
        self.assertEqual(d["other"].get("gevgen NOTICE"), 2)                     # the dump and the event line
        self.assertIn("coverage-revert", {q.split(":")[0] for q in d["problems"]})
        k2 = self.tmp / "k2.json"                                                 # no script or reduced: records only
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(V.main(["coverage-keep", "--log", str(p), "--out", str(k2)]), 0)
        self.assertEqual(json.loads(k2.read_text())["n_records"], d["n_records"])


    def test_a_create_record_that_is_not_creates_is_named(self):
        # Round 12 (B3 run 6, receipt bae90a96): both drivers' CreateXSecSumSpline records were unrecognized, so the
        # scan stayed in the configure phase and STOPped only on the phase count; each failure is now named directly.
        # Round 13 (B3 run 7, receipt 26e635a2): the record was one line, refused on its TEXT, not its shape: GENIE
        # writes "f(logE) in E" (GEVGDriver.cxx:450-451, one ')'), and the round-12 pattern had two.
        good = self.log()
        self.assertNotIn("coverage-create", self.codes(good))
        at = next(i for i, ln in enumerate(good) if "CreateXSecSumSpline" in ln)
        for name, lines in (
                ("an extra line", good[:at + 1] + ["an unrecognized continuation"] + good[at + 1:]),
                ("f(E)", [ln.replace("f(logE)", "f(E)") for ln in good]),
                ("NOTICE", good[:at] + [good[at].replace(" INFO GEVGDriver ", " NOTICE GEVGDriver ")] + good[at + 1:]),
                ("no knots", [ln.replace(" knots", "") if "CreateXSecSumSpline" in ln else ln for ln in good]),
                ("text after knots", [ln.replace(" knots", " knots and more") if "CreateXSecSumSpline" in ln else ln
                                      for ln in good]),                  # round 13: the pattern ends at \Z
                ("two ')'", [ln.replace("f(logE)", "f(logE))") for ln in good])):   # round 12's text (B3 run 7)
            with self.subTest(damage=name):
                probs = self.scan(lines).probs
                self.assertIn("coverage-create", {q.split(":")[0] for q in probs})
                self.assertIn("coverage-phase", {q.split(":")[0] for q in probs})   # the phase count still STOPs
        extra = self.scan(good[:at + 1] + ["an unrecognized continuation"] + good[at + 1:]).probs
        self.assertIn("coverage-create: a GEVGDriver CreateXSecSumSpline record that is not create's text or shape "
                      "(INFO, line 449, 2 lines)", extra)
        absent = [ln for ln in good if "CreateXSecSumSpline" not in ln]           # no create record at all
        self.assertNotIn("coverage-create", self.codes(absent))
        self.assertIn("coverage-phase", self.codes(absent))

    def test_coverage_keep_keeps_a_damaged_create_whole(self):
        import contextlib
        good = self.log()
        at = next(i for i, ln in enumerate(good) if "CreateXSecSumSpline" in ln)
        lines = good[:at + 1] + ["EXTRA-CREATE-LINE"] + good[at + 1:]
        p, k = self.tmp / "gevgen.log", self.tmp / "coverage_kept.json"
        p.write_text("\n".join(lines) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(V.main(["coverage-keep", "--log", str(p), "--out", str(k), "--script",
                                     str(GENIE / "run_gevgen_v3.sh"), "--reduced", self.reduced()]), 0)
        d = json.loads(k.read_text())
        bad = [r for r in d["records"] if r["t"] == "unrecognized" and r["w"] == "CreateXSecSumSpline"]
        self.assertEqual([r["x"] for r in bad], [["Creating spline (sum-xsec = f(logE) in E = [0.001, 110] using "
                                                  "4 knots", "EXTRA-CREATE-LINE"]])
        self.assertEqual((bad[0]["p"], bad[0]["s"], bad[0]["l"]), ("INFO", "GEVGDriver", 449))
        self.assertEqual([r["t"] for r in d["records"]].count("create"), 1)       # the other driver's is create's
        self.assertIn("coverage-create", {q.split(":")[0] for q in d["problems"]})
        self.assertEqual(d["n_records"], len(d["records"]))

    RUN6_KEPT = REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/b3-diag/b3-run5-kept.out"
    SLOG_TYPES = ("check", "found", "get", "compute")       # SLOG ("[s] <Function"); the rest are LOG ("[n] <File::")

    def run6(self):
        """B3 run 6's 77526 real recognized records (slot 1, G21_11a_00_000), in their real order, from the committed
        kept file (the fetch's name is the approved script's; the contents are run 6's, sha256 12a0e97d). Each text
        is GENIE's; the prefix is rebuilt, since the kept record holds the function, not the file."""
        text = self.RUN6_KEPT.read_text(encoding="utf-8").split("\n")
        i = text.index("-- begin")
        body = "\n".join(text[i + 1:text.index("-- end", i)])
        self.assertEqual(sha(body.encode()), "12a0e97de60363eefa4cc63784c2e4aad4eddd6f6e27b853daf7341c7bdbb5a7")
        return json.loads(body)["records"]

    def run6_lines(self, recs, create_before=()):
        lines = []
        for n, r in enumerate(recs):
            if n in create_before:                          # B3 run 7's real create record (b3-run7-kept.out)
                lines += self.rec("INFO", "GEVGDriver", "GEVGDriver.cxx::CreateXSecSumSpline", *self.RUN7_CREATE,
                                  line=449)
            where = r["w"] if r["t"] in self.SLOG_TYPES else f"GEVGDriver.cxx::{r['w']}"
            lines += self.rec(r["p"], r["s"], where, r["x"][0], *r["x"][1:], line=r["l"])
        return lines

    def test_b3_run6_real_records_reproduce_its_stop_and_pass_with_create(self):
        recs = self.run6()
        self.assertEqual(len(recs), 77526)
        keys = sorted({r["x"][0].split(": ", 1)[1].rsplit(" in tune: ", 1)[0] for r in recs if r["t"] == "check"})
        red = self.reduced(extra=keys)                      # the run's own keys, so the scan reaches the phase checks
        stop = self.scan(self.run6_lines(recs), red).probs
        self.assertEqual(stop, ["coverage-phase: a spline evaluated while a driver was being configured",
                                "coverage-phase: nu 14 on 1000010010 has 1 driver configurations and 0 sum splines, "
                                "not one of each",
                                "coverage-phase: nu 14 on 1000060120 has 1 driver configurations and 0 sum splines, "
                                "not one of each"])         # run 6's receipt (bae90a96), exactly
        sums = [n for n, r in enumerate(recs) if r["t"] == "sum"]
        self.assertEqual(len(sums), 200)
        self.assertEqual(self.scan(self.run6_lines(recs, {sums[0], sums[100]}), red).probs, [])

    RUN7_KEPT = REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/b3-diag/b3-run7-kept.out"
    RUN7_CREATE = ("Creating spline (sum-xsec = f(logE) in E = [0.01, 110] using 100 knots",)   # its real "x"; asserted
    FILES = {"GEVGDriver": "GEVGDriver.cxx", "XSecSplLst": "XSecSplineList.cxx"}

    def run7(self):
        """B3 run 7's 78523 real records (slot 1, G21_11a_00_000), in their real order, from the committed kept file
        (sha256 f9a80e7c): round 12 kept every GEVGDriver and XSecSplLst record whole, so this is the whole bootstrap."""
        text = self.RUN7_KEPT.read_text(encoding="utf-8").split("\n")
        i = text.index("-- begin")
        body = "\n".join(text[i + 1:text.index("-- end", i)])
        self.assertEqual(sha(body.encode()), "f9a80e7cbe9de756b21a373ea4293bfc0db2fbd9af2e98d2856dfb55fc6f2979")
        return json.loads(body)["records"]

    def run7_lines(self, recs, create=None):
        lines = []
        for r in recs:
            x = list(create) if create is not None and r["w"] == "CreateXSecSumSpline" else r["x"]
            where = r["w"] if r["t"] in self.SLOG_TYPES else f"{self.FILES[r['s']]}::{r['w']}"
            lines += self.rec(r["p"], r["s"], where, x[0], *x[1:], line=r["l"])
        return lines

    def test_b3_run7_real_records_pass_with_genies_create_text(self):
        # Round 13: run 7's two create records, real bytes, are GENIE's text; with them the whole real bootstrap
        # passes, and with round 12's two-')' text it gives run 7's four problems exactly (receipt 26e635a2).
        recs = self.run7()
        self.assertEqual(len(recs), 78523)
        creates = [r for r in recs if r["w"] == "CreateXSecSumSpline"]
        self.assertEqual([(r["p"], r["s"], r["l"], tuple(r["x"])) for r in creates],
                         [("INFO", "GEVGDriver", 449, self.RUN7_CREATE)] * 2)
        self.assertEqual(V.CoverageScan(set(), {}, "").kind(creates[0]), ("create", ("100",)))
        keys = sorted({r["x"][0].split(": ", 1)[1].rsplit(" in tune: ", 1)[0] for r in recs if r["t"] == "check"})
        red = self.reduced(extra=keys)
        self.assertEqual(self.scan(self.run7_lines(recs), red).probs, [])
        two = (self.RUN7_CREATE[0].replace("f(logE)", "f(logE))"),)
        self.assertEqual(self.scan(self.run7_lines(recs, create=two), red).probs, [
            "coverage-create: a GEVGDriver CreateXSecSumSpline record that is not create's text or shape (INFO, "
            "line 449, 1 lines)",
            "coverage-phase: a spline evaluated while a driver was being configured",
            "coverage-phase: nu 14 on 1000010010 has 1 driver configurations and 0 sum splines, not one of each",
            "coverage-phase: nu 14 on 1000060120 has 1 driver configurations and 0 sum splines, not one of each"])

    def keep_paths(self, inserts, reduced=True):
        """coverage-keep on a passing log with XSecSplLst LoadFromXml records inserted after the banner: (rc, the kept
        JSON, its text, the --reduced path); the command's printed verdict is in self.printed."""
        import contextlib
        lines = self.log()
        red = self.reduced()
        at = next(i for i, ln in enumerate(lines) if "Loading spline: x" in ln) + 1
        for j, text in enumerate(inserts):
            lines[at + j:at + j] = self.rec("NOTICE", "XSecSplLst", "XSecSplineList.cxx::LoadFromXml",
                                            text.format(red=red), line=395)
        p, k = self.tmp / f"g{len(list(self.tmp.iterdir()))}.log", self.tmp / f"k{len(list(self.tmp.iterdir()))}.json"
        p.write_text("\n".join(lines) + "\n")
        args = ["coverage-keep", "--log", str(p), "--out", str(k), "--script", str(GENIE / "run_gevgen_v3.sh")]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = V.main(args + (["--reduced", red] if reduced else []))
        self.printed = json.loads(buf.getvalue().strip().splitlines()[-1])
        return rc, json.loads(k.read_text()), k.read_text(), red

    def test_coverage_keep_keeps_only_the_runs_own_reduced_path(self):
        # Round 13 (the director): an absolute path in kept text is kept only if it is --reduced itself
        rc, d, raw, red = self.keep_paths(["Loading splines from: {red}"])
        self.assertEqual(rc, 0)
        self.assertTrue(self.printed["pass"])
        self.assertIn(["Loading splines from: " + red], [r["x"] for r in d["records"]])
        self.assertNotIn("keep-path", {q.split(":")[0] for q in d["problems"]})
        rc, d, raw, red = self.keep_paths(["Loading splines from: {red}", "Loading splines from: /other/run/x.xml.gz"])
        self.assertEqual(rc, 1)
        self.assertFalse(self.printed["pass"])
        self.assertIn("keep-path", {q.split(":")[0] for q in self.printed["problems"]})
        self.assertNotIn("/other/run", raw)                                       # the path never leaves W
        self.assertIn(["Loading splines from: " + red], [r["x"] for r in d["records"]])   # the records before it kept
        self.assertEqual(d["records"][-1]["x"], ["Loading splines from: " + red])        # and nothing after it
        self.assertEqual(d["n_records"], len(d["records"]))
        self.assertIn("keep-path: an absolute path that is not the run's reduced spline (XSecSplLst NOTICE, line 395); "
                      "nothing from it on was kept", d["problems"])
        rc, d, raw, red = self.keep_paths(["Loading splines from: {red}"], reduced=False)   # no --reduced: any path
        self.assertEqual(rc, 1)
        self.assertNotIn(red, raw)
        self.assertIn("keep-path", {q.split(":")[0] for q in d["problems"]})

    def test_an_absolute_path_after_each_delimiter(self):
        for text in ("/etc/x at the start", "from: /etc/x", "tab\t/etc/x", "`/etc/x'", "'/etc/x'", '"/etc/x"',
                     "(/etc/x)", "[/etc/x]", "file=/etc/x", "file:/etc/x", "a,/etc/x"):
            with self.subTest(text=text):
                self.assertEqual(V.ABS_PATH.findall(text), ["/etc/x"])
                rc, d, raw, red = self.keep_paths([text])
                self.assertEqual(rc, 1)
                self.assertNotIn("/etc/x", raw)
        for text in ("genie::AhrensNCELPXSec/Default/nu:14;", "--> genie::EventGenerator/RES-CC", "ratio 1/2", "a/b"):
            with self.subTest(text=text):
                self.assertEqual(V.ABS_PATH.findall(text), [])

    def test_b3_run7_real_records_hold_one_path_the_reduced_spline(self):
        hits = [(r["s"], r["p"], r["w"], r["l"], q) for r in self.run7() for x in r["x"] for q in V.ABS_PATH.findall(x)]
        self.assertEqual(hits, [("XSecSplLst", "NOTICE", "LoadFromXml", 395, "/pscratch/sd/j/josephrb/covfix-pg/"
                                 "replay-20261129T212316Z/run/splines/G21_11a_00_000_CH.xml.gz")])

    def test_found_is_genies_yes_or_no(self):
        # SplineExists writes "Spline found?...." << BoolAsYNString(exists) (XSecSplineList.cxx:115-116), and
        # BoolAsYNString returns "YES" or "NO" (PrintUtils.cxx:108-112). B3 run 5 (receipt 107d93c9) STOPped on real
        # GENIE output because this parser expected Y or N.
        found = next(x for x in V.COVERAGE_TYPES if x[0] == "found")[4]
        self.assertEqual([bool(found.match(t)) for t in ("Spline found?....YES", "Spline found?....NO",
                                                          "Spline found?....Y", "Spline found?....N")],
                         [True, True, False, False])
        self.assertEqual(self.codes(self.log()), set())
        notfound = [ln.replace("....YES", "....NO") for ln in self.log()]
        self.assertIn("coverage-lookup", self.codes(notfound))
        self.assertNotIn("coverage-damage", self.codes(notfound))
        for name, lines in (("Y", [ln.replace("....YES", "....Y") for ln in self.log()]),
                            ("N", [ln.replace("....NO", "....N") for ln in notfound])):
            with self.subTest(short=name):
                self.assertIn("coverage-damage", self.codes(lines))

    # Real GENIE R-3_04_00 records, copied from b3-run4-diag3.out (lines 42, 44, 59, 61, 67, 123: gspl2root's log in
    # B3 run 4, the default Messenger levels); the diagnostic masked each timestamp's digits as '#', restored here as
    # digits. The last is the real ROOT warning spliced into a record under 2>&1.
    REAL_GENIE = (
        "########## NOTICE Messenger : [s] <SetPrioritiesFromXmlFile (136)> : Reading msg stream priorities from XML "
        "file: /cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/GENIE-Generator"
        "/config/Messenger.xml",
        "########## INFO TuneId : [n] <TuneId.cxx::Build (132)> : G21_11a_00_000 Tune configured ",
        "########## WARN Algorithm : [n] <Algorithm.cxx::FindConfig (157)> : No Configuration available for "
        "genie::EventGeneratorListAssembler/Default at the ConfigPool",
        "########## NOTICE Decay : [n] <Decayer.cxx::LoadConfig (221)> : ",
        "########## ERROR IntLst : [n] <QELInteractionListGenerator.cxx::CreateInteractionListStrangeCC (257)> : "
        "Returning NULL InteractionList for init-state: nu-pdg:14;tgt-pdg:1000060120;",
        "########## WARN IntLst : [n] <MECInteractionListGenerator.cxx::CreateInteractiWarning in "
        "<TDirectoryFile::Append>: Replacing existing TH1: mec_cc (Potential memory leak).")

    def test_real_genie_records_from_b3_run4_diag3(self):
        real = [ln.replace("#" * 10, "1764271685") for ln in self.REAL_GENIE]
        got = [V.GENIE_RECORD.match(ln) for ln in real]
        self.assertEqual([m and (m.group(1), m.group(2), m.group(3), m.group(4)) for m in got[:5]], [
            ("NOTICE", "Messenger", "SetPrioritiesFromXmlFile", "136"), ("INFO", "TuneId", "TuneId.cxx::Build", "132"),
            ("WARN", "Algorithm", "Algorithm.cxx::FindConfig", "157"), ("NOTICE", "Decay", "Decayer.cxx::LoadConfig", "221"),
            ("ERROR", "IntLst", "QELInteractionListGenerator.cxx::CreateInteractionListStrangeCC", "257")])
        self.assertEqual([got[1].group(5), got[3].group(5)], ["G21_11a_00_000 Tune configured ", ""])
        self.assertIsNone(got[5])                                     # the splice: no record prefix survives it
        codes = self.codes(real)
        self.assertIn("coverage-none", codes)                         # none of them is a coverage record
        self.assertNotIn("coverage-damage", codes)                    # outside a sum spline they are only counted

    # Real strace lines, copied from b3-run3-diag2.out (lines 196, 198, 200, 185, 171, 190, 191: gspl2root's trace in
    # B3 run 3, by the pinned strace), uncut (each under the diagnostic's 400-character cut).
    REAL_STRACE = (
        '1487263 access("/pscratch/sd/j/josephrb/covfix-pg/products/genie_xsec/v3_04_00/NULL/G2111a00000-k250-e1000/'
        'data/master_config.xml", F_OK) = -1 ENOENT (No such file or directory)',
        '1487263 access("/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/'
        'GENIE-Generator/config/master_config.xml", F_OK) = 0',
        '1487263 stat("/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/'
        'GENIE-Generator/config/master_config.xml", {st_mode=S_IFREG|0644, st_size=25247, ...}) = 0',
        '1487263 chdir("/pscratch/sd/j/josephrb/covfix-pg/replay-20261127T050508Z/run") = 0',
        '1492898 execve("/bin/sh", ["sh", "-c", "--", "LD_DEBUG=libs LD_PRELOAD=DOESNOT"...], 0x7ffdc368dbd8 '
        '/* 156 vars */) = 0',
        '1494590 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/cvmfs/larsoft.opensciencegrid.o"...]'
        ', 0x562a5d1f9760 /* 157 vars */) = 0',
        '1494590 +++ exited with 1 +++')

    def test_real_strace_lines_from_b3_run3_diag2(self):
        ev, probs = V.parse_trace("\n".join(self.REAL_STRACE) + "\n")
        self.assertEqual(probs, [])
        cfg = "/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof/GENIE-Generator/config/master_config.xml"
        self.assertEqual([(e["pid"], e["call"], e["path"], e["ok"], e["errno"]) for e in ev], [
            ("1487263", "access", "/pscratch/sd/j/josephrb/covfix-pg/products/genie_xsec/v3_04_00/NULL/"
             "G2111a00000-k250-e1000/data/master_config.xml", False, "ENOENT"),
            ("1487263", "access", cfg, True, None), ("1487263", "stat", cfg, True, None),
            ("1487263", "chdir", "/pscratch/sd/j/josephrb/covfix-pg/replay-20261127T050508Z/run", True, None),
            ("1492898", "execve", "/bin/sh", True, None), ("1494590", "execve", "/lib/ld-linux.so.2", True, None)])
        self.assertIn("child-exit: process 1494590 exited 1", V.trace_problems("\n".join(self.REAL_STRACE) + "\n", 0))


SPL = '<spline name="genie::X/Default/nu:{nu};tgt:{tgt};N:2112;proc:Weak[CC],QES;" nknots="{k}">\n{knots}</spline>\n'


class Reduce(Tmp):
    def write(self, name, entries, gz=False):
        import gzip
        body = "<genie_xsec_spline_list>\n" + "".join(SPL.format(nu=n, tgt=t, k=k, knots="<knot> 1 2 </knot>\n" * int(k)) for n, t, k in entries) + "</genie_xsec_spline_list>\n"
        p = self.tmp / name
        (gzip.open(p, "wt") if gz else open(p, "w")).write(body)
        return str(p)

    def test_the_argv_pairs_are_f1s(self):
        self.assertEqual(V.argv_pairs((GENIE / "run_gevgen_v3.sh").read_text()),
                         {("14", "1000060120"), ("14", "1000010010")})
        self.assertEqual(V.argv_problems((GENIE / "run_gevgen_v3.sh").read_text()), [])

    def test_completeness(self):
        pairs = {("14", "1000060120"), ("14", "1000010010")}
        src = self.write("src.xml", [(14, 1000060120, 30), (14, 1000010010, 30), (12, 1000060120, 30), (14, 1000080160, 30)])
        self.assertEqual(V.reduce_problems(src, self.write("ok.xml.gz", [(14, 1000060120, 30), (14, 1000010010, 30),
                                                                          (12, 1000060120, 30)], gz=True), pairs), [])
        for name, red, code in (("a pair dropped", [(14, 1000060120, 30)], "reduce-incomplete"),
                                ("knots differ", [(14, 1000060120, 29), (14, 1000010010, 30)], "reduce-incomplete")):
            with self.subTest(name):
                self.assertIn(code, {p.split(":")[0] for p in V.reduce_problems(src, self.write(name + ".xml", red), pairs)})
        # the argv names a pair the reduced file lacks (oxygen): a STOP
        with_o = pairs | {("14", "1000080160")}
        self.assertIn("reduce-incomplete", {p.split(":")[0] for p in V.reduce_problems(
            src, self.write("ok2.xml", [(14, 1000060120, 30), (14, 1000010010, 30)]), with_o)})
        self.assertIn("reduce-pair-absent", {p.split(":")[0] for p in V.reduce_problems(
            src, src, pairs | {("16", "1000010010")})})

    def test_argv_rules(self):
        s = (GENIE / "run_gevgen_v3.sh").read_text()
        cov = '    N=1; SEED=123456789; MSG="$MSGFILE"'
        for name, bad in (("a second gevgen", s.replace("    pg_trace coverage\n", "    pg_trace coverage\n    gevgen -n 1\n")),
                          ("coverage with another seed", s.replace(cov, cov.replace("123456789", "99"))),
                          ("coverage with more events", s.replace(cov, cov.replace("N=1", "N=2"))),
                          ("genie mode with another messenger", s.replace('    MSG="$GENIE/config/Messenger_laconic.xml"',
                                                                         '    MSG="$GENIE/config/Messenger.xml"')),
                          ("genie mode's SEED from another argument", s.replace(
                              "    TUNE=$1; SPLDIR=$2; N=$3; SEED=$4; WORK=$5; FLUX=$6",
                              "    TUNE=$1; SPLDIR=$2; N=$3; SEED=$5; WORK=$5; FLUX=$6")),
                          ("genie mode outside gevgen_cmd", s.replace("    gevgen_cmd > gevgen.log 2>&1\n", "", 1))):
            with self.subTest(name):
                self.assertTrue(V.argv_problems(bad))


class Wrappers(Tmp):
    """Each CLI's unexpected exception is the one reason "internal-error: <type>"."""

    def run_main(self, argv):
        import contextlib
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = V.main(argv)
        return rc, json.loads(out.getvalue().splitlines()[-1])

    def test_each_cli_fails_closed_with_its_own_reason(self):
        bad = self.tmp / "bad.json"
        bad.write_text('{"members": 5}')
        man = self.tmp / "man.json"
        man.write_text('{"members": 5}')
        for argv in (["members-check", "--root", str(self.tmp), "--members", str(bad)],
                     ["exe-check", "--manifest", str(man), "--path", "/x"],
                     ["shape-check", "--fd", "3", "--members", str(bad), "--members-check", str(bad),
                      "--tool-check", str(bad), "--traces", str(bad), "--slot2-reduce", str(bad)],
                     ["reduce-check", "--source", str(bad), "--reduced", str(bad), "--script", str(bad)],
                     ["argv-check", "--script", str(self.tmp)],
                     ["coverage-log", "--log", str(self.tmp), "--err", str(self.tmp), "--script", str(bad), "--reduced", str(bad)],
                     ["revision-compare", "--start", str(bad), "--end", str(bad)]):
            with self.subTest(argv[0]):
                rc, rec = self.run_main(argv)
                self.assertEqual(rc, 1)
                self.assertTrue(rec["problems"] and all(p.startswith(("internal-error: ", "reduce-", "argv-",
                                                                      "coverage-", "revision-")) for p in rec["problems"]),
                                rec["problems"])
        rc, rec = self.run_main(["members-check", "--root", str(self.tmp), "--members", str(bad)])
        self.assertEqual(rec["problems"], ["internal-error: TypeError"])          # len(5): the exact reason


class Host(Tmp):
    @unittest.skipUnless(os.path.isdir("/proc/self"), "untested on this host: no /proc (macOS); recorded on the node")
    def test_host_checks_on_linux(self):
        if not shutil.which("strace"):
            self.skipTest("no strace on this host: the anchor check needs the real one")
        fd = os.open(shutil.which("strace"), os.O_RDONLY)                   # the real strace on the descriptor
        self.addCleanup(os.close, fd)
        c, why = V.host_checks(fd, str(self.tmp), ["/cvmfs/x"], mountinfo_text="")
        self.assertTrue(c["st_dev_final_dir"], why)
        self.assertTrue(c["result_anchor_real_strace"], why)

    def test_a_submount_inside_a_root_and_no_proc(self):
        if not os.path.isdir("/proc/self"):
            c, why = V.host_checks(3, str(self.tmp), ["/cvmfs/x"])
            self.assertEqual(set(why.values()), {"untested-host: no /proc"})
            self.assertFalse(any(c.values()))
        mi = ("36 35 98:0 / /cvmfs/x/products/genie rw - cvmfs2 cvmfs2 ro\n37 35 98:0 / /other rw - ext4 /dev ro\n"
              "38 35 98:0 / /cvmfs/x rw - cvmfs2 cvmfs2 ro\n39 35 98:0 / /cvmfs/x/a\\040b rw - tmpfs t rw\n")
        self.assertEqual(V.submounts(mi, ["/cvmfs/x"]), ["/cvmfs/x/a b", "/cvmfs/x/products/genie"])
        self.assertEqual(V.submounts(mi, ["/elsewhere"]), [])


class Round4(Trace):
    """The round-4 rules (RULINGS-A2.md, round 4): the coverage messenger, ROOT's RECREATE outputs, each role's own
    program, unresolved execs and reads, writes confined to W, GENIE's search list from the trace, ROOT's libraries."""
    P = "Linux64bit+3.10-2.17-e20-prof"

    def setUp(self):
        super().setUp()
        for name in ("gntpc", "gspl2root"):
            f = self.genie / self.P / "bin" / name
            f.write_text(name)
            self.manifest[f"genie/v3_04_00/{self.P}/bin/{name}"] = {"type": "file", "sha256": sha(name.encode())}

    def run_role(self, lines, role, spline="", **kw):
        text = "\n".join(lines) + "\n"
        if role == "gntpc":
            kw.setdefault("ghep_in", str(self.W / "gntp.123.ghep.root"))
        return V.trace_check(text, 0, role, "G21_11a_00_000", spline, sha(b"spline") if spline else "",
                             str(self.W), self.record, self.manifest, self.private, str(self.W), {},
                             genie_root=str(self.genie), repo=str(self.repo), private_root=str(self.priv),
                             gxmlpath=self.xdata, xsec_data=self.xdata, **kw)

    def gntpc(self, *mid):
        return ([f'200 execve("{self.genie}/{self.P}/bin/gntpc", ["gntpc"], 0x1 /* 3 vars */) = 0',
                 '200 openat(AT_FDCWD, "gntp.123.ghep.root", O_RDONLY) = 3']
                + list(mid) + ["200 +++ exited with 0 +++"])

    RECREATE = ('200 access("genie_v3.gst.root", F_OK) = -1 ENOENT (No such file or directory)',
                '200 openat(AT_FDCWD, "genie_v3.gst.root", O_RDWR|O_CREAT, 0644) = 4')

    def test_the_coverage_messenger_is_pinned_in_code(self):
        msg = self.W / "out/Messenger_pg.xml"
        msg.parent.mkdir()
        msg.write_bytes(V.messenger((RECORD_DIR / "Messenger_laconic.xml").read_bytes()))
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{msg}", O_RDONLY) = 3')
        rec = self.check(g, role="coverage", messenger=str(msg))
        self.assertTrue(rec["pass"], rec["problems"])
        self.assert_fails(self.check(g, role="coverage"), "messenger-none:")
        self.assert_fails(self.check(role="coverage", messenger=str(msg)), "messenger-not-opened:")
        self.assert_fails(self.check(g, role="gevgen", messenger=str(msg)), "messenger-role:")
        self.assert_fails(self.check(g, role="gevgen"), "gated-mismatch:")          # the sealed run may not read it
        msg.write_bytes(b"<other/>")
        self.assert_fails(self.check(g, role="coverage", messenger=str(msg)), "gated-mismatch:")

    def test_root_recreate_is_an_output_only_where_the_role_writes_it(self):
        rec = self.run_role(self.gntpc(*self.RECREATE), "gntpc")
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertFalse(rec["gated"])
        unlinked = ('200 access("genie_v3.gst.root", F_OK) = 0', '200 unlink("genie_v3.gst.root") = 0', self.RECREATE[1])
        self.assertTrue(self.run_role(self.gntpc(*unlinked), "gntpc")["pass"])
        for name, mid in (("no fresh-file probe", self.RECREATE[1:]),
                          ("the probe found it", ('200 access("genie_v3.gst.root", F_OK) = 0', self.RECREATE[1])),
                          ("another process probed", ('201 access("genie_v3.gst.root", F_OK) = -1 ENOENT (No such file or directory)',
                                                      self.RECREATE[1], "201 +++ exited with 0 +++")),
                          ("not the role's output", (self.RECREATE[0].replace("genie_v3", "genie_x"),
                                                     self.RECREATE[1].replace("genie_v3", "genie_x")))):
            with self.subTest(name):
                self.assert_fails(self.run_role(self.gntpc(*mid), "gntpc"), "gated-mismatch:")

    def test_gntpc_reads_its_ghep_and_writes_its_gst(self):
        g = self.gntpc(*self.RECREATE)
        self.assert_fails(self.run_role([ln for ln in g if "ghep" not in ln], "gntpc"), "gntpc-io:")
        self.assert_fails(self.run_role([ln for ln in g if "gst" not in ln], "gntpc"), "gntpc-io:")

    def test_each_role_runs_its_own_program(self):
        self.assert_fails(self.run_role(["200 +++ exited with 0 +++"], "gntpc"), "initial-program:")   # exit only
        g = self.good_lines()
        g[0] = g[0].replace("bin/gevgen", "bin/gntpc")
        self.assert_fails(self.check(g), "initial-program:")
        g = self.gntpc(*self.RECREATE)
        g[0] = g[0].replace("bin/gntpc", "bin/gevgen")
        self.assert_fails(self.run_role(g, "gntpc"), "initial-program:")

    def test_an_unresolved_exec_fails(self):
        for lines in (('100 chdir("/") = 0', '100 execve("worker", ["worker"], 0x1 /* 1 vars */) = 0'),
                      ('100 execveat(3, "", ["x"], 0x1 /* 1 vars */, AT_EMPTY_PATH) = 0',),
                      ('100 execveat(5, "rel", ["x"], 0x1 /* 1 vars */, 0) = 0',)):
            with self.subTest(lines[-1]):
                g = self.good_lines()
                g[1:1] = list(lines)
                rec = self.check(g)
                self.assert_fails(rec, "exec-unresolved:")
                self.assertFalse([p for p in rec["problems"] if p.startswith("undecodable")])

    def test_an_unresolved_read_fails_whatever_its_name(self):
        g = self.good_lines()
        g.insert(1, '100 openat(5, "isotopes.cfg", O_RDONLY) = 6')
        self.assert_fails(self.check(g), "dirfd-relative:")
        g = [ln for ln in self.good_lines() if "mcjob" not in ln]
        g[1:1] = ['100 chdir("/") = 0', '100 stat("x.txt", 0x7ffd) = -1 ENOENT (No such file or directory)']
        self.assertTrue(self.check(g)["pass"])                         # a failed probe stays an observation
        g.insert(3, '100 openat(AT_FDCWD, "data.txt", O_RDONLY) = 3')
        self.assert_fails(self.check(g), "cwd-unknown:")

    def test_a_final_link_under_dotdot_resolves_outside(self):
        (self.W / "sub").mkdir()
        out = self.tmp / "outside"
        out.mkdir()
        (out / "data.txt").write_text("x")
        (self.W / "sub/data.txt").symlink_to(out / "data.txt")
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{self.W}/sub/../sub/data.txt", O_RDONLY) = 3')
        self.assert_fails(self.check(g), "dotdot-outside-roots:")

    def test_writes_stay_in_w(self):
        W = self.W
        for line in ('100 openat(AT_FDCWD, "/tmp/pg-x.txt", O_WRONLY|O_CREAT|O_TRUNC, 0644) = 3',
                     '100 openat(AT_FDCWD, "/tmp/pg-x.txt", O_RDWR) = 3',
                     f'100 rename("{W}/a", "/tmp/pg-b") = 0', '100 unlink("/tmp/pg-c") = 0',
                     f'100 renameat2(AT_FDCWD, "/tmp/pg-d", AT_FDCWD, "{W}/d", 0) = 0',
                     f'100 link("/etc/hosts", "{W}/h") = 0', '100 symlink("x", "/tmp/pg-l") = 0',
                     '100 unlinkat(AT_FDCWD, "/tmp/pg-e", 0) = 0', '100 symlinkat("x", AT_FDCWD, "/tmp/pg-f") = 0',
                     '100 linkat(AT_FDCWD, "/etc/hosts", AT_FDCWD, "/tmp/pg-g", 0) = 0',
                     '100 renameat(AT_FDCWD, "/tmp/pg-h", AT_FDCWD, "/tmp/pg-i") = 0'):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                rec = self.check(g)
                self.assert_fails(rec, "write-outside-w:")
                self.assertFalse([p for p in rec["problems"] if p.startswith("undecodable")])
        for line in ('100 openat(AT_FDCWD, "/dev/null", O_WRONLY) = 3', f'100 rename("{W}/a", "{W}/b") = 0',
                     f'100 unlink("{W}/c") = 0', '100 unlink("/tmp/pg-c") = -1 ENOENT (No such file or directory)',
                     f'100 mkdir("{W}/d", 0755) = 0'):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                rec = self.check(g)
                self.assertTrue(rec["pass"], rec["problems"])

    def test_genies_search_list_from_the_trace(self):
        g, C, b = self.genie, self.C, "ModelConfiguration.xml"
        good = self.good_lines()
        i = next(k for k, ln in enumerate(good) if f'openat(AT_FDCWD, "{g}/{C}/G21_11a/{b}"' in ln)
        x = list(good)
        x.insert(i, f'100 access("/evil/{b}", F_OK) = -1 ENOENT (No such file or directory)')     # GALGCONF, say
        self.assert_fails(self.check(x), "search-path:")
        x = [ln for ln in good if "G21_11a_00_000/ModelConfiguration" not in ln]                  # a directory skipped
        self.assert_fails(self.check(x), "search-probes:")
        x = list(good)
        x.insert(i, f'100 access("{g}/{C}/G21_11a/G21_11a_00_000/{b}", F_OK) = 0')               # found earlier
        self.assert_fails(self.check(x), "search-probes:")
        x = [ln.replace("G21_11a_00_000/ModelConfiguration.xml\", F_OK) = -1 ENOENT (No such file or directory)",
                        "G21_11a_00_000/ModelConfiguration.xml\", F_OK) = 0") for ln in good
             if f'access("{g}/{C}/G21_11a/{b}"' not in ln]                       # found in the tune dir, read elsewhere
        self.assert_fails(self.check(x), "search-probes:")
        x = list(good)                                                     # the same lookup twice: two whole runs
        x[i:i] = [ln for ln in good if "access(" in ln and b in ln]
        self.assertTrue(self.check(x)["pass"], self.check(x)["problems"])
        mc = f"{g}/{C}/master_config.xml"                                  # an explicit path, tried in each dir
        walk = self.xml(mc)[:-1]
        j = good.index(walk[0])
        for tuned in (False, True):          # after the tune is configured (K9), only its list
            x = list(good)
            x[j:j + len(walk)] = [f'100 access("{d}/{mc}", F_OK) = -1 ENOENT (No such file or directory)'
                                  for d in self.search_list(tuned)] + [f'100 access("{mc}", F_OK) = 0']
            if tuned:
                self.assertTrue(self.check(x)["pass"], self.check(x)["problems"])
            else:
                self.assert_fails(self.check(x), "search-phase:")
        x[j:j + 1] = []                                                    # one directory not tried
        self.assert_fails(self.check(x), "search-probes:")

    def test_root_and_genie_libraries_come_from_cvmfs(self):
        g = self.good_lines()
        g.insert(1, '100 openat(AT_FDCWD, "/usr/lib64/libCore.so", O_RDONLY|O_CLOEXEC) = 3')
        self.assert_fails(self.check(g), "so-not-cvmfs:")
        g = self.good_lines()
        g.insert(1, '100 openat(AT_FDCWD, "/usr/lib64/libxml2.so.2", O_RDONLY|O_CLOEXEC) = 3')
        self.assertTrue(self.check(g)["pass"])
        rec = self.check()
        lib = str(self.genie / self.P / "lib/libGFwEG.so")
        got = {x["path"]: x for x in rec["libraries"]}
        self.assertEqual(got[lib]["sha256"], sha((self.genie / self.P / "lib/libGFwEG-3.04.00.so").read_bytes()))


class Round4Checks(Tmp):
    def test_the_device_walk_refuses_another_mount(self):
        other = "/proc" if os.path.isdir("/proc/self") else "/dev"          # another mount on either host
        probs = V.device_walk_problems("/", only={os.path.basename(other)})
        self.assertTrue(any(p.startswith("members-device:") for p in probs), probs)
        self.assertEqual(V.device_walk_problems(str(self.tmp)), [])

    def test_the_revision_may_change_only_with_every_cvmfs_file_rehashed(self):
        f = self.tmp / "a.xml"
        f.write_text("a")
        recs = [{"gated": [{"path": str(f), "sha256": sha(b"a"), "match": True}]}]
        same = {"revision": "5", "root_hash": "h"}
        self.assertEqual(V.revision_problems(same, dict(same), recs, repo=str(self.tmp)), [])
        moved = {"revision": "6", "root_hash": "k"}
        self.assertEqual(V.revision_problems(same, moved, recs, repo=str(self.tmp)), [])
        self.assertIn("revision-unverified", {p.split(":")[0] for p in V.revision_problems(same, moved, [], repo=str(self.tmp))})
        f.write_text("b")
        self.assertIn("revision-rehash", {p.split(":")[0] for p in V.revision_problems(same, moved, recs, repo=str(self.tmp))})
        self.assertEqual(V.revision_problems(same, dict(same), recs, repo=str(self.tmp)), [])     # unchanged: no rehash
        bad = [{"gated": [{"path": str(f), "sha256": sha(b"b"), "match": False}]}]
        self.assertIn("revision-rehash", {p.split(":")[0] for p in V.revision_problems(same, moved, bad, repo=str(self.tmp))})


KNOT = '<spline name="genie::X/Default/nu:{nu};tgt:{tgt};N:2112;proc:Weak[CC],QES;" nknots="2">\n{knots}</spline>\n'


class Round4Reduce(Tmp):
    PAIRS = {("14", "1000060120"), ("14", "1000010010")}

    def write(self, name, splines, tune="G21_11a_00_000"):
        body = (f'<genie_xsec_spline_list version="3.00" uselog="1">\n<genie_tune name="{tune}">\n'
                + "".join(KNOT.format(nu=n, tgt=t, knots=k) for n, t, k in splines) + "</genie_tune>\n</genie_xsec_spline_list>\n")
        p = self.tmp / name
        p.write_text(body)
        return str(p)

    K = "<knot> <E> 1 </E> <xsec> 2 </xsec> </knot>\n<knot> <E> 3 </E> <xsec> 4 </xsec> </knot>\n"

    def codes(self, src, red):
        return {p.split(":")[0] for p in V.reduce_problems(src, red, self.PAIRS)}

    def test_knot_values_tune_and_duplicates(self):
        both = [(14, 1000060120, self.K), (14, 1000010010, self.K)]
        src = self.write("src.xml", both + [(12, 1000060120, self.K)])
        self.assertEqual(self.codes(src, self.write("ok.xml", both)), set())
        self.assertIn("reduce-incomplete", self.codes(src, self.write("v.xml", [(14, 1000060120, self.K.replace("> 4 <", "> 5 <")),
                                                                                  (14, 1000010010, self.K)])))
        self.assertIn("reduce-incomplete", self.codes(src, self.write("t.xml", both, tune="G18_02a_00_000")))
        self.assertIn("reduce-duplicate", self.codes(src, self.write("d.xml", both + [(14, 1000010010, self.K)])))


class Round4Coverage(Tmp):
    def test_the_coverage_block_assigns_nothing_else(self):
        s = (GENIE / "run_gevgen_v3.sh").read_text()
        cov = '    N=1; SEED=123456789; MSG="$MSGFILE"'
        self.assertEqual(V.argv_problems(s), [])
        bad = s.replace(cov, cov + "\n    TUNE=G18_02a_00_000")
        self.assertIn("argv-coverage", {p.split(":")[0] for p in V.argv_problems(bad)})
        pos = "    TUNE=$1; SPLDIR=$2; WORK=$3; FLUX=$4; MSGFILE=$5\n"
        early = s.replace(pos, pos + "    TUNE=G18_02a_00_000\n")                  # before the tail, which stays whole
        self.assertNotEqual(early, s)
        self.assertIn("argv-coverage", {p.split(":")[0] for p in V.argv_problems(early)})
        run = "    gevgen_cmd > gevgen.log 2> gevgen.err"                         # round 10: its stderr apart
        moved = s.replace(cov + "\n" + run, run + "\n" + cov)
        self.assertNotEqual(moved, s)                                         # the seed set after gevgen has run
        self.assertIn("argv-coverage", {p.split(":")[0] for p in V.argv_problems(moved)})
        bad = s.replace('    --tune "$TUNE" \\\n', '    --tune "$TUNE" \\\n    --xml-path /evil \\\n')
        self.assertNotEqual(bad, s)
        self.assertIn("argv-xmlpath", {p.split(":")[0] for p in V.argv_problems(bad)})


class CommentScan(unittest.TestCase):
    """The bug that bit three times: an inline comment appended to a line swallowed the code that continued it.
    Fails on a comment that reads as code: a call, a comparison, a boolean, or a tuple element."""
    CODE = re.compile(r"\.get\(|\bis (True|False|None)\b|\b(and|or) [a-z_]+[.(\[]|\", \"|None\)|\)\)\s*$|^\s*\(\"")

    def offenders(self, text):
        import tokenize
        out = []
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT and self.CODE.search(tok.string[1:]):
                out.append((tok.start[0], tok.string))
        return out

    def test_no_comment_swallowed_code(self):
        files = [GENIE / n for n in ("pg_verify.py", "pg_lib.py", "gen5d_v3.py")] + [
            Path(__file__).parent / n for n in ("test_pg_verify.py", "test_covfix_pg.py")] + sorted(
            (REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg").glob("*/*.py")) + [
            REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/mutrun.py"]
        files = [f for f in files if f.exists()]                 # mutrun's sandbox copies a subset
        self.assertGreaterEqual(len(files), 8)
        bad = {str(f.relative_to(REPO)): self.offenders(f.read_text()) for f in files}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_the_scan_catches_the_three_past_cases(self):
        for text in ('x = (a and b   # no container and mcheck.get("pass") is True\n     and c)\n',
                     'E = [("a", "dir", None),   # the real shape ("genie_xsec/v3_04_00/NULL", "dir", None),\n     ("b",)]\n',
                     'y = f(1)   # and g(2))\n'):
            with self.subTest(text[:30]):
                self.assertTrue(self.offenders(text), text)


class NodeRecord(Tmp):
    def test_the_node_record(self):
        proc = self.tmp / "proc"
        for pid, uid in (("1", 0), ("20", os.getuid()), ("30", 4242), ("31", 999)):
            (proc / pid).mkdir(parents=True)
            (proc / pid / "status").write_text(f"Name:\tx\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n")
        mounts = "proc /proc proc rw,nosuid,nodev,noexec,relatime,hidepid=2 0 0\n/dev/sda / ext4 rw 0 0\n"
        rec = V.node_record(mounts, {"SLURM_JOB_ID": "1", "SLURM_CPUS_ON_NODE": str(os.cpu_count())}, proc=str(proc))
        self.assertEqual((rec["hidepid"], rec["slurm_job"], rec["all_cpus_allocated"]), ("2", True, True))
        self.assertEqual(rec["proc_options"], "rw,nosuid,nodev,noexec,relatime,hidepid=2")
        self.assertEqual(rec["other_user_processes"], 1 if os.getuid() != 4242 else 0)
        rec = V.node_record("proc /proc proc rw 0 0\n", {}, proc=str(proc))
        self.assertEqual((rec["hidepid"], rec["slurm_job"], rec["all_cpus_allocated"]), ("0", False, False))
        self.assertTrue(rec["pass"])                                      # a record, never a gate


class Round5(Round4):
    """Round 5 (delta-read-r5/DISPOSITIONS.md, the director's GO 2026-11-25), each against the real format: GENIE
    R-3_04_00's XML lookups (XmlParserUtils GetXMLPathList/GetXMLFilePath, AlgConfigPool's re-probe), ROOT's
    RECREATE, gntpc bound to its gevgen's GHEP, O_TRUNC, links, mkdir/mknod/truncate, exact terminal records."""

    def setUp(self):
        super().setUp()
        m = self.genie / self.C / "Messenger.xml"
        m.write_text("messenger")
        self.manifest[f"genie/v3_04_00/{self.C}/Messenger.xml"] = {"type": "file", "sha256": sha(b"messenger")}

    def test_the_untuned_list_and_algconfigpools_re_probe(self):
        m = f"{self.genie}/{self.C}/Messenger.xml"
        for tuned, recheck in ((False, False), (False, True), (True, True)):
            with self.subTest(tuned=tuned, recheck=recheck):
                g = self.good_lines()
                g[1:1] = self.xml(m, tuned=tuned, recheck=recheck)        # Messenger::Configure, before the tune
                self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])
        g = self.good_lines()
        w = self.xml(m, tuned=False)
        w.insert(-1, f'100 access("{self.genie}/{self.C}/G21_11a/Messenger.xml", F_OK) = 0')   # a re-probe elsewhere
        g[1:1] = w
        self.assert_fails(self.check(g), "search-probes:")
        g = self.good_lines()
        w = self.xml(m, tuned=False)
        g[1:1] = w[1:]                                                      # GXMLPATH's directory not tried
        self.assert_fails(self.check(g), "search-probes:")

    def test_a_searched_read_needs_its_search(self):
        ev = f"{self.genie}/{self.C}/G21_11a/EventGenerator.xml"
        g = [ln for ln in self.good_lines() if not (ln.split(" ", 1)[1].startswith("access(") and "EventGenerator" in ln)]
        self.assert_fails(self.check(g), f"search-probes: EventGenerator.xml read at {ev} with no search")

    def test_a_failed_search_before_a_found_one(self):
        mc = f"{self.genie}/{self.C}/G21_11a/ModelConfiguration.xml"
        failed = [f'100 access("{d}/ModelConfiguration.xml", F_OK) = -1 ENOENT (No such file or directory)'
                  for d in self.search_list(tuned=False)]                  # before the tune: absent everywhere
        g = self.good_lines()
        i = g.index(self.xml(mc)[0])
        g[i:i] = failed
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])
        g = self.good_lines()
        g[i:i] = failed[:-1]                                               # a search that stopped short
        self.assert_fails(self.check(g), "search-probes:")

    def test_an_open_consumes_freshness(self):
        twice = self.RECREATE + ('200 openat(AT_FDCWD, "genie_v3.gst.root", O_RDWR|O_CREAT, 0644) = 5',)
        self.assert_fails(self.run_role(self.gntpc(*twice), "gntpc"), "gated-mismatch:")

    def test_gntpc_reads_the_ghep_its_gevgen_wrote(self):
        gev = ('100 access("gntp.123.ghep.root", F_OK) = -1 ENOENT (No such file or directory)\n'
               '100 openat(AT_FDCWD, "gntp.123.ghep.root", O_RDWR|O_CREAT, 0644) = 7\n'
               '100 openat(AT_FDCWD, "input-flux.root", O_RDWR|O_CREAT, 0644) = 8\n')
        self.assertEqual(V.created_ghep(gev, str(self.W)), str(self.W / "gntp.123.ghep.root"))
        self.assertIsNone(V.created_ghep(gev + gev.replace("123", "124"), str(self.W)))        # two: no binding
        self.assertTrue(self.run_role(self.gntpc(*self.RECREATE), "gntpc")["pass"])
        self.assert_fails(self.run_role(self.gntpc(*self.RECREATE), "gntpc", ghep_in=str(self.W / "gntp.9.ghep.root")),
                          "gntpc-io:")
        self.assert_fails(self.run_role(self.gntpc(*self.RECREATE), "gntpc", ghep_in=None), "gntpc-input-unbound:")
        extra = ('200 openat(AT_FDCWD, "gntp.124.ghep.root", O_RDONLY) = 6',) + self.RECREATE
        self.assert_fails(self.run_role(self.gntpc(*extra), "gntpc"), "gntpc-io:")

    def test_truncation_links_and_the_new_mutations(self):
        W = self.W
        for line, code in (('100 openat(AT_FDCWD, "/tmp/pg-t", O_RDONLY|O_TRUNC) = 3', "write-outside-w:"),
                           ('100 mkdir("/tmp/pg-d", 0700) = 0', "write-outside-w:"),
                           ('100 mkdirat(AT_FDCWD, "/tmp/pg-d", 0700) = 0', "write-outside-w:"),
                           ('100 mknod("/tmp/pg-p", S_IFIFO|0600) = 0', "write-outside-w:"),
                           ('100 mknodat(AT_FDCWD, "/tmp/pg-p", S_IFIFO|0600) = 0', "write-outside-w:"),
                           ('100 truncate("/tmp/pg-f", 0) = 0', "write-outside-w:"),
                           (f'100 symlink("/etc/hosts", "{W}/l") = 0', "link-made:"),
                           (f'100 link("{W}/a", "{W}/b") = 0', "link-made:"),
                           (f'100 symlinkat("/etc", AT_FDCWD, "{W}/e") = 0', "link-made:")):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                rec = self.check(g)
                self.assert_fails(rec, code)
                self.assertFalse([p for p in rec["problems"] if p.startswith("undecodable")])
        g = self.good_lines()
        g.insert(1, '100 mkdir("/tmp/pg-d", 0700) = -1 EEXIST (File exists)')        # failed: nothing changed
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])

    def test_terminal_records_are_exact(self):
        codes = lambda t: {p.split(":")[0] for p in V.trace_problems(t, 0)}
        ok = '9 openat(AT_FDCWD, "/x", O_RDONLY) = 3\n9 +++ exited with 0 +++\n'
        self.assertEqual(codes(ok), set())
        self.assertIn("terminal-malformed", codes(ok.replace("+++\n", "+++ junk\n")))
        self.assertIn("after-terminal", codes(ok + '9 access("/y", F_OK) = 0\n'))
        self.assertIn("unfinished-overwritten", codes('9 openat(AT_FDCWD, "/x", O_RDONLY <unfinished ...>\n'
                                                      '9 access("/y", F_OK <unfinished ...>\n'
                                                      '9 <... access resumed>) = 0\n9 +++ exited with 0 +++\n'))
        self.assertEqual(codes('9 +++ killed by SIGKILL +++\n'), {"killed", "initial-exit"})

    def test_the_genie_block_assigns_only_f1s_inputs(self):
        s = (GENIE / "run_gevgen_v3.sh").read_text()
        self.assertEqual(V.argv_problems(s), [])
        msg = '    MSG="$GENIE/config/Messenger_laconic.xml"\n'
        self.assertEqual(s.count(msg), 1)
        bad = s.replace(msg, msg + "    TUNE=G18_02a_00_000\n")                  # sealed-only (codex C12)
        self.assertIn("argv-genie", {p.split(":")[0] for p in V.argv_problems(bad)})


class Round5Data(Tmp):
    """Round 5: splines parsed as XML (a commented spline is not one; knots counted), every pinned CVMFS file hashed
    at the start and the end (Q1), gated links re-hashed by their real path (B8), the core-dump route recorded (Q2)."""

    def spl(self, name, body):
        p = self.tmp / name
        p.write_text(f'<genie_xsec_spline_list version="3.00" uselog="1">\n<genie_tune name="G21_11a_00_000">\n{body}'
                     "</genie_tune>\n</genie_xsec_spline_list>\n")
        return str(p)

    def test_a_commented_spline_is_not_one_and_knots_are_counted(self):
        one = ('<spline name="genie::X/D/nu:14;tgt:1000010010;N:2112;proc:Weak[CC],QES;" nknots="2">\n'
               "<knot> <E> 1 </E> <xsec> 2 </xsec> </knot>\n<knot> <E> 3 </E> <xsec> 4 </xsec> </knot>\n</spline>\n")
        pairs = {("14", "1000010010")}
        src = self.spl("src.xml", one)
        self.assertEqual(V.reduce_problems(src, self.spl("red.xml", one), pairs), [])
        hidden = self.spl("hid.xml", f"<!--\n{one}-->\n")
        self.assertIn("reduce-incomplete", {p.split(":")[0] for p in V.reduce_problems(src, hidden, pairs)})
        short = self.spl("short.xml", one.replace("<knot> <E> 3 </E> <xsec> 4 </xsec> </knot>\n", ""))
        self.assertIn("reduce-knots", {p.split(":")[0] for p in V.reduce_problems(src, short, pairs)})
        with self.assertRaises(V.Fail):                                     # not a well-formed document
            V.reduce_problems(src, self.spl("b.xml", one + "<x>"), pairs)

    def test_every_pinned_file_is_hashed(self):
        prod = self.tmp / "products"
        (prod / "genie/v3_04_00/lib").mkdir(parents=True)
        (prod / "genie/v3_04_00/lib/libA.so").write_bytes(b"a")
        (prod / "genie/v3_04_00/lib/libB.so").symlink_to("libA.so")
        extra = self.tmp / "README"
        extra.write_bytes(b"r")
        man = {"genie/v3_04_00/lib": {"type": "dir"}, "genie/v3_04_00/lib/libA.so": {"type": "file", "sha256": sha(b"a")},
               "genie/v3_04_00/lib/libB.so": {"type": "symlink", "target": "libA.so"}}
        rec = V.pin_hash(man, str(prod), {str(extra): sha(b"r")})
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertEqual((rec["files"], rec["links"]), (2, 1))
        self.assertEqual(rec["hashes"][str(prod / "genie/v3_04_00/lib/libA.so")], sha(b"a"))
        (prod / "genie/v3_04_00/lib/libA.so").write_bytes(b"A")
        self.assertEqual([p.split(":")[0] for p in V.pin_hash(man, str(prod), {})["problems"]], ["pin-mismatch"])
        (prod / "genie/v3_04_00/lib/libA.so").write_bytes(b"a")
        (prod / "genie/v3_04_00/lib/libB.so").unlink()
        (prod / "genie/v3_04_00/lib/libB.so").symlink_to("libC.so")
        self.assertEqual([p.split(":")[0] for p in V.pin_hash(man, str(prod), {})["problems"]], ["pin-link"])
        self.assertFalse(V.pin_hash({}, str(prod), {})["pass"])                # nothing hashed is not a pass

    def test_a_gated_link_re_hashes_by_its_real_path(self):
        repo = self.tmp / "cvmfs"
        repo.mkdir()
        (repo / "f.xml").write_bytes(b"x")
        (repo / "l.xml").symlink_to("f.xml")
        recs = [{"gated": [{"path": str(repo / "l.xml"), "sha256": sha(b"x"), "match": True}]}]
        start, end = {"revision": "1", "root_hash": "a"}, {"revision": "2", "root_hash": "b"}
        self.assertEqual(V.revision_problems(start, end, recs, repo=str(repo)), [])
        (repo / "f.xml").write_bytes(b"y")
        self.assertEqual([p.split(":")[0] for p in V.revision_problems(start, end, recs, repo=str(repo))],
                         ["revision-rehash"])

    def test_the_core_dump_route_is_recorded(self):
        proc = self.tmp / "proc"
        (proc / "sys/kernel").mkdir(parents=True)
        (proc / "sys/kernel/core_pattern").write_text("|/usr/lib/systemd/systemd-coredump %P\n")
        rec = V.node_record("proc /proc proc rw 0 0\n", {}, proc=str(proc))
        self.assertEqual(rec["core_pattern"], "|/usr/lib/systemd/systemd-coredump %P")
        self.assertEqual(len(rec["core_limit"]), 2)
        self.assertTrue(rec["pass"])


class Round5Drain(unittest.TestCase):
    """B9: the drain KILLs the session's survivors at every poll, against a monotonic deadline; one outside the
    session with a cwd in W is reported and never signalled; a list that cannot be read fails."""

    def run_drain(self, scans, seconds=30.0):
        t, killed = [0.0], []
        it = iter(scans)
        last = [None]

        def scan(w, sid, skip):
            last[0] = next(it, last[0])
            return last[0]
        rec, rc = V.drain("/W", 5, [], seconds, scan=scan, kill=lambda p, s: killed.append(p),
                          clock=lambda: t[0], sleep=lambda d: t.__setitem__(0, t[0] + d))
        return rec, rc, killed, t[0]

    def test_survivors_end(self):
        rec, rc, killed, _ = self.run_drain([([7], []), ([7, 8], []), ([], [])])
        self.assertEqual((rec["own"], rec["polls"], rec["left"], rc), (1, 3, 0, 0))   # the last poll confirms (K7)
        self.assertEqual(killed, [7, 7, 8])                                   # a new survivor is signalled too

    def test_the_deadline_is_monotonic_and_bounded(self):
        rec, rc, killed, t = self.run_drain([([7], [])], seconds=30.0)
        self.assertEqual((rec["left"], rc), (1, 1))
        self.assertEqual(t, 30.0)
        self.assertEqual(rec["polls"], 60)

    def test_a_foreign_process_is_reported_and_left_alone(self):
        rec, rc, killed, _ = self.run_drain([([], [9])])
        self.assertEqual((rec["foreign"], rc, killed), (1, 3, []))
        rec, rc, killed, _ = self.run_drain([([7], [9]), ([], [9])])
        self.assertEqual((rc, killed), (3, [7]))

    def test_an_unreadable_list_fails(self):
        with self.assertRaises(V.Fail):
            V.survivor_scan("/W", 0, [], proc="/nonexistent", run=lambda *a, **k: subprocess.CompletedProcess(a, 1, "", ""))

    def test_the_real_scan_finds_a_session_member_that_left_w(self):
        w = tempfile.mkdtemp(prefix="pgd-")
        self.addCleanup(shutil.rmtree, w, ignore_errors=True)
        lead = subprocess.Popen([sys.executable, "-I", "-c", "import os, time; os.setsid(); os.chdir('/'); time.sleep(30)"])
        self.addCleanup(lambda: (lead.kill(), lead.wait()))
        import time
        for _ in range(50):
            try:
                if os.getsid(lead.pid) == lead.pid:
                    break
            except ProcessLookupError:
                pass
            time.sleep(0.05)
        own, foreign = V.survivor_scan(w, lead.pid, [])
        self.assertEqual((own, foreign), ([lead.pid], []))
        side = subprocess.Popen(["sleep", "30"], cwd=w)
        self.addCleanup(lambda: (side.kill(), side.wait()))
        time.sleep(0.2)
        own, foreign = V.survivor_scan(w, lead.pid, [])
        self.assertEqual((own, foreign), ([lead.pid], [side.pid]))


class Round6(Round5):
    """Round 5's confirm read (delta-read-r5/confirm/DISPOSITIONS.md, the director's GO): GENIE's Messenger lookups
    as Messenger.cxx makes them (K1), the tuned list once the tune is configured (K9), a complete call while one is
    pending (K11), writes through a linked directory (K12), the GHEP gevgen's own (F4), every assignment form (F12)."""

    def messenger(self, m, pid=100, tuned=False):
        """Messenger::Configure: GetXMLFilePath("Messenger.xml") walks the list to the first directory with it; then
        SetPrioritiesFromXmlFile calls GetXMLFilePath on that absolute path, which probes each directory + "/" + the
        path (all absent) and returns it as given; libxml2 opens it (Messenger.cxx:103, :132; XmlParserUtils.cxx:107-125)."""
        walk = self.xml(m, pid=pid, tuned=tuned, recheck=False)[:-1]
        expl = [f'{pid} access("{d}/{m}", F_OK) = -1 ENOENT (No such file or directory)' for d in self.search_list(tuned)]
        return walk + expl + [f'{pid} openat(AT_FDCWD, "{m}", O_RDONLY) = 4']

    def test_messengers_two_lookups(self):
        m = f"{self.genie}/{self.C}/Messenger.xml"
        g = self.good_lines()
        g[1:1] = self.messenger(m)
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])
        g = self.good_lines()
        w = self.messenger(m)
        w[0] = w[0].replace(" = -1 ENOENT (No such file or directory)", " = 0")   # it found GXMLPATH's copy first
        g[1:1] = w
        self.assert_fails(self.check(g), "search-probes:")

    def test_once_tuned_a_process_never_walks_the_untuned_list(self):
        m = f"{self.genie}/{self.C}/Messenger.xml"
        g = self.good_lines()
        end = g.index("101 +++ exited with 0 +++")
        g[end:end] = self.xml(m, tuned=True)                                # after the tune: its list
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])
        g = self.good_lines()
        g[end:end] = self.xml(m, tuned=False)                               # the tune's directories skipped
        self.assert_fails(self.check(g), "search-phase:")

    def test_a_complete_call_while_one_is_pending(self):
        codes = lambda t: {p.split(":")[0] for p in V.trace_problems(t, 0)}
        self.assertIn("resume-mismatch", codes('9 openat(AT_FDCWD, "/x", O_RDONLY <unfinished ...>\n'
                                               '9 access("/y", F_OK) = 0\n9 <... openat resumed>) = 3\n'
                                               '9 +++ exited with 0 +++\n'))
        self.assertEqual(codes('9 openat(AT_FDCWD, "/x", O_RDONLY <unfinished ...>\n10 access("/y", F_OK) = 0\n'
                               '9 <... openat resumed>) = 3\n10 +++ exited with 0 +++\n9 +++ exited with 0 +++\n'), set())

    def test_a_write_through_a_linked_directory_leaves_w(self):
        out = self.tmp / "elsewhere"
        out.mkdir()
        (self.W / "lnk").symlink_to(out)
        W = self.W
        for line in (f'100 mkdir("{W}/lnk/d", 0700) = 0', f'100 mknod("{W}/lnk/p", S_IFIFO|0600) = 0',
                     f'100 truncate("{W}/lnk/f", 0) = 0',
                     f'100 openat(AT_FDCWD, "{W}/lnk/f", O_WRONLY|O_CREAT|O_TRUNC, 0644) = 5'):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                self.assert_fails(self.check(g), "write-outside-w:")
        (out / "f").write_text("x")
        (self.W / "lf").symlink_to(out / "f")                               # the last component a link: followed
        for line in (f'100 truncate("{W}/lf", 0) = 0', f'100 openat(AT_FDCWD, "{W}/lf", O_WRONLY|O_TRUNC) = 5'):
            with self.subTest(line):
                g = self.good_lines()
                g.insert(1, line)
                self.assert_fails(self.check(g), "write-outside-w:")
        g = self.good_lines()
        g.insert(1, f'100 mkdir("{W}/d", 0700) = 0')                       # a real directory of W
        self.assertTrue(self.check(g)["pass"], self.check(g)["problems"])

    def test_the_ghep_is_gevgens_own(self):
        gev = ('100 execve("/b/gevgen", ["gevgen"], 0x1 /* 1 vars */) = 0\n'
               '101 openat(AT_FDCWD, "gntp.123.ghep.root", O_RDWR|O_CREAT|O_TRUNC, 0644) = 7\n')
        self.assertIsNone(V.created_ghep(gev, str(self.W)))                    # a child's, not gevgen's
        self.assertEqual(V.created_ghep(gev.replace("101 open", "100 open"), str(self.W)),
                         str(self.W / "gntp.123.ghep.root"))

    def test_every_assignment_form(self):
        s = (GENIE / "run_gevgen_v3.sh").read_text()
        msg = '    MSG="$GENIE/config/Messenger_laconic.xml"\n'
        for extra in ("    TUNE[0]=G18_02a_00_000\n", "    TUNE+=x\n", "    SEED[0]=1\n"):
            with self.subTest(extra):
                self.assertIn("argv-genie", {p.split(":")[0] for p in V.argv_problems(s.replace(msg, msg + extra))})


class Round6Drain(unittest.TestCase):
    """K7: quiet means two empty scans in a row, and a process whose state cannot be read is not a zombie."""

    def test_quiet_needs_two_empty_scans(self):
        seq = iter([([5], []), ([], []), ([7], []), ([], []), ([], [])])
        killed, t = [], [0.0]
        rec, rc = V.drain("/w", 1, [], scan=lambda *a: next(seq), kill=lambda q, s: killed.append(q),
                          clock=lambda: t[0], sleep=lambda d: t.__setitem__(0, t[0] + d))
        self.assertEqual((killed, rc), ([5, 7], 0))                         # 7 came after one empty scan
        seq2 = iter([([5], []), ([], [])])
        t = [0.0]
        clock = iter([0.0, 0.0, 31.0, 31.0, 31.0])
        rec, rc = V.drain("/w", 1, [], scan=lambda *a: next(seq2), kill=lambda q, s: None,
                          clock=lambda: next(clock), sleep=lambda d: None)
        self.assertEqual(rc, 1)                                             # the deadline came before a second empty

    def test_an_unreadable_state_is_not_a_zombie(self):
        child = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.addCleanup(lambda: (child.kill(), child.wait()))
        proc = Path(tempfile.mkdtemp(prefix="pg-proc-"))
        self.addCleanup(shutil.rmtree, proc, ignore_errors=True)
        (proc / "self").mkdir()
        (proc / str(child.pid)).mkdir()                                     # no stat: a read that failed
        (proc / "99999999").mkdir()                                         # gone
        own, foreign = V.survivor_scan("/nonexistent-w", child.pid, [], proc=str(proc))
        self.assertEqual((own, foreign), ([child.pid], []))


class Round7Drain(unittest.TestCase):
    """Round 6's confirm read (R2, the director's ruling): /proc/PID/stat holds the command name as raw bytes."""

    def test_a_name_that_is_not_utf8(self):
        child = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.addCleanup(lambda: (child.kill(), child.wait()))
        proc = Path(tempfile.mkdtemp(prefix="pg-proc-"))
        self.addCleanup(shutil.rmtree, proc, ignore_errors=True)
        (proc / "self").mkdir()
        (proc / str(child.pid)).mkdir()
        (proc / str(child.pid) / "stat").write_bytes(b"%d (\xff\xfe) x) S 1 %d %d 0" % (child.pid, child.pid, child.pid))
        own, foreign = V.survivor_scan("/nonexistent-w", child.pid, [], proc=str(proc))
        self.assertEqual((own, foreign), ([child.pid], []))



class Round8Compat(Trace):
    """B3 run 2's exe-check STOP (the director's rulings, 2026-11-26): the compat-lib shim setup_genie_v3.sh puts first on
    LD_LIBRARY_PATH, allowed only as pinned. exe-check accepts the shim directory only at its pinned real path with each
    pinned name resolving to its pinned target and bytes; trace-check accepts a library outside the roots only at a
    pinned real path whose bytes match; pin-hash hashes each pinned library at the start and the end; minerva's CVMFS
    revision is tracked as larsoft's is."""

    def setUp(self):
        super().setUp()
        self.ext = self.tmp / "ext"                       # the targets (minerva CVMFS and the conda env on Perlmutter)
        self.ext.mkdir()
        self.shim = self.tmp / "home/.genie_compatlibs"
        self.shim.mkdir(parents=True)
        for name, target, body in (("libssl.so.10", "libssl.so.1.0.1e", b"ssl"),
                                   ("libxxhash.so.0", "libxxhash.so.0.8.2", b"xxhash"),
                                   ("libpcre.so.0", "libpcre.so.0.0.1", b"pcre")):       # in the shim, not pinned
            (self.ext / target).write_bytes(body)
            (self.shim / name).symlink_to(self.ext / target)
        self.real = {n: os.path.realpath(self.shim / n) for n in ("libssl.so.10", "libxxhash.so.0", "libpcre.so.0")}
        self.compat = (os.path.realpath(self.shim), {"libssl.so.10": (self.real["libssl.so.10"], sha(b"ssl")),
                                                     "libxxhash.so.0": (self.real["libxxhash.so.0"], sha(b"xxhash"))})
        self.lib_pins = dict(self.compat[1].values())

    def codes(self, rec):
        return {p.split(":")[0] for p in rec["problems"]}

    def ld(self, compat="pinned"):
        return V.exe_problems([], {}, ld_library_path=f"{self.shim}:/usr/lib64",
                              compat=self.compat if compat == "pinned" else compat)

    def loads(self, *names):
        g = self.good_lines()
        for i, n in enumerate(names):
            g.insert(1 + i, f'100 openat(AT_FDCWD, "{self.shim}/{n}", O_RDONLY|O_CLOEXEC) = {20 + i}')
        return g

    def test_the_pinned_shim_passes(self):
        self.assertEqual(self.ld(), [])
        rec = self.check(self.loads("libssl.so.10", "libxxhash.so.0"), lib_pins=self.lib_pins)
        self.assertTrue(rec["pass"], rec["problems"])
        self.assertEqual({x["pinned_by"] for x in rec["gated"] if "genie_compatlibs" in x["path"]}, {"library pin"})

    def test_the_shim_unpinned_or_another_directory_stops(self):
        self.assertEqual([p.split(":")[0] for p in self.ld(compat=None)], ["ld-library-path"])
        other = (str(self.ext), self.compat[1])                              # pins for another directory
        self.assertEqual([p.split(":")[0] for p in self.ld(compat=other)], ["ld-library-path"])
        self.assertIn("so-outside-roots", self.codes(self.check(self.loads("libssl.so.10"))))   # no library pins

    def test_a_shim_entry_that_is_not_pinned_stops(self):                   # planted (1)
        codes = self.codes(self.check(self.loads("libssl.so.10", "libpcre.so.0"), lib_pins=self.lib_pins))
        self.assertIn("so-outside-roots", codes)
        self.assertIn("gated-mismatch", codes)

    def test_a_pinned_name_pointing_at_another_target_stops(self):          # planted (2)
        (self.shim / "libssl.so.10").unlink()
        (self.shim / "libssl.so.10").symlink_to(self.ext / "libpcre.so.0.0.1")
        self.assertEqual([p.split(":")[0] for p in self.ld()], ["compat-target"])
        self.assertIn("so-outside-roots", self.codes(self.check(self.loads("libssl.so.10"), lib_pins=self.lib_pins)))

    def test_a_pinned_target_with_other_bytes_stops(self):                  # planted (3)
        (self.ext / "libxxhash.so.0.8.2").write_bytes(b"other")
        self.assertEqual([p.split(":")[0] for p in self.ld()], ["compat-sha"])
        codes = self.codes(self.check(self.loads("libxxhash.so.0"), lib_pins=self.lib_pins))
        self.assertIn("so-pin-mismatch", codes)
        self.assertIn("so-outside-roots", codes)

    def test_a_minerva_revision_change_rehashes_its_libraries(self):        # planted (4)
        from contextlib import redirect_stdout
        repo = str(self.ext)                                                 # minerva's place in this test
        lab = {"revision": "1250", "root_hash": "l"}
        tc = self.tmp / "tc.json"
        tc.write_text(json.dumps({"libraries": [{"path": f"{self.shim}/libssl.so.10", "real": self.real["libssl.so.10"],
                                                 "sha256": sha(b"ssl")}]}))

        def compare(start, end, repos=(repo,)):
            files = []
            for w, r in (("start", start), ("end", end)):
                f = self.tmp / f"rev_{w}.json"
                f.write_text(json.dumps(dict(lab, repos=r)))
                files.append(str(f))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = V.main(["revision-compare", "--start", files[0], "--end", files[1], "--trace-check", str(tc)]
                            + sum((["--repo", x] for x in repos), []))
            return rc, json.loads(buf.getvalue().strip().splitlines()[-1])

        same = {repo: {"revision": "2719", "root_hash": "a"}}
        moved = {repo: {"revision": "2720", "root_hash": "b"}}
        self.assertEqual(compare(same, same)[0], 0)
        rc, rec = compare(same, moved)                                       # changed, and its library re-hashes
        self.assertEqual((rc, rec["repos"][repo]["changed"]), (0, True))
        (self.ext / "libssl.so.1.0.1e").write_bytes(b"changed")
        rc, rec = compare(same, moved)
        self.assertEqual(rc, 1)
        self.assertIn("revision-rehash", {p.split(":")[0] for p in rec["problems"]})
        rc, rec = compare(same, {})                                          # not recorded at the end
        self.assertEqual(rc, 1)
        self.assertIn("revision-repo-missing", {p.split(":")[0] for p in rec["problems"]})

    def test_the_conda_library_changed_between_start_and_end_stops(self):  # the director's planted test
        pins = {self.real["libxxhash.so.0"]: sha(b"xxhash")}
        self.assertTrue(V.pin_hash({}, str(self.tmp), pins)["pass"])          # the run's start
        (self.ext / "libxxhash.so.0.8.2").write_bytes(b"conda changed it")
        end = V.pin_hash({}, str(self.tmp), pins)                             # the run's end
        self.assertFalse(end["pass"])
        self.assertEqual([p.split(":")[0] for p in end["problems"]], ["pin-mismatch"])

    def test_compat_pins_are_read_strictly(self):
        good = {"dir": "/s", "libs": {"libssl.so.10": {"real": "/m/libssl.so.1.0.1e", "sha256": "a" * 64}}}
        f = self.tmp / "pins.json"
        f.write_text(json.dumps({"compat_libs": good}))
        self.assertEqual(V.compat_pins(str(f)), ("/s", {"libssl.so.10": ("/m/libssl.so.1.0.1e", "a" * 64)}))
        for bad in ({}, dict(good, dir="s"), dict(good, libs={}),
                    dict(good, libs={"a/b": good["libs"]["libssl.so.10"]}),
                    dict(good, libs={"libssl.so.10": {"real": "m", "sha256": "a" * 64}}),
                    dict(good, libs={"libssl.so.10": {"real": "/m", "sha256": "A" * 64}})):
            with self.subTest(bad):
                f.write_text(json.dumps({"compat_libs": bad}))
                with self.assertRaises(V.Fail):
                    V.compat_pins(str(f))

    def test_a_pinned_library_outside_any_gated_name(self):              # GENIE_COMPAT may name another directory
        other = self.tmp / "compat"
        other.mkdir()
        (other / "libssl.so.10").symlink_to(self.ext / "libssl.so.1.0.1e")
        g = self.good_lines()
        g.insert(1, f'100 openat(AT_FDCWD, "{other}/libssl.so.10", O_RDONLY|O_CLOEXEC) = 20')
        rec = self.check(g, lib_pins=self.lib_pins)
        self.assertTrue(rec["pass"], rec["problems"])                          # its real path and bytes, and nothing else
        self.assertIn("so-outside-roots", self.codes(self.check(g)))

    def pins_file(self):
        f = self.tmp / "pg_pins.json"
        f.write_text(json.dumps({"compat_libs": {"dir": self.compat[0], "libs": {
            n: {"real": r, "sha256": h} for n, (r, h) in self.compat[1].items()}},
            "interpreter_tools": {"/usr/bin/ls": "3" * 64}}))
        return str(f)

    def test_the_cli_passes_the_compat_pins(self):
        from contextlib import redirect_stdout
        from unittest import mock
        seen = {}

        def fake(*a, **kw):
            seen.update(kw)
            return {"pass": True, "problems": []}
        files = {}
        for k in ("record", "manifest", "private-members"):
            files[k] = self.tmp / f"{k}.json"
            files[k].write_text(json.dumps({"members": {}}))
        argv = ["trace-check", "--trace", str(self.tmp / "none.trace"), "--rc", "0", "--role", "gevgen", "--tune", "T",
                "--spline", "s", "--spline-sha256", "0" * 64, "--cwd", str(self.W), "--w-root", str(self.W),
                "--out", str(self.tmp / "tc.json"), "--compat-pins", self.pins_file()]
        for k, f in files.items():
            argv += ["--" + k, str(f)]
        with mock.patch.object(V, "trace_check", fake), redirect_stdout(io.StringIO()):
            V.main(argv)
        self.assertEqual(seen.get("lib_pins"), self.lib_pins)
        self.assertEqual(seen.get("interp_pins"), {"/usr/bin/ls": "3" * 64})      # round 9: the same file's family
        man = self.tmp / "man.json"
        man.write_text(json.dumps({"members": {}}))
        for pins, want in ((self.pins_file(), []), (None, ["ld-library-path"])):
            buf = io.StringIO()
            with redirect_stdout(buf):
                V.main(["exe-check", "--manifest", str(man), "--path", "/usr/bin/true", "--ld-library-path", str(self.shim)]
                       + (["--compat-pins", pins] if pins else []))
            probs = json.loads(buf.getvalue().strip().splitlines()[-1])["problems"]
            self.assertEqual([p.split(":")[0] for p in probs if p.startswith("ld-") or p.startswith("compat")], want)

    def test_the_revision_of_each_repository(self):
        from contextlib import redirect_stdout
        from unittest import mock
        vals = {("/a", "user.revision"): b"1250", ("/a", "user.root_hash"): b"l",
                ("/b", "user.revision"): b"2719", ("/b", "user.root_hash"): b"m"}
        buf = io.StringIO()
        with mock.patch.object(V.os, "getxattr", lambda p, k: vals[(p, k)], create=True), redirect_stdout(buf):
            rc = V.main(["revision", "--repo", "/a", "--repo", "/b"])
        rec = json.loads(buf.getvalue().strip().splitlines()[-1])
        self.assertEqual((rc, rec["revision"], rec["root_hash"]), (0, "1250", "l"))       # larsoft's, as before
        self.assertEqual(rec["repos"], {"/a": {"revision": "1250", "root_hash": "l"},
                                        "/b": {"revision": "2719", "root_hash": "m"}})

    def test_the_repository_pins_are_the_evidence(self):
        """pg_pins.json's compat_libs and minerva_repo equal B3's committed library evidence (install/b3-diag)."""
        pins = json.loads((Path(V.__file__).parent / "pg_pins.json").read_text())
        diag = Path(V.__file__).parents[2] / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/b3-diag"
        libs = (diag / "b3-libs.out").read_text()
        self.assertEqual(pins["compat_libs"]["dir"], "/global/u2/j/josephrb/.genie_compatlibs")
        self.assertEqual(sorted(pins["compat_libs"]["libs"]), ["libcrypto.so.10", "libssl.so.10", "libxxhash.so.0"])
        for name, v in pins["compat_libs"]["libs"].items():                   # each a needed name, at its measured target
            self.assertRegex(libs, rf"\('{re.escape(name)}', '[^']+', '/global/homes/j/josephrb/\.genie_compatlibs', "
                                   rf"'{re.escape(v['real'])}'\)")
            self.assertRegex(libs, rf"  {re.escape(name)} -> {re.escape(v['real'])} \d+ {v['sha256']}\n")
        xx = (diag / "b3-xxhash.out").read_text()
        self.assertIn("MATCH: soname libxxhash.so.0 = True; libCore's 3 undefined XXH symbols all defined = True", xx)
        m = pins["minerva_repo"]
        self.assertEqual(m["repo"], "/cvmfs/minerva.opensciencegrid.org")
        self.assertIn(f"/cvmfs/minerva.opensciencegrid.org user.revision {m['baseline_revision']}\n", xx)
        self.assertIn(f"/cvmfs/minerva.opensciencegrid.org user.root_hash {m['baseline_root_hash']}\n", xx)


class Round9(Round4):
    """B3 run 3's STOP at the graphs trace check (the director's rulings, 2026-11-27; RULINGS-A2.md round 9), all 365
    problems explained by five causes: (i) gspl2root's chdir to its own cwd made every later relative path unknown;
    (ii) ROOT 6.22's interpreter runs sh, ls, sed, g++, cc1plus, ldd and the two loaders as child processes; (iii)
    ldd's 32-bit loader probe exits 1; (iv) gcc and cling look at three system directories through '..'; (v) GENIE adds
    a tune's own directory to its list only when it exists. The fixtures are run 3's own lines (b3-run3-diag2.out)."""
    DIAG = REPO / "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/b3-diag"

    def setUp(self):
        super().setUp()
        from unittest import mock
        self.gcc = self.repo / "products/gcc/v9_3_0/Linux64bit+3.10-2.17"
        for rel in ("bin/g++", "libexec/gcc/x86_64-pc-linux-gnu/9.3.0/cc1plus"):
            (self.gcc / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.gcc / rel).write_text(rel)
        self.sysd = self.tmp / "sys/include/bits"                  # a stand-in for /usr/include/bits
        self.sysd.mkdir(parents=True)
        for name, value in (("GCC", str(self.gcc)), ("DOTDOT_SYSTEM_DIRS", ("/", str(self.sysd)))):
            p = mock.patch.object(V, name, value, create=True)    # create: the red check runs this on HEAD's module
            p.start()
            self.addCleanup(p.stop)
        real = os.path.realpath
        p = mock.patch("os.path.realpath", lambda q, *a, **k: "/usr/bin/bash" if q == "/bin/sh" else real(q, *a, **k))
        p.start()
        self.addCleanup(p.stop)
        self.exe = str(self.genie / self.P / "bin/gspl2root")
        self.fake = {"/usr/bin/bash": "b" * 64, "/usr/bin/ls": "c" * 64, "/usr/bin/sed": "d" * 64,
                     "/usr/bin/ldd": "e" * 64, "/lib/ld-linux.so.2": "1" * 64, "/lib64/ld-linux-x86-64.so.2": "2" * 64,
                     str(self.gcc / "bin/g++"): "4" * 64,
                     str(self.gcc / "libexec/gcc/x86_64-pc-linux-gnu/9.3.0/cc1plus"): "5" * 64}
        self.pins = dict(self.fake)

    def sha(self, p):
        return self.fake.get(p) or V.sha_path(p)

    def codes(self, rec):
        return {p.split(":")[0] for p in rec["problems"]}

    @staticmethod
    def q(s, cut=False):
        return '"' + s.replace("\\", "\\\\") + '"' + ("..." if cut else "")

    def ex(self, pid, path, *argv):
        """An execve line; each argv item is a string, or (string, True) for one strace cut at 32 characters."""
        items = [self.q(*a) if isinstance(a, tuple) else self.q(a) for a in argv]
        return f'{pid} execve({self.q(path)}, [{", ".join(items)}], 0x1 /* 9 vars */) = 0'

    def family(self):
        """Run 3's interpreter execs (b3-run3-diag2.out section 2), on this fixture's program and gcc: {pid: lines}."""
        e32, g32 = (self.exe[:32], True), (str(self.gcc)[:32], True)
        cc1 = f"{self.gcc}/bin/../libexec/gcc/x86_64-pc-linux-gnu/9.3.0/cc1plus"
        return {
            301: [self.ex(301, "/bin/sh", "sh", "-c", "--", ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", True))],
            302: [self.ex(302, "/usr/bin/ls", "ls")],
            303: [self.ex(303, "/bin/sh", "sh", "-c", "--", ("LC_ALL=C g++  -O3  -xc++ -E -v /", True))],
            304: [self.ex(304, f"{self.gcc}/bin/g++", "g++", "-O3", "-xc++", "-E", "-v", "/dev/null")],
            305: [self.ex(305, "/usr/bin/sed", "sed", "-n", "-e", "/^.include/,${", "-e", "/^ \\/.*++/p", "-e", "}")],
            306: [self.ex(306, cc1, g32, "-E", "-quiet", "-v", "-iprefix", g32, "-D_GNU_SOURCE", "/dev/null",
                         "-mtune=generic", "-march=x86-64")],
            307: [self.ex(307, "/bin/sh", "sh", "-c", "--", (("ldd '" + self.exe)[:32], True)),
                  self.ex(307, "/usr/bin/ldd", "ldd", e32)],
            308: [self.ex(308, "/lib/ld-linux.so.2", "/lib/ld-linux.so.2", "--verify", e32)],
            309: [self.ex(309, "/lib64/ld-linux-x86-64.so.2", "/lib64/ld-linux-x86-64.so.2", "--verify", e32)],
            310: [self.ex(310, "/lib64/ld-linux-x86-64.so.2", "/lib64/ld-linux-x86-64.so.2", e32)]}

    def graphs(self, fam=None, exits=None, first=None):
        """A passing graphs trace (gspl2root reading its tune's files), with the family's processes before its exit."""
        g = self.good_lines()
        g[0] = first or f'100 execve("{self.exe}", ["gspl2root", "-f", "x"], 0x1 /* 3 vars */) = 0'
        fam = self.family() if fam is None else fam
        exits = {308: 1, **(exits or {})}
        mid = [ln for pid in sorted(fam) for ln in fam[pid]] + [
            f"{pid} +++ exited with {exits.get(pid, 0)} +++" for pid in sorted(fam)]
        return g[:-2] + mid + g[-2:]

    def chk(self, lines, role="graphs", pins="default", **kw):
        import inspect
        if "interp_pins" in inspect.signature(V.trace_check).parameters:      # absent on HEAD's (the red check)
            kw["interp_pins"] = self.pins if pins == "default" else pins
        return V.trace_check("\n".join(lines) + "\n", 0, role, "G21_11a_00_000", str(self.spline), sha(b"spline"),
                             str(self.W), self.record, self.manifest, self.private, str(self.W),
                             {str(self.spline): sha(b"spline")}, genie_root=str(self.genie), repo=str(self.repo),
                             private_root=str(self.priv), gxmlpath=self.xdata, xsec_data=self.xdata, sha=self.sha,
                             **kw)

    # (ii) and (iii): the interpreter family ------------------------------------------------------------------------

    def test_the_family_as_run_3_ran_it_passes(self):
        rec = self.chk(self.graphs())
        self.assertTrue(rec["pass"], rec["problems"])
        bound = [x["bound_by"] for x in rec["execs"]]
        self.assertEqual(bound, ["genie manifest"] + ["interpreter pin"] * 11, rec["execs"])
        for role in ("gevgen", "coverage", "gntpc"):                    # the other ROOT programs' roles
            with self.subTest(role):
                self.assertNotIn("interp-role", self.codes(self.chk(self.graphs(), role=role)))

    def test_without_the_pins_or_with_other_bytes_it_stops(self):
        rec = self.chk(self.graphs(), pins={})
        self.assertEqual(sum(p.startswith("exec-unbound:") for p in rec["problems"]), 11, rec["problems"])
        self.assertIn("child-exit", self.codes(rec))                    # an unbound loader's exit 1 is not excused
        pins = dict(self.pins, **{"/usr/bin/ls": "9" * 64})
        rec = self.chk(self.graphs(), pins=pins)
        self.assertEqual([p for p in rec["problems"] if p.startswith("exec-unbound")],
                         ["exec-unbound: /usr/bin/ls -> /usr/bin/ls"])

    def test_each_command_line_is_exact(self):
        e32, g32 = (self.exe[:32], True), (str(self.gcc)[:32], True)
        cc1 = f"{self.gcc}/bin/../libexec/gcc/x86_64-pc-linux-gnu/9.3.0/cc1plus"
        sh = lambda *a: [self.ex(301, "/bin/sh", *a)]
        c32 = lambda s: (s[:32], True)                  # strace's cut: each shape below fails for its own reason
        cases = {
            "ls with an argument": (302, [self.ex(302, "/usr/bin/ls", "ls", "-la")]),
            "sh -c, a short command": (301, sh("sh", "-c", "--", "ls")),
            "sh -c, another long one": (301, sh("sh", "-c", "--", c32("rm -rf /pscratch/sd/j/josephrb/covfix-pg"))),
            "sh as bash": (301, sh("bash", "-c", "--", ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", True))),
            "bash by its own path": (301, [self.ex(301, "/usr/bin/bash", "sh", "-c", "--",
                                                   ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", True))]),
            "an uncut 32-character command": (301, sh("sh", "-c", "--", "LD_DEBUG=libs LD_PRELOAD=DOESNOT")),
            "sh with a fifth argument": (301, sh("sh", "-c", "--", ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", True), "x")),
            "a cut that is not 32": (301, sh("sh", "-c", "--", ("LD_DEBUG=libs LD_PRELOAD=DOESNO", True))),
            "sed, another script": (305, [self.ex(305, "/usr/bin/sed", "sed", "-n", "-e", "p")]),
            "g++ with an output": (304, [self.ex(304, f"{self.gcc}/bin/g++", "g++", "-O3", "-xc++", "-E", "-v",
                                                 "/dev/null", "-o", "x")]),
            "cc1plus with an output": (306, [self.ex(306, cc1, g32, "-E", "-quiet", "-v", "/dev/null", "-o", "x")]),
            "cc1plus without /dev/null": (306, [self.ex(306, cc1, g32, "-E", "-quiet", "-v", "x.cc")]),
            "cc1plus, -iprefix elsewhere": (306, [self.ex(306, cc1, g32, "-E", "-quiet", "-v", "-iprefix",
                                                          c32("/home/someone/elsewhere/gcc/v9_3_0/x"), "/dev/null")]),
            "cc1plus, a cut source": (306, [self.ex(306, cc1, g32, "-E", "-quiet", "-v", g32, "/dev/null")]),
            "cc1plus, not -E": (306, [self.ex(306, cc1, g32, "-quiet", "-v", "-E", "/dev/null")]),
            "ldd on another program": (307, [self.ex(307, "/usr/bin/ldd", "ldd", "/usr/bin/true")]),
            "ldd, a cut elsewhere": (307, [self.ex(307, "/usr/bin/ldd", "ldd",
                                                   c32("/home/someone/elsewhere/bin/gspl2root"))]),
            "ldd, a cut short of 32": (307, [self.ex(307, "/usr/bin/ldd", "ldd", (self.exe[:20], True))]),
            "the 32-bit loader without --verify": (308, [self.ex(308, "/lib/ld-linux.so.2", "/lib/ld-linux.so.2", e32)]),
            "the 32-bit loader, another option": (308, [self.ex(308, "/lib/ld-linux.so.2", "/lib/ld-linux.so.2",
                                                                "--list", e32)]),
            "the loader with an extra argument": (310, [self.ex(310, "/lib64/ld-linux-x86-64.so.2",
                                                                "/lib64/ld-linux-x86-64.so.2", "--list", e32)]),
            "an elided argv": (302, ['302 execve("/usr/bin/ls", ["ls", ...], 0x1 /* 9 vars */) = 0'])}
        for name, (pid, lines) in cases.items():
            with self.subTest(name):
                fam = self.family()
                fam[pid] = lines
                self.assertIn("interp-shape", self.codes(self.chk(self.graphs(fam))))

    def test_only_a_child_and_only_in_a_root_role(self):
        first = self.ex(100, "/bin/sh", "sh", "-c", "--", ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", True))
        self.assertIn("interp-initial", self.codes(self.chk(self.graphs(first=first))))
        self.assertIn("interp-role", self.codes(self.chk(self.graphs(), role="reduce")))

    def test_only_the_32_bit_verify_probe_may_exit_1(self):
        self.assertTrue(self.chk(self.graphs())["pass"])
        for name, exits in (("the probe exits 2", {308: 2}), ("the 64-bit probe exits 1", {309: 1}),
                            ("ls exits 1", {302: 1})):
            with self.subTest(name):
                self.assertIn("child-exit", self.codes(self.chk(self.graphs(exits=exits))))

    # (i): the no-op chdir ------------------------------------------------------------------------------------------

    def test_a_chdir_to_the_cwd_changes_nothing(self):
        rel = '100 stat("GENIE/Tools/Flux", 0x7ffd) = -1 ENOENT (No such file or directory)'
        other = self.tmp / "other"
        other.mkdir()

        def with_chdir(*lines):
            g = self.graphs()
            return g[:-2] + list(lines) + [rel] + g[-2:]
        self.assertTrue(self.chk(with_chdir(f'100 chdir("{self.W}") = 0'))["pass"])
        for name, lines in (("elsewhere", [f'100 chdir("{other}") = 0']),
                            ("relative", ['100 chdir(".") = 0']),
                            ("through ..", [f'100 chdir("{self.W}/../{self.W.name}") = 0']),
                            ("back to the cwd after leaving it",
                             [f'100 chdir("{other}") = 0', f'100 chdir("{self.W}") = 0'])):
            with self.subTest(name):
                self.assertIn("cwd-unknown", self.codes(self.chk(with_chdir(*lines))))
        failed = f'100 chdir("{other}") = -1 ENOENT (No such file or directory)'
        self.assertTrue(self.chk(with_chdir(failed))["pass"])

    # (iv): '..' into a system directory ----------------------------------------------------------------------------

    def test_dotdot_into_a_system_directory_only_to_look(self):
        raw = f"{self.sysd}/x/.."
        (self.sysd / "x").mkdir()
        (self.sysd / "f.h").write_text("h")
        other = self.tmp / "sys/include/other"
        other.mkdir()

        def plus(line):
            g = self.graphs()
            return g[:-2] + [line] + g[-2:]
        for name, line in (("stat", f'100 stat("{raw}", {{st_mode=S_IFDIR|0755}}) = 0'),
                           ("access", f'100 access("{raw}", R_OK) = 0'),
                           ("the root", '100 stat("/..", {st_mode=S_IFDIR|0755}) = 0'),
                           ("a directory open", f'100 openat(AT_FDCWD, "{raw}", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 9')):
            with self.subTest(name):
                rec = self.chk(plus(line))
                self.assertTrue(rec["pass"], rec["problems"])
                self.assertIn("system directory", [x.get("allowed") for x in rec["dotdot"]])
        for name, line in (("an open without O_DIRECTORY", f'100 openat(AT_FDCWD, "{raw}", O_RDONLY) = 9'),
                           ("a directory open that creates", f'100 openat(AT_FDCWD, "{raw}", O_RDONLY|O_DIRECTORY|O_CREAT, 0755) = 9'),
                           ("another directory", f'100 stat("{other}/../other", {{st_mode=S_IFDIR|0755}}) = 0'),
                           ("a file in it", f'100 openat(AT_FDCWD, "{self.sysd}/x/../f.h", O_RDONLY) = 9'),
                           ("a file's metadata in it", f'100 stat("{self.sysd}/x/../f.h", {{st_mode=S_IFREG|0644}}) = 0')):
            with self.subTest(name):
                self.assertIn("dotdot-outside-roots", self.codes(self.chk(plus(line))))

    # (v): GENIE's list without the tune's own directory ----------------------------------------------------------

    def drop_own_dir(self):
        del self.manifest[f"genie/v3_04_00/{self.C}/G21_11a/G21_11a_00_000"]
        self.own_dir = False

    def test_genies_list_has_the_tune_directory_only_where_it_exists(self):
        self.assertTrue(self.chk(self.graphs())["pass"])               # present: GENIE walks it
        self.drop_own_dir()
        rec = self.chk(self.graphs())                                   # absent, and the walks skip it
        self.assertTrue(rec["pass"], rec["problems"])
        self.own_dir = True                                             # absent, yet a walk probes it: off the list
        self.assertIn("search-path", self.codes(self.chk(self.graphs())))
        self.own_dir = False
        self.manifest[f"genie/v3_04_00/{self.C}/G21_11a/G21_11a_00_000"] = {"type": "dir"}   # present, yet skipped
        self.assertIn("search-probes", self.codes(self.chk(self.graphs())))

    def real_walks(self):
        """Run 3's three walks (b3-run3-diag2.out section 3), moved onto this fixture: {basename: [lines]}."""
        text = (self.DIAG / "b3-run3-diag2.out").read_text()
        sec = text.split("== 3. three config files")[1].split("== 4.")[0]
        sub = (("/pscratch/sd/j/josephrb/covfix-pg/products/genie_xsec/v3_04_00/NULL/G2111a00000-k250-e1000/data",
                self.xdata), ("/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00", str(self.genie)),
               ("1487263 ", "100 "))
        out, cur = {}, None
        for ln in sec.splitlines():
            if ln.startswith("-- "):
                cur = out.setdefault(ln[3:].strip(), [])
            elif ln.strip() and cur is not None:
                x = ln.strip()
                for a, b in sub:
                    x = x.replace(a, b)
                cur.append(x)
        return out

    def test_the_model_is_run_3s_three_walks(self):
        self.drop_own_dir()
        walks = self.real_walks()
        self.assertEqual(sorted(walks), ["AGKY2019.xml", "ModelConfiguration.xml", "master_config.xml"])
        cfg = f"{self.genie}/{self.C}"
        for b, d in (("master_config.xml", cfg), ("ModelConfiguration.xml", f"{cfg}/G21_11a"), ("AGKY2019.xml", cfg)):
            with self.subTest(b):
                model = [ln for ln in self.xml(f"{d}/{b}") if " access(" in ln]
                real = [ln for ln in walks[b] if " access(" in ln]
                self.assertEqual([re.sub(r" = .*", "", x) for x in real], [re.sub(r" = .*", "", x) for x in model])
                self.assertEqual([x.endswith("= 0") for x in real], [x.endswith("= 0") for x in model])
        agky = f"{self.C}/AGKY2019.xml"                                # a real walk inside a full check
        (self.genie / agky).write_text(agky)
        self.manifest["genie/v3_04_00/" + agky] = {"type": "file", "sha256": sha(agky.encode())}
        g = self.graphs()
        rec = self.chk(g[:-2] + [ln.replace(" = 4", " = 11") for ln in walks["AGKY2019.xml"]] + g[-2:])
        self.assertTrue(rec["pass"], rec["problems"])

    # the parsing and the pins --------------------------------------------------------------------------------------

    def test_exec_argv(self):
        self.assertEqual(V.exec_argv('"/bin/sh", ["sh", "-c", "abc"..., "a\\\\b"], 0x1 /* 2 vars */) = 0'),
                         [("sh", False), ("-c", False), ("abc", True), ("a\\b", False)])
        self.assertEqual(V.exec_argv('"/x", [], 0x1 /* 0 vars */) = 0'), [])
        for bad in ('"/x", ["a", ...], 0x1 /* 1 vars */) = 0', '"/x", 0x1, 0x2) = 0', '"/x", ["a"'):
            with self.subTest(bad):
                self.assertIsNone(V.exec_argv(bad))

    def test_interpreter_pins_are_read_strictly(self):
        f = self.tmp / "pins.json"
        for name, d in (("missing", {}), ("empty", {"interpreter_tools": {}}),
                        ("a list", {"interpreter_tools": ["/usr/bin/ls"]}),
                        ("relative", {"interpreter_tools": {"usr/bin/ls": "a" * 64}}),
                        ("a short sha", {"interpreter_tools": {"/usr/bin/ls": "a" * 63}}),
                        ("an upper-case sha", {"interpreter_tools": {"/usr/bin/ls": "A" * 64}})):
            with self.subTest(name):
                f.write_text(json.dumps(d))
                with self.assertRaises(V.Fail):
                    V.interp_pins(str(f))
        f.write_text(json.dumps({"interpreter_tools": {"/usr/bin//ls": "a" * 64}}))
        self.assertEqual(V.interp_pins(str(f)), {"/usr/bin/ls": "a" * 64})

    def test_the_family_pins_are_the_evidence(self):
        out = (self.DIAG / "b3-interp-pins.out").read_text()
        rows = json.loads(next(ln for ln in out.splitlines() if ln.startswith("PINS "))[5:])
        want = {v["real"]: v["sha256"] for v in rows.values()}
        pins = json.loads((GENIE / "pg_pins.json").read_text())["interpreter_tools"]
        self.assertEqual(pins, want)
        self.assertEqual(len(pins), 8)
        self.assertIn("/cvmfs/larsoft.opensciencegrid.org revision 1250 root_hash "
                      "62baddee99a7b0a527fe795b86ee23f69ffbd11b\n", out)
        tools = {os.path.basename(k) for k in pins}
        for t in tools:                                                 # each pinned tool has a shape
            with self.subTest(t):
                self.assertIn(f'tool == "{t}"', (GENIE / "pg_verify.py").read_text())


# ------------------------------------------------------------------------------------- round 16: the reads-check

FLUXU = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"
PHIT16 = "/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix"
ROWS16 = [("/usr", "tree", "read"), ("/proc", "tree", "read"), ("/dev", "tree", "read"),
          ("/env", "tree", "read"),                                                   # a stand-in conda env
          (PHIT16, "exact", "stat"), (PHIT16 + "/phi_t.npz", "exact", "read"),
          (PHIT16 + "/phi_t.json", "exact", "read"),
          ("/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux", "exact", "named")]
HDR16 = "path\tscope\tmode\tby\tnote\n"


def t16(*lines, exit0=True):
    body = ['100 execve("/env/bin/python3", ["python3", "-B", "g.py", "make-flux"], 0x1 /* 9 vars */) = 0'] + list(lines)
    return "\n".join(body + (["100 +++ exited with 0 +++"] if exit0 else [])) + "\n"


def real16(p):                     # no link anywhere: a path resolves to itself
    return os.path.normpath(p)


class Round16Reads(Tmp):
    """Round 16 (RULINGS-A2.md, the FLUXU incident): pg_verify.py reads-check holds every path a traced make-flux
    opens or looks at against the committed read list or the run's own directory."""

    def check(self, text, rows=ROWS16, cwd="/w", real=real16):
        return V.reads_check(text, 0, cwd, "/w", rows, real=real)

    def test_a_clean_make_flux_passes(self):
        r = self.check(t16('100 openat(AT_FDCWD, "/env/lib/libpython3.11.so", O_RDONLY|O_CLOEXEC) = 3',
                           '100 newfstatat(AT_FDCWD, "/pscratch/sd/j/josephrb", {st_mode=S_IFDIR|0755}, 0) = 0',
                           f'100 stat("{PHIT16}", {{st_mode=S_IFDIR|0755}}) = 0',
                           f'100 openat(AT_FDCWD, "{PHIT16}/phi_t.npz", O_RDONLY|O_CLOEXEC) = 3',
                           f'100 openat(AT_FDCWD, "{PHIT16}/phi_t.json", O_RDONLY|O_CLOEXEC) = 3',
                           '100 openat(AT_FDCWD, "flux_phi_t_0_100.root", O_RDWR|O_CREAT|O_TRUNC, 0644) = 4',
                           '100 openat(AT_FDCWD, "/w/flux_phi_t_0_100.json", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 5',
                           '100 openat(AT_FDCWD, "/dev/null", O_RDWR) = 6',
                           '100 openat(AT_FDCWD, "/proc/self/fd/7", O_RDONLY) = 7',
                           '100 stat("/home/nobody/.rootrc", 0x7ff) = -1 ENOENT (No such file or directory)'))
        self.assertTrue(r["pass"], r)
        self.assertEqual((r["n_unlisted"], r["failed_outside"], r["failed_outside_sample"]),
                         (0, 1, ["/home/nobody/.rootrc"]))       # a failed probe touched nothing: counted, not a STOP

    def test_fluxu_is_a_stop_however_it_is_touched(self):
        for line, kind in (('100 openat(AT_FDCWD, "%s", O_RDONLY) = 3' % FLUXU, "read"),
                           ('100 open("%s", O_RDONLY) = 3' % FLUXU, "read"),
                           ('100 stat("%s", {st_mode=S_IFREG|0644}) = 0' % FLUXU, "stat"),
                           ('100 openat(AT_FDCWD, "%s", O_RDONLY|O_PATH) = 3' % FLUXU, "stat"),
                           ('100 openat(AT_FDCWD, "%s", O_RDONLY|O_DIRECTORY) = 3' % os.path.dirname(FLUXU), "read"),
                           ('100 stat("%s", {st_mode=S_IFDIR|0755}) = 0' % os.path.dirname(FLUXU), "stat")):
            with self.subTest(line):
                r = self.check(t16(line))
                self.assertFalse(r["pass"])
                self.assertIn(f"unlisted: {kind} {FLUXU if 'MEFHC' in line else os.path.dirname(FLUXU)}", r["problems"])

    def test_modes_and_scopes(self):
        al = lambda p, k: V.reads_allowed(ROWS16, p, k)          # noqa: E731
        self.assertTrue(al("/usr/lib/x.so", "read") and al("/usr", "read"))        # a tree: itself and below
        self.assertTrue(al(PHIT16 + "/phi_t.npz", "read"))
        self.assertFalse(al(PHIT16 + "/other.npz", "read") or al(PHIT16 + "/other.npz", "stat"))   # exact: itself only
        self.assertTrue(al(PHIT16, "stat"))
        self.assertFalse(al(PHIT16, "read"))                     # a stat row is never opened
        self.assertTrue(al("/", "stat") and al("/pscratch/sd/j", "stat"))          # a directory above a row: looked at
        self.assertFalse(al("/pscratch/sd/j", "read"))            # ... but never read
        self.assertFalse(al("/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux", "stat"))   # named
        self.assertFalse(al("/pscratch/sd/j/josephrb/MINERvA-OmniFold", "stat"))   # above only a named row
        self.assertFalse(al("/usrx", "read") or al("/us", "read"))                 # no prefix match
        r = self.check(t16(f'100 execve("{PHIT16}", ["x"], 0x1 /* 9 vars */) = 0'))
        self.assertIn(f"unlisted: read {PHIT16}", r["problems"])  # an exec reads its file: a stat row never allows it

    def test_writes_stay_in_w(self):
        for line in ('100 openat(AT_FDCWD, "/env/x", O_WRONLY|O_CREAT|O_TRUNC, 0644) = 3',
                     '100 openat(AT_FDCWD, "/usr/tmp.root", O_RDWR|O_CREAT, 0644) = 3',
                     '100 unlink("/env/y") = 0', '100 mkdir("/env/d", 0755) = 0', '100 rename("/w/a", "/env/a") = 0',
                     '100 truncate("/usr/z", 0) = 0'):
            with self.subTest(line):
                r = self.check(t16(line))
                self.assertFalse(r["pass"])
                self.assertTrue(any(x.startswith("unlisted: write /") for x in r["problems"]), r["problems"])
        self.assertTrue(self.check(t16('100 openat(AT_FDCWD, "/w/out.root", O_WRONLY|O_CREAT|O_TRUNC, 0644) = 3'))["pass"])

    def test_names_are_resolved_or_stop(self):
        self.assertTrue(self.check(t16('100 openat(AT_FDCWD, "tmp/a", O_RDONLY) = 3'))["pass"])   # relative: under cwd W
        r = self.check(t16('100 openat(AT_FDCWD, "a", O_RDONLY) = 3'), cwd="/usr/share")
        self.assertTrue(r["pass"], r)
        r = self.check(t16('100 chdir("/usr") = 0', '100 openat(AT_FDCWD, "a", O_RDONLY) = 3'))
        self.assertIn("unresolved: openat of 'a'", r["problems"])        # after a chdir the cwd is unknown
        r = self.check(t16('100 openat(3, "a", O_RDONLY) = 4'))
        self.assertIn("unresolved: openat of 'a'", r["problems"])        # relative to a descriptor
        r = self.check(t16('100 fchdir(3) = 0', '100 openat(AT_FDCWD, "a", O_RDONLY) = 3'))
        self.assertIn("fchdir: a traced process changed its directory by descriptor", r["problems"])
        r = self.check(t16('100 openat(AT_FDCWD, "/usr/../pscratch/x", O_RDONLY) = 3'))
        self.assertFalse(r["pass"])                                          # '..' climbs out of a row

    def test_a_link_out_of_a_row_is_followed(self):
        d = self.tmp
        (d / "env").mkdir()
        (d / "secret").write_text("x")
        os.symlink(d / "secret", d / "env" / "link")
        rows = [(str(d / "env"), "tree", "read")]
        r = V.reads_check(t16(f'100 openat(AT_FDCWD, "{d}/env/link", O_RDONLY) = 3').replace("/env/bin/python3",
                                                                                           f"{d}/env/python3"),
                          0, str(d / "w"), str(d / "w"), rows)
        self.assertIn(f"unlisted: read {d}/secret", r["problems"])
        self.assertNotIn(f"unlisted: read {d}/env/link", r["problems"])  # the name as given is listed
        r = V.reads_check(t16(f'100 openat(AT_FDCWD, "{d}/env/gone", O_RDONLY) = 3').replace("/env/bin/python3",
                                                                                           f"{d}/env/python3"),
                          0, str(d / "w"), str(d / "w"), rows)
        self.assertTrue(r["pass"], r)                                     # a file since removed: its directory resolves
        r = self.check(t16('100 openat(AT_FDCWD, "/env/x", O_RDONLY) = 3'), real=lambda p: None)
        self.assertIn("resolve-failed: openat of /env/x", r["problems"])
        r = self.check(t16('100 openat(AT_FDCWD, "/proc/self/fd/3", O_RDONLY) = 3'),
                       real=lambda p: "/secret" if p.startswith("/proc/") else os.path.normpath(p))
        self.assertTrue(r["pass"], r)                  # /proc, /dev, /sys: held as named, never resolved by the checker

    def test_the_trace_itself(self):
        r = self.check(t16(exit0=False))
        self.assertIn("no-terminal: processes ['100'] have no exit record", r["problems"])
        r = self.check(t16().replace("/env/bin/python3", "/usr/bin/true").replace('"python3"', '"true"'))
        self.assertTrue(any(x.startswith("reads-program:") for x in r["problems"]))
        self.assertFalse(self.check("")["pass"])
        self.assertFalse(V.reads_check(t16(), 1, "/w", "/w", ROWS16, real=real16)["pass"])      # strace's rc
        r = V.reads_check(t16(), 0, "/w", "/w", None)
        self.assertEqual((r["pass"], r["problems"]), (False, ["internal-error: TypeError"]))

    def test_the_list_is_read_strictly(self):
        good = HDR16 + "/usr\ttree\tread\tpg_verify.py:106\tsystem\n"
        self.assertEqual(V.load_reads("# a comment\n" + good), [("/usr", "tree", "read")])
        for bad in ("", "path\tscope\tmode\tby\n/usr\ttree\tread\tx\tn\n", HDR16 + "usr\ttree\tread\tx\tn\n",
                    HDR16 + "/usr/\ttree\tread\tx\tn\n", HDR16 + "/usr/../etc\ttree\tread\tx\tn\n",
                    HDR16 + "//usr\ttree\tread\tx\tn\n", HDR16 + "/usr\tall\tread\tx\tn\n",
                    HDR16 + "/usr\ttree\twrite\tx\tn\n", HDR16 + "/usr\ttree\tread\t\tn\n",
                    HDR16 + "/usr\ttree\tread\tx\n", HDR16 + "/usr\ttree\tread\tx\tn\n/usr\texact\tstat\ty\tn\n",
                    HDR16 + " /usr\ttree\tread\tx\tn\n"):
            with self.subTest(bad):
                with self.assertRaises(V.Fail):
                    V.load_reads(bad)

    def test_the_command(self):
        d = self.tmp
        (d / "reads.tsv").write_text(HDR16 + "/usr\ttree\tread\tx\tn\n/env\ttree\tread\tx\tn\n")
        (d / "t.trace").write_text(t16('100 openat(AT_FDCWD, "/usr/lib/a.so", O_RDONLY) = 3'))
        argv = ["reads-check", "--trace", str(d / "t.trace"), "--rc", "0", "--reads", str(d / "reads.tsv"),
                "--w-root", str(d), "--cwd", str(d), "--out", str(d / "out.json")]
        out = io.StringIO()
        with unittest.mock.patch("sys.stdout", out), unittest.mock.patch.object(V, "_reads_real", real16), \
                unittest.mock.patch.object(V.reads_check, "__defaults__", ("python3", real16, None)):
            self.assertEqual(V.main(argv), 0)
        rec = json.loads((d / "out.json").read_text())
        self.assertTrue(rec["pass"])
        self.assertEqual(rec["reads_sha256"], sha((d / "reads.tsv").read_bytes()))
        with unittest.mock.patch("sys.stdout", io.StringIO()), unittest.mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(V.main(argv), 2)                            # never overwrites its record
        (d / "out.json").unlink()
        (d / "t.trace").write_text(t16('100 openat(AT_FDCWD, "%s", O_RDONLY) = 3' % FLUXU))
        with unittest.mock.patch("sys.stdout", io.StringIO()), \
                unittest.mock.patch.object(V.reads_check, "__defaults__", ("python3", real16, None)):
            self.assertEqual(V.main(argv), 1)
        self.assertIn(f"unlisted: read {FLUXU}", json.loads((d / "out.json").read_text())["problems"])
        (d / "out.json").unlink()
        (d / "reads.tsv").write_text("not a list\n")
        with unittest.mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(V.main(argv), 1)                            # an unreadable list fails closed
        self.assertEqual(json.loads((d / "out.json").read_text())["problems"], ["internal-error: Fail"])

    def test_the_flux_mode_refuses_and_runs(self):
        d = self.tmp
        (d / "bin").mkdir()
        (d / "bin" / "python3").write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$PG_ARGV_LOG"\n: > "$7"\n')
        (d / "bin" / "python3").chmod(0o755)
        env = {"PATH": f"{d}/bin:/usr/bin:/bin", "PG_ARGV_LOG": str(d / "argv"), "HOME": str(d)}

        def run(*args, **extra):
            return subprocess.run(["bash", str(GENIE / "run_gevgen_v3.sh"), "flux", *args], env=dict(env, **extra),
                                  capture_output=True, text=True)
        out = d / "w" / "flux.root"
        out.parent.mkdir()
        w = str(out.parent)
        for args, msg in (((("phit", str(out), w), "refusing: the phi_t directory is not absolute")),
                          ((str(d), "w/flux.root", w), "refusing: the flux file is not absolute"),
                          ((str(d), str(out), "w"), "refusing: the run directory is not absolute"),
                          ((str(d), str(out)), "refusing: the run directory is not absolute")):
            p = run(*args)
            self.assertEqual((p.returncode, p.stderr.strip()), (2, msg))
        p = run(str(d), str(out), w, PG_TRACE_DIR=str(d))                   # the mode asks pg_trace for its prefix
        self.assertEqual((p.returncode, p.stderr.strip()), (2, "refusing: PG_STRACE_FD is not a descriptor above 2"))
        self.assertFalse((d / "argv").exists())
        p = run(str(d), str(out), w)                                    # untraced only with neither input given
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((d / "argv").read_text().split("\n")[:-1],
                         ["-B", str(GENIE / "gen5d_v3.py"), "make-flux", "--phi-t-dir", str(d), "--out", str(out),
                          "--w-root", w])
        p = run(str(d), str(out), w)
        self.assertEqual((p.returncode, p.stderr.strip()), (2, f"refusing to overwrite {out}"))

    def test_the_wrapper_traces_make_flux_with_the_pinned_set(self):
        text = (GENIE / "run_gevgen_v3.sh").read_text()
        mode = text[text.index("  flux)   #"):text.index("  *) echo \"unknown mode")]
        self.assertIn('    pg_trace makeflux\n    "${PG_TRACE[@]}" python3 -B "$HERE/gen5d_v3.py" make-flux --phi-t-dir '
                      '"$PHIT" --out "$OUT" --w-root "$WROOT"\n', mode)
        self.assertNotIn("--hfluxcv", mode)
        self.assertIn(V.TRACE_SET, text)                                  # the one trace set, as for every role


def git_show(spec):
    return subprocess.run(["git", "-C", os.environ.get("PG_GIT_ROOT") or str(REPO), "show", spec],
                          capture_output=True, text=True, check=True).stdout


RD11 = "/pscratch/sd/j/josephrb/covfix-pg/replay-20261203T152028Z"     # B3 run 11's replay dir
G11 = RD11 + "/deploy/3d-unfolding/genie"
PY11 = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
RUN11_READS = "docs/orchestration/state/2d-closeout/covfix-20261122/pg/install/b3-diag/b3-run11-reads.out"
LIST = "docs/orchestration/state/2d-closeout/covfix-20261122/pg/record/REPLAY-READS.tsv"


def st11(p):
    return f'1243430 newfstatat(AT_FDCWD, "{p}", {{st_mode=S_IFDIR|0755, ...}}, 0) = 0'


def run11_trace(probe=None, exit_code=1):
    """A trace with the calls behind B3 run 11's 13 problems (b3-run11-reads.out, bf95ada3): make-flux's reads of its
    own deploy, the stats above it, the /global/u1 link chain, and ldd's 32-bit --verify probe exiting 1. Round 18: the
    probe's argv[0] is its full path, as B3 run 12's trace shows (b3-run12-argv0.out); run 11's fetches printed only
    its basename."""
    probe = probe if probe is not None else [
        '1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/env/lib/x.so"], 0x2 /* 9 vars */) '
        '= 0']
    lines = [f'1243430 execve("{PY11}", ["python3", "-B", "{G11}/gen5d_v3.py", "make-flux"], 0x1 /* 9 vars */) = 0']
    lines += [st11(p) for p in (RD11, RD11 + "/deploy", RD11 + "/deploy/3d-unfolding", G11, G11 + "/gen5d_v3.py",
                                G11 + "/gen5d_flux_reweight.py", "/global/u1", "/global/u1/j", "/global/u1/j/josephrb")]
    lines += [f'1243430 openat(AT_FDCWD, "{G11}", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 3',
              f'1243430 openat(AT_FDCWD, "{G11}/gen5d_v3.py", O_RDONLY|O_CLOEXEC) = 4',
              f'1243430 openat(AT_FDCWD, "{G11}/gen5d_flux_reweight.py", O_RDONLY|O_CLOEXEC) = 5']
    lines += probe + [f"1245298 +++ exited with {exit_code} +++", "1243430 +++ exited with 0 +++"]
    return "\n".join(lines) + "\n"


class Round17Reads(Tmp):
    """Round 17 (RULINGS-A2.md, B3 run 11): reads-check's code root (the deploy the run verified), the stat of a
    directory above W or the code root, the /global/u1/j/josephrb row, and ldd's 32-bit --verify probe."""

    def rows(self):
        return V.load_reads((RECORD_DIR / "REPLAY-READS.tsv").read_text())

    def check(self, text, code=RD11 + "/deploy", rows=None):
        return V.reads_check(text, 0, RD11 + "/run", RD11 + "/run", self.rows() if rows is None else rows,
                             real=real16, code_root=code)

    def test_run11_is_reproduced_by_round_16_then_cleared(self):
        spec = importlib.util.spec_from_loader("pgv16", loader=None)
        old = importlib.util.module_from_spec(spec)
        exec(compile(git_show("785f52b4:3d-unfolding/genie/pg_verify.py"), "pg_verify@785f52b4", "exec"), old.__dict__)
        rec16 = old.reads_check(run11_trace(), 0, RD11 + "/run", RD11 + "/run",
                                old.load_reads(git_show(f"785f52b4:{LIST}")), real=real16)
        out = git_show(f"bf95ada3:{RUN11_READS}")
        problems11 = json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0])["problems"]
        self.assertEqual(len(problems11), 13)
        self.assertEqual(sorted(rec16["problems"]), sorted(problems11))      # the fixture is run 11, exactly
        rec = self.check(run11_trace())
        self.assertTrue(rec["pass"], rec["problems"])                       # round 17 clears all 13

    def test_each_part_is_needed(self):
        self.assertTrue(self.check(run11_trace())["pass"])
        rec = self.check(run11_trace(), code=None)                          # no code root: the deploy is unlisted
        self.assertIn(f"unlisted: read {G11}/gen5d_v3.py", rec["problems"])
        rows = [r for r in self.rows() if r[0] != "/global/u1/j/josephrb"]   # no u1 row
        self.assertEqual(self.check(run11_trace(), rows=rows)["problems"],
                         ["unlisted: stat /global/u1", "unlisted: stat /global/u1/j",
                          "unlisted: stat /global/u1/j/josephrb"])
        rec = self.check(run11_trace(probe=[]))                             # an exit 1 with no probe exec
        self.assertEqual(rec["problems"], ["child-exit: process 1245298 exited 1"])

    def test_the_probe_rule_is_exact(self):
        good = '1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2 /* 9 vars */) = 0'
        self.assertTrue(self.check(run11_trace(probe=[good]))["pass"])
        for name, probe, code in (
                ("another loader", ['1245298 execve("/lib64/ld-linux-x86-64.so.2", ["/lib64/ld-linux-x86-64.so.2", '
                                    '"--verify", "/x"], 0x2 /* 9 vars */) = 0'], 1),
                ("the same name at another path", ['1245298 execve("/tmp/w/ld-linux.so.2", ["/tmp/w/ld-linux.so.2", '
                                                   '"--verify", "/x"], 0x2 /* 9 vars */) = 0'], 1),
                ("round 18: the basename form (run 11's fetch, not the trace)",
                 ['1245298 execve("/lib/ld-linux.so.2", ["ld-linux.so.2", "--verify", "/x"], 0x2) = 0'], 1),
                ("round 18: a decoy, argv[0] the probe's, its path another",
                 ['1245298 execve("/tmp/w/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2) = 0'], 1),
                ("round 18: a decoy, argv[0] the probe's, the 64-bit loader",
                 ['1245298 execve("/lib64/ld-linux-x86-64.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2) = 0'],
                 1),
                ("round 18: argv[0] cut", ['1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.s"..., "--verify", '
                                           '"/x"], 0x2) = 0'], 1),
                ("no --verify", ['1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "/x"], 0x2) = 0'], 1),
                ("another argv[0]", ['1245298 execve("/lib/ld-linux.so.2", ["ld.so", "--verify", "/x"], 0x2) = 0'], 1),
                ("a second exec", ['1245298 execve("/bin/sh", ["sh", "-c", "x"], 0x2 /* 9 vars */) = 0', good], 1),
                ("a failed exec", [good.replace(") = 0", ") = -1 ENOENT (No such file or directory)")], 1),
                ("exit 2", [good], 2)):
            with self.subTest(name):
                rec = self.check(run11_trace(probe=probe, exit_code=code))
                self.assertIn(f"child-exit: process 1245298 exited {code}", rec["problems"])

    def test_the_code_root_allows_reads_and_stats_only(self):
        base = run11_trace().replace("1243430 +++ exited with 0 +++\n", "")
        for line, want in (
                (f'1243430 openat(AT_FDCWD, "{G11}/new.py", O_WRONLY|O_CREAT|O_TRUNC, 0644) = 6',
                 f"unlisted: write {G11}/new.py"),                                 # a write under the code root
                (f'1243430 openat(AT_FDCWD, "{RD11.replace("152028Z", "130622Z")}/deploy/3d-unfolding/genie/'
                 f'pg_lib.py", O_RDONLY) = 6',
                 f"unlisted: read {RD11.replace('152028Z', '130622Z')}/deploy/3d-unfolding/genie/pg_lib.py"),  # sibling
                (f'1243430 openat(AT_FDCWD, "{RD11}", O_RDONLY|O_DIRECTORY) = 6', f"unlisted: read {RD11}"),
                (f'1243430 openat(AT_FDCWD, "{RD11}/tmp/x", O_RDONLY) = 6', f"unlisted: read {RD11}/tmp/x")):
            with self.subTest(want):
                rec = self.check(base + line + "\n1243430 +++ exited with 0 +++\n")
                self.assertEqual(rec["problems"], [want])                          # above it: a stat, never a read

    def test_code_root_problem(self):
        d = self.tmp
        (d / "deploy").mkdir()
        (d / "run").mkdir()
        (d / "f").write_text("x")
        os.symlink(d / "deploy", d / "link")
        (d / "real").mkdir()
        os.symlink(d / "real", d / "via")
        (d / "real" / "deploy").mkdir()
        self.assertIsNone(V.code_root_problem(str(d / "deploy"), str(d / "run")))
        for root, w, msg in ((str(d / "nope"), str(d / "run"), "does not exist"),
                             (str(d / "f"), str(d / "run"), "not a directory"),
                             (str(d / "link"), str(d / "run"), "not a directory (or a link)"),
                             (str(d / "via" / "deploy"), str(d / "run"), "a link on its path"),
                             ("deploy", str(d / "run"), "not an absolute"),
                             (str(d / "deploy") + "/../deploy", str(d / "run"), "not an absolute"),
                             (str(d / "run"), str(d / "run" / "x"), "inside W or holding it"),
                             (str(d / "run"), str(d / "run"), "inside W or holding it"),
                             (str(d), str(d / "run"), "inside W or holding it")):
            with self.subTest(root):
                self.assertIn(msg, V.code_root_problem(root, w))

    def test_the_command_refuses_a_bad_code_root(self):
        d = self.tmp
        (d / "w").mkdir()
        (d / "reads.tsv").write_text(HDR16 + "/usr\ttree\tread\tx\tn\n/env\ttree\tread\tx\tn\n")
        (d / "t.trace").write_text(t16('100 openat(AT_FDCWD, "/usr/lib/a.so", O_RDONLY) = 3'))
        argv = ["reads-check", "--trace", str(d / "t.trace"), "--rc", "0", "--reads", str(d / "reads.tsv"),
                "--w-root", str(d / "w"), "--cwd", str(d / "w"), "--out", str(d / "out.json"),
                "--code-root", str(d / "missing")]
        with unittest.mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(V.main(argv), 1)
        self.assertEqual(json.loads((d / "out.json").read_text())["problems"], ["code-root: does not exist"])


def linked(links):
    """A resolver with links: each component is followed through `links` (absolute targets), '..' after a link going
    to the target's parent, as the kernel's resolution does. A path with no link resolves to itself."""
    def real(p):
        out = "/"
        for c in [x for x in p.split("/") if x and x != "."]:
            out = os.path.dirname(out) if c == ".." else os.path.join(out, c)
            for _ in range(8):
                if out not in links:
                    break
                out = links[out]
        return out
    return real


W11 = RD11 + "/run"
OTHER11 = RD11.replace("152028Z", "130622Z")                                  # a sibling replay
UP11 = W11.count("/") + 1                                                      # '..'s from W/jump up to /


class Round17bReads(Tmp):
    """Round 17b (RULINGS-A2.md, the two-family read of round 17; the director's ruling A1-A5, B6): each trace from
    the read, with run 11's calls around it, and the test each round 17b mutant must fail."""

    def rows(self, name="REPLAY-READS.tsv"):
        return V.load_reads((RECORD_DIR / name).read_text())

    def check(self, *lines, real=real16, rows=None, probe=None, exits=()):
        base = run11_trace(probe=probe).replace("1243430 +++ exited with 0 +++\n", "")
        text = base + "".join(x + "\n" for x in lines) + "".join(x + "\n" for x in exits) + \
            "1243430 +++ exited with 0 +++\n"
        return V.reads_check(text, 0, W11, W11, self.rows() if rows is None else rows, real=real,
                             code_root=RD11 + "/deploy")

    def test_the_base_passes(self):
        self.assertTrue(self.check(real=linked({}))["pass"])

    def test_a1_a_chdir_through_a_link_changes_the_cwd(self):
        sib = f"{OTHER11}/deploy/3d-unfolding/genie/pg_lib.py"[1:]          # relative to / (Grok's landing pad)
        real = linked({W11 + "/jump": "/usr"})                                # a link in W, there before the trace
        for chdir in ('chdir("jump/..") = 0', f'chdir("{W11}/jump/..") = 0'):    # Grok's and codex's forms
            for flags, want in (("O_RDONLY", "openat"), ("O_WRONLY|O_CREAT|O_TRUNC, 0644", "openat")):
                with self.subTest(chdir=chdir, flags=flags):
                    rec = self.check(f"1243430 {chdir}", f'1243430 openat(AT_FDCWD, "{sib}", {flags}) = 3', real=real)
                    self.assertEqual(rec["problems"], [f"unresolved: {want} of {sib!r}"])
        rec = self.check(f'1243430 chdir("{W11}") = 0', '1243430 openat(AT_FDCWD, "x.root", O_RDONLY) = 3', real=real)
        self.assertTrue(rec["pass"], rec["problems"])                       # the cwd itself, written plainly: a no-op

    def test_a2_a_process_alias_is_refused(self):
        sib = f"{OTHER11}/deploy/3d-unfolding/genie/pg_lib.py"
        for path in (f"/proc/self/root{sib}", "/proc/1243430/cwd/x.root", f"/proc/self/task/1243431/root{sib}",
                     "/proc/thread-self/map_files/7f00-7f10", "/proc/self/fd/3/x", "/dev/fd/3/x",
                     f"/proc/self/root{OTHER11}"):
            with self.subTest(path):
                rec = self.check(f'1243430 openat(AT_FDCWD, "{path}", O_RDONLY|O_DIRECTORY) = 3')
                self.assertEqual(rec["problems"], [f"pseudo-alias: openat of {path}"])
        rec = self.check('1243430 openat(AT_FDCWD, "/proc/self/status", O_RDONLY) = 3',      # still held lexically
                         '1243430 readlink("/proc/self/exe", "/x", 4096) = 2',
                         '1243430 openat(AT_FDCWD, "/proc/self/fd/3", O_RDONLY) = 4',
                         '1243430 openat(AT_FDCWD, "/dev/null", O_WRONLY) = 5',
                         real=lambda p: None if p.startswith(("/proc", "/dev")) else real16(p))
        self.assertTrue(rec["pass"], rec["problems"])

    def test_a2_a_dotdot_pseudo_name_is_resolved(self):                        # codex's /dev/null write
        real = linked({W11 + "/jump": W11 + "/sub/deeper"})
        path = W11 + "/jump" + "/.." * UP11 + "/dev/null"
        self.assertEqual((os.path.normpath(path), real(path)), ("/dev/null", "/pscratch/dev/null"))
        rec = self.check(f'1243430 openat(AT_FDCWD, "{path}", O_WRONLY|O_TRUNC) = 3', real=real)
        self.assertEqual(rec["problems"], ["unlisted: write /pscratch/dev/null"])

    def test_a3_the_probe_path_as_written(self):
        deep = linked({W11 + "/jump": W11 + "/a/b/c/d/e/f/g/h"})          # codex's: the binary is W's
        jump = W11 + "/jump" + "/.." * UP11 + "/lib/ld-linux.so.2"
        self.assertEqual((os.path.normpath(jump), deep(jump)), ("/lib/ld-linux.so.2", W11 + "/lib/ld-linux.so.2"))
        for path, real in (("/lib/./ld-linux.so.2", real16), (jump, deep),
                           ("/lib/alias/../ld-linux.so.2", linked({"/lib/alias": "/usr/lib/x"}))):
            with self.subTest(path):
                rec = self.check(real=real, probe=[f'1245298 execve("{path}", ["{path}", "--verify", "/x"], '
                                                   '0x2 /* 9 vars */) = 0'])
                self.assertIn("child-exit: process 1245298 exited 1", rec["problems"])

    def test_a4_the_code_root_resolved_again(self):
        rec = self.check(real=linked({RD11 + "/deploy": "/elsewhere/deploy"}))
        self.assertEqual(rec["problems"], ["code-root: it resolves to another path"])

    def test_b6_a_symlink_made_is_a_problem(self):
        rec = self.check(f'1243430 symlink("/usr", "{W11}/link") = 0', '1243430 chdir("link/..") = 0',
                         real=linked({W11 + "/link": "/usr"}))                  # Grok's trace, the link still there
        self.assertEqual(rec["problems"], [f"symlink: symlink made {W11}/link", "unlisted: write /usr"])
        rec = self.check(f'1243430 symlink("/outside/secret", "{W11}/link") = 0',      # codex's: made, used, removed
                         f'1243430 openat(AT_FDCWD, "{W11}/link", O_RDONLY) = 3', f'1243430 unlink("{W11}/link") = 0',
                         real=linked({}))
        self.assertEqual(rec["problems"], [f"symlink: symlink made {W11}/link"])
        rec = self.check('1243430 symlinkat("/usr", AT_FDCWD, "l2") = 0')
        self.assertEqual(rec["problems"], [f"symlink: symlinkat made {W11}/l2"])
        rec = self.check(f'1243430 symlink("/usr", "{W11}/link") = -1 EEXIST (File exists)')     # a failed one
        self.assertTrue(rec["pass"], rec["problems"])

    def test_a5_a_prefix_that_is_not_a_directory(self):
        rec = self.check(f'1243430 openat(AT_FDCWD, "{RD11}/deploy-evil/x.py", O_RDONLY) = 3')
        self.assertEqual(rec["problems"], [f"unlisted: read {RD11}/deploy-evil/x.py"])

    def test_a5_the_u1_row_is_exact_and_stat(self):
        for name in ("REPLAY-READS.tsv", "PG-READS.tsv"):
            with self.subTest(name):
                rec = self.check('1243430 openat(AT_FDCWD, "/global/u1/j/josephrb", O_RDONLY|O_DIRECTORY) = 3',
                                 st11("/global/u1/j/josephrb/x"), rows=self.rows(name))
                self.assertEqual(rec["problems"], ["unlisted: read /global/u1/j/josephrb",
                                                   "unlisted: stat /global/u1/j/josephrb/x"])

    def test_a5_only_the_probe_s_exit_is_dropped(self):
        rec = self.check('1245400 execve("/usr/bin/uname", ["uname", "-p"], 0x2 /* 9 vars */) = 0',
                         exits=["1245400 +++ exited with 1 +++"])
        self.assertEqual(rec["problems"], ["child-exit: process 1245400 exited 1"])

    def test_a5_a_failed_exec_counts(self):
        good = '1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2 /* 9 vars */) = 0'
        rec = self.check(probe=['1245298 execve("/missing", ["missing"], 0x2 /* 9 vars */) = -1 ENOENT '
                                '(No such file or directory)', good])
        self.assertEqual(rec["problems"], ["child-exit: process 1245298 exited 1"])

    def test_c_by_design(self):
        """The C items the director ruled by design: a stat-class call above the code root passes (an O_PATH open);
        code_root_problem accepts a disjoint directory and a trailing slash (the drivers pass the deploy they
        verified)."""
        self.assertTrue(self.check(f'1243430 openat(AT_FDCWD, "{RD11}", O_PATH|O_DIRECTORY) = 3')["pass"])
        d = self.tmp
        for x in ("a/deploy", "b/deploy", "w"):
            (d / x).mkdir(parents=True)
        self.assertIsNone(V.code_root_problem(str(d / "b" / "deploy"), str(d / "w")))
        self.assertIsNone(V.code_root_problem(str(d / "a" / "deploy") + "/", str(d / "w")))


# -------------------------------------------------------------------------- round 18: the probe's form, the summary
SUMMARY_NAMES = "|".join(sorted(V.READS_CLASSES - {"unlisted"}) + ["unlisted-" + m for m in ("read", "stat", "write")]
                         + ["other"])
SUMMARY = re.compile(r"^\[(replay|pg)\] reads-check: pass=(true|false) problems=[0-9]+ classes"
                     rf"( ({SUMMARY_NAMES})=[0-9]+)*( n_unlisted=[0-9]+)?( failed_outside=[0-9]+)?$")    # 18b (B4)
RUN12_RECORD = {"pass": False, "problems": ["child-exit: process 1254699 exited 1"], "n_events": 19375, "n_rows": 43,
                "n_unlisted": 0, "failed_outside": 2224}                  # b3-run12-reads.out (981f344e), its fields


class Round18Probe(Tmp):
    """Round 18 (RULINGS-A2.md, B3 run 12): ldd's 32-bit probe as B3 run 12's trace shows it (b3-run12-argv0.out,
    31992f04): path /lib/ld-linux.so.2, argv[0] that same path, argv[1] --verify, exit 1."""

    def check(self, probe, code=1):
        return V.reads_check(run11_trace(probe=probe, exit_code=code), 0, RD11 + "/run", RD11 + "/run",
                             V.load_reads((RECORD_DIR / "REPLAY-READS.tsv").read_text()), real=real16,
                             code_root=RD11 + "/deploy")

    def test_run_12_s_form_passes(self):
        run12 = '1254699 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/global/u2/j/josephr"...], ' \
                '0x55d0c2a1e2b0 /* 61 vars */) = 0'
        self.assertTrue(self.check([run12.replace("1254699", "1245298")])["pass"])
        self.assertEqual(V.RTLDLIST_32, frozenset({"/lib/ld-linux.so.2"}))

    def test_b3_run3_s_real_line_is_the_same_form(self):     # the repo's own real trace line had it all along
        line = [x for x in Rev12Coverage.REAL_STRACE if "ld-linux.so.2" in x][0]
        ev, _ = V.parse_trace(line + "\n")
        self.assertTrue(V._verify_probe(ev[0]))

    def test_run_11_s_fetched_form_is_refused(self):
        rec = self.check(['1245298 execve("/lib/ld-linux.so.2", ["ld-linux.so.2", "--verify", "/x"], 0x2) = 0'])
        self.assertEqual(rec["problems"], ["child-exit: process 1245298 exited 1"])

    def test_18b_cuts_refused(self):                          # B1 and A1: any of the three cut by strace
        for line in ('1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify"..., "/x"], 0x2) = 0',
                     '1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2"..., "--verify", "/x"], 0x2) = 0',
                     '1245298 execve("/lib/ld-linux.so.2"..., ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2) = 0'):
            with self.subTest(line):
                ev, _ = V.parse_trace(line + "\n")
                self.assertFalse(V._verify_probe(ev[0]))
                self.assertIn("child-exit: process 1245298 exited 1", self.check([line])["problems"])
        ev, _ = V.parse_trace('1 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2) = 0\n')
        self.assertIs(ev[0]["path_cut"], False)

    def test_18b_the_probe_then_another_exec(self):           # B3: the probe first, a second exec after it
        good = '1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2) = 0'
        rec = self.check([good, '1245298 execve("/bin/sh", ["sh", "-c", "x"], 0x2 /* 9 vars */) = 0'])
        self.assertIn("child-exit: process 1245298 exited 1", rec["problems"])

    def test_18b_execveat_and_a_resumed_exec(self):           # B5
        for probe in (['1245298 execveat(AT_FDCWD, "/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], '
                       '0x2 /* 9 vars */, 0) = 0'],
                      ['1245298 execve("/lib/ld-linux.so.2", ["/lib/ld-linux.so.2", "--verify", "/x"], 0x2 /* 9 vars */ '
                       '<unfinished ...>', '1245298 <... execve resumed>) = 0']):
            with self.subTest(probe[0][:40]):
                self.assertTrue(self.check(probe)["pass"], self.check(probe)["problems"])

    def test_18b_pid_reuse_still_fails(self):                 # B5: a record after the probe's exit
        text = run11_trace().replace("1243430 +++ exited with 0 +++\n",
                                     '1245298 openat(AT_FDCWD, "/usr/lib/x", O_RDONLY) = 3\n'
                                     "1243430 +++ exited with 0 +++\n")
        rec = V.reads_check(text, 0, RD11 + "/run", RD11 + "/run",
                            V.load_reads((RECORD_DIR / "REPLAY-READS.tsv").read_text()), real=real16,
                            code_root=RD11 + "/deploy")
        self.assertFalse(rec["pass"])
        self.assertTrue(any(x.startswith("after-terminal: process 1245298") for x in rec["problems"]), rec["problems"])

    def test_decoys(self):
        for path, argv0 in (("/tmp/w/ld-linux.so.2", "/lib/ld-linux.so.2"),         # argv[0] matches, path not
                            ("/lib64/ld-linux-x86-64.so.2", "/lib/ld-linux.so.2"),
                            ("/lib/ld-linux.so.2", "/lib64/ld-linux-x86-64.so.2"),   # path matches, argv[0] not
                            ("/lib/ld-linux.so.2", "/lib/./ld-linux.so.2")):
            with self.subTest((path, argv0)):
                rec = self.check([f'1245298 execve("{path}", ["{argv0}", "--verify", "/x"], 0x2) = 0'])
                self.assertIn("child-exit: process 1245298 exited 1", rec["problems"])


class Round18Summary(Tmp):
    """Round 18: reads-check's summary line, path-free, on every exit path (the director's ruling, cov2d's check)."""

    def test_run_12_s_record(self):
        self.assertEqual(V.reads_summary(RUN12_RECORD, "replay", 1),
                         "[replay] reads-check: pass=false problems=1 classes child-exit=1 n_unlisted=0 "
                         "failed_outside=2224")

    def test_run_11_s_thirteen(self):
        out = git_show(f"bf95ada3:{RUN11_READS}")
        rec = json.loads(out.split("-- begin\n", 1)[1].split("-- end", 1)[0])
        line = V.reads_summary(rec, "replay", 1)
        self.assertEqual(line, "[replay] reads-check: pass=false problems=13 classes child-exit=1 unlisted-read=3 "
                               "unlisted-stat=9 n_unlisted=12 failed_outside=2232")
        self.assertRegex(line, SUMMARY)

    def test_a_pass(self):
        self.assertEqual(V.reads_summary({"pass": True, "problems": [], "n_unlisted": 0, "failed_outside": 7}, "pg", 0),
                         "[pg] reads-check: pass=true problems=0 classes n_unlisted=0 failed_outside=7")

    def test_every_class_and_mode(self):
        for k in sorted(V.READS_CLASSES - {"unlisted"}):
            with self.subTest(k):
                self.assertEqual(V._problem_class(f"{k}: x"), k)
        for m in ("read", "stat", "write"):
            self.assertEqual(V._problem_class(f"unlisted: {m} /x"), "unlisted-" + m)
        self.assertEqual(V._problem_class("unlisted: named /x"), "other")

    def test_hostile_strings_are_other_and_never_echoed(self):
        hostile = [f"unlisted: read {FLUXU}", f"{FLUXU}: read", "regrade: x", "cov2d-x: y", f"x{FLUXU}: y",
                   "unlisted-read/x: y", "unlisted-read: y", "/pscratch/x: y", "child-exit:x", "child-exit : x",
                   "CHILD-EXIT: x", "", "no colon", 7, None, ["child-exit: x"]]
        line = V.reads_summary({"pass": False, "problems": hostile, "n_unlisted": "12", "failed_outside": -1},
                               "replay", 1)
        self.assertRegex(line, SUMMARY)
        self.assertEqual(line, "[replay] reads-check: pass=false problems=16 classes other=15 unlisted-read=1")
        for bad in ("pscratch", "baseline_flux", "regrade", "cov2d", "/x", "named", "12"):
            self.assertNotIn(bad, line)

    def test_18b_bool_counters_and_newlines(self):            # B2 and B5
        line = V.reads_summary({"pass": False, "problems": ["child-exit: x\ny", "unlisted: read\n/secret",
                                                            "unlisted: read /a\nb"], "n_unlisted": True,
                                "failed_outside": False}, "replay", 1)
        self.assertEqual(line, "[replay] reads-check: pass=false problems=3 classes child-exit=1 other=1 unlisted-read=1")
        self.assertNotIn("\n", line)

    def test_18b_str_subclasses(self):                        # A2: a str subclass never reaches the line
        class Evil(str):
            def __format__(self, spec):
                return "replay] /secret"
            def __str__(self):
                return "/secret"
            def partition(self, sep):
                return (Evil("child-exit"), ": ", "x")
        line = V.reads_summary({"pass": False, "problems": [Evil("child-exit: x")]}, Evil("replay"), 1)
        self.assertEqual(line, "[pg] reads-check: pass=false problems=1 classes other=1")
        self.assertEqual(V._problem_class(Evil("child-exit: x")), "other")
        k = V._problem_class("child-exit: x")
        self.assertIs(type(k), str)
        self.assertIs(k, V.READS_SUMMARY_NAMES["child-exit"])

    def test_odd_records_fail_closed(self):
        for rec, rc in ((None, 1), ("x", 1), ({"pass": True, "problems": []}, 1), ({"pass": True}, 0),
                        ({"pass": "true", "problems": []}, 0), ({"pass": True, "problems": []}, 2)):
            with self.subTest((rec, rc)):
                line = V.reads_summary(rec, "replay", rc)
                self.assertRegex(line, SUMMARY)
                self.assertIn("pass=false", line)
        self.assertIn("out-refused=1", V.reads_summary({"pass": True, "problems": []}, "replay", 2))
        self.assertTrue(V.reads_summary(None, "evil tag", 1).startswith("[pg] "))

    def argv(self, d, out=None):
        (d / "reads.tsv").write_text(HDR16 + "/usr\ttree\tread\tx\tn\n/env\ttree\tread\tx\tn\n")
        (d / "t.trace").write_text(t16('100 openat(AT_FDCWD, "/usr/lib/a.so", O_RDONLY) = 3'))
        return ["reads-check", "--trace", str(d / "t.trace"), "--rc", "0", "--reads", str(d / "reads.tsv"),
                "--w-root", str(d), "--cwd", str(d), "--out", str(out or d / "out.json"), "--tag", "replay"]

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch("sys.stdout", out), unittest.mock.patch("sys.stderr", err), \
                unittest.mock.patch.object(V, "_reads_real", real16), \
                unittest.mock.patch.object(V.reads_check, "__defaults__", ("python3", real16, None)):
            rc = V.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_every_exit_path_prints_one_line(self):
        d = self.tmp
        rc, out, err = self.run_main(self.argv(d))
        self.assertEqual((rc, out), (0, "[replay] reads-check: pass=true problems=0 classes n_unlisted=0 "
                                        "failed_outside=0\n"))
        self.assertIn('"check": "reads"', err)                               # the old line, now to the log
        rc, out, _ = self.run_main(self.argv(d))                             # the record exists: refused
        self.assertEqual((rc, out), (2, "[replay] reads-check: pass=false problems=1 classes out-refused=1 "
                                        "n_unlisted=0 failed_outside=0\n"))
        rc, out, _ = self.run_main(self.argv(d, out=d / "no-such-dir" / "out.json"))   # an exception escapes
        self.assertEqual((rc, out), (1, "[replay] reads-check: pass=false problems=1 classes internal-error=1\n"))
        with unittest.mock.patch.object(V, "_cmd_reads", side_effect=KeyboardInterrupt):   # an interrupt
            out = io.StringIO()
            with unittest.mock.patch("sys.stdout", out), self.assertRaises(KeyboardInterrupt):
                V.main(self.argv(d, out=d / "o2.json"))
        self.assertEqual(out.getvalue(), "[replay] reads-check: pass=false problems=1 classes internal-error=1\n")
        with unittest.mock.patch("sys.stdout", None), unittest.mock.patch("sys.stderr", io.StringIO()), \
                unittest.mock.patch.object(V, "_reads_real", real16), \
                unittest.mock.patch.object(V.reads_check, "__defaults__", ("python3", real16, None)):
            self.assertEqual(V.main(self.argv(d, out=d / "o4.json")), 1)  # 18b (A3): no stdout, so it fails
        self.assertTrue(json.loads((d / "o4.json").read_text())["pass"])    # though the check itself passed
        with unittest.mock.patch.object(V, "reads_summary", side_effect=ValueError), self.assertRaises(ValueError):
            self.run_main(self.argv(d, out=d / "o3.json"))                   # (the guard is inside reads_summary)

    def test_the_drivers_route_it_to_their_logs(self):
        for name, tag, d in (("pg_replay.sh", "replay", "R"), ("pg_generate.sh", "pg", "O")):
            text = (REPO / "3d-unfolding/genie" / name).read_text()
            with self.subTest(name):
                self.assertEqual(text.count(f'  --code-root "$D" --tag {tag} \\\n  --out "${d}/reads_check_makeflux.json" '
                                            f'2>> "${d}/logs/reads_check.log" || need 1 "make-flux\'s reads (the read '
                                            'list)"\n'), 1)
