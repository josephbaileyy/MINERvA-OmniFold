"""Tests of the measuring stick (stick.py) on FD-PRR's made-up events: no LightGBM, no ROOT, no cluster.

Run: python3 -B -m unittest nd-unfolding/stick_fit/test_stick.py
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stick as S  # noqa: E402

REPO = S.REPO
sys.path.insert(1, str(REPO / "nd-unfolding" / "prior_retention"))
import test_prr as TP  # noqa: E402  (FD-PRR's made-up inputs, laid out as on the cluster)

P, R = S.P, S.R
KS = (5, 20, 200, 300, 400, 500)


@contextlib.contextmanager
def cluster(d: Path, ks=KS, seeds=(1, 2, 3)):
    """FD-PRR's fixture with every path protected, as on the cluster; only the content pins of the made-up inputs and
    the lengths of the runs are replaced."""
    import ibu1
    import ref_g1
    import s5p_universe
    with TP.route2_fixture(d) as fx:
        real = ibu1.load_inputs

        def load_inputs(prod, icfg, npz, bkg):
            pins = {**icfg["inputs"], "of_inputs_5d_sha256": fx.npz_sha, "bkg_dump_sha256": P.sha256_path(bkg)}
            return real(prod, {**icfg, "inputs": pins}, npz, bkg)
        cwd = os.getcwd()
        os.chdir(REPO)
        try:
            with mock.patch.object(ref_g1, "PROTECTED", tuple(ref_g1.PROTECTED) + (d,)), \
                    mock.patch.object(ibu1, "load_inputs", load_inputs), \
                    mock.patch.object(s5p_universe, "check_alignment", lambda *x, **k: {}), \
                    mock.patch.object(S, "KS", ks), mock.patch.object(S, "NOISE_SEEDS", seeds):
                yield fx
        finally:
            os.chdir(cwd)


def call(*argv) -> tuple:
    so, se = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
        rc = S.main([str(a) for a in argv])
    return rc, so.getvalue(), se.getvalue()


def inputs(d: Path) -> tuple:
    return "--queue-dir", d / "queues", "--stage", d / "stage.json"


def setup_of(d: Path) -> S.Setup:
    stage, a4 = json.loads((d / "stage.json").read_text()), json.loads((d / R.STAGE_A4).read_text())
    return S.Setup(d / "queues", stage, a4, R.rho_copies(a4, Path(stage["dest"])), d / "scratch")


class Pins(unittest.TestCase):
    def test_the_configs_and_pins_are_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(HERE / "make_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "agrees"))

    def test_only_the_four_known_programs_changed(self):
        import make_pins
        old = {**P.CODE_PINS, **R.CODE_PINS}
        changed = {k for k in old if k in S.CODE_PINS and S.CODE_PINS[k] != old[k]}
        self.assertEqual(changed, set(make_pins.CHANGED))
        self.assertEqual(set(old) - set(S.CODE_PINS), {"nd-unfolding/ibu1/config.json"})  # replaced by ours
        with mock.patch.object(make_pins, "CHANGED", make_pins.CHANGED[:3]), self.assertRaises(SystemExit):
            make_pins.make()
        for ours, theirs in (("ibu1-config.json", "ibu1/config.json"), ("ref_g1-config.json", "ref_g1/config.json")):
            a = json.loads((HERE / ours).read_text())
            b = json.loads((REPO / "nd-unfolding" / theirs).read_text())
            pa, pb = a.pop("code_sha256"), b.pop("code_sha256")
            changed = {k for k in pa if pb.get(k) != pa[k]} - {"nd-unfolding/stick_fit/ibu1-config.json"}
            self.assertLessEqual(changed, set(make_pins.CHANGED))
            a.pop("ibu1_config", None), b.pop("ibu1_config", None)
            self.assertEqual(a, b)

    def test_a_changed_program_is_refused(self):
        with mock.patch.dict(S.CODE_PINS, {"nd-unfolding/ibu1/ibu1.py": "0" * 64}):
            with self.assertRaises(P.Refused):
                P.check_pins(S.CODE_PINS)


class Declared(unittest.TestCase):
    def test_what_the_declaration_fixes(self):
        self.assertEqual(S.KS, (5, 20, 200, 2000, 50000, 100000))
        self.assertEqual((S.GAIN, S.END_FRACTION, S.START_TOL, S.WIDE_TOL), (0.75, 0.1, 1e-6, 1e-10))
        self.assertEqual(set(S.TRUTHS), set(P.TRUTHS) - {"nominal", "A7_mnvtune"})
        self.assertEqual((len(S.TRUTHS), S.NOISE_TRUTHS, len(S.NOISE_SEEDS)), (10, ("A7_gibuu", "q3"), 100))
        self.assertEqual(int(np.prod([len(S.MIDDLE[a]) - 1 for a in S.AXES])), 768)

    def test_our_loop_is_the_declarations_table(self):
        prr = json.loads((REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/read/"
                          "cluster/readout.json").read_text())
        for level, want in (("B0", 4.1), ("C400", 3.3)):
            v = S.rms([prr["table"][f"{level}/{t}/s991000"]["rms_b"] for t in S.TRUTHS])
            self.assertEqual(round(100 * v, 1), want)
        self.assertEqual(round(100 * S.rms([prr["ibu"][f"K200/{t}/s991000"]["rms_b"] for t in S.TRUTHS]), 1), 16.0)


class FirstRound(unittest.TestCase):
    """The whole first round through ``main``, beside FD-PRR's own route 2 on the same made-up events."""

    @classmethod
    def setUpClass(cls):
        cls.d = d = Path(cls.enterClassContext(tempfile.TemporaryDirectory())).resolve()
        cls.enterClassContext(cluster(d))  # open for the whole class: some tests build experiments of their own
        cls.rc, cls.out, cls.err = call("fit", *inputs(d), "--out", d / "fit", "--workers", 2)
        s = cls.setup = setup_of(d)
        cls.e = {t: s.experiment(t) for t in ("nominal", "q3")}
        import ref_g1
        cls.ref = {t: ref_g1.unfold_experiment(s.gw, e["half"], e["exp"]["two"], [5, 200])[0]["F_fold"]
                   for t, e in cls.e.items()}
        cls.rec = json.loads((d / "fit" / "fit.json").read_text())
        with np.load(d / "fit" / "fit.npz") as z:
            cls.a = {k: z[k] for k in z.files}

    def test_it_runs_under_the_read_guard(self):
        self.assertEqual((self.rc, self.err), (0, ""))
        self.assertEqual(json.loads(self.out)["fits"], 3 * 11 * 2)
        self.assertFalse((self.d / "fit" / "scratch").exists())
        self.assertEqual(len([k for k in self.a if k.startswith("F__")]), 66)

    def test_every_fit_is_saved_as_it_ends(self):
        parts = self.d / "fit" / "parts"
        fits = {k[3:]: v for k, v in self.a.items() if k.startswith("F__")}
        self.assertEqual({p.name for p in parts.iterdir()}, {f"{k}.npz" for k in fits} | {"truths.npz", "start.json"})
        for k, want in fits.items():
            with np.load(parts / f"{k}.npz") as z:
                self.assertTrue(np.array_equal(z["F"], want))
                self.assertEqual(float(z["seconds"]), self.rec["seconds"][k.replace("__", "/")])
        with np.load(parts / "truths.npz") as z:
            self.assertEqual(set(z.files), {k for k in self.a if k.startswith("X__")})
            self.assertTrue(all(np.array_equal(z[k], self.a[k]) for k in z.files))
        start = json.loads((parts / "start.json").read_text())
        self.assertEqual(start, {**{k: v for k, v in self.rec.items() if k != "fit_npz_sha256"}, "seconds": {}})

    def test_a_fit_that_fails_leaves_the_finished_ones(self):
        def two_then_stop(jobs, workers):
            for n in list(jobs)[:2]:
                yield n, jobs[n](), 0.0
            raise KeyboardInterrupt
        out = self.d / "stopped"
        out.mkdir()
        with mock.patch.object(S, "run_jobs", two_then_stop), self.assertRaises(KeyboardInterrupt):
            S.fit(self.setup, out, 1)
        done = sorted(p.name for p in (out / "parts").iterdir())
        self.assertEqual(done, ["T2__nominal__same.npz", "T2__nominal__two.npz", "start.json", "truths.npz"])
        for n in done[:2]:
            with np.load(out / "parts" / n) as z:
                self.assertTrue(np.array_equal(z["F"], self.a[f"F__{n[:-4]}"]))
        self.assertFalse((out / "fit.npz").exists())

    def test_the_wide_grid_is_fd_prrs_fit_bitwise(self):
        for t in self.e:
            got = self.a[f"F__wide__{t}__two"]
            np.testing.assert_array_equal(got[[KS.index(5), KS.index(200)]], self.ref[t])

    def test_the_start_returns_its_truth_with_the_same_events(self):
        for g in S.GRIDS:
            f, x = self.a[f"F__{g}__nominal__same"], self.a["X__nominal__same"]
            self.assertLess(np.max(np.abs(f / x - 1)), 1e-6, g)
            self.assertGreater(np.max(np.abs(self.a[f"F__{g}__nominal__two"] / self.a["X__nominal__two"] - 1)), 1e-4)

    def test_the_truth_of_the_same_events_is_half_as_own(self):
        """No control on the real inputs would show a wrong truth here."""
        import s5c_pseudo
        s = self.setup
        for t in ("q3", "W1"):
            seen = R.capture(t, s.lines[(t, P.PRIMARY_SEED)], s.cache, self.d / "scratch2", s.rho)
            is_b = s5c_pseudo.half_mask(s.inputs["MCgen"].shape[0], seen["split"])
            want = s.gw.functionals(s.lib.s5n.true_xsec(s.inputs, ~is_b, seen["r"]))
            np.testing.assert_allclose(self.a[f"X__{t}__same"], want, rtol=1e-12)
            self.assertGreater(np.max(np.abs(want / self.a["X__nominal__same"] - 1)), 1e-3)

    def test_a_response_that_changes_with_the_truth_is_refused(self):
        with mock.patch.object(S, "same_problem", lambda a, b: False), mock.patch.object(S, "TRUTHS", ("q3",)):
            with self.assertRaisesRegex(S.Refused, "changed with the truth"):
                S.fit(self.setup, self.d, 1)
        s, e = self.setup, self.e["q3"]
        a = S.problem(s.did, s.worlds["wide"], e["half"], e["exp"]["two"])
        self.assertTrue(S.same_problem(a, a))
        self.assertFalse(S.same_problem(a, {**a, "b": a["b"] + 1}))
        self.assertFalse(S.same_problem(a, {**a, "R": a["R"] * 2}))

    def test_a_cell_without_events_is_named_with_its_share(self):
        s, e = self.setup, self.e["nominal"]
        pb = S.problem(s.did, s.worlds["wide"], e["half"], e["exp"]["two"])
        k = int(np.argmax(pb["prior"]))
        keep = np.ones(pb["grid"].n_cells)
        keep[k] = 0
        from scipy import sparse
        w = S.widths(s.did, s.gw.U, {**pb, "R": (pb["R"] @ sparse.diags(keep)).tocsr()})
        self.assertIn(int(pb["grid"].coarse_id[k]), w["cells_without_events"])
        share = s.did.share_matrix(pb["grid"], pb["u_fine"])
        maps = np.asarray(share.T.dot((s.gw.U != 0).astype(float).T)).T
        np.testing.assert_allclose(w["share_without_events"], maps[:, k] * pb["prior"][k] / (maps @ pb["prior"]), atol=1e-12)

    def test_same_events_uses_half_a_only(self):
        e, exp = self.e["q3"], self.e["q3"]["exp"]
        a = e["half"].rows
        ok = self.setup.inputs["pass_reco"][a] & (self.setup.gw.rflat[a] >= 0)
        n = int(ok.sum())
        np.testing.assert_array_equal(exp["same"]["obs"][:n], self.setup.inputs["MCreco"][a][ok])
        np.testing.assert_array_equal(exp["same"]["obs"][n:], exp["two"]["tmpl"])
        self.assertTrue(np.any(exp["same"]["obs_counts"][:n] != exp["two"]["w_reco"][ok]))  # the tilt is in
        np.testing.assert_array_equal(self.e["nominal"]["exp"]["same"]["obs_counts"][:n],
                                      self.e["nominal"]["exp"]["two"]["w_reco"][ok])  # and nothing at the start

    def test_the_fit_gains_likelihood_with_every_printed_iteration(self):
        s = self.setup
        for g, w in s.worlds.items():
            pb = S.problem(s.did, w, self.e["q3"]["half"], self.e["q3"]["exp"]["same"])
            last = -np.inf
            for t in S.fit_counts(s.did, pb, pb["y"], KS):
                mu = pb["R"] @ t + pb["b"]
                ok = pb["y"] > 0
                self.assertTrue(np.all(mu[ok] > 0))
                lnl = float(np.sum(pb["y"][ok] * np.log(mu[ok])) - mu.sum())
                self.assertGreaterEqual(lnl, last - 1e-9 * abs(lnl))
                last = lnl

    def test_every_grid_holds_the_sixteen_cells(self):
        wide = self.rec["edges"]["wide"]
        for g, e in self.rec["edges"].items():
            for a, b in zip(e, wide):
                self.assertLessEqual(set(b), set(a), g)
        self.assertEqual([len(x) - 1 for x in self.rec["edges"]["wide"]], [2] * 5)

    def test_a_grid_that_cuts_across_a_cell_is_refused(self):
        s = self.setup
        contract = json.loads((REPO / s.lib.ibu1_cfg["contract"]["path"]).read_text())
        j = [contract["measurement"]["partition_J"]["edges"][a] for a in S.AXES]
        w = S.grid_worlds(s.did, s.gw, {"wide": s.edges["wide"], "T1": j})["T1"]
        with self.assertRaisesRegex(S.Refused, "divided"):
            S.check_nested(w, "T1")
        for g, w in s.worlds.items():
            S.check_nested(w, g)
        real = S.grid_edges
        with mock.patch.object(S, "grid_edges", lambda *x: {**real(*x), "T2": j}):
            with self.assertRaisesRegex(S.Refused, "T2: a truth bin is divided"):
                setup_of(self.d)

    def test_the_widths_are_fd_prrs(self):
        s, sink = self.setup, []
        import ref_g1
        with R.capture_ibu(s.did, sink):
            ref_g1.unfold_experiment(s.gw, self.e["nominal"]["half"], self.e["nominal"]["exp"]["two"], [1])
        want = R.r_id(s.did, s.gw.U, sink)["sigma_rel"]
        got = self.rec["widths"]["wide"]
        for a, b, c in zip(got["sigma_rel"], want, got["constrained_rel"]):
            if np.isfinite(b):
                self.assertAlmostEqual(a / b, 1, places=9)
                self.assertAlmostEqual(c / b, 1, places=6)
            else:
                self.assertIsNone(a)
                self.assertTrue(np.isfinite(c))
        self.assertEqual(len(got["share_without_events"]), 16)

    def test_the_folder_is_never_used_twice(self):
        rc, _, err = call("fit", *inputs(self.d), "--out", self.d / "fit")
        self.assertEqual(rc, 2)
        self.assertIn("exists", err.lower())


