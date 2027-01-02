"""Compare limitation-resolver's numbers with study-helper's, group by group. Prints agreement only, no size."""
import json
from pathlib import Path
import numpy as np
L = Path("/home/agent/lr-data")
m = np.load(L/"gibuu-corrected-20270102/numbers-lr.npz")
s = np.load("/home/agent/codex-agents/study-helper/out/INDEPENDENT-GIBUU/numbers.npz", allow_pickle=False)
low = json.loads((L/"gibuu-corrected-20270102/summary.json").read_text())["not_above_zero"]
seen, group = set(), {}


def put(g, a, b, exact=False):
    a, b = (np.asarray(x, float).ravel() for x in (a, b))
    assert a.shape == b.shape, g
    d = float(np.max(np.abs(a-b)/np.where(b != 0, np.abs(b), 1)))      # where study-helper has 0, the absolute difference
    zero = np.array_equal(a == 0, b == 0)
    w = group.setdefault(g, [0, 0., True])
    w[0] += a.size; w[1] = max(w[1], d); w[2] &= zero and (d == 0 if exact else d <= 1e-9)


for k in m.files:
    p = k.split("/")
    if p[0] == "ratio":
        continue
    o = f"{p[0]}__{p[1]}__{p[2].replace('-', '_')}__"+{"x": "xsec", "e": "error", "n": "events"}[p[3]]
    what = "135 MeV" if p[0] == "gen135" else "139.57 MeV, nine variants"
    put(f"{what}, {p[1]}, {dict(x='cross section', e='statistical error', n='number of events')[p[3]]}", m[k], s[o], p[3] == "n")
    seen.add(o)
for w in ("today", "corrected"):
    put(f"ratio r, {w}", m[f"ratio/{w}/r"], s[f"r_{w}"]); put(f"factor k, {w}", m[f"ratio/{w}/k"], s[f"k_{w}"])
    put(f"kinds of ratio, {w}", m[f"ratio/{w}/kinds"], s[f"counts_{w}"], True); seen |= {f"{x}_{w}" for x in ("r", "k", "counts")}
for k in m.files:
    if k.startswith("ratio/D/") and (o := "D__"+k[8:].replace("-", "_")) in s.files:
        put("change of the ratio, D", m[k], np.nan_to_num(s[o])); seen.add(o)
rep = [json.loads((L/f"gibuu-ratio-20270101/{w}/L-5D-PV/ratios.json").read_text())["vertices"]["gibuu"] for w in ("as-now", "corrected")]
for w, r in zip(("today", "corrected"), rep):
    put(f"kind of every cell, {w}", [dict(fine=1, coarse=2).get(x, 0) for x in r["label"]], s[f"mode_{w}"], True); seen.add(f"mode_{w}")
g, var, gref = (np.array(rep[1][k]) for k in ("g", "var", "gref"))
pz = np.arange(65856)//294 % 16
used = np.load("/home/agent/director-tools/hub/gibuu-ch-pilot-20270101/independent-1/ratio-cells.npz")["used"]
region = used & (gref > 0) & (pz < 12)
bad = region & (var > 0) & (g <= 0)
put("region of the ratio", region, s["gen__fineB__mask"], True)
put("cells at or below zero in it", np.flatnonzero(bad), s["gen__fineB__nonpos"], True)
put("their share", -g[bad].sum()/g[region].sum(), abs(s["gen__fineB__share"]))
for v in s["variants"]:
    for p in {k.split("__")[2] for k in s.files if k.startswith(f"{v}__corrected__")}:
        o = f"{v}__corrected__{p}__nonpos"
        group.setdefault("bins at or below zero (none in both)", [0, 0., True])
        group["bins at or below zero (none in both)"][2] &= s[o].size == 0; group["bins at or below zero (none in both)"][0] += 1; seen.add(o)
for k, (n, d, ok) in group.items():
    print("AGREE " if ok else "DIFFER", f"{d:.1e}", n, k)
print("all agree" if all(x[2] for x in group.values()) else "NOT ALL", "; theirs not compared:", sorted({k.split("__")[-1] if "fine" in k else k.split("__")[0] for k in s.files if k not in seen}))
