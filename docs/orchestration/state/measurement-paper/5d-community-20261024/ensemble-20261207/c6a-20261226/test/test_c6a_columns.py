#!/usr/bin/env python3
"""Tests of py/c6a_columns.py on made-up ROOT files. Needs numpy and uproot, as in omnifold_py310 at NERSC."""
import contextlib, io, json, os, shutil, sys, tempfile, unittest

import numpy as np
import uproot

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "py"))
import c6a_columns as C  # noqa: E402

CHECK_OF = {"dev_tracker": "check 2", "dev_ecal": "check 2", "dev_P": "check 3", "dev_P_ecal": "check 3", "dev_proton": "check 3"}
DEV = list(CHECK_OF)
LIMIT = {"signal": 1e4, "background": 1e6}


def tree(rng, n, which):
    """n made-up events; about half are selected, and every reason not to be selected occurs."""
    _, xs, passed, w, g, _ = C.TREES[which]
    b = dict(zip(xs, [rng.uniform(0.05, 4.4, n), rng.uniform(1.6, 59, n), rng.uniform(0, 5, n), rng.uniform(0.1, 6, n), rng.uniform(0.9, 5, n)]))
    b[w], b[passed] = rng.uniform(0.1, 3, n), (rng.random(n) < 0.7).astype(np.uint8)
    b[xs[0]][3::40] = 4.6                       # outside
    b[xs[1]][4::40] = 1.4
    b[xs[3]][5::40] = np.nan                    # undefined: kept as -9999 in the signal, dropped in the background
    b[xs[1]][8::40] = np.nan
    b[w][6::40] = -1.0                          # no good weight
    b[w][7::40] = 0.0                           # kept, with weight 0
    if which == "signal":
        b["w_truth"] = rng.uniform(0.1, 3, n)
        b["MC_q3"] = np.full(n, np.nan)         # true values don't matter for the older filter
        b["w_truth"][9::40] = 2e4
        b[w][10::40] = 5e4
    else:
        b[w][10::40] = 5e4                      # kept: the background's limit is higher
    b[g + "0"], b[g + "1"] = b[w] * 1.25, b[w] * 0.75
    for i, k in enumerate(C.COLUMNS):
        b[f"c6a_{k}"] = rng.uniform(1, 2, n) * (i + 1)
    b["c6a_W_total"], b["c6a_KE_n"] = rng.uniform(0.5, 1.5, n), np.where(rng.random(n) < 0.3, 0.0, rng.uniform(1, 900, n))
    b["c6a_raw"] = np.where(np.arange(n) % 40 == 11, 0.0, 100.0)
    for i, k in enumerate(DEV):
        b[f"c6a_{k}"] = np.full(n, (i + 1) * 1e-9)
    for k in b:                                 # events that aren't selected carry the unset value, as the event program writes them
        if k.startswith("c6a_"):
            b[k][b[passed] == 0] = C.UNSET
    return b


def by_hand(b, which):
    """The two filters, written again as a plain loop over the events."""
    (_, xs, passed, w, *_), limit = C.TREES[which], LIMIT[which]
    keep = []
    for i in range(len(b[w])):
        v, good = [b[k][i] for k in xs], 0 <= b[w][i] < limit and b[passed][i] != 0
        if which == "signal":
            good = good and 0 <= b["w_truth"][i] < limit
        else:
            good = good and all(np.isfinite(v))
        if good and 0 <= v[0] <= 4.5 and 1.5 <= v[1] <= 60:
            keep.append(i)
    return np.array(keep, int)


def stored(b, xs):
    return np.column_stack([np.where(np.isnan(b[n]), -9999, b[n]) for n in xs])


