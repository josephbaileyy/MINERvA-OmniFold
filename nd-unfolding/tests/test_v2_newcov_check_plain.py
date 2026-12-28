#!/usr/bin/env python3
"""Tests of v2_newcov_check_plain.py on made-up members. No version-2 file is opened."""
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
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2_newcov_check as T  # noqa: E402
import v2_newcov_check_plain as X  # noqa: E402

N, P, Q, V = X.N, X.P, X.Q, X.V


def setUpModule():
    global Z, C1, B1, C2, B2, T2
    T.setUpModule()
    Z = T.Z
    c = N.sixteen(Z, T.NEW)
    rel = c["C_PL5D"] / np.outer(c["f"], c["f"])
    v2 = c | {"C_PL5D_rel": rel, "C_PL5D": rel * np.outer(c["f"], c["f"]), "C_model_frac": c["C_model_abs"] / np.outer(c["f"], c["f"])}
    C1 = N.taken_over(c, v2)
    B1 = N.projections(Z, T.NEW, C1["C_e"], C1["C_e_infl"])
    C2, B2 = X.second_set(Z, T.NEW, C1)
    T2 = theirs(B2, C2["C_plain"])


def theirs(bins, total):
    return {k: v for k, v in bins.items() if "/again/" not in k and "/sigma/" not in k} | {"C16_total": total, "f16": C1["f"]}


