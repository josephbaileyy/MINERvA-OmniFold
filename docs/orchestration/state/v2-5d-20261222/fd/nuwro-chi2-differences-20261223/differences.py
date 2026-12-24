#!/usr/bin/env python3
"""Do NuWro's three chi2 values against version 2's sixteen regions differ by more than the statistics of the NuWro samples?

    OPENBLAS_CORETYPE=Zen OPENBLAS_NUM_THREADS=1 python3 -I -B differences.py [REPOSITORY]      prints differences.txt

direct   NuWro run directly on hydrocarbon
sum      NuWro on carbon, 12 parts, plus a separate hydrogen sample, 1 part
carbon   NuWro on carbon alone; the same sample as in `sum`

Reads three committed files and nothing else. It first makes the three recorded chi2 again, to 1e-9. The statistical error of a chi2 difference
comes from repeats: each sample is drawn 40,000 times around its own prediction, with its own statistical error, independently in each region. The
hydrogen part's error is what `sum` has beyond its carbon part. Only the samples vary: our result and its covariance are the same in every repeat."""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np

B = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "docs/orchestration/state/v2-5d-20261222/fd/with-vf"
PINS = {"p2/gnat.vf.json": "d9b23805de97ae9868aad6b65f12c89bb7d75323158a20aef26bc75476cb9290", "p2/gdefs.vf.json": "d9239763310f3616db08a3adf8b37abca9c628222d8a68dad8bb5f9b8c3feaea", "data-product/fd_data_product_vf_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e.csv": "511b93d99a79600f25059e6d256bf62922baa9564bcdf8ad5bbb3ea971c9a9e9"}
raw = {k: (B / k).read_bytes() for k in PINS}
if any(hashlib.sha256(raw[k]).hexdigest() != h for k, h in PINS.items()): sys.exit("an input isn't the pinned file")
nat, defs = (json.loads(raw[k]) for k in list(PINS)[:2])
rows = list(csv.reader(raw[list(PINS)[2]].decode().splitlines()))
nat = nat["analysis_definitions"]
P = {"direct": nat["native_chi2"]["reported"], **{k: defs["generators"]["nuwro"][j]["analysis_definitions"]["chi2"]["reported"] for k, j in (("sum", "CH"), ("carbon", "carbon"))}}
cells = P["direct"]["cells"]
if not all(p["cells"] == cells and p["f"] == P["direct"]["f"] for p in P.values()) or rows[0][1:] != cells or [r[0] for r in rows[1:]] != cells: sys.exit("the files don't have the same regions or the same result")
M = np.array([[float(x) for x in r[1:]] for r in rows[1:]]); f = np.array(P["direct"]["f"])
g = {k: np.array(p["g"]) for k, p in P.items()}; v = {k: (np.array(p["sigma_Vg_over_f"]) * f) ** 2 for k, p in P.items()}
def chi2(x, var):
    """For one prediction, or for many (one per row)."""
    d = np.atleast_2d(f - x); return np.einsum("ij,ij->i", d, np.linalg.solve(M + np.diag(var), d.T).T)
c = {k: float(chi2(g[k], v[k])[0]) for k in P}
for k, p in P.items():
    if abs(c[k] / p["total"]["chi2"] - 1) > 1e-9: sys.exit(f"{k}: not the recorded chi2")
v_h = v["sum"] - (12 / 13) ** 2 * v["carbon"]      # the hydrogen part, as it stands in `sum`
if v_h.min() < 0: sys.exit("the hydrogen part would have a negative variance")
def repeats(centre, n=40_000, seed=20261223):
    r = np.random.default_rng(seed); e = lambda var: r.normal(size=(n, 16)) * np.sqrt(var)
    C = e(v["carbon"]); return {k: chi2(centre[k] + s, v[k]) for k, s in (("direct", e(v["direct"])), ("carbon", C), ("sum", 12 / 13 * C + e(v_h)))}
own = repeats(g)
out = [f"{k:7s} chi2 {c[k]:.3f} for 16 regions; statistical standard deviation from its own sample {own[k].std():.1f}" for k in P]
for a, b in (("direct", "sum"), ("direct", "carbon"), ("sum", "carbon")): out.append(f"{a} - {b}: {c[a] - c[b]:+.2f}, statistical standard deviation {(own[a] - own[b]).std():.1f}" + ("   (same carbon sample in both)" if a == "sum" else ""))
m = (g["direct"] + g["sum"]) / 2; same = repeats({"direct": m, "sum": m, "carbon": m}); d = same["direct"] - same["sum"]
out.append(f"if direct and sum had the same true prediction: standard deviation {d.std():.1f}, share of repeats that differ by at least {abs(c['direct'] - c['sum']):.2f}: {(abs(d) >= abs(c['direct'] - c['sum'])).mean():.2f}")
z = (g["direct"] - g["sum"]) / np.sqrt(v["direct"] + v["sum"])
if not np.allclose(z, nat["rule"]["z"], rtol=0, atol=1e-6): sys.exit("not the recorded z")
w = np.linalg.solve(M + np.diag((v["direct"] + v["sum"]) / 2), f - m); s = -2 * w * (g["direct"] - g["sum"]); e = 2 * abs(w) * np.sqrt(v["direct"] + v["sum"])
out += [f"direct against sum, region by region: sum of z^2 {(z ** 2).sum():.2f} for 16, largest |z| {abs(z).max():.2f}", "", f"region  direct %   sum %  direct-sum  +-      z   share of the chi2 difference (first order; they add up to {s.sum():.2f})  +-"]
for i in np.argsort(-abs(s)): out.append(f"{cells[i]}    {100 * (g['direct'] / f - 1)[i]:7.2f} {100 * (g['sum'] / f - 1)[i]:7.2f} {100 * ((g['direct'] - g['sum']) / f)[i]:8.2f} {100 * (np.sqrt(v['direct'] + v['sum']) / f)[i]:6.2f} {z[i]:6.2f} {s[i]:8.2f} {e[i]:6.2f}")
out += ["", "inputs (sha256):"] + [f"{h}  with-vf/{k}" for k, h in PINS.items()]
print("PRELIMINARY (not released), version 2, 139.57 MeV definition\n" + "\n".join(out))
