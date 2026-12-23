#!/usr/bin/env python3
"""Tests of joint139_lists_check.py on made-up grids: 3 cells per axis, 24 fine bins in E_avail, 9 in W, 3 in each of the others."""
from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joint139_lists_check as lc  # noqa: E402
import s5p_truths as old  # noqa: E402

COARSE = [[0.0, 0.4, 0.8, 2.5], [1.5, 4.0, 6.0, 60.0], [0.0, 0.2, 0.6, 5.0], [0.0, 0.4, 0.9, 4.0], [0.9, 1.3, 1.9, 6.0]]
SPLIT = (1, 1, 8, 1, 3)
FINE = [np.concatenate([np.linspace(a, b, n + 1)[:-1] for a, b in zip(c, c[1:])] + [[c[-1]]]) for c, n in zip(COARSE, SPLIT)]
SHAPE = tuple(len(e) - 1 for e in FINE)
VOL = old.volumes(FINE).ravel()
CELL, _ = lc.layout(FINE, COARSE, 1)
real_need = lc.need
CELLS = [c for c in range(243) if c % 5 != 3]
LONE = (7, 121)


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def made_grid(x, events) -> lc.Grid:
    b = io.BytesIO()
    np.savez(b, xsec_flat=np.asarray(x, float) / VOL, nevt_flat=np.asarray(events, float), **{f"edges_{a}": e for a, e in zip(lc.AXES, FINE)})
    return lc.Grid(b.getvalue())


def one(c: int, merge: int, N: dict, D: dict) -> dict:
    """One cell: {place in the cell: (cross section, events)} for the generator and the simulation."""
    bins = np.flatnonzero(CELL == c)
    g = []
    for d in (N, D):
        x, n = np.zeros(CELL.size), np.zeros(CELL.size)
        for i, (a, b) in d.items():
            x[bins[i]], n[bins[i]] = a, b
        g.append(made_grid(x, n))
    return lc.one_cell(g[0], g[1], bins, lc.layout(FINE, COARSE, merge)[1])


def exact(N: list, D: list) -> dict:
    """One cell with a bin per entry, (cross section, events), without the rounding of a bin volume."""
    g = [SimpleNamespace(x=np.array([a for a, _ in d], float), events=np.array([b for _, b in d], float)) for d in (N, D)]
    return lc.one_cell(*g, np.arange(len(N)), np.arange(len(N)))


