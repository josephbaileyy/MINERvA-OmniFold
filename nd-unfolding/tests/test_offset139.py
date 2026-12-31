"""LL5D-139's chances with a fixed offset (offset139.py) on the made-up world of test_sums139.py.

    python3 -B nd-unfolding/tests/test_offset139.py

What the program hands to offset_chance.py is compared with a second calculation by plain sums. Errors are planted one at a time: a control stops them, or the comparison finds them.
offset_chance.py has its own tests.
"""
from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parent))
import test_sums139 as TS  # noqa: E402
import offset139 as O  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
from test_ll5d139 import bd, digest  # noqa: E402

A, J, M, TJ, TR, S, v = TS.A, TS.J, TS.M, TS.TJ, TS.TR, TS.S, TS.v
SMALL = {"n_errors": 20_000, "n_offsets": 1500, "n_sets": 20, "n_joint": 4000}
READINGS = ("tested", "scaled", "reported")


class World(TS.World):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for x in (mock.patch.object(O.oc, "N_PSEUDO", M.N_TOYS), mock.patch.dict(O.SIZES, SMALL)):
            cls.enterClassContext(x)
        c = cls("args")
        for rc, log in (c.program("prepare", "ready"), c.program("read", "reading"), c.sums139("read", "sums-reading")):
            assert rc == 0, log
        cls.second_grading()
        rows = cls.rows(cls.d / "reading" / "bins.tsv")
        cls.on = {s: np.array([int(x["bin"]) for x in rows if (x["table"], x["tune"], x["reading"]) == (s, "g18", "tested")]) for s in h.SPECTRA}
        cls.calls = []
        rc, log = c.offset("out", calls=cls.calls)
        assert rc == 0, log
        cls.log = log

    @classmethod
    def second_grading(cls):
        """The files of the second grading: its readout and nulls for the regions, and the table of the muon bins."""
        c, p, rows = cls("args"), O.pairs139.programs(), {}
        with bd.bound("muon", cls.pins):
            m = bd.modules()
            w = J.load(c.space(), m, p.reader, toys=False)
            q = {t: v.targets(p.units.in_sigma(J.covariance(t, "own", m["ll5d_b"].STAT_REPLICAS, "cells", np.ones(16, bool), w, m, v)), 77 + i, True, A.N_VECTORS)
                 for i, t in enumerate(v.TUNES)}
        cls.cells, grade, cls.null = w["cells"], {}, {}
        for t in v.TUNES:
            for where in ("cells", "own"):
                X, T, hat, C = c.second(t, "own", M.N_STAT, where)
                s = np.sqrt(np.diag(C))
                e = (hat - T) / s
                n = (np.abs(e) <= 1).sum(axis=0)
                if where == "own":
                    rows |= {f"{t}_covered": n, f"{t}_sigma": s / T.mean(axis=0)}
                    continue
                inside = np.einsum("ij,jk,ik->i", e, np.linalg.inv(C / np.outer(s, s)), e) <= v.null.chi2_ppf(v.null.P0, 16)
                grade[t] = {"grade": {"counts": n.tolist(), "joint_count": int(inside.sum()), "k_cell": [2] * 16, "k_joint": 1}}
            f = cls.d / f"null-{t}.json"
            f.write_text(json.dumps({"nulls": {"C_T": {"p_cell": q[t]["bins"].tolist(), "q_joint": q[t]["joint"], "n_mc": A.N_VECTORS, "thresholds": {"k_cell": [2] * 16, "k_joint": 1}}}}))
            cls.null[t] = f
        cls.regions_doc = {"schema": O.read139.SCHEMA, "step": "readout", "verdict": "DONE", "class_verdict_sha256": digest(cls.own_class), "A": grade, "null_sha256": {t: digest(f) for t, f in cls.null.items()}}
        (cls.d / "regions.json").write_text(json.dumps(cls.regions_doc))
        cls.muon_rows = [{"cell": int(k), **{n: (int if n.endswith("covered") else float)(x[i]) for n, x in rows.items()}} for i, k in enumerate(cls.cells)]
        cls.write_rows(cls.d / "muon.tsv", cls.muon_rows)

    @staticmethod
    def write_rows(path, rows):
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]), delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        return path

    @staticmethod
    def rows(path):
        with open(path) as fh:
            return list(csv.DictReader(fh, delimiter="\t"))

    def offset(self, out="stopped", module=O, calls=None, **change):
        f = {"data-files": self.d / "muon-step-data-files.json", "first-class": self.first_class, "own-class": self.own_class, "new-class": self.new_class, "added-files": self.d / "added.json",
             "rule": self.d / "rule.md", "seeds": self.d / "seeds.json", "sums-rule": self.d / "rule.md", "sums-seeds": self.d / "sums-seeds.json", "entries": self.d / "entries.json",
             "reported-prepared": self.d / "ready" / "prepare.json", "reported-readout": self.d / "reading" / "read.json", "reported-bins": self.d / "reading" / "bins.tsv",
             "pairs-readout": self.d / "bound" / "pairs.json", "sums-prepared": self.d / "sums-ready" / "prepare.json", "sums-table": self.d / "sums-reading" / "entries.tsv",
             "regions-readout": self.d / "regions.json", **{f"regions-null-{t}": x for t, x in self.null.items()}, "muon-table": self.d / "muon.tsv"}
        self.assertEqual(sorted(f), sorted(O.FILES))
        f.update({k.replace("_", "-"): x for k, x in change.items()})
        a = {"producer-repo": self.d, "root": self.d / "root", "added-root": self.d, "assembly": self.asm, "out": self.d / out, "expect-pins-sha256": "0" * 64,
             "first-unfolds": self.d / "unfolds", "first-unions": self.d / "unions", **{f"{g}-{k}": self.d / f"{g}-{k}" for g in TJ.G[1:] for k in ("unfolds", "unions")},
             **f, **{f"expect-{k}-sha256": digest(x) for k, x in f.items()}}
        real = O.oc.offset_chance

        def recorded(**x):
            y = real(**x)
            if calls is not None:
                calls.append((x, y))
            return y
        with mock.patch.object(bd, "read_pins", lambda path: {**self.pins, "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log, \
                mock.patch.object(O.oc, "offset_chance", recorded):
            rc = module.main([str(x) for k, y in a.items() for x in (f"--{k}", y)])
        return rc, log.getvalue()

    # ------------------------------------------------------------------------------------------ the second calculation

    def model(self, t, where):
        """C_model's three rows by plain sums."""
        tune, c = (self.bins(n, where) for n in ("L-5D-PV_e_tune_v1", f"ll5d_{t}_central_T"))
        return np.array([(self.bins(f"L-5D-PV_e_{g}", where) / tune - 1) * c for g in M.mu.VERTICES])

    def parts_of(self, s, t):
        """Per reading: the three rows and the covariance of one set, in its own units."""
        if s in ("regions", "muon"):
            where = {"regions": "cells", "muon": "own"}[s]
            return self.model(t, where), {"tested": self.second(t, "own", M.N_STAT, where)[3]}
        if s in h.SPECTRA:
            return self.model(t, s)[:, self.on[s]], self.by_hand_all(t, s, self.on[s])[2]
        rows, C = [], {r: [] for r in READINGS}                     # the sums: one entry at a time, so only the diagonal
        for i in range(len(TS.ENTRIES)):
            c, d = self.bins(f"ll5d_{t}_central_T", i), self.model(t, i)
            rows.append(d[:, 0] if len(c) == 1 else (d[:, 0] - c[0] / c[1] * d[:, 1]) / c[1])
            for r, x in self.by_hand_entry(t, i)[2].items():
                C[r].append(x ** 2)
        return np.array(rows).T, {r: np.diag(x) for r, x in C.items()}

    def compare(self, calls):
        """Every call against the second calculation: the first difference, or None. Seeds name the call."""
        names, seen = {n: k for k, n in O.seeds_of(v.TUNES, h.SPECTRA).items()}, set()
        for x, _ in calls:
            s, t, r = names[x["seed"]]
            seen.add((s, t, r))
            d, C, gauss = (np.asarray(x[k]) for k in ("vectors", "C", "gauss"))
            drawn = gauss + sum(y.cov() for y in x["laws"])
            if s == "all":
                parts = [self.parts_of(z, t) for z in h.SPECTRA]
                rows, want = np.concatenate([y[0] for y in parts], axis=1), {q: np.concatenate([np.diag(y[1][q]) for y in parts]) for q in READINGS}
            else:
                rows, want = self.parts_of(s, t)
                want = {q: np.diag(y) for q, y in want.items()}
                if s != S.TABLE:
                    unit = np.sqrt(want["tested"])
                    if np.abs(C - self.parts_of(s, t)[1][r] / np.outer(unit, unit)).max() > 1e-7:
                        return f"{s} {t} {r}: covariance"
            unit = np.sqrt(want["tested"])
            if np.abs(d - rows / unit).max() > 1e-7:
                return f"{s} {t} {r}: rows"
            if np.abs(np.diag(C) - want[r] / unit ** 2).max() > 1e-7:
                return f"{s} {t} {r}: sigma"
            if np.abs(np.diag(drawn) - want["tested" if r == "tested" else "scaled"] / unit ** 2).max() > 1e-7:
                return f"{s} {t} {r}: what is drawn"
        return None if seen == set(names.values()) else "a set is missing"


class Numbers(World):
    def test_what_is_handed_over(self):
        self.assertIsNone(self.compare(self.calls))
        # one spectrum in the set of all, and all of its correlations
        by = {x["seed"]: x for x, _ in self.calls}
        seeds, i = O.seeds_of(v.TUNES, h.SPECTRA), 0
        for s, on in self.on.items():
            for r in READINGS[:2]:
                a, b = by[seeds["all", "g18", r]], by[seeds[s, "g18", r]]
                np.testing.assert_allclose(a["gauss"][i:i + len(on), i:i + len(on)], b["gauss"], atol=1e-10)
            i += len(on)
        self.assertEqual(i, 96)

    def test_the_output(self):
        self.assertEqual([len(x.split()[0]) for x in self.log.splitlines()[:-1]], [64] * 3)
        self.assertEqual(self.log.splitlines()[-1], "LL5D139-OFFSET written: the values are only in the files")
        first, closed, record = (json.loads((self.d / "out" / f"{k}.json").read_text()) for k in ("offset", "offset-closed", "record"))
        self.assertEqual({k: digest(self.d / "out" / k) for k in ("offset.json", "offset-closed.json")}, record["outputs_sha256"])
        self.assertFalse({"muon", "sums"} & set(first))
        self.assertFalse({"spectra", "all", "regions"} & set(closed))
        rows, entries = self.rows(self.d / "reading" / "bins.tsv"), self.rows(self.d / "sums-reading" / "entries.tsv")
        bound = json.loads((self.d / "bound" / "pairs.json").read_text())
        for t in v.TUNES:
            for r in READINGS:
                every = []
                for s in h.SPECTRA:
                    x, mine = first["spectra"][s][t][r], [y for y in rows if (y["table"], y["tune"], y["reading"]) == (s, t, r)]
                    every += [int(y["covered"]) for y in mine]
                    self.assertEqual(x["counts"], [int(y["covered"]) for y in mine])
                    self.assertEqual(set(x["by_limit"]), {"bound", "2.5%"} if r == "tested" else {"2.5%"})
                    y = x["by_limit"]["2.5%"]
                    self.limits(y["limits"], [float(q["share_for_low"]) for q in mine], [float(q["share_for_high"]) for q in mine])
                    if r == "tested":
                        j = {**bound["pairs"], **bound["beside_no_verdict"]}[s]["tunes"][t]["joint"]
                        self.assertEqual((x["by_limit"]["bound"]["limits"]["low_joint"], x["joint_count"]), (j["largest_low_count"], j["covered"]))
                        a = 0.025 / (91 if s in h.PAIRS else 20)            # all bins of the pairs, the empty ones too
                        for k, q in zip(x["by_limit"]["bound"]["limits"]["low"], mine):
                            self.assertTrue(v.null.binom_cdf(k, 300, float(q["share_for_low"])) < a <= v.null.binom_cdf(k + 1, 300, float(q["share_for_low"])))
                self.assertEqual(first["all"][t][r]["counts"], every)
                self.assertEqual(closed["sums"]["tunes"][t][r]["counts"], [int(y["covered"]) for y in entries if (y["tune"], y["reading"]) == (t, r)])
            x = first["regions"][t]["tested"]
            self.assertEqual((x["counts"], x["joint_count"]), tuple(self.regions_doc["A"][t]["grade"][k] for k in ("counts", "joint_count")))
            self.assertEqual({k: x["by_limit"]["bound"]["limits"][k] for k in ("low", "low_joint")}, {"low": [2] * 16, "low_joint": 1})
            x = closed["muon"]["tunes"][t]["tested"]
            self.assertEqual(x["counts"], [y[f"{t}_covered"] for y in self.muon_rows])
            y = x["by_limit"]["2.5%"]
            self.limits(y["limits"], y["covered_on_average"], y["covered_on_average"])
        self.assertEqual(closed["sums"]["names"], [e["name"] for e in TS.ENTRIES])

    def limits(self, x, less, more):
        """By scipy's binomial: the largest count that is at most 2.5% likely to be reached from below, the smallest from above."""
        from scipy.stats import binom
        n, k = M.N_TOYS, np.arange(-1, M.N_TOYS + 2)
        self.assertEqual(x["low"], [int(k[binom.cdf(k, n, q) <= 0.025].max()) for q in less])
        self.assertEqual(x["high"], [int(k[binom.sf(k - 1, n, q) <= 0.025].min()) for q in more])

    def test_the_limits_with_300(self):
        with mock.patch.object(O.oc, "N_PSEUDO", 300), mock.patch.object(M, "N_TOYS", 300):
            q = [0.6827, 0.5, 0.9, 0.99]
            low, high = O.tail_limits(q, q, v.null)
            self.limits({"low": low, "high": high}, q, q)


ERRORS = {
    "the scaling missing in the draws": ('unit["gauss"], D, add)', 'unit["gauss"], D, ())'),
    "the scaling left out of both": ("rep.DRAWS[rep.MAIN[r]]\n", "()\n"),
    "the energy response in the draws": ('rep.DRAWS[rep.MAIN[r]]\n', 'rep.READINGS[r]\n'),
    "the rows without the tune's result": ('for k in j205.muon139.VERTICES]) * at["X_T"]', "for k in j205.muon139.VERTICES])"),
    "one generator left out": ("for k in j205.muon139.VERTICES]", "for k in j205.muon139.VERTICES[:2]]"),
    "the rows not in units of sigma": ('"vectors": rows / unit["sigma"]', '"vectors": rows'),
    "a share's rows taken from the sum": ("at, v) @ J.T", "at, v)[:, :len(names)]"),
    "another reading's covariance": ('"C": C[r] / ss', '"C": C["tested"] / ss'),
    "the spectra together in another order": ("for s, b in bins.items()])\n        S =", "for s, b in list(bins.items())[::-1]])\n        S ="),
    "2,000 replicas for the regions": ('m["ll5d_b"].STAT_REPLICAS, where', "range(1, j205.N_ALL + 1), where"),
    "the first grading for the regions": ('at = j205.covariance(t, "own", m[', 'at = j205.covariance(t, "first", m['),
}


class Planted(World):
    def test_each_planted_error_is_found(self):
        text = Path(O.__file__).read_text()
        for i, (what, (old, new)) in enumerate(ERRORS.items()):
            with self.subTest(what):
                self.assertEqual(text.count(old), 1, what)
                bad, calls = types.ModuleType("offset139_with_an_error"), []
                bad.__file__ = O.__file__
                exec(compile(text.replace(old, new), O.__file__, "exec"), bad.__dict__)  # noqa: S102
                bad.SIZES.update(SMALL)
                rc, log = self.offset(f"error-{i}", module=bad, calls=calls)
                found = log if rc else str(self.compare(calls))
                if "-v" in sys.argv:
                    print(f"{what}: {found.strip()}", file=sys.stderr)
                self.assertRegex(found, r"rows|sigma|drawn|covariance|^STOP (control [1245]:|Refusal at fd_1b_null.py:88)")


class Stops(World):
    def refused(self, why, **change):
        rc, log = self.offset(**change)
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + why)
        self.assertFalse((self.d / "stopped").exists())

    def other(self, name, doc):
        f = self.d / f"other-{name}"
        f.write_text(json.dumps(doc))
        return f

    def test_one_input_at_a_time(self):
        d = json.loads((self.d / "ready" / "prepare.json").read_text())
        folder = self.d / "again"
        folder.mkdir()
        with mock.patch.object(J, "load", side_effect=AssertionError("a member was opened")):
            self.refused("not the prepared record", reported_prepared=self.other("r", {**d, "schema": "x"}))
            self.refused("not one reading's", reported_readout=self.other("r2", {**json.loads((self.d / "reading" / "read.json").read_text()), "prepared_sha256": "0"}))
            with mock.patch.object(O, "FIRST_SEED", TR.SEEDS["ar23"]["w"]["scaling"]):
                self.refused("control 6")
        with np.load(self.d / "ready" / "covariances.npz") as z:
            z = {k: z[k] for k in z.files}
        C = z["ar23/q3/scaled"].copy()
        C[0, 0] *= 1 + 1e-9
        sha = TS.tc.savez(folder / "covariances.npz", **{**z, "ar23/q3/scaled": C})[0]
        (folder / "prepare.json").write_text(json.dumps({**d, "covariances_sha256": sha}))
        r = {**json.loads((self.d / "reading" / "read.json").read_text()), "prepared_sha256": digest(folder / "prepare.json")}
        self.refused("control 1", reported_prepared=folder / "prepare.json", reported_readout=self.other("r3", r))
        rows = self.rows(self.d / "reading" / "bins.tsv")
        for column, new in (("chance_this_low", "0.5"), ("share", "0.7")):
            x = copy.deepcopy(rows)
            x[-1][column] = new
            self.refused("control 4", reported_bins=self.write_rows(self.d / "other.tsv", x))
        for k, change in (("control 5: the regions", lambda g: g["counts"].__setitem__(3, 99)), ("control 5: the regions", lambda g: g.update(joint_count=99)), ("limits", lambda g: g.update(k_joint=0))):
            x = copy.deepcopy(self.regions_doc)
            change(x["A"]["ar23"]["grade"])
            self.refused(k, regions_readout=self.other("regions", x))
        for column, by in (("ar23_covered", 1), ("g18_sigma", 1e-6)):
            x = copy.deepcopy(self.muon_rows)
            x[7][column] += by
            self.refused("control 5: the muon bins", muon_table=self.write_rows(self.d / "other.tsv", x))

    def test_a_committed_share_that_does_not_come_back(self):
        """The nulls' shares of one region are changed by 0.05: ten standard errors of the draws of this test."""
        doc, t = json.loads(self.null["ar23"].read_text()), "ar23"
        doc["nulls"]["C_T"]["p_cell"][5] -= 0.05
        f = self.other("null", doc)
        self.refused("control 4: with the term drawn anew", regions_null_ar23=f, regions_readout=self.other("regions", {**self.regions_doc, "null_sha256": {**self.regions_doc["null_sha256"], t: digest(f)}}))


if __name__ == "__main__":
    unittest.main()
