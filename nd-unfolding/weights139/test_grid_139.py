#!/usr/bin/env python3
"""Tests of grid_139.py on test_measure_weights.py's small invented simulation. The released weights are not opened."""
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
import grid_139 as C  # noqa: E402
import test_measure_weights as T  # noqa: E402

M = C.M


class File(T.World):
    def setUp(self):
        super().setUp()
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d, pins, meta = Path(td.name), {}, json.loads(self.h["meta"])
        meta["normalization"]["input_npz_sha256"] = "e" * 64
        for name, a in (("table", self.t), ("weights", None), ("histogram", None)):
            p = self.d / f"{name}.npz"
            link = {"input_npz_sha256": "e" * 64} | ({"table_sha256": M.digest(self.d / "table.npz"), "product_identity_sha256": "x"} if a is None else {})
            np.savez(p, **(a and a | {"meta": json.dumps(link)} or ({"w": self.w, "meta": json.dumps(link)} if name == "weights" else self.h | {"meta": json.dumps(meta | link)})))
            pins[name] = (p.name, M.digest(p))
        np.savez(self.d / "reported.npz", x=self.reported)
        with np.load(M.REPO / M.RECORDS["constants"][0]) as z:                    # the real one, but with this small simulation's nucleons, exposure and cells
            self.k = {n: z[n] for n in z.files} | {"n_nucleons": np.array(3e30), "data_pot": np.array(1e21), "fine_to_cell": self.cells.astype(np.int32)}
        np.savez(self.d / "constants.npz", **self.k)
        records = M.RECORDS | {"constants": (str(self.d / "constants.npz"), M.digest(self.d / "constants.npz")), "reported": (str(self.d / "reported.npz"), M.digest(self.d / "reported.npz"))}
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
            self.assertEqual(sorted(z.files), sorted(["completeness", "meta", "flux", "data_pot", "n_nucleons", "cm2_per_m2", "volume", "fine_to_cell", *(f"edges_{i}" for i in range(5))]))
            c, meta, got = z["completeness"], json.loads(str(z["meta"])), {n: z[n] for n in z.files}
        for n in C.COPIED:
            self.assertEqual((got[n].dtype, got[n].tobytes()), (self.k[n].dtype, self.k[n].tobytes()), n)
        y = np.bincount(self.t["fine_index"][some_rows := self.t["fine_index"] >= 0], self.exact[some_rows], c.size)                  # a user's sum, from this file alone
        y = np.divide(y, c.ravel(), out=np.zeros(c.size), where=c.ravel() > 0) * got["cm2_per_m2"] / (got["flux"][0] * got["n_nucleons"] * got["data_pot"])
        np.testing.assert_allclose([y[got["fine_to_cell"] == j].sum() for j in range(16)], self.reported, rtol=1e-12)
        self.assertEqual((meta["event_file_sha256"], meta["copied_bit_for_bit_from_constants_npz"]), ("e" * 64, list(C.COPIED)))
        self.assertEqual((c.shape, c.dtype), (T.SHAPE, np.float64))
        some = np.isin(np.arange(c.size), self.t["fine_index"])
        np.testing.assert_allclose(c.ravel()[some], self.c[some], rtol=1e-14)    # the planted array, which the program doesn't get
        self.assertTrue(np.all(c.ravel()[~some] == 0))
        self.assertEqual(sorted(np.flatnonzero((c.ravel() != 1) & some)), [self.low, self.high])
        self.assertEqual((meta["definition"], meta["completeness"]["fine_cells_that_differ_from_1"], meta["completeness"]["fine_cells_with_events"]), ("139.57 MeV", 2, int(some.sum())))
        self.assertEqual(meta["program_sha256"], {n: M.digest(Path(C.__file__).parent / n) for n in ("grid_139.py", "measure_weights.py")})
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

    def test_a_constant_that_is_not_version_2s_is_refused(self):
        """``shared`` alone: with these files the measurement itself would stop for some of them before."""
        def world(**change):
            np.savez(self.d / "k.npz", **(self.k | change))
            return mock.patch.dict(M.RECORDS, constants=(str(self.d / "k.npz"), ""))
        with world():
            self.assertEqual(C.shared(self.d)[1], "e" * 64)
        cells, volume = self.k["fine_to_cell"].copy(), self.k["volume"].copy()
        cells[self.high], volume[5] = -1, volume[5] * (1 + 1e-15)
        for want, change in (("number of nucleons", {"n_nucleons": 3.1e30}), ("exposure", {"data_pot": 1.1e21}), ("unit", {"cm2_per_m2": 1e-4}), ("volumes", {"volume": volume}), ("sixteen cells", {"fine_to_cell": cells})):
            with self.subTest(want), world(**{k: np.asarray(v) for k, v in change.items()}):
                self.assertRaisesRegex(SystemExit, f"the {want}: not the same", C.shared, self.d)
        for name in M.WEIGHTS:
            with self.subTest(name):
                with np.load(self.d / f"{name}.npz") as z:
                    a = {n: z[n] for n in z.files}
                np.savez(self.d / "other.npz", **a | {"meta": json.dumps(json.loads(str(a["meta"])) | {"input_npz_sha256": "f" * 64})})
                with mock.patch.dict(M.WEIGHTS, {name: ("other.npz", "")}):
                    self.assertRaisesRegex(SystemExit, "the event file: not the same", C.shared, self.d)

    def test_the_committed_record_is_the_pinned_one(self):
        p, want = C.COMMITTED
        self.assertEqual(M.digest(p), want)
        d = json.loads(p.read_text())
        self.assertEqual((d["program_sha256"], d["completeness"]["fine_cells_that_differ_from_1"]), (M.digest(M.__file__), 34))


for _n in [n for n in dir(T.World) if n.startswith("test_")]:                 # they run in their own file
    setattr(File, _n, None)


if __name__ == "__main__":
    unittest.main()
