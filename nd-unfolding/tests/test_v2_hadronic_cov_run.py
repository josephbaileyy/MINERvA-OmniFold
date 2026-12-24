"""HADRONIC-COV-135's runner on V2-COVCMP's small made-up world: every file in its real format, and no real result opened."""
import contextlib
import functools
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import test_v2_covcmp_run as W
import v2_covcmp as v
import v2_covcmp_run as R
import v2_hadronic_cov as h
import v2_hadronic_cov_run as N
from replica_noise import replica_noise

s1, sha = v.s1, R.sha
#: the hadronic cells of each spectrum's bin, for plain sums
AXES = {"eavail": "e", "q3": "q", "w": "w", "eavail_q3": "eq", "eavail_w": "ew"}


class World(W.World):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for p in (mock.patch.object(N, "replica_noise", functools.partial(replica_noise, n_errors=2000, n_redraws=8)), mock.patch.object(v, "SPARE_REPLICAS", 10)):
            cls.enterClassContext(p)                           # 24 made-up replicas: the single spectra get a joint test, the pairs don't
        code = {"nd-unfolding/v2_hadronic_cov.py": sha((W.ND / "v2_hadronic_cov.py").read_bytes())}
        cls.doc = {"schema": "hadronic-cov-empty/1", "definition": "135", "weights_sha256": N.WEIGHTS, "check": {"equal": True}, "code_sha256": code,
                   "empty": {"eavail": [], "q3": [], "w": [], "eavail_q3": [42], "eavail_w": []}}
        (cls.d / "empty.json").write_text(json.dumps(cls.doc))
        # V2-COVCMP's own program makes the sixteen cells' committed numbers
        a = {"reruns": cls.d / "reruns", "originals": cls.d / "originals", "s1-assembly": cls.d / "s1.npz", "half2d": cls.d, "out": cls.d / "covcmp"}
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert R.main([x for k, p in a.items() for x in (f"--{k}", str(p))] + ["--jobs", "2"]) == 0, log.getvalue()
        raw = (cls.d / "covcmp" / "readout.json").read_bytes()
        cls.enterClassContext(mock.patch.dict(N.PINS, {"sixteen": (str(cls.d / "covcmp/readout.json"), sha(raw)), "declaration": cls.declaration()}))

    @classmethod
    def declaration(cls):
        (cls.d / "declaration.md").write_text("made up\n")
        return str(cls.d / "declaration.md"), sha(b"made up\n")

    def go(self, out="stopped", jobs=1, pins=None, empty="empty.json", tracked=True, sixteen=None, **where):
        a = {"reruns": self.d / "reruns", "s1-assembly": self.d / "s1.npz", "out": self.d / out, **where}
        log, path, real = io.StringIO(), str(self.d / empty), R.git
        git = lambda *x: ([path] if tracked else []) if x[0] == "ls-files" else real(*x)  # noqa: E731
        with mock.patch.object(R, "PINS", {**self.pins, **(pins or {})}), mock.patch.object(N, "EMPTY", path), mock.patch.object(R, "git", git), \
                mock.patch.dict(N.PINS, {"sixteen": sixteen} if sixteen else {}), contextlib.redirect_stdout(log):
            rc = N.main(["run"] + [x for k, p in a.items() for x in (f"--{k}", str(p))] + ["--jobs", str(jobs)])
        return rc, log.getvalue()


