"""Tests of ibu_features139.py on the made-up events of test_features_139.py. No event file and no result is opened."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibu_features139 as M  # noqa: E402
import test_features_139 as T  # noqa: E402  its events and its settings; its own tests aren't collected here

F, I, E = M.F, M.I, T.E
CELLS = np.array(json.loads((F.HERE / "muon_bins_205.json").read_text())["cells"])


def flat(x, edges):
    """The bin of each row by comparing with every edge; -1 outside."""
    out = np.zeros(len(x), int)
    for k, e in enumerate(edges):
        v = x[:, k].astype(float)
        i = (v[:, None] >= e[None, :]).sum(1) - 1
        i[v == e[-1]] = len(e) - 2
        out = np.where((out < 0) | (i < 0) | (i > len(e) - 2), -1, out * (len(e) - 1) + i)
    return out


def dagostini(ev, f, axes, iterations):
    """The textbook update, event by event in dense matrices over the filled bins only. Returns unfolded and starting truth per true bin."""
    n = int(np.prod([len(e) - 1 for e in E[:axes]]))
    t, r = np.where(ev["pass_truth"], flat(ev["MCgen"], E[:axes]), -1), flat(ev["MCreco"], E[:axes])
    seen = ev["pass_truth"] & ev["pass_reco"] & (flat(ev["MCreco"], E) >= 0) & np.all([ev["MCreco"][:, k] < e[-1] for k, e in enumerate(E)], axis=0)
    prior = np.zeros(n)
    np.add.at(prior, t[t >= 0], ev["w_truth"][t >= 0].astype(float))
    tb, rb = np.unique(t[seen & (t >= 0)]), np.unique(r[seen])
    a, other, y = np.zeros((len(rb), len(tb))), np.zeros(len(rb)), np.zeros(len(rb))
    for i in np.flatnonzero(seen):
        j = np.searchsorted(rb, r[i])
        y[j] += ev["w_reco"][i] * f[i]
        if t[i] >= 0:
            a[j, np.searchsorted(tb, t[i])] += ev["w_reco"][i]
        else:
            other[j] += ev["w_reco"][i]
    p = a / prior[tb]
    u = prior[tb].copy()
    for _ in range(iterations):
        u = u * (p.T @ (y / (p @ u + other))) / p.sum(0)
    out = prior.copy()
    out[tb] = u
    return out, prior


class Case(T.Case):
    def setUp(self):
        with mock.patch.object(T, "events", lambda: self.made()):
            super().setUp()
        self.mine = self.d / "mine.json"

    @staticmethod
    def made(n=2500, real=T.events):
        return real(n)

    def ibu(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = M.main([str(x) for x in argv])
        return rc, said.getvalue()

    def run_it(self):
        return self.ibu("run", "--npz", self.npz, "--out", self.mine)

    def stopped(self, words):
        """A failed control: the file says so and has no result."""
        self.mine.unlink(missing_ok=True)
        rc, said = self.run_it()
        self.assertEqual(rc, 3, said)
        self.assertRegex(said, words)
        rec = json.loads(self.mine.read_text())
        self.assertEqual((rec["pass"], "results" in rec, "IBU5_largest_elsewhere" in rec), (False, False, False))


class Run(Case):
    def test_every_number_again(self):
        rc, said = self.run_it()
        self.assertEqual((rc, said), (0, "run: PASS\n"))                         # no result on the screen
        rec, ev = json.loads(self.mine.read_text()), self.ev | {"edges": E}
        self.assertEqual((rec["compared_iterations"], rec["IBU5"]["bins"], rec["IBU2"]["bins"]), ({"IBU5": 5, "IBU2": 10}, 65856, 224))
        self.assertEqual({n: sorted(r) for n, r in rec["results"].items()}, {n: ["IBU2", "IBU5"] if n in ("pT", "pparallel", "res005", "res010", "res030") else ["IBU5"] for n in T.ALL})
        shape, nominal = (14, 16, 7, 7, 6), F.L.closure_inputs(ev, np.ones(len(ev["w_truth"])))[1].ravel()
        volume = np.einsum("i,j,k,l,m->ijklm", *(np.diff(e) for e in E)).ravel()
        inside = np.isin(np.arange(224), CELLS).reshape(14, 16)
        cut = {"muon205": lambda x: x.sum((2, 3, 4)).ravel()[CELLS], "pT": lambda x: (x.sum((2, 3, 4)) * inside).sum(1), "pparallel": lambda x: (x.sum((2, 3, 4)) * inside).sum(0),
               "eavail": lambda x: x.sum((0, 1, 3, 4)), "q3": lambda x: x.sum((0, 1, 2, 4)), "W": lambda x: x.sum((0, 1, 2, 3))}
        judged = {"pT": "muon205", "pparallel": "muon205", "Eavail": "eavail", "q3": "q3", "W": "W"}

        def ratio(got, true, nom):
            ok = nom > 0
            dev, res = true[ok] / nom[ok] - 1, got[ok] / true[ok] - 1
            big = np.abs(dev) > np.sqrt(np.mean(dev ** 2))
            return np.sqrt(np.mean(res[big] ** 2) / np.mean(dev[big] ** 2))

        def largest(got, true):
            x = got[true > 0] / true[true > 0] - 1
            return x[np.argmax(np.abs(x))]
        seen = ev["pass_truth"] & ev["pass_reco"] & (flat(ev["MCreco"], E) >= 0) & np.all([ev["MCreco"][:, k] < e[-1] for k, e in enumerate(E)], axis=0)
        lost = seen & (flat(ev["MCgen"], E) < 0)
        self.assertGreater(lost.sum(), 5)
        self.assertGreater((lost & (np.abs(F.factor("res030", ev)[0] - 1) > 0.01)).sum(), 0)
        for name in ("W", "pT", "res030"):
            f = F.factor(name, ev)[0]
            w, have = ev["w_reco"].astype(float), rec["tests"][name]["IBU5_without_a_true_bin"]
            change = np.average(np.abs(f[lost] - 1), weights=w[lost])
            share = w[lost].sum() / w[seen].sum()
            np.testing.assert_allclose([have["share_of_the_data"], have["mean_change"], have["product"]], [share, change, share * change], rtol=1e-9, atol=1e-15)
            g = f if name in judged else np.ones(len(f))
            for k in (5, 10):
                u, prior = dagostini(ev, f, 5, k)
                t = np.bincount(flat(ev["MCgen"], E)[ev["pass_truth"] & (flat(ev["MCgen"], E) >= 0)], (ev["w_truth"] * g)[ev["pass_truth"] & (flat(ev["MCgen"], E) >= 0)], 65856)
                per = np.divide(nominal * volume, prior, out=np.zeros(65856), where=prior > 0)
                got, true, nom = (np.reshape(per * x, shape) for x in (u, t, prior))
                have = rec["results"][name]["IBU5"][str(k)]
                if name in judged:
                    s = judged[name]
                    x = cut[s](got) / np.where(cut[s](true) > 0, cut[s](true), np.nan) - 1
                    np.testing.assert_allclose([have["ratio"], have["median_absolute_residual"]], [ratio(*(cut[s](y) for y in (got, true, nom))), np.nanmedian(np.abs(x))], rtol=1e-7)
                    for v in ("pT", "pparallel", "eavail", "q3", "W"):
                        self.assertAlmostEqual(have["largest_residual"][v]["value"], largest(cut[v](got), cut[v](true)), places=8)
                else:
                    x = cut["muon205"](got) / np.where(cut["muon205"](true) > 0, cut["muon205"](true), np.nan) - 1
                    self.assertAlmostEqual(have["median_absolute_muon205"], np.nanmedian(np.abs(x)), places=8)
                    for v in ("muon205", "eavail", "q3", "W"):
                        self.assertAlmostEqual(have["largest"][v]["value"], largest(cut[v](got), cut[v](true)), places=8)
                if name == "W":
                    continue
                u, prior = dagostini(ev, f, 2, k)
                on = ev["pass_truth"] & (flat(ev["MCgen"], E[:2]) >= 0)
                t = np.bincount(flat(ev["MCgen"], E[:2])[on], (ev["w_truth"] * g)[on], 224)
                per = np.divide((nominal * volume).reshape(224, -1).sum(1), prior, out=np.zeros(224), where=prior > 0)
                got, true, nom = ((per * x)[CELLS] for x in (u, t, prior))
                have = rec["results"][name]["IBU2"][str(k)]
                self.assertAlmostEqual(have["median_absolute_residual"], np.nanmedian(np.abs(got / np.where(true > 0, true, np.nan) - 1)), places=8)
                self.assertAlmostEqual(have["largest_residual"]["value"], largest(got, true), places=8)
                if name == "pT":
                    np.testing.assert_allclose(have["ratio"], ratio(got, true, nom), rtol=1e-7)
        self.assertEqual(rec["IBU5_largest_elsewhere"], M.elsewhere(rec["results"]))
        self.assertNotRegex(json.dumps(rec), "meets|misses")
        before = self.mine.read_bytes()
        rc, said = self.run_it()
        self.assertEqual((rc, "a run is never repeated over its own output" in said, self.mine.read_bytes() == before), (3, True, True), said)

    def test_the_real_data_stay_closed(self):
        z = dict(np.load(self.npz, allow_pickle=True))
        for k in ("measured", "measured_weights"):
            z[k] = np.array([{}], dtype=object)                                    # opening one of them would raise
        np.savez(self.npz, **z)
        with mock.patch.dict(F.SHA, {"npz": F.L.sha256_path(self.npz)}):
            self.assertEqual(self.run_it(), (0, "run: PASS\n"))

    def test_each_control_stops_the_result(self):
        real = F.L.closure_inputs
        lost = lambda d, f: (lambda e, t: (e | {"obs_counts": e["obs_counts"] * np.where(np.arange(len(e["obs"])) == 3, 1.01, 1)}, t))(*real(d, f))   # noqa: E731
        for words, patch in {
                "unchanged data come back": mock.patch.object(I.IBU, "identity", lambda *_: 2e-9),
                "q3: IBU5_data differ by": mock.patch.object(F.L, "closure_inputs", lost),
                "res005: IBU2_data differ by": mock.patch.object(F.L, "closure_inputs", lost),
                "q3: true_cross_section differ by": mock.patch.object(F.L, "closure_inputs", lambda d, f: (real(d, f)[0], real(d, 1 + (f - 1) / 2)[1])),
                "res010: true_cross_section differ by": mock.patch.object(F, "simulated", lambda name, d, f: real(d, f)),
                "the added W feature isn't that of the W test": mock.patch.object(F, "W_SIZE", F.W_SIZE + 1e-6),
                "the added W feature isn't that of the W test$": mock.patch.object(F, "W_BINS", [3])}.items():
            with self.subTest(words), patch:
                self.stopped(words)

    def test_each_ibu_must_give_the_truth_back(self):
        for n, name in ((65856, "IBU5"), (224, "IBU2")):
            with self.subTest(name), mock.patch.object(I.IBU, "identity", lambda ibu, _: 2e-9 if ibu.n == n else 0.0):
                self.stopped(f"^run: STOP {name}: unchanged data come back 2.00e-09 off\n$")

    def test_other_bin_edges_stop_the_run(self):
        z = dict(np.load(self.npz, allow_pickle=True))
        z["edges_3"] = z["edges_3"] * np.where(np.arange(len(z["edges_3"])) == 2, 1.001, 1)
        np.savez(self.npz, **z)
        with mock.patch.dict(F.SHA, {"npz": F.L.sha256_path(self.npz)}):
            rc, said = self.run_it()
        self.assertEqual((rc, self.mine.exists()), (3, False), said)
        self.assertRegex(said, "edges")

    def test_the_data_control_is_the_largest_difference(self):
        ev = self.ev | {"edges": E}
        f = F.factor("pT", ev)[0]
        exp = F.simulated("pT", ev, f)[0]
        for axes in (5, 2):
            ibu = M.Method(ev, axes)
            self.assertLess(ibu.data_apart(exp, f), 1e-12)
            c = np.array(exp["obs_counts"], float)
            full = np.bincount(flat(np.asarray(exp["obs"]), E[:axes]), c, ibu.n).max()
            c[[3, 900]] += [3e-9 * full, -2e-9 * full]                            # the mean over the bins stays far below the limit
            self.assertAlmostEqual(ibu.data_apart(exp | {"obs_counts": c}, f) / 3e-9, 1, places=4)

    def test_wrong_files_and_code(self):
        for words, patch in {"sha256 .*, not 0000": mock.patch.dict(F.SHA, {"npz": "0" * 64}),
                             "not the declared code: nd-unfolding/xsec_nd.py": mock.patch.dict(F.CODE, {"nd-unfolding/xsec_nd.py": "0" * 64}),
                             "factors aren't a finite number": mock.patch.dict(F.BUMPS, {"q3": ("q3", -5.0, 0.3, 0.15)})}.items():
            with self.subTest(words), patch:
                rc, said = self.run_it()
                self.assertEqual((rc, self.mine.exists()), (3, False), said)
                self.assertRegex(said, words)

    def test_a_failed_write_leaves_no_output(self):
        full = OSError(28, "No space left on device")
        for words, patch in {"STOP ValueError": mock.patch.object(M, "elsewhere", lambda _: float("nan")), "STOP OSError.*No space": mock.patch.object(F.os, "fsync", side_effect=full)}.items():
            with self.subTest(words), patch:
                rc, said = self.run_it()
                self.assertEqual((rc, self.mine.exists()), (3, False), said)
                self.assertRegex(said, words)

    def test_the_selection_is_that_of_the_simulated_data(self):
        self.ev["w_reco"][200:260] = 0.0                                          # no weight: closure_inputs leaves them out
        self.ev["MCreco"][300, 0] = E[0][-1]                                      # on the upper edge: left out of the data as well
        ev = self.ev | {"edges": E}
        self.assertEqual(M.seen(ev).sum(), len(F.L.closure_inputs(ev, np.ones(len(ev["w_truth"])))[0]["obs"]))


    def test_changes_up_and_down_do_not_cancel(self):
        """The events without a true bin: the mean size of the change, also when some weights go up and others down."""
        ev = self.ev | {"edges": E}
        five = M.Method(ev, 5)
        m = M.seen(ev) & (np.where(ev["pass_truth"], flat(ev["MCgen"], E), -1) < 0)
        f, w = np.ones(len(m)), ev["w_reco"].astype(float)
        f[np.flatnonzero(m)[::2]], f[np.flatnonzero(m)[1::2]] = 1.2, 0.9
        have, change = five.outside(f), np.average(np.abs(f[m] - 1), weights=w[m])
        self.assertGreater(change, 1.5 * abs(np.average(f[m] - 1, weights=w[m])))
        np.testing.assert_allclose([have["mean_change"], have["product"]], [change, change * w[m].sum() / w[M.seen(ev)].sum()], rtol=1e-9)


class Compare(Case):
    def test_the_same_truth(self):
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(self.go()[0], 0)                                        # OmniFold's program on the same events, with the small model
        said = self.ibu("compare", "--mine", self.mine, "--products", self.out, "--out", self.d / "c.json")
        self.assertEqual(said, (0, "compare: PASS\n"))
        rec = json.loads((self.d / "c.json").read_text())
        self.assertEqual((sorted(rec["apart"]), rec["mine_sha256"]), (sorted(T.ALL), F.L.sha256_path(self.mine)))
        z = dict(np.load(self.out / "q3.npz"))
        del z["xsec_flat"]                                                       # its result isn't needed, so it can't have been opened
        k = int(np.argmax(z["xtrue_flat"]))
        np.savez(self.out / "q3.npz", **z)
        self.assertEqual(self.ibu("compare", "--mine", self.mine, "--products", self.out, "--out", self.d / "c2.json")[0], 0)
        z["xtrue_flat"][k] *= 1.001
        np.savez(self.out / "q3.npz", **z)
        rc, said = self.ibu("compare", "--mine", self.mine, "--products", self.out, "--out", self.d / "c3.json")
        self.assertEqual(rc, 3)
        self.assertRegex(said, "^compare: STOP q3: the true cross sections differ by [^;]*$")
        z = dict(np.load(self.out / "pT.npz"))                                   # moved between two q3 bins only: every other spectrum stays
        v, x = F.volume().ravel(), z["xtrue_flat"]
        a = int(np.argmax(x))
        i = list(np.unravel_index(a, F.volume().shape))
        i[3] += 1 if i[3] == 0 else -1
        b = int(np.ravel_multi_index(i, F.volume().shape))
        moved = 1e-3 * x[a]
        x[a] -= moved
        x[b] += moved * v[a] / v[b]
        np.savez(self.out / "pT.npz", **z)
        rc, said = self.ibu("compare", "--mine", self.mine, "--products", self.out, "--out", self.d / "c4.json")
        self.assertEqual((rc, "pT: the true cross sections differ by" in said), (3, True), said)
        rec = json.loads(self.mine.read_text())
        for k, change in enumerate(({"pass": False}, {"what": "compare"}, {"code_sha256": {}})):
            (self.d / "bad.json").write_text(json.dumps(rec | change))
            rc, said = self.ibu("compare", "--mine", self.d / "bad.json", "--products", self.out, "--out", self.d / f"d{k}.json")
            self.assertEqual((rc, "isn't a passed run" in said), (3, True), said)


class Small(unittest.TestCase):
    def test_the_largest_elsewhere(self):
        """The feature's own spectrum, the W test, the other iteration count and IBU2 don't count; the size does, not the sign."""
        def one(**values):
            return {"largest_residual": {s: {"value": values.get(s, 0.01), "bin": [1]} for s in ("pT", "pparallel", "eavail", "q3", "W")}}
        res = {"pT": {"5": one(pT=0.9, q3=0.05), "10": one()}, "pparallel": {"5": one(pparallel=0.9), "10": one(pT=0.03)}, "Eavail": {"5": one(eavail=0.9, W=-0.07), "10": one()},
               "q3": {"5": one(q3=-0.9), "10": one()}, "W": {"5": one(pT=0.8), "10": one(pT=0.8)}}
        res = {n: {"IBU5": r, "IBU2": {"5": {"largest_residual": {"value": 0.99, "bin": [1]}}}} for n, r in res.items()}
        self.assertEqual(M.elsewhere(res), {"5": {"test": "Eavail", "spectrum": "W", "value": -0.07, "bin": [1]}, "10": {"test": "pparallel", "spectrum": "pT", "value": 0.03, "bin": [1]}})

    def test_the_constants(self):
        self.assertEqual((M.COMPARED, M.SAME, I.IDENTITY, I.KS), ({"IBU5": 5, "IBU2": 10}, 1e-9, 1e-9, (5, 10)))
        self.assertEqual((M.TESTS, M.MUON_TESTS), (tuple(T.ALL), ("pT", "pparallel", "res005", "res010", "res030")))
        self.assertFalse({"measured", "measured_weights"} & set(M.ARRAYS))
        self.assertRegex(Path(M.__file__).read_text(), r'\nif __name__ == "__main__":\n    noatime139\.install\(\) .*\n    raise SystemExit\(main\(\)\)\n\Z')

    def test_the_last_muon_bin_counts(self):
        one, got = np.ones(205), np.ones(205)
        got[[0, -1]] = 1.05, 0.9
        self.assertAlmostEqual(M.muon_numbers("res005", got, one, one)["largest_residual"]["value"], -0.1, places=12)

    def test_a_difference_where_the_other_is_empty(self):
        self.assertEqual((M.relative([1, 0], [1, 0]), M.relative([1, 1], [1, 0])), (0.0, float("inf")))


if __name__ == "__main__":
    unittest.main()
