#!/usr/bin/env python3
"""NuWro run directly on hydrocarbon as version 2's main NuWro prediction, for the sixteen regions (NUWRO-CH-1223; Joseph's yes, 2026-12-23).

    fd_g_nuwro_ch139.py --native <the native job's out/n139> --carbon <the carbon job's out> --out NEW_DIR

Fixed before anyone read the numbers: hydrocarbon is the main NuWro prediction, both chi2 (hydrocarbon and carbon) are printed whatever
they are, and GiBUU stays on carbon.

Everything but the prediction itself is read from committed files, each checked against the sha256 in ``INPUTS``. The prediction is made
again from the five arrays of the NuWro job, each checked against the digest its job recorded. No fit, no new covariance, no new sample.

It stops, with nothing written, unless
  N1  the prediction and its simulation uncertainty, integrated again, are those of gnat.vf.json (step D of the generator comparison), to 1e-12;
  N2  hydrocarbon's chi2, total and shape-only, from the committed data product's covariance are gnat.vf.json's, to 1e-10;
  N3  the same for carbon against Stage G's readout, the one the present figure and deposit use;
  N4  the measured values are the same sixteen in all of these files;
  N5  the job's record shows every declared event, the flux weights on 0.5-50 GeV and the 50-100 GeV addition, with the flux files and the
      constant of the carbon job.

It writes
  nuwro_ch_native_ana.npz     the prediction on the fine grid, in the form Stage G reads (not committed: 1.6 MB, made again from the arrays)
  fd_g_readout.json           Stage G's readout with NuWro's entry on hydrocarbon in place of carbon. The other four entries are unchanged.
                              The figure and predictions-reference.json are made from it
  predictions-reference.json  the deposit candidate's prediction file made from that readout by fd_deposit_candidate.reference()
  nuwro_ch_values.json        for people and for the figure: both predictions, their differences from the result in the form of
                              fived16_combined_values.json, both chi2, and what the job's own record says about flux weights and events

The covariance's generator term (C_model_abs) was made with ratios on carbon; it is not changed here.
CANNOT AUTHORIZE: a deposit, a release, a claim or paper text.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import fd_deposit_candidate as D  # noqa: E402
import fd_g_compare as fg  # noqa: E402
import fd_gencmp as G  # noqa: E402
import fd_gencmp_e as E  # noqa: E402
import fd_gencmp_kin as K  # noqa: E402

REPO = ND.parent
FD = "docs/orchestration/state/v2-5d-20261222/fd/"
INPUTS = {
    "native": (FD + "with-vf/p2/gnat.vf.json", "d9b23805de97ae9868aad6b65f12c89bb7d75323158a20aef26bc75476cb9290"),
    "native_old_covariance": (FD + "gencmp/readout/native.json", "e08833f8baafbe5f086613b0683d059cb07a07bed20cdfcf68340697b9927407"),
    "stage_g": (FD + "with-vf/readout/vf-with-S/fd_g_readout.json", "8db967bd645754770edc8dc83709d1bc413e143f3ffa78d42eeb61910fbcc77e"),
    "data_product": (FD + "with-vf/data-product/fd_data_product_vf.json", "c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2"),
}
REBUILD_SHA256 = "b75b49403f91c88bf3cd30300fc148fd61308bfcaa10c77dfdeeab163a00d46e"
CARBON_REBUILD_SHA256 = "94b3f9b905cd3e43eb0bf6bd0e40d7a9797dce567b6c8a8c09b8ffaef19d2801"
FLUX = ("flux_mefhc_numu_nuwro.root", "flux_phi_t_50_100.root")          # what NuWro generated from: to 50 GeV, and the 50-100 GeV addition
EVENTS = {"main": (128, 15625), "supp": (10, 10000)}                     # files and events per file, declared before the generation (d_SEEDS.txt)
SAMPLE, NPZ = "nuwro_CHnative", "g139/nuwro_ch_native_ana.npz"
LABEL = "NuWro 21.09; CH, run directly on hydrocarbon; analysis definitions"
STATUS = "PRELIMINARY (not released): version 2, 139.57 MeV definition"
COV_KEY, COV = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "C_total + C_resp + C_PL5D + DeltaC_e"
REFERENCE_LABEL = ("generator predictions compared with the sixteen cells in the article's figure, with the observables defined as in the "
                   "measurement: GENIE, GENIE + MEC, MINERvA Tune v1 and NuWro on hydrocarbon, GiBUU on carbon (GiBUU in eight cells); "
                   "not part of the measurement")
HIGH_PT = 0.7


class Stop(SystemExit):
    def __init__(self, why):
        super().__init__(f"STOP: {why}")


def need(ok, why):
    if not ok:
        raise Stop(why)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pinned(path: Path, want: str) -> bytes:
    b = path.read_bytes()
    need(sha(b) == want, f"{path.name} is not the pinned file")
    return b


def close(a, b, tol) -> bool:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= tol * np.abs(b)))


def chi2(c: dict) -> list:
    return [c[k]["chi2"] for k in ("total", "shape_only")]


def arrays(native: Path, tmp: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The five seeds' mean, from bytes whose digests the job recorded."""
    rb = json.loads(pinned(native / "rebuild.json", REBUILD_SHA256))
    st = rb["status"][SAMPLE]
    need(st["B0"] is True and st["complete"] is True, "the job's own record doesn't say that the sample is complete")
    for s in K.SEEDS:
        n = f"{SAMPLE}_ana_s{s}"
        (tmp / f"{n}.npz").write_bytes(pinned(native / f"{n}.npz", rb["outputs"][n]["sha256"]))
    return E.corner(tmp, (SAMPLE,))


