"""Tests of IBUCOV-F's bulk package (BINDING-3 amendment 5): the plan, the smoke job, the step-overlap rule, the staged
check, the merge, and the bulk driver under /bin/bash against a fake NERSC (it reuses test_ibucovf_gpu's fakes).
usage: OMP_NUM_THREADS=1 python3 -I -B test_ibucovf_bulk.py Bulk BulkDriver
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
sys.path.insert(0, str(HERE))
import ibucovf_bulk as bulk  # noqa: E402
import test_ibucovf_gpu as tg  # noqa: E402

RUN_D_WALL = 900   # s, per driver call (rev 4.2); far above any call in this suite (FAKE_SLEEP=0)
gpu = bulk.gpu

STAGE_REL = "receipts/connects-20261202/stage-20261202T130521Z"
VERDICT = PKG / "receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot-verdict.txt"
M40 = "199c524a8930237d6c0e1b49460f779a35e9fb2c"
# Scheduler rows are RECORDED rows (the director's rule). GPU_ROW is verbatim the GPU reproduction's sacct row
# (receipts/connects-20261204/fetch-repro-20261204T002721Z/, job 62555107); a test that needs another job substitutes
# ONLY the JobID and JobName fields (gpu_row_for), and a negative changes one more field, as named in the test.
GPU_ROW = ("62555107|ibucovf_gpurepro|COMPLETED|0:0|225|gpu_regular|m3246_g|billing=128,cpu=128,energy=71195,"
           "gres/gpu:a100=4,gres/gpu=4,mem=229802M,node=1")
# CPU_ROW is verbatim the CPU pilot's row (receipts/connects-20261203/gpurepro-20261203T185541Z/sacct-pilot.txt).
CPU_ROW = tg.PILOT_ROW.rstrip("\n")
# DERIVED from the recorded row 62487548 (docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/
# fetch-run2-20261203/fetch-run2-20261203.pre/sacct-pre.txt, from `sacct -X -n -P -j 62487548 -o
# JobID,JobName,State,ExitCode,Start,End,Elapsed`):
#   62487548|eav139_b1|COMPLETED|0:0|2026-12-03T09:57:42|2026-12-03T10:53:16|00:55:34
# The same field order, `|` separator and timestamp form; only the ids, the names and the times change. The step names
# batch, extern and python3 are those of the recorded step rows of 62426583 (receipts/connects-20261202/
# diag-pilot-20261202T181853Z/sacct-steps.txt), whose lanes ran "$IBUCOVF_PYTHON" too.
STEPS_OVERLAP = ("{j}.batch|batch|COMPLETED|0:0|2026-12-04T06:00:05|2026-12-04T06:03:30|00:03:25\n"
                 "{j}.extern|extern|COMPLETED|0:0|2026-12-04T06:00:05|2026-12-04T06:03:31|00:03:26\n"
                 "{j}.0|python3|COMPLETED|0:0|2026-12-04T06:00:10|2026-12-04T06:03:20|00:03:10\n"
                 "{j}.1|python3|COMPLETED|0:0|2026-12-04T06:00:11|2026-12-04T06:03:25|00:03:14\n")
PROBE_RC, PROBE_OUT = b"0\n", b"sbatch: Job 4999 to start at 2026-12-05T03:00:00 using 128 processors\n"   # INVENTED
STEPS_SERIAL = ("{j}.batch|batch|COMPLETED|0:0|2026-12-04T06:00:05|2026-12-04T06:06:40|00:06:35\n"
                "{j}.0|python3|COMPLETED|0:0|2026-12-04T06:00:10|2026-12-04T06:03:20|00:03:10\n"
                "{j}.1|python3|COMPLETED|0:0|2026-12-04T06:03:21|2026-12-04T06:06:35|00:03:14\n")


def row_for(row, jid, name, **f):
    x = row.split("|")
    x[0], x[1] = str(jid), name
    for i, k in enumerate(("job", "name", "state", "code", "secs", "qos", "account", "tres")):
        if k in f:
            x[i] = f[k]
    return "|".join(x)


class Bulk(unittest.TestCase):
    def test_rev41_staged_real_rows(self):
        ps = ["/a/x", "/a/y"]
        self.assertEqual(bulk.staged_real_rows(ps, b"/a/x\n/a/y\n"), [])
        self.assertEqual(bulk.staged_real_rows(ps, b"/a/x\n/b/y\n"), ["/a/y resolves to /b/y"])
        self.assertTrue(bulk.staged_real_rows(ps, b"/a/x\n"))

    @classmethod
    def setUpClass(cls):
        cls.plans = {r: bulk.load_plan((HERE / ("bulk-plan-%s.json" % r)).read_bytes()) for r in ("gpu", "cpu")}

    def test_plan_is_deterministic_and_committed(self):
        for r in ("gpu", "cpu"):
            p = bulk.plan(r, VERDICT.read_bytes())
            self.assertEqual(p, bulk.plan(r, VERDICT.read_bytes()))
            self.assertEqual(json.dumps(p, indent=1, sort_keys=True) + "\n",
                             (HERE / ("bulk-plan-%s.json" % r)).read_text())
        g, c = self.plans["gpu"], self.plans["cpu"]
        self.assertEqual((len(g["jobs"]), g["lanes_per_node"], round(g["held_node_h"], 2)), (4, 2, 43.77))
        self.assertEqual((len(c["jobs"]), c["lanes_per_node"], round(c["held_node_h"], 2)), (2, 4, 21.92))
        self.assertTrue(all(j["limit_s"] <= 11 * 3600 for j in g["jobs"] + c["jobs"]))

    def test_every_unit_once(self):
        want = sorted(bulk.declared_units())
        for p in self.plans.values():
            flat = [u for j in p["jobs"] for ln in j["lanes"] for u in ln]
            self.assertEqual(sorted(flat), want)
            names = [n for j in p["jobs"] for n in bulk.product_names(p, j["name"])]
            self.assertEqual(len(names), 3 * bulk.N_UNITS)
            self.assertEqual(len(set(names)), 3 * bulk.N_UNITS)

    def test_plan_refusals(self):
        with self.assertRaises(ValueError):
            bulk.plan("delta", VERDICT.read_bytes())
        with self.assertRaises(ValueError):
            bulk.plan("gpu", VERDICT.read_bytes() + b"\n")          # not at VERDICT_SHA
        p = json.loads((HERE / "bulk-plan-gpu.json").read_text())
        q = json.loads(json.dumps(p))
        q["jobs"][1]["lanes"][0][0] = q["jobs"][0]["lanes"][0][0]   # a unit twice
        with self.assertRaises(ValueError):
            bulk.load_plan(json.dumps(q).encode())
        q = json.loads(json.dumps(p))
        q["jobs"][0]["name"] = "ibucovf_gpu_bulk_9"
        with self.assertRaises(ValueError):
            bulk.load_plan(json.dumps(q).encode())
        q = json.loads(json.dumps(p))
        q["route"] = "cpu"                                       # gpu names under the cpu route
        with self.assertRaises(ValueError):
            bulk.load_plan(json.dumps(q).encode())
        with self.assertRaises(ValueError):
            bulk.job_of(p, "ibucovf_gpu_bulk_5")

    def test_job_scripts(self):
        g = bulk.job_sbatch(self.plans["gpu"], "ibucovf_gpu_bulk_2", str(PKG / "config.json"), M40)
        self.assertIn("#SBATCH -A m3246_g\n", g)
        self.assertIn("export SLURM_STEP_GRES=none\n", g)
        self.assertIn("--out /pscratch/sd/j/josephrb/ibucov-f-run2/out-bulk ", g)
        self.assertEqual(g.count("srun "), 2)
        c = bulk.job_sbatch(self.plans["cpu"], "ibucovf_bulk_1", str(PKG / "config.json"), M40)
        self.assertIn("#SBATCH -A m3246\n", c)
        self.assertIn("#SBATCH -C cpu\n", c)
        self.assertNotIn("SLURM_STEP_GRES", c)
        self.assertEqual(c.count("srun "), 4)
        self.assertIn("export IBUCOVF_PYTHON=", c)
        with self.assertRaises(ValueError):
            bulk.job_sbatch(self.plans["gpu"], "ibucovf_gpu_bulk_2", str(PKG / "config.json"), "abc")

    def test_premium_scripts_and_charge(self):
        g = self.plans["gpu"]
        held = sum(j["limit_s"] for j in g["jobs"])
        self.assertEqual(bulk.charged_limit_s(g, "regular"), held)
        self.assertEqual(bulk.charged_limit_s(g, "premium"), 2 * held)
        self.assertLessEqual(2 * held / 3600, 100.0)                       # 87.5 fits the GPU cap
        with self.assertRaises(ValueError):
            bulk.charged_limit_s(g, "debug")
        t = bulk.job_sbatch(g, "ibucovf_gpu_bulk_1", str(PKG / "config.json"), M40, "premium")
        self.assertEqual(t.count("#SBATCH -q premium\n"), 1)
        self.assertNotIn("#SBATCH -q regular", t)
        r = bulk.job_sbatch(g, "ibucovf_gpu_bulk_1", str(PKG / "config.json"), M40)
        self.assertEqual(r.replace("#SBATCH -q regular\n", "#SBATCH -q premium\n"), t)   # the one line changes
        for bad in (("cpu", "premium"), ("gpu", "debug"), ("gpu", "")):
            with self.assertRaises(ValueError, msg=bad):
                bulk.job_sbatch(self.plans[bad[0]], self.plans[bad[0]]["jobs"][0]["name"], str(PKG / "config.json"), M40, bad[1])
        self.assertNotIn("premium", bulk.smoke_sbatch(str(PKG / "config.json"), M40))

    def test_cap_boundary_at_both_factors(self):
        g = self.plans["gpu"]
        cap_s = int(100 * 3600)
        for qos in ("regular", "premium"):
            c = bulk.charged_limit_s(g, qos)
            at = {"1": (cap_s - c, "ibucovf_gpu_old")}              # exactly at the cap: passes
            self.assertTrue(gpu.gate_gpu([], at, 128, c)["pass"], qos)
            over = {"1": (cap_s - c + 1, "ibucovf_gpu_old")}        # one second over: refuses
            self.assertFalse(gpu.gate_gpu([], over, 128, c)["pass"], qos)

    def test_read_qos_path(self):
        self.assertEqual(bulk.read_qos_path(b"premium\n"), "premium")
        self.assertEqual(bulk.read_qos_path(b"regular\n"), "regular")
        self.assertEqual(bulk.QOS_PIN, {"premium": "gpu_premium", "regular": "gpu_regular"})
        for bad in (b"premium", b"Premium\n", b"premium\n\n", b" regular\n", b"", b"debug\n"):
            with self.assertRaises(ValueError, msg=bad):
                bulk.read_qos_path(bad)

    def test_smoke_script(self):
        s = bulk.smoke_sbatch(str(PKG / "config.json"), M40)
        self.assertIn("#SBATCH -J ibucovf_gpu_smoke\n", s)
        self.assertIn("#SBATCH -t 01:05:00\n", s)
        self.assertIn("#SBATCH -A m3246_g\n", s)
        self.assertEqual(s.splitlines().count("export SLURM_STEP_GRES=none"), 1)
        self.assertEqual(re.findall(r"--unit (\S+)", s), ["rep_G18_s48_1", "rep_G18_s51_1"])
        self.assertEqual(s.count("srun "), 2)
        self.assertIn("--out /pscratch/sd/j/josephrb/ibucov-f-run2/out-smoke ", s)

    def test_steps_overlap(self):
        j = "777"
        self.assertEqual(bulk.steps_overlap(STEPS_OVERLAP.format(j=j).encode(), j), [])
        self.assertEqual(bulk.steps_overlap(STEPS_SERIAL.format(j=j).encode(), j),
                         ["STOP: the smoke's lanes ran serially; no bulk"])
        touch = STEPS_SERIAL.format(j=j).replace("06:03:21|2026-12-04T06:06:35|", "06:03:20|2026-12-04T06:06:35|")
        self.assertTrue(bulk.steps_overlap(touch.encode(), j))                    # end == start is not an overlap
        for old, new in (("777.1|python3|COMPLETED|0:0", "777.1|python3|FAILED|1:0"),
                         ("777.0|python3|COMPLETED|0:0", "777.0|python3|COMPLETED|0:9"),
                         ("777.1|python3|COMPLETED|0:0|2026-12-04T06:00:11|2026-12-04T06:03:25|",
                          "777.1|python3|COMPLETED|0:0|2026-12-04T06:00:11|Unknown|"),             # End Unknown
                         ("777.1|python3|COMPLETED|0:0|2026-12-04T06:00:11|", "777.1|python3|COMPLETED|0:0|Unknown|"),
                         ("777.0|python3|COMPLETED|0:0|2026-12-04T06:00:10|2026-12-04T06:03:20|",
                          "777.0|python3|COMPLETED|0:0|2026-12-04T06:03:20|2026-12-04T06:00:10|"),
                         ("777.0|python3|COMPLETED|0:0|2026-12-04T06:00:10|2026-12-04T06:03:20|00:03:10",
                          "777.0|python3|COMPLETED|0:0|2026-12-04T06:00:10|2026-12-04T06:03:20")):  # a short row
            t = STEPS_OVERLAP.format(j=j).replace(old, new)
            self.assertNotEqual(t, STEPS_OVERLAP.format(j=j))
            self.assertTrue(bulk.steps_overlap(t.encode(), j), new)
        one = "".join(ln + "\n" for ln in STEPS_OVERLAP.format(j=j).splitlines() if not ln.startswith("777.1|"))
        self.assertTrue(bulk.steps_overlap(one.encode(), j))
        dup = STEPS_OVERLAP.format(j=j) + "777.1|python3|COMPLETED|0:0|2026-12-04T06:00:11|2026-12-04T06:03:25|00:03:14\n"
        self.assertTrue(bulk.steps_overlap(dup.encode(), j))
        self.assertTrue(bulk.steps_overlap(STEPS_OVERLAP.format(j="778").encode(), j))   # another job's steps

    def _stat_of(self, rows, edit=None):
        out = []
        for p, s in rows:
            kind, size = "file", str(s if s is not None else 1234)   # 1234: INVENTED size for the re-pathed map
            if edit and p in edit:
                kind, size = edit[p]
            if kind != "drop":
                out.append("%s\t%s\t%s\t1\t1\t1" % (p, kind, size))
        return ("\n".join(out) + "\n").encode()

    def test_staged_check(self):
        st = (PKG / STAGE_REL / "staged.txt").read_bytes()
        rm = (PKG / STAGE_REL / "remap.txt").read_bytes()
        rows = bulk.staged_rows(st, rm)
        self.assertEqual(len(rows), 19)
        self.assertEqual(bulk.staged_check(st, rm, self._stat_of(rows)), [])
        p0, s0 = rows[0]
        self.assertIsNone(rows[-1][1])                    # the re-pathed map: remap.txt records no size
        for edit in ({p0: ("file", str(s0 - 1))}, {p0: ("link", str(s0))}, {p0: ("MISSING", "-")}, {p0: ("drop", "")},
                     {rows[-1][0]: ("other", "1234")}, {rows[-1][0]: ("file", "0")}, {rows[-1][0]: ("link", "1234")},
                     {rows[-1][0]: ("MISSING", "-")}):
            self.assertTrue(bulk.staged_check(st, rm, self._stat_of(rows, edit)), edit)
        extra = self._stat_of(rows) + b"/pscratch/sd/j/josephrb/ibucov-f-run2/stage/x\tfile\t1\t1\t1\t1\n"
        self.assertTrue(bulk.staged_check(st, rm, extra))
        with self.assertRaises(ValueError):
            bulk.staged_rows(st, rm + rm)
        with self.assertRaises(ValueError):
            bulk.staged_rows(st.replace(b"STAGED", b"STAGEX", 1), rm)

    def _extracts(self, root, p, jobmap):
        for name, jid in jobmap.items():
            d = root / jid
            d.mkdir()
            rows = []
            for n in bulk.product_names(p, name):
                b = ("%s %s\n" % (n, jid)).encode()
                (d / n).write_bytes(b)
                rows.append("%s  %s\n" % (hashlib.sha256(b).hexdigest(), n))
            (d / "SHA256SUMS").write_text("".join(sorted(rows)))

    def test_merge(self):
        p = self.plans["gpu"]
        jm = {j["name"]: str(9000 + i) for i, j in enumerate(p["jobs"])}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._extracts(root, p, jm)
            r = bulk.merge(p, jm, root)
            self.assertEqual(r, {"units": bulk.N_UNITS, "files": 3 * bulk.N_UNITS})
            sums = (root / "units" / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(sums), 3 * bulk.N_UNITS)
            self.assertEqual({x.name for x in (root / "units").iterdir()} - {"SHA256SUMS"},
                             {ln.split("  ", 1)[1] for ln in sums})

    def test_merge_refusals(self):
        p = self.plans["gpu"]
        jm = {j["name"]: str(9000 + i) for i, j in enumerate(p["jobs"])}
        first = p["jobs"][0]["name"]
        n0 = bulk.product_names(p, first)[0]

        def case(mut, jobmap=None):
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                self._extracts(root, p, jm)
                mut(root)
                if jobmap is None:
                    with self.assertRaises(ValueError):
                        bulk.merge(p, jm, root)
                else:                                   # a bad job map refuses first, before anything is written
                    with self.assertRaisesRegex(ValueError, "does not name each plan job once"):
                        bulk.merge(p, jobmap, root)
                    self.assertFalse((root / "units").exists())
        case(lambda r: (r / jm[first] / n0).unlink())                                      # a missing file
        case(lambda r: (r / jm[first] / n0).write_bytes(b"changed"))                       # not at its digest
        case(lambda r: (r / jm[first] / "extra.npz").write_bytes(b"x"))                    # an unlisted file
        case(lambda r: None, {**jm, first: jm[p["jobs"][1]["name"]]})                      # one jid for two jobs
        case(lambda r: None, {k: v for k, v in jm.items() if k != first})                  # a job missing
        case(lambda r: (r / "9999").mkdir(), {**jm, "ibucovf_gpu_bulk_9": "9999"})         # a name not in the plan
        n1 = bulk.product_names(p, p["jobs"][1]["name"])[0]

        def dup(r):                                                                         # a product in two jobs
            b = (r / jm[p["jobs"][1]["name"]] / n1).read_bytes()
            (r / jm[first] / n1).write_bytes(b)
            with open(r / jm[first] / "SHA256SUMS", "a") as f:
                f.write("%s  %s\n" % (hashlib.sha256(b).hexdigest(), n1))
        case(dup)

    def test_cli(self):
        self.assertEqual(bulk.main(["jobs", str(HERE / "bulk-plan-gpu.json")]), 0)
        self.assertEqual(bulk.main(["steps", "/nonexistent", "1"]), 7)
        self.assertEqual(bulk.main(["nope"]), 2)




class BulkRev2(unittest.TestCase):
    """Amendment 5 rev 2: the log, intent, squeue, cancel, verdict, pairs and receipt helpers."""
    @classmethod
    def setUpClass(cls):
        cls.g = bulk.load_plan((HERE / "bulk-plan-gpu.json").read_bytes())

    def test_parse_log(self):
        self.assertEqual(bulk.parse_log(b""), [])
        self.assertEqual(bulk.parse_log(b"1 900 ibucovf_gpu_smoke\n2 39480 ibucovf_gpu_bulk_1\n"),
                         [("1", 900, "ibucovf_gpu_smoke"), ("2", 39480, "ibucovf_gpu_bulk_1")])
        for bad in (b"1 900 ibucovf_gpu_smoke", b"1 900 ibucovf_a\n1 900 ibucovf_b\n", b"1 0 ibucovf_a\n",
                    b"1 -5 ibucovf_a\n", b"1 172801 ibucovf_a\n", b"1 900 other_job\n", b"1  900 ibucovf_a\n",
                    b"1 900 ibucovf_A\n", b"x 900 ibucovf_a\n", b"1 900 ibucovf_a extra\n", b"\n"):
            with self.assertRaises(ValueError, msg=bad):
                bulk.parse_log(bad)
        self.assertEqual(bulk.parse_log(b"1 43200 ibucovf_a\n")[0][1], 43200)
        self.assertEqual(bulk.parse_log(b"1 172800 ibucovf_a\n")[0][1], 172800)   # rev 4.3: the logged-row cap
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "log"
            f.write_bytes(b"1 900 ibucovf_a\n")
            self.assertEqual(bulk.log_snapshot(f, bulk.sha(b"1 900 ibucovf_a\n"))[0][0], "1")
            with self.assertRaisesRegex(ValueError, "changed since its snapshot"):
                bulk.log_snapshot(f, "0" * 64)
        rows = bulk.parse_log(b"1 900 ibucovf_a\n2 900 ibucovf_a\n3 900 ibucovf_b\n")
        self.assertEqual(bulk.log_find(rows, "ibucovf_b"), "3")
        for n in ("ibucovf_a", "ibucovf_c"):
            with self.assertRaisesRegex(ValueError, "logged"):
                bulk.log_find(rows, n)

    def test_intent_and_append(self):
        rows = bulk.parse_log(b"7 900 ibucovf_gpu_smoke\n")
        self.assertEqual(bulk.intent_unreconciled(b"pending ibucovf_gpu_smoke 900\n", rows), [])
        self.assertEqual(bulk.intent_unreconciled(b"pending ibucovf_gpu_bulk_1 39480\n", rows), ["ibucovf_gpu_bulk_1"])
        for bad in (b"pending ibucovf_x 1", b"pend ibucovf_x 1\n"):
            with self.assertRaises(ValueError):
                bulk.intent_unreconciled(bad, rows)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "log"
            bulk.append_line(f, "1 900 ibucovf_a")
            bulk.append_line(f, "2 900 ibucovf_b")
            self.assertEqual(f.read_text(), "1 900 ibucovf_a\n2 900 ibucovf_b\n")
            g = Path(td) / "joined"
            g.write_text("1 900 ibucovf_a")                      # no final newline: an append would join two rows
            with self.assertRaisesRegex(ValueError, "does not end with a newline"):
                bulk.append_line(g, "2 900 ibucovf_b")
            self.assertEqual(g.read_text(), "1 900 ibucovf_a")
            ro = Path(td) / "ro"
            ro.write_text("")
            ro.chmod(0o444)
            with self.assertRaises(OSError):                        # a failed append raises, never passes silently
                bulk.append_line(ro, "1 900 ibucovf_a")
            with self.assertRaises(ValueError):
                bulk.append_line(f, "3 900 ibucovf_c\n4 900 ibucovf_d")

    def test_squeue_rules(self):
        # DERIVED, not recorded: no squeue %l row is in the receipts; the limit format is Slurm's secs2time_str.
        self.assertEqual([bulk.squeue_limit(x) for x in (900, 3600, 39480, 90000)],
                         ["15:00", "1:00:00", "10:58:00", "1-01:00:00"])
        good = b"70002|ibucovf_gpu_bulk_1|m3246_g|gpu_premium|10:58:00|1|gres/gpu:4\n"   # DERIVED / INVENTED, see SCHED_GRES
        self.assertTrue(bulk.squeue_ok(good, "70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480))
        for raw, args in ((good, ("70002", "ibucovf_gpu_bulk_1", "gpu", "regular", 39480)),
                          (good, ("70003", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480)),
                          (good, ("70002", "ibucovf_gpu_bulk_2", "gpu", "premium", 39480)),
                          (good, ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39420)),
                          (good.replace(b"m3246_g", b"m3246"), ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480)),
                          (good + good, ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480)),
                          (good.replace(b"|1|", b"|2|"), ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480)),
                          (good.replace(b"gres/gpu:4", b"gres/gpu:1"), ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480)),
                          (b"", ("70002", "ibucovf_gpu_bulk_1", "gpu", "premium", 39480))):
            self.assertFalse(bulk.squeue_ok(raw, *args), (raw, args))
        self.assertTrue(bulk.squeue_ok(b"9|ibucovf_bulk_1|m3246|regular_1|11:00:00|1|N/A\n", "9", "ibucovf_bulk_1", "cpu",
                                       "regular", 39600))
        # DERIVED: the State value CANCELLED is recorded (diag-pilot-20261202T181853Z/sacct-steps.txt, 62426583.0)
        self.assertTrue(bulk.cancelled_ok(b"70002|CANCELLED by 74183\n", "70002"))   # the uid 74183: INVENTED
        self.assertTrue(bulk.cancelled_ok(b"70002|CANCELLED\n", "70002"))
        for raw in (b"70002|RUNNING\n", b"70003|CANCELLED\n", b"", b"70002|CANCELLED\n70002|RUNNING\n"):
            self.assertFalse(bulk.cancelled_ok(raw, "70002"), raw)

    def test_cpu_gate_excludes_gpu_jobs(self):
        c = bulk.load_plan((HERE / "bulk-plan-cpu.json").read_bytes())
        rows = bulk.parse_log(b"60000001 43200 ibucovf_gpu_bulk_1\n60000002 43200 ibucovf_gpu_bulk_2\n")
        self.assertTrue(bulk.cpu_gate([], rows, c)["pass"])                # 24 GPU node-h are not m3246's
        rows = bulk.parse_log(b"60000001 43200 ibucovf_old_a\n60000002 43200 ibucovf_old_b\n60000003 43200 ibucovf_old_c\n")
        self.assertFalse(bulk.cpu_gate([], rows, c)["pass"])              # 36 CPU node-h + 21.9 > 56.4

    def test_verdict_pairs_record(self):
        plan_sha = bulk.sha((HERE / "bulk-plan-gpu.json").read_bytes())
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "v.json"
            bulk.write_verdict(vp, "71", STEPS_OVERLAP.format(j="71").encode(), "premium", plan_sha, M40, PROBE_RC, PROBE_OUT)
            raw = vp.read_bytes()
            self.assertEqual(bulk.check_verdict(raw, "71", M40, plan_sha), "premium")
            for args in (("72", M40, plan_sha), ("71", "0" * 40, plan_sha), ("71", M40, "0" * 64)):
                with self.assertRaises(ValueError, msg=args):
                    bulk.check_verdict(raw, *args)
            v = json.loads(raw)
            for k, val in (("qos_path", "debug"), ("verdict", "FAIL"), ("schema", "x"), ("pair", "71 ibucovf_x")):
                with self.assertRaises(ValueError, msg=k):
                    bulk.check_verdict(json.dumps(dict(v, **{k: val})).encode(), "71", M40, plan_sha)
            with self.assertRaises(ValueError):
                bulk.check_verdict(raw[:-2] + b', "qos_path": "regular"}\n', "71", M40, plan_sha)   # a duplicate key
        rows = bulk.parse_log(b"".join(b"%d %d %s\n" % (70002 + i, j["limit_s"], j["name"].encode()) for i, j in enumerate(self.g["jobs"])))
        pairs = b"".join(b"%d %s\n" % (70002 + i, j["name"].encode()) for i, j in enumerate(self.g["jobs"]))
        m = bulk.check_pairs(pairs, rows, self.g)
        self.assertEqual(sorted(m.values()), ["70002", "70003", "70004", "70005"])
        for bad in (pairs.replace(b"70003 ", b"70002 "), pairs.replace(b"70003 ", b"70009 "), pairs + pairs[:20],
                    b"\n".join(pairs.split(b"\n")[:3]) + b"\n"):
            with self.assertRaises(ValueError):
                bulk.check_pairs(bad, rows, self.g)
        lims = {j["name"]: j["limit_s"] for j in self.g["jobs"]}
        rec = "".join("%s\t%s\tm3246_g\tgpu_premium\t%s\t1\tverified\n" % (m[n], n, bulk.squeue_limit(lims[n]))
                      for n in sorted(m)).encode()
        self.assertEqual(bulk.record_qos(rec, m, "gpu", lims), "gpu_premium")
        for bad in (rec.replace(b"\tverified", b"\tunverified", 1), rec.replace(b"\tm3246_g\t", b"\tm3246\t", 1),
                    rec.replace(b"\t1\tverified", b"\t2\tverified", 1),
                    rec.replace(bulk.squeue_limit(lims[sorted(m)[0]]).encode(), b"9:59:00", 1)):
            with self.assertRaises(ValueError, msg=bad):
                bulk.record_qos(bad, m, "gpu", lims)
        for bad in (rec.replace(b"gpu_premium", b"gpu_regular", 1), rec + rec[:40], b"\n".join(rec.split(b"\n")[:3]) + b"\n"):
            with self.assertRaises(ValueError):
                bulk.record_qos(bad, m, "gpu", lims)

    def test_rev3_helpers(self):
        with self.assertRaises(ValueError):                         # job_of on a hand-made plan with a repeated name
            bulk.job_of({"jobs": [{"name": "a"}, {"name": "a"}]}, "a")
        p = json.loads((HERE / "bulk-plan-gpu.json").read_text())
        for k, v in (("schema", "x"), ("n_units", 1131)):
            with self.assertRaises(ValueError, msg=k):
                bulk.load_plan(json.dumps(dict(p, **{k: v})).encode())
        q = json.loads(json.dumps(p))
        q["jobs"][0]["limit_s"] += 30
        with self.assertRaises(ValueError):                         # not minute-aligned
            bulk.load_plan(json.dumps(q).encode())
        polls, seen = bulk.first_seen(b"@@poll 1 rc=1\n\n@@poll 2 rc=0\n7|x|a|q|1:00|1|N/A\n")
        self.assertEqual((polls[0][:2], seen), ((1, 1), "7|x|a|q|1:00|1|N/A"))
        self.assertIsNone(bulk.first_seen(b"@@poll 1 rc=1\n@@poll 2 rc=0\n\n@@poll 3 rc=1\n")[1])
        for raw, ok in ((b"7|CANCELLED\n", True), (b"7|CANCELLED by 74183\n", True), (b"7|CANCELLED by x\n", False),
                        (b"7|CANCELLEDX\n", False), (b"7|RUNNING\n7|CANCELLED\n", True), (b"8|CANCELLED\n", False)):
            self.assertEqual(bulk.cancelled_ok(raw, "7"), ok, raw)
        self.assertEqual(bulk.qos_from_probe(b"0\n", b"Job 1 to start at 2026"), "premium")
        for rc, out in ((b"1\n", b"to start at"), (b"0\n", b"no estimate"), (b"0", b"to start at")):
            self.assertEqual(bulk.qos_from_probe(rc, out), "regular")
        rows = bulk.parse_log(b"7 900 ibucovf_gpu_smoke\n")
        self.assertEqual(bulk.intent_unreconciled(b"pending ibucovf_gpu_smoke 600\n", rows), ["ibucovf_gpu_smoke"])
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "log"
            f.write_text("7 900 ibucovf_a\n")
            for jid in ("7", "07", "8;c", ""):
                with self.assertRaises(ValueError, msg=jid):
                    bulk.log_append(f, jid, 900, "ibucovf_b")
            bulk.log_append(f, "8", 900, "ibucovf_b")
            fifo = Path(td) / "fifo"
            os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                bulk.log_snapshot(fifo)
            import tarfile, io as _io
            t = Path(td) / "m.tar"
            with tarfile.open(t, "w") as tf:
                b = ("a\t1\t%s\na\t1\t%s\n" % ("0" * 64, "0" * 64)).encode()
                ti = tarfile.TarInfo("MANIFEST.tsv")
                ti.size = len(b)
                tf.addfile(ti, _io.BytesIO(b))
            with self.assertRaisesRegex(ValueError, "names a member twice"):
                bulk.manifest_unique(t)
        plan_sha = bulk.sha((HERE / "bulk-plan-gpu.json").read_bytes())
        with tempfile.TemporaryDirectory() as td:                  # a committed verdict with serial lanes refuses
            vp = Path(td) / "v.json"
            bulk.write_verdict(vp, "71", STEPS_SERIAL.format(j="71").encode(), "regular", plan_sha, M40, b"1\n", b"")
            with self.assertRaisesRegex(ValueError, "step rows"):
                bulk.check_verdict(vp.read_bytes(), "71", M40, plan_sha)

    def test_rev4_ledger_polls_pairs_verdict(self):
        with self.assertRaises(ValueError):
            bulk.parse_log(b"07 900 ibucovf_a\n")                              # no leading-zero id
        rows = bulk.parse_log(b"7 900 ibucovf_gpu_smoke\n")
        two = b"pending ibucovf_gpu_smoke 900\npending ibucovf_gpu_smoke 900\n"
        self.assertEqual(bulk.intent_unreconciled(two, rows), ["ibucovf_gpu_smoke"])   # two lines, one logged row
        self.assertEqual(bulk.intent_unreconciled(two, bulk.parse_log(b"7 900 ibucovf_gpu_smoke\n8 900 ibucovf_gpu_smoke\n")), [])
        for raw in (b"@@poll 2 rc=0\nx\n", b"row\n@@poll 1 rc=0\n", b"", b"@@poll 1 rc=1\n@@poll 3 rc=0\nx\n"):
            with self.assertRaises(ValueError, msg=raw):
                bulk.first_seen(raw)
        self.assertIsNone(bulk.first_seen(b"@@poll 1 rc=1\n7|x|a|q|1:00|1|N/A\n")[1])   # rc != 0 with a row: not seen
        g = self.g
        rows = bulk.parse_log(b"".join(b"%d %d %s\n" % (70002 + i, j["limit_s"], j["name"].encode()) for i, j in enumerate(g["jobs"])))
        pairs = b"".join(b"%d %s\n" % (70002 + i, j["name"].encode()) for i, j in enumerate(g["jobs"]))
        self.assertEqual(len(bulk.check_pairs(pairs, rows, g)), 4)
        extra = rows + [("80000", g["jobs"][0]["limit_s"], g["jobs"][0]["name"])]       # the name logged twice
        with self.assertRaisesRegex(ValueError, "not logged exactly once"):
            bulk.check_pairs(pairs, extra, g)
        wrong = [(j, l + 60 if n == g["jobs"][1]["name"] else l, n) for j, l, n in rows]  # a logged limit off the plan
        with self.assertRaisesRegex(ValueError, "another limit"):
            bulk.check_pairs(pairs, wrong, g)
        plan_sha = bulk.sha((HERE / "bulk-plan-gpu.json").read_bytes())
        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "v.json"
            bulk.write_verdict(vp, "71", STEPS_OVERLAP.format(j="71").encode(), "premium", plan_sha, M40, PROBE_RC, PROBE_OUT)
            raw = vp.read_bytes()
            self.assertEqual(bulk.check_verdict(raw, "71", M40, plan_sha, PROBE_RC, PROBE_OUT), "premium")
            for rc_, out_ in ((b"1\n", PROBE_OUT), (PROBE_RC, PROBE_OUT + b"x")):   # other probe bytes than recorded
                with self.assertRaisesRegex(ValueError, "probe"):
                    bulk.check_verdict(raw, "71", M40, plan_sha, rc_, out_)
            v = json.loads(raw)                                                       # shas right, path wrong
            v.update(probe_rc_sha256=bulk.sha(b"1\n"))
            with self.assertRaisesRegex(ValueError, "probe gives"):
                bulk.check_verdict(json.dumps(v).encode(), "71", M40, plan_sha, b"1\n", PROBE_OUT)
            with self.assertRaises(ValueError):                                       # a verdict at odds with its probe
                bulk.write_verdict(Path(td) / "w.json", "71", STEPS_OVERLAP.format(j="71").encode(), "premium", plan_sha,
                                   M40, b"1\n", PROBE_OUT)
        from unittest import mock
        with tempfile.TemporaryDirectory() as td, mock.patch.object(bulk.os, "fsync", wraps=os.fsync) as fs:
            f = Path(td) / "new-log"
            bulk.append_line(f, "1 900 ibucovf_a")                                    # created: file AND directory fsynced
            kinds = []
            self.assertEqual(fs.call_count, 2)
            bulk.append_line(f, "2 900 ibucovf_b")                                    # appended: the file only
            self.assertEqual(fs.call_count, 3)

    def test_receipt_check(self):
        sums = "e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c"
        self.assertEqual(len(bulk.receipt_check(PKG / STAGE_REL, sums)), 64)
        with tempfile.TemporaryDirectory() as td:                  # a consistent but different SHA256SUMS: only the pin
            st = Path(td) / "stage"
            shutil.copytree(PKG / STAGE_REL, st)
            (st / "SHA256SUMS").write_text("".join(ln + "\n" for ln in (st / "SHA256SUMS").read_text().splitlines()
                                                   if not ln.endswith("./sacct.txt")))
            with self.assertRaisesRegex(ValueError, "SHA256SUMS is not"):
                bulk.receipt_check(st, sums)
            new = hashlib.sha256((st / "SHA256SUMS").read_bytes()).hexdigest()
            self.assertEqual(len(bulk.receipt_check(st, new)), 64)

    def test_staged_plan_reads_the_receipt_once(self):
        rows = bulk.staged_plan(PKG / STAGE_REL, "e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c")
        self.assertEqual(len(rows), 19)
        with self.assertRaises(ValueError):
            bulk.staged_plan(PKG / STAGE_REL, "0" * 64)
        with tempfile.TemporaryDirectory() as td:            # staged.txt changed, SHA256SUMS (and its pin) not
            st = Path(td) / "stage"
            shutil.copytree(PKG / STAGE_REL, st)
            (st / "staged.txt").write_text((st / "staged.txt").read_text() + "\n")
            with self.assertRaisesRegex(ValueError, "is not at its SHA256SUMS digest"):
                bulk.staged_plan(st, "e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c")
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "stage"
            shutil.copytree(PKG / STAGE_REL, st)
            raw = (st / "staged.txt").read_text()
            for bad in (raw.replace("/ibucov-f-run2/stage/", "/other/stage/", 1), raw.replace("stage/flux_integral_universes_MEFHC.root", "stage/flux;rm.root", 1)):
                (st / "staged.txt").write_text(bad)
                sums = "".join("%s  %s\n" % (hashlib.sha256((st / n[2:]).read_bytes()).hexdigest(), n)
                               if n in ("./staged.txt",) else ln + "\n"
                               for ln in (st / "SHA256SUMS").read_text().splitlines() for n in [ln.split("  ", 1)[1]])
                (st / "SHA256SUMS").write_text(sums)
                with self.assertRaisesRegex(ValueError, "is not a plain path under"):
                    bulk.staged_plan(st, hashlib.sha256(sums.encode()).hexdigest())

    def test_load_plan_rejects_substitutions(self):
        p = json.loads((HERE / "bulk-plan-gpu.json").read_text())
        q = json.loads(json.dumps(p))
        q["jobs"][0]["limit"] = "11:58:00"                        # the string Slurm would get, not the charged limit
        with self.assertRaisesRegex(ValueError, "is not hms"):
            bulk.load_plan(json.dumps(q).encode())
        q = json.loads(json.dumps(p))
        q["jobs"][0]["lanes"][0][0] = "rep_G18_s42_999"           # a substituted unit, the count unchanged
        with self.assertRaisesRegex(ValueError, "not the declared units"):
            bulk.load_plan(json.dumps(q).encode())


# The remote stat of the staged copies is ANSWERED by the fake (no staged copy exists anywhere in the tests): stat.py
# prints, for each requested path, its row from $FAKE/stat-answer.tsv in remote.py's do_stat format, or remote.py's
# MISSING row. The answer rows are the stage receipt's recorded paths and staged.txt sizes; the re-pathed map's size
# (4096) is INVENTED, since remap.txt records none. A test edits a row for a negative.
FAKE_SSH = tg.FAKE_SSH.replace(
    '  *" - fetch "*)',
    '  *" - stat "*)\n'
    '    cat > /dev/null\n'
    '    __PYEXE__ "$FAKE/stat.py" "$FAKE" ${cmd#* - stat } ;;\n'
    '  *" - fetch "*)', 1).replace(
    "for v in FAKE_REPRO FAKE_STATE FAKE_TESTONLY_FAIL FAKE_PARSABLE;",
    "for v in FAKE_REPRO FAKE_STATE FAKE_TESTONLY_FAIL FAKE_PARSABLE FAKE_SQUEUE_TAMPER FAKE_CANCEL_FAILS FAKE_CANCEL_THEN_RUNNING;", 1)
FAKE_SSH = FAKE_SSH.replace(
    'py="/usr/bin/python3 -I -B -"; cmd=${cmd//"$py"/python3 -I -B -}',
    'py="/usr/bin/python3 -I -B -"; cmd=${cmd//"$py"/python3 -I -B -}\n'
    '# the tests shorten the driver\'s remote 5 s poll interval (FAKE_SLEEP); the driver itself still says sleep 5\n'
    'cmd=${cmd//sleep 5/sleep ${FAKE_SLEEP:-5}}', 1)
FAKE_SSH = FAKE_SSH.replace(
    'if [ -n "${FAKE_SUMS_TAMPER:-}" ]; then __PYEXE__ "$FAKE/tamper.py" < "$e.tar"; else cat "$e.tar"; fi',
    'if [ -n "${FAKE_SUMS_TAMPER:-}" ]; then __PYEXE__ "$FAKE/tamper.py" < "$e.tar"; '
    'elif [ -n "${FAKE_FETCH_HOOK:-}" ]; then __PYEXE__ "$FAKE/fetchhook.py" "$FAKE_FETCH_HOOK" < "$e.tar"; '
    'else cat "$e.tar"; fi', 1)
FAKE_SSH = FAKE_SSH.replace(
    'case "$cmd" in\n  *" - stat "*)',
    'if [ -n "${FAKE_POLL_THEN_FAIL:-}" ]; then case "$cmd" in *"@@poll"*) /bin/bash -c "$cmd"; exit 255 ;; esac; fi\n'
    'case "$cmd" in\n  *" - stat "*)', 1)
# rev 4.1: the remote `realpath -e -- PATHS` is ANSWERED by the fake (no staged copy exists in the tests): it prints
# each requested path back unchanged (INVENTED answer), or, with FAKE_REALPATH_ALIAS, the first one as another path.
# FAKE_JOBF_SYMLINK replaces the uploaded job file by a symlink just before the submit command runs.
FAKE_SSH = FAKE_SSH.replace(
    'case "$cmd" in\n  *" - stat "*)',
    'if [ -n "${FAKE_JOBF_SYMLINK:-}" ]; then case "$cmd" in *"; test -f "*) f=${cmd#*; test -f }; f=${f%%;*}; '
    'mv "$f" "$f.real" && ln -s "$f.real" "$f" ;; esac; fi\n'
    'case "$cmd" in\n'
    '  "realpath -e -- "*)\n'
    '    eval "set -- ${cmd#realpath -e -- }"; k=0\n'
    '    for p in "$@"; do k=$((k + 1)); p=${p//$FAKE\\/pscratch//pscratch/sd/j/josephrb}\n'
    '      if [ $k = 1 ] && [ -n "${FAKE_REALPATH_ALIAS:-}" ]; then echo "/global/cfs/elsewhere/${p##*/}"; else echo "$p"; fi\n'
    '    done ;;\n'
    '  *" - stat "*)', 1)
assert FAKE_SSH.count("FAKE_POLL_THEN_FAIL") == 1
assert FAKE_SSH.count("FAKE_JOBF_SYMLINK") == 1 and FAKE_SSH.count("FAKE_REALPATH_ALIAS") == 1
assert FAKE_SSH.count("FAKE_FETCH_HOOK") == 2
assert FAKE_SSH.count("FAKE_SLEEP") == 2
assert FAKE_SSH.count("FAKE_CANCEL_THEN_RUNNING") == 1
assert FAKE_SSH.count("FAKE_CANCEL_FAILS") == 1 and FAKE_SSH.count('*" - stat "*)') == 1
FAKE_STAT = r"""import os, sys
fake, paths = sys.argv[1], [a.strip("'") for a in sys.argv[2:]]
rows = {}
for ln in open(os.path.join(fake, "stat-answer.tsv")).read().splitlines():
    rows[ln.split("\t")[0]] = ln
