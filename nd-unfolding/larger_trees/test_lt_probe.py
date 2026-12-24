"""Tests of lt_probe.py on made-up events (LightGBM and ROOT are stand-ins; no cluster, no real file).

Run: python3 -B nd-unfolding/larger_trees/test_lt_probe.py
The made-up run works on a copy of the code in which only the inputs' folder and digests are replaced, as in
missed_event/test_met_probe.py, whose set-up it uses. What is expected is typed here, not read from the code.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND / "missed_event"):
    sys.path.insert(1, str(_p))
import test_met_probe as TM  # noqa: E402  (its stand-ins must be on the path before the project's code)
import lightgbm  # noqa: E402
import lt_probe as L  # noqa: E402
import lt_shapes as S  # noqa: E402

DEV = {"D1": "tilt_W", "D2": "prod_pt_eavail", "D3": "bump_low_q3", "D4": "tilt_eavail"}
ROOT = Path(tempfile.mkdtemp(prefix="lt-probe-", dir=TM.TMP.name))
_plain = lightgbm.LGBMClassifier.predict_proba


def _by_trees(self, X):
    """The stand-in's prediction depends on the trees, so that small and larger ones give different results."""
    p = _plain(self, X)[:, 1] * (0.98 if self.params.get("num_leaves") == 31 else 1.0)
    return np.column_stack([1 - p, p])


lightgbm.LGBMClassifier.predict_proba = _by_trees


# ============================================================================================ the declared runs
class Declared(unittest.TestCase):
    """Section 3 of the declaration and the annex's runs, written out here."""

    def expected(self):
        trees = ("S", "L")
        judged = {("B0", t, x, 991000, 0) for t in trees for x in (*DEV.values(), "gibuu", "nuwro", "q3", "nominal")}
        splits = {("B0", t, x, s, 0) for t in trees for x in ("tilt_W", "gibuu") for s in (994001, 994002, 994003, 994004)}
        shifts = {("B0", t, x, 991000, j) for t in trees for x in ("tilt_W", "gibuu") for j in range(1, 9)}
        op = {("OP", t, x, 991000, 0) for t in trees for x in ("gibuu", "q3")}
        plain = {("B0u", t, "gibuu", 991000, 0) for t in trees}
        annex = {("OD", t, x, s, 0) for t in trees for x in ("gibuu", "nuwro", "q3") for s in (991000, 994001)}
        self.assertEqual([len(x) for x in (judged, splits, shifts, op, plain, annex)], [16, 16, 32, 4, 2, 12])
        return judged | splits | shifts | op | plain | annex

    def test_the_82_runs(self):
        got = [tuple(t) for t in L.all_tasks(DEV)]
        self.assertEqual(len(got), 82)
        self.assertEqual(set(got), self.expected())
        first = [tuple(t) for t in L.all_tasks(DEV, L.FIRST)]  # what is graded: everything but the rounding repeats
        self.assertEqual((len(first), set(first)), (50, {x for x in self.expected() if not x[4]}))

    def test_the_jobs(self):
        self.assertEqual({tuple(t) for t in L.tasks_of("dry1", DEV)},
                         {(a, "L", "gibuu", 991000, 0) for a in ("B0", "B0u", "OP", "OD")})
        two = {tuple(t) for t in L.tasks_of("dry2", DEV)}
        self.assertEqual(two, {(a, "S", "gibuu", 991000, 0) for a in ("B0", "B0u", "OP", "OD")}
                         | {("B0", t, "nominal", 991000, 0) for t in "SL"} | {("OD", t, "gibuu", 994001, 0) for t in "SL"}
                         | {("B0", t, "gibuu", s, 0) for t in "SL" for s in (994001, 994002, 994003)})
        self.assertEqual({t.shift > 0 for t in L.tasks_of("mainB", DEV)}, {True})
        self.assertEqual([len(L.tasks_of(j, DEV)) for j in L.JOBS], [4, 14, 32, 32])
        # no development truth before the dry job's controls have passed
        self.assertFalse(two & {x for x in self.expected() if x[2] in DEV.values()})

    def test_settings(self):
        self.assertEqual(L.TREES, {"S": (100, 8), "L": (400, 31)})
        self.assertEqual(L.ITERS, {"B0": 10, "B0u": 5, "OP": 2, "OD": 5})
        self.assertAlmostEqual(sum(L.JOB_LIMIT_H.values()), 8.25)
        self.assertAlmostEqual(sum(v for k, v in L.JOB_LIMIT_H.items() if k != "mainB"), 5.0)
        self.assertEqual(L.LANES["dry1"], 4)

    def test_what_a_loss_voids(self):
        T = L.Task
        for t, want in ((T("B0", "S", "gibuu", 991000), "grade"), (T("B0u", "L", "gibuu", 991000), "grade"),
                        (T("B0", "L", "tilt_W", 994001), "printed"), (T("B0", "L", "gibuu", 991000, 3), "main B"),
                        (T("OP", "S", "q3", 991000), "section 5"), (T("OD", "L", "nuwro", 994001), "annex")):
            self.assertEqual(L.part_of(t), want)

    def test_prices_fit_the_limits(self):
        wall = {j: L.P.pack([L.SECONDS[t.kind] for t in L.tasks_of(j, DEV)], L.LANES[j]) / 3600 for j in L.JOBS}
        self.assertLess(wall["dry1"] + wall["dry2"], 0.95 * L.JOB_LIMIT_H["dry"])
        for j in ("mainA", "mainB"):
            self.assertLess(wall[j], 0.95 * L.JOB_LIMIT_H[j])

    def test_every_pin(self):
        L.P.check_pins(L.CODE_PINS, REPO)


