#!/usr/bin/env python3
"""Tests of read_nominal_153.py on made-up files, with the fixture of test_read_nominal.py. No real product is needed or opened."""
import contextlib
import io
import json
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_nominal_153 as rq  # noqa: E402
import test_read_nominal as T  # noqa: E402

rn = rq.rn
NAMES = json.loads((rn.ROOT / rq.PINNED["assess_receipt.json"][0]).read_text())["functional_names"]


def rows_by_loops():
    """The 153 rows without s5c_coverage: for each fine bin the index of its cell of available energy and W and of its joint cell, and the widths."""
    fine = T.s5p_stage1_inspect.FINE
    edges = json.loads((rn.ROOT / rq.PINNED["contract.json"][0]).read_text())["measurement"]["partition_J"]["edges"]
    U = np.zeros((153, 65856))
    row = {n: i for i, n in enumerate(NAMES)}
    bins = [[(k, hi - lo, sum(0.5 * (lo + hi) >= x for x in edges[a][1:-1])) for k, (lo, hi) in enumerate(zip(fine[a], fine[a][1:]))] for a in ("pt", "pz", "eavail", "q3", "W")]
    n = 0
    for _, wa, a in bins[0]:
        for _, wb, b in bins[1]:
            for kc, wc, c in bins[2]:
                for _, wd, d in bins[3]:
                    for ke, we, e in bins[4]:
                        U[row[f"EW{6 * kc + ke}"], n] = wa * wb * wd
                        U[row["EW_all_ones"], n] = 1.0
                        U[row["total_integrated"], n] = wa * wb * wc * wd * we
                        joint = f"J{81 * a + 27 * b + 9 * c + 3 * d + e}"
                        if joint in row:
                            U[row[joint], n] = wa * wb * wc * wd * we
                        n += 1
    return U


