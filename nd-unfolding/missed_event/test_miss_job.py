#!/usr/bin/env python3
"""Tests of miss_job.py on made-up files: python3 -I -B test_miss_job.py"""
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import miss_job as mj  # noqa: E402

mm = mj.mm
ORDER = np.array([2, 0, 3, 1, 6, 7, 5, 4])           # the truth list's rows of the two playlists


class MissJob(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.bank = self.d / "bank"
        self.bank.mkdir()
        gen = np.arange(40, dtype=np.float32).reshape(8, 5)
        gen[1, 3] = gen[6, 4] = np.nan
        np.savez(self.bank / "cv.npz", MCgen=gen)
        for n in (f"{mm.CENTRAL}_wt", f"{mm.CENTRAL}_tdw", "Flux_0_wt", "Flux_0_tdw"):
            np.save(self.bank / f"{n}.npy", np.arange(8, dtype=np.float32))
        np.save(self.bank / "Flux_0_wr.npy", np.arange(8, dtype=np.float32))       # not needed, must not be copied
        self.manifest = self.d / "inputs.json"
        self.manifest.write_text(json.dumps({"inputs": [{"name": f"bank_v2/{p.name}", "sha256": mm.sha256(p)} for p in sorted(self.bank.iterdir())]}))
        fixed = patch.multiple(mm, MANIFEST_SHA256=mm.sha256(self.manifest), PLAYLIST_ROWS={"1A": 4, "1B": 4}, EXPECTED_MISSED=4, EXPECTED_VARIATIONS=2)
        fixed.start()
        self.addCleanup(fixed.stop)
        more = patch.object(mj, "NO_TRUE_VALUE", 2)
        more.start()
        self.addCleanup(more.stop)

    def call(self, *argv):
        out = StringIO()
        with redirect_stdout(out):
            rc = mj.main([str(x) for x in argv])
        return rc, out.getvalue()

    def copy(self):
        return self.call("copy", "--bank", self.bank, "--manifest", self.manifest, "--to", self.d / "in", "--workers", 2)

    def check(self, row, missed, passed=True, **other):
        np.savez(self.d / "m.npz", **({"truth_row": np.asarray(row, np.int32), "missed": np.asarray(missed, bool)} | other))
        (self.d / "r.json").write_text(json.dumps({"passed": passed, "sha256": {"miss_map.npz": mm.sha256(self.d / "m.npz")}}))
        return self.call("check", "--bank", self.bank, "--map", self.d / "m.npz", "--report", self.d / "r.json")

    def test_the_copy_leaves_the_access_times(self):
        for p in self.bank.iterdir():
            os.utime(p, (1e9, 1.1e9))                 # last read before the last change: a normal read would move it
        rc, out = self.copy()
        self.assertEqual(rc, 0, out)
        self.assertEqual({p.stat().st_atime for p in self.bank.iterdir()}, {1e9})
        self.assertEqual(sorted(p.name for p in (self.d / "in").iterdir()), sorted(p.name for p in self.bank.iterdir() if "_wr" not in p.name))
        for p in (self.d / "in").iterdir():
            self.assertEqual(p.read_bytes(), (self.bank / p.name).read_bytes())
        self.assertEqual(self.copy()[0], 1)           # an existing folder

    def test_a_changed_or_missing_source_stops_the_copy(self):
        (self.bank / "Flux_0_tdw.npy").write_bytes(b"other")
        rc, out = self.copy()
        self.assertEqual((rc, "STOP" in out and "Flux_0_tdw.npy has sha256" in out), (1, True))
        (self.bank / "Flux_0_tdw.npy").unlink()
        self.assertEqual(self.call("copy", "--bank", self.bank, "--manifest", self.manifest, "--to", self.d / "in2")[0], 1)

    def test_a_good_map(self):
        rc, out = self.check([3, 1, 0, 2, 7, 6, 4, 5], [0, 0, 1, 1, 0, 0, 1, 1])
        self.assertEqual(rc, 0, out)
        self.assertIn("2, all matched; missed ones among them: 1", out)

    def test_every_fault_is_found(self):
        good, last = [3, 1, 0, 2, 7, 6, 4, 5], [0, 0, 1, 1, 0, 0, 1, 1]
        for why, args in (("aren't in the order", ([3, 1, 2, 0, 7, 6, 4, 5], last)), ("isn't one-to-one", ([3, 1, 0, 2, 7, 6, 4, 4], last)),
                          ("isn't one-to-one", ([3, 1, 0, 4, 7, 6, 2, 5], last)), ("aren't the last rows", (good, [0, 1, 0, 1, 0, 0, 1, 1])),
                          ("another number", (good, [0, 0, 1, 1, 0, 0, 0, 1])), ("doesn't say", (good, last, False))):
            rc, out = self.check(*args)
            self.assertEqual((rc, why in out), (1, True), why + out)
        self.assertEqual(self.check(good, last, truth_row=np.array(good))[0], 1)       # 64-bit rows
        with patch.object(mj, "NO_TRUE_VALUE", 3):
            self.assertIn("events without a true q3 or W, not 3", self.check(good, last)[1])

    def test_the_explanation_counts(self):
        gen = np.arange(40, dtype=np.float32).reshape(8, 5)
        gen[2] = gen[1]                                                        # two events alike in the first playlist, on both sides
        gen[5, 3] = np.nan
        gen[6, 2] = 0
        true = gen[ORDER].copy()
        true[true[:, 0] == 25, 3] = np.array([0x7fc00001], np.uint32).view(np.float32)[0]        # another NaN
        true[true[:, 0] == 30, 2] = -0.0
        np.savez(self.bank / "cv.npz", MCgen=gen, **{k: true[:, i] for i, k in enumerate(mm.TRUTH_KEYS)})
        rc, out = self.call("explain", "--bank", self.bank)
        self.assertEqual(rc, 0, out)
        got = [[int(w) for w in x.split(": ")[1].split() if w.isdigit()][:3] for x in out.splitlines()]
        self.assertEqual(got, [[2, 2, 0]] * 3 + [[0, 0, 4], [0, 0, 2], [0, 0, 0]])


if __name__ == "__main__":
    unittest.main()
