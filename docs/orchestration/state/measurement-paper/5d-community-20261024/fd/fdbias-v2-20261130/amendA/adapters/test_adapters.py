"""Harness for the adapter package v2.2 (fdbias_core.py, adapter_i.py, adapter_ii.py). Local only: synthetic inputs on
the real 5D grid (the fine edges of the committed A7_genie_cv file, read through readset), real committed ratios loaded
by pin from the manifest. Every case has an expected value; rc 0 means every case passed. Needs a clean tree.
A test that expects a refusal lets any OTHER exception propagate as an ERROR (refusal_of), and the mutant runner credits
only a FAILURE, so a mutant is killed only by an assertion of the property it breaks. The guard tests run each in a fresh
subprocess (GuardFresh), and a child ERROR is re-raised as an ERROR in the parent, never a failure.
Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -I test_adapters.py
Set FDBIAS_ADAPTERS_DIR to test copies of the three modules (the mutant runner)."""
import builtins
import hashlib
import io
import os
import re
import site
import subprocess
import shutil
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
SAFE_ROOTS = tuple(os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, *site.getsitepackages()})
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
    f"{AMENDA_REL}/adapters/adapter_i.py", f"{AMENDA_REL}/adapters/adapter_ii.py",
}
BOTH = (adapter_i, adapter_ii)
A0N = "A0-N"


def refusal_of(test, fn, *a, **k) -> str:
    """The Refusal message from fn(...). No exception FAILS the test; any other exception propagates (an ERROR)."""
    try:
        fn(*a, **k)
    except core.Refusal as e:
        return str(e)
    test.fail("expected a Refusal, got none")


def scope_refusal(test, bound, adapters, **kw) -> str:
    def enter():
        with core.adapted(bound, adapters, **kw):
            pass
    return refusal_of(test, enter)


EXPECT_HEAD = readset.head(core.REPO)


def git_ok(argv, extra=frozenset()) -> bool:
    """readset's own git calls only, with their actual operands: this repository; show of EXPECT_HEAD:<a path of the
    expected read set>; cat-file -t EXPECT_HEAD; rev-parse HEAD; status limited to the core's C-CLEAN pathspecs; or
    ls-files -z -- <paths>."""
    if argv[:3] != ["git", "--no-replace-objects", "-C"] or len(argv) < 5 or argv[3] != str(core.REPO):
        return False
    verb, rest = argv[4], argv[5:]
    if verb == "show":
        m = re.fullmatch(r"([0-9a-f]{40}):(.+)", rest[0]) if len(rest) == 1 else None
        return bool(m) and m.group(1) == EXPECT_HEAD and m.group(2) in WANT_READ_SET | set(extra)
    if verb == "ls-files":
        return rest[:2] == ["-z", "--"] and all(readset.denied(r) is None for r in rest[2:])
    return (verb, rest) in (("rev-parse", ["HEAD"]), ("cat-file", ["-t", EXPECT_HEAD]),
                            ("status", ["--porcelain", "--untracked-files=no", "--", *core.clean_pathspecs()]))


class NoDirectReads:
    """During the block: any read-mode open() and any os.open() (whatever its flags) of a path outside the interpreter's
    trees (by realpath), any subprocess other than readset's own git calls, and os.system raise (and are recorded)
    first. Imports use io.open_code and are unaffected (a stated limit)."""

    def __init__(self, extra=frozenset()):
        self.extra = frozenset(extra)

    def __enter__(self):
        extra = self.extra
        self.hits, self.saved = [], (builtins.open, io.open, os.open, subprocess.Popen, os.system)
        real, real_os, RealPopen = builtins.open, os.open, subprocess.Popen
        hits = self.hits

        def outside(p):
            return not os.path.realpath(os.path.expanduser(str(p))).startswith(SAFE_ROOTS)

        def guarded(file, mode="r", *a, **k):
            if not isinstance(file, int) and not any(m in str(mode) for m in "wax") and outside(file):
                hits.append(str(file))
                raise PermissionError(f"direct read of {file}")
            return real(file, mode, *a, **k)

        def guarded_os(path, flags, *a, **k):
            if outside(path):
                hits.append(str(path))
                raise PermissionError(f"direct read of {path}")
            return real_os(path, flags, *a, **k)

        class GPopen(RealPopen):
            def __init__(self, args, *a, **k):
                argv = [str(x) for x in args] if not isinstance(args, str) else [args]
                if not git_ok(argv, extra):
                    hits.append(f"subprocess {argv}")
                    raise PermissionError(f"subprocess {argv}")
                super().__init__(args, *a, **k)

        def g_system(cmd):
            hits.append(f"os.system {cmd}")
            raise PermissionError("os.system")

        builtins.open = io.open = guarded
        os.open, subprocess.Popen, os.system = guarded_os, GPopen, g_system
        return self

    def __exit__(self, *exc):
        builtins.open, io.open, os.open, subprocess.Popen, os.system = self.saved
        return False


