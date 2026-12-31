#!/usr/bin/env python3
"""The rules .github/workflows/record-checks.yml has to keep (the director, 2026-12-24).

The merge tools read one check, `record-checks`, by that exact name. So a job that it doesn't depend on could fail
unnoticed, and so could a launch suite that neither half ran. These tests read the workflow as text (stdlib only) and
run the last job's own program, cut out of the file, on planted results.

    python3 docs/orchestration/test_record_checks_workflow.py
"""
import json
import os
import re
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/record-checks.yml"
LAST = "record-checks"
HALVES = ["launch-packages-1", "launch-packages-2"]


SUITES_STEP = """\
      - name: "launch packages: this half of every ACTIVE package's test suites (launch_suites.py --part)"
        id: suites
        if: ${{ !cancelled() }}
        run: python3 docs/orchestration/launch_suites.py --jobs 4 --part "${PART:?}" --outputs "${GITHUB_OUTPUT:?}"
"""
FOLDERS_STEP = """\
        run: python3 docs/orchestration/launch_suites.py --jobs 4 --folder nd-unfolding/joint139 --folder nd-unfolding/closure139 --folder nd-unfolding/larger_trees --folder nd-unfolding/stick_fit --folder nd-unfolding/loop_tests --folder nd-unfolding/w_first_fit --folder nd-unfolding/missed_event_2 --folder nd-unfolding/net_rounding --folder nd-unfolding/smooth_fits --folder nd-unfolding/smooth_rounding --folder docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/second-round/code-20261229

      - *clean-checkout
"""


def jobs(text):
    """{job name: its text}. Below `jobs:`, a line indented by two spaces or less is a job's name (quotes and a comment
    are fine), a comment or empty. Anything else is an error, so that a job in another spelling can't be missed."""
    out, name = {}, None
    for line in text.split("\njobs:\n", 1)[1].splitlines(keepends=True):
        if re.match(r" {0,2}[^ #\n]", line):
            m = re.fullmatch(r"""  (["']?)([A-Za-z0-9_-]+)\1:[ ]*(?:[ ]#.*)?\n?""", line)
            if not m or m[2] in out:
                raise ValueError(f"not the first line of a new job: {line!r}")
            name = m[2]
            out[name] = ""
        elif name:
            out[name] += line
    return out


def needs(job):
    return re.search(r"(?m)^    needs: \[(.*)\]$", job)[1].split(", ")


def program(job):
    return textwrap.dedent(re.search(r"(?s)<<'PY'\n(.*?)\n +PY\n", job)[1])


def planted(plan="a b c d", ran=("a c", "b d"), result="success", **changes):
    d = {j: {"result": "success", "outputs": {}} for j in ("records", "note", "ratchets", "code-folders")}
    for name, r in zip(HALVES, ran):
        d[name] = {"result": result, "outputs": {"plan": plan, "ran": r, "tests": "7"}}
    for name, value in changes.items():
        d[name.replace("_", "-")] = value
    return d