def entry(old: dict, sha256: str, f, g, Vg, nevt, dp: dict) -> dict:
    """NuWro's entry as fd_g_compare writes one, with the same fields in the same order."""
    M = {k: np.asarray(v, float) for k, v in dp["matrices"].items()}
    cells = list(range(16))
    new = {"name": "nuwro", "file": NPZ, "sha256": sha256, "label": LABEL, "n_mc_events_in_cells": nevt.tolist(), "reported_covariance": COV,
           **fg.compare(f, g, Vg, M[COV_KEY], cells, COV)}
    v = fg.compare(f, g, Vg, M["C_e"] + M["C_model_abs"], cells, "C_total")
    new["variant"] = {**{k: old["variant"][k] for k in ("covariance", "label")}, **{k: v[k] for k in ("total", "shape_only", "pulls", "sigma_total_over_f")}}
    need(list(new) == list(old) and list(new["variant"]) == list(old["variant"]), "Stage G's entry has other fields than the one made here")
    return new


def side(p: dict, dp: dict) -> dict:
    cells, f = p["cells"], p["f"]
    return {"name": "nuwro", "label": p["label"], "hydrocarbon": "; CH," in p["label"], "file": p["file"], "sha256": p["sha256"],
            "g_1e-40": {c: g / 1e-40 for c, g in zip(cells, p["g"])},
            "g_statistical_1e-40": {c: s * x / 1e-40 for c, s, x in zip(cells, p["sigma_Vg_over_f"], f)},
            "residual_pct": {c: 100 * (g - x) / x for c, g, x in zip(cells, p["g"], f)},
            "chi2": {k: {q: p[k][q] for q in ("chi2", "ndf", "p", "matrix")} for k in ("total", "shape_only")}}


def meta(b: bytes) -> dict:
    with np.load(io.BytesIO(b), allow_pickle=False) as z:
        return json.loads(str(z["meta_json"]))


