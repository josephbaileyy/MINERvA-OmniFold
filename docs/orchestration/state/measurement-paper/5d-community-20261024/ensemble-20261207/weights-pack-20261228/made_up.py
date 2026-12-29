"""A small package of made-up events in the real package's form. python3 made_up.py FOLDER [SEED]"""
import json
import sys
from pathlib import Path

import h5py
import numpy as np

EDGES = {"pt": [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], "pz": [1.5, 3, 5, 10, 20, 60],
         "eavail": [0, .1, .5, 100], "q3": [0, .4, .8, 100], "W": [0, 1.2, 1.8, 100]}
AX = list(EDGES)
SHAPE = tuple(len(EDGES[a]) - 1 for a in AX)
GROUPS = {"statistics": [f"stat_{b}" for b in range(1, 31)], "flux": {"Flux": [f"Flux_{i}" for i in range(6)]},
          "interaction": {"2p2h": ["2p2h_0", "2p2h_1", "2p2h_2"], "MaRES": ["MaRES_0", "MaRES_1"],
                          "HighQ2": ["HighQ2_0", "HighQ2_1"], "LowQ2": ["LowQ2_0", "LowQ2_1"]},
          "detector": {"MinosEfficiency": ["MinosEfficiency_0", "MinosEfficiency_1"]},
          "shifted_kinematics": {"BeamAngleX": ["lat_BeamAngleX_0", "lat_BeamAngleX_1"]},
          "response": {"proton": ["proton_m1", "proton_p1"], "em": ["em_m1", "em_p1"]},
          "shape_reference": "tune_v1", "starting_shape": ["genie_mec", "nuwro", "gibuu"]}
NO_ROW = ("lat_", "proton", "em_", "period_", "truth_")


def make(folder: Path, seed: int = 1, n: int = 40000) -> None:
    r = np.random.default_rng(seed)
    (folder / "weights").mkdir(parents=True)
    x = {a: r.uniform(0, 1, n) ** (2 if a != "pz" else 1.3) * (EDGES[a][-1] * (1 if a in ("pt", "pz") else .03) - EDGES[a][0]) + EDGES[a][0] for a in AX}
    x["pt"][:5], x["pz"][5:9] = EDGES["pt"][5], EDGES["pz"][-1]        # values on an edge
    x = {a: v.astype(np.float32) for a, v in x.items()}
    odd = np.concatenate([np.flatnonzero((x["pt"] < .07) & (x["pz"] > 10))[::3], r.choice(n, 30, replace=False)])
    x["q3"][odd[::2]], x["W"][odd[1::2]] = -9999, -9999
    i = [np.clip(np.searchsorted(EDGES[a], x[a].astype(float), side="right") - 1, 0, SHAPE[k] - 1) for k, a in enumerate(AX)]
    cell = np.ravel_multi_index(i, SHAPE)
    cell[(x["q3"] == -9999) | (x["W"] == -9999)] = -1
    prior = r.gamma(3, 1 / 3, n)
    size = int(np.prod(SHAPE))
    flux = 1 + .1 * np.arange(SHAPE[0]) / SHAPE[0]
    per_event = 1e-42 / flux                                           # by pt row
    with h5py.File(folder / "events.h5", "w") as f:
        f["entry"] = np.arange(n, dtype=np.uint32) * 3
        for a in AX:
            f[a] = x[a]
        f["w_prior"], f["cell"] = prior, cell.astype(np.int32)
    names, columns, own = [], {}, {}
    def add(name, w, scale=1.0):
        w = w.astype(np.float32)
        s = np.bincount(cell[cell >= 0], weights=w[cell >= 0].astype(float), minlength=size)
        done = 1 + 2e-5 * (np.arange(size) % 7 == 0)
        phi = np.where(s != 0, per_event[np.unravel_index(np.arange(size), SHAPE)[0]] * scale / done, 0)
        if name.startswith(NO_ROW):
            w = w.copy()
            w[cell < 0] = np.nan
        names.append(name)
        columns[name] = (w, phi)
    push = 1 + .2 * np.sin(3 * x["pt"]) + .1 * (np.clip(x["W"], 0, 3) / 3)
    base = prior * push
    add("central", base)
    for b, name in enumerate(GROUPS["statistics"]):
        add(name, base * r.poisson(1, n) * (1 + .01 * r.normal() * x["pt"]))
    for g in ("flux", "interaction", "detector", "shifted_kinematics", "response"):
        for band in GROUPS[g].values():
            for m in band:
                a, c = r.normal(0, .05, 2)
                scale = 1 + r.normal(0, .02)
                w = base * np.exp(a * np.clip(x["q3"], 0, 3) + c * x["pt"])
                if m in ("HighQ2_1", "LowQ2_1"):                    # a few negative weights, as in version 2; in LowQ2_1 also every event of one fine cell
                    held = np.bincount(cell[cell >= 0], minlength=size)
                    few = [*np.flatnonzero(cell == held.argmax())[:3], np.flatnonzero(cell < 0)[0]]
                    if m == "LowQ2_1":
                        few += [*np.flatnonzero(cell == np.flatnonzero(held == 2)[0])]
                    w[few] *= -.05
                add(m, w, scale)
                own[m] = per_event * scale                              # what one weight counts without a true q3 or W
    add("tune_v1", base)
    for m in GROUPS["starting_shape"]:
        add(m, base * np.exp(r.normal(0, .1) * np.clip(x["W"], 0, 3)))
    for p in ("PA", "PB", "PC"):
        t = prior * r.choice([0, 1], n, p=[.6, .4])
        add(f"truth_{p}", t)
        add(f"period_{p}", t * push * np.exp(r.normal(0, .05) * x["pt"]))
    order = [m for m in names if not m.startswith("stat_")], [m for m in names if m.startswith("stat_")]
    for k, part in enumerate((order[0], order[1][:15], order[1][15:])):
        with h5py.File(folder / "weights" / f"w{k}.h5", "w") as f:
            for m in part:
                f.create_dataset(m, data=columns[m][0], chunks=(8192,), shuffle=True, compression="gzip")
    used = np.unique(cell[cell >= 0])
    with h5py.File(folder / "factors.h5", "w") as f:
        f["names"], f["cells"] = np.array(names, dtype=h5py.string_dtype()), used
        f["phi"] = np.array([columns[m][1][used] for m in names])
        f.attrs["fine_cells"] = size
    sub = np.indices(SHAPE).reshape(5, -1)
    region = (sub[0] >= 7) * 8 + (sub[1] >= 3) * 4 + (sub[2] >= 1) * 2 + (sub[4] >= 1)
    region[(sub[2] == 2) & (sub[0] == 0)] = -1                          # fine cells in none of the sixteen
    A = r.normal(size=(16, 16)) * 1e-41
    (folder / "constants.json").write_text(json.dumps({"groups": GROUPS, "flux_weights": r.uniform(.2, 1, 6).tolist(), "normalization": .014,
               "period_exposure": {"PA": .5, "PB": .3, "PC": .2}, "region_of_fine_cell": region.tolist(),
               "own_factor_by_pt": {m: own[m].tolist() for g in ("flux", "interaction") for band in GROUPS[g].values() for m in band},
               "scaling_16": (A @ A.T * 1e-2).tolist(), "factor_by_pt": per_event.tolist(), "pt_edges_fine": EDGES["pt"],
               "limits": {a: [EDGES[a][0], EDGES[a][-1]] for a in AX}}))


if __name__ == "__main__":
    make(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
