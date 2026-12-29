"""LL5D-139's joint tests of the two pairs (pairs139.py) on the made-up world of the 205-bin test: 230 replicas per tune, and reading D's own result with 24.

    python3 -B nd-unfolding/tests/test_pairs139.py

``Program`` compares every count with a second calculation by plain sums, and changes one input at a time; ``Rules`` needs no files.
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
import test_joint205_139 as TJ  # noqa: E402
import pairs139 as P  # noqa: E402
import replica_noise  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
import v2_hadronic_cov_run as N  # noqa: E402
from test_ll5d139 import REPO, bd, digest, ll5d  # noqa: E402

M, J, H, v, run, tc = TJ.M, TJ.J, P.had, TJ.v, TJ.run, TJ.tc
READ_MEMBER = TJ.READ_MEMBER
KEEP = {"eavail": "e", "q3": "q", "w": "w", "eavail_q3": "eq", "eavail_w": "ew"}
NOISE = functools.partial(replica_noise.replica_noise, n_errors=2000, n_redraws=4)
FLAG_COUNT = functools.lru_cache(None)(v.null.flag_count)
RULES135 = "docs/orchestration/state/v2-20261130/hadronic-cov135-20261224/DECLARATION.md"


class World(TJ.World):
    """The 205-bin test's files, and hadronic139.py's own output format for the group that decides, made by its own functions."""

    @classmethod
    def setUpClass(cls):
        known = {}

        def once(name, e, files, place, v_, scale=None):
            k = (name, e["product"][1], e["union"][1], json.dumps(e["says"], sort_keys=True), type(place).__module__)
            if k not in known:
                known[k] = READ_MEMBER(name, e, files, place, v_, scale)
            return known[k]
        cls.enterClassContext(mock.patch.object(J.muon139, "read_member", once))
        super().setUpClass()
        z = {}
        for s, name in N.NAMES139.items():
            x = cls.bins("data_b-_j-", s)
            z |= {f"{name}/f": x[x != 0], f"{name}/cells": np.flatnonzero(x)}
        for p in (mock.patch.object(H, "N_VECTORS", 20_000), mock.patch.object(P, "N_VECTORS", 20_000), mock.patch.object(v.null, "flag_count", FLAG_COUNT),
                  mock.patch.object(replica_noise, "replica_noise", NOISE),
                  mock.patch.dict(H.PINS, {"projection": (str(cls.d / "projection.npz"), tc.savez(cls.d / "projection.npz", **z)[0])})):
            cls.enterClassContext(p)
        cls.amendment = cls.d / "amendment.md"
        cls.amendment.write_text("made up")
        cls.reading_d()

    @classmethod
    def reading_d(cls):
        c, p = cls("args"), P.programs()
        lim, lists = p.h.family_limits(joint_tests=H.JOINT_TESTS), H.empty_lists(p.run.Files(), p)
        with bd.bound("muon", cls.pins):
            m = bd.modules()
            w = J.load(c.space(), m, p.reader, toys=True)
            r = H.measure(w["got"], w, lists, lim, m, p)
        cls.told = {"schema": "ll5d139-hadronic/1", "definition": "139", "facts": p.run.plain(H.facts(r, lim, p))}
        (cls.d / "hadronic.json").write_text(json.dumps(cls.told))
        (cls.d / "hadronic.tsv").write_text(H.table(r, lim, p))

    def space(self):
        s = J.argparse.Namespace(root=self.d / "root", assembly=self.asm, data_files=self.d / "muon-step-data-files.json")
        for g, c in zip(TJ.G, (self.first_class, self.own_class, self.new_class)):
            for k in ("unfolds", "unions"):
                setattr(s, f"{g}_{k}", self.d / (k if g == "first" else f"{g}-{k}"))
            setattr(s, f"{g}_class", c)
            setattr(s, f"expect_{g}_class_sha256", digest(c))
        s.expect_data_files_sha256 = digest(s.data_files)
        return s

    @classmethod
    def bins(cls, name, where, key="X"):
        """One of the five spectra by plain sums. The new replicas' histograms are read from their files again."""
        if where not in h.SPECTRA:
            return super().bins(name, where, key)
        if name in getattr(cls, "kept", {}):
            with np.load(cls.d / "new-unions" / f"{name}.union.npz") as z:
                u = z["union_xsec"]
        else:
            u = cls.hist[f"own:{name}" if cls.own and "_block_" in name else name][key]
        s = cls.scale.get(name)
        u = (u if s is None else u * s[tc.PARENT][:, None, None, None, None]) * v.VOLUME.reshape(v.SHAPE)
        return np.einsum("abeqw->" + KEEP[where], u).ravel()

    def pairs(self, out="stopped", **change):
        """The program from its command line. ``change``: another file in place of one of the inputs."""
        f = {"data-files": self.d / "muon-step-data-files.json", "first-class": self.first_class, "own-class": self.own_class, "new-class": self.new_class,
             "hadronic-readout": self.d / "hadronic.json", "hadronic-bins": self.d / "hadronic.tsv", "amendment": self.amendment, **{k.replace("_", "-"): x for k, x in change.items()}}
        a = {"producer-repo": self.d, "root": self.d / "root", "assembly": self.asm, "out": self.d / out, "expect-pins-sha256": "0" * 64,
             "first-unfolds": self.d / "unfolds", "first-unions": self.d / "unions", **{f"{g}-{k}": self.d / f"{g}-{k}" for g in TJ.G[1:] for k in ("unfolds", "unions")},
             **f, **{f"expect-{k}-sha256": digest(x) for k, x in f.items()}}
        with mock.patch.object(bd, "read_pins", lambda path: {**self.pins, "sha256": "0" * 64}), contextlib.redirect_stdout(io.StringIO()) as log:
            rc = P.main([str(x) for k, y in a.items() for x in (f"--{k}", y)])
        return rc, log.getvalue()

    def stops(self, why, **change):
        rc, log = self.pairs(**change)
        self.assertEqual((rc, log.count("\n")), (3, 1), log)
        self.assertRegex(log, "^STOP .*" + why)
        self.assertFalse((self.d / "stopped").exists())


