"""LL5D-139's reading D (hadronic139.py) on the muon step's made-up world: 5 universes, 24 replicas and 7 pseudo-experiments per tune, on the real grids.

    python3 -B nd-unfolding/tests/test_hadronic139.py

Three things the director asked to be shown: the joint tests, the targets and the noise numbers are computed in units of each bin's sigma (``Units``); the
output is written only at the very end (``Ends``); no record exists without both noise numbers of every test (``Complete``).
"""
from __future__ import annotations

import contextlib
import copy
import functools
import io
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parent))
import test_muon139 as M  # noqa: E402
from test_ll5d139 import REPO, bd, digest, fake_pins  # noqa: E402
import hadronic139 as H  # noqa: E402
import test_ens_ll5d_139 as E  # noqa: E402
import replica_noise  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
import v2_hadronic_cov_run as N  # noqa: E402
import v2_regional_shares  # noqa: E402

v, run, tc = M.v, M.run, M.tc
NUCLEONS, POT = 3.0e30, 1.0e21
KEEP = {"eavail": "e", "q3": "q", "w": "w", "eavail_q3": "eq", "eavail_w": "ew"}
NOISE = functools.partial(replica_noise.replica_noise, n_errors=2000, n_redraws=8)
FLAG_COUNT = functools.lru_cache(None)(v.null.flag_count)       # the exact sums are 80% of the time, and the same ones come back in every run


def table_and_ratios(folder, edges):
    """A small kinematics table with some events without q3 or W and some outside the muon range, and one ratio per tune."""
    rng, n = np.random.default_rng(4), 4000
    x = [rng.uniform(e[0], min(e[-1], 8), n).astype(np.float32) for e in edges]
    x[1] = rng.uniform(1.5, 70, n).astype(np.float32)                                  # some beyond 60 GeV/c
    gone = rng.random(n) < 0.05
    x[3][gone] = H.UNDEFINED
    x[4][gone & (rng.random(n) < 0.5)] = H.UNDEFINED
    x[4][~gone & (x[4] < 0.1)] = H.UNDEFINED                                           # W alone
    x[0][:2], x[1][:2] = (edges[0][-1], 0), (edges[1][-1], 1.5)                        # the outer edges belong to the grid
    inside = (x[1] <= 60) & (x[3] != H.UNDEFINED) & (x[4] != H.UNDEFINED)
    c = dict(zip(H.COLUMNS, (*x, np.where(inside, 7, -1), rng.uniform(0.5, 2, n))))
    out = {"table": tc.savez(folder / "table.npz", **c)[0]}
    for k, t in enumerate(v.TUNES):
        rho = 1 + (0.3 + 0.2 * k) * np.sin(np.arange(42) + k)
        (folder / f"ratio-{t}.json").write_text(json.dumps({"schema": "s5e-shape-ratio/1", "axes": [2, 4], "edges": [edges[2].tolist(), edges[4].tolist()], "shape_ratio": rho.tolist()}))
        out[f"ratio_{t}"] = digest(folder / f"ratio-{t}.json")
    return c, out


class World(M.Muon):
    test_the_bins_are_a_second_calculations = test_refusals_before_and_after_the_reading = test_a_file_of_another_definition_or_product_refuses = None

    @staticmethod
    def pair(name, histograms, meta, **um):
        return M.Muon.pair(name, histograms, meta, **{"normalization": {"flux_cv_sha256": M.cls_flux(), "n_nucleons": NUCLEONS, "data_pot": POT}, **um})

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.columns, got = table_and_ratios(cls.d, v.FINE)
        cls.pins = fake_pins(input_npz=cls.npz139, assembly=digest(cls.asm), ratio_g18=got["ratio_g18"], ratio_ar23=got["ratio_ar23"])
        z = {}
        for s, name in N.NAMES139.items():
            x = cls.bins("data_b-_j-", s)
            z |= {f"{name}/f": x[x != 0], f"{name}/cells": np.flatnonzero(x)}
        for p in (mock.patch.object(H, "TABLE", got["table"]), mock.patch.object(H, "N_VECTORS", 20_000), mock.patch.object(v, "SPARE_REPLICAS", 10),
                  mock.patch.dict(H.PINS, {"projection": (str(cls.d / "projection.npz"), tc.savez(cls.d / "projection.npz", **z)[0])}),
                  mock.patch.object(v.null, "flag_count", FLAG_COUNT), mock.patch.object(replica_noise, "replica_noise", NOISE), mock.patch.object(run, "git", lambda *a: ["0" * 40] if a[0] == "rev-parse" else []),
                  mock.patch.object(H.e139, "class_proof", lambda p: {"pass": True}), mock.patch.object(H.e139, "load", lambda p: ({}, {"pass": True})),
                  mock.patch.object(H.e139, "loaded", lambda m: {"pass": True})):
            cls.enterClassContext(p)                                                   # 24 replicas: the single spectra get a joint test, the pairs don't
        assert cls("args").go("muon-step") == 0                                        # the muon step's own record, by its own program

    def args(self):
        """(so that the class can be made before a test runs)"""

    @classmethod
    def bins(cls, name, where, key="X"):
        """One of the five spectra by plain sums; the muon step's sets as in its own tests."""
        if where not in h.SPECTRA:
            return super().bins(name, where, key)
        u, s = cls.hist[name][key], cls.scale.get(name)
        u = (u if s is None else u * s[tc.PARENT][:, None, None, None, None]) * v.VOLUME.reshape(v.SHAPE)
        return np.einsum("abeqw->" + KEEP[where], u).ravel()

    def read(self, out="stopped", pins=None, muon=None, readout=None, **files):
        """The whole program from its command line. ``muon`` and ``readout`` change those records."""
        a = {"producer-repo": self.d, "unfolds": self.d / "unfolds", "unions": self.d / "unions", "root": self.d / "root", "assembly": self.asm, "table": self.d / "table.npz",
             "ratio-g18": self.d / "ratio-g18.json", "ratio-ar23": self.d / "ratio-ar23.json", "out": self.d / out, "expect-pins-sha256": "0" * 64}
        for k in ("class-verdict", "readout", "data-files", "muon"):
            p = self.d / "muon-step" / "muon.json" if k == "muon" else self.d / f"muon-step-{k}.json"
            change = {"muon": muon, "readout": readout}.get(k)
            if change:
                doc = {**json.loads(p.read_text()), **change}
                p = self.d / f"changed-{k}.json"
                p.write_text(json.dumps(doc))
            a[k], a[f"expect-{k}-sha256"] = p, digest(p)
        a.update(files)
        with mock.patch.object(bd, "read_pins", lambda path: pins or self.pins), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = H.main([x for k, y in a.items() for x in (f"--{k}", str(y))])
        return rc, log.getvalue()

    def stops(self, word, **kw):
        rc, log = self.read(**kw)
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + word)
        self.assertFalse((self.d / "stopped").exists())
        return log

    def result(self, out):
        text = (self.d / out / "bins.tsv").read_text()
        rows = run.rows_of(text.encode())
        return rows, *(json.loads((self.d / out / f"{k}.json").read_text()) for k in ("readout", "controls"))