def generation(native: Path, carbon: Path) -> dict:
    """N5: events and flux corrections, from both jobs' own records."""
    out, flux = {}, {}
    for key, d, want, sample in (("hydrocarbon", native, REBUILD_SHA256, SAMPLE), ("carbon", carbon, CARBON_REBUILD_SHA256, "nuwro_C12")):
        rb = json.loads(pinned(d / "rebuild.json", want))
        n = f"{sample}_ana_s{K.SEEDS[0]}"
        m = meta(pinned(d / f"{n}.npz", rb["outputs"][n]["sha256"]))
        flux[key] = {f: sorted({i["sha256"] for i in rb["inputs_read"] if i["path"].endswith("/" + f)}) for f in FLUX}
        out[key] = {"files": {k: len(v) for k, v in m["files"].items()}, "entries": {k: v["n_entries"] for k, v in m["parts"].items()},
                    "normalisation": m["normalisation"]}
    h, c = out["hydrocarbon"], out["carbon"]
    need(h["files"] == {k: n for k, (n, _) in EVENTS.items()} and h["entries"] == {k: n * e for k, (n, e) in EVENTS.items()},
         f"N5: not every declared event is there: {h}")
    need(all(h["normalisation"][k]["N_total"] == h["entries"][k] for k in EVENTS), "N5: normalized to another number of events")
    need(flux["hydrocarbon"] == flux["carbon"] and all(len(v) == 1 for v in flux["carbon"].values()), "N5: the two jobs read other flux files")
    need(h["normalisation"]["main"]["flux_fix"] == c["normalisation"]["main"]["flux_fix"] == "r(E) on [0.5, 50] GeV"
         and h["normalisation"]["supp"]["r_constant"] == c["normalisation"]["supp"]["r_constant"], "N5: other flux weights than carbon's")
    return {**out, "generation_flux_sha256": {w: flux["carbon"][k][0] for w, k in zip(("up to 50 GeV", "50-100 GeV addition"), FLUX)}, "rebuild_json_sha256": {"hydrocarbon": REBUILD_SHA256, "carbon": CARBON_REBUILD_SHA256}}


