#!/usr/bin/env python3
"""Tests of the F0 stage package (eav139, 2026-12-13). Run from a checkout:

    python3 -I test_f0_stage.py

What is checked:
- the tables regenerate from their committed sources (make_f0_stage_table.py --check at BASE) and the embeds and
  launcher pins match them (fill_embeds.py --check);
- the carried code: stage_bank_dtn.py differs from staging-20261208's only in the four namespace lines, and
  stage_tape_f0.py and connect_f0_stage.sh differ from their originals exactly by the committed carryover diffs;
- stage_tape_f0.py against a fake hsi that streams fixture tars: the happy path, cov2d's three md5-optional plants
  (both absent, sha256 wrong, byte count off by one), a member digest mismatch, a missing member, a symlink member,
  a non-listed member never written, an md5 mismatch;
- put_table_login.py and lstat_inplace_login.py against a temporary root;
- connect_f0_stage.sh with a fake ssh, pmset, caffeinate and a real test-made certificate: every gate, the step order
  and the bytes each step sends, and a failing step stopping the sequence."""
import difflib
import hashlib
import io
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

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
_rp_spec = importlib.util.spec_from_file_location(
    "render_power", os.path.join(HERE, *[".."] * 8, "docs/orchestration/fleet-power/render_power.py"))
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
REPO = os.environ.get("F0_REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True,
                                                   stdout=subprocess.PIPE, text=True).stdout.strip()
from pathlib import Path  # noqa: E402
import importlib.util as _fts_ilu  # noqa: E402  the fleet VM's launcher-test support (docs/orchestration/fleet-power)
_fts_path = next(str(p / "docs/orchestration/fleet-power/fleet_test_support.py") for p in Path(os.path.abspath(__file__)).parents
                 if (p / "docs/orchestration/fleet-power/fleet_test_support.py").is_file())
_fts_spec = _fts_ilu.spec_from_file_location("fleet_test_support", _fts_path)
fts = _fts_ilu.module_from_spec(_fts_spec)
_fts_spec.loader.exec_module(fts)
BASE = "acb34a82b38adb32594914d9f09914084a73e37d"      # origin/main when the package was built; the sources' commit
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
ORIG_BANK = ENS + "/staging-20261208/stage_bank_dtn.py"
ORIG_TAPE = ENS + "/tapestage-20261212/stage_tape.py"
ORIG_LAUNCHER = ENS + "/staging-20261208/connect_ensemble_stage.sh"
PY = sys.executable


def show(path):
    return subprocess.run(["git", "-C", REPO, "show", f"{BASE}:{path}"], check=True, stdout=subprocess.PIPE).stdout


def read(name, mode="r"):
    with open(os.path.join(HERE, name), mode) as fh:
        return fh.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def udiff(a, b, an, bn):
    return "".join(difflib.unified_diff(a.splitlines(True), b.splitlines(True), an, bn, n=1))


