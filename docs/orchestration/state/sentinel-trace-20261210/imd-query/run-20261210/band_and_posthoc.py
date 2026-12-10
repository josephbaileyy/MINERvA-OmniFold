"""Band record (cov2d condition 2) and the post-hoc IMD energy check, read from the committed s.out.txt only.

Run from this directory: python3 -I -B band_and_posthoc.py
"""
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M_E = 0.51099895  # MeV, PDG (same constant as imd_verify.py)
raw = (HERE / "s.out.txt").read_bytes()
r = json.loads(raw)
print("source s.out.txt sha256", hashlib.sha256(raw).hexdigest(), "bytes", len(raw))

print("\n== BAND RECORD: login x pscratch O_NOATIME, 12 inputs ==")
tot, moved = 0, 0
for pl in sorted(r["inputs"]):
    i = r["inputs"][pl]
    same = i["atime_ns_before"] == i["atime_ns_after"]
    moved += not same
    tot += i["bytes"]
    print(f"{pl} bytes={i['bytes']} atime_ns_before={i['atime_ns_before']} atime_ns_after={i['atime_ns_after']} "
          + ("UNCHANGED" if same else "MOVED"))
print(f"total bytes={tot} max_bytes={max(i['bytes'] for i in r['inputs'].values())} moved={moved}")

print("\n== POST-HOC (not a contract control): q3 energy balance without |pdg|>=1e9 remnants ==")
d = r["populations"]["q3_undefined"]
off, n = d["fs_offsets"], d["n"]
res_all, res_light, remn = [], [], []
for k in range(n):
    pdg = d["fs_pdg"][off[k]:off[k + 1]]
    e = d["fs_E"][off[k]:off[k + 1]]
    res_all.append(d["mc_incomingE"][k] + M_E - sum(e))
    res_light.append(d["mc_incomingE"][k] + M_E - sum(x for p, x in zip(pdg, e) if abs(p) < 10**9))
    remn.append(tuple(sorted(p for p in pdg if abs(p) >= 10**9)))
res_all, res_light = np.abs(res_all), np.abs(res_light)
print(f"n={n} |resid| with remnant: median {np.median(res_all):.4g} MeV max {res_all.max():.4g}; pass<1MeV {(res_all < 1).sum()}")
print(f"n={n} |resid| without remnant: median {np.median(res_light):.4g} MeV max {res_light.max():.4g}; pass<1MeV {(res_light < 1).sum()}")
print("remnant codes:", Counter(remn).most_common())
q2 = np.asarray(d["mc_Q2"])
print("mc_Q2 distinct values in q3 rows:", sorted(set(q2.tolist()))[:5], "count", len(set(q2.tolist())))
