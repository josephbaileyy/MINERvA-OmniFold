"""Tests for v2_f2d_driver: the phase order, the commit gate between phases, the chained sha256s, records written
once, and a score phase that prints no value. On a tiny temporary git repository."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_driver as dr  # noqa: E402  (first, so the module under test is the one beside these tests)
import v2_f2d_gate as vg  # noqa: E402


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args],
                          check=True, capture_output=True, text=True).stdout


class Phases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = (Path(self.tmp.name) / "r").resolve()
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "README").write_text("x\n")
        git(self.repo, "add", "README")
        git(self.repo, "commit", "-q", "-m", "init")
        self.rc = self.repo / "receipts"
        self.printed = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_phase(self, phase, result=None, body=None):
        seen = {}

        def default(g):
            seen["gate"] = g
            return result if result is not None else {"phase": phase}
        out = dr.run_phase(self.repo, self.rc, phase, body or default, out=self.printed.append)
        return out, seen.get("gate")

    def commit(self, *phases, msg="records"):
        git(self.repo, "add", *[str(dr.record_path(self.rc, p).relative_to(self.repo)) for p in phases])
        git(self.repo, "commit", "-q", "-m", msg)

    def record(self, phase):
        return json.loads(dr.record_path(self.rc, phase).read_text())

    def test_the_order_with_commits(self):
        s, g = self.run_phase("support", {"K": {"C16": 16}})
        self.assertIsNone(g)
        self.commit("support")
        p, g = self.run_phase("prepare")
        self.assertEqual(g["sha256"], s["sha256"])
        self.assertEqual(g["head"], git(self.repo, "rev-parse", "HEAD").strip())
        self.assertEqual(self.record("prepare")["previous"], g)
        self.commit("prepare")
        c, g = self.run_phase("score", {"verdict": "PASS-SECRET-VALUE", "p": 0.123456})
        self.assertEqual(g["sha256"], p["sha256"])
        self.assertEqual(self.record("score")["result"]["p"], 0.123456)

    def test_a_phase_before_its_predecessor_is_committed_is_refused(self):
        with self.assertRaises(dr.DriverRefusal):
            self.run_phase("prepare")                         # no support record at all
        self.run_phase("support")
        with self.assertRaises(vg.GateRefusal):
            self.run_phase("prepare")                         # written, not committed
        self.assertFalse(dr.record_path(self.rc, "prepare").exists())
        self.commit("support")
        self.run_phase("prepare")
        with self.assertRaises(vg.GateRefusal):
            self.run_phase("score")

    def test_a_dirty_tree_is_refused(self):
        self.run_phase("support")
        self.commit("support")
        (self.repo / "stray.txt").write_text("x")
        with self.assertRaises(vg.GateRefusal):
            self.run_phase("prepare")

    def test_a_changed_support_record_is_refused_at_score(self):
        self.run_phase("support")
        self.commit("support")
        self.run_phase("prepare")
        self.commit("prepare")
        sp = dr.record_path(self.rc, "support")
        sp.write_text(sp.read_text().replace('"status": "PASS"', '"status": "PASS", "x": 1'))
        self.commit("support", msg="edited support")
        with self.assertRaises(vg.GateRefusal):
            self.run_phase("score")

    def test_a_prepare_record_citing_another_path_is_refused(self):
        self.run_phase("support")
        self.commit("support")
        self.run_phase("prepare")
        pp = dr.record_path(self.rc, "prepare")
        rec = json.loads(pp.read_text())
        rec["previous"]["path"] = "elsewhere/support.json"
        pp.write_text(json.dumps(rec))
        self.commit("prepare")
        with self.assertRaises(dr.DriverRefusal):
            self.run_phase("score")

    def test_a_previous_record_not_pass_or_not_its_phase_is_refused(self):
        self.rc.mkdir()
        for rec in ({"schema": dr.SCHEMA, "phase": "support", "status": "STOP"},
                    {"schema": dr.SCHEMA, "phase": "prepare", "status": "PASS"},
                    {"schema": "other", "phase": "support", "status": "PASS"}, ["not", "a", "dict"]):
            with self.subTest(rec=rec):
                dr.record_path(self.rc, "support").write_text(json.dumps(rec))
                self.commit("support")
                with self.assertRaises(dr.DriverRefusal):
                    self.run_phase("prepare")
        dr.record_path(self.rc, "support").write_text("{not json")
        self.commit("support")
        with self.assertRaises(dr.DriverRefusal):
            self.run_phase("prepare")

    def test_records_are_written_once(self):
        self.run_phase("support")
        with self.assertRaises(dr.DriverRefusal):
            self.run_phase("support")

    def test_a_failing_body_writes_nothing(self):
        def stop(g):
            raise RuntimeError("STOP: control 3")
        with self.assertRaises(RuntimeError):
            self.run_phase("support", body=stop)
        for bad in (lambda g: ["not a dict"], lambda g: {"x": float("nan")}):
            with self.assertRaises((dr.DriverRefusal, ValueError)):
                self.run_phase("support", body=bad)
        self.assertFalse(self.rc.exists() and any(self.rc.iterdir()))
        self.assertEqual(self.printed, [])

    def test_score_prints_no_value(self):
        self.run_phase("support")
        self.commit("support")
        self.run_phase("prepare")
        self.commit("prepare")
        out, _ = self.run_phase("score", {"verdict": "PASS-SECRET-VALUE", "p": 0.123456})
        text = "\n".join(self.printed)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("0.123456", text)
        self.assertIn(out["sha256"], self.printed[-1])

    def test_unknown_phase(self):
        with self.assertRaises(dr.DriverRefusal):
            dr.record_path(self.rc, "grade")


if __name__ == "__main__":
    unittest.main()
