#!/usr/bin/env python3
"""Tests of h2_merge_139.py: python3 -B pv-ladder/test_h2_merge_139.py. Made-up events only; no event file is needed."""
import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import h2_merge_139 as P
from test_h2_counts_139 import DATA, box, rows

h2 = P.h2
COMMITTED = json.loads(P.counts.READOUT.read_text())


def poor(seed=3):
    """The made-up events of the recount's test, with few of their own in some boxes, so that these are merged."""
    old, new = rows(seed, 120000)
    for d in (old, new):
        w = np.where(np.isin(box(old["MCgen"]), [1, 3, 9, 11, 17, 19, 25, 26]), 0.01, 1.0)
        d["w_reco"] = d["w_reco"] * w                                          # by the 135 box in both: the reconstructed signal is the same
    return old, new


def some_stats(g):
    """Sums of made-up migrations: mostly to the same box, less so in a random part of the boxes; some boxes below the support limit."""
    own = np.where(g.random(32) < 0.5, 10 ** g.uniform(1, 3.3, 32), 10 ** g.uniform(3, 5, 32))
    M = np.diag(own) + g.uniform(0, 400, (32, 32)) * (g.random((32, 32)) < 0.5)
    reco = M.sum(0) * g.uniform(1, 1.2, 32)
    truth = M.sum(1) * g.uniform(1, 2, 32)
    return h2.Stats(M, reco, M.sum(1), truth * np.where(g.random(32) < 0.1, 1e-3, 1), truth)


def second(stats):
    """The rule from its text, written once more with other means: boxes as sets, purity from the matrix."""
    M, reco, truth = stats.M, stats.reco_all, stats.truth_sel
    pure = lambda b: sum(M[i, j] for i in b for j in b) / sum(reco[i] for i in b)  # noqa: E731
    shown = lambda b: sum(reco[i] for i in b) >= 1000 and sum(truth[i] for i in b) >= 1000  # noqa: E731
    boxes, alone, order = [frozenset([c]) for c in range(32)], set(), []

    def split(a, b):
        """The bit that separates two sets that are otherwise equal, or None."""
        return next((k for k in range(5) if frozenset(i ^ (16 >> k) for i in a) == b), None)
    while True:
        low = [b for b in boxes if shown(b) and pure(b) < 0.1 and min(b) not in alone]
        if not low:
            return set(boxes), order
        a = min(low, key=lambda b: (pure(b), min(b)))
        near = [b for b in boxes if b != a and split(a, b) is not None]
        if not near:
            alone.add(min(a))
            continue
        b = min(near, key=lambda b: (-pure(a | b), split(a, b), min(b)))
        order.append((sorted(a), sorted(b)))
        boxes = [x for x in boxes if x not in (a, b)] + [a | b]