class Run(World):
    def plain(self, tune, s, i):
        """One bin at one tune by plain sums over the made-up histograms: everything that the table must hold."""
        at = dict(zip(AXES[s], np.unravel_index(i, [{"e": 7, "q": 7, "w": 6}[a] for a in AXES[s]])))
        cut = (slice(None), slice(None), *(at.get(a, slice(None)) for a in "eqw"))
        vol = v.VOLUME.reshape(v.SHAPE)

        def x(name, key="X"):
            f, a = self.scale.get(name), self.hist[name][key] * vol
            return float((a if f is None else a * f[W.PARENT][:, None, None, None, None])[cut].sum())
        w = s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
        w, toys = w / w.sum(), W.TOYS[tune]
        X, T = (np.array([x(f"ll5d_{tune}_toy_all_{n}", k) for n in toys]) for k in "XT")
        c, F = x(f"ll5d_{tune}_central_T"), x("data_b-_j-.union.npz")
        var = (0.014 * c) ** 2 + np.var([x(f"ll5d_{tune}_stat_{b}") for b in range(1, W.N_STAT + 1)], ddof=1)
        var += sum((x(f"L-5D-PV_e_{g}.union.npz") / x("L-5D-PV_e_tune_v1.union.npz") - 1) ** 2 for g in R.VERTICES) * c ** 2
        for b, n in W.BANDS.items():
            B, p = np.array([x(f"ll5d_{tune}_block_{b}_{k}") for k in range(n)]), (w if b == s1.FLUX else np.full(n, 1 / n))
            var += p @ (B - p @ B) ** 2
        shift = {}
        for b in s1.LATERAL_BANDS:
            k = int(np.argmax(np.abs(self.delta[b])))
            shift[b] = np.sign(self.delta[b][k]) * (x(f"lat_{b}_1_b-_j-.union.npz") - x(f"lat_{b}_0_b-_j-.union.npz")) / 2 * c / F
            var += shift[b] ** 2
        d = [self.draws[f"ll5d_{tune}_toy_all_{n}"] for n in toys]
        E = np.array([(a + sum(e["lateral_s"][b] * shift[b] for b in shift)) * (1 + 0.014 * e["normalization_z"]) for a, e in zip(X, d)]) - T
        return {"bias": (X - T).mean() / T.mean(), "spread": E.std(ddof=1) / T.mean(), "sigma": var ** 0.5 / T.mean(),
                "noise_free_bias": c / x(f"ll5d_{tune}_central_T", "T") - 1, "covered": (np.abs(E) <= var ** 0.5).sum()}

    def test_the_whole_run(self):
        calls, real = {}, N.replica_noise

        def noise(at, seed, low_counts, low_joint=None):
            got = real(at, seed, low_counts, low_joint)
            calls[seed] = (list(low_counts), low_joint, got)
            return got
        with mock.patch.object(N, "replica_noise", noise):
            rc, log = self.go("out", jobs=2)
        self.assertEqual(rc, 0, log)
        self.assertEqual(self.go("again")[0], 0)
        out = {p.name: p.read_text() for p in (self.d / "out").iterdir()}
        self.assertEqual(out, {p.name: p.read_text() for p in (self.d / "again").iterdir()})
        self.assertEqual(sorted(out), ["bins.tsv", "controls.json", "readout.json"])
        for name, text in out.items():
            self.assertIn(f"{sha(text.encode())}  {name}", log)
        self.assertFalse([x for ln in out["bins.tsv"].splitlines()[1:] for x in ln.split("\t") if "." in x and len(x) > 8 and x in log])
        rows, r, c = R.rows_of(out["bins.tsv"].encode()), json.loads(out["readout.json"]), json.loads(out["controls.json"])
        self.assertEqual({k: x["pass"] for k, x in c["controls"].items() if k != "classes"}, dict.fromkeys("123456", True))
        for name in ("nd-unfolding/v2_hadronic_cov_run.py", "nd-unfolding/v2_hadronic_cov.py", "nd-unfolding/replica_noise.py", "nd-unfolding/sigma_units.py", "nd-unfolding/v2_covcmp.py"):
            self.assertEqual(c["code_sha256"][name], sha((v.REPO / name).read_bytes()))
        self.assertEqual(len(rows), 111)
        self.assertEqual([(x["spectrum"], x["bin"], x["eavail_bin"], x["q3_bin"], x["w_bin"]) for x in rows if x["state"] != "tested"], [("eavail_q3", "42", "6", "0", "-")])
        by = {(x["spectrum"], int(x["bin"])): x for x in rows}
        for s, some in {"eavail": (0, 6), "q3": (0, 3), "w": (5,), "eavail_q3": (0, 41, 43, 48), "eavail_w": (7, 41)}.items():
            for i in some:
                for t in v.TUNES:
                    for k, y in self.plain(t, s, i).items():
                        self.assertAlmostEqual(float(by[s, i][f"{t}_{k}"]), y, delta=1e-9 * abs(y) + 1e-13, msg=(s, i, t, k))
        for s, x in r["spectra"].items():
            single = s in h.SINGLE
            self.assertEqual((x["joint"] != "not evaluated", x["tested"], x["limit_joint"]), (single, h.N_BINS[s] - len(self.doc["empty"][s]), 0.005))
            for j, t in enumerate(v.TUNES):
                y = x["tunes"][t]
                self.assertEqual(y["seeds"], {"target": 4_850_510 + 100 * j + 10 * list(h.SPECTRA).index(s), "noise": 4_850_710 + 100 * j + 10 * list(h.SPECTRA).index(s)})
                self.assertTrue(all((z is not None) == single for z in y["joint"].values()), (s, t))
                mine = [z for z in rows if z["spectrum"] == s and z["state"] == "tested"]
                low, low_joint, noise_of = calls[y["seeds"]["noise"]]              # what the noise was asked for, and where its two numbers went
                self.assertEqual((low, low_joint), ([int(z[f"{t}_largest_low_count"]) for z in mine], y["joint"]["largest_low_count"]))
                for column, k in (("without", "bins_without"), ("with", "bins_with")):
                    self.assertEqual([float(z[f"{t}_chance_low_{column}_noise"]) for z in mine], noise_of[k])
                    self.assertEqual(y["joint"][f"chance_low_{column}_noise"], noise_of[f"joint_{column}"])
                self.assertNotEqual(noise_of["bins_without"], noise_of["bins_with"])
                if single:
                    self.assertLess(y["joint"]["target_used"], y["joint"]["target"])
                    self.assertEqual(y["joint"]["largest_low_count"], v.null.flag_count(y["joint"]["target_used"], 300, 0.005))
                    self.assertNotEqual(y["joint"]["largest_low_count"], v.null.flag_count(y["joint"]["target"], 300, 0.005))
                    self.assertEqual(y["joint"]["low"], y["joint"]["covered"] <= y["joint"]["largest_low_count"])
                big = max(mine, key=lambda z: abs(float(z[f"{t}_bias"]) / float(z[f"{t}_sigma"])))
                self.assertEqual((y["largest_bias"]["bin"], y["largest_bias"]["bias"]), (int(big["bin"]), float(big[f"{t}_bias"])))
                self.assertEqual(y["lowest_fraction"]["covered"], min(int(z[f"{t}_covered"]) for z in mine))
                for z in mine:                                 # 7 made-up pseudo-experiments: every count is at or below the low count of 300
                    self.assertEqual(z[f"{t}_low"], "yes" if int(z[f"{t}_covered"]) <= int(z[f"{t}_largest_low_count"]) else "no")
                    self.assertEqual(int(z[f"{t}_largest_low_count"]), v.null.flag_count(float(z[f"{t}_target_used"]), 300, 0.025 / (20 if single else 91)))
        g18, ar23 = ([calls[n][0] for n in N.NOISE_SEEDS[t]] for t in ("g18", "ar23"))
        self.assertNotEqual(g18, ar23)                         # so that one tune's low counts can't stand in for the other's
        with self.assertRaises(v.Stop):
            N.run(mock.Mock(out=self.d / "out"))               # one run into one directory

    def stops(self, word, **k):
        rc, log = self.go(**{"out": "stopped", **k})
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + word)
        self.assertFalse((self.d / "stopped").exists())

    def test_the_list_of_empty_bins(self):
        no_read = mock.patch.object(R, "read_all", side_effect=AssertionError("a member was read"))
        with no_read:
            self.stops("not committed", tracked=False)
            for word, change in (("not the 135 MeV list", {"definition": "139"}), ("not the 135 MeV list", {"check": {"equal": False}}), ("other arithmetic", {"code_sha256": {}}),
                                 ("other spectra or bins", {"empty": {**self.doc["empty"], "w": [6]}})):
                (self.d / "bad.json").write_text(json.dumps({**self.doc, **change}))
                self.stops(word, empty="bad.json")

    def test_an_unlisted_empty_bin_is_not_evaluated(self):
        (self.d / "none.json").write_text(json.dumps({**self.doc, "empty": {s: [] for s in h.SPECTRA}}))
        rc, log = self.go("unlisted", empty="none.json")
        self.assertEqual(rc, 0, log)
        x = json.loads((self.d / "unlisted/readout.json").read_text())["spectra"]["eavail_q3"]
        self.assertEqual((x["empty"], x["not_evaluated"], x["tested"], x["joint"]), ([], [42], 48, "not evaluated"))

    def test_no_joint_test_if_a_condition_fails_at_one_tune(self):
        real, n = v.conditioning, []

        def fails_at_ar23(C, n_stat):
            out = real(C, n_stat)
            if len(C) != 16:                                   # the sixteen cells are control 5's
                n.append(1)
                out["holds"] = len(n) % 2 == 1                 # G18 first, then AR23, for each spectrum
            return out
        with mock.patch.object(v, "conditioning", fails_at_ar23):
            rc, log = self.go("one-tune")
        self.assertEqual((rc, len(n)), (0, 10), log)
        for s, x in json.loads((self.d / "one-tune/readout.json").read_text())["spectra"].items():
            self.assertEqual((x["joint"], [x["tunes"][t]["joint"]["covered"] for t in v.TUNES]), ("not evaluated", [None, None]), s)

    def test_a_very_small_bin_keeps_the_joint_test(self):
        real = R.read_all

        def small(*a):
            got = real(*a)
            for g in got.values():
                for k in ("X", "T"):
                    if k in g:
                        g[k]["w"][2] *= 1e-7
            return got
        self.assertEqual(self.go("as-made")[0], 0)
        seen = []                                              # the target and the noise get every bin in units of its own sigma

        def watched(f):
            def g(at, *a, **k):
                seen.append((f.__name__ if hasattr(f, "__name__") else "noise", float(np.abs(np.diag(at["C"]) - 1).max()) < 1e-12))
                return f(at, *a, **k)
            return g
        with mock.patch.object(R, "read_all", small), mock.patch.object(v, "targets", watched(v.targets)), mock.patch.object(N, "replica_noise", watched(N.replica_noise)):
            rc, log = self.go("small")
        self.assertEqual(rc, 0, log)
        self.assertEqual(sorted(seen), [("noise", True)] * 10 + [("targets", True)] * 10)
        a, b = (json.loads((self.d / f"{n}/readout.json").read_text())["spectra"] for n in ("as-made", "small"))
        for t in v.TUNES:
            x, y = a["w"]["tunes"][t], b["w"]["tunes"][t]
            self.assertEqual([z["conditioning"]["rank_in_cross_sections"] for z in (x, y)], [6, 5])      # the earlier form would have cancelled the test
            self.assertEqual((y["conditioning"]["rank"], y["conditioning"]["holds"]), (6, True))
            self.assertEqual([y["joint"][k] for k in ("covered", "low")], [x["joint"][k] for k in ("covered", "low")])
            self.assertAlmostEqual(y["joint"]["target"], x["joint"]["target"], delta=0.002)
        self.assertEqual({s: x for s, x in a.items() if s != "w"}, {s: x for s, x in b.items() if s != "w"})

    def test_a_negative_central_value_at_one_place(self):
        real = R.read_all
        for i, name in enumerate(("data_b-_j-.union.npz", "ll5d_g18_central_T", "ll5d_ar23_central_T")):
            def one_negative(*a, name=name):
                got = real(*a)
                got[name]["X"]["w"][2] *= -1
                return got
            with mock.patch.object(R, "read_all", one_negative):
                rc, log = self.go(f"negative-{i}")
            self.assertEqual(rc, 0, log)
            x = json.loads((self.d / f"negative-{i}/readout.json").read_text())["spectra"]
            self.assertEqual((x["w"]["not_evaluated"], x["w"]["tested"], x["w"]["joint"], x["q3"]["not_evaluated"]), ([2], 5, "not evaluated", []), name)

    def test_control_5_stops(self):
        good = json.loads(Path(N.PINS["sixteen"][0]).read_text())
        key = "sixteen_cells_from_the_reruns_no_verdict"
        for word, k, f in (("other counts", "counts", lambda a: [a[0] + 1, *a[1:]]), ("other counts", "joint_count", lambda a: 3), ("another uncertainty", "sigma", lambda a: [a[0] * (1 + 1e-8), *a[1:]]),
                           ("another bias", "bias", lambda a: [a[0] + 1e-11, *a[1:]])):
            bad = json.loads(json.dumps(good))
            bad[key]["ar23"][k] = f(bad[key]["ar23"][k])
            raw = json.dumps(bad).encode()
            (self.d / f"bad-{k}.json").write_bytes(raw)
            with mock.patch.object(N, "measure", side_effect=AssertionError("the test began")):
                self.stops("control 5: " + word, sixteen=(str(self.d / f"bad-{k}.json"), sha(raw)))

    def test_a_changed_file_stops(self):
        p = self.d / "reruns/run/ll5d_g18_stat_3/ll5d_g18_stat_3.npz"
        keep = p.read_bytes()
        self.addCleanup(p.write_bytes, keep)
        p.write_bytes(keep + b"x")
        self.stops("control 1: .* not at its sha256")

    def test_no_text_of_an_unexpected_error(self):
        with mock.patch.object(N, "measure", side_effect=ValueError("covered 12 of 300")):
            rc, log = self.go()
        self.assertEqual(rc, 3)
        self.assertNotIn("300", log)


