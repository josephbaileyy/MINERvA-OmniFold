import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np


spec = importlib.util.spec_from_file_location(
    "compare_omnifiles", Path(__file__).resolve().with_name("compare_omnifiles.py")
)
compare_omnifiles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_omnifiles)


def tree(**columns):
    return {
        "n": len(next(iter(columns.values()))),
        "cols": {name: np.array(values) for name, values in columns.items()},
        "skipped": [],
    }


def equal_trees():
    return {"data": tree(event=[101, 102], energy=[0.5, 0.75])}


def shifted_trees(scale):
    # Choose q3 and W as legs of a 3-4-5 triangle with hypotenuse q0 + M.
    q0 = scale * np.array([0.2, 0.4, 0.6, 0.8])
    hypotenuse = q0 + 0.9390480212
    return {
        "data": tree(event=[501], energy=[0.75]),
        "mc_signal_reco": tree(
            event=[101, 102, 103, 104],
            sim_eavail=scale * np.array([0.1, 0.2, 0.3, 0.4]),
            sim_q3=0.6 * hypotenuse,
            sim_W=0.8 * hypotenuse,
            sim_pass=[True, True, True, False],
        ),
        "mc_background": tree(
            event=[201],
            sim_background_eavail=[scale * 0.25],
            sim_background_q3=[0.6 * hypotenuse[0]],
            sim_background_W=[0.8 * hypotenuse[0]],
            sim_background_pass=[1],
        ),
    }


class CompareTestCase(unittest.TestCase):
    def setUp(self):
        self.inputs = {}
        reader = patch.object(compare_omnifiles, "read", side_effect=self.inputs.__getitem__)
        self.read = reader.start()
        self.addCleanup(reader.stop)

    def assert_verdict(self, result, verdict):
        self.assertEqual(result["verdict"], verdict, result["failures"])


class EqualTests(CompareTestCase):
    def setUp(self):
        super().setUp()
        self.inputs.update(a=equal_trees(), b=equal_trees())

    def compare(self):
        return compare_omnifiles.cmd_equal("a", "b")

    def test_identical_inputs_pass(self):
        result = self.compare()
        self.assert_verdict(result, "PASS")
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["trees"], {"data": 2})

    def test_matching_nans_pass(self):
        for trees in self.inputs.values():
            trees["data"]["cols"]["energy"][0] = np.nan
        self.assert_verdict(self.compare(), "PASS")

    def test_changed_value_fails(self):
        self.inputs["b"]["data"]["cols"]["energy"][0] = np.nextafter(0.5, 1.0)
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertEqual(result["failures"], ["data.energy: values differ"])

    def test_different_entry_count_fails(self):
        self.inputs["b"]["data"] = tree(event=[101], energy=[0.5])
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertEqual(result["failures"], ["data: entries 2 != 1"])

    def test_missing_tree_fails(self):
        del self.inputs["b"]["data"]
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertEqual(result["failures"], ["trees differ: ['data']"])

    def test_missing_branch_fails(self):
        del self.inputs["b"]["data"]["cols"]["energy"]
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertEqual(result["failures"], ["data: branches differ ['energy']"])

    def test_skipped_branches_are_reported(self):
        for trees in self.inputs.values():
            trees["data"]["skipped"] = ["hits", "tracks"]
        result = self.compare()
        self.assert_verdict(result, "PASS")
        self.assertEqual(result["nonscalar_branches_not_compared"], {"data": ["hits", "tracks"]})