class Reader(unittest.TestCase):
    TEXT = "on: x\njobs:\n  # a comment\n  one:\n    a: b\n\n"

    def test_a_job_is_found_in_every_spelling(self):
        for line in ("  extra:\n", "  extra:   # new\n", '  "extra":\n', "  'extra':  # new\n", "  extra: \n"):
            with self.subTest(line=line):
                self.assertEqual(jobs(self.TEXT + line + "    c: d\n"), {"one": "    a: b\n\n", "extra": "    c: d\n"})

    def test_any_other_line_at_that_depth_is_an_error(self):
        for line in ("  extra: {runs-on: x}\n", "  extra: *one\n", "  extra: &one\n", "  ? extra\n", "  <<: *more\n",
                     "  \"extra':\n", "  one:\n", " extra:\n", "more:\n"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                jobs(self.TEXT + line + "    c: d\n")


class Workflow(unittest.TestCase):
    def setUp(self):
        self.jobs = jobs(WORKFLOW.read_text())

    def test_the_last_job_needs_every_other_job(self):
        others = [j for j in self.jobs if j != LAST]
        self.assertEqual(sorted(needs(self.jobs[LAST])), sorted(others))
        self.assertEqual(others, ["records", "note", "ratchets", "code-folders", *HALVES])

    def test_the_last_job_runs_even_when_another_failed(self):
        self.assertRegex(self.jobs[LAST], r"(?m)^    if: \$\{\{ always\(\) \}\}$")

    def test_no_other_job_can_be_taken_for_the_last_one(self):
        self.assertEqual([j for j in self.jobs if j.startswith(LAST)], [LAST])

    def test_no_job_or_step_may_fail_quietly(self):
        self.assertNotIn("continue-on-error", WORKFLOW.read_text())

    def test_the_halves_are_one_half_each_with_the_same_steps(self):
        self.assertEqual([j for j in self.jobs if j.startswith("launch-packages")], HALVES)
        self.assertEqual([re.search(r'(?m)^      PART: "(.*)"$', self.jobs[j])[1] for j in HALVES], ["1/2", "2/2"])
        self.assertIn("    steps: &launch-steps\n", self.jobs[HALVES[0]])
        # the whole step, to the end of its last line: `|| true` or `if: false` there would hide a failed suite
        self.assertEqual(self.jobs[HALVES[0]].count("launch_suites.py --jobs"), 1)
        self.assertIn("\n\n" + SUITES_STEP + "\n", self.jobs[HALVES[0]])
        self.assertIn("    steps: *launch-steps\n", self.jobs[HALVES[1]])
        self.assertIn("    outputs: *launch-outputs\n", self.jobs[HALVES[1]])


    def test_the_code_folders_run_in_their_own_job_after_lightgbm(self):
        job = self.jobs["code-folders"]
        self.assertEqual(WORKFLOW.read_text().count("launch_suites.py --jobs 4 --folder"), 1)
        order = [job.index(x) for x in ("- *install-numpy", '"lightgbm==4.6.0"', "command -v strace", FOLDERS_STEP)]
        self.assertEqual(order, sorted(order))
        self.assertEqual(job.count("if: ${{ !cancelled() }}"), job.count("        if: "))


class LastJob(unittest.TestCase):
    def run_it(self, needs_):
        code = program(jobs(WORKFLOW.read_text())[LAST])
        r = subprocess.run([sys.executable, "-"], input=code, env=dict(os.environ, NEEDS=json.dumps(needs_)),
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def red(self, needs_, why):
        rc, said = self.run_it(needs_)
        self.assertEqual(rc, 1, said)
        self.assertIn("::error::", said)
        self.assertIn(why, said)

    def test_green_when_all_succeeded_and_every_suite_ran_once(self):
        rc, said = self.run_it(planted())
        self.assertEqual(rc, 0, said)
        self.assertIn("4 planned, 4 ran", said)

    def test_red_when_any_single_job_did_not_succeed(self):
        for job in planted():
            for result in ("failure", "cancelled", "skipped", None):
                with self.subTest(job=job, result=result):
                    d = planted()
                    d[job]["result"] = result
                    self.red(d, f"not success: {job}")

    def test_red_when_a_suite_ran_in_neither_half(self):
        self.red(planted(ran=("a c", "b")), "not run in exactly one half: d")

    def test_red_when_a_suite_ran_in_both_halves(self):
        self.red(planted(ran=("a c", "b c d")), "not run in exactly one half: c")

    def test_red_when_the_same_half_ran_twice(self):
        self.red(planted(ran=("a c", "a c")), "not run in exactly one half: a b c d")

    def test_red_when_a_suite_outside_the_plan_ran(self):
        self.red(planted(ran=("a c", "b d x")), "not run in exactly one half: x")

    def test_red_when_a_half_is_gone_or_silent(self):
        d = planted()
        del d[HALVES[1]]
        self.red(d, "not run in exactly one half: b d")
        self.red(planted(launch_packages_2={"result": "success", "outputs": {}}), "two different plans")
        self.red(planted(launch_packages_2={"result": "success"}), "two different plans")

    def test_red_when_the_plans_differ_are_empty_or_repeat_a_file(self):
        d = planted()
        d[HALVES[1]]["outputs"]["plan"] = "a b c"
        self.red(d, "two different plans")
        self.red(planted(plan="", ran=("", "")), "no plan")
        self.red(planted(plan="a a", ran=("a", "a")), "a file twice in the plan")

    def test_red_without_any_job(self):
        self.red({}, "no job results at all")


if __name__ == "__main__":
    unittest.main()
