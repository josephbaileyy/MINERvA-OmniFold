"""Run one unittest file and write its exact result as JSON: the verdict source of package v2.3's mutant runners (read
v23-1, finding 11; the director's ruling of 2026-12-04). Usage:

    python3 -I unittest_json_shim.py <test file> <result json path>

The test file is imported under a fixed module name (never as __main__, so its own unittest.main() does not run), its
tests run with unittest.TextTestRunner (verbosity 2, to stderr as usual), and the result path, which must not exist yet,
receives {"testsRun", "failures", "errors", "skipped", "wasSuccessful"}; the failures, errors and skips are exact test
ids, "Class.method" (a subtest is reported under its test's id; a class- or module-level error keeps unittest's own
description). Exit 0 if every test passed, 1 otherwise. A process that dies before writing the file leaves no result,
which the runners treat as INVALID."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

MOD = "test_under_shim"


def test_id(t) -> str:
    base = getattr(t, "test_case", t)          # a subtest reports under its own test
    tid = base.id()
    return tid[len(MOD) + 1:] if tid.startswith(MOD + ".") else tid


def main(argv) -> int:
    test, out = Path(argv[1]), Path(argv[2])
    spec = importlib.util.spec_from_file_location(MOD, test)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[MOD] = mod
    spec.loader.exec_module(mod)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromModule(mod))
    record = {"testsRun": result.testsRun,
              "failures": sorted({test_id(t) for t, _ in result.failures}),
              "errors": sorted({test_id(t) for t, _ in result.errors}),
              "skipped": sorted({test_id(t) for t, _ in result.skipped}),
              "wasSuccessful": result.wasSuccessful()}
    with open(out, "x") as fh:                 # exclusive create: a stale result is never reused
        json.dump(record, fh, sort_keys=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
