"""Tests of wf_probe.py on made-up events (LightGBM and ROOT are stand-ins; no cluster, no real file).

Run: python3 -B nd-unfolding/w_first_fit/test_wf_probe.py
Works on the loop tests' made-up copy of the code (test_lp_probe.MadeUp). What is expected is typed here, not read from the code.
"""
import copy
import importlib.util
import json
import re
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
sys.path[1:1] = [str(HERE), str(ND / "loop_tests"), str(ND / "missed_event"), str(ND / "larger_trees")]
import test_lp_probe as TL  # noqa: E402  (its stand-ins must be on the path before the project's code)
import wf_probe as REAL  # noqa: E402

ROOT = TL.ROOT
NEW = "nd-unfolding/w_first_fit"
FILES = ("wf_design.py", "wf_probe.py", "wf_read.py", "wf_rules.py")
SIX = [f"lp_today_{t}_s{s}" for s in (997000, 997001) for t in ("q3", "gibuu", "nuwro")]
FIRST = "lp_today_gibuu_s997000"
RUN: dict = {}


class MadeUp(TL.MadeUp):
    """``self.L`` is the loop tests' program in the deploy, ``self.M`` this test's, and ``call`` runs the latter."""

    def __init__(self, root: Path):
        super().__init__(root)
        self.L = self.M
        (self.deploy / NEW).mkdir()
        for n in (*FILES, "sbatch_wf.sh"):
            shutil.copyfile(HERE / n, self.deploy / NEW / n)
        swap = {pin: TL.L.sha256_path(self.deploy / rel) for rel, pin in REAL.CODE_PINS.items() if "/loop_tests/" in rel}
        self.replace(f"{NEW}/wf_probe.py", swap)
        self.pin = self.commit()
        ours = {"lp_probe": self.L, "lp_design": self.L.D, "wf_design": None}
        saved, path = {n: sys.modules.pop(n, None) for n in ours}, list(sys.path)
        sys.modules.update({n: m for n, m in ours.items() if m is not None})
        spec = importlib.util.spec_from_file_location("wf_probe_made_up", self.deploy / NEW / "wf_probe.py")
        sys.path.insert(0, str(self.deploy / NEW))
        self.M = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(self.M)
        finally:
            for n in ours:
                sys.modules.pop(n, None)
            sys.modules.update({n: m for n, m in saved.items() if m is not None})
            sys.path[:] = path

    def loop_call(self, *argv):
        mine, self.M = self.M, self.L
        try:
            return self.call(*argv)
        finally:
            self.M = mine


def deploy() -> MadeUp:
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp(ROOT)
    return RUN["deploy"]


def done(job, n):
    return {"job": job, "tasks": n, "ended": n, "controls_pass": True, "tests_stopped": 0, "slurm_job": "1",
            "declaration_sha256": "89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2"}


def loop_folder(d) -> Path:
    """What this test needs of the loop tests' folder: the staged inputs, today's six runs, two records and the times."""
    if "loop" in RUN:
        return RUN["loop"]
    loop = ROOT / "loop"
    said = [d.loop_call("manifest", "--run-dir", loop), d.loop_call("stage", "--run-dir", loop)]
    for tid in SIX:
        _, kind, truth, s = tid.split("_")
        t = d.L.D.Task(kind, truth, int(s[1:]))
        said.append(d.loop_call("run", "--task", tid, "--run-dir", loop, "--code", d.L.own_digest(), "--", *d.L.runner_argv(loop, t)))
    if any(rc for rc, _ in said):
        raise RuntimeError(said)
    for job, tids, n in (("first", [FIRST], 9), ("trees", [x for x in SIX if x != FIRST], 61)):
        (loop / f"log-{job}").mkdir()
        rows = [(TL.L.sha256_path(f), f.relative_to(loop)) for x in tids for f in (loop / "runs").rglob(f"{x}.npz")]
        (loop / f"log-{job}" / "SHA256SUMS").write_text("".join(f"{s}  {f}\n" for s, f in rows))
        (loop / f"log-{job}" / "DONE").write_text(json.dumps(done(job, n)))
    (loop / "rates.json").write_text(json.dumps({"seconds": {"today": 527.0}}))
    RUN["loop"] = loop
    return loop


