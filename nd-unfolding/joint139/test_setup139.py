#!/usr/bin/env python3
"""Tests of fit139.py and setup139.py on made-up inputs.

    python3 -B nd-unfolding/joint139/test_setup139.py [-v]
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import rounds139  # noqa: E402
import setup139 as T  # noqa: E402
import test_joint139 as J  # noqa: E402
import test_nullexp139 as X  # noqa: E402

R, sj, N = T.ratios139, T.sj, T.nullexp139
FINE = T.s5p_form.N_FINE
GIBUU_CUT = [c for c in range(243) if np.unravel_index(c, (3,) * 5)[1] == 2]


class Binned:
    """Stands in for LightGBM where that isn't installed: weighted means in ten bins of the first axis."""

    def __init__(self, **kw):
        self.kw = kw

    def set_params(self, **kw):
        self.kw |= kw

    def get_params(self, deep=True):
        return dict(self.kw)

    def fit(self, X, y, sample_weight=None):
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, float)
        self.e = np.quantile(X[:, 0], np.linspace(0, 1, 11)[1:-1])
        b = np.searchsorted(self.e, X[:, 0])
        self.m = np.bincount(b, w * y, 10) / np.bincount(b, w, 10)

    def predict(self, X):
        return self.m[np.searchsorted(self.e, X[:, 0])]

    def predict_proba(self, X):
        return np.stack([1 - self.predict(X), self.predict(X)], 1)


UNFOLD_ONE = X.ne.s5p_numerics.unfold_one                                     # before X.Run replaces it
ROOT = {} if importlib.util.find_spec("ROOT") else {"ROOT": mock.MagicMock()}   # only imported on this way, never used
LGBM = {} if importlib.util.find_spec("lightgbm") else {"lightgbm": types.SimpleNamespace(LGBMClassifier=Binned, LGBMRegressor=Binned)}


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
        rc = f(*a)
    return rc, out.getvalue()


