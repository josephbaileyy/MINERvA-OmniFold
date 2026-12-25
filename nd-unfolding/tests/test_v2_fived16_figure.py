"""Tests of v2_fived16_figure.py. They draw version 1's (committed) numbers and changed copies of them; no version-2 result is read."""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "nd-unfolding/v2_fived16_figure.py"
FD = ROOT / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf"
OLD = ROOT / "docs/orchestration/state/2d-closeout/stageF/methods/note-fig910-20261211/figs/fived16_combined_values.json"
try:
    import matplotlib
    spec = importlib.util.spec_from_file_location("v2_fived16_figure", SCRIPT)
    F = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(F)
except ImportError as exc:
    raise unittest.SkipTest(f"no matplotlib: {exc}")


def version1(nuwro="NuWro 21.09; CH, run directly on hydrocarbon; analysis definitions"):
    """Version 1's data product, and a Stage G readout holding the five predictions version 1's figure drew. Version 1's NuWro
    numbers are for carbon; here they are labelled as the program now expects, unless version 1's own label is given."""
    dp = json.loads((FD / "data-product/fd_data_product_vf.json").read_text())
    g = json.loads((FD / "readout/vf-with-E/fd_g_readout.json").read_text())
    carbon = json.loads((FD / "p2/gdefs.vf.json").read_text())["generators"]
    for p in g["predictions"]:
        if p["name"] in ("nuwro", "gibuu"):
            r = carbon[p["name"]]["carbon"]["analysis_definitions"]["chi2"]["reported"]
            p.update({k: r[k] for k in ("g", "f", "cells", "g_over_f_minus_1")}, label={"nuwro": nuwro, "gibuu": GIBUU}[p["name"]])
    return dp, g


NUWRO_C = "NuWro 21.09; C12 target; no correction to CH applied; analysis definitions"
GIBUU = "GiBUU 2019; C12 target; no correction to CH applied; analysis definitions; no events above E_nu = 20 GeV"


def rescale(dp, g, f, rel):
    """Other results: integrals f (1e-40) and relative uncertainties, with every prediction at 0.9 of f."""
    dp, g = copy.deepcopy(dp), copy.deepcopy(g)
    dp["f"] = [x * F.UNIT for x in f]
    C = dp["matrices"][F.COV_KEY]
    for i in range(16):
        C[i][i] = (rel[i] * dp["f"][i]) ** 2
    dp["relative_sigma"][F.COV_KEY] = [math.sqrt(C[i][i]) / dp["f"][i] for i in range(16)]
    for p in g["predictions"]:
        p["f"] = [dp["f"][F.CELLS.index(c)] for c in p["cells"]]
        p["g"] = [0.9 * x for x in p["f"]]
        p["g_over_f_minus_1"] = [(a - b) / b for a, b in zip(p["g"], p["f"])]
    return dp, g


