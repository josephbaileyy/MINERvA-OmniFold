"""Tests of fd_g_nuwro_ch139.py on made-up arrays that integrate to the recorded prediction, and of the committed record."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest(f"no numpy: {exc}")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nd-unfolding"))
import fd_g_nuwro_ch139 as N  # noqa: E402

REC = ROOT / N.FD / "nuwro-ch-20261223"
U = N.G.cell_matrix()


def load(k):
    return json.loads((ROOT / N.INPUTS[k][0]).read_text())


def meta(files, entries, r=0.5):
    return {"files": {k: ["f"] * n for k, n in files.items()}, "parts": {k: {"n_entries": n} for k, n in entries.items()},
            "normalisation": {"main": {"N_total": float(entries["main"]), "flux_fix": "r(E) on [0.5, 50] GeV"},
                              "supp": {"N_total": float(entries["supp"]), "r_constant": r}}}


def only_nuwro_changed(t, new):
    old = load("stage_g")
    for a, b in zip(new["predictions"], old["predictions"]):
        t.assertEqual(a["name"], b["name"])
        t.assertEqual(a == b, a["name"] != "nuwro")
    t.assertEqual({k for k in {*new, *old} if new.get(k) != old.get(k)}, {"predictions", "inputs_sha256", "nuwro_on_hydrocarbon"})
    t.assertEqual({k for k, x in new["inputs_sha256"].items() if x != old["inputs_sha256"][k]}, {"nuwro"})
    nuwro = next(p for p in new["predictions"] if p["name"] == "nuwro")
    t.assertIn("; CH, ", nuwro["label"])                    # what v2_fived16_figure.py takes as hydrocarbon
    t.assertEqual(new["inputs_sha256"]["nuwro"], nuwro["sha256"])


class Case(unittest.TestCase):
    """Two job folders whose arrays hold the recorded prediction in one fine bin per region."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        rec = load("native")["analysis_definitions"]["native_chi2"]["reported"]
        self.x, self.v, self.n = (np.zeros(U.shape[1]) for _ in range(3))
        for c in range(16):
            j = int(np.flatnonzero(U[c])[0])
            self.x[j] = rec["g"][c] / U[c, j]
            self.v[j] = (rec["sigma_Vg_over_f"][c] * rec["f"][c] / U[c, j]) ** 2
            self.n[j] = 10
        self.m = {"h": meta({"main": 128, "supp": 10}, {"main": 2000000, "supp": 100000}), "c": meta({"main": 8, "supp": 1}, {"main": 2000000, "supp": 100000})}
        self.flux, self.complete = {"h": ["1" * 64, "2" * 64], "c": ["1" * 64, "2" * 64]}, True

    def job(self, k, sample):
        d = self.t / k
        d.mkdir()
        out = {}
        for i, s in enumerate(N.K.SEEDS):
            p = d / f"{sample}_ana_s{s}.npz"
            np.savez(p, xsec_flat=self.x * (1 + 0.1 * (i - 2)), sumw2_flat=self.v, nevt_flat=self.n, meta_json=np.asarray(json.dumps(self.m[k])))
            out[p.stem] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        (d / "rebuild.json").write_text(json.dumps({"status": {sample: {"B0": True, "complete": self.complete}}, "outputs": out,
                                                    "inputs_read": [{"path": f"/x/{f}", "sha256": s} for f, s in zip(N.FLUX, self.flux[k])]}))
        return d, hashlib.sha256((d / "rebuild.json").read_bytes()).hexdigest()

    def go(self, after=lambda h, c: None, **pins):
        (h, hs), (c, cs) = self.job("h", N.SAMPLE), self.job("c", "nuwro_C12")
        after(h, c)
        with mock.patch.multiple(N, REBUILD_SHA256=hs, CARBON_REBUILD_SHA256=cs, **pins):
            return N.build(h, c, self.t / "out")

    def stops(self, words, **k):
        with self.assertRaises(SystemExit) as e:
            self.go(**k)
        self.assertIn(words, str(e.exception))
        self.assertFalse((self.t / "out").exists(), "something was written")

    def test_made_up_arrays_give_the_committed_numbers(self):
        v = self.go()
        c = json.loads((REC / "nuwro_ch_values.json").read_text())
        for side in ("main", "carbon"):
            for k in ("residual_pct", "g_1e-40"):
                self.assertTrue(N.close(list(v[side][k].values()), list(c[side][k].values()), 1e-9))
            self.assertTrue(N.close([v[side]["chi2"][k]["chi2"] for k in ("total", "shape_only")], [c[side]["chi2"][k]["chi2"] for k in ("total", "shape_only")], 1e-9))
        self.assertEqual(sorted(p.name for p in (self.t / "out").iterdir()),
                         ["fd_g_readout.json", "nuwro_ch_native_ana.npz", "nuwro_ch_values.json", "predictions-reference.json"])
        spec = {"path": N.NPZ, "sha256": hashlib.sha256((self.t / "out/nuwro_ch_native_ana.npz").read_bytes()).hexdigest(),
                "meta": ["prediction", "nuwro"], "cells": "all", "label": N.LABEL, "name": "nuwro"}
        self.assertFalse(N.fg.prediction_problems(self.t / "out/nuwro_ch_native_ana.npz", spec))
        only_nuwro_changed(self, json.loads((self.t / "out/fd_g_readout.json").read_text()))
        self.assertEqual(N.D.REFERENCE_LABEL.split(";")[0], "reference predictions used for the paper's chi2")      # put back after use

    def test_another_prediction(self):
        self.x[np.flatnonzero(self.x)[3]] *= 1 + 1e-9
        self.stops("N1")

    def test_another_simulation_uncertainty(self):
        self.v[np.flatnonzero(self.v)[3]] *= 1 + 1e-9
        self.stops("N1")

    def changed(self, key, change):
        """INPUTS with one file changed, and pinned as changed."""
        d = load(key)
        change(d)
        p = self.t / f"{key}.json"
        p.write_text(json.dumps(d))
        return {"INPUTS": {**N.INPUTS, key: (str(p), hashlib.sha256(p.read_bytes()).hexdigest())}}

    def test_another_covariance_or_value(self):
        def cov(d):
            d["matrices"][N.COV_KEY][2][2] *= 1.001
        self.stops("N2", **self.changed("data_product", cov))

    def test_carbon_that_stage_g_did_not_have(self):
        def carbon(d):
            next(p for p in d["predictions"] if p["name"] == "nuwro")["g"][5] *= 1.001
        self.stops("N3", **self.changed("stage_g", carbon))

    def test_another_measured_value(self):
        def value(d):
            d["f"][0] *= 1 + 1e-12
        self.stops("N4", **self.changed("data_product", value))

    def test_the_covariance_before(self):
        self.stops("N4: another covariance", INPUTS={**N.INPUTS, "native": N.INPUTS["native_old_covariance"]})

    def test_a_lost_file(self):
        self.m["h"]["files"]["main"].pop()
        self.stops("N5: not every declared event")

    def test_lost_events(self):
        self.m["h"]["parts"]["supp"]["n_entries"] -= 1
        self.stops("N5: not every declared event")

    def test_normalized_to_other_events(self):
        self.m["h"]["normalisation"]["main"]["N_total"] -= 1
        self.stops("N5: normalized")

    def test_another_flux_file(self):
        self.flux["h"][1] = "3" * 64
        self.stops("N5: the two jobs read other flux files")

    def test_no_flux_file(self):
        self.flux = {"h": ["1" * 64], "c": ["1" * 64]}
        self.stops("N5: the two jobs read other flux files")

    def test_no_flux_weights(self):
        self.m["h"]["normalisation"]["main"]["flux_fix"] = self.m["c"]["normalisation"]["main"]["flux_fix"] = "none"
        self.stops("N5: other flux weights")

    def test_another_supplement_constant(self):
        self.m["h"]["normalisation"]["supp"]["r_constant"] = 0.6
        self.stops("N5: other flux weights")

    def test_an_array_that_the_job_did_not_make(self):
        self.stops("is not the pinned file", after=lambda h, c: (h / f"{N.SAMPLE}_ana_s{N.K.SEEDS[4]}.npz").write_bytes(b"x"))

    def test_an_unfinished_job(self):
        self.complete = False
        self.stops("complete")

    def test_an_existing_folder(self):
        with self.assertRaises(SystemExit):
            N.main(["--native", str(self.t), "--carbon", str(self.t), "--out", str(self.t)])


