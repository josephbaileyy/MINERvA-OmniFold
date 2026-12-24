"""Tests of the copy package's launchers (local; no NERSC):

- copy_spec.py: a class row prints; every malformed row refuses;
- fill_pins.py --check: copy_login.sh binds exactly BOUND at the working tree's digests, connect_ensemble_copy.sh pins
  copy_login.sh and copy_fetch.sh; the five shell files pass cov2d_ssh_gate.py's rules as far as this test restates
  them (every ssh carries -F /dev/null and ControlPath=none);
- sbatch_ensemble_copy.sh, END TO END on the class verifier's fixture: the list job, the copy job (to a fake CFS) and
  the HPSS job (stub hsi), each from a deploy whose bound blobs it checks, then its refusals;
- copy_login.sh with fake git, squeue, sacct, lfs, sbatch, scontrol and scancel: one xfer job per phase, and its gates;
- connect_ensemble_copy.sh with fake ssh, pmset and ssh-keygen; copy_fetch.sh with GNU find/stat stand-ins.

    python3 -B test_ensemble_copy_launch.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
import copy_spec  # noqa: E402
import fill_pins as fp  # noqa: E402
import test_ensemble_copy as tec  # noqa: E402
import test_ensemble_hpss as teh  # noqa: E402
import ensemble_class_verify as v  # noqa: E402
import importlib.util  # noqa: E402
_fts = importlib.util.spec_from_file_location("fleet_test_support", REPO / "docs/orchestration/fleet-power/fleet_test_support.py")
fts = importlib.util.module_from_spec(_fts)
_fts.loader.exec_module(fts)   # the fleet VM: a private temp base and a checkout with fleet-hosts.txt (Linux only)

PKG = fp.PKG
M = "c" * 40
CLASS = "laterals"
H = "/home/j/josephrb/test-ens"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fake_bin(d, name, body, shell="#!/bin/bash"):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text(shell + "\n" + body + "\n")
    p.chmod(0o755)


# GNU coreutils stand-ins (macOS has BSD sha256sum without --quiet, no find -printf, no stat -c)
SHA256SUM = '''import hashlib, sys
a = sys.argv[1:]
def h(f):
    return hashlib.sha256(f.read()).hexdigest()
if a[:1] == ["-c"]:
    a = a[1:]
    quiet = a[:1] == ["--quiet"]
    a = a[1:] if quiet else a
    bad = 0
    for line in open(a[0]):
        d, _, p = line.rstrip("\\n").partition("  ")
        try:
            ok = h(open(p, "rb")) == d
        except OSError:
            ok = False
        bad += not ok
        if not ok or not quiet:
            print("%s: %s" % (p, "OK" if ok else "FAILED"))
    sys.exit(1 if bad else 0)
if not a:
    print(h(sys.stdin.buffer) + "  -")
for p in a:
    try:
        print(h(open(p, "rb")) + "  " + p)
    except OSError as e:
        sys.stderr.write(str(e) + "\\n"); sys.exit(1)
'''
GNU_FIND = '''import os, sys
# exactly: ROOT -path PRUNE -prune -o -name .tape -printf 'TAPE\\t%P\\n' -prune -o -type f -printf '%P\\t%s\\n'
a = sys.argv[1:]
assert a[1:] == ["-path", a[2], "-prune", "-o", "-name", ".tape", "-printf", "/TAPE\\\\t%P\\\\n", "-prune", "-o", "-type", "f",
                "-printf", "%P\\\\t%s\\\\n"], a      # the exact expression: a changed one is a failed find
root, prune = a[0], a[2]
for dp, dn, fn in os.walk(root):
    if dp == prune:
        dn[:] = []; continue
    for d in [d for d in dn if d == ".tape"]:
        sys.stdout.write("/TAPE\\t%s\\n" % os.path.relpath(os.path.join(dp, d), root))
    dn[:] = [d for d in dn if os.path.join(dp, d) != prune and d != ".tape"]
    for f in fn:
        p = os.path.join(dp, f)
        if os.path.isfile(p) and not os.path.islink(p):
            sys.stdout.write("%s\\t%d\\n" % (os.path.relpath(p, root), os.lstat(p).st_size))
'''
GNU_STAT = '''import os, sys
assert sys.argv[1:3] == ["-c", "%s"]
print(os.lstat(sys.argv[3]).st_size)
'''


def gnu_tools(d):
    for name, body in (("sha256sum", SHA256SUM), ("find", GNU_FIND), ("stat", GNU_STAT)):
        fake_bin(d, name, body, shell="#!" + sys.executable)


class Spec(unittest.TestCase):
    ROW = {"layout": "reruns", "skip": [], "context": {}, "stage": "/pscratch/sd/j/josephrb/s", "root": "/pscratch/sd/j/josephrb/s/root",
           "manifest": "/pscratch/sd/j/josephrb/s/m.tsv", "manifest_sha256": "a" * 64,
           "report": "/pscratch/sd/j/josephrb/s/r.json", "report_sha256": "b" * 64, "repeats": None,
           "repeats_sha256": None, "dest_name": "ensemble-laterals-x", "cap_bytes": 10, "hpss_dir": "/home/j/josephrb/e",
           "archive_name": "ensemble-laterals-x", "tl": {"list": "00:30:00", "copy": "01:00:00", "hpss": "02:00:00"}}

    def doc(self, **over):
        r = dict(self.ROW, **over)
        return {"schema": copy_spec.SCHEMA, "classes": {CLASS: r}}

    def test_every_row_path_is_fenced_against_the_real_36(self):
        q = tec.ec.protected_paths()
        under = q[0] + "/s"
        doc = self.doc(stage=under, root=under + "/root", manifest=under + "/m.tsv", report=under + "/r.json")
        with self.assertRaisesRegex(copy_spec.Refuse, "is UNDER protected"):
            copy_spec.row(doc, CLASS)
        above = q[0].rsplit("/", 2)[0]
        doc = self.doc(stage=above, root=above + "/zz-root", manifest=above + "/zz-m.tsv", report=above + "/zz-r.json")
        with self.assertRaisesRegex(copy_spec.Refuse, "is (ABOVE|UNDER) protected"):
            copy_spec.row(doc, CLASS)
        top = "/pscratch/sd/j/josephrb"                   # a stage ABOVE every pscratch protected path
        doc = self.doc(stage=top + "/x", root=top + "/x/r", manifest=top + "/x/m.tsv", report=top + "/x/r.json")
        copy_spec.row(doc, CLASS)
        with self.assertRaisesRegex(copy_spec.Refuse, "is ABOVE protected"):
            copy_spec.row(self.doc(stage=top, root=top + "/r", manifest=top + "/m.tsv", report=top + "/r.json"),
                          CLASS, stage_root="/pscratch/sd/j")
        with self.assertRaisesRegex(copy_spec.Refuse, "hpss_dir .* is (EQUAL|ABOVE|UNDER) protected"):
            copy_spec.row(self.doc(hpss_dir=q[0]), CLASS)

    def test_every_committed_row_passes_the_real_fence(self):
        doc = json.loads((HERE / "copy-specs.json").read_text())
        for klass in doc["classes"]:
            copy_spec.row(doc, klass)                      # raises on any protected or unclean path

    def test_a_row_prints_safe_assignments(self):
        out = copy_spec.row(self.doc(), CLASS)
        self.assertEqual((out["repeats"], out["cap_bytes"], out["tl_hpss"], out["files_list_sha256"]),
                         ("", "10", "02:00:00", ""))
        out = copy_spec.row(self.doc(repeats="/pscratch/sd/j/josephrb/s/rep.tsv", repeats_sha256="c" * 64), CLASS)
        self.assertEqual(out["repeats_sha256"], "c" * 64)

    def test_the_committed_table_holds_exactly_the_universes_row_at_its_verified_receipts(self):
        """The universes row (arrays-a layout) names the PW and the class verification's out/ receipts at the digests
        the committed verify fetch printed (verify-arrays-run-20261211/fetch-20261211T074107Z/s.out)."""
        doc = json.loads((HERE / "copy-specs.json").read_text())
        self.assertEqual(sorted(doc["classes"]), ["inputs139", "universes"],
                         "B2 GATE (the director, 2026-12-11): no NEW class row until ensemble_copy.py's dirfd-relative "
                         "rewrite and a full mutant rerun land (README, 'Still to do')")
        r = doc["classes"]["universes"]
        pw = "/pscratch/sd/j/josephrb/ensemble-arraysa-universes-20261211T033148Z"
        out = pw + "/verify-20261211T071438Z/out"
        self.assertEqual((r["layout"], r["stage"], r["root"]), ("arrays-a", pw, pw))
        fetch = (HERE.parent / "verify-arrays-run-20261211" / "fetch-20261211T074107Z" / "s.out").read_text()
        for k, name in (("manifest", "class-manifest.tsv"), ("report", "class-verify.json"),
                         ("repeats", "class-repeats.tsv")):
            self.assertEqual(r[k], out + "/" + name)
            self.assertIn("== FILE out/%s sha256=%s " % (name, r[k + "_sha256"]), fetch)
        self.assertEqual(copy_spec.row(doc, "universes")["layout"], "arrays-a")

    def test_the_committed_inputs139_row_is_the_verify_receipts_files(self):
        """The inputs139 row (files layout) pins bank_v2/cv.npz and the 8 recomputed *_denom_nd.npy of eav139's
        binding-1 out/, each at the sha256 and size EVERY committed U-A/U-C verify step gives it (expect == sha256),
        and at the sha256 the 139 input manifest (inputs-139.json) gives the same name."""
        doc = json.loads((HERE / "copy-specs.json").read_text())
        r = doc["classes"]["inputs139"]
        stage = "/pscratch/sd/j/josephrb/eav139-b1-run2/out"
        self.assertEqual((r["layout"], r["stage"], r["root"], r["skip"]), ("files", stage, stage, []))
        self.assertTrue(all(r[k] is None for k in copy_spec.RECEIPT_KEYS))
        seen = {}
        steps = sorted((REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts").glob(
            "fetch-u[ac]-*/out/lane*/out/steps.json"))
        self.assertGreaterEqual(len(steps), 8)

        def walk(x):
            if isinstance(x, dict):
                p = x.get("path")
                if isinstance(p, str) and p.startswith(stage + "/") and \
                        (p.endswith("/bank_v2/cv.npz") or p.endswith("_denom_nd.npy")):
                    self.assertEqual(x.get("sha256"), x.get("expect"), p)
                    seen.setdefault(p[len(stage) + 1:], set()).add((x["sha256"], x["size"]))
                for y in x.values():
                    walk(y)
            elif isinstance(x, list):
                for y in x:
                    walk(y)
        for f in steps:
            walk(json.loads(f.read_text()))
        self.assertEqual(len(seen), 9)
        self.assertTrue(all(len(v) == 1 for v in seen.values()), seen)
        self.assertEqual(r["context"], {p: {"sha256": h, "size": n} for p, ((h, n),) in seen.items()})
        total = sum(c["size"] for c in r["context"].values())
        self.assertEqual(total, 2167865456)
        self.assertLessEqual(total, r["cap_bytes"])
        inputs = json.loads((HERE.parent / "inputs-139-20261211" / "inputs-139.json").read_text())
        by = {e["name"]: e["sha256"] for e in inputs["inputs"]}
        for p, c in r["context"].items():
            self.assertEqual(by[p], c["sha256"], p)
        self.assertEqual(copy_spec.row(doc, "inputs139")["layout"], "files")

    def files_doc(self, **over):
        stage = "/pscratch/sd/j/josephrb/s"
        r = dict(self.ROW, layout="files", stage=stage, root=stage, manifest=None, manifest_sha256=None, report=None,
                 report_sha256=None, context={"a/b.npz": {"sha256": "c" * 64, "size": 4}})
        r.update(over)
        return {"schema": copy_spec.SCHEMA, "classes": {CLASS: r}}

    def test_a_files_row(self):
        out = copy_spec.row(self.files_doc(), CLASS)
        self.assertEqual((out["layout"], out["manifest"], out["report_sha256"], out["root"]),
                         ("files", "", "", "/pscratch/sd/j/josephrb/s"))
        canon = "# ensemble-copy-list/1\nkind\tpath\tsize\tsha256\ncontext\ta/b.npz\t4\t%s\n" % ("c" * 64)
        self.assertEqual(out["files_list_sha256"], sha(canon.encode()))
        copy_spec.row(self.files_doc(cap_bytes=4), CLASS)
        cases = [
            (self.files_doc(manifest="/pscratch/sd/j/josephrb/s/m.tsv"), "a files row names no manifest"),
            (self.files_doc(report_sha256="b" * 64), "a files row names no manifest"),
            (self.files_doc(repeats="/pscratch/sd/j/josephrb/s/r.tsv", repeats_sha256="b" * 64),
             "a files row names no manifest"),
            (self.files_doc(skip=["d"]), "a files row pins no skip"),
            (self.files_doc(context={}), "context must be a non-empty object for a files row"),
            (self.files_doc(context=[]), "context must be a non-empty object for a files row"),
            (self.files_doc(context={"a": "c" * 64}), "is not a clean relative path at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "c" * 64}}), "is not a clean relative path at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "c" * 64, "size": 1, "x": 1}}), "at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "C" * 64, "size": 1}}), "at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "c" * 64, "size": -1}}), "at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "c" * 64, "size": True}}), "at {sha256, size}"),
            (self.files_doc(context={"a": {"sha256": "c" * 64, "size": "1"}}), "at {sha256, size}"),
            (self.files_doc(context={"../a": {"sha256": "c" * 64, "size": 1}}), "at {sha256, size}"),
            (self.files_doc(context={"a/.tape/b": {"sha256": "c" * 64, "size": 1}}), "at {sha256, size}"),
            (self.files_doc(context={"/a": {"sha256": "c" * 64, "size": 1}}), "at {sha256, size}"),
            (self.files_doc(root="/pscratch/sd/j/josephrb/s/r"), "a files row's root is its stage"),
            (self.files_doc(cap_bytes=3), "a files row's pinned sizes exceed its cap_bytes"),
            (self.doc(manifest=None), "manifest None is not a clean absolute path"),   # other layouts need receipts
            (self.doc(manifest_sha256=None), "manifest_sha256 None does not match"),
            (self.doc(layout="arrays-a", skip=["d"], context={"a": "c" * 64}, report=None), "not a clean absolute"),
        ]
        for doc, needle in cases:
            with self.subTest(needle=needle):
                with self.assertRaisesRegex(copy_spec.Refuse, re.escape(needle)):
                    copy_spec.row(doc, CLASS)
        q = tec.ec.protected_paths()
        with self.assertRaisesRegex(copy_spec.Refuse, "is (ABOVE|UNDER|EQUAL) protected"):
            copy_spec.row(self.files_doc(stage=q[1], root=q[1]), CLASS, stage_root="/pscratch/sd/j/josephrb")

    def test_refusals(self):
        cases = [
            (self.doc(layout="flat"), "does not match"),
            (self.doc(layout="arrays-a\n"), "does not match"),
            (self.doc(skip=["deploy"]), "a reruns row pins no skip and no context"),
            (self.doc(context={"a": "c" * 64}), "a reruns row pins no skip and no context"),
            (self.doc(layout="arrays-a", skip=[], context={"a": "c" * 64}), "skip must be a non-empty list"),
            (self.doc(layout="arrays-a", skip=["a/b"], context={"a": "c" * 64}), "skip must be a non-empty list"),
            (self.doc(layout="arrays-a", skip=["d", "d"], context={"a": "c" * 64}), "skip must be a non-empty list"),
            (self.doc(layout="arrays-a", skip=[[]], context={"a": "c" * 64}), "skip must be a non-empty list"),
            (self.doc(layout="arrays-a", skip=["d"], context={}), "context must be a non-empty object"),
            (self.doc(layout="arrays-a", skip=["d"], context={"../a": "c" * 64}), "is not a clean relative path"),
            (self.doc(layout="arrays-a", skip=["d"], context={"a/.tape/b": "c" * 64}), "is not a clean relative path"),
            (self.doc(layout="arrays-a", skip=["d"], context={"a": "C" * 64}), "is not a clean relative path"),
            (self.doc(layout="arrays-a", skip=["d"], context={"d/a": "c" * 64}), "lies in a skipped directory"),
            (self.doc(layout=None), "does not match"),
            (self.doc(stage="/pscratch/sd/j/josephrb/../s"), "not a clean absolute path"),
            (self.doc(root="/pscratch/sd/j/josephrb/s/.tape/root"), "not a clean absolute path"),
            (self.doc(root="/pscratch/sd/j/josephrb/t/root"), "is not under the stage"),
            (self.doc(manifest="relative/m.tsv"), "not a clean absolute path"),
            (self.doc(report="/a b/r.json"), "not a clean absolute path"),
            (self.doc(manifest_sha256="A" * 64), "does not match"),
            (self.doc(dest_name="../x"), "does not match"),
            (self.doc(dest_name="a/b"), "does not match"),
            (self.doc(archive_name=".x"), "does not match"),
            (self.doc(repeats="/pscratch/sd/j/josephrb/s/rep.tsv"), "both be given or both be null"),
            (self.doc(cap_bytes=0), "not a positive integer"),
            (self.doc(cap_bytes=True), "not a positive integer"),
            (self.doc(cap_bytes="10"), "not a positive integer"),
            (self.doc(tl={"list": "00:30:00", "copy": "01:00:00"}), "tl must give exactly"),
            (self.doc(tl={"list": "00:00:00", "copy": "01:00:00", "hpss": "02:00:00"}), "is not HH:MM:SS"),
            (self.doc(tl={"list": "0:30:00", "copy": "01:00:00", "hpss": "02:00:00"}), "is not HH:MM:SS"),
            (dict(self.doc(), extra=1), "is not ensemble-copy-specs/1"),
            ({"schema": "x", "classes": {}}, "is not ensemble-copy-specs/1"),
            ({"schema": copy_spec.SCHEMA, "classes": {}}, "no row for class"),
        ]
        for doc, needle in cases:
            with self.subTest(needle=needle):
                with self.assertRaisesRegex(copy_spec.Refuse, re.escape(needle)):
                    copy_spec.row(doc, CLASS)
        r = dict(self.ROW)
        r.pop("tl")
        with self.assertRaisesRegex(copy_spec.Refuse, "keys"):
            copy_spec.row({"schema": copy_spec.SCHEMA, "classes": {CLASS: r}}, CLASS)
        with self.assertRaisesRegex(copy_spec.Refuse, "not a class name"):
            copy_spec.row(self.doc(), "Laterals;x")

    def test_the_cli(self):
        d = Path(tempfile.mkdtemp()).resolve()
        try:
            f = d / "s.json"
            f.write_text(json.dumps(self.doc()))
            p = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "copy_spec.py"), str(f), CLASS,
                                "/pscratch/sd/j/josephrb"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            lines = p.stdout.splitlines()
            self.assertIn("S_dest_name=ensemble-laterals-x", lines)
            self.assertTrue(all(re.match(r"^S_[a-z0-9_]+=[A-Za-z0-9._/:+-]*$", l) for l in lines), lines)
            p = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "copy_spec.py"), str(f), "universes",
                                "/pscratch/sd/j/josephrb"], capture_output=True, text=True)
            self.assertEqual((p.returncode, p.stdout), (2, ""))
            self.assertIn("COPY-SPEC REFUSED: no row for class universes", p.stderr)
        finally:
            shutil.rmtree(d)


class Pins(unittest.TestCase):
    def test_pins_are_current(self):
        p = subprocess.run([sys.executable, "-B", str(HERE / "fill_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_the_login_binds_every_file_a_job_runs(self):
        block = fp.BLOCK.search((HERE / "copy_login.sh").read_text()).group(2)
        rows = [l.split("  ", 1) for l in block.splitlines()]
        self.assertEqual([r[1] for r in rows], fp.BOUND)
        for digest, rel in rows:
            self.assertEqual(digest, sha((REPO / rel).read_bytes()), rel)
        job = (HERE / "sbatch_ensemble_copy.sh").read_text()
        for name in re.findall(r"\$W/\$HERE/([A-Za-z0-9_.-]+)", job):
            self.assertIn(PKG + "/" + name, fp.BOUND, name)

    def test_every_ssh_has_no_config_and_no_control_socket(self):
        src = (HERE / "connect_ensemble_copy.sh").read_text().replace("\\\n", " ")
        calls = [l for l in src.splitlines() if re.search(r'"\$SSH" -', l)]
        self.assertEqual(len(calls), 1, calls)
        for opt in ("-F /dev/null", "-o ControlPath=none", "-o ProxyJump=none", "-o ProxyCommand=none"):
            self.assertIn(opt, calls[0])
        for f in ("copy_login.sh", "copy_fetch.sh", "sbatch_ensemble_copy.sh", "ensemble_hpss.sh"):
            self.assertIsNone(re.search(r"(^|[\s;&|(])(ssh|scp|rsync)\s", (HERE / f).read_text(), re.M), f)

    def test_syntax(self):
        for f in ("copy_login.sh", "copy_fetch.sh", "sbatch_ensemble_copy.sh", "ensemble_hpss.sh", "connect_ensemble_copy.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)


def sub1(src, name, value):
    """Rewrite the one `NAME=...` line of a shell file; fails loudly if there is not exactly one."""
    out, n = re.subn(r"^%s=.*$" % name, lambda m: "%s=%s" % (name, value), src, flags=re.M)
    assert n == 1, "%d %s= lines" % (n, name)
    return out


def literal(f, name):
    """A NAME=value line of a committed shell file, with $P expanded from that file's own P= line."""
    src = (HERE / f).read_text()
    vals = dict(re.findall(r"^([A-Z_]+)=(\S+)", src, re.M))
    return vals[name].replace("$P", vals.get("P", "$P"))