for p in paths:
    p = p.replace(fake + "/pscratch", "/pscratch/sd/j/josephrb")
    print(rows.get(p, "%s\tMISSING\t-\t-\t-\t-" % p))
"""
FAKE_SACCT = r"""#!/bin/bash
echo "$*" >> "$FAKE/sacct-args.log"
for a in "$@"; do [ "$prev" = -j ] && jid=$a; prev=$a; done
case "$*" in
  *"--name="*) [ -n "${FAKE_SACCT_INV_FAIL:-}" ] && exit 1
               case "$*" in *"-S 2026-11-24T00:00:00"*) ;; *) echo "fake sacct: a --name query must start at GPU_SINCE" >&2; exit 3 ;; esac
               a="$*"; n=${a##*--name=}; n=${n%% *}
               # INVENTED name-hit row (sacct's default columns are not recorded for a --name query)
               [ "${FAKE_NAME_HIT_SACCT:-}" = "$n" ] && echo "1|$n|COMPLETED|0:0|1|x|m3246_g|billing=128" ;;
  *"-o JobID,State"*) cat "$FAKE/state/$jid.cancel" 2>/dev/null || echo "$jid|RUNNING" ;;   # RUNNING: INVENTED row
  *"-o JobID,JobName,State,ExitCode,Start,End,Elapsed"*) cat "$FAKE/state/$jid.steps" 2>/dev/null ;;
  *) if [ -n "$jid" ]; then cat "$FAKE/state/$jid" 2>/dev/null; else cat "$FAKE/sacct.txt" 2>/dev/null; fi ;;
