"""This package's list, and the tests of inputs-look-20261230 with this package's launcher and reader. Nothing connects anywhere.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pool-look-20270105/tests/test_pool_look.py
"""
import csv
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("inputs_look_tests", PKG.parent / "inputs-look-20261230/tests/test_inputs_look.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


class Launcher(old.Launcher):
    """Every gate and the one connection, on this package's launcher, under the names that the old tests expect."""

    def setUp(self):
        self.as_old = Path(tempfile.mkdtemp(prefix="pool-look-"))
        self.addCleanup(shutil.rmtree, self.as_old)
        text = (PKG / "connect_pool_look.sh").read_text()
        for a, b in (("HERE/pool_look_sent.py", "HERE/inputs_look_sent.py"), ("timeout -k 30 300 ", "timeout -k 30 1500 ")):          # the old tests' names and limit
            self.assertEqual(text.count(a), 1)
            text = text.replace(a, b)
        (self.as_old / "connect_inputs_look.sh").write_text(text)
        shutil.copy(PKG / "pool_look_sent.py", self.as_old / "inputs_look_sent.py")
        was, old.PKG = old.PKG, self.as_old
        self.addCleanup(setattr, old, "PKG", was)
        super().setUp()


class Committed(unittest.TestCase):
    def test_the_files_are_the_generators(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_pool_look.py"), "--check"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.count("OK ")), (0, 3), r.stdout + r.stderr)

    def test_the_launcher_s_differences(self):
        """Against inputs-look-20261230's launcher: the first lines, the folder, the program with its sum, the limits, and nothing else."""
        cut = lambda p: [x for x in p.read_text().split("# BLINDING (", 1)[1].splitlines()]  # noqa: E731
        a, b = cut(PKG.parent / "inputs-look-20261230/connect_inputs_look.sh"), cut(PKG / "connect_pool_look.sh")
        self.assertEqual(len(a), len(b))
        self.assertEqual([y.strip().split("=")[0] for x, y in zip(a, b) if x != y], ["OUTROOT", "SL", "SL_SHA", "SCRIPT"])
        self.assertIn('WALL=600; RCMD="exec timeout -k 30 300 nice -n 19', "\n".join(b))

    def test_the_list(self):
        with open(PKG / "files.tsv", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual([Path(x["path"]).name for x in rows], [f"pool_b{i}.npy" for i in range(6)] + ["ll5d_g18_toy_all_4821000.npz"])
        with open(PKG.parent / "inputs-look-20261230/files.tsv", newline="") as f:
            before = {x["path"]: x["sha256"] for x in csv.DictReader(f, delimiter="\t")}
        self.assertTrue(all(before[x["path"]] == x["sha256"] for x in rows[:6]))
        self.assertNotIn(rows[6]["path"], before)
        receipt = PKG.parent / "ll5d139-launch-20261223/receipts/fetch-20261227T135452Z/s.out.txt"
        self.assertIn(rows[6]["sha256"], receipt.read_text())
        from_ = importlib.util.spec_from_file_location("sent", PKG / "pool_look_sent.py")
        sent = importlib.util.module_from_spec(from_)
        from_.loader.exec_module(sent)
        self.assertEqual([(r[2], r[3]) for r in sent.rows(sent.LIST)], [(x["sha256"], x["path"]) for x in rows])

    def test_the_reader(self):
        """A whole output, and one with a missing file."""
        with open(PKG / "files.tsv", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        want = "".join(f"{x['number']} {x['bytes']} {x['sha256']} {x['path']}\n" for x in rows)
        day = "2026-12-26T00:00:00Z 2026-12-27T00:00:00Z"
        S = [f"S {x['number']} {x['bytes'].replace('-', '5')} {day}" for x in rows]
        H = [f"H {x['number']} {x['sha256']} SAME" for x in rows]
        head = f"LIST files=7 sha256={old.sha(want.encode())}"
        for lines, rc, words in ((S + H + ["DONE listed=7 there=7 other_size=0 same_sum=7 other_sum=0 not_read=0"], 0, "ALL 7 FILES"),
                                 (S[:6] + ["S 7 MISSING"] + H[:6] + ["DONE listed=7 there=6 other_size=0 same_sum=6 other_sum=0 not_read=0"], 1, "MISSING: /pscratch")):
            with tempfile.NamedTemporaryFile("w", suffix=".out") as f:
                f.write("\n".join([head, *lines]) + "\n")
                f.flush()
                r = subprocess.run([sys.executable, "-B", str(PKG / "read_pool_look.py"), f.name], capture_output=True, text=True)
            self.assertEqual((r.returncode, words in r.stdout), (rc, True), r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
