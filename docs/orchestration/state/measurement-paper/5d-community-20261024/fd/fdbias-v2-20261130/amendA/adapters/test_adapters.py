"""Harness for the adapter package v2 (fdbias_core.py, adapter_i.py, adapter_ii.py). Local only: synthetic inputs on the
real 5D grid (the fine edges of the committed A7_genie_cv file, read through readset), real committed ratios loaded by
pin from the manifest. Every case has an expected value; rc 0 means every case passed. Needs a clean tree.
Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -I test_adapters.py
Set FDBIAS_ADAPTERS_DIR to test copies of the three modules (the mutant runner)."""
import builtins
import hashlib
import io
import os
import site
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MOD_DIR = Path(os.environ.get("FDBIAS_ADAPTERS_DIR", HERE))
sys.path.insert(0, str(MOD_DIR))
import fdbias_core as core  # noqa: E402
import adapter_i  # noqa: E402
import adapter_ii  # noqa: E402

toys, s5n, s5p, regrade, readset = core.fd_1b_toys, core.s5n_pseudo, adapter_ii.s5p_truths, core.fd_f0_regrade, core.readset
import s5e_candidate  # noqa: E402  (on sys.path through the core)

s5e_candidate.install(toys.CONFIG)          # the native state fd_1b_toys.run sets up before any experiment
NATIVE_STATE = (toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS)
SAFE_ROOTS = tuple(str(Path(p).resolve()) for p in {sys.prefix, sys.base_prefix, *site.getsitepackages()})
LOADED = ("nominal", "W2", "W3", "W1", "stage0c_gibuu", "A7_mnvtune", "A7_genie_cv")


class NoDirectReads:
    """Any read-mode open() of a path outside the interpreter's trees raises (and is recorded) before it touches disk."""

    def __init__(self, allow=()):
        self.allow = tuple(str(a) for a in allow)

    def __enter__(self):
        self.hits, self.saved = [], (builtins.open, io.open)
        real = builtins.open

        def guarded(file, mode="r", *a, **k):
            if isinstance(file, int):
                return real(file, mode, *a, **k)
            p = os.path.abspath(os.path.expanduser(str(file)))
            if not any(m in str(mode) for m in "wax") and not p.startswith(SAFE_ROOTS + self.allow):
                self.hits.append(p)
                raise PermissionError(f"direct read of {p}")
            return real(file, mode, *a, **k)

        builtins.open = io.open = guarded
        return self

    def __exit__(self, *exc):
        builtins.open, io.open = self.saved
        return False


def _load():
    try:
        with NoDirectReads() as g:
            b = core.open_bound(LOADED, (adapter_i, adapter_ii))
        return b, g.hits, None
    except Exception as e:  # noqa: BLE001  (re-raised inside each test that needs the ratios)
        return None, [], e


_BOUND, _HITS, _ERR = _load()


def bound(*truths):
    if _ERR is not None:
        raise _ERR
    return {t: _BOUND[t] for t in truths}


def synthetic_inputs(edges, seed=7, n=6000, nb=800):
    rng = np.random.default_rng(seed)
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


INPUTS = BKG = None
if _ERR is None:
    INPUTS, BKG = synthetic_inputs([np.asarray(e, float) for e in _BOUND["A7_genie_cv"].data["fine_edges"]])
SEED = 4_800_000 + 1_000


def same(a, b, tc, where):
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


def raw_experiment(truth, mode):
    r = None if truth == "nominal" else _BOUND[truth].data
    return toys.experiment(mode, None, SEED, INPUTS, BKG, truth, r, None, None, None)


BOTH = (adapter_i, adapter_ii)


class Reads(unittest.TestCase):
    def test_no_direct_reads(self):
        self.assertIsNone(_ERR)
        self.assertEqual(_HITS, [])

    def test_open_bound_read_set_is_exact(self):
        b = bound(*LOADED)  # noqa: F841  (raises the load error, if any)
        want = {readset.MANIFEST_REL, *core.CODE_PINS, *adapter_ii.CODE_PINS,
                *(_BOUND[t].path for t in LOADED if t != "nominal")}
        self.assertEqual(sorted(_BOUND.read_set), sorted(want))
        self.assertEqual(len(_BOUND.read_set), len(set(_BOUND.read_set)))
        for rel in _BOUND.read_set:
            self.assertIsNone(readset.denied(rel), rel)


