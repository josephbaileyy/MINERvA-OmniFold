"""LL5D-139's additional reading (reported139.py) on the made-up world of the pairs' joint tests: 230 replicas per tune, and fourteen more made-up histograms.

    python3 -B nd-unfolding/tests/test_reported139.py

``Numbers`` compares every number with a second calculation by plain sums. ``Planted`` puts one error at a time into the program's own text: each has to be found.
``Stops`` changes one input at a time; ``Rules`` needs no files.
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
import test_pairs139 as TP  # noqa: E402
import reported139 as A  # noqa: E402
import fd_vf_addition  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
from test_ll5d139 import REPO, bd, digest  # noqa: E402

TJ, H, J, M, N, v, tc = TP.TJ, TP.H, TP.J, TP.M, TP.N, TP.v, TP.tc
VOL = v.VOLUME.reshape(v.SHAPE)
SEEDS = {t: {s: {"tested": 910_000 + 100 * i + 10 * j, "scaling": 910_001 + 100 * i + 10 * j} for j, s in enumerate(h.SPECTRA)} for i, t in enumerate(v.TUNES)}


class World(TP.World):
    test_every_number_against_a_second_calculation = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        known, before = {}, J.muon139.read_member

        def once(name, e, files, place, v_, scale=None):
            """Reads a member once per set of bins; the world below doesn't know sums139's table."""
            more = getattr(getattr(place, "tables", None), "more", None)
            if not more:
                return before(name, e, files, place, v_, scale)
            k = (name, e["product"][1], e["union"][1], json.dumps(e["says"], sort_keys=True), more)
            if k not in known:
                known[k] = TP.READ_MEMBER(name, e, files, place, v_, scale)
            return known[k]
        cls.enterClassContext(mock.patch.object(J.muon139, "read_member", once))
        parent, U = tc.PARENT, cls.place.U
        cls.regions = [(U[r].reshape(14, *v.SHAPE[1:]) > 0)[parent] for r in range(16)]
        rc, log = cls("args").pairs("bound")
        assert rc == 0, log
        cls.added()
        cls.version2()
        (cls.d / "rule.md").write_text("made up")
        (cls.d / "seeds.json").write_text(json.dumps({"schema": A.SCHEMA_SEEDS, "seeds": SEEDS}))
        cls.enterClassContext(mock.patch.object(A, "N_VECTORS", 20_000))

    @classmethod
    def added(cls):
        """The response unfoldings and the periods: the data's histogram with a smooth change of a few per cent."""
        rng, cls.more, files = np.random.default_rng(4), {}, {}
        base = cls.hist["data_b-_j-"]["X"]
        for n in A.ADDED:
            shape = 1 + 0.03 * rng.normal(size=(1, 4, 7, 7, 6)).repeat(4, axis=1)
            cls.more[n] = base * shape * (1 + 0.02 * rng.normal())
            meta = {"schema": "ensemble-union/1", "definition": "139", **({"period": n[-2:]} if n.startswith("truth") else {})}
            sha = tc.savez(cls.d / "added" / f"{n}.npz", union_xsec=cls.more[n], meta=np.array(json.dumps(meta)), **{f"union_edges_{i}": e for i, e in enumerate(v.UNION)})[0]
            files[n] = [f"added/{n}.npz", sha]
        cls.files14 = files
        cls.enterClassContext(mock.patch.dict(A.ADDED, {n: x[1] for n, x in files.items()}))
        (cls.d / "added.json").write_text(json.dumps({"schema": A.SCHEMA_ADDED, "members": files}))

    @classmethod
    def version2(cls):
        """What version 2 committed about these two terms, by the second calculation."""
        z, views = {}, {}
        F16 = cls.sums(cls.hist["data_b-_j-"]["X"], "cells")
        R16, P16 = cls.by_hand_response("cells", np.ones(16)), cls.by_hand_periods("cells")
        total = R16 + P16 * np.outer(F16, F16) + np.diag((0.05 * F16) ** 2)
        for s, name in N.NAMES139.items():
            F = cls.sums(cls.hist["data_b-_j-"]["X"], s)
            on = np.flatnonzero(F)
            r, q = np.diag(cls.by_hand_response(s, np.ones(F.size)))[on], np.diag(cls.by_hand_periods(s, on)) * F[on] ** 2
            views[name] = {"cells": on.tolist(), "sigma": np.sqrt(r + q + (0.05 * F[on]) ** 2).tolist(), "sigma_of_each_block": {"C_resp": np.sqrt(r).tolist(), "C_PL5D": np.sqrt(q).tolist()}}
            z |= {f"{name}/f": F[on], f"{name}/cells": on}
        side = {n: {"side": x} for n, x in A.ADDED.items() if not n.startswith("truth")}
        cls.projection = {"views": views, "members": {"cresp": {n: x for n, x in side.items() if "_" in n}, "periods": {n: x for n, x in side.items() if "_" not in n}}}
        names = [f"R{i:02d}" for i in range(16)]
        cls.texts = {"projection": json.dumps(cls.projection), "run periods": json.dumps({"C_PL5D": {"C_PL5D_rel": P16.tolist()}}),
                     "response": "\n".join([",".join(["cell", *names]), *(",".join([n, *map(repr, map(float, row))]) for n, row in zip(names, R16))]) + "\n"}
        cls.enterClassContext(mock.patch.dict(H.PINS, {"projection": (str(cls.d / "projection2.npz"), tc.savez(cls.d / "projection2.npz", C16_total=total, f16=F16, **z)[0])}))
        cls.enterClassContext(mock.patch.dict(A.PINS, {k: cls.put(k, x) for k, x in cls.texts.items()}))

    @classmethod
    def put(cls, name, text):
        f = cls.d / f"version2-{name.replace(' ', '-')}-{len(list(cls.d.glob('version2-*')))}"
        f.write_text(text)
        return str(f), digest(f)

    # ------------------------------------------------------------------------------------------ the second calculation

    @classmethod
    def sums(cls, u, where):
        """A union histogram in one table of bins, by plain sums."""
        y = u * VOL
        if where == "cells":
            return np.array([y[r].sum() for r in cls.regions])
        return np.einsum("abeqw->" + TP.KEEP[where], y).ravel()

    @classmethod
    def bins(cls, name, where, key="X"):
        if where != "cells" or name not in getattr(cls, "kept", {}):
            return super().bins(name, where, key)
        with np.load(cls.d / "new-unions" / f"{name}.union.npz") as z:
            u = z["union_xsec"]
        s = cls.scale.get(name)
        return cls.sums(u if s is None else u * s[tc.PARENT][:, None, None, None, None], where)

    @classmethod
    def by_hand_response(cls, where, ratio):
        d = [(cls.sums(cls.more[f"{x}_p1"], where) - cls.sums(cls.more[f"{x}_m1"], where)) / 2 * ratio for x in ("em", "meson", "other", "proton")]
        return sum(np.outer(y, y) for y in d)

    @classmethod
    def by_hand_periods(cls, where, on=slice(None)):
        e = json.loads((REPO / A.PINS["exposure"][0]).read_text())["constants"]["exposure_share"]
        r = {q: cls.sums(cls.more[q], where)[on] / cls.sums(cls.more[f"truth_{q}"], where)[on] for q in e}
        mean, two = sum(e[q] * r[q] for q in e), sum(x * x for x in e.values())
        return two / (1 - two) * sum(e[q] * np.outer(r[q] / mean - 1, r[q] / mean - 1) for q in e)

    def by_hand_scaling(self, t, s):
        """C_e's eigenvectors by hand, each with the factor of its rank, and the shares of the tune's own bins in each region."""
        c = self.bins(f"ll5d_{t}_central_T", "cells")
        tune = self.bins("L-5D-PV_e_tune_v1", "cells")
        Ce = self.second(t, "own", TJ.N_ALL, "cells")[3] - sum(np.outer(x, x) for x in (self.bins(f"L-5D-PV_e_{g}", "cells") / tune - 1 for g in M.mu.VERTICES)) * np.outer(c, c)
        trig = json.loads((REPO / A.PINS["factors"][0]).read_text())["fluctuation"]["trigger"]
        phi = np.repeat([x["phi"] if x["active"] else 1.0 for x in (trig[f"R{i}"] for i in (1, 2, 3))], (4, 4, 8))
        lam, V = np.linalg.eigh((Ce + Ce.T) / 2)
        D = sum((f - 1) * y * np.outer(u, u) for f, y, u in zip(phi, lam[::-1], V.T[::-1]))
        u = self.hist[f"ll5d_{t}_central_T"]["X"]
        W = np.array([self.sums(u * r, s) for r in self.regions]).T / c
        return W @ D @ W.T, np.divide((W * c).sum(axis=1), self.sums(u, s), out=np.zeros(len(W)), where=self.sums(u, s) != 0)

    def by_hand_all(self, t, s, on):
        """X, T, the values after the steps and the covariance of each reading, in the bins ``on``."""
        k = np.ix_(on, on)
        X, T, hat, C = self.second(t, "own", TJ.N_ALL, s)
        c, f = self.bins(f"ll5d_{t}_central_T", s)[on], self.bins("data_b-_j-", s)[on]
        full = np.ones(self.bins("data_b-_j-", s).size)
        S, inside = self.by_hand_scaling(t, s)
        R = self.by_hand_response(s, full)[k] * np.outer(c / f, c / f)
        P = self.by_hand_periods(s, on) * np.outer(c, c)
        return T[:, on], hat[:, on], {"tested": C[k], "scaled": C[k] + S[k], "reported": C[k] + S[k] + R + P}, inside[on]

    # -------------------------------------------------------------------------------------------------- the program

    def program(self, step, out, module=A, **change):
        """The program from its command line. ``change``: another file in place of one of the inputs."""
        f = {"data-files": self.d / "muon-step-data-files.json", "first-class": self.first_class, "own-class": self.own_class, "new-class": self.new_class, "rule": self.d / "rule.md",
             "seeds": self.d / "seeds.json", "added-files": self.d / "added.json"}
        if step == "read":
            f |= {"prepared": self.d / "ready" / "prepare.json", "pairs-readout": self.d / "bound" / "pairs.json", "pairs-bins": self.d / "bound" / "bins.tsv"}
        f.update({k.replace("_", "-"): x for k, x in change.items()})
        a = {"producer-repo": self.d, "root": self.d / "root", "added-root": self.d, "assembly": self.asm, "out": self.d / out, "expect-pins-sha256": "0" * 64,
             "first-unfolds": self.d / "unfolds", "first-unions": self.d / "unions", **{f"{g}-{k}": self.d / f"{g}-{k}" for g in TJ.G[1:] for k in ("unfolds", "unions")},
             **f, **{f"expect-{k}-sha256": digest(x) for k, x in f.items()}}
        with mock.patch.object(bd, "read_pins", lambda path: {**self.pins, "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = module.main([step, *(str(x) for k, y in a.items() for x in (f"--{k}", y))])
        return rc, log.getvalue()

    @staticmethod
    def raised_by_hand(used):
        """The target whose value less three standard errors is ``used``, by halving, and then three standard errors more."""
        se, low, high = lambda q: 3 * np.sqrt(q * (1 - q) / 20_000), used, 1.0
        for _ in range(200):
            q = (low + high) / 2
            low, high = (q, high) if q - se(q) < used else (low, q)
        return min(low + se(low), 1)

    @staticmethod
    def with_error(old, new):
        """The program with one place of its text changed."""
        text, bad = Path(A.__file__).read_text(), types.ModuleType("reported139_with_an_error")
        assert text.count(old) == 1, old
        bad.__file__ = A.__file__
        exec(compile(text.replace(old, new), A.__file__, "exec"), bad.__dict__)  # noqa: S102
        bad.N_VECTORS, bad.ADDED, bad.PINS = 20_000, A.ADDED, A.PINS
        return bad

    def stops(self, why, step="prepare", **change):
        rc, log = self.program(step, "stopped", **change)
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + why)
        self.assertFalse((self.d / "stopped").exists())

    def listed(self, s):
        """The tested bins: all but the committed empty ones."""
        return np.setdiff1d(np.arange(h.N_BINS[s]), json.loads((REPO / H.PINS["empty"][0]).read_text())["binnings"][N.NAMES139[s]]["empty"])

    def compare(self, folder, tables=tuple(h.SPECTRA)):
        """The covariances and every expected share of a prepared folder against the second calculation. Returns the first difference, or None."""
        d, z = json.loads((folder / "prepare.json").read_text()), np.load(folder / "covariances.npz")
        with bd.bound("muon", self.pins):
            w = J.load(self.space(), bd.modules(), A.programs().reader, toys=False) if not hasattr(type(self), "w_") else self.w_
            type(self).w_ = w
        for t in v.TUNES:
            for s in tables:
                on = self.listed(s)
                C, inside = self.by_hand_all(t, s, on)[2:]
                x = d["tables"][s][t]
                if x["bins"] != on.tolist() or not np.allclose(x["inside_the_sixteen_regions"], inside, rtol=1e-9, atol=1e-12):
                    return f"{t} {s}: bins"
                for r, want in C.items():
                    g = np.sqrt(np.diag(want))
                    if not np.allclose(z[f"{t}/{s}/{r}"] / np.outer(g, g), want / np.outer(g, g), rtol=0, atol=1e-8):
                        return f"{t} {s} {r}: covariance"
                with bd.bound("muon", self.pins):
                    at = J.covariance(t, "own", range(1, TJ.N_ALL + 1), s, np.isin(np.arange(h.N_BINS[s]), on), w, bd.modules(), v)
                sg = np.sqrt(np.diag(C["tested"]))
                laws = [v.null.Discrete(y.values / sg, y.probs) for y in at["laws"]]
                extra = {"tested": 0, "scaling": (C["scaled"] - C["tested"]) / np.outer(sg, sg)}
                for name, D in extra.items():
                    E = v.null.simulate(laws, at["gauss"] / np.outer(sg, sg) + D, 20_000, np.random.default_rng(SEEDS[t][s][name]))
                    for r, c in C.items():
                        q, y = c / np.outer(sg, sg), x["expected"][name][r]
                        want = (np.abs(E) <= np.sqrt(np.diag(q))).mean(axis=0)
                        both = (np.einsum("ij,jk,ik->i", E, np.linalg.inv(q), E) <= v.null.chi2_ppf(v.null.P0, len(on))).mean()
                        if not np.allclose(y["bins"]["share"], want, atol=2.1e-4) or y["joint"] is None or abs(y["joint"]["share"] - both) > 4.1e-4:
                            return f"{t} {s} {r}: shares with draws from {name}"
                        se = 3 * np.sqrt(np.array(y["bins"]["share"]) * (1 - np.array(y["bins"]["share"])) / 20_000)
                        if not (np.allclose(np.array(y["bins"]["share"]) - se, y["bins"]["less"], atol=1e-12) and np.allclose(np.array(y["bins"]["share"]) + se, y["bins"]["more"], atol=1e-12)):
                            return f"{t} {s} {r}: three standard errors"
        return None


class Numbers(World):
    def test_every_number_against_a_second_calculation(self):
        rc, log = self.program("prepare", "ready")
        self.assertEqual(rc, 0, log)
        self.assertIsNone(self.compare(self.d / "ready"))
        record = json.loads((self.d / "ready" / "record.json").read_text())
        self.assertFalse([k for k in record["inputs_sha256"] if "_toy_" in k])          # no pseudo-experiment before the expected counts are written
        rc, log2 = self.program("read", "read")
        self.assertEqual(rc, 0, log2)
        for text in (log, log2):                                    # nothing but checksums on the screen
            self.assertEqual([len(x.split()[0]) for x in text.splitlines()[:-1]], [64] * 3)
            self.assertIn("the values are only in the files", text.splitlines()[-1])
        before, d = json.loads((self.d / "ready" / "prepare.json").read_text()), json.loads((self.d / "read" / "read.json").read_text())
        self.assertEqual({k: digest(self.d / "read" / k) for k in ("read.json", "bins.tsv")}, json.loads((self.d / "read" / "record.json").read_text())["outputs_sha256"])
        self.assertIsNone(d["verdict"])
        with open(self.d / "read" / "bins.tsv") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        self.assertEqual(len(rows), (34 + 42 + 7 + 7 + 6) * 2 * 3)
        bound = json.loads((self.d / "bound" / "pairs.json").read_text())
        bound = {**bound["pairs"], **bound["beside_no_verdict"]}
        old = [dict(zip(x[0], y)) for x in [[ln.split("\t") for ln in (self.d / "bound" / "bins.tsv").read_text().splitlines()]] for y in x[1:]]
        cdf = v.null.binom_cdf
        for t in v.TUNES:
            for s in h.SPECTRA:
                on = self.listed(s)
                T, hat, C, inside = self.by_hand_all(t, s, on)
                e, mean = hat - T, T.mean(axis=0)
                for r, c in C.items():
                    mine = [x for x in rows if (x["table"], x["tune"], x["reading"]) == (s, t, r)]
                    col = lambda k: np.array([float(x[k]) for x in mine])  # noqa: B023,E731
                    self.assertEqual([int(x["bin"]) for x in mine], on.tolist())
                    n = (np.abs(e) <= np.sqrt(np.diag(c))).sum(axis=0)
                    np.testing.assert_array_equal(col("covered"), n)
                    np.testing.assert_allclose(col("sigma"), np.sqrt(np.diag(c)) / mean, rtol=1e-8)
                    np.testing.assert_allclose(col("inside_the_sixteen_regions"), inside, rtol=1e-9, atol=1e-12)
                    main, other = ("tested", "scaling") if r == "tested" else ("scaling", "tested")
                    x = before["tables"][s][t]["expected"]
                    np.testing.assert_allclose(col("expected"), M.N_TOYS * np.array(x[main][r]["bins"]["share"]), rtol=1e-12)
                    np.testing.assert_allclose(col("expected_with_the_other_draws"), M.N_TOYS * np.array(x[other][r]["bins"]["share"]), rtol=1e-12)
                    less, more = (np.array(x[main][r]["bins"][k]) for k in ("less", "more"))
                    if r == "tested":                                  # the bound target stays
                        less = np.array([float(y[f"{t}_target_used_2000"]) for y in old if y["spectrum"] == s and y["state"] == "tested"])
                        more = np.array([self.raised_by_hand(q) for q in less])
                    np.testing.assert_allclose(col("share_for_low"), less, rtol=1e-12)
                    np.testing.assert_allclose(col("share_for_high"), more, rtol=1e-12)
                    np.testing.assert_allclose(col("tune_over_data"), self.bins(f"ll5d_{t}_central_T", s)[on] / self.bins("data_b-_j-", s)[on], rtol=1e-9)
                    np.testing.assert_allclose(before["tables"][s][t]["tune_over_data"], col("tune_over_data"), rtol=1e-12)
                    low = d["tables"][s][t][r]["lowest"]
                    self.assertEqual((low["covered"], low["of"], [y["bin"] for y in low["at"]]), (n.min(), M.N_TOYS, on[n == n.min()].tolist()))
                    self.assertEqual([(y["name"], y["expected"]) for y in low["at"]], [(y["name"], float(y["expected"])) for y in mine if int(y["covered"]) == n.min()])
                    np.testing.assert_allclose(col("chance_this_low"), [cdf(int(a), M.N_TOYS, b) for a, b in zip(n, less)], rtol=1e-9)
                    np.testing.assert_allclose(col("chance_this_high"), [1 - cdf(int(a) - 1, M.N_TOYS, b) for a, b in zip(n, more)], rtol=1e-9)
                    self.assertEqual({y["says"] for y in mine}, {A.SAYS[r]})
                    j = d["tables"][s][t][r]["joint"]
                    g = np.sqrt(np.diag(c))
                    inside_joint = np.einsum("ij,jk,ik->i", e / g, np.linalg.inv(c / np.outer(g, g)), e / g) <= v.null.chi2_ppf(v.null.P0, len(on))
                    self.assertEqual((j["covered"], j["of"]), (int(inside_joint.sum()), M.N_TOYS))
                    self.assertEqual(j["expected"], M.N_TOYS * x[main][r]["joint"]["share"])
                    self.assertEqual(j["share_for_low"], bound[s]["tunes"][t]["joint"]["target_used"] if r == "tested" else x[main][r]["joint"]["less"])
                    q = bound[s]["tunes"][t]["joint"]["target"]
                    self.assertAlmostEqual(j["share_for_high"], q + 3 * np.sqrt(q * (1 - q) / 20_000) if r == "tested" else x[main][r]["joint"]["more"], delta=1e-12)
                self.assertTrue((np.diag(C["scaled"]) > np.diag(C["tested"])).all() and (np.diag(C["reported"]) > np.diag(C["scaled"])).all())
        self.assertEqual(d["controls"]["2_existing_replicas_equal"], 8)
        # the high chance of the bound reading from its own draws, as it was before the third draft of the rule: found by the numbers above
        rc, log = self.program("read", "read-with-an-error", module=self.with_error('pick(main["more"])) if bound is None else bound', 'pick(main["more"])) if bound is None else (bound[0], pick(main["more"]))'))
        self.assertEqual(rc, 0, log)
        with open(self.d / "read-with-an-error" / "bins.tsv") as fh:
            wrong = list(csv.DictReader(fh, delimiter="\t"))
        self.assertEqual({x["reading"] for x, y in zip(rows, wrong) if x != y}, {"tested"})
        self.assertEqual({k for x, y in zip(rows, wrong) for k in x if x[k] != y[k]}, {"share_for_high", "chance_this_high"})

    def test_a_condition_that_fails_takes_that_reading_s_joint_count_from_both_tunes(self):
        rc, log = self.program("prepare", "whole")
        self.assertEqual(rc, 0, log)
        real, calls = v.conditioning, []

        def fails(C, n):
            """The second reading of E_avail with W fails at the first tune, in every pass of the program."""
            x = real(C, n)
            if len(C) == 42 and n == TJ.N_ALL:
                calls.append(1)
                if len(calls) % 6 == 2:
                    return {**x, "rank": 41, "holds": False}
            return x
        with mock.patch.object(v, "conditioning", fails):
            rc, log = self.program("prepare", "one-less")
        self.assertEqual(rc, 0, log)
        a, b = (json.loads((self.d / k / "prepare.json").read_text())["tables"] for k in ("whole", "one-less"))
        for t in v.TUNES:
            self.assertEqual(a["eavail_w"][t]["joint"], {"tested": True, "scaled": True, "reported": True})
            self.assertEqual(b["eavail_w"][t]["joint"], {"tested": True, "scaled": False, "reported": True})
            self.assertIsNone(b["eavail_w"][t]["expected"]["scaling"]["scaled"]["joint"])
            self.assertEqual(b["eavail_w"][t]["expected"]["scaling"]["reported"], a["eavail_w"][t]["expected"]["scaling"]["reported"])
        self.assertEqual([b["eavail_w"][t]["conditions"]["scaled"]["fails"] for t in v.TUNES], [["rank"], []])
        self.assertEqual(a["q3"], b["q3"])


#: one error each: what it is, the program's text, and the text with the error. A control or the second calculation has to find it
ERRORS = {
    "C_e with the generators' spread": ('if k != "model")', "if True)"),
    "the statistics missing in C_e": ('if k != "model")', 'if k not in ("model", "stat"))'),
    "groups from another C_e: the other tune's": ('scaling16(j205.covariance(t, "own"', 'scaling16(j205.covariance(v.TUNES[::-1][v.TUNES.index(t)], "own"'),
    "groups from another C_e: the first weights'": ('scaling16(j205.covariance(t, "own"', 'scaling16(j205.covariance(t, "first"'),
    "groups from the data's C_e": ("p.b5d.fluctuation_block(Ce, trig)[0] - Ce", '(lambda S: S @ Ce @ S)((lambda V, f: (V * f) @ V.T)(np.linalg.eigh(matrix16((p.v.REPO / '
                                   'PINS["version 1\'s C_e"][0]).read_bytes()))[1][:, ::-1], np.sqrt(np.repeat([x["phi"] if x["active"] else 1.0 for x in trig.values()], (4, 4, 8))))) - Ce'),
    "C_e with the 50 old replicas": ('range(1, j205.N_ALL + 1), "cells"', 'range(1, j205.N_OLD + 1), "cells"'),
    "the factors in another order": ('trig = {r: f["trigger"][f"R{r + 1}"]', 'trig = {r: f["trigger"][f"R{3 - r}"]'),
    "the factors in another order after control 3": ("p.b5d.fluctuation_block(Ce, trig)", "p.b5d.fluctuation_block(Ce, {0: trig[2], 1: trig[1], 2: trig[0]})"),
    "V_F in place of V_F - C_e": ("fluctuation_block(Ce, trig)[0] - Ce", "fluctuation_block(Ce, trig)[0]"),
    "W from the data's result": ('x["tables"].overlap(s, x["central"][t])', 'x["tables"].overlap(s, x["central"][None])'),
    "the part outside the regions scaled too": ("return both / np.array", "return (total / both.sum(axis=1))[:, None] * both / np.array"),
    "X / F left out": ("s, use, X / F, m", "s, use, 0 * X + 1, m"),
    "X / F turned over": ("s, use, X / F, m", "s, use, F / X, m"),
    "X / F in the first bin only": ("s, use, X / F, m", "s, use, 0 * X + (X / F)[0], m"),
    "the whole difference in place of half": ("for s in SPECIES) * np.outer", "for s in SPECIES) * 4 * np.outer"),
    "a particle group missing": ("for s in SPECIES) * np.outer", "for s in SPECIES[1:]) * np.outer"),
    "the energy response too large, after control 2": ('"response": response(x["added"], s, use, X / F, m["sa"])', '"response": 1.25 * response(x["added"], s, use, X / F, m["sa"])'),
    "the run periods with the data's result": ('"periods": periods(x["added"], s, use, X,', '"periods": periods(x["added"], s, use, F,'),
    "the run periods without the simulation's ratio": ("added[P][where][use] / T[P]", "added[P][where][use]"),
    "equal exposure shares": ("return {k: float(e[k]) for k in PERIODS}", "return {k: 1 / 3 for k in PERIODS}"),
    "no scaling in the draws": ('"scaling": ("scaling",)}  ', '"scaling": ()}  '),
    "the energy response in the draws": ('"scaling": ("scaling",)}  ', '"scaling": ("scaling", "response")}  '),
    "the run periods in the draws": ('"scaling": ("scaling",)}  ', '"scaling": ("scaling", "periods")}  '),
    "scaling in the draws without it": ('DRAWS = {"tested": ()', 'DRAWS = {"tested": ("scaling",)'),
    "no run periods in the third reading": ('"reported": ("scaling", "response", "periods")', '"reported": ("scaling", "response")'),
    "no scaling in the third reading": ('"reported": ("scaling", "response", "periods")', '"reported": ("response", "periods")'),
    "the energy response in the second reading": ('"scaled": ("scaling",), "rep', '"scaled": ("scaling", "response"), "rep'),
    "the shares against the tested sigma": ("(size <= sigma[r])", '(size <= sigma["tested"])'),
    "the joint region of the tested covariance": ("np.linalg.eigh(C[r])", 'np.linalg.eigh(C["tested"])'),
    "one seed for both draws": ("default_rng(seeds[name])", 'default_rng(seeds["tested"])'),
    "three standard errors turned over": ('"less": np.clip(share - se', '"less": np.clip(share + se'),
}


class Planted(World):
    def test_each_planted_error_is_found(self):
        rc, log = self.program("prepare", "right")
        self.assertEqual((rc, self.compare(self.d / "right")), (0, None), log)
        found = {}
        for i, (what, (old, new)) in enumerate(ERRORS.items()):
            with self.subTest(what):
                rc, log = self.program("prepare", f"error-{i}", module=self.with_error(old, new))
                found[what] = log.strip() if rc else self.compare(self.d / f"error-{i}")
                self.assertTrue(found[what], what)
                self.assertNotRegex(str(found[what]), r"STOP \w*Error at")          # found by a control or by the numbers, not by a crash


class Stops(World):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rc, log = cls("args").program("prepare", "ready")
        assert rc == 0, log

    def other(self, name, text):
        f = self.d / f"other-{name}"
        f.write_text(text if isinstance(text, str) else json.dumps(text))
        return f

    def control2(self, out, **change):
        """The step with control 2 alone. It has no option for a folder of a tune, a replica or a pseudo-experiment."""
        f = {"data-files": self.d / "muon-step-data-files.json", "added-files": self.d / "added.json", **{k.replace("_", "-"): x for k, x in change.items()}}
        a = {"producer-repo": self.d, "root": self.d / "root", "added-root": self.d, "out": self.d / out, "expect-pins-sha256": "0" * 64, **f, **{f"expect-{k}-sha256": digest(x) for k, x in f.items()}}
        with mock.patch.object(bd, "read_pins", lambda path: {**self.pins, "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = A.main(["control2", *(str(x) for k, y in a.items() for x in (f"--{k}", y))])
        return rc, log.getvalue()

    def test_control_2_alone(self):
        closed = AssertionError("a member was opened")
        with mock.patch.object(J, "load", side_effect=closed), mock.patch.object(J, "members", side_effect=closed), mock.patch.object(J.muon139, "read_member", side_effect=closed):
            self.assertEqual(self.control2("alone"), (0, "CONTROL 2: pass\n"))
            seen = json.loads((self.d / "alone" / "record.json").read_text())["inputs_sha256"]
            self.assertEqual([k for k in seen if k.startswith("union/")], ["union/data_b-_j-"])
            self.assertEqual(sorted(k for k in seen if k.startswith("added/")), sorted(f"added/{n}" for n in A.ADDED))
            self.assertFalse([k for k in seen if any(w in k for w in ("ll5d_", "_stat_", "_toy_", "product/"))])
            for name, edit, line in (("projection", lambda d: d["views"]["J-Eav-W"]["sigma_of_each_block"]["C_resp"].__setitem__(5, 1.0), "C_resp in eavail_w"),
                                     ("projection", lambda d: d["views"]["P-W"]["sigma_of_each_block"]["C_PL5D"].__setitem__(0, 1.0), "C_PL5D in w"),
                                     ("run periods", lambda d: d["C_PL5D"]["C_PL5D_rel"][3].__setitem__(4, 1.0), "the run periods on the sixteen regions")):
                d = json.loads(self.texts[name])
                edit(d)
                with mock.patch.dict(A.PINS, {name: self.put(name, json.dumps(d))}):
                    self.assertEqual(self.control2("not-alone"), (3, f"STOP control 2: {line}\n"))
                self.assertFalse((self.d / "not-alone").exists())
            d = json.loads((self.d / "muon-step-data-files.json").read_text())
            other = copy.deepcopy(d)
            other["members"]["data_b-_j-"]["union"][0] = "../x.npz"
            self.assertEqual(self.control2("not-alone", data_files=self.other("data-files", other)), (3, "STOP data_b-_j-: a bad path\n"))
            other = copy.deepcopy(d)
            other["members"]["data_b-_j-"]["union"][1] = "0" * 64
            self.assertRegex(self.control2("not-alone", data_files=self.other("data-files", other))[1], "^STOP control 1: .* is not at its sha256\n$")

    def test_a_tested_bin_that_is_not_positive_stops(self):
        """hadronic139's function leaves such a bin out. The controls that would see the changed number first are switched off here."""
        real = J.load
        without = self.with_error('    need(int(b["use"].sum()) == N_TESTED[s],', '    need(True,')
        for name, value in (("ll5d_ar23_central_T", 0.0), (A.CENTRAL, -1.0)):
            def load(*a, name=name, value=value, **k):
                w = real(*a, **k)
                X = {s: np.array(x) for s, x in w["got"][name]["X"].items() if s != "sums"}
                X["q3"][2] = value
                return {**w, "got": {**w["got"], name: {**w["got"][name], "X": {**w["got"][name]["X"], **X}}}}
            off = {"control4": lambda *a: None, "control2": lambda *a: "off"}
            with mock.patch.object(J, "load", load), mock.patch.object(H, "committed_centrals", lambda *a: 0.0):
                with mock.patch.multiple(A, **off):
                    self.stops("q3: not the bound reading's bins")
                if name == "ll5d_ar23_central_T":                   # without the check the bin would be missing and nothing would say so
                    with mock.patch.multiple(without, **off):
                        rc, log = self.program("prepare", "one-bin-less", module=without)
                    self.assertEqual(rc, 0, log)
                    self.assertEqual(json.loads((self.d / "one-bin-less" / "prepare.json").read_text())["tables"]["q3"]["g18"]["bins"], [0, 1, 3, 4, 5, 6])

    def test_the_seeds(self):
        def seeds(edit):
            d = copy.deepcopy(SEEDS)
            edit(d)
            return self.other("seeds", {"schema": A.SCHEMA_SEEDS, "seeds": d})
        self.stops("used twice", seeds=seeds(lambda d: d["ar23"]["q3"].update(tested=d["g18"]["q3"]["tested"])))
        self.stops("by an earlier reading", seeds=seeds(lambda d: d["ar23"]["q3"].update(tested=H.SEEDS["g18"][0])))
        self.stops("not two per tune and table", seeds=seeds(lambda d: d["g18"].pop("w")))
        self.stops("not two per tune and table", seeds=seeds(lambda d: d["g18"]["w"].pop("scaling")))
        self.stops("not ll5d139-reported-seeds/1", seeds=self.other("seeds", {"schema": "x", "seeds": SEEDS}))

    def test_the_added_files(self):
        def files(edit):
            d = copy.deepcopy(self.files14)
            edit(d)
            return self.other("added", {"schema": A.SCHEMA_ADDED, "members": d})
        self.stops("not version 2's fourteen", added_files=files(lambda d: d.pop("PA")))
        self.stops("not version 2's fourteen", added_files=files(lambda d: d.update(PA=d["PB"])))
        self.stops("control 1: PB.npz is not at its sha256", added_files=files(lambda d: d["PA"].__setitem__(0, "added/PB.npz")))
        self.stops("a bad path", added_files=files(lambda d: d["PA"].__setitem__(0, "../x.npz")))

    def test_version_2_s_terms_and_version_1_s_factors(self):
        def pin(name, text):
            return mock.patch.dict(A.PINS, {name: self.put(name, text)})

        def projection(edit):
            d = copy.deepcopy(self.projection)
            edit(d)
            return pin("projection", json.dumps(d))
        for k in ("C_resp", "C_PL5D"):
            with projection(lambda d: d["views"]["J-Eav-W"]["sigma_of_each_block"][k].__setitem__(5, d["views"]["J-Eav-W"]["sigma_of_each_block"][k][5] * (1 + 1e-6))):
                self.stops(f"control 2: {k} in eavail_w")
        with projection(lambda d: d["views"]["P-W"]["cells"].pop()):
            self.stops("control 2: w has other filled bins")
        with projection(lambda d: d["members"]["cresp"]["em_m1"].update(side="0")):
            self.stops("control 2: version 2's projection was made from other files")
        head, first, *rest = self.texts["response"].splitlines()
        x = first.split(",")
        with pin("response", "\n".join([head, ",".join([x[0], repr(float(x[1]) * (1 + 1e-6)), *x[2:]]), *rest]) + "\n"):
            self.stops("control 2: the energy response on the sixteen regions")
        d = json.loads(self.texts["run periods"])
        d["C_PL5D"]["C_PL5D_rel"][3][4] *= 1 + 1e-4
        with pin("run periods", json.dumps(d)):
            self.stops("control 2: the run periods on the sixteen regions")
        real = A.response

        def pair(added, where, use, ratio, sa_):
            y = real(added, where, use, ratio, sa_)
            if where == "eavail_q3":                                # an element between two bins, which no sigma shows
                y[0, 8] += 1e-3 * np.sqrt(y[0, 0] * y[8, 8])
                y[8, 0] = y[0, 8]
            return y
        with mock.patch.object(A, "response", pair):
            self.stops("control 2: the energy response of eavail_q3, summed, is not that of eavail")
        path = REPO / A.PINS["version 1's V_F"][0]
        head, first, *rest = path.read_text().splitlines()
        x = first.split(",")
        with pin("version 1's V_F", "\n".join([head, ",".join([x[0], repr(float(x[1]) * (1 + 1e-9)), *x[2:]]), *rest]) + "\n"):
            self.stops("control 3")

    def test_the_bins_made_from_sets_of_cells(self):
        with mock.patch.object(A.Tables, "project", lambda self, u, names=None, f=A.Tables.project: {k: y * (1 + 1e-9) for k, y in f(self, u, names).items()}):
            self.stops("control [24]")

    def test_the_second_step(self):
        d = json.loads((self.d / "ready" / "prepare.json").read_text())

        def put(doc, **matrices):
            z = {**np.load(self.d / "ready" / "covariances.npz"), **matrices}
            (self.d / "again").mkdir(exist_ok=True)
            sha = tc.savez(self.d / "again" / "covariances.npz", **z)[0]
            (self.d / "again" / "prepare.json").write_text(json.dumps({**doc, "covariances_sha256": sha}))
            return self.d / "again" / "prepare.json"
        for k in ("rule_sha256", "seeds_sha256", "added_files_sha256", "classes_sha256", "step"):
            self.stops("another one's", "read", prepared=put({**d, k: "0"}))
        code, mine = d["code_sha256"], "nd-unfolding/ensemble/ll5d139/reported139.py"
        self.assertEqual(code[mine], digest(Path(A.__file__)))
        self.assertLessEqual({"nd-unfolding/fd_ct_5b_audit.py", "nd-unfolding/ensemble/ll5d139/joint205_139.py"}, set(code))
        with mock.patch.object(J, "load", side_effect=AssertionError("a member was opened")):
            for other in ({**code, mine: "0" * 64}, {k: x for k, x in code.items() if k != mine}, {**code, "one_more.py": "0" * 64}, {}, None):
                self.stops("the code is not the first step's", "read", prepared=put({**d, "code_sha256": other}))
        C = np.load(self.d / "ready" / "covariances.npz")["ar23/w/reported"].copy()
        C[1, 2] += 1e-9 * np.sqrt(C[1, 1] * C[2, 2])
        self.stops("a covariance is not the prepared one", "read", prepared=put(d, **{"ar23/w/reported": C}))

    def test_the_bound_reading_has_to_come_back(self):
        whole = json.loads((self.d / "bound" / "pairs.json").read_text())
        x = copy.deepcopy(whole)
        x["pairs"]["eavail_w"]["tunes"]["ar23"]["joint"]["covered"] += 1
        self.stops("control 1: ar23: eavail_w: the bound joint count", "read", pairs_readout=self.other("pairs", x))
        self.stops("not pairs139's of these members", "read", pairs_readout=self.other("pairs", {**whole, "classes_sha256": {}}))
        head, *rows = [ln.split("\t") for ln in (self.d / "bound" / "bins.tsv").read_text().splitlines()]
        for column, new in (("ar23_covered_2000", lambda y: str(int(y) + 1)), ("g18_sigma_2000", lambda y: repr(float(y) * (1 + 1e-10)))):
            y = copy.deepcopy(rows)
            i = next(i for i, r in enumerate(y) if r[0] == "q3")
            y[i][head.index(column)] = new(y[i][head.index(column)])
            self.stops(f"control 1: {column.split('_')[0]}: q3: the bound reading doesn't come back", "read", pairs_bins=self.other("bins", "\n".join("\t".join(r) for r in [head, *y]) + "\n"))

    def test_the_output_is_all_or_nothing(self):
        calls = []
        with mock.patch.object(A, "open", lambda f, m="r", o=open: calls.append(f) or (o(f, m) if len(calls) < 3 else (_ for _ in ()).throw(OSError("full"))), create=True):
            self.stops("OSError")
        self.assertEqual(len(calls), 3)
        rc, log = self.program("prepare", "ready")
        self.assertEqual(rc, 3)
        self.assertIn("exists", log)


class Rules(unittest.TestCase):
    def test_the_pins_of_version_1_are_the_scaling_s_own(self):
        for mine, key in (("factors", "blocks5d_json"), ("version 1's V_F", "v_f_csv"), ("version 1's C_e", "c_e_csv")):
            self.assertEqual(A.PINS[mine], (fd_vf_addition.SOURCES[key], fd_vf_addition.PINS[key]))

    def test_the_defaults_outside_the_made_up_world(self):
        self.assertEqual((A.N_VECTORS, J.N_ALL, v.null.SE_MARGIN, v.N_PSEUDO), (2_000_000, 2000, 3, 300))
        self.assertEqual(len(A.ADDED), 14)
        self.assertEqual({n for n in A.ADDED if n[-2:] in ("m1", "p1")}, {f"{s}_{e}" for s in A.SPECIES for e in ("m1", "p1")})

    def test_the_readings(self):
        self.assertEqual(A.READINGS, {"tested": (), "scaled": ("scaling",), "reported": ("scaling", "response", "periods")})
        self.assertEqual(A.DRAWS, {"tested": (), "scaling": ("scaling",)})
        self.assertEqual(A.MAIN, {"tested": "tested", "scaled": "scaling", "reported": "scaling"})
        sentence = "The scaling was measured with pseudo-experiments of these same two generator tunes, at a pion mass of 135 MeV. So this reading is not an independent test of it."
        self.assertTrue(all(A.SAYS[r].startswith(sentence) for r in ("scaled", "reported")) and "an assumption" in A.SAYS["reported"])
        self.assertTrue(A.SAYS["reported"].endswith("The pseudo-experiments never vary them. The count is compared with the expected count beside it, not with 68.27%."))
        self.assertEqual((A.N_TESTED, sum(A.N_TESTED.values())), ({"eavail": 7, "q3": 7, "w": 6, "eavail_q3": 34, "eavail_w": 42}, 96))

    def test_the_lowest_count_names_every_bin_that_has_it(self):
        c = [({"bin": i}, {"covered": k, "of": 300, "expected": e}) for i, (k, e) in enumerate(((201, 205.0), (190, 204.0), (190, 230.0)))]
        self.assertEqual(A.lowest(c), {"covered": 190, "of": 300, "at": [{"bin": 1, "expected": 204.0}, {"bin": 2, "expected": 230.0}]})

    def test_the_bound_target_raised(self):
        for p in (0.683, 0.5, 0.99, 0.02):
            se = 3 * (p * (1 - p) / 2_000_000) ** 0.5
            self.assertAlmostEqual(A.raised(p - se, v.null), p + se, delta=1e-12)
        self.assertEqual(A.raised(1.0, v.null), 1.0)

    def test_the_chances_by_plain_counting(self):
        from math import comb
        low, high = A.chances(5, 7, 0.6, 0.7, v.null)
        self.assertAlmostEqual(low, sum(comb(7, i) * 0.6 ** i * 0.4 ** (7 - i) for i in range(6)), delta=1e-12)
        self.assertAlmostEqual(high, sum(comb(7, i) * 0.7 ** i * 0.3 ** (7 - i) for i in range(5, 8)), delta=1e-12)

    def test_a_scaling_that_nothing_can_be_drawn_from_stops(self):
        p, C = A.programs(), np.diag(np.arange(16.0, 0, -1))
        less = {r: {"active": True, "phi": 0.5} for r in range(3)}
        with self.assertRaisesRegex(bd.Refusal, "not a covariance"):
            A.scaling16({"blocks": {"stat": C}}, less, p)
        with self.assertRaisesRegex(bd.Refusal, "one of the sixteen modes"):
            A.scaling16({"blocks": {"stat": np.diag([*np.arange(16.0, 1, -1), 0])}}, less, p)
        D, edges = A.scaling16({"blocks": {"stat": C, "model": C}}, {0: {"active": True, "phi": 2.0}, 1: {"active": False, "phi": 9.0}, 2: {"active": True, "phi": 3.0}}, p)
        np.testing.assert_allclose(np.diag(D), [16, 15, 14, 13, 0, 0, 0, 0, 16, 14, 12, 10, 8, 6, 4, 2], atol=1e-12)
        self.assertEqual({k: round(x, 12) for k, x in edges.items()}, {"4/5": round(13 / 12, 12), "8/9": round(9 / 8, 12)})


if __name__ == "__main__":
    unittest.main()
