"""The reader on made-up numbers: every limit from both sides, the plan's table, and the average."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import nr_fake  # noqa: F401
import nr_design as D
import nr_read as R

Q = D.N_QUANTITIES
SIGMA = np.full(Q, 0.01)


def s(median, maximum, se=0.0):
    return {"median": {"value": median, "standard_error": se}, "maximum": {"value": maximum, "standard_error": se}}


def world(scale, own=1.0, shared=0.0, seed=1, more=()):
    """Every run's quantities. ``scale``: method -> size of a movement in uncertainties."""
    g = np.random.default_rng(seed)
    F = {}
    for m in D.METHODS:
        for r in D.runs(m) + (D.runs(m, more=True) if m in more else []) + (D.printed_only() if m == "trees" else []):
            F[r] = np.full(Q, 5.0)
        for r in F:
            if r.method == m and r.shift is not None:
                common = np.random.default_rng([seed, r.shift]).normal(size=Q)
                F[r] = 5.0 * (1 + 0.01 * scale[m] * (own * g.normal(size=Q) + shared * common))
    return F


class Statistic(unittest.TestCase):
    def test_equals_the_gates_program(self):
        import estimator_stability_analyze as G
        g = np.random.default_rng(2)
        base, sigma = g.uniform(1, 2, Q), g.uniform(0.005, 0.02, Q)
        F = base * (1 + g.normal(0, 0.01, (50, Q)))
        want, got = G.stability_stats(F / base - 1.0, sigma), R.summary([R.pairs(F, base, sigma)])
        self.assertAlmostEqual(got["median"]["value"], want["mean_median"], 12)
        self.assertAlmostEqual(got["maximum"]["value"], want["mean_max"], 12)
        self.assertAlmostEqual(got["maximum"]["standard_error"], want["se_max"], 12)
        self.assertAlmostEqual(got["maximum"]["largest_pair"], want["worst_pair_max"], 12)

    def test_refuses(self):
        b = np.ones(Q)
        for F in (np.ones((3, Q)), np.ones((0, Q)), np.ones((2, Q - 1)), np.full((2, Q), np.nan)):
            with self.assertRaises(ValueError):
                R.pairs(F, b, SIGMA)
        with self.assertRaises(ValueError):
            R.pairs(np.ones((2, Q)), np.zeros(Q), SIGMA)

    def test_standard_error_takes_the_larger_of_the_two(self):
        flat = [{k: np.full(5, v) for k in R.LIMITS} for v in (0.1, 0.2, 0.3)]  # seeds differ, pairs don't
        self.assertAlmostEqual(R.summary(flat)["median"]["standard_error"], 0.1 / 3 ** 0.5)
        up = [{k: np.arange(5) * 0.1 for k in R.LIMITS}] * 3  # pairs differ, seeds don't
        self.assertAlmostEqual(R.summary(up)["median"]["standard_error"], np.std(np.arange(5) * 0.1, ddof=1) / 5 ** 0.5)
        self.assertAlmostEqual(R.summary(flat)["median"]["largest_seed"], 0.3)


class Grades(unittest.TestCase):
    def test_both_sides_of_each_limit(self):
        for v, want in (((0.3, 1.0), "passes"), ((0.3001, 0.5), "fails"), ((0.1, 1.0001), "fails"), ((0.0, 0.0), "passes")):
            self.assertEqual(R.grade(s(*v), True), want)
            self.assertEqual(R.grade(s(*v), False), want)

    def test_open(self):
        self.assertEqual(R.grade(s(0.29, 0.5, 0.01), False), "open")
        self.assertEqual(R.grade(s(0.31, 0.5, 0.01), False), "open")
        self.assertEqual(R.grade(s(0.31, 0.5, 0.01), True), "fails")
        self.assertEqual(R.grade(s(0.29, 0.5, 0.01), True), "passes")
        self.assertEqual(R.grade(s(0.29, 5.0, 0.01), False), "fails")  # the other value has already failed
        self.assertEqual(R.grade(s(0.28, 0.5, 0.0099), False), "passes")

    def test_table(self):
        P, F, O = "passes", "fails", "open"
        self.assertIn("no verdict: today", R.outcome(P, F, P))
        self.assertIn("next comes its bias", R.outcome(F, P, P))
        self.assertIn("only the average", R.outcome(F, F, P))
        self.assertIn("doesn't cure", R.outcome(F, F, F))
        self.assertIn("look for an error", R.outcome(F, P, F))
        for t in ((O, F, F), (F, O, F), (F, F, O)):
            self.assertIn("add shifts", R.outcome(*t))


