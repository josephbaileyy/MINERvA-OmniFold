#!/usr/bin/env python3
"""Tests for the E witness package: e_witness.py (pre, compare, argv), sbatch_e_witness.sh (local mode) and
make_e_witness.py (--check).

    python3 -m unittest -v test_e_witness            (from this directory; numpy needed; no lightgbm needed)

The compare modules come from the nd-unfolding/ found above this file (the checkout under test). The pre and compare
tests run ``python3 -I e_witness.py`` against a fixture built in a temp dir: two git deploys holding fake row scripts,
reference products written as npz with planted metas, an edges dir, an M checkout holding copies of the compare modules
and the package, and a pins file naming them. The run roots in those metas are the real ones (``e_witness.ROOTS``), as
strings only; nothing under /pscratch or /global is opened. LR's three planted-meta refusals are RootLeaves.test_e1_*,
test_c3_root_leaf_refused and test_e1_missing_forcedbins_refused, each also run end to end in PreEndToEnd.
Generator runs make_e_witness.py in-process against this git checkout (it reads commits, never the working tree).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PKG_REL = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/"
           "step4/e-witness")
PY = sys.executable
C3, CL, E1 = "fs4_T0B0_C3_s800008", "fs4_T0B0_B_closure_nuwro", "E1_-"
COMPARE = ("nd-unfolding/fs4_manifest.py", "nd-unfolding/fs4t1_manifest.py")


def _find_root() -> Path:
    for p in HERE.parents:
        if all((p / f).is_file() for f in COMPARE):
            return p
    raise RuntimeError("no nd-unfolding/ with the compare modules above this file")


ROOT = _find_root()
ND = ROOT / "nd-unfolding"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"_t_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


EW = _load("e_witness")
sys.path.insert(0, str(ND))
import fs4_manifest as M  # noqa: E402

R_E1, R_T0 = EW.ROOTS
STAGE_IN = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"  # an input root: not a run root
FAKE_GITCFG = "/tmp/ew-fake-setup-gitconfig"   # the fixture setup's own value: the e1 lane must export /dev/null after it
# The fixture setup also unsets PYTHONNOUSERSITE, so only the e1 re-export after the setup restores it (lanes and node.txt)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(d, *a):
    r = subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *a],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


# ------------------------------------------------------------------------------------------------- planted metas
def e1_meta(code: dict) -> dict:
    return {"code_sha256": dict(code), "seed": 7, "slurm_job": "62950872", "seconds_unfold": 1.5,
            "estimator_params": [{"n_estimators": 100, "forcedbins_filename": f"{R_E1}/edges/E1_clf{i}.json"}
                                 for i in (1, 2, 3)],
            "refinement": {"seconds": 3.0, "classifier_params": {"forcedbins_filename": f"{R_E1}/edges/E1_ref.json"}},
            "inputs": {"npz": f"{STAGE_IN}/x.npz"}}


def c3_meta(code: dict) -> dict:
    return {"code_sha256": {**code, "candidate": "B0"}, "seed": 800008, "inputs": {"npz": f"{STAGE_IN}/x.npz"},
            "fs4": {"code_sha256": {"fs4_t0_entry.py": code["fs4_t0_entry.py"]}, "out": f"{R_T0}/runs/T0B0/c3"},
            "seconds_load": 2.0}


def closure_meta(code: dict, probe: str) -> dict:
    return {"code_sha256": dict(code), "stability_probe": {"code_sha256": probe},
            "hypothesis": {"path": f"{STAGE_IN}/h.npz"}, "alternative": {"path": f"{STAGE_IN}/a.npz"}}


def write_product(path: Path, meta: dict, xsec=None) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.arange(6, dtype=np.float64) if xsec is None else xsec
    with open(path, "wb") as fh:
        np.savez(fh, meta=np.array(json.dumps(meta, sort_keys=True)), xsec_flat=arr)
    return path.read_bytes()


ROW_SCRIPT = '''import os, shutil, sys
a = sys.argv
out = a[a.index("--out") + 1]
print("SLURM_CPUS_PER_TASK=" + os.environ.get("SLURM_CPUS_PER_TASK", "unset"))
if os.path.realpath(os.environ.get("EW_FAKE_SETUP", "/nonesuch")) != os.path.realpath(os.getcwd()):
    print("not run from its deploy after sourcing its setup")
    sys.exit(7)
name = os.path.basename(out)
if os.path.exists(os.path.join(os.getcwd(), "FAIL_" + name)):
    sys.exit(1)
if os.path.exists(os.path.join(os.getcwd(), "EMPTY_" + name)):
    sys.exit(0)
os.makedirs(out, exist_ok=True)
src = os.path.join(os.getcwd(), "products", name)
for f in os.listdir(src):
    shutil.copyfile(os.path.join(src, f), os.path.join(out, f))
'''


class Fixture:
    """Deploys, references, edges, M checkout and pins in ``tmp``. ``plant(metas)`` edits metas before they are written;
    ``witness_xsec`` makes the deploys' products (what the rows write) differ from the references; ``fail`` is a row's
    output-dir name whose script exits 1, ``empty`` one whose script exits 0 having written nothing; ``no_lgbm`` leaves
    lightgbm out of the deploys' environment. Each deploy's setup exports EW_FAKE_SETUP=<deploy>, and the row script
    exits 7 unless it runs from that deploy with it set."""

    def __init__(self, tmp: Path, plant=None, witness_xsec=None, fail=None, empty=None, no_lgbm=False):
        self.tmp = tmp
        self.d0, self.d1, self.m = tmp / "d0", tmp / "d1", tmp / "M"
        code = {}
        for d in (self.d0, self.d1):
            (d / "nd-unfolding").mkdir(parents=True)
            for s in ("fs4_t0_entry.py", "fb_pilot_s.py"):
                (d / "nd-unfolding" / s).write_text(ROW_SCRIPT)
            (d / "nd-unfolding" / "estimator_stability_probe.py").write_text("# probe\n")
            (d / "fakesite" / "lightgbm").mkdir(parents=True)
            if not no_lgbm:
                (d / "fakesite" / "lightgbm" / "__init__.py").write_text('__version__ = "0.0-test"\n')
            else:
                (d / "fakesite" / "README").write_text("no lightgbm here\n")
            (d / "setup_salloc_env.sh").write_text(
                f'export PATH="{os.path.dirname(PY)}:$PATH"\nexport PYTHONPATH="{d}/fakesite"\n'
                f'export EW_FAKE_SETUP="{d}"\nexport GIT_CONFIG_GLOBAL={FAKE_GITCFG}\nunset PYTHONNOUSERSITE\n')
        for s in ("fs4_t0_entry.py", "fb_pilot_s.py"):
            code[s] = sha(ROW_SCRIPT.encode())
        probe = sha(b"# probe\n")
        self.cmap = {"fs4_t0_entry.py": "nd-unfolding/fs4_t0_entry.py", "fb_pilot_s.py": "nd-unfolding/fb_pilot_s.py",
                     "stability_probe.code_sha256": "nd-unfolding/estimator_stability_probe.py"}
        metas = {E1: e1_meta(code), C3: c3_meta(code), CL: closure_meta(code, probe)}
        if plant:
            plant(metas)
        ref = tmp / "ref"
        self.out = {E1: ("runs/E1", "pfb_E1_b-_j-.npz"), C3: ("runs/T0B0/c3", "nominal_a0_s800008.npz"),
                    CL: ("runs/T0B0/closure/closure_nuwro", "fs4_T0B0_closure_nuwro_s991000.npz")}
        self.refs, self.ref_sha = {}, {}
        for tid, (od, fn) in self.out.items():
            p = ref / ("e1" if tid == E1 else "t0") / od / fn
            self.refs[tid], self.ref_sha[tid] = str(p), sha(write_product(p, metas[tid]))
            d = self.d1 if tid == E1 else self.d0
            prod = d / "products" / os.path.basename(od) / fn
            prod.parent.mkdir(parents=True, exist_ok=True)
            if witness_xsec is not None and tid == C3:
                write_product(prod, metas[tid], witness_xsec)
            else:
                shutil.copyfile(p, prod)
        if fail:
            (self.d0 / f"FAIL_{fail}").write_text("")
        if empty:
            (self.d0 / f"EMPTY_{empty}").write_text("")
        self.edir = tmp / "edges"
        self.edir.mkdir()
        edges = {}
        for n in ("E1_clf1.json", "E1_ref.json"):
            (self.edir / n).write_text(json.dumps({"edges": [0, 1, n]}))
            edges[n] = sha((self.edir / n).read_bytes())
        heads = {}
        for d in (self.d0, self.d1):
            git(d, "init", "-q")
            git(d, "add", "-A")
            git(d, "commit", "-q", "-m", "deploy")
            heads[d] = git(d, "rev-parse", "HEAD")
        t0row = {}
        for tid in (C3, CL):
            od, fn = self.out[tid]
            t0row[tid] = {"argv": ["fs4_t0_entry.py", "--install", "B0", "--", "--npz", f"{STAGE_IN}/x.npz",
                                   "--out", f"{R_T0}/{od}"],
                          "code_files": self.cmap, "deploy_pin": heads[self.d0], "out_dir_rel": od,
                          "out_rel": f"{od}/{fn}", "reference": self.refs[tid], "reference_sha256": self.ref_sha[tid]}
        self.pins = {
            "schema": "e-witness-pins/1",
            "compare": {"commit": "0" * 40, "sha256": {f: sha((ROOT / f).read_bytes()) for f in COMPARE}},
            "t0": {"deploy": str(self.d0), "pin": heads[self.d0], "root": R_T0, "rows": t0row},
            "e1": {"argv": ["nd-unfolding/fb_pilot_s.py", "run", "--set", "E1", "--edges", f"{R_E1}/edges",
                            "--workdir", "{SHM}", "--", "--out", "{W}/runs/E1"],
                   "code_files": self.cmap, "deploy": str(self.d1), "pin": heads[self.d1], "root": R_E1,
                   "edges_dir": str(self.edir), "edges_sha256": edges, "out_rel": "runs/E1/pfb_E1_b-_j-.npz",
                   "reference": self.refs[E1], "reference_sha256": self.ref_sha[E1]}}
        self.pins_path = tmp / "pins.json"
        self.write_pins()
        # the M checkout: the compare modules and the package (this file's e_witness.py and the test pins)
        for f in COMPARE:
            (self.m / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, self.m / f)
        (self.m / PKG_REL).mkdir(parents=True)
        shutil.copyfile(HERE / "e_witness.py", self.m / PKG_REL / "e_witness.py")
        shutil.copyfile(self.pins_path, self.m / PKG_REL / "pins.json")
        git(self.m, "init", "-q")
        git(self.m, "add", "-A")
        git(self.m, "commit", "-q", "-m", "M")
        self.m_head = git(self.m, "rev-parse", "HEAD")
        self.nd = str(self.m / "nd-unfolding")

    def write_pins(self):
        self.pins_path.write_text(json.dumps(self.pins, indent=1, sort_keys=True))

    def ew(self, *args):
        return subprocess.run([PY, "-I", str(HERE / "e_witness.py"), *args], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})

    def pre(self, record: Path):
        return self.ew("pre", "--nd", self.nd, "--pins", str(self.pins_path), "--deploy-t0", str(self.d0),
                       "--deploy-e1", str(self.d1), "--record", str(record))

    def witness(self, w: Path):
        """W as the rows would leave it: each reference copied to its out_rel."""
        for tid, (od, fn) in self.out.items():
            (w / od).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.refs[tid], w / od / fn)

    def compare(self, w: Path, record: Path):
        return self.ew("compare", "--nd", self.nd, "--pins", str(self.pins_path), "--witness", str(w),
                       "--record", str(record))


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="ewt-")
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()


# ------------------------------------------------------------------------------------------------- unit tests
def found_for(metas: dict) -> dict:
    return {tid: EW.root_places(M, m) for tid, m in metas.items()}


def base_metas() -> dict:
    code = {"fs4_t0_entry.py": "a" * 64, "fb_pilot_s.py": "b" * 64}
    return {E1: e1_meta(code), C3: c3_meta(code), CL: closure_meta(code, "c" * 64)}


class RootLeaves(unittest.TestCase):
    def test_roots_are_the_pinned_run_roots(self):
        pins = json.loads((HERE / "pins.json").read_text())
        self.assertEqual(EW.ROOTS, (pins["e1"]["root"], pins["t0"]["root"]))

    def test_clean_metas_pass_and_name_list_indices(self):
        found = found_for(base_metas())
        EW.check_roots(found)
        self.assertEqual(sorted(x["place"] for x in found[E1]), sorted(EW.E1_PLACES))
        self.assertIn("estimator_params[1].forcedbins_filename", [x["place"] for x in found[E1]])

    def test_e1_extra_root_leaf_refused(self):
        m = base_metas()
        m[E1]["inputs"]["edges_copy"] = f"{R_E1}/edges/extra.json"
        with self.assertRaisesRegex(EW.Stop, "E1_-: the run root occurs"):
            EW.check_roots(found_for(m))

    def test_e1_t0_root_leaf_refused(self):
        m = base_metas()
        m[E1]["estimator_params"][0]["note"] = f"{R_T0}/runs/x"
        with self.assertRaisesRegex(EW.Stop, "E1_-"):
            EW.check_roots(found_for(m))

    def test_c3_root_leaf_refused(self):
        m = base_metas()
        m[C3]["inputs"]["out"] = f"{R_T0}/runs/T0B0/c3"
        with self.assertRaisesRegex(EW.Stop, f"{C3}: the run root occurs"):
            EW.check_roots(found_for(m))

    def test_a_root_is_matched_as_a_whole_path(self):
        """LR MINOR 2: the T0 deploy path holds the T0 root as a prefix; it must not count as a root place"""
        for v, want in ((f"{R_T0}/x", True), (R_T0, True), (f"--out={R_T0}", True), (f'["{R_T0}"]', True),
                        (f"{R_T0}-deploy/x", False), (f"{R_T0}.bak", False), (f"{R_T0}_2/x", False), (f"{R_T0}x", False)):
            with self.subTest(v=v):
                self.assertIs(EW.names_root(v, R_T0), want)
                self.assertEqual(EW.places({"a": [v]}, R_T0, "m"), ["m.a[0]"] if want else [])

    def test_a_deploy_path_in_c3_is_not_a_root_place(self):
        m = base_metas()
        m[C3]["inputs"]["src"] = f"{R_T0}-deploy/nd-unfolding/fs4_t0_entry.py"
        EW.check_roots(found_for(m))
        m[C3]["inputs"]["src"] = f"{R_T0}/x"
        with self.assertRaisesRegex(EW.Stop, f"{C3}: the run root occurs"):
            EW.check_roots(found_for(m))

    def test_closure_root_leaf_refused(self):
        m = base_metas()
        m[CL]["hypothesis"]["path"] = f"{R_T0}/runs/h.npz"
        with self.assertRaisesRegex(EW.Stop, f"{CL}: the run root occurs"):
            EW.check_roots(found_for(m))

    def test_e1_missing_forcedbins_refused(self):
        m = base_metas()
        del m[E1]["refinement"]["classifier_params"]["forcedbins_filename"]
        with self.assertRaisesRegex(EW.Stop, "E1_-: the run root occurs"):
            EW.check_roots(found_for(m))

    def test_e1_forcedbins_off_root_refused(self):
        m = base_metas()
        m[E1]["estimator_params"][2]["forcedbins_filename"] = f"{STAGE_IN}/edges/E1_clf3.json"
        with self.assertRaises(EW.Stop):
            EW.check_roots(found_for(m))

    def test_root_inside_a_nested_list_is_named(self):
        m = base_metas()
        m[C3]["inputs"]["files"] = ["/x", {"p": [f"{R_T0}/y"]}]
        found = found_for(m)
        self.assertEqual([x["place"] for x in found[C3]], ["inputs.files[1].p[0]"])
        with self.assertRaises(EW.Stop):
            EW.check_roots(found)

    def test_excluded_leaves_are_ignored(self):
        m = base_metas()  # c3_meta's fs4 block already holds the T0 root
        m[C3]["slurm_job"] = f"{R_T0}/odd"
        m[CL]["stability_probe"]["code_sha256"] = f"{R_T0}/odd"
        m[E1]["refinement"]["seconds"] = f"{R_E1}/odd"
        found = found_for(m)
        self.assertEqual(found[C3], [])
        self.assertEqual(found[CL], [])
        EW.check_roots(found)

    def test_factor_inside_code_sha256_is_not_excluded(self):
        m = base_metas()
        m[C3]["code_sha256"]["candidate"] = f"{R_T0}/odd"
        with self.assertRaises(EW.Stop):
            EW.check_roots(found_for(m))

    def test_row_set_must_be_the_three(self):
        found = found_for(base_metas())
        del found[CL]
        with self.assertRaisesRegex(EW.Stop, "not the three"):
            EW.check_roots(found)
        found = found_for(base_metas())
        found["extra"] = []
        with self.assertRaisesRegex(EW.Stop, "not the three"):
            EW.check_roots(found)


class CodeFiles(unittest.TestCase):
    def test_merges_blocks_and_skips_factors(self):
        out = EW.code_files(c3_meta({"fs4_t0_entry.py": "a" * 64, "fb_pilot_s.py": "b" * 64}))
        self.assertEqual(out, {"fs4_t0_entry.py": "a" * 64, "fb_pilot_s.py": "b" * 64})
        out = EW.code_files(closure_meta({"x.py": "a" * 64}, "c" * 64))
        self.assertEqual(out, {"x.py": "a" * 64, "stability_probe.code_sha256": "c" * 64})

    def test_refusals(self):
        bad = [{"code_sha256": {"x.py": "A" * 64}}, {"code_sha256": {"x.py": "a" * 63}},
               {"code_sha256": {"x.py": "a" * 64}, "fs4": {"code_sha256": {"x.py": "b" * 64}}},
               {"code_sha256": {}}, {"code_sha256": ["a" * 64]}, {"seed": 1},
               {"code_sha256": {"x.py": "a" * 64}, "stability_probe": {"code_sha256": "zz"}},
               {"code_sha256": {"candidate": "B0"}}]
        for meta in bad:
            with self.subTest(meta=meta), self.assertRaises(EW.Stop):
                EW.code_files(meta)


class RowArgv(unittest.TestCase):
    pins = json.loads((HERE / "pins.json").read_text())
    W, S = "/w/e-witness", "/dev/shm/ew-1"

    def test_real_t0_rows_move_only_out(self):
        for tid, r in self.pins["t0"]["rows"].items():
            with self.subTest(tid):
                got = EW.row_argv(self.pins, tid, self.W, self.S)
                self.assertEqual(got[0], f"nd-unfolding/{r['argv'][0]}")
                i = r["argv"].index("--out") + 1
                self.assertEqual(got[i], f"{self.W}/{r['out_dir_rel']}")
                self.assertEqual([x for j, x in enumerate(got[1:], 1) if j != i],
                                 [x for j, x in enumerate(r["argv"][1:], 1) if j != i])
                self.assertFalse(any(R_T0 in x for x in got))

    def test_real_e1_fills_placeholders(self):
        got = EW.row_argv(self.pins, E1, self.W, self.S)
        argv = self.pins["e1"]["argv"]
        self.assertEqual(got[argv.index("{SHM}")], self.S)
        self.assertEqual(got[argv.index("--out") + 1], f"{self.W}/runs/E1")
        self.assertEqual(len(got), len(argv))
        self.assertFalse(any("{W}" in x or "{SHM}" in x for x in got))
        self.assertEqual(sum(x != y for x, y in zip(got, argv)), 2)

    def test_witness_and_shm_refusals(self):
        for w, s in (("w/rel", self.S), (self.W + "/", self.S), (self.W, "/tmp/shm"), (self.W, "/dev/shmx/a"),
                     (R_T0, self.S), (R_T0 + "/sub", self.S), ("/pscratch/sd/j/josephrb", self.S),
                     (R_E1 + "/w", self.S)):
            for row in (C3, E1):
                with self.subTest(w=w, s=s, row=row), self.assertRaises(EW.Stop):
                    EW.row_argv(self.pins, row, w, s)

    def test_a_deploy_path_in_the_argv_is_not_the_root(self):
        p = json.loads(json.dumps(self.pins))
        p["t0"]["rows"][C3]["argv"].extend(["--code", f"{R_T0}-deploy/nd-unfolding"])
        self.assertEqual(EW.row_argv(p, C3, self.W, self.S)[-1], f"{R_T0}-deploy/nd-unfolding")

    def test_t0_argv_refusals(self):
        def bad(edit):
            p = json.loads(json.dumps(self.pins))
            edit(p["t0"]["rows"][C3])
            return p
        cases = {
            "two --out": lambda r: r["argv"].extend(["--out", "/x"]),
            "no --out": lambda r: r.__setitem__("argv", [x for x in r["argv"] if x != "--out"]),
            "out elsewhere": lambda r: r.__setitem__("out_dir_rel", "runs/other"),
            "root in argv": lambda r: r["argv"].extend(["--log", f"{R_T0}/log"]),
            "script path": lambda r: r["argv"].__setitem__(0, "nd-unfolding/fs4_t0_entry.py"),
        }
        for name, edit in cases.items():
            with self.subTest(name), self.assertRaises(EW.Stop):
                EW.row_argv(bad(edit), C3, self.W, self.S)
        with self.assertRaisesRegex(EW.Stop, "unknown row"):
            EW.row_argv(self.pins, "nope", self.W, self.S)

    def test_e1_argv_refusals(self):
        def bad(edit):
            p = json.loads(json.dumps(self.pins))
            edit(p["e1"]["argv"])
            return p
        cases = {
            "two SHM": lambda a: a.extend(["--x", "{SHM}"]),
            "two W": lambda a: a.extend(["--log", "{W}/log"]),
            "W not at out": lambda a: a.__setitem__(a.index("--out") + 1, "{W}/runs/other"),
            "script": lambda a: a.__setitem__(0, "nd-unfolding/other.py"),
            "bare script": lambda a: a.__setitem__(0, "fb_pilot_s.py"),
        }
        for name, edit in cases.items():
            with self.subTest(name), self.assertRaises(EW.Stop):
                EW.row_argv(bad(edit), E1, self.W, self.S)

    def test_cli_prints_nul_separated(self):
        r = subprocess.run([PY, "-I", str(HERE / "e_witness.py"), "argv", "--pins", str(HERE / "pins.json"),
                            "--row", C3, "--witness", self.W, "--shm", self.S], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.decode().split("\0")[:-1], EW.row_argv(self.pins, C3, self.W, self.S))
        self.assertTrue(r.stdout.endswith(b"\0"))
        r = subprocess.run([PY, "-I", str(HERE / "e_witness.py"), "argv", "--pins", str(HERE / "pins.json"),
                            "--row", C3, "--witness", R_T0, "--shm", self.S], capture_output=True)
        self.assertEqual((r.returncode, r.stdout), (3, b""))


class LoadCompare(TmpCase):
    def test_pinned_sha_mismatch_stops_before_import(self):
        pins = {"compare": {"sha256": {COMPARE[0]: "0" * 64, COMPARE[1]: sha((ROOT / COMPARE[1]).read_bytes())}}}
        with self.assertRaisesRegex(EW.Stop, "not its pin"):
            EW.load_compare(str(ND), pins)

    def test_modules_come_from_nd_only(self):
        f = Fixture(self.tmp)
        rec = self.tmp / "pre.json"
        r = f.pre(rec)
        self.assertEqual(r.returncode, 0, r.stderr)
        # a planted fs4_manifest beside e_witness.py would shadow nd without -I; the pre-step must not import it
        (f.m / "nd-unfolding" / "fs4_manifest.py").write_text("raise SystemExit('planted')\n")
        r = f.pre(self.tmp / "pre2.json")
        self.assertEqual(r.returncode, 3)
        self.assertIn("not its pin", json.loads((self.tmp / "pre2.json").read_text())["stop"])


# ------------------------------------------------------------------------------------------------- pre, end to end
class PreEndToEnd(TmpCase):
    def run_pre(self, f):
        rec = self.tmp / "pre.json"
        r = f.pre(rec)
        return r, json.loads(rec.read_text())

    def test_happy(self):
        r, rec = self.run_pre(Fixture(self.tmp))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(rec["ok"])
        self.assertEqual([s["step"] for s in rec["steps"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual(sorted(x["place"] for x in rec["steps"][3]["root_places"][E1]), sorted(EW.E1_PLACES))
        self.assertEqual(rec["steps"][3]["root_places"][C3], [])
        self.assertEqual(set(rec["steps"][2]["code_identity"][CL]),
                         {"fs4_t0_entry.py", "fb_pilot_s.py", "stability_probe.code_sha256"})
        self.assertEqual(rec["steps"][4]["edges"], 2)

    def test_code_identity_pairs_pin_their_deploy_revision(self):
        """Each step-3 pair names the git object it was measured at: ``revision`` is its row's deploy pin (step 1).

        docs/orchestration/verify_hash_bindings.py's collect() routes a {file, sha256} dict with a string ``revision``
        to its revision-pinned set (``git show <revision>:<file>``) instead of today's worktree; without it a fetched
        pre.json fails that check (the 2026-12-18 fetch, OMITTED.txt; DIR-RULING-EW-SRUN-EXPORT-1218 (5)).
        """
        f = Fixture(self.tmp)
        r, rec = self.run_pre(f)
        self.assertEqual(r.returncode, 0, r.stderr)
        want = {C3: f.pins["t0"]["pin"], CL: f.pins["t0"]["pin"], E1: f.pins["e1"]["pin"]}
        self.assertNotEqual(f.pins["t0"]["pin"], f.pins["e1"]["pin"])
        ident = rec["steps"][2]["code_identity"]
        self.assertEqual(set(ident), set(want))
        for tid, pairs in ident.items():
            self.assertTrue(pairs, tid)
            for key, pair in pairs.items():
                with self.subTest(tid=tid, key=key):
                    self.assertEqual(set(pair), {"file", "sha256", "revision"})
                    self.assertEqual(pair["revision"], want[tid])
                    d = f.d1 if tid == E1 else f.d0
                    got = subprocess.run(["git", "-C", str(d), "show", f"{pair['revision']}:{pair['file']}"],
                                         capture_output=True, check=True).stdout
                    self.assertEqual(hashlib.sha256(got).hexdigest(), pair["sha256"])

    def test_inputs_are_recorded_never_a_stop(self):
        """LR MINOR 3: step 6 records the inputs no pin covers; a missing one is recorded, not a stop"""
        small = self.tmp / "alt.json"
        small.write_text('{"a": 1}\n')
        big = self.tmp / "bank.root"
        with open(big, "wb") as fh:
            fh.truncate(EW.INPUT_SHA_MAX + 1)   # sparse: no bytes written
        dep = f"{R_T0}-deploy/nd-unfolding/x.py"   # names the deploy, not the root

        def plant(m):
            m[CL]["alternative"]["path"] = str(small)
            m[C3]["fs4"]["opened"] = [str(big), dep, f"{STAGE_IN}/missing.npz", "/dev/shm/ew-x/tmp.npz"]
        r, rec = self.run_pre(Fixture(self.tmp, plant=plant))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["steps"][3]["root_places"][C3], [])
        s6 = rec["steps"][5]
        self.assertEqual((s6["step"], s6["ok"], s6["record_only"]), (6, True, True))
        by = {tid: {x["path"]: x for x in xs} for tid, xs in s6["inputs"].items()}
        self.assertEqual(set(by), {E1, C3, CL})
        self.assertEqual(by[CL][str(small)]["sha256"], sha(small.read_bytes()))
        self.assertEqual(by[CL][str(small)]["size"], small.stat().st_size)
        self.assertEqual(by[C3][str(big)]["size"], EW.INPUT_SHA_MAX + 1)
        self.assertIsNone(by[C3][str(big)]["sha256"])
        self.assertIn("larger than", by[C3][str(big)]["sha256_skipped"])
        self.assertIn("error", by[C3][dep])
        self.assertIn("error", by[C3][f"{STAGE_IN}/missing.npz"])
        self.assertIn(f"{STAGE_IN}/x.npz", by[C3])   # from the pinned argv
        self.assertNotIn("/dev/shm/ew-x/tmp.npz", by[C3])
        for xs in s6["inputs"].values():   # the T0 rows' --out sits under the root: never recorded
            for x in xs:
                self.assertFalse(any(EW.names_root(x["path"], root) for root in EW.ROOTS), x["path"])

    def assert_stop(self, f, step, text):
        r, rec = self.run_pre(f)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIs(rec["ok"], False)
        self.assertIn(text, rec["stop"])
        self.assertEqual([s["step"] for s in rec["steps"] if s["ok"]], list(range(1, step)))
        return rec

    def test_e1_extra_root_leaf_refused(self):
        rec = self.assert_stop(Fixture(self.tmp, plant=lambda m: m[E1]["inputs"].update(x=f"{R_E1}/x")), 4, E1)
        self.assertIs(rec["steps"][3]["ok"], False)
        self.assertIn("inputs.x", [x["place"] for x in rec["steps"][3]["root_places"][E1]])

    def test_c3_root_leaf_refused(self):
        rec = self.assert_stop(Fixture(self.tmp, plant=lambda m: m[C3].update(out=f"{R_T0}/runs/T0B0/c3")), 4, C3)
        self.assertEqual([x["place"] for x in rec["steps"][3]["root_places"][C3]], ["out"])

    def test_e1_missing_forcedbins_refused(self):
        rec = self.assert_stop(Fixture(self.tmp, plant=lambda m: m[E1]["refinement"].pop("classifier_params")), 4, E1)
        self.assertEqual(len(rec["steps"][3]["root_places"][E1]), 3)

    def test_deploy_dirty(self):
        f = Fixture(self.tmp)
        (f.d1 / "untracked.txt").write_text("x")
        self.assert_stop(f, 1, "status")

    def test_deploy_off_pin(self):
        f = Fixture(self.tmp)
        f.pins["t0"]["pin"] = "1" * 40
        f.write_pins()
        self.assert_stop(f, 1, "pin 1111")

    def test_deploy_is_a_link(self):
        f = Fixture(self.tmp)
        os.symlink(f.d0, self.tmp / "d0link")
        f.d0 = self.tmp / "d0link"
        self.assert_stop(f, 1, "link")

    def test_reference_sha_mismatch(self):
        f = Fixture(self.tmp)
        f.pins["t0"]["rows"][CL]["reference_sha256"] = "2" * 64
        f.write_pins()
        self.assert_stop(f, 2, "SHA256SUMS line")

    def test_code_digest_mismatch(self):
        f = Fixture(self.tmp, plant=lambda m: m[E1]["code_sha256"].update({"fb_pilot_s.py": "3" * 64}))
        self.assert_stop(f, 3, "the reference recorded 3333")

    def test_probe_digest_mismatch(self):
        f = Fixture(self.tmp, plant=lambda m: m[CL]["stability_probe"].update(code_sha256="4" * 64))
        self.assert_stop(f, 3, "estimator_stability_probe.py")

    def test_unmapped_code_key(self):
        f = Fixture(self.tmp, plant=lambda m: m[C3]["fs4"]["code_sha256"].update({"other.py": "5" * 64}))
        self.assert_stop(f, 3, "the pins map to no file")

    def test_edges_mismatch(self):
        f = Fixture(self.tmp)
        with open(f.edir / "E1_ref.json", "a") as fh:
            fh.write(" ")
        self.assert_stop(f, 5, "edges/E1_ref.json")

    def test_compare_pin_mismatch(self):
        f = Fixture(self.tmp)
        f.pins["compare"]["sha256"][COMPARE[1]] = "6" * 64
        f.write_pins()
        r, rec = self.run_pre(f)
        self.assertEqual(r.returncode, 3)
        self.assertIn("not its pin", rec["stop"])

    def test_record_exists_is_refused_and_kept(self):
        f = Fixture(self.tmp)
        rec = self.tmp / "pre.json"
        rec.write_text("keep")
        r = f.pre(rec)
        self.assertEqual(r.returncode, 3)
        self.assertEqual(rec.read_text(), "keep")


# ------------------------------------------------------------------------------------------------- compare
class CompareEndToEnd(TmpCase):
    def setUp(self):
        super().setUp()
        self.f = Fixture(self.tmp)
        self.w = self.tmp / "W"
        self.f.witness(self.w)

    def run_cmp(self):
        rec = self.tmp / "compare.json"
        r = self.f.compare(self.w, rec)
        return r, json.loads(rec.read_text())

    def rewrite(self, tid, edit=None, xsec=None):
        od, fn = self.f.out[tid]
        p = self.w / od / fn
        prod = M.read_product(p)
        meta = prod["meta"]
        if edit:
            edit(meta)
        write_product(p, meta, xsec)

    def test_equal(self):
        r, rec = self.run_cmp()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(rec["equal"])
        self.assertEqual(set(rec["rows"]), {E1, C3, CL})
        self.assertTrue(all(x["equal"] and x["arrays_compared"] == ["xsec_flat"] for x in rec["rows"].values()))

    def test_array_differs(self):
        self.rewrite(CL, xsec=np.arange(6, dtype=np.float64) + 1e-15)
        r, rec = self.run_cmp()
        self.assertEqual(r.returncode, 4)
        self.assertEqual(rec["rows"][CL]["arrays_differ"], ["xsec_flat"])
        self.assertTrue(rec["rows"][C3]["equal"])

    def test_witness_root_leaf_is_meta_differ(self):
        self.rewrite(C3, edit=lambda m: m.update(out=f"{self.w}/runs/T0B0/c3"))
        r, rec = self.run_cmp()
        self.assertEqual(r.returncode, 4)
        self.assertEqual(rec["rows"][C3]["meta_differ"], ["out"])

    def test_excluded_leaf_differs_still_equal(self):
        self.rewrite(E1, edit=lambda m: (m.update(seconds_unfold=99.0, slurm_job="9"),
                                         m["refinement"].update(seconds=77.0)))
        r, rec = self.run_cmp()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_missing_product_stops_and_keeps_rows(self):
        od, fn = self.f.out[E1]
        (self.w / od / fn).unlink()
        r, rec = self.run_cmp()
        self.assertEqual(r.returncode, 3)
        self.assertIs(rec["ok"], False)
        self.assertEqual(set(rec["rows"]), {C3, CL})


# ------------------------------------------------------------------------------------------------- the job, locally
SBATCH = HERE / "sbatch_e_witness.sh"


class JobLocal(TmpCase):
    def setUp(self):
        super().setUp()
        self.stage = self.tmp / "stage"
        self.stage.mkdir()
        self.w = self.tmp / "W"

    def job(self, f, *args, env=None, w=None):
        e = {"PATH": f"{os.path.dirname(PY)}:/usr/bin:/bin", "HOME": str(self.tmp), "EW_LOCAL_TEST": "1",
             "EW_T_W": str(w or self.w), "EW_T_STAGE": str(self.stage), "EW_T_PY": PY, "EW_T_CPT": "128"}
        e.update(env or {})
        e = {k: v for k, v in e.items() if v is not None}
        a = list(args) if args else [str(f.m), f.m_head]
        return subprocess.run(["/bin/bash", str(SBATCH), *a], capture_output=True, text=True, env=e, timeout=600)

    def status(self):
        return json.loads((self.w / "status.json").read_text())

    def test_equal(self):
        f = Fixture(self.tmp)
        r = self.job(f)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.status()["result"], "EQUAL")
        self.assertTrue(json.loads((self.w / "compare.json").read_text())["equal"])
        self.assertTrue(json.loads((self.w / "pre.json").read_text())["ok"])
        sums = (self.w / "SHA256SUMS").read_text()
        for name in ("pre.json", "compare.json", "node.txt", f"{f.out[C3][0]}/{f.out[C3][1]}"):
            self.assertIn(f"./{name}\n", sums)
        node = (self.w / "node.txt").read_text()
        self.assertIn("lightgbm 0.0-test", node)
        self.assertEqual(node.count("== "), 2)
        for tid in (E1, C3, CL):
            self.assertEqual((self.w / "logs" / f"{tid}.rc").read_text().strip(), "0")
            self.assertIn("SLURM_CPUS_PER_TASK=unset", (self.w / "logs" / f"{tid}.log").read_text())
            self.assertTrue((self.w / "logs" / f"{tid}.time").is_file())
        self.assertFalse(any(p.name.startswith("ew-local") for p in Path("/dev/shm").iterdir()))

    def test_each_lane_runs_under_its_references_environment(self):
        """LR MAJOR 1: t0 lanes get HOME, PATH (SLURM_* on the cluster) and the setup; the e1 lane gets step (iii)'s
        declared env -i set, and the four Python/git values again after the setup. node.txt likewise."""
        f = Fixture(self.tmp)
        r = self.job(f)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        def env(name):
            return dict(x.split("=", 1) for x in (self.w / "logs" / name).read_text().splitlines() if "=" in x)
        bash_own = {"PWD", "SHLVL", "_", "OLDPWD"}
        e1_set = {"PFBCLEAN": "1", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
                  "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        for tid in (E1, C3, CL):
            with self.subTest(tid):
                want = e1_set if tid == E1 else {}
                d = str(f.d1 if tid == E1 else f.d0)
                pre = env(f"{tid}.lane-env-pre.txt")
                self.assertEqual(set(pre) - bash_own, {"HOME", "PATH", *want})
                self.assertEqual({k: pre[k] for k in want}, want)
                post = env(f"{tid}.lane-env.txt")
                self.assertEqual(post["EW_FAKE_SETUP"], d)
                self.assertEqual(post["GIT_CONFIG_GLOBAL"], "/dev/null" if tid == E1 else FAKE_GITCFG)
                self.assertEqual("PYTHONNOUSERSITE" in post, tid == E1)
                site = (self.w / "logs" / f"{tid}.site.txt").read_text()
                self.assertIn(f"user_site {tid != E1} ", site)
                self.assertIn(f"lightgbm_file {d}/fakesite/lightgbm/__init__.py", site)
        node = (self.w / "node.txt").read_text()
        t0_part, e1_part = node.split(f"== {f.d1} (e1 lane environment)")
        self.assertIn(f"== {f.d0} (t0 lane environment)", t0_part)
        self.assertIn("user_site True ", t0_part)
        self.assertIn("user_site False ", e1_part)
        self.assertEqual(node.count("lightgbm 0.0-test"), 2)

    def test_different(self):
        f = Fixture(self.tmp, witness_xsec=np.arange(6, dtype=np.float64) * 2)
        r = self.job(f)
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)
        self.assertEqual(self.status()["result"], "DIFFERENT")
        self.assertEqual(json.loads((self.w / "compare.json").read_text())["rows"][C3]["arrays_differ"], ["xsec_flat"])

    def test_pre_stop(self):
        f = Fixture(self.tmp, plant=lambda m: m[C3].update(out=f"{R_T0}/runs/T0B0/c3"))
        r = self.job(f)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertEqual(self.status()["rc"], 3)
        self.assertFalse((self.w / "argv").exists() and any((self.w / "argv").iterdir()))
        self.assertFalse((self.w / "logs" / f"{C3}.rc").exists())

    def test_row_fails(self):
        f = Fixture(self.tmp, fail="closure_nuwro")
        r = self.job(f)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn(CL, self.status()["stop"])
        self.assertFalse((self.w / "compare.json").exists())

    def test_compare_stop(self):
        f = Fixture(self.tmp, empty="c3")
        r = self.job(f)
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertEqual(self.status()["rc"], 6)
        self.assertIs(json.loads((self.w / "compare.json").read_text())["ok"], False)
        self.assertTrue((self.w / "SHA256SUMS").is_file())

    def test_environment_record_needs_lightgbm(self):
        f = Fixture(self.tmp, no_lgbm=True)
        r = self.job(f)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("environment record", self.status()["stop"])
        self.assertFalse((self.w / "logs" / f"{E1}.rc").exists())

    def test_guards(self):
        f = Fixture(self.tmp)
        other = Fixture(Path(tempfile.mkdtemp(prefix="ewt-o-", dir=self.tmp)))
        # each guard stops with ITS message (a later check refusing for another reason does not count)
        cases = {
            "no local flag": (dict(env={"EW_LOCAL_TEST": None}), "outside Slurm without EW_LOCAL_TEST"),
            "cluster W": (dict(w=f"{self.tmp}/pscratch/x"), "a local test names a cluster path"),
            "global W": (dict(w=f"{self.tmp}/global/x"), "a local test names a cluster path"),
            "usage": (dict(args=(str(f.m),)), "usage: sbatch_e_witness.sh"),
            "M not hex": (dict(args=(str(f.m), "abc")), "usage: sbatch_e_witness.sh"),
            "M off head": (dict(args=(str(f.m), other.m_head)), "not M"),
            "no stage": (dict(env={"EW_T_STAGE": str(self.tmp / "nostage")}), "no stage"),
        }
        for name, (kw, msg) in cases.items():
            with self.subTest(name):
                r = self.job(f, *kw.get("args", ()), env=kw.get("env"), w=kw.get("w"))
                self.assertEqual(r.returncode, 2, name + ": " + r.stdout + r.stderr)
                self.assertIn(msg, r.stderr, name)
                self.assertFalse(self.w.exists())
                if kw.get("w"):
                    self.assertFalse(Path(kw["w"]).exists(), name)
                    self.assertFalse(Path(kw["w"]).parent.exists(), name)
        # an existing W is refused up front: nothing is written into it
        self.w.mkdir()
        r = self.job(f)
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"STOP: {self.w} exists (a fresh root only)", r.stderr)
        self.assertEqual(list(self.w.iterdir()), [])

    def test_m_deploy_dirty(self):
        f = Fixture(self.tmp)
        (f.m / "x").write_text("x")
        r = self.job(f)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not clean", r.stderr)
        self.assertFalse(self.w.exists())


# ------------------------------------------------------------------------------------------------- srun, as Slurm runs it
class SrunArgv(unittest.TestCase):
    """The Slurm branch's srun argv, which the local tests cannot run (they use the SRUN=(env) stand-in).

    Job 63414737 stopped at the node record: under #SBATCH --export=NIL the re-exec keeps SLURM_EXPORT_ENV=NIL, srun
    reads it as its export mode, and the step started with no environment ("execve(): bash: No such file or
    directory"). DIR-RULING-EW-SRUN-EXPORT-1218: SRUN carries --export=ALL, and both steps use that SRUN.
    """
    TEXT = SBATCH.read_text()
    LINES = TEXT.splitlines()
    CODE = [ln for ln in LINES if not ln.lstrip().startswith("#")]
    SLURM_IF = 'if [ -n "${SLURM_JOB_ID:-}" ]; then'

    def slurm_branch(self):
        i = self.LINES.index(self.SLURM_IF)
        j = next(k for k in range(i + 1, len(self.LINES)) if self.LINES[k] == "else")
        k = next(n for n in range(j + 1, len(self.LINES)) if self.LINES[n] == "fi")
        return i, j, k

    def test_the_slurm_branch_srun_argv_exports_all(self):
        i, j, _ = self.slurm_branch()
        assign = [ln for ln in self.LINES[i:j] if ln.lstrip().startswith("SRUN=(")]
        self.assertEqual(len(assign), 1, assign)
        consts = [ln for ln in self.LINES if ln.startswith(("LANES_N=", "THREADS="))]
        self.assertEqual(len(consts), 2, consts)
        # evaluate the script's own lines, as bash would, and read back the array
        prog = "\n".join([*consts, assign[0].strip(), 'printf "%s\\0" "${SRUN[@]}"'])
        out = subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", prog], capture_output=True, check=True,
                             env={"PATH": "/usr/bin:/bin"}).stdout.decode().split("\0")[:-1]
        self.assertEqual(out, ["srun", "--export=ALL", "--nodes=1", "--ntasks=1", "--cpus-per-task=128",
                               "--cpu-bind=none", "--exclusive", "--gres=none"])
        self.assertIn("#SBATCH --export=NIL", self.LINES)   # the premise: the job itself exports nothing

    def test_both_steps_run_the_slurm_branch_srun(self):
        """The node record and the lane step use "${SRUN[@]}" itself, and nothing replaces SRUN after the branch."""
        i, j, k = self.slurm_branch()
        sets = [n for n, ln in enumerate(self.LINES) if ln.lstrip().startswith("SRUN=")]
        self.assertEqual(len(sets), 2, sets)
        self.assertTrue(i < sets[0] < j < sets[1] < k, (i, j, k, sets))
        self.assertEqual(self.LINES[sets[1]].strip(), "SRUN=(env)")
        # the stand-in branch cannot run under Slurm: EW_LOCAL_TEST inside a job and a job id outside it both stop
        self.assertIn('[ -z "${EW_LOCAL_TEST:-}" ] || { echo "[ew] STOP: EW_LOCAL_TEST inside Slurm" >&2; exit 2; }',
                      [ln.strip() for ln in self.LINES[i:j]])
        after = "\n".join(ln for ln in self.LINES[k + 1:] if not ln.lstrip().startswith("#"))
        for bad in (r"(^|[^A-Za-z0-9_{$])SRUN(\+?=|\[[^@])",                      # SRUN=, SRUN+=, SRUN[0]=
                    r"\b(unset|declare|local|typeset|readonly|mapfile|read)\b[^\n]*\bSRUN\b"):
            self.assertIsNone(re.search(bad, after, re.M), bad)
        steps = [ln.strip() for ln in self.LINES[k + 1:] if '"${SRUN[@]}"' in ln]
        self.assertEqual(len(steps), 2, steps)
        self.assertTrue(steps[0].startswith('"${SRUN[@]}" bash -c \'lscpu'), steps[0])          # the node record
        self.assertTrue(steps[1].startswith('"${SRUN[@]}" bash -c "$ALL" _ '), steps[1])         # the lane step
        # no other srun: every srun word outside comments is the SRUN assignment's
        words = [ln for ln in self.CODE if re.search(r"(^|[^A-Za-z_])srun([^A-Za-z_]|$)", ln)]
        self.assertEqual(words, [self.LINES[sets[0]]], words)


# ------------------------------------------------------------------------------------------------- the generator
class Generator(unittest.TestCase):
    def setUp(self):
        self.mk = _load("make_e_witness")

    def test_committed_pins_are_what_the_records_give(self):
        self.assertEqual(self.mk.main(["--check"]), 0)

    def test_one_byte_of_drift_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="ewt-g-") as td:
            p = Path(td) / "pins.json"
            text = (HERE / "pins.json").read_text()
            i = text.index('"reference_sha256": "') + len('"reference_sha256": "')
            p.write_text(text[:i] + ("0" if text[i] != "0" else "1") + text[i + 1:])
            self.mk.PINS = p
            self.assertEqual(self.mk.main(["--check"]), 1)
            p.unlink()
            self.assertEqual(self.mk.main(["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
