"""The release verifier's (B) gap, CLOSED (DIR-RULING-RELEASE-B-GAP-1218).

eav139 proved the gap with a planted test (eav139-notes/d02-f0-class-verify/test_f0_release_verifier_gap.py, a65ed7de,
2026-12-18). Two F0 (B) members whose side files record definition 139 and another input npz gave exit 0 and
C-COMPLETE PASS; the control (an emptied code_sha256) gave exit 3. This is that test with its gap assertions FLIPPED:
the same plants now fail C-COMPLETE (exit 3), one subtest per planted field, and the control is unchanged.

    python3 -B test_release_b_gap.py
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ensemble_class_verify as base  # noqa: E402

F0 = "closure and coverage (F0, 8,545)"


class Planted(base.Fixture):
    """base.Fixture's (B) product, its side file rewritten with ``PLANT`` (eav139's WrongDefinitionF0)."""
    PLANT = {"definition": "139", "input_npz_sha256": "f" * 64}

    def b_product(self, where, name, i, job="1000", per_run=True):
        out = super().b_product(where, name, i, job, per_run)
        p = where / base.cap.SIDE_DIR / out["side"]
        side = dict(base.np.load(p, allow_pickle=False))
        meta = json.loads(str(side["meta"]))
        meta.update(self.PLANT)
        p.unlink()
        side["meta"] = base.data.meta_array(meta)
        out["side_sha256"] = base.common.write_npz_x(p, side)
        return out


def planted(plant):
    return type("Planted", (Planted,), {"PLANT": plant})


class T3F0TheReleaseVerifierGapIsClosed(unittest.TestCase):
    def run_f0(self, cls, mode="reproduction"):
        d = Path(tempfile.mkdtemp(prefix="f0gap-"))
        try:
            f = cls(d, F0, 2, "B", mode)
            reps = f.write_repeats(f.add_member(f.rows[0]["member"], 0, node="nid00200", attempt="w0", register=False))
            p, rep = f.run(repeats=reps)
            side = json.loads(str(base.common.read_npz_hashed(f.root / f.rows[0]["side"])[1]["meta"]))
            return p, rep, side
        finally:
            shutil.rmtree(d)

    def test_f0_is_a_b_class_of_the_release_verifier(self):
        self.assertEqual(base.v.KIND[F0], "B")

    def test_eav139s_plant_now_fails(self):
        """eav139's exact plant: definition 139 AND another input npz. Before the fix: exit 0, C-COMPLETE PASS."""
        p, rep, side = self.run_f0(Planted)
        self.assertEqual((side["definition"], side["input_npz_sha256"]), ("139", "f" * 64))   # the plant took
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertEqual(len(rep["failed"]), 2)

    def test_each_planted_field_alone_fails(self):
        for plant, needle in (({"definition": "139"}, "the side file's definition '139'"),
                              ({"input_npz_sha256": "f" * 64}, "is not the input table's")):
            for mode in ("reproduction", "reference-free"):
                with self.subTest(plant=plant, mode=mode):
                    p, rep, side = self.run_f0(planted(plant), mode)
                    self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
                    self.assertFalse(rep["C-COMPLETE"]["pass"])
                    for why in rep["failed"].values():
                        self.assertIn(needle, why)

    def test_the_unplanted_control_passes(self):
        p, rep, side = self.run_f0(planted({}))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"] and rep["C-REPEAT"]["pass"])

    def test_control_the_same_plant_on_a_checked_field_fails(self):
        """eav139's control, unchanged: the side file's code_sha256 is checked (C-SAMECODE), so emptying it fails."""
        p, rep, side = self.run_f0(planted({"code_sha256": {}}))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])


if __name__ == "__main__":
    unittest.main()
