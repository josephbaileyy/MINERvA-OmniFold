"""Harness for the adapter package v2.1 (fdbias_core.py, adapter_i.py, adapter_ii.py). Local only: synthetic inputs on
the real 5D grid (the fine edges of the committed A7_genie_cv file, read through readset), real committed ratios loaded
by pin from the manifest. Every case has an expected value; rc 0 means every case passed. Needs a clean tree.
A test that expects a refusal turns any OTHER exception into a FAILURE (refusal_of), so a mutant is killed only by an
assertion. The guard tests run each in a fresh subprocess (GuardFresh), so a broken lock cannot poison other tests.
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
import types
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MOD_DIR = Path(os.environ.get("FDBIAS_ADAPTERS_DIR", HERE))
sys.path.insert(0, str(MOD_DIR))
import fdbias_core as core  # noqa: E402
import adapter_i  # noqa: E402
import adapter_ii  # noqa: E402

toys, s5n, s5p, readset = core.fd_1b_toys, core.s5n_pseudo, adapter_ii.s5p_truths, core.readset
import s5e_candidate  # noqa: E402  (on sys.path through the core)

s5e_candidate.install(toys.CONFIG)          # the native state fd_1b_toys.run sets up before any experiment
NATIVE_STATE = (toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS)
SAFE_ROOTS = tuple(str(Path(p).resolve()) for p in {sys.prefix, sys.base_prefix, *site.getsitepackages()})
LOADED = ("nominal", "W2", "W3", "W1", "stage0c_gibuu", "A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro",
          "A7_gibuu")
FINE = ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")
AMENDA_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
S5P = "docs/orchestration/state/s5p/ratios"
# the expected read set of open_bound(LOADED, (I, II)), written out independently of the core
WANT_READ_SET = {
    f"{AMENDA_REL}/manifest/ratio_manifest.tsv", f"{AMENDA_REL}/manifest/readset.py", f"{AMENDA_REL}/a0l/a0l.py",
    "nd-unfolding/fd_1b_toys.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/fd_f0_regrade.py",
    "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/s5p_truths.py",
    "docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json",
    "docs/orchestration/state/s5e/w3-nuwro-over-genie-pt-pz-eavail.json",
    "docs/orchestration/state/s5n/eavail-ratio-nuwro-over-genie.json",
    "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json",
    f"{S5P}/nullsJ/null-mnvtune_v1-J.json", f"{S5P}/nullsF/null-genie_cv-F.json", f"{S5P}/nullsF/null-genie_mec-F.json",
    f"{S5P}/nullsF/null-nuwro_cv-F.json", f"{S5P}/nullsF/null-gibuu_cv-F.json",
}
BOTH = (adapter_i, adapter_ii)
A0N = "A0-N"


def refusal_of(test, fn, *a, **k) -> str:
    try:
        fn(*a, **k)
    except core.Refusal as e:
        return str(e)
    except Exception as e:  # noqa: BLE001
        test.fail(f"expected a Refusal, got {type(e).__name__}: {e}")
    test.fail("expected a Refusal, got none")


def scope_refusal(test, bound, adapters, **kw) -> str:
    def enter():
        with core.adapted(bound, adapters, **kw):
            pass
    return refusal_of(test, enter)


class NoDirectReads:
    """Any read-mode open()/os.open() of a path outside the interpreter's trees raises (and is recorded) first."""

    def __enter__(self):
        self.hits, self.saved = [], (builtins.open, io.open, os.open)
        real, real_os = builtins.open, os.open
        hits = self.hits

        def outside(p):
            return not os.path.abspath(os.path.expanduser(str(p))).startswith(SAFE_ROOTS)

        def guarded(file, mode="r", *a, **k):
            if not isinstance(file, int) and not any(m in str(mode) for m in "wax") and outside(file):
                hits.append(str(file))
                raise PermissionError(f"direct read of {file}")
            return real(file, mode, *a, **k)

        def guarded_os(path, flags, *a, **k):
            if not (flags & (os.O_WRONLY | os.O_RDWR)) and outside(path):
                hits.append(str(path))
                raise PermissionError(f"direct read of {path}")
            return real_os(path, flags, *a, **k)

        builtins.open = io.open = guarded
        os.open = guarded_os
        return self

    def __exit__(self, *exc):
        builtins.open, io.open, os.open = self.saved
        return False


