"""Tests for v2_f2d_sequence.coverage_freeze: section 4.6's steps 2-5 on small synthetic C_T (section 7.2, "The
sequence of section 4.6", and the K = 1, zero-diagonal, all-zero and non-finite edge cases)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_sequence as sq  # noqa: E402  (first, so the module under test is the one beside these tests)
import v2_f2d_grade as g  # noqa: E402
import fd_1b_null as fn  # noqa: E402

SMALL = {"n_mc": 4000, "n_mat": 12, "n_vec": 400}
N = 40                  # K = 3: N - K - 2 = 35 >= 30, the coverage joint exists
N_ABSENT = 34           # K = 3: 29 < 30, it does not


def case(C_stat, gauss_rest=None, deltas=()):
    C_stat = np.asarray(C_stat, float)
    gauss_rest = np.zeros_like(C_stat) if gauss_rest is None else np.asarray(gauss_rest, float)
    laws = [fn.Discrete.two_point(np.asarray(d, float)) for d in deltas]
    gauss = gauss_rest + C_stat
    C_T = gauss + sum((law.cov() for law in laws), np.zeros_like(gauss))
    return C_T, laws, gauss, gauss_rest, C_stat


def root(k=0):
    return g.stream_root(3_000_000 + k, 2, 0)


GOOD = case(np.diag([0.5, 0.4, 0.6]), np.diag([0.1, 0.1, 0.1]), deltas=([0.3, 0.2, 0.1], [0.0, 0.25, -0.2]))


class Sequence(unittest.TestCase):
    def test_all_formed(self):
        out = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        self.assertEqual((out["per_bin"], out["joint"]), ("formed", "formed"))
        self.assertEqual(out["reference"]["seed"], g.streams(root())[0])
        self.assertIsNotNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isfinite(out["reference"]["p_used"])))
        self.assertGreater(out["diagnostic"]["joint_divisor"], 0)
        self.assertTrue(np.all(out["diagnostic"]["cell_divisor"] == SMALL["n_mat"]))
        again = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        self.assertEqual(again["diagnostic"]["digest"], out["diagnostic"]["digest"])
        other = sq.coverage_freeze(*GOOD, N, root(1), **SMALL)
        self.assertNotEqual(other["diagnostic"]["digest"], out["diagnostic"]["digest"])

    def test_per_bin_draws_do_not_depend_on_the_joint(self):
        a = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        b = sq.coverage_freeze(*GOOD, N_ABSENT, root(), **SMALL)
        self.assertTrue(np.array_equal(a["reference"]["p_cell"], b["reference"]["p_cell"]))
        direct = g.fixed_reference(GOOD[1], GOOD[2], GOOD[0], g.streams(root())[0], joint=False, n_mc=SMALL["n_mc"])
        self.assertTrue(np.array_equal(a["reference"]["p_cell"], direct["p_cell"]))

    def test_joint_gate_fails_on_a_gradable_matrix(self):
        """A gradable marginal bin and an existing joint family that fails a matrix gate: the per-bin family is graded,
        the joint is INCONCLUSIVE, and neither q(T) nor a joint diagnostic is computed."""
        C = case([[1.0, 1.0, 0.0], [1.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
        with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
            out = sq.coverage_freeze(*C, N, root(), **SMALL)
        self.assertEqual((out["per_bin"], out["joint"]), ("formed", "INCONCLUSIVE"))
        self.assertIsNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["q"])))
        self.assertEqual(out["diagnostic"]["joint_divisor"], 0)
        with mock.patch.object(g, "noise_diagnostic", wraps=g.noise_diagnostic) as spy:
            sq.coverage_freeze(*C, N, root(), **SMALL)
        self.assertIs(spy.call_args.args[6], False)                    # no joint contents asked for

    def test_a_simulated_content_in_an_ungradable_bin_stops(self):
        C = case(np.diag([1.0, 0.7, 0.0]))
        real = g.noise_diagnostic

        def leaky(*a, **k):
            d = real(*a, **k)
            d["pi"][:, 2] = 0.5
            return d
        with mock.patch.object(g, "noise_diagnostic", side_effect=leaky):
            with self.assertRaises(sq.SequenceStop):
                sq.coverage_freeze(*C, N_ABSENT, root(), **SMALL)

    def test_a_zero_diagonal_bin(self):
        C = case(np.diag([1.0, 0.7, 0.0]))
        with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
            out = sq.coverage_freeze(*C, N, root(), **SMALL)
        self.assertEqual(out["gradable"], [True, True, False])
        self.assertEqual(out["joint"], "INCONCLUSIVE")
        p = out["reference"]["p_used"]
        self.assertTrue(np.isnan(p[2]) and np.all(np.isfinite(p[:2])))
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["pi"][:, 2])))
        self.assertEqual(out["diagnostic"]["cell_divisor"].tolist(), [SMALL["n_mat"], SMALL["n_mat"], 0])

    def test_no_gradable_bin_draws_nothing(self):
        C = case(np.zeros((3, 3)))
        with mock.patch.object(fn, "check_matched", side_effect=AssertionError("check_matched called")), \
                mock.patch.object(g, "noise_diagnostic", side_effect=AssertionError("matrices drawn")), \
                mock.patch.object(g, "fixed_reference", side_effect=AssertionError("reference drawn")):
            for n, joint in ((N, "INCONCLUSIVE"), (N_ABSENT, "absent")):
                out = sq.coverage_freeze(*C, n, root(), **SMALL)
                self.assertEqual(out["per_bin"], "INCONCLUSIVE")
                self.assertEqual(out["joint"], joint)
                self.assertIsNone(out["reference"])
                self.assertIsNone(out["diagnostic"])

    def test_joint_absent(self):
        out = sq.coverage_freeze(*GOOD, N_ABSENT, root(), **SMALL)
        self.assertEqual(out["joint"], "absent")
        self.assertIsNone(out["reference"]["q_used"])
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["q"])))
        self.assertEqual(out["diagnostic"]["joint_divisor"], 0)

    def test_k_equal_one(self):
        C = case([[0.8]], [[0.2]], deltas=([0.4],))
        out = sq.coverage_freeze(*C, 32, root(), **SMALL)          # K = 1: 32 - 3 = 29, no joint
        self.assertEqual(out["joint"], "absent")
        self.assertEqual(out["per_bin"], "formed")
        self.assertEqual(out["reference"]["p_used"].shape, (1,))

    def test_non_finite_or_misshapen_stops(self):
        C = list(GOOD)
        C[0] = GOOD[0].copy()
        C[0][1, 2] = np.inf
        with self.assertRaises(sq.SequenceStop):
            sq.coverage_freeze(*C, N, root(), **SMALL)
        for bad in (np.zeros((2, 3)), np.zeros((0, 0)), np.zeros(3)):
            C[0] = bad
            with self.assertRaises(sq.SequenceStop):
                sq.coverage_freeze(*C, N, root(), **SMALL)


    def test_the_count_gate_is_derived_not_given(self):
        """The read's case: a full-rank K = 19 matrix at N = 50 (N - K - 2 = 29) forms no joint reference."""
        rng = np.random.default_rng(5)
        A = rng.standard_normal((19, 40))
        C = case(A @ A.T / 40 + np.eye(19) * 0.1)
        self.assertTrue(g.joint_conditioned(C[0]))
        with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
            out = sq.coverage_freeze(*C, 50, root(), **{**SMALL, "n_mat": 3})
        self.assertEqual(out["joint"], "absent")
        self.assertIsNone(out["reference"]["q_used"])
        out = sq.coverage_freeze(*C, 51, root(), **{**SMALL, "n_mat": 3})        # 30: it exists
        self.assertEqual(out["joint"], "formed")

    def test_each_matrix_gate_alone_makes_the_joint_inconclusive(self):
        rank_only = np.diag([1.0, 1e-14, 1.0])          # numerically rank-deficient; its correlation matrix is I
        rho = 1 - 5e-12
        eig_only = np.array([[1.0, rho, 0.0], [rho, 1.0, 0.0], [0.0, 0.0, 1.0]])   # full rank; eigenvalue ratio low
        self.assertFalse(g.full_rank(rank_only))
        self.assertGreaterEqual(g.corr_eig_ratio(rank_only), g.EIG_RATIO)
        self.assertTrue(g.full_rank(eig_only))
        self.assertLess(g.corr_eig_ratio(eig_only), g.EIG_RATIO)
        for C_stat in (rank_only, eig_only):
            with self.subTest(C=C_stat.tolist()):
                C = case(C_stat)
                with mock.patch.object(g, "_joint_inside", side_effect=AssertionError("joint content computed")):
                    out = sq.coverage_freeze(*C, N, root(), **SMALL)
                self.assertEqual(out["joint"], "INCONCLUSIVE")
                self.assertEqual(out["per_bin"], "formed")

    def test_a_gradable_bin_with_a_zero_simulated_diagonal_reduces_its_divisor(self):
        real = g.noise_diagnostic

        def one_zero(*a, **k):
            d = real(*a, **k)
            d["pi"][4, 1] = np.nan                       # matrix 4 left bin 1 out (its simulated diagonal was 0)
            return d
        with mock.patch.object(g, "noise_diagnostic", side_effect=one_zero):
            out = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        self.assertEqual(out["diagnostic"]["cell_divisor"].tolist(), [SMALL["n_mat"], SMALL["n_mat"] - 1,
                                                                      SMALL["n_mat"]])

    def test_a_simulated_matrix_failing_only_its_joint_gate(self):
        real, calls = g.joint_conditioned, []

        def gate(C):
            calls.append(1)
            return False if len(calls) == 4 else real(C)  # call 1 is the delivered C_T; call 4 is matrix 2
        with mock.patch.object(g, "joint_conditioned", side_effect=gate):
            out = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        self.assertEqual(out["joint"], "formed")
        self.assertEqual(out["diagnostic"]["joint_divisor"], SMALL["n_mat"] - 1)
        self.assertTrue(np.isnan(out["diagnostic"]["q"][2]))
        self.assertTrue(np.all(np.isfinite(out["diagnostic"]["cell_divisor"])))