class Whole(World):
    def test_the_whole_reading_is_a_second_calculations(self):
        asked, noise = {}, replica_noise.replica_noise

        def spy(at, seed, low_counts, low_joint=None):
            asked[seed] = (list(low_counts), low_joint, noise(at, seed, low_counts, low_joint))
            return asked[seed][2]
        with mock.patch.object(replica_noise, "replica_noise", spy):
            rc, log = self.read("one")
        self.assertEqual(rc, 0, log)
        self.assertEqual(self.read("two")[0], 0)
        out = {p.name: p.read_text() for p in (self.d / "one").iterdir()}
        self.assertEqual(sorted(out), ["bins.tsv", "controls.json", "readout.json"])
        self.assertEqual(out, {p.name: p.read_text() for p in (self.d / "two").iterdir()})
        self.assertEqual(log.splitlines(), [f"{run.sha(out[n].encode())}  {n}" for n in ("bins.tsv", "readout.json", "controls.json")] + ["LL5D139-HADRONIC written: the values are only in the files"])
        rows, doc, controls = self.result("one")
        self.assertEqual(len(rows), 111)
        listed = json.loads((REPO / H.PINS["empty"][0]).read_text())["binnings"]
        for i, s in enumerate(h.SPECTRA):
            mine, f = [r for r in rows if r["spectrum"] == s], doc["facts"][s]
            empty = listed[N.NAMES139[s]]["empty"]
            self.assertEqual([int(r["bin"]) for r in mine if r["state"] == "empty"], empty)
            self.assertEqual((f["bins"], f["tested"], [x["bin"] for x in f["empty"]]), (len(mine), len(mine) - len(empty), empty))
            on, single = np.setdiff1d(np.arange(len(mine)), empty), s in h.SINGLE
            mine = [mine[j] for j in on]
            for t in v.TUNES:
                with np.errstate(invalid="ignore"):                                    # one bin of E_avail with q3 is empty in every histogram
                    X, T, hat, C = self.by_hand(t, s)
                    free = self.bins(f"ll5d_{t}_central_T", s) / self.bins(f"ll5d_{t}_central_T", s, "T") - 1
                X, T, hat, C = X[:, on], T[:, on], hat[:, on], C[np.ix_(on, on)]
                m, D, sigma = T.mean(axis=0), X - T, np.sqrt(np.diag(C))
                b = D.mean(axis=0) / m
                col = lambda k, t=t, mine=mine: np.array([float(r[f"{t}_{k}"]) for r in mine])  # noqa: E731
                for k, y in {"bias": b, "bias_se": (D - b * T).std(axis=0, ddof=1) / np.sqrt(M.N_TOYS) / m, "bias_in_sigma": D.mean(axis=0) / sigma, "spread": (hat - T).std(axis=0, ddof=1) / m,
                             "sigma": sigma / m, "noise_free_bias": free[on]}.items():
                    np.testing.assert_allclose(col(k), y, rtol=1e-8, atol=1e-13, err_msg=f"{s} {t} {k}")
                np.testing.assert_array_equal(col("covered"), (np.abs(hat - T) <= sigma).sum(axis=0))
                limit, y = 0.025 / (20 if single else 91), f["tunes"][t]
                self.assertEqual({float(x) for x in col("limit")}, {limit})
                self.assertEqual(y["seeds"], {"target": H.SEEDS[t][i], "noise": H.NOISE_SEEDS[t][i]})
                for r in mine:
                    c, q, k = int(r[f"{t}_covered"]), float(r[f"{t}_target_used"]), int(r[f"{t}_largest_low_count"])
                    self.assertLess(q, float(r[f"{t}_target"]))
                    self.assertEqual((k, r[f"{t}_low"]), (v.null.flag_count(q, 300, limit), "yes" if c <= k else "no"))
                    self.assertAlmostEqual(float(r[f"{t}_probability"]), v.null.binom_cdf(c, 300, q), delta=1e-15)
                    self.assertEqual(float(r[f"{t}_probability"]) < limit, r[f"{t}_low"] == "yes")
                low, low_joint, got = asked[H.NOISE_SEEDS[t][i]]                               # the noise got this test's own low counts, and its numbers stand in its own place
                self.assertEqual(low, col("largest_low_count").astype(int).tolist())
                self.assertEqual([col("chance_low_without_noise").tolist(), col("chance_low_with_noise").tolist()], [got["bins_without"], got["bins_with"]])
                self.assertNotEqual(got["bins_without"], got["bins_with"])
                self.assertEqual(y["joint"] is not None, single)
                if single:
                    j = y["joint"]
                    self.assertEqual(j["covered"], int((np.einsum("ij,ij->i", hat - T, np.linalg.solve(C, (hat - T).T).T) <= v.null.chi2_ppf(v.null.P0, len(C))).sum()))
                    self.assertEqual((j["limit"], j["largest_low_count"]), (0.025 / 3, v.null.flag_count(j["target_used"], 300, 0.025 / 3)))
                    self.assertEqual((low_joint, j["chance_low_without_noise"], j["chance_low_with_noise"]), (j["largest_low_count"], got["joint_without"], got["joint_with"]))
                    self.assertLess(j["target_used"], j["target"])
                big = max(mine, key=lambda r, t=t: abs(float(r[f"{t}_bias_in_sigma"])))
                self.assertEqual((y["largest_bias"]["bin"], y["largest_bias"]["name"], y["largest_bias"]["bias"]), (int(big["bin"]), big["name"], float(big[f"{t}_bias"])))
                self.assertAlmostEqual(y["largest_bias"]["se_in_sigma"], float(big[f"{t}_bias_se"]) / float(big[f"{t}_sigma"]), places=12)
                few = min(mine, key=lambda r, t=t: int(r[f"{t}_covered"]))
                self.assertEqual((y["lowest_fraction"]["bin"], y["lowest_fraction"]["covered"], y["lowest_fraction"]["target"]), (int(few["bin"]), int(few[f"{t}_covered"]), float(few[f"{t}_target"])))
                self.assertEqual([x["bin"] for x in y["low_bins"]], [int(r["bin"]) for r in mine if r[f"{t}_low"] == "yes"])
        self.assertEqual(next(r["name"] for r in rows if (r["spectrum"], r["bin"]) == ("eavail_q3", "8")), "E_avail 0.1 to 0.2 GeV, q3 0.2 to 0.4 GeV/c")
        code = controls["code_sha256"]
        for x in ("ensemble/ll5d139/hadronic139.py", "ensemble/ll5d139/muon139.py", "sigma_units.py", "replica_noise.py", "v2_hadronic_cov.py", "v2_covcmp.py", "s5e_deform.py"):
            self.assertEqual(code[f"nd-unfolding/{x}"], digest(REPO / "nd-unfolding" / x))
        self.assertEqual(controls["outputs_sha256"], {n: run.sha(out[n].encode()) for n in ("bins.tsv", "readout.json")})
        seen = json.loads((self.d / "muon-step" / "muon.json").read_text())["inputs_sha256"]
        self.assertEqual({k: controls["inputs_sha256"][k] for k in seen}, seen)
        self.assertTrue({p for p, _ in H.PINS.values()} | {"table", "ratio_g18", "ratio_ar23"} <= set(controls["inputs_sha256"]) - set(seen))
        self.assertEqual({controls["controls"][f"{t}_sixteen_cells"] for t in v.TUNES}, {"equal to the readout"})

    def test_the_missing_share_by_hand(self):
        c, flat = self.columns, np.load(REPO / run.PINS["minos"][0])["phi_cv"]
        self.assertEqual(self.read("share")[0], 0)
        got = self.result("share")[1]["missing_share"]
        self.assertLess(np.ptp(flat) / flat.mean(), 1e-12)                              # one flux for every pT bin, and the ratio keeps the total in the grid:
        self.assertAlmostEqual(got["g18"]["share"], got["ar23"]["share"], delta=1e-12)   # so the share is the same at both tunes
        steep, found = flat * np.linspace(1, 3, 14), set()
        for t, phi in ((t, x) for t in v.TUNES for x in (flat, steep)):
            rho = np.array(json.loads((self.d / f"ratio-{t}.json").read_text())["shape_ratio"]).reshape(7, 6)
            left, rest, plain, scaled, events = 0.0, [], 0.0, 0.0, 0
            for pt, pz, e, q, w, _, y in zip(*(c[k].tolist() for k in H.COLUMNS)):
                if pz > 60:
                    continue
                one = y / phi[min(np.searchsorted(v.FINE[0], pt, side="right") - 1, 13)]
                if q == -9999 or w == -9999:
                    left, events = left + one, events + 1
                    continue
                r = rho[np.searchsorted(v.FINE[2], e, side="right") - 1, np.searchsorted(v.FINE[4], w, side="right") - 1]
                rest.append(one * r)
                plain, scaled = plain + y, scaled + y * r
            total = sum(rest) * plain / scaled                                           # the ratio keeps the weighted total of the events in the grid
            x = H.missing_share(c, json.loads((self.d / f"ratio-{t}.json").read_text()), phi, H.programs())
            self.assertAlmostEqual(x["share"], left / (left + total), delta=1e-12)
            found.add(round(x["share"], 9))
            if phi is steep:
                continue
            self.assertEqual((got[t]["share"], got[t]["events_without_q3_or_w"]), (x["share"], events))
            self.assertGreater(events, 100)
            truth = self.bins(f"ll5d_{t}_central_T", "eavail", "T").sum()
            self.assertAlmostEqual(got[t]["histogram_over_table"] / (truth / (1e4 * total / (NUCLEONS * POT))), 1, places=9)
        self.assertEqual(len(found), 3)
        for bad in ({"truth_q3": np.where(c["fine_index"] >= 0, H.UNDEFINED, c["truth_q3"])}, {"fine_index": np.full(c["fine_index"].size, -1)}):
            with self.assertRaisesRegex(bd.Refusal, "outside the grid"):
                H.missing_share({**c, **bad}, json.loads((self.d / "ratio-g18.json").read_text()), flat, H.programs())

    def test_a_central_value_that_is_not_positive_takes_the_bin_out_at_both_tunes(self):
        real = H.read
        for i, name in enumerate(("data_b-_j-", "ll5d_g18_central_T", "ll5d_ar23_central_T")):
            def negative(*a, name=name):
                w = real(*a)
                for n in {name, name.replace("central", "seed")}:
                    w["got"][n]["X"] = {**w["got"][n]["X"], "w": w["got"][n]["X"]["w"] * np.array([1, 1, 0 if name[0] == "d" else -1, 1, 1, 1])}
                return w
            with mock.patch.object(H, "read", negative), mock.patch.object(H, "committed_centrals", lambda *a: 0.0):
                rc, log = self.read(f"negative-{i}")
            self.assertEqual(rc, 0, log)
            f = self.result(f"negative-{i}")[1]["facts"]
            self.assertEqual(([x["bin"] for x in f["w"]["not_evaluated"]], f["w"]["tested"], f["w"]["joint"], [f["w"]["tunes"][t]["joint"] for t in v.TUNES]), ([2], 5, "not evaluated", [None, None]))
            self.assertIn("not positive", f["w"]["joint_not_evaluated_because"])
            self.assertNotEqual(f["q3"]["joint"], "not evaluated")

    def test_the_signs_of_the_lateral_shifts_are_used(self):
        """Each lateral band's two endpoints change places and its sign turns: nothing else may change. Without the signs every shift would turn."""
        real = H.read

        def turned(*a):
            w = real(*a)
            for b in M.sa.LATERAL_BANDS:
                one, two = (f"lat_{b}_{i}_b-_j-" for i in (0, 1))
                w["got"][one], w["got"][two] = w["got"][two], w["got"][one]
                w["signs"][b] = -w["signs"][b]
            return w
        self.assertEqual(self.read("straight")[0], 0)
        with mock.patch.object(H, "read", turned):
            self.assertEqual(self.read("turned")[0], 0)
        self.assertEqual(*((self.d / k / "bins.tsv").read_text() for k in ("straight", "turned")))

    def test_the_largest_bias_is_the_largest_in_sigma(self):
        real = H.measure

        def other(*a):
            r = real(*a)
            for t in v.TUNES:
                for x in r["tunes"][t].values():
                    x["bias"], x["sigma"] = np.full(len(x["bias"]), 0.001), np.full(len(x["bias"]), 0.01)
                    x["bias"][:2], x["sigma"][0] = (0.05, -0.02), 0.1                    # half a sigma, and two
            return r
        with mock.patch.object(H, "measure", other):
            self.assertEqual(self.read("bias")[0], 0)
        for f in self.result("bias")[1]["facts"].values():
            for y in f["tunes"].values():
                self.assertEqual((y["largest_bias"]["bias"], round(y["largest_bias"]["in_sigma"], 9)), (-0.02, -2.0))

    def test_a_condition_that_fails_at_one_tune_leaves_the_other(self):
        real, n = v.conditioning, []

        def fails(C, n_stat):
            out = real(C, n_stat)
            n.append(len(C))
            return {**out, "holds": out["holds"] and len(n) % 2 == 1}                    # G18 first, then AR23, for each spectrum
        with mock.patch.object(v, "conditioning", fails):
            self.assertEqual(self.read("one-tune")[0], 0)
        self.assertEqual(n, [7, 7, 7, 7, 6, 6, 34, 34, 42, 42])
        _, doc, _ = self.result("one-tune")
        for s in h.SINGLE:
            f = doc["facts"][s]
            self.assertEqual((f["tunes"]["ar23"]["joint"], f["tunes"]["g18"]["joint"]["low"], f["joint"]), (None, True, "low"))       # 7 pseudo-experiments of 300 are always low
            self.assertEqual(f["joint_not_evaluated_because"], "a condition on the matrix fails at ar23")
            self.assertIsNotNone(f["tunes"]["g18"]["joint"]["chance_low_with_noise"])
        self.assertEqual(next(x["spectra"] for x in doc["rows_that_apply"] if x["row"] == "a test not evaluated"), list(h.SINGLE))


