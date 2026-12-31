#!/usr/bin/env python3
"""ibu_cover139_read.py over a complete made-up set of 1,431 small files: two fine bins per cell, errors drawn from the very model that the covariance describes. LL5D's own functions run
unchanged; the expected covariance, counts and limits are calculated here a second time, by hand. Nothing here is a real input.

    python3 -B nd-unfolding/ibu_cover139/test_ibu_cover139_read.py [Class ...]"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu_cover139 as C  # noqa: E402
import ibu_cover139_read as R  # noqa: E402

M = C.bind139.modules()
B, SA, FN = M["ll5d_b"], M["sa"], M["ll5d_b"].fn
TUNES, N_FINE = ("g18", "ar23"), 32
VOL = np.linspace(0.5, 2.0, 16)
U = np.vstack([np.where(np.arange(N_FINE) // 2 == c, VOL[c], 0.0) for c in range(16)])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731
fine = lambda cells: np.repeat(np.asarray(cells, float) / VOL / 2, 2)  # noqa: E731
FLUX_W = np.linspace(0.5, 4.0, 100)
REAL_NULL, REAL_OFFSET = FN.null_contents, R.OC.offset_chance
PINS = C.bind139.read_pins()["pins"]


class Made:
    """The model, its files, and everything beside them."""

    def __init__(self, root: Path, seed: int = 3, stretch: float = 1.0):
        self.root, self.units, rng = root / "run", root / "units", np.random.default_rng(seed)
        self.f = np.linspace(3.0, 9.0, 16)
        self.X = {"g18": self.f * (1 + 0.05 * np.cos(np.arange(16))), "ar23": self.f * (1 + 0.05 * np.sin(np.arange(16)))}
        self.shift = {}                                                           # variation -> relative shift of the 16 cells, with stand-in and with own weights
        for band, n in SA.EXPECT.items():
            for i in range(n):
                s = 0.01 * rng.standard_normal(16) * (0.3 if band == SA.FLUX else 1.0)
                self.shift[f"{band}_{i}"] = {"stand-in": s, "own": s if band in SA.DETECTOR_BANDS else 1.3 * s}
        self.lat = {f"{b}_{i}": 0.015 * rng.standard_normal(16) for b in SA.LATERAL_BANDS for i in (0, 1)}
        self.gen = 0.03 * rng.standard_normal((3, 16))
        self.stat = {t: 0.02 * rng.standard_normal((50, 16)) for t in TUNES}
        self.scale = np.array([[1.02] * 14, [0.97] * 14])                         # version 2's factor for the MINOS ones, by pT bin
        self.pti = np.arange(N_FINE) % 14
        self.common = {"schema": "ll5d-b/x", "config": "R", "iters": 3, "input_npz_sha256": PINS["input_npz"]["sha256"], "bkg_dump_sha256": PINS["bkg_dump"]["sha256"], "pins_sha256": "p", "flux_table_sha256": "f",
                       "tdw_ref_sha256": "t", "code_sha256": {"a": "b"}, "numpy_version": "1", "ibu_code_sha256": C.code(), "declaration_sha256": C.DECLARATION, "estimator": "binned IBU",
                       "iterations_graded": 5, "background": "folded in"}
        self.clip = {t: self.clip_file(root / f"clip-{t}.npz", rng) for t in TUNES}
        with C.bind139.bound("unfold"):
            self.members = R.members()
        for folder, who in self.members.items():
            (self.root / folder).mkdir(parents=True)
            for w in who:
                self.write(folder, w, rng, stretch)
        for folder, src in (("again", "main"), ("again-own", "own")):
            for w in self.members[folder]:
                name = R.file_name(folder, *w)
                shutil.copy(self.root / src / name, self.root / folder / name)
        cfg = R.R_CFG()
        self.units.mkdir()
        for u, x in (("central", self.f), *((f"vertex_{v}", self.f * (1 + s)) for v, s in zip(cfg["vertices"], self.gen))):
            F = np.outer([1, 2, 3, 4, 1, 6, 7], x)
            np.savez(self.units / f"{u}.npz", ks=np.array([1, 2, 3, 4, 5, 10, 20]), F_fold=F, F_sub=2 * F, meta=json.dumps({"unit": u, "origin": C.R.unit_origin(cfg)}))
        self.records(root)
        self.gate = {}
        for t in TUNES:
            r = np.ones(16)
            r[4] = 0.85
            self.gate[t] = root / f"gate-{t}.json"
            self.gate[t].write_text(json.dumps({"truth": t, "verdict": "PASS", "record": {"b": {f"{t}/all": {"variance_ratio": {"option_1_clipped": r.tolist()}}}}}))
        self.constraint = root / "constraint.txt"
        self.constraint.write_text("".join(f"Flux {i} {float(w)!r}\n" for i, w in enumerate(FLUX_W)))

    def clip_file(self, p: Path, rng) -> Path:
        truth = np.tile(self.f, (300, 1))
        np.savez(p, draws_all=300, U_T_clipped_all=truth * 1.001, U_T_unclipped_all=truth, signal_negative_lambda_sum_all=np.zeros(3), background_negative_lambda_sum_all=np.zeros(3))
        return p

    def write(self, folder, who, rng, stretch):
        t, role, item = who
        meta = {**self.common, "truth": t, "role": role, "item": item, "missed_events": "central weights"}
        x = {}
        if folder == "shifted":
            r = R.shifted_list()[item]
            meta.update(input_npz_sha256=r[0], bkg_dump_sha256=r[1])
            x = {"xsec_flat": fine(self.f * (1 + self.lat[item])), "flux": np.ones(14)}
        elif role in ("central", "block", "stat", "clipmean"):
            s = {"central": 0, "clipmean": 0.0015}.get(role)
            s = self.stat[t][int(item) - 1] if role == "stat" else self.shift[item]["own" if folder == "own" else "stand-in"] if role == "block" else s
            x = {"xsec_flat": fine(self.X[t] * (1 + s)), "xtrue_flat": fine(self.X[t])}
        elif role == "control":
            x = {"xsec_flat": fine(self.f)}
        else:
            z = rng.standard_normal(3)
            d = {"lateral_s": {b: int(rng.choice((-1, 1))) for b in SA.LATERAL_BANDS}, "normalization_z": float(rng.standard_normal())}
            e = z @ self.gen + self.stat[t].T @ rng.standard_normal(50) / 7
            for band, n in SA.EXPECT.items():
                j = rng.choice(n, p=FLUX_W / FLUX_W.sum() if band == SA.FLUX else None)
                p = FLUX_W / FLUX_W.sum() if band == SA.FLUX else np.full(n, 1 / n)
                e = e + self.shift[f"{band}_{j}"]["own"] - sum(p[i] * self.shift[f"{band}_{i}"]["own"] for i in range(n))
            x = {"xsec_flat": fine(self.X[t] * (1 + stretch * e)), "xtrue_flat": fine(self.X[t])}
            meta.update(reading="all", draw=d, nature={})
        if folder in ("own", "again-own") or item in ("MaRES_0", "Flux_0") and role == "control":
            meta.update(missed_events="own weights", own_weights={"universe": item, "list_sha256": "l", "map_sha256": "m"})
        if role == "central":
            meta["no_draws"] = {"inputs": "equal bit by bit"}
        if role == "clipmean":
            meta["clip_prep_sha256"] = sha(self.clip[t])
        np.savez(self.root / folder / R.file_name(folder, *who), **x, meta=json.dumps(meta))

    def records(self, root: Path):
        r, self.rec = self.root, {}
        main = lambda f: sha(r / "main" / f)  # noqa: E731
        toys = {f"ll5d_{t}_toy_all_{s}.npz": 0 for t in TUNES for s in C.bind139.TOY_SEEDS[t]} | {f"ll5d_{t}_central_T.npz": 0 for t in TUNES}
        det = [f"ll5d_{t}_block_{b}_{i}.npz" for t in TUNES for b in SA.DETECTOR_BANDS for i in (0, 1)]
        each = lambda d: {p.name: sha(p) for p in (r / d).glob("*.npz")}  # noqa: E731
        sums = {"pseudo": ({f: main(f) for f in toys}, {f: "omnifold's" for f in toys}), "unit_check": (each("control"), {f"{u}.npz": sha(self.units / f"{u}.npz") if u == "central" else "unit" for u in C.CONTROLS.values()}),
                "detector": ({f: main(f) for f in det}, {f: sha(r / "own" / f) for f in det}), "again": ({f: main(f) for f in each("again")}, each("again")),
                "again_own": ({f: sha(r / "own" / f) for f in each("again-own")}, each("again-own"))}
        for k, (ours, theirs) in sums.items():
            self.rec[k] = root / f"compare-{k}.json"
            self.rec[k].write_text(json.dumps({"schema": C.SCHEMA, "compare": R.COMPARED[k][0], "declaration_sha256": C.DECLARATION, "files": len(ours), "not_equal": {}, "verdict": "PASS", "code_sha256": C.code(),
                                               "sha256": {"ours": ours, "theirs": theirs}}))


def patches(made):
    fewer = lambda *a, seed=0, **k: REAL_NULL(*a, n_mc=100_000, seed=seed)  # noqa: E731
    return [mock.patch.object(R, "functional", lambda: U), mock.patch.object(SA, "x01_scale", lambda path, flux: made.scale), mock.patch.object(SA, "pt_index", lambda: made.pti),
            mock.patch.object(SA, "CONSTRAINT_SHA256", sha(made.constraint)), mock.patch.object(FN, "null_contents", fewer)]


class Case(unittest.TestCase):
    NEEDS = ("controls",)                                                         # the good runs that a class starts from, made before a test changes a file

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ibu-cover-read-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.m = Made(cls.tmp)
        for p in patches(cls.m):
            p.start()
            cls.addClassCleanup(p.stop)
        cls.done = {}

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(dir=self.tmp))
        for step in self.NEEDS:
            self.spec(step)

    def argv(self, step, out, **over):
        m = self.m
        a = {"root": m.root, "units": m.units, "out": out}
        if step == "controls":
            a |= {k.replace("_", "-"): p for k, p in m.rec.items()}
        else:
            a |= {"flux-constraint": m.constraint, "controls": self.spec("controls")}
        if step == "limits":
            a |= {f"clip-{t}": f"{m.clip[t]}:{sha(m.clip[t])}" for t in TUNES}
        if step in ("grade", "offset"):
            a["limits"] = self.spec("limits")
        if step == "grade":
            a |= {f"gate-{t}": f"{m.gate[t]}:{sha(m.gate[t])}" for t in TUNES}
        if step == "offset":
            a["grade"] = self.spec("grade")
        a |= {k.replace("_", "-"): v for k, v in over.items()}
        return [step, *(str(x) for k, v in a.items() for x in (f"--{k}", v))]

    def run_step(self, step, rc=0, out=None, **over):
        out = out or self.out / f"{step}.json"
        with contextlib.redirect_stdout(io.StringIO()) as text:
            got = R.main(self.argv(step, out, **over))
        self.assertEqual(got, rc, text.getvalue())
        return json.loads(out.read_text()) if rc == 0 else text.getvalue()

    def spec(self, step):
        """This class's one good run of a step."""
        if step not in self.done:
            p = self.tmp / f"good-{step}.json"
            self.run_step(step, out=p)
            self.done[step] = f"{p}:{sha(p)}"
        return self.done[step]

    def good(self, step):
        return json.loads(Path(self.spec(step).rpartition(":")[0]).read_text())

    @contextlib.contextmanager
    def changed(self, path: Path, arrays=None, **meta):
        """One file replaced for a moment."""
        raw = path.read_bytes()
        try:
            with np.load(io.BytesIO(raw)) as z:
                x = {k: z[k] for k in z.files}
            np.savez(path, **{**x, **(arrays or {}), "meta": json.dumps({**json.loads(str(x["meta"])), **meta})})
            yield
        finally:
            path.write_bytes(raw)

    def by_hand(self, t, road):
        """The covariance once more, written out from section 1 to 4 of the declaration."""
        m, X = self.m, self.m.X[t]
        C_ = np.zeros((16, 16))
        for band, n in SA.EXPECT.items():
            p = FLUX_W / FLUX_W.sum() if band == SA.FLUX else np.full(n, 1 / n)
            V = np.array([X * (1 + m.shift[f"{band}_{i}"][road]) for i in range(n)])
            mean = sum(p[i] * V[i] for i in range(n))
            C_ += sum(p[i] * np.outer(V[i] - mean, V[i] - mean) for i in range(n))
        S = X * (1 + m.stat[t])
        C_ += (S - S.mean(0)).T @ (S - S.mean(0)) / 49
        for b in SA.LATERAL_BANDS:
            two = []
            for i in (0, 1):
                x = fine(m.f * (1 + m.lat[f"{b}_{i}"]))
                two.append(U @ (x * m.scale[i][m.pti] if b == "Muon_Energy_MINOS" else x))
            half = (two[0] - two[1]) / 2 / m.f * X
            C_ += np.outer(half, half)
        C_ += np.outer(0.014 * X, 0.014 * X)
        return C_, C_ + sum(np.outer(X * g, X * g) for g in m.gen)


