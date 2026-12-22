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
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_nominal as rn  # noqa: E402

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
    fine = rn.s1_assemble.s1.FINE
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

    def run_it(self, run, *lists, out=None):
        argv = ["--run-dir", str(run), "--out", str(out or self.out)]
        for p in lists or (run / "products.sha256",):
            argv += ["--passed", str(p)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = rn.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def result(self, run, *lists, out=None):
        code, text, err = self.run_it(run, *lists, out=out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(text, ((out or self.out) / "result.txt").read_text())
        return json.loads(((out or self.out) / "result.json").read_text()), text

    def refused(self, run, *words, lists=()):
        before = sorted(p.name for p in self.dir.iterdir())
        code, text, err = self.run_it(run, *lists)
        self.assertEqual((code, text), (2, ""), err)
        self.assertRegex(err, r"\AREFUSED: [^\n]+\n\Z")
        self.assertNotRegex(err, r"\d\.\d|\de[-+]\d|\bnan\b|\binf\b|mean|meets|misses")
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
        self.refused(run, "not in a --passed list", name(816039), lists=[short])
        wrong.write_text("".join(["0" * 64 + lines[0][64:]] + lines[1:]))
        self.refused(run, "not the listed one", name(816000), lists=[wrong])
        form.write_text("".join(lines) + "no digest\n")
        self.refused(run, "form", lists=[form])
        self.refused(run, "absent", lists=[self.dir / "absent"])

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

    def test_import_fails(self):
        with mock.patch.dict(sys.modules, {"s5c_unfold": None}):
            sys.modules.pop("s5c_pseudo", None)
            self.refused(self.base, "s5c_pseudo.py")

    # ---- other files, and two lists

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

    def test_two_lists(self):
        run, second = self.copy(), self.dir / "second"
        first = run / "products.sha256"
        lines = first.read_text().splitlines(True)
        second.write_text(lines[12])
        first.unlink()
        first.write_text("".join(lines[:12] + lines[13:]))
        self.refused(run, "not in a --passed list", name(816012))
        res, _ = self.result(run, first, second)
        self.assertEqual([x["sha256"] for x in res["inputs_sha256"]["passed_lists"]], [sha(first), sha(second)])
        self.result(run, first, second, first, out=self.dir / "repeated")
        shutil.rmtree(self.out)
        second.write_text(lines[12] + "0" * 64 + lines[0][64:])
        self.refused(run, "two different sha256s", name(816000), lists=[first, second])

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