class Units(World):
    def test_joint_tests_targets_and_noise_are_in_units_of_sigma(self):
        seen, drawn, real = [], [], {"targets": v.targets, "counts": v.counts, "noise": replica_noise.replica_noise}
        unit = lambda C: bool(np.abs(np.diag(C) - 1).max() < 1e-12)  # noqa: E731

        def watch(name, matrix):
            def f(*a, **k):
                if len(matrix(a)) != 16:                                               # the sixteen cells are the control's, in cross-section units
                    seen.append((name, unit(matrix(a))))
                else:
                    seen.append((name + " cells", unit(matrix(a))))
                return real[name](*a, **k)
            return f

        def errors(E, C, joint):
            if len(C) != 16:
                self.assertGreater(np.abs(E).max(), 1e-3)                              # cross-section units would be 1e-39
            return watch("counts", lambda a: a[1])(E, C, joint)

        def targets(at, seed, joint, n):
            drawn.append(n)
            return watch("targets", lambda a: a[0]["C"])(at, seed, joint, n)
        with mock.patch.object(v, "targets", targets), mock.patch.object(v, "counts", errors), \
                mock.patch.object(replica_noise, "replica_noise", watch("noise", lambda a: a[0]["C"])), mock.patch.object(h, "control6", lambda x: {"pass": True}):
            rc, log = self.read("units")
        self.assertEqual(rc, 0, log)
        self.assertEqual({x: seen.count(x) for x in seen}, {("targets", True): 10, ("counts", True): 10, ("noise", True): 10, ("counts cells", False): 2})
        self.assertEqual(drawn, [H.N_VECTORS] * 10)

    def test_a_very_small_bin_keeps_its_joint_test_and_every_count(self):
        real = H.read

        def small(*a):
            w = real(*a)
            for g in w["got"].values():
                for k in ("X", "T"):
                    if k in g:
                        g[k] = {**g[k], "w": g[k]["w"] * np.array([1, 1, 1e-7, 1, 1, 1])}
            return w
        self.assertEqual(self.read("as-made")[0], 0)
        with mock.patch.object(H, "read", small), mock.patch.object(H, "committed_centrals", lambda *a: 0.0):
            self.assertEqual(self.read("small")[0], 0)
        a, b = (self.result(k)[1]["facts"] for k in ("as-made", "small"))
        for t in v.TUNES:
            x, y = a["w"]["tunes"][t], b["w"]["tunes"][t]
            self.assertEqual([z["conditioning"]["rank_in_cross_sections"] for z in (x, y)], [6, 5])        # the earlier condition would have cancelled the test
            self.assertEqual((y["conditioning"]["rank"], y["joint"]["covered"]), (6, x["joint"]["covered"]))
            self.assertAlmostEqual(y["joint"]["target"], x["joint"]["target"], delta=0.02)
            self.assertEqual(y["lowest_fraction"]["covered"], x["lowest_fraction"]["covered"])
        self.assertEqual({s: x for s, x in a.items() if s != "w"}, {s: x for s, x in b.items() if s != "w"})