class Controls(Case):
    def test_1431_files(self):
        rec = self.good("controls")
        self.assertEqual((rec["verdict"], rec["files"], len(rec["sha256"])), ("PASS", 1431, 1431))
        self.assertEqual({k: len(v) for k, v in self.m.members.items()}, {"main": 1054, "own": 350, "again": 10, "again-own": 2, "control": 5, "shifted": 10})
        self.assertEqual(rec["declaration_sha256"], C.DECLARATION)

    def test_a_missing_or_an_extra_file_stops(self):
        p = self.m.root / "main" / "ll5d_g18_stat_7.npz"
        p.rename(self.out / "away")
        self.assertIn("1 files are missing, 0 are extra", self.run_step("controls", C.RC_STOP))
        (self.out / "away").rename(p)
        for name in ("ll5d_g18_stat_51.npz", "ll5d_g18_stat_7.npz.partial-3"):
            q = self.m.root / "main" / name
            q.write_bytes(b"x")
            self.assertIn("0 files are missing, 1 are extra", self.run_step("controls", C.RC_STOP))
            q.unlink()

    def test_a_file_that_says_something_else_stops(self):
        r = self.m.root
        cases = [("main/ll5d_g18_stat_7.npz", {"item": "8"}, "another unfolding"), ("main/ll5d_g18_stat_7.npz", {"iterations_graded": 4}, "another unfolding"), ("main/ll5d_g18_stat_7.npz", {"background": "subtracted"}, "another unfolding"),
                 ("main/ll5d_g18_stat_7.npz", {"declaration_sha256": "x"}, "another unfolding"), ("main/ll5d_ar23_block_MaRES_1.npz", {"missed_events": "own weights"}, "other weights"),
                 ("own/ll5d_ar23_block_MaRES_1.npz", {"missed_events": "central weights"}, "other weights"), ("own/ll5d_ar23_block_MaRES_1.npz", {"own_weights": {"universe": "MaRES_0", "list_sha256": "l", "map_sha256": "m"}}, "another variation"),
                 ("own/ll5d_ar23_block_MaRES_1.npz", {"own_weights": {"universe": "MaRES_1", "list_sha256": "other", "map_sha256": "m"}}, "not made like the others (list_sha256)"),
                 ("main/ll5d_g18_central_T.npz", {"no_draws": {"inputs": "no"}}, "control 4"), ("main/ll5d_g18_toy_all_4821009.npz", {"input_npz_sha256": "0"}, "other events"), ("main/ll5d_g18_toy_all_4821009.npz", {"numpy_version": "2"}, "not made like"),
                 ("main/ll5d_g18_toy_all_4821009.npz", {"reading": "minus2"}, "another reading"), ("main/ll5d_g18_toy_all_4821009.npz", {"ibu_code_sha256": {}}, "not made like"), ("shifted/ibu_shifted_BeamAngleX_1.npz", {"bkg_dump_sha256": "0"}, "other files")]
        for rel, change, why in cases:
            with self.subTest(rel=rel, change=change), self.changed(r / rel, **change):
                self.assertIn(why, self.run_step("controls", C.RC_STOP))

    def test_a_comparison_that_isnt_a_pass_of_these_files_stops(self):
        for key, change, why in (("pseudo", {"verdict": "FAIL"}, "isn't a pass"), ("detector", {"files": 15}, "isn't a pass"), ("again", {"compare": "pseudo"}, "isn't a pass"), ("unit_check", {"not_equal": {"a": ["b"]}}, "isn't a pass"),
                                 ("again_own", {"code_sha256": {}}, "another program")):
            p = self.out / "c.json"
            p.write_text(json.dumps({**json.loads(self.m.rec[key].read_text()), **change}))
            self.assertIn(why, self.run_step("controls", C.RC_STOP, **{key: p}))
        for key, side in (("pseudo", "ours"), ("detector", "ours"), ("detector", "theirs"), ("again", "ours"), ("again", "theirs"), ("again_own", "ours"), ("again_own", "theirs"), ("unit_check", "ours")):
            d = json.loads(self.m.rec[key].read_text())
            d["sha256"][side][sorted(d["sha256"][side])[0]] = "0" * 64
            p = self.out / "c.json"
            p.write_text(json.dumps(d))
            self.assertIn("other files", self.run_step("controls", C.RC_STOP, **{key: p}), (key, side))
        d = json.loads(self.m.rec["unit_check"].read_text())
        d["sha256"]["theirs"]["central.npz"] = "0" * 64
        p.write_text(json.dumps(d))
        self.assertIn("central unit", self.run_step("controls", C.RC_STOP, unit_check=p))


