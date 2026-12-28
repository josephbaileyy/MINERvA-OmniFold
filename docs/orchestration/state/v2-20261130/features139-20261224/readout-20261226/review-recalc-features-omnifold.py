"""review's own recalculation of OmniFold's side of the tests with added features and changed resolution at 139.57 MeV, from the ten saved products.

    recalc-features-omnifold.py <muon_bins_205.json> <projection.json> <new output file> <control1.npz> <control2.npz> <pT.npz> <pparallel.npz> <Eavail.npz> <q3.npz> <W.npz> <res005.npz> <res010.npz> <res030.npz>

The sums, ratios and cells are those of recalc-features.py beside this file (its sum is checked before it is loaded). Each product is opened once, read-only, without moving its access
time, after its sum is checked, and only xsec_flat and xtrue_flat are read. Prints no value: it writes one JSON file and prints that file's sum. If a check fails nothing is written.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().with_name("recalc-features.py")
if hashlib.sha256(BASE.read_bytes()).hexdigest() != "8d7e96cf0e75a82077554b00d16069b2304a5465d0c8f4bae230eb88ef30cf58":
    raise SystemExit("STOP, nothing written: recalc-features.py has changed")
_s = importlib.util.spec_from_file_location("recalc_features", BASE)
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)

SAVED = {"control1": "0d0bf95b7811d9d3abdcecb87b981ce09cb312f6818582b8570b5b996a5f2f60", "control2": R.SAVED["control2"], "pT": "c7b66d021e5bf379432740ea770e87d86e00710c57c7ff11a8b3d44aae515d55", "pparallel": "2c233ec5d9b76b58714abe992b1587b9bc4cdc2e20e75e81e4ea629b095d4757", "Eavail": R.SAVED["Eavail"], "q3": "c95cb9159f910ff7e678178066293f8ae2b4b564931ecc29f1e35bd5aa9dc7c3", "W": R.SAVED["W"],
         "res005": "9d5b5de07035a5e2b29c626f9c196fa7d32698a1a769f90826a4e525ed6c90ac", "res010": "4ba0c172654d4e9372f9294a750b45a1ce69821bd38ec6d03e6d700f4dc8a61a", "res030": "1dd51bfb27a74f45646fca84bcb1ef50ff5def91fcabdfd46db1df4237dcfb2d"}
PLANES = ("J-Eav-W", "J-Eav-q3")
ONE = {"P-Eav": "Eavail", "P-q3": "q3", "P-W": "W"}                          # projection.json's name of a spectrum, mine


def against_uncertainty(u, true, nom, pro, view, mine):
    """Every reported cell of a view: residual, what arrives of the feature, residual over the reported relative uncertainty."""
    v, rows = pro["views"][view], []
    for k, c in enumerate(v["cells"]):
        if true[mine][c] > 0 and nom[mine][c] > 0:
            r, unc = float(u[mine][c] / true[mine][c] - 1), v["sigma"][k] / v["f_B"][k]
            rows.append({"label": v["labels"][k], "residual": r, "true_feature": float(true[mine][c] / nom[mine][c] - 1), "arrives": float(u[mine][c] / nom[mine][c] - 1),
                         "uncertainty": unc, "over_uncertainty": abs(r) / unc})
    return {"cells": rows, "reported": len(v["cells"]), "largest_over_uncertainty": max(rows, key=lambda x: x["over_uncertainty"])}


def main(argv, sums=R.SUMS, saved=SAVED):
    R.stop(len(argv) == 13, "usage: see the top of this file")
    fbins, fpro, out, *paths = argv
    R.stop(not Path(out).exists(), f"{out} exists")
    b205 = np.array(json.loads(R.small(fbins, sums["bins"]))["cells"])
    R.stop(len(set(b205.tolist())) == len(b205) == 205 and b205.min() >= 0 and b205.max() < R.N2, "the list of muon bins")
    pro = json.loads(R.small(fpro, sums["projection"]))
    vol = np.ones(1)
    for e in R.E5:
        vol = np.multiply.outer(vol, np.diff(np.array(e, float)))
    raw, got = {}, {}
    for (name, want), path in zip(saved.items(), paths, strict=True):
        raw[name] = d = R.arrays(path, want, ("xsec_flat", "xtrue_flat"))
        R.stop(all(v.shape == (R.N5,) and np.isfinite(v).all() for v in d.values()), f"{name}: shape or a value")
        got[name] = {k: R.spectra(v.astype(float) * vol.ravel(), b205) for k, v in d.items()}
    base = raw["control2"]["xtrue_flat"]
    R.stop(all(raw["control1"][k].tobytes() == raw["control2"][k].tobytes() for k in raw["control2"]), "the two controls differ")
    R.stop(all(raw[n]["xtrue_flat"].tobytes() == base.tobytes() for n in R.RES), "a changed resolution changed the truth")
    R.stop(all((raw[n]["xtrue_flat"] != base).any() for n in R.FEATURES), "a feature didn't change the truth")
    nom, tests = got["control2"]["xtrue_flat"], {}
    c2 = np.abs(R.rel(got["control2"]["xsec_flat"]["muon205"], nom["muon205"]))
    for name in (*R.FEATURES, *R.RES):
        u, true = got[name]["xsec_flat"], got[name]["xtrue_flat"]
        rec = R.measures(name, u, true, nom)
        if name in R.RES:
            shift = {s: R.rel(u[s], got["control2"]["xsec_flat"][s]) for s in u}
            rec["shift_from_control2"] = {"median_abs_muon205": float(np.nanmedian(np.abs(shift["muon205"]))), "largest_in_Eavail_q3_W": R.largest(shift, ["Eavail", "q3", "W"])}
        if name in ("Eavail", "q3", "W"):
            rec["against_uncertainty"] = {v: against_uncertainty(u, true, nom, pro, v, v) for v in PLANES} | {v: against_uncertainty(u, true, nom, pro, v, s) for v, s in ONE.items()}
        tests[name] = rec
    four = {n: tests[n]["largest_in_the_other_spectra"] for n in ("pT", "pparallel", "Eavail", "q3")}
    top = max(four, key=lambda n: four[n]["abs_residual"])
    R.save(out, {"what": "OmniFold's saved products, simulation only; closed", "this_program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "products": saved,
                 "control2_median_abs_residual_muon205": float(np.nanmedian(c2)), "largest_over_the_four_tests": four[top] | {"test": top}, "tests": tests})


if __name__ == "__main__":
    main(sys.argv[1:])