def _load():
    g = NoDirectReads()
    with g:
        try:
            return core.open_bound(LOADED, BOTH), g.hits, None
        except Exception as e:  # noqa: BLE001  (re-raised inside each test that needs the ratios; hits kept)
            return None, g.hits, e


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


class Reads(unittest.TestCase):
    def test_no_direct_reads(self):
        self.assertEqual(_HITS, [], f"direct reads during open_bound: {_HITS}")
        self.assertIsNone(_ERR, f"open_bound failed: {_ERR!r}")

    def test_open_bound_read_set_is_exact(self):
        self.assertIsNone(_ERR, f"open_bound failed: {_ERR!r}")
        self.assertEqual(sorted(_BOUND.read_set), sorted(WANT_READ_SET))
        self.assertEqual(len(_BOUND.read_set), len(set(_BOUND.read_set)))


class Identity(unittest.TestCase):
    """With both adapters installed, the native truths give exactly fd_1b_toys's unpatched outputs."""

    def test_native_truths_unchanged(self):
        b = bound("nominal", "W2", "W3", "W1", "A7_mnvtune")
        for truth in ("nominal", "W2", "W3"):
            for mode in ("toy", "derivation"):
                with self.subTest(truth=truth, mode=mode):
                    base = raw_experiment(truth, mode)
                    with core.adapted(b, BOTH) as s:
                        got = s.experiment(mode, None, SEED, INPUTS, BKG, truth, None, None, None)
                    same(base, got, self, f"{truth}/{mode}")

    def test_native_truth_model_answer_unchanged(self):
        with core.adapted(bound("nominal", "W2", "W3", "W1", "A7_mnvtune"), BOTH):
            self.assertEqual([toys.truth_model(t) for t in core.NATIVE],
                             [("nominal", 0.0), ("ratio_nd", 1.0), ("ratio_nd", 1.0)])


