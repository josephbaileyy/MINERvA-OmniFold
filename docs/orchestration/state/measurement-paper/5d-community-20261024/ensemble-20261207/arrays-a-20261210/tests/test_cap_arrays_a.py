#!/usr/bin/env python3
"""Tests of cap_arrays_a.cap_gate (local; no NERSC). Run: python3 -B tests/test_cap_arrays_a.py [-v]

The director (2026-12-10): the §7(A) package's cap gate fails closed, on binding 2's pattern. Expected values are
computed here from literal seconds, apart from the code under test. A success path that refuses is a FAILURE, never an
ERROR, so the mutant runner scores a stricter gate as killed.
"""
import inspect
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent        # the package (this file is in its tests/)
sys.path.insert(0, str(HERE))
import cap_arrays_a as ca  # noqa: E402

# example limits (not the plan's): 11 tasks of a 175-member class at 16 per task
N, MAIN, REP, FIRST = 11, "01:30:00", "00:30:00", "00:10:00"
HELD_S = 11 * 5400 + 11 * 1800 + 600              # 79,800 s
HELD = HELD_S / 3600                              # 22.1667 node-h


class CapGate(unittest.TestCase):
    def passes(self, *a, **kw):
        try:
            return ca.cap_gate(*a, **kw)
        except ca.Refused as e:
            self.fail(f"the cap gate refused {a} {kw}: {e}")

    def refuses(self, why, *a, **kw):
        try:
            with self.assertRaises(ca.Refused) as cm:
                ca.cap_gate(*a, **kw)
        except Exception as e:                       # a crash is not a refusal
            if isinstance(e, self.failureException):
                raise
            self.fail(f"the cap gate crashed instead of refusing: {e!r}")
        self.assertIn(why, str(cm.exception))

    def test_held_is_every_tasks_full_limit_plus_the_first(self):
        self.assertEqual(self.passes(N, MAIN, REP, FIRST, HELD, HELD), round(HELD, 3))
        self.assertEqual(self.passes(1, "00:00:01", "00:00:01", "00:00:01", 1, 1), round(3 / 3600, 3))

    def test_a_concurrency_throttle_does_not_lower_the_held(self):
        # the gate takes no %C: n_tasks full limits are what a submit holds, throttled or not
        self.assertEqual(list(inspect.signature(ca.cap_gate).parameters),
                         ["n_tasks", "tl_main", "tl_repeat", "tl_first", "reservation_node_h", "cap_node_h",
                          "iris_balance"])

    def test_the_cap_boundary_is_exact(self):
        self.passes(N, MAIN, REP, FIRST, 100, HELD_S / 3600)
        self.refuses("over the director's cap", N, MAIN, REP, FIRST, 100, (HELD_S - 1) / 3600)

    def test_past_the_cap_is_refused(self):
        self.refuses("over the director's cap", N, MAIN, REP, FIRST, 100, 20)
        self.refuses("over the director's cap", N + 1, MAIN, REP, FIRST, 100, HELD)

    def test_each_limit_counts(self):
        # one second more on any limit (the first once, main and repeat per task) passes the exact cap
        for tls, extra in (((MAIN, REP, "00:10:01"), 1), (("01:30:01", REP, FIRST), N), ((MAIN, "00:30:01", FIRST), N)):
            self.refuses("over the director's cap", N, *tls, 100, HELD)
            self.passes(N, *tls, 100, (HELD_S + extra) / 3600)

    def test_the_reservation_must_cover_the_held(self):
        self.passes(N, MAIN, REP, FIRST, HELD_S / 3600, 100)
        self.refuses("reservation", N, MAIN, REP, FIRST, (HELD_S - 1) / 3600, 100)

    def test_a_null_cap_refuses_until_the_go(self):
        self.refuses("UNBOUND", N, MAIN, REP, FIRST, 100, None)
        self.refuses("UNBOUND", N, MAIN, REP, FIRST, None, 100)

    def test_half_the_iris_balance(self):
        self.passes(N, MAIN, REP, FIRST, 100, 100, iris_balance=2 * HELD_S / 3600)
        self.refuses("half the m3246_g balance", N, MAIN, REP, FIRST, 100, 100, iris_balance=2 * (HELD_S - 1) / 3600)
        self.passes(N, MAIN, REP, FIRST, 100, 100, iris_balance=None)

    def test_a_time_limit_that_is_not_hh_mm_ss_refuses(self):
        for bad in (None, "", "90", "1:30", "01:60:00", "01:30:60", "100:00:00", "-01:00:00", " 01:30:00", 5400,
                    5400.0, b"01:30:00", "01:30:00\n"):
            for pos in range(3):
                tls = [MAIN, REP, FIRST]
                tls[pos] = bad
                self.refuses("is not HH:MM:SS", N, *tls, 100, 100)

    def test_a_zero_time_limit_refuses(self):
        for pos in range(3):
            tls = [MAIN, REP, FIRST]
            tls[pos] = "00:00:00"
            self.refuses("is zero", N, *tls, 100, 100)

    def test_a_task_count_that_is_not_a_positive_int_refuses(self):
        for bad in (0, -1, 1.0, "11", None, True):
            self.refuses("n_tasks", bad, MAIN, REP, FIRST, 100, 100)

    def test_a_cap_or_reservation_that_is_not_a_positive_number_refuses(self):
        for bad in (0, -1, float("nan"), float("inf"), "100", True):
            self.refuses("cap_node_h", N, MAIN, REP, FIRST, 100, bad)
            self.refuses("reservation_node_h", N, MAIN, REP, FIRST, bad, 100)
        for bad in (0, -1, float("nan"), "50", True):
            self.refuses("iris balance", N, MAIN, REP, FIRST, 100, 100, iris_balance=bad)


class ThePlan(unittest.TestCase):
    """The committed plan.json's own limits, priced here from literal seconds."""

    def test_the_plans_held_fits_its_reservation_and_refuses_while_the_cap_is_null(self):
        s = json.loads((HERE / "plan.json").read_text())["classes"]["universes"]
        secs = {k: sum(int(x) * f for x, f in zip(s[k].split(":"), (3600, 60, 1)))
                for k in ("time_limit", "repeat_time_limit", "first_time_limit")}
        n = math.ceil(175 / s["members_per_task"])
        held_s = n * (secs["time_limit"] + secs["repeat_time_limit"]) + secs["first_time_limit"]
        self.assertLessEqual(held_s / 3600, s["reservation_node_h"])
        if s["cap_node_h"] is None:
            with self.assertRaises(ca.Refused):
                ca.cap_gate(n, s["time_limit"], s["repeat_time_limit"], s["first_time_limit"],
                            s["reservation_node_h"], s["cap_node_h"])
        else:
            self.assertEqual(ca.cap_gate(n, s["time_limit"], s["repeat_time_limit"], s["first_time_limit"],
                                         s["reservation_node_h"], s["cap_node_h"]), round(held_s / 3600, 3))


if __name__ == "__main__":
    unittest.main()