def load_generator():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mk", os.path.join(HERE, "make_f0_stage_table.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Generator(unittest.TestCase):
    """make_f0_stage_table.py refuses when a committed record disagrees (each cross-check bites)"""

    def build_with(self, key, edit):
        mk = load_generator()
        real = mk.show

        def show(repo, commit, path):
            b = real(repo, commit, path)
            return edit(b) if path == mk.R[key] else b
        mk.show = show
        with self.assertRaises(mk.Refused) as cm:
            mk.build(REPO, BASE)
        return str(cm.exception)

    def test_cout_receipt_differs(self):
        old = "b4bca3e0b5061dd752b41eef291dec2f476d36d9e174b7d8a7afb031c8ff7c03"
        msg = self.build_with("c_out", lambda b: b.replace(("\t" + old).encode(), ("\t" + "0" * 64).encode(), 1))
        self.assertIn("c.out RECEIPT differs", msg)

    def test_inputs_sha_differs(self):
        old = "b4bca3e0b5061dd752b41eef291dec2f476d36d9e174b7d8a7afb031c8ff7c03"
        msg = self.build_with("inputs", lambda b: b.replace(old.encode(), ("1" * 64).encode()))
        self.assertIn("INPUTS sha256 differs", msg)

    def test_detector_receipt_differs(self):
        old = "4f207f4600027a5878f43c8bcd88e13e0698c8fa45cb2435be23c0076f30f956"
        msg = self.build_with("c_out", lambda b: b.replace(("\t" + old).encode(), ("\t" + "2" * 64).encode()))
        self.assertIn("c.out RECEIPT differs", msg)

    def test_bprime_readback_counts_differ(self):
        # D01 (director 12-13): the read-back line is matched whole; unequal member counts refuse
        msg = self.build_with("bprime_out", lambda b: b.replace(b"read-back: 8027 of 8027 members", b"read-back: 8027 of 8030 members"))
        self.assertIn("B' read-back not EQUAL", msg)

    def test_htar_verify_line_matched_whole(self):
        # D01: an htar verify line with anything after "media blocks" is not a size record
        old = b"HTAR: v pscratch/sd/j/josephrb/5d-stage0-20261023/runs/new_gibuu/eavail_shape_a1_s801000.npz, 183795 bytes, 360 media blocks\n"
        msg = self.build_with("f0b_htar", lambda b: b.replace(old, old[:-1] + b" (REFUSED)\n"))
        self.assertIn("no htar verify line", msg)

    def test_bprime_stream_differs(self):
        msg = self.build_with("bprime_out", lambda b: b.replace(b"4785049600 bytes", b"4785049601 bytes"))
        self.assertIn("B' record vs the 12-08 table", msg)

    def test_inplace_row_missing(self):
        gone = b"/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/F.ok"
        msg = self.build_with("inputs", lambda b: b"\n".join(x for x in b.split(b"\n") if gone not in x))
        self.assertIn("not 760 and 33", msg)

    def test_shared_listed_under_another_directory(self):
        msg = self.build_with("shared_ls", lambda b: b.replace(b"/home/j/josephrb/mnv-at-risk-20261111:",
                                                               b"/home/j/josephrb/elsewhere:"))
        self.assertIn("shared_inputs.tar: hsi-ls-after.txt does not list it, once, under its directory", msg)

    def test_f0b_listing_size_differs(self):
        msg = self.build_with("shared_ls", lambda b: b.replace(b"1590736896 Nov 10 18:46 f0b.tar\n",
                                                               b"1590736897 Nov 10 18:46 f0b.tar\n"))
        self.assertIn("f0b.tar: hsi-ls-after.txt", msg)
        msg = self.build_with("f0b_archive", lambda b: b.replace(b"1590736896 Nov 10 18:46 f0b.tar\n",
                                                                 b"1590736897 Nov 10 18:46 f0b.tar\n"))
        self.assertIn("archive.log.txt", msg)

    def test_f0b_sums_or_declaration_differ(self):
        msg = self.build_with("f0b_sums", lambda b: b + b"0" * 64 + b"  /pscratch/sd/j/josephrb/x\n")
        self.assertIn("not 8545", msg)
        msg = self.build_with("declaration", lambda b: b.replace(b"SHA256SUMS.f0b:8466-8545", b"SHA256SUMS.f0b:8466-8544"))
        self.assertIn("row 4", msg)

    def test_f0b_clear(self):
        mk = load_generator()
        refs = [{"member": "pscratch/sd/j/josephrb/a/r.npz", "dest": "f0b/a/r.npz"}]
        mk.f0b_clear(refs, ["/pscratch/sd/j/josephrb/b"], ["/pscratch/sd/j/josephrb/c"])
        for prot, direct in ((["/pscratch/sd/j/josephrb/a"], []), (["/pscratch/sd/j/josephrb/a/r.npz"], []),
                             ([mk.ROOT + "/f0b"], []), ([], ["/pscratch/sd/j/josephrb/a/r.npz"])):
            with self.assertRaises(mk.Refused):
                mk.f0b_clear(refs, prot, direct)

    def test_hsi_ls_sizes_binds_directory_and_line(self):
        mk = load_generator()
        ok = "/home/j/x:\n-rw-r-----    1 u  g  123 Nov 10 18:46 f.tar\n"
        self.assertEqual(mk.hsi_ls_sizes(ok, "/home/j/x/f.tar"), [123])
        self.assertEqual(mk.hsi_ls_sizes(ok, "/home/j/y/f.tar"), [])
        self.assertEqual(mk.hsi_ls_sizes("/home/j/x:\n-rw-r-----    1 u  g\n123 Nov 10 18:46 f.tar\n",
                                         "/home/j/x/f.tar"), [])
        self.assertEqual(mk.hsi_ls_sizes(ok + ok, "/home/j/x/f.tar"), [123, 123])
        self.assertEqual(mk.hsi_ls_sizes("/home/j/x:\n\nelsewhere:\n-rw-r-----    1 u  g  123 Nov 10 18:46 f.tar\n",
                                         "/home/j/x/f.tar"), [])

    def test_f0b_manifest_digest_altered(self):
        first = show(load_generator().R["f0b_sums"]).split(b"  ", 1)[0]
        msg = self.build_with("f0b_sums", lambda b: b.replace(first, b"4" * 64, 1))
        self.assertIn("not the manifest archive.log.txt recorded", msg)

    def test_f0b_declaration_cell_bound(self):
        msg = self.build_with("declaration", lambda b: b.replace(
            b"`SHA256SUMS.f0b:8466-8545`, the half-MC products only;",
            b"`SHA256SUMS.f0b:8466-8544`, the half-MC products only (`SHA256SUMS.f0b:8466-8545`);"))
        self.assertIn("row 4 as f0b:8466-8545 in its references cell", msg)

    def test_protected_set_changes(self):
        msg = self.build_with("prot", lambda b: b + b"/pscratch/sd/j/josephrb/x\n")
        self.assertIn("not the 36", msg)


