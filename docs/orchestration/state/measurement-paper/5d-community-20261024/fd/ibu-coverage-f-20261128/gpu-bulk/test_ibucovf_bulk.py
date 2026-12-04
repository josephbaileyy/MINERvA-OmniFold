"""Tests of IBUCOV-F's bulk package (BINDING-3 amendment 5): the plan, the smoke job, the step-overlap rule, the staged
check, the merge, and the bulk driver under /bin/bash against a fake NERSC (it reuses test_ibucovf_gpu's fakes).
usage: OMP_NUM_THREADS=1 python3 -I -B test_ibucovf_bulk.py Bulk BulkDriver
"""
import hashlib
import json
import os
import re
import shutil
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
        self.assertIn("#SBATCH -t 00:15:00\n", s)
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
            kind, size = "file", str(s if s is not None else 1234)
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
                with self.assertRaises(ValueError):
                    bulk.merge(p, jobmap or jm, root)
        case(lambda r: (r / jm[first] / n0).unlink())                                      # a missing file
        case(lambda r: (r / jm[first] / n0).write_bytes(b"changed"))                       # not at its digest
        case(lambda r: (r / jm[first] / "extra.npz").write_bytes(b"x"))                    # an unlisted file
        case(lambda r: None, {**jm, first: jm[p["jobs"][1]["name"]]})                      # one jid for two jobs
        case(lambda r: None, {k: v for k, v in jm.items() if k != first})                  # a job missing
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


# The remote stat of the staged copies is ANSWERED by the fake (no staged copy exists anywhere in the tests, sparse
# or dense): stat.py prints, for each requested path, its row from $FAKE/stat-answer.tsv in remote.py's do_stat
# format (path, kind, size, mtime_ns, atime_ns, ino), or remote.py's MISSING row. The answer rows are the stage
# receipt's recorded paths and staged.txt sizes; a test edits a row for a negative.
FAKE_SSH = tg.FAKE_SSH.replace(
    '  *" - fetch "*)',
    '  *" - stat "*)\n'
    '    cat > /dev/null\n'
    '    __PYEXE__ "$FAKE/stat.py" "$FAKE" ${cmd#* - stat } ;;\n'
    '  *" - fetch "*)', 1)
FAKE_STAT = r"""import os, sys
fake, paths = sys.argv[1], sys.argv[2:]
rows = {}
for ln in open(os.path.join(fake, "stat-answer.tsv")).read().splitlines():
    rows[ln.split("\t")[0]] = ln
for p in paths:
    p = p.replace(fake + "/pscratch", "/pscratch/sd/j/josephrb")
    print(rows.get(p, "%s\tMISSING\t-\t-\t-\t-" % p))
"""
assert FAKE_SSH != tg.FAKE_SSH
FAKE_SACCT = r"""#!/bin/bash
echo "$*" >> "$FAKE/sacct-args.log"
for a in "$@"; do [ "$prev" = -j ] && jid=$a; prev=$a; done
case "$*" in
  *"-o JobID,JobName,State,ExitCode,Start,End,Elapsed"*) cat "$FAKE/state/$jid.steps" 2>/dev/null ;;
  *) if [ -n "$jid" ]; then cat "$FAKE/state/$jid" 2>/dev/null; else cat "$FAKE/sacct.txt" 2>/dev/null; fi ;;
esac
case "$*" in *"-S 2026-11-24T00:00:00 "*) cat "$FAKE/sacct-old.txt" 2>/dev/null ;; esac
exit 0
"""
# The fake sbatch: --test-only answers; a submit runs the job's units instantly (a .done PASS, an npz and a root per
# unit, as the bound job writes them, plus SHA256SUMS-<jid>), records the job's sacct row (GPU_ROW or CPU_ROW with the
# id and name substituted) and its steps, and prints the next id. FAKE_SUBMIT_FAIL_AT=k fails the k-th submit.
FAKE_SBATCH = r"""#!/bin/bash
for f in "$@"; do :; done
if [ "$1" = --test-only ]; then
  t=$(cat)
  if [ -n "${FAKE_PREMIUM_REFUSE:-}" ] && printf '%s\n' "$t" | grep -qx '#SBATCH -q premium'; then
    echo "sbatch: error: Invalid qos specification" >&2; exit 1
  fi
  echo "sbatch: Job 4999 to start at 2026-12-05T03:00:00 using 128 processors on nodes nid001 in partition gpu_ss11" >&2
  exit 0
fi
n=$(cat "$FAKE/nsubmit" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$FAKE/nsubmit"
[ "${FAKE_SUBMIT_FAIL_AT:-0}" = "$n" ] && { echo "sbatch: error: Batch job submission failed" >&2; exit 1; }
jid=$((70000 + n))
__PYEXE__ - "$FAKE" "$f" "$jid" <<'PY'
import hashlib, json, os, re, sys
fake, f, jid = sys.argv[1:]
text = open(f).read()
name = re.search(r"^#SBATCH -J (\S+)$", text, re.M).group(1)
out = re.findall(r"--out (\S+) ", text)[0].replace("/pscratch/sd/j/josephrb", fake + "/pscratch")
units = re.findall(r"--unit (\S+)", text)
rows = []
for u in units:
    for e, b in (("done", json.dumps({"unit": u, "verdict": os.environ.get("FAKE_VERDICT", "PASS"), "job": jid})),
                 ("npz", "npz " + u), ("root", "root " + u)):
        b = b.encode()
        open(os.path.join(out, u + "." + e), "xb").write(b)
        rows.append("%s  %s.%s\n" % (hashlib.sha256(b).hexdigest(), u, e))
open(os.path.join(out, "SHA256SUMS-" + jid), "x").write("".join(rows))
row = open(os.path.join(fake, "row-template")).read().strip().split("|")
row[0], row[1] = jid, name
if "#SBATCH -q premium\n" in text:   # INVENTED: no recorded gpu_premium row exists; the real one is pinned when seen
    row[5] = "gpu_premium"
for k, i in (("FAKE_QOS", 5), ("FAKE_JOBSTATE", 2)):
    if os.environ.get(k):
        row[i] = os.environ[k]
open(os.path.join(fake, "state", jid), "w").write("|".join(row) + "\n")
steps = open(os.path.join(fake, "steps-template")).read().format(j=jid)
open(os.path.join(fake, "state", jid + ".steps"), "w").write(steps)
PY
echo "$jid"
"""


