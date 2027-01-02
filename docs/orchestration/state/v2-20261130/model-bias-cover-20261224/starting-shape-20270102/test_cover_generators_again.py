"""Tests of cover_generators_again.py on made-up files, with the made-up 80 files of test_cover_generators.py. None of the real 80 files is opened.
usage: python3 -I -B test_cover_generators_again.py"""
import contextlib, io, json, shutil, sys, unittest
from pathlib import Path
from unittest import mock
import numpy as np
import importlib.util

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


ag = load("cover_generators_again", HERE/"cover_generators_again.py")
tc = load("test_cover_generators", ag.COVER/"test_cover_generators.py")
low = load("low_recoil_share", ag.OLD/"low-recoil-20261230/low_recoil_share.py")
cg, rg, sha = tc.cg, tc.rg, tc.sha


def shifted(d, size=.3, other=False, seed=3, extra=None):
    """A made-up file with one generator's shift changed: a taken out, b put in. other: a second shift changes as well."""
    d = json.loads(json.dumps(d))
    rng = np.random.default_rng(seed)
    for S in cg.SPECTRA:
        v = d["views"][S]
        term, s = (np.array(x, float) for x in (v["sigma_by_block"]["C_model"], v["sigma"]))
        c = np.array(v["correlation"])*np.outer(s, s)
        change = np.zeros_like(c)
        for _ in range(2 if other else 1):
            a = size*term*rng.choice([-1, 1], len(s))
            b = a + .5*size*term*rng.normal(size=len(s))
            change += np.outer(b, b) - np.outer(a, a)
        if extra == S:
            change = np.diag(np.diag(change))                      # the errors change as they should, the correlations don't
        v["sigma_by_block"]["C_model"] = np.sqrt(term**2 + np.diag(change)).tolist()
        c += change
        s = np.sqrt((np.array(list(v["sigma_by_block"].values()))**2).sum(0))
        r = c/np.outer(s, s)
        np.fill_diagonal(r, 1)
        v["sigma"], v["correlation"] = s.tolist(), r.tolist()
    return d


OLD = {"scaled": tc.NEW, "unscaled": tc.BARE}
NEW = {n: shifted(d) for n, d in OLD.items()}


class Base(tc.Made):
    first = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if Base.first is None:                                     # the "committed" results: the unchanged program with the made-up old covariances
            code, err, _, out = cls("run_read").run_read("before")
            assert (code, err) == (0, ""), err
            Base.first = {n: (out/f"result-{n}.json").read_bytes() for n in OLD}

    def again(self, new=None, rows=None, sums=None, committed=None, text=None, old=None, marked=None):
        new, old = new or NEW, old or OLD
        data = {ag.UNTIL_NOW[n]: json.dumps(d).encode() for n, d in old.items()} | {ag.COMMITTED[n]: (committed or self.first)[n] for n in OLD}
        good = low.text(low.calculate(json.loads(self.first["scaled"]), OLD["scaled"])) + "\n"
        data[ag.OLD/"low-recoil-20261230/output.txt"] = (good if text is None else text).encode()
        data[ag.COVER/"marks.json"] = json.dumps(marked or ag.marks(cg, "a rule", json.loads(self.first["scaled"])["truths"], OLD["scaled"]["views"])).encode()
        pins = ag.PINS | {p: sha(b) for p, b in data.items()}
        paths = {n: self.tmp/f"again-{n}.json" for n in new}
        for n, d in new.items():
            paths[n].write_bytes(d if isinstance(d, bytes) else json.dumps(d).encode())
        s = {n: sha(p.read_bytes()) for n, p in paths.items()} | (sums or {})
        record = self.tmp/"RECORD-again.md"
        record.write_text("x\nSPECTRA-FILE scaled 0\n" + (f"REPEAT-FILE scaled {s['scaled']}\nREPEAT-FILE unscaled {s['unscaled']}\n" if rows is None else rows(s)))
        full = {p: p.read_bytes() for p in cg.PINS} | {cg.GRADED: self.graded, cg.SHIFT_SUMS: self.sums}
        out, err, said = self.tmp/"again", io.StringIO(), io.StringIO()
        shutil.rmtree(out, ignore_errors=True)
        argv = ["x", "read", "--closure-root", "/none", "--half-dir", str(self.half), "--shift-records", str(self.records), "--out", str(out)]
        for n in new:
            argv += [f"--{n}", str(paths[n]), f"--{n}-sha256", s[n]]
        with mock.patch.object(ag, "pinned", lambda: data), mock.patch.object(ag, "PINS", pins), mock.patch.object(ag, "module", lambda name, path: cg if name == "cover_generators" else low), \
             mock.patch.object(cg, "pinned", lambda: full), mock.patch.object(cg, "check_135", lambda root, data: 2361), mock.patch.object(cg, "CLOSURE", self.closure), \
             mock.patch.object(cg, "RECORD", record), mock.patch.object(cg, "grading_program", lambda: rg), mock.patch.object(rg, "ADDED_LINES", self.closure/"ADDED-LINES.md"), \
             mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(err), contextlib.redirect_stdout(said):
            code = ag.main()
        return code, err.getvalue(), said.getvalue(), out

    def refused(self, words, **more):
        code, err, said, out = self.again(**more)
        self.assertEqual((code, said, out.exists()), (2, "", False), err)
        self.assertIn(words, err)
        self.assertEqual(len(err.splitlines()), 1)


