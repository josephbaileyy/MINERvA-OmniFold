"""seedcheck139.py on made-up search output.   python3 -B nd-unfolding/tests/test_seedcheck139.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "ensemble" / "ll5d139"))
import seedcheck139 as sc  # noqa: E402


class Uses(unittest.TestCase):
    def test_what_counts(self):
        for text, n in (("seed=4821000", 4821000), ("--seed 4_829_999", 4829999), ("| 4,831,000 |", 4831000), ("rng(4839999)", 4839999), ("[4840330, 1]", 4840330),
                        ("'4821005'", 4821005), ("4821005,4821007", 4821007), ("4821005, x", 4821005),
                        ("ll5d_g18_toy_all_4821000.npz", 4821000), ("prr_nominal_s4831000.start", 4831000)):
            with self.subTest(text=text):
                self.assertIn(n, [x["number"] for x in sc.uses(f"R:a/b.py:3:{text}".encode(), "R")])
        for text in ("4830000 / 22191105", "0.4821123", "1794200944.4838705", "4826302.985", "4,825,716,683 B", "872,4,838,923,63", "14821000", "4821000x", "9a4821000 ", "size 4826302",
                     "4840999", "4840000", "4820999"):
            with self.subTest(text=text):
                self.assertEqual(sc.uses(f"R:a/b.py:3:{text}".encode(), "R"), [])

    def test_carriage_returns_and_this_tests_own_files(self):
        out = b"R:log.out:7:10 / 22191105\r4830000 / 22191105\rseed 4821001\nR:nd-unfolding/ensemble/ll5d139/bind139.py:1:4821000"
        self.assertEqual([(x["file"], x["number"]) for x in sc.uses(out, "R")], [("log.out", 4821001)])


if __name__ == "__main__":
    unittest.main()
