#!/usr/bin/env python3
"""The GiBUU hybrid truth against the simulation (the prior) at high p_parallel: the ratio of their total cross sections above 10 GeV/c.
    python -I gibuu_range.py SCIENCE_FOLDER > gibuu-range.json
Simulated truths of the 135 MeV version only: no data, nothing unfolded. The two inputs are named and pinned below; they are not in the repository.
The simulation is recovered twice, from GiBUU's and from NuWro's truth divided by its stored ratio, and both must agree."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FILES = {"step1/main-1.npz": "d8dd706f901b5001ec0f9e031585c7d0261859fdb780bc60317cfb0cdfdd899d",
         "bias2/weights-1.npz": "9721267250889deb9525ad9b866837b8101b88da94ea82386565a5fd5d078d88"}
SHAPE = (14, 16, 7, 7, 6)  # pT, p_parallel, E_avail, q3, W
EDGES = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]  # p_parallel, GeV/c

root = Path(sys.argv[1])
for name, want in FILES.items():
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != want:
        sys.exit(f"STOP {name}: another sha256")
with np.load(root / "step1/main-1.npz", allow_pickle=False) as z:
    truth = {k: z[f"A7_{k}_T"].astype(float) for k in ("gibuu", "nuwro")}
with np.load(root / "bias2/weights-1.npz", allow_pickle=False) as z:
    ratio = {k: np.nan_to_num(z[f"A7_{k}"].astype(float)) for k in ("gibuu", "nuwro")}


def by_p_parallel(x):
    return x.reshape(SHAPE).sum((0, 2, 3, 4))


via_nuwro = np.divide(truth["nuwro"], ratio["nuwro"], out=np.zeros(truth["nuwro"].size), where=ratio["nuwro"] > 0)
via_gibuu = np.divide(truth["gibuu"], ratio["gibuu"], out=np.zeros(truth["gibuu"].size), where=ratio["gibuu"] > 0)
both = (ratio["nuwro"] > 0) & (ratio["gibuu"] > 0)
apart = float(np.max(np.abs(via_nuwro[both] - via_gibuu[both])) / via_nuwro.max())
if apart > 1e-6:
    sys.exit(f"STOP: the two ways to the simulation differ by {apart:.2e} of the largest cell")
k = EDGES.index(10)
sim, gib = by_p_parallel(via_nuwro), by_p_parallel(truth["gibuu"])
print(json.dumps({"what": "GiBUU hybrid truth over the simulation, total cross section, 135 MeV version, simulated truths only",
                  "p_parallel edges (GeV/c)": EDGES,
                  "ratio above 10 GeV/c": round(float(gib[k:].sum() / sim[k:].sum()), 4),
                  "ratio below 10 GeV/c": round(float(gib[:k].sum() / sim[:k].sum()), 4),
                  "ratio in each bin": [round(float(a / b), 4) for a, b in zip(gib, sim)],
                  "inputs (sha256)": FILES}, indent=1))
