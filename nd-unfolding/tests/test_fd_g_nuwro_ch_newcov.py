"""Tests of fd_g_nuwro_ch_newcov.py: with today's covariance it gives today's record again, with a made-up one it follows that one, and changed inputs stop it."""
import contextlib
import copy
import hashlib
import io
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
import fd_g_nuwro_ch_newcov as W  # noqa: E402

N = W.N
OLD = {k: json.loads((ROOT / p).read_text()) for k, (p, _) in W.BEFORE.items()}
REFERENCE = json.loads((ROOT / N.FD / "nuwro-ch-20261223/predictions-reference.json").read_text())


def chi2(dp, p, key, shape):
    """The chi2 from the definition, without the program's or fd_g_compare's code."""
    i = [int(c[1:]) for c in p["cells"]]
    f, g = np.array(dp["f"])[i], np.array(p["g"])
    M = np.array(dp["matrices"]["C_e"]) + np.array(dp["matrices"]["C_model_abs"]) if key == "variant" else np.array(dp["matrices"][N.COV_KEY])
    M = M[np.ix_(i, i)] + np.diag((np.array(p["sigma_Vg_over_f"]) * f) ** 2) + (100 * np.outer(f, f) if shape else 0)
    return float(((f - g) / f) @ np.linalg.solve(M / np.outer(f, f), (f - g) / f))


def made_up():
    """A data product with another C_e and fluctuation term, and Stage G's readout that belongs to it."""
    dp, sg = copy.deepcopy(OLD["data_product"]), copy.deepcopy(OLD["stage_g"])
    M = {k: np.array(v) for k, v in dp["matrices"].items()}
    f = np.array(dp["f"])
    w = 1 + 0.2 * np.sin(np.arange(16))
    M["C_e"] = np.outer(w, w) * M["C_e"]
    M["C_e_infl"] = 1.3 * M["C_e"] + 1e-4 * np.diag(f ** 2)
    M["DeltaC_e"] = M["C_e_infl"] - M["C_e"]
    M["C_total_plus_C_resp_plus_DeltaC_e"] = M["C_e_infl"] + M["C_model_abs"] + M["C_resp"]
    M[N.COV_KEY] = M["C_total_plus_C_resp_plus_DeltaC_e"] + M["C_PL5D"]
    dp["matrices"] = {k: (v if k in W.UNCHANGED else M[k].tolist()) for k, v in dp["matrices"].items()}
    sg["inputs_sha256"]["s1_json"] = "7" * 64
    sg["predictions"] = [W.with_covariance(p, dp) for p in sg["predictions"]]
    return dp, sg