class Limits(Case):
    NEEDS = ("controls", "limits")

    def test_the_covariance_is_the_one_written_out_by_hand(self):
        lim = self.good("limits")
        self.assertEqual(lim["verdict"], "PASS")
        for t in TUNES:
            for road in R.ROADS:
                C_e, C_T = self.by_hand(t, road)
                x = lim["tunes"][t][road]
                np.testing.assert_allclose(x["sigma"], np.sqrt(np.diag(C_T)), rtol=1e-12)
                files = R.Files(self.m.root, self.m.units, C.named(self.spec("controls")))
                with C.bind139.bound("unfold"):
                    rm, rows, _ = R.covariance(files, U, FLUX_W, t, road)
                np.testing.assert_allclose(rm["C_T"], C_T, rtol=0, atol=1e-13 * C_T.max())
                np.testing.assert_allclose(rm["C_e"], C_e, rtol=0, atol=1e-13 * C_T.max())
                np.testing.assert_allclose(rows, self.m.gen * self.m.X[t], rtol=1e-12)
                self.assertEqual(R.digest(rm["C_T"], rm["C_e"], rm["gauss"], rows), x["covariance_sha256"])
                self.assertEqual(x["null"]["seed"], {"own": {"g18": 4852110, "ar23": 4852210}, "stand-in": {"g18": 4852120, "ar23": 4852220}}[road][t])
                self.assertEqual(x["thresholds"], FN.thresholds({k: np.asarray(v) if isinstance(v, list) else v for k, v in x["null"].items()}))
            self.assertNotEqual(lim["tunes"][t]["own"]["sigma"], lim["tunes"][t]["stand-in"]["sigma"])

    def test_the_clipping_is_in_units_of_the_own_weights_sigma(self):
        lim = self.good("limits")
        for t in TUNES:
            want = (0.0015 * self.m.X[t] - 0.001 * self.m.f) / np.sqrt(np.diag(self.by_hand(t, "own")[1]))
            np.testing.assert_allclose(lim["clipping"]["tunes"][t]["o_c"], want, rtol=1e-8, atol=1e-10)

    def test_a_changed_file_stops_every_later_step(self):
        for rel in ("main/ll5d_g18_stat_7.npz", "own/ll5d_ar23_block_Flux_3.npz", "shifted/ibu_shifted_Muon_Energy_MINOS_0.npz", "main/ll5d_g18_clipmean_all.npz"):
            with self.changed(self.m.root / rel, more=1):
                self.assertIn("isn't at the sha256", self.run_step("limits", C.RC_STOP))
        with self.changed(self.m.units / "vertex_gibuu.npz", more=1):
            self.assertIn("another file", self.run_step("limits", C.RC_STOP))

    def test_control_7(self):
        files = R.Files(self.m.root, self.m.units, C.named(self.spec("controls")))
        with C.bind139.bound("unfold"):
            rm, rows, _ = R.covariance(files, U, FLUX_W, "g18", "own")
        good = np.ones(16)
        self.assertLess(R.control_7(rm, rows, good)["model_rows"], 1e-12)
        a, neg = np.zeros((16, 16)), np.zeros((16, 16))
        a[0, 1] = 1e-9 * rm["C_T"].max()
        v = np.linalg.eigh(rm["C_T"])
        neg = -(v[0][0] + 1e-9 * v[0][-1]) * np.outer(v[1][:, 0], v[1][:, 0])
        for bad, why in (({**rm, "C_T": rm["C_T"] + a}, "symmetric"), ({**rm, "C_e": rm["C_e"] + a}, "symmetric"), ({**rm, "C_T": rm["C_T"] + neg}, "symmetric"), ({**rm, "C_model_abs": rm["C_model_abs"] * (1 + 1e-9)}, "three rows"),
                         ({**rm, "X_T": -rm["X_T"]}, "zero or below")):
            with self.assertRaisesRegex(C.Stop, why):
                R.control_7(bad, rows, good)
        for x in (0.0, -1.0):
            with self.assertRaisesRegex(C.Stop, "zero or below"):
                R.control_7(rm, rows, np.where(np.arange(16) == 5, x, 1.0))


