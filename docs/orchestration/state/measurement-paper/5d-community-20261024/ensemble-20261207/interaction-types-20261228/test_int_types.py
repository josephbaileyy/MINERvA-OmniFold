#!/usr/bin/env python3
"""Tests of int_types.py on made-up events: python3 -B test_int_types.py"""
import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import int_types as T

HERE = Path(__file__).resolve().parent


class Types(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        g, n = np.random.default_rng(7), 6000
        self.regions = {k: v for k, v in np.load(HERE / "regions.npz").items()}
        self.regions["factor_by_pt"] = self.regions["factor_by_pt"] * np.linspace(1, 2, 14)       # the real ones are all alike
        self.regions["pt_edges"][3] = np.float32(self.regions["pt_edges"][3])                     # so that an event can lie exactly on it
        size = self.regions["region"].size
        cell = g.integers(0, size, n)
        cell[:16] = [np.flatnonzero(self.regions["region"] == r)[0] for r in range(16)]          # every region has an event
        cell[20:60] = -1
        cell[60:90] = np.flatnonzero(self.regions["region"] == -1)[:30]
        pt = g.uniform(self.regions["pt_edges"][0], self.regions["pt_edges"][-1], n).astype(np.float32)
        pt[100] = self.regions["pt_edges"][3]; pt[101] = self.regions["pt_edges"][-1]            # on an inner edge, and on the last one
        self.t = {"entry": np.arange(n, dtype=np.uint32), "truth_pt": pt, "truth_pz": g.uniform(1.5, 60, n).astype(np.float32), "truth_q3": g.uniform(0, 9, n).astype(np.float32),
                  "truth_W": g.uniform(0, 9, n).astype(np.float32), "w_prior": g.uniform(.1, 2, n), "fine_index": cell.astype(np.int32)}
        self.t["truth_q3"][5] = -9999
        self.kind = g.choice([1, 2, 3, 4, 8], n).astype(np.int32)
        self.kind[20:25] = 6
        cuts = np.sort(g.choice(np.arange(1, n), 11, replace=False))
        self.blocks = []
        for i, (a, b) in enumerate(zip([0, *cuts], [*cuts, n])):
            q3 = self.t["truth_q3"][a:b].astype(float); q3[q3 == -9999] = np.nan
            self.blocks.append({"mcgen_row0": np.int64(a), "n_rows": np.int64(b - a), "g2_MC": self.t["truth_pt"][a:b].astype(float) + 1e-12, "g2_MC_pz": self.t["truth_pz"][a:b].astype(float),
                                "g2_MC_q3": q3, "g2_MC_W": self.t["truth_W"][a:b].astype(float), "w_truth_raw": self.t["w_prior"][a:b] * 4, "pot_scale": np.float64(.25), "mc_intType": self.kind[a:b]})

    def run_it(self, order=None):
        """The program on files as they stand now; its table, or why it stopped."""
        for x in self.d.iterdir():
            x.unlink()
        sums = ""
        for i in order or range(11, -1, -1):                       # not in the order of the rows
            np.savez(self.d / f"s1_{i}.npz", **self.blocks[i])
            sums += f"{hashlib.sha256((self.d / f's1_{i}.npz').read_bytes()).hexdigest()}  s1_{i}.npz\n"
        (self.d / "sums.txt").write_text(sums)
        np.savez(self.d / "table.npz", **self.t)
        np.savez(self.d / "r.npz", **self.regions)
        self.sha = hashlib.sha256((self.d / "table.npz").read_bytes()).hexdigest()
        return self.again()

    def again(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try:
                T.main([str(self.d), str(self.d / "sums.txt"), str(self.d / "table.npz"), self.sha, str(self.d / "r.npz"), str(self.d / "out.json")])
            except SystemExit as e:
                self.assertEqual(e.code, 2)
                self.assertFalse((self.d / "out.json").exists())
                return said.getvalue()
        return json.loads((self.d / "out.json").read_text())

    def test_the_table(self):
        """Every number against a plain loop over the events."""
        r = self.run_it()
        self.assertEqual((r["events"], r["codes"]), (6000, [1, 2, 3, 4, 6, 8]))
        self.assertEqual(r["rows_that_differ"], {"g2_MC_q3": 0, "g2_MC_W": 0, "w_truth": 0})
        s, s2, n = np.zeros((18, 6)), np.zeros((18, 6)), np.zeros((18, 6), int)
        e, f = self.regions["pt_edges"], self.regions["factor_by_pt"]
        for i in range(6000):
            c = self.t["fine_index"][i]
            row = 17 if c < 0 else self.regions["region"][c]
            p = float(self.t["truth_pt"][i])
            bin_ = next((j for j in range(f.size) if e[j] <= p < e[j + 1]), f.size - 1)
            j = r["codes"].index(self.kind[i])
            v = self.t["w_prior"][i] * f[bin_]
            s[row if row >= 0 else 16, j] += v; s2[row if row >= 0 else 16, j] += v * v; n[row if row >= 0 else 16, j] += 1
        np.testing.assert_allclose(r["cross_section"], s, rtol=1e-12)
        np.testing.assert_allclose(r["squares"], s2, rtol=1e-12)
        np.testing.assert_array_equal(r["number"], n)
        np.testing.assert_allclose(np.sum(r["share"], axis=1), 1, rtol=1e-12)
        np.testing.assert_allclose(r["share"], s / s.sum(axis=1)[:, None], rtol=1e-12)
        self.assertTrue(n[16].sum() >= 30 and n[17].sum() == 40)

    def test_what_may_differ_is_counted(self):
        self.t["truth_q3"][7] += 1; self.t["truth_W"][8:10] += 1; self.t["w_prior"][3000] *= 1.5
        self.assertEqual(self.run_it()["rows_that_differ"], {"g2_MC_q3": 1, "g2_MC_W": 2, "w_truth": 1})

    def test_it_stops(self):
        def one(key, i=3, row=2):
            def f():
                self.blocks[i][key] = self.blocks[i][key].copy(); self.blocks[i][key][row] = np.nextafter(np.float32(self.blocks[i][key][row]), np.float32(99))
            return f
        def swapped():
            for k in ("g2_MC", "g2_MC_pz"):
                x = self.blocks[2][k].copy(); x[[0, 1]] = x[[1, 0]]; self.blocks[2][k] = x
        def type_zero():
            self.blocks[4]["mc_intType"] = np.zeros_like(self.blocks[4]["mc_intType"])
        def fewer():
            for k, v in self.blocks[11].items():
                if v.ndim:
                    self.blocks[11][k] = v[:-1]
            self.blocks[11]["n_rows"] -= 1
        def empty_region():
            self.t["fine_index"][self.regions["region"][self.t["fine_index"]] == 3] = -1
        for why, do in (("g2_MC isn't truth_pt", one("g2_MC")), ("g2_MC_pz isn't truth_pz", one("g2_MC_pz")), ("isn't truth_pt", swapped), ("an interaction type of 0", type_zero),
                        ("the files hold 5999", fewer), ("starts at row", lambda: self.blocks[5].update(mcgen_row0=self.blocks[5]["mcgen_row0"] + 1)),
                        ("the order of version 2", lambda: self.t.update(entry=self.t["entry"][::-1])), ("outside the grid", lambda: self.t["fine_index"].__setitem__(9, 65856)),
                        ("a region without", empty_region)):
            self.setUp()
            do()
            self.assertRegex(str(self.run_it()), "^STOP .*" + why)
        self.setUp()
        self.assertRegex(str(self.run_it(order=range(11))), "^STOP 11 files")
        for f in ("s1_4.npz", "table.npz"):
            self.setUp(); self.run_it(); (self.d / "out.json").unlink()
            b = bytearray((self.d / f).read_bytes()); b[len(b) // 2] ^= 1; (self.d / f).write_bytes(b)
            self.assertRegex(str(self.again()), "is not at its sha256")

    def test_the_regions(self):
        r = self.regions
        self.assertEqual((r["region"].size, r["pt_edges"].size, r["factor_by_pt"].size), (65856, 15, 14))
        self.assertEqual(sorted(set(r["region"].tolist())), list(range(-1, 16)))


if __name__ == "__main__":
    unittest.main(warnings="ignore")
