"""v2_own_compare.py on small made-up files: which arrays must stay, and the ratios of section 5 by hand."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND)]
import v2_own_compare as oc  # noqa: E402

N = 16


class Compare(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def npz(self, name, **a):
        (self.t / name).parent.mkdir(parents=True, exist_ok=True)
        np.savez(self.t / name, **a)
        return str(self.t / name)

    def js(self, name, d):
        (self.t / name).parent.mkdir(parents=True, exist_ok=True)
        (self.t / name).write_text(json.dumps(d))
        return str(self.t / name)

    def said(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = oc.main([str(a) for a in argv])
        return rc, out.getvalue()

    def test_the_blocks_that_stay(self):
        C = np.arange(4.0).reshape(2, 2) + 1 / 3
        a, b, c = self.npz("a.npz", C_resp=C, C_resp_x=C, C_total=C), self.npz("b.npz", C_resp=C, C_resp_x=C, C_total=C * 2), self.npz("c.npz", C_resp=C, C_resp_x=C * (1 + 3e-16))
        p, q = self.js("p.json", {"C_PL5D": {"C_PL5D_rel": C.tolist()}}), self.js("q.json", {"C_PL5D": {"C_PL5D_rel": (C * (1 + 3e-16)).tolist()}})
        self.assertEqual(self.said("stay", "--cresp", a, b, "--periods", p, p)[0], 0)              # the total isn't C_resp's
        for argv, name in (((a, c, p, p), "C_resp_x"), ((a, b, p, q), "C_PL5D_rel"), ((a, self.npz("d.npz", C_resp=C), p, p), "C_resp_x")):
            rc, text = self.said("stay", "--cresp", *argv[:2], "--periods", *argv[2:])
            self.assertEqual((rc, f"FAIL, not the old ones: {name}\n" in text), (1, True), text)

    def world(self):
        rng = np.random.default_rng(4)
        q = np.linalg.qr(rng.normal(size=(N, N)))[0]
        w = 2.0 ** -np.arange(N)
        blocks = ["C_stat", "C_band_Flux", "C_band_MaRES", "C_band_GEANT_Pion"]
        old = {"C_e": q @ np.diag(w) @ q.T, "f": np.ones(N), **{b: np.diag(np.arange(1.0, N + 1)) * 1e-3 for b in blocks}}
        order = [4, *range(1, 4), 0, *range(5, N)]                  # the first and the fifth eigenvector change places
        new = {**old, "C_e": q[:, order] @ np.diag(w * 1.21) @ q[:, order].T, "C_band_Flux": 4 * old["C_band_Flux"], "C_band_MaRES": np.diag([0.0, *[1.0] * (N - 1)])}
        old["C_band_MaRES"] = np.diag([0.0, *[1.0] * (N - 1)])
        meta = np.array(json.dumps({"blocks": blocks, "cells": [f"R{i:02d}" for i in range(N)]}))
        a = [self.npz(f"{k}/assembly.npz", meta=meta, **v) for k, v in (("old", old), ("new", new))]
        R0 = np.eye(N) + 0.1
        R1 = 9 * R0
        R1[3, 7] = R1[7, 3] = 9 * 1.1 * 0.5
        b = [self.npz(f"{k}/block.npz", C_e=v["C_e"], **{oc.V.REPORTED_F: r}) for k, v, r in (("old", old, R0), ("new", new, R1))]
        views = lambda s: {"views": {"P-pT": {"cells": [0, 1, 2], "f_B": [1, 2, 3], "sigma": s}, "P-W": {"cells": [0], "f_B": [1], "sigma": [2.0]}}}
        for k, s in (("old", [1.0, 2.0, 4.0]), ("new", [2.0, 2.0, 2.0])):
            self.js(f"{k}/p/projection.json", views(s))
            self.npz(f"{k}/p/projection.npz", **{"P-pT/V": np.diag(np.square(s))})
        self.npz("new/p/muon_blocks.npz", **{"assumed/P-pT/V": np.diag([1.0, 4.0, 16.0])})
        return a, b, [self.t / "old/p", self.t / "new/p"]

    def test_the_ratios(self):
        a, b, p = self.world()
        rc, text = self.said("compare", "--assembly", *a, "--block", *b, "--projection", *p, "--out", self.t / "out")
        d = json.loads((self.t / "out/comparison.json").read_text())
        self.assertEqual((rc, sorted(x.name for x in (self.t / "out").iterdir())), (0, ["comparison.json", "comparison.md"]))
        c = d["sixteen_cells"]
        np.testing.assert_allclose(c["C_rep"], 3)
        self.assertEqual(sorted(c["blocks"]), ["C_band_Flux", "C_band_MaRES"])
        np.testing.assert_allclose(c["blocks"]["C_band_Flux"]["new_over_old"], 2)
        np.testing.assert_allclose(c["blocks"]["C_band_Flux"]["share_of_the_new_variance"], 4e-3 * np.arange(1, 17) / 9.9)
        self.assertEqual(c["blocks"]["C_band_MaRES"]["new_over_old"][:2], [None, 1.0])
        r = d["correlation_of_C_rep"]
        self.assertEqual(r["between"], ["R03", "R07"])
        np.testing.assert_allclose([r["old"], r["new"], r["largest_change"]], [0.1 / 1.1, 0.5, 0.5 - 0.1 / 1.1])
        m = d["eigenmodes_of_C_e"]
        np.testing.assert_allclose([x["eigenvalue_new_over_old"] for x in m], 1.21)
        self.assertEqual([(x["rank"], x["band"], x["old_band_with_most_of_it"]) for x in m if x["band"] != x["old_band_with_most_of_it"]], [(1, 1, 2), (5, 2, 1)])
        x = d["binnings"]["P-pT"]
        self.assertEqual((x["each_bin"], x["smallest"], x["median"], x["largest"]), ([2, 1, 0.5], 0.5, 1, 2))
        self.assertEqual(x["events_without_q3_or_W"]["each_bin"], [2, 1, 0.5])
        self.assertEqual(x["weights_alone"]["largest"], 1)
        self.assertNotIn("weights_alone", d["binnings"]["P-W"])
        self.assertNotIn("3.0000", text)                             # the screen gets no value
        self.assertIn("| R00 | 3.0000 |", (self.t / "out/comparison.md").read_text())

    def test_files_that_dont_belong_together(self):
        a, b, p = self.world()
        with self.assertRaises(SystemExit):
            oc.main(["compare", "--assembly", *a, "--block", *b[::-1], "--projection", *map(str, p), "--out", str(self.t / "x")])
        d = json.loads((p[1] / "projection.json").read_text())
        d["views"]["P-W"]["f_B"] = [1.0000001]
        (p[1] / "projection.json").write_text(json.dumps(d))
        with self.assertRaises(SystemExit):
            oc.main(["compare", "--assembly", *a, "--block", *b, "--projection", *map(str, p), "--out", str(self.t / "x")])


if __name__ == "__main__":
    unittest.main()
