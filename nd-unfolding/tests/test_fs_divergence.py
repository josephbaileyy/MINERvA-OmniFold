"""Tests of the fix study's step (ii) (FIX-STUDY-DECLARATION.md §2): the tracer is a pass-through, the two bases repeat
bitwise, J, every refusal, and G0's and G1's readings on real and on constructed traces.

Run: python -B nd-unfolding/tests/test_fs_divergence.py under a Python with LightGBM 4.6.0 (no ROOT). The unfolds are
real: RS1's fixture and runner path, with LightGBM estimators, and the bound refinement route reached through a
ROOT-free module that carries the driver's ``_make_bkg_classifier`` and ``refine_stay_positive`` verbatim in logic.
Without LightGBM every test is skipped.
"""
import contextlib
import gzip
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ND))
sys.path.insert(1, str(ND / "tests"))
try:
    import lightgbm  # noqa: F401
    HAVE_LGBM = True
except ImportError:
    HAVE_LGBM = False

import estimator_stability_probe as esp  # noqa: E402
import fs_divergence_analyze as fda  # noqa: E402
import fs_divergence_probe as fdp  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import s5e_trace  # noqa: E402
import s5n_pseudo  # noqa: E402
import test_rounding_mechanism as trm  # noqa: E402


def fake_u2d() -> types.ModuleType:
    """The driver's refinement (unfold_2d_omnifold_unbinned.py:381-457, the lgbm branch), without ROOT."""
    m = types.ModuleType("u2d_standin")

    def _make_bkg_classifier(estimator, params, device):
        from lightgbm import LGBMClassifier
        d = dict(n_estimators=100, num_leaves=8, learning_rate=0.1, verbose=-1)
        return LGBMClassifier(**{**d, **dict(params or {})})

    def refine_stay_positive(feat, signed_w, estimator="exact", device="cpu", params=None, verbose=False):
        feat = np.asarray(feat, dtype=float)
        signed_w = np.asarray(signed_w, dtype=float)
        labels = (signed_w > 0).astype(int)
        absw = np.abs(signed_w)
        clf = m._make_bkg_classifier(estimator, params, device)
        clf.fit(feat, labels, sample_weight=absw)
        g = np.clip(clf.predict_proba(feat)[:, 1], 1e-6, 1.0 - 1e-6)
        factor = 2.0 * g - 1.0
        n_clip = int((factor < 0.0).sum())
        return absw * np.clip(factor, 0.0, None), g, n_clip / max(len(signed_w), 1)

    m._make_bkg_classifier = _make_bkg_classifier
    m.refine_stay_positive = refine_stay_positive
    return m


@contextlib.contextmanager
def real_estimators(d: Path):
    """RS1's fixture conventions (declared input replaced by the fixture's), but real LightGBM and the real refinement
    route; every rebound name restored after."""
    real_make, real_refine, real_load = onc.make_estimators, s5n_pseudo.refine, s5n_pseudo.load_u2d
    u2d = fake_u2d()
    with trm.standins(d):
        onc.make_estimators, s5n_pseudo.refine, s5n_pseudo.load_u2d = real_make, real_refine, (lambda: u2d)
        try:
            yield
        finally:
            s5n_pseudo.load_u2d = real_load


