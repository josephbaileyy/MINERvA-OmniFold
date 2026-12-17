#!/usr/bin/env python3
"""Tests of step (iv) T0's code: W1-W3 (STEP4-T0-INTERFACE-SPEC.md §4 tests 1-4, 7 and 8; §9; AMENDMENT-1 §A).
Tests 5 and 6 (the manifest, the witness equality) and test 7's map check are W4/W5's, in fs4-readout's files.
Each class is one numbered test; tests/fs4_t0_mutation.py plants, for each, a defect the named test must catch.

The W1/W2 runs go through the real entry, the real probe, and the bound ``s5p_numerics``/``s5p_nullexp``/
``s5n_pseudo``/``s5e_candidate`` on a synthetic input, with stand-ins for the estimators (test_rounding_mechanism's
``Hist``) and for the driver's refinement module (which imports ROOT). No LightGBM, no ROOT.
Run: python3 -B nd-unfolding/tests/test_fs4_t0.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import types
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
sys.path.insert(0, str(ND / "tests"))
import estimator_stability_probe as esp  # noqa: E402
import fs4_t0_derived as DV  # noqa: E402
import fs4_t0_entry as E  # noqa: E402
import fs4_t0_queue as Q  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import s5e_candidate  # noqa: E402
import s5n_pseudo  # noqa: E402
import test_rounding_mechanism as trm  # noqa: E402

for _m in (E, Q, DV):
    if not Path(_m.__file__).resolve().is_relative_to(ND.resolve()):
        raise SystemExit(f"{_m.__name__} was imported from {_m.__file__}, not this tree's {ND}")
B0 = {"n_estimators": 100, "num_leaves": 8}  # §4.1: the base refine_params (s5n_pseudo.DRIVER_CLASSIFIER_DEFAULTS)
R = {"n_estimators": 400, "num_leaves": 31}  # s5e_candidate.CANDIDATES["R"]
ROOT = "/pscratch/sd/j/josephrb/fs4-20261210b"
PROBE_HEAD = ["estimator_stability_probe.py", "--candidate", "control"]


# ---------------------------------------------------------------------------------------------- the fixture
def refine_stay_positive(feat, signed_w, estimator, device, params, verbose):
    clf = U2D._make_bkg_classifier(estimator, params, device)
    clf.fit(feat, (signed_w > 0).astype(float), np.abs(signed_w))
    g = np.clip(clf.predict_proba(feat)[:, 1], 1e-6, 1 - 1e-6)
    f = 2 * g - 1
    return np.abs(signed_w) * np.clip(f, 0, None), g, float((f < 0).mean())


U2D = types.SimpleNamespace(
    _make_bkg_classifier=lambda est, params, dev: trm.Hist(**{**s5n_pseudo.DRIVER_CLASSIFIER_DEFAULTS, **params}),
    refine_stay_positive=refine_stay_positive)


def write_fixture(d: Path) -> dict:
    """A staged tree (inputs, bank, detector dir) that the bound closure runner accepts: the bank's cv.npz aligns with
    the npz, with s5p_universe's 2801 sentinel rows."""
    rng = np.random.default_rng(11)
    n, ns, nb = 3600, 2801, 500
    gen, reco, meas, br = trm.lattice(rng, n), trm.lattice(rng, n), trm.lattice(rng, 300), trm.lattice(rng, nb)
    pt = np.ones(n, bool)
    pt[:ns] = False
    gen_npz, gen_bank = gen.copy(), gen.copy()
    gen_npz[:ns], gen_bank[:ns] = -9999.0, np.nan
    st = {"npz": d / "stage/inputs/of_inputs_5d.npz", "bkg": d / "stage/inputs/bkg_dump.npz", "bank": d / "stage/bank",
          "detector_dir": d / "stage/bank_detector"}
    for k in ("bank", "detector_dir"):
        st[k].mkdir(parents=True)
    st["npz"].parent.mkdir(parents=True)
    np.savez(st["npz"], MCgen=gen_npz, MCreco=reco, measured=meas, pass_reco=np.ones(n, bool), pass_truth=pt,
             w_truth=np.full(n, 0.5), w_reco=np.full(n, 0.5), measured_weights=np.ones(300),
             denom_nd=np.full([2] * 5, 40.0), flux=np.ones(2), data_pot=np.array(1.0), n_nucleons=np.array(1.0),
             nedges=np.array(5), **{f"edges_{i}": e for i, e in enumerate(trm.EDGES)})
    np.savez(st["bkg"], bkg_reco=br, bkg_w=np.full(nb, 0.2), bkg_nd=np.zeros([2] * 5),
             meta=json.dumps({"npz_sha256": s5n_pseudo.sha256_path(st["npz"])}))
    np.savez(st["bank"] / "cv.npz", MCgen=gen_bank, MCreco=reco, pass_reco=np.ones(n, bool), pass_truth=pt,
             measured=meas, bkg_cols=br)
    for name in ("Flux_0_wr.npy", "MaRES_0_bkgw.npy", "GEANT_Neutron_0_bkgw.npy"):  # listed by the globs, never opened
        np.save(st["bank"] / name, np.ones(3))
    (d / "orig").mkdir()
    np.save(d / "orig" / "x.npy", np.ones(3))
    (d / "hyp.json").write_text(json.dumps({"schema": "s5p-coarse-ratio/1", "label": "t",
                                            "coarse_edges": [[0.0, 1.0]] * 5, "rho": [1.0]}))
    (d / "ratio.json").write_text(json.dumps({"schema": "test"}))
    # a generator F null, as the committed ones: its rho_npz under an original root, with a staged copy
    rho = np.full(32, 1.25)
    np.savez(d / "orig" / "rho-g-F.npz", rho=rho)
    (d / "stage/ratios").mkdir(parents=True)
    np.savez(d / "stage/ratios" / "rho-g-F.npz", rho=rho)
    rho_sha = s5n_pseudo.sha256_path(d / "orig" / "rho-g-F.npz")
    (d / "hyp-F.json").write_text(json.dumps({
        "schema": "s5p-fine-ratio/1", "label": "t F", "fine_edges": [e.tolist() for e in trm.EDGES],
        "coarse_edges": [[0.0, 1.0]] * 5, "rho_npz": {"path": str(d / "orig" / "rho-g-F.npz"), "sha256": rho_sha}}))
    staged = {k: str(v) for k, v in st.items()}
    staged["forbid"] = [str(d / "orig")]
    staged["ratios_root"] = str(d / "stage/ratios")
    staged["ratios"] = {str(d / "orig" / "rho-g-F.npz"): (str(d / "stage/ratios" / "rho-g-F.npz"), rho_sha)}
    staged["sha"] = (s5n_pseudo.sha256_path(st["npz"]), s5n_pseudo.sha256_path(st["bkg"]))
    return staged


def inputs_args(st):
    return ["--npz", st["npz"], "--bkg", st["bkg"], "--expect-npz-sha256", st["sha"][0],
            "--expect-bkg-sha256", st["sha"][1]]


def stability_argv(st, d, tag, out, pair="-:1", **over):
    a = inputs_args(st) + ["--config", "R", "--iters", "2", "--threads", "1", "--construction", "pseudo", "--truth",
                           "nominal", "--amplitude", "0.0", "--eavail-ratio", str(d / "ratio.json"), "--pseudo-seed",
                           str(esp.STABILITY_PSEUDO_SEED), f"--pairs={pair}", "--tag", tag, "--out", str(out)]
    for k, v in over.items():
        a[a.index(k) + 1] = v
    return PROBE_HEAD + ["stability", "--"] + a


def closure_argv(st, d, tag, out, **over):
    a = inputs_args(st) + ["--config", "R", "--iters", "2", "--threads", "1", "--bank", st["bank"], "--detector-dir",
                           st["detector_dir"], "--hypothesis", str(d / "hyp.json"), "--pseudo-seeds",
                           f"{esp.CLOSURE_SEED}:{esp.CLOSURE_SEED}", "--no-nuisance", "--expectation",
                           "--mc-fraction", "half", "--tag", tag, "--out", str(out)]
    for k, v in over.items():
        a[a.index(k) + 1] = v
    return PROBE_HEAD + ["closure", "--"] + a


def c3_argv(st, cand, out, seed=800000):
    return ["s5e_candidate.py", "--candidate", cand, "--"] + inputs_args(st) + [
        "--bkg-mode", "negweight-refined", "--truth", "nominal", "--amplitude", "0.0", "--pseudo-seeds",
        f"{seed}:{seed}", "--threads", "1", "--out", str(out)]


@contextlib.contextmanager
def standins(staged):
    """The stand-ins, and every module name the bound installers rebind, restored after."""
    names = [(onc, "make_estimators"), (s5n_pseudo, "load_u2d"), (s5n_pseudo, "refine_params"),
             (s5n_pseudo, "code_digests"), (s5n_pseudo, "truth_weight"), (E, "roots")]
    saved = [(m, k, getattr(m, k)) for m, k in names]
    onc.make_estimators = trm.standin_estimators
    s5n_pseudo.load_u2d = lambda: U2D
    E.roots = lambda repo: staged
    try:
        yield
    finally:
        for m, k, v in saved:
            setattr(m, k, v)


def run_entry(staged, argv):
    """(rc, stderr) of one entry invocation, its rebindings restored after. An exception the entry lets escape (a
    write refusal raised inside the bound runner exits the real process nonzero) is recorded as rc "raised", with
    its traceback in stderr, so that the class fixture survives it and each test fails under its own name."""
    err = io.StringIO()
    with standins(staged), contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        try:
            rc = E.main(argv)
        except SystemExit as exc:
            rc = exc.code
        except Exception:
            traceback.print_exc()
            rc = "raised"
    return rc, err.getvalue()


def products(out: Path):
    got = []
    for p in sorted(Path(out).rglob("*.npz")):
        with np.load(p, allow_pickle=False) as z:
            got.append(({k: np.asarray(z[k]) for k in z.files if k != "meta"}, json.loads(str(z["meta"]))))
    return got