def full_run():
    if "out" not in RUN:
        d, out, said = deploy(), ROOT / "w-out", []
        loop = loop_folder(d)
        out.mkdir()
        said += [d.call("manifest", "--run-dir", out, "--loop", loop), d.call("tasks", "--run-dir", out), d.call("preflight", "--run-dir", out),
                 d.call("references", "--run-dir", out)]
        (out / "log-w").mkdir()
        lines = d.lines(out, "w")
        for tid in d.call("todo", "--run-dir", out)[1].split():
            said += [d.call("gate", "--run-dir", out, "--task", tid, "--t0", "0", "--limit-h", "1e9"), d.call(*lines[tid])]
            (out / "log-w" / f"{tid}.end").write_text("1\n")
        said += [d.call("sums", "--run-dir", out), d.call("controls", "--run-dir", out)]
        RUN.update(out=out, said=said)
    return RUN["deploy"], RUN["out"], RUN["said"]


NUM = r"[0-9.]+(?:e-?[0-9]+)?"
ALLOWED = [re.compile(p) for p in (
    r'\{"out": "lp_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}', r'\{"queued": 16\}', r'\{"references": 6\}',
    rf'\{{"control": "[a-z0-9-]+", "pass": true, "checked": [0-9]+, "largest_deviation": {NUM}, "failed": 0\}}',
    r'\{"tasks": 16, "pass": true\}')]