class Identity(unittest.TestCase):
    """With both adapters installed, the native truths give exactly fd_1b_toys's unpatched outputs."""

    def test_native_truths_unchanged(self):
        b = bound(*LOADED)
        for truth in ("nominal", "W2", "W3"):
            for mode in ("toy", "derivation"):
                with self.subTest(truth=truth, mode=mode):
                    base = raw_experiment(truth, mode)
                    with core.adapted(b, BOTH) as s:
                        got = s.experiment(mode, None, SEED, INPUTS, BKG, truth, None, None, None)
                    same(base, got, self, f"{truth}/{mode}")

    def test_native_truth_model_answer_unchanged(self):
        with core.adapted(bound(*LOADED), BOTH):
            self.assertEqual([toys.truth_model(t) for t in core.NATIVE],
                             [("nominal", 0.0), ("ratio_nd", 1.0), ("ratio_nd", 1.0)])


class AdapterI(unittest.TestCase):
    def test_eavail_truths_weight_is_s5n_eavail_weight(self):
        for t in adapter_i.TRUTHS:
            with self.subTest(truth=t):
                r = _BOUND[t].data if _ERR is None else bound(t)
                want = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], r, 1.0)
                with core.adapted(bound(t), (adapter_i,)) as s:
                    self.assertEqual(toys.truth_model(t), ("eavail_shape", 1.0))
                    got = s.truth_weight(t, INPUTS)
                self.assertTrue(np.array_equal(got, want))
                self.assertFalse(np.array_equal(got, np.ones_like(got)), f"the {t} weight must not be trivial")

    def test_w1_experiment_truth_is_build_full_at_that_weight(self):
        b = bound("W1")
        r = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], b["W1"].data, 1.0)
        _, want, _ = toys.build_full(INPUTS, BKG, r, np.ones(INPUTS["w_reco"].shape[0]), np.ones(BKG["bkg_w"].shape[0]),
                                     None, expectation=True)
        with core.adapted(b, (adapter_i,)) as s:
            _, got, _, _ = s.experiment("derivation", None, SEED, INPUTS, BKG, "W1", None, None, None)
        self.assertTrue(np.array_equal(got, want))


class AdapterII(unittest.TestCase):
    def test_mnvtune_weight_is_s5p_hypothesis_weight(self):
        b = bound("A7_mnvtune")
        want = s5p.hypothesis_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], b["A7_mnvtune"].data, 1.0)
        with core.adapted(b, (adapter_ii,)) as s:
            self.assertEqual(toys.truth_model("A7_mnvtune"), ("coarse_ratio", 1.0))
            got = s.truth_weight("A7_mnvtune", INPUTS)
        self.assertTrue(np.array_equal(got, want))
        # rho = 1 in every cell (MnvTune v1 over itself): the A7_mnvtune truth equals nominal (finding A, kept as bound)
        self.assertTrue(np.array_equal(got, np.ones_like(got)))

    def test_synthetic_coarse_ratio(self):
        syn = dict(bound("A7_mnvtune")["A7_mnvtune"].data)
        syn["rho"] = list(0.6 + 0.8 * (np.arange(len(syn["rho"])) % 7) / 6.0)
        want = s5p.coarse_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], syn, 1.0)
        with core.adapted({"A7_mnvtune": core.synthetic("A7_mnvtune", syn)}, (adapter_ii,), allow_synthetic=True) as s:
            got = s.truth_weight("A7_mnvtune", INPUTS)
        self.assertTrue(np.array_equal(got, want))
        self.assertFalse(np.array_equal(got, np.ones_like(got)))

    def test_synthetic_fine_npz(self):
        """The fine_ratio path on a synthetic rho npz: dispatch, per-row weights against an independent cell lookup,
        and the npz digest refusal. Labelled synthetic: the real rho files are on pscratch (A0-N)."""
        real = bound("A7_genie_cv")["A7_genie_cv"].data
        fe = [np.asarray(e, float) for e in real["fine_edges"]]
        shape = [len(e) - 1 for e in fe]
        rho = 0.5 + (np.arange(int(np.prod(shape))) % 11) / 10.0
        with tempfile.TemporaryDirectory() as td:
            npz = Path(td) / "rho-synthetic.npz"
            np.savez(npz, rho=rho)
            syn = dict(real)
            syn["rho_npz"] = {"path": str(npz), "sha256": hashlib.sha256(npz.read_bytes()).hexdigest()}
            with core.adapted({"A7_genie_cv": core.synthetic("A7_genie_cv", syn)}, (adapter_ii,), allow_synthetic=True) as s:
                self.assertEqual(toys.truth_model("A7_genie_cv"), ("fine_ratio", 1.0))
                got = s.truth_weight("A7_genie_cv", INPUTS)
            gen = INPUTS["MCgen"]
            idx = [np.searchsorted(e, gen[:, k], side="right") - 1 for k, e in enumerate(fe)]
            want = rho[np.ravel_multi_index(idx, shape)]
            self.assertTrue(np.allclose(got, want, rtol=0, atol=1e-12))
            self.assertGreater(len(np.unique(got)), 5)
            bad = dict(syn, rho_npz={"path": str(npz), "sha256": "0" * 64})
            with core.adapted({"A7_genie_cv": core.synthetic("A7_genie_cv", bad)}, (adapter_ii,), allow_synthetic=True) as s:
                with self.assertRaisesRegex(ValueError, "digest differs"):
                    s.truth_weight("A7_genie_cv", INPUTS)

    def test_fine_truths_map_to_fine_ratio(self):
        with core.adapted(bound("A7_genie_cv"), (adapter_ii,)):
            self.assertEqual(toys.truth_model("A7_genie_cv"), ("fine_ratio", 1.0))


