"""newbins.py on made-up events, against sums and formulas written a second way; the spreads and the run-period term also against
version 2's own functions if NDU names the repository's nd-unfolding folder. python3 test_newbins.py"""
import contextlib, io, json, os, sys, tempfile, unittest
from pathlib import Path
try:
    import h5py
except ImportError:                                          # the hosted runner has none; the login step counts the tests that ran
    if __name__ == "__main__":
        class NoH5py(unittest.TestCase):
            def test_skipped(self):
                self.skipTest("h5py isn't installed here")
        unittest.main()
    raise
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import made_up, newbins  # noqa: E402

MUON = {"pt": [0, .075, .325, .7, 4.5], "pz": [1.5, 5, 20, 60]}
HAD = {"eavail": [0, .1, .5, 100], "W": [0, 1.2, 1.8, 100]}


def second_way(folder: Path, edges: dict | None):
    """Every value by np.histogramdd over events, no shared code with newbins."""
    k = json.loads((folder / "constants.json").read_text())
    with h5py.File(folder / "events.h5") as f:
        ev = {a: f[a][:] for a in (*newbins.AXES, "cell")}
    with h5py.File(folder / "factors.h5") as f:
        names, cells, phi = [s.decode() for s in f["names"][:]], f["cells"][:], f["phi"][:]
    w = {}
    for p in (folder / "weights").iterdir():
        with h5py.File(p) as f:
            w.update({m: f[m][:].astype(float) for m in f})
    on = ev["cell"] >= 0
    where = np.searchsorted(cells, ev["cell"][on])
    def hist(value, keep):
        if edges is None:
            return np.array([value[np.array(k["region_of_fine_cell"])[ev["cell"][keep]] == r].sum() for r in range(16)])
        return np.histogramdd(np.array([ev[a][keep].astype(float) for a in edges]).T, bins=list(edges.values()), weights=value)[0].ravel()
    x = {m: hist(w[m][on] * phi[i][where], on) for i, m in enumerate(names)}
    row = np.digitize(ev["pt"][~on].astype(float), k["pt_edges_fine"]) - 1
    muon = bool(edges) and set(edges) <= {"pt", "pz"}
    if muon:
        for m, factor in (k.get("own_factor_by_pt") or {}).items():
            x[m] = x[m] + hist(w[m][~on] * np.array(factor)[row], ~on)
    extra = hist(w["central"][~on] * np.array(k["factor_by_pt"])[row], ~on) if muon else 0
    row = np.digitize(ev["pt"][on].astype(float), k["pt_edges_fine"]) - 1
    f = hist(w["central"][on] * np.array(k["factor_by_pt"])[row], on) + extra if muon else x["central"]
    return x, (extra, f), k, (w["central"][on] * phi[names.index("central")][where], ev, on)


def hist_in(value, reg, ev, on, edges):
    """The part of each bin inside the sixteen cells."""
    if edges is None:
        return np.array([value[reg == R].sum() for R in range(16)])
    return np.histogramdd(np.array([ev[a][on].astype(float) for a in edges]).T, bins=list(edges.values()), weights=np.where(reg >= 0, value, 0.))[0].ravel()


