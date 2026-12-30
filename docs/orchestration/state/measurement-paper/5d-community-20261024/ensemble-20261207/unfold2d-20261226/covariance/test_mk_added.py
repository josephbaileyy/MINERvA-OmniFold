#!/usr/bin/env python3
"""Tests of mk_added.py on the made-up version 2 of nd-unfolding/tests/test_v2_own_weights.py.
    python3 -B test_mk_added.py"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "vectors205")]
import test_vectors_205 as tv  # noqa: E402
import mk_added as k  # noqa: E402

tc, tp, uc, va = tv.tc, tv.tp, tv.uc, tv.va
DEFINITION = tp.ta.DEFINITION.read_bytes()


class Added(tc.Case):
    @classmethod
    def setUpClass(cls):
        w = tv.tw.Projection
        w.setUpClass()
        cls.m, p, view = w.m, w.p, w.r["views"]["M205"]
        old, s = tp.Measure.hand_blocks(cls, "M205")["inflation"], p["M205/f"] / p["M205/g"]
        # the made-up central value holds much outside the sixteen regions; here it is made small enough for the rule, and everything that depends on it anew
        u, cell = w.m.e.u[va.CENTRAL], uc.cells16("c", DEFINITION, tp.ta.FINE_MAP).cell_of_union.reshape(tp.SHAPE)
        hand = lambda u: tp.by_hand(u, "M205")[cls.keep]  # noqa: E731
        cls.u = np.where(cell < 0, u * .004 / np.max(hand(np.where(cell < 0, u, 0)) / hand(np.where(cell < 0, 0, u))), u)
        cls.g = hand(cls.u)
        cls.f = cls.g * s
        W = np.array([hand(np.where(cell == R, cls.u, 0)) / w.m.f16[R] for R in range(16)]).T
        cls.block = W @ w.m.dC @ W.T
        base = p["M205/V"] - old * np.outer(s, s)
        cls.p = {**p, "M205/g": cls.g, "M205/f": cls.f, "M205/V": base + cls.block * np.outer(s, s)}
        cls.wo = {**cls.p, "C16_total": p["C16_total"] - w.m.dC, "M205/V": base}
        cls.view = {**view, "f_B": cls.f.tolist()}
        cls.enterClassContext(mock.patch.object(k, "CELLS", cls.p["M205/cells"]))

    def go(self, w=None, view=None, wo=None, u=None, definition=DEFINITION):
        return k.added({**self.p, **(w or {})}, {**self.view, **(view or {})}, {**self.wo, **(wo or {})}, self.u if u is None else u, definition)

    def stops(self, words, **kw):
        with self.assertRaises(SystemExit) as e:
            self.go(**kw)
        self.assertRegex(str(e.exception), words)

    def test_by_hand(self):
        E, said = self.go()
        want = self.block / np.outer(self.g, self.g)
        self.assertLess(np.abs(E - want).max(), 1e-10 * np.abs(want).max())
        self.assertTrue(np.array_equal(E, E.T))
        self.assertGreater(np.diag(E).max(), 0)
        self.assertLessEqual(said["eigenvalues_above_1e-10_of_the_largest"], 16)
        self.assertEqual((said["error_sources_in_both"], said["bins"]), (48, self.g.size))

    def test_the_share_outside(self):
        """More than 1% of one bin's cross section in union cells that belong to no region: this bin gets no C_B, and is named."""
        cell = uc.cells16("c", DEFINITION, tp.ta.FINE_MAP).cell_of_union
        muon = uc.grid("M205", uc.v2_proj_binnings()["M205"]["edges"], "integral", self.p["M205/cells"].tolist()).cell_of_union
        at = np.flatnonzero((muon == 7) & (cell < 0))[0]
        vol, there = uc.union_volume(), muon == 7
        have, whole = (self.u.ravel() * vol)[there & (cell < 0)].sum(), (self.u.ravel() * vol)[there].sum()
        for share, words in ((.0101, rf"no C_B .* \[{self.p['M205/cells'][7]}\]"), (.0099, "does not sum")):  # below the limit only the sum no longer fits
            u = self.u.copy().ravel()
            u[at] += ((share * whole - have) / (1 - share)) / vol[at]
            self.stops(words, u=u.reshape(self.u.shape))

    def test_a_bin_without_a_value(self):
        for name in ("f", "g"):
            v = self.p[f"M205/{name}"].copy()
            v[3] = 0
            self.stops(rf"no C_B .* \[{self.p['M205/cells'][3]}\]", w={f"M205/{name}": v}, wo={f"M205/{name}": v}, view={"f_B": v.tolist()} if name == "f" else {})

    def test_refusals(self):
        bump = lambda a: a * (1 + 1e-6)  # noqa: E731
        for name in ("f16", "M205/f", "M205/g"):
            self.stops("not of one central value", wo={name: bump(self.p[name])})
        self.stops("not of one central value", w={"M205/cells": self.p["M205/cells"] + 1})
        self.stops("not of one central value", w={"M205/cells": self.p["M205/cells"] + 1}, wo={"M205/cells": self.p["M205/cells"] + 1})
        self.stops("not of one central value", view={"f_B": bump(self.f).tolist()})
        self.stops("not on the union grid", u=-self.u)
        self.stops("not on the union grid", u=self.u[1:])
        self.stops("does not sum", u=self.u * 1.001)
        self.stops("not the difference", wo={"M205/V": self.wo["M205/V"] * 1.0001})
        lop = self.wo["C16_total"].copy()
        lop[0, 1] *= 1.01
        self.stops("not symmetric", wo={"C16_total": lop})
        self.stops("zero", wo={"C16_total": self.p["C16_total"]})
        self.stops("negative eigenvalue", wo={"C16_total": self.p["C16_total"] + self.m.dC})
        have = self.view["sigma_of_each_block"]
        self.stops("differ by .*C_new", view={"sigma_of_each_block": {**have, "C_new": 0}})
        self.stops("differ by .*C_stat", view={"sigma_of_each_block": {a: b for a, b in have.items() if a != "C_stat"}})
        self.stops("differ by", view={"sigma_of_each_block": {a: b for a, b in have.items() if a != "inflation"}})

    def test_the_sources_are_those_of_the_2d_program(self):
        out, r = k.c.build(self.inputs(), self.d)
        blocks = {n.removeprefix("block/") for n in out if n.startswith("block/")}
        self.assertEqual(k.sources() - blocks, {"C_model", "C_resp", "C_PL5D"})            # these three stand in groups of their own
        self.assertEqual(blocks - k.sources(), set())
        self.assertTrue({"part/choice of generator", "part/run periods"} <= set(out))
        self.assertTrue(r["checks"]["the detector response changes nothing"])

    def test_the_command_and_cov_2d_takes_it(self):
        files = {"with": tc.npz(**self.p), "with_json": json.dumps({"views": {"M205": self.view}}).encode(), "without": tc.npz(**self.wo), "central": tc.npz(union_xsec=self.u),
                 "definition": DEFINITION}
        pins = {a: tc.sha(b) for a, b in files.items()}
        for a, b in files.items():
            (self.d / a).write_bytes(b)
        out = self.d / "added.npz"
        argv = [x for a in files for x in ("--" + a.replace("_", "-"), str(self.d / a))] + ["--out", str(out)]
        said = io.StringIO()
        with mock.patch.object(k, "PINS", pins), contextlib.redirect_stdout(said):
            self.assertEqual(k.main(argv), 0)
        doc = json.loads(Path(f"{out}.json").read_text())
        self.assertEqual((doc["matrix_file_sha256"], doc["inputs_sha256"], doc["rule_sha256"]), (tc.sha(out.read_bytes()), pins, k.RULE))
        self.assertIn(tc.sha(out.read_bytes()), said.getvalue())
        E, n = self.go()[0], self.g.size
        name, grow = k.c.scaler({"rule": self.pin(b"rule"), "kind": "added", "matrix": {"path": "added.npz", "sha256": doc["matrix_file_sha256"]}}, self.d, n)
        C = np.diag(np.linspace(1, 2, n)) * 1e-4
        self.assertEqual(name, "C_e + D")
        self.assertTrue(np.array_equal(grow(C), C + E))
        with mock.patch.object(k, "PINS", pins), self.assertRaisesRegex(SystemExit, "exists"):
            k.main(argv)
        argv[-1] = str(self.d / "other.npz")
        with self.assertRaisesRegex(SystemExit, "sha256"):                                  # the real pins: made-up files are refused
            k.main(argv)
        self.assertFalse((self.d / "other.npz").exists())


if __name__ == "__main__":
    unittest.main()