class Runs(unittest.TestCase):
    """One fixture per class; every entry run once, shared by the tests."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name)
        cls.st = st = write_fixture(d)
        runs = {
            "S_B0": ["--install", "B0", "--"] + stability_argv(st, d, "fs4_T0B0", d / "runs/T0B0/stability"),
            "S_R": ["--install", "R", "--"] + stability_argv(st, d, "fs4_T0R_w_S", d / "runs/T0R/witness/S"),
            "C3_B0": ["--install", "B0", "--"] + c3_argv(st, "B0", d / "runs/T0B0/c3"),
            "C3_R": ["--install", "R", "--"] + c3_argv(st, "R", d / "runs/T0R/witness/C3"),
            "E_bkg_R": ["--install", "R", "--"] + closure_argv(st, d, "fs4_T0R_w_B_nominal", d / "runs/T0R/witness/B"),
            "E_bkg_B0": ["--install", "B0", "--"] + closure_argv(st, d, "fs4_T0B0_nominal", d / "runs/T0B0/closure/nominal"),
            "E_sig_R": ["--install", "R", "--signal-only", "--"] + closure_argv(st, d, "fs4_T0R_esig", d / "runs/T0R/esig"),
            "E_sig_B0": ["--install", "B0", "--signal-only", "--"] + closure_argv(st, d, "fs4_T0B0_esig", d / "runs/T0B0/esig"),
        }
        cls.rc = {k: run_entry(st, v) for k, v in runs.items()}
        cls.out = {k: Path(v[v.index("--out") + 1]) for k, v in runs.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def one(self, key):
        got = products(self.out[key])
        self.assertEqual(len(got), 1, f"{key}: {self.rc[key]}")
        return got[0]


# --------------------------------------------------------------------------------------------- 1. the B0 install
class T1Install(Runs):
    def test_every_run_wrote_one_product(self):
        self.assertEqual({k: v[0] for k, v in self.rc.items()}, {k: 0 for k in self.rc}, self.rc)

    def test_the_cell_factor_and_every_refinement_fit_are_the_install(self):
        for key, want, params in (("S_B0", "B0", B0), ("S_R", "R", R), ("C3_B0", "B0", B0), ("C3_R", "R", R),
                                  ("E_bkg_R", "R", R), ("E_bkg_B0", "B0", B0)):
            with self.subTest(key=key):
                _, m = self.one(key)
                self.assertEqual(m["code_sha256"]["candidate"], want)
                self.assertEqual(m["code_sha256"]["candidate_refine_override"], {} if want == "B0" else R)
                self.assertEqual((m["fs4"]["install"], m["fs4"]["install_calls"]), (want, 1))
                fits = m["fs4"]["refine_fits"]
                self.assertEqual(len(fits), 1, "one refinement classifier per background-inclusive unfold")
                for f in fits:
                    self.assertEqual({k: f[k] for k in params}, params)
                self.assertEqual({k: m["refinement"]["classifier_params"][k] for k in params}, params)

    def test_the_trap_config_still_reads_r_under_b0(self):
        """The B factor is code_sha256.candidate; a product's config is R in both cells (argparse requires it)."""
        for key in ("S_B0", "E_bkg_B0"):
            self.assertEqual(self.one(key)[1]["config"], "R")

    def test_a_config_other_than_r_is_refused_before_any_build(self):
        d, st = self.d, self.st
        seen = []
        orig = s5n_pseudo.build_pseudo
        s5n_pseudo.build_pseudo = lambda *a, **k: seen.append(1) or orig(*a, **k)
        try:
            for argv in (stability_argv(st, d, "x", d / "refused", **{"--config": "B0"}),
                         closure_argv(st, d, "x", d / "refused", **{"--config": "B0"})):
                rc, err = run_entry(st, ["--install", "B0", "--"] + argv)
                self.assertEqual(rc, 2, err)
        finally:
            s5n_pseudo.build_pseudo = orig
        self.assertEqual(seen, [])
        self.assertFalse((d / "refused").exists())

    def test_a_write_without_the_rebound_install_refuses(self):
        import estimator_stability_probe as probe
        d, st = self.d, self.st
        saved = probe.main

        def writes_without_install(rest):  # a checked parse first: the install is the only guard left to refuse
            import argparse
            ap = argparse.ArgumentParser()
            ap.add_argument("--npz")
            ap.add_argument("--bkg")
            ap.parse_args(["--npz", st["npz"], "--bkg", st["bkg"]])
            return s5n_pseudo.write_product(d / "noinstall" / "x.npz", {"x": np.zeros(1)}, {})

        probe.main = writes_without_install
        try:
            with standins(st), self.assertRaisesRegex(RuntimeError, "install ran 0 times"):
                E.run(["--install", "B0", "--"] + stability_argv(st, d, "x", d / "noinstall"), REPO)
        finally:
            probe.main = saved
        self.assertFalse((d / "noinstall" / "x.npz").exists())

    def test_a_second_install_refuses(self):
        st = self.st
        with standins(st):
            names = [(s5e_candidate, "install"), (s5n_pseudo, "write_product")]
            saved = [(m, k, getattr(m, k)) for m, k in names]
            import estimator_stability_probe as probe
            pm = probe.main

            def twice(rest):
                s5e_candidate.install("R")
                s5e_candidate.install("R")
                return 0
            probe.main = twice
            try:
                with self.assertRaisesRegex(RuntimeError, "more than once"):
                    E.run(["--install", "B0", "--"] + stability_argv(st, self.d, "x", self.d / "twice"), REPO)
            finally:
                probe.main = pm
                for m, k, v in saved:
                    setattr(m, k, v)

    def test_the_entry_forms_are_refused(self):
        st, d = self.st, self.d
        bad = [["--install", "B1", "--"] + stability_argv(st, d, "x", d / "f"),
               ["--install", "B0", "--signal-only", "--"] + stability_argv(st, d, "x", d / "f"),
               ["--install", "B0", "--"] + c3_argv(st, "R", d / "f"),
               ["--install", "B0", "--signal-only", "--"] + c3_argv(st, "B0", d / "f"),
               ["--install", "B0", "--", "s5n_pseudo.py"] + c3_argv(st, "B0", d / "f")[4:],
               ["--install", "B0", "--", "estimator_stability_probe.py", "--candidate", "B2", "stability", "--"]]
        for argv in bad:
            with self.subTest(argv=argv[:6]):
                self.assertEqual(run_entry(st, argv)[0], 2)
        self.assertFalse((d / "f").exists())


# ------------------------------------------------------------------------------------ 2. the signal-only closure
class T2SignalOnly(Runs):
    def test_e_sig_is_signal_only_with_no_refinement(self):
        for key in ("E_sig_R", "E_sig_B0"):
            with self.subTest(key=key):
                _, m = self.one(key)
                self.assertIs(m["fs4"]["signal_only"], True)
                self.assertEqual(m["experiment"]["pseudo_background_events"], 0.0)
                self.assertIs(m["refinement"]["ran"], False)
                self.assertEqual(m["refinement"]["n_template_rows"], 0)
                self.assertEqual(m["fs4"]["refine_fits"], [])

    def test_e_bkg_has_its_background(self):
        for key in ("E_bkg_R", "E_bkg_B0"):
            _, m = self.one(key)
            self.assertIs(m["fs4"]["signal_only"], False)
            self.assertGreater(m["experiment"]["pseudo_background_events"], 0.0)
            self.assertIs(m["refinement"]["ran"], True)

    def test_p4_e_sig_b0_equals_e_sig_r_array_for_array(self):
        (a, _), (b, _) = self.one("E_sig_B0"), self.one("E_sig_R")
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            np.testing.assert_array_equal(a[k], b[k])

    def fake_closure(self, body):
        """E.run on a closure row whose runner is ``body`` (after a real parse and the rebound install)."""
        import argparse
        import estimator_stability_probe as probe
        st, d = self.st, self.d
        pm = probe.main

        def main(rest):
            ap = argparse.ArgumentParser()
            for o in ("--npz", "--bkg", "--bank", "--detector-dir"):
                ap.add_argument(o)
            ap.parse_args(["--npz", st["npz"], "--bkg", st["bkg"], "--bank", st["bank"], "--detector-dir",
                           st["detector_dir"]])
            s5e_candidate.install("R")
            return body()
        probe.main = main
        try:
            with standins(st):
                return E.run(["--install", "R", "--signal-only", "--"] + closure_argv(st, d, "x", d / "fake"), REPO)
        finally:
            probe.main = pm

    def test_signal_only_outside_the_expectation_branch_refuses(self):
        def body():
            s5n_pseudo.build_pseudo({}, {}, "hypothesis", 1.0, 1, 1, None)
            return 0
        with self.assertRaisesRegex(RuntimeError, "expectation branch only"):
            self.fake_closure(body)

    def test_each_signal_only_condition_refuses_alone(self):
        good = {"experiment": {"pseudo_background_events": 0.0}, "refinement": {"ran": False, "n_template_rows": 0}}
        self.assertEqual(E.signal_only_problems(1, good), [])
        cases = {"builds": (2, good),
                 "background": (1, {**good, "experiment": {"pseudo_background_events": 1.0}}),
                 "ran": (1, {**good, "refinement": {"ran": True, "n_template_rows": 0}}),
                 "template rows": (1, {**good, "refinement": {"ran": False, "n_template_rows": 2}})}
        for case, (builds, meta) in cases.items():
            with self.subTest(case=case):
                self.assertEqual(len(E.signal_only_problems(builds, meta)), 1, case)

    def test_a_signal_only_product_with_background_refuses(self):
        def body():
            return s5n_pseudo.write_product(self.d / "fake" / "x.npz", {"x": np.zeros(1)},
                                            {"experiment": {"pseudo_background_events": 5.0},
                                             "refinement": {"ran": True, "n_template_rows": 3}})
        with self.assertRaisesRegex(RuntimeError, "signal-only closure must build once"):
            self.fake_closure(body)
        self.assertFalse((self.d / "fake" / "x.npz").exists())


