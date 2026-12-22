#!/usr/bin/env python3
"""Tests of fd_gencmp139_recheck.py on the committed 135 arrays and changed copies of them (no 139 array is needed)."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fd_gencmp139 as F  # noqa: E402
import fd_gencmp139_recheck as K  # noqa: E402

READOUT = K.REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                    "gencmpH139-20261222/readout/recheck139.json")


class Recheck(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.files = {v: {"path": str(K.IN135[k]), "sha256": K.sha(K.IN135[k])} for k, v in K.REFS.items()}

    def go(self):
        (self.d / "refs.json").write_text(json.dumps({"files": self.files}))
        out, log = self.d / "o.json", io.StringIO()
        out.unlink(missing_ok=True)
        with contextlib.redirect_stdout(log):
            rc = K.main(["--refs", str(self.d / "refs.json"), "--out", str(out)])
        return rc, json.loads(out.read_text()) if out.exists() else None, log.getvalue()

    def changed(self, key, **scale):
        """A copy of a 135 array file with some arrays scaled, given as the 139 one."""
        with np.load(K.IN135[key], allow_pickle=True) as z:
            a = {k: z[k] for k in z.files}
        for k, f in scale.items():
            a[k] = a[k] * f
        np.savez(self.d / f"{key}.npz", **a)
        self.files[K.REFS[key]] = {"path": str(self.d / f"{key}.npz"), "sha256": K.sha(self.d / f"{key}.npz")}

    def test_the_135_arrays_give_the_135_numbers(self):
        rc, o, log = self.go()
        self.assertEqual(rc, 0, log)
        e, b = o["genie_hydrogen_error"], o["gibuu_bias"]
        self.assertEqual(e["139"], e["135 (reproduced)"])
        self.assertEqual((e["139"]["n_cells_above_one_third"], e["139"]["worst_cell"], round(e["139"]["worst_ratio"], 2)), (21, "J152", 1.41))
        self.assertEqual((b["n_cells"], b["139 shift over 135 sigma_c"]["worst_cell"]), (72, "J93"))
        self.assertAlmostEqual(b["139 shift over 135 sigma_c"]["max_abs"], 5.118411e-4, places=9)
        self.assertIn("135 analysis's reported cells", o["cells"])
        self.assertIn("MIXED", b["what"])

    def test_the_139_inputs_reach_the_results(self):
        self.changed("genie_h", sumw2_H1=4.0)
        self.changed("gibuu", xsec_H=0.5)
        rc, o, log = self.go()
        self.assertEqual(rc, 0, log)
        e, b = o["genie_hydrogen_error"], o["gibuu_bias"]
        self.assertAlmostEqual(e["139"]["worst_ratio"], 2 * e["135 (reproduced)"]["worst_ratio"], places=12)
        self.assertGreater(b["139 shift over 135 sigma_c"]["max_abs"], 0.1)
        self.assertFalse(b["139 shift over 135 sigma_c"]["within_bound"])

    def test_a_control_that_fails_writes_nothing(self):
        for key, field in (("nuwro", "sumw2_C12_frozen"), ("genie_h", "sumw2_H1"), ("gibuu", "xsec_H"), ("gibuu_alt", "xsec_H")):
            with self.subTest(key):
                self.changed(key, **{field: 1 + 1e-6})
                with mock.patch.dict(K.IN135, {key: self.d / f"{key}.npz"}):
                    rc, o, log = self.go()
                self.assertEqual((rc, o), (3, None))
                self.assertIn("not reproduced", log)

    def test_a_changed_139_file_stops(self):
        self.changed("gibuu", xsec_H=1.0)
        with (self.d / "gibuu.npz").open("ab") as fh:
            fh.write(b"x")
        rc, o, log = self.go()
        self.assertEqual((rc, o), (3, None))
        self.assertIn("not the file refs.json names", log)

    def test_the_note_quotes_the_committed_readout(self):
        o, note = json.loads(READOUT.read_text()), F.AT_139["labels"]
        e, b = o["genie_hydrogen_error"]["139"], o["gibuu_bias"]["139 shift over 135 sigma_c"]
        self.assertIn(f"{e['n_cells_above_one_third']} cells above 1/3, worst {e['worst_ratio']:.2f}", note)
        self.assertIn(f"at most {b['max_abs']:.1e}".replace("e-0", "e-"), note)
        self.assertEqual(o["script_sha256"], K.sha(K.__file__))


if __name__ == "__main__":
    unittest.main()
