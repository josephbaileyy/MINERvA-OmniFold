import unittest

import nr_fake  # noqa: F401  (paths)
import nr_design as D


class Design(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual([len(D.runs(m)) for m in D.METHODS], [56, 56, 12])
        j = D.jobs()
        self.assertEqual((len(j["first"]), len(j["main"])), (6, 128))
        self.assertEqual(len({r.rid for g in j.values() for r in g}), 134)

    def test_first_job_has_each_kind_and_every_repeat(self):
        self.assertEqual({r.rid for r in D.jobs()["first"]},
                         {"nr_net1_fixed_s1_j-", "nr_net1_fixed_s1_j-_r", "nr_net2_fixed_s1_j-", "nr_net2_fixed_s1_j-_r",
                          "nr_trees_fixed_s42_j-", "nr_trees_refit_s42_j-_r"})

    def test_added_shifts(self):
        self.assertEqual([len(D.runs(m, more=True)) for m in D.METHODS], [50, 50, 10])
        self.assertFalse({r.shift for r in D.runs("net1", more=True)} & set(D.SHIFTS))

    def test_ids(self):
        for r in D.jobs()["main"] + D.runs("net2", more=True):
            self.assertEqual(D.by_id(r.rid), r)
        for bad in ("nr_net3_fixed_s1_j1", "nr_net1_refit_s1_j1", "nr_net1_fixed_s6_j1"):
            with self.assertRaises(ValueError):
                D.by_id(bad)
        with self.assertRaises(ValueError):
            D.runs("smooth")

    def test_limits_are_the_gates(self):
        import estimator_stability_analyze as G
        self.assertEqual((D.LIMIT_MEDIAN, D.LIMIT_MAX, D.N_QUANTITIES, D.SIGMA_SHA256),
                         (G.BOUND_MEDIAN, G.BOUND_MAX, G.N_FUNCTIONALS, G.SIGMA_RECEIPT_SHA256))


if __name__ == "__main__":
    unittest.main()
