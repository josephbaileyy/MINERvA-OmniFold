"""LL5D-139's additional reading for sums and shares (sums139.py), on the made-up world of test_reported139.py.

    python3 -B nd-unfolding/tests/test_sums139.py

Every number is compared with a second calculation by plain sums, in which a share's covariance is written out for its own pair (S, N). Errors are planted one at a time.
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
import test_reported139 as TR  # noqa: E402
import sums139 as S  # noqa: E402
from test_ll5d139 import bd, digest  # noqa: E402

A, J, M, TJ, v, tc = TR.A, TR.J, TR.M, TR.TJ, TR.v, TR.tc
E, U = [float(x) for x in v.UNION[2]], v.UNION
WHOLE = [{}]
ENTRIES = [{"name": "A3 low recoil, share", "boxes": [{"eavail": [E[0], E[3]], "q3": [float(U[3][2]), float(U[3][5])]}], "divide_by": WHOLE},
           {"name": "total", "boxes": WHOLE},
           {"name": "low recoil, p_par limit", "boxes": [{"eavail": [E[0], E[3]], "q3": [float(U[3][2]), float(U[3][3])], "pz": [float(U[1][0]), 20.0]}]},
           {"name": "A5 high W, share of two boxes", "boxes": [{"w": [float(U[4][5]), float(U[4][6])]}], "divide_by": [{"w": [float(U[4][0]), float(U[4][2])]}, {"w": [float(U[4][3]), float(U[4][6])]}]}]
ALL = (slice(None),) * 5
#: the cells of S and of N, written out by hand
CELLS = [([(*ALL[:2], slice(0, 3), slice(2, 5), slice(None))], [ALL]), ([ALL], None), ([(slice(None), slice(0, 14), slice(0, 3), slice(2, 3), slice(None))], None),
         ([(*ALL[:4], slice(5, 6))], [(*ALL[:4], slice(0, 2)), (*ALL[:4], slice(3, 6))])]
SEEDS = {t: {"entries": {"tested": 920_000 + 10 * i, "scaling": 920_001 + 10 * i}} for i, t in enumerate(v.TUNES)}


class World(TR.World):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.enterClassContext(mock.patch.object(S, "N_GROUP", 2))
        (cls.d / "entries.json").write_text(json.dumps({"schema": S.SCHEMA_ENTRIES, "entries": ENTRIES}))
        (cls.d / "sums-seeds.json").write_text(json.dumps({"schema": A.SCHEMA_SEEDS, "seeds": SEEDS}))
        rc, log = cls("args").sums139("prepare", "sums-ready")
        assert rc == 0, log

    def sums139(self, step, out, module=S, **change):
        f = {"data-files": self.d / "muon-step-data-files.json", "first-class": self.first_class, "own-class": self.own_class, "new-class": self.new_class, "rule": self.d / "rule.md",
             "seeds": self.d / "sums-seeds.json", "spectra-seeds": self.d / "seeds.json", "added-files": self.d / "added.json", "entries": self.d / "entries.json"}
        if step == "read":
            f["prepared"] = self.d / "sums-ready" / "prepare.json"
        f.update({k.replace("_", "-"): x for k, x in change.items()})
        a = {"producer-repo": self.d, "root": self.d / "root", "added-root": self.d, "assembly": self.asm, "out": self.d / out, "expect-pins-sha256": "0" * 64,
             "first-unfolds": self.d / "unfolds", "first-unions": self.d / "unions", **{f"{g}-{k}": self.d / f"{g}-{k}" for g in TJ.G[1:] for k in ("unfolds", "unions")},
             **f, **{f"expect-{k}-sha256": digest(x) for k, x in f.items()}}
        with mock.patch.object(bd, "read_pins", lambda path: {**self.pins, "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = module.main([step, *(str(x) for k, y in a.items() for x in (f"--{k}", y))])
        return rc, log.getvalue()

    def refused(self, why, step="prepare", **change):
        rc, log = self.sums139(step, "stopped", **change)
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + why)
        self.assertFalse((self.d / "stopped").exists())

    @classmethod
    def sums(cls, u, where):
        """The pair (S, N) of one entry, or S alone."""
        if not isinstance(where, int):
            return super().sums(u, where)
        y = u * TR.VOL
        return np.array([sum(y[c].sum() for c in part) for part in CELLS[where] if part is not None])

    @classmethod
    def bins(cls, name, where, key="X"):
        if not isinstance(where, int):
            return super().bins(name, where, key)
        if name in cls.kept:
            with np.load(cls.d / "new-unions" / f"{name}.union.npz") as z:
                u = z["union_xsec"]
        else:
            u = cls.hist[f"own:{name}" if cls.own and "_block_" in name else name][key]
        s = cls.scale.get(name)
        return cls.sums(u if s is None else u * s[tc.PARENT][:, None, None, None, None], where)

    def by_hand_entry(self, t, i):
        """One entry: the truth, the value after the steps, per reading its first-order sigma, for its own sums only, and the parts of S and of N inside the sixteen regions."""
        on = np.arange(len([p for p in CELLS[i] if p is not None]))
        T, hat, C, inside = self.by_hand_all(t, i, on)
        c = self.bins(f"ll5d_{t}_central_T", i)
        if on.size == 1:
            return T[:, 0], hat[:, 0], {r: np.sqrt(x[0, 0]) for r, x in C.items()}, (inside[0], None)
        relative = {r: x[0, 0] / c[0] ** 2 + x[1, 1] / c[1] ** 2 - 2 * x[0, 1] / (c[0] * c[1]) for r, x in C.items()}      # the textbook form for a ratio
        return T[:, 0] / T[:, 1], hat[:, 0] / hat[:, 1], {r: c[0] / c[1] * np.sqrt(x) for r, x in relative.items()}, tuple(inside)

    def compare(self, folder):
        """A prepared folder against the second calculation: the first difference, or None."""
        d, z = json.loads((folder / "prepare.json").read_text()), np.load(folder / "covariances.npz")
        for t in v.TUNES:
            x = d["tunes"][t]
            for i in range(len(ENTRIES)):
                sigma, inside = self.by_hand_entry(t, i)[2:]
                total = x["total_inside_the_sixteen_regions"][i]
                if abs(x["inside_the_sixteen_regions"][i] - inside[0]) > 1e-9 or (total is None) != (inside[1] is None) or (total is not None and abs(total - inside[1]) > 1e-9):
                    return f"{t} {i}: inside"
                for r, s in sigma.items():
                    if abs(np.sqrt(z[f"{t}/{r}"][i, i]) / s - 1) > 1e-7:
                        return f"{t} {i} {r}: sigma"
                    for draws, drawn in (("tested", sigma["tested"]), ("scaling", sigma["scaled"])):
                        # almost Gaussian errors with the sigma that they are drawn from; five standard errors of the 20,000 vectors, and 0.02 for the laws' own shape
                        q = v.null.math.erf(s / drawn / np.sqrt(2))
                        if abs(x["expected"][draws][r]["bins"]["share"][i] - q) > 0.037:
                            return f"{t} {i} {r}: share with draws from {draws}"
        return None


class Numbers(World):
    def test_every_number_against_a_second_calculation(self):
        self.assertIsNone(self.compare(self.d / "sums-ready"))
        self.assertFalse([k for k in json.loads((self.d / "sums-ready" / "record.json").read_text())["inputs_sha256"] if "_toy_" in k])
        rc, log = self.sums139("read", "sums-read")
        self.assertEqual(rc, 0, log)
        self.assertEqual([len(x.split()[0]) for x in log.splitlines()[:-1]], [64] * 3)
        lows = {}
        before, d = json.loads((self.d / "sums-ready" / "prepare.json").read_text()), json.loads((self.d / "sums-read" / "read.json").read_text())
        with open(self.d / "sums-read" / "entries.tsv") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        self.assertEqual(len(rows), len(ENTRIES) * 2 * 3)
        for x in rows:
            i = next(i for i, e in enumerate(ENTRIES) if e["name"] == x["entry"])
            T, hat, sigma, inside = self.by_hand_entry(x["tune"], i)
            r, n = x["reading"], int((np.abs(hat - T) <= sigma[x["reading"]]).sum())
            self.assertEqual((int(x["covered"]), int(x["of"]), x["kind"]), (n, M.N_TOYS, "share" if i in (0, 3) else "sum"))
            self.assertAlmostEqual(float(x["sigma"]) / (sigma[r] / T.mean()), 1, delta=1e-7)
            self.assertAlmostEqual(float(x["inside_the_sixteen_regions"]), inside[0], delta=1e-9)
            ratio = self.bins(f"ll5d_{x['tune']}_central_T", i) / self.bins("data_b-_j-", i)
            np.testing.assert_allclose([float(x[k]) for k in ("tune_over_data", "total_tune_over_data") if x[k]], ratio, rtol=1e-9)
            self.assertEqual({x[k] == "" for k in ("total_inside_the_sixteen_regions", "total_tune_over_data")}, {x["kind"] == "sum"})
            y = before["tunes"][x["tune"]]
            self.assertEqual([repr(y["tune_over_data"][i]), y["total_tune_over_data"][i]], [x["tune_over_data"], float(x["total_tune_over_data"]) if x["kind"] == "share" else None])
            if i in (0, 3):
                lows.setdefault((x["tune"], r), []).append((n, x["entry"], float(x["expected"])))
            if x["kind"] == "share":
                self.assertAlmostEqual(float(x["total_inside_the_sixteen_regions"]), inside[1], delta=1e-9)
            main, other = ("tested", "scaling") if r == "tested" else ("scaling", "tested")
            q = {k: {y: z[i] for y, z in before["tunes"][x["tune"]]["expected"][k][r]["bins"].items()} for k in (main, other)}
            self.assertAlmostEqual(float(x["expected"]), M.N_TOYS * q[main]["share"], delta=1e-12)
            self.assertAlmostEqual(float(x["expected_with_the_other_draws"]), M.N_TOYS * q[other]["share"], delta=1e-12)
            self.assertAlmostEqual(float(x["chance_this_low"]), v.null.binom_cdf(n, M.N_TOYS, q[main]["less"]), delta=1e-9)
            self.assertAlmostEqual(float(x["chance_this_high"]), 1 - v.null.binom_cdf(n - 1, M.N_TOYS, q[main]["more"]), delta=1e-9)
            self.assertEqual(x["says"], A.SAYS[r])
        for (t, r), got in lows.items():
            k = min(got)[0]
            self.assertEqual(d["lowest_of_A3_to_A5"][t][r], {"covered": k, "of": M.N_TOYS, "at": [{"name": b, "expected": e} for a, b, e in got if a == k]})
        self.assertEqual(len(lows), 6)
        self.assertEqual((d["verdict"], d["joint_count"]), (None, "none"))
        self.assertEqual(d["muon_bins_not_reported_are_empty"], {t: {"unfolded": "no", "truth": "no"} for t in v.TUNES})      # the made-up histograms fill them

    def test_the_errors_are_those_of_the_real_ratio(self):
        """One pseudo-experiment gets twice the total, and a share 0.75 sigma below its truth. The real ratio is covered; its first order is 1.5 sigma off, so the count would be one less."""
        z, real, n = np.load(self.d / "sums-ready" / "covariances.npz"), S.pairs139.experiments, len(ENTRIES)

        def far(t, *rest):
            x = real(t, *rest)
            after, (s, N) = x["after"].copy(), x["T"][0, [0, n]]
            after[0, [0, n]] = 2 * N * (s / N - 0.75 * np.sqrt(z[f"{t}/tested"][0, 0])), 2 * N
            return {**x, "after": after}
        old, bad = 'values(x["after"], c["place"]) - T,', types.ModuleType("sums139_with_the_first_order")
        text, bad.__file__ = Path(S.__file__).read_text(), S.__file__
        self.assertEqual(text.count(old), 1)
        exec(compile(text.replace(old, '(x["after"] - x["T"]) @ slopes(y["at"]["X_T"], c["place"]).T,'), S.__file__, "exec"), bad.__dict__)  # noqa: S102
        bad.N_GROUP, got = 2, {}
        with mock.patch.object(S.pairs139, "experiments", far):
            for name, module in (("real", S), ("first-order", bad)):
                rc, log = self.sums139("read", f"far-{name}", module=module)
                self.assertEqual(rc, 0, log)
                with open(self.d / f"far-{name}" / "entries.tsv") as fh:
                    got[name] = {x["tune"]: int(x["covered"]) for x in csv.DictReader(fh, delimiter="\t") if (x["entry"], x["reading"]) == (ENTRIES[0]["name"], "tested")}
        for t in v.TUNES:
            T, hat, sigma = self.by_hand_entry(t, 0)[:3]
            e = hat - T
            e[0] = -0.75 * sigma["tested"]
            want = int((np.abs(e) <= sigma["tested"]).sum())
            self.assertEqual((got["real"][t], got["first-order"][t]), (want, want - 1), t)

    def test_the_muon_bins_that_are_not_reported(self):
        class Files:
            def npz(self, path, want, label):
                return hist[path]
        outside = np.ones((14, 16), bool)
        outside.ravel()[self.cells] = False
        self.assertEqual(outside.sum(), 19)
        r, q = np.argwhere(outside)[0]
        row = int(np.flatnonzero(tc.PARENT == r)[0])
        full = np.ones(v.SHAPE)
        full[outside[tc.PARENT]] = 0
        one = full.copy()
        one[row, q, 0, 0, 0] = 1e-60
        ms = {n: {"union": (n, "")} for n in ("a", "b")}
        for a, b, want in ((full, full, ("yes", "yes")), (one, full, ("no", "yes")), (full, one, ("yes", "no"))):
            hist = {"a": {"union_xsec": full, "union_xtrue": full}, "b": {"union_xsec": a, "union_xtrue": b}}
            self.assertEqual(tuple(S.not_reported(["a", "b"], ms, self.cells, Files(), v).values()), want)


ERRORS = {
    "N held fixed": ("            J[i, k] -= X[i] / X[k] ** 2\n", "            pass\n"),
    "the covariance between S and N left out": ("turn = lambda C: J @ C @ J.T", "turn = lambda C: J @ (C * _own(C, J)) @ J.T"),
    "J at the data's values": ("slopes(X, place), p)", 'slopes(got[rep.CENTRAL]["X"][TABLE], place), p)'),
    "a share not divided": ("1 if k < 0 else 1 / X[k]", "1"),
    "N with the wrong sign": ("J[i, k] -= X[i]", "J[i, k] += X[i]"),
    "S's part inside the regions printed for N": ('float(y[k][i]) if i >= 0', 'float(y[k][0]) if i >= 0'),
    "another entry's N": ("len(entries) + np.arange(len(totals))", "len(entries) + np.arange(len(totals))[::-1]"),
}
OWN = "\n\ndef _own(C, J):\n    n = J.shape[0]\n    keep = np.ones_like(C)\n    keep[:n, n:] = keep[n:, :n] = 0\n    return keep\n"


class Planted(World):
    def test_each_planted_error_is_found(self):
        text = Path(S.__file__).read_text()
        for i, (what, (old, new)) in enumerate(ERRORS.items()):
            with self.subTest(what):
                self.assertEqual(text.count(old), 1, what)
                bad = types.ModuleType("sums139_with_an_error")
                bad.__file__ = S.__file__
                exec(compile(text.replace(old, new).replace("\nNO_JOINT = ", OWN + "\n\nNO_JOINT = "), S.__file__, "exec"), bad.__dict__)  # noqa: S102
                bad.N_GROUP = 2
                rc, log = self.sums139("prepare", f"error-{i}", module=bad)
                # by the numbers, or by check_matched: the draws no longer make up the covariance
                self.assertRegex(log if rc else str(self.compare(self.d / f"error-{i}")), r"inside|sigma|share|^STOP Refusal at fd_1b_null.py:88")

    def test_the_ratio_of_the_part_used_for_the_total_is_found(self):
        """The energy response of N is carried over with N's own ratio of the tune to data, not with that of S."""
        real, place = A.response, S.as_bins(ENTRIES)[1]

        def wrong(added, where, use, ratio, sa):
            if where == S.TABLE:
                ratio = np.array(ratio)
                for i, k in enumerate(place):
                    if k >= 0:
                        ratio[k] = ratio[i]
            return real(added, where, use, ratio, sa)
        with mock.patch.object(A, "response", wrong):
            rc, log = self.sums139("prepare", "ratio-of-S")
        self.assertEqual(rc, 0, log)
        self.assertRegex(str(self.compare(self.d / "ratio-of-S")), "reported: sigma")

    def test_the_first_order_in_place_of_the_real_ratio_is_found(self):
        """The errors of a pseudo-experiment are those of the real ratio: with the first order the two differ."""
        place = np.array([1])
        X, T = np.array([3.0, 10.0]), np.array([2.0, 12.0])
        self.assertAlmostEqual(float((S.values(X, place) - S.values(T, place))[0]), 0.3 - 1 / 6, delta=1e-15)
        self.assertGreater(abs(float((S.slopes(T, place) @ (X - T))[0]) - (0.3 - 1 / 6)), 0.01)


