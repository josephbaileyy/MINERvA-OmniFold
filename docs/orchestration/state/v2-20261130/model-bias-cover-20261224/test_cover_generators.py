"""Tests of cover_generators.py on made-up files. None of the 80 files is opened.
usage: python3 -I -B test_cover_generators.py [CLOSURE-ROOT]
CLOSURE-ROOT, the folder of the 222 files at 135 MeV, is only needed for the tests of the 135 MeV check."""
import atexit, contextlib, hashlib, importlib.util, io, json, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None
spec = importlib.util.spec_from_file_location("cover_generators", HERE/"cover_generators.py")
cg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cg)
rg = cg.grading_program()
VIEWS = json.loads(cg.PROJECTION.read_bytes())["views"]
sha = lambda b: hashlib.sha256(b).hexdigest()


def other_uncertainty(scaling):
    """A made-up new covariance: each part but the starting-shape term times the bin's own factor between 0.6 and 1.5, half the correlation; scaling: with its own part."""
    d = json.loads(cg.PROJECTION.read_bytes())
    for S in cg.SPECTRA:
        v = d["views"][S]
        n = len(v["cells"])
        k = [.6 + .9*((7*i) % n)/n for i in range(n)]
        parts = v["sigma_by_block"]
        for name in parts:
            parts[name] = list(parts[name]) if name == "C_model" else [0.]*n if name == "inflation" else [a*b for a, b in zip(parts[name], k)]
        s = np.sqrt((np.array(list(parts.values()))**2).sum(0))
        c = np.array([[x if i == j else x/2 for j, x in enumerate(row)] for i, row in enumerate(v["correlation"])])*np.outer(s, s)
        if scaling:                                                # one more covariance, fully correlated between neighbours in threes
            add = np.array([.9*s[i] for i in range(n)])
            c += np.outer(add, add)*np.equal.outer(np.arange(n)//3, np.arange(n)//3)
            parts["inflation"] = add.tolist()
        s = np.sqrt(np.diag(c))
        v["sigma"], v["correlation"] = s.tolist(), (c/np.outer(s, s)).tolist()
    return d


NEW, BARE = other_uncertainty(True), other_uncertainty(False)
PT = [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
PZ = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]
EA, Q3, WW = [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]
I = np.unravel_index(np.arange(65856), (14, 16, 7, 7, 6))
VOLUME = np.prod([np.diff(e)[i] for e, i in zip((PT, PZ, EA, Q3, WW), I)], axis=0)
KEY = {"J-Eav-W": 6*I[2] + I[4], "J-Eav-q3": 7*I[2] + I[3], "P-Eav": I[2], "P-q3": I[3], "P-W": I[4]}
SIZE = {"J-Eav-W": 42, "J-Eav-q3": 49, "P-Eav": 7, "P-q3": 7, "P-W": 6}
TINY = 1e-12


def spectrum(x, S, keep=None):
    y = x*VOLUME if keep is None else np.where(keep, x*VOLUME, 0)
    out = np.zeros(SIZE[S])
    np.add.at(out, KEY[S], y)
    return out


def made_up(seed, truth):
    """A smooth starting simulation, a truth that differs from it, and an unfolded result that goes only part of the way."""
    rng = np.random.default_rng(seed)
    base = 1e-39*np.exp(-I[2]/3 - I[3]/4 - I[0]/9)*(1 + .1*I[4])/VOLUME
    q3bin = np.isin(KEY["J-Eav-q3"], VIEWS["J-Eav-q3"]["cells"])
    base = np.where(q3bin, base, 0)
    pull = {"mnvtune_v1": 0, "genie_cv": .1, "genie_mec": .2, "nuwro_cv": .6, "gibuu_cv": 1.}[truth]
    shape = 1 + pull*(.8*np.sin(1.7*I[2] + 1.1*I[4] + .7*I[3]) - .3*(I[1] > 11))
    noise = 1 + .01*rng.normal(size=65856)
    return base*(1 + .55*(shape - 1))*noise, base*shape*(1 + .004*rng.normal(size=65856))


class Made(unittest.TestCase):
    """One made-up set of 80 files, in a copy of the needed folders."""
    tmp, written = None, {}

    @classmethod
    def setUpClass(cls):
        if Made.tmp is None:
            Made.make()
        cls.build(cls.arrays, cls.meta)

    @staticmethod
    def make():
        cls = Made
        cls.tmp = Path(tempfile.mkdtemp(prefix="cover-"))
        atexit.register(shutil.rmtree, cls.tmp)
        cls.half, cls.records = cls.tmp/"half", cls.tmp/"records"
        cls.records.mkdir()
        tasks = (cg.REPO/rg.rn.PINNED["tasks-139.tsv"][0]).read_bytes()
        cls.want = rg.generator_files(tasks, rg.rn.load_modules()["s5c_pseudo"].split_key_for)
        cls.arrays, cls.meta = {}, {}
        for g, w in cls.want.items():
            for path, record in w.items():
                cls.arrays[path] = made_up(record["pseudo_seed"], g)
                cls.meta[path] = dict(record, development={"expectation": True, "mc_fraction": "half"}, hypothesis={"sha256": rg.GENERATORS[g][1]}, estimator_params={"n": 1},
                                      code_sha256={"candidate": "R", "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}, "a.py": "0"*64})

    @classmethod
    def build(cls, arrays, meta, wrong_mean=0.):
        cls.files = {}
        for path, (u, t) in arrays.items():
            p = cls.half/path
            key = (id(arrays[path]), json.dumps(meta[path]))
            if cls.written.get(path, [None])[0] != key or not p.exists() or sha(p.read_bytes()) != cls.written[path][1]:
                p.parent.mkdir(parents=True, exist_ok=True)
                np.savez(p, xsec_flat=u, xtrue_flat=t, meta=key[1])
                Made.written[path] = (key, sha(p.read_bytes()), arrays[path])   # keeps the arrays, so an id isn't used twice
            cls.files[path] = cls.written[path][1]
        cls.closure = cls.tmp/"closure"
        (cls.closure/"r").mkdir(parents=True, exist_ok=True)
        listed = "".join(f"{s}  {p}\n" for p, s in cls.files.items()).encode()
        (cls.closure/"half-80.sha256").write_bytes(listed)
        (cls.closure/"ADDED-LINES.md").write_text("GRADE-GENERATORS BOUND 2026-12-25 without " + "a"*64 + " with " + "b"*64 + " shifts " + "c"*64 + " files " + sha(listed) + "\n")
        U = rg.rn.load_modules()["s1_assemble"]
        U = U.functional_matrix(U.fine_map(cg.H2))
        truths = []
        for g, w in cls.want.items():
            with np.errstate(all="ignore"):
                m = np.mean([U @ np.nan_to_num(arrays[p][0])/(U @ np.nan_to_num(arrays[p][1])) - 1 for p in w], 0)
            truths.append({"name": g, "cells": [{"mean": float(x) + wrong_mean*(i == 3)} for i, x in enumerate(m)]})
        cls.graded = json.dumps({"truths": truths, "inputs_sha256": {"products": cls.files}}).encode()
        sums = ""
        for g, w in cls.want.items():
            b = json.dumps({"inputs_sha256": {Path(p).name: cls.files[p] for p in w}}).encode()
            (cls.records/f"shifts-{g}.json").write_bytes(b)
            sums += f"{sha(b)}  shifts-{g}.json\n"
        cls.sums = sums.encode()

    def run_read(self, out="out", checked=2361, new=None, new_sha=None, bare=None, bare_sha=None, rows=None):
        file, second, record = self.tmp/"new-projection.json", self.tmp/"bare-projection.json", self.tmp/"RECORD.md"
        file.write_bytes(new if isinstance(new, bytes) else json.dumps(new or NEW).encode())
        second.write_bytes(bare if isinstance(bare, bytes) else json.dumps(bare or BARE).encode())
        a, b = sha(file.read_bytes()), sha(second.read_bytes())
        record.write_text(f"text\nSPECTRA-FILE scaled {a}\nSPECTRA-FILE unscaled {b}\n" if rows is None else rows(a, b))
        data = {p: p.read_bytes() for p in cg.PINS} | {cg.GRADED: self.graded, cg.SHIFT_SUMS: self.sums}
        out, err, said = self.tmp/out, io.StringIO(), io.StringIO()
        shutil.rmtree(out, ignore_errors=True)
        with mock.patch.object(cg, "pinned", lambda: data), mock.patch.object(cg, "check_135", lambda root, data: checked), \
             mock.patch.object(cg, "CLOSURE", self.closure), mock.patch.object(cg, "RECORD", record), mock.patch.object(cg, "grading_program", lambda: rg), \
             mock.patch.object(rg, "ADDED_LINES", self.closure/"ADDED-LINES.md"), contextlib.redirect_stderr(err), contextlib.redirect_stdout(said), \
             mock.patch.object(sys, "argv", ["x", "read", "--closure-root", "/none", "--half-dir", str(self.half), "--shift-records", str(self.records),
                                             "--scaled", str(file), "--scaled-sha256", new_sha or a, "--unscaled", str(second), "--unscaled-sha256", bare_sha or b, "--out", str(out)]):
            code = cg.main()
        return code, err.getvalue(), said.getvalue(), out

    def refused(self, *words, **more):
        code, err, said, out = self.run_read("refused", **more)
        self.assertEqual((code, said, out.exists()), (2, "", False), err)
        for w in words:
            self.assertIn(w, err)

    def by_hand(self, g, keep=None, change=None):
        """The numbers of the amendment, computed another way."""
        out = {}
        arrays = change or self.arrays
        for S in SIZE:
            v = VIEWS[S]
            c, f, s = (np.array(v[k]) for k in ("cells", "f_B", "sigma"))
            mo = np.array(v["sigma_by_block"]["C_model"])/f
            s = s/f
            u = np.array([spectrum(arrays[p][0], S, keep)[c] for p in self.want[g]])
            t = np.array([spectrum(arrays[p][1], S, keep)[c] for p in self.want[g]])
            r = out[S] = {"u": u, "t": t, "sigma": s, "model": mo}
            for name, x in (("first", u/t - 1), ("second", 1 - t/u)):
                e = x.sum(0)/16
                r[name] = {"e": e, "se": np.sqrt(((x - e)**2).sum(0)/15/16), "q": abs(e)/s}
        return out


class Reading(Made):
    name = "result"                                                # the amendment's own projection.json

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        code, err, said, out = cls("run_read").run_read()
        if (code, err) != (0, ""):
            raise AssertionError(err)
        cls.said, cls.res, cls.text = said, json.loads((out/f"{cls.name}.json").read_bytes()), (out/f"{cls.name}.txt").read_text()

    def test_counts_and_errors(self):
        some = 0
        for g in self.want:
            hand = self.by_hand(g)
            for S, h in hand.items():
                r = self.res["truths"][g]["spectra"][S]
                self.assertEqual((r["bins"], r["bins_from_means"], r["left_out"]), (len(h["sigma"]), [], []))
                share = h["t"].mean(0)/h["t"].mean(0).sum()
                for name in ("first", "second"):
                    m, o = h[name], r[name]
                    np.testing.assert_allclose(o["error"], m["e"], atol=TINY)
                    np.testing.assert_allclose(o["standard_error"], m["se"], atol=TINY)
                    count = lambda e, s: [int(sum(abs(a) > k*b for a, b in zip(e, s))) for k in (1, 2)]
                    self.assertEqual(o["above"], count(m["e"], h["sigma"]))
                    self.assertEqual(o["lowered"], count(np.maximum(abs(m["e"]) - m["se"], 0), h["sigma"]))
                    self.assertEqual(o["model_only"], count(m["e"], h["model"]))
                    self.assertEqual(o["without_model"], count(m["e"], np.sqrt(h["sigma"]**2 - h["model"]**2)))
                    self.assertAlmostEqual(o["largest"], m["q"].max(), 10)
                    self.assertEqual(o["largest_bin"], VIEWS[S]["labels"][int(m["q"].argmax())])
                    self.assertAlmostEqual(o["share_above_2"], share[m["q"] > 2].sum(), 12)
                    listed = [(b["bin"], b["unfolded_over_true"], b["share"], b["sigma"]) for b in o["bins_above_2"]]
                    want = [(VIEWS[S]["labels"][i], h["u"].mean(0)[i]/h["t"].mean(0)[i], share[i], m["e"][i]/h["sigma"][i]) for i in range(len(share)) if m["q"][i] > 2]
                    self.assertEqual([x[0] for x in listed], [x[0] for x in want])
                    if want:
                        np.testing.assert_allclose([x[1:] for x in listed], [x[1:] for x in want], atol=1e-10)
                    some += len(want)
                    a, b = o["above"]
                    limits = {42: (18, 4), 34: (15, 4), 7: (4, 1), 6: (4, 1)}[r["bins"]]
                    self.assertEqual(o["beyond_second_limits"], a > limits[0] or b > limits[1])
                a, b = r["first"]["above"]
                n = r["bins"]
                self.assertEqual(r["first"]["reading"], "covered" if a == 0 else "as often as a normal error" if a <= int(.32*n) and b <= int(.05*n) else "not covered")
                if S == "J-Eav-q3":
                    keep = [i for i, c in enumerate(VIEWS[S]["cells"]) if c not in (14, 22, 31)]
                    self.assertEqual(r["second"]["without_thin"], [int((h["second"]["q"][keep] > k).sum()) for k in (1, 2)])
        self.assertGreater(some, 10)                               # the made-up files do reach the limits

    def test_start_region_shares(self):
        for g in self.want:
            r = self.res["truths"][g]
            mean = lambda i, S, k=g: np.mean([spectrum(self.arrays[p][i], S) for p in self.want[k]], 0)
            for S in SIZE:
                c = VIEWS[S]["cells"]
                t, n = mean(1, S)[c], mean(1, S, "mnvtune_v1")[c]
                np.testing.assert_allclose(r["spectra"][S]["distance_from_start"], [np.median(abs(t/n - 1)), abs(t/t.sum() - n/n.sum()).sum()/2], atol=TINY)
            u, t = mean(0, "J-Eav-W"), mean(1, "J-Eav-W")
            np.testing.assert_allclose(r["region"]["bins"], [u[i]/t[i] for i in (5, 11, 17)], atol=TINY)
            self.assertAlmostEqual(r["region"]["sum"], (u[5] + u[11] + u[17])/(t[5] + t[11] + t[17]), 12)
            self.assertAlmostEqual(r["region"]["share"], (t[5] + t[11] + t[17])/t.sum(), 12)
            E, Q, W = I[2], I[3], I[4]
            for name, S, inside in (("S1", "P-Eav", E <= 3), ("S2", "J-Eav-W", (E >= 5) & (W >= 3)), ("S3", "J-Eav-q3", (E <= 2) & (Q == 2)), ("S4", "J-Eav-q3", (E <= 2) & ((Q == 3) | (Q == 4)))):
                part = lambda i: np.mean([(self.arrays[p][i]*VOLUME)[inside].sum() for p in self.want[g]])/np.mean([(self.arrays[p][i]*VOLUME).sum() for p in self.want[g]])
                x = r["shares"][name]
                np.testing.assert_allclose([x["unfolded"], x["true"]], [part(0), part(1)], atol=TINY)
                v = VIEWS[S]
                f, s, c = np.array(v["f_B"]), np.array(v["sigma"]), np.array(v["correlation"])
                bins = np.array(sorted(set(KEY[S][inside])))
                m = np.isin(v["cells"], bins)
                frac = lambda y: y[m].sum()/y.sum()
                step = [(frac(f + 1e-4*s*(np.arange(len(f)) == i)) - frac(f - 1e-4*s*(np.arange(len(f)) == i)))/2e-4 for i in range(len(f))]
                self.assertAlmostEqual(x["uncertainty"]/np.sqrt(np.array(step) @ c @ np.array(step)), 1, 6)
                self.assertAlmostEqual(x["shift_over_uncertainty"], (part(0) - part(1))/x["uncertainty"], 9)

    def test_gibuu_below_10(self):
        hand = self.by_hand("gibuu_cv", keep=I[1] < 12)
        for S, h in hand.items():
            for name in ("first", "second"):
                np.testing.assert_allclose(self.res["gibuu_below_10"][S][name]["error"], h[name]["e"], atol=TINY)

    def test_note(self):
        note, truths = self.res["note"], self.res["truths"]
        named = [g for g, r in truths.items() if any(s[c]["above"][1] for s in r["spectra"].values() for c in ("first", "second")) or any(abs(x["shift_over_uncertainty"]) > 1 for x in r["shares"].values())]
        self.assertEqual(note["named"], named)
        self.assertNotIn("mnvtune_v1", named)
        self.assertGreater(len(named), 1)
        for c in ("first", "second"):
            self.assertAlmostEqual(note["single"][c][0], max(truths[g]["spectra"][S][c]["largest"] for g in named for S in ("P-Eav", "P-q3", "P-W")), 12)

    def test_says_no_number_and_names_sums(self):
        self.assertEqual(self.said.split()[0], "done:")
        for n in ("result.json", "result.txt", "result-scaled.json", "result-scaled.txt", "result-unscaled.json", "result-unscaled.txt"):
            self.assertIn(sha((self.tmp/"out"/n).read_bytes()) + "  " + n, self.said)
        self.assertEqual(len(self.said.splitlines()), 7)
        self.assertEqual(self.res["projection_sha256"], cg.PINS[cg.PROJECTION] if self.name == "result" else sha(json.dumps(self.new).encode()))
        self.assertIn(self.res["projection_sha256"], self.text)
        self.assertTrue(self.text.startswith("PRELIMINARY"))
        self.assertEqual(self.res["inputs_sha256"], self.files)


class ReadingNew(Reading):
    """The same tests for the count with the new uncertainty and the scaling."""
    name, new = "result-scaled", NEW

    @classmethod
    def setUpClass(cls):
        before = globals()["VIEWS"]
        cls.addClassCleanup(globals().__setitem__, "VIEWS", before)
        super().setUpClass()
        globals()["VIEWS"] = cls.new["views"]

    def test_only_the_uncertainty_differs(self):
        old = json.loads((self.tmp/"out/result.json").read_bytes())
        for g, a in old["truths"].items():
            b = self.res["truths"][g]
            self.assertEqual(a["region"], b["region"])
            for S in SIZE:
                self.assertEqual([a["spectra"][S][c]["error"] for c in ("first", "second")], [b["spectra"][S][c]["error"] for c in ("first", "second")])
                self.assertEqual(a["spectra"][S]["distance_from_start"], b["spectra"][S]["distance_from_start"])
        self.assertNotEqual(old["truths"], self.res["truths"])


class ReadingBare(ReadingNew):
    """The same tests for the count with the new uncertainty without the scaling."""
    name, new = "result-unscaled", BARE


class NewFile(Made):
    """New projection files that differ in more than the uncertainty are refused before any of the 80 files is opened."""

    def test_refusals(self):
        def edited(change, of=NEW):
            d = json.loads(json.dumps(of))
            change(d["views"])
            return d
        cases = [("cells of J-Eav-q3", lambda v: v["J-Eav-q3"]["cells"].__setitem__(3, 4)), ("labels of P-W", lambda v: v["P-W"]["labels"].__setitem__(0, "x")),
                 ("f_B of P-Eav", lambda v: v["P-Eav"]["f_B"].__setitem__(1, np.nextafter(v["P-Eav"]["f_B"][1], 1))), ("prior_tune_v1 of J-Eav-W", lambda v: v["J-Eav-W"]["prior_tune_v1"].__setitem__(1, 1.)),
                 ("has no P-q3", lambda v: v.pop("P-q3")), (": sigma of P-q3", lambda v: v["P-q3"]["sigma"].__setitem__(2, float("nan"))), (": sigma of P-q3", lambda v: v["P-q3"]["sigma"].__setitem__(2, 0.)),
                 ("the parts of sigma of P-W", lambda v: v["P-W"]["sigma_by_block"]["flux"].__setitem__(2, 1.)), ("the parts of sigma of P-W", lambda v: v["P-W"]["sigma_by_block"].update(other=v["P-W"]["sigma_by_block"].pop("C_model"))),
                 ("correlation of P-W", lambda v: v["P-W"]["correlation"][0].__setitem__(1, .9)), ("correlation of P-W", lambda v: v["P-W"]["correlation"][0].__setitem__(0, .9))]
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            for words, change in cases:
                with self.subTest(words):
                    self.refused(words, "--scaled", new=edited(change))
                    self.refused(words, "--unscaled", bare=edited(change, BARE))
            for name in ("scaled", "unscaled"):
                k = "new" if name == "scaled" else "bare"
                self.refused(f"sha256 of --{name}", **{k + "_sha": "0"*64})
                self.refused(f"--{name} is today's file", **{k: cg.PROJECTION.read_bytes()})

    def test_starting_shape_term_is_todays(self):
        def moved(d, by):                                          # the term changes and the total with it, so only this check can see it
            d = json.loads(json.dumps(d))
            v = d["views"]["P-q3"]
            v["sigma_by_block"]["C_model"][1] *= by
            v["sigma"] = np.sqrt((np.array(list(v["sigma_by_block"].values()))**2).sum(0)).tolist()
            return d
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            self.refused("--scaled: the starting-shape term of P-q3", new=moved(NEW, 1 + 1e-10), bare=moved(BARE, 1 + 1e-10))
            self.refused("--unscaled: the starting-shape term of P-q3", bare=moved(BARE, 1 + 1e-10))

    def test_record_names_both_sums(self):
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            for name, rows in (("scaled", lambda a, b: ""), ("scaled", lambda a, b: f"SPECTRA-FILE scaled {b}\nSPECTRA-FILE unscaled {a}\n"),
                               ("unscaled", lambda a, b: f"SPECTRA-FILE scaled {a}\n"), ("scaled", lambda a, b: f"SPECTRA-FILE scaled {a}\nSPECTRA-FILE unscaled {b}\nSPECTRA-FILE scaled {b}\n"),
                               ("scaled", lambda a, b: f"> SPECTRA-FILE scaled {a}\nSPECTRA-FILE unscaled {b}\n")):
                with self.subTest(name):
                    self.refused(f"RECORD.md doesn't have exactly one line SPECTRA-FILE {name} ", rows=rows)

    def test_the_two_differ_only_by_the_scaling(self):
        def edited(d, change):
            d = json.loads(json.dumps(d))
            v = d["views"]["P-W"]
            change(v)
            v["sigma"] = np.sqrt((np.array(list(v["sigma_by_block"].values()))**2).sum(0)).tolist()
            return d
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            self.refused("the two new files: inflation", new=BARE, bare=NEW)
            self.refused("the two new files: inflation", new=BARE)
            self.refused("the two new files: inflation of P-W", bare=edited(BARE, lambda v: v["sigma_by_block"]["inflation"].__setitem__(4, 1e-30)))
            self.refused("the two new files: flux of P-W", bare=edited(BARE, lambda v: v["sigma_by_block"]["flux"].__setitem__(4, v["sigma_by_block"]["flux"][4]*(1 + 1e-10))))

            def turned(v):                                         # the same sizes, but a correlation that no added covariance gives
                v["correlation"][0][5] = v["correlation"][5][0] = -.99
            self.refused("the two new files: the added covariance of P-W", new=edited(NEW, turned))


class Zeros(Made):
    """Bins with a zero, by the amendment's rule."""
    def test_zero_rules(self):
        cells = VIEWS["J-Eav-q3"]["cells"]
        labels = VIEWS["J-Eav-q3"]["labels"]
        paths = list(self.want["nuwro_cv"])
        new = {p: tuple(x.copy() for x in a) for p, a in self.arrays.items()}
        at = lambda i: KEY["J-Eav-q3"] == cells[i]
        new[paths[2]][0][at(4)] = 0                                # one file without unfolded events
        new[paths[3]][1][at(7)] = 0                                # one file without true events
        for p in paths:
            new[p][1][at(20)] = 0                                  # never any truth
            new[p][0][at(12)] = 0                                  # never any unfolded value
        self.build(new, self.meta)
        try:
            code, err, _, out = self.run_read("zeros")
            self.assertEqual((code, err), (0, ""))
            res = json.loads((out/"result.json").read_bytes())
        finally:
            type(self).build(self.arrays, self.meta)
        r = res["truths"]["nuwro_cv"]["spectra"]["J-Eav-q3"]
        self.assertEqual(r["bins_from_means"], [labels[i] for i in (4, 7, 12, 20)])
        self.assertEqual(r["left_out"], [labels[20]])
        with np.errstate(all="ignore"):
            h = self.by_hand("nuwro_cv", change=new)["J-Eav-q3"]
        um, tm = h["u"].mean(0), h["t"].mean(0)
        for name, want in (("first", um/np.where(tm > 0, tm, 1) - 1), ("second", 1 - tm/np.where(um > 0, um, 1))):
            for i in (4, 7):
                self.assertAlmostEqual(r[name]["error"][i], want[i], 12)
                self.assertIsNone(r[name]["standard_error"][i])
            self.assertAlmostEqual(r[name]["error"][0], h[name]["e"][0], 12)
            self.assertIsNone(r[name]["error"][20])
            self.assertIsNone(r[name]["error"][12])
            self.assertIn(labels[12], [b["bin"] for b in r[name]["bins_above_2"]])   # counted above 2 sigma in both
            self.assertNotIn(labels[20], [b["bin"] for b in r[name]["bins_above_2"]])
            e = np.array([want[i] if i in (4, 7) else h[name]["e"][i] for i in range(34)])
            q = np.array([np.inf if i == 12 else 0 if i == 20 else abs(e[i])/h["sigma"][i] for i in range(34)])
            self.assertEqual(r[name]["above"], [int((q > k).sum()) for k in (1, 2)])
            self.assertIsNone(r[name]["largest"])
        self.assertIn("nuwro_cv", res["note"]["named"])


class Refusals(Made):
    def tearDown(self):
        type(self).build(self.arrays, self.meta)

    def changed(self, which=37, arrays=None, meta=None, mean=0.):
        path = list(self.arrays)[which]
        a, m = dict(self.arrays), dict(self.meta)
        if arrays:
            a[path] = arrays(*[x.copy() for x in a[path]])
        if meta:
            m[path] = m[path] | meta
        type(self).build(a, m, mean)
        return path

    def test_arrays(self):
        def nan(u, t):
            u[5] = np.nan
            return u, t
        self.refused(self.changed(arrays=nan))
        self.refused(self.changed(arrays=lambda u, t: (u, np.where(np.arange(65856) == 9, np.inf, t))))

    def test_one_array_missing_or_short(self):
        path = self.half/list(self.arrays)[11]
        for keys in ({"xsec_flat": np.ones(65856)}, {"xsec_flat": np.ones(65856), "xtrue_flat": np.ones(65855)}):
            np.savez(path, meta=json.dumps(self.meta[list(self.arrays)[11]]), **keys)
            new = sha(path.read_bytes())
            name = list(self.arrays)[11]
            files = dict(self.files, **{name: new})
            listed = "".join(f"{s}  {p}\n" for p, s in files.items()).encode()
            (self.closure/"half-80.sha256").write_bytes(listed)
            text = (self.closure/"ADDED-LINES.md").read_text()
            (self.closure/"ADDED-LINES.md").write_text(text.replace(text.split()[-1], sha(listed)))
            type(self).graded = json.dumps(json.loads(self.graded) | {"inputs_sha256": {"products": files}}).encode()
            g = next(g for g, w in self.want.items() if name in w)
            b = json.dumps({"inputs_sha256": {Path(p).name: files[p] for p in self.want[g]}}).encode()
            (self.records/f"shifts-{g}.json").write_bytes(b)
            old = next(x for x in self.sums.decode().splitlines() if x.endswith(f"shifts-{g}.json"))
            type(self).sums = self.sums.decode().replace(old, f"{sha(b)}  shifts-{g}.json").encode()
            self.refused(name)

    def test_version(self):
        self.refused("input_npz_sha256", self.changed(meta={"input_npz_sha256": "0"*64}))
        self.refused("hypothesis", self.changed(meta={"hypothesis": {"sha256": "0"*64}}))
        self.refused("differs", self.changed(meta={"estimator_params": {"n": 2}}))

    def test_changed_file(self):
        path = self.half/list(self.arrays)[60]
        path.write_bytes(path.read_bytes() + b" ")
        self.refused("sha256 is not the listed one")

    def test_shift_record(self):
        path = self.records/"shifts-nuwro_cv.json"
        good = path.read_bytes()
        path.write_bytes(good + b" ")
        self.refused("shifts-nuwro_cv.json")
        d = json.loads(good)
        d["inputs_sha256"][next(iter(d["inputs_sha256"]))] = "0"*64
        b = json.dumps(d).encode()
        path.write_bytes(b)
        type(self).sums = self.sums.replace(sha(good).encode(), sha(b).encode())
        self.refused("lists another sha256")

    def test_permission(self):
        p = self.closure/"ADDED-LINES.md"
        text = p.read_text()
        p.write_text("nothing\n")
        self.refused("GRADE-GENERATORS")
        p.write_text(text.replace(text.split()[-1], "0"*64))
        self.refused("half-80.sha256")

    def test_graded(self):
        self.changed(mean=1e-7)
        self.refused("the sixteen cells differ")
        type(self).graded = json.dumps(json.loads(self.graded) | {"inputs_sha256": {"products": {}}}).encode()
        self.refused("graded files")

    def test_out_exists_and_pins(self):
        with mock.patch.object(sys, "argv", ["x", "check", "--closure-root", "/none", "--out", str(self.tmp)]), contextlib.redirect_stderr(io.StringIO()) as e:
            self.assertEqual(cg.main(), 2)
        self.assertIn("--out exists", e.getvalue())
        with mock.patch.dict(cg.PINS, {cg.H2: "0"*64}):
            with self.assertRaisesRegex(cg.Stop, "h2_definition"):
                cg.pinned()

    def test_check_comes_first(self):
        def stop(root, data):
            raise cg.Stop("135 MeV check: made up")
        with mock.patch.object(cg, "check_135", stop), mock.patch.object(cg, "grading_program", side_effect=AssertionError), contextlib.redirect_stderr(io.StringIO()) as e, \
             mock.patch.object(sys, "argv", ["x", "read", "--closure-root", "/none", "--half-dir", str(self.half), "--shift-records", str(self.records),
                                             "--scaled", "/none", "--scaled-sha256", "0", "--unscaled", "/none", "--unscaled-sha256", "0", "--out", str(self.tmp/"no")]):
            self.assertEqual(cg.main(), 2)
        self.assertEqual(e.getvalue(), "STOP: 135 MeV check: made up\n")

    def test_unexpected_error_tells_only_its_type(self):
        with mock.patch.object(cg, "check_135", side_effect=ValueError("0.123")), contextlib.redirect_stderr(io.StringIO()) as e, \
             mock.patch.object(sys, "argv", ["x", "check", "--closure-root", "/none", "--out", str(self.tmp/"no")]):
            self.assertEqual(cg.main(), 2)
        self.assertEqual(e.getvalue(), "STOP: unexpected ValueError\n")


@unittest.skipUnless(ROOT, "needs the 222 files")
class Check135(unittest.TestCase):
    """A committed 135 MeV number that is changed has to stop the program."""
    @classmethod
    def setUpClass(cls):
        cls.data = cg.pinned()
        cls.runs = cg.closure_135(ROOT, cls.data)

    def check(self, name=None, change=None):
        data = dict(self.data)
        if name:
            p = cg.HERE/name
            data[p] = change(data[p].decode()).encode()
            self.assertNotEqual(data[p], self.data[p])
        with mock.patch.object(cg, "closure_135", lambda root, data: self.runs):
            return cg.check_135(ROOT, data)

    def test_passes(self):
        self.assertEqual(self.check(), 2361)

    def test_changed_numbers(self):
        def put(*keys):
            def change(text):
                d = o = json.loads(text)
                for k in keys[:-1]:
                    o = o[k]
                x = o[keys[-1]]
                o[keys[-1]] = "covered" if isinstance(x, str) else x + (1 if isinstance(x, int) else 1e-6)
                return json.dumps(d)
            return change
        one = ("sets", "J-Eav-q3", "truths", "A7_nuwro")
        cases = [("cover-1.json.txt", ("sets", "EW", "truths", "W1", "e", 5)), ("cover-1.json.txt", ("sets", "EW", "truths", "W1", "n2"))]
        cases += [("spectra-1.json.txt", one + k) for k in (("e", 3), ("n1",), ("n2",), ("worst",), ("low", 0), ("nomodel", 1), ("model", 0), ("dist", 1), ("reading",))]
        cases += [("second-1.json.txt", k) for k in (("sets", "EW", "q3", "second", 1), ("sets", "P-W", "q3", "first", 2), ("sets", "J-Eav-q3", "A7_gibuu", "share2", 1),
                                                    ("region", "A7_gibuu", "bins", 1), ("region", "q3", "all"), ("region", "q3", "share"))]
        cases += [("sentences-2.json.txt", ("truths", "q3", "error", k)) for k in ("A6", "A7a", "A7b")] + [("sentences-2.json.txt", ("read", k, "size")) for k in ("A6", "A7a", "A7b")]
        for name, keys in cases:
            with self.subTest(name=name, keys=keys), self.assertRaisesRegex(cg.Stop, "135 MeV check"):
                self.check(name, put(*keys))
        for name, a, b in (("share-below08-1.txt", "-1.72 of", "-1.71 of"), ("after-thin-1.txt", "14  5 of 31", "14  4 of 31"),
                           ("after-result-1.txt", "J-Eav-q3 15 6 worst", "J-Eav-q3 15 5 worst"), ("after-result-1.txt", "worst 6.25", "worst 6.24")):
            with self.subTest(name=name, a=a), self.assertRaisesRegex(cg.Stop, "135 MeV check"):
                self.check(name, lambda t: t.replace(a, b, 1))
        with self.assertRaisesRegex(cg.Stop, "bins above 2 sigma"):
            def other(text):
                d = json.loads(text)
                d["sets"]["EW"]["A7_gibuu"]["worst"][0][0] = "eavail0/W0"
                return json.dumps(d)
            self.check("second-1.json.txt", other)


class Limits(unittest.TestCase):
    """The amendment's two tables, at and just above each limit."""
    def test_limits(self):
        for n, (a, b) in {42: (13, 2), 34: (10, 1), 7: (2, 0), 6: (1, 0)}.items():
            self.assertEqual([cg.reading(c, n) for c in ([0, 0], [a, b], [a + 1, b], [a, b + 1])], ["covered", "as often as a normal error", "not covered", "not covered"])
        for n, (a, b) in {42: (18, 4), 34: (15, 4), 7: (4, 1), 6: (4, 1)}.items():
            self.assertEqual([cg.within(c, cg.SECOND_LIMITS[n]) for c in ([a, b], [a + 1, b], [a, b + 1])], [True, False, False])


class Note(unittest.TestCase):
    """The rules for the note on hand-made summaries."""
    def truth(self, first=0, second=0, bin="eavail3/W1", shift=0., ratios=(.9, .8, 1.1), single=.5):
        s = lambda S, one: {c: {"above": [k + 3, k], "largest": x, "largest_bin": "b", "share_above_2": .01*k, "bins_above_2": [{"bin": bin}]*k} for c, k, x in one}
        return {"spectra": {S: s(S, (("first", first*(S == "J-Eav-W"), single), ("second", second*(S == "J-Eav-W"), 2*single))) for S in cg.SPECTRA},
                "region": {"bins": list(ratios)}, "shares": {"S1": {"shift_over_uncertainty": shift}}}

    def test_rules(self):
        n = cg.for_the_note({"a": self.truth(), "b": self.truth(second=2), "c": self.truth(first=1, bin="eavail1/W5", ratios=(.3, .7, 1.2), single=.9), "d": self.truth(shift=-1.2), "e": self.truth(shift=.99)})
        self.assertEqual(n["named"], ["b", "c", "d"])
        self.assertEqual(n["region"], [.3, 1.2])
        self.assertEqual(n["region_left_out"], ["b", "d"])
        self.assertEqual(n["two_dimensional"]["b"]["J-Eav-W"], {"above_2": [0, 2], "largest_share": .02})
        self.assertEqual(n["shares"], {"b": {}, "c": {}, "d": {"S1": -1.2}})
        self.assertEqual((n["single"]["first"][:2], n["single"]["second"][:2]), ([.9, "c"], [1.8, "c"]))
        self.assertEqual(cg.for_the_note({"a": self.truth()})["named"], [])


if __name__ == "__main__":
    unittest.main()
