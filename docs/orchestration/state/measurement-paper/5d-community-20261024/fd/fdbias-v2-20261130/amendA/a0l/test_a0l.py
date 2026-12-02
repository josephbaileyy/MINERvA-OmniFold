"""Tests for a0l.py (FDBIAS Amendment A step A0-L). Each case has an expected value. Run: python3 -I test_a0l.py
Set A0L_MODULE to test another copy of a0l.py (the mutant runner)."""
import hashlib
import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("A0L_MODULE", HERE / "a0l.py"))
spec = importlib.util.spec_from_file_location("a0l_under_test", SRC)
a0l = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a0l)
REPO = a0l.REPO


class Classify(unittest.TestCase):
    def test_table(self):
        cases = [(("nominal", None, False), "NATIVE"),
                 (("ratio_nd", "s5e-shape-ratio/1", True), "NATIVE"),
                 (("ratio_nd", "s5n-eavail-ratio/1", True), "REJECTED"),
                 (("eavail_shape", "s5n-eavail-ratio/1", True), "ADAPTER-I"),
                 (("eavail_shape", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("f4", "s5p-fine-ratio/1", True), "ADAPTER-II"),
                 (("f4", "s5p-coarse-ratio/1", True), "ADAPTER-II"),
                 (("f4", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("closure", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("ratio_nd", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("closure", "s5e-shape-ratio/1", True), "REJECTED")]
        for args, want in cases:
            with self.subTest(args=args):
                self.assertEqual(a0l.classify(*args), want)


class Family(unittest.TestCase):
    def test_status(self):
        self.assertEqual(a0l.family_status({"a": "NATIVE", "b": "ADAPTER-II"}), "HAS-NATIVE-MEMBER")
        self.assertEqual(a0l.family_status({"a": "ADAPTER-I", "b": "UNKNOWN-NOT-COMMITTED"}),
                         "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES")
        self.assertEqual(a0l.family_status({"a": "ADAPTER-I", "b": "ADAPTER-II"}), "EMPTY-WITHOUT-ADAPTERS")
        self.assertEqual(a0l.family_status({"a": "REJECTED"}), "EMPTY-WITHOUT-ADAPTERS")

    def test_build_set_is_the_amendments(self):
        self.assertEqual({f: len(m) for f, m in a0l.BUILD.items()}, {"GENIE": 5, "NuWro": 4, "GiBUU": 2})
        self.assertEqual(sorted(n for m in a0l.BUILD.values() for n in m),
                         sorted(["nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro",
                                 "closure_nuwro", "stage0c_gibuu", "A7_gibuu"]))


class Spec(unittest.TestCase):
    def test_three_kinds(self):
        ratio, hyp = {"closure_nuwro": "c" * 64}, {"genie_cv": "h" * 64}
        self.assertEqual(a0l.spec_of({"name": "W1", "ident": {"truth": "eavail_shape", "eavail_ratio_sha256": "w"}},
                                     ratio, hyp), ("eavail_shape", "w"))
        self.assertEqual(a0l.spec_of({"name": "closure_nuwro", "product": "x"}, ratio, hyp), ("closure", "c" * 64))
        self.assertEqual(a0l.spec_of({"name": "A7_genie_cv", "d16": "genie_cv"}, ratio, hyp), ("f4", "h" * 64))
        with self.assertRaises(a0l.Refusal):
            a0l.spec_of({"name": "z"}, ratio, hyp)

    def test_real_regrade_mapping(self):
        r = a0l.load_regrade()
        by = {t["name"]: t for t in r.TRUTHS}
        self.assertEqual(a0l.spec_of(by["W2"], r.RATIO, r.HYP), ("ratio_nd", r.RATIO["W2"]))
        self.assertEqual(a0l.spec_of(by["stage0c_gibuu"], r.RATIO, r.HYP), ("eavail_shape", r.RATIO["gibuu"]))
        self.assertEqual(a0l.spec_of(by["closure_nuwro"], r.RATIO, r.HYP), ("closure", r.RATIO["closure_nuwro"]))
        self.assertEqual(a0l.spec_of(by["A7_gibuu"], r.RATIO, r.HYP), ("f4", r.HYP["gibuu_cv"]))
        self.assertEqual(a0l.spec_of(by["nominal"], r.RATIO, r.HYP), ("nominal", None))


class Lookup(unittest.TestCase):
    def test_index_finds_w2_by_hash(self):
        rel = "docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json"
        want = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        idx = a0l.committed_index()
        self.assertIn(rel, idx[want])

    def test_sums_name_resolves_closure_and_floor(self):
        r = a0l.load_regrade()
        self.assertEqual(a0l.sums_name(r.RATIO["closure_nuwro"]), "ratios/L-5D-PV/nuwro.json")
        self.assertEqual(a0l.sums_name(r.RATIO["floor"]), "ratios/L-5D-PV/tune_v1.json")
        self.assertIsNone(a0l.sums_name("0" * 64))


class Controls(unittest.TestCase):
    def test_pass_on_the_bound_inputs(self):
        if subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"],
                          capture_output=True, text=True).stdout.strip():
            self.skipTest("tracked changes present")
        self.assertEqual(a0l.controls()["amendment_sha256"], a0l.AMENDMENT_SHA256)

    def _refuses(self, attr, value):
        old = getattr(a0l, attr)
        setattr(a0l, attr, value)
        try:
            with self.assertRaises(a0l.Refusal):
                a0l.controls()
        finally:
            setattr(a0l, attr, old)

    def test_blind_refuses_another_amendment(self):
        self._refuses("AMENDMENT_SHA256", "0" * 64)

    def test_pin_refuses_a_changed_input(self):
        self._refuses("CODE_PINS", {**a0l.CODE_PINS, "nd-unfolding/fd_1b_toys.py": "0" * 64})

    def test_cap_refuses_a_missing_capability(self):
        self._refuses("CAPABILITY", {"nd-unfolding/s5n_pseudo.py": ("no such line in the file",)})


if __name__ == "__main__":
    unittest.main(verbosity=2)