class Fit(X.Run):
    """One small fit with the real programs. The inherited tests are not repeated."""

    def test_the_fit_follows_its_ratio(self):
        with np.load(self.d / "bkg.npz") as z:
            np.savez(self.d / "b.npz", **{k: z[k] for k in z.files}, meta=json.dumps({"npz_sha256": R.EVENTS_SHA}))
        got = {}
        changed = self.hyp.with_name("F-nuwro_cv-for-r-139.json")                 # the same values, marked as rfiles139.py marks a changed file
        changed.write_text(json.dumps(json.loads(self.hyp.read_text()) | {R.FOR_R: {}}))
        for name, for_r in (("F-nuwro_cv", False), ("F-nuwro_cv", True), ("M4-nuwro_cv", False)):
            path = changed if for_r else self.hyp if name[0] == "F" else self.build(name)
            out = self.d / f"{name}{'-for-r' * for_r}.npz"
            args = ["--for-r"] * for_r + ["--npz", str(self.d / "events.npz"), "--bkg", str(self.d / "b.npz"), "--expect-bkg-sha256", J.sha(self.d / "b.npz"), "--ratio", str(path), "--threads", "1", "--out", str(out)]
            cov = T.fit139.s5p_converge.s5c_coverage          # s5p_converge installs its additions once per process; here two fits share one
            with mock.patch.dict(sys.modules, LGBM), mock.patch.object(cov, "reported_functionals", cov.reported_functionals):
                rc, text = quiet(T.fit139.main, args)
            self.assertEqual(rc, 0, text)
            x, _ = T.fit(out, name, J.sha(path), J.sha(self.d / "b.npz"), for_r)
            self.assertRaises(T.Stop, T.fit, out, name, J.sha(path), J.sha(self.d / "b.npz"), not for_r)
            with np.load(out) as z:
                got[name + "-for-r" * for_r] = z["xtrue_flat"]
            self.assertTrue(x.any())
            for wrong in (("F-genie_cv", J.sha(path), J.sha(self.d / "b.npz")), (name, "0" * 64, J.sha(self.d / "b.npz")), (name, J.sha(path), "0" * 64)):
                self.assertRaises(T.Stop, T.fit, out, *wrong, for_r)
        self.assertTrue(np.array_equal(got["F-nuwro_cv"], got["F-nuwro_cv-for-r"]))
        for extra, path in (([], changed), (["--for-r"], self.hyp)):                # a changed file only for r, and for r only a changed file
            rc, text = quiet(T.fit139.main, extra + args[:7] + [str(path)] + args[8:-1] + [str(self.d / "no.npz")])
            self.assertEqual((rc, (self.d / "no.npz").exists()), (3, False), text)
            self.assertIn("a changed file for r only", text)
        r = T.fit139.nullexp139.ne.s5p_truths.fine_weight(self.inputs["MCgen"], J.EDGES, self.inputs["w_truth"], R.read_ratio(self.hyp), 1.0)
        h, _ = np.histogramdd(self.inputs["MCgen"], bins=J.EDGES, weights=self.inputs["w_truth"] * r)
        self.assertEqual(np.count_nonzero(h), np.count_nonzero(got["F-nuwro_cv"]))
        self.assertFalse(np.array_equal(got["F-nuwro_cv"], got["M4-nuwro_cv"]))
        rc, text = quiet(T.fit139.main, args[:7] + [str(self.build("P1", False))] + args[8:-1] + [str(self.d / "no.npz")])
        self.assertEqual((rc, (self.d / "no.npz").exists()), (3, False), text)
        self.assertIn("is not a fine", text)

    def test_the_real_writers_pairs_pass_the_check(self):
        """Products of nullexp139.py with the real unfolding, so their record has the form that ``pairs`` will meet."""
        bkg = J.sha(self.d / "bkg.npz")
        with mock.patch.dict(sys.modules, LGBM | ROOT), mock.patch.object(X.ne.s5p_numerics, "unfold_one", UNFOLD_ONE), mock.patch.object(T, "PAIRS", 2):
            for size in ("half", "quarter"):
                self.assertEqual(self.go(size, "--development", size, seeds="2170300:2170301"), 0, self.err)
                files, _ = T.pairs(self.d / size, "nuwro_cv", size, J.sha(self.hyp), bkg)
                self.assertEqual([Path(f).name for f in files], ["t_s2170300.npz", "t_s2170301.npz"])
            for wrong in (("genie_cv", "half", J.sha(self.hyp), bkg), ("nuwro_cv", "quarter", J.sha(self.hyp), bkg), ("nuwro_cv", "half", "0" * 64, bkg), ("nuwro_cv", "half", J.sha(self.hyp), "0" * 64)):
                self.assertRaises(SystemExit, T.pairs, self.d / "half", *wrong)
            with mock.patch.dict(T.fit139.SETTINGS, estimator_seed=43), self.assertRaisesRegex(SystemExit, "estimator_params.random_state"):
                T.pairs(self.d / "half", "nuwro_cv", "half", J.sha(self.hyp), bkg)

    def test_the_real_writers_experiments_pass_the_checks(self):
        """Pilot, calibration and power products of nullexp139.py with the real unfolding, through the check of the evaluation and that of the rounds."""
        bkg, alt = J.sha(self.d / "bkg.npz"), self.build("P1", False)
        with mock.patch.dict(sys.modules, LGBM | ROOT), mock.patch.object(X.ne.s5p_numerics, "unfold_one", UNFOLD_ONE):
            X.ne.s5n_pseudo.load_u2d()                                              # one process makes them all here, so what the first loads late is loaded now
            for name, seeds, extra in (("pilot", "10:11", []), ("again", "10:11", []), ("cal", "20:21", []), ("pow", "30:31", ["--alternative", str(alt)])):
                self.assertEqual(self.go(name, *extra, seeds=seeds), 0, self.err)
        files = {k: sj.product_files(str(self.d / k / "*.npz")) for k in ("pilot", "cal", "pow")}
        own = {"pilot": T.own_form(10, J.sha(self.hyp)), "cal": T.own_form(20, J.sha(self.hyp)), "pow": T.own_form(30, J.sha(self.hyp), J.sha(alt))}
        design = {"product_form": T.product_form(bkg, T.own_code([T.code_of(sj.meta(f)) for fs in files.values() for f in fs], "x"), list(X.GROUPS)),
                  "nulls": {"g": {"form": own["cal"]}}, "power": {"P1-g": {"form": own["pow"]}}}
        run = types.SimpleNamespace(design=design)
        for k, fs in files.items():
            sj.form_check(design, own[k], fs, FINE, k)
        for k, g, first in (("cal", {"key": "g", "alternative": None}, 20), ("pow", {"key": "P1-g", "alternative": "P1"}, 30)):
            form = rounds139.Run.form(run, g)
            self.assertEqual([T.s5p_form.problem(f, form, FINE) for f in files[k]], [(first, None), (first + 1, None)])
            self.assertIn("alternative", T.s5p_form.problem(files["cal" if k == "pow" else "pow"][0], form, FINE)[1])
        with mock.patch.object(T, "node", side_effect="xyxy"):
            self.assertEqual(T.repeat(self.d / "pilot", self.d / "again", "t", [10, 11]), {})
        for key in design["product_form"]["equal"]:                                # each declared value is compared with what the writer says
            other = json.loads(json.dumps(design))
            other["product_form"]["equal"][key] = "another"
            with self.assertRaisesRegex(SystemExit, f"{key} is not the declared one"):
                sj.form_check(other, own["cal"], files["cal"], FINE, "cal")
        for band in ("model", "detector", "lateral"):
            other = json.loads(json.dumps(design))
            other["product_form"]["nuisance"][band].append("X")
            self.assertRaisesRegex(SystemExit, "other nuisance bands", sj.form_check, other, own["cal"], files["cal"], FINE, "cal")
        self.assertEqual(sorted(design["product_form"]["nuisance"]["lateral"]), sorted(rounds139.design139.DATA["lateral_endpoints"]))    # the evaluation looks each one up by name


for _n in [n for n in dir(X.Run) if n.startswith("test_")]:
    setattr(Fit, _n, None)