# ============================================================================================ the made-up run
class MadeUp(TM.MadeUp):
    """TM's deploy plus this study's files, with strengths measured on the made-up events and a made-up draw."""

    def __init__(self, root: Path):
        super().__init__(root)
        new, rel = "nd-unfolding/larger_trees", "nd-unfolding/missed_event/met_probe.py"
        (self.deploy / new).mkdir()
        for n in ("lt_shapes.py", "lt_probe.py", "lt_read.py", "lt_read_annex.py"):
            shutil.copyfile(HERE / n, self.deploy / new / n)
        self.replace(f"{new}/lt_probe.py", {L.CODE_PINS[rel]: L.sha256_path(self.deploy / rel)})
        met, was = self.M, sys.modules["met_probe"]
        spec = importlib.util.spec_from_file_location("lt_probe_made_up", self.deploy / new / "lt_probe.py")
        self.M, path = importlib.util.module_from_spec(spec), list(sys.path)
        sys.modules["met_probe"] = met  # the copy with the made-up inputs' folder and digests
        try:
            spec.loader.exec_module(self.M)
        finally:
            sys.modules["met_probe"] = was
            sys.path[:] = path
        z = np.load(self.event_file)
        self.inputs = {**{k: z[k] for k in z.files}, "edges": TM.EDGES}
        self.write_design()

    @property
    def event_file(self):
        return self.scratch / TM.M.EVENT_FILE[len(TM.M.SCRATCH) + 1:]

    def write_design(self):
        """Strengths as the sizes job would write them, with a map in which every made-up cell counts."""
        filled = np.unique(S.signal_in_grid(self.inputs)[1])
        fm = np.full(TM.N_FINE, -1)
        fm[filled[filled >= 0]] = np.arange(np.sum(filled >= 0)) % 16
        rec = S.measure(self.inputs, fm)
        for c in rec["shapes"].values():
            c["size"] = rec["target_size"]  # the size rule has its own tests
        rec.update(declaration_sha256=L.DECLARATION_SHA256, input_sha256=L.sha256_path(self.event_file),
                   code_sha256={"lt_shapes.py": L.sha256_path(HERE / "lt_shapes.py")})
        self.M.STRENGTHS.write_text(json.dumps(rec))
        commit = next(c for c in (f"{i:040x}" for i in range(2000)) if S.draw(c)["development"] == DEV)
        self.M.DRAW.write_text(json.dumps({**S.draw(commit), "strengths_sha256": L.sha256_path(self.M.STRENGTHS)}))


RUN: dict = {}


def deploy() -> MadeUp:
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp(ROOT)
    return RUN["deploy"]


