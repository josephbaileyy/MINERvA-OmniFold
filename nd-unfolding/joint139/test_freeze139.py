#!/usr/bin/env python3
"""Tests of freeze139.py and of runfile139.py's ``run``: the chain from the products of the setup runs to FREEZE.json, on made-up products.

    python3 -B nd-unfolding/joint139/test_freeze139.py [-v]

The cell list, the ratio files and the lists of inputs are the committed ones. The generator grids and all results are made up, in the real folders' form, so what
compares them with their committed sha256 is given made-up records. s5p_joint.py builds V, and rounds139.py reads the run file, as in the real run.
"""
import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import freeze139 as F  # noqa: E402
import test_joint139 as J  # noqa: E402
import test_setup139 as X  # noqa: E402

T, Q, S, R, sj, sha = F.T, F.Q, F.S, F.R, F.sj, F.sha
FINE = T.s5p_form.N_FINE
CODE = {"nd-unfolding/s5p_nullexp.py": sha(F.ND / "s5p_nullexp.py")}


class Chain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        td = tempfile.TemporaryDirectory()
        cls.addClassCleanup(td.cleanup)
        h = cls.h = Path(td.name)
        code, inputs, setup = h / "code", h / "inputs", h / "setup"
        for d in (code / "freeze", inputs, setup / "run/pilot-copy/started", setup / "run/pilot/started"):
            d.mkdir(parents=True)
        for name in ("docs", "nd-unfolding"):
            (code / name).symlink_to(F.REPO / name)
        cls.addClassCleanup(os.chdir, os.getcwd())
        os.chdir(code)
        r = cls.r = np.random.default_rng(8)
        cells = R.load_cells(F.CELLS)[0]
        cls.U, cls.names, cls.pz = sj.j_matrix({}, cells)
        at = [np.flatnonzero(row)[:3] for row in cls.U]
        base = np.zeros(FINE)
        for i in at:
            base[i] = r.uniform(0.5, 1.5, len(i)) * 1e-39
        cls.base = base

        def save(path, scale, **more):
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, xsec_flat=base * (1 + scale * r.normal(size=FINE)), **more)
            return sha(path)
        save_in = lambda n, s, **k: (f"place/{n}", save(inputs / n, s, **k))  # noqa: E731
        cls.central = {"data_b-_j-.npz": save_in("central/data_b-_j-.npz", 0.1)}
        cls.lateral = {n: save_in(f"laterals/{n}", 0.01) for b in F.design139.DATA["lateral_endpoints"] for n in (f"lat_{b}_0_b-_j-.npz", f"lat_{b}_1_b-_j-.npz")}
        rows = cls.central | {f"laterals/{n}": v for n, v in cls.lateral.items()} | {f"repeats/data_b-_j{k}.npz": save_in(f"repeats/data_b-_j{k}.npz", 1e-3) for k in range(1, 21)}
        cls.grids = {p: save(inputs / "grids" / p, 0.05, sumw2_flat=(0.02 * base) ** 2) for p in (*F.GRIDS.values(), R.GIBUU_BEFORE)}
        rows = {("central/" + n if n == "data_b-_j-.npz" else n): v for n, v in rows.items()} | {f"grids/{p}": (f"place/{p}", s) for p, s in cls.grids.items()}
        cls.rows = rows
        (inputs / "inputs.tsv").write_text("".join(f"{s}\t{n}\t{p}\n" for n, (p, s) in rows.items()))
        for p in (mock.patch.object(F, "manifest", lambda path, place: cls.central if path == F.CENTRAL[0] else cls.lateral), mock.patch.object(F, "grid_sha", cls.grids.__getitem__),
                  mock.patch.object(F, "remainder_cells", lambda name: ([7], [8, 9]))):
            p.start()
            cls.addClassCleanup(p.stop)
        flux = {"schema": "joint139-flux/1", "pass": True, "cells": {"sha256": sha(F.CELLS)}, "limit": 0.01, "largest_offset": 0.004, "effective_versions": 19.0}
        (setup / "run/flux.json").write_text(json.dumps(flux))
        (setup / "setup.json").write_text("the setup file")
        bands, hyp = F.model_bands(), sha(F.hypothesis("mnvtune_v1"))
        for seed in range(2150000, 2150200):
            meta = {"schema": "s5p-null-experiment/1", "config": "R", "iters": 5, "capacity": None, "input_npz_sha256": R.EVENTS_SHA, "bkg_dump_sha256": F.bkg_sha(), "pseudo_seed": seed, "slurm_job": "5",
                    "hypothesis": {"sha256": hyp}, "alternative": None, "development": {"expectation": False, "mc_fraction": "half"}, "estimator_params": [{"random_state": 42}] * 3,
                    "code_sha256": dict(T.REFINEMENT), "joint139": {"eavail_definition": R.MASS, "code_sha256": CODE, "flux_draw": {"rule": "constraint weights", "sha256": T.nullexp139.s1_assemble.CONSTRAINT_SHA256}},
                    "nuisance_draw": {"flux": 3, "model": {b: f"{b}_0" for b in bands}, "detector": {b: 1 for b in T.nullexp139.ne.DETECTOR_BANDS},
                                      "lateral_z": {b: float(r.normal()) for b in T.nullexp139.ne.LATERAL_BANDS}, "normalization_z": float(r.normal())}}
            x = np.zeros(FINE)
            for i in at:
                x[i] = base[i] * (1 + 0.03 * r.normal())
            for folder, node in (("pilot", "a"), ("pilot-copy", "b"))[:2 if seed < 2150040 else 1]:
                np.savez_compressed(setup / "run" / folder / f"pilot_s{seed}.npz", xsec_flat=x, meta=json.dumps(meta))
                (setup / "run" / folder / "started" / f"pilot_s{seed}.5.0").write_text(f"{node} x\n")
        cls.setup, cls.fetched, cls.v, cls.shifts, cls.pilot, cls.half = setup, h / "fetched.sha256", Path("freeze/V.npz"), Path("freeze"), Path("freeze/pilot-design.json"), {}
        F.write(cls.pilot, F.pilot(setup))
        with contextlib.redirect_stdout(io.StringIO()):
            sj.main(["build-v", "--design", "freeze/pilot-design.json", "--out", str(cls.v)])
        with np.load(cls.v) as z:
            cls.V = z["V"]
        for i, g in enumerate(F.G5):
            cls.shift(i, g)
        F.write(Path("freeze/design.json"), F.design(setup, cls.pilot, cls.v, cls.shifts))
        rows = cls.half | {str(p.relative_to(setup)): sha(p) for p in setup.rglob("*") if p.is_file()}
        cls.fetched.write_text("".join(f"{s}  {p}\n" for p, s in sorted(rows.items())))
        (code / "freeze/inputs.tsv").write_bytes((inputs / "inputs.tsv").read_bytes())
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", *a], check=True, capture_output=True)  # noqa: E731
        git("init", "-q"), git("add", "-f", "."), git("commit", "-q", "-m", "x")
        cls.run_ = F.runfile139.run("@PW@/code", "@PW@/run", "@PW@/inputs", "freeze/design.json", str(cls.v), "freeze", code)
        cls.runfile = h / "run.in.json"
        cls.runfile.write_text(json.dumps(cls.run_))
        cls.keep = {p: p.read_bytes() for d in (code / "freeze", h / "inputs/central", setup / "run/fits") for p in d.rglob("*") if p.is_file()} | {p: p.read_bytes() for p in (cls.runfile, cls.fetched, setup / "run/flux.json")}

    @classmethod
    def shift(cls, i, g, **change):
        """What setup139.py shifts writes, with its declared outcomes: MnvTune no step, GENIE+MEC no claim (r above 1), the others a factor."""
        dom = cls.pz <= 1 if g == "gibuu_cv" else np.ones(len(cls.pz), bool)
        var = (cls.U ** 2) @ (0.02 * cls.base) ** 2
        cond = np.linalg.cond((cls.V + np.diag(var))[np.ix_(dom, dom)])
        size = cls.U @ cls.base
        npz = Path(f"freeze/shifts-{g}.npz")
        arrays = {"S_J": np.where(dom, 0.01 * size, 0)} | ({} if i == 0 else {"D_J": np.where(dom, 0.02 * size, 0)})
        np.savez(npz, **arrays)
        used = {}
        used[f"half_{g}.npz"] = cls.half[f"run/pairs/{g}-half/half_{g}.npz"] = f"{i}" * 64       # freeze never looks for the file: there is none
        for folder, n in ((cls.setup / f"run/pairs/{g}-quarter", "quarter"), (cls.setup / "run/fits", "fit")):
            folder.mkdir(parents=True, exist_ok=True)
            p = folder / f"{n}_{g}.npz"
            p.write_text(f"{n} {g}")
            used[p.name] = sha(p)
        allowed = {"path": "file.md", "sha256": "0" * 64, "line": "x", "setup_file_sha256": sha(cls.setup / "setup.json")}
        rs = {"genie_cv": 0.8, "genie_mec": 1.5, "nuwro_cv": 0.3, "gibuu_cv": 0.5}
        rec = {"schema": "joint139-shifts/1", "generator": g, "eavail_definition": R.MASS, "cells": {"sha256": sha(F.CELLS)}, "v_sha256": sha(cls.v), "hypothesis_sha256": sha(F.hypothesis(g)),
               "prediction": {"sha256": cls.grids[F.GRIDS[g]]}, "test_cells": int(dom.sum()), "condition_number_W": float(cond), "S": {"a": 0.1, "se": 0.01}, "inputs_sha256": used, "code_sha256": {"pairs": CODE, "this": {"x": "y"}},
               "file": {"path": npz.name, "sha256": sha(npz)}, "half_allowed": allowed, "factor": None, "outcome": "no step: the hypothesis is the simulation itself"}
        if i:
            f, a = T.factor(rs[g], 1.0)[1], F.rfiles139.affected(g, Path(F.RATIOS), Path(F.CELLS))
            rec |= {"r": rs[g], "factor": f, "outcome": "no claim" if f is None else "a factor", "one_value": a, "r_allowed": allowed, "d1_size_W": rs[g], "d2_size_W": 1.0}
            if a["affected"]:
                rec |= {"d1_size_W": 0.7, "d1_size_W_for_r": rs[g], "d2_size_W_for_r": 1.0, "not_used": {"r": 0.7, "why": "x"},
                        "ratios_for_r_sha256": {f"{k}-{g}": sha(f"{F.FOR_R}/{k}-{g}-for-r-139.json") for k in ("F", "M2", "M4")}}
        Path(f"freeze/shifts-{g}.json").write_text(json.dumps(rec | change))

    def tearDown(self):
        for p, body in self.keep.items():
            if p.read_bytes() != body:
                p.chmod(0o600)
                p.write_bytes(body)

    def freeze(self):
        return F.freeze(self.setup, self.fetched, self.pilot, Path("freeze/design.json"), self.v, self.shifts, self.runfile, 8.25)

    def edit(self, path, f):
        d = json.loads(Path(path).read_text())
        f(d)
        Path(path).write_text(json.dumps(d))

    # -- the designs
    def test_the_design_is_the_declared_one(self):
        d = json.loads(Path("freeze/design.json").read_text())
        F.design139.check(d)
        self.assertEqual({g: n.get("no_claim") for g, n in d["nulls"].items()}, dict.fromkeys(F.G5) | {"genie_mec": "r is 1 or more"})
        self.assertEqual([d["m1_shift"][g].get("factor") for g in F.G5], [None, T.factor(0.8, 1.0)[1], None, 2.0, 2.0])
        self.assertEqual(d["m1_shift"]["genie_mec"], {"none": "no claim: r is 1 or more"})
        self.assertEqual((d["data_central"], d["lateral_endpoints"]["MuonResolution"]), ("../inputs/central/data_b-_j-.npz", [f"../inputs/laterals/lat_MuonResolution_{k}_b-_j-.npz" for k in (0, 1)]))
        self.assertEqual((len(d["data_jitters"]), len(set(d["data_jitters"])), len(d["inputs_sha256"])), (20, 20, 36))
        own = {"mnvtune_v1": "J-mnvtune_v1"} | {g: f"F-{g}" for g in F.G5[1:]}
        self.assertEqual({g: n["form"] for g, n in d["nulls"].items()}, {g: {"seed_base": 2200000 + 20000 * i, "equal": {"hypothesis.sha256": sha(F.ratio(own[g])), "alternative": None}} for i, g in enumerate(F.G5)})
        self.assertEqual([n["prediction"] for n in d["nulls"].values()], [f"../inputs/grids/{p}" for p in (R.MNVTUNE, *R.FULL.values())])
        self.assertEqual(d["power"]["P2-genie_cv"]["form"], {"seed_base": 2491000,
                         "equal": {"hypothesis.sha256": sha(F.ratio("F-genie_cv")), "alternative.sha256": sha(F.ratio("P2")), "alternative.amplitude": 1.0}})
        self.assertNotIn(str(self.h), json.dumps(d).replace(json.dumps(str(self.setup))[1:-1], ""))     # no path of this machine
        sj.Model(d, self.U)                                                        # the evaluation finds every file from the checkout's root
        shifts = sj.version_shifts(d, "gibuu_cv", len(self.names), self.pz <= 1)
        self.assertEqual((len(shifts[0]), len(shifts[1])), (15, 15))

    def test_the_folders_are_those_of_the_run(self):
        """Where rounds139.py links the batches and the stopping program writes, and where the evaluation looks for them."""
        d, r = json.loads(Path("freeze/design.json").read_text()), Q.Run(self.runfile_here(), None)
        for kind, groups in (("nulls", Q.round_groups(1)), ("power", Q.power_groups())):
            for g in groups:
                glob = d[kind][g["key"]]["calibration_glob" if kind == "nulls" else "glob"]
                self.assertEqual(str(Path("@PW@/code", glob).parent).replace("code/../", ""), str(r.folder(g)[1]))
                self.assertEqual(r.form(g), {**d["product_form"], "equal": d["product_form"]["equal"] | d[kind][g["key"]]["form"]["equal"]})
        self.assertEqual({n["calibration_n"]["sequential_status"] for n in d["nulls"].values()}, {f"../run/status/{g}-final.json" for g in F.G5})
        self.assertEqual(self.run_["status"], "@PW@/run/status")

    def runfile_here(self):
        """The run file with a design path that exists here."""
        p = self.h / "here.json"
        p.write_text(json.dumps(self.run_ | {"design": "freeze/design.json"}))
        return p

    def test_the_run_file(self):
        c = self.run_
        self.assertEqual((c["no_claim"], c["queue"]["limit"], c["uid"], len(c["pinned"])), (["genie_mec"], "8:00:00", 112498, 703 + 37 + 3 + 1 + 8 + 4 + 5))
        named = {c["design"], c["v"], *c["hypotheses"].values(), *c["alternatives"].values(), *(v for k, v in c["inputs"].items() if k in ("npz", "bkg", "flux_weights"))}
        self.assertLessEqual(named, set(c["pinned"]))
        arrays = {p for p in c["pinned"] if "/rho-" in p}
        self.assertEqual(arrays, {f"@PW@/code/{F.RATIOS}/rho-F-{g}-139.npz" for g in F.G5[1:]})
        d = json.loads(Path("freeze/design.json").read_text())
        used = {*d["inputs_sha256"].items(), (d["cells"]["path"], d["cells"]["sha256"]), *((s["path"], s["sha256"]) for t in ("process_shift", "m1_shift") for s in d[t].values() if "path" in s)}
        have = {os.path.normpath(p): w["sha256"] for p, w in c["pinned"].items()}
        self.assertEqual({p: have.get(os.path.normpath("@PW@/code/" + p)) for p, _ in used}, dict(used))        # every file that the design names is pinned
        args = ("@PW@/code", "@PW@/run", "@PW@/inputs", "freeze/design.json", "freeze/V.npz", "freeze", Path("."))
        for i, bad in ((1, "@PW@/else"), (2, "@PW@/run/inputs"), (3, str(Path("freeze/design.json").resolve())), (4, "../V.npz")):
            self.assertRaises(R.Stop, F.runfile139.run, *args[:i], bad, *args[i + 1:])
        Path("freeze/inputs.tsv").write_text(Path("freeze/inputs.tsv").read_text().replace(self.central["data_b-_j-.npz"][1], "0" * 64))
        self.assertRaisesRegex(R.Stop, "changes", F.runfile139.run, *args)
        with mock.patch.object(F.runfile139.subprocess, "run", return_value=mock.Mock(stdout="")):
            self.assertRaisesRegex(R.Stop, "the files of the design", F.runfile139.run, *args)

    # -- FREEZE.json
    def test_freeze(self):
        z = self.freeze()
        self.assertEqual({p["path"].rsplit("/", 1)[1] for p in z["texts"]}, {"DECLARATION.md", "AMENDMENT-1.md", "AMENDMENT-1-CLARIFICATION-1.md", "AMENDMENT-2.md", "AMENDMENT-2-CLARIFICATION-1.md", "AMENDMENT-2-CLARIFICATION-2.md", "AMENDMENT-3.md"})
        w = z["inputs"]["flux_constraint"]["weights_by_universe_number"]
        self.assertEqual((list(w), len(z["inputs"]["events_background_and_universes"]), list(z["inputs"]["generator_grids"])), ([str(u) for u in range(100)], 703, list(F.G5)))
        self.assertAlmostEqual(sum(w.values()), 1)
        sim = z["from_simulation"]
        self.assertEqual((len(sim["ratio_files"]), sim["clarification_2_of_amendment_2"]), (16, {"entries_not_set_back": 12, "further_entries_whose_shared_ratio_became_0": 24}))
        self.assertEqual({g: a["count"] for g, a in sim["affected_cells"].items()}, {"genie_cv": 1, "genie_mec": 2, "nuwro_cv": 0, "gibuu_cv": 6})      # clarification 2, section 4
        self.assertEqual((sim["cells"]["number"], sim["cells"]["gibuu_cv"], sim["V"]["experiments"]), (109, 72, 200))
        self.assertEqual(sim["V"]["pilot_design"], {"path": "freeze/pilot-design.json", "sha256": sha(self.pilot)})
        self.assertEqual(sim["setup_products"], {"path": str(self.fetched), "sha256": sha(self.fetched), "number": 240 * 2 + 1 + 1 + 3 * 5})
        always = {"S", "test_cells", "condition_number_W", "factor", "outcome", "half_allowed", "record", "arrays"}
        steps, changed = {"r", "r_allowed", "d1_size_W", "d2_size_W"}, {"not_used", "ratios_for_r_sha256", "d1_size_W_for_r", "d2_size_W_for_r"}
        self.assertEqual({g: set(x) - always for g, x in sim["generators"].items()}, {"mnvtune_v1": set(), "nuwro_cv": steps} | dict.fromkeys(("genie_cv", "genie_mec", "gibuu_cv"), steps | changed))
        self.assertTrue(all(always <= set(x) for x in sim["generators"].values()))
        self.assertEqual((len(z["from_data"]), z["run"]["without_a_claim"], z["run"]["limits_node_hours"], z["run"]["setup_charge_node_hours"]), (31, ["genie_mec"], {"setup": 12.0, "power_and_calibration": 240.0}, 8.25))
        self.assertEqual(z["run"]["code_commit"], self.run_["commit"])
        self.assertNotIn(str(F.REPO), json.dumps(z["run"]))

    def test_the_job_list(self):
        jobs = {j["name"]: j for j in F.jobs(self.run_)}
        self.assertEqual(list(jobs), [n for n, _ in Q.slots(["genie_mec"])])
        seeds = [s for j in jobs.values() if "seeds" in j for s in range(j["seeds"][0], j["seeds"][1] + 1)]
        self.assertEqual((len(seeds), len(set(seeds))), (1200 + 4 * 1999, 1200 + 4 * 1999))
        j = jobs["round10-gibuu_cv-5"]
        self.assertEqual((j["seeds"], j["slurm_name"], j["after"]), ([2281960, 2281998], "j139_round10_gibuu_cv_5", ["round9-finish-3"]))
        c = j["command"]
        self.assertEqual((c[0], c[2], c[-1], c[c.index("--hypothesis") + 1]), ("python3", "@PW@/code/nd-unfolding/joint139/nullexp139.py", "2281960:2281998", self.run_["hypotheses"]["gibuu_cv"]))
        self.assertIn("--alternative", jobs["power-P3-genie_cv-1"]["command"])
        self.assertFalse(any("command" in x for n, x in jobs.items() if "finish" in n or n == "start"))

    def test_what_freeze_refuses(self):
        first = lambda d: next(iter(d))  # noqa: E731
        cases = {
            "another factor": ("don't belong together", lambda: self.edit("freeze/shifts-genie_cv.json", lambda d: d.update(factor=2.5))),
            "a claim that r doesn't allow": ("don't belong together", lambda: self.edit("freeze/shifts-genie_mec.json", lambda d: d.update(outcome="a factor", factor=2.0))),
            "a factor without a claim": ("don't belong together", lambda: self.edit("freeze/shifts-genie_mec.json", lambda d: d.update(factor=2.0))),
            "a shifts file for another V": ("another v_sha256", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d.update(v_sha256="0" * 64))),
            "another hypothesis": ("another hypothesis_sha256", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d.update(hypothesis_sha256="0" * 64))),
            "another prediction": ("another prediction", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d["prediction"].update(sha256="0" * 64))),
            "other cells": ("another cells", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d["cells"].update(sha256="0" * 64))),
            "a changed array": ("another file", lambda: np.savez("freeze/shifts-nuwro_cv.npz", S_J=np.zeros(109))),
            "other code": ("is not the file in this checkout", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d["code_sha256"]["pairs"].update({first(CODE): "0" * 64}))),
            "another condition number": ("the condition number of W", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: d.update(condition_number_W=1.001 * d["condition_number_W"]))),
            "other affected cells": ("the affected cells are not", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: d["one_value"].update(affected=[1]))),
            "a changed fit": ("doesn't hold exactly the files", lambda: (self.setup / "run/fits/fit_nuwro_cv.npz").write_text("x")),
            "shifts from another fit": ("fit_nuwro_cv.npz is not the file", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d["inputs_sha256"].update({"fit_nuwro_cv.npz": "0" * 64}))),
            "shifts from another half file": ("half_genie_cv.npz is not the file", lambda: self.edit("freeze/shifts-genie_cv.json", lambda d: d["inputs_sha256"].update({"half_genie_cv.npz": "0" * 64}))),
            "half pairs opened for another setup file": ("genie_cv: the half pairs were opened for another setup file", lambda: self.edit("freeze/shifts-genie_cv.json", lambda d: d["half_allowed"].update(setup_file_sha256="0" * 64))),
            "half pairs opened without a setup file": ("mnvtune_v1: the half pairs were opened for another setup file", lambda: self.edit("freeze/shifts-mnvtune_v1.json", lambda d: d["half_allowed"].pop("setup_file_sha256"))),
            "shifts from a file that wasn't fetched": ("extra.npz is not in the list", lambda: self.edit("freeze/shifts-genie_cv.json", lambda d: d["inputs_sha256"].update({"extra.npz": "0" * 64}))),
            "a fit that is not in the list": ("doesn't hold exactly the files", lambda: self.fetched.write_text("".join(ln for ln in self.fetched.read_text().splitlines(True) if "fit_nuwro" not in ln))),
            "no r_allowed": ("missing.*: r_allowed", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d.pop("r_allowed"))),
            "no half_allowed": ("missing.*: half_allowed", lambda: self.edit("freeze/shifts-mnvtune_v1.json", lambda d: d.pop("half_allowed"))),
            "no not_used": ("missing.*: not_used", lambda: self.edit("freeze/shifts-genie_cv.json", lambda d: d.pop("not_used"))),
            "no sizes for r": ("missing.*: d1_size_W_for_r, d2_size_W_for_r", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: [d.pop(f"d{k}_size_W_for_r") for k in (1, 2)])),
            "changed files without a cell": ("without a reason: ratios_for_r_sha256", lambda: self.edit("freeze/shifts-nuwro_cv.json", lambda d: d.update(ratios_for_r_sha256={}))),
            "other changed files": ("other changed ratio files", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: d["ratios_for_r_sha256"].update({"F-gibuu_cv": "0" * 64}))),
            "r of the unchanged files": ("not the ratio of the recorded sizes", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: d.update(d1_size_W_for_r=0.7))),
            "another r not used": ("not the ratio of the recorded sizes", lambda: self.edit("freeze/shifts-gibuu_cv.json", lambda d: d["not_used"].update(r=0.6))),
            "a changed result": ("are not the committed ones", lambda: ((self.h / "inputs/central/data_b-_j-.npz").chmod(0o600), (self.h / "inputs/central/data_b-_j-.npz").write_text("x"))),
            "a failed flux check": ("the flux check", lambda: self.edit(self.setup / "run/flux.json", lambda d: d.update({"pass": False}))),
            "a flux check above the limit": ("the flux check", lambda: self.edit(self.setup / "run/flux.json", lambda d: d.update(largest_offset=0.011))),
            "a changed design": ("the design is not what", lambda: self.edit("freeze/design.json", lambda d: d["nulls"]["genie_cv"].update(surrogate_seed0=1))),
            "a run file for another design": ("another design than", lambda: self.edit(self.runfile, lambda d: d.update(design="@PW@/code/freeze/other.json"))),
            "a run file with another claim": ("another no_claim than", lambda: self.edit(self.runfile, lambda d: d.update(no_claim=[]))),
            "a run file with another V": ("another pinned than", lambda: self.edit(self.runfile, lambda d: d["pinned"]["@PW@/code/freeze/V.npz"].update(sha256="0" * 64))),
            "no charge for a job": ("another queue_factor than", lambda: self.edit(self.runfile, lambda d: d.update(queue_factor={"regular": 0.0, "regular_1": 0.0}))),
            "NuWro's file for GENIE": ("another hypotheses than", lambda: self.edit(self.runfile, lambda d: d["hypotheses"].update(genie_cv=d["hypotheses"]["nuwro_cv"]))),
            "an input that isn't pinned": ("another pinned than", lambda: self.edit(self.runfile, lambda d: d["pinned"].pop(d["inputs"]["npz"]))),
            "another commit": ("another commit than", lambda: self.edit(self.runfile, lambda d: d.update(commit="0" * 40))),
            "an entry too many": ("another wait than", lambda: self.edit(self.runfile, lambda d: d.update(wait=0)))}
        for name, (why, spoil) in cases.items():
            with self.subTest(name), mock.patch.object(F, "the_v"):                # V has its own test below; making it each time would take a minute more
                spoil()
                self.assertRaisesRegex((R.Stop, SystemExit), why, self.freeze)
                self.tearDown()
        self.freeze()

    def test_a_v_from_another_pilot(self):
        """Doubled, with one number changed, or with another pilot design's sha256: neither the design nor FREEZE.json is made, though the shifts files are for this V."""
        with np.load(self.v) as z:
            a = {k: z[k] for k in z.files}
        meta = json.loads(str(a["meta"]))
        one = a["V"].copy()
        one[3, 3] *= 1 + 1e-8
        cases = {"twice": {"V": 2 * a["V"]}, "one number": {"V": one}, "another design": {"meta": json.dumps(meta | {"design_sha256": "0" * 64})},
                 "other files": {"meta": json.dumps(meta | {"files_first_last": ["a", "b"]})}, "cells": {"names": a["names"][::-1]}, "n": {"n": 199}, "shrinkage": {"shrinkage": a["shrinkage"] + 1e-6}, "nan": {"V": a["V"] * np.nan}}
        for name, change in cases.items():
            with self.subTest(name):
                np.savez(self.v, **a | change)
                for g in F.G5:
                    self.edit(f"freeze/shifts-{g}.json", lambda d: d.update(v_sha256=sha(self.v)))
                for make in (lambda: F.design(self.setup, self.pilot, self.v, self.shifts), self.freeze):
                    self.assertRaisesRegex(R.Stop, "was not made from this pilot", make)
                self.tearDown()
        self.edit(self.pilot, lambda d: d.update(v_ensemble_n=199))
        self.assertRaisesRegex(R.Stop, "the pilot's design is not what", self.freeze)
        self.tearDown()
        a["V"] = a["V"] * (1 + 1e-14)                                              # the last digits, as with another number of threads
        np.savez(self.v, **a)
        F.the_v(self.setup, self.pilot, self.v)

    def test_no_message_gives_a_value(self):
        self.edit("freeze/shifts-genie_cv.json", lambda d: d.update(factor=2.512345))
        with self.assertRaises(R.Stop) as e:
            self.freeze()
        self.assertEqual(str(e.exception), "shifts-genie_cv.json: r, factor and outcome don't belong together")

    def test_what_the_pilot_design_refuses(self):
        p = self.setup / "run/pilot-copy/pilot_s2150003.npz"
        body = p.read_bytes()
        with np.load(p) as z:
            np.savez(p, xsec_flat=z["xsec_flat"] * (1 + 1e-15), meta=z["meta"])
        self.assertRaisesRegex(R.Stop, "differs in 1 of 40", F.pilot, self.setup)
        p.write_bytes(body)
        last = self.setup / "run/pilot/pilot_s2150199.npz"
        last.rename(self.h / "away.npz")
        self.assertRaisesRegex(R.Stop, "199 pilot experiments", F.pilot, self.setup)
        (self.h / "away.npz").rename(last)
        self.assertEqual(F.pilot(self.setup), json.loads(Path("freeze/pilot-design.json").read_text()))

    def test_gather(self):
        roots = self.h / "roots"
        for n, (place, _) in self.rows.items():
            to = roots / (place if not n.startswith("repeats/") else f"{F.REPEATS[1]}/out/num/{Path(n).name}")
            to = roots / f"{Path(F.runfile139.GRIDS).name}/{n.removeprefix('grids/')}" if n.startswith("grids/") else to
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes((self.h / "inputs" / n).read_bytes())
        listed = self.h / "products.sha256"
        listed.write_text("".join(f"{s}  out/num/{Path(n).name}\n" for n, (_, s) in self.rows.items() if n.startswith("repeats/")))
        self.assertRaisesRegex(R.Stop, "the committed run's list", F.gather, listed, [roots], self.h / "g0")
        with mock.patch.object(F, "REPEATS", (sha(listed), F.REPEATS[1])):
            self.assertEqual(F.gather(listed, [self.h / "nothing", roots], self.h / "g1"), 37)
            self.assertEqual({ln.split("\t")[1]: ln.split("\t")[0] for ln in (self.h / "g1/inputs.tsv").read_text().splitlines()}, {n: s for n, (_, s) in self.rows.items()})
            with mock.patch.object(F, "INPUTS", str(self.h / "g1")):
                self.assertEqual(len(F.table()), 37)
            gone = roots / F.REPEATS[1] / "out/num/data_b-_j7.npz"
            gone.write_text("another")
            self.assertRaisesRegex(R.Stop, "not the committed product", F.gather, listed, [roots], self.h / "g2")
            gone.unlink()
            self.assertRaisesRegex(R.Stop, "1 files are in none", F.gather, listed, [roots], self.h / "g3")

    def test_it_runs_only_in_the_checkout(self):
        self.assertRaisesRegex(SystemExit, "run it in", F.main, ["pilot", "--setup", "x", "--out", "y"])


