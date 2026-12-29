"""mk_comparison.py and compare.py on made-up readouts. python3 test_comparison.py"""
import contextlib, copy, io, json, sys, tempfile, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare, mk_comparison as mk  # noqa: E402

FINE = {"pt": [0, .07, 4.5], "pz": [1.5, 5, 60], "eavail": [0, .4, 100], "q3": [0, .8, 100], "W": [0, 1.4, 100]}


def made(n, r):
    """Sources whose matrices add up to a total."""
    m = {}
    for k in mk.SOURCE:
        a = r.normal(size=(n, n + 2)) * 1e-41
        m[k] = a @ a.T
    return m, sum(m.values())


class Test(unittest.TestCase):
    def setUp(self):
        r = np.random.default_rng(3)
        self.npz, self.views, self.m = {}, {}, {}
        for view, n in zip(mk.VIEWS, (6, 14, 4, 1, 3, 3, 3, 5, 6)):
            m, V = made(n, r)
            f = r.uniform(1, 2, n) * 1e-39
            cells = np.arange(n) + (view == "J-Eav-q3")                    # not every bin of the grid is ours
            self.m[view] = m
            self.npz |= {f"{view}/f": f, f"{view}/V": V, f"{view}/cells": cells}
            self.views[view] = {"f_B": f.tolist(), "cells": cells.tolist(), "sigma_by_block": {k: np.sqrt(np.diag(x)).tolist() for k, x in m.items()} | {"seed": [0.] * n}}
        m, V = made(16, r)
        f = r.uniform(1, 2, 16) * 1e-39
        self.m["sixteen"], self.npz["f16"], self.npz["C16_total"] = m, f, V
        self.s1 = {"relative_sigma": {k: (np.sqrt(np.diag(m[k])) / f).tolist() for k in ("stat", "flux", "interaction", "detector", "lateral", "normalization", "C_model")}
                   | {"seed": [0.] * 16, "C_e": [1.] * 16, "C_total": [1.] * 16}}
        d, c, p = m["inflation"], m["C_resp"], m["C_PL5D"]
        self.block = {"f": f, "DeltaC_e": d, "C_resp_plus_DeltaC_e": c + d, "C_resp_plus_C_PL5D_plus_DeltaC_e": c + p + d, "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e": V}

    def files(self):
        return mk.make(self.npz, self.views, self.s1, self.block, FINE)

    def without(self):
        """The same readouts without the scaling, as the second set of files holds them."""
        was = copy.deepcopy((self.npz, self.views, self.block))
        for view in mk.VIEWS:
            self.npz[f"{view}/V"] = self.npz[f"{view}/V"] - self.m[view]["inflation"]
            self.views[view]["sigma_by_block"]["inflation"] = [0.] * len(self.views[view]["f_B"])
        d = self.m["sixteen"]["inflation"]
        self.npz["C16_total"] = self.npz["C16_total"] - d
        self.block |= {k: self.block[k] - d for k in self.block if k != "f"}
        self.block["DeltaC_e"] = 0 * d
        got = self.files()
        self.npz, self.views, self.block = was
        return got

    def test_the_two_sets_may_differ_by_the_scaling_alone(self):
        got = mk.both(self.files(), self.without())
        for name, view in {**{v[0]: k for k, v in mk.VIEWS.items()}, "sixteen": "sixteen"}.items():
            x = got[name][1]
            np.testing.assert_allclose(x["V_total"] - x["V_without_scaling"], self.m[view]["inflation"], rtol=1e-9, atol=1e-95)
        def refused(change):
            a, b = self.files(), self.without()
            change(a, b)
            with self.assertRaises(SystemExit):
                mk.both(a, b)
        refused(lambda a, b: b["W"][1].update(f=b["W"][1]["f"] * (1 + 1e-9)))
        refused(lambda a, b: b["W"][1].update(sigma_flux=b["W"][1]["sigma_flux"] * (1 + 1e-9)))
        refused(lambda a, b: b["W"][1].update(V_total=a["W"][1]["V_total"]))
        refused(lambda a, b: b.update(W=a["W"]))
        refused(lambda a, b: b.update(W=({"W": [0, 1, 100]}, b["W"][1])))

    def test_a_right_result_passes_and_a_wrong_one_fails(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        files = mk.both(self.files(), self.without())
        for name, view in {**{v[0]: k for k, v in mk.VIEWS.items()}, "sixteen": "sixteen"}.items():
            edges, ours = files[name]
            n = ours["bins"].max() + 2
            b = np.ix_(ours["bins"], ours["bins"])
            def result(replicas=2000, **change):
                z = {"f": np.full(n, np.nan), "names": np.array([f"stat_{i}" for i in range(replicas)] + ["central"])}
                z["f"][ours["bins"]] = ours["f"]
                for k, source in mk.SOURCE.items():
                    z["V_" + source] = np.full((n, n), np.nan); z["V_" + source][b] = self.m[view][k]
                for k in ("V_total", "V_without_scaling"):
                    z[k] = np.full((n, n), np.nan); z[k][b] = ours[k]
                for k, x in change.items():
                    z[k][(ours["bins"][-1],) * z[k].ndim] *= x
                np.savez(Path(t.name) / "mine.npz", **z)
                said = io.StringIO()
                np.savez(Path(t.name) / "ours.npz", **ours)
                with contextlib.redirect_stdout(said):
                    return compare.main([str(Path(t.name) / x) for x in ("mine.npz", "ours.npz")]), said.getvalue()
            self.assertEqual(result()[0], 0, name)
            for what in ("f", "V_total", "V_without_scaling", *("V_" + s for s in mk.SOURCE.values())):
                self.assertEqual(result(**{what: 1.01})[0], 1, (name, what))
                self.assertEqual(result(**{what: np.nan})[0], 1, (name, what))
            few = result(200, V_total=1.01, V_without_scaling=1.01, V_statistics=1.05)
            self.assertEqual(few[0], 0, name)
            self.assertEqual(few[1].count("not judged"), 3)
            self.assertTrue(few[1].endswith("the same as our result in what was judged\n") and result()[1].endswith("the same as our result\n"))
            self.assertEqual(result(200, V_flux=1.01)[0], 1, name)

    def test_edges(self):
        got = {k: v[0] for k, v in self.files().items()}
        self.assertEqual(got["pt_pz"], {"pt": mk.PT, "pz": FINE["pz"]})
        self.assertEqual((got["total"], got["sixteen"], got["eavail_W"]), ({"pt": [0.0, 4.5]}, None, {"eavail": FINE["eavail"], "W": FINE["W"]}))

    def test_readouts_that_disagree_are_refused(self):
        def bad(change):
            self.setUp(); change()
            with self.assertRaises(SystemExit):
                self.files()
        bad(lambda: self.npz.update({"P-pT/f": self.npz["P-pT/f"] * (1 + 1e-15)}) or self.npz["P-pT/f"].__imul__(1 + 1e-12))
        bad(lambda: self.views["P-q3"]["cells"].__setitem__(0, 9))
        bad(lambda: self.views["TOT"]["sigma_by_block"].update(flux=[1e-41]))
        bad(lambda: self.views["TOT"]["sigma_by_block"].update(seed=[1e-49]))
        bad(lambda: self.views["TOT"]["sigma_by_block"].update(other=[0.]))
        bad(lambda: self.s1["relative_sigma"].update(flux=[.1] * 16))
        bad(lambda: self.s1["relative_sigma"].pop("lateral"))
        bad(lambda: self.block.update(f=self.block["f"] * (1 + 1e-9)))
        bad(lambda: self.block.update(C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e=self.npz["C16_total"] * (1 + 1e-6)))
        self.setUp(); self.files()


if __name__ == "__main__":
    unittest.main()