# ------------------------------------------------------------------------------------------------- 3. the paths
def forbidden_strings() -> list[str]:
    """The originals no step (iv) file may name, built from the bound files' own lines (no literal copy here)."""
    rel = json.loads((REPO / E.RELOCATION).read_text())
    out = {rel["bank"][0], rel["detector_dir"][0], os.path.dirname(rel["detector_dir"][0])}
    for line in (REPO / E.FDSTAB_QUEUE).read_text().splitlines():
        cols = line.split("\t")
        for opt in ("--npz", "--bkg", "--bank", "--detector-dir"):
            if opt in cols:
                v = cols[cols.index(opt) + 1]
                out |= {v, os.path.dirname(v)}
    out |= {os.path.basename(p.rstrip("/")) for p in list(out) if "bank_sweep" in p or p.endswith("-20260926")}
    return sorted(out)


STEP4_FILES_MIN = ("nd-unfolding/fs4_t0_entry.py", "nd-unfolding/fs4_t0_queue.py", "nd-unfolding/sbatch_fs4_t0.sh",
                   "nd-unfolding/tests/test_fs4_t0.py", "nd-unfolding/tests/fs4_t0_derived.py",
                   "nd-unfolding/tests/fs4_t0_mutation.py")


def step4_files() -> list[Path]:
    got = set()
    for pat in ("nd-unfolding/fs4_*", "nd-unfolding/sbatch_fs4_*", "nd-unfolding/tests/*fs4_*"):
        got |= {p for p in REPO.glob(pat) if p.is_file() and "__pycache__" not in p.parts}
    return sorted(got)


class T3Paths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.q = Path(cls.tmp.name) / "q"
        Q.write(Q.build(REPO, ROOT), cls.q)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_forbidden_strings_are_built_from_the_bound_files(self):
        f = forbidden_strings()
        self.assertGreaterEqual(len(f), 6)
        self.assertTrue(all(s.startswith("/pscratch/") for s in f if s.startswith("/")))

    def test_no_step4_file_or_generated_queue_names_an_original(self):
        files = step4_files()
        for need in STEP4_FILES_MIN:
            self.assertIn(REPO / need, files, f"{need} is a step (iv) file")
        files += sorted(self.q.glob("*.tsv"))
        bad = [(str(p), s) for p in files for s in forbidden_strings() if s in p.read_text(errors="replace")]
        self.assertEqual(bad, [])

    def test_every_generated_row_names_the_staged_paths(self):
        st = E.roots(REPO)
        for line in (self.q / "queue.tsv").read_text().splitlines() + (self.q / "truth-control.tsv").read_text().splitlines():
            cols = line.split("\t")
            with self.subTest(row=cols[0]):
                self.assertEqual(cols[cols.index("--npz") + 1], st["npz"])
                self.assertEqual(cols[cols.index("--bkg") + 1], st["bkg"])
                if "--bank" in cols:
                    self.assertEqual(cols[cols.index("--bank") + 1], st["bank"])
                    self.assertEqual(cols[cols.index("--detector-dir") + 1], st["detector_dir"])

    def test_the_forbidden_roots_are_the_bound_records_originals_and_their_parents(self):
        rel = json.loads((REPO / E.RELOCATION).read_text())
        text = (REPO / E.FDSTAB_QUEUE).read_text()
        det = rel["detector_dir"][0].rstrip("/")
        want = {rel["bank"][0].rstrip("/"), det, os.path.dirname(det)}
        for o in ("npz", "bkg"):
            vals = set(re.findall(rf"\t--{o}\t([^\t\n]+)", text))
            self.assertEqual(len(vals), 1, o)
            v = vals.pop()
            want |= {v, os.path.dirname(v)}
        self.assertEqual(set(E.roots(REPO)["forbid"]), want)

    def test_the_forbidden_list_fails_closed(self):
        rel = {"bank": ["/a/b/bank", "/s/bank"], "detector_dir": ["/a/c/det", "/s/det"]}
        ok = "x\t1\tp.py\t--npz\t/a/n/x.npz\t--bkg\t/a/k/y.npz\n"
        self.assertIn("/a/n", E.forbidden(rel, ok))
        for case, text in (("no --bkg", "x\t1\tp.py\t--npz\t/a/n/x.npz\n"),
                           ("two --npz", ok + "y\t1\tp.py\t--npz\t/a/m/x.npz\t--bkg\t/a/k/y.npz\n"),
                           ("relative", "x\t1\tp.py\t--npz\tn/x.npz\t--bkg\t/a/k/y.npz\n")):
            with self.subTest(case=case), self.assertRaises(E.Refusal):
                E.forbidden(rel, text)

    def hook_tree(self, name):
        d = Path(self.tmp.name) / name
        (d / "orig").mkdir(parents=True)
        (d / "ok").mkdir()
        (d / "orig" / "x").write_text("x")
        st = {"opened": set(), "forbidden": []}
        staged = {"forbid": [str(d / "orig")], "bank": str(d / "ok"), "detector_dir": str(d / "ok")}
        return d, st, E.audit_hook(staged, st)

    def test_the_hook_refuses_a_symlink_into_an_original_root(self):
        d, st, hook = self.hook_tree("hs")
        (d / "link").symlink_to(d / "orig")
        with self.assertRaises(PermissionError):
            hook("open", (str(d / "link" / "x"), "r", 0))
        hook("open", (str(d / "ok" / "y"), "r", 0))
        self.assertEqual(st["opened"], {str(d / "ok" / "y")})

    def test_the_hook_refuses_a_listing_by_descriptor_of_an_original_root(self):
        d, st, hook = self.hook_tree("hd")
        for name, refused in (("orig", True), ("ok", False)):
            fd = os.open(d / name, os.O_RDONLY)
            try:
                if refused:
                    with self.assertRaises(PermissionError):
                        hook("os.listdir", (fd,))
                else:
                    hook("os.listdir", (fd,))
            finally:
                os.close(fd)

    def audited_truth_control(self, name, body):
        d = Path(self.tmp.name)
        st = write_fixture(d / name)
        import estimator_stability_probe as probe
        pm, seen = probe.main, {}

        def tc(rest):
            seen["rest"] = rest
            return body(st, d / name)
        probe.main = tc
        try:
            with standins(st):
                rc = E.main(["--audit-only", str(d / f"{name}.json"), "--", "estimator_stability_probe.py",
                             "truth-control", "--queue", "q.tsv"])
        finally:
            probe.main = pm
        return st, rc, seen, json.loads((d / f"{name}.json").read_text())

    def test_the_truth_control_runs_under_the_audit_hook(self):
        st, rc, seen, rec = self.audited_truth_control("ta", lambda st, d: np.load(st["bank"] + "/cv.npz") and 0)
        self.assertEqual((rc, seen["rest"], rec["forbidden"]), (0, ["truth-control", "--queue", "q.tsv"], []))
        self.assertIn(st["bank"] + "/cv.npz", rec["opened"])

    def test_the_truth_control_refuses_an_original(self):
        def body(st, d):
            np.load(str(d / "orig" / "x.npy"))
            return 0
        with self.assertRaises(PermissionError):
            self.audited_truth_control("tb", body)
        rec = json.loads((Path(self.tmp.name) / "tb.json").read_text())
        self.assertTrue(rec["forbidden"])

    def test_the_entry_refuses_an_original_input_or_bank(self):
        d = Path(self.tmp.name)
        st = write_fixture(d / "fx")
        for argv in (stability_argv(st, d, "x", d / "o1", **{"--npz": str(d / "fx/orig/x.npy")}),
                     closure_argv(st, d, "x", d / "o2", **{"--bank": str(d / "fx/orig")})):
            rc, err = run_entry(st, ["--install", "R", "--"] + argv)
            self.assertEqual(rc, 2, err)
            self.assertIn("staged", err)

    def test_the_audit_hook_refuses_an_open_under_an_original_root(self):
        d = Path(self.tmp.name)
        st = write_fixture(d / "fh")
        import estimator_stability_probe as probe
        pm = probe.main

        def opens_original(rest):
            import argparse
            ap = argparse.ArgumentParser()
            ap.add_argument("--npz")
            ap.add_argument("--bkg")
            ap.parse_args(["--npz", st["npz"], "--bkg", st["bkg"]])
            s5e_candidate.install("R")
            np.load(str(d / "fh/orig/x.npy"))
            return 0
        probe.main = opens_original
        try:
            with standins(st), self.assertRaises(PermissionError):
                E.run(["--install", "R", "--"] + stability_argv(st, d, "x", d / "o3"), REPO)
        finally:
            probe.main = pm


# ------------------------------------------------------------------------------------------------- 4. the queue
def opt(cols, name):
    return cols[cols.index(name) + 1]


ALLOWED = {"--npz", "--bkg", "--bank", "--detector-dir", "--tag", "--out"}  # §2.3, plus the split columns below


