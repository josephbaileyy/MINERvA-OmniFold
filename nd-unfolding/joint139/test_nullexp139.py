#!/usr/bin/env python3
"""Tests of nullexp139.py: the weighted flux draw, and that nothing else of s5p_nullexp.py changes (made-up inputs; the unfolding is replaced).

    python3 -B nd-unfolding/joint139/test_nullexp139.py [-v]
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import nullexp139 as N  # noqa: E402
import s5p_form  # noqa: E402
import test_joint139 as J  # noqa: E402

ne, R = N.ne, N.ratios139
WEIGHTS = HERE.parents[1] / "docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt"
GROUPS = {b: [f"{b}_{i}" for i in range(n)] for b, n in N.BANDS.items()}
RVP = ["Rvp1pi_0", "Rvp1pi_1"]
UNFOLD_ONE = ne.s5p_numerics.unfold_one                                         # before Run replaces it
OLD_PROGRAM = "789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab"         # s5p_nullexp.py, named in amendment 3
IDS = list(range(100))


def rng(seed):
    return np.random.default_rng([seed, 0x5F5])


class Draw(unittest.TestCase):
    def test_all_the_weight_on_one_version_always_draws_it(self):
        for k in (0, 37, 99):
            draw = N.weighted(ne.draw, np.eye(100)[k])
            self.assertEqual({draw(rng(s), IDS, GROUPS)["flux"] for s in range(300)}, {k})

    def test_100000_draws_follow_the_weights(self):
        w = np.random.default_rng(1).gamma(0.3, size=100)
        w[[3, 50]] = 0
        w /= w.sum()
        r, n, near = np.random.default_rng(2), 100000, lambda got, w: np.all(np.abs(got / n - w) <= 5 * np.sqrt(w * (1 - w) / n))
        with N.replaced(None, w, {}, None):                                       # the draw as the program installs it, with s5p_nullexp's own inside
            got = np.bincount([ne.draw(r, IDS, GROUPS)["flux"] for _ in range(n)], minlength=100)
        self.assertEqual((got[3], got[50]), (0, 0))
        self.assertTrue(near(got, w))
        old = np.bincount([ne.draw(r, IDS, GROUPS)["flux"] for _ in range(n)], minlength=100)
        self.assertEqual((bool(near(old, np.full(100, 0.01))), bool(near(old, w))), (True, False))      # so the test tells the two apart

    def draws(self, w, names, groups_of) -> list:
        """1,000 draws from a bank folder with these universes. The bands are read and drawn as the program does it, or, without ``w``, by the old program alone."""
        with tempfile.TemporaryDirectory() as td:
            for u in names:
                (Path(td) / f"{u}_bkgw.npy").touch()
            with N.replaced(None, w, {}, None) if w is not None else contextlib.nullcontext():
                groups = ne.model_groups(groups_of()(Path(td)))
                return [ne.draw(rng(s), IDS, groups) for s in range(1000)]

    def test_control_4_the_draws(self):
        """Amendment 3, section 3, parts 1 and 2."""
        self.assertEqual(J.sha(Path(ne.__file__)), OLD_PROGRAM)
        self.assertEqual((len(GROUPS), sum(map(len, GROUPS.values())), "Rvp1pi" in GROUPS), (33, 67, False))
        old_bands, equal, new_bands = ne.model_bands, np.full(100, 3.0) / 300, lambda: ne.model_bands
        bank = sum(GROUPS.values(), []) + ["Flux_0", "GEANT_Pion_0"]
        old34, old33 = self.draws(None, bank + RVP, new_bands), self.draws(None, bank, new_bands)
        self.assertEqual([len(d["model"]) for d in (old34[0], old33[0])], [34, 33])
        self.assertEqual(self.draws(equal, bank + RVP, lambda: old_bands), old34)                    # 1: the old list
        self.assertEqual(self.draws(np.full(100, 0.01), bank + RVP, lambda: old_bands), old34)
        for names in (bank, bank + RVP):                                                             # 2: the new one, whether Rvp1pi lies in the folder or not
            self.assertEqual(self.draws(equal, names, new_bands), old33)
            got = self.draws(N.flux_weights(WEIGHTS), names, new_bands)
            self.assertEqual([d | {"flux": 0} for d in got], [d | {"flux": 0} for d in old33])
            self.assertNotEqual([d["flux"] for d in got], [d["flux"] for d in old33])
        self.assertNotEqual([d["detector"] for d in old34], [d["detector"] for d in old33])

    def test_control_4_the_list_can_fail(self):
        """Part 4: the program."""
        whole = sum(GROUPS.values(), [])
        for names, said in ((whole[:3] + whole[5:], f"missing interaction universes {whole[3:5]}"), ([u for u in whole if u != "MaRES_1"], "MaRES_1"), (whole + ["MaRES_2"], "unknown ones ..MaRES_2"),
                            (whole + ["New_0", "New_1"], "unknown ones ..New_0"), (whole + [*RVP, "Rvp1pi_2"], "unknown ones ..Rvp1pi_2"), ([u for u in whole if u != "2p2h_2"], "2p2h_2")):
            self.assertRaisesRegex(R.Stop, re.escape(said).replace(r"\.\.", ".."), self.draws, np.full(100, 0.01), names, lambda: ne.model_bands)

    def test_a_bank_with_other_flux_versions_is_refused(self):
        self.assertRaises(R.Stop, N.weighted(ne.draw, np.full(100, 0.01)), rng(1), IDS[:-1], GROUPS)


class Weights(unittest.TestCase):
    def write(self, rows):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        p = Path(td.name) / "w.txt"
        p.write_text("header line\n" + "".join(f"Flux {i} {v}\n" for i, v in rows))
        m = mock.patch.object(N.s1_assemble, "CONSTRAINT_SHA256", hashlib.sha256(p.read_bytes()).hexdigest())
        m.start()
        self.addCleanup(m.stop)
        return p

    def test_the_weights_keep_their_universe_numbers(self):
        rows = [(i, i + 1.0) for i in range(120)]
        np.random.default_rng(3).shuffle(rows)
        got = N.flux_weights(self.write([(int(i), v) for i, v in rows]))
        np.testing.assert_allclose(got, np.arange(1, 101) / 5050, rtol=1e-14)

    def test_a_missing_doubled_or_empty_number_is_refused(self):
        full = [(i, 1.0) for i in range(100)]
        for rows in (full[:40] + full[41:] + [(39, 1.0)], full + [(5, 1.0)], full[:-1] + [(99, float("nan"))], full[:-1]):
            self.assertRaises((R.Stop, SystemExit), N.flux_weights, self.write(rows))

    @unittest.skipUnless(WEIGHTS.exists(), "the constraint file is not in this sparse checkout")
    def test_the_real_file(self):
        w = N.flux_weights(WEIGHTS)
        self.assertEqual(w.size, 100)
        self.assertAlmostEqual(1 / np.sum(w ** 2), 19, delta=1)      # "about 19 equal versions" (JOINT-139, section 7)


class Run(J.Grids):
    """The whole program on 4,000 made-up events. The unfolding is replaced by a histogram of its input, so every weight still shows in the product."""

    def setUp(self):
        super().setUp()
        d, r, n, nb = self.d, np.random.default_rng(8), 4000, 600
        gen = np.stack([e[i] + r.random(n) * (e[i + 1] - e[i]) for e, i in ((e, r.integers(0, len(e) - 1, n)) for e in J.EDGES)], 1)
        self.inputs = {"MCgen": gen, "MCreco": gen * r.normal(1, 0.03, gen.shape), "pass_reco": r.random(n) < 0.8, "pass_truth": np.ones(n, bool),
                       "w_truth": r.uniform(0.5, 1.5, n), "w_reco": r.uniform(0.3, 1.2, n), "edges": J.EDGES, "denom_nd": np.full(J.SHAPE, 50.0),
                       "flux": np.ones(14), "data_pot": 1.0, "n_nucleons": 1.0, "measured": np.zeros((3, 5))}
        self.bkg = {"bkg_reco": gen[:nb] * 1.01, "bkg_w": r.uniform(0.1, 1, nb), "bkg_nd": np.zeros(J.SHAPE)}
        np.savez(d / "bkg.npz", **self.bkg)
        (d / "events.npz").write_bytes(b"events")
        self.bank = d / "bank"
        self.bank.mkdir()
        np.savez(self.bank / "cv.npz", x=1)
        for u in [f"Flux_{k}" for k in range(100)] + sum(GROUPS.values(), []) + RVP + [f"{b}_{i}" for b in ne.DETECTOR_BANDS for i in (0, 1)]:
            s = 1 + 0.2 * r.random() if u.startswith("Flux") else 1 + 0.05 * r.normal()
            for key, x in (("wt", self.inputs["w_truth"]), ("wr", self.inputs["w_reco"]), ("bkgw", self.bkg["bkg_w"]), ("tdw", np.ones(4))):
                np.save(self.bank / f"{u}_{key}.npy", x * s)
        for u in ("MinosEfficiency_0", "MinosEfficiency_1"):       # as in the real bank, this band has no background file there
            (self.bank / f"{u}_bkgw.npy").rename(self.bank / f"{u}_bkgw.keep")
        self.det = d / "det"
        self.det.mkdir()
        for u in ("MinosEfficiency_0", "MinosEfficiency_1"):
            for key in ("wt", "wr", "tdw"):
                (self.bank / f"{u}_{key}.npy").rename(self.det / f"{u}_{key}.npy")
            (self.bank / f"{u}_bkgw.keep").rename(self.det / f"{u}_bkgw.npy")
        w = d / "weights.txt"
        w.write_text("".join(f"Flux {k} {float(k == 63)}\n" for k in range(100)))
        self.weights = w

        def unfold(exp, dtype, seed, threads, iters):
            seen = np.asarray(exp["obs_counts"], float).ravel()                # each count has a weight of its own, so that a change in any of them shows
            h, _ = np.histogramdd(exp["MCgen"], bins=[np.asarray(e) for e in J.EDGES], weights=exp["w_reco"] * (seen @ np.linspace(1, 2, seen.size)))
            return h, {"estimator_params": [{"random_state": seed}] * 3}
        for target, name, new in ((R, "EVENTS_SHA", J.sha(d / "events.npz")), (ne.s5c_unfold, "load_inputs", lambda p: dict(self.inputs)),
                                  (ne.s5p_universe, "check_alignment", lambda *a: {}), (ne.s5p_numerics, "unfold_one", unfold),
                                  (N.s1_assemble, "CONSTRAINT_SHA256", J.sha(w))):
            m = mock.patch.object(target, name, new)
            m.start()
            self.addCleanup(m.stop)
        meta = {"schema": "s5p-mc-truth-pred/1", "npz_sha256": R.EVENTS_SHA}
        self.write(R.MNVTUNE, meta)
        self.bind()
        self.cells.write_text(json.dumps(self.cell_doc | {"events_sha256": R.EVENTS_SHA}))
        self.hyp = self.build("F-nuwro_cv")

    def go(self, out, *extra, hyp=None, weights=None, seeds="10:12"):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = N.main(["--npz", str(self.d / "events.npz"), "--bkg", str(self.d / "bkg.npz"), "--expect-bkg-sha256", J.sha(self.d / "bkg.npz"), "--bank", str(self.bank),
                         "--detector-dir", str(self.det), "--hypothesis", str(hyp or self.hyp), "--flux-weights", str(weights or self.weights), "--pseudo-seeds", seeds,
                         "--tag", "t", "--threads", "1", "--out", str(self.d / out), *extra])
        self.err = err.getvalue()
        return rc

    def product(self, out, seed=10):
        with np.load(self.d / out / f"t_s{seed}.npz") as z:
            return z["xsec_flat"], json.loads(str(z["meta"]))

    def old(self, out):
        """The unwrapped program, with the same ratio in the 135 MeV format."""
        old_ratio = R.read_ratio(self.hyp)
        old_ratio.pop(R.MARK)
        (self.d / "old.json").write_text(json.dumps(old_ratio))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ne.main(["--npz", str(self.d / "events.npz"), "--bkg", str(self.d / "bkg.npz"), "--bank", str(self.bank), "--detector-dir", str(self.det),
                                      "--expect-npz-sha256", R.EVENTS_SHA, "--expect-bkg-sha256", J.sha(self.d / "bkg.npz"), "--hypothesis", str(self.d / "old.json"),
                                      "--pseudo-seeds", "10:12", "--tag", "t", "--threads", "1", "--out", str(self.d / out)]), 0)

    def seen(self, run, out) -> tuple[list, list]:
        """(for each experiment the event weights and the simulated data, with the unfolding's input; its product) of one run of three seeds."""
        kept, build = [], ne.build
        flat = lambda v: np.concatenate([np.ravel(x) for x in v]) if isinstance(v, (list, tuple)) else np.array(v)  # noqa: E731  (the edges are a list)

        def keep(ui, ub, *a):
            made = build(ui, ub, *a)
            kept.append(({k: flat(v) for k, v in (ui | ub).items() if k in ("w_reco", "w_truth", "bkg_w")}, {k: flat(v) for k, v in made[0].items()}, flat(made[1])))
            return made
        with mock.patch.object(ne, "build", keep):
            run(out)
        self.assertEqual(len(kept), 3)
        return kept, [self.product(out, s) for s in (10, 11, 12)]

    def test_control_4_one_whole_experiment(self):
        """Amendment 3, section 3, part 3, and the products in part 4. Bit for bit, for three seeds."""
        def new(out):
            self.assertEqual(self.go(out, weights="equal"), 0, self.err)

        def untimed(x):
            """Without how long things took; nothing else is left out."""
            return {k: untimed(v) for k, v in x.items() if not k.startswith("seconds")} if isinstance(x, dict) else [untimed(v) for v in x] if isinstance(x, list) else x

        def same(a, b):
            for (w, e, t), (v, f, u) in zip(a[0], b[0]):
                self.assertEqual((set(w), set(e)), ({"w_reco", "w_truth", "bkg_w"}, set(f)))
                for x, y in [(w[k], v[k]) for k in w] + [(e[k], f[k]) for k in e] + [(t, u)]:
                    self.assertEqual((x.dtype, x.shape, x.tobytes()), (y.dtype, y.shape, y.tobytes()))
            for (x, m), (y, k) in zip(a[1], b[1]):
                self.assertEqual(x.tobytes(), y.tobytes())
                m, k = untimed(m), untimed(k)
                self.assertEqual(m.pop("joint139")["flux_draw"], {"rule": "equal"})
                m.pop("hypothesis"), k.pop("hypothesis")
                self.assertEqual(m, k)
        with_it, old34 = self.seen(new, "new-with"), self.seen(self.old, "old-34")                       # Rvp1pi lies in the folder, with weights of its own
        for u in RVP:
            for p in self.bank.glob(f"{u}_*.npy"):
                p.unlink()
        without, old33 = self.seen(new, "new-without"), self.seen(self.old, "old-33")
        same(without, old33)
        same(with_it, old33)
        for k in range(3):                                                                                 # so reading it would have changed weights and result
            self.assertFalse(np.array_equal(old34[0][k][0]["w_reco"], old33[0][k][0]["w_reco"]))
            self.assertFalse(np.array_equal(old34[1][k][0], old33[1][k][0]))
        want = {"model": sorted(N.BANDS), "detector": list(ne.DETECTOR_BANDS), "lateral": list(ne.LATERAL_BANDS), "flux_versions": 100}
        draw = old33[1][0][1]["nuisance_draw"]
        wrong = {**draw, "model": {("Rvp1pi" if b == "Rvn1pi" else b): u for b, u in draw["model"].items()}}
        self.assertEqual([s5p_form.draw_problem(d, want) for d in (with_it[1][0][1]["nuisance_draw"], draw, old34[1][0][1]["nuisance_draw"], wrong)],
                         [None, None] + ["other nuisance bands than declared"] * 2)

    @unittest.skipUnless(importlib.util.find_spec("lightgbm"), "LightGBM is not installed in this Python")
    def test_control_4_one_whole_experiment_with_the_real_unfolding(self):
        """The same with LightGBM, as in the jobs. ROOT is imported on this way but not used."""
        root = {} if importlib.util.find_spec("ROOT") else {"ROOT": mock.MagicMock()}
        fits = []
        with mock.patch.object(ne.s5p_numerics, "unfold_one", lambda *a: (fits.append(a[2:]), UNFOLD_ONE(*a))[1]), mock.patch.dict(sys.modules, root):
            self.test_control_4_one_whole_experiment()
        self.assertEqual(fits, [(42, 1, 5)] * 12)                                                          # four runs of three seeds
        self.assertGreater(len(np.unique(self.product("new-with")[0])), 100)

    def test_the_weights_reach_signal_and_background(self):
        self.assertEqual(self.go("w"), 0, self.err)
        x, m = self.product("w")
        self.assertEqual(m["nuisance_draw"]["flux"], 63)
        self.assertEqual(m["joint139"]["flux_draw"], {"rule": "constraint weights", "sha256": J.sha(self.weights)})
        self.assertEqual(m["joint139"]["eavail_definition"], R.MASS)
        self.assertEqual(m["hypothesis"]["sha256"], J.sha(self.hyp))
        for key in ("wr", "bkgw"):                                  # each of the two weight files of version 63 changes the product; one of another version doesn't
            for u, same in ((63, False), (12, True)):
                p = self.bank / f"Flux_{u}_{key}.npy"
                body = p.read_bytes()
                np.save(p, np.load(p) * 3)
                self.assertEqual(self.go(f"{key}{u}", seeds="10:10"), 0, self.err)
                self.assertEqual(np.array_equal(self.product(f"{key}{u}")[0], x), same, (key, u))
                p.write_bytes(body)

    def test_uneven_weights_through_the_whole_program(self):
        """60 experiments with three possible versions: each is drawn, no other is, and each product has its own version's rates."""
        p = np.zeros(100)
        p[[5, 40, 77]] = 0.6, 0.3, 0.1
        self.weights.write_text("".join(f"Flux {k} {v}\n" for k, v in enumerate(p)))
        with mock.patch.object(N.s1_assemble, "CONSTRAINT_SHA256", J.sha(self.weights)):
            self.assertEqual(self.go("u", seeds="100:159"), 0, self.err)
        got = [self.product("u", s)[1]["nuisance_draw"]["flux"] for s in range(100, 160)]
        n = np.bincount(got, minlength=100)
        self.assertEqual(set(np.flatnonzero(n)), {5, 40, 77})
        self.assertTrue(np.all(np.abs(n / 60 - p) <= 4 * np.sqrt(p * (1 - p) / 60)))
        # and seed by seed it is the version that the installed draw gives after s5p_nullexp's own
        bands = ne.DETECTOR_BANDS
        self.assertEqual(got, [N.weighted(ne.draw, p)(rng(s), IDS, {k: GROUPS[k] for k in sorted(GROUPS)}, bands)["flux"] for s in range(100, 160)])

    def test_no_experiment_begins_after_a_fault(self):
        stop, real, turns = self.d / "fault.json", ne.s5p_numerics.unfold_one, []

        def unfold(*a):
            turns.append(1)
            if len(turns) == 2:
                stop.write_text("{}")                                             # another job records a fault while this experiment runs
            return real(*a)
        with mock.patch.object(ne.s5p_numerics, "unfold_one", unfold), mock.patch.dict(os.environ, {"SLURM_JOB_ID": "77", "SLURM_STEP_ID": "3"}):
            self.assertEqual(self.go("f", "--stop-file", str(stop), seeds="10:13"), 0, self.err)
        self.assertEqual(sorted(p.name for p in (self.d / "f").glob("*.npz")), ["t_s10.npz", "t_s11.npz"])      # the one that had begun finishes
        self.assertEqual(self.markers("f"), ["t_s10.77.3", "t_s11.77.3"])
        self.assertEqual(self.go("g", "--stop-file", str(stop)), 0, self.err)
        self.assertFalse((self.d / "g").exists())

    def test_an_alternative_is_applied(self):
        base = None
        for name in (None, "P1", "P2", "P3"):
            extra = [] if name is None else ["--alternative", str(self.build(name, False))]
            self.assertEqual(self.go(f"a{name}", *extra, seeds="10:10"), 0, self.err)
            x, m = self.product(f"a{name}")
            if name is None:
                base = x
            else:
                self.assertFalse(np.array_equal(x, base))
                self.assertEqual((m["alternative"]["sha256"], m["alternative"]["amplitude"]), (J.sha(self.out / f"{name}-139.json"), 1.0))

    def test_noise_free_runs(self):
        for part in ("half", "quarter"):
            self.assertEqual(self.go(part, "--development", part, seeds="10:10"), 0, self.err)
            m = self.product(part)[1]
            self.assertEqual((m["development"], m["nuisance_draw"]), ({"expectation": True, "mc_fraction": part}, None))

    def test_wrong_files_are_refused(self):
        old = self.d / "o.json"
        r = R.read_ratio(self.hyp)
        r.pop(R.MARK)
        old.write_text(json.dumps(r))
        self.assertEqual(self.go("x1", hyp=old), 3)                  # a file in the 135 MeV format
        self.assertEqual(self.go("x2", hyp=self.build("P1", False)), 3)                                      # an alternative as the hypothesis
        self.assertIn("is not a hypothesis", self.err)
        self.assertEqual(self.go("x3", "--alternative", str(self.hyp)), 3)                                  # and the other way round
        with mock.patch.object(R, "EVENTS_SHA", "0" * 64):
            self.assertNotEqual(self.go("x4"), 0)
        self.assertEqual(list(self.d.glob("x*/*.npz")), [])

    def test_everything_is_put_back(self):
        now = lambda: (ne.draw, ne.s5p_truths.hypothesis_weight, ne.s5p_truths.install, ne.s5n_pseudo.write_product, ne.s5c_pseudo.split_key_for, ne.model_bands)  # noqa: E731
        before = now()
        self.go("p", seeds="10:10")
        self.assertEqual(now(), before)

    def markers(self, out):
        return sorted(p.name for p in (self.d / out / "started").iterdir())

    def test_start_markers(self):
        real = ne.s5p_numerics.unfold_one
        turns = []

        def fail(*a):
            turns.append(1)
            if len(turns) == 2:
                raise MemoryError("planted")
            return real(*a)
        with mock.patch.dict(os.environ, {"SLURM_JOB_ID": "77", "SLURM_STEP_ID": "3"}):
            with mock.patch.object(ne.s5p_numerics, "unfold_one", fail):
                self.assertRaises(MemoryError, self.go, "m")
        self.assertEqual(self.markers("m"), ["t_s10.77.3", "t_s11.77.3"])      # 10 has its result, 11 began and failed, 12 never started
        self.assertEqual([p.name for p in (self.d / "m").glob("*.npz")], ["t_s10.npz"])
        with mock.patch.dict(os.environ, {"SLURM_JOB_ID": "78", "SLURM_STEP_ID": "0"}):
            self.assertEqual(self.go("m"), 0, self.err)
        self.assertEqual(self.markers("m"), ["t_s10.77.3", "t_s11.77.3", "t_s11.78.0", "t_s12.78.0"])      # a result that is there is not made again

    def test_the_first_marker_comes_before_any_input(self):
        with mock.patch.object(N, "flux_weights", side_effect=OSError("planted")):
            self.assertRaises(OSError, self.go, "n")
        self.assertEqual(len(self.markers("n")), 1)

    def test_a_ratio_changed_during_the_run_is_refused(self):
        self.assertRaises(R.Stop, N.Ratios(self.hyp), {"schema": "s5p-fine-ratio/1"})


if __name__ == "__main__":
    unittest.main()