class Record(unittest.TestCase):
    """The committed files."""

    def setUp(self):
        self.g, self.r, self.v = (json.loads((REC / f).read_text()) for f in ("fd_g_readout.json", "predictions-reference.json", "nuwro_ch_values.json"))

    def test_only_nuwro_changed(self):
        only_nuwro_changed(self, self.g)

    def test_the_files_name_each_other(self):
        sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in REC.glob("*.json")}
        self.assertEqual(self.r["source"], {"g_readout": "fd/nuwro-ch-20261223/fd_g_readout.json", "sha256": sha["fd_g_readout.json"]})
        self.assertEqual((self.v["fd_g_readout_sha256"], self.v["predictions_reference_sha256"]), (sha["fd_g_readout.json"], sha["predictions-reference.json"]))
        self.assertEqual([(p["source"], p["source_sha256"]) for p in self.r["predictions"]], [(p["file"], p["sha256"]) for p in self.g["predictions"]])

    def test_chi2_from_the_deposit_file_alone(self):
        dp = load("data_product")
        f, C = np.asarray(dp["f"]), np.asarray(dp["matrices"][N.COV_KEY])
        for p in self.r["predictions"]:
            i = [N.D.CELLS.index(c) for c in p["cells"]]
            d, M = f[i] - np.asarray(p["g_cm2_per_nucleon"]), C[np.ix_(i, i)] + np.diag(p["V_g_cm4_per_nucleon2"])
            for k, m in (("total", M), ("shape_only", M + 100 * np.outer(f[i], f[i]))):
                self.assertAlmostEqual(float(d @ np.linalg.solve(m, d)) / p["stage_g"][k]["chi2"], 1, delta=1e-7)

    def test_both_chi2_are_there(self):
        self.assertEqual((self.v["main"]["hydrocarbon"], self.v["carbon"]["hydrocarbon"]), (True, False))
        for s in ("main", "carbon"):
            self.assertEqual({k: x["ndf"] for k, x in self.v[s]["chi2"].items()}, {"total": 16, "shape_only": 15})


if __name__ == "__main__":
    unittest.main()