class Runs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = full_run()

    def file(self, kind, truth="gibuu", seed=997000):
        return self.out / "runs" / kind / truth / f"lp_{kind}_{truth}_s{seed}.npz"

    def load(self, *a):
        return TL.L.M.load_product(self.file(*a))

    def ref(self, truth="gibuu", seed=997000):
        return TL.L.M.load_product(self.out / "ref" / f"lp_today_{truth}_s{seed}.npz")

    def failed(self):
        return {k for k, v in self.d.M.controls(self.out)["controls"].items() if not v["pass"]}

    def test_all_ran_and_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        got = json.loads((self.out / "log-w" / "controls.json").read_text())["controls"]
        self.assertEqual({k: v["checked"] for k, v in got.items()},
                         {"product": 16, "inputs-139": 1, "references": 6, "same-result": 1, "settings": 16, "weights": 8, "same-bins": 16, "sums": 16})

    def test_the_sixteen_runs(self):
        want = [f"{k}/{t}/{s}" for k, s in (("wless", 997000), ("wless", 997001), ("round1", 997000), ("round1", 997001), ("round2", 997000))
                for t in ("q3", "gibuu", "nuwro")] + ["again/gibuu/997000"]
        have = [f"{f.parent.parent.name}/{f.parent.name}/{f.stem[-6:]}" for f in (self.out / "runs").rglob("*.npz")]
        self.assertEqual(sorted(have), sorted(want))
        self.assertEqual(len((self.out / "log-w" / "SHA256SUMS").read_text().splitlines()), 22)

    def test_only_allowed_lines_are_printed(self):
        for _, text in self.said:
            for line in text.splitlines():
                self.assertTrue(any(p.fullmatch(line) for p in ALLOWED), line)

    def test_what_each_kind_changes(self):
        ref, rmeta = self.ref()
        p, meta = self.load("again")
        for k in ref:
            self.assertEqual(p[k].tobytes(), ref[k].tobytes(), k)
        for kind in ("wless", "round1", "round2"):
            p, _ = self.load(kind)
            self.assertFalse(np.array_equal(p["xsec_flat"], ref["xsec_flat"]), kind)
            self.assertEqual(p["xtrue_flat"].tobytes(), ref["xtrue_flat"].tobytes(), kind)
        shift = {k: np.nanmax(np.abs(self.load(k)[0]["xsec_flat"] / np.where(ref["xsec_flat"] > 0, ref["xsec_flat"], np.nan) - 1))
                 for k in ("wless", "round1")}
        self.assertLess(shift["round1"], 1e-3)
        self.assertGreater(shift["wless"], shift["round1"])
        self.assertFalse(np.array_equal(self.load("round1")[0]["xsec_flat"], self.load("round2")[0]["xsec_flat"]))

    def test_the_record_of_each_kind(self):
        for kind, cols, seed in (("wless", 4, None), ("again", 5, None), ("round1", 5, 1), ("round2", 5, 2)):
            _, meta = self.load(kind)
            self.assertEqual(meta["lp"]["evidence"]["columns"]["step1"], [cols] * 5, kind)
            self.assertEqual({k: v for k, v in meta["lp"]["evidence"]["columns"].items() if k != "step1"},
                             {k: v for k, v in self.ref()[1]["lp"]["evidence"]["columns"].items() if k != "step1"}, kind)
            wf = meta["wf"]
            self.assertEqual((wf["jitter"], wf["reco"], wf["gen"]),
                             (seed, ["pt", "pz", "eavail", "q3", "W"][:cols], ["pt", "pz", "eavail", "q3", "W"]), kind)
            self.assertEqual(sorted(wf["values_moved"]), ["MCgen", "MCreco", "bkg_reco", "first_fit", "measured"] if seed else [], kind)
        self.assertEqual(self.load("wless")[1]["wf"]["weights_sha256"], self.load("again")[1]["wf"]["weights_sha256"])

    # ------------------------------------------------------------------------------------ each control can fail
    def test_each_limit_is_used(self):
        for c in self.d.M.CONTROLS:
            with mock.patch.dict(self.d.M.CONTROLS, {c: -1.0}):
                self.assertEqual(self.failed(), {c})

    def damaged(self, path, change):
        """The controls that fail if one file is written again with ``change(arrays, meta)``."""
        raw = path.read_bytes()
        with np.load(path, allow_pickle=False) as z:
            a = {k: z[k] for k in z.files}
        meta = json.loads(str(a["meta"]))
        change(a, meta)
        a["meta"] = np.array(json.dumps(meta))
        try:
            np.savez(path, **a)
            return self.failed()
        finally:
            path.write_bytes(raw)

    def test_a_damaged_run_fails_its_control(self):
        def first_fit(a, m): m["lp"]["evidence"]["columns"]["step1"][3] = 5
        def last_fit(a, m): m["lp"]["evidence"]["columns"]["step2"][0] = 4
        def weights(a, m): m["wf"]["weights_sha256"] = "0" * 64
        def refinement(a, m): m["refinement"][sorted(k for k, v in m["refinement"].items() if k != "seconds" and isinstance(v, float))[0]] += 1e-9
        def result(a, m): a["xsec_flat"][np.argmax(a["xsec_flat"])] *= 1 + 1e-15
        def moved(a, m): m["wf"]["values_moved"]["MCreco"] = 0
        def truth(a, m): a["xtrue_flat"][np.argmax(a["xtrue_flat"])] *= 1 + 1e-15
        def note_(a, m): m["wf"]["note_sha256"] = "0" * 64
        def jitter(a, m): m["wf"]["jitter"] = 2
        for kind, what, want in (("wless", first_fit, "settings"), ("wless", last_fit, "settings"), ("wless", weights, "weights"),
                                 ("wless", refinement, "weights"), ("again", result, "same-result"), ("round1", moved, "same-bins"),
                                 ("round1", truth, "same-bins"), ("round2", note_, "product"), ("round1", jitter, "product")):
            self.assertIn(want, self.damaged(self.file(kind), what), what.__name__)

    def test_a_reference_must_be_the_copied_file(self):
        f = self.out / "ref" / "lp_today_q3_s997001.npz"
        self.assertIn("references", self.damaged(f, lambda a, m: None))

    def test_a_lost_run_and_an_extra_file_fail(self):
        f = self.file("round2", "nuwro")
        raw = f.read_bytes()
        try:
            f.unlink()
            self.assertIn("product", self.failed())
        finally:
            f.write_bytes(raw)
        extra = self.out / "runs" / "more.npz"
        extra.write_bytes(b"")
        try:
            self.assertEqual(self.failed(), {"product"})
        finally:
            extra.unlink()
        self.assertEqual(self.failed(), set())

    # ------------------------------------------------------------------------------------ a run that must not start
    def test_a_run_refuses(self):
        d, line = self.d, self.d.lines(self.out, "w")["lp_wless_q3_s997000"]
        at = {k: line.index(k) + 1 for k in ("--task", "--code", "--iters") if k in line}
        self.assertEqual(set(at), {"--task", "--code", "--iters"})
        for k, v, why in (("--task", "lp_today_q3_s997000", "not a declared task"), ("--task", "lp_wless_protons_s997000", "not a declared task"),
                          ("--code", "0" * 64, "not the one this queue"), ("--iters", "4", "not the declared iters"), ("--task", "lp_wless_gibuu_s997000", "lp_wless_gibuu_s997000: not the declared")):
            argv = list(line)
            argv[at[k]] = v
            rc, text = d.call(*argv)
            self.assertEqual(rc, 2, (k, v))
            self.assertIn(why, text)
        self.assertEqual(d.call("run", "--task", "x")[0], 2)
        self.assertEqual(self.failed(), set())

    def test_code_is_pinned(self):
        for rel in ("loop_tests/lp_arms.py", "s5p_numerics.py", "prior_retention/prr_probe.py"):
            f = self.d.deploy / "nd-unfolding" / rel
            raw = f.read_bytes()
            try:
                f.write_bytes(raw + b"\n")
                self.assertNotEqual(self.d.call("preflight", "--run-dir", self.out)[0], 0, rel)
            finally:
                f.write_bytes(raw)
        self.assertEqual(self.d.call("preflight", "--run-dir", self.out)[0], 0)

    def test_every_project_file_that_is_loaded_is_pinned(self):
        known = {*self.d.M.CODE_PINS, *(f"{NEW}/{n}" for n in FILES)}
        for m in list(sys.modules.values()):
            f = getattr(m, "__file__", None)
            for root in (self.d.deploy, REAL.REPO):
                if f and Path(f).resolve().is_relative_to(root) and not Path(f).name.startswith("test_"):
                    self.assertIn(str(Path(f).resolve().relative_to(root)), known)