class T4Queue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.q = Path(cls.tmp.name) / "q"
        cls.summary = Q.write(Q.build(REPO, ROOT), cls.q)
        cls.rows = [l.split("\t") for l in (cls.q / "queue.tsv").read_text().splitlines()]
        cls.prod = [l.split("\t") for l in (cls.q / "products.tsv").read_text().splitlines()]
        cls.fd = Q.read_rows(REPO / E.FDSTAB_QUEUE)
        cls.s5e = Q.read_rows(REPO / Q.S5E_TASKS)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_committed_queue_sums_are_this_generators_output_at_the_gos_root(self):
        self.assertEqual(ROOT, Q.ROOT)
        self.assertEqual((ND / Q.SUMS).read_text(), Q.sums(self.q, self.summary["files"]))

    def test_the_counts(self):
        """117 unfolds: (T0,B0) S 52, B 18, C3 40, E_sig 1; (T0,R) E_sig 1 and 5 witnesses (B's is E_bkg^R)."""
        from collections import Counter
        self.assertEqual(len(self.rows), 117)
        self.assertTrue(all(r[1] == "1" for r in self.rows), "one unfold per row")
        c = Counter((p[0], p[1]) for p in self.prod)
        self.assertEqual(c, Counter({("T0B0", "S"): 52, ("T0B0", "B"): 18, ("T0B0", "C3"): 40, ("T0B0", "E"): 1,
                                     ("T0R", "E"): 1, ("T0R", "S"): 2, ("T0R", "B"): 1, ("T0R", "C3"): 2}))
        self.assertEqual(sorted(p[4] for p in self.prod), sorted(r[0] for r in self.rows), "one product per row")
        self.assertEqual(len({p[5] for p in self.prod}), 117, "no two rows write one path")

    def test_the_smoke_is_its_sixteen_rows_first(self):
        """§5's and AMENDMENT-1's 8, then (the T0 fix) the first row of each input class those 8 do not run: the J
        null at each alternative truth kind, and the F null alone and at each of its two alternative kinds."""
        smoke = [l.split("\t")[0] for l in (self.q / "smoke.tsv").read_text().splitlines()]
        self.assertEqual(smoke, [r[0] for r in self.rows[:16]])
        self.assertEqual(sorted(smoke[:8]), sorted([
            "fs4_T0R_w_stability_j1", "fs4_T0R_w_stability_j4", "fs4_T0R_w_B_nominal", "fs4_T0R_w_C3_s800000",
            "fs4_T0R_w_C3_s800004", "fs4_T0R_E_sig", "fs4_T0B0_E_sig", "fs4_T0B0_stability_j01"]))
        self.assertEqual(smoke[8:], [f"fs4_T0B0_B_{n}" for n in
                                     ("W1", "W2", "q3", "closure_nuwro", "A7_genie_cv", "P2r", "P1g", "P2g")])

    def test_the_smoke_is_one_round_on_its_two_nodes(self):
        smoke = [l.split("\t")[0] for l in (self.q / "smoke.tsv").read_text().splitlines()]
        whole = {r[0]: r for r in self.rows}
        got = []
        for k in range(Q.SMOKE_NODES):
            lines = (self.q / f"smoke-{Q.SMOKE_NODES}-{k}.tsv").read_text().splitlines()
            self.assertLessEqual(len(lines), 8, f"node {k}: at most one row per lane")
            for l in lines:
                self.assertEqual(l.split("\t"), whole[l.split("\t")[0]], "a smoke shard row is its queue row")
            got += [l.split("\t")[0] for l in lines]
        self.assertEqual(Q.SMOKE_NODES, 2)
        self.assertEqual(sorted(got), sorted(smoke))
        self.assertEqual(len(got), len(set(got)))

    def test_the_shards_are_disjoint_and_their_union_is_the_rest(self):
        """For the ruled 8 nodes and the one-node fallback; no other shard file."""
        self.assertEqual(Q.NODE_SETS, (8, 1))
        self.assertEqual(sorted(p.name for p in self.q.glob("*shard-*.tsv")) + sorted(p.name for p in self.q.glob("smoke-*.tsv")),
                         sorted([f"shard-8-{k}.tsv" for k in range(8)] + ["shard-1-0.tsv"]) + ["smoke-2-0.tsv", "smoke-2-1.tsv"])
        whole = {r[0]: r for r in self.rows}
        for n in Q.NODE_SETS:
            ids = [l.split("\t")[0] for k in range(n) for l in (self.q / f"shard-{n}-{k}.tsv").read_text().splitlines()]
            self.assertEqual(len(ids), len(set(ids)), n)
            self.assertEqual(sorted(ids), sorted(r[0] for r in self.rows[16:]), n)
            for k in range(n):
                for l in (self.q / f"shard-{n}-{k}.tsv").read_text().splitlines():
                    self.assertEqual(l.split("\t"), whole[l.split("\t")[0]], "a shard row is its queue row")

    def source_of(self, row, prod):
        cell, fam, name = prod[0], prod[1], prod[2]
        tail = row[3:]
        sep = tail.index("--")
        head, inner = tail[:sep], tail[sep + 1:]
        if fam == "C3":
            seed = int(name[1:])
            return head, inner, self.s5e[f"aN_s{seed - (seed - 800000) % 5}"][1:]
        if fam in ("B", "E"):
            return head, inner, self.fd[f"stab_control_closure_{'nominal' if fam == 'E' else name}"][2:]
        j = "-" if name == "base" else name[1:]
        src = next(r for k, r in self.fd.items() if k.startswith("stab_control_stability_") and f"-:{j}" in Q.source_pairs(r))
        return head, inner, src[2:]

    def test_every_row_is_its_source_outside_the_allowed_columns(self):
        st = E.roots(REPO)
        by_id = {p[4]: p for p in self.prod}
        for row in self.rows:
            prod = by_id[row[0]]
            head, inner, src = self.source_of(row, prod)
            with self.subTest(row=row[0]):
                self.assertEqual(row[2], "fs4_t0_entry.py")
                self.assertEqual(head[:2], ["--install", "B0" if prod[0] == "T0B0" else "R"])
                self.assertEqual(head[2:], ["--signal-only"] if prod[1] == "E" else [])
                src_entry_end = src.index("--") + 1
                ent, sargs = inner[:src_entry_end], inner[src_entry_end:]
                if prod[1] == "C3":
                    self.assertEqual(ent, ["s5e_candidate.py", "--candidate", "B0" if prod[0] == "T0B0" else "R", "--"])
                else:
                    self.assertEqual(ent, src[:src_entry_end])
                want = src[src_entry_end:]
                self.assertEqual(len(sargs), len(want), "no column added or dropped")
                for i, (a, b) in enumerate(zip(sargs, want)):
                    if a == b:
                        continue
                    if a.startswith("--pairs=") and b.startswith("--pairs="):
                        self.assertEqual(len(Q.source_pairs([a])), 1)
                        self.assertIn(Q.source_pairs([a])[0], Q.source_pairs([b]))
                        continue
                    name = sargs[i - 1]
                    if name == "--pseudo-seeds" and prod[1] == "C3":
                        lo, hi = (int(v) for v in b.split(":"))
                        s = int(a.split(":")[0])
                        self.assertEqual(a, f"{s}:{s}")
                        self.assertTrue(lo <= s <= hi)
                        continue
                    self.assertIn(name, ALLOWED, f"column {name} changed: {b} -> {a}")
                for k in ("--npz", "--bkg") + (("--bank", "--detector-dir") if "--bank" in sargs else ()):
                    self.assertEqual(opt(sargs, k), st[{"--npz": "npz", "--bkg": "bkg", "--bank": "bank",
                                                        "--detector-dir": "detector_dir"}[k]])
                self.assertTrue(opt(sargs, "--out").startswith(ROOT + "/runs/"))

    def test_the_splits_cover_their_sources_exactly(self):
        """AMENDMENT-1 §A(1): each split row holds ONE of its source's pairs/seeds, and the union is the source's set."""
        got_pairs, got_seeds = {}, {}
        for row, p in zip(self.rows, [{x[4]: x for x in self.prod}[r[0]] for r in self.rows]):
            if p[0] != "T0B0":
                continue
            if p[1] == "S":
                got_pairs.setdefault(Q.source_pairs(row)[0], []).append(row[0])
            if p[1] == "C3":
                got_seeds.setdefault(opt(row, "--pseudo-seeds"), []).append(row[0])
        want_pairs = [x for i in range(14) for x in Q.source_pairs(self.fd[f"stab_control_stability_{i:02d}"])]
        self.assertEqual(sorted(got_pairs), sorted(want_pairs))
        self.assertTrue(all(len(v) == 1 for v in got_pairs.values()))
        want_seeds = []
        for sid in Q.C3_SOURCES:
            lo, hi = (int(v) for v in opt(self.s5e[sid], "--pseudo-seeds").split(":"))
            want_seeds += [f"{s}:{s}" for s in range(lo, hi + 1)]
        self.assertEqual(sorted(got_seeds), sorted(want_seeds))
        self.assertTrue(all(len(v) == 1 for v in got_seeds.values()))

    def test_e_bkg_rows_are_bs_nominal_row(self):
        """E_bkg^R and both E_sig are the (T0,B0) B nominal row outside the install, --signal-only, --tag and --out."""
        def core(r):
            inner = r[r.index("--") + 1:]
            return [x for i, x in enumerate(inner) if x not in ("--tag", "--out") and inner[i - 1] not in ("--tag", "--out")]
        by = {r[0]: r for r in self.rows}
        for tid in ("fs4_T0R_w_B_nominal", "fs4_T0B0_E_sig", "fs4_T0R_E_sig"):
            self.assertEqual(core(by[tid]), core(by["fs4_T0B0_B_nominal"]), tid)

    def test_the_products_and_the_reused_paths(self):
        by = {p[4]: p for p in self.prod}
        self.assertEqual(by["fs4_T0R_w_C3_s800004"][6].rsplit("/", 1)[1], "nominal_a0_s800004.npz")
        self.assertEqual(by["fs4_T0B0_stability_base"][5], "runs/T0B0/stability/fs4_T0B0_b-_j-.npz")
        self.assertEqual(by["fs4_T0B0_B_closure_nuwro"][5],
                         "runs/T0B0/closure/closure_nuwro/fs4_T0B0_closure_nuwro_s991000.npz")
        roles = {p[4]: p[3] for p in self.prod if p[3]}
        self.assertEqual(roles["fs4_T0R_w_B_nominal"], "witness;E_bkg")
        self.assertEqual(roles["fs4_T0B0_B_nominal"], "E_bkg")
        self.assertEqual(sorted(k for k, v in roles.items() if v == "E_sig"), ["fs4_T0B0_E_sig", "fs4_T0R_E_sig"])
        self.assertEqual(sum(1 for p in self.prod if p[6]), 5, "the five witnesses name their reused products")
        stab = [p[5] for p in self.prod if p[0] == "T0B0" and p[1] == "S"]
        self.assertTrue(all(p.startswith("runs/T0B0/stability/") for p in stab))
        self.assertFalse(any(p[5].startswith("runs/T0B0/stability/") for p in self.prod if p[1] != "S" or p[0] != "T0B0"))

    def test_the_truth_control_line_is_the_bound_closure_nuwro_row_at_the_staged_paths(self):
        tc = (self.q / "truth-control.tsv").read_text().splitlines()
        self.assertEqual(len(tc), 1)
        a, b = tc[0].split("\t"), self.fd[esp.TRUTH_CONTROL_TASK]
        self.assertEqual(a[0], esp.TRUTH_CONTROL_TASK)
        diff = [(b[i - 1], x) for i, (x, y) in enumerate(zip(a, b)) if x != y]
        self.assertEqual(len(a), len(b))
        self.assertEqual(sorted(n for n, _ in diff), ["--bank", "--bkg", "--detector-dir", "--npz", "--out"])


