"""Tests of rule_probe.py and sbatch_rule.sh on made-up events (LightGBM and ROOT are stand-ins; no cluster, no real file).

Run: python3 -B nd-unfolding/larger_trees/test_rule_probe.py
The made-up run is test_lt_probe.py's, with this check's files added. What is expected is typed here, not read from the code.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

import test_lt_probe as TL
import lt_probe as L
import rule_probe as Q

HERE = Path(__file__).resolve().parent
DEV = TL.DEV  # D1 to D4: tilt_W, prod_pt_eavail, bump_low_q3, tilt_eavail
SPLITS = (991000, 994001, 994002, 994003, 994004, 994005, 994006, 994007, 994008, 994009)
FILES = ("rule_probe.py", "rule_read.py", "starts.tsv", "sbatch_rule.sh")


class Declared(unittest.TestCase):
    def test_the_80_runs(self):
        runs = Q.all_runs(DEV)
        self.assertEqual({(r.method, r.truth, r.seed) for r in runs}, {(m, t, s) for m in ("today", "copy") for t in DEV.values() for s in SPLITS})
        self.assertEqual(len(runs), 80)
        self.assertEqual({(r.arm, r.trees) for r in runs}, {("B0u", "S")})
        self.assertTrue(all((r.shift == 0) == (r.method == "today") for r in runs))
        self.assertTrue(all(r.shift in (0, r.start) for r in runs))

    def test_the_starts(self):
        rows = [ln.split("\t") for ln in (HERE / "starts.tsv").read_text().splitlines()]
        self.assertEqual(rows[0], ["part", "method", "truth", "split", "start"])
        self.assertEqual(len(rows), 241)
        final = [("final", m, f"K{k}", str(s)) for m in ("today", "new") for k in range(1, 7) for s in range(995000, 995010)]
        want = [("check", m, d, str(s)) for m in ("today", "copy") for d in DEV for s in SPLITS]
        want += [("verdict", "new", d, str(s)) for d in DEV for s in SPLITS] + final
        self.assertEqual([tuple(r[:4]) for r in rows[1:]], want)
        got = [int(r[4]) for r in rows[1:]]
        self.assertEqual(len(set(got) | {x + 3 for x in got}), 480)  # the refinement trains with start + 3
        self.assertFalse(set(got) & {*range(1, 9), 42, 45})  # what step 1 uses
        self.assertEqual((HERE / "starts.tsv").read_text(), Q.make_starts())

    def test_a_changed_list_is_refused(self):
        text, keep = Q.STARTS.read_text(), Q.STARTS
        a, b = (ln.split("\t")[4] for ln in text.splitlines()[1:3])
        with tempfile.TemporaryDirectory() as t:
            Q.STARTS = Path(t) / "starts.tsv"
            try:
                for new, why in ((text.replace(f"\t{b}\n", f"\t{a}\n"), "twice"), (text.replace(f"\t{b}\n", f"\t{b[:-1]}1\n"), "twice, or"),
                                 (text.replace("check\ttoday\tD1", "check\ttoday\tD2", 1), "exactly"),
                                 ("\n".join(text.splitlines()[:-1]) + "\n", "exactly")):
                    Q.STARTS.write_text(new)
                    with self.assertRaisesRegex(Q.Refused, why):
                        Q.read_starts()
            finally:
                Q.STARTS = keep

    def test_the_pins_and_the_price(self):
        Q.check_code()
        self.assertEqual(set(Q.RULE.values()), {
            "46926d7e05e4c7858f2b380de0e0a800a00fe63ac450888ac1e3bd13aa7dac63", "ed2a06fc14b2fbf60fbd8df0c82c39b2b9efecca5bbde37b2b2bf63197344a22",
            "286618892f8235a4155b15ba27c59adb939944b781548f1b09a96ff9eb8f21f1"})
        self.assertEqual(Q.JOB_LIMIT_H, 2.0)
        self.assertLess(80 * 527 / 8 / 3600, 0.95 * Q.JOB_LIMIT_H)

    def test_lt_probe_is_left_as_it_was(self):
        was = {k: getattr(L, k) for k in ("product_path", "block", "check_namespace", "array_problem")}
        with self.assertRaises(ZeroDivisionError):
            with Q.ours():
                self.assertIs(L.product_path, Q.product_path)
                1 / 0
        self.assertEqual({k: getattr(L, k) for k in was}, was)


class MadeUp(TL.MadeUp):
    def __init__(self, root: Path):
        super().__init__(root)
        new = self.deploy / "nd-unfolding/larger_trees"
        for n in FILES:
            shutil.copyfile(HERE / n, new / n)
        for rel in Q.RULE:
            (self.deploy / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(L.REPO / rel, self.deploy / rel)
        shutil.copyfile(HERE / "spectra_sigma.json", new / "spectra_sigma.json")
        self.replace("nd-unfolding/larger_trees/rule_probe.py", {L.sha256_path(HERE / "lt_probe.py"): L.sha256_path(new / "lt_probe.py")})
        self.L, was, path = self.M, sys.modules["lt_probe"], list(sys.path)
        spec = importlib.util.spec_from_file_location("rule_probe_made_up", new / "rule_probe.py")
        self.M = importlib.util.module_from_spec(spec)
        sys.modules["lt_probe"] = self.L
        try:
            spec.loader.exec_module(self.M)
        finally:
            sys.modules["lt_probe"] = was
            sys.path[:] = path

    def prepare(self, out: Path):
        said = [self.call("tasks", "--run-dir", out), self.call("manifest", "--run-dir", out)]
        (out / "rates.json").write_text(json.dumps({"seconds": {"B0uS": 500.0}}))
        return said


RUN: dict = {}
ALLOWED = [re.compile(p) for p in (
    r'\{"out": "rule_B0uS_(?:today|copy)_[A-Za-z0-9_]+\.npz", "rc": 0, "seconds": [0-9.]+\}', r'\{"queued": 80\}', r'\{"staged": 5\}',
    r'\{"control": "(?:product|inputs-139|truth)", "pass": true, "checked": [0-9]+, "failed": 0\}',
    r'\{"job": "check", "tasks": 80, "pass": true\}',
    r"\[rule\] job= host=\S+ pin=[0-9a-f]{40} limit=2:00:00 start=[0-9TZ:-]+", r"\[rule\] queue rc=[0-9]+ end=[0-9TZ:-]+", r"\[rule\] done")]


def deploy() -> MadeUp:
    if "deploy" not in RUN:
        RUN["deploy"] = MadeUp(Path(tempfile.mkdtemp(prefix="rule-", dir=TL.TM.TMP.name)))
    return RUN["deploy"]


def all_80():
    if "out" not in RUN:
        d = deploy()
        out = d.root / "out"
        said = d.prepare(out) + [d.call("preflight", "--run-dir", out), d.call("stage", "--run-dir", out)]
        said += [d.call(*argv) for argv in d.lines(out, "check").values()]
        said.append(d.call("controls", "--run-dir", out, "--out", out / "controls.json"))
        RUN.update(out=out, said=said)
    return deploy(), RUN["out"], RUN["said"]


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.out, cls.said = all_80()
        cls.Q = cls.d.M
        cls.runs = {r.tid: r for r in cls.Q.all_runs(DEV)}
        cls.queue = cls.d.lines(cls.out, "check")

    def load(self, tid):
        return self.Q.M.load_product(self.Q.product_path(self.out / "runs", self.runs[tid]))

    def test_all_ran_and_passed(self):
        self.assertEqual([x for x in self.said if x[0] != 0], [])
        self.assertEqual(len([f for f in (self.out / "runs").rglob("*") if f.is_file()]), 80)
        res = json.loads((self.out / "controls.json").read_text())
        self.assertEqual({k: v["checked"] for k, v in res["controls"].items()}, {"inputs-139": 1, "product": 80, "truth": 40})

    def test_only_allowed_lines_are_printed(self):
        for _, text in self.said:
            for line in text.splitlines():
                self.assertTrue(any(p.fullmatch(line) for p in ALLOWED), line)
        for rec in ({"s": 0.01}, {"pass": 0.2}, {"job": "0.2"}, {"largest_deviation": 0.1}):
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(RuntimeError):
                self.Q.say(**rec)
            self.assertEqual(out.getvalue(), "")

    def test_every_run_has_its_own_start_in_its_fits(self):
        listed = {tuple(r[:4]): int(r[4]) for r in (ln.split("\t") for ln in (HERE / "starts.tsv").read_text().splitlines()[1:])}
        seen = set()
        for tid, r in self.runs.items():
            _, meta = self.load(tid)
            d = next(k for k, v in DEV.items() if v == r.truth)
            start = listed["check", r.method, d, str(r.seed)]
            self.assertEqual([e["random_state"] for e in meta["estimator_params"]], [start] * 3)
            self.assertEqual(meta["refinement"]["classifier_params"]["random_state"], start + 3)
            self.assertEqual([(e["n_estimators"], e["num_leaves"]) for e in meta["estimator_params"]], [(100, 8)] * 3)
            self.assertEqual((meta["lt"]["start"], meta["lt"]["shift"], meta["lt"]["method"]), (start, start if r.method == "copy" else 0, r.method))
            self.assertEqual(meta["iters"], 5)
            seen.add(start)
        self.assertEqual(len(seen), 80)

    def test_todays_run_is_step_1s_run(self):
        """Bit for bit the five-iteration result that step 1 has at the same truth and split."""
        d = self.d
        out = d.root / "step1"
        met, d.M = d.M, d.L
        try:
            TL.MadeUp.prepare(d, out)
            self.assertEqual(d.call("stage", "--run-dir", out)[0], 0)
            self.assertEqual(d.call(*d.lines(out, "mainA")["lt_B0S_tilt_W_s991000"])[0], 0)
            p, _ = d.L.M.load_product(d.L.product_path(out / "runs", d.L.Task("B0", "S", "tilt_W", 991000)))
        finally:
            d.M = met
        ours, _ = self.load("rule_B0uS_today_tilt_W_s991000")
        np.testing.assert_array_equal(ours["xsec_flat"], p["xs_k5"])
        np.testing.assert_array_equal(ours["xtrue_flat"], p["xtrue_flat"])

    def test_the_copy_differs_a_little_and_has_the_same_truth(self):
        for s in (991000, 994009):
            a, b = (self.load(f"rule_B0uS_{m}_tilt_eavail_s{s}")[0] for m in ("today", "copy"))
            np.testing.assert_array_equal(a["xtrue_flat"], b["xtrue_flat"])
            d = np.max(np.abs(a["xsec_flat"] - b["xsec_flat"])) / np.max(a["xsec_flat"])
            self.assertTrue(0 < d < 1e-3, d)

    def test_a_copy_that_is_not_moved_is_todays_run(self):
        """Bit for bit: double precision alone changes nothing."""
        import s5p_numerics as N
        out, keep = self.d.root / "unmoved", N.jittered
        self.d.prepare(out)
        self.assertEqual(self.d.call("stage", "--run-dir", out)[0], 0)
        seen = []

        def unmoved(inputs, bkg, seed):
            seen.append(seed)
            return keep(inputs, bkg, None)  # double precision, no move
        N.jittered = unmoved
        tid = "rule_B0uS_copy_prod_pt_eavail_s994005"
        try:
            self.assertEqual(self.d.call(*self.d.lines(out, "check")[tid])[0], 0)
        finally:
            N.jittered = keep
        self.assertEqual(seen, [self.runs[tid].start])
        a, _ = self.Q.M.load_product(self.Q.product_path(out / "runs", self.runs[tid]))
        b, moved = self.load("rule_B0uS_today_prod_pt_eavail_s994005")[0], self.load(tid)[0]
        np.testing.assert_array_equal(a["xsec_flat"], b["xsec_flat"])
        self.assertGreater(np.max(np.abs(moved["xsec_flat"] - b["xsec_flat"])), 0)

    def failed(self, tid, change=None, meta_change=None):
        """The controls that fail after one product was changed, or removed."""
        with tempfile.TemporaryDirectory(dir=self.d.root) as t:
            for r in self.runs.values():
                f = self.Q.product_path(Path(t) / "runs", r)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.symlink_to(self.Q.product_path(self.out / "runs", r))
            f = self.Q.product_path(Path(t) / "runs", self.runs[tid])
            p, meta = self.load(tid)
            f.unlink()
            if change or meta_change:
                (change or (lambda p: None))(p)
                (meta_change or (lambda m: None))(meta)
                np.savez(f, **p, meta=json.dumps(meta))
            res = self.Q.controls(Path(t))
            return {k for k, c in res["controls"].items() if not c["pass"]}

    def test_the_controls_can_fail(self):
        tid = "rule_B0uS_copy_tilt_W_s994003"
        self.assertEqual(self.failed(tid), {"product", "truth"})

        def ulp(p):
            i = np.flatnonzero(p["xtrue_flat"])[2]
            p["xtrue_flat"][i] = np.nextafter(p["xtrue_flat"][i], np.inf)
        self.assertEqual(self.failed(tid, ulp), {"truth"})
        self.assertEqual(self.failed(tid, lambda p: p.pop("xtrue_flat")), {"product", "truth"})
        self.assertEqual(self.failed(tid, lambda p: p["xtrue_flat"].__setitem__(0, np.nan)), {"product", "truth"})

        def put(value, *path):
            def change(m):
                for k in path[:-1]:
                    m = m[k]
                m[path[-1]] = value
            return change
        for change in (put(42, "estimator_params", 1, "random_state"), put(45, "refinement", "classifier_params", "random_state"),
                       put(400, "estimator_params", 0, "n_estimators"), put(0, "lt", "shift"), put(1, "lt", "start"),
                       put("today", "lt", "method"), put({}, "lt", "rule_sha256"), put(4, "iters"), put(994004, "pseudo_seed")):
            self.assertEqual(self.failed(tid, meta_change=change), {"product", "truth"})

    def test_a_bin_without_a_finite_value_is_no_failure(self):
        for v in (np.nan, np.inf, -1.0, 0.0):
            self.assertEqual(self.failed("rule_B0uS_today_tilt_W_s994003", lambda p, v=v: p["xsec_flat"].__setitem__(5, v)), set())

    def test_a_file_too_many(self):
        f = self.out / "runs/today/tilt_W/other.npz"
        f.write_bytes(b"x")
        try:
            self.assertFalse(self.Q.controls(self.out)["controls"]["product"]["pass"])
        finally:
            f.unlink()

    def refused(self, argv, why):
        rc, text = self.d.call(*argv)
        self.assertEqual(rc, 2, text)
        self.assertIn(why, text)

    def test_wrong_settings(self):
        tid = "rule_B0uS_copy_tilt_W_s994001"

        def edited(**change):
            argv = list(self.queue[tid])
            for k, v in change.items():
                argv[argv.index("--" + k.replace("_", "-")) + 1] = str(v)
            return argv
        self.refused(edited(estimator_seed=42), "the random start of this run is")
        self.refused([x for i, x in enumerate(self.queue[tid]) if "--estimator-seed" not in self.queue[tid][max(0, i - 1):i + 1]], "the random start of this run is")
        self.refused(edited(iters=10), "runs 5 iterations")
        self.refused(edited(task="rule_B0uS_today_tilt_W_s994001"), "the random start of this run is")
        self.refused(edited(task="rule_B0uS_copy_nuwro_s994001"), "not a declared run")
        self.refused(edited(pseudo_seeds="994002:994002"), "the split of this task")
        self.refused(edited(mc_fraction="quarter"), "half of the simulation")
        self.refused([*self.queue[tid], "--capacity", "400,31"], "trees S are")
        self.refused(self.queue[tid], "exists")

    def test_changed_code_starts_or_texts(self):
        d = self.d.deploy
        for f, why in ((self.Q.STARTS, "is not the one this queue"), (self.Q.HERE / "rule_probe.py", "is not the one this queue"),
                       (self.Q.HERE / "lt_probe.py", "is not the bound file"), (d / next(iter(Q.RULE)), "is not the bound file"),
                       (self.Q.L.DRAW, "is not the one this queue")):
            keep = f.read_bytes()
            f.write_bytes(keep + b"\n")
            try:
                self.refused(self.queue["rule_B0uS_copy_tilt_W_s994001"], why)
            finally:
                f.write_bytes(keep)

    def test_preflight(self):
        self.assertEqual(self.d.call("preflight", "--run-dir", self.out), (0, ""))
        for name, old, new, why in (("queues/check.tsv", "--iters\t5", "--iters\t6", "the queue is not"),
                                    ("manifest.json", "rule_read.py", "rule_reed.py", "the manifest is not"),
                                    ("rates.json", "B0uS", "B0S", "no time for this kind")):
            f = self.out / name
            keep = f.read_text()
            f.write_text(keep.replace(old, new, 1))
            try:
                self.refused(["preflight", "--run-dir", self.out], why)
            finally:
                f.write_text(keep)

    def test_sums_and_leftovers(self):
        with tempfile.TemporaryDirectory(dir=self.d.root) as t:
            log = Path(t)
            self.assertEqual(self.d.call("sums", "--run-dir", self.out, "--log", log), (0, ""))
            self.assertEqual(len((log / "SHA256SUMS").read_text().splitlines()), 80)
            for r in self.runs.values():
                (log / f"{r.tid}.end").touch()
            (log / "rule_B0uS_copy_tilt_W_s994001.end").unlink()
            self.assertEqual(self.d.call("leftovers", "--run-dir", self.out, "--log", log),
                             (0, f"{self.out}/runs/copy/tilt_W/rule_B0uS_copy_tilt_W_s994001.npz\n"))


class JobScript(unittest.TestCase):
    """sbatch_rule.sh with stand-ins for Slurm. The runs themselves are test_lt_probe's and Check's; here a stand-in copies the
    finished products, so that the script's own steps are what is tested."""

    @classmethod
    def setUpClass(cls):
        cls.d, cls.done, _ = all_80()
        cls.pin = cls.d.commit()

    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=self.d.root)
        self.addCleanup(t.cleanup)
        self.out, self.bin = Path(t.name).resolve() / "out", Path(t.name).resolve() / "bin"
        self.out.mkdir()
        self.bin.mkdir()
        self.failing = self.bin / "fail"  # a run named in it fails once
        self.tool("python3", f'exec {sys.executable} -B "$@"')
        self.tool("time", f'id=$(basename "$3" .time)\nif [ "$id" = "$(cat {self.failing} 2>/dev/null)" ]; then rm {self.failing}; exit $(cat {self.bin}/rc); fi\n'
                          'echo "Maximum resident set size (kbytes): 1000" > "$3"\n'
                          f'm=${{id#rule_B0uS_}}; m=${{m%%_*}}; t=${{id#rule_B0uS_${{m}}_}}; t=${{t%_s*}}\nmkdir -p {self.out}/runs/$m/$t && cp {self.done}/runs/$m/$t/$id.npz {self.out}/runs/$m/$t/')
        (self.bin / "rc").write_text("137")
        self.squeue("")

    def tool(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def squeue(self, lines, rc=0):
        self.tool("squeue", f"printf '%s' '{lines}'\nexit {rc}")

    def sh(self, *more, pin=None, **env):
        e = {**os.environ, "LT_SMOKE": "1", "LT_LANES": "2", "LT_TIME_BIN": str(self.bin / "time"),
             "PYTHONPATH": str(TL.TM.STUBS), "PATH": f"{self.bin}:{os.environ['PATH']}", **env}
        e.pop("SLURM_JOB_ID", None)
        if not e["LT_SMOKE"]:
            del e["LT_SMOKE"]
        before = sorted(self.out.rglob("*"))
        p = subprocess.run(["bash", str(HERE / "sbatch_rule.sh"), str(self.d.deploy), pin or self.pin, str(self.out), *more],
                           capture_output=True, text=True, env=e, timeout=100)
        if p.returncode == 2:  # a refusal writes nothing
            self.assertEqual(sorted(self.out.rglob("*")), before)
        return p

    def refused(self, why, *more, **kw):
        p = self.sh(*more, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)

    def ready(self):
        self.d.prepare(self.out)
        (self.out / "fence.txt").write_text("other_\n")

    def test_the_script_is_the_declared_one(self):
        text = (HERE / "sbatch_rule.sh").read_text()
        self.assertIn("#SBATCH --account=m5425\n", text)
        for word in ("ssh", "sbatch", "srun", "salloc", "scancel", "rm"):
            self.assertEqual(re.findall(rf"(?<![\w/]){word}(?![\w.])", text), [], word)

    def test_refusals_before_anything_is_written(self):
        self.refused("deploy HEAD", pin="0" * 40)
        self.refused("fourth argument", "again")
        self.refused("not inside a Slurm job", LT_SMOKE="")
        self.refused("job name", LT_NAME="lt_dry")
        self.refused("exceeds", LT_TIMELIMIT="2:00:01")
        self.refused("could not read", LT_TIMELIMIT="abc")
        self.refused("naming the fenced job-name prefixes")
        self.ready()
        self.squeue("other_x|PENDING|1")
        self.refused("fenced jobs")
        self.squeue("lt_rule|RUNNING|7")
        self.refused("another lt_rule job")
        self.squeue("", rc=1)
        self.refused("squeue failed")
        self.squeue("")
        self.refused("there is no first job", "repeat")
        (self.out / "rates.json").unlink()
        self.refused("rates.json is missing")
        (self.out / "rates.json").write_text("{}")
        self.refused("the preflight")
        (self.out / "runs").mkdir()
        self.refused("runs exists")

    def test_a_check_inside_a_run_stops_and_is_not_repeated(self):
        self.ready()
        self.failing.write_text("rule_B0uS_copy_tilt_W_s991000")
        (self.bin / "rc").write_text("2")
        self.assertEqual(self.sh().returncode, 1)
        self.assertIn("stopped at a check or a fault in the code (rc=2)", (self.out / "log-check/STOP").read_text())
        self.refused("stopped at a check: ask the director", "repeat")

    def test_the_gate_counts_with_the_jobs_own_limit(self):
        self.ready()
        self.assertEqual(self.sh(LT_TIMELIMIT="30:00").returncode, 1)
        self.assertIn("limit 0.5 h", (self.out / "log-check/STOP").read_text())

    def test_a_failure_and_its_one_repeat(self):
        self.ready()
        a = "rule_B0uS_copy_tilt_eavail_s994008"
        self.failing.write_text(a)
        p = self.sh()
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        log = self.out / "log-check"
        self.assertIn("of 80", (log / "FAILED").read_text())
        self.assertFalse((log / "DONE").exists())
        self.refused("exists")
        (self.out / "runs/copy/tilt_eavail" / f"{a}.npz.partial-77").write_text("x")
        p = self.sh("repeat")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        done = json.loads((log / "DONE").read_text())
        self.assertEqual((done["job"], done["tasks"], done["ended"], done["controls_pass"]), ("check", 80, 80, True))
        self.assertTrue((self.out / "log-check-first/leftovers" / f"{a}.npz.partial-77").exists())
        self.assertLess(len(list((log / "tasks").glob("*.log"))), 20)  # the finished runs are not made again
        self.assertEqual(len((log / "SHA256SUMS").read_text().splitlines()), 80)
        for text in (p.stdout, *(f.read_text() for f in self.out.rglob("*.log"))):
            for line in text.splitlines():
                self.assertTrue(any(x.fullmatch(line) for x in ALLOWED), line)
        self.refused("finished", "repeat")


if __name__ == "__main__":
    unittest.main(verbosity=1)