class Ends(World):
    def test_the_output_is_written_only_at_the_very_end(self):
        order, folder = [], self.d / "end"

        def note(name, f):
            def g(*a, **k):
                self.assertFalse(folder.exists(), name)
                order.append(name)
                return f(*a, **k)
            return g
        with mock.patch.object(replica_noise, "replica_noise", note("noise", replica_noise.replica_noise)), mock.patch.object(H.e139, "loaded", note("modules checked", H.e139.loaded)), \
                mock.patch.object(H, "facts", note("facts", H.facts)), mock.patch.object(N, "write", note("write", N.write)):
            rc, log = self.read("end")
        self.assertEqual(rc, 0, log)
        self.assertEqual(order, ["noise"] * 10 + ["facts", "modules checked", "write"])
        self.assertTrue(folder.is_dir())
        self.stops("end exists, or its folder does not", out="end")

    def test_every_end_of_its_own_has_one_stop_line_and_no_folder(self):
        for error, line in ((MemoryError("12 of 300"), "^STOP MemoryError at "), (ValueError("covered 12 of 300"), "^STOP ValueError at "), (SystemExit("12 of 300"), "^STOP SystemExit at "),
                            (v.Stop("a declared\nstop"), "^STOP a declared stop$"), (H.e139.ec.Refused("a refusal"), "^STOP a refusal$")):
            with mock.patch.object(H, "facts", side_effect=error):                       # after every count is known
                log = self.stops("")
            self.assertRegex(log.rstrip("\n"), line)
            self.assertNotIn("300", log)
        with mock.patch.object(H.e139, "loaded", lambda m: {"pass": False}):
            self.stops("not the producer checkout's own")
        real, n = open, []

        def full(path, *a, **k):
            if "stopped" in str(path):
                n.append(1)
                if len(n) == 2:
                    raise OSError(28, "No space left on device")
            return real(path, *a, **k)
        with mock.patch.object(N, "open", full, create=True):
            self.stops("OSError at")                                                     # the first file was written, and is gone with its folder
        self.assertEqual(len(n), 2)

    def test_controls_that_stop(self):
        none = mock.patch.object(H, "measure", side_effect=AssertionError("the test began"))
        with none:
            self.stops("not the one of this class and readout", muon={"readout_sha256": "0"})
            self.stops("not the finished one", readout={"verdict": "INVALID"})
            seen = json.loads((self.d / "muon-step" / "muon.json").read_text())["inputs_sha256"]
            self.stops("the muon step read other files", muon={"inputs_sha256": {**seen, "product/data_b-_j-": "0" * 64}})
            self.stops("the muon step read other files", muon={"inputs_sha256": {k: x for k, x in seen.items() if k != "assembly"}})
            self.stops("table.npz is not at its sha256|ratio-g18.json is not at its sha256", table=self.d / "ratio-g18.json")
            self.stops("is not at its sha256", **{"ratio-g18": self.d / "ratio-ar23.json"})
            self.stops("is not there", table=self.d / "nothing.npz")
            self.stops("not the pins file given", **{"expect-pins-sha256": "1" * 64})
            self.stops("no digest", pins=fake_pins(input_npz=self.npz139, assembly=digest(self.asm), ratio_g18=None))
            z = dict(np.load(self.d / "projection.npz"))
            for word, change in (("miss the committed ones by", {"P-W/f": z["P-W/f"] * (1 + 1e-9)}), ("P-Eav has other filled bins", {"P-Eav/f": z["P-Eav/f"][1:], "P-Eav/cells": z["P-Eav/cells"][1:]})):
                with mock.patch.dict(H.PINS, {"projection": (str(self.d / "other.npz"), tc.savez(self.d / "other.npz", **{**z, **change})[0])}):
                    self.stops("control 4: .*" + word)
            lists = {n: {"empty": []} for n in N.NAMES139.values()}
            (self.d / "empty.json").write_text(json.dumps({"binnings": lists}))
            with mock.patch.dict(H.PINS, {"empty": (str(self.d / "empty.json"), digest(self.d / "empty.json"))}):
                self.stops("does not have 15 of E_avail with q3")
            A = copy.deepcopy(self.A)
            A["ar23"]["grade"]["counts"][3] += 1
            doc = {**json.loads((self.d / "muon-step-readout.json").read_text()), "A": A}
            (self.d / "changed-readout.json").write_text(json.dumps(doc))
            self.stops("ar23: these functions don't give the readout's counts", readout={"A": A}, muon={"readout_sha256": digest(self.d / "changed-readout.json")})
            A = copy.deepcopy(self.A)
            A["g18"]["grade"]["joint_count"] += 1
            doc = {**json.loads((self.d / "muon-step-readout.json").read_text()), "A": A}
            (self.d / "changed-readout.json").write_text(json.dumps(doc))
            self.stops("g18: these functions don't give the readout's counts", readout={"A": A}, muon={"readout_sha256": digest(self.d / "changed-readout.json")})
            self.stops("not the one of this class and readout", muon={"class_verdict_sha256": "0"})
            self.stops("a member was not made from the 139 input", pins={**self.pins, "pins": {**self.pins["pins"], "input_npz": {**self.pins["pins"]["input_npz"], "sha256": "c3" * 32}}})
            minos = f"lat_{M.sa.MINOS}_1_b-_j-"
            for word, files in (("two lateral endpoints share an input", self.swap("lat_BeamAngleX_0_b-_j-")),
                                ("the MINOS factors were made for another flux", self.swap(minos, meta={"input_npz_sha256": "b" * 64}, normalization={"flux_cv_sha256": "0"}))):
                (self.d / "changed-files.json").write_text(json.dumps(files))
                self.stops(word, **{"data-files": self.d / "changed-files.json", "expect-data-files-sha256": digest(self.d / "changed-files.json")})
            z = dict(np.load(self.asm))
            np.savez(self.d / "other-assembly.npz", **{**z, "U": z["U"][::-1]})
            self.stops("the assembly has other cells", assembly=self.d / "other-assembly.npz",
                       pins={**self.pins, "pins": {**self.pins["pins"], "assembly": {**self.pins["pins"]["assembly"], "sha256": digest(self.d / "other-assembly.npz")}}})
            rebuilt = H.rebuilt

            def wider(t, where, *a):
                r = rebuilt(t, where, *a)
                return {**r, "sigma": r["sigma"] * 1.001} if where == "own" else r
            with mock.patch.object(H, "rebuilt", wider):
                self.stops("control 4: sigma differs between the two binnings")
            with mock.patch.object(h, "check_sums", side_effect=v.Stop("the spectra's sums differ by 1")):
                self.stops("sums differ")
        with mock.patch.object(run, "git", lambda *a: ["M x"] if a[0] == "status" else []):
            self.stops("tracked files of this checkout are changed")


