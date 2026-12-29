"""Tests of hp_cost.py on made-up tables with known answers. python3 -B test_hp_cost.py"""
import unittest

import numpy as np

import hp_cost as H

CELL16 = np.arange(16)


def tab(n, w=None, w2=None):
    n = np.asarray(n, float)
    w = n if w is None else np.asarray(w, float)
    return {"n": n, "w": w, "w2": w if w2 is None else w2}


def same(rows):
    """The same fine cell sixteen times, one for each reporting cell."""
    return tab(np.tile(np.asarray(rows, float), (16, 1)))


def row(**k):
    x = np.zeros(13)
    for name, v in k.items():
        x[int(name[1:])] = v
    return x


def cost(det, miss, gen, unit=None, unmatched=None, cell=CELL16):
    F = len(cell)
    return H.costs(det, miss, gen, np.zeros((F, 2)) if unmatched is None else unmatched, np.ones(F) if unit is None else unit, cell)


class Tables(unittest.TestCase):
    def test_a_table_counts_and_adds(self):
        t = H.table([0, 0, 1], [2, 2, 12], [1.0, 3.0, 0.5], 2)
        self.assertEqual((t["n"][0, 2], t["w"][0, 2], t["w2"][0, 2], t["w"][1, 12], t["n"].sum()), (2, 4, 10, 0.5, 3))
        for bad in (([2], [0], [1.0]), ([0], [13], [1.0]), ([-1], [0], [1.0]), ([0], [0], [-1.0]), ([0], [0], [np.nan]), ([0, 1], [0], [1.0])):
            with self.assertRaises(H.Refused):
                H.table(*bad, 2)


class Joining(unittest.TestCase):
    def g(self, **k):
        return H.groups(row(**k)).tolist()

    def test_large_classes_stay_apart(self):
        self.assertEqual(H.groups(np.full(13, 20.0)).tolist(), list(range(13)))

    def test_a_small_class_joins_the_one_with_a_proton_fewer(self):
        self.assertEqual(self.g(c0=50, c1=50, c2=50, c3=19)[:4], [0, 1, 2, 2])
        self.assertEqual(self.g(c4=50, c5=5, c6=50, c7=50)[4:8], [4, 4, 6, 7])

    def test_no_protons_joins_one_proton(self):
        self.assertEqual(self.g(c4=5, c5=50, c6=50, c7=50)[4:8], [4, 4, 6, 7])

    def test_joining_goes_on_only_until_there_are_enough(self):
        self.assertEqual(self.g(c0=50, c1=30, c2=5, c3=5)[:4], [0, 1, 1, 1])
        self.assertEqual(self.g(c0=50, c1=30, c2=5, c3=15)[:4], [0, 1, 2, 2])
        self.assertEqual(self.g(c0=5, c1=5, c2=50, c3=50)[:4], [0, 0, 0, 3])

    def test_a_pion_group_that_is_too_small_is_left_out(self):
        self.assertEqual(self.g(c8=5, c9=5, c0=100)[8:12], [-1] * 4)
        self.assertEqual(self.g(c8=10, c9=10, c0=100)[8:12], [8, 8, -1, -1])

    def test_strange_is_never_joined_and_an_empty_class_neither(self):
        g = self.g(c0=100, c12=19)
        self.assertEqual((g[12], g[1]), (-1, -1))
        self.assertEqual(self.g(c0=100, c2=19)[:4], [0, -1, 0, -1])      # its neighbour is empty: the next one


