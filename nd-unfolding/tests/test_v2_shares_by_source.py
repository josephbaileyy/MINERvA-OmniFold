#!/usr/bin/env python3
"""Tests of v2_shares_by_source.py on version 2's committed files of 22 December 2026 (their shares have been open since then)."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
import v2_projection_check as check  # noqa: E402
import v2_shares_by_source as V  # noqa: E402
from v2_union_cells import v2_proj_binnings  # noqa: E402

D = ND.parent / "docs/orchestration/state/v2-5d-20261222"
FILES = [D / "projection/projection/projection.json", D / "fd/with-vf/data-product/fd_data_product_vf.json", D / "s1/readout/s1_assembly.json"]


class Shares(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = [json.loads(f.read_text()) for f in FILES]

    def test_every_binning_and_source_adds_up(self):
        res = V.shares(*self.files)
        self.assertEqual(set(res), set(V.VIEWS))
        for m in res.values():
            self.assertEqual(set(m["sources"]), set(V.GROUPS))
            for bin_ in zip(*(s["share_of_each_bin_pct"] for s in m["sources"].values()), strict=True):
                self.assertAlmostEqual(sum(bin_), 100, delta=1e-6)
        self.assertEqual((res["R16"]["bins"], res["M205"]["bins"], res["TOT"]["bins"]), (16, 205, 1))

    def test_the_low_recoil_row_is_named_by_its_edges(self):
        lr = v2_proj_binnings()["LR"]
        self.assertEqual(lr["edges"], {"eavail": [0.0, 0.4], "q3": [0.4, 0.6, 1.2]})
        self.assertEqual((check.LR_EAV, check.LR_Q3, check.LR_PZ), ((0.0, 0.4), ((0.4, 0.6), (0.6, 1.2)), 20.0))
        self.assertEqual(V.VIEWS["LR"], "E_avail below 0.4 GeV, q3 0.4 to 0.6 and 0.6 to 1.2 GeV (p∥ below 20 GeV)")

    def test_a_known_answer(self):
        m = V.one(["a", "empty", "b"], [5.0, None, 1.0], {"x": [3.0, None, 0.0], "y": [4.0, None, 1.0]})
        self.assertEqual((m["bins"], m["labels"], m["median_uncertainty_pct"]), (2, ["a", "b"], 300))
        self.assertEqual([round(s, 9) for s in m["sources"]["x"]["share_of_each_bin_pct"]], [36, 0])
        self.assertEqual((round(m["sources"]["y"]["largest_share_pct"], 9), m["sources"]["y"]["largest_share_in"]), (100, "b"))

    def test_refusals(self):
        for edit in (lambda p: p["views"]["P-pT"]["sigma_by_block"]["flux"].__setitem__(0, 1.0), lambda p: p["views"]["P-pT"]["sigma_by_block"].pop("flux"),
                     lambda p: p["views"]["P-pT"]["sigma_by_block"]["seed"].__setitem__(0, 1e-50), lambda p: p["views"].pop("LR"), lambda p: p.update(status="FINAL")):
            p = copy.deepcopy(self.files[0])
            edit(p)
            with self.assertRaises(SystemExit):
                V.shares(p, *self.files[1:])

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as d:
            args = [f"{f}={hashlib.sha256(f.read_bytes()).hexdigest()}" for f in FILES]
            run = lambda *a: subprocess.run([sys.executable, "-B", str(ND / "v2_shares_by_source.py"), *a], capture_output=True, text=True)  # noqa: E731
            r = run(f"{d}/out", *args)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads(Path(d, "out/shares.json").read_text())
            self.assertEqual((rec["status"], rec["inputs"]["projection"]), ("PRELIMINARY", args[0]))
            self.assertNotEqual(run(f"{d}/out", *args).returncode, 0)                     # never over an old folder
            r = run(f"{d}/two", args[0][:-1] + ("0" if args[0][-1] != "0" else "1"), *args[1:])
            self.assertIn("not the file with sha256", r.stderr)
            self.assertFalse(Path(d, "two").exists())


if __name__ == "__main__":
    unittest.main()