class AdapterI(unittest.TestCase):
    def test_eavail_truths_weight_is_s5n_eavail_weight(self):
        for t in adapter_i.TRUTHS:
            with self.subTest(truth=t):
                b = bound(t)
                want = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], b[t].data, 1.0)
                with core.adapted(b, (adapter_i,)) as s:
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
            self.assertIn("coarse_ratio", s5n.TRUTHS, "adapter (ii) did not install s5p's dispatch")
            got = s.truth_weight("A7_mnvtune", INPUTS)
        self.assertTrue(np.array_equal(got, want))
        self.assertTrue(np.array_equal(got, np.ones_like(got)))  # rho = 1 in all 243 cells (finding A)

    def test_synthetic_coarse_ratio(self):
        syn = bound("A7_mnvtune")["A7_mnvtune"].data
        syn["rho"] = list(0.6 + 0.8 * (np.arange(len(syn["rho"])) % 7) / 6.0)
        want = s5p.coarse_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], syn, 1.0)
        with core.adapted({"A7_mnvtune": core.synthetic("A7_mnvtune", syn)}, (adapter_ii,), allow_synthetic=True) as s:
            self.assertEqual(toys.truth_model("A7_mnvtune"), ("coarse_ratio", 1.0))
            got = s.truth_weight("A7_mnvtune", INPUTS)
        self.assertTrue(np.array_equal(got, want))
        self.assertFalse(np.array_equal(got, np.ones_like(got)))

    def test_synthetic_fine_npz(self):
        """fine_ratio on a synthetic rho npz: dispatch, per-row weights against an independent cell lookup, and the npz
        digest refusal. Labelled synthetic: the real rho files are on pscratch (A0-N)."""
        real = bound("A7_genie_cv")["A7_genie_cv"].data
        fe = [np.asarray(e, float) for e in real["fine_edges"]]
        shape = [len(e) - 1 for e in fe]
        rho = 0.5 + (np.arange(int(np.prod(shape))) % 11) / 10.0
        with tempfile.TemporaryDirectory() as td:
            npz = Path(td) / "rho-synthetic.npz"
            np.savez(npz, rho=rho)
            syn = dict(real, rho_npz={"path": str(npz), "sha256": hashlib.sha256(npz.read_bytes()).hexdigest()})
            with core.adapted({"A7_genie_cv": core.synthetic("A7_genie_cv", syn)}, (adapter_ii,), allow_synthetic=True) as s:
                self.assertEqual(toys.truth_model("A7_genie_cv"), ("fine_ratio", 1.0))
                got = s.truth_weight("A7_genie_cv", INPUTS)
            gen = INPUTS["MCgen"]
            idx = [np.searchsorted(e, gen[:, k], side="right") - 1 for k, e in enumerate(fe)]
            self.assertTrue(np.allclose(got, rho[np.ravel_multi_index(idx, shape)], rtol=0, atol=1e-12))
            self.assertGreater(len(np.unique(got)), 5)
            bad = dict(syn, rho_npz={"path": str(npz), "sha256": "0" * 64})
            with core.adapted({"A7_genie_cv": core.synthetic("A7_genie_cv", bad)}, (adapter_ii,), allow_synthetic=True) as s:
                with self.assertRaisesRegex(ValueError, "digest differs"):
                    s.truth_weight("A7_genie_cv", INPUTS)

    def test_fine_truths_map_to_fine_ratio(self):
        with core.adapted(bound(*FINE), (adapter_ii,), external_npz=A0N):
            for t in FINE:
                with self.subTest(truth=t):
                    self.assertEqual(toys.truth_model(t), ("fine_ratio", 1.0))

    def test_real_fine_ratio_needs_external_npz(self):
        msg = scope_refusal(self, bound("A7_genie_cv"), (adapter_ii,))
        self.assertRegex(msg, "^A7_genie_cv: a real fine ratio reads a pscratch npz outside readset")


