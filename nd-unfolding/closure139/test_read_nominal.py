#!/usr/bin/env python3
"""Tests of read_nominal.py on made-up files. No real product is needed or opened."""
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_nominal as rn  # noqa: E402
import s5p_stage1_inspect  # noqa: E402

NPZ_135 = "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f"
SHAPE = (14, 16, 7, 7, 6)
SEEDS = list(range(816000, 816040))
FD = rn.ROOT / rn.PINNED["fd_f0_readout.json"][0]
TILT = "out/closure/q3/q3_given_eavail_w_a0.3_s817000.npz"
OPENED = []
sys.addaudithook(lambda event, args: OPENED.append(str(args[0])) if event == "open" else None)


def name(seed):
    return f"out/closure/nominal/nominal_a0_s{seed}.npz"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fine_cells():
    """[(cell, volume)] per fine bin by plain loops, without s1_assemble's map and matrix."""
    fine = s5p_stage1_inspect.FINE
    cut = {"pt": 0.7, "pz": 4.5, "eavail": 0.8, "q3": 2.0, "W": 1.8}
    box_to_cell = json.loads((rn.ROOT / rn.PINNED["h2_definition.json"][0]).read_text())["h2_to_reporting_cell"]
    out = [(0, 1.0)]
    for axis in ("pt", "pz", "eavail", "q3", "W"):
        bins = [(int(lo >= cut[axis]), hi - lo) for lo, hi in zip(fine[axis], fine[axis][1:])]
        out = [(2 * box + high, vol * width) for box, vol in out for high, width in bins]
    return [(box_to_cell[box], vol) for box, vol in out]


def made_meta(seed):
    code = {Path(f).name: h for h, f in
            (x.split("  ") for x in (rn.ROOT / rn.PINNED["code.sha256"][0]).read_text().splitlines())}
    names = ("s5n_pseudo.py", "s5c_pseudo.py", "s5c_unfold.py", "omnifold_nn_core.py", "xsec_nd.py",
             "unfold_2d_omnifold_unbinned.py", "s5e_candidate.py", "s5e_deform.py")
    return {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "estimator_seed": 42,
            "threads": 32, "iters": 5, "eavail_ratio_sha256": None,
            "input_npz_sha256": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f",
            "bkg_dump_sha256": "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a",
            "code_sha256": {**{n: code[n] for n in names}, "candidate": "R",
                            "candidate_refine_override": {"n_estimators": 400, "num_leaves": 31}},
            "truth": "nominal", "amplitude": 0.0, "no_background": False, "prior_matches_truth": False,
            "permute_seed": None, "pseudo_seed": seed, "split_key": (seed * 0x9E3779B1 + 0x5C5C) % (2**61 - 1)}


