"""Reproduce the pilot's 2026-12-09 failure on the laptop: the production layout under the read guard, --make-table
with the pilot's own argument set (no --input-root). Run from nd-unfolding/ensemble of the checkout under test."""
import sys, unittest
sys.path.insert(0, ".")
import test_ensemble_data as t
case = t.ProtectedRootTests("test_the_inputs_need_their_declared_root")
case.setUp()
try:
    rc, err = case.make_table()
    print("checkout:", t.data.__file__)
    print("rc:", rc)
    print("stderr:", err.strip())
finally:
    case.doCleanups()
