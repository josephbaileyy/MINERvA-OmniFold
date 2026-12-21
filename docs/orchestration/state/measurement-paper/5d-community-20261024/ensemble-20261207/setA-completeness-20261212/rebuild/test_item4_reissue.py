"""item4_reissue.py's candidate writer and its refusals, on synthetic files (note-exec, 2026-12-21). Needs numpy.
Run: python -m unittest test_item4_reissue (from this directory)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("ITEM5_REPO") or HERE.parents[7])
sys.path.insert(0, str(HERE))
import item4_reissue as RI  # noqa: E402
import rebuild_lib as L  # noqa: E402


def shipped(root: Path, n: int = 4) -> tuple[Path, np.ndarray]:
    rng = np.random.default_rng(3)
    A = rng.normal(size=(n, n))
    V = A @ A.T
    p = root / "shipped.npz"
    np.savez_compressed(p, C_eavailW=V, row_index=np.arange(n, dtype=np.int64) * 2, cv_marginal=rng.random(n))
    return p, V


class WriteCandidate(unittest.TestCase):
    def test_only_C_changes(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            p, V = shipped(root)
            Vf = V + 1e-3 * np.eye(len(V))
            w = RI.write_candidate(p, Vf, root / "cand.npz")
            self.assertTrue(all(w.values()))
            with zipfile.ZipFile(root / "cand.npz") as z:
                self.assertEqual([i.filename for i in z.infolist()], [f"{m}.npy" for m in RI.MEMBERS])
            with np.load(p) as a, np.load(root / "cand.npz") as b:
                self.assertTrue(np.array_equal(a["row_index"], b["row_index"]))
                self.assertTrue(np.array_equal(a["cv_marginal"], b["cv_marginal"]))
                self.assertTrue(np.array_equal(b["C_eavailW"], Vf))
                self.assertFalse(np.array_equal(b["C_eavailW"], a["C_eavailW"]))

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            p, V = shipped(root)
            bad = V.copy()
            bad[0, 1] += 1e-9
            with self.assertRaises(L.Refused):                       # not exactly symmetric
                RI.write_candidate(p, bad, root / "a.npz")
            self.assertFalse((root / "a.npz").exists())
            with self.assertRaises(L.Refused):                       # shape differs
                RI.write_candidate(p, np.eye(3), root / "b.npz")
            (root / "c.npz").write_bytes(b"x")
            with self.assertRaises(L.Refused):                       # no overwrite
                RI.write_candidate(p, V, root / "c.npz")
            self.assertEqual((root / "c.npz").read_bytes(), b"x")
            q = root / "other.npz"
            np.savez_compressed(q, row_index=np.arange(4), C_eavailW=V, cv_marginal=np.ones(4))
            with self.assertRaises(L.Refused):                       # member order differs from the release
                RI.write_candidate(q, V, root / "d.npz")


class Driver(unittest.TestCase):
    def test_refuses_unless_material(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "i4.json").write_text(json.dumps({"replica_sha256": {}}))
            for v in ("unchanged", "UNDECIDED-FLOOR"):
                (root / "rule.json").write_text(json.dumps({"verdict": v}))
                r = subprocess.run([sys.executable, "item4_reissue.py", str(REPO), str(root), str(root / "x.npz"),
                                    "0" * 64, str(root / "i4.json"), str(root / "rule.json"), str(root / "out")],
                                   capture_output=True, text=True, cwd=str(HERE))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("nothing to reissue", r.stderr)
                self.assertFalse((root / "out").exists())


if __name__ == "__main__":
    unittest.main()
