#!/usr/bin/env python3
"""k_check_v2_lowq3.py on made-up event files: each selection finds its own planted factor, the reading's rule, and the refusals."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_check_v2_events as V  # noqa: E402

EIGHT = {k: v for k, v in V.COLUMNS.items() if not k.startswith("q3_")}   # the first program's own list
import k_check_v2_lowq3 as L  # noqa: E402
from test_eavail_k_check import const, synth  # noqa: E402
from test_k_check_v2_events import layout  # noqa: E402

K = V.K
TEN = {**EIGHT, "q3_true": ("MCgen", 3, "<f4"), "q3_reco": ("MCreco", 3, "<f4")}
ADDED = dict(V.COLUMNS)
V.COLUMNS = EIGHT                                          # the first program's tests, if run in the same process, need its own list


def blocks(m1, d1, m2, d2):
    return {"true q3": {"k_sum": m1, "k_median": d1}, "reconstructed q3": {"k_sum": m2, "k_median": d2}}


def arrays(z):
    return {k: np.asarray(z[m] if c is None else z[m][:, c], np.float64) for k, (m, c, _) in EIGHT.items()}


class Run(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, V, "COLUMNS", V.COLUMNS)
        V.COLUMNS = ADDED
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def run_main(self, z, rows=None, sha=None, out="out"):
        p = self.d / "e.npz"
        np.savez_compressed(p, **z)
        rows = int(K.select(arrays(z), "w_truth")[0].sum()) if rows is None else rows
        s = io.StringIO()
        with redirect_stderr(s), redirect_stdout(s):
            rc = L.main(["--events", str(p), "--out", str(self.d / out)], events_sha=sha or hashlib.sha256(p.read_bytes()).hexdigest(), rows_used=rows)
        f = self.d / out / "k-check-v2-lowq3.json"
        return rc, s.getvalue(), json.loads(f.read_text()) if f.exists() else None

    def planted(self):
        """Four groups of rows: low true q3 only (factor 1.0), low reconstructed q3 only (1.6), both (1.17), neither (3.0). W is a decoy."""
        n = 80_000
        z = layout(synth(const(1.0), n=n, seed=5))
        g, ok = np.arange(n) % 4, z["pass_reco"]
        k = np.array([1.0, 1.6, 1.17, 3.0])[g]
        z["MCgen"][:, 2] = np.where(ok, z["MCreco"][:, 2] / K.K0 * k, z["MCgen"][:, 2])
        z["MCgen"][:, 3] = np.where((g == 0) | (g == 2), 0.7, 1.21)
        z["MCreco"][:, 3] = np.where(ok, np.where((g == 1) | (g == 2), 0.7, 5.0), -9999.0)
        z["MCgen"][:, 4] = z["MCreco"][:, 4] = 0.5
        return z, g

    def test_each_selection_finds_its_own_rows(self):
        z, g = self.planted()
        rc, text, r = self.run_main(z)
        self.assertEqual(rc, 0, text)
        a = arrays(z)
        keep, raw = K.select(a, "w_truth")[0], a["sim_eavail"] / K.K0
        for name, groups in (("true q3", (0, 2)), ("reconstructed q3", (1, 2))):
            m = keep & np.isin(g, groups)
            got = r["selections"][name]
            self.assertAlmostEqual(got["global"]["k_sum"], float((a["w_truth"] * a["MC_eavail"])[m].sum() / (a["w_truth"] * raw)[m].sum()), places=9)
            self.assertEqual(got["rows_used"], int(m.sum()))
        self.assertGreater(r["selections"]["reconstructed q3"]["global"]["k_sum"], r["selections"]["true q3"]["global"]["k_sum"] + 0.2)
        self.assertNotIn("1.17 is", text)

    def test_the_upper_end_is_outside(self):
        z, _ = self.planted()
        base = self.run_main(z)[2]["selections"]["true q3"]["rows_outside_the_q3_range"]
        z["MCgen"][:4, 3] = (0.7, 1.21, 0.7, 1.21)
        z["MCgen"][0, 3] = 1.25
        z["MCgen"][2, 3] = 1.19
        self.assertEqual(self.run_main(z, out="b")[2]["selections"]["true q3"]["rows_outside_the_q3_range"], base + 1)

    def test_stored_minus_9999_is_left_out_and_counted(self):
        z, _ = self.planted()
        z["MCgen"][:40, 3] = -9999.0
        r = self.run_main(z)[2]["selections"]
        self.assertEqual(r["true q3"]["rows_with_negative_q3"], 40)
        self.assertEqual(r["true q3"]["rows_outside_the_q3_range"], 40_000 + 20)
        self.assertEqual(r["reconstructed q3"]["rows_with_negative_q3"], int((~z["pass_reco"]).sum()))

    def test_refusals(self):
        z, _ = self.planted()
        for kw, rc, words in (({"rows": 7}, 5, "not the first readout's"), ({"sha": V.EVENTS_SHA}, 3, "sha256")):
            got, text, r = self.run_main(z, **kw)
            self.assertEqual((got, r), (rc, None), text)
            self.assertIn(words, text)
        (self.d / "out").mkdir()
        self.assertEqual(self.run_main(z)[0], 2)

    def test_columns(self):
        self.assertEqual(ADDED, TEN)
        self.assertEqual((L.FIRST_ROWS_USED, L.Q3_MAX, L.CLOSE), (20_401_970, 1.2, 0.05))


class Reading(unittest.TestCase):
    def test_close(self):
        self.assertEqual([L.close(x) for x in (1.11, 1.112, 1.17, 1.228, 1.229, None)], [False, True, True, True, False, None])

    def test_every_outcome(self):
        for args, letter in (((1.17, 1.17, 1.2, 1.15), "A"), ((1.17, 1.17, 1.2, 1.4), "A"), ((1.17, 1.17, 1.5, 1.15), "D"), ((1.5, 1.17, 1.5, 1.2), "B"),
                             ((1.5, 1.17, 1.5, 1.4), "D"), ((1.5, 1.4, 1.5, 1.4), "C"), ((1.0, 1.0, 1.0, 1.0), "C"), ((None, None, 1.2, 1.2), "n")):
            with self.subTest(args=args):
                self.assertEqual(L.reading(blocks(*args))[0], letter)
        self.assertIn("but not to the median", L.reading(blocks(1.17, 1.17, 1.2, 1.4)))


if __name__ == "__main__":
    unittest.main()
