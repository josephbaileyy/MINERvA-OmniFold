"""Dry run of trial_all.check: open members only; the response and run periods are made up, so whatever contains them must come out over."""
import json, sys, time
from pathlib import Path
import numpy as np
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2], sys.argv[3]]
import trial_all as T
N, P, V, R = T.N, T.P, T.V, T.R
t0 = time.time(); F = T.Files(T.OPEN); A = Path(T.ASSEMBLY)
a = P.parse(F.raw(A / "inputs.json.txt", next(iter(T.OPEN))), "inputs"); v2 = F.npz(A / "assembly.npz", T.NPZ)
d = json.load(open(sys.argv[2] + "/inputs.json.txt"))
want, cls, x, heads = P.expected(), P.assembly_classes(F, a, A), {}, {}
for n in want:
    for s in want[n]: x[s], pm, um = P.member(F, cls[n][s], s, want[n][s]); heads[s] = um
z = {f"union_edges_{i}": e for i, e in enumerate(V.UNION)} | {"central": x["data_b-_j-"], "normalization": a["normalization_fraction"]}
z["first_reported_pz"] = P.first_reported(P.record(F, P.V1_VALUES)); z["cell16_of_union"] = P.cells16(F.pin(A, a["h2_definition"]), a["h2_definition"]["fine_map_sha256"])
fl = [l.split() for l in F.pin(A, a["flux_constraint"]).decode().splitlines()]
z["flux_weights"] = np.array([w for _, w in sorted((int(t[1]), float(t[2])) for t in fl if len(t) == 3 and t[0] == "Flux" and int(t[1]) < 100)])
q = F.npz(A / a["x01"]["path"], a["x01"]["sha256"]); z["minos_scale"], z["flux"] = np.asarray(q["scale"], float), np.asarray(q["phi_cv"], float)
n = heads["data_b-_j-"]["normalization"]; z["n_nucleons"], z["data_pot"] = float(n["n_nucleons"]), float(n["data_pot"])
z["stat"] = np.array([x[f"data_b{b}_j{100+b}"] for b in range(1, 2001)])
z["seed"] = np.array([z["stat"][:20]] + [[x[f"S1seed{s}_b{b}_j{100+b}"] for b in range(1, 21)] for s in P.OTHER_SEEDS])
for b, k in P.BANDS.items(): z[f"universe/{b}"] = np.array([x[f"S1_{b}_{i}"] for i in range(k)])
for b in R.LATERAL: z[f"lateral/{b}"] = np.array([x[f"lat_{b}_{i}_b-_j-"] for i in (0, 1)])
for v, s in P.model_pins(F).items(): z[f"model/{v}"] = P.member(F, {k: (Path(d["models"][v][k]), s[k]) for k in s}, v, {})[0]
for s in V.SPECIES: z |= {f"cresp/{s}_m1": z["central"], f"cresp/{s}_p1": z["central"] * 1.001}
for i, p in enumerate(V.PERIODS): z |= {f"period/{p}": z["central"] * (1 + i / 100), f"period_truth/{p}": z["central"], f"exposure_share/{p}": (0.25, 0.25, 0.5)[i]}
z["C_e"] = v2["C_e"]; z["C_e_infl"] = N.inflate(v2["C_e"])[0]
z |= P.events(F, d["central"], Path(sys.argv[2]), heads["data_b-_j-"]["product_identity_sha256"])
out = T.check(z, v2, P.theirs(Path(sys.argv[2]), T.INPUTS), {"C_resp": {"/made up": np.eye(16)}, "C_PL5D": {}})
sys.exit(T.tell(out, time.time() - t0))