def unscaled(dp):
    """The same set without the scaling: C_e in C_e_infl's place, no DeltaC_e."""
    u = copy.deepcopy(dp)
    M = {k: np.array(v) for k, v in dp["matrices"].items()}
    u["matrices"].update(C_e_infl=copy.deepcopy(dp["matrices"]["C_e"]), DeltaC_e=np.zeros((16, 16)).tolist())
    for k in (N.COV_KEY, "C_total_plus_C_resp_plus_DeltaC_e"):
        u["matrices"][k] = (M[k] - M["DeltaC_e"]).tolist()
    u["labels"]["covariance"] = "made up, without the scaling"
    u["inputs_sha256"]["block_npz"] = "5" * 64
    return u


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def go(self, dp, sg, u=None):
        files = []
        for n, d in (("dp.json", dp), ("sg.json", sg), ("u.json", unscaled(dp) if u is None and "DeltaC_e" in dp["matrices"] else u or dp)):
            (self.t / n).write_text(json.dumps(d))
            files.append((self.t / n, hashlib.sha256((self.t / n).read_bytes()).hexdigest()))
        values, self.values_u = W.build(*files[:2], self.t / "out", files[2], self.t / "out_u")
        return values, *(json.loads((self.t / "out" / n).read_text()) for n in ("fd_g_readout.json", "predictions-reference.json"))

    def stops(self, words, dp, sg, u=None):
        with self.assertRaises(SystemExit) as e:
            self.go(dp, sg, u)
        self.assertIn(words, str(e.exception))
        self.assertFalse((self.t / "out").exists() or (self.t / "out_u").exists(), "something was written")

    def test_without_the_scaling(self):
        dp, sg = made_up()
        u = unscaled(dp)
        self.go(dp, sg, u)
        r, ref, v = (json.loads((self.t / "out_u" / n).read_text()) for n in ("fd_g_readout.json", "predictions-reference.json", "nuwro_ch_values.json"))
        scaled, old = (W.by_name(json.loads((self.t / "out/fd_g_readout.json").read_text())), W.by_name(OLD["record"]))
        self.assertEqual([p["name"] for p in r["predictions"]], list(old))
        for p in r["predictions"]:
            self.assertEqual({**W.without(p), "sha256": p["sha256"]}, {**W.without(scaled[p["name"]]), "sha256": scaled[p["name"]]["sha256"]})
            self.assertTrue(N.close(W.all_chi2(p), [chi2(u, p, k, s) for k in ("reported", "variant") for s in (False, True)], 1e-9))
            self.assertGreater(p["total"]["chi2"], scaled[p["name"]]["total"]["chi2"])                       # the scaling only adds uncertainty here
            self.assertTrue(N.close(N.chi2(p["variant"]), N.chi2(scaled[p["name"]]["variant"]), 1e-12))     # C_total has no scaling term
        self.assertEqual([v["main"]["chi2"][k]["chi2"] for k in ("total", "shape_only")], N.chi2(W.by_name(r)["nuwro"]))
        self.assertTrue(N.close([v["carbon"]["chi2"][k]["chi2"] for k in ("total", "shape_only")], [chi2(u, W.by_name(sg)["nuwro"], "reported", s) for s in (False, True)], 1e-9))
        self.assertEqual(v, self.values_u)
        self.assertEqual(r["extra_block"], {**{k: sg["extra_block"][k] for k in ("name", "key", "role")}, "sha256": "5" * 64, "label": "made up, without the scaling"})
        self.assertTrue(v["covariance_set"].startswith("without the scaling") and r["nuwro_on_hydrocarbon"]["covariance_set"] == v["covariance_set"])
        self.assertTrue(json.loads((self.t / "out/nuwro_ch_values.json").read_text())["covariance_set"].startswith("with the scaling"))
        self.assertEqual(ref["source"], {"g_readout": "without-scaling/fd/nuwro-ch-20261223/fd_g_readout.json", "sha256": hashlib.sha256((self.t / "out_u/fd_g_readout.json").read_bytes()).hexdigest()})
        self.assertEqual(v["inputs"]["data_product_without_scaling"]["bytes_digest_sha256"], hashlib.sha256((self.t / "u.json").read_bytes()).hexdigest())

    def test_another_set_without_the_scaling(self):
        def m(k, i, x):
            return lambda u, dp: u["matrices"][k][i].__setitem__(i, x(u["matrices"][k][i][i]))
        cases = {
            "P2: another schema": [lambda u, dp: u["f"].__setitem__(3, u["f"][3] * (1 + 1e-15))],
            "P2: C_resp": [m("C_resp", 1, lambda x: 1.1 * x)],
            "P2: the reported matrix": [m(N.COV_KEY, 2, lambda x: x * (1 + 1e-9))],
            "P5: another C_e": [lambda u, dp: u.update(copy.deepcopy(dp)), lambda u, dp: u.update(unscaled(OLD["data_product"]))],
            "P5: C_total_plus_C_resp_plus_DeltaC_e": [m("C_total_plus_C_resp_plus_DeltaC_e", 2, lambda x: x * (1 + 1e-9))]}
        for words, changes in cases.items():
            for n, change in enumerate(changes):
                with self.subTest(words, n=n):
                    dp, sg = made_up()
                    u = unscaled(dp)
                    change(u, dp)
                    self.stops(words, dp, sg, u)

    def test_a_prediction_file_made_again(self):
        """Its sha256 may be another one, but only the one that the readout's inputs name; the output carries the new one."""
        dp, sg = made_up()
        sg["predictions"][2]["sha256"] = sg["predictions"][0]["sha256"] = "8" * 64
        self.stops("P3: a prediction's sha256", dp, sg)
        sg["inputs_sha256"].update(nuwro="8" * 64, genie_cv="8" * 64)
        v, r, _ = self.go(dp, sg)
        self.assertEqual((v["carbon"]["sha256"], W.by_name(r)["genie_cv"]["sha256"], v["main"]["sha256"]), ("8" * 64, "8" * 64, OLD["values"]["main"]["sha256"]))

    def test_todays_covariance_gives_todays_record(self):
        v, r, ref = self.go(OLD["data_product"], OLD["stage_g"])
        for a, b in zip(r["predictions"], OLD["record"]["predictions"]):
            self.assertEqual(W.without(a), W.without(b))
            self.assertTrue(N.close(W.all_chi2(a), W.all_chi2(b), 1e-12))
            self.assertTrue(N.close(a["pulls"] + a["sigma_total_over_f"], b["pulls"] + b["sigma_total_over_f"], 1e-12))
        for s in ("main", "carbon"):
            self.assertEqual({k: x for k, x in v[s].items() if k != "chi2"}, {k: x for k, x in OLD["values"][s].items() if k != "chi2"})
            self.assertTrue(N.close([v[s]["chi2"][k][q] for k in ("total", "shape_only") for q in ("chi2", "p")],
                                    [OLD["values"][s]["chi2"][k][q] for k in ("total", "shape_only") for q in ("chi2", "p")], 1e-10))
        self.assertEqual({k for k in REFERENCE if ref[k] != REFERENCE[k]} - {"predictions"}, {"source"})
        self.assertEqual([p["g_cm2_per_nucleon"] for p in ref["predictions"]], [p["g_cm2_per_nucleon"] for p in REFERENCE["predictions"]])

    def test_a_made_up_covariance(self):
        dp, sg = made_up()
        v, r, ref = self.go(dp, sg)
        old = W.by_name(OLD["record"])
        for p in r["predictions"]:
            self.assertEqual(W.without(p), W.without(old[p["name"]]))
            self.assertTrue(N.close(W.all_chi2(p), [chi2(dp, p, k, s) for k in ("reported", "variant") for s in (False, True)], 1e-9))
            self.assertGreater(abs(p["total"]["chi2"] / old[p["name"]]["total"]["chi2"] - 1), 1e-3)
            i = [int(c[1:]) for c in p["cells"]]
            for e, C in ((p, np.array(dp["matrices"][N.COV_KEY])), (p["variant"], np.array(dp["matrices"]["C_e"]) + np.array(dp["matrices"]["C_model_abs"]))):
                f, var = np.array(p["f"]), np.diag(C)[i]
                self.assertTrue(N.close(e["sigma_total_over_f"], np.sqrt(var) / f, 1e-12))
                self.assertTrue(N.close(e["pulls"], (f - np.array(p["g"])) / np.sqrt(var + (np.array(p["sigma_Vg_over_f"]) * f) ** 2), 1e-12))
        self.assertEqual([p for p in r["predictions"] if p["name"] != "nuwro"], [p for p in sg["predictions"] if p["name"] != "nuwro"])
        self.assertEqual(r["inputs_sha256"], {**sg["inputs_sha256"], "nuwro": old["nuwro"]["sha256"]})
        new = W.by_name(r)["nuwro"]
        self.assertIn("; CH, ", new["label"])
        self.assertEqual([v["main"]["chi2"][k]["chi2"] for k in ("total", "shape_only")], N.chi2(new))
        self.assertEqual([v["carbon"]["chi2"][k]["chi2"] for k in ("total", "shape_only")], N.chi2(W.by_name(sg)["nuwro"]))
        self.assertEqual(v["with_the_covariance_before"]["chi2"], {s: OLD["values"][s]["chi2"] for s in ("main", "carbon")})
        self.assertEqual([p["stage_g"]["total"]["chi2"] for p in ref["predictions"]], [p["total"]["chi2"] for p in r["predictions"]])
        self.assertEqual(ref["source"]["sha256"], hashlib.sha256((self.t / "out/fd_g_readout.json").read_bytes()).hexdigest())
        self.assertEqual(ref["label"], N.REFERENCE_LABEL)
        self.assertEqual(N.D.REFERENCE_LABEL.split(";")[0], "reference predictions used for the paper's chi2")      # put back after use
        self.assertEqual(sorted(p.name for p in (self.t / "out").iterdir()), ["fd_g_readout.json", "nuwro_ch_values.json", "predictions-reference.json"])

    def test_changed_inputs(self):
        def dp_(change):
            return lambda dp, sg: change(dp)

        def sg_(change):
            return lambda dp, sg: change(sg)
        cases = {
            "P2: another schema": [dp_(lambda d: d["f"].__setitem__(3, d["f"][3] * (1 + 1e-15))), dp_(lambda d: d["cells"][2]["box"]["W"].__setitem__(1, 99.0)), dp_(lambda d: d.update(schema="x"))],
            "P2: other matrices": [dp_(lambda d: d["matrices"].pop("DeltaC_e"))],
            "P2: C_model_abs": [dp_(lambda d: d["matrices"]["C_model_abs"][1].__setitem__(1, 1.1 * d["matrices"]["C_model_abs"][1][1]))],
            "P2: C_resp": [dp_(lambda d: d["matrices"]["C_resp"][1].__setitem__(1, 1.1 * d["matrices"]["C_resp"][1][1]))],
            "P2: C_PL5D": [dp_(lambda d: d["matrices"]["C_PL5D"][1].__setitem__(1, 1.1 * d["matrices"]["C_PL5D"][1][1]))],
            "P2: the reported matrix": [dp_(lambda d: d["matrices"][N.COV_KEY][1].__setitem__(1, (1 + 1e-9) * d["matrices"][N.COV_KEY][1][1])),
                                        dp_(lambda d: d["matrices"][N.COV_KEY][1].__setitem__(1, float("nan")))],
            "P3: Stage G's new readout": [sg_(lambda s: s["predictions"][0]["g"].__setitem__(0, 1.0)), sg_(lambda s: s["predictions"][2]["sigma_Vg_over_f"].__setitem__(5, 0.5)),
                                          sg_(lambda s: s["predictions"][3].update(label="x")), sg_(lambda s: s["predictions"].reverse()), sg_(lambda s: s.update(schema="x")),
                                          sg_(lambda s: s["predictions"][1]["variant"].update(covariance="C_e")), sg_(lambda s: s["predictions"][1].update(reported_covariance="C_total"))],
            "P3: genie_mec's chi2": [sg_(lambda s: s["predictions"][1]["total"].update(chi2=s["predictions"][1]["total"]["chi2"] * (1 + 1e-8))),
                                     sg_(lambda s: s["predictions"][1]["variant"]["shape_only"].update(chi2=1.0)),
                                     sg_(lambda s: s["predictions"][1]["shape_only"].update(chi2=1.0))],
            "P3: gibuu's pulls": [sg_(lambda s: s["predictions"][3]["pulls"].__setitem__(2, 0.1)), sg_(lambda s: s["predictions"][3]["sigma_total_over_f"].__setitem__(2, 0.1)),
                                  sg_(lambda s: s["predictions"][3]["total"].update(p=0.5)), sg_(lambda s: s["predictions"][3]["variant"]["shape_only"].update(p=0.5)),
                                  sg_(lambda s: s["predictions"][3]["variant"]["pulls"].__setitem__(2, 0.1)), sg_(lambda s: s["predictions"][3]["variant"]["sigma_total_over_f"].__setitem__(2, 0.1)),
                                  sg_(lambda s: s["predictions"][3]["total"].update(ndf=16)), sg_(lambda s: s["predictions"][3]["variant"]["total"].update(matrix_rank=7))],
            "P2: C_e and DeltaC_e": [dp_(lambda d: d["matrices"]["C_e"][4].__setitem__(4, 1.001 * d["matrices"]["C_e"][4][4])), dp_(lambda d: d["matrices"].update(DeltaC_e=OLD["data_product"]["matrices"]["DeltaC_e"]))],
            "P3: genie_cv's chi2": [sg_(lambda s: s.update(predictions=copy.deepcopy(OLD["stage_g"]["predictions"]))),           # the covariance before, by mistake
                                    lambda dp, sg: dp.update(matrices={**dp["matrices"], "C_e": OLD["data_product"]["matrices"]["C_e"],
                                                                       "DeltaC_e": (np.array(dp["matrices"]["C_e_infl"]) - np.array(OLD["data_product"]["matrices"]["C_e"])).tolist()})],
        }
        for words, changes in cases.items():
            for n, change in enumerate(changes):
                with self.subTest(words, n=n):
                    dp, sg = made_up()
                    change(dp, sg)
                    self.stops(words, dp, sg)

    def test_the_covariance_before_must_give_the_record(self):
        for k in ("record", "stage_g"):
            d = copy.deepcopy(OLD[k])
            d["predictions"][2]["shape_only"]["chi2"] *= 1 + 1e-8
            (self.t / "x.json").write_text(json.dumps(d))
            with mock.patch.dict(W.BEFORE, {k: (str(self.t / "x.json"), hashlib.sha256((self.t / "x.json").read_bytes()).hexdigest())}):
                self.stops("P1: nuwro's chi2", *made_up())

    def test_the_command_line(self):
        a = ["--data-product", str(self.t / "a"), "--data-product-sha256", "0" * 64, "--stage-g", str(self.t / "a"), "--stage-g-sha256", "0" * 64, "--unscaled", str(self.t / "a"), "--unscaled-sha256", "0" * 64, "--unscaled-out", str(self.t / "out_u"), "--out"]
        (self.t / "a").write_text("{}")
        for out, words in ((self.t, "exists"), (self.t / "out_u", "one directory"), (self.t / "out", "is not the pinned file")):
            with self.assertRaises(SystemExit) as e:
                W.main(a + [str(out)])
            self.assertIn(words, str(e.exception))
        self.assertFalse((self.t / "out").exists())

    def test_each_file_must_have_its_sha256(self):
        for i in (0, 1, 2):
            f = [(ROOT / W.BEFORE[k][0], W.BEFORE[k][1]) for k in ("data_product", "stage_g", "data_product")]
            f[i] = (f[i][0], "0" * 64)
            with self.assertRaises(SystemExit) as e:
                W.build(*f[:2], self.t / "out", f[2], self.t / "out_u")
            self.assertIn("is not the pinned file", str(e.exception))

    def files(self, dp, sg):
        a = []
        for n, k, d in (("dp.json", "data-product", dp), ("sg.json", "stage-g", sg), ("u.json", "unscaled", unscaled(dp))):
            (self.t / n).write_text(json.dumps(d))
            a += [f"--{k}", str(self.t / n), f"--{k}-sha256", hashlib.sha256((self.t / n).read_bytes()).hexdigest()]
        return a + ["--out", str(self.t / "out"), "--unscaled-out", str(self.t / "out_u")]

    def test_the_command_line_takes_new_files_only(self):
        with self.assertRaises(SystemExit) as e:
            W.main(self.files(OLD["data_product"], OLD["stage_g"]))
        self.assertIn("P4", str(e.exception))
        self.assertFalse((self.t / "out").exists())
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(W.main(self.files(*made_up())), 0)
        self.assertEqual(said.getvalue().split(), [x for n, d in (("scaled", "out"), ("unscaled", "out_u")) for p in sorted((self.t / d).iterdir()) for x in (hashlib.sha256(p.read_bytes()).hexdigest(), f"{n}/{p.name}")])


if __name__ == "__main__":
    unittest.main()
