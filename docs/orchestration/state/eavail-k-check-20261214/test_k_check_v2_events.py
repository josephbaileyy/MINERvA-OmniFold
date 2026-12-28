#!/usr/bin/env python3
"""k_check_v2_events.py on made-up event files of version 2's layout: planted factors, the refusals, and unreadable data members."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import k_check_v2_events as V  # noqa: E402
from test_eavail_k_check import const, synth  # noqa: E402

K = V.K


def layout(a, seed=1):
    """The made-up rows as nn_dump_inputs.py writes them: float32 columns pT, p_parallel, E_avail, q3, W; q3 and W are decoys far from E_avail."""
    n, g = a["MC"].size, np.random.default_rng(seed)
    ok = a["sim_pass"] > 0.5
    gen = np.column_stack([a["MC"], a["MC_pz"], a["MC_eavail"], 50 + g.random(n), 70 + g.random(n)]).astype(np.float32)
    reco = np.column_stack([a["MC"] + 90, a["MC_pz"] + 90, a["sim_eavail"], 50 + g.random(n), 70 + g.random(n)])
    reco[~ok] = -9999.0
    box = (a["MC"] <= 4.5) & (a["MC_pz"] >= 1.5) & (a["MC_pz"] <= 60) & (np.arctan2(a["MC"], a["MC_pz"]) < K.MAX_THETA)
    return {"axes": np.array(["eavail", "q3", "W"], dtype=object), "MCgen": gen, "MCreco": reco.astype(np.float32),
            "measured": np.full((500, 5), 3.0, np.float32), "pass_reco": ok, "pass_truth": box, "w_truth": 0.2 * a["w_truth"], "w_reco": 0.2 * a["w_reco"],
            "measured_weights": np.ones(500), "denom_nd": np.ones((2, 2))}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def write(self, z, name="events.npz"):
        p = self.d / name
        np.savez_compressed(p, **z)
        return p

    def run_main(self, p, out="out", sha=None):
        s = io.StringIO()
        with redirect_stderr(s), redirect_stdout(s):
            rc = V.main(["--events", str(p), "--out", str(self.d / out)], events_sha=sha or hashlib.sha256(p.read_bytes()).hexdigest())
        f = self.d / out / "k-check-v2.json"
        return rc, s.getvalue(), json.loads(f.read_text()) if f.exists() else None


class Planted(Base):
    def test_planted_factors_come_back(self):
        for k in (0.95, 1.17, 1.30, 1.60):
            with self.subTest(k=k):
                p = self.write(layout(synth(const(k), n=100_000)), f"e{k}.npz")
                rc, text, r = self.run_main(p, f"o{k}")
                self.assertEqual(rc, 0, text)
                self.assertAlmostEqual(r["global"]["k_sum"], k, delta=0.008 * k)
                self.assertAlmostEqual(r["other_weight"]["global"]["k_sum"], k, delta=0.008 * k)
                self.assertNotIn("k_sum", text)

    def test_planted_slope(self):
        r = self.run_main(self.write(layout(synth(lambda t: 1.10 + 0.10 * t))))[2]
        self.assertAlmostEqual(r["slope_true_bins"]["per_gev"], 0.10, delta=0.02)

    def test_same_numbers_as_the_declared_readout(self):
        """More rows than one piece holds, unequal weights, misses, rows outside the box: equal to analyze() on the same rows."""
        a = synth(const(1.30), n=30_000, seed=3)
        a["sim_pass"][::7] = 0
        a["MC"][::11] = 5.0
        z = layout(a)
        old, V.CHUNK = V.CHUNK, 4096
        try:
            r = self.run_main(self.write(z))[2]
        finally:
            V.CHUNK = old
        b = {"MC": z["MCgen"][:, 0], "MC_pz": z["MCgen"][:, 1], "MC_eavail": z["MCgen"][:, 2], "sim_eavail": z["MCreco"][:, 2],
             "sim_pass": z["pass_reco"], "w_truth": z["w_truth"], "w_reco": z["w_reco"]}
        want = K.analyze({k: np.asarray(v, np.float64) for k, v in b.items()}, "w_truth")
        for key in ("global", "true_bins", "raw_bins", "slope_true_bins", "excluded", "rows_used", "rows_total"):
            self.assertEqual(r[key], json.loads(json.dumps(want[key])), key)
        other = K.analyze({k: np.asarray(v, np.float64) for k, v in b.items()}, "w_reco")["global"]
        self.assertNotEqual(other, want["global"])
        self.assertEqual(r["other_weight"]["global"], other)
        self.assertEqual(r["excluded"]["sim_pass_false"], int((a["sim_pass"] == 0).sum()))
        self.assertGreater(r["excluded"]["outside_truth_box"], 0)
        self.assertEqual(r["box_check"], {"rows_reconstructed": int(a["sim_pass"].sum()), "in_the_box_only_here": 0, "in_the_box_only_in_the_file": 0})

    def test_values_stored_as_minus_9999_are_counted_and_not_used(self):
        z = layout(synth(const(1.30), n=20_000))
        base = self.run_main(self.write(z, "a.npz"), "a")[2]
        z["MCreco"][:7, 2] = -9999.0                       # reconstructed E_avail, with pass_reco still true
        z["MCgen"][10:15, 2] = -9999.0                     # true E_avail
        z["MCgen"][20:23, 0] = -9999.0                     # true pT
        z["MCgen"][30:40, 3:] = -9999.0                    # true q3 and W: these rows stay in
        r = self.run_main(self.write(z, "b.npz"), "b")[2]
        self.assertEqual({k: r["excluded"][k] - base["excluded"][k] for k in r["excluded"]},
                         {"non_finite": 0, "sim_pass_false": 0, "sim_eavail_sentinel": 7, "weight_out_of_range": 0, "outside_truth_box": 3,
                          "truth_negative": 5, "raw_not_positive": 0})
        self.assertEqual(base["rows_used"] - r["rows_used"], 15)

    def test_box_check_counts_each_direction(self):
        z = layout(synth(const(1.0), n=1000))
        z["pass_truth"][:3] = False
        z["MCgen"][10:15, 0] = 5.0
        z["MCgen"][20:24, 0], z["MCgen"][20:24, 1] = 0.9, 1.6  # 29 degrees, inside the pT and p_parallel ranges
        z["pass_truth"][20:24] = False
        r = self.run_main(self.write(z))[2]
        self.assertEqual((r["box_check"]["in_the_box_only_here"], r["box_check"]["in_the_box_only_in_the_file"]), (3, 5))


class OnlyTheEightColumns(Base):
    def test_works_with_every_other_member_unreadable(self):
        p = self.write(layout(synth(const(1.30), n=20_000)))
        raw, used = bytearray(p.read_bytes()), {m for m, _, _ in V.COLUMNS.values()}
        with zipfile.ZipFile(p) as z:
            others = [i for i in z.infolist() if i.filename[:-4] not in used]
        for i in others:                                    # overwrite the stored bytes, behind the local header
            start = i.header_offset + 30 + int.from_bytes(raw[i.header_offset + 26:i.header_offset + 28], "little") \
                + int.from_bytes(raw[i.header_offset + 28:i.header_offset + 30], "little")
            raw[start:start + i.compress_size] = b"\xff" * i.compress_size
        p.write_bytes(raw)
        self.assertEqual(sorted(i.filename for i in others), ["axes.npy", "denom_nd.npy", "measured.npy", "measured_weights.npy"])
        with np.load(p) as z, self.assertRaises(Exception):
            z["measured"]
        rc, text, r = self.run_main(p)
        self.assertEqual(rc, 0, text)
        self.assertAlmostEqual(r["global"]["k_sum"], 1.30, delta=0.02)

    def test_any_other_member_or_column_is_refused(self):
        p = self.write(layout(synth(const(1.0), n=100)))
        with zipfile.ZipFile(p) as z:
            for member, wanted in (("measured", {"x": (2, "<f4")}), ("measured_weights", {"x": (None, "<f8")}), ("denom_nd", {"x": (None, "<f8")}),
                                   ("MCgen", {"x": (3, "<f4")}), ("MCreco", {"x": (0, "<f4")}), ("MCreco", {"x": (2, "<f4"), "y": (4, "<f4")})):
                with self.subTest(member=member, wanted=wanted), self.assertRaisesRegex(K.Stop, "not one of the eight"):
                    V.member_columns(z, member, wanted)

    def test_the_list_itself(self):
        self.assertEqual({(m, c) for m, c, _ in V.COLUMNS.values()},
                         {("MCgen", 0), ("MCgen", 1), ("MCgen", 2), ("MCreco", 2), ("pass_reco", None), ("pass_truth", None), ("w_truth", None), ("w_reco", None)})


class Refusals(Base):
    def refuse(self, p, rc, words, sha=None):
        got, text, r = self.run_main(p, sha=sha)
        self.assertEqual(got, rc, text)
        self.assertIn(words, text)
        self.assertIsNone(r)

    def test_another_file(self):
        self.refuse(self.write(layout(synth(const(1.0), n=100))), 3, "sha256", sha=V.EVENTS_SHA)

    def test_wrong_layouts(self):
        for what, change, words in (("missing", lambda z: z.pop("w_reco"), "has no w_reco"),
                                    ("four columns", lambda z: z.update(MCgen=z["MCgen"][:, :4]), "expected layout"),
                                    ("double precision", lambda z: z.update(MCreco=z["MCreco"].astype(float)), "expected layout"),
                                    ("other order in memory", lambda z: z.update(MCgen=np.asfortranarray(z["MCgen"])), "expected layout"),
                                    ("one row short", lambda z: z.update(w_truth=z["w_truth"][:-1]), "differ in length")):
            with self.subTest(what=what):
                z = layout(synth(const(1.0), n=100))
                change(z)
                self.refuse(self.write(z), 3, words)

    def test_existing_out(self):
        (self.d / "out").mkdir()
        self.refuse(self.write(layout(synth(const(1.0), n=100))), 2, "exists")

    def test_a_moved_access_time_stops(self):
        p, real, calls = self.write(layout(synth(const(1.0), n=100))), K.st, []

        def moved(fd):
            calls.append(1)
            return dict(real(fd), atime_ns=len(calls))
        K.st = moved
        try:
            self.refuse(p, 4, "access time")
        finally:
            K.st = real

    def test_the_file_is_opened_without_moving_its_access_time(self):
        p = self.write(layout(synth(const(1.0), n=100)))
        os.utime(p, ns=(10**18, 2 * 10**18))
        fd = os.open(p, os.O_RDONLY | os.O_NOATIME)
        with os.fdopen(fd, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        self.assertEqual(self.run_main(p, sha=sha)[0], 0)
        self.assertEqual(os.stat(p).st_atime_ns, 10**18)


if __name__ == "__main__":
    unittest.main()
