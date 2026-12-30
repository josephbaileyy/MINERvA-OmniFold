"""Tests of sr_probe.py on made-up events: both jobs from the queue to the controls (LightGBM and ROOT are stand-ins; no cluster, no real file).

Run: python3 -B test_sr_probe.py
Works on test_lp_probe.py's copy of the code, in which only the inputs' folder and digests are replaced. Test D's nine runs are made there
by lp_probe itself, so the tie to them is tried for real. What is expected is typed here, not read from the code.
"""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
sys.path[:0] = [str(HERE), str(REPO / "nd-unfolding/loop_tests")]
import test_lp_probe as TL  # noqa: E402  (its stand-ins must be on the path before the project's code)
import lightgbm  # noqa: E402
import sr_design as D  # noqa: E402
import sr_probe as Q  # noqa: E402
import sr_test0 as Z  # noqa: E402

ROOT = Path(tempfile.mkdtemp(prefix="sr-probe-", dir=TL.TM.TMP.name))
FILES = ("sr_columns.py", "sr_design.py", "sr_loop.py", "sr_probe.py", "sr_test0.py", "sr_read.py")


# ------------------------------------------------------------------------------ the stand-ins, for any number of columns
def _x(self, X):
    X = np.clip(np.asarray(X, float), -1e4, 1e5)
    if self.keep is None:  # a column that never changes is left out, as trees do
        self.keep = np.flatnonzero(np.ptp(X, axis=0) > 0)
        self.scale = np.abs(X[:, self.keep]).max(0) + 1
    return np.c_[X[:, self.keep] / self.scale, np.ones(len(X))]


class _Booster(TL._Booster):
    def __init__(self, model):
        super().__init__(model.params, model.flat is not None)
        self.columns = model.columns

    def feature_importance(self, kind):
        return np.arange(self.columns)

    def num_trees(self):
        return len(self.trees)

    def dump_model(self):
        return {**super().dump_model(), "objective": "regression"}


def _wrap(cls):
    fit = cls.fit

    def fit_(self, X, y, sample_weight=None, eval_set=None, eval_sample_weight=None, eval_metric=None, callbacks=None):
        self.keep, self.columns = None, np.shape(X)[1]
        self.best_iteration_ = 7 if eval_set else None
        return fit(self, X, y, sample_weight)
    cls.fit = fit_


lightgbm._Linear._x = _x
lightgbm._Linear.booster_ = property(_Booster)
lightgbm.early_stopping = lambda n, verbose: None
_wrap(lightgbm.LGBMClassifier)
_wrap(lightgbm.LGBMRegressor)


# ------------------------------------------------------------------------------ the cloud file, in MeV and mm
def with_energies(scratch, before=TL.TM.made_up_inputs):
    """The loop tests' made-up files, whose particles now have energies above their masses, whose clusters have places, and where every event has a particle."""
    new = before(scratch)
    f = scratch / TL.L.CLOUDS[len(TL.TM.M.SCRATCH) + 1:]
    with np.load(f) as z:
        a = {k: z[k] for k in z.files}
    rng, gen, reco = np.random.default_rng(6), a["part_gen"], a["part_reco"]
    gen[:, 0, 4] = np.where(gen[:, 0, 0] > 0, gen[:, 0, 4], 2112)
    gen[:, 0, 0] = np.where(gen[:, 0, 0] > 0, gen[:, 0, 0], 2.7)
    gen[..., 0] *= 1000
    on = reco[..., 0] > 0
    reco[..., 1], reco[..., 2] = np.where(on, rng.uniform(-900, 900, on.shape), 0), np.where(on, rng.uniform(4500, 8500, on.shape), 0)
    np.savez_compressed(f, **a)
    return new


TL.TM.made_up_inputs = with_energies


