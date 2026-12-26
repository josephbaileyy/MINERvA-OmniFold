#!/usr/bin/env python3
"""Tests of v2_newcov_check_read.py on made-up runs, kept in memory. No version-2 file is opened."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_newcov_check_read as Q  # noqa: E402
import test_v2_newcov_check as T  # noqa: E402
N, P, V, R = Q.N, Q.P, Q.V, Q.R
HEAD = ["run", "class", "product", "product_sha256", "side", "side_sha256", "added", "added_sha256"]
Z = COUNT = None


class Memory:
    """npz files by path; the sums are not tested here (v2_projection_check_read's Files does that)."""

    def __init__(self, d):
        self.d = d

    def npz(self, path, sha):
        return self.d[Path(path).name]


def runs(z):
    """(the list's bytes, the files) of 180 runs that are all as they should be: weights of the 167 a little larger."""
    d, lines = {}, ["\t".join(HEAD)]
    fine_v, idx = V.common.volume(V.FINE).ravel(), np.unravel_index(np.arange(V.N_UNION), V.SHAPE)
    fine = np.ravel_multi_index((V.PARENT_PT[idx[0]], *idx[1:]), tuple(e.size - 1 for e in V.FINE))
    fac = 1e4 / (np.asarray(z["flux"])[V.PARENT_PT][:, None] * z["n_nucleons"] * z["data_pot"])
    lost = ~V.has_hadronic(z["event_xyz"])
    cell = V.s5e_trace.flat_index(z["event_xyz"][:, :2], V.UNION[:2])[lost]
    s0 = np.bincount(cell, weights=z["event_w"][lost], minlength=272).reshape(17, 16)
    for j, (run, (kind, what, i)) in enumerate(Q.wanted().items()):
        x = np.asarray(z[f"model/{what}"] if i is None else z[f"universe/{what}"][i])
        if kind == Q.OWN:
            x = x * 1.001
        says = {} if i is None else {"schema": "s5p-universe/1", "universe": f"{what}:{i}", "estimator_seed": 42}
        flux = np.asarray(z["flux"]) * (1.01 if what == "Flux" else 1)
        d[f"{run}.npz"] = {"xsec_flat": np.bincount(fine, weights=x.ravel() * V.VOLUME) / fine_v, "shape": np.array(Q.P.FINE_SHAPE),
                           "meta": json.dumps({**says, "input_npz_sha256": P.INPUT_NPZ})}
        d[f"{run}.union.npz"] = {"union_xsec": x, **{f"union_edges_{k}": e for k, e in enumerate(V.UNION)},
                                 "meta": json.dumps({"schema": "ensemble-union/1", "definition": "139", "input_npz_sha256": P.INPUT_NPZ})}
        d[f"{run}.added.npz"] = {"edges_pt": V.UNION[0], "edges_pz": V.UNION[1], "flux_edges_pt": V.FINE[0], "flux": flux, "n_nucleons": z["n_nucleons"],
                                 "data_pot": z["data_pot"], "events": (s0 > 0).astype(int), "without": 2801, "sum": s0.copy()}
        cols = [run, kind]
        for m, (k, end) in enumerate((("product", ".npz"), ("side", ".union.npz"), ("added", ".added.npz"))):
            cols += [f"{run}/{run}{end}", f"{3 * j + m:064x}"]
        lines.append("\t".join(cols))
    return ("\n".join(lines) + "\n").encode(), d, s0 * fac


def setUpModule():
    global Z
    T.setUpModule()
    Z = T.Z


class NewRuns(unittest.TestCase):
    def setUp(self):
        self.tsv, self.d, self.s = runs(Z)

    def read(self):
        return Q.new_members(Memory(self.d), self.tsv, Path("/x"), Z)

    def stops(self, why):
        with self.assertRaisesRegex(N.V.Stop, why):
            self.read()

    def test_all_right(self):
        new, seen = self.read()
        self.assertEqual((seen["runs"], seen["known answers that hold"], seen["with their own weights"]), (180, 13, 167))
        self.assertTrue(np.array_equal(new["universe/MaRES"][1], Z["universe/MaRES"][1] * 1.001))
        self.assertTrue(np.allclose(new["added/MaRES"][0], self.s, rtol=1e-13, atol=0))
        self.assertTrue(np.allclose(new["added/Flux"][7], self.s / 1.01, rtol=1e-13, atol=0))     # its own flux

    def test_a_known_answer_that_differs_in_the_last_bit(self):
        for run in ("GEANT_Pion_1", "Flux_0_old", "gibuu"):
            x = self.d[f"{run}.union.npz"]["union_xsec"].copy()
            keep, x[3, 3, 3, 3, 3] = x, np.nextafter(x[3, 3, 3, 3, 3], 1)
            self.d[f"{run}.union.npz"]["union_xsec"], old = x, self.d[f"{run}.union.npz"]["union_xsec"]
            self.stops(f"known answer {run}")
            self.d[f"{run}.union.npz"]["union_xsec"] = old

    def test_tune_v1_sums(self):
        s = self.d["tune_v1.added.npz"]["sum"]
        s[np.unravel_index(np.argmax(s), s.shape)] *= 1 + 1e-10
        self.stops("Tune v1's sums")

    def test_wrong_files(self):
        def change(name, key, value):
            self.setUp()
            self.d[name] = {**self.d[name], key: value}
        a = "MaRES_0.added.npz"
        for key, value, why in (("flux", np.asarray(Z["flux"]) * 1.01, "its flux"), ("edges_pt", V.UNION[0] * 1.01, "other edges"), ("without", 2800, "the events"),
                                ("data_pot", 2e21, "exposure"), ("sum", -self.d[a]["sum"], "17 x 16 sums"), ("events", np.zeros((17, 16), int), "a sum without events")):
            change(a, key, value)
            self.stops(why)
        change("Flux_3.added.npz", "flux", np.asarray(Z["flux"]))
        self.stops("its flux is the central one|central one")
        n = self.d[a]["events"].copy()
        n[0, 0] += 1
        change(a, "events", n)
        self.stops("lie in other bins")
        change("MaRES_0.npz", "meta", json.dumps({"schema": "s5p-universe/1", "universe": "MaRES:1", "estimator_seed": 42, "input_npz_sha256": P.INPUT_NPZ}))
        self.stops("its header says")
        change("MaRES_0.npz", "xsec_flat", self.d["MaRES_1.npz"]["xsec_flat"])
        self.stops("control 1")

    def test_nothing_changed(self):
        for run, (kind, what, i) in Q.wanted().items():
            if kind == Q.OWN:
                x = Z[f"universe/{what}"][i]
                self.d[f"{run}.union.npz"]["union_xsec"] = x
                self.d[f"{run}.npz"]["xsec_flat"] = self.d[f"{run}.npz"]["xsec_flat"] / 1.001
        self.stops("none of the 167")

    def test_the_list(self):
        t = self.tsv.decode()
        for bad, why in ((t.replace("MaRES_0\t", "MaRES_9\t", 1), "isn't the 180"), (t.replace("\tMaRES_0/", "\t../MaRES_0/", 1), "leaves the root"),
                         (t.replace("own-weights", "known-answer", 1), "is in class"), ("\n".join(t.split("\n")[:-2]) + "\n", "rows, not 180"),
                         (t.replace("side_sha256", "side_sum", 1), "columns"), (t.replace(f"{4:064x}", f"{1:064x}", 1), "share a file")):
            self.assertNotEqual(bad, t, why)
            with self.assertRaisesRegex(N.V.Stop, why):
                Q.rows(bad.encode())


class Comparing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = N.sixteen(Z, T.NEW)
        cls.b = N.projections(Z, T.NEW, cls.c["C_e"], cls.c["C_e_infl"])

    def worst(self, cells=None, bins=None):
        return Q.differences(self.c, self.b, {**self.c, **(cells or {})}, {**self.b, **(bins or {})}, self.c)

    def over(self, **k):
        return {n for n, v in self.worst(**k).items() if not v <= 1}

    def test_the_same_passes(self):
        w = self.worst()
        self.assertEqual(max(w.values()), 0)
        self.assertEqual(len([k for k in w if k.startswith("cells/")]), 46 + 5 + 2)
        self.assertEqual(len([k for k in w if "/again/" in k]), 340)

    def test_each_kind_of_difference_is_seen(self):
        c, b = self.c, self.b
        self.assertEqual(self.over(cells={"C_stat": c["C_stat"] * (1 + 1e-15)}), {"taken over/C_stat"})
        self.assertEqual(self.over(cells={"C_band_MaRES": c["C_band_MaRES"] + 2e-13 * np.outer(c["f"], c["f"])}), {"cells/C_band_MaRES"})
        s = np.sqrt(np.diag(c["C_rep"]))
        self.assertEqual(self.over(cells={"C_rep": c["C_rep"] + 2e-10 * np.outer(s, s)}), {"cells/C_rep"})
        self.assertEqual(self.over(bins={"P-q3/f": b["P-q3/f"] * (1 + 2e-12)}), {"P-q3/f"})
        s = np.sqrt(np.diag(b["TOT/V"]))
        self.assertEqual(self.over(bins={"TOT/again/Flux": b["TOT/again/Flux"] + 2e-10 * np.outer(s, s)}), {"TOT/again/Flux"})
        self.assertEqual(self.over(bins={"LR/V": np.full((2, 2), np.nan)}), {"LR/V"})
        self.assertEqual(self.over(bins={"P-W/cells": b["P-W/cells"][::-1]}), {"P-W/cells"})
        with self.assertRaisesRegex(N.V.Stop, "missing there"):
            Q.differences(c, b, {k: v for k, v in c.items() if k != "C_rep"}, b, c)

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            np.savez(t / "cells16.npz", **self.c)
            np.savez(t / "bins.npz", **self.b)
            sha = {k: P.digest((t / k).read_bytes()) for k in ("cells16.npz", "bins.npz")}
            (t / "check.json").write_text(json.dumps({"schema": "v2-newcov-check/1", "rules_sha256": N.RULES_SHA256, "outputs_sha256": sha}))
            np.savez(t / "bad.npz", **{**self.b, "P-Eav/V": self.b["P-Eav/V"] * 1.01})

            def run(bins, out):
                pin = {k: {"path": f, "sha256": P.digest((t / f).read_bytes())} for k, f in
                       (("cells16", "cells16.npz"), ("matrices16", "cells16.npz"), ("v2_cells16", "cells16.npz"), ("bins", bins))}
                (t / "t.json").write_text(json.dumps(pin))
                say = io.StringIO()
                with redirect_stdout(say), redirect_stderr(say):
                    rc = Q.main(["compare", "--mine", str(t), "--expect-mine-sha256", P.digest((t / "check.json").read_bytes()), "--theirs", str(t / "t.json"),
                                 "--expect-theirs-sha256", P.digest((t / "t.json").read_bytes()), "--out", str(t / out)])
                return rc, say.getvalue()
            self.assertEqual(run("bins.npz", "a.json")[0], 0)
            rc, say = run("bad.npz", "b.json")
            self.assertEqual(rc, 3)
            self.assertIn("over: P-Eav/V", say)
            self.assertNotRegex(say, r"\d\.\d")                       # names and counts, never a value
            self.assertEqual(json.loads((t / "b.json").read_text())["agree"], False)
            self.assertEqual(run("bins.npz", "a.json")[0], 1)          # an existing file is never written over


class Places(unittest.TestCase):
    def test_a_file_is_read_from_its_new_place_and_held_to_its_sum(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "here"
            p.write_bytes(b"abc")
            sha = P.digest(b"abc")
            self.assertEqual(Q.Files({sha: str(p)}).raw("/gone/there", sha), b"abc")
            p.write_bytes(b"abd")
            with self.assertRaises(N.V.Stop):
                Q.Files({sha: str(p)}).raw("/gone/there", sha)


if __name__ == "__main__":
    unittest.main()
