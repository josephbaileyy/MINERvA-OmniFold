"""Tests of IBUCOV-F's GPU reproduction package: the layout, the gate, the comparator, and the driver under /bin/bash
against a fake NERSC (ssh, sacct, squeue, sbatch, ssh-keygen; the deploy is a clone of the test repository at M).
usage: OMP_NUM_THREADS=1 python3 -I -B test_ibucovf_gpu.py Layout Gate Compare Driver
"""
import ast
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(HERE))
import ibucovf_gpu as gpu  # noqa: E402

M40 = "199c524a8930237d6c0e1b49460f779a35e9fb2c"
# Amendment 4: the recorded products. The CPU pilot's central_G18 (62468058) and the GPU reproduction's (62555107),
# both committed receipts; their controls are the controls fixture, never an invented one.
REC_CPU = PKG / "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/central_G18.npz"
REC_GPU = PKG / "receipts/connects-20261204/fetch-repro-20261204T002721Z/gpu/central_G18.npz"
REC_CPU_DONE = REC_CPU.with_suffix(".done")
REC_GPU_DONE = REC_GPU.with_suffix(".done")
with np.load(REC_CPU, allow_pickle=False) as _z:
    REC_CONTROLS = json.loads(str(_z["meta"]))["controls"]
SCIENCE_META = {"schema": "ibucov-f-unit/1", "unit": "central_G18", "kind": "central", "tune": "G18", "extra": None,
                "seed": None, "argv": ["--x", "1"], "controls": REC_CONTROLS,
                "miss_map": None, "refinement_random_state": 7, "hflux_pt": [1.0, 2.0], "deploy_head": M40,
                "runner_sha256": "a" * 64}


THR = gpu.residual_thresholds(gpu.CONFIG.read_bytes())


def ctl(path, value):
    """REC_CONTROLS with the leaf at PATH ("C-FILL/max_rel") set to VALUE (a deep copy)."""
    c = json.loads(json.dumps(REC_CONTROLS))
    *head, last = path.split("/")
    d = c
    for k in head:
        d = d[k]
    d[last] = value
    return c


def npz(ks=(1, 2, 3), xsec=None, meta=None, extra=None, **excluded):
    m = dict(SCIENCE_META, job=excluded.get("job", "111"), seconds=excluded.get("seconds", 10.0),
             env=excluded.get("env", {"OMP_NUM_THREADS": "64"}))
    if meta:
        m.update(meta)
    xs = np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0 if xsec is None else xsec
    buf = io.BytesIO()
    arrays = dict(ks=np.array(ks), xsec=xs, meta=json.dumps(m))
    if extra:
        arrays.update(extra)
    np.savez_compressed(buf, **arrays)
    return buf.getvalue()


def done(verdict="PASS"):
    return (json.dumps({"unit": "central_G18", "verdict": verdict}) + "\n").encode()