def write_fixture(d: Path, n=2400, nb=500, seed=7):
    """RS1's fixture, with 15 % of the MC rows failing the reco selection so the regressor runs, as on the real input."""
    trm.write_fixture(d, n=n, nb=nb, seed=seed)
    with np.load(d / "in.npz", allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    arrays["pass_reco"] = np.random.default_rng(seed + 1).random(n) >= 0.15
    (d / "in.npz").unlink()
    np.savez(d / "in.npz", **arrays)
    sha = s5n_pseudo.sha256_path(d / "in.npz")
    with np.load(d / "bkg.npz", allow_pickle=False) as z:
        bkg = {k: z[k] for k in z.files if k != "meta"}
    (d / "bkg.npz").unlink()
    np.savez(d / "bkg.npz", **bkg, meta=json.dumps({"npz_sha256": sha}))
    return sha, s5n_pseudo.sha256_path(d / "bkg.npz")


def run(d: Path, shas, pairs: str, task: str, traced: bool = True, **over):
    over.setdefault("--tag", fdp.TAG)
    over.setdefault("--out", str(d / "runs" / task))
    args = trm.runner_args(d, shas, pairs, "A0", **over)
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        try:
            with real_estimators(d):
                if traced:
                    with fdp.install(d / "work"):
                        rc = esp.main(["--candidate", "control", "stability", "--", *args])
                else:
                    rc = esp.main(["--candidate", "control", "stability", "--", *args])
        except fdp.Refusal as exc:
            print(exc, file=err)
            rc = 5
        except SystemExit as exc:
            rc = exc.code
    return rc, err.getvalue()


def xsec(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        return np.asarray(z["xsec_flat"])


def resum(div: Path, product: Path) -> None:
    """Rewrite a trace dir's SHA256SUMS and re-pin it in its product (for constructed traces)."""
    lines = []
    for p in sorted(div.iterdir()):
        if p.name in ("SHA256SUMS", "timing.json"):
            continue
        lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}")
    text = "\n".join(lines) + "\n"
    (div / "SHA256SUMS").write_text(text)
    with np.load(product, allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files if k != "meta"}
        meta = json.loads(str(z["meta"]))
    meta["fix_study_divergence"]["trace_sha256sums"] = hashlib.sha256(text.encode()).hexdigest()
    product.unlink()
    np.savez_compressed(product, **arrays, meta=json.dumps(meta))


@unittest.skipUnless(HAVE_LGBM, "LightGBM is not installed")
class Fixture(unittest.TestCase):
    """One set of five traced runs and one untraced base, shared by the class (the fixture is small, the fits real)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.shas = write_fixture(cls.d)
        cls.rc = {}
        for task, pair in fdp.TASKS:
            cls.rc[task] = run(cls.d, cls.shas, pair, task)
        cls.rc["untraced"] = run(cls.d, cls.shas, "-:-", "untraced", traced=False)
        cls.runs = cls.d / "runs"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def product(self, task, j="-"):
        return self.runs / task / f"fs2_b-_j{j}.npz"

    def div(self, task, j="-"):
        return self.runs / task / f"fs2_b-_j{j}.div"


class PassThrough(Fixture):
    def test_every_task_ran(self):
        for task, (rc, err) in self.rc.items():
            self.assertEqual(rc, 0, f"{task}: {err[-2000:]}")

    def test_the_tracer_is_a_pass_through(self):
        np.testing.assert_array_equal(xsec(self.product("fs2_base_a")), xsec(self.product("untraced")))
        self.assertEqual(xsec(self.product("fs2_base_a")).tobytes(), xsec(self.product("untraced")).tobytes())

    def test_the_two_bases_repeat_bitwise(self):
        self.assertEqual((self.div("fs2_base_a") / "SHA256SUMS").read_text(),
                         (self.div("fs2_base_b") / "SHA256SUMS").read_text())

    def test_the_stages_are_in_call_order(self):
        fits = json.loads((self.div("fs2_base_a") / "trace.json").read_text())["fits"]
        got = [(f["role"], f["iteration"]) for f in fits]
        want = [("ref", 0)] + [(r, k) for k in range(1, 6) for r in ("clf1", "reg", "clf2")]
        self.assertEqual(got, want)

    def test_the_refinement_and_loop_carry_their_declared_capacity(self):
        fits = json.loads((self.div("fs2_base_a") / "trace.json").read_text())["fits"]
        self.assertEqual((fits[0]["identity"]["n_estimators"], fits[0]["identity"]["num_leaves"]), (400, 31))
        for f in fits[1:]:
            self.assertEqual((f["identity"]["n_estimators"], f["identity"]["num_leaves"]), (100, 8))
            self.assertTrue(f["identity"]["deterministic"])

    def test_bins_are_the_datasets_own(self):
        """The dumped indices order the rows as the values do, and each split's bin-space threshold separates them."""
        div = self.div("fs2_base_a")
        fits = json.loads((div / "trace.json").read_text())["fits"]
        for f in fits[:4]:
            bins = np.load(div / f["bins_file"])
            X = None
            for s in f["scored"]:
                if s["shape"] == list(bins.shape):
                    X = np.load(div / s["file"])
            if X is None:
                continue
            for k in range(X.shape[1]):
                o = np.argsort(X[:, k], kind="stable")
                self.assertTrue(np.all(np.diff(bins[o, k].astype(int)) >= 0), f"{f['role']} feature {k}")
            trees = fdp.model_trees(gzip.decompress((div / f["model_file"]).read_bytes()).decode())
            for t, tb in zip(trees, f["threshold_bins"]):
                if "split_feature" not in t:
                    continue
                for feat, th, b in zip(map(int, t["split_feature"].split()), map(float, t["threshold"].split()), tb):
                    left = X[:, feat] <= th
                    if left.any():
                        self.assertEqual(int(bins[left, feat].max()), b)
                    if (~left).any():
                        self.assertGreater(int(bins[~left, feat].min()), b)

    def test_the_operands_are_the_loops_own(self):
        div = self.div("fs2_base_a")
        with np.load(self.product("fs2_base_a"), allow_pickle=False) as z:
            meta = json.loads(str(z["meta"]))
        w_ref = np.load(div / "op_ref_w_ref.npy")
        self.assertEqual(float(w_ref.sum()), meta["refinement"]["refined_sum"])
        g = np.load(div / "op_ref_g.npy")
        np.testing.assert_array_equal(np.load(div / "op_ref_factor.npy"), 2.0 * g - 1.0)
        tr = json.loads((div / "trace.json").read_text())
        self.assertEqual(tr["operands"]["ref_n_clipped"], meta["refinement"]["n_clipped"])
        self.assertEqual(tr["operands"]["loop_checks"], {"step1_mc_weights": 5, "step2_pull_weights": 5})
        for k in range(2, 6):  # w_pull(k) = w_push(k-1) * new_w(k), as the loop computes it
            np.testing.assert_array_equal(np.load(div / f"op_w_pull_k{k}.npy"),
                                          np.load(div / f"op_w_push_k{k - 1}.npy") * np.load(div / f"op_new_w_k{k}.npy"))

    def test_j_passes_on_every_jitter(self):
        for k in (1, 2, 3):
            J = json.loads((self.div(f"fs2_j{k}", k) / "trace.json").read_text())["J"]
            self.assertTrue(J["pass"])
            self.assertEqual(set(J["arrays"]), {"MCgen", "MCreco", "measured", "bkg_reco"})


class Reading(Fixture):
    def analyze(self, runs=None, rs1=None, sha=None):
        rs1 = rs1 or self.product("untraced")
        sha = sha or fda.sha256_path(rs1)
        return fda.analyze(runs or self.runs, rs1, sha, 1)

    def copy_runs(self) -> Path:
        dst = Path(tempfile.mkdtemp(dir=self.d))
        for task, _ in fdp.TASKS:
            shutil.copytree(self.runs / task, dst / task)
        return dst

    def test_g0_holds_and_g1_reads(self):
        rec = self.analyze()
        self.assertEqual(rec["G0"]["status"], "HOLDS")
        self.assertEqual(rec["G1"]["status"], "READ")
        self.assertTrue(rec["G1"]["primary"].startswith("bin_space"))  # Amendment A1
        self.assertIn("reading_declared", rec["G1"])
        self.assertIn(rec["G1"]["reading"], {"INPUT-CROSSING-FIRST", "SCORE-CROSSING-FIRST", "STRUCTURE-FIRST",
                                             "LEAF-ONLY", "UPDATE-FIRST", "MIXED"})
        for p in rec["G1"]["pairs"].values():
            self.assertEqual(len(p["stages"]), 16)

    def test_a_different_rs1_base_reads_not_reproduced_and_opens_no_jitter(self):
        runs = self.copy_runs()
        for k in (1, 2, 3):
            shutil.rmtree(runs / f"fs2_j{k}")  # never opened: their absence cannot matter
        fake = self.d / "other-base.npz"
        with np.load(self.product("untraced"), allow_pickle=False) as z:
            xs = np.array(z["xsec_flat"])
        xs[0] = np.nextafter(xs[0], np.inf)
        np.savez(fake, xsec_flat=xs)
        rec = self.analyze(runs, fake)
        self.assertEqual(rec["G0"]["status"], "NOT REPRODUCED")
        self.assertEqual(rec["G1"]["status"], "NOT READ")

    def test_a_wrong_rs1_digest_is_trace_invalid(self):
        rec = self.analyze(sha="0" * 64)
        self.assertEqual(rec["G0"]["status"], "TRACE INVALID")

    def test_a_tampered_trace_is_trace_invalid(self):
        runs = self.copy_runs()
        p = runs / "fs2_base_b" / "fs2_b-_j-.div" / "op_w_push_k5.npy"
        a = np.load(p)
        a[0] += 1.0
        np.save(p, a)
        self.assertEqual(self.analyze(runs)["G0"]["status"], "TRACE INVALID")

    def test_a_consistent_change_to_one_base_is_repeat_broken(self):
        runs = self.copy_runs()
        div = runs / "fs2_base_b" / "fs2_b-_j-.div"
        p = div / "op_w_push_k5.npy"
        a = np.load(p)
        a[0] = np.nextafter(a[0], np.inf)
        np.save(p, a)
        resum(div, runs / "fs2_base_b" / "fs2_b-_j-.npz")
        rec = self.analyze(runs)
        self.assertEqual(rec["G0"]["status"], "REPEAT BROKEN")
        self.assertEqual(rec["G0"]["b_files_differing"], ["op_w_push_k5.npy"])
        self.assertEqual(rec["G1"]["status"], "NOT READ")

    # --- G1 on constructed jitter traces: the base itself, relabelled as jitter k, then one change ---------------

    def jitter_from_base(self, change=None, j_pass=True) -> Path:
        runs = self.copy_runs()
        for k in (1, 2, 3):
            src = runs / "fs2_base_a"
            dst = runs / f"fs2_j{k}"
            shutil.rmtree(dst)
            shutil.copytree(src, dst)
            (dst / "fs2_b-_j-.npz").rename(dst / f"fs2_b-_j{k}.npz")
            (dst / "fs2_b-_j-.div").rename(dst / f"fs2_b-_j{k}.div")
            div, prod = dst / f"fs2_b-_j{k}.div", dst / f"fs2_b-_j{k}.npz"
            tr = json.loads((div / "trace.json").read_text())
            tr["jitter_seed"] = k
            tr["J"] = {"pass": j_pass, "arrays": {}}
            (div / "trace.json").write_text(json.dumps(tr, indent=1, sort_keys=True) + "\n")
            with np.load(prod, allow_pickle=False) as z:
                arrays = {n: z[n] for n in z.files if n != "meta"}
                meta = json.loads(str(z["meta"]))
            meta["jitter_seed"] = k
            prod.unlink()
            np.savez_compressed(prod, **arrays, meta=json.dumps(meta))
            if change:
                change(div, prod, tr)
            resum(div, prod)
        return runs

    def label(self, runs, structure="declared"):
        rec = self.analyze(runs)
        self.assertEqual(rec["G0"]["status"], "HOLDS")
        return rec["G1"]["reading_declared" if structure == "declared" else "reading"], rec

    def test_no_divergence_with_j_reads_invalid_and_without_j_reads_jitter_not_applied(self):
        _, rec = self.label(self.jitter_from_base())
        self.assertEqual(rec["G1"]["reading"], "NO-DIVERGENCE")
        self.assertEqual(rec["G1"]["pairs"]["fs2_j1"]["first_declared"]["status"], "INVALID")
        _, rec = self.label(self.jitter_from_base(j_pass=False))
        self.assertEqual(rec["G1"]["pairs"]["fs2_j1"]["first_declared"]["status"], "JITTER NOT APPLIED")

    def test_an_xsec_change_alone_is_extraction_only(self):
        def change(div, prod, tr):
            xs = np.load(div / "xsec_flat.npy")
            xs[0] = np.nextafter(xs[0], np.inf)
            np.save(div / "xsec_flat.npy", xs)
            with np.load(prod, allow_pickle=False) as z:
                arrays = {n: z[n] for n in z.files if n != "meta"}
                meta = str(z["meta"])
            arrays["xsec_flat"] = xs
            prod.unlink()
            np.savez_compressed(prod, **arrays, meta=meta)
        self.assertEqual(self.label(self.jitter_from_base(change))[0], "EXTRACTION-ONLY")

    def test_an_operand_change_alone_is_update_first_at_its_stage(self):
        def change(div, prod, tr):
            p = div / "op_w_push_k2.npy"
            a = np.load(p)
            a[3] = np.nextafter(a[3], np.inf)
            np.save(p, a)
        lab, rec = self.label(self.jitter_from_base(change))
        self.assertEqual(lab, "UPDATE-FIRST")
        first = rec["G1"]["pairs"]["fs2_j1"]["first_declared"]
        self.assertEqual((first["role"], first["iteration"], first["where"]), ("clf2", 2, "loop"))

    def test_a_bin_change_is_input_crossing_first_at_the_refinement(self):
        def change(div, prod, tr):
            name = tr["fits"][0]["bins_file"]
            b = np.load(div / name)
            b[0, 0] = b[0, 0] + 1
            np.save(div / name, b)
        lab, rec = self.label(self.jitter_from_base(change))
        self.assertEqual(lab, "INPUT-CROSSING-FIRST")
        self.assertEqual(rec["G1"]["pairs"]["fs2_j2"]["first_declared"]["where"], "refinement")

    def edit_model(self, key, fit_index):
        def change(div, prod, tr):
            f = tr["fits"][fit_index]
            text = gzip.decompress((div / f["model_file"]).read_bytes()).decode().splitlines()
            i = next(n for n, ln in enumerate(text) if ln.startswith(f"{key}="))
            vals = text[i].split("=", 1)[1].split()
            vals[0] = repr(np.nextafter(float(vals[0]), np.inf))
            text[i] = f"{key}=" + " ".join(vals)
            (div / f["model_file"]).write_bytes(gzip.compress(("\n".join(text) + "\n").encode(), mtime=0))
        return change

    def test_a_leaf_value_change_is_leaf_only(self):
        self.assertEqual(self.label(self.jitter_from_base(self.edit_model("leaf_value", 1)))[0], "LEAF-ONLY")

    def test_a_threshold_value_change_is_structure_declared_but_not_bin_space(self):
        """The two structure definitions part exactly here: a threshold that moved in value but not in bin space."""
        runs = self.jitter_from_base(self.edit_model("threshold", 1))
        lab, rec = self.label(runs)
        self.assertEqual(lab, "STRUCTURE-FIRST")
        self.assertEqual(rec["G1"]["reading"], "NO-DIVERGENCE")  # A1: the primary reading is bin space
        self.assertTrue(rec["G1"]["pairs"]["fs2_j1"]["stages"][1]["threshold_values_differ"])

    def test_structure_precedes_leaf_values_within_a_stage(self):
        both = [self.edit_model("threshold", 1), self.edit_model("leaf_value", 1)]

        def change(div, prod, tr):
            for c in both:
                c(div, prod, tr)
        lab, rec = self.label(self.jitter_from_base(change))
        self.assertEqual(lab, "STRUCTURE-FIRST")
        self.assertEqual(rec["G1"]["reading"], "LEAF-ONLY")

    def test_a_scored_row_crossing_is_score_crossing_first(self):
        def change(div, prod, tr):
            f = next(f for f in tr["fits"] if f["role"] == "reg")
            text = gzip.decompress((div / f["model_file"]).read_bytes()).decode()
            trees = fdp.model_trees(text)
            feat = int(trees[0]["split_feature"].split()[0])
            th = float(trees[0]["threshold"].split()[0])
            p = div / f["scored"][0]["file"]
            X = np.load(p)
            side = X[:, feat] <= th
            i = int(np.flatnonzero(side)[0])
            X[i, feat] = np.nextafter(th, np.inf)
            np.save(p, X)
        lab, rec = self.label(self.jitter_from_base(change))
        self.assertEqual(lab, "SCORE-CROSSING-FIRST")
        self.assertEqual(rec["G1"]["pairs"]["fs2_j1"]["first_declared"]["role"], "reg")


@unittest.skipUnless(HAVE_LGBM, "LightGBM is not installed")
class Refusals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.shas = write_fixture(self.d, n=600, nb=120)

    def tearDown(self):
        self.tmp.cleanup()

    def test_two_pairs_in_one_process_refuse(self):
        rc, err = run(self.d, self.shas, "-:-,-:1", "x")
        self.assertEqual(rc, 2)
        self.assertIn("one pair per process", err)
        self.assertFalse((self.d / "runs" / "x").exists() and any((self.d / "runs" / "x").glob("*.npz")))

    def test_an_undeclared_jitter_refuses(self):
        rc, err = run(self.d, self.shas, "-:4", "x")
        self.assertEqual(rc, 2)

    def test_a_different_input_refuses(self):
        rc, err = run(self.d, self.shas, "-:-", "x", **{"--iters": "4"})
        self.assertEqual(rc, 2)

    def test_a_jitter_not_applied_refuses_and_writes_nothing(self):
        orig = s5e_trace.jitter_coords
        s5e_trace.jitter_coords = lambda x, seed, edges=None: np.asarray(x, np.float32).astype(np.float64)
        try:
            rc, err = run(self.d, self.shas, "-:1", "x")
        finally:
            s5e_trace.jitter_coords = orig
        self.assertEqual(rc, 5)
        self.assertIn("JITTER NOT APPLIED", err)
        self.assertEqual(list((self.d / "runs" / "x").glob("*.npz")), [])

    def test_the_install_restores_every_name(self):
        import argparse
        import s5p_numerics
        names = [(s5p_numerics, "jittered"), (s5p_numerics, "unfold_one"), (onc, "make_estimators"),
                 (s5n_pseudo, "recorded_classifier"), (s5n_pseudo, "refinement_evidence"),
                 (s5n_pseudo, "write_product"), (argparse.ArgumentParser, "parse_args")]
        before = [getattr(m, k) for m, k in names]
        with fdp.install():
            pass
        self.assertEqual(before, [getattr(m, k) for m, k in names])


@unittest.skipUnless(HAVE_LGBM, "LightGBM is not installed")
class Partition(unittest.TestCase):
    def test_a_partition_is_reused_only_for_the_same_matrix_and_parameters(self):
        rng = np.random.default_rng(3)
        X1 = rng.integers(0, 50, (400, 5)).astype(np.float32)
        X2 = X1.copy()
        X2[0, 0] += 0.5
        params = {"num_threads": 1, "verbose": -1, "deterministic": True}
        with tempfile.TemporaryDirectory() as d:
            tr = fdp.Trace(Path(d))
            n1, b1 = tr.bins_for("clf1", X1, params)
            self.assertEqual(tr.bins_for("clf1", X1.copy(), params)[0], n1)
            n2, b2 = tr.bins_for("clf1", X2, params)
            self.assertNotEqual(n2, n1)
            self.assertNotEqual(tr.bins_for("clf1", X2, {**params, "max_bin": 63})[0], n2)
            self.assertEqual(b1.shape, X1.shape)


class JobScript(unittest.TestCase):
    """sbatch_fs2.sh run locally on a stand-in deploy whose probe writes one product per task and whose analysis writes
    its record (or fails on demand)."""

    def setUp(self):
        import os
        import subprocess
        self.os, self.sp = os, subprocess
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.D, self.OUT, self.stub = t / "deploy", t / "out", t / "stub"
        (self.D / "nd-unfolding").mkdir(parents=True)
        self.stub.mkdir()
        (self.stub / "lightgbm.py").write_text("__version__ = 'stub'\n")
        (self.stub / "scipy.py").write_text("")
        (self.D / "setup_salloc_env.sh").write_text(f"export PYTHONPATH={self.stub}\n")
        (self.D / "nd-unfolding" / "fs_divergence_probe.py").write_text(
            "import sys, pathlib\n"
            "if 'FAIL' in sys.argv: sys.exit(3)\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True, exist_ok=True)\n"
            "(out / 'fs2_b-_j-.npz').write_text('p')\n")
        (self.D / "nd-unfolding" / "fs_divergence_analyze.py").write_text(
            "import sys, os, pathlib\n"
            "if os.environ.get('FS2_TEST_ANALYZE_FAIL'): sys.exit(4)\n"
            "a = sys.argv; out = pathlib.Path(a[a.index('--out') + 1])\n"
            "pathlib.Path(a[a.index('--rs1-base') + 1]).write_text('copy')\n"
            "out.write_text('{}')\nprint('{\"G0\": \"HOLDS\"}')\n")
        subprocess.run(["git", "init", "-q", str(self.D)], check=True)
        subprocess.run(["git", "-C", str(self.D), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.D), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "d"],
                       check=True)
        self.pin = subprocess.run(["git", "-C", str(self.D), "rev-parse", "HEAD"], capture_output=True, text=True,
                                  check=True).stdout.strip()
        self.OUT.mkdir()
        self.time = t / "time.sh"
        self.time.write_text('#!/bin/bash\nshift 3\nexec "$@"\n')
        self.time.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def queue(self, ids=tuple(t for t, _ in fdp.TASKS), fail=(), script="fs_divergence_probe.py"):
        rows = ["# id\tunfolds\tscript\targv"]
        for i in ids:
            argv = ["run", "--", "--out", str(self.OUT / "runs" / i)] + (["FAIL"] if i in fail else [])
            rows.append("\t".join([i, "1", script, *argv]))
        (self.OUT / "queue.tsv").write_text("\n".join(rows) + "\n")

    def job(self, pin=None, sha="a" * 64, **env):
        e = dict(self.os.environ, FS2_TIME_BIN=str(self.time), **env)
        script = self.os.environ.get("FS2_SBATCH", str(ND / "sbatch_fs2.sh"))  # a mutation harness's copy
        return self.sp.run(["bash", script, str(self.D), pin or self.pin, str(self.OUT), "/src/rs1.npz", sha],
                           capture_output=True, text=True, env=e)

    def test_five_tasks_then_the_analysis_write_done(self):
        self.queue()
        r = self.job()
        self.assertEqual(r.returncode, 0, r.stderr)
        done = json.loads((self.OUT / "log" / "DONE").read_text())
        self.assertEqual((done["pin"], done["tasks"], done["ended"], done["analyze_rc"]), (self.pin, 5, 5, 0))
        sums = (self.OUT / "log" / "SHA256SUMS").read_text()
        for task, _ in fdp.TASKS:
            self.assertIn(f"runs/{task}/fs2_b-_j-.npz", sums)
        self.assertIn("read/fs2-read.json", (self.OUT / "log" / "READ-SHA256SUMS").read_text())

    def test_a_failed_task_stops_before_the_analysis(self):
        self.queue(fail=("fs2_j2",))
        r = self.job()
        self.assertEqual(r.returncode, 1)
        self.assertTrue((self.OUT / "log" / "FAILED").read_text().startswith("rc="))
        self.assertFalse((self.OUT / "log" / "DONE").exists())
        self.assertFalse((self.OUT / "read").exists())
        self.assertTrue((self.OUT / "log" / "SHA256SUMS").exists())

    def test_a_failed_analysis_leaves_no_done(self):
        self.queue()
        r = self.job(FS2_TEST_ANALYZE_FAIL="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("analyze rc=4", (self.OUT / "log" / "FAILED").read_text())
        self.assertFalse((self.OUT / "log" / "DONE").exists())

    def test_a_queue_naming_another_script_fails_its_task(self):
        self.queue(script="other.py")
        self.assertEqual(self.job().returncode, 1)
        self.assertFalse((self.OUT / "log" / "DONE").exists())

    def test_refusals_write_nothing(self):
        self.queue(ids=[t for t, _ in fdp.TASKS][:4])
        self.assertEqual(self.job().returncode, 2)          # four tasks, not five
        self.queue()
        self.assertEqual(self.job(pin="0" * 40).returncode, 2)
        self.assertEqual(self.job(sha="xyz").returncode, 2)
        self.assertEqual(self.job(sha="a" * 63).returncode, 2)
        self.assertFalse((self.OUT / "log").exists())
        (self.OUT / "runs").mkdir()
        self.assertEqual(self.job().returncode, 2)          # a run root that exists
        (self.OUT / "runs").rmdir()
        (self.OUT / "log").mkdir()
        self.assertEqual(self.job().returncode, 2)          # a log that exists

    def test_a_dirty_deploy_or_no_lightgbm_is_refused(self):
        self.queue()
        (self.stub / "lightgbm.py").unlink()
        r = self.job()
        self.assertEqual(r.returncode, 7, r.stderr)
        self.assertFalse((self.OUT / "runs").exists())
        (self.D / "nd-unfolding" / "fs_divergence_probe.py").write_text("changed\n")
        import shutil as sh
        sh.rmtree(self.OUT / "log")
        self.assertEqual(self.job().returncode, 2)


class Copy(unittest.TestCase):
    def test_the_copy_refuses_a_wrong_pin_and_an_existing_target(self):
        with tempfile.TemporaryDirectory() as t:
            src, dst = Path(t) / "src.npz", Path(t) / "dst.npz"
            src.write_bytes(b"rs1 base")
            sha = hashlib.sha256(b"rs1 base").hexdigest()
            with self.assertRaises(fda.TraceInvalid):
                fda.copy_noatime(src, dst, "0" * 64, noatime=False)
            self.assertFalse(dst.exists())
            self.assertEqual(fda.copy_noatime(src, dst, sha, noatime=False), sha)
            self.assertEqual(dst.read_bytes(), b"rs1 base")
            with self.assertRaises(FileExistsError):
                fda.copy_noatime(src, dst, sha, noatime=False)
            link = Path(t) / "link.npz"
            link.symlink_to(src)
            with self.assertRaises(OSError):
                fda.copy_noatime(link, Path(t) / "x.npz", sha, noatime=False)


class Queue(unittest.TestCase):
    def test_the_queue_is_the_declared_five(self):
        a = types.SimpleNamespace(npz=Path("/in.npz"), bkg=Path("/bkg.npz"), runs=Path("/root/runs"),
                                  expect_npz_sha256="a" * 64, expect_bkg_sha256="b" * 64)
        lines = fdp.task_lines(a)[1:]
        self.assertEqual([ln.split("\t")[0] for ln in lines], [t for t, _ in fdp.TASKS])
        pairs = [next(x for x in ln.split("\t") if x.startswith("--pairs=")) for ln in lines]
        self.assertEqual(pairs, ["--pairs=-:-", "--pairs=-:-", "--pairs=-:1", "--pairs=-:2", "--pairs=-:3"])
        for ln in lines:
            cols = ln.split("\t")
            self.assertIn("--threads", cols)
            self.assertEqual(cols[cols.index("--threads") + 1], "32")
            self.assertEqual(cols[cols.index("--pseudo-seed") + 1], "990000")
            self.assertEqual(cols[cols.index("--config") + 1], "R")


CONNECT = (ND.parent / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
           "fix-study-20261209/step2/connect")
# cov2d's protected entries 9 and 10 (the originals of the stability input), and the original roots they sit under.
# cov2d runs its own fence of the package at M against all 36 entries; this test keeps these two out of the code.
PROTECTED = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz",
             "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz")