class Static(unittest.TestCase):
    def test_no_batch_submit(self):
        # director 12-13 (xfer -C filter): the stage package submits no job; every step is an ssh command
        for f in sorted(os.listdir(HERE)):
            if f.endswith((".py", ".sh")) and f not in ("test_f0_stage.py", "mutants_f0_stage.py"):
                self.assertIsNone(re.search(r"\b(sbatch|srun|salloc)\b|-q xfer|--qos", read(f)), f)

    def test_references_table(self):
        t = json.loads(read("tables/f0-stage-table.json"))
        rows = [r.split("\t") for r in read("tables/f0-references.tsv").splitlines()[1:]]
        self.assertEqual(len(rows), 222)
        self.assertEqual(len(t["groups"]["f0b"]["members"]), 222)
        root = t["dest_top"]
        self.assertEqual([(r[1], r[2], int(r[3])) for r in rows],
                         [(root + "/" + m["dest"], m["sha256"], m["bytes"]) for m in t["groups"]["f0b"]["members"]])
        self.assertTrue(all(r[0] == "/" + m["member"] and r[1].startswith(root + "/f0b/")
                            for r, m in zip(rows, t["groups"]["f0b"]["members"])))
        src = t["groups"]["f0b"]["source"]
        self.assertEqual((src["hpss"], src["bytes"], src["md5"]),
                         ("/home/j/josephrb/mnv-at-risk-20261111/f0b.tar", 1590736896, "c95d3c2b87639ca09009b628ed396056"))
        prot = [x for x in show("docs/orchestration/state/pscratch-listing-20261212/package/prot.txt").decode().split()]
        self.assertEqual(len(prot), 36)
        for r in rows:
            for x in r[:2]:
                self.assertFalse(any(x == q or x.startswith(q + "/") or q.startswith(x + "/") for q in prot), x)

    def test_tables_regenerate(self):
        r = subprocess.run([PY, "-I", os.path.join(HERE, "make_f0_stage_table.py"), "--repo", REPO, "--commit", BASE,
                            "--check"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_embeds_and_pins(self):
        r = subprocess.run([PY, "-I", os.path.join(HERE, "fill_embeds.py"), "--check"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        src = read("connect_f0_stage.sh")
        for k, f in (("SA_SHA", "stage_bank_dtn.py"), ("SB1_SHA", "put_table_login.py"),
                     ("SB2_SHA", "stage_tape_f0.py"), ("SC_SHA", "lstat_inplace_login.py"),
                     ("TABLE_SHA", "tables/f0-stage-table.json")):
            self.assertIn(f"\n{k}={sha(read(f, 'rb'))}\n", src, k)

    def test_bank_rows_are_the_table(self):
        src = read("stage_bank_dtn.py")
        m = re.search(r"^BANK = json\.loads\(r'''(.*)'''\)$", src, re.M)
        tab = json.loads(read("tables/f0-bank.json"))
        self.assertEqual(json.loads(m.group(1)), tab["rows"])
        cfs = re.search(r'^CFS = "(.*)"$', src, re.M).group(1)
        s_ = re.search(r'^S = "(.*)"$', src, re.M).group(1)
        self.assertEqual(tab["source_paths"], [cfs + "/" + r[0] for r in tab["rows"]])
        self.assertEqual(tab["dest_paths"], [s_ + "/bank/" + r[0] for r in tab["rows"]])

    def test_bank_script_is_the_original_but_its_namespace(self):
        a, b = show(ORIG_BANK).decode(), read("stage_bank_dtn.py")
        al, bl = a.splitlines(), b.splitlines()
        self.assertEqual(len(al), len(bl))
        changed = [(x, y) for x, y in zip(al, bl) if x != y]
        self.assertEqual(len(changed), 4)
        for x, y in changed:
            self.assertEqual(x.replace("ensemble-stage-20261208", "eav139-f0-stage-20261213")
                             .replace("ensemble-stage-", "eav139-f0-stage-"), y)

    def test_carryover_diffs(self):
        for orig, mine, rec in ((ORIG_TAPE, "stage_tape_f0.py", "carryover-stage_tape.diff"),
                                (ORIG_LAUNCHER, "connect_f0_stage.sh", "carryover-launcher.diff")):
            m = read(mine) if mine != "connect_f0_stage.sh" else render_power.unrender(read(mine))  # power: own tests
            d = udiff(show(orig).decode(), m, orig, mine)
            self.assertEqual(d, read(rec), rec)

    def test_tape_clone_hunks_only(self):
        # cov2d term 1: the only logic change is md5-optional (plus the group names it must have)
        d = read("carryover-stage_tape.diff")
        minus = [l for l in d.splitlines() if l.startswith("-") and not l.startswith("---")]
        self.assertEqual(len(minus), 9, minus)

    def test_no_protected_original_in_the_read_set(self):
        prot = [x.strip() for x in show("docs/orchestration/state/pscratch-listing-20261212/package/prot.txt")
                .decode().splitlines() if x.strip()]
        rows = read("tables/f0-read-set.tsv").splitlines()[1:]
        self.assertEqual(len(rows), 727)
        self.assertEqual(len(read("tables/f0-inplace.tsv").splitlines()[1:]), 33)
        root = "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213/"
        for r in rows:
            orig, frm = r.split("\t")[:2]
            self.assertTrue(frm.startswith(root), frm)
            self.assertTrue(any(orig == q or orig.startswith(q.rstrip("/") + "/") for q in prot), orig)
        for r in read("tables/f0-inplace.tsv").splitlines()[1:]:
            p = r.split("\t")[0]
            self.assertFalse(any(p == q or p.startswith(q.rstrip("/") + "/") or q.startswith(p + "/")
                                 for q in prot), p)

    def test_launcher_no_cfs_on_login(self):
        src = read("connect_f0_stage.sh")
        self.assertNotIn("/global/cfs", src)
        for name in ("put_table_login.py", "stage_tape_f0.py", "lstat_inplace_login.py"):
            self.assertNotIn("/global/cfs", read(name), name)


def tar_bytes(members, extra=(), links=()):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as t:
        for name, data in list(members) + list(extra):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            ti.mtime = 1700000000
            t.addfile(ti, io.BytesIO(data))
        for name, target in links:
            ti = tarfile.TarInfo(name)
            ti.type = tarfile.SYMTYPE
            ti.linkname = target
            t.addfile(ti)
    return buf.getvalue()


class Tape(unittest.TestCase):
    def setUp(self):
        # realpath: macOS TMPDIR (/var/folders) is behind a symlink, and b1 refuses a ROOT whose realpath differs
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="f0t-", dir=os.environ.get("TMPDIR")))
        self.top = os.path.join(self.d, "top")
        os.mkdir(self.top)
        self.hp = os.path.join(self.d, "hpss")
        os.mkdir(self.hp)
        self.inp = [("pscratch/x/of_inputs_5d.npz", b"O" * 5000), ("pscratch/x/bkg_dump.npz", b"B" * 300)]
        self.det = [(f"pscratch/x/bank_detector/D{i}.npy", bytes([65 + i]) * (100 + i)) for i in range(24)]
        self.ref = [(f"pscratch/sd/x/runs/r{i}.npz", bytes([97 + i]) * (50 + i)) for i in range(5)]
        self.write_tars()
        hsi = os.path.join(self.d, "hsi")
        with open(hsi, "w") as fh:
            fh.write("#!/bin/sh\n# fake hsi: -q 'get - : <path>' streams $HPSS/<basename>\n"
                     "p=${2##* : }\nexec cat \"%s/$(basename \"$p\")\"\n" % self.hp)
        os.chmod(hsi, 0o755)
        self.hsi = hsi

    def tearDown(self):
        for root, dirs, files in os.walk(self.d):
            for x in dirs:
                os.chmod(os.path.join(root, x), 0o755)
        shutil.rmtree(self.d)

    def write_tars(self, det_extra=(), det_links=(), det_members=None):
        self.tin = tar_bytes(self.inp, extra=[("pscratch/x/other.npz", b"Z" * 70)])
        self.tdet = tar_bytes(self.det if det_members is None else det_members,
                              extra=[("pscratch/x/banned/cov2d.npz", b"X" * 90)] + list(det_extra), links=det_links)
        self.tref = tar_bytes(self.ref, extra=[("pscratch/sd/x/runs/not_a_reference.npz", b"N" * 40)])
        with open(os.path.join(self.hp, "shared_inputs.tar"), "wb") as fh:
            fh.write(self.tin)
        with open(os.path.join(self.hp, "f0b.tar"), "wb") as fh:
            fh.write(self.tref)
        with open(os.path.join(self.hp, "stream.tar"), "wb") as fh:
            fh.write(self.tdet)

    def table(self, **over):
        t = {"schema": "tapestage/1", "dest_top": self.top, "groups": {
            "inputs": {"source": {"hpss": "/home/j/x/shared_inputs.tar", "bytes": len(self.tin),
                                  "md5": hashlib.md5(self.tin).hexdigest(), "sha256": None, "pscratch_copy": None},
                       "members": [{"member": n, "dest": "inputs/" + os.path.basename(n), "sha256": sha(b),
                                    "bytes": len(b)} for n, b in self.inp]},
            "f0b": {"source": {"hpss": "/home/j/x/f0b.tar", "bytes": len(self.tref),
                               "md5": hashlib.md5(self.tref).hexdigest(), "sha256": None, "pscratch_copy": None},
                    "members": [{"member": n, "dest": "f0b/runs/" + os.path.basename(n), "sha256": sha(b),
                                 "bytes": len(b)} for n, b in self.ref]},
            "bank_detector": {"source": {"hpss": "/home/j/x/stream.tar", "bytes": len(self.tdet), "md5": None,
                                         "sha256": sha(self.tdet), "pscratch_copy": None},
                              "members": [{"member": n, "dest": "bank_detector/" + os.path.basename(n),
                                           "sha256": sha(b), "bytes": len(b)} for n, b in self.det]}}}
        for k, v in over.items():
            g, f = k.split("__")
            t["groups"][g]["source"][f] = v
        return t

    def run_tape(self, t):
        for root, dirs, _f in os.walk(self.top):
            for x in dirs:
                os.chmod(os.path.join(root, x), 0o755)
        shutil.rmtree(self.top)
        os.mkdir(self.top)
        raw = json.dumps(t).encode()
        p = os.path.join(self.d, "t.json")
        if os.path.exists(p):
            os.unlink(p)
        with open(p, "wb") as fh:
            fh.write(raw)
        return subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{p}:{sha(raw)}", "--groups",
                               "inputs,f0b,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                              input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def staged(self):
        out = []
        for root, _d, files in os.walk(self.top):
            out += [os.path.relpath(os.path.join(root, f), self.top) for f in files]
        return sorted(out)

    def assert_stop(self, r, text):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(text, r.stderr.decode())
        self.assertEqual([x for x in self.staged() if not x.startswith("logs-stage") and not x.endswith(".REFUSED")
                          and x != "RECEIPT.json"], [])

    def test_happy(self):
        r = self.run_tape(self.table())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = [x for x in self.staged() if not x.startswith("logs-stage")]
        want = sorted(["RECEIPT.json", "SHA256SUMS"] + ["inputs/" + os.path.basename(n) for n, _ in self.inp]
                      + ["bank_detector/" + os.path.basename(n) for n, _ in self.det]
                      + ["f0b/runs/" + os.path.basename(n) for n, _ in self.ref])
        self.assertEqual(files, want)
        for n, b in self.inp + self.det + self.ref:
            g = "bank_detector" if "bank_detector" in n else "f0b/runs" if "/runs/" in n else "inputs"
            p = os.path.join(self.top, g, os.path.basename(n))
            self.assertEqual(open(p, "rb").read(), b)
            self.assertEqual(stat.S_IMODE(os.lstat(p).st_mode), 0o444)
        rec = json.loads(open(os.path.join(self.top, "RECEIPT.json")).read())
        self.assertEqual(rec["verdict"], "PASS")
        self.assertEqual(rec["files"], 31)
        self.assertNotIn("f0b/runs/not_a_reference.npz", files)

    def test_f0b_member_without_sha_stop(self):
        t = self.table()
        t["groups"]["f0b"]["members"][2]["sha256"] = None
        self.assert_stop(self.run_tape(t), "no sha256 pin")

    def test_f0b_md5_or_bytes_wrong_stop(self):
        self.assert_stop(self.run_tape(self.table(f0b__md5="0" * 32)), "the stream is")
        self.assert_stop(self.run_tape(self.table(f0b__bytes=len(self.tref) + 1)), "the stream is")

    def test_f0b_member_digest_mismatch_stop(self):
        t = self.table()
        t["groups"]["f0b"]["members"][4]["sha256"] = "3" * 64
        self.assert_stop(self.run_tape(t), "")

    def test_md5_and_sha_both_absent_stop(self):
        self.assert_stop(self.run_tape(self.table(bank_detector__sha256=None)), "neither an md5 nor a stream sha256")
        self.assert_stop(self.run_tape(self.table(inputs__md5=None)), "neither an md5 nor a stream sha256")
        # B' must carry its stream sha256 even if an md5 were given (SHA_REQUIRED)
        self.assert_stop(self.run_tape(self.table(bank_detector__sha256=None, bank_detector__md5="0" * 32)),
                         "a missing or malformed source sha256")
        self.assert_stop(self.run_tape(self.table(inputs__md5="zz")), "a well-formed md5 or none")

    def test_stream_sha_wrong_stop(self):
        self.assert_stop(self.run_tape(self.table(bank_detector__sha256="0" * 64)), "the stream is")

    def test_byte_count_off_by_one_stop(self):
        self.assert_stop(self.run_tape(self.table(bank_detector__bytes=len(self.tdet) + 1)), "the stream is")
        self.assert_stop(self.run_tape(self.table(inputs__bytes=len(self.tin) - 1)), "the stream is")

    def test_md5_wrong_stop(self):
        self.assert_stop(self.run_tape(self.table(inputs__md5="0" * 32)), "the stream is")

    def test_member_digest_mismatch_stop(self):
        t = self.table()
        t["groups"]["bank_detector"]["members"][3]["sha256"] = "1" * 64
        self.assert_stop(self.run_tape(t), "hashes to")

    def test_missing_member_stop(self):
        self.write_tars(det_members=self.det[:-1])
        t = self.table()
        t["groups"]["bank_detector"]["members"] = [{"member": n, "dest": "bank_detector/" + os.path.basename(n),
                                                    "sha256": sha(b), "bytes": len(b)} for n, b in self.det]
        self.assert_stop(self.run_tape(t), "listed members not in the tar")

    def test_symlink_member_stop(self):
        self.write_tars(det_links=[("pscratch/x/lnk", "/etc/passwd")])
        self.assert_stop(self.run_tape(self.table()), "link or special file")

    def test_unlisted_members_never_written(self):
        self.assertEqual(self.run_tape(self.table()).returncode, 0)
        names = " ".join(self.staged())
        self.assertNotIn("cov2d.npz", names)
        self.assertNotIn("other.npz", names)

    def test_table_not_its_pin_refused(self):
        raw = json.dumps(self.table()).encode()
        p = os.path.join(self.d, "t.json")
        with open(p, "wb") as fh:
            fh.write(raw)
        r = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{p}:{'0' * 64}", "--groups",
                            "inputs,f0b,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                           input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not", r.stderr.decode())
        self.assertEqual(os.listdir(self.top), [])

    def test_handoff_a_b1_b2(self):
        # the real sequence in one root: step a's dirs exist, b1 writes the table (here a fixture table embedded the
        # way fill_embeds embeds the real one), b2 reads it by its pin with --dest-top ROOT; a's files are untouched
        os.chmod(self.top, 0o750)                          # as step a makes it (b1 refuses a looser root)
        os.makedirs(os.path.join(self.top, "bank"))
        os.makedirs(os.path.join(self.top, ".partial"))
        with open(os.path.join(self.top, "bank", "x.npy"), "wb") as fh:
            fh.write(b"bank")
        text = json.dumps(self.table(), indent=1, sort_keys=True) + "\n"
        put = sub_root(read("put_table_login.py"), self.top)
        i = put.index("\n", put.index("# --- TABLE")) + 1
        j = put.index("# --- end of TABLE")
        put = put[:i] + "TABLE = r'''" + text + "'''\nTABLE_SHA = \"" + sha(text.encode()) + "\"\n" + put[j:]
        r1 = subprocess.run([PY, "-I", "-B", "-S", "-"], input=put.encode(), stdout=subprocess.PIPE)
        self.assertEqual(r1.returncode, 0, r1.stdout)
        # the run stops before b2 (c failed, say): the rerun's b1 accepts its own table and b2 then runs once
        r1b = subprocess.run([PY, "-I", "-B", "-S", "-"], input=put.encode(), stdout=subprocess.PIPE)
        self.assertEqual(r1b.returncode, 0, r1b.stdout)
        self.assertIn(b"already in place", r1b.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.top, "logs-stage")))
        tab = os.path.join(self.top, "f0-stage-table.json")
        r2 = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{tab}:{sha(text.encode())}", "--groups",
                             "inputs,f0b,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                            input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(open(os.path.join(self.top, "bank", "x.npy"), "rb").read(), b"bank")
        self.assertEqual(len(os.listdir(os.path.join(self.top, "bank_detector"))), 24)
        # a second b2 refuses (logs-stage is exclusive) and changes nothing
        r3 = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{tab}:{sha(text.encode())}", "--groups",
                             "inputs,f0b,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                            input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r3.returncode, 2)
        self.assertEqual(len(os.listdir(os.path.join(self.top, "bank_detector"))), 24)

    def test_groups_must_be_both(self):
        raw = json.dumps(self.table()).encode()
        p = os.path.join(self.d, "t.json")
        with open(p, "wb") as fh:
            fh.write(raw)
        r = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{p}:{sha(raw)}", "--groups", "inputs",
                            "--dest-top", self.top, "--hsi", self.hsi], input=read("stage_tape_f0.py", "rb"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 2)
        self.assertIn("exactly inputs, f0b and bank_detector", r.stderr.decode())
        r = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{p}:{sha(raw)}", "--groups", "inputs,bank_detector",
                            "--dest-top", self.top, "--hsi", self.hsi], input=read("stage_tape_f0.py", "rb"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(os.listdir(self.top), [])


def sub_root(src, root):
    new, n = re.subn(r'^ROOT = ".*"$', 'ROOT = "%s"' % root, src, flags=re.M)
    assert n == 1
    return new


class PutTable(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="f0p-", dir=os.environ.get("TMPDIR"))
        self.root = os.path.realpath(self.d)
        self.src = sub_root(read("put_table_login.py"), self.root)

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_put(self, src=None):
        return subprocess.run([PY, "-I", "-B", "-S", "-"], input=(src or self.src).encode(), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=False)

    def test_happy_and_rerun(self):
        r = self.run_put()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        p = os.path.join(self.root, "f0-stage-table.json")
        self.assertEqual(open(p, "rb").read(), read("tables/f0-stage-table.json", "rb"))
        self.assertEqual(stat.S_IMODE(os.lstat(p).st_mode), 0o444)
        r = self.run_put()
        self.assertEqual(r.returncode, 0)
        self.assertIn(b"already in place", r.stdout)

    def test_existing_other_file_refused(self):
        with open(os.path.join(self.root, "f0-stage-table.json"), "w") as fh:
            fh.write("{}")
        r = self.run_put()
        self.assertEqual(r.returncode, 9)
        self.assertEqual(open(os.path.join(self.root, "f0-stage-table.json")).read(), "{}")

    def test_existing_0444_other_bytes_refused(self):
        p = os.path.join(self.root, "f0-stage-table.json")
        with open(p, "wb") as fh:
            fh.write(read("tables/f0-stage-table.json", "rb")[:-1])          # one byte short, as an interrupted write
        os.chmod(p, 0o444)
        r = self.run_put()
        self.assertEqual(r.returncode, 9)
        self.assertIn(b"is not the table", r.stdout)

    def test_existing_right_bytes_wrong_mode_refused(self):
        p = os.path.join(self.root, "f0-stage-table.json")
        with open(p, "wb") as fh:
            fh.write(read("tables/f0-stage-table.json", "rb"))
        os.chmod(p, 0o644)
        r = self.run_put()
        self.assertEqual(r.returncode, 9)
        self.assertEqual(stat.S_IMODE(os.lstat(p).st_mode), 0o644)

    def test_root_open_to_group_or_others_refused(self):
        for mode in (0o770, 0o755, 0o701):
            os.chmod(self.root, mode)
            r = self.run_put()
            self.assertEqual(r.returncode, 9, oct(mode))
            self.assertIn(b"group-writable or open to others", r.stdout)
            self.assertFalse(os.path.exists(os.path.join(self.root, "f0-stage-table.json")))
        os.chmod(self.root, 0o750)
        self.assertEqual(self.run_put().returncode, 0)

    def test_no_root_refused(self):
        r = self.run_put(sub_root(read("put_table_login.py"), self.root + "/absent"))
        self.assertEqual(r.returncode, 9)

    def test_tampered_embed_refused(self):
        r = self.run_put(self.src.replace('"dest_top"', '"dest_tOp"', 1))
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(os.path.join(self.root, "f0-stage-table.json")))