class Change(unittest.TestCase):
    def test_an_event_that_changes_its_bin_refuses(self):
        import s5p_numerics as N
        d = deploy()
        edges = [np.array([0.0, 1.0, 2.0])] * 5
        x = np.full((4, 5), 0.5, np.float32)
        inputs, bkg = {"edges": edges, **{k: x.copy() for k in N.COORD_KEYS}}, {"bkg_reco": x.copy()}
        def standin(seed):
            raise AssertionError("the runner's stand-in has no draws")
        with mock.patch.object(np.random, "default_rng", standin):
            _, _, n = d.M.moved(inputs, bkg, 1)
            self.assertIs(np.random.default_rng, standin)
        self.assertEqual(set(n), {*N.COORD_KEYS, "bkg_reco"})

        def far(i, b, seed):
            i = {**i, "MCreco": np.asarray(i["MCreco"], float) + 1.0}
            return i, b
        with mock.patch.object(N, "jittered", far), self.assertRaisesRegex(d.M.Refused, "another bin"):
            d.M.moved(inputs, bkg, 1)

    def test_everything_is_put_back(self):
        import s5e_trace
        import s5n_pseudo
        import s5p_numerics as N
        full_run()
        d, loop = deploy(), loop_folder(deploy())
        names = [(s5n_pseudo, n) for n in ("write_product", "build_pseudo", "truth_weight")] + [(s5e_trace, "measured_side"), (N, "unfold_one"),
                                                                                               (d.L, "settings_problem"), (np.random, "default_rng")]
        before = [getattr(m, n) for m, n in names]
        t = d.M.Task("round1", "q3", 997000)
        with self.assertRaisesRegex(ValueError, "planted"), d.M.change(t, RUN["out"], d.M.stage_of(loop)):
            self.assertIsNot(s5e_trace.measured_side, before[3])
            raise ValueError("planted")
        for (m, n), was in zip(names, before):
            self.assertIs(getattr(m, n), was, n)

    def test_nothing_is_written_without_the_change(self):
        import contextlib
        import s5n_pseudo
        full_run()
        d, loop, wrote = deploy(), loop_folder(deploy()), []
        with mock.patch.object(s5n_pseudo, "write_product", lambda *a: wrote.append(a)), \
                mock.patch.object(s5n_pseudo, "build_pseudo", s5n_pseudo.build_pseudo), \
                mock.patch.object(d.L, "install", lambda *a: contextlib.nullcontext()):
            with d.M.change(d.M.Task("wless", "q3", 997000), RUN["out"], d.M.stage_of(loop)):
                with self.assertRaisesRegex(d.M.Refused, "not applied exactly once"):
                    s5n_pseudo.write_product("x", {}, {})
        self.assertEqual(wrote, [])