class Committed(unittest.TestCase):
    def test_the_real_records(self):
        """The committed manifests hold the central result and the ten lateral versions, and the committed list of the bank's files exactly the 33 drawn bands."""
        central, lateral = F.manifest(*F.CENTRAL), F.manifest(*F.LATERALS)
        self.assertEqual(central, {"data_b-_j-.npz": ("ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz", "91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365")})
        self.assertEqual(len(lateral), 10)
        self.assertTrue(all(p.startswith("ensemble-arraysa-laterals139-20261218T142603Z/main/") for p, _ in lateral.values()))
        self.assertEqual(len(F.model_bands()), 33)
        self.assertFalse({"Flux", "Rvp1pi", *T.nullexp139.ne.DETECTOR_BANDS} & set(F.model_bands()))
        names = [Path(p).name.rsplit("_", 1)[0] for p in F.runfile139.pinned(F.inputs_doc()) if "/bank_v2/" in p and p.endswith("_bkgw.npy")]
        self.assertEqual(sorted(n for n in names if not n.startswith("Flux_")), sorted(f"{b}_{i}" for b, n in T.nullexp139.BANDS.items() for i in range(n)))

    def test_the_repeats_list_is_the_one_of_the_rounding_record(self):
        d = json.loads((F.REPO / "docs/orchestration/state/v2-20261130/rounding139-20261223/rounding-139.json").read_text())
        self.assertEqual(d["inputs_sha256"]["products.sha256"], F.REPEATS[0])


