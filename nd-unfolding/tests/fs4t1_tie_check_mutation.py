#!/usr/bin/env python3
"""Planted faults in fs4t1_tie_check.py; each must make a test of test_fs4t1_tie_check.py fail. In memory, one process: the
made-up world is built once, and the checkout is never changed.

    OMP_NUM_THREADS=1 python3 -B -W ignore nd-unfolding/tests/fs4t1_tie_check_mutation.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import fs4t1_tie_check as C  # noqa: E402
import test_fs4t1_tie_check as T  # noqa: E402

FAULTS = [
    ("any small difference is equal", "if g != w]", "if abs(g - w) > 1e-12 * abs(w)]"),
    ("values printed", 'f"{name}: equal ({len(got)} values)"', 'f"{name}: equal ({got[0]} values)"'),
    ("the largest difference is the first", "largest = max(", "largest = min("),
    ("an absolute difference", "/ max(abs(g), abs(w)) for", "for"),
    ("not finite accepted", "if not all(isinstance(v, float)", "if False and not all(isinstance(v, float)"),
    ("T0's files not held to their sha256", "if M.sha256_bytes(data) != sha256:", "if False:"),
    ("other functionals accepted", 'if list(receipt["functional_names"]) != list(names):', "if False:"),
    ("another normalization of sigma", "np.abs(reps.mean(0))", "np.abs(reps[0])"),
    ("the other cell's closures", 'r["cell"] == "T0R"', 'r["cell"] == "T0B0"'),
    ("17 closures accepted", "if len(rows) != N_CLOSURES or sorted(r[\"name\"] for r in rows) != sorted(printed):", "if False:"),
    ("the closures' maxima left out", 'want += [printed[name]["rms"], printed[name]["max"]]', 'want += [printed[name]["rms"], mx]'),
    ("the sigma result left out", 'return [compare("sigma"', 'return [(True, "sigma: equal (153 values)") if 1 else compare("sigma"'),
    ("the thread count not checked", 'if set(threads.values()) != {"1"}:', "if False:"),
    ("one thread variable not looked at", 'THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")', 'THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")'),
    ("no time limit", "signal.alarm(LIMIT_S)", "pass"),
    ("a longer time limit", "LIMIT_S = 600", "LIMIT_S = 6000"),
    ("the text of an error printed", 'print(f"check not made: {type(exc).__name__}")', 'print(f"check not made: {exc}")'),
    ("a module's SystemExit passes through", "except (Exception, SystemExit) as exc:", "except Exception as exc:"),
    ("not equal, exit 0", "return 0 if all(ok for ok, _ in results) else 1", "return 0"),
    ("not made, exit 0", 'print(f"check not made: {exc}")\n        return 2', 'print(f"check not made: {exc}")\n        return 0'),
]


def failures(result) -> list:
    return [t.id().rsplit(".", 1)[-1] for t, _ in result.failures + result.errors]


def main() -> int:
    source = Path(C.__file__).read_text()
    names = unittest.defaultTestLoader.getTestCaseNames(T.TieCheck)
    clean = dict(C.__dict__)
    alive = []

    class Once(T.TieCheck):   # the world is built once for all faults
        @classmethod
        def setUpClass(cls):
            pass

    T.TieCheck.setUpClass()
    try:
        for what, old, new in [("nothing", "", "")] + FAULTS:
            if what != "nothing" and source.count(old) != 1:
                print(f"INVALID\t{what}: its text occurs {source.count(old)} times")
                alive.append(what)
                continue
            exec(compile(source.replace(old, new) if old else source, C.__file__, "exec"), C.__dict__)
            result = unittest.TestResult()
            unittest.TestSuite(Once(n) for n in names).run(result)
            bad = sorted(set(failures(result)))
            if what == "nothing":
                print(f"no fault: {result.testsRun} tests, failed: {bad}")
                if bad or result.testsRun != len(names):
                    return 2
                continue
            print(f"{'CAUGHT' if bad else 'ALIVE'}\t{what}\t{', '.join(bad)}", flush=True)
            if not bad:
                alive.append(what)
    finally:
        C.__dict__.update(clean)
        T.TieCheck.doClassCleanups()
    print(f"{len(FAULTS) - len(alive)} of {len(FAULTS)} caught")
    return 1 if alive else 0


if __name__ == "__main__":
    sys.exit(main())
