"""Tests of the §8 lateral re-dump package (local; no NERSC). Run: python3 -B test_latredump.py [-v]

- the committed table regenerates byte for byte from the committed records at its commit; the generator refuses
  every premise it checks (a changed task line, a --mcfile in a task line, a CFS / merged / inventory sha256 that
  disagrees, an unverified --mcfile copy, a missing receipt row, a producer that does not reproduce the code set, a
  latunf pin that is not the reference's, a missing roster row, a fence hit);
- fill_pins.py --check: every digest in latredump_login.sh and connect_latredump.sh is the file's;
- run_latredump.py on a fake world (fake dumper, guard and wrapper; srun replaced by nothing): the preflight and its
  refusals; the dump pass and tests (i)-(iii) (C-INPUT refuses before the dumper runs; (ii) measured, both ways);
  the main pass and test (iv) (only the lateral pins may change, each to the measured digest); the repeat pass and
  C-REPEAT (another node; check_rerun on the product; every other file bit for bit);
- the GPU step launcher: its default carries --gres=none, parse() refuses one without it, and every main and repeat
  step runs under it (job 62951480 ran its steps one at a time without it); check_packing.py on synthetic sacct blocks;
- sbatch_latredump.sh, latredump_login.sh and connect_latredump.sh with fake git, squeue, sacct, iris, lfs, sbatch,
  scontrol, ssh, pmset and ssh-keygen.
"""
import contextlib
import copy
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path[:0] = [str(HERE)]
import fill_pins  # noqa: E402
import make_latredump_tables as mlt  # noqa: E402
import run_latredump as rl  # noqa: E402
import check_packing as cp  # noqa: E402

TABLE_PATH = HERE / "tables/latredump.json"
TABLE = json.loads(TABLE_PATH.read_text())
COMMIT, PRODUCER = TABLE["commit"], TABLE["producer_commit"]
OTHER_PRODUCER = "abdc88c52b909cfc1eb658ae97bd9defc8f640e7"     # set A: s5p_numerics differs from the lateral set


def sha(b):
    return hashlib.sha256(b).hexdigest()


def have_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"], capture_output=True).returncode == 0


def committed(rel):
    """A file's bytes at the table's commit: the fixtures use committed records, never the working tree."""
    return subprocess.run(["git", "-C", str(REPO), "show", f"{COMMIT}:{rel}"], capture_output=True, check=True).stdout


def fake_bin(d, name, body):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