#: the program from its command line in a fresh process, with a made-up reading and a status of git without this branch's own edits
CHILD = """
import json, sys
from pathlib import Path
from unittest import mock
sys.path[:0] = [{here!r}]
import hadronic139 as H
def compute(a, m, pins, p):
    assert not a.out.exists() and p.v.s1 is m["sa"]
    return {{"bins.tsv": "x\\n", "readout.json": {{}}}}, {{"deform": p.deform.__file__}}
real = H.programs
def programs():
    p = real()
    git = p.run.git
    p.run.git = lambda *a: [] if a[0] == "status" else git(*a)
    return p
with mock.patch.object(H, "compute", compute), mock.patch.object(H, "programs", programs):
    sys.exit(H.main(sys.argv[1:]))
"""


class Producer(unittest.TestCase):
    def test_every_module_comes_from_the_producer_commits_own_checkout(self):
        E.setUpModule()                                                                  # a sparse shared clone in a temporary folder
        self.addCleanup(E.tearDownModule)
        here = Path(H.__file__).resolve().parent
        a = {k: here / "pins139.json" for k in ("assembly", "table", "ratio-g18", "ratio-ar23", "class-verdict", "readout", "muon", "data-files")}
        a |= {f"expect-{k}-sha256": "0" for k in ("class-verdict", "readout", "muon", "data-files")}
        a |= {"producer-repo": E.PRODUCER, "expect-pins-sha256": digest(bd.PINS), "unfolds": here, "unions": here, "root": here, "out": E._TMP / "out"}
        r = subprocess.run([sys.executable, "-B", "-c", CHILD.format(here=str(here)), *(x for k, y in a.items() for x in (f"--{k}", str(y)))], capture_output=True, text=True, cwd=E._TMP)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-2000:])
        c = json.loads((E._TMP / "out" / "controls.json").read_text())
        self.assertEqual((c["loaded_before"]["pass"], c["loaded_after"]["pass"], c["proof"]["producer_commit"]), (True, True, bd.MPRIME))
        self.assertEqual(c["deform"], str(E.PRODUCER / "nd-unfolding" / "s5e_deform.py"))
        self.assertEqual(c["binding"]["pins"], bd.require(bd.read_pins(), bd.NEEDS["muon"]))
        self.assertIn("nd-unfolding/ensemble/ll5d139/hadronic139.py", c["code_sha256"])


