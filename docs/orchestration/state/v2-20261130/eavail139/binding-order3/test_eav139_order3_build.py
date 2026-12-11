"""Tests of eav139_order3_build.py (laptop; no ROOT, no pscratch).

    python3 -I -B test_eav139_order3_build.py

The fluxfix modules are the repository's own files, imported for real (they need only numpy at import), so the
redirect and the reweight argv are tested against the code the job runs, not against a stand-in.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
GENIE = REPO / "3d-unfolding/genie"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = load("eav139_order3_build_under_test", HERE / "eav139_order3_build.py")
NEW = "/pscratch/sd/j/josephrb/eav139-order3-20261213"
TREE = f"{NEW}/code/tree"


def doc_with(tmp, n=3):
    """A small inputs.json whose files exist under tmp, with their true digests."""
    inputs, frozen = [], []
    for i in range(n):
        p = Path(tmp) / f"in{i}.bin"
        p.write_bytes(f"input {i}\n".encode())
        inputs.append({"role": f"r{i}", "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    f = Path(tmp) / "frozen.bin"
    f.write_bytes(b"frozen\n")
    frozen.append({"path": str(f), "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
    return {"schema": "eav139-order3-inputs/1", "inputs": inputs, "frozen": frozen}


def real_doc():
    """The job's roles with placeholder digests (plan() reads paths and the A1 digest only)."""
    roles = ["phi_t (recorded; copied, never rebuilt)", "phi_t record (copied)", "A1 (Tune v1 input)"]
    return {"schema": "eav139-order3-inputs/1", "frozen": [],
            "inputs": [{"role": r, "path": f"/pscratch/sd/j/josephrb/x/{i}", "sha256": f"{i:064x}"}
                       for i, r in enumerate(roles)]}


@contextlib.contextmanager
def real_modules():
    saved = list(sys.path)
    for m in ("gen5d_flux_reweight", "gen5d_flux_supplement"):
        sys.modules.pop(m, None)
    sys.path.insert(0, str(GENIE))
    try:
        import gen5d_flux_reweight as gfr        # noqa: E402
        import gen5d_flux_supplement as sup      # noqa: E402
        yield gfr, sup
    finally:
        sys.path[:] = saved
        for m in ("gen5d_flux_reweight", "gen5d_flux_supplement"):
            sys.modules.pop(m, None)


class Plan(unittest.TestCase):
    def setUp(self):
        self.steps = B.plan(real_doc(), NEW, TREE)
        self.names = [s[0] for s in self.steps]

    def test_phi_t_is_never_rebuilt(self):
        for name, kind, payload, _ in self.steps:
            if kind == "cmd":
                self.assertNotIn("phi-t", payload, name)
        self.assertEqual([s for s in self.steps if s[1] == "copy"][0][2][1], f"{NEW}/gen5d_fluxfix/phi_t.npz")

    def test_every_output_is_under_new(self):
        for name, _k, _p, outs in self.steps:
            self.assertTrue(outs, name)
            for o in outs:
                self.assertTrue(o.startswith(NEW + "/"), (name, o))

    def test_order(self):
        idx = {n: i for i, n in enumerate(self.names)}
        builds = [idx[f"build {g}"] for g in B.GENS]
        self.assertLess(max(builds), idx["tune_v1"])
        self.assertLess(idx["tune_v1"], idx["copy phi_t.npz"])    # the supplements read mnvtune_v1 (sup :299)
        self.assertLess(idx["copy phi_t.json"], min(idx[f"reweight {g}"] for g in B.REWEIGHT))
        self.assertLess(max(idx[f"reweight {g}"] for g in B.REWEIGHT), min(idx[f"supplement {g}"] for g in B.REWEIGHT))
        self.assertEqual(self.names[-1], "gibuu")

    def test_nuwro_build_reads_the_reflattened_files(self):
        argv = dict((s[0], s[2]) for s in self.steps)["build nuwro"]
        self.assertEqual(argv[argv.index("--nuwro-flat5d-glob") + 1], f"{NEW}/gen5d/nuwro_flat5d/nuwro_flat5d_p*.root")

    def test_tune_v1_pins_a1(self):
        argv = dict((s[0], s[2]) for s in self.steps)["tune_v1"]
        self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1], f"{2:064x}")

    def test_code_comes_from_the_export(self):
        for name, kind, payload, _ in self.steps:
            if kind == "cmd":
                self.assertTrue(payload[2].startswith(TREE + "/"), name)

    def test_the_reweight_argv_parses_in_the_real_cli(self):
        with real_modules() as (gfr, _sup):
            got = {}
            gfr.cmd_reweight = lambda args: got.update(vars(args))
            for name, kind, payload, _ in self.steps:
                if not name.startswith("reweight"):
                    continue
                saved = sys.argv
                sys.argv = ["gen5d_flux_reweight.py", *payload[3:]]
                with tempfile.TemporaryDirectory() as d:
                    sys.argv[sys.argv.index("--out-dir") + 1] = d     # main() makes the out dir
                    try:
                        gfr.main()
                    finally:
                        sys.argv = saved
                self.assertEqual((got["gen5d_dir"], got["gen5d_tree"]), (f"{NEW}/gen5d", TREE), name)
                self.assertEqual(got["generator"], name.split()[1])


