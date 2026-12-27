#!/usr/bin/env python3
"""Tests of read_second_part.py on made-up files, with the fixtures of test_read_nominal.py and test_read_nominal_153.py. No real product is needed or opened."""
import contextlib
import io
import json
import math
import os
import shutil
import signal
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_second_part as rs  # noqa: E402
import test_read_nominal as T  # noqa: E402
import test_read_nominal_153 as T153  # noqa: E402

rn, rq = rs.rn, rs.rq
NAMES = T153.NAMES


def boot(b):
    return f"out/boot/boot_b{b}.npz"


def made_meta(b):
    m = T.made_meta(819000)
    return dict(m, bootstrap_seed=b, experiment={"n_half_a": 5, "pseudo_signal_events": 7.0})


def row(name, ratio, t):
    return {"name": name, "ratio": ratio, "t": t}


class Rule(unittest.TestCase):
    """The rule, sentence N and the outcomes, on numbers."""

    def sets(self, some153=(), some16=()):
        rows = [[dict(row(n, 0.1, 0.5), mean_pull=0.1, sigma=1.0) for n in names] for names in (NAMES, rn.CELLS)]
        for part, some in zip(rows, (some153, some16)):
            for k, ratio, t in some:
                part[k].update(ratio=ratio, t=t)
        return rs.build_result(*rows)

    def test_both_conditions_strictly(self):
        up, over = math.nextafter(0.5, 1), math.nextafter(3.0, 4)
        for ratio, t, miss in ((0.5, 9, 0), (up, 9, 1), (up, -9, 1), (9, 3.0, 0), (9, -3.0, 0), (9, over, 1), (9, -over, 1), (up, over, 1), (0.5, 3.0, 0), (9, 0.1, 0), (0.1, 9, 0)):
            with self.subTest(ratio=ratio, t=t):
                got = rs.judge([row("a", 0.1, 0.1), row("b", ratio, t)])
                self.assertEqual((got["verdict"], [m["name"] for m in got["misses"]]), (("misses", ["b"]) if miss else ("meets", [])))

    def test_the_outcomes_and_the_right_names(self):
        miss = (0.7, -3.2)
        for a, b, want in (((), (), "A"), ([(41, *miss), (150, *miss)], (), "B"), ((), [(7, *miss)], "C"), ([(0, *miss)], [(15, *miss)], "D")):
            res = self.sets(a, b)
            self.assertEqual(res["outcome"], want)
            self.assertEqual([m["name"] for m in res["sets"]["153"]["misses"]], [NAMES[k] for k, *_ in a])
            self.assertEqual([m["name"] for m in res["sets"]["sixteen"]["misses"]], [rn.CELLS[k] for k, *_ in b])

    def test_sentence_n_for_each_set_by_itself(self):
        below, above = math.nextafter(0.43, 0), math.nextafter(0.57, 1)
        cases = [([], False), ([(3, 0.43, 3.1)], True), ([(3, below, 3.1)], False), ([(3, 0.43, 3.0)], False), ([(3, 0.5, 3.1)], True), ([(3, 0.51, 3.1)], True), ([(3, 0.57, 3.1)], True),
                 ([(3, above, 3.1)], False), ([(3, 0.51, 3.1), (4, 0.7, 3.4)], False), ([(3, 0.51, 3.1), (4, 0.7, 2.9)], True), ([(3, 0.7, 3.1), (4, 0.49, 3.4)], False)]
        for a, na in cases:
            for b, nb in cases:
                res = self.sets(a, b)
                self.assertEqual((res["sets"]["153"]["sentence_N"], res["sets"]["sixteen"]["sentence_N"]), (na, nb), (a, b))
        text = rs.as_text(dict(self.sets([(3, 0.7, 3.1)], [(4, 0.49, 3.3)]), check_135={"verdict": "meets"}, inputs_sha256={}, code_sha256={}))      # LR's example
        self.assertIn(f"outcome: B\n\nthe 153 quantities: misses\n  misses: {NAMES[3]}, ratio 0.7000, t = 3.1000\n  largest ratio with |t| > 3: {NAMES[3]}, ratio 0.7000, t = 3.1000 (1 have |t| > 3)\n"
                      "  sentence N: no\nthe sixteen cells: meets\n  largest ratio with |t| > 3: R04, ratio 0.4900, t = 3.3000 (1 have |t| > 3)\n  sentence N: yes\n", text)

    def test_no_quantity_beyond_three(self):
        res = self.sets([(3, 0.9, 3.0)])
        self.assertEqual((res["outcome"], res["sets"]["153"]["largest_ratio_with_t_above_3"], res["sets"]["153"]["number_with_t_above_3"]), ("A", None, 0))
        self.assertEqual(rs.as_text(dict(res, check_135={"verdict": "meets"}, inputs_sha256={}, code_sha256={})).count("  no quantity with |t| > 3\n"), 2)

    def test_the_largest_ratios_for_the_text(self):
        res = self.sets([(41, 0.301, 1.0), (42, 0.95, 0.2), (100, 0.4, 3.3)], [(2, 0.12, 0.0)])
        self.assertEqual({k: (v["name"], v["rounded_up"]) for k, v in res["for_the_text"].items()}, {"153": ("EW_all_ones", "0.95"), "sixteen": ("R02", "0.12"), "42": ("EW41", "0.31")})
        self.assertEqual(res["outcome"], "A")
        self.assertEqual([rs.up2(x) for x in (0.5, 0.25, 0.4300001, 0.4299, 1.0, 0.0)], ["0.50", "0.25", "0.44", "0.43", "1.00", "0.00"])

    def test_not_finite_or_not_all_rows(self):
        for bad in (math.nan, math.inf):
            for k in ("ratio", "t"):
                self.assertRaises(rn.Refusal, rs.judge, [row("a", 0.1, 0.1), dict(row("b", 0.1, 0.1), **{k: bad})])
        self.assertRaises(rn.Refusal, rs.build_result, [row("a", 0.1, 0.1)] * 152, [row("a", 0.1, 0.1)] * 16)
        self.assertRaises(rn.Refusal, rs.build_result, [row("a", 0.1, 0.1)] * 153, [row("a", 0.1, 0.1)] * 15)

    def test_the_135_receipt(self):
        receipt = json.loads((rn.ROOT / rq.PINNED["assess_receipt.json"][0]).read_text())
        self.assertEqual(rs.check_135(receipt)["verdict"], "meets")
        p = receipt["points"]["nominal"]["per_functional"]
        self.assertAlmostEqual(rs.check_135(receipt)["largest_ratio_whatever_t"], max(abs(x) for x in p["mean_pull"]))
        # section 3 of the declaration: the ratio is nearly |t| times the spread of the pulls over sqrt(40)
        for m, e, pull, sd in zip(p["mean_rel"], p["se_rel"], p["mean_pull"], p["pull_sd"]):
            self.assertAlmostEqual(abs(pull), abs(m / e) * sd / math.sqrt(40), delta=0.0016)
        was = p["mean_rel"][5], p["mean_pull"][5]
        p["mean_rel"][5], p["mean_pull"][5] = 3.1 * p["se_rel"][5], 0.6
        self.assertRaises(rn.Refusal, rs.check_135, receipt)
        p["mean_rel"][5], p["mean_pull"][5] = was
        receipt["A1"]["n_pull_and_t"] = 1
        self.assertRaises(rn.Refusal, rs.check_135, receipt)

    def test_sigma(self):
        x = np.random.default_rng(3).normal(5, 1, (100, 3))
        s = rs.sigma_of(x, "abc")
        for k in range(3):
            mean = math.fsum(x[:, k]) / 100
            self.assertAlmostEqual(s[k], math.sqrt(math.fsum((v - mean) ** 2 for v in x[:, k]) / 99), delta=1e-12)
        x[:, 1] = 0.1
        with self.assertRaisesRegex(rn.Refusal, "zero spread over the 100 resamplings: b"):
            rs.sigma_of(x, "abc")
        x[4, 1] = np.inf
        with self.assertRaisesRegex(rn.Refusal, "too large to compute with: b"):
            rs.sigma_of(x, "abc")


