"""KNOWN_ISSUES 113, the D01 follow-up: the same defect in the stand-alone replica drivers.

An MC-bootstrap replica resamples w_truth by Poisson(1) (default_rng(seed + 10_000_000)); the completeness numerator
must still take the UN-resampled truth weights, because denom_nd is never resampled. Otherwise the replica divides by
its own c_b instead of the central c (#2116 fixed s5c_unfold and its callers; these drivers carry their own copy).

Each test runs the driver's real main() on the synthetic world of test_fd_1b, with only the training replaced by a
fixed push (as test_ki113_completeness does), and compares the product with the extraction recomputed here:
* RED before the fix, GREEN after: a replica's xsec equals the extraction with the CENTRAL completeness;
* a run without a bootstrap seed is unchanged.
"""
from __future__ import annotations

import contextlib
import importlib
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
for p in (ND, HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import bootstrap_nd  # noqa: E402
import s5c_unfold  # noqa: E402
from test_fd_1b import World  # noqa: E402
from test_ki113_completeness import completeness, extract  # noqa: E402

RTOL_XSEC_FLAT = 1e-12            # float64 extraction (#2116's tolerance table)


class BootstrapNd(unittest.TestCase):
    """nd-unfolding/bootstrap_nd.py: one replica from the npz (data Poisson + MC Poisson, seed + 10_000_000)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ki113-d01-"))
        cls.w = World(cls.tmp)
        cls.d = s5c_unfold.load_inputs(cls.w.inputs)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def push(self) -> np.ndarray:
        m = np.asarray(self.d["pass_truth"], bool)
        return np.random.default_rng(6).uniform(0.7, 1.3, int(m.sum()))

    def run_main(self, seed: int, extra: tuple = ()) -> np.ndarray:
        out = self.tmp / f"boot_{seed}_{len(extra)}.npz"
        argv = ["bootstrap_nd.py", "--npz", str(self.w.inputs), "--seed", str(seed), "--out", str(out), *extra]
        with mock.patch.object(bootstrap_nd, "omnifold_loop", return_value=(None, self.push())), \
                mock.patch.object(sys, "argv", argv):
            bootstrap_nd.main()
        return np.load(out)["xsec_flat"]

    def resampled(self, seed: int) -> dict:
        pm = np.random.default_rng(seed + 10_000_000).poisson(1.0, self.d["w_truth"].shape[0]).astype(float)
        return dict(self.d, w_truth=np.asarray(self.d["w_truth"], float) * pm)

    def test_replica_uses_the_central_completeness(self):
        for seed in (1, 7, 30):
            with self.subTest(seed=seed):
                got = self.run_main(seed)
                rep = self.resampled(seed)
                want = extract(rep, self.push(), np.asarray(self.d["w_truth"], float)).ravel(order="C")
                old = extract(rep, self.push(), rep["w_truth"]).ravel(order="C")
                self.assertGreater(np.max(np.abs(old - want)), 0, "the fixture cannot tell c from c_b")
                np.testing.assert_allclose(got, want, rtol=RTOL_XSEC_FLAT, atol=0)

    def test_the_identity_per_cell(self):
        """xs_fixed = xs_old * c_b / c on live cells; exact zeros where c_b = 0 < c or c = 0."""
        seed = 7
        got = self.run_main(seed)
        rep = self.resampled(seed)
        old = extract(rep, self.push(), rep["w_truth"]).ravel()
        c = completeness(self.d, np.asarray(self.d["w_truth"], float)).ravel()
        cb = completeness(self.d, rep["w_truth"]).ravel()
        live = (c > 0) & (cb > 0)
        self.assertTrue(np.any(old[live] != 0))
        np.testing.assert_allclose(got[live], old[live] * cb[live] / c[live], rtol=RTOL_XSEC_FLAT, atol=0)
        np.testing.assert_array_equal(got[((cb == 0) & (c > 0)) | (c == 0)], 0)

    def test_the_fixed_data_seed_scan_also_uses_the_central_completeness(self):
        """--fixed-data-seed F: the MC draw is F + 10_000_000 (the data seed), --seed goes to the estimator."""
        got = self.run_main(5, ("--fixed-data-seed", "11"))
        rep = self.resampled(11)
        want = extract(rep, self.push(), np.asarray(self.d["w_truth"], float)).ravel(order="C")
        np.testing.assert_allclose(got, want, rtol=RTOL_XSEC_FLAT, atol=0)


class _Any:
    def __getattr__(self, k):
        return _Any()

    def __call__(self, *a, **k):
        return _Any()


def ensure_root():
    """The drivers import ROOT at load. Use the real PyROOT when it imports; only when it does not, install the
    stand-in test_rdx uses (rdx/test_rdx.py ensure_root), so a stand-in never shadows a real PyROOT."""
    if "ROOT" in sys.modules:
        return
    try:
        importlib.import_module("ROOT")
    except ImportError:
        stand_in = types.ModuleType("ROOT")
        stand_in.__getattr__ = lambda k: _Any()
        stand_in.RDX_STAND_IN = True
        sys.modules["ROOT"] = stand_in


class Captured(Exception):
    """Raised by the extraction stand-in: main() stops there, before writing any ROOT output."""

    def __init__(self, unfold, completeness):
        super().__init__("captured")
        self.unfold, self.completeness = np.array(unfold, copy=True), np.array(completeness, copy=True)


class _Tree:
    def GetListOfBranches(self):
        return self

    def FindObject(self, br):
        return True

    def GetName(self):
        return "synthetic"


class _File:
    def IsZombie(self):
        return False

    def Get(self, key):
        return None if key == "hasTruthOnlyMisses" else _Tree()


@contextlib.contextmanager
def module_entry(name: str, value):
    """Replace ONE sys.modules entry and restore only that entry."""
    missing = object()
    prev = sys.modules.get(name, missing)
    sys.modules[name] = value
    try:
        yield
    finally:
        if prev is missing:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = prev


def synthetic_world(edges, seed=20261212, n_sig=6000, n_miss=1500, n_data=4000, n_bkg=600):
    """Signal MC (truth + smeared reco), a truth denominator holding every truth-pass event plus misses (so c < 1
    and varies by cell), data and background, all inside the analysis window. Every column is float64."""
    rng = np.random.default_rng(seed)

    def cols(n):
        return [rng.uniform(e[0], e[-1] - 1e-9 * (e[-1] - e[0]), n) for e in edges]
    truth = cols(n_sig)
    reco = [np.clip(c * (1 + 0.05 * rng.standard_normal(n_sig)), e[0], e[-1] - 1e-9 * (e[-1] - e[0]))
            for c, e in zip(truth, edges)]
    pass_truth = rng.random(n_sig) < 0.9
    pass_reco = rng.random(n_sig) < 0.8
    w = rng.uniform(0.5, 1.5, n_sig)
    sig = {"truth_pt": truth[0], "truth_pz": truth[1], "truth_extras": truth[2:],
           "reco_pt": reco[0], "reco_pz": reco[1], "reco_extras": reco[2:],
           "pass_truth": pass_truth, "pass_reco": pass_reco, "w_truth": w, "w_reco": w.copy()}
    miss = cols(n_miss)
    td = {"pt": np.concatenate([truth[0][pass_truth], miss[0]]),
          "pz": np.concatenate([truth[1][pass_truth], miss[1]]),
          "extras": [np.concatenate([t[pass_truth], x]) for t, x in zip(truth[2:], miss[2:])],
          "w": np.concatenate([w[pass_truth], rng.uniform(0.5, 1.5, n_miss)])}
    data = cols(n_data)
    bkg = cols(n_bkg)
    return {"sig": sig, "td": td, "data": data, "bkg": bkg, "bkg_w": rng.uniform(0.01, 0.05, n_bkg),
            "push": np.random.default_rng(seed + 1).uniform(0.7, 1.3, int(pass_truth.sum()))}


def fresh(world):
    """main() rebinds and pops in its inputs: hand it copies."""
    s = world["sig"]
    sig = {k: ([np.array(a, copy=True) for a in v] if isinstance(v, list) else np.array(v, copy=True))
           for k, v in s.items()}
    td = {k: ([np.array(a, copy=True) for a in v] if isinstance(v, list) else np.array(v, copy=True))
          for k, v in world["td"].items()}
    return sig, td


class UnfoldNd(unittest.TestCase):
    """nd-unfolding/unfold_nd_omnifold_unbinned.py --bootstrap-seed (:1059-1071 resamples; :1155 the numerator)."""

    @classmethod
    def setUpClass(cls):
        ensure_root()
        cls.UND = importlib.import_module("unfold_nd_omnifold_unbinned")
        cls.tmp = Path(tempfile.mkdtemp(prefix="ki113-d01-und-"))
        cls.omnifile = cls.tmp / "synthetic.root"
        cls.omnifile.write_bytes(b"")                   # main() stats it (epm.eavail_pion_for's mtime argument)
        cls.axes = "eavail"
        cls.edges = [list(cls.UND.u2d.PT_EDGES), list(cls.UND.u2d.PZ_EDGES),
                     list(cls.UND.EXTRA_AXES["eavail"]["edges"])]
        cls.world = synthetic_world(cls.edges)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_main(self, extra: tuple = ()) -> Captured:
        UND, wd = self.UND, self.world
        sig, td = fresh(wd)
        data, bkg = wd["data"], wd["bkg"]
        fake_ohf = types.SimpleNamespace(omnifold=lambda *a, **k: (None, np.array(wd["push"], copy=True)))
        fake_pkg = types.ModuleType("omnifold")
        fake_pkg.OmniFold_helper_functions = fake_ohf

        def extract(unfold, completeness, *a, **k):
            raise Captured(unfold, completeness)
        argv = ["unfold_nd_omnifold_unbinned.py", "--omnifile", str(self.omnifile), "--out", str(self.tmp / "o.root"),
                "--axes", self.axes, *extra]
        with contextlib.ExitStack() as st:
            st.enter_context(mock.patch.object(sys, "argv", argv))
            st.enter_context(mock.patch.object(UND.ROOT, "TFile", types.SimpleNamespace(Open=lambda *a, **k: _File()),
                                               create=True))
            st.enter_context(mock.patch.object(UND.u2d, "get_pot_scales", lambda f: (1.0e20, 1.0e21, 0.1)))
            st.enter_context(mock.patch.object(UND.u2d, "load_flux_bins",
                                               lambda *a, **k: (np.full(len(self.edges[0]) - 1, 1.0e-8), None)))
            st.enter_context(mock.patch.object(UND.epm, "eavail_pion_for", lambda *a, **k: None))
            st.enter_context(mock.patch.object(UND, "collect_data_nd",
                                               lambda *a, **k: (data[0].copy(), data[1].copy(), [c.copy() for c in data[2:]])))
            st.enter_context(mock.patch.object(UND, "collect_bkg_nd",
                                               lambda *a, **k: (bkg[0].copy(), bkg[1].copy(), [c.copy() for c in bkg[2:]],
                                                                wd["bkg_w"].copy())))
            st.enter_context(mock.patch.object(UND, "collect_signal_nd", lambda *a, **k: sig))
            st.enter_context(mock.patch.object(UND, "collect_truth_denom_nd", lambda *a, **k: td))
            st.enter_context(mock.patch.object(UND, "extract_cross_section_nd", extract))
            st.enter_context(module_entry("omnifold", fake_pkg))
            with self.assertRaises(Captured) as cm:
                UND.main()
        return cm.exception

    def expected(self, w_truth_numerator, w_truth_unfold):
        UND, sig, td = self.UND, self.world["sig"], self.world["td"]
        m = sig["pass_truth"]
        tcols = [sig["truth_pt"][m], sig["truth_pz"][m]] + [e[m] for e in sig["truth_extras"]]
        of_in, _ = UND.histnd(tcols, w_truth_numerator[m], self.edges)
        dn, _ = UND.histnd([td["pt"], td["pz"]] + td["extras"], td["w"], self.edges)
        c = np.zeros_like(of_in)
        c[dn > 0] = of_in[dn > 0] / dn[dn > 0]
        unf, _ = UND.histnd(tcols, self.world["push"] * w_truth_unfold[m], self.edges)
        return c, unf

    def resampled(self, b: int) -> np.ndarray:
        w = self.world["sig"]["w_truth"]
        return w * np.random.default_rng(b + 10_000_000).poisson(1.0, w.shape[0]).astype(float)

    def test_replica_uses_the_central_completeness(self):
        w = self.world["sig"]["w_truth"]
        for b in (1, 7):
            with self.subTest(b=b):
                got = self.run_main(("--bootstrap-seed", str(b)))
                wb = self.resampled(b)
                c, unf = self.expected(w, wb)
                c_b, _ = self.expected(wb, wb)
                self.assertGreater(np.max(np.abs(c - c_b)), 0, "the fixture cannot tell c from c_b")
                np.testing.assert_array_equal(got.completeness, c)
                np.testing.assert_array_equal(got.unfold, unf)      # the training side still uses the replica

    def test_a_central_run_is_unchanged(self):
        w = self.world["sig"]["w_truth"]
        got = self.run_main()
        c, unf = self.expected(w, w)
        np.testing.assert_array_equal(got.completeness, c)
        np.testing.assert_array_equal(got.unfold, unf)


class Unfold3d(unittest.TestCase):
    """3d-unfolding/unfold_3d_omnifold_unbinned.py --bootstrap-seed (:568-577 resamples; :640 the numerator)."""

    @classmethod
    def setUpClass(cls):
        ensure_root()
        d3 = str(ND.parent / "3d-unfolding")
        if d3 not in sys.path:
            sys.path.insert(0, d3)
        cls.U3 = importlib.import_module("unfold_3d_omnifold_unbinned")
        cls.tmp = Path(tempfile.mkdtemp(prefix="ki113-d01-u3-"))
        cls.omnifile = cls.tmp / "synthetic.root"
        cls.omnifile.write_bytes(b"")
        cls.edges = [list(cls.U3.PT_EDGES), list(cls.U3.PZ_EDGES), list(cls.U3.EAVAIL_EDGES)]
        cls.world = synthetic_world(cls.edges, seed=20261213)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_main(self, extra: tuple = ()) -> Captured:
        U3, wd = self.U3, self.world
        s, t = fresh(wd)
        sig = {"truth_pt": s["truth_pt"], "truth_pz": s["truth_pz"], "truth_ea": s["truth_extras"][0],
               "reco_pt": s["reco_pt"], "reco_pz": s["reco_pz"], "reco_ea": s["reco_extras"][0],
               "pass_truth": s["pass_truth"], "pass_reco": s["pass_reco"], "w_truth": s["w_truth"], "w_reco": s["w_reco"]}
        td = {"truth_pt": t["pt"], "truth_pz": t["pz"], "truth_ea": t["extras"][0], "w_truth": t["w"]}
        data, bkg = wd["data"], wd["bkg"]
        fake_ohf = types.SimpleNamespace(omnifold=lambda *a, **k: (None, np.array(wd["push"], copy=True)))
        fake_pkg = types.ModuleType("omnifold")
        fake_pkg.OmniFold_helper_functions = fake_ohf

        def extract(unfold, completeness, *a, **k):
            raise Captured(unfold, completeness)
        argv = ["unfold_3d_omnifold_unbinned.py", "--omnifile", str(self.omnifile), "--out", str(self.tmp / "o.root"),
                *extra]
        with contextlib.ExitStack() as st:
            st.enter_context(mock.patch.object(sys, "argv", argv))
            st.enter_context(mock.patch.object(U3.ROOT, "TFile", types.SimpleNamespace(Open=lambda *a, **k: _File()),
                                               create=True))
            st.enter_context(mock.patch.object(U3.u2d, "get_pot_scales", lambda f: (1.0e20, 1.0e21, 0.1)))
            st.enter_context(mock.patch.object(U3.u2d, "load_flux_bins",
                                               lambda *a, **k: (np.full(len(self.edges[0]) - 1, 1.0e-8), None)))
            st.enter_context(mock.patch.object(U3, "collect_data_3d",
                                               lambda *a, **k: (data[0].copy(), data[1].copy(), data[2].copy())))
            st.enter_context(mock.patch.object(U3, "collect_bkg_3d",
                                               lambda *a, **k: (bkg[0].copy(), bkg[1].copy(), bkg[2].copy(),
                                                                wd["bkg_w"].copy())))
            st.enter_context(mock.patch.object(U3, "collect_signal_3d", lambda *a, **k: sig))
            st.enter_context(mock.patch.object(U3, "collect_truth_denom_3d", lambda *a, **k: td))
            st.enter_context(mock.patch.object(U3, "extract_cross_section_3d", extract))
            st.enter_context(module_entry("omnifold", fake_pkg))
            with self.assertRaises(Captured) as cm:
                U3.main()
        return cm.exception

    def expected(self, w_truth_numerator, w_truth_unfold):
        U3, s, t = self.U3, self.world["sig"], self.world["td"]
        m = s["pass_truth"]
        tc = (s["truth_pt"][m], s["truth_pz"][m], s["truth_extras"][0][m])
        e = self.edges
        of_in, _ = U3.hist3d(*tc, w_truth_numerator[m], *e)
        dn, _ = U3.hist3d(t["pt"], t["pz"], t["extras"][0], t["w"], *e)
        c = np.zeros_like(of_in)
        c[dn > 0] = of_in[dn > 0] / dn[dn > 0]
        unf, _ = U3.hist3d(*tc, self.world["push"] * w_truth_unfold[m], *e)
        return c, unf

    def resampled(self, b: int) -> np.ndarray:
        w = self.world["sig"]["w_truth"]
        return w * np.random.default_rng(b + 10_000_000).poisson(1.0, w.shape[0]).astype(float)

    def test_replica_uses_the_central_completeness(self):
        w = self.world["sig"]["w_truth"]
        for b in (1, 7):
            with self.subTest(b=b):
                got = self.run_main(("--bootstrap-seed", str(b)))
                wb = self.resampled(b)
                c, unf = self.expected(w, wb)
                c_b, _ = self.expected(wb, wb)
                self.assertGreater(np.max(np.abs(c - c_b)), 0, "the fixture cannot tell c from c_b")
                np.testing.assert_array_equal(got.completeness, c)
                np.testing.assert_array_equal(got.unfold, unf)

    def test_a_central_run_is_unchanged(self):
        w = self.world["sig"]["w_truth"]
        got = self.run_main()
        c, unf = self.expected(w, w)
        np.testing.assert_array_equal(got.completeness, c)
        np.testing.assert_array_equal(got.unfold, unf)


if __name__ == "__main__":
    unittest.main()
