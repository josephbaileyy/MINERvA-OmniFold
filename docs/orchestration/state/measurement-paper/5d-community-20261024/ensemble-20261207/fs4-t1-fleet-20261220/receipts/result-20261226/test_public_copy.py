"""Tests of public_copy.py with made-up reports, and of the committed copy itself."""
import hashlib
import json
import unittest
from pathlib import Path

import public_copy as p

HERE = Path(__file__).resolve().parent


def report(**b):
    return {"a": [1, 0, 0.25, True, None], "g4": {"b": {"n": 40, "sigma_abs": [1.5e-40 * (i + 1) for i in range(153)], **b}}, "z": "end \u00e9"}


def run(d, indent=1):
    raw = json.dumps(d, indent=indent).encode()
    return raw, p.copy(raw, hashlib.sha256(raw).hexdigest())


class Copy(unittest.TestCase):
    def test_only_the_field_changes(self):
        for indent in (None, 1):
            raw, out = run(report(), indent)
            i, j = raw.index(b'"sigma_abs"'), raw.index(b"]", raw.index(b'"sigma_abs"')) + 1
            k = out.index(b'"sigma_abs"')
            self.assertEqual(raw[:i], out[:k])
            self.assertTrue(out.endswith(raw[j:]))
            self.assertEqual(json.loads(out)["g4"]["b"]["sigma_abs"], p.TEXT)
            self.assertNotIn(b"e-40", out)

    def stops(self, d, why):
        with self.assertRaisesRegex(p.Stop, why):
            run(d)

    def test_it_stops(self):
        d = report()
        del d["g4"]["b"]["sigma_abs"]
        self.stops(d, "153 numbers")
        self.stops(report(sigma_abs=[1e-40] * 152), "153 numbers")
        self.stops(report(sigma_abs="gone"), "153 numbers")
        self.stops({**report(), "sigma_abs": [1.0]}, "exactly once")
        self.stops(report(other=[0.1, -3e-39]), "size of a cross section")
        with self.assertRaisesRegex(p.Stop, "not the bound report"):
            p.copy(json.dumps(report()).encode())

    def test_the_committed_copy(self):
        raw = (HERE / "fs4t1-readout-main.public-copy.json.txt").read_bytes()
        self.assertIn(hashlib.sha256(raw).hexdigest(), (HERE / "README.md").read_text())
        d = json.loads(raw)
        self.assertEqual(d["g4"]["b"]["sigma_abs"], p.TEXT)
        self.assertFalse(any(0 < abs(x) < p.TINY for x in p.numbers(d)))


if __name__ == "__main__":
    unittest.main()