class Binding(unittest.TestCase):
    def test_wrong_payload_refused(self):
        b = bound("W1", "stage0c_gibuu")
        with core.adapted(b, (adapter_i,)):
            g = b["stage0c_gibuu"].data
            self.assertRegex(refusal_of(self, toys.experiment, "derivation", None, SEED, INPUTS, BKG, "W1", g, None, None, None),
                             "^W1: the ratio passed is not its bound ratio")

    def test_half_truth_wrapper_refuses_wrong_payload(self):
        b = bound("W1", "stage0c_gibuu")
        with core.adapted(b, (adapter_i,)):
            self.assertRegex(refusal_of(self, toys.half_truth, SEED, INPUTS, "W1", b["stage0c_gibuu"].data),
                             "^W1: the ratio passed is not its bound ratio")

    def test_nominal_with_ratio_refused(self):
        b = bound("nominal", "W1")
        with core.adapted(b, (adapter_i,)):
            self.assertRegex(refusal_of(self, toys.experiment, "derivation", None, SEED, INPUTS, BKG, "nominal",
                                        b["W1"].data, None, None, None), "^nominal takes no ratio")

    def test_unbound_nominal_refused(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            self.assertRegex(refusal_of(self, s.experiment, "derivation", None, SEED, INPUTS, BKG, "nominal", None, None, None),
                             "^nominal is not bound in this scope")

    def test_unbound_truth_refused(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            self.assertRegex(refusal_of(self, s.experiment, "derivation", None, SEED, INPUTS, BKG, "W2", None, None, None),
                             "^W2 is not bound in this scope")

    def test_forged_ratio_with_recomputed_canon_refused(self):
        b = bound("W1", "stage0c_gibuu")
        forged = core.Ratio("W1", core.canon_bytes(b["stage0c_gibuu"].data), b["W1"].sha256, b["W1"].path)
        self.assertRegex(scope_refusal(self, {"W1": forged}, (adapter_i,)), "^W1: a Ratio not sealed by open_bound")

    def test_ratio_for_another_truth_refused(self):
        self.assertRegex(scope_refusal(self, {"W1": bound("stage0c_gibuu")["stage0c_gibuu"]}, (adapter_i,)),
                         "^W1: not a Ratio bound to W1")

    def test_synthetic_refused_outside_harness(self):
        syn = core.synthetic("W1", bound("W1")["W1"].data)
        self.assertRegex(scope_refusal(self, {"W1": syn}, (adapter_i,)), "^W1: a synthetic ratio outside the harness")

    def test_post_entry_mapping_change_has_no_effect(self):
        b = bound("W1", "stage0c_gibuu")
        w1, g = b["W1"].data, b["stage0c_gibuu"].data
        mapping = {"W1": b["W1"]}
        with core.adapted(mapping, (adapter_i,)):
            mapping["W1"] = b["stage0c_gibuu"]       # replaced after entry
            self.assertRegex(refusal_of(self, toys.experiment, "derivation", None, SEED, INPUTS, BKG, "W1", g, None, None, None),
                             "^W1: the ratio passed is not its bound ratio")
            toys.experiment("derivation", None, SEED, INPUTS, BKG, "W1", w1, None, None, None)

    def test_payload_edits_do_not_reach_the_driver(self):
        b = bound("W1")
        want = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], b["W1"].data, 1.0)
        with core.adapted(b, (adapter_i,)) as s:
            r = s.ratio("W1")
            for k in list(r):
                if k != "schema":
                    r[k] = None                        # the caller's copy is vandalised
            try:
                got = s.truth_weight("W1", INPUTS)
            except Exception as e:  # noqa: BLE001
                self.fail(f"the caller's edit reached the driver's payload: {type(e).__name__}: {e}")
        self.assertTrue(np.array_equal(got, want))

    def test_truth_weight_rechecks_the_snapshot(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            want_canon, blob = s._snap.store["W1"]
            s._snap.store["W1"] = (want_canon, b'{"schema": "s5n-eavail-ratio/1", "tampered": 1}')
            self.assertRegex(refusal_of(self, s.truth_weight, "W1", INPUTS),
                             "^W1: the snapshot's payload no longer matches its canonical sha256")


class Separate(unittest.TestCase):
    def test_adapter_i_never_imports_or_installs_s5p(self):
        """fd_1b_toys itself loads s5p_truths at import (fd_1b_toys.py:69 -> s5p_nullexp.py:61). What adapter (i) must
        not do is import it itself, import adapter_ii, or install it."""
        import ast
        tree = ast.parse((MOD_DIR / "adapter_i.py").read_text())
        names = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertFalse(names & {"s5p_truths", "adapter_ii", "s5p_nullexp", "s5p_universe"}, names)
        code = (f"import sys; sys.path.insert(0, {str(core.ND)!r}); import fd_1b_toys; a = 's5p_truths' in sys.modules; "
                f"sys.path.insert(0, {str(MOD_DIR)!r}); import adapter_i, s5n_pseudo as s; "
                "print(a, 'adapter_ii' in sys.modules, getattr(s.truth_weight, '_s5p_truths', False), 'coarse_ratio' in s.TRUTHS)")
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True,
                             env={**os.environ}).stdout.strip()
        self.assertEqual(out, "True False False False")

    def test_distinct_files_and_shas(self):
        sha = {n: hashlib.sha256((MOD_DIR / n).read_bytes()).hexdigest() for n in ("adapter_i.py", "adapter_ii.py")}
        self.assertNotEqual(sha["adapter_i.py"], sha["adapter_ii.py"])
        self.assertNotIn("import s5p_truths", (MOD_DIR / "fdbias_core.py").read_text().split("def check_modules")[0])

    def test_ii_truth_refused_without_ii(self):
        self.assertRegex(scope_refusal(self, bound("A7_mnvtune"), (adapter_i,)), "^A7_mnvtune needs an adapter that is not enabled")
        self.assertRegex(refusal_of(self, core.open_bound, ["A7_mnvtune"], (adapter_i,)),
                         "^A7_mnvtune: no enabled adapter or native route")

    def test_i_only_scope_installs_nothing_of_ii(self):
        with core.adapted(bound("W1"), (adapter_i,)):
            self.assertNotIn("coarse_ratio", s5n.TRUTHS)
            self.assertIs(s5n.truth_weight, NATIVE_STATE[3])

    def test_unknown_adapter_refused(self):
        # identical to adapter I in every field but NAME, so only the name check can refuse it
        fake = types.SimpleNamespace(NAME="III", TRUTHS=adapter_i.TRUTHS, SCHEMAS=adapter_i.SCHEMAS, CODE_PINS={},
                                     model_for=adapter_i.model_for, install=adapter_i.install)
        self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (fake,)), "^adapter 'III' does not match")

    def test_widened_adapter_pins_refused(self):
        fake = types.SimpleNamespace(NAME="I", TRUTHS=adapter_i.TRUTHS, SCHEMAS=adapter_i.SCHEMAS,
                                     CODE_PINS={"AGENTS.md": "0" * 64}, model_for=adapter_i.model_for, install=adapter_i.install)
        self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (fake,)), "^adapter 'I' does not match")


