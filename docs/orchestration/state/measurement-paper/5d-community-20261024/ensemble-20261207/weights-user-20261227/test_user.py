"""The user's newbins.py: all tests of the packing folder's test_newbins.py on this program, and tests of what is new here.
python3 test_user.py (NDU as for those tests)"""
import contextlib, importlib.util, io, json, sys, tempfile, unittest
from pathlib import Path
try:
    import h5py  # noqa: F401
except ImportError:                                          # the hosted runner has none
    if __name__ == "__main__":
        class NoH5py(unittest.TestCase):
            def test_skipped(self):
                self.skipTest("h5py isn't installed here")
        unittest.main()
    raise unittest.SkipTest("h5py isn't installed here")
import numpy as np
HERE = Path(__file__).resolve().parent
PACK = HERE.parent / "weights-pack-20261227"
sys.path.insert(0, str(HERE))
import newbins  # noqa: E402  (before the packing folder's tests, which then take this one)

spec = importlib.util.spec_from_file_location("pack_tests", PACK / "test_newbins.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)
assert pack.newbins is newbins and Path(newbins.__file__).parent == HERE


class Old(pack.Test):
    def test_a_ratio_to_nothing_gets_a_warning(self):             # replaces the packing folder's: there the term keeps a number
        k = json.loads((self.p / "constants.json").read_text())
        with h5py.File(self.p / "factors.h5") as f:
            x = {s.decode(): np.array([2., 3., 0.]) * (1 + 1e-3 * i) for i, s in enumerate(f["names"][:])}
        whole = newbins.terms(x, k)
        self.assertTrue(all(np.isfinite(v).all() for v in whole.values()))
        for name, term in (("truth_PB", "run_periods"), ("tune_v1", "starting_shape")):
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                got = newbins.terms({**x, name: x[name] * [1, 0, 1]}, k)
            self.assertEqual(said.getvalue(), f"WARNING: bin 1 holds no simulated events of {name}: V_{term} and the totals are nan there\n")
            for t, v in got.items():
                lost = np.isnan(v)
                want = np.zeros((3, 3), bool)
                want[1, :] = want[:, 1] = t == term
                np.testing.assert_array_equal(lost, want, t)
                np.testing.assert_array_equal(v[~want], whole[t][~want], t)       # the other terms and bins stay as they were


class New(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        cls.p = Path(cls.t.name) / "package"
        pack.made_up.make(cls.p, seed=4)
        with h5py.File(cls.p / "events.h5") as f:
            cls.ev = {a: f[a][:] for a in (*newbins.AXES, "cell")}

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def go(self, *how, edges=None, numbers=None):
        t = Path(self.t.name)
        out = t / "r.npz"
        out.unlink(missing_ok=True)
        if edges is not None:
            (t / "b.json").write_text(json.dumps(edges))
            how = ("--edges", str(t / "b.json"), *how)
        if numbers is not None:
            np.save(t / "b.npy", numbers)
            how = ("--bin-numbers", str(t / "b.npy"), *how)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            newbins.main([str(self.p), *how, "--out", str(out), "--processes", "2"])
        with np.load(out, allow_pickle=False) as z:
            return dict(z), said.getvalue()

    def test_the_order_of_the_bins_and_the_edges(self):
        W, E = [0, 1.2, 1.8, 100], [0, .1, .5, .9, 100]
        a, said = self.go(edges={"W": W, "eavail": E})
        b, _ = self.go(edges={"eavail": E, "W": W})
        self.assertEqual(set(a), set(b))
        for k in a:
            np.testing.assert_array_equal(a[k], b[k], k)
        self.assertIn("12 bins in: eavail,W (in this order; the last one runs fastest)", said)
        self.assertEqual([k for k in a if k.startswith("edges_")], ["edges_eavail", "edges_W"])
        np.testing.assert_array_equal(a["edges_eavail"], E)
        np.testing.assert_array_equal(a["edges_W"], W)
        # bin (eavail 1, W 2) is number 1 * 3 + 2
        x = {k: v.astype(float) for k, v in self.ev.items()}
        here = (x["eavail"] >= .1) & (x["eavail"] < .5) & (x["W"] >= 1.8) & (x["cell"] >= 0)
        one, said = self.go("--quantity", "eavail,W", numbers=np.where(here, 0, -1))
        self.assertAlmostEqual(one["f"][0] / a["f"][5], 1, 12)
        self.assertNotIn("in this order", said)                      # the program can't know it
        self.assertFalse([k for k in one if k.startswith("edges_")])
        self.assertFalse([k for k in self.go("--sixteen")[0] if k.startswith("edges_")])

    def test_empty_bins_at_the_end(self):
        n = np.where(self.ev["cell"] >= 0, (self.ev["W"] > 1.2).astype(int) * 2, -1)          # bins 0 and 2; 1, 3 and 4 are empty
        few, said = self.go("--quantity", "W", numbers=n)
        self.assertIn("3 bins found: the highest bin number is 2.", said)
        self.assertEqual(few["f"].size, 3)
        all5, said = self.go("--quantity", "W", "--bins", "5", numbers=n)
        self.assertNotIn("bins found", said)
        self.assertEqual((all5["f"].size, all5["V_total"].shape), (5, (5, 5)))
        self.assertEqual([i for i, x in enumerate(all5["labels"]) if x == newbins.EMPTY], [1, 3, 4])
        for k in ("V_total", "V_without_scaling"):
            np.testing.assert_array_equal(all5[k][:3, :3], few[k])
            self.assertTrue(np.isnan(all5[k][3:]).all() and np.isnan(all5[k][:, 3:]).all())
        self.go("--quantity", "W", "--bins", "3", numbers=n)
        for bad in ("2", "0", "-1"):
            with self.assertRaises(SystemExit) as e:
                self.go("--quantity", "W", "--bins", bad, numbers=n)
            self.assertIn("the highest bin number is 2", str(e.exception))
        for how in ({"edges": {"W": [0, 100]}}, {}):
            with self.assertRaises(SystemExit) as e:
                self.go("--bins", "5", *([] if how else ["--sixteen"]), **how)
            self.assertIn("belong to --bin-numbers", str(e.exception))

    def test_a_stored_value_on_an_edge(self):
        """Stored values are single precision, edges double: 0.4 is stored a little above 0.4, and 0.7 a little below 0.7."""
        x = np.array([.4, .7, 1.25, 4.5], np.float32)
        self.assertEqual(newbins.bin_of(x, [0, .4, .7, 1.25, 4.5]).tolist(), [1, 1, 3, 3])


if __name__ == "__main__":
    unittest.main()