class Everything(unittest.TestCase):
    def test_average_helps_when_seeds_are_independent(self):
        o = R.evaluate(world({"net1": 0.35, "net2": 0.1, "trees": 2.0}), SIGMA)
        self.assertEqual([o["methods"][k]["grade"] for k in ("trees", "net1, single", "net1, average of 5", "net2, single")],
                         ["fails", "fails", "passes", "passes"])
        n = o["networks"]["net1"]
        self.assertIn("only the average", n["outcome"])
        self.assertAlmostEqual(n["average_moves_less_by"], 5 ** 0.5, delta=0.35)
        m = n["movement_with_other_numbers"]
        self.assertAlmostEqual(m[1] / m[20], 20 ** 0.5, delta=1.5)

    def test_average_does_not_help_when_seeds_move_together(self):
        o = R.evaluate(world({"net1": 0.6, "net2": 0.6, "trees": 2.0}, own=0.0, shared=1.0), SIGMA)
        self.assertIn("doesn't cure", o["networks"]["net1"]["outcome"])
        self.assertAlmostEqual(o["networks"]["net1"]["average_moves_less_by"], 1.0, 6)
        m = o["networks"]["net1"]["movement_with_other_numbers"]
        self.assertAlmostEqual(m[1], m[20], 6)

    def test_nothing_moves(self):
        o = R.evaluate(world({"net1": 0.0, "net2": 0.1, "trees": 2.0}), SIGMA)
        self.assertFalse(o["networks"]["net1"]["anything_moved"])
        self.assertTrue(o["networks"]["net2"]["anything_moved"])
        self.assertEqual(o["methods"]["net1, single"]["maximum"]["value"], 0.0)

    def test_added_shifts_count(self):
        F = world({"net1": 0.1, "net2": 0.1, "trees": 2.0}, more=("net1",))
        a = R.evaluate(F, SIGMA, ("net1",))["methods"]["net1, single"]
        for r in F:
            if r.method == "net1" and r.shift in D.MORE_SHIFTS:
                F[r] = np.full(Q, 5.5)
        b = R.evaluate(F, SIGMA, ("net1",))["methods"]["net1, single"]
        c = R.evaluate(F, SIGMA)["methods"]["net1, single"]
        self.assertGreater(b["median"]["value"], 3 * a["median"]["value"])
        self.assertLess(c["median"]["value"], 0.3)

    def test_a_repeat_that_differs_is_reported(self):
        F = world({"net1": 0.1, "net2": 0.1, "trees": 2.0})
        F[D.Run("net2", "fixed", 1, None, True)] = np.full(Q, 5.0001)
        o = R.evaluate(F, SIGMA)["networks"]
        self.assertEqual((o["net1"]["repeat_identical"], o["net2"]["repeat_identical"]), (True, False))

    def test_quantities(self):
        U, sigma = R.quantities()
        self.assertEqual((len(U), len(sigma)), (Q, Q))
        self.assertTrue(np.all(sigma > 0) and np.all(sigma < 1))
        with self.assertRaisesRegex(SystemExit, "pinned"):
            R.pinned(D.SIGMA, "0" * 64)


class Main(unittest.TestCase):
    def go(self, passed=True, code=lambda r: "a", weights=lambda r: "w", gpu=lambda r: "A"):
        """The whole program on made-up products. Returns the result file's content."""
        import nr_run
        F = world({"net1": 0.1, "net2": 0.1, "trees": 2.0})
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(nr_run, "check", lambda out, job, m=None: {"job": job, "passed": passed or job == "first"}), \
                mock.patch.object(nr_run, "read", lambda out, r: (F[r], {"code": code(r), "weights_sha256": weights(r), "run": r._asdict(), "machine": {"gpu": gpu(r)}})), \
                mock.patch.object(R, "quantities", lambda: (np.eye(Q), SIGMA)):
            to = Path(d) / "r.json"
            try:
                self.assertEqual(R.main(["--out", d, "--to", str(to)]), 0)
            except SystemExit:
                self.assertFalse(to.exists())
                raise
            with self.assertRaisesRegex(SystemExit, "exists"):
                R.main(["--out", d, "--to", str(to)])
            return json.loads(to.read_text())

    def test_reads_once(self):
        rec = self.go()
        self.assertEqual((rec["runs"], rec["plan_sha256"]), (D.N_RUNS, D.PLAN_SHA256))
        self.assertEqual(rec["methods"]["trees"]["grade"], "fails")

    def test_no_number_after_a_failed_control(self):
        with self.assertRaisesRegex(SystemExit, "no number"):
            self.go(passed=False)

    def test_one_program_and_one_background_fit(self):
        with self.assertRaisesRegex(SystemExit, "share"):
            self.go(code=lambda r: str(r.shift == 4))
        with self.assertRaisesRegex(SystemExit, "share"):
            self.go(weights=lambda r: str(r.method == "net2"))
        with self.assertRaisesRegex(SystemExit, "share"):
            self.go(gpu=lambda r: str(r.shift == 4))


if __name__ == "__main__":
    unittest.main()
