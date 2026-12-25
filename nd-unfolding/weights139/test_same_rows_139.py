#!/usr/bin/env python3
"""Tests of same_rows_139.py: python3 -B nd-unfolding/weights139/test_same_rows_139.py (made-up columns; the committed record is the real one)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import same_rows_139 as S

N = 1000


class Rows(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        g = np.random.default_rng(1)
        self.v = {c: g.uniform(0, 9, N).astype(np.float32) for c in S.COLUMNS}
        self.meta = {"definition": "139", "input_npz_sha256": S.EVENTS_SHA}

    def run_main(self, v2=None, v1=None, meta=None, **change):
        a, b, out = self.dir / "v1.npz", self.dir / "v2.npz", self.dir / "o.json"
        np.savez(a, **(v1 or self.v))
        np.savez(b, meta=np.array(json.dumps(meta or self.meta)), **(v2 or self.v))
        first = {"rows": N, "rows_equal": N}
        with mock.patch.multiple(S, **({"ROWS": N, "V1_SHA": S.digest(a), "V2_SHA": S.digest(b), "first_step": lambda p: first} | change)), \
                contextlib.redirect_stdout(io.StringIO()):
            S.main(["--v1", str(a), "--v2", str(b), "--out", str(out)])
        return json.loads(out.read_text())

    def test_equal_columns(self):
        r = self.run_main()
        self.assertEqual((r["verdict"], r["step_2_version_1_to_version_2"]["rows_equal_in_both"]), ("SAME-ROWS-SAME-ORDER", N))
        self.assertEqual((r["step_2_version_1_to_version_2"]["distinct_pairs"], r["step_2_version_1_to_version_2"]["neighboring_rows_with_the_same_pair"]), (N, 0))

    def test_one_changed_value_and_two_swapped_rows(self):
        for c in S.COLUMNS:
            v2 = {k: x.copy() for k, x in self.v.items()}
            v2[c][7] = np.nextafter(v2[c][7], np.float32(99))
            (self.dir / "o.json").unlink(missing_ok=True)
            r = self.run_main(v2)
            self.assertEqual((r["verdict"], r["step_2_version_1_to_version_2"]["rows_equal"][c], r["step_2_version_1_to_version_2"]["rows_equal_in_both"]),
                             ("NOT-EXACT", N - 1, N - 1))
        (self.dir / "o.json").unlink()
        order = np.r_[1, 0, 2:N]
        r = self.run_main({k: x[order] for k, x in self.v.items()})
        self.assertEqual((r["verdict"], r["step_2_version_1_to_version_2"]["rows_equal_in_both"]), ("NOT-EXACT", N - 2))

    def test_equal_neighbors_are_counted(self):
        v = {k: x.copy() for k, x in self.v.items()}
        for x in v.values():
            x[5] = x[4]
        r = self.run_main(v, v)["step_2_version_1_to_version_2"]
        self.assertEqual((r["distinct_pairs"], r["neighboring_rows_with_the_same_pair"]), (N - 1, 1))

    def test_other_files_and_columns_are_refused(self):
        for change, text in (({"V1_SHA": "0" * 64}, "v1.npz: another"), ({"V2_SHA": "0" * 64}, "v2.npz: another"), ({"ROWS": N + 1}, "rows, not")):
            with self.assertRaisesRegex(S.Stop, text):
                self.run_main(**change)
        with self.assertRaisesRegex(S.Stop, "event file"):
            self.run_main(meta=self.meta | {"definition": "135"})
        with self.assertRaisesRegex(S.Stop, "event file"):
            self.run_main(meta=self.meta | {"input_npz_sha256": "0" * 64})
        with self.assertRaisesRegex(S.Stop, "finite single-precision"):
            self.run_main({k: x.astype(float) for k, x in self.v.items()})
        with self.assertRaisesRegex(S.Stop, "finite single-precision"):
            self.run_main(self.v | {"truth_pz": np.full(N, np.nan, np.float32)})
        self.assertFalse((self.dir / "o.json").exists())
        (self.dir / "o.json").write_text("x")
        with self.assertRaisesRegex(S.Stop, "overwrite"):
            self.run_main()

    def test_the_committed_record(self):
        r = S.first_step(S.REPO / S.RECORD)
        self.assertEqual((r["rows_equal"], r["two_dimensional_weights_sha256"]), (32849103, "bf452352da52f12a2788f76c4caf9e8402600ba06d352fc99e9344d87367b108"))
        good = (S.REPO / S.RECORD).read_text()
        for old, new in ((S.V1_SHA, "0" * 64), ('"verdict": "SAME-ROWS-SAME-ORDER"', '"verdict": "NOT-EXACT"'), ('"exact_equal_float32": 32849103', '"exact_equal_float32": 32849102'),
                         ('"all_rows_exact_float32": true', '"all_rows_exact_float32": false')):
            self.assertIn(old, good)
            p = self.dir / "same.out"
            p.write_text(good.replace(old, new))
            with self.assertRaisesRegex(S.Stop, "another sha256"):
                S.first_step(p)
            with mock.patch.object(S, "RECORD_SHA", S.digest(p)), self.assertRaisesRegex(S.Stop, "isn't exact"):
                S.first_step(p)


if __name__ == "__main__":
    unittest.main()
