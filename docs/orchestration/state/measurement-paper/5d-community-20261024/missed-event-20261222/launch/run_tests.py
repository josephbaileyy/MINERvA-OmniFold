"""Run one test file as `python3 -m unittest -v` does, but show with each failure what its folder would take away.

    cd <the test file's folder>; TMPDIR=<an own folder> python3 -B run_tests.py <module>

The tests delete their folders when they end, a failed one too. So at each failure, before the test's clean-up, this adds to its error the
output of a command that failed (its text is otherwise lost) and the end of every log under TMPDIR. All of it comes from made-up data.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

LINES = 60  # of each log
NAMES = ("STOP", "FAILED")


def tail(text):
    lines = text.splitlines()
    return "\n".join(([f"... {len(lines) - LINES} lines before"] if len(lines) > LINES else []) + lines[-LINES:])


class Result(unittest.TextTestResult):
    shown = {}  # a log that hasn't changed since it was shown isn't shown again

    def more(self, err):
        out, e, seen = [], err[1], set()
        while e is not None and id(e) not in seen:
            seen.add(id(e))
            for k in ("stdout", "stderr"):
                x = getattr(e, k, None)
                x = x.decode(errors="replace") if isinstance(x, bytes) else x
                if isinstance(x, str) and x.strip():
                    out.append(f"-- {k} of the command that failed\n{tail(x)}")
            e = e.__cause__ or e.__context__
        root = Path(tempfile.gettempdir())
        for f in sorted(root.rglob("*")):
            try:
                if not (f.suffix == ".log" or f.name in NAMES) or f.is_symlink() or not f.is_file():
                    continue
                st = f.stat()
                if st.st_size and self.shown.get(f) != (st.st_mtime_ns, st.st_size):
                    self.shown[f] = (st.st_mtime_ns, st.st_size)
                    out.append(f"-- {f.relative_to(root)}\n{tail(f.read_text(errors='replace'))}")
            except OSError as x:
                out.append(f"-- {f}: {x}")
        return "".join(f"{x}\n" for x in out)

    def add(self, found, err):
        test, text = found[-1]
        found[-1] = (test, text + self.more(err))

    def addError(self, test, err):
        super().addError(test, err)
        self.add(self.errors, err)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.add(self.failures, err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.add(self.failures if issubclass(err[0], test.failureException) else self.errors, err)


if __name__ == "__main__":
    unittest.TestCase.maxDiff = None  # otherwise a long difference, such as a job's error output, is left out
    sys.path[0] = os.getcwd()
    unittest.main(module=None, argv=["run_tests.py", "-v", *sys.argv[1:]], testRunner=unittest.TextTestRunner(resultclass=Result, verbosity=2))
