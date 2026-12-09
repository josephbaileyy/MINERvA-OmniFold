"""Tests of the ENSEMBLE pilot package (local; no NERSC). Run: python3 -B test_pilot.py [-v]

- the committed tables regenerate byte for byte from the committed records at their commit; the generator refuses a
  receipt row, a code set, a fence hit or a flux receipt that does not hold, and schedules the Flux member only with
  a receipt row for it;
- fill_pins.py --check: every digest in pilot_login.sh and connect_pilot.sh is the file's;
- run_pilot.py on fake wrappers (srun replaced by nothing): waves, deferral, the lane cap, refusals, and C-REPEAT
  (another node; check_rerun on the product; every other file bit for bit);
- sbatch_pilot.sh, pilot_login.sh and connect_pilot.sh with fake git, squeue, sacct, iris, lfs, sbatch, scontrol,
  ssh, pmset and ssh-keygen.
"""
import hashlib
import io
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

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path[:0] = [str(HERE), str(REPO / "nd-unfolding/ensemble")]
import ensemble_common as common  # noqa: E402
import fill_pins  # noqa: E402
import make_lr_tables as mlt  # noqa: E402
import make_pilot_tables as mpt  # noqa: E402
import pilot_refs  # noqa: E402
import run_pilot  # noqa: E402

TABLES = HERE / "tables/pilot-members.json"
TABLE = json.loads(TABLES.read_text())
COMMIT, PA, PU = TABLE["commit"], "abdc88c52b909cfc1eb658ae97bd9defc8f640e7", "4231b14de5ea693e92cb31b1358a816b5c2f6625"
PRODUCERS = {1: PA, 2: PU, 3: PU, 4: PU}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def have_commit(c):
    return subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{c}^{{commit}}"], capture_output=True).returncode == 0


@unittest.skipUnless(have_commit(COMMIT) and have_commit(PA), "the record commits are not in this clone")
class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = mpt.build(REPO, COMMIT, PRODUCERS, TABLE["flux_addendum"]["receipt"])

    def test_regenerates_the_committed_tables(self):
        table, files = self.built
        self.assertEqual(json.dumps(table, indent=1, sort_keys=True) + "\n", TABLES.read_text())
        for rel, text in files.items():
            self.assertEqual((REPO / rel).read_text(), text, rel)
        on_disk = {p.relative_to(REPO).as_posix() for p in (HERE / "tables/attempts").rglob("*") if p.is_file()}
        self.assertEqual(on_disk, set(files))
        self.assertEqual([a["attempt"] for a in table["attempts"]],
                         ["m1-float32", "m1-float64", "m2-float32", "m3-float32", "m4-float32"])
        self.assertEqual({a["attempt"]: a["wave"] for a in table["attempts"]},
                         {"m1-float32": 1, "m2-float32": 1, "m3-float32": 1, "m4-float32": 1, "m1-float64": 2})

    def test_inputs_digests_and_cmd(self):
        table, files = self.built
        for a in table["attempts"]:
            for rel, digest in a["inputs_sha256"].items():
                self.assertEqual(sha(files[rel].encode()), digest)
                self.assertIn("{W}/" + rel, a["cmd"])
            self.assertEqual(a["cmd"][a["cmd"].index("--expect-reference-sha256") + 1], a["reference_sha256"])
            self.assertEqual(json.loads(files[f"{mpt.HERE}/tables/attempts/{a['attempt']}/argv.json"]),
                             a["producer_argv"])
            for tok in a["producer_argv"]:
                self.assertFalse(tok.startswith("/pscratch/sd/j/josephrb/MINERvA-OmniFold/"), tok)

    def test_flux_member_deferred_without_receipt(self):
        table, _ = mpt.build(REPO, COMMIT, PRODUCERS)                    # no --flux-receipt
        m3 = [a for a in table["attempts"] if a["member"] == 3]
        self.assertEqual(len(m3), 1)
        self.assertEqual(m3[0]["gate"], "flux-addendum")
        self.assertTrue(m3[0]["deferred"])
        self.assertTrue(all(not a["deferred"] for a in table["attempts"] if a["member"] != 3))
        self.assertFalse([a for a in self.built[0]["attempts"] if a["deferred"]])   # the committed table: all run

    def _patched_show(self, edit):
        real = mpt.show

        def show(repo, commit, path, binary=False):
            return edit(path, real(repo, commit, path, binary=binary), binary)
        return show

    def _refuses(self, show=None, producers=PRODUCERS, flux_receipt=None, staged=None, match=""):
        old_show, old_staged = mpt.show, dict(mpt.STAGED)
        try:
            if show:
                mpt.show = show
            if staged:
                mpt.STAGED.update(staged)
            with self.assertRaisesRegex(mpt.Refused, match):
                mpt.build(REPO, COMMIT, producers, flux_receipt)
        finally:
            mpt.show = old_show
            mpt.STAGED.clear()
            mpt.STAGED.update(old_staged)

    def test_refuses_a_receipt_row_with_another_digest(self):
        bank_cv = f"{mpt.S}/bank/cv.npz"

        def edit(path, data, binary):
            if path == mpt.RECEIPT:
                return re.sub(rf"(RECEIPT\t{re.escape(bank_cv)}\t\d+\t\d+\t)[0-9a-f]{{64}}", r"\g<1>" + "0" * 64, data)
            return data
        self._refuses(self._patched_show(edit), match="not a staging RECEIPT row")

    def test_refuses_the_wrong_code_set(self):
        self._refuses(producers={**PRODUCERS, 1: PU}, match="not the reference's")

    def test_refuses_a_fenced_staged_path(self):
        self._refuses(staged={mpt.ORIG_BKG: mpt.ORIG_BKG}, match="cov2d protected path")

    def test_refuses_a_fence_file_with_another_digest(self):
        def edit(path, data, binary):
            return data + b" " if path == mpt.FENCE else data
        self._refuses(self._patched_show(edit), match="not the fence")

    def test_flux_receipt(self):
        flux = mpt.STAGED[mpt.ORIG_FLUX]
        fake = {"r-ok": f"RECEIPT\t{flux}\t123\t456\t{mpt.FLUX_SHA}\n", "r-bad": f"RECEIPT\t{flux}\t123\t456\t{'1' * 64}\n"}

        def edit(path, data, binary):
            return fake[path] if path in fake else data

        def show(repo, commit, path, binary=False):
            if path in fake:
                return fake[path]
            return real(repo, commit, path, binary=binary)
        real = mpt.show
        self._refuses(show, flux_receipt="r-bad", match="no RECEIPT row")
        mpt.show = show
        try:
            table, files = mpt.build(REPO, COMMIT, PRODUCERS, "r-ok")
        finally:
            mpt.show = real
        m3 = next(a for a in table["attempts"] if a["member"] == 3)
        self.assertIsNone(m3["deferred"])
        self.assertEqual(m3["reads_receipted"][flux]["sha256"], mpt.FLUX_SHA)
        self.assertEqual(table["flux_addendum"]["receipt"], "r-ok")


