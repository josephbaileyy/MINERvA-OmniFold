#!/usr/bin/env python3
"""constants.json, edges.npz and the MINOS scales of the package, from files that version 2 pins. No number is typed here except
the normalization uncertainty, which the scaling file's own record must repeat.

    python3 mk_constants.py REPO INFLATION SHA256 CENTRAL_SIDE SHA256 OUT_DIR

REPO: a checkout. INFLATION: vf_block.npz with C_e and C_e_infl. CENTRAL_SIDE: the central unfolding's union-grid file (for the
number of nucleons and the beam exposure). OUT_DIR gets constants.json, edges.npz, minos-0.npy, minos-1.npy; nothing is overwritten.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

PINS = {"h2": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
        "flux": ("docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt", "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"),
        "x01": ("docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz", "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"),
        "exposure": ("docs/orchestration/state/v2-5d-20261222/fd/readout/fd_ct_5b_periods.json", "9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c")}
N_STAT, NORMALIZATION = 2000, 0.014
AXES = ("pt", "pz", "eavail", "q3", "W")


def stop(msg: str):
    raise SystemExit(f"mk_constants: {msg}")


def pinned(path: Path, digest: str) -> bytes:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop(f"{path}: another checksum than pinned")
    return raw


def groups(sa) -> dict:
    """The unfoldings' names in the package, by term of the covariance."""
    band = lambda b: [f"{b}_{i}" for i in range(sa.EXPECT[b])]
    interaction = [b for b in sa.EXPECT if b != sa.FLUX and b not in sa.DETECTOR_BANDS]
    return {"statistics": [f"stat_{b}" for b in range(1, N_STAT + 1)], "flux": {sa.FLUX: band(sa.FLUX)},
            "interaction": {b: band(b) for b in interaction}, "detector": {b: band(b) for b in sa.DETECTOR_BANDS},
            "shifted_kinematics": {b: [f"lat_{b}_{i}" for i in (0, 1)] for b in sa.LATERAL_BANDS},
            "response": {s: [f"{s}_m1", f"{s}_p1"] for s in ("proton", "meson", "em", "other")},
            "shape_reference": "tune_v1", "starting_shape": ["genie_mec", "nuwro", "gibuu"]}


def make(repo: Path, inflation: tuple[Path, str], side: tuple[Path, str], out: Path) -> dict:
    sys.path[:0] = [str(repo / "nd-unfolding"), str(repo / "nd-unfolding" / "ensemble")]
    import s1_assemble as sa
    import v2_projection as vp
    import v2_run_periods as rp
    import v2_s1_assemble as va
    import v2_union_cells as uc
    raw = {k: pinned(repo / p, s) for k, (p, s) in PINS.items()}
    fine_map = uc.fine_map16(raw["h2"], json.loads(raw["h2"])["fine_map_sha256_int32le"])
    phi, scale = va.x01_factors(raw["x01"])
    pinned(*inflation), pinned(*side)
    with np.load(inflation[0], allow_pickle=False) as z:
        added = np.asarray(z["C_e_infl"], float) - np.asarray(z["C_e"], float)
    if added.shape != (16, 16) or not np.all(np.isfinite(added)) or np.abs(added - added.T).max() > 1e-12 * np.abs(added).max():
        stop("the scaling isn't a symmetric 16 by 16 matrix")
    with np.load(side[0], allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
    va.check_flux(meta, phi, "the central unfolding")
    n = meta["normalization"]
    edges = [np.asarray(e, float) for e in uc.FINE_EDGES]
    middle = (edges[0][1:] + edges[0][:-1]) / 2
    k = {"groups": groups(sa), "flux_weights": va.flux_weights(raw["flux"]).tolist(), "normalization": NORMALIZATION,
         "period_exposure": rp.exposure_shares(raw["exposure"]), "region_of_fine_cell": fine_map.tolist(), "scaling_16": added.tolist(),
         "factor_by_pt": vp.per_weight(middle, phi, float(n["n_nucleons"]), float(n["data_pot"])).tolist(), "pt_edges_fine": edges[0].tolist(),
         "own_factor_by_pt": None,       # until the new files of flux and interaction are there: newbins.py then calls muon bins a trial
         "limits": {a: [e[0], e[-1]] for a, e in zip(AXES, edges)}, "fine_edges": {a: e.tolist() for a, e in zip(AXES, edges)},
         "sources": {**{a: {"path": p, "sha256": s} for a, (p, s) in PINS.items()}, "scaling": {"path": inflation[0].name, "sha256": inflation[1]},
                     "exposure_and_nucleons": {"path": side[0].name, "sha256": side[1]}}}
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "constants.json", "x") as f:
        json.dump(k, f, allow_nan=False)
    with open(out / "edges.npz", "xb") as f:
        np.savez(f, **{f"edges_{i}": e for i, e in enumerate(edges)})
    for i in (0, 1):
        with open(out / f"minos-{i}.npy", "xb") as f:
            np.save(f, scale[i])
    return k


if __name__ == "__main__":
    if len(sys.argv) != 7:
        stop("see the first lines of this file for the call")
    a = sys.argv
    k = make(Path(a[1]).resolve(), (Path(a[2]), a[3]), (Path(a[4]), a[5]), Path(a[6]))
    count = sum(len(v) if isinstance(v, list) else 1 if isinstance(v, str) else sum(map(len, v.values())) for v in k["groups"].values())
    print(f"constants.json: {count + 7} unfoldings and period truths, {len(k['flux_weights'])} flux weights, "
          f"{sum(r < 0 for r in k['region_of_fine_cell'])} fine cells in none of the sixteen")
