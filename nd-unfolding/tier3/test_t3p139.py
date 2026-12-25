"""Tests of t3p139_probe.py: Tier 3's program at 139.57 MeV gives what the 135 MeV program gives, and its controls can fail.

    nice -n 19 python3 -B nd-unfolding/tier3/test_t3p139.py [-v]          (needs numpy and scipy)

    T3P139_LIGHTGBM=1 ... python3 -B nd-unfolding/tier3/test_t3p139.py RealLightGBM       (C-PAIR with the real LightGBM, about a minute)

No LightGBM, no ROOT, no cluster, no real event file: the two packages are stand-ins, the events, weights and ratios are made up. The hybrid's real file is
only hashed (as a pinned file), never read. Everything runs through the project's own s5p_nullexp.py and unfolding loop.
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND, REPO = HERE.parent, HERE.parents[1]
TMP = tempfile.TemporaryDirectory(prefix="t3p139-test-")
ROOT = Path(TMP.name).resolve()
(ROOT / "stubs").mkdir()
(ROOT / "stubs/ROOT.py").write_text("class gROOT:\n    SetBatch = staticmethod(lambda flag: None)\n")
REAL = os.environ.get("T3P139_LIGHTGBM") == "1"
STAND_IN = '''"""Deterministic smooth stand-ins with LightGBM's surface."""
import numpy as np


class _Linear:
    def __init__(self, **params):
        self.params = dict(params)

    def get_params(self, deep=True):
        return dict(self.params)

    def set_params(self, **params):
        self.params.update(params)
        return self

    def _x(self, X):
        return np.c_[np.clip(np.asarray(X, float), -1, 20) / [1, 10, 3, 3, 3], np.ones(len(X))]

    def fit(self, X, y, sample_weight=None):
        w = np.ones(len(X)) if sample_weight is None else np.sqrt(np.asarray(sample_weight, float))
        self.coef = np.linalg.lstsq(self._x(X) * w[:, None], np.asarray(y, float) * w, rcond=None)[0]
        return self


class LGBMClassifier(_Linear):
    def predict_proba(self, X):
        p = 1 / (1 + np.exp(-np.clip(3 * (self._x(X) @ self.coef) - 1.5, -5, 5)))
        return np.column_stack([1 - p, p])


class LGBMRegressor(_Linear):
    def predict(self, X):
        return 1.0 + 0.3 * np.tanh(self._x(X) @ self.coef + 0.2 * np.sin(np.asarray(X, float)[:, 0]))
