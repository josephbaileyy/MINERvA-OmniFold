"""EAVAIL139 D1, D2, D5, D6: the charged-pion helper (no ROOT)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import eavail_pion_mass as epm  # noqa: E402

BEFORE = epm.MARKER_REQUIRED_SINCE_EPOCH - 86400.0
AFTER = epm.MARKER_REQUIRED_SINCE_EPOCH + 1.0


class _Named:
    def __init__(self, title):
        self._t = title

    def GetTitle(self):
        return self._t


class _File:
    """The two calls the helper makes on a ROOT.TFile."""

    def __init__(self, marker=None):
        self._m = marker

    def Get(self, name):
        return _Named(self._m) if (name == epm.LOOP_MARKER and self._m is not None) else None


def sums(rng, n=500):
    """(E_avail at 135, at 139.57, MC_npip) for random final states, summed as GetEAvailableTrue sums."""
    e135, e139, npip = [], [], []
    for _ in range(n):
        pis = rng.uniform(139.6, 2000.0, int(rng.poisson(1.3)))
        prot = rng.uniform(938.3, 2500.0, int(rng.poisson(0.7)))
        a = b = 0.0
        for e in prot:
            a += e - 938.27; b += e - 938.27
        for e in pis:
            a += e - 135.0; b += e - 139.57
        e135.append(a / 1000.0); e139.append(b / 1000.0); npip.append(int(np.sum(pis - 139.57 > 0)))
    return np.array(e135), np.array(e139), np.array(npip)


class TestShift(unittest.TestCase):
    def test_constants_and_per_pion_shift(self):
        self.assertEqual(epm.ALLOWED_MEV, (135.0, 139.57))
        self.assertEqual(epm.per_pion_shift_gev(135.0, 139.57), (139.57 - 135.0) / 1000.0)
        self.assertAlmostEqual(epm.per_pion_shift_gev(135, 139.57), 0.00457, places=15)
        self.assertEqual(epm.per_pion_shift_gev(139.57, 139.57), 0.0)
        self.assertEqual(epm.per_pion_shift_gev(135, 135), 0.0)

    def test_refuses_unshift_and_unknown_constants(self):
        with self.assertRaises(epm.EavailMassError):
            epm.per_pion_shift_gev(139.57, 135.0)
        for bad in (134.97, 139.570001, "x", None, float("nan")):
            with self.assertRaises(epm.EavailMassError):
                epm.check_mass(bad)

    def test_exact_against_a_139_sum_D6(self):
        """A 135 sum shifted by MC_npip equals the 139.57 sum to ~1e-16 relative (double), and agrees after a
        float32 cast to at most one ulp (D6's declared tolerance)."""
        e135, e139, npip = sums(np.random.default_rng(3))
        got, n_sent = epm.shift_eavail_gev(e135, npip, 135.0, 139.57)
        self.assertEqual(n_sent, 0)
        self.assertTrue(np.allclose(got, e139, rtol=0.0, atol=1e-12))
        g32, w32 = got.astype(np.float32), e139.astype(np.float32)
        ulps = np.abs(g32.view(np.int32).astype(np.int64) - w32.view(np.int32).astype(np.int64))
        self.assertLessEqual(int(ulps.max()), 1)

    def test_same_constant_is_a_copy(self):
        e135, _, npip = sums(np.random.default_rng(4), 20)
        got, _ = epm.shift_eavail_gev(e135, npip, 135.0, 135.0)
        self.assertTrue(np.array_equal(got, e135))
        self.assertIsNot(got, e135)

    def test_sentinels_pass_through_and_are_counted(self):
        ea = np.array([0.5, -9999.0, float("nan"), float("inf"), 1.0])
        got, n = epm.shift_eavail_gev(ea, np.array([1, 2, 3, 1, 0]), 135, 139.57)
        self.assertEqual(n, 3)
        self.assertEqual(got[1], -9999.0)
        self.assertTrue(np.isnan(got[2]) and np.isinf(got[3]))
        self.assertAlmostEqual(got[0], 0.5 - 0.00457, places=15)
        self.assertEqual(got[4], 1.0)

    def test_npip_validation(self):
        for bad in (np.array([1, -1]), np.array([1.5, 0.0]), np.array([np.nan, 1.0])):
            with self.assertRaises(epm.EavailMassError):
                epm.shift_eavail_gev(np.zeros(2), bad, 135, 139.57)
        with self.assertRaises(epm.EavailMassError):
            epm.shift_eavail_gev(np.zeros(2), np.zeros(3), 135, 139.57)


class TestMarker(unittest.TestCase):
    def test_cutoff_epoch_is_computed_from_the_utc_string(self):
        import calendar
        import time
        self.assertEqual(epm.MARKER_REQUIRED_SINCE_EPOCH,
                         calendar.timegm(time.strptime(epm.MARKER_REQUIRED_SINCE_UTC, "%Y-%m-%dT%H:%M:%SZ")))

    def test_marker_wins(self):
        self.assertEqual(epm.loop_mass_from_tfile(_File("139.57"), AFTER), 139.57)
        self.assertEqual(epm.loop_mass_from_tfile(_File("135"), AFTER), 135.0)
        with self.assertRaises(epm.EavailMassError):
            epm.loop_mass_from_tfile(_File("140"), BEFORE)

    def test_unmarked_old_file_is_135_new_file_refuses(self):
        self.assertEqual(epm.loop_mass_from_tfile(_File(), BEFORE), 135.0)
        with self.assertRaises(epm.EavailMassError):
            epm.loop_mass_from_tfile(_File(), AFTER)
        with self.assertRaises(epm.EavailMassError):
            epm.loop_mass_from_tfile(_File(), epm.MARKER_REQUIRED_SINCE_EPOCH)   # the boundary is "after"
        for bad in (None, float("nan"), "1"):
            with self.assertRaises(epm.EavailMassError):
                epm.loop_mass_from_tfile(_File(), bad)

    def test_resolve_v1_target_keeps_old_behaviour_v2_is_strict(self):
        self.assertEqual(epm.resolve_loop_mass(_File(), AFTER, 135), 135.0)       # v1 commands unchanged
        self.assertEqual(epm.resolve_loop_mass(_File("139.57"), AFTER, 135), 139.57)
        with self.assertRaises(epm.EavailMassError):
            epm.resolve_loop_mass(_File(), AFTER, 139.57)
        self.assertEqual(epm.resolve_loop_mass(_File(), BEFORE, 139.57), 135.0)

    def test_eavail_pion_for(self):
        ax = ["eavail", "q3", "W"]
        self.assertIsNone(epm.eavail_pion_for(_File(), AFTER, 135, ax))
        self.assertEqual(epm.eavail_pion_for(_File(), BEFORE, 139.57, ax), (135.0, 139.57))
        self.assertIsNone(epm.eavail_pion_for(_File("139.57"), AFTER, 139.57, ax))
        self.assertIsNone(epm.eavail_pion_for(_File(), BEFORE, 139.57, ["q3"]))
        with self.assertRaises(epm.EavailMassError):
            epm.eavail_pion_for(_File("139.57"), AFTER, 135, ax)                  # un-shift refused
        with self.assertRaises(epm.EavailMassError):
            epm.eavail_pion_for(_File(), AFTER, 139.57, ax)


class TestDumpKey(unittest.TestCase):
    def test_dump_mass_and_preflight_D5(self):
        self.assertEqual(epm.dump_mass({}), 135.0)
        self.assertEqual(epm.dump_mass({epm.DUMP_KEY: np.float64(139.57)}), 139.57)
        epm.require_dump_mass({epm.DUMP_KEY: np.float64(139.57)}, 139.57)
        with self.assertRaises(epm.EavailMassError):
            epm.require_dump_mass({}, 139.57)
        with self.assertRaises(epm.EavailMassError):
            epm.require_dump_mass({epm.DUMP_KEY: np.float64(139.57)}, 135)
        with self.assertRaises(epm.EavailMassError):
            epm.dump_mass({epm.DUMP_KEY: np.float64(140.0)})


if __name__ == "__main__":
    unittest.main()
