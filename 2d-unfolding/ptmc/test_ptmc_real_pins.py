"""PTMC-BINDING-3: every CONST pin whose target is a committed file equals the real file's sha256, with CONST
unpatched (the fixture-scale scorer test patches CONST, so it never exercised these values).

The inverse check: the CENTRAL_MARKER_SHA that b216af90 shipped (the npz sha the marker records inside itself) must
not equal the committed marker's own bytes. That is the value on which the score of 2026-12-01 STOPped."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

B216_CENTRAL_MARKER_SHA = "929d0e78011ead72e9677a05bad06eec80e914e181c8d02f94bbdea1c43b76f4"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def committed(rel: str) -> bytes:
    """The file's bytes as committed at HEAD (not the worktree), so a local edit cannot pass the test."""
    return subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], capture_output=True, check=True).stdout


class RealPins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import ptmc_score as S
        except Exception as e:  # numpy is the scorer's only import at module level; ROOT is not
            raise unittest.SkipTest(f"cannot import ptmc_score: {e}")
        cls.S = S

    def pins(self):
        S = self.S
        return {"CENTRAL_MARKER_SHA": S.CENTRAL_MARKER, "CELLS_SHA": S.CELLS, "READOUT_SHA": S.READOUT}

    def test_every_committed_file_pin_equals_the_real_file(self):
        for key, rel in self.pins().items():
            got = hashlib.sha256(committed(rel)).hexdigest()
            self.assertEqual(self.S.CONST[key], got, f"{key} vs {rel}")
            self.assertEqual(sha(REPO / rel), got, f"the worktree's {rel} differs from HEAD")

    def test_no_other_const_sha_targets_a_committed_file_unchecked(self):
        """Every 64-hex CONST value is either checked here or is a declared fetched-input pin (the pre-flight's)."""
        hexes = {k for k, v in self.S.CONST.items() if isinstance(v, str) and len(v) == 64
                 and all(c in "0123456789abcdef" for c in v)}
        self.assertEqual(hexes - set(self.pins()), {"E_R_SHA", "PUB_SHA", "ROWS_SHA"})

    def test_inverse_the_b216af90_value_fails_on_the_real_marker(self):
        real = hashlib.sha256(committed(self.S.CENTRAL_MARKER)).hexdigest()
        self.assertNotEqual(B216_CENTRAL_MARKER_SHA, real)
        self.assertIn(B216_CENTRAL_MARKER_SHA, committed(self.S.CENTRAL_MARKER).decode())  # the npz sha it records



class Preflight(unittest.TestCase):
    """ptmc_preflight_inputs.py on the scorer's own fixture (test_ptmc_score.Products): it must PASS where the scorer's
    input checks pass, and FAIL wherever the scorer STOPs on an input (Grok read 1 on BINDING-3, MAJOR 1 and 2)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        if importlib.util.find_spec("ROOT") is None:
            raise unittest.SkipTest("needs PyROOT (the scorer's fixture writes ROOT files)")

    def run_both(self, p):
        import io
        from contextlib import redirect_stdout
        from unittest import mock
        import ptmc_preflight_inputs as PF
        import ptmc_score as S
        argv = ["--tree", str(p.tree), "--d4", str(p.d4), "--repo", str(p.repo), "--rows", str(p.rows),
                "--rows-sha256", sha(p.rows), "--pins", str(p.pins)]
        saved = list(sys.path)
        for m in ("ref_c2c1_read", "ref_c2c1", "oofvc_lib", "reported_cells"):
            sys.modules.pop(m, None)
        buf = io.StringIO()
        try:
            with mock.patch.dict(S.CONST, p.K), redirect_stdout(buf):
                rc = PF.main(argv)
        finally:
            sys.path[:] = saved
        src, rec = p.score()
        return rc, buf.getvalue(), src, rec

    def products(self):
        from test_ptmc_score import Products
        return Products(delta_scale=0.05)

    def test_a_clean_fixture_passes_and_the_scorer_reads(self):
        rc, out, src, rec = self.run_both(self.products())
        self.assertEqual(rc, 0, out)
        self.assertNotIn("FAIL", out)
        self.assertEqual(out.count("PASS"), 7)
        self.assertEqual(src, 0, rec)
        labels = {"C-PINS/C-IN check_bytes (tree, own, rows, driver edges)", "C-CELLS committed cells.root",
                  "C-D4 committed central marker", "C-D4 staging manifest (d4_manifest)", "C-IN publication 000",
                  "C-IN E_R 001", "C-D4 products bound to markers and the readout"}
        self.assertEqual(out.splitlines(), [f"PASS {x}" for x in sorted(labels, key=out.index)])  # nothing else printed

    def test_a_marker_field_mismatch_fails_where_the_scorer_stops(self):
        p = self.products()
        mk = next(p.repo.rglob("c2_replica_b1.done"))
        d = json.loads(mk.read_text())
        d["sha256"] = "0" * 64
        mk.write_text(json.dumps(d))
        rc, out, src, rec = self.run_both(p)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL C-D4 products", out)
        self.assertEqual(src, 3, rec)

    def test_a_symlinked_or_extra_product_fails_where_the_scorer_stops(self):
        for how in ("symlink", "extra"):
            p = self.products()
            if how == "symlink":
                t = p.d4 / "c2_replica_b2.npz"
                real = p.tmp / "real_b2.npz"
                t.rename(real)
                t.symlink_to(real)
            else:
                (p.d4 / "stray.txt").write_text("x")
            rc, out, src, rec = self.run_both(p)
            self.assertEqual(rc, 1, how)
            self.assertIn("FAIL C-D4 staging manifest", out, how)
            self.assertEqual(src, 3, (how, rec))

    def test_a_wrong_ref_root_fails_where_the_scorer_stops(self):
        p = self.products()
        m = json.loads((p.d4 / "manifest.json").read_text())
        m["ref_root"] = "/r"
        (p.d4 / "manifest.json").write_text(json.dumps(m))
        rc, out, src, rec = self.run_both(p)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL C-D4 staging manifest", out)
        self.assertEqual(src, 3, rec)

    def test_a_stale_own_pin_fails_where_the_scorer_stops(self):
        p = self.products()
        pins = json.loads(p.pins.read_text())
        pins["own"]["ptmc_score.py"] = "0" * 64
        p.pins.write_text(json.dumps(pins))
        rc, out, src, rec = self.run_both(p)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL C-PINS/C-IN check_bytes", out)
        self.assertEqual(src, 3, rec)

    def test_an_unexpected_error_fails_never_passes(self):
        p = self.products()
        next(p.repo.rglob("readout.json")).unlink()   # sha256() then raises FileNotFoundError, not Stop
        rc, out, src, rec = self.run_both(p)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL C-D4 products", out)
        self.assertEqual(src, 3, rec)

    def test_a_clean_absence_passes_as_the_scorer_accepts_it(self):
        p = self.products()
        p.mark_absent("c2_replica_b3.npz")
        rc, out, src, rec = self.run_both(p)
        self.assertEqual(rc, 0, out)
        self.assertNotEqual(src, 3, rec)


if __name__ == "__main__":
    unittest.main()