@unittest.skipUnless(have_commit(COMMIT) and have_commit(PRODUCER), "the record commits are not in this clone")
class Generator(unittest.TestCase):
    def build(self, overrides=None, producer=PRODUCER):
        """Run the generator with some committed files replaced: overrides maps a repo path to an edit function."""
        real = mlt.show

        def show(repo, commit, path, binary=False):
            out = real(repo, commit, path, binary=binary)
            if overrides and commit == COMMIT and path in overrides:
                text = out.decode() if binary else out
                text = overrides[path](text)
                return text.encode() if binary else text
            return out
        mlt.show = show
        try:
            return mlt.build(REPO, COMMIT, producer)
        finally:
            mlt.show = real

    def refuses(self, needle, overrides=None, producer=PRODUCER):
        with self.assertRaises(mlt.Refused) as cm:
            self.build(overrides, producer)
        self.assertIn(needle, str(cm.exception))

    def test_committed_table_regenerates(self):
        self.assertEqual(mlt.render(self.build()), TABLE_PATH.read_text())
        r = subprocess.run([sys.executable, "-I", str(HERE / "make_latredump_tables.py"), "--repo", str(REPO),
                            "--commit", COMMIT, "--producer", PRODUCER, "--check", str(HERE / "tables")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_table_content(self):
        self.assertEqual([e["endpoint"] for e in TABLE["endpoints"]], list(rl.ENDPOINTS))
        self.assertEqual(TABLE["mcfile"]["sha256"], "d40aea69235cdc98644e1bb3e622e579d6b81904c004c83fe50465079989f316")
        self.assertTrue(TABLE["mcfile"]["path"].startswith("/global/cfs/"))
        self.assertEqual(TABLE["cv_npz"]["sha256"], mlt.CV_SHA)
        for e in TABLE["endpoints"]:
            argv = e["dump"]["argv"]
            self.assertEqual(argv[argv.index("--mcfile") + 1], TABLE["mcfile"]["path"])
            self.assertEqual(argv[argv.index("--cv-npz") + 1], mlt.STAGED_NPZ)
            self.assertTrue(e["source"]["path"].startswith(TABLE["cfs_dir"] + "/"))
            self.assertNotIn("/pscratch/sd/j/josephrb/MINERvA-OmniFold", " ".join(argv + e["unfold"]["argv"]))
            u = e["unfold"]["argv"]
            self.assertEqual(u[u.index("--expect-npz-sha256") + 1], "{NPZ_SHA}")
            self.assertEqual(u[u.index("--expect-bkg-sha256") + 1], "{BKG_SHA}")

    def test_mcfile_in_a_task_line_refuses(self):
        self.refuses("operand '--mcfile'", {mlt.S3_DUMP: lambda t: t.replace("\t--cv-npz\t", "\t--mcfile\t/x\t--cv-npz\t", 1)})
        self.refuses("operand '--mcfile'", {mlt.S2_DUMP[0]: lambda t: t.replace("\t--cv-npz\t", "\t--mcfile\t/x\t--cv-npz\t", 1)})

    def test_changed_task_operand_refuses(self):
        self.refuses("not the recorded lateral dump", {mlt.S3_DUMP: lambda t: t.replace("lat_BeamAngleY_0.npz", "x.npz", 1)})

    def test_cfs_sha_disagreement_refuses(self):
        first = TABLE["endpoints"][0]["source"]["sha256"]
        self.refuses("not one value", {f"{mlt.COPY}/SHA256SUMS.active.dst": lambda t: t.replace(first, "0" * 64, 1)})
        self.refuses("not one value", {mlt.MERGED: lambda t: t.replace(first, "1" * 64, 1)})

    def test_mcfile_record_refuses(self):
        row = f"S1_lateral_shifts\t{mlt.DUMPER}:157\t{TABLE['mcfile']['original']}\t"
        self.refuses("not the dumper's --mcfile default read",
                     {mlt.INPUTS: lambda t: t.replace(row, row.replace("runEventLoopMC", "runEventLoopMCx"), 1)})
        self.refuses("does not verify a CFS copy",
                     {mlt.INPUTS: lambda t: t.replace(TABLE["mcfile"]["sha256"], "2" * 64)})
        self.refuses("not one line equal to", {mlt.DUMPER: lambda t: t.replace("runEventLoopMC_MEFHC.root", "x.root")})
        self.refuses("does not verify a CFS copy",
                     {mlt.STAGE_JSON: lambda t: t.replace('"atime_moved": false', '"atime_moved": true')})

    def test_latunf_line_refuses(self):
        self.refuses("fixed operands", {mlt.S3_UNF: lambda t: t.replace("\t--iters\t5\t", "\t--iters\t4\t", 1)})
        self.refuses("does not unfold that endpoint's dump", {mlt.S3_UNF: lambda t: t.replace(
            "/lateral/lat_BeamAngleX_0.npz\t", "/lateral/lat_BeamAngleX_1.npz\t", 1)})

    def test_copy_log_refuses(self):
        self.refuses("does not record the destination sha256 match",
                     {f"{mlt.COPY}/copy.log": lambda t: t.replace("SHA256 MATCH: 10 active + 2 npz", "SHA256 MISMATCH")})

    def test_roster_row_refuses(self):
        new = mlt.show(REPO, COMMIT, mlt.ROSTER).replace("laterals\t", "lateral\t", 1)
        old_sha = mlt.ROSTER_SHA
        mlt.ROSTER_SHA = sha(new.encode())
        try:
            self.refuses("not exactly one `laterals` row", {mlt.ROSTER: lambda t: new})
        finally:
            mlt.ROSTER_SHA = old_sha

    def test_a_duplicated_roster_row_refuses(self):
        """codex read 1, Q4: G8 was killed only by an IndexError on an empty match; two matching rows make the mutant
        pass silently with hit[0], so this kill is a FAIL of the refusal itself."""
        src = mlt.show(REPO, COMMIT, mlt.ROSTER)
        lines = src.splitlines(keepends=True)
        row = next(l for l in lines if "\tlaterals\t" in l or l.startswith("laterals\t"))
        new = src.replace(row, row + row, 1)
        old_sha = mlt.ROSTER_SHA
        mlt.ROSTER_SHA = sha(new.encode())
        try:
            self.refuses("not exactly one `laterals` row", {mlt.ROSTER: lambda t: new})
        finally:
            mlt.ROSTER_SHA = old_sha

    def test_receipt_row_refuses(self):
        self.refuses("no single RECEIPT row", {mlt.RECEIPT: lambda t: t.replace(mlt.CV_SHA, "3" * 64)})

    def test_other_producer_refuses(self):
        self.refuses("is not tracked at", producer=OTHER_PRODUCER)          # no dumper at all
        real = mlt.code_set

        def tampered(repo, producer, meta):                               # the dumper is there; one code digest is not
            meta = json.loads(json.dumps(meta))
            meta["code_sha256"]["s5p_numerics.py"] = "5" * 64
            return real(repo, producer, meta)
        mlt.code_set = tampered
        try:
            self.refuses("not the reference's")
        finally:
            mlt.code_set = real

    def test_wrapper_pins_at_the_producer(self):
        self.assertEqual(set(TABLE["code_sha256"]) & set(mlt.WRAPPER_PINNED), set(mlt.WRAPPER_PINNED))
        self.refuses("not the wrapper's pin", {mlt.ESS: lambda t: t.replace(
            '"nd-unfolding/s5p_stage1_inspect.py": "26569afc', '"nd-unfolding/s5p_stage1_inspect.py": "36569afc', 1)})
        self.refuses("does not pin", {mlt.ESS: lambda t: t.replace('"nd-unfolding/xsec_nd.py"', '"nd-unfolding/x.py"', 1)})

    def test_latunf_pin_refuses(self):
        old = TABLE["endpoints"][3]["dump"]["old_npz_sha256"]
        self.refuses("not the reference's input digests", {mlt.S3_UNF: lambda t: t.replace(old, "4" * 64, 1)})

    def test_roster_refuses(self):
        self.refuses("not the roster the wrapper pins", {mlt.ROSTER: lambda t: t.replace("laterals\t", "lateral\t", 1)})

    def test_fence_hit_refuses(self):
        raw = mlt.show(REPO, COMMIT, mlt.FENCE)
        cfg = json.loads(raw)
        cfg["cov2d_protected_paths"][-1] = TABLE["cfs_dir"]
        new = json.dumps(cfg)
        old_sha = mlt.FENCE_SHA
        mlt.FENCE_SHA = sha(new.encode())
        try:
            self.refuses("lies under a cov2d protected path", {mlt.FENCE: lambda t: new})
        finally:
            mlt.FENCE_SHA = old_sha
        self.refuses("not the fence the wrapper pins", {mlt.FENCE: lambda t: t + " "})


class Pins(unittest.TestCase):
    def test_pins_are_current(self):
        r = subprocess.run([sys.executable, "-I", str(HERE / "fill_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_login_binds_the_table_and_driver(self):
        src = (HERE / "latredump_login.sh").read_text()
        self.assertIn(f'TSPEC="$HERE/tables/latredump.json:{sha(TABLE_PATH.read_bytes())}"', src)
        self.assertIn(f"PRODUCER={PRODUCER}\n", src)
        for f in ("run_latredump.py", "sbatch_latredump.sh", "tables/latredump.json"):
            self.assertIn(f"{sha((HERE / f).read_bytes())}  {HERE.relative_to(REPO).as_posix()}/{f}\n", src)
        for f in ("nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ensemble_common.py", "setup_salloc_env.sh"):
            self.assertIn(f"{sha((REPO / f).read_bytes())}  {f}\n", src)


FAKE_GUARD = r'''import runpy, sys
i = sys.argv.index("--")
script = sys.argv[i + 1]
sys.argv = [script] + sys.argv[i + 2:]
runpy.run_path(script, run_name="__main__")
'''

FAKE_DUMPER = r'''import hashlib, json, os, sys
import numpy as np
args = sys.argv[1:]
assert args[0] == "lateral"
o = dict(zip(args[1::2], args[2::2]))
ep = os.path.basename(o["--omnifile"]).split("_active_", 1)[1][:-5]
if os.environ.get("FAKE_DUMP_FAIL") == ep:
    sys.exit(4)
if os.environ.get("FAKE_DUMP_LINK") == ep:          # an output linked into a .tape directory, then a failure
    tape = os.path.join(os.path.dirname(os.path.dirname(o["--out"])), ".tape")
    os.makedirs(tape, exist_ok=True)
    with open(os.path.join(tape, "x.npz"), "wb") as fh:
        fh.write(b"TAPE")
    os.symlink(os.path.join(tape, "x.npz"), o["--out"])
    sys.exit(5)
with open(o["--out"], "xb") as fh:
    fh.write(b"SIGNAL:" + ep.encode())
npz = hashlib.sha256(open(o["--out"], "rb").read()).hexdigest()
meta = {"schema": "s5p-lateral-bkg-dump/1", "omnifile": o["--omnifile"], "npz": o["--out"], "npz_sha256": npz,
        "code_sha256": "c" * 64, "cv_npz": o["--cv-npz"], "seconds": 1.0}
if os.environ.get("FAKE_BKG_OTHER") == ep:
    meta["npz_sha256"] = "9" * 64
with open(o["--out-bkg"], "xb") as fh:
    np.savez(fh, bkg_w=np.arange(3.0), meta=np.array(json.dumps(meta)))
bkg = hashlib.sha256(open(o["--out-bkg"], "rb").read()).hexdigest()
if os.environ.get("FAKE_PRINT_WRONG") == ep:
    bkg = "8" * 64
print(json.dumps({"npz": o["--out"], "npz_sha256": npz, "bkg_sha256": bkg}))
'''

FAKE_WRAPPER = r'''import argparse, hashlib, json, os, sys
import numpy as np
ap = argparse.ArgumentParser()
for k in ("--writer", "--argv-json", "--table", "--reference", "--expect-reference-sha256", "--dtype", "--out",
          "--out-root", "--producer-repo"):
    ap.add_argument(k)
ap.add_argument("--make-table", action="store_true")
ap.add_argument("--input-root", action="append", default=[])
if os.environ.get("FAKE_ARGV_LOG"):                               # the exact argv, for the real wrapper's roots check
    with open(os.environ["FAKE_ARGV_LOG"], "a") as fh:
        fh.write(json.dumps(sys.argv[1:]) + "\n")
a = ap.parse_args()
argv = json.load(open(a.argv_json))
rest = [t for t in argv if t != "--pairs=-:-"]
assert len(rest) == len(argv) - 1, "the latunf argv keeps --pairs=-:-"
o = dict(zip(rest[0::2], rest[1::2]))
npz = hashlib.sha256(open(o["--npz"], "rb").read()).hexdigest()
assert npz == o["--expect-npz-sha256"], "signal pin"
if a.make_table:
    if os.environ.get("FAKE_TABLE_FAIL") == o["--tag"][4:]:
        sys.exit(1)
    with open(a.table, "xb") as fh:
        fh.write(b"TABLE:" + npz.encode())
    sys.exit(0)
tag = o["--tag"]
ep = tag[4:]
os.makedirs(a.out)
rec = {"node": os.environ.get("FAKE_WRAP_NODE") or os.environ.get("SLURMD_NODENAME"), "controls": {}}
if os.environ.get("FAKE_WRAP_STOP") == ep:
    rec.update(verdict="STOP", error="C-BIND: rerun does not reproduce the reference")
    json.dump(rec, open(os.path.join(a.out, "STOP.json"), "x"))
    sys.exit(8)
bkg = hashlib.sha256(open(o["--bkg"], "rb").read()).hexdigest()
with np.load(a.reference, allow_pickle=False) as z:                # the reference's arrays and its input pins
    x, shape, saved = z["xsec_flat"].copy(), z["shape"].copy(), json.loads(str(z["meta"]))
if os.environ.get("FAKE_ULP") == ep:                              # one ULP off, the wrapper reporting PASS anyway
    x[0] = np.nextafter(x[0], np.inf)
changes = {k: {"saved": saved[k], "remade": v} for k, v in (("input_npz_sha256", npz), ("bkg_dump_sha256", bkg))
           if saved[k] != v}
if os.environ.get("FAKE_WRAP_NOCHANGES") == ep:
    changes = {}
if os.environ.get("FAKE_WRAP_BADPIN") == ep:
    changes["bkg_dump_sha256"]["remade"] = "7" * 64
if os.environ.get("FAKE_WRAP_EXTRA") == ep:
    changes["code_sha256"] = {"saved": "x", "remade": "y"}
rec.update(verdict="FAIL" if os.environ.get("FAKE_WRAP_FAILV") == ep else "PASS",
           controls={"C-BIND": {"pass": os.environ.get("FAKE_WRAP_BINDFAIL") != ep,
                                "captured_equals_remade": os.environ.get("FAKE_WRAP_CAPTURED") != ep,
                                "captured_shape_equals_remade": os.environ.get("FAKE_WRAP_SHAPE") != ep,
                                "lateral_pin_changes": changes}})
if os.environ.get("FAKE_WRAP_FLAG1") == ep:                       # JSON 1 for every flag: == True, but not True
    rec["controls"]["C-BIND"].update({"pass": 1, "captured_equals_remade": 1, "captured_shape_equals_remade": 1})
prod = os.path.join(a.out, "product")
os.makedirs(os.path.join(prod, "ensemble-columns"))
os.makedirs(os.path.join(prod, "ensemble-union"))
meta = {"slurm_job": os.environ.get("SLURM_JOB_ID"), "seconds_unfold": 1.0, "tag": tag}
if os.environ.get("FAKE_NONDET_PRODUCT") == ep and os.environ.get("SLURM_JOB_ID") == "202":
    meta["tag"] = tag + "~"                                   # not a per-run field: check_rerun must refuse it
with open(os.path.join(prod, f"{tag}_b-_j-.npz"), "xb") as fh:
    np.savez(fh, xsec_flat=x, shape=shape, meta=np.array(json.dumps(meta)))
nondet = os.environ.get("FAKE_NONDET") == ep and os.environ.get("SLURM_JOB_ID") == "202"
with open(os.path.join(prod, "ensemble-columns", f"{tag}.w.npz"), "xb") as fh:
    fh.write(b"COL:" + x.tobytes() + (b"!" if nondet else b""))
with open(os.path.join(prod, "ensemble-union", f"{tag}.union.npz"), "xb") as fh:
    fh.write(b"UNI:" + x.tobytes())
if os.environ.get("FAKE_COLUMNS_LINK") == ep and os.environ.get("SLURM_JOB_ID") == "202":   # the repeat's columns
    tape = os.path.join(os.path.dirname(os.path.abspath(a.out)), ".tape", ep + "-columns")
    os.makedirs(os.path.dirname(tape), exist_ok=True)
    os.rename(os.path.join(prod, "ensemble-columns"), tape)
    os.symlink(tape, os.path.join(prod, "ensemble-columns"))
if os.environ.get("FAKE_PRODUCT_LINK") == ep:                     # the product directory: a link into a .tape path
    tape = os.path.join(os.path.dirname(os.path.abspath(a.out)), ".tape", ep)
    os.makedirs(os.path.dirname(tape), exist_ok=True)
    os.rename(prod, tape)
    os.symlink(tape, prod)
json.dump(rec, open(os.path.join(a.out, "run.json"), "x"))
sys.exit(3 if os.environ.get("FAKE_WRAP_RC") == ep else 0)
'''

#: an srun that runs the step and always exits 0: the driver must still read each step's own record
FAKE_SRUN_RC0 = r'''import subprocess, sys
a = sys.argv[1:]
if a[:1] == ["--job-name"]:
    a = a[2:]
subprocess.run(a)
sys.exit(0)
'''

#: an srun that logs its argv (one JSON line to FAKE_SRUN_LOG), drops its own options up to --job-name NAME and runs
#: the rest, exiting with the step's code
FAKE_SRUN_LOG = r'''import json, os, subprocess, sys
a = sys.argv[1:]
with open(os.environ["FAKE_SRUN_LOG"], "a") as fh:
    fh.write(json.dumps(a) + "\n")
a = a[a.index("--job-name") + 2:]
sys.exit(subprocess.run(a).returncode)
'''


class World:
    """A temporary wrapper checkout, producer clone, CFS directory and staged npz, with a table naming them."""

    def __init__(self, d):
        self.d = d
        self.W, self.P, cfs = d / "W", d / "PROD", d / "cfs"
        t = copy.deepcopy(TABLE)
        for rel in (t["fence"]["path"], t["roster"]["path"]):
            (self.W / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.W / rel).write_bytes(committed(rel))
        ens = self.W / "nd-unfolding/ensemble"
        ens.mkdir(parents=True)
        shutil.copy(REPO / "nd-unfolding/ensemble/ensemble_common.py", ens / "ensemble_common.py")
        (ens / "ensemble_data.py").write_text(FAKE_WRAPPER)
        (self.P / "nd-unfolding").mkdir(parents=True)
        (self.P / "nd-unfolding/mnv_guarded_run.py").write_text(FAKE_GUARD)
        (self.P / t["dumper"]["path"]).write_text(FAKE_DUMPER)
        (self.P / "nd-unfolding/s5p_numerics.py").write_text("# the lateral code set stand-in\n")
        t["dumper"]["sha256"] = sha(FAKE_DUMPER.encode())
        t["code_sha256"] = {"nd-unfolding/s5p_numerics.py": sha(b"# the lateral code set stand-in\n")}
        cfs.mkdir()
        t["cfs_dir"] = str(cfs)
        mc, cv = d / "mc.root", d / "of_inputs_5d.npz"
        mc.write_bytes(b"mcfile")
        cv.write_bytes(b"cv npz")
        st = os.lstat(cv)
        t["mcfile"].update(path=str(mc), sha256=sha(b"mcfile"))
        t["cv_npz"].update(path=str(cv), sha256=sha(b"cv npz"), size=st.st_size, mtime_ns=st.st_mtime_ns)
        for e in t["endpoints"]:
            src = cfs / e["source"]["path"].rsplit("/", 1)[1]
            src.write_bytes(b"ROOT:" + e["endpoint"].encode())
            e["source"].update(path=str(src), sha256=sha(src.read_bytes()))
            argv = e["dump"]["argv"]
            for flag, value in (("--omnifile", str(src)), ("--cv-npz", str(cv)), ("--mcfile", str(mc))):
                argv[argv.index(flag) + 1] = value
        # (ii) both ways: the first endpoint's new signal equals its pin, the others' do not
        t["endpoints"][0]["dump"]["old_npz_sha256"] = sha(b"SIGNAL:BeamAngleX_0")
        # stand-in references: the committed product's shape (xsec_flat, shape, meta), with the table's old pins
        import numpy as np
        for k, e in enumerate(t["endpoints"]):
            ref = self.W / e["reference"]["path"]
            ref.parent.mkdir(parents=True, exist_ok=True)
            meta = {"input_npz_sha256": e["dump"]["old_npz_sha256"], "bkg_dump_sha256": e["dump"]["old_bkg_sha256"]}
            with open(ref, "xb") as fh:
                np.savez(fh, xsec_flat=np.random.default_rng(k).random(16), shape=np.array([16]),
                         meta=np.array(json.dumps(meta)))
            e["reference"]["sha256"] = sha(ref.read_bytes())
        self.table = t
        self.write_table()

    def write_table(self):
        raw = json.dumps(self.table, indent=1, sort_keys=True).encode() + b"\n"
        self.tpath = self.d / f"table-{sha(raw)[:8]}.json"
        self.tpath.write_bytes(raw)
        self.spec = f"{self.tpath}:{sha(raw)}"

    def run(self, *args, node="nid001", job="101", srun_dump="[]", srun_gpu="[]", **env):
        e = dict(os.environ, SLURMD_NODENAME=node, SLURM_JOB_ID=job, **env)
        argv = [sys.executable, "-I", "-B", str(HERE / "run_latredump.py"), *args, "--wrapper", str(self.W),
                "--producer", str(self.P), "--table", self.spec, "--srun-dump-json", srun_dump, "--srun-gpu-json", srun_gpu]
        return subprocess.run(argv, capture_output=True, text=True, env=e, timeout=300)

    def dump(self, **env):
        return self.run("--pass", "dump", "--root", str(self.d / "dump"), **env)

    def main(self, **env):
        return self.run("--pass", "main", "--dumps", str(self.d / "dump"), "--root", str(self.d / "main"),
                        job="201", node="nid002", **env)

    def repeat(self, node="nid003", job="202", **env):
        return self.run("--pass", "repeat", "--dumps", str(self.d / "dump"), "--main-root", str(self.d / "main"),
                        "--root", str(self.d / "repeat"), job=job, node=node, **env)


@contextlib.contextmanager
def lookup_trap(banned):
    """In process: realpath, stat, lstat, open and os.open raise on any path under ``banned``; yields the hits."""
    from unittest import mock
    touched = []
    real = {"realpath": os.path.realpath, "stat": os.stat, "lstat": os.lstat, "open": open, "os.open": os.open,
            "readlink": os.readlink}

    def guard(name):
        def f(path, *args, **kw):
            v = os.path.abspath(os.fspath(path)) if isinstance(path, (str, bytes, os.PathLike)) else ""
            if any(v == b or v.startswith(b.rstrip("/") + "/") for b in banned):
                touched.append((name, v))
                raise PermissionError(f"{name} on CFS: {v}")
            return real[name](path, *args, **kw)
        return f
    with mock.patch("os.path.realpath", guard("realpath")), mock.patch("os.stat", guard("stat")), \
            mock.patch("os.lstat", guard("lstat")), mock.patch("builtins.open", guard("open")), \
            mock.patch("os.open", guard("os.open")), mock.patch("os.readlink", guard("readlink")):
        yield touched


class Driver(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-")).resolve()
        self.w = World(self.d)

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_preflight_passes_and_never_opens_cfs(self):
        for p in Path(self.w.table["cfs_dir"]).iterdir():
            p.chmod(0)                                    # unreadable: a preflight read would fail
        r = self.w.run("--pass", "preflight")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("preflight: 10 endpoints", r.stdout)

    def test_preflight_refusals(self):
        w = self.w
        good = copy.deepcopy(w.table)
        cases = [
            (lambda t: t["endpoints"].pop(), "the ten of §8"),
            (lambda t: t["endpoints"].__setitem__(slice(0, 2), t["endpoints"][1::-1]), "in order"),
            (lambda t: t["dumper"].update(sha256="0" * 64), "s5p_input_dumps.py is not"),
            (lambda t: t["code_sha256"].update({"nd-unfolding/s5p_numerics.py": "0" * 64}), "s5p_numerics.py"),
            (lambda t: t["endpoints"][2]["reference"].update(sha256="0" * 64), "reference"),
            (lambda t: t["endpoints"][1]["dump"]["argv"].__setitem__(-1, "/pscratch/x/.tape/b.npz"), ".tape"),
            (lambda t: t["endpoints"][1]["dump"]["argv"].__setitem__(
                t["endpoints"][1]["dump"]["argv"].index("--mcfile") + 1,
                "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root"),
             "protected"),
            (lambda t: t["cv_npz"].update(size=1), "receipted"),
            (lambda t: t["endpoints"][4]["source"].update(path="/elsewhere/x.root"), "CFS copy directory"),
            (lambda t: t.update(schema="other/1"), "schema"),
        ]
        for edit, needle in cases:
            w.table = copy.deepcopy(good)
            edit(w.table)
            w.write_table()
            r = w.run("--pass", "preflight")
            self.assertEqual(r.returncode, 2, needle + r.stdout + r.stderr)
            self.assertIn(needle, r.stderr)
        fence = w.W / good["fence"]["path"]
        orig = fence.read_bytes()
        cfg = json.loads(orig)
        cfg["cov2d_protected_paths"].pop()
        fence.write_bytes(json.dumps(cfg).encode())
        w.table = copy.deepcopy(good)
        w.table["fence"]["sha256"] = sha(fence.read_bytes())
        w.write_table()
        r = w.run("--pass", "preflight")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not 36", r.stderr)
        fence.write_bytes(orig)
        w.table = good
        w.write_table()
        r = w.run("--pass", "preflight")
        self.assertEqual(r.returncode, 0, r.stderr)
        bad = w.spec.rsplit(":", 1)[0] + ":" + "0" * 64
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "run_latredump.py"), "--pass", "preflight",
                            "--wrapper", str(w.W), "--producer", str(w.P), "--table", bad], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not", r.stderr)

    def test_full_chain(self):
        r = self.w.dump()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rec = json.loads((self.d / "dump/dump-run.json").read_text())
        self.assertTrue(rec["pass_all"])
        for e in rl.ENDPOINTS:
            row = rec["endpoints"][e]
            self.assertTrue(row["test_i"]["pass"], e)
            self.assertEqual(row["test_ii"]["equal"], e == "BeamAngleX_0", e)      # measured, both ways
            self.assertFalse(row["test_iii"]["equal"], e)
            self.assertEqual(row["test_iii"]["meta"]["npz_sha256"], row["test_ii"]["new"])
            self.assertIn("source_atime_moved", row)
            self.assertEqual(set(row["input_sha256"]), {row["cmd"][row["cmd"].index("--omnifile") + 1],
                                                        self.w.table["mcfile"]["path"], self.w.table["cv_npz"]["path"]})
        r = self.w.main()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        main = json.loads((self.d / "main/main-run.json").read_text())
        self.assertTrue(main["pass_all"])
        for e in rl.ENDPOINTS:
            argv = json.loads(Path(main["endpoints"][e]["argv_json"]["path"]).read_text())
            self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1], rec["endpoints"][e]["test_ii"]["new"])
            self.assertEqual(argv[argv.index("--expect-bkg-sha256") + 1], rec["endpoints"][e]["test_iii"]["new"])
            self.assertTrue(main["endpoints"][e]["test_iv"]["pass"])
        r = self.w.repeat()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertTrue(rep["pass"])
        self.assertEqual(rep["endpoints"]["BeamAngleX_0"]["nodes"], ["nid002", "nid003"])
        self.assertTrue(rep["endpoints"]["Muon_Energy_MINOS_1"]["products"]["product/lat_Muon_Energy_MINOS_1_b-_j-.npz"]["pass"])

    def test_c_input_refuses_before_the_dumper(self):
        src = Path(self.w.table["endpoints"][4]["source"]["path"])
        src.write_bytes(b"changed")
        r = self.w.dump()
        self.assertEqual(r.returncode, 3)
        row = json.loads((self.d / "dump/dump-run.json").read_text())["endpoints"]["MuonResolution_0"]
        self.assertEqual(row["verdict"], "STOP")
        self.assertIn("C-INPUT", row["error"])
        self.assertFalse((self.d / "dump/dumps/lat_MuonResolution_0.npz").exists())
        self.assertFalse((self.d / "dump/logs/MuonResolution_0.dumper.out").exists())
        self.assertTrue((self.d / "dump/dumps/lat_MuonResolution_1.npz").exists())   # the others still ran
        r = self.w.main()
        self.assertEqual(r.returncode, 2)
        self.assertIn("not a PASS", r.stderr)

    def test_test_i_failures(self):
        for env, e in (({"FAKE_DUMP_FAIL": "BeamAngleY_1"}, "BeamAngleY_1"),
                       ({"FAKE_PRINT_WRONG": "MuonResolution_1"}, "MuonResolution_1"),
                       ({"FAKE_BKG_OTHER": "Muon_Energy_MINOS_0"}, "Muon_Energy_MINOS_0")):
            shutil.rmtree(self.d / "dump", ignore_errors=True)
            r = self.w.dump(**env)
            self.assertEqual(r.returncode, 3, env)
            rec = json.loads((self.d / "dump/dump-run.json").read_text())
            self.assertFalse(rec["endpoints"][e]["test_i"]["pass"], env)
            self.assertFalse(rec["pass_all"])
            self.assertTrue(all(rec["endpoints"][x]["test_i"]["pass"] for x in rl.ENDPOINTS if x != e), env)

    def test_dump_pass_reads_each_record_not_only_the_step_rc(self):
        srun = self.d / "srun_rc0.py"
        srun.write_text(FAKE_SRUN_RC0)
        r = self.w.dump(srun_dump=json.dumps([sys.executable, str(srun)]), FAKE_DUMP_FAIL="BeamAngleY_1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        rec = json.loads((self.d / "dump/dump-run.json").read_text())
        row = rec["endpoints"]["BeamAngleY_1"]
        self.assertEqual((row["step"]["rc"], row["verdict"]), (0, "FAIL"))
        self.assertFalse(rec["pass_all"])

    def test_main_refusals_and_test_iv(self):
        self.assertEqual(self.w.dump().returncode, 0)
        dump = self.d / "dump/dumps/lat_BeamAngleY_0_bkg.npz"
        orig = dump.read_bytes()
        dump.write_bytes(orig + b"x")                               # changed after the dump pass's record
        r = self.w.main()
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not the dump pass's", r.stderr)
        dump.write_bytes(orig)
        for env, e in (({"FAKE_WRAP_STOP": "BeamAngleX_1"}, "BeamAngleX_1"),
                       ({"FAKE_WRAP_BADPIN": "MuonResolution_0"}, "MuonResolution_0"),
                       ({"FAKE_WRAP_EXTRA": "Muon_Energy_MINERvA_1"}, "Muon_Energy_MINERvA_1"),
                       ({"FAKE_WRAP_BINDFAIL": "BeamAngleY_0"}, "BeamAngleY_0"),
                       ({"FAKE_WRAP_FAILV": "Muon_Energy_MINOS_1"}, "Muon_Energy_MINOS_1"),
                       ({"FAKE_ULP": "BeamAngleX_1"}, "BeamAngleX_1"),                 # the wrapper says PASS
                       ({"FAKE_WRAP_NOCHANGES": "MuonResolution_1"}, "MuonResolution_1"),
                       ({"FAKE_WRAP_CAPTURED": "Muon_Energy_MINOS_0"}, "Muon_Energy_MINOS_0"),
                       ({"FAKE_WRAP_SHAPE": "Muon_Energy_MINERvA_1"}, "Muon_Energy_MINERvA_1"),
                       ({"FAKE_WRAP_FLAG1": "BeamAngleY_1"}, "BeamAngleY_1"),            # flags must be True
                       ({"FAKE_PRODUCT_LINK": "MuonResolution_1"}, "MuonResolution_1")):  # B2     # C-BIND's shape flag
            shutil.rmtree(self.d / "main", ignore_errors=True)
            r = self.w.main(**env)
            self.assertEqual(r.returncode, 3, env)
            rec = json.loads((self.d / "main/main-run.json").read_text())
            self.assertFalse(rec["endpoints"][e]["test_iv"]["pass"], env)
            self.assertTrue(all(rec["endpoints"][x]["test_iv"]["pass"] for x in rl.ENDPOINTS if x != e), env)
        shutil.rmtree(self.d / "main")
        r = self.w.main(FAKE_TABLE_FAIL="BeamAngleY_1")
        self.assertEqual(r.returncode, 3)
        self.assertIn("a table step failed", r.stderr)
        self.assertEqual(json.loads((self.d / "main/main-run.json").read_text())["error"], "a table step failed")
        shutil.rmtree(self.d / "main")
        r = self.w.main(FAKE_WRAP_RC="BeamAngleX_0")                # a PASS record from a step that exited 3
        self.assertEqual(r.returncode, 3)
        rec = json.loads((self.d / "main/main-run.json").read_text())
        self.assertEqual(rec["endpoints"]["BeamAngleX_0"]["step"]["rc"], 3)
        self.assertTrue(rec["endpoints"]["BeamAngleX_0"]["test_iv"]["pass"])
        self.assertFalse(rec["pass_all"])
        r = self.w.main()
        self.assertEqual(r.returncode, 2)                           # an existing root is never reused
        self.assertIn("never reused", r.stderr)

    def test_repeat_refusals_and_c_repeat(self):
        self.assertEqual(self.w.dump().returncode, 0)
        self.assertEqual(self.w.main().returncode, 0)
        r = self.w.repeat(node="nid002")
        self.assertEqual(r.returncode, 2)
        self.assertIn("main pass's node", r.stderr)
        t = Path(json.loads((self.d / "main/main-run.json").read_text())["endpoints"]["BeamAngleY_1"]["table"]["path"])
        orig = t.read_bytes()
        t.chmod(0o600)
        t.write_bytes(orig + b"!")
        r = self.w.repeat()
        self.assertEqual(r.returncode, 2)
        self.assertIn("not the one its record names", r.stderr)
        t.write_bytes(orig)
        r = self.w.repeat(job="201")                                # the main pass's job id
        self.assertEqual(r.returncode, 3)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertIn("two named Slurm jobs", rep["endpoints"]["BeamAngleX_0"]["error"])
        shutil.rmtree(self.d / "repeat")
        r = self.w.repeat(FAKE_NONDET="Muon_Energy_MINOS_1")
        self.assertEqual(r.returncode, 3)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertFalse(rep["pass"])
        self.assertIn("bytes differ", rep["endpoints"]["Muon_Energy_MINOS_1"]["error"])
        self.assertTrue(rep["endpoints"]["BeamAngleX_0"]["pass"])
        for env, e, needle in (({"FAKE_NONDET_PRODUCT": "BeamAngleY_0"}, "BeamAngleY_0", "check_rerun fails"),
                               ({"FAKE_COLUMNS_LINK": "BeamAngleY_1"}, "BeamAngleY_1", "a symlink"),   # B2: the directory check, before listing
                               ({"FAKE_WRAP_NODE": "nid002"}, "BeamAngleX_0", "ANOTHER named node")):
            shutil.rmtree(self.d / "repeat")
            r = self.w.repeat(**env)
            self.assertEqual(r.returncode, 3, env)
            rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
            self.assertIn(needle, rep["endpoints"][e]["error"], env)
        mr = self.d / "main/main-run.json"
        text = mr.read_text()
        self.assertEqual(text.count('"pass": "main"'), 1)
        mr.write_text(text.replace('"pass": "main"', '"pass": "dump"'))
        shutil.rmtree(self.d / "repeat")
        r = self.w.repeat()
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not a main pass", r.stderr)

    def test_iv_records_the_drivers_own_comparison_and_the_exact_pin_changes(self):
        self.assertEqual(self.w.dump().returncode, 0)
        r = self.w.main(FAKE_ULP="BeamAngleY_1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        rec = json.loads((self.d / "main/main-run.json").read_text())
        bad, good = rec["endpoints"]["BeamAngleY_1"]["test_iv"], rec["endpoints"]["BeamAngleX_0"]["test_iv"]
        self.assertEqual((bad["verdict"], bad["c_bind_pass"], bad["driver_bitwise"]),
                         ("PASS", True, {"xsec_flat": False, "shape": True}))
        self.assertEqual(good["driver_bitwise"], {"xsec_flat": True, "shape": True})
        # (ii) equal at BeamAngleX_0: its signal pin does not change, so only the background pin may
        self.assertEqual(list(good["expected_pin_changes"]), ["bkg_dump_sha256"])
        self.assertEqual(sorted(rec["endpoints"]["BeamAngleY_0"]["test_iv"]["expected_pin_changes"]),
                         ["bkg_dump_sha256", "input_npz_sha256"])

    def test_dump_one_never_hashes_the_outputs_of_a_failed_dumper(self):
        """Codex delta read, D1 finding 5: a dumper that links an output into a .tape directory and exits nonzero. The
        outputs are not hashed (the rc is read first), so nothing behind the link is opened."""
        r = self.w.dump(FAKE_DUMP_LINK="BeamAngleY_0")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        row = json.loads((self.d / "dump/dump-run.json").read_text())["endpoints"]["BeamAngleY_0"]
        self.assertEqual(row["dumper_rc"], 5)
        self.assertEqual(row["outputs_sha256"], {n: None for n in row["outputs_sha256"]})
        self.assertEqual(row["verdict"], "FAIL")

    def test_iv_fences_the_product_before_it_is_opened(self):
        """Codex delta read, BLOCKER 2: the wrapper's product directory is a link into a .tape directory holding a
        product with the reference's bits. (iv) must refuse with the fence before same_bits opens it."""
        self.assertEqual(self.w.dump().returncode, 0)
        r = self.w.main(FAKE_PRODUCT_LINK="MuonResolution_1")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        iv = json.loads((self.d / "main/main-run.json").read_text())["endpoints"]["MuonResolution_1"]["test_iv"]
        self.assertFalse(iv["pass"])
        self.assertEqual(list(iv["driver_bitwise"]), ["error"])           # same_bits never ran
        self.assertIn("a symlink", iv["driver_bitwise"]["error"])        # the directory check, before any listing

    def test_dump_outputs_are_regular_files_before_they_are_hashed(self):
        self.assertEqual(self.w.dump().returncode, 0)
        dump = self.d / "dump/dumps/lat_BeamAngleY_0_bkg.npz"
        moved = self.d / "elsewhere.npz"
        dump.rename(moved)
        dump.symlink_to(moved)                        # same bytes, same digest: still refused
        r = self.w.main()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not a regular file", r.stderr)
        self.assertFalse((self.d / "main").exists())

    def test_dump_outputs_are_fenced_with_realpath_before_they_are_opened(self):
        """The dumps directory, spelled under the pass root, resolves into a protected path: the fence refuses with
        realpath before any output is lstat-ed or opened. The protected roots are cov2d's real ones, which do not
        exist here, so the link dangles and nothing is created under them."""
        self.assertEqual(self.w.dump().returncode, 0)
        prot = json.loads((self.w.W / self.w.table["fence"]["path"]).read_text())["cov2d_protected_paths"][0]
        dumps = self.d / "dump/dumps"
        shutil.rmtree(dumps)
        dumps.symlink_to(Path(prot.rstrip("/")) / "moved-dumps")
        r = self.w.main()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("lies under a cov2d protected path", r.stderr)
        self.assertFalse((self.d / "main").exists())

    def test_dump_one_fences_with_realpath_on_the_compute_node(self):
        prot = json.loads((self.w.W / self.w.table["fence"]["path"]).read_text())["cov2d_protected_paths"][0]
        link = Path(self.w.table["cfs_dir"]) / "into-protected"
        link.symlink_to(prot.rstrip("/"))              # a source spelled under the CFS directory, resolving into the fence
        e = self.w.table["endpoints"][3]
        old = e["source"]["path"]
        e["source"]["path"] = str(link / Path(old).name)
        e["dump"]["argv"][e["dump"]["argv"].index("--omnifile") + 1] = e["source"]["path"]
        self.w.write_table()
        r = self.w.run("--pass", "preflight")         # the login preflight does not resolve it (lexical only)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.w.dump()
        self.assertEqual(r.returncode, 3)
        row = json.loads((self.d / "dump/dump-run.json").read_text())["endpoints"][e["endpoint"]]
        self.assertEqual(row["verdict"], "STOP")
        self.assertIn("lies under a cov2d protected path", row["error"])     # the fence's refusal, not a failed read
        self.assertNotIn("fence_checked", row)
        self.assertNotIn("source_before", row)
        self.assertNotIn("input_sha256", row)

    def test_the_dump_argv_names_exactly_the_pinned_paths(self):
        w, good = self.w, copy.deepcopy(self.w.table)
        other = Path(w.table["cfs_dir"]) / "other.root"
        other.write_bytes(b"ROOT:other")
        for flag, value, needle in (("--omnifile", str(other), "exactly the table's source"),
                                    ("--cv-npz", str(other), "exactly the table's source"),
                                    ("--out", "{DUMPS}/x.npz", "exactly the table's source")):
            w.table = copy.deepcopy(good)
            argv = w.table["endpoints"][5]["dump"]["argv"]
            argv[argv.index(flag) + 1] = value
            w.write_table()
            r = w.run("--pass", "preflight")
            self.assertEqual(r.returncode, 2, flag)
            self.assertIn(needle, r.stderr)
        w.table = copy.deepcopy(good)
        w.table["endpoints"][5]["dump"]["argv"] += ["--extra", "1"]
        w.write_table()
        self.assertEqual(w.run("--pass", "preflight").returncode, 2)

    def test_the_repeat_refuses_a_failed_main_before_any_gpu_work(self):
        self.assertEqual(self.w.dump().returncode, 0)
        self.assertEqual(self.w.main(FAKE_WRAP_STOP="BeamAngleX_1").returncode, 3)
        r = self.w.repeat()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("main pass's record is not a PASS", r.stderr)
        self.assertFalse((self.d / "repeat").exists())

    def test_the_login_preflight_never_looks_up_a_cfs_path(self):
        """In process: realpath, stat, lstat and open raise on any path under the CFS directory or the --mcfile."""
        from unittest import mock
        w = self.w
        table, _ = rl.load_table(w.spec)
        banned = (w.table["cfs_dir"], w.table["mcfile"]["path"])
        touched = []
        real = {"realpath": os.path.realpath, "stat": os.stat, "lstat": os.lstat, "open": open}

        def guard(name):
            def f(path, *args, **kw):
                v = os.path.abspath(os.fspath(path)) if isinstance(path, (str, bytes, os.PathLike)) else ""
                if any(v == b or v.startswith(b + "/") for b in banned):
                    touched.append((name, v))
                    raise PermissionError(f"{name} on CFS: {v}")
                return real[name](path, *args, **kw)
            return f
        a = rl.parse(["--pass", "preflight", "--wrapper", str(w.W), "--producer", str(w.P), "--table", w.spec])
        with mock.patch("os.path.realpath", guard("realpath")), mock.patch("os.stat", guard("stat")), \
                mock.patch("os.lstat", guard("lstat")), mock.patch("builtins.open", guard("open")):
            _, checked = rl.preflight(table, a)
        self.assertEqual(touched, [])
        self.assertGreater(checked, 0)
        rl_check = rl.check_path                       # and the lexical fence still refuses a protected spelling
        prot = json.loads((w.W / w.table["fence"]["path"]).read_text())["cov2d_protected_paths"][0].rstrip("/")
        with self.assertRaisesRegex(rl.Refused, "protected"):
            rl_check("x", prot + "/f.root", [prot], (prot,))

    def test_a_staged_path_linked_into_cfs_is_refused_unread_at_login(self):
        """Codex delta read, BLOCKER 1: the staged CV path's parent is a link into the CFS directory, where a CV file
        with the receipted size and mtime waits. The login preflight must refuse without looking anything up there."""
        from unittest import mock
        w = self.w
        cfs = Path(w.table["cfs_dir"])
        old = Path(w.table["cv_npz"]["path"])
        st = os.lstat(old)
        decoy = cfs / old.name
        decoy.write_bytes(old.read_bytes())
        os.utime(decoy, ns=(st.st_atime_ns, st.st_mtime_ns))
        link = old.parent / "stage-link"
        link.symlink_to(cfs)
        spelled = str(link / old.name)
        w.table["cv_npz"]["path"] = spelled
        for e in w.table["endpoints"]:
            argv = e["dump"]["argv"]
            argv[argv.index("--cv-npz") + 1] = spelled
        w.write_table()
        table, _ = rl.load_table(w.spec)
        banned = (str(cfs), w.table["mcfile"]["path"])
        touched = []
        real = {"realpath": os.path.realpath, "stat": os.stat, "lstat": os.lstat, "open": open}

        def guard(name):
            def f(path, *args, **kw):
                v = os.path.abspath(os.fspath(path)) if isinstance(path, (str, bytes, os.PathLike)) else ""
                if any(v == b or v.startswith(b + "/") for b in banned):
                    touched.append((name, v))
                    raise PermissionError(f"{name} on CFS: {v}")
                return real[name](path, *args, **kw)
            return f
        a = rl.parse(["--pass", "preflight", "--wrapper", str(w.W), "--producer", str(w.P), "--table", w.spec])
        with mock.patch("os.path.realpath", guard("realpath")), mock.patch("os.stat", guard("stat")), \
                mock.patch("os.lstat", guard("lstat")), mock.patch("builtins.open", guard("open")), \
                self.assertRaisesRegex(rl.Refused, "never looks up"):
            rl.preflight(table, a)
        self.assertEqual(touched, [])
        r = w.run("--pass", "preflight")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("never looks up", r.stderr)

    # --- cov2d's fence review of 34f8cf2d: the walk past a missing component; every open through open_input
    def test_a_missing_component_does_not_end_the_walk(self):
        """cov2d's BLOCKER, their fixture: a staged link whose target is ``missing/../../<CFS>/x``. realpath steps over
        the missing component and looks up CFS; the walk goes on by spelling and refuses with zero CFS lookups."""
        w = self.w
        cfs = Path(w.table["cfs_dir"])
        (cfs / "x").write_bytes(b"decoy")
        stage = self.d / "stage"
        stage.mkdir()
        link = stage / "L"
        link.symlink_to(f"missing/../../{cfs.name}/x")
        lex = (str(cfs), w.table["mcfile"]["path"])
        with lookup_trap(lex) as touched:
            with self.assertRaisesRegex(rl.Refused, "never looks up"):
                rl.walk("t", str(link), lex)
            with self.assertRaisesRegex(rl.Refused, "never looks up"):
                rl.check_path("t", str(link), ["/nonexistent-root"], lex)
        self.assertEqual(touched, [])
        w.table["cv_npz"]["path"] = str(link)
        for e in w.table["endpoints"]:
            argv = e["dump"]["argv"]
            argv[argv.index("--cv-npz") + 1] = str(link)
        w.write_table()
        table, _ = rl.load_table(w.spec)
        a = rl.parse(["--pass", "preflight", "--wrapper", str(w.W), "--producer", str(w.P), "--table", w.spec])
        with lookup_trap(lex) as touched, self.assertRaisesRegex(rl.Refused, "never looks up"):
            rl.preflight(table, a)
        self.assertEqual(touched, [])
        self.assertEqual(rl.walk("t", str(stage / "missing" / "y"))[1], False)     # nothing past it exists

    def test_login_reads_inside_the_checkouts_never_follow_a_link_into_cfs(self):
        """cov2d's MAJOR 2: a tracked (or staged) link inside either checkout, the --producer itself, and the --table,
        each leading into CFS with the pinned bytes waiting there. Refused at login with zero CFS lookups."""
        cfs = Path(self.w.table["cfs_dir"])

        def roster(w):
            p = w.W / w.table["roster"]["path"]
            (cfs / "roster").write_bytes(p.read_bytes())
            p.unlink()
            p.symlink_to(cfs / "roster")
            return {}

        def code(w):
            p = w.P / "nd-unfolding/s5p_numerics.py"
            (cfs / "code.py").write_bytes(p.read_bytes())
            p.unlink()
            p.symlink_to(cfs / "code.py")
            return {}

        def producer(w):
            shutil.copytree(w.P, cfs / "PROD", symlinks=True)
            (w.d / "plink").symlink_to(cfs / "PROD")
            return {"producer": str(w.d / "plink")}

        def code_dir(w):
            shutil.move(str(w.P / "nd-unfolding"), str(cfs / "nd"))
            (w.P / "nd-unfolding").symlink_to(cfs / "nd")
            return {}
        for label, make in (("roster", roster), ("code", code), ("producer", producer), ("code dir", code_dir)):
            with self.subTest(label):
                d = self.d / f"m2-{label.replace(' ', '-')}"
                d.mkdir()
                w = World(d)
                cfs = Path(w.table["cfs_dir"])
                table, _ = rl.load_table(w.spec)
                over = make(w)
                a = rl.parse(["--pass", "preflight", "--wrapper", str(w.W), "--producer", over.get("producer", str(w.P)),
                              "--table", w.spec])
                with lookup_trap((str(cfs), w.table["mcfile"]["path"])) as touched, \
                        self.assertRaisesRegex(rl.Refused, "never looks up|a symlink"):
                    rl.preflight(table, a)
                self.assertEqual(touched, [])
        from unittest import mock
        tl = self.d / "tlink"
        tl.symlink_to(cfs)
        shutil.copy(self.w.tpath, cfs / self.w.tpath.name)
        with mock.patch.object(rl, "CFS", (str(cfs),)), lookup_trap((str(cfs),)) as touched, \
                self.assertRaisesRegex(rl.Refused, "never looks up"):
            rl.load_table(f"{tl / self.w.tpath.name}:{self.w.spec.rsplit(':', 1)[1]}")
        self.assertEqual(touched, [])

    def test_every_cfs_spelling_is_fenced_by_its_spelling(self):
        """cov2d's MINOR 4: NERSC's read-only DVS mount of CFS is a second spelling of the same filesystem; a login token
        spelled under it is never looked up (no walk could tell it is CFS)."""
        self.assertIn("/dvs_ro/cfs", rl.CFS)
        with lookup_trap(("/dvs_ro",)) as touched:
            rl.check_path("x", "/dvs_ro/cfs/cdirs/minerva/a.root", ["/nonexistent-root"], rl.cfs_prefixes(self.w.table))
        self.assertEqual(touched, [])

    def test_every_read_goes_through_open_input(self):
        """cov2d's MAJORs 2 and 3: the driver opens a file to read it ONLY through open_input (walk, fence, lstat-regular,
        O_NOFOLLOW). Every other read form is absent from run_latredump.py, and realpath and resolve() are absent from
        the code that runs at login."""
        import ast
        tree = ast.parse((HERE / "run_latredump.py").read_text())
        login = {"load_table", "fence_roots", "preflight", "check_path", "fence_one", "fenced", "walk", "checked",
                 "open_input", "read_input", "sha256_file", "main", "cfs_prefixes", "under", "dump_argv", "fill"}
        bad = []
        for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
            handles = {item.optional_vars.id for wi in ast.walk(fn) if isinstance(wi, ast.With) for item in wi.items
                       if isinstance(item.context_expr, ast.Call)
                       and getattr(item.context_expr.func, "id", None) == "open_input"
                       and isinstance(item.optional_vars, ast.Name)}
            for c in (n for n in ast.walk(fn) if isinstance(n, ast.Call)):
                f, at = c.func, f"{fn.name}:{c.lineno}"
                attr = f.attr if isinstance(f, ast.Attribute) else None
                owner = getattr(getattr(f, "value", None), "id", None)
                if attr in ("read_bytes", "read_text", "is_file", "exists", "isfile", "read_npz_hashed", "realpath",
                            "open_text", "loadtxt", "fromfile"):
                    bad.append(f"{at} .{attr}")
                if attr == "stat" and owner == "os":
                    bad.append(f"{at} os.stat")
                if attr in ("open", "fdopen") and owner == "os" and fn.name != "open_input":
                    bad.append(f"{at} os.{attr}")
                if isinstance(f, ast.Name) and f.id == "open":
                    mode = c.args[1].value if len(c.args) > 1 and isinstance(c.args[1], ast.Constant) else None
                    if mode not in ("x", "w", "a"):
                        bad.append(f"{at} open mode {mode!r}")
                if attr == "load" and owner == "np":
                    arg = c.args[0]
                    if not ((isinstance(arg, ast.Name) and arg.id in handles)
                            or (isinstance(arg, ast.Call) and getattr(arg.func, "attr", None) == "BytesIO"
                                and getattr(arg.args[0].func, "id", None) == "read_input")):
                        bad.append(f"{at} np.load not through open_input")
                if attr == "resolve" and fn.name in login:
                    bad.append(f"{at} resolve() at login")
        self.assertEqual(sorted(set(bad)), [])

    def test_a_linked_run_directory_is_refused(self):
        """cov2d's MAJOR 3: <E> is read (run.json) before (iv); it must be a real directory, not a link, even to an
        ordinary place that holds a plausible record."""
        real = self.d / "elsewhere-E"
        real.mkdir()
        (real / "run.json").write_text(json.dumps({"verdict": "PASS"}))
        link = self.d / "E-link"
        link.symlink_to(real)
        self.assertEqual(rl.run_record(real, [])["verdict"], "PASS")
        rec = rl.run_record(link, [])
        self.assertIsNone(rec["verdict"])
        self.assertIn("a symlink", rec["error"])
        self.assertEqual(rl.run_record(self.d / "absent", []), {"verdict": None, "error": "no run record"})
        (real / "STOP.json").write_text("{}")
        (real / "run.json").unlink()
        (real / "run.json").symlink_to(real / "STOP.json")
        self.assertIn("a symlink", rl.run_record(real, [])["error"])

    def test_the_repeat_refuses_a_record_named_path_outside_the_main_root(self):
        """cov2d's MAJOR 3: the repeat hashes the argv_json and table paths the main RECORD names. A path outside the
        main pass's root, with the very bytes the record pins, is refused before the repeat spends a step."""
        self.assertEqual(self.w.dump().returncode, 0)
        self.assertEqual(self.w.main().returncode, 0)
        mpath = self.d / "main/main-run.json"
        main = json.loads(mpath.read_text())
        row = main["endpoints"]["BeamAngleY_1"]["argv_json"]
        outside = self.d / "outside-argv.json"
        shutil.copy(row["path"], outside)
        row["path"] = str(outside)
        mpath.write_text(json.dumps(main))
        r = self.w.repeat()
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("is not under its root", r.stderr)
        self.assertFalse((self.d / "repeat").exists())

    def test_a_dotdot_component_is_refused_before_the_walk(self):
        """cov2d's re-review of 5bd6270b, A, their fixture: stage/L -> ../PROT/sub and PROT/secret. The kernel opens
        stage/L/../secret as PROT/secret; abspath spelled it stage/secret. Any '..' component is refused."""
        prot = self.d / "PROT"
        (prot / "sub").mkdir(parents=True)
        (prot / "secret").write_text("secret")
        stage = self.d / "stage2"
        stage.mkdir()
        (stage / "L").symlink_to("../PROT/sub")
        tok = f"{stage}/L/../secret"
        self.assertEqual(Path(tok).read_text(), "secret")           # what the kernel opens
        for call in (lambda: rl.check_path("t", tok, [str(prot)]), lambda: rl.walk("t", tok),
                     lambda: rl.check_path("t", f"--out={tok}", [str(prot)]), lambda: rl.checked("t", tok, [str(prot)]),
                     lambda: rl.check_path("t", "/global/cfs/../../" + tok.lstrip("/"), [str(prot)], rl.CFS)):
            with self.assertRaisesRegex(rl.Refused, "'..' component"):
                call()

    def test_a_pattern_s_directory_is_checked_before_it_is_listed(self):
        """cov2d's re-review of 5bd6270b, B, their fixture: <E>/product/ensemble-columns is a link into a .tape
        directory. Refused by the directory check, with no scandir or listdir of anything behind the link."""
        from unittest import mock
        e = self.d / "out" / "E"
        (e / "product").mkdir(parents=True)
        cols = self.d / "TAPE" / ".tape" / "cols"
        cols.mkdir(parents=True)
        (cols / "a.npz").write_bytes(b"x")
        (e / "product" / "ensemble-columns").symlink_to("../../../TAPE/.tape/cols")
        seen = []
        real = {"scandir": os.scandir, "listdir": os.listdir}

        def spy(name):
            def f(path=".", *args, **kw):
                seen.append(os.fspath(path))
                return real[name](path, *args, **kw)
            return f
        d = rl.checked_dir("E", e, [])
        with mock.patch("os.scandir", spy("scandir")), mock.patch("os.listdir", spy("listdir")), \
                self.assertRaisesRegex(rl.Refused, "a symlink"):
            rl.listed("E", d, "product/ensemble-columns/*.npz", [])
        self.assertEqual([p for p in seen if "ensemble-columns" in p or ".tape" in p], [])
        with self.assertRaisesRegex(rl.Refused, "must be literal"):
            rl.listed("E", d, "prod*/x.npz", [])
        for bad in ("/etc/*.conf", f"{e}/product/*.npz", "product/**", "**"):       # cov2d's re-review MINORs
            with self.subTest(bad), self.assertRaisesRegex(rl.Refused, "relative to its pass root"):
                rl.listed("E", d, bad, [])
        (e / "product" / "p.npz").write_bytes(b"p")
        (e / "product" / "sub").mkdir()
        with mock.patch("os.scandir", spy("scandir")), mock.patch("os.listdir", spy("listdir")):
            self.assertEqual(rl.listed("E", d, "product/*.npz", []), ["product/p.npz"])
        self.assertTrue(any(p.rstrip("/").endswith("/product") for p in seen))    # the spy sees a real listing

    def test_waves_hold_at_most_four(self):
        d = self.d / "waves"
        d.mkdir()
        jobs = [(f"j{i}", [sys.executable, "-c", f"import time; open('{d}/s{i}','w').write(str(time.time())); time.sleep(0.3)"])
                for i in range(10)]
        done = rl.waves(jobs, [], d)
        self.assertEqual(sorted(done), sorted(f"j{i}" for i in range(10)))
        starts = [float((d / f"s{i}").read_text()) for i in range(10)]
        self.assertGreater(starts[4], max(starts[:4]) + 0.2)        # the fifth waited for the first wave
        self.assertGreater(starts[8], max(starts[4:8]) + 0.2)


class RealWrapperRoots(unittest.TestCase):
    """Main 62943843 (2026-12-10) stopped on every step in the REAL ensemble_data's allowed-roots check (177549ab2):
    "a named read lies outside the allowed roots (out-root, wrapper, producer, --input-root)" for each dump. The fake
    wrapper never ran that check. Here the driver runs the whole chain on the fake world with FAKE_ARGV_LOG set, and
    each argv it handed the wrapper is replayed through the real ensemble_data.main, with ess.PROTECTED set to the
    world (on the cluster /pscratch holds the wrapper, the producer, the dumps and every pass root) and REPO and the
    default roster to the world's wrapper checkout. The check must return: a spy stops main just after it."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-")).resolve()
        self.w = World(self.d)
        self.log = self.d / "argv.jsonl"

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_every_wrapper_argv_passes_the_real_allowed_roots_check(self):
        import io
        from unittest.mock import patch
        for step in (self.w.dump, self.w.main, self.w.repeat):
            r = step(FAKE_ARGV_LOG=str(self.log))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        argvs = [json.loads(line) for line in self.log.read_text().splitlines()]
        kinds = [("table" if "--make-table" in a else "member", a[a.index("--out-root") + 1]) for a in argvs]
        root = lambda p: str((self.d / p).resolve())
        self.assertEqual(sorted(kinds), sorted([("table", root("main"))] * 10 + [("member", root("main"))] * 10
                                               + [("member", root("repeat"))] * 10))
        sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
        try:
            import ensemble_data as data
        finally:
            sys.path.remove(str(REPO / "nd-unfolding/ensemble"))

        class Reached(BaseException):
            pass

        real = data.check_reads_within

        def spy(*args):
            real(*args)
            raise Reached

        roster = self.w.W / Path(data.ROSTER).relative_to(data.REPO)
        self.assertTrue(roster.is_file())
        with patch.object(data.evw.ess, "PROTECTED", (str(self.d),)), patch.object(data, "REPO", self.w.W), \
                patch.object(data, "ROSTER", roster), patch.object(data, "check_reads_within", spy):
            for argv, (kind, out_root) in zip(argvs, kinds):
                if "--out" in argv:
                    shutil.rmtree(argv[argv.index("--out") + 1])     # made by the fake; a real attempt is new
                tag = json.loads(Path(argv[argv.index("--argv-json") + 1]).read_text())
                with self.subTest(kind=kind, out_root=out_root, tag=tag[tag.index("--tag") + 1]):
                    err = io.StringIO()
                    try:
                        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                            rc = data.main(argv)
                    except Reached:
                        continue
                    self.fail(f"the real wrapper stopped (rc {rc}) before its roots check returned: {err.getvalue()}")


class GpuSteps(unittest.TestCase):
    """Run 2's main pass (job 62951480, 2026-12-10) ran its steps one at a time: an srun step with no GRES option took
    all four of the job's GPUs (sacct AllocTRES gres/gpu=4), so each step waited for the one before. The GPU step
    launcher must carry --gres=none: by default, by refusal, and on every step the main and repeat passes launch."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-")).resolve()
        self.w = World(self.d)
        self.srun = self.d / "srun_log.py"
        self.srun.write_text(FAKE_SRUN_LOG)

    def tearDown(self):
        shutil.rmtree(self.d)

    def args(self, gpu=None):
        extra = [] if gpu is None else ["--srun-gpu-json", json.dumps(gpu)]
        return ["--pass", "preflight", "--wrapper", str(self.w.W), "--producer", str(self.w.P), "--table", self.w.spec,
                *extra]

    def test_the_default_gpu_launcher_is_the_packing_with_gres_none(self):
        self.assertEqual(rl.SRUN_GPU, ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "--gres=none"])
        self.assertEqual(rl.parse(self.args()).srun_gpu, rl.SRUN_GPU)

    def test_a_gpu_launcher_without_gres_none_is_refused(self):
        for gpu in (["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"], ["srun", "--gres=gpu:1"],
                    [sys.executable, str(self.srun)]):
            with self.subTest(gpu=gpu), open(os.devnull, "w") as null, contextlib.redirect_stderr(null):
                with self.assertRaises(SystemExit) as cm:
                    rl.parse(self.args(gpu))
                self.assertEqual(cm.exception.code, 2)
        self.assertEqual(rl.parse(self.args([])).srun_gpu, [])        # the tests' no-op launcher
        r = self.w.main(srun_gpu=json.dumps([sys.executable, str(self.srun)]))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("lacks --gres=none", r.stderr)
        self.assertFalse((self.d / "main").exists())

    def test_the_job_script_runs_the_driver_with_its_default_launchers(self):
        """Copilot's read (2026-12-10), MAJOR 1: an empty --srun-gpu-json (the tests' no-op launcher) passes parse().
        The node never gets one: the bound job script calls the driver three times, once per pass, with no launcher
        option, so every pass runs with SRUN_DUMP or SRUN_GPU."""
        src = (HERE / "sbatch_latredump.sh").read_text()
        calls = re.findall(r'python3 -I -B "\$W/\$RUN" --pass (\w+)((?:[^\n]|\\\n)*)', src)
        self.assertEqual([c[0] for c in calls], ["dump", "main", "repeat"])
        self.assertNotIn("--srun", src)
        self.assertNotIn("srun", "".join(c[1] for c in calls))

    def test_every_main_and_repeat_step_runs_under_gres_none(self):
        self.assertEqual(self.w.dump().returncode, 0)
        gpu = json.dumps([sys.executable, str(self.srun), "--exact", "--gres=none"])
        logs = {}
        for name, step in (("main", self.w.main), ("repeat", self.w.repeat)):
            logs[name] = self.d / f"srun-{name}.jsonl"
            r = step(srun_gpu=gpu, FAKE_SRUN_LOG=str(logs[name]))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name, want in (("main", 20), ("repeat", 10)):
            argvs = [json.loads(line) for line in logs[name].read_text().splitlines()]
            self.assertEqual(len(argvs), want, name)
            for a in argvs:
                self.assertEqual(a[:2], ["--exact", "--gres=none"], a)
                self.assertEqual(a[2], "--job-name")
            rec = json.loads((self.d / name / f"{name}-run.json").read_text())
            for e in rl.ENDPOINTS:
                self.assertEqual(rec["endpoints"][e]["step"]["argv"][:4],
                                 [sys.executable, str(self.srun), "--exact", "--gres=none"])


SACCT_HEAD = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"


def sacct(jobs):
    """jobs: [(id, name, state, [(step name, start, tres[, elapsed s])])] -> a fetch's '== sacct' block (a step's
    ElapsedRaw is 600 unless given)."""
    out = ["== sacct x", SACCT_HEAD]
    for jid, name, state, steps in jobs:
        out.append(f"{jid}|{name}|{state}|0:0|2026-12-10T03:00:00|Unknown|1|nid1||cpu=128,gres/gpu=4")
        out.append(f"{jid}.batch|batch|{state}|0:0|2026-12-10T03:00:00|Unknown|1|nid1||cpu=128,gres/gpu=4")
        for k, (step, start, tres, *elapsed) in enumerate(steps):
            out.append(f"{jid}.{k}|{step}|{state}|0:0|{start}|Unknown|{elapsed[0] if elapsed else 600}|nid1||{tres}")
    return "\n".join(out) + "\n== FILE x\n"


def packed(prefixes, base=0, skew=0):
    """Steps of a well-packed pass: wave w of each prefix starts at base + 1000*w (+skew on the last lane)."""
    rows, t = [], base
    for prefix in prefixes:
        for i in range(0, len(rl.ENDPOINTS), rl.LANES):
            for j, e in enumerate(rl.ENDPOINTS[i:i + rl.LANES]):
                s = t + (skew if j == rl.LANES - 1 else 0)
                rows.append((f"{prefix}{e}", time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(1797000000 + s)),
                             "cpu=32,mem=56G,node=1"))
            t += 1000
    return rows