class Bound(unittest.TestCase):
    """bound_freeze against a support receipt built by v2_f2d_support's own ledger and stream roots."""

    @classmethod
    def setUpClass(cls):
        import v2_f2d_support as vs
        K = {b: 0 for b in g.BINNINGS}
        K["C16"] = 3
        cls.base = {"schema": vs.SCHEMA, "K": K, "ledger": vs.ledger(K), "stream_roots": vs.stream_roots()}

    def receipt(self):
        import copy
        return copy.deepcopy(self.base)

    def test_k_n_and_root_come_from_the_receipt(self):
        with mock.patch.object(sq, "coverage_freeze", return_value={"called": True}) as cf:
            sq.bound_freeze(self.receipt(), "C16", "g18/minus2", "50", *GOOD)
        args = cf.call_args.args
        self.assertEqual(args[5], 50)
        self.assertEqual(args[6].entropy, g.stream_root(sq.ll5d.NULL_SEED["g18/minus2"], 0, 0).entropy)
        sq.bound_freeze(self.receipt(), "C16", "ar23/all", "N", *GOOD, **SMALL)
        b = sq.from_support(self.receipt(), "C16", "ar23/all", "N")
        self.assertEqual((b["K"], b["N"], b["joint_exists"]), (3, 2000, True))
        self.assertEqual(b["root"].entropy, g.stream_root(sq.ll5d.NULL_SEED["ar23/all"], 0, 1).entropy)

    def test_k_zero_is_skipped_and_draws_nothing(self):
        with mock.patch.object(g, "fixed_reference", side_effect=AssertionError("reference drawn")), \
                mock.patch.object(g, "noise_diagnostic", side_effect=AssertionError("matrices drawn")):
            out = sq.bound_freeze(self.receipt(), "P-pT", "g18/minus2", "50", None, [], None, None, None)
        self.assertEqual(out["K"], 0)
        self.assertIn("skipped", out)

    def test_a_receipt_that_disagrees_stops(self):
        r = self.receipt()
        next(x for x in r["stream_roots"] if (x["key"], x["binning_index"], x["branch_index"])
             == ("g18/all", 0, 0))["state_sha256"] = "0" * 64
        cases = {"root digest": (r, "C16", "g18/all", "50")}
        r = self.receipt()
        r["ledger"]["families"] = [f for f in r["ledger"]["families"]
                                   if not (f["kind"] == "coverage-joint" and f["set"] == "G18/minus2")]
        cases["ledger without the joint"] = (r, "C16", "g18/minus2", "50")
        r = self.receipt()
        r["schema"] = "v2-f2d-support/0"
        cases["schema"] = (r, "C16", "g18/minus2", "50")
        cases["unknown branch"] = (self.receipt(), "C16", "g18/minus2", "100")
        cases["unknown key"] = (self.receipt(), "P-pT", "g18/plus2", "50")   # K = 0: the ledger check passes
        for why, (rec, b, k, br) in cases.items():
            with self.subTest(why), self.assertRaises(sq.SequenceStop):
                sq.bound_freeze(rec, b, k, br, *GOOD, **SMALL)
        with self.assertRaises(sq.SequenceStop):
            sq.bound_freeze(self.receipt(), "C16", "g18/minus2", "50", np.eye(4), *GOOD[1:], **SMALL)

    def test_the_root_entry_must_be_the_right_one(self):
        r = self.receipt()
        e = next(x for x in r["stream_roots"] if (x["key"], x["binning_index"], x["branch_index"])
                 == ("g18/minus2", 0, 0))
        other = next(x for x in r["stream_roots"] if (x["key"], x["binning_index"], x["branch_index"])
                     == ("g18/minus2", 0, 1))
        e["state_sha256"] = other["state_sha256"]
        with self.assertRaises(sq.SequenceStop):
            sq.from_support(r, "C16", "g18/minus2", "50")