class Layout(unittest.TestCase):
    def test_gpu_header_and_bound_body(self):
        lanes = [["uni_G18_MaRES_0"], ["lat_G18_Muon_Energy_MINOS_0"]]
        g = gpu.sbatch_gpu("ibucovf_gpu_bulk_1", lanes, "11:00:00", "/c/config.json", M40, "/o")
        b = gpu.jobs.sbatch("ibucovf_gpu_bulk_1", lanes, "11:00:00", "/c/config.json", M40, "/o")
        self.assertIn("#SBATCH -A m3246_g\n", g)
        self.assertIn("#SBATCH -C gpu\n#SBATCH --gpus-per-node=4\n", g)
        self.assertIn("#SBATCH -q regular\n", g)
        self.assertNotIn("#SBATCH -C cpu", g)
        self.assertNotIn("#SBATCH -A m3246\n", g)
        rest_g = [ln for ln in g.splitlines() if not ln.startswith(("#SBATCH -A", "#SBATCH -C", "#SBATCH --gpus"))
                  and ln != "export SLURM_STEP_GRES=none"]
        rest_b = [ln for ln in b.splitlines() if not ln.startswith(("#SBATCH -A", "#SBATCH -C"))]
        self.assertEqual(rest_g, rest_b)            # every other line is the bound job script's
        self.assertEqual(g.count("srun --exclusive -n1 -c 64 --mem=110G"), 2)

    def test_steps_take_no_gres(self):   # amendment 5: every srun step runs with SLURM_STEP_GRES=none
        lanes = [["uni_G18_MaRES_0"], ["lat_G18_Muon_Energy_MINOS_0"]]
        g = gpu.sbatch_gpu("ibucovf_gpu_bulk_1", lanes, "11:00:00", "/c/config.json", M40, "/o")
        lines = g.splitlines()
        self.assertEqual(lines.count("export SLURM_STEP_GRES=none"), 1)
        i = lines.index("export SLURM_STEP_GRES=none")
        self.assertEqual(lines[i - 1], "set -eo pipefail")
        self.assertLess(i, min(k for k, ln in enumerate(lines) if ln.startswith("srun ")))
        r = gpu.repro_sbatch(str(PKG / "config.json"), M40)
        self.assertEqual(r.splitlines().count("export SLURM_STEP_GRES=none"), 1)
        self.assertNotIn("SLURM_STEP_GRES", gpu.jobs.sbatch("ibucovf_x", lanes, "11:00:00", "/c", M40, "/o"))

    def test_lane_limits_and_family(self):
        with self.assertRaises(ValueError):
            gpu.sbatch_gpu("ibucovf_gpu_x", [["a"], ["b"], ["c"]], "01:00:00", "/c", M40, "/o")
        with self.assertRaises(ValueError):
            gpu.sbatch_gpu("ibucovf_gpu_x", [[], []], "01:00:00", "/c", M40, "/o")
        with self.assertRaises(ValueError):
            gpu.sbatch_gpu("ibucovf_pilot", [["a"]], "01:00:00", "/c", M40, "/o")

    def test_a_changed_bound_script_refuses(self):
        real = gpu.jobs.sbatch
        with mock.patch.object(gpu.jobs, "sbatch", lambda *a: real(*a).replace("#SBATCH -C cpu\n", "")):
            with self.assertRaises(ValueError):
                gpu.sbatch_gpu("ibucovf_gpu_x", [["a"]], "01:00:00", "/c", M40, "/o")
        with mock.patch.object(gpu.jobs, "sbatch", lambda *a: real(*a) + "#SBATCH -A m3246\n"):
            with self.assertRaises(ValueError):
                gpu.sbatch_gpu("ibucovf_gpu_x", [["a"]], "01:00:00", "/c", M40, "/o")

    def test_repro_script(self):
        s = gpu.repro_sbatch(str(PKG / "config.json"), M40)
        ns = json.loads((PKG / "config.json").read_text())["namespace"]
        self.assertIn("#SBATCH -J ibucovf_gpurepro\n", s)
        self.assertIn("#SBATCH -t 00:30:00\n", s)
        self.assertIn("set -eo pipefail\nexport IBUCOVF_PYTHON=%s\n" % gpu.decide.PYTHON, s)
        self.assertIn("--unit central_G18 --out %s/out-gpurepro " % ns, s)
        self.assertEqual(s.count("srun "), 1)
        self.assertIn("--config %s/deploy/%s/config.json" % (ns, gpu.decide.HERE_REL), s)
        with self.assertRaises(ValueError):
            gpu.repro_sbatch(str(PKG / "config.json"), "short")

    def test_estimate_script_is_bulk_shaped(self):
        s = gpu.estimate_sbatch(str(PKG / "config.json"), M40)
        self.assertEqual(s.count("srun "), 2)
        self.assertIn("#SBATCH -t 11:00:00\n", s)
        self.assertIn("/out-gpu-estimate", s)

    def test_lanes_allowed_at_256_gb(self):
        gib = 1024 * 1024
        self.assertEqual(gpu.lanes_allowed_gpu({"s0": 100 * gib}), 2)
        self.assertEqual(gpu.lanes_allowed_gpu({"s0": 110 * gib, "s1": 150 * gib}), 1)
        self.assertEqual(gpu.lanes_allowed_gpu({"s0": 10 * gib}), 2)       # never above LANES_GPU

    def test_namespace_must_be_ibucov_f(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "c.json"
            p.write_text(json.dumps({"namespace": "/pscratch/sd/j/josephrb/other"}))
            with self.assertRaises(ValueError):
                gpu.repro_sbatch(str(p), M40)


class Gate(unittest.TestCase):
    def test_gate_matches_the_logged_name(self):   # amendment 5 rev 4 (INVENTED rows, as the elapsed test's)
        log = {"14": (3600, "ibucovf_gpu_x")}
        with self.assertRaisesRegex(ValueError, "in sacct but"):
            gpu.gate_gpu(["14|ibucovf_gpu_y|COMPLETED|100|billing=128"], log, 128, 0)

    def test_gate_refuses_a_bad_elapsed(self):   # amendment 5 rev 3 (INVENTED rows: no recorded elapsed negatives)
        log = {"14": (3600, "ibucovf_gpu_x")}
        self.assertTrue(gpu.gate_gpu(["14|ibucovf_gpu_x|COMPLETED|100|billing=128"], log, 128, 0)["pass"])
        for bad in ("-100", "1.5", "x", ""):
            with self.assertRaises(ValueError, msg=bad):
                gpu.gate_gpu(["14|ibucovf_gpu_x|COMPLETED|%s|billing=128" % bad], log, 128, 0)

    def test_read_log_refuses_duplicates_and_bad_limits(self):   # amendment 5 rev 2
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "log"
            f.write_text("1 900 ibucovf_gpu_smoke\n2 39480 ibucovf_gpu_bulk_1\n")
            self.assertEqual(gpu.read_log(f), {"1": (900, "ibucovf_gpu_smoke"), "2": (39480, "ibucovf_gpu_bulk_1")})
            for bad in ("1 900 ibucovf_a\n1 900 ibucovf_b\n", "1 -900 ibucovf_a\n", "1 0 ibucovf_a\n", "1 9x ibucovf_a\n"):
                f.write_text(bad)
                with self.assertRaises(ValueError, msg=bad):
                    gpu.read_log(f)

    def test_billing_from_the_job_row(self):
        rows = ["5151|ibucovf_gpurepro|COMPLETED|0:0|600|regular|m3246_g|billing=128,cpu=128,gres/gpu=4"]
        self.assertEqual(gpu.per_node_billing(rows, "5151"), 128)
        for bad in ([], rows + rows, ["5151|x|COMPLETED|0:0|600|regular|m3246_g|cpu=128"],
                    ["5151|x|COMPLETED|0:0|600|regular|m3246_g|billing=1,billing=999"],
                    ["5151|x|COMPLETED|0:0|600|regular|m3246_g|billing=128x"],
                    ["5151|x|COMPLETED|0:0|600|regular|m3246_g|billing=0"], ["5152|x|C|0:0|1|r|m|billing=9"]):
            with self.assertRaises(ValueError, msg=bad):
                gpu.per_node_billing(bad, "5151")

    def test_gate_prices_terminal_at_elapsed_and_live_at_limit(self):
        log = {"10": (1800, "ibucovf_gpurepro"), "11": (39600, "ibucovf_gpu_bulk_1"), "9": (1800, "ibucovf_pilot")}
        sacct = ["10|ibucovf_gpurepro|COMPLETED|900|billing=256", "11|ibucovf_gpu_bulk_1|RUNNING|100|billing=128",
                 "9|ibucovf_pilot|COMPLETED|1000|billing=256"]
        g = gpu.gate_gpu(sacct, log, 128, 3600)
        self.assertAlmostEqual(g["used_node_h"], 900 / 3600 * 2 + 39600 / 3600 + 1.0)
        self.assertTrue(g["pass"])
        log["15"] = (7200, "ibucovf_gpu_bulk_2")                  # pending: no allocation, 1 node at its limit
        g = gpu.gate_gpu(sacct + ["15|ibucovf_gpu_bulk_2|PENDING|0|"], log, 128, 3600)
        self.assertAlmostEqual(g["used_node_h"], 900 / 3600 * 2 + 39600 / 3600 + 2.0 + 1.0)

    def test_gate_counts_logged_jobs_missing_from_sacct_and_the_cap(self):
        log = {"12": (36000, "ibucovf_gpu_bulk_2")}
        self.assertAlmostEqual(gpu.gate_gpu([], log, 128, 0)["used_node_h"], 10.0)
        big = {str(i): (36000, "ibucovf_gpu_bulk_%d" % i) for i in range(10)}
        self.assertTrue(gpu.gate_gpu([], big, 128, 0)["pass"])                      # exactly 100
        self.assertFalse(gpu.gate_gpu([], big, 128, 1)["pass"])

    def test_gate_refusals(self):
        with self.assertRaises(ValueError):
            gpu.gate_gpu(["13|ibucovf_gpu_x|RUNNING|1|billing=128"], {}, 128, 0)    # unlogged GPU job
        with self.assertRaises(ValueError):
            gpu.gate_gpu([], {}, 0, 0)
        with self.assertRaises(ValueError):
            gpu.gate_gpu(["13|ibucovf_gpu_x"], {"13": (1, "ibucovf_gpu_x")}, 128, 0)
        with self.assertRaises(ValueError):
            gpu.gate_gpu([], {}, 128, -1)
        row = "14|ibucovf_gpu_x|COMPLETED|100|billing=128"
        with self.assertRaises(ValueError):
            gpu.gate_gpu([row, row], {"14": (3600, "ibucovf_gpu_x")}, 128, 0)
        for tres in ("billing=1,billing=999", "billing=0", "billing=128x", "cpu=1,billing="):
            with self.assertRaises(ValueError, msg=tres):
                gpu.gate_gpu(["14|ibucovf_gpu_x|COMPLETED|100|" + tres], {"14": (3600, "ibucovf_gpu_x")}, 128, 0)


class Compare(unittest.TestCase):
    def test_xsec_columns_are_the_2d_cells(self):   # rev 3.1: (len(ks), 1) arrays no longer reproduce
        sys.path.insert(0, str(PKG))
        import ibucov_f_core as core
        self.assertEqual(gpu.XSEC_COLS, core.NX * core.NY)
        for cols in (1, 223, 225):
            x = np.ones((3, cols))
            r = gpu.compare(npz(xsec=x), npz(xsec=x.copy()), done(), done())
            self.assertFalse(r["reproduces"])
            self.assertIn("xsec has %d columns, not 224" % cols, r["diffs"])

    def test_a_malformed_npz_refuses_at_the_cli(self):   # rev 3.1: BadZipFile/EOFError no longer escape main
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            good = npz()
            (t / "a.npz").write_bytes(good)
            (t / "d").write_bytes(done())
            for name, b in (("junk.npz", b"not a zip at all"), ("cut.npz", good[: len(good) // 2]),
                            ("zip.npz", b"PK\x03\x04" + b"\x00" * 40)):
                (t / name).write_bytes(b)
                r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ibucovf_gpu.py"), "compare", str(t / "a.npz"),
                                    str(t / name), str(t / "d"), str(t / "d")], capture_output=True)
                self.assertEqual(r.returncode, 7, (name, r.stdout, r.stderr))
                self.assertIn(b"REFUSED", r.stdout)
                self.assertNotIn(b"Traceback", r.stdout + r.stderr)

    def test_identical_science_with_different_job_fields(self):
        r = gpu.compare(npz(), npz(job="222", seconds=11.5, env={"OMP_NUM_THREADS": "64", "HOST": "nid0"}),
                        done(), done())
        self.assertTrue(r["reproduces"], r["diffs"])
        self.assertEqual(r["excluded"]["job"], {"cpu": "111", "gpu": "222"})

    def test_one_bit_of_xsec_is_rounding(self):   # amendment 4: bit identity is no longer required
        x = np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0
        y = x.copy()
        y.view(np.uint64)[1, 2] ^= np.uint64(1)
        r = gpu.compare(npz(xsec=x), npz(xsec=y), done(), done())
        self.assertTrue(r["reproduces"], r["diffs"])
        self.assertGreater(r["xsec"]["max_rel"], 0.0)

    def test_xsec_tolerance_edge(self):
        x = np.arange(1, 673, dtype=np.float64).reshape(3, 224) / 7.0
        for f, ok in ((1 + 0.9e-10, True), (1 + 1.1e-10, False), (1 - 1.1e-10, False), (1 + 1e-6, False)):
            y = x.copy()
            y[1, 2] *= f
            r = gpu.compare(npz(xsec=x), npz(xsec=y), done(), done())
            self.assertEqual(r["reproduces"], ok, (f, r["diffs"]))
            if not ok:
                self.assertIn("xsec: 1 elements beyond relative 1e-10", r["diffs"])
        y = x.copy()
        y[0, 0], x0 = 0.0, x.copy()
        x0[0, 0] = 0.0
        self.assertTrue(gpu.compare(npz(xsec=x0), npz(xsec=y), done(), done())["reproduces"])   # both 0: equal
        y[0, 0] = 1e-300
        self.assertFalse(gpu.compare(npz(xsec=x0), npz(xsec=y), done(), done())["reproduces"])  # 0 vs not 0

    def test_the_recorded_products_reproduce(self):   # amendment 4's positive case: 62468058 vs 62555107
        r = gpu.compare(REC_CPU.read_bytes(), REC_GPU.read_bytes(), REC_CPU_DONE.read_bytes(),
                        REC_GPU_DONE.read_bytes())
        self.assertTrue(r["reproduces"], r["diffs"])
        self.assertEqual(r["xsec"]["n_over_rtol"], 0)
        self.assertGreater(r["xsec"]["max_rel"], 0.0)                      # not bit identical
        self.assertNotEqual(r["excluded"]["deploy_head"]["cpu"], r["excluded"]["deploy_head"]["gpu"])

    def _flip(self, rec, k, value):
        """The recorded product REC with controls[k]["pass"] set to VALUE (npz bytes)."""
        with np.load(rec, allow_pickle=False) as z:
            ks, xs, meta = z["ks"], z["xsec"], json.loads(str(z["meta"]))
        meta["controls"][k]["pass"] = value
        buf = io.BytesIO()
        np.savez_compressed(buf, ks=ks, xsec=xs, meta=json.dumps(meta))
        return buf.getvalue()

    def test_the_recorded_products_with_a_flipped_pass_flag(self):   # the director's mutant, on each side
        self.assertEqual(sorted(REC_CONTROLS), sorted(gpu.CENTRAL_CONTROLS))
        cpu, gpu_b, dc, dg = REC_CPU.read_bytes(), REC_GPU.read_bytes(), REC_CPU_DONE.read_bytes(), REC_GPU_DONE.read_bytes()
        for k in gpu.CENTRAL_CONTROLS:
            r = gpu.compare(cpu, self._flip(REC_GPU, k, False), dc, dg)
            self.assertFalse(r["reproduces"], k)
            self.assertEqual(r["diffs"], ["controls %s: the gpu pass verdict is False, not true" % k])
            r = gpu.compare(self._flip(REC_CPU, k, False), gpu_b, dc, dg)
            self.assertFalse(r["reproduces"], k)
            self.assertEqual(r["diffs"], ["controls %s: the cpu pass verdict is False, not true" % k])

    def test_identical_non_boolean_pass_values_refuse(self):   # codex B1 / grok M1
        for k in gpu.CENTRAL_CONTROLS:
            for val in (0, 1, 1.0, None, "true", "FAIL"):
                c = ctl("%s/pass" % k, val)
                self.assertEqual(gpu.controls_diffs(c, c, THR),
                                 ["controls %s: the cpu pass verdict is %r, not true" % (k, val),
                                  "controls %s: the gpu pass verdict is %r, not true" % (k, val)], (k, val))

    def test_central_controls_are_the_units(self):   # the bound unit's declared central set, parsed (no import)
        tree = ast.parse((PKG / "ibucov_f_unit.py").read_text())
        decl = [n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CONTROLS"]
        self.assertEqual(len(decl), 1)
        self.assertEqual(set(ast.literal_eval(decl[0].value)["central"]), set(gpu.CENTRAL_CONTROLS))

    def test_controls_structure(self):
        base = REC_CONTROLS
        self.assertEqual(gpu.controls_diffs(base, base, THR), [])
        central = list(gpu.CENTRAL_CONTROLS)
        c = json.loads(json.dumps(base))
        del c["C-DATA"]                                           # a central control missing on both sides
        self.assertEqual(gpu.controls_diffs(c, c, THR),
                         ["controls %s / %s are not the central set %s" % (sorted(c), sorted(c), central)])
        c = json.loads(json.dumps(base))
        c["C-MAP"] = {"pass": True}                               # an extra control on both sides
        self.assertEqual(gpu.controls_diffs(c, c, THR),
                         ["controls %s / %s are not the central set %s" % (sorted(c), sorted(c), central)])
        c = json.loads(json.dumps(base))
        c["C-FILL/max_rel"] = 0                                   # codex: a top-level alias of a residual
        self.assertIn("are not the central set", gpu.controls_diffs(c, c, THR)[0])
        for val in (True, 1, "x", [True], None):                  # a control as a scalar or a list
            c = json.loads(json.dumps(base))
            c["C-G2R"] = val
            self.assertEqual(gpu.controls_diffs(base, c, THR), ["controls C-G2R: the gpu control is not an object"], val)
            self.assertEqual(gpu.controls_diffs(c, base, THR), ["controls C-G2R: the cpu control is not an object"], val)
        for bad in ({}, [], None, "x"):
            self.assertEqual(gpu.controls_diffs(bad, base, THR)[0][:9], "controls ", bad)

    def test_controls_keys_cannot_alias(self):   # codex B2: "/" or "[" in a key would alias a flattened path
        c = json.loads(json.dumps(REC_CONTROLS))
        c["C-CELLS"]["finite"]["10"] = False
        c["C-CELLS"]["finite/10"] = True
        self.assertEqual(gpu.controls_diffs(c, c, THR),
                         ["controls: controls key 'finite/10' under '/C-CELLS' is outside [A-Za-z0-9_.-]"])
        a = json.loads(json.dumps(REC_CONTROLS))
        b = json.loads(json.dumps(REC_CONTROLS))
        a["C-SIM"]["v"] = [1]
        b["C-SIM"]["v[0]"] = 1
        self.assertEqual(gpu.controls_diffs(a, b, THR),
                         ["controls: controls key 'v[0]' under '/C-SIM' is outside [A-Za-z0-9_.-]"])
        c = json.loads(json.dumps(REC_CONTROLS))
        c["C-FILL"]["max_rel/pass"] = True
        self.assertEqual(gpu.controls_diffs(c, c, THR),
                         ["controls: controls key 'max_rel/pass' under '/C-FILL' is outside [A-Za-z0-9_.-]"])

    def test_central_leaves_are_pinned_to_both_recorded_products(self):
        for rec in (REC_CPU, REC_GPU):
            with np.load(rec, allow_pickle=False) as z:
                c = json.loads(str(z["meta"]))["controls"]
            lv = dict(gpu._leaves(c))
            self.assertEqual(set(lv), set(gpu.CENTRAL_LEAVES), rec)
            for path, kind in gpu.CENTRAL_LEAVES.items():
                want = {"bool": (bool,), "str": (str,), "number": (int, float), "int": (int,)}[kind]
                self.assertIsInstance(lv[path], want, (rec, path))
                if kind in ("number", "int"):
                    self.assertNotIsInstance(lv[path], bool, (rec, path))
                self.assertTrue(gpu.KIND_OK[kind](lv[path]), (rec, path))
        self.assertEqual(len(gpu.CENTRAL_LEAVES), 15)
        self.assertEqual({p for p, k in gpu.CENTRAL_LEAVES.items() if k == "number"}, set(gpu.RESIDUALS))

    def test_central_leaf_violations(self):   # round 2: matching omissions or retyped leaves on both sides
        base = REC_CONTROLS
        c = json.loads(json.dumps(base))
        del c["C-SIM"]["cells_covered"]
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls: the %s leaves are not the central leaves (missing ['/C-SIM/cells_covered'], extra [])" % side
            for side in ("cpu", "gpu")])
        c = ctl("C-CELLS/finite", {})
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls: the %s leaves are not the central leaves (missing ['/C-CELLS/finite/10', '/C-CELLS/finite/5'], "
            "extra ['/C-CELLS/finite'])" % side for side in ("cpu", "gpu")])
        # rev 3.1 (codex round 3): an extra EMPTY object, on one side or both, is a leaf the pin refuses
        for one in (True, False):
            g = ctl("C-SIM/unexpected", {})
            r = gpu.controls_diffs(REC_CONTROLS if one else g, g, THR)
            self.assertIn("controls: the gpu leaves are not the central leaves (missing [], extra ['/C-SIM/unexpected'])", r)
            self.assertEqual(len(r), 1 if one else 2)
        g = json.loads(json.dumps(REC_CONTROLS))
        g["C-G2R"]["more"] = {}
        self.assertIn("controls: the gpu leaves are not the central leaves (missing [], extra ['/C-G2R/more'])",
                      gpu.controls_diffs(REC_CONTROLS, g, THR))
        c = ctl("C-DATA/argv_equal", 0)
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls /C-DATA/argv_equal: the %s value 0 is not a boolean" % side for side in ("cpu", "gpu")])
        c = ctl("C-SIM/inner", {"pass": True})                  # a nested pass
        self.assertEqual(gpu.controls_diffs(base, c, THR), [
            "controls: the gpu leaves are not the central leaves (missing [], extra ['/C-SIM/inner/pass'])"])
        c = ctl("C-SIM/extra_leaf", 1)
        self.assertEqual(gpu.controls_diffs(c, base, THR), [
            "controls: the cpu leaves are not the central leaves (missing [], extra ['/C-SIM/extra_leaf'])"])
        c = ctl("C-SIM/cells_covered", [3])                     # a list is a leaf, of the wrong kind
        self.assertEqual(gpu.controls_diffs(base, c, THR), [
            "controls /C-SIM/cells_covered: the gpu value <a list of 1 items> is not an integer"])
        c = ctl("C-DATA/expected", 5)
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls /C-DATA/expected: the %s value 5 is not a string" % side for side in ("cpu", "gpu")])
        c = ctl("C-ROO/max_rel", "x")
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls /C-ROO/max_rel: the %s value 'x' is not a number" % side for side in ("cpu", "gpu")])
        c = ctl("C-SIM/cells_covered", float(base["C-SIM"]["cells_covered"]))
        self.assertEqual(gpu.controls_diffs(c, c, THR), [
            "controls /C-SIM/cells_covered: the %s value %r is not an integer" % (side, float(base["C-SIM"]["cells_covered"]))
            for side in ("cpu", "gpu")])

    def test_controls_rule(self):
        self.assertEqual(THR, {"/C-FILL/max_rel": 1e-9, "/C-ROO/max_rel": 1e-9, "/C-SIM/max_rel": 1e-9})
        base = REC_CONTROLS
        # (ii) a residual: any number 0 <= value <= its own threshold on both sides passes, however far apart
        for p in ("C-FILL/max_rel", "C-ROO/max_rel", "C-SIM/max_rel"):
            self.assertEqual(gpu.controls_diffs(ctl(p, 0.0), ctl(p, 0.9e-9), THR), [], p)
            self.assertEqual(gpu.controls_diffs(base, ctl(p, 1e-9), THR), [], p)          # exactly at the threshold
            self.assertEqual(gpu.controls_diffs(ctl(p, 1e-9), base, THR), [], p)
            for bad in (1.1e-9, float("inf"), float("-inf"), float("nan"), -1e-12, 10 ** 400):
                self.assertEqual(gpu.controls_diffs(base, ctl(p, bad), THR),
                                 ["controls /%s: the gpu residual %s is not under its threshold 1e-09" % (p, gpu._show(bad))],
                                 (p, bad))
                self.assertEqual(gpu.controls_diffs(ctl(p, bad), base, THR),
                                 ["controls /%s: the cpu residual %s is not under its threshold 1e-09" % (p, gpu._show(bad))],
                                 (p, bad))
            for bad in ("1e-12", None, True, False):             # not a number: the leaf-kind pin refuses
                self.assertEqual(gpu.controls_diffs(base, ctl(p, bad), THR),
                                 ["controls /%s: the gpu value %.40r is not a number" % (p, bad)], (p, bad))
                self.assertEqual(gpu.controls_diffs(ctl(p, bad), base, THR),
                                 ["controls /%s: the cpu value %.40r is not a number" % (p, bad)], (p, bad))
        # (i) every boolean leaf true on both sides
        for p in ("C-DATA/argv_equal", "C-CELLS/finite/10", "C-CELLS/finite/5"):
            self.assertEqual(gpu.controls_diffs(base, ctl(p, False), THR), ["controls /%s: True / False, both must be true" % p])
            self.assertEqual(gpu.controls_diffs(ctl(p, False), base, THR), ["controls /%s: False / True, both must be true" % p])
            self.assertEqual(gpu.controls_diffs(ctl(p, False), ctl(p, False), THR),
                             ["controls /%s: False / False, both must be true" % p])     # equal but false: refused
            self.assertEqual(gpu.controls_diffs(base, ctl(p, 1), THR), ["controls /%s: the gpu value 1 is not a boolean" % p])
        # (iii) the integer cells_covered: exact, in both orders
        p = "C-SIM/cells_covered"
        n = base["C-SIM"]["cells_covered"]
        for a, b in ((n, n + 1), (n + 1, n)):
            self.assertEqual(gpu.controls_diffs(ctl(p, a), ctl(p, b), THR), ["controls /%s: %r / %r do not agree" % (p, a, b)])
        big = 10 ** 400
        self.assertEqual(gpu.controls_diffs(ctl(p, big), ctl(p, big), THR), [])          # equal big integers agree
        self.assertEqual(gpu.controls_diffs(ctl(p, big), ctl(p, big + 1), THR),
                         ["controls /%s: <an integer of 1329 bits> / <an integer of 1329 bits> do not agree" % p])
        self.assertEqual(gpu.controls_diffs(base, ctl("C-DATA/dataFileSha256", "0" * 64), THR),
                         ["controls /C-DATA/dataFileSha256 differs"])

    def test_numbers_agree(self):   # the non-residual numeric rule (round 2: integers exact; 2**53 guard)
        n = 1234
        for a, b in ((n, n * (1 + 5e-11)), (n * (1 + 5e-11), n), (1.0, 1.0 + 5e-11), (10 ** 400, 10 ** 400)):
            self.assertTrue(gpu.numbers_agree(a, b), (a, b))
        for a, b in ((n, n * (1 + 2e-10)), (n * (1 + 2e-10), n), (10 ** 16, 10 ** 16 + 1000001), (n, n + 1),
                     (2 ** 60, float(2 ** 60)), (float(2 ** 60), 2 ** 60), (10 ** 400, 1.0), (1.0, 10 ** 400),
                     (n, float("nan")), (float("nan"), n), (n, float("inf")), (float("inf"), n),
                     (float("nan"), float("nan")), (float("inf"), float("inf"))):
            self.assertFalse(gpu.numbers_agree(a, b), (a, b))
        self.assertTrue(gpu.numbers_agree(2 ** 53, float(2 ** 53)))                         # at the guard: exact
        self.assertFalse(gpu.numbers_agree(2 ** 53 + 1, float(2 ** 53)))                    # just above it

    def test_distinct_thresholds_per_residual(self):
        c = json.loads(gpu.CONFIG.read_text())
        c["c2"].update(c_fill_rtol=1e-9, c_roo_rtol=1e-8, c_sim_rtol=1e-7)
        thr = gpu.residual_thresholds(json.dumps(c).encode())
        self.assertEqual(thr, {"/C-FILL/max_rel": 1e-9, "/C-ROO/max_rel": 1e-8, "/C-SIM/max_rel": 1e-7})
        base = REC_CONTROLS
        self.assertEqual(gpu.controls_diffs(base, ctl("C-ROO/max_rel", 5e-9), thr), [])
        self.assertEqual(gpu.controls_diffs(base, ctl("C-FILL/max_rel", 5e-9), thr),
                         ["controls /C-FILL/max_rel: the gpu residual 5e-09 is not under its threshold 1e-09"])
        self.assertEqual(gpu.controls_diffs(base, ctl("C-SIM/max_rel", 5e-8), thr), [])
        self.assertEqual(gpu.controls_diffs(base, ctl("C-ROO/max_rel", 5e-8), thr),
                         ["controls /C-ROO/max_rel: the gpu residual 5e-08 is not under its threshold 1e-08"])
        self.assertEqual(gpu.controls_diffs(base, ctl("C-SIM/max_rel", 5e-7), thr),
                         ["controls /C-SIM/max_rel: the gpu residual 5e-07 is not under its threshold 1e-07"])

    def test_boundaries_are_inclusive(self):
        with mock.patch.object(gpu, "NONRESIDUAL_RTOL", 0.5):
            self.assertTrue(gpu.numbers_agree(1.0, 2.0))                                  # exactly 0.5
            self.assertTrue(gpu.numbers_agree(2.0, 1.0))
            self.assertFalse(gpu.numbers_agree(1.0, 2.5))
        x = np.ones((3, 224))
        y = x.copy()
        y[1, 1] = 2.0
        with mock.patch.object(gpu, "XSEC_RTOL", 0.5):
            r = gpu.compare(npz(xsec=x), npz(xsec=y), done(), done())
            self.assertTrue(r["reproduces"], r["diffs"])                                     # exactly 0.5
            self.assertEqual(r["xsec"], {"max_rel": 0.5, "n_over_rtol": 0, "rtol": 0.5})
            y[1, 1] = 2.5
            r = gpu.compare(npz(xsec=x), npz(xsec=y), done(), done())
            self.assertEqual(r["diffs"], ["xsec: 1 elements beyond relative 0.5"])

    def test_malformed_meta(self):
        buf = io.BytesIO()
        np.savez_compressed(buf, ks=np.array((1, 2, 3)), xsec=np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0,
                            meta=json.dumps([1, 2]))
        with self.assertRaisesRegex(ValueError, "an npz meta is not a JSON object"):
            gpu.compare(npz(), buf.getvalue(), done(), done())

    def test_malformed_done_and_config(self):
        r = gpu.compare(npz(), npz(), b"[]\n", done())
        self.assertEqual(r["diffs"], ["cpu .done is not an object"])
        r = gpu.compare(npz(), npz(), done(), b"null\n")
        self.assertEqual(r["diffs"], ["gpu .done is not an object"])
        for cfg in ({"c2": None}, {"c2": []}, [], {"x": 1}):
            with self.assertRaises(ValueError, msg=cfg):
                gpu.residual_thresholds(json.dumps(cfg).encode())
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "a.npz").write_bytes(npz())
            (t / "d").write_bytes(done())
            (t / "bad.done").write_bytes(b"[]\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = gpu.main(["compare", str(t / "a.npz"), str(t / "a.npz"), str(t / "bad.done"), str(t / "d")])
            self.assertEqual(rc, 7)
            self.assertIn("cpu .done is not an object", out.getvalue())
            self.assertNotIn("Traceback", out.getvalue())
            (t / "config.json").write_text(json.dumps({"c2": None}))
            out = io.StringIO()
            with mock.patch.object(gpu, "CONFIG", t / "config.json"), contextlib.redirect_stdout(out):
                rc = gpu.main(["compare", str(t / "a.npz"), str(t / "a.npz"), str(t / "d"), str(t / "d")])
            self.assertEqual(rc, 7)
            self.assertTrue(out.getvalue().startswith("REFUSED: ValueError: the config's c2 is not an object"),
                            out.getvalue())

    def test_residual_thresholds_refuse_a_bad_config(self):
        good = json.loads(gpu.CONFIG.read_text())
        for k in ("c_fill_rtol", "c_roo_rtol", "c_sim_rtol"):
            for bad in (0, -1e-9, 1, "1e-9", True, None):
                c = json.loads(json.dumps(good))
                c["c2"][k] = bad
                with self.assertRaises(ValueError, msg=(k, bad)):
                    gpu.residual_thresholds(json.dumps(c).encode())
            c = json.loads(json.dumps(good))
            del c["c2"][k]
            with self.assertRaises(ValueError):
                gpu.residual_thresholds(json.dumps(c).encode())

    def test_compare_reads_the_bound_config(self):
        c = json.loads(gpu.CONFIG.read_text())
        c["c2"]["c_roo_rtol"] = 1e-30
        rec = (REC_CPU.read_bytes(), REC_GPU.read_bytes(), REC_CPU_DONE.read_bytes(), REC_GPU_DONE.read_bytes())
        self.assertTrue(gpu.compare(*rec)["reproduces"])
        self.assertFalse(gpu.compare(*rec, config_bytes=json.dumps(c).encode())["reproduces"])

    def test_dtype_shape_and_ks(self):
        x = np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0
        cases = ((npz(xsec=x.astype(np.float32)), "xsec dtype float64/float32, not float64 on both sides"),
                 (npz(xsec=x.reshape(224, 3)), "xsec shape (3, 224)/(224, 3) differs"),
                 (npz(ks=(1, 2, 4)), "ks differs (dtype int64/int64, shape (3,)/(3,))"))
        for b, msg in cases:
            r = gpu.compare(npz(xsec=x), b, done(), done())
            self.assertIn(msg, r["diffs"])

    def test_xsec_must_be_float64(self):   # codex B3: no other float dtype, even the same on both sides
        x = np.arange(1, 673, dtype=np.float64).reshape(3, 224) / 4.0      # exactly representable in float32
        for dt in (np.float32, np.longdouble, np.float16):
            if np.dtype(dt) == np.float64:
                continue
            y = x.astype(dt)
            r = gpu.compare(npz(xsec=y), npz(xsec=y.copy()), done(), done())
            self.assertEqual(r["diffs"], ["xsec dtype %s/%s, not float64 on both sides" % (y.dtype, y.dtype)], dt)
        r = gpu.compare(npz(xsec=x.astype(np.float32)), npz(xsec=x), done(), done())   # equal values, other dtype
        self.assertEqual(r["diffs"], ["xsec dtype float32/float64, not float64 on both sides"])

    def test_xsec_shape_rules(self):   # no empty or mis-shaped products
        r = gpu.compare(npz(ks=(), xsec=np.zeros((0, 4))), npz(ks=(), xsec=np.zeros((0, 4))), done(), done())
        self.assertIn("ks is empty", r["diffs"])
        r = gpu.compare(npz(xsec=np.zeros((3, 0))), npz(xsec=np.zeros((3, 0))), done(), done())
        self.assertEqual(r["diffs"], ["xsec is empty"])
        r = gpu.compare(npz(xsec=np.ones(3)), npz(xsec=np.ones(3)), done(), done())
        self.assertEqual(r["diffs"], ["xsec has 1 dimensions, not 2"])
        r = gpu.compare(npz(xsec=np.ones((2, 4))), npz(xsec=np.ones((2, 4))), done(), done())
        self.assertEqual(r["diffs"], ["xsec has 2 rows, not ks.shape[0] = 3"])

    def test_ks_rules(self):   # round 2: ks is 1-D, non-empty, and xsec has ks.shape[0] rows
        k4, k22 = np.array([1, 2, 3, 4]), np.array([[1, 2], [3, 4]])
        self.assertEqual(k4.tobytes(), k22.tobytes())
        x4, x2 = np.ones((4, 4)), np.ones((2, 4))
        r = gpu.compare(npz(ks=k4, xsec=x4), npz(ks=k22, xsec=x4), done(), done())
        self.assertIn("ks differs (dtype int64/int64, shape (4,)/(2, 2))", r["diffs"])
        self.assertIn("ks has 1/2 dimensions, not 1", r["diffs"])
        r = gpu.compare(npz(ks=k22, xsec=x2), npz(ks=k22, xsec=x2), done(), done())
        self.assertEqual(r["diffs"], ["ks has 2/2 dimensions, not 1", "xsec has 2 rows, not ks.shape[0] = None"])
        k0 = np.array(5)
        r = gpu.compare(npz(ks=k0, xsec=np.ones((1, 4))), npz(ks=k0, xsec=np.ones((1, 4))), done(), done())
        self.assertEqual(r["diffs"], ["ks has 0/0 dimensions, not 1", "xsec has 1 rows, not ks.shape[0] = None"])
        r = gpu.compare(npz(ks=(1, 2), xsec=np.ones((3, 4))), npz(ks=(1, 2), xsec=np.ones((3, 4))), done(), done())
        self.assertEqual(r["diffs"], ["xsec has 3 rows, not ks.shape[0] = 2"])

    def test_duplicate_json_keys_refuse_at_the_cli(self):   # round 2: the default decoder keeps the last duplicate
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            good = npz()
            (t / "a.npz").write_bytes(good)
            (t / "d").write_bytes(done())
            m = json.dumps(dict(SCIENCE_META, job="1", seconds=1.0, env={}))
            buf = io.BytesIO()
            np.savez_compressed(buf, ks=np.array((1, 2, 3)), xsec=np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0,
                                meta=m[:-1] + ', "schema": "x"}')
            (t / "dup.npz").write_bytes(buf.getvalue())
            (t / "dup.done").write_bytes(b'{"unit": "central_G18", "verdict": "FAIL", "verdict": "PASS"}\n')
            cfg = gpu.CONFIG.read_text()
            assert cfg.count('"c_roo_rtol": 1e-09,') == 1
            (t / "config.json").write_text(cfg.replace('"c_roo_rtol": 1e-09,', '"c_roo_rtol": 1e-09, "c_roo_rtol": 1,'))
            for args, cfg_path, key in (((t / "a.npz", t / "dup.npz", t / "d", t / "d"), None, "schema"),
                                        ((t / "a.npz", t / "a.npz", t / "d", t / "dup.done"), None, "verdict"),
                                        ((t / "a.npz", t / "a.npz", t / "d", t / "d"), t / "config.json", "c_roo_rtol")):
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(gpu, "CONFIG", cfg_path or gpu.CONFIG), contextlib.redirect_stdout(out), \
                        contextlib.redirect_stderr(err):
                    rc = gpu.main(["compare", *map(str, args)])
                self.assertEqual(rc, 7, key)
                self.assertEqual(out.getvalue(), "REFUSED: ValueError: duplicate JSON key %r\n" % key)
                self.assertEqual(err.getvalue(), "")

    def test_deep_json_refuses_at_the_cli(self):   # round 2: RecursionError is caught, rc 7
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "a.npz").write_bytes(npz())
            (t / "d").write_bytes(done())
            (t / "deep.done").write_bytes(b"[" * 200000 + b"]" * 200000)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = gpu.main(["compare", str(t / "a.npz"), str(t / "a.npz"), str(t / "d"), str(t / "deep.done")])
            self.assertEqual(rc, 7)
            self.assertTrue(out.getvalue().startswith("REFUSED: RecursionError"), out.getvalue()[:200])

    def test_dtype_with_equal_bytes(self):
        x = np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0
        self.assertFalse(gpu.compare(npz(xsec=x), npz(xsec=x.view(np.int64)), done(), done())["reproduces"])
        ks = np.array([1, 2, 3], dtype=np.int64)
        self.assertFalse(gpu.compare(npz(ks=ks), npz(ks=ks.view(np.uint64)), done(), done())["reproduces"])

    def test_science_meta_fields(self):
        for k, v in (("controls", ctl("C-DATA/dataFileSha256", "0" * 64)), ("argv", ["--x", "2"]),
                     ("hflux_pt", [1.0, 2.0000000001]), ("refinement_random_state", 8), ("unit", "central_AR23")):
            self.assertFalse(gpu.compare(npz(), npz(meta={k: v}), done(), done())["reproduces"], k)

    def test_meta_keys_must_be_exact(self):
        self.assertFalse(gpu.compare(npz(), npz(meta={"new": 1}), done(), done())["reproduces"])
        m = dict(SCIENCE_META, job="1", seconds=1.0, env={})
        del m["deploy_head"]
        buf = io.BytesIO()
        np.savez_compressed(buf, ks=np.array((1, 2, 3)), xsec=np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0,
                            meta=json.dumps(m))
        self.assertFalse(gpu.compare(npz(), buf.getvalue(), done(), done())["reproduces"])

    def test_every_science_field_is_compared(self):
        self.assertEqual(set(gpu.SCIENCE) | {"deploy_head"}, set(SCIENCE_META))
        self.assertEqual(gpu.EXCLUDED, ("job", "seconds", "env", "deploy_head"))
        for k in gpu.SCIENCE:
            r = gpu.compare(npz(), npz(meta={k: "changed-" + k}), done(), done())
            self.assertFalse(r["reproduces"], k)
            self.assertIn("controls are not objects" if k == "controls" else "meta %s differs" % k,
                          r["diffs"], k)

    def test_deploy_head_is_excluded_and_recorded(self):   # amendment 4: the CPU pilot ran at M-prime, the GPU at M3
        r = gpu.compare(npz(), npz(meta={"deploy_head": "f" * 40}), done(), done())
        self.assertTrue(r["reproduces"], r["diffs"])
        self.assertEqual(r["excluded"]["deploy_head"], {"cpu": M40, "gpu": "f" * 40})

    def test_a_non_finite_xsec_fails_closed(self):   # amendment 4: even when both sides hold the same NaN or inf
        x = np.arange(672, dtype=np.float64).reshape(3, 224) / 7.0
        for bad in (np.nan, np.inf, -np.inf):
            y = x.copy()
            y[2, 3] = bad
            for a, b in ((x, y), (y, x), (y, y.copy())):
                r = gpu.compare(npz(xsec=a), npz(xsec=b), done(), done())
                self.assertFalse(r["reproduces"], bad)
                self.assertIn("xsec has a non-finite element", r["diffs"])
        xi = np.arange(672, dtype=np.int64).reshape(3, 224)
        self.assertFalse(gpu.compare(npz(xsec=xi), npz(xsec=xi.copy()), done(), done())["reproduces"])   # not float

    def test_done_units(self):
        other = (json.dumps({"unit": "central_AR23", "verdict": "PASS"}) + "\n").encode()
        self.assertFalse(gpu.compare(npz(), npz(), done(), other)["reproduces"])
        self.assertFalse(gpu.compare(npz(), npz(), other, done())["reproduces"])

    def test_done_verdicts(self):
        self.assertFalse(gpu.compare(npz(), npz(), done(), done("FAIL"))["reproduces"])
        self.assertFalse(gpu.compare(npz(), npz(), done("FAIL"), done())["reproduces"])

    def test_the_unit_must_be_central_g18(self):
        a = npz(meta={"unit": "rep_G18_s42_1"})
        self.assertFalse(gpu.compare(a, a, done(), done())["reproduces"])

    def test_npz_shape_refusals(self):
        with self.assertRaises(ValueError):
            gpu.compare(npz(extra={"more": np.zeros(1)}), npz(), done(), done())
        buf = io.BytesIO()
        np.savez(buf, ks=np.array([1]), xsec=np.array([object()], dtype=object), meta="{}")
        with self.assertRaises(ValueError):
            gpu.compare(buf.getvalue(), npz(), done(), done())

    def test_cli(self):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "a.npz").write_bytes(npz())
            (t / "b.npz").write_bytes(npz(job="9"))
            (t / "d").write_bytes(done())
            self.assertEqual(gpu.main(["compare", str(t / "a.npz"), str(t / "b.npz"), str(t / "d"), str(t / "d")]), 0)
            (t / "c.npz").write_bytes(npz(meta={"seed": 3}))
            self.assertEqual(gpu.main(["compare", str(t / "a.npz"), str(t / "c.npz"), str(t / "d"), str(t / "d")]), 7)
            (t / "e.npz").write_bytes(npz(extra={"x": np.zeros(1)}))
            self.assertEqual(gpu.main(["compare", str(t / "a.npz"), str(t / "e.npz"), str(t / "d"), str(t / "d")]), 7)
            self.assertEqual(gpu.main(["nope"]), 2)


