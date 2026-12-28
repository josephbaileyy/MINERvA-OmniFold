#!/usr/bin/env python3
"""The listing with OmniFold's 167 new products, on made-up lists and archives (amendment 1). python3 -I -B test_make_listing_139.py"""
import hashlib
import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

spec = importlib.util.spec_from_file_location("make_listing_139", Path(__file__).resolve().parent / "make_listing_139.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)
OLD = json.loads(L.OUT.read_text())["files"]["e_universes"]
RUNS = [Path(f["path"]).stem for f in OLD if not Path(f["path"]).name.startswith(("S1_GEANT_", "S1_MinosEfficiency_"))]


def product(run, wt):
    b = io.BytesIO()
    np.savez(b, xsec_flat=np.array([len(run)]), meta=np.array(json.dumps({"universe": ":".join(run[3:].rsplit("_", 1)), "bank_weight_sha256": {"wt": wt}})))
    return b.getvalue()


class Own(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        wt = {r: hashlib.sha256(r.encode()).hexdigest() for r in RUNS}
        self.files = {r: product(r, wt[r]) for r in RUNS}
        self.rows = [[r, "own-weights", wt[r], hashlib.sha256(self.files[r]).hexdigest()] for r in RUNS]
        # the trial's control run with the old weights: a product of the same name in another folder of the archive
        self.old = product("S1_Flux_0", "0" * 64)
        self.rows.append(["old_S1_Flux_0", "old-weights", "-", hashlib.sha256(self.old).hexdigest()])
        self.rows.append(["S1_GEANT_Pion_0", "detector", "-", "1" * 64])

    def lists(self, rows=None, files=None):
        rows, files = self.rows if rows is None else rows, self.files if files is None else files
        own = []
        for i, step in enumerate(("trial", "all")):
            d = self.tmp / f"{step}-{len(list(self.tmp.iterdir()))}"
            d.mkdir()
            part = [r for n, r in enumerate(rows) if (n % 20 == 0 or r[1] != "own-weights") == (i == 0)]
            (d / "members.tsv").write_text("".join("\t".join(x) + "\n" for x in [["run", "class", "own_wt_sha256", "product_sha256"], *part]))
            with tarfile.open(d / "part-0.tar", "w") as t:
                for r in part:
                    raw = self.old if r[0] == "old_S1_Flux_0" else files.get(r[0])
                    if raw is not None:
                        m = tarfile.TarInfo(f"{r[0]}/product/{r[0].removeprefix('old_')}.npz")
                        m.size = len(raw)
                        t.addfile(m, io.BytesIO(raw))
            (d / "check.json").write_text(json.dumps({"pass": True, "members_sha256": L.sha(d / "members.tsv")}))
            own.append((str(d / "members.tsv"), L.sha(d / "members.tsv"), str(d / "check.json"), str(d)))
        return self.pin(own)

    def pin(self, own):
        """config.json with the pins of these files."""
        c = self.tmp / "config.json"
        c.write_text(json.dumps({"class_verdicts": {"universes": {"path": "x", "sha256": "y"}, **{f"own_weights_{k}": {"path": r[2], "sha256": L.sha(r[2])} for k, r in zip(("trial", "all"), own)}},
                                 "inputs": {"missed_weights": {"columns": [{"path": r[0], "sha256": r[1]} for r in own]}}}))
        p = mock.patch.object(L, "CONFIG", c)
        p.start()
        self.addCleanup(p.stop)
        return own

    def test_the_167_take_the_place_of_the_old_ones(self):
        own, sources = L.own_rows(self.lists())
        got = {Path(f["path"]).name: f for f in L.with_own(OLD, own)}
        self.assertEqual((len(own), len(got), len(sources)), (167, 175, 4))
        self.assertEqual(set(got), {Path(f["path"]).name for f in OLD})
        self.assertEqual({n for n, f in got.items() if f in OLD}, {f"S1_{b}_{i}.npz" for b in ("GEANT_Neutron", "GEANT_Pion", "GEANT_Proton", "MinosEfficiency") for i in (0, 1)})
        self.assertEqual(got["S1_Flux_0.npz"], {"path": str(L.OWN_HOME / "S1_Flux_0.npz"), "pin": hashlib.sha256(self.files["S1_Flux_0"]).hexdigest()})

    def test_lists_that_are_refused(self):
        first = self.rows[0]
        for name, rows in {"one missing": self.rows[1:], "one twice": [*self.rows, first], "no sum": [[*first[:2], "-", first[3]], *self.rows[1:]],
                           "a detector run with own weights": [*self.rows[:-1], ["S1_GEANT_Pion_0", "own-weights", "1" * 64, "1" * 64]],
                           "a detector run in place of another": [["S1_GEANT_Pion_0", *first[1:]], *self.rows[1:]],
                           "an unknown run": [["S1_Flux_100", *first[1:]], *self.rows[1:]]}.items():
            with self.subTest(name), self.assertRaises(SystemExit):
                L.with_own(OLD, L.own_rows(self.lists(rows))[0])

    def test_a_verdict_belongs_to_its_list(self):
        one, two = self.lists()
        L.own_rows([one, two])
        for name, rows in {"another sum of the list": [(one[0], "0" * 64, *one[2:]), two], "the lists exchanged": [two, one], "one step only": [one],
                           "the verdicts exchanged": [(*one[:2], two[2], one[3]), (*two[:2], one[2], two[3])]}.items():
            with self.subTest(name), self.assertRaises(SystemExit):
                L.own_rows(rows)
        good = Path(two[2]).read_text()
        for name, v in {"no pass": {"pass": False}, "a pass in words": {"pass": "yes"}, "for another list": {"members_sha256": one[1]}, "for no list": {"members_sha256": None}}.items():
            Path(two[2]).write_text(json.dumps({**json.loads(good), **v}))
            with self.subTest(name):
                self.assertRaisesRegex(SystemExit, "not the pinned file", L.own_rows, [one, two])
                self.assertRaisesRegex(SystemExit, "not a pass for", L.own_rows, self.pin([one, two]))

    def test_unpacking_takes_the_run_and_not_the_file_name(self):
        home = self.tmp / "own"
        L.unpack_own(L.own_rows(self.lists())[0], home)
        self.assertEqual({p.stem: p.read_bytes() for p in home.iterdir()}, self.files)

    def test_products_that_are_refused(self):
        r = self.rows[0][0]
        wrong = product(r, "2" * 64)                                    # made with other weights than the list says
        listed = [[*self.rows[0][:3], hashlib.sha256(wrong).hexdigest()], *self.rows[1:]]
        other = product("S1_Flux_9", self.rows[0][2])                   # another universe
        listed2 = [[*self.rows[0][:3], hashlib.sha256(other).hexdigest()], *self.rows[1:]]
        for name, rows, files in (("other weights", listed, {**self.files, r: wrong}), ("another universe", listed2, {**self.files, r: other}),
                                  ("another file than listed", self.rows, {**self.files, r: self.files[r] + b"x"}), ("missing", self.rows, {k: v for k, v in self.files.items() if k != r})):
            home = self.tmp / "refused"
            with self.subTest(name), self.assertRaises(SystemExit):
                L.unpack_own(L.own_rows(self.lists(rows, files))[0], home)
            self.assertFalse(home.exists())


if __name__ == "__main__":
    unittest.main()