class Remainder(J.NothingLeft):
    """Clarification 2 of amendment 2, on the made-up cell of test_joint139.py in which nothing is left for the bins without a ratio of their own."""

    def file(self, set_back, tiny):
        """The merged-by-2 file for a rounding with which s5p_truths alone would set the cell back, or would give those bins a tiny ratio,
        or the ratio 0 as well."""
        def right(s):
            args = self.grids_with(0.0, seed=s)
            rho, acc = self.both(2, args)[1]
            return bool(acc["coarse_cells_reverted_to_coarse"]) == set_back and (set_back or rho[self.few].any() == tiny)
        rel = R.FULL["nuwro_cv"]
        self.x[rel] = self.grids_with(0.0, seed=next(s for s in range(200) if right(s)))[0]
        self.write(rel, {"definitions": {"eavail": J.LABEL % "0.13957"}})
        with np.load(self.grids / rel) as z:
            a = {k: z[k] for k in z.files} | {"nevt_flat": self.n}
        np.savez(self.grids / rel, **a)
        self.bind()
        self.build("M2-nuwro_cv")

    def test_the_two_numbers(self):
        for set_back, tiny, want in ((True, False, ([36], [])), (False, True, ([], [36])), (False, False, ([], []))):
            with self.subTest(set_back=set_back, tiny=tiny), mock.patch.object(F, "CELLS", str(self.cells)), mock.patch.object(F, "RATIOS", str(self.out)), mock.patch.object(F, "INPUTS", str(self.d)):
                self.file(set_back, tiny)
                self.assertEqual(F.remainder_cells("M2-nuwro_cv"), want)
                if want != ([], []):
                    p = self.out / "M2-nuwro_cv-139.json"
                    r = json.loads(p.read_text())
                    r["stats"] |= {"remainder_counted_as_0": []}
                    p.write_text(json.dumps(r))
                    self.assertRaisesRegex(R.Stop, "other cells than the file lists", F.remainder_cells, "M2-nuwro_cv")
                for q in self.out.iterdir():
                    q.unlink()