class SecondPart(T153.Nominal153):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rng = np.random.default_rng(5)
        cls.x0 = cls.true[0]
        cls.boots = [cls.x0 * rng.normal(1.0, 0.02, len(cls.x0)) for _ in rs.SEEDS]
        cls.boot = cls.top / "boot"
        (cls.boot / "out/boot").mkdir(parents=True)
        for b, x in zip(rs.SEEDS, cls.boots):
            cls.save(cls.boot / boot(b), x, cls.x0, made_meta(b))
        cls.list_boot(cls.boot)
        cls.ones = {}

    @staticmethod
    def list_boot(folder, extra="", leave=()):
        p = folder / "products.sha256"
        p.unlink(missing_ok=True)
        p.write_text("".join(f"{T.sha(folder / boot(b))}  {boot(b)}\n" for b in rs.SEEDS if (folder / boot(b)).is_file() and b not in leave) + extra)

    def pins(self, run):
        """What the two earlier programs wrote for this run, in place of the committed results."""
        if run not in self.ones:
            sixteen = self.committed(run)
            out = self.top / f"q{len(self.ones)}"
            code, _, err = super().read(run, sixteen, out)
            self.assertEqual((code, err), (0, ""))
            keep = self.top / f"keep{len(self.ones)}"
            keep.mkdir()
            for k, (p, _) in sixteen.items():
                shutil.copy(p, keep / k)
            self.ones[run] = ({k: (str(keep / k), h) for k, (_, h) in sixteen.items()}, {"result-153.json": (str(out / "result.json"), T.sha(out / "result.json"))})
        return self.ones[run]

    def second(self, run=None, folder=None, pins=None, sha=None):
        run, folder = run or self.base, folder or self.boot
        a, b = pins or self.pins(run)
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.dict(rq.PINNED, a), mock.patch.dict(rs.PINNED, b), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = rs.main(["--run-dir", str(run), "--boot-dir", str(folder), "--list-sha256", sha or T.sha(folder / "products.sha256"), "--out", str(self.out)])
        return code, stdout.getvalue(), stderr.getvalue()

    def passes(self, *args, **kw):
        code, text, err = self.second(*args, **kw)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(text, (self.out / "result.txt").read_text())
        return json.loads((self.out / "result.json").read_text()), text

    def refused(self, words, *args, **kw):
        code, text, err = self.second(*args, **kw)
        self.assertEqual((code, text, self.out.exists()), (2, "", False), err)
        self.assertRegex(err, r"\AREFUSED: [^\n]+\n\Z")
        self.assertIn(words, err)
        self.assertNotRegex(err, r"\d\.\d{3}")

    def linked(self):
        self.count += 1
        to = self.dir / f"boot{self.count}"
        shutil.copytree(self.boot, to, copy_function=os.link)
        return to

    def loops(self, unfolded):
        """The ratios and t of all 169 quantities, by plain sums from the arrays."""
        U16 = np.zeros((16, len(self.index)))
        for n, (c, vol) in enumerate(T.fine_cells()):
            if c >= 0:
                U16[c, n] = vol
        out = {}
        for names, U in ((NAMES, self.U), (rn.CELLS, U16)):
            u, v, s = ((U @ np.array(x).T) for x in (unfolded, self.true, self.boots))
            for k, name in enumerate(names):
                mean = math.fsum(s[k]) / 100
                sigma = math.sqrt(math.fsum((x - mean) ** 2 for x in s[k]) / 99)
                r = [a / b - 1 for a, b in zip(u[k], v[k])]
                m = math.fsum(r) / 40
                t = m / math.sqrt(math.fsum((x - m) ** 2 for x in r) / 39 / 40)
                out[name] = (abs(math.fsum((a - b) / sigma for a, b in zip(u[k], v[k])) / 40), t, sigma)
        return out

    def compare(self, res, unfolded):
        for r in (*res["quantities"], *res["cells"]):
            ratio, t, sigma = self.want[r["name"]]
            self.assertAlmostEqual(r["ratio"], ratio, delta=1e-7 * max(1, ratio))
            self.assertAlmostEqual(r["t"], t, delta=1e-7)
            self.assertAlmostEqual(r["sigma"] / sigma, 1, delta=1e-9)

    def test_the_numbers_by_another_route_and_a_planted_miss(self):
        res, text = self.passes()
        self.want = self.loops(self.unfolded)
        self.compare(res, self.unfolded)
        self.assertEqual((len(res["quantities"]), len(res["cells"])), (153, 16))
        for name, h in (("SECOND-PART.md", rs.PINNED["SECOND-PART.md"][1]), (boot(819001), T.sha(self.boot / boot(819001))), (T.name(816039), T.sha(self.base / T.name(816039)))):
            self.assertEqual(res["inputs_sha256"][name], h)
        for path in ("read_second_part.py", "read_nominal_153.py", "read_nominal.py"):
            self.assertEqual(res["code_sha256"][f"nd-unfolding/closure139/{path}"], T.sha(rn.ROOT / "nd-unfolding/closure139" / path))
        self.assertIn("PRELIMINARY", text)
        # 2% in all fine bins of one joint cell: a clear miss there
        self.out = self.dir / "planted"
        inside = self.U[NAMES.index("J145")] > 0
        off = [np.where(inside, x * 1.02, x) for x in self.unfolded]
        run = self.with_unfolded(lambda i, x: np.where(inside, x * 1.02, x))
        res, _ = self.passes(run)
        self.want = self.loops(off)
        self.compare(res, off)
        self.assertIn("J145", [m["name"] for m in res["sets"]["153"]["misses"]])
        self.assertEqual(res["sets"]["153"]["largest_ratio_with_t_above_3"]["name"], max((n for n in NAMES if abs(self.want[n][1]) > 3), key=lambda n: self.want[n][0]))
        self.assertEqual(res["outcome"], rs.OUTCOMES[tuple(any(self.want[n][0] > 0.5 and abs(self.want[n][1]) > 3 for n in s) for s in (NAMES, rn.CELLS))])

    def test_other_mean_residuals_stop_it_before_the_100_are_opened(self):
        a, b = self.pins(self.base)
        for key, pins, rows in (("result.json", a, "cells"), ("result-153.json", b, "quantities")):
            doc = json.loads(Path(pins[key][0]).read_text())
            for k, d in (("mean", 1e-9), ("standard_error", 1e-9), ("t", 1e-3)):
                doc[rows][9][k] += d
                p = self.dir / "other.json"
                p.write_text(json.dumps(doc))
                doc[rows][9][k] -= d
                new = ({**a, key: (str(p), T.sha(p))}, b) if pins is a else (a, {key: (str(p), T.sha(p))})
                with mock.patch.object(rs, "boot_values", side_effect=AssertionError("a file was opened")):
                    self.refused(f"are not as in the committed result.json: {rs.SETS['sixteen' if pins is a else '153']}", pins=new)
        doc = json.loads(Path(b["result-153.json"][0]).read_text())
        doc["inputs_sha256"][T.name(816003)] = "0" * 64
        p.write_text(json.dumps(doc))
        self.refused("does not list the 40 files: result-153.json", pins=(a, {"result-153.json": (str(p), T.sha(p))}))

    def test_the_files_of_the_100(self):
        x, b = self.boots[4], 819005
        for words, change in (
                ("missing", lambda f: (f / boot(b)).unlink()),
                ("sha256 is not the listed one", lambda f: self.save(f / boot(b), x * 1.01, self.x0, made_meta(b))),
                ("meta bootstrap_seed", lambda f: (self.save(f / boot(b), x, self.x0, made_meta(b + 1)), self.list_boot(f))),
                ("meta pseudo_seed", lambda f: (self.save(f / boot(b), x, self.x0, dict(made_meta(b), pseudo_seed=816000)), self.list_boot(f))),
                ("meta iters", lambda f: (self.save(f / boot(b), x, self.x0, dict(made_meta(b), iters=4)), self.list_boot(f))),
                ("meta input_npz_sha256", lambda f: (self.save(f / boot(b), x, self.x0, dict(made_meta(b), input_npz_sha256=T.NPZ_135)), self.list_boot(f))),
                ("meta candidate is not R", lambda f: (self.save(f / boot(b), x, self.x0, self.other_code(b, candidate="B0")), self.list_boot(f))),
                ("meta code_sha256", lambda f: (self.save(f / boot(b), x, self.x0, self.other_code(b, **{"s5n_pseudo.py": "0" * 64})), self.list_boot(f))),
                ("not that of the 40", lambda f: (self.save(f / boot(b), x, self.x0, self.other_code(b, candidate_refine_override={})), self.list_boot(f))),
                ("not the same pseudo-experiment", lambda f: (self.save(f / boot(b), x, self.x0 * (1 + 1e-15), made_meta(b)), self.list_boot(f))),
                ("not the same pseudo-experiment", lambda f: (self.save(f / boot(b), x, self.x0, dict(made_meta(b), experiment={})), self.list_boot(f))),
                (f"the same unfolded result as {boot(819001)}", lambda f: (self.save(f / boot(b), self.boots[0], self.x0, made_meta(b)), self.list_boot(f))),
                ("not finite", lambda f: (self.save(f / boot(b), np.where(x == x[3], np.nan, x), self.x0, made_meta(b)), self.list_boot(f))),
                ("a value is not finite", lambda f: (self.save(f / boot(b), np.full(len(x), 1e308), self.x0, made_meta(b)), self.list_boot(f))),     # finite numbers, infinite sum
                ("shape", lambda f: (self.save(f / boot(b), x, self.x0, made_meta(b), (16, 14, 7, 7, 6)), self.list_boot(f))),
                ("does not name exactly the 100", lambda f: self.list_boot(f, leave=(b,))),
                ("does not name exactly the 100", lambda f: self.list_boot(f, extra=f"{'0' * 64}  {boot(819101)}\n"))):
            with self.subTest(words):
                f = self.linked()
                change(f)
                self.refused(words, folder=f)
        self.refused("not at the given --list-sha256", sha="0" * 64)
        f = self.linked()                                                      # a temporary file of a stopped line is not counted
        (f / "out/boot/boot_b819005.npz.partial-77.npz").write_text("x")
        self.assertEqual(self.second(folder=f)[0], 0)

    def other_code(self, b, **changes):
        m = made_meta(b)
        return dict(m, code_sha256=dict(m["code_sha256"], **changes))

    def test_pins_the_task_list_and_unexpected_errors(self):
        for name in rs.PINNED:
            with mock.patch.dict(rs.PINNED, {name: (rs.PINNED[name][0], "0" * 64)}):
                a, b = self.pins(self.base)
                self.refused(f"not at its pinned sha256: {name}", pins=(a, {k: v for k, v in b.items() if k != name}))
        with mock.patch.dict(rs.MODULES, {"nd-unfolding/closure139/read_nominal_153.py": "0" * 64}):
            self.refused("not at its pinned sha256: nd-unfolding/closure139/read_nominal_153.py")
        with mock.patch.object(rs, "sigma_of", side_effect=ValueError("0.123456")):
            self.refused("unexpected ValueError: read_second_part.py")
        key = rn.load_modules()["s5c_pseudo"].split_key_for
        text = (rn.ROOT / rs.PINNED["boot139 tasks-139.tsv"][0]).read_text()
        self.assertEqual(list(rs.expected_files(text.encode(), key)), [boot(b) for b in range(819001, 819101)])
        for old, new in (("819001:819005", "819001:819004"), ("--pseudo-seed\t819000", "--pseudo-seed\t816000"), ("\tR\t", "\tB0\t"), ("--amplitude\t0.0", "--amplitude\t0.3"), ("entry139.py", "s5e_candidate.py")):
            self.assertIn(old, text)
            self.assertRaises(rn.Refusal, rs.expected_files, text.replace(old, new, 1).encode(), key)
        self.out.mkdir()
        code, text, err = self.second()
        self.assertEqual((code, text), (2, ""))
        self.assertIn("exists: --out", err)


for _n in [n for n in dir(T153.Nominal153) if n.startswith("test_")]:
    if _n not in vars(SecondPart):
        setattr(SecondPart, _n, None)
del _n


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)            # a stopped run (timeout) ends like Ctrl-C, so its temporary folders (about 150 MB) go too
    unittest.main()
