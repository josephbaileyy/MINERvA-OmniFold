#!/usr/bin/env python3
"""compare_first_batch.py: every planted difference is listed, in full. Run: python3 -B tests/test_compare_first_batch.py"""
import copy
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("compare_first_batch", Path(__file__).resolve().parents[1] / "compare_first_batch.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def table(cls, lo, hi):
    return {"class": cls, "dtype": "float32", "members": [
        {"name": f"data_b{b}_j{100 + b}", "pair": f"{b}:{100 + b}", "task_argv_sha256": f"{b:064x}", "task_line": f"tasks.tsv:{b + 1}",
         "cmd": ["run.py", "--argv-json", f"x/data_b{b}_j{100 + b}/argv.json", "--iters", "5", "--dtype", "float32"]} for b in range(lo, hi + 1)]}


class Compare(unittest.TestCase):
    def setUp(self):
        self.a, self.b = table("setA139", 1, 50), table("setA139b2", 51, 60)

    def base(self):
        return C.report(self.a, [self.b])

    def test_expected_differences_are_listed_too(self):
        out = "\n".join(self.base())
        self.assertNotIn("FIRST BATCH ROW", out)
        self.assertIn("row data_b1_j101 -> data_b51_j151: 5 differences", out)
        self.assertIn("table without members: 1 differences", out)
        for s in ('"setA139b2"', '"data_b51_j151"', '"51:151"', '["x/data_b51_j151/argv.json"]', '"tasks.tsv:52"'):
            self.assertIn(s, out)

    def test_an_option_wrong_in_every_batch_row_is_listed_in_full(self):
        long = "--note=" + "z" * 500
        for m in self.b["members"]:
            m["cmd"][4] = "4"
            m["cmd"].append(long)
        out = "\n".join(self.base())
        self.assertIn('/cmd[4:5] (after --iters)\n    first batch: ["5"]\n    this batch:  ["4"]', out)
        self.assertIn(f'first batch: []\n    this batch:  ["{long}"]', out)

    def test_absent_type_and_table_changes(self):
        del self.b["members"][0]["pair"]
        self.b["dtype"] = None
        self.b["members"][0]["extra"] = 1
        out = "\n".join(self.base())
        for s in ("/pair\n    first batch: \"1:101\"\n    this batch:  (absent)", "/extra\n    first batch: (absent)\n    this batch:  1",
                  "/dtype\n    first batch: \"float32\"\n    this batch:  null"):
            self.assertIn(s, out)

    def test_an_odd_first_batch_row_is_listed(self):
        self.a = copy.deepcopy(self.a)
        self.a["members"][7]["cmd"][4] = "6"
        self.assertIn("FIRST BATCH ROW data_b8_j108 differs from data_b1_j101 at /cmd[4:5]", "\n".join(self.base()))


if __name__ == "__main__":
    unittest.main()