REPO = PKG.parents[6] if len(PKG.parents) > 6 and (PKG.parents[6] / "nd-unfolding").is_dir() else None
HERE_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128"

FAKE_SSH = r"""#!/bin/bash
while [ $# -gt 1 ]; do shift; done; cmd=$1
echo "$cmd" >> "$FAKE/ssh.log"
if [ -n "${FAKE_STALL:-}" ]; then case "$cmd" in *"$FAKE_STALL"*) [ -z "${FAKE_STALL_HARD:-}" ] || trap '' TERM; sleep 30; exit 0 ;; esac; fi
[ -n "${FAKE_SSH_FAIL:-}" ] && case "$cmd" in *"$FAKE_SSH_FAIL"*) exit 255 ;; esac
cmd=${cmd//\/pscratch\/sd\/j\/josephrb/$FAKE/pscratch}
pp="PATH=/usr/bin:/bin"; cmd=${cmd//"$pp"/PATH=$FAKE/bin:/usr/bin:/bin}
keep=" FAKE=$FAKE"
for v in FAKE_REPRO FAKE_STATE FAKE_TESTONLY_FAIL FAKE_PARSABLE; do eval "x=\${$v-}"; [ -n "$x" ] && keep="$keep $v=$(printf %q "$x")"; done
hh="HOME=/tmp "; cmd=${cmd//"$hh"/HOME=/tmp$keep }
py="/usr/bin/python3 -I -B -"; cmd=${cmd//"$py"/python3 -I -B -}
# the bound remote helper, read from stdin, is pointed at the fake tree (and at macOS, which has no O_NOATIME)
case "$cmd" in
  *" - fetch "*)
    e=$(mktemp)
    sed -e "s#/pscratch/sd/j/josephrb#$FAKE/pscratch#g" -e 's#getattr(os, "O_NOATIME", None)#0#' \
        -e 's#if after.st_atime_ns != before.st_atime_ns:#if False:#' | /bin/bash -c "$cmd" 2> "$e" > "$e.tar"; rc=$?
    if [ -n "${FAKE_FETCH_NODONE:-}" ]; then grep -v '^FETCH-DONE' "$e" >&2; else cat "$e" >&2; fi
    if [ -n "${FAKE_SUMS_TAMPER:-}" ]; then __PYEXE__ "$FAKE/tamper.py" < "$e.tar"; else cat "$e.tar"; fi
    rm -f "$e" "$e.tar"; exit $rc ;;
  *) /bin/bash -c "$cmd" ;;
esac
"""
FAKE_SACCT = r"""#!/bin/bash
echo "$*" >> "$FAKE/sacct-args.log"
for a in "$@"; do [ "$prev" = -j ] && jid=$a; prev=$a; done
if [ -n "$jid" ]; then cat "$FAKE/state/$jid" 2>/dev/null; else cat "$FAKE/sacct.txt" 2>/dev/null; fi
case "$*" in *"-S 2026-11-24T00:00:00 "*) cat "$FAKE/sacct-old.txt" 2>/dev/null ;; esac
exit 0
"""
PILOT = "62468058 1800 ibucovf_pilot\n"
# Amendment 3: scheduler rows are RECORDED rows, never invented ones. sacct records the ROUTED QOS, not the -q given.
# PILOT_ROW is verbatim the CPU pilot's row from receipts/connects-20261203/gpurepro-20261203T185541Z/sacct-pilot.txt.
PILOT_ROW = "62468058|ibucovf_pilot|COMPLETED|0:0|579|regular_1|m3246|billing=256,cpu=256,energy=199764,mem=487802M,node=1\n"
# GPU rows (amendment 4 rev 3): gpu_row() defaults to the RECORDED sacct row of the GPU reproduction 62555107
# (receipts/connects-20261204/fetch-repro-20261204T002721Z/) verbatim: COMPLETED 0:0, elapsed 225, gpu_regular,
# m3246_g and its AllocTRES, with only the JobID substituted to the fake's 5151 (and the JobName where a test needs
# another job). A negative changes one named field. The QOS strings gpu_debug (60145930, gpu-timing-20261023) and
# gpu_shared (s5p squeue rows, 58815985) are recorded negatives; gpu_premium is invented (a negative).
GPU_TRES = "billing=128,cpu=128,energy=71195,gres/gpu:a100=4,gres/gpu=4,mem=229802M,node=1"