class Case(unittest.TestCase):
    N = 400

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        rng = np.random.default_rng(7)
        self.trees = {p: {k: tree(rng, self.N + 40 * i, k) for k in C.TREES} for i, p in enumerate(C.PLAYLISTS)}
        self.kept = {p: {k: by_hand(t[k], k) for k in C.TREES} for p, t in self.trees.items()}
        self.c1()
        for p in C.PLAYLISTS:
            self.root(p)

    def path(self, *a):
        return os.path.join(self.d, *a)

    def root(self, p):
        with uproot.recreate(self.path(p + ".root")) as f:
            for k, (name, *_) in C.TREES.items():
                f.mktree(name, {n: v.dtype for n, v in self.trees[p][k].items()})
                f[name].extend(self.trees[p][k])

    def c1(self, change=None):
        """C1's two files, made from the same events with another program: float32, missed events between the selected ones."""
        x, w = {}, {}
        for k, (_, xs, _, wn, _, _) in C.TREES.items():
            t = [(self.trees[p][k], self.kept[p][k]) for p in C.PLAYLISTS]
            x[k] = np.concatenate([stored(b, xs)[i] for b, i in t]).astype(np.float32)
            w[k] = np.concatenate([b[wn][i] for b, i in t]) * 0.2217
        if change:
            change(x, w)
        n = len(x["signal"])
        reco, wr, ok = np.full((2 * n, 5), -9999, np.float32), np.ones(2 * n), np.zeros(2 * n, bool)
        reco[::2], wr[::2], ok[::2] = x["signal"], w["signal"], True
        np.savez_compressed(self.path("events.npz"), MCreco=reco, w_reco=wr, pass_reco=ok)
        np.savez_compressed(self.path("bkg.npz"), bkg_reco=x["background"], bkg_w=w["background"])

    def run_main(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as s:
            rc = C.main(list(a))
        return rc, s.getvalue()

    def one(self, p="1M"):
        rc, text = self.run_main("playlist", p, self.path(p + ".root"), self.path("events.npz"), self.path("bkg.npz"), self.d)
        f = self.path(p + ".json")
        return rc, json.load(open(f)) if os.path.exists(f) else None, text

    def all(self):
        for p in C.PLAYLISTS:
            self.assertEqual(self.one(p)[0], 0, p)

    def merge(self):
        return self.run_main("merge", self.d, self.path("events.npz"), self.path("bkg.npz"))


class Good(Case):
    def test_whole_chain(self):
        self.all()
        rc, text = self.merge()
        self.assertEqual(rc, 0, text)
        r = json.load(open(self.path("c6a-receipt.json")))
        self.assertEqual([r["schema"], r["check 1"], r["check 2"], r["check 3"], r["playlists"]], ["c6a-checks/1", True, True, True, C.PLAYLISTS])
        self.assertEqual(r["columns_sha256"], C.sha256(self.path("c6a-columns.npz")))
        with np.load(self.path("c6a-columns.npz"), allow_pickle=False) as z:
            self.assertEqual(set(z.files), {f"{p}_{k}" for p in C.TREES for k in C.COLUMNS + C.OPTIONAL + ["x5", "G_up", "G_down"]})
            for k, (_, xs, _, wn, _, _) in C.TREES.items():
                want = lambda n: np.concatenate([self.trees[p][k][n][self.kept[p][k]] for p in C.PLAYLISTS])
                self.assertTrue(np.array_equal(z[k + "_x5"], np.concatenate([stored(self.trees[p][k], xs)[self.kept[p][k]] for p in C.PLAYLISTS])))
                for c in C.COLUMNS + C.OPTIONAL:
                    self.assertTrue(np.array_equal(z[f"{k}_{c}"], want("c6a_" + c)), c)
                zero = want(wn) == 0
                self.assertGreater(zero.sum(), 0)
                self.assertEqual(r[k + ": with weight 0"], zero.sum())
                self.assertEqual(r[k + ": without recoil energy"], (want("c6a_raw") == 0).sum())
                self.assertEqual(r[k + ": events"], len(zero))
                undefined = sum(np.isnan(self.trees[p][k][xs[3]][self.kept[p][k]]).sum() for p in C.PLAYLISTS)
                self.assertEqual([r[k + ": with an undefined value"], undefined > 0], [undefined, k == "signal"])
                np.testing.assert_allclose(z[k + "_G_up"], np.where(zero, 1, 1.25), rtol=1e-12)
                np.testing.assert_allclose(z[k + "_G_down"], np.where(zero, 1, 0.75), rtol=1e-12)
                self.assertTrue(all(z[n].dtype == np.float64 for n in z.files))
                self.assertAlmostEqual(r[k + ": exposure ratio"], 0.2217, places=9)

    def test_a_bad_optional_column_is_left_out_and_stops_nothing(self):
        t = self.trees["1D"]
        i = self.kept["1D"]["background"][3]
        cases = [("W_total", "background", i, v) for v in (-1.0, np.inf, np.nan, C.UNSET)] + [("KE_n", "background", i, v) for v in (-1.0, np.nan, C.UNSET)]
        cases += [("W_total", "signal", slice(None), 1.0), ("KE_n", "signal", slice(None), 0.0)]
        self.all()
        for name, which, at, value in cases:
            with self.subTest(name=name, value=value):
                old = t[which]["c6a_" + name].copy()
                t[which]["c6a_" + name][at] = value
                self.root("1D")
                for f in ("1D.json", "1D.npz", "c6a-columns.npz", "c6a-receipt.json"):
                    if os.path.exists(self.path(f)):
                        os.remove(self.path(f))
                self.assertEqual(self.one("1D")[0], 0)
                self.assertEqual(self.merge()[0], 0)
                other, = set(C.OPTIONAL) - {name}
                self.assertEqual(json.load(open(self.path("c6a-receipt.json")))["optional columns"], [other])
                with np.load(self.path("c6a-columns.npz")) as z:
                    self.assertEqual(set(z.files), {f"{p}_{k}" for p in C.TREES for k in C.COLUMNS + [other, "x5", "G_up", "G_down"]})
                t[which]["c6a_" + name] = old

    def test_a_total_weight_of_0_or_200_is_counted_and_kept(self):
        self.trees["1D"]["signal"]["c6a_W_total"][self.kept["1D"]["signal"][[2, 4, 9]]] = [0.0, 0.0, 200.0]
        self.root("1D")
        self.all()
        self.assertEqual(self.merge()[0], 0)
        r = json.load(open(self.path("c6a-receipt.json")))
        self.assertEqual([r["optional columns"], r["signal: W_total: 0"], r["signal: W_total: above 100"], r["background: W_total: 0"]], [C.OPTIONAL, 2, 1, 0])
        x, w = (np.concatenate([self.trees["1A"]["signal"][n][self.kept["1A"]["signal"]]]) for n in ("c6a_W_total", "w_reco"))
        self.assertAlmostEqual(json.load(open(self.path("1A.json")))["signal"]["W_total: average"], (x * w).sum() / w.sum(), places=12)

    def test_an_unset_recoil_total_is_counted_and_kept(self):
        """ECAL unset; tracker unset; both unset. An undefined E_avail and a small negative A_ecal don't count."""
        b, i = self.trees["1M"]["signal"], self.kept["1M"]["signal"]
        for row, eavail, ecal in ((i[2], -11.6, -11699.0), (i[3], -5.7, 6000.0), (i[4], -23.4, -11699.0), (i[5], np.nan, 3.0), (i[6], 0.01, -40.0)):
            b["sim_eavail"][row], b["c6a_A_ecal"][row] = eavail, ecal
        self.root("1M")
        self.c1()
        self.all()
        self.assertEqual(self.merge()[0], 0)
        r = json.load(open(self.path("c6a-receipt.json")))
        self.assertEqual([r[k + ": with an unset recoil total"] for k in C.TREES], [3, 0])

    def test_place_and_counts(self):
        rc, r, text = self.one()
        self.assertEqual(rc, 0, text)
        before = sum(len(self.kept[p]["signal"]) for p in C.PLAYLISTS[:C.PLAYLISTS.index("1M")])
        self.assertEqual([r["signal"]["first row there"], r["signal"]["events"]], [before, len(self.kept["1M"]["signal"])])

    def test_never_overwrites(self):
        self.assertEqual(self.one()[0], 0)
        with self.assertRaises(FileExistsError):
            self.one()


class Bad(Case):
    def fails(self, which, check, change, others_pass=True):
        change(self.trees["1M"][which])
        self.root("1M")
        rc, r, text = self.one()
        self.assertEqual(rc, 1, text)
        self.assertFalse(r[which][check])
        if others_pass:
            self.assertTrue(all(r[p][c] for p in C.TREES for c in C.CHECKS if (p, c) != (which, check)), r)

    def at(self, which, i=5):
        return self.kept["1M"][which][i]

    def test_each_deviation(self):
        for which in C.TREES:
            for n, check in CHECK_OF.items():
                for bad in (1.1e-6, np.inf, np.nan):
                    with self.subTest(which=which, n=n, bad=bad):
                        old = self.trees["1M"][which][f"c6a_{n}"].copy()
                        self.fails(which, check, lambda b: b[f"c6a_{n}"].__setitem__(self.at(which), bad))
                        self.trees["1M"][which][f"c6a_{n}"] = old
                        os.remove(self.path("1M.json")); os.remove(self.path("1M.npz"))

    def test_one_value_differs(self):
        for which in C.TREES:
            with self.subTest(which):
                x = C.TREES[which][1][2]
                old = self.trees["1M"][which][x].copy()
                self.fails(which, "check 1", lambda b: b[x].__setitem__(self.at(which), b[x][self.at(which)] * (1 + 1e-6)))
                self.trees["1M"][which][x] = old
                os.remove(self.path("1M.json")); os.remove(self.path("1M.npz"))

    def test_order(self):
        def swap(b):
            i, j = self.at("background", 5), self.at("background", 6)
            for v in b.values():
                v[[i, j]] = v[[j, i]]
        self.fails("background", "check 1", swap)

    def test_an_event_too_few(self):
        self.fails("signal", "check 1", lambda b: b["sim_pass"].__setitem__(self.at("signal"), 0))

    def test_another_weight(self):
        self.fails("signal", "check 1", lambda b: b["w_reco"].__setitem__(self.at("signal"), 2.9))

    def test_unset_not_finite_negative_and_all_one(self):
        self.fails("signal", "columns filled", lambda b: b["c6a_vtx_z"].__setitem__(self.at("signal"), C.UNSET))
        for n in ("1M.json", "1M.npz"):
            os.remove(self.path(n))
        self.trees["1M"]["signal"]["c6a_vtx_z"][self.at("signal")] = 1
        self.fails("signal", "columns filled", lambda b: b["c6a_P"].__setitem__(self.at("signal"), np.nan))
        for n in ("1M.json", "1M.npz"):
            os.remove(self.path(n))
        self.trees["1M"]["signal"]["c6a_P"][self.at("signal")] = 1
        self.fails("signal", "columns filled", lambda b: b["w_reco_GEANT_Neutron_1"].__setitem__(self.at("signal"), -0.1))
        for n in ("1M.json", "1M.npz"):
            os.remove(self.path(n))
        self.fails("signal", "columns filled", lambda b: (b["w_reco_GEANT_Neutron_0"].__setitem__(slice(None), b["w_reco"]),
                                                          b["w_reco_GEANT_Neutron_1"].__setitem__(slice(None), b["w_reco"])))

    def test_missing_branch(self):
        del self.trees["1M"]["background"]["c6a_P_ecal"]
        self.root("1M")
        rc, r, text = self.one()
        self.assertEqual([rc, r], [2, None])
        self.assertIn("c6a_P_ecal", text)

    def test_merge_refuses(self):
        self.all()
        r = json.load(open(self.path("1D.json")))
        good = r["npz_sha256"]
        for change in (lambda: r.update(passed=False), lambda: r.update(passed=True, npz_sha256="0" * 64),
                       lambda: (r.update(npz_sha256=good), r["signal"].update({"check 3": False}))):
            change()
            json.dump(r, open(self.path("1D.json"), "w"))
            self.assertEqual(self.merge()[0], 2)
        self.assertFalse(os.path.exists(self.path("c6a-columns.npz")))

    def test_merge_sees_more_events_in_c1(self):
        self.all()
        self.c1(lambda x, w: (x.update(background=np.vstack([x["background"], x["background"][:1]])), w.update(background=np.append(w["background"], 1.0))))
        self.assertEqual(self.merge()[0], 1)
        self.assertFalse(json.load(open(self.path("c6a-receipt.json")))["check 1"])

    def test_merge_sees_another_exposure_in_one_playlist(self):
        self.all()
        def change(x, w):
            n = len(self.kept["1A"]["signal"])
            w["signal"][:n] *= 1.01
        self.c1(change)
        self.assertEqual(self.merge()[0], 1)

    def test_same_playlist_twice_in_c1(self):
        def twice(x, w):
            for k in x:
                x[k], w[k] = np.vstack([x[k], x[k]]), np.append(w[k], w[k])
        self.c1(twice)
        rc, r, _ = self.one()
        self.assertEqual([rc, r["signal"]["places in C1's file"]], [1, 2])


if __name__ == "__main__":
    unittest.main()
