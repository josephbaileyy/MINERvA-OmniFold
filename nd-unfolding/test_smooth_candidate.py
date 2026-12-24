"""Contract tests for smooth manifests, fits, and the command-line guard."""

import ast
import builtins
import copy
import hashlib
import inspect
import importlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import mock

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import smooth_candidate as smooth
import spl_refine as spl
import srff_refine as srff

EXPECTED_ROWS = 3289238
EXPECTED_SOURCE = "fs4-manifest-full.json sha256 7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
SCALARS = dict(n_rows=EXPECTED_ROWS, D=64, c=1e-3, seed=7, tol=1e-10, max_iter=100, threads=1)
DEFORM_SHA = "a" * 64
BAD_SHA = "0" * 64
BASE_CODE = {"s5n_pseudo.py": "b" * 64}
C3P_SCALARS = dict(n_rows=EXPECTED_ROWS, c=1e-3, tol=1e-10, max_iter=100, threads=1)
KNOT_FIELDS = ("axis_knots", "pair_knots")
MAIN_FAILURES = (
    "bad npz sha", "bad bkg sha", "missing npz", "bad npz path", "bad bkg path",
    "missing background field", "template mismatch", "tampered config sha", "missing config sha",
)


def refinement_evidence(signed_w, w_ref, g, frac, params, seconds) -> dict:
    """Contract control C1: what the refinement did to this product's measured side."""
    pos, neg = signed_w > 0, signed_w < 0
    factor = 2.0 * g - 1.0
    clipped = factor < 0
    s = float(w_ref.sum())
    return {
        "ran": True,
        "n_positive": int(pos.sum()), "n_negative": int(neg.sum()),
        "sum_positive": float(signed_w[pos].sum()), "sum_negative": float(signed_w[neg].sum()),
        "signed_sum": float(signed_w.sum()), "refined_sum": s,
        "refined_over_signed": s / float(signed_w.sum()),
        "clipped_fraction": float(frac), "n_clipped": int(clipped.sum()),
        "clipped_signed_mass": float((np.abs(signed_w) * factor)[clipped].sum()),
        "refined_on_negative_rows": float(w_ref[neg].sum()),
        "g_min": float(g.min()), "g_max": float(g.max()),
        "n_eff_signed_abs": float(np.abs(signed_w).sum() ** 2 / np.square(signed_w).sum()),
        "n_eff_refined": float(s ** 2 / np.square(w_ref).sum()) if s > 0 else 0.0,
        "classifier_params": {k: params.get(k) for k in sorted(params) if k not in ("objective", "class_weight", "importance_type")},
        "seconds": round(seconds, 3),
    }


def fid_mask(coords: np.ndarray, edges: list) -> np.ndarray:
    """The driver's _fid_mask: inside [first, last) edge on every axis."""
    m = np.ones(coords.shape[0], bool)
    for k, e in enumerate(edges):
        m &= (coords[:, k] >= e[0]) & (coords[:, k] < e[-1])
    return m


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(values):
    return hashlib.sha256(np.asarray(values, dtype=np.float64).tobytes()).hexdigest()


def base_params(estimator_seed, threads):
    return dict(random_state=estimator_seed + 3, n_jobs=threads, n_estimators=100, num_leaves=8)


class SmoothCandidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.config = self.tmp / "config.json"
        self.template = np.array([[1.0] * 5, [3.0] * 5])
        self.doc = smooth.build_c2_manifest(self.template, **SCALARS)
        self.pin = self.write_config(self.doc)
        self.feat = np.array([[2] * 5, [np.nan] * 5, [2] * 5, [1] * 5, [3] * 5], dtype=np.float32)
        self.weights = np.array([1_500_000_000, 0, -1_000_000_000, 1_000_000_000, -300_000_000],
                                dtype=np.int32)

        self.pseudo = ModuleType("s5n_pseudo")
        self.pseudo.refine = mock.Mock(name="original refine")
        self.pseudo.refine_params = base_params
        self.pseudo.refinement_evidence = refinement_evidence
        self.pseudo.code_digests = BASE_CODE.copy
        self.pseudo.sha256_path = lambda path: DEFORM_SHA if path.name == "s5e_deform.py" else file_sha(path)
        self.pseudo.main = mock.Mock(name="s5n_pseudo.main")
        self.pseudo.fid_mask = fid_mask
        self.pseudo.s5c_unfold = SimpleNamespace(load_inputs=mock.Mock(name="load_inputs"))
        self.deform = ModuleType("s5e_deform")
        self.deform.install_ratio_truth = mock.Mock(name="install_ratio_truth")
        self.before_pseudo = vars(self.pseudo).copy()
        self.before_deform = vars(self.deform).copy()
        self.enterContext(mock.patch.dict(sys.modules, s5n_pseudo=self.pseudo, s5e_deform=self.deform))
        sys.modules.pop("s5e_candidate", None)

    def write_config(self, doc):
        smooth.write_manifest(doc, self.config)
        return file_sha(self.config)

    def assert_untouched(self):
        self.assertEqual(vars(self.pseudo), self.before_pseudo)
        self.assertEqual(vars(self.deform), self.before_deform)
        self.deform.install_ratio_truth.assert_not_called()
        self.pseudo.main.assert_not_called()

    def install_c2(self):
        smooth.install("C2", self.config, self.pin, self.template, EXPECTED_ROWS)

    def b0_digests(self, candidate="B0", override=None):
        return {
            **BASE_CODE, "s5e_candidate.py": file_sha(HERE / "s5e_candidate.py"),
            "s5e_deform.py": DEFORM_SHA, "candidate": candidate,
            "candidate_refine_override": {} if override is None else override,
        }

    def c2_digests(self):
        return {
            **self.b0_digests(), "candidate": "C2", "config_sha256": self.pin,
            "smooth_candidate.py": file_sha(HERE / "smooth_candidate.py"),
            "srff_refine.py": file_sha(HERE.parent / "2d-unfolding" / "srff_refine.py"),
        }

    def test_manifest_exact_bytes_and_rewrite(self):
        rng = np.random.default_rng(SCALARS["seed"])
        expected = dict(schema="smooth-config-c2/1", module="srff_refine.py",
                        n_rows_source=EXPECTED_SOURCE, **SCALARS)
        arrays = {
            "mean": [2.0] * 5, "sd": [1.0] * 5,
            "freq": rng.standard_normal((64, 5)).tolist(),
            "phase": rng.uniform(0.0, 2.0 * np.pi, 64).tolist(),
        }
        for name, array in arrays.items():
            expected[name] = array
            expected[f"{name}_sha256"] = array_sha(array)
        expected_bytes = (json.dumps(expected, sort_keys=True, indent=1) + "\n").encode("utf-8")
        self.assertEqual(self.config.read_bytes(), expected_bytes)
        self.assertEqual(smooth.CANDIDATES, ("C2", "C3P", "C4"))
        self.assertEqual(smooth.N_ROWS, EXPECTED_ROWS)
        self.assertEqual(smooth.N_ROWS_SOURCE, EXPECTED_SOURCE)
        self.assertNotIn("\n", smooth.N_ROWS_SOURCE)
        loaded = smooth.load_manifest(self.config, self.pin)
        self.assertEqual(loaded["schema"], "smooth-config-c2/1")
        self.assertEqual(loaded["module"], "srff_refine.py")
        self.assertEqual(self.write_config(loaded), self.pin)
        self.assertEqual(self.config.read_bytes(), expected_bytes)

    def test_build_refusals(self):
        for template in ([], np.empty((0, 5)), np.ones((2, 4)), np.ones((2, 5)),
                         [["invalid"] * 5], np.full((2, 5), np.nan),
                         np.broadcast_to([[1e308], [-1e308]], (2, 5))):
            with self.subTest(template=template), self.assertRaises(smooth.SmoothRefusal):
                smooth.build_c2_manifest(template, **SCALARS)
        for count in (EXPECTED_ROWS - 1, EXPECTED_ROWS + 1):
            with self.subTest(count=count), self.assertRaises(smooth.SmoothRefusal):
                smooth.build_c2_manifest(self.template, **dict(SCALARS, n_rows=count))
        with self.assertRaises(smooth.SmoothRefusal):
            smooth.build_c2_manifest(self.template, **dict(SCALARS, seed=-1))
        with mock.patch.object(smooth, "draw_frequencies", side_effect=RuntimeError("draw failed")):
            with self.assertRaises(smooth.SmoothRefusal):
                smooth.build_c2_manifest(self.template, **SCALARS)
            with self.assertRaises(smooth.SmoothRefusal):
                smooth.load_manifest(self.config, self.pin)

    def test_unreadable_or_invalid_manifest(self):
        with self.assertRaises(smooth.SmoothRefusal):
            smooth.load_manifest(self.tmp / "missing.json", self.pin)
        with self.assertRaises(smooth.SmoothRefusal):
            smooth.load_manifest(self.config, BAD_SHA)
        for content in (b"{", b"\xff", b"[]"):
            with self.subTest(content=content), self.assertRaises(smooth.SmoothRefusal):
                self.config.write_bytes(content)
                smooth.load_manifest(self.config, file_sha(self.config))

    def test_load_rejects_missing_and_invalid_fields(self):
        for field in self.doc:
            doc = self.doc.copy()
            del doc[field]
            with self.subTest(missing=field), self.assertRaises(smooth.SmoothRefusal):
                smooth.load_manifest(self.config, self.write_config(doc))
        invalid = {
            "schema": ("other",), "module": ("other.py",), "n_rows_source": (EXPECTED_SOURCE + "\n",),
            "n_rows": (EXPECTED_ROWS - 1, EXPECTED_ROWS + 1, float(EXPECTED_ROWS)),
            "D": (63, 64.0, True), "c": (0, 0.1, "0.001", float("nan")),
            "tol": (False, 0, -1, "1e-10", float("inf"), float("nan"), 10**400),
        }
        for field in ("seed", "max_iter", "threads"):
            invalid[field] = (True, 0, -1, 1.5, "1")
        for field in ("mean", "sd", "freq", "phase"):
            invalid[field] = ([], [["invalid"]], float("nan"))
            invalid[f"{field}_sha256"] = (BAD_SHA,)
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(smooth.SmoothRefusal):
                    doc = dict(self.doc, **{field: value})
                    smooth.load_manifest(self.config, self.write_config(doc))
        for value in (0.0, -1.0):
            doc = copy.deepcopy(self.doc)
            doc["sd"][0] = value
            doc["sd_sha256"] = array_sha(doc["sd"])
            with self.subTest(sd=value), self.assertRaises(smooth.SmoothRefusal):
                smooth.load_manifest(self.config, self.write_config(doc))

    def test_one_ulp_manifest_changes(self):
        for field in ("mean", "sd", "freq", "phase"):
            doc = copy.deepcopy(self.doc)
            entries = doc[field][0] if field == "freq" else doc[field]
            entries[0] = float(np.nextafter(entries[0], np.inf))
            with self.subTest(field=field, rehashed=False), self.assertRaises(smooth.SmoothRefusal):
                smooth.load_manifest(self.config, self.write_config(doc))
            doc[f"{field}_sha256"] = array_sha(doc[field])
            pin = self.write_config(doc)
            with self.subTest(field=field, rehashed=True):
                if field in ("freq", "phase"):
                    with self.assertRaisesRegex(smooth.SmoothRefusal, "seeded draw"):
                        smooth.load_manifest(self.config, pin)
                else:
                    smooth.load_manifest(self.config, pin)
                    with self.assertRaisesRegex(smooth.SmoothRefusal, "template statistics differ"):
                        smooth.install("C2", self.config, pin, self.template, EXPECTED_ROWS)
            self.assert_untouched()

    def test_template_rows_selects_positive_template_weights(self):
        class TemplateOnly(dict):
            def __getitem__(self, key):
                self_test.assertIn(key, ("tmpl", "tmpl_w"))
                return super().__getitem__(key)

        self_test = self
        feat = np.arange(20, dtype=np.int32).reshape(4, 5)
        exp = TemplateOnly(tmpl=feat, tmpl_w=np.array([2, 0, -1, 1]),
                           obs=object(), obs_counts=object(), measured=object(), n_rows=4)
        rows, count = smooth.template_rows(exp)
        self.assertEqual(rows.dtype, np.float64)
        np.testing.assert_array_equal(rows, feat[[0, 3]])
        self.assertEqual(count, EXPECTED_ROWS)

    def test_import_and_install_refusals_have_no_side_effects(self):
        runpy.run_path(str(HERE / "smooth_candidate.py"), run_name="not_main")
        self.assertNotIn("s5e_candidate", sys.modules)
        self.assert_untouched()
        changed = self.template.copy()
        changed[-1, 0] = np.nextafter(changed[-1, 0], np.inf)
        self.assertNotEqual(changed.std(axis=0).tobytes(), self.template.std(axis=0).tobytes())
        bad = (
            ("unknown", self.pin, self.template, EXPECTED_ROWS),
            ("C2", BAD_SHA, self.template, EXPECTED_ROWS),
            ("C2", self.pin, np.empty((0, 5)), EXPECTED_ROWS),
            ("C2", self.pin, np.full((2, 5), np.nan), EXPECTED_ROWS),
            ("C2", self.pin, changed, EXPECTED_ROWS),
            ("C2", self.pin, self.template, EXPECTED_ROWS - 1),
            ("C2", self.pin, self.template, EXPECTED_ROWS + 1),
        )
        original_import = builtins.__import__

        def check_import(name, *args, **kwargs):
            self.assertNotIn(name, ("s5e_candidate", "s5n_pseudo"))
            return original_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=check_import):
            for candidate, pin, feat, count in bad:
                with self.subTest(candidate=candidate, pin=pin, feat=feat, count=count):
                    with self.assertRaises(smooth.SmoothRefusal):
                        smooth.install(candidate, self.config, pin, feat, count)
                    self.assert_untouched()

    def test_c2_changes_only_refine_and_digests_after_b0(self):
        s5e = importlib.import_module("s5e_candidate")
        self.assert_untouched()
        original_install = s5e.install
        after_b0 = {}

        def record_b0(candidate):
            result = original_install(candidate)
            after_b0.update(vars(self.pseudo))
            return result

        with mock.patch.object(s5e, "install", side_effect=record_b0) as install:
            self.install_c2()
        install.assert_called_once_with("B0")
        self.deform.install_ratio_truth.assert_called_once_with(self.pseudo)
        self.assertEqual(after_b0["code_digests"](), self.b0_digests())
        self.assertEqual(set(vars(self.pseudo)), set(after_b0))
        for key, value in after_b0.items():
            if key in ("refine", "code_digests"):
                self.assertIsNot(getattr(self.pseudo, key), value)
            else:
                self.assertIs(getattr(self.pseudo, key), value)
        self.assertEqual(self.pseudo.code_digests(), self.c2_digests())

        for candidate, override in (("B0", {}), ("R", {"n_estimators": 400, "num_leaves": 31})):
            with self.subTest(candidate=candidate):
                vars(self.pseudo).update(self.before_pseudo)
                self.assertEqual(s5e.install(candidate), override)
                self.assertEqual(self.pseudo.refine_params(42, 3), {**base_params(42, 3), **override})
                self.assertEqual(self.pseudo.code_digests(), self.b0_digests(candidate, override))
                self.assertIs(self.pseudo.refine, self.before_pseudo["refine"])

    def test_refine_matches_direct_fit_and_evidence(self):
        self.install_c2()
        keep = self.weights != 0
        signed = self.weights[keep].astype(np.float64)
        info = {}
        options = {name: np.array(self.doc[name], dtype=np.float64) for name in ("mean", "sd", "freq", "phase")}
        params = {name: SCALARS[name] for name in ("D", "c", "seed", "tol", "max_iter", "threads")}
        params["lam"] = SCALARS["c"] * EXPECTED_ROWS
        options.update({name: params[name] for name in ("lam", "threads", "tol", "max_iter")})
        w, g, frac = srff.refine_stay_positive_srff(
            self.feat[keep].astype(np.float64), signed, **options, overlap_info=info,
        )
        with (
            mock.patch.object(smooth, "refine_stay_positive_srff", wraps=srff.refine_stay_positive_srff) as fit,
            mock.patch.object(self.pseudo, "refinement_evidence", wraps=refinement_evidence) as evidence,
            mock.patch.object(smooth.time, "perf_counter", side_effect=(10.0, 10.125)),
        ):
            weights, ev = self.pseudo.refine(self.feat, self.weights, estimator_seed=91, threads=1)
        self.assertEqual(weights.shape, self.weights.shape)
        self.assertEqual(weights.dtype, np.float64)
        np.testing.assert_array_equal(weights[~keep], 0.0)
        self.assertEqual(weights[keep].tobytes(), w.tobytes())
        self.assertIs(fit.call_args.args[1], evidence.call_args.args[0])
        self.assertEqual(fit.call_args.args[1].dtype, np.float64)
        identity = ev.pop("identity")
        self.assertEqual(ev, refinement_evidence(signed, w, g, frac, params, 0.125))
        self.assertEqual(identity, {
            "candidate": "C2", "module": "srff_refine.py", "module_sha256": self.c2_digests()["srff_refine.py"],
            "config_sha256": self.pin, "seed": params["seed"], "threads": 1, "D": params["D"],
            "lam": params["lam"], "n_rows_pinned": EXPECTED_ROWS, "n_rows_fit": len(signed),
            "n_dropped": len(self.weights) - len(signed), "frac_clipped": float(frac), "seconds": 0.125,
            "overlap_path": info["overlap_path"], "overlap_k": info["k"], "overlap_seed": info["seed"],
            "overlap_n_rows": info["n_rows"],
        })
        self.assertEqual(identity["overlap_k"], srff.OVERLAP_K)
        self.assertEqual(identity["overlap_seed"], srff.OVERLAP_SEED)
        self.assertEqual(identity["overlap_n_rows"], len(signed))
        self.assertEqual(self.pseudo.code_digests(), self.c2_digests())

    def test_fit_gets_tol_and_max_iter_from_manifest(self):
        doc = smooth.build_c2_manifest(self.template, **dict(SCALARS, tol=3e-7, max_iter=137))
        self.pin = self.write_config(doc)
        self.install_c2()
        with mock.patch.object(smooth, "refine_stay_positive_srff", wraps=srff.refine_stay_positive_srff) as fit:
            self.pseudo.refine(self.feat, self.weights, 42, 1)
        fit.assert_called_once()
        self.assertEqual((fit.call_args.kwargs["tol"], fit.call_args.kwargs["max_iter"]), (3e-7, 137))

    def test_float64_rows_are_not_rounded(self):
        """Jittered rows are float64: neither the template nor the fit's features may pass through float32."""
        self.template = self.template * 1.1 + 0.1
        self.assertNotEqual(self.template.astype(np.float32).astype(np.float64).tobytes(), self.template.tobytes())
        doc = smooth.build_c2_manifest(self.template, **SCALARS)
        self.assertEqual(doc["mean"], self.template.mean(axis=0).tolist())
        self.assertEqual(doc["sd"], self.template.std(axis=0).tolist())
        self.pin = self.write_config(doc)
        self.install_c2()
        feat = np.array([[1.3] * 5, [2.1] * 5, [3.3] * 5, [2.7] * 5])
        with mock.patch.object(smooth, "refine_stay_positive_srff", wraps=srff.refine_stay_positive_srff) as fit:
            self.pseudo.refine(feat, np.array([3, -1, 2, -1], dtype=np.int32), 42, 1)
        self.assertEqual(fit.call_args.args[0].tobytes(), feat.tobytes())

    def test_refine_refusals(self):
        self.install_c2()
        with mock.patch.object(smooth, "refine_stay_positive_srff") as fit:
            with self.assertRaises(smooth.SmoothRefusal):
                self.pseudo.refine(self.feat, self.weights, 42, 2)
            with self.assertRaises(smooth.SmoothRefusal):
                self.pseudo.refine(self.feat, self.weights, 42, 1, refine_fn=object())
            with self.assertRaises(smooth.SmoothRefusal):
                signed = np.array([2, 0, -1, -1, 0], dtype=np.int32)
                self.pseudo.refine(self.feat, signed, 42, 1)
            fit.assert_not_called()
        with self.assertRaisesRegex(smooth.SmoothRefusal, "convex hulls"):
            self.pseudo.refine(self.template, np.array([2, -1], dtype=np.int32), 42, 1)

    def main_args(self, *route, failure=None):
        npz = self.tmp / "inputs.npz"
        bkg = self.tmp / "background.npz"
        np.savez(npz, unused=np.array([0]))
        background = np.concatenate((self.template, [[9.0] * 5, [0.5] * 5, [2.5] * 5]))
        weights = np.array([1, 7, 2, 0, -1], dtype=np.int32)
        if failure == "template mismatch":
            background[0] += 0.25
        contents = dict(bkg_reco=background, bkg_w=weights, bkg_nd=np.zeros(1))
        if failure == "missing background field":
            del contents["bkg_nd"]
        np.savez(bkg, **contents)
        self.pseudo.s5c_unfold.load_inputs.return_value = {
            "edges": [[0, 4]] * 5, "measured": np.array([[1.75] * 5]),
        }
        npz_path = self.tmp / "missing-input.npz" if failure == "bad npz path" else npz
        bkg_path = self.tmp / "missing-background.npz" if failure == "bad bkg path" else bkg
        pin = BAD_SHA if failure == "tampered config sha" else self.pin
        rest = [
            "--bkg", str(bkg_path), "--expect-npz-sha256", BAD_SHA if failure == "bad npz sha" else file_sha(npz),
            "--expect-bkg-sha256", BAD_SHA if failure == "bad bkg sha" else file_sha(bkg),
            "--bkg-mode", "negweight-refined", "--threads", "1", "--out", str(self.tmp / "p.npz"),
            *route,
        ]
        if failure != "missing npz":
            rest[:0] = ["--npz", str(npz_path)]
        return ["--candidate", "C2", "--config", f"{self.config}:{pin}", "--", *rest]

    def test_main_usage(self):
        argv = self.main_args("--pseudo-seed", "3")
        for index, value in ((0, "--wrong"), (1, "R"), (2, "--wrong"), (3, str(self.config)), (4, "-")):
            args = argv.copy()
            args[index] = value
            with self.subTest(index=index), redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(smooth.main(args), 2)
                self.assertIn("usage:", stderr.getvalue())
        self.assert_untouched()

    def test_main_refusals_do_not_install_or_forward(self):
        for failure in (
            "bad npz sha", "bad bkg sha", "tampered config sha", "template mismatch",
            "missing npz", "bad npz path", "bad bkg path", "missing background field",
            "tampered config file",
        ):
            argv = self.main_args("--pseudo-seed", "3", failure=failure)
            if failure == "tampered config file":
                self.config.write_bytes(self.config.read_bytes() + b" ")
            with self.subTest(failure=failure), self.assertRaises(smooth.SmoothRefusal):
                smooth.main(argv)
            self.assert_untouched()

    def test_main_data_guard_precedes_input_errors_and_file_access(self):
        routes = (("--data",), ("--dat",), ("--d",), ("--data=1",),
                  ("--data", "--bootstrap-seeds", "0:9"))
        for candidate in ("C2", "C3P"):
            if candidate == "C3P":
                self.pin = self.write_config(smooth.build_c3p_manifest(self.template, **C3P_SCALARS))
            for route in routes:
                for failure in (None, *MAIN_FAILURES):
                    argv = self.main_args(*route, failure=failure)
                    argv[1] = candidate
                    if failure == "missing config sha":
                        argv[3] = str(self.config)
                    blocked = AssertionError("observed-data guard allowed input access")
                    with (
                        self.subTest(candidate=candidate, route=route, failure=failure),
                        mock.patch("builtins.open") as open_file,
                        mock.patch.object(builtins, "open", side_effect=blocked) as open_builtin,
                        mock.patch.object(Path, "open", side_effect=blocked) as open_path,
                        mock.patch.object(smooth, "_sha256_path", side_effect=blocked) as hash_path,
                        mock.patch.object(smooth, "load_manifest", side_effect=blocked) as load_manifest,
                        mock.patch.object(np, "load", side_effect=blocked) as load_background,
                        mock.patch.object(self.pseudo.s5c_unfold, "load_inputs", side_effect=blocked) as load_inputs,
                        mock.patch.object(smooth, "template_rows", side_effect=blocked) as template_rows,
                        mock.patch.object(smooth, "install", side_effect=blocked) as install,
                        redirect_stderr(io.StringIO()) as stderr,
                    ):
                        self.assertEqual(smooth.main(argv), 2)
                        self.assertEqual(stderr.getvalue(), "refusing: observed data\n")
                        for call in (open_file, open_builtin, open_path, hash_path, load_manifest, load_background,
                                     load_inputs, template_rows, install):
                            call.assert_not_called()
                        self.assertNotIn("s5e_candidate", sys.modules)
                        self.assert_untouched()

    def test_main_forwards_pseudo_and_bootstrap_with_c2(self):
        original_install = smooth.install
        original_template_rows = smooth.template_rows
        for extra in ((), ("--bootstrap-seeds", "0:9")):
            vars(self.pseudo).update(self.before_pseudo)
            self.pseudo.main.reset_mock()
            bound = []
            argv = self.main_args("--pseudo-seed", "3", *extra)

            def check_install(*args):
                original_install(*args)
                bound.append(self.pseudo.refine)

            def check_template(exp):
                self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
                np.testing.assert_array_equal(exp["tmpl"], [[1] * 5, [3] * 5, [0.5] * 5, [2.5] * 5])
                np.testing.assert_array_equal(exp["tmpl_w"], [1, 7, 0, -1])
                self.assertEqual(exp["tmpl_w"].dtype, np.float64)
                return original_template_rows(exp)

            def run_pseudo(rest):
                self.assertEqual(rest, argv[5:])
                self.assertEqual(len(bound), 1)
                self.assertIs(self.pseudo.refine, bound[0])
                _, ev = self.pseudo.refine(self.feat, self.weights, 42, 1)
                self.assertEqual(ev["identity"]["candidate"], "C2")
                self.assertEqual(ev["identity"]["config_sha256"], self.pin)
                self.assertEqual(self.pseudo.code_digests(), self.c2_digests())
                return 19

            self.pseudo.main.side_effect = run_pseudo
            with (
                self.subTest(bootstrap=extra),
                mock.patch.object(smooth, "install", side_effect=check_install) as install,
                mock.patch.object(smooth, "template_rows", side_effect=check_template) as template_rows,
            ):
                self.assertEqual(smooth.main(argv), 19)
                install.assert_called_once()
                template_rows.assert_called_once()
                self.pseudo.main.assert_called_once_with(argv[5:])

    def test_isolated_import_paths(self):
        code = """
import importlib.util
import runpy
import sys

runpy.run_path(sys.argv[1], run_name="not_main")
for name in ("s5n_pseudo", "s5e_candidate"):
    assert importlib.util.find_spec(name) is not None, name
    assert name not in sys.modules, name
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "smooth_candidate.py")],
                       check=True, cwd=self.tmp)


class CValuesTest(unittest.TestCase):
    """The penalty c: C2 takes the three declared values, C3P those and two smaller ones (C3P-GRID-1223)."""
    write_config = SmoothCandidateTest.write_config
    values = {"C2": (1e-4, 1e-3, 1e-2), "C3P": (1e-6, 1e-5, 1e-4, 1e-3, 1e-2)}
    before = ("eb118729e8fad9e73b285cf49e9a31b9f131e084", "c146a4c5bf611553318f4cb489132c6585a0d5ab982fe7b00ab7d50460bfc87f")

    def setUp(self):
        SmoothCandidateTest.setUp(self)
        rng = np.random.default_rng(11)
        self.template = rng.gamma(2.0, 1.0, (500, 5))
        self.feat = rng.gamma(2.0, 1.1, (600, 5)).astype(np.float32)
        self.weights = np.where(rng.random(600) < 0.2, -0.4, 1.0)

    def build(self, program, candidate, c):
        if candidate == "C2":
            return program.build_c2_manifest(self.template, **dict(SCALARS, c=c))
        return program.build_c3p_manifest(self.template, **dict(C3P_SCALARS, c=c))

    def fit(self, program, candidate, doc):
        vars(self.pseudo).update(self.before_pseudo)
        program.install(candidate, self.config, self.write_config(doc), self.template, EXPECTED_ROWS)
        weights, evidence = self.pseudo.refine(self.feat, self.weights, 42, 1)
        evidence.pop("seconds")
        evidence["identity"].pop("seconds")
        return weights, evidence

    def test_each_candidate_takes_its_own_values_only(self):
        some = {v for c in (1e-7, *self.values["C3P"], 1e-1) for v in (c, 3 * c, float(np.nextafter(c, 0)), float(np.nextafter(c, 1)), -c, str(c))}
        self.assertEqual(len(some), 7 * 6)
        for candidate, values in self.values.items():
            doc = self.build(smooth, candidate, 1e-3)
            for c in some:
                with self.subTest(candidate=candidate, c=c):
                    pin = self.write_config(dict(doc, c=c))
                    if c in values:
                        self.assertEqual(self.build(smooth, candidate, c), dict(doc, c=c))
                        self.assertEqual(smooth.load_manifest(self.config, pin)["c"], c)
                    else:                               # every run reads its configuration with load_manifest, through install
                        with self.assertRaisesRegex(smooth.SmoothRefusal, "^invalid manifest c$"):
                            smooth.load_manifest(self.config, pin)
                        with self.assertRaisesRegex(smooth.SmoothRefusal, "^invalid manifest c$"):
                            smooth.install(candidate, self.config, pin, self.template, EXPECTED_ROWS)

    def test_the_two_new_values_reach_the_fit(self):
        for c in (1e-6, 1e-5):
            with self.subTest(c=c), mock.patch.object(spl, "refine_stay_positive_spl", wraps=spl.refine_stay_positive_spl) as fit:
                doc = smooth.build_c3p_manifest(self.template, **dict(C3P_SCALARS, c=c, max_iter=3000))
                evidence = self.fit(smooth, "C3P", doc)[1]
                fit.assert_called_once()
                self.assertEqual(fit.call_args.kwargs["lam"], c * EXPECTED_ROWS)
                self.assertEqual(evidence["classifier_params"]["c"], c)

    def test_the_three_old_values_give_what_they_gave_before(self):
        """Against the program as it was before the two values came, from its commit: the same configuration and the same fit, bit for bit."""
        commit, digest = self.before
        source = subprocess.run(["git", "-C", HERE, "show", f"{commit}:./smooth_candidate.py"], capture_output=True, check=True).stdout
        self.assertEqual(hashlib.sha256(source).hexdigest(), digest)
        old = ModuleType("smooth_candidate_before")
        old.__file__ = str(HERE / "smooth_candidate.py")
        exec(compile(source, "smooth_candidate_before", "exec"), vars(old))
        with self.assertRaisesRegex(old.SmoothRefusal, "^invalid manifest c$"):
            old.load_manifest(self.config, self.write_config(self.build(old, "C3P", 1e-5)))
        for candidate in self.values:
            for c in (1e-4, 1e-3, 1e-2):
                with self.subTest(candidate=candidate, c=c):
                    doc = self.build(old, candidate, c)
                    self.assertEqual(json.dumps(self.build(smooth, candidate, c)), json.dumps(doc))
                    (w_old, ev_old), (w_new, ev_new) = self.fit(old, candidate, doc), self.fit(smooth, candidate, doc)
                    self.assertGreater(np.ptp(w_old), 0)
                    self.assertEqual(w_new.tobytes(), w_old.tobytes())
                    self.assertEqual(ev_new, ev_old)


class C3PTest(unittest.TestCase):
    write_config = SmoothCandidateTest.write_config
    assert_untouched = SmoothCandidateTest.assert_untouched
    b0_digests = SmoothCandidateTest.b0_digests

    def setUp(self):
        SmoothCandidateTest.setUp(self)
        self.c2_doc = self.doc
        self.doc = smooth.build_c3p_manifest(self.template, **C3P_SCALARS)
        self.pin = self.write_config(self.doc)

    def install_c3p(self):
        smooth.install("C3P", self.config, self.pin, self.template, EXPECTED_ROWS)

    def c3p_digests(self):
        return {
            **self.b0_digests(), "candidate": "C3P", "config_sha256": self.pin,
            "smooth_candidate.py": file_sha(HERE / "smooth_candidate.py"),
            "spl_refine.py": file_sha(HERE.parent / "2d-unfolding" / "spl_refine.py"),
        }

    def assert_install_refuses(self, candidate, path, pin, feat, count, message):
        original_import = builtins.__import__

        def check_import(name, *args, **kwargs):
            self.assertNotIn(name, ("s5e_candidate", "s5n_pseudo"))
            return original_import(name, *args, **kwargs)

        with mock.patch.object(builtins, "__import__", side_effect=check_import):
            with self.assertRaisesRegex(smooth.SmoothRefusal, message):
                smooth.install(candidate, path, pin, feat, count)
        self.assertNotIn("s5e_candidate", sys.modules)
        self.assert_untouched()

    def assert_manifest_refuses(self, pin, message):
        with self.assertRaisesRegex(smooth.SmoothRefusal, message):
            smooth.load_manifest(self.config, pin)
        self.assert_install_refuses("C3P", self.config, pin, self.template, EXPECTED_ROWS, message)

    def test_manifest_exact_bytes_and_rewrite(self):
        template = np.array([[4, 2, 6, 5, 1], [1, 5, 2, 7, 3], [8, 1, 9, 2, 7],
                             [2, 3, 5, 1, 4], [0, 6, 1, 8, 5]], dtype=np.float64)
        expected = dict(schema="smooth-config-c3p/1", module="spl_refine.py",
                        n_rows_source=EXPECTED_SOURCE, **C3P_SCALARS)
        for field, count in (("axis_knots", 8), ("pair_knots", 4)):
            knots = np.quantile(template, np.linspace(0.0, 1.0, count), axis=0, method="linear")
            expected[field] = knots.tolist()
            expected[f"{field}_sha256"] = array_sha(knots)
        doc = smooth.build_c3p_manifest(template, **C3P_SCALARS)
        self.assertEqual(set(doc), set(expected))
        pin = self.write_config(doc)
        expected_bytes = (json.dumps(expected, sort_keys=True, indent=1) + "\n").encode("utf-8")
        self.assertEqual(self.config.read_bytes(), expected_bytes)
        loaded = smooth.load_manifest(self.config, pin)
        self.assertEqual(loaded, expected)
        self.assertEqual(self.write_config(loaded), pin)
        self.assertEqual(self.config.read_bytes(), expected_bytes)

    def test_bad_templates_and_row_counts_in_builder_and_install(self):
        tied = np.arange(40, dtype=np.float64).reshape(8, 5)
        tied[1, 2] = tied[0, 2]
        for feat, message in (
            ([], "template features must be"), (np.empty((0, 5)), "template features must be"),
            (np.ones((2, 4)), "template features must be"), (np.full((2, 5), np.nan), "template features must be"),
            ([["invalid"] * 5], "invalid template features"), (tied, "strictly increasing"),
        ):
            with self.subTest(feat=feat):
                with self.assertRaisesRegex(smooth.SmoothRefusal, message) as refusal:
                    smooth.build_c3p_manifest(feat, **C3P_SCALARS)
                if feat is tied:
                    self.assertIsInstance(refusal.exception.__cause__, spl.SPLRefusal)
                self.assert_install_refuses("C3P", self.config, self.pin, feat, EXPECTED_ROWS, message)
        for count in (EXPECTED_ROWS - 1, EXPECTED_ROWS + 1, float(EXPECTED_ROWS)):
            with self.subTest(count=count):
                with self.assertRaisesRegex(smooth.SmoothRefusal, "n_rows differs"):
                    smooth.build_c3p_manifest(self.template, **dict(C3P_SCALARS, n_rows=count))
                self.assert_install_refuses("C3P", self.config, self.pin, self.template, count, "n_rows differs")

    def test_manifest_hash_precedes_json_and_fields(self):
        path = self.tmp / "missing.json"
        with self.assertRaisesRegex(smooth.SmoothRefusal, "unable to read manifest"):
            smooth.load_manifest(path, self.pin)
        self.assert_install_refuses("C3P", path, self.pin, self.template, EXPECTED_ROWS, "unable to read manifest")
        for raw, message in ((b"{", "invalid manifest JSON"), (b"[]", "manifest must be a JSON object"),
                             (b'{}', "invalid manifest schema")):
            with self.subTest(raw=raw):
                self.config.write_bytes(raw)
                self.assert_manifest_refuses(BAD_SHA, "manifest SHA-256")
                self.assert_manifest_refuses(file_sha(self.config), message)

    def test_missing_and_invalid_manifest_fields(self):
        for field in self.doc:
            with self.subTest(missing=field):
                doc = self.doc.copy()
                del doc[field]
                self.assert_manifest_refuses(self.write_config(doc), field.removesuffix("_sha256"))
        invalid = {
            "schema": ("other", []), "module": ("other.py",), "n_rows_source": (EXPECTED_SOURCE + "\n",),
            "n_rows": (EXPECTED_ROWS - 1, EXPECTED_ROWS + 1, float(EXPECTED_ROWS), True),
            "c": (0, 0.1, "0.001", float("nan"), True),
            "tol": (True, False, 0, -1, "1e-10", float("inf"), float("nan"), 10**400),
            "max_iter": (True, 0, -1, 1.5, "1"), "threads": (True, 0, -1, 1.5, "1"),
        }
        for field in KNOT_FIELDS:
            invalid[field] = ([], [["invalid"]])
            invalid[f"{field}_sha256"] = (BAD_SHA,)
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    doc = dict(self.doc, **{field: value})
                    self.assert_manifest_refuses(self.write_config(doc), field.removesuffix("_sha256"))

    def test_knot_shapes_values_and_order_with_valid_hashes(self):
        for field in KNOT_FIELDS:
            original = np.asarray(self.doc[field])
            for value, message in ((np.nan, "shape or values"), (np.inf, "shape or values"),
                                   (original[0, 0], "strictly increasing"),
                                   (original[0, 0] - 1, "strictly increasing")):
                with self.subTest(field=field, value=value):
                    knots = original.copy()
                    knots[1, 0] = value
                    doc = dict(self.doc, **{field: knots.tolist(), f"{field}_sha256": array_sha(knots)})
                    self.assert_manifest_refuses(self.write_config(doc), f"{field}.*{message}")
        axis, pair = (self.doc[field] for field in KNOT_FIELDS)
        swapped = dict(self.doc, axis_knots=pair, pair_knots=axis,
                       axis_knots_sha256=array_sha(pair), pair_knots_sha256=array_sha(axis))
        self.assert_manifest_refuses(self.write_config(swapped), "axis_knots shape")
        wrong_pair = dict(self.doc, pair_knots=axis, pair_knots_sha256=array_sha(axis))
        self.assert_manifest_refuses(self.write_config(wrong_pair), "pair_knots shape")

    def test_knots_out_of_order_on_any_axis(self):
        for field in KNOT_FIELDS:
            for axis in range(5):
                with self.subTest(field=field, axis=axis):
                    knots = np.array(self.doc[field])
                    knots[[1, 2], axis] = knots[[2, 1], axis]
                    doc = dict(self.doc, **{field: knots.tolist(), f"{field}_sha256": array_sha(knots)})
                    self.assert_manifest_refuses(self.write_config(doc), f"{field}: knots must be strictly increasing")

    def test_one_ulp_changes_to_knots_and_template(self):
        for field in KNOT_FIELDS:
            with self.subTest(field=field):
                doc = copy.deepcopy(self.doc)
                doc[field][0][0] = float(np.nextafter(doc[field][0][0], np.inf))
                self.assert_manifest_refuses(self.write_config(doc), f"{field} SHA-256")
                doc[f"{field}_sha256"] = array_sha(doc[field])
                pin = self.write_config(doc)
                self.assertEqual(smooth.load_manifest(self.config, pin), doc)
                self.assert_install_refuses("C3P", self.config, pin, self.template, EXPECTED_ROWS,
                                            "template knots differ")
        changed = self.template.copy()
        changed[-1, 0] = np.nextafter(changed[-1, 0], np.inf)
        self.assert_install_refuses("C3P", self.config, self.write_config(self.doc), changed, EXPECTED_ROWS,
                                    "template knots differ")

    def test_install_refuses_other_candidate_manifest_before_import(self):
        for requested, doc in (("C2", self.doc), ("C3P", self.c2_doc)):
            with self.subTest(requested=requested):
                pin = self.write_config(doc)
                self.assertEqual(smooth.load_manifest(self.config, pin), doc)
                self.assert_install_refuses(requested, self.config, pin, self.template, EXPECTED_ROWS,
                                            "schema differs from the requested candidate")

    def test_c3p_changes_only_refine_and_digests_after_b0(self):
        s5e = importlib.import_module("s5e_candidate")
        self.assert_untouched()
        original_install = s5e.install
        after_b0 = {}

        def record_b0(candidate):
            result = original_install(candidate)
            after_b0.update(vars(self.pseudo))
            return result

        with mock.patch.object(s5e, "install", side_effect=record_b0) as install:
            self.install_c3p()
        install.assert_called_once_with("B0")
        self.deform.install_ratio_truth.assert_called_once_with(self.pseudo)
        self.assertEqual(after_b0["code_digests"](), self.b0_digests())
        self.assertEqual(set(vars(self.pseudo)), set(after_b0))
        changed = {key for key, value in after_b0.items() if vars(self.pseudo)[key] is not value}
        self.assertEqual(changed, {"refine", "code_digests"})
        self.assertEqual(self.pseudo.code_digests(), self.c3p_digests())

        for candidate, override in (("B0", {}), ("R", {"n_estimators": 400, "num_leaves": 31})):
            with self.subTest(candidate=candidate):
                vars(self.pseudo).update(self.before_pseudo)
                self.assertEqual(s5e.install(candidate), override)
                self.assertEqual(self.pseudo.refine_params(42, 3), {**base_params(42, 3), **override})
                self.assertEqual(self.pseudo.code_digests(), self.b0_digests(candidate, override))
                self.assertIs(self.pseudo.refine, self.before_pseudo["refine"])

    def test_refine_matches_direct_spline_fit_and_evidence(self):
        self.install_c3p()
        keep = self.weights != 0
        signed = self.weights[keep].astype(np.float64)
        feat = self.feat[keep].astype(np.float64)
        info = {}
        params = {name: C3P_SCALARS[name] for name in ("c", "tol", "max_iter", "threads")}
        params["lam"] = C3P_SCALARS["c"] * EXPECTED_ROWS
        options = {name: np.asarray(self.doc[name], dtype=np.float64) for name in KNOT_FIELDS}
        options.update({name: params[name] for name in ("lam", "threads", "tol", "max_iter")})
        w, g, frac = spl.refine_stay_positive_spl(feat, signed, **options, overlap_info=info)
        casts = []

        class CountingWeights(np.ndarray):
            def astype(self, dtype, *args, **kwargs):
                casts.append(np.dtype(dtype))
                return super().astype(dtype, *args, **kwargs)

        with (
            mock.patch.object(spl, "refine_stay_positive_spl", wraps=spl.refine_stay_positive_spl) as fit,
            mock.patch.object(spl, "template_knots", side_effect=AssertionError("fit rebuilt knots")),
            mock.patch.object(self.pseudo, "refinement_evidence", wraps=refinement_evidence) as evidence,
            mock.patch.object(smooth.time, "perf_counter", side_effect=(10.0, 10.125)),
        ):
            weights, ev = self.pseudo.refine(self.feat, self.weights.view(CountingWeights), estimator_seed=91, threads=1)
        fit.assert_called_once()
        evidence.assert_called_once()
        self.assertEqual(casts, [np.dtype(np.float64)])
        self.assertEqual(weights.shape, self.weights.shape)
        self.assertEqual(weights.dtype, np.float64)
        self.assertEqual(weights[~keep].tobytes(), np.zeros((~keep).sum(), dtype=np.float64).tobytes())
        self.assertEqual(weights[keep].tobytes(), w.tobytes())
        self.assertEqual(fit.call_args.args[0].dtype, np.float64)
        self.assertEqual(fit.call_args.args[1].dtype, np.float64)
        self.assertEqual(fit.call_args.args[1].tobytes(), signed.tobytes())
        self.assertIs(fit.call_args.args[1], evidence.call_args.args[0])
        self.assertNotEqual(len(signed), EXPECTED_ROWS)
        self.assertEqual(fit.call_args.kwargs["lam"], params["lam"])
        identity = ev.pop("identity")
        self.assertEqual(ev, refinement_evidence(signed, w, g, frac, params, 0.125))
        self.assertEqual(identity, {
            "candidate": "C3P", "module": "spl_refine.py", "module_sha256": self.c3p_digests()["spl_refine.py"],
            "config_sha256": self.pin, "threads": 1, "lam": params["lam"], "n_rows_pinned": EXPECTED_ROWS,
            "n_rows_fit": len(signed), "n_dropped": len(self.weights) - len(signed),
            "frac_clipped": float(frac), "seconds": 0.125, "overlap_path": info["overlap_path"],
            "overlap_k": spl.OVERLAP_K, "overlap_seed": spl.OVERLAP_SEED, "overlap_n_rows": len(signed),
        })

    def test_fit_gets_tol_and_max_iter_from_manifest(self):
        doc = smooth.build_c3p_manifest(self.template, **dict(C3P_SCALARS, tol=3e-7, max_iter=137))
        self.pin = self.write_config(doc)
        self.install_c3p()
        with mock.patch.object(spl, "refine_stay_positive_spl", wraps=spl.refine_stay_positive_spl) as fit:
            self.pseudo.refine(self.feat, self.weights, 42, 1)
        fit.assert_called_once()
        self.assertEqual((fit.call_args.kwargs["tol"], fit.call_args.kwargs["max_iter"]), (3e-7, 137))

    def test_float64_rows_are_not_rounded(self):
        """Jittered rows are float64: neither the template nor the fit's features may pass through float32."""
        self.template = self.template * 1.1 + 0.1
        self.assertNotEqual(self.template.astype(np.float32).astype(np.float64).tobytes(), self.template.tobytes())
        doc = smooth.build_c3p_manifest(self.template, **C3P_SCALARS)
        for field, count in (("axis_knots", 8), ("pair_knots", 4)):
            knots = np.quantile(self.template, np.linspace(0.0, 1.0, count), axis=0, method="linear")
            self.assertEqual(doc[field], knots.tolist())
        self.pin = self.write_config(doc)
        self.install_c3p()
        feat = np.array([[1.3] * 5, [2.1] * 5, [3.3] * 5, [2.7] * 5])
        with mock.patch.object(spl, "refine_stay_positive_spl", wraps=spl.refine_stay_positive_spl) as fit:
            self.pseudo.refine(feat, np.array([3, -1, 2, -1], dtype=np.int32), 42, 1)
        self.assertEqual(fit.call_args.args[0].tobytes(), feat.tobytes())

    def test_refine_refusals(self):
        self.install_c3p()
        with mock.patch.object(spl, "refine_stay_positive_spl") as fit:
            with self.assertRaisesRegex(smooth.SmoothRefusal, "threads differs"):
                self.pseudo.refine(self.feat, self.weights, 42, 2)
            with self.assertRaisesRegex(smooth.SmoothRefusal, "C3P does not accept an injected refine function"):
                self.pseudo.refine(self.feat, self.weights, 42, 1, refine_fn=object())
            with self.assertRaisesRegex(smooth.SmoothRefusal, "signed weight sum is zero"):
                self.pseudo.refine(self.feat, np.array([2, 0, -1, -1, 0], dtype=np.int32), 42, 1)
            fit.assert_not_called()
        with self.assertRaisesRegex(smooth.SmoothRefusal, "convex hulls do not intersect") as refusal:
            self.pseudo.refine(self.template, np.array([2, -1], dtype=np.int32), 42, 1)
        self.assertIsInstance(refusal.exception.__cause__, spl.SPLRefusal)

    def main_args(self, *route, failure=None):
        argv = SmoothCandidateTest.main_args(self, *route, failure=failure)
        argv[1] = "C3P"
        if failure == "missing config sha":
            argv[3] = str(self.config)
        return argv

    def test_main_installs_c3p_and_forwards_args(self):
        argv = self.main_args("--pseudo-seed", "3", "--bootstrap-seeds", "0:9")
        original_install = smooth.install
        original_template_rows = smooth.template_rows
        bound = []

        def check_install(candidate, path, pin, template, count):
            self.assertEqual((candidate, path, pin, count), ("C3P", str(self.config), self.pin, EXPECTED_ROWS))
            self.assertEqual(template.dtype, np.float64)
            np.testing.assert_array_equal(template, self.template)
            original_install(candidate, path, pin, template, count)
            bound.append(self.pseudo.refine)

        def check_template(exp):
            self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
            np.testing.assert_array_equal(exp["tmpl"], [[1] * 5, [3] * 5, [0.5] * 5, [2.5] * 5])
            np.testing.assert_array_equal(exp["tmpl_w"], [1, 7, 0, -1])
            return original_template_rows(exp)

        def run_pseudo(rest):
            self.assertEqual(rest, argv[5:])
            self.assertEqual(len(bound), 1)
            self.assertIs(self.pseudo.refine, bound[0])
            _, ev = self.pseudo.refine(self.feat, self.weights, 42, 1)
            self.assertEqual(ev["identity"]["candidate"], "C3P")
            self.assertEqual(ev["identity"]["config_sha256"], self.pin)
            return 19

        self.pseudo.main.side_effect = run_pseudo
        with (
            mock.patch.object(smooth, "install", side_effect=check_install) as install,
            mock.patch.object(smooth, "template_rows", side_effect=check_template) as template_rows,
        ):
            self.assertEqual(smooth.main(argv), 19)
            install.assert_called_once()
            template_rows.assert_called_once()
            self.pseudo.main.assert_called_once_with(argv[5:])

    def test_main_refusals_do_not_install_or_forward(self):
        for failure in MAIN_FAILURES:
            argv = self.main_args("--pseudo-seed", "3", failure=failure)
            with (
                self.subTest(failure=failure),
                mock.patch.object(smooth, "install", wraps=smooth.install) as install,
                redirect_stderr(io.StringIO()) as stderr,
            ):
                if failure == "missing config sha":
                    self.assertEqual(smooth.main(argv), 2)
                    self.assertEqual(stderr.getvalue(), "usage: smooth_candidate.py --candidate {C2,C3P,C4} "
                                                       "--config PATH:SHA256 -- <s5n_pseudo args>\n")
                else:
                    with self.assertRaises(smooth.SmoothRefusal):
                        smooth.main(argv)
                if failure in ("template mismatch", "tampered config sha"):
                    install.assert_called_once()
                else:
                    install.assert_not_called()
                self.assertNotIn("s5e_candidate", sys.modules)
                self.assert_untouched()

    def test_isolated_import_does_not_import_torch(self):
        code = """
import runpy
import sys

runpy.run_path(sys.argv[1], run_name="not_main")
assert "torch" not in sys.modules
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE / "smooth_candidate.py")],
                       check=True, cwd=self.tmp)


C4_SETTINGS = dict(lr=1e-3, betas=[0.9, 0.999], eps=1e-8, weight_decay=1e-2,
                   epochs=20, batch_size=4096, seed=2042, device="cpu", threads=32)
MLP_PATH = HERE.parent / "2d-unfolding" / "mlp_refine.py"
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
INSTALL_IMPORTS = ("mlp_refine", "torch", "s5e_candidate", "s5n_pseudo")


class C4Test(unittest.TestCase):
    write_config = SmoothCandidateTest.write_config
    b0_digests = SmoothCandidateTest.b0_digests

    def setUp(self):
        SmoothCandidateTest.setUp(self)
        self.c2_doc = self.doc
        self.doc = smooth.build_c4_manifest(self.template, 2, 32)
        self.pin = self.write_config(self.doc)

        self.mlp = ModuleType("mlp_refine")

        class MLPRefusal(ValueError):
            pass

        self.mlp.MLPRefusal = MLPRefusal
        self.w = np.array([0.125, 0.0, 0.75, 0.5], dtype=np.float64)
        self.g = np.array([0.8, 0.3, 0.9, 0.6], dtype=np.float64)
        self.frac = np.float64(0.25)

        def fit(feat, signed_w, *, mean, sd, n_hidden, width, lr, betas, eps,
                weight_decay, epochs, batch_size, seed, device):
            return self.w, self.g, self.frac

        self.fit = mock.Mock(side_effect=fit)
        self.mlp.refine_stay_positive_mlp = self.fit
        self.torch = ModuleType("torch")
        self.torch.get_num_threads = mock.Mock(return_value=32)
        self.torch.get_num_interop_threads = mock.Mock(return_value=7)
        self.enterContext(mock.patch.dict(sys.modules, mlp_refine=self.mlp, torch=self.torch))
        self.enterContext(mock.patch.dict(os.environ, dict.fromkeys(THREAD_VARS, "32")))
        self.before_mlp = vars(self.mlp).copy()
        self.before_torch = vars(self.torch).copy()

    def assert_untouched(self):
        SmoothCandidateTest.assert_untouched(self)
        self.assertEqual(vars(self.mlp), self.before_mlp)
        self.assertEqual(vars(self.torch), self.before_torch)
        self.assertIs(sys.modules["mlp_refine"], self.mlp)
        self.assertIs(sys.modules["torch"], self.torch)
        self.fit.assert_not_called()

    def install_c4(self):
        smooth.install("C4", self.config, self.pin, self.template, EXPECTED_ROWS)

    def assert_install_refuses(self, candidate, path, pin, template, count, message):
        original_import = builtins.__import__

        def check_import(name, *args, **kwargs):
            self.assertNotIn(name, INSTALL_IMPORTS)
            return original_import(name, *args, **kwargs)

        with mock.patch.object(builtins, "__import__", side_effect=check_import):
            with self.assertRaisesRegex(smooth.SmoothRefusal, message):
                smooth.install(candidate, path, pin, template, count)
        self.assertNotIn("s5e_candidate", sys.modules)
        self.assert_untouched()

    def assert_manifest_refuses(self, pin, message):
        with self.assertRaisesRegex(smooth.SmoothRefusal, message):
            smooth.load_manifest(self.config, pin)
        self.assert_install_refuses("C4", self.config, pin, self.template, EXPECTED_ROWS, message)

    def test_manifest_exact_bytes_for_all_architectures(self):
        template = np.array([[0, 1, 2, 3, 4], [2, 5, 8, 11, 14]], dtype=np.int32)
        mean = [1.0, 3.0, 5.0, 7.0, 9.0]
        sd = [1.0, 2.0, 3.0, 4.0, 5.0]
        for n_hidden in (2, 3):
            for width in (32, 64, 128):
                with self.subTest(n_hidden=n_hidden, width=width):
                    expected = dict(schema="smooth-config-c4/1", module="mlp_refine.py",
                                    n_hidden=n_hidden, width=width, **C4_SETTINGS,
                                    mean=mean, mean_sha256=array_sha(mean), sd=sd, sd_sha256=array_sha(sd))
                    doc = smooth.build_c4_manifest(template, n_hidden, width)
                    self.assertEqual(set(doc), set(expected))
                    pin = self.write_config(doc)
                    expected_bytes = (json.dumps(expected, sort_keys=True, indent=1) + "\n").encode("utf-8")
                    self.assertEqual(self.config.read_bytes(), expected_bytes)
                    loaded = smooth.load_manifest(self.config, pin)
                    self.assertEqual(loaded, expected)
                    self.assertEqual(self.write_config(loaded), pin)

    def test_bad_templates_and_architectures(self):
        for template in ([], np.empty((0, 5)), np.ones((2, 4)), np.ones((2, 5)),
                         [["invalid"] * 5], np.full((2, 5), np.nan),
                         np.broadcast_to([[1e308], [-1e308]], (2, 5))):
            with self.subTest(template=template):
                with self.assertRaisesRegex(smooth.SmoothRefusal, "template"):
                    smooth.build_c4_manifest(template, 2, 32)
                self.assert_install_refuses("C4", self.config, self.pin, template, EXPECTED_ROWS, "template")
        for field, allowed, wrong in (("n_hidden", 2, 1), ("n_hidden", 2, 4), ("width", 32, 96), ("width", 32, 256)):
            for value in (wrong, True, str(allowed), float(allowed)):
                with self.subTest(field=field, value=value):
                    architecture = dict(n_hidden=2, width=32)
                    architecture[field] = value
                    with self.assertRaisesRegex(smooth.SmoothRefusal, field):
                        smooth.build_c4_manifest(self.template, **architecture)
                    self.assert_manifest_refuses(self.write_config(dict(self.doc, **architecture)), field)

    def test_manifest_read_hash_and_json_refusals(self):
        path = self.tmp / "missing.json"
        self.assert_install_refuses("C4", path, self.pin, self.template, EXPECTED_ROWS, "unable to read manifest")
        self.assert_manifest_refuses(BAD_SHA, "manifest SHA-256")
        for raw, message in ((b"{", "invalid manifest JSON"), (b"[]", "must be a JSON object")):
            with self.subTest(raw=raw):
                self.config.write_bytes(raw)
                self.assert_manifest_refuses(file_sha(self.config), message)

    def test_missing_and_invalid_manifest_fields(self):
        for field in self.doc:
            with self.subTest(missing=field):
                doc = self.doc.copy()
                del doc[field]
                self.assert_manifest_refuses(self.write_config(doc), field.removesuffix("_sha256"))
        invalid = {
            "schema": ("other",), "module": ("other.py",), "device": ("cuda",),
            "lr": (2e-3, 1, True, "0.001"), "eps": (2e-8, 1, True, "1e-8"),
            "weight_decay": (2e-2, 1, True, "0.01"),
            "betas": ([0.9], [0.9, 0.999, 0.9], [0.8, 0.999], [0.9, 0.99],
                      [1, 0.999], [0.9, 1], [True, 0.999], [0.9, True],
                      ["0.9", 0.999], [0.9, "0.999"], "0.9,0.999"),
        }
        for field in ("epochs", "batch_size", "seed", "threads"):
            fixed = C4_SETTINGS[field]
            invalid[field] = (fixed + 1, float(fixed), True, str(fixed))
        for field in ("mean", "sd"):
            invalid[field] = ([], [["invalid"]], [float("nan")] * 5, [float("inf")] * 5)
            invalid[f"{field}_sha256"] = (BAD_SHA,)
        for field, values in invalid.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    doc = dict(self.doc, **{field: value})
                    self.assert_manifest_refuses(self.write_config(doc), field.removesuffix("_sha256"))
        for value in (0.0, -1.0):
            with self.subTest(sd=value):
                sd = [value, *self.doc["sd"][1:]]
                doc = dict(self.doc, sd=sd, sd_sha256=array_sha(sd))
                self.assert_manifest_refuses(self.write_config(doc), "sd: every entry must be positive")

    def test_one_ulp_changes_to_manifest_and_template(self):
        for field in ("mean", "sd"):
            with self.subTest(field=field):
                doc = copy.deepcopy(self.doc)
                doc[field][0] = float(np.nextafter(doc[field][0], np.inf))
                self.assert_manifest_refuses(self.write_config(doc), f"{field} SHA-256")
                doc[f"{field}_sha256"] = array_sha(doc[field])
                pin = self.write_config(doc)
                self.assertEqual(smooth.load_manifest(self.config, pin), doc)
                self.assert_install_refuses("C4", self.config, pin, self.template, EXPECTED_ROWS,
                                            "template statistics differ")
        changed = self.template.copy()
        changed[-1, 0] = np.nextafter(changed[-1, 0], np.inf)
        self.assert_install_refuses("C4", self.config, self.write_config(self.doc), changed, EXPECTED_ROWS,
                                    "template statistics differ")

    def test_install_rejects_wrong_schema_and_count_before_import(self):
        c3p = smooth.build_c3p_manifest(self.template, **C3P_SCALARS)
        for candidate, doc in (("C4", self.c2_doc), ("C4", c3p), ("C2", self.doc), ("C3P", self.doc)):
            with self.subTest(candidate=candidate, schema=doc["schema"]):
                pin = self.write_config(doc)
                self.assertEqual(smooth.load_manifest(self.config, pin), doc)
                self.assert_install_refuses(candidate, self.config, pin, self.template, EXPECTED_ROWS,
                                            "schema differs from the requested candidate")
        for count in (EXPECTED_ROWS - 1, EXPECTED_ROWS + 1, float(EXPECTED_ROWS), True):
            with self.subTest(count=count):
                self.assert_install_refuses("C4", self.config, self.pin, self.template, count, "n_rows differs")

    def test_failing_mlp_import_leaves_bindings_untouched(self):
        s5e = importlib.import_module("s5e_candidate")
        original_import = builtins.__import__
        for error in (ImportError("no mlp"), RuntimeError("broken mlp"), SystemExit("mlp exited")):
            with self.subTest(error=error):
                def fail_import(name, *args, **kwargs):
                    if name == "mlp_refine":
                        raise error
                    return original_import(name, *args, **kwargs)

                with (
                    mock.patch.object(builtins, "__import__", side_effect=fail_import),
                    mock.patch.object(s5e, "install", wraps=s5e.install) as b0,
                    self.assertRaisesRegex(smooth.SmoothRefusal, "unable to import the C4 fit") as refusal,
                ):
                    self.install_c4()
                self.assertIs(refusal.exception.__cause__, error)
                b0.assert_not_called()
                self.assert_untouched()

    def test_good_install_changes_only_refine_and_digests_after_b0(self):
        s5e = importlib.import_module("s5e_candidate")
        original_install = s5e.install
        original_import = builtins.__import__
        after_b0 = {}
        order = []

        def record_import(name, *args, **kwargs):
            if name in ("mlp_refine", "torch"):
                order.append(name)
            return original_import(name, *args, **kwargs)

        def record_b0(candidate):
            order.append(candidate)
            result = original_install(candidate)
            after_b0.update(vars(self.pseudo))
            return result

        with (
            mock.patch.object(s5e, "install", side_effect=record_b0) as b0,
            mock.patch.object(builtins, "__import__", side_effect=record_import),
        ):
            self.install_c4()
        b0.assert_called_once_with("B0")
        self.deform.install_ratio_truth.assert_called_once_with(self.pseudo)
        self.assertEqual(order, ["mlp_refine", "torch", "B0"])
        self.assertEqual(set(vars(self.pseudo)), set(after_b0))
        self.assertEqual({k for k, v in after_b0.items() if vars(self.pseudo)[k] is not v},
                         {"refine", "code_digests"})
        self.assertEqual(after_b0["code_digests"](), self.b0_digests())
        self.assertEqual(self.pseudo.code_digests(), {
            **self.b0_digests(), "smooth_candidate.py": file_sha(HERE / "smooth_candidate.py"),
            "mlp_refine.py": file_sha(MLP_PATH), "candidate": "C4", "config_sha256": self.pin,
        })
        self.assertEqual(vars(self.mlp), self.before_mlp)
        self.assertEqual(vars(self.torch), self.before_torch)
        self.torch.get_num_threads.assert_not_called()
        self.torch.get_num_interop_threads.assert_not_called()

    def test_isolated_import_and_non_c4_installs_do_not_import_mlp_or_torch(self):
        code = """