'''
if not REAL:
    (ROOT / "stubs/lightgbm.py").write_text(STAND_IN)
sys.path[:0] = [str(ROOT / "stubs"), str(HERE), str(ND), str(ND / "joint139")]
PROGRAM = Path(os.environ.get("T3P139_PROGRAM", HERE / "t3p139_probe.py"))  # t3p139_mutation.py gives a copy with one fault
spec = importlib.util.spec_from_loader("t3p139_probe", importlib.machinery.SourceFileLoader("t3p139_probe", str(HERE / "t3p139_probe.py")))
N = importlib.util.module_from_spec(spec)
sys.modules["t3p139_probe"] = N
exec(compile(PROGRAM.read_text(), str(HERE / "t3p139_probe.py"), "exec"), N.__dict__)  # as if it lay in this folder, so that it finds its neighbours
import estimator_stability_probe as esp  # noqa: E402
import noatime139  # noqa: E402
import nullexp139  # noqa: E402  (the program that made the five comparison files)
import pvl_lib  # noqa: E402

T, P, R = N.T, N.P, N.ratios139
AXES = ("pt", "pz", "eavail", "q3", "W")
EDGES = [np.asarray(pvl_lib.FINE[a], float) for a in AXES]
SHAPE = tuple(len(e) - 1 for e in EDGES)
ARMS = ("B0", "MU", "MW", "MO", "SO", "OP")
SPLITS = (2170400, 2170401, 2170402, 2170403, 2170404)  # typed here, not read from the program
OLD_SPLITS = (991000, 994001, 994002, 994003, 994004)
DECLARED = {(a, "A7_gibuu", s) for a in ARMS for s in SPLITS} | {(a, "q3", SPLITS[0]) for a in ARMS}
OPENED = set()


def points(cells, rng):
    idx = np.unravel_index(np.asarray(cells), SHAPE)
    lo = np.column_stack([EDGES[k][i] for k, i in enumerate(idx)])
    hi = np.column_stack([np.minimum(EDGES[k][i + 1], EDGES[k][i] + 3.0) for k, i in enumerate(idx)])
    return lo + (hi - lo) * rng.uniform(0.05, 0.95, lo.shape)


class MadeUp:
    """Made-up events, background and cv.npz, one made-up hybrid in the 135 MeV and in the 139.57 MeV format, and the settings that point there."""

    def __init__(self, d: Path):
        self.d = d
        d.mkdir()
        rng = np.random.default_rng(11)
        fm, at = T._fine_map(), np.unravel_index(np.arange(int(np.prod(SHAPE))), SHAPE)
        cells = rng.choice(np.flatnonzero((fm >= 0) & (at[1] < 12) & (at[2] < 6) & (at[3] < 6) & (at[4] < 5)), 40, replace=False)
        rare = next(c for c in np.flatnonzero(fm == fm[cells[0]]) if c not in cells)  # a fine cell with 12 events, in a reporting cell with many
        gen = np.vstack([points(rng.choice(cells, 2988), rng), points([rare] * 12, rng), np.full((2801, 5), -9999.0)]).astype(np.float32)  # 2,801 sentinel rows: the bank's check
        n = len(gen)
        gen = gen[rng.permutation(n)]
        none = gen[:, 0] < -9000
        reco = np.where(none[:, None], points(rng.choice(cells, n), rng), gen * rng.normal(1, 0.05, gen.shape)).astype(np.float32)
        pt, pr, wt = rng.uniform(size=n) < 0.97, rng.uniform(size=n) < 0.6, rng.uniform(0.5, 1.5, n)
        made, _ = np.histogramdd(gen[pt].astype(float), bins=EDGES, weights=wt[pt])
        bkg, measured = points(rng.choice(cells, 600), rng).astype(np.float32), reco[:50].copy()
        self.events, self.bkg, self.cv = d / "events.npz", d / "bkg.npz", d / "cv.npz"
        np.savez(self.events, MCgen=gen, MCreco=reco, measured=measured, pass_reco=pr, pass_truth=pt, w_truth=wt, w_reco=wt * rng.uniform(0.9, 1.1, n),
                 measured_weights=np.ones(50), denom_nd=made * 1.4, flux=rng.uniform(1, 2, 14) * 1e-4, data_pot=1e21, n_nucleons=1e30, nedges=5,
                 axes=np.array(AXES[2:]), **{f"edges_{i}": e for i, e in enumerate(EDGES)})
        np.savez(self.bkg, bkg_reco=bkg, bkg_w=rng.uniform(0.1, 0.5, 600), bkg_nd=np.zeros(SHAPE))
        np.savez(self.cv, MCgen=np.where(none[:, None], np.nan, gen), MCreco=reco, pass_reco=pr, pass_truth=pt, measured=measured, bkg_cols=bkg)
        rho = rng.uniform(0.5, 1.8, int(np.prod(SHAPE)))
        self.old, self.new, self.array = self.hybrid("plain", rho)                                    # no ratio is 0, as at 135 MeV
        _, self.new0, self.array0 = self.hybrid("zero", np.where(np.arange(rho.size) == rare, 0, rho))  # 12 events have the weight 0
        _, self.new_big, self.array_big = self.hybrid("big", np.where(np.isin(np.arange(rho.size), cells[:12]), 0, rho))  # hundreds have it
        self.inputs = (self.events, self.bkg, self.cv, self.new0, self.array0)

    def hybrid(self, name, rho):
        """One made-up hybrid: the 135 MeV file, the 139.57 MeV file and the array both name."""
        d = self.d / name
        d.mkdir()
        old, new, array = d / "null-gibuu_cv-F.json", d / "F-gibuu_cv-139.json", d / "rho-F-gibuu_cv-139.npz"
        np.savez(array, rho=rho)
        both, sums = {"label": "made up", "fine_edges": [e.tolist() for e in EDGES]}, R.receipt_products()
        old.write_text(json.dumps({"schema": "s5p-fine-ratio/1", **both, "rho_npz": {"path": "/elsewhere/rho.npz", "sha256": T.sha256_path(array)}}))
        new.write_text(json.dumps({
            "schema": "s5p-fine-ratio/2", **both, "rho_npz_def139": {"path": array.name, "sha256": T.sha256_path(array)},
            "eavail_definition": {"name": "139", "mass_pi_pm_gev": 0.13957}, "order3_receipt": {"sha256": R.RECEIPT_SHA}, "name": "F-gibuu_cv",
            "build": {"kind": "fine", "merge": 1}, "numerator": {"sha256": sums[R.GIBUU]}, "denominator": {"sha256": sums[R.MNVTUNE]},
            "stats": {"remainder_counted_as_0": [], "changed_by_the_remainder_rule": [], "coarse_cells_reverted_to_coarse": 0},
            "one_value_cells": {w: [] for w in R.WAYS}}))
        return old, new, array

    def settings(self, splits=SPLITS, hybrid=None):
        """The new program pointed at the made-up files; with ``splits``, at other splits. Nothing in its code is loosened."""
        def file(p):
            return str(p), T.sha256_path(p)
        new, array = hybrid or (self.new0, self.array0)
        pins = {**{k: v for k, v in N.CODE_PINS.items() if k not in (N.HYBRID, N.HYBRID_ARRAY)}, **dict([file(new), file(array)])}
        jobs = {j: [(a, t, splits[SPLITS.index(s)]) for a, t, s in tasks] for j, tasks in N.JOBS.items()}
        return mock.patch.multiple(N, EVENTS=file(self.events), BACKGROUND=file(self.bkg), BANK_CV=file(self.cv), HYBRID=str(new),
                                   HYBRID_ARRAY=str(array), CODE_PINS=pins, SPLITS=splits, JOBS=jobs)

    def run_dir(self, name: str) -> Path:
        out = self.d / name
        (out / "bank").mkdir(parents=True)
        (out / "bank/cv.npz").symlink_to(self.cv)
        return out


def quietly(call):
    """(return code, stdout, stderr)"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = call()
        except SystemExit as e:
            rc = e.code
    return rc, out.getvalue(), err.getvalue()


def old_run(m: MadeUp, out: Path, arm: str, truth: str, split: int, hybrid=None):
    """The 135 MeV program: ``t3p_probe.run`` without its pin check (its pins are those of 2026-11), on the hybrid in the 135 MeV format."""
    json_file, array = hybrid or (m.old, m.array)
    rows = {"A7_gibuu": ("A7_gibuu", str(json_file), None, None, None), "q3": esp.CLOSURES[4]}
    a = type("Paths", (), dict(npz=m.events, expect_npz_sha256=T.sha256_path(m.events), bkg=m.bkg, expect_bkg_sha256=T.sha256_path(m.bkg),
                               bank=out / "bank", detector_dir=out / "none", runs=out / "runs"))
    import s5p_nullexp
    with mock.patch.object(P, "closure_spec", rows.__getitem__):
        argv = T.runner_argv(a, arm, truth, split)
        with T.install(arm, truth, {T.sha256_path(array): array}), esp.pvl_truth():
            return s5p_nullexp.main(argv)


def load(path):
    with np.load(path, allow_pickle=False) as z:
        arrays = {k: np.asarray(z[k]) for k in z.files}
    return arrays, json.loads(str(arrays.pop("meta")))


def closed_files(m: MadeUp, where: Path, splits=SPLITS):
    """The five comparison files, made by the joint test's own program with its own settings for the half-simulation runs."""
    bank = m.d / "whole-bank"
    bank.mkdir()
    (bank / "cv.npz").symlink_to(m.cv)
    for b, k in nullexp139.BANDS.items():
        for i in range(k):
            (bank / f"{b}_{i}_bkgw.npy").touch()
    with mock.patch.object(R, "EVENTS_SHA", T.sha256_path(m.events)):
        rc = quietly(lambda: nullexp139.main(["--npz", str(m.events), "--bkg", str(m.bkg), "--bank", str(bank), "--detector-dir", str(bank), "--hypothesis",
                                              str(m.new0), "--out", str(where), "--expect-bkg-sha256", T.sha256_path(m.bkg), "--flux-weights", "equal",
                                              "--development", "half", "--pseudo-seeds", f"{splits[0]}:{splits[-1]}", "--tag", "pair_gibuu_cv_half",
                                              "--threads", "32"]))
    assert rc[0] == 0, rc
    return {s: T.sha256_path(where / f"pair_gibuu_cv_half_s{s}.npz") for s in splits}


STATE = {}


def made_up() -> MadeUp:
    if "m" not in STATE:
        os.chdir(REPO)
        STATE["m"] = MadeUp(ROOT / "made-up")
    return STATE["m"]


def full_run():
    """All 36 unfoldings and the three comparisons through ``main``, as the jobs call it, with every read as in a job (noatime139)."""
    if "said" not in STATE:
        m = made_up()
        out, pairs = m.run_dir("run"), m.d / "pairs"
        sums = closed_files(m, pairs)
        real = noatime139._opener

        def opener(path, flags):
            OPENED.add(os.path.realpath(os.fsdecode(path)))
            return real(path, flags)
        said = {}
        with m.settings(), mock.patch.object(N, "PAIRS", sums), mock.patch.object(noatime139, "_opener", opener):
            for p in m.inputs + tuple(pairs.glob("*.npz")):
                os.utime(p, ns=(10**18, p.stat().st_mtime_ns))  # an access time that a normal read would move
            before = {p: p.stat().st_atime_ns for p in m.inputs + tuple(pairs.glob("*.npz"))}
            undo = noatime139.install()
            try:
                for line in N.task_lines():
                    name, job, arm, truth, split = line.split("\t")
                    said[name] = quietly(lambda: N.main(["run", "--run-dir", str(out), "--arm", arm, "--truth", truth, "--split", split]))
                for job in N.JOBS:
                    more = ["--pairs", str(pairs)] if job == "first" else []
                    said[job] = quietly(lambda: N.main(["compare", "--run-dir", str(out), "--job", job, *more]))
            finally:
                undo()
        STATE.update(said=said, out=out, pairs=pairs, sums=sums, atimes=(before, {p: p.stat().st_atime_ns for p in before}))
    return STATE


class Design(unittest.TestCase):
    def test_the_36_unfoldings_in_three_jobs(self):
        tasks = [t for job in N.JOBS.values() for t in job]
        self.assertEqual((len(tasks), set(tasks)), (36, DECLARED))
        self.assertEqual({j: len(v) for j, v in N.JOBS.items()}, {"first": 8, "tilt": 8, "splits": 20})
        self.assertEqual({t for t in N.JOBS["first"] if t[0] == "B0"}, {("B0", "A7_gibuu", s) for s in SPLITS})
        self.assertEqual({t for t in tasks if t[1] == "q3"} - set(N.JOBS["tilt"]), set())
        listed = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/true-weights-139-20261225/tasks-truew139.tsv"
        self.assertEqual(listed.read_text().splitlines(), N.task_lines())

    def test_the_time_limits(self):
        """Tier 3's rule: 6,000 s for 50 iterations, 600 s for 2, eight at a time, at most 0.9 of the limit; the first job has 0.25 h more for its checks."""
        for job, tasks in N.JOBS.items():
            seconds = [T.TASK_S[N.A.ITERS[t[0]]] for t in tasks]
            self.assertEqual(seconds, sorted(seconds, reverse=True))
            self.assertLessEqual(P.pack(seconds) / 3600 / 0.9 + (0.25 if job == "first" else 0), N.JOB_LIMIT_H[job], job)
        self.assertEqual(sum(N.JOB_LIMIT_H.values()), 8.25)

    def test_tier_3s_own_files_are_the_ones_that_ran(self):
        for name, sha in (("t3p_probe.py", "e27bf07a3e2c60320a749355eaedceed5a36574d2d8fa83675bd4b4721985bd2"),
                          ("t3p_arms.py", "4a685bde238dcc6dc25e9b1121029994f33becafab486cbec1a7bf846206bf84")):
            self.assertEqual(T.sha256_path(HERE / name), sha)
            self.assertEqual(N.CODE_PINS[f"nd-unfolding/tier3/{name}"], sha)

    def test_the_arguments_are_the_joint_tests_but_for_the_iterations(self):
        """What must match for C-PAIR: configuration R, seed 42, 32 threads, half of the simulation, no fluctuation, the same files."""
        for arm, truth, s in DECLARED:
            argv = N.runner_argv(Path("/run"), arm, truth, s)
            opts = {a: b for a, b in zip(argv, argv[1:]) if a.startswith("--")}
            self.assertEqual({k: opts[k] for k in ("--config", "--threads", "--mc-fraction", "--iters", "--pseudo-seeds")},
                             {"--config": "R", "--threads": "32", "--mc-fraction": "half", "--iters": "2" if arm == "OP" else "50", "--pseudo-seeds": f"{s}:{s}"})
            self.assertTrue({"--no-nuisance", "--expectation"} <= set(argv))
            self.assertNotIn("--capacity", argv)
            self.assertEqual((opts["--npz"], opts["--expect-npz-sha256"], opts["--bkg"], opts["--expect-bkg-sha256"]), (*N.EVENTS, *N.BACKGROUND))
            self.assertEqual((opts["--hypothesis"], opts.get("--alternative-truth"), opts.get("--alternative-amplitude")),
                             (N.HYBRID, None, None) if truth == "A7_gibuu" else (esp.NULL_J_MNVTUNE, "q3_given_eavail_w", "0.3"))

    def test_the_pins(self):
        P.check_pins(N.CODE_PINS)
        self.assertEqual(N.CODE_PINS[N.HYBRID], "b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee")
        self.assertEqual(N.EVENTS[1], R.EVENTS_SHA)
        listed = dict(reversed(ln.split()) for ln in (REPO / "docs/orchestration/state/v2-20261130/closure139-20261222/half-80.sha256").read_text().splitlines())
        self.assertEqual(N.PAIRS, {s: listed[f"run/pairs/gibuu_cv-half/pair_gibuu_cv_half_s{s}.npz"] for s in SPLITS})

    def test_the_input_files_and_the_rules_are_the_ones_on_record(self):
        """The three cluster files' paths and sums against two records of the runs that used them before, and the rules' sums against the rules."""
        v2, recorded = REPO / "docs/orchestration/state/v2-20261130", {}

        def collect(x):
            if isinstance(x, dict) and {"path", "sha256"} <= set(x):
                recorded.setdefault(x["path"], set()).add(x["sha256"])
            for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
                collect(y)
        for name in ("binding-2k/config-139.json", "binding-u1/config-ua-lane6.json"):
            collect(json.loads((v2 / "eavail139" / name).read_text()))
        for path, sha in (N.EVENTS, N.BACKGROUND, N.BANK_CV):
            self.assertEqual(recorded.get(path), {sha}, path)
        self.assertEqual(N.RULES_SHA256, {p.name: T.sha256_path(p) for p in (v2 / "true-weights-139-20261225").glob("TRUE-WEIGHTS-139*.md")})

    def test_the_tilts_base_file_changes_no_weight(self):
        """It is a 135 MeV file. Its ratios are all exactly 1, and so is every weight made from it."""
        hyp = N.closure_spec("q3")[1]
        self.assertIn(hyp, N.CODE_PINS)
        ratio = json.loads((REPO / hyp).read_text())
        self.assertEqual((len(ratio["rho"]), set(ratio["rho"]), ratio["preserve_total"]), (243, {1.0}, False))
        with np.load(made_up().events) as z:
            gen, wt = z["MCgen"], z["w_truth"]
        self.assertTrue(T.same(np.asarray(N.s5p_truths.hypothesis_weight(gen, EDGES, wt, ratio), float), np.ones(len(gen)))["pass"])


class SameAs135(unittest.TestCase):
    """The change alters nothing: the same made-up events, splits and ratios through the 135 MeV program and through the new one."""

    @classmethod
    def setUpClass(cls):
        cls.m = made_up()
        cls.old, cls.new, cls.again = (cls.m.run_dir(n) for n in ("old", "new", "again"))
        cls.tasks = [(a, t, OLD_SPLITS[0]) for a in ARMS for t in T.TRUTHS] + [("B0", "A7_gibuu", OLD_SPLITS[1])]
        for t in cls.tasks:
            assert quietly(lambda: old_run(cls.m, cls.old, *t))[0] == 0, t
        with cls.m.settings(OLD_SPLITS, (cls.m.new, cls.m.array)):
            for t in cls.tasks:
                rc = quietly(lambda: N.run(cls.new, *t))
                assert rc[0] == 0, (t, rc)
        assert quietly(lambda: old_run(cls.m, cls.again, *cls.tasks[0]))[0] == 0

    def test_every_array_is_the_same_bit_for_bit(self):
        for t in self.tasks:
            (a, ma), (b, mb) = (load(T.product_path(d / "runs", *t)) for d in (self.old, self.new))
            self.assertEqual(sorted(a), sorted(b))
            for k in a:
                self.assertTrue(T.same(a[k], b[k])["pass"], (t, k))
            self.assertEqual({k: v for k, v in ma["tier3"].items() if k != "code_sha256"},
                             {k: v for k, v in mb["tier3"].items() if k not in ("code_sha256", "rules_sha256", "eavail_definition", "bank_cv_sha256", "zero_weight_events", "zero_weight_change")})
            self.assertEqual((mb["tier3"]["zero_weight_events"], mb["tier3"]["zero_weight_change"]), (0, [0.0] * 16))
            for x in (ma, mb):
                x["refinement"].pop("seconds", None)
            differ = {k for k in ma if ma[k] != mb[k]}
            self.assertLessEqual(differ, {"tier3", "hypothesis", "seconds_unfold"} if t[1] == "A7_gibuu" else {"tier3", "seconds_unfold"})

    def test_the_comparison_can_tell_products_apart(self):
        a, b, c = (load(T.product_path(self.new / "runs", *t))[0] for t in (("B0", "A7_gibuu", OLD_SPLITS[0]), ("MU", "A7_gibuu", OLD_SPLITS[0]), ("B0", "q3", OLD_SPLITS[0])))
        self.assertFalse(T.same(a["xsec_flat"], b["xsec_flat"])["pass"])
        self.assertFalse(T.same(a["xtrue_flat"], c["xtrue_flat"])["pass"])

    def test_the_old_program_is_untouched_afterwards(self):
        a, b = (load(T.product_path(d / "runs", *self.tasks[0]))[0] for d in (self.old, self.again))
        self.assertTrue(all(T.same(a[k], b[k])["pass"] for k in a))
        self.assertEqual((T.PRIMARY_SEED, T.FLOOR_SEEDS, P.closure_spec("A7_gibuu")[1]), (991000, OLD_SPLITS[1:], esp.NULL_F["gibuu_cv"]))

    def test_the_old_program_refuses_the_new_format(self):
        """Why there is a new program at all."""
        with self.assertRaisesRegex(ValueError, "not a generator-null ratio file"):
            old_run(self.m, self.m.run_dir("refused"), "B0", "A7_gibuu", OLD_SPLITS[0], (self.m.new, self.m.array))

    def test_the_old_program_refuses_a_weight_of_0(self):
        """Why clarification 1 is needed, for B0 as well."""
        with self.assertRaisesRegex(T.A.TraceError, "finite positive"):
            old_run(self.m, self.m.run_dir("refused-0"), "B0", "A7_gibuu", OLD_SPLITS[0], (self.m.new0.with_name("null-gibuu_cv-F.json"), self.m.array0))


class FullRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = full_run()

    def test_every_unfolding_ran_and_prints_only_its_name_and_time(self):
        for name in (T.task_id(*t) for t in DECLARED):
            rc, out, err = self.s["said"][name]
            self.assertEqual((rc, err), (0, ""), name)
            self.assertRegex(out, rf'\A{{"out": "{name}\.npz", "rc": 0, "seconds": [0-9.]+}}\n\Z')
        self.assertEqual(len(list((self.s["out"] / "runs").rglob("*.npz"))), 36)

    def test_the_comparisons_pass_and_print_only_names_answers_and_counts(self):
        want = {"first": [f"pair_gibuu_cv_half_s{s}.npz equal" for s in SPLITS] + [f"truth t3p_{a}_A7_gibuu_s2170400.npz equal" for a in ("MU", "MW", "MO")],
                "tilt": [f"truth t3p_{a}_q3_s2170400.npz equal" for a in ARMS] + [f"truth t3p_{a}_A7_gibuu_s2170400.npz equal" for a in ("SO", "OP")],
                "splits": [f"truth t3p_{a}_A7_gibuu_s{s}.npz equal" for a in ARMS[1:] for s in SPLITS[1:]]}
        for job, lines in want.items():
            lines += [f"{T.task_id(*t)}.npz events with weight 0: {self.zeros(*t[1:])}, C-ZERO ok" for t in N.JOBS[job]]
            rc, out, err = self.s["said"][job]
            self.assertEqual((rc, err, sorted(out.splitlines())), (0, "", sorted(lines)), job)

    @staticmethod
    def zeros(truth, split):
        """The events with weight 0 on the unfolding half, counted here from the made-up files."""
        if truth != "A7_gibuu":
            return 0
        import s5c_pseudo
        m = made_up()
        with np.load(m.events) as z, np.load(m.array0) as a:
            gen, pt, zero = z["MCgen"].astype(float), z["pass_truth"], int(np.flatnonzero(a["rho"] == 0)[0])
        inside = np.all([(gen[:, k] >= e[i]) & (gen[:, k] < e[i + 1]) for k, (e, i) in enumerate(zip(EDGES, np.unravel_index(zero, SHAPE)))], axis=0)
        return int(np.sum(inside & pt & ~s5c_pseudo.half_mask(len(gen), s5c_pseudo.split_key_for(split))))

    def test_c_zero_in_the_products(self):
        """The recorded change is 1e-4 times these events' share of the cell, and MO and OP gave them 1e-4."""
        for s in SPLITS:
            n = self.zeros("A7_gibuu", s)
            self.assertGreater(n, 0)
            for arm in ARMS:
                t3 = load(T.product_path(self.s["out"] / "runs", arm, "A7_gibuu", s))[1]["tier3"]
                change = np.array(t3["zero_weight_change"])
                self.assertEqual((t3["zero_weight_events"], np.count_nonzero(change)), (n, 1))
                self.assertTrue(1e-8 < change.max() < 1e-5, change.max())

    def test_only_the_tracer_gets_the_replacement_for_0(self):
        """The recorder keeps the 0, in its weights and in the true cross sections that it has already taken from them."""
        m, seen = made_up(), []

        def spy(unf_in, rec, seed, threads, iters, arm, r_rows):
            rows = np.asarray(unf_in["pass_truth"], bool)
            seen.append((int(np.sum(rec.r == 0)), int(np.sum(r_rows[rows] == 0)), int(np.sum(r_rows[rows] == 1e-4)), T.same(rec.out["fn_true_A"], rec.fn(rec.wt * rec.r))["pass"],
                         T.same(np.where(rec.r == 0, 1e-4, rec.r), r_rows[rows])["pass"]))
            raise P.Refused("seen")
        with m.settings(), mock.patch.object(T.A, "traced_unfold_arm", spy):
            rc = quietly(lambda: N.run(m.run_dir("spy"), "MO", "A7_gibuu", SPLITS[0]))
        self.assertEqual((rc[0], rc[2]), (2, "refusing: seen\n"))
        n = self.zeros("A7_gibuu", SPLITS[0])
        self.assertEqual(seen, [(n, 0, n, True, True)])

    def test_no_read_moved_an_access_time(self):
        before, after = self.s["atimes"]
        self.assertEqual(len(before), 10)
        self.assertEqual(before, after)
        with open(made_up().events, "rb") as f:  # control: this file system does move it on a normal read
            f.read(1)
        self.assertNotEqual(made_up().events.stat().st_atime_ns, before[made_up().events])

    def test_every_project_file_the_run_used_is_pinned(self):
        """Every loaded module of the project and every other project file that was opened; only this program can't pin itself."""
        loaded = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)} | {Path(p) for p in OPENED}
        seen = {str(p.relative_to(REPO)) for p in loaded if p.is_relative_to(REPO)}
        own = {"nd-unfolding/tier3/t3p139_probe.py", "nd-unfolding/tier3/test_t3p139.py", "nd-unfolding/joint139/nullexp139.py"}
        self.assertEqual(seen - own, set(N.CODE_PINS) - {N.HYBRID, N.HYBRID_ARRAY})

    def test_the_products_record(self):
        for arm, truth, s in DECLARED:
            arrays, meta = load(T.product_path(self.s["out"] / "runs", arm, truth, s))
            t3 = meta["tier3"]
            self.assertEqual((t3["schema"], t3["arm"], t3["truth"], t3["iters"], meta["pseudo_seed"]), ("t3-pipeline-tests/1", arm, truth, 2 if arm == "OP" else 50, s))
            self.assertEqual(t3["eavail_definition"], {"name": "139", "mass_pi_pm_gev": 0.13957})
            self.assertEqual(t3["code_sha256"], {n: T.sha256_path(HERE / n) for n in ("t3p_probe.py", "t3p_arms.py", "t3p139_probe.py")})
            self.assertEqual(arrays["X16_push"].shape, (t3["iters"], 16))
            self.assertEqual("xs_k5" in arrays, arm != "OP")


class ControlsCanFail(unittest.TestCase):
    def setUp(self):
        self.s = full_run()
        self.out = ROOT / f"tampered-{self._testMethodName}"
        shutil.copytree(self.s["out"], self.out, symlinks=True)
        self.pairs = ROOT / f"pairs-{self._testMethodName}"
        shutil.copytree(self.s["pairs"], self.pairs)
        self.sums = dict(self.s["sums"])

    def compare(self, job="first"):
        with made_up().settings(), mock.patch.object(N, "PAIRS", self.sums):
            rc, out, err = quietly(lambda: N.main(["compare", "--run-dir", str(self.out), "--job", job, *(["--pairs", str(self.pairs)] if job == "first" else [])]))
        for line in out.splitlines():
            self.assertRegex(line, r"\A(((truth t3p_[A-Z0-9]+_(A7_gibuu|q3)|pair_gibuu_cv_half)_s\d{7}\.npz (not )?equal)|"
                                   r"(t3p_[A-Z0-9]+_(A7_gibuu|q3)_s\d{7}\.npz events with weight 0: (\d+, C-ZERO (ok|above limit)|unknown, C-ZERO unreadable)))\Z")
        self.zero = [ln for ln in out.splitlines() if "C-ZERO" in ln and not ln.endswith("ok")]
        self.assertEqual(err, "")
        return rc, [ln.rsplit(".npz", 1)[0] for ln in out.splitlines() if ln.endswith("not equal")]

    def edit(self, path, **change):
        with np.load(path) as z:
            arrays = {k: np.asarray(z[k]) for k in z.files}
        np.savez(path, **{k: change[k](v) if k in change else v for k, v in arrays.items()})

    def ours(self, arm="B0", truth="A7_gibuu", split=SPLITS[0]):
        return T.product_path(self.out / "runs", arm, truth, split)

    @staticmethod
    def one_ulp(x):
        x = x.copy()
        k = np.flatnonzero(x)[3]
        x[k] = np.nextafter(x[k], np.inf)
        return x

    def test_one_ulp_in_our_fifth_iteration(self):
        for s in (SPLITS[0], SPLITS[3]):
            self.edit(self.ours(split=s), xs_k5=self.one_ulp)
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{s}" for s in (SPLITS[0], SPLITS[3])]))

    def test_one_ulp_in_our_truth(self):
        self.edit(self.ours(split=SPLITS[2]), xtrue_flat=self.one_ulp)
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{SPLITS[2]}"]))

    def test_one_ulp_in_a_closed_file_with_its_sum_renewed(self):
        for s, key in ((SPLITS[1], "xsec_flat"), (SPLITS[4], "xtrue_flat")):
            p = self.pairs / f"pair_gibuu_cv_half_s{s}.npz"
            self.edit(p, **{key: self.one_ulp})
            self.sums[s] = T.sha256_path(p)
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{s}" for s in (SPLITS[1], SPLITS[4])]))

    def test_a_closed_file_that_is_another_one_is_missing_or_cut(self):
        self.sums[SPLITS[0]] = "0" * 64
        (self.pairs / f"pair_gibuu_cv_half_s{SPLITS[1]}.npz").unlink()
        p = self.pairs / f"pair_gibuu_cv_half_s{SPLITS[2]}.npz"
        p.write_bytes(p.read_bytes()[:-100])
        self.sums[SPLITS[2]] = T.sha256_path(p)
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{s}" for s in SPLITS[:3]]))

    def test_a_product_that_is_missing_or_cut(self):
        self.ours(split=SPLITS[1]).unlink()
        self.ours("MW").write_bytes(b"PK")
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{SPLITS[1]}", "truth t3p_MW_A7_gibuu_s2170400"]))
        self.assertEqual(self.zero, [f"t3p_{a}_A7_gibuu_s{s}.npz events with weight 0: unknown, C-ZERO unreadable" for a, s in (("B0", SPLITS[1]), ("MW", SPLITS[0]))])

    def test_c_zero_above_the_limit(self):
        """A whole run with many events of weight 0: it is written, and the first job's comparison stops the study."""
        big = made_up().run_dir("big")
        with made_up().settings(hybrid=(made_up().new_big, made_up().array_big)):
            self.assertEqual(quietly(lambda: N.run(big, "B0", "A7_gibuu", SPLITS[1]))[0], 0)
        shutil.copyfile(N.product_path(big, "B0", "A7_gibuu", SPLITS[1]), self.ours(split=SPLITS[1]))
        self.assertEqual(self.compare()[0], 1)
        self.assertRegex("|".join(self.zero), r"\At3p_B0_A7_gibuu_s2170401\.npz events with weight 0: \d{3,}, C-ZERO above limit\Z")

    def test_c_zero_alone_stops(self):
        """Only the record is changed, so C-PAIR and C-X still hold."""
        def record(**new):
            def change(x):
                m = json.loads(str(x))
                m["tier3"].update(new)
                return np.asarray(json.dumps(m))
            return change
        for new in ({"zero_weight_change": [0.0] * 15 + [1.01e-5]}, {"zero_weight_change": [0.0] * 15 + [float("nan")]}, {"zero_weight_change": [0.0]},
                    {"zero_weight_change": [0.0] * 15 + [-1.0]}, {"zero_weight_events": 0}, {"zero_weight_events": -1}):
            keep = self.ours().read_bytes()
            self.edit(self.ours(), meta=record(**new))
            self.assertEqual((self.compare(), len(self.zero)), ((1, []), 1), new)
            self.assertEqual("above limit" in self.zero[0], len(new.get("zero_weight_change", [])) == 16 and new["zero_weight_change"][-1] != -1, new)
            self.ours().write_bytes(keep)
        self.edit(self.ours(), meta=record(zero_weight_change=[0.0] * 16))  # events with weight 0 outside the sixteen cells change nothing
        self.assertEqual(self.compare(), (0, []))
        self.edit(self.ours("MO", "q3"), meta=record(zero_weight_events=1))
        self.assertEqual((self.compare("tilt"), len(self.zero)), ((1, []), 1))

    def test_the_last_iteration_is_not_the_fifth(self):
        fifth = {}
        self.edit(self.ours(), xsec_flat=lambda x: fifth.setdefault("last", x))
        self.edit(self.ours(), xs_k5=lambda x: fifth["last"])
        self.assertEqual(self.compare(), (1, [f"pair_gibuu_cv_half_s{SPLITS[0]}"]))

    def test_c_x_in_the_two_other_jobs(self):
        self.edit(self.ours("SO", "q3"), xtrue_flat=self.one_ulp)
        self.edit(self.ours("OP"), xtrue_flat=self.one_ulp)
        self.edit(self.ours("MU", split=SPLITS[2]), xtrue_flat=self.one_ulp)
        self.assertEqual(self.compare("tilt"), (1, ["truth t3p_SO_q3_s2170400", "truth t3p_OP_A7_gibuu_s2170400"]))
        self.assertEqual(self.compare("splits"), (1, [f"truth t3p_MU_A7_gibuu_s{SPLITS[2]}"]))
        self.assertEqual(self.compare("first"), (0, []))


@unittest.skipUnless(REAL, "only with T3P139_LIGHTGBM=1")
class RealLightGBM(unittest.TestCase):
    def test_c_pair_on_one_split(self):
        """B0's 50 iterations, followed step by step, pass through the fifth of the joint test's plain unfolding, bit for bit, and MO and OP hold their own
        checks with the 0 weights in the file."""
        import lightgbm
        self.assertTrue(hasattr(lightgbm, "__version__"))
        m, out, s = made_up(), made_up().run_dir("real"), SPLITS[0]
        sums = closed_files(m, m.d / "real-pairs", (s,))
        with m.settings(), mock.patch.multiple(N, PAIRS=sums, SPLITS=(s,), JOBS={"first": [("B0", "A7_gibuu", s), ("MO", "A7_gibuu", s), ("OP", "A7_gibuu", s)]}):
            for t in N.JOBS["first"]:
                self.assertEqual(quietly(lambda: N.run(out, *t))[0], 0, t)
            self.assertEqual(quietly(lambda: N.main(["compare", "--run-dir", str(out), "--job", "first", "--pairs", str(m.d / "real-pairs")]))[0], 0)
        b0 = load(N.product_path(out, "B0", "A7_gibuu", s))[0]
        self.assertFalse(np.array_equal(b0["xs_k5"], b0["xs_k10"]))


class Refusals(unittest.TestCase):
    def setUp(self):
        self.m = made_up()
        self.out = self.m.run_dir(f"refusal-{self._testMethodName}")

    def refused(self, text, arm="B0", truth="A7_gibuu", split=SPLITS[0], **more):
        with self.m.settings(), mock.patch.multiple(N, **more) if more else contextlib.nullcontext():
            rc, out, err = quietly(lambda: N.main(["run", "--run-dir", str(self.out), "--arm", arm, "--truth", truth, "--split", str(split)]))
        self.assertNotEqual(rc, 0)
        self.assertRegex(err, text)
        self.assertEqual(list(self.out.rglob("*.npz.*")) + [p for p in self.out.rglob("t3p_*") if p.stat().st_size], self.left)

    left = []

    def test_what_is_not_one_of_the_36(self):
        self.refused("not one of the 36", truth="q3", split=SPLITS[1])
        self.refused("invalid choice", split=991000)

    def test_a_product_that_exists(self):
        p = N.product_path(self.out, "B0", "A7_gibuu", SPLITS[0])
        p.parent.mkdir(parents=True)
        p.write_bytes(b"x")
        self.left = [p]
        self.refused("exists")
        self.assertEqual(p.read_bytes(), b"x")

    def test_a_changed_pinned_file(self):
        for rel in ("nd-unfolding/s5p_nullexp.py", "nd-unfolding/tier3/t3p_arms.py", str(self.m.new0), str(self.m.array0)):
            with self.m.settings():
                pins = {**N.CODE_PINS, rel: "0" * 64}
            self.refused("C-PINS", CODE_PINS=pins)

    def test_another_event_background_or_cv_file(self):
        bad = "0" * 64
        self.refused("input digests differ", EVENTS=(str(self.m.events), bad))
        self.refused("input digests differ", BACKGROUND=(str(self.m.bkg), bad))
        self.refused("pinned cv.npz", BANK_CV=(str(self.m.cv), bad))

    def test_a_bank_folder_with_more_in_it(self):
        (self.out / "bank/Flux_0_wr.npy").touch()
        self.refused("pinned cv.npz")

    def test_another_start_folder(self):
        os.chdir(ROOT)
        try:
            self.refused("start this in")
        finally:
            os.chdir(REPO)

    def test_a_135_mev_hybrid(self):
        """The format says which definition a file has: the 135 MeV one passes the pins if they name it, and would run. So the file's pin is a literal
        in the program, tested above, and here the reader refuses the new format with the old mass."""
        r = json.loads(self.m.new0.read_text())
        r["eavail_definition"] = {"name": "135", "mass_pi_pm_gev": 0.135}
        f = self.m.new0.with_name("wrong-mass.json")
        f.write_text(json.dumps(r))
        with self.m.settings():
            pins = {**N.CODE_PINS, str(f): T.sha256_path(f)}
        with self.assertRaisesRegex(ValueError, "does not declare 139.57 MeV"):
            self.refused("", HYBRID=str(f), CODE_PINS=pins)

    def test_a_negative_weight_and_a_tilt_with_a_0(self):
        rec = type("Rec", (), {"wt": np.ones(4), "fn": staticmethod(lambda w: np.full(16, w.sum()))})
        for r, truth, n in (([1, 0, 2, 0], "A7_gibuu", 2), ([1, 1, 2, 3], "q3", 0)):
            rec.r = np.array(r, float)
            got, entries = N.zero_weights(rec, rec.r, truth)
            self.assertEqual((got.tolist(), entries["zero_weight_events"]), ([x or 1e-4 for x in r], n))
        rec.r = np.array([1.0, 0, 1, 1])
        self.assertRaisesRegex(P.Refused, "exactly 0", N.zero_weights, rec, rec.r, "q3")
        rec.fn, rec.r = staticmethod(lambda w: np.r_[w[1], np.ones(15)]), np.array([1.0, 0, 1, 1])  # a cell with nothing else in it
        self.assertEqual(N.zero_weights(rec, rec.r, "A7_gibuu")[1]["zero_weight_change"], [float("inf")] + [0.0] * 15)
        for bad in (-1e-9, float("nan"), float("inf")):  # left as it is, for the tracer to refuse
            rec.r = np.array([1.0, bad, 1, 1])
            np.testing.assert_array_equal(N.zero_weights(rec, rec.r, "A7_gibuu")[0], rec.r)

    def test_the_real_command_opens_without_the_access_time(self):
        """``python3 t3p139_probe.py`` itself: noatime139 is on before the first read. The five made-up files are not the pinned ones, so each is hashed and not equal."""
        s = full_run()
        env = {**os.environ, "PYTHONPATH": str(ROOT / "stubs")}
        files = [s["pairs"] / f"pair_gibuu_cv_half_s{k}.npz" for k in SPLITS]
        for p in files:
            os.utime(p, ns=(10**18, p.stat().st_mtime_ns))
        self.assertEqual(PROGRAM.read_text().split('if __name__ == "__main__":\n')[1].split("#")[0].strip(), "noatime139.install()")  # the copy with a fault, too
        r = subprocess.run([sys.executable, "-B", str(HERE / "t3p139_probe.py"), "compare", "--run-dir", str(s["out"]), "--job", "first", "--pairs", str(s["pairs"])],
                           capture_output=True, text=True, env=env, cwd=REPO, timeout=60)
        self.assertEqual((r.returncode, r.stderr), (1, ""))
        self.assertEqual(r.stdout.splitlines()[:5], [f"{p.name} not equal" for p in files])
        self.assertEqual({p.stat().st_atime_ns for p in files}, {10**18})


if __name__ == "__main__":
    unittest.main()
