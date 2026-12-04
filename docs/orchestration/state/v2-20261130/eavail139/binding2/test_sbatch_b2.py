#!/usr/bin/env python3
"""Executes the sbatch template's own supervisor loop (from `rc_all=0` to the end) with stub drivers, in bash.

Checks (reads b2-r1, M13 and M19): at most PAR drivers run at once; after a driver fails, no later endpoint is
launched; every launched driver's exit is reported; the job exits 11 on any failure, 0 otherwise.
"""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = (HERE / "eavail139_b2.sbatch.template").read_text()
LOOP = TEMPLATE[TEMPLATE.index("rc_all=0"):]


def run_loop(par, plan):
    """plan: {config: (seconds, rc)}. Returns (rc, stdout, the run log lines)."""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        log = td / "events.log"
        configs = " ".join(plan)
        stub = "run_one() {\n  case \"$1\" in\n"
        for cfg, (secs, rc) in plan.items():
            stub += (f"    {cfg}) echo \"start $1 $(date +%s.%N)\" >> {log}; sleep {secs}; "
                     f"echo \"end $1\" >> {log}; printf 'RESULT ok x  <%s>\\n' \"${{1%.json}}\" > {td}/driver-${{1%.json}}.log; "
                     f"exit {rc} ;;\n")
        stub += "  esac\n}\n"
        body = LOOP.replace("__PAR__", str(par)).replace("__CONFIGS__", configs).replace("__ROOT__", str(td))
        # the template defines run_one inside this region; the stub replaces exactly that block (and must find it)
        start = body.index("run_one() {")
        end = body.index("\n}\n", start) + 3
        script = "set -u\n" + body[:start] + stub + body[end:]
        p = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=120)
        events = log.read_text().splitlines() if log.exists() else []
        return p.returncode, p.stdout, events


def max_concurrent(events):
    live, peak = 0, 0
    for e in events:
        if e.startswith("start"):
            live += 1
            peak = max(peak, live)
        elif e.startswith("end"):
            live -= 1
    return peak


class TestSupervisor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # the supervisor needs bash >= 4 (arrays, ${!arr[@]}); macOS /bin/bash 3.2 cannot run it. Fail closed, never
        # skip: run this file on Linux (python:3.11-slim-bookworm has bash 5.2).
        v = subprocess.run(["bash", "-c", "echo ${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"], capture_output=True,
                           text=True).stdout.split()
        if not (len(v) == 2 and int(v[0]) >= 4):
            raise AssertionError(f"bash {'.'.join(v)} is older than 4; run this test under bash >= 4 (Linux)")

    def test_concurrency_never_exceeds_par(self):
        plan = {f"c{i}.json": (0.6, 0) for i in range(5)}
        rc, out, ev = run_loop(2, plan)
        self.assertEqual(rc, 0, out)
        self.assertLessEqual(max_concurrent(ev), 2)
        self.assertEqual(sum(e.startswith("start") for e in ev), 5)
        self.assertIn("all drivers done, exit 0", out)

    def test_a_failure_stops_further_launches(self):
        plan = {"c0.json": (0.2, 11), "c1.json": (1.0, 0), "c2.json": (0.2, 0), "c3.json": (0.2, 0)}
        rc, out, ev = run_loop(1, plan)
        self.assertEqual(rc, 11, out)
        started = [e.split()[1] for e in ev if e.startswith("start")]
        self.assertEqual(started, ["c0.json"])
        self.assertIn("not launched", out)
        self.assertIn("c0.json exit 11", out)

    def test_success_with_more_endpoints_than_par_exits_0(self):
        """G1: with PAR < N, every success must still report exit 0 (no double wait returning 127)."""
        plan = {f"c{i}.json": (0.3, 0) for i in range(4)}
        rc, out, ev = run_loop(1, plan)
        self.assertEqual(rc, 0, out)
        for i in range(4):
            self.assertIn(f"c{i}.json exit 0", out)

    def test_every_launched_exit_is_reported(self):
        plan = {"c0.json": (0.2, 0), "c1.json": (0.2, 0)}
        rc, out, ev = run_loop(2, plan)
        self.assertEqual(rc, 0, out)
        self.assertIn("c0.json exit 0", out)
        self.assertIn("c1.json exit 0", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
