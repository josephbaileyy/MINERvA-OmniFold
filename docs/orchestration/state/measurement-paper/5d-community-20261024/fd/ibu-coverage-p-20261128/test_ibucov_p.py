"""Tests for ibucov_p.py on a synthetic tune built with the real COV2D modules (imported at their pins). Nothing here
reads IBUB's, COV2D's or G2R's data. run: OMP_NUM_THREADS=1 ... python3 -I -B test_ibucov_p.py
The repository is found by walking up from this file to the directory holding nd-unfolding/, or from IBUCOV_REPO.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibucov_p as ip  # noqa: E402


def find_repo() -> Path:
    env = os.environ.get("IBUCOV_REPO")
    if env:
        return Path(env)
    for p in HERE.parents:
        if (p / "nd-unfolding").is_dir() and (p / "2d-unfolding").is_dir():
            return p
    raise RuntimeError("repository not found; set IBUCOV_REPO")


REPO = find_repo()
MODS = ip.load_modules(REPO)
GE = ip.grade_exact_fields((REPO / ip.GRADE_EXACT_SRC[0]).read_bytes())
T = "G18"
SCALE = 1e-39     # the real cross sections and errors are ~1e-39 to 1e-40; C_T' ~1e-80
LABEL_UNDER10 = ("IBU10 UNDER-COVERS UNDER OMNIFOLD'S C_T\u2032 "
                 "(APPROXIMATE: OMNIFOLD'S MATRIX, OMNIFOLD'S NULL, OMNIFOLD'S \u0394_b(T))")


def synth(seed: int = 7) -> dict:
    """A synthetic tune: 205 of 224 cells (cell 216 included), an SPD C_T, a null from the matched Gaussian, natures,
    laterals, OmniFold and IBU estimates, and the reference records the OmniFold controls compare against."""
    c, crd, cr, cs, nl = (MODS[k] for k in ("c", "crd", "cr", "cs", "nl"))
    rng = np.random.default_rng(seed)
    rep = np.zeros(224, bool)
    rep[[i for i in range(205) if i != 7] + [c.OUTLIER_CELL]] = True
    assert rep.sum() == 205 and rep[c.OUTLIER_CELL]
    n = 205
    S = SCALE
    Q, _ = np.linalg.qr(rng.normal(size=(n, n)))
    lam = (0.03 * S) ** 2 * np.logspace(0, -11.5, n)          # ill-conditioned, like the real C_T' (kappa ~ 1e11)
    C = (Q * lam) @ Q.T
    C = (C + C.T) / 2
    L = Q * np.sqrt(lam)
    x_T = (1.0 + rng.random(n)) * S
    Cm = np.diag(0.1 * np.diag(C))
    bands = {b: x_T + rng.normal(scale=0.01 * S, size=(2, n)) for b in c.LATERAL_BANDS if b != "Muon_Energy_MINOS"}
    minos_x = x_T + rng.normal(scale=0.01 * S, size=(2, n))
    blocks = {"C_T": C, "C_model_abs": Cm, "rep": rep, "minos_x": minos_x, **{f"band__{b}": v for b, v in bands.items()}}
    seeds = list(c.TOY_SEEDS[T])
    natures = [{"role": "realization", "seed": 1}] + [
        {"role": "toy", "seed": s, "lateral_signs": [int(v) for v in rng.choice([-1, 1], 5)],
         "norm_z": float(rng.normal())} for s in seeds]
    x_true = x_T + rng.normal(scale=0.02 * S, size=(300, n))
    x_of = x_true + 0.003 * S + (rng.normal(size=(300, n)) @ L.T)
    E_ibu10 = 0.005 * S + (rng.normal(size=(300, n)) @ L.T) * 1.5
    E_ibu5 = 0.002 * S + (rng.normal(size=(300, n)) @ L.T)
    null = nl.null_contents([], C, C, n_mc=20000, seed=11)
    D = cs.lateral_deltas(bands, minos_x)
    E_c = np.asarray(cs.errors(x_of, x_true, natures, D, C)[0])
    weak = np.ones(n)
    g = crd.jsonable(cs.score(E_c, C, null, T, [int(i) for i in np.flatnonzero(rep)], weak, [],
                              chol_tol=crd.cholesky_tol(C)["tol"]))
    return {"ibub": {"seeds": np.array(seeds), "flat": np.flatnonzero(rep), "x_true": x_true, "x_of": x_of,
                     "E_of": x_of - x_true, "E_ibu10": E_ibu10, "E_ibu5": E_ibu5},
            "ibub_npz_sha": "a" * 64, "ibub_json": {"errors_npz_sha256": "a" * 64, "controls_failed": []},
            "pseudo_a": {"natures": natures}, "null": {"null": crd.jsonable(null)},
            "score": {"grade": g, "G7": {"chi2_tol": 1e-9},
                      "readouts": {"spread_alone": crd.jsonable(cr.spread_alone(E_c, C, Cm))}},
            "E_committed": E_c, "E_seeds": seeds, "t2a": ip.t2a_split(E_c, C, nl),
            "clip": {"b": {T: {"variance_ratio": {"option_1_clipped": weak.tolist()}}}},
            "blocks": blocks, "blocks_old": copy.deepcopy(blocks)}


BASE = synth()


def fresh() -> dict:
    return copy.deepcopy(BASE)


class Core(unittest.TestCase):
    def stops(self, d, name):
        r = ip.tune_core(T, d, MODS, GE)
        self.assertEqual(r["status"], "INVALID", r.get("why"))
        self.assertIn(name, r["why"])
        self.assertNotIn("readings", r)
        self.assertEqual(r["labels"], {m: "INVALID" for m in ip.METHODS})
        return r

    def test_good_tune(self):
        r = ip.tune_core(T, fresh(), MODS, GE)
        self.assertEqual(r["status"], "OK", r.get("why"))
        self.assertEqual(set(r["readings"]), {"OF", "IBU10", "IBU5"})
        for k in ("10", "5"):
            self.assertIn(ip.APPROX, r["labels"][f"IBU{k}"])
            self.assertTrue(r["labels"][f"IBU{k}"].startswith(f"IBU{k} "))
        self.assertTrue(r["labels"]["OF"].startswith("OMNIFOLD: committed verdict"))
        self.assertTrue(all(v["pass"] for v in r["controls"].values()))
        for name in ("C-PIN-IBUB", "C-SEEDS", "C-FLAT", "C-ID", "C-DELTA", "C-OF", "C-G7", "C-SA", "C-T2A",
                     "C-FINITE-IBU10", "C-FINITE-IBU5"):
            self.assertIn(name, r["controls"])
        self.assertEqual(set(r["R4"]), {"OF", "IBU10", "IBU5"})
        json.dumps(r, allow_nan=False)

    def test_ibu_errors_are_what_they_should_be(self):
        d = fresh()
        r = ip.tune_core(T, d, MODS, GE)
        cs = MODS["cs"]
        D = cs.lateral_deltas({k[6:]: v for k, v in d["blocks"].items() if k.startswith("band__")},
                              d["blocks"]["minos_x"])
        E = np.asarray(cs.errors(d["ibub"]["x_true"] + d["ibub"]["E_ibu10"], d["ibub"]["x_true"],
                                 d["pseudo_a"]["natures"], D, d["blocks"]["C_T"])[0])
        want = ip.t2a_split(E, d["blocks"]["C_T"], MODS["nl"])["split"]["mean_chi2_over_ndf"]
        self.assertAlmostEqual(r["readings"]["IBU10"]["R3"]["split"]["mean_chi2_over_ndf"], want, places=12)
        self.assertAlmostEqual(r["readings"]["IBU10"]["R1"]["chi2_mean_over_ndf"], want, places=9)

    def test_perturbed_surrogate_fails_C_OF(self):
        d = fresh()
        toy = next(n for n in d["pseudo_a"]["natures"] if n["role"] == "toy")
        toy["lateral_signs"][0] *= -1
        self.stops(d, "C-OF")

    def test_swapped_truth_row_fails_C_ID(self):
        d = fresh()
        d["ibub"]["x_true"][[0, 1]] = d["ibub"]["x_true"][[1, 0]]
        self.stops(d, "C-ID")

    def test_wrong_threshold_fails_C_G7(self):
        d = fresh()
        d["null"]["null"]["q_joint"] = 0.30
        self.stops(d, "C-G7")

    def test_wrong_cell_threshold_fails_C_G7(self):
        d = fresh()
        d["null"]["null"]["p_cell"] = [0.2] * 205
        self.stops(d, "C-G7")

    def test_delta_mismatch_fails_C_DELTA(self):
        d = fresh()
        d["blocks_old"]["minos_x"] = d["blocks_old"]["minos_x"] * (1 + 1e-12)
        self.stops(d, "C-DELTA")

    def test_seed_mismatches_fail_C_SEEDS(self):
        for mut in ("npz", "E", "natures"):
            d = fresh()
            if mut == "npz":
                d["ibub"]["seeds"] = d["ibub"]["seeds"] + 1
            elif mut == "E":
                d["E_seeds"] = d["E_seeds"][::-1]
            else:
                toys = [n for n in d["pseudo_a"]["natures"] if n["role"] == "toy"]
                toys[0]["seed"], toys[1]["seed"] = toys[1]["seed"], toys[0]["seed"]
            self.stops(d, "C-SEEDS")

    def test_flat_mismatch_fails_C_FLAT(self):
        d = fresh()
        d["ibub"]["flat"] = d["ibub"]["flat"][::-1]
        self.stops(d, "C-FLAT")

    def test_ibub_record_fails_C_PIN_IBUB(self):
        d = fresh()
        d["ibub_json"]["controls_failed"] = ["C-OF"]
        self.stops(d, "C-PIN-IBUB")
        d = fresh()
        d["ibub_npz_sha"] = "b" * 64
        self.stops(d, "C-PIN-IBUB")

    def test_t2a_reference_mismatch_fails_C_T2A(self):
        d = fresh()
        d["t2a"]["split"]["share_of_ebar_Cplus_ebar"] *= 1 + 1e-8
        self.stops(d, "C-T2A")
        d = fresh()
        d["t2a"]["by_rank"]["cumulative_at"]["73"]["f"] *= 1 + 1e-8
        self.stops(d, "C-T2A")

    def test_spread_reference_mismatch_fails_C_SA(self):
        d = fresh()
        d["score"]["readouts"]["spread_alone"]["pull_sd"][3] *= 1 + 1e-9
        self.stops(d, "C-SA")

    def test_nonfinite_ibu_fails(self):
        d = fresh()
        d["ibub"]["E_ibu5"][5, 7] = np.nan
        self.stops(d, "C-FINITE-IBU5")

    def test_small_relative_miss_fails_C_OF(self):
        d = fresh()
        d["E_committed"] = d["E_committed"] * (1 + 1e-6)
        self.stops(d, "C-OF")

    def test_failed_tune_keeps_the_controls_that_ran(self):
        d = fresh()
        d["t2a"]["split"]["share_of_ebar_Cplus_ebar"] *= 1 + 1e-6
        r = self.stops(d, "C-T2A")
        for name in ("C-SEEDS", "C-ID", "C-OF", "C-G7", "C-SA"):
            self.assertTrue(r["controls"][name]["pass"], name)
        self.assertFalse(r["controls"]["C-T2A"]["pass"])

    def test_a_grader_refusal_is_an_invalid_tune(self):
        orig = MODS["cs"].score

        def refuse(*a, **k):
            raise RuntimeError("Cholesky cross-check")
        MODS["cs"].score = refuse
        try:
            r = ip.tune_core(T, fresh(), MODS, GE)
        finally:
            MODS["cs"].score = orig
        self.assertEqual(r["status"], "INVALID")
        self.assertIn("RuntimeError", r["why"])

    def test_no_ibu_number_before_the_omnifold_controls(self):
        d = fresh()
        d["score"]["G7"]["chi2_tol"] = 0.0
        d["score"]["grade"]["chi2_mean_over_ndf"] *= 1.01
        calls = []
        orig = MODS["cs"].score
        MODS["cs"].score = lambda *a, **k: (calls.append(1), orig(*a, **k))[1]
        try:
            self.stops(d, "C-G7")
        finally:
            MODS["cs"].score = orig
        self.assertEqual(len(calls), 1)


class Pieces(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(ip.label({"verdict": "UNDER-COVERS"}, "10"), LABEL_UNDER10)
        self.assertEqual(ip.label({"verdict": "COVERS", "weakened_pass": []}, "5"),
                         LABEL_UNDER10.replace("IBU10 UNDER-COVERS", "IBU5 COVERS"))
        self.assertIn("weakened cells [29]", ip.label({"verdict": "COVERS", "weakened_pass": [29]}, "5"))
        self.assertEqual(ip.label({"verdict": "INVALID"}, "10"), "INVALID")
        self.assertEqual(ip.label({}, "10"), "INVALID")

    def test_t2a_split_identities(self):
        d = fresh()
        r = ip.t2a_split(d["E_committed"], d["blocks"]["C_T"], MODS["nl"])
        s = r["split"]
        self.assertAlmostEqual(sum(r["by_rank"]["b_k"]), s["ebar_Cplus_ebar"], delta=1e-9 * s["mean_chi2"])
        self.assertAlmostEqual(sum(r["by_rank"]["f_k"]), s["trace_Cplus_S"], delta=1e-9 * s["mean_chi2"])
        self.assertAlmostEqual(s["ebar_Cplus_ebar"] + s["trace_Cplus_S"], s["mean_chi2"], delta=1e-9 * s["mean_chi2"])
        self.assertEqual(set(r["by_rank"]["cumulative_at"]), {"73", "139", str(s["ndf"])})

    def test_t2a_split_against_an_independent_computation(self):
        d = fresh()
        E, C = d["E_committed"], d["blocks"]["C_T"]
        r = ip.t2a_split(E, C, MODS["nl"])
        lam, V = np.linalg.eigh(C)
        idx = np.argsort(lam)[::-1]
        lam, V = lam[idx], V[:, idx]
        keep = lam > 1e-12 * lam[0]
        lam, V = lam[keep], V[:, keep]
        ebar = E.mean(axis=0)
        b = (V.T @ ebar) ** 2 / lam
        lo = np.asarray(r["by_rank"]["lambda_over_lambda1"])
        self.assertEqual(lo[0], 1.0)
        self.assertTrue(np.all(np.diff(lo) <= 0))
        self.assertTrue(np.allclose(r["by_rank"]["b_k"], b, rtol=1e-8, atol=0))
        self.assertAlmostEqual(r["by_rank"]["cumulative_at"]["73"]["b"], float(b[:73].sum()),
                               delta=1e-8 * float(b[:73].sum()))
        s = r["split"]
        self.assertAlmostEqual(s["share_of_ebar_Cplus_ebar"], s["ebar_Cplus_ebar"] / s["mean_chi2"], places=14)
        self.assertNotAlmostEqual(s["share_of_ebar_Cplus_ebar"], s["trace_Cplus_S"] / s["mean_chi2"], places=6)

    def test_t2a_matches_detects_by_rank(self):
        d = fresh()
        ref = copy.deepcopy(d["t2a"])
        ref["by_rank"]["b_k"][5] *= 1 + 1e-6
        self.assertIn("by_rank.b_k", ip.t2a_matches(d["t2a"], ref))

    def test_spread_chi2_uses_C_minus_C_model(self):
        d = fresh()
        E, C, Cm = d["E_committed"], d["blocks"]["C_T"], d["blocks"]["C_model_abs"]
        s = ip.spread(E, C, Cm, MODS["cr"], MODS["nl"])
        chi2, ndf = MODS["nl"].chi2_nonnull(E, C - Cm)
        self.assertAlmostEqual(s["summary"]["chi2_over_ndf"], float(chi2.mean() / ndf),
                               delta=1e-12 * float(chi2.mean() / ndf))
        chi2c, ndfc = MODS["nl"].chi2_nonnull(E, C)
        self.assertGreater(abs(s["summary"]["chi2_over_ndf"] - float(chi2c.mean() / ndfc)),
                           1e-6 * float(chi2c.mean() / ndfc))

    def test_t2a_matches_detects_key_set(self):
        d = fresh()
        ref = copy.deepcopy(d["t2a"])
        ref["by_rank"]["cumulative_at"]["999"] = {"b": 0.0, "f": 0.0}
        self.assertIn("by_rank.cumulative_at keys", ip.t2a_matches(d["t2a"], ref))
        self.assertEqual(ip.t2a_matches(d["t2a"], d["t2a"]), [])

    def test_spread_summary(self):
        d = fresh()
        s = ip.spread(d["E_committed"], d["blocks"]["C_T"], d["blocks"]["C_model_abs"], MODS["cr"], MODS["nl"])
        p = np.asarray(s["spread_alone"]["p_hat"])
        self.assertEqual(s["summary"]["median_p_hat"], float(np.median(p)))
        self.assertEqual(s["summary"]["min_p_hat"], float(p.min()))
        self.assertTrue(s["summary"]["threshold"].startswith("none"))

    def test_rel_close(self):
        self.assertFalse(ip.rel_close([1e-40], [1e-40 * (1 + 1e-6)], 1e-12))
        self.assertTrue(ip.rel_close([1e-40], [1e-40 * (1 + 1e-14)], 1e-12))
        self.assertTrue(ip.rel_close([1.0, 2.0], [1.0, 2.0], 0))
        self.assertFalse(ip.rel_close([1.0], [1.0, 2.0], 1))
        self.assertFalse(ip.rel_close([1.0 + 1e-9], [1.0], 1e-12))
        self.assertTrue(ip.rel_close([0.0], [0.0], 1e-12))

    def test_grade_exact_fields_from_real_source(self):
        self.assertEqual(GE, ("ndf", "counts", "k_cell", "cell_flag", "joint_count", "k_joint", "flagged_cells",
                              "verdict"))
        with self.assertRaises(ip.Stop):
            ip.grade_exact_fields(b"X = 1\n")

    def test_pinned(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "f"
            p.write_bytes(b"abc")
            self.assertEqual(ip.pinned(p, ip.sha(b"abc")), b"abc")
            with self.assertRaises(ip.Stop):
                ip.pinned(p, "0" * 64)

    def test_fd_1b_mc_is_the_pinned_file(self):
        import fd_1b_mc
        self.assertEqual(Path(fd_1b_mc.__file__).resolve(), (REPO / "nd-unfolding/fd_1b_mc.py").resolve())

    def test_modules_pins_hold_in_this_repo(self):
        for rel, want in ip.MODULES.items():
            self.assertEqual(ip.sha((REPO / rel).read_bytes()), want, rel)
        self.assertEqual(ip.sha((REPO / ip.GRADE_EXACT_SRC[0]).read_bytes()), ip.GRADE_EXACT_SRC[1])

    def test_committed_pins_hold_in_this_repo(self):
        for t in ip.TUNES:
            for k, (rel, want) in ip.COMMITTED[t].items():
                self.assertEqual(ip.sha((REPO / ip.FD / rel).read_bytes()), want, f"{t} {k}")

    def test_write_refuses_nonfinite_and_unserializable(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.json"
            for bad in (float("nan"), np.float64("inf"), object()):
                self.assertEqual(ip.write({"status": "OK", "x": bad}, out), 8)
                rec = json.loads(out.read_text())
                self.assertEqual(rec["status"], "STOP")
                self.assertIn("C-FINITE", rec["why"])
            self.assertEqual(ip.write({"status": "OK", "x": 1.0}, out), 0)
            self.assertEqual(ip.write({"status": "STOP", "x": 1.0}, out), 8)

    def test_a_planted_fd_1b_mc_is_refused(self):
        saved = sys.modules.pop("fd_1b_mc")
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "fd_1b_mc.py").write_text("PLANTED = True\n")
            sys.path.insert(0, td)
            try:
                with self.assertRaises(ip.Stop) as cm:
                    ip.load_modules(REPO)
                self.assertIn("fd_1b_mc", str(cm.exception))
            finally:
                sys.path.remove(td)
                sys.modules["fd_1b_mc"] = saved


class Cli(unittest.TestCase):
    def run_cli(self, args, env_extra):
        env = {k: v for k, v in os.environ.items() if not k.endswith("_NUM_THREADS") and k != "VECLIB_MAXIMUM_THREADS"}
        env.update(env_extra)
        return subprocess.run([sys.executable, "-I", "-B", str(HERE / "ibucov_p.py"), *args], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def test_any_set_thread_variable_stops(self):
        for var in ip.THREAD_VARS:
            for val in ("1", "4"):
                with tempfile.TemporaryDirectory() as td:
                    out = Path(td) / "o.json"
                    r = self.run_cli(["--repo", str(REPO), "--blocks-dir", td, "--out", str(out)], {var: val})
                    self.assertEqual(r.returncode, 8, r.stdout.decode())
                    rec = json.loads(out.read_text())
                    self.assertIn("thread variable is set", rec["why"])
                    self.assertEqual(rec["threads"][var], val)

    def test_missing_blocks_marks_both_tunes_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "o.json"
            r = self.run_cli(["--repo", str(REPO), "--blocks-dir", td, "--out", str(out)], {})
            self.assertEqual(r.returncode, 8, r.stdout.decode())
            rec = json.loads(out.read_text())
            self.assertEqual(rec["stopped_tunes"], ["AR23", "G18"])
            self.assertTrue(all(rec["tunes"][t]["status"] == "INVALID" for t in ("AR23", "G18")))
            self.assertEqual(rec["threads"], {k: None for k in ip.THREAD_VARS})
            env = rec["env"]
            self.assertEqual(set(env["thread_vars_unset"]), set(ip.THREAD_VARS))
            self.assertIn("openblas configuration", env["blas"])
            self.assertEqual(env["numpy"], np.__version__)


if __name__ == "__main__":
    unittest.main(verbosity=2)