class Sorting(unittest.TestCase):
    """Part 5's made-up cases. In a cell, place 3 i + j is E_avail bin i and W bin j."""

    def test_set_back_because_the_shared_ratio_is_too_large(self):
        r = one(0, 1, {0: (10, 100), 3: (50, 10)}, {0: (10, 100), 3: (1, 5)})
        self.assertEqual((r["one"], r["set_back"]), (True, True))
        self.assertEqual(set(r["value"].values()), {60 / 11})

    def test_set_back_because_no_bin_can_carry_what_is_left(self):
        r = one(0, 1, {0: (10, 100), 3: (12, 100), 6: (4, 30)}, {0: (10, 100), 3: (10, 100)})
        self.assertEqual((r["one"], r["set_back"], set(r["value"].values())), (True, True, {26 / 20}))

    def test_shared_because_no_bin_has_enough_events(self):
        for few_in in ("generator", "simulation"):
            a, b = (19, 100) if few_in == "generator" else (100, 19)
            r = one(0, 1, {0: (10, a), 3: (30, a)}, {0: (10, b), 3: (10, b)})
            self.assertEqual((r["one"], r["set_back"], set(r["value"].values())), (True, False, {2.0}), few_in)

    def test_a_single_filled_bin_does_not_count(self):
        """Two fine bins that the grid merged by 2 puts into one: affected in the fine file, not in the merged one."""
        N, D = {0: (10, 10), 3: (30, 10)}, {0: (10, 10), 3: (10, 10)}
        self.assertTrue(one(0, 1, N, D)["one"])
        r = one(0, 2, N, D)
        self.assertEqual((r["filled"], r["one"], r["set_back"]), (1, False, False))
        r = one(0, 2, {0: (300, 10)}, {0: (10, 10)})                     # set back, but it has only one bin: counted by the file, not on the list
        self.assertEqual((r["filled"], r["one"], r["set_back"]), (1, False, True))

    def test_a_cell_with_its_own_ratios_does_not_count(self):
        r = one(0, 1, {0: (10, 20), 3: (30, 20), 6: (1, 1)}, {0: (10, 20), 3: (10, 20), 6: (2, 2)})
        self.assertEqual((r["one"], r["set_back"], sorted(r["value"].values())), (False, False, [0.5, 1.0, 3.0]))

    def test_the_limits_belong_to_the_allowed_side(self):
        for ratio, own in ((0.1, True), (10.0, True), (0.0999, False), (10.01, False)):
            r = one(0, 1, {0: (ratio * 8, 20), 3: (8, 20)}, {0: (8, 20), 3: (8, 20)})
            self.assertEqual((r["set_back"], r["near_a_limit"]), (ratio == 10.01, own), ratio)
        # below 0.1 a bin doesn't keep its own ratio: it shares with the next one
        r = one(0, 1, {0: (0.08 * 8, 20), 3: (8, 20), 6: (4, 5)}, {0: (8, 20), 3: (8, 20), 6: (8, 5)})
        self.assertEqual(sorted(set(r["value"].values())), [(0.08 * 8 + 4) / 16, 1.0])
        self.assertFalse(one(0, 1, {0: (8, 20), 3: (80, 5)}, {0: (8, 20), 3: (8, 5)})["set_back"])
        self.assertTrue(one(0, 1, {0: (8, 20), 3: (80, 5)}, {0: (8, 20), 3: (8, 5)})["near_a_limit"])

    def test_a_ratio_at_the_limit_is_the_bins_own(self):
        for x, d in ((1, 10), (10, 1)):                                         # the third bin's ratio is 0.5: sharing would change the first one's
            r = exact([(x, 20), (8, 20), (4, 5)], [(d, 20), (8, 20), (8, 5)])
            self.assertEqual((r["value"][0], r["value"][2]), (x / d, 0.5))

    def test_how_much_may_be_left_without_a_bin_to_carry_it(self):
        for part, back in ((0.5e-12, False), (2e-12, True)):
            self.assertEqual(exact([(8, 100), (8, 100), (16 * part, 1)], [(8, 100), (4, 100), (0, 0)])["set_back"], back, part)

    def test_the_array_is_compared_bin_by_bin(self):
        """Relative to the bin's own value. Only a shared ratio may also be off by the rounding of what is left."""
        d = exact([(4, 100), (0.8, 100), (0.4, 5)], [(1, 100), (8, 100), (4, 5)])
        cell, merged = np.zeros(3, int), np.arange(3)
        good = np.array([d["value"][i] for i in range(3)])
        for at in range(3):
            for off, ok in ((1e-10, True), (1e-8, False)):
                r = good.copy()
                r[at] *= 1 + off
                with self.subTest(at=at, off=off), contextlib.nullcontext() if ok else self.assertRaisesRegex(lc.Stop, "differs from the values"):
                    lc.check_array("x", r, {0: d}, cell, merged)
        d = exact([(0.1, 100), (0.2, 100), (0.3, 100), (0, 0)], [(0.1, 100), (0.1, 100), (0.1, 100), (0.1, 100)])
        for left, ok in ((1e-16, True), (1e-11, False)):
            with self.subTest(left=left), contextlib.nullcontext() if ok else self.assertRaisesRegex(lc.Stop, "differs from the values"):
                lc.check_array("x", np.array([d["value"][i] for i in range(3)] + [left]), {0: d}, np.zeros(4, int), np.arange(4))

    def test_nothing_left_is_exactly_nothing(self):
        """Bins that the generator leaves empty share the ratio 0. The old program subtracts, and rounding can make that -1e-17: it then sets the cell back."""
        x = {3 * i: (v, 100) for i, v in enumerate((0.1, 0.2, 0.3, 0.7, 0.6))}
        r = one(0, 1, x, {**{i: (0.5, 100) for i in x}, 23: (0.5, 100)})
        self.assertEqual((r["set_back"], r["one"], r["nothing_left"], min(r["value"].values())), (False, False, True, 0.0))

    def test_the_merged_grid_is_the_old_programs(self):
        for m in (1, 2, 4):
            _, merged = lc.layout(FINE, COARSE, m)
            e = old.merged_edges(FINE, COARSE, m)
            mid = np.meshgrid(*[0.5 * (f[:-1] + f[1:]) for f in FINE], indexing="ij")
            want = np.ravel_multi_index([np.searchsorted(a, x, side="right") - 1 for a, x in zip(e, mid)], [len(a) - 1 for a in e]).ravel()
            np.testing.assert_array_equal(merged, want)

    def test_refusals(self):
        with self.assertRaisesRegex(lc.Stop, "simulated events but no simulated cross section"):
            one(0, 1, {0: (1, 1)}, {0: (0, 5), 3: (1, 5)})
        with self.assertRaisesRegex(lc.Stop, "without cross section"):
            one(0, 1, {}, {0: (1, 5)})
        with self.assertRaisesRegex(lc.Stop, "not a bin edge"):
            lc.layout(FINE, [[0.0, 0.41, 0.8, 2.5], *COARSE[1:]], 1)


