"""The real network module in the real loop, with real LightGBM, on the made-up events of test_lp_arms.py. Skipped where torch or
the module is missing.

Run: python3 -B nd-unfolding/loop_tests/test_lp_net.py
"""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
if importlib.util.find_spec("ROOT") is None:
    sys.modules["ROOT"] = types.SimpleNamespace(gROOT=types.SimpleNamespace(SetBatch=lambda flag: None))
import test_lp_arms as TA  # noqa: E402
import lp_design as D  # noqa: E402
import lp_probe as L  # noqa: E402

HAVE = all(importlib.util.find_spec(m) for m in ("torch", "lightgbm", "net_estimator"))


@unittest.skipUnless(HAVE, "torch or net_estimator.py is missing")
class RealNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d, bkg = TA.made_up()
        r = TA.tilt(d)
        cls.exp, _, half = TA.experiment(d, bkg, r)
        cls.r_a = r[~half]

    def last_fit(self, kind, **common):
        """The tracer of one run with true weights and this kind's network in the last fit."""
        k = D.KINDS[kind]
        with mock.patch.object(D, "NET_THREADS", 2), mock.patch.dict(D.NET_COMMON, common):
            _, _, tr = TA.unfold(self.exp, self.r_a, iters=1, true_weights=True, last=k["last"], net=L.net_maker(k))
        return tr

    def test_each_network_as_declared(self):
        for kind, layers in (("net1s1", [64, 128, 64]), ("net2s2", [128] * 4), ("netRs3", [128] * 4)):
            (m,) = self.last_fit(kind).record()["models"]
            s = m["settings"]
            self.assertEqual((list(s["layer_sizes"]), s["epochs"], s["batch_size"], s["activation"], s["validation_fraction"], s["seed"]),
                             (layers, 20, 10000, "gelu", 0.2, int(kind[-1])))
            sizes = [5, *layers, 1]
            self.assertEqual(m["n_parameters"], sum((a + 1) * b for a, b in zip(sizes, sizes[1:])))
            self.assertEqual((len(m["train_loss"]), len(m["validation_loss"])), (m["n_epochs"],) * 2)
            self.assertLessEqual(m["n_epochs"], 20)

    def test_each_learns_the_tilt(self):
        """With small batches the made-up events are enough: the weights come closer to the true ones than no change at all."""
        for kind in ("net1s1", "net2s1", "netRs1"):
            tr = self.last_fit(kind, batch_size=256)
            left, nothing = (np.sqrt(np.average((x / tr.r - 1) ** 2, weights=tr.w_truth)) for x in (tr.w_push, np.ones(len(tr.r))))
            self.assertLess(left, 0.5 * nothing, kind)


if __name__ == "__main__":
    unittest.main()