class LoopFolder(unittest.TestCase):
    """The two jobs of the loop tests must have ended cleanly, and the six runs carry their listed sums."""
    @classmethod
    def setUpClass(cls):
        cls.d = deploy()
        cls.loop = loop_folder(cls.d)

    def refuses(self, path, text, words):
        had = path.exists()
        raw = path.read_bytes() if had else None
        try:
            path.unlink() if text is None else path.write_text(text)
            with self.assertRaisesRegex(self.d.M.Refused, words):
                self.d.M.listed_references(self.loop)
        finally:
            path.write_bytes(raw) if had else path.unlink()

    def test_six_sums(self):
        got = self.d.M.listed_references(self.loop)
        self.assertEqual(sorted(t.tid for t in got), sorted(SIX))

    def test_not_ended_cleanly(self):
        for job, n in (("first", 9), ("trees", 61)):
            log, good = self.loop / f"log-{job}", done(job, n)
            self.refuses(log / "DONE", None, f"loop_{job} has not ended")
            self.refuses(log / "SHA256SUMS", None, f"loop_{job} has not ended")
            for x in ("STOP", "FAILED"):
                self.refuses(log / x, "", f"loop_{job} has not ended cleanly with")
            for k, v in (("controls_pass", False), ("controls_pass", "true"), ("ended", n - 1), ("tasks", 0), ("job", "nets"),
                         ("declaration_sha256", "0" * 64)):
                self.refuses(log / "DONE", json.dumps({**good, k: v}), f"loop_{job} has not ended cleanly with")

    def test_sums(self):
        f = self.loop / "log-trees" / "SHA256SUMS"
        lines = f.read_text().splitlines(True)
        self.refuses(f, "".join(lines[1:]), "lists 0 sums")
        self.refuses(f, "".join(lines + lines[:1]), "lists 2 sums")

    def test_a_changed_run_is_not_copied(self):
        out = ROOT / "w-copy"
        out.mkdir()
        self.assertEqual(self.d.call("manifest", "--run-dir", out, "--loop", self.loop)[0], 0)
        f = self.loop / "runs" / "today" / "q3" / "lp_today_q3_s997001.npz"
        raw = f.read_bytes()
        try:
            f.write_bytes(raw + b"x")
            rc, text = self.d.call("references", "--run-dir", out)
        finally:
            f.write_bytes(raw)
        self.assertEqual(rc, 2)
        self.assertIn("not the file its job listed", text)
        self.assertFalse((out / "refs.json").exists())
        self.assertFalse((out / "ref" / f.name).exists())


class Gate(unittest.TestCase):
    def setUp(self):
        full_run()
        self.d, self.out = deploy(), ROOT / f"gate-{self.id().rsplit('.', 1)[1]}"
        (self.out / "log-w").mkdir(parents=True)
        shutil.copyfile(RUN["out"] / "manifest.json", self.out / "manifest.json")
        self.first = self.d.call("todo", "--run-dir", self.out)[1].split()[0]

    def gate(self, limit, now=1000.0, task=None):
        return self.d.M.gate(self.out, task or self.first, 1000.0, limit, now)

    def test_two_rounds_need_their_time(self):
        """Two rounds of 674 s are 0.374 h; the gate starts a run up to a set share of the limit."""
        self.assertEqual(self.d.M.seconds(self.out), 674.0)
        share = self.d.L.P_FRACTION
        self.assertEqual(self.gate(0.3745 / share), 0)
        self.assertEqual(self.gate(0.3740 / share), 3)
        self.assertIn("ask the director", (self.out / "log-w" / "STOP").read_text())
        self.assertEqual(self.gate(100.0), 3)  # stopped is stopped

    def test_the_real_limit_is_enough_and_not_after_a_late_start(self):
        self.assertEqual(self.gate(0.6), 0)
        self.assertEqual(self.gate(0.6, now=1000.0 + 900), 3)

    def test_ended_and_unknown(self):
        (self.out / "log-w" / f"{self.first}.end").write_text("1\n")
        self.assertEqual(self.gate(0.6), 4)
        self.assertEqual(self.gate(0.6, task="lp_today_q3_s997000"), 3)

    def test_leftovers(self):
        f = self.out / "runs" / "wless" / "q3" / "lp_wless_q3_s997000.npz"
        f.parent.mkdir(parents=True)
        for x in (f, f.with_name(f.name + ".partial-1"), f.with_name("other")):
            x.write_text("")
        self.assertEqual(self.d.M.leftovers(self.out), [str(f), str(f) + ".partial-1"])
        (self.out / "log-w" / "lp_wless_q3_s997000.end").write_text("1\n")
        self.assertEqual(self.d.M.leftovers(self.out), [])


class CommandLine(unittest.TestCase):
    def test_refusals(self):
        d = deploy()
        for argv in ((), ("read",), ("tasks", "--run-dir", "x"), ("manifest", "--run-dir", ROOT / "x", "--loop", "y"),
                     ("manifest", "--run-dir", ROOT / "x", "--loop", ROOT / "x")):
            self.assertEqual(d.call(*argv)[0], 2, argv)
        self.assertEqual(d.call("limit"), (0, "0:36:00\n"))

    def test_only_counts_and_controls_can_be_said(self):
        for rec in ({"xsec": 1.0}, {"largest_deviation": "x"}, {"control": "other"}, {"pass": 1}):
            with self.assertRaises(RuntimeError):
                deploy().M.say(**rec)

    def test_the_pins_are_the_committed_files(self):
        REAL.P.check_pins(REAL.CODE_PINS, REAL.REPO)


if __name__ == "__main__":
    unittest.main()