class Flux(X.Run):
    def setUp(self):
        super().setUp()
        self.n = len(self.inputs["w_truth"])
        gen = self.inputs["MCgen"].copy()
        gen[5] = -9999
        self.sim = self.inputs | {"MCgen": gen}
        # events in few cells, so that each has enough of them
        nan = gen.copy()
        nan[5] = np.nan
        self.cv = {"MCgen": nan, "MCreco": self.sim["MCreco"], "pass_reco": self.sim["pass_reco"]}
        np.savez(self.bank / "cv.npz", **self.cv)
        z = {k: self.sim[k] for k in T.cells139.ARRAYS} | {"nedges": 5} | {f"edges_{i}": e for i, e in enumerate(J.EDGES)}
        np.savez(self.d / "events.npz", **z, measured=np.zeros(3))
        m = mock.patch.object(R, "EVENTS_SHA", J.sha(self.d / "events.npz"))
        m.start()
        self.addCleanup(m.stop)
        reco, truth = T.cells139.counts(T.cells139.Simulation(self.d / "events.npz"), T.cells139.J_EDGES)
        self.sup = [int(c) for c in np.flatnonzero((reco > 0) & (truth > 0))][:60]
        self.doc = self.cell_doc | {"events_sha256": R.EVENTS_SHA, "supported_cells": self.sup, "per_cell": {"expected_reco_signal": reco.tolist(), "truth": truth.tolist()}}
        self.cells.write_text(json.dumps(self.doc))
        self.versions(lambda u: 1.0)
        self.weights.write_text("".join(f"Flux {k} {1 + (k % 7)}\n" for k in range(100)))
        m = mock.patch.object(N.s1_assemble, "CONSTRAINT_SHA256", J.sha(self.weights))
        m.start()
        self.addCleanup(m.stop)

    def versions(self, f, wt=None):
        for u in range(100):
            np.save(self.bank / f"Flux_{u}_wr.npy", self.sim["w_reco"] * f(u))
            np.save(self.bank / f"Flux_{u}_wt.npy", self.sim["w_truth"] * (wt or f)(u))

    def go(self, out="f.json"):
        return quiet(T.main, ["flux", "--npz", str(self.d / "events.npz"), "--bank", str(self.bank), "--cells", str(self.cells), "--flux-weights", str(self.weights), "--out", str(self.d / out)])

    def test_mean_and_spread(self):
        w = np.array([1 + (k % 7) for k in range(100)], float)
        w /= w.sum()
        s = np.random.default_rng(1).normal(0, 0.05, 100)
        s -= w @ s
        self.versions(lambda u: 1 + s[u] + 0.004)
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        d = json.loads((self.d / "f.json").read_text())
        self.assertEqual((d["pass"], d["cells"]["cells"]), (True, len(self.sup)))
        self.assertAlmostEqual(d["effective_versions"], 1 / np.sum(w ** 2))
        for q in d["per_cell"].values():
            np.testing.assert_allclose(q["mean_over_central_minus_1"], 0.004, rtol=1e-6)
            np.testing.assert_allclose(q["spread_over_central"], np.sqrt(w @ s ** 2), rtol=1e-6)

    def test_more_than_one_percent_off_stops(self):
        for k, (f, wt) in enumerate(((lambda u: 1.0, lambda u: 1.011), (lambda u: 0.989, lambda u: 1.0))):      # in the true weight alone, in the reconstructed signal alone
            self.versions(f, wt)
            rc, text = self.go(f"g{k}.json")
            self.assertEqual((rc, text[:4]), (3, "STOP"))

    def test_exactly_one_percent_off_passes(self):
        n = [1000.0] * len(self.doc["per_cell"]["truth"])
        self.cells.write_text(json.dumps(self.doc | {"per_cell": {"expected_reco_signal": n, "truth": n}}))
        central, w = np.full((2, len(self.sup)), 1000.0), np.eye(100)[0]
        for k, (mean, rc) in enumerate(((1010.0, 0), (990.0, 0), (np.nextafter(1010, 2000), 3), (np.nextafter(990, 0), 3))):
            with mock.patch.object(N, "flux_weights", return_value=w), mock.patch.object(T, "flux_counts", return_value=(central, np.full((100, *central.shape), mean))):
                self.assertEqual(self.go(f"e{k}.json")[0], rc, mean)

    def test_one_cell_is_enough_to_stop(self):
        e = [np.asarray(T.cells139.J_EDGES[a], float) for a in T.cells139.AXES]
        one = T.s5c_partition.cell_index(self.sim["MCgen"], e) == self.sup[7]
        self.assertTrue(one.any())
        self.versions(lambda u: 1.0, lambda u: np.where(one, 1.02, 1.0))
        self.assertEqual(self.go()[0], 3)

    def test_foreign_inputs(self):
        def changed(key, row, value):
            c = {k: v.copy() for k, v in self.cv.items()}
            c[key][row] = value
            np.savez(self.bank / "cv.npz", **c)
        changed("MCgen", (9, 2), 0.123)
        self.assertIn("rows are not", self.go()[1])
        changed("MCreco", (9, 2), 0.123)
        self.assertIn("rows are not", self.go()[1])
        np.savez(self.bank / "cv.npz", **self.cv)
        p = self.bank / "Flux_41_wt.npy"
        w = np.load(p)
        w[T.s5c_partition.cell_index(self.sim["MCgen"], [np.asarray(T.cells139.J_EDGES[a], float) for a in T.cells139.AXES]) == self.sup[0]] = np.nan
        np.save(p, w)
        self.assertIn("not finite", self.go()[1])
        p.rename(self.bank / "Flux_100_wt.npy")
        self.assertIn("flux versions", self.go()[1])
        (self.bank / "Flux_100_wt.npy").rename(p)
        self.versions(lambda u: 1.0)
        doc = json.loads(json.dumps(self.doc))
        doc["per_cell"]["truth"][self.sup[3]] += 1
        self.cells.write_text(json.dumps(doc))
        self.assertIn("cell list", self.go()[1])
        self.assertFalse((self.d / "f.json").exists())


for _n in [n for n in dir(X.Run) if n.startswith("test_")]:
    setattr(Flux, _n, None)


