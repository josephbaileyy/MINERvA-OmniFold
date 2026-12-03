"""Harness for fdbias_truths.py (FDBIAS Amendment A's adapters). Local only: synthetic inputs on the real 5D grid
(the fine edges of a committed s5p file), real committed ratio files loaded by pin. Every case has an expected value;
rc 0 means every case passed. Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -I test_fdbias_truths.py
Set FDBIAS_TRUTHS_MODULE to test another copy of the wrapper (the mutant runner)."""
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("FDBIAS_TRUTHS_MODULE", HERE / "fdbias_truths.py"))
spec = importlib.util.spec_from_file_location("fdbias_truths_under_test", SRC)
ft = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ft)
toys, s5n, s5p, regrade = ft.fd_1b_toys, ft.s5n_pseudo, ft.s5p_truths, ft.fd_f0_regrade
import s5e_candidate  # noqa: E402  (on sys.path through the wrapper)

s5e_candidate.install(toys.CONFIG)          # the native state fd_1b_toys.run sets up before any experiment
NATIVE_STATE = (toys.truth_model, s5n.truth_weight, s5n.TRUTHS)


def grid_edges():
    f = json.loads((ft.REPO / "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json").read_text())
    return [np.asarray(e, float) for e in f["fine_edges"]]


def synthetic_inputs(seed=7, n=6000, nb=800):
    rng = np.random.default_rng(seed)
    edges = grid_edges()
    lo, hi = np.array([e[0] for e in edges]), np.array([e[-1] for e in edges])
    gen = lo + (hi - lo) * rng.random((n, len(edges)))
    reco = np.clip(gen + 0.03 * (hi - lo) * rng.standard_normal(gen.shape), lo, hi - 1e-9)
    shape = [len(e) - 1 for e in edges]
    inputs = {"MCgen": gen, "MCreco": reco, "edges": edges, "pass_reco": rng.random(n) < 0.8,
              "pass_truth": np.ones(n, bool), "w_truth": 0.5 + rng.random(n), "w_reco": 0.5 + rng.random(n),
              "measured": reco[rng.random(n) < 0.5], "denom_nd": np.full(shape, 50.0),
              "flux": np.full(shape[0], 1e-8), "data_pot": 1e20, "n_nucleons": 3e30}
    bkg = {"bkg_reco": lo + (hi - lo) * rng.random((nb, len(edges))), "bkg_w": 0.1 + rng.random(nb)}
    return inputs, bkg


INPUTS, BKG = synthetic_inputs()
def _load():
    """Load the ratios by pin once; a failure is re-raised inside each test that needs them, so it is reported
    against that test's class rather than as an import error."""
    try:
        return {t: ft.load_ratio(t)[0] for t in ("W1", "stage0c_gibuu", "A7_mnvtune", "W2", "W3")}, None
    except Exception as e:  # noqa: BLE001
        return None, e


_RATIOS, _RATIO_ERR = _load()


class _Ratios(dict):
    def __getitem__(self, k):
        if _RATIO_ERR is not None:
            raise _RATIO_ERR
        return _RATIOS[k]


RATIOS = _Ratios()


class _Adapted(dict):
    def _d(self):
        return {t: RATIOS[t] for t in ("W1", "stage0c_gibuu", "A7_mnvtune")}

    def __getitem__(self, k):
        return self._d()[k]

    def items(self):
        return self._d().items()

    def __iter__(self):
        return iter(self._d())

    def __len__(self):
        return 3


ADAPTED = _Adapted()


def run(truth, mode="toy", seed=4_800_000 + 1_000):
    ratio = None if truth == "nominal" else RATIOS[truth]
    return toys.experiment(mode, None, seed, INPUTS, BKG, truth, ratio, None, None, None)


def same(a, b, tc, where):
    """Exact equality of experiment() outputs (dicts of arrays and scalars, arrays)."""
    if isinstance(a, dict):
        tc.assertEqual(sorted(a), sorted(b), where)
        for k in a:
            same(a[k], b[k], tc, f"{where}.{k}")
    elif isinstance(a, (list, tuple)):
        tc.assertEqual(len(a), len(b), where)
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, tc, f"{where}[{i}]")
    elif isinstance(a, np.ndarray):
        tc.assertTrue(np.array_equal(a, b, equal_nan=True), f"{where}: arrays differ")
    else:
        tc.assertEqual(a, b, where)


class Identity(unittest.TestCase):
    """With both adapters installed, the native truths give exactly fd_1b_toys's unpatched outputs."""
    def test_native_truths_unchanged(self):
        for truth in ft.NATIVE:
            for mode in ("toy", "derivation"):
                with self.subTest(truth=truth, mode=mode):
                    base = run(truth, mode)
                    with ft.adapted(ADAPTED, ("I", "II")):
                        got = run(truth, mode)
                    same(base, got, self, f"{truth}/{mode}")

    def test_native_truth_model_answer_unchanged(self):
        with ft.adapted(ADAPTED, ("I", "II")):
            self.assertEqual([toys.truth_model(t) for t in ft.NATIVE],
                             [("nominal", 0.0), ("ratio_nd", 1.0), ("ratio_nd", 1.0)])


