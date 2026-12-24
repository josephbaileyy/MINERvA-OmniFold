"""Tests of features_139.py on made-up events. No event file is opened, and no unfolding of the real test is made.

LightGBM is replaced by a small additive model that looks at all five observables. In most tests the ten processes run one after another in this one."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features_139 as M  # noqa: E402

L, FITS = M.L, []
E = [np.array(L.FINE[a]) for a in L.AXES5]
W_RECORD = M.REPO / "docs/orchestration/state/v2-20261130/w-injection-139-result-20261224/result_139.json.txt"


class Small:
    """Two rounds of weighted means in bins of each observable."""

    def __init__(self, **kw):
        self.kw = kw

    def set_params(self, **kw):
        self.kw |= kw

    def get_params(self, deep=True):
        return dict(self.kw)

    def fit(self, X, y, sample_weight=None):
        FITS.append(dict(self.kw))
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, float)
        self.steps, at = [], np.full(len(y), np.average(y, weights=w))
        self.start = at[0]
        for k in (*range(5), *range(5)):
            e = np.unique(np.quantile(X[:, k], np.linspace(0, 1, 11)[1:-1]))
            b = np.searchsorted(e, X[:, k])
            m = np.bincount(b, w * (y - at), len(e) + 1) / np.maximum(np.bincount(b, w, len(e) + 1), 1e-300)
            self.steps.append((k, e, m))
            at = at + m[b]

    def predict(self, X):
        return self.start + sum(m[np.searchsorted(e, X[:, k])] for k, e, m in self.steps)

    def predict_proba(self, X):
        p = np.clip(self.predict(X), 0.02, 0.98)
        return np.stack([1 - p, p], 1)


LGBM = {"lightgbm": types.SimpleNamespace(LGBMClassifier=Small, LGBMRegressor=Small, __version__="made up")}


def events(n=9000):
    r = np.random.default_rng(3)
    gen = np.stack([r.gamma(3, 0.2, n), 1.5 + r.gamma(2, 2.2, n), r.exponential(0.5, n), r.gamma(2, 0.4, n), 1 + r.gamma(2, 0.3, n)], 1).astype("f4")
    reco = (gen * r.normal(1, 0.1, gen.shape)).astype("f4")
    reco[:, 0] = gen[:, 0] + r.normal(0, 0.06, n)
    gen[:30, 3:] = -9999                                                         # no true q3 or W
    gen[30:42, 1] = np.repeat([-0.5, 0.0], 6)                                      # true p_parallel at or below zero, reconstructed inside
    gen[42:47] = [0.07, 60, 0.2, 100, 1.4]                                         # on edges, also the last ones
    pr, pt = r.random(n) < 0.7, np.ones(n, bool)
    pr[:42] = True
    reco[~pr] = -9999
    fake = slice(50, 120)
    pt[fake], gen[fake], pr[fake], reco[fake] = False, -9999, True, [0.5, 4, 0.3, 0.6, 1.5]
    gen[110:120] = [0.4, 4, 0.3, 0.3, 1.23]                                        # values without a true event
    w = r.uniform(0.5, 1.5, n)
    selected = np.histogramdd(gen[pt], bins=E, weights=w[pt])[0]
    every = selected / r.uniform(0.4, 0.9, selected.shape)
    every[3] = np.where(r.random(every[3].shape) < 0.02, 0, every[3])              # a few bins without a completeness
    return {"MCgen": gen, "MCreco": reco, "measured": reco[pr], "measured_weights": np.ones(pr.sum()), "pass_reco": pr, "pass_truth": pt, "w_truth": w, "w_reco": w * r.uniform(0.9, 1.1, n),
            "denom_nd": every, "flux": np.full(14, 3e-4), "data_pot": 1e21, "n_nucleons": 3e30, "nedges": 5, "axes": np.array(L.AXES5[2:], dtype=object), **{f"edges_{i}": e for i, e in enumerate(E)}}


class Case(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d, self.ev, FITS[:] = Path(td.name), events(), []
        self.npz, self.bkg, self.ratio, self.out = (self.d / x for x in ("in.npz", "bkg.npz", "tune_v1.json", "out"))
        self.ratio.write_text(json.dumps({"schema": "pvl-ratio/1", "axes": list(L.AXES5), "r": [1.0] * 65856}))
        self.start = []
        for p in (mock.patch.dict(sys.modules, LGBM), mock.patch.object(M, "THREADS", 1), mock.patch.object(M, "SETTINGS", M.SETTINGS | {"num_threads": 1}),
                  mock.patch.object(M, "VERSIONS", {"python": sys.version.split()[0], "numpy": np.__version__, "lightgbm": "made up"}),
                  mock.patch.object(M, "side_by_side", self.one_by_one), mock.patch.object(M.os, "sched_getaffinity", lambda _: set(range(4))),
                  self.fresh()):
            p.start()
            self.addCleanup(p.stop)
        self.save()

    @staticmethod
    def fresh():
        """s5e_candidate.install changes s5n_pseudo for the rest of a process. Undone after each step, because in the job each one is a process of its own."""
        return mock.patch.multiple(M.s5n_pseudo, code_digests=M.s5n_pseudo.code_digests, refine_params=M.s5n_pseudo.refine_params)

    def save(self):
        np.savez(self.npz, **self.ev)
        np.savez(self.bkg, bkg_reco=self.ev["MCreco"][:5], bkg_w=np.ones(5), bkg_nd=np.zeros((14, 16, 7, 7, 6)), meta=json.dumps({"npz_sha256": L.sha256_path(self.npz)}))
        a, pt = self.ev["MCgen"], self.ev["pass_truth"]
        f = np.where(a[:, 4] == -9999, 1, 1 + 0.3 * np.exp(-((a[:, 4].astype(float) - 1.23) / 0.15) ** 2))
        n, t = (np.histogramdd(a[pt], bins=E, weights=(self.ev["w_truth"] * g)[pt])[0].sum((0, 1, 2, 3)) for g in (np.ones(len(f)), f))
        big = np.abs(t / n - 1) > np.sqrt(np.mean((t / n - 1) ** 2))
        for name, value in {"SHA": {k: L.sha256_path(getattr(self, k)) for k in ("npz", "bkg", "ratio")}, "W_SIZE": round(float(np.sqrt(np.mean((t / n - 1)[big] ** 2))), 6),
                            "W_BINS": np.flatnonzero(big).tolist()}.items():
            p = mock.patch.object(M, name, value)
            p.start()
            self.addCleanup(p.stop)

    def one_by_one(self, commands, out, cpus_each):
        self.start.append((list(commands), cpus_each))
        for label, c in commands.items():
            with open(out / f"{label}.log", "x") as log, contextlib.redirect_stdout(log), self.fresh():
                rc = M.main(c[3:])
            if rc:
                raise M.Stop(f"failed: {label}")

    def go(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = M.main(["run", *(x for k in ("npz", "bkg", "ratio", "out") for x in (f"--{k}", str(getattr(self, k))))])
        return rc, said.getvalue()

    def stopped(self, words, products):
        """The job stops with these words, has only these products, and no numbers."""
        rc, said = self.go()
        self.assertEqual(rc, 3, said)
        self.assertRegex(said, words)
        self.assertEqual(sorted(p.stem for p in self.out.glob("*.npz")), sorted(products))
        self.assertFalse((self.out / "numbers.json").exists())


ALL = ["pT", "pparallel", "Eavail", "q3", "W", "res005", "res010", "res030"]


class Whole(Case):
    def test_a_whole_run(self):
        rc, said = self.go()
        self.assertEqual(rc, 0, said)
        self.assertEqual(self.start, [(["control1", "control2"], 1), ([f"check_{n}" for n in ALL], 0), (ALL[:4], 1), (ALL[4:], 1)])
        self.assertEqual(len(FITS), 10 * 15)
        self.assertEqual({json.dumps(k, sort_keys=True) for k in FITS}, {json.dumps(M.SETTINGS | {"verbose": -1}, sort_keys=True)})
        r, z = json.loads((self.out / "numbers.json").read_text()), {n: np.load(self.out / f"{n}.npz") for n in ("control2", *ALL)}
        self.assertEqual({n: L.sha256_path(self.out / f"{n}.npz") for n in ("control1", "control2", *ALL)}, r["products_sha256"])
        vol = np.einsum("i,j,k,l,m->ijklm", *(np.diff(e) for e in E))
        cells = np.array(json.loads((M.HERE / "muon_bins_205.json").read_text())["cells"])
        inside = np.isin(np.arange(224), cells).reshape(14, 16)
        cut = {"muon205": lambda x: x.sum((2, 3, 4)).ravel()[cells], "pT": lambda x: (x.sum((2, 3, 4)) * inside).sum(1), "pparallel": lambda x: (x.sum((2, 3, 4)) * inside).sum(0),
               "eavail": lambda x: x.sum((0, 1, 3, 4)), "q3": lambda x: x.sum((0, 1, 2, 4)), "W": lambda x: x.sum((0, 1, 2, 3)),
               "eavail_q3": lambda x: x.sum((0, 1, 4)), "eavail_W": lambda x: x.sum((0, 1, 3))}

        def of(n, what, s):
            return cut[s](z[n][what].reshape(vol.shape) * vol)
        for n, s in {"pT": "muon205", "pparallel": "muon205", "Eavail": "eavail", "q3": "q3", "W": "W"}.items():          # every number again, from the saved cross sections
            got, true, nominal, have = of(n, "xsec_flat", s), of(n, "xtrue_flat", s), of("control2", "xtrue_flat", s), r["features"][n]
            ok = nominal > 0
            dev, res = true[ok] / nominal[ok] - 1, got[ok] / true[ok] - 1
            big = np.abs(dev) > np.sqrt(np.mean(dev ** 2))
            np.testing.assert_allclose([have["ratio"], have["median_absolute_residual"]], [np.sqrt(np.mean(res[big] ** 2) / np.mean(dev[big] ** 2)), np.median(np.abs(res))], rtol=1e-9)
            np.testing.assert_allclose(np.array(have["unfolded_over_true"], float)[ok], res + 1, rtol=1e-12)
            self.assertEqual(have["spectrum"], s)
            for k, v in have["largest_residual"].items():
                a, b = of(n, "xsec_flat", k), of(n, "xtrue_flat", k)
                x = a[b > 0] / b[b > 0] - 1
                self.assertAlmostEqual(v["value"], x[np.argmax(np.abs(x))], places=12)
                self.assertAlmostEqual((a / np.where(b > 0, b, 1) - 1)[v["bin"][0]], v["value"], places=12)
            self.assertEqual({k for k in have if k.startswith("residuals_")}, {"residuals_eavail_q3", "residuals_eavail_W"} if n in ("Eavail", "q3", "W") else set())
        a, b = of("q3", "xsec_flat", "eavail_q3"), of("q3", "xtrue_flat", "eavail_q3")
        np.testing.assert_allclose(np.array(r["features"]["q3"]["residuals_eavail_q3"], float), np.where(b > 0, a / np.where(b > 0, b, 1) - 1, np.nan), atol=1e-12)
        self.assertAlmostEqual(r["features"]["W"]["ratio_minus_W_test"], r["features"]["W"]["ratio"] - M.W_TEST_RATIO)
        for n in ("control2", *M.RESOLUTION):
            for key, other in (("residual", of(n, "xtrue_flat", "muon205")), ("shift", of("control2", "xsec_flat", "muon205"))):
                x = of(n, "xsec_flat", "muon205") / np.where(other > 0, other, np.nan) - 1
                self.assertAlmostEqual(r["resolution"][n][key]["median_absolute_muon205"], np.nanmedian(np.abs(x)), places=12)
                self.assertAlmostEqual(abs(r["resolution"][n][key]["largest"]["muon205"]["value"]), np.nanmax(np.abs(x)), places=12)
            np.testing.assert_array_equal(z[n]["xtrue_flat"], z["control2"]["xtrue_flat"])
        self.assertEqual(r["resolution"]["control2"]["shift"]["median_absolute_muon205"], 0)
        self.assertGreater(r["resolution"]["res030"]["shift"]["median_absolute_muon205"], r["resolution"]["res005"]["shift"]["median_absolute_muon205"])
        self.assertEqual(r["checks"]["pparallel"]["events_at_or_below_zero"], 12)
        e = self.ev
        data = e["pass_truth"] & e["pass_reco"] & np.all([(e["MCreco"][:, k] >= x[0]) & (e["MCreco"][:, k] < x[-1]) for k, x in enumerate(E)], axis=0)
        d = e["MCreco"][data, 0].astype(float) - e["MCgen"][data, 0]
        self.assertEqual(r["checks"]["res030"]["data_rows"], data.sum())
        self.assertAlmostEqual(r["resolution"]["res030"]["mean_factor"], np.mean(1 + 0.3 * np.exp(-((d - 0.1) / 0.05) ** 2)), places=12)
        self.assertEqual(len({c["data_rows"] for c in r["checks"].values()}), 1)       # no factor drops an event
        for word in ("ratio", "meets", "misses", "0."):                          # what is printed holds no result
            self.assertNotIn(word, said)
        self.assertNotRegex(json.dumps(r), "meets|misses|PASS|FAIL")
        FITS[:] = []
        self.assertEqual((self.go()[0], FITS), (3, []))                          # never again in the same folder

    def test_no_access_time_moves(self):
        for quiet in (True, False):                                              # without it they do move, so the check can fail
            for p in (self.npz, self.bkg, self.ratio):
                os.utime(p, ns=(10 ** 18, p.stat().st_mtime_ns))
            self.out = self.d / f"quiet-{quiet}"
            self.out.mkdir()
            undo = M.noatime139.install() if quiet else lambda: None
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    for step in (["pvl"], ["check", "--name", "W"], ["unfold", "--name", "control2"]):
                        self.assertEqual(M.main([*step, *(x for k in ("npz", "bkg", "ratio", "out") for x in (f"--{k}", str(getattr(self, k))))]), 0)
            finally:
                undo()
            self.assertEqual([p.stat().st_atime_ns == 10 ** 18 for p in (self.npz, self.bkg, self.ratio)], [quiet] * 3)
        self.assertRegex(Path(M.__file__).read_text(), r'\nif __name__ == "__main__":\n    noatime139\.install\(\) .*\n    raise SystemExit\(main\(\)\)\n\Z')


class Stops(Case):
    def test_different_controls(self):
        real = M.pvl_control

        def other(a):
            rc, p = real(a), a.out / "control1.npz"
            z = dict(np.load(p))
            z[key].flat[np.flatnonzero(z[key])[0]] *= 1 + 1e-15
            np.savez(p, **z)
            return rc
        for n, key in enumerate(("xsec_flat", "xtrue_flat")):
            self.out = self.d / f"o{n}"
            with self.subTest(key), mock.patch.object(M, "pvl_control", other):
                self.stopped("don't give the same bytes, so no feature is unfolded", ["control1", "control2"])

    def test_the_checks_without_training(self):
        real, two = M.L.closure_inputs, ["control1", "control2"]
        half = lambda d, f: (real(d, f)[0], real(d, 1 + (f - 1) / 2)[1])           # noqa: E731  half of the feature in the truth
        for n, (words, patch) in enumerate({
                "q3: the true spectrum isn't the nominal one times the mean of f": mock.patch.object(M.L, "closure_inputs", half),
                "W: the added feature isn't that of the W test": mock.patch.object(M, "W_SIZE", M.W_SIZE + 1e-6),
                "W: the added feature isn't that of the W test$": mock.patch.object(M, "W_BINS", [3]),
                "res010: the true cross section changed": mock.patch.object(M, "simulated", lambda name, d, f: real(d, f))}.items()):
            self.out = self.d / f"o{n}"
            with self.subTest(words), patch:
                self.stopped(f"a check without training failed.*{words}", two)
        self.out, self.ev["flux"] = self.d / "flux", np.full(14, 3e-4) * (1 + 1e-9 * np.arange(14))
        self.save()
        self.stopped("the flux isn't the same number", two)

    def test_what_the_checks_and_the_products_must_share(self):
        real, unfold, simulated = M.check, M.U.unfold, M.simulated

        def changed(key, value):
            def one(a):
                rc, p = real(a), a.out / f"check_{a.name}.json"
                if a.name == "res005":
                    p.write_text(json.dumps(json.loads(p.read_text()) | {key: value}))
                return rc
            return mock.patch.object(M, "check", one)
        self.stop_at("nominal", "res005: the nominal truth isn't control 2's", ["control1", "control2"], changed("nominal_sha256", "0"))
        self.stop_at("truth", "nothing is read: res005: the truth isn't the checked one$", ["control1", "control2", *ALL], changed("truth_sha256", "0"))
        self.stop_at("rows", "the simulated data aren't the declared events", ["control1", "control2"],
                     mock.patch.object(M, "simulated", lambda n, d, f: (lambda e, t: (e if n == "control2" else e | {"obs": e["obs"][1:]}, t))(*simulated(n, d, f))))
        self.stop_at("finite", "nothing is read: .*control2: a number isn't finite", ["control1", "control2", *ALL],
                     mock.patch.object(M.U, "unfold", lambda *x: (lambda g, p: (np.where(np.arange(g.size).reshape(g.shape) == 5, np.nan, g), p))(*unfold(*x))))

    def stop_at(self, folder, words, products, patch):
        self.out = self.d / folder
        with self.subTest(folder), patch:
            self.stopped(words, products)

    def test_a_small_feature_is_left_out(self):
        with mock.patch.dict(M.BUMPS, {"q3": ("q3", 0.01, 0.30, 0.15)}):
            rc, said = self.go()
        self.assertEqual(rc, 0, said)
        r = json.loads((self.out / "numbers.json").read_text())
        self.assertEqual((r["too_small"], sorted(r["features"]), (self.out / "q3.npz").exists(), r["checks"]["q3"]["valid"]), (["q3"], ["Eavail", "W", "pT", "pparallel"], False, False))

    def test_a_product_with_other_settings(self):
        real = M.s5n_pseudo.write_product

        def change(meta):
            if meta.get("name") != "Eavail":
                return meta
            meta = json.loads(json.dumps(meta))
            at, key = (meta, path[0]) if len(path) == 1 else (meta[path[0]], path[1])
            if path[0] == "estimator_params":
                at, key = at[key], path[2]
            at[key] = value
            return meta
        for n, (path, value) in enumerate(((("threads",), 2), (("estimator_seed",), 43), (("iters",), 4), (("rules_sha256",), "0"), (("refinement", "ran"), True), (("refinement", "n_template_rows"), 7),
                                           (("estimator_params", 1, "num_leaves"), 31), (("code_sha256", "xsec_nd.py"), "0"), (("code_sha256", "candidate"), "B0"), (("code_sha256", "versions"), {}))):
            self.out = self.d / f"o{n}"
            with self.subTest(path), mock.patch.object(M.s5n_pseudo, "write_product", lambda p, x, meta: real(p, x, change(meta))):
                self.stopped("a product isn't as declared, so nothing is read: Eavail: ", ["control1", "control2", *ALL])

    def test_control_1_with_other_settings(self):
        self.assertEqual(self.go()[0], 0)
        meta = M.product(self.out, "control1")[2]
        self.assertEqual(M.settings_wrong("control1", meta), [])
        for k in ("rung", "arm", "features", "closure", "ratio_sha256", "bkg_dump_sha256", "input_npz_sha256"):
            self.assertEqual(M.settings_wrong("control1", meta | {k: "other"}), [k])
        self.assertEqual(M.settings_wrong("control1", meta | {"code_sha256": meta["code_sha256"] | {"pvl_lib.py": "0"}}), ["pvl_lib.py"])

    def test_wrong_files_code_or_cpus(self):
        for key in ("npz", "bkg", "ratio"):
            with mock.patch.dict(M.SHA, {key: "0" * 64}):
                self.assertRegex(self.go()[1], f"isn't the declared {key} file")
        with mock.patch.dict(M.CODE, {"nd-unfolding/xsec_nd.py": "0" * 64}):
            self.assertRegex(self.go()[1], "not the declared code: nd-unfolding/xsec_nd.py")
        with mock.patch.object(M, "THREADS", 2):
            self.assertIn("fewer than", self.go()[1])
        for key in M.VERSIONS:
            with mock.patch.dict(M.VERSIONS, {key: "0"}):
                self.assertRegex(self.go()[1], "STOP Stop: not the declared versions: ")
        self.assertEqual(FITS, [])
        self.assertFalse(self.out.exists())

    def test_no_numbers_file_is_left_behind(self):
        """Neither an empty one nor half of one (review of #2893)."""
        with mock.patch.object(M, "moved", lambda *_: {"median_absolute_muon205": float("nan")}):
            self.stopped("STOP ValueError", ["control1", "control2", *ALL])
        real = M.os.fsync

        def full(fd):
            real(fd)
            raise OSError("no space left")
        p = self.d / "x.json"
        with mock.patch.object(M.os, "fsync", full), self.assertRaisesRegex(OSError, "no space"):
            M.write(p, {"a": 1})
        self.assertFalse(p.exists())
        (self.d / "x.json.partial").unlink()
        M.write(p, {"a": 1})
        with self.assertRaises(FileExistsError):
            M.write(p, {"a": 2})
        self.assertEqual((json.loads(p.read_text()), sorted(q.name for q in self.d.glob("x.json*"))), ({"a": 1}, ["x.json", "x.json.partial"]))

    def test_every_loaded_file_has_its_sum(self):
        self.assertEqual(self.go()[0], 0)
        mine = {str(p.relative_to(M.REPO)) for m in list(sys.modules.values()) if (f := getattr(m, "__file__", None)) and M.REPO in (p := Path(f).resolve()).parents}
        self.assertEqual(mine - {f"nd-unfolding/features139/{x}.py" for x in ("features_139", "test_features_139")} - set(M.CODE), set())

    def test_a_bad_factor(self):
        for value in (np.nan, np.inf):
            self.ev["MCgen"][200, 1] = value
            with self.assertRaisesRegex(M.Stop, "pparallel: 1 factors aren't a finite number above zero"):
                M.factor("pparallel", self.ev)


class Pieces(Case):
    def test_the_factors(self):
        g, r = self.ev["MCgen"].astype(float), self.ev["MCreco"].astype(float)
        true, both = self.ev["pass_truth"], self.ev["pass_truth"] & self.ev["pass_reco"]
        want = {"pT": lambda i: 1 + 0.2 * np.exp(-((g[i, 0] - 0.4) / 0.1) ** 2), "pparallel": lambda i: (max(g[i, 1], 1e-6) / 5) ** 0.1, "Eavail": lambda i: 1 + 0.3 * np.exp(-((g[i, 2] - 0.3) / 0.15) ** 2),
                "q3": lambda i: 1 + 0.3 * np.exp(-((g[i, 3] - 0.3) / 0.15) ** 2), "W": lambda i: 1 + 0.3 * np.exp(-((g[i, 4] - 1.23) / 0.15) ** 2), "control2": lambda i: 1.0}
        want |= {n: lambda i, a=a: 1 + a * np.exp(-((r[i, 0] - g[i, 0] - 0.1) / 0.05) ** 2) for n, a in (("res005", 0.05), ("res010", 0.10), ("res030", 0.30))}
        for name, formula in want.items():
            f = M.factor(name, self.ev)[0]
            for i in (0, 30, 36, 42, 60, 115, *range(130, 400)):
                known = (both if name in M.RESOLUTION else true)[i] and not (name in ("q3", "W") and i == 0)
                self.assertAlmostEqual(f[i], formula(i) if known else 1.0, places=14, msg=f"{name} {i}")
        with self.assertRaisesRegex(M.Stop, "no such unfolding"):
            M.factor("pt", self.ev)

    def test_the_formulas_are_the_earlier_tests(self):
        """Against the old 2D program's own function and defaults, and the defaults of the old q3 program."""
        text = (M.REPO / "2d-unfolding/unfold_2d_omnifold_unbinned.py").read_text()
        i = text.index("def closure_reweight_factor(")
        space = {"np": np}
        exec(text[i:text.index("\ndef ", i + 5)], space)
        old, on = space["closure_reweight_factor"], self.ev["pass_truth"]
        pt, pz = self.ev["MCgen"][on, 0], self.ev["MCgen"][on, 1]
        np.testing.assert_allclose(M.factor("pT", self.ev)[0][on], old("gauss_pt", pt, pz), rtol=1e-14)
        np.testing.assert_allclose(M.factor("pparallel", self.ev)[0][on], old("tilt_pz", pt, pz), rtol=1e-14)
        for flag, value in (("closure-hidden-dpt-center", 0.1), ("closure-hidden-dpt-sigma", 0.05)):
            self.assertRegex(text, rf'"--{flag}", type=float, default={value}\b')
        nd = (M.ND / "unfold_nd_omnifold_unbinned.py").read_text()
        for flag, value in zip(("amplitude", "center", "sigma"), M.BUMPS["q3"][1:]):
            self.assertRegex(nd, rf'"--closure-{flag}", type=float, default={value}0?\)')
        self.assertIn("--closure-eavail-amplitude 0.3 --closure-eavail-center 0.3 --closure-eavail-sigma 0.15", (M.REPO / "3d-unfolding/README.md").read_text())
        self.assertEqual(M.BUMPS["W"], ("W", M.winj.AMPLITUDE, M.winj.CENTER, M.winj.WIDTH))

    def test_the_constants(self):
        spec = importlib.util.spec_from_file_location("fresh", M.__file__)
        real = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(real)
        self.assertEqual((real.SEED, real.THREADS, real.ITERATIONS, real.LIMIT, real.SIZE_MIN, real.SAME, real.W_SIZE, real.W_BINS), (42, 32, 5, 0.2, 0.05, 1e-9, 0.231024, [1]))
        self.assertEqual({p: L.sha256_path(M.REPO / p) for p in real.CODE}, real.CODE)
        self.assertEqual(real.VERSIONS, {"python": "3.11.14", "numpy": "1.26.4", "lightgbm": "4.6.0"})
        self.assertEqual((real.SHA["npz"], real.SETTINGS["num_threads"]), (M.winj.SHA["139.57"], 32))

    def test_the_w_tests_number(self):
        if not W_RECORD.exists():
            self.skipTest("the W test's record isn't in this checkout")
        r = json.loads(W_RECORD.read_text())
        self.assertEqual((r["fits"][0]["seed"], r["fits"][0]["ratio"], round(r["untrained"]["feature"], 6), r["untrained"]["feature_bins"]), (42, M.W_TEST_RATIO, 0.231024, [1]))

    def test_an_empty_bin_has_no_number(self):
        x = M.off(np.array([1.1, 5.0, 0.8]), np.array([1.0, 0.0, 1.0]))
        self.assertEqual((M.plain(x)[1], M.largest(x)["bin"]), (None, [2]))


class Processes(unittest.TestCase):
    """The real side_by_side, with small programs instead of unfoldings."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)

    @staticmethod
    def py(code):
        return [sys.executable, "-c", code]

    def test_each_has_its_own_cpus(self):
        code = "import os; print(sorted(os.sched_getaffinity(0)))"
        have = sorted(os.sched_getaffinity(0))
        if len(have) < 2:
            self.skipTest("one CPU")
        M.side_by_side({"a": self.py(code), "b": self.py(code)}, self.d, 1)
        self.assertEqual([json.loads((self.d / f"{x}.log").read_text()) for x in "ab"], [[have[0]], [have[1]]])
        self.assertEqual(sorted(os.sched_getaffinity(0)), have)                  # and this process has all of its own again
        with self.assertRaisesRegex(M.Stop, "fewer than"):
            M.side_by_side({"c": self.py(code)}, self.d, len(have) + 1)

    def test_a_failure_stops_after_all_have_ended(self):
        have = os.sched_getaffinity(0)
        with self.assertRaisesRegex(M.Stop, r"failed: a \(exit 3\)$"):
            M.side_by_side({"a": self.py("raise SystemExit(3)"), "b": self.py(f"import time; time.sleep(1); open({str(self.d / 'end')!r}, 'w')")}, self.d, 1)
        self.assertTrue((self.d / "end").exists())
        self.assertEqual(os.sched_getaffinity(0), have)

    def test_the_command_is_this_program(self):
        a = types.SimpleNamespace(npz="N", bkg="B", ratio="R", out="O")
        c = M.child("check", a, "q3")
        self.assertEqual((c[0], c[1:3], c[3:]), (sys.executable, ["-B", str(Path(M.__file__).resolve())], ["check", "--name", "q3", "--npz", "N", "--bkg", "B", "--ratio", "R", "--out", "O"]))


if __name__ == "__main__":
    unittest.main()