class Binding(unittest.TestCase):
    def test_wrong_payload_refused(self):
        b = bound("W1", "stage0c_gibuu")
        with core.adapted(b, (adapter_i,)):
            with self.assertRaisesRegex(core.Refusal, "^W1: the ratio passed is not its bound ratio"):
                toys.experiment("derivation", None, SEED, INPUTS, BKG, "W1", b["stage0c_gibuu"].data, None, None, None)
            with self.assertRaisesRegex(core.Refusal, "^W1: the ratio passed is not its bound ratio"):
                toys.half_truth(SEED, INPUTS, "W1", b["stage0c_gibuu"].data)

    def test_nominal_with_ratio_refused(self):
        b = bound("nominal", "W1")
        with core.adapted(b, (adapter_i,)):
            with self.assertRaisesRegex(core.Refusal, "^nominal takes no ratio"):
                toys.experiment("derivation", None, SEED, INPUTS, BKG, "nominal", b["W1"].data, None, None, None)

    def test_unbound_truth_refused(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            with self.assertRaisesRegex(core.Refusal, "^W2 is not bound in this scope"):
                s.experiment("derivation", None, SEED, INPUTS, BKG, "W2", None, None, None)

    def test_tampered_content_refused(self):
        r = bound("W1")["W1"]
        forged = core.Ratio("W1", dict(r.data, label="forged"), r.sha256, r.path, r.canon)
        with self.assertRaisesRegex(core.Refusal, "^W1: the bound ratio's content changed after loading"):
            with core.adapted({"W1": forged}, (adapter_i,)):
                pass

    def test_ratio_for_another_truth_refused(self):
        b = bound("stage0c_gibuu")
        with self.assertRaisesRegex(core.Refusal, "^W1: not a Ratio bound to W1"):
            with core.adapted({"W1": b["stage0c_gibuu"]}, (adapter_i,)):
                pass

    def test_synthetic_refused_outside_harness(self):
        syn = core.synthetic("W1", dict(bound("W1")["W1"].data))
        with self.assertRaisesRegex(core.Refusal, "^W1: a synthetic ratio outside the harness"):
            with core.adapted({"W1": syn}, (adapter_i,)):
                pass


class Separate(unittest.TestCase):
    def test_adapter_i_never_imports_or_installs_s5p(self):
        """fd_1b_toys itself loads s5p_truths at import (fd_1b_toys.py:69 imports s5p_nullexp, whose line 61 imports
        s5p_truths), so s5p_truths is in sys.modules for any driver. What adapter (i) must not do is import it itself,
        import adapter_ii, or install it: s5n_pseudo.truth_weight stays unwrapped and TRUTHS lacks coarse_ratio."""
        import ast
        names = {a.name for n in ast.walk(ast.parse((MOD_DIR / "adapter_i.py").read_text()))
                 if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        names |= {n.module for n in ast.walk(ast.parse((MOD_DIR / "adapter_i.py").read_text()))
                  if isinstance(n, ast.ImportFrom) and n.module}
        self.assertFalse(names & {"s5p_truths", "adapter_ii", "s5p_nullexp", "s5p_universe"}, names)
        code = (f"import sys; sys.path.insert(0, {str(core.ND)!r}); import fd_1b_toys; a = 's5p_truths' in sys.modules; "
                f"sys.path.insert(0, {str(MOD_DIR)!r}); import adapter_i, s5n_pseudo as s; "
                "print(a, 'adapter_ii' in sys.modules, getattr(s.truth_weight, '_s5p_truths', False), 'coarse_ratio' in s.TRUTHS)")
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "True False False False")

    def test_distinct_files_and_shas(self):
        sha = {n: hashlib.sha256((MOD_DIR / n).read_bytes()).hexdigest() for n in ("adapter_i.py", "adapter_ii.py")}
        self.assertNotEqual(sha["adapter_i.py"], sha["adapter_ii.py"])
        self.assertNotIn("s5p_truths", (MOD_DIR / "adapter_i.py").read_text().replace("does not import s5p_truths", ""))
        self.assertNotIn("import s5p_truths", (MOD_DIR / "fdbias_core.py").read_text())

    def test_ii_truth_refused_without_ii(self):
        with self.assertRaisesRegex(core.Refusal, "^A7_mnvtune needs an adapter that is not enabled"):
            with core.adapted(bound("A7_mnvtune"), (adapter_i,)):
                pass
        with self.assertRaisesRegex(core.Refusal, "^A7_mnvtune: no enabled adapter or native route"):
            core.open_bound(["A7_mnvtune"], (adapter_i,))

    def test_i_only_scope_installs_nothing_of_ii(self):
        with core.adapted(bound("W1"), (adapter_i,)):
            self.assertNotIn("coarse_ratio", s5n.TRUTHS)
            self.assertIs(s5n.truth_weight, NATIVE_STATE[3])


class Guard(unittest.TestCase):
    def test_nesting_refused(self):
        with core.adapted(bound("W1"), (adapter_i,)):
            inner_model = toys.truth_model
            with self.assertRaisesRegex(core.Refusal, "a scope is already open"):
                with core.adapted(bound("A7_mnvtune"), (adapter_ii,)):
                    pass
            self.assertIs(toys.truth_model, inner_model)
            self.assertNotIn("coarse_ratio", s5n.TRUTHS)
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_other_thread_refused(self):
        got = []
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            def worker():
                try:
                    s.truth_weight("W1", INPUTS)
                    got.append("ran")
                except core.Refusal as e:
                    got.append(str(e))
            th = threading.Thread(target=worker)
            th.start(); th.join()
        self.assertEqual(len(got), 1)
        self.assertRegex(got[0], "thread other than the one that opened the scope")

    def test_lock_released_after_exit_and_error(self):
        with self.assertRaises(RuntimeError):
            with core.adapted(bound("W1"), (adapter_i,)):
                raise RuntimeError("inside")
        with core.adapted(bound("W1"), (adapter_i,)):
            pass


class Pins(unittest.TestCase):
    def test_bytes_not_matching_pin_refused(self):
        rel = _BOUND["W1"].path if _ERR is None else bound("W1")
        real = readset.ReadSet.read

        def altered(self, r):
            data = real(self, r)
            return data + b" " if r == rel else data

        readset.ReadSet.read = altered
        try:
            with self.assertRaisesRegex(core.Refusal, "is not the pin"):
                core.open_bound(["W1"], (adapter_i,))
        finally:
            readset.ReadSet.read = real

    def test_tampered_pin_refused(self):
        ident = {t["name"]: t for t in regrade.TRUTHS}["W1"]["ident"]
        old = ident["eavail_ratio_sha256"]
        ident["eavail_ratio_sha256"] = "0" * 64
        try:
            with self.assertRaisesRegex(core.Refusal, "^W1: the manifest's sha256 .* is not fd_f0_regrade's pin"):
                core.open_bound(["W1"], (adapter_i,))
        finally:
            ident["eavail_ratio_sha256"] = old

    def test_wrong_schema_refused(self):
        old = adapter_i.SCHEMAS
        adapter_i.SCHEMAS = ("s5e-shape-ratio/1",)
        try:
            with self.assertRaisesRegex(core.Refusal, "^W1: schema s5n-eavail-ratio/1 is not"):
                core.open_bound(["W1"], (adapter_i,))
        finally:
            adapter_i.SCHEMAS = old

    def test_closure_refused(self):
        with self.assertRaisesRegex(core.Refusal, "closure_nuwro"):
            core.open_bound(["closure_nuwro"], BOTH)

    def test_code_pin_mismatch_refused(self):
        old = dict(core.CODE_PINS)
        core.CODE_PINS["nd-unfolding/s5e_deform.py"] = "0" * 64
        try:
            with self.assertRaisesRegex(core.Refusal, "^nd-unfolding/s5e_deform.py: sha256 .* is not the pin"):
                core.open_bound(["W1"], (adapter_i,))
        finally:
            core.CODE_PINS.clear(); core.CODE_PINS.update(old)


class Undo(unittest.TestCase):
    def test_restored_after_exit(self):
        with core.adapted(bound(*LOADED), BOTH):
            self.assertIsNot(toys.truth_model, NATIVE_STATE[0])
            self.assertIsNot(toys.experiment, NATIVE_STATE[1])
            self.assertIn("coarse_ratio", s5n.TRUTHS)
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_restored_after_an_exception(self):
        with self.assertRaises(RuntimeError):
            with core.adapted(bound(*LOADED), BOTH):
                raise RuntimeError("inside")
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_nothing_persists_into_a_fresh_import(self):
        code = ("import sys; sys.path.insert(0, %r); import fd_1b_toys as t, s5n_pseudo as s; "
                "print(t.truth_model('W1'), 'coarse_ratio' in s.TRUTHS, getattr(s.truth_weight, '_s5p_truths', False))"
                % str(core.ND))
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "('ratio_nd', 1.0) False False")


if __name__ == "__main__":
    unittest.main(verbosity=2)