class Shifts(J.Grids):
    """Products written by hand with known cell integrals, so S, d1, d2, r and F can be worked out here a second time."""
    G, for_r = "nuwro_cv", None

    def setUp(self):
        super().setUp()
        self.prepare()
        self.sup = json.loads(self.cells.read_text())["supported_cells"]
        self.U, self.names, self.pz = sj.j_matrix({}, self.sup)
        self.n = len(self.sup)
        r = np.random.default_rng(4)
        self.r, self.table = r, {f"nd-unfolding/{n}": J.sha(T.ND / n) for n in ("s5p_nullexp.py", "s5c_pseudo.py")}
        self.ratiofile = {t: self.build(f"{t}-{self.G}") for t in ("F", "M2", "M4")}
        self.mu, self.var = sj.prediction(self.d / R.FULL[self.G] if (self.d / R.FULL[self.G]).exists() else self.grids / R.FULL[self.G], self.U)
        A = r.normal(size=(self.n, self.n)) * 0.02
        s = np.abs(self.mu) * 0.05
        self.V = (np.eye(self.n) + A @ A.T) * np.outer(s, s)
        self.v = self.d / "V.npz"
        np.savez(self.v, V=self.V, names=np.array(self.names))
        allowed = mock.patch.object(T, "R_ALLOWED", self.permit(f"GO-JOINT139-R 2026-12-31T00:00Z V {J.sha(self.v)} made up"))
        opened = mock.patch.object(T, "HALF_ALLOWED", self.permit(self.closure_line(), "closure.txt"))
        for p in (allowed, opened):
            p.start()
            self.addCleanup(p.stop)
        for k in ("half", "quarter", "fits", "res"):
            (self.d / k).mkdir()
        self.b = r.normal(size=self.n) * s * 0.3
        self.q = r.normal(size=(16, self.n)) * s * 0.02 - 0.2 * self.b
        self.fh = self.mu + self.b + r.normal(size=(16, self.n)) * s * 0.01
        for j in range(16):
            self.pair("half", j, self.fh[j])
            self.pair("quarter", j, self.fh[j] - self.q[j])
        self.d2, self.d1 = r.normal(size=self.n) * s * 0.2, r.normal(size=self.n) * s * 0.15
        self.steps(self.d1, self.d2)

    def closure_line(self):
        """The bound line for a made-up setup file, and that file as the submission writes it: with the run folder in place of @PW@."""
        text = json.dumps({"repo": "@PW@/code", "root": "@PW@/run", "commit": "c" * 40}, indent=1) + "\n"
        self.setup_file = self.d / "setup.json"
        self.setup_file.write_text(text.replace("@PW@", "/pscratch/x/run-1"))
        return f"TRUTHS-FIVE BOUND setup.in.json {hashlib.sha256(text.encode()).hexdigest()} opens the 80 half-simulation files to setup139.py shifts only"

    def permit(self, line, name="line.txt"):
        (self.d / name).write_text(f"x\n{line}\n")
        return str(self.d / name), J.sha(self.d / name), line

    def prepare(self):
        """For Affected: a change of the grids before anything is built."""

    def flat(self, f):
        """A fine result with these cell integrals."""
        x = np.zeros(FINE)
        for row, v in zip(self.U, f):
            i = np.flatnonzero(row)[0]
            x[i] = v / row[i]
        return x

    def pair(self, size, j, f, **change):
        seed = 2170000 + 100 * T.GENERATORS.index(self.G) + j
        m = {"schema": "s5p-null-experiment/1", "hypothesis": {"sha256": J.sha(self.ratiofile["F"])}, "alternative": None, "config": "R", "iters": 5, "capacity": None,
             "development": {"expectation": True, "mc_fraction": size}, "input_npz_sha256": R.EVENTS_SHA, "bkg_dump_sha256": "b" * 64, "nuisance_draw": None, "pseudo_seed": seed,
             "split_key": T.s5c_pseudo.split_key_for(seed), "estimator_params": [{"num_leaves": 8, "random_state": 42}] * 3,   # as s5c_unfold.unfold gives them
             "code_sha256": {"s5p_nullexp.py": J.sha(T.ND / "s5p_nullexp.py")} | T.REFINEMENT, "joint139": {"eavail_definition": R.MASS, "code_sha256": self.table}} | change
        np.savez(self.d / size / f"p_s{seed}.npz", xsec_flat=self.flat(f), meta=json.dumps(m))

    def steps(self, d1, d2, only=None, bad=False, ratiofile=None, folder="fits", **change):
        x = {"F": self.mu + d1 + d2, "M2": self.mu + d2, "M4": self.mu}
        for t, f in x.items():
            if only and t != only:
                continue
            m = T.fit139.SETTINGS | {"schema": "s5e-trace/1", "pseudo_seed": None, "no_background": False, "capacity": None, "missed": "regress", "seed_per_estimator": False,
                                     "coords": "float32", "jitter_f32": None, "sentinel_rows_dropped": 0, "refine_override": None, "expectation_template": False,
                                     "eavail_ratio_sha256": J.sha((ratiofile or self.ratiofile)[t]), "input_npz_sha256": R.EVENTS_SHA, "bkg_dump_sha256": "b" * 64, "code_sha256": {},
                                     "joint139": {"eavail_definition": R.MASS, "ratio": f"{t}-{self.G}", "for_r": ratiofile is not None, "code_sha256": self.table}} | change
            flat = self.flat(f)
            if bad:
                flat[np.flatnonzero(~self.U.any(0))[0]] = np.nan                  # outside every test cell
            np.savez(self.d / folder / f"{t}-{self.G}{'-for-r' if ratiofile else ''}.npz", xsec_flat=flat, meta=json.dumps(m))

    def go(self, sub="res", v_sha=None):
        a = types.SimpleNamespace(setup_file=self.setup_file, cells=self.cells, v=self.v, v_sha256=v_sha or J.sha(self.v), grids=self.grids, ratios=self.out, half=self.d / "half", quarter=self.d / "quarter",
                                  fits=self.d / "fits", expect_bkg_sha256="b" * 64, out_dir=self.d / sub, ratios_for_r=self.for_r and self.d / "ratios-r", fits_for_r=self.for_r and self.d / "fits-r")
        (self.d / sub).mkdir(exist_ok=True)
        res = T.shifts(self.G, a)
        with np.load(self.d / sub / f"shifts-{self.G}.npz") as z:
            return res, {k: z[k] for k in z.files}

    def expected(self, dom):
        """Section 3 worked out with other routines than the program's."""
        W = self.V[np.ix_(dom, dom)] + np.diag(self.var[dom])
        size = lambda x: np.sqrt(x[dom] @ np.linalg.solve(W, x[dom]))  # noqa: E731
        b = self.fh.mean(0) - self.mu
        u = b[dom] / size(b)
        a = np.array([q[dom] @ np.linalg.solve(W, u) for q in self.q])
        m = max(a.mean() + 2 * np.sqrt(np.sum((a - a.mean()) ** 2) / 15 / 16), 0)
        S = np.zeros(self.n)
        S[dom] = m * u
        return S, size(self.d1), size(self.d2)

    def test_the_numbers(self):
        res, z = self.go()
        S, n1, n2 = self.expected(np.ones(self.n, bool))
        np.testing.assert_allclose(z["S_J"], S, rtol=1e-8, atol=1e-12 * np.abs(self.mu).max())
        np.testing.assert_allclose(z["D_J"], self.d1, rtol=1e-7, atol=1e-12 * self.mu.max())
        np.testing.assert_allclose(z["D2_J"], self.d2, rtol=1e-7, atol=1e-12 * self.mu.max())
        self.assertAlmostEqual(res["r"], n1 / n2, places=9)
        self.assertAlmostEqual(res["factor"], max(2, res["r"] / (1 - res["r"])), places=12)
        self.assertEqual((res["outcome"], res["test_cells"]), ("a factor", self.n))

    def test_the_printed_line_has_the_sizes_behind_r(self):
        res = {"d1_size_W_for_r": 1.25, "d2_size_W_for_r": 2.5, "r": 0.5}
        args = [x for k in ("--setup-file", "--cells", "--v", "--grids", "--ratios", "--half", "--quarter", "--out-dir", "--fits") for x in (k, str(self.d))]
        with mock.patch.object(T, "shifts", return_value=res):
            rc, text = quiet(T.main, ["shifts", self.G, *args, "--v-sha256", "0" * 64, "--expect-bkg-sha256", "b" * 64])
        said = json.loads(text)
        self.assertEqual((rc, {k: said[k] for k in res}), (0, res))

    def test_no_half_pair_is_opened_before_the_closure_line(self):
        name, digest, line = T.HALF_ALLOWED
        for n, bad in enumerate((None, "", (name, digest), (name, "0" * 64, line), (str(self.d / "none"), digest, line), (name, digest, "x more"), (name, digest, line[:-1]),
                                 self.permit("", "empty.txt"), self.permit("  ", "blank.txt"), self.permit("The half pairs also serve the shifts.", "free.txt"))):
            with mock.patch.object(T, "HALF_ALLOWED", bad), mock.patch.object(T, "pairs", side_effect=AssertionError("a half pair was opened")), \
                    self.assertRaisesRegex(T.Stop, "half pairs stay closed"):
                self.go(f"half{n}")
            self.assertEqual(list((self.d / f"half{n}").iterdir()), [])
        for G in T.GENERATORS:                                                   # MnvTune too, which needs no permission for r
            with mock.patch.object(T, "HALF_ALLOWED", None), self.assertRaisesRegex(T.Stop, "half pairs stay closed"):
                T.shifts(G, types.SimpleNamespace(setup_file=self.setup_file))
        self.assertEqual(self.go()[0]["half_allowed"], {"path": name, "sha256": digest, "line": line, "setup_file_sha256": J.sha(self.setup_file)})

    def test_no_half_pair_is_opened_for_another_setup_file(self):
        good = self.setup_file.read_text()
        for n, text in enumerate((good.replace("c" * 40, "d" * 40), good + "\n", good.replace("/pscratch/x/run-1/code", "/pscratch/x/run-2/code"), good.replace('"root"', '"other"'),
                                  good.replace("/pscratch/x/run-1", ""), good.replace("/run-1/run", "/run-1/runs"), good.replace("/pscratch/x/run-1", "pscratch"),
                                  json.dumps(json.loads(good) | {"root": 3}))):
            self.setup_file.write_text(text)
            for G in T.GENERATORS:
                with mock.patch.object(T, "pairs", side_effect=AssertionError("a half pair was opened")), self.assertRaisesRegex(T.Stop, "for another setup file"):
                    T.shifts(G, types.SimpleNamespace(setup_file=self.setup_file))
        self.setup_file.write_text(good.replace("/pscratch/x/run-1", "/pscratch/y/run-2"))   # the run folder is free
        self.assertEqual(T.half_allowed(self.setup_file)["setup_file_sha256"], J.sha(self.setup_file))

    def test_no_r_before_the_director_allows_it(self):
        name, digest, line = T.R_ALLOWED
        other = self.d / "other.txt"
        other.write_text("GO-JOINT139-R\n")
        for n, bad in enumerate((None, "", "yes", "draft 2026-12-23T00:00Z", (name, digest), (name, "0" * 64, line), (str(self.d / "none"), digest, line), (name, digest, "x"),
                                 (name, digest, line + " more"), (str(other), J.sha(other), "GO-JOINT139-R"),
                                 self.permit("GO-JOINT139-R 2026-12-31T00:00Z made up", "a.txt"), self.permit(line.replace(" V ", " "), "b.txt"), self.permit(line[:-9], "c.txt"))):
            with mock.patch.object(T, "R_ALLOWED", bad), mock.patch.object(T, "fit", side_effect=AssertionError("a fit was opened")), \
                    mock.patch.object(T, "factor", side_effect=AssertionError("r was computed")), self.assertRaisesRegex(T.Stop, "before the director allows it"):
                self.go(f"no{n}")
            self.assertEqual(list((self.d / f"no{n}").iterdir()), [])
        res = self.go()[0]
        self.assertEqual((res["r_allowed"], res["one_value"]["count"], "not_used" in res), ({"path": name, "sha256": digest, "line": line}, 0, False))

    def test_a_permission_serves_one_v(self):
        """The line is for the V that was frozen. Another V, given with its own sha256, opens no fit."""
        np.savez(self.v, V=1.01 * self.V, names=np.array(self.names))
        with mock.patch.object(T, "fit", side_effect=AssertionError("a fit was opened")), self.assertRaisesRegex(T.Stop, "the line is for another V"):
            self.go()
        old = T.R_ALLOWED[2].split()[3]
        with mock.patch.object(T, "fit", side_effect=AssertionError("a fit was opened")), self.assertRaisesRegex(T.Stop, "is not the frozen V"):
            self.go("other", old)                                                  # named as the old one
        with mock.patch.object(T, "R_ALLOWED", self.permit(f"GO-JOINT139-R 2026-12-31T00:00Z V {J.sha(self.v)}")):
            self.assertIn("r", self.go("new")[0])

    def test_the_evaluation_reads_the_file(self):
        res, z = self.go()
        f = {"path": str(self.d / "res" / res["file"]["path"]), "sha256": res["file"]["sha256"]}
        design = {"versions": {"c": [0, 0.5, 1], "k": [-1, -0.5, 0, 0.5, 1]}, "factor_report": 3, "process_shift": {"g": f}, "m1_shift": {"g": f | {"factor": res["factor"]}}}
        claim, _, _ = sj.version_shifts(design, "g", self.n, np.ones(self.n, bool))
        self.assertEqual(len(claim), 15)
        np.testing.assert_allclose(dict(claim)["c1 k1"], z["S_J"] + res["factor"] * z["D_J"])

    def test_the_factor(self):
        for n1, n2, r, F in ((1, 2, 0.5, 2), (2, 3, 2 / 3, 2), (3, 4, 0.75, 3), (9, 10, 0.9, 9), (0, 1, 0, 2), (1, 1, 1, None), (3, 2, 1.5, None), (0, 0, None, None), (1, 0, None, None)):
            got = T.factor(float(n1), float(n2))
            self.assertEqual((got[1] is None, got[0] is None), (F is None, r is None), (n1, n2))
            if F:
                self.assertAlmostEqual(got[1], F, places=12)
        for bad in ((np.nan, 1.0), (1.0, np.inf)):
            self.assertRaises(T.Stop, T.factor, *bad)

    def test_no_claim_when_the_last_step_is_not_smaller(self):
        self.steps(self.d2 * 1.0001, self.d2)
        res, z = self.go()
        self.assertEqual((res["factor"], res["outcome"]), (None, "no claim"))
        self.steps(self.d1, self.d2 * 0)
        res, _ = self.go("zero")
        self.assertEqual((res["r"], res["outcome"], res["d2_size_W"]), (None, "no claim", 0.0))

    def test_a_negative_upper_end_gives_no_shift(self):
        for j in range(16):
            self.pair("quarter", j, self.fh[j] + 0.5 * self.b)      # half minus quarter points against b
        res, z = self.go()
        self.assertEqual((res["S"]["magnitude"], z["S_J"].any()), (0.0, False))

    def test_other_products_are_refused(self):
        keep = {p: p.read_bytes() for k in ("half", "quarter", "fits") for p in (self.d / k).glob("*.npz")}
        nan = self.fh[3].copy()
        nan[2] = np.nan
        for i, spoil in enumerate((lambda: self.pair("half", 3, nan), lambda: self.pair("half", 3, self.fh[3], iters=6), lambda: self.pair("half", 3, self.fh[3], development={"expectation": True, "mc_fraction": "quarter"}),
                                   lambda: self.pair("quarter", 3, self.fh[3], hypothesis={"sha256": "0" * 64}), lambda: self.pair("half", 16, self.fh[3]),
                                   lambda: (self.d / "half" / "p_s2170305.npz").unlink(), lambda: self.pair("half", 3, self.fh[3], code_sha256={"s5p_nullexp.py": "0" * 64}),
                                   lambda: [self.pair("quarter", j, self.fh[j], code_sha256={}) for j in range(16)],
                                   lambda: self.pair("quarter", 3, self.fh[3], split_key=1), lambda: self.pair("quarter", 3, self.fh[3], estimator_params=[{"random_state": 42}, {"random_state": 43}]), lambda: self.pair("half", 3, self.fh[3], estimator_params=[]),
                                   lambda: self.pair("half", 3, self.fh[3], code_sha256={"s5p_nullexp.py": J.sha(T.ND / "s5p_nullexp.py")}),
                                   lambda: [self.pair(k, j, self.fh[j], code_sha256={"candidate": "B0", "candidate_refine_override": {}}) for k in ("half", "quarter") for j in range(16)],
                                   lambda: [self.pair(s, j, self.fh[j], code_sha256={"s5p_nullexp.py": "0" * 64}) for j in range(16) for s in ("half", "quarter")],
                                   lambda: self.steps(self.d1, self.d2, iters=4), lambda: self.steps(self.d1, self.d2 * np.nan), lambda: self.steps(self.d1, self.d2, estimator_seed=43),
                                   lambda: self.steps(self.d1, self.d2, bad=True), lambda: self.steps(self.d1, self.d2, only="M2", code_sha256={"s5e_trace.py": J.sha(T.ND / "s5e_trace.py")}))):
            spoil()
            with self.assertRaises((T.Stop, SystemExit), msg=f"case {i}"):
                self.go()
            for k in ("half", "quarter", "fits"):
                shutil.rmtree(self.d / k)
                (self.d / k).mkdir()
            for p, body in keep.items():
                p.write_bytes(body)
        self.go()

    def test_the_code_table_names_the_declared_refinement(self):
        table = {"s5p_nullexp.py": J.sha(T.ND / "s5p_nullexp.py")}
        self.assertEqual(T.own_code([table | T.REFINEMENT] * 2, "x"), table | T.REFINEMENT)
        for wrong in ({"candidate": "B0"}, {"candidate_refine_override": {"n_estimators": 100, "num_leaves": 31}}):
            self.assertRaisesRegex(T.Stop, "another refinement", T.own_code, [table | T.REFINEMENT | wrong], "x")

    def test_another_v_is_refused(self):
        self.assertRaises(T.Stop, self.go, v_sha="0" * 64)
        np.savez(self.v, V=self.V, names=np.array(self.names[::-1]))
        with mock.patch.object(T, "R_ALLOWED", self.permit(f"GO-JOINT139-R 2026-12-31T00:00Z V {J.sha(self.v)}")):
            self.assertRaisesRegex(T.Stop, "V is for other cells", self.go)
        save = lambda V: (np.savez(self.v, V=V, names=np.array(self.names)), setattr(T, "R_ALLOWED", self.permit(f"GO-JOINT139-R 2026-12-31T00:00Z V {J.sha(self.v)}")))  # noqa: E731
        save(-self.V - np.diag(self.var) * 2)
        self.assertRaises(np.linalg.LinAlgError, self.go)
        one_sided = self.V.copy()                                                # its lower triangle, which Cholesky reads, is as before
        one_sided[0, 1] *= -1
        save(one_sided)
        self.assertRaisesRegex(np.linalg.LinAlgError, "not symmetric", self.go)