esac
case "$*" in *"-S 2026-11-24T00:00:00 "*) cat "$FAKE/sacct-old.txt" 2>/dev/null ;; esac
exit 0
"""
FAKE_SQUEUE = r"""#!/bin/bash
case "$*" in
  *"--name="*) [ -n "${FAKE_SQUEUE_INV_FAIL:-}" ] && exit 1
               a="$*"; n=${a##*--name=}; n=${n%% *}
               # INVENTED name-hit row
               [ "${FAKE_NAME_HIT_SQUEUE:-}" = "$n" ] && echo "1 $n" ;;
  *"-j "*) for a in "$@"; do [ "$prev" = -j ] && jid=$a; prev=$a; done
           c=$(cat "$FAKE/sq-$jid.count" 2>/dev/null || echo 0); c=$((c + 1)); echo "$c" > "$FAKE/sq-$jid.count"
           [ -n "${FAKE_SQUEUE_NEVER:-}" ] && exit 1
           [ "$c" -lt "${FAKE_SQUEUE_APPEAR_AT:-1}" ] && exit 1
           __PYEXE__ - "$FAKE/squeue-jobs/$jid" "${FAKE_SQUEUE_TAMPER:-}" <<'PY'
import sys
row = open(sys.argv[1]).read().strip().split("|")
if sys.argv[2]:
    k, v = sys.argv[2].split("=")
    row[{"name": 1, "account": 2, "qos": 3, "limit": 4, "nodes": 5, "gres": 6}[k]] = v
