#!/usr/bin/env python3
"""Tests of measure_weights.py on a small invented simulation. The released weights are not opened."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_weights as M  # noqa: E402

with np.load(M.REPO / M.RECORDS["constants"][0]) as _k:
    EDGES, FLUX = [_k[f"edges_{i}"] for i in range(5)], _k["flux"]
SHAPE = tuple(len(e) - 1 for e in EDGES)
AT = 1.4                                                                      # an edge in W that single precision moves


class World(unittest.TestCase):
    """20,000 events in 60 fine cells, four without q3 or W. The denominator has one event on the other side of W = 1.4 than the table."""

    def setUp(self):
        r = np.random.default_rng(5)
        n = 20000
        mid = [(e[:-1] + e[1:]) / 2 for e in EDGES]
        ix = np.column_stack([r.integers(1, 3, n), r.integers(2, 5, n), np.full(n, 2), r.integers(3, 5, n), r.integers(0, 5, n)])
        self.t = {a: mid[i][ix[:, i]].astype(np.float32) for i, a in enumerate(M.AXES)}
        self.t["w_prior"] = r.uniform(0.1, 0.3, n)
        ix[7] = (1, 3, 2, 3, 2)                                               # the event at the edge: the table has it above
        for i, a in enumerate(M.AXES):
            self.t[a][7] = mid[i][ix[7, i]]
        self.t["truth_W"][7] = np.float32(AT)
        fine = np.ravel_multi_index(ix.T, SHAPE)
        self.high, self.low = int(fine[7]), int(np.ravel_multi_index((1, 3, 2, 3, 1), SHAPE))
        self.assertTrue({self.high, self.low} <= set(np.delete(fine, 7).tolist()))
        self.t["truth_q3"][[1, 2, 3]] = self.t["truth_W"][[3, 4]] = M.UNDEFINED
        fine[[1, 2, 3, 4]] = -1
        self.t["fine_index"] = fine.astype(np.int32)
        self.exact = self.t["w_prior"] * r.uniform(0.8, 1.2, n)
        self.w = self.exact.astype(np.float32)
        self.cells = np.full(int(np.prod(SHAPE)), -1)
        used = np.unique(fine[fine >= 0])
        self.cells[used] = np.arange(len(used)) % 16
        self.make()

    def make(self):
        fine, inside, size = self.t["fine_index"], self.t["fine_index"] >= 0, len(self.cells)
        prior = np.bincount(fine[inside], self.t["w_prior"][inside], size)
        denominator = prior.copy()
        denominator[self.high] -= self.t["w_prior"][7]
        denominator[self.low] += self.t["w_prior"][7]
        self.c = np.divide(prior, denominator, out=np.ones(size), where=prior > 0)
        n = {"n_nucleons": 3e30, "data_pot": 1e21, "flux_cv_sha256": hashlib.sha256(FLUX.tobytes()).hexdigest()}
        x = np.bincount(fine[inside], self.exact[inside], size) / self.c * 1e4 / (FLUX[0] * 3e30 * 1e21)
        self.reported = np.array([x[self.cells == k].sum() for k in range(16)])
        union = M.common.union_edges(EDGES)
        shape = tuple(len(e) - 1 for e in union)
        U, to = np.zeros(shape), M.common.union_to_fine_pt(union, EDGES)
        first = [int(np.flatnonzero(to == p)[0]) for p in range(SHAPE[0])]
        U[first] = x.reshape(SHAPE)
        self.h = {"union_xsec": U / M.common.volume(union), "meta": json.dumps({"normalization": n, "fine_edges_sha256": M.common.edges_sha256(EDGES)}),
                  **{f"union_edges_{i}": e for i, e in enumerate(union)}}

    def measure(self, **other):
        a = {"weight": self.w, "table": self.t, "histogram": self.h, "edges": EDGES, "flux": FLUX, "cells": self.cells, "reported": self.reported} | other
        return M.measure(**a)

    def test_the_planted_numbers(self):
        got = self.measure()
        self.assertEqual(got["events"], {"in_the_file": 20000, "without_a_true_q3": 3, "without_a_true_W": 2, "without_either_or_both": 4})
        c = got["completeness"]
        self.assertEqual((c["fine_cells_that_differ_from_1"], c["pairs"], c["fine_cells_with_events"]), (2, 1, len(np.unique(self.t["fine_index"])) - 1))
        self.assertAlmostEqual(c["largest_difference"], np.abs(self.c - 1).max(), delta=2e-7)
        self.assertLess(c["largest_difference_of_the_others"], 2e-7)
        p = c["each_pair"][0]
        self.assertEqual((p["variable"], p["edge"], p["prior_weight_of_the_event"]), ("W", AT, self.t["w_prior"][7]))
        self.assertEqual(sorted(np.ravel_multi_index(x, SHAPE) for x in p["cells"]), [self.low, self.high])
        s = got["sixteen_cells"]
        self.assertEqual(s["weights_type"], "float32")
        self.assertLess(s["relative_difference_from_the_reported"]["largest"], 1e-8)
        self.assertGreater(s["relative_difference_from_the_reported"]["largest"], 1e-12)                 # single precision; 0 would mean that c came from the answer
        self.assertLess(s["largest_relative_difference_in_a_fine_cell"], 2e-7)
        one = s["relative_difference_with_completeness_1"]
        self.assertGreater(one["largest"], 1e-5)
        self.assertIn(int(one["cell"][1:]), {self.cells[self.low], self.cells[self.high]})
        self.assertAlmostEqual(got["flux"]["cm-2_per_POT"] / 6.2433433768512e-8, 1, places=12)
        self.assertEqual(round(got["flux"]["below_ref_7_percent"], 2), 1.21)

    def test_the_second_completeness_does_not_come_from_the_weights(self):
        """A reported cell that is wrong by 1e-4 in a cell without an edge event stops the program; it isn't absorbed into c."""
        f = next(f for f in np.flatnonzero(self.cells >= 0) if f not in (self.low, self.high))
        self.exact = np.where(self.t["fine_index"] == f, self.exact * 1.0001, self.exact)
        self.make()
        self.assertRaisesRegex(SystemExit, "neighbors with the opposite difference", self.measure)

    def test_an_event_that_does_not_explain_the_pair(self):
        self.t["truth_W"][7] = np.float32(1.5)
        self.assertRaisesRegex(SystemExit, "0 events at the edge", self.measure)
        self.t["truth_W"][7] = np.float32(AT)
        other = np.flatnonzero(self.t["fine_index"] == self.high)[:2]
        self.t["truth_W"][other] = np.float32(AT)
        self.assertRaisesRegex(SystemExit, "[23] events at the edge", self.measure)
        self.t["truth_W"][other], self.t["truth_W"][7] = np.float32(1.5), np.float32(1.5)
        light = next(i for i in other if i != 7 and abs(self.t["w_prior"][i] / self.t["w_prior"][7] - 1) > 0.01)
        self.t["truth_W"][light] = np.float32(AT)
        self.assertRaisesRegex(SystemExit, "1 events at the edge, or another weight", self.measure)

    def test_a_pair_is_two_neighbors_with_opposite_differences(self):
        size, at = len(self.cells), lambda *a: int(np.ravel_multi_index(a, SHAPE))
        a, b, far = at(1, 3, 2, 3, 2), at(1, 3, 2, 3, 1), at(1, 3, 2, 3, 4)
        table = {"fine_index": np.array([a]), "truth_W": np.array([AT], np.float32), "w_prior": np.array([0.5])}
        prior = np.full(size, 1000.0)
        def run(**moved):  # noqa: E306
            c = np.ones(size)
            for f, d in moved.values():
                c[f] = 1000 / (1000 - d)
            return M.pairs(c, prior, table, np.array([a]), EDGES)
        found, second = run(x=(a, 0.5), y=(b, -0.5))
        self.assertEqual((len(found), np.flatnonzero(second != 1).tolist()), (1, sorted((a, b))))
        for moved, n in (({"x": (a, 0.5), "y": (far, -0.5)}, 0), ({"x": (a, 0.5), "y": (b, -0.4)}, 0), ({"x": (a, 0.5), "y": (b, 0.5)}, 0),
                         ({"x": (a, 0.5), "y": (at(1, 3, 2, 3, 3), -0.5), "z": (at(2, 3, 2, 3, 2), -0.5)}, 2), ({"x": (a, 0.5)}, 0)):
            with self.subTest(n=n):
                self.assertRaisesRegex(SystemExit, f"has {n} neighbors", run, **moved)

    def test_what_it_refuses(self):
        meta = json.loads(self.h["meta"])
        other = lambda **m: self.h | {"meta": json.dumps(meta | m)}  # noqa: E731
        q3 = self.t["truth_q3"].copy()
        q3[9] = M.UNDEFINED
        flux = FLUX.copy()
        flux[3] *= 1.01
        lost = self.h["union_xsec"].copy()
        lost[tuple(np.argwhere(lost > 0)[0])] = 0
        more = self.h["union_xsec"].copy()
        more[-1, -1, -1, -1, -1] = more.max()                                 # no event is there, and none of the sixteen cells
        for want, change in (("different lengths", {"weight": self.w[1:]}), ("outside the fine grid has", {"table": self.t | {"truth_q3": q3}}), ("the edges or the flux", {"histogram": other(fine_edges_sha256="0")}),
                             ("the edges or the flux", {"flux": flux}), ("doesn't give the reported cells", {"reported": self.reported * (1 + 1e-10)}),
                             ("doesn't give the reported cells", {"histogram": self.h | {"union_xsec": lost}}), ("the cells with events", {"histogram": self.h | {"union_xsec": more}})):
            with self.subTest(want):
                self.assertRaisesRegex(SystemExit, want, self.measure, **change)
        named = other(normalization=meta["normalization"] | {"flux_cv_sha256": hashlib.sha256(flux.tobytes()).hexdigest()})
        self.assertRaisesRegex(SystemExit, "the flux is not one value", self.measure, flux=flux, histogram=named)

    def test_the_runs_own_record(self):
        raw = (M.REPO / M.RECORDS["run"][0]).read_bytes()
        identity = "c406114e1d12ba753b7150a579edbf7d25d2a48fc6166dc97200649be7727310"        # as in the weights' file
        got = M.the_run(raw, identity)
        self.assertIs(got["bit_for_bit"], True)
        self.assertTrue(got["product_sha256"].startswith("91a5ae1c") and got["earlier_product_sha256"].startswith("5beac1b5"))
        self.assertRaisesRegex(SystemExit, "not the pinned one", M.the_run, raw.replace(b'"captured_equals_remade": true', b'"captured_equals_remade": null'), identity)
        self.assertRaisesRegex(SystemExit, "another run", M.the_run, raw, "0" * 64)

    def test_the_command_reads_only_pinned_files_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
            d, pins, meta = Path(td), {}, json.loads(self.h["meta"])
            for name, a in (("table", self.t), ("weights", None), ("histogram", None)):
                p = d / f"{name}.npz"
                link = {"table_sha256": M.digest(d / "table.npz"), "product_identity_sha256": "x"} if a is None else {}
                np.savez(p, **(a or ({"w": self.w, "meta": json.dumps(link)} if name == "weights" else self.h | {"meta": json.dumps(meta | link)})))
                pins[name] = (p.name, M.digest(p))
            np.savez(d / "reported.npz", x=self.reported)
            np.savez(d / "other.npz", w=self.w, meta=json.dumps({"table_sha256": "0", "product_identity_sha256": "x"}))
            records = M.RECORDS | {"reported": (str(d / "reported.npz"), M.digest(d / "reported.npz"))}
            args = ["--weights-dir", td, "--out", str(d / "out.json")]
            with mock.patch.object(M, "WEIGHTS", pins), mock.patch.object(M, "RECORDS", records), mock.patch.object(M.s1_assemble, "fine_map", lambda p: self.cells), mock.patch.object(M, "the_run", lambda raw, identity: {}):
                self.assertEqual(M.main(args), 0)
                got = json.loads((d / "out.json").read_text())
                self.assertEqual((got["status"], got["definition"], got["completeness"]["pairs"]), ("PRELIMINARY", "139.57 MeV", 1))
                self.assertRaises(FileExistsError, M.main, args)
                with mock.patch.dict(pins, weights=("other.npz", M.digest(d / "other.npz"))):
                    self.assertRaisesRegex(SystemExit, "another table", M.main, args)
                with mock.patch.dict(pins, table=("table.npz", "0" * 64)):
                    self.assertRaisesRegex(SystemExit, "another sha256", M.main, args)


if __name__ == "__main__":
    unittest.main()
