"""seedcheck139.py on made-up search output.   python3 -B nd-unfolding/tests/test_seedcheck139.py"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "ensemble" / "ll5d139"))
import seedcheck139 as sc  # noqa: E402

#: the declaration's eight single seeds and three known numbers, written out here
SINGLE = (4840100, 4840200, 4840320, 4840420, 4840330, 4840430, 4840500, 4840600)


def hits(text: str, name: str = "a/b.py") -> tuple[list, list]:
    new, reviewed = sc.uses(f"R:{name}:3:{text}".encode(), "R")
    return [x["number"] for x in new], [x["number"] for x in reviewed]


class Uses(unittest.TestCase):
    def test_what_counts(self):
        shown = [("seed=4821000", 4821000), ("--seed 4_829_999", 4829999), ("| 4,831,000 |", 4831000), ("rng(4839999)", 4839999), ("[4840330, 1]", 4840330),
                 ("'4821005'", 4821005), ("4821005,4821007", 4821007), ("4821005, x", 4821005), ("ll5d_g18_toy_all_4821000.npz", 4821000), ("prr_nominal_s4831000.start", 4831000),
                 ("seed = 4821_000", 4821000), ("4_8_2_1_0_0_0", 4821000), ("4821000 / 22191105", 4821000), ("4821000L", 4821000), ("4821000.0", 4821000), ("run.4821000.npz", 4821000),
                 ("a4821000", 4821000), ("4,821,000 5", 4821000), ("x 1 4,821,000", 4821000), ("4 821 000", 4821000), ("4{,}821{,}000", 4821000), ("4\\,821\\,000", 4821000),
                 ("size 4826302", 4826302), ("seed 4822236", 4822236), ("seed 4825384", 4825384), *((f"s={n}", n) for n in SINGLE), *((f"{n:,}", n) for n in SINGLE)]
        dull = ("4830000 / 22191105", "0.4821123", "1794200944.4838705", "4826302.985", "4,825,716,683 B", "872,4,838,923,63", "14821000", "4821000x", "9a4821000 ", "4840999", "4840000",
                "4820999", "4830000", "4840300", "4,840,300")
        for text, n in shown:
            with self.subTest(text=text):
                self.assertIn(n, hits(text)[0])
        for text in dull:
            with self.subTest(text=text):
                self.assertEqual(hits(text), ([], []))
        with tempfile.TemporaryDirectory() as d:                                                # the tool's own kind of search finds each of them too
            f = Path(d) / "x"
            f.write_text("\n".join(t for t, _ in shown) + "\n")
            out = subprocess.run(["grep", "-n", "-E", "-e", sc.PATTERN, str(f)], capture_output=True, text=True, env={"LC_ALL": "C.UTF-8", "PATH": "/usr/bin:/bin"}).stdout
        self.assertEqual([int(x.split(":")[0]) for x in out.splitlines()], list(range(1, len(shown) + 1)))

    def test_a_known_number_is_known_in_its_own_file_only(self):
        self.assertEqual(sorted({n for _, n in sc.REVIEWED}), [4822236, 4825384, 4826302])
        for name, n in sc.REVIEWED:
            self.assertEqual(hits(f"f {n} 1", name), ([], [n]))
            self.assertEqual(hits("seed 4821001", name), ([4821001], []))

    def test_carriage_returns_and_this_tests_own_files(self):
        self.assertEqual(hits("10 / 22191105\r4830000 / 22191105\rseed 4821001", "log.out")[0], [4821001])
        self.assertEqual(hits("4821000", "nd-unfolding/ensemble/ll5d139/bind139.py"), ([], [4821000]))
        self.assertEqual(hits("4821000", "nd-unfolding/ensemble/ll5d139/other.py"), ([4821000], []))
        self.assertEqual(len(sc.OWN_LOGS), 3)
        for name in sc.OWN_LOGS:
            self.assertTrue((sc.REPO / name).is_file())
            self.assertEqual(hits("4821000", name), ([], [4821000]))
            for other in (name.replace("s.out.txt", "s.err.txt"), name.replace("Z/", "Y/")):
                self.assertEqual(hits("4821000", other), ([4821000], []))

    def run_it(self, *answers):
        """main() with made-up answers of git and the tool, in order; the commands it ran, its exit code and its record."""
        asked, left = [], list(answers)

        def run(cmd, **kw):
            asked.append(cmd)
            rc, out = left.pop(0)
            return subprocess.CompletedProcess(cmd, rc, out if kw.get("text") else out.encode(), "" if kw.get("text") else b"left out: x")
        with mock.patch.object(sc.subprocess, "run", run), contextlib.redirect_stdout(io.StringIO()) as o:
            rc = sc.main(["--ref", "origin/main"])
        return asked, rc, o.getvalue()

    def test_the_search_is_at_one_commit_and_every_hit_is_in_the_record(self):
        c = "c" * 40
        out = f"{c}:{sc.DECLARATION}:9:4821000\n{c}:x/y.py:4:seed=4840600\n"
        asked, rc, said = self.run_it((0, c + "\n"), (0, ""), (0, out))
        rec = json.loads(said)
        self.assertEqual((rc, rec["commit"], rec["verdict"], rec["left_out"]), (1, c, "LOOK", "left out: x"))
        self.assertEqual(([x["file"] for x in rec["new_hits"]], [x["file"] for x in rec["reviewed"]]), (["x/y.py"], [sc.DECLARATION]))
        self.assertIn(f"--ref={c}", asked[-1])
        self.assertFalse([x for x in asked[1:] if re.search("origin/main", " ".join(x))])
        self.assertEqual(self.run_it((0, c), (0, ""), (0, out.splitlines()[0]))[1], 0)
        for answers in (((1, ""),), ((0, c), (128, "")), ((0, c), (0, ""), (1, "")), ((0, c), (0, ""), (2, "")), ((0, c), (0, ""), (0, f"{c}:x/y.py:4:seed=4840600"))):
            self.assertEqual(self.run_it(*answers)[1], 2)


if __name__ == "__main__":
    unittest.main()