class Plain(unittest.TestCase):
    def test_what_is_taken_away(self):
        """The two sets differ by the scaling's own term: in the cells by C_e_infl - C_e, and summed over every hadronic binning by the same sum."""
        d = C1["C_e_infl"] - C1["C_e"]
        self.assertGreater(np.trace(d), 0.05 * np.trace(C1["C_e"]))
        self.assertTrue(np.allclose(C1["C_rep"] - C2["C_plain"], d, rtol=0, atol=1e-12 * np.abs(C1["C_rep"]).max()))
        for k in V.HADRONIC:                                         # these six cover every cell
            self.assertAlmostEqual((B1[f"{k}/V"] - B2[f"{k}/V"]).sum() / d.sum(), 1, places=9)
        by_hand = sum(C1[k] for k in C1 if k.startswith(("C_band_", "C_lat_"))) + sum(C1[k] for k in ("C_stat", "C_seed", "C_normalization", "C_model_abs", "C_resp", "C_PL5D"))
        self.assertTrue(np.allclose(C2["C_plain"], by_hand, rtol=1e-13, atol=0))

    def test_beside_the_first_set(self):
        n = X.beside_first(C2, B2, C1, B1)
        self.assertEqual(n, 2 + len(B1) - 2 * len(X.KEYS))
        for name, k in (("P-q3/f", "P-q3/f"), ("TOT/again/Flux", "TOT/again/Flux"), ("LR/sigma/detector", "LR/sigma/detector")):
            with self.assertRaisesRegex(Q.Stop, name):
                X.beside_first(C2, B2 | {k: B2[k] * (1 + 1e-15)}, C1, B1)
        with self.assertRaisesRegex(Q.Stop, "cells/C_e"):
            X.beside_first(C2 | {"C_e": C1["C_e_infl"]}, B2, C1, B1)
        with self.assertRaisesRegex(Q.Stop, "^cells: an uncertainty"):
            X.beside_first(C2 | {"C_plain": C1["C_rep"]}, B2, C1, B1)
        big = B2["P-W/V"].copy()
        big[0, 0] = B1["P-W/V"][0, 0] * 1.001
        with self.assertRaisesRegex(Q.Stop, "^P-W: an uncertainty"):
            X.beside_first(C2, B2 | {"P-W/V": big}, C1, B1)
        with self.assertRaisesRegex(Q.Stop, "M205: a scaling is left"):
            X.beside_first(C2, B2 | {"M205/sigma/inflation": B1["M205/sigma/inflation"]}, C1, B1)
        with self.assertRaisesRegex(Q.Stop, "other arrays"):
            X.beside_first(C2, {k: v for k, v in B2.items() if k != "TOT/g"}, C1, B1)

    def test_compare(self):
        over = lambda **k: {n for n, v in X.differences(C2, B2, T2 | k).items() if not v <= 1}  # noqa: E731
        self.assertEqual(over(), set())
        self.assertEqual(len(X.differences(C2, B2, T2)), 2 + 4 * len(X.KEYS))
        s = np.sqrt(np.diag(C2["C_plain"]))
        self.assertEqual(over(C16_total=C2["C_plain"] + 0.5e-10 * np.outer(s, s)), set())
        self.assertEqual(over(C16_total=C2["C_plain"] + 2e-10 * np.outer(s, s)), {"cells/C"})
        self.assertEqual(over(f16=C2["f"] * (1 + 1e-15)), {"cells/f"})
        for k in X.KEYS:
            s = np.sqrt(np.diag(B2[f"{k}/V"]))
            for x, bad in (("f", B2[f"{k}/f"] * (1 + 2e-12)), ("g", B2[f"{k}/g"] * (1 + 2e-12)), ("V", B2[f"{k}/V"] + 2e-10 * np.outer(s, s)), ("cells", B2[f"{k}/cells"] + 1)):
                got = {n for n, v in X.differences(C2, B2, T2 | {f"{k}/{x}": bad}).items() if not v <= 1}
                self.assertEqual(got, {f"{k}/{x}"})
        gone = {k: v for k, v in T2.items() if k != "M205/V"}
        with self.assertRaisesRegex(Q.Stop, "missing there.*M205/V"):
            X.differences(C2, B2, gone)

    def test_the_first_set_fails(self):
        """The set with the scaling, handed in by mistake, is over the limit in the cells and in every binning."""
        w = X.differences(C2, B2, theirs(B1, C1["C_rep"]))
        self.assertEqual({k for k, v in w.items() if not v <= 1}, {"cells/C", *(f"{k}/V" for k in X.KEYS)})

    def test_both_steps(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "first").mkdir()
            np.savez(t / "first/cells16.npz", **C1)
            np.savez(t / "first/bins.npz", **B1)
            doc = {"schema": "v2-newcov-check/1", "rules_sha256": N.RULES_SHA256, "outputs_sha256": {k: P.digest((t / "first" / k).read_bytes()) for k in ("cells16.npz", "bins.npz")}}
            (t / "first/check.json").write_text(json.dumps(doc))
            sha = {k: P.digest((t / k).read_bytes()) for k in ("first/check.json",)}
            args = ["make", *(x for n in ("inputs", "places", "new") for x in (f"--{n}", "none", f"--expect-{n}-sha256", n)), "--first", str(t / "first")]

            def run(argv):
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(Q, "load", return_value=(Z, T.NEW, {"runs": 180}, None, {})), mock.patch.object(Q, "version2", return_value=C1), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    return X.main(argv), out.getvalue() + err.getvalue()
            self.assertEqual(run([*args, "--expect-first-sha256", "0" * 64, "--out", str(t / "x")])[0], 1)
            rc, text = run([*args, "--expect-first-sha256", sha["first/check.json"], "--out", str(t / "mine")])
            self.assertEqual(rc, 0, text)
            self.assertEqual((t / "mine").stat().st_mode & 0o777, 0o700)
            self.assertEqual(run([*args, "--expect-first-sha256", sha["first/check.json"], "--out", str(t / "mine")])[0], 1)      # never overwrites
            mine = P.digest((t / "mine/check.json").read_bytes())
            self.assertIn(mine, text)
            for name, d, want in (("good", T2, 0), ("first", theirs(B1, C1["C_rep"]), 3)):
                np.savez(t / f"{name}.npz", **d)
                rc, text = run(["compare", "--mine", str(t / "mine"), "--expect-mine-sha256", mine, "--theirs", str(t / f"{name}.npz"),
                                "--expect-theirs-sha256", P.digest((t / f"{name}.npz").read_bytes()), "--out", str(t / f"{name}.json")])
                self.assertEqual(rc, want, text)
                self.assertIn("pass" if want == 0 else "FAIL", text)
                self.assertEqual(json.loads((t / f"{name}.json").read_text())["agree"], want == 0)


if __name__ == "__main__":
    unittest.main()