class ClosureLine(unittest.TestCase):
    def test_the_committed_line_is_the_one_that_counts(self):
        """The real file, sha256 and line; and the line is about the setup file that the runs are submitted with."""
        setup = T.REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/joint139-setup-20261223/setup.in.json"
        with tempfile.TemporaryDirectory() as td:                                # setup.json, made by the submission script's own line
            shutil.copy(setup, td)
            fill, = [x for x in (setup.parent / "submit_remote.sh").read_text().splitlines() if x.startswith("( set -C; sed ")]
            subprocess.run(["bash", "-c", f"stop() {{ exit 1; }}\n{fill}"], env={"PATH": "/usr/bin:/bin", "PW": td}, check=True)
            file = Path(td) / "setup.json"
            self.assertNotEqual(J.sha(file), J.sha(setup))
            self.assertNotIn("@PW@", file.read_text())
            given = T.half_allowed(file)
        self.assertEqual(given["path"], "docs/orchestration/state/v2-20261130/closure139-20261222/FIVE-TRUTHS-AMENDMENT-1.md")
        self.assertEqual((T.REPO / given["path"]).read_text().splitlines()[-1], given["line"])
        self.assertEqual(given["line"], f"TRUTHS-FIVE BOUND setup.in.json {J.sha(setup)} opens the 80 half-simulation files to setup139.py shifts only")

    def test_the_committed_r_line_allows_the_committed_V_only(self):
        folder = "docs/orchestration/state/v2-20261130/joint139-20261223/frozen/"
        v = J.sha(T.REPO / folder / "V.npz")
        given = T.r_allowed(v)
        self.assertEqual(given["path"], folder + "GO-JOINT139-R.txt")
        self.assertEqual((T.REPO / given["path"]).read_text(), given["line"] + "\n")
        self.assertEqual(given["line"].split()[2:4], ["V", v])
        with self.assertRaisesRegex(T.Stop, "the line is for another V"):
            T.r_allowed("0" * 64)