class Figure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v1 = version1()

    def run_script(self, dp, g, *more, sha=None):
        with tempfile.TemporaryDirectory() as t:
            t, args = Path(t), []
            for k, d in (("data-product", dp), ("stage-g", g)):
                (t / f"{k}.json").write_text(json.dumps(d))
                args += [f"--{k}", str(t / f"{k}.json"), f"--{k}-sha256", sha or hashlib.sha256((t / f"{k}.json").read_bytes()).hexdigest()]
            out, said = t / "out", io.StringIO()
            with contextlib.redirect_stdout(said):
                rc = F.main([*args, "--out", str(out), *more])
            made = (out / "fived16_combined_values.json").exists()
            return rc, said.getvalue(), json.loads((out / "fived16_combined_values.json").read_text()) if made else None, out.exists()

    def test_version_1_is_redrawn(self):
        carbon = tuple((*s[:3], s[3] and s[0] != "nuwro") for s in F.SERIES)       # NuWro as version 1 drew it
        with mock.patch.object(F, "SERIES", carbon), mock.patch.dict(F.FIG_NAME, nuwro="NuWro (C)"):
            rc, said, v, _ = self.run_script(*version1(NUWRO_C), "--values", str(ROOT / "docs/analysis-note/values_fived16.tex"))
        old = json.loads(OLD.read_text())
        self.assertEqual(rc, 0, said)
        for k in ("f_1e-40", "sigma_1e-40", "relative_sigma_reported_pct", "printed", "series", "x", "size_in"):
            self.assertEqual(v[k], old[k], k)
        if matplotlib.__version__ == old["versions"]["matplotlib"]:
            self.assertEqual(v["pdf_sha256"], old["pdf_sha256"], "not version 1's PDF")

    def test_only_gibuu_is_on_carbon(self):
        v = self.run_script(*self.v1)[2]
        self.assertEqual({s["name"]: (s["label"], s["hydrocarbon"]) for s in v["series"]},
                         {"genie_cv": ("GENIE", True), "genie_mec": ("GENIE + MEC", True), "mnvtune_v1": ("MINERvA Tune v1", True),
                          "nuwro": ("NuWro", True), "gibuu": ("GiBUU (C)", False)})
        fill = {s["ident"]: F.mstyle(s)["markerfacecolor"] == "white" for s in F.load(*self.v1)["series"]}
        self.assertEqual([k for k, is_open in fill.items() if is_open], ["gibuu"])

    def test_predictions_are_the_readouts_in_its_order(self):
        dp, g = copy.deepcopy(self.v1)
        g["predictions"].reverse()
        v = self.run_script(dp, g)[2]
        self.assertEqual(v["predictions"], [{k: p[k] for k in ("name", "file", "sha256")} for p in g["predictions"]])
        self.assertEqual([s["name"] for s in v["series"]], [s[0] for s in F.SERIES])
        self.assertTrue(all(len(x["bytes_digest_sha256"]) == 64 for x in v["inputs"].values()))

    def test_any_outcome_is_drawn(self):
        rng = random.Random(139)
        cases = [([1.0 + 0.001 * i for i in range(16)], [0.1] * 16), ([10.0] * 16, [0.3] * 16),
                 ([0.4] + [30.0] * 14 + [400.0], [0.2] * 16), ([9.0] * 15 + [3.0], [1.2] * 16)]
        cases += [([math.exp(rng.uniform(0.5, 4.5)) for _ in range(16)], [rng.uniform(0.03, 0.5) for _ in range(16)]) for _ in range(20)]
        for f, rel in cases:
            with self.subTest(f=f):
                D = F.load(*rescale(*self.v1, f, rel))
                fig, _, _ = F.draw(D)
                F.plt.close(fig)
                top = sorted(range(16), key=lambda i: f[i])
                self.assertEqual(D["labelled"], {F.CELLS[i]: F.sf3(f[i]) for i in (top[-1], top[-2], top[0])})

    def test_the_screen_shows_no_result(self):
        said = self.run_script(*self.v1)[1]
        self.assertRegex(said, r"^wrote \S+ [0-9a-f]{64}\n$")

    def test_wrong_inputs_are_refused_and_nothing_is_written(self):
        def pred(g, name):
            return next(p for p in g["predictions"] if p["name"] == name)
        plants = {
            "NuWro on carbon": lambda dp, g: pred(g, "nuwro").update(label=NUWRO_C),
            "GiBUU on hydrocarbon": lambda dp, g: pred(g, "gibuu").update(label="GiBUU 2019; CH, analysis definitions"),
            "generator definitions": lambda dp, g: pred(g, "gibuu").update(label="GiBUU 2019; C12 target; no correction to CH applied"),
            "hydrocarbon label": lambda dp, g: pred(g, "genie_cv").update(label="GENIE 2.12.10 CV; C12 target; analysis definitions"),
            "another f": lambda dp, g: pred(g, "nuwro")["f"].__setitem__(3, 1e-39),
            "own g/f - 1": lambda dp, g: pred(g, "genie_mec")["g_over_f_minus_1"].__setitem__(3, 0.5),
            "no sha256": lambda dp, g: pred(g, "genie_mec").update(sha256=""),
            "five": lambda dp, g: g["predictions"].pop(),
            "sixth": lambda dp, g: g["predictions"].append(dict(g["predictions"][0], name="neut")),
            "gibuu cells": lambda dp, g: pred(g, "gibuu")["cells"].__setitem__(7, "R15"),
            "covariance": lambda dp, g: pred(g, "genie_cv").update(reported_covariance="C_total"),
            "sigma": lambda dp, g: dp["relative_sigma"][F.COV_KEY].__setitem__(0, 0.5),
            "schema": lambda dp, g: dp.update(schema="x"),
            "g schema": lambda dp, g: g.update(schema="x")}
        for what, plant in plants.items():
            with self.subTest(what):
                dp, g = copy.deepcopy(self.v1)
                plant(dp, g)
                rc, said, v, out = self.run_script(dp, g)
                self.assertEqual((rc, v, out), (3, None, False), said)
                self.assertTrue(said.startswith("STOP: "))
        self.assertEqual(self.run_script(*self.v1, sha="0" * 64)[0], 3)

    def test_another_printed_integral_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "v.tex"
            p.write_text("\\@namedef{fv@f-R04}{1.0}\n")
            self.assertEqual(self.run_script(*self.v1, "--values", str(p))[0], 3)


if __name__ == "__main__":
    unittest.main()