class Pins(unittest.TestCase):
    def test_bytes_not_matching_pin_refused(self):
        rel = "docs/orchestration/state/s5n/eavail-ratio-nuwro-over-genie.json"
        real = readset.ReadSet.read

        def altered(self_, r):
            data = real(self_, r)
            return data + b" " if r == rel else data

        readset.ReadSet.read = altered
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), f"^{rel}: sha256 .* is not the pin")
        finally:
            readset.ReadSet.read = real

    def test_tampered_pin_refused(self):
        real = core._regrade_values

        def tampered(src):
            r = real(src)
            truths = tuple(dict(t, ident=dict(t["ident"], eavail_ratio_sha256="0" * 64)) if t["name"] == "W1" else t
                           for t in r.TRUTHS)
            return type(r)(truths, r.RATIO, r.HYP)

        core._regrade_values = tampered
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)),
                             "^W1: the manifest's sha256 .* is not fd_f0_regrade's pin 0{64}$")
        finally:
            core._regrade_values = real

    def test_wrong_schema_refused(self):
        old = core.KNOWN_ADAPTERS["I"]["schemas"]
        core.KNOWN_ADAPTERS["I"]["schemas"] = ("s5e-shape-ratio/1",)
        old_a = adapter_i.SCHEMAS
        adapter_i.SCHEMAS = ("s5e-shape-ratio/1",)
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), "^W1: schema s5n-eavail-ratio/1 is not")
        finally:
            core.KNOWN_ADAPTERS["I"]["schemas"], adapter_i.SCHEMAS = old, old_a

    def test_closure_refused(self):
        self.assertRegex(refusal_of(self, core.open_bound, ["closure_nuwro"], BOTH), "closure_nuwro")

    def test_code_pin_mismatch_refused(self):
        old = dict(core.CODE_PINS)
        core.CODE_PINS["nd-unfolding/s5e_deform.py"] = "0" * 64
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)),
                             "^nd-unfolding/s5e_deform.py: sha256 .* is not the pin")
        finally:
            core.CODE_PINS.clear(); core.CODE_PINS.update(old)

    def test_module_from_wrong_path_refused(self):
        old = toys.__file__
        toys.__file__ = "/nonexistent/fd_1b_toys.py"
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)),
                             "^fd_1b_toys was imported from /nonexistent/fd_1b_toys.py, not its pinned path")
        finally:
            toys.__file__ = old