class Rule(unittest.TestCase):
    def test_the_committed_threshold_and_rule_are_used(self):
        self.assertEqual((h2.TAU, P.s1.SUPPORT_MIN, COMMITTED["tau"]), (0.1, 1000.0, 0.1))
        with mock.patch.object(h2, "merge", wraps=h2.merge) as merge:
            P.define(some_stats(np.random.default_rng(0)))
        self.assertEqual([(len(c.args), c.kwargs) for c in merge.call_args_list], [(1, {})])

    def test_many_made_up_simulations_against_a_second_program(self):
        merges = alone = 0
        for seed in range(150):
            st = some_stats(np.random.default_rng(seed))
            d = P.define(st)
            boxes, order = second(st)
            self.assertEqual({frozenset(b) for b in [c["h2_cells"] for c in d["reporting_cells"]] + d["unreported_boxes"]}, boxes)
            self.assertEqual([(s["box"], s["partner"]) for s in d["steps"] if s["partner"]], order)
            merges, alone = merges + len(order), alone + len(d["flagged_no_partner"])
        self.assertGreater(merges, 500)
        self.assertGreater(alone, 0)

    def test_the_margins_are_where_the_rule_turns(self):
        """Each is the difference of two purities worked out again. A threshold moved by a little less than its margin changes nothing, a little more often does."""
        turned = {"runner": 0, "tau": 0}
        for seed in range(60):
            st = some_stats(np.random.default_rng(seed))
            d = P.define(st)
            m, order = d["margins"], [(s["box"], s["partner"]) for s in d["steps"]]
            for s in m["per_merge"]:
                best = st.of(s["box"] + (s["partner"] or []))["purity"]
                if s["runner_up"]:
                    self.assertEqual(s["to_runner_up"], best - st.of(s["box"] + s["runner_up"])["purity"])
                    self.assertGreaterEqual(s["to_runner_up"], m["smallest_to_runner_up"]["to_runner_up"])
                    turned["runner"] += 1
                if s["next_box"]:
                    self.assertEqual(s["to_next_box"], st.of(s["next_box"])["purity"] - st.of(s["box"])["purity"])
                    self.assertGreaterEqual(s["to_next_box"], m["smallest_to_next_box"]["to_next_box"])
            t = m["smallest_from_tau"]
            self.assertAlmostEqual(abs(t["purity"] - 0.1), t["distance"], places=15)
            on_the_way = [[c] for c in range(32)] + [s["union"] for s in d["steps"] if s["partner"]]
            self.assertEqual(t["distance"], min(abs(x["purity"] - 0.1) for x in map(st.of, on_the_way) if x["reported"]))
            across = t["purity"] + (0.1 - t["purity"]) * np.array([0.999, 1.001])
            changed = [[(s["box"], s["partner"]) for s in h2.merge(st, tau=0.1 - (x - t["purity"]))[1]] != order for x in across]
            self.assertFalse(changed[0])                                       # a threshold moved by less than the margin changes nothing
            turned["tau"] += changed[1]
        self.assertGreater(min(turned.values()), 20)

    def test_the_support_margin(self):
        st = some_stats(np.random.default_rng(5))
        st.truth_sel[7], st.reco_all[7] = 1001.0, 5000.0
        s = P.define(st)["margins"]["smallest_from_support_limit"]
        self.assertEqual((s["box"], s["truth_selected"]), ([7], 1001.0))
        self.assertAlmostEqual(s["fraction_of_limit"], 0.001, places=12)

    def test_a_rule_that_decides_otherwise_is_noticed(self):
        real, caught = h2.merge, 0
        for seed in range(30):
            st = some_stats(np.random.default_rng(seed))
            boxes, steps, flagged = real(st)
            if len(steps) < 3:
                continue
            for final, bad, why in ((boxes, [steps[1], steps[0], *steps[2:]], "another box"), (boxes, steps[:-1], "end otherwise"), (boxes[1:], steps, "end otherwise"),
                                    (boxes, [dict(steps[0], partner=[31 - steps[0]["box"][0]]), *steps[1:]], "another neighbor")):
                with self.assertRaisesRegex(P.Stop, why):
                    P.replay(st, bad, final)
                caught += 1
        self.assertGreater(caught, 40)


class Compare(unittest.TestCase):
    def test_the_same(self):
        c = P.compare(COMMITTED, COMMITTED)
        self.assertEqual({v for k, v in c.items() if k.startswith("same_")}, {True})
        self.assertEqual((c["n_merges"], c["n_regions"], c["only_here"]), ([12, 12], [16, 16], []))

    def test_another_order_is_not_another_region(self):
        d = copy.deepcopy(COMMITTED)
        d["steps"][0], d["steps"][1] = d["steps"][1], d["steps"][0]
        c = P.compare(d, COMMITTED)
        self.assertEqual((c["same_regions"], c["same_merges"], c["same_order"]), (True, True, False))
        d["steps"][0] = dict(d["steps"][0], partner=[9])
        self.assertFalse(P.compare(d, COMMITTED)["same_merges"])

    def test_another_region(self):
        d = copy.deepcopy(COMMITTED)
        a, b = d["reporting_cells"][2], d["reporting_cells"][3]
        b["h2_cells"] = sorted(a["h2_cells"] + b["h2_cells"])
        d["reporting_cells"].remove(a)
        c = P.compare(d, COMMITTED)
        self.assertEqual((c["same_regions"], c["n_regions"], len(c["only_here"]), len(c["only_committed"])), (False, [15, 16], 1, 2))
        d = copy.deepcopy(COMMITTED)
        d["unreported_boxes"].append(d["reporting_cells"].pop()["h2_cells"])   # a region that lost its support
        c = P.compare(d, COMMITTED)
        self.assertEqual((c["same_regions"], c["same_boxes_not_reported"]), (False, False))


