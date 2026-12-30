#!/usr/bin/env python3
"""The covariance program's own readers accept IBU's runs as they are: covariance/cov_2d.py, check_run and side_of. At home only: the job doesn't need them.

    python3 -I -B test_ibu2_cov.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/covariance")]
import cov_2d  # noqa: E402
import test_ibu2  # noqa: E402


class Readers(test_ibu2.Replicas):
    def reads(self, row, rec, side, want, xsec, b):
        cov_2d.check_run(row["run"], rec, row, want, b)
        self.assertTrue(np.array_equal(cov_2d.side_of(side, rec, "it"), xsec))
        self.assertTrue((cov_2d.bins(xsec) >= 0).all())

    def test_the_central_record(self):
        tar = self.go("1-1")[1] / "part-replicas-1-1.tar"
        rec, side, got = self.read(tar, "central")
        cov_2d.good(rec, "central")
        self.assertTrue(np.array_equal(cov_2d.side_of(side, rec, "central"), got["xsec"][0, 1]))
        self.assertEqual(got["response"].shape, (224, 224))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "Readers"])