class Program(World):                                              # one made-up world for all of these tests
    def test_every_number_against_a_second_calculation(self):
        rc, log = self.pairs("one")
        self.assertEqual(rc, 0, log)
        self.assertEqual([len(x.split()[0]) for x in log.splitlines()[:-1]], [64] * 3)
        self.assertEqual(log.splitlines()[-1], "LL5D139-PAIRS written: the values are only in the files")
        d, record = (json.loads((self.d / "one" / f"{k}.json").read_text()) for k in ("pairs", "record"))
        self.assertEqual({k: digest(self.d / "one" / k) for k in ("pairs.json", "bins.tsv")}, record["outputs_sha256"])
        head, *rows = [x.split("\t") for x in (self.d / "one" / "bins.tsv").read_text().splitlines()]
        rows = [dict(zip(head, r)) for r in rows]
        self.assertEqual(len(rows), 111)
        listed = json.loads((REPO / H.PINS["empty"][0]).read_text())["binnings"]
        self.assertEqual({s: x["tested"] for s, x in {**d["pairs"], **d["beside_no_verdict"]}.items()}, {"eavail_q3": 34, "eavail_w": 42, "eavail": 7, "q3": 7, "w": 6})
        for i, s in enumerate(h.SPECTRA):
            on = np.setdiff1d(np.arange(h.N_BINS[s]), listed[N.NAMES139[s]]["empty"])
            mine = [r for r in rows if r["spectrum"] == s and r["state"] == "tested"]
            self.assertEqual([int(r["bin"]) for r in mine], on.tolist())
            x, limit = (d["pairs"] if s in h.PAIRS else d["beside_no_verdict"])[s], 0.025 / (5 if s in h.PAIRS else 3)
            for t in ll5d.TRUTHS:
                for n, end in ((TJ.N_ALL, "2000"), (M.N_STAT, "50")):
                    X, T, hat, C = self.second(t, "own", n, s)
                    C, e, mean = C[np.ix_(on, on)], (hat - T)[:, on], T.mean(axis=0)[on]
                    np.testing.assert_allclose([float(r[f"{t}_sigma_{end}"]) for r in mine], np.sqrt(np.diag(C)) / mean, rtol=1e-8)
                    np.testing.assert_array_equal([int(r[f"{t}_covered_{end}"]) for r in mine], (np.abs(e) <= np.sqrt(np.diag(C))).sum(axis=0))
                    if end == "2000":
                        sg, j = np.sqrt(np.diag(C)), x["tunes"][t]["joint"]
                        inside = np.einsum("ij,jk,ik->i", e / sg, np.linalg.inv(C / np.outer(sg, sg)), e / sg) <= v.null.chi2_ppf(v.null.P0, len(on))
                        self.assertEqual((j["covered"], j["of"], j["replicas"]), (int(inside.sum()), M.N_TOYS, TJ.N_ALL))
                        self.assertEqual((j["seeds"], j["limit"]), ({"target": H.SEEDS[t][i], "noise": H.NOISE_SEEDS[t][i]}, limit))
                        self.assertAlmostEqual(j["target_used"], j["target"] - 3 * np.sqrt(j["target"] * (1 - j["target"]) / 20_000), delta=1e-12)
                        self.assertTrue(0.6 < j["target"] < 0.8)
                        k = j["largest_low_count"]
                        self.assertTrue(v.null.binom_cdf(k, 300, j["target_used"]) < limit <= v.null.binom_cdf(k + 1, 300, j["target_used"]))
                        self.assertEqual(j["low"], j["covered"] <= k)
                        self.assertTrue(all(0 <= j[f"chance_low_{q}_noise"] <= 1 for q in ("without", "with")))
            low = [x["tunes"][t]["joint"]["low"] for t in ll5d.TRUTHS]
            self.assertEqual(x["joint"], "low" if any(low) else "not low")
        for s in h.SINGLE:                                          # the bound result stands beside, as it was
            self.assertEqual(d["beside_no_verdict"][s]["bound_with_50"], {t: self.told["facts"][s]["tunes"][t]["joint"] for t in ll5d.TRUTHS})
        for s in h.PAIRS:
            self.assertEqual(d["pairs"][s]["bins_low_in_reading_d"], [x["bin"] for x in self.told["facts"][s]["low_bins"]])
            self.assertEqual(d["pairs"][s]["row"], P.row(bool(self.told["facts"][s]["low_bins"]), d["pairs"][s]["joint"]))

    def test_reading_d_has_to_come_back(self):
        def told(edit):
            x = copy.deepcopy(self.told)
            edit(x)
            return self.changed("told", x)
        self.stops("not reading D's readout", hadronic_readout=told(lambda x: x.update(schema="z")))
        self.stops("control 4: ar23: q3: .*joint count", hadronic_readout=told(lambda x: x["facts"]["q3"]["tunes"]["ar23"]["joint"].update(covered=300)))
        head, *rows = [x.split("\t") for x in (self.d / "hadronic.tsv").read_text().splitlines()]
        for column, new in (("ar23_covered", lambda x: str(int(x) + 1)), ("g18_sigma", lambda x: repr(float(x) * (1 + 1e-6)))):
            y = copy.deepcopy(rows)
            at = next(i for i, r in enumerate(y) if r[0] == "eavail_w" and r[3] == "tested")
            y[at][head.index(column)] = new(y[at][head.index(column)])
            (self.d / "other.tsv").write_text("\n".join("\t".join(r) for r in [head, *y]) + "\n")
            self.stops(f"control 4: {column.split('_')[0]}: eavail_w: .*bins", hadronic_bins=self.d / "other.tsv")

    def test_the_new_replicas_and_the_folder(self):
        self.stops("control 2", new_class=self.changed("new", {**self.new_doc, "controls_equal": 7}))
        self.stops("not a PASS beside this main run", new_class=self.changed("new", {**self.new_doc, "verdict": "FAIL"}))
        y = copy.deepcopy(self.new_doc)
        y["unions"].pop("ll5d_g18_stat_40.npz")
        self.stops("control 5", new_class=self.changed("new", y))
        self.stops("exists, or its folder does not", out="root/none/x")

    def test_a_condition_that_fails_at_one_tune_takes_the_joint_test_from_both(self):
        holds = P.programs().units.conditioning

        def fails(at, n):
            x = holds(at, n)
            return {**x, "holds": bool(x["holds"] and not (n == TJ.N_ALL and len(at["C"]) == 42 and self.calls.append(1) is None and len(self.calls) == 1))}
        self.calls = []
        with mock.patch.object(P.programs().units, "conditioning", fails):
            rc, log = self.pairs("one-tune")
        self.assertEqual(rc, 0, log)
        d = json.loads((self.d / "one-tune" / "pairs.json").read_text())["pairs"]
        self.assertEqual((d["eavail_w"]["joint"], d["eavail_w"]["row"], [x["joint"] for x in d["eavail_w"]["tunes"].values()]), ("not evaluated", "no joint test", [None, None]))
        self.assertEqual(d["eavail_w"]["not_evaluated_because"], f"a condition on the matrix fails at {v.TUNES[0]}")
        self.assertIsNotNone(d["eavail_q3"]["tunes"]["g18"]["joint"])