class Nominal153(T.ReadNominal):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.U = rows_by_loops()

    def setUp(self):
        super().setUp()
        self.sixteen = 0

    def committed(self, run):
        """What read_nominal.py wrote for this run, in place of the committed result."""
        self.sixteen += 1
        out = self.dir / f"sixteen{self.sixteen}"
        self.result(run, out=out)
        return {k: (str(out / k), T.sha(out / k)) for k in ("result.json", "result.txt")}

    def read(self, run, committed=None, out=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.dict(rq.PINNED, committed or self.committed(run)), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = rq.main(["--run-dir", str(run), "--out", str(out or self.out)])
        return code, stdout.getvalue(), stderr.getvalue()

    def good(self, run):
        code, text, err = self.read(run)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(text, (self.out / "result.txt").read_text())
        return json.loads((self.out / "result.json").read_text()), text

    def stopped(self, words, *args, **kw):
        code, text, err = self.read(*args, **kw)
        self.assertEqual((code, text, self.out.exists()), (2, "", False), err)
        self.assertRegex(err, r"\AREFUSED: [^\n]+\n\Z")
        self.assertIn(words, err)
        self.assertNotRegex(err, r"\d\.\d{3}")

    def offset(self, name, factor):
        """A run whose unfolded values are off in all fine bins of one quantity."""
        inside = self.U[NAMES.index(name)] > 0
        return self.with_unfolded(lambda i, x: np.where(inside, x * factor, x))

    # ---- the quantities and the numbers

    def test_the_rows_by_another_route(self):
        U, names = rq.the_quantities(rq.load_coverage(), *(rq.read_pinned()[k] if k == "contract.json" else json.loads(rq.read_pinned()[k]) for k in ("contract.json", "assess_receipt.json")))
        self.assertEqual(names, NAMES)
        np.testing.assert_allclose(U, self.U, rtol=1e-12, atol=0)

    def test_none_without_an_offset(self):
        res, text = self.good(self.base)
        self.assertEqual((res["case"], res["director_first"], res["misses"]["number"]), ("none beyond 3.6", False, 0))
        self.assertIn("quantities that miss: 0\n", text)
        r = np.array([(self.U @ x) / (self.U @ t) - 1 for x, t in zip(self.unfolded, self.true)])
        for k, q in enumerate(res["quantities"]):
            mean = math.fsum(r[:, k]) / 40
            error = math.sqrt(math.fsum((v - mean) ** 2 for v in r[:, k]) / 39 / 40)
            self.assertEqual(q["name"], NAMES[k])
            self.assertAlmostEqual(q["mean"], mean, delta=1e-12)
            self.assertAlmostEqual(q["standard_error"], error, delta=1e-12)
            self.assertAlmostEqual(q["t"], mean / error, delta=1e-7)
            self.assertIn(f"{q['name']:16}  {100 * mean:9.4f}  {100 * error:15.4f}  {rn.t_text(q['t']):>7}\n", text)
        self.assertEqual(len(res["quantities"]), 153)

    def test_a_planted_offset_in_the_right_quantity(self):
        base = {q["name"]: q["mean"] for q in self.good(self.base)[0]["quantities"]}
        for name, others in (("EW29", NAMES[:42]), ("J145", NAMES[43:152])):
            self.out = self.dir / name
            res, text = self.good(self.offset(name, 1.02))
            got = {q["name"]: q["mean"] for q in res["quantities"]}
            self.assertAlmostEqual(got[name], 1.02 * (1 + base[name]) - 1, delta=1e-12)
            self.assertIn(name, res["misses"]["names"])
            self.assertEqual(res["misses"]["largest_mean"]["name"], name)
            for x in others:
                if x != name:
                    self.assertAlmostEqual(got[x], base[x], delta=1e-12)
                    self.assertNotIn(x, res["misses"]["names"])
            self.assertIn(f"largest miss in percent: {name}, {100 * got[name]:.4f} %", text)
        self.out = self.dir / "EW3"
        res, _ = self.good(self.offset("EW3", 0.98))
        self.assertEqual((res["case"], res["director_first"], res["misses"]["among_the_42"]), ("any of the 42 cells beyond 3.6", True, ["EW3"]))

    def test_an_offset_in_every_quantity(self):
        """Without files: each of the 42 cells and of the 109 joint cells in turn."""
        true = np.array(self.true)
        noise = np.array(self.unfolded) - true
        base = (self.U @ (true + noise).T).T
        denominator = (self.U @ true.T).T
        for k, name in enumerate(NAMES):
            up = base.copy()
            up[:, k] *= 1.02
            res = rq.build_result(NAMES, *rq.statistics(up, denominator, NAMES))
            self.assertEqual(res["misses"]["names"], [name])
            self.assertEqual(res["case"], rq.CASES[2 if k < 42 else 1])
            self.assertEqual(res["misses"]["among_the_42"], [name] if k < 42 else [])

    # ---- the rule

    def test_the_limit_and_the_named_ones(self):
        up = math.nextafter(3.6, 4)
        t = {0: 3.6, 5: -3.6, 50: up, 60: -9.0, 70: 3.0, 80: -3.3}
        mean = np.array([t.get(k, 0.1) for k in range(153)]) * np.where(np.arange(153) == 50, 4.0, 1.0)
        error = np.where(np.arange(153) == 50, 4.0, 1.0)
        res = rq.build_result(NAMES, mean, error)
        self.assertEqual(res["misses"]["names"], [NAMES[50], NAMES[60]])
        self.assertEqual((res["case"], res["director_first"]), (rq.CASES[1], False))
        self.assertEqual((res["misses"]["largest_mean"]["name"], res["misses"]["largest_t"]["name"]), (NAMES[50], NAMES[60]))
        self.assertEqual(res["between_3_and_limit"]["names"], [NAMES[0], NAMES[5], NAMES[80]])
        self.assertEqual((res["largest_mean_in_the_42"]["name"], res["largest_mean_in_all"]["name"], res["largest_t_in_all"]["name"]), (NAMES[0], NAMES[50], NAMES[60]))
        mean[41] = -3.61
        self.assertEqual(rq.build_result(NAMES, mean, error)["misses"]["among_the_42"], ["EW41"])
        mean[41], mean[42] = 0, 3.61                                          # EW_all_ones isn't one of the 42
        self.assertEqual(rq.build_result(NAMES, mean, error)["case"], rq.CASES[1])
        for bad in (math.nan, math.inf):
            mean[7] = bad
            self.assertRaises(rn.Refusal, rq.build_result, NAMES, mean, error)
        self.assertRaises(rn.Refusal, rq.build_result, NAMES[:16], np.zeros(16), np.ones(16))

    def test_the_135_values(self):
        receipt = json.loads((rn.ROOT / rq.PINNED["assess_receipt.json"][0]).read_text())
        self.assertEqual({k: f"{v:.2f}" for k, v in rq.check_135(receipt).items()},
                         {"largest_abs_t": "2.69", "largest_mean_percent_in_the_42": "0.09", "largest_mean_percent_in_all": "0.10"})
        p = receipt["points"]["nominal"]["per_functional"]
        for key, k, value in (("mean_rel", 41, 0.002), ("mean_rel", 100, 0.002), ("se_rel", 41, 1e-5), ("se_rel", 3, 0.0), ("mean_rel", 3, math.nan)):
            was, p[key][k] = p[key][k], value
            self.assertRaises(rn.Refusal, rq.check_135, receipt)
            p[key][k] = was
        rq.check_135(receipt)
        p["se_rel"][3] *= -1                                                  # no |t| changes
        self.assertRaises(rn.Refusal, rq.check_135, receipt)
        p["se_rel"] = [1.1 * abs(x) for x in p["se_rel"]]                     # every |t| is smaller, so none is beyond the limit
        with self.assertRaisesRegex(rn.Refusal, "the values"):
            rq.check_135(receipt)

    # ---- what stops it

    def test_missing_file_or_wrong_sha256(self):
        run = self.copy()
        committed = self.committed(run)
        p = run / T.name(816007)
        data = p.read_bytes()
        p.unlink()
        self.stopped(f"missing: {T.name(816007)}", run, committed)
        p.write_bytes(data[:-1] + b"x")
        self.stopped(f"sha256 is not the listed one: {T.name(816007)}", run, committed)
        p.write_bytes(data)
        self.assertEqual(self.read(run, committed)[0], 0)

    def test_the_sixteen_cells_must_agree(self):
        run = self.copy()
        committed = self.committed(run)
        doc, path = json.loads(Path(committed["result.json"][0]).read_text()), self.dir / "changed.json"
        for change in (lambda c: c["cells"][15].update(mean=c["cells"][15]["mean"] + 1e-9), lambda c: c["cells"][0].update(standard_error=c["cells"][0]["standard_error"] * 1.001),
                       lambda c: c["cells"][3].update(t=c["cells"][3]["t"] + 1e-3), lambda c: c.update(verdict="misses"), lambda c: c["cells"].pop()):
            c = json.loads(json.dumps(doc))
            change(c)
            path.write_text(json.dumps(c))
            self.stopped("the sixteen cells are not as in", run, committed | {"result.json": (str(path), T.sha(path))})

    def test_only_the_files_of_the_committed_result(self):
        run = self.copy()
        committed = self.committed(run)
        text, doc = Path(committed["result.txt"][0]).read_text(), json.loads(Path(committed["result.json"][0]).read_text())
        line = next(x for x in text.splitlines(True) if x.endswith(f"  {T.name(816003)}\n"))
        for new in (text.replace(line, ""), text.replace(line, "0" * 64 + line[64:]), text + line.replace("816003", "816040")):
            path = self.dir / "changed.txt"
            path.write_text(new)
            self.stopped("does not list the 40 files", run, committed | {"result.txt": (str(path), T.sha(path))})
        fewer = doc | {"inputs_sha256": doc["inputs_sha256"] | {"products": {k: v for k, v in doc["inputs_sha256"]["products"].items() if k != T.name(816003)}}}
        paths = {"result.txt": self.dir / "fewer.txt", "result.json": self.dir / "fewer.json"}      # both leave out the same file
        paths["result.txt"].write_text(text.replace(line, "")), paths["result.json"].write_text(json.dumps(fewer))
        self.stopped("does not list the 40 files", run, {k: (str(v), T.sha(v)) for k, v in paths.items()})
        path = self.dir / "repeated.json"
        path.write_text(json.dumps(doc | {"repeated_seeds": [{"seed": 816003, "list": "x"}]}))
        self.stopped("does not list the 40 files", run, committed | {"result.json": (str(path), T.sha(path))})

    def test_every_pinned_file_and_module(self):
        committed = self.committed(self.base)
        for name in rq.PINNED:
            path = self.dir / f"other-{name}"
            path.write_bytes((rn.ROOT / {**rq.PINNED, **committed}[name][0]).read_bytes() + b" ")
            self.stopped(f"not at its pinned sha256: {name}", self.base, committed | {name: (str(path), {**rq.PINNED, **committed}[name][1])})
        for path in rq.MODULES:
            with mock.patch.dict(rq.MODULES, {path: "0" * 64}):
                self.stopped(f"not at its pinned sha256: {path}", self.base, committed)
        with mock.patch.dict(sys.modules, {"uq_math": mock.Mock(__file__="/elsewhere/uq_math.py")}):
            self.stopped("loaded from another folder: uq_math.py", self.base, committed)

    def test_other_quantities(self):
        coverage, data = rq.load_coverage(), rq.read_pinned()
        receipt = json.loads(data["assess_receipt.json"])
        receipt["functional_names"][3:5] = ["EW4", "EW3"]
        self.assertRaises(rn.Refusal, rq.the_quantities, coverage, data["contract.json"], receipt)

    def test_no_spread(self):
        x = np.random.default_rng(3).normal(1, 0.01, (40, 3))
        x[:, 1] = 1.25
        with self.assertRaisesRegex(rn.Refusal, "zero spread over the 40 files: b"):
            rq.statistics(x, np.ones((40, 3)), ["a", "b", "c"])
        x[5, 1] = np.inf
        with self.assertRaisesRegex(rn.Refusal, "too large to compute with: b"):
            rq.statistics(x, np.ones((40, 3)), ["a", "b", "c"])

    def test_the_folder_exists_and_an_unexpected_error(self):
        committed = self.committed(self.base)
        self.out.mkdir()
        with mock.patch.object(rn, "cell_values", side_effect=AssertionError("a file was opened")):
            code, text, err = self.read(self.base, committed)
        self.assertEqual((code, text), (2, ""))
        self.assertIn("exists: --out", err)
        self.assertEqual(list(self.out.iterdir()), [])
        self.out.rmdir()
        with mock.patch.object(rq, "statistics", side_effect=ValueError("0.123456")):
            self.stopped("unexpected ValueError: read_nominal_153.py", self.base, committed)

    def test_what_is_recorded(self):
        res, text = self.good(self.base)
        self.assertEqual({k: res["inputs_sha256"][k] for k in ("ADDITION-NOMINAL-153.md", "DECLARATION.md")},
                         {"ADDITION-NOMINAL-153.md": rq.PINNED["ADDITION-NOMINAL-153.md"][1], "DECLARATION.md": rn.PINNED["DECLARATION.md"][1]})
        self.assertEqual({p: h for p, h in res["inputs_sha256"].items() if p.startswith("out/")}, {T.name(s): T.sha(self.base / T.name(s)) for s in T.SEEDS})
        for path in (*rq.MODULES, "nd-unfolding/closure139/read_nominal_153.py"):
            self.assertEqual(res["code_sha256"][path], T.sha(rn.ROOT / path))
        self.assertIn("PRELIMINARY", text)


for _n in [n for n in dir(T.ReadNominal) if n.startswith("test_")]:
    if _n in vars(T.ReadNominal) and _n not in vars(Nominal153):
        setattr(Nominal153, _n, None)
del _n


if __name__ == "__main__":
    unittest.main()
