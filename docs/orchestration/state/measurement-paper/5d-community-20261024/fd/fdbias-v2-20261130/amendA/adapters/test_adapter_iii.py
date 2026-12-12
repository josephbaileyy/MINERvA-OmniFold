"""Harness for adapter (iii) (package v2.3: adapter_iii.py and its hooks in fdbias_core.py). Local only: synthetic rows on
the pv-ladder's 5D fine grid and the real committed closure_nuwro ratio, loaded by pin through the manifest. Every case
has an expected value; rc 0 means every case passed. Needs a clean tree (the core's C-CLEAN).
A case that expects success turns a Refusal into a FAILURE (ok_or_fail), and a case that expects a refusal lets any
other exception propagate as an ERROR (refusal_of). The mutant runner credits only a FAILURE of the named case.
Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -I test_adapter_iii.py
Set FDBIAS_ADAPTERS_DIR (with FDBIAS_TRUTHS_REPO and FDBIAS_TEST_COPY_DIR) to test copies (the mutant runner)."""
import json
import os
import re
import subprocess
import sys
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
import adapter_iii  # noqa: E402

toys, s5n, readset, pvl = core.fd_1b_toys, core.s5n_pseudo, core.readset, adapter_iii.pvl_lib
import s5e_candidate  # noqa: E402  (on sys.path through the core)

s5e_candidate.install(toys.CONFIG)          # the native state fd_1b_toys.run sets up before any experiment
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
# independent expected values (not read from the modules under test)
PIN = "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"                       # fd_f0_regrade RATIO["closure_nuwro"]
PLACED = f"{AMENDA}/ratios/L-5D-PV/nuwro.json"
AXES = ("pt", "pz", "eavail", "q3", "W")
BOTH, ALL3, III = (adapter_i, adapter_ii), (adapter_i, adapter_ii, adapter_iii), (adapter_iii,)
# the other ten build truths; LOCAL ones can be weighted here (the four fine ratios' rho files are on pscratch: A0-N)
OTHER10 = ("nominal", "W2", "W3", "W1", "stage0c_gibuu", "A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro",
           "A7_gibuu")
LOCAL = ("nominal", "W2", "W3", "W1", "stage0c_gibuu", "A7_mnvtune")
WANT_READ_SET = {
    f"{AMENDA}/manifest/ratio_manifest.tsv", f"{AMENDA}/manifest/readset.py", f"{AMENDA}/a0l/a0l.py",
    "nd-unfolding/fd_1b_toys.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/fd_f0_regrade.py",
    "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/pv-ladder/pvl_lib.py",
    f"{AMENDA}/adapters/adapter_iii.py", PLACED,
}
SEED = 4_800_000 + 3_000


def refusal_of(test, fn, *a, **k) -> str:
    """The Refusal message from fn(...). No exception FAILS the test; any other exception propagates (an ERROR)."""
    try:
        fn(*a, **k)
    except core.Refusal as e:
        return str(e)
    test.fail("expected a Refusal, got none")


def ok_or_fail(test, fn, *a, **k):
    """fn(...)'s value; a Refusal FAILS the test (so a mutant that breaks a success path is credited)."""
    try:
        return fn(*a, **k)
    except core.Refusal as e:
        test.fail(f"unexpected Refusal: {e}")


def fine_edges():
    return [np.asarray(pvl.FINE[a], float) for a in AXES]


def inputs_on_grid(seed=11, n=6000, nb=800):
    """Synthetic experiment inputs strictly inside the 5D fine grid (no row on an edge)."""
    edges = fine_edges()
    rng = np.random.default_rng(seed)
    lo, hi = np.array([e[0] for e in edges]), np.array([e[-1] for e in edges])
    gen = lo + (hi - lo) * (0.001 + 0.998 * rng.random((n, 5)))
    reco = np.clip(gen + 0.03 * (hi - lo) * rng.standard_normal(gen.shape), lo, hi - 1e-9)
    shape = [len(e) - 1 for e in edges]
    inputs = {"MCgen": gen, "MCreco": reco, "edges": edges, "pass_reco": rng.random(n) < 0.8,
              "pass_truth": np.ones(n, bool), "w_truth": 0.5 + rng.random(n), "w_reco": 0.5 + rng.random(n),
              "measured": reco[rng.random(n) < 0.5], "denom_nd": np.full(shape, 50.0),
              "flux": np.full(shape[0], 1e-8), "data_pot": 1e20, "n_nucleons": 3e30}
    bkg = {"bkg_reco": lo + (hi - lo) * rng.random((nb, 5)), "bkg_w": 0.1 + rng.random(nb)}
    return inputs, bkg


