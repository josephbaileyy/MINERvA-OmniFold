#!/usr/bin/env python3
"""paired_replica.py on made-up events: every event that both results use has the same number, found by its own name and not by its place.
And check_paired_events.py, which asks the same of version 2's own files, on made-up ones."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import check_paired_events as CHECK  # noqa: E402
import paired_replica as PR  # noqa: E402
import s5c_unfold  # noqa: E402
import s5n_pseudo  # noqa: E402
from chosen_variables import select_variables  # noqa: E402

EDGES = [np.array([0, .4, 1, 4.5]), np.array([1.5, 3, 5, 60.]), np.array([0, .5, 100.]), np.array([0, 1, 100.]), np.array([0, 2, 100.])]


def events(rng, n, outside):
    """Events in the muon range, some outside it, and ``outside`` of them outside the range of another variable only."""
    x = np.column_stack([rng.uniform(0, 4.7, n), rng.uniform(1.4, 60.5, n), rng.uniform(0, 5, n), rng.uniform(0, 5, n), rng.uniform(0.9, 5, n)])
    x[rng.choice(n, outside, replace=False), rng.integers(2, 5, outside)] = -9999.0
    return x


def files(outside=40, seed=1):
    rng = np.random.default_rng(seed)
    gen, w = events(rng, 3000, outside), rng.uniform(0.2, 0.4, 3000)
    ok = rng.random(3000) < 0.9
    inputs = {"MCgen": gen, "MCreco": gen * 1.01, "measured": events(rng, 2000, outside), "pass_reco": rng.random(3000) < 0.8, "pass_truth": ok, "w_truth": w,
              "w_reco": w * 1.1, "flux": np.ones(3), "data_pot": 1.0, "n_nucleons": 1.0, "edges": EDGES}
    inputs["denom_nd"] = np.histogramdd(gen[ok], bins=EDGES, weights=w[ok])[0]
    return inputs, {"bkg_reco": events(rng, 900, outside), "bkg_w": rng.uniform(0.1, 0.3, 900)}


def names(x, edges):
    """Each event's own name, its first two coordinates, in the order in which the result with these variables holds them."""
    keep = np.all([(x[:, k] >= e[0]) & (x[:, k] < e[-1]) for k, e in enumerate(edges)], axis=0)
    return [tuple(r) for r in x[keep, :2]], keep


class Paired(unittest.TestCase):
    def both(self, b, outside=40):
        inputs, bkg = files(outside)
        five = s5n_pseudo.build_data(inputs, bkg)
        two = s5n_pseudo.build_data(*select_variables(inputs, bkg, ("pt", "pz")))
        rows = PR.used_rows(inputs, bkg, (0, 1))
        return inputs, bkg, five, two, rows, s5n_pseudo.bootstrap_replica(five, b), PR.replica(two, b, rows)

    def test_every_common_event_has_the_same_number(self):
        for b in (1, 2, 300, 2000):
            inputs, bkg, five, two, rows, r5, (r2, record) = self.both(b)
            for name, x, n5, n2 in (("data", inputs["measured"], r5["obs_counts"], r2["obs_counts"]), ("background", bkg["bkg_reco"], r5["tmpl_w"], r2["tmpl_w"])):
                i5, i2 = names(x, EDGES)[0], names(x[:, :2], EDGES[:2])[0]
                self.assertEqual((len(i5), len(i2)), (len(n5), len(n2)))
                self.assertGreater(len(i2), len(i5))
                d2 = dict(zip(i2, n2))
                self.assertEqual([d2[i] for i in i5], n5.tolist())
                self.assertEqual((len(i5), len(i2) - len(i5)), (record["rows"][name]["five_variables"], record["rows"][name]["only_fewer_variables"]))
                alone = [d2[i] for i in set(i2) - set(i5)]
                self.assertGreater(len(set(alone)), 1)
            for k in ("w_truth", "w_reco"):
                self.assertEqual(r5[k].tobytes(), r2[k].tobytes())

    def test_the_old_way_is_not_paired(self):
        """What this file is for: with the same seed alone, the numbers get out of step."""
        inputs, _, _, two, _, r5, _ = self.both(7)
        d2 = dict(zip(names(inputs["measured"][:, :2], EDGES[:2])[0], s5n_pseudo.bootstrap_replica(two, 7)["obs_counts"]))
        i5 = names(inputs["measured"], EDGES)[0]
        self.assertGreater(sum(d2[i] != n for i, n in zip(i5, r5["obs_counts"])), len(i5) / 4)

    def test_without_extra_events_it_is_version_2s_replica(self):
        _, _, _, two, _, _, (r2, record) = self.both(5, outside=0)
        old = s5n_pseudo.bootstrap_replica(two, 5)
        self.assertEqual(set(old), set(r2))
        for k in old:
            if k == "edges":
                continue
            self.assertEqual((np.asarray(old[k]).dtype, np.asarray(old[k]).tobytes()), (np.asarray(r2[k]).dtype, np.asarray(r2[k]).tobytes()), k)
        self.assertEqual(record["rows"]["data"]["only_fewer_variables"], 0)
        self.assertTrue(s5c_unfold.is_marked_replica_truth(r2["w_truth"]))

    def test_the_numbers_of_every_row(self):
        inputs, bkg, _, two, rows, _, (r2, record) = self.both(3)
        n = PR.numbers(3, rows, 3000)
        self.assertEqual([len(n[k]) for k in ("data", "background", "simulation")], [2000, 900, 3000])
        small = rows["data"]["small"]
        self.assertTrue(np.all(n["data"][~small] == -1) and np.all(n["data"][small] >= 0))
        self.assertEqual(n["data"][small].tolist(), r2["obs_counts"].tolist())
        np.testing.assert_array_equal(two["tmpl_w"] * n["background"][rows["background"]["small"]], r2["tmpl_w"])
        self.assertEqual(record["seeds"], {"data": 3, "simulation": 10_000_003, "background": 20_000_003, "others": 30_000_003})
        # the own stream: the data first, then the background
        s = np.random.default_rng(30_000_003)
        for k in ("data", "background"):
            only = rows[k]["small"] & ~rows[k]["five"]
            self.assertGreater(only.sum(), 5)
            self.assertEqual(n[k][only].tolist(), s.poisson(1.0, int(only.sum())).tolist())

    def test_refusals(self):
        inputs, bkg, five, two, rows, _, _ = self.both(1)
        with self.assertRaisesRegex(ValueError, "not five"):
            PR.used_rows({**inputs, "edges": EDGES[:2]}, bkg, (0, 1))
        for bad in (five, {**two, "obs_counts": two["obs_counts"] * 2}, {**two, "tmpl_w": two["tmpl_w"][1:]}):
            with self.assertRaisesRegex(ValueError, "not the rows"):
                PR.replica(bad, 1, rows)


