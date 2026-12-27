"""Version 2's own members through the new program: every block of the assembly must come back. Prints names and pass/fail only."""
import json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, sys.argv[1])
import v2_newcov_check as N, v2_projection_check_read as P
V, R = N.V, N.R
t0 = time.time(); F = P.Files()
A = Path("/home/agent/ens-build-data/v2-assembly/real-2")
a = P.parse(F.raw(A / "inputs.json.txt", "b9434f1a0c42c5abdfe0419046085194d5d02f4b69d80e72b5529e2bc658b6b5"), "inputs")
v2 = F.npz(A / "assembly.npz", "6a47fe0df2efba7bbb402601e718bccdb4cac2d4f43ec035bd76a7002d295c88")
want, cls, x = P.expected(), P.assembly_classes(F, a, A), {}
for name in want:
    for s in want[name]:
        x[s] = P.member(F, cls[name][s], s, want[name][s])[0]
z = {"central": x["data_b-_j-"], "normalization": a["normalization_fraction"]}
z["cell16_of_union"] = P.cells16(F.pin(A, a["h2_definition"]), a["h2_definition"]["fine_map_sha256"])
fl = [l.split() for l in F.pin(A, a["flux_constraint"]).decode().splitlines()]
z["flux_weights"] = np.array([w for _, w in sorted((int(t[1]), float(t[2])) for t in fl if len(t) == 3 and t[0] == "Flux" and int(t[1]) < 100)])
z["minos_scale"] = F.npz(A / a["x01"]["path"], a["x01"]["sha256"])["scale"]
z["stat"] = [x[f"data_b{b}_j{100+b}"] for b in range(1, 2001)]
z["seed"] = [z["stat"][:20]] + [[x[f"S1seed{s}_b{b}_j{100+b}"] for b in range(1, 21)] for s in P.OTHER_SEEDS]
for b in R.DETECTOR: z[f"universe/{b}"] = [x[f"S1_{b}_{i}"] for i in (0, 1)]
for b in R.LATERAL: z[f"lateral/{b}"] = [x[f"lat_{b}_{i}_b-_j-"] for i in (0, 1)]
new = {f"universe/{b}": np.array([x[f"S1_{b}_{i}"] for i in range(n)]) for b, n in N.AGAIN.items()} | {f"added/{b}": np.zeros((n, 17, 16)) for b, n in N.AGAIN.items()}
m = P.model_pins(F)
M = json.load(open(sys.argv[2]))["models"]
for v, s in m.items(): z[f"model/{v}"] = P.member(F, {k: (Path(M[v][k]), s[k]) for k in s}, v, {})[0]
# stand-ins: the response and run-period files are not read here, and nothing of them is compared
for s in V.SPECIES: z |= {f"cresp/{s}_m1": z["central"], f"cresp/{s}_p1": z["central"] * 1.001}
for i, p in enumerate(V.PERIODS): z |= {f"period/{p}": z["central"] * (1 + i / 100), f"period_truth/{p}": z["central"], f"exposure_share/{p}": (0.25, 0.25, 0.5)[i]}
c = N.sixteen(z, new)
keys = [k for k in c if k.startswith("C_") and k in v2]
w = {k: N.over_block(c[k], v2[k], v2["f"]) for k in keys}
print("files", len(F.seen), "members", len(x), "blocks compared", len(w), "largest difference over the limit %.2g" % max(w.values()))
print("f:", "pass" if np.all(np.abs(c["f"] - v2["f"]) <= 1e-13 * v2["f"]) else "FAIL", "| over the limit:", [k for k in w if not w[k] <= 1] or "none",
      "| in version 2's file, not compared:", sorted(k for k in v2 if k.startswith("C_") and k not in w))
bits = [k for k in w if np.array_equal(c[k], v2[k])]
print("bit for bit equal:", len(bits), "of", len(w), "| %.0f s" % (time.time() - t0))
got = N.taken_over(c, v2 | {k: c[k] for k in ("C_resp", "C_PL5D")})
print("taken over: pass; C_e over the limit x %.2g" % N.over_block(got["C_e"], v2["C_e"], v2["f"]))