print("|".join(row))
PY
  ;;
  *) cat "$FAKE/squeue.txt" 2>/dev/null ;;
esac
exit 0
"""
# DERIVED: after a scancel the fake's sacct State is CANCELLED, the State value recorded for 62426583.0
# (receipts/connects-20261202/diag-pilot-20261202T181853Z/sacct-steps.txt) in the -o JobID,State shape.
FAKE_SCANCEL = r"""#!/bin/bash
echo "$1" >> "$FAKE/scancel.log"
[ -n "${FAKE_SCANCEL_FAIL:-}" ] && { echo "scancel: error: Kill job error" >&2; exit 1; }
# scancel reports failure although the job does end CANCELLED (the driver must still refuse 8)
[ -n "${FAKE_SCANCEL_FAIL_BUT_CANCELLED:-}" ] && { echo "$1|CANCELLED" > "$FAKE/state/$1.cancel"; exit 1; }
# rev 4.2: INVENTED rows, a CANCELLED row that is not the last row (the remote confirm loop matches any line; the
# driver's local check reads only the last row, so the driver must refuse 8)
[ -n "${FAKE_CANCEL_THEN_RUNNING:-}" ] && { printf '%s|CANCELLED\n%s|RUNNING\n' "$1" "$1" > "$FAKE/state/$1.cancel"; exit 0; }
[ -n "${FAKE_CANCEL_FAILS:-}" ] || echo "$1|CANCELLED" > "$FAKE/state/$1.cancel"
exit 0
"""
# A fetched tar rewritten in transit, self-consistently: "rename" substitutes one product's plain name in the members,
# MANIFEST.tsv and SHA256SUMS-<jid> (so extract passes and only the merge can refuse); "dupman" repeats a MANIFEST row.
FAKE_FETCH_HOOK = r"""import hashlib, io, sys, tarfile
mode = sys.argv[1]
src = tarfile.open(fileobj=io.BytesIO(sys.stdin.buffer.read()))
mem = [(m.name, src.extractfile(m).read()) for m in src.getmembers()]
names = [n for n, _b in mem]
if mode == "rename":
    old = next(n for n in names if n.endswith(".root"))
    new = "zz_substituted.root"
    mem = [(new if n == old else n, b) for n, b in mem]
    mem = [(n, b.replace(old.encode(), new.encode()) if n.startswith("SHA256SUMS-") else b) for n, b in mem]
    sums = dict(mem)
    man = []
    for ln in sums["MANIFEST.tsv"].decode().splitlines():
        n, _size, _h = ln.split("\t")
        n = new if n == old else n
        man.append("%s\t%d\t%s" % (n, len(sums[n]), hashlib.sha256(sums[n]).hexdigest()))
    mem = [(n, ("\n".join(man) + "\n").encode() if n == "MANIFEST.tsv" else b) for n, b in mem]
elif mode == "dupman":
    mem = [(n, b + b.splitlines(True)[0] if n == "MANIFEST.tsv" else b) for n, b in mem]
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as t:
    for n, b in mem:
        ti = tarfile.TarInfo(n)
        ti.size = len(b)
        t.addfile(ti, io.BytesIO(b))
sys.stdout.buffer.write(buf.getvalue())
"""
FAKE_SHA256SUM = r"""#!/usr/bin/env python3
# sha256sum FILE... (paths printed as the production paths), or sha256sum -c --status - (verify stdin's lines)
import hashlib, os, sys
fake = os.environ["FAKE"] + "/pscratch"
if sys.argv[1:] == ["-c", "--status", "-"]:
    ok = not os.environ.get("FAKE_SHA_FAIL")
    for ln in sys.stdin.read().splitlines():
        h, p = ln.split("  ", 1)
        ok = ok and hashlib.sha256(open(p, "rb").read()).hexdigest() == h
    sys.exit(0 if ok else 1)
for p in sys.argv[1:]:
    print("%s  %s" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), p.replace(fake, "/pscratch/sd/j/josephrb")))
"""
# The fake sbatch. --test-only: rc 0 with an INVENTED start-estimate line (no recorded --test-only output is in the
# receipts); FAKE_PREMIUM_REFUSE refuses a premium request; FAKE_TESTONLY_NOPHRASE answers rc 0 with no estimate.
# A submit runs the job's units at once, writing products that carry the provenance ibucov_f_readout.read_unit needs
# (marker unit/verdict/job/deploy_head/sha256/root_sha256; npz ks, xsec, meta, controls, the realization digest), the
# node's SHA256SUMS-<jid>, the sacct row (GPU_ROW or CPU_ROW with only id and name substituted; on premium the QOS
# gpu_premium is INVENTED: no recorded premium row exists), the step rows, and the squeue row the request implies
# (account from --account, the routed QOS, the limit from --time). FAKE_SUBMIT_FAIL_AT=k refuses the k-th submit;
# FAKE_SUBMIT_LOSE_AT=k accepts it but loses the reply (ssh rc 255).
FAKE_SBATCH = r"""#!/bin/bash
for f in "$@"; do :; done
need() {   # the command line itself must carry every directive (the script's #SBATCH lines alone do not count)
  for d in "-N 1" "--exclusive" "--no-requeue" "-C "; do
    printf '%s\n' " $* " | grep -q -- " $d" || { echo "fake sbatch: the command line lacks $d" >&2; exit 1; }
  done
  if printf '%s\n' "$*" | grep -q -- "--account=m3246_g"; then
    printf '%s\n' "$*" | grep -q -- "--gpus-per-node=4" || { echo "fake sbatch: no --gpus-per-node=4" >&2; exit 1; }
  fi
}
need "$@"
if [ "$1" = --test-only ]; then
  t=$(cat)
  if [ -n "${FAKE_PREMIUM_REFUSE:-}" ] && printf '%s\n' "$*" | grep -q -- '--qos=premium'; then
    echo "sbatch: error: Invalid qos specification" >&2; exit 1
  fi
  [ -n "${FAKE_TESTONLY_NOPHRASE:-}" ] && { echo "sbatch: (no estimate)" >&2; exit 0; }
  echo "sbatch: Job 4999 to start at 2026-12-05T03:00:00 using 128 processors on nodes nid001 in partition gpu_ss11" >&2
  exit 0
