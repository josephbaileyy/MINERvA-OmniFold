import builtins
import hashlib
import importlib
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr
from copy import deepcopy
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))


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


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_digest(value):
    return hashlib.sha256(np.asarray(value, dtype=np.float64).tobytes()).hexdigest()


def fid_mask(coords, edges):
    mask = np.ones(len(coords), dtype=bool)
    for axis, edge in enumerate(edges):
        mask &= (coords[:, axis] >= edge[0]) & (coords[:, axis] < edge[-1])
    return mask


def base_refine_params(estimator_seed, threads):
    return {"random_state": estimator_seed + 3, "n_estimators": 200, "num_leaves": 15, "n_jobs": threads}


def base_refine(*args, **kwargs):
    raise AssertionError("the base refinement was called")


def base_digests():
    return {"s5n_pseudo.py": "base pseudo digest"}


def install_ratio_truth(module):
    module.truth_weight = deform.truth_weight


pseudo = ModuleType("s5n_pseudo")
pseudo.refinement_evidence = refinement_evidence
pseudo.refine_params = base_refine_params
pseudo.refine = base_refine
pseudo.code_digests = base_digests
pseudo.truth_weight = object()
pseudo.fid_mask = fid_mask
pseudo.sha256_path = lambda path: "stand-in deform digest" if path.name == "s5e_deform.py" else file_digest(path)
deform = ModuleType("s5e_deform")
deform.truth_weight = object()
deform.install_ratio_truth = install_ratio_truth
sys.modules.update(s5n_pseudo=pseudo, s5e_deform=deform)

import smooth_candidate as smooth
import s5e_candidate
import srff_refine


PINNED_ROWS = 3289238
ROWS_SOURCE = "fs4-manifest-full.json sha256 7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26"
SETTINGS = dict(D=64, c=1e-4, seed=12, tol=1e-10, max_iter=500, threads=1)
VIRTUAL = Path("/smooth-candidate-test")
CONFIG = VIRTUAL / "config.json"
INPUT = VIRTUAL / "input.npz"
BKG = VIRTUAL / "background.npz"