class Pins(unittest.TestCase):
    def test_fill_pins_check(self):
        self.assertEqual(fill_pins.main(["--check"]), 0)

    def test_bound_covers_the_job_files_and_tables(self):
        bound = fill_pins.bound_files()
        rel = HERE.relative_to(REPO).as_posix()
        for f in ("run_pilot.py", "sbatch_pilot.sh", "tables/pilot-members.json"):
            self.assertIn(f"{rel}/{f}", bound)
        self.assertIn("nd-unfolding/ensemble/ensemble_data.py", bound)
        self.assertIn("nd-unfolding/ensemble/ensemble_common.py", bound)

    def test_flux_scheduled_matches_the_tables(self):
        src = (HERE / "pilot_login.sh").read_text()
        want = int(any(a["gate"] == "flux-addendum" and not a["deferred"] for a in TABLE["attempts"]))
        self.assertIn(f"\nFLUX_SCHEDULED={want}\n", src)


# A fake wrapper for run_pilot: writes a product (meta from FAKE_META or default), a column, a side file and run.json.
FAKE = r'''
import json, os, sys
from pathlib import Path
import numpy as np
args = sys.argv[1:]
def opt(n):
    return args[args.index(n) + 1]
if "--make-table" in args:
    t = Path(opt("--table")); t.parent.mkdir(parents=True, exist_ok=True); t.write_bytes(b"table")
    sys.exit(0)
out = Path(opt("--out")); name = opt("--name")
spec = json.loads(os.environ.get("FAKE_SPEC", "{}")).get(name, {})
if spec.get("rc"):
    out.mkdir(); (out / "STOP.json").write_text(json.dumps({"verdict": "STOP", "node": os.environ.get("SLURMD_NODENAME"), "error": "x"}))
    sys.exit(spec["rc"])
(out / "product/ensemble-columns").mkdir(parents=True); (out / "product/ensemble-union").mkdir()
meta = {"tag": name, "slurm_job": os.environ.get("SLURM_JOB_ID"), **spec.get("meta", {})}
np.savez(out / "product" / (name + ".npz"), xsec_flat=np.arange(4.0) + spec.get("shift", 0), meta=np.array(json.dumps(meta)))
(out / "product/ensemble-columns" / (name + ".w.npz")).write_bytes(spec.get("col", "col").encode())
(out / "product/ensemble-union" / (name + ".union.npz")).write_bytes(b"side")
(out / "run.json").write_text(json.dumps({"verdict": spec.get("verdict", "PASS"), "node": os.environ.get("SLURMD_NODENAME")}))
'''


# A fake of limitation-resolver's wrappers: a RUN record without verdict, and a last stdout line.
FAKE_ENS = r'''
import json, os, sys
from pathlib import Path
import numpy as np
args = sys.argv[1:]
out = Path(args[args.index("--out") + 1]); name = args[args.index("--name") + 1]
spec = json.loads(os.environ.get("FAKE_SPEC", "{}")).get(name, {})
assert out.is_dir() and not any(out.iterdir()), "the wrapper takes a new empty --out"
if spec.get("precreate"):
    (out.parent / spec["precreate"]).mkdir()           # another attempt's out directory
(out / "ensemble-union").mkdir()
np.savez(out / (name + ".npz"), xsec_flat=np.arange(3.0), meta=np.array(json.dumps({"tag": name})))
(out / "ensemble-union" / (name + ".union.npz")).write_bytes(b"side")
rec = {"refused": None, "writer_rc": 0, "complete": {"pass": spec.get("complete", True)},
       "node": os.environ.get("SLURMD_NODENAME")}
(out / "ensemble-union" / f"RUN-x-{os.environ.get('SLURM_JOB_ID')}-{os.getpid()}.json").write_text(json.dumps(rec))
print(json.dumps({"ens_x": spec.get("say", "PASS")}))
'''


