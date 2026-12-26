"""Tests of lp_probe.py on made-up events (LightGBM, ROOT and the network are stand-ins; no cluster, no real file).

Run: python3 -B nd-unfolding/loop_tests/test_lp_probe.py
Works on a copy of the code in which only the inputs' folder and digests are replaced, as test_met_probe.py does, whose set-up
it uses. What is expected is typed here, not read from the code.
"""
import contextlib
import importlib.util
import inspect
import io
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
ND = HERE.parent
for _p in (HERE, ND / "missed_event", ND / "larger_trees"):
    sys.path.insert(1, str(_p))
import test_met_probe as TM  # noqa: E402  (its stand-ins must be on the path before the project's code)
import lightgbm  # noqa: E402
import lp_design as D  # noqa: E402
import lp_probe as L  # noqa: E402

ROOT = Path(tempfile.mkdtemp(prefix="lp-probe-", dir=TM.TMP.name))
COPIED = ("lp_arms.py", "lp_design.py", "lp_prep.py", "lp_probe.py", "lp_rules.py")
NET = '''"""A stand-in with the network's surface and its record."""
import lightgbm
import numpy as np


class NetEstimator:
    def __init__(self, **settings):
        self.settings = settings
        self._m = (lightgbm.LGBMRegressor if settings["regression"] else lightgbm.LGBMClassifier)(**settings)

    def get_params(self):
        return dict(self.settings)

    def fit(self, X, y, sample_weight=None):
        self._m.fit(X, y, sample_weight)
        sizes = (X.shape[1], *self.settings["layer_sizes"], 1)
        self.n_parameters_ = sum((a + 1) * b for a, b in zip(sizes, sizes[1:]))
        self.n_epochs_ = self.best_epoch_ = 2
        self.train_loss_ = self.validation_loss_ = [1.0, 0.5]
        self.seconds_ = 1.0
        return self

    def predict_proba(self, X):
        return self._m.predict_proba(X)

    def predict(self, X):
        return self._m.predict(X)
'''


def _linear_x(self, X):
    """The stand-in for any number of columns."""
    X = np.asarray(X, float)
    return np.c_[np.clip(X, -1, 20) / [1, 10, 3, 3, 3, 10, 10][:X.shape[1]], np.ones(len(X))]


class _Booster:
    """As many trees as asked for, the last one full; one empty tree if there was nothing to learn, as LightGBM 4.6.0 does."""
    def __init__(self, params, flat):
        self.trees = [{"num_leaves": 1}] if flat else [{"num_leaves": 2}] * (params["n_estimators"] - 1) + [{"num_leaves": params["num_leaves"]}]

    def dump_model(self):
        return {"tree_info": self.trees}


def _with_nothing_to_learn(cls, answer):
    """One target for all, or two classes with the same events and weights: the answer is then exactly that target, or a half."""
    fit, ask = cls.fit, getattr(cls, answer)

    def fit_(self, X, y, sample_weight=None):
        y, n = np.asarray(y, float), len(y) // 2
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight)
        self.flat = None
        if np.all(y == y[0]):
            self.flat = y[0]
        elif np.array_equal(y, np.repeat([0.0, 1.0], n)) and np.array_equal(w[:n], w[n:]) and np.array_equal(X[:n], X[n:]):
            self.flat = 0.5
        return fit(self, X, y, sample_weight)

    def ask_(self, X):
        out = ask(self, X)
        return out if self.flat is None else np.full_like(out, self.flat)
    cls.fit = fit_
    setattr(cls, answer, ask_)


lightgbm._Linear._x = _linear_x
lightgbm._Linear.booster_ = property(lambda self: _Booster(self.params, self.flat is not None))
_with_nothing_to_learn(lightgbm.LGBMClassifier, "predict_proba")
_with_nothing_to_learn(lightgbm.LGBMRegressor, "predict")
SMOKE = ROOT / "stubs"  # the same stand-ins for a job script's own processes
shutil.copytree(TM.STUBS, SMOKE)
with open(SMOKE / "lightgbm.py", "a") as _fh:
    _fh.write("\n\n" + inspect.getsource(_linear_x) + "\n\n" + inspect.getsource(_Booster) + "\n\n"
              + inspect.getsource(_with_nothing_to_learn) + """

_Linear._x = _linear_x
_Linear.booster_ = property(lambda self: _Booster(self.params, self.flat is not None))
_with_nothing_to_learn(LGBMClassifier, "predict_proba")
_with_nothing_to_learn(LGBMRegressor, "predict")
""")