def run_lstat(d, paths):
    src = read("lstat_inplace_login.py")
    src = re.sub(r"^PATHS = \[.*?^\]$", "PATHS = %s" % json.dumps(paths), src, flags=re.M | re.S)
    src = src.replace('PREFIX = "/pscratch/sd/j/josephrb/"', 'PREFIX = "%s/"' % d)
    r = subprocess.run([PY, "-I", "-B", "-S", "-"], input=src.encode(), stdout=subprocess.PIPE)
    return r.returncode, r.stdout.decode().splitlines()


class Lstat(unittest.TestCase):
    def test_ancestor_link_stops_and_leaf_untouched(self):
        d = os.path.realpath(tempfile.mkdtemp(prefix="f0l-", dir=os.environ.get("TMPDIR")))
        try:
            os.makedirs(d + "/elsewhere/sub")
            with open(d + "/elsewhere/sub/f", "w") as fh:
                fh.write("x")
            os.symlink(d + "/elsewhere", d + "/via")
            good = d + "/real/g"
            os.makedirs(d + "/real")
            with open(good, "w") as fh:
                fh.write("y")
            rc, lines = run_lstat(d, [d + "/via/sub/f", good])
            self.assertEqual(rc, 3)
            self.assertEqual(json.loads(lines[0]), {"path": d + "/via/sub/f", "state": "ancestor-not-dir",
                                                    "at": d + "/via"})
            self.assertEqual(json.loads(lines[1])["state"], "present")
            self.assertTrue(lines[-1].startswith("F0-STAGE-C DONE paths=2 absent=0 symlinks=1 "), lines[-1])
        finally:
            shutil.rmtree(d)

    def test_ancestor_swapped_during_walk_stops(self):
        # read 3 / director: an ancestor replaced after the first walk (by a link, or by another directory) -> exit 3
        for kind in ("link", "directory"):
            d = os.path.realpath(tempfile.mkdtemp(prefix="f0l-", dir=os.environ.get("TMPDIR")))
            try:
                for top in ("real", "elsewhere"):
                    os.makedirs(d + "/%s/sub" % top)
                    with open(d + "/%s/sub/leaf" % top, "w") as fh:
                        fh.write("x")
                leaf = d + "/real/sub/leaf"
                swap = ('os.rename(%r, %r); os.symlink(%r, %r)' % (d + "/real", d + "/real.moved", d + "/elsewhere", d + "/real")
                        if kind == "link" else
                        'os.rename(%r, %r); os.rename(%r, %r)' % (d + "/real", d + "/real.moved", d + "/elsewhere", d + "/real"))
                pre = ("import os\n_real_lstat = os.lstat\n_done = []\n"
                       "def _lstat(p, *a, **k):\n    r = _real_lstat(p, *a, **k)\n"
                       "    if p == %r and not _done:\n        _done.append(1); %s\n    return r\n"
                       "os.lstat = _lstat\n" % (leaf, swap))
                src = read("lstat_inplace_login.py")
                src = re.sub(r"^PATHS = \[.*?^\]$", "PATHS = %s" % json.dumps([leaf]), src, flags=re.M | re.S)
                src = pre + src.replace('PREFIX = "/pscratch/sd/j/josephrb/"', 'PREFIX = "%s/"' % d)
                r = subprocess.run([PY, "-I", "-B", "-S", "-"], input=src.encode(), stdout=subprocess.PIPE)
                lines = r.stdout.decode().splitlines()
                self.assertEqual(r.returncode, 3, (kind, lines))
                self.assertEqual(json.loads(lines[0]), {"path": leaf, "state": "ancestor-changed", "at": d + "/real"})
            finally:
                shutil.rmtree(d)

    def test_lstat_error_is_exit_3_not_a_traceback(self):
        # cov2d (fence at 4f429807, note 1): a permission error under a closed directory exits 3 with a JSON line
        d = os.path.realpath(tempfile.mkdtemp(prefix="f0l-", dir=os.environ.get("TMPDIR")))
        try:
            os.makedirs(d + "/shut/in")
            os.chmod(d + "/shut", 0)
            rc, lines = run_lstat(d, [d + "/shut/in/leaf"])
            self.assertEqual(rc, 3, lines)
            self.assertEqual(json.loads(lines[0])["state"], "lstat-error")
            self.assertTrue(lines[-1].startswith("F0-STAGE-C DONE paths=1 absent=0 symlinks=1 "), lines[-1])
        finally:
            os.chmod(d + "/shut", 0o755)
            shutil.rmtree(d)

    def test_leaf_link_counted_and_left_out_of_oldest(self):
        d = os.path.realpath(tempfile.mkdtemp(prefix="f0l-", dir=os.environ.get("TMPDIR")))
        try:
            t = d + "/target"
            with open(t, "w") as fh:
                fh.write("x")
            os.utime(t, (time.time() - 2 * 86400, time.time() - 2 * 86400))
            os.symlink(t, d + "/ln")
            os.utime(d + "/ln", (time.time() - 40 * 86400, time.time() - 40 * 86400), follow_symlinks=False)
            rc, lines = run_lstat(d, [d + "/ln", t])
            self.assertEqual(rc, 3)
            self.assertTrue(json.loads(lines[0])["symlink"])
            self.assertTrue(lines[-1].startswith("F0-STAGE-C DONE paths=2 absent=0 symlinks=1 oldest_atime_days=2.0"),
                            lines[-1])
        finally:
            shutil.rmtree(d)

    def test_lstat_only(self):
        d = tempfile.mkdtemp(prefix="f0l-", dir=os.environ.get("TMPDIR"))
        try:
            a = os.path.join(d, "a")
            with open(a, "w") as fh:
                fh.write("x")
            os.utime(a, (time.time() - 3 * 86400, time.time() - 9 * 86400))
            before = os.lstat(a).st_atime_ns
            src = read("lstat_inplace_login.py")
            src = re.sub(r"^PATHS = \[.*?^\]$", "PATHS = %s" % json.dumps([a, a + ".gone"]), src, flags=re.M | re.S)
            src = src.replace('PREFIX = "/pscratch/sd/j/josephrb/"', 'PREFIX = "%s/"' % d)
            r = subprocess.run([PY, "-I", "-B", "-S", "-"], input=src.encode(), stdout=subprocess.PIPE)
            self.assertEqual(r.returncode, 0)
            lines = r.stdout.decode().splitlines()
            self.assertTrue(lines[-1].startswith("F0-STAGE-C DONE paths=2 absent=1 symlinks=0 oldest_atime_days="),
                            lines[-1])
            self.assertFalse(json.loads(lines[0])["symlink"])
            self.assertNotIn("realpath", json.loads(lines[0]))
            self.assertAlmostEqual(json.loads(lines[0])["atime_age_days"], 3.0, places=1)
            self.assertEqual(os.lstat(a).st_atime_ns, before)
        finally:
            shutil.rmtree(d)

    def test_embedded_list_is_the_table(self):
        src = read("lstat_inplace_login.py")
        m = re.search(r"^PATHS = (\[.*?^\])$", src, re.M | re.S)
        self.assertEqual(json.loads(m.group(1)),
                         [r.split("\t")[0] for r in read("tables/f0-inplace.tsv").splitlines()[1:]])