class Driver(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-test-"))
        self.w = self.d / "wrapper"
        (self.w / "in").mkdir(parents=True)
        (self.w / "fake.py").write_text(FAKE)
        (self.w / "in/a.json").write_text("[1]\n")
        self.prod = self.d / "deploy"
        (self.prod / ("producer-" + "a" * 40)).mkdir(parents=True)
        (self.w / "nd-unfolding/ensemble").mkdir(parents=True)
        shutil.copy(REPO / "nd-unfolding/ensemble/ensemble_common.py", self.w / "nd-unfolding/ensemble/")
        (self.w / "fake_ens.py").write_text(FAKE_ENS)
        fence = json.dumps({"cov2d_protected_paths": [str(self.d / "protected")] + [f"/nowhere/p{i}" for i in range(35)]})
        (self.w / "fence.json").write_text(fence)
        self.fence = {"path": "fence.json", "sha256": sha(fence.encode())}
        self.roster = set()

    def tearDown(self):
        shutil.rmtree(self.d)

    def attempt(self, name, wave=1, deferred=None):
        return {"attempt": name, "member": 1, "wave": wave, "deferred": deferred,
                "gate": "flux-addendum" if deferred else None,
                "producer_commit": "a" * 40, "inputs_sha256": {"in/a.json": sha(b"[1]\n")},
                "cmd": ["{W}/fake.py", "--name", name, "--out", "{OUT}", "--table", "{TABLE}", "--root", "{ROOT}",
                        "--prod", "{PROD}"],
                "repeat": {"record": "run.json", "products": ["product/*.npz"],
                           "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}}

    def ens_attempt(self, name, wave=2):
        return {"attempt": name, "member": 5, "wave": wave, "deferred": None, "gate": None, "writer": "x",
                "producer_commit": "a" * 40, "inputs_sha256": {}, "make_out": True, "verdict_rule": "ens-stdout",
                "cmd": ["{W}/fake_ens.py", "--name", name, "--out", "{OUT}"],
                "repeat": {"record": "ensemble-union/RUN-x-*-*.json", "products": [name + ".npz"],
                           "bitwise": ["ensemble-union/*.union.npz"]}}

    def tables(self, attempts, name="t.json", entry=True, table_path="table/tab.npz", fence=True, table_cmd=None):
        table = {"schema": "ensemble-pilot-tables/1", "attempts": attempts,
                 "table": {"path": table_path, "producer_commit": "a" * 40,
                           "cmd": table_cmd or ["{W}/fake.py", "--make-table", "--table", "{TABLE}"]} if entry else None}
        if entry and fence:
            table["fence"] = self.fence
        self.roster |= {a["attempt"] for a in attempts}
        p = self.w / name
        p.write_text(json.dumps(table))
        return f"{p}:{sha(p.read_bytes())}"

    def refused(self, why, *args, **kw):
        """rc 2 AND the expected reason: a refusal for any other reason would mask the guard under test."""
        self.assertEqual(self.run_pass(*args, **kw), 2, self.err)
        self.assertIn(why, self.err)

    def run_pass(self, which, spec, node, job="1", fake=None, root="main", roster=None, extra=()):
        env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": job, "FAKE_SPEC": json.dumps(fake or {})}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            specs = spec if isinstance(spec, list) else [spec]
            argv = ["--pass", which, "--wrapper", str(self.w), "--producers", str(self.prod),
                    *(["--root", str(self.d / root)] if root else []), "--srun-json", "[]",
                    "--roster", ",".join(sorted(roster if roster is not None else self.roster)), *extra]
            for sp in specs:
                argv += ["--tables", sp]
            if which == "repeat":
                argv += ["--main-root", str(self.d / "main")]
            buf = io.StringIO()
            real, sys.stderr = sys.stderr, buf
            try:
                return run_pilot.main(argv)
            finally:
                sys.stderr = real
                self.err = buf.getvalue()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_table_path_is_table_slash_a_file_name(self):
        for i, bad in enumerate(("../tab.npz", "table/../../tab.npz", "/tmp/tab.npz", "tab.npz", "table/.x")):
            spec = self.tables([self.attempt("a1")], name=f"t{i}.json", table_path=bad)
            self.refused("is not table/<file name>", "main", spec, "nid1", root=f"bad{i}")
            self.assertFalse((self.d / f"bad{i}").exists(), bad)

    def test_blinding_refuses_any_tape_path(self):
        tape = run_pilot.TAPE
        (self.d / "st/.tape").mkdir(parents=True)
        (self.d / "st/.tape/f").write_text("x")
        (self.d / "link").symlink_to(self.d / "st/.tape/f")
        (self.w / "in/argv.json").write_text(json.dumps({"bkg": f"{tape}/x.npz"}))
        cases = {"t1": {"cmd": ["--bkg", f"{tape}/x.npz"]},              # the staged root's .tape, literally
                 "t2": {"cmd": ["--bkg=/anywhere/.tape/x.npz"]},         # any .tape component, as --opt=value
                 "t3": {"reads": {str(self.d / "link"): "0" * 64}},      # a read that is a symlink into a .tape
                 "t4": {"cmd": ["--argv-json", "{W}/in/argv.json"]},     # a JSON file the cmd names holds one
                 "t5": {"cmd": ["--x", "{OUT}/../.tape/y"]},             # a per-pass placeholder does not hide it
                 "t6": {"cmd": ["--bkg=rel/.tape/x.npz"]}}               # a RELATIVE path (cwd-resolved) too
        for name, kw in cases.items():
            a = self.attempt(name)
            a["cmd"] += kw.get("cmd", [])
            a["reads"] = kw.get("reads", {})
            self.refused("the blinding rule", "preflight", self.tables([a], f"{name}.json"), "nid1",
                         roster={name}, root=None)
            self.assertIn(f"{name}: ", self.err)
        ok = self.attempt("ok")
        ok["cmd"] += ["--x", "/a/my.tape", "--y", "/a/.tapes/b"]        # not a .tape component
        self.assertEqual(self.run_pass("preflight", self.tables([ok], "ok.json"), "nid1", roster={"ok"}, root=None),
                         0, self.err)
        spec = self.tables([self.attempt("tb")], "tb.json", table_cmd=["{W}/fake.py", "--bank", f"{tape}/bank"])
        self.refused("table: ", "preflight", spec, "nid1", roster={"tb"}, root=None)
        self.assertIn("the blinding rule", self.err)

    def test_waves_deferral_and_repeat_pass(self):
        spec = self.tables([self.attempt("a1"), self.attempt("a2"), self.attempt("b1", wave=2),
                            self.attempt("d1", deferred="no receipt")])
        self.assertEqual(self.run_pass("main", spec, "nid1"), 0)
        rec = json.loads((self.d / "main/pilot-run.json").read_text())
        self.assertEqual(rec["attempts"]["d1"], {"wave": 1, "member": 1, "deferred": "no receipt"})
        self.assertFalse((self.d / "main/d1").exists())
        self.assertTrue(rec["pass_all"])
        self.assertEqual(rec["table"]["sha256"], sha(b"table"))
        # same node: refused before anything runs
        self.refused("the main job's node", "repeat", spec, "nid1", root="rep-same")
        self.assertFalse((self.d / "rep-same").exists())
        # another node; slurm_job differs (a PER_RUN field): C-REPEAT passes
        self.assertEqual(self.run_pass("repeat", spec, "nid2", job="2", root="repeat"), 0)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertTrue(rep["pass"])
        self.assertEqual(sorted(rep["attempts"]), ["a1", "a2", "b1"])

    def test_c_repeat_failures(self):
        spec = self.tables([self.attempt("a1"), self.attempt("a2"), self.attempt("a3")])
        self.assertEqual(self.run_pass("main", spec, "nid1"), 0)
        fake = {"a1": {"meta": {"seed": 9}}, "a2": {"col": "other"}, "a3": {"shift": 1e-300}}
        self.assertEqual(self.run_pass("repeat", spec, "nid2", job="2", fake=fake, root="repeat"), 3)
        rep = json.loads((self.d / "repeat/c-repeat.json").read_text())
        self.assertFalse(rep["pass"])
        self.assertIn("check_rerun", rep["attempts"]["a1"]["error"])
        self.assertIn("bytes differ", rep["attempts"]["a2"]["error"])
        self.assertIn("check_rerun", rep["attempts"]["a3"]["error"])

    def test_failed_attempt_is_reported_and_the_rest_run(self):
        spec = self.tables([self.attempt("a1"), self.attempt("a2"), self.attempt("b1", wave=2)])
        self.assertEqual(self.run_pass("main", spec, "nid1", fake={"a1": {"rc": 8}}), 3)
        rec = json.loads((self.d / "main/pilot-run.json").read_text())
        self.assertEqual((rec["attempts"]["a1"]["rc"], rec["attempts"]["a1"]["verdict"]), (8, "STOP"))
        self.assertEqual(rec["attempts"]["b1"]["verdict"], "PASS")
        self.assertFalse(rec["pass_all"])

    def test_fail_verdict_with_rc0_is_not_a_pass(self):
        spec = self.tables([self.attempt("a1")])
        self.assertEqual(self.run_pass("main", spec, "nid1", fake={"a1": {"verdict": "FAIL"}}), 3)

    def test_refusals(self):
        five = [self.attempt(f"a{i}") for i in range(5)]
        self.refused("over 4 lanes", "main", self.tables(five), "nid1", roster={f"a{i}" for i in range(5)})
        spec = self.tables([self.attempt("a1")])
        bad = spec[:-64] + "0" * 64
        self.refused("is not " + "0" * 64, "main", bad, "nid1", roster={"a1"})
        (self.w / "in/a.json").write_text("[2]\n")
        self.refused("in the wrapper checkout is not", "main", spec, "nid1", roster={"a1"})
        (self.w / "in/a.json").write_text("[1]\n")
        (self.d / "main").mkdir()
        self.refused("main exists", "main", spec, "nid1", roster={"a1"})
        dup = self.tables([self.attempt("a1"), self.attempt("a1", wave=2)], "dup.json")
        self.refused("occurs twice", "main", dup, "nid1", root="m2", roster={"a1"})
        noprod = self.attempt("a1")
        noprod["producer_commit"] = "b" * 40
        self.refused("no producer clone", "main", self.tables([noprod], "np.json"), "nid1", root="m3", roster={"a1"})
        self.assertFalse((self.d / "m2").exists())

    def test_ref_placeholder_and_a_second_table(self):
        a = self.attempt("a1")
        a["cmd"] += ["--ref", "{REF}"]
        specs = [self.tables([self.ens_attempt("b1")], "lr.json", entry=False), self.tables([a])]
        self.assertEqual(self.run_pass("main", specs, "nid1", extra=["--refs", str(self.d / "refs")]), 0)
        rec = json.loads((self.d / "main/pilot-run.json").read_text())
        self.assertIn(str((self.d / "refs").resolve()), rec["attempts"]["a1"]["argv"])
        self.assertEqual(rec["attempts"]["b1"]["verdict"], "PASS")
        two = self.tables([self.attempt("c1")], "two.json", fence=False)
        self.refused("carry a table entry, not exactly 1", "main", [specs[1], two], "nid1", root="m9", roster={"a1", "c1"})

    def test_ens_stdout_verdict_and_repeat(self):
        spec = self.tables([self.ens_attempt("e1", wave=1), self.ens_attempt("e2", wave=1), self.ens_attempt("e3", wave=1)])
        fake = {"e2": {"say": "STOP"}, "e3": {"complete": False}}
        self.assertEqual(self.run_pass("main", spec, "nid1", fake=fake), 3)
        rec = json.loads((self.d / "main/pilot-run.json").read_text())["attempts"]
        self.assertEqual([rec[k]["verdict"] for k in ("e1", "e2", "e3")], ["PASS", "STOP", "STOP"])
        self.assertEqual(rec["e1"]["node"], "nid1")
        spec = self.tables([self.ens_attempt("e1", wave=1)], "one.json")
        self.assertEqual(self.run_pass("main", spec, "nid1", root="m1", roster={"e1"}), 0)
        (self.d / "main").rename(self.d / "main-old")
        (self.d / "m1").rename(self.d / "main")
        self.assertEqual(self.run_pass("repeat", spec, "nid2", job="2", root="repeat", roster={"e1"}), 0)
        # the same Slurm job for both passes is not a repeat in another job
        self.assertEqual(self.run_pass("repeat", spec, "nid3", job="1", root="repeat2", roster={"e1"}), 3)
        rep = json.loads((self.d / "repeat2/c-repeat.json").read_text())
        self.assertIn("two named Slurm jobs", rep["attempts"]["e1"]["error"])

    def test_the_out_dir_is_fresh_and_job_owned(self):
        """Each make_out attempt's --out is created by the driver, empty, mode 0700, owned by the job's uid; one that
        exists already (here made by a wave-1 attempt) is refused before its wrapper runs."""
        spec = self.tables([self.ens_attempt("e1", wave=1)], "own.json")
        self.assertEqual(self.run_pass("main", spec, "nid1", root="own", roster={"e1"}), 0)
        st = os.stat(self.d / "own/e1")
        self.assertEqual((st.st_mode & 0o777, st.st_uid), (0o700, os.getuid()))
        spec = self.tables([self.ens_attempt("f1", wave=1), self.ens_attempt("f2", wave=2)], "pre.json")
        self.refused("File exists", "main", spec, "nid1", root="pre", roster={"f1", "f2"},
                     fake={"f1": {"precreate": "f2"}})
        self.assertEqual(list((self.d / "pre/f2").iterdir()), [])          # f2's wrapper never ran

    def test_roster_deferral_fence_and_receipt_refusals(self):
        self.refused("are not the roster", "main", self.tables([self.attempt("a1")]), "nid1", roster={"a1", "zz"})
        bad = self.attempt("d1")
        bad["deferred"] = "why not"                        # not the Flux-addendum attempt
        self.refused("only the Flux-addendum attempt", "main", self.tables([bad], "b.json"), "nid1", roster={"d1"})
        empty = self.attempt("x1")
        empty["repeat"]["bitwise"] = []
        self.refused("non-empty product and bitwise", "main", self.tables([empty], "e.json"), "nid1", roster={"x1"})
        (self.d / "protected").mkdir()
        (self.d / "protected/f").write_text("x")
        hit = self.attempt("h1")
        hit["reads"] = {str(self.d / "protected/f"): "0" * 64}
        self.refused("cov2d protected path", "main", self.tables([hit], "h.json"), "nid1", roster={"h1"})
        (self.d / "staged").write_text("abc")
        st = os.lstat(self.d / "staged")
        rec = self.attempt("r1")
        rec["reads_receipted"] = {str(self.d / "staged"): {"size": 3, "mtime_ns": st.st_mtime_ns, "sha256": "0" * 64}}
        self.assertEqual(self.run_pass("preflight", self.tables([rec], "r.json"), "nid1", roster={"r1"}, root=None), 0)
        (self.d / "staged").write_text("abcd")
        self.refused("is not the receipted file", "preflight", self.tables([rec], "r.json"), "nid1", roster={"r1"}, root=None)
        for name in ("main", "m"):
            self.assertFalse((self.d / name).exists())

    def test_unfilled_placeholder_refused(self):
        a = self.attempt("a1")
        a["cmd"].append("{NOPE}")
        self.refused("unfilled placeholder", "main", self.tables([a]), "nid1")

    def test_repeat_refuses_a_changed_main_table(self):
        spec = self.tables([self.attempt("a1")])
        self.assertEqual(self.run_pass("main", spec, "nid1"), 0)
        (self.d / "main/table/tab.npz").write_bytes(b"other")
        self.refused("the main pass's table is not", "repeat", spec, "nid2", root="repeat")


def fake_bin(d, name, body):
    p = d / "bin" / name
    p.parent.mkdir(exist_ok=True)
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


class Refs(unittest.TestCase):
    def setUp(self):
        import tarfile
        self.d = Path(tempfile.mkdtemp(prefix="pilot-refs-"))
        self.payload = {"x/a.npz": b"alpha" * 100, "x/b.npz": b"beta" * 50}
        with tarfile.open(self.d / "src.tar", "w") as tf:
            for name, data in self.payload.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
        fake_bin(self.d, "hsi", f'echo "$*" >> {self.d}/hsi.log; set -- $2; cp {self.d}/src.tar "$2"')

    def tearDown(self):
        shutil.rmtree(self.d)

    def table(self, refs):
        t = {"attempts": [{"attempt": f"m{i}", "reference_tape": r, "deferred": None} for i, r in enumerate(refs)]}
        p = self.d / "t.json"
        p.write_text(json.dumps(t))
        return f"{p}:{sha(p.read_bytes())}"

    def ref(self, member, **kw):
        data = self.payload[member]
        return {"hpss_tar": "/home/j/x.tar", "member": member, "sha256": sha(data), "bytes": len(data), **kw}

    def refused(self, why, spec, dest):
        """rc 2 AND the expected reason, so that one guard cannot pass for another's refusal."""
        buf = io.StringIO()
        real, sys.stderr = sys.stderr, buf
        try:
            rc = self.go(spec, dest)
        finally:
            sys.stderr = real
        self.assertEqual(rc, 2, buf.getvalue())
        self.assertIn(why, buf.getvalue())

    def go(self, spec, dest="refs"):
        return pilot_refs.main(["--tables", spec, "--dest", str(self.d / dest), "--work", str(self.d / (dest + "-tar")),
                                "--hsi", str(self.d / "bin/hsi")])

    def test_fetches_each_tar_once_and_checks_each_member(self):
        self.assertEqual(self.go(self.table([self.ref("x/a.npz"), self.ref("x/b.npz")])), 0)
        self.assertEqual((self.d / "refs/x/a.npz").read_bytes(), self.payload["x/a.npz"])
        self.assertEqual((self.d / "refs/x/b.npz").read_bytes(), self.payload["x/b.npz"])
        self.assertEqual(len((self.d / "hsi.log").read_text().splitlines()), 1)

    def test_refusals(self):
        self.refused("hashes to", self.table([self.ref("x/a.npz", sha256="0" * 64)]), "r1")
        self.assertFalse((self.d / "r1/x/a.npz").exists())
        self.refused("is not a regular file of 3 bytes", self.table([self.ref("x/a.npz", bytes=3)]), "r2")
        self.refused("two entries name different bytes",
                     self.table([self.ref("x/a.npz"), self.ref("x/a.npz", sha256="1" * 64)]), "r3")
        self.assertEqual(self.go(self.table([self.ref("x/a.npz")]), "r4"), 0)
        self.refused("File exists", self.table([self.ref("x/a.npz")]), "r4")        # an existing dest is refused
        self.assertEqual(self.go(self.table([])), 0)


@unittest.skipUnless(have_commit(COMMIT), "the record commit is not in this clone")
class LRRows(unittest.TestCase):
    def rows(self, **kw):
        bank_cv = f"{mpt.S}/bank/cv.npz"
        cv_sha = mpt.receipt(REPO, COMMIT)[bank_cv]["sha256"]
        base = {"writer": "s5p_nullexp", "wrapper": "nd-unfolding/ensemble/ens_s5p_nullexp.py",
                "argv": ["--out", "$OUT", "--", "$PR/nd-unfolding/s5p_nullexp.py", "--bank", "$S/bank", "--ref", "$REF/x.npz"],
                "producer_commit": PU, "reference": {"hpss_tar": "/home/j/josephrb/f0b.tar", "member": "a/x.npz",
                                                     "sha256": "2" * 64, "bytes": 10},
                "reads": [{"path": "$S/bank/cv.npz", "sha256": cv_sha}], "product": "x.npz", "threads": 32,
                "record": "ensemble-union/RUN-x-*.json", "products": ["x.npz"], "bitwise": ["ensemble-union/*.npz"],
                "stop_file": "ensemble-union/STOP-x.npz.json"}
        rows = [dict(base, member=m) for m in (5, 6, 7)]
        for k, v in kw.items():
            rows[0][k] = v
        return rows

    def convert(self, rows):
        real = mpt.show

        def show(repo, commit, path, binary=False):
            if path == "lr.json":
                b = json.dumps({"schema": "lr-members/1", "members": rows}).encode()
                return b if binary else b.decode()
            return real(repo, commit, path, binary=binary)
        mpt.show = show
        try:
            return mlt.convert(REPO, COMMIT, "lr.json")
        finally:
            mpt.show = real

    def test_converts(self):
        t = self.convert(self.rows())
        a = t["attempts"][0]
        self.assertEqual((a["attempt"], a["wave"]), ("m5", 2))
        self.assertEqual(a["cmd"][:3], ["{W}/nd-unfolding/ensemble/ens_s5p_nullexp.py", "--out", "{OUT}"])
        self.assertIn(f"{mpt.S}/bank", a["cmd"])
        self.assertIn("{PROD}/nd-unfolding/s5p_nullexp.py", a["cmd"])
        self.assertIn("{REF}/x.npz", a["cmd"])
        self.assertEqual((a["verdict_rule"], a["make_out"]), ("ens-stdout", True))
        self.assertIsNone(t["table"])

    def test_refusals(self):
        for kw, match in (({"argv": ["$HOME/x"]}, "unmapped"),
                          ({"reads": [{"path": "$S/bank/cv.npz", "sha256": "0" * 64}]}, "RECEIPT"),
                          ({"reads": [{"path": mpt.ORIG_NPZ, "sha256": "0" * 64}]}, "protected"),
                          ({"argv": ["--out", "$OUT", mpt.ORIG_BKG]}, "protected"),
                          ({"wrapper": "../x.py"}, "wrapper"),
                          ({"producer_commit": "x"}, "40 hex"),
                          ({"argv": ["--out", "$OUT", f"--bkg={mpt.ORIG_BKG}"]}, "protected"),
                          ({"argv": ["--out", "$OUT", "--npz", f"{mpt.S}/inputs/of_inputs_5d.npz"]}, "declared read"),
                          ({"argv": ["--out", "$OUT", "--x", "$OUT/y"]}, "exactly once"),
                          ({"bitwise": []}, "non-empty")):
            with self.assertRaisesRegex(mpt.Refused, match):
                self.convert(self.rows(**kw))
        with self.assertRaisesRegex(mpt.Refused, "exactly members"):
            self.convert(self.rows()[:2])


class Login(unittest.TestCase):
    M = "c" * 40

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-login-"))
        src = (HERE / "pilot_login.sh").read_text()
        src = src.replace("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n", 1)
        src = src.replace("FLUX=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/", f"FLUX={self.d}/", 1)
        # the staged flux file is a stand-in whose digest replaces the pinned one (the Flux member is scheduled)
        (self.d / "flux_integral_universes_MEFHC.root").write_bytes(b"stand-in flux")
        src = src.replace(f"FLUX_SHA={mpt.FLUX_SHA}\n", f"FLUX_SHA={sha(b'stand-in flux')}\n", 1)
        src = src.replace("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy", 1)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        log = self.d / "calls.log"
        # git: clone copies the real files the bound list names; rev-parse prints the commit the dir stands for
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
        # sacct: like NERSC's (2026-12-08 submit, s.err "Too wide of a date range in query"), it refuses a start
        # that is not a relative window of at most 14 days, the range the cov2d guard uses and that NERSC accepts
        fake_bin(self.d, "sacct", f'''echo "sacct $*" >> {log}
s=""; while [ $# -gt 0 ]; do [ "$1" = -S ] && s=$2; shift; done
case "$s" in now-[0-9]days|now-1[0-4]days) ;; *) echo "sacct: error: Too wide of a date range in query" >&2; exit 1 ;; esac
exit ${{T_SA_RC:-0}}''')
        fake_bin(self.d, "iris", 'echo "m3246_g x y ${T_USED:-100} ${T_ALLOC:-1000}"')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
case "$*" in *_main*) echo 101;; *) [ -n "${{T_REPFAIL:-}}" ] && exit 1; echo 102;; esac''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = show ] && echo "JobId=$3 TimeLimit=${{T_TL:-01:30:00}} JobState=PENDING"; exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *run_pilot.py*) echo "preflight $*" >> {log}; exit ${{T_PREFLIGHT:-0}} ;;
  *pilot_refs.py*) echo "refs $*" >> {log}; exit ${{T_REFS:-0}} ;;
