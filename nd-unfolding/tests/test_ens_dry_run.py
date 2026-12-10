"""ENS_DRY_RUN (LR's spec (a); the director, 2026-12-09): the four (B) wrappers run everything up to the writer's
first estimator step for real, then stop.

Two halves:
- ``DryRun``: every wrapper and role, with the stand-in writers of the wrappers' own tests. A dry run must exit 0 with
  exactly one DRY-RUN line, leave no file under its OUT, and never enter an estimator stand-in or a product write. The
  same argv without ENS_DRY_RUN runs normally, and its run record's role is the line's role. Also covered: the switch,
  the debug-PW rule, a refusal before any producer import, and a writer that exits or returns early.
- ``RealPaths``: the REAL producer call chains (s5p_numerics.unfold_one, s5n_pseudo.unfold_negweight and the purity
  path, pvl_unfold's arms, ll5d_b.run_item for every role), with every estimator entry replaced by a tripwire. The
  assertion is the hook that ACTUALLY fired, and that no real estimator function was entered.

Run: python3 -B test_ens_dry_run.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_T.parent / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as wll  # noqa: E402
import ens_pvl_unfold as wpvl  # noqa: E402
import ens_s5n_pseudo as w5n  # noqa: E402
import ens_s5p_nullexp as wnull  # noqa: E402
import ensemble_common as ec  # noqa: E402
import test_ens_capture as tc  # noqa: E402
import test_ens_ll5d_b as tll  # noqa: E402
import test_ens_s5n_pseudo as t5n  # noqa: E402
import test_ens_s5p_nullexp_pvl as tsp  # noqa: E402

_UNBOUND = mock.patch.object(cap, "guard_or_refuse", lambda refs, root: None)
_NO_NPZ = mock.patch.object(cap, "normalization", lambda npz, mode: tc.NORM)


def setUpModule():
    _UNBOUND.start()
    _NO_NPZ.start()


def tearDownModule():
    _UNBOUND.stop()
    _NO_NPZ.stop()


def make_pw(root: Path, name: str = "ensemble-debug-t1", schema: str = cap.DEBUG_PW_SCHEMA, marker: bool = True) -> Path:
    d = Path(root) / name
    d.mkdir(parents=True)
    if marker:
        (d / cap.DEBUG_PW_MARKER).write_text(json.dumps({"schema": schema}))
    return d


def files_under(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in Path(root).rglob("*") if not p.is_dir())


def arm(mods: dict, pvl_writer=None) -> list[str]:
    """Count every estimator entry and every product write, installed BEFORE the capture (which keeps these as its
    originals). The stand-in writers reach the unfold target; refine and measured_side must never run."""
    entered = []

    def count(name, f):
        def g(*args, **kwargs):
            entered.append(name)
            return f(*args, **kwargs)
        return g

    def never(name):
        def g(*args, **kwargs):
            entered.append(name)
            raise AssertionError(f"{name} entered")
        return g
    s5c, s5n = mods["s5c_unfold"], mods["s5n_pseudo"]
    if pvl_writer is not None:
        pvl_writer.unfold = count("unfold", pvl_writer.unfold)
        onc = pvl_writer.onc
    else:
        s5c.unfold = count("unfold", s5c.unfold)
        onc = s5c.onc
    onc.omnifold_loop = count("omnifold_loop", onc.omnifold_loop)
    s5n.refine = never("refine")
    mods["s5e_trace"] = types.SimpleNamespace(measured_side=never("measured_side"))
    s5n.write_product = count("write_product", s5n.write_product)
    return entered


# (label, wrapper module, mods factory, run(out_root, mods) -> rc, record role, first product)
def _s5n(*extra, leaf=None):
    def run(root, mods):
        out = root / leaf if leaf else root
        return w5n.run(t5n.argv(out, *extra), mods, definition="135")
    return run


def _null(*extra):
    return lambda root, mods: wnull.run(tsp.nargv(root, *extra), mods, definition="135")


def _pvl(*extra):
    return lambda root, mods: wpvl.run(tsp.pargv(root / "x.npz", *extra), mods, definition="135")


def _ll5d(truth, role, items):
    return lambda root, mods: wll.run(tll.argv(root, truth=truth, role=role, items=items), None, mods, definition="135")


CASES = [
    ("s5n pseudo-seed", w5n, t5n.make_mods, _s5n("--pseudo-seed", "11", leaf="one.npz"), "pseudo", "one.npz"),
    ("s5n pseudo-seeds", w5n, t5n.make_mods, _s5n("--truth", "nominal", "--pseudo-seeds", "5:7"), "pseudo",
     "nominal_a0_s5.npz"),
    ("s5n bootstrap", w5n, t5n.make_mods, _s5n("--pseudo-seed", "11", "--bootstrap-seeds", "1:3"), "bootstrap",
     "boot_b1.npz"),
    ("s5n data", w5n, t5n.make_mods, _s5n("--data", leaf="data.npz"), "data", "data.npz"),
    ("s5p null", wnull, tsp.nullexp_mods, _null(), "null", "cal_sJ_s100.npz"),
    ("s5p expectation", wnull, tsp.nullexp_mods, _null("--expectation", "--no-nuisance"), "expectation",
     "cal_sJ_s100.npz"),
    ("pvl data", wpvl, tsp.pvl_mods, _pvl(), "data", "x.npz"),
    ("pvl closure", wpvl, tsp.pvl_mods, _pvl("--closure"), "closure", "x.npz"),
    ("ll5d_b toy", wll, lambda: tll.make_mods()[0], _ll5d("g18", "toy", "all_3620000,minus2_3620000"), "toy",
     "ll5d_g18_toy_all_3620000.npz"),
    ("ll5d_b central", wll, lambda: tll.make_mods()[0], _ll5d("g18", "central", "T"), "central", "ll5d_g18_central_T.npz"),
    ("ll5d_b seed", wll, lambda: tll.make_mods()[0], _ll5d("g18", "seed", "T"), "seed", "ll5d_g18_seed_T.npz"),
    ("ll5d_b block", wll, lambda: tll.make_mods()[0], _ll5d("g18", "block", "MaRES_0"), "block",
     "ll5d_g18_block_MaRES_0.npz"),
    ("ll5d_b stat", wll, lambda: tll.make_mods()[0], _ll5d("g18", "stat", "1,2"), "stat", "ll5d_g18_stat_1.npz"),
    ("ll5d_b control", wll, lambda: tll.make_mods()[0], _ll5d("data", "control", "setA_b1,MaRES_0"), "control",
     "ll5d_data_control_setA_b1.npz"),
    ("ll5d_b clipmean", wll, lambda: tll.make_mods()[0], _ll5d("g18", "clipmean", "minus2"), "clipmean",
     "ll5d_g18_clipmean_minus2.npz"),
]


def dry(fn, value="1"):
    """Run ``fn`` with ENS_DRY_RUN=value (None: unset), capturing stdout."""
    env = {k: v for k, v in os.environ.items() if k != cap.DRY_RUN_ENV}
    if value is not None:
        env[cap.DRY_RUN_ENV] = value
    buf = io.StringIO()
    with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(buf):
        rc = fn()
    return rc, buf.getvalue()


def dry_lines(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("DRY-RUN")]


class DryRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_wrapper_and_role_stops_before_its_first_estimator_step(self):
        for label, w, factory, run, role, product in CASES:
            with self.subTest(label):
                pw = make_pw(self.root / label.replace(" ", "-"))
                mods = factory()
                entered = arm(mods, mods["writer"] if w is wpvl else None)
                rc, out = dry(lambda: run(pw / "out", mods))
                self.assertEqual(rc, 0, out)
                self.assertEqual(dry_lines(out), [f"DRY-RUN PASS reached-estimator writer={w.WRITER} role={role} "
                                                  f"product={product} step=unfold"], out)
                tail = json.loads(out.splitlines()[out.splitlines().index(dry_lines(out)[0]) + 1])
                self.assertEqual(tail["step"], "unfold")
                self.assertRegex(tail["argv_sha256"], "^[0-9a-f]{64}$")
                self.assertIn(f"ens_{w.WRITER}.py" if w is not wll else "ens_ll5d_b.py", tail["code_sha256"])
                self.assertEqual(entered, [], label)            # no estimator, no omnifold loop, no product write
                self.assertEqual(files_under(pw), [cap.DEBUG_PW_MARKER], label)   # directories only, besides the marker

    def test_without_the_switch_the_same_argv_runs_and_records_the_line_s_role(self):
        """ENS_DRY_RUN unset: the normal path (the unfold is entered, products are written), and the run record's
        role is the role the dry-run line prints (LR: the line, the record and C-SAMECODE cannot disagree)."""
        for label, w, factory, run, role, product in CASES:
            with self.subTest(label):
                root = self.root / ("normal-" + label.replace(" ", "-"))
                mods = factory()
                entered = arm(mods, mods["writer"] if w is wpvl else None)
                rc, out = dry(lambda: run(root, mods), value=None)
                self.assertEqual(dry_lines(out), [])
                self.assertIn("unfold", entered)
                self.assertIn("write_product", entered)
                rec = json.loads(next(root.rglob("RUN-*.json")).read_text())
                self.assertEqual(rec["role"], role, label)

    def test_the_line_names_the_hook_that_fired(self):
        """A writer that reaches measured_side, refine, or (the second net) omnifold_loop first: the line's step is
        that hook."""
        for hook in ("measured_side", "refine", "omnifold_loop"):
            with self.subTest(hook):
                pw = make_pw(self.root / hook)
                mods = tsp.nullexp_mods()
                entered = arm(mods)
                inner = mods["writer"].main

                def main(argv, inner=inner, mods=mods, hook=hook):
                    target = {"measured_side": mods["s5e_trace"], "refine": mods["s5n_pseudo"],
                              "omnifold_loop": mods["s5c_unfold"].onc}[hook]
                    getattr(target, hook)({}, 42, 1)                  # resolved at call time, as the real callers do
                    return inner(argv)
                mods["writer"].main = main
                rc, out = dry(lambda: wnull.run(tsp.nargv(pw / "out"), mods, definition="135"))
                self.assertEqual(rc, 0, out)
                self.assertEqual(dry_lines(out), [f"DRY-RUN PASS reached-estimator writer=s5p_nullexp role=null "
                                                  f"product=cal_sJ_s100.npz step={hook}"])
                self.assertEqual(entered, [])

    def test_the_switch(self):
        pw = make_pw(self.root)
        inside, outside = pw / "a" / "b", self.root / "elsewhere"
        for value in ("true", "0", "", "yes", "1 ", "01"):
            with self.subTest(value=value), mock.patch.dict(os.environ, {cap.DRY_RUN_ENV: value}), \
                    self.assertRaisesRegex(ec.Refused, "only 1"):
                cap.dry_run_switch(inside)
        with mock.patch.dict(os.environ, {cap.DRY_RUN_ENV: "1"}):
            self.assertTrue(cap.dry_run_switch(inside))
            with self.assertRaisesRegex(ec.Refused, "debug PW"):
                cap.dry_run_switch(outside)
        env = {k: v for k, v in os.environ.items() if k != cap.DRY_RUN_ENV}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertFalse(cap.dry_run_switch(outside))
            with self.assertRaisesRegex(ec.Refused, "a normal run may not write there"):
                cap.dry_run_switch(inside)

    def test_the_debug_pw_rule(self):
        good = make_pw(self.root / "g")
        self.assertEqual(cap.debug_pw(good / "x" / "y.npz"), good.resolve())
        self.assertIsNone(cap.debug_pw(make_pw(self.root / "m", marker=False) / "x"))            # the name only
        self.assertIsNone(cap.debug_pw(make_pw(self.root / "n", name="ensemble-run-t1") / "x"))  # the marker only
        self.assertIsNone(cap.debug_pw(make_pw(self.root / "s", schema="ensemble-debug-pw/2") / "x"))
        self.assertIsNone(cap.debug_pw(make_pw(self.root / "e", name="ensemble-debug-") / "x"))  # an empty token
        bad = make_pw(self.root / "j", marker=False)
        (bad / cap.DEBUG_PW_MARKER).write_text("not json")
        self.assertIsNone(cap.debug_pw(bad / "x"))
        link = make_pw(self.root / "l", marker=False)
        (self.root / "l" / "real.json").write_text(json.dumps({"schema": cap.DEBUG_PW_SCHEMA}))
        (link / cap.DEBUG_PW_MARKER).symlink_to(self.root / "l" / "real.json")
        self.assertIsNone(cap.debug_pw(link / "x"))                                            # a link, not a file
        outer = make_pw(self.root / "o")                    # a named directory without a marker does not end the walk
        inner = make_pw(outer, name="ensemble-debug-inner", marker=False)
        self.assertEqual(cap.debug_pw(inner / "x"), outer.resolve())

    def test_refused_before_any_producer_import(self):
        """A dry run whose OUT is not under a debug PW STOPs in main() before preflight or load_modules runs."""
        for label, w, wargv in (("s5n", w5n, t5n.argv(self.root / "a" / "one.npz", "--pseudo-seed", "11")),
                                ("s5p", wnull, tsp.nargv(self.root / "b")),
                                ("pvl", wpvl, tsp.pargv(self.root / "c" / "x.npz")),
                                ("ll5d_b", wll, tll.argv(self.root / "d"))):
            for where in ("no PW", "a marker under another name"):
                with self.subTest(label, where=where):
                    if where != "no PW":
                        make_pw(self.root, name=f"ensemble-run-{label}")
                    boom = mock.Mock(side_effect=AssertionError("reached a producer import"))
                    with mock.patch.object(w, "load_modules", boom), mock.patch.object(w, "preflight", boom):
                        rc, out = dry(lambda: w.main(["run", "--definition", "135", "--producer-repo",
                                                      str(self.root), "--", *wargv]))
                    self.assertEqual(rc, w.RC_STOP, out)
                    self.assertIn("needs its OUT", out)
                    self.assertEqual(dry_lines(out), [])
                    boom.assert_not_called()

    def test_a_writer_that_exits_at_argparse_keeps_its_stop(self):
        pw = make_pw(self.root)
        mods = tsp.nullexp_mods()
        arm(mods)

        def main(argv):
            raise SystemExit(2)
        mods["writer"].main = main
        rc, out = dry(lambda: wnull.run(tsp.nargv(pw / "out"), mods, definition="135"))
        self.assertEqual(rc, wnull.RC_STOP)
        self.assertEqual(dry_lines(out), [])
        self.assertEqual(json.loads(out.splitlines()[-1])["refused"], "SystemExit(2)")
        self.assertEqual(files_under(pw), [cap.DEBUG_PW_MARKER])

    def test_a_writer_s_own_except_exception_cannot_swallow_the_stop(self):
        """DryRunStop is a BaseException (LR): a writer's ``except Exception`` around its estimator call must not turn
        the stop into a return."""
        pw = make_pw(self.root)
        mods = tsp.nullexp_mods()
        arm(mods)

        def main(argv, mods=mods):
            try:
                mods["s5c_unfold"].unfold({}, "deterministic", 42, 1, 5)
            except Exception:
                return 0
            return 0
        mods["writer"].main = main
        rc, out = dry(lambda: wnull.run(tsp.nargv(pw / "out"), mods, definition="135"))
        self.assertEqual(rc, 0, out)
        self.assertEqual(dry_lines(out), ["DRY-RUN PASS reached-estimator writer=s5p_nullexp role=null "
                                          "product=cal_sJ_s100.npz step=unfold"])

    def test_a_writer_that_swallows_the_first_stop_is_refused(self):
        """Only the FIRST hook's stop counts: a writer that catches it (``except BaseException``) and goes on to a
        second hook is a STOP, never a PASS at the later step."""
        pw = make_pw(self.root)
        mods = tsp.nullexp_mods()
        arm(mods)

        def main(argv, mods=mods):
            try:
                mods["s5n_pseudo"].refine({}, 42, 1)
            except BaseException:
                pass
            mods["s5c_unfold"].unfold({}, "deterministic", 42, 1, 5)
            return 0
        mods["writer"].main = main
        rc, out = dry(lambda: wnull.run(tsp.nargv(pw / "out"), mods, definition="135"))
        self.assertEqual(rc, wnull.RC_STOP, out)
        self.assertEqual(dry_lines(out), [])
        self.assertIn("is not this capture's first dry-run stop 'refine'", json.loads(out.splitlines()[-1])["refused"])
        self.assertEqual(files_under(pw), [cap.DEBUG_PW_MARKER])

    def test_a_writer_that_returns_without_an_estimator_step_fails(self):
        """The director's condition: the cut depends on a closed hook list, so a writer that returns without
        reaching any hook is a FAIL with exactly one DRY-RUN line, never a PASS."""
        pw = make_pw(self.root)
        mods = tsp.nullexp_mods()
        arm(mods)
        mods["writer"].main = lambda argv: 0
        rc, out = dry(lambda: wnull.run(tsp.nargv(pw / "out"), mods, definition="135"))
        self.assertEqual(rc, wnull.RC_STOP)
        self.assertEqual(dry_lines(out), ["DRY-RUN FAIL no-estimator-hook writer=s5p_nullexp role=null"])
        self.assertEqual(files_under(pw), [cap.DEBUG_PW_MARKER])

    def test_a_dry_run_needs_s5e_trace(self):
        s5c, s5n = tc.stand_ins()
        with self.assertRaisesRegex(ec.Refused, "s5e_trace"):
            cap.UnionCapture(s5c, s5n, tc.flat_index, "x", definition="135", normalization=tc.NORM, dry_run=True)

    def test_the_hooks_are_restored_after_the_stop(self):
        s5c, s5n = tc.stand_ins()
        s5n.refine = refine = lambda *a: None
        trace = types.SimpleNamespace(measured_side=lambda *a: None)
        before = (s5c.unfold, s5c.onc.omnifold_loop, trace.measured_side, s5n.write_product)
        c = cap.UnionCapture(s5c, s5n, tc.flat_index, "x", definition="135", normalization=tc.NORM, dry_run=True,
                             s5e_trace=trace)
        rc, refused, step = cap.call_writer(c, lambda argv: s5c.unfold({}, "d", 1, 1, 1), [])
        self.assertEqual((rc, refused, step), (None, None, "unfold"))
        self.assertEqual((s5c.unfold, s5c.onc.omnifold_loop, trace.measured_side, s5n.write_product), before)
        self.assertIs(s5n.refine, refine)


class RealPaths(unittest.TestCase):
    """The real call chains, each estimator entry a tripwire: which hook fires first, per path (LR's list)."""

    @classmethod
    def setUpClass(cls):
        nd = _T.parent
        for d in (str(nd / "pv-ladder"), str(nd)):
            if d not in sys.path:
                sys.path.insert(0, d)
        import fd_1b_mc
        import ll5d_b
        import pvl_unfold
        import s5c_unfold
        import s5e_trace
        import s5n_pseudo
        import s5p_numerics
        cls.mc, cls.ll5d_b, cls.pvl, cls.s5c, cls.s5e, cls.s5n, cls.s5p = (
            fd_1b_mc, ll5d_b, pvl_unfold, s5c_unfold, s5e_trace, s5n_pseudo, s5p_numerics)
        assert s5p_numerics.s5e_trace is s5e_trace and s5e_trace.s5n_pseudo is s5n_pseudo
        assert pvl_unfold.onc is s5c_unfold.onc and ll5d_b.mc is fd_1b_mc and ll5d_b.s5n_pseudo is s5n_pseudo

    @staticmethod
    def exp(tmpl=True, n=4):
        e = {k: np.ones(n) for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd",
                                     "flux", "data_pot", "n_nucleons", "edges")}
        return dict(e, obs=np.ones((n, 2)), obs_counts=np.ones(n), tmpl=np.ones((n, 2)),
                    tmpl_w=np.ones(n) if tmpl else np.zeros(n))

    def fire(self, call, pvl=False):
        entered = []

        def never(name):
            def g(*args, **kwargs):
                entered.append(name)
                raise AssertionError(f"the real {name} was entered")
            return g
        targets = [(self.s5e, "measured_side"), (self.s5n, "refine"), (self.s5c, "unfold"), (self.pvl, "unfold"),
                   (self.s5c.onc, "omnifold_loop")]
        with contextlib.ExitStack() as stack:
            for m, n in targets:
                stack.enter_context(mock.patch.object(m, n, never(n)))
            kw = {"unfold_target": (self.pvl, "unfold"), "onc": self.pvl.onc} if pvl else {}
            c = cap.UnionCapture(self.s5c, self.s5n, self.s5e.flat_index, "x", definition="135", normalization=tc.NORM,
                                 dry_run=True, s5e_trace=self.s5e, **kw)
            rc, refused, step = cap.call_writer(c, lambda argv: call(), [])
        self.assertIsNone(refused)
        self.assertEqual(entered, [])
        return step

    def test_s5p_s5n_and_pvl(self):
        E = self.exp
        for label, call, pvl, want in (
                ("s5p (s5p_nullexp.py:342)", lambda: self.s5p.unfold_one(E(), np.float32, 42, 1, 5), False,
                 "measured_side"),
                ("s5n negweight, template rows", lambda: self.s5n.unfold_negweight(E(), 42, 1, 5), False, "refine"),
                ("s5n negweight, no template rows", lambda: self.s5n.unfold_negweight(E(tmpl=False), 42, 1, 5), False,
                 "unfold"),
                ("s5n purity (s5n_pseudo.py:422)", lambda: self.s5n.s5c_unfold.unfold(E(), "deterministic", 42, 1, 5),
                 False, "unfold"),
                ("pvl arm e", lambda: self.pvl.measured_negweight(E(), None, 42, 1), True, "measured_side"),
                ("pvl arm c (pvl_unfold.py:182)", lambda: self.pvl.unfold(E(), None, 42, 1, 5), True, "unfold")):
            with self.subTest(label):
                self.assertEqual(self.fire(call, pvl), want)

    def test_ll5d_b_every_role(self):
        E, m, lb = self.exp, self.mc, self.ll5d_b
        a = types.SimpleNamespace(truth="g18", prep=None, threads=1, flux_constraint=None, clip_prep=None,
                                  expect_clip_prep_sha256=None)
        world = {"inputs": {}, "bkg": {}, "bank_cv": None, "flux": None, "groups": None}
        for role, item, truth, tmpl, want in (("central", "T", "g18", True, "measured_side"),
                                              ("seed", "T", "g18", True, "measured_side"),
                                              ("block", "MaRES_0", "g18", True, "measured_side"),
                                              ("stat", "1", "g18", True, "measured_side"),
                                              ("control", "setA_b1", "data", True, "measured_side"),
                                              ("control", "MaRES_0", "data", True, "measured_side"),
                                              ("clipmean", "minus2", "g18", True, "measured_side"),
                                              ("toy", "all_3620000", "g18", True, "refine"),
                                              ("toy", "all_3620000", "g18", False, "unfold")):
            with self.subTest(role=role, item=item, tmpl=tmpl):
                patches = [
                    (lb.ll5d, "truths_r", lambda world_, prep, ts: ({ts[0]: np.ones(4)}, {ts[0]: {"passes": True}})),
                    (lb.ll5d, "layout", lambda which: (None, None, ["MaRES_0"])),
                    (lb.ll5d, "reading_draws", lambda draws, reading: [["Flux_1", "MaRES_0"]]),
                    (m, "mean_experiment", lambda *args: (E(), np.ones(3))),
                    (m, "compose", lambda *args, **kw: ({}, {}, {})),
                    (m, "with_mc", lambda *args: E()),
                    (m, "stat_experiment", lambda *args: E()),
                    (m, "toy_experiment", lambda *args, tmpl=tmpl: (E(tmpl), np.ones(3))),
                    (m, "via_noatime", lambda *args: None),
                    (m, "draw_universes", lambda d: ["Flux_1"]),
                    (lb.toys, "draw_for_seed", lambda *args: {}),
                    (lb.s5n_pseudo, "build_data", lambda *args: E()),
                    (lb, "parse_toy", lambda item_, t: ("all", 3620000)),
                    (lb, "nature_inputs", lambda *args: ({}, {}, None, {"arrays": {}, "record": {}})),
                    (lb, "read_clip_prep", lambda *args: {}),
                    (lb, "clipmean_experiment", lambda *args: (E(), np.ones(3)))]
                with contextlib.ExitStack() as stack:
                    for mod, name, f in patches:
                        stack.enter_context(mock.patch.object(mod, name, f))
                    step = self.fire(lambda: lb.run_item(types.SimpleNamespace(**dict(vars(a), truth=truth)), world,
                                                         role, item))
                self.assertEqual(step, want)


if __name__ == "__main__":
    unittest.main(verbosity=1)
