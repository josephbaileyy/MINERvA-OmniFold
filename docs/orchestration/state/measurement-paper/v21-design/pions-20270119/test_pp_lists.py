"""Tests of pp_lists.py on made-up lists. python3 -B -m unittest test_pp_lists"""
import hashlib
import os
import tempfile
import unittest

import numpy as np

import pp_lists as P

GOOD = dict(pt=.5, pz=5., ea=.15, q3=.5, W=1.2, w=1., kind=1)
MU, P200, PIP, PI0 = (13, 5000.), (2212, P.M_P + 200), (211, 400.), (111, 300.)


def made(events, scale=1.):
    """events: [(particles, changes)]"""
    lists = [e[0] for e in events]
    c = [{**GOOD, **e[1]} for e in events]
    col = lambda k, t=np.float64: np.array([x[k] for x in c], t)
    return {"fs_pdg": np.array([p[0] for l in lists for p in l], np.int32), "fs_E": np.array([p[1] for l in lists for p in l], np.float64),
            "fs_offsets": np.cumsum([0] + [len(l) for l in lists]), "n_rows": np.int64(len(lists)), "g2_MC": col("pt"), "g2_MC_pz": col("pz"),
            "g2_MC_eavail": col("ea"), "g2_MC_q3": col("q3"), "g2_MC_W": col("W"), "w_truth_raw": col("w"), "pot_scale": np.float64(scale), "mc_intType": col("kind", np.int32)}


def table(events, scale=1.):
    t, *rest = P.one_file(made(events, scale))
    return dict(zip(P.ROWS, t)), rest


class Kinds(unittest.TestCase):
    def test_codes(self):
        want = {211: "pi+ pion", -211: "pi- pion", 111: "pi0 pion", 321: "meson", -321: "meson", 311: "meson", 130: "meson", 310: "meson", 221: "meson",
                3122: "heavy", 3222: "heavy", 3212: "heavy", -3122: "heavy", 4122: "heavy", 4222: "heavy", 13122: "heavy", 411: "meson",
                2212: "proton", 2112: "", -2212: "", 13: "", 14: "", 11: "", 2101: "", 1000060120: "", 2000000101: "", 1114: "", 501: ""}
        pdg = np.array(list(want))
        k = P.kinds(pdg, np.full(pdg.size, 5000.))
        for i, (code, names) in enumerate(want.items()):
            self.assertEqual({n for n in k if k[n][i]}, set(names.split()), code)

    def test_limits(self):
        k = P.kinds(np.array([22, 22, 2212, 2212]), np.array([10., 10.01, P.M_P + 110, P.M_P + 110.01]))
        self.assertEqual(k["photon"].tolist(), [False, True, False, False])
        self.assertEqual(k["proton"].tolist(), [False, False, False, True])

    def test_kept(self):
        pdg = np.array([13] + [2112] * 12 + [211, 211])
        energy = np.array([9e3] + list(range(500, 512)) + [499., 505.5])
        k = P.kept(pdg, energy, np.repeat([0, 2], [14, 1]), 3)
        self.assertEqual(np.flatnonzero(~k).tolist(), [0, 13])                 # the muon takes no place; 499 MeV is the thirteenth
        k = P.kept(np.full(13, 2112), np.full(13, 700.), np.zeros(13, int), 1)
        self.assertEqual(np.flatnonzero(~k).tolist(), [12])                     # equal energies: the first twelve


class OneFile(unittest.TestCase):
    def test_every_row_of_the_table(self):
        ev = [([MU, P200], {}), ([MU, PIP, P200], {"w": 2., "kind": 2}), ([MU, PI0], {"kind": 3}), ([MU, (-211, 300.)], {"kind": 4}),
              ([MU, (321, 700.)], {"kind": 2, "w": 3.}), ([MU, (3122, 1300.), (22, 50.)], {"kind": 3}), ([MU, (22, 11.)], {"kind": 8}), ([MU, (22, 9.)], {"kind": 7}),
              ([MU], {"kind": 4, "w": 5.}), ([MU, PIP, (321, 700.), (3122, 1300.), (22, 50.)], {"w": 7.})]
        t, (n, inside, empty) = table(ev, 2.)
        self.assertEqual((n, inside, empty), (10, 10, 0))
        want = {"events": 10, "weight": 46, "pion": 22, "pi+": 18, "pi-": 2, "pi0": 2, "proton": 6, "no_pion_events": 6, "no_pion": 24, "meson": 6, "heavy": 2,
                "photon": 4, "other": 10, "photon_only": 2, "qe": 2, "2p2h": 2, "absorbed": 18, "rest": 2, "pion_class_changed": 2, "proton_class_changed": 0}
        self.assertEqual({k: v[1] for k, v in t.items()}, want)
        self.assertTrue(all(v.sum() == v[1] for v in t.values()))

    def test_the_moved_eavail(self):
        """stored just above an edge: 4.57 MeV less for each charged pion, none for a neutral one"""
        for parts, stored, k in (([MU, PIP], .204, 1), ([MU, PI0], .204, 2), ([MU, PIP], .205, 2), ([MU, PIP, (-211, 200.)], .209, 1), ([MU, PIP], .001, None)):
            t, (_, inside, _) = table([(parts, {"ea": stored})])
            self.assertEqual((t["events"].tolist(), inside), (np.eye(7)[k].tolist() if k is not None else [0] * 7, int(k is not None)), (parts, stored))

    def test_the_grid(self):
        for change, there in (({}, 1), ({"pt": 4.5}, 1), ({"pt": 4.51}, 0), ({"pz": 1.4}, 0), ({"pz": 60.}, 1), ({"q3": np.nan}, 0), ({"W": np.nan}, 0), ({"q3": -9999.}, 0),
                              ({"W": 100.}, 1), ({"ea": 101.}, 0), ({"ea": 100.}, 1), ({"ea": -.01}, 0)):
            self.assertEqual(table([([MU, P200], change)])[1][1], there, change)

    def test_an_edge_in_single_precision(self):
        self.assertEqual(np.argmax(table([([MU], {"ea": np.nextafter(.4, 0)})])[0]["events"]), 3)      # .4 in single precision lies above the double edge
        self.assertEqual(np.argmax(table([([MU], {"ea": .8})])[0]["events"]), 4)
        self.assertEqual(np.argmax(table([([MU], {"ea": 1.5})])[0]["events"]), 5)            # exactly on an edge: the bin above it

    def test_other_definitions(self):
        slow = (2212, P.M_P + 105)
        many = [(2112, 2000. + i) for i in range(12)]
        t, _ = table([([MU, slow], {}), ([MU, PI0], {}), ([MU, PI0, PIP], {}), ([MU, *many, PIP, P200], {}), ([MU, *many[:10], PIP, P200], {}), ([MU, (14, 9e4), *many[:10], PIP, P200], {})])
        self.assertEqual((t["proton_class_changed"][1], t["pion_class_changed"][1]), (2, 2))

    def test_empty_lists(self):
        t, (n, inside, empty) = table([([], {}), ([], {"pz": 1.}), ([MU], {})])
        self.assertEqual((n, inside, empty, t["events"][1], t["weight"][1]), (3, 2, 1, 1, 1))

    def test_stops(self):
        base = [([MU, PIP], {}), ([MU], {})]
        for key, value in (("fs_offsets", np.array([0, 2, 4])), ("fs_offsets", np.array([0, 3, 2])), ("fs_offsets", np.array([0, 4, 3])), ("mc_intType", np.array([1])), ("w_truth_raw", np.array([1., np.nan])),
                           ("fs_E", np.array([5e3, 139.57, 5e3])), ("fs_E", np.array([5e3, np.nan, 5e3]))):
            with self.assertRaises(P.Stop, msg=key):
                P.one_file(made(base) | {key: value})