# ------------------------------------------------------------------------------ the copy, with test D's runs in it
class MadeUp:
    def __init__(self):
        lp, self.d_out, said = TL.first_job()
        self.lp, self.deploy = lp, lp.deploy
        said.append(lp.call("tasks", "--run-dir", self.d_out, "--job", "trees"))
        lines, sums = lp.lines(self.d_out, "trees"), {}
        for t in lp.M.queued(self.d_out, "trees"):
            if t.kind == "plain":
                said.append(lp.call(*lines[t.tid]))
                sums[t.truth, t.seed] = TL.L.sha256_path(lp.M.product_path(self.d_out / "runs", t))
        bad = [x for x in said if x[0]]
        if bad or set(sums) != set(Q.D_RUNS):
            raise RuntimeError(f"test D's made-up runs: {bad}")
        new = self.deploy / HERE.relative_to(REPO)
        new.mkdir(parents=True)
        for n in FILES:
            (new / n).write_text((HERE / n).read_text() if (HERE / n).exists() else "")
        text = (new / "sr_probe.py").read_text()
        for a, b in ((Q.D_RUN, str(self.d_out)), (Q.CLOUDS, lp.M.CLOUDS), *((Q.D_RUNS[k], sums[k]) for k in sums), (Q.LOOP_TESTS["lp_probe.py"], TL.L.sha256_path(self.deploy / "nd-unfolding/loop_tests/lp_probe.py"))):
            assert text.count(a) == 1, a
            text = text.replace(a, b)
        (new / "sr_probe.py").write_text(text)
        ours, saved = ("lp_probe", "lp_arms", "lp_design", "lp_prep", "sr_columns", "sr_design", "sr_loop", "sr_test0"), {}
        saved, path = {n: sys.modules.pop(n, None) for n in ours}, list(sys.path)
        sys.modules.update(lp_probe=lp.M, lp_arms=lp.M.LA, lp_design=lp.M.D)
        sys.path[:0] = [str(new), str(self.deploy / "nd-unfolding/loop_tests")]
        spec = importlib.util.spec_from_file_location("sr_probe_made_up", new / "sr_probe.py")
        self.M = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(self.M)
        finally:
            for n in ours:
                sys.modules.pop(n, None)
            sys.modules.update({n: m for n, m in saved.items() if m is not None})
            sys.path[:] = path

    call = TL.MadeUp.call
    lines = TL.MadeUp.lines


RUN = {}


def deploy():
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp()
    return RUN["deploy"]


def go(d, out, job, said):
    said += [d.call("tasks", "--run-dir", out, "--job", job), d.call("preflight", "--run-dir", out, "--job", job)]
    log = out / f"log-{job}"
    (log / "tasks").mkdir(parents=True)
    if (out / "stage.json").exists():
        said.append(d.call("verify-stage", "--run-dir", out))
    else:
        said += [d.call("stage", "--run-dir", out), d.call("prepare", "--run-dir", out)]
    lines, wave, now = d.lines(out, job), 0, 0
    while True:
        rc, ids = d.call("todo", "--run-dir", out, "--job", job, "--wave", wave)
        if rc:
            break
        for tid in ids.split():
            said += [d.call("gate", "--run-dir", out, "--job", job, "--task", tid, "--t0", "0", "--limit-h", "1e9"), d.call(*lines[tid])]
            (log / f"{tid}.start").write_text(f"{now}\n")
            now += 10
            (log / f"{tid}.end").write_text(f"{now}\n")
        wave += 1
    said += [d.call("sums", "--run-dir", out, "--job", job), d.call("controls", "--run-dir", out, "--job", job)]


def finish(out, job):
    """The job script's receipt, after controls that passed."""
    (out / f"log-{job}" / "DONE").write_text(json.dumps({"job": job, "controls_pass": True, "rules_sha256": D.RULES_SHA256}))


def both(case="all"):
    if case not in RUN:
        d, out, said = deploy(), ROOT / case.replace(" ", ""), []
        said.append(d.call("manifest", "--run-dir", out))
        if case == "all":
            go(d, out, "test0", said)
        said.append(d.call("case", "--run-dir", out, "--case", case))
        go(d, out, "methods", said)
        RUN[case] = out, said
    return (deploy(), *RUN[case])


NUM = r"[0-9.]+(?:e-?[0-9]+)?"
ALLOWED = [re.compile(p) for p in (
    r'\{"out": "(?:sr|t0)_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}', r'\{"queued": \{"(?:test0|methods)": [0-9]+\}\}', r'\{"staged": 6\}', r'\{"stopped": \{\}\}',
    r'\{"control": "same-events", "pass": true, "events": 7801, "detected": [0-9]+, "fifteen_ok": true, "four_ok": true, "bad_clusters": \{.*\}, "missed_with_a_particle": [0-9.]+, '
    r'"detected_without_a_cluster": [0-9]+, "events_with_twelve_particles": [0-9]+, "z_outside_0_to_20000_mm": [0-9]+\}',
    rf'\{{"control": "[a-z0-9-]+", "pass": true, "checked": [0-9]+, "largest_deviation": {NUM}, "failed": 0\}}', r'\{"job": "(?:test0|methods)", "tasks": [0-9]+, "pass": true\}')]