def rows_with_every_case(seed=12):
    """Rows in the grid, out of it on each axis, with a -9999 sentinel, non-finite, and failing the truth cut."""
    inputs, _ = inputs_on_grid(seed, n=3000)
    gen, passing = inputs["MCgen"].copy(), inputs["pass_truth"].copy()
    hi = np.array([e[-1] for e in fine_edges()])
    for k in range(5):
        gen[k * 40:(k + 1) * 40, k] = hi[k] * 1.5          # above the grid on axis k
    gen[200:220, 2] = -9999.0                            # sentinel
    gen[220:230, 4] = np.nan
    passing[300:600] = False
    return {"MCgen": gen, "pass_truth": passing, "edges": fine_edges(), "w_truth": inputs["w_truth"]}


def independent_row_weight(gen, passing, r_cell):
    """r[C-order cell on (pt, pz, eavail, q3, W)] for passing rows strictly inside the grid; 1 for every other row."""
    edges = fine_edges()
    idx, inside = [], np.isfinite(gen).all(axis=1) & passing
    for k, e in enumerate(edges):
        i = np.searchsorted(e, gen[:, k], side="right") - 1
        inside &= (i >= 0) & (i <= len(e) - 2)
        idx.append(np.clip(i, 0, len(e) - 2))
    flat = np.ravel_multi_index(idx, tuple(len(e) - 1 for e in edges))
    out = np.ones(gen.shape[0])
    out[inside] = np.asarray(r_cell, float)[flat[inside]]
    return out


_B: dict = {}


def bound(*truths, adapters=III):
    key = (truths, tuple(a.NAME for a in adapters))
    if key not in _B:
        _B[key] = core.open_bound(list(truths), adapters)
    return _B[key]


INPUTS, BKG = inputs_on_grid()


class Route(unittest.TestCase):
    def test_model_for(self):
        self.assertEqual(adapter_iii.model_for({"schema": "pvl-ratio/1"}), ("pvl_ratio", 1.0))

    def test_model_for_refuses_other_schema(self):
        for s in ("s5e-shape-ratio/1", "s5p-fine-ratio/1", None):
            with self.subTest(schema=s):
                self.assertIn("adapter (iii)", refusal_of(self, adapter_iii.model_for, {"schema": s}))

    def test_closure_needs_adapter_iii(self):
        self.assertIn("closure_nuwro", refusal_of(self, core.open_bound, ["closure_nuwro"], BOTH))
        self.assertIn("closure_nuwro", refusal_of(self, core.open_bound, ["closure_nuwro"], ()))

    def test_open_bound_loads_the_placed_file_by_pin(self):
        b = ok_or_fail(self, core.open_bound, ["closure_nuwro"], III)
        r = b["closure_nuwro"]
        self.assertEqual((r.sha256, r.path, r.data["schema"]), (PIN, PLACED, "pvl-ratio/1"))
        self.assertEqual(tuple(r.data["axes"]), AXES)
        self.assertEqual(sorted(b.read_set), sorted(WANT_READ_SET))

    def test_other_pins_unchanged(self):
        """pin_of gives each other truth its manifest sha (v2's rows), and closure_nuwro the fd_f0_regrade pin."""
        rs = readset.ReadSet(core.REPO, readset.head(core.REPO), {readset.MANIFEST_REL, core.A0L, core.REGRADE})
        regrade = core._regrade_values(rs.read_pinned(core.A0L, core.CODE_PINS[core.A0L]),
                                       rs.read_pinned(core.REGRADE, core.CODE_PINS[core.REGRADE]).decode())
        manifest = rs.load_manifest(core.MANIFEST_SHA256)
        for t in OTHER10[1:]:
            with self.subTest(truth=t):
                self.assertEqual(core.pin_of(t, regrade), manifest[t][1])
        self.assertEqual(core.pin_of("closure_nuwro", regrade), PIN)


