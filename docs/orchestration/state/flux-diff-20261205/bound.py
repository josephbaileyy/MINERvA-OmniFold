"""Bound the integrated flux reachable by any playlist weighting (local, committed records only).

Input: the playlist-spread record fluxcheck.json. Each playlist's
``flux_sum_m2_per_pot`` is the sum of the 14 equal p_T bins of
``pTmu_reweightedflux_integrated``, i.e. 14 x Phi (stageA/REPORT.md:158).

Positive control: the data-POT-weighted mean of the 12 playlists, the rule of
2d-unfolding/combine_flux_MEFHC.py, must reproduce the MEFHC value.
"""

import hashlib
import json
import sys

NBINS = 14
M2_TO_CM2 = 1e-4
REF7 = 6.32e-8  # Ref. [7], c07prime/DETERMINATION.md:23
OURS = 6.2433433768512e-8  # stageA/REPORT.md:158, converted to cm^-2/POT

path = sys.argv[1]
raw = open(path, "rb").read()
data = json.loads(raw)
playlists = {k: v for k, v in data.items() if k != "MEFHC"}

phi = {k: v["flux_sum_m2_per_pot"] / NBINS * M2_TO_CM2 for k, v in playlists.items()}
pot = {k: v["data_POTUsed"] for k, v in playlists.items()}
mc_pot = {k: v["mc_POTUsed"] for k, v in playlists.items()}

combined = sum(phi[k] * pot[k] for k in phi) / sum(pot.values())
recorded = data["MEFHC"]["flux_sum_m2_per_pot"] / NBINS * M2_TO_CM2
lo, hi = min(phi.values()), max(phi.values())

out = {
    "input": path,
    "input_sha256": hashlib.sha256(raw).hexdigest(),
    "n_playlists": len(phi),
    "phi_cm2_per_pot_by_playlist": phi,
    "distinct_values": sorted(set(round(v, 18) for v in phi.values())),
    "control_data_pot_weighted": combined,
    "control_recorded_MEFHC": recorded,
    "control_rel_diff": combined / recorded - 1,
    "control_vs_stageA_rel_diff": combined / OURS - 1,
    "alt_mc_pot_weighted": sum(phi[k] * mc_pot[k] for k in phi) / sum(mc_pot.values()),
    "alt_equal_weight": sum(phi.values()) / len(phi),
    "bound_min": lo,
    "bound_max": hi,
    "ref7": REF7,
    "ref7_minus_max_rel": REF7 / hi - 1,
    "ref7_inside_bound": lo <= REF7 <= hi,
}
json.dump(out, sys.stdout, indent=1)
print()
