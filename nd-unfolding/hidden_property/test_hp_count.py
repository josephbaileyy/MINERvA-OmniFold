"""Tests of hp_count.py with made-up events."""
import unittest

import numpy as np

import hp_cost as C
import hp_count as H

EDGES = [np.array(e, float) for e in (
    [0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],
    [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
    [0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100], [0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100], [0, 1.1, 1.4, 1.8, 2.2, 3.0, 100])]
MASS = {2212: H.M_P, 2112: H.M_N, 211: H.M_PI, 111: H.M_PI0, 22: 0.0, 321: 493.677, 3122: 1115.683, 13: 105.658, 221: 547.862}


def particle(code, ke, theta=0.0, phi=0.0):
    """(code, energy, px, py, pz) with this kinetic energy, at theta degrees to z."""
    m = MASS.get(abs(code), 0.0)
    p, t = np.sqrt((ke + m) ** 2 - m * m), np.radians(theta)
    return code, ke + m, p * np.sin(t) * np.cos(phi), p * np.sin(t) * np.sin(phi), p * np.cos(t)


def events(*lists):
    rows = [(i, *q) for i, one in enumerate(lists) for q in one]
    a = np.array(rows, float).reshape(-1, 6)
    return H.listed(a[:, 0].astype(int), a[:, 1].astype(int), a[:, 2:], len(lists))


def klass(name, *particles, **k):
    return int(H.classes(events(particles)[0], **k)[name][0])


class List(unittest.TestCase):
    def test_the_12_with_the_most_energy_without_muon_and_neutrinos(self):
        P, n = events([particle(13, 5000), particle(14, 9000), *(particle(22, 10 + i) for i in range(14))], [], [particle(2212, 50)])
        self.assertEqual(n.tolist(), [14, 0, 1])
        np.testing.assert_allclose(P[0, :, 0], np.arange(23, 11, -1), rtol=1e-6)
        self.assertFalse(P[1].any())
        self.assertEqual((P[2, 0, 4], np.count_nonzero(P[2, :, 0])), (2212, 1))

    def test_equal_energies_keep_the_files_order(self):
        """The same rule as dump_pointcloud_inputs._pad_tokens, checked on random events with many equal energies."""
        rng = np.random.default_rng(1)
        for _ in range(200):
            n = rng.integers(0, 20)
            E, code = rng.integers(1, 6, n).astype(float), rng.choice([22, 2212, 211], n)
            p = rng.normal(size=(n, 3))
            arr = np.column_stack([E, p, code]).astype(np.float32)
            want = np.zeros((12, 5), np.float32)
            top = arr[np.argsort(-arr[:, 0], kind="stable")][:12]
            want[:len(top)] = top
            np.testing.assert_array_equal(H.listed(np.zeros(n, int), code, np.column_stack([E, p]), 1)[0][0], want)

    def test_refusals(self):
        for a in (([0, 1], [22], [[1, 0, 0, 1]], 2), ([2], [22], [[1, 0, 0, 1]], 2), ([0], [22], [[np.nan, 0, 0, 1]], 1)):
            with self.assertRaises(C.Refused):
                H.listed(*a)


class Classes(unittest.TestCase):
    def test_main(self):
        p, pi = particle(2212, 101), particle(-211, 1)
        for n_p in range(6):
            for n_pi in range(4):
                got = klass("main", *[p] * n_p, *[pi] * n_pi, particle(2212, 99), particle(2112, 500))
                self.assertEqual(got, 4 * min(n_pi, 2) + min(n_p, 3))

    def test_strange(self):
        for code in (321, -321, 311, 130, 310, 3122, 3112, 3212, 3222, 3312, 3334, -3122, 313):
            self.assertEqual(klass("main", particle(code, 300), particle(2212, 300)), 12, code)
        for code in (22, 111, 221, 331, 333, 113, 213, 223, 2212, 2112, 211, 2224, 11, 1000060120, 1000030060, 2000000101):
            self.assertNotEqual(klass("main", particle(code, 300)), 12, code)

    def test_single_properties(self):
        self.assertEqual([klass("pion_energy", *x) for x in ([], [particle(211, 199)], [particle(211, 201)], [particle(211, 50), particle(-211, 300)])], [0, 1, 2, 2])
        self.assertEqual([klass("neutrons", *[particle(2112, 51)] * n, particle(2112, 49)) for n in range(4)], [0, 1, 2, 2])
        self.assertEqual([klass("proton_angle", particle(2212, 300, t), particle(2212, 200, 5)) for t in (10, 29, 31, 59, 61, 170)], [1, 1, 2, 2, 3, 3])
        self.assertEqual([klass("proton_angle", *x) for x in ([], [particle(2212, 99, 45)])], [0, 0])

    def test_the_angle_is_to_the_neutrino(self):
        t = np.radians(3.37)
        beam = (0, -np.sin(t), np.cos(t))
        up, down = particle(2212, 300, 28, np.pi / 2), particle(2212, 300, 32, -np.pi / 2)
        self.assertEqual((klass("proton_angle", up), klass("proton_angle", up, beam=beam)), (1, 2))
        self.assertEqual((klass("proton_angle", down), klass("proton_angle", down, beam=beam)), (2, 1))

    def test_the_beam_is_measured(self):
        """Made-up events with a muon at every azimuth, in a frame turned by 3.37 degrees."""
        rng = np.random.default_rng(8)
        n, t = 100_000, np.radians(3.37)
        phi, pt = rng.uniform(0, 2 * np.pi, n), rng.exponential(400, n)
        q = np.column_stack([-pt * np.cos(phi), -pt * np.sin(phi), rng.exponential(1500, n)])
        turn = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
        P = np.zeros((n, 12, 5))
        P[:, 0, 1:4], P[:, 1, 1:4] = 0.3 * q @ turn.T, 0.7 * q @ turn.T
        got = H.beam_direction(P, rng.random(n))
        self.assertLess(np.degrees(np.arccos(got @ turn @ [0, 0, 1])), 0.1)

    def test_neutral_pions_as_two_photons(self):
        for ke in (0.0, 50.0, 400.0, 3000.0):       # the decay of one with this energy, at an angle in its own frame
            g, m = 1 + ke / H.M_PI0, H.M_PI0
            b = np.sqrt(1 - 1 / g**2)
            two = []
            for s in (1, -1):
                x, z = s * m / 2 * np.sin(1.0), s * m / 2 * np.cos(1.0)
                two.append((22, g * (m / 2 + b * z), x, 0.0, g * (z + b * m / 2)))
            self.assertEqual(klass("neutral_pions", *two, particle(2212, 300)), 1)
            self.assertEqual(klass("neutral_pions", two[0]), 0)
        self.assertEqual(klass("neutral_pions", particle(111, 20)), 1)
        self.assertEqual(klass("neutral_pions", particle(22, 300, 10), particle(22, 300, 12)), 0)

    def test_available_energy(self):
        P, _ = events([particle(2212, 100), particle(2112, 70), particle(211, 80), particle(-211, 20), particle(111, 10), particle(22, 5), particle(321, 40)])
        self.assertAlmostEqual(H.available_energy(P, 139.57)[0], 100 + 80 + 20 + 10 + H.M_PI0 + 5, places=3)
        self.assertAlmostEqual((H.available_energy(P, 135.0) - H.available_energy(P, 139.57))[0], 2 * 4.57, places=3)


class Match(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(2)
        self.a = rng.random((1000, 3)).astype(np.float32)
        self.order = rng.permutation(1000)

    def test_a_shuffled_file_with_others_and_doubles(self):
        b = np.concatenate([self.a[self.order], np.random.default_rng(3).random((500, 3)).astype(np.float32) + 2, self.a[:3]])
        mine = np.concatenate([self.a, self.a[10:12]])
        row = H.match(H.keys(*mine.T), H.keys(*b.T))
        lost = {0, 1, 2, 10, 11, 1000, 1001}         # twice in the other file, or twice in this one
        self.assertEqual(set(np.flatnonzero(row < 0)), lost)
        ok = row >= 0
        np.testing.assert_array_equal(b[row[ok]], mine[ok])

    def test_one_last_bit(self):
        b = self.a.copy()
        b[5, 2] = np.nextafter(b[5, 2], np.float32(9))
        row = H.match(H.keys(*self.a.T), H.keys(*b.T))
        self.assertEqual(np.flatnonzero(row < 0).tolist(), [5])
        with self.assertRaises(C.Refused):
            H.keys(*self.a.astype(float).T)

    def make(self, n=3000):
        rng = np.random.default_rng(4)
        P, k = events(*[[particle(rng.choice([2212, 2112, 211, -211, 111, 22]), rng.exponential(300)) for _ in range(rng.integers(0, 16))] for _ in range(n)])
        full = k > 12
        self.cut = int(full.sum())
        a, b = H.available_energy(P, 135.0), H.available_energy(P, 139.57)
        a[full] += 77                                 # what the list lost: these events aren't checked
        return P, (a / 1000).astype(np.float32), (b / 1000).astype(np.float32), int((k < 12).sum())

    def test_the_controls(self):
        P, a, b, n = self.make()
        r = H.controls([H.check_match(P[i], a[i], b[i]) for i in np.array_split(np.arange(len(P)), 4)])
        self.assertEqual({k: r[k] for k in ("match", "list", "full_list")}, H.check_match(P, a, b))
        full = int((P[:, -1, 4] != 0).sum())
        self.assertEqual(r["full_list"]["events"], full)
        self.assertEqual(r["full_list"]["failed"], self.cut)      # 77 MeV more where the list lost something: no multiple of 4.57
        c = b.astype(float)
        c[P[:, -1, 4] != 0] = (a - H.available_energy(P, 135.0) / 1000 + H.available_energy(P, 139.57) / 1000 - 3 * 0.00457)[P[:, -1, 4] != 0]
        self.assertEqual(H.check_match(P, a, c.astype(np.float32))["full_list"]["failed"], 0)
        self.assertEqual((r["match"], r["list"], r["pass"]), ({"events": n, "failed": 0}, {"events": n, "failed": 0}, True))
        self.assertFalse(H.controls([H.check_match(P[:0], a[:0], b[:0])])["pass"])      # no event is no pass

    def test_the_controls_can_fail(self):
        P, a, b, n = self.make()
        i = int(np.flatnonzero((P[:, -1, 0] == 0) & (P[:, 0, 4] == 2212))[7])
        self.assertFalse(H.check_match(P, a, np.where(np.arange(len(b)) == i, b + np.float32(1e-4), b))["match"]["failed"] == 0)
        r = H.controls([H.check_match(P, a, np.roll(b, 1))])
        self.assertFalse(r["pass"])                            # every event with a wrong partner
        self.assertGreater(r["match"]["failed"], 0.9 * n)
        Q = P.copy()
        Q[i, 0, 0] += 3
        self.assertFalse(H.controls([H.check_match(Q, a, b)])["pass"])
        self.assertFalse(H.controls([H.check_match(P, b, b)])["pass"])                  # a file that is already at 139.57 MeV


class Fine(unittest.TestCase):
    def points(self, n=40000):
        rng = np.random.default_rng(5)
        return np.column_stack([rng.uniform(e[0] - 0.05, min(e[-1], 3 * e[-2]) * 1.02, n) for e in EDGES])

    def test_against_histogramdd(self):
        x = self.points()
        x[0] = [e[-1] for e in EDGES]
        x[1] = [e[0] for e in EDGES]
        for axis in (None, *H.AXES):
            edges, old = H.halved(EDGES, axis)
            f = H.fine(x, edges)
            shape = [len(e) - 1 for e in edges]
            want = np.histogramdd(x, bins=edges)[0].ravel()
            np.testing.assert_array_equal(np.bincount(f[f >= 0], minlength=int(np.prod(shape))), want)
            f0 = H.fine(x, EDGES)
            np.testing.assert_array_equal(f0 >= 0, f >= 0)
            np.testing.assert_array_equal(old[f[f >= 0]], f0[f0 >= 0])        # each new cell lies in its old one
            self.assertEqual(len(old), 65856 * (1 if axis is None else 2))

    def test_the_open_bins(self):
        for axis, at in (("eavail", 6), ("q3", 4), ("W", 4), ("pz", 50)):
            e = H.halved(EDGES, axis)[0][H.AXES.index(axis)]
            self.assertEqual(e[-2], at)
            self.assertTrue(np.all(np.diff(e) > 0))

    def test_units(self):
        flux = np.arange(1.0, 15)
        cell = np.arange(65856) % 17 - 1
        comp = np.full(65856, 0.5)
        comp[3] = 0
        c, u = H.cells_and_units(H.halved(EDGES, "W")[1], cell, flux, comp)
        self.assertEqual((len(c), u[0], u[6], u[7], u[-1]), (131712, 2.0, 0.0, 0.0, 2 / 14))
        np.testing.assert_array_equal(c[::2], cell)


class Tables(unittest.TestCase):
    def test_parts_add_up_and_the_unmatched_are_kept(self):
        rng = np.random.default_rng(6)
        n = 5000
        cell, k, w = rng.integers(-1, 8, n), rng.integers(0, 13, n), rng.random(n)
        det, ok = rng.random(n) < 0.6, rng.random(n) < 0.95
        one, two = H.Simulation(8, 13), H.Simulation(8, 13)
        one.add(cell, k, w, det, ok)
        for part in np.array_split(np.arange(n), 7):
            two.add(cell[part], np.where(ok, k, 99)[part], w[part], det[part], ok[part])      # an unmatched event's class is never read
        for a, b in ((one.det, two.det), (one.miss, two.miss)):
            for x in ("n", "w", "w2"):
                np.testing.assert_allclose(a[x], b[x], rtol=1e-12)
        np.testing.assert_allclose(one.unmatched, two.unmatched, rtol=1e-12)
        self.assertAlmostEqual(one.det["w"].sum() + one.miss["w"].sum() + one.unmatched.sum(), w[cell >= 0].sum())
        for i, which in enumerate((det, ~det)):
            self.assertAlmostEqual(one.unmatched[:, i].sum(), w[(cell >= 0) & ~ok & which].sum())

    def test_from_events_to_a_known_cost(self):
        """10% of the simulated and 20% of the generated events have two protons and are never detected (the plan's control)."""
        n = 16000
        cell = np.arange(n) % 16
        rare = (np.arange(n) // 16) % 10 == 0
        det = ~rare & ((np.arange(n) // 160) % 2 == 0)
        s = H.Simulation(16, 13)
        s.add(cell, np.where(rare, 2, 0), np.ones(n), det, np.ones(n, bool))
        g = H.generator_table(cell, np.where((np.arange(n) // 16) % 5 == 0, 2, 0), np.ones(n), 16, 13)
        r = C.costs(s.det, s.miss, g, s.unmatched, np.ones(16), np.arange(16))
        # detected: 0.45 of the weight, mean weight 0.8 / 0.9; missed: 0.55, summed weight 1 - 0.45 x 0.8 / 0.9 = 0.6
        np.testing.assert_allclose(r["cost"], 100 * (0.8 / 0.9 * 0.55 - 0.6), rtol=1e-9)
        same = C.costs(s.det, s.miss, {k: s.det[k] + s.miss[k] for k in s.det}, s.unmatched, np.ones(16), np.arange(16))
        self.assertLess(np.abs(same["cost"]).max(), 1e-12)

    def test_the_unmatched_make_a_cell_undecided(self):
        n = 16000
        cell, ok = np.arange(n) % 16, (np.arange(n) // 16) % 50 > 0
        s = H.Simulation(16, 13)
        s.add(cell, np.zeros(n, int), np.ones(n), np.arange(n) // 16 % 2 == 0, ok)
        g = H.generator_table(cell, np.zeros(n, int), np.ones(n), 16, 13)
        r = C.costs(s.det, s.miss, g, s.unmatched, np.ones(16), np.arange(16))
        self.assertGreater(r["lost_unmatched"].min(), 2)
        self.assertEqual(C.outcome(r)[0], "can't tell")
        self.assertEqual(H.used_up(r)["cells"], {"lost_fine_cells": 0, "lost_classes": 0, "lost_unmatched": 16, "lost_not_simulated": 0})

    def test_what_the_report_adds(self):
        z = np.zeros(16)
        r = {"cost": z.copy(), "half": z + 0.1, "lost_fine_cells": z + 0.5, "lost_classes": z + 0.2, "lost_unmatched": z.copy(), "lost_not_simulated": z.copy()}
        r["lost_classes"][:3], r["lost_fine_cells"][3], r["half"][4], r["cost"][5] = 0.9, 2, 3, 9
        r["lost"] = sum(r[k] for k in r if k.startswith("lost_"))
        u = H.used_up(r)
        self.assertEqual(u["by_cell"], ["lost_classes"] * 3 + ["lost_fine_cells"] + [None] * 12)
        self.assertEqual(u["error_bar_alone"], 1)

    def test_nothing_detected(self):
        det, miss = ({"w": np.zeros((32, 13))} for _ in range(2))
        det["w"][:16, 0], miss["w"][:, 1] = 3, 1
        u = np.zeros((32, 2))
        np.testing.assert_allclose(H.nothing_detected(det, miss, u, np.ones(32), np.arange(32) % 16), 20)
        u[16:, 1] = 1
        u[31, 0] = 1
        np.testing.assert_allclose(H.nothing_detected(det, miss, u, np.ones(32), np.arange(32) % 16), [100 / 3] * 15 + [0])


if __name__ == "__main__":
    unittest.main(verbosity=1)
