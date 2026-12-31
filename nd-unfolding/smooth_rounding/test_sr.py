"""Candidate 10's rounding test on made-up events: whole small unfoldings, and the reading on made-up numbers."""
import os

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

import contextlib
import importlib.util
import io
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import sr_design as D
import nr_design as N
import nr_fake
import sr_read as Q
import sr_run as R

SF, F1 = R.SF, R.F1


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
        rc = f(*a)
    return rc, o.getvalue() + e.getvalue()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        cls.events, cls.bkg = nr_fake.files(cls.dir, n=4000)
        pins = (R.R.sha(cls.events), R.R.sha(cls.bkg))
        cls.inputs, cls.back = R.R.load(cls.events, cls.bkg, pins)
        cls.first = cls.dir / "first-test"
        cls.first.mkdir()
        i = cls.inputs
        k = SF.compute_knots(F1.converted_truth(i["MCgen"]), i["MCreco"], i["pass_reco"], i["pass_truth"], i["w_reco"], i["w_truth"], q3_w_columns=F1.Q3_W)
        body = {"events_sha256": pins[0], "reco": k.reco.tolist(), "truth": k.truth.tolist()}
        (cls.first / "knots.json").write_text(json.dumps({**body, "knots_sha256": F1.knot_digest(body)}))
        m = {"events_sha256": pins[0], "knots_file_sha256": R.R.sha(cls.first / "knots.json"), "code_sha256": F1.own_code()}
        (cls.first / "manifest.json").write_text(json.dumps(m))
        cls.patches = [mock.patch.multiple(N, EVENTS_SHA256=pins[0], BKG_SHA256=pins[1], TREE_THREADS=1), mock.patch.object(D, "THREADS", 1),
                       mock.patch.object(D, "FIRST_MANIFEST_SHA256", R.R.sha(cls.first / "manifest.json")),
                       mock.patch.object(R.s5n_pseudo, "refine", nr_fake.plain_refine), mock.patch.object(R.s5e_candidate, "install", lambda _: None)]
        for p in cls.patches:
            p.start()
        cls.knots, _ = R.first_test(cls.first)

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()
        cls.tmp.cleanup()

    def out(self, control=True):
        d = Path(tempfile.mkdtemp(dir=self.dir))
        if control:
            R.write_once(d / "control.json", {"same_program": True})
        return d

    def args(self, out, **k):
        return types.SimpleNamespace(**{"first_test": self.first, "out": out, "experiment": "one", "package": 1, "method": "smooth",
                                        "stage": "first", "stop_at": float("inf"), "taken": None, **k})

    def work(self, out, **k):
        return quiet(R.worker, self.args(out, **k), self.inputs, self.back)