def small_result(joint=("w",)):
    """What ``measure`` puts together, small and by hand: two bins tested in each spectrum."""
    use = {s: np.arange(k) < 2 for s, k in h.N_BINS.items()}
    one = lambda s: {"covered": {"bins": np.array([200, 201]), "joint": 200 if s in joint else None},  # noqa: E731
                     "target": {"bins": [0.69, 0.69], "bins_used": [0.68, 0.68], "joint_used": 0.68 if s in joint else None},
                     "noise": {"bins_without": [0.01, 0.01], "bins_with": [0.02, 0.02], "joint_without": 0.01 if s in joint else None, "joint_with": 0.02 if s in joint else None}}
    rule = lambda s: {"low_counts": [178, 178], "low_joint": 184 if s in joint else None, "joint_low": False if s in joint else None}  # noqa: E731
    return {"bins": {s: {"use": u} for s, u in use.items()}, "tunes": {t: {s: one(s) for s in h.SPECTRA} for t in v.TUNES}, "rules": {s: {"tunes": {t: rule(s) for t in v.TUNES}} for s in h.SPECTRA}}


class Complete(World):
    def test_no_record_without_both_noise_numbers_of_every_test(self):
        p = H.programs()
        H.complete(small_result(h.SINGLE), p)
        for s in h.SPECTRA:
            for t in v.TUNES:
                for k in ("bins_without", "bins_with"):
                    for bad in ([0.01], [0.01, None], [0.01, float("nan")], [0.01, 1.5]):
                        r = small_result(h.SINGLE)
                        r["tunes"][t][s]["noise"][k] = bad
                        with self.assertRaisesRegex(bd.Refusal, f"{t}: {s} lacks"):
                            H.complete(r, p)
                for k in ("joint_without", "joint_with") if s in h.SINGLE else ():
                    for bad in (None, float("nan"), -0.1):
                        r = small_result(h.SINGLE)
                        r["tunes"][t][s]["noise"][k] = bad
                        with self.assertRaisesRegex(bd.Refusal, f"{t}: {s} lacks a number of its joint test"):
                            H.complete(r, p)
        real = replica_noise.replica_noise
        with mock.patch.object(replica_noise, "replica_noise", lambda *a: {**real(*a), "joint_with": None}):      # and the program itself stops on it
            self.stops("g18: eavail lacks a number of its joint test")