fi
if env | grep -qE '^(SBATCH|SLURM)_'; then echo "fake sbatch: an SBATCH_/SLURM_ variable reached sbatch" >&2; exit 1; fi
n=$(cat "$FAKE/nsubmit" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$FAKE/nsubmit"
[ "${FAKE_SUBMIT_FAIL_AT:-0}" = "$n" ] && { echo "sbatch: error: Batch job submission failed" >&2; exit 1; }
jid=$((70000 + n))
echo "$jid $*" >> "$FAKE/submits.log"
__PYEXE__ - "$FAKE" "$f" "$jid" "$*" <<'PY' || exit 1
import hashlib, io, json, os, re, sys
import numpy as np
fake, f, jid, args = sys.argv[1:]
opt = dict(re.findall(r"--(account|qos|time|job-name|gpus-per-node)=(\S+)", args))
nodes = re.search(r"(?:^| )-N ([0-9]+)", args)
text = open(f).read()
name = opt["job-name"]
deploy = re.search(r"^export IBUCOVF_DEPLOY=([0-9a-f]{40})$", text, re.M).group(1)
out = re.findall(r"--out (\S+) ", text)[0].replace("/pscratch/sd/j/josephrb", fake + "/pscratch")
units = re.findall(r"--unit (\S+)", text)
DATA = {"G18": "82c33320ceb9ce96967850148f97cbf873654609f0f8e1ac31b1491d5dd72eee",
        "AR23": "7f2b1e7165ce2e0f3433fdcc3ccfb9e27d05d29bbe7e3cbca879efc6d6fad645"}
CTL = {"central": ["C-G2R", "C-FILL", "C-ROO", "C-SIM", "C-DATA", "C-CELLS"],
       "uni": ["C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-MAP", "C-CELLS"],
       "lat": ["C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-CELLS"],
       "rep": ["C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-SEED", "C-CELLS"]}
mjob = os.environ.get("FAKE_MARKER_JOB", jid)
deploy = os.environ.get("FAKE_MARKER_DEPLOY", deploy)
rows = []
ks = [10, 5]   # the two K the readout reads (ibucov_f_readout.KS); 2 x 224 cells keep the fixture light
if os.environ.get("FAKE_DROP_UNIT"):
    units = units[:-1]
for u in units:
    tune = u.split("_")[1]
    ctl = {c: {"pass": True} for c in CTL[u.split("_")[0]]}
    ctl["C-DATA"]["dataFileSha256"] = DATA[tune]
    meta = {"unit": u, "controls": ctl, "job": mjob, "deploy_head": deploy}
    buf = io.BytesIO()
    np.savez(buf, ks=np.array(ks), xsec=np.ones((len(ks), 224)), meta=json.dumps(meta))
    npz, root = buf.getvalue(), ("root " + u).encode()
    done = (('{"verdict": "FAIL", ' if os.environ.get("FAKE_DONE_DUPKEY") else "{") + json.dumps({"unit": os.environ.get("FAKE_MARKER_UNIT", u), "verdict": os.environ.get("FAKE_VERDICT", "PASS"), "job": mjob, "deploy_head": deploy,
                       "sha256": hashlib.sha256(npz).hexdigest(), "root_sha256": hashlib.sha256(root).hexdigest()})[1:]).encode()
    for e, b in (("done", done), ("npz", npz), ("root", root)):
        open(os.path.join(out, u + "." + e), "xb").write(b)
        rows.append("%s  %s.%s\n" % (hashlib.sha256(b).hexdigest(), u, e))
if os.environ.get("FAKE_DONE_DIGEST_BAD"):
    rows[0] = "%s  %s\n" % ("0" * 64, rows[0].split("  ", 1)[1].strip())
if os.environ.get("FAKE_SUMS_EXTRA"):
    rows.append("%s  %s\n" % ("0" * 64, "extra.npz"))
if os.environ.get("FAKE_SUMS_DUPLICATE"):
    rows.insert(0, "%s  %s\n" % ("0" * 64, rows[0].split("  ", 1)[1].strip()))
open(os.path.join(out, "SHA256SUMS-" + jid), "x").write("".join(rows))
row = open(os.path.join(fake, "row-template")).read().strip().split("|")
row[0], row[1] = jid, name
gpu = opt["account"] == "m3246_g"
if gpu and opt["qos"] == "premium":   # INVENTED: no recorded gpu_premium row exists
    row[5] = "gpu_premium"
for k, i in (("FAKE_QOS", 5), ("FAKE_JOBSTATE", 2)):
    if os.environ.get(k):
        row[i] = os.environ[k]
open(os.path.join(fake, "state", jid), "w").write("|".join(row) + "\n")
open(os.path.join(fake, "state", jid + ".steps"), "w").write(open(os.path.join(fake, "steps-template")).read().format(j=jid))
routed = ("gpu_" + opt["qos"]) if gpu else {"regular": "regular_1"}.get(opt["qos"], opt["qos"])
m = int(opt["time"])
lim = ("%d:%02d:00" % divmod(m, 60)) if m >= 60 else ("%d:00" % m)
os.makedirs(os.path.join(fake, "squeue-jobs"), exist_ok=True)
# INVENTED: squeue's %D and %b columns are not recorded; the fake answers 1 node and gres/gpu:4 (Slurm's spelling
# for --gpus-per-node=4) or N/A
gres = "gres/gpu:%s" % opt["gpus-per-node"] if "gpus-per-node" in opt else "N/A"
open(os.path.join(fake, "squeue-jobs", jid), "w").write(
    "|".join([jid, name, opt["account"], routed, lim, nodes.group(1) if nodes else "?", gres]) + "\n")
PY
[ "${FAKE_SUBMIT_LOSE_AT:-0}" = "$n" ] && exit 255
[ "${FAKE_SUBMIT_FAIL_PRINT_AT:-0}" = "$n" ] && { echo "$jid"; echo "sbatch: error: after submission" >&2; exit 1; }
printf "${FAKE_REPLY:-%s}\n" "$jid"
"""


@unittest.skipUnless(tg.REPO, "needs the repository layout")
class BulkDriver(unittest.TestCase):
    PKG_FILES = ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py",
                 "ibucov_f_readout.py", "ibucov_f_core.py")
    OWN = ("ibucovf_gpu.py", "ibucovf_bulk.py", "bulk-plan-gpu.json", "bulk-plan-cpu.json",
           "ibucovf_bulk_connect.template.sh", "make_bulk_driver.py")

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.td.name))
        self.root = root
        self.repo = root / "repo"
        self.pkg = self.repo / tg.HERE_REL
        (self.pkg / "gpu-bulk").mkdir(parents=True)
        for f in self.PKG_FILES:
            shutil.copy2(PKG / f, self.pkg)
        for f in self.OWN:
            shutil.copy2(HERE / f, self.pkg / "gpu-bulk")
        shutil.copytree(PKG / STAGE_REL, self.pkg / STAGE_REL)
        os.symlink(tg.REPO / "2d-unfolding", self.repo / "2d-unfolding")    # cov2d's bands, for the declared units
        self.d = self.pkg / "gpu-bulk"
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        self.g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        subprocess.run([*self.g, "remote", "add", "origin", str(self.repo)], check=True)
        self.commit()
        self.fake = root / "fake"
        ns = self.fake / "pscratch/ibucov-f-run2"
        for sub in ("bin", "state"):
            (self.fake / sub).mkdir(parents=True)
        for sub in ("jobs", "out", "stage"):
            (ns / sub).mkdir(parents=True)
        for n, t in (("ssh", FAKE_SSH), ("sacct", FAKE_SACCT), ("squeue", FAKE_SQUEUE), ("sbatch", FAKE_SBATCH),
                     ("scancel", FAKE_SCANCEL), ("ssh-keygen", tg.FAKE_KEYGEN), ("sha256sum", FAKE_SHA256SUM)):
            (self.fake / "bin" / n).write_text(t.replace("__PYEXE__", sys.executable))
            (self.fake / "bin" / n).chmod(0o755)
        subprocess.run(["git", "clone", "-q", str(self.repo), str(ns / "deploy")], check=True)
        self.set_deploy()
        (self.fake / "stat.py").write_text(FAKE_STAT)
        (self.fake / "tamper.py").write_text(tg.TAMPER)
        self.stat_rows = {p: "%s\tfile\t%d\t1764680000000000000\t1764680000000000000\t%d" % (p, s if s is not None else 4096, i)
                          for i, (p, s) in enumerate(bulk.staged_rows((PKG / STAGE_REL / "staged.txt").read_bytes(),
                                                                      (PKG / STAGE_REL / "remap.txt").read_bytes()), 1)}
        self.write_stat()
        (self.fake / "row-template").write_text(GPU_ROW + "\n")
        (self.fake / "steps-template").write_text(STEPS_OVERLAP)
        self.log = root / "log.txt"
        self.log.write_text(tg.PILOT)
        (self.fake / "fetchhook.py").write_text(FAKE_FETCH_HOOK)
        real_git = shutil.which("git")                 # logs every git call (check-only must not fetch)
        (self.fake / "bin" / "git").write_text('#!/bin/bash\necho "$*" >> "$FAKE/git.log"\nexec %s "$@"\n' % real_git)
        (self.fake / "bin" / "git").chmod(0o755)
        # root is the receipts checkout: the OUT dirs (o-*) are committed there; tars, extracts and the rest ignored
        (root / ".gitignore").write_text("repo/\nfake/\nlog.txt*\n/tar/\n/x/\n**/tar/\n**/x/\n")
        subprocess.run([real_git, "init", "-q", "-b", "main", str(root)], check=True)

    def tearDown(self):
        self.td.cleanup()

    def setUp_again(self):
        self.tearDown()
        self.setUp()

    def write_stat(self):
        (self.fake / "stat-answer.tsv").write_text("".join(r + "\n" for r in self.stat_rows.values()))

    def commit(self, render=True):
        if render:
            subprocess.run([sys.executable, "-I", "-B", str(self.pkg / "gpu-bulk" / "make_bulk_driver.py"),
                            str(self.pkg / "gpu-bulk")], check=True, capture_output=True)
        subprocess.run([*self.g, "add", "-A"], check=True)
        subprocess.run([*self.g, "commit", "-qm", "x"], check=True)
        subprocess.run([*self.g, "fetch", "-q", "origin"], check=True)
        self.M = subprocess.run([*self.g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def set_deploy(self):
        dep = self.fake / "pscratch/ibucov-f-run2/deploy"
        subprocess.run(["git", "-C", str(dep), "fetch", "-q", "origin"], check=True)
        subprocess.run(["git", "-C", str(dep), "checkout", "-q", "--detach", self.M], check=True)

    def commit_rcpt(self):
        g = [shutil.which("git"), "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-q", "--allow-empty", "-m", "r"], check=True)

    def run_d(self, mode, out, route="gpu", env_extra=None, flag=None, commit=True):
        if commit:                                     # the submit OUTs a fetch reads must be committed and clean
            self.commit_rcpt()
        env = dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake), FAKE_SLEEP="0",
                   PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]), **(env_extra or {}))
        if route is not None:
            env["IBUCOVF_ROUTE"] = route
        if mode == "fetch-smoke":
            env.setdefault("IBUCOVF_SMOKE_SUBMIT_DIR", str(self.root / "o-smoke"))
        if mode in ("bulk", "fetch-bulk") and route == "gpu" and (self.root / "o-fsmoke/smoke-verdict.json").exists():
            env.setdefault("IBUCOVF_SMOKE_VERDICT", str(self.root / "o-fsmoke/smoke-verdict.json"))
        if mode == "fetch-bulk":
            env.setdefault("IBUCOVF_BULK_DIR", str(self.root / "o-bulk"))
        args = [mode, str(self.root / out), self.M] + ([flag] if flag else [])
        # rev 4.2: a wall on every driver call. The driver runs in its own session; a call still running after
        # RUN_D_WALL s is killed with its whole process group and the test FAILS (a hang, such as a blocking open of a
        # FIFO ledger, is then a failure the mutation runner can count, not a suite timeout).
        p = subprocess.Popen(["/bin/bash", str(self.d / "ibucovf_bulk_connect.sh"), *args], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        try:
            so, se = p.communicate(timeout=RUN_D_WALL)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            so, se = p.communicate()
            self.fail("the driver did not finish within %d s (%s %s): %s"
                      % (RUN_D_WALL, mode, out, (so + se).decode(errors="replace")[-2000:]))
        return p.returncode, (so + se).decode()

    def commit_verdict(self, src=None, edit=None):
        """The fetch-smoke OUT (smoke-verdict.json with its probe files) committed in the receipts checkout (root)."""
        dst = self.root / "o-fsmoke/smoke-verdict.json"
        if edit:
            dst.chmod(0o644)
            dst.write_text(edit(dst.read_text()))
        self.commit_rcpt()
        return str(dst)

    def smoke_pass(self, env=None):
        rc, out = self.run_d("smoke", "o-smoke", env_extra=env)
        self.assertEqual(rc, 0, out)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        return self.commit_verdict()

    def pairs(self, outdir):
        return (self.root / outdir / "exempt-pairs.txt").read_text().splitlines()

    def nsubmit(self):
        f = self.fake / "submits.log"
        return len(f.read_text().splitlines()) if f.exists() else 0

    def test_gpu_end_to_end(self):
        rc, out = self.run_d("smoke", "o-smoke")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.pairs("o-smoke"), ["70001 ibucovf_gpu_smoke"])
        self.assertIn("QOS path: premium", out)
        self.assertEqual((self.root / "o-smoke/qos-path.txt").read_text(), "premium\n")
        self.assertIn("--account=m3246_g --qos=regular --time=65 --job-name=ibucovf_gpu_smoke",
                      (self.fake / "submits.log").read_text())
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        v = json.loads((self.root / "o-fsmoke/smoke-verdict.json").read_text())
        self.assertEqual((v["smoke_jid"], v["pair"], v["qos_path"], v["deploy_head"], len(v["steps"])),
                         ("70001", "70001 ibucovf_gpu_smoke", "premium", self.M, 2))
        self.assertEqual(v["plan_sha256"], hashlib.sha256((self.d / "bulk-plan-gpu.json").read_bytes()).hexdigest())
        self.commit_verdict()
        rc, out = self.run_d("bulk", "o-bulk")
        self.assertEqual(rc, 0, out)
        plan = json.loads((self.d / "bulk-plan-gpu.json").read_text())
        want = ["700%02d %s" % (i, j["name"]) for i, j in enumerate(plan["jobs"], 2)]
        self.assertEqual(self.pairs("o-bulk"), want)
        self.assertEqual((self.root / "o-bulk/exempt-pairs.txt").read_text().splitlines(), want)
        self.assertEqual(len((self.root / "o-bulk/submit-record.tsv").read_text().splitlines()), 4)
        for i, j in enumerate(plan["jobs"], 2):
            self.assertIn("700%02d %d %s\n" % (i, j["limit_s"], j["name"]), self.log.read_text())
            self.assertIn("--account=m3246_g --qos=premium --time=%d --job-name=%s" % (j["limit_s"] // 60, j["name"]),
                          (self.fake / "submits.log").read_text())
            # the uploaded script carries the same QOS as the command line (premium path: INVENTED, see PROBE_OUT)
            self.assertEqual((self.root / "o-bulk" / ("%s.sbatch" % j["name"])).read_text(),
                             bulk.job_sbatch(bulk.load_plan((self.d / "bulk-plan-gpu.json").read_bytes()), j["name"],
                                             str(self.pkg / "config.json"), self.M, "premium"))
        self.assertEqual(len(Path(str(self.log) + ".intent").read_text().splitlines()), 5)
        rc, out = self.run_d("fetch-bulk", "o-fbulk")
        self.assertEqual(rc, 0, out)
        self.assertIn("merged 1132 units, 3396 files", out)
        b = json.loads((self.root / "o-fbulk/bound.json").read_text())
        self.assertEqual(b, {"jobs": ["70002", "70003", "70004", "70005"], "deploy_head": self.M})
        # the bound readout reads the merged products (the handoff the fetch exists for)
        sys.path.insert(0, str(PKG))
        import ibucov_f_readout as ro
        units = self.root / "o-fbulk/x/units"
        declared = set(bulk.declared_units())
        self.assertTrue(ro.verify_fetch(units, declared)["pass"])
        for name in [next(u for u in sorted(declared) if u.startswith(k)) for k in ("central_", "uni_", "lat_", "rep_")]:
            u = ro.read_unit(units, name, b)
            self.assertEqual(u["meta"]["unit"], name)

    def test_premium_refused_or_unestimated_means_regular(self):
        for env in ({"FAKE_PREMIUM_REFUSE": "1"}, {"FAKE_TESTONLY_NOPHRASE": "1"}):
            self.setUp_again()
            vpath = self.smoke_pass(env)
            self.assertEqual((self.root / "o-smoke/qos-path.txt").read_text(), "regular\n", env)
            self.assertEqual(json.loads(Path(vpath).read_text())["qos_path"], "regular")
            rc, out = self.run_d("bulk", "o-bulk")
            self.assertEqual(rc, 0, out)
            self.assertIn("the bulk's limits charged at the regular factor", out)
            self.assertIn("#SBATCH -q regular\n", (self.root / "o-bulk/ibucovf_gpu_bulk_1.sbatch").read_text())
            if "FAKE_PREMIUM_REFUSE" in env:                   # one regular-path fetch is enough (~23 s each)
                rc, out = self.run_d("fetch-bulk", "o-fbulk")
                self.assertEqual(rc, 0, out)

    def test_cpu_bulk_and_fetch(self):
        (self.fake / "row-template").write_text(CPU_ROW + "\n")
        with open(self.log, "a") as f:                           # unfinished GPU-family jobs do not count on m3246
            f.write("60000001 43200 ibucovf_gpu_old_a\n60000002 43200 ibucovf_gpu_old_b\n60000003 43200 ibucovf_gpu_old_c\n")
        rc, out = self.run_d("bulk", "o-bulk", route="cpu")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.pairs("o-bulk"), ["70001 ibucovf_bulk_1", "70002 ibucovf_bulk_2"])
        self.assertIn("--account=m3246 --qos=regular", (self.fake / "submits.log").read_text())
        rc, out = self.run_d("fetch-bulk", "o-fbulk", route="cpu")
        self.assertEqual(rc, 0, out)
        self.assertIn("merged 1132 units", out)

    def test_route_and_mode_usage(self):
        self.assertEqual(self.run_d("bulk", "o", route=None)[0], 2)
        self.assertEqual(self.run_d("bulk", "o", route="delta")[0], 2)
        for m in ("smoke", "fetch-smoke"):
            self.assertEqual(self.run_d(m, "o", route="cpu")[0], 2)
        self.assertEqual(self.run_d("repro", "o")[0], 2)

    def test_stage_receipt_tampered(self):
        st = self.pkg / STAGE_REL
        for f, mut in (("staged.txt", lambda t: t.replace("STAGED", "STAGEX", 1)),
                       ("SHA256SUMS", lambda t: t + "0" * 64 + "  ./x\n")):
            old = (st / f).read_text()
            (st / f).write_text(mut(old))
            self.commit()
            rc, out = self.run_d("smoke", "o-%s" % f)
            self.assertEqual(rc, 3, (f, out))
            self.assertFalse((self.root / ("o-%s" % f)).exists())
            (st / f).write_text(old)
            self.commit()

    def test_stage_go_predicates(self):   # re-pinned receipts in the test's own copy, so the GO lines alone refuse
        st = self.pkg / STAGE_REL
        for f, mut, msg in (("staged-check.txt", lambda t: t.replace("GO:", "NO:"), "staged-check is not GO"),
                            ("remap-check.txt", lambda t: "GX" + t[2:], "remap-check is not GO")):
            self.setUp_again()
            st = self.pkg / STAGE_REL
            (st / f).write_text(mut((st / f).read_text()))
            sums = "".join("%s  %s\n" % (hashlib.sha256((st / ln.split("  ", 1)[1][2:]).read_bytes()).hexdigest(),
                                         ln.split("  ", 1)[1]) for ln in (st / "SHA256SUMS").read_text().splitlines())
            (st / "SHA256SUMS").write_text(sums)
            t = self.d / "ibucovf_bulk_connect.template.sh"
            t.write_text(t.read_text().replace("e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c",
                                               hashlib.sha256(sums.encode()).hexdigest()))
            self.commit()
            rc, out = self.run_d("smoke", "o")
            self.assertEqual(rc, 3, out)
            self.assertIn(msg, out)

    def test_bulk_needs_a_committed_verdict(self):
        rc, out = self.run_d("bulk", "o1")
        self.assertEqual(rc, 3, out)                                     # no smoke, no verdict
        vpath = self.smoke_pass()
        orig = Path(vpath).read_text()
        for i, (env, edit) in enumerate(((None, lambda t: t.replace('"smoke_jid": "70001"', '"smoke_jid": "70009"')),
                                        (None, lambda t: t.replace(self.M, "0" * 40)),
                                        (None, lambda t: t.replace('"plan_sha256": "', '"plan_sha256": "0', 1)[:0] + t.replace(
                                            json.loads(t)["plan_sha256"], "0" * 64)),
                                        (None, lambda t: t.replace('"premium"', '"debug"')))):
            self.commit_verdict(edit=lambda _t, e=edit: e(orig))      # each case from the original verdict
            rc, out = self.run_d("bulk", "o-e%d" % i)
            self.assertEqual(rc, 3, (i, out))
            self.assertIn("the smoke verdict", out)
        self.commit_verdict(edit=lambda _t: orig)
        Path(vpath).chmod(0o644)
        Path(vpath).write_text(Path(vpath).read_text().replace("premium", "regular"))   # changed, not committed
        rc, out = self.run_d("bulk", "o-dirty", commit=False)
        self.assertEqual(rc, 3, out)
        self.assertIn("not committed and clean", out)
        u = self.root / "o-unc-v"                                          # an untracked copy inside the checkout
        u.mkdir()
        for f in ("smoke-verdict.json", "test-only-premium.rc", "test-only-premium.txt"):
            shutil.copy2(self.root / "o-fsmoke" / f, u / f)
        rc, out = self.run_d("bulk", "o-unc", env_extra={"IBUCOVF_SMOKE_VERDICT": str(u / "smoke-verdict.json")},
                             commit=False)
        self.assertEqual(rc, 3, out)
        self.commit_verdict(edit=lambda _t: orig)
        self.assertEqual(self.run_d("bulk", "o-ok")[0], 0)

    def test_serial_steps_stop(self):
        (self.fake / "steps-template").write_text(STEPS_SERIAL)
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 7, out)
        self.assertIn("STOP: the smoke's lanes ran serially; no bulk", out)
        self.assertFalse((self.root / "o-fsmoke/smoke-verdict.json").exists())

    def test_smoke_markers_and_digests(self):
        for env, msg in (({"FAKE_VERDICT": "FAIL"}, "is not its own PASS"),
                         ({"FAKE_MARKER_JOB": "999"}, "is not its own PASS by job"),
                         ({"FAKE_MARKER_DEPLOY": "f" * 40}, "is not its own PASS by job"),
                         ({"FAKE_SUMS_DUPLICATE": "1"}, "malformed or a duplicate")):
            self.setUp_again()
            rc, out = self.run_d("smoke", "o-smoke", env_extra=env)
            self.assertEqual(rc, 0, out)
            rc, out = self.run_d("fetch-smoke", "o-fsmoke")
            self.assertEqual(rc, 7, (env, out))
            self.assertIn(msg, out)
        self.setUp_again()
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke", env_extra={"FAKE_SUMS_TAMPER": "1"})   # a bad smoke digest
        self.assertEqual(rc, 7, out)
        self.assertIn("or sizes differ from the members", out)   # the tampered member no longer has its manifest size

    def test_sacct_row_negatives(self):
        # one field off the recorded 62555107 row each (account, GRES count, scheduler name, QOS, state)
        vpath = self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-bulk")[0], 0)
        st = self.fake / "state" / "70003"
        good = st.read_text()
        for i, kw in enumerate(({"account": "m3246"}, {"tres": GPU_ROW.split("|")[7].replace("gres/gpu=4", "gres/gpu=2")},
                                {"name": "ibucovf_gpu_bulk_9"}, {"qos": "gpu_regular"}, {"qos": "premium"},
                                {"state": "TIMEOUT", "code": "0:15"})):
            row = good.strip().split("|")
            for k, idx in (("name", 1), ("state", 2), ("code", 3), ("qos", 5), ("account", 6), ("tres", 7)):
                if k in kw:
                    row[idx] = kw[k]
            st.write_text("|".join(row) + "\n")
            rc, out = self.run_d("fetch-bulk", "o-f%d" % i)
            self.assertEqual(rc, 5, (kw, out))
        st.write_text(good)   # the positive fetch is test_gpu_end_to_end's (profiled: a full fetch-bulk costs ~23 s)

    def test_smoke_wrong_qos(self):
        # "regular" (the cpu route's accepted spelling) ends like the pin gpu_regular: only an exact match refuses it
        for i, qos in enumerate(("gpu_debug", "regular_1", "gpu_premium", "regular")):
            self.setUp_again()
            self.assertEqual(self.run_d("smoke", "o-smoke", env_extra={"FAKE_QOS": qos})[0], 0)
            rc, out = self.run_d("fetch-smoke", "o-f")
            self.assertEqual(rc, 5, (qos, out))

    def test_pairs_and_record_against_the_log(self):
        self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-bulk")[0], 0)
        pf = self.root / "o-bulk/exempt-pairs.txt"
        rf = self.root / "o-bulk/submit-record.tsv"
        pairs, rec = pf.read_text(), rf.read_text()
        for i, (pt, rt) in enumerate(((pairs.replace("70003 ", "70002 "), rec),                    # a duplicate id
                                      (pairs.replace("70003 ", "70099 "), rec),                    # an id not logged
                                      (pairs, rec.replace("gpu_premium", "gpu_regular", 1)),       # a record QOS
                                      (pairs, rec.replace("gpu_premium", "gpu_regular")))):       # vs the verdict
            pf.chmod(0o644), rf.chmod(0o644)
            pf.write_text(pt), rf.write_text(rt)
            rc, out = self.run_d("fetch-bulk", "o-f%d" % i)
            self.assertEqual(rc, 3, (i, out))
        pf.write_text(pairs), rf.write_text(rec)   # the positive fetch is test_gpu_end_to_end's

    def test_plan_sha_mismatch(self):
        p = self.d / "bulk-plan-gpu.json"
        p.write_text(p.read_text().replace('"limit": "10:58:00"', '"limit": "10:59:00"', 1))
        self.commit(render=False)                                 # the driver keeps its pin of the committed plan
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 3, out)
        self.assertIn("bulk-plan-gpu.json is not", out)

    def test_out_bulk_existing_refuses(self):
        self.smoke_pass()
        (self.fake / "pscratch/ibucov-f-run2/out-bulk").mkdir()
        n = self.log.read_text()
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 6, out)
        self.assertEqual(self.log.read_text(), n)
        self.assertEqual(self.nsubmit(), 1)

    def test_partial_submit_failure_then_unreconciled(self):
        self.smoke_pass()                               # submit 1 is the smoke; bulk jobs are submits 2..5
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SUBMIT_FAIL_AT": "3"})
        self.assertEqual(rc, 6, out)
        self.assertIn("submitting ibucovf_gpu_bulk_2 failed", out)
        self.assertEqual((self.root / "o-b/exempt-pairs.txt").read_text().splitlines(), ["70002 ibucovf_gpu_bulk_1"])
        for mode in ("bulk", "fetch-bulk", "fetch-smoke"):
            rc, out = self.run_d(mode, "o-%s" % mode)
            self.assertEqual(rc, 3, (mode, out))
            self.assertIn("unreconciled submit ibucovf_gpu_bulk_2", out)

    def test_lost_submit_output_after_acceptance(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SUBMIT_LOSE_AT": "2"})
        self.assertEqual(rc, 6, out)
        self.assertTrue((self.fake / "state" / "70002").exists())    # Slurm took it
        self.assertNotIn("ibucovf_gpu_bulk_1", self.log.read_text())
        rc, out = self.run_d("bulk", "o-b2")
        self.assertEqual(rc, 3, out)
        self.assertIn("unreconciled submit ibucovf_gpu_bulk_1", out)

    def test_failed_intent_append_submits_nothing(self):
        self.smoke_pass()
        intent = Path(str(self.log) + ".intent")
        intent.chmod(0o444)
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 3, out)
        self.assertIn("could not be appended: nothing submitted", out)
        self.assertEqual(self.nsubmit(), 1)

    def test_malformed_logs_refuse_every_mode(self):
        for bad in (tg.PILOT.rstrip("\n"), tg.PILOT + tg.PILOT, "62468058 0 ibucovf_pilot\n",
                    "62468058 -1800 ibucovf_pilot\n", "62468058 1800 other_family\n"):
            self.log.write_text(bad)
            for mode in ("smoke", "bulk"):
                rc, out = self.run_d(mode, "o", env_extra={})
                self.assertEqual(rc, 3, (bad, mode, out))
                self.assertIn("the submission log", out)

    def test_squeue_mismatch_cancels_and_stops(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_TAMPER": "account=m3246"})
        self.assertEqual(rc, 6, out)
        self.assertEqual((self.fake / "scancel.log").read_text(), "70002\n")          # exactly that job, once
        self.assertEqual(self.nsubmit(), 2)                                            # no further sbatch
        c = (self.root / "o-b/cancelled.txt").read_text()
        self.assertIn("MISMATCH job 70002", c)
        self.assertIn("70002|ibucovf_gpu_bulk_1|m3246|gpu_premium|10:58:00|1|gres/gpu:4", c)
        self.assertIn("scancel 70002 rc 0", c)
        self.assertIn("confirm ssh rc 0; attempts: @@try 1 rc=0 70002|CANCELLED", c)   # each attempt: header, rc, row
        self.assertIn("job 70002 cancelled (confirmed CANCELLED)", out)
        self.assertFalse((self.root / "o-b/exempt-pairs.txt").exists())          # no pair for an unverified job
        self.assertIn("REPORT this to cov2d and the director", out)
        self.assertIn("-o JobID,State", (self.fake / "sacct-args.log").read_text())
        self.assertFalse((self.root / "o-b/submit-record.tsv").exists())

    def test_rev42_confirm_reads_the_last_row(self):
        # rev 4.2 (mutant t-cancel-confirm): the remote confirm loop exits 0 on ANY matching line, and the driver's local
        # check reads the LAST row. A CANCELLED row followed by a RUNNING one (INVENTED rows) must refuse 8, never 6.
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_TAMPER": "account=m3246",
                                                       "FAKE_CANCEL_THEN_RUNNING": "1"})
        self.assertEqual(rc, 8, out)
        self.assertIn("sacct does not show CANCELLED: the job may still be live", out)
        self.assertNotIn("confirmed CANCELLED", out)
        self.assertIn("confirm ssh rc 0", (self.root / "o-b/cancelled.txt").read_text())   # the remote loop matched
        self.assertEqual((self.fake / "scancel.log").read_text(), "70002\n")
        self.assertEqual(self.nsubmit(), 2)                                                # no further sbatch

    def test_rev42_fetch_smoke_refuses_a_dirty_smoke_out(self):
        # rev 4.2 (mutant t-committed-sd-off): a TRACKED smoke-OUT file changed in the working tree, its committed bytes
        # still valid, must refuse. Every later read is of the HEAD blob, so only the committed-and-clean check sees it.
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        self.commit_rcpt()
        pf = self.root / "o-smoke/exempt-pairs.txt"
        pf.chmod(0o644)
        pf.write_text(pf.read_text() + "\n")
        rc, out = self.run_d("fetch-smoke", "o-f", commit=False)
        self.assertEqual(rc, 3, out)
        self.assertIn("the smoke OUT's records are not committed and clean", out)
        self.assertFalse((self.root / "o-f/smoke-verdict.json").exists())

    def test_squeue_mismatch_not_cancelled(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_TAMPER": "limit=11:58:00", "FAKE_CANCEL_FAILS": "1"})
        self.assertEqual(rc, 8, out)
        self.assertIn("may still be live", out)
        self.assertEqual(self.nsubmit(), 2)

    def test_remote_checks_before_sbatch(self):
        for env, msg in (({"FAKE_NAME_HIT_SQUEUE": "ibucovf_gpu_bulk_1"}, "submitting ibucovf_gpu_bulk_1 failed"),
                         ({"FAKE_NAME_HIT_SACCT": "ibucovf_gpu_bulk_1"}, "submitting ibucovf_gpu_bulk_1 failed"),
                         ({"FAKE_SHA_FAIL": "1"}, "submitting ibucovf_gpu_bulk_1 failed")):
            self.setUp_again()
            self.smoke_pass()
            rc, out = self.run_d("bulk", "o-b", env_extra=env)
            self.assertEqual(rc, 6, (env, out))
            self.assertIn(msg, out)
            self.assertEqual(self.nsubmit(), 1)

    def test_sbatch_reply_must_be_a_jid(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_REPLY": "Submitted batch job %s"})
        self.assertEqual(rc, 6, out)
        self.assertIn("sbatch returned 'Submitted batch job 70002'", out)

    def test_smoke_is_one_shot(self):
        self.smoke_pass()
        rc, out = self.run_d("smoke", "o-again")
        self.assertEqual(rc, 5, out)
        self.assertIn("a smoke job exists already", out)
        self.setUp_again()
        (self.fake / "sacct-old.txt").write_text("1|ibucovf_gpu_smoke_x\n")    # INVENTED row: a longer name is not the smoke
        self.assertEqual(self.run_d("smoke", "o-sub")[0], 0)

    def test_rev41_jobf_symlink_refuses(self):
        rc, out = self.run_d("smoke", "o-s", env_extra={"FAKE_JOBF_SYMLINK": "1"})
        self.assertEqual(rc, 6, out)
        self.assertIn("submitting ibucovf_gpu_smoke failed", out)
        self.assertEqual(self.nsubmit(), 0)

    def test_rev41_staged_ancestor_alias_refuses(self):
        rc, out = self.run_d("smoke", "o-s", env_extra={"FAKE_REALPATH_ALIAS": "1"})
        self.assertEqual(rc, 7, out)
        self.assertIn("resolves to /global/cfs/elsewhere/", out)
        self.assertEqual(self.nsubmit(), 0)

    def test_rev41_bulk_inventory_reaches_gpu_since(self):
        self.smoke_pass()
        (self.fake / "sacct-old.txt").write_text("1|ibucovf_gpu_bulk_1\n")    # INVENTED row: a bulk job older than 14 days
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 5, out)
        self.assertIn("a plan job exists already", out)
        self.assertEqual(self.nsubmit(), 1)

    def test_staged_copy_negatives(self):
        rows = bulk.staged_rows((PKG / STAGE_REL / "staged.txt").read_bytes(),
                                (PKG / STAGE_REL / "remap.txt").read_bytes())
        p3, s3 = rows[3]
        pm = rows[-1][0]
        good = dict(self.stat_rows)
        for i, (p, row) in enumerate(((p3, "%s\tfile\t%d\t1\t1\t1" % (p3, s3 - 1)), (p3, None),
                                      (p3, "%s\tlink\t%d\t1\t1\t1" % (p3, s3)), (p3, "%s\tother\t%d\t1\t1\t1" % (p3, s3)),
                                      (pm, "%s\tfile\t0\t1\t1\t1" % pm), (pm, "%s\tlink\t4096\t1\t1\t1" % pm))):
            self.stat_rows = dict(good)
            if row is None:
                del self.stat_rows[p]
            else:
                self.stat_rows[p] = row
            self.write_stat()
            rc, out = self.run_d("smoke", "o%d" % i)
            self.assertEqual(rc, 7, (i, out))
            self.assertIn("the staged copies", out)
            self.assertFalse((self.fake / "pscratch/ibucov-f-run2/out-smoke").exists())

    def test_gate_refuses_over_cap(self):
        with open(self.log, "a") as f:
            f.write("60000001 43200 ibucovf_gpu_old_a\n" * 0 + "".join("6000000%d 43200 ibucovf_gpu_old_%d\n" % (i, i)
                                                                     for i in range(1, 10)))
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 5, out)
        self.assertIn("the GPU gate (smoke)", out)

    def test_premium_charge_against_the_cap(self):
        for env, rc_want in (({"FAKE_PREMIUM_REFUSE": "1"}, 0), ({}, 5)):
            self.setUp_again()
            with open(self.log, "a") as f:             # 30 h already held: regular 73.8 fits, premium 117.5 does not
                f.write("60000001 36000 ibucovf_gpu_old_a\n60000002 36000 ibucovf_gpu_old_b\n60000003 36000 ibucovf_gpu_old_c\n")
            self.smoke_pass(env)
            rc, out = self.run_d("bulk", "o-b")
            self.assertEqual(rc, rc_want, (env, out))

    def test_cert_must_cover_the_walls(self):
        import datetime
        soon = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=3000)).strftime("%Y-%m-%dT%H:%M:%S")
        rc, out = self.run_d("smoke", "o", env_extra={"FAKE_CERT_TO": soon})
        self.assertEqual(rc, 4, out)
        self.assertIn("under the 3450 s this mode's walls can spend", out)

    def test_fetch_smoke_needs_the_smoke_out(self):
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        for env in ({"IBUCOVF_SMOKE_SUBMIT_DIR": ""}, {"IBUCOVF_SMOKE_SUBMIT_DIR": str(self.root / "nowhere")}):
            self.assertEqual(self.run_d("fetch-smoke", "o-f", env_extra=env)[0], 3)
        r = self.root / "o-smoke/submit-record.tsv"                  # the smoke's record must be verified
        r.chmod(0o644)
        r.write_text(r.read_text().replace("\tverified", "\tunverified"))
        rc, out = self.run_d("fetch-smoke", "o-f2")
        self.assertEqual(rc, 3, out)
        self.assertIn("no verified submit record", out)
        self.setUp_again()                                            # pairs wrong, record right: only the pair check
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        pf = self.root / "o-smoke/exempt-pairs.txt"
        pf.chmod(0o644)
        pf.write_text("70009 ibucovf_gpu_smoke\n")
        rc, out = self.run_d("fetch-smoke", "o-f3")
        self.assertEqual(rc, 3, out)
        self.assertIn("exempt-pairs.txt is not", out)

    def test_fetch_smoke_derives_the_qos_from_the_probe(self):
        self.assertEqual(self.run_d("smoke", "o-smoke", env_extra={"FAKE_PREMIUM_REFUSE": "1"})[0], 0)
        q = self.root / "o-smoke/qos-path.txt"
        q.chmod(0o644)
        q.write_text("premium\n")                                    # a token that disagrees with the probe record
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads((self.root / "o-fsmoke/smoke-verdict.json").read_text())["qos_path"], "regular")

    def test_plan_job_already_logged(self):
        self.smoke_pass()
        with open(self.log, "a") as f:
            f.write("60000001 39480 ibucovf_gpu_bulk_1\n")
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 5, out)
        self.assertIn("a plan job exists already", out)
        self.assertEqual(self.nsubmit(), 1)

    def test_fetch_bulk_checks_the_deploy(self):
        self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-bulk")[0], 0)
        dep = self.fake / "pscratch/ibucov-f-run2/deploy"
        subprocess.run(["git", "-C", str(dep), "checkout", "-q", "--detach", "HEAD~0"], check=True)
        (dep / "stray.txt").write_text("x")                       # the deploy is no longer clean at M
        rc, out = self.run_d("fetch-bulk", "o-fb")
        self.assertEqual(rc, 7, out)
        self.assertIn("the deploy is not M", out)

    def test_cpu_gate_over_cap(self):
        (self.fake / "row-template").write_text(CPU_ROW + "\n")
        with open(self.log, "a") as f:                           # 36 CPU node-h held + 21.9 > 56.4
            f.write("60000001 43200 ibucovf_old_a\n60000002 43200 ibucovf_old_b\n60000003 43200 ibucovf_old_c\n")
        rc, out = self.run_d("bulk", "o-b", route="cpu")
        self.assertEqual(rc, 5, out)
        self.assertIn("the CPU gate", out)

    def test_squeue_seen_on_the_second_poll(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_APPEAR_AT": "2"})
        self.assertEqual(rc, 0, out)
        self.assertTrue((self.root / "o-b/squeue-ibucovf_gpu_bulk_1-poll1.txt").read_text().startswith("rc=1"))
        self.assertTrue((self.root / "o-b/squeue-ibucovf_gpu_bulk_1-poll2.txt").read_text().startswith("rc=0"))
        self.assertFalse((self.root / "o-b/squeue-ibucovf_gpu_bulk_1-poll3.txt").exists())
        self.assertEqual(len(self.pairs("o-b")), 4)

    def test_squeue_never_seen_cancels(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_NEVER": "1"})
        self.assertEqual(rc, 6, out)
        self.assertEqual((self.fake / "scancel.log").read_text(), "70002\n")
        self.assertEqual(self.nsubmit(), 2)
        for k in (1, 2, 3):
            self.assertTrue((self.root / ("o-b/squeue-ibucovf_gpu_bulk_1-poll%d.txt" % k)).exists())
        self.assertIn("job 70002 cancelled (confirmed CANCELLED)", out)

    def test_scancel_failure_is_not_a_cancel(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_TAMPER": "nodes=2", "FAKE_SCANCEL_FAIL": "1"})
        self.assertEqual(rc, 8, out)
        self.assertNotIn("cancelled (confirmed", out)

    def test_inventory_query_failure_refuses(self):
        for env in ({"FAKE_SQUEUE_INV_FAIL": "1"}, {"FAKE_SACCT_INV_FAIL": "1"}):
            self.setUp_again()
            self.smoke_pass()
            rc, out = self.run_d("bulk", "o-b", env_extra=env)
            self.assertEqual(rc, 6, (env, out))
            self.assertEqual(self.nsubmit(), 1)

    def test_sbatch_env_is_cleared(self):
        self.smoke_pass({"SBATCH_ACCOUNT": "m9999", "SLURM_JOB_NAME": "x"})   # the fake sbatch refuses any such variable
        self.assertEqual(self.run_d("bulk", "o-b", env_extra={"SBATCH_QOS": "debug"})[0], 0)
        self.assertIn("-N 1 --exclusive --no-requeue -C gpu --gpus-per-node=4", (self.fake / "submits.log").read_text())

    def test_reply_and_jid_rules(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_REPLY": "%s;perlmutter"})
        self.assertEqual(rc, 6, out)
        self.assertIn("not a bare job id", out)
        self.setUp_again()
        self.smoke_pass()
        with open(self.log, "a") as f:
            f.write("70002 900 ibucovf_old_x\n")                      # the id sbatch will hand out is already logged
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 7, out)
        self.assertIn("already logged", out)

    def test_failed_submit_that_prints_a_jid(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SUBMIT_FAIL_PRINT_AT": "2"})
        self.assertEqual(rc, 6, out)
        self.assertIn("submitting ibucovf_gpu_bulk_1 failed", out)
        self.assertNotIn("ibucovf_gpu_bulk_1", self.log.read_text())

    def test_fence_refuses_a_foreign_job(self):
        (self.fake / "sacct.txt").write_text("123|cov2d_x|RUNNING|10|billing=256\n")   # INVENTED foreign row
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 5, out)
        self.assertIn("the fence", out)

    def test_smoke_unit_and_sums_rules(self):
        for env, msg in (({"FAKE_MARKER_UNIT": "rep_G18_s42_1"}, "is not its own PASS"),
                         ({"FAKE_SUMS_EXTRA": "1"}, "not the products of the two units"),
                         ({"FAKE_DONE_DIGEST_BAD": "1"}, "is not at the digest the node and the fetch recorded")):
            self.setUp_again()
            self.assertEqual(self.run_d("smoke", "o-smoke", env_extra=env)[0], 0)
            rc, out = self.run_d("fetch-smoke", "o-f")
            self.assertEqual(rc, 7, (env, out))
            self.assertIn(msg, out)

    def test_fetch_bulk_failures_leave_no_bound(self):
        # (a merge failure cannot be produced through the driver: the fetch requests exactly the plan's names and
        # extract verifies their digests, so merge's checks are reached only by a corrupted extract; see merge tests)
        for i, (benv, fenv, msg) in enumerate((({"FAKE_MARKER_JOB": "999"}, {}, "the markers:"),
                                               ({}, {"FAKE_FETCH_NODONE": "1"}, "did not finish"),
                                               ({}, {"FAKE_SUMS_TAMPER": "1"}, "extract of"))):
            self.setUp_again()
            self.smoke_pass()
            self.assertEqual(self.run_d("bulk", "o-bulk", env_extra=benv)[0], 0)
            rc, out = self.run_d("fetch-bulk", "o-fb", env_extra=fenv)
            self.assertEqual(rc, 7, (i, out))
            self.assertIn(msg, out)
            self.assertFalse((self.root / "o-fb/bound.json").exists())

    def test_fifo_log_refuses(self):
        self.log.unlink()
        os.mkfifo(self.log)
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 3, out)
        self.assertIn("not a regular file", out)

    def test_ledger_lock(self):
        lock = Path(str(self.log) + ".lock")
        lock.mkdir()
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 3, out)
        self.assertIn("the ledger lock", out)
        lock.rmdir()
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        self.assertFalse(lock.exists())                                    # released on exit

    def test_bulk_rechecks_the_smoke_live(self):
        self.smoke_pass()
        st = self.fake / "state" / "70001"
        good = st.read_text()
        st.write_text(good.replace("|COMPLETED|0:0|", "|FAILED|1:0|"))
        rc, out = self.run_d("bulk", "o-b1")
        self.assertEqual(rc, 5, out)
        self.assertIn("is not, live, one COMPLETED", out)
        st.write_text(good)
        (self.fake / "state" / "70001.steps").write_text(STEPS_SERIAL.format(j="70001"))
        rc, out = self.run_d("bulk", "o-b2")
        self.assertEqual(rc, 7, out)
        self.assertIn("the smoke, live", out)
        self.assertEqual(self.nsubmit(), 1)

    def test_committed_probe_files(self):
        self.smoke_pass()
        p = self.root / "o-fsmoke/test-only-premium.txt"
        p.chmod(0o644)
        p.write_text(p.read_text() + "x\n")       # committed, still a start estimate, but not the bytes the verdict records
        rc, out = self.run_d("bulk", "o-b")
        self.assertEqual(rc, 3, out)
        self.assertIn("probe", out)

    def test_fetch_inputs_must_be_committed(self):
        self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-bulk")[0], 0)
        pf = self.root / "o-bulk/exempt-pairs.txt"
        pf.chmod(0o644)
        pf.write_text(pf.read_text() + "\n")
        rc, out = self.run_d("fetch-bulk", "o-fb", commit=False)
        self.assertEqual(rc, 3, out)
        self.assertIn("not committed and clean", out)

    def test_cpu_record_qos_against_sacct(self):
        (self.fake / "row-template").write_text(CPU_ROW + "\n")
        self.assertEqual(self.run_d("bulk", "o-bulk", route="cpu")[0], 0)
        rf = self.root / "o-bulk/submit-record.tsv"
        rf.chmod(0o644)
        rf.write_text(rf.read_text().replace("\tregular_1\t", "\tregular\t"))   # still a CPU QOS, but not sacct's
        rc, out = self.run_d("fetch-bulk", "o-fb", route="cpu")
        self.assertEqual(rc, 5, out)
        self.assertIn("the submit record's QOS is not sacct's", out)

    def test_merge_and_manifest_in_transit(self):
        for hook, msg in (("rename", "merge:"), ("dupman", "names a member twice")):
            self.setUp_again()
            self.smoke_pass()
            self.assertEqual(self.run_d("bulk", "o-bulk")[0], 0)
            rc, out = self.run_d("fetch-bulk", "o-fb", env_extra={"FAKE_FETCH_HOOK": hook})
            self.assertEqual(rc, 7, (hook, out))
            self.assertIn(msg, out)
            self.assertFalse((self.root / "o-fb/bound.json").exists())

    def test_marker_names_another_job_of_the_set(self):
        self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-bulk", env_extra={"FAKE_MARKER_JOB": "70003"})[0], 0)
        rc, out = self.run_d("fetch-bulk", "o-fb")
        self.assertEqual(rc, 7, out)
        self.assertIn("the markers:", out)
        self.assertFalse((self.root / "o-fb/bound.json").exists())

    def test_smoke_done_duplicate_key(self):
        self.assertEqual(self.run_d("smoke", "o-smoke", env_extra={"FAKE_DONE_DUPKEY": "1"})[0], 0)
        rc, out = self.run_d("fetch-smoke", "o-f")
        self.assertEqual(rc, 7, out)
        self.assertIn("duplicate key", out)

    def test_scancel_fails_but_job_cancelled(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_SQUEUE_TAMPER": "nodes=2", "FAKE_SCANCEL_FAIL_BUT_CANCELLED": "1"})
        self.assertEqual(rc, 8, out)

    def test_polls_transport_failure_cancels(self):
        self.smoke_pass()
        rc, out = self.run_d("bulk", "o-b", env_extra={"FAKE_POLL_THEN_FAIL": "1"})   # the row printed, then ssh 255
        self.assertEqual(rc, 6, out)
        self.assertEqual((self.fake / "scancel.log").read_text(), "70002\n")
        self.assertEqual((self.root / "o-b/seen-ibucovf_gpu_bulk_1.txt").read_text(), "")

    def test_check_only(self):
        self.log.unlink()
        rc, out = self.run_d("smoke", "o", flag="--check-only")
        self.assertEqual(rc, 0, out)
        self.assertFalse((self.root / "o").exists())
        self.assertFalse((self.fake / "ssh.log").exists())          # no ssh call at all
        self.assertFalse(self.log.exists())                          # and no log file created
        self.assertNotIn("fetch", (self.fake / "git.log").read_text())  # and no git fetch


# rev 4.3: RECORDED. The real submission log (~/ibucov-data/ibucovf-submissions.log), verbatim, as of 2026-12-05T21:16Z,
# when the M5 smoke --check-only refused it ("job 62306686: limit 86400 is outside 1..43200"). Never edited.
REAL_LOG_20261205 = (b"62306686 86400 ibucovf_manifest\n62342870 86400 ibucovf_remove\n62426583 1800 ibucovf_pilot\n"
                     b"62468058 1800 ibucovf_pilot\n62555107 1800 ibucovf_gpurepro\n")
REAL_LOG_20261205_SHA = "6a21c96b21903e1ff425472132a83311316490f6b7febdbda0f36a39f8f02501"


class BulkRev43(unittest.TestCase):
    """Rev 4.3: logged rows are capped at LOG_MAX_LIMIT_S (the real log holds 86400 rows); new rows stay within 12 h."""
    def test_rev43_real_log_passes_log_check(self):
        self.assertEqual(bulk.sha(REAL_LOG_20261205), REAL_LOG_20261205_SHA)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "ibucovf-submissions.log"
            f.write_bytes(REAL_LOG_20261205)
            r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ibucovf_bulk.py"), "log-check", str(f)],
                               capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, REAL_LOG_20261205_SHA + "\n"), r.stdout + r.stderr)
            self.assertEqual([lim for _j, lim, _n in bulk.log_snapshot(f, REAL_LOG_20261205_SHA)],
                             [86400, 86400, 1800, 1800, 1800])

    def test_rev43_logged_cap_refuses_above(self):
        with self.assertRaisesRegex(ValueError, "limit 172801 is outside 1..172800"):
            bulk.parse_log(REAL_LOG_20261205 + b"62555108 172801 ibucovf_a\n")

    def test_rev43_log_append_keeps_12h(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "ibucovf-submissions.log"
            f.write_bytes(REAL_LOG_20261205)
            for lim in (43260, 86400):
                with self.assertRaisesRegex(ValueError, "log row"):
                    bulk.log_append(f, "62555108", lim, "ibucovf_gpu_bulk_1")
            self.assertEqual(f.read_bytes(), REAL_LOG_20261205)
            bulk.log_append(f, "62555108", 43200, "ibucovf_gpu_bulk_1")   # a 12 h row still appends after the 86400 rows
            self.assertEqual(f.read_bytes(), REAL_LOG_20261205 + b"62555108 43200 ibucovf_gpu_bulk_1\n")


if __name__ == "__main__":
    unittest.main()
