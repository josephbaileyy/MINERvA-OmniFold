#!/usr/bin/env python3
"""v2_run_zen.py: the step runs on OpenBLAS's Zen code, or it does not run."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUN = Path(__file__).resolve().parents[1] / "v2_run_zen.py"


class RunZen(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="v2zen-")
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def go(self, body: str, launcher: str | None = None, **env):
        p, run = self.d / "step.py", RUN
        p.write_text(body)
        if launcher is not None:
            run = self.d / "launcher.py"
            run.write_text(launcher)
        return subprocess.run([sys.executable, "-I", "-B", str(run), str(p), "a", "--b"], capture_output=True, text=True,
                              env={**os.environ, **env})

    def test_the_step_sees_zen_whatever_the_shell_says(self):
        r = self.go("import sys\nfrom threadpoolctl import threadpool_info\nimport numpy\n"
                    "print(__name__, sys.argv[1:], [(d['architecture'], d['num_threads']) for d in threadpool_info()])\n",
                    OPENBLAS_CORETYPE="Haswell", OPENBLAS_NUM_THREADS="4")
        self.assertEqual((r.returncode, r.stdout), (0, "__main__ ['a', '--b'] [('Zen', 1)]\n"), r.stderr)
        self.assertEqual(r.stderr.count(" core Zen threads 1"), 2)                    # before and after, for the receipt

    def test_a_name_that_openblas_does_not_know_stops_before_the_step(self):
        text = RUN.read_text()
        bad = text.replace("OPENBLAS_CORETYPE=CORE", 'OPENBLAS_CORETYPE="Zenn"')
        self.assertNotEqual(bad, text)
        r = self.go("print('ran')\n", bad)
        self.assertEqual((r.returncode, r.stdout), (9, ""))
        self.assertIn("REFUSED before", r.stderr)

    def test_scipys_own_copy_and_no_other(self):
        step = "from scipy import stats\nprint(stats.chi2.ppf(0.95, 14) > 23)\n"
        r = self.go(step)
        self.assertEqual((r.returncode, r.stdout), (0, "True\n"), r.stderr)
        self.assertIn(" core Haswell threads 1", r.stderr.splitlines()[-1])
        text = RUN.read_text()
        for old, new, when in ((', "scipy.libs": "Haswell"', "", "after"), ('"scipy.libs": "Haswell"', '"scipy.libs": CORE', "after"),
                               ('"numpy.libs": CORE', '"elsewhere.libs": CORE', "before")):
            self.assertEqual(text.count(old), 1)
            r = self.go(step, text.replace(old, new))
            self.assertEqual(r.returncode, 9)
            self.assertIn(f"REFUSED {when}", r.stderr)

    def test_numpys_copy_must_be_there(self):
        text, old = RUN.read_text(), 'd["internal_api"] == "openblas"'
        self.assertEqual(text.count(old), 1)
        r = self.go("print('ran')\n", text.replace(old, 'd["internal_api"] == "mkl"'))      # as with a numpy that uses another library
        self.assertEqual((r.returncode, r.stdout), (9, ""))
        self.assertIn("no OpenBLAS", r.stderr)

    def test_more_threads_at_the_end_are_refused(self):
        r = self.go("import threadpoolctl\nthreadpoolctl.threadpool_limits(2)\nprint('ran')\n")
        self.assertEqual((r.returncode, r.stdout), (9, "ran\n"))
        self.assertIn("REFUSED after", r.stderr)

    def test_the_steps_own_exit_code(self):
        self.assertEqual(self.go("raise SystemExit(3)\n").returncode, 3)
        self.assertEqual(self.go("raise SystemExit('no')\n").returncode, 1)
        self.assertEqual(self.go("1 / 0\n").returncode, 1)

    def test_no_program(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(RUN), str(self.d / "none.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