def _load():
    g = NoDirectReads(extra={"AGENTS.md"})   # an extra read through the ReadSet is left to the read-set test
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

    def test_scope_entry_and_exit_read_nothing_directly(self):
        b = bound("nominal", "W1", "A7_mnvtune")
        with NoDirectReads() as g:
            with core.adapted(b, BOTH):
                pass
        self.assertEqual(g.hits, [])

    def test_core_never_imports_regrade(self):
        code = (f"import sys; sys.path.insert(0, {str(MOD_DIR)!r}); import fdbias_core as c, adapter_i; "
                "c.open_bound(['nominal', 'W2', 'W1'], (adapter_i,)); print('fd_f0_regrade' in sys.modules)")
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env={**os.environ})
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertEqual(r.stdout.strip(), "False")
        self.assertNotIn("import fd_f0_regrade", (MOD_DIR / "fdbias_core.py").read_text())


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

    def test_truth_weight_refuses_unbound_ratio(self):
        """A valid coarse ratio that is not the bound one (so s5p itself would weight it) is refused by the wrapper."""
        b = bound("A7_mnvtune")
        other = b["A7_mnvtune"].data
        other["rho"] = list(0.6 + 0.8 * (np.arange(len(other["rho"])) % 7) / 6.0)
        with core.adapted({"A7_mnvtune": b["A7_mnvtune"]}, (adapter_ii,)) as s:
            self.assertEqual(refusal_of(self, s5n.truth_weight, "coarse_ratio", INPUTS, 1.0, other),
                             "truth_weight: the ratio passed is not one of this scope's bound ratios")
            s5n.truth_weight("coarse_ratio", INPUTS, 1.0, s.ratio("A7_mnvtune"))

    def test_truth_weight_refuses_none_without_nominal(self):
        with core.adapted(bound("A7_mnvtune"), (adapter_ii,)):
            self.assertEqual(refusal_of(self, s5n.truth_weight, "nominal", INPUTS, 0.0, None),
                             "truth_weight: nominal is not bound in this scope")

    def test_synthetic_fine_naming_real_rho_refused(self):
        real = bound("A7_genie_cv")["A7_genie_cv"].data
        rho = real["rho_npz"]
        for label, npz in (("path", {"path": rho["path"], "sha256": "0" * 64}),
                           ("sha", {"path": "/tmp/elsewhere.npz", "sha256": rho["sha256"]})):
            with self.subTest(by=label):
                syn = core.synthetic("A7_genie_cv", dict(real, rho_npz=npz))
                self.assertEqual(scope_refusal(self, {"A7_genie_cv": syn}, (adapter_ii,), allow_synthetic=True),
                                 "A7_genie_cv: a synthetic fine ratio names a real pscratch rho file; pass external_npz='A0-N'")

    def test_synthetic_fine_naming_real_rho_by_another_spelling_refused(self):
        real = bound("A7_genie_cv")["A7_genie_cv"].data
        path = real["rho_npz"]["path"].replace("/nullsF/", "/./nullsF/")
        syn = core.synthetic("A7_genie_cv", dict(real, rho_npz={"path": path, "sha256": "0" * 64}))
        self.assertEqual(scope_refusal(self, {"A7_genie_cv": syn}, (adapter_ii,), allow_synthetic=True),
                         "A7_genie_cv: a synthetic fine ratio names a real pscratch rho file; pass external_npz='A0-N'")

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

    def test_session_ratio_refuses_unbound(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            self.assertEqual(refusal_of(self, s.ratio, "W2"), "W2 is not bound in this scope")
            self.assertEqual(refusal_of(self, s.ratio, "nominal"), "nominal is not bound in this scope")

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

    def test_snapshot_rechecks_canon(self):
        w1 = bound("W1")["W1"]
        snap = core._Snapshot({"W1": (w1.canon, b'{"schema": "s5n-eavail-ratio/1", "tampered": 1}')}, False)
        self.assertEqual(refusal_of(self, snap.payload, "W1"),
                         "W1: the snapshot's payload no longer matches its canonical sha256")

    def test_snapshot_store_is_read_only(self):
        with core.adapted(bound("W1"), (adapter_i,)) as s:
            with self.assertRaises(TypeError):
                s._snap._store["W1"] = ("0" * 64, b"{}")
            with self.assertRaises(AttributeError):
                s._snap._store = {}
            self.assertEqual(s.ratio("W1"), bound("W1")["W1"].data)

    def test_sealed_ratio_cannot_be_reinitialised(self):
        b = bound("W1", "stage0c_gibuu")
        w1, g = b["W1"], b["stage0c_gibuu"]
        msg = refusal_of(self, w1.__init__, "W1", g.blob, w1.sha256, w1.path)
        self.assertEqual(msg, "Ratio is immutable: an initialised Ratio cannot be re-initialised")
        self.assertEqual(w1.blob, core.canon_bytes(w1.data))
        self.assertNotEqual(w1.canon, g.canon)

    def test_changed_since_sealed_refused(self):
        """A sealed W1 whose bytes are swapped in place (by any means) is refused: the seal record is the authority."""
        w1, g = bound("W1")["W1"], bound("stage0c_gibuu")["stage0c_gibuu"]
        old = (w1.blob, w1.canon)
        object.__setattr__(w1, "blob", g.blob)
        object.__setattr__(w1, "canon", g.canon)
        try:
            self.assertEqual(scope_refusal(self, {"W1": w1}, (adapter_i,)), "W1: the Ratio has changed since it was sealed")
        finally:
            object.__setattr__(w1, "blob", old[0])
            object.__setattr__(w1, "canon", old[1])

    def test_mapping_is_read_once(self):
        """A mapping whose second iteration differs cannot slip an unvalidated pair into the snapshot."""
        b = bound("W1", "stage0c_gibuu")

        class Flip(dict):
            n = 0

            def items(self_):
                self_.n += 1
                return dict.items(self_) if self_.n == 1 else {"W1": b["stage0c_gibuu"]}.items()

        with core.adapted(Flip({"W1": b["W1"]}), (adapter_i,)) as s:
            self.assertEqual(s.ratio("W1"), b["W1"].data)

    def test_truth_model_refuses_unbound_truth(self):
        with core.adapted(bound("W1"), (adapter_i,)):
            self.assertEqual(refusal_of(self, toys.truth_model, "stage0c_gibuu"),
                             "truth_model: stage0c_gibuu is not bound in this scope")
            self.assertEqual(refusal_of(self, toys.truth_model, "W2"), "truth_model: W2 is not bound in this scope")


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
        """The real adapter_i module under another NAME: identity and every other field pass, so only the name refuses."""
        adapter_i.NAME = "III"
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), "^adapter 'III' does not match")
        finally:
            adapter_i.NAME = "I"

    def test_each_table_field_is_checked(self):
        for attr, value in (("TRUTHS", ("W1",)), ("SCHEMAS", ("s5e-shape-ratio/1",))):
            with self.subTest(field=attr):
                old = getattr(adapter_i, attr)
                setattr(adapter_i, attr, value)
                try:
                    self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), "^adapter 'I' does not match")
                finally:
                    setattr(adapter_i, attr, old)

    def test_replaced_install_refused(self):
        real = adapter_i.install
        adapter_i.install = lambda: None
        try:
            self.assertEqual(scope_refusal(self, bound("W1"), (adapter_i,)), "adapter 'I': install is not adapter_i's own function")
        finally:
            adapter_i.install = real

    def test_impostor_adapter_refused(self):
        """An object matching adapter I's table in every field, with a model_for that would give W1 nominal weights."""
        fake = types.SimpleNamespace(NAME="I", TRUTHS=adapter_i.TRUTHS, SCHEMAS=adapter_i.SCHEMAS, CODE_PINS={},
                                     model_for=lambda r: ("nominal", 0.0), install=adapter_i.install)
        want = f"adapter 'I' is not the module adapter_i loaded from {MOD_DIR.resolve() / 'adapter_i.py'}"
        self.assertEqual(refusal_of(self, core.open_bound, ["W1"], (fake,)), want)
        self.assertEqual(scope_refusal(self, bound("W1"), (fake,)), want)

    def test_replaced_model_for_refused(self):
        real = adapter_i.model_for
        adapter_i.model_for = lambda r: ("nominal", 0.0)
        try:
            self.assertEqual(scope_refusal(self, bound("W1"), (adapter_i,)), "adapter 'I': model_for is not adapter_i's own function")
        finally:
            adapter_i.model_for = real

    def test_generator_of_adapters_is_checked(self):
        fake = types.SimpleNamespace(NAME="I", TRUTHS=adapter_i.TRUTHS, SCHEMAS=adapter_i.SCHEMAS, CODE_PINS={},
                                     model_for=adapter_i.model_for, install=adapter_i.install)
        self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (a for a in [fake])), "^adapter 'I' is not the module adapter_i")

    def test_adapter_enabled_twice_refused(self):
        self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i, adapter_i)), r"^an adapter is enabled twice: \['I', 'I'\]")

    def test_widened_adapter_pins_refused(self):
        """The real adapter_i module with widened CODE_PINS: identity passes, so only the table check refuses."""
        old = adapter_i.CODE_PINS
        adapter_i.CODE_PINS = {"AGENTS.md": "0" * 64}
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), "^adapter 'I' does not match")
        finally:
            adapter_i.CODE_PINS = old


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

        def tampered(a0l_src, src):
            r = real(a0l_src, src)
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

    def test_s5p_truths_code_pin_refused(self):
        old = core.KNOWN_ADAPTERS["II"]["pins"]
        old_a = adapter_ii.CODE_PINS
        bad = {"nd-unfolding/s5p_truths.py": "0" * 64}
        core.KNOWN_ADAPTERS["II"]["pins"], adapter_ii.CODE_PINS = bad, bad
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["A7_mnvtune"], (adapter_ii,)),
                             "^nd-unfolding/s5p_truths.py: sha256 .* is not the pin 0{64}$")
        finally:
            core.KNOWN_ADAPTERS["II"]["pins"], adapter_ii.CODE_PINS = old, old_a

    def test_adapter_file_pin_refused(self):
        old = core.KNOWN_ADAPTERS["I"]["sha256"]
        core.KNOWN_ADAPTERS["I"]["sha256"] = "0" * 64
        try:
            self.assertRegex(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)),
                             f"^{AMENDA_REL}/adapters/adapter_i.py: sha256 .* is not the pin 0{{64}}$")
        finally:
            core.KNOWN_ADAPTERS["I"]["sha256"] = old

    def test_evaluator_runs_from_the_given_bytes(self):
        fake = (b'REGRADE_NAMES = ()\nclass Regrade: pass\ndef _changes(s): pass\ndef _ast_value(n, e, w): pass\n'
                b'def regrade_values(src):\n    return "from the verified bytes"\n'
                b'import builtins\nbuiltins.FDBIAS_EVALUATOR_SENTINEL = "other top-level code ran"\n')
        try:
            got = core._regrade_values(fake, "")
        except core.Refusal as e:          # what an evaluator other than the given bytes' would say
            got = f"Refusal: {e}"
        self.assertEqual(got, "from the verified bytes")
        import builtins
        self.assertFalse(hasattr(builtins, "FDBIAS_EVALUATOR_SENTINEL"), "top-level code outside EVALUATOR ran")

    def test_evaluator_needs_every_definition(self):
        fake = b'REGRADE_NAMES = ()\nclass Regrade: pass\ndef _ast_value(n, e, w): pass\ndef regrade_values(src): pass\n'
        self.assertEqual(refusal_of(self, core._regrade_values, fake, ""), "a0l.py's verified bytes lack the evaluator's ['_changes']")

    def test_evaluator_definition_twice_refused(self):
        fake = (b'REGRADE_NAMES = ()\nclass Regrade: pass\ndef _changes(s): pass\ndef _ast_value(n, e, w): pass\n'
                b'def regrade_values(src):\n    return 1\ndef regrade_values(src):\n    return 2\n')
        self.assertEqual(refusal_of(self, core._regrade_values, fake, ""), "a0l.py defines the evaluator's regrade_values twice")

    def test_core_outside_its_directory_refused(self):
        old = (core.HERE, core.TEST_COPY)
        core.HERE, core.TEST_COPY = Path("/nonexistent/adapters"), False
        try:
            self.assertEqual(refusal_of(self, core.check_modules, ()),
                             "the adapter core runs from /nonexistent/adapters, not the repository's amendA/adapters")
        finally:
            core.HERE, core.TEST_COPY = old

    def test_open_bound_start_and_end_clean(self):
        real = readset.clean
        for name, answers, want in (("start", [False], "C-CLEAN: the tree has uncommitted changes to tracked files"),
                                    ("end", [True, False], "C-CLEAN: the tree or HEAD changed during open_bound")):
            with self.subTest(at=name):
                it = iter(answers)
                readset.clean = lambda repo, pathspecs: next(it)
                try:
                    self.assertEqual(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), want)
                finally:
                    readset.clean = real

    def test_scope_reverifies_its_enabled_pins(self):
        """A nominal-only open_bound checks the base pins only; adapted(..., (II,)) must verify II's pins itself."""
        b0 = core.open_bound(["nominal"])
        old = core.KNOWN_ADAPTERS["II"]["sha256"]
        core.KNOWN_ADAPTERS["II"]["sha256"] = "0" * 64
        try:
            self.assertRegex(scope_refusal(self, b0, (adapter_ii,)),
                             f"^{AMENDA_REL}/adapters/adapter_ii.py: sha256 .* is not the pin 0{{64}}$")
        finally:
            core.KNOWN_ADAPTERS["II"]["sha256"] = old

    def test_nominal_only_scope_needs_the_boundset(self):
        self.assertEqual(scope_refusal(self, {"nominal": None}, ()),
                         "C-HEAD: a scope with no sealed ratio needs the BoundSet open_bound returned, at the entry HEAD")
        with core.adapted(core.open_bound(["nominal"]), ()) as s:
            self.assertIsNone(s.ratio("nominal"))

    def test_ratios_from_different_commits_refused(self):
        b = bound("W1", "stage0c_gibuu")
        rec = core._SEALED[id(b["stage0c_gibuu"])]
        old = rec.commit
        object.__setattr__(rec, "commit", "0" * 40)
        try:
            self.assertRegex(scope_refusal(self, b, (adapter_i,)), r"^the bound ratios were read from different commits")
        finally:
            object.__setattr__(rec, "commit", old)

    def test_test_copy_needs_both_variables(self):
        """A leftover FDBIAS_TRUTHS_REPO alone does not put a stray copy of the core into test-copy mode."""
        with tempfile.TemporaryDirectory() as td:
            shutil.copy(MOD_DIR / "fdbias_core.py", Path(td) / "fdbias_core.py")
            code = f"import sys; sys.path.insert(0, {td!r}); import fdbias_core as c; print(c.TEST_COPY)"
            env = {k: v for k, v in os.environ.items() if k not in ("FDBIAS_TEST_COPY_DIR",)}
            env["FDBIAS_TRUTHS_REPO"] = str(core.REPO)
            alone = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env, cwd=td)
            env["FDBIAS_TEST_COPY_DIR"] = str(Path(td).resolve())
            both = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env, cwd=td)
        self.assertNotEqual(alone.returncode, 0, f"a stray copy imported in test-copy mode: {alone.stdout!r}")
        self.assertEqual((both.returncode, both.stdout.strip()), (0, "True"), both.stderr[-500:])

    def test_clean_covers_loaded_modules_outside_the_dirs(self):
        """A tracked repository module loaded from outside nd-unfolding/amendA is in C-CLEAN's pathspecs."""
        probe = types.ModuleType("check_registry_probe")
        probe.__file__ = str(core.REPO / "tools/registry/check_registry.py")
        sys.modules["check_registry_probe"] = probe
        seen, real = [], readset.clean

        def clean(repo, pathspecs):
            seen.append(tuple(pathspecs))
            return real(repo, pathspecs)
        readset.clean = clean
        try:
            with core.adapted(bound("W1"), (adapter_i,)):
                pass
        finally:
            readset.clean = real
            del sys.modules["check_registry_probe"]
        self.assertTrue(seen and all("tools/registry/check_registry.py" in ps for ps in seen), seen)
        self.assertTrue(all(ps[:2] == core.CLEAN_PATHSPECS for ps in seen), seen)

    def test_no_ratio_scope_needs_a_real_boundset(self):
        class Lookalike(dict):
            pass
        fake = Lookalike(nominal=None)
        fake.commit = readset.head(core.REPO)
        self.assertEqual(scope_refusal(self, fake, ()),
                         "C-HEAD: a scope with no sealed ratio needs the BoundSet open_bound returned, at the entry HEAD")

    def test_ii_s5p_truths_must_be_the_loaded_module(self):
        """A second module object loaded from the same pinned file (path check passes) is still refused."""
        import importlib.util
        real = adapter_ii.s5p_truths
        spec = importlib.util.spec_from_file_location("s5p_truths_second_copy", real.__file__)
        second = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(second)
        adapter_ii.s5p_truths = second
        try:
            self.assertEqual(scope_refusal(self, bound("A7_mnvtune"), (adapter_ii,)),
                             "adapter II's s5p_truths is not the loaded s5p_truths module")
        finally:
            adapter_ii.s5p_truths = real

    def test_untracked_module_refused(self):
        probe = types.ModuleType("untracked_probe")
        probe.__file__ = str(core.REPO / "nd-unfolding" / "untracked_probe_for_the_adapter_harness.py")
        sys.modules["untracked_probe"] = probe
        try:
            self.assertEqual(scope_refusal(self, bound("W1"), (adapter_i,)),
                             "loaded from untracked repository files: ['nd-unfolding/untracked_probe_for_the_adapter_harness.py']")
        finally:
            del sys.modules["untracked_probe"]

    def test_open_bound_end_head_check(self):
        real = readset.head
        calls = []

        def head(repo):
            calls.append(1)
            return real(repo) if len(calls) == 1 else "0" * 40
        readset.head = head
        try:
            self.assertEqual(refusal_of(self, core.open_bound, ["W1"], (adapter_i,)), "C-CLEAN: the tree or HEAD changed during open_bound")
        finally:
            readset.head = real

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
        self._all_restored()            # also catches a leftover from an earlier scope in this process
        try:
            with core.adapted(bound("W1", "A7_mnvtune"), BOTH):
                self.assertIsNot(toys.truth_model, NATIVE_STATE[0])
                self.assertIn("coarse_ratio", s5n.TRUTHS)
        except core.Refusal as e:
            self.fail(f"a previous scope left an attribute unrestored (entry refused): {e}")
        self._all_restored()

    def test_restored_after_an_exception(self):
        try:
            with core.adapted(bound("W1", "A7_mnvtune"), BOTH):
                raise RuntimeError("inside")
        except RuntimeError:
            pass
        except core.Refusal as e:
            self.fail(f"a previous scope left an attribute unrestored (entry refused): {e}")
        self._all_restored()

    def test_exit_clean_check(self):
        real = readset.clean
        calls = []

        def clean(repo, pathspecs):
            calls.append(1)
            return len(calls) == 1       # clean at entry, dirty at exit
        b = bound("W1")
        readset.clean = clean
        try:
            self.assertRegex(scope_refusal(self, b, (adapter_i,)), r"^C-CLEAN: the tree changed during the scope \(scope exit\)$")
        finally:
            readset.clean = real
        self._all_restored()

    def test_exit_clean_check_on_exception(self):
        real = readset.clean
        calls = []

        def clean(repo, pathspecs):
            calls.append(1)
            return len(calls) == 1       # clean at entry, dirty at exit
        b = bound("W1")
        readset.clean = clean
        try:
            try:
                with core.adapted(b, (adapter_i,)):
                    raise RuntimeError("inside")
            except core.Refusal as e:
                got = e
            except RuntimeError:
                got = None
        finally:
            readset.clean = real
        self.assertIsNotNone(got, "an exception inside the scope skipped the exit C-CLEAN check")
        self.assertEqual(str(got), "C-CLEAN: the tree changed during the scope (scope exit)")
        self.assertIsInstance(got.__cause__, RuntimeError)
        self._all_restored()

    def test_exit_head_check(self):
        real = readset.head
        calls = []

        def head(repo):
            calls.append(1)
            return real(repo) if len(calls) == 1 else "0" * 40
        b = bound("W1")
        readset.head = head
        try:
            self.assertEqual(scope_refusal(self, b, (adapter_i,)), "C-HEAD: HEAD moved during the scope (scope exit)")
        finally:
            readset.head = real
        self._all_restored()

    def test_entry_clean_check(self):
        real = readset.clean
        b = bound("W1")
        readset.clean = lambda repo, pathspecs: False
        try:
            self.assertEqual(scope_refusal(self, b, (adapter_i,)), "C-CLEAN: the tree has uncommitted changes to tracked files (scope entry)")
        finally:
            readset.clean = real

    def test_exit_head_check_on_exception(self):
        real = readset.head
        calls = []

        def head(repo):
            calls.append(1)
            return real(repo) if len(calls) == 1 else "0" * 40
        b = bound("W1")
        readset.head = head
        try:
            try:
                with core.adapted(b, (adapter_i,)):
                    raise RuntimeError("inside")
            except core.Refusal as e:
                got = e
            except RuntimeError:
                got = None
        finally:
            readset.head = real
        self.assertIsNotNone(got, "an exception inside the scope skipped the exit HEAD check")
        self.assertEqual(str(got), "C-HEAD: HEAD moved during the scope (scope exit)")
        self.assertIsInstance(got.__cause__, RuntimeError)
        self._all_restored()

    def test_exit_rechecks_loaded_modules(self):
        probe = types.ModuleType("untracked_probe_exit")
        probe.__file__ = str(core.REPO / "nd-unfolding" / "untracked_probe_exit_for_the_adapter_harness.py")
        try:
            def body():
                with core.adapted(bound("W1"), (adapter_i,)):
                    sys.modules["untracked_probe_exit"] = probe      # a module imported inside the scope
            self.assertEqual(refusal_of(self, body),
                             "loaded from untracked repository files: ['nd-unfolding/untracked_probe_exit_for_the_adapter_harness.py']")
        finally:
            sys.modules.pop("untracked_probe_exit", None)
        self._all_restored()

    def test_entry_head_must_be_open_bound_commit(self):
        real = readset.head
        b = bound("W1")
        readset.head = lambda repo: "0" * 40
        try:
            self.assertEqual(scope_refusal(self, b, (adapter_i,)), "C-HEAD: HEAD is not the commit open_bound read (scope entry)")
        finally:
            readset.head = real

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
        """The inner attempt's outcome is recorded first and asserted after the outer scope has closed, so a teardown
        error cannot mask it."""
        outer = core.adapted(bound("W1"), (adapter_i,))
        outer.__enter__()
        inner_state = None
        try:
            try:
                with core.adapted(bound("A7_mnvtune"), (adapter_ii,)):
                    inner_state = ("entered", "coarse_ratio" in s5n.TRUTHS)
            except core.Refusal as e:
                inner_state = ("refused", str(e))
        finally:
            try:
                outer.__exit__(None, None, None)
            except Exception as e:  # noqa: BLE001  (asserted after the property below)
                teardown = e
            else:
                teardown = None
        self.assertEqual(inner_state[0], "refused", f"a nested scope was entered: {inner_state}")
        self.assertRegex(inner_state[1], "a scope is already open")
        self.assertIsNone(teardown)
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_other_thread(self):
        got = []
        b = bound("W1", "A7_mnvtune")
        with core.adapted(b, BOTH) as s:
            w1, mnv = s.ratio("W1"), s.ratio("A7_mnvtune")
            calls = (lambda: s.truth_weight("W1", INPUTS), lambda: s.ratio("W1"), lambda: s.half_truth(SEED, INPUTS, "W1"),
                     lambda: s.experiment("derivation", None, SEED, INPUTS, BKG, "W1", None, None, None),
                     lambda: toys.truth_model("W1"), lambda: toys.half_truth(SEED, INPUTS, "W1", w1),
                     lambda: toys.experiment("derivation", None, SEED, INPUTS, BKG, "W1", w1, None, None, None),
                     lambda: s5n.truth_weight("coarse_ratio", INPUTS, 1.0, mnv))

            def worker():
                for call in calls:
                    try:
                        call(); got.append("ran")
                    except core.Refusal as e:
                        got.append(str(e))
                    except BaseException as e:  # noqa: BLE001  (re-raised on the test thread: an ERROR, never a pass)
                        got.append(e)
            th = threading.Thread(target=worker); th.start(); th.join()
        for g in got:
            if isinstance(g, BaseException):
                raise g
        self.assertEqual(len(got), 8)
        for g in got:
            self.assertRegex(g, "thread other than the one that opened the scope")

    def _exit_on_other_thread(self, cm):
        got = []

        def worker():
            try:
                cm.__exit__(None, None, None); got.append("exited")
            except core.Refusal as e:
                got.append(str(e))
            except BaseException as e:  # noqa: BLE001  (re-raised on the test thread)
                got.append(e)
        th = threading.Thread(target=worker); th.start(); th.join()
        for g in got:
            if isinstance(g, BaseException):
                raise g
        return got

    def test_exit_from_other_thread(self):
        cm = core.adapted(bound("W1"), (adapter_i,))
        cm.__enter__()
        self.assertEqual(self._exit_on_other_thread(cm),
                         ["adapted(): the scope was exited from a thread other than the one that opened it "
                          "(restored and checked; single-threaded use only)"])
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_exit_from_other_thread_still_checks_the_tree(self):
        real = readset.clean
        b = bound("W1")
        answers = iter([True, False])
        readset.clean = lambda repo, pathspecs: next(answers)      # clean at entry, dirty at exit
        try:
            cm = core.adapted(b, (adapter_i,))
            cm.__enter__()
            got = self._exit_on_other_thread(cm)
        finally:
            readset.clean = real
        self.assertEqual(got, ["C-CLEAN: the tree changed during the scope (scope exit)"])
        self.assertEqual((toys.truth_model, toys.experiment, toys.half_truth, s5n.truth_weight, s5n.TRUTHS), NATIVE_STATE)

    def test_two_reads_are_independent(self):
        b = bound("W1")
        want = s5n.eavail_ratio_weight(INPUTS["MCgen"], INPUTS["edges"], INPUTS["w_truth"], b["W1"].data, 1.0)
        try:
            with core.adapted(b, (adapter_i,)) as s:
                first = s.ratio("W1")
                key = next(k for k, v in first.items() if isinstance(v, list))
                first[key] = list(reversed(first[key]))       # a valid-looking edit of the caller's copy
                second = s.ratio("W1")
                got = s.truth_weight("W1", INPUTS)
        except core.Refusal as e:
            self.fail(f"an edit of a returned payload reached the snapshot (in this scope or an earlier one): {e}")
        self.assertEqual(second, b["W1"].data)
        self.assertTrue(np.array_equal(got, want))

    def test_preinstalled_s5p_refused(self):
        s5p.install(s5n)                     # a caller installed s5p's dispatch before the scope (this process only)
        want = "adapted(): s5p_truths' dispatch is already installed before the scope (run each scope in a fresh process)"
        try:
            self.assertEqual(scope_refusal(self, bound("A7_mnvtune"), (adapter_ii,)), want)
            self.assertEqual(scope_refusal(self, bound("W1"), (adapter_i,)), want)       # any scope, not only II's
            self.assertEqual(scope_refusal(self, core.open_bound(["nominal"]), ()), want)
        finally:
            s5n.truth_weight, s5n.TRUTHS = NATIVE_STATE[3], NATIVE_STATE[4]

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
        b = bound("W1", "A7_mnvtune")
        with core.adapted(b, BOTH) as s:
            w1, mnv = s.ratio("W1"), s.ratio("A7_mnvtune")
            w_exp, w_half, w_model, w_tw = toys.experiment, toys.half_truth, toys.truth_model, s5n.truth_weight
        calls = {"Session.truth_weight": lambda: s.truth_weight("W1", INPUTS), "Session.ratio": lambda: s.ratio("W1"),
                 "Session.half_truth": lambda: s.half_truth(SEED, INPUTS, "W1"),
                 "Session.experiment": lambda: s.experiment("derivation", None, SEED, INPUTS, BKG, "W1", None, None, None),
                 "experiment": lambda: w_exp("derivation", None, SEED, INPUTS, BKG, "W1", w1, None, None, None),
                 "half_truth": lambda: w_half(SEED, INPUTS, "W1", w1), "truth_model": lambda: w_model("W1"),
                 "truth_weight": lambda: w_tw("coarse_ratio", INPUTS, 1.0, mnv)}
        for name, call in calls.items():
            with self.subTest(call=name):
                self.assertRegex(refusal_of(self, call), "this scope has ended")

    def test_stale_session_during_a_newer_scope(self):
        """An old Session, used on the owner thread while a newer scope is open, is refused by the scope token alone."""
        with core.adapted(bound("W1"), (adapter_i,)) as old:
            pass
        with core.adapted(bound("W1"), (adapter_i,)):
            self.assertEqual(refusal_of(self, old.ratio, "W1"), "adapted(): this scope has ended (a stale Session or wrapper)")