class TheCheckOnFiles(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        inputs, bkg = files()
        inputs["MCgen"][np.flatnonzero(inputs["pass_truth"])[:7], 3] = -9999.0
        w = np.where(inputs["pass_truth"], inputs["w_truth"], 0)
        inputs["denom_nd"] = np.histogramdd(inputs["MCgen"], bins=EDGES, weights=w)[0]
        edges = inputs.pop("edges")
        for k in ("MCgen", "MCreco", "measured"):
            inputs[k] = inputs[k].astype(np.float32)
        np.savez(self.d / "e.npz", **inputs, measured_weights=np.ones(2000), nedges=5, axes=np.array(["eavail", "q3", "W"]), **{f"edges_{i}": e for i, e in enumerate(edges)})
        self.e = hashlib.sha256((self.d / "e.npz").read_bytes()).hexdigest()
        np.savez(self.d / "b.npz", bkg_reco=bkg["bkg_reco"].astype(np.float32), bkg_w=bkg["bkg_w"], bkg_nd=np.zeros(1), meta=np.array(json.dumps({"npz_sha256": self.e})))
        self.b = hashlib.sha256((self.d / "b.npz").read_bytes()).hexdigest()

    def check(self, *more, e=None):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = CHECK.main([str(self.d / "e.npz"), e or self.e, str(self.d / "b.npz"), self.b, *more])
        return code, out.getvalue().splitlines()

    def test_same_weights(self):
        code, lines = self.check()
        self.assertEqual((code, len(lines), lines[-1]), (0, 5, "SAME WEIGHTS"))
        for line in lines[:-1]:
            r = json.loads(line)
            for k in ("data", "background"):
                self.assertEqual(r[k]["different"], 0)
                self.assertGreater(min(r[k]["compared"], r[k]["only_in_two_variables"], r[k]["different_with_the_seed_alone"]), 10)
            self.assertEqual((r["simulation"]["compared"], r["simulation"]["different"]), (3000, 0))
            self.assertGreaterEqual(r["simulation"]["without_true_q3_or_W"], 7)

    def test_without_the_background(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = CHECK.main([str(self.d / "e.npz"), self.e, "-", "-", "3"])
        r, full = json.loads(out.getvalue().splitlines()[0]), json.loads(self.check("3")[1][0])
        self.assertEqual((code, r["background"]["compared"], r["data"], r["simulation"]), (0, 0, full["data"], full["simulation"]))

    def test_faults_are_noticed(self):
        """The data's numbers moved by one event, and another number for one simulated event."""
        keep = PR.numbers

        def shifted(b, rows, n):
            out = keep(b, rows, n)
            i = np.flatnonzero(rows["data"]["five"])
            out["data"][i] = np.roll(out["data"][i], 1)
            return out

        def one_simulated(b, rows, n):
            out = keep(b, rows, n)
            out["simulation"][5] += 1
            return out
        for fault, where in ((shifted, "data"), (one_simulated, "simulation")):
            PR.numbers = fault
            try:
                code, lines = self.check("3")
            finally:
                PR.numbers = keep
            self.assertEqual((code, lines[-1]), (1, "DIFFERENT WEIGHTS"))
            self.assertGreater(json.loads(lines[0])[where]["different"], 0)
            self.assertEqual(json.loads(lines[0])["background"]["different"], 0)
        with self.assertRaisesRegex(SystemExit, "not the expected"):
            self.check(e="0" * 64)


if __name__ == "__main__":
    unittest.main()
