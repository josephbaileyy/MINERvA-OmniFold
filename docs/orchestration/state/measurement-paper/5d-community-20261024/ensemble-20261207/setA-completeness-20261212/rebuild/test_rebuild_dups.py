"""Duplicate-basename refusal in rebuild_lib.index_unique and in the item (2) and item (4) drivers (note-exec,
2026-12-21, at ibu-chi's gate). Each driver runs as a subprocess on an input directory that holds one file twice. It must
exit nonzero, naming both copies, before it reads any file content. Requires numpy; run: python -m unittest
test_rebuild_dups (from this directory)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("ITEM5_REPO") or HERE.parents[7])
sys.path.insert(0, str(HERE))
import rebuild_lib as L  # noqa: E402


def two_copies(root: Path, rel: str, name: str) -> tuple[Path, Path]:
    a, b = root / rel / name, root / "copy" / name
    for p in (a, b):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"not an npz: the refusal must come before any read")
    return a, b


class IndexUnique(unittest.TestCase):
    def test_unique_and_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "x").mkdir()
            (root / "x" / "a.npz").write_bytes(b"1")
            (root / "x" / "b.npz").write_bytes(b"2")
            self.assertEqual(sorted(L.index_unique(root)), ["a.npz", "b.npz"])
            a, b = two_copies(root, "y", "a2.npz")
            with self.assertRaises(L.Refused) as cm:
                L.index_unique(root)
            self.assertIn(str(a), str(cm.exception))
            self.assertIn(str(b), str(cm.exception))


class Drivers(unittest.TestCase):
    def run_driver(self, argv):
        return subprocess.run([sys.executable, *argv], capture_output=True, text=True, cwd=str(HERE))

    def test_item2_refuses_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a, b = two_copies(root, "dumps", "lat_1A.npz")
            r = self.run_driver(["item2_rpd.py", str(REPO), str(root), str(root / "out.json")])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("occurs twice", r.stderr)
            self.assertIn(str(a), r.stderr)
            self.assertIn(str(b), r.stderr)
            self.assertFalse((root / "out.json").exists())

    def test_item4_refuses_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            a, b = two_copies(root, "rb", "res_boot_7.npz")
            r = self.run_driver(["item4_cz.py", str(REPO), str(root), str(root / "none.npz"), "0" * 64,
                                 str(root / "out.json")])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("occurs twice", r.stderr)
            self.assertIn(str(a), r.stderr)
            self.assertIn(str(b), r.stderr)
            self.assertFalse((root / "out.json").exists())


if __name__ == "__main__":
    unittest.main()
