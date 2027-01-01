#!/usr/bin/env python3
"""Compiles test_c6a_columns.cpp with warnings as errors against the stand-in for CVUniverse, and runs it."""
import os, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class Cpp(unittest.TestCase):
    def test_columns_header(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["g++", "-std=c++14", "-Wall", "-Wextra", "-Werror", "-I" + HERE + "/mock", "-I" + HERE + "/../src", "-o", d + "/t", HERE + "/test_c6a_columns.cpp"], check=True)
            out = subprocess.run([d + "/t"], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual([out[-1], len(set(out[:-1]))], ["PASS", 60])


if __name__ == "__main__":
    unittest.main()