class Weight(unittest.TestCase):
    def setUp(self):
        self.ratio = bound("closure_nuwro")["closure_nuwro"].data

    def test_weight_is_row_weight(self):
        rows = rows_with_every_case()
        got = adapter_iii.weight(rows, 1.0, self.ratio)
        want = independent_row_weight(rows["MCgen"], rows["pass_truth"], self.ratio["r"])
        self.assertTrue(np.array_equal(got, want), "not the independent per-row lookup")
        self.assertTrue(np.array_equal(got, pvl.row_weight(rows["MCgen"], AXES, self.ratio, rows["pass_truth"])))
        self.assertTrue(np.all(got[300:600] == 1.0) and np.all(got[:200] == 1.0) and np.all(got[200:230] == 1.0))
        self.assertGreater(int(np.sum(got != 1.0)), 100, "the closure weight must not be trivial on in-grid rows")

    def test_install_adds_the_dispatch(self):
        with core.adapted(bound("closure_nuwro"), III):
            self.assertTrue(getattr(s5n.truth_weight, "_pvl_truth", False), "pvl_ratio is not installed in the scope")
            self.assertEqual(toys.truth_model("closure_nuwro"), ("pvl_ratio", 1.0))

    def test_scope_weight_equals_row_weight(self):
        want = pvl.row_weight(INPUTS["MCgen"], AXES, self.ratio, INPUTS["pass_truth"])
        with core.adapted(bound("closure_nuwro"), III) as s:
            got = ok_or_fail(self, s.truth_weight, "closure_nuwro", INPUTS)
        self.assertTrue(np.array_equal(got, want))

    def test_experiment_truth_is_build_full_at_that_weight(self):
        r = pvl.row_weight(INPUTS["MCgen"], AXES, self.ratio, INPUTS["pass_truth"])
        _, want, _ = toys.build_full(INPUTS, BKG, r, np.ones(INPUTS["w_reco"].shape[0]), np.ones(BKG["bkg_w"].shape[0]),
                                     None, expectation=True)
        with core.adapted(bound("closure_nuwro"), III) as s:
            _, got, _, _ = s.experiment("derivation", None, SEED, INPUTS, BKG, "closure_nuwro", None, None, None)
        self.assertTrue(np.array_equal(got, want))

    def test_alone_equals_with_all_three(self):
        with core.adapted(bound("closure_nuwro"), III) as s:
            alone = s.truth_weight("closure_nuwro", INPUTS)
        with core.adapted(bound("closure_nuwro", "W1", "A7_mnvtune", adapters=ALL3), ALL3) as s:
            together = s.truth_weight("closure_nuwro", INPUTS)
        self.assertTrue(np.array_equal(alone, together))


class Guards(unittest.TestCase):
    def setUp(self):
        self.ratio = bound("closure_nuwro")["closure_nuwro"].data

    def test_amplitude_refused(self):
        self.assertIn("amplitude", refusal_of(self, adapter_iii.weight, INPUTS, 0.5, self.ratio))

    def test_axes_refused(self):
        bad = dict(self.ratio, axes=["pz", "pt", "eavail", "q3", "W"])
        self.assertIn("axes", refusal_of(self, adapter_iii.weight, INPUTS, 1.0, bad))

    def test_edges_refused(self):
        e = fine_edges()
        e[3] = e[3].copy()
        e[3][2] += 0.01
        self.assertIn("grid", refusal_of(self, adapter_iii.weight, dict(INPUTS, edges=e), 1.0, self.ratio))

    def test_edges_refused_on_every_axis(self):
        for k in range(5):
            with self.subTest(axis=AXES[k]):
                e = fine_edges()
                e[k] = e[k].copy()
                e[k][1] += 0.001
                self.assertIn("grid", refusal_of(self, adapter_iii.weight, dict(INPUTS, edges=e), 1.0, self.ratio))

    def test_edges_count_refused(self):
        self.assertIn("grid", refusal_of(self, adapter_iii.weight, dict(INPUTS, edges=fine_edges()[:4]), 1.0, self.ratio))

    def test_schema_refused(self):
        """The adapter's own Refusal, before pvl_lib (whose ValueError would also stop it) or a None lookup."""
        for bad in (dict(self.ratio, schema="s5e-shape-ratio/1"), None):
            with self.subTest(ratio=None if bad is None else bad["schema"]):
                try:
                    adapter_iii.weight(INPUTS, 1.0, bad)
                except Exception as e:      # noqa: BLE001 (the type is the property under test)
                    self.assertIsInstance(e, core.Refusal, f"not the adapter's refusal: {e!r}")
                    self.assertIn("pvl-ratio/1", str(e))
                else:
                    self.fail("expected a Refusal, got none")

    def test_bad_r_refused_by_pvl_lib(self):
        for bad in (dict(self.ratio, r=self.ratio["r"][:-1]), dict(self.ratio, r=[0.0] * len(self.ratio["r"]))):
            with self.assertRaises(ValueError):
                adapter_iii.weight(INPUTS, 1.0, bad)


