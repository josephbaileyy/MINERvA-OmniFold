"""Tests of sr_columns.py on made-up files. Run: python3 -B test_sr_columns.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sr_columns as C  # noqa: E402


def counts():
    return {"negative energy": 0, "undefined energy": 0, "undefined place": 0, "events": []}


def clusters(*rows):
    b = np.zeros((1, 12, 3), np.float32)
    if rows:
        b[0, :len(rows)] = rows
    return b


def particles(*rows):
    b = np.zeros((1, 12, 5), np.float32)
    for i, (e, code) in enumerate(rows):
        b[0, i, 0], b[0, i, 4] = e, code
    return b


class Fifteen(unittest.TestCase):
    def test_by_hand(self):
        got = C.fifteen(clusters((60, 10, 5000), (30, -20, 5200), (10, 40, 6200.5)), counts())[0]
        mz = (60 * 5000 + 30 * 5200 + 10 * 6200.5) / 100
        sz = np.sqrt((60 * (5000 - mz) ** 2 + 30 * (5200 - mz) ** 2 + 10 * (6200.5 - mz) ** 2) / 100)
        mx = (600 - 600 + 400) / 100
        sx = np.sqrt((60 * (10 - mx) ** 2 + 30 * (-20 - mx) ** 2 + 10 * (40 - mx) ** 2) / 100)
        np.testing.assert_allclose(got, [100, 3, 60, 30, 10, .6, 3, mz, sz, 5000, 1200.5, mx, sx, 90, 10], rtol=1e-6)

    def test_the_edges(self):
        got = C.fifteen(clusters((91, 0, 1000), (9, 0, 2000)), counts())[0]
        self.assertEqual((got[6], got[13], got[14]), (1, 91, 0))                   # 9 is less than a tenth; exactly 1000 mm is not more
        got = C.fifteen(clusters((90, 0, 1200.5), (10, 0, 1000)), counts())[0]
        self.assertEqual((got[6], got[9], got[13]), (2, 1000, 10))                 # exactly a tenth counts; the smallest z isn't the first cluster's

    def test_none_and_one(self):
        self.assertEqual(C.fifteen(clusters(), counts())[0].tolist(), [0] * 15)
        self.assertEqual(C.fifteen(clusters((5, 7, 900)), counts())[0].tolist(), [5, 1, 5, 0, 0, 1, 1, 900, 0, 900, 0, 7, 0, 5, 0])

    def test_a_bad_energy_moves_the_others_up(self):
        n = counts()
        good = C.fifteen(clusters((60, 10, 5000), (30, -20, 5200)), counts())
        for bad in (-1, np.nan, np.inf):
            self.assertEqual(C.fifteen(clusters((60, 10, 5000), (bad, 3, 4000), (30, -20, 5200)), n).tobytes(), good.tobytes())
        self.assertEqual((n["negative energy"], n["undefined energy"], n["undefined place"], sum(e.sum() for e in n["events"])), (1, 2, 0, 3))

    def test_a_good_energy_without_a_place(self):
        for bad in ((30, np.nan, 5200), (30, -20, np.inf), (30, -20, -9999), (30, -9999, 5200)):
            n = counts()
            got = C.fifteen(clusters((60, 10, 5000), bad), n)[0]
            self.assertEqual(got.tolist(), np.array([90, 2, 60, 30, 0, 60 / 90, 2, 5000, 0, 5000, 0, 10, 0, 60, 0], np.float32).tolist())
            self.assertEqual((n["undefined place"], n["events"][0].tolist()), (1, [True]))

    def test_the_first_two_are_test_ds(self):
        r = np.random.default_rng(1)
        b = np.zeros((500, 12, 3), np.float32)
        b[:, :, 0] = np.sort(r.exponential(50, (500, 12)) * (np.arange(12) < r.integers(0, 13, 500)[:, None]))[:, ::-1]
        b[:, :, 1:] = r.uniform(0, 9000, (500, 12, 2))
        self.assertEqual(C.fifteen(b, counts())[:, :2].tobytes(), C.P.clusters(b).tobytes())

    def test_another_order_is_refused(self):
        self.assertRaises(C.P.PrepError, C.fifteen, clusters((30, 0, 1), (60, 0, 1)), counts())


class Particles(unittest.TestCase):
    def test_by_hand(self):
        got = C.particles(particles((1200, 2112), (1138.27208816, 2212), (939.57039, -211), (900, 2212), (239.57039, 211), (100, 22)))[0]
        np.testing.assert_allclose(got, [2, .2, 2, .9, .26043457948, 2, 6], rtol=1e-6)    # the proton below its mass counts, with energy 0

    def test_refusals(self):
        for b in (particles((100, 2212), (200, 2212)), particles((-1, 2212)), particles((np.nan, 2212)), particles((5, 2.5))):
            self.assertRaises(C.P.PrepError, C.particles, b)


class Whole(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d, r, n = Path(t.name), np.random.default_rng(3), 6000
        truth = r.random(n) < .9
        self.ev = {"w_truth": r.random(n), "w_reco": r.random(n), "pass_reco": truth & (r.random(n) < .5), "pass_truth": truth, "MCreco": r.random((n, 5)).astype("f4")}
        self.reco, self.gen = np.zeros((n, 12, 3), "f4"), np.zeros((n, 12, 5), "f4")
        self.reco[:, :, 0] = np.sort(r.exponential(50, (n, 12)), axis=1)[:, ::-1]
        self.reco[:, :, 1:] = r.uniform(1000, 9000, (n, 12, 2))
        self.gen[:, :4, 0] = np.sort(r.uniform(900, 2000, (n, 4)), axis=1)[:, ::-1]
        self.gen[:, :4, 4] = r.choice([2212, 2112, 211, -211], (n, 4))

    def go(self, name="out.npz", **other):
        np.savez(self.d / "e.npz", **self.ev)
        np.savez(self.d / "c.npz", part_reco=self.reco, part_gen=self.gen, reco_scalars=self.ev["MCreco"][:, :4], **{**{k: self.ev[k] for k in C.P.PER_EVENT}, **other})
        sha = {k: C.P.sha256_of(self.d / f"{k}.npz") for k in "ec"}
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()) as e:
            rc = C.main(["--clouds", str(self.d / "c.npz"), "--clouds-sha256", sha["c"], "--events", str(self.d / "e.npz"), "--events-sha256", sha["e"], "--out", str(self.d / name)])
        return rc, o.getvalue() + e.getvalue()

    def read(self, name="out.npz"):
        with np.load(self.d / name) as z:
            return {k: z[k] for k in z.files if k != "record"}, json.loads(str(z["record"]))

    def test_the_file(self):
        self.assertEqual(self.go()[0], 0)
        a, rec = self.read()
        det = self.ev["pass_reco"]
        self.assertEqual(a["fifteen"].tobytes(), C.fifteen(self.reco[det], counts()).tobytes())
        self.assertEqual(a["four"].tobytes(), C.particles(self.gen)[:, :4].tobytes())
        self.assertEqual((rec["fifteen_ok"], rec["four_ok"], rec["same_events"]), (True, True, True))
        self.assertEqual((self.d / "out.npz.sha256").read_text().split()[0], C.P.sha256_of(self.d / "out.npz"))
        self.assertEqual(self.go()[0], 2)                                         # never twice

    def test_in_blocks(self):
        old, C.P.rows.__defaults__ = C.P.rows.__defaults__, (700,)
        try:
            self.assertEqual(self.go()[0], 0)
        finally:
            C.P.rows.__defaults__ = old
        self.assertEqual(self.read()[0]["fifteen"].tobytes(), C.fifteen(self.reco[self.ev["pass_reco"]], counts()).tobytes())

    def test_one_in_a_thousand(self):
        det = np.flatnonzero(self.ev["pass_reco"])
        self.ev["pass_reco"][det[len(det) // 1000 * 1000:]] = False                # a round number, so that the limit is met exactly
        det = np.flatnonzero(self.ev["pass_reco"])
        most = len(det) // 1000
        self.reco[det[:most], 0, 0] = np.nan
        self.reco[np.flatnonzero(~self.ev["pass_reco"]), 0, 0] = -5                # events that weren't detected don't count
        self.assertEqual(self.go("a.npz")[0], 0)
        self.assertTrue(self.read("a.npz")[1]["fifteen_ok"])
        self.reco[det[most], 0, 1] = np.nan                                       # a place counts toward the same limit
        self.assertEqual(self.go("b.npz")[0], 0)
        a, rec = self.read("b.npz")
        self.assertEqual((rec["fifteen_ok"], "fifteen" in a, "four" in a, rec["bad_clusters"]["detected events with one"]), (False, False, True, most + 1))

    def test_98_percent(self):
        missed = np.flatnonzero(self.ev["pass_truth"] & ~self.ev["pass_reco"])
        few = int(len(missed) * .02)
        self.gen[missed[:few]] = 0
        self.go("a.npz")
        self.assertTrue(self.read("a.npz")[1]["four_ok"])
        self.gen[missed[:few + 1]] = 0
        self.go("b.npz")
        self.assertFalse(self.read("b.npz")[1]["four_ok"])

    def test_other_events_or_another_file(self):
        real = C.P.per_block
        for n, (times, want) in enumerate((((1, 0), 0), ((0, 1), 3))):            # another last access is allowed, another change isn't
            def moved(path, *a):
                s = path.stat()
                os.utime(path, ns=(s.st_atime_ns + times[0] * 10**12, s.st_mtime_ns + times[1] * 10**12))
                return real(path, *a)
            with mock.patch.object(C.P, "per_block", moved):
                rc, said = self.go(f"moved{n}.npz")
            self.assertEqual((rc, "time of change or inode moved" in said), (want, want == 3))
        rc, said = self.go(w_reco=self.ev["w_reco"][::-1])
        self.assertEqual((rc, "w_reco" in said, (self.d / "out.npz").exists()), (3, True, False))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(C.main(["--clouds", str(self.d / "c.npz"), "--clouds-sha256", "0" * 64, "--events", str(self.d / "e.npz"), "--events-sha256",
                                     C.P.sha256_of(self.d / "e.npz"), "--out", str(self.d / "x.npz")]), 3)


if __name__ == "__main__":
    unittest.main()