def build(native: Path, carbon: Path, out: Path) -> dict:
    raw = {k: pinned(REPO / p, s) for k, (p, s) in INPUTS.items()}
    J = {k: json.loads(b) for k, b in raw.items()}
    dp, SG = J["data_product"], J["stage_g"]
    rec = J["native"]["analysis_definitions"]["native_chi2"]["reported"]
    old = {p["name"]: p for p in SG["predictions"]}["nuwro"]
    f = np.asarray(dp["f"], float)
    need(rec["f"] == old["f"] == dp["f"] and rec["cells"] == old["cells"] == [c["cell"] for c in dp["cells"]], "N4: another measured value")
    need(old["reported_covariance"] == COV and rec["total"]["matrix"] == f"{COV} + V_g", "N4: another covariance")
    made = generation(native, carbon)
    with tempfile.TemporaryDirectory() as t:
        x, v, n = arrays(native, Path(t))
    U = G.cell_matrix()
    cells = list(range(16))
    g, Vg = G.integrate(U, x, v, cells)
    need(close(g, rec["g"], 1e-12) and close(np.sqrt(Vg) / f, rec["sigma_Vg_over_f"], 1e-12), "N1: the prediction isn't gnat.vf.json's")
    npz = E.npz_bytes(x, v, n, {"schema": E.PRED_SCHEMA, "prediction": "nuwro", "label": LABEL, "corner": "CH (native), analysis definitions",
                                "def": "139", "sources": {SAMPLE: [f"{SAMPLE}_ana_s{s}.npz" for s in K.SEEDS]}, "status": STATUS,
                                "rebuild_json_sha256": REBUILD_SHA256, "nevt": "the five seeds' mean count per fine cell; descriptive"})
    new = entry(old, sha(npz), f, g, Vg, (U != 0).astype(float) @ n, dp)
    need(close(chi2(new), chi2(rec), 1e-10), f"N2: hydrocarbon's chi2 {chi2(new)} aren't gnat.vf.json's {chi2(rec)}")
    C = np.asarray(dp["matrices"][COV_KEY], float)
    again = fg.compare(f, np.asarray(old["g"], float), (np.asarray(old["sigma_Vg_over_f"], float) * f) ** 2, C, cells, COV)
    need(close(chi2(again), chi2(old), 1e-10), f"N3: carbon's chi2 {chi2(again)} aren't Stage G's {chi2(old)}")
    code = {p.name: sha(p.read_bytes()) for p in (Path(__file__).resolve(), Path(fg.__file__), Path(D.__file__))}
    inputs = {k: {"path": p, "bytes_digest_sha256": s} for k, (p, s) in INPUTS.items()}
    readout = {**SG, "predictions": [new if p["name"] == "nuwro" else p for p in SG["predictions"]],
               "inputs_sha256": {**SG["inputs_sha256"], "nuwro": sha(npz)},
               "nuwro_on_hydrocarbon": {"what": "Stage G's readout with NuWro's entry replaced: run directly on hydrocarbon in place of carbon. The entry is made by "
                                                "fd_g_compare.compare() from the committed data product. controls_passed, argv and code_sha256 are the original run's",
                                        "from": inputs["stage_g"], "code_sha256": code}}
    text = lambda o: (json.dumps(o, indent=1, allow_nan=False) + "\n").encode()  # noqa: E731
    rb_ = text(readout)
    v_ = dataclasses.replace(D.DEFAULT, pins={**D.PINS, "g_readout": sha(rb_)}, sources={**D.DEFAULT.sources, "g_readout": "fd/nuwro-ch-20261223/fd_g_readout.json"})
    keep, D.REFERENCE_LABEL = D.REFERENCE_LABEL, REFERENCE_LABEL
    try:
        ref = D.reference(readout, f, v_).encode()
    finally:
        D.REFERENCE_LABEL = keep
    high = [c["cell"] for c in dp["cells"] if c["box"]["pt"][0] >= HIGH_PT]
    hc = [p for p in readout["predictions"] if "; CH," in p["label"] or p["label"].endswith("; CH") or p["name"] == "mnvtune_v1"]
    below = {p["name"]: [c for c, r in zip(p["cells"], p["g_over_f_minus_1"]) if c in high and r < 0] for p in hc}
    oldcov = J["native_old_covariance"]["analysis_definitions"]["native_chi2"]["reported"]
    values = {"schema": "v2-nuwro-ch-values/1", "status": STATUS, "rules": "NUWRO-CH-1223, fixed before the numbers were read: hydrocarbon is the main "
              "NuWro prediction, both chi2 are printed, GiBUU stays on carbon", "covariance": COV_KEY, "cells": rec["cells"],
              "f_1e-40": {c: x / 1e-40 for c, x in zip(rec["cells"], dp["f"])}, "main": side(new, dp), "carbon": side(old, dp),
              "not_for_print": {"native.json": "the same prediction against the covariance before DeltaC_e; version 2 doesn't report that one",
                                "chi2": {k: oldcov[k]["chi2"] for k in ("total", "shape_only")}},
              "high_pt_regions": {"cells": high, "hydrocarbon_predictions_below_the_result": below,
                                  "all_below_in_all": {k: b == high for k, b in below.items()}},
              "generation": made,
              "limit": "the covariance's generator term (C_model_abs) was made with generator ratios on carbon, also for this comparison",
              "inputs": inputs, "fd_g_readout_sha256": sha(rb_), "predictions_reference_sha256": sha(ref), "code_sha256": code}
    files = {"nuwro_ch_native_ana.npz": npz, "fd_g_readout.json": rb_, "predictions-reference.json": ref, "nuwro_ch_values.json": text(values)}
    out.mkdir(parents=True)                       # only now: nothing is there after a stop
    for k, b in files.items():
        (out / k).write_bytes(b)
    return values


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("native", "carbon"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="a new directory")
    a = ap.parse_args(argv)
    need(not a.out.exists(), f"{a.out} exists")
    build(a.native, a.carbon, a.out)
    print("\n".join(f"{sha(p.read_bytes())}  {p.name}" for p in sorted(a.out.iterdir())), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
