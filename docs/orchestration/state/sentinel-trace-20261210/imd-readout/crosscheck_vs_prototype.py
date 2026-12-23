"""Cross-check of the EVW5D-central IMD term against the 12-10 prototype (proj5d-published-r2-20261210).

For each of Ref. [7]'s 205 reported bins: rel_imd = (ours + IMD) / pub - 1, where ours and pub come from
proj5d-out.json and IMD from run-evw5d-central/imd-term.json. The prototype's rel_if_restored_estimate
(sentinel-out.json) restored ALL 2,801 sentinel rows at the bin's per-weight factor; this restores the 1,327 IMD rows
with the cross-section formula. The two should agree where the W rows are negligible.
Usage: python3 -I -B crosscheck_vs_prototype.py   (reads committed files only)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE.parents[1] / "proj5d-published-r2-20261210"
proj = json.loads((P / "proj5d-out.json").read_text())["bins"]
proto = {b["bin"]: b for b in json.loads((P / "sentinel-out.json").read_text())["bins"]}
imd = json.loads((HERE / "run-evw5d-central" / "imd-term.json").read_text())["terms"][0]
dens = imd["density_cm2_per_GeV2_per_nucleon"]
rows = []
for b in proj:
    t = dens[b["ip"] - 1][b["iz"] - 1]
    rows.append((b["bin"], b["rel"], (b["ours"] + t) / b["pub"] - 1, proto[b["bin"]]["rel_if_restored_estimate"],
                 t / (b["ours"] + t) if b["ours"] + t else 0.0, b["pub_total_unc"] / b["pub"]))
print(f"IMD integral {imd['integral_cm2_per_nucleon']:.6e} cm^2/nucleon over {imd['n_rows']} rows")
print("bins where IMD carries > 0.1% of (ours + IMD):")
print(f"  {'bin':32s} {'rel now':>9s} {'rel +IMD':>9s} {'prototype':>9s} {'IMD share':>9s} {'pub unc':>8s}")
for r in sorted(rows, key=lambda r: -r[4]):
    if r[4] > 1e-3:
        print(f"  {r[0]:32s} {r[1]:+9.4f} {r[2]:+9.4f} {r[3]:+9.4f} {r[4]:9.4f} {r[5]:8.3f}")
d = max(abs(r[2] - r[3]) for r in rows if r[4] > 1e-3)
print(f"max |rel+IMD - prototype| over those bins: {d:.4g}")
n_reported_imd = sum(1 for b in proj for _ in [0] if dens[b['ip'] - 1][b['iz'] - 1] > 0)
total_imd_bins = sum(1 for row in dens for x in row if x > 0)
print(f"published grid bins with IMD > 0: {total_imd_bins}; of them reported (in the 205): {n_reported_imd}")