class ShiftedTests(CompareTestCase):
    scale = 1.25

    def setUp(self):
        super().setUp()
        self.inputs.update(base=shifted_trees(1.0), shift=shifted_trees(self.scale))
        self.base_signal = self.inputs["base"]["mc_signal_reco"]["cols"]
        self.shift_signal = self.inputs["shift"]["mc_signal_reco"]["cols"]

    def compare(self, scale=scale):
        return compare_omnifiles.cmd_shifted("base", "shift", scale)

    def test_correctly_scaled_inputs_pass(self):
        # This row fails selection, so neither scaled quantity is checked for it.
        self.shift_signal["sim_eavail"][-1] = 5.0
        self.shift_signal["sim_q3"][-1] = 5.0
        result = self.compare()
        self.assert_verdict(result, "PASS")
        self.assertEqual(result["failures"], [])
        for name, passing in (("mc_signal_reco", 3), ("mc_background", 1)):
            with self.subTest(tree=name):
                stats = result["stats"][name]
                self.assertEqual(stats["passing_rows"], passing)
                self.assertEqual(stats["q0_rows_checked"], passing)
                self.assertEqual(stats["eavail_rows_failing"], 0)
                self.assertEqual(stats["q0_rows_failing"], 0)

    def test_wrong_scale_fails(self):
        result = self.compare(scale=1.5)
        self.assert_verdict(result, "FAIL")
        self.assertIn("mc_signal_reco: 3 rows with E_avail not scaled by 1.5", result["failures"])
        self.assertIn("mc_signal_reco: 3 rows with q0 not scaled by 1.5", result["failures"])
        self.assertEqual(result["stats"]["mc_signal_reco"]["eavail_rows_failing"], 3)
        self.assertEqual(result["stats"]["mc_signal_reco"]["q0_rows_failing"], 3)

    def test_changed_pass_flag_fails(self):
        self.shift_signal["sim_pass"][-1] = True
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertIn("mc_signal_reco: pass flags differ", result["failures"])

    def test_changed_unshifted_branch_fails(self):
        self.shift_signal["event"][0] = 999
        self.inputs["shift"]["data"]["cols"]["energy"][0] = 0.9
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertCountEqual(result["failures"], [
            "mc_signal_reco.event: differs (must be unshifted)",
            "data.energy: differs (must be unshifted)",
        ])

    def test_no_passing_rows_fails(self):
        self.base_signal["sim_pass"][:] = False
        self.shift_signal["sim_pass"][:] = False
        result = self.compare()
        self.assert_verdict(result, "FAIL")
        self.assertEqual(result["failures"], ["mc_signal_reco: no passing rows to check"])
        self.assertEqual(result["stats"]["mc_signal_reco"]["passing_rows"], 0)

    def test_w_zero_in_either_file_is_excluded_from_q0_check(self):
        # Each clipped row would give a positive but incorrectly scaled q0.
        self.base_signal["sim_W"][0] = 0.0
        self.base_signal["sim_q3"][0] = 2.0
        self.shift_signal["sim_W"][1] = 0.0
        self.shift_signal["sim_q3"][1] = 3.0
        result = self.compare()
        self.assert_verdict(result, "PASS")
        stats = result["stats"]["mc_signal_reco"]
        self.assertEqual(stats["passing_rows"], 3)
        self.assertEqual(stats["q0_rows_checked"], 1)
        self.assertEqual(stats["q0_rows_excluded_clipped_or_zero"], 2)
        self.assertEqual(stats["q0_rows_failing"], 0)


class MainTests(CompareTestCase):
    def setUp(self):
        super().setUp()
        self.inputs.update(a=equal_trees(), b=equal_trees())

    def run_main(self, *options):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = compare_omnifiles.main([*options, "equal", "a", "b"])
        return code, stdout.getvalue()

    def test_main_pass_returns_zero(self):
        code, stdout = self.run_main()
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["verdict"], "PASS")

    def test_main_fail_returns_one(self):
        self.inputs["b"]["data"]["cols"]["event"][0] = 999
        code, stdout = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout)["verdict"], "FAIL")

    def test_main_read_error_returns_two(self):
        self.read.side_effect = RuntimeError("could not read input")
        code, stdout = self.run_main()
        self.assertEqual(code, 2)
        result = json.loads(stdout)
        self.assertEqual(result["verdict"], "COULD_NOT_CHECK")
        self.assertIn("could not read input", result["error"])

    def test_main_out_matches_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            code, stdout = self.run_main("--out", str(output))
            self.assertEqual(code, 0)
            self.assertEqual(output.read_text(encoding="utf-8"), stdout)
            self.assertEqual(json.loads(stdout)["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