class Cost(unittest.TestCase):
    det, miss = same(row(c0=900, c5=100)), same(row(c0=500, c5=500))

    def test_the_simulations_own_shares_cost_nothing(self):
        rng = np.random.default_rng(1)
        d, m = (tab(rng.integers(1, 90, (16, 13)), rng.random((16, 13)) * 50) for _ in range(2))
        r = cost(d, m, tab(d["n"] + m["n"], 3.7 * (d["w"] + m["w"])))
        self.assertLess(np.abs(r["cost"]).max(), 1e-12)

    def test_a_known_cost(self):
        r = cost(self.det, self.miss, same(row(c0=1000, c5=1000)))
        # shares 0.7 and 0.3 become 0.5 and 0.5: weights 5/7 and 5/3; detected mean 0.9*5/7+0.1*5/3, missed 0.5*(5/7+5/3)
        want = 100 * 1000 * ((0.9 * 5 / 7 + 0.1 * 5 / 3) - 0.5 * (5 / 7 + 5 / 3)) / 2000
        np.testing.assert_allclose(r["cost"], want, rtol=1e-12)
        self.assertEqual(r["lost"].max(), 0)

    def test_a_class_that_is_never_detected(self):
        r = cost(same(row(c0=1000)), same(row(c0=800, c1=200)), same(row(c0=8000, c1=2000)))   # 10% simulated, 20% generated
        w0, w1 = 0.8 / 0.9, 2.0
        np.testing.assert_allclose(r["cost"], 100 * 1000 * (w0 - (0.8 * w0 + 0.2 * w1)) / 2000, rtol=1e-12)
        self.assertEqual(H.outcome(r)[0], "fails")

    def test_units_weigh_fine_cells(self):
        det, miss, gen = (tab(np.vstack([t["n"], t["n"]])) for t in (self.det, self.miss, same(row(c0=1000, c5=1000))))
        gen["n"][16:] = gen["w"][16:] = gen["w2"][16:] = 0
        gen["n"][16:, 0] = 1400
        gen["n"][16:, 5] = 600
        gen["w"], gen["w2"] = gen["n"], gen["n"]      # the second half costs nothing
        cell = np.r_[CELL16, CELL16]
        one = cost(self.det, self.miss, same(row(c0=1000, c5=1000)))["cost"]
        np.testing.assert_allclose(cost(det, miss, gen, np.r_[np.full(16, 3.0), np.ones(16)], cell=cell)["cost"], 0.75 * one, rtol=1e-12)

    def test_the_error_bar_covers(self):
        """The simulation and the generator fluctuate around a known cost, thin classes included."""
        rng = np.random.default_rng(7)
        d0, m0, g0 = row(c0=400, c1=60, c5=30), row(c0=200, c1=60, c5=15), row(c0=500, c1=200, c5=100)
        want = cost(same(d0), same(m0), same(g0))["cost"][0]
        far = []
        for _ in range(60):
            p = [tab(rng.poisson(np.tile(x, (16, 1)))) for x in (d0, m0, g0)]
            r = cost(*p)
            far.append((r["cost"] - want) / (r["half"] / H.Z))
        far = np.concatenate(far)
        self.assertLess(abs(far.mean()), 0.15)
        self.assertTrue(0.9 < far.std() < 1.1, far.std())

    def test_weights_enter_the_error_bar(self):
        a = cost(self.det, self.miss, same(row(c0=1000, c5=1000)))["half"]
        heavy = {k: tab(t["n"], 2 * t["n"], 4 * t["n"]) for k, t in (("d", self.det), ("m", self.miss))}
        np.testing.assert_allclose(cost(heavy["d"], heavy["m"], same(row(c0=1000, c5=1000)))["half"], a, rtol=1e-12)
        spread = {k: tab(t["n"], t["n"], 2 * t["n"]) for k, t in (("d", self.det), ("m", self.miss))}
        self.assertGreater(cost(spread["d"], spread["m"], same(row(c0=1000, c5=1000)))["half"][0], a[0])

    def test_a_class_without_generator_events_has_an_error(self):
        r = cost(self.det, self.miss, same(row(c0=2000)))
        self.assertTrue(np.all(r["half"] > 0))
        self.assertEqual(H.one_event(np.array([4.0, 0]), np.array([8.0, 0]), np.array([16.0, 0])).tolist(), [16, 4])