class Rules(unittest.TestCase):
    LIMITS = h.family_limits(joint_tests=3)

    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(mock.patch.object(v.null, "flag_count", FLAG_COUNT))

    def test_the_limits_are_amendment_1s_table(self):
        self.assertEqual([v.null.flag_count(v.null.P0, 300, x) for x in (self.LIMITS["bins"]["w"], self.LIMITS["bins"]["eavail_q3"], self.LIMITS["joint"])], [179, 175, 184])

    def says(self, joint):
        """``joint`` = (count at G18, count at AR23) of W; the other spectra's joint tests are not low."""
        use = {s: np.ones(k, bool) for s, k in h.N_BINS.items()}
        n = {t: {s: {"bins": np.full(k, 205), "joint": x if s == "w" else 205 if s in h.SINGLE else None} for s, k in h.N_BINS.items()} for t, x in zip(v.TUNES, joint)}
        n["ar23"]["q3"]["bins"][4] = 100
        used = {t: {s: {"bins": np.full(y["bins"].size, v.null.P0), "joint": None if y["joint"] is None else v.null.P0} for s, y in x.items()} for t, x in n.items()}
        return H.rules(n, used, use, self.LIMITS, H.programs())

    def test_a_joint_test_at_two_tunes_at_one_and_at_none(self):
        for joint, want in (((185, 185), "not low"), ((185, 184), "low"), ((184, None), "low"), ((None, 184), "low"), ((185, None), "not low at g18, not evaluated at the other tune"),
                            ((None, 185), "not low at ar23, not evaluated at the other tune"), ((None, None), "not evaluated")):
            got = self.says(joint)
            self.assertEqual((got["w"]["joint"], got["q3"]["joint"], got["eavail_w"]["joint"]), (want, "not low", "not evaluated"), joint)
            self.assertEqual([got["w"]["tunes"][t]["low_joint"] for t in v.TUNES], [None if x is None else 184 for x in joint])
            self.assertEqual([got["w"]["tunes"][t]["joint_low"] for t in v.TUNES], [None if x is None else x <= 184 for x in joint])
            self.assertEqual({s: x["low_bins"] for s, x in got.items()}, {**{s: [] for s in h.SPECTRA}, "q3": [4]})

    def test_which_rows_apply(self):
        def fact(low=(), joint=(False, False), gone=()):
            return {"low_bins": list(low), "not_evaluated": list(gone), "tunes": {t: {"joint": None if x is None else {"low": x}} for t, x in zip(v.TUNES, joint)}}
        none = (None, None)
        f = {"eavail": fact(joint=(True, False)), "q3": fact(low=[1]), "w": fact(low=[2], joint=(None, True)), "eavail_q3": fact(joint=none), "eavail_w": fact(low=[7], joint=none, gone=[1])}
        rows = {x["row"]: x["spectra"] for x in H.rows_that_apply(f, H.programs())}
        self.assertEqual(rows, dict(zip((*H.A1, *H.A2), (["q3", "w"], [], ["eavail_w"], [], ["eavail", "w"], ["q3"], ["w", "eavail_w"], ["eavail_q3", "eavail_w"], list(h.SPECTRA), ["eavail"], ["q3"], ["w"],
                                                         ["eavail_q3"], None))))
        f = {s: fact(joint=(False, False) if s in h.SINGLE else none) for s in h.SPECTRA}
        rows = {x["row"]: x["spectra"] for x in H.rows_that_apply(f, H.programs())}
        self.assertEqual([k for k, x in rows.items() if x], ["none of the 20 low", "none of them low", "the joint test of a view not low", "always, for the two joint views", "always",
                                                             "no bin low, in one of the two pairs (reading D makes no joint test there)"])
        f["w"] = fact(joint=(False, None))
        rows = {x["row"]: x["spectra"] for x in H.rows_that_apply(f, H.programs())}
        self.assertEqual((rows["the joint test of a view not low"], rows["a test not evaluated"]), (list(h.SINGLE), ["w"]))