class Noise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name).resolve()
        with cluster(d):
            cls.rc, cls.out, cls.err = call("noise", *inputs(d), "--out", d / "n", "--grids", "wide,middle", "--workers", 2)
            cls.setup = setup_of(d)
            cls.e = cls.setup.experiment("q3")
        cls.rec = json.loads((d / "n" / "noise.json").read_text()) if cls.rc == 0 else None

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_it_runs_and_factors_of_one_change_nothing(self):
        self.assertEqual((self.rc, self.err), (0, ""))
        self.assertEqual(set(self.rec["ones_max_rel"].values()), {0.0})
        with np.load(self.d / "n" / "noise.npz") as z:
            f = z["F__middle__q3"]
            self.assertEqual(f.shape, (3, 2, 16))
            self.assertGreater(float(np.std(f[:, -1], axis=0).max()), 0)
            self.assertFalse(np.array_equal(f[0], f[1]))

    def test_the_efficiency_correction_has_no_noise(self):
        """KNOWN_ISSUES 113: with only the simulation's truth weights resampled in one direction, the correction stays."""
        import s5c_unfold
        rep = S.replica(self.setup, self.e, 1)
        self.assertIs(rep["obs"], self.e["exp"]["same"]["obs"])  # the noisy copies are of the same-events data
        self.assertFalse(np.array_equal(rep["w_truth"], self.e["half"].w_truth))
        np.testing.assert_array_equal(s5c_unfold.completeness_weights(rep), self.e["half"].w_truth)
        seen, real = [], S.to_cells

        def spy(did, world, pb, traj, comp):
            seen.append(comp)
            return real(did, world, pb, traj, comp)
        with mock.patch.object(S, "to_cells", spy):
            S.noisy_fit(self.setup, self.e, ("wide",), 1, (5,))
        np.testing.assert_array_equal(seen[0], self.e["u_fine"])

    def test_a_noisy_copy_resamples_data_simulation_and_background(self):
        s, e, seen, real = self.setup, self.e, [], S.problem

        def spy(*a):
            seen.append(real(*a))
            return seen[-1]
        with mock.patch.object(S, "problem", spy):
            S.noisy_fit(s, e, ("wide",), 1, (5,))
        got, base = seen[0], real(s.did, s.worlds["wide"], e["half"], e["exp"]["same"])
        rep = s.lib.s5n.bootstrap_replica(e["exp"]["same"], 1)
        self.assertFalse(np.array_equal(got["prior"], base["prior"]))
        self.assertGreater(abs(got["R"] - base["R"]).max(), 0)
        np.testing.assert_array_equal(got["y"], s.gw.reco_hist(rep["obs"], rep["obs_counts"]))
        self.assertFalse(np.array_equal(got["y"], base["y"]))
        import ibu1
        only_mc = real(s.did, s.worlds["wide"], ibu1.Half(e["half"].rows, rep["w_truth"], rep["w_reco"]),
                       {**rep, "tmpl_w": e["exp"]["same"]["tmpl_w"]})
        np.testing.assert_allclose(got["b"] - only_mc["b"], s.gw.reco_hist(rep["tmpl"], rep["tmpl_w"])
                                   - s.gw.reco_hist(rep["tmpl"], e["exp"]["same"]["tmpl_w"]), atol=1e-9)
        self.assertFalse(np.array_equal(got["b"], only_mc["b"]))

    def test_the_last_two_iterations_and_the_same_events_truth_are_kept(self):
        self.assertEqual(self.rec["ks"], list(KS[-2:]))
        with np.load(self.d / "n" / "noise.npz") as z:
            np.testing.assert_array_equal(z["X__q3"], self.e["X"]["same"])
            self.assertFalse(np.array_equal(z["X__q3"], self.e["X"]["two"]))

    def test_a_failed_control_stops_before_any_noisy_fit(self):
        for wrong in (1 + 1e-9, float("nan")):
            made, real = [], S.noisy_fit

            def spoilt(setup, e, grids, b, ks):
                made.append(b)
                return {g: (v * wrong if e is self.e and g == "middle" else v)
                        for g, v in real(setup, e, grids, b, ks).items()}
            out = self.d / f"n{wrong}"
            out.mkdir()
            with mock.patch.object(S, "noisy_fit", spoilt), mock.patch.object(S, "KS", KS), \
                    mock.patch.object(self.setup, "experiment", lambda t: self.e if t == "q3" else dict(self.e)):
                with self.assertRaisesRegex(S.Refused, "every factor one"):
                    S.noise(self.setup, out, ("wide", "middle"), 1)
            self.assertEqual(made, [None, None])

    def test_a_copy_without_its_weights_is_refused(self):
        real = S.replica

        def lost(*a):
            rep = real(*a)
            rep["w_truth_comp"] = rep["w_truth"]
            return rep
        with mock.patch.object(S, "replica", lost), self.assertRaisesRegex(S.Refused, "un-resampled"):
            S.noisy_fit(self.setup, self.e, ("wide",), 1, (5,))

    def test_an_unknown_grid_is_refused_before_anything_is_made(self):
        for g in ("T1", "wide,wide", ""):
            rc, _, err = call("noise", *inputs(self.d), "--out", self.d / "no", "--grids", g)
            self.assertEqual(rc, 2)
            self.assertIn("grid", err)
            self.assertFalse((self.d / "no").exists())