class Choice(unittest.TestCase):
    def make(self, share, few=()):
        t = np.ones((len(P.ROWS), 7)) * 5000.
        t[P.ROWS.index("other")] = np.array(share) * 5000.
        for k in few:
            t[P.ROWS.index("no_pion_events"), k] = 999
        return t

    def test_the_limit(self):
        self.assertEqual(P.choose(self.make([.05] * 7))[0], "A")
        for k in range(7):
            share = [.01] * 7
            share[k] = .0501
            self.assertEqual(P.choose(self.make(share))[0], "B", k)
            self.assertEqual(P.choose(self.make(share, [k]))[0], "A", k)       # under 1,000 events: the bin doesn't decide

    def test_stops(self):
        with self.assertRaises(P.Stop):
            P.choose(self.make([0] * 7, range(7)))
        t = self.make([0] * 7)
        t[P.ROWS.index("weight"), 6] = 0
        with self.assertRaises(P.Stop):
            P.choose(t)


class Whole(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.n = 0

    def files(self, kaons=0, change=None, empty=0):
        """twelve periods with 100 events without a pion in each E_avail bin, `kaons` of them with a kaon in bin 3"""
        ea, lines = [.05, .15, .3, .6, 1., 2., 5.], []
        for p in P.PERIODS:
            ev = [([MU, (321, 600.)] if k == 3 and i < kaons else [MU, P200], {"ea": e}) for k, e in enumerate(ea) for i in range(100)]
            ev += [([MU, PIP], {"ea": e + .01}) for e in ea] + [([], {})] * (empty if p == "1C" else 0)
            z = made(ev)
            if change and p == "1L":
                change(z)
            path = os.path.join(self.dir.name, "s1_%s.npz" % p)
            np.savez(path, **z)
            self.n += int(z["n_rows"])
            with open(path, "rb") as fh:
                lines.append("%s  s1_%s.npz\n" % (hashlib.sha256(fh.read()).hexdigest(), p))
        return lines

    def go(self, lines, processes=1, n=None):
        sums, out = os.path.join(self.dir.name, "sums.txt"), os.path.join(self.dir.name, "out.txt")
        with open(sums, "w") as fh:
            fh.writelines(lines)
        rc = P.run(out, self.dir.name, sums, processes, self.n if n is None else n)
        with open(out) as fh:
            text = fh.read()
        os.remove(out)
        return rc, text

    def test_a_and_b(self):
        for kaons, letter in ((5, "A"), (6, "B")):
            self.n = 0
            lines = self.files(kaons)
            rc, text = self.go(lines, 2)
            self.assertEqual((rc, text.count("DEFINITION " + letter), text.count("DEFINITION")), (0, 1, 1), text)
            self.assertIn("largest_share\t%.6g" % (kaons / 100), text)

    def test_stops_without_a_definition(self):
        def bad(lines, **kw):
            rc, text = self.go(lines, **kw)
            self.assertEqual((rc, "DEFINITION" in text, "# stopped" in text), (1, False, True))
        lines = self.files()
        self.assertEqual(self.go(lines)[0], 0)
        bad(lines, n=self.n + 1)
        bad(lines[:-1])
        bad(["0" * 64 + lines[0][64:]] + lines[1:])
        self.n = 0
        bad(self.files(empty=10))
        self.n = 0
        bad(self.files(change=lambda z: z.pop("fs_pdg")))

    def test_never_over_a_file(self):
        out = os.path.join(self.dir.name, "x")
        open(out, "w").close()
        open(out + "s", "w").close()
        with self.assertRaises(FileExistsError):
            P.run(out, self.dir.name, out + "s")


if __name__ == "__main__":
    unittest.main()