@unittest.skipUnless(tg.REPO, "needs the repository layout")
class BulkDriver(unittest.TestCase):
    PKG_FILES = ("ibucov_f_decide.py", "ibucov_f_jobs.py", "ibucov_f_remote.py", "config.json", "ibucov_f_unit.py")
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
        for n, t in (("ssh", FAKE_SSH), ("sacct", FAKE_SACCT), ("squeue", tg.FAKE_SQUEUE), ("sbatch", FAKE_SBATCH),
                     ("ssh-keygen", tg.FAKE_KEYGEN), ("sha256sum", tg.FAKE_SHA256SUM)):
            (self.fake / "bin" / n).write_text(t.replace("__PYEXE__", sys.executable))
            (self.fake / "bin" / n).chmod(0o755)
        subprocess.run(["git", "clone", "-q", str(self.repo), str(ns / "deploy")], check=True)
        self.set_deploy()
        (self.fake / "stat.py").write_text(FAKE_STAT)
        self.stat_rows = {p: "%s\tfile\t%d\t1764680000000000000\t1764680000000000000\t%d" % (p, s if s is not None else 4096, i)
                          for i, (p, s) in enumerate(bulk.staged_rows((PKG / STAGE_REL / "staged.txt").read_bytes(),
                                                                      (PKG / STAGE_REL / "remap.txt").read_bytes()), 1)}
        self.write_stat()
        (self.fake / "row-template").write_text(GPU_ROW + "\n")
        (self.fake / "steps-template").write_text(STEPS_OVERLAP)
        self.log = root / "log.txt"
        self.log.write_text(tg.PILOT)

    def tearDown(self):
        self.td.cleanup()

    def write_stat(self):
        (self.fake / "stat-answer.tsv").write_text("".join(r + "\n" for r in self.stat_rows.values()))

    def commit(self):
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

    def run_d(self, mode, out, route="gpu", env_extra=None):
        env = dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake),
                   PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]), **(env_extra or {}))
        if route is not None:
            env["IBUCOVF_ROUTE"] = route
        if mode == "fetch-smoke":
            env.setdefault("IBUCOVF_SMOKE_SUBMIT_DIR", str(self.root / "o-smoke"))
        if mode == "fetch-bulk" and route == "gpu":
            env.setdefault("IBUCOVF_SMOKE_DIR", str(self.root / "o-fsmoke"))
        r = subprocess.run(["/bin/bash", str(self.d / "ibucovf_bulk_connect.sh"), mode, str(self.root / out), self.M],
                           env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def smoke_pass(self):
        rc, out = self.run_d("smoke", "o-smoke")
        self.assertEqual(rc, 0, out)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        return str(self.root / "o-fsmoke")

    def test_gpu_end_to_end(self):
        rc, out = self.run_d("smoke", "o-smoke")
        self.assertEqual(rc, 0, out)
        pairs = [ln for ln in out.splitlines() if re.fullmatch(r"\d+ ibucovf_\S+", ln)]
        self.assertEqual(pairs, ["70001 ibucovf_gpu_smoke"])
        self.assertEqual((self.root / "o-smoke/exempt-pairs.txt").read_text(), "70001 ibucovf_gpu_smoke\n")
        self.assertIn("70001 900 ibucovf_gpu_smoke\n", self.log.read_text())
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.root / "o-fsmoke/smoke-verdict.txt").read_text(), "SMOKE PASS 70001\n")
        rc, out = self.run_d("bulk", "o-bulk", env_extra={"IBUCOVF_SMOKE_DIR": str(self.root / "o-fsmoke")})
        self.assertEqual(rc, 0, out)
        pairs = [ln for ln in out.splitlines() if re.fullmatch(r"\d+ ibucovf_\S+", ln)]
        self.assertEqual(pairs, ["7000%d ibucovf_gpu_bulk_%d" % (i + 1, i) for i in range(1, 5)])
        self.assertEqual((self.root / "o-bulk/exempt-pairs.txt").read_text().splitlines(), pairs)
        plan = json.loads((self.d / "bulk-plan-gpu.json").read_text())
        for i, j in enumerate(plan["jobs"], 2):
            self.assertIn("700%02d %d %s\n" % (i, j["limit_s"], j["name"]), self.log.read_text())
        rc, out = self.run_d("fetch-bulk", "o-fbulk")
        self.assertEqual(rc, 0, out)
        self.assertIn("merged 1132 units, 3396 files", out)
        b = json.loads((self.root / "o-fbulk/bound.json").read_text())
        self.assertEqual(b, {"jobs": ["70002", "70003", "70004", "70005"], "deploy_head": self.M})
        self.assertEqual(len((self.root / "o-fbulk/x/units/SHA256SUMS").read_text().splitlines()), 3396)

    def test_cpu_bulk_and_fetch(self):
        (self.fake / "row-template").write_text(CPU_ROW + "\n")
        rc, out = self.run_d("bulk", "o-bulk", route="cpu")
        self.assertEqual(rc, 0, out)
        self.assertEqual([ln for ln in out.splitlines() if re.fullmatch(r"\d+ ibucovf_\S+", ln)],
                         ["70001 ibucovf_bulk_1", "70002 ibucovf_bulk_2"])
        self.assertIn("#SBATCH -A m3246\n", (self.root / "o-bulk/ibucovf_bulk_1.sbatch").read_text())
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
                       ("SHA256SUMS", lambda t: t + "0" * 64 + "  ./x\n"),
                       ("staged-check.txt", lambda t: t.replace("GO:", "NO:"))):
            old = (st / f).read_text()
            (st / f).write_text(mut(old))
            self.commit()
            rc, out = self.run_d("smoke", "o-%s" % f)
            self.assertEqual(rc, 3, (f, out))
            self.assertFalse((self.root / ("o-%s" % f)).exists())
            (st / f).write_text(old)
            self.commit()
        self.set_deploy()
        self.assertEqual(self.run_d("smoke", "o-ok")[0], 0)

    def test_bulk_needs_a_passing_smoke(self):
        rc, out = self.run_d("bulk", "o1")
        self.assertEqual(rc, 3, out)                     # no smoke logged
        sdir = self.smoke_pass()
        rc, out = self.run_d("bulk", "o2")
        self.assertEqual(rc, 3, out)                     # no IBUCOVF_SMOKE_DIR
        self.assertIn("IBUCOVF_SMOKE_DIR", out)
        bad = self.root / "bad-smoke"
        bad.mkdir()
        (bad / "smoke-verdict.txt").write_text("SMOKE PASS 1\n")
        rc, out = self.run_d("bulk", "o3", env_extra={"IBUCOVF_SMOKE_DIR": str(bad)})
        self.assertEqual(rc, 3, out)
        self.assertIn("no passing smoke", out)
        self.assertEqual(self.run_d("bulk", "o4", env_extra={"IBUCOVF_SMOKE_DIR": sdir})[0], 0)

    def test_serial_steps_stop(self):
        (self.fake / "steps-template").write_text(STEPS_SERIAL)
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 7, out)
        self.assertIn("STOP: the smoke's lanes ran serially; no bulk", out)
        self.assertFalse((self.root / "o-fsmoke/smoke-verdict.txt").exists())

    def test_smoke_unit_not_pass(self):
        rc, out = self.run_d("smoke", "o-smoke", env_extra={"FAKE_VERDICT": "FAIL"})
        self.assertEqual(rc, 0, out)
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 7, out)
        self.assertIn("is not its own PASS", out)

    def test_wrong_qos_refuses(self):
        for i, (qos, mode) in enumerate((("gpu_debug", "fetch-smoke"), ("regular_1", "fetch-smoke"),
                                         ("regular", "fetch-smoke"))):
            self.setUp_again()
            self.assertEqual(self.run_d("smoke", "o-s%d" % i, env_extra={"FAKE_QOS": qos})[0], 0)
            rc, out = self.run_d(mode, "o-f%d" % i, env_extra={"IBUCOVF_SMOKE_SUBMIT_DIR": str(self.root / ("o-s%d" % i))})
            self.assertEqual(rc, 5, (qos, out))
            self.assertIn("QOS gpu_regular", out)
        # fetch-bulk on the gpu route: one bulk row with the cpu QOS regular_1 (one field off the recorded row)
        self.setUp_again()
        sdir = self.smoke_pass()
        self.assertEqual(self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})[0], 0)
        st = self.fake / "state" / "70003"
        st.write_text(row_for(GPU_ROW, "70003", "ibucovf_gpu_bulk_2", qos="regular_1") + "\n")
        rc, out = self.run_d("fetch-bulk", "o-fb")
        self.assertEqual(rc, 5, out)
        st.write_text(row_for(GPU_ROW, "70003", "ibucovf_gpu_bulk_2", state="TIMEOUT", code="0:15") + "\n")
        self.assertEqual(self.run_d("fetch-bulk", "o-fb2")[0], 5)

    def setUp_again(self):
        self.tearDown()
        self.setUp()

    def test_plan_sha_mismatch(self):
        p = self.d / "bulk-plan-gpu.json"
        rendered = (self.d / "ibucovf_bulk_connect.sh").read_text()
        p.write_text(p.read_text().replace('"limit": "10:58:00"', '"limit": "10:59:00"', 1))
        subprocess.run([*self.g, "add", "-A"], check=True)
        subprocess.run([*self.g, "commit", "-qm", "tamper"], check=True)
        subprocess.run([*self.g, "fetch", "-q", "origin"], check=True)
        self.M = subprocess.run([*self.g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual((self.d / "ibucovf_bulk_connect.sh").read_text(), rendered)   # the driver kept its pin
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 3, out)
        self.assertIn("bulk-plan-gpu.json is not", out)

    def test_out_bulk_existing_refuses(self):
        sdir = self.smoke_pass()
        (self.fake / "pscratch/ibucov-f-run2/out-bulk").mkdir()
        n = self.log.read_text()
        rc, out = self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})
        self.assertEqual(rc, 6, out)
        self.assertEqual(self.log.read_text(), n)
        self.assertFalse((self.root / "o-b/exempt-pairs.txt").exists())

    def test_partial_submit_failure(self):
        sdir = self.smoke_pass()                         # submit 1 is the smoke; bulk jobs are submits 2..5
        rc, out = self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir, "FAKE_SUBMIT_FAIL_AT": "4"})
        self.assertEqual(rc, 6, out)
        self.assertIn("submitting ibucovf_gpu_bulk_3 failed", out)
        self.assertEqual((self.root / "o-b/exempt-pairs.txt").read_text().splitlines(),
                         ["70002 ibucovf_gpu_bulk_1", "70003 ibucovf_gpu_bulk_2"])
        self.assertEqual(len([ln for ln in self.log.read_text().splitlines() if "_bulk_" in ln]), 2)
        rc, out = self.run_d("bulk", "o-b2", env_extra={"IBUCOVF_SMOKE_DIR": sdir})
        self.assertEqual(rc, 5, out)                     # no second bulk: the logged ones stand

    def test_smoke_is_one_shot(self):
        self.smoke_pass()
        rc, out = self.run_d("smoke", "o-again")
        self.assertEqual(rc, 5, out)
        self.assertIn("a smoke job exists already", out)

    def test_staged_copy_negatives(self):
        rows = bulk.staged_rows((PKG / STAGE_REL / "staged.txt").read_bytes(),
                                (PKG / STAGE_REL / "remap.txt").read_bytes())
        p3, s3 = rows[3]
        pm = rows[-1][0]                                 # the re-pathed map (no recorded size)
        good = dict(self.stat_rows)
        for i, (p, row) in enumerate(((p3, "%s\tfile\t%d\t1\t1\t1" % (p3, s3 - 1)),     # wrong size
                                      (p3, None),                                         # missing
                                      (p3, "%s\tlink\t%d\t1\t1\t1" % (p3, s3)),        # a symlink
                                      (p3, "%s\tother\t%d\t1\t1\t1" % (p3, s3)),       # a directory or other kind
                                      (pm, "%s\tfile\t0\t1\t1\t1" % pm),              # an empty map
                                      (pm, "%s\tlink\t4096\t1\t1\t1" % pm))):         # the map a symlink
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
            self.assertFalse((self.fake / "state").exists() and any((self.fake / "state").iterdir()))
        self.stat_rows = good
        self.write_stat()
        self.assertEqual(self.run_d("smoke", "o-ok")[0], 0)

    def test_gate_refuses_over_cap(self):
        # 100 GPU node-h already held by logged, unfinished GPU-family jobs (log rows only; sacct shows none)
        with open(self.log, "a") as f:
            f.write("60000001 360000 ibucovf_gpu_old\n")
        rc, out = self.run_d("smoke", "o")
        self.assertEqual(rc, 5, out)
        self.assertIn("the GPU gate", out)

    def test_premium_path_end_to_end(self):   # the director's premium ruling: accepted probe -> premium bulk
        rc, out = self.run_d("smoke", "o-smoke")
        self.assertEqual(rc, 0, out)
        self.assertIn("QOS path: premium", out)
        self.assertEqual((self.root / "o-smoke/qos-path.txt").read_text(), "premium\n")
        self.assertIn("#SBATCH -q premium\n", (self.root / "o-smoke/premium-test.sbatch").read_text())
        self.assertIn("#SBATCH -q regular\n", (self.root / "o-smoke/ibucovf_gpu_smoke.sbatch").read_text())
        sdir = self.smoke_pass_from_smoke()
        self.assertEqual((Path(sdir) / "qos-path.txt").read_text(), "premium\n")
        rc, out = self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})
        self.assertEqual(rc, 0, out)
        plan = json.loads((self.d / "bulk-plan-gpu.json").read_text())
        held = sum(j["limit_s"] for j in plan["jobs"])
        self.assertIn("the bulk's limits charged at the premium factor: %d s" % (2 * held), out)
        for j in plan["jobs"]:
            t = (self.root / "o-b" / ("%s.sbatch" % j["name"])).read_text()
            self.assertEqual(t.count("#SBATCH -q premium\n"), 1)
            self.assertNotIn("#SBATCH -q regular", t)
        self.assertIn("qos-path premium\n", (self.root / "o-b/code.txt").read_text())
        rc, out = self.run_d("fetch-bulk", "o-fb")
        self.assertEqual(rc, 0, out)
        self.assertIn("merged 1132 units", out)

    def smoke_pass_from_smoke(self):
        rc, out = self.run_d("fetch-smoke", "o-fsmoke")
        self.assertEqual(rc, 0, out)
        return str(self.root / "o-fsmoke")

    def test_premium_refused_means_regular(self):
        rc, out = self.run_d("smoke", "o-smoke", env_extra={"FAKE_PREMIUM_REFUSE": "1"})
        self.assertEqual(rc, 0, out)
        self.assertIn("QOS path: regular", out)
        self.assertEqual((self.root / "o-smoke/qos-path.txt").read_text(), "regular\n")
        sdir = self.smoke_pass_from_smoke()
        rc, out = self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})
        self.assertEqual(rc, 0, out)
        plan = json.loads((self.d / "bulk-plan-gpu.json").read_text())
        self.assertIn("the bulk's limits charged at the regular factor: %d s" % sum(j["limit_s"] for j in plan["jobs"]), out)
        self.assertIn("#SBATCH -q regular\n", (self.root / "o-b/ibucovf_gpu_bulk_1.sbatch").read_text())
        rc, out = self.run_d("fetch-bulk", "o-fb")
        self.assertEqual(rc, 0, out)

    def test_qos_pin_fails_closed(self):
        for refuse, qos in ((False, "gpu_regular"), (True, "gpu_premium"), (False, "premium")):
            self.setUp_again()
            env = {"FAKE_PREMIUM_REFUSE": "1"} if refuse else {}
            self.assertEqual(self.run_d("smoke", "o-smoke", env_extra=env)[0], 0)
            sdir = self.smoke_pass_from_smoke()
            self.assertEqual(self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})[0], 0)
            st = self.fake / "state" / "70003"
            st.write_text(row_for(GPU_ROW, "70003", "ibucovf_gpu_bulk_2", qos=qos) + "\n")   # one field off
            rc, out = self.run_d("fetch-bulk", "o-fb")
            self.assertEqual(rc, 5, (refuse, qos, out))

    def test_qos_path_missing_or_garbage(self):
        sdir = Path(self.smoke_pass())
        qp = sdir / "qos-path.txt"
        good = qp.read_text()
        for bad in (None, "", "premium", "Premium\n", "premium\n\n", "standard\n"):
            if qp.exists():
                qp.chmod(0o644)
            if bad is None:
                qp.unlink()
            else:
                qp.write_text(bad)
            for mode in ("bulk", "fetch-bulk"):
                rc, out = self.run_d(mode, "o-%s-%r" % (mode, bad), env_extra={"IBUCOVF_SMOKE_DIR": str(sdir)})
                self.assertEqual(rc, 3, (mode, bad, out))
        qp.write_text(good)
        self.assertEqual(self.run_d("bulk", "o-ok", env_extra={"IBUCOVF_SMOKE_DIR": str(sdir)})[0], 0)

    def test_fetch_smoke_needs_the_smoke_out(self):
        self.assertEqual(self.run_d("smoke", "o-smoke")[0], 0)
        for env in ({"IBUCOVF_SMOKE_SUBMIT_DIR": ""}, {"IBUCOVF_SMOKE_SUBMIT_DIR": str(self.root / "nowhere")}):
            rc, out = self.run_d("fetch-smoke", "o-f", env_extra=env)
            self.assertEqual(rc, 3, out)
        (self.root / "o-smoke/exempt-pairs.txt").write_text("1 ibucovf_gpu_smoke\n")
        rc, out = self.run_d("fetch-smoke", "o-f2")
        self.assertEqual(rc, 3, out)
        self.assertIn("exempt-pairs.txt is not", out)

    def test_premium_charge_against_the_cap(self):
        with open(self.log, "a") as f:            # 30 h of GPU limit already held: regular 73.8 fits, premium 117.5 not
            f.write("60000001 108000 ibucovf_gpu_old\n")
        for refuse, rc_want in ((True, 0), (False, 5)):
            self.setUp_again()
            with open(self.log, "a") as f:
                f.write("60000001 108000 ibucovf_gpu_old\n")
            env = {"FAKE_PREMIUM_REFUSE": "1"} if refuse else {}
            self.assertEqual(self.run_d("smoke", "o-smoke", env_extra=env)[0], 0)
            sdir = self.smoke_pass_from_smoke()
            rc, out = self.run_d("bulk", "o-b", env_extra={"IBUCOVF_SMOKE_DIR": sdir})
            self.assertEqual(rc, rc_want, (refuse, out))
            if rc_want:
                self.assertIn("the GPU gate", out)

    def test_check_only(self):
        rc, out = self.run_d("smoke", "o", env_extra={})
        self.assertEqual(rc, 0, out)
        env = {"IBUCOVF_ROUTE": "gpu", "IBUCOVF_SMOKE_SUBMIT_DIR": str(self.root / "o")}
        r = subprocess.run(["/bin/bash", str(self.d / "ibucovf_bulk_connect.sh"), "fetch-smoke", str(self.root / "o2"),
                            self.M, "--check-only"],
                           env=dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake),
                                    PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]), **env), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse((self.root / "o2").exists())


if __name__ == "__main__":
    unittest.main()