class AdapterI(unittest.TestCase):
    def test_w1_weight_is_s5n_eavail_weight(self):
        want = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], RATIOS["W1"], 1.0)
        with ft.adapted(ADAPTED, ("I", "II")):
            name, amp = toys.truth_model("W1")
            got = s5n.truth_weight(name, INPUTS, amp, RATIOS["W1"])
        self.assertEqual((name, amp), ("eavail_shape", 1.0))
        self.assertTrue(np.array_equal(got, want))
        self.assertFalse(np.array_equal(got, np.ones_like(got)), "the W1 weight must not be trivial")

    def test_w1_experiment_truth_is_build_full_at_that_weight(self):
        r = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], RATIOS["W1"], 1.0)
        _, want, _ = toys.build_full(INPUTS, BKG, r, np.ones(INPUTS["w_reco"].shape[0]), np.ones(BKG["bkg_w"].shape[0]),
                                     None, expectation=True)
        with ft.adapted({k: ADAPTED[k] for k in ft.ADAPTER_I}, ("I",)):
            _, got, _, _ = run("W1", "derivation")
        self.assertTrue(np.array_equal(got, want))


class AdapterII(unittest.TestCase):
    def test_mnvtune_weight_is_s5p_hypothesis_weight(self):
        want = s5p.hypothesis_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], RATIOS["A7_mnvtune"], 1.0)
        with ft.adapted(ADAPTED, ("I", "II")):
            name, amp = toys.truth_model("A7_mnvtune")
            got = s5n.truth_weight(name, INPUTS, amp, RATIOS["A7_mnvtune"])
        self.assertEqual((name, amp), ("coarse_ratio", 1.0))
        self.assertTrue(np.array_equal(got, want))
        # The committed file is MnvTune v1 over itself: rho = 1 in every cell, so the A7_mnvtune weight IS trivial,
        # and the A7_mnvtune truth equals nominal under the reweight construction (reported to the director).
        self.assertTrue(np.array_equal(got, np.ones_like(got)))

    def test_coarse_dispatch_on_a_nontrivial_synthetic_ratio(self):
        """The coarse_ratio path on a synthetic ratio with the committed file's structure and a non-trivial rho
        (labelled synthetic: no committed coarse ratio has rho != 1)."""
        syn = dict(RATIOS["A7_mnvtune"])
        syn["rho"] = list(0.6 + 0.8 * (np.arange(len(syn["rho"])) % 7) / 6.0)
        want = s5p.coarse_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], syn, 1.0)
        with ft.adapted({"A7_mnvtune": syn}, ("II",)):
            name, amp = toys.truth_model("A7_mnvtune")
            got = s5n.truth_weight(name, INPUTS, amp, syn)
        self.assertTrue(np.array_equal(got, want))
        self.assertFalse(np.array_equal(got, np.ones_like(got)))

    def test_fine_truths_map_to_fine_ratio(self):
        fine = {t: ft.load_ratio(t)[0] for t in ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")}
        with ft.adapted(fine, ("II",)) as table:
            self.assertEqual(sorted(set(table.values())), [("fine_ratio", 1.0)])


class Pins(unittest.TestCase):
    def test_find_by_sha_returns_the_pinned_file(self):
        p = ft.find_by_sha(regrade.RATIO["W2"])
        self.assertEqual(p.relative_to(ft.REPO).as_posix(), "docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json")

    def test_loads_by_pin(self):
        for t, key in (("W1", ("RATIO", "W1")), ("stage0c_gibuu", ("RATIO", "gibuu")), ("A7_mnvtune", ("HYP", "mnvtune_v1"))):
            with self.subTest(truth=t):
                _, sha = ft.load_ratio(t)
                self.assertEqual(sha, getattr(regrade, key[0])[key[1]])

    def test_refusals(self):
        with self.assertRaises(ft.Refusal):
            ft.load_ratio("closure_nuwro")
        ident = {t["name"]: t for t in regrade.TRUTHS}["W1"]["ident"]
        old = ident["eavail_ratio_sha256"]
        ident["eavail_ratio_sha256"] = "0" * 64
        try:
            with self.assertRaises(ft.Refusal):
                ft.load_ratio("W1")
        finally:
            ident["eavail_ratio_sha256"] = old
        old_s = ft.I_SCHEMA
        ft.I_SCHEMA = "s5e-shape-ratio/1"
        try:
            with self.assertRaises(ft.Refusal):
                ft.load_ratio("W1")
        finally:
            ft.I_SCHEMA = old_s

    def test_adapter_ii_disabled_refuses_its_truths(self):
        with self.assertRaises(ft.Refusal):
            with ft.adapted({"A7_mnvtune": RATIOS["A7_mnvtune"]}, ("I",)):
                pass
        with ft.adapted({"W1": RATIOS["W1"]}, ("I",)):
            self.assertNotIn("coarse_ratio", s5n.TRUTHS, "adapter (ii) must stay out when only (i) is enabled")


class Undo(unittest.TestCase):
    def test_restored_after_exit(self):
        with ft.adapted(ADAPTED, ("I", "II")):
            self.assertIsNot(toys.truth_model, NATIVE_STATE[0])
            self.assertIn("coarse_ratio", s5n.TRUTHS)
        self.assertIs(toys.truth_model, NATIVE_STATE[0])
        self.assertIs(s5n.truth_weight, NATIVE_STATE[1])
        self.assertIs(s5n.TRUTHS, NATIVE_STATE[2])

    def test_restored_after_an_exception(self):
        with self.assertRaises(RuntimeError):
            with ft.adapted(ADAPTED, ("I", "II")):
                raise RuntimeError("inside")
        self.assertEqual((toys.truth_model, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_nothing_persists_into_a_fresh_import(self):
        code = ("import sys; sys.path.insert(0, %r); import fd_1b_toys as t, s5n_pseudo as s; "
                "print(t.truth_model('W1'), 'coarse_ratio' in s.TRUTHS, getattr(s.truth_weight, '_s5p_truths', False))"
                % str(ft.ND))
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "('ratio_nd', 1.0) False False")


if __name__ == "__main__":
    unittest.main(verbosity=2)