class Read(unittest.TestCase):
    """The first round's rule on made-up results, in every direction."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.readout = self.d / "readout.json"
        loop = {f"B0/{t}/s991000": {"rms_b": 0.04} for t in S.TRUTHS}
        larger = {f"C400/{t}/s991000": {"rms_b": 0.03} for t in S.TRUTHS}
        self.readout.write_text(json.dumps({"table": {**loop, **larger}, "ibu": {
            f"K{k}/{t}/s991000": {"rms_b": 0.05} for k in (5, 200) for t in S.TRUTHS}}))
        self.last = {"wide": 0.05, "middle": 0.05, "T2": 0.05}
        self.move = {"wide": 0.0, "middle": 0.0, "T2": 0.0}
        self.start, self.two, self.early, self.mover = dict.fromkeys(S.GRIDS, 0.0), 0.05, 0.05, "W3"
        self.odd = {}  # (truth, iteration index): another bias on the wide grid with two halves
        self.uneven = {t: 0.8 if i % 2 else 1.36 ** 0.5 for i, t in enumerate(S.TRUTHS)}  # rms 1, mean below 1

    def tearDown(self):
        self.tmp.cleanup()

    def result(self, **change):
        f = self.d / f"fit{len(list(self.d.iterdir()))}"
        f.mkdir()
        x0, a = np.full(16, 2.0), {}
        for i, t in enumerate((S.START, *S.TRUTHS)):
            x = x0 + 0.1 * i  # a bias is measured in units of the start's truth, not of its own
            for ev in S.EVENTS:
                a[f"X__{t}__{ev}"] = x
                for g in S.GRIDS:
                    b = np.full((6, 16), self.last[g] * self.uneven.get(t, 1) if ev == "same" else self.two)
                    if t == S.START:
                        b[:] = self.start[g] if ev == "same" else 0.001
                    if ev == "same":
                        b[:-2] = self.early
                    for (tt, k), v in self.odd.items():
                        if (g, t, ev) == ("wide", tt, "two"):
                            b[k] = v
                    if ev == "same":
                        b[-2, 3] -= self.move[g] if t == self.mover else 0
                    a[f"F__{g}__{t}__{ev}"] = x + x0 * b
        S.write(f / "fit.npz", a)
        w = {"constrained_rel": [0.01] * 16}
        rec = {"ks": list(S.KS), "truths": [S.START, *S.TRUTHS], "widths": {g: w for g in S.GRIDS},
               "code": S.code_used(),
               "fit_npz_sha256": P.sha256_path(f / "fit.npz"), **change}
        (f / "fit.json").write_text(json.dumps(rec))
        return S.read(f, self.readout, P.sha256_path(self.readout))

    def test_no_grid_passes(self):
        r = self.result()
        self.assertEqual({g: v["first_round"] for g, v in r["grids"].items()}, dict.fromkeys(S.GRIDS, "out"))
        self.assertEqual(r["outcome"], "At the ten truths we tried, no binned fit on our three grids does better at our exposure.")

    def test_a_quarter_less_bias_passes_and_a_little_more_doesnt(self):
        self.last["T2"] = 0.0299
        self.assertEqual(self.result()["outcome"], "noisy fits next, with their own form: T2")
        self.last["T2"] = 0.0301
        self.assertEqual(self.result()["grids"]["T2"]["first_round"], "out")

    def test_a_grid_that_still_moves_cant_pass(self):
        self.last["T2"], self.move["T2"] = 0.01, 0.0011
        r = self.result()
        self.assertEqual(r["grids"]["T2"]["first_round"], "undecided: not at its end")
        self.assertTrue(r["outcome"].endswith("Undecided, because not at its end: T2."))
        self.assertAlmostEqual(r["beside_the_outcome"]["T2"]["largest_move_of_a_cell"], 0.0011)
        self.mover = S.START
        self.assertEqual(self.result()["grids"]["T2"]["first_round"], "undecided: not at its end")
        self.move["T2"] = 0.0009
        r = self.result()
        self.assertEqual(r["grids"]["T2"]["first_round"], "passes")
        self.assertAlmostEqual(r["beside_the_outcome"]["T2"]["pooled_same_at_100000"], 0.01)

    def test_only_the_last_iteration_counts(self):
        self.early = 0.001
        self.assertEqual(self.result()["grids"]["T2"]["first_round"], "out")

    def test_two_halves_have_no_say(self):
        self.last["T2"] = 0.01
        r = self.result()
        self.assertEqual(r["grids"]["T2"]["first_round"], "passes")
        self.assertAlmostEqual(r["grids"]["T2"]["truths"]["W2"]["two_adds"], 0.05 - 0.008)

    def test_a_failed_control_voids_the_reading(self):
        self.last["T2"] = 0.01
        for g in S.GRIDS:
            self.start = {**dict.fromkeys(S.GRIDS, 0.0), g: 2e-6}
            self.assertEqual(self.result()["outcome"], "void: a control failed", g)
        self.start = dict.fromkeys(S.GRIDS, 0.0)
        self.assertEqual(self.result()["outcome"], "noisy fits next, with their own form: T2")
        for where in (("W1", 0), ("W1", 2), ("A7_gibuu", 0), ("A7_gibuu", 2)):
            self.odd = {where: 0.05 * (1 + 1e-9)}
            r = self.result()
            self.assertFalse(r["controls"]["wide_equals_FD-PRR"]["pass"], where)
            self.assertEqual(r["outcome"], "void: a control failed")
        self.odd = {("W1", 1): 0.9}  # the other printed iterations aren't compared
        self.assertTrue(self.result()["controls"]["wide_equals_FD-PRR"]["pass"])

    def test_other_iterations_a_changed_file_or_readout_are_refused(self):
        with self.assertRaises(S.Refused):
            self.result(ks=[5])
        for code in ({**S.code_used(), "stick.py": "0" * 64}, {**S.code_used(), "nd-unfolding/ibu1/ibu1.py": "0" * 64}):
            with self.assertRaisesRegex(S.Refused, "another stick.py"):
                self.result(code=code)
        with self.assertRaises(S.Refused):
            self.result(fit_npz_sha256="0" * 64)
        with self.assertRaises(S.Refused):
            S.read(self.d, self.readout)


if __name__ == "__main__":
    unittest.main()
