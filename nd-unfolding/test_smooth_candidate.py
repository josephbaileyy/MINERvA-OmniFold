"""Verify the C2 manifest and adapter with the real S-RFF solver."""

import contextlib
import hashlib
import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import mock

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_var] = "1"

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
_SRFF = _ND.parent / "2d-unfolding" / "srff_refine.py"
_N_ROWS = 3289238
_SOURCE = "fs4-manifest-full.json\n7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
_PARAMS = dict(D=64, c=1e-4, seed=43942, tol=1e-10, max_iter=300, threads=1)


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


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _file_digest(path):
    if path.name == "s5e_deform.py":
        return _digest(b"s5e_deform stand-in")
    return _digest(path.read_bytes())


def _fid_mask(coords, edges):
    mask = np.ones(len(coords), dtype=bool)
    for axis, edge in enumerate(edges):
        mask &= (coords[:, axis] >= edge[0]) & (coords[:, axis] < edge[-1])
    return mask


class SmoothCandidateTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        names = ("s5n_pseudo", "s5e_deform", "s5e_candidate", "smooth_candidate")
        previous = {name: sys.modules[name] for name in names if name in sys.modules}

        def restore_modules():
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(previous)

        self.addCleanup(restore_modules)
        self.new_pipeline()
        self.before_import = self.pipeline_state()
        sys.modules.pop("smooth_candidate", None)
        self.smooth = importlib.import_module("smooth_candidate")
        self.after_import = self.pipeline_state()
        self.template = np.array([[1, 2, 3, 4, 5], [3, 6, 9, 12, 15]], dtype=np.float64)
        self.doc = self.smooth.build_c2_manifest(self.template, _N_ROWS, **_PARAMS)
        self.config = self.directory / "config.json"
        self.smooth.write_manifest(self.doc, self.config)
        self.config_sha = _file_digest(self.config)

    def new_pipeline(self):
        self.pipeline = ModuleType("s5n_pseudo")
        self.pipeline.refine = mock.Mock(name="original refine")
        self.pipeline.refine_params = mock.Mock(side_effect=lambda seed, threads: {
            "random_state": seed + 3, "n_jobs": threads, "n_estimators": 200, "num_leaves": 15,
        })
        self.pipeline.code_digests = mock.Mock(return_value={"s5n_pseudo.py": _file_digest(_ND / "s5n_pseudo.py")})
        self.pipeline.sha256_path = _file_digest
        self.pipeline.refinement_evidence = refinement_evidence
        self.pipeline.fid_mask = _fid_mask
        self.pipeline.s5c_unfold = SimpleNamespace(load_inputs=mock.Mock())
        self.pipeline.main = mock.Mock(name="s5n_pseudo.main")
        self.deform = ModuleType("s5e_deform")
        self.deform.install_ratio_truth = mock.Mock()
        sys.modules.update(s5n_pseudo=self.pipeline, s5e_deform=self.deform)
        sys.modules.pop("s5e_candidate", None)

    def pipeline_state(self):
        return dict(vars(self.pipeline)), dict(vars(self.deform))

    def install(self):
        self.smooth.install("C2", self.config, self.config_sha, self.template, _N_ROWS)

    def write_variant(self, doc):
        path = self.directory / "variant.json"
        self.smooth.write_manifest(doc, path)
        return path, _file_digest(path)

    def assert_variant_refused(self, doc):
        with self.assertRaises(self.smooth.SmoothRefusal):
            self.smooth.load_manifest(*self.write_variant(doc))

    def b0_digests(self):
        return {"s5n_pseudo.py": _file_digest(_ND / "s5n_pseudo.py"),
                "s5e_candidate.py": _file_digest(_ND / "s5e_candidate.py"),
                "s5e_deform.py": _file_digest(_ND / "s5e_deform.py"),
                "candidate": "B0", "candidate_refine_override": {}}

    def c2_digests(self):
        return {**self.b0_digests(), "smooth_candidate.py": _file_digest(_ND / "smooth_candidate.py"),
                "srff_refine.py": _file_digest(_SRFF), "candidate": "C2", "config_sha256": self.config_sha}

    def test_exact_manifest_bytes_and_round_trip(self):
        rng = np.random.default_rng(_PARAMS["seed"])
        D = _PARAMS["D"]
        expected = dict(schema="smooth-config-c2/1", module="srff_refine.py",
                        n_rows=_N_ROWS, n_rows_source=_SOURCE, **_PARAMS)
        arrays = {"mean": [2, 4, 6, 8, 10], "sd": [1, 2, 3, 4, 5],
                  "freq": rng.standard_normal((D, 5)), "phase": rng.uniform(0.0, 2.0 * np.pi, D)}
        for name, value in arrays.items():
            array = np.asarray(value, dtype=np.float64)
            expected[name] = array.tolist()
            expected[f"{name}_sha256"] = _digest(array.tobytes())
        raw = (json.dumps(expected, sort_keys=True, indent=1) + "\n").encode("utf-8")
        self.assertEqual(self.config.read_bytes(), raw)
        loaded = self.smooth.load_manifest(self.config, self.config_sha)
        self.assertEqual(loaded["schema"], "smooth-config-c2/1")
        self.assertEqual(loaded["module"], "srff_refine.py")
        rewritten = self.directory / "rewritten.json"
        self.smooth.write_manifest(loaded, rewritten)
        self.assertEqual(rewritten.read_bytes(), raw)

    def test_load_refuses_invalid_identity_scalars_and_json(self):
        with self.assertRaises(self.smooth.SmoothRefusal):
            self.smooth.load_manifest(self.config, "0" * 64)
        malformed = self.directory / "malformed.json"
        for raw in (b"{", b"[]", b"\xff"):
            malformed.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaises(self.smooth.SmoothRefusal):
                self.smooth.load_manifest(malformed, _digest(raw))
        invalid = {
            "schema": ("other",), "module": ("other",), "n_rows_source": ("other",),
            "n_rows": (_N_ROWS - 1, _N_ROWS + 1), "D": (32, 64.0), "c": (0, 2e-4),
            "seed": (True, 0, -1, 1.0), "max_iter": (True, 0, -1, 1.0),
            "threads": (True, 0, -1, 1.0), "tol": (True, 0, -1, np.inf, np.nan, "1e-8"),
        }
        for name, values in invalid.items():
            doc = dict(self.doc)
            del doc[name]
            with self.subTest(missing=name):
                self.assert_variant_refused(doc)
            for value in values:
                with self.subTest(name=name, value=value):
                    self.assert_variant_refused(dict(self.doc, **{name: value}))

    def test_load_refuses_bad_shapes_digests_and_one_ulp_changes(self):
        for name in ("mean", "sd", "freq", "phase"):
            with self.subTest(name=name):
                doc = dict(self.doc)
                del doc[f"{name}_sha256"]
                self.assert_variant_refused(doc)

                short = np.array(self.doc[name][:-1], dtype=np.float64)
                self.assert_variant_refused(dict(self.doc, **{
                    name: short.tolist(), f"{name}_sha256": _digest(short.tobytes()),
                }))

                shifted = np.array(self.doc[name], dtype=np.float64)
                shifted.flat[0] = np.nextafter(shifted.flat[0], np.inf)
                doc = dict(self.doc, **{name: shifted.tolist()})
                self.assert_variant_refused(doc)
                doc[f"{name}_sha256"] = _digest(shifted.tobytes())
                if name in ("freq", "phase"):
                    self.assert_variant_refused(doc)
                else:
                    with self.assertRaises(self.smooth.SmoothRefusal):
                        self.smooth.install("C2", *self.write_variant(doc), self.template, _N_ROWS)

        for value in (0.0, -1.0, np.inf, np.nan):
            sd = np.array(self.doc["sd"], dtype=np.float64)
            sd[0] = value
            with self.subTest(sd=value):
                self.assert_variant_refused(dict(self.doc, sd=sd.tolist(), sd_sha256=_digest(sd.tobytes())))
        self.assert_variant_refused(dict(self.doc, seed=_PARAMS["seed"] + 1))

    def test_build_refusals_and_template_selection(self):
        for n_rows in (_N_ROWS - 1, _N_ROWS + 1):
            with self.subTest(n_rows=n_rows), self.assertRaises(self.smooth.SmoothRefusal):
                self.smooth.build_c2_manifest(self.template, n_rows, **_PARAMS)
        for template in (self.template[:1], np.empty((0, 5)), self.template[:, :4], self.template * np.nan):
            with self.subTest(shape=template.shape), self.assertRaises(self.smooth.SmoothRefusal):
                self.smooth.build_c2_manifest(template, _N_ROWS, **_PARAMS)

        tmpl = np.arange(25, dtype=np.int32).reshape(5, 5)
        rows, n_rows = self.smooth.template_rows({
            "tmpl": tmpl, "tmpl_w": np.array([0, 11, -2, 4, 0]),
            "obs": object(), "measured": object(), "obs_counts": object(), "n_rows": 0,
        })
        self.assertEqual(n_rows, _N_ROWS)
        self.assertEqual(rows.dtype, np.dtype(np.float64))
        np.testing.assert_array_equal(rows, tmpl[[1, 3]])

    def test_import_and_install_refusals_leave_stand_ins_unchanged(self):
        self.assertEqual(self.before_import, self.after_import)
        self.assertNotIn("s5e_candidate", sys.modules)
        changed = self.template.copy()
        changed[1, 0] = np.nextafter(changed[1, 0], -np.inf)
        self.assertEqual(changed.mean(axis=0)[0], np.nextafter(self.doc["mean"][0], -np.inf))
        good = ("C2", self.config, self.config_sha, self.template, _N_ROWS)
        invalid = {
            "candidate": ("R", *good[1:]),
            "config digest": (*good[:2], "0" * 64, *good[3:]),
            "empty template": (*good[:3], np.empty((0, 5)), _N_ROWS),
            "NaN template": (*good[:3], self.template * np.nan, _N_ROWS),
            "one-ulp template": (*good[:3], changed, _N_ROWS),
            "lower row pin": (*good[:4], _N_ROWS - 1),
            "higher row pin": (*good[:4], _N_ROWS + 1),
        }
        for reason, args in invalid.items():
            with self.subTest(reason=reason), self.assertRaises(self.smooth.SmoothRefusal):
                self.smooth.install(*args)
            self.assertEqual(self.pipeline_state(), self.before_import)
            self.assertNotIn("s5e_candidate", sys.modules)
            self.deform.install_ratio_truth.assert_not_called()

    def test_install_layers_over_b0_and_fresh_candidates_keep_original_contracts(self):
        base = self.pipeline.refine_params(21, 1)
        original = dict(vars(self.pipeline))
        candidate = importlib.import_module("s5e_candidate")
        candidate.install("B0")
        b0_state = dict(vars(self.pipeline))
        self.pipeline.refine_params = original["refine_params"]
        self.pipeline.code_digests = original["code_digests"]
        self.deform.install_ratio_truth.reset_mock()
        self.install()
        self.deform.install_ratio_truth.assert_called_once_with(self.pipeline)
        self.assertEqual(b0_state.keys(), vars(self.pipeline).keys())
        for name, value in b0_state.items():
            if name not in ("refine", "refine_params", "code_digests"):
                self.assertIs(getattr(self.pipeline, name), value)
        self.assertEqual(self.pipeline.refine_params(21, 1), base)
        self.assertIsNot(self.pipeline.refine, b0_state["refine"])
        self.assertEqual(self.pipeline.code_digests(), self.c2_digests())

        for name, override in (("B0", {}), ("R", {"n_estimators": 400, "num_leaves": 31})):
            with self.subTest(candidate=name):
                self.new_pipeline()
                refine = self.pipeline.refine
                fresh = importlib.import_module("s5e_candidate")
                self.assertEqual(fresh.install(name), override)
                self.assertIs(self.pipeline.refine, refine)
                self.assertEqual(self.pipeline.refine_params(21, 1), {**base, **override})
                self.assertEqual(self.pipeline.code_digests(), {
                    **self.b0_digests(), "candidate": name, "candidate_refine_override": override,
                })

    def test_refine_matches_direct_solver_and_evidence(self):
        self.install()
        solver = importlib.import_module("srff_refine")
        feat = np.random.default_rng(631).uniform(1, 5, (7, 5)).astype(np.float32)
        feat[[2, 5]] = feat[[0, 3]]
        feat[[1, 4]] = np.nan
        signed_w = np.array([100000, 0, -85000, 175000, 0, -40000, 90000], dtype=np.int32)
        keep = signed_w != 0
        s = signed_w[keep].astype(np.float64)
        lam = _PARAMS["c"] * _N_ROWS
        arrays = {name: np.asarray(self.doc[name], dtype=np.float64)
                  for name in ("mean", "sd", "freq", "phase")}
        w, g, frac = solver.refine_stay_positive_srff(
            feat[keep].astype(np.float64), s, **arrays, lam=lam,
            threads=1, tol=_PARAMS["tol"], max_iter=_PARAMS["max_iter"],
        )

        timer = SimpleNamespace(time=mock.Mock(side_effect=[10.0, 10.125]))
        evidence_call = mock.Mock(wraps=refinement_evidence)
        with mock.patch.object(self.smooth, "time", timer), mock.patch.object(
                self.pipeline, "refinement_evidence", evidence_call):
            w_ref, ev = self.pipeline.refine(feat, signed_w, estimator_seed=999, threads=1)
        self.assertEqual(w_ref.shape, signed_w.shape)
        self.assertEqual(w_ref[~keep].tobytes(), np.zeros(2, dtype=np.float64).tobytes())
        self.assertEqual(w_ref[keep].tobytes(), w.tobytes())
        passed_s = evidence_call.call_args.args[0]
        self.assertEqual(passed_s.dtype, np.dtype(np.float64))
        self.assertEqual(passed_s.tobytes(), s.tobytes())
        expected = refinement_evidence(s, w, g, frac, dict(_PARAMS, lam=lam), 0.125)
        expected["identity"] = dict(
            candidate="C2", module="srff_refine.py", module_sha256=_file_digest(_SRFF),
            config_sha256=self.config_sha, seed=_PARAMS["seed"], threads=1, D=_PARAMS["D"], lam=lam,
            n_rows_pinned=_N_ROWS, n_rows_fit=5, n_dropped=2, frac_clipped=float(frac), seconds=0.125,
        )
        self.assertEqual(ev, expected)
        self.assertEqual(self.pipeline.code_digests(), self.c2_digests())
        with self.assertRaises(self.smooth.SmoothRefusal):
            self.pipeline.refine(feat, signed_w, estimator_seed=999, threads=2)
        with self.assertRaises(self.smooth.SmoothRefusal):
            self.pipeline.refine(feat, signed_w, estimator_seed=999, threads=1, refine_fn=mock.Mock())

    def make_cli_inputs(self):
        npz = self.directory / "input.npz"
        bkg = self.directory / "bkg.npz"
        rows = np.vstack((self.template, np.full(5, 5.0), np.full(5, 7.0), np.full(5, 20.0)))
        weights = np.array([2, 93, 0, -2, 1], dtype=np.int32)
        measured = np.full((3, 5), 18.0)
        np.savez(npz, measured=measured)
        np.savez(bkg, bkg_reco=rows, bkg_w=weights, bkg_nd=np.ones(5))

        class Inputs(dict):
            def __getitem__(self, key):
                if key != "edges":
                    raise AssertionError(f"unexpected input access {key!r}")
                return super().__getitem__(key)

        self.pipeline.s5c_unfold.load_inputs.return_value = Inputs(edges=[[0, 20]] * 5, measured=measured)
        prefix = ["--candidate", "C2", "--config", f"{self.config}:{self.config_sha}", "--"]
        rest = ["--npz", str(npz), "--expect-npz-sha256", _file_digest(npz),
                "--bkg", str(bkg), "--expect-bkg-sha256", _file_digest(bkg),
                "--data", "--threads", "1", "--bkg-mode", "negweight-refined"]
        return prefix, rest, rows, weights

    def test_main_usage(self):
        for argv in ([], ["--candidate", "C2"], ["--candidate", "B0", "--config", "p:sha", "--"],
                     ["--candidate", "C2", "--config", "p:sha"],
                     ["--candidate", "C2", "--config", "p", "--"]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(self.smooth.main(argv), 2)
                self.assertIn("usage:", err.getvalue())
        self.pipeline.main.assert_not_called()

    def test_main_refusals_do_not_rebind_or_forward(self):
        prefix, rest, rows, weights = self.make_cli_inputs()
        tampered = self.directory / "tampered.json"
        tampered.write_bytes(self.config.read_bytes() + b"\n")
        mismatch = self.directory / "mismatch.npz"
        rows[0, 0] += 0.25
        np.savez(mismatch, bkg_reco=rows, bkg_w=weights, bkg_nd=np.ones(5))
        missing = self.directory / "missing.npz"
        np.savez(missing, bkg_reco=rows, bkg_w=weights)
        baseline = self.pipeline_state()
        cases = {
            "npz digest": prefix + rest[:3] + ["0" * 64] + rest[4:],
            "bkg digest": prefix + rest[:7] + ["0" * 64] + rest[8:],
            "missing npz arguments": prefix + rest[4:],
            "tampered config": prefix[:3] + [f"{tampered}:{self.config_sha}", "--"] + rest,
            "template mismatch": prefix + rest[:5] + [str(mismatch), rest[6], _file_digest(mismatch)] + rest[8:],
            "missing background key": prefix + rest[:5] + [str(missing), rest[6], _file_digest(missing)] + rest[8:],
        }
        for reason, argv in cases.items():
            self.pipeline.s5c_unfold.load_inputs.reset_mock()
            with self.subTest(reason=reason), self.assertRaises(self.smooth.SmoothRefusal):
                self.smooth.main(argv)
            self.assertEqual(self.pipeline_state(), baseline)
            self.deform.install_ratio_truth.assert_not_called()
            self.pipeline.main.assert_not_called()
            if reason in ("npz digest", "bkg digest", "missing npz arguments"):
                self.pipeline.s5c_unfold.load_inputs.assert_not_called()

    def test_main_uses_only_background_template_and_forwards_original_args(self):
        prefix, rest, rows, weights = self.make_cli_inputs()
        original_refine = self.pipeline.refine
        original_digests = self.pipeline.code_digests
        template_rows = self.smooth.template_rows

        def select_template(exp):
            self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
            np.testing.assert_array_equal(exp["tmpl"], rows[:-1])
            np.testing.assert_array_equal(exp["tmpl_w"], weights[:-1])
            self.assertEqual(exp["tmpl_w"].dtype, np.dtype(np.float64))
            return template_rows(exp)

        def forward(argv):
            self.assertEqual(argv, rest)
            self.assertIsNot(self.pipeline.refine, original_refine)
            self.assertIsNot(self.pipeline.code_digests, original_digests)
            self.assertEqual(self.pipeline.refine.__module__, "smooth_candidate")
            self.assertEqual(self.pipeline.code_digests.__module__, "smooth_candidate")
            self.assertEqual(self.pipeline.code_digests(), self.c2_digests())
            return 17

        self.pipeline.main.side_effect = forward
        with mock.patch.object(self.smooth, "template_rows", side_effect=select_template) as select:
            self.assertEqual(self.smooth.main(prefix + rest), 17)
            select.assert_called_once()
        self.pipeline.s5c_unfold.load_inputs.assert_called_once_with(Path(rest[1]))
        self.pipeline.main.assert_called_once_with(rest)
        self.deform.install_ratio_truth.assert_called_once_with(self.pipeline)


if __name__ == "__main__":
    unittest.main()