class Rules(unittest.TestCase):
    def test_the_rows_are_the_135_mev_tests(self):
        text = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{RULES135}"], capture_output=True, text=True, check=True).stdout
        rows = re.findall(r"^\| ([^|]+) \|", text.split("## 5. Which facts")[1].split("## 6.")[0], re.M)
        self.assertEqual(rows[1:6], list(P.ROWS))
        self.assertIn("| the five joint tests | 0.025 / 5 | 183 or fewer | 66% / 87% / 98% |", text)
        self.assertEqual([P.row(b, j) for b, j in ((False, "low"), (True, "not low"), (True, "low"), (False, "not low"), (True, "not evaluated"))], list(P.ROWS))

    def test_the_limits(self):
        p = P.programs()
        lim = P.limits(p)
        self.assertEqual([P.limit_of(s, lim, p) for s in h.SPECTRA], [0.025 / 3] * 3 + [0.025 / 5] * 2)
        self.assertEqual([h.low_count(v.null.P0, x) for x in (0.025 / 5, 0.025 / 3)], [183, 184])
        self.assertEqual({k: x["pass"] for k, x in P.controls5(lim, p).items()}, {"pairs": True, "single": True})

    def test_one_low_tune_is_low_and_a_missing_one_is_no_verdict(self):
        j = lambda *x: P.outcome({t: {"joint": y if y is None else {"low": y}} for t, y in zip(v.TUNES, x)})  # noqa: E731
        self.assertEqual([j(True, False), j(False, False), j(None, None), j(False, True)], ["low", "not low", "not evaluated", "low"])

    def test_a_difference_from_the_bound_result_is_named(self):
        r = lambda a, b: {"tunes": {t: {"joint": None if y is None else {"low": y}} for t, y in zip(v.TUNES, (a, b))}}  # noqa: E731
        self.assertEqual(P.differences("w", {"w": r(True, False)}, r(True, False)), [])
        self.assertEqual(P.differences("w", {"w": r(True, False)}, r(False, False)), [v.TUNES[0]])
        self.assertEqual(P.differences("w", {"w": r(True, None)}, r(True, False)), [v.TUNES[1]])


if __name__ == "__main__":
    unittest.main()