class Affected(Shifts):
    """Amendment 2: 16 of the 81 cells have one value in all three files (NuWro has no simulated events there), so r comes from the changed files."""
    CELLS = range(0, 48, 3)

    def prepare(self):
        p = self.grids / R.FULL[self.G]
        with np.load(p) as z:
            a = {k: z[k] for k in z.files}
        a["nevt_flat"] = np.where(np.isin(R.s5p_truths.fine_cell_of_fine_grid(J.EDGES, R.CEDGES), self.CELLS), 0.0, a["nevt_flat"])
        np.savez(p, **a)
        self.bind()

    def test_r_comes_from_the_changed_files(self):
        with self.assertRaisesRegex(T.Stop, "16 cells are affected, so r needs"):
            self.go("none")
        self.for_r = True
        (self.d / "ratios-r").mkdir(), (self.d / "fits-r").mkdir()
        new = dict(zip(("F", "M2", "M4"), T.rfiles139.build(self.G, self.cells, self.grids, self.out, self.d / "ratios-r")))
        e1, e2 = self.d1 * 0.5 + self.d2 * 0.1, self.d2 * 0.9
        self.steps(e1, e2, ratiofile=new, folder="fits-r")
        res, z = self.go()
        _, n1, n2 = self.expected(np.ones(self.n, bool))
        W = self.V + np.diag(self.var)
        m1, m2 = (np.sqrt(e @ np.linalg.solve(W, e)) for e in (e1, e2))
        self.assertAlmostEqual(res["r"], m1 / m2, places=9)
        self.assertAlmostEqual(res["factor"], max(2, res["r"] / (1 - res["r"])), places=12)
        self.assertAlmostEqual(res["not_used"]["r"], n1 / n2, places=9)
        np.testing.assert_allclose(z["D_J"], self.d1, rtol=1e-7, atol=1e-12 * self.mu.max())      # the shift keeps the step of the unchanged files
        self.assertEqual((res["one_value"]["affected"], res["ratios_for_r_sha256"]), (list(self.CELLS), {f"{t}-{self.G}": J.sha(p) for t, p in new.items()}))
        for n, spoil in enumerate((lambda: self.steps(e1, e2, folder="fits-r", ratiofile=self.ratiofile), lambda: self.steps(e1, e2, ratiofile=new, folder="fits-r", joint139={}),
                                   lambda: self.steps(e1, e2, ratiofile=new, folder="fits-r", code_sha256={"s5e_trace.py": J.sha(T.ND / "s5e_trace.py")}),
                                   lambda: (self.steps(e1, e2, ratiofile=new, folder="fits-r"), new["F"].write_bytes(new["M2"].read_bytes())))):
            spoil()
            with self.assertRaises((T.Stop, ValueError), msg=f"case {n}"):
                self.go(f"bad{n}")

        own = {"eavail_definition": R.MASS, "ratio": f"F-{self.G}", "for_r": False, "code_sha256": self.table}
        self.steps(e1, e2, ratiofile=new, folder="fits-r", only="F", joint139=own)
        with self.assertRaisesRegex(T.Stop, r"not the declared fit \(joint139.for_r\)"):
            T.fit(self.d / f"fits-r/F-{self.G}-for-r.npz", f"F-{self.G}", J.sha(new["F"]), "b" * 64, True)

    test_the_numbers = test_the_evaluation_reads_the_file = test_the_factor = test_no_claim_when_the_last_step_is_not_smaller = None
    test_the_printed_line_has_the_sizes_behind_r = test_a_negative_upper_end_gives_no_shift = test_other_products_are_refused = test_another_v_is_refused = test_no_r_before_the_director_allows_it = None
    test_a_permission_serves_one_v = test_the_code_table_names_the_declared_refinement = test_no_half_pair_is_opened_before_the_closure_line = None