class Packing(unittest.TestCase):
    """check_packing.py: the director's fetch check (2026-12-10): no member step holds gres/gpu, and the steps of one
    wave start within 5 s of one another."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-pack-")).resolve()

    def tearDown(self):
        shutil.rmtree(self.d)

    def check(self, jobs):
        f = self.d / "s.out"
        f.write_text(jobs if isinstance(jobs, str) else sacct(jobs))
        out = self.d / "stdout"
        with open(out, "w") as fh, contextlib.redirect_stdout(fh):
            rc = cp.main([str(f), str(TABLE_PATH)])
        return rc, out.read_text()

    def whole(self, main_steps=None, repeat_state="COMPLETED"):
        return [("1", "enslat_dump", "COMPLETED", packed([""])),
                ("2", "enslat_main", "COMPLETED", packed(["table-", ""]) if main_steps is None else main_steps),
                ("3", "enslat_repeat", repeat_state, packed([""]) if repeat_state != "PENDING" else [])]

    def test_binds_to_the_driver(self):
        self.assertEqual(cp.LANES, rl.LANES)
        self.assertEqual(cp.endpoints(TABLE_PATH), list(rl.ENDPOINTS))

    def test_a_packed_run_passes(self):
        rc, out = self.check(self.whole())
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.count("ok   "), 3 + 6 + 3, out)
        self.assertTrue(out.rstrip().endswith("PACKING PASS"))

    def test_a_step_holding_gpus_fails(self):
        steps = packed(["table-", ""])
        steps[13] = (steps[13][0], steps[13][1], "cpu=32,gres/gpu:a100=4,gres/gpu=4,mem=56G,node=1")
        rc, out = self.check(self.whole(steps))
        self.assertEqual(rc, 1, out)
        self.assertIn("holds GPUs", out)

    def test_a_gpu_step_in_a_running_job_fails(self):
        steps = packed([""])[:1]
        steps[0] = (steps[0][0], steps[0][1], "cpu=32,gres/gpu=4")
        rc, out = self.check([("1", "enslat_dump", "COMPLETED", packed([""])), ("3", "enslat_repeat", "RUNNING", steps)])
        self.assertEqual(rc, 1, out)
        self.assertIn("holds GPUs", out)

    def test_the_tolerance_is_five_seconds(self):
        for skew, want in ((5, 0), (6, 1)):
            with self.subTest(skew=skew):
                steps = packed(["table-"]) + packed([""], base=3000, skew=skew)
                rc, out = self.check(self.whole(steps))
                self.assertEqual(rc, want, out)

    def test_a_partial_wave_fails(self):
        steps = [s for s in packed(["table-", ""]) if s[0] != "BeamAngleY_1"]
        rc, out = self.check(self.whole(steps))
        self.assertEqual(rc, 1, out)
        self.assertIn("only ", out)

    def test_the_serialized_run_2_fails(self):
        """The shape of fetch 5481c4bf: tables 17 s apart, one member running alone."""
        steps = [(f"table-{e}", f"2026-12-10T03:{19 + k // 4:02d}:{(k * 17) % 60:02d}", "cpu=32,gres/gpu=4")
                 for k, e in enumerate(rl.ENDPOINTS)] + [("BeamAngleX_0", "2026-12-10T03:22:06", "cpu=32,gres/gpu=4", 542)]
        rc, out = self.check([("1", "enslat_dump", "COMPLETED", packed([""])), ("2", "enslat_main", "RUNNING", steps)])
        self.assertEqual(rc, 1, out)
        self.assertIn("holds GPUs", out)
        self.assertIn("FAIL enslat_main wave 1: only BeamAngleX_0", out)

    def test_a_missing_wave_fails_in_every_ended_job(self):
        """Copilot's read (2026-12-10), MAJOR 2: a FAILED or CANCELLED pass with one packed wave printed PASS."""
        steps = packed(["table-", ""])[:-2]                       # member wave 3 never ran
        for state in ("COMPLETED", "FAILED", "CANCELLED by 112498", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL"):
            with self.subTest(state=state):
                rc, out = self.check([("2", "enslat_main", state, steps)])
                self.assertEqual(rc, 1, out)
                self.assertIn(f"no step in a job that ended {state.split()[0]}", out)
        for state in ("RUNNING", "COMPLETING"):
            with self.subTest(state=state):
                rc, out = self.check([("2", "enslat_main", state, steps)])
                self.assertEqual(rc, 0, out)
                self.assertIn(f"not reached ({state})", out)

    def test_a_wave_caught_starting_checks_nothing(self):
        """Copilot's read, MINOR 3: waves() starts its lanes one after another, so a fetch can land between them."""
        rows = packed(["table-", ""])
        first = rows[:11]                                         # the three table waves (10) and member wave 1's first step
        for elapsed, state, want in ((0, "RUNNING", 0), (5, "RUNNING", 0), (6, "RUNNING", 1), (3, "FAILED", 1),
                                     ("", "RUNNING", 1)):
            with self.subTest(elapsed=elapsed, state=state):
                steps = first[:-1] + [(*first[-1][:3], elapsed)]
                rc, out = self.check([("2", "enslat_main", state, steps)])
                self.assertEqual(rc, want, out)
                if want == 0:
                    self.assertIn("enslat_main wave 1: starting (BeamAngleX_0 of", out)
        # an ended job: a young partial wave is a FAIL even when it is the only fault (every other wave complete)
        last = [r for r in rows if r[0] != "Muon_Energy_MINOS_1"]
        last[-1] = (*last[-1][:3], 3)
        for state in ("COMPLETED", "FAILED", "CANCELLED by 112498"):
            with self.subTest(ended=state):
                rc, out = self.check([("2", "enslat_main", state, last)])
                self.assertEqual(rc, 1, out)
                self.assertIn("FAIL enslat_main wave 3: only Muon_Energy_MINOS_0 of", out)
        rc, out = self.check([("2", "enslat_main", "RUNNING", last)])
        self.assertEqual(rc, 0, out)

    def test_a_foreign_step_fails(self):
        steps = packed([""]) + [("table-BeamAngleX_0", "2026-12-10T03:00:00", "cpu=32")]
        rc, out = self.check([("3", "enslat_repeat", "COMPLETED", steps)])
        self.assertEqual(rc, 1, out)
        self.assertIn("is no step of this pass", out)

    def test_nothing_to_check_is_not_a_pass(self):
        for jobs in ([("2", "enslat_main", "PENDING", [])], [("9", "other_job", "COMPLETED", packed([""]))],
                     "== FILE x\n", f"== sacct x\n{SACCT_HEAD}\n"):
            with self.subTest(jobs=str(jobs)[:40]):
                rc, out = self.check(jobs)
                self.assertNotEqual(rc, 0, out)
                self.assertNotIn("PACKING PASS", out)


class Login(unittest.TestCase):
    M = "c" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-login-"))
        src = (HERE / "latredump_login.sh").read_text()
        src = src.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n", 1)
        src = src.replace("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy", 1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        log = self.d / "calls.log"
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$4"; (cd {REPO} && tar cf - $(sed -n "s/^[0-9a-f]\\{{64\\}}  //p" "{self.script}")) | (cd "$4" && tar xf -); exit 0; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) ;;
  worktree) mkdir -p "$5" ;;
esac''')
        fake_bin(self.d, "squeue", f'echo "squeue $*" >> {log}; [ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit ${{T_SQ_RC:-0}}')
        fake_bin(self.d, "sacct", f'''echo "sacct $*" >> {log}
s=""; while [ $# -gt 0 ]; do [ "$1" = -S ] && s=$2; shift; done
case "$s" in now-[0-9]days|now-1[0-4]days) ;; *) echo "sacct: error: Too wide of a date range in query" >&2; exit 1 ;; esac
[ -n "${{T_COV2D:-}}" ] && echo "9|cov2d_x|RUNNING"
exit ${{T_SA_RC:-0}}''')
        fake_bin(self.d, "iris", '''echo "Project      Charged(user)    Allocated(user)     Charged    Allocated"