class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.npz, arrays = {}, dict(zip(("135", "139.57"), poor()))
        broken = {k: np.array([object], dtype=object) for k in (*DATA, "something_else")}      # they can't be read
        for m, a in arrays.items():
            cls.npz[m] = cls.d / f"events{m}.npz"
            with mock.patch("pickle.dump", lambda a, f, **k: f.write(b"no data here")):
                np.savez(cls.npz[m], **a, **broken)
        st = h2.stats_from_rows(arrays["135"])
        b = [st.of([c]) for c in range(32)]
        cls.scan = {k: [x[k] for x in b] for k in (*P.counts.FIGURES, "reported")}
        cls.committed = P.define(st)
        assert cls.committed["n_merges"] > 4, cls.committed["n_merges"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_it(self, cmd, name, npz=None, scan=None, committed=None, **more):
        mass = "135" if cmd == "control" else "139.57"
        out, text = self.d / name, io.StringIO()
        with mock.patch.object(P.counts, "committed", lambda: (scan or self.scan, committed or self.committed)), \
                mock.patch.dict(P.EVENTS, {m: P.file_sha(p) for m, p in self.npz.items()}), contextlib.redirect_stdout(text):
            rc = P.main([cmd, "--npz", str(npz or self.npz[mass]), "--out", str(out), *(x for k, v in more.items() for x in (f"--{k}", str(v)))])
        return rc, out, text.getvalue()

    def refused(self, why, *a, **k):
        rc, out, text = self.run_it(*a, **k)
        self.assertEqual((rc, out.exists()), (1, False), text)
        self.assertIn(why, text)

    def test_both_commands(self):
        rc, passed, text = self.run_it("control", "c.json")
        self.assertEqual((rc, text), (0, f"control 135: PASS\nwritten: c.json {P.file_sha(passed)}\n"))              # no number is printed
        rc, out, text = self.run_it("make", "m.json", control=passed)
        self.assertEqual((rc, text), (0, f"139.57: done\nwritten: m.json {P.file_sha(out)}\n"))
        r = json.loads(out.read_text())
        self.assertEqual((sorted(r["arrays_opened"]), r["control_sha256"]), (sorted(h2.MC_KEYS), P.file_sha(passed)))
        z = np.load(self.npz["139.57"])
        st = h2.stats_from_rows(z)
        boxes, order = second(st)
        got = r["definition"]
        self.assertEqual({frozenset(c["h2_cells"]) for c in got["reporting_cells"]} | {frozenset(b) for b in got["unreported_boxes"]}, boxes)
        self.assertEqual([(s["box"], s["partner"]) for s in got["steps"]], order)
        for c in got["reporting_cells"]:
            self.assertEqual(c["purity"], st.of(c["h2_cells"])["purity"])
        mine = {frozenset(c["h2_cells"]) for c in self.committed["reporting_cells"]}
        self.assertEqual(r["against_the_committed_cells"]["same_regions"], {frozenset(c["h2_cells"]) for c in got["reporting_cells"]} == mine)

        self.assertEqual(self.run_it("make", "m.json", control=passed)[0], 1)     # an old output stays
        c = json.loads(passed.read_text())
        for k, v in (("control", "FAIL"), ("events_sha256", "0"), ("code_sha256", {})):
            (self.d / "bad.json").write_text(json.dumps(c | {k: v}))
            with mock.patch.object(P, "read", side_effect=AssertionError("opened")):
                self.refused("no passed control", "make", "n.json", control=self.d / "bad.json")
        self.refused("this is not the 139.57 MeV event file", "make", "n.json", npz=self.npz["135"], control=passed)
        self.refused("this is not the 135 MeV event file", "control", "n.json", npz=self.npz["139.57"])
        s = copy.deepcopy(self.scan)
        s["expected_reco_signal"][31] *= 1 + 1e-8
        self.refused("the reconstructed signal differs", "make", "n.json", scan=s, control=passed)

    def test_the_control_repeats_everything_it_should(self):
        for k in P.counts.FIGURES:
            s = copy.deepcopy(self.scan)
            s[k][30] *= 1 + 1e-8
            self.refused("the 32 boxes differ", "control", "n.json", scan=s)
        s = copy.deepcopy(self.scan)
        s["reported"][3] = not s["reported"][3]
        self.refused("the 32 boxes differ", "control", "n.json", scan=s)
        changes = [lambda d: d["steps"].reverse(), lambda d: d["reporting_cells"].pop(), lambda d: d["unreported_boxes"].append([99]),
                   lambda d: d.update(fine_map_sha256_int32le="0"), lambda d: d["steps"][2].update(partner=[31]), lambda d: d.update(flagged_no_partner=[4])]
        for change in changes:
            d = copy.deepcopy(self.committed)
            change(d)
            self.refused("the rule doesn't give", "control", "n.json", committed=d)
        for where, k in (("reporting_cells", "purity"), ("reporting_cells", "stability"), ("reporting_cells", "mc_neff_truth"), ("steps", "purity"), ("steps", "union_purity")):
            d = copy.deepcopy(self.committed)
            d[where][1][k] *= 1 + 1e-8
            self.refused("isn't repeated", "control", "n.json", committed=d)

    def test_a_file_that_changes_meanwhile(self):
        real = h2.stats_from_rows

        def slow(sim):
            os.utime(self.npz["135"], ns=(1, 1))
            return real(sim)
        with mock.patch.object(h2, "stats_from_rows", slow):
            self.refused("changed while it was read", "control", "n.json")


if __name__ == "__main__":
    unittest.main()