class Grade(Case):
    NEEDS = ("controls", "limits", "grade")

    def test_the_counts_are_the_ones_counted_by_hand(self):
        rec, lim = self.good("grade"), self.good("limits")
        p = Path(self.spec("grade").rpartition(":")[0]).with_suffix(".npz")
        self.assertEqual(rec["arrays_sha256"], sha(p))
        for t in TUNES:
            E = []
            for s in C.bind139.TOY_SEEDS[t]:
                with np.load(self.m.root / f"main/ll5d_{t}_toy_all_{s}.npz") as z:
                    raw, true, d = U @ z["xsec_flat"], U @ z["xtrue_flat"], json.loads(str(z["meta"]))["draw"]
                add = 0
                for b in SA.LATERAL_BANDS:
                    two = [U @ (fine(self.m.f * (1 + self.m.lat[f"{b}_{i}"])) * (self.m.scale[i][self.m.pti] if b == "Muon_Energy_MINOS" else 1)) for i in (0, 1)]
                    half = (two[0] - two[1]) / 2 / self.m.f * self.m.X[t]
                    half = half * np.sign(half[np.argmax(half ** 2 / self.m.X[t] ** 2 * self.m.f ** 2)])
                    add = add + d["lateral_s"][b] * half
                E.append((raw + add) * (1 + 0.014 * d["normalization_z"]) - true)
            E = np.array(E)
            for road in R.ROADS:
                _, C_T = self.by_hand(t, road)
                x = rec["tunes"][t][road]
                self.assertEqual(x["grade"]["counts"], (np.abs(E) <= np.sqrt(np.diag(C_T))).sum(axis=0).tolist())
                chi2 = np.einsum("ij,ij->i", E @ np.linalg.inv(C_T), E)
                self.assertEqual(x["grade"]["joint_count"], int((chi2 <= lim["tunes"][t][road]["null"]["chi2_cut"]).sum()))
                self.assertEqual((x["grade"]["k_cell"], x["grade"]["k_joint"]), (lim["tunes"][t][road]["thresholds"]["k_cell"], lim["tunes"][t][road]["thresholds"]["k_joint"]))
                self.assertEqual(x["decides"], road == "own")
                np.testing.assert_allclose(x["beside"]["mean_offset"]["per_cell"], E.mean(axis=0), atol=1e-12)
            np.testing.assert_allclose(rec["tunes"][t]["sigma_own_over_stand_in"], np.sqrt(np.diag(self.by_hand(t, "own")[1]) / np.diag(self.by_hand(t, "stand-in")[1])), rtol=1e-10)
        self.assertEqual(rec["low_with_own_weights"], {"joint": [], "cells": {"g18": [], "ar23": []}})       # the errors were drawn from the model itself
        self.assertEqual(rec["tunes"]["g18"]["own"]["weakened"]["weakened_cells"], ["R04"])

    def test_a_changed_pseudo_experiment_stops_before_any_count(self):
        with self.changed(self.m.root / "main/ll5d_ar23_toy_all_4831299.npz", more=1):
            self.assertIn("another file than the controls'", self.run_step("grade", C.RC_STOP))
        self.assertEqual(list(self.out.iterdir()), [])

    def test_limits_of_other_files_programs_or_seeds_are_refused(self):
        for change, why in (({"controls_sha256": "0"}, "other files"), ({"code_sha256": {}}, "another program"), ({"step": "grade"}, "other files")):
            p = self.out / "l.json"
            p.write_text(json.dumps({**self.good("limits"), **change}))
            self.assertIn(why, self.run_step("grade", C.RC_STOP, limits=f"{p}:{sha(p)}"))
        for path, value, why in ((("own", "null", "seed"), 1, "another seed"), (("stand-in", "covariance_sha256"), "0", "isn't the covariance of the limits")):
            d = self.good("limits")
            node = d["tunes"]["ar23"]
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = value
            p.write_text(json.dumps(d))
            self.assertIn(why, self.run_step("grade", C.RC_STOP, limits=f"{p}:{sha(p)}"))
        self.assertIn("isn't at the sha256", self.run_step("grade", C.RC_STOP, limits=f"{p}:{'0' * 64}"))

    def test_clipping_at_the_limit_waits_for_a_decision(self):
        p, d = self.out / "l.json", self.good("limits")
        d["verdict"] = "TO_THE_DIRECTOR_AND_JOSEPH"
        p.write_text(json.dumps(d))
        spec = f"{p}:{sha(p)}"
        self.assertIn("decide first", self.run_step("grade", C.RC_STOP, limits=spec))
        q = self.out / "decision.md"
        for text, rc in (("yes, go on", C.RC_STOP), (f"Go on with the limits {sha(p)}.", 0)):
            q.write_text(text)
            self.run_step("grade", rc, limits=spec, decision=f"{q}:{sha(q)}")

    def test_nothing_is_written_over(self):
        self.good("grade")
        p = Path(self.spec("grade").rpartition(":")[0])
        self.assertIn("exists", self.run_step("grade", C.RC_STOP, out=p))


