#!/usr/bin/env python3
"""Time and peak memory of the check's arithmetic (v2_projection_check_read.ours) on MADE-UP arrays of the real size.

    python3 full_size.py <share of the real size, up to 1>

Prints times, shapes and memory; no value. The reading of the files is not timed here.
"""
import resource
import sys
import time
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[6] / "nd-unfolding"
sys.path.insert(0, str(ND))
import v2_projection_check_read as T  # noqa: E402
V, R = T.V, T.R

share = float(sys.argv[1])
n_stat, n_events = max(24, int(2000 * share)), int(32849103 * share)
t0, r = time.time(), np.random.default_rng(1)
first = T.first_reported(T.record(T.Files(), T.V1_VALUES))
pub = np.searchsorted(V.PUB_PT, V.UNION[0][:-1], side="right") - 1
u = r.uniform(1, 2, V.SHAPE) * (np.arange(16) >= first[:, None])[pub][:, :, None, None, None]


def some(*n):
    x = np.empty((*n, *V.SHAPE))
    for i in np.ndindex(*n):
        x[i] = u * r.uniform(0.95, 1.05, (17, 1, 7, 7, 6))
    return x


z = {f"union_edges_{i}": e for i, e in enumerate(V.UNION)} | {"published_pt": V.PUB_PT, "first_reported_pz": first, "central": u, "stat": some(n_stat), "normalization": 0.014,
     "flux_weights": r.uniform(1, 2, 100), "minos_scale": r.uniform(0.9, 1.1, (2, 14)), "flux": np.linspace(1, 2, 14), "n_nucleons": 3e30, "data_pot": 1e21, "C_e": np.eye(16), "C_e_infl": 2 * np.eye(16)}
z["cell16_of_union"] = T.cells16((ND / "pv-ladder/readouts/h2_definition.json").read_bytes(), "930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c")
z["seed"] = some(5, 20)
z |= {f"universe/{k}": some(n) for k, n in T.BANDS.items()} | {f"lateral/{k}": some(2) for k in R.LATERAL}
z |= {f"cresp/{s}_{e}": some()[()] for s in V.SPECIES for e in ("m1", "p1")} | {f"model/{v}": some()[()] for v in ("tune_v1", *V.VERTICES)}
z |= {f"{k}/{P}": some()[()] for k in ("period", "period_truth") for P in V.PERIODS} | {f"exposure_share/{P}": e for P, e in zip(V.PERIODS, (0.5, 0.3, 0.2))}
x = np.empty((n_events, 5), "f4")
for i, e in enumerate(V.UNION):
    x[:, i] = r.uniform(e[0], e[-1], n_events)
x[::50, 3:] = -9999
z |= {"event_xyz": x, "event_w": r.uniform(1, 2, n_events), "event_prior": r.uniform(1, 2, n_events)}
z["event_fine_index"] = np.where(V.has_hadronic(x), 0, -1).astype("i4")
t1 = time.time()
print(f"{n_stat} replicas, {n_events} events; made-up arrays ready after {t1 - t0:.0f} s, {sum(np.asarray(v).nbytes for v in z.values()) / 1e9:.2f} GB", flush=True)
out = T.ours(z)
print(f"{len(out)} arrays in {time.time() - t1:.0f} s; peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / 1e9:.1f} GB")