class Whole(unittest.TestCase):
    """The program on whole files. The ratio arrays come from the old program, s5p_truths.py, which this one doesn't use."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name)
        rng = np.random.default_rng(20261223)
        level = np.repeat(rng.choice([0.4, 4.0, 40.0], 243, p=[0.1, 0.3, 0.6]), CELL.size // 243)
        level = level[np.argsort(np.argsort(CELL, kind="stable"), kind="stable")]
        cls.raw, products = {}, []
        for i, name in enumerate([lc.SIMULATION, *lc.GENERATORS.values()]):
            n = rng.poisson(level * (rng.choice([0.3, 1.0, 2.0], CELL.size) if i else 1.0)).astype(float)
            for c in range(243):                                                # no cell is empty
                n[np.flatnonzero(CELL == c)[0]] += 1
            for c in LONE:                                                      # one filled bin in the simulation, several in the generators
                n[np.flatnonzero(CELL == c)[1:]] = 0 if i == 0 else 30
            x = n * rng.uniform(0.5, 1.5, CELL.size) * 1e-40
            for c in rng.choice(243, 40, replace=False) if i else ():                  # these cells are set back: a few generator events with a large weight
                b = np.flatnonzero(CELL == c)
                x[b[(n[b] > 0) & (n[b] < 20)][:1]] *= 1e4
            p = d / "grids" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            np.savez(p, xsec_flat=x / VOL, nevt_flat=n, **{f"edges_{a}": e for a, e in zip(lc.AXES, FINE)})
            products.append({"path": f"/x/{name}", "sha256": sha(p)})
            cls.raw[name] = (x / VOL, n)
        (d / "receipt.json").write_text(json.dumps({"products": products}))
        edges = dict(zip(lc.AXES, COARSE))
        (d / "contract.json").write_text(json.dumps({"measurement": {"partition_J": {"edges": edges}}}))
        (d / "cells.json").write_text(json.dumps({"eavail_definition": lc.MASS, "edges": edges, "supported_cells": CELLS}))
        cls.patch = [mock.patch.object(lc, k, v) for k, v in (("RECEIPT", d / "receipt.json"), ("RECEIPT_SHA", sha(d / "receipt.json")),
                                                             ("CONTRACT", d / "contract.json"), ("CONTRACT_SHA", sha(d / "contract.json")))]
        for p in cls.patch:
            p.start()
        cls.files = d / "files"
        cls.files.mkdir()
        cls.count = {}
        for g, rel in lc.GENERATORS.items():
            for m, merge in lc.MERGE.items():
                rho, acc = cls.old_ratio(rel, merge)
                cls.write(cls.files, f"{m}-{g}", rho, acc["coarse_cells_reverted_to_coarse"], rel)
                cls.count[f"{m}-{g}"] = acc["coarse_cells_reverted_to_coarse"]
        cls.mine = d / "mine.json"
        cls.rc, cls.said = cls.run_it("remake", "--grids", d / "grids", "--cells", d / "cells.json", "--files", cls.files, "--out", cls.mine)

    @classmethod
    def tearDownClass(cls):
        for p in cls.patch:
            p.stop()
        cls.tmp.cleanup()

    @classmethod
    def old_ratio(cls, rel, merge):
        (x, n), (xs, ns) = cls.raw[rel], cls.raw[lc.SIMULATION]
        only = np.isin(np.arange(243), CELLS)
        a = (x.reshape(SHAPE), xs.reshape(SHAPE), n.reshape(SHAPE), ns.reshape(SHAPE), FINE, COARSE, only)
        return old.fine_ratio(*a) if merge == 1 else old.mid_ratio(*a, merge)

    @classmethod
    def write(cls, folder, name, rho, count, rel):
        a = folder / f"rho-{name}.npz"
        np.savez(a, rho=rho)
        (folder / f"{name}-139.json").write_text(json.dumps({
            "schema": "s5p-fine-ratio/2", "name": name, "eavail_definition": lc.MASS, "rho_npz_def139": {"path": f"/x/{a.name}", "sha256": sha(a)},
            "numerator": {"sha256": sha(cls.d / "grids" / rel)}, "denominator": {"sha256": sha(cls.d / "grids" / lc.SIMULATION)},
            "cells": {"sha256": sha(cls.d / "cells.json")}, "stats": {"coarse_cells_reverted_to_coarse": count}}))

    @staticmethod
    def run_it(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = lc.main([str(x) for x in a])
        return rc, out.getvalue()

    def copy(self) -> Path:
        t = Path(tempfile.mkdtemp(dir=self.d)) / "files"
        t.mkdir()
        for p in self.files.iterdir():
            (t / p.name).write_bytes(p.read_bytes())
        return t

    def again(self, files, **k):
        a = {"grids": self.d / "grids", "cells": self.d / "cells.json", "files": files, "out": Path(tempfile.mkdtemp(dir=self.d)) / "o.json", **k}
        return self.run_it("remake", *[x for n, v in a.items() for x in (f"--{n}", v)])

    def theirs(self, change=lambda d: None, name=None, record=True):
        """``compare`` on copies of the ratio files that also hold lists, as the ratio program writes them; ``change`` edits those of one file."""
        t, m = self.copy(), json.loads(self.mine.read_text())
        for n, v in m["files"].items():
            p = t / f"{n}-139.json"
            d = {"set_back": list(v["set_back"]), "none_resolved": list(v["shared"]), "set_back_one_bin": list(v["set_back_one_bin"])}
            if n == name:
                change(d)
            p.write_text(json.dumps(json.loads(p.read_text()) | {"one_value_cells": d}))
            if record:
                m["ratio_files"][n] = sha(p)
        (t / "mine.json").write_text(json.dumps(m))
        return self.run_it("compare", "--mine", t / "mine.json", "--files", t)

    def test_it_agrees_with_the_old_program_in_every_bin(self):
        self.assertEqual(self.rc, 0, self.said)
        m = json.loads(self.mine.read_text())
        self.assertEqual({n: len(m["files"][n]["set_back"]) + len(m["files"][n]["set_back_one_bin"]) for n in lc.FILES}, self.count)
        for k in lc.LISTS:                                                      # the made-up grids do hold every kind
            self.assertGreater(sum(len(m["files"][n][k]) for n in lc.FILES), 5, k)
        for n in lc.FILES:
            self.assertEqual(sum(len(m["files"][n][k]) for k in lc.LISTS), len(set().union(*m["files"][n].values())), n)
        self.assertEqual(m["ratio_files"], {n: sha(self.files / f"{n}-139.json") for n in lc.FILES})

        def floats(x):
            return [x] if isinstance(x, float) else [f for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else ()) for f in floats(v)]

        self.assertEqual(floats({k: v for k, v in m.items() if k not in ("edges", "eavail_definition")}), [])      # no ratio, whatever its name
        self.assertIsNone(re.search(r"\d\.\d|\de-", re.sub(r"\b[0-9a-f]{64}\b", "", self.said)), self.said)

    def test_the_count_per_generator(self):
        m = json.loads(self.mine.read_text())
        for g, x in m["generators"].items():
            pz = {c: np.unravel_index(c, (3,) * 5)[1] for c in CELLS}
            may = [c for c in CELLS if g != "gibuu_cv" or pz[c] <= 1]
            hit = {c for k in lc.MERGE for w in ("set_back", "shared") for c in m["files"][f"{k}-{g}"][w]}
            self.assertEqual((x["tested"], x["affected"]), (len(may), sorted(hit & set(may))), g)
        self.assertLess(m["generators"]["gibuu_cv"]["tested"], len(CELLS))
        empty = {n: {"set_back": [], "shared": []} for n in lc.FILES}
        for n, no_claim in ((4, False), (5, True)):                             # one fifth of 20 is still allowed
            f = {**empty, "F-genie_cv": {"set_back": list(range(n - 1)), "shared": []}, "M4-genie_cv": {"set_back": [], "shared": [0, n - 1]}}
            x = lc.summary(f, list(range(20)), COARSE)["genie_cv"]
            self.assertEqual((x["n_affected"], x["no_claim"]), (n, no_claim))

    def test_compare(self):
        self.assertEqual(self.theirs()[0], 0)
        lists = json.loads(self.mine.read_text())["files"]
        n = next(n for n in lc.FILES if all(lists[n].values()))
        free = next(c for c in CELLS if c not in sum(lists[n].values(), []))

        def moved(d):
            d["none_resolved"] = sorted(d["none_resolved"] + [d["set_back"].pop()])

        for what, change, why in (("a cell missing", lambda d: d["none_resolved"].pop(), "only_here"), ("a cell too many", lambda d: d["set_back"].append(free), "only_there"),
                                  ("the other way", moved, "the lists differ"), ("twice", lambda d: d["none_resolved"].append(d["none_resolved"][-1]), "same_cells_other_form\": true"),
                                  ("a cell with one bin counted as affected", lambda d: d["set_back"].append(d["set_back_one_bin"].pop()), "set_back_one_bin"),
                                  ("a true for a cell", lambda d: d["none_resolved"].insert(0, True), "not a cell number"), ("a ratio for a cell", lambda d: d["set_back"].append(0.12345), "not a cell number"),
                                  ("one list missing", lambda d: d.pop("set_back_one_bin"), "not the three lists")):
            rc, said = self.theirs(change, n)
            self.assertEqual((rc, said[:4], why in said), (3, "STOP", True), what)
            self.assertNotIn("0.12345", said)
        self.assertIn("not the ratio file that this program checked", self.theirs(record=False)[1])

    def test_a_wrong_array_or_record_stops(self):
        name, rel = "M2-genie_mec", lc.GENERATORS["genie_mec"]
        rho, acc = self.old_ratio(rel, 2)
        n = acc["coarse_cells_reverted_to_coarse"]
        xs = self.raw[lc.SIMULATION][0]
        inside, outside = np.flatnonzero((CELL == CELLS[0]) & (xs > 0))[0], np.flatnonzero(CELL == 3)[0]
        for what, at, count, why in (("a value in a cell", inside, n, "differs from the values"), ("a value outside", outside, n, "outside the test cells"), ("the count", None, n + 1, "cells set back")):
            t, r = self.copy(), rho.copy()
            if at is not None:
                r[at] *= 1 + 1e-6
            self.write(t, name, r, count, rel)
            rc, said = self.again(t)
            self.assertEqual(rc, 3, what)
            self.assertIn(why, said)
        t = self.copy()
        (t / f"rho-{name}.npz").write_bytes((t / "rho-M4-genie_mec.npz").read_bytes())
        self.assertIn("not at its sha256", self.again(t)[1])
        t = self.copy()
        self.write(t, name, rho + 2j, n, rel)
        self.assertIn("doesn't hold real numbers", self.again(t)[1])
        for text, array in (("[]", b""), (None, b"PK\x03\x04 not a whole archive")):    # what a reader can't use is a STOP too, not a crash
            t = self.copy()
            j, z = t / f"{name}-139.json", t / f"rho-{name}.npz"
            d = json.loads(j.read_text())
            z.write_bytes(array)
            d["rho_npz_def139"]["sha256"] = sha(z)
            j.write_text(text or json.dumps(d))
            rc, said = self.again(t)
            self.assertEqual((rc, said[:4]), (3, "STOP"))

    def test_the_recorded_sha_is_of_the_bytes_that_were_checked(self):
        t, real = self.copy(), lc.check_array

        def late(name, *a):                                                      # the file changes after its array was read
            p = t / f"{name}-139.json"
            p.write_text(p.read_text() + " ")
            return real(name, *a)

        out = self.d / "late.json"
        with mock.patch.object(lc, "check_array", late):
            self.assertEqual(self.again(t, out=out)[0], 0)
        self.assertEqual(json.loads(out.read_text())["ratio_files"], json.loads(self.mine.read_text())["ratio_files"])

    def test_the_list_made_from_the_array_alone_must_agree(self):
        """Even if the two ways were sorted wrongly in one_cell, the array would show it."""
        real = lc.one_cell
        with mock.patch.object(lc, "one_cell", lambda *a: {**real(*a), "one": False, "set_back": False}), mock.patch.object(lc, "need", lambda ok, why: real_need(ok or "cells set back" in why, why)) as _:
            self.assertIn("the array has one value in the cells", self.again(self.files)[1])

    def test_wrong_inputs_stop(self):
        t = self.copy()
        (t / "F-genie_cv-139.json").write_text((t / "F-genie_mec-139.json").read_text())
        self.assertIn("made from other grids", self.again(t)[1])
        c = json.loads((self.d / "cells.json").read_text())
        for change, why in (({"eavail_definition": {"name": "135"}}, "not at 139.57"), ({"supported_cells": CELLS[::-1]}, "not a sorted list"), ({"supported_cells": CELLS[1:]}, "another cell list")):
            p = self.d / "other-cells.json"
            p.write_text(json.dumps({**c, **change}))
            self.assertIn(why, self.again(self.files, cells=p)[1])
        self.assertIn("refusing to overwrite", self.again(self.files, out=self.mine)[1])
        g = Path(tempfile.mkdtemp(dir=self.d))
        for name in (lc.SIMULATION, *lc.GENERATORS.values()):
            (g / name).parent.mkdir(exist_ok=True)
            (g / name).write_bytes((self.d / "grids" / (lc.GENERATORS["genie_mec"] if name == lc.GENERATORS["genie_cv"] else name)).read_bytes())
        self.assertIn("is not order 3's file", self.again(self.files, grids=g)[1])
        with mock.patch.object(lc, "RECEIPT_SHA", "0" * 64):
            self.assertIn("receipt.json is not the committed file", self.again(self.files)[1])
        with mock.patch.object(lc, "CONTRACT_SHA", "0" * 64):
            self.assertIn("contract.json is not the committed file", self.again(self.files)[1])

    def test_the_changed_files(self):
        m = json.loads(self.mine.read_text())
        for x in m["generators"].values():
            x["no_claim"] = False                                               # the made-up grids are far above the limit
        m["generators"]["nuwro_cv"]["no_claim"] = True
        m["generators"]["gibuu_cv"].update(affected=[], n_affected=0)
        p = mock.patch.object(lc, "summary", lambda *a: m["generators"])
        p.start()
        self.addCleanup(p.stop)
        mine = Path(tempfile.mkdtemp(dir=self.d)) / "mine.json"
        mine.write_text(json.dumps(m))
        folder = Path(tempfile.mkdtemp(dir=self.d))
        names = [n for n in lc.FILES if "genie" in n]
        arrays = {}
        for n in names:
            merge, g = lc.MERGE[n.split("-", 1)[0]], n.split("-", 1)[1]
            rho, _ = self.old_ratio(lc.GENERATORS[g], merge)
            x, xs = self.raw[lc.GENERATORS[g]][0] * VOL, self.raw[lc.SIMULATION][0] * VOL
            for c in m["generators"][g]["affected"]:
                rho[CELL == c] = x[CELL == c].sum() / xs[CELL == c].sum()
            arrays[n] = rho
            self.write(folder, n, rho, 0, lc.GENERATORS[g])
        pairs = folder / "pairs.json"

        def run(p):
            pairs.write_text(json.dumps(p))
            return self.run_it("changed", "--mine", mine, "--grids", self.d / "grids", "--files", self.files, "--pairs", pairs)

        good = {n: f"{n}-139.json" for n in names}
        self.assertEqual(run(good), (0, "OK 6 changed files\n"))
        self.assertIn("needed for exactly", run({n: p for n, p in good.items() if n != names[0]})[1])
        n = names[0]
        hit, xs = m["generators"]["genie_cv"]["affected"], self.raw[lc.SIMULATION][0] * VOL
        inside = np.flatnonzero((CELL == hit[0]) & (xs > 0))
        outside = np.flatnonzero(~np.isin(CELL, hit) & (xs > 0))[0]
        swap = arrays[n].copy()
        swap[inside[0]] *= 1.001                                                # the integral is kept, the overall ratio isn't
        swap[inside[1]] -= arrays[n][inside[0]] * 0.001 * xs[inside[0]] / xs[inside[1]]
        for at, why in ((inside[0], "integral"), (outside, "outside the affected cells"), (None, "overall ratio everywhere")):
            r = swap if at is None else arrays[n].copy()
            if at is not None:
                r[at] *= 1 + 1e-7
            self.write(folder, n, r, 0, lc.GENERATORS["genie_cv"])
            rc, said = run(good)
            self.assertEqual(rc, 3)
            self.assertIn(why, said)
        self.write(folder, n, arrays[n], 0, lc.GENERATORS["genie_cv"])
        n, sim = "M2-genie_cv", self.raw[lc.SIMULATION][0]
        merged = lc.layout(FINE, COARSE, 2)[1]
        lone = np.flatnonzero(np.isin(CELL, hit) & (sim == 0) & (np.bincount(merged, weights=sim)[merged] > 0))[0]
        r = arrays[n].copy()
        r[lone] *= 2                                                            # a fine bin without simulated events, in a merged bin that has some
        self.write(folder, n, r, 0, lc.GENERATORS["genie_cv"])
        self.assertIn("overall ratio everywhere", run(good)[1])
        self.write(folder, n, arrays[n], 0, lc.GENERATORS["genie_cv"])
        self.assertEqual(run(good)[0], 0)
        t = self.copy()
        for f in (t, folder):                                                   # the same other value outside the used cells, in both files
            r = np.load(f / f"rho-{n}.npz")["rho"].copy()
            r[np.flatnonzero(CELL == 3)[0]] = 2
            self.write(f, n, r, 0, lc.GENERATORS["genie_cv"])
        said = self.run_it("changed", "--mine", mine, "--grids", self.d / "grids", "--files", t, "--pairs", pairs)[1]
        self.assertIn("not the ratio file that this program checked", said)

    def test_an_edited_summary_is_refused(self):
        m = json.loads(self.mine.read_text())
        m["generators"]["genie_cv"]["no_claim"] = not m["generators"]["genie_cv"]["no_claim"]
        p = Path(tempfile.mkdtemp(dir=self.d)) / "mine.json"
        p.write_text(json.dumps(m))
        self.assertIn("don't follow from the lists", self.run_it("changed", "--mine", p, "--grids", self.d / "grids", "--files", self.files, "--pairs", p)[1])

    def test_lists_of_another_version_are_refused(self):
        p = Path(tempfile.mkdtemp(dir=self.d)) / "mine.json"
        p.write_text(json.dumps(json.loads(self.mine.read_text()) | {"code_sha256": "0" * 64}))
        self.assertIn("another version", self.run_it("compare", "--mine", p, "--files", self.files)[1])


class Committed(unittest.TestCase):
    def test_it_imports_nothing_of_this_repository(self):
        names = set()
        for n in ast.walk(ast.parse(Path(lc.__file__).read_text())):
            names |= {a.name for a in n.names} if isinstance(n, ast.Import) else {n.module} if isinstance(n, ast.ImportFrom) else set()
        self.assertEqual({x.split(".")[0] for x in names if x} - set(sys.stdlib_module_names), {"numpy"})

    def test_the_pinned_files_name_the_five_grids_and_three_cells_per_axis(self):
        r = json.loads(lc.pinned(lc.RECEIPT, lc.RECEIPT_SHA))
        have = ["/".join(Path(p["path"]).parts[-2:]) for p in r["products"]]
        self.assertTrue({lc.SIMULATION, *lc.GENERATORS.values()} <= set(have))
        e = json.loads(lc.pinned(lc.CONTRACT, lc.CONTRACT_SHA))["measurement"]["partition_J"]["edges"]
        self.assertEqual([len(e[a]) for a in lc.AXES], [4] * 5)
        self.assertIn(lc.GIBUU_PZ_MAX, e["pz"])


if __name__ == "__main__":
    unittest.main()