for _n in [n for n in dir(J.NothingLeft) if n.startswith("test_")]:
    setattr(Remainder, _n, None)


class RealShifts(X.Shifts):
    """The record that setup139.py really writes, with and without a claim, is taken by ``the_shifts``."""

    def read(self, sub):
        with mock.patch.object(F, "G5", (self.G,)), mock.patch.object(F, "CELLS", str(self.cells)), mock.patch.object(F, "RATIOS", str(self.out)):
            return F.the_shifts(self.d / sub, self.v)[self.G]

    def test_a_factor(self):
        res, _ = self.go()
        self.assertEqual(self.read("res")["factor"], res["factor"])
        self.assertLessEqual({"S", "test_cells", "condition_number_W", "d1_size_W", "d2_size_W", "r", "factor", "outcome", "r_allowed", "half_allowed", "one_value", "inputs_sha256"}, set(res))

    def test_no_claim(self):
        self.steps(self.d2 * 1.0001, self.d2)
        self.go()
        self.assertEqual(F.why_not(self.read("res")), "r is 1 or more")
        self.steps(self.d1, self.d2 * 0)
        self.go("zero")
        self.assertEqual(F.why_not(self.read("zero")), "the second step is zero")


for _n in [n for n in dir(X.Shifts) if n.startswith("test_") and n not in ("test_a_factor", "test_no_claim")]:
    setattr(RealShifts, _n, None)


if __name__ == "__main__":
    unittest.main()
