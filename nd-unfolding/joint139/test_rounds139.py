#!/usr/bin/env python3
"""Tests of rounds139.py with a made-up scheduler: small batches, planned failures, no computing.

    python3 -B nd-unfolding/joint139/test_rounds139.py [-v]
"""
import contextlib
import io
import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import rounds139 as Q  # noqa: E402

UID, SIZE = 4321, 4
G5 = Q.GENERATORS


FAKE_SQUEUE = """#!{python} -S
import re, sys
for i, ln in enumerate(open({log!r}).read().splitlines(), {first}):
    o = lambda x: re.search(x + r"\\s*(\\S+)", ln)[1]
    row = [str(i), o(" -J"), "PENDING", o(" -A"), o(" -q") + "_1", o(" -N"), o(" -t").replace("24:", "1-00:"), "JobHeldUser" if "--hold" in ln else "Dependency"]
    each = [part.split(":") for part in (re.search(r"--dependency=(\\S+)", ln) or [0, ""])[1].split(",") if part]
    row.append(",".join(f"{{kind}}:{{j}}(unfulfilled)" for kind, *ids in each for j in ids) or "(null)")
    print("|".join(row){change})
"""


class Died(BaseException):
    """The job ends here, whatever the program was doing."""


class World:
    """Runs the list in order. ``plan`` {(job name, seed or None): outcome}; None means before the program starts.
    Outcomes that end the whole job: TIMEOUT, NODE_FAIL, "CANCELLED by N". Outcomes that end one step: OUT_OF_MEMORY, or an exit code."""

    def __init__(self, test, no_claim=(), seconds=90, stop_at=None):
        td = tempfile.TemporaryDirectory()
        test.addCleanup(td.cleanup)
        self.d, self.plan, self.spoil, self.seconds, self.stop_at = Path(td.name), {}, {}, seconds, stop_at or {}
        d = self.d
        (d / "r").mkdir()
        (d / "code.py").write_text("x = 1\n")
        form = lambda k: {"seed_base": 0, "equal": {"hypothesis.sha256": f"h-{k}"}}  # noqa: E731
        (d / "design.json").write_text(json.dumps({"cells": {"path": "cells.json"},
            "product_form": {"equal": {"iters": 5}, "code_sha256": {"a.py": "1"}, "nuisance": None}, "nulls": {g: {"form": form(g)} for g in G5},
            "power": {g["key"]: {"form": form(g["null"])} for g in Q.power_groups()}}))
        self.pin = {str(d / f): {"bytes": (d / f).stat().st_size, "sha256": Q.cells139.file_sha(d / f)} for f in ("code.py", "design.json")}
        self.run = {"schema": Q.SCHEMA, "root": str(d / "r"), "status": str(d / "r/status"), "design": str(d / "design.json"), "v": "V.npz", "no_claim": list(no_claim), "uid": UID, "size": SIZE,
                    "wait": 0, "queue_factor": {"regular": 1.0}, "pinned": self.pin, "step_memory_gb": 40, "queue": {"account": "a", "qos": "regular", "limit": "8:00:00", "finish_limit": "24:00:00"},
                    "hypotheses": {g: f"h-{g}" for g in G5}, "alternatives": {p: p for p in ("P1", "P2", "P3")},
                    "inputs": {k: k for k in ("npz", "bkg", "bkg_sha256", "bank", "detector_dir", "flux_weights")}}
        (d / "run.json").write_text(json.dumps(self.run))
        self.names = [n for n, _ in Q.slots(no_claim)]
        self.id = {n: str(1000 + i) for i, n in enumerate(self.names)}
        (d / "r/jobs.tsv").write_text("".join(f"{n}\t{j}\n" for n, j in self.id.items()))
        self.row = {j: {"state": "PENDING", "elapsed": 0, "nodes": 1, "qos": "regular"} for j in self.id.values()}
        self.step = {j: {} for j in self.id.values()}
        self.made, self.calls, self.text, self.hide = [], [], "", set()

    # -- the scheduler's answers
    def jobs(self, ids):
        return {j: dict(self.row[j]) for j in ids}

    def steps(self, job):
        return {k: v for k, v in self.step[job].items() if (job, k) not in self.hide} | {"batch": {"state": "RUNNING", "exit": "0:0"}}

    # -- srun
    def popen(self, cmd):
        assert cmd[0] == "srun" and cmd[-2] == "step"
        job, k = self.id[self.now], str(len(self.step[self.id[self.now]]))
        self.step[job][k] = {"state": "COMPLETED", "exit": "0:0"}
        for c in json.loads(cmd[-1]):
            a = dict(zip(c[3::2], c[4::2]))
            first, last = map(int, a["--pseudo-seeds"].split(":"))
            out = Path(a["--out"])
            (out / "started").mkdir(parents=True, exist_ok=True)
            for seed in range(first, last + 1):
                p = out / f"{a['--tag']}_s{seed}.npz"
                if p.exists():
                    continue
                (out / "started" / f"{a['--tag']}_s{seed}.{job}.{k}").write_text("n\n")
                self.row[job]["elapsed"] += self.seconds
                end = self.plan.get((self.now, seed))
                if isinstance(end, int):
                    self.step[job][k] = {"state": "FAILED", "exit": f"{end}:0"}
                    return mock.Mock()
                if end == "OUT_OF_MEMORY":
                    self.step[job][k] = {"state": end, "exit": "0:125"}
                    return mock.Mock()
                if end:
                    self.step[job][k] = {"state": "CANCELLED", "exit": "0:15"}
                    self.row[job]["state"] = end
                    raise Died
                self.made.append((self.now, seed))
                m = {"pseudo_seed": seed, "iters": 5, "hypothesis": {"sha256": a["--hypothesis"]}, "code_sha256": {"a.py": "1"}, "nuisance_draw": None} | self.spoil.get(seed, {})
                raw = m.pop("raw", None)
                np.savez(p, xsec_flat=np.full(SIZE, m.pop("x", 1.0)), xtrue_flat=np.full(SIZE, m.pop("t", 1.0)), meta=raw or json.dumps(m))
        return mock.Mock()

    # -- the stopping program
    def seqstop(self, run, key, force=None):
        B = len(list((run.root / "cal" / key).glob("*.npz")))
        assert B in {sum(Q.BATCHES[:r]) for r in range(len(Q.BATCHES) + 1)}, "part of a batch"
        final = run.status / f"{key}-final.json"
        stop = final.exists() or force is not None or B >= self.stop_at.get(key, sum(Q.BATCHES))
        self.calls.append((self.now, key, B, force, stop))
        if stop and not final.exists():
            final.write_text(json.dumps({"B": B, "force": force}))
        print(f"{key}: {B} experiments, {'stopped' if stop else 'go on'}")
        return not stop

    def job(self, name):
        self.now, j = name, self.id[name]
        self.row[j].update(state="RUNNING", elapsed=20)
        early = self.plan.get((name, None))
        out = io.StringIO()
        try:
            if early:
                self.row[j]["state"] = early
                raise Died
            with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, {"SLURM_JOB_ID": j}), mock.patch.object(Q.subprocess, "Popen", self.popen), \
                    mock.patch.object(Q, "seqstop", self.seqstop):
                rc = Q.slot(Q.Run(self.d / "run.json", self), name)
            self.row[j]["state"] = "FAILED" if rc else "COMPLETED"
        except Died:
            pass
        except RuntimeError:
            self.row[j]["state"] = "FAILED"
        self.text += out.getvalue()

    def go(self, upto=None):
        for n in self.names:
            if self.row[self.id[n]]["state"] == "PENDING":
                self.job(n)
            if n == upto:
                return self
        return self

    def final(self):
        return {g: json.loads(p.read_text()) for g in G5 if (p := self.d / "r/status" / f"{g}-final.json").exists()}

    def fault(self):
        p = self.d / "r/status/fault.json"
        return json.loads(p.read_text()) if p.exists() else None

    def charge(self):
        return sum(r["elapsed"] * r["nodes"] for r in self.row.values()) / 3600