class Record(unittest.TestCase):
    def test_the_record_is_strict_json_for_the_driver(self):
        import json
        import v2_f2d_driver as dr
        C = case(np.diag([1.0, 0.7, 0.0]))
        out = sq.coverage_freeze(*C, N, root(), **SMALL)
        with self.assertRaises(ValueError):
            dr._canonical({"coverage": out["diagnostic"]["q"].tolist()})      # raw: NaN refused
        rec = sq.record(out)
        text = dr._canonical({"coverage": rec}).decode()
        back = json.loads(text)["coverage"]
        self.assertIsNone(back["reference"]["p_used"][2])
        self.assertEqual(back["reference"]["p_used"][:2], out["reference"]["p_used"][:2].tolist())
        self.assertEqual(back["diagnostic"]["cell_divisor"], [SMALL["n_mat"], SMALL["n_mat"], 0])
        self.assertEqual(back["diagnostic"]["digest"], out["diagnostic"]["digest"])
        with self.assertRaises(sq.SequenceStop):
            sq.record({"x": np.array([1.0, np.inf])})
        with self.assertRaises(sq.SequenceStop):
            sq.record({"x": object()})


class Poison:
    """An error-vector entry that fails if any content is formed from it."""
    def __abs__(self):
        raise AssertionError("an ungradable bin's content was formed")
    __float__ = __abs__