class Runs(Base):
    def test_whole_unfoldings(self):
        """No shift, a shift and the reverse order, through the worker, with the controls on the products."""
        out = self.out()
        with mock.patch.object(D, "SHIFTS", (1, 2)):
            self.assertEqual(self.work(out)[0], 0)
            self.assertEqual(self.work(out, stage="rest")[0], 0)
            x0, m0 = R.read(out, D.FIRST)
            x1, m1 = R.read(out, D.Run("smooth", 1))
            xr, mr = R.read(out, D.REVERSE)
        for r, m in ((D.FIRST, m0), (D.Run("smooth", 1), m1), (D.REVERSE, mr)):
            self.assertIsNone(R.problem(r, m, 990000))
            self.assertIsNotNone(R.problem(r, m, 990001))
        self.assertGreater(m0["fits"][0]["rows"][2], 0)  # background takes part in the first fit
        self.assertEqual(len(m1["fits"][0]["reached"]), 3)
        self.assertTrue(np.any(x0 != x1))
        ok = x0 != 0
        self.assertLess(np.max(np.abs(x1[ok] / x0[ok] - 1)), 1e-3)
        self.assertLess(np.max(np.abs(xr[ok] / x0[ok] - 1)), D.REVERSE_RTOL)
        bad = json.loads(json.dumps(m1))
        bad["fits"][0]["reached"][2] = 0
        self.assertIn("didn't reach", R.problem(D.Run("smooth", 1), bad, 990000))
        bad = json.loads(json.dumps(m0))
        bad["fits"][4]["reached"][0] = 1
        self.assertIn("where there is none", R.problem(D.FIRST, bad, 990000))

    def test_todays_method(self):
        """It is the network rounding test's run with a repeated background fit, bit for bit."""
        if not all(importlib.util.find_spec(m) for m in ("lightgbm", "sklearn")):
            self.skipTest("needs LightGBM with scikit-learn")
        out = self.out()
        for shift in (None, 1):
            r, nr = D.Run("trees", shift), N.Run("trees", "refit", N.TREE_SEED, shift, shift is None)
            R.do_run(r, self.inputs, self.back, out, None, 990000)
            R.R.do_run(nr, self.inputs, self.back, out, None, "cpu", {})
            (x, meta), (y, theirs) = R.read(out, r), R.R.read(out, nr)
            self.assertEqual(x.tobytes(), y.tobytes())
            self.assertIsNone(R.problem(r, meta, 990000))
            self.assertIsNone(R.R.fit_problem(nr, theirs))
            self.assertEqual(R.library(meta), R.R.library(theirs))
            meta["trees"][0]["num_leaves"] = 9
            self.assertEqual(R.problem(r, meta, 990000), "the trees' settings")

    def test_experiment_is_the_network_tests(self):
        for shift in (None, 3):
            a, xa, ta = R.R.experiment(self.inputs, self.back, shift)
            b, xb, tb, undefined = R.experiment(self.inputs, self.back, shift, 990000)
            self.assertEqual(ta, tb)
            self.assertTrue(np.array_equal(xa, xb))
            for k in a:
                if k != "edges":
                    self.assertTrue(np.array_equal(a[k], b[k]), k)
            self.assertTrue(np.array_equal(undefined, np.asarray(b["MCgen"]).astype(np.float32) == -9999))
            self.assertGreater(undefined.sum(), 0)
        c = R.experiment(self.inputs, self.back, None, 990001)[0]
        self.assertFalse(np.array_equal(b["obs_counts"][:50], c["obs_counts"][:50]))

    def test_undefined_values_stay_undefined(self):
        exp, _, dtype, undefined = R.experiment(self.inputs, self.back, 3, 990000)
        seen = {}

        def loop(truth, *a, **k):
            seen["truth"] = truth
            raise SF.RunStoppedError("enough")
        with mock.patch.object(SF, "omnifold_loop", loop), self.assertRaises(SF.RunStoppedError):
            R.smooth_push(exp, dtype, undefined, self.knots)
        self.assertTrue(np.array_equal(np.isnan(seen["truth"]), undefined))
        self.assertGreater(np.min(seen["truth"][~undefined]), -9000)

    def test_same_program(self):
        with mock.patch.object(D, "CONTROL_STEP", 2):
            self.assertTrue(R.same_program(self.inputs, self.back, self.knots, 990000))
            real = R.smooth_push

            def other(*a, **k):
                push, fits = real(*a, **k)
                return np.nextafter(push, 2), fits
            with mock.patch.object(R, "smooth_push", other):
                self.assertFalse(R.same_program(self.inputs, self.back, self.knots, 990000))

    def test_only_the_first_tests_knots(self):
        with mock.patch.object(D, "FIRST_MANIFEST_SHA256", None), self.assertRaisesRegex(R.Refused, "no pin"):
            R.first_test(self.first)
        with mock.patch.object(D, "FIRST_MANIFEST_SHA256", "0" * 64), self.assertRaisesRegex(R.Refused, "isn't the first"):
            R.first_test(self.first)
        with mock.patch.object(N, "EVENTS_SHA256", "0" * 64), self.assertRaisesRegex(R.Refused, "another event file"):
            R.first_test(self.first)
        real = R.R.sha
        with mock.patch.object(R.R, "sha", lambda p: "0" if Path(p).name == "smooth_fits.py" else real(p)), self.assertRaisesRegex(R.Refused, "program"):
            R.first_test(self.first)

    def test_a_shift_across_an_edge_refuses(self):
        def far(inputs, bkg, seed):
            return dict(inputs, MCgen=inputs["MCgen"] + 0.3), bkg
        with mock.patch.object(R.s5p_numerics, "jittered", far), self.assertRaisesRegex(R.Refused, "another cell"):
            R.experiment(self.inputs, self.back, 1, 990000)