class Empty(unittest.TestCase):
    def test_the_step(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            d, shape = Path(d), (*v.MUON, *h.HADRONIC)
            all_cells = np.arange(int(np.prod(shape)))
            had = np.unravel_index(all_cells, shape)
            x139, x135 = all_cells[~((had[2] == 6) & (had[3] == 0))], all_cells[~((had[2] == 6) & (had[3] <= 1))]
            n = x139.size
            x135 = np.concatenate([x135, np.full(n - x135.size, -1)])
            pins, sums = {}, {}
            for name, x in (("table", x139), ("weights", x135)):
                sums[name], _ = W.savez(d / f"{name}.npz", fine_index=x, w_unfolded=np.array([object()], dtype=object) if name == "weights" else np.ones(1))
            lists = {N.NAMES139[s]: {"empty": [42] if s == "eavail_q3" else []} for s in h.SPECTRA}
            for name, text in (("empty139", json.dumps({"binnings": lists})), ("declaration", "x")):
                (d / name).write_text(text)
                pins[name] = (str(d / name), sha(text.encode()))

            def go(out, **more):
                with mock.patch.dict(N.PINS, {**pins, **more}), mock.patch.object(N, "WEIGHTS", sums["weights"]), mock.patch.object(N, "TABLE139", sums["table"]), \
                        mock.patch.object(N, "ROWS", n), mock.patch.object(R, "code_record", lambda: {"code_sha256": {}, "commit": "0"}), contextlib.redirect_stdout(io.StringIO()) as log:
                    return N.main(["empty", "--weights", str(d / "weights.npz"), "--table139", str(d / "table.npz"), "--out", str(d / out)]), log.getvalue()
            rc, log = go("out")                                # the weights column can't even be loaded: only fine_index is
            self.assertEqual(rc, 0, log)
            self.assertEqual(json.loads((d / "out/empty.json").read_text())["empty"], {"eavail": [], "q3": [], "w": [], "eavail_q3": [42, 43], "eavail_w": []})
            text = json.dumps({"binnings": {**lists, "J-Eav-q3": {"empty": []}}})
            (d / "other").write_text(text)
            rc, log = go("no", empty139=(str(d / "other"), sha(text.encode())))
            self.assertEqual((rc, (d / "no").exists()), (3, False))
            self.assertIn("doesn't give the committed lists", log)


class Pins(unittest.TestCase):
    def test_every_real_pin(self):
        for key, (path, want) in N.PINS.items():
            self.assertEqual(sha((v.REPO / path).read_bytes()), want, key)


class Seeds(unittest.TestCase):
    def test_the_declared_seeds(self):
        text = (v.REPO / N.PINS["declaration"][0]).read_text()
        for x in (*N.SEEDS.values(), *N.NOISE_SEEDS.values()):
            for n in x:
                self.assertEqual(text.count(f"{n:,}"), 1)
        self.assertEqual(sha(text.encode()), N.PINS["declaration"][1])


if __name__ == "__main__":
    unittest.main()