class DeltaRead(unittest.TestCase):
    """The delta read's item 9: section 4.6's order. Step 3 forms the marginal reference, for the gradable bins
    only; step 4's joint gates come after it; q(T) is formed only if both pass, from the same draws."""

    def test_the_marginal_reference_comes_before_the_joint_gates(self):
        order = []
        real_ref, real_gate = g.fixed_reference, g.joint_conditioned

        def ref(*a, **k):
            order.append("reference")
            return real_ref(*a, **k)

        def gate(C):
            order.append("gate")
            return real_gate(C)
        with mock.patch.object(g, "fixed_reference", ref), mock.patch.object(g, "joint_conditioned", gate):
            out = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        self.assertEqual(order[:2], ["reference", "gate"])
        self.assertEqual(out["joint"], "formed")

    def test_q_is_formed_from_the_same_draws(self):
        """q(T) against an independent pass over step 3's draws: default_rng(seed), fd_1b_null's chunks."""
        out = sq.coverage_freeze(*GOOD, N, root(), **SMALL)
        C_T, laws, gauss = GOOD[0], GOOD[1], GOOD[2]
        rng = np.random.default_rng(g.streams(root())[0])
        cut = fn.chi2_ppf(g.P0, 3)
        inside, jin, done = np.zeros(3), 0, 0
        while done < SMALL["n_mc"]:
            m = min(fn.CHUNK, SMALL["n_mc"] - done)
            E = fn.simulate(laws, gauss, m, rng)
            inside += np.sum(np.abs(E) <= np.sqrt(np.diag(C_T)), axis=0)
            jin += int(np.sum(fn.chi2_nonnull(E, C_T)[0] <= cut))
            done += m
        self.assertEqual(out["reference"]["q_joint"], jin / SMALL["n_mc"])
        self.assertTrue(np.array_equal(out["reference"]["p_cell"], inside / SMALL["n_mc"]))

    def test_the_grader_forms_only_the_masked_bins(self):
        """fixed_reference and noise_diagnostic given a gradable mask: the masked-out bin (here of positive variance)
        is never formed, and the other bins' contents are unchanged."""
        C_T, laws, gauss, gauss_rest, C_stat = GOOD
        mask = np.array([True, False, True])
        real = fn.simulate

        def poisoned(laws, gauss, m, rng):
            E = real(laws, gauss, m, rng).astype(object)
            E[:, 1] = Poison()
            return E
        with mock.patch.object(fn, "simulate", poisoned):
            ref = g.fixed_reference(laws, gauss, C_T, 5, joint=False, n_mc=2000, gradable=mask)
            d = g.noise_diagnostic(laws, gauss_rest, C_stat, N, np.random.default_rng(1), np.random.default_rng(2),
                                   False, n_mat=4, n_vec=200, gradable=mask)
        full = g.fixed_reference(laws, gauss, C_T, 5, joint=False, n_mc=2000)
        dfull = g.noise_diagnostic(laws, gauss_rest, C_stat, N, np.random.default_rng(1), np.random.default_rng(2),
                                   False, n_mat=4, n_vec=200)
        self.assertTrue(np.isnan(ref["p_cell"][1]) and np.all(np.isnan(d["pi"][:, 1])))
        self.assertTrue(np.array_equal(ref["p_cell"][mask], full["p_cell"][mask]))
        self.assertTrue(np.array_equal(d["pi"][:, mask], dfull["pi"][:, mask]))
        for bad in ([True, False], np.ones((3, 1), bool)):
            with self.subTest(bad=bad), self.assertRaises(g.Refusal):
                g.fixed_reference(laws, gauss, C_T, 5, joint=False, n_mc=10, gradable=bad)
            with self.subTest(bad=bad), self.assertRaises(g.Refusal):
                g.noise_diagnostic(laws, gauss_rest, C_stat, N, np.random.default_rng(1), np.random.default_rng(2),
                                   False, n_mat=1, n_vec=10, gradable=bad)

    def test_ungradable_contents_are_never_formed(self):
        """Bin 1 has a zero variance: no content of it is formed, in the reference or in the diagnostic."""
        C = case(np.diag([0.5, 0.0, 0.6]), np.diag([0.1, 0.0, 0.1]), deltas=([0.3, 0.0, 0.1],))
        real = fn.simulate

        def poisoned(laws, gauss, m, rng):
            E = real(laws, gauss, m, rng).astype(object)
            E[:, 1] = Poison()
            return E
        with mock.patch.object(fn, "simulate", poisoned):
            out = sq.coverage_freeze(*C, N, root(), **SMALL)
        self.assertEqual(out["gradable"], [True, False, True])
        self.assertEqual((out["per_bin"], out["joint"]), ("formed", "INCONCLUSIVE"))
        for k in ("p_cell", "se_cell", "p_used"):
            self.assertTrue(np.isnan(out["reference"][k][1]) and np.all(np.isfinite(out["reference"][k][[0, 2]])))
        self.assertTrue(np.all(np.isnan(out["diagnostic"]["pi"][:, 1])))
        self.assertEqual(out["diagnostic"]["cell_divisor"].tolist(), [SMALL["n_mat"], 0, SMALL["n_mat"]])
        plain = sq.coverage_freeze(*C, N, root(), **SMALL)
        for k in ("p_cell", "p_used"):
            self.assertTrue(np.array_equal(out["reference"][k], plain["reference"][k], equal_nan=True))
        self.assertEqual(out["diagnostic"]["digest"], plain["diagnostic"]["digest"])


if __name__ == "__main__":
    unittest.main()