echo "m3246               2620.9            10000.0     ${T_CUSED:-19947.0}      20000.0"
echo "m3246_g             1296.2            90000.0    ${T_GUSED:-160000.0}     180000.0"''')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
case "$*" in *_dump*) echo 100;; *_main*) [ -n "${{T_MAINFAIL:-}}" ] && exit 1; echo 101;; *) echo 102;; esac''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
if [ "$1" = show ]; then case "$3" in 100) tl=${{T_TLD:-01:15:00}};; *) tl=${{T_TLG:-01:30:00}};; esac; echo "JobId=$3 TimeLimit=$tl JobState=PENDING"; fi; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; exit ${{T_SC_RC:-0}}')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *run_latredump.py*) echo "preflight $*" >> {log}; exit ${{T_PREFLIGHT:-0}} ;;
esac
exec {sys.executable} "$@"''')
        self.log = log
        self.pw = self.d / "ps/ensemble-latredump-20261210b"

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", **env)
        return subprocess.run(["bash", str(self.script), *(args or (self.M, "submit"))], capture_output=True, text=True,
                              env=e, timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def test_submits_dump_main_repeat_and_releases(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED dump=100 main=101 repeat=102", r.stdout)
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 3)
        self.assertIn("--hold -A m3246 -q regular -C cpu -N 1 --exclusive --no-requeue -t 01:15:00", sb[0])
        self.assertIn("-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t 01:30:00", sb[1])
        self.assertIn("--dependency=afterany:100", sb[1])
        self.assertIn("--dependency=afterany:101", sb[2])
        for k, v in (("dump", "100"), ("main", "101"), ("repeat", "102")):
            self.assertEqual((self.pw / f"{k}.jobid").read_text(), v + "\n")
            self.assertIn(f" {k} tables/latredump.json:", " " + [l for l in sb if f"_{k} " in l][0].split("sbatch_latredump.sh ")[1].split(" ", 2)[2].replace(HERE.relative_to(REPO).as_posix() + "/", ""))
        calls = self.calls()
        self.assertLess(calls.index("preflight"), calls.index("sbatch"))
        self.assertIn(f"producer-{PRODUCER}", calls)
        self.assertIn("scontrol release 100", calls)
        self.assertIn("ensemble-latredump-20261210b/job/sbatch_latredump.sh", sb[0])

    def test_gates(self):
        self.assertEqual(self.go("abc", "submit").returncode, 2)
        self.assertEqual(self.go(self.M, "fetch").returncode, 2)
        # 20000 - 19979 = 21 node-h left: 21 - 1.25 < 20 reserve
        # 180000 - 179995 = 5 GPU node-h: 3.0 is above half of it
        for env in ({"T_QUEUED": "enslat_main"}, {"T_CUSED": "19979"}, {"T_GUSED": "179995"}, {"T_KB": "21474836000"},
                    {"T_SQ_RC": "1"}, {"T_SA_RC": "1"}, {"T_COV2D": "1"}, {"T_PREFLIGHT": "2"}):
            r = self.go(**env)
            self.assertEqual(r.returncode, 2, env)
            self.assertIn("STOP", r.stdout)
            self.assertNotIn("sbatch", self.calls(), env)
            shutil.rmtree(self.pw, ignore_errors=True)
        r = self.go(T_CUSED="19978.7")                              # 21.3 - 1.25 = 20.05: just above the reserve
        self.assertEqual(r.returncode, 0, r.stdout)
        shutil.rmtree(self.pw)
        self.pw.mkdir()
        self.assertEqual(self.go().returncode, 2)

    def test_a_balance_that_is_not_a_number_stops(self):
        """#1898 read 1, MAJOR 3: awk reads "n/a" as 0, so 20000 - 0 passed the reserve; now both fields must be
        numbers."""
        for env, needle in (({"T_CUSED": "n/a"}, "could not read the m3246 balance"),
                            ({"T_GUSED": "-"}, "could not read the m3246_g balance")):
            r = self.go(**env)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn(needle, r.stdout)
            self.assertNotIn("sbatch", self.calls())

    def test_a_failed_cancel_is_reported(self):
        r = self.go(T_MAINFAIL="1", T_SC_RC="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("CANCEL FAILED rc=1 for 100", r.stdout)
        self.assertNotIn("cancelled 100", r.stdout)

    def test_unfilled_pins_refuse(self):
        src = self.script.read_text()
        self.script.write_text(re.sub(r"(latredump\.json:)[0-9a-f]{64}", r"\g<1>" + "0" * 64, src))
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("table digest is not filled", r.stdout)

    def test_job_copy_and_table_digest_refuse(self):
        fake_bin(self.d, "cp", 'if [ -n "${T_CPBAD:-}" ]; then /bin/cp "$@" && printf x >> "${@: -1}"; else exec /bin/cp "$@"; fi')
        r = self.go(T_CPBAD="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("the job script copy is not the bound one", r.stdout)
        self.assertNotIn("sbatch", self.calls())
        shutil.rmtree(self.pw)
        src = self.script.read_text()
        digest = re.search(r'TSPEC="[^"]*:([0-9a-f]{64})"', src)[1]
        self.script.write_text(src.replace(f":{digest}\"", f":{'e' * 64}\"", 1))
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("tables/latredump.json is not " + "e" * 64, r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_producer_mismatch_and_empty_bound_list_refuse(self):
        src = self.script.read_text()
        self.script.write_text(src.replace(f"PRODUCER={PRODUCER}\n", "PRODUCER=" + "e" * 40 + "\n", 1))
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("the table's producer", r.stdout)
        self.assertNotIn("sbatch", self.calls())
        shutil.rmtree(self.pw)
        self.script.write_text(re.sub(r"(<<'SUMS'\n).*?(^SUMS\n)", r"\1\2", src, count=1, flags=re.S | re.M))
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("no bound blobs", r.stdout)

    def test_failure_cancels_and_time_limit(self):
        r = self.go(T_MAINFAIL="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 100", self.calls())
        shutil.rmtree(self.pw)
        self.log.unlink()
        r = self.go(T_TLG="00:30:00")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 100 101 102", self.calls())
        self.assertNotIn("scontrol release", self.calls())

    def test_bound_blob_changed_refuses_before_sbatch(self):
        src = (self.d / "bin/git").read_text().replace(
            "exit 0; fi", 'echo "# changed" >> "$4/' + HERE.relative_to(REPO).as_posix() + '/run_latredump.py"; exit 0; fi', 1)
        (self.d / "bin/git").write_text(src)
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertNotIn("sbatch", self.calls())


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="latredump-conn-")).resolve()
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("latredump_login.sh", "latredump_fetch.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_latredump.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_latredump.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        self.repo_pkg = self.d / "repo" / HERE.relative_to(REPO)
        shutil.copytree(HERE / "tables", self.repo_pkg / "tables")
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_latredump.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_latredump.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60)

    def test_diff_from_the_pilot_launcher_is_names_only(self):
        pilot = committed(f"{HERE.parent.relative_to(REPO).as_posix()}/pilot-20261208/connect_pilot.sh").decode().splitlines()
        mine = (HERE / "connect_latredump.sh").read_text().splitlines()
        self.assertEqual(len(pilot), len(mine))
        changed = [i + 1 for i, (a, b) in enumerate(zip(pilot, mine)) if a != b]
        allowed = {2, 3, 4, 5, 6, 10, 12, 14, 29, 37, 38, 39, 40, 104}
        self.assertLessEqual(set(changed), allowed, changed)

    def test_gates(self):
        M = "c" * 40
        self.assertEqual(self.go("0" * 64, "ACK-COV2D-T1", "submit", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "submit", M).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "submit", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", "abc").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", M, T_CERT="1000").returncode, 4)
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("blinding: 1 bound table files", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "latredump_login.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", M, "--check-only").returncode, 3)
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'Battery Power'\"")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "fetch").returncode, 3)

    def test_a_cert_that_cannot_be_read_refuses(self):
        """#1898 read 1, MAJOR 3: ssh-keygen failing (no output) gives -1 s left, so the connect refuses (exit 4); the
        launcher is line-for-line the pilot's, so the gate is tested rather than rewritten."""
        fake_bin(self.d, "ssh-keygen", "exit 1")
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", "c" * 40)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("has -1 s left", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_blinding_table_changed(self):
        t = self.repo_pkg / "tables/latredump.json"
        t.write_bytes(t.read_bytes() + b"\n")
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", "c" * 40, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("not the bound", r.stdout)

    def test_sends_the_pinned_script_with_the_pinned_command(self):
        M = "c" * 40
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        line = (self.d / "ssh.log").read_text().splitlines()[-1]
        self.assertTrue(line.startswith("-F /dev/null "), line)
        self.assertTrue(line.endswith(f"saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s {M} submit"), line)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "latredump_login.sh").read_bytes())
        time.sleep(1.1)
        r = self.go(self.sha, "ACK-COV2D-T1", "fetch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "latredump_fetch.sh").read_bytes())
        self.assertEqual(os.listdir(self.d / "priv/snap"), [])


class Shell(unittest.TestCase):
    def test_syntax(self):
        for f in ("sbatch_latredump.sh", "latredump_login.sh", "latredump_fetch.sh", "connect_latredump.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)

    def job(self, git_body, *args):
        d = Path(tempfile.mkdtemp(prefix="latredump-job-"))
        try:
            (d / "pw/deploy/wrapper").mkdir(parents=True)
            (d / "pw/logs").mkdir()
            fake_bin(d, "git", git_body)
            e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin")
            return subprocess.run(["bash", str(HERE / "sbatch_latredump.sh"), str(d / "pw"), *args],
                                  capture_output=True, text=True, env=e, timeout=60)
        finally:
            shutil.rmtree(d)

    def deploy(self, d, producers=1):
        """A deploy that passes the git and bound-blob checks, with an environment whose python3 is 3.11 and has no ROOT."""
        w = d / "pw/deploy/wrapper"
        w.mkdir(parents=True)
        (d / "pw/logs").mkdir()
        (w / "f.txt").write_text("bound\n")
        (d / "pw/bound.sha256").write_text(f"{sha(b'bound' + bytes([10]))}  f.txt\n")
        for i in range(producers):
            (d / f"pw/deploy/producer-{str(i) * 40}").mkdir()
        (w / "setup_salloc_env.sh").write_text(f'export PATH={d}/envbin:$PATH\n')
        (d / "envbin").mkdir()
        (d / "envbin/python3").write_text('#!/bin/bash\n[ "$1" = -V ] && { echo "Python 3.11.9"; exit 0; }\nexit 1\n')
        (d / "envbin/python3").chmod(0o755)
        fake_bin(d, "git", 'dir=$2; case "$3" in rev-parse) if [[ $dir == */wrapper ]]; then echo "' + "c" * 40
                 + '"; else basename "$dir" | sed s/producer-//; fi;; status) ;; esac')

    def test_job_script_dump_needs_pyroot_and_one_producer(self):
        for producers, needle in ((1, "STOP pyroot does not import"), (2, "STOP expected exactly one producer worktree")):
            d = Path(tempfile.mkdtemp(prefix="latredump-job-"))
            try:
                self.deploy(d, producers)
                e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin")
                r = subprocess.run(["bash", str(HERE / "sbatch_latredump.sh"), str(d / "pw"), "c" * 40, "dump",
                                    "t:" + "e" * 64], capture_output=True, text=True, env=e, timeout=60)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(needle, r.stdout)
            finally:
                shutil.rmtree(d)

    def test_job_script_deploy_and_environment_refusals(self):
        cases = (("dump", lambda d: (d / "pw/bound.sha256").write_text(f"{'0' * 64}  f.txt\n"), "STOP bound blobs differ"),
                 ("dump", lambda d: (d / "envbin/python3").write_text(
                     '#!/bin/bash\n[ "$1" = -V ] && { echo "Python 3.12.1"; exit 0; }\nexit 1\n'),
                  "STOP environment did not activate"),
                 ("main", lambda d: None, "STOP no repeat job id"))
        for which, edit, needle in cases:
            d = Path(tempfile.mkdtemp(prefix="latredump-job-"))
            try:
                self.deploy(d)
                edit(d)
                e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin", SLURMD_NODENAME="nid001")
                r = subprocess.run(["bash", str(HERE / "sbatch_latredump.sh"), str(d / "pw"), "c" * 40, which,
                                    "t:" + "e" * 64], capture_output=True, text=True, env=e, timeout=60)
                self.assertEqual(r.returncode, 2, needle + r.stdout + r.stderr)
                self.assertIn(needle, r.stdout)
            finally:
                shutil.rmtree(d)

    def test_main_cancels_the_repeat_unless_its_node_is_excluded(self):
        """#1898 read 1, MAJOR 4: the exclusion is read back and expanded; a failed update or a read-back without
        this node cancels the repeat job (STOP-REPEAT), never a WARN."""
        show = 'if [ "$2" = job ]; then echo "JobId=$3 ExcNodeList=${T_EXC-nid[001]}"; exit ${T_SHOW_RC:-0}; ' \
               'elif [ "$2" = hostnames ]; then case "$3" in "nid[001]") echo nid001;; "") ;; *) echo "$3";; esac; ' \
               'exit ${T_HOST_RC:-0}; fi'
        # codex delta read: a read-back that prints the right node but FAILS is not trusted
        for env, cancelled in (({}, False), ({"T_UPD_RC": "1"}, True), ({"T_EXC": "nid[002]"}, True),
                               ({"T_EXC": ""}, True), ({"T_SHOW_RC": "1"}, True), ({"T_HOST_RC": "1"}, True)):
            d = Path(tempfile.mkdtemp(prefix="latredump-job-"))
            try:
                self.deploy(d)
                (d / "pw/repeat.jobid").write_text("102\n")
                fake_bin(d, "scontrol", f'echo "scontrol $*" >> {d}/calls; case "$1" in update) exit ${{T_UPD_RC:-0}};; '
                                        f'show) {show};; esac')
                fake_bin(d, "scancel", f'echo "scancel $*" >> {d}/calls; exit ${{T_CANCEL_RC:-0}}')
                e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin", SLURMD_NODENAME="nid001", **env)
                r = subprocess.run(["bash", str(HERE / "sbatch_latredump.sh"), str(d / "pw"), "c" * 40, "main",
                                    "t:" + "e" * 64], capture_output=True, text=True, env=e, timeout=60)
                calls = (d / "calls").read_text()
                self.assertIn("scontrol update JobId=102 ExcNodeList=nid001", calls, env)
                self.assertEqual("STOP-REPEAT" in r.stdout, cancelled, (env, r.stdout))
                self.assertEqual("scancel 102" in calls, cancelled, (env, calls))
            finally:
                shutil.rmtree(d)

    def test_a_failed_cancel_of_the_repeat_stops_the_main_job(self):
        """Codex delta read: if the repeat cannot be excluded AND cannot be cancelled, main stops before any work."""
        d = Path(tempfile.mkdtemp(prefix="latredump-job-"))
        try:
            self.deploy(d)
            (d / "pw/repeat.jobid").write_text("102\n")
            fake_bin(d, "scontrol", f'echo "scontrol $*" >> {d}/calls; case "$1" in update) exit 1;; esac')
            fake_bin(d, "scancel", f'echo "scancel $*" >> {d}/calls; exit 1')
            e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin", SLURMD_NODENAME="nid001")
            r = subprocess.run(["bash", str(HERE / "sbatch_latredump.sh"), str(d / "pw"), "c" * 40, "main",
                                "t:" + "e" * 64], capture_output=True, text=True, env=e, timeout=60)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("STOP CANCEL FAILED rc=1 for 102", r.stdout)
            self.assertNotIn("run_latredump rc=", r.stdout)
        finally:
            shutil.rmtree(d)

    def test_fetch_trusts_no_failed_command(self):
        """Codex delta read: a sha256sum that prints a digest and fails, and a failed sort, are FETCH-ERRORs."""
        for name, body, needle in (("sha256sum", 'shasum -a 256 "$@"; case "$1" in *a.out) exit 1;; esac',
                                    "FETCH-ERROR sha256sum logs/a.out"),
                                   ("sort", "exit 1", "FETCH-ERROR sort rc 1")):
            d = Path(tempfile.mkdtemp(prefix="latredump-fetch-"))
            try:
                pw = d / "pw"
                (pw / "logs").mkdir(parents=True)
                (pw / "logs/a.out").write_text("a\n")
                (pw / "logs/b.log").write_text("b\n")
                src = (HERE / "latredump_fetch.sh").read_text()
                (d / "fetch.sh").write_text(src.replace("PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210b\n",
                                                        f"PW={pw}\n"))
                fake_bin(d, name, body)
                if name != "sha256sum":
                    fake_bin(d, "sha256sum", 'exec shasum -a 256 "$@"')
                fake_bin(d, "stat", 'echo 2')
                fake_bin(d, "find", f'printf "logs/a.out\\t2\\nlogs/b.log\\t2\\n"')
                fake_bin(d, "hostname", "echo login01")
                e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin")
                r = subprocess.run(["bash", str(d / "fetch.sh"), "fetch"], capture_output=True, text=True, env=e,
                                   timeout=60)
                self.assertEqual(r.returncode, 3, (name, r.stdout + r.stderr))
                self.assertIn(needle, r.stdout, name)
            finally:
                shutil.rmtree(d)

    def test_fetch_never_prints_an_empty_digest(self):
        """#1898 read 1, MAJOR 3: a failed sha256sum gives FETCH-ERROR and rc 3, never a manifest or FILE line with an
        empty digest."""
        d = Path(tempfile.mkdtemp(prefix="latredump-fetch-"))
        try:
            pw = d / "pw"
            (pw / "logs").mkdir(parents=True)
            (pw / "logs/a.out").write_text("a\n")
            (pw / "logs/b.log").write_text("b\n")
            src = (HERE / "latredump_fetch.sh").read_text()
            assert src.count("PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210b\n") == 1
            (d / "fetch.sh").write_text(src.replace("PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210b\n",
                                                    f"PW={pw}\n"))
            fake_bin(d, "sha256sum", 'case "$1" in *a.out) exit 1;; esac; exec shasum -a 256 "$@"')
            fake_bin(d, "stat", 'echo 2')
            fake_bin(d, "find", f'printf "logs/a.out\\t2\\nlogs/b.log\\t2\\n"')
            fake_bin(d, "hostname", "echo login01")
            e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin")
            r = subprocess.run(["bash", str(d / "fetch.sh"), "fetch"], capture_output=True, text=True, env=e,
                               timeout=60)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("FETCH-ERROR sha256sum logs/a.out", r.stdout)
            self.assertIn("sha256=UNREAD", r.stdout)
            man = [l for l in r.stdout.split("== MANIFEST", 1)[1].splitlines()[1:-1] if not l.startswith("FETCH-ERROR")]
            self.assertEqual(len(man), 1, man)
            self.assertRegex(man[0], r"^[0-9a-f]{64}\t2\tlogs/b\.log$")
            self.assertNotRegex(r.stdout, r"(?m)^\t|sha256= ")
        finally:
            shutil.rmtree(d)

    def test_job_script_refusals(self):
        r = self.job('case "$3" in rev-parse) echo "' + "d" * 40 + '";; status) ;; esac', "c" * 40, "main", "t:" + "e" * 64)
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP the wrapper is not clean at M", r.stdout)
        r = self.job("exit 0", "c" * 40, "other", "t:" + "e" * 64)
        self.assertIn("STOP pass must be dump, main or repeat", r.stdout)
        r = self.job("exit 0", "c" * 40, "dump", "t:x")
        self.assertIn("STOP the table spec carries no sha256", r.stdout)


if __name__ == "__main__":
    unittest.main()
