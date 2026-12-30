#!/usr/bin/env python3
"""truth_sums.py on made-up events."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import truth_sums as t  # noqa: E402

N, L = 60000, t.LACKING


def made_up(seed=1):
    r = np.random.default_rng(seed)
    gen = np.column_stack([r.uniform(0, 5, N), r.uniform(1, 70, N), r.uniform(0, 2, N), r.uniform(0, 3, N), r.uniform(1, 5, N)]).astype(np.float32)
    passes = r.random(N) < .9
    lost = r.choice(np.flatnonzero(passes), L, replace=False)
    gen[lost[: L // 2], 3] = -9999
    gen[lost[L // 3:], 4] = -9999
    return gen, passes, r.uniform(0, 2, N), lost


class Test(unittest.TestCase):
    def test_against_a_loop(self):
        gen, passes, w, lost = made_up()
        got = t.sums(gen, passes, w)
        want = {k: np.zeros((17, 16)) for k in ("events", "weights", "events_lacking", "weights_lacking", "squares_lacking")}
        gone, outside, weight = set(lost.tolist()), 0, 0.0
        for n in np.flatnonzero(passes):
            i, k = (int(np.sum(e <= float(x))) - 1 for e, x in zip(t.EDGES, gen[n, :2]))
            if not (0 <= i < 17 and 0 <= k < 16):
                outside, weight = outside + 1, weight + w[n]
                continue
            for name in ("", "_lacking") if int(n) in gone else ("",):
                want["events" + name][i, k] += 1
                want["weights" + name][i, k] += w[n]
            if int(n) in gone:
                want["squares_lacking"][i, k] += w[n] ** 2
        self.assertEqual(int(got["outside"][0]), outside)
        self.assertAlmostEqual(got["outside"][1], weight, 6)
        self.assertGreater(outside, 100)
        for k, v in want.items():
            np.testing.assert_allclose(got[k], v, rtol=1e-12, err_msg=k)

    def test_refusals(self):
        gen, passes, w, lost = made_up()

        def changed(a, at, v):
            a = a.copy()
            a[at] = v
            return a
        true = np.flatnonzero(passes)[0]
        for why, args in (("without a true value", (changed(gen, (lost[0], slice(3, 5)), 1), passes, w)), ("true signal", (gen, changed(passes, lost[0], False), w)),
                          ("not finite", (gen, passes, changed(w, true, np.nan))), ("below zero", (gen, passes, changed(w, true, -1))),
                          ("not finite", (changed(gen, (true, 0), np.inf), passes, w)), ("arrays of shape", (gen[:, :4], passes, w)), ("arrays of shape", (gen, passes.astype(int), w)),
                          ("arrays of shape", (gen, passes, w[:-1]))):
            with self.assertRaisesRegex(SystemExit, why):
                t.sums(*args)

    def test_the_whole_program(self):
        gen, passes, w, _ = made_up()
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "e.npz", Path(d) / "o.npz"
            # the measured arrays can't be read without pickle: opening one of them would stop the program
            np.savez_compressed(src, MCgen=gen, pass_truth=passes, w_truth=w, measured=np.array([{"a": 1}], dtype=object), measured_weights=np.array([None], dtype=object))
            s = hashlib.sha256(src.read_bytes()).hexdigest()

            def run(*a):
                return subprocess.run([sys.executable, "-I", "-B", str(HERE / "truth_sums.py"), *map(str, a)], capture_output=True, text=True)
            self.assertIn("not 0000", run(src, "0" * 64, dst).stderr)
            self.assertFalse(dst.exists())
            p = run(src, s, dst)
            self.assertEqual((p.returncode, p.stderr), (0, ""))
            self.assertIn(hashlib.sha256(dst.read_bytes()).hexdigest(), p.stdout)
            with np.load(dst) as z:
                self.assertEqual(str(z["event_file_sha256"]), s)
                for k, v in t.sums(gen, passes, w).items():
                    np.testing.assert_array_equal(z[k], v)
            self.assertIn("exists", run(src, s, dst).stderr)
        self.assertEqual(t.OPENS, ("MCgen", "pass_truth", "w_truth"))


if __name__ == "__main__":
    unittest.main()
