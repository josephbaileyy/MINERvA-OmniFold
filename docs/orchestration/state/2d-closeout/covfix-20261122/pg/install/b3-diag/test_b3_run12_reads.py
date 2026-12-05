"""Offline tests of b3-run12-reads-run.sh, the launcher of B3 run 12's count-and-name-only fetch (RULINGS-A2.md, B3 run
12: the director's acceptance of the fetch on the STOP).

The fetch is run 11's b3-run11-reads.sh byte for byte (its filter and path are tested in test_b3_run11_reads.py); this
launcher is b3-run11-reads-run.sh with only the replay dir, the output name and the header comments changed. The tests
take the replay dir from run 12's committed receipt, never from a typed name, and the sha from the fetch's own bytes.

Run: python3 -B -m unittest -v test_b3_run12_reads   (from this directory)
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW = HERE / "b3-run12-reads-run.sh"
OLD = HERE / "b3-run11-reads-run.sh"
FETCH = HERE / "b3-run11-reads.sh"
RECEIPT = HERE.parent / "pg-replay-g2111a.py.run12.out"


def code_lines(text):
    """The script's lines that are not comments, in order."""
    return [ln for ln in text.split("\n") if not ln.startswith("#")]


def assigned(text, name):
    """The one value NAME= is given at the start of a line; it must occur exactly once."""
    vals = re.findall(rf"^{name}=(.*)$", text, re.M)
    assert len(vals) == 1, (name, vals)
    return vals[0]


def receipt_replay(text):
    """The replay dir's basename from the receipt's one PG-RESULT line."""
    rows = [ln for ln in text.split("\n") if ln.startswith("PG-RESULT ")]
    assert len(rows) == 1, len(rows)
    return Path(json.loads(rows[0][len("PG-RESULT "):])["replay_dir"]).name


class TheLauncher(unittest.TestCase):
    def test_the_replay_is_run_12_s(self):
        self.assertEqual(assigned(NEW.read_text(), "REPLAY"), receipt_replay(RECEIPT.read_text()))

    def test_the_fetch_is_run_11_s_bytes(self):
        self.assertEqual(assigned(NEW.read_text(), "FETCH_SHA"), hashlib.sha256(FETCH.read_bytes()).hexdigest())
        self.assertEqual(assigned(NEW.read_text(), "FETCH_SHA"), assigned(OLD.read_text(), "FETCH_SHA"))

    def test_the_output_is_its_own(self):
        self.assertEqual(assigned(NEW.read_text(), "OUT"), '"$D/b3-run12-reads.out"')

    def test_only_the_replay_and_the_output_differ_in_code(self):
        new, old = code_lines(NEW.read_text()), code_lines(OLD.read_text())
        self.assertEqual(len(new), len(old))
        diff = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual([a.split("=")[0] for a, _ in diff], ["REPLAY", "OUT"])
        self.assertEqual([b.split("=")[0] for _, b in diff], ["REPLAY", "OUT"])

    def test_a_typed_replay_is_caught(self):          # the mutant: run 11's replay dir left in
        text = NEW.read_text().replace(assigned(NEW.read_text(), "REPLAY"), "replay-20261203T152028Z")
        self.assertNotEqual(assigned(text, "REPLAY"), receipt_replay(RECEIPT.read_text()))


if __name__ == "__main__":
    unittest.main()