class Order(Base):
    """Who may start, and what a stop does. The unfolding itself is replaced."""

    def fake(self, fail=None):
        def run(r, inputs, bkg, out, knots, seed):
            if fail and r == fail[0]:
                raise fail[1]
            R.product(out, r).parent.mkdir(exist_ok=True)
            R.product(out, r).write_bytes(b"")
            return 1.0
        return mock.patch.object(R, "do_run", run)

    def test_first_alone(self):
        out = self.out(control=False)
        with self.fake():
            with self.assertRaisesRegex(R.Refused, "same program"):
                self.work(out)
            R.write_once(out / "control.json", {"same_program": True})
            for m in ("smooth", "trees"):
                with self.assertRaisesRegex(R.Refused, "without a shift"):
                    self.work(out, stage="rest", method=m)
            self.assertEqual(self.work(out)[0], 0)
            self.assertEqual(len(list((out / "runs").iterdir())), 1)
            self.assertEqual(self.work(out, stage="rest")[0], 0)
            self.assertEqual(len(list((out / "runs").iterdir())), 52)
            self.assertEqual(self.work(out, stage="rest", method="trees")[0], 0)
            self.assertEqual(len(list((out / "runs").iterdir())), 63)
            self.assertEqual(self.work(out, stage="rest", method="trees", package=2)[0], 0)
            self.assertEqual(len(list((out / "runs").iterdir())), 103)

    def test_taken_runs_arent_made_again(self):
        out = self.out()
        with self.fake():
            self.work(out)
            self.work(out, stage="rest", method="trees", package=2, taken=out)
        self.assertEqual(len(list((out / "runs").glob("sr_trees*"))), 40)

    def test_stops(self):
        for error, kind, rc in ((SF.RunStoppedError("1/first: no"), "method", 6), (ValueError("pull: nonfinite weight"), "other", 7)):
            out = self.out()
            with self.fake((D.FIRST, error)):
                got, said = self.work(out)
                self.assertEqual(got, rc)
                self.assertNotIn("no\"", said)
                self.assertNotIn("nonfinite", said)  # the reason is in the file only
                self.assertEqual(R.stops(out)[D.FIRST.rid]["kind"], kind)
                with self.assertRaisesRegex(R.Refused, "has stopped"):
                    self.work(out, stage="rest")
            self.assertFalse(R.check(out, "one")["passed"])

    def test_time_and_one_repeat(self):
        out = self.out()
        with self.fake():
            self.assertEqual(self.work(out, stop_at=0.0)[0], 3)
        (out / "claims").mkdir(exist_ok=True)
        (out / "claims" / D.FIRST.rid).touch()  # killed
        self.assertEqual(R.set_aside(out), 1)
        (out / "claims" / D.FIRST.rid).touch()
        with self.assertRaisesRegex(R.Refused, "twice"):
            R.set_aside(out)

    def test_time(self):
        self.assertEqual(R.stop_at("6:00:00", 1000.0), 1000 + 6 * 3600 - D.RESERVE_S)
        for bad in ("6:00:01", "0:04:00"):
            with self.assertRaisesRegex(R.Refused, "time limit"):
                R.stop_at(bad, 0.0)
        out = self.out()
        with mock.patch.object(R, "product", lambda o, r: out / ("control.json" if r == D.FIRST else "none")), \
                mock.patch.object(R, "read", lambda o, r: (None, {"seconds": 100.0})):
            self.assertAlmostEqual(R.price(out, True), (51 * 130 + 0) / 4 + 130)
            self.assertAlmostEqual(R.price(out, False), (51 * 130 + 11 * D.TREES_S) / 4 + D.TREES_S)
            for left, rc in ((1788, 0), (1787, 3)):
                with mock.patch.object(R.time, "time", lambda: 0.0):
                    self.assertEqual(quiet(R.main, ["price", "--out", str(out), "--taken", str(out), "--stop-at", str(left)])[0], rc)

    def test_parts(self):
        self.assertEqual([len(D.runs(*p)) for p in (("one", 1), ("one", 2), ("two", 2))], [63, 103, 103])
        with self.assertRaises(ValueError):
            D.runs("two", 1)
        self.assertEqual(quiet(R.main, ["check", "--out", str(self.dir), "--experiment", "two"])[0], 5)