class Redirect(unittest.TestCase):
    def test_the_real_modules_point_at_new_and_read_the_frozen_supplements(self):
        with real_modules() as (gfr, sup):
            B.redirect(gfr, sup, NEW, TREE)
            self.assertEqual(sup.OUT, f"{NEW}/gen5d_fluxfix")
            self.assertEqual(gfr.DEFAULTS["gen5d_dir"], f"{NEW}/gen5d")
            self.assertEqual(gfr.DEFAULTS["out_dir"], f"{NEW}/gen5d_fluxfix")
            self.assertEqual(gfr.DEFAULTS["gen5d_tree"], TREE)
            self.assertEqual(sup.SUPP_FILES["nuwro"], f"{NEW}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root")
            for g in ("genie_cv", "genie_mec"):
                self.assertTrue(sup.SUPP_FILES[g].startswith(f"{B.S5P}/gen5d_fluxfix/supp/"), g)
            # phi_t_arrays() and cmd_supplement read OUT at call time: the module global, not a copy
            self.assertIn("load_phi_t(OUT)", (GENIE / "gen5d_flux_supplement.py").read_text())

    def test_unredirected_the_supplement_would_write_the_135_dir(self):
        with real_modules() as (_gfr, sup):
            self.assertEqual(sup.OUT, f"{B.S5P}/gen5d_fluxfix")

    def test_a_moved_frozen_supplement_refuses(self):
        with real_modules() as (gfr, sup):
            sup.GRAPHS_100 = f"{NEW}/elsewhere.root"
            with self.assertRaises(B.Stop):
                B.redirect(gfr, sup, NEW, TREE)


class Verify(unittest.TestCase):
    def test_all_good(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            self.assertEqual(B.verify(doc, "before", d), 4)
            self.assertEqual(json.loads((Path(d) / "verify-before.json").read_text())["bad"], [])

    def test_a_changed_frozen_file_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            Path(doc["frozen"][0]["path"]).write_bytes(b"changed\n")
            with self.assertRaises(B.Stop):
                B.verify(doc, "after", d)

    def test_a_missing_input_stops(self):
        with tempfile.TemporaryDirectory() as d:
            doc = doc_with(d)
            os.unlink(doc["inputs"][1]["path"])
            with self.assertRaises(B.Stop):
                B.verify(doc, "before", d)


class Build(unittest.TestCase):
    def run_build(self, d, steps, rc=0):
        saved_plan, saved_run = B.plan, B.subprocess.run
        B.plan = lambda doc, new, tree: steps
        B.subprocess.run = lambda argv, cwd: (Path(argv[-1]).write_bytes(b"x") if rc == 0 else None,
                                              types.SimpleNamespace(returncode=rc))[1]
        try:
            return B.build({}, d, f"{d}/tree", log=lambda *a: None)
        finally:
            B.plan, B.subprocess.run = saved_plan, saved_run

    def test_runs_and_writes_a_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            rec = self.run_build(d, [("s", "cmd", ["x", f"{d}/a.npz"], [f"{d}/a.npz"])])
            self.assertEqual([p["path"] for p in rec["products"]], [f"{d}/a.npz"])
            self.assertTrue((Path(d) / "order3-receipt.json").exists())

    def test_a_nonzero_rc_stops(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ["x", f"{d}/a.npz"], [f"{d}/a.npz"])], rc=2)

    def test_an_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            Path(d, "a.npz").write_bytes(b"old")
            self.run_build(d, [("s", "cmd", ["x", f"{d}/a.npz"], [f"{d}/a.npz"])])

    def test_an_output_outside_new_stops(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as e, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ["x", f"{e}/a.npz"], [f"{e}/a.npz"])])

    def test_a_missing_output_stops(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.Stop):
            self.run_build(d, [("s", "cmd", ["x", f"{d}/other.npz"], [f"{d}/a.npz"])])