class Undo(unittest.TestCase):
    def _all_restored(self):
        for i, (got, want) in enumerate(zip((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS),
                                            NATIVE_STATE)):
            with self.subTest(attribute=core.PATCHES[i]):
                self.assertIs(got, want, f"{core.PATCHES[i]} was not restored")

    def test_restored_after_exit(self):
        with core.adapted(bound("W1", "A7_mnvtune"), BOTH):
            self.assertIsNot(toys.truth_model, NATIVE_STATE[0])
            self.assertIn("coarse_ratio", s5n.TRUTHS)
        self._all_restored()

    def test_restored_after_an_exception(self):
        try:
            with core.adapted(bound("W1", "A7_mnvtune"), BOTH):
                raise RuntimeError("inside")
        except RuntimeError:
            pass
        self._all_restored()

    def test_exit_clean_check(self):
        real = readset.clean
        calls = []

        def clean(repo):
            calls.append(1)
            return len(calls) == 1       # clean at entry, dirty at exit
        b = bound("W1")
        readset.clean = clean
        try:
            self.assertRegex(scope_refusal(self, b, (adapter_i,)), r"^C-CLEAN: the tree changed during the scope \(scope exit\)$")
        finally:
            readset.clean = real
        self._all_restored()

    def test_nothing_persists_into_a_fresh_import(self):
        code = ("import sys; sys.path.insert(0, %r); import fd_1b_toys as t, s5n_pseudo as s; "
                "print(t.truth_model('W1'), 'coarse_ratio' in s.TRUTHS, getattr(s.truth_weight, '_s5p_truths', False))"
                % str(core.ND))
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "('ratio_nd', 1.0) False False")


class GuardInner(unittest.TestCase):
    """Run only inside GuardFresh's subprocess (FDBIAS_GUARD_INNER=1), one test per process."""

    def setUp(self):
        if not os.environ.get("FDBIAS_GUARD_INNER"):
            self.skipTest("runs only in GuardFresh's subprocess")

    def test_nesting(self):
        with core.adapted(bound("W1"), (adapter_i,)):
            inner = toys.truth_model
            self.assertRegex(scope_refusal(self, bound("A7_mnvtune"), (adapter_ii,)), "a scope is already open")
            self.assertIs(toys.truth_model, inner)
            self.assertNotIn("coarse_ratio", s5n.TRUTHS)
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_other_thread(self):
        got = []
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            def worker():
                for call in (lambda: s.truth_weight("W1", INPUTS), lambda: toys.truth_model("W1")):
                    try:
                        call(); got.append("ran")
                    except core.Refusal as e:
                        got.append(str(e))
            th = threading.Thread(target=worker); th.start(); th.join()
        self.assertEqual(len(got), 2)
        for g in got:
            self.assertRegex(g, "thread other than the one that opened the scope")

    def test_lock_released(self):
        try:
            with core.adapted(bound("W1"), (adapter_i,)):
                raise RuntimeError("inside")
        except RuntimeError:
            pass
        try:
            with core.adapted(bound("W1"), (adapter_i,)):
                pass
        except core.Refusal as e:
            self.fail(f"the lock was not released: {e}")

    def test_stale_session(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            w = toys.experiment
        self.assertRegex(refusal_of(self, s.truth_weight, "W1", INPUTS), "this scope has ended")
        self.assertRegex(refusal_of(self, w, "derivation", None, SEED, INPUTS, BKG, "W1", bound("W1")["W1"].data, None, None, None),
                         "this scope has ended")


class GuardFresh(unittest.TestCase):
    """Each guard test in its own process, so a broken lock cannot poison anything else."""

    def _inner(self, name):
        r = subprocess.run([sys.executable, "-I", __file__, f"GuardInner.{name}"], capture_output=True, text=True,
                           env={**os.environ, "FDBIAS_GUARD_INNER": "1"})
        self.assertTrue(r.returncode == 0 and "\nOK" in r.stderr, f"GuardInner.{name} failed:\n{r.stderr[-1500:]}")

    def test_nesting_refused(self):
        self._inner("test_nesting")

    def test_other_thread_refused(self):
        self._inner("test_other_thread")

    def test_lock_released_after_exit_and_error(self):
        self._inner("test_lock_released")

    def test_stale_session_refused(self):
        self._inner("test_stale_session")


if __name__ == "__main__":
    unittest.main(verbosity=2)