class List(unittest.TestCase):
    def test_seeds_are_the_declared_ones(self):
        for i, g in enumerate(G5):
            got = [s for r in range(1, 11) for part in Q.parts(Q.round_groups(r)[i]) for s in part]
            self.assertEqual(got, list(range(2200000 + 20000 * i, 2200000 + 20000 * i + 1999)), g)
        for j, g in enumerate(Q.power_groups()):
            self.assertEqual([s for p in Q.parts(g) for s in p], list(range(2451000 + 10000 * j, 2451200 + 10000 * j)))
        self.assertEqual([g["key"] for g in Q.power_groups()], [f"{p}-{g}" for g in ("mnvtune_v1", "genie_cv") for p in ("P1", "P2", "P3")])

    def test_the_order(self):
        s = Q.slots()
        self.assertEqual((len(s), len(dict(s))), (1 + 30 + 3 + 10 * 28, len(s)))
        seen = set()
        for name, before in s:
            self.assertLessEqual(set(before), seen)
            self.assertTrue(before or name == "start")
            seen.add(name)
        d = dict(s)
        self.assertEqual(d["power-P1-mnvtune_v1-1"], ["start"])
        self.assertEqual(len(d["power-finish-1"]), 30)
        self.assertEqual(d["round3-gibuu_cv-5"], ["round2-finish-3"])
        self.assertEqual(len(Q.slots(["nuwro_cv"])), len(s) - 50)
        self.assertFalse([n for n, _ in Q.slots(["nuwro_cv"]) if "nuwro" in n])
        no_genie = [n for n, _ in Q.slots(["genie_cv"])]                         # no calibration and no power
        self.assertEqual(len(no_genie), len(s) - 50 - 15)
        self.assertFalse([n for n in no_genie if n.endswith(tuple(f"genie_cv-{k}" for k in range(1, 6)))])
        self.assertEqual([g["first"] for g in Q.power_groups(["genie_cv"])], [2451000, 2461000, 2471000])      # the others keep their seeds