class Lost(unittest.TestCase):
    det, miss, gen = same(row(c0=900, c5=100)), same(row(c0=500, c5=500)), same(row(c0=700, c5=300))

    def test_too_few_detected_or_generated_events(self):
        for det, gen in ((same(row(c0=19)), self.gen), (self.det, same(row(c0=19)))):
            r = cost(det, self.miss, gen)
            D = det["w"][0].sum()
            np.testing.assert_allclose(r["lost_fine_cells"], 100 * (1000 + D) / D)      # whole weight over detected fraction
            self.assertEqual((r["cost"].any(), set(H.outcome(r)[1])), (False, {"can't tell"}))
        self.assertEqual(cost(same(row(c0=20)), self.miss, same(row(c0=20)))["lost_fine_cells"].max(), 0)

    def test_nothing_detected(self):
        x = cost(same(row()), self.miss, self.gen)
        np.testing.assert_allclose(x["lost_fine_cells"], 100)
        self.assertEqual(H.outcome(x)[0], "can't tell")

    def test_nineteen_generator_events_in_a_class_that_is_never_detected(self):
        """review's example: 1% is missed, the cost is the whole fine cell."""
        x = cost(same(row(c0=9900)), same(row(c1=100)), same(row(c1=19)))
        self.assertGreaterEqual(x["lost_fine_cells"][0], 100)

    def test_a_small_class_that_is_never_detected(self):
        """review's case A: 15 events, 0.05% of the simulation, 3% of the generator."""
        def r(n):
            return cost(tab(np.tile(row(c0=5000, c1=0), (16, 1))), tab(np.tile(row(c0=5000, c1=n), (16, 1)), np.tile(row(c0=5000, c1=5), (16, 1))), same(row(c0=9700, c1=300)))
        np.testing.assert_allclose(r(25)["cost"], -2.95, atol=0.01)   # with 25 events it is used
        x = r(15)
        self.assertEqual(H.outcome(x)[0], "can't tell")
        np.testing.assert_allclose(x["lost_classes"], 100 * 0.03 * 10005 / 5000)

    def test_two_tiny_classes_dont_hide_the_large_ones(self):
        """review's case B: the two large classes are detected very differently."""
        x = cost(same(row(c0=5, c1=5, c2=900, c3=100)), same(row(c2=100, c3=900)), same(row(c2=700, c3=1300)))
        self.assertEqual(H.outcome(x)[0], "fails")

    def test_the_generator_only_where_nothing_can_be_used(self):
        """review's case C."""
        x = cost(same(row(c0=900, c8=1)), same(row(c0=900)), same(row(c8=1000)))
        self.assertEqual(H.outcome(x)[0], "can't tell")
        np.testing.assert_allclose(x["lost_fine_cells"], 100 * 1801 / 901)

    def test_nothing_hidden_is_larger_than_what_is_counted(self):
        """Random fine cells with many thin classes. The cost with every class apart is known here; the one with joined and
        left-out classes may differ from it by no more than what is counted as not fully used."""
        rng = np.random.default_rng(3)
        apart, worst, seen = np.arange(13), 0.0, 0
        for _ in range(4000):
            n = np.where(rng.random(13) < 0.5, rng.integers(1, 20, 13), rng.integers(20, 3000, 13)).astype(float)
            s = n * rng.uniform(0.2, 2, 13) * rng.choice([0.01, 1], 13)
            e = rng.choice([0, 0.05, 0.5, 0.95, 1], 13)
            g = rng.dirichlet(np.full(13, 0.3)) * 5000
            one = lambda x: {"n": np.array([x[0]]), "w": np.array([x[1]]), "w2": np.array([x[1]])}  # noqa: E731
            d, m, q = one((n * (e > 0), s * e)), one((n * (e == 0), s * (1 - e))), one((g + 1, g))
            if (s * e).sum() == 0:
                continue
            true = H.fine_cost(d, m, q, 0, apart)[0]
            group = H.groups(n)
            r = H.fine_cost(d, m, q, 0, group)
            if r is None:
                continue
            most = H.whole(s, (s * e).sum(), group, r[0]) * H.hidden(s / s.sum(), g / g.sum(), group, n)[0]
            seen += len(set(group.tolist())) < 13
            self.assertLessEqual(abs(r[0] - true), most * (1 + 1e-9) + 1e-9)
            worst = max(worst, abs(r[0] - true) / most if most else 0)
        self.assertGreater(seen, 3000)
        self.assertGreater(worst, 0.5)      # and the limit isn't far too wide

    def test_a_left_out_class_beside_a_large_cost(self):
        """review's second finding: few classes, the thin ones left out, all kinds of detected fractions."""
        rng = np.random.default_rng(5)
        worst, old = 0.0, 0
        for _ in range(12000):
            n = np.zeros(13)
            n[0], n[1], n[4 + rng.integers(0, 4)], n[12] = 2000, rng.integers(20, 3000), rng.integers(1, 20), rng.integers(1, 20)
            e = rng.choice([0, 0.02, 0.1, 0.3, 0.5, 0.9, 1], 13)
            g = np.where(n > 0, rng.dirichlet(np.full(13, 0.3)), 0) + 1e-12 * (n > 0)
            if not (n * e).sum() > 0:
                continue
            one = lambda x, w: {"n": np.array([x]), "w": np.array([w]), "w2": np.array([w])}  # noqa: E731
            d, m, q = one(n * (e > 0), n * e), one(n * (e < 1), n * (1 - e)), one(np.ones(13), 1e6 * g)
            group, s = H.groups(n), g / g.sum()
            r = H.fine_cost(d, m, q, 0, group)
            if r is None:
                continue
            gap = abs(H.fine_cost(d, m, q, 0, np.where(n > 0, np.arange(13), -1))[0] - r[0])
            most = H.whole(n, (n * e).sum(), group, r[0]) * H.hidden(n / n.sum(), s, group, n)[0]
            self.assertLessEqual(gap, most * (1 + 1e-9))
            worst = max(worst, gap / most)
            old += gap > n.sum() ** 2 / (n * e).sum() * np.maximum(n / n.sum(), s)[(group < 0) & (n > 0)].sum() * (1 + 1e-9)
        self.assertGreater(old, 0)          # the first form of the rule fails here
        self.assertGreater(worst, 0.9)

    def test_unmatched_events(self):
        """Known by hand: 30 of 2030, 1015 of them detected; the generator has at most 0.7 / (1400 / 2030) = 1.015 of a class."""
        x = cost(self.det, self.miss, self.gen, unmatched=np.tile([15.0, 15.0], (16, 1)))
        self.assertAlmostEqual(x["cost"][0], 0, places=9)
        np.testing.assert_allclose(x["lost_unmatched"], 100 * 30 / 1015 * (0.7 / (1400 / 2030) + 1))

    def test_reviews_example_of_few_unmatched_events(self):
        """0.005% without a match, all from a class that the generator has far more often: more is hidden than their share x U."""
        full = same(row(c0=99000, c1=30)), same(row(c0=960, c1=10))
        gen = same(row(c0=9000, c1=1000))
        true = cost(*full, gen)["cost"][0]
        x = cost(same(row(c0=99000, c1=25)), full[1], gen, unmatched=np.tile([5.0, 0.0], (16, 1)))
        gap = abs(true - x["cost"][0])
        self.assertGreater(gap, 50 * 0.005)
        self.assertLessEqual(gap, x["lost_unmatched"][0])

    def test_a_fine_cell_with_only_unmatched_events_counts_whole(self):
        cell = np.r_[CELL16, CELL16]
        z = np.zeros((16, 13))
        two = lambda t: tab(np.vstack([t["w"], z]))  # noqa: E731
        u = np.zeros((32, 2))
        u[16:] = [30.0, 70.0]
        x = cost(two(self.det), two(self.miss), two(self.gen), unmatched=u, cell=cell)
        np.testing.assert_allclose(x["lost_fine_cells"], 100 * (100**2 / 30) / 2100)
        u[16:] = [0.0, 100.0]
        np.testing.assert_allclose(cost(two(self.det), two(self.miss), two(self.gen), unmatched=u, cell=cell)["lost_fine_cells"], 100 * 100 / 2100)

    def test_unmatched_joined_and_left_out_classes_together(self):
        """Random fine cells with thin and thick classes and unmatched events, evenly or from one class. The cost with every event
        in its own class is known here; what costs() gives may differ from it by no more than all it counts as not used."""
        rng = np.random.default_rng(11)
        worst, seen, old = 0.0, 0, 0
        for _ in range(500):                                      # sixteen fine cells at once
            n = np.zeros((16, 13))
            for i in range(16):
                k = rng.choice(13, rng.integers(2, 7), replace=False)
                n[i, k] = np.where(rng.random(len(k)) < 0.4, rng.integers(1, 25, len(k)), rng.integers(100, 20000, len(k)))
            e = np.where(rng.random((16, 13)) < 0.3, rng.choice([0, 1.0], (16, 13)), rng.beta(0.7, 0.7, (16, 13)))
            D = (n * e).round()
            M = n - D
            g = np.where(n > 0, rng.dirichlet(np.full(13, rng.choice([0.3, 1])), 16), 0) + 1e-9 * (n > 0)
            G = 1e5 * g / g.sum(1, keepdims=True)
            r = np.where(rng.random((2, 16, 13)) < 0.4, 10 ** rng.uniform(-4, -0.2, (2, 16, 13)), 0)
            ud, um = np.floor(D * r[0]), np.floor(M * r[1])
            x = cost(tab(D - ud), tab(M - um), {"n": np.full((16, 13), 1e4), "w": G, "w2": G}, unmatched=np.column_stack([ud.sum(1), um.sum(1)]))
            for i in np.flatnonzero((D.sum(1) > 0) & ((ud + um).sum(1) > 0)):
                one = lambda q: {k: v[i:i + 1] for k, v in tab(q).items()}  # noqa: E731, B023
                true = H.fine_cost(one(D), one(M), one(G), 0, np.where(n[i] > 0, np.arange(13), -1))[0] * 100 / n[i].sum()
                gap = abs(true - x["cost"][i])
                self.assertLessEqual(gap, x["lost"][i] * (1 + 1e-9) + 1e-9)
                seen += 1
                worst = max(worst, gap / x["lost"][i])
                old += gap > (x["lost_fine_cells"] + x["lost_classes"] + x["lost_not_simulated"])[i] + 100 * (ud + um)[i].sum() / D[i].sum()
        self.assertGreater(seen, 5000)
        self.assertGreater(old, 0)           # the first form, share x U, fails here
        self.assertGreater(worst, 0.5)

    def test_a_class_the_simulation_lacks(self):
        r = cost(self.det, self.miss, same(row(c0=700, c5=300, c9=250)))
        np.testing.assert_allclose(r["lost_not_simulated"], 100 * 0.2 * 2000 / 1000)
        np.testing.assert_allclose(r["cost"], 0, atol=1e-12)   # the others keep their shares among themselves

    def test_it_refuses_what_doesnt_fit(self):
        with self.assertRaises(H.Refused):
            cost(self.det, self.miss, self.gen, cell=np.r_[CELL16[:15], -1])
        with self.assertRaises(H.Refused):
            cost(self.det, self.miss, self.gen, unit=np.ones(3))