class Again(Base):
    def test_numbers(self):
        """The new counts are those of the unchanged arithmetic with the new errors, worked out another way."""
        code, err, said, out = self.again()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["low-recoil.txt", "marks-scaled.json", "marks-unscaled.json", "result-scaled.json", "result-scaled.txt", "result-unscaled.json", "result-unscaled.txt"])
        for p in out.iterdir():
            self.assertIn(f"{sha(p.read_bytes())}  {p.name}", said)
        self.assertEqual(len(said.splitlines()), 9)
        changed = 0
        for n, d in NEW.items():
            res, before = json.loads((out/f"result-{n}.json").read_bytes()), json.loads(self.first[n])
            for g in self.want:
                with mock.patch.dict(tc.__dict__, VIEWS=d["views"]):
                    hand = self.by_hand(g)
                for S, h in hand.items():
                    for c in ("first", "second"):
                        r, b = (x["truths"][g]["spectra"][S][c] for x in (res, before))
                        self.assertEqual(r["above"], [int((h[c]["q"] > k).sum()) for k in (1, 2)])
                        self.assertAlmostEqual(r["largest"], h[c]["q"].max(), 9)
                        self.assertEqual(r["error"], b["error"])   # only the uncertainty changes
                        changed += r["largest"] != b["largest"]
                for name, x in res["truths"][g]["shares"].items():
                    self.assertEqual((x["unfolded"], x["true"]), tuple(before["truths"][g]["shares"][name][k] for k in ("unfolded", "true")))
        self.assertGreater(changed, 50)
        self.assertEqual((out/"low-recoil.txt").read_text(), low.text(low.calculate(json.loads((out/"result-scaled.json").read_bytes()), NEW["scaled"])) + "\n")

    def test_marks(self):
        """By hand: both truths above twice the uncertainty, relative to the unfolded value."""
        code, err, _, out = self.again()
        self.assertEqual((code, err), (0, ""))
        found = 0
        for n, d in NEW.items():
            m = json.loads((out/f"marks-{n}.json").read_bytes())
            with mock.patch.dict(tc.__dict__, VIEWS=d["views"]):
                q = [self.by_hand(g) for g in ("nuwro_cv", "gibuu_cv")]
            for S, w in (("J-Eav-W", 6), ("J-Eav-q3", 7)):
                want = [c for i, c in enumerate(d["views"][S]["cells"]) if min(h[S]["second"]["q"][i] for h in q) > 2]
                self.assertEqual(m[S], want)
                self.assertEqual(len(m["edges"][S]), len(want))
                found += len(want)
        self.assertGreater(found, 0)

    @staticmethod
    def truths(nuwro, gibuu):
        """Counts in which the bins at these places are above twice the uncertainty, the same places for both spectra; the other counts have all bins."""
        def spectra(i):
            return {S: {"first": {"bins_above_2": [{"bin": b} for b in OLD["scaled"]["views"][S]["labels"]]}, "second": {"bins_above_2": [{"bin": OLD["scaled"]["views"][S]["labels"][j]} for j in i]}} for S in cg.SPECTRA}
        return {"nuwro_cv": {"spectra": spectra(nuwro)}, "gibuu_cv": {"spectra": spectra(gibuu)}, "mnvtune_v1": {"spectra": spectra([])}}

    def test_both_truths_mark_a_bin(self):
        v = OLD["scaled"]["views"]
        m = ag.marks(cg, "a rule", self.truths([5, 1, 3], [0, 3, 5]), v)
        for S in ("J-Eav-W", "J-Eav-q3"):
            self.assertEqual(m[S], [v[S]["cells"][3], v[S]["cells"][5]])
        self.assertEqual(list(m), ["rule", "edges", "J-Eav-W", "J-Eav-q3"])

    def test_todays_marks_come_from_todays_counts(self):
        """The real committed files: the same rule gives marks.json as it is, in both counts."""
        real = json.loads((ag.COVER/"marks.json").read_bytes())
        for n in OLD:
            self.assertEqual(ag.marks(cg, real["rule"], json.loads(ag.COMMITTED[n].read_bytes())["truths"], json.loads(ag.UNTIL_NOW[n].read_bytes())["views"]), real)

    def test_old_result_has_to_come_back(self):
        def edit(change):
            x = json.loads(self.first["unscaled"])
            change(x["truths"]["nuwro_cv"]["spectra"]["J-Eav-W"]["second"])
            return self.first | {"unscaled": json.dumps(x).encode()}
        self.refused("doesn't give the committed result: truths/nuwro_cv/spectra/J-Eav-W/second/above/1", committed=edit(lambda o: o["above"].__setitem__(1, o["above"][1] + 1)))
        self.refused("doesn't give the committed result: truths/nuwro_cv/spectra/J-Eav-W/second/largest", committed=edit(lambda o: o.update(largest=o["largest"]*(1 + 1e-8))))
        self.refused("don't give today's outlined bins", marked=ag.marks(cg, "a rule", self.truths([2], [2]), OLD["scaled"]["views"]))
        self.refused("the old low-recoil share isn't the committed one", text="another")

    def test_new_files(self):
        def edited(change, of="scaled", d=None):
            x = json.loads(json.dumps(d or NEW[of]))
            change(x["views"])
            return NEW | {of: x}
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            for of in OLD:
                with self.subTest(of):
                    self.refused(f"--{of}: the starting-shape term of J-Eav-W is still the old one", new=NEW | {of: OLD[of]})
                    self.refused(f"--{of}: more than one shift changed in J-Eav-W", new=NEW | {of: shifted(OLD[of], other=True)})
                    for S in ("J-Eav-W", "P-W"):
                        self.refused(f"--{of}: more than one shift changed in {S}", new=NEW | {of: shifted(OLD[of], extra=S)})
                    self.refused(f"--{of}: f_B of P-Eav", new=edited(lambda v: v["P-Eav"]["f_B"].__setitem__(1, np.nextafter(v["P-Eav"]["f_B"][1], 1)), of))
                    self.refused(f"--{of}: cells of J-Eav-q3", new=edited(lambda v: v["J-Eav-q3"]["cells"].__setitem__(3, 4), of))
                    self.refused(f"--{of}: labels of P-W", new=edited(lambda v: v["P-W"]["labels"].__setitem__(0, "x"), of))
                    self.refused(f"--{of}: prior_tune_v1 of J-Eav-W", new=edited(lambda v: v["J-Eav-W"]["prior_tune_v1"].__setitem__(1, 1.), of))
                    self.refused(f"--{of} has no P-q3", new=edited(lambda v: v.pop("P-q3"), of))
                    self.refused(f"--{of}: sigma of P-q3", new=edited(lambda v: v["P-q3"]["sigma"].__setitem__(2, float("nan")), of))
                    self.refused(f"--{of}: correlation of P-W", new=edited(lambda v: v["P-W"]["correlation"][0].__setitem__(1, .9), of))
                    self.refused(f"--{of}: the parts of sigma of P-W", new=edited(lambda v: v["P-W"]["sigma_by_block"]["flux"].__setitem__(2, 1.), of))

                    def other_part(v):
                        v["P-W"]["sigma_by_block"]["flux"][4] *= 1 + 1e-10
                    self.refused(f"--{of}: flux of P-W", new=edited(other_part, of))

                    def other_diagonal(v):                         # the term in the list isn't the one in the covariance
                        p = v["P-q3"]["sigma_by_block"]
                        p["C_model"][0] *= 1.001
                        v["P-q3"]["sigma"] = np.sqrt((np.array(list(p.values()))**2).sum(0)).tolist()
                    self.refused(f"--{of}: more than one shift changed in P-q3", new=edited(other_diagonal, of))
                    self.refused(f"sha256 of --{of}", sums={of: "0"*64})
            self.refused("the two new files: C_model of J-Eav-W", new=NEW | {"scaled": shifted(OLD["scaled"], seed=4)})

    def test_lines_of_the_record(self):
        with mock.patch.object(cg, "read_80", side_effect=AssertionError):
            for name, rows in (("scaled", lambda s: ""), ("scaled", lambda s: f"REPEAT-FILE scaled {s['unscaled']}\nREPEAT-FILE unscaled {s['scaled']}\n"), ("unscaled", lambda s: f"REPEAT-FILE scaled {s['scaled']}\n"),
                               ("scaled", lambda s: f"> REPEAT-FILE scaled {s['scaled']}\nREPEAT-FILE unscaled {s['unscaled']}\n"), ("scaled", lambda s: f"SPECTRA-FILE scaled {s['scaled']}\nREPEAT-FILE unscaled {s['unscaled']}\n"),
                               ("unscaled", lambda s: f"REPEAT-FILE scaled {s['scaled']}\n" + 2*f"REPEAT-FILE unscaled {s['unscaled']}\n")):
                with self.subTest(name):
                    self.refused(f"RECORD.md doesn't have exactly one line REPEAT-FILE {name} ", rows=rows)

    def test_no_number_in_a_refusal(self):
        with mock.patch.object(cg, "read_80", side_effect=ValueError("3.14159")):
            code, err, said, out = self.again()
        self.assertEqual((code, err, said, out.exists()), (2, "STOP: unexpected ValueError\n", "", False))


class Pins(unittest.TestCase):
    def test_pinned_files_are_there(self):
        self.assertEqual(ag.pinned().keys(), ag.PINS.keys())

    def test_real_old_files_pass_the_form_checks(self):
        """The real files in use until now, with a made-up shift: the checks let the real form through. No closure file is opened."""
        record = Path(tc.Made.tmp or "/tmp")/"RECORD-real.md"
        for n, p in ag.UNTIL_NOW.items():
            old = json.loads(p.read_bytes())
            new = json.dumps(shifted(old, size=.1)).encode()
            f = record.with_name(f"real-{n}.json")
            f.write_bytes(new)
            record.write_text(f"REPEAT-FILE {n} {sha(new)}\n")
            with mock.patch.object(cg, "RECORD", record):
                self.assertEqual(ag.new_views(cg, n, f, sha(new), old["views"]).keys(), old["views"].keys())
            f.unlink()
        record.unlink()


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
