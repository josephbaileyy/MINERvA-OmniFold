#!/usr/bin/env python3
"""Tests of part_replica.py on made-up events. PART_REPLICA_ND=<folder> takes s5n_pseudo.py and its neighbours from another folder, with this module copied beside them."""
import itertools
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [os.environ["PART_REPLICA_ND"]] if "PART_REPLICA_ND" in os.environ else [str(HERE), str(HERE.parent)]
import part_replica as p  # noqa: E402

s5n, s5c = p.s5n_pseudo, p.s5n_pseudo.s5c_unfold
ALL = ("data", "simulation", "background")


def experiment(n=4000, seed=1) -> dict:
    r = np.random.default_rng(seed)
    w = r.uniform(0.2, 0.6, n)
    return {"obs": r.random((900, 5)), "obs_counts": r.poisson(1.2, 900).astype(float), "tmpl": r.random((300, 5)), "tmpl_w": np.full(300, 0.2),
            "MCgen": r.random((n, 5)), "w_truth": w, "w_reco": w * r.uniform(0.9, 1.1, n), "flux": np.ones(2)}


def numbers(exp: dict, b: int) -> dict:
    """The joint replica's arrays, drawn here again."""
    d, m, t = (np.random.default_rng(b + k) for k in (0, 10_000_000, 20_000_000))
    pm = m.poisson(1.0, exp["w_truth"].size)
    return {"obs_counts": d.poisson(exp["obs_counts"]), "w_truth": exp["w_truth"] * pm, "w_reco": exp["w_reco"] * pm, "tmpl_w": exp["tmpl_w"] * t.poisson(1.0, exp["tmpl_w"].size)}


class PartReplica(unittest.TestCase):
    def test_every_choice_of_streams(self):
        """The named streams have the joint replica's numbers, the others the experiment's own; the experiment itself doesn't change."""
        exp = experiment()
        before = {k: v.copy() for k, v in exp.items()}
        for b in (1, 200):
            want = numbers(exp, b)
            for n in (1, 2, 3):
                for vary in itertools.permutations(ALL, n):
                    rep = p.part_replica(exp, b, vary)
                    self.assertEqual(set(rep), {*exp, s5c.COMP_KEY})
                    for stream, keys in p.KEYS.items():
                        for k in keys:
                            self.assertTrue(np.array_equal(rep[k], want[k] if stream in vary else before[k]), (vary, k))
                            self.assertFalse(np.array_equal(want[k], before[k]))
                    for k in ("obs", "tmpl", "MCgen", "flux"):
                        self.assertIs(rep[k], exp[k])
                    self.assertTrue(np.array_equal(s5c.completeness_weights(rep), before["w_truth"]))
        for k, v in before.items():
            self.assertTrue(np.array_equal(exp[k], v), k)

    def test_all_three_are_the_joint_replica(self):
        exp = experiment()
        a, b = s5n.bootstrap_replica(exp, 7), p.part_replica(exp, 7, ALL)
        self.assertEqual(set(a), set(b))
        for k in a:
            self.assertEqual((a[k].dtype, a[k].tobytes()), (b[k].dtype, b[k].tobytes()), k)

    def test_it_can_take_the_original_s_place(self):
        exp = experiment()
        with mock.patch.object(s5n, "bootstrap_replica", lambda e, b: p.part_replica(e, b, ["data"])):
            rep = s5n.bootstrap_replica(exp, 3)
        self.assertTrue(np.array_equal(rep["obs_counts"], numbers(exp, 3)["obs_counts"]))
        self.assertIs(rep["w_truth"], exp["w_truth"])

    def test_the_names(self):
        self.assertEqual(p.names(["background", "data"]), ["data", "background"])
        for bad in ("data", [], ["data", "data"], ["both"], ["data", "mc"]):
            with self.assertRaises(ValueError):
                p.part_replica(experiment(50), 1, bad)

    def test_a_changed_resampling_stops_it(self):
        exp = experiment(50)
        for change in ({"flux": np.ones(2)}, {"new": 1}, {"w_reco": exp["w_reco"]}):       # one array more, one key more, one array less
            with mock.patch.object(p, "_joint", lambda e, b: s5n.bootstrap_replica(e, b) | change), self.assertRaises(RuntimeError):
                p.part_replica(exp, 1, ["data"])
        with mock.patch.object(p, "_joint", lambda e, b: {k: v for k, v in s5n.bootstrap_replica(e, b).items() if k != "flux"}), self.assertRaises(RuntimeError):
            p.part_replica(exp, 1, ["data"])


if __name__ == "__main__":
    unittest.main()