esac
exec {sys.executable} "$@"''')
        self.log = log

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", **env)
        args = args or (self.M, "submit")
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def test_submits_held_main_then_repeat_and_releases(self):
        r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SUBMITTED main=101 repeat=102", r.stdout)
        sb = [l for l in self.calls().splitlines() if l.startswith("sbatch")]
        self.assertEqual(len(sb), 2)
        self.assertIn("--hold", sb[0])
        self.assertIn("-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t 01:30:00", sb[0])
        self.assertIn("--dependency=afterany:101", sb[1])
        self.assertEqual((self.d / "ps/ensemble-pilot-20261208/repeat.jobid").read_text(), "102\n")
        self.assertEqual((self.d / "ps/ensemble-pilot-20261208/main.jobid").read_text(), "101\n")
        calls = self.calls()
        self.assertLess(calls.index("preflight"), calls.index("refs"))
        self.assertLess(calls.index("refs"), calls.index("sbatch"))
        self.assertIn("--roster m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7", calls)
        self.assertIn("ensemble-pilot-20261208/job/sbatch_pilot.sh", sb[0])
        self.assertIn("scontrol release 101", self.calls())
        self.assertTrue((self.d / "ps/ensemble-pilot-20261208/bound.sha256").is_file())

    def test_gates(self):
        self.assertEqual(self.go("abc", "submit").returncode, 2)
        self.assertEqual(self.go(self.M, "fetch").returncode, 2)
        for env in ({"T_QUEUED": "enspilot_main"}, {"T_USED": "999"}, {"T_KB": "21474836000"}, {"T_SQ_RC": "1"},
                    {"T_SA_RC": "1"}, {"T_PREFLIGHT": "2"}, {"T_REFS": "2"}):
            r = self.go(**env)
            self.assertEqual(r.returncode, 2, env)
            self.assertIn("STOP", r.stdout)
            self.assertNotIn("sbatch", self.calls(), env)
            shutil.rmtree(self.d / "ps/ensemble-pilot-20261208", ignore_errors=True)
        (self.d / "ps/ensemble-pilot-20261208").mkdir()
        self.assertEqual(self.go().returncode, 2)

    def test_repeat_failure_and_time_limit_cancel(self):
        r = self.go(T_REPFAIL="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 101", self.calls())
        self.assertEqual((self.d / "ps/ensemble-pilot-20261208/main.jobid").read_text(), "101\n")
        shutil.rmtree(self.d / "ps/ensemble-pilot-20261208")
        self.log.unlink()
        r = self.go(T_TL="00:30:00")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 101 102", self.calls())
        self.assertNotIn("scontrol release", self.calls())

    def test_bound_blob_changed_refuses_before_sbatch(self):
        # a git clone that brings a changed run_pilot.py
        src = (self.d / "bin/git").read_text().replace(
            "exit 0; fi", 'echo "# changed" >> "$4/' + HERE.relative_to(REPO).as_posix() + '/run_pilot.py"; exit 0; fi', 1)
        (self.d / "bin/git").write_text(src)
        r = self.go()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertNotIn("sbatch", self.calls())

    def test_flux_scheduled_checks_the_staged_file(self):
        self.assertIn("\nFLUX_SCHEDULED=1\n", self.script.read_text())     # the committed state: member 3 scheduled
        self.assertIn(f"FLUX_SHA={sha(b'stand-in flux')}\n", self.script.read_text())
        (self.d / "flux_integral_universes_MEFHC.root").write_bytes(b"not the file")
        r = self.go()
        self.assertEqual(r.returncode, 2)
        self.assertIn("staged flux file", r.stdout)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pilot-conn-")).resolve()
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("pilot_login.sh", "pilot_fetch.sh"):
            shutil.copy(HERE / f, self.pkg / f)
        src = (HERE / "connect_pilot.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_pilot.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        self.repo_pkg = self.d / "repo" / HERE.relative_to(REPO)
        for sub_ in ("tables", "lr"):
            shutil.copytree(HERE / sub_, self.repo_pkg / sub_)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_pilot.sh").read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_pilot.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60)

    def test_gates(self):
        M = "c" * 40
        self.assertEqual(self.go("0" * 64, "ACK-COV2D-T1", "submit", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "submit", M).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "submit", M).returncode, 3)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", "abc").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "other").returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", M, T_CERT="1000").returncode, 4)
        # 2400 s: above the step's own floor (1800 + 300) but under the gate's (1800 + 900): only the gate refuses
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", M, T_CERT="2400")
        self.assertEqual(r.returncode, 4, r.stdout)
        self.assertIn("REFUSED: the NERSC cert", r.stdout)
        self.assertFalse((self.d / "out").exists())
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "pilot_login.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "submit", M, "--check-only").returncode, 3)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "fetch", "--check-only").returncode, 0)
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'Battery Power'\"")
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T1", "fetch").returncode, 3)

    def relogin(self, edit):
        """Rewrite the login copy with edit(text) and re-pin it in the launcher copy; return the launcher's sha."""
        lp, cp = self.pkg / "pilot_login.sh", self.pkg / "connect_pilot.sh"
        old = sha(lp.read_bytes())
        lp.write_text(edit(lp.read_text()))
        src = cp.read_text()
        self.assertEqual(src.count(old), 1)
        cp.write_text(src.replace(old, sha(lp.read_bytes())))
        return sha(cp.read_bytes())

    def test_blinding(self):
        M, tok = "c" * 40, "ACK-COV2D-T1"
        r = self.go(self.sha, tok, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        n = int(re.search(r"blinding: (\d+) bound table files", r.stdout).group(1))
        self.assertEqual(n, len([p for p in (HERE / "tables").rglob("*") if p.is_file()]))   # lr/ is the converter's
                                                                                              # input; no job reads it
        t = self.repo_pkg / "tables/pilot-members.json"
        orig = t.read_bytes()
        t.write_bytes(orig + b"\n")                                    # a bound table changed in this checkout
        r = self.go(self.sha, tok, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("not the bound", r.stdout)
        t.write_bytes(orig)
        lr = self.repo_pkg / "tables/lr-members.json"
        o = lr.read_bytes()
        new = o + b'\n"$S/.tape/a.npz"\n'                             # a bound table naming .tape, rebound
        lr.write_bytes(new)
        s = self.relogin(lambda x: x.replace(sha(o), sha(new)))
        r = self.go(s, tok, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("names a .tape path", r.stdout)
        lr.write_bytes(o)
        s = self.relogin(lambda x: x.replace(sha(new), sha(o)) + "# " + run_pilot.TAPE + "/x\n")
        r = self.go(s, tok, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("the login snapshot names a .tape path", r.stdout)
        s = self.relogin(lambda x: re.sub(r"^[0-9a-f]{64}  \S*/pilot-20261208/(tables|lr)/\S*\n", "",
                                          x[:x.index("# " + run_pilot.TAPE)], flags=re.M))
        r = self.go(s, tok, "submit", M, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        self.assertIn("binds no table files", r.stdout)
        self.assertEqual(self.go(s, tok, "fetch", "--check-only").returncode, 0)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_pinned_script_with_the_pinned_command(self):
        M = "c" * 40
        r = self.go(self.sha, "ACK-COV2D-T1", "submit", M)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        line = (self.d / "ssh.log").read_text().splitlines()[-1]
        self.assertTrue(line.startswith("-F /dev/null "), line)
        self.assertTrue(line.endswith(f"saul.nersc.gov exec timeout -k 10 1500 nice -n 19 bash -s {M} submit"), line)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "pilot_login.sh").read_bytes())
        time.sleep(1.1)
        r = self.go(self.sha, "ACK-COV2D-T1", "fetch")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        line = (self.d / "ssh.log").read_text().splitlines()[-1]
        self.assertTrue(line.endswith("saul.nersc.gov exec timeout -k 10 900 nice -n 19 bash -s fetch"), line)
        self.assertEqual((self.d / "stdin").read_bytes(), (HERE / "pilot_fetch.sh").read_bytes())
        self.assertEqual(os.listdir(self.d / "priv/snap"), [])
        time.sleep(1.1)                       # OUT is <mode>-<UTC seconds>: a relaunch in the same second refuses
        r = self.go(self.sha, "ACK-COV2D-T1", "fetch", T_RC="5")
        self.assertEqual(r.returncode, 5)


class Shell(unittest.TestCase):
    def test_syntax(self):
        for f in ("sbatch_pilot.sh", "pilot_login.sh", "pilot_fetch.sh", "connect_pilot.sh"):
            r = subprocess.run(["bash", "-n", str(HERE / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)

    def test_job_script_refuses_an_unclean_deploy(self):
        d = Path(tempfile.mkdtemp(prefix="pilot-job-"))
        try:
            (d / "pw/deploy/wrapper").mkdir(parents=True)
            (d / "pw/logs").mkdir()
            fake_bin(d, "git", 'case "$3" in rev-parse) echo "' + "d" * 40 + '";; status) ;; esac')
            e = dict(os.environ, PATH=f"{d}/bin:/usr/bin:/bin:/sbin")
            r = subprocess.run(["bash", str(HERE / "sbatch_pilot.sh"), str(d / "pw"), "c" * 40, "main", "m1-float32", "t:x"],
                               capture_output=True, text=True, env=e, timeout=60)
            self.assertEqual(r.returncode, 2)
            self.assertIn("STOP the wrapper is not clean at M", r.stdout)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
