#!/usr/bin/env python3
"""Tests for make_fine_inputs.py and make_remote_a0n.py (local only).

Run: python3 -I test_make_remote_a0n.py
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MR, MF = load("make_remote_a0n"), load("make_fine_inputs")


class TestBuilders(unittest.TestCase):
    def test_committed_remote_is_a_fresh_build(self):
        self.assertEqual((HERE / "a0n-remote.py").read_text(), MR.build(REPO))

    def test_remote_parses_as_36(self):
        ast.parse((HERE / "a0n-remote.py").read_text(), feature_version=(3, 6))

    def test_fine_map_pin_read_from_s1_assemble(self):
        pin = MR.fine_map_pin(REPO)
        self.assertEqual(hashlib.sha256((HERE / "fine_map_int32le.bin").read_bytes()).hexdigest(), pin)

    def test_fine_inputs_recompute_from_committed_sources(self):
        fm, vol, pin = MF.build(REPO)
        self.assertEqual(fm, (HERE / "fine_map_int32le.bin").read_bytes())
        self.assertEqual(vol, (HERE / "fine_volume_f64le.bin").read_bytes())
        self.assertEqual(len(fm), 4 * 65856)
        self.assertEqual(len(vol), 8 * 65856)

    def test_build_refuses_a_wrong_fine_map(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for f in MR.INPUTS + ("make_remote_a0n.py",):
                shutil.copy2(HERE / f, d / f)
            b = d / "fine_map_int32le.bin"
            raw = bytearray(b.read_bytes())
            raw[0] ^= 1
            b.write_bytes(bytes(raw))
            spec = importlib.util.spec_from_file_location("mr_copy", d / "make_remote_a0n.py")
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            with self.assertRaisesRegex(SystemExit, "not s1_assemble.FINE_MAP_SHA256"):
                m.build(REPO)

    def test_remote_embeds_exact_inputs(self):
        text = (HERE / "a0n-remote.py").read_text()
        for f in MR.INPUTS:
            self.assertIn(f'"{f}": "{hashlib.sha256((HERE / f).read_bytes()).hexdigest()}"', text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