# ============================================================================================ the made-up run
def with_clouds(scratch):
    """TM's input files, where every detected event passes the truth selection (as in the real ones), and a cloud file."""
    new = TM_INPUTS(scratch)
    files = {e["role"]: scratch / e["src"][len(TM.M.SCRATCH) + 1:] for e in TM.M.SOURCES}
    for role in ("of_inputs_5d", "bank_cv"):
        with np.load(files[role], allow_pickle=True) as z:
            a = {k: z[k] for k in z.files}
        a["pass_reco"] = a["pass_reco"] & a["pass_truth"]
        np.savez(files[role], **a)
        new[role] = L.sha256_path(files[role])
        if role == "of_inputs_5d":
            ev = a
    rng, n = np.random.default_rng(4), len(ev["w_truth"])
    reco, gen = np.zeros((n, 12, 3), np.float32), np.zeros((n, 12, 5), np.float32)
    for part in (reco, gen):
        for j in range(4):
            on = rng.random(n) < (0.7 if part is reco else 0.97) if j == 0 else part[:, j - 1, 0] > 0.2
            part[on, j, 0] = (part[on, j - 1, 0] if j else 3.0) * rng.uniform(0.3, 0.9, on.sum())
    gen[..., 4] = np.where(gen[..., 0] > 0, rng.choice([2212, 2112, 211], gen[..., 0].shape), 0)
    f = scratch / L.CLOUDS[len(TM.M.SCRATCH) + 1:]
    f.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, part_reco=reco, part_gen=gen, reco_scalars=ev["MCreco"][:, :4].astype(np.float32),
                        **{k: ev[k] for k in ("w_truth", "w_reco", "pass_reco", "pass_truth")})
    return new


TM_INPUTS, TM.made_up_inputs = TM.made_up_inputs, with_clouds


class MadeUp(TM.MadeUp):
    def __init__(self, root: Path):
        super().__init__(root)
        new = "nd-unfolding/loop_tests"
        (self.deploy / new).mkdir()
        for n in COPIED:
            shutil.copyfile(HERE / n, self.deploy / new / n)
        (self.deploy / new / "net_estimator.py").write_text(NET)
        read = HERE / "lp_read.py"
        (self.deploy / new / "lp_read.py").write_text(read.read_text() if read.exists() else "")
        for rel in L_FILES:
            (self.deploy / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.deploy / rel).write_bytes(L_FILES[rel])
        met = "nd-unfolding/missed_event/met_probe.py"
        self.clouds = self.scratch / L.CLOUDS[len(TM.M.SCRATCH) + 1:]
        self.replace(f"{new}/lp_probe.py", {L.CODE_PINS[met]: L.sha256_path(self.deploy / met), f'"{L.CLOUDS}"': f'"{self.clouds}"',
                                            f'"{L.CLOUDS_SHA256}"': f'"{L.sha256_path(self.clouds)}"'})
        ours = ("met_probe", "lt_probe", "lp_arms", "lp_design", "lp_prep", "net_estimator")
        saved, path = {n: sys.modules.pop(n, None) for n in ours}, list(sys.path)
        sys.modules["met_probe"] = self.M
        sys.path.insert(0, str(self.deploy / new))
        spec = importlib.util.spec_from_file_location("lp_probe_made_up", self.deploy / new / "lp_probe.py")
        self.M = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(self.M)
            import lp_prep, net_estimator  # noqa: F401,E401  (the copies: the code imports them only when it needs them)
            self.late = {n: sys.modules[n] for n in ("lp_prep", "net_estimator")}
        finally:
            sys.modules.update({n: m for n, m in saved.items() if m is not None})
            sys.path[:] = path
        sys.modules.update(self.late)