class Unchanged(unittest.TestCase):
    """The director's unchanged-dispatch test: adapter (iii) changes nothing for the other ten build truths."""

    def test_other_truths_route_unchanged(self):
        b2, b3 = bound(*OTHER10, adapters=BOTH), bound(*OTHER10, "closure_nuwro", adapters=ALL3)
        with core.adapted(b2, BOTH, external_npz="A0-N"):
            r2 = [toys.truth_model(t) for t in OTHER10]
        with core.adapted(b3, ALL3, external_npz="A0-N"):
            r3 = [toys.truth_model(t) for t in OTHER10]
        self.assertEqual(r2, r3)

    def test_other_truths_weights_unchanged(self):
        b2, b3 = bound(*LOCAL, adapters=BOTH), bound(*LOCAL, "closure_nuwro", adapters=ALL3)
        with core.adapted(b2, BOTH) as s:
            w2 = {t: ok_or_fail(self, s.truth_weight, t, INPUTS) for t in LOCAL}
        with core.adapted(b3, ALL3) as s:
            w3 = {t: ok_or_fail(self, s.truth_weight, t, INPUTS) for t in LOCAL}
        for t in LOCAL:
            with self.subTest(truth=t):
                self.assertTrue(np.array_equal(w2[t], w3[t]))

    def test_reversed_install_order_changes_no_weight(self):
        """(iii) installed before (ii) and (i): closure_nuwro's and the local truths' weights are unchanged."""
        rev = (adapter_iii, adapter_ii, adapter_i)
        b = bound(*LOCAL, "closure_nuwro", adapters=ALL3)
        with core.adapted(b, ALL3) as s:
            fwd = {t: ok_or_fail(self, s.truth_weight, t, INPUTS) for t in LOCAL + ("closure_nuwro",)}
        with core.adapted(b, rev) as s:
            back = {t: ok_or_fail(self, s.truth_weight, t, INPUTS) for t in LOCAL + ("closure_nuwro",)}
        for t in fwd:
            with self.subTest(truth=t):
                self.assertTrue(np.array_equal(fwd[t], back[t]))

    def test_dispatch_passes_other_names_through(self):
        seen, sentinel = [], object()

        def stub(name, inputs, amplitude, r):
            seen.append((name, inputs, amplitude, r))
            return sentinel
        saved = s5n.truth_weight
        s5n.truth_weight = stub
        try:
            adapter_iii.install()
            for name in ("nominal", "eavail_shape", "ratio_nd", "coarse_ratio", "fine_ratio", "cond_ratio", "other"):
                with self.subTest(name=name):
                    marker = {"m": name}
                    try:
                        got = s5n.truth_weight(name, INPUTS, 0.25, marker)
                    except Exception as e:      # noqa: BLE001 (any interception is the failure under test)
                        self.fail(f"{name} did not pass through: {e!r}")
                    self.assertIs(got, sentinel)
                    self.assertEqual(seen[-1][0], name)
                    self.assertIs(seen[-1][1], INPUTS)
                    self.assertEqual(seen[-1][2], 0.25)
                    self.assertIs(seen[-1][3], marker)
        finally:
            s5n.truth_weight = saved


class Scope(unittest.TestCase):
    def test_restored_after_scope(self):
        before = (s5n.truth_weight, s5n.TRUTHS, toys.truth_model)
        with core.adapted(bound("closure_nuwro"), III):
            pass
        self.assertEqual((s5n.truth_weight, s5n.TRUTHS, toys.truth_model), before)
        with self.assertRaises(KeyError):
            with core.adapted(bound("closure_nuwro"), III):
                raise KeyError("x")
        self.assertEqual((s5n.truth_weight, s5n.TRUTHS, toys.truth_model), before)

    def test_preinstalled_pvl_refused(self):
        saved = s5n.truth_weight

        def fake(name, inputs, amplitude, r):
            return saved(name, inputs, amplitude, r)
        fake._pvl_truth = True
        s5n.truth_weight = fake
        try:
            b = bound("closure_nuwro")
            msg = refusal_of(self, lambda: core.adapted(b, III).__enter__())
            self.assertIn("already installed before the scope", msg)
        finally:
            s5n.truth_weight = saved

    def test_install_twice_refused(self):
        saved = s5n.truth_weight
        try:
            adapter_iii.install()
            self.assertIn("already installed", refusal_of(self, adapter_iii.install))
        finally:
            s5n.truth_weight = saved

    def test_wrapper_refuses_unbound_ratio_under_iii(self):
        b = bound("closure_nuwro")
        other = dict(b["closure_nuwro"].data, r=[1.0] * len(b["closure_nuwro"].data["r"]))
        with core.adapted(b, III):
            self.assertIn("bound ratios", refusal_of(self, s5n.truth_weight, "pvl_ratio", INPUTS, 1.0, other))

    def test_pvl_lib_must_be_the_loaded_module(self):
        saved = adapter_iii.pvl_lib
        fake = types.ModuleType("pvl_lib")
        fake.__file__ = str(core.REPO / "nd-unfolding/pv-ladder/pvl_lib.py")     # even at the pinned path
        adapter_iii.pvl_lib = fake
        try:
            self.assertIn("is not the loaded pvl_lib module", refusal_of(self, core.open_bound, ["closure_nuwro"], III))
        finally:
            adapter_iii.pvl_lib = saved

    def test_pvl_lib_pin_refused(self):
        old, old_a = core.KNOWN_ADAPTERS["III"]["pins"], adapter_iii.CODE_PINS
        bad = {"nd-unfolding/pv-ladder/pvl_lib.py": "0" * 64}
        core.KNOWN_ADAPTERS["III"]["pins"], adapter_iii.CODE_PINS = bad, bad
        try:
            self.assertIn("pvl_lib.py", refusal_of(self, core.open_bound, ["closure_nuwro"], III))
        finally:
            core.KNOWN_ADAPTERS["III"]["pins"], adapter_iii.CODE_PINS = old, old_a

    def test_adapter_iii_file_pin_refused(self):
        old = core.KNOWN_ADAPTERS["III"]["sha256"]
        core.KNOWN_ADAPTERS["III"]["sha256"] = "0" * 64
        try:
            self.assertIn("adapter_iii.py", refusal_of(self, core.open_bound, ["closure_nuwro"], III))
        finally:
            core.KNOWN_ADAPTERS["III"]["sha256"] = old