class SmoothCandidateTests(unittest.TestCase):
    def setUp(self):
        self.template = np.array([[0, 1, 2, 3, 4], [2, 3, 4, 5, 6]], dtype=np.float64)
        self.files = {INPUT: b"input fixture"}
        self.bkg = {
            "bkg_reco": np.vstack((self.template, [1] * 5, [3] * 5, [7] * 5)).astype(np.float32),
            "bkg_w": np.array([3, 1, 0, -1, 1], dtype=np.int32),
            "bkg_nd": np.zeros(1),
        }
        self.store_background(self.bkg)
        self.load_inputs = Mock(return_value={"edges": [(-1, 7)] * 5, "measured": object(),
                                              "measured_weights": object()})
        self.downstream = Mock(side_effect=self.assert_c2_then_return)
        self.enterContext(patch.object(pseudo, "s5c_unfold", SimpleNamespace(load_inputs=self.load_inputs), create=True))
        self.enterContext(patch.object(pseudo, "main", self.downstream, create=True))
        self.ratio_install = self.enterContext(patch.object(deform, "install_ratio_truth", wraps=install_ratio_truth))
        self.initial = vars(pseudo).copy()
        self.initial_deform = vars(deform).copy()
        self.addCleanup(self.restore_pseudo)
        open_path = Path.open

        def fixture_open(path, mode="r", *args, **kwargs):
            if path.parent == VIRTUAL:
                if mode != "rb":
                    raise AssertionError(f"unexpected file mode {mode}")
                if path not in self.files:
                    raise FileNotFoundError(path)
                return io.BytesIO(self.files[path])
            return open_path(path, mode, *args, **kwargs)

        self.enterContext(patch.object(Path, "open", fixture_open))
        self.enterContext(patch.object(Path, "write_bytes", lambda path, raw: self.files.__setitem__(path, raw)))
        self.doc = smooth.build_c2_manifest(self.template, PINNED_ROWS, **SETTINGS)
        self.sha = self.store_manifest(self.doc)

    def restore_pseudo(self):
        vars(pseudo).clear()
        vars(pseudo).update(self.initial)

    def store_manifest(self, doc):
        smooth.write_manifest(doc, CONFIG)
        return file_digest(CONFIG)

    def store_background(self, archive):
        blob = io.BytesIO()
        np.savez(blob, **archive)
        self.files[BKG] = blob.getvalue()

    def args(self, *rest, config_sha=None):
        return ["--candidate", "C2", "--config", f"{CONFIG}:{config_sha or self.sha}", "--",
                "--npz", str(INPUT), "--bkg", str(BKG), "--expect-npz-sha256", file_digest(INPUT),
                "--expect-bkg-sha256", file_digest(BKG), *rest]

    def assert_unmodified(self):
        self.assertEqual(vars(pseudo), self.initial)
        self.assertEqual(vars(deform), self.initial_deform)
        self.ratio_install.assert_not_called()
        self.downstream.assert_not_called()

    def assert_c2_then_return(self, rest):
        self.assertIsNot(pseudo.refine, base_refine)
        self.assertIsNot(pseudo.code_digests, base_digests)
        self.assertEqual(pseudo.code_digests(), self.expected_digests("C2"))
        return 17

    def expected_digests(self, candidate):
        digests = {**base_digests(), "s5e_candidate.py": file_digest(ND / "s5e_candidate.py"),
                   "s5e_deform.py": "stand-in deform digest", "candidate": candidate,
                   "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31} if candidate == "R" else {}}
        if candidate == "C2":
            digests.update({"smooth_candidate.py": file_digest(ND / "smooth_candidate.py"),
                            "srff_refine.py": file_digest(ND.parent / "2d-unfolding" / "srff_refine.py"),
                            "config_sha256": self.sha})
        return digests

    def run_main(self, args):
        real_load = np.load

        def load_background(path, *, allow_pickle):
            self.assertEqual(path, BKG)
            self.assertIs(allow_pickle, True)
            return real_load(io.BytesIO(self.files[path]), allow_pickle=allow_pickle)

        with patch.object(smooth.np, "load", side_effect=load_background):
            return smooth.main(args)

    def test_exact_manifest_bytes_and_rewrite(self):
        self.assertEqual(smooth.CANDIDATES, ("C2",))
        self.assertEqual(smooth.N_ROWS, PINNED_ROWS)
        self.assertEqual(smooth.N_ROWS_SOURCE, ROWS_SOURCE)
        self.assertNotIn("\n", smooth.N_ROWS_SOURCE)
        self.assertEqual(self.doc["schema"], "smooth-config-c2/1")
        self.assertEqual(self.doc["module"], "srff_refine.py")
        expected = {"schema": "smooth-config-c2/1", "module": "srff_refine.py", "n_rows_source": ROWS_SOURCE,
                    "n_rows": PINNED_ROWS, **SETTINGS}
        freq, phase = srff_refine.draw_frequencies(5, SETTINGS["D"], SETTINGS["seed"])
        for name, value in (("mean", [1, 2, 3, 4, 5]), ("sd", [1] * 5), ("freq", freq), ("phase", phase)):
            expected[name] = np.asarray(value, dtype=np.float64).tolist()
            expected[name + "_sha256"] = array_digest(value)
        expected_bytes = (json.dumps(expected, sort_keys=True, indent=1) + "\n").encode("utf-8")
        self.assertEqual(CONFIG.read_bytes(), expected_bytes)
        reloaded = smooth.load_manifest(CONFIG, self.sha)
        self.assertEqual(reloaded, expected)
        self.assertEqual(self.store_manifest(reloaded), self.sha)
        self.assertEqual(CONFIG.read_bytes(), expected_bytes)

    def test_template_rows_ignores_other_keys_and_uses_pinned_count(self):
        exp = {"tmpl": self.bkg["bkg_reco"], "tmpl_w": self.bkg["bkg_w"],
               "obs": object(), "obs_counts": object(), "n_rows": -1, "measured": object()}
        rows, n_rows = smooth.template_rows(exp)
        self.assertEqual(n_rows, PINNED_ROWS)
        self.assertEqual(rows.dtype, np.float64)
        np.testing.assert_array_equal(rows, self.bkg["bkg_reco"][[0, 1, 4]])

    def test_build_refusals(self):
        for template, n_rows, reason in (
            (self.template, PINNED_ROWS - 1, "n_rows"),
            (self.template, PINNED_ROWS + 1, "n_rows"),
            (np.ones((2, 5)), PINNED_ROWS, "standard deviations"),
            (np.empty((0, 5)), PINNED_ROWS, "template features"),
            (np.ones((2, 4)), PINNED_ROWS, "template features"),
            (np.full((2, 5), np.nan), PINNED_ROWS, "template features"),
            ([["not numeric"] * 5], PINNED_ROWS, "invalid template features"),
            (self.template * 1e200, PINNED_ROWS, "standard deviations"),
        ):
            with self.subTest(reason=reason, n_rows=n_rows), self.assertRaisesRegex(smooth.SmoothRefusal, reason):
                smooth.build_c2_manifest(template, n_rows, **SETTINGS)
        with self.assertRaisesRegex(smooth.SmoothRefusal, "cannot draw"):
            smooth.build_c2_manifest(self.template, PINNED_ROWS, **{**SETTINGS, "seed": -1})

    def test_manifest_read_digest_and_json_refusals(self):
        with self.assertRaisesRegex(smooth.SmoothRefusal, "cannot read"):
            smooth.load_manifest(VIRTUAL / "missing.json", self.sha)
        with self.assertRaisesRegex(smooth.SmoothRefusal, "digest"):
            smooth.load_manifest(CONFIG, "0" * 64)
        for raw, reason in ((b"{", "invalid C2 manifest JSON"), (b"[]", "must be an object")):
            self.files[CONFIG] = raw
            with self.subTest(raw=raw), self.assertRaisesRegex(smooth.SmoothRefusal, reason):
                smooth.load_manifest(CONFIG, file_digest(CONFIG))

    def test_invalid_or_missing_manifest_fields(self):
        bad_fields = {
            "schema": ("wrong",), "module": ("wrong.py",), "n_rows_source": (ROWS_SOURCE + "\n",),
            "n_rows": (PINNED_ROWS - 1, PINNED_ROWS + 1, str(PINNED_ROWS)), "D": (63, 64.0, True),
            "c": (0.1, "0.0001", True), "seed": (0, -1, True, 1.0), "max_iter": (0, -1, True, 1.0),
            "threads": (0, -1, True, 1.0), "tol": (0, -1, True, "1e-10", np.nan, np.inf, 10**400),
        }
        for field in ("mean", "sd", "freq", "phase"):
            bad_fields[field] = ([], ["invalid"], np.nan)
            bad_fields[field + "_sha256"] = ("0" * 64,)
        for field, bad_values in bad_fields.items():
            for value in (*bad_values, None):
                with self.subTest(field=field, value=value):
                    doc = deepcopy(self.doc)
                    if value is None:
                        del doc[field]
                    else:
                        doc[field] = value
                    with self.assertRaises(smooth.SmoothRefusal):
                        smooth.load_manifest(CONFIG, self.store_manifest(doc))
        for value in (0.0, -1.0, np.nan, np.inf):
            doc = deepcopy(self.doc)
            doc["sd"][0] = value
            doc["sd_sha256"] = array_digest(doc["sd"])
            with self.subTest(sd=value), self.assertRaisesRegex(smooth.SmoothRefusal, "sd"):
                smooth.load_manifest(CONFIG, self.store_manifest(doc))

    def test_one_ulp_array_mutations(self):
        for name in ("mean", "sd", "freq", "phase"):
            with self.subTest(name=name):
                doc = deepcopy(self.doc)
                array = np.asarray(doc[name])
                array.flat[0] = np.nextafter(array.flat[0], np.inf)
                doc[name] = array.tolist()
                with self.assertRaisesRegex(smooth.SmoothRefusal, f"{name} digest"):
                    smooth.load_manifest(CONFIG, self.store_manifest(doc))
                doc[name + "_sha256"] = array_digest(array)
                sha = self.store_manifest(doc)
                if name in ("freq", "phase"):
                    with self.assertRaisesRegex(smooth.SmoothRefusal, "seeded draw"):
                        smooth.load_manifest(CONFIG, sha)
                else:
                    with self.assertRaisesRegex(smooth.SmoothRefusal, "template statistics"):
                        smooth.install("C2", CONFIG, sha, self.template, PINNED_ROWS)
                self.assert_unmodified()

    def test_load_wraps_seeded_draw_failure(self):
        with patch.object(smooth, "draw_frequencies", side_effect=RuntimeError), \
                self.assertRaisesRegex(smooth.SmoothRefusal, "cannot draw"):
            smooth.load_manifest(CONFIG, self.sha)

    def test_import_and_failed_installs_leave_stand_ins_unchanged(self):
        real_import = builtins.__import__

        def reject_candidate_import(name, *args, **kwargs):
            self.assertNotIn(name, ("s5n_pseudo", "s5e_candidate", "s5e_deform"))
            return real_import(name, *args, **kwargs)

        nudged = self.template.copy()
        nudged[1, 0] = np.nextafter(nudged[1, 0], np.inf)
        with patch.object(builtins, "__import__", side_effect=reject_candidate_import):
            importlib.reload(smooth)
            self.assert_unmodified()
            for candidate, sha, template, n_rows, reason in (
                ("B0", self.sha, self.template, PINNED_ROWS, "unknown"),
                ("C2", "0" * 64, self.template, PINNED_ROWS, "digest"),
                ("C2", self.sha, np.empty((0, 5)), PINNED_ROWS, "template features"),
                ("C2", self.sha, np.full((2, 5), np.nan), PINNED_ROWS, "template features"),
                ("C2", self.sha, nudged, PINNED_ROWS, "template statistics"),
                ("C2", self.sha, self.template, PINNED_ROWS - 1, "n_rows"),
                ("C2", self.sha, self.template, PINNED_ROWS + 1, "n_rows"),
            ):
                with self.subTest(reason=reason, n_rows=n_rows):
                    with self.assertRaisesRegex(smooth.SmoothRefusal, reason):
                        smooth.install(candidate, CONFIG, sha, template, n_rows)
                    self.assert_unmodified()

    def test_c2_changes_only_refine_and_digests_after_b0(self):
        actual_install = s5e_candidate.install
        after_b0 = {}

        def capture_b0(candidate):
            self.assertEqual(candidate, "B0")
            actual_install(candidate)
            after_b0.update(vars(pseudo))

        with patch.object(s5e_candidate, "install", side_effect=capture_b0):
            smooth.install("C2", CONFIG, self.sha, self.template, PINNED_ROWS)
        self.ratio_install.assert_called_once_with(pseudo)
        self.assertEqual(set(vars(pseudo)), set(after_b0))
        self.assertEqual({key for key, value in after_b0.items() if value is not vars(pseudo)[key]},
                         {"refine", "code_digests"})
        self.assertEqual(pseudo.refine_params(42, 1), base_refine_params(42, 1))
        self.assertEqual(pseudo.code_digests(), self.expected_digests("C2"))
        for candidate in ("B0", "R"):
            with self.subTest(candidate=candidate):
                self.restore_pseudo()
                s5e_candidate.install(candidate)
                params = base_refine_params(42, 1)
                if candidate == "R":
                    params.update(n_estimators=400, num_leaves=31)
                self.assertEqual(pseudo.refine_params(42, 1), params)
                self.assertEqual(pseudo.code_digests(), self.expected_digests(candidate))
                self.assertIs(pseudo.refine, base_refine)

    def test_refine_matches_direct_call_and_evidence(self):
        smooth.install("C2", CONFIG, self.sha, self.template, PINNED_ROWS)
        feat = np.random.default_rng(17).normal(size=(8, 5)).astype(np.float32)
        signed_w = np.array([80000, -30000, 0, 60000, -20000, 0, 70000, -20000], dtype=np.int32)
        keep = signed_w != 0
        feat[1] = feat[0]  # Contact certifies overlap.
        feat[~keep] = np.nan
        s = signed_w[keep].astype(np.float64)
        lam = SETTINGS["c"] * PINNED_ROWS
        overlap = {}
        direct_w, direct_g, direct_frac = srff_refine.refine_stay_positive_srff(
            feat[keep].astype(np.float64), s,
            **{key: np.array(self.doc[key], dtype=np.float64) for key in ("mean", "sd", "freq", "phase")},
            lam=lam, threads=1, tol=SETTINGS["tol"], max_iter=SETTINGS["max_iter"], overlap_info=overlap,
        )
        clock = SimpleNamespace(perf_counter=Mock(side_effect=[10, 10.25]))
        with patch.object(pseudo, "refinement_evidence", wraps=refinement_evidence) as evidence, \
                patch.object(smooth, "time", clock):
            weights, ev = pseudo.refine(feat, signed_w, estimator_seed=91, threads=1)
        evidence.assert_called_once()
        evidence_weights = evidence.call_args.args[0]
        self.assertEqual(evidence_weights.dtype, np.float64)
        self.assertEqual(evidence_weights.tobytes(), s.tobytes())
        self.assertEqual(weights.shape, signed_w.shape)
        self.assertEqual(weights[~keep].tobytes(), np.zeros(2, dtype=np.float64).tobytes())
        self.assertEqual(weights[keep].tobytes(), direct_w.tobytes())
        identity = ev.pop("identity")
        self.assertEqual(ev, refinement_evidence(s, direct_w, direct_g, direct_frac, {**SETTINGS, "lam": lam}, 0.25))
        self.assertEqual(identity, {
            "candidate": "C2", "module": "srff_refine.py", "module_sha256": self.expected_digests("C2")["srff_refine.py"],
            "config_sha256": self.sha, "seed": SETTINGS["seed"], "threads": 1, "D": SETTINGS["D"], "lam": lam,
            "n_rows_pinned": PINNED_ROWS, "n_rows_fit": len(s), "n_dropped": 2, "frac_clipped": float(direct_frac),
            "seconds": 0.25, "overlap_path": overlap["overlap_path"], "overlap_k": overlap["k"],
            "overlap_seed": overlap["seed"], "overlap_n_rows": overlap["n_rows"],
        })
        self.assertEqual(identity["overlap_k"], srff_refine.OVERLAP_K)
        self.assertEqual(identity["overlap_seed"], srff_refine.OVERLAP_SEED)
        self.assertEqual(identity["overlap_n_rows"], keep.sum())
        self.assertEqual(pseudo.code_digests(), self.expected_digests("C2"))

    def test_refine_refusals(self):
        smooth.install("C2", CONFIG, self.sha, self.template, PINNED_ROWS)
        w = np.array([2, -1], dtype=np.int32)
        with self.assertRaisesRegex(smooth.SmoothRefusal, "thread count"):
            pseudo.refine(self.template, w, 91, 2)
        fake_refine = Mock()
        with self.assertRaisesRegex(smooth.SmoothRefusal, "own refinement"):
            pseudo.refine(self.template, w, 91, 1, refine_fn=fake_refine)
        fake_refine.assert_not_called()
        with self.assertRaisesRegex(smooth.SmoothRefusal, "convex hulls") as caught:
            pseudo.refine(self.template, w, 91, 1)
        self.assertIsInstance(caught.exception.__cause__, srff_refine.SRFFRefusal)

    def test_refine_accepts_positive_integer_tolerance_from_manifest(self):
        sha = self.store_manifest({**self.doc, "tol": 1})
        smooth.install("C2", CONFIG, sha, self.template, PINNED_ROWS)
        feat = np.vstack((self.template, self.template[0]))
        signed_w = np.array([2, 2, -1], dtype=np.int32)
        _, ev = pseudo.refine(feat, signed_w, 91, 1)
        self.assertEqual(ev["classifier_params"]["tol"], 1)

    def test_main_usage(self):
        for args in ([], ["--candidate", "R", "--config", "x:y", "--"],
                     ["--candidate", "C2", "--config", "missing-digest", "--"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()):
                self.assertEqual(smooth.main(args), 2)
        self.assert_unmodified()

    def test_main_forwards_pseudo_bootstrap_and_only_uses_background_template(self):
        args = self.args("--pseudo-seed", "3", "--bootstrap-seeds", "0:9", "--threads=1")
        with patch.object(smooth, "template_rows", wraps=smooth.template_rows) as template_rows:
            self.assertEqual(self.run_main(args), 17)
        self.load_inputs.assert_called_once_with(INPUT)
        self.downstream.assert_called_once_with(args[5:])
        self.ratio_install.assert_called_once_with(pseudo)
        template_rows.assert_called_once()
        exp, = template_rows.call_args.args
        self.assertEqual(set(exp), {"tmpl", "tmpl_w"})
        np.testing.assert_array_equal(exp["tmpl"], self.bkg["bkg_reco"][:4])
        np.testing.assert_array_equal(exp["tmpl_w"], self.bkg["bkg_w"][:4])
        self.assertEqual(exp["tmpl_w"].dtype, np.float64)

    def test_main_refuses_data_before_any_io_or_install(self):
        for flags in (("--data",), ("--dat",), ("--da",), ("--d",), ("--data=1",),
                      ("--data", "--bootstrap-seeds", "0:9")):
            args = self.args(*flags)
            blocker = AssertionError("data guard allowed input access")
            with self.subTest(flags=flags), patch.object(smooth, "_sha256_path", side_effect=blocker), \
                    patch.object(smooth.hashlib, "sha256", side_effect=blocker), \
                    patch.object(Path, "open", side_effect=blocker), \
                    patch.object(smooth.np, "load", side_effect=blocker), \
                    patch.object(smooth, "load_manifest", side_effect=blocker), \
                    patch.object(smooth, "install", side_effect=blocker):
                with self.assertRaisesRegex(smooth.SmoothRefusal, "observed-data"):
                    smooth.main(args)
                self.assert_unmodified()
                self.load_inputs.assert_not_called()

    def test_main_refuses_invalid_paths_or_digests_before_loading(self):
        args = self.args("--pseudo-seed", "3")
        for flag, replacement, reason in (
            ("--expect-npz-sha256", "0" * 64, "input digest"),
            ("--expect-bkg-sha256", "0" * 64, "input digest"),
            ("--npz", str(VIRTUAL / "missing.npz"), "cannot hash"),
            ("--bkg", str(VIRTUAL / "missing.npz"), "cannot hash"),
            ("--npz", None, "expected digests"),
            ("--expect-bkg-sha256", None, "expected digests"),
        ):
            with self.subTest(flag=flag, replacement=replacement), redirect_stderr(io.StringIO()):
                bad_args = args.copy()
                i = args.index(flag)
                if replacement is None:
                    del bad_args[i:i + 2]
                else:
                    bad_args[i + 1] = replacement
                with self.assertRaisesRegex(smooth.SmoothRefusal, reason):
                    self.run_main(bad_args)
                self.load_inputs.assert_not_called()
                self.assert_unmodified()

    def test_main_refuses_tampered_config_and_template_mismatch(self):
        args = self.args("--pseudo-seed", "3")
        orig = self.files[CONFIG]
        self.files[CONFIG] = orig + b" "
        with self.assertRaisesRegex(smooth.SmoothRefusal, "manifest digest"):
            self.run_main(args)
        self.assert_unmodified()

        self.files[CONFIG] = orig
        self.bkg["bkg_reco"][1, 0] = 2.5
        self.store_background(self.bkg)
        with self.assertRaisesRegex(smooth.SmoothRefusal, "template statistics"):
            self.run_main(self.args("--pseudo-seed", "3"))
        self.assert_unmodified()

    def test_main_refuses_each_missing_background_key(self):
        for key in self.bkg:
            with self.subTest(key=key):
                self.store_background({name: value for name, value in self.bkg.items() if name != key})
                with self.assertRaisesRegex(smooth.SmoothRefusal, "cannot load C2 inputs"):
                    self.run_main(self.args("--pseudo-seed", "3"))
                self.assert_unmodified()


if __name__ == "__main__":
    unittest.main()