class Low(Case):
    """Errors three times as wide as the covariance says, and the steps' order when the clipping is large."""
    NEEDS = ("controls", "limits", "grade")

    @classmethod
    def setUpClass(cls):
        real = Made
        with mock.patch.object(sys.modules[__name__], "Made", lambda root: real(root, stretch=3.0)):
            super().setUpClass()

    def test_errors_that_are_too_wide_are_found(self):
        rec = self.good("grade")
        self.assertEqual(rec["low_with_own_weights"]["joint"], ["g18", "ar23"])
        for t in TUNES:
            low = rec["low_with_own_weights"]["cells"][t]
            self.assertEqual(len(low), 16)
            self.assertEqual(sorted(rec["tunes"][t]["own"]["clipping_in_low_cells"]), low)

    def test_a_large_clipping_goes_to_the_director(self):
        m = self.m
        old, p = m.clip["g18"].read_bytes(), m.root / "main/ll5d_g18_clipmean_all.npz"
        raw = p.read_bytes()
        try:
            with np.load(p) as z:
                x, meta = {k: z[k] for k in z.files if k != "meta"}, json.loads(str(z["meta"]))
            np.savez(p, **{**x, "xsec_flat": x["xsec_flat"] * 1.5}, meta=json.dumps(meta))
            controls = json.loads(Path(self.spec("controls").rpartition(":")[0]).read_text())
            controls["sha256"]["main/ll5d_g18_clipmean_all.npz"] = sha(p)
            q = self.out / "c.json"
            q.write_text(json.dumps(controls))
            lim = self.run_step("limits", controls=f"{q}:{sha(q)}")
            self.assertEqual(lim["verdict"], "TO_THE_DIRECTOR_AND_JOSEPH")
            self.assertTrue(lim["clipping"]["at_or_above"] and all(c.startswith("g18:") for c in lim["clipping"]["at_or_above"]))
            meta["clip_prep_sha256"] = "0" * 64
            np.savez(p, **x, meta=json.dumps(meta))
            controls["sha256"]["main/ll5d_g18_clipmean_all.npz"] = sha(p)
            q.write_text(json.dumps(controls))
            self.assertIn("another list", self.run_step("limits", C.RC_STOP, out=self.out / "l2.json", controls=f"{q}:{sha(q)}"))
        finally:
            p.write_bytes(raw)
            m.clip["g18"].write_bytes(old)


