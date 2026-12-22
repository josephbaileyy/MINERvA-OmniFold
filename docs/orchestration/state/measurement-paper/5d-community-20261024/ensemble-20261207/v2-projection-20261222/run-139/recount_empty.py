#!/usr/bin/env python3
"""The (E_avail, q3) view's empty bins, counted again with numpy.histogram2d, and its least populated bins.

    python3 -I recount_empty.py EMPTY.json TABLE.npz

It reads the true E_avail and q3 of the simulated events only. No unfolded value and no weight is read."""
import json
import sys

import numpy as np

A, Q = [0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100], [0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100]        # GeV, GeV/c: the declaration's edges
said = json.load(open(sys.argv[1]))["binnings"]["J-Eav-q3"]["empty"]
with np.load(sys.argv[2]) as z:
    n = np.histogram2d(z["truth_eavail"].astype(float), z["truth_q3"].astype(float), bins=[A, Q])[0].astype(int).ravel()
none = np.flatnonzero(n == 0).tolist()
print(f"empty here {none}\nthe same as empty.json: {none == said}")
print(f"in every one of them E_avail is above q3 throughout: {all(A[c // 7] >= Q[c % 7 + 1] for c in none)}")
for c in sorted(np.flatnonzero(n), key=lambda c: n[c])[:5]:
    print(f"bin {c}: E_avail {A[c // 7]} to {A[c // 7 + 1]}, q3 {Q[c % 7]} to {Q[c % 7 + 1]}: {n[c]} simulated events")
raise SystemExit(none != said)