class RealLiterals(unittest.TestCase):
    """The REAL roots the launchers write under (the tests elsewhere replace them) pass the real fence (cov2d's #1922
    review, B1: DEST_PARENT=/global/cfs/cdirs/m3246/josephrb is ABOVE a protected path)."""

    def test_the_roots_pass_the_real_fence(self):
        q = tec.ec.protected_paths()
        roots = {"the job's DEST_PARENT": literal("sbatch_ensemble_copy.sh", "DEST_PARENT"),
                 "the login's CR": literal("copy_login.sh", "CR"), "the fetch's CR": literal("copy_fetch.sh", "CR")}
        self.assertEqual(roots["the login's CR"], roots["the fetch's CR"])
        self.assertEqual(roots["the job's DEST_PARENT"], "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209")
        for what, path in roots.items():
            with self.subTest(what=what):
                tec.ec.fence(path, q, what)                # raises Stop on EQUAL, UNDER or ABOVE
                for klass, mode in ((CLASS, "list"), ("universes", "hpss")):
                    tec.ec.fence("%s/%s/%s" % (path, klass, mode), q, what)

    def test_the_old_parent_is_refused(self):
        with self.assertRaisesRegex(tec.ec.Stop, "is ABOVE protected"):
            tec.ec.fence("/global/cfs/cdirs/m3246/josephrb", tec.ec.protected_paths(), "DEST_PARENT")


class World(tec.Base):
    """The fixture class, a fixture repo (BOUND from this tree; the verifier pinned to the fixture's roster; a class
    row for the fixture in copy-specs.json), pscratch and CFS stand-ins, and the GNU / HPSS stubs."""

    def prepare(self):
        """A hook before the class is verified (the arrays-a job relays the fixture out)."""

    def setUp(self):
        super().setUp()
        self.prepare()
        rc, self.report = self.verify()
        self.assertEqual(rc, 0)
        self.repo = self.d / "repo"
        for rel in fp.BOUND:
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, self.repo / rel)
        roster_rel = Path(v.ROSTER).relative_to(REPO)
        (self.repo / roster_rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.f.roster, self.repo / roster_rel)
        cv = self.repo / fp.BOUND[0]
        assert cv.name == "ensemble_class_verify.py"
        src = cv.read_text()
        cv.write_text(src.replace('ROSTER_SHA = "%s"' % v.ROSTER_SHA, 'ROSTER_SHA = "%s"' % sha(self.f.roster.read_bytes()), 1))
        self.row = {"layout": "reruns", "skip": [], "context": {}, "stage": str(self.f.d), "root": str(self.f.root), "manifest": str(self.f.manifest),
                    "manifest_sha256": sha(self.f.manifest.read_bytes()), "report": str(self.report),
                    "report_sha256": sha(self.report.read_bytes()), "repeats": None, "repeats_sha256": None,
                    "dest_name": "ens-copy-laterals", "cap_bytes": 1 << 40, "hpss_dir": H,
                    "archive_name": "ens-copy-laterals",
                    "tl": {"list": "00:30:00", "copy": "01:00:00", "hpss": "02:00:00"}}
        self.write_specs()
        self.ps = self.d                     # P: the pscratch root, which holds the fixture's stage (copy_spec)
        self.cr = self.ps / "ensemble-copy-20261209"
        self.cfs = self.d / "cfs"
        self.cfs.mkdir(exist_ok=True)
        self.hpss = self.d / "hpss"
        self.hpss.mkdir()
        teh.make_stubs(self.d / "bin")
        gnu_tools(self.d)

    def assert_block_filled(self, filled):
        """No "__" placeholder is left in the filled block, outside the test's own temp root."""
        self.assertNotIn("__", filled_block(filled, self.d))

    def write_specs(self):
        (self.repo / PKG / "copy-specs.json").write_text(
            json.dumps({"schema": copy_spec.SCHEMA, "classes": {CLASS: self.row}}, indent=1) + "\n")

    def bound(self, root):
        return "".join("%s  %s\n" % (sha((root / rel).read_bytes()), rel) for rel in fp.BOUND)

    def env(self, **kw):
        return dict(os.environ, PATH="%s/bin:/usr/bin:/bin:/sbin" % self.d, FAKE_HPSS=str(self.hpss),
                    STUB_PY=sys.executable, **kw)

    # the job script
    def job_script(self):
        src = (HERE / "sbatch_ensemble_copy.sh").read_text()
        src = sub1(src, "PY", sys.executable)
        src = sub1(src, "DEST_PARENT", self.cfs)
        f = self.d / "job.sh"
        f.write_text(src)
        return f

    def deploy(self, mode):
        pw = self.cr / CLASS / mode
        w = pw / "deploy/wrapper"
        shutil.copytree(self.repo, w)
        (pw / "logs").mkdir()
        (pw / "job").mkdir()
        (pw / "bound.sha256").write_text(self.bound(w))
        fake_bin(self.d, "git", 'case "$3" in rev-parse) echo %s;; status) ;; esac' % M)
        return pw

    def job(self, mode, *shas, slurm=True, deploy=True, **env):
        pw = self.deploy(mode) if deploy else self.cr / CLASS / mode
        e = self.env(**env)
        if slurm:
            e["SLURM_JOB_ID"] = "4242"
        p = subprocess.run(["bash", str(self.job_script()), str(pw), M, CLASS, mode, *shas], capture_output=True,
                           text=True, env=e, timeout=300)
        return p.returncode, p.stdout + p.stderr, pw

    def chain(self):
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        lsha = sha((pw / "list.tsv").read_bytes())
        rc, out, pw = self.job("copy", lsha)
        self.assertEqual(rc, 0, out)
        ssha = sha((pw / "COPY.SHA256SUMS").read_bytes())
        return lsha, ssha


