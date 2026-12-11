"""The committed control manifest and fetch list are exactly what make_control_manifest.py makes from the committed
pilot-c submit fetch receipt. Run: python3 -I -B test_control_manifest.py"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parent / "pilot-c-run-20261209" / "submit-fetch-20261210T093229Z" / "s.out"
sys.path.insert(0, str(HERE))

import second_reader as r  # noqa: E402


class ControlManifest(unittest.TestCase):
    def test_the_committed_files_are_the_generators(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_control_manifest.py"), str(RECEIPT), d],
                               capture_output=True, text=True)
            self.assertEqual((0, "5 A + 3 B members, 22 files\n"), (p.returncode, p.stdout))
            for name in ("control-manifest-A.tsv", "control-manifest-B.tsv", "control-fetch.sha256"):
                self.assertEqual((HERE / name).read_bytes(), (Path(d) / name).read_bytes(), name)

    def test_the_reader_parses_it_and_every_file_it_names_is_fetched(self):
        rows_a = r.manifest_rows((HERE / "control-manifest-A.tsv").read_bytes(), "A")
        rows_b = r.manifest_rows((HERE / "control-manifest-B.tsv").read_bytes(), "B")
        rows = rows_a + rows_b
        fetch = dict(line.split("  ")[::-1] for line in (HERE / "control-fetch.sha256").read_text().splitlines())
        self.assertEqual((5, 3), (len(rows_a), len(rows_b)))
        for row in rows:
            for k in ("product", "side", "column"):
                if row[k] != "-":
                    self.assertEqual(fetch[row[k]], row[f"{k}_sha256"])
        self.assertIn("table/of_inputs_5d.table.npz", fetch)
        self.assertEqual(22, len(fetch))


if __name__ == "__main__":
    unittest.main()
