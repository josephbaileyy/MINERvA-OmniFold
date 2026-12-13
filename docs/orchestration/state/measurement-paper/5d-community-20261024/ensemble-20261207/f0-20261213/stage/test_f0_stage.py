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
REPO = os.environ.get("F0_REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True,
                                                   stdout=subprocess.PIPE, text=True).stdout.strip()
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

    def test_bprime_stream_differs(self):
        msg = self.build_with("bprime_out", lambda b: b.replace(b"4785049600 bytes", b"4785049601 bytes"))
        self.assertIn("B' record vs the 12-08 table", msg)

    def test_protected_set_changes(self):
        msg = self.build_with("prot", lambda b: b + b"/pscratch/sd/j/josephrb/x\n")
        self.assertIn("not the 36", msg)


class Static(unittest.TestCase):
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
            d = udiff(show(orig).decode(), read(mine), orig, mine)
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
        self.d = tempfile.mkdtemp(prefix="f0t-", dir=os.environ.get("TMPDIR"))
        self.top = os.path.join(self.d, "top")
        os.mkdir(self.top)
        self.hp = os.path.join(self.d, "hpss")
        os.mkdir(self.hp)
        self.inp = [("pscratch/x/of_inputs_5d.npz", b"O" * 5000), ("pscratch/x/bkg_dump.npz", b"B" * 300)]
        self.det = [(f"pscratch/x/bank_detector/D{i}.npy", bytes([65 + i]) * (100 + i)) for i in range(24)]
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
        with open(os.path.join(self.hp, "shared_inputs.tar"), "wb") as fh:
            fh.write(self.tin)
        with open(os.path.join(self.hp, "stream.tar"), "wb") as fh:
            fh.write(self.tdet)

    def table(self, **over):
        t = {"schema": "tapestage/1", "dest_top": self.top, "groups": {
            "inputs": {"source": {"hpss": "/home/j/x/shared_inputs.tar", "bytes": len(self.tin),
                                  "md5": hashlib.md5(self.tin).hexdigest(), "sha256": None, "pscratch_copy": None},
                       "members": [{"member": n, "dest": "inputs/" + os.path.basename(n), "sha256": sha(b),
                                    "bytes": len(b)} for n, b in self.inp]},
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
                               "inputs,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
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
                      + ["bank_detector/" + os.path.basename(n) for n, _ in self.det])
        self.assertEqual(files, want)
        for n, b in self.inp + self.det:
            g = "inputs" if "bank_detector" not in n else "bank_detector"
            p = os.path.join(self.top, g, os.path.basename(n))
            self.assertEqual(open(p, "rb").read(), b)
            self.assertEqual(stat.S_IMODE(os.lstat(p).st_mode), 0o444)
        rec = json.loads(open(os.path.join(self.top, "RECEIPT.json")).read())
        self.assertEqual(rec["verdict"], "PASS")
        self.assertEqual(rec["files"], 26)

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
                            "inputs,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                           input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not", r.stderr.decode())
        self.assertEqual(os.listdir(self.top), [])

    def test_handoff_a_b1_b2(self):
        # the real sequence in one root: step a's dirs exist, b1 writes the table (here a fixture table embedded the
        # way fill_embeds embeds the real one), b2 reads it by its pin with --dest-top ROOT; a's files are untouched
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
        tab = os.path.join(self.top, "f0-stage-table.json")
        r2 = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{tab}:{sha(text.encode())}", "--groups",
                             "inputs,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
                            input=read("stage_tape_f0.py", "rb"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(open(os.path.join(self.top, "bank", "x.npy"), "rb").read(), b"bank")
        self.assertEqual(len(os.listdir(os.path.join(self.top, "bank_detector"))), 24)
        # a second b2 refuses (logs-stage is exclusive) and changes nothing
        r3 = subprocess.run([PY, "-I", "-B", "-S", "-", "--table", f"{tab}:{sha(text.encode())}", "--groups",
                             "inputs,bank_detector", "--dest-top", self.top, "--hsi", self.hsi],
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
        self.assertIn("exactly inputs and bank_detector", r.stderr.decode())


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

    def test_no_root_refused(self):
        r = self.run_put(sub_root(read("put_table_login.py"), self.root + "/absent"))
        self.assertEqual(r.returncode, 9)

    def test_tampered_embed_refused(self):
        r = self.run_put(self.src.replace('"dest_top"', '"dest_tOp"', 1))
        self.assertEqual(r.returncode, 9)
        self.assertFalse(os.path.exists(os.path.join(self.root, "f0-stage-table.json")))


class Lstat(unittest.TestCase):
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
            self.assertEqual(json.loads(lines[0])["realpath"], os.path.realpath(a))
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
        base = os.path.realpath(subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], check=True,
                                               stdout=subprocess.PIPE, text=True).stdout.strip())
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="f0c-", dir=base))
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
        self.assertIn("--groups inputs,bank_detector --dest-top /pscratch/sd/j/josephrb/eav139-f0-stage-20261213",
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
        r = self.run_l(p, s, env={"FAILON": "--groups inputs,bank_detector"})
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


if __name__ == "__main__":
    unittest.main()