def dev(X, mean):
    return X - mean


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        cls.p = Path(cls.t.name) / "package"
        made_up.make(cls.p)

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def go(self, edges, name, *more):
        out = Path(self.t.name) / f"{name}.npz"
        out.unlink(missing_ok=True)
        if edges is None:
            how = ["--sixteen"]
        else:
            (Path(self.t.name) / "b.json").write_text(json.dumps(edges))
            how = ["--edges", str(Path(self.t.name) / "b.json")]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            newbins.main([str(self.p), *how, "--out", str(out), "--processes", "2", *more])
        return np.load(out), said.getvalue()

    def compare(self, edges, name):
        z, said = self.go(edges, name)
        x, (extra, f), k, (value, ev, on) = second_way(self.p, edges)
        for m, v in zip(z["names"], z["X"]):
            np.testing.assert_allclose(v, x[m], rtol=1e-12)
        c, g = x["central"], k["groups"]
        s = f / c
        np.testing.assert_allclose(z["f"], f, rtol=1e-12)
        want = {"statistics": sum(np.outer(d, d) for d in dev(np.array([x[m] for m in g["statistics"]]), np.mean([x[m] for m in g["statistics"]], 0))) / 29}
        fw = np.array(k["flux_weights"]) / sum(k["flux_weights"])
        F = np.array([x[m] for m in g["flux"]["Flux"]])
        want["flux"] = np.einsum("u,ui,uj->ij", fw, F, F) - np.outer(fw @ F, fw @ F)
        for t in ("interaction", "detector", "shifted_kinematics", "response"):
            want[t] = 0
            for band in g[t].values():
                if len(band) == 2:
                    h = (x[band[0]] - x[band[1]]) / 2
                    want[t] = want[t] + np.outer(h, h)
                else:
                    want[t] = want[t] + sum(np.outer(x[a] - x[b], x[a] - x[b]) for a in band for b in band) / (2 * len(band) ** 2)
        want["normalization"] = np.outer(.014 * c, .014 * c)
        want["starting_shape"] = sum(np.outer(q, q) for q in (c * (x[m] - x["tune_v1"]) / x["tune_v1"] for m in g["starting_shape"]))
        e = k["period_exposure"]; r = {q: x["period_" + q] / x["truth_" + q] for q in e}
        m = sum(e[q] * r[q] for q in e); n2 = sum(v * v for v in e.values())
        want["run_periods"] = n2 / (1 - n2) * sum(e[q] * np.outer(c * (r[q] - m) / m, c * (r[q] - m) / m) for q in e)
        if edges and set(edges) <= {"pt", "pz"}:           # flux and interaction hold these events themselves; the others get the bin's factor
            own = ("flux", "interaction") if k.get("own_factor_by_pt") else ()
            want = {t: C if t in own else C * np.outer(s, s) for t, C in want.items()}
        else:
            np.testing.assert_allclose(s, 1, rtol=1e-12)
        total = sum(want.values())
        W = np.zeros((c.size, 16)); reg = np.array(k["region_of_fine_cell"])[ev["cell"][on]]
        for R in range(16):
            u = np.where(reg == R, value, 0.0)
            W[:, R] = (np.eye(16)[R] * u.sum() if edges is None else np.histogramdd(np.array([ev[a][on].astype(float) for a in edges]).T, bins=list(edges.values()), weights=u)[0].ravel()) / u.sum()
        want["scaling"] = W @ np.array(k["scaling_16"]) @ W.T * np.outer(s, s)
        out = 1 - hist_in(value, reg, ev, on, edges) / c
        np.testing.assert_allclose(z["share_outside_cells"], out, atol=1e-12)
        sig = np.sqrt(np.diag(total + want["scaling"]))
        no = out > .01
        want.update(total=total + want["scaling"], without_scaling=total)
        for t, C in want.items():
            got = z["V_" + t]
            if t in ("scaling", "total"):
                self.assertTrue(np.isnan(got[no]).all() and np.isnan(got[:, no]).all(), t)
                got, C, q = got[~no][:, ~no], C[~no][:, ~no], sig[~no]
            else:
                q = sig
            self.assertTrue(np.isfinite(got).all(), t)
            self.assertLess((np.abs(got - C) / np.outer(q, q)).max(), 1e-9, t)
        for i in range(c.size):
            self.assertEqual(str(z["labels"][i]).startswith("no scaling"), bool(no[i]))
        return z, said, extra / f

    def by_number(self, number, name, *more):
        np.save(Path(self.t.name) / "n.npy", number)
        out = Path(self.t.name) / f"{name}.npz"
        out.unlink(missing_ok=True)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            newbins.main([str(self.p), "--bin-numbers", str(Path(self.t.name) / "n.npy"), "--out", str(out), "--processes", "2", *more])
        return np.load(out), said.getvalue()

    def events(self):
        k = json.loads((self.p / "constants.json").read_text())
        with h5py.File(self.p / "events.h5") as f:
            ev = {a: f[a][:] for a in (*newbins.AXES, "cell")}
        return ev, np.where(ev["cell"] >= 0, np.array(k["region_of_fine_cell"])[ev["cell"]], -1), k

    def other_constants(self, change):
        """The package with changed constants, for one test."""
        p = self.p / "constants.json"
        old = p.read_text()
        self.addCleanup(p.write_text, old)
        k = json.loads(old)
        change(k)
        p.write_text(json.dumps(k))

    def test_own_weights_without_q3_or_W(self):
        """With own factors flux and interaction change in muon bins and nothing else does; without them every term gets the bin's factor."""
        new, said = self.go(MUON, "own")
        self.assertIn("except for flux and interaction", said)
        had = self.go(HAD, "had")[0]["V_total"]
        self.other_constants(lambda k: k.update(own_factor_by_pt=None))
        old, said, share = self.compare(MUON, "none")
        self.assertNotIn("except for", said)
        self.assertIn("TRIAL", said)
        self.assertGreater(share.max(), .05)
        for t in ("flux", "interaction", "statistics", "detector", "shifted_kinematics", "response", "normalization", "starting_shape", "run_periods", "scaling"):
            differ = np.nanmax(np.abs(new[f"V_{t}"] - old[f"V_{t}"])) / np.nanmax(np.abs(old[f"V_{t}"]))    # nan: no scaling there
            self.assertTrue(differ > 1e-3 if t in ("flux", "interaction") else differ == 0, (t, differ))
        np.testing.assert_array_equal(new["f"], old["f"])
        # the package's own test has to notice the old way: far beyond its limits D and F (1e-9 of the two uncertainties) and E (1e-4 of the term's own)
        sd = {t: np.sqrt(np.diag(new[f"V_{t}"])) for t in ("flux", "interaction", "without_scaling")}
        q = np.outer(sd["without_scaling"], sd["without_scaling"])
        for t in sd:
            self.assertGreater(np.nanmax(np.abs(new[f"V_{t}"] - old[f"V_{t}"]) / q), 1e-6, t)
            self.assertGreater(np.nanmax(np.abs(np.sqrt(np.diag(old[f"V_{t}"])) / sd[t] - 1)), 1e-3, t)
        np.testing.assert_array_equal(self.go(HAD, "had")[0]["V_total"], had)

    def test_the_old_way_is_never_the_default(self):
        self.other_constants(lambda k: k.pop("own_factor_by_pt"))
        with self.assertRaises(SystemExit) as e:
            self.go(MUON, "x")
        self.assertIn("doesn't hold the factors", str(e.exception))
        self.go(HAD, "y")

    def test_own_factors_for_other_unfoldings_are_refused(self):
        self.other_constants(lambda k: k["own_factor_by_pt"].pop("Flux_3"))
        with self.assertRaises(SystemExit) as e:
            self.go(MUON, "x")
        self.assertIn("own factors for other unfoldings", str(e.exception))
        self.go(HAD, "y")                                     # bins with E_avail don't use them

    def test_published_muon_bins(self):
        z, said, share = self.compare(MUON, "muon")
        self.assertGreater(share.max(), .05)
        self.assertIn("WARNING: bin", said)
        self.assertEqual(set(z["labels"]) - {newbins.NO_SCALING}, {newbins.CARRIED})
        np.testing.assert_allclose(z["share_undefined"], share, atol=1e-13)

    def test_sixteen(self):
        z, said, _ = self.compare(None, "sixteen")
        self.assertEqual(set(z["labels"]), {newbins.AS_OURS})
        self.assertIn(f'"{newbins.AS_OURS}": all bins', said)
        D = np.array(self.events()[2]["scaling_16"])
        np.testing.assert_allclose(z["V_scaling"], D, rtol=1e-12)

    def test_bins_of_ones_own(self):
        z, said, _ = self.compare(HAD, "had")
        self.assertEqual(set(z["labels"]), {newbins.CARRIED, newbins.NO_SCALING, newbins.AS_OURS})   # made-up bins (0,0): whole cells
        self.assertIn("are left out", said)
        self.assertIn("bins in: eavail,W", said)
        self.compare({"pt": [0, .5, 1, 4.5]}, "own_pt")

    def test_a_bin_that_uses_eavail_never_holds_events_without_q3_or_W(self):
        for edges in ({"eavail": [0, .1, .5, 100]}, {"pt": [0, .15, 4.5], "eavail": [0, .1, 100]}):
            z, _, _ = self.compare(edges, "ea")
            self.assertEqual(z["share_undefined"].max(), 0)

    def test_whole_cells_with_undefined_events_are_not_ours(self):
        z, _, share = self.compare({"pt": [.55, 4.5]}, "upper")
        self.assertGreater(share[0], 0)
        self.assertEqual(list(z["labels"]), [newbins.CARRIED])

    def test_sums_of_whole_cells_give_the_sum_of_our_own_matrix(self):
        ev, region, _ = self.events()
        number = np.where(region >= 0, region // 4, -1)
        z, _ = self.by_number(number, "sums", "--quantity", "pt, pz, eavail, W")
        self.assertEqual(set(z["labels"]), {newbins.AS_OURS})
        S = np.kron(np.eye(4), np.ones(4))
        one, _ = self.go(None, "sixteen_again")
        for t in ("scaling", "statistics", "flux", "interaction", "shifted_kinematics"):       # starting shape and run periods are ratios
            np.testing.assert_allclose(z["V_" + t], S @ one["V_" + t] @ S.T, rtol=1e-9, atol=1e-12 * np.abs(z["V_" + t]).max())

    def test_labels_of_bin_numbers(self):
        ev, region, _ = self.events()
        half = np.where(region == 3, np.arange(region.size) % 2, np.where(region == 5, 2, np.where(ev["cell"] >= 0, np.where(region < 0, 3, -1), -1)))
        half[(region == 5) & (np.arange(region.size) % 50 == 0)] = 5                 # bin 4 stays empty
        z, said = self.by_number(half, "half", "--quantity", "energy transfer")
        T = "; " + newbins.UNTESTED
        self.assertEqual(list(z["labels"]), [newbins.CARRIED + T, newbins.CARRIED + T, newbins.CARRIED + T, newbins.NO_SCALING + T, newbins.EMPTY, newbins.CARRIED + T])
        self.assertIn("bins in: energy transfer", said)
        nan = np.isnan(np.diag(z["V_total"])), np.isnan(np.diag(z["V_without_scaling"]))
        self.assertEqual([list(np.flatnonzero(q)) for q in nan], [[3, 4], [4]])
        s = np.sqrt(np.diag(z["V_scaling"])[:2]) / z["f"][:2]
        self.assertAlmostEqual(s[0], s[1], places=12)                                 # inside one cell: the cell's own

    def test_a_ratio_to_nothing_gets_a_warning(self):
        k = json.loads((self.p / "constants.json").read_text())
        with h5py.File(self.p / "factors.h5") as f:
            x = {s.decode(): np.array([2., 3., 0.]) * (1 + 1e-3 * i) for i, s in enumerate(f["names"][:])}
        for name, term in ((None, ""), ("truth_PB", "run-period"), ("tune_v1", "starting-shape")):
            y = {**x, name: x[name] * [1, 0, 1]} if name else x
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                newbins.terms(y, k)
            self.assertEqual(said.getvalue(), f"WARNING: bin 1 holds no weight of {name}: its {term} term means nothing\n" if name else "")

    def test_a_bin_with_only_undefined_events_has_no_uncertainty(self):
        ev, region, _ = self.events()
        number = np.where(ev["cell"] < 0, 1, 0)
        z, _ = self.by_number(number, "only", "--quantity", "muon angle", "--muon-only")
        self.assertEqual(str(z["labels"][1]), newbins.EMPTY)
        self.assertTrue(np.isnan(z["V_total"][1]).all() and z["f"][1] > 0)

    def test_muon_bin_numbers_equal_edges(self):
        ev, _, _ = self.events()
        number, _ = newbins.bins_from_edges(ev, MUON, {"pt": [0, 4.5], "pz": [1.5, 60]})
        a, _ = self.go(MUON, "e1")
        for more in (["--quantity", "pt,pz"], ["--quantity", "muon momenta", "--muon-only"]):
            b, _ = self.by_number(number, "e2", *more)
            for t in ("f", "V_total", "V_without_scaling"):
                np.testing.assert_array_equal(a[t], b[t])

    def test_bin_numbers_refused(self):
        ev, _, _ = self.events()
        number = np.zeros(ev["cell"].size, int)
        for more in ([], ["--quantity", " "], ["--quantity", "muon angle"], ["--quantity", "eavail"], ["--quantity", "pt,eavail", "--muon-only"]):
            with self.assertRaises(SystemExit, msg=str(more)):
                self.by_number(number, "no", *more)

    def test_refusals(self):
        for bad in ({"pt": [0, 5]}, {"pt": [1, .5]}, {"mass": [0, 1]}, {}, {"pt": [0]}):
            with self.assertRaises(SystemExit, msg=str(bad)):
                self.go(bad, "bad")

    def test_a_missing_unfolding_is_refused_and_missing_replicas_are_counted(self):
        f = self.p / "weights" / "w2.h5"
        f.rename(self.p / "w2.away")
        try:
            _, said = self.go({"pz": [1.5, 5, 60]}, "part")
            self.assertIn("15 of 30 statistical replicas", said)
        finally:
            (self.p / "w2.away").rename(f)
        f = self.p / "weights" / "w0.h5"
        f.rename(self.p / "w0.away")
        try:
            with self.assertRaises(SystemExit):
                self.go({"pz": [1.5, 5, 60]}, "part2")
        finally:
            (self.p / "w0.away").rename(f)

    @unittest.skipUnless(os.environ.get("NDU"), "NDU isn't set")
    def test_version_2s_own_formulas(self):
        sys.path.insert(0, os.environ["NDU"])
        import fd_ct_5b_audit as au, s1_assemble as sa
        r = np.random.default_rng(3); X = r.uniform(1, 2, (7, 5)); w = r.uniform(0, 1, 7)
        np.testing.assert_allclose(newbins.spread(X, w), sa.mat_cov(X, w), rtol=1e-12)
        np.testing.assert_allclose(newbins.spread(X), sa.mat_cov(X), rtol=1e-12)
        z, _ = self.go(MUON, "muon2"); x = dict(zip(z["names"], z["X"])); e = json.loads((self.p / "constants.json").read_text())["period_exposure"]
        P, _ = au.p_block({q: x["period_" + q] / x["truth_" + q] for q in e}, e)
        np.testing.assert_allclose(z["V_run_periods"], P * np.outer(z["f"], z["f"]), rtol=1e-11)


if __name__ == "__main__":
    unittest.main(verbosity=1)