class TooMany(Affected):
    """17 of 81: more than one fifth."""
    CELLS = range(0, 51, 3)

    def test_no_claim_and_no_fit_is_opened(self):
        with mock.patch.object(T, "fit", side_effect=AssertionError("a fit was opened")), mock.patch.object(T, "factor", side_effect=AssertionError("r was computed")):
            res, z = self.go()
        self.assertEqual((res["outcome"], res["factor"], res["r"], res["why"]), ("no claim", None, None, "17 of 81 test cells are affected, more than one fifth"))
        self.assertNotIn("D_J", z)

    test_r_comes_from_the_changed_files = None


class Gibuu(Shifts):
    """GiBUU's shifts use its own cells only."""
    G = "gibuu_cv"

    def test_the_numbers(self):
        dom = np.array([c not in GIBUU_CUT for c in self.sup])
        self.assertTrue(dom.any() and not dom.all())
        res, z = self.go()
        S, n1, n2 = self.expected(dom)
        np.testing.assert_allclose(z["S_J"], S, rtol=1e-8, atol=1e-12 * np.abs(self.mu).max())
        self.assertAlmostEqual(res["r"], n1 / n2, places=9)
        self.assertEqual(res["test_cells"], int(dom.sum()))
        for k in ("S_J", "D_J", "D2_J", "b_J"):
            self.assertFalse(z[k][~dom].any())

    test_other_products_are_refused = test_the_evaluation_reads_the_file = test_another_v_is_refused = None


