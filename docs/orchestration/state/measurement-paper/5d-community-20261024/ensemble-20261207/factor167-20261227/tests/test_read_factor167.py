"""Tests of read_factor167.py and make_inputs.py on made-up numbers (local; needs numpy). python3 -B tests/test_read_factor167.py [-v]

A small stand-in for science's read_repeats.py has 18 bins on a grid of 18 cells: the sixteen cells, and two projections. Where the real program is at hand, the last test
runs the reader on its real table of 350 bins and grid, with made-up results."""
import hashlib
import importlib.util
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, PKG / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


RD, MI = load("read_factor167"), load("make_inputs")
REAL = MI.WINDOW / "read_repeats.py"
STAND_IN = '''
import hashlib, io, json
from pathlib import Path
import numpy as np
def product(pin, what, jitter=False):
    b = Path(pin["path"]).read_bytes()
    if hashlib.sha256(b).hexdigest() != pin["sha256"]: raise SystemExit("STOP " + what)
    with np.load(io.BytesIO(b)) as z:
        if jitter is not False and json.loads(str(z["meta"]))["jitter_seed"] != jitter: raise SystemExit("STOP seed of " + what)
        return z["xsec_flat"]
def table():
    return [(f"cells16 R{i:02d}", i, 0.1, True) for i in range(16)] + [("P-W a", 16, 0.1, True), ("M205 b", 17, 0.1, False)]
def project(x, tab):
    return np.array([x[t[1]] for t in tab])
'''
META = {"construction": "data", "bootstrap_seed": None, "iters": 5, "config": "R", "input_npz_sha256": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Reader(unittest.TestCase):
    N = 18

    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        (self.d / "rr.py").write_text(STAND_IN)
        self.program = self.d / "rr.py"
        rng = np.random.default_rng(5)
        self.v2 = np.full(self.N, 2.0)
        noise = rng.normal(0, 1, (20, self.N))                      # each bin: mean 0, spread 0.0002, so 0.1% of a standard deviation of 0.2
        self.noise = 2e-4 * (noise - noise.mean(0)) / noise.std(0, ddof=1)
        self.k = 0

    def world(self, a=0.0, b=0.0, data=0.1, same=True, control=0.0, where=0):
        """{name: result}. a, b, data: shifts in units of the standard deviation (0.2), in the bin ``where``; data in all bins."""
        e = np.zeros(self.N)
        e[where] = 0.2
        rep = {j: self.v2 + self.noise[j - 1] for j in range(1, 21)}
        lines = {"c117": self.v2 + control, "m167": self.v2 + a * e, **{f"m167_r{j}": rep[j] + b * e for j in (1, 2, 3, 4)},
                 "same_r1": rep[1] + (0 if same else 1e-9), "data167": self.v2 + 0.2 * data * 2}
        return rep, lines

    def save(self, x, **meta):
        self.k += 1
        p = self.d / f"{self.k}.npz"
        np.savez(p, xsec_flat=x, meta=json.dumps({**META, **meta}), n=self.k)       # n: no two files are the same bytes
        return {"path": str(p), "sha256": sha(p)}

    def inputs(self, rep, lines, change=None, errors=None):
        p = {"read_repeats": {"path": str(self.program), "sha256": sha(self.program)}, "central": self.save(self.v2, jitter_seed=None), "control": self.save(self.v2, jitter_seed=None),
             "repeats": {str(j): self.save(x, jitter_seed=j) for j, x in rep.items()}, "products": {}, "errors": errors or [{"name": "printed", "file": None}]}
        for n, x in lines.items():
            mc, da, w, j = RD.LINES[n]
            m = {"eavail_factor_mc": mc, "eavail_factor_data": da, "eavail_window": w, "jitter_seed": j, "eavail_moved_out": {"data": 3, "background": 2, "signal": 1}}
            p["products"][n] = self.save(x, **{**m, **((change or {}).get(n, {}))})
        return p

    def read(self, p):
        self.k += 1
        f, out = self.d / f"in{self.k}.json", self.d / f"out{self.k}.json"
        f.write_text(json.dumps(p))
        with mock.patch("sys.stdout", io.StringIO()) as s:
            RD.main(["--inputs", str(f), "--inputs-sha", sha(f), "--out", str(out)])
        return json.loads(out.read_text()), s.getvalue(), out

    def case(self, **k):
        return self.read(self.inputs(*self.world(**k)))

    def test_every_case_and_its_limits(self):
        r2 = 2 ** 0.5
        s = 0.001                                                    # the rounding spread in standard deviations
        for want, k in ((1, {"control": 1e-12}), (1, {"control": 1e-12, "a": 1, "same": False}), (2, {"data": 0.0499}), (2, {"data": 0.0499, "a": 1, "same": False}), (3, {"same": False}),
                        (3, {"same": False, "a": 1}), (4, {"a": 0.101}), (4, {"b": -0.101}), (4, {"a": -0.101, "where": 15}), (7, {}),
                        (6, {"a": 0.099}), (6, {"b": 0.099}), (6, {"a": 3.51 * s * r2}), (7, {"a": 3.49 * s * r2}), (6, {"b": -3.51 * s / r2}), (7, {"b": -3.49 * s / r2}),
                        (7, {"a": 1, "where": 16}), (7, {"b": 1, "where": 17})):
            with self.subTest(want=want, **k):
                res, text, _ = self.case(**k)
                self.assertEqual((res["case"], f"CASE {want}: {RD.SAYS[want]}" in text), (want, True), text)

    def test_large_but_within_rounding_is_case_5_and_each_shift_stands_alone(self):
        self.noise *= 100                                            # spread 0.1 standard deviations
        self.assertEqual(self.case(a=0.2)[0]["case"], 5)
        self.assertEqual(self.case(b=0.2)[0]["case"], 5)
        self.assertEqual(self.case(b=0.26)[0]["case"], 4)
        # A is large but within rounding, B is beyond rounding but small: neither alone meets case 4
        n = {"A": np.array([0.0201]), "B": np.array([0.019]), "s": np.array([0.007]), "g": np.array([1.0])}
        self.assertEqual(RD.classes(n, np.array([0.2])).tolist(), [5])

    def test_what_is_printed(self):
        _, text, _ = self.case(control=1e-12, a=1)
        text = text.replace(str(self.d), "")                        # the folder's random name may hold "sd"
        self.assertNotRegex(text, r"\||sd|%")                       # case 1: no size at all
        res, text, _ = self.case(data=0.01, a=1)
        self.assertNotRegex(text, r"\| cell|largest|%")             # case 2: only how little line 8 moves
        self.assertIn("at most 0.02 standard deviations", text)
        res, text, _ = self.case(a=0.05, b=-0.02, where=3)
        self.assertIn("| R03 | +0.500 | +0.0500 | -0.200 | -0.0200 | 0.010 | 6 |", text)
        self.assertIn("events moved above 100 GeV by 1.67: data 3, background 2, signal 1", text)
        self.assertIn("sixteen cells: 0 of class 4, 0 of class 5, 1 of class 6, 15 of class 7 | largest A +0.0500 sd (+0.500%) in cells16 R03, B -0.0200 sd", text)
        _, text, _ = self.case(a=1, where=17)
        self.assertIn("all 18 printed bins, which don't decide the case: 1 of class 4, 0 of class 5, 0 of class 6, 17 of class 7", text)

    def test_other_uncertainties_and_the_second_reading(self):
        t = self.d / "new.tsv"
        t.write_text("".join(f"{n}\t{0.05 if n.endswith('R00') else 0.1}\n" for n in [*(f"cells16 R{i:02d}" for i in range(16)), "P-W a", "M205 b"][::-1]))
        new = {"name": "new", "file": {"path": str(t), "sha256": sha(t)}}
        old = {"name": "printed", "file": None}
        w = self.world(a=0.06)                                       # 0.06 of today's standard deviation is 0.12 of the new one
        res, text, first = self.read(self.inputs(*w, errors=[new, old]))
        self.assertEqual((res["case"], res["cases"]), (4, {"new": 4, "printed": 6}))
        res, text, first = self.read(self.inputs(*w))
        self.assertEqual(res["case"], 6)
        for p in self.d.glob("*.npz"):
            p.unlink()                                               # the second reading opens no product
        p = {"read_repeats": {"path": str(self.program), "sha256": sha(self.program)}, "numbers": {"path": str(first), "sha256": sha(first)}, "errors": [new, old]}
        res, text, _ = self.read(p)
        self.assertEqual((res["case"], res["cases"], "no product opened" in text), (4, {"new": 4, "printed": 6}, True))
        t.write_text(t.read_text().replace("P-W a", "P-W c"))
        new["file"]["sha256"] = sha(t)
        with self.assertRaisesRegex(SystemExit, "350 bins"):
            self.read(p)

    def test_wrong_files_stop(self):
        w = self.world()
        for change, why in (({"m167": {"eavail_factor_mc": 1.17}}, "m167: another factor"), ({"same_r1": {"eavail_window": "scaled"}}, "same_r1: another factor"),
                            ({"m167_r3": {"jitter_seed": 2}}, "seed of m167_r3"), ({"data167": {"eavail_factor_mc": 1.67}}, "data167: another")):
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.read(self.inputs(*w, change=change))
        p = self.inputs(*w)
        for do, why in ((lambda q: q["products"].pop("same_r1"), "8 lines"), (lambda q: q["repeats"].pop("20"), "20 repeats"), (lambda q: q["repeats"].update({"7": q["repeats"]["8"]}), "named twice"),
                        (lambda q: q["products"]["m167"].update(sha256="0" * 64), "STOP m167"), (lambda q: q.update(more=1), "another form"), (lambda q: q.update(errors=[]), "no uncertainties"),
                        (lambda q: q.update(control=self.save(self.v2 + 1e-12, jitter_seed=None)), "the old control isn't"), (lambda q: q["read_repeats"].update(sha256="0" * 64), "read_repeats")):
            q = json.loads(json.dumps(p))
            do(q)
            with self.subTest(why), self.assertRaisesRegex(SystemExit, why):
                self.read(q)
        rep, lines = w
        with self.assertRaisesRegex(SystemExit, "two repeats"):
            self.read(self.inputs({**rep, 9: rep[8]}, lines))
        _, _, out = self.read(p)
        with self.assertRaisesRegex(SystemExit, "output exists"):
            RD.main(["--inputs", "x", "--inputs-sha", "x", "--out", str(out)])

    def test_make_inputs(self):
        w = self.d / "window"
        w.mkdir()
        old = self.inputs(*self.world())
        (w / "inputs-repeats.json").write_text(json.dumps({**{k: old[k] for k in ("repeats", "control", "central")}, "replicas": None}))
        u = self.d / "unpacked"
        for n, (_, _, _, j) in RD.LINES.items():
            (u / "out" / n).mkdir(parents=True)
            shutil.copy(old["products"][n]["path"], u / "out" / n / f"data_b-_j{j or '-'}.npz")
        rows = [f"{sha(p)}  {p.relative_to(u)}\n" for p in sorted((u / "out").rglob("*.npz"))]
        (u / "products.sha256").write_text("".join(rows))
        with mock.patch("sys.stdout", io.StringIO()):
            MI.main([str(u), sha(u / "products.sha256"), str(self.d / "I.json")], w, sha(w / "inputs-repeats.json"))
        p = json.loads((self.d / "I.json").read_text())
        self.assertEqual(p["read_repeats"]["path"], str(w / "read_repeats.py"))
        p["read_repeats"] = old["read_repeats"]
        self.assertEqual(self.read(p)[0]["case"], 7)
        for argv, why in (([str(u), "0" * 64, str(self.d / "J.json")], "another sha256"), ([str(u)], "make_inputs")):
            with self.assertRaisesRegex(SystemExit, why):
                MI.main(argv, w, sha(w / "inputs-repeats.json"))
        (u / "products.sha256").write_text("".join(rows[1:]))
        with self.assertRaisesRegex(SystemExit, "not 8 products"):
            MI.main([str(u), sha(u / "products.sha256"), str(self.d / "J.json")], w, sha(w / "inputs-repeats.json"))


@unittest.skipUnless(REAL.is_file() and sha(REAL) == MI.PROGRAM, "science's read_repeats.py is not on this machine")
class RealTable(Reader):
    """The real table of 350 bins, grid and record check, with made-up results."""

    def setUp(self):
        self.R = RD.science({"path": str(REAL), "sha256": MI.PROGRAM})
        RealTable.N = int(np.prod(self.R.SHAPE))
        super().setUp()
        self.program = REAL

    def test_a_shift_of_one_cell_of_the_grid(self):
        tab = self.R.table()
        i, = [i for i, t in enumerate(tab) if t[0] == "cells16 R04"]
        at = np.zeros(self.R.SHAPE)
        at[tab[i][1]] = 1
        rep, lines = self.world()
        lines["m167"] = self.v2 * (1 + at.ravel() * 0.5 * tab[i][2])          # half a standard deviation, everywhere in the cell R04
        lines["data167"] = self.v2 * 1.5
        res, text, _ = self.read(self.inputs(rep, lines))
        self.assertEqual((res["case"], len(res["bins"])), (4, 350))
        self.assertRegex(text, r"\| R04 \| \+[0-9.]+ \| \+0\.5000 \| [+-]0\.000 \| [+-]0\.0000 \| [0-9.]+ \| 4 \|")
        self.assertEqual(len(re.findall(r"(?m)^\| R\d\d .*\| 4 \|$", text)), 1)


for _n in [n for n in dir(Reader) if n.startswith("test_")]:
    setattr(RealTable, _n, None)

if __name__ == "__main__":
    unittest.main()
