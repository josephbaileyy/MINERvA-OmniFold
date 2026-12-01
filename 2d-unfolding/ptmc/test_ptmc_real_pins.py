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


if __name__ == "__main__":
    unittest.main()


class Preflight(unittest.TestCase):
    """ptmc_preflight_inputs.py: PASS/FAIL per pin on a temporary d4, with CONST pointed at it."""

    def setUp(self):
        import tempfile
        from unittest import mock
        import ptmc_score as S
        self.t = Path(tempfile.mkdtemp(prefix="ptmc-pf-")).resolve()
        d4 = self.t / "d4"
        d4.mkdir()
        files = {"000_cov_ptpl_minerva_inclusive_6GeV.root": b"pub", "001_xsec.root": b"er", "c2_central.npz": b"c"}
        for n, b in files.items():
            (d4 / n).write_bytes(b)
        (d4 / "manifest.json").write_text(json.dumps({"schema": "x", "ref_root": "/r", "absent": [], "copied": {
            n: {"src": "/r/" + n, "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)} for n, b in files.items()}}))
        (self.t / "rows.npz").write_bytes(b"rows")
        p = {"ROWS_SHA": hashlib.sha256(b"rows").hexdigest(), "PUB_SHA": hashlib.sha256(b"pub").hexdigest(),
             "E_R_SHA": hashlib.sha256(b"er").hexdigest()}
        self.patch = mock.patch.dict(S.CONST, p)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def run_pf(self):
        import io
        from contextlib import redirect_stdout
        import ptmc_preflight_inputs as PF
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = PF.main(["--d4", str(self.t / "d4"), "--rows", str(self.t / "rows.npz"), "--repo", str(REPO)])
        return rc, buf.getvalue()

    def test_all_pass(self):
        rc, out = self.run_pf()
        self.assertEqual(rc, 0, out)
        self.assertEqual(out.count("PASS"), 7)
        self.assertNotIn("FAIL", out)

    def test_a_tampered_product_fails(self):
        (self.t / "d4" / "001_xsec.root").write_bytes(b"other")
        rc, out = self.run_pf()
        self.assertEqual(rc, 1)
        self.assertIn("FAIL E_R_SHA", out)
        self.assertIn("FAIL D4_MANIFEST", out)

    def test_a_missing_manifest_refuses(self):
        (self.t / "d4" / "manifest.json").unlink()
        rc, out = self.run_pf()
        self.assertEqual(rc, 2)

    def test_an_absent_product_fails(self):
        m = json.loads((self.t / "d4" / "manifest.json").read_text())
        m["absent"] = ["c2_replica_b1.npz"]
        (self.t / "d4" / "manifest.json").write_text(json.dumps(m))
        rc, out = self.run_pf()
        self.assertEqual(rc, 1)
        self.assertIn("FAIL D4_MANIFEST", out)