class Rounds(unittest.TestCase):
    def setUp(self):
        for k, v in (("BATCHES", [16, 16, 16, 15]), ("POWER_N", 16), ("PER_JOB", 8), ("PHASES", ["power", "round1", "round2", "round3", "round4"]), ("STEPS", 4)):
            p = mock.patch.object(Q, k, v)
            p.start()
            self.addCleanup(p.stop)

    def seed(self, r, g, k=0):
        return Q.round_groups(r)[G5.index(g)]["first"] + k

    def test_a_run_without_failures(self):
        w = World(self, stop_at={"nuwro_cv": 32}).go()
        self.assertIsNone(w.fault())
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 32 if g == "nuwro_cv" else 63 for g in G5})
        seeds = [s for _, s in w.made]
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertEqual(len(seeds), 6 * 16 + 4 * 63 + 32)
        self.assertEqual({n for n, s in w.made if "finish" in n}, set())
        self.assertEqual({n[-1] for n, *_ in w.calls}, {"1"})                     # each round is judged once, by finish 1
        for k in Q.power_groups():
            self.assertEqual(len(list((w.d / "r/pow" / k["key"]).glob("*.npz"))), 16)
        self.assertEqual(stat.S_IMODE((w.d / "r/status").stat().st_mode), 0o700)
        ok = re.compile(r"(power P\d-\w+: (complete|not complete)|\w+: \d+ experiments, (go on|stopped))")
        self.assertTrue(all(ok.fullmatch(ln) for ln in w.text.splitlines()), w.text)
        log = (w.d / "r/status/opened.log").read_text()
        self.assertIn(f"job {w.id['round2-finish-1']} rounds139.py judged-round1.json", log)

    def test_repeats(self):
        """Each allowed end, in a batch job and once more in finish 1: the same experiments are made again and nothing else is."""
        clean = {s for _, s in World(self).go().made}
        for end in ("TIMEOUT", "NODE_FAIL", "OUT_OF_MEMORY", "CANCELLED by 0", "CANCELLED by 99"):
            for early in (False, True):
                if early and end == "OUT_OF_MEMORY":
                    continue
                w = World(self)
                s = self.seed(2, "genie_mec", 3)
                w.plan = {("round2-genie_mec-1", None if early else s): end, ("round2-finish-1", s): end, ("power-P2-genie_cv-2", None): "BOOT_FAIL"}
                w.go()
                self.assertIsNone(w.fault(), (end, early))
                self.assertEqual({f["B"] for f in w.final().values()}, {63})
                seeds = [x for _, x in w.made]
                self.assertEqual((len(seeds), set(seeds)), (len(set(seeds)), clean))
                self.assertIn(("round2-finish-2", s), w.made)

    def test_a_third_failure_closes_one_generator(self):
        w = World(self)
        s = self.seed(3, "genie_cv", 9)
        w.plan = {(n, s): "OUT_OF_MEMORY" for n in ("round3-genie_cv-2", "round3-finish-1", "round3-finish-2")}
        w.go("round3-finish-2")
        self.assertTrue((w.d / "r/status/judged-round3.json").exists())          # finish 2 judges; it leaves nothing to finish 3
        w.go()
        self.assertIsNone(w.fault())
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 32 if g == "genie_cv" else 63 for g in G5})
        self.assertEqual(w.final()["genie_cv"]["force"], "closed")
        self.assertNotIn(s, [x for _, x in w.made])
        self.assertFalse([n for n, _ in w.made if n.startswith("round4-genie_cv")])

    def test_any_other_error_closes_without_a_repeat(self):
        w = World(self)
        s = self.seed(1, "gibuu_cv", 2)
        w.plan = {("round1-gibuu_cv-1", s): 1}
        w.go()
        self.assertEqual((w.final()["gibuu_cv"]["B"], w.final()["gibuu_cv"]["force"]), (0, "closed"))
        self.assertEqual({w.final()[g]["B"] for g in G5[:4]}, {63})
        self.assertFalse([n for n, _ in w.made if n == "round1-finish-1"])

    def test_a_power_set_that_fails_is_not_used(self):
        w = World(self)
        w.plan = {("power-P3-genie_cv-1", 2501000): 1}
        w.go()
        self.assertFalse((w.d / "r/pow/P3-genie_cv").exists())
        self.assertIn("power P3-genie_cv: not complete", w.text)
        self.assertEqual({f["B"] for f in w.final().values()}, {63})

    def fault_in(self, w, where, who):
        """After the fault no experiment is made."""
        w.go(where)
        self.assertEqual((w.fault() or {}).get("who"), who, w.text)
        n = len(w.made)
        w.go()
        self.assertEqual(len(w.made), n)
        self.assertEqual([ln for ln in w.text.splitlines() if "fault" in ln], [f"{who}: fault, for the director"])
        self.assertNotIn(w.fault()["why"], w.text)

    def test_faults(self):
        for k in range(11):
            w = World(self)
            s = self.seed(2, "nuwro_cv", 5)
            who = "nuwro_cv"
            if k == 0:
                w.spoil = {s: {"x": float("nan")}}
            elif k == 1:
                w.spoil = {s: {"iters": 4}}
            elif k == 2:
                w.spoil = {s: {"pseudo_seed": s + 1}}
            elif k == 3:
                w.spoil = {s: {"code_sha256": {"a.py": "2"}}}
            elif k == 4:
                w.plan = {("round2-nuwro_cv-1", s): 3}                             # the program refused an input
            elif k == 5:
                w.plan, who = {("round2-nuwro_cv-1", s): f"CANCELLED by {UID}"}, "run"
            elif k == 6:
                w.plan, who = {("round2-nuwro_cv-1", None): f"CANCELLED by {UID}"}, "run"
            elif k == 8:
                w.spoil = {s: {"t": float("nan")}}                                 # the true cross section
            elif k == 9:
                w.spoil = {s: {"raw": "[]"}}
            elif k == 10:
                w.spoil = {s: {"cost": float("inf")}}
            else:
                w.plan, who = {("round2-nuwro_cv-1", None): "CANCELLED"}, "run"
            with self.subTest(k):
                self.fault_in(w, "round2-finish-1", who)
                self.assertEqual(max(B for _, _, B, _, _ in w.calls), 16)

    def test_a_changed_file_is_a_fault(self):
        w = World(self).go("round1-finish-3")
        (w.d / "code.py").write_text("x = 2\n")
        self.fault_in(w, "round2-mnvtune_v1-1", "run")

    def test_the_first_job_reads_every_file(self):
        w = World(self)
        w.pin[str(w.d / "big.npz")] = {"bytes": 3, "sha256": "0" * 64}
        (w.d / "big.npz").write_bytes(b"abc")
        (w.d / "run.json").write_text(json.dumps(w.run))
        w.go()
        self.assertEqual((w.fault()["who"], w.made), ("run", []))

    def test_the_stopping_programs_error_is_a_fault(self):
        w = World(self).go("round1-finish-1")
        real = w.seqstop

        def bad(run, key, force=None):
            if key == "genie_mec":
                raise Q.Fault(key, "planted")
            return real(run, key, force)
        w.seqstop = bad
        self.fault_in(w, "round2-finish-1", "genie_mec")

    def test_finish_jobs_that_die(self):
        s = self.seed(2, "genie_cv", 1)
        w = World(self)
        w.plan = {("round2-genie_cv-1", s): "TIMEOUT", ("round2-finish-1", None): "NODE_FAIL"}
        self.assertEqual({f["B"] for f in w.go().final().values()}, {63})           # finish 2 repeats
        w = World(self)
        w.plan = {("round2-finish-1", None): "NODE_FAIL", ("round2-finish-2", None): "NODE_FAIL"}
        self.assertEqual({f["B"] for f in w.go().final().values()}, {63})           # finish 3 judges
        w = World(self)
        w.plan = {(f"round2-finish-{k}", None): "NODE_FAIL" for k in Q.FINISH}
        w.go()
        self.assertEqual((w.final(), {n[:6] for n, _ in w.made}), ({}, {"power-", "round1", "round2"}))      # nothing goes on without a judgement,
        self.assertEqual((w.fault()["who"], w.text.count("fault, for the director")), ("run", 1))             # and the director hears it
        w.now = "end"
        with mock.patch.object(Q, "seqstop", w.seqstop), contextlib.redirect_stdout(io.StringIO()):
            Q.end(Q.Run(w.d / "run.json", w))
        self.assertEqual({f["B"] for f in w.final().values()}, {32})               # round 2 is complete, so "end" judges it
        w = World(self)
        w.plan = {("round2-genie_cv-1", s): "TIMEOUT", ("round2-finish-1", None): "NODE_FAIL", ("round2-finish-2", None): "NODE_FAIL"}
        self.assertEqual({f["B"] for f in w.go().final().values()}, {63})           # finish 3 repeats too
        w = World(self)
        w.plan = {("round2-genie_cv-1", s): "TIMEOUT", ("round2-finish-1", None): "NODE_FAIL", ("round2-finish-2", None): "NODE_FAIL", ("round2-finish-3", s): "OUT_OF_MEMORY"}
        self.fault_in(w, "round2-finish-3", "genie_cv")                            # one repeat is still allowed, and no job is left for it
        self.assertIn("no job is left", w.fault()["why"])

    def test_a_missing_record_of_a_step(self):
        s = self.seed(2, "genie_mec", 3)
        for end in ("NODE_FAIL", "TIMEOUT"):                                      # Slurm lost the step; the job's own end decides
            w = World(self)
            w.plan = {("round2-genie_mec-1", s): end}
            w.go("round2-genie_mec-1")
            w.hide = {(w.id["round2-genie_mec-1"], k) for k in map(str, range(9))}
            self.assertEqual({f["B"] for f in w.go().final().values()}, {63})
            self.assertIn(("round2-finish-1", s), w.made)
        w = World(self)
        w.plan = {("round2-genie_mec-1", s): 1}                                   # the job itself passed, so without the step's record nobody can say why
        w.go("round2-genie_mec-1")
        w.hide = {(w.id["round2-genie_mec-1"], k) for k in map(str, range(9))}
        w.go("round2-finish-1")
        self.assertEqual((w.row[w.id["round2-finish-1"]]["state"], w.fault(), (w.d / "r/status/judged-round2.json").exists()), ("FAILED", None, False))
        w.hide = set()                                                            # it arrives late, and finish 2 decides
        w.go()
        self.assertEqual(w.final()["genie_mec"], {"B": 16, "force": "closed"})

    def test_an_experiment_that_began_twice_in_one_job(self):
        w = World(self)
        s = self.seed(2, "genie_mec", 3)
        w.plan = {("round2-genie_mec-1", s): "TIMEOUT"}
        w.go("round2-genie_mec-1")
        (w.d / f"r/work/cal/genie_mec/started/cal_genie_mec_s{s}.{w.id['round2-genie_mec-1']}.7").write_text("n\n")
        self.fault_in(w, "round2-finish-1", "genie_mec")

    def test_what_is_judged_is_what_was_checked(self):
        w = World(self).go("round2-gibuu_cv-2")
        name = f"cal_nuwro_cv_s{self.seed(2, 'nuwro_cv')}.npz"
        np.savez(w.d / "r/cal/nuwro_cv" / name, xsec_flat=np.full(SIZE, 9.0), meta="{}")
        self.fault_in(w, "round2-finish-1", "nuwro_cv")

    def test_a_changed_array_of_the_same_size_is_a_fault(self):
        for undo in (False, True):
            w = World(self)
            p = w.d / "flux.npy"
            p.write_bytes(b"1.0")
            w.pin[str(p)] = {"bytes": 3, "sha256": Q.cells139.file_sha(p)}
            (w.d / "run.json").write_text(json.dumps(w.run))
            w.go("round1-finish-3")
            keep = os.stat(p)
            p.write_bytes(b"2.0")
            os.utime(p, ns=(keep.st_atime_ns, keep.st_mtime_ns))                 # the time put back
            if undo:
                p.write_bytes(b"1.0")
                self.assertEqual({f["B"] for f in w.go().final().values()}, {63})
            else:
                self.fault_in(w, "round2-mnvtune_v1-1", "run")
        w = World(self)
        w.pin[str(p)] = {"bytes": 3, "sha256": Q.cells139.file_sha(p)}
        (w.d / "run.json").write_text(json.dumps(w.run))
        with mock.patch.object(Q.cells139, "file_sha", wraps=Q.cells139.file_sha) as read:
            w.go("power-finish-3")
        self.assertEqual([Path(c.args[0]).name for c in read.call_args_list].count("flux.npy"), 1)              # the first job only

    def test_a_file_that_changes_before_the_judgement(self):
        w = World(self).go("round2-gibuu_cv-2")
        w.plan = {}
        real = Q.Run.look

        def look(run, *a):
            (w.d / "code.py").write_text("x = 3\n")
            return real(run, *a)
        with mock.patch.object(Q.Run, "look", look):
            w.go("round2-finish-1")
        self.assertEqual(w.fault()["who"], "run")
        self.assertEqual(max(B for _, _, B, _, _ in w.calls), 16)

    def test_a_judge_that_dies_is_followed(self):
        """Finish 1 dies after its decision on the cost and before its record: finish 2 keeps that decision."""
        w, real = World(self).go("round2-gibuu_cv-2"), Q.Run.write

        def write(run, name, value):
            if name == "judged-round2.json" and w.now == "round2-finish-1":
                w.row[w.id[w.now]]["state"] = "NODE_FAIL"
                raise Died
            return real(run, name, value)
        with mock.patch.object(Q.Run, "write", write):
            w.go("round2-finish-1")
        cost = json.loads((w.d / "r/status/cost-round2.json").read_text())
        w.row[w.id["round2-finish-1"]]["elapsed"] = 10 ** 6
        w.go("round2-finish-2")
        self.assertEqual(json.loads((w.d / "r/status/judged-round2.json").read_text())["cost"], cost)

    def test_no_claim(self):
        w = World(self, no_claim=["genie_mec"]).go()
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 63 for g in G5 if g != "genie_mec"})
        self.assertNotIn("genie_mec", w.text)

    def test_a_no_claim_genie_has_no_power(self):
        w = World(self, no_claim=["genie_cv"]).go()
        self.assertIsNone(w.fault())
        self.assertFalse([n for n, _ in w.made if "genie_cv" in n])
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 63 for g in G5 if g != "genie_cv"})

    def test_files_that_nobody_checked_do_not_count(self):
        cost = lambda w: json.loads((w.d / "r/status/judged-round2.json").read_text())["cost"]  # noqa: E731
        clean = cost(World(self, no_claim=["nuwro_cv"]).go("round2-finish-1"))
        w = World(self, no_claim=["nuwro_cv"]).go("round1-finish-3")
        folder = w.d / "r/work/cal/nuwro_cv"
        folder.mkdir(parents=True)
        for r in (1, 2, 3):
            for k in range(8):
                (folder / f"cal_nuwro_cv_s{self.seed(r, 'nuwro_cv', k)}.npz").write_bytes(b"x")
        self.assertEqual(cost(w.go("round2-finish-1")), clean)
        self.assertEqual(clean["passed"], 2 * 4 * 16)

    def test_the_estimate_reads_the_charges_after_judging(self):
        w = World(self).go("round2-gibuu_cv-2")
        before, real = w.charge(), w.seqstop

        def slow(run, key, force=None):
            w.row[w.id[w.now]]["elapsed"] += 3600
            return real(run, key, force)
        w.seqstop = slow
        w.go("round2-finish-1")
        self.assertGreater(json.loads((w.d / "r/status/judged-round2.json").read_text())["cost"]["so_far"], before + 5)

    def test_a_third_failure_above_the_limit_is_still_a_closure(self):
        w = World(self)
        s = self.seed(2, "genie_cv", 9)
        w.plan = {(n, s): "OUT_OF_MEMORY" for n in ("round2-genie_cv-2", "round2-finish-1")}
        w.go("round2-finish-1")
        w.plan[("round2-finish-2", s)] = "OUT_OF_MEMORY"
        with mock.patch.object(Q, "LIMIT", w.charge() + 0.02):                     # the last repeat's own charge crosses it
            w.go("round2-finish-3")
        self.assertEqual(w.final()["genie_cv"], {"B": 16, "force": "closed"})
        self.assertEqual({w.final()[g]["force"] for g in G5 if g != "genie_cv"}, {"budget"})

    def test_the_report_names_the_excess(self):
        w = World(self).go()
        total = w.charge()
        for limit, over in ((total + 1, 0), (total - 0.25, 0.25)):
            with mock.patch.object(Q, "LIMIT", limit), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(Q.report(Q.Run(w.d / "run.json", w)), 0)
            self.assertIn(f"{over:.3f} above the limit; no charge is missing\n", out.getvalue())
        self.assertIn(f"{len(w.names)} COMPLETED", out.getvalue())
        a, b, c = (w.id[f"round1-gibuu_cv-{k}"] for k in (1, 2)), w.id["power-finish-3"], w.jobs
        for j in a:
            w.row[j]["elapsed"] = None
        w.row[w.id["start"]].update(state="PENDING", elapsed=None)               # has cost nothing yet
        with mock.patch.object(w, "jobs", lambda ids: {j: r for j, r in c(ids).items() if j != b}), contextlib.redirect_stdout(io.StringIO()) as out:
            Q.report(Q.Run(w.d / "run.json", w))
        self.assertIn("the charges of 3 jobs (power-finish-3, round1-gibuu_cv-1, round1-gibuu_cv-2)\n", out.getvalue())

    def test_a_late_record_is_asked_for_again(self):
        w = World(self)
        run, asked = Q.Run(w.d / "run.json", w), []

        def late(ids, real=w.jobs):
            asked.append(1)
            return {j: r for j, r in real(ids).items() if len(asked) > 2 or j != w.id["power-finish-3"]}
        w.jobs = late
        self.assertEqual((len(run.account()[0]), len(asked)), (len(w.id), 3))
        w.jobs = lambda ids: {}
        self.assertRaisesRegex(RuntimeError, "doesn't list every job", run.account)

    def test_the_estimate_before_a_round(self):
        """The limit is put just above and just below what the declaration's formula gives for round 3."""
        w = World(self, stop_at={"gibuu_cv": 32}).go("round2-finish-1")
        cost = json.loads((w.d / "r/status/judged-round2.json").read_text())["cost"]
        so_far = w.charge()
        cal = sum(r["elapsed"] for n, j in w.id.items() if n.startswith("round") for r in [w.row[j]]) / 3600
        need = 4 * 16 * 1.15 * cal / 160
        self.assertAlmostEqual(cost["with_next_round"], so_far + need, places=9)
        for limit, B in ((so_far + need * 1.0001, 48), (so_far + need * 0.9999, 32)):
            with mock.patch.object(Q, "LIMIT", limit):
                w = World(self, stop_at={"gibuu_cv": 32}).go("round3-finish-3")
                self.assertEqual({k: len(list((w.d / "r/cal" / k).glob("*.npz"))) for k in G5[:4]}, {k: B for k in G5[:4]})
                if B == 32:
                    self.assertEqual({w.final()[g]["force"] for g in G5[:4]}, {"budget"})
                    self.assertFalse([n for n, _ in w.made if n.startswith("round3")])

    def test_before_round_one_powers_numbers_are_used(self):
        w = World(self).go("power-finish-1")
        cost = json.loads((w.d / "r/status/judged-power.json").read_text())["cost"]
        power = sum(w.row[j]["elapsed"] for n, j in w.id.items() if n.startswith("power")) / 3600
        self.assertAlmostEqual(cost["with_next_round"], w.charge() + 5 * 16 * 1.15 * power / 96, places=9)

    def test_the_limit_during_a_round(self):
        """Round 2's last jobs find the charges over the limit: no repeat, and only complete batches are judged."""
        w = World(self).go("round1-finish-3")
        w.plan = {("round2-mnvtune_v1-1", self.seed(2, "mnvtune_v1", 1)): "TIMEOUT"}
        for n in w.names[w.names.index("round2-mnvtune_v1-1"):][:6]:
            w.job(n)
        with mock.patch.object(Q, "LIMIT", w.charge()):
            w.go()
        self.assertIsNone(w.fault())
        self.assertEqual({g: (f["B"], f["force"]) for g, f in w.final().items()}, {g: (32 if g in G5[1:3] else 16, "budget") for g in G5})
        self.assertFalse([n for n, _ in w.made if "finish" in n or n.startswith(("round2-nuwro", "round3"))])

    def test_the_limit_is_asked_again_before_a_repeat(self):
        w = World(self)
        w.plan = {("round1-genie_cv-1", self.seed(1, "genie_cv", 1)): "TIMEOUT"}
        w.go("round1-gibuu_cv-2")
        asked = []

        def charge(run, *a):
            asked.append(a)
            return 0.0 if len(asked) == 1 else Q.LIMIT + 0.1                      # the limit is passed while this job looks at the batches
        with mock.patch.object(Q.Run, "charge", charge):
            w.job("round1-finish-1")
        self.assertFalse([n for n, _ in w.made if n == "round1-finish-1"])
        self.assertEqual((w.fault(), {g: (f["B"], f["force"]) for g, f in w.final().items()}), (None, {g: (0 if g == "genie_cv" else 16, "budget") for g in G5}))

    def test_the_end_after_a_fault(self):
        w = World(self)
        w.spoil = {self.seed(2, "nuwro_cv", 5): {"iters": 4}}
        w.go()
        w.now = "end"
        run = Q.Run(w.d / "run.json", w)
        with mock.patch.object(Q, "seqstop", w.seqstop), contextlib.redirect_stdout(io.StringIO()):
            Q.end(run)
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 16 if g == "nuwro_cv" else 32 for g in G5})
        w = World(self).go("round1-finish-1")
        self.assertRaisesRegex(SystemExit, "there is no fault, and not every job has ended", Q.end, Q.Run(w.d / "run.json", w))
        for p in Q.PHASES:
            (w.d / f"r/status/judged-{p}.json").touch()
        self.assertRaisesRegex(SystemExit, "every round was judged", Q.end, Q.Run(w.d / "run.json", w))

    def test_the_end_goes_back_one_batch_if_the_stopping_program_refuses(self):
        w = World(self).go("round2-gibuu_cv-2")
        real = w.seqstop

        def bad(run, key, force=None):
            if key == "nuwro_cv" and len(list((run.root / "cal" / key).glob("*.npz"))) == 32:
                raise Q.Refused(key, "a number that is not finite")
            return real(run, key, force)
        w.seqstop = bad
        w.go()
        self.assertEqual(w.fault()["who"], "nuwro_cv")
        w.now = "end"
        with mock.patch.object(Q, "seqstop", bad), contextlib.redirect_stdout(io.StringIO()):
            Q.end(Q.Run(w.d / "run.json", w))
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 16 if g == "nuwro_cv" else 32 for g in G5})
        self.assertEqual(len(list((w.d / "r/work/cal/nuwro_cv").glob("*.npz"))), 32)  # nothing is deleted
        self.assertIn("not finite", json.loads((w.d / "r/status/end-nuwro_cv.json").read_text())["why"])
        with mock.patch.object(Q, "seqstop", side_effect=AssertionError("judged again")):
            Q.end(Q.Run(w.d / "run.json", w))                                     # a second call changes nothing
        self.assertEqual(len(list((w.d / "r/cal/nuwro_cv").glob("*.npz"))), 16)

    def end(self, w, seqstop):
        """(exit code, what is printed) of the command, with this in place of the stopping program."""
        w.now = "end"
        with mock.patch.object(Q, "seqstop", seqstop), mock.patch.object(Q, "Slurm", lambda: w), contextlib.redirect_stdout(io.StringIO()) as out:
            return Q.main(["end", "--run", str(w.d / "run.json")]), out.getvalue()

    def linked(self, w):
        return {g: len(list((w.d / "r/cal" / g).glob("*.npz"))) for g in G5}

    def test_the_end_goes_back_for_no_other_failure(self):
        """Such as a full disk: it stops, and after the repair the same batch is judged."""
        w = World(self)
        w.spoil = {self.seed(2, "gibuu_cv", 5): {"iters": 4}}
        w.go()

        def bad(run, key, force=None):
            if key == "nuwro_cv":
                raise Q.Fault(key, "the stopping program ended with 1: No space left on device")
            return w.seqstop(run, key, force)
        self.assertEqual(self.end(w, bad)[0], 5)
        self.assertEqual(self.linked(w), {g: 16 if g == "gibuu_cv" else 32 for g in G5})
        self.assertEqual(set(w.final()), set(G5[:3]))
        told, = (w.d / "r/status").glob("end-*.json")
        self.assertIn("No space left", json.loads(told.read_text())["why"])
        self.assertEqual(self.end(w, w.seqstop)[0], 0)
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 16 if g == "gibuu_cv" else 32 for g in G5})

    def test_the_end_goes_back_once(self):
        w = World(self).go("round2-finish-1")
        w.spoil = {self.seed(3, "gibuu_cv", 5): {"iters": 4}}
        w.go()

        def bad(run, key, force=None):
            raise Q.Refused(key, "a number that is not finite")
        self.assertEqual(self.end(w, bad), (5, "mnvtune_v1: fault, for the director\n"))
        self.assertEqual((self.linked(w)["mnvtune_v1"], w.final()), (32, {}))

    def test_the_end_judges_nothing_with_a_changed_file(self):
        for name in ("code.py", "design.json", "run.json"):
            w = World(self)
            w.spoil = {self.seed(2, "nuwro_cv", 5): {"iters": 4}}
            w.go()
            before, body = self.linked(w), (w.d / name).read_text()
            (w.d / name).write_text(body + " \n")
            with self.subTest(name):
                self.assertEqual(self.end(w, mock.Mock(side_effect=AssertionError("judged"))), (5, "run: fault, for the director\n"))
                self.assertEqual((self.linked(w), w.final()), (before, {}))
                (w.d / name).write_text(body)
                self.assertEqual(self.end(w, w.seqstop)[0], 0)
                self.assertEqual(len(w.final()), 5)

    def test_the_end_waits_for_running_experiments(self):
        w = World(self)
        w.spoil = {self.seed(2, "nuwro_cv", 5): {"iters": 4}}
        w.go("round2-finish-1")
        self.assertTrue(w.fault())
        job = w.row[w.id["round2-gibuu_cv-1"]]                                    # the last jobs still wait, which is no reason to wait for them
        for state in ("RUNNING", "COMPLETING", "SUSPENDED"):
            with mock.patch.dict(job, state=state), self.assertRaisesRegex(SystemExit, "still running"):
                self.end(w, mock.Mock(side_effect=AssertionError("judged")))
        late, jobs = w.id["round2-gibuu_cv-1"], w.jobs                            # or Slurm's records don't have the job yet
        with mock.patch.object(w, "jobs", lambda ids: {j: r for j, r in jobs(ids).items() if j != late}), self.assertRaisesRegex(SystemExit, "don't have 1 of the"):
            self.end(w, mock.Mock(side_effect=AssertionError("judged")))
        self.assertEqual((self.linked(w), w.final()), ({g: 16 for g in G5}, {}))
        self.assertEqual((self.end(w, w.seqstop)[0], len(w.final())), (0, 5))

    def test_the_end_names_the_final_records_that_were_there(self):
        """The stopping program was killed after it had written its last file, so the first call is a fault. The record is complete, and the second call keeps it."""
        w = World(self)
        w.spoil = {self.seed(2, "nuwro_cv", 5): {"iters": 4}}
        w.go()

        def killed(run, key, force=None):
            with contextlib.redirect_stdout(io.StringIO()):
                w.seqstop(run, key, force)
            raise Q.Fault(key, "the stopping program ended with -9")
        self.assertEqual(self.end(w, killed), (5, "mnvtune_v1: fault, for the director\n"))
        self.assertEqual(set(w.final()), {"mnvtune_v1"})
        code, text = self.end(w, w.seqstop)
        self.assertEqual((code, [ln for ln in text.splitlines() if "before this" in ln]), (0, ["mnvtune_v1: stopped before this, its final record stays"]))
        self.assertEqual({g: f["B"] for g, f in w.final().items()}, {g: 16 if g == "nuwro_cv" else 32 for g in G5})

    def test_files_of_a_later_batch_are_not_judged(self):
        """Such as 1,799 valid files that someone put into the folder in round one."""
        w = World(self).go("round1-gibuu_cv-2")
        g = Q.round_groups(2)[3]
        extra = w.d / "r/cal/nuwro_cv" / f"cal_nuwro_cv_s{g['first']}.npz"
        extra.parent.mkdir(parents=True)
        extra.write_bytes(b"x")
        w.job("round1-finish-1")
        self.assertEqual((w.fault()["who"], w.final()), ("nuwro_cv", {}))
        self.assertIn("1 files that don't belong", w.fault()["why"])
        self.assertEqual(self.end(w, w.seqstop)[0], 5)
        extra.unlink()
        self.assertEqual((self.end(w, w.seqstop)[0], {f["B"] for f in w.final().values()}, {f["force"] for f in w.final().values()}), (0, {16}, {"run ended"}))

    def test_a_job_that_is_not_the_listed_one(self):
        w = World(self).go("power-finish-3")
        with mock.patch.dict(os.environ, {"SLURM_JOB_ID": "7"}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(Q.slot(Q.Run(w.d / "run.json", w), "round1-genie_cv-1"), 5)

    def test_the_commands(self):
        run = Q.Run(World(self).d / "run.json", None)
        g = Q.power_groups()[4]
        c = run.command(g, [5, 6, 7])
        a = dict(zip(c[3::2], c[4::2]))
        self.assertEqual((a["--hypothesis"], a["--alternative"], a["--pseudo-seeds"], a["--tag"]), ("h-genie_cv", "P2", "5:7", "pow_P2-genie_cv"))
        self.assertNotIn("--alternative", run.command(Q.round_groups(1)[0], [1]))
        self.assertEqual(a["--stop-file"], str(run.status / "fault.json"))          # each experiment looks for it before it begins
        for n in (1, 3, 4, 5, 8, 9, 40):
            started = []
            with mock.patch.object(Q.subprocess, "Popen", lambda s: started.append(s) or mock.Mock()):
                run.make([(g, s) for s in range(n)])
            got = [x for s in started for c in json.loads(s[-1]) for a, b in [map(int, c[-1].split(":"))] for x in range(a, b + 1)]
            self.assertEqual((sorted(got), len(started)), (list(range(n)), min(n, 4)))


class Programs(unittest.TestCase):
    def setUp(self):
        self.w = World(self)
        self.run_ = Q.Run(self.w.d / "run.json", None)
        self.run_.status.mkdir(mode=0o700)
        p = mock.patch.object(Q, "ND", self.w.d)
        p.start()
        self.addCleanup(p.stop)

    def program(self, body):
        (self.w.d / "s5p_seqstop.py").write_text(body)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                r = Q.seqstop(self.run_, "g")
            except Q.Fault as e:
                return "fault", out.getvalue(), str(e)
        return r, out.getvalue(), ""

    def test_only_the_allowed_lines_come_through(self):
        self.assertEqual(self.program("print('g: 400 experiments, go on')"), (True, "g: 400 experiments, go on\n", ""))
        self.assertEqual(self.program("print('g: 400 experiments, stopped'); raise SystemExit(3)"), (False, "g: 400 experiments, stopped\n", ""))
        self.assertEqual(self.program("print('g: stopped'); raise SystemExit(3)")[0], False)
        for body in ("print('g: 400 experiments, go on p=0.012')", "raise SystemExit('T=1234')", "print('g: 400 experiments, go on'); raise SystemExit(1)", "print('h: 400 experiments, go on')"):
            r, text, _ = self.program(body)
            self.assertEqual((r, text), ("fault", ""), body)

    def test_only_its_own_refusal_is_one(self):
        """The exit code and the last line, both. A full disk, a lack of memory, a changed file or another program's exit code is another failure."""
        said = f"import sys; print('g: {Q.REFUSES[1]}', file=sys.stderr); "
        for body, kind in ((said + "raise SystemExit(4)", Q.Refused), (said + "raise SystemExit(1)", Q.Fault), ("raise SystemExit(4)", Q.Fault), (said.replace("'g:", "'h:") + "raise SystemExit(4)", Q.Fault),
                           ("raise OSError(28, 'No space left on device')", Q.Fault), ("raise MemoryError", Q.Fault), ("import os; os.kill(os.getpid(), 9)", Q.Fault),
                           ("raise SystemExit('V.npz: sha256 differs')", Q.Fault), ("raise ValueError('T_total: 1 of 5 numbers are not finite')", Q.Fault)):
            (self.w.d / "s5p_seqstop.py").write_text(body)
            with self.subTest(body), self.assertRaises(Q.Fault) as e:
                Q.seqstop(self.run_, "g")
            self.assertIs(type(e.exception), kind, body)

    def test_the_steps_run_their_commands_until_one_fails(self):
        f = self.w.d / "f"
        cmd = lambda k, rc: [sys.executable, "-c", f"open({str(f)!r}, 'a').write('{k}'); raise SystemExit({rc})"]  # noqa: E731
        self.assertEqual(Q.main(["step", json.dumps([cmd(1, 0), cmd(2, 3), cmd(3, 0)])]), 3)
        self.assertEqual(f.read_text(), "12")
        self.assertEqual(Q.main(["step", json.dumps([[sys.executable, "-c", "import os; os.kill(os.getpid(), 9)"]])]), 137)

    def test_sacct_is_read(self):
        b = self.w.d / "bin"
        b.mkdir()
        (b / "sacct").write_text("#!/bin/sh\ncase \"$*\" in *' -X '*) printf '10|CANCELLED by 5|60|1|regular\\n11|PENDING|0|1|regular\\n12|FAILED||1|regular\\n';; "
                                 "*) printf '10|RUNNING|0:0\\n10.batch|RUNNING|0:0\\n10.0|OUT_OF_MEMORY|0:125\\n';; esac\n")
        (b / "sacct").chmod(0o755)
        with mock.patch.dict(os.environ, {"PATH": f"{b}:{os.environ['PATH']}"}):
            s = Q.Slurm()
            self.assertEqual(s.jobs(["10", "11"])["10"], {"state": "CANCELLED by 5", "elapsed": 60, "nodes": 1, "qos": "regular"})
            self.assertEqual({j: r["elapsed"] for j, r in s.jobs(["10", "11", "12"]).items()}, {"10": 60, "11": 0, "12": None})
            self.assertEqual(s.steps("10"), {"batch": {"state": "RUNNING", "exit": "0:0"}, "0": {"state": "OUT_OF_MEMORY", "exit": "0:125"}})

    def test_a_command_typed_in_another_folder_works_in_the_checkout(self):
        """The design names its files relative to the checkout, and --run and --script are found from where the command was typed."""
        self.addCleanup(os.chdir, os.getcwd())
        for cmd, more in (("submit", ["--script", "job.sh"]), ("end", [])):
            os.chdir(self.w.d)
            with mock.patch.object(Q, cmd, side_effect=lambda run, *a: (Path.cwd(), run.path, *a)):
                self.assertEqual(Q.main([cmd, "--run", "run.json", *more]), (Q.REPO, (self.w.d / "run.json").resolve(), *([(self.w.d / "job.sh").resolve()] if more else [])))

    names = {**{f"h-{g}": "J-mnvtune_v1" if g == "mnvtune_v1" else f"F-{g}" for g in G5}, **{p: p for p in ("P1", "P2", "P3")}}

    def submit(self, fail_at=None, change="", again=0, names=None):
        b = self.w.d / "bin"
        b.mkdir(exist_ok=True)
        log = self.w.d / "log"
        (b / "sbatch").write_text(f"#!/bin/sh\necho \"sbatch $*\" >> {log}\nn=$(wc -l < {log})\n[ \"$n\" = \"{fail_at}\" ] && {{ echo no >&2; exit 1; }}\n[ $n = {again} ] && n=$((n - 1))\necho $((500 + n))\n")
        (b / "scontrol").write_text(f"#!/bin/sh\necho \"scontrol $*\" >> {log}\n")
        (b / "squeue").write_text(FAKE_SQUEUE.format(python=sys.executable, log=str(log), first=501, change=change))
        for f in ("sbatch", "scontrol", "squeue"):
            (b / f).chmod(0o755)
        (self.w.d / "r/jobs.tsv").unlink(missing_ok=True)
        with mock.patch.dict(os.environ, {"PATH": f"{b}:{os.environ['PATH']}"}), contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.object(Q.design139, "check") as self.design, mock.patch.object(Q.ratios139, "read_ratio", lambda p: {"name": (names or self.names)[p]}), \
                mock.patch.object(Q.ratios139, "one_list") as self.asked, mock.patch.object(Q, "READ_BACK", (0, 0)):
            rc = Q.submit(self.run_, Path("job.sh"))
        return rc, out.getvalue(), log.read_text().splitlines()

    def test_the_submission(self):
        rc, text, log = self.submit()
        self.assertEqual((rc, len(log), log[-1]), (0, 315, "scontrol release 501"), text)
        self.assertIn("SUBMITTED 314 jobs, 501 to 814", text)
        self.assertIn(" --hold job.sh start ", log[0])
        self.assertFalse([ln for ln in log[1:-1] if "--dependency=afterany:" not in ln or "--hold" in ln or "--no-requeue" not in ln])
        self.assertIn("--dependency=afterany:501 job.sh power-P1-mnvtune_v1-1 ", log[1])
        self.assertTrue(all(" --exclusive -C cpu --licenses=scratch -A " in ln and " --no-requeue " in ln for ln in log[:-1]))
        ids = self.run_.ids()
        self.assertEqual((ids["start"], ids["round10-finish-3"]), ("501", "814"))
        (paths, cells), _ = self.asked.call_args
        self.assertEqual((sorted(paths), cells), (sorted(f"h-{g}" for g in G5), Path("cells.json")))
        self.design.assert_called_once_with(self.run_.design)
        self.assertTrue(all(ln.endswith(f" {self.run_.path.resolve()} {Q.cells139.file_sha(self.run_.path)}") for ln in log[:-1]))
        with mock.patch.object(Q.ratios139, "one_list"), mock.patch.object(Q.design139, "check"), mock.patch.object(Q, "the_ratios"):
            self.assertRaises(FileExistsError, Q.submit, self.run_, Path("job.sh"))  # never twice

    def test_the_jobs_names_pass_cov2ds_guard(self):
        names = [Q.slurm_name("j139", n) for n, _ in Q.slots([])]
        self.assertEqual((len(set(names)), [n for n in names if not re.fullmatch("[a-z0-9_]+", n)]), (len(names), []))
        self.assertGreater(len(names), 200)
        self.assertEqual(Q.slurm_name("j139", "round3-gibuu_cv-2"), "j139_round3_gibuu_cv_2")
        self.assertEqual(Q.slurm_name("j139", "power-P1-mnvtune_v1-1"), "j139_power_p1_mnvtune_v1_1")
        for bad in ("a/b", "a b", "a.b", "a:b"):
            self.assertRaises(SystemExit, Q.slurm_name, "j139", bad)

    def test_another_design_or_ratio_submits_nothing(self):
        with mock.patch.object(Q.subprocess, "run") as called:
            self.assertRaisesRegex(SystemExit, "differs from the declaration", Q.submit, self.run_, Path("job.sh"))
            self.assertFalse(called.called)
        for a, b in (("h-genie_cv", "h-genie_mec"), ("P1", "P2"), ("h-mnvtune_v1", "P3")):
            swapped = self.names | {a: self.names[b], b: self.names[a]}
            with self.assertRaisesRegex(Q.ratios139.Stop, "is not"):
                self.submit(names=swapped)
        for mine, design in (([], "genie_cv"), (["genie_mec"], None), (["genie_mec"], "genie_cv")):
            self.run_.c["no_claim"] = mine
            with mock.patch.dict(self.run_.design["nulls"], {design: {"no_claim": "17 of 81"}} if design else {}), self.assertRaisesRegex(SystemExit, "without a claim"):
                self.submit()
        self.assertFalse((self.w.d / "log").exists())

    def test_one_number_for_two_jobs_starts_nothing(self):
        rc, text, log = self.submit(again=40)
        self.assertEqual((rc, text[:4], len(log)), (6, "STOP", 40))

    def test_a_job_that_slurm_lists_otherwise_starts_nothing(self):
        for old, new in (("|a|", "|other|"), ("PENDING", "RUNNING"), ("Dependency", "Priority"), ("JobHeldUser", "None"), ("|1|", "|2|"), ("j139_round3_gibuu_cv_2|", "j139_x|"),
                         ("501|j", "9501|j"), ("regular_1", "debug"), ("1-00:00:00", "1-00:00:01"), ("|8:00:00", "|UNLIMITED"), ("afterany:501", "afterany:502"), ("afterany", "afterok"),
                         (",afterany:530(unfulfilled)", "")):
            rc, text, log = self.submit(change=f".replace({old!r}, {new!r})")
            self.assertEqual((rc, len(log)), (6, 314), text)
            self.assertIn("all of them wait for a job on hold", text)
            (self.w.d / "log").unlink()

    def test_another_cell_list_submits_nothing(self):
        (self.w.d / "r/jobs.tsv").unlink()
        with mock.patch.object(Q.design139, "check"), mock.patch.object(Q.ratios139, "read_ratio", lambda p: {"name": self.names[p]}), \
                mock.patch.object(Q.ratios139, "one_list", side_effect=Q.ratios139.Stop("x")), mock.patch.object(Q.subprocess, "run") as called:
            self.assertRaises(Q.ratios139.Stop, Q.submit, self.run_, Path("job.sh"))
        self.assertEqual((called.called, (self.w.d / "r/jobs.tsv").exists()), (False, False))

    def test_a_broken_submission_starts_nothing(self):
        rc, text, log = self.submit(fail_at=40)
        self.assertEqual((rc, text[:4], len(log)), (6, "STOP", 40))
        self.assertFalse([ln for ln in log if ln.startswith("scontrol")])


if __name__ == "__main__":
    unittest.main()
