"""C-REPRO in item2_rpd.py still refuses a 1e-6 perturbation of ONE replica after its bound moved to rtol 1e-9
(KI113-ITEM2-REPRO-TOL-1221 amendment 2, condition 3; note-exec, 2026-12-21).

The driver runs as a subprocess on the fetched RPD inputs, with every file symlinked except one replica of 1A, whose
xsec_flat is scaled by (1 + 1e-6). It must exit nonzero at C-REPRO and write no out JSON. Observed 2026-12-21
(rpd_1A_b4101): sigma 1F -6.153e-09 and 1N -1.792e-09 refused, a margin of ~6x; 1A's own sigma moves less than 1e-9. Needs numpy and the local
fetch (ITEM2_RPD_DIR, default ~/ibu-chi-data/ki113-rebuild/rpd); skipped without it. About 30 s. Run: python -m
unittest test_item2_repro (from this directory)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("ITEM5_REPO") or HERE.parents[7])
RPD = Path(os.environ.get("ITEM2_RPD_DIR") or Path.home() / "ibu-chi-data/ki113-rebuild/rpd")
EPS = 1e-6


@unittest.skipUnless(RPD.is_dir(), f"no RPD fetch at {RPD}")
class ReproRefusesPerturbedReplica(unittest.TestCase):
    def test_one_replica_scaled_1e6(self):
        files = sorted(p for p in RPD.rglob("*.npz"))
        reps = [p for p in files if p.name.startswith("rpd_1A_b") and not p.name.startswith("rpd_1A_b-")]
        self.assertTrue(reps, "no 1A replica in the fetch")
        target = reps[0]
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for p in files:
                q = root / p.relative_to(RPD)
                q.parent.mkdir(parents=True, exist_ok=True)
                if p == target:
                    with np.load(p, allow_pickle=True) as z:
                        arrs = {k: z[k] for k in z.files}
                    arrs["xsec_flat"] = arrs["xsec_flat"] * (1 + EPS)
                    np.savez(q, **arrs)
                else:
                    q.symlink_to(p)
            out = root / "out.json"
            r = subprocess.run([sys.executable, "item2_rpd.py", str(REPO), str(root), str(out)],
                               capture_output=True, text=True, cwd=str(HERE))
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("C-REPRO", r.stderr)
            self.assertIn("beyond 1e-09", r.stderr)
            self.assertFalse(out.exists())
            sys.stderr.write(f"\n[{target.name} x (1+{EPS:g})] {r.stderr.strip().splitlines()[-1]}\n")


if __name__ == "__main__":
    unittest.main()