L_FILES = {rel: (L.REPO / rel).read_bytes() for rel in
           (*(p for p in L.CODE_PINS if "/larger_trees/" in p), "nd-unfolding/larger_trees/lt_shapes.py", L.OLD_GIBUU)}
RUN: dict = {}


def deploy():
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp(ROOT)
    return RUN["deploy"]


def go(d, out, job, said):
    """One job as its script will call it."""
    said += [d.call("tasks", "--run-dir", out, "--job", job), d.call("preflight", "--run-dir", out, "--job", job)]
    log = out / f"log-{job}"
    (log / "tasks").mkdir(parents=True)
    if job == "first":
        said += [d.call("stage", "--run-dir", out), d.call("prepare", "--run-dir", out)]
    ids = d.call("todo", "--run-dir", out, "--job", job)[1].split()
    lines = d.lines(out, job)
    for i, tid in enumerate(ids):
        said.append(d.call("gate", "--run-dir", out, "--job", job, "--task", tid, "--t0", "0", "--limit-h", "1e9"))
        said.append(d.call(*lines[tid]))
        (log / f"{tid}.start").write_text("1000.0\n")
        (log / f"{tid}.end").write_text(f"{1000 + 10 * (i + 1)}\n")
        (log / "tasks" / f"{tid}.time").write_text(f"\tMaximum resident set size (kbytes): {1000 + i}\n")
    said += [d.call("sums", "--run-dir", out, "--job", job), d.call("controls", "--run-dir", out, "--job", job)]
    if job == "first":
        import time
        said.append(d.call("rates", "--run-dir", out, "--t0", time.time() - 1800))
    return ids


def first_job():
    if "out" not in RUN:
        d, out, said = deploy(), ROOT / "out", []
        said.append(d.call("manifest", "--run-dir", out))
        RUN.update(ids=go(d, out, "first", said), out=out, said=said)
    return deploy(), RUN["out"], RUN["said"]


NUM = r"[0-9.]+(?:e-?[0-9]+)?"
ALLOWED = [re.compile(p) for p in (
    r'\{"out": "lp_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}', r'\{"queued": \{"(?:first|trees|nets)": [0-9]+\}\}',
    r'\{"staged": 6\}', r'\{"control": "same-events", "pass": true, "events": 7801\}',
    rf'\{{"control": "[a-z0-9-]+", "pass": true, "checked": [0-9]+, "largest_deviation": ({NUM}), "failed": 0, "voids": \[\]\}}',
    rf'\{{"wall_h": {NUM}, "net_seeds": [023], "peak_gib": {NUM}, "allowed_gib": {NUM}, "pass": true\}}',
    r'\{"job": "(?:first|trees|nets)", "tasks": [0-9]+, "pass": true\}')]


