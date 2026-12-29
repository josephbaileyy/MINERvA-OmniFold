"""Tests of lp_from_one.py: the limit itself, planted faults that go through a whole run, and the job loop_trees2 after the stop
of 27 December 2026.

Run: python3 -B nd-unfolding/loop_tests/test_lp_from_one.py
What is expected is typed here. Everything runs in the made-up deploy of test_lp_probe.py. Its stand-in for LightGBM answers exactly
1 when there is nothing to learn; here a file named in PLANT moves that answer, for one event or for all.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

import test_sbatch_lp as TS

TL, HERE = TS.TL, Path(__file__).resolve().parent
ONE = HERE / "lp_from_one.py"
OPS = {"opS": 2, "opL": 2, "opR": 2, "opC": 5}  # rounds
PLANTED = '''

import json as _json
import os as _os


def _planted(cls, answer):
    """{"off": distance, "all": every event or only the last, "round": which last fit of the run, from 1}"""
    ask = getattr(cls, answer)

    def ask_(self, X):
        out = ask(self, X)
        f = _os.environ.get("PLANT")
        if self.flat is None or not f or not _os.path.exists(f) or answer == "predict" and self.params["num_leaves"] != 31:
            return out  # the fit for missed events may have nothing to learn either; it isn't meant
        p = _json.load(open(f))
        cls.asked = getattr(cls, "asked", 0) + 1
        if cls.asked != p["round"]:
            return out
        w = _np.ones(len(X))
        w[slice(None) if p["all"] else slice(-1, None)] += p["off"]
        return w if answer == "predict" else _np.c_[1 / (1 + w), w / (1 + w)]
    setattr(cls, answer, ask_)


import numpy as _np
_planted(LGBMClassifier, "predict_proba")
_planted(LGBMRegressor, "predict")
'''
STUBS = TL.ROOT / "planted-stubs"
shutil.copytree(TL.SMOKE, STUBS)
with open(STUBS / "lightgbm.py", "a") as _fh:
    _fh.write(PLANTED)


class Limit(unittest.TestCase):
    """The check with the new limit, on one real record of the made-up deploy."""
    @classmethod
    def setUpClass(cls):
        cls.d = TL.deploy()

    def problem(self, rounds, kind="opL", truth="nominal", trees=1, **model):
        k, leaves = self.d.M.D.KINDS[kind], 31 if kind in ("opL", "opR") else 8
        ev = {"trace_checks": dict.fromkeys(("step1_mc_weights", "step2_pull_weights"), k["iters"]), "true_weights": k["true_weights"],
              "continued": k["continued"], "last": k["last"], "columns": {r: [5] * k["iters"] for r in ("step1", "step2", "reg")},
              "max_rel_oracle": [0.0] * k["iters"], "models": [{"trees": trees, "num_leaves": leaves, "most_leaves": 1, **model}] * k["iters"],
              "last_from_one": rounds}
        meta = {"refinement": {"ran": k["background"]}, "lp": {"background": {"template_rows": 1, "events": 1.0}, "evidence": ev},
                "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "num_threads": 32, "random_state": 42}] * 3}
        t = self.d.M.Task(kind, truth, 997000)
        code = f"""import sys, json; sys.path.insert(0, {str(HERE)!r}); sys.path.insert(0, {str(self.d.deploy / 'nd-unfolding/loop_tests')!r})