class Repeat(unittest.TestCase):
    def setUp(self):
        import tempfile
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)
        self.x = np.random.default_rng(1).random(50)
        for k, job, node in (("a", "11", "nid1"), ("b", "12", "nid2")):
            (self.d / k / "started").mkdir(parents=True)
            for s in (5, 6):
                self.write(k, s, job)
                (self.d / k / "started" / f"t_s{s}.{job}.0").write_text(f"{node} 100\n")

    def write(self, k, s, job, x=None, **change):
        m = {"slurm_job": job, "seconds_unfold": float(job), "refinement": {"ran": True, "seconds": float(job), "g_max": 0.9}, "pseudo_seed": s, "capacity": None, "bands": []} | change
        np.savez(self.d / k / f"t_s{s}.npz", xsec_flat=self.x if x is None else x, meta=json.dumps(m))

    def go(self):
        return quiet(T.main, ["repeat", "--a", str(self.d / "a"), "--b", str(self.d / "b"), "--tag", "t", "--seeds", "5:6"])

    def test_equal_runs_pass(self):
        rc, text = self.go()
        self.assertEqual((rc, text[:4]), (0, "PASS"))
        self.assertIn("slurm_job, seconds_unfold, refinement.seconds", text)

    def test_every_other_difference_stops(self):
        last = self.x.copy()
        last[7] = np.nextafter(last[7], 2)
        for kw, name in (({"x": last}, "array xsec_flat"), ({"x": self.x.astype(np.float32)}, "array xsec_flat"), ({"capacity": 1}, "field capacity"), ({"bands": ["x"]}, "field bands"),
                         ({"refinement": {"ran": True, "seconds": 1.0, "g_max": 0.91}}, "field refinement.g_max"), ({"new": None}, "field new")):
            self.write("b", 6, "12", **kw)
            rc, text = self.go()
            self.assertEqual((rc, "1 of 2" in text, name in text), (3, True, True), text)
            self.assertNotIn(repr(float(last[7])), text)

    def test_another_number_type_with_the_same_bytes(self):
        self.write("a", 5, "11", x=np.zeros(50))
        self.write("b", 5, "12", x=np.zeros(50, np.int64))
        self.assertIn("array xsec_flat", self.go()[1])

    def test_the_same_node_is_no_test(self):
        (self.d / "b" / "started" / "t_s5.12.0").write_text("nid1 100\n")
        self.assertIn("same node", self.go()[1])
        (self.d / "b" / "started" / "t_s5.12.0").unlink()
        self.assertIn("start marker", self.go()[1])


if __name__ == "__main__":
    unittest.main()
