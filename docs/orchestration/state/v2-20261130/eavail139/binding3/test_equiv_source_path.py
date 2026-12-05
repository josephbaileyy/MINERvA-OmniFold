#!/usr/bin/env python3
"""The REAL equivalence tool's source path (read b3-p-r1, BLOCKER 1; the director: run the real path, not a fake).

eavail139_equiv.main runs unmodified, with the deploy's REAL eavail139_patch.py: its load_protected (an O_NOATIME
read of the list), refuse_protected, source -> open_source -> fence_input. Only ROOT and the two unfold collector
modules are stand-ins, and the ROOT stand-in's TFile.Open raises a sentinel: reaching it proves the fence was loaded
in this process and let an unprotected omnifile through; a protected omnifile must be refused before it.

Linux only (O_NOATIME): it refuses to run elsewhere, never skips.
    docker run --rm -v <repo>:/w -w /w/docs/orchestration/state/v2-20261130/eavail139/binding3 \\
        s2r-standin:local python3 -B test_equiv_source_path.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(HERE))
import eavail139_equiv as eq  # noqa: E402

SENTINEL = "REACHED-ROOT-OPEN"


RUNNER = r"""
import sys, types
root = types.ModuleType("ROOT")
class TFile:
    @staticmethod
    def Open(path, mode):
        raise RuntimeError("REACHED-ROOT-OPEN " + path)
root.TFile = TFile
u2d = types.ModuleType("unfold_2d_omnifold_unbinned")
und = types.ModuleType("unfold_nd_omnifold_unbinned")
und.EXTRA_AXES = {"eavail": {}, "q3": {}, "W": {}}
sys.modules.update({"ROOT": root, "unfold_2d_omnifold_unbinned": u2d, "unfold_nd_omnifold_unbinned": und})
sys.path.insert(0, sys.argv[1])
import eavail139_equiv as eq
sys.exit(eq.main(sys.argv[2:]))
"""


def npz(path):
    rng = np.random.default_rng(1)
    d = {"axes": np.array(["eavail", "q3", "W"]), "MCgen": rng.random((6, 5)).astype(np.float32), "nedges": np.int64(5),
         "denom_nd": np.ones((2, 2, 2, 2, 2)), "eavail_pion_mass_mev": np.float64(139.57)}
    for i in range(5):
        d[f"edges_{i}"] = np.linspace(0, 1, 3)
    np.savez(path, **d)


class TestRealSourcePath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if getattr(os, "O_NOATIME", None) is None:
            raise AssertionError("no O_NOATIME here: run this file under Linux (see the docstring), it never skips")

    def run_main(self, protect_omnifile):
        with tempfile.TemporaryDirectory() as td:
            t = Path(td).resolve()
            prot = t / "prot" / "protected.npz"; prot.parent.mkdir(); prot.write_bytes(b"x")
            # read b3-p-r3: the omnifile in its own directory, so a refusal can only come from the INPUT fence (with it
            # beside the receipt, the output fence refused first and the input check went unexercised)
            omni = t / "omni" / "omni.root"; omni.parent.mkdir(); omni.write_bytes(b"root-bytes")
            (t / "ns").mkdir()
            listed = [str(prot)] + ([str(omni)] if protect_omnifile else [])
            pl = t / "protected-list.txt"; pl.write_text("# list\n" + "\n".join(listed) + "\n")
            pa, rd = t / "ns" / "p.npz", t / "ns" / "r.npz"
            npz(pa); npz(rd)
            argv = ["--patched", str(pa), "--patched-sha256", eq.sha256(pa), "--redump", str(rd),
                    "--redump-sha256", eq.sha256(rd), "--omnifile", str(omni), "--out", str(t / "ns" / "eq.json"),
                    "--protected-list", str(pl)]
            # one process per invocation, as in the job (the patch tool's fence is per process and remembers inodes)
            env = dict(os.environ, EAV139_ND=str(REPO / "nd-unfolding"))
            p = subprocess.run([sys.executable, "-B", "-c", RUNNER, str(HERE)] + argv, capture_output=True, text=True,
                               env=env, timeout=120)
            return p.returncode, json.loads(p.stdout.strip().splitlines()[-1]), (t / "ns" / "eq.json").exists()

    def test_the_fence_is_loaded_and_an_unprotected_omnifile_reaches_root_open(self):
        rc, body, wrote = self.run_main(protect_omnifile=False)
        self.assertEqual(rc, 2)
        self.assertIn(SENTINEL, body["refused"])              # the real fence ran, in this process, and passed
        self.assertFalse(wrote)

    def test_a_protected_omnifile_is_refused_before_root_open(self):
        rc, body, wrote = self.run_main(protect_omnifile=True)
        self.assertEqual(rc, 2)
        self.assertNotIn(SENTINEL, body["refused"])
        self.assertIn("PatchRefused", body["refused"])
        self.assertFalse(wrote)


if __name__ == "__main__":
    unittest.main(verbosity=2)