class Taken(Base):
    def folder(self, **change):
        d = self.out() / "runs"
        d.mkdir()
        code = R.R.code() | {"nr_design.py": D.NR_DESIGN_SHA256} | change.pop("code", {})
        for r in D.trees():
            nr = N.Run("trees", "refit", N.TREE_SEED, r.shift, r.shift is None)
            meta = {"rid": nr.rid, "run": nr._asdict(), "code": code, "events_sha256": N.EVENTS_SHA256, "bkg_sha256": N.BKG_SHA256,
                    "machine": {"numpy": "1", "lightgbm": "2" if r.shift != 5 else change.get("lgbm", "2")}}
            np.savez(d / f"{nr.rid}.npz", xsec_flat=np.ones(3), meta=json.dumps(meta))
        return d.parent

    def test_taken(self):
        with mock.patch.object(R.R, "fit_problem", lambda *_: None):
            self.assertEqual(set(R.taken(self.folder())), set(D.trees()))
            for bad, why in (({"code": {"nr_design.py": "x"}}, "another seed"), ({"code": {"s5e_trace.py": "x"}}, "the shifts"), ({"lgbm": "3"}, "versions")):
                with self.assertRaisesRegex(R.Refused, why):
                    R.taken(self.folder(**bad))
        with mock.patch.object(R.R, "fit_problem", lambda *_: "no"), self.assertRaisesRegex(R.Refused, "no"):
            R.taken(self.folder())

    def test_the_pin_is_todays_file(self):
        self.assertEqual(R.R.sha(D.ND / "net_rounding" / "nr_design.py"), D.NR_DESIGN_SHA256)


SIGMA = np.full(153, 0.01)


def numbers(smooth=0.1, trees=2.0, package=1, experiment="one", late=None):
    """Every run's quantities: a shift moves each by this many uncertainties. ``late``: today's method from shift 11 on."""
    F = {}
    for r in D.runs(experiment, package):
        z = 0.0 if r.shift is None else smooth if r.method == "smooth" else late if late is not None and r.shift > 10 else trees
        F[r] = 5.0 * (1 + z * SIGMA)
    return F


class Reading(unittest.TestCase):
    def test_usual_case(self):
        r = Q.judge(numbers(), None, SIGMA)
        self.assertEqual((r["outcome"], r["limits_of_the_verdict"], r["told_the_methods_apart"]), ("candidate 10 is stable", Q.NEW, True))
        self.assertAlmostEqual(r["candidate_10"]["one"]["median"], 0.1)
        self.assertEqual(Q.judge(numbers(smooth=0.4), None, SIGMA)["outcome"], "candidate 10 fails")

    def test_one_quantity_above_the_maximum(self):
        F = numbers()
        for j in D.SHIFTS:
            F[D.Run("smooth", j)][7] = 5.0 * 1.011
        r = Q.judge(F, None, SIGMA)
        self.assertEqual(r["outcome"], "candidate 10 fails")
        self.assertLess(r["candidate_10"]["one"]["median"], 0.3)

    def test_the_mean_over_pairs_counts(self):
        F = numbers()
        F[D.Run("smooth", 50)] = 5.0 * (1 + 3.0 * SIGMA)  # one bad pair of 25: the means are 0.216
        self.assertEqual(Q.judge(F, None, SIGMA)["outcome"], "candidate 10 is stable")

    def test_not_finite_or_zero(self):
        for run, value in ((D.FIRST, 0.0), (D.Run("smooth", 9), np.inf), (D.REVERSE, np.nan)):
            F = numbers()
            F[run][3] = value
            r = Q.judge(F, None, SIGMA)
            self.assertEqual((r["outcome"], r["candidate_10"]["one"]), ("candidate 10 fails", None))

    def test_today_within_the_limits_hides_candidate_10(self):
        r = Q.judge(numbers(trees=0.1), None, SIGMA)
        self.assertEqual(set(r), {"outcome", "report"})
        self.assertNotIn("candidate", json.dumps(r))

    def test_second_experiment(self):
        def two(a=0.1, b=0.1, late=0.1):
            return Q.judge(numbers(a, 0.1, 2, "one", late), numbers(b, 0.1, 2, "two"), SIGMA)
        r = two()
        self.assertEqual((r["outcome"], r["limits_of_the_verdict"], r["told_the_methods_apart"]), ("candidate 10 is stable", Q.OLD, False))
        r = two(late=2.0)  # five pairs within, 25 not
        self.assertEqual((r["outcome"], r["limits_of_the_verdict"], r["told_the_methods_apart"]), ("candidate 10 is stable", Q.NEW, True))
        for a, b in ((0.4, 0.1), (0.1, 0.4)):
            self.assertEqual(two(a, b)["outcome"], "candidate 10 fails")
        with self.assertRaisesRegex(Q.ControlFailed, "wasn't needed"):
            Q.judge(numbers(0.1, 2.0, 2), numbers(0.1, 2.0, 2, "two"), SIGMA)

    def test_one_solution(self):
        F = numbers()
        self.assertTrue(Q.one_solution(F))
        F[D.REVERSE][0] *= 1 + 2e-6
        self.assertFalse(Q.one_solution(F))