PROTECTED_ROOTS = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold", "/pscratch/sd/j/josephrb/s5c-20260924")
ALLOWED = ("/pscratch/sd/j/josephrb/fs2-debug-20261210", "/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs",
           "/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A0")
PATH_TOKEN = re.compile(r"(?<![\w:/.$])/[\w.*?\[\]-]+(?:/[\w.*?\[\]-]*)*")


def _under(p: str, root: str) -> bool:
    return p == root or p.startswith(root.rstrip("/") + "/")


class Paths(unittest.TestCase):
    """The director's condition (e) / cov2d's condition A: the package never names an original of the stability input,
    a path under its roots, or an ancestor of one; every /pscratch path it names lies under the three allowed roots."""

    FILES = (ND / "sbatch_fs2.sh", ND / "fs_divergence_probe.py", ND / "fs_divergence_analyze.py",
             CONNECT / "fs2_submit.sh", CONNECT / "fs2_submit.template.sh", CONNECT / "fs2_launch.sh",
             CONNECT / "gen_fs2_connect.py")

    def check_text(self, where, text):
        self.assertNotIn("s5c-20260924", text, where)
        self.assertNotIn("MINERvA-OmniFold/nd-unfolding", text, where)
        for tok in PATH_TOKEN.findall(text):
            p = tok.rstrip("/.") or "/"
            for prot in PROTECTED + PROTECTED_ROOTS:
                self.assertFalse(_under(p, prot) or _under(prot, p), f"{where}: {tok} meets {prot}")
            if _under(p, "/pscratch"):
                self.assertFalse(set(p) & set("*?["), f"{where}: a glob {tok}")
                self.assertTrue(any(_under(p, a) for a in ALLOWED), f"{where}: {tok} is outside the allowed roots")

    def test_the_package_names_no_protected_path(self):
        for f in self.FILES:
            self.check_text(str(f), f.read_text())

    def test_the_submit_script_reads_the_staged_inputs(self):
        for f in (CONNECT / "fs2_submit.sh", CONNECT / "fs2_submit.template.sh"):
            v = {}
            for m in re.finditer(r"^([A-Z_]+)=(\S+)$", f.read_text(), re.M):
                v[m.group(1)] = re.sub(r"\$([A-Z_]+)", lambda r: v[r.group(1)], m.group(2))
            self.assertEqual(v["NPZ"], ALLOWED[1] + "/of_inputs_5d.npz", f)
            self.assertEqual(v["BKG"], ALLOWED[1] + "/bkg_dump.npz", f)
            a = types.SimpleNamespace(npz=Path(v["NPZ"]), bkg=Path(v["BKG"]), runs=Path(v["NEW"]) / "runs",
                                      expect_npz_sha256=v["NPZ_SHA"], expect_bkg_sha256=v["BKG_SHA"])
            self.check_text(f"{f} queue", "\n".join(fdp.task_lines(a)))

    def test_the_submit_script_asks_for_debug_and_checks_it(self):
        """The director's debug-QOS fallback (2026-12-10): both sbatch calls carry --qos=$QOS with QOS=debug, and the
        post-submit check cancels unless scontrol reads QOS or QOS_<suffix> beside the TimeLimit."""
        for f in (CONNECT / "fs2_submit.sh", CONNECT / "fs2_submit.template.sh"):
            text = f.read_text()
            self.assertEqual(re.findall(r"^QOS=(\S+)$", text, re.M), ["debug"], f)
            calls = [ln for ln in text.splitlines() if ln.lstrip().startswith("sbatch ")]
            self.assertEqual(len(calls), 2, f)
            for ln in calls:
                self.assertIn("--time=$TLIMIT --qos=$QOS ", ln, f)
            self.assertIn('case "$qos" in "$QOS"|"$QOS"_*) qos_ok=1 ;; *) qos_ok=0 ;; esac', text, f)
            self.assertIn('if [ "$tl" != "$TLIMIT" ] || [ "$qos_ok" != 1 ]; then', text, f)

    def test_the_launch_refuses_without_a_window_token(self):
        """cov2d's rule (2026-12-10): no sbatch outside a held window. The launcher refuses a missing or malformed token
        before any network step (here the submit sha is wrong too, so nothing could connect even if the check fell)."""
        import subprocess
        for args in ([], ["ACK-COV2D-"], ["ack-cov2d-x"], ["ACK-COV2D-x;id"], ["ACK-COV2D-" + "a" * 81]):
            r = subprocess.run(["bash", str(CONNECT / "fs2_launch.sh"), "0" * 64, "a" * 40, *args],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2, args)
            self.assertNotIn("perlmutter status", r.stdout, args)
            # the token check itself refused, not the later sha check (a real sha here could reach the network)
            self.assertIn("refusing: the token", r.stderr, args)
            self.assertNotIn("refusing: fs2_submit.sh is", r.stderr, args)
        r = subprocess.run(["bash", str(CONNECT / "fs2_launch.sh"), "0" * 64, "a" * 40, "ACK-COV2D-FS2-20261210T010000Z"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("refusing: fs2_submit.sh is", r.stderr)  # a good token reaches the sha check, which refuses

    def test_the_submit_script_requires_the_token_and_logs_the_jobid_line(self):
        for f in (CONNECT / "fs2_submit.sh", CONNECT / "fs2_submit.template.sh"):
            text = f.read_text()
            self.assertIn('[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]{1,80}$ ]] || { rm -f -- "$SELF"; exit 9; }', text, f)
            self.assertLess(text.index("[[ $TOKEN =~"), text.index('mkdir "$NEW"'), f)
            self.assertIn('echo "cov2d window token $TOKEN"', text, f)
            self.assertIn('scontrol show job "$job" | head -1', text, f)

    def test_the_check_refuses_each_kind(self):
        for bad in (PROTECTED[0], "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/other.npz",
                    "/pscratch/sd/j/josephrb", "/pscratch/sd/j/josephrb/*/runs", "/pscratch/sd/j/josephrb/elsewhere/x",
                    "ROOT=/pscratch/sd/j/josephrb/MINERvA-OmniFold"):
            with self.assertRaises(AssertionError, msg=bad):
                self.check_text("probe", f"x {bad} y")
        self.check_text("probe", f"x {ALLOWED[0]}/runs y /usr/bin/python3 https://github.com/a/b.git")


if __name__ == "__main__":
    unittest.main()