class JobArraysA(World):
    """The job's list phase runs the row's layout: the arrays-a fixture PW (root = stage, write-locked, pinned skips
    and context, receipts in the verify dir) lists only under `arrays-a`, and a planted context lookalike refuses."""

    def prepare(self):
        tec.relayout(self)

    def setUp(self):
        super().setUp()
        out = self.f.root / tec.VD / "out"
        out.mkdir()
        rec = {}
        for k, name, src in (("manifest", "class-manifest.tsv", self.f.manifest), ("report", "class-verify.json",
                             self.report), ("repeats", "class-repeats.tsv", self.repeats)):
            shutil.copyfile(src, out / name)
            rec[k], rec[k + "_sha256"] = str(out / name), sha((out / name).read_bytes())
        self.row.update(layout="arrays-a", skip=self.skip, context=self.pins, stage=str(self.f.root),
                        root=str(self.f.root), **rec)
        self.write_specs()

    def tearDown(self):
        tec.unlock_tree(self.f.root)
        super().tearDown()

    def test_the_job_lists_the_arrays_a_pw_and_refuses_a_planted_lookalike(self):
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        kinds = [r[0] for r in tec.ec.parse_list((pw / "list.tsv").read_bytes())]
        self.assertEqual({k: kinds.count(k) for k in set(kinds)},
                         {"evidence": 24, "context": len(tec.CONTEXT), "receipt": 3})
        shutil.rmtree(pw)
        tec.unlock_tree(self.f.root)
        (self.f.root / "tables" / "arrays-a-planted.json").write_text("{}")
        tec.lock_tree(self.f.root, self.skip)
        rc, out, pw = self.job("list")
        self.assertNotEqual(rc, 0, out)
        self.assertIn("CENSUS: tables/arrays-a-planted.json is neither evidence", (pw / "list.err").read_text())


class JobFiles(World):
    """The job's list phase on a `files` row: no receipts are passed, exactly the pinned files of another lane's
    directory are listed, and the copy takes only those; a pinned file at other bytes refuses the list."""

    def setUp(self):
        super().setUp()
        self.stage = self.d / "eav139-b1-run2" / "out"
        self.files = {"bank_v2/cv.npz": b"cv" * 500, "bank_detector_v2/G_0_denom_nd.npy": b"denom",
                      "bank_detector_v2/G_1_denom_nd.npy": b"denom"}
        for rel, body in dict(self.files, **{"bank_v2/other.npy": b"o", "bank_detector_v2/G_0.npy": b"g"}).items():
            (self.stage / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.stage / rel).write_bytes(body)
        self.row.update(layout="files", skip=[], stage=str(self.stage), root=str(self.stage), manifest=None,
                        manifest_sha256=None, report=None, report_sha256=None, dest_name="inputs139-x",
                        context={rel: {"sha256": sha(b), "size": len(b)} for rel, b in self.files.items()})
        self.write_specs()

    def test_list_then_copy_takes_exactly_the_pins(self):
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        self.assertIn("S_layout=files", out)
        rows = tec.ec.parse_list((pw / "list.tsv").read_bytes())
        self.assertEqual(rows, sorted(("context", rel, len(b), sha(b)) for rel, b in self.files.items()))
        lsha = sha((pw / "list.tsv").read_bytes())
        self.assertIn("S_files_list_sha256=%s" % lsha, out)
        self.assertIn("ENS-COPY-LIST %s/list.tsv rows=3 sha256=%s" % (pw, lsha), (pw / "list.out").read_text())
        rc, out, pw = self.job("copy", lsha)
        self.assertEqual(rc, 0, out)
        dest = self.cfs / "inputs139-x"
        got = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())
        self.assertEqual(got, sorted(list(self.files) + ["COPY-RECORD.json", "COPY.SHA256SUMS"]))
        for rel, body in self.files.items():
            self.assertEqual((dest / rel).read_bytes(), body)
        self.assertEqual((pw / "COPY.SHA256SUMS").read_bytes(), (dest / "COPY.SHA256SUMS").read_bytes())

    def test_a_copy_go_naming_any_other_list_refuses(self):                          # read 1 (files) M1
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        rows = tec.ec.parse_list((pw / "list.tsv").read_bytes())
        other = tec.ec.list_text(rows[:-1])              # a valid list, within the cap: not the row's
        (pw / "list.tsv").write_text(other)
        rc, out, cp = self.job("copy", sha(other.encode()))
        self.assertNotEqual(rc, 0, out)
        self.assertIn("is not the files row's canonical list", out)
        self.assertFalse((self.cfs / "inputs139-x").exists())

    def test_a_pinned_file_at_other_bytes_refuses_the_list(self):
        cv = self.stage / "bank_v2" / "cv.npz"
        cv.write_bytes(cv.read_bytes().upper())
        rc, out, pw = self.job("list")
        self.assertNotEqual(rc, 0, out)
        self.assertFalse((pw / "list.tsv").exists())
        self.assertIn("the context file bank_v2/cv.npz is %s, not the row's" % sha(cv.read_bytes()),
                      (pw / "list.err").read_text())


def filled_block(filled, root):
    """The launcher-filled block of a job's ensemble_hpss.sh, with every copy of the test's temp root (the
    fixture's mkdtemp directory, TMPDIR included) removed: mkdtemp's names draw on "_" too, so a random "__" in the
    root is not an unfilled placeholder (hosted record-checks run 49978974711, "enscopy-20___26f")."""
    block = filled.split("# ---- end of the block")[0].split("# ---- filled by the launcher")[1]
    return block.replace(str(root), "")


class Job(World):
    def test_list_copy_hpss_end_to_end(self):
        self.end_to_end()

    def end_to_end(self):
        """list, copy, hpss; returns the hpss job's filled ensemble_hpss.sh (JobUnderscoreRoot reuses it)."""
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        self.assertIn("numpy ", out)
        rows = tec.ec.parse_list((pw / "list.tsv").read_bytes())
        self.assertEqual(len(rows), 20)
        self.assertIn("ENS-COPY-LIST", (pw / "list.out").read_text())
        lsha = sha((pw / "list.tsv").read_bytes())
        rc, out, pw = self.job("copy", lsha)
        self.assertEqual(rc, 0, out)
        dest = self.cfs / "ens-copy-laterals"
        self.assertEqual((pw / "COPY.SHA256SUMS").read_bytes(), (dest / "COPY.SHA256SUMS").read_bytes())
        self.assertEqual((pw / "COPY-RECORD.json").read_bytes(), (dest / "COPY-RECORD.json").read_bytes())
        for kind, rel, size, digest in rows:
            self.assertEqual((dest / rel).read_bytes(), (self.f.d / rel).read_bytes())
        ssha = sha((pw / "COPY.SHA256SUMS").read_bytes())
        self.assertIn("sums_sha256=%s " % ssha, (pw / "copy.out").read_text().splitlines()[-1])
        rc, out, pw = self.job("hpss", lsha, ssha)
        self.assertEqual(rc, 0, out)
        last = (pw / "hpss.out").read_text().strip().splitlines()[-1]
        archive = self.hpss / H.lstrip("/") / "ens-copy-laterals.tar"
        self.assertEqual(last, "ENS-HPSS DONE archive=%s/ens-copy-laterals.tar stream_sha256=%s" % (H, sha(archive.read_bytes())))
        filled = (pw / "job/ensemble_hpss.sh").read_text()
        self.assert_block_filled(filled)
        self.assertIn("LANE=%s/lane\n" % pw, filled)
        return filled

    def test_the_deploy_and_argument_refusals(self):
        cases = [
            (dict(mode="list", shas=("a" * 64,)), "usage: <PW> <M> <class> list"),
            (dict(mode="copy", shas=()), "usage: <PW> <M> <class> copy"),
            (dict(mode="hpss", shas=("a" * 64,)), "usage: <PW> <M> <class> hpss"),
            (dict(mode="copy", shas=("A" * 64,)), "the list sha256 is not 64 hex"),
            (dict(mode="list", shas=(), slurm=False), "not inside a Slurm job"),
        ]
        for kw, needle in cases:
            with self.subTest(needle=needle):
                rc, out, pw = self.job(kw["mode"], *kw["shas"], slurm=kw.get("slurm", True))
                self.assertEqual(rc, 2, out)
                self.assertIn("STOP " + needle, out)
                shutil.rmtree(pw)

    def test_pw_must_be_the_phases_own_directory(self):
        pw = self.deploy("list")
        e = self.env(SLURM_JOB_ID="1")
        p = subprocess.run(["bash", str(self.job_script()), str(pw), M, CLASS, "copy", "a" * 64], capture_output=True,
                           text=True, env=e, timeout=60)
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertIn("STOP PW %s is not <root>/%s/copy" % (pw, CLASS), p.stdout)

    def test_a_changed_bound_blob_or_unclean_wrapper_refuses(self):
        pw = self.deploy("list")
        with open(pw / "deploy/wrapper" / PKG / "ensemble_copy.py", "a") as fh:
            fh.write("# changed\n")
        rc, out, _ = self.job("list", deploy=False)
        self.assertEqual(rc, 2, out)
        self.assertIn("STOP bound blobs differ", out)
        self.assertFalse((pw / "list.tsv").exists())
        shutil.rmtree(pw)
        pw = self.deploy("list")
        fake_bin(self.d, "git", 'case "$3" in rev-parse) echo %s;; status) echo " M x";; esac' % M)
        rc, out, _ = self.job("list", deploy=False)
        self.assertIn("STOP the wrapper is not clean at M", out)

    def test_an_unsafe_spec_value_never_reaches_eval(self):
        self.row["dest_name"] = "x$(touch /tmp/pwned)"
        self.write_specs()
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 2, out)
        self.assertIn("STOP the class row (copy_spec.py)", out)

    def test_the_copy_creates_dest_parent_once_when_absent(self):
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        shutil.rmtree(self.cfs)                              # absent: one mkdir (its parent exists)
        rc, out, pw = self.job("copy", lsha)
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.cfs / "ens-copy-laterals" / "COPY.SHA256SUMS").exists())

    def test_the_copy_refuses_a_list_not_at_the_gos_sha(self):
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        rc, out, pw = self.job("copy", "0" * 64)       # ensemble_copy.py's --expect-list-sha256 refuses (s7.3: the
        self.assertEqual(rc, 9, out)                       # shell no longer pre-hashes the list by path)
        self.assertIn("ENS-COPY FAIL LIST: ", out)
        self.assertIn(", not " + "0" * 64, out)
        self.assertEqual(list(self.cfs.iterdir()), [])

    def test_a_failed_copy_leaves_no_record_on_pscratch(self):
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        (self.cfs / "ens-copy-laterals").mkdir()                # the CFS destination exists: the copy refuses
        rc, out, pw = self.job("copy", lsha)
        self.assertEqual(rc, 9, out)
        self.assertIn("ENS-COPY FAIL", (pw / "copy.out").read_text())
        self.assertFalse((pw / "COPY.SHA256SUMS").exists())

    def test_the_hpss_job_refuses_shas_not_the_phases(self):
        lsha, ssha = self.chain()
        rc, out, pw = self.job("hpss", lsha, "0" * 64)
        self.assertEqual(rc, 2, out)
        self.assertIn("COPY.SHA256SUMS is %s, not the GO's %s" % (ssha, "0" * 64), out)
        shutil.rmtree(pw)
        rc, out, pw = self.job("hpss", "1" * 64, ssha)
        self.assertEqual(rc, 2, out)
        self.assertIn("not the GO's " + "1" * 64, out)
        self.assertFalse((self.hpss / H.lstrip("/")).exists())

    def test_a_failed_archive_is_the_jobs_rc(self):
        lsha, ssha = self.chain()
        rc, out, pw = self.job("hpss", lsha, ssha, STUB_HV_FAIL="1")
        self.assertEqual(rc, 1, out)
        self.assertIn("ENS-HPSS FAIL", out)