class ReadNominal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.top = Path(tmp.name)
        # s5c_pseudo.py needs these two at import. A stand-in is used only where the real file is absent.
        cls.stubs = cls.top / "stubs"
        cls.stubs.mkdir()
        for module, text in (("s5c_unfold", ""), ("xsec_nd", "extract_cross_section_nd = None\n")):
            if importlib.util.find_spec(module) is None:
                (cls.stubs / f"{module}.py").write_text(text)
        sys.path.append(str(cls.stubs))
        cls.addClassCleanup(sys.path.remove, str(cls.stubs))
        cls.fine = fine_cells()
        cls.index = np.array([c for c, _ in cls.fine])
        rng = np.random.default_rng(1)
        cls.true = [rng.uniform(1.0, 2.0, len(cls.fine)) * 1e-42 for _ in SEEDS]
        cls.noise = rng.normal(0.0, 0.002, (40, 16))
        cls.unfolded = [cls.scaled(x, 1 + e) for x, e in zip(cls.true, cls.noise)]
        cls.base = cls.top / "base"
        cls.make_run(cls.base, cls.unfolded)

    @classmethod
    def scaled(cls, x, factors):
        return x * np.where(cls.index >= 0, np.asarray(factors)[cls.index], 1.0)

    @classmethod
    def make_run(cls, run, unfolded):
        (run / "out/closure/nominal").mkdir(parents=True)
        shutil.copy(rn.ROOT / rn.PINNED["tasks-139.tsv"][0], run / "tasks-139.tsv")
        for s, x, t in zip(SEEDS, unfolded, cls.true):
            cls.save(run / name(s), x, t, made_meta(s))
        cls.relist(run)

    @staticmethod
    def save(path, x, t, meta, shape=SHAPE):
        path.unlink(missing_ok=True)  # the copies are hard links
        with open(path, "wb") as f:
            np.savez(f, xsec_flat=x, xtrue_flat=t, shape=np.array(shape), meta=json.dumps(meta))

    @staticmethod
    def relist(run, extra=""):
        lines = [f"{sha(run / name(s))}  {name(s)}\n" for s in SEEDS if (run / name(s)).is_file()]
        (run / "products.sha256").unlink(missing_ok=True)
        (run / "products.sha256").write_text("".join(lines) + extra)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.top)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.out = self.dir / "result"
        self.count = 0

    def copy(self):
        self.count += 1
        run = self.dir / f"run{self.count}"
        shutil.copytree(self.base, run, copy_function=os.link)
        return run

    def run_it(self, run, passed=None, more=(), out=None):
        argv = ["--run-dir", str(run), "--passed", str(passed or run / "products.sha256"), "--out", str(out or self.out), *more]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), warnings.catch_warnings():
            warnings.simplefilter("always")
            code = rn.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def result(self, run, more=(), out=None):
        code, text, err = self.run_it(run, more=more, out=out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(text, ((out or self.out) / "result.txt").read_text())
        res = json.loads(((out or self.out) / "result.json").read_text())
        self.check_summary(res, text)
        return res, text

    def check_t(self, shown, t):
        digits = len(shown.partition(".")[2])
        self.assertEqual(shown, f"{t:.{digits}f}")
        self.assertEqual(digits > 2, abs(t) > 3.6 and f"{abs(t):.2f}" == "3.60")
        self.assertEqual(abs(float(shown)) > 3.6, abs(t) > 3.6)

    def check_summary(self, res, text):
        """The summary in result.json follows from its sixteen cells, and result.txt says the same."""
        cells = res["cells"]
        self.assertEqual([c["name"] for c in cells], [f"R{c:02d}" for c in range(16)])
        miss = [c for c in cells if abs(c["t"]) > 3.6]
        near = [c["name"] for c in cells if 3 < abs(c["t"]) <= 3.6]
        self.assertEqual(res["verdict"], "misses" if miss else "meets")
        self.assertEqual(res["cells_that_miss"], {"number": len(miss), "names": [c["name"] for c in miss]})
        self.assertEqual(res["between_3_and_limit"], {"label": "named only, no rule", "names": near})
        lines = text.splitlines()
        self.assertEqual([x for x in lines if x.startswith("verdict")], [f"verdict: {res['verdict']}"])
        self.assertEqual([x for x in lines if x.startswith("cells that miss")],
                         [" ".join(["cells that miss:", str(len(miss))] + [c["name"] for c in miss])])
        self.assertEqual([x for x in lines if x.startswith("3 <")],
                         ["3 < |t| <= 3.6 (named only, no rule): " + (" ".join(near) if near else "none")])
        rows = [x.split() for x in lines if re.match(r"R\d\d ", x)]
        self.assertEqual([r[:3] for r in rows],
                         [[c["name"], f"{100 * c['mean']:.4f}", f"{100 * c['standard_error']:.4f}"] for c in cells])
        for row, c in zip(rows, cells):
            self.check_t(row[3], c["t"])
        shown = [x for x in lines if x.startswith("largest absolute mean")]
        if not miss:
            self.assertEqual((shown, res["largest_mean_among_misses"]), ([], None))
            return
        top = sorted(miss, key=lambda c: abs(c["mean"]))[-1]
        self.assertEqual(res["largest_mean_among_misses"],
                         {"name": top["name"], "mean_percent": 100 * top["mean"], "t": top["t"]})
        self.assertEqual(len(shown), 1)
        found = re.fullmatch(r"largest absolute mean among them: (R\d\d), (\S+) %, t = (\S+)", shown[0])
        self.assertEqual((found[1], found[2]), (top["name"], f"{100 * top['mean']:.4f}"))
        self.check_t(found[3], top["t"])

    def refused(self, run, *words, passed=None, more=()):
        before = sorted(p.name for p in self.dir.iterdir())
        code, text, err = self.run_it(run, passed, more)
        self.assertEqual((code, text), (2, ""), err)
        self.assertRegex(err, r"\AREFUSED: [^\n]+\n\Z")
        self.assertNotRegex(err.replace(TILT, ""), r"\d\.\d|\de[-+]\d|\bnan\b|\binf\b|mean|meets|misses")
        for w in words:
            self.assertIn(w, err)
        self.assertEqual(before, sorted(p.name for p in self.dir.iterdir()))

    def refused_file(self, seed, *words, x=None, t=None, shape=SHAPE, drop=(), **meta):
        """One file replaced, and listed with its new sha256."""
        i, run = SEEDS.index(seed), self.copy()
        record = {k: v for k, v in dict(made_meta(seed), **meta).items() if k not in drop}
        self.save(run / name(seed), self.unfolded[i] if x is None else x, self.true[i] if t is None else t, record, shape)
        self.relist(run)
        self.refused(run, name(seed), *words)

    def with_unfolded(self, change):
        run = self.dir / f"new{self.count}"
        self.count += 1
        self.make_run(run, [change(i, x) for i, x in enumerate(self.unfolded)])
        return run

    def pinned(self, key, path, new_sha=None):
        return mock.patch.dict(rn.PINNED, {key: (str(path), new_sha or rn.PINNED[key][1])})

    # ---- the numbers

    def slow_statistics(self, unfolded):
        r = []
        for x, t in zip(unfolded, self.true):
            up, down = [[] for _ in range(16)], [[] for _ in range(16)]
            for (cell, vol), a, b in zip(self.fine, x.tolist(), t.tolist()):
                if cell >= 0:
                    up[cell].append(a * vol)
                    down[cell].append(b * vol)
            r.append([math.fsum(a) / math.fsum(b) - 1 for a, b in zip(up, down)])
        out = []
        for column in zip(*r):
            mean = math.fsum(column) / 40
            error = math.sqrt(math.fsum((v - mean) ** 2 for v in column) / 39) / math.sqrt(40)
            out.append((mean, error, mean / error))
        return out

    def test_no_offset_by_another_route(self):
        rng = np.random.default_rng(2)
        shift = 1 + 0.3 * rng.normal(size=(40, 16)).clip(-3, 3)
        run = self.with_unfolded(lambda i, x: self.scaled(x, shift[i]))
        res, text = self.result(run)
        expected = self.slow_statistics([self.scaled(x, f) for x, f in zip(self.unfolded, shift)])
        for cell, (mean, error, t) in zip(res["cells"], expected):
            self.assertAlmostEqual(cell["mean"], mean, delta=1e-12)
            self.assertAlmostEqual(cell["standard_error"], error, delta=1e-12)
            self.assertAlmostEqual(cell["t"], t, delta=1e-12)
            self.assertIn(f"{cell['name']}  {100 * mean:9.4f}  {100 * error:15.4f}  {t:7.2f}\n", text)
        self.assertEqual(res["verdict"], "meets")
        self.assertEqual(res["cells_that_miss"], {"number": 0, "names": []})
        self.assertIsNone(res["largest_mean_among_misses"])

    def test_offset_in_each_cell(self):
        for c in range(16):
            for sign in (1, -1) if c == 0 else (1,):
                with self.subTest(cell=c, sign=sign):
                    run = self.with_unfolded(lambda i, x: self.scaled(x, 1 + sign * 0.02 * (np.arange(16) == c)))
                    res, _ = self.result(run, out=self.dir / f"r{c}{sign}")
                    self.assertEqual(res["verdict"], "misses")
                    self.assertEqual(res["cells_that_miss"], {"number": 1, "names": [f"R{c:02d}"]})
                    self.assertEqual(res["largest_mean_among_misses"]["name"], f"R{c:02d}")
                    shutil.rmtree(run)

    def test_offset_in_one_fine_bin(self):
        cell = 11
        members = np.flatnonzero(self.index == cell)
        k = members[np.argmax([self.fine[m][1] for m in members])]
        changed = []
        for x in self.unfolded:
            changed.append(x.copy())
            changed[-1][k] *= 3.0
        res, _ = self.result(self.with_unfolded(lambda i, x: changed[i]))
        mean = res["cells"][cell]["mean"]
        self.assertAlmostEqual(mean, self.slow_statistics(changed)[cell][0], delta=1e-12)
        ratios = np.mean([np.mean(x[members] / t[members]) - 1 for x, t in zip(changed, self.true)])
        self.assertGreater(abs(mean - ratios), 0.01)

    def test_limit(self):
        def word(x):
            return rn.verdict([0.0] * 7 + [x] + [0.0] * 8)
        self.assertEqual(word(3.6), ("meets", []))
        self.assertEqual(word(-3.6), ("meets", []))
        self.assertEqual(word(math.nextafter(3.6, math.inf)), ("misses", [7]))
        self.assertEqual(word(math.nextafter(-3.6, -math.inf)), ("misses", [7]))
        for bad in (math.nan, math.inf):
            with self.assertRaises(rn.Refusal):
                word(bad)
        with self.assertRaises(rn.Refusal):
            rn.verdict([0.0] * 15)

    def test_largest_mean_is_not_largest_t(self):
        def change(i, x):
            factors = np.ones(16)
            factors[3] = 1.10 + (0.1 if i % 2 else -0.1)
            factors[9] = 0.98
            return self.scaled(x, factors)
        res, text = self.result(self.with_unfolded(change))
        t = [c["t"] for c in res["cells"]]
        self.assertGreater(abs(t[9]), abs(t[3]))
        self.assertEqual(res["cells_that_miss"], {"number": 2, "names": ["R03", "R09"]})
        self.assertEqual(res["largest_mean_among_misses"],
                         {"name": "R03", "mean_percent": 100 * res["cells"][3]["mean"], "t": t[3]})
        self.assertIn("cells that miss: 2 R03 R09\n", text)

    def test_largest_mean_is_negative_and_only_among_misses(self):
        """R05 has the largest mean but doesn't miss. R03 has the largest among the misses, and it is negative."""
        def change(i, x):
            sign, factors = (1 if i % 2 else -1), np.ones(16)
            factors[3], factors[5], factors[9] = 0.90 + 0.05 * sign, 1.15 + 0.9 * sign, 1.02
            return self.scaled(x, factors)
        res, _ = self.result(self.with_unfolded(change))
        mean = [c["mean"] for c in res["cells"]]
        self.assertGreater(mean[5], -mean[3])
        self.assertGreater(-mean[3], mean[9])
        self.assertEqual(res["cells_that_miss"]["names"], ["R03", "R09"])
        self.assertEqual(res["largest_mean_among_misses"],
                         {"name": "R03", "mean_percent": 100 * mean[3], "t": res["cells"][3]["t"]})

    def test_text_with_chosen_numbers(self):
        above = math.nextafter(3.6, 4)
        for k, chosen in enumerate(({2: 3.3, 4: -3.6}, {2: 3.3, 5: above, 6: -9.0}, {5: -3.6004}, {1: 3.0})):
            t = [chosen.get(c, 0.1 * c) for c in range(16)]
            mean = [x * 0.001 * (c + 1) for c, x in enumerate(t)]
            error = [0.001 * (c + 1) for c in range(16)]
            with self.subTest(chosen), mock.patch.object(rn, "statistics", return_value=(mean, error, t)):
                res, _ = self.result(self.base, out=self.dir / f"chosen{k}")
                self.assertEqual([c["t"] for c in res["cells"]], t)

    def test_named_only_and_digits(self):
        t = [0.0] * 16
        t[1], t[2], t[4], t[5] = 3.0, math.nextafter(3.0, 4), -3.6, math.nextafter(3.6, 4)
        res = rn.build_result([0.01] * 16, [0.001] * 16, t)
        self.assertEqual(res["between_3_and_limit"], {"label": "named only, no rule", "names": ["R02", "R04"]})
        self.assertEqual(res["cells_that_miss"]["names"], ["R05"])
        self.assertEqual([rn.t_text(x) for x in (3.6, -3.6, 3.6004, -3.6004, 3.61, 3.599)],
                         ["3.60", "-3.60", "3.6004", "-3.6004", "3.61", "3.60"])
        self.assertGreater(float(rn.t_text(t[5])), 3.6)
        _, text = self.result(self.base)
        self.assertIn("3 < |t| <= 3.6 (named only, no rule): none\n", text)

    # ---- what is written

    def test_result_content_and_repeat(self):
        res, text = self.result(self.base)
        self.result(self.base, out=self.dir / "again")
        for f in ("result.json", "result.txt"):
            self.assertEqual((self.out / f).read_bytes(), (self.dir / "again" / f).read_bytes())
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["result.json", "result.txt"])
        self.assertEqual(set(res), {"schema", "declaration_sha256", "n", "limit", "verdict", "cells", "cells_that_miss",
                                    "largest_mean_among_misses", "between_3_and_limit", "check_135", "inputs_sha256",
                                    "repeated_seeds",
                                    "code_sha256"})
        self.assertEqual((res["schema"], res["n"], res["limit"]), ("closure139-nominal/1", 40, 3.6))
        self.assertEqual(res["declaration_sha256"], sha(rn.ROOT / rn.PINNED["DECLARATION.md"][0]))
        for cell in res["cells"]:
            self.assertEqual(set(cell), {"name", "mean", "standard_error", "t"})
        inputs = res["inputs_sha256"]
        self.assertEqual(inputs["products"], {name(s): sha(self.base / name(s)) for s in SEEDS})
        self.assertEqual(inputs["passed_lists"], [{"path": str(self.base / "products.sha256"),
                                                   "sha256": sha(self.base / "products.sha256")}])
        self.assertEqual(inputs["files"], {k: sha(rn.ROOT / rn.PINNED[k][0]) for k in
                                           ("tasks-139.tsv", "code.sha256", "h2_definition.json", "fd_f0_readout.json")})
        for f in ("closure139/read_nominal.py", "s1_assemble.py", "s5p_stage1_inspect.py", "s5c_pseudo.py"):
            self.assertEqual(res["code_sha256"][f"nd-unfolding/{f}"], sha(rn.ND / f))
        for f in ("s5c_unfold.py", "xsec_nd.py"):
            self.assertEqual(f"nd-unfolding/{f}" in res["code_sha256"], (rn.ND / f).exists())
        for digest in [*inputs["products"].values(), *inputs["files"].values(), *res["code_sha256"].values(),
                       inputs["passed_lists"][0]["sha256"], res["declaration_sha256"]]:
            self.assertIn(digest, text)

    def test_command_line(self):
        env = dict(os.environ, PYTHONPATH=str(self.stubs), PYTHONDONTWRITEBYTECODE="1")
        argv = [sys.executable, rn.__file__, "--run-dir", self.base, "--passed", self.base / "products.sha256", "--out", self.out]
        first = subprocess.run(argv, env=env, capture_output=True, text=True)
        self.assertEqual((first.returncode, first.stderr), (0, ""))
        self.assertEqual(first.stdout, (self.out / "result.txt").read_text())
        second = subprocess.run(argv, env=env, capture_output=True, text=True)
        self.assertEqual((second.returncode, second.stdout), (2, ""))

    # ---- the project modules

    def small_repository(self):
        """The program, its pinned files and its modules, with stand-ins for what s5c_pseudo.py imports."""
        self.count += 1
        root = self.dir / f"repository{self.count}"
        for f in [p for p, _ in rn.PINNED.values()] + [f"nd-unfolding/{m}.py" for m in rn.MODULES] + \
                ["nd-unfolding/closure139/read_nominal.py"]:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(rn.ROOT / f, root / f)
        (root / "nd-unfolding/s5c_unfold.py").write_text("")
        (root / "nd-unfolding/xsec_nd.py").write_text("extract_cross_section_nd = None\n")
        return root

    def run_in(self, root, run, *folders):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, folders)), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, root / "nd-unfolding/closure139/read_nominal.py", "--run-dir", run,
                               "--passed", self.base / "products.sha256", "--out", self.out],
                              env=env, capture_output=True, text=True)

    def refused_in(self, root, *words, folders=()):
        """The run folder is empty, so a refusal that names a module came before any product."""
        got = self.run_in(root, self.dir / "empty", *folders)
        self.assertEqual((got.returncode, got.stdout), (2, ""), got.stderr)
        self.assertRegex(got.stderr, r"\AREFUSED: [^\n]+\n\Z")
        for w in words:
            self.assertIn(w, got.stderr)
        self.assertFalse(self.out.exists())

    def test_every_loaded_project_module_is_recorded(self):
        root = self.small_repository()
        got = self.run_in(root, self.base)
        self.assertEqual((got.returncode, got.stderr), (0, ""))
        files = [f"nd-unfolding/{m}.py" for m in (*rn.MODULES, "s5c_unfold", "xsec_nd", "closure139/read_nominal")]
        self.assertEqual(json.loads((self.out / "result.json").read_text())["code_sha256"],
                         {f: sha(root / f) for f in files})

    def test_modules_are_pinned(self):
        self.assertEqual(set(rn.MODULES), {"s1_assemble", "s5p_stage1_inspect", "s5c_pseudo"})
        for m, pin in rn.MODULES.items():
            with self.subTest(m):
                self.assertEqual(sha(rn.ND / f"{m}.py"), pin)
                root = self.small_repository()
                with open(root / f"nd-unfolding/{m}.py", "a") as f:
                    f.write("# changed\n")
                self.refused_in(root, "not at its pinned sha256", f"{m}.py")

    def test_module_from_another_folder(self):
        root = self.small_repository()
        nd = root / "nd-unfolding"
        for m in rn.MODULES:
            with self.subTest(m):
                other = self.dir / f"other_{m}"
                other.mkdir()
                shutil.copy(nd / f"{m}.py", other)  # even the same content
                self.refused_in(root, "another folder", f"{m}.py", folders=(other, nd))
                (nd / f"{m}.py").rename(self.dir / "kept")
                self.refused_in(root, "another folder", f"{m}.py", folders=(other,))
                (nd / f"{m}.py").symlink_to(other / f"{m}.py")
                self.refused_in(root, "another folder", f"{m}.py")
                (nd / f"{m}.py").unlink()
                (self.dir / "kept").rename(nd / f"{m}.py")

    def test_failed_import_is_a_refusal(self):
        root = self.small_repository()
        (root / "nd-unfolding/s1_assemble.py").unlink()
        self.refused_in(root, "missing", "s1_assemble.py")
        for error in (ImportError("two\nlines"), ModuleNotFoundError("x", name="x"), SyntaxError("x"), SystemExit("x")):
            def load(module, real=importlib.import_module, error=error):
                if module == "s1_assemble":
                    raise error
                return real(module)
            with self.subTest(type(error).__name__), mock.patch.object(importlib, "import_module", load):
                self.refused(self.base, "cannot be imported", "s1_assemble.py")
        with mock.patch.dict(sys.modules, {"s5c_unfold": None}):
            sys.modules.pop("s5c_pseudo", None)
            self.refused(self.base, "cannot be imported", "s5c_pseudo.py")

    def test_failed_write_leaves_nothing(self):
        real = Path.write_text

        def second_fails(path, text):
            if path.name == "result.txt":
                raise OSError
            return real(path, text)
        with mock.patch.object(Path, "write_text", second_fails):
            self.refused(self.base, "cannot be written")
        with mock.patch.object(Path, "rename", side_effect=OSError):
            self.refused(self.base, "cannot be written")

    # ---- refusals

    def test_out_exists(self):
        self.out.mkdir()
        self.refused(self.base, "exists")
        self.out.rmdir()
        self.out.symlink_to(self.dir / "nowhere")
        del OPENED[:]
        self.refused(self.base, "exists")
        self.assertFalse([p for p in OPENED if str(self.base) in p])

    def test_pinned_files(self):
        for key in rn.PINNED:
            with self.subTest(key):
                changed = self.dir / key
                changed.write_bytes((rn.ROOT / rn.PINNED[key][0]).read_bytes() + b"\n")
                with self.pinned(key, changed):
                    self.refused(self.base, key, "not settled" if key == "DECLARATION.md" else "pinned")
                with self.pinned(key, self.dir / "absent"):
                    self.refused(self.base, key)

    def test_other_copies_in_the_run_folder(self):
        for key in ("tasks-139.tsv", "code.sha256"):
            run = self.copy()
            (run / key).unlink(missing_ok=True)
            (run / key).write_text("other\n")
            self.refused(run, key, "run folder")

    def test_missing_file(self):
        for seed in (816000, 816039):
            run = self.copy()
            (run / name(seed)).unlink()
            self.refused(run, "missing", name(seed))

    def test_symbolic_link(self):
        run = self.copy()
        (run / name(816005)).rename(run / "real.npz")
        (run / name(816005)).symlink_to(run / "real.npz")
        self.refused(run, "symbolic link", name(816005))

    def test_not_listed_or_wrong_sha256(self):
        run, lines = self.copy(), (self.base / "products.sha256").read_text().splitlines(True)
        short, wrong, form = (self.dir / x for x in ("short", "wrong", "form"))
        short.write_text("".join(lines[:-1]))
        self.refused(run, "not in any list", name(816039), passed=short)
        wrong.write_text("".join(["0" * 64 + lines[0][64:]] + lines[1:]))
        self.refused(run, "not the listed one", name(816000), passed=wrong)
        form.write_text("".join(lines) + "no digest\n")
        self.refused(run, "form", passed=form)
        self.refused(run, "absent", passed=self.dir / "absent")

    def test_arrays(self):
        x, t = self.unfolded[20], self.true[20]
        for key, old in (("x", x), ("t", t)):
            for bad in (math.nan, math.inf, -math.inf):
                new = old.copy()
                new[-1] = bad
                self.refused_file(816020, "has a number that is not finite", **{key: new})
            self.refused_file(816020, "65,856", **{key: old[:-1]})
            self.refused_file(816020, "65,856", **{key: old.reshape(SHAPE)})
            self.refused_file(816020, "65,856", **{key: old.astype(complex)})
        self.refused_file(816020, "shape", shape=(16, 14, 7, 7, 6))

    def test_unreadable_product(self):
        run = self.copy()
        for content in ("not an npz", None):
            (run / name(816001)).unlink()
            with open(run / name(816001), "wb") as f:
                f.write(content.encode()) if content else np.savez(f, xsec_flat=self.unfolded[1])
            self.relist(run)
            self.refused(run, "cannot be read", name(816001))

    def test_meta(self):
        wrong = {"schema": "s5n-unfold/2", "bkg_mode": "purity", "config": "R", "estimator_seed": 45, "threads": 16,
                 "iters": 4, "truth": "q3_given_eavail_w", "amplitude": 0.3, "no_background": True,
                 "prior_matches_truth": True, "permute_seed": 1, "eavail_ratio_sha256": "0" * 64,
                 "pseudo_seed": 816003, "split_key": 1, "input_npz_sha256": NPZ_135, "bkg_dump_sha256": "0" * 64}
        self.assertEqual(set(wrong), set(made_meta(0)) - {"code_sha256"})
        for key, value in wrong.items():
            with self.subTest(key):
                self.refused_file(816002, f"meta {key}:", **{key: value})
                self.refused_file(816002, f"meta {key}:", drop=[key])
        self.refused_file(816002, "meta no_background:", no_background=0)

    def test_swapped_seeds(self):
        run = self.copy()
        a, b = run / name(816010), run / name(816011)
        a.rename(run / "a")
        b.rename(a)
        (run / "a").rename(b)
        self.relist(run)
        self.refused(run, "meta pseudo_seed", name(816010))

    def test_code(self):
        code = made_meta(0)["code_sha256"]
        self.refused_file(816039, "code.sha256", code_sha256=dict(code, **{"s5n_pseudo.py": "0" * 64}))
        self.refused_file(816039, "code.sha256", code_sha256=dict(code, **{"other.py": "0" * 64}))
        self.refused_file(816039, "code.sha256", code_sha256=dict(code, **{"other.py": None}))
        self.refused_file(816000, "code.sha256", code_sha256=dict(code, **{"other.py": None}))
        self.refused_file(816000, "code.sha256", code_sha256={"candidate": "R"})
        self.refused_file(816039, "candidate", code_sha256=dict(code, candidate="B0"))
        self.refused_file(816039, "candidate", drop=["code_sha256"])
        fewer = {k: v for k, v in code.items() if k != "s5e_deform.py"}
        self.refused_file(816039, "differs", code_sha256=fewer)
        self.refused_file(816039, "differs", code_sha256=dict(code, candidate_refine_override={}))

    def test_true_cell_not_positive(self):
        for factor in (0.0, -1.0):
            self.refused_file(816030, "true cell", t=self.scaled(self.true[30], 1 - (1 - factor) * (np.arange(16) == 6)))

    def test_zero_spread(self):
        run = self.with_unfolded(lambda i, x: np.where(self.index == 4, 1.5 * self.true[i], x))
        for s, x in zip(SEEDS, self.unfolded):  # one truth for all, so that the forty residuals are the same number
            self.save(run / name(s), np.where(self.index == 4, 1.1 * self.true[0], x), self.true[0], made_meta(s))
        self.relist(run)
        self.refused(run, "zero spread", "R04")
        # equal residuals whose computed spread is not zero, because the mean is rounded
        value = next(v for v in np.linspace(0.1, 0.2, 1000) if np.full((40, 1), v).std(axis=0, ddof=1)[0] > 0)
        with self.assertRaisesRegex(rn.Refusal, "zero spread"):
            rn.statistics(np.full((40, 16), 1 + value), np.ones((40, 16)))

    def test_extreme_values(self):
        """A refusal is one line, and a result has nothing on stderr: no NumPy warning in either case."""
        self.refused(self.with_unfolded(lambda i, x: x * 1e250), "too large", "R00")
        self.refused(self.with_unfolded(lambda i, x: x / 1e-42 * 1e306), "a cell value is not finite")
        self.refused_file(816007, "a cell value is not finite", t=self.true[7] / 1e-42 * 1e306)
        run = self.with_unfolded(lambda i, x: x * 1e250)
        for i, s in enumerate(SEEDS):
            self.save(run / name(s), self.unfolded[i] * 1e250, self.true[i] * 1e-250, made_meta(s))
        self.relist(run)
        self.refused(run, "too large", "R00")
        res, _ = self.result(self.with_unfolded(lambda i, x: x * 1e100))
        self.assertEqual(res["cells_that_miss"]["number"], 16)

    # ---- files of other tests

    def test_tilt_files_are_never_opened(self):
        run = self.copy()
        self.result(run, out=self.dir / "without")
        (run / TILT).parent.mkdir()
        (run / TILT).write_text("would raise an error if opened")
        self.relist(run, f"{'0' * 64}  {TILT}\n")
        del OPENED[:]
        self.result(run)
        opened = [p for p in OPENED if str(run) in p]
        self.assertEqual(sorted(opened), sorted([str(run / n) for n in map(name, SEEDS)] +
                                                [str(run / "products.sha256"), str(run / "tasks-139.tsv")]))
        with_tilt, without = (json.loads((d / "result.json").read_text()) for d in (self.out, self.dir / "without"))
        for r in (with_tilt, without):
            del r["inputs_sha256"]["passed_lists"]
        self.assertEqual(with_tilt, without)

    # ---- repeated seeds

    def crashed(self, *seeds):
        """A run in which these seeds left no file, and one rerun folder for each of them."""
        run, reruns = self.copy(), []
        for s in seeds:
            again = self.dir / f"again{s}_{self.count}"
            (again / name(s)).parent.mkdir(parents=True)
            (run / name(s)).rename(again / name(s))
            self.relist(again)
            reruns.append(again)
        self.relist(run)
        return run, reruns

    @staticmethod
    def rerun(*folders):
        return [x for f in folders for x in ("--rerun", str(f), str(f / "products.sha256"))]

    def numbers(self, res):
        return {k: v for k, v in res.items() if k not in ("inputs_sha256", "repeated_seeds")}

    def test_repeated_seeds(self):
        whole, text = self.result(self.base, out=self.dir / "whole")
        self.assertEqual(whole["repeated_seeds"], [])
        self.assertIn("\nrepeated seeds: none\n", text)
        for seeds in ((816012,), (816039, 816000)):
            with self.subTest(seeds):
                run, folders = self.crashed(*seeds)
                (folders[0] / "tasks-139.tsv").write_text("its own job list\n")
                shutil.copy(rn.ROOT / rn.PINNED["code.sha256"][0], folders[0])
                res, text = self.result(run, more=self.rerun(*folders), out=self.dir / f"repeated{len(seeds)}")
                self.assertEqual(self.numbers(res), self.numbers(whole))
                self.assertEqual(res["inputs_sha256"]["products"], whole["inputs_sha256"]["products"])
                lists = {s: str(f / "products.sha256") for s, f in zip(seeds, folders)}
                self.assertEqual(res["repeated_seeds"], [{"seed": s, "list": lists[s]} for s in sorted(seeds)])
                self.assertIn("\nrepeated seeds: " + ", ".join(f"{s} (from {lists[s]})" for s in sorted(seeds)) + "\n", text)
                self.assertEqual(res["inputs_sha256"]["passed_lists"],
                                 [{"path": str(f / "products.sha256"), "sha256": sha(f / "products.sha256")}
                                  for f in (run, *folders)])

    def test_seed_in_two_lists_or_none(self):
        run, (again,) = self.crashed(816012)
        self.refused(run, "not in any list", name(816012))
        both = self.copy()  # the crashed run's list, with the repeated file added
        self.refused(both, "in more than one list", name(816012), more=self.rerun(again))
        with open(run / "products.sha256", "a") as f:  # named by RUN's list too, but no file there
            f.write((again / "products.sha256").read_text())
        self.refused(run, "in more than one list", name(816012), more=self.rerun(again))
        self.save(again / name(816012), self.unfolded[12] * 1.5, self.true[12], made_meta(816012))
        self.relist(again)
        self.refused(run, "two different sha256s", name(816012), more=self.rerun(again))

    def test_repeated_file_is_checked_like_the_others(self):
        run, (again,) = self.crashed(816012)
        good, x, t = made_meta(816012), self.unfolded[12], self.true[12]
        code = {k: v for k, v in good["code_sha256"].items() if k != "s5e_deform.py"}
        for words, record in (("code.sha256", dict(good, code_sha256=dict(code, **{"s5n_pseudo.py": "0" * 64}))),
                              ("differs", dict(good, code_sha256=code)),
                              ("input_npz_sha256", dict(good, input_npz_sha256=NPZ_135)),
                              ("pseudo_seed", made_meta(816013))):
            self.save(again / name(816012), x, t, record)
            self.relist(again)
            self.refused(run, words, name(816012), more=self.rerun(again))
        self.save(again / name(816012), x * math.nan, t, good)
        self.relist(again)
        self.refused(run, "not finite", name(816012), more=self.rerun(again))
        self.save(again / name(816012), x, t, good)
        self.refused(run, "not the listed one", name(816012), more=self.rerun(again))
        self.relist(again)
        (again / name(816012)).rename(again / "real.npz")
        self.refused(run, "missing", name(816012), more=self.rerun(again))
        (again / name(816012)).symlink_to(again / "real.npz")
        self.refused(run, "symbolic link", name(816012), more=self.rerun(again))

    def test_same_folder_twice(self):
        run, (again,) = self.crashed(816012)
        link = self.dir / "link"
        link.symlink_to(again)
        for folders in ((again, again), (again, link), (again, again / "out" / ".."), (run,), (again, run)):
            self.refused(run, "the same folder", more=self.rerun(*folders))

    def test_file_left_for_a_repeated_seed(self):
        run, (again,) = self.crashed(816012)
        left = run / name(816012)
        left.write_text("did not pass")
        self.refused(run, "seed 816012 was repeated", more=self.rerun(again))
        left.unlink()
        left.symlink_to("nowhere")
        self.refused(run, "seed 816012 was repeated", more=self.rerun(again))
        left.unlink()
        other = self.dir / "other"  # the same in a second rerun folder
        (other / name(816012)).parent.mkdir(parents=True)
        (other / name(816012)).write_text("did not pass")
        (other / "products.sha256").write_text("")
        self.refused(run, "seed 816012 was repeated", more=self.rerun(again, other))

    def test_code_list_in_a_rerun_folder(self):
        run, (again,) = self.crashed(816012)
        (again / "code.sha256").write_text("other\n")
        self.refused(run, "code.sha256 in the rerun folder", more=self.rerun(again))

    def test_other_paths_in_two_lists(self):
        run, (again,) = self.crashed(816012)
        for f in (run, again):
            self.relist(f, f"{'1' * 64}  {TILT}\n")
        self.result(run, more=self.rerun(again))
        self.relist(again, f"{'0' * 64}  {TILT}\n")
        shutil.rmtree(self.out)
        self.refused(run, "two different sha256s", TILT, more=self.rerun(again))

    def test_run_dir_and_passed_only_once(self):
        listed = str(self.base / "products.sha256")
        self.refused(self.base, "exactly once", more=["--passed", listed])
        self.refused(self.base, "exactly once", more=["--run-dir", str(self.base)])

    # ---- the 135 MeV check

    def test_135_passes(self):
        values = rn.check_135(FD.read_bytes())
        self.assertEqual([f"{v:.{d}f}" for v, d in zip(values.values(), (2, 3, 3))], ["2.10", "0.019", "0.036"])

    def test_135_changed(self):
        def largest(e, key):
            t = [abs(b / s) for b, s in zip(e["bias"], e["noise_sigma"])]
            return (t if key == "bias" else e["noise_sigma"]).index(max(t if key == "bias" else e["noise_sigma"]))

        def bias(d, e):
            e["bias"][largest(e, "bias")] *= 1.01

        def big(d, e):
            e["noise_sigma"][largest(e, "noise_sigma")] *= 1.05

        def small(d, e):
            e["noise_sigma"][e["noise_sigma"].index(min(e["noise_sigma"]))] *= 0.9

        def count(d, e):
            e["n_experiments"] = 39

        def order(d, e):
            d["cells"].reverse()

        def nan(d, e):
            e["bias"][0] = math.nan

        def renamed(d, e):
            e["name"] = "other"
        for change in (bias, big, small, count, order, nan, renamed):
            with self.subTest(change.__name__):
                d = json.loads(FD.read_text())
                change(d, next(e for e in d["truths"] if e["name"] == "nominal"))
                path = self.dir / "fd.json"
                path.write_text(json.dumps(d))
                del OPENED[:]
                with self.pinned("fd_f0_readout.json", path, sha(path)):
                    self.refused(self.base, "135 MeV check", "fd_f0_readout.json")
                self.assertFalse([p for p in OPENED if p.endswith(".npz")])

    def test_135_uses_the_verdict_function(self):
        with mock.patch.object(rn, "verdict", return_value=("misses", [0])):
            self.refused(self.base, "135 MeV check, the verdict")


if __name__ == "__main__":
    unittest.main()