class Evidence(unittest.TestCase):
    """The committed chain that LL5D's production inputs carry pvl's 5D fine grid (the director accepted it, 2026-12-04)."""
    STAB = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r"

    def show(self, rel, rev=None):
        head = rev or readset.head(core.REPO)
        return subprocess.run(["git", "-C", str(core.REPO), "show", f"{head}:{rel}"], capture_output=True,
                              check=True).stdout

    def test_truth_control_chain(self):
        import hashlib
        tc = json.loads(self.show(f"{self.STAB}/dry/truth-control.json"))
        self.assertEqual((tc["task"], tc["ratio"]["sha256"]), ("stab_control_closure_closure_nuwro", PIN))
        self.assertEqual((tc["C1"]["pass"], tc["C1"]["rows_differing"], tc["C1"]["rows"]), (True, 0, 32849103))
        self.assertEqual((tc["C2"]["pass"], tc["C2"]["bitwise"], tc["C2"]["cells"]), (True, True, 65856))
        # the probe AS THE RUN RAN IT: at the run's pin M_A1 (README.txt, and the job's own pin= line), not at HEAD,
        # which may carry later fixes (the STOP-race fix, 2026-12-12)
        (pin,) = re.findall(r"\bCode pin M_A1 = ([0-9a-f]{40})\b", self.show(f"{self.STAB}/README.txt").decode())
        job = self.show(f"{self.STAB}/connect/fd_stab_dry_60827080.out").decode().splitlines()
        self.assertEqual(re.findall(r"\bpin=([0-9a-f]{40})\b", job[0]), [pin])
        probe = self.show("nd-unfolding/estimator_stability_probe.py", rev=pin)
        self.assertEqual(tc["code_sha256"], hashlib.sha256(probe).hexdigest())
        self.assertIn(b'raise ValueError("the grid is not the pv-ladder\'s 5D fine grid")', probe)
        pins = json.loads(self.show(f"{self.STAB}/pins/pins-check.json"))
        s1 = self.show("nd-unfolding/s1_assemble.py").decode()
        (npz_pin,) = re.findall(r'^INPUT_NPZ_SHA256 = "([0-9a-f]{64})"', s1, re.M)
        self.assertEqual((pins["verdict"], pins["files"]["npz"]["sha256"]), ("PASS", npz_pin))
        line = next(l for l in self.show(f"{self.STAB}/connect/queue.tsv").decode().splitlines()
                    if l.startswith("stab_control_closure_closure_nuwro\t"))
        argv = line.split("\t")
        self.assertEqual(argv[argv.index("--npz") + 1], pins["files"]["npz"]["path"])
        self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1], npz_pin, "the queue's expected npz pin")
        toys = self.show("nd-unfolding/fd_1b_toys.py")
        self.assertIn(b"(npz_sha, bkg_sha) != (s1_assemble.INPUT_NPZ_SHA256, s1_assemble.BKG_SHA256)", toys,
                      "fd_1b_toys enforces the same npz pin")
        for rel in ("nd-unfolding/s5p_nullexp.py", "nd-unfolding/fd_1b_toys.py"):
            self.assertIn(b"    inputs = s5c_unfold.load_inputs(a.npz)\n", self.show(rel), rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