class FirstJob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = first_job()

    def load(self, kind, truth="gibuu", seed=997000):
        return L.M.load_product(self.out / "runs" / kind / truth / f"lp_{kind}_{truth}_s{seed}.npz")

    def test_all_ran_and_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        self.assertEqual(sorted(RUN["ids"]), sorted(f"lp_{k}_gibuu_s997000" for k in (
            "untraced", "today", "cont", "clusters", "opS", "opL", "net1s1", "net2s1", "netRs1")))
        got = json.loads((self.out / "log-first" / "controls.json").read_text())["controls"]
        self.assertEqual({k: v["checked"] for k, v in got.items()},
                         {"product": 9, "inputs-139": 1, "same-estimator": 1, "same-events": 1, "starts": 0, "settings": 9, "true-weights": 5,
                          "truth": 9, "first-iteration": 1, "sums": 8})

    def test_only_allowed_lines_are_printed(self):
        for _, text in self.said:
            for line in text.splitlines():
                self.assertTrue(any(p.fullmatch(line) for p in ALLOWED), line)

    def test_each_change_does_something(self):
        today = self.load("today")[0]["xsec_flat"]
        self.assertEqual(self.load("untraced")[0]["xsec_flat"].tobytes(), today.tobytes())
        for kind in ("cont", "clusters", "opS", "opL", "net1s1", "netRs1"):
            self.assertFalse(np.array_equal(self.load(kind)[0]["xsec_flat"], today), kind)

    def test_the_continued_run_keeps_iterations_5_and_10(self):
        p, _ = self.load("cont")
        self.assertEqual(p["wtpull_det"].shape, (10, 65856))
        self.assertEqual(p["xs_k10"].tobytes(), p["xsec_flat"].tobytes())
        self.assertNotEqual(p["xs_k5"].tobytes(), p["xs_k10"].tobytes())

    def test_the_record(self):
        lp = self.load("net2s1")[1]["lp"]
        self.assertEqual(lp["declaration_sha256"], "89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2")
        got = lp["evidence"]["models"][0]["settings"]
        self.assertEqual((got["layer_sizes"], got["epochs"], got["seed"], got["lr"], got["final_lr"]), ([128] * 4, 20, 1, 1e-3, 1e-5))
        self.assertGreater(self.load("today")[1]["lp"]["background"]["events"], 0)
        c = self.load("clusters")[1]["lp"]
        self.assertEqual((c["background"], c["evidence"]["columns"]["step1"]), ({"template_rows": 0, "events": 0.0}, [7] * 5))

    def test_the_gate(self):
        d, now = self.d.M, 5000.0
        run, log = ROOT / "gate", ROOT / "gate" / "log-first"
        log.mkdir(parents=True)
        t = "lp_today_gibuu_s997000"
        self.assertEqual(d.gate(run, t, "first", now, 1.0, now), 0)
        (log / f"{t}.end").write_text("5500\n")
        self.assertEqual(d.gate(run, t, "first", now, 1.0, now), 4)
        self.assertEqual(d.gate(run, "lp_cont_gibuu_s997000", "first", now, 0.3, now), 3)
        self.assertEqual(d.gate(run, "lp_opS_gibuu_s997000", "first", now, 9.0, now), 3)  # after a stop nothing starts

    def test_the_seeds_follow_the_cap(self):
        d, run = self.d.M, ROOT / "rates"
        (run / "log-first" / "tasks").mkdir(parents=True)
        mem = run / "meminfo"
        mem.write_text("MemTotal:       500000000 kB\n")

        def times(slower, peak=1000):
            for k, s in {**dict.fromkeys(("untraced", "today", "clusters"), 527), "cont": 1149, "opS": 230, "opL": 581, "net1s1": 780 * slower,
                         "net2s1": 2200 * slower, "netRs1": 1150 * slower}.items():
                tid = f"lp_{k}_gibuu_s997000"
                (run / "log-first" / f"{tid}.start").write_text("0\n")
                (run / "log-first" / f"{tid}.end").write_text(f"{s}\n")
                (run / "log-first" / "tasks" / f"{tid}.time").write_text(f"\tMaximum resident set size (kbytes): {peak}\n")
            r = d.rates(run, 0.8, mem)
            return r["net_seeds"], r["pass"]
        self.assertEqual([times(1), times(2.4), times(3.3)], [(3, True), (2, True), (0, False)])
        (run / "log-first-first").mkdir()  # a failed first job of 1.6 hours: then three seeds no longer fit
        (run / "log-first-first" / "a.start").write_text("0\n")
        (run / "log-first-first" / "a.end").write_text("5760\n")
        self.assertEqual(times(1), (2, True))
        shutil.rmtree(run / "log-first-first")
        self.assertEqual([times(1, 49_999_999), times(1, 50_000_001)], [(3, True), (3, False)])


class Refusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, _ = first_job()

    def test_changed_products_fail_their_control(self):
        d, runs = self.d.M, self.out / "runs"

        def damaged(kind, change, also=lambda meta: None):
            f = runs / kind / "gibuu" / f"lp_{kind}_gibuu_s997000.npz"
            keep = f.read_bytes()
            p, meta = L.M.load_product(f)
            change(p), also(meta)
            try:
                np.savez(f, meta=json.dumps(meta), **p)
                c = d.controls(self.out, ("first",))["controls"]
            finally:
                f.write_bytes(keep)
            return {k: "".join(v["voids"]) for k, v in c.items() if not v["pass"]}

        def bump(name, at=0):
            def change(p):
                p[name] = p[name].copy()
                x = p[name][at] if p[name].ndim > 1 else p[name]
                i = int(np.argmax(x))
                x[i] = np.nextafter(x[i], np.inf)
            return change
        nothing = lambda p: None  # noqa: E731
        self.assertEqual(damaged("today", nothing), {})
        self.assertEqual(damaged("untraced", bump("xsec_flat")), {"same-estimator": "ACDN"})
        self.assertEqual(damaged("cont", bump("wtpull_miss")), {"first-iteration": "C"})
        self.assertEqual(damaged("cont", bump("wtpull_miss", 1)), {})  # the second iteration may differ
        self.assertEqual(damaged("opL", bump("xtrue_flat")), {"truth": "N"})
        self.assertEqual(damaged("opS", bump("wt_det")), {"truth": "N"})

        def scale(p):
            p["wtpull_det"] = p["wtpull_det"] * (1 + 1e-6)
        self.assertEqual(set(damaged("opS", scale)), {"true-weights", "sums"})
        self.assertEqual(damaged("opL", nothing, lambda m: m["lp"]["evidence"]["models"][1].update(trees=100)), {"settings": "N"})
        self.assertEqual(damaged("net1s1", nothing, lambda m: m["lp"]["evidence"]["models"][0]["settings"].update(seed=2)), {"settings": "N"})
        self.assertEqual(damaged("clusters", nothing, lambda m: m["lp"].update(seed=997001))["product"], "D")

    def test_a_missing_and_an_extra_file(self):
        d, f = self.d.M, self.out / "runs" / "cont" / "gibuu" / "lp_cont_gibuu_s997000.npz"
        f.rename(f.with_suffix(".away"))
        try:
            c = d.controls(self.out, ("first",))["controls"]
        finally:
            f.with_suffix(".away").rename(f)
        self.assertEqual((c["product"]["voids"], c["first-iteration"]["pass"]), (list("ACDN"), False))

    def test_a_run_that_is_not_declared(self):
        tid = "lp_today_gibuu_s997000"
        line = self.d.lines(self.out, "first")[tid]

        def rc(a, b):
            self.assertIn(a, line)
            return self.d.call(*[b if x == a else x for x in line])
        self.assertIn("exists", rc("lp_today_gibuu", "lp_today_gibuu")[1])  # the product is there
        for a, b, said in ((tid, "lp_today_gibuu_s997002", "not a declared task"), ("997000:997000", "997001:997001", "pseudo_seeds"),
                           ("5", "4", "iters"), (self.d.M.own_digest(), "0" * 64, "not the one this queue")):
            code, text = rc(a, b)
            self.assertEqual(code, 2, text)
            self.assertIn(said, text)

    def test_other_events_stop_only_test_d(self):
        run = ROOT / "no-d"
        (run / "prep").mkdir(parents=True)
        (run / "prep" / "NO-D").write_text("x\n")
        self.assertEqual({t.kind for t in L.D.tasks_of("first")} - {t.kind for t in self.d.M.todo(run, "first")}, {"clusters"})
        self.assertEqual(len(self.d.M.todo(run, "trees")), 61 - 23)
        self.assertEqual((self.d.M.no_d(run), self.d.M.no_d(self.out)), ("x", None))


