#!/usr/bin/env python3
"""Tests of completeness_139.py on test_measure_weights.py's small invented simulation. The released weights are not opened."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import completeness_139 as C  # noqa: E402
import test_measure_weights as T  # noqa: E402

M = C.M


class File(T.World):
    def setUp(self):
        super().setUp()
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d, pins, meta = Path(td.name), {}, json.loads(self.h["meta"])
        for name, a in (("table", self.t), ("weights", None), ("histogram", None)):
            p = self.d / f"{name}.npz"
            link = {"table_sha256": M.digest(self.d / "table.npz"), "product_identity_sha256": "x"} if a is None else {}
            np.savez(p, **(a or ({"w": self.w, "meta": json.dumps(link)} if name == "weights" else self.h | {"meta": json.dumps(meta | link)})))
            pins[name] = (p.name, M.digest(p))
        np.savez(self.d / "reported.npz", x=self.reported)
        records = M.RECORDS | {"reported": (str(self.d / "reported.npz"), M.digest(self.d / "reported.npz"))}
        for p in (mock.patch.object(M, "WEIGHTS", pins), mock.patch.object(M, "RECORDS", records), mock.patch.object(M.s1_assemble, "fine_map", lambda p: self.cells), mock.patch.object(M, "the_run", lambda raw, identity: {})):
            p.start()
            self.addCleanup(p.stop)
        with contextlib.redirect_stdout(io.StringIO()):
            M.main(["--weights-dir", str(self.d), "--out", str(self.d / "committed.json")])

    def go(self, out="c.npz", change=None):
        p = self.d / "committed.json"
        if change:
            d = json.loads(p.read_text())
            change(d)
            p = self.d / "changed.json"
            p.write_text(json.dumps(d))
        with mock.patch.object(C, "COMMITTED", (p, M.digest(p))), contextlib.redirect_stdout(io.StringIO()):
            return C.main(["--weights-dir", str(self.d), "--out", str(self.d / out)])

    def test_the_array(self):
        self.assertEqual(self.go(), 0)
        with np.load(self.d / "c.npz", allow_pickle=False) as z:
            self.assertEqual(sorted(z.files), ["completeness", "meta"])
            c, meta = z["completeness"], json.loads(str(z["meta"]))
        self.assertEqual((c.shape, c.dtype), (T.SHAPE, np.float64))
        some = np.isin(np.arange(c.size), self.t["fine_index"])
        np.testing.assert_allclose(c.ravel()[some], self.c[some], rtol=1e-14)    # the planted array, which the program doesn't get
        self.assertTrue(np.all(c.ravel()[~some] == 0))
        self.assertEqual(sorted(np.flatnonzero((c.ravel() != 1) & some)), [self.low, self.high])
        self.assertEqual((meta["definition"], meta["fine_cells_that_differ_from_1"], meta["fine_cells_with_events"]), ("139.57 MeV", 2, int(some.sum())))
        self.assertEqual(meta["program_sha256"], {n: M.digest(Path(C.__file__).parent / n) for n in ("completeness_139.py", "measure_weights.py")})
        self.go("again.npz")
        self.assertEqual(M.digest(self.d / "again.npz"), M.digest(self.d / "c.npz"))

    def test_another_measurement_or_place_is_refused(self):
        for n, (want, change) in enumerate((("in completeness", lambda d: d["completeness"].update(pairs=2)), ("in events", lambda d: d["events"].update(in_the_file=1)),
                                            ("in sixteen_cells", lambda d: d["sixteen_cells"].update(weights_type="float64")), ("in program_sha256", lambda d: d.update(program_sha256="0")),
                                            ("in inputs_sha256", lambda d: d["inputs_sha256"].clear()))):
            with self.subTest(want):
                self.assertRaisesRegex(SystemExit, want, self.go, f"r{n}.npz", change)
                self.assertFalse((self.d / f"r{n}.npz").exists())
        (self.d / "there.npz").write_text("x")
        for out in ("there.npz", "c.txt"):
            self.assertRaisesRegex(SystemExit, "must be a new .npz", self.go, out)

    def test_the_committed_record_is_the_pinned_one(self):
        p, want = C.COMMITTED
        self.assertEqual(M.digest(p), want)
        d = json.loads(p.read_text())
        self.assertEqual((d["program_sha256"], d["completeness"]["fine_cells_that_differ_from_1"]), (M.digest(M.__file__), 34))


for _n in [n for n in dir(T.World) if n.startswith("test_")]:                 # they run in their own file
    setattr(File, _n, None)


if __name__ == "__main__":
    unittest.main()
