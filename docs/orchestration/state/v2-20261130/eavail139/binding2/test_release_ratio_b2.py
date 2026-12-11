"""eavail139_release_ratio.py (the release check of a WITHHELD MINOS band, read-only) on synthetic omnifiles and npz.

It must: count nothing before the reproduction gate holds; require positional row alignment; count w_truth for the
lateral AND the CV; check the ratio on EVERY row directly, bounds inclusive; reproduce the pinned extremes; count the
product's w_truth; print ONE stdout JSON object per call; exit 0 PASS, 3 FAIL (report written), 2 refused (no report).

    python3 -B test_release_ratio_b2.py
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eavail139_cexact as cx  # noqa: E402
import eavail139_release_ratio as rr  # noqa: E402

try:
    import uproot
except ImportError:                                  # the binding's local venv has it; skip loudly elsewhere
    uproot = None

N = 400


def strict(c):
    raise ValueError(f"non-standard JSON constant {c}")


@unittest.skipIf(uproot is None, "uproot is not installed")
class ReleaseRatio(unittest.TestCase):
    def setUp(self):
        self._open = cx.open_noatime
        cx.open_noatime = lambda p: open(p, "rb")   # macOS: no O_NOATIME (the job runs cexact's real opener)
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        rng = np.random.default_rng(7)
        self.base = {k: rng.uniform(0.5, 2.0, N) for k in cx.TUPLE}
        self.base["MC_npip"] = rng.integers(0, 3, N).astype(np.int32)
        self.base["MC_q3"][5] = np.nan                       # NaN rows in a non-weight column must still align
        self.cv = self.path("cv.root")
        self.write(self.cv, self.base)
        f = np.ones(N)
        f[::3] = rng.uniform(0.95, 1.04, len(f[::3]))
        self.lat_cols = dict(self.base, w_truth=self.base["w_truth"] * f)
        self.lat = self.path("lat.root")
        self.write(self.lat, self.lat_cols)
        self.npz = self.path("lat_v2.npz")
        np.savez(self.npz, w_truth=rng.uniform(0.1, 3.0, 50), other=np.zeros(3))
        self.stdout = []

    def tearDown(self):
        cx.open_noatime = self._open
        self.tmp.cleanup()

    def path(self, name):
        return os.path.join(self.d, name)

    @staticmethod
    def write(path, cols, trees=None):
        with uproot.recreate(path) as f:
            for t in cx.TREES:
                f[t] = (trees or {}).get(t, cols)

    @staticmethod
    def sha(p):
        return hashlib.sha256(open(p, "rb").read()).hexdigest()

    def pins(self, cv_cols, lat_cols, lat_trees=None):
        out = []
        for t in cx.TREES:
            for role, cols in (("cv", cv_cols), ("lateral", (lat_trees or {}).get(t, lat_cols))):
                d = cx.multiset_digest(cx.canonical_rows([np.asarray(cols[k]) for k in cx.TUPLE]))
                out += ["--expect-digest", t, role, d["sha256"], str(d["rows"])]
        return out

    def ext(self, cv_cols, lat_cols):
        wc, wl = np.asarray(cv_cols["w_truth"], float), np.asarray(lat_cols["w_truth"], float)
        diff = wc != wl
        r = wl[diff] / wc[diff]
        return [f"{r.min():.5f}", f"{r.max():.5f}"]

    def run_tool(self, lat=None, lat_cols=None, pins=None, ext=None, npz=None, npz_sha=None, out="r.json",
                 extra=(), lat_trees=None):
        lat = lat or self.lat
        lat_cols = lat_cols or self.lat_cols
        argv = ["--cv", self.cv, "--cv-sha256", self.sha(self.cv), "--lateral", lat,
                "--npz", npz or self.npz, "--npz-sha256", npz_sha or self.sha(npz or self.npz),
                *(pins if pins is not None else self.pins(self.base, lat_cols, lat_trees)),
                "--expect-extremes", *(ext or self.ext(self.base, lat_cols)), "--out", self.path(out), *extra]
        so = io.StringIO()
        with contextlib.redirect_stdout(so), contextlib.redirect_stderr(io.StringIO()):
            rc = rr.main(argv)
        lines = so.getvalue().splitlines()
        self.assertEqual(len(lines), 1, lines)
        self.stdout = json.loads(lines[0])
        self.assertIsInstance(self.stdout, dict)
        rep = None
        if rc in (0, 3):
            rep = json.loads(open(self.path(out)).read(), parse_constant=strict)
        return rc, rep

    def variant(self, name, cv_w=None, lat_w=None):
        """A new (cv, lateral) pair whose w_truth columns are replaced; the CV path is rewritten in place."""
        cvc = dict(self.base, w_truth=np.asarray(cv_w if cv_w is not None else self.base["w_truth"], float))
        latc = dict(self.base, w_truth=np.asarray(lat_w if lat_w is not None else cvc["w_truth"], float))
        self.base = cvc
        self.write(self.cv, cvc)
        p = self.path(name)
        self.write(p, latc)
        return p, latc

    # ---------------------------------------------------------------------------------------------------- PASS
    def test_a_band_that_meets_every_criterion_passes(self):
        rc, rep = self.run_tool()
        self.assertEqual(rc, 0, rep and rep["fails"])
        self.assertEqual((rep["verdict"], self.stdout["verdict"]), ("PASS", "PASS"))
        self.assertIsInstance(self.stdout["atime_changed"], list)   # the shim's plain open moves atime on macOS
        self.assertTrue(rep["reproduced"])
        for t in cx.TREES:
            tr = rep["trees"][t]
            self.assertTrue(tr["aligned"])
            self.assertEqual(tr["alignment"]["rows_equal_in_all_of_them"], N)
            for role in ("cv", "lateral"):
                self.assertEqual(tr["w_truth"][role]["positive"], N)
                self.assertEqual(tr["w_truth"][role]["rows"], N)
            ra = tr["ratio"]
            self.assertEqual((ra["rows"], ra["finite"], ra["inside_bounds"]), (N, N, N))
            self.assertEqual(ra["rows_differing"], len(range(0, N, 3)))
            self.assertEqual(ra["differing_rows_rounded_5"], self.ext(self.base, self.lat_cols))
        self.assertEqual(rep["npz_w_truth"]["positive"], 50)
        self.assertEqual(sorted(r["path"] for r in rep["reads"]), sorted([self.cv, self.lat, self.npz]))
        self.assertEqual(rep["bounds"], [0.9, 1.1])

    def test_the_bounds_are_inclusive(self):
        cv_w = np.ones(N)
        lat_w = np.ones(N); lat_w[0] = 0.9; lat_w[1] = 1.1
        p, latc = self.variant("edge.root", cv_w, lat_w)
        rc, rep = self.run_tool(lat=p, lat_cols=latc)
        self.assertEqual(rc, 0, rep["fails"])
        self.assertEqual(rep["trees"]["mc_signal_reco"]["ratio"]["differing_rows_rounded_5"], ["0.90000", "1.10000"])

    # -------------------------------------------------------------------------------------- the reproduction gate
    def test_a_digest_that_does_not_reproduce_fails_before_any_count(self):
        pins = self.pins(self.base, self.lat_cols)
        i = pins.index("lateral") + 1
        pins[i] = "0" * 64
        rc, rep = self.run_tool(pins=pins)
        self.assertEqual(rc, 3)
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertFalse(rep["reproduced"])
        self.assertEqual(rep["trees"], {})                 # nothing counted before the gate
        self.assertIsNone(rep["npz_w_truth"])             # read r1: the product is neither read nor counted
        self.assertNotIn(str(self.npz), [r["path"] for r in rep["reads"]])
        self.assertTrue(any(f.startswith("reproduction:") for f in rep["fails"]))
        rc, rep = self.run_tool(pins=pins, npz_sha="0" * 64, out="gate2.json")   # its pin is never reached either
        self.assertEqual((rc, rep["npz_w_truth"]), (3, None))

    def test_a_row_count_pin_is_part_of_the_gate(self):
        pins = self.pins(self.base, self.lat_cols)
        pins[pins.index("cv") + 2] = str(N + 1)
        rc, rep = self.run_tool(pins=pins)
        self.assertEqual((rc, rep["reproduced"]), (3, False))

    # ----------------------------------------------------------------------------------------- row alignment
    def test_rows_exchanged_in_a_non_weight_column_fail_alignment(self):
        sw = dict(self.lat_cols)
        q = sw["MC_pz"].copy(); q[[10, 20]] = q[[20, 10]]; sw["MC_pz"] = q
        p = self.path("swap.root"); self.write(p, sw)
        rc, rep = self.run_tool(lat=p, lat_cols=sw)
        self.assertEqual(rc, 3)
        self.assertFalse(rep["trees"]["mc_signal_reco"]["aligned"])
        self.assertEqual(rep["trees"]["mc_signal_reco"]["alignment"]["rows_equal_in_all_of_them"], N - 2)
        for k in ("w_truth", "ratio"):                    # read r1: no count or ratio on misaligned rows
            self.assertNotIn(k, rep["trees"]["mc_signal_reco"])

    def test_a_shape_difference_fails_alignment(self):
        short = {k: v[:-1] for k, v in self.lat_cols.items()}
        p = self.path("short.root"); self.write(p, short)
        rc, rep = self.run_tool(lat=p, lat_cols=short, ext=["0.95000", "1.04000"])
        self.assertEqual(rc, 3)
        self.assertFalse(rep["trees"]["mc_truth_denom"]["aligned"])

    def test_only_one_tree_misaligned_still_fails(self):
        sw = dict(self.lat_cols)
        q = sw["MC"].copy(); q[[1, 2]] = q[[2, 1]]; sw["MC"] = q
        p = self.path("onetree.root")
        self.write(p, self.lat_cols, trees={"mc_truth_denom": sw})
        rc, rep = self.run_tool(lat=p, lat_trees={"mc_truth_denom": sw})
        self.assertEqual(rc, 3)
        self.assertTrue(rep["trees"]["mc_signal_reco"]["aligned"])
        self.assertFalse(rep["trees"]["mc_truth_denom"]["aligned"])

    # ------------------------------------------------------------------------------- weights and the ratio
    def check_fail(self, name, cv_w, lat_w, why):
        p, latc = self.variant(name, cv_w, lat_w)
        ext = ["0.95000", "1.04000"]                        # extremes are not the point here
        rc, rep = self.run_tool(lat=p, lat_cols=latc, ext=ext, out=name + ".json")
        self.assertEqual(rc, 3, name)
        self.assertTrue(any(why in f for f in rep["fails"]), (name, rep["fails"]))
        return rep

    def test_a_zero_cv_weight_fails(self):
        cv = np.ones(N); cv[4] = 0.0
        rep = self.check_fail("z.root", cv, np.ones(N), "cv w_truth is not finite and positive")
        self.assertEqual(rep["trees"]["mc_signal_reco"]["w_truth"]["cv"]["zero"], 1)
        self.assertEqual(rep["trees"]["mc_signal_reco"]["ratio"]["non_finite"], 1)   # 1/0 = inf, counted

    def test_both_negative_fails_although_the_ratio_is_one(self):
        cv = np.ones(N); cv[9] = -1.0
        lat = cv.copy()
        rep = self.check_fail("neg.root", cv, lat, "w_truth is not finite and positive")
        self.assertEqual(rep["trees"]["mc_signal_reco"]["w_truth"]["lateral"]["negative"], 1)
        self.assertEqual(rep["trees"]["mc_signal_reco"]["ratio"]["inside_bounds"], N)

    def test_a_nan_or_inf_weight_fails(self):
        for v, key in ((np.nan, "nan"), (np.inf, "posinf"), (-np.inf, "neginf")):
            with self.subTest(v=v):
                lat = np.ones(N); lat[2] = v
                rep = self.check_fail(f"{key}.root", np.ones(N), lat, "lateral w_truth is not finite and positive")
                self.assertEqual(rep["trees"]["mc_signal_reco"]["w_truth"]["lateral"][key], 1)

    def test_a_ratio_outside_the_bounds_fails(self):
        for v in (0.8999, 1.1001):
            with self.subTest(v=v):
                lat = np.ones(N); lat[3] = v
                rep = self.check_fail(f"out{v}.root", np.ones(N), lat, "ratio finite")
                self.assertEqual(rep["trees"]["mc_signal_reco"]["ratio"]["outside_bounds"], 1)

    def test_an_overflowing_ratio_of_finite_positive_weights_fails(self):
        cv = np.ones(N); cv[6] = 1e-300
        lat = np.ones(N); lat[6] = 1e300
        rep = self.check_fail("ovf.root", cv, lat, "ratio finite")
        r = rep["trees"]["mc_signal_reco"]
        self.assertEqual((r["w_truth"]["cv"]["positive"], r["w_truth"]["lateral"]["positive"]), (N, N))
        self.assertEqual(r["ratio"]["non_finite"], 1)

    def test_extremes_that_do_not_reproduce_fail(self):
        e = self.ext(self.base, self.lat_cols)
        for bad in ([e[0], "9.99999"], ["0.00001", e[1]]):
            with self.subTest(bad=bad):
                out = f"e{bad[0]}.json"
                rc, rep = self.run_tool(ext=bad, out=out)
                self.assertEqual(rc, 3)
                self.assertTrue(any("extremes" in f for f in rep["fails"]), rep["fails"])

    # ------------------------------------------------------------------------------------------- the product
    def test_a_product_weight_that_is_not_finite_and_positive_fails(self):
        for v in (0.0, -1.0, np.nan, np.inf):
            with self.subTest(v=v):
                p = self.path(f"bad{v}.npz")
                w = np.ones(10); w[0] = v
                np.savez(p, w_truth=w)
                rc, rep = self.run_tool(npz=p, out=f"n{v}.json")
                self.assertEqual(rc, 3)
                self.assertTrue(any(f.startswith("npz:") for f in rep["fails"]), rep["fails"])

    def test_product_refusals(self):
        rc, rep = self.run_tool(npz_sha="0" * 64)
        self.assertEqual((rc, rep), (2, None))
        self.assertIn("refused", self.stdout)
        p = self.path("now.npz"); np.savez(p, other=np.ones(3))
        rc, rep = self.run_tool(npz=p, out="now.json")
        self.assertEqual((rc, rep), (2, None))
        for name, arr in (("cplx", np.array([1 + np.nan * 1j, 2 + np.inf * 1j])), ("bool", np.ones(3, bool))):
            with self.subTest(dtype=name):                # read r1: a non-real array is never cast into weights
                p = self.path(f"{name}.npz"); np.savez(p, w_truth=arr)
                rc, rep = self.run_tool(npz=p, out=f"{name}.json")
                self.assertEqual((rc, rep), (2, None))
                self.assertIn("is not real numeric", self.stdout["refused"])

    # ---------------------------------------------------------------------------------------------- refusals
    def test_refusals_write_no_report(self):
        good = self.pins(self.base, self.lat_cols)
        cases = {
            "cv_pin": dict(extra=()),
            "three_digests": dict(pins=good[:-5]),
            "repeated_digest": dict(pins=good[:-5] + good[:5]),
            "bad_role": dict(pins=[x if x != "lateral" else "lat" for x in good]),
            "bad_rows": dict(pins=[x if x != str(N) else "4o0" for x in good]),
            "four_decimals": dict(ext=["0.9500", "1.0400"]),
            "same_path": dict(lat=self.cv),
        }
        for name, kw in cases.items():
            with self.subTest(name=name):
                out = f"ref-{name}.json"
                if name == "cv_pin":
                    so = io.StringIO()
                    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(io.StringIO()):
                        rc = rr.main(["--cv", self.cv, "--cv-sha256", "0" * 64, "--lateral", self.lat, "--npz",
                                      self.npz, "--npz-sha256", self.sha(self.npz), *good, "--expect-extremes",
                                      *self.ext(self.base, self.lat_cols), "--out", self.path(out)])
                    self.assertEqual(rc, 2)
                    self.assertIn("refused", json.loads(so.getvalue()))
                else:
                    rc, rep = self.run_tool(out=out, **kw)
                    self.assertEqual((rc, rep), (2, None), name)
                self.assertFalse(os.path.exists(self.path(out)))

    def test_an_existing_report_is_never_overwritten(self):
        open(self.path("r.json"), "w").write("keep")
        rc, _ = self.run_tool()
        self.assertEqual(rc, 2)
        self.assertEqual(open(self.path("r.json")).read(), "keep")

    def test_the_report_is_strict_json_with_a_nan_weight(self):
        lat = np.ones(N); lat[2] = np.nan
        p, latc = self.variant("strict.root", np.ones(N), lat)
        rc, rep = self.run_tool(lat=p, lat_cols=latc, ext=["0.95000", "1.04000"])   # parsed with parse_constant
        self.assertEqual(rc, 3)


if __name__ == "__main__":
    unittest.main()
