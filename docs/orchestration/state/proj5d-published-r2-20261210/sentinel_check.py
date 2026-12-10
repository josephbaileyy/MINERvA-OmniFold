"""Per published (pT, p||) bin: the share of the bin's unfolded weight carried by rows with no fine cell (fine_index < 0),
i.e. rows whose truth q3 or W is the -9999 sentinel (the second read's TASK 2 finding). Usage: sentinel_check.py INPUTS OUT_JSON
The 'restored' column is an ESTIMATE only: it assumes the dropped rows would enter with the same per-weight factor as the
bin's kept rows. It is not a cross section."""
import json, sys
from pathlib import Path
import numpy as np
inp, outp = Path(sys.argv[1]), Path(sys.argv[2])
w = np.load(inp / "weights.npz"); cj = json.loads((inp / "constants.json").read_text())
pt, pz, wu, fi = w["truth_pt"], w["truth_pz"], w["w_unfolded"], w["fine_index"]
q3, W, ea = w["truth_q3"], w["truth_W"], w["truth_eavail"]
bad = fi < 0
print("rows", len(pt), "fine_index<0:", int(bad.sum()), " q3==-9999:", int((q3 == -9999).sum()), " W==-9999:", int((W == -9999).sum()),
      " eavail==-9999:", int((ea == -9999).sum()), " q3&W both:", int(((q3 == -9999) & (W == -9999)).sum()))
ptE = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.40, 0.475, 0.55, 0.70, 0.85, 1.00, 1.25, 1.50, 2.50, 4.50])
edges = cj["edges"]; edges = eval(edges) if isinstance(edges, str) else edges
pzE = np.array(edges["pz"])
ip = np.searchsorted(ptE, pt, side="right") - 1; iz = np.searchsorted(pzE, pz, side="right") - 1
ok = (ip >= 0) & (ip < 14) & (iz >= 0) & (iz < 16)
tot = np.zeros((14, 16)); drop = np.zeros((14, 16))
np.add.at(tot, (ip[ok], iz[ok]), wu[ok]); np.add.at(drop, (ip[ok & bad], iz[ok & bad]), wu[ok & bad])
bins = json.loads((Path(sys.argv[3]) if len(sys.argv) > 3 else inp.parent / "proj5d-out.json").read_text())["bins"]
rows = []
for b in bins:
    i, j = b["ip"] - 1, b["iz"] - 1
    share = float(drop[i, j] / tot[i, j]) if tot[i, j] else 0.0
    rows.append({"bin": b["bin"], "rel": b["rel"], "dropped_share": share, "rel_if_restored_estimate": (1 + b["rel"]) / (1 - share) - 1})
rows.sort(key=lambda r: -abs(r["rel"]))
print("largest |rel| bins: rel, dropped-sentinel share of the bin's unfolded weight, rel if restored (ESTIMATE)")
for r in rows[:10]:
    print(f"  {r['bin']:32s} rel {r['rel']:+.4f}  dropped share {r['dropped_share']:.4f}  restored-estimate {r['rel_if_restored_estimate']:+.4f}")
big = [r for r in rows if r["dropped_share"] > 0.01]
print("bins with dropped share > 1%:", len(big), "of", len(rows))
for r in sorted(big, key=lambda r: -r["dropped_share"]):
    print(f"  {r['bin']:32s} dropped share {r['dropped_share']:.4f}  rel {r['rel']:+.4f}")
print("overall dropped share of unfolded weight:", float(drop.sum() / tot.sum()))
outp.write_text(json.dumps({"schema": "proj5d-sentinel/1", "bins": rows}, indent=1))
