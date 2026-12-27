#!/usr/bin/env python3
"""constants.json, edges.npz and the MINOS scales of the package, from files that version 2 pins. No number is typed here except
the normalization uncertainty, which the scaling file's own record must repeat.

    python3 mk_constants.py REPO INFLATION SHA256 CENTRAL_SIDE SHA256 OUT_DIR [OWN SHA256]

REPO: a checkout. INFLATION: vf_block.npz with C_e and C_e_infl. CENTRAL_SIDE: the central unfolding's union-grid file (for the
number of nucleons and the beam exposure). OUT_DIR gets constants.json, edges.npz, minos-0.npy, minos-1.npy; nothing is overwritten.
OWN: own.json of ens-build's mk_own.py, for the new files of flux and interaction. From their record.added.npz come the factors that these
unfoldings use for events without a true q3 or W. Without OWN the constants say that there are none, and newbins.py calls muon bins a trial.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

from mk_list import package_name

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


def own_factors(own: tuple[Path, str], names: list[str], flux_names: set[str], central, edges_pt, per_weight) -> dict:
    """{unfolding: factor per pT row}: one over flux, nucleons and exposure that this very run divided by. Every file is held to the sum in its list."""
    out = {}
    for step in json.loads(pinned(*own))["steps"]:
        check = json.loads(pinned(Path(step["check"]["path"]), step["check"]["sha256"]))
        rows = list(csv.DictReader(io.StringIO(pinned(Path(step["members"]["path"]), step["members"]["sha256"]).decode()), delimiter="\t"))
        if check["pass"] is not True or check["members_sha256"] != step["members"]["sha256"]:
            stop("a step's own check didn't pass, or belongs to another list")
        for r in rows:
            if r["class"] != "own-weights":
                continue
            name = package_name(r["run"])
            with np.load(io.BytesIO(pinned(Path(step["root"], r["run"], "record.added.npz"), r["added_sha256"])), allow_pickle=False) as z:
                if str(z["run"]) != r["run"] or name in out or not np.array_equal(z["flux_edges_pt"], edges_pt) or z["flux"].shape != central.shape:
                    stop(f"{r['run']}: its record belongs to another run or grid")
                if int(z["flux_universe"]) != (int(name[5:]) if name in flux_names else -1):
                    stop(f"{r['run']}: another flux than its name says")
                f = per_weight((edges_pt[1:] + edges_pt[:-1]) / 2, np.asarray(z["flux"], float), float(z["n_nucleons"]), float(z["data_pot"]))
            if not np.all(np.isfinite(f)) or not np.all(f > 0) or (name not in flux_names and np.abs(f / central - 1).max() > 1e-12):
                stop(f"{r['run']}: a factor that isn't positive, or an interaction variation with another flux than the central one")
            out[name] = f.tolist()
    if sorted(out) != sorted(names):
        stop(f"{len(out)} own factors, not those of the {len(names)} unfoldings of flux and interaction")
    return out


def make(repo: Path, inflation: tuple[Path, str], side: tuple[Path, str], out: Path, own: tuple[Path, str] | None = None) -> dict:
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
         "own_factor_by_pt": None,
         "limits": {a: [e[0], e[-1]] for a, e in zip(AXES, edges)}, "fine_edges": {a: e.tolist() for a, e in zip(AXES, edges)},
         "sources": {**{a: {"path": p, "sha256": s} for a, (p, s) in PINS.items()}, "scaling": {"path": inflation[0].name, "sha256": inflation[1]},
                     "exposure_and_nucleons": {"path": side[0].name, "sha256": side[1]}}}
    if own:
        flux, inter = ([m for names in k["groups"][t].values() for m in names] for t in ("flux", "interaction"))
        k["own_factor_by_pt"] = own_factors(own, flux + inter, set(flux), np.array(k["factor_by_pt"]), edges[0], vp.per_weight)
        k["sources"]["own_weights"] = {"path": own[0].name, "sha256": own[1]}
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
    if len(sys.argv) not in (7, 9):
        stop("see the first lines of this file for the call")
    a = sys.argv
    k = make(Path(a[1]).resolve(), (Path(a[2]), a[3]), (Path(a[4]), a[5]), Path(a[6]), (Path(a[7]), a[8]) if len(a) == 9 else None)
    count = sum(len(v) if isinstance(v, list) else 1 if isinstance(v, str) else sum(map(len, v.values())) for v in k["groups"].values())
    print(f"constants.json: {count + 7} unfoldings and period truths, {len(k['flux_weights'])} flux weights, "
          f"{sum(r < 0 for r in k['region_of_fine_cell'])} fine cells in none of the sixteen")
