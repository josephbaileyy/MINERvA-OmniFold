#!/usr/bin/env python3
"""Tests of setupjobs139.py: the list, a job's steps and the submission, with made-up Slurm commands.

    python3 -B nd-unfolding/joint139/test_setupjobs139.py [-v]
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import setupjobs139 as P  # noqa: E402
from test_rounds139 import FAKE_SQUEUE  # noqa: E402


class Jobs(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = self.d = Path(td.name)
        (d / "s.json").write_text(json.dumps({"schema": P.SCHEMA, "second_lists": "second.json", "pinned": {}, "root": str(d / "r"), "ratios": str(d / "ratios"), "cells": "cells.json", "for_r": ["genie_mec", "gibuu_cv"], "ratios_for_r": str(d / "rr"), "grids": "grids", "step_memory_gb": 56, "queue_factor": {"regular": 1.0},
                                              "queue": {"account": "a", "qos": "regular", "limit": "2:00:00"}, "inputs": {k: k for k in ("npz", "bkg", "bkg_sha256", "bank", "detector_dir", "flux_weights")}}))
        self.s = P.Setup(d / "s.json")
        self.b = d / "bin"
        self.b.mkdir()
        self.log = d / "log"
        m = mock.patch.dict(os.environ, {"PATH": f"{self.b}:{os.environ['PATH']}"})
        m.start()
        self.addCleanup(m.stop)
        m = mock.patch.object(P.rounds, "ASK", (0, 0))
        m.start()
        self.addCleanup(m.stop)

    def tool(self, name, body):
        (self.b / name).write_text("#!/bin/sh\n" + body)
        (self.b / name).chmod(0o755)

    def say(self, f, *a):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = f(*a)
        return rc, out.getvalue()

    def test_the_list_is_the_declaration(self):
        slots = self.s.slots()
        self.assertEqual(list(slots), ["start", "flux", "pilot-1"] + [f"pairs-{k}" for k in range(1, 6)] + ["fits-1", "fits-2", "rfits-1"] + [f"pilot-{k}" for k in range(2, 6)])
        steps = [s for _, nodes in slots.values() for n in nodes for s in n]
        files = Counter(f for s in steps for f in s["products"])
        self.assertEqual(max(files.values()), 1)
        want = {f"pilot/pilot_s{s}.npz" for s in range(2150000, 2150200)} | {f"pilot-copy/pilot_s{s}.npz" for s in range(2150000, 2150040)} | {"start.json", "flux.json"}
        want |= {f"pairs/{g}-{z}/pair_{g}_{z}_s{2170000 + 100 * i + j}.npz" for i, g in enumerate(P.G5) for z in ("half", "quarter") for j in range(16)}
        want |= {f"fits/{k}-{g}.npz" for g in P.G5[1:] for k in ("F", "M2", "M4")} | {f"fits-for-r/{k}-{g}-for-r.npz" for g in ("genie_mec", "gibuu_cv") for k in ("F", "M2", "M4")}
        self.assertEqual(set(files), want)
        self.assertLessEqual(max(len(n) for _, nodes in slots.values() for n in nodes), 8)
        self.assertEqual({k: v[0] for k, v in slots.items()}, {k: {} if k == "start" else {"flux": "afterok"} if k == "pilot-1" else {"start": "afterok"} if "pilot" not in k else
                                                              {"pilot-1": "afterok"} | {n: "afterany" for n in ["pairs-1", "pairs-2", "pairs-3", "pairs-4", "pairs-5", "fits-1", "fits-2", "rfits-1"]} for k in slots})
        a, b = slots["pilot-1"][1]                                               # the copy has the same commands but for its folder
        self.assertEqual([[x.replace("pilot-copy", "pilot") for x in s["command"]] for s in b], [s["command"] for s in a])

    def test_the_options(self):
        for name, (_, nodes) in self.s.slots().items():
            for s in [s for n in nodes for s in n]:
                c = s["command"]
                if name.startswith("pilot"):
                    self.assertNotIn("--development", c)
                    self.assertTrue(c[c.index("--hypothesis") + 1].endswith("/J-mnvtune_v1-139.json"))
                if name.startswith("pairs"):
                    g, size = re.match(r"pairs/(\w+)-(half|quarter)/", s["products"][0]).groups()
                    self.assertEqual(c[c.index("--development") + 1], size)
                    self.assertTrue(c[c.index("--hypothesis") + 1].endswith(f"/{'J' if g == 'mnvtune_v1' else 'F'}-{g}-139.json"))
                self.assertEqual("--for-r" in c, name.startswith("rfits"))
                if "fits" in name:
                    self.assertEqual(Path(c[c.index("--ratio") + 1]).name, Path(s["products"][0]).stem + "-139.json")
                if "--pseudo-seeds" in c:
                    first, last = map(int, c[c.index("--pseudo-seeds") + 1].split(":"))
                    self.assertEqual([int(re.search(r"_s(\d+)\.npz", f)[1]) for f in s["products"]], list(range(first, last + 1)))

    def listed(self, hours=0.1, state="COMPLETED", jobs=None):
        """jobs.tsv, what the first job left, and Slurm's records for this list."""
        ids = {n: str(701 + i) for i, n in enumerate(self.s.slots())} if jobs is None else jobs
        self.s.root.mkdir(exist_ok=True)
        (self.s.root / "jobs.tsv").write_text("".join(f"{n}\t{j}\n" for n, j in ids.items()))
        (self.s.root / "start.json").write_text(json.dumps({p: {"sha256": h, "bytes": 0, "seen": P.rounds.stat_of(p)} for p, h in self.s.c["pinned"].items()}))
        self.tool("sacct", f"for i in $(seq 701 715); do echo \"$i|{state}|{round(hours * 3600)}|1|regular\"; done\n")
        return ids

    def test_the_gate(self):
        """What a job asks before its first step."""
        one, two = self.d / "one.npy", self.d / "two.json"
        one.write_bytes(b"abc"), two.write_text("{}")
        self.s.c["pinned"] = {str(p): P.cells139.file_sha(p) for p in (one, two)}
        ids = self.listed()
        env = lambda n: mock.patch.dict(os.environ, {"SLURM_JOB_ID": n})  # noqa: E731
        with env(ids["pilot-2"]), mock.patch.object(P, "estimate", lambda *a: ""):
            self.assertEqual(P.gate(self.s, "pilot-2"), "")
            self.assertIn("pilot-3 is job 713 in the list, not this one", P.gate(self.s, "pilot-3"))
            for hours, over in ((2879 / 3600, False), (0.8, True)):                   # 15 jobs: just below 12 node-hours, and 12
                self.listed(hours)
                self.assertEqual("the limit is 12.0" in P.gate(self.s, "pilot-2"), over)
            self.listed()
            there = self.s.root / "pilot/pilot_s2150040.npz"
            there.parent.mkdir(), there.touch()
            self.assertIn("1 products are there already: pilot/pilot_s2150040.npz", P.gate(self.s, "pilot-2"))
            there.unlink()
            with mock.patch.object(P.rounds.cells139, "file_sha", wraps=P.cells139.file_sha) as read:
                self.assertEqual(P.gate(self.s, "pilot-2"), "")
            self.assertEqual([Path(c.args[0]).name for c in read.call_args_list], ["two.json"])          # an array that nobody touched is not read again
            keep = os.stat(one)
            one.write_bytes(b"abd")                                              # same size, and the time put back
            os.utime(one, ns=(keep.st_atime_ns, keep.st_mtime_ns))
            self.assertIn("1 inputs are not the frozen ones", P.gate(self.s, "pilot-2"))
            one.write_bytes(b"abc")
            self.assertEqual(P.gate(self.s, "pilot-2"), "")
            self.tool("sacct", "for i in $(seq 701 714); do echo \"$i|RUNNING|360|1|regular\"; done\n")      # one job's charge is missing
            self.assertIn("Slurm's records don't have every job", P.gate(self.s, "pilot-2"))
            for jobs in ({k: v for k, v in ids.items() if k != "pilot-5"}, ids | {"fits-2": ids["fits-1"]}):
                self.listed(jobs=jobs)
                self.assertRaisesRegex(SystemExit, "not the declared list", P.gate, self.s, "pilot-2")
                self.assertRaisesRegex(SystemExit, "not the declared list", P.report, self.s)

    def test_a_last_pilot_job_asks_whether_it_fits(self):
        """Clarification 1, section 3, worked out by hand: pilot-1 took 1 hour on two nodes, so each pilot job still to do counts 1.15, or its own charge if higher."""
        ids = self.listed()

        def ask(others, *pilots, first=("COMPLETED", 1.0), late=None, name="pilot-3"):
            """``others``: the node-hours of the ten jobs that are no pilot job, all in the first of them. ``pilots``: (state, hours) of pilot-2 to 5."""
            rows = {n: ("COMPLETED", 0.0) for n in ids} | {"start": ("COMPLETED", others), "pilot-1": first} | dict(zip(P.LAST, pilots)) | ({late: ("RUNNING", 0.0)} if late else {})
            self.tool("sacct", "".join(f"echo '{ids[n]}|{s}|{round(h * 3600)}|{2 if n == 'pilot-1' else 1}|regular'\n" for n, (s, h) in rows.items()))
            with mock.patch.dict(os.environ, {"SLURM_JOB_ID": ids[name]}):
                return P.gate(self.s, name)
        wait = ("PENDING", 0.0)
        run = lambda h: ("RUNNING", h)  # noqa: E731
        self.assertEqual(ask(5.4, wait, run(0), wait, wait), "")                  # 5.4 + 2 + 4 x 1.15 = 12
        self.assertIn("12.010 node-hours with the 4 pilot jobs still to do", ask(5.41, wait, run(0), wait, wait))
        self.assertEqual(ask(5.4, run(1.1), run(0), wait, wait), "")              # a running one counts with the estimate
        self.assertIn("12.050 node-hours", ask(5.4, run(1.2), run(0), wait, wait))              # or with its own charge, which is higher here
        self.assertEqual(ask(5.4, ("COMPLETED", 1.15), run(0), wait, wait), "")
        self.assertEqual(ask(5.7, ("FAILED", 0.8), run(0), wait, wait), "")       # one that has ended counts with its charge only
        self.assertIn("with the 3 pilot jobs", ask(5.7, ("COMPLETED", 0.9), run(0), wait, wait))
        self.assertIn("4 pilot jobs", ask(4.0, wait, run(0), wait, wait, first=("COMPLETED", 1.4)))         # 4 + 2.8 + 6.44
        self.assertEqual(ask(4.0, wait, run(0), wait, wait, first=("COMPLETED", 1.2)), "")
        for first in (("FAILED", 0.5), ("COMPLETED", 0.0)):
            self.assertEqual(ask(1, wait, run(0), wait, wait, first=first), "pilot-1 has not passed")
        self.assertEqual(ask(1, wait, run(0), wait, wait, first=("RUNNING", 0.5)), "pilot-1 has not ended, after 0 seconds")
        for late in ("flux", "pairs-3", "rfits-1"):
            self.assertEqual(ask(1, wait, run(0), wait, wait, late=late), f"{late} has not ended, after 0 seconds")
        self.assertIn("are charged, the limit", ask(10, wait, run(0), wait, wait))
        self.assertEqual(ask(9.9, wait, wait, wait, wait, name="pairs-3"), "")    # only the last four ask this

    def test_a_last_pilot_job_needs_every_charge(self):
        ids = self.listed()

        def ask(**other):
            """The ten other jobs in seconds, so that with 4 x 1.15 x 1,300 s the sum is exactly 12 hours."""
            rows = {n: "COMPLETED|3945|1" for n in ids} | {"start": "COMPLETED|240|1", "flux": "COMPLETED|60|1", "pilot-1": "COMPLETED|1300|2", list(ids)[10]: "COMPLETED|6705|1"} \
                | {n: "PENDING|0|1" for n in P.LAST} | {k.replace("_", "-"): v for k, v in other.items()}
            self.tool("sacct", "".join(f"echo '{ids[n]}|{r}|regular'\n" for n, r in rows.items()))
            with mock.patch.dict(os.environ, {"SLURM_JOB_ID": ids["pilot-3"]}):
                return P.gate(self.s, "pilot-3")
        self.assertNotIn(list(ids)[10], P.LAST)
        self.assertEqual(ask(), "")                                               # the computed sum is 12.000000000000002, also if Python (from 3.12 on) adds more exactly
        self.assertIn("the limit is 12", ask(flux="COMPLETED|61|1"))
        for name, row in (("fits_1", "FAILED||1"), ("fits_1", "FAILED|3945|"), ("pilot_2", "COMPLETED||1")):
            self.assertEqual(ask(**{name: row}), f"the charge of {name.replace('_', '-')}, which has ended, is not known yet, after 0 seconds")
        self.assertEqual(ask(pilot_2="RUNNING||1"), "")                           # it has not ended, and counts with the estimate

    def test_the_gate_asks_again_while_slurms_records_are_late(self):
        """No row, a job that still shows as running, and an empty charge: each is there at the third question. A plain refusal isn't asked again."""
        ids, times = self.listed(), self.d / "times"
        good = {n: "COMPLETED|360|1" for n in ids} | {"pilot-1": "COMPLETED|360|2"} | {n: "PENDING|0|1" for n in P.LAST}
        rows = lambda r: "".join(f"echo '{ids[n]}|{x}|regular'\n" for n, x in r.items())  # noqa: E731
        for name, early in (("pairs-2", {n: r for n, r in good.items() if n != "pilot-5"}), ("pilot-3", good | {"fits-2": "RUNNING|300|1"}), ("pilot-3", good | {"fits-2": "FAILED||1"})):
            times.write_text("")
            self.tool("sacct", f"echo x >> {times}\nif [ $(wc -l < {times}) -lt 3 ]; then\n{rows(early)}else\n{rows(good)}fi\n")
            with self.subTest(name), mock.patch.dict(os.environ, {"SLURM_JOB_ID": ids[name]}), mock.patch.object(P.time, "sleep") as sleep:
                with mock.patch.object(P.rounds, "ASK", (0, 30, 60, 120)):
                    self.assertEqual(P.gate(self.s, name), "")
                self.assertEqual([c.args[0] for c in sleep.call_args_list if c.args[0]], [30, 60])
        times.write_text("")
        self.tool("sacct", f"echo x >> {times}\n{rows(good | {'pilot-1': 'FAILED|360|2'})}")
        with mock.patch.dict(os.environ, {"SLURM_JOB_ID": ids["pilot-3"]}):
            self.assertEqual((P.gate(self.s, "pilot-3"), times.read_text()), ("pilot-1 has not passed", "x\n"))

    def test_a_job_that_its_gate_stops_runs_no_step(self):
        self.tool("scontrol", "echo n1\n")
        self.listed()
        with mock.patch.object(P, "gate", lambda *a: "a reason"), mock.patch.object(P, "subprocess", types.SimpleNamespace(run=subprocess.run, Popen=mock.Mock(side_effect=AssertionError))), \
                mock.patch.dict(os.environ, {"SLURM_JOB_NODELIST": "n1"}):
            self.assertEqual(self.say(P.slot, self.s, "pilot-2"), (5, "STOP pilot-2 starts nothing: a reason\n"))

    def test_a_job(self):
        self.tool("scontrol", "echo n1; echo n2\n")
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(P, "gate", lambda *a: "").start()
        made = []

        class Step:
            def __init__(self, cmd):
                made.append(cmd)
                out = Path(cmd[cmd.index("--out") + 1])
                if bad != len(made):
                    first, last = map(int, cmd[cmd.index("--pseudo-seeds") + 1].split(":"))
                    for s in range(first, last + 1):
                        (out / f"pilot_s{s}.npz").touch()

            def wait(self):
                return 0
        with mock.patch.object(P, "subprocess", types.SimpleNamespace(run=subprocess.run, Popen=Step)), mock.patch.dict(os.environ, {"SLURM_JOB_NODELIST": "n[1-2]"}):
            bad = 3
            self.assertEqual(self.say(P.slot, self.s, "pilot-1"), (1, "pilot-1: 16 steps, 0 failed; 5 products missing\n"))
            bad = None
            self.assertEqual(self.say(P.slot, self.s, "pilot-1")[0], 0)
            where = [(c[c.index("-w") + 1], Path(c[c.index("--out") + 1]).name) for c in made[:16]]
            self.assertEqual(where, [("n1", "pilot")] * 8 + [("n2", "pilot-copy")] * 8)
            self.assertRaises(SystemExit, P.slot, self.s, "pilot-2")               # one node wanted, two given

    def test_the_first_job_checks_every_input(self):
        bank, one = self.d / "bank", self.d / "one"
        bank.mkdir()
        unread = bank / "Rvp1pi_0_wt.npy"
        unread.write_bytes(b"nobody reads this")
        files = {bank / "cv.npz": b"a", bank / "Flux_0_wt.npy": b"bc", one: b"def"}
        for p, b in files.items():
            p.write_bytes(b)
        (bank / "log.txt").write_text("not an array")
        self.s.root.mkdir()
        self.s.c |= {"folders": [str(bank)], "unread": [{"why": "x", "files": [str(unread)]}], "pinned": {str(p): P.cells139.file_sha(p) for p in files}}
        out = self.s.root / "start.json"

        def stops(text):
            rc, said = self.say(P.start, self.s)
            self.assertEqual((rc, out.exists()), (5, False))
            self.assertIn(text, said)
        (bank / "Flux_100_wt.npy").write_bytes(b"x")
        stops("1 arrays that are not in the list, 0 missing: Flux_100_wt.npy\n")
        (bank / "Flux_100_wt.npy").unlink()
        unread.rename(self.d / "away")
        stops("0 arrays that are not in the list, 1 missing: Rvp1pi_0_wt.npy\n")
        (self.d / "away").rename(unread)
        one.write_bytes(b"deg")
        stops(f"1 of 3 inputs have another sha256: {one}")
        one.write_bytes(b"def")
        (bank / "cv.npz").unlink()
        stops("0 arrays that are not in the list, 1 missing: cv.npz\n")
        (bank / "cv.npz").write_bytes(b"a")
        self.assertEqual(self.say(P.start, self.s), (0, "OK 3 inputs\n"))
        self.assertEqual(json.loads(out.read_text()), {str(p): {"sha256": P.cells139.file_sha(p), "bytes": len(b), "seen": P.rounds.stat_of(p)} for p, b in files.items()})

    def counts(self, **other):
        n = {"genie_cv": (0, False), "genie_mec": (3, False), "nuwro_cv": (40, True), "gibuu_cv": (1, False)} | other
        return mock.patch.object(P.rfiles139, "affected", lambda g, ratios, cells: {"affected": list(range(n[g][0])), "no_claim": n[g][1]})

    def test_the_repeated_fits_are_those_the_ratio_files_need(self):
        self.tool("sbatch", f"echo x >> {self.log}; echo 1\n")
        for other in ({"genie_mec": (0, False)}, {"genie_mec": (30, True)}, {"nuwro_cv": (2, False)}):
            with mock.patch.object(P.ratios139, "one_list"), mock.patch.object(P.rfiles139, "check"), self.counts(**other), self.assertRaisesRegex(SystemExit, "but the ratio files need it for"):
                P.submit(self.s, Path("job.sh"))
        for what in ("check", "same_lists"):
            other = {"check": "same_lists", "same_lists": "check"}[what]
            with mock.patch.object(P.ratios139, "one_list"), self.counts(), mock.patch.object(P.rfiles139, other), mock.patch.object(P.rfiles139, what, side_effect=P.ratios139.Stop("x")):
                self.assertRaises(P.ratios139.Stop, P.submit, self.s, Path("job.sh"))
        self.assertEqual((self.log.exists(), (self.d / "r").exists()), (False, False))

    def submit(self, fail_at=0, change="", again=0):
        (self.b / "squeue").write_text(FAKE_SQUEUE.format(python=sys.executable, log=str(self.log), first=701, change=change))
        (self.b / "squeue").chmod(0o755)
        self.tool("sbatch", f"echo \"sbatch $*\" >> {self.log}\nn=$(wc -l < {self.log})\n[ $n = {fail_at} ] && exit 1\n[ $n = {again} ] && n=$((n - 1))\necho $((700 + n))\n")
        self.tool("scontrol", f"echo \"scontrol $*\" >> {self.log}\n")
        with mock.patch.object(P.ratios139, "one_list") as self.asked, self.counts() as _, mock.patch.object(P.rfiles139, "check") as self.checked, mock.patch.object(P.rfiles139, "same_lists") as self.second, mock.patch.object(P.rounds, "READ_BACK", (0,)):
            return *self.say(P.submit, self.s, Path("job.sh")), self.log.read_text().splitlines()

    def test_the_submission(self):
        rc, text, log = self.submit()
        self.assertEqual((rc, text, log[-1]), (0, "all 15 jobs are listed as they were meant\nSUBMITTED 15 jobs, 701 to 715\n", "scontrol release 701"))
        self.assertIn(" --hold ", log[0])
        for ln in log[1:-1]:
            what = "afterok:703,afterany:704:705:706:707:708:709:710:711" if re.search("j139s_pilot_[2-5]", ln) else "afterok:702" if "j139s_pilot" in ln else "afterok:701"
            self.assertIn(f"--dependency={what} --kill-on-invalid-dep=yes", ln)
            self.assertNotIn("--hold", ln)
        self.assertTrue(all(" --exclusive -C cpu --licenses=scratch -A " in ln and " --no-requeue " in ln for ln in log[:-1]))
        self.assertTrue(all(" -t 2:00:00 " in ln for ln in log[:-1]))
        self.assertEqual([ln for ln in log if " -N2 " in ln], [ln for ln in log if "j139s_pilot_1 " in ln])
        (paths, cells), _ = self.asked.call_args
        used = {c[c.index(o) + 1] for _, nodes in self.s.slots().values() for n in nodes for s in n for c in [s["command"]] for o in ("--hypothesis", "--ratio") if o in c and "--for-r" not in c}
        rr = [(c.args[0], c.args[1].name, c.args[3]) for c in self.checked.call_args_list]
        self.assertEqual(rr, [(self.d / "rr" / f"{k}-{g}-for-r-139.json", f"{k}-{g}-139.json", list(range(n))) for g, n in (("genie_mec", 3), ("gibuu_cv", 1)) for k in ("F", "M2", "M4")])
        self.assertEqual((sorted(paths), len(used), cells), (sorted(used), 13, Path("cells.json")))
        self.second.assert_called_once_with(Path("second.json"), self.d / "ratios", Path("cells.json"))
        self.assertTrue(all(ln.endswith(f" {self.s.path.resolve()} {P.cells139.file_sha(self.s.path)}") for ln in log[:-1]))
        quiet = lambda: (mock.patch.object(P.ratios139, "one_list"), self.counts(), mock.patch.object(P.rfiles139, "check"), mock.patch.object(P.rfiles139, "same_lists"))  # noqa: E731
        a, b, c, d = quiet()
        with a, b, c, d:
            self.assertRaises(FileExistsError, P.submit, self.s, Path("job.sh"))
        (self.s.root / "jobs.tsv").unlink(), (self.s.root / "fits").mkdir(), (self.s.root / "fits/F-gibuu_cv.npz").touch()
        a, b, c, d = quiet()
        with a, b, c, d:
            self.assertRaisesRegex(SystemExit, "1 products are there already: fits/F-gibuu_cv.npz", P.submit, self.s, Path("job.sh"))
        self.assertFalse((self.s.root / "jobs.tsv").exists())

    def test_a_job_that_slurm_lists_otherwise_starts_nothing(self):
        rc, text, log = self.submit(change=".replace('|2|', '|1|')")                 # the pilot's first job has two nodes
        self.assertEqual((rc, len(log)), (6, 15))
        self.assertIn("j139s_pilot_1 (703) is listed as", text)
        for change, job in ((".replace('afterok:702', 'afterok:701')", "j139s_pilot_1 (703)"), (".replace('afterok', 'afterany')", "j139s_flux (702)"), (".replace('afterany:706', 'afterok:706')", "j139s_pilot_2 (712)")):
            self.log.unlink(), (self.s.root / "jobs.tsv").unlink()
            rc, text, log = self.submit(change=change)                         # a pilot job behind the wrong job; the wrong kind of wait
            self.assertEqual((rc, len(log)), (6, 15))
            self.assertIn(f"{job} is listed as", text)

    def test_one_number_for_two_jobs_starts_nothing(self):
        rc, text, log = self.submit(again=5)
        self.assertEqual((rc, text[:15], len(log)), (6, "STOP at pairs-2", 5))

    def test_another_cell_list_submits_nothing(self):
        with mock.patch.object(P.ratios139, "one_list", side_effect=P.ratios139.Stop("x")), mock.patch.object(P.subprocess, "run") as called:
            self.assertRaises(P.ratios139.Stop, P.submit, self.s, Path("job.sh"))
        self.assertEqual((called.called, (self.d / "r").exists()), (False, False))

    def test_a_broken_submission_starts_nothing(self):
        rc, text, log = self.submit(fail_at=4)
        self.assertEqual((rc, text[:15], len(log)), (6, "STOP at pairs-1", 4))

    def test_the_largest_charge(self):
        """Two hours each: start, flux, two pilot nodes, five of pairs, two of fits and one of repeated fits. The last four pilot jobs then don't start."""
        self.assertEqual(len(self.say(P.main, ["plan", "--run", str(self.d / "s.json")])[1].splitlines()), 15)     # the list and nothing else
        rc, text = self.say(P.main, ["largest", "--run", str(self.d / "s.json")])
        self.assertEqual((rc, text), (0, "largest possible charge: 24.0 node-hours, 12.0 above the limit of 12 (every job before the last 4 pilot jobs runs up to its time limit)\n"))
        self.s.c["for_r"] = ["genie_cv", "genie_mec", "gibuu_cv"]                  # as the committed ratio files need it
        self.assertEqual(P.largest(self.s), 26.0)
        self.s.c["queue"]["limit"] = "0:30:00"
        self.assertEqual(P.largest(self.s), 14.0)                                  # then it is the case in which the four start: under 12, and half an hour each

    def test_the_report(self):
        self.submit()
        self.tool("sacct", "case \"$*\" in *' -X '*) for i in $(seq 701 715); do echo \"$i|COMPLETED|3600|1|regular\"; done;; *) echo '703|'; echo '703.batch|999999999K'; echo '703.0|40000000K'; echo '703.1|30000M';; esac\n")
        rc, text = self.say(P.report, self.s)
        self.assertIn("charged 15.000 of 12.0 node-hours; 3.000 above the limit; no charge is missing\n", text)
        self.assertIn("pilot 41.0", text)
        self.assertIn("eight steps with a 25% margin need 410 of 512 GB", text)
        self.assertIn("pilot-1\t703\tCOMPLETED\t1.000 node-hours\t80 products missing", text)
        self.tool("sacct", "case \"$*\" in *' -X '*) for i in $(seq 703 713); do echo \"$i|COMPLETED|3600|1|regular\"; done; echo '702|FAILED||1|regular'; echo '714|RUNNING||1|regular'; echo '715|PENDING||1|regular';; *) echo '703.0|1M';; esac\n")
        rc, text = self.say(P.report, self.s)
        self.assertIn("charged 11.000 of 12.0 node-hours; 0.000 above the limit; NOT IN IT, because Slurm doesn't know them yet: the charges of 3 jobs (start, flux, pilot-4)\n", text)
        self.assertIn("start\t701\tNO RECORD\t0.000 node-hours (not known yet)\t1 products missing", text)

    def test_the_job_script(self):
        """It runs the program that the run file's format names, from the frozen commit and in the declared environment only."""
        env, conda, lib = self.d / "env", self.d / "conda", self.d / "lib"
        (env / "bin").mkdir(parents=True)
        for n in ("numpy", "lightgbm"):
            (lib / n).mkdir(parents=True)
            (lib / n / "__init__.py").write_text(f"__version__ = '{len(n)}'\n")
        python = env / "bin/python3"                                             # its prefix and packages are made up, its version is this Python's
        python.write_text(f"""#!/bin/sh
[ "$1" = -I ] && {{ shift 2; exec {sys.executable} -S -c "import sys; sys.path.insert(0, '{lib}'); sys.prefix = '{env}'; $1"; }}
exec {sys.executable} "$@"
""")
        conda.write_text(f"#!/bin/sh\necho 'conda() {{ [ \"$1 $2\" = \"activate {env}\" ] && PATH={env}/bin:$PATH; }}'\n")
        python.chmod(0o755), conda.chmod(0o755)
        text = (HERE / "job139.sh").read_text()
        for name, new in (("ENVP", env), ("CONDA", conda)):
            text, n = re.subn(rf"(?m)^{name}=/.*$", f"{name}={new}", text)
            self.assertEqual(n, 1)
        script = self.d / "job.sh"
        script.write_text(text.replace("export HOME=/global/homes/j/josephrb\n", ""))
        want = f"python {sys.version.split()[0]} numpy 5 lightgbm 8"
        r = self.d / "repo"
        (r / "nd-unfolding/joint139").mkdir(parents=True)
        for n in ("rounds139.py", "setupjobs139.py"):
            (r / "nd-unfolding/joint139" / n).write_text(f"import sys\nprint('{n}', *sys.argv[1:])\n")
        (r / "x.txt").write_text("1")
        git = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
        git("init", "-q"), git("add", "."), git("commit", "-q", "-m", "x")
        run, sum_of = self.d / "x.json", None

        def go(**change):
            run.write_text(json.dumps({"schema": P.SCHEMA, "repo": str(r), "commit": git("rev-parse", "HEAD"), "root": str(self.d / "r"), "environment": want} | change))
            p = subprocess.run(["bash", str(script), "flux", str(run), sum_of or P.cells139.file_sha(run)], capture_output=True, text=True)
            return p.returncode, p.stdout.strip()
        self.assertEqual(go(), (0, f"setupjobs139.py slot flux --run {run}"))
        self.assertEqual(go(schema="joint139-run/1"), (0, f"rounds139.py slot flux --run {run}"))
        self.assertEqual(go(schema="other")[0], 2)
        sum_of = P.cells139.file_sha(run)                                        # of the run file as it was; the job finds another one
        self.assertEqual(go(note="changed"), (2, "refusing: not the run file that was submitted"))
        sum_of = None
        self.assertEqual(go(commit="0" * 40)[0], 2)
        rc, said = go(environment=want.replace("8", "9"))
        self.assertEqual(rc, 2)
        self.assertIn("refusing: the environment is", said)
        (r / "x.txt").write_text("2")
        self.assertEqual(go()[0], 2)


if __name__ == "__main__":
    unittest.main()