def gpu_row(qos="gpu_regular", account="m3246_g", state="COMPLETED", code="0:0", tres=GPU_TRES):
    return "5151|ibucovf_gpurepro|%s|%s|225|%s|%s|%s" % (state, code, qos, account, tres)


def pilot_row(**f):   # the recorded pilot row with named fields replaced (a negative is one field off the recorded row)
    x = PILOT_ROW.rstrip("\n").split("|")
    for i, k in enumerate(("job", "name", "state", "code", "secs", "qos", "account", "tres")):
        x[i] = f.get(k, x[i])
    return "|".join(x) + "\n"
FAKE_SQUEUE = "#!/bin/bash\ncat \"$FAKE/squeue.txt\" 2>/dev/null; exit 0\n"
FAKE_SBATCH = r"""#!/bin/bash
for f in "$@"; do :; done
if [ "$1" = --test-only ]; then
  cat >> "$FAKE/test-only.sbatch"
  [ -n "${FAKE_TESTONLY_FAIL:-}" ] && { echo "sbatch: error: invalid" >&2; exit 1; }
  echo "sbatch: Job 4999 to start at 2026-12-01T03:00:00 using 128 processors on nodes nid001 in partition gpu_ss11" >&2
  exit 0
fi
cp "$f" "$FAKE/submitted.sbatch" || exit 1
set -e
out=$FAKE/pscratch/ibucov-f-run2/out-gpurepro
__PYEXE__ - "$FAKE" "$out" "${FAKE_REPRO:-same}" <<'PY'
import hashlib, io, json, os, sys
import numpy as np
fake, out, mode = sys.argv[1:]
ref = os.path.join(fake, "ref")
z = np.load(os.path.join(ref, "central_G18.npz"))
meta = json.loads(str(z["meta"])); meta["job"] = "5151"; meta["seconds"] = 999.0
xs = z["xsec"].copy()
i = int(np.argmax(np.abs(xs)))            # the element with the largest |xsec|
if mode == "rounding":
    xs.view(np.uint64).flat[i] ^= np.uint64(1)
elif mode == "differ":
    xs.flat[i] *= 1 + 1e-9
buf = io.BytesIO(); np.savez_compressed(buf, ks=z["ks"], xsec=xs, meta=json.dumps(meta))
files = {"central_G18.npz": buf.getvalue(), "central_G18.done": open(os.path.join(ref, "central_G18.done"), "rb").read()}
for n, b in files.items():
    open(os.path.join(out, n), "wb").write(b)
open(os.path.join(out, "SHA256SUMS-5151"), "w").write(
    "".join("%s  %s\n" % (hashlib.sha256(b).hexdigest(), n) for n, b in files.items()))
PY
# the default row is the RECORDED sacct row of the GPU reproduction 62555107 (receipts/connects-20261204/
# fetch-repro-20261204T002721Z/) verbatim, with only its JobID substituted to the fake's 5151
echo "${FAKE_STATE:-5151|ibucovf_gpurepro|COMPLETED|0:0|225|gpu_regular|m3246_g|billing=128,cpu=128,energy=71195,gres/gpu:a100=4,gres/gpu=4,mem=229802M,node=1}" > "$FAKE/state/5151"
echo "${FAKE_PARSABLE:-5151}"
"""
TAMPER = r"""import io, sys, tarfile
# the node's SHA256SUMS gains a line after the fetch recorded its digest: only the MANIFEST check can see it
src = tarfile.open(fileobj=io.BytesIO(sys.stdin.buffer.read()))
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as dst:
    for m in src.getmembers():
        b = src.extractfile(m).read()
        if m.name.startswith("SHA256SUMS-"):
            b += b"0" * 64 + b"  extra\n"
            m.size = len(b)
        dst.addfile(m, io.BytesIO(b))
sys.stdout.buffer.write(buf.getvalue())
"""
FAKE_KEYGEN = '#!/bin/bash\necho "        Valid: from 2026-01-01T00:00:00 to ${FAKE_CERT_TO:-2099-01-01T00:00:00}"\n'
FAKE_SHA256SUM = r"""#!/usr/bin/env python3
# sha256sum FILE...: the paths printed as the production paths they stand for
import hashlib, os, sys
fake = os.environ["FAKE"] + "/pscratch"
for p in sys.argv[1:]:
    print("%s  %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), p.replace(fake, "/pscratch/sd/j/josephrb")))
"""