class Program(unittest.TestCase):
    """The whole reading program on a folder, with the controls replaced."""

    def run_it(self, F, check=None, stops=None, second=None):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            data = {t / "a": F, t / "b": second}
            ok = {"passed": True, "failed": {}, "missing": 0}
            with mock.patch.object(R, "check", lambda *a: check or ok), mock.patch.object(R, "stops", lambda out: (stops or {}) if out == t / "a" else {}), \
                    mock.patch.object(R, "read", lambda out, r: (data[out][r], {})), \
                    mock.patch.object(Q.nr_read, "quantities", lambda: (np.eye(153), SIGMA)):
                rc, said = quiet(Q.main, ["--out", str(t / "a"), "--to", str(t / "r.json"), *(["--second", str(t / "b")] if second else [])])
            to = t / "r.json"
            return rc, said, json.loads(to.read_text()) if to.exists() else None

    def test_result(self):
        rc, said, rec = self.run_it(numbers())
        self.assertEqual((rc, rec["outcome"]), (0, "candidate 10 is stable"))
        self.assertNotIn("stable", said)

    def test_a_failed_control_comes_before_everything(self):
        rc, said, rec = self.run_it(numbers(trees=0.1), check={"passed": False, "failed": {"same program": "x"}, "missing": 0})
        self.assertEqual((rc, rec), (6, None))
        self.assertIn("same program", said)
        F = numbers(trees=0.1)
        F[D.REVERSE] = F[D.REVERSE] * 1.1
        rc, said, rec = self.run_it(F)
        self.assertEqual((rc, rec), (6, None))
        self.assertIn("one solution", said)
        self.assertNotIn("today", said)

    def test_second_needed(self):
        rc, said, rec = self.run_it(numbers(trees=0.1))
        self.assertEqual((rc, rec), (7, None))
        self.assertNotIn("candidate", said)

    def test_two_experiments(self):
        rc, _, rec = self.run_it(numbers(0.1, 0.1, 2), second=numbers(0.1, 0.1, 2, "two"))
        self.assertEqual((rc, rec["limits_of_the_verdict"]), (0, Q.OLD))

    def test_stops(self):
        stop = {"kind": "method", "why": "RunStoppedError: 1/first: no"}
        rc, _, rec = self.run_it({}, stops={D.FIRST.rid: stop})
        self.assertEqual((rc, rec["outcome"], rec["report"]), (0, "candidate 10 fails", "gives no result with background"))
        rc, _, rec = self.run_it({}, stops={"sr_smooth_j7": stop})
        self.assertEqual((rec["outcome"], rec["stops"]), ("candidate 10 fails", {"sr_smooth_j7": stop["why"]}))
        rc, said, rec = self.run_it({}, stops={"sr_smooth_j7": {"kind": "other", "why": "ValueError: x"}})
        self.assertEqual((rc, rec), (6, None))


if __name__ == "__main__":
    unittest.main()