def dry_run():
    """The dry job's 18 runs and controls through ``main``, as the job script will call them."""
    if "out" not in RUN:
        d, out = deploy(), ROOT / "out"
        said = d.prepare(out) + [d.call("preflight", "--run-dir", out, "--job", "dry"), d.call("stage", "--run-dir", out)]
        for part in ("dry1", "dry2"):
            log = out / f"log-{part}"
            (log / "tasks").mkdir(parents=True)
            for i, (tid, argv) in enumerate(d.lines(out, part).items()):
                said.append(d.call(*argv))
                (log / f"{tid}.start").write_text(f"{1000.0 * i}\n")
                (log / f"{tid}.end").write_text(f"{1000.0 * i + (100 if part == 'dry1' else 130)}\n")
                (log / "tasks" / f"{tid}.time").write_text(f"\tMaximum resident set size (kbytes): {1000 + i}\n")
            if part == "dry1":
                said.append(d.call("between", "--run-dir", out, "--out", out / "between.json"))
        said += [d.call("controls", "--run-dir", out, "--job", "dry", "--out", out / "controls-dry.json"),
                 d.call("rates", "--run-dir", out, "--out", out / "rates.json")]
        RUN.update(out=out, said=said)
    return deploy(), RUN["out"], RUN["said"]


NUM = r"[0-9.]+(?:e-[0-9]+)?"
ALLOWED = [re.compile(p) for p in (  # every line the code may print, whole
    r'\{"out": "lt_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}',
    r'\{"queued": \{"dry1": 4, "dry2": 14, "mainA": 32, "mainB": 32\}\}', r'\{"staged": 5\}',
    r'\{"control": "(?:product|inputs-139|same-estimator|trees|truth|OP|annex|sums)", "pass": true, "checked": [0-9]+, '
    rf'"largest_deviation": ({NUM}), "failed": 0, "voids": \[\]\}}',
    rf'\{{"job": "dry1", "peak_gib": {NUM}, "needed_gib": {NUM}, "allowed_gib": {NUM}, "pass": true\}}',
    r'\{"job": "dry", "tasks": 18, "pass": true\}', r'\{"slowdown": 1\.3\}')]


class DryRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = dry_run()
        cls.L = cls.d.M
        cls.tasks = {t.tid: t for t in L.all_tasks(DEV)}

    def load(self, tid):
        return self.L.M.load_product(self.L.product_path(self.out / "runs", self.tasks[tid]))

    def test_all_ran_and_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        self.assertEqual(len(list((self.out / "runs").rglob("*.npz"))), 18)
        res = json.loads((self.out / "controls-dry.json").read_text())
        self.assertEqual({k: v["checked"] for k, v in res["controls"].items()},
                         {"product": 18, "inputs-139": 1, "same-estimator": 2, "trees": 18, "truth": 18, "OP": 2, "annex": 4,
                          "sums": 16})

    def test_only_allowed_lines_are_printed(self):
        for _, text in self.said:
            for line in text.splitlines():
                hit = next((m for m in (p.fullmatch(line) for p in ALLOWED) if m), None)
                self.assertIsNotNone(hit, line)
                if hit.groups():
                    self.assertLessEqual(float(hit[1]), 1e-10, line)

    def test_say_refuses_a_result(self):
        for rec in ({"gain": 0.2}, {"job": "0.2"}, {"pass": 0.2}, {"voids": ["0.2"]}, {"largest_deviation": "x"}, {"rms": 1}):
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(RuntimeError):
                L.say(**rec)
            self.assertEqual(out.getvalue(), "")

    def test_products_carry_their_settings(self):
        for tid, trees, k in (("lt_B0S_gibuu_s991000", (100, 8), 10), ("lt_B0L_gibuu_s994002", (400, 31), 10),
                              ("lt_OPL_gibuu_s991000", (400, 31), 2), ("lt_ODS_gibuu_s994001", (100, 8), 5)):
            p, meta = self.load(tid)
            self.assertEqual([(e["n_estimators"], e["num_leaves"]) for e in meta["estimator_params"]], [trees] * 3)
            c = meta["refinement"]["classifier_params"]
            self.assertEqual((c["n_estimators"], c["num_leaves"]), (400, 31))
            self.assertEqual(p["X16_push"].shape, (k, 16))
            self.assertEqual("xs_k10" in p, k == 10)
            self.assertEqual(set(meta["lt"]), set(L.BLOCK))

    def test_ten_iterations_end_where_the_product_says(self):
        p, _ = self.load("lt_B0L_gibuu_s991000")
        np.testing.assert_array_equal(p["xsec_flat"], p["xs_k10"])
        self.assertGreater(np.max(np.abs(p["xs_k10"] - p["xs_k5"])), 0)

    def test_small_and_larger_trees_differ_and_share_the_fake_data(self):
        a, b = self.load("lt_B0S_gibuu_s991000")[0], self.load("lt_B0L_gibuu_s991000")[0]
        self.assertGreater(np.max(np.abs(a["xs_k5"] - b["xs_k5"])), 0)
        for k in ("xtrue_flat", "R16_D", "wtr_det", "wtr_miss"):
            np.testing.assert_array_equal(a[k], b[k])

    # -- the controls can fail --------------------------------------------------------------------
    def tampered(self, tid, change=None, meta_change=None):
        """{failed control: what it voids} after one product was changed, or removed (no change given)."""
        with tempfile.TemporaryDirectory(dir=ROOT) as t:
            for x in (*L.tasks_of("dry1", DEV), *L.tasks_of("dry2", DEV)):
                f = self.L.product_path(Path(t) / "runs", x)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.symlink_to(self.L.product_path(self.out / "runs", x))
            f = self.L.product_path(Path(t) / "runs", self.tasks[tid])
            p, meta = self.load(tid)
            f.unlink()
            if change or meta_change:
                (change or (lambda p: None))(p)
                (meta_change or (lambda m: None))(meta)
                np.savez(f, **p, meta=json.dumps(meta))
            res = self.L.controls(Path(t), ("dry1", "dry2"))
            self.assertEqual(res["pass"], all(c["pass"] for c in res["controls"].values()))
            return {k: c["voids"] for k, c in res["controls"].items() if not c["pass"]}

    @staticmethod
    def ulp(name):
        def change(p):
            p[name] = p[name].copy()
            i = np.flatnonzero(p[name].reshape(-1))[3]
            p[name].reshape(-1)[i] = np.nextafter(p[name].reshape(-1)[i], np.inf)
        return change

    def test_one_unit_in_the_last_digit_is_found(self):
        self.assertEqual(self.tampered("lt_B0uL_gibuu_s991000", self.ulp("xsec_flat")), {"same-estimator": ["grade"]})
        self.assertEqual(self.tampered("lt_B0S_gibuu_s991000", self.ulp("xs_k5")), {"same-estimator": ["grade"]})
        self.assertEqual(self.tampered("lt_B0S_gibuu_s994002", self.ulp("xtrue_flat")), {"truth": ["grade"]})

    def test_each_part_voids_only_itself(self):
        self.assertEqual(self.tampered("lt_ODL_gibuu_s991000", lambda p: p.update(wtpull_det=p["wtpull_det"] * (1 + 1e-9)))["annex"], ["annex"])
        self.assertEqual(self.tampered("lt_OPS_gibuu_s991000", lambda p: p.update(wtpull_miss=p["wtpull_miss"] * (1 + 1e-9)))["OP"], ["section 5"])
        for tid, voids in (("lt_ODS_gibuu_s994001", set()), ("lt_B0L_gibuu_s994002", set()),  # only reported
                           ("lt_OPL_gibuu_s991000", {"section 5"}), ("lt_B0L_nominal_s991000", {"grade"}), ("lt_B0uS_gibuu_s991000", {"grade"})):
            got = self.tampered(tid)
            self.assertIn("product", got)
            self.assertEqual({v for x in got.values() for v in x}, voids, tid)
        self.assertEqual(self.tampered("lt_B0L_gibuu_s994002", lambda p: p.pop("flux"))["product"], ["grade"])  # wrong

    def test_wrong_trees_or_settings_in_the_record(self):
        def put(value, *path):
            def change(m):
                for k in path[:-1]:
                    m = m[k]
                m[path[-1]] = value
            return change
        tid = "lt_B0L_gibuu_s994001"
        for change in (put(30, "estimator_params", 1, "num_leaves"), put(100, "estimator_params", 2, "n_estimators"),
                       put(8, "refinement", "classifier_params", "num_leaves"),
                       put(9, "lt", "evidence", "trace_checks", "step1_mc_weights")):
            self.assertEqual(self.tampered(tid, meta_change=change), {"trees": ["grade"]})
        for change in (put("S", "lt", "trees"), put(None, "capacity"), put(5, "iters"), put(1, "lt", "shift"),
                       put(0.5, "alternative", "amplitude"), put("0" * 64, "lt", "declaration_sha256"),
                       put(1, "split_key"), put("0" * 64, "hypothesis", "sha256")):
            self.assertIn("product", self.tampered(tid, meta_change=change))

    def test_a_file_too_many(self):
        f = self.out / "runs" / "B0L" / "gibuu" / "other.npz"
        f.write_bytes(b"x")
        try:
            self.assertFalse(self.L.controls(self.out, ("dry1", "dry2"))["controls"]["product"]["pass"])
        finally:
            f.unlink()

    def test_the_memory_rule(self):
        mem = ROOT / "meminfo"
        staged = sum(f.stat().st_size for f in (self.out / "stage").rglob("*") if f.is_file()) / 1024
        need = (8 * 1003 + staged) / 0.8  # the largest of the four made-up peaks is 1003 KiB
        for total, ok in ((int(need) + 2, True), (int(need) - 2, False)):
            mem.write_text(f"MemTotal:       {total} kB\nMemFree: 1 kB\n")
            self.assertIs(self.L.between(self.out, self.out / "log-dry1", mem)["pass"], ok)

    def test_part_1_must_have_ended(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as t:
            shutil.copytree(self.out / "log-dry1", Path(t) / "log")
            (Path(t) / "log" / "lt_OPL_gibuu_s991000.end").unlink()
            with self.assertRaisesRegex(self.L.Refused, "never ended"):
                self.L.between(self.out, Path(t) / "log")

    def test_rates(self):
        r = json.loads((self.out / "rates.json").read_text())
        self.assertAlmostEqual(r["slowdown"], 1.3)
        self.assertEqual(set(r["seconds"]), set(L.SECONDS))
        self.assertAlmostEqual(r["seconds"]["OPL"], 130)  # part 1's 100 s times the slowdown
        self.assertAlmostEqual(r["seconds"]["B0S"], 130)


# ============================================================================================ single runs of the others
class Others(unittest.TestCase):
    """One run each at a drawn shape and with a shift, and the refusals."""

    @classmethod
    def setUpClass(cls):
        cls.d, cls.L = deploy(), deploy().M
        cls.out = ROOT / "others"
        cls.d.prepare(cls.out)
        cls.d.call("stage", "--run-dir", cls.out)
        cls.queue = {k: v for j in L.JOBS for k, v in cls.d.lines(cls.out, j).items()}
        cls.tasks = {t.tid: t for t in L.all_tasks(DEV)}

    def product(self, tid):
        f = self.L.product_path(self.out / "runs", self.tasks[tid])
        if not f.exists():
            rc, text = self.d.call(*self.queue[tid])
            self.assertEqual(rc, 0, text)
        return self.L.M.load_product(f)

    def refused(self, argv, why):
        rc, text = self.d.call(*argv)
        self.assertEqual(rc, 2, text)
        self.assertIn(why, text)

    def edited(self, tid, add=(), **change):
        argv = list(self.queue[tid])
        for k, v in change.items():
            argv[argv.index("--" + k.replace("_", "-")) + 1] = str(v)
        return argv + list(add)

    def test_a_drawn_shape_has_the_committed_weights(self):
        p, meta = self.product("lt_B0L_tilt_W_s991000")
        c = json.loads(self.L.STRENGTHS.read_text())["shapes"]["tilt_W"]
        self.assertEqual((meta["alternative"]["truth"], meta["alternative"]["amplitude"]), ("lt_shape:tilt_W", c["strength"]))
        inp = self.d.inputs
        r = S.weight("tilt_W", inp, c)
        a = ~TM.s5c_pseudo.half_mask(len(r), TM.s5c_pseudo.split_key_for(991000)) & inp["pass_truth"]
        h, _ = np.histogramdd(inp["MCgen"][a].astype(float), bins=TM.EDGES, weights=(2 * inp["w_truth"] * r)[a])
        np.testing.assert_allclose(p["wtr_det"] + p["wtr_miss"], h.ravel(), rtol=1e-12)

    def test_a_shift_moves_the_result_and_not_the_truth(self):
        a, b = self.product("lt_B0S_tilt_W_s991000")[0], self.product("lt_B0S_tilt_W_s991000_j3")[0]
        for k in L.TRUTH_KEYS:
            np.testing.assert_array_equal(a[k], b[k], err_msg=k)
        np.testing.assert_allclose(a["R16_prior"], b["R16_prior"], rtol=1e-12)
        d = np.max(np.abs(a["xsec_flat"] - b["xsec_flat"])) / np.max(a["xsec_flat"])
        self.assertTrue(0 < d < 1e-3, d)

    def test_a_shift_that_crosses_an_edge_is_refused(self):
        import s5p_numerics as N
        keep = N.jittered

        def far(inputs, bkg, seed):
            ji, jb = keep(inputs, bkg, seed)
            ji["MCgen"] = ji["MCgen"] + 0.5
            return ji, jb
        N.jittered = far
        try:
            self.refused(self.queue["lt_B0L_tilt_W_s991000_j5"], "moved an event")
        finally:
            N.jittered = keep

    def test_wrong_settings(self):
        tid = "lt_B0L_gibuu_s991000"
        self.refused(self.edited(tid, capacity="400,30"), "trees L are")
        self.refused([x for x in self.queue["lt_B0S_gibuu_s991000"]] + ["--capacity", "400,31"], "trees S are")
        self.refused(self.edited(tid, iters=5), "runs 10 iterations")
        self.refused(self.edited(tid, pseudo_seeds="994001:994001"), "the split of this task")
        self.refused(self.edited(tid, threads=8), "thread count 32")
        self.refused(self.edited(tid, task="lt_B0S_gibuu_s991000"), "trees S are")
        self.refused(self.edited(tid, task="lt_B0L_gibuu_s991001"), "not a declared task")
        self.refused(self.edited(tid, mc_fraction="quarter"), "half of the simulation")
        self.refused(self.edited(tid, tag="lt_B0L_nuwro"), "the product of this task")
        self.refused(self.edited(tid, expect_npz_sha256="0" * 64), "139.57 MeV files")
        self.refused(self.edited(tid, alternative_amplitude=0.5), "gibuu is")
        self.refused(self.edited("lt_B0L_tilt_W_s991000_j1", alternative_amplitude=0.01), "tilt_W is")

    def test_only_technical_ends_are_marked_as_such(self):
        import s5p_nullexp
        keep = s5p_nullexp.main
        try:
            for e, rc in ((OSError(5, "disk"), 75), (MemoryError(), 75), (self.L.Refused("a check"), 2)):
                def broken(_argv, e=e):
                    raise e
                s5p_nullexp.main = broken
                self.assertEqual(self.d.call(*self.queue["lt_B0L_tilt_W_s991000_j7"])[0], rc)

            def broken(_argv):
                raise RuntimeError("the tracer's rebuild differs")
            s5p_nullexp.main = broken
            with self.assertRaises(RuntimeError):  # python's own exit code, 1
                self.d.call(*self.queue["lt_B0L_tilt_W_s991000_j7"])
        finally:
            s5p_nullexp.main = keep

    def test_a_held_back_shape_is_no_task_and_no_truth(self):
        held = set(L.S.SHAPES) - set(DEV.values())
        self.assertEqual(len(held), 2)
        self.assertFalse([k for k in self.queue if any(h in k for h in held)])
        with self.assertRaisesRegex(self.L.Refused, "not a truth of this step"):
            self.L.alternative(sorted(held)[0], self.L.design())

    def test_changed_strengths_draw_or_code(self):
        for f in (self.L.STRENGTHS, self.L.DRAW, self.L.HERE / "lt_shapes.py", self.L.HERE / "lt_probe.py"):
            keep = f.read_bytes()
            f.write_bytes(keep + b"\n")
            try:
                self.refused(self.queue["lt_B0L_tilt_W_s991000_j2"], "is not the one this queue was written with")
            finally:
                f.write_bytes(keep)
        with self.subTest("strengths changed under the draw"):
            keep = self.L.STRENGTHS.read_bytes()
            self.L.STRENGTHS.write_bytes(keep + b" ")
            try:
                with self.assertRaisesRegex(self.L.Refused, "other strengths"):
                    self.L.design()
            finally:
                self.L.STRENGTHS.write_bytes(keep)
        keep, dkeep = self.L.STRENGTHS.read_bytes(), self.L.DRAW.read_bytes()
        for k, v in (("declaration_sha256", "0" * 64), ("input_sha256", "0" * 64), ("code_sha256", {"lt_shapes.py": "0" * 64})):
            self.L.STRENGTHS.write_text(json.dumps({**json.loads(keep), k: v}))
            self.L.DRAW.write_text(json.dumps({**json.loads(dkeep), "strengths_sha256": L.sha256_path(self.L.STRENGTHS)}))
            try:
                with self.assertRaisesRegex(self.L.Refused, "made from another"):
                    self.L.design()
            finally:
                self.L.STRENGTHS.write_bytes(keep)
                self.L.DRAW.write_bytes(dkeep)
        d = json.loads(self.L.DRAW.read_text())
        keep = self.L.DRAW.read_bytes()
        d["held_back"].reverse()
        self.L.DRAW.write_text(json.dumps(d))
        try:
            with self.assertRaisesRegex(self.L.Refused, "not the draw"):
                self.L.design()
        finally:
            self.L.DRAW.write_bytes(keep)

    def test_two_weak_truths_stop_everything(self):
        keep, dkeep = self.L.STRENGTHS.read_bytes(), self.L.DRAW.read_bytes()
        rec = json.loads(keep)
        for n in ("tilt_W", "tilt_eavail"):
            rec["shapes"][n]["size"] = 0.4 * rec["target_size"]
        self.L.STRENGTHS.write_text(json.dumps(rec))
        d = json.loads(dkeep)
        d["strengths_sha256"] = L.sha256_path(self.L.STRENGTHS)
        self.L.DRAW.write_text(json.dumps(d))
        try:
            with self.assertRaisesRegex(self.L.Refused, "ask the director"):
                self.L.design()
        finally:
            self.L.STRENGTHS.write_bytes(keep)
            self.L.DRAW.write_bytes(dkeep)

    def test_preflight_finds_a_changed_queue(self):
        self.assertEqual(self.d.call("preflight", "--run-dir", self.out, "--job", "dry"), (0, ""))
        self.refused(["preflight", "--run-dir", self.out, "--job", "mainB"], "only after a pass: there is no grade.json")
        f = self.out / "queues" / "dry2.tsv"
        keep = f.read_text()
        f.write_text(keep.replace("--iters\t10", "--iters\t9", 1))
        try:
            self.refused(["preflight", "--run-dir", self.out, "--job", "dry"], "the dry2 queue is not")
        finally:
            f.write_text(keep)

    def test_the_sizes_job(self):
        out = ROOT / "sizes"
        fm = np.full(TM.N_FINE, -1)
        filled = np.unique(S.signal_in_grid(self.d.inputs)[1])
        fm[filled[filled >= 0]] = np.arange(np.sum(filled >= 0)) % 16
        keep, self.L.T._fine_map = self.L.T._fine_map, lambda: fm
        try:
            self.assertEqual(self.d.call("preflight", "--run-dir", out, "--job", "sizes"), (0, ""))
            self.assertEqual(self.d.call("sizes", "--run-dir", out), (0, '{"job": "sizes", "pass": true}\n'))
        finally:
            self.L.T._fine_map = keep
        rec = json.loads((out / "strengths.json").read_text())
        want = S.measure(self.d.inputs, fm)
        self.assertEqual(rec["shapes"], json.loads(json.dumps(want["shapes"])))
        self.assertEqual({p.name for p in out.iterdir()}, {"stage", "strengths.json"})

    def test_the_draw_wants_the_commit_that_brought_the_strengths(self):
        """In a small repository: one commit without the strengths, one that adds them, one after it."""
        def git(*a):
            env = {**os.environ, **{f"GIT_{w}_{k}": "t@t" for w in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}}
            return TM.subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True, env=env, timeout=60).stdout.strip()
        with tempfile.TemporaryDirectory(dir=ROOT) as t:
            repo = Path(t)
            git("init", "-q")
            commits = []
            for name in ("before", "strengths.json", "after"):
                (repo / name).write_text(name)
                git("add", "-A")
                git("commit", "-qm", name)
                commits.append(git("rev-parse", "HEAD"))
            keep = self.L.REPO, self.L.STRENGTHS, self.L.DRAW
            self.L.REPO, self.L.STRENGTHS, self.L.DRAW = repo, repo / "strengths.json", repo / "draw.json"
            try:
                for bad in (commits[0], commits[2], commits[1][:12], "0" * 40):
                    self.refused(["draw", bad], "")
                    self.assertFalse((repo / "draw.json").exists())
                self.assertEqual(self.d.call("draw", commits[1]), (0, ""))
                d = json.loads((repo / "draw.json").read_text())
                self.assertEqual({k: d[k] for k in ("commit", "held_back", "development")}, S.draw(commits[1]))
                self.refused(["draw", commits[1]], "")  # never a second time
            finally:
                self.L.REPO, self.L.STRENGTHS, self.L.DRAW = keep


