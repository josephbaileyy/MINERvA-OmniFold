#!/usr/bin/env python3
"""Tests of read_grades.py on made-up products, covariances, shifts and ADDED-LINES.md. No real file of this study."""
import contextlib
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

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small matrices: more threads only cost time
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import read_grades as rg  # noqa: E402  (first: it loads read_nominal from the bytes it has checked)
import test_read_nominal as tn  # noqa: E402  (its helpers only)

rn, HASHED = rg.rn, {}
TILT = [f"out/closure/q3/q3_given_eavail_w_a0.3_s{s}.npz" for s in range(817000, 817020)]
NOMINAL = [f"out/closure/nominal/nominal_a0_s{s}.npz" for s in range(816000, 816040)]
FIRST = {"mnvtune_v1": 2170000, "genie_cv": 2170100, "genie_mec": 2170200, "nuwro_cv": 2170300, "gibuu_cv": 2170400}
RATIO = {"mnvtune_v1": "17b443bd47da7fd952a80e00b83cf084b6b280440fcd5203aa50e39241faf747",
         "genie_cv": "b4de0fe12c5dbf3c49a366f777ec0ff9635035a5919af6c6991efddbc9bf8cc7",
         "genie_mec": "2da75e88cf34bed93771404bb6e4e02c71ec107fd40d75875e4a76725c3e54a9",
         "nuwro_cv": "b9071fcb9fde46c55debd2aec0a568ab83cd741885a877719e601004268f354d",
         "gibuu_cv": "b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee"}
# truth: [(left out, does it have a verdict)], the table of Part 5.5
TABLE = {"nominal": [(None, True)], "tilt": [(None, True), ("nuwro", False)], "mnvtune_v1": [(None, True)],
         "genie_cv": [(None, True), ("genie_mec", False)], "genie_mec": [("genie_mec", True), (None, False)],
         "nuwro_cv": [("nuwro", True), (None, False)], "gibuu_cv": [("gibuu", True), (None, False)]}
VERTICES = ["genie_mec", "nuwro", "gibuu"]
TOTAL = "C_total_plus_C_resp_plus_C_PL5D"
FORBIDDEN = []  # paths that raise an error when they are opened


def sha(path):
    """The sha256, kept for a file that has not changed since."""
    s = os.stat(path)
    key = s.st_ino, s.st_size, s.st_mtime_ns
    if key not in HASHED:
        HASHED[key] = tn.sha(path)
    return HASHED[key]


def guard(event, args):
    if event == "open" and FORBIDDEN and any(str(args[0]).startswith(p) for p in FORBIDDEN):
        raise AssertionError("a forbidden file was opened")


sys.addaudithook(guard)


def pair(g, s):
    return f"run/pairs/{g}-half/pair_{g}_half_s{s}.npz"


PAIRS = [pair(g, s) for g, first in FIRST.items() for s in range(first, first + 16)]


def made_meta(path):
    seed = int(path.rpartition("_s")[2].removesuffix(".npz"))
    base = tn.made_meta(seed)
    if path.startswith("out/"):
        return dict(base, truth="q3_given_eavail_w", amplitude=0.3) if "q3" in path else base
    g = path.split("/")[2].removesuffix("-half")
    return {"schema": "s5p-null-experiment/1", "hypothesis": {"path": "x.json", "label": g, "sha256": RATIO[g]},
            "alternative": None, "nuisance_draw": None, "config": "R", "capacity": None, "iters": 5,
            "development": {"expectation": True, "mc_fraction": "half"}, "joint139": {"anything": 1},
            "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": 42} for _ in range(3)],
            **{k: base[k] for k in ("pseudo_seed", "split_key", "input_npz_sha256", "bkg_dump_sha256")},
            "code_sha256": dict(base["code_sha256"], **{"s5p_nullexp.py": "7" * 64})}


def truth_of(path):
    return path.split("/")[2].removesuffix("-half") if path.startswith("run/") else "tilt" if "q3" in path else "nominal"


def made_covariance():
    """Matrices relative to f. Each generator's shift is large in two cells of its own."""
    rng = np.random.default_rng(5)
    S = rng.normal(0.0, 0.004, (3, 16))
    for v in range(3):
        S[v, 2 * v:2 * v + 2] = 0.1307345, -0.1212789
    size = 0.04 * rng.uniform(0.9, 1.1, 16)
    Ce = np.outer(size, size) * (0.5 * np.eye(16) + 0.5)
    small = [rng.normal(0.0, 0.002, (20, 16)) for _ in range(2)]
    wide = rng.normal(0.0, 0.002, (20, 16))
    return {"f": rng.uniform(1.0, 9.0, 16) * 1e-39, "C_e": Ce, "C_resp": small[0].T @ small[0], "C_PL5D": small[1].T @ small[1],
            "DeltaC_e": 0.8 * np.diag(size ** 2) + wide.T @ wide, "S": S}


def total(c, term=False):
    out = c["C_e"] + c["S"].T @ c["S"] + c["C_resp"] + c["C_PL5D"]
    return out + c["DeltaC_e"] if term else out