class Main(unittest.TestCase):
    def test_new_must_be_an_order3_dir(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = B.main(["verify", "--inputs", "x", "--new", "/tmp", "--tree", "t", "--tag", "before"])
        self.assertEqual((rc, out.getvalue().startswith("[STOP] ")), (B.EXIT_STOP, True))


class SBatch(unittest.TestCase):
    SRC = (HERE / "eav139_order3.sbatch").read_text()
    CODE = "".join(ln for ln in SRC.splitlines(keepends=True) if not ln.lstrip().startswith("#"))

    def git_blob_sha(self, rev):
        import subprocess
        b = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:3d-unfolding/genie/nuwro_to_flat_5d.C"],
                           capture_output=True, check=True).stdout
        return hashlib.sha256(b).hexdigest()

    def test_syntax(self):
        import subprocess
        filled = self.SRC.replace("__ROOT__", "/pscratch/sd/j/josephrb/eav139-order3-20261213")
        self.assertNotIn("__", "".join(ln for ln in filled.splitlines() if not ln.startswith("#") or ln.startswith("#SBATCH")))
        self.assertEqual(subprocess.run(["bash", "-n"], input=filled.encode()).returncode, 0)

    def test_the_job_name_is_seen_by_the_eav139_fence(self):
        self.assertIn("\n#SBATCH -J eav139_order3\n", self.SRC)
        for line in ("#SBATCH -o __ROOT__/job-%j.out", "#SBATCH -e __ROOT__/job-%j.err", "#SBATCH --licenses=scratch",
                     "#SBATCH --no-requeue"):
            self.assertIn("\n" + line + "\n", self.SRC)
        self.assertNotIn('echo "STOP', self.CODE)          # the fetch greps ^[STOP]
        self.assertIn("\nNEW=__ROOT__\n", self.SRC)

    def test_macro_pins_are_the_git_blobs(self):
        import re
        self.assertIn(f"\nMACRO135_SHA={self.git_blob_sha('2953727fc^')}\n", self.SRC)
        self.assertIn(f"\nMACRO139_SHA={self.git_blob_sha('HEAD')}\n", self.SRC)
        self.assertIn("git -C \"$T\" show 2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C", self.SRC)
        self.assertEqual(len(re.findall(r'\[ "\$got13[59]" = "\$MACRO13[59]_SHA" \]', self.SRC)), 2)

    def test_cnull_compares_both_files_to_the_inputs_refs(self):
        self.assertIn('[ "$(sha256sum cnull_p1.root | cut -c1-64)" = "$REF_P1" ]', self.SRC)
        self.assertIn('[ "$(sha256sum cnull_supp.root | cut -c1-64)" = "$REF_SUPP" ]', self.SRC)
        self.assertLess(self.SRC.index("C-NULL PASS"), self.SRC.index("for i in 1 2 3 4 5 6 7 8"))

    def test_the_job_is_one_debug_node_for_30_min(self):
        for line in ("#SBATCH -q debug", "#SBATCH -N 1", "#SBATCH -t 00:30:00", "#SBATCH -A m3246"):
            self.assertIn(line + "\n", self.SRC)

    def test_the_driver_runs_verify_before_build_verify_after(self):
        i = [self.CODE.index(s) for s in ("--tag before", "\"${DRV[@]}\" build", "--tag after")]
        self.assertEqual(i, sorted(i))

    def test_writes_stay_under_the_job_root(self):
        import re
        for m in re.finditer(r"(?<![0-9&])>\s*\"?([^\s\"|;)]+)", self.CODE):
            tgt = m.group(1)
            if tgt in ("/dev/null", "&1", "&2") or tgt.startswith("&"):
                continue
            self.assertTrue(tgt.startswith("$NEW") or "/" not in tgt, tgt)

if __name__ == "__main__":
    unittest.main(verbosity=1)