import lp_probe as L, lp_from_one as O
meta = json.loads({json.dumps(json.dumps(meta))}); t = L.Task({kind!r}, {truth!r}, 997000)
print(json.dumps(L.settings_problem(meta, t))); O.install(L, True); print(json.dumps(L.settings_problem(meta, t)))"""
        r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=60, env={**os.environ, "PYTHONPATH": str(TL.SMOKE)})
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        old, *said, new = r.stdout.splitlines()
        self.assertEqual(said, [f'[lp] from one: {json.dumps({"task": t.tid, "limit": 1e-06, "rounds": rounds})}'] if rounds else [])
        return json.loads(old), json.loads(new)

    def test_on_both_sides_of_the_limit(self):
        says = "the last fit had nothing to learn, and its answer is not the starting simulation"
        self.assertEqual(self.problem([0.0, 1e-12]), (None, None))
        self.assertEqual(self.problem([3.2e-9, 3.2e-9]), (says, None))  # what our own machine gave on 16 million events
        self.assertEqual(self.problem([0.0, 1e-6]), (says, None))
        for rounds in ([1.001e-6, 0.0], [0.0, 1.001e-6], [float("inf"), 0.0], [0.0], [], [0.0] * 3):
            self.assertEqual(self.problem(rounds), (says, says), rounds)
        self.assertEqual(self.problem([0.0] * 4 + [1.001e-6], "opC"), (says, says))
        self.assertEqual(self.problem([0.0] * 4 + [1e-6], "opC"), (says, None))

    def test_not_a_number_is_refused(self):
        self.assertIn("nothing to learn", self.problem([0.0, float("nan")])[1])

    def test_nothing_else_is_looser(self):
        for bad in ({"trees": 0}, {"trees": 401}, {"most_leaves": 32}, {"num_leaves": 32}):
            self.assertIn("the last fit has", self.problem([0.0, 0.0], **bad)[1], bad)
        self.assertIn("the last fit has", self.problem([0.0, 0.0], truth="gibuu")[1])  # one tree is allowed only at the unchanged simulation


class Refusals(unittest.TestCase):
    def call(self, *argv):
        r = subprocess.run([sys.executable, "-B", str(ONE), *map(str, argv)], capture_output=True, text=True, timeout=60,
                           env={**os.environ, "PYTHONPATH": str(TL.SMOKE)})
        return r.returncode, r.stderr

    def test_arguments_and_another_old_limit(self):
        d = TL.deploy()
        for a in ((), (d.deploy,), ("deploy", "limit", "nets")):
            self.assertEqual(self.call(*a)[0], 2, a)
        self.assertEqual(self.call(d.deploy, "limit", "nets"), (0, ""))
        probe = "nd-unfolding/loop_tests/lp_probe.py"
        d.replace(probe, {"FROM_ONE = 1e-12": "FROM_ONE = 1e-11"})
        try:
            rc, err = self.call(d.deploy, "limit", "nets")
        finally:
            d.replace(probe, {"FROM_ONE = 1e-11": "FROM_ONE = 1e-12"})
        self.assertEqual((rc, err), (2, "refusing: lp_probe.py's limit is 1e-11, not 1e-12\n"))


class Job(TS.Base):
    """loop_trees stops as it did at NERSC, then loop_trees2."""
    def setUp(self):
        super().setUp()
        self.plant, self.log, self.one = self.bin / "plant.json", self.out / "log-trees", self.out.parent / "lp_from_one.py"
        self.env = {"PYTHONPATH": str(STUBS), "PLANT": str(self.plant), "LP_LANES": "4"}
        self.env["LP_TIME_BIN"] = str(self.bin / "only")

    def put(self, off, every, at=1):
        self.plant.write_text(json.dumps({"off": off, "all": every, "round": at}))

    def one_run(self, kind, new):
        """The run at the unchanged simulation, by the queue's own line; the exit code and what it printed."""
        tid = f"lp_{kind}_nominal_s997000"
        line, = (x.split("\t") for x in (self.out / "queues/trees.tsv").read_text().splitlines() if x.startswith(tid + "\t"))
        prog = [str(ONE), str(self.d.deploy)] if new else ["nd-unfolding/" + line[3]]
        r = subprocess.run([sys.executable, "-B", *prog, *line[4:]], cwd=self.d.deploy, capture_output=True, text=True, timeout=100,
                           env={**os.environ, "PYTHONPATH": str(STUBS), "PLANT": str(self.plant)})
        f = self.out / "runs" / kind / "nominal" / f"{tid}.npz"
        meta = None
        if f.exists():
            meta = TL.L.M.load_product(f)[1]
            f.unlink()
        said = re.findall(r"^\[lp\] from one: (.*)$", r.stdout, re.M)
        return r.returncode, meta, [json.loads(x) for x in said], r.stdout + r.stderr

    def first(self):
        self.ready()
        p = self.sh("first")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.d.call("tasks", "--run-dir", self.out, "--job", "trees")

    def test_the_planted_faults_go_through_a_whole_run(self):
        self.first()
        sha = hashlib.sha256(ONE.read_bytes()).hexdigest()
        for kind, n in OPS.items():
            for every in (False, True):  # one event, or every answer times the same factor
                for at in (1, n):
                    with self.subTest(kind=kind, every=every, round=at):
                        self.put(1.01e-6, every, at)
                        rc, meta, said, text = self.one_run(kind, True)
                        self.assertEqual((rc, meta, len(said)), (2, None, 1), text)
                        self.assertIn("its answer is not the starting simulation", text)
                        self.assertEqual((said[0]["limit"], len(said[0]["rounds"])), (1e-6, n))
                        self.assertAlmostEqual(said[0]["rounds"][at - 1], 1.01e-6, delta=1e-12)
            self.put(9.9e-7, True, n)
            rc, meta, said, text = self.one_run(kind, True)
            self.assertEqual(rc, 0, text)
            self.assertEqual(meta["lp"]["from_one"], {"limit": 1e-6, "was": 1e-12, "lp_from_one_sha256": sha})
            self.assertEqual(meta["lp"]["evidence"]["last_from_one"], said[0]["rounds"])
            self.assertAlmostEqual(max(said[0]["rounds"]), 9.9e-7, delta=1e-12)
            rc, meta, said, text = self.one_run(kind, False)  # the old limit
            self.assertEqual((rc, meta, said), (2, None, []), text)

    def stopped(self):
        """The first job, then loop_trees with rounding above the old limit in one run; the last runs of the queue never start."""
        self.first()
        self.put(3e-9, True)
        self.tool("only", f'id=$(basename "$3" .time); [ "$id" = lp_opL_nominal_s997000 ] || unset PLANT\nexec {self.bin}/time "$@"')
        p = self.sh("trees", **self.env)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)

    def test_the_second_trees_job(self):
        self.stopped()
        stop = (self.log / "STOP").read_text()
        self.assertEqual(stop, "run lp_opL_nominal_s997000 stopped at a check or a fault in the code (rc=2)\n")
        old = (self.log / "SHA256SUMS").read_text()
        ended = {f.stem: f.read_text() for f in self.log.glob("*.end")}
        self.assertTrue(0 < len(ended) < 61)
        self.refused("trees", "stopped at a check: ask the director", "repeat", **self.env)
        self.refused("trees", "lp_from_one.py is not the reviewed one", "again", **self.env)
        self.one.write_bytes(ONE.read_bytes() + b"\n")
        self.refused("trees", "lp_from_one.py is not the reviewed one", "again", **self.env)
        self.one.write_bytes(ONE.read_bytes())
        self.refused("trees", "job name loop_trees is not loop_trees2", "again", **self.env, LP_NAME="loop_trees")
        self.refused("nets", "only trees may run again", "again", **self.env)
        for text in (stop + "run lp_x stopped at a check or a fault in the code (rc=2)\n", stop.replace("opL", "opS"), ""):
            (self.log / "STOP").write_text(text)
            self.refused("trees", "did not stop at the known check alone", "again", **self.env)
        (self.log / "STOP").write_text(stop)
        p = self.sh("trees", "again", **self.env)
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        first = self.out / "log-trees-first"
        self.assertIn(f"[lp] again: {len(ended)} finished runs stay, checked against {first}/SHA256SUMS\n", p.stdout)
        self.assertEqual(((first / "STOP").read_text(), (first / "SHA256SUMS").read_text()), (stop, old))
        self.assertEqual({k: (self.log / f"{k}.end").read_text() for k in ended}, ended)  # they weren't run again
        self.assertEqual(len(list((self.log / "tasks").glob("*.log"))), 61 - len(ended))
        rows = (self.log / "SHA256SUMS").read_text().splitlines()
        self.assertEqual((len(rows), set(old.splitlines()) - set(rows)), (61, set()))
        done = json.loads((self.log / "DONE").read_text())
        self.assertEqual((done["job"], done["tasks"], done["ended"], done["controls_pass"]), ("trees", 61, 61, True))
        said = [json.loads(x) for x in re.findall(r"^\[lp\] from one: (.*)$", p.stdout, re.M)]
        want = {f"lp_{k}_nominal_s997000": n for k, n in OPS.items() if f"lp_{k}_nominal_s997000" not in ended}
        self.assertEqual({x["task"]: len(x["rounds"]) for x in said}, want)
        for x in said:
            self.assertAlmostEqual(max(x["rounds"]), 3e-9 if "_opL_" in x["task"] else 0.0, delta=1e-12)
        self.the_reader(70)
        self.refused("trees", "the trees job finished", "again", **self.env)
        (self.log / "DONE").unlink()
        (self.log / "STOP").write_text(stop)
        self.refused("trees", "already repeated once", "again", **self.env)

    def the_reader(self, n):
        """lp_read.py takes the products only through lp_from_one.py: with the old limit control 5 fails."""
        nets = [t.tid for t in TL.D.tasks_of("nets")]
        (self.out / "log-nets").mkdir()
        (self.out / "log-nets/FAILED").write_text("made up\n")
        (self.out / "log-nets/SHA256SUMS").write_text("")
        code = f"""import sys, pathlib; new = sys.argv[1] == "new"
sys.path.insert(0, {str(HERE)!r}); sys.path.insert(0, {str(self.d.deploy / 'nd-unfolding/loop_tests')!r})
import lp_probe as L, lp_from_one as O
if new: O.install(L, False)
import lp_read as Q
p = Q.Products(pathlib.Path({str(self.out)!r}), {nets}); c = p.controls["settings"]
print(len(p.sums), len(c["failed"]))"""
        for limit, failed in (("new", 0), ("old", 1)):
            r = subprocess.run([sys.executable, "-B", "-c", code, limit], capture_output=True, text=True, timeout=100,
                               env={**os.environ, "PYTHONPATH": str(TL.SMOKE)})
            self.assertEqual((r.returncode, r.stdout), (0, f"{n} {failed}\n"), r.stderr[-1500:])

    def test_a_fault_above_the_new_limit_stops_it_again(self):
        self.stopped()
        self.one.write_bytes(ONE.read_bytes())
        self.put(1.01e-6, True)
        p = self.sh("trees", "again", **self.env)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("stopped at a check or a fault in the code (rc=2)", (self.log / "STOP").read_text())
        self.assertRegex(p.stdout, r'\[lp\] from one: \{"task": "lp_op._nominal_s997000", "limit": 1e-06, "rounds": \[1\.0[0-9]*e-06')
        self.assertFalse((self.log / "DONE").exists())

    def test_a_changed_finished_product_stops_it(self):
        self.stopped()
        self.one.write_bytes(ONE.read_bytes())
        name = (self.log / "SHA256SUMS").read_text().split()[1]
        with open(self.out / name, "ab") as fh:
            fh.write(b"x")
        self.assertEqual(self.sh("trees", "again", **self.env).returncode, 1)
        self.assertEqual((self.log / "STOP").read_text(), "a finished product is not the listed one\n")
        self.assertEqual(list((self.log / "tasks").glob("*.log")), [])


if __name__ == "__main__":
    unittest.main()