import sys

sys.path.insert(0, sys.argv[1])
from test_smooth_candidate import SmoothCandidateTest, C3PTest

assert "mlp_refine" not in sys.modules and "torch" not in sys.modules
for cls, method in ((SmoothCandidateTest, "install_c2"), (C3PTest, "install_c3p")):
    case = cls()
    try:
        case.setUp()
        getattr(case, method)()
        assert "mlp_refine" not in sys.modules and "torch" not in sys.modules
    finally:
        case.doCleanups()
"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE)],
                       check=True, cwd=self.tmp)

    def test_fit_arguments_match_ast_and_refine_evidence(self):
        module = ast.parse(MLP_PATH.read_text(encoding="utf-8"))
        signature = next(node.args for node in module.body
                         if isinstance(node, ast.FunctionDef) and node.name == "refine_stay_positive_mlp")
        real_names = [arg.arg for arg in signature.posonlyargs + signature.args + signature.kwonlyargs]
        fake_signature = inspect.signature(self.fit.side_effect)
        self.assertEqual(list(fake_signature.parameters), real_names)
        self.install_c4()
        keep = self.weights != 0
        signed = self.weights[keep].astype(np.float64)
        casts = []

        class CountingWeights(np.ndarray):
            def astype(self, dtype, *args, **kwargs):
                casts.append(np.dtype(dtype))
                return super().astype(dtype, *args, **kwargs)

        with (
            mock.patch.object(self.mlp, "refine_stay_positive_mlp", side_effect=self.fit.side_effect) as fit,
            mock.patch.object(self.pseudo, "refinement_evidence", wraps=refinement_evidence) as evidence,
            mock.patch.object(smooth.time, "perf_counter", side_effect=(10.0, 10.125)),
        ):
            result, ev = self.pseudo.refine(self.feat, self.weights.view(CountingWeights), 91, 32)
        fit.assert_called_once()
        self.fit.assert_not_called()
        evidence.assert_called_once()
        self.assertEqual(casts, [np.dtype(np.float64)])
        self.assertEqual(result.shape, self.weights.shape)
        self.assertEqual(result.dtype, np.float64)
        self.assertEqual(result[~keep].tobytes(), np.zeros((~keep).sum(), dtype=np.float64).tobytes())
        self.assertEqual(result[keep].tobytes(), self.w.tobytes())
        passed = fake_signature.bind(*fit.call_args.args, **fit.call_args.kwargs).arguments
        self.assertEqual(set(passed), set(real_names))
        for name, expected in dict(feat=self.feat[keep], signed_w=signed,
                                   mean=self.doc["mean"], sd=self.doc["sd"]).items():
            actual = passed.pop(name)
            self.assertEqual(actual.dtype, np.float64)
            self.assertEqual(actual.shape, np.shape(expected))
            self.assertEqual(actual.tobytes(), np.asarray(expected, dtype=np.float64).tobytes())
        self.assertIs(fit.call_args.args[1], evidence.call_args.args[0])
        params = dict(n_hidden=2, width=32, **C4_SETTINGS)
        self.assertEqual(passed, {k: v for k, v in params.items() if k != "threads"})
        self.torch.get_num_threads.assert_called_once_with()
        self.torch.get_num_interop_threads.assert_called_once_with()
        self.assertEqual({name: os.environ.get(name) for name in THREAD_VARS}, dict.fromkeys(THREAD_VARS, "32"))
        identity = ev.pop("identity")
        self.assertEqual(ev, refinement_evidence(signed, self.w, self.g, self.frac, params, 0.125))
        self.assertIsNot(ev["classifier_params"]["betas"], passed["betas"])
        self.assertEqual(identity, {
            "candidate": "C4", "module": "mlp_refine.py", "module_sha256": file_sha(MLP_PATH),
            "config_sha256": self.pin, "seed": 2042, "threads": 32, "n_rows_pinned": EXPECTED_ROWS,
            "n_rows_fit": 4, "n_dropped": 1, "frac_clipped": 0.25, "seconds": 0.125,
            "torch_num_threads": 32, "torch_num_interop_threads": 7,
        })

    def test_float64_rows_are_not_rounded(self):
        """Jittered rows are float64: neither the template nor the fit's features may pass through float32."""
        self.template = self.template * 1.1 + 0.1
        doc = smooth.build_c4_manifest(self.template, 2, 32)
        self.assertEqual(doc["mean"], self.template.mean(axis=0).tolist())
        self.assertEqual(doc["sd"], self.template.std(axis=0).tolist())
        self.pin = self.write_config(doc)
        self.install_c4()
        feat = np.array([[1.3] * 5, [2.1] * 5, [3.3] * 5, [2.7] * 5])
        self.assertNotEqual(feat.astype(np.float32).astype(np.float64).tobytes(), feat.tobytes())
        self.pseudo.refine(feat, np.array([3, -1, 2, -1], dtype=np.int32), 42, 32)
        self.assertEqual(self.fit.call_args.args[0].tobytes(), feat.tobytes())

    def test_refine_refusals_precede_thread_checks(self):
        self.install_c4()
        with mock.patch.dict(os.environ):
            del os.environ["OMP_NUM_THREADS"]
            with self.assertRaisesRegex(smooth.SmoothRefusal, "threads differs"):
                self.pseudo.refine(self.feat, self.weights, 42, 31)
            with self.assertRaisesRegex(smooth.SmoothRefusal, "C4 does not accept an injected refine function"):
                self.pseudo.refine(self.feat, self.weights, 42, 32, refine_fn=object())
            with self.assertRaisesRegex(smooth.SmoothRefusal, "signed weight sum is zero"):
                self.pseudo.refine(self.feat, np.array([2, 0, -1, -1, 0], dtype=np.int32), 42, 32)
        self.fit.assert_not_called()
        self.torch.get_num_threads.assert_not_called()

    def test_refine_refuses_wrong_environment_or_torch_threads(self):
        self.install_c4()
        for name in THREAD_VARS:
            for value in (None, "31", "032"):
                with self.subTest(name=name, value=value), mock.patch.dict(os.environ):
                    if value is None:
                        del os.environ[name]
                    else:
                        os.environ[name] = value
                    with self.assertRaisesRegex(smooth.SmoothRefusal, name):
                        self.pseudo.refine(self.feat, self.weights, 42, 32)
                    self.fit.assert_not_called()
        self.torch.get_num_threads.assert_not_called()
        for count in (31, 33):
            with self.subTest(torch_threads=count):
                self.torch.get_num_threads.return_value = count
                with self.assertRaisesRegex(smooth.SmoothRefusal, r"torch\.get_num_threads"):
                    self.pseudo.refine(self.feat, self.weights, 42, 32)
                self.fit.assert_not_called()
        self.torch.get_num_interop_threads.assert_not_called()

    def test_refine_wraps_mlp_refusal(self):
        self.install_c4()
        error = self.mlp.MLPRefusal("synthetic fit refused")
        self.fit.side_effect = error
        with self.assertRaisesRegex(smooth.SmoothRefusal, str(error)) as refusal:
            self.pseudo.refine(self.feat, self.weights, 42, 32)
        self.assertIs(refusal.exception.__cause__, error)
        self.fit.assert_called_once()

    def main_args(self, *route, failure=None):
        argv = C3PTest.main_args(self, *route, failure=failure)
        argv[1] = "C4"
        argv[argv.index("--threads") + 1] = "32"
        return argv

    def test_main_data_guard_precedes_input_errors_and_imports(self):
        routes = (("--data",), ("--dat",), ("--d",), ("--data=1",),
                  ("--data", "--bootstrap-seeds", "0:9"))
        targets = ((builtins, "open"), (Path, "open"), (smooth, "_sha256_path"),
                   (smooth, "load_manifest"), (np, "load"), (self.pseudo.s5c_unfold, "load_inputs"),
                   (smooth, "template_rows"), (smooth, "install"))
        original_import = builtins.__import__

        def fail_import(name, *args, **kwargs):
            if name == "mlp_refine":
                raise ImportError("no mlp")
            self.assertNotIn(name, INSTALL_IMPORTS)
            return original_import(name, *args, **kwargs)

        for route in routes:
            for failure in (None, *MAIN_FAILURES):
                argv = self.main_args(*route, failure=failure)
                for mlp_unavailable in (False, True):
                    with self.subTest(route=route, failure=failure, mlp_unavailable=mlp_unavailable), ExitStack() as stack:
                        blocked = AssertionError("observed-data guard allowed input access")
                        calls = [stack.enter_context(mock.patch.object(obj, name, side_effect=blocked))
                                 for obj, name in targets]
                        if mlp_unavailable:
                            imports = stack.enter_context(mock.patch.object(builtins, "__import__", side_effect=fail_import))
                        stderr = stack.enter_context(redirect_stderr(io.StringIO()))
                        self.assertEqual(smooth.main(argv), 2)
                        self.assertEqual(stderr.getvalue(), "refusing: observed data\n")
                        for call in calls:
                            call.assert_not_called()
                        if mlp_unavailable:
                            self.assertFalse(set(INSTALL_IMPORTS) & {call.args[0] for call in imports.call_args_list})
                        self.assertNotIn("s5e_candidate", sys.modules)
                        self.assert_untouched()

    def test_main_installs_c4_and_forwards_args(self):
        argv = self.main_args("--pseudo-seed", "3", "--bootstrap-seeds", "0:9")
        original_install = smooth.install
        original_template_rows = smooth.template_rows
        bound = []

        def check_install(candidate, path, pin, template, count):
            self.assertEqual((candidate, path, pin, count), ("C4", str(self.config), self.pin, EXPECTED_ROWS))
            self.assertEqual(template.dtype, np.float64)
            np.testing.assert_array_equal(template, self.template)
            original_install(candidate, path, pin, template, count)
            bound.append(self.pseudo.refine)

        def check_template(exp):
            self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
            np.testing.assert_array_equal(exp["tmpl"], [[1] * 5, [3] * 5, [0.5] * 5, [2.5] * 5])
            np.testing.assert_array_equal(exp["tmpl_w"], [1, 7, 0, -1])
            return original_template_rows(exp)

        def run_pseudo(rest):
            self.assertEqual(rest, argv[5:])
            self.assertEqual(len(bound), 1)
            self.assertIs(self.pseudo.refine, bound[0])
            _, ev = self.pseudo.refine(self.feat, self.weights, 42, 32)
            self.assertEqual(ev["identity"]["candidate"], "C4")
            self.assertEqual(ev["identity"]["config_sha256"], self.pin)
            return 19

        self.pseudo.main.side_effect = run_pseudo
        with (
            mock.patch.object(smooth, "install", side_effect=check_install) as install,
            mock.patch.object(smooth, "template_rows", side_effect=check_template) as template_rows,
        ):
            self.assertEqual(smooth.main(argv), 19)
            install.assert_called_once()
            template_rows.assert_called_once()
            self.pseudo.main.assert_called_once_with(argv[5:])

    def test_main_refusals_do_not_install_or_forward(self):
        for failure in MAIN_FAILURES:
            argv = self.main_args("--pseudo-seed", "3", failure=failure)
            with (
                self.subTest(failure=failure),
                mock.patch.object(smooth, "install", wraps=smooth.install) as install,
                redirect_stderr(io.StringIO()) as stderr,
            ):
                if failure == "missing config sha":
                    self.assertEqual(smooth.main(argv), 2)
                    self.assertEqual(stderr.getvalue(), "usage: smooth_candidate.py --candidate {C2,C3P,C4} "
                                                       "--config PATH:SHA256 -- <s5n_pseudo args>\n")
                else:
                    with self.assertRaises(smooth.SmoothRefusal):
                        smooth.main(argv)
                if failure in ("template mismatch", "tampered config sha"):
                    install.assert_called_once()
                else:
                    install.assert_not_called()
                self.assertNotIn("s5e_candidate", sys.modules)
                self.assert_untouched()

    def test_real_mlp_matches_direct_fit_in_fresh_process(self):
        code = """
import os
import sys
from types import ModuleType

try:
    import torch
except ImportError as exc:
    print(f"torch cannot be imported: {exc}", file=sys.stderr)
    sys.exit(77)

import numpy as np
sys.path.insert(0, sys.argv[1])
import smooth_candidate as smooth
import mlp_refine

doc = smooth.load_manifest(sys.argv[2], sys.argv[3])
threads = doc["threads"]
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    assert os.environ[name] == str(threads)
if torch.get_num_threads() != threads:
    torch.set_num_threads(threads)

pseudo = ModuleType("s5n_pseudo")
pseudo.code_digests = dict
pseudo.refinement_evidence = lambda s, w, g, frac, params, seconds: dict(g=g, frac=frac)
s5e = ModuleType("s5e_candidate")
s5e.install = lambda candidate: None
sys.modules.update(s5n_pseudo=pseudo, s5e_candidate=s5e)

template = np.array([[1.0] * 5, [3.0] * 5])
feat = np.array([[1.0] * 5, [2.0] * 5, [4.0] * 5, [3.0] * 5])
signed = np.array([2, -1, 0, 3], dtype=np.int32)
keep = signed != 0
smooth.install("C4", sys.argv[2], sys.argv[3], template, smooth.N_ROWS)
result, ev = pseudo.refine(feat, signed, 91, threads)
settings = {name: doc[name] for name in ("n_hidden", "width", "lr", "betas", "eps",
                                        "weight_decay", "epochs", "batch_size", "seed", "device")}
w, g, frac = mlp_refine.refine_stay_positive_mlp(
    feat[keep], signed[keep].astype(np.float64), mean=np.array(doc["mean"]), sd=np.array(doc["sd"]), **settings,
)
expected = np.zeros(len(signed), dtype=np.float64)
expected[keep] = w
assert result.tobytes() == expected.tobytes()
assert ev["g"].tobytes() == g.tobytes()
assert ev["frac"].tobytes() == frac.tobytes()
"""
        env = dict(os.environ, **dict.fromkeys(THREAD_VARS, str(self.doc["threads"])))
        result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE), str(self.config), self.pin],
                                cwd=self.tmp, env=env, capture_output=True, text=True)
        if result.returncode == 77:
            self.skipTest(result.stderr.strip())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