class Everything(unittest.TestCase):
    """All 77 runs after the first job, and the controls on all 86."""

    def test_the_other_kinds(self):
        d, out, _ = first_job()
        (out / "rates.json").exists() or self.fail("no rates")
        lines, seen = {}, set()
        for job in ("trees", "nets"):
            d.call("tasks", "--run-dir", out, "--job", job)
            for t in d.M.queued(out, job):
                seen.add(t.kind)
                lines[t] = d.lines(out, job)[t.tid]
        self.assertEqual(seen | {t.kind for t in D.FIRST}, set(D.KINDS))
        for t, argv in lines.items():
            rc, text = d.call(*argv)
            self.assertEqual(rc, 0, f"{t.tid}: {text}")
            p, meta = L.M.load_product(d.M.product_path(out / "runs", t))
            self.assertIsNone(d.M.product_problem(p, meta, t), t.tid)
            self.assertIsNone(d.M.settings_problem(meta, t), t.tid)
        whole = d.M.controls(out, ("first", "trees", "nets"))
        self.assertEqual((whole["tasks"], whole["pass"], whole["controls"]["product"]["checked"]), (86, True, 86))
        lost = whole["controls"]
        self.assertEqual((lost["starts"]["failed"], lost["starts"]["checked"]), ([], 14))
        a, b = (L.M.load_product(out / "runs" / k / "gibuu" / f"lp_{k}_gibuu_s997000.npz")[0]["xsec_flat"] for k in ("clusters", "shuffled"))
        self.assertFalse(np.array_equal(a, b))
        plain, protons = (L.M.load_product(out / "runs" / "plain" / x / f"lp_plain_{x}_s997000.npz")[0] for x in ("nominal", "protons"))
        np.testing.assert_allclose(protons["xtrue_flat"], plain["xtrue_flat"], rtol=1e-9)  # the true cross section stays
        self.assertFalse(np.array_equal(protons["xsec_flat"], plain["xsec_flat"]))
        self.nothing_to_learn(d.M, out)
        self.each_start_is_its_own(out)
        self.each_control_can_fail_the_job(d.M, out)
        self.the_parts_of_the_control_of_the_starts(d.M, out)
        self.the_two_controls_without_a_product(d.M, out)

    def load(self, out, kind, truth):
        return L.M.load_product(out / "runs" / kind / truth / f"lp_{kind}_{truth}_s997000.npz")

    def nothing_to_learn(self, m, out):
        """Fewer trees are allowed only for trees with true weights at the unchanged simulation, and only if their answer is 1."""
        def why(kind, truth, trees=None, off=None, **model):
            meta = json.loads(json.dumps(metas[kind, truth]))
            ev = meta["lp"]["evidence"]
            if trees is not None:
                model["trees"] = trees
            ev["models"][-1].update(model)
            if off is not None:
                ev["last_from_one"] = off
            return m.settings_problem(meta, m.Task(kind, truth, 997000))
        ops = {"opS": (100, 8, 2), "opL": (400, 31, 2), "opR": (400, 31, 2), "opC": (100, 8, 5)}
        metas = {(k, t): self.load(out, k, t)[1] for k in ops for t in (m.D.NOMINAL, "gibuu")}
        metas["today", m.D.NOMINAL] = self.load(out, "today", m.D.NOMINAL)[1]
        for k, (trees, leaves, n) in ops.items():
            ev = metas[k, m.D.NOMINAL]["lp"]["evidence"]
            self.assertEqual(([x["trees"] for x in ev["models"]], ev["last_from_one"]), ([1] * n, [0.0] * n), k)
            self.assertEqual(metas[k, "gibuu"]["lp"]["evidence"]["last_from_one"], [])
            for good in ({"trees": 1}, {"trees": trees}, {"trees": trees - 1, "most_leaves": leaves}, {"off": [0.0] * (n - 1) + [1e-12]}):
                self.assertIsNone(why(k, m.D.NOMINAL, **good), (k, good))
            for bad in ({"trees": 0}, {"trees": trees + 1}, {"most_leaves": leaves + 1}, {"num_leaves": leaves + 1}):
                self.assertIn("the last fit has", why(k, m.D.NOMINAL, **bad) or "", (k, bad))
            for off in ([], [0.0] * (n - 1), [0.0] * (n + 1), [2e-12] + [0.0] * (n - 1), [0.0] * (n - 1) + [2e-12], [0.0] * (n - 1) + [float("nan")]):
                for t in (1, trees):
                    self.assertIn("nothing to learn", why(k, m.D.NOMINAL, trees=t, off=off) or "", (k, off))
            for t in (1, trees - 1, trees + 1):
                self.assertIn("the last fit has", why(k, "gibuu", trees=t, off=[0.0] * n) or "", (k, t))
        self.assertIn("the last fit has", why("today", m.D.NOMINAL, trees=99, off=[0.0] * 5) or "")

    def each_start_is_its_own(self, out):
        """The starting sums of the start NuWro are those of the truth NuWro in today's run, which gets its ratio on another way.
        The start GENIE has neither NuWro's nor GiBUU's, and there are only three ratio files."""
        def sums(kind, truth, which):
            p, _ = self.load(out, kind, truth)
            return np.concatenate([p[f"{which}{off}_{s}"].ravel() for off in ("", "_off") for s in L.MA.SIDES])
        as_truth = {t: sums("today", t, "wtr") for t in ("nuwro", "gibuu")}
        for truth in ("q3", "gibuu"):
            np.testing.assert_allclose(sums("startW", truth, "wt"), as_truth["nuwro"], rtol=1e-9)
            for t, x in as_truth.items():
                self.assertGreater(np.max(np.abs(sums("startG", truth, "wt") - x)), 0.01 * np.max(x), t)

    def failing(self, m, out):
        """The controls that fail, with the tests that each voids, and the overall pass: on the first job's products and two with
        another start, which is enough for every control and much faster than all 86."""
        todo, few = m.todo, {t.tid for t in D.FIRST} | {f"lp_start{x}_gibuu_s997000" for x in "GW"}
        with mock.patch.object(m, "todo", lambda run, job: [t for t in todo(run, job) if t.tid in few]):
            c = m.controls(out, ("first", "trees"))
        self.assertEqual(c["tasks"], 11 - bool(c["stopped"]))
        return {k: "".join(v["voids"]) for k, v in c["controls"].items() if not v["pass"]}, c["pass"]

    def each_control_can_fail_the_job(self, m, out):
        """With a limit below zero one control fails and no other. Control 3 alone leaves the job's pass as it is."""
        voids = {"product": "ACDN", "inputs-139": "ACDN", "same-estimator": "ACDN", "same-events": "D", "starts": "A", "settings": "ACDN",
                 "true-weights": "N", "truth": "ACDN", "first-iteration": "C", "sums": "ACDN"}
        self.assertEqual(set(m.CONTROLS), set(voids))
        for c, lost in voids.items():
            with mock.patch.dict(m.CONTROLS, {c: -1.0}):
                self.assertEqual(self.failing(m, out), ({c: lost}, c == "same-events"))

    def the_parts_of_the_control_of_the_starts(self, m, out):
        f = out / "runs" / "startG" / "gibuu" / "lp_startG_gibuu_s997000.npz"
        keep, (today, _) = f.read_bytes(), self.load(out, "today", "gibuu")

        def one_more(p):  # another number of events
            p["n_det"] = p["n_det"].copy()
            p["n_det"][np.argmax(p["n_det"])] += 1

        def other_truth(p):  # another sum of the true weights
            p["wtr_det"] = p["wtr_det"] * (1 + 1e-6)

        def no_change(p):  # the start is today's
            p["wt_det"] = today["wt_det"]
        for change in (one_more, other_truth, no_change):
            p, meta = L.M.load_product(f)
            change(p)
            try:
                np.savez(f, meta=json.dumps(meta), **p)
                bad, ok = self.failing(m, out)
            finally:
                f.write_bytes(keep)
            self.assertEqual((bad.get("starts"), ok), ("A", False), change.__name__)
        self.assertEqual(self.failing(m, out), ({}, True))

    def the_two_controls_without_a_product(self, m, out):
        with mock.patch.object(m.M, "check_139", side_effect=m.Refused("x")):
            self.assertEqual(self.failing(m, out), ({"inputs-139": "ACDN"}, False))
        why = out / "prep" / "NO-D"
        why.write_text("made up\n")
        try:
            self.assertEqual(self.failing(m, out), ({"same-events": "D"}, True))
            self.assertEqual(m.controls(out, ("first",))["stopped"], {"D": "made up"})
        finally:
            why.unlink()


if __name__ == "__main__":
    unittest.main()
