#!/usr/bin/env python3
"""Tests for readout_refree.py. Each runs the real script as a subprocess and asserts its exit code and stdout.

The director's rule (2026-12-11): the parser exits non-zero if any run.json lacks a field, or if there are not
exactly 8 RUN records, and it never prints a partial table. Every failing case here asserts rc 2 AND an empty
stdout. The last test runs the script on the two committed fetch OUTs.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "readout_refree.py"
REPO = HERE.parents[6]
ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
REFREE_OUT = f"{ENS}/refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out"
PILOT_C_OUT = f"{ENS}/pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out"
REFREE_SHA = "04c918f96048f4eb2aa00206db295c96618ac0aa95a0eae01f5a79bd233dd5b8"
PILOT_C_SHA = "fdfef4ea4f4ae74ea75781213b1335b0853817a31d68221abafd1d997f7546f1"

FIELDS = ("seconds_unfold", "seconds_producer", "seconds_write_column", "seconds_write_union", "peak_rss_kib",
          "writer", "definition", "mode", "stem", "dtype", "slurm_job", "slurm_step", "verdict", "data_classes")


def record(job, step, **over):
    rec = {"writer": "s5p_numerics", "definition": "139", "mode": "reference-free", "stem": "data_b51_j151",
           "dtype": "float32", "slurm_job": job, "slurm_step": str(step), "verdict": "PASS",
           "data_classes": ["C_stat set A"], "seconds_unfold": 700.5, "seconds_producer": 718.25,
           "seconds_write_column": 0.3, "seconds_write_union": 0.005, "peak_rss_kib": 24000000, "controls": {}}
    rec.update(over)
    return rec


def fixture(attempts=("r1", "r2", "r3", "r4"), jobs=("100", "200"), edit=None, extra_files=(), sacct_edit=None,
            corrupt=None):
    """A fetch s.out in the fetch's own framing: header, the file's bytes, then the echoed newline."""
    pw = "/pscratch/x/pw"
    runs = {}
    for pas, job in zip(("main", "repeat"), jobs):
        for step, att in enumerate(attempts):
            runs[(pas, att)] = record(job, step)
    # The sacct rows come from the unedited records, as the scheduler would print them.
    rows = ["JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"]
    for (pas, att), rec in runs.items():
        rows.append(f"{rec['slurm_job']}.{rec['slurm_step']}|{att}|COMPLETED|0:0|s|e|770|n|24100000K|cpu=32")
    if edit:
        edit(runs)
    if sacct_edit:
        rows = sacct_edit(rows)
    out = [f"host=h start=t", f"main job {jobs[0]}", f"repeat job {jobs[1]}", "== sacct x", *rows]
    body_parts = []
    files = [(f"{pw}/{pas}/{att}/run.json", (json.dumps(rec, indent=1) + "\n").encode())
             for (pas, att), rec in runs.items()] + list(extra_files)
    text = "\n".join(out).encode() + b"\n"
    for path, data in files:
        sha = hashlib.sha256(data).hexdigest()
        if corrupt == path:
            data = data.replace(b"700.5", b"700.6")
        body_parts.append(f"== FILE {path} sha256={sha} bytes={len(data)}\n".encode() + data + b"\n")
    return text + b"".join(body_parts) + b"== MANIFEST\nend rc=0\n"


def pilot_fixture(**kw):
    def as_pilot(runs):
        for rec in runs.values():
            rec.update(definition="135", mode="reproduction", stem="data_b1_j101")
        if kw.get("edit"):
            kw["edit"](runs)
    return fixture(attempts=("m1-float32", "m2-float32"), jobs=("300", "400"), edit=as_pilot)


class Readout(unittest.TestCase):
    def run_on(self, refree, pilot=None):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp) / "refree.out"
            p = Path(tmp) / "pilot.out"
            r.write_bytes(refree)
            p.write_bytes(pilot if pilot is not None else pilot_fixture())
            proc = subprocess.run([sys.executable, "-I", str(SCRIPT), str(r), str(p)], capture_output=True,
                                  text=True, timeout=60)
        return proc

    def assert_refused(self, proc, why):
        self.assertEqual(proc.returncode, 2, f"{why}: rc {proc.returncode}, stderr {proc.stderr!r}")
        self.assertEqual(proc.stdout, "", f"{why}: printed a partial table")
        self.assertIn("readout_refree: FAIL", proc.stderr, why)

    def test_good_fixture_prints_the_whole_table(self):
        proc = self.run_on(fixture())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [line for line in proc.stdout.splitlines() if line.startswith(("main|", "repeat|"))]
        self.assertEqual(len(rows), 8)
        self.assertTrue(proc.stdout.endswith("READOUT COMPLETE\n"))
        self.assertIn("main|r1|s5p_numerics|139|reference-free|C_stat set A|data_b51_j151|float32|700.500|718.250|"
                      "0.3000|0.0050|24000000|770|24100000", proc.stdout)

    def test_every_missing_field_is_refused(self):
        for field in FIELDS:
            for key in (("main", "r1"), ("repeat", "r4")):
                def drop(runs, field=field, key=key):
                    del runs[key][field]
                with self.subTest(field=field, key=key):
                    self.assert_refused(self.run_on(fixture(edit=drop)), f"missing {field} in {key}")

    def test_missing_field_in_pilot_c_is_refused(self):
        def drop(runs):
            del runs[("repeat", "m1-float32")]["seconds_unfold"]
        self.assert_refused(self.run_on(fixture(), pilot_fixture(edit=drop)), "pilot-c missing field")

    def test_seven_records_are_refused(self):
        def drop(runs):
            del runs[("repeat", "r3")]
        self.assert_refused(self.run_on(fixture(edit=drop)), "7 RUN records")

    def test_nine_records_are_refused(self):
        extra = [("/pscratch/x/pw/main/r5/run.json", (json.dumps(record("100", 9)) + "\n").encode())]
        self.assert_refused(self.run_on(fixture(extra_files=extra)), "9 RUN records")

    def test_three_attempts_per_pass_are_refused(self):
        self.assert_refused(self.run_on(fixture(attempts=("r1", "r2", "r3"))), "6 RUN records")

    def test_duplicate_record_is_refused(self):
        dup = [("/pscratch/x/pw/main/r1/run.json", (json.dumps(record("100", 0)) + "\n").encode())]
        self.assert_refused(self.run_on(fixture(extra_files=dup)), "duplicate RUN record")

    def test_body_not_matching_its_header_is_refused(self):
        self.assert_refused(self.run_on(fixture(corrupt="/pscratch/x/pw/main/r2/run.json")), "sha mismatch")

    def test_bad_values_are_refused(self):
        for field, value in (("seconds_unfold", "700"), ("seconds_unfold", True), ("seconds_unfold", None),
                             ("peak_rss_kib", -1), ("writer", ""), ("data_classes", []), ("verdict", "FAIL")):
            def bad(runs, field=field, value=value):
                runs[("main", "r2")][field] = value
            with self.subTest(field=field, value=value):
                self.assert_refused(self.run_on(fixture(edit=bad)), f"{field}={value!r}")

    def test_nan_is_refused(self):
        data = fixture().replace(b'"seconds_unfold": 700.5', b'"seconds_unfold": NaN', 1)
        # Re-hash nothing: the body no longer matches its header, and a NaN with a matching header is tested below.
        self.assert_refused(self.run_on(data), "NaN with stale header")

        def nan(runs):
            runs[("main", "r3")]["seconds_unfold"] = float("nan")
        self.assert_refused(self.run_on(fixture(edit=nan)), "NaN")

    def test_sacct_step_missing_or_not_completed_is_refused(self):
        cases = {
            "missing": lambda rows: [r for r in rows if not r.startswith("100.2|")],
            "failed": lambda rows: [r.replace("COMPLETED|0:0", "FAILED|1:0") if r.startswith("200.1|") else r
                                    for r in rows],
            "renamed": lambda rows: [r.replace("|r1|", "|r9|") if r.startswith("100.0|") else r for r in rows],
            "maxrss": lambda rows: [r.replace("24100000K", "") if r.startswith("200.3|") else r for r in rows],
        }
        for name, edit in cases.items():
            with self.subTest(name=name):
                self.assert_refused(self.run_on(fixture(sacct_edit=edit)), f"sacct {name}")

    def test_record_in_the_wrong_job_is_refused(self):
        def move(runs):
            runs[("repeat", "r2")]["slurm_job"] = "100"
        self.assert_refused(self.run_on(fixture(edit=move)), "record names the other pass's job")

    def test_committed_fetch_outs(self):
        r, p = REPO / REFREE_OUT, REPO / PILOT_C_OUT
        self.assertEqual(hashlib.sha256(r.read_bytes()).hexdigest(), REFREE_SHA)
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), PILOT_C_SHA)
        proc = subprocess.run([sys.executable, "-I", str(SCRIPT), REFREE_OUT, PILOT_C_OUT], cwd=REPO,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [line for line in proc.stdout.splitlines() if line.startswith(("main|", "repeat|"))]
        self.assertEqual(len(rows), 8)
        # Values checked against the s.out by a separate parse, not by this script: main r1's run.json and sacct row.
        self.assertIn("main|r1|s5p_numerics|139|reproduction|central (CV) result|data_b-_j-|float32|684.078|", proc.stdout)
        self.assertIn("|17327628|755|17255564", proc.stdout)


if __name__ == "__main__":
    unittest.main()