# ============================================================================================ the gate
class Gate(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.t.cleanup)
        self.log = Path(self.t.name)
        self.q = self.log / "q.tsv"
        self.q.write_text("# x\n" + "".join(f"lt_B0L_x{i}_s1\tB0L\t3600\ts\ta\n" for i in range(8)))

    def gate(self, task="lt_B0L_x0_s1", limit=1.2, job="mainA", rates=None, now=0.0):
        r = self.log / "rates.json"
        r.write_text(json.dumps({"seconds": {"B0L": 3600.0} if rates is None else rates}))
        return L.gate(task, self.q, self.log, 0.0, limit, job, r, now)

    def test_start_skip_and_stop(self):
        self.assertEqual(self.gate(), 0)
        self.assertTrue((self.log / "lt_B0L_x0_s1.start").exists())
        (self.log / "lt_B0L_x0_s1.end").write_text("5\n")
        self.assertEqual(self.gate(), 4)
        (self.log / "STOP").write_text("x")
        self.assertEqual(self.gate("lt_B0L_x1_s1"), 3)

    def test_too_long_a_projection_stops(self):
        self.assertEqual(self.gate(limit=1.05), 3)
        self.assertIn("exceeds", (self.log / "STOP").read_text())

    def test_four_lanes_take_twice_as_long(self):
        self.assertEqual(self.gate(limit=1.2, job="dry2"), 0)
        (self.log / "lt_B0L_x0_s1.start").unlink()
        self.assertEqual(self.gate(limit=1.2, job="dry1"), 3)

    def test_a_main_job_needs_the_dry_jobs_times(self):
        self.assertEqual(self.gate(rates={}), 3)
        self.assertIn("no time from the dry job", (self.log / "STOP").read_text())

    def test_this_jobs_own_times_count_most(self):
        for i in range(2):
            (self.log / f"lt_B0L_x{i}_s1.start").write_text("0\n")
            (self.log / f"lt_B0L_x{i}_s1.end").write_text("7200\n")
        self.assertEqual(self.gate("lt_B0L_x2_s1", limit=3.5, now=7200.0), 3)  # 2 h so far + 2 h, not + 1 h

    def test_an_unknown_task(self):
        self.assertEqual(self.gate("lt_B0L_y_s1"), 3)


class Memory(unittest.TestCase):
    def test_readings(self):
        self.assertEqual(L.peak_kib("x\n\tMaximum resident set size (kbytes): 13802660\n"), 13802660)
        for bad in ("", "Maximum resident set size (kbytes): 0"):
            with self.assertRaises(L.Refused):
                L.peak_kib(bad)
        self.assertGreater(L.node_kib(), 1000)


if __name__ == "__main__":
    unittest.main(verbosity=1)