# --------------------------------------------------------------------------------------- 7. the opened-file witness
class T7Opened(Runs):
    def test_the_closures_record_what_they_opened_under_the_staged_roots(self):
        for key in ("E_bkg_R", "E_bkg_B0", "E_sig_R", "E_sig_B0"):
            _, m = self.one(key)
            self.assertEqual(m["fs4"]["opened"], [str(Path(self.st["bank"]) / "cv.npz")], key)
            self.assertEqual(m["fs4"]["opened_roots"], {"bank": self.st["bank"], "detector_dir": self.st["detector_dir"],
                                                        "ratios": self.st["ratios_root"]})

    def test_the_globs_list_but_do_not_open_the_unpinned_kinds(self):
        _, m = self.one("E_bkg_R")
        self.assertFalse(any("GEANT_" in p or "MaRES" in p or "Flux_" in p for p in m["fs4"]["opened"]))

    def test_the_other_rows_open_nothing_under_the_roots(self):
        for key in ("S_B0", "S_R", "C3_B0", "C3_R"):
            self.assertEqual(self.one(key)[1]["fs4"]["opened"], [], key)


class T7FineRatios(unittest.TestCase):
    """The T0 fix: a closure at a generator F null reads its rho_npz from the staged copy (ratio-relocation.json), held
    to the hypothesis file's sha256; without a staged copy it refuses, and the bound loader alone opens the original,
    which the hook refuses (job 62963719's six failures, reproduced on the committed F nulls' schema)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name)
        cls.st = st = write_fixture(d)
        cls.argv = lambda tag: ["--install", "B0", "--"] + closure_argv(st, d, tag, d / "runs" / tag,
                                                                      **{"--hypothesis": str(d / "hyp-F.json")})
        cls.ok = run_entry(st, cls.argv("A7_g"))
        cls.none = run_entry({**st, "ratios": {}}, cls.argv("A7_none"))
        bad = d / "stage/ratios-bad"
        bad.mkdir()
        np.savez(bad / "rho-g-F.npz", rho=np.full(32, 2.0))
        orig = next(iter(st["ratios"]))
        cls.wrong = run_entry({**st, "ratios_root": str(bad), "ratios": {orig: (str(bad / "rho-g-F.npz"), st["ratios"][orig][1])}},
                              cls.argv("A7_wrong"))
        cls.repinned = run_entry({**st, "ratios": {orig: (st["ratios"][orig][0], "0" * 64)}}, cls.argv("A7_repinned"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_f_null_closure_reads_the_staged_copy_and_writes_its_product(self):
        self.assertEqual(self.ok[0], 0, self.ok[1])
        got = products(self.d / "runs" / "A7_g")
        self.assertEqual(len(got), 1)
        fs4 = got[0][1]["fs4"]
        staged = str(Path(self.st["ratios_root"]) / "rho-g-F.npz")
        self.assertIn(staged, fs4["opened"])
        self.assertEqual(fs4["opened_roots"]["ratios"], self.st["ratios_root"])
        self.assertEqual(got[0][1]["hypothesis"]["path"], str(self.d / "hyp-F.json"), "the hypothesis file is unchanged")

    def test_an_f_null_without_a_staged_copy_refuses(self):
        self.assertNotEqual(self.none[0], 0)
        self.assertIn("has no staged copy", self.none[1])
        self.assertEqual(products(self.d / "runs" / "A7_none"), [])

    def test_a_staged_copy_whose_bytes_differ_refuses(self):
        self.assertNotEqual(self.wrong[0], 0)
        self.assertIn("digest differs", self.wrong[1])
        self.assertEqual(products(self.d / "runs" / "A7_wrong"), [])

    def test_a_map_pin_other_than_the_hypothesis_files_refuses(self):
        self.assertNotEqual(self.repinned[0], 0)
        self.assertIn("is pinned " + "0" * 64 + ", the hypothesis file says", self.repinned[1])
        self.assertEqual(products(self.d / "runs" / "A7_repinned"), [])

    def test_the_bound_loader_alone_opens_the_original_and_the_hook_refuses_it(self):
        import s5p_truths
        st = {"opened": set(), "forbidden": []}
        sys.addaudithook(E.audit_hook(self.st, st))
        try:
            with self.assertRaisesRegex(PermissionError, "open of an original path is refused"):
                s5p_truths.load_fine_rho(json.loads((self.d / "hyp-F.json").read_text()))
        finally:
            st["live"] = False

    def test_the_committed_map_covers_every_f_null_row_with_a_staged_copy_outside_the_originals(self):
        st = E.roots(REPO)
        q = Path(self.tmp.name) / "q"
        Q.write(Q.build(REPO, ROOT), q)
        fine = set()
        for line in (q / "queue.tsv").read_text().splitlines():
            cols = line.split("\t")
            if "--hypothesis" in cols:
                hyp = json.loads((REPO / cols[cols.index("--hypothesis") + 1]).read_text())
                if hyp["schema"] == "s5p-fine-ratio/1":
                    fine.add(hyp["rho_npz"]["path"])
                    with self.subTest(row=cols[0]):
                        self.assertTrue(E.touches(hyp["rho_npz"]["path"], st["forbid"]), "the original is forbidden")
                        self.assertEqual(st["ratios"][hyp["rho_npz"]["path"]][1], hyp["rho_npz"]["sha256"])
        self.assertEqual(len(fine), 4)
        self.assertEqual(set(st["ratios"]), fine)
        for staged, _ in st["ratios"].values():
            self.assertFalse(E.touches(staged, st["forbid"]))
            self.assertTrue(E.under(staged, st["ratios_root"]))

    def test_every_staged_copy_is_cov2ds_stage_receipt(self):
        """The map is the staging run's receipt: each staged path, at its sha256 and mode 444, and nothing else."""
        doc = json.loads((REPO / E.RATIO_RELOCATION).read_text())
        rc = doc["receipt"]
        sout = REPO / rc["s_out"]
        self.assertEqual(esp.sha256_path(sout), rc["s_out_sha256"])
        lines = sout.read_text().splitlines()
        self.assertEqual(lines[-1], "FS4-STAGE-NULLSF DONE files=4 bytes=157927 copied=4 resume_skips=0")
        got = {}
        for l in lines:
            if l.startswith("{") and json.loads(l).get("step") == "receipt":
                r = json.loads(l)
                self.assertEqual((r["mode"], r["sha256"]), ("444", r["want"]), r["file"])
                got[r["file"]] = r["sha256"]
        self.assertEqual(got, {f["staged"]: f["sha256"] for f in doc["files"]})
        self.assertTrue(all(E.under(p, doc["stage_root"]) for p in got))
        self.assertRegex(rc["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(rc["branch"], "run/fs4-stage-nullsF-20261210")

    def test_the_ratio_map_fails_closed(self):
        doc = json.loads((REPO / E.RATIO_RELOCATION).read_text())
        f0 = doc["files"][0]
        forbid = E.roots(REPO)["forbid"]
        cases = {
            "a sha256 other than the hypothesis file's": {**f0, "sha256": "0" * 64},
            "another basename": {**f0, "staged": f0["staged"].replace("rho-", "rhoX-")},
            "outside the stage root": {**f0, "staged": "/elsewhere/" + f0["staged"].rsplit("/", 1)[1]},
            "a hypothesis file not at its pin": {**f0, "hypothesis_sha256": "0" * 64},
        }
        for case, f in cases.items():
            with self.subTest(case=case), self.assertRaises(E.Refusal):
                E.ratio_map({**doc, "files": [f] + doc["files"][1:]}, REPO, forbid)
        with self.assertRaises(E.Refusal):
            E.ratio_map({**doc, "files": doc["files"] + [f0]}, REPO, forbid)  # a second entry for one rho_npz
        with self.assertRaises(E.Refusal):
            E.ratio_map({**doc, "stage_root": forbid[0] + "/x"}, REPO, forbid)  # the root under an original
        with self.assertRaises(E.Refusal):  # a hypothesis that is not a fine ratio
            E.ratio_map({**doc, "files": [{**f0, "hypothesis": esp.NULL_J_MNVTUNE,
                                           "hypothesis_sha256": E.sha256_path(REPO / esp.NULL_J_MNVTUNE)}]}, REPO, forbid)


# ------------------------------------------------------------------------------------------------ 8. the runner
class T8Derived(unittest.TestCase):
    def test_the_job_is_its_parent_with_only_the_tables_lines_changed(self):
        want = DV.derive((ND / DV.PARENT).read_text(), DV.SBATCH_T0)
        self.assertEqual((ND / DV.DERIVED).read_text(), want)

    def test_the_lanes_are_the_parents_pipeline_byte_for_byte(self):
        parent = (ND / DV.PARENT).read_text().split("\n")
        job = (ND / DV.DERIVED).read_text().split("\n")
        start = job.index("IFS= read -r -d '' LANES <<'EOF'") + 2
        end = job.index("EOF", start)
        self.assertEqual(job[start:end], parent[65:78])

    def test_the_header_is_the_smokes_debug_2_nodes_30_minutes(self):
        head = [l for l in (ND / DV.DERIVED).read_text().splitlines() if l.startswith("#SBATCH")]
        for want in ("#SBATCH --qos=debug", "#SBATCH --nodes=2", "#SBATCH --time=00:30:00", "#SBATCH --exclusive"):
            self.assertIn(want, head)
        self.assertFalse(any("regular" in l for l in head))

    def test_every_step_is_placed_by_host_name(self):
        job = (ND / DV.DERIVED).read_text()
        self.assertNotIn("--relative", job, "62963719: --relative placed a step on another node")
        steps = [l for l in job.splitlines() if l.lstrip().startswith(("srun ", "hn=$(srun "))]
        self.assertEqual(len(steps), 2)
        self.assertTrue(all('--nodelist="${HOSTS[$k]}"' in l for l in steps), steps)

    def test_the_bound_parent_is_unchanged(self):
        self.assertEqual(esp.sha256_path(ND / DV.PARENT), "8fbfb7031fbb09147db18c619286b0ca656513eb4ead946d5215dda83850b1df")

    def test_the_table_refuses_a_stale_token(self):
        with self.assertRaisesRegex(ValueError, "is absent"):
            DV.derive("a\nb\n", {1: ("tokens", [("a", "c"), ("zz", "y")])})
        with self.assertRaises(ValueError):
            DV.derive("a\nb\n", {9: ("lines", ["x"])})


class T8Job(unittest.TestCase):
    """sbatch_fs4_t0.sh run locally on a stand-in deploy: the real gate, a stand-in srun that records its argv and
    runs the step here, and an entry that only records its argv and environment."""

    def setUp(self):
        if not shutil.which("git") or not shutil.which("bash"):
            self.skipTest("needs git and bash")
        self.tmp = tempfile.TemporaryDirectory()
        r = self.r = Path(self.tmp.name)
        self.D, self.OUT = r / "deploy", r / "out"
        nd = self.D / "nd-unfolding"
        nd.mkdir(parents=True)
        (nd / "estimator_stability_probe.py").write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(ND)!r})\n"
            "import estimator_stability_probe as p\n"
            "if sys.argv[1] == 'truth-control':\n"
            "    import json, os, pathlib\n"
            "    pathlib.Path(sys.argv[sys.argv.index('--out') + 1]).write_text(json.dumps({'argv': sys.argv[1:]}))\n"
            "    sys.exit(int(os.environ.get('FS4_TC_RC', '0')))\n"
            "sys.exit(p.main(sys.argv[1:]))\n")
        (nd / "fs4_t0_entry.py").write_text(
            "import os, sys, json, time, hashlib, pathlib\n"
            "if sys.argv[1] == '--audit-only':\n"  # the truth control: record the audit, run the stand-in probe
            "    pathlib.Path(sys.argv[2]).write_text(json.dumps({'argv': sys.argv[1:]}))\n"
            "    time.sleep(float(os.environ.get('FS4_TC_SLEEP', '0')))\n"
            "    os.execv(sys.executable, [sys.executable, 'nd-unfolding/estimator_stability_probe.py'] + sys.argv[5:])\n"
            "line = ' '.join(sys.argv) + ' '\n"
            "if os.environ.get('FS4_FAIL') and os.environ['FS4_FAIL'] in line: sys.exit(1)\n"
            "time.sleep(0.2)\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])\n"
            "out.mkdir(parents=True, exist_ok=True)\n"
            "rec = {'argv': sys.argv[1:], 'cpus': os.environ.get('SLURM_CPUS_PER_TASK')}\n"
            "(out / (hashlib.sha256(line.encode()).hexdigest()[:12] + '.npz')).write_text(json.dumps(rec))\n")
        for name in ("fs4_manifest.py", "fs4_readout.py"):  # fs4-readout's contract: --queue in smoke builds only
            (nd / name).write_text(
                "import os, sys, pathlib\n"
                "a = sys.argv[1:]\n"
                "if a[:1] == ['build'] and (('--queue' in a) != (a[a.index('--mode') + 1] == 'smoke')): sys.exit(4)\n"
                "if '--out' in a: pathlib.Path(a[a.index('--out') + 1]).write_text(' '.join(a))\n"
                f"sys.exit(int(os.environ.get('FS4_{name[4:-3].upper()}_RC', '0')))\n")
        (nd / "s5c_coverage.py").write_text("")
        (nd / "s1_assemble.py").write_text("")
        (self.D / "setup_salloc_env.sh").write_text(f"export PYTHONPATH={str(r / 'mods')!r}\n")
        (r / "mods").mkdir()
        for m in ("lightgbm", "scipy"):
            (r / "mods" / f"{m}.py").write_text("")
        b = r / "bin"
        b.mkdir()
        stubs = {
            "fake_time": '#!/bin/bash\nshift 3\nexec "$@"\n',
            "sha256sum": '#!/bin/bash\n[ -n "$FS4_SHA_FAIL" ] && [ "$1" != -c ] && exit 1\nexec shasum -a 256 "$@"\n',
            # Slurm's readback: the QOS and TimeLimit the test sets
            "scontrol": '#!/bin/bash\n'
                        'if [ "$1 $2" = "show hostnames" ]; then\n'  # the job's hosts, nid0 .. nid<n-1>
                        '  [ "$3" = "$SLURM_JOB_NODELIST" ] || exit 1\n'
                        '  for i in $(seq 0 $((SLURM_JOB_NUM_NODES - 1 - ${FS4_HOSTS_SHORT:-0}))); do echo "nid$i"; done; exit 0\n'
                        'fi\n[ "$1 $2" = "show job" ] || exit 1\n'
                        'echo "JobId=$3 JobName=fs4_t0 QOS=${FS4_QOS:-debug} TimeLimit=${FS4_TL:-00:30:00} NumNodes=$SLURM_JOB_NUM_NODES"\n',
            "git": '#!/bin/bash\n[ -n "$FS4_GIT_STATUS_FAIL" ] && [ "$3" = status ] && exit 128\n'
                   f'exec {shutil.which("git")} "$@"\n',
            # the stand-in srun: records each call in its own file (8 run at once), records its options, exports
            # SLURM_CPUS_PER_TASK as srun -c does and the --nodelist host as the step's hostname, runs the step.
            # FS4_WRONG_HOST_AT / FS4_SRUN_SKIP_AT / FS4_SRUN_FAIL_AT: a call whose argv contains it runs on another
            # host / is never created (srun exits 0) / fails in srun itself (exit 1, nothing runs).
            # FS4_SRUN_RC_AFTER_AT: the step runs and prints, then srun exits 3 (KI-136).
            "srun": '#!/bin/bash\nf=$(mktemp "$FS4_SRUN_LOG/call.XXXXXX")\nprintf "%s\\037" "$@" | tr "\\n" " " > "$f"\nline="$*"\n'
                    '[ -n "$FS4_SRUN_SKIP_AT" ] && [ "${line#*"$FS4_SRUN_SKIP_AT"}" != "$line" ] && exit 0\n'
                    '[ -n "$FS4_SRUN_FAIL_AT" ] && [ "${line#*"$FS4_SRUN_FAIL_AT"}" != "$line" ] && exit 1\n'
                    'c=""; h=""\nwhile [ "${1#--}" != "$1" ]; do\n'
                    '  case "$1" in --cpus-per-task=*) c="${1#*=}";; --nodelist=*) h="${1#*=}";; esac; shift\ndone\n'
                    '[ -n "$FS4_WRONG_HOST_AT" ] && [ "${line#*"$FS4_WRONG_HOST_AT"}" != "$line" ] && h=nid99\n'
                    'export SLURM_CPUS_PER_TASK="$c" FS4_STEP_HOST="$h" FS4_IN_STEP=1\n'
                    'if [ -n "$FS4_SRUN_RC_AFTER_AT" ] && [ "${line#*"$FS4_SRUN_RC_AFTER_AT"}" != "$line" ]; then\n'
                    '  "$@"; exit 3\nfi\nexec "$@"\n',
            "nproc": '#!/bin/bash\n[ -n "$FS4_NPROC_OFF" ] && [ -n "$FS4_IN_STEP" ] && { echo 1; exit 0; }\necho 16\n',
            "hostname": '#!/bin/bash\necho "${FS4_STEP_HOST:-laptop}"\n',
        }
        for name, text in stubs.items():
            (b / name).write_text(text)
            (b / name).chmod(0o755)
        summary = Q.write(Q.build(REPO, str(self.OUT)), self.OUT)  # the deploy's committed sums are made at this root
        (nd / Q.SUMS).write_text(Q.sums(self.OUT, summary["files"]))
        g = ["git", "-C", str(self.D), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(self.D)], check=True)
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "x"], check=True)
        self.pin = subprocess.run(["git", "-C", str(self.D), "rev-parse", "HEAD"], capture_output=True,
                                  text=True).stdout.strip()
        self.F0B = r / "f0b.npz"
        self.F0B.write_text("stand-in")
        self.env = {**os.environ, "STAB_TIME_BIN": str(b / "fake_time"), "PATH": f"{b}:{os.environ['PATH']}",
                    "FS4_SRUN_LOG": str(r / "srun"), "STAB_BARRIER_S": "20"}
        (r / "srun").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    # The GO's values: smoke debug 0:30 at 2 nodes (the header), CAP_LEFT 0.60 (the director, 2026-12-10); full regular
    # 0:45 at 8 nodes, a longer limit at 1.
    # Each per-node cap fits its TimeLimit less the readout reserve (300 s smoke, 600 s full).
    CAPS = {("smoke", 2): 0.6, ("full", 8): 4.0, ("full", 1): 3.0}
    LIMITS = {("smoke", 2): ("debug", "00:30:00"), ("full", 8): ("regular", "00:45:00"), ("full", 1): ("regular", "03:30:00")}

    def job(self, mode, nodes, cap=None, qos=None, tl=None, want=None):
        script = os.environ.get("FS4_SBATCH", str(ND / "sbatch_fs4_t0.sh"))  # the harness's mutant
        key = ("smoke", 2) if mode == "smoke" else (mode, nodes)  # a smoke is debug 0:30 at any node count
        go_qos, go_tl = self.LIMITS.get(key, ("regular", "00:45:00"))
        cap = self.CAPS.get(key, 4.0) if cap is None else cap
        extra = [str(self.F0B)] if mode == "smoke" else list(want or (go_qos, go_tl))
        env = {**self.env, "SLURM_JOB_NUM_NODES": str(nodes), "SLURM_JOB_ID": "1", "SLURM_JOB_NODELIST": f"nid[0-{nodes - 1}]",
               "FS4_QOS": qos or {"debug": "debug", "regular": "regular_1"}[go_qos], "FS4_TL": tl or go_tl}
        return subprocess.run(["bash", script, mode, str(self.D), self.pin, str(self.OUT), str(cap)] + extra,
                              capture_output=True, text=True, env=env, timeout=900)

    def calls(self):
        return [f.read_text().split("\x1f")[:-1] for f in sorted((self.r / "srun").iterdir())]

    @staticmethod
    def lane_steps(calls):
        return [c for c in calls if "bash" in c and c[c.index("bash") + 3:c.index("bash") + 4] == ["_"]]

    def ended(self, mode):
        return sorted(p.stem for p in (self.OUT / f"log-{mode}").glob("node-*/*.end"))

    def test_smoke_then_full(self):
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 0, p.stderr)
        L = self.OUT / "log-smoke"
        smoke = [l.split("\t")[0] for l in (self.OUT / "smoke.tsv").read_text().splitlines()]
        self.assertEqual(self.ended("smoke"), sorted(smoke))
        self.assertEqual(json.loads((L / "DONE").read_text())["tasks"], 16)
        for k in range(2):
            shard = {l.split("\t")[0] for l in (self.OUT / f"smoke-2-{k}.tsv").read_text().splitlines()}
            self.assertEqual({x.stem for x in (L / f"node-{k}").glob("*.end")}, shard, f"smoke node {k} ran its shard")
            self.assertEqual((L / f"node-{k}" / "STEP").read_text().split()[1], f"nid{k}", "the step ran on host k")
        self.assertEqual((L / "READOUT").read_text().strip(), "0")
        tc = json.loads((L / "truth-control.json").read_text())["argv"]
        self.assertEqual(tc[tc.index("--queue") + 1], str(self.OUT / "truth-control.tsv"))
        audit = json.loads((L / "truth-control.fs4.json").read_text())["argv"]
        self.assertEqual(audit[:4], ["--audit-only", str(L / "truth-control.fs4.json"), "--", "estimator_stability_probe.py"],
                         "the truth control runs under the entry's audit")
        p = self.job("full", 8)
        self.assertEqual(p.returncode, 0, p.stderr)
        F = self.OUT / "log-full"
        rest = [l.split("\t")[0] for l in (self.OUT / "queue.tsv").read_text().splitlines()][16:]
        self.assertEqual(self.ended("full"), sorted(rest), "the full run runs only the rows outside the smoke")
        for k in range(8):
            shard = {l.split("\t")[0] for l in (self.OUT / f"shard-8-{k}.tsv").read_text().splitlines()}
            self.assertEqual({p.stem for p in (F / f"node-{k}").glob("*.end")}, shard, f"node {k} ran its shard")
        self.assertEqual(json.loads((F / "DONE").read_text())["ended"], 117)
        calls = self.calls()
        self.assertEqual(len(calls), 2 * 2 + 2 * 8, "a host and CPU check and a lane step per node, smoke then full")
        steps = self.lane_steps(calls)
        self.assertEqual(sorted(c[c.index("bash") + 4:] for c in steps if "log-smoke" in c[-4]),
                         [[str(self.OUT / f"smoke-2-{k}.tsv"), str(self.OUT / f"log-smoke/node-{k}"), "0.3", str(k), f"nid{k}"]
                          for k in range(2)])
        self.assertEqual(sorted(c[c.index("bash") + 4:] for c in steps if "log-full" in c[-4]),
                         sorted([str(self.OUT / f"shard-8-{k}.tsv"), str(self.OUT / f"log-full/node-{k}"), "0.5", str(k), f"nid{k}"]
                                for k in range(8)), "each node's gate cap is CAP_LEFT/8")
        for c in calls:
            self.assertEqual(c[:6], ["--nodes=1", "--ntasks=1", "--cpus-per-task=16", "--cpu-bind=none", "--exclusive",
                                     "--gres=none"])  # DIR-ORDER-T0-GPU-REBIND-20261215 (3)
            self.assertEqual(c[6], f"--nodelist={c[-1]}" if c in steps else c[6])
        checks = [c for c in calls if c not in steps]
        self.assertEqual(sorted(c[6] for c in checks), sorted([f"--nodelist=nid{k}" for k in range(2)] +
                                                             [f"--nodelist=nid{k}" for k in range(8)]))
        env_log = (F / "env.log").read_text()
        for k in range(8):
            self.assertIn(f"node {k}: host=nid{k} step='nid{k} 16' of 16 CPUs", env_log)
        cpus = {json.loads(p.read_text())["cpus"] for p in (self.OUT / "runs").rglob("*.npz")}
        self.assertEqual(cpus, {None}, "the lanes unset srun's SLURM_CPUS_PER_TASK")
        self.assertIn("cap_node=0.5", p.stdout)

    def test_full_refuses_without_the_smokes_readout_rc_0(self):
        self.env["FS4_READOUT_RC"] = "4"
        self.assertEqual(self.job("smoke", 2).returncode, 1, "a failed readout fails the job")
        self.assertEqual((self.OUT / "log-smoke" / "READOUT").read_text().strip(), "4")
        f = self.job("full", 8)
        self.assertEqual(f.returncode, 2)
        self.assertIn("readout", f.stderr)
        self.assertFalse((self.OUT / "log-full").exists())

    def test_full_refuses_without_the_smoke(self):
        f = self.job("full", 8)
        self.assertEqual(f.returncode, 2)
        self.assertIn("DONE", f.stderr)

    def test_full_refuses_after_a_smoke_stop(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        (self.OUT / "log-smoke" / "STOP").write_text("planted")
        self.refused_before_any_log(self.job("full", 8), "full")

    def test_full_refuses_if_a_smoke_task_never_ended(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        next((self.OUT / "log-smoke" / "node-0").glob("*.end")).unlink()
        self.assertEqual(self.job("full", 8).returncode, 2)

    def test_the_node_count_must_be_the_modes(self):
        for n in (8, 1):
            self.assertEqual(self.job("smoke", n).returncode, 2, n)
            self.assertFalse((self.OUT / "log-smoke").exists())
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        for n in (3, 2):
            f = self.job("full", n)
            self.assertEqual(f.returncode, 2, n)
            self.assertIn("8 nodes or the 1-node fallback", f.stderr)
        self.assertFalse((self.OUT / "log-full").exists())

    def test_the_one_node_fallback_runs_every_other_row_on_node_0(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        p = self.job("full", 1)
        self.assertEqual(p.returncode, 0, p.stderr)
        F = self.OUT / "log-full"
        rest = [l.split("\t")[0] for l in (self.OUT / "queue.tsv").read_text().splitlines()][16:]
        self.assertEqual(sorted(x.stem for x in (F / "node-0").glob("*.end")), sorted(rest))
        self.assertEqual(sorted(x.name for x in F.glob("node-*")), ["node-0"])
        self.assertEqual(json.loads((F / "DONE").read_text())["ended"], 117)
        self.assertIn("cap_node=3", p.stdout)

    def test_a_step_that_does_not_see_the_whole_node_refuses(self):
        self.env["FS4_NPROC_OFF"] = "1"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 7)
        self.assertEqual(list((self.OUT / "log-smoke").glob("node-*/*.start")), [])

    def test_a_failed_truth_control_stops_before_any_task(self):
        self.env["FS4_TC_RC"] = "1"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 1)
        self.assertTrue((self.OUT / "log-smoke" / "STOP").exists())
        self.assertEqual(self.ended("smoke"), [])

    def test_a_failed_task_on_one_node_fails_the_run(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        victim = (self.OUT / "shard-8-3.tsv").read_text().splitlines()[0].split("\t")[0]
        row = next(l for l in (self.OUT / "queue.tsv").read_text().splitlines() if l.startswith(victim + "\t"))
        self.env["FS4_FAIL"] = opt(row.split("\t"), "--out") + " "
        p = self.job("full", 8)
        self.assertEqual(p.returncode, 1, p.stderr)
        F = self.OUT / "log-full"
        self.assertIn("a task failed on node 3", json.loads((F / "node-3" / "STOP").read_text())["reason"])
        for k in range(8):  # the abort reaches every node: its gate starts nothing further
            self.assertTrue((F / f"node-{k}" / "STOP").exists(), f"node {k} sees the abort")
        self.assertFalse((F / "DONE").exists())

    def test_a_host_list_that_is_not_the_jobs_refuses(self):
        self.env["FS4_HOSTS_SHORT"] = "1"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 7)
        self.assertIn("the job's host list has 1 hosts, not 2", p.stderr)
        self.assertEqual(self.calls(), [], "no step runs")

    def test_a_check_step_on_the_wrong_host_refuses(self):
        self.env["FS4_WRONG_HOST_AT"] = "--nodelist=nid1 bash -c echo"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 7, p.stderr)
        self.assertIn("node 1's step is 'nid99 16', not 'nid1 16'", p.stderr)
        self.assertEqual(self.lane_steps(self.calls()), [])

    def test_a_check_step_that_srun_fails_after_its_host_line_refuses(self):
        """KI-136: the check step prints the expected host line, then srun exits 3; the rc refuses, not the text."""
        self.env["FS4_SRUN_RC_AFTER_AT"] = "--nodelist=nid1 bash -c echo"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 7, p.stderr)
        self.assertIn("node 1's check step exited 3 in srun", p.stderr)
        self.assertEqual(self.lane_steps(self.calls()), [])

    def test_a_lane_step_on_the_wrong_host_stops_every_node_before_any_task(self):
        self.env["FS4_WRONG_HOST_AT"] = "log-smoke/node-1"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 1, p.stderr)
        L = self.OUT / "log-smoke"
        self.assertIn("runs on nid99, not nid1", json.loads((L / "node-1" / "STOP").read_text())["reason"])
        self.assertIn("another node stopped", json.loads((L / "node-0" / "STOP").read_text())["reason"])
        self.assertEqual(list(L.glob("node-*/*.start")), [])
        self.assertFalse((L / "DONE").exists())

    def test_a_step_that_was_not_created_trips_the_barrier_before_any_task(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        self.env["FS4_SRUN_SKIP_AT"] = "log-full/node-5"
        p = self.job("full", 8)
        self.assertEqual(p.returncode, 1, p.stderr)
        F = self.OUT / "log-full"
        self.assertFalse((F / "node-5" / "STEP").exists())
        why = [json.loads((F / f"node-{k}" / "STOP").read_text())["reason"] for k in sorted(set(range(8)) - {5})]
        timed_out = [w for w in why if "7 of 8 node steps started within 20 s: a step was not created" in w]
        self.assertTrue(timed_out, why)  # the first to time out; the rest may see its STOP first
        self.assertEqual([w for w in why if w not in timed_out and "another node stopped" not in w], [])
        self.assertEqual(list(F.glob("node-*/*.start")), [], "no gate opened")
        self.assertFalse((F / "DONE").exists())

    def test_a_step_that_srun_fails_without_a_stop_fails_the_run(self):
        """No node writes a STOP when srun itself fails the one-node fallback's step: the step's rc is the failure."""
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        self.env["FS4_SRUN_FAIL_AT"] = "log-full/node-0"
        p = self.job("full", 1)
        self.assertEqual(p.returncode, 1, p.stderr)
        F = self.OUT / "log-full"
        self.assertEqual(list(F.glob("node-*/STOP")) + list(F.glob("STOP")), [])
        self.assertEqual((F / "FAILED").read_text(), "rc=1\n")
        self.assertFalse((F / "DONE").exists())

    def refused_before_any_log(self, p, mode="smoke"):
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertFalse((self.OUT / f"log-{mode}").exists(), "a refusal at start leaves no trace")

    def test_the_smoke_refuses_a_qos_other_than_debug(self):
        self.refused_before_any_log(self.job("smoke", 2, qos="regular_1"))
        self.assertEqual(self.job("smoke", 2, qos="debug_preempt").returncode, 0, "debug_* is debug")

    def test_the_smoke_accepts_gpu_debug_and_no_other_gpu_form(self):
        """DIR-ORDER-T0-GPU-REBIND-20261215 (1): a GPU smoke reads back QOS=gpu_debug (arrays-a-run-20261211/
        debug-20261211T022918Z/s.out:38). Exactly gpu_debug is added, for the SMOKE only; the full run's GO names the
        readback form itself (gpu_regular), so a GO of "regular" still refuses gpu_regular (outside read, 2026-12-15)."""
        for q in ("gpu_debugx", "gpu_debug_preempt", "regular", "gpu_regular"):
            with self.subTest(qos=q):
                self.refused_before_any_log(self.job("smoke", 2, qos=q))
        self.assertEqual(self.job("smoke", 2, qos="gpu_debug").returncode, 0, "gpu_debug is the GPU debug QOS")
        self.refused_before_any_log(self.job("full", 8, qos="gpu_debug"), "full")
        self.refused_before_any_log(self.job("full", 8, qos="gpu_regular"), "full")  # the GO says regular
        self.assertEqual(self.job("full", 8, qos="gpu_regular", want=["gpu_regular", "00:45:00"]).returncode, 0,
                         "a GO of gpu_regular runs on a gpu_regular readback")

    def test_T0_LANES_is_an_integer_from_1_to_8_and_unset_is_8(self):
        """DIR-ORDER-T0-GPU-REBIND-20261215 (2): 0, 9, 4x and empty-but-set refuse before any log; 4 runs 4 lanes;
        unset is 8. The effective P is in env.log."""
        for v in ("0", "9", "4x", ""):
            with self.subTest(T0_LANES=v):
                self.env["T0_LANES"] = v
                p = self.job("smoke", 2)
                self.refused_before_any_log(p)
                self.assertIn(f"T0_LANES [{v}] is not an integer from 1 to 8", p.stderr)
        self.env["T0_LANES"] = "4"
        # the lanes' xargs gets P (outside read, 2026-12-15): a stand-in xargs records its argv, then runs the real one
        # one file per call, written by ONE printf (the delta read: two appends could interleave across the 2 nodes)
        xdir = self.r / "xargs"
        xdir.mkdir()
        (self.r / "bin" / "xargs").write_text(f'#!/bin/bash\nf=$(mktemp {str(xdir)!r}/call.XXXXXX) || exit 99\n'
                                              'printf "%s\\037" "$@" > "$f"\n'
                                              f'exec {shutil.which("xargs")!r} "$@"\n')
        (self.r / "bin" / "xargs").chmod(0o755)
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(" lanes=4 ", p.stdout + p.stderr)
        self.assertIn("lanes: P=4 (T0_LANES 4)\n", (self.OUT / "log-smoke" / "env.log").read_text())
        calls = [f.read_text().split("\x1f")[:-1] for f in sorted(xdir.iterdir())]
        lanes = [c for c in calls if "-I{}" in c]
        self.assertEqual(len(lanes), 2, "one lane xargs per node")
        self.assertTrue(all(c[:3] == ["-P", "4", "-I{}"] for c in lanes), [c[:3] for c in lanes])
        # the refusal comes before the queue is read: no queue and T0_LANES=0 names T0_LANES
        shutil.rmtree(self.OUT / "log-smoke")
        (self.OUT / "smoke.tsv").unlink()
        self.env["T0_LANES"] = "0"
        p = self.job("smoke", 2)
        self.refused_before_any_log(p)
        self.assertIn("T0_LANES [0] is not an integer from 1 to 8", p.stderr)
        self.assertNotIn("no queue", p.stderr)

    def test_the_full_run_refuses_an_empty_T0_LANES(self):
        """tier3's MINOR (a), 2026-12-15: the full line's ${T0_LANES-8} is its own byte; empty-but-set refuses there too,
        after a smoke that passed, and the same full run with T0_LANES unset runs."""
        self.env.pop("T0_LANES", None)
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        self.env["T0_LANES"] = ""
        p = self.job("full", 8)
        self.refused_before_any_log(p, "full")
        self.assertIn("T0_LANES [] is not an integer from 1 to 8", p.stderr)
        self.env.pop("T0_LANES")
        p = self.job("full", 8)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("lanes: P=8 (T0_LANES unset)\n", (self.OUT / "log-full" / "env.log").read_text())

    def test_unset_T0_LANES_is_8_and_env_log_has_MemTotal(self):
        """DIR-ORDER-T0-GPU-REBIND-20261215 (2)+(4): the default, and the node memory the full run's fit is sized on."""
        self.env.pop("T0_LANES", None)
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(" lanes=8 ", p.stdout + p.stderr)
        log = (self.OUT / "log-smoke" / "env.log").read_text()
        self.assertIn("lanes: P=8 (T0_LANES unset)\n", log)
        # The director's ruling (2026-12-15): a STOP test. The kB line is required and the fallback rejected; it needs a
        # host with /proc/meminfo (Linux: CI's ubuntu runner, fleet, Perlmutter), so on macOS this test fails.
        self.assertRegex(log, r"(?m)^MemTotal:\s+\d+ kB$")
        self.assertNotIn("MemTotal: unreadable", log)

    def test_every_srun_step_has_gres_none(self):
        """DIR-ORDER-T0-GPU-REBIND-20261215 (3): the bind asks --gpus-per-node=4, so a step without --gres=none would
        inherit all four (the §8 serialization, 12-10). Both srun lines carry it."""
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        calls = self.calls()
        self.assertTrue(calls)
        self.assertTrue(all("--gres=none" in c for c in calls), calls)

    def test_the_smoke_refuses_a_timelimit_other_than_0_30(self):
        self.refused_before_any_log(self.job("smoke", 2, tl="03:00:00"))

    def test_the_full_run_refuses_a_qos_or_timelimit_other_than_the_gos(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        self.refused_before_any_log(self.job("full", 8, tl="01:00:00"), "full")
        self.refused_before_any_log(self.job("full", 8, qos="debug"), "full")
        self.refused_before_any_log(self.job("full", 8, want=["regular"]), "full")
        self.assertEqual(self.job("full", 8, tl="01:00:00", want=["regular", "01:00:00"]).returncode, 0,
                         "the GO's 1:00 at 8 nodes runs")

    def test_a_cap_that_does_not_fit_the_timelimit_refuses(self):
        self.refused_before_any_log(self.job("smoke", 2, cap=0.9))  # 1620 s per node > 1800 - 300
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        self.refused_before_any_log(self.job("full", 8, cap=5.0), "full")  # 2250 s per node > 2700 - 600

    def test_the_cap_is_checked_again_at_t0(self):
        self.env["FS4_TC_SLEEP"] = "8"  # the truth control's time counts: 1494 s fits at start, not 8 s later
        p = self.job("smoke", 2, cap=2 * 1494 / 3600)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn("at T0", (self.OUT / "log-smoke" / "STOP").read_text())
        self.assertEqual(list((self.OUT / "log-smoke").glob("node-*/*.start")), [])

    def test_a_cap_left_that_is_not_a_positive_decimal_refuses(self):
        for v in ("nan", "inf", "-1", "0", "1e3", "abc", ".5"):
            with self.subTest(v=v):
                self.refused_before_any_log(self.job("smoke", 2, cap=v))

    def test_a_failed_git_status_is_a_dirty_deploy(self):
        self.env["FS4_GIT_STATUS_FAIL"] = "1"
        self.refused_before_any_log(self.job("smoke", 2))

    def test_queue_files_other_than_the_committed_sums_refuse(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        shard = self.OUT / "shard-8-3.tsv"
        text = shard.read_text()
        self.assertIn("--install\tB0", text)
        shard.write_text(text.replace("--install\tB0", "--install\tR", 1))
        self.refused_before_any_log(self.job("full", 8), "full")

    def test_the_full_run_refuses_without_smoke_tsv(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        (self.OUT / "smoke.tsv").unlink()
        self.refused_before_any_log(self.job("full", 8), "full")

    def test_the_full_run_refuses_a_smoke_done_that_does_not_count_its_tasks(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        done = self.OUT / "log-smoke" / "DONE"
        done.write_text(done.read_text().replace('"tasks": 16,', '"tasks": 15,'))
        self.refused_before_any_log(self.job("full", 8), "full")

    def test_a_failed_products_sha256sums_fails_the_run(self):
        self.env["FS4_SHA_FAIL"] = "1"
        p = self.job("smoke", 2)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertTrue((self.OUT / "log-smoke" / "FAILED").read_text().startswith("SHA256SUMS"))
        self.assertFalse((self.OUT / "log-smoke" / "DONE").exists())

    def test_a_gate_stop_on_one_node_stops_the_run(self):
        self.assertEqual(self.job("smoke", 2).returncode, 0)
        p = self.job("full", 8, cap=0.01)
        self.assertEqual(p.returncode, 1)
        self.assertTrue(list((self.OUT / "log-full").glob("node-*/STOP")))
        self.assertIn("STOP", p.stderr)
        self.assertFalse((self.OUT / "log-full" / "FAILED").exists(), "a node's STOP is a STOP, not a failure")
        self.assertFalse((self.OUT / "log-full" / "DONE").exists())


if __name__ == "__main__":
    unittest.main()