class Base(unittest.TestCase):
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
        fine = tn.fine_cells()
        cls.index, cls.volume = np.array([c for c, _ in fine]), np.array([v for _, v in fine])
        rng = np.random.default_rng(3)
        cls.true = {p: rng.uniform(1.0, 2.0, len(fine)) * 1e-42 for p in NOMINAL + TILT + PAIRS}
        cls.noise = {p: rng.normal(0.0, 0.002, 16) for p in cls.true}
        for truth in TABLE:  # the noise doesn't move the mean
            same = [p for p in cls.true if truth_of(p) == truth]
            mean = np.mean([cls.noise[p] for p in same], axis=0)
            cls.noise |= {p: cls.noise[p] - mean for p in same}
        cls.cov = made_covariance()
        cls.base = {"prior-tilt": cls.top / "run", "generators": cls.top / "half"}
        for path in cls.true:
            cls.save(cls.base["generators" if path in PAIRS else "prior-tilt"], path)
        shutil.copy(rn.ROOT / rn.PINNED["tasks-139.tsv"][0], cls.base["prior-tilt"])

    @classmethod
    def unfolded(cls, path, bias=0.0):
        factors = 1 + cls.noise[path] + bias
        return cls.true[path] * np.where(cls.index >= 0, factors[cls.index], 1.0)

    @classmethod
    def save(cls, folder, path, bias=0.0, meta=None, x=None, t=None, **arrays):
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).unlink(missing_ok=True)  # the copies are hard links
        if path.startswith("out/"):
            arrays = {"shape": np.array(tn.SHAPE), **arrays}  # s5p_nullexp.py writes no shape
        with open(folder / path, "wb") as f:
            np.savez(f, xsec_flat=cls.unfolded(path, bias) if x is None else x,
                     xtrue_flat=cls.true[path] if t is None else t, meta=json.dumps(meta or made_meta(path)), **arrays)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.top)
        self.addCleanup(tmp.cleanup)
        self.addCleanup(FORBIDDEN.clear)
        self.dir = Path(tmp.name)
        self.out, self.added, self.count = self.dir / "result", self.dir / "ADDED-LINES.md", 0
        self.files = self.save_covariance()
        patch = mock.patch.object(rg, "ADDED_LINES", self.added)
        patch.start()
        self.addCleanup(patch.stop)

    # ---- helpers

    def save_covariance(self, c=None, vertices=VERTICES, without=None, with_=None):
        """F1, F2 and F3 of the relative matrices c. without and with_: absolute arrays put in their place."""
        c, self.count = c or self.cov, self.count + 1
        folder = self.dir / f"cov{self.count}"
        folder.mkdir()
        ff = np.outer(c["f"], c["f"])
        first = {"f": c["f"], TOTAL: total(c) * ff, "C_resp": c["C_resp"] * ff, "C_PL5D": c["C_PL5D"] * ff}
        second = {"f": c["f"], "C_e": c["C_e"] * ff, "DeltaC_e": c["DeltaC_e"] * ff,
                  TOTAL + "_plus_DeltaC_e": total(c, True) * ff}
        np.savez(folder / "f1.npz", **dict(first, C_total=np.zeros(3), **(without or {})))
        np.savez(folder / "f2.npz", **dict(second, C_total=np.zeros(3), **(with_ or {})))
        (folder / "f3.json").write_text(json.dumps({"S": c["S"].tolist(), "vertices": vertices}))
        return [folder / "f1.npz", folder / "f2.npz", folder / "f3.json"]

    def copy(self, read, change=None):
        """A copy of the base folder of this read, with a biased mean for the truths in change."""
        self.count += 1
        folder = self.dir / f"copy{self.count}"
        shutil.copytree(self.base[read], folder, copy_function=os.link)
        for path in self.true:
            if truth_of(path) in (change or {}):
                self.save(folder, path, change[truth_of(path)])
        return folder

    def make_list(self, folder, paths):
        self.count += 1
        out = self.dir / f"list{self.count}"
        out.write_text("".join(f"{sha(folder / p) if (folder / p).is_file() else '0' * 64}  {p}\n" for p in paths))
        return out

    def line(self, read, files, listed):
        out = "GRADE-PRIOR-TILT" if read == "prior-tilt" else "GRADE-GENERATORS"
        out += " BOUND 2026-12-31 " + " ".join(f"{n} {sha(f)}" for n, f in zip(("without", "with", "shifts"), files))
        return out + (f" files {sha(listed)}" if read == "generators" else "")

    def run_it(self, read, folder=None, files=None, listed=None, added=None, more=(), out=None):
        folder, files = folder or self.base[read], files or self.files
        listed = listed or self.make_list(folder, PAIRS if read == "generators" else NOMINAL + TILT)
        if added is None:
            self.added.write_text("# Added lines\n\n" + self.line(read, files, listed) + "\n")
        names = ("--half-dir", "--files") if read == "generators" else ("--run-dir", "--passed")
        self.argv = [read, *(str(x) for y in zip((*names, "--without", "--with", "--shifts", "--out"),
                                                 (folder, listed, *files, out or self.out)) for x in y), *more]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), warnings.catch_warnings():
            warnings.simplefilter("always")
            code = rg.main(self.argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def result(self, read, folder=None, **more):
        out = more.setdefault("out", self.out)
        code, text, err = self.run_it(read, folder, **more)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(text, (out / "result.txt").read_text())
        res = json.loads((out / "result.json").read_text())
        shutil.rmtree(out)
        return res, text

    def refused(self, read, *words, **more):
        code, text, err = self.run_it(read, **more)
        self.assertEqual((code, text), (2, ""), err)
        self.assertRegex(err, r"\AREFUSED: [^\n]+\n\Z")
        self.assertNotIn("unexpected", err)
        self.assertNotRegex(err.replace("_a0.3_", "").replace("139.57 MeV", ""), r"\d\.\d|\de[-+]\d|\bnan\b|\binf\b|within|exceeds")
        for w in words:
            self.assertIn(w, err)
        self.assertFalse(self.out.exists())
        self.assertFalse([p for p in self.dir.iterdir() if "partial" in p.name])

    def refused_file(self, path, *words, **changes):
        """One file replaced, and listed with its new sha256."""
        read = "generators" if path in PAIRS else "prior-tilt"
        folder = self.copy(read)
        self.save(folder, path, **changes)
        self.refused(read, path, *words, folder=folder)

    def refused_meta(self, path, *words, drop=(), **changes):
        self.refused_file(path, *words, meta={k: v for k, v in dict(made_meta(path), **changes).items() if k not in drop})

    @staticmethod
    def grades(res, truth):
        entry, = [x for x in res["truths"] if x["name"] == truth]
        return {(g["matrix"], g["left_out"]): g for g in entry["grades"]}

    def sigma(self, truth, term=False, left=None):
        """The error bar of each cell: the covariance and the mean's own noise."""
        noise = np.array([self.noise[p] for p in self.true if truth_of(p) == truth])
        C = total(self.cov, term) + np.cov(noise, rowvar=False) / len(noise)
        if left:
            C = C - np.outer(*[self.cov["S"][VERTICES.index(left)]] * 2)
        return np.sqrt(np.diag(C)), C


class Numbers(Base):
    def slow(self, folder, truth, matrix, left):
        """Another route: numpy.linalg.inv and plain loops."""
        r = []
        for p in [p for p in self.true if truth_of(p) == truth]:
            with np.load(folder / p) as z:
                up, down = (np.bincount(self.index + 1, z[k] * self.volume)[1:] for k in ("xsec_flat", "xtrue_flat"))
            r.append([a / b - 1 for a, b in zip(up.tolist(), down.tolist())])
        B, c = len(r), self.cov
        mean = [math.fsum(col) / B for col in zip(*r)]
        M = np.zeros((16, 16))
        for i in range(16):
            for j in range(16):
                M[i, j] = math.fsum((x[i] - mean[i]) * (x[j] - mean[j]) for x in r) / (B - 1) / B
        error = [math.sqrt(M[i, i]) for i in range(16)]
        for i in range(16):
            for j in range(16):
                M[i, j] += sum(c[k][i, j] for k in ("C_e", "C_resp", "C_PL5D") + (("DeltaC_e",) if matrix == "with" else ()))
                M[i, j] += sum(c["S"][v, i] * c["S"][v, j] for v in range(3) if VERTICES[v] != left)
        inverse = np.linalg.inv(M)
        chi2 = sum(mean[i] * inverse[i, j] * mean[j] for i in range(16) for j in range(16))
        p = math.exp(-chi2 / 2) * sum((chi2 / 2) ** k / math.factorial(k) for k in range(8))
        return mean, error, [mean[i] / math.sqrt(M[i, i]) for i in range(16)], chi2, p

    def test_every_row_by_another_route(self):
        rng = np.random.default_rng(8)
        seen = []
        for read in self.base:
            truths = [t for t in TABLE if (t in FIRST) == (read == "generators")]
            folder = self.copy(read, {t: 0.05 * rng.normal(size=16) for t in truths})
            res, text = self.result(read, folder)
            self.assertEqual([x["name"] for x in res["truths"]], truths)
            exceed = {"without": 0, "with": 0}
            for entry in res["truths"]:
                truth = entry["name"]
                self.assertEqual(entry["B"], {"nominal": 40, "tilt": 20}.get(truth, 16))
                rows = [(m, left, trigger) for left, trigger in TABLE[truth] for m in ("without", "with")]
                self.assertEqual([(g["matrix"], g["left_out"], "verdict" in g) for g in entry["grades"]], rows)
                for g, (m, left, trigger) in zip(entry["grades"], rows):
                    seen.append((truth, m, left))
                    mean, error, z, chi2, p = self.slow(folder, truth, m, left)
                    for key, want in (("mean", mean), ("standard_error", error), ("t", [a / b for a, b in zip(mean, error)])):
                        got = [c[key] for c in entry["cells"]]
                        self.assertLess(max(abs(a / b - 1) for a, b in zip(got, want)), 1e-10)
                    self.assertLess(max(abs(a / b - 1) for a, b in zip([*g["z"], g["chi2"]], [*z, chi2])), 1e-10)
                    self.assertAlmostEqual(g["probability"], p, delta=1e-10)
                    cells = [f"R{c:02d}" for c in range(16) if abs(z[c]) > 2]
                    self.assertEqual((g["cells_abs_z_above_2"], g["probability_below_0.01"], g["ndf"]), (cells, p < 0.01, 16))
                    self.assertEqual(g["kind"], ("test" if m == "without" else "beside") if trigger else "no trigger")
                    if trigger:
                        self.assertEqual(g["verdict"], "exceeds" if cells or p < 0.01 else "within")
                        exceed[m] += g["verdict"] == "exceeds"
                    self.assertIn(f"chi2 = {chi2:.2f}, probability = {rg.p_text(p)}", text)
            self.assertEqual(res["counts"], {m: {"graded": len(truths), "exceed": n} for m, n in exceed.items()})
        self.assertEqual(len(seen), 2 * sum(map(len, TABLE.values())))

    def test_no_bias(self):
        for read in self.base:
            res, text = self.result(read)
            for entry in res["truths"]:
                for g in entry["grades"]:
                    self.assertEqual((g["cells_abs_z_above_2"], g["probability_below_0.01"]), ([], False))
                    self.assertEqual(g.get("verdict", "within"), "within")
            self.assertNotIn("exceeds", text)
            self.assertEqual({n["exceed"] for n in res["counts"].values()}, {0})

    def test_bias_in_each_cell(self):
        """Each of the sixteen cells in turn. One read takes a cell for each of its truths, so that five reads do."""
        cells = list(range(16)) + [0, 5, 10, 15, 6, 9]
        for k in range(5):
            read = "generators" if k < 4 else "prior-tilt"
            truths = [t for t in TABLE if (t in FIRST) == (read == "generators")]
            planted = {t: cells.pop(0) for t in truths}
            bias = {t: (-1) ** c * 3 * self.sigma(t, True, TABLE[t][0][0])[0] * (np.arange(16) == c) for t, c in planted.items()}
            res, _ = self.result(read, self.copy(read, bias))
            for entry in res["truths"]:
                for g in entry["grades"]:
                    if "verdict" in g:
                        self.assertEqual((g["cells_abs_z_above_2"], g["verdict"]), ([f"R{planted[entry['name']]:02d}"], "exceeds"))
            self.assertEqual(res["counts"], {m: {"graded": len(truths), "exceed": len(truths)} for m in ("without", "with")})
        self.assertEqual(cells, [])

    def test_joint_bias(self):
        sigma, C = self.sigma("tilt")
        low = np.linalg.eigh(C / np.outer(sigma, sigma))[1][:, 0] * sigma
        res, _ = self.result("prior-tilt", self.copy("prior-tilt", {"tilt": 1.8 * low / max(abs(low / sigma))}))
        g = self.grades(res, "tilt")["without", None]
        self.assertEqual((g["cells_abs_z_above_2"], g["probability_below_0.01"], g["verdict"]), ([], True, "exceeds"))
        self.assertLess(max(map(abs, g["z"])), 1.9)

    def test_limits(self):
        z = [0.0] * 16
        for x in (2.0, -2.0):
            z[7] = x
            self.assertEqual(rg.decide(z, 0.5), ("within", [], False))
            z[7] = math.nextafter(x, 2 * x)
            self.assertEqual(rg.decide(z, 0.5), ("exceeds", ["R07"], False))
        self.assertEqual(rg.decide([0.0] * 16, 0.01), ("within", [], False))
        self.assertEqual(rg.decide([0.0] * 16, math.nextafter(0.01, 0)), ("exceeds", [], True))
        for bad in ([math.nan] * 16, [math.inf] * 16, [0.0] * 15):
            with self.assertRaises(rn.Refusal):
                rg.decide(bad, 0.5)
        with self.assertRaises(rn.Refusal):
            rg.decide([0.0] * 16, math.nan)

    def test_rounded_numbers_agree_with_the_verdict(self):
        self.assertEqual([rg.z_text(x) for x in (2.0, -2.0, 1.9999, 2.0004, -2.0004, 2.01)],
                         ["2.00", "-2.00", "2.00", "2.0004", "-2.0004", "2.01"])
        self.assertGreater(float(rg.z_text(math.nextafter(2.0, 3))), 2)
        self.assertEqual([rg.p_text(x) for x in (0.01, 0.0100001, 0.00999, 0.13, 6.44e-6, 1.0)],
                         ["0.010", "0.010", "0.00999", "0.13", "6.4e-06", "1.0"])
        self.assertLess(float(rg.p_text(math.nextafter(0.01, 0))), 0.01)

    def test_bias_along_a_generators_shift(self):
        for v, truth in zip(VERTICES, ("genie_mec", "nuwro_cv", "gibuu_cv")):
            with self.subTest(v):
                shift = self.cov["S"][VERTICES.index(v)]
                res, _ = self.result("generators", self.copy("generators", {t: shift for t in FIRST}))
                for entry in res["truths"]:
                    for g in entry["grades"]:
                        exceeds = bool(g["cells_abs_z_above_2"]) or g["probability_below_0.01"]
                        self.assertEqual(exceeds, g["left_out"] == v, (entry["name"], g["matrix"], g["left_out"]))
                self.assertEqual(self.grades(res, truth)["without", v]["verdict"], "exceeds")
                self.assertNotIn("verdict", self.grades(res, truth)["without", None])

    def test_exceeds_only_without_the_term(self):
        cell = np.arange(16) == 12
        bias = 2.2 * self.sigma("tilt")[0] * cell
        self.assertLess(max(bias / self.sigma("tilt", term=True)[0]), 1.9)
        res, text = self.result("prior-tilt", self.copy("prior-tilt", {"tilt": bias}))
        g = self.grades(res, "tilt")
        self.assertEqual([g[m, None]["verdict"] for m in ("without", "with")], ["exceeds", "within"])
        self.assertEqual(res["counts"], {"without": {"graded": 2, "exceed": 1}, "with": {"graded": 2, "exceed": 0}})
        self.assertIn("without: 2 truths graded, 1 exceed\nwith: 2 truths graded, 0 exceed\n", text)

    def test_impossible_case(self):
        a = {"chi2": 5.0, "z": [1.5, -1.5] + [0.0] * 14}

        def changed(chi2=5.0, **z):
            return {"chi2": chi2, "z": [z.get(f"z{i}", x) for i, x in enumerate(a["z"])]}
        for fine in (changed(), changed(4.0), changed(5 * (1 + 5e-10)), changed(z1=-1.5 * (1 + 5e-10)), changed(z0=-1.0)):
            rg.compare(a, fine, "tilt")
        for bad in (changed(5 * (1 + 2e-9)), changed(z0=1.5 * (1 + 2e-9)), changed(z0=-1.6), changed(z1=-1.6), changed(z15=1e-9)):
            with self.assertRaises(rn.Refusal) as e:
                rg.compare(a, bad, "tilt")
            self.assertIn("fault, goes to the director", str(e.exception))
            self.assertNotRegex(str(e.exception), r"\d")
        # in the program: the two matrices exchanged after the checks of the files
        real = rg.covariance

        def exchanged(files):
            cov = real(files)
            return cov if files["without"][0] == "cpl_block.npz" else dict(cov, without=cov["with"], **{"with": cov["without"]})
        with mock.patch.object(rg, "covariance", exchanged):
            for read in self.base:
                self.refused(read, "fault, goes to the director")

    def test_no_trigger_grades_are_compared_too(self):
        def one(fd, b, N, cov, matrix, left, trigger, truth):
            return {"chi2": 2.0 if (matrix, trigger) == ("with", False) else 1.0, "z": [0.0] * 16}
        with mock.patch.object(rg, "grade_one", one), self.assertRaisesRegex(rn.Refusal, "fault"):
            rg.grade_truth(None, None, None, None, (None, "nuwro"), "tilt")


class Permission(Base):
    def forbid(self, *more):
        FORBIDDEN[:] = [str(p) for p in (*self.base.values(), *more)]

    def test_lines(self):
        matrices = [rn.ROOT / p for p, _ in rg.PINNED_135.values()]
        for read, other in (("prior-tilt", "generators"), ("generators", "prior-tilt")):
            listed = self.make_list(self.base[read], PAIRS if read == "generators" else NOMINAL + TILT)
            good, wrong = self.line(read, self.files, listed), self.line(other, self.files, listed)
            one = "for GRADE", "ADDED-LINES.md"
            cases = {"": ("no line", *one), "# text\n": ("no line", *one), wrong: ("no line", *one),
                     good + "\n" + good: ("more than one", *one), good + "\n" + good[:30]: ("more than one", *one)}
            cases |= {front + good: ("no line", *one) for front in (" ", "- ", "> ", "`", "\t", "text\x0b", "text\r")}
            cases |= {bad: ("form", *one) for bad in (
                good + " ", good + "\r", good + " more", good.replace(" BOUND", ""), good.replace("BOUND", "DRAFT"),
                good.replace("2026-12-31", "2026-02-30"), good.replace("2026-12-31", "31-12-2026"), good[:-1],
                good.replace(" with ", " and "), good.replace("without", "WITHOUT"), good.replace("  ", " ").replace(" ", "  "),
                good.removesuffix(good[-71:]), wrong.replace(wrong.split()[0], good.split()[0]))}
            for text, words in cases.items():
                with self.subTest(read=read, text=text[:60]):
                    self.added.write_text(text + "\n", newline="")
                    self.forbid(*self.files, *matrices)
                    self.refused(read, *words, listed=listed, added=True)
                    FORBIDDEN.clear()
            self.added.unlink()
            self.forbid(*self.files, *matrices)
            self.refused(read, "cannot be read", "ADDED-LINES.md", listed=listed, added=True)
            FORBIDDEN.clear()
            self.added.write_text("text that names " + good + "\n" + good + "\n")  # one line starts with the word
            self.assertEqual(self.run_it(read, listed=listed, added=True)[0], 0)
            shutil.rmtree(self.out)

    def test_wrong_sha256(self):
        """A file must be read to be hashed. What comes after it stays closed, and nothing in it is used."""
        for read in self.base:
            listed = self.make_list(self.base[read], PAIRS if read == "generators" else NOMINAL + TILT)
            good = self.line(read, self.files, listed)
            for i, name in enumerate(("without", "with", "shifts") + (("files",) if read == "generators" else ())):
                with self.subTest(read=read, name=name):
                    self.added.write_text(re.sub(f" {name} .{{64}}", f" {name} {'0' * 64}", good) + "\n")
                    self.forbid(*(self.files if name == "files" else self.files[i + 1:]))
                    with mock.patch.object(rg, "covariance", wraps=rg.covariance) as used:
                        self.refused(read, "sha256 is not the one in ADDED-LINES.md", f"--{name} ", listed=listed, added=True)
                    self.assertEqual(used.call_count, 0 if name == "files" else 1)  # the 135 MeV check only
                    FORBIDDEN.clear()

    def test_the_guard_works(self):
        self.forbid()
        with self.assertRaises(AssertionError):
            open(self.base["prior-tilt"] / TILT[0], "rb")


class Products(Base):
    def test_missing_file(self):
        for read, path in (("prior-tilt", TILT[19]), ("prior-tilt", NOMINAL[0]), ("generators", PAIRS[0]), ("generators", PAIRS[79])):
            folder = self.copy(read)
            listed = self.make_list(folder, PAIRS if read == "generators" else NOMINAL + TILT)
            (folder / path).rename(self.dir / "real.npz")
            self.refused(read, "missing", path, folder=folder, listed=listed)
            (folder / path).symlink_to(self.dir / "real.npz")
            self.refused(read, "symbolic link", path, folder=folder, listed=listed)
        self.refused("prior-tilt", "not in any list", TILT[3], listed=self.make_list(self.base["prior-tilt"], NOMINAL + TILT[:3] + TILT[4:]))

    def test_list_of_the_generators(self):
        folder = self.copy("generators")
        more = pair("gibuu_cv", 2170416)
        shutil.copy(folder / PAIRS[79], folder / more)
        for paths in (PAIRS[1:], PAIRS + [more], PAIRS[1:] + [more], PAIRS + PAIRS[:1], PAIRS + TILT[:1]):
            self.refused("generators", "exactly the 80 files", folder=folder, listed=self.make_list(folder, paths))

    def test_wrong_listed_sha256(self):
        for read, path in (("prior-tilt", TILT[4]), ("generators", PAIRS[40])):
            folder = self.copy(read)
            listed = self.make_list(folder, PAIRS if read == "generators" else NOMINAL + TILT)
            self.save(folder, path, 0.1)
            self.refused(read, "not the listed one", path, folder=folder, listed=listed)

    def test_meta_of_the_tilt(self):
        path = TILT[0]
        for key, value in {"input_npz_sha256": tn.NPZ_135, "bkg_dump_sha256": "0" * 64, "truth": "nominal", "amplitude": 0.0,
                           "schema": "s5n-unfold/2", "bkg_mode": "purity", "config": "R", "estimator_seed": 45, "threads": 16,
                           "iters": 4, "no_background": True, "prior_matches_truth": True, "permute_seed": 1,
                           "eavail_ratio_sha256": "0" * 64, "pseudo_seed": 817001, "split_key": 1}.items():
            with self.subTest(key):
                self.refused_meta(path, f"meta {key}:", **{key: value})
        self.refused_meta(NOMINAL[7], "meta input_npz_sha256:", input_npz_sha256=tn.NPZ_135)

    def test_meta_of_the_generators(self):
        path = pair("mnvtune_v1", 2170005)
        half = {"expectation": True, "mc_fraction": "half"}
        for key, *values in (("schema", "s5n-unfold/1"), ("alternative", {"sha256": "0" * 64}), ("nuisance_draw", {"flux": 3}, {}),
                             ("config", "B0"), ("capacity", [100, 8]), ("iters", 4, 5.0), ("pseudo_seed", 2170006), ("split_key", 1),
                             ("input_npz_sha256", tn.NPZ_135), ("bkg_dump_sha256", "0" * 64),
                             ("development", dict(half, mc_fraction="quarter"), dict(half, expectation=False), dict(half, expectation=1),
                              dict(half, other=None), {"expectation": True}, None),
                             ("hypothesis", {"sha256": RATIO["gibuu_cv"]}, {}, None, RATIO["mnvtune_v1"])):
            for value in values:
                with self.subTest(key=key, value=value):
                    self.refused_meta(path, f"meta {key}", **{key: value})
            self.refused_meta(path, f"meta {key}", drop=[key])

    def test_code(self):
        for path in (TILT[19], PAIRS[79]):
            code = made_meta(path)["code_sha256"]
            self.refused_meta(path, "candidate", code_sha256=dict(code, candidate="B0"))
            self.refused_meta(path, "candidate", drop=["code_sha256"])
            self.refused_meta(path, "differs", code_sha256={k: v for k, v in code.items() if k != "s5e_deform.py"})
        self.refused_meta(TILT[19], "code.sha256", code_sha256=dict(made_meta(TILT[0])["code_sha256"], **{"s5n_pseudo.py": "0" * 64}))
        self.refused_meta(PAIRS[79], "differs", code_sha256=dict(code, **{"s5p_nullexp.py": "0" * 64}))
        for bad in ({}, None, {"n_estimators": 400, "num_leaves": 32}, {"n_estimators": 400.0, "num_leaves": 31}):
            self.refused_meta(PAIRS[79], "candidate_refine_override", code_sha256=dict(code, candidate_refine_override=bad))

    def test_estimator_params(self):
        for path in (PAIRS[1], PAIRS[79]):
            other = made_meta(path)["estimator_params"]
            other[2]["random_state"] = 43
            self.refused_meta(path, "meta estimator_params differs", estimator_params=other)
            self.refused_meta(path, "meta estimator_params is missing", drop=["estimator_params"])
        self.refused_meta(PAIRS[0], "meta estimator_params is missing", drop=["estimator_params"])

    def test_swapped_seeds(self):
        for read, a, b in (("prior-tilt", TILT[2], TILT[3]), ("generators", PAIRS[18], PAIRS[19])):
            folder = self.copy(read)
            (folder / a).rename(folder / "a")
            (folder / b).rename(folder / a)
            (folder / "a").rename(folder / b)
            self.refused(read, "meta pseudo_seed", a, folder=folder)

    def test_arrays(self):
        for path in (TILT[5], PAIRS[50]):
            for key, good in (("x", self.unfolded(path)), ("t", self.true[path])):
                bad = good.copy()
                bad[-1] = math.nan
                self.refused_file(path, "not finite", **{key: bad})
                self.refused_file(path, "65,856", **{key: good[:-1]})
            self.refused_file(path, "shape", shape=np.array([16, 14, 7, 7, 6]))
            self.refused_file(path, "true cell value is not positive", t=self.true[path] * np.where(self.index == 6, -1.0, 1.0))
            folder = self.copy("generators" if path in PAIRS else "prior-tilt")
            (folder / path).unlink()
            (folder / path).write_text("not an npz")
            self.refused("generators" if path in PAIRS else "prior-tilt", "cannot be read", path, folder=folder)
        folder = self.copy("generators")  # a shape that is right is accepted
        self.save(folder, PAIRS[50], shape=np.array(tn.SHAPE))
        self.assertEqual(self.run_it("generators", folder)[0], 0)

    def test_zero_spread_and_large_numbers(self):
        for read, paths, truth in (("prior-tilt", TILT, "tilt"), ("generators", PAIRS[32:48], "genie_mec")):
            folder, t = self.copy(read), self.true[paths[0]]
            for p in paths:
                self.save(folder, p, x=np.where(self.index == 4, 1.1 * t, t * self.unfolded(p) / self.true[p]), t=t)
            self.refused(read, "zero spread", truth, "R04", folder=folder)
            for p in paths:
                self.save(folder, p, x=self.unfolded(p) * 1e250)
            self.refused(read, "too large", truth, folder=folder)

    def test_equal_residuals_with_a_rounded_mean(self):
        """Their computed spread is tiny but not zero, because the mean is rounded."""
        fd = rg.load("fd_f0_regrade", rn.ND / "fd_f0_regrade.py", rg.FD_SHA)
        ones = np.ones((40, 16))
        value = next(v for v in np.linspace(1.1, 1.2, 1000) if fd.unweighted(v * ones / ones - 1.0)[1][0, 0] > 0)
        with self.assertRaisesRegex(rn.Refusal, "zero spread"):
            rg.grade_products(fd, {"nominal": (value * ones, ones)}, dict(self.cov, without=total(self.cov), **{"with": total(self.cov, True)}))

    def test_checks_come_before_the_first_residual(self):
        with mock.patch.object(rg, "grade_products", side_effect=AssertionError):
            self.refused_meta(TILT[19], "meta iters", iters=4)
            self.refused_meta(PAIRS[79], "meta iters", iters=4)

    def test_repeated_seed(self):
        folder, again = self.copy("prior-tilt"), self.dir / "again"
        whole, _ = self.result("prior-tilt", folder)
        (again / TILT[3]).parent.mkdir(parents=True)
        (folder / TILT[3]).rename(again / TILT[3])
        listed, second = self.make_list(folder, NOMINAL + TILT[:3] + TILT[4:]), self.make_list(again, TILT[3:4])
        rerun = ["--rerun", str(again), str(second)]
        res, text = self.result("prior-tilt", folder, listed=listed, more=rerun)
        self.assertEqual(res["truths"], whole["truths"])
        self.assertEqual(res["repeated_seeds"], [{"seed": 817003, "list": str(second)}])
        self.assertIn(f"repeated seeds: 817003 (from {second})", text)
        both = self.dir / "both"
        both.write_text(listed.read_text() + second.read_text())
        self.refused("prior-tilt", "in more than one list", folder=folder, listed=both, more=rerun)
        (folder / TILT[3]).write_text("left")
        self.refused("prior-tilt", "was repeated", folder=folder, listed=listed, more=rerun)
        self.refused("prior-tilt", "the same folder", folder=folder, listed=listed, more=["--rerun", str(folder), str(second)])

    def test_other_copies_in_the_run_folder(self):
        folder = self.copy("prior-tilt")
        (folder / "code.sha256").write_text("other\n")
        self.refused("prior-tilt", "code.sha256", "run folder", folder=folder)


class Covariance(Base):
    def refused_cov(self, *words, c=None, files=None, **more):
        files = files or self.save_covariance(dict(self.cov, **(c or {})), **more)
        FORBIDDEN[:] = map(str, self.base.values())
        try:
            read = list(self.base)[self.count % 2]  # the same code for both reads
            listed = self.dir / "any"
            listed.write_text("")
            self.refused(read, *words, files=files, listed=listed)
        finally:
            FORBIDDEN.clear()

    def test_f(self):
        for value in (0.0, -1e-39, math.nan, math.inf):
            f = self.cov["f"].copy()
            f[3] = value
            self.refused_cov("check 1", "--without", without={"f": f})
            self.refused_cov("check 1", "--with ", with_={"f": f})
        f = self.cov["f"].copy()
        f[15] = math.nextafter(f[15], 1)
        self.refused_cov("check 1", "not the same", with_={"f": f})

    def test_each_matrix(self):
        ff, c = np.outer(self.cov["f"], self.cov["f"]), self.cov
        all_ = {"without": {TOTAL: total(c), "C_resp": c["C_resp"], "C_PL5D": c["C_PL5D"]},
                "with_": {"C_e": c["C_e"], "DeltaC_e": c["DeltaC_e"], TOTAL + "_plus_DeltaC_e": total(c, True)}}
        for place, matrices in all_.items():
            for name, m in matrices.items():
                with self.subTest(name):
                    for change in (1e-11 * m.diagonal().max(), math.nan, math.inf):
                        bad = m.copy()
                        bad[2, 9] += change
                        self.refused_cov("check 2", name, **{place: {name: bad * ff}})
                    self.refused_cov("shape or type", **{place: {name: m[:15]}})
                    self.refused_cov("shape or type", **{place: {name: m.astype(complex)}})

    def test_difference(self):
        ff, bad = np.outer(self.cov["f"], self.cov["f"]), total(self.cov, True)
        bad[2, 9] += 1e-11 * bad.diagonal().max()
        bad[9, 2] = bad[2, 9]
        self.refused_cov("check 3", with_={TOTAL + "_plus_DeltaC_e": bad * ff})

    def test_shifts_of_another_covariance(self):
        other = dict(self.cov, S=self.cov["S"] * (1 + 1e-9))
        self.refused_cov("check 4", files=self.files[:2] + self.save_covariance(other)[2:])
        self.refused_cov("form of the shifts", vertices=["nuwro", "genie_mec", "gibuu"])
        for text in ("{", "[]", json.dumps({"S": [[0.0] * 16] * 2, "vertices": VERTICES}), json.dumps({"vertices": VERTICES}),
                     json.dumps({"S": [[math.nan] * 16] * 3, "vertices": VERTICES}), json.dumps({"S": self.cov["S"].tolist()})):
            path = self.dir / "bad.json"
            path.write_text(text)
            self.refused_cov("form of the shifts", files=self.files[:2] + [path])

    def test_negative_eigenvalue(self):
        values, vectors = np.linalg.eigh(self.cov["DeltaC_e"])
        for size in (1e-3, 1e-10):
            values[0] = -size * values[-1]
            bad = vectors * values @ vectors.T
            self.refused_cov("check 5", c={"DeltaC_e": (bad + bad.T) / 2})

    def test_term_of_low_rank(self):
        """Its zero eigenvalues are slightly negative by rounding, and that is allowed."""
        few = np.random.default_rng(6).normal(0.0, 0.02, (3, 16))
        files = self.save_covariance(dict(self.cov, DeltaC_e=few.T @ few))
        with np.load(files[1]) as z:
            values = np.linalg.eigvalsh(z["DeltaC_e"] / np.outer(z["f"], z["f"]))
        self.assertEqual(int((values > 1e-12 * values[-1]).sum()), 3)
        self.assertLess(values[0], 0)
        for read in self.base:
            self.result(read, files=files)

    def test_wrong_files(self):
        f1, f2, f3 = self.files
        self.refused_cov("a key is missing", files=[f2, f1, f3])
        self.refused_cov("cannot be read", files=[f1, f3, f3])

    def test_no_cholesky_factor(self):
        values, vectors = np.linalg.eigh(self.cov["C_e"])
        values[0] = -0.01
        bad = vectors * values @ vectors.T
        for read in self.base:
            self.refused(read, "no Cholesky factor", files=self.save_covariance(dict(self.cov, C_e=(bad + bad.T) / 2)))

    def test_135_matrix_is_refused(self):
        old = [rn.ROOT / p for p, _ in rg.PINNED_135.values()]
        self.refused_cov("a 135 MeV matrix", "--without", files=old)
        self.refused_cov("a 135 MeV matrix", "--with", files=[self.files[0], old[1], self.files[2]])


class Check135(Base):
    READOUT = rn.ROOT / rn.PINNED["fd_f0_readout.json"][0]

    def test_passes(self):
        res, text = self.result("prior-tilt")
        self.assertEqual(list(res["check_135"]), [f"{t}, {m}" for t in ("q3", "nominal", "A7_gibuu") for m in ("without", "with")])
        self.assertEqual([f"{res['check_135'][f'q3, {m}']['largest_abs_z']:.3f}" for m in ("without", "with")], ["1.553", "1.484"])
        self.assertIn("q3, without, left out: nothing: largest |z| 1.553", text)

    def refused_135(self, pins, name, path, *words):
        FORBIDDEN[:] = map(str, (*self.base.values(), *self.files))
        listed, line = self.dir / "any", "GRADE-PRIOR-TILT BOUND 2026-12-31 without {0} with {0} shifts {0}\n".format("0" * 64)
        listed.write_text("")
        self.added.write_text(line)
        try:
            with mock.patch.dict(pins, {name: (str(path), sha(path))}):
                self.refused("prior-tilt", *words, listed=listed, added=True)
        finally:
            FORBIDDEN.clear()

    def test_changed_readout(self):
        for truth, key, factor in (("q3", "bias", 1.001), ("q3", "bias", 0.999), ("nominal", "bias", 3.0), ("A7_gibuu", "bias", 0.5),
                                   ("A7_gibuu", "bias", 2.0), ("q3", "noise_sigma", 20.0), ("nominal", "noise_sigma", 0.0),
                                   ("nominal", "bias", math.nan), ("q3", "name", None)):
            with self.subTest(truth=truth, key=key, factor=factor):
                d = json.loads(self.READOUT.read_text())
                entry, = [x for x in d["truths"] if x["name"] == truth]
                entry[key] = "other" if key == "name" else [x * factor for x in entry[key]]
                path = self.dir / "fd.json"
                path.write_text(json.dumps(d))
                self.refused_135(rn.PINNED, "fd_f0_readout.json", path, "135 MeV check", truth, "fd_f0_readout.json")

    def test_changed_matrices(self):
        paths = {n: rn.ROOT / p for n, (p, _) in rg.PINNED_135.items()}
        for name, keys, words in (("cpl_block.npz", [TOTAL], ["covariance check 3"]),
                                  ("cpl_block.npz", ["f"], ["covariance check 1"]),
                                  ("vf_block.npz", ["DeltaC_e"], ["covariance check 3"]),
                                  ("vf_block.npz", ["C_e"], ["covariance check 4"])):
            with self.subTest(name=name, keys=keys):
                with np.load(paths[name]) as z:
                    arrays = {k: z[k] * (1.001 if k in keys else 1) for k in z.files}
                np.savez(self.dir / name, **arrays)
                self.refused_135(rg.PINNED_135, name, self.dir / name, *words)
        d = json.loads(paths["cmodel_5d.json"].read_text())
        d["S"][2][0] *= 1.001
        (self.dir / "cmodel.json").write_text(json.dumps(d))
        self.refused_135(rg.PINNED_135, "cmodel_5d.json", self.dir / "cmodel.json", "covariance check 4", "cmodel_5d.json")
        with np.load(paths["vf_block.npz"]) as z:  # a wider term: the file agrees with itself, but the values are others
            arrays = {k: z[k] for k in z.files}
        arrays[TOTAL + "_plus_DeltaC_e"] += 0.05 * arrays["DeltaC_e"]
        arrays["DeltaC_e"] *= 1.05
        np.savez(self.dir / "wider.npz", **arrays)
        self.refused_135(rg.PINNED_135, "vf_block.npz", self.dir / "wider.npz", "135 MeV check, the values of q3")

    def test_pins(self):
        changed = self.dir / "changed"
        for pins, name in [(rn.PINNED, n) for n in rn.PINNED] + [(rg.PINNED_135, n) for n in rg.PINNED_135]:
            changed.write_bytes((rn.ROOT / pins[name][0]).read_bytes() + b"\n")
            for read in self.base:
                with mock.patch.dict(pins, {name: (str(changed), pins[name][1])}):
                    self.refused(read, "not at its pinned sha256", name)
        with mock.patch.object(rg, "FD_SHA", "0" * 64):
            self.refused("prior-tilt", "fd_f0_regrade.py")


class Output(Base):
    @staticmethod
    def numbers(x):
        if isinstance(x, dict):
            return [n for v in x.values() for n in Output.numbers(v)]
        if isinstance(x, list):
            return [n for v in x for n in Output.numbers(v)]
        return [x] if isinstance(x, (int, float)) and not isinstance(x, bool) else []

    def found(self, values, forbidden):
        a, b = (np.unique(np.abs([v for v in x if v != 0 and math.isfinite(v)])) for x in (values, forbidden))
        return [v for v in a if (np.abs(b / v - 1) <= 1e-10).any()]

    def test_nothing_forbidden_is_written(self):
        c, ff = self.cov, np.outer(self.cov["f"], self.cov["f"])
        rng = np.random.default_rng(12)
        for read, paths in (("prior-tilt", NOMINAL + TILT), ("generators", PAIRS)):
            folder = self.copy(read, {truth_of(p): 0.04 * rng.normal(size=16) for p in paths})
            res, text = self.result(read, folder)
            matrices = [c[k] for k in ("C_e", "C_resp", "C_PL5D", "DeltaC_e")] + [total(c), total(c, True), c["S"].T @ c["S"]]
            matrices += [total(c, term) - np.outer(s, s) for s in c["S"] for term in (False, True)]
            forbidden = [c["f"], c["S"], *matrices, *(m * ff for m in matrices)]
            forbidden += [np.sqrt(np.diag(m)) * k for m in matrices for k in (1, c["f"])]
            for p in paths:
                with np.load(folder / p) as z:
                    u, t = (np.bincount(self.index + 1, z[k] * self.volume)[1:] for k in ("xsec_flat", "xtrue_flat"))
                forbidden += [u, t, u / t - 1]
            forbidden = np.concatenate([np.ravel(x) for x in forbidden])
            forbidden = np.concatenate([forbidden, 100 * forbidden])
            written = self.numbers(res)
            shown = [float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?:e[-+]?\d+)?(?![\w.])", text)]
            self.assertGreater(len(written), 200)
            self.assertGreater(len(shown), 150)
            self.assertEqual((self.found(written, forbidden), self.found(shown, forbidden)), ([], []))
            for planted in (c["f"][4], c["S"][1, 5], total(c)[3, 3], u[2], math.sqrt(total(c)[1, 1])):  # the search finds them
                self.assertEqual(len(self.found(written + [planted], forbidden)), 1)

    def test_content(self):
        res, text = self.result("generators")
        self.assertEqual(set(res), {"schema", "read", "declaration_sha256", "permission", "truths", "counts", "check_135",
                                    "repeated_seeds", "products_code_sha256", "inputs_sha256", "code_sha256"})
        self.assertEqual((res["schema"], res["read"]), ("closure139-grades/1", "generators"))
        self.assertEqual(res["declaration_sha256"], sha(rn.ROOT / rn.PINNED["DECLARATION.md"][0]))
        self.assertEqual(res["permission"], {"line": self.added.read_text().splitlines()[2], "sha256": sha(self.added)})
        self.assertEqual(res["products_code_sha256"], made_meta(PAIRS[0])["code_sha256"])
        self.assertEqual([x["sha256"] for x in res["inputs_sha256"]["covariance"]], [sha(f) for f in self.files])
        self.assertEqual(res["inputs_sha256"]["products"], {p: sha(self.base["generators"] / p) for p in PAIRS})
        for f in ("closure139/read_grades.py", "closure139/read_nominal.py", "fd_f0_regrade.py", "s1_assemble.py", "s5c_pseudo.py"):
            self.assertEqual(res["code_sha256"][f"nd-unfolding/{f}"], sha(rn.ND / f))
        for value in re.findall(r'"([0-9a-f]{64})"', json.dumps(res)):
            self.assertIn(value, text)
        self.assertEqual(text.count("The test is the matrix"), 1)
        cell = res["truths"][0]["cells"][3]
        self.assertIn(f"R03  {100 * cell['mean']:9.4f}  {100 * cell['standard_error']:14.4f}  {cell['t']:6.2f}", text)

    def test_two_runs_are_equal(self):
        for read in self.base:
            listed = self.make_list(self.base[read], PAIRS if read == "generators" else NOMINAL + TILT)
            for out in ("a", "b"):
                self.assertEqual(self.run_it(read, listed=listed, out=self.dir / out)[0], 0)
            for f in ("result.json", "result.txt"):
                self.assertEqual((self.dir / "a" / f).read_bytes(), (self.dir / "b" / f).read_bytes())
            self.assertEqual(sorted(p.name for p in (self.dir / "a").iterdir()), ["result.json", "result.txt"])
            shutil.rmtree(self.dir / "a")
            shutil.rmtree(self.dir / "b")

    def test_out_exists_and_failed_write(self):
        self.out.mkdir()
        FORBIDDEN[:] = map(str, (self.base["prior-tilt"], *self.files))
        code, text, err = self.run_it("prior-tilt", listed=self.dir / "any", added=True)
        FORBIDDEN.clear()
        self.assertEqual((code, text), (2, ""))
        self.assertIn("exists: --out", err)
        self.out.rmdir()
        with mock.patch.object(Path, "rename", side_effect=OSError):
            self.refused("prior-tilt", "cannot be written")

    def test_arguments(self):
        self.run_it("prior-tilt")
        generators = ["generators" if a == "prior-tilt" else a for a in self.argv]
        for bad in (self.argv + ["--without", "x"], self.argv[:-2], self.argv[1:], generators, self.argv + ["--files", "x"]):
            with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()):
                rg.main(bad)
            self.assertEqual(e.exception.code, 2)

    def test_command_line(self):
        """The program in a small repository, with ADDED-LINES.md in the declaration's folder."""
        root = self.dir / "repository"
        files = [p for p, _ in (*rn.PINNED.values(), *rg.PINNED_135.values())] + [f"nd-unfolding/{m}.py" for m in rn.MODULES]
        files += ["nd-unfolding/fd_f0_regrade.py", "nd-unfolding/closure139/read_nominal.py", "nd-unfolding/closure139/read_grades.py"]
        for f in files:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(rn.ROOT / f, root / f)
        (root / "nd-unfolding/s5c_unfold.py").write_text("")
        (root / "nd-unfolding/xsec_nd.py").write_text("extract_cross_section_nd = None\n")
        self.run_it("prior-tilt")
        shutil.rmtree(self.out)

        def run():
            return subprocess.run([sys.executable, "-B", root / files[-1], *self.argv], capture_output=True, text=True)
        got = run()
        self.assertEqual((got.returncode, got.stdout), (2, ""))
        self.assertRegex(got.stderr, r"\AREFUSED: [^\n]*ADDED-LINES.md\n\Z")
        shutil.copy(self.added, (root / rn.PINNED["DECLARATION.md"][0]).parent)
        got = run()
        self.assertEqual((got.returncode, got.stderr), (0, ""))
        self.assertEqual(got.stdout, (self.out / "result.txt").read_text())
        self.assertEqual(set(json.loads((self.out / "result.json").read_text())["code_sha256"]),
                         {f for f in files if f.endswith(".py")} | {"nd-unfolding/s5c_unfold.py", "nd-unfolding/xsec_nd.py"})
        shutil.rmtree(self.out)
        for name in ("read_nominal.py", "../fd_f0_regrade.py"):
            path = root / "nd-unfolding/closure139" / name
            kept = path.read_bytes()
            path.write_bytes(kept + b"# changed\n")
            got = run()
            self.assertEqual((got.returncode, got.stdout), (2, ""))
            self.assertRegex(got.stderr, r"\AREFUSED: [^\n]*not at its pinned sha256: [^\n]+\n\Z")
            path.write_bytes(kept)


if __name__ == "__main__":
    unittest.main()