def sub_bash(src, **kv):
    b0 = src.index("# --- environment-bound constants")
    b1 = src.index("# --- end of the block", b0)
    blk = src[b0:b1]
    for k, v in kv.items():
        blk, n = re.subn(r"^%s=.*$" % k, lambda m: "%s=%s" % (k, v), blk, flags=re.M)
        assert n == 1, k
    return src[:b0] + blk + src[b1:]


class Launcher(unittest.TestCase):
    def setUp(self):
        # the launcher's safe_dir needs a parent chain with no group/other write: this user's own temp dir
        base = fts.private_tmp_base()
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="f0c-", dir=base))
        fts.fleet_checkout(self.d)
        os.chmod(self.d, 0o700)
        for name in ("stage_bank_dtn.py", "put_table_login.py", "stage_tape_f0.py", "lstat_inplace_login.py"):
            shutil.copy(os.path.join(HERE, name), self.d)
        self.log = os.path.join(self.d, "ssh.log")
        self.lock = os.path.join(self.d, "window.lock")
        with open(self.lock, "w") as fh:
            fh.write("token=ACK-COV2D-F0STAGE-TEST\n")
        k = os.path.join(self.d, "k")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", k], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", k, "-I", "t", "-V", "-5m:+6h", k + ".pub"], check=True)
        self.cert = k + "-cert.pub"
        self.fake("ssh", "#!/bin/bash\nhost=\"${@: -2:1}\"; cmd=\"${@: -1}\"\n"
                         "s=$(shasum -a 256 | cut -d' ' -f1)\necho \"$host|$cmd|$s\" >> %s\n"
                         "[ -n \"$DROPLOCK\" ] && rm -f \"$DROPLOCK\"\n"
                         "case \"$cmd\" in *\"$FAILON\"*) [ -n \"$FAILON\" ] && exit 7;; esac\nexit 0\n" % self.log)
        self.fake("pmset", "#!/bin/sh\necho \"Now drawing from '${POWER:-AC Power}'\"\n")
        self.snap = os.path.join(self.d, "snap")

    def tearDown(self):
        shutil.rmtree(self.d)

    def fake(self, name, body):
        p = os.path.join(self.d, name)
        with open(p, "w") as fh:
            fh.write(body)
        os.chmod(p, 0o755)

    def launcher(self, **over):
        kv = dict(SSH=self.d + "/ssh", PMSET=self.d + "/pmset", LOCK=self.lock, CERT=self.cert, KEY=self.d + "/k",
                  OUTROOT=self.d + "/out", CAFF="", SNAPROOT=self.snap)
        kv.update(over)
        src = sub_bash(read("connect_f0_stage.sh"), **kv)
        p = os.path.join(self.d, "connect_f0_stage.sh")
        if os.path.exists(p):
            os.unlink(p)
        with open(p, "w") as fh:
            fh.write(src)
        return p, sha(src.encode())

    def run_l(self, p, gosha, token="ACK-COV2D-F0STAGE-TEST", *extra, env=None):
        e = dict(os.environ)
        e.update(env or {})
        return subprocess.run(["/bin/bash", p, gosha, token] + list(extra), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=e)

    def calls(self):
        return open(self.log).read().splitlines() if os.path.exists(self.log) else []

    def test_happy_order_and_bytes(self):
        p, s = self.launcher()
        r = self.run_l(p, s)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = [x.split("|") for x in self.calls()]
        self.assertEqual([x[0] for x in c], ["dtn01.nersc.gov"] + ["saul.nersc.gov"] * 3)
        for (host, cmd, got), f in zip(c, ("stage_bank_dtn.py", "put_table_login.py", "lstat_inplace_login.py",
                                           "stage_tape_f0.py")):
            self.assertEqual(got, sha(read(f, "rb")), f)
        self.assertIn("--table /pscratch/sd/j/josephrb/eav139-f0-stage-20261213/f0-stage-table.json:"
                      + sha(read("tables/f0-stage-table.json", "rb")), c[3][1])
        self.assertIn("--groups inputs,f0b,bank_detector --dest-top /pscratch/sd/j/josephrb/eav139-f0-stage-20261213",
                      c[3][1])
        self.assertTrue(c[1][1].startswith("exec timeout -k 10 300 env -i "))
        self.assertTrue(c[2][1].startswith("exec timeout -k 10 300 env -i "))
        self.assertNotIn("env -i", c[3][1])

    def test_check_only_connects_nothing(self):
        p, s = self.launcher()
        r = self.run_l(p, s, "ACK-COV2D-F0STAGE-TEST", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls(), [])

    def test_gates(self):
        p, s = self.launcher()
        self.assertEqual(self.run_l(p, "0" * 64).returncode, 3)
        self.assertEqual(self.run_l(p, s, "NOT-A-TOKEN").returncode, 2)
        self.assertEqual(self.run_l(p, s, "ACK-COV2D-OTHER").returncode, 3)
        fts.refuse_power(self.d, lambda: None)   # Linux: an allowlist without this host; Darwin: the POWER below
        self.assertEqual(self.run_l(p, s, env={"POWER": "Battery Power"}).returncode, 3)
        self.assertEqual(self.calls(), [])

    def test_pinned_script_changed(self):
        p, s = self.launcher()
        with open(os.path.join(self.d, "stage_tape_f0.py"), "a") as fh:
            fh.write("# x\n")
        r = self.run_l(p, s)
        self.assertEqual(r.returncode, 3)
        self.assertIn("not the pinned", r.stdout)
        self.assertEqual(self.calls(), [])

    def test_failing_step_stops_the_sequence(self):
        p, s = self.launcher()
        r = self.run_l(p, s, env={"FAILON": "env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3"})
        self.assertEqual(r.returncode, 7)
        self.assertEqual(len(self.calls()), 1)              # a failed: nothing after it
        os.unlink(self.log)
        shutil.rmtree(self.d + "/out")                     # the OUT name has one-second resolution
        r = self.run_l(p, s, env={"FAILON": "--groups inputs,f0b,bank_detector"})
        self.assertEqual(r.returncode, 7)
        self.assertEqual(len(self.calls()), 4)              # b2 is last

    def test_window_released_mid_run_stops(self):
        p, s = self.launcher()
        r = self.run_l(p, s, env={"DROPLOCK": self.lock})
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("window not held", r.stdout)

    def test_short_cert_refused(self):
        k = os.path.join(self.d, "k2")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", k], check=True)
        subprocess.run(["ssh-keygen", "-q", "-s", k, "-I", "t", "-V", "-5m:+3h", k + ".pub"], check=True)
        p, s = self.launcher(CERT=k + "-cert.pub")
        r = self.run_l(p, s)
        self.assertEqual(r.returncode, 4)
        self.assertEqual(self.calls(), [])


    def test_cert_gate_is_unpiped_and_prints_only_seconds(self):
        # director 12-13 Option A: ssh-keygen's own rc gates (a failing ssh-keygen that still prints a far Valid line
        # is refused), and the OUT carries no cert field but the seconds left
        fk = os.path.join(self.d, "fakebin")
        os.mkdir(fk)
        with open(os.path.join(fk, "ssh-keygen"), "w") as fh:
            fh.write("#!/bin/sh\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\nexit 1\n")
        os.chmod(os.path.join(fk, "ssh-keygen"), 0o755)
        p, s = self.launcher()
        r = self.run_l(p, s, env={"PATH": fk + ":" + os.environ["PATH"]})
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("has -1 s left", r.stdout)
        self.assertEqual(self.calls(), [])
        p, s = self.launcher(CERT=os.path.join(self.d, "absent-cert.pub"))
        r = self.run_l(p, s)
        self.assertEqual(r.returncode, 4)
        p, s = self.launcher()
        r = self.run_l(p, s, "ACK-COV2D-F0STAGE-TEST", "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for field in ("Valid:", "Type:", "Principals", "Signing CA", "Key ID", "Serial"):
            self.assertNotIn(field, r.stdout + r.stderr)


    def fake_keygen(self, listing):
        fk = os.path.join(self.d, "fakekg")
        os.makedirs(fk, exist_ok=True)
        with open(os.path.join(fk, "ssh-keygen"), "w") as fh:
            fh.write("#!/bin/sh\ncat <<'X'\n%sX\n" % listing)
        os.chmod(os.path.join(fk, "ssh-keygen"), 0o755)
        return {"PATH": fk + ":" + os.environ["PATH"]}

    def test_cert_validity_bound_to_one_valid_line(self):
        # read 3 / director: a Valid line inside another field, zero Valid lines, or two, are each refused
        far, old = "2099-01-01T00:00:00", "2000-01-01T00:00:00"
        head = "/k-cert.pub:\n        Type: ssh-ed25519-cert-v01@openssh.com user certificate\n"
        cases = {
            "only inside Key ID": head + '        Key ID: "Valid: from 2026-01-01T00:00:00 to %s"\n' % far,
            "inside Key ID and a real expired line": head + '        Key ID: "Valid: from 2026-01-01T00:00:00 to %s"\n'
                                                     "        Valid: from 1999-01-01T00:00:00 to %s\n" % (far, old),
            "inside another field, unquoted": head + "        Critical Options: Valid: from 2026-01-01T00:00:00 to %s\n" % far,
            "not valid": head + "        Not Valid: from 2026-01-01T00:00:00 to %s\n" % far,
            "invalid": head + "        invalid: from 2026-01-01T00:00:00 to %s\n" % far,
            "empty date": head + "        Valid: from 2026-01-01T00:00:00 to \n",
            "garbled date shape": head + "        Valid: from 2026-01-01T00:00:00 to 20990101\n",
            "impossible date": head + "        Valid: from 2026-01-01T00:00:00 to 2099-13-45T99:99:99\n",
            "garbled from date": head + "        Valid: from forever to %s\n" % far,
            "trailing text": head + "        Valid: from 2026-01-01T00:00:00 to %s extra\n" % far,
            "zero": head + '        Key ID: "t"\n',
            "two": head + "        Valid: from 2026-01-01T00:00:00 to %s\n        Valid: from 1999-01-01T00:00:00 to %s\n"
                   % (far, old),
        }
        for name, listing in cases.items():
            p, s = self.launcher()
            r = self.run_l(p, s, "ACK-COV2D-F0STAGE-TEST", "--check-only", env=self.fake_keygen(listing))
            self.assertEqual(r.returncode, 4, name + ": " + r.stdout)
            self.assertIn("has -1 s left", r.stdout, name)
            self.assertNotIn("2099", r.stdout + r.stderr, name)
        p, s = self.launcher()                               # the control: one real line, far off, passes
        r = self.run_l(p, s, "ACK-COV2D-F0STAGE-TEST", "--check-only",
                       env=self.fake_keygen(head + "        Valid: from 2026-01-01T00:00:00 to %s\n" % far))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_step_cert_not_a_number_stops_before_ssh(self):
        # read 3: certleft's second answer (step a's re-check) is not an integer -> STOP 4, ssh never runs
        fk = os.path.join(self.d, "fakedate")
        os.mkdir(fk)
        cnt = os.path.join(self.d, "date-j-count")
        with open(os.path.join(fk, "date"), "w") as fh:
            fh.write('#!/bin/bash\ncase " $* " in *" -j "*|*" -d "*) n=$(cat "%s" 2>/dev/null || echo 0); echo $((n+1)) > "%s"\n'
                     '  [ "$n" -ge 1 ] && { echo "4102444800 junk"; exit 0; } ;; esac\nexec /bin/date "$@"\n' % (cnt, cnt))
        os.chmod(os.path.join(fk, "date"), 0o755)
        p, s = self.launcher()
        r = self.run_l(p, s, env={"PATH": fk + ":" + os.environ["PATH"]})
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("STOP before step a", r.stdout)
        self.assertEqual(self.calls(), [])
        self.assertNotIn("junk", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