@unittest.skipUnless(REPO, "needs the repository layout")
class Driver(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.td.name))
        self.repo = root / "repo"
        pkg = self.repo / HERE_REL
        (pkg / "gpu-bulk").mkdir(parents=True)
        for f in ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py"):
            shutil.copy2(PKG / f, pkg)
        for f in ("ibucovf_gpu.py", "ibucovf_gpu_connect.template.sh", "make_gpu_driver.py"):
            shutil.copy2(HERE / f, pkg / "gpu-bulk")
        if self._testMethodName.startswith("test_local_wall"):       # the wall at 2 s, in the copy only
            tp = pkg / "gpu-bulk" / "ibucovf_gpu_connect.template.sh"
            tt = tp.read_text()
            assert tt.count("WALL=180 ") == 1
            tp.write_text(tt.replace("WALL=180 ", "WALL=2 "))
        subprocess.run([sys.executable, "-I", "-B", str(pkg / "gpu-bulk" / "make_gpu_driver.py"), str(pkg / "gpu-bulk")],
                       check=True, capture_output=True)
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "x"], check=True)
        self.M = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        subprocess.run([*g, "remote", "add", "origin", str(self.repo)], check=True)
        subprocess.run([*g, "fetch", "-q", "origin"], check=True)
        self.d = pkg / "gpu-bulk"
        self.fake = root / "fake"
        for sub in ("bin", "state", "ref", "pscratch/ibucov-f-run2/jobs"):
            (self.fake / sub).mkdir(parents=True)
        for n, t in (("ssh", FAKE_SSH), ("sacct", FAKE_SACCT), ("squeue", FAKE_SQUEUE), ("sbatch", FAKE_SBATCH),
                     ("ssh-keygen", FAKE_KEYGEN), ("sha256sum", FAKE_SHA256SUM)):
            (self.fake / "bin" / n).write_text(t.replace("__PYEXE__", sys.executable))
            (self.fake / "bin" / n).chmod(0o755)
        subprocess.run(["git", "clone", "-q", str(self.repo), str(self.fake / "pscratch/ibucov-f-run2/deploy")],
                       check=True)
        (self.fake / "tamper.py").write_text(TAMPER)
        # the CPU reference is the RECORDED CPU pilot product (62468058); the fake GPU job derives its product from it
        (self.fake / "ref" / "central_G18.npz").write_bytes(REC_CPU.read_bytes())
        (self.fake / "ref" / "central_G18.done").write_bytes(REC_CPU_DONE.read_bytes())
        self.log = root / "log.txt"
        self.log.write_text(PILOT)
        (self.fake / "state" / "62468058").write_text(PILOT_ROW)
        (self.fake / "pscratch/ibucov-f-run2/out").mkdir()
        (self.fake / "pscratch/ibucov-f-run2/out/central_G18.done").write_bytes(done())
        self.out = root / "out"

    def tearDown(self):
        self.td.cleanup()

    def run_d(self, *args, env_extra=None, cpu_ref=True, pilot_job="62468058"):
        env = dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake),
                   PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]), **(env_extra or {}))
        if pilot_job is not None:
            env["IBUCOVF_PILOT_JOB"] = pilot_job
        if cpu_ref:
            env["IBUCOVF_CPU_PILOT"] = str(self.fake / "ref")
        r = subprocess.run(["/bin/bash", str(self.d / "ibucovf_gpu_connect.sh"), *args], env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def o(self, n):
        return str(self.out.parent / ("out-" + n))

    def test_estimate_writes_nothing_on_nersc(self):
        before = sorted(str(p) for p in (self.fake / "pscratch").rglob("*"))
        rc, out = self.run_d("estimate", self.o("e"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.count("to start at"), 2)
        self.assertEqual(sorted(str(p) for p in (self.fake / "pscratch").rglob("*")), before)
        for cmd in (self.fake / "ssh.log").read_text().splitlines():
            self.assertTrue(cmd == "sbatch --test-only" or
                            cmd.startswith("/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c "),
                            cmd)

    def test_estimate_refusal(self):
        self.assertEqual(self.run_d("estimate", self.o("e"), self.M, env_extra={"FAKE_TESTONLY_FAIL": "1"})[0], 6)

    def test_repro_then_fetch_identical(self):
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.log.read_text(), PILOT + "5151 1800 ibucovf_gpurepro\n")
        sb = (self.fake / "submitted.sbatch").read_text()
        self.assertIn("#SBATCH -A m3246_g", sb)
        self.assertIn("--unit central_G18", sb)
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertIn("REPRO WITHIN TOLERANCE", out)
        self.assertIn("GPU node billing value: 128", out)

    def test_fetch_takes_a_rounding_difference(self):   # amendment 4: one flipped low bit reproduces
        self.assertEqual(self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_REPRO": "rounding"})[0], 0)
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertIn("REPRO WITHIN TOLERANCE", out)
        body = (Path(self.o("f")) / "compare.txt").read_text().rstrip("\n").rsplit("\n", 1)
        self.assertEqual(body[1], "REPRO WITHIN TOLERANCE")
        x = json.loads(body[0])["xsec"]
        self.assertGreater(x["max_rel"], 0.0)                 # the product was perturbed
        self.assertEqual(x["n_over_rtol"], 0)

    def test_fetch_reports_a_difference(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_REPRO": "differ"})[0], 0)
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M)
        self.assertEqual(rc, 7, out)
        self.assertIn("REPRO DIFFERS", out)

    def _fetch_rc(self, state):   # one repro per test; each case then sets the job's sacct row and fetches afresh
        if not (self.fake / "state" / "5151").exists():
            self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        (self.fake / "state" / "5151").write_text(state + "\n")
        self._nf = getattr(self, "_nf", 0) + 1
        return self.run_d("fetch-repro", self.o("f%d" % self._nf), self.M)

    def test_fetch_takes_the_regular_qos_family_and_prints_the_row(self):   # amendment 3
        for qos in ("gpu_regular", "regular", "regular_1", "gpu_regular_1"):
            rc, out = self._fetch_rc(gpu_row(qos))
            self.assertEqual(rc, 0, (qos, out))
            self.assertIn("sacct row of ibucovf_gpurepro 5151: %s\n" % gpu_row(qos), out)

    def test_fetch_refuses_any_other_qos_and_still_prints_the_row(self):   # amendment 3
        for qos in ("gpu_debug", "gpu_shared", "gpu_premium", "debug", "shared", "premium", "interactive",
                    "regular_milan_ss11", "gpu_regular_x", "xgpu_regular", "", "gpu_"):
            rc, out = self._fetch_rc(gpu_row(qos))
            self.assertEqual(rc, 7, (qos, out))
            self.assertIn("sacct row of ibucovf_gpurepro 5151: %s\n" % gpu_row(qos), out)
            self.assertIn("with a (gpu_)regular QOS, m3246_g and gres/gpu", out)

    def test_fetch_requires_gres_gpu(self):   # amendment 3
        assert GPU_TRES.count(",gres/gpu:a100=4,gres/gpu=4,") == 1
        for tres in (GPU_TRES.replace(",gres/gpu:a100=4,gres/gpu=4,", ","),            # no gres/gpu item
                     GPU_TRES.replace(",gres/gpu:a100=4,gres/gpu=4,", ",gres/gpu=0,"),  # zero GPUs
                     GPU_TRES.replace(",gres/gpu=4,", ",")):                            # only the typed item
            self.assertEqual(self._fetch_rc(gpu_row(tres=tres))[0], 7, tres)

    def test_fetch_requires_regular_m3246_g_completed(self):
        for state in (gpu_row(account="m3246"), gpu_row(state="FAILED", code="1:0"), gpu_row(code="1:0"),
                      gpu_row(qos="shared", tres="billing=32,cpu=32,gres/gpu=1"),
                      gpu_row(tres="billing=128,cpu=128")):
            self.assertEqual(self._fetch_rc(state)[0], 7, state)

    def test_fetch_requires_a_billing_value(self):   # amendment 3 follow-up: restores the kill of t-billing-off
        # Each row passes row_ok (gpu_regular, m3246_g, the recorded gres/gpu=4); only the billing gate refuses it.
        assert GPU_TRES.count("billing=128") == 1
        for tres in (GPU_TRES.replace("billing=128,", ""), GPU_TRES.replace("billing=128", "billing=0"),
                     GPU_TRES.replace("billing=128", "billing=128x"),
                     GPU_TRES.replace("billing=128", "billing=1,billing=999")):
            rc, out = self._fetch_rc(gpu_row(tres=tres))
            self.assertEqual(rc, 7, (tres, out))
            self.assertIn("the GPU node's billing value", out)
            self.assertNotIn("is not one COMPLETED 0:0", out)

    def test_row_ok_refuses_an_unknown_role(self):   # amendment 3 follow-up (cov2d): kills c-role-else-pass
        # row_ok taken from the generated driver and called directly on the recorded pilot row; cpu is the control.
        text = (self.d / "ibucovf_gpu_connect.sh").read_text()
        i = text.index("\nrow_ok() {") + 1
        fn = self.out.parent / "row_ok.sh"
        fn.write_text(text[i:text.index("\n}\n", i) + 3])
        row = self.out.parent / "pilot-row.txt"
        row.write_text(PILOT_ROW)
        rc = lambda role: subprocess.run(["/bin/bash", "-c", '. "$1"; shift; row_ok "$@"', "_", str(fn), str(row),
                                          "62468058", "ibucovf_pilot", role], capture_output=True).returncode
        self.assertEqual(rc("cpu"), 0)
        for role in ("", "CPU", "gpu ", " cpu", "cpux"):
            self.assertEqual(rc(role), 1, repr(role))

    def test_fetch_refuses_a_tampered_product(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        p = self.fake / "pscratch/ibucov-f-run2/out-gpurepro/central_G18.done"
        p.write_bytes(done("FAIL"))
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M)
        self.assertEqual(rc, 7, out)
        self.assertIn("not at the digest", out)

    def test_fetch_needs_the_cpu_reference_and_one_logged_repro(self):
        self.assertEqual(self.run_d("fetch-repro", self.o("f"), self.M, cpu_ref=False)[0], 3)
        self.log.write_text("1 1800 ibucovf_gpurepro\n2 1800 ibucovf_gpurepro\n")
        self.assertEqual(self.run_d("fetch-repro", self.o("g"), self.M)[0], 3)

    def test_repro_refuses_a_second_gpu_job(self):
        with open(self.log, "a") as f:
            f.write("77 1800 ibucovf_gpurepro\n")
        (self.fake / "sacct.txt").write_text("77|ibucovf_gpurepro|COMPLETED|10|billing=128\n")
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 5, out)
        self.assertIn("a GPU-family job exists already", out)

    def test_repro_refuses_a_gpu_job_older_than_the_fence_window(self):
        (self.fake / "sacct-old.txt").write_text("55|ibucovf_gpu_x\n")
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 5, out)
        self.assertIn("a GPU-family job exists already", out)
        self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_repro_needs_the_completed_cpu_pilot(self):
        cases = (("", None, 3), (PILOT + PILOT, None, 3),
                 (PILOT, pilot_row(state="FAILED", code="1:0"), 5), (PILOT, pilot_row(code="1:0"), 5),
                 (PILOT, pilot_row(state="RUNNING", secs="100"), 5), (PILOT, pilot_row(account="m3246_g"), 5),
                 (PILOT, PILOT_ROW + PILOT_ROW, 5))
        for i, (log, row, want) in enumerate(cases):
            self.log.write_text(log)
            (self.fake / "state" / "62468058").write_text(row or PILOT_ROW)
            rc, out = self.run_d("repro", self.o("p%d" % i), self.M)
            self.assertEqual(rc, want, (log, row, out))
            self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())
        self.log.write_text(PILOT)
        (self.fake / "state" / "62468058").write_text(PILOT_ROW)
        d = self.fake / "pscratch/ibucov-f-run2/out/central_G18.done"
        d.rename(self.fake / "pilot.done")
        for i, make in enumerate((lambda: None, lambda: os.symlink(self.fake / "pilot.done", d), lambda: d.mkdir())):
            if d.is_symlink():
                d.unlink()
            make()
            rc, out = self.run_d("repro", self.o("q%d" % i), self.M)
            self.assertEqual(rc, 7, (i, out))
            self.assertIn("central_G18.done is missing", out)
            self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_repro_takes_the_recorded_pilot_qos_and_prints_the_row(self):   # amendment 3
        for i, row in enumerate((PILOT_ROW, pilot_row(qos="regular"))):
            for p in (self.fake / "pscratch/ibucov-f-run2/jobs").iterdir():
                p.unlink()
            shutil.rmtree(self.fake / "pscratch/ibucov-f-run2/out-gpurepro", ignore_errors=True)
            self.log.write_text(PILOT)
            (self.fake / "state" / "62468058").write_text(row)
            rc, out = self.run_d("repro", self.o("a%d" % i), self.M)
            self.assertEqual(rc, 0, (row, out))
            self.assertIn("sacct row of the CPU pilot 62468058: %s" % row, out)
        for i, qos in enumerate(("regular_milan_ss11", "debug", "premium", "shared", "gpu_regular", "regular_2", "")):
            row = pilot_row(qos=qos)
            shutil.rmtree(self.fake / "pscratch/ibucov-f-run2/out-gpurepro", ignore_errors=True)
            self.log.write_text(PILOT)
            (self.fake / "state" / "62468058").write_text(row)
            rc, out = self.run_d("repro", self.o("b%d" % i), self.M)
            self.assertEqual(rc, 5, (qos, out))
            self.assertIn("sacct row of the CPU pilot 62468058: %s" % row, out)
            self.assertIn("QOS regular or regular_1 on m3246", out)
            self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_sbatch_runs_in_the_login_environment(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        cmds = (self.fake / "ssh.log").read_text().splitlines()
        plain = [c for c in cmds if not c.startswith("/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash ")]
        self.assertEqual(len(plain), 2, plain)
        self.assertEqual(plain[0], "sbatch --test-only")
        self.assertRegex(plain[1], r"^sbatch --parsable /pscratch/sd/j/josephrb/ibucov-f-run2/jobs/ibucovf_gpurepro-\d{8}T\d{6}Z\.sbatch$")
        self.assertTrue(self.run_d("fetch-repro", self.o("f"), self.M)[0] == 0)
        args = (self.fake / "sacct-args.log").read_text()
        self.assertIn("-X -n -P -j 62468058 -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\n", args)
        self.assertIn("-X -n -P -j 5151 -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\n", args)
        self.assertIn("-X -n -P -u josephrb -S 2026-11-24T00:00:00 -o JobID,JobName\n", args)

    # --- amendment 2: the explicit pilot, per-submit job-file names, the local wall
    # 62426583|ibucovf_pilot|FAILED is the recorded first pilot (diag-pilot-20261202T181853Z/sacct-steps.txt:1, projected
    # to -o JobID,JobName,State); the RUNNING/PENDING/misnamed variants are one field off it; 3998 is a synthetic second pilot
    def _failed_first_pilot(self, state="62426583|ibucovf_pilot|FAILED\n"):
        self.log.write_text("62426583 1800 ibucovf_pilot\n" + PILOT)
        (self.fake / "state" / "62426583").write_text(state)

    def test_repro_takes_the_named_pilot_beside_a_failed_one(self):
        self._failed_first_pilot()
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 0, out)
        args = (self.fake / "sacct-args.log").read_text()
        self.assertIn("-X -n -P -j 62468058 -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\n", args)
        self.assertIn("-X -n -P -j 62426583 -o JobID,JobName,State\n", args)

    def test_repro_refuses_the_failed_pilot_or_an_unlogged_one(self):
        self._failed_first_pilot()
        for i, (pj, want) in enumerate((("62426583", 5), ("5000", 3), (None, 3), ("", 3), ("62468058;x", 3))):
            rc, out = self.run_d("repro", self.o("r%d" % i), self.M, pilot_job=pj)
            self.assertEqual(rc, want, (pj, out))
            if want == 3 and pj in (None, ""):          # unset or empty fails closed at the local gate, before any connect
                self.assertIn("IBUCOVF_PILOT_JOB (the CPU pilot's JobID) is required and numeric", out)
                self.assertFalse((Path(self.o("r%d" % i))).exists())
            self.assertFalse((self.fake / "submitted.sbatch").exists(), pj)

    def test_repro_refuses_another_pilot_that_is_not_terminal(self):
        for i, state in enumerate(("62426583|ibucovf_pilot|RUNNING\n", "62426583|ibucovf_pilot|PENDING\n", "",
                                   "62426583|ibucovf_other|FAILED\n", "62426583|ibucovf_pilot|FAILED\n62426583|ibucovf_pilot|FAILED\n")):
            self._failed_first_pilot(state)
            rc, out = self.run_d("repro", self.o("r%d" % i), self.M)
            self.assertEqual(rc, 5, (state, out))
            self.assertIn("is not one terminal row each", out)
            self.assertFalse((self.fake / "submitted.sbatch").exists(), state)

    def test_repro_two_other_pilots_both_terminal(self):
        self.log.write_text("3998 1800 ibucovf_pilot\n62426583 1800 ibucovf_pilot\n" + PILOT)
        (self.fake / "state" / "3998,62426583").write_text("3998|ibucovf_pilot|FAILED\n62426583|ibucovf_pilot|CANCELLED by 1\n")
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 0, out)

    def test_repro_job_file_is_named_per_submit(self):
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 0, out)
        jf = (Path(self.o("r")) / "jobfile.txt").read_text().strip()
        self.assertRegex(jf, r"^/pscratch/sd/j/josephrb/ibucov-f-run2/jobs/ibucovf_gpurepro-\d{8}T\d{6}Z\.sbatch$")
        self.assertTrue((self.fake / "pscratch/ibucov-f-run2/jobs" / Path(jf).name).is_file())
        put = [c for c in (self.fake / "ssh.log").read_text().splitlines() if "mkdir -m 700" in c]
        self.assertEqual(len(put), 1)
        self.assertIn("test ! -L /pscratch/sd/j/josephrb/ibucov-f-run2/out-gpurepro && test ! -e", put[0])
        self.assertIn("f=%s; test ! -L \\$f; test ! -e \\$f; cat > \\$f" % jf, put[0])

    def test_local_wall_terms_a_stalled_put(self):
        t0 = time.monotonic()
        rc, out = self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_STALL": "mkdir -m 700"})
        self.assertEqual(rc, 6, out)
        self.assertIn("124 = local wall", out)
        wall = (Path(self.o("r")) / "local-wall.txt").read_text()
        self.assertRegex(wall, r"^local wall 2 s on put: TERM \d+ at ")
        self.assertNotIn("KILL", wall)
        self.assertEqual(self.log.read_text(), PILOT)
        self.assertLess(time.monotonic() - t0, 25)

    def test_local_wall_kills_a_fetch_that_ignores_term(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        t0 = time.monotonic()
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M, env_extra={"FAKE_STALL": " - fetch ", "FAKE_STALL_HARD": "1"})
        self.assertLess(time.monotonic() - t0, 25)       # KILLed at wall + 10 s, not left to the stub's own 30 s
        self.assertEqual(rc, 6, out)
        wall = (Path(self.o("f")) / "local-wall.txt").read_text()
        self.assertIn(" on fetch: TERM", wall)
        self.assertIn("KILL", wall)

    def test_a_cluster_suffixed_reply_is_logged_by_its_id(self):
        rc, out = self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_PARSABLE": "5151;perlmutter"})
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.log.read_text(), PILOT + "5151 1800 ibucovf_gpurepro\n")

    def test_repro_fence(self):
        (self.fake / "squeue.txt").write_text("88|cov2d_x|RUNNING\n")
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 5, out)
        self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_repro_refuses_a_dirty_deploy(self):
        (self.fake / "pscratch/ibucov-f-run2/deploy/stray").write_text("x")
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 7, out)
        self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_repro_refuses_an_existing_output_dir(self):
        (self.fake / "pscratch/ibucov-f-run2/out-gpurepro").mkdir()
        rc, out = self.run_d("repro", self.o("r"), self.M)
        self.assertEqual(rc, 6, out)
        self.assertEqual(self.log.read_text(), PILOT)

    def test_repro_test_only_before_any_write(self):
        rc, out = self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_TESTONLY_FAIL": "1"})
        self.assertEqual(rc, 6, out)
        self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-gpurepro").exists())

    def test_tampered_files_refuse(self):
        for p in (self.d / "ibucovf_gpu.py", self.d.parent / "ibucov_f_jobs.py", self.d.parent / "ibucov_f_decide.py",
                  self.d.parent / "ibucov_f_remote.py", self.d.parent / "config.json"):
            saved = p.read_bytes()
            p.write_bytes(saved + b"\n")
            try:
                rc, out = self.run_d("estimate", self.o("e"), self.M, "--check-only")
            finally:
                p.write_bytes(saved)
            self.assertEqual(rc, 3, (p.name, out))

    def commit(self):
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*g, "commit", "-qam", "y"], check=True)
        return subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def test_a_committed_change_to_a_pinned_file_refuses(self):
        # committed, so the checkout is clean and at M: only the pin can refuse it
        for p in (self.d / "ibucovf_gpu.py", self.d.parent / "ibucov_f_jobs.py", self.d.parent / "ibucov_f_decide.py",
                  self.d.parent / "ibucov_f_remote.py", self.d.parent / "config.json"):
            saved = p.read_bytes()
            p.write_bytes(saved + b"\n")
            m = self.commit()
            rc, out = self.run_d("estimate", self.o("e"), m, "--check-only")
            self.assertEqual(rc, 3, (p.name, out))
            self.assertIn("%s is not" % p.name, out)
            p.write_bytes(saved)
            m = self.commit()
            self.assertEqual(self.run_d("estimate", self.o("e"), m, "--check-only")[0], 0, p.name)

    def test_a_dirty_local_checkout_refuses(self):
        (self.repo / "stray.txt").write_text("x")
        rc, out = self.run_d("estimate", self.o("e"), self.M, "--check-only")
        self.assertEqual(rc, 3, out)
        self.assertIn("dirty", out)

    def test_the_cert(self):
        import datetime
        soon = (datetime.datetime.utcnow() + datetime.timedelta(seconds=600)).strftime("%Y-%m-%dT%H:%M:%S")
        for to in ("2020-01-01T00:00:00", soon):
            rc, out = self.run_d("estimate", self.o("e"), self.M, "--check-only", env_extra={"FAKE_CERT_TO": to})
            self.assertEqual(rc, 4, (to, out))
        self.assertFalse((self.fake / "ssh.log").exists())

    def test_repro_refuses_an_unparsable_reply(self):
        for reply in ("Submitted batch job 5151", "5151 x", "x5151"):
            shutil.rmtree(self.fake / "pscratch/ibucov-f-run2/out-gpurepro", ignore_errors=True)
            for p in (self.fake / "pscratch/ibucov-f-run2/jobs").iterdir():
                p.unlink()
            for x in self.out.parent.glob("out-*"):
                shutil.rmtree(x)
            rc, out = self.run_d("repro", self.o("r"), self.M, env_extra={"FAKE_PARSABLE": reply})
            self.assertEqual(rc, 6, (reply, out))
            self.assertEqual(self.log.read_text(), PILOT, reply)

    def test_fetch_refuses_a_linked_or_missing_reference(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        n = len((self.fake / "ssh.log").read_text().splitlines())
        linked = self.fake / "ref-linked"
        linked.mkdir()
        for e in ("npz", "done"):
            os.symlink(self.fake / "ref" / ("central_G18." + e), linked / ("central_G18." + e))
        empty = self.fake / "ref-empty"
        empty.mkdir()
        for i, ref in enumerate((linked, empty)):
            rc, out = self.run_d("fetch-repro", self.o("f%d" % i), self.M, cpu_ref=False,
                                 env_extra={"IBUCOVF_CPU_PILOT": str(ref)})
            self.assertEqual(rc, 3, (ref, out))
        self.assertEqual(len((self.fake / "ssh.log").read_text().splitlines()), n)    # no connect

    def test_fetch_checks_the_node_sums_against_the_manifest(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M, env_extra={"FAKE_SUMS_TAMPER": "1"})
        self.assertEqual(rc, 7, out)
        self.assertIn("SHA256SUMS-5151 is not at the digest", out)

    def test_fetch_needs_the_helpers_done_line(self):
        self.assertEqual(self.run_d("repro", self.o("r"), self.M)[0], 0)
        rc, out = self.run_d("fetch-repro", self.o("f"), self.M, env_extra={"FAKE_FETCH_NODONE": "1"})
        self.assertEqual(rc, 7, out)
        self.assertIn("did not finish", out)
        self.assertFalse((Path(self.o("f")) / "gpu").exists())

    def test_check_only_and_usage(self):
        rc, out = self.run_d("repro", self.o("r"), self.M, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertFalse((self.fake / "ssh.log").exists())
        for a in (("nope", "o", self.M), ("repro", "o", "short"), ("repro", "o", self.M, "--go")):
            self.assertEqual(self.run_d(*a)[0], 2, a)

    def test_driver_is_current(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_gpu_driver.py"), str(HERE), "--check"],
                           capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