class Everything(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = both()

    def load(self, kind, truth="gibuu", seed=997000):
        p = "t0" if kind in (*Z.INPUTS, "first", "counted15") else "sr"
        return Q.M.load_product(self.out / "runs" / kind / truth / f"{p}_{kind}_{truth}_s{seed}.npz")

    def test_all_ran_and_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        n = {j: {k: v["checked"] for k, v in json.loads((self.out / f"log-{j}" / "controls.json").read_text())["controls"].items()} for j in ("test0", "methods")}
        self.assertEqual(n, {"test0": {"product": 58, "inputs-139": 1, "settings": 58, "truth": 8, "sums": 8, "same-as-d": 0, "first-as-d": 8, "constant": 0},
                             "methods": {"product": 43, "inputs-139": 1, "settings": 43, "truth": 43, "sums": 43, "same-as-d": 1, "first-as-d": 0, "constant": 1}})
        self.assertEqual(len((self.out / "log-test0" / "SHA256SUMS").read_text().splitlines()), 58)

    def test_only_allowed_lines_are_printed(self):
        ids = {t.tid for j in ("test0", "methods") for t in Q.tasks_of(j, "all")}
        for _, text in self.said:
            for line in text.splitlines():
                self.assertTrue(line in ids or any(p.fullmatch(line) for p in ALLOWED), line)

    def test_each_change_does_something(self):
        for truth, kinds in (("gibuu", ("plain", "m1", "m3", "m13", "m1x")), ("neutrons", ("plain", "m1", "m3", "m13"))):
            seen = {self.load(k, truth)[0]["xsec_flat"].tobytes() for k in kinds}
            self.assertEqual(len(seen), len(kinds), truth)
        self.assertEqual(self.load("m3c")[0]["xsec_flat"].tobytes(), self.load("plain")[0]["xsec_flat"].tobytes())
        a, b = self.load("plain", "neutrons")[0], Q.M.load_product(self.d.d_out / "runs/plain/nominal/lp_plain_nominal_s997000.npz")[0]
        np.testing.assert_allclose(a["xtrue_flat"], b["xtrue_flat"], rtol=1e-9)
        self.assertFalse(np.array_equal(a["xsec_flat"], b["xsec_flat"]))

    def test_the_first_fits_sums(self):
        """Against the event file, by hand: detected events of the unfolded half, w_reco x r; and D's own sum of the first iteration."""
        import s5c_pseudo
        with np.load(self.out / "prep/weights/r_q3_s997001.npz") as z, np.load(self.out / "prep/events.npz") as e:
            j = ~z["side"]
            np.testing.assert_array_equal(z["side"], s5c_pseudo.half_mask(7801, s5c_pseudo.split_key_for(997001))[z["rows"]])
            p, _ = self.load("first", "q3", 997001)
            np.testing.assert_allclose(self.d.M.first_sums(p)["wr"], np.bincount(e["cell"][j], (e["w"] * z["r"])[j], len(p["first_wr"])), rtol=1e-12)
            q, _ = self.load("five", "q3", 997001)
            np.testing.assert_allclose(q["wr"], p["first_wr"] / 2, rtol=1e-12)
        self.assertFalse(np.allclose(p["first_wm"], p["first_wr"], rtol=1e-3))

    def test_the_columns_are_the_files_at_the_same_events(self):
        """By hand, from the columns' file and the event file: what each fit must have been given, in the loop's order."""
        import hashlib
        import s5c_pseudo
        rec = json.loads((self.out / "stage.json").read_text())
        with np.load(next(e["copy"] for e in rec["files"] if e["role"] == "of_inputs_5d"), allow_pickle=True) as z:
            det, truth = z["pass_reco"].astype(bool), z["pass_truth"].astype(bool)
        with np.load(self.out / "prep/columns.npz") as z:
            four, fifteen = z["four"], np.zeros((len(det), 15), np.float32)
            fifteen[det] = z["fifteen"]
        for seed in D.SPLITS:
            mine = ~s5c_pseudo.half_mask(len(det), s5c_pseudo.split_key_for(seed)) & truth
            got = self.load("m13", "gibuu", seed)[1]["sr"]["evidence"]["extra_columns_sha256"]
            want = {"step1 ask": fifteen[mine & det], "step2 ask": four[mine], "step2 fit": np.concatenate([four[mine]] * 2), "reg fit": four[mine & det], "reg ask": four[mine & ~det]}
            self.assertEqual({k: got[k] for k in want}, {k: hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest() for k, v in want.items()})
            swapped = self.load("m1x", "gibuu", seed)[1]["sr"]["evidence"]["extra_columns_sha256"]
            self.assertNotEqual(swapped["step1 ask"], got["step1 ask"])

    def test_one_gibuu_truth_for_all(self):
        w = [np.load(self.out / f"prep/weights/r_gibuu_s{s}.npz") for s in (997000, 997001)]
        np.testing.assert_array_equal(w[0]["r"], w[1]["r"])
        self.assertFalse(np.array_equal(w[0]["side"], w[1]["side"]))
        self.assertGreater(np.ptp(w[0]["r"]), .01)

    def test_the_order_of_the_starts(self):
        t = [x.tid for x in Q.tasks_of("test0")]
        self.assertEqual((len(t), all(x.startswith("t0_first_") for x in t[:8]), t[8]), (58, True, "t0_five15_q3_s997000"))
        self.assertEqual([len(w) for w in self.d.M.waves(self.out, "test0")], [8, 1, 49])
        self.assertEqual([x.tid for x in Q.tasks_of("methods", "3 alone")][:2], ["sr_plain_gibuu_s997000", "sr_m3c_gibuu_s997000"])

    # ------------------------------------------------------------------ damaged products and refused runs
    def damaged(self, job, kind, truth, change):
        f = self.out / "runs" / kind / truth / f"{'t0' if job == 'test0' else 'sr'}_{kind}_{truth}_s997000.npz"
        keep = f.read_bytes()
        p, meta = Q.M.load_product(f)
        change(p, meta)
        try:
            np.savez(f, meta=json.dumps(meta), **p)
            c = self.d.M.controls(self.out, job)
        finally:
            f.write_bytes(keep)
        self.assertEqual(c["pass"], all(v["pass"] for v in c["controls"].values()))
        return {k for k, v in c["controls"].items() if not v["pass"]}

    @staticmethod
    def bump(name, at=None):
        def change(p, meta):
            p[name] = p[name].copy()
            x = p[name] if at is None else p[name][at]
            i = int(np.argmax(x))
            x[i] = np.nextafter(x[i], np.inf)
        return change

    def test_changed_products_fail_their_control(self):
        b, whole = self.bump, {"product", "settings", "truth", "sums"}  # a file that isn't the task's gets no other check, and then those lack one
        self.assertEqual(self.damaged("methods", "plain", "gibuu", lambda p, m: None), set())
        self.assertEqual(self.damaged("methods", "plain", "gibuu", b("xsec_flat")), {"same-as-d", "constant"})
        self.assertEqual(self.damaged("methods", "m3c", "gibuu", b("xsec_flat")), {"constant"})
        self.assertEqual(self.damaged("methods", "m1", "neutrons", b("xtrue_flat")), {"truth"})
        self.assertEqual(self.damaged("methods", "m13", "q3", lambda p, m: m["sr"]["evidence"]["columns"].update(step1=[5] * 5)), {"settings"})
        self.assertEqual(self.damaged("methods", "m13", "q3", lambda p, m: m["sr"]["evidence"]["extra_columns_checked"].update({"reg fit": 4})), {"settings"})
        self.assertEqual(self.damaged("methods", "m13", "q3", lambda p, m: m["sr"].update(columns_sha256="0" * 64)), {"product"})
        self.assertEqual(self.damaged("methods", "m13", "q3", lambda p, m: m["sr"].update(rules_sha256="0" * 64)), whole)
        self.assertEqual(self.damaged("methods", "m1", "q3", lambda p, m: m.update(iters=4)), whole)
        self.assertEqual(self.damaged("methods", "plain", "gibuu", lambda p, m: m["code_sha256"].update({"s5n_pseudo.py": "0" * 64})), {"same-as-d"})
        self.assertEqual(self.damaged("test0", "first", "q3", b("wtpull_det", 0)), {"first-as-d"})
        self.assertEqual(self.damaged("test0", "first", "q3", lambda p, m: p.pop("first_wm")), {"product", "settings", "truth", "sums", "first-as-d"})
        self.assertEqual(self.damaged("test0", "five", "q3", lambda p, m: m["sr"]["evidence"]["settings"].update(num_leaves=31)), {"settings"})
        self.assertEqual(self.damaged("test0", "five", "q3", lambda p, m: m["sr"]["evidence"].update(held_out=3)), {"settings"})
        self.assertEqual(self.damaged("test0", "five2", "q3", lambda p, m: m["sr"]["evidence"].update(columns=5)), {"settings"})
        self.assertEqual(self.damaged("test0", "five2", "q3", lambda p, m: m["sr"].update(events_sha256="0" * 64)), {"product"})

    def test_an_extra_file_and_a_missing_one(self):
        f = self.out / "runs/plain/gibuu/x.npz"
        f.write_bytes(b"x")
        try:
            self.assertFalse(self.d.M.controls(self.out, "methods")["controls"]["product"]["pass"])
        finally:
            f.unlink()
        f = self.out / "runs/m3c/gibuu/sr_m3c_gibuu_s997000.npz"
        f.rename(f.with_suffix(".away"))
        try:
            c = self.d.M.controls(self.out, "methods")["controls"]
        finally:
            f.with_suffix(".away").rename(f)
        self.assertFalse(c["product"]["pass"] or c["constant"]["pass"])

    def test_refused_runs(self):
        tid = "sr_m13_q3_s997000"
        line, d = self.d.lines(self.out, "methods")[tid], self.d
        self.assertIn("exists", d.call(*line)[1])

        def rc(a, b):
            self.assertIn(a, line)
            return d.call(*[b if x == a else x for x in line])
        for a, b, said in ((tid, "sr_m13_q3_s997002", "not a task"), (tid, "sr_m3_q3_s997000", "out or tag"), ("997000:997000", "997001:997001", "out or tag|pseudo_seeds"),
                           ("5", "4", "iterations"), ("32", "16", "threads"), (d.M.own_digest(), "0" * 64, "not the one this queue")):
            code, text = rc(a, b)
            self.assertEqual(code, 2, text)
            self.assertRegex(text, said)
        fit = d.lines(self.out, "test0")["t0_five_q3_s997000"]
        self.assertIn("exists", d.call(*fit)[1])
        self.assertIn("no runner's arguments", d.call(*fit, "--iters", "5")[1])

    def test_a_changed_preparation_stops_a_run(self):
        d = self.d
        for name, tid, job in (("prep/columns.npz", "sr_m1_q3_s997000", "methods"), ("prep/events.npz", "t0_five_q3_s997000", "test0"),
                               ("prep/weights/r_q3_s997000.npz", "t0_five_q3_s997000", "test0")):
            f, line = self.out / name, d.lines(self.out, job)[tid]
            product = next((self.out / "runs").rglob(f"{tid}.npz"))
            keep = f.read_bytes()
            product.rename(product.with_suffix(".away"))
            try:
                with np.load(f) as z:
                    a = {k: z[k] for k in z.files}
                np.savez(f, **a, more=np.zeros(1))
                rc, text = d.call(*line)
            finally:
                f.write_bytes(keep)
                product.with_suffix(".away").rename(product)
            self.assertEqual(rc, 2, text)
            self.assertIn("is not the file that was written", text)

    def test_another_stored_run_stops_the_job(self):
        f = self.d.d_out / "runs/plain/nuwro/lp_plain_nuwro_s997001.npz"
        keep = f.read_bytes()
        try:
            f.write_bytes(keep[:-1] + b"x")
            rc, text = self.d.call("preflight", "--run-dir", self.out, "--job", "methods")
        finally:
            f.write_bytes(keep)
        self.assertEqual(rc, 2)
        self.assertIn("not the pinned one", text)

    def test_the_manifest_and_the_queue_are_checked(self):
        for name, a, b in (("case.json", '"case": "all"', '"case": "3 alone"'), ("case.json", '"case": "all"', '"case": "1 alone"'), ("case.json", Q.D.RULES_SHA256, "0" * 64), ("manifest.json", Q.D.RULES_SHA256, "0" * 64), ("queues/methods.tsv", "997000:997000", "997000:997001")):
            f = self.out / name
            keep = f.read_text()
            self.assertIn(a, keep)
            try:
                f.write_text(keep.replace(a, b, 1))
                self.assertEqual(self.d.call("preflight", "--run-dir", self.out, "--job", "methods")[0], 2, name)
            finally:
                f.write_text(keep)

    def test_failed_controls_of_the_preparation_take_runs_away(self):
        m = self.d.M
        real = m.columns_record

        def without(**what):
            return mock.patch.object(m, "columns_record", lambda run: {**real(run), **what})
        with without(four_ok=False):
            self.assertEqual({t.kind for t in m.todo(self.out, "methods")}, {"plain", "m3c", "m1", "m1x"})
            self.assertEqual(len(m.todo(self.out, "test0")), 58)
            self.assertRaises(m.Refused, m.load_columns, self.out, {"four"})
        with without(fifteen_ok=False):
            self.assertEqual({t.kind for t in m.todo(self.out, "methods")}, {"plain", "m3c", "m3"})
            self.assertEqual({t.inputs for t in m.todo(self.out, "test0")}, {"first", "five", "true"})
            self.assertRaises(m.Refused, m.load_columns, self.out, {"fifteen"})

    def test_the_gate(self):
        m, now = self.d.M, 10000.0
        run = ROOT / "gate"
        shutil.copytree(self.out / "prep", run / "prep")
        shutil.copyfile(self.out / "manifest.json", run / "manifest.json")
        log = run / "log-test0"
        log.mkdir()
        first = [t.tid for t in m.tasks_of("test0")[:8]]
        for t in first:
            self.assertEqual(m.gate(run, t, "test0", now, 1.0, now), 0)
            (log / f"{t}.end").write_text(f"{now + 200}\n")
        self.assertEqual(m.gate(run, first[0], "test0", now, 1.0, now + 200), 4)
        self.assertEqual(m.gate(run, "t0_five15_q3_s997000", "test0", now, 1.0, now + 200), 0)
        (log / "t0_five15_q3_s997000.end").write_text(f"{now + 500}\n")
        # 300 s alone counts as 450 s side by side: 49 fits in 7 rounds of 450 s, after 500 s, are 1.01 hours
        self.assertEqual(m.gate(run, "t0_five_q3_s997000", "test0", now, 1.0, now + 500), 3)
        self.assertIn("projected 1.01 h", (log / "STOP").read_text())
        (log / "STOP").unlink()
        (log / "t0_five15_q3_s997000.end").write_text(f"{now + 400}\n")
        self.assertEqual(m.gate(run, "t0_five_q3_s997000", "test0", now, 1.0, now + 400), 0)
        self.assertEqual(m.gate(run, "t0_nothing", "test0", now, 9.0, now + 400), 3)

    def test_the_limits(self):
        self.assertEqual([self.d.call("limit", "--run-dir", self.out, "--job", j)[1].strip() for j in ("test0", "methods")], ["1:00:00", "1:30:00"])


class OtherCases(unittest.TestCase):
    def test_three_alone(self):
        d, out, said = both("3 alone")
        self.assertEqual([x for x in said if x[0] != 0], [])
        self.assertEqual({f.parent.parent.name for f in (out / "runs").rglob("*.npz")}, {"plain", "m3", "m3c"})
        self.assertEqual(json.loads((out / "log-methods/controls.json").read_text())["tasks"], 15)
        self.assertEqual(d.call("limit", "--run-dir", out, "--job", "methods")[1].strip(), "0:48:00")

    def test_without_a_case_only_test_0(self):
        d, out = deploy(), ROOT / "nocase"
        self.assertEqual(d.call("manifest", "--run-dir", out)[0], 0)
        self.assertEqual((len(d.M.todo(out, "test0")), d.M.todo(out, "methods")), (58, []))
        self.assertEqual(d.call("limit", "--run-dir", out, "--job", "methods")[0], 2)

    def test_the_case_comes_later_and_once(self):
        """Test 0's queue and the manifest are the same before and after; another case is refused, the same one again changes nothing."""
        d, out = deploy(), ROOT / "later"
        for a in (("manifest",), ("tasks", "--job", "test0")):
            self.assertEqual(d.call(*a, "--run-dir", out)[0], 0)
        before = {f: f.read_bytes() for f in out.rglob("*") if f.is_file()}
        queue = d.M.queue_text(out, "test0")
        for case, rc in (("3 and 1 + 3", 0), ("3 and 1 + 3", 0), ("all", 2)):
            self.assertEqual(d.call("case", "--run-dir", out, "--case", case)[0], rc)
            self.assertEqual((d.M.case_of(out), len(d.M.todo(out, "methods"))), ("3 and 1 + 3", 32))
        self.assertEqual(d.M.queue_text(out, "test0"), queue)
        self.assertEqual({f: f.read_bytes() for f in out.rglob("*") if f.is_file() and f.name != "case.json"}, before)
        (out / "manifest.json").write_text("{}")
        self.assertEqual(d.call("case", "--run-dir", out, "--case", "3 and 1 + 3")[0], 2)


if __name__ == "__main__":
    unittest.main()