class Rule(unittest.TestCase):
    def r(self, c, h=0.1, lost=0.0):
        return {"cost": np.array(c, float), "half": np.full(16, h), "lost": np.full(16, lost)}

    def test_the_bar(self):
        self.assertAlmostEqual(H.Z, 3.36, 2)
        self.assertEqual([H.reading(*x) for x in ((0.9, 0.1, 0), (0.95, 0.1, 0), (-1.05, 0.1, 0), (-1.2, 0.1, 0), (0, 0, 1.01), (1.2, 0.1, 5), (0, 0, 1))],
                         ["within", "can't tell", "can't tell", "beyond", "can't tell", "beyond", "within"])

    def test_the_outcomes(self):
        z = [0.0] * 15
        self.assertEqual([H.outcome(self.r(z + [x]))[0] for x in (0.0, 0.95, 2.0)], ["holds", "can't tell", "fails"])
        self.assertEqual(H.outcome(self.r([0.95] * 15 + [2.0]))[0], "fails")

    def test_a_finer_grid_counts_only_if_it_moves_a_cell(self):
        base, a, b = self.r([0.1] * 16), self.r([0.3] * 16, 0.2), self.r([0.1] * 16)
        b["cost"][3], a["cost"][3], a["cost"][5], b["cost"][5] = -0.4, 0.4, 0.4, 0.36
        r = H.finest(base, {"pt": a, "W": b})
        self.assertEqual((r["from"][0], r["from"][3], r["from"][5]), ("base", "W", "pt"))
        self.assertEqual((r["cost"][0], r["cost"][3], r["cost"][5], r["half"][5], r["half"][3]), (0.1, -0.4, 0.4, 0.2, 0.1))
        self.assertEqual(base["cost"][3], 0.1)

    def test_the_missing_hydrogen(self):
        r = self.r([1.5, 1.5, 0.5] + [0.0] * 13)
        self.assertEqual(H.hydrogen(r, np.array([1.0, -1.0, 0.5] + [0.0] * 13))[:4], [True, False, False, False])

    def test_the_detected_fraction(self):
        d = H.detection(same(row(c0=900, c5=100, c7=1)), same(row(c0=100, c5=300, c7=1)), CELL16)
        self.assertAlmostEqual(d["mean_range"], 0.9 - 0.25)      # class 7 has two events: not used
        m = 1001 / 1402
        self.assertAlmostEqual(d["class_minus_mean"][0], 0.9 - m)
        self.assertIsNone(d["class_minus_mean"][7])


if __name__ == "__main__":
    unittest.main()