class Stops(World):
    def test_one_input_at_a_time(self):
        def other(name, doc):
            f = self.d / f"other-{name}"
            f.write_text(json.dumps(doc))
            return f

        def entries(edit):
            e = copy.deepcopy(ENTRIES)
            edit(e)
            return other("entries", {"schema": S.SCHEMA_ENTRIES, "entries": e})
        self.refused("not 2 entries A3 to A5", entries=entries(lambda e: e[3].update(name="B5 high W")))
        self.refused("two entries have one name", entries=entries(lambda e: e[1].update(name=e[0]["name"])))
        self.refused("other fields", entries=entries(lambda e: e[1].update(divided_by=WHOLE)))
        self.refused("not an edge of the grid", entries=entries(lambda e: e[2]["boxes"][0].update(pz=[1.5, 19])))
        self.refused("an axis that doesn't exist", entries=entries(lambda e: e[1]["boxes"][0].update(x=[0, 1])))
        for name in ("q3", "cells", "own", "sums"):
            with mock.patch.object(S, "TABLE", name):
                self.refused("a name that the readers use themselves", seeds=other("seeds", {"schema": A.SCHEMA_SEEDS, "seeds": {t: {name: x["entries"]} for t, x in SEEDS.items()}}))
        self.refused("a cell is in two boxes", entries=entries(lambda e: e[3]["divide_by"].append({})))
        with mock.patch.object(J.muon139, "read_member", TR.TP.READ_MEMBER):        # the world's cache knows a table by its name only
            self.refused("a share divides a sum by itself", entries=entries(lambda e: e[0].update(divide_by=e[0]["boxes"])))
        self.refused("not ll5d139-sums/1", entries=other("entries", {"schema": "x", "entries": ENTRIES}))
        s = copy.deepcopy(SEEDS)
        s["g18"]["entries"]["tested"] = TR.SEEDS["ar23"]["w"]["scaling"]
        self.refused("a seed of the five spectra comes back", seeds=other("seeds", {"schema": A.SCHEMA_SEEDS, "seeds": s}))
        d = json.loads((self.d / "sums-ready" / "prepare.json").read_text())
        z = dict(np.load(self.d / "sums-ready" / "covariances.npz"))

        def put(doc, **change):
            (self.d / "again").mkdir(exist_ok=True)
            sha = tc.savez(self.d / "again" / "covariances.npz", **{**z, **change})[0]
            (self.d / "again" / "prepare.json").write_text(json.dumps({**doc, "covariances_sha256": sha}))
            return self.d / "again" / "prepare.json"
        for k in ("rule_sha256", "entries_sha256", "spectra_seeds_sha256", "classes_sha256", "schema"):
            self.refused("another one's", "read", prepared=put({**d, k: "0"}))
        code, mine = d["code_sha256"], "nd-unfolding/ensemble/ll5d139/sums139.py"
        self.assertEqual(code[mine], digest(Path(S.__file__)))
        self.assertIn("nd-unfolding/ensemble/ll5d139/reported139.py", code)
        with mock.patch.object(J, "load", side_effect=AssertionError("a member was opened")):
            for changed in ({**code, mine: "0" * 64}, {k: x for k, x in code.items() if k != mine}, {}, None):
                self.refused("the code is not the first step's", "read", prepared=put({**d, "code_sha256": changed}))
        C = z["g18/reported"].copy()
        C[0, 0] *= 1 + 1e-9
        self.refused("a covariance is not the prepared one", "read", prepared=put(d, **{"g18/reported": C}))


if __name__ == "__main__":
    unittest.main()