class Offset(Case):
    NEEDS = ("controls", "limits", "grade")

    def setUp(self):
        super().setUp()
        self.seeds = []

        def fewer(*a, **k):
            self.seeds.append(a[5])
            return REAL_OFFSET(*a, **k, n_errors=60_000, n_offsets=2_000, n_sets=100, n_joint=8_000)
        p = mock.patch.object(R.OC, "offset_chance", fewer)
        p.start()
        self.addCleanup(p.stop)

    def one(self, road, t, seed):
        rec = self.run_step("offset", truth=t, weights=road)
        self.assertEqual(self.seeds, [seed + i for i in range(9)])
        self.assertEqual((rec["verdict"], rec["chances"]["seed"], rec["grade_sha256"]), ("DONE", seed, self.spec("grade").rpartition(":")[2]))
        self.assertLessEqual(max(rec["controls"]["cells_worst_in_standard_errors"], rec["controls"]["joint_in_standard_errors"]), 5)
        self.assertEqual(len(rec["chances"]["this_low_fixed"]), 16)

    def test_own_g18(self):
        self.one("own", "g18", 4852310)

    def test_own_ar23(self):
        self.one("own", "ar23", 4852410)

    def test_stand_in_g18(self):
        self.one("stand-in", "g18", 4852320)

    def test_stand_in_ar23(self):
        self.one("stand-in", "ar23", 4852420)

    def test_a_failed_control_prints_no_chance(self):
        g = self.good("grade")
        for key, change in (("cells", ("p_cell", None)), ("joint", ("q_joint", 0.9))):
            d = self.good("limits")
            nl = d["tunes"]["g18"]["own"]["null"]
            if key == "cells":
                nl["p_cell"][3] += 0.02
            else:
                nl["q_joint"] = 0.9
            p, q = self.out / f"l-{key}.json", self.out / f"g-{key}.json"
            p.write_text(json.dumps(d))
            q.write_text(json.dumps({**g, "limits_sha256": sha(p)}))
            rec = self.run_step("offset", out=self.out / f"o-{key}.json", truth="g18", weights="own", limits=f"{p}:{sha(p)}", grade=f"{q}:{sha(q)}")
            self.assertEqual((rec["verdict"], "chances" in rec, "standard errors" in rec["why"]), ("NOT PRINTED", False, True))

    def test_a_grading_with_other_limits_is_refused(self):
        q = self.out / "g.json"
        q.write_text(json.dumps({**self.good("grade"), "limits_sha256": "0"}))
        self.assertIn("other limits", self.run_step("offset", C.RC_STOP, truth="g18", weights="own", grade=f"{q}:{sha(q)}"))


class Declared(unittest.TestCase):
    def test_the_seeds_are_new_and_the_real_functional_is_ref_g1_139s(self):
        s = [*R.SEED.values(), *(v + i for v in R.OFFSET_SEED.values() for i in range(9))]
        self.assertEqual((len(s), len(set(s)), min(s), max(s)), (40, 40, 4852110, 4852428))
        text = (C.REPO / "docs/orchestration/state/v2-20261130/binned5d-interval-20261231/DECLARATION.md.txt").read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), C.DECLARATION)
        for v in (*R.SEED.values(), *R.OFFSET_SEED.values(), *(v + i for v in R.OFFSET_SEED.values() for i in (1, 8))):
            self.assertIn(f"{v:,}", text.decode())
        self.assertEqual(R.functional().shape, (16, 65856))
        self.assertEqual(sha(R.X01), SA.X01_SHA256)
        self.assertEqual(sha(C.ND / "ensemble/ll5d139/offset_chance.py"), "3affbc70255b30471b4ce0018cf1c4e2e4d4b4cebc9ce15dd59ec75fbd5af223")


if __name__ == "__main__":
    unittest.main()