class Declared(unittest.TestCase):
    def text(self, k):
        return (REPO / H.PINS[k][0]).read_text()

    def test_the_pins(self):
        for k, (path, want) in H.PINS.items():
            if k != "projection":                                                        # it holds version 2's values: its digest is compared with another program's pin
                self.assertEqual(digest(REPO / path), want, k)
        self.assertEqual(H.PINS["projection"], (v2_regional_shares.RECORD + "projection.npz", v2_regional_shares.PINS["projection.npz"]))
        self.assertEqual((H.PINS["empty"], H.TABLE, H.PINS["amendment 3"]), (N.PINS["empty139"], N.TABLE139, N.PINS["amendment"]))
        self.assertIsNotNone(bd.require(bd.read_pins(), bd.RATIO_PINS))

    def test_the_seeds(self):
        one, two = self.text("amendment 1"), self.text("amendment 2")
        for text, seeds in ((one, H.SEEDS), (two, H.NOISE_SEEDS)):
            for t, x in seeds.items():
                at = [text.index(f"{n:,}") for n in x]
                self.assertEqual((at, [text.count(f"{n:,}") for n in x]), (sorted(at), [1] * 5))
                self.assertIn({"g18": "G18", "ar23": "AR23"}[t], text[at[0] - 8:at[0]])
        every = [n for x in (H.SEEDS, H.NOISE_SEEDS, N.SEEDS, N.NOISE_SEEDS) for y in x.values() for n in y] + list(v.SEEDS.values())
        self.assertEqual(len(set(every)), 44)

    def test_the_words_and_numbers(self):
        one, two = self.text("amendment 1"), self.text("amendment 2")
        rows = [x.split("|")[1].strip() for x in one.split("## 5.")[1].split("## 6.")[0].splitlines() if x.startswith("| ")]
        self.assertEqual(rows, ["result", *H.A1])
        rows = [x.split("|")[1].strip() for x in two.split("## 1.")[1].split("## 2.")[0].splitlines() if x.startswith("| ")]
        self.assertEqual([re.split(r" \*\*|: a bin", x)[0] for x in rows], ["result", *H.A2])
        for k, x in (("single bins", "the 20 bins"), ("pair bins", "the two joint views, 91"), ("joint", "the three joint tests")):
            row = next(ln for ln in one.splitlines() if ln.startswith("| " + x))
            self.assertEqual([round(100 * y) for y in H.SENSITIVITY[k]], [int(y) for y in re.findall(r"(\d+)%", row)])
        self.assertEqual((H.N_VECTORS, H.JOINT_TESTS, sum(h.N_BINS.values()) - sum(H.N_EMPTY.values())), (2_000_000, 3, 96))


if __name__ == "__main__":
    unittest.main()