class JobUnderscoreRoot(World):
    """Job's end-to-end chain with a temp root that holds "__" on every run, so the "__" check is deterministic: the
    filled block passes, and one placeholder left unfilled still fails it (Job's other tests are not repeated)."""

    def setUp(self):
        real = tempfile.mkdtemp

        def mkdtemp(*a, **k):
            if k.get("prefix") == "enscopy-":
                k["prefix"] = "enscopy-__-"
            return real(*a, **k)
        with mock.patch.object(tempfile, "mkdtemp", mkdtemp):
            super().setUp()

    def test_list_copy_hpss_end_to_end(self):
        self.assertIn("__", self.d.name)
        filled = Job.end_to_end(self)
        block = filled.split("# ---- end of the block")[0].split("# ---- filled by the launcher")[1]
        self.assertIn("__", block)                 # the root really reaches the block (DEST, LIST, LANE, CODE)
        m = re.search(r"^COPY_PY_SHA=[0-9a-f]{64}$", filled, re.M)
        self.assertIsNotNone(m)
        unfilled = filled.replace(m.group(0), "COPY_PY_SHA=__COPY_PY_SHA__", 1)
        with self.assertRaises(AssertionError):
            self.assert_block_filled(unfilled)


class LoginWorld(World):
    def setUp(self):
        super().setUp()
        src = (HERE / "copy_login.sh").read_text()
        src = sub1(sub1(sub1(src, "P", self.ps), "PYL", sys.executable), "PAUSE", "0")
        src = fp.BLOCK.sub(lambda m: m.group(1) + self.bound(self.repo) + m.group(3), src, count=1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        self.log = self.d / "calls.log"
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$(dirname "$4")" && cp -R {self.repo} "$4"; exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.git-head" ;;
  rev-parse) cat "$dir/.git-head" ;;
  status) ;;
esac''')
        q = self.d / "queue"                 # the fake controller's queue: 'id|name|state|workdir' rows
        # squeue: the preflight (--me) sees T_QUEUED only; the cancel's look (%Z) sees the queue file plus T_OTHER
        fake_bin(self.d, "squeue", f'''echo "squeue $*" >> {log}; echo "squeue-env SQUEUE_STATES=${{SQUEUE_STATES-unset}}" >> {log}
case "$*" in
  *%Z*) n=$(( $(cat {self.d}/looks 2>/dev/null || echo 0) + 1 )); echo $n > {self.d}/looks
        [ -n "${{T_LOOK_RC:-}}" ] && exit 1; [ -n "${{T_LOOK_RC_FROM:-}}" ] && [ $n -ge "$T_LOOK_RC_FROM" ] && exit 1
        [ -n "${{T_HIDE_FIRST:-}}" ] && [ $n = 1 ] && exit 0
        cat {q} 2>/dev/null; [ -n "${{T_OTHER:-}}" ] && echo "$T_OTHER"; exit 0 ;;
  *) [ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit ${{T_SQ_RC:-0}} ;;
esac''')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV2D:-}}" ] && echo "9|cov2d_x|RUNNING"; exit ${{T_SA_RC:-0}}')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        # sbatch: records the job name and --chdir; queues the job (T_SBQ=0: not queued); prints T_SBOUT (default the
        # id); exits T_SBRC
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}; case " $* " in *" -q xfer "*) case " $* " in *" -C cron "*) ;; *) echo "sbatch: error: No architecture specified, cannot estimate job costs." >&2; echo "sbatch: error: Batch job submission failed: Unspecified error" >&2; exit 1;; esac;; esac; [ -n "${{T_SBFAIL:-}}" ] && exit 1
k=; for a; do case "$k" in -J) echo "$a" > {self.d}/jobname ;; --chdir) echo "$a" > {self.d}/chdir ;; esac; k=$a; done
[ "${{T_SBQ:-1}}" = 1 ] && echo "555|$(cat {self.d}/jobname)|PENDING|$(cat {self.d}/chdir)" >> {q}
echo "${{T_SBOUT-555}}"; exit ${{T_SBRC:-0}}''')
        # scontrol prints ONE held record like Slurm's; T_REC_* override a field, T_REC_FIRST is a line before it,
        # T_REC_EXTRA a line after it; T_SHOW_RC / T_REL_RC fail the show / the release
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
if [ "$1" = show ]; then
  [ -n "${{T_SHOW_RC:-}}" ] && exit 1
  jn=$(cat {self.d}/jobname 2>/dev/null); wd=$(cat {self.d}/chdir 2>/dev/null)
  [ -n "${{T_REC_FIRST:-}}" ] && echo "$T_REC_FIRST"
  echo "JobId=${{T_REC_ID:-$3}} JobName=${{T_REC_NAME:-$jn}}"
  echo "   UserId=josephrb(1) GroupId=x(1) MCS_label=N/A"
  echo "   Priority=0 Nice=0 Account=${{T_REC_ACCOUNT:-m3246}} QOS=${{T_REC_QOS:-xfer}}"
  echo "   JobState=${{T_REC_STATE:-PENDING}} Reason=${{T_REC_REASON:-JobHeldUser}} Dependency=(null)"
  echo "   RunTime=00:00:00 TimeLimit=${{T_TL:-$T_WANT}} TimeMin=N/A"
  echo "   Partition=cron AllocNode:Sid=login01:1"
  echo "   NumNodes=${{T_REC_NODES:-1}} NumCPUs=1 NumTasks=1 CPUs/Task=1 ReqB:S:C:T=0:0:*:*"
  echo "   Licenses=${{T_REC_LIC-scratch:1}} Network=(null)"
  [ -n "${{T_REC_ADMIN:-}}" ] && echo "   $T_REC_ADMIN"
  echo "   Command=/x/job/sbatch_ensemble_copy.sh"
  echo "   WorkDir=${{T_REC_WD:-$wd}}"
  [ -n "${{T_REC_EXTRA:-}}" ] && echo "   $T_REC_EXTRA"
  exit 0
fi
if [ "$1" = release ]; then [ -n "${{T_TEEDIE:-}}" ] && sleep 1; exit ${{T_REL_RC:-0}}; fi
exit 0''')
        # scancel <ids>: marks them CANCELLED in the queue (T_SC_RC: fails, nothing changes); -M: logged only
        fake_bin(self.d, "scancel", f'''echo "scancel $*" >> {log}; echo "scancel-env SCANCEL_STATE=${{SCANCEL_STATE-unset}}" >> {log}
[ -n "${{T_SC_RC:-}}" ] && exit $T_SC_RC
[ "$1" = -M ] && exit 0
for id; do [ -f {q} ] && awk -F'|' -v OFS='|' -v i="$id" '$1 == i {{$3 = "CANCELLED"}} 1' {q} > {q}.n && mv {q}.n {q}; done
exit 0''')
        # tee: T_TEEFAIL drains, then fails; T_TEEDIE relays until the parsed record, then dies without draining
        fake_bin(self.d, "tee", '''if [ -n "${T_TEEFAIL:-}" ]; then cat > /dev/null; exit 3; fi
if [ -n "${T_TEEDIE:-}" ]; then
  while IFS= read -r l; do printf '%s\\n' "$l"; printf '%s\\n' "$l" >> "$2"; case "$l" in "record parsed:"*) exit 3 ;; esac; done
  exit 0