class GuardFresh(unittest.TestCase):
    """Each guard test in its own process, so a broken lock cannot poison anything else."""

    def _inner(self, name):
        r = subprocess.run([sys.executable, "-I", __file__, f"GuardInner.{name}"], capture_output=True, text=True,
                           env={**os.environ, "FDBIAS_GUARD_INNER": "1"})
        if re.search(r"^ERROR: ", r.stderr, re.M) or not re.search(r"^Ran 1 test", r.stderr, re.M):
            raise RuntimeError(f"GuardInner.{name} errored (never credited as a failure):\n{r.stderr[-1500:]}")
        self.assertTrue(r.returncode == 0 and "\nOK" in r.stderr, f"GuardInner.{name} failed:\n{r.stderr[-1500:]}")

    def test_nesting_refused(self):
        self._inner("test_nesting")

    def test_other_thread_refused(self):
        self._inner("test_other_thread")

    def test_lock_released_after_exit_and_error(self):
        self._inner("test_lock_released")

    def test_stale_session_refused(self):
        self._inner("test_stale_session")

    def test_stale_session_during_a_newer_scope_refused(self):
        self._inner("test_stale_session_during_a_newer_scope")

    def test_exit_from_other_thread_refused(self):
        self._inner("test_exit_from_other_thread")

    def test_exit_from_other_thread_still_checks_the_tree_refused(self):
        self._inner("test_exit_from_other_thread_still_checks_the_tree")

    def test_preinstalled_s5p_refused_fresh(self):
        self._inner("test_preinstalled_s5p_refused")

    def test_two_reads_are_independent_fresh(self):
        self._inner("test_two_reads_are_independent")


if __name__ == "__main__":
    unittest.main(verbosity=2)
