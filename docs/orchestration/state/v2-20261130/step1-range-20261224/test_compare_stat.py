"""Tests of compare_stat.compare on made-up numbers; no real uncertainty is opened."""
import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_stat as c


class T(unittest.TestCase):
    def test_r_is_about_zero_not_about_the_mean(self):
        r = c.compare(["a", "b"], [np.array([.3, .1])] * 10, {"a": .5, "b": .05})
        self.assertAlmostEqual(r[0][1], .3); self.assertEqual([q[0] for q in r if q[1] > q[2]], ["b"])

    def test_signs_do_not_cancel(self):
        self.assertAlmostEqual(c.compare(["a"], [np.array([.2 * (-1) ** i]) for i in range(10)], {"a": .5})[0][1], .2)

    def test_bins_without_s_are_left_out(self):
        self.assertEqual([q[0] for q in c.compare(["a", "b"], [np.ones(2)] * 10, {"b": 1})], ["b"])

    def test_stops(self):
        for shifts, s in (([np.ones(1)] * 9, {"a": .5}), ([np.ones(1)] * 10, {"a": 0}), ([np.ones(1)] * 10, {"a": 1.1}), ([np.array([np.nan])] * 10, {"a": .5})):
            with self.assertRaises(SystemExit):
                c.compare(["a"], shifts, s)


if __name__ == "__main__":
    unittest.main()