fi
exec /usr/bin/tee "$@"''')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "timeout", f'''if [ "$1" = -k ]; then echo "timeout -k $2 $3 $4" >> {log}; shift 3
else echo "timeout $1 $2" >> {log}; shift; fi; exec "$@"''')   # coreutils' timeout, logged

    def go(self, *args, want="00:30:00", **env):
        e = self.env(T_WANT=want, **env)
        e.pop("SLURM_JOB_ID", None)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def sbatch_lines(self):
        return [l for l in self.calls().splitlines() if l.startswith("sbatch")]


class Login(LoginWorld):
    def test_the_list_phase_submits_one_xfer_job(self):
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED list=555", r.stdout)
        sb = self.sbatch_lines()
        self.assertEqual(len(sb), 1)
        pw = self.cr / CLASS / "list"
        self.assertEqual(sb[0], "sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue -t 00:30:00 -J enscopy_list "
                                "--chdir %s -o %s/logs/%%x_%%j.out %s/job/sbatch_ensemble_copy.sh %s %s %s list" % (pw, pw, pw, pw, M, CLASS))
        self.assertEqual((pw / "list.jobid").read_text(), "555\n")
        self.assertEqual((pw / "job/sbatch_ensemble_copy.sh").read_bytes(),
                         (self.repo / PKG / "sbatch_ensemble_copy.sh").read_bytes())
        self.assertNotIn("cfs", self.calls().lower())

    def test_copy_and_hpss_need_the_earlier_phases_at_the_gos_shas(self):
        lsha = "a" * 64
        r = self.go(M, CLASS, "copy", lsha, want="01:00:00")
        self.assertEqual(r.returncode, 2)
        self.assertIn("/list is not a directory", r.stdout)
        (self.cr / CLASS / "list").mkdir(parents=True)
        (self.cr / CLASS / "list/list.tsv").write_text("x\n")
        r = self.go(M, CLASS, "copy", lsha, want="01:00:00")
        self.assertIn("list.tsv is %s, not the GO's %s" % (sha(b"x\n"), lsha), r.stdout)
        lsha = sha(b"x\n")
        r = self.go(M, CLASS, "copy", lsha, want="01:00:00")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(self.sbatch_lines()[-1].endswith(" copy " + lsha))
        self.assertIn("-t 01:00:00 -J enscopy_copy", self.sbatch_lines()[-1])
        # hpss: the copy phase's COPY.SHA256SUMS at the GO's sha, and its copy.out ending DONE at that sha
        sums = b"s\n"
        cp = self.cr / CLASS / "copy"
        (cp / "COPY.SHA256SUMS").write_bytes(sums)
        (cp / "copy.out").write_text("ENS-COPY FAIL x\n")
        r = self.go(M, CLASS, "hpss", lsha, sha(sums), want="02:00:00")
        self.assertIn("did not end DONE at", r.stdout)
        (cp / "copy.out").unlink()
        (cp / "copy.out").write_text("ENS-COPY DONE files=1 bytes=1 sums_sha256=%s atime_moved=0\n" % sha(sums))
        r = self.go(M, CLASS, "hpss", lsha, "b" * 64, want="02:00:00")
        self.assertIn("COPY.SHA256SUMS is %s, not the GO's" % sha(sums), r.stdout)
        r = self.go(M, CLASS, "hpss", lsha, sha(sums), want="02:00:00")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(self.sbatch_lines()[-1].endswith(" hpss %s %s" % (lsha, sha(sums))))
        self.assertEqual(len(self.sbatch_lines()), 2)

    def test_gates(self):
        for args in ((M, CLASS, "list", "a" * 64), ("abc", CLASS, "list"), (M, "Bad", "list"), (M, CLASS, "copy"),
                     (M, CLASS, "copy", "Z" * 64), (M, CLASS, "fetch"), (M, CLASS, "hpss", "a" * 64, "B" * 64)):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, 2, r.stdout)
        for env in ({"T_QUEUED": "enscopy_hpss"}, {"T_SQ_RC": "1"}, {"T_SA_RC": "1"}, {"T_COV2D": "1"},
                    {"T_KB": "21474836000"}, {"T_TL": "00:10:00"}, {"T_SBFAIL": "1"}):
            with self.subTest(env=env):
                r = self.go(M, CLASS, "list", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("STOP", r.stdout)
                shutil.rmtree(self.cr / CLASS / "list", ignore_errors=True)
        self.assertEqual([l for l in self.sbatch_lines()], ["sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH "
                          "--no-requeue -t 00:30:00 -J enscopy_list --chdir %s -o %s/logs/%%x_%%j.out %s/job/sbatch_ensemble_copy.sh "
                          "%s %s %s list" % ((self.cr / CLASS / "list",) * 4 + (M, CLASS))] * 2)
        self.assertIn("scancel 555", self.calls())                    # the time limit read back wrong: cancelled
        (self.cr / CLASS / "list").mkdir(parents=True)
        n0 = len(self.calls())
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP %s exists" % (self.cr / CLASS / "list"), r.stdout)
        self.assertEqual(self.calls()[n0:], "")                              # refused before any Slurm or git call

    def test_a_job_script_copy_that_is_not_the_bound_one_refuses(self):
        fake_bin(self.d, "cp", '/bin/cp "$@" && case "${@: -1}" in */job/sbatch_ensemble_copy.sh) printf x >> "${@: -1}";; esac')
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP the job script copy is not the bound one", r.stdout)
        self.assertEqual(self.sbatch_lines(), [])

    def test_a_changed_bound_blob_or_missing_row_refuses_before_sbatch(self):
        (self.repo / PKG / "copy_spec.py").write_text("# changed\n")
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP bound blobs differ", r.stdout)
        self.assertEqual(self.sbatch_lines(), [])
        shutil.copyfile(REPO / PKG / "copy_spec.py", self.repo / PKG / "copy_spec.py")
        self.assertFalse((self.cr / CLASS / "list").exists())                # D01: set aside, not left to block a retry
        self.assertEqual(len(list((self.cr / CLASS).glob("list.stopped-*"))), 1)
        r = self.go(M, "universes", "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP the class row (copy_spec.py)", r.stdout)
        self.assertEqual(self.sbatch_lines(), [])


class LoginJobGates(LoginWorld):
    """Parity notes N1 (no Slurm input variable), N3 (--hold, the parsed jobcheck, then release) and N4 (the cancel),
    and revision read 1's findings B1-B8 (each named in its test)."""

    def lines(self, prefix):
        return [l for l in self.calls().splitlines() if l.startswith(prefix) and not l.startswith(prefix + "-env")]

    def queue(self):
        f = self.d / "queue"
        return f.read_text() if f.exists() else ""

    def again(self):
        shutil.rmtree(self.cr / CLASS / "list", ignore_errors=True)
        self.log.unlink(missing_ok=True)
        (self.d / "queue").unlink(missing_ok=True)

    def test_a_good_submit_is_held_checked_released_then_delivered_and_never_cancelled(self):
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pw = self.cr / CLASS / "list"
        self.assertIn("record parsed: JobId=555 JobState=PENDING Reason=JobHeldUser JobName=enscopy_list Account=m3246 "
                      "QOS=xfer TimeLimit=00:30:00 NumNodes=1 WorkDir=%s Licenses=scratch:1" % pw, r.stdout)
        self.assertIn("Licenses=scratch:1", r.stdout)
        seq = [l.split()[0] + " " + l.split()[1] for l in self.calls().splitlines()
               if l.split()[0] in ("sbatch", "scontrol", "scancel")]
        self.assertEqual(seq, ["sbatch --parsable", "scontrol show", "scontrol release"])
        sb = self.lines("sbatch")[0].split()
        self.assertIn("--hold", sb)
        self.assertEqual(sb[sb.index("--chdir") + 1], str(pw))                       # B7
        self.assertEqual(self.lines("scancel"), [])
        # B8: the tee drained (rc 0), then SUBMITTED straight to the connection, last; and appended to login.log
        out = r.stdout.rstrip("\n").split("\n")
        self.assertEqual(out[-2:], ["RELAYED tee_rc=0", "SUBMITTED list=555"])
        self.assertIn("SUBMITTED list=555", (pw / "logs/login.log").read_text())
        self.assertEqual(self.lines("timeout"), ["timeout -k 5 20 squeue", "timeout -k 5 60 sacct",       # B5
                                                 "timeout -k 5 60 sbatch", "timeout -k 5 20 scontrol",
                                                 "timeout -k 5 20 scontrol"])

    def test_a_dead_log_tee_still_delivers_the_receipt_and_keeps_the_job(self):
        r = self.go(M, CLASS, "list", T_TEEFAIL="1")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("RELAYED tee_rc=3", r.stdout)
        self.assertIn("SUBMITTED list=555", r.stdout)
        self.assertIn("AFTER SUBMITTED: the job stays queued", r.stdout)
        self.assertEqual(self.lines("scancel"), [])

    def test_a_slurm_input_variable_refuses_before_any_slurm_call(self):
        for v in ("SBATCH_PARTITION", "SBATCH_EXPORT", "SALLOC_ACCOUNT", "SRUN_CPUS_PER_TASK", "SLURM_JOB_ID",
                  "SLURM_CLUSTERS", "SLURM_CONF", "SLURM_HINT"):
            with self.subTest(v=v):
                e = self.env(T_WANT="00:30:00", **{v: "x"})
                r = subprocess.run(["bash", str(self.script), M, CLASS, "list"], capture_output=True, text=True, env=e,
                                   timeout=120)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("STOP Slurm input variables in the login environment: " + v, r.stdout)
                self.assertEqual(self.calls(), "")
                self.assertFalse((self.cr / CLASS / "list").exists())

    def test_the_query_clients_settings_are_removed_and_shown(self):                   # B1
        r = self.go(M, CLASS, "list", SQUEUE_STATES="RUNNING", SCANCEL_STATE="RUNNING", SACCT_FORMAT="x",
                    SLURM_TIME_FORMAT="relative")
        self.assertEqual(r.returncode, 0, r.stdout)
        for v in ("SQUEUE_STATES", "SCANCEL_STATE", "SACCT_FORMAT", "SLURM_TIME_FORMAT"):
            self.assertIn("login env: %s unset (a Slurm client setting)" % v, r.stdout)
        self.assertEqual(set(self.lines("squeue-env")), {"squeue-env SQUEUE_STATES=unset"})
        self.again()                                     # and the cancel's scancel runs without SCANCEL_STATE (r2)
        r = self.go(M, CLASS, "list", SCANCEL_STATE="RUNNING", T_REC_QOS="debug")
        self.assertEqual(self.lines("scancel"), ["scancel 555"])
        self.assertEqual([l for l in self.calls().splitlines() if l.startswith("scancel-env")],
                         ["scancel-env SCANCEL_STATE=unset"])

    def test_python_variables_are_shown_not_refused(self):
        r = self.go(M, CLASS, "list", PYTHONPATH="/opt/nersc/pymon")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("env PYTHONPATH is set (ignored: every python here runs -I)", r.stdout)

    def test_a_record_that_is_not_the_requested_held_job_is_cancelled_unreleased(self):
        for env in ({"T_REC_NAME": "enscopy_copy"}, {"T_REC_ACCOUNT": "m3246_g"}, {"T_REC_QOS": "debug"},
                    {"T_TL": "00:10:00"}, {"T_REC_STATE": "RUNNING"}, {"T_REC_REASON": "Priority"},
                    {"T_REC_NODES": "2"}, {"T_REC_ID": "556"}, {"T_REC_EXTRA": "ArrayJobId=9"},
                    {"T_REC_EXTRA": "ArrayTaskId=1"}, {"T_REC_EXTRA": "JobName=enscopy_list"},
                    {"T_REC_EXTRA": "Priority=1 Comment=QOS=xfer"}, {"T_REC_EXTRA": "WorkDir=/y"},
                    {"T_REC_EXTRA": "Comment=a", "T_REC_ADMIN": "Comment=b"},             # a free line twice
                    {"T_REC_LIC": "u2:1,hpss:1"}, {"T_REC_LIC": "(null)"}, {"T_REC_LIC": "scratch:0"},
                    {"T_REC_EXTRA": "Licenses=scratch:1"},
                    {"T_REC_NAME": "enscopy_list Account=m3246"},
                    {"T_REC_FIRST": "Diagnostic=bad"},                                       # B6: no header first
                    {"T_REC_FIRST": "Diagnostic=bad JobId=555"},                             # B6: JobId elsewhere
                    {"T_REC_EXTRA": "JobId=555 JobName=enscopy_list"},                       # B6: two records
                    {"T_REC_WD": "/elsewhere"}):                                             # B7: not the PW
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("STOP job 555's parsed record is not the requested held xfer job", r.stdout)
                self.assertEqual(self.lines("scontrol release"), [])
                self.assertEqual(self.lines("scancel"), ["scancel 555"])
                self.assertIn("cancelled ids=[555] names=[enscopy_list] routed=[]", r.stdout)
                self.assertNotIn("SUBMITTED", r.stdout)

    def test_nerscs_real_xfer_record_fields_pass(self):
        # cov2d's raw `scontrol show job -o 63018083` (the copy job, 2026-12-11): Slurm lower-cases the requested
        # SCRATCH and adds u2 and hpss; the AdminComment JSON prints on a line of its own; a Comment may hold "QOS="
        admin = ('AdminComment={"jobAccount":"m3246","jobQos":"xfer","licenses":"scratch:1,u2:1,hpss:1",'
                 '"qos":"xfer","partition":"cron"}')
        for env in ({"T_REC_LIC": "scratch:1,u2:1,hpss:1", "T_REC_ADMIN": admin},
                    {"T_REC_LIC": "SCRATCH:1"}, {"T_REC_EXTRA": "Comment=QOS=debug JobName=x Account=y"}):
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", **env)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertIn("SUBMITTED list=555", r.stdout)
                self.assertIn("QOS=xfer TimeLimit=00:30:00", r.stdout)
                self.assertEqual(self.lines("scancel"), [])

    def test_a_failed_show_is_cancelled(self):
        r = self.go(M, CLASS, "list", T_SHOW_RC="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP scontrol show 555", r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])

    def test_a_cluster_routed_id_is_cancelled_on_its_cluster(self):                    # B4
        r = self.go(M, CLASS, "list", T_SBOUT="555;perlmutter", T_SBQ="0")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("a cluster-routed job (scancel -M on its cluster: see the cancel line; never released)", r.stdout)
        self.assertIn("routed=[555;perlmutter]", r.stdout)
        self.assertEqual(self.lines("scontrol"), [])
        self.assertEqual(self.lines("scancel"), ["scancel -M perlmutter 555"])

    def test_an_id_printed_before_a_failed_sbatch_is_cancelled(self):                  # B3
        # the job is not visible on either look (T_SBQ=0), so only the armed id can cancel it
        r = self.go(M, CLASS, "list", T_SBRC="124", T_SBQ="0")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP sbatch rc 124, printed [555]", r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])
        self.assertIn("scancelled=[555]", r.stdout)

    def test_a_job_queued_without_a_printed_id_is_found_by_this_pws_workdir(self):      # B2, B3
        other = "777|enscopy_list|PENDING|/pscratch/other-class/list"
        for env in ({"T_SBOUT": "", "T_SBRC": "124"}, {"T_SBOUT": "sbatch: error: x"}):
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", T_OTHER=other, **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(self.lines("scancel"), ["scancel 555"])         # this PW's job, never 777
                self.assertIn("555|enscopy_list|CANCELLED|", self.queue())
                self.assertEqual(self.lines("scontrol"), [])

    def test_nothing_queued_after_a_failed_sbatch_cancels_nothing(self):
        for env in ({"T_SBFAIL": "1"}, {"T_SBOUT": "", "T_SBQ": "0", "T_SBRC": "1"}):
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", T_OTHER="777|enscopy_list|PENDING|/elsewhere", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(self.lines("scancel"), [])
                self.assertIn("cancelled ids=[] names=[enscopy_list]", r.stdout)
                self.assertEqual(len(self.lines("squeue -u josephrb")), 2)               # the first and second look

    def test_a_failed_release_or_cancel_or_look_is_reported(self):
        r = self.go(M, CLASS, "list", T_REL_RC="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP release 555", r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])
        self.again()
        r = self.go(M, CLASS, "list", T_REC_QOS="debug", T_SC_RC="1")
        self.assertIn("CANCEL FAILED ids=[555] names=[enscopy_list] routed=[] scancelled=[555] second look=[555] "
                      "rescancel rc=1", r.stdout)
        self.assertIn("check squeue by hand", r.stdout)
        self.assertIn("CANCEL FAILED", (self.cr / CLASS / "list/logs/cancel.log").read_text())
        self.assertEqual(self.lines("scancel"), ["scancel 555", "scancel 555"])          # and once more on the look
        self.again()
        r = self.go(M, CLASS, "list", T_REC_QOS="debug", T_LOOK_RC="1")
        self.assertIn("CANCEL FAILED ids=[555]", r.stdout)
        self.assertIn("queue after=[(squeue failed)]", r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])                        # the armed id regardless

    def test_a_name_row_with_a_bar_in_its_workdir_is_not_this_pws(self):             # read 2, B2
        pw = self.cr / CLASS / "list"
        r = self.go(M, CLASS, "list", T_SBOUT="", T_SBRC="124", T_SBQ="0",
                    T_OTHER="777|enscopy_list|PENDING|%s|archive" % pw)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.lines("scancel"), [])

    def test_an_id_found_then_lost_to_a_failed_look_is_still_reported(self):         # read 2
        r = self.go(M, CLASS, "list", T_SBOUT="", T_SBRC="124", T_SC_RC="1", T_LOOK_RC_FROM="2")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])
        self.assertIn("CANCEL FAILED ids=[] names=[enscopy_list] routed=[] scancelled=[555]", r.stdout)
        self.assertIn("scancelled=[555]", (self.cr / CLASS / "list/logs/cancel.log").read_text())

    def test_a_job_seen_only_on_the_second_look_is_cancelled_and_reported(self):     # read 2 NOTE
        r = self.go(M, CLASS, "list", T_SBOUT="", T_SBRC="124", T_HIDE_FIRST="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])
        self.assertIn("555|enscopy_list|CANCELLED|", self.queue())
        self.assertIn("CANCEL FAILED ids=[] names=[enscopy_list] routed=[] scancelled=[] second look=[555] "
                      "rescancel rc=0", r.stdout)

    def test_a_tee_that_dies_after_the_record_never_cancels_the_released_job(self):   # read 2
        r = self.go(M, CLASS, "list", T_TEEDIE="1")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertEqual(self.lines("scancel"), [])
        self.assertEqual(self.lines("scontrol release"), ["scontrol release 555"])
        self.assertIn("RELAYED tee_rc=3", r.stdout)
        self.assertIn("SUBMITTED list=555", r.stdout)

    def test_a_record_extended_past_a_blank_line_is_refused(self):                   # read 2, B6
        r = self.go(M, CLASS, "list", T_REC_EXTRA="\n   Comment=x")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP job 555's parsed record is not the requested held xfer job", r.stdout)
        self.assertEqual(self.lines("scancel"), ["scancel 555"])

    def test_every_slurm_call_on_a_refusal_runs_under_timeout(self):
        r = self.go(M, CLASS, "list", T_REC_QOS="debug")
        self.assertEqual(self.lines("timeout"), ["timeout -k 5 20 squeue", "timeout -k 5 60 sacct",
                                                 "timeout -k 5 60 sbatch", "timeout -k 5 20 scontrol",
                                                 "timeout -k 5 20 squeue", "timeout -k 5 20 scancel",
                                                 "timeout -k 5 20 squeue"])


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("enscopy-conn-")).resolve()
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("copy_login.sh", "copy_fetch.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_ensemble_copy.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, val in dict(SSH="%s/bin/ssh" % self.d, PMSET="%s/bin/pmset" % self.d, LOCK="%s/window.lock" % self.d,
                           CERT="%s/cert.pub" % self.d, OUTROOT="%s/out" % self.d, CAFF='""',
                           SNAPROOT="%s/priv/snap" % self.d).items():
            blk, n = re.subn(r"^%s=.*$" % k, lambda m: "%s=%s" % (k, val), blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_ensemble_copy.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", 'printf "%%s\\n" "$*" >> %s/ssh.log; cat > %s/stdin; exit ${T_RC:-0}' % (self.d, self.d))
        self.sha = sha((self.pkg / "connect_ensemble_copy.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH="%s/bin:%s" % (self.d, os.environ["PATH"]), **env)
        return subprocess.run(["bash", str(self.pkg / "connect_ensemble_copy.sh"), *args], capture_output=True,
                              text=True, env=e, timeout=60)

    def test_gates(self):
        t, a, b = "ACK-COV2D-T1", "a" * 64, "b" * 64
        bad = [(("0" * 64, t, "submit", M, CLASS, "list"), 3), ((self.sha, "nope", "submit", M, CLASS, "list"), 2),
               ((self.sha, "ACK-COV2D-T2", "submit", M, CLASS, "list"), 3), ((self.sha, t, "submit", "abc", CLASS, "list"), 2),
               ((self.sha, t, "submit", M, "Bad", "list"), 2), ((self.sha, t, "submit", M, CLASS, "list", a), 2),
               ((self.sha, t, "submit", M, CLASS, "copy"), 2), ((self.sha, t, "submit", M, CLASS, "copy", "x"), 2),
               ((self.sha, t, "submit", M, CLASS, "hpss", a), 2), ((self.sha, t, "submit", M, CLASS, "hpss", a, "x"), 2),
               ((self.sha, t, "submit", M, CLASS, "hpss", "x", b), 2), ((self.sha, t, "submit", M, CLASS, "nope"), 2),
               ((self.sha, t, "fetch", CLASS), 2), ((self.sha, t, "fetch", CLASS, "nope"), 2),
               ((self.sha, t, "fetch", "Bad", "list"), 2), ((self.sha, t, "other"), 2)]
        for args, rc in bad:
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, rc)
        r = self.go(self.sha, t, "submit", M, CLASS, "list", T_CERT="1000")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("REFUSED: the NERSC cert has", r.stdout)
        self.assertFalse((self.d / "out").exists())                          # refused before any OUT exists
        for args in (("submit", M, CLASS, "list"), ("submit", M, CLASS, "copy", a), ("submit", M, CLASS, "hpss", a, b),
                     ("fetch", CLASS, "copy")):
            r = self.go(self.sha, t, *args, "--check-only")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("check-only: no connect made", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "copy_login.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, t, "submit", M, CLASS, "list", "--check-only").returncode, 3)
        fts.refuse_power(self.d, lambda: fake_bin(self.d, "pmset", "echo \"Now drawing from 'Battery Power'\""))
        self.assertEqual(self.go(self.sha, t, "fetch", CLASS, "list").returncode, 3)

    def test_sends_the_pinned_script_with_the_pinned_command(self):
        t, a, b = "ACK-COV2D-T1", "a" * 64, "b" * 64
        for args, tail in ((("submit", M, CLASS, "list"), "bash -s %s %s list" % (M, CLASS)),
                           (("submit", M, CLASS, "hpss", a, b), "bash -s %s %s hpss %s %s" % (M, CLASS, a, b)),
                           (("fetch", CLASS, "copy"), "bash -s fetch %s copy" % CLASS)):
            with self.subTest(args=args):
                r = self.go(self.sha, t, *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.startswith("-F /dev/null -T -o ControlPath=none "), line)
                self.assertIn("-o ProxyJump=none -o ProxyCommand=none", line)
                self.assertTrue(line.endswith("saul.nersc.gov exec timeout -k 10 %d nice -n 19 %s"
                                              % (1500 if args[0] == "submit" else 900, tail)), line)
                want = "copy_login.sh" if args[0] == "submit" else "copy_fetch.sh"
                self.assertEqual((self.d / "stdin").read_bytes(), (HERE / want).read_bytes())
                self.assertEqual(os.listdir(self.d / "priv/snap"), [])
                time.sleep(1.1)
        outs = sorted(p.name.rsplit("-", 1)[0] for p in (self.d / "out").iterdir())
        self.assertEqual(outs, ["laterals-copy-fetch", "laterals-hpss-submit", "laterals-list-submit"])


class FetchWorld(World):
    def setUp(self):
        super().setUp()
        src = (HERE / "copy_fetch.sh").read_text()
        self.script = self.d / "fetch.sh"
        self.script.write_text(sub1(src, "CR", self.cr))
        fake_bin(self.d, "sacct", 'echo "JobID|JobName|State"; echo "$2|enscopy_copy|COMPLETED"; exit ${T_SA_RC:-0}')
        fake_bin(self.d, "hostname", "echo login01")

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=self.env(**env),
                              timeout=60)


class Fetch(FetchWorld):
    def test_prints_the_phase_and_a_manifest_without_the_deploy(self):
        lsha, ssha = self.chain()
        pw = self.cr / CLASS / "copy"
        (pw / "copy.jobid").write_text("556\n")
        r = self.go("fetch", CLASS, "copy")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("556|enscopy_copy|COMPLETED", r.stdout)
        self.assertIn("== FILE COPY.SHA256SUMS sha256=%s bytes=%d" % (ssha, (pw / "COPY.SHA256SUMS").stat().st_size), r.stdout)
        man = r.stdout.split("== MANIFEST (every file under PW except the deploy)\n")[1].splitlines()[:-1]
        names = [l.split("\t")[2] for l in man]
        self.assertIn("COPY-RECORD.json", names)
        self.assertFalse([n for n in names if n.startswith("deploy/")])
        self.assertEqual(names, sorted(names))
        self.assertTrue(r.stdout.strip().endswith("rc=0"))

    def test_refusals_and_a_failed_sacct(self):
        for args in (("fetch", CLASS), ("fetch", "Bad", "list"), ("fetch", CLASS, "nope"), ("fetch", CLASS, "list")):
            with self.subTest(args=args):
                r = self.go(*args)
                self.assertEqual(r.returncode, 2, r.stdout)
        pw = self.cr / CLASS / "list"
        (pw / "logs").mkdir(parents=True)
        (pw / "list.jobid").write_text("9\n")
        r = self.go("fetch", CLASS, "list", T_SA_RC="1")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("FETCH-ERROR sacct rc 1", r.stdout)


class Read1Spec(unittest.TestCase):
    """F6: copy_spec runs on the login node, so a row's values are never touched on the filesystem."""

    def test_f6_a_cfs_rooted_row_refuses_without_any_filesystem_call(self):
        cfs = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/s"
        bad = Spec.ROW
        bad = dict(bad, stage=cfs, root=cfs + "/root", manifest=cfs + "/m.tsv", report=cfs + "/r.json")
        doc = {"schema": copy_spec.SCHEMA, "classes": {CLASS: bad}}
        boom = AssertionError("a filesystem call on a row value")
        with mock.patch("os.path.realpath", side_effect=boom), mock.patch("os.lstat", side_effect=boom), \
                mock.patch("os.stat", side_effect=boom), mock.patch("os.listdir", side_effect=boom):
            with self.assertRaisesRegex(copy_spec.Refuse, "is not under the pscratch root /pscratch/sd/j/josephrb"):
                copy_spec.row(doc, CLASS)
            copy_spec.row({"schema": copy_spec.SCHEMA, "classes": {CLASS: Spec.ROW}}, CLASS)   # a good row: no call


class Read1Login(LoginWorld):
    def rebuild(self):
        src = (HERE / "copy_login.sh").read_text()
        src = sub1(sub1(sub1(src, "P", self.ps), "PYL", sys.executable), "PAUSE", "0")
        src = fp.BLOCK.sub(lambda m: m.group(1) + self.bound(self.repo) + m.group(3), src, count=1)
        self.script.write_text(src)

    def test_f6_the_login_refuses_a_cfs_rooted_class_row(self):
        cfs = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/s"
        self.row.update(stage=cfs, root=cfs + "/root", manifest=cfs + "/m.tsv", report=cfs + "/r.json")
        self.write_specs()
        self.rebuild()
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP the class row (copy_spec.py)", r.stdout)
        self.assertIn("is not under the pscratch root", r.stdout + r.stderr)
        self.assertEqual(self.sbatch_lines(), [])

    def test_f6_a_symlinked_list_or_class_directory_refuses(self):
        lsha = sha(b"x\n")
        (self.d / "elsewhere").mkdir()
        (self.d / "elsewhere/list.tsv").write_text("x\n")
        (self.cr / CLASS / "list").mkdir(parents=True)
        os.symlink(self.d / "elsewhere/list.tsv", self.cr / CLASS / "list/list.tsv")
        r = self.go(M, CLASS, "copy", lsha, want="01:00:00")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("list.tsv is a symlink", r.stdout)
        shutil.rmtree(self.cr / CLASS)
        os.symlink(self.d / "elsewhere", self.cr / CLASS)
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("is a symlink", r.stdout)
        self.assertEqual(self.sbatch_lines(), [])
        self.assertEqual(sorted(os.listdir(self.d / "elsewhere")), ["list.tsv"])

    def test_f6_the_hpss_login_refuses_a_symlinked_copy_record(self):
        lsha, sums = sha(b"x\n"), b"s\n"
        (self.cr / CLASS / "list").mkdir(parents=True)
        (self.cr / CLASS / "list/list.tsv").write_text("x\n")
        cp = self.cr / CLASS / "copy"
        cp.mkdir()
        (self.d / "sums-real").write_bytes(sums)
        os.symlink(self.d / "sums-real", cp / "COPY.SHA256SUMS")
        (cp / "copy.out").write_text("ENS-COPY DONE files=1 bytes=1 sums_sha256=%s atime_moved=0\n" % sha(sums))
        r = self.go(M, CLASS, "hpss", lsha, sha(sums), want="02:00:00")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("COPY.SHA256SUMS is a symlink", r.stdout)

    def test_the_single_writer_invariant_a_queued_enscopy_job_stops_the_login(self):
        """The residuals' invariant (director, 2026-12-09): no second enscopy_ job while one is queued or running."""
        for job in ("enscopy_list", "enscopy_copy", "enscopy_hpss"):
            with self.subTest(job=job):
                r = self.go(M, CLASS, "list", T_QUEUED=job)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("STOP an enscopy_ job is queued or running", r.stdout)
                self.assertFalse((self.cr / CLASS / "list").exists())         # nothing reserved
                self.assertEqual(self.sbatch_lines(), [])
        r = self.go(M, CLASS, "list", T_QUEUED="cov2d_other")              # another job name does not stop it
        self.assertEqual(r.returncode, 0, r.stdout)


class Read1Job(World):
    def test_f6_a_symlinked_class_directory_or_list_refuses_in_the_job(self):
        rc, out, pw = self.job("list")
        self.assertEqual(rc, 0, out)
        lst = pw / "list.tsv"
        lsha = sha(lst.read_bytes())
        lst.rename(self.d / "list-real.tsv")
        os.symlink(self.d / "list-real.tsv", lst)
        rc, out, _ = self.job("copy", lsha)
        self.assertEqual(rc, 2, out)
        self.assertIn("list.tsv is a symlink", out)
        self.assertEqual(os.listdir(self.cfs), [])
        real = self.d / "class-real"
        (self.cr / CLASS).rename(real)
        os.symlink(real, self.cr / CLASS)
        rc, out, _ = self.job("hpss", lsha, "a" * 64, deploy=False)
        self.assertEqual(rc, 2, out)
        self.assertIn("laterals is a symlink", out)

    def test_f7_a_shortened_or_padded_bound_list_refuses(self):
        pw = self.deploy("list")
        full = (pw / "bound.sha256").read_text()
        lines = full.splitlines(keepends=True)
        for bad in (lines[0], full + lines[0], full.replace(lines[2], ""), full + "junk\n"):
            with self.subTest(n=bad.count("\n")):
                (pw / "bound.sha256").unlink()
                (pw / "bound.sha256").write_text(bad)
                rc, out, _ = self.job("list", deploy=False)
                self.assertEqual(rc, 2, out)
                self.assertIn("bound.sha256 does not list exactly the 9 bound files", out)
                self.assertFalse((pw / "list.tsv").exists())

    def test_f7_the_job_names_exactly_fill_pins_bound(self):
        src = (HERE / "sbatch_ensemble_copy.sh").read_text()
        block = re.search(r'BOUND_NAMES="(.*?)"', src, re.S).group(1)
        here = re.search(r"^HERE=(\S+)$", src, re.M).group(1)
        names = block.replace("\\\n", " ").replace("$HERE", here).split()
        self.assertEqual(sorted(names), sorted(fp.BOUND))

    def test_f7_the_job_never_reads_the_records_back_from_cfs(self):
        """s7.3 read 1, BLOCKER 4: ensemble_copy.py writes the records into PW itself (--record-dir). A CFS record swapped
        for a symlink after the copy ends is never read: the job passes, and PW holds the bytes the copy wrote."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        wrap = self.d / "py-wrap"
        wrap.write_text("#!/bin/bash\n\"$REAL_PY\" \"$@\"; rc=$?\n"
                        "case \"$*\" in *ensemble_copy.py*) d=\"$T_SWAP\"; mv \"$d/COPY-RECORD.json\" \"$d/rec.real\"; "
                        "ln -s rec.real \"$d/COPY-RECORD.json\";; esac\nexit $rc\n")
        wrap.chmod(0o755)
        src = sub1((HERE / "sbatch_ensemble_copy.sh").read_text(), "PY", str(wrap))
        job = self.d / "job-wrap.sh"
        job.write_text(sub1(src, "DEST_PARENT", self.cfs))
        cpw = self.deploy("copy")
        e = self.env(REAL_PY=sys.executable, T_SWAP=str(self.cfs / "ens-copy-laterals"), SLURM_JOB_ID="4242")
        p = subprocess.run(["bash", str(job), str(cpw), M, CLASS, "copy", lsha], capture_output=True, text=True, env=e,
                           timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertFalse((cpw / "COPY-RECORD.json").is_symlink())
        self.assertEqual((cpw / "COPY-RECORD.json").read_bytes(),
                         (self.cfs / "ens-copy-laterals" / "rec.real").read_bytes())

    def test_f7_a_pw_record_swapped_for_a_link_after_the_copy_is_reported_by_pythons_digest(self):
        """s7.3 read 2, MAJOR 1: the job no longer hashes the PW records by path (R21's pfile is gone). It echoes the
        digests ensemble_copy.py printed on its DONE line, which Python took through the keyed --record-dir after its
        writes. A record swapped, after Python exits, for a symlink to other bytes is never opened by the job: the
        digest it reports is the record Python wrote."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        wrap = self.d / "py-wrap-pw"
        wrap.write_text("#!/bin/bash\n\"$REAL_PY\" \"$@\"; rc=$?\n"
                        "case \"$*\" in *ensemble_copy.py*) d=\"$T_SWAP\"; mv \"$d/COPY-RECORD.json\" \"$d/rec.real\"; "
                        "cp \"$d/rec.real\" \"$d/rec.fake\"; printf x >> \"$d/rec.fake\"; "
                        "ln -s rec.fake \"$d/COPY-RECORD.json\";; esac\nexit $rc\n")
        wrap.chmod(0o755)
        src = sub1((HERE / "sbatch_ensemble_copy.sh").read_text(), "PY", str(wrap))
        job = self.d / "job-wrap-pw.sh"
        job.write_text(sub1(src, "DEST_PARENT", self.cfs))
        cpw = self.deploy("copy")
        e = self.env(REAL_PY=sys.executable, T_SWAP=str(cpw), SLURM_JOB_ID="4242")
        p = subprocess.run(["bash", str(job), str(cpw), M, CLASS, "copy", lsha], capture_output=True, text=True, env=e,
                           timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue((cpw / "COPY-RECORD.json").is_symlink())        # the swap happened
        real = sha((cpw / "rec.real").read_bytes())
        self.assertNotEqual(real, sha((cpw / "rec.fake").read_bytes()))  # the link names other bytes
        self.assertIn("%s  %s/COPY-RECORD.json\n" % (real, cpw), p.stdout)
        done = [x for x in p.stdout.splitlines() if "ENS-COPY DONE " in x]      # "copy rc=0: ENS-COPY DONE ..."
        self.assertEqual(len(done), 1, p.stdout)
        self.assertIn(" record_sha256=%s " % real, done[0])

    def list_job_with(self, after):
        """The list phase with ensemble_copy_list.py wrapped: ``after`` (bash) runs once it exits, $T_PW the list PW;
        the wrapper's stdout lands in the phase's .out, after the lister's own lines."""
        wrap = self.d / "py-wrap-list"
        wrap.write_text("#!/bin/bash\n\"$REAL_PY\" \"$@\"; rc=$?\n"
                        "case \"$*\" in *ensemble_copy_list.py*) %s;; esac\nexit $rc\n" % after)
        wrap.chmod(0o755)
        job = self.d / "job-wrap-list.sh"
        job.write_text(sub1(sub1((HERE / "sbatch_ensemble_copy.sh").read_text(), "PY", str(wrap)), "DEST_PARENT",
                            self.cfs))
        pw = self.deploy("list")
        p = subprocess.run(["bash", str(job), str(pw), M, CLASS, "list"], capture_output=True, text=True,
                           env=self.env(REAL_PY=sys.executable, T_PW=str(pw), SLURM_JOB_ID="4242"), timeout=300)
        return p, pw

    def test_read2_the_list_digest_is_the_listers_not_the_file_hashed_after(self):
        """s7.3 read 2, MAJOR: the list phase reports the digest ensemble_copy_list.py printed for the bytes it wrote.
        list.tsv changed after the lister exits is never re-hashed by path: the job reports the lister's digest."""
        p, pw = self.list_job_with('cp "$T_PW/list.tsv" "$T_PW/l.orig"; printf x >> "$T_PW/list.tsv"')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        orig = sha((pw / "l.orig").read_bytes())
        self.assertNotEqual(orig, sha((pw / "list.tsv").read_bytes()))
        self.assertIn("%s  %s/list.tsv\n" % (orig, pw), p.stdout)

    def test_read2_a_list_phase_without_the_listers_closing_line_refuses(self):
        """No ENS-COPY-LIST line naming $PW/list.tsv as the lister's last stdout line: the job stops, with no digest."""
        p, pw = self.list_job_with('echo "ENS-COPY-LIST /elsewhere/list.tsv rows=1 sha256=%s"' % ("0" * 64))
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("list rc 0 without its ENS-COPY-LIST line for %s/list.tsv" % pw, p.stdout + p.stderr)
        self.assertNotIn("  %s/list.tsv\n" % pw, p.stdout)

    def copy_job_with(self, after, lsha):
        """The copy phase with ensemble_copy.py wrapped: ``after`` (bash) runs once it exits, $T_PW the copy PW."""
        wrap = self.d / "py-wrap-copy"
        wrap.write_text("#!/bin/bash\n\"$REAL_PY\" \"$@\"; rc=$?\n"
                        "case \"$*\" in *ensemble_copy.py*) %s;; esac\nexit $rc\n" % after)
        wrap.chmod(0o755)
        job = self.d / "job-wrap-copy.sh"
        job.write_text(sub1(sub1((HERE / "sbatch_ensemble_copy.sh").read_text(), "PY", str(wrap)), "DEST_PARENT",
                            self.cfs))
        pw = self.deploy("copy")
        p = subprocess.run(["bash", str(job), str(pw), M, CLASS, "copy", lsha], capture_output=True, text=True,
                           env=self.env(REAL_PY=sys.executable, T_PW=str(pw), SLURM_JOB_ID="4242"), timeout=300)
        return p, pw

    CRAFT_DONE = "ENS-COPY DONE files=1 bytes=1 sums_sha256=%s record_sha256=%s atime_moved=0" % ("a" * 64, "b" * 64)

    def test_read3_a_replaced_copy_log_with_a_crafted_done_line_stops(self):
        """s7.3 read 3, BLOCKER: the copy's own stdout is genuine; its log replaced by one ending in a crafted DONE
        line STOPS the job, and the crafted digests are never printed as PW's records."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        p, cpw = self.copy_job_with('mv "$T_PW/copy.out" "$T_PW/copy.out.real"; echo "%s" > "$T_PW/copy.out"'
                                    % self.CRAFT_DONE, lsha)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("the phase log %s/copy.out was replaced" % cpw, p.stdout + p.stderr)
        self.assertNotIn("a" * 64, p.stdout.replace(self.CRAFT_DONE, ""))

    def test_read3_an_appended_copy_log_with_a_crafted_done_line_stops(self):
        """The same log (same inode) with a crafted DONE line appended after the copy exits: STOP."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        p, cpw = self.copy_job_with('sleep 1; echo "%s" >> "$T_PW/copy.out"' % self.CRAFT_DONE, lsha)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("does not end in the line its phase printed", p.stdout + p.stderr)
        self.assertNotIn("%s  %s/COPY.SHA256SUMS" % ("a" * 64, cpw), p.stdout)

    def test_read3_a_done_line_with_trailing_junk_is_refused(self):
        """The copy's own stdout ends in a DONE line with a trailing field: not the canonical line, STOP."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        wrap = self.d / "py-wrap-junk"
        wrap.write_text("#!/bin/bash\ncase \"$*\" in *ensemble_copy.py*) \"$REAL_PY\" \"$@\" > \"$T_PW/o.tmp\"; rc=$?; "
                        "sed '$ s/$/ junk=1/' \"$T_PW/o.tmp\"; exit $rc;; esac\nexec \"$REAL_PY\" \"$@\"\n")
        wrap.chmod(0o755)
        job = self.d / "job-wrap-junk.sh"
        job.write_text(sub1(sub1((HERE / "sbatch_ensemble_copy.sh").read_text(), "PY", str(wrap)), "DEST_PARENT",
                            self.cfs))
        cpw = self.deploy("copy")
        p = subprocess.run(["bash", str(job), str(cpw), M, CLASS, "copy", lsha], capture_output=True, text=True,
                           env=self.env(REAL_PY=sys.executable, T_PW=str(cpw), SLURM_JOB_ID="4242"), timeout=300)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("copy rc 0 without a canonical DONE line", p.stdout + p.stderr)
        self.assertNotIn("  %s/COPY.SHA256SUMS" % cpw, p.stdout)

    def test_read3_a_replaced_list_log_with_a_crafted_list_line_stops(self):
        p, pw = self.list_job_with('mv "$T_PW/list.out" "$T_PW/list.out.real"; '
                                   'echo "ENS-COPY-LIST $T_PW/list.tsv rows=1 sha256=%s" > "$T_PW/list.out"' % ("c" * 64))
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("the phase log %s/list.out was replaced" % pw, p.stdout + p.stderr)
        self.assertNotIn("c" * 64 + "  ", p.stdout)

    def test_read3_an_appended_list_log_with_a_crafted_list_line_stops(self):
        p, pw = self.list_job_with('sleep 1; echo "ENS-COPY-LIST $T_PW/list.tsv rows=1 sha256=%s" >> "$T_PW/list.out"'
                                   % ("c" * 64))
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("does not end in the line its phase printed", p.stdout + p.stderr)
        self.assertNotIn("c" * 64 + "  ", p.stdout)

    def test_f7_a_planted_phase_log_in_pw_is_not_overwritten(self):
        """noclobber: the job's own logs under PW are new files. A planted $PW/copy.out stops the copy before it runs
        and keeps its bytes."""
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        cpw = self.deploy("copy")
        (cpw / "copy.out").write_text("planted\n")
        rc, out, _ = self.job("copy", lsha, deploy=False)
        self.assertEqual(rc, 2, out)                       # a STOP since read 3's child() (read 4: deliberate)
        self.assertIn("STOP cannot create a new", out)
        self.assertEqual((cpw / "copy.out").read_text(), "planted\n")
        self.assertFalse((self.cfs / "ens-copy-laterals").exists())

    def test_f7_an_existing_record_file_in_pw_is_not_overwritten(self):
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        cpw = self.deploy("copy")
        (cpw / "COPY.SHA256SUMS").write_text("planted\n")
        rc, out, _ = self.job("copy", lsha, deploy=False)
        self.assertEqual(rc, 9, out)                       # ensemble_copy.py refuses before writing anything
        self.assertIn("RECORD: ", out)
        self.assertEqual((cpw / "COPY.SHA256SUMS").read_text(), "planted\n")
        self.assertFalse((self.cfs / "ens-copy-laterals").exists())


class Read1Fetch(FetchWorld):
    def test_f6_a_tape_directory_under_pw_is_reported_not_walked(self):
        pw = self.cr / CLASS / "list"
        (pw / "logs").mkdir(parents=True)
        (pw / "sub/.tape").mkdir(parents=True)
        (pw / "sub/.tape/secret").write_text("s")
        (pw / "list.tsv").write_text("x\n")
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("FETCH-ERROR .tape directory sub/.tape: not walked", r.stdout)
        self.assertNotIn("secret", r.stdout)

    def test_f6_a_symlinked_jobid_or_class_directory_is_not_followed(self):
        pw = self.cr / CLASS / "list"
        (pw / "logs").mkdir(parents=True)
        (self.d / "id-real").write_text("777\n")
        os.symlink(self.d / "id-real", pw / "list.jobid")
        r = self.go("fetch", CLASS, "list")
        self.assertIn("list job: none recorded", r.stdout)
        self.assertNotIn("777", r.stdout)
        real = self.d / "class-real"
        (self.cr / CLASS).rename(real)
        os.symlink(real, self.cr / CLASS)
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("laterals is a symlink)", r.stdout)


class Read2Login(LoginWorld):
    """N1: a link is refused on its own lstat (-L first): a DANGLING link says 'is a symlink', never 'not a file'."""

    def test_n1_a_dangling_list_symlink_is_refused_as_a_symlink(self):
        (self.cr / CLASS / "list").mkdir(parents=True)
        os.symlink(self.d / "absent/list.tsv", self.cr / CLASS / "list/list.tsv")
        r = self.go(M, CLASS, "copy", "a" * 64, want="01:00:00")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("list.tsv is a symlink", r.stdout)

    def test_n1_a_dangling_class_directory_symlink_is_refused_before_any_mkdir(self):
        os.makedirs(self.cr, exist_ok=True)
        os.symlink(self.d / "absent", self.cr / CLASS)
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("laterals is a symlink", r.stdout)
        self.assertFalse((self.d / "absent").exists())

    def test_n1_a_dangling_list_directory_symlink_is_refused_as_a_symlink(self):
        (self.cr / CLASS).mkdir(parents=True)
        os.symlink(self.d / "absent", self.cr / CLASS / "list")
        r = self.go(M, CLASS, "copy", "a" * 64, want="01:00:00")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("/list is a symlink", r.stdout)


class Read2Job(World):
    def test_n1_dangling_symlinks_are_refused_as_symlinks_in_the_job(self):
        rc, out, pw = self.job("list")
        lsha = sha((pw / "list.tsv").read_bytes())
        (pw / "list.tsv").unlink()
        os.symlink(self.d / "absent/list.tsv", pw / "list.tsv")
        rc, out, _ = self.job("copy", lsha)
        self.assertEqual(rc, 2, out)
        self.assertIn("list.tsv is a symlink", out)
        shutil.rmtree(self.cr / CLASS)
        os.symlink(self.d / "absent", self.cr / CLASS)
        rc, out, _ = self.job("copy", lsha, deploy=False)
        self.assertEqual(rc, 2, out)
        self.assertIn("laterals is a symlink", out)


class Read2Fetch(FetchWorld):
    """N2: the fetch never reads through a link: not a linked logs/, not a record whose name was forged by a newline."""

    def pw(self):
        pw = self.cr / CLASS / "list"
        (pw / "logs").mkdir(parents=True)
        (self.d / "outside").mkdir()
        (self.d / "outside/secret").write_text("SECRET-BYTES\n")
        return pw

    def test_n2_a_symlinked_logs_directory_is_not_globbed(self):
        pw = self.pw()
        (pw / "logs").rmdir()
        os.symlink(self.d / "outside", pw / "logs")
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("FETCH-ERROR logs is a symlink: not read", r.stdout)
        self.assertNotIn("SECRET-BYTES", r.stdout)

    def test_n2_a_symlinked_lane_hpss_directory_is_not_globbed(self):
        pw = self.pw()
        (pw / "lane").mkdir()
        os.symlink(self.d / "outside", pw / "lane/hpss")
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("FETCH-ERROR lane/hpss is a symlink: not read", r.stdout)
        self.assertNotIn("SECRET-BYTES", r.stdout)

    def test_n2_a_newline_forged_record_does_not_hash_a_link(self):
        pw = self.pw()
        (pw / "decoy\ntrap\tignored").write_text("d")
        os.symlink(self.d / "outside/secret", pw / "trap")
        r = self.go("fetch", CLASS, "list")
        self.assertIn("FETCH-ERROR trap: a symlinked component, or not a regular file: not hashed", r.stdout)
        self.assertNotIn(sha(b"SECRET-BYTES\n"), r.stdout)
        self.assertNotIn("SECRET-BYTES", r.stdout)

    def test_n2_a_regular_file_named_tape_is_not_a_tape_report(self):
        pw = self.pw()
        (pw / "TAPE").write_text("t")
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn(".tape directory", r.stdout)
        self.assertIn("\t1\tTAPE", r.stdout)

    def test_n1_a_dangling_class_directory_link_is_refused_as_a_symlink(self):
        os.makedirs(self.cr, exist_ok=True)
        os.symlink(self.d / "absent", self.cr / CLASS)
        r = self.go("fetch", CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("laterals is a symlink)", r.stdout)


class LoginD01(LoginWorld):
    """D01 (the director, 2026-12-13/14): a STOP after the login reserved PW sets that PW aside (renamed, never deleted)
    when (i) sbatch had not run, or (ii) sbatch printed nothing and the cancel came back clean; otherwise PW stays."""

    ASIDE = re.compile(r"list\.stopped-[0-9]{8}T[0-9]{6}Z-[0-9]+")

    def lines(self, prefix):
        return [l for l in self.calls().splitlines() if l.startswith(prefix) and not l.startswith(prefix + "-env")]

    def queue(self):
        f = self.d / "queue"
        return f.read_text() if f.exists() else ""

    def pw(self):
        return self.cr / CLASS / "list"

    def asides(self):
        return sorted(p.name for p in (self.cr / CLASS).glob("list.*")) if (self.cr / CLASS).is_dir() else []

    def again(self):
        shutil.rmtree(self.pw(), ignore_errors=True)
        for a in self.asides():
            shutil.rmtree(self.cr / CLASS / a)
        self.log.unlink(missing_ok=True)
        (self.d / "queue").unlink(missing_ok=True)
        (self.d / "looks").unlink(missing_ok=True)

    def test_a_stop_before_sbatch_sets_pw_aside_and_the_retry_passes(self):
        git = (self.d / "bin/git").read_text()
        fake_bin(self.d, "git", f'echo "git $*" >> {self.log}; exit 1')
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("STOP clone", r.stdout)
        self.assertIn("PW set aside (no job id): %s -> " % self.pw(), r.stdout)
        self.assertFalse(self.pw().exists())
        (aside,) = self.asides()
        self.assertRegex(aside, self.ASIDE)
        self.assertIn("STOP clone", (self.cr / CLASS / aside / "logs/login.log").read_text())   # the attempt's log kept
        self.assertEqual(self.lines("scancel"), [])
        self.assertEqual(self.sbatch_lines(), [])
        (self.d / "bin/git").write_text(git)
        r = self.go(M, CLASS, "list")                                        # the retry reserves PW again
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.pw().is_dir())
        self.assertEqual(self.asides(), [aside])

    def test_sbatch_printing_nothing_with_a_clean_cancel_sets_pw_aside(self):
        for env in ({"T_SBFAIL": "1"}, {"T_SBOUT": "", "T_SBQ": "0", "T_SBRC": "1"},
                    {"T_SBOUT": "", "T_SBRC": "124"}):                       # the last: queued, cancelled by workdir
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("PW set aside (no job id)", r.stdout)
                self.assertNotIn("CANCEL FAILED", r.stdout)
                self.assertFalse(self.pw().exists())
                self.assertEqual(len(self.asides()), 1)
                self.assertEqual(len(self.lines("squeue -u josephrb")), 2)     # both looks were read

    def test_sbatch_printing_nothing_keeps_pw_unless_the_cancel_comes_back_clean(self):
        for env in ({"T_LOOK_RC": "1"}, {"T_LOOK_RC_FROM": "2"}, {"T_SC_RC": "1"}):
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", T_SBOUT="", T_SBRC="124", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("CANCEL FAILED", r.stdout)
                self.assertIn("PW NOT set aside: sbatch ran and printed nothing, and the cancel did not come back clean",
                              r.stdout)
                self.assertTrue(self.pw().is_dir())
                self.assertEqual(self.asides(), [])

    def test_once_sbatch_printed_anything_pw_stays(self):
        for env in ({"T_REC_QOS": "debug"}, {"T_SBOUT": "sbatch: error: x"}, {"T_SBRC": "124", "T_SBQ": "0"}):
            with self.subTest(env=env):
                self.again()
                r = self.go(M, CLASS, "list", **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertNotIn("set aside", r.stdout)
                self.assertTrue(self.pw().is_dir())
                self.assertEqual(self.asides(), [])

    def test_a_pw_replaced_after_it_was_made_is_not_set_aside(self):
        pw = self.pw()
        fake_bin(self.d, "git", f'echo "git $*" >> {self.log}; mv {pw} {pw}.other && mkdir {pw} && '
                                f'echo replacement > {pw}/mark; exit 1')
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("PW NOT set aside: %s is not the directory this login made" % pw, r.stdout)
        self.assertEqual((pw / "mark").read_text(), "replacement\n")          # another's directory is left as it is
        self.assertEqual(self.asides(), ["list.other"])

    def test_a_good_submit_sets_nothing_aside(self):
        r = self.go(M, CLASS, "list")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("set aside", r.stdout)
        self.assertTrue(self.pw().is_dir())
        self.assertEqual(self.asides(), [])


class Read4Child(unittest.TestCase):
    """s7.3 read 4 (NEW MAJOR): the phase-log check must compare the log's last line to the child's own last line as
    BYTES, as tail -n 1 and $(...) see them, so a genuine line holding a non-UTF-8 path or U+2028 neither STOPs nor
    loses the child's status. Runs the job's own child() text in a bash harness."""

    CHILD = re.search(r"\nchild\(\) \{\n.*?\n\}\n", (HERE / "sbatch_ensemble_copy.sh").read_text(), re.S).group(0)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="enscopy-child-"))
        self.addCleanup(shutil.rmtree, self.d)

    def child(self, data, code=0, planted=False):
        if planted:
            (self.d / "phase.out").write_bytes(b"planted\n")
        h = self.d / "h.sh"
        h.write_text("set -o noclobber\nstop() { echo \"STOP $*\"; exit 2; }\nPY=%s\nout=%s/phase\n%s"
                     "child \"$PY\" -c 'import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1])); "
                     "sys.exit(int(sys.argv[2]))' %s %d\nprintf 'rc=%%s\\n' \"$rc\"\nprintf '%%s' \"$last\" > %s/last.bin\n"
                     % (sys.executable, self.d, self.CHILD, data.hex(), code, self.d))
        t = subprocess.run(["bash", str(h)], capture_output=True, timeout=60)
        last = (self.d / "last.bin").read_bytes() if (self.d / "last.bin").exists() else None
        return t.returncode, t.stdout.decode("utf-8", "replace"), last

    def test_read4_a_non_utf8_last_line_is_the_childs_own_and_passes(self):
        line = b"ENS-COPY LIST /pw/list.tsv rows=1 sha256=" + b"a" * 64 + b" \xe9t\xe9"
        rc, out, last = self.child(b"numpy 2\n" + line + b"\n")
        self.assertEqual((rc, last), (0, line), out)
        self.assertIn("rc=0", out)
        self.assertNotIn("STOP", out)

    def test_read4_a_u2028_line_keeps_the_childs_failing_status(self):
        line = "ENS-COPY FAIL a\u2028b.npz".encode()
        rc, out, last = self.child(b"x\n" + line + b"\n", code=3)
        self.assertEqual((rc, last), (0, line), out)
        self.assertIn("rc=3", out)
        self.assertNotIn("STOP", out)

    def test_read4_a_last_line_without_a_newline_and_an_empty_last_line_pass(self):
        rc, out, last = self.child(b"a\nlast")
        self.assertEqual((rc, last, "STOP" in out), (0, b"last", False), out)
        os.unlink(self.d / "phase.out"), os.unlink(self.d / "phase.err"), os.unlink(self.d / "last.bin")
        rc, out, last = self.child(b"a\n\n")
        self.assertEqual((rc, last, "STOP" in out), (0, b"", False), out)

    def test_read4_a_planted_log_stops_with_rc_2_before_the_phase_runs(self):
        rc, out, last = self.child(b"ran\n", planted=True)
        self.assertEqual(rc, 2, out)
        self.assertIn("STOP cannot create a new", out)
        self.assertIsNone(last)
        self.assertEqual((self.d / "phase.out").read_bytes(), b"planted\n")


if __name__ == "__main__":
    unittest.main(verbosity=1)
