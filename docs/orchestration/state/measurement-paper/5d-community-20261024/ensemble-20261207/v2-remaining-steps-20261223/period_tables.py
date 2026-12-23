"""The tables of V2-RUN-PERIOD-BLOCK-REPORT.md, from the block's readout.     period_tables.py NEW.json V1.json

NEW: version 2's run-periods readout (fd_ct_5b_periods.json in version 2's folder). V1: version 1's, for the columns that say so. It prints Markdown."""
import json
import sys
from statistics import median

new, v1 = (json.load(open(f)) for f in sys.argv[1:3])
assert (new["definition"], new["schema"], v1["schema"], new["cells"]) == ("139", "fd-ct-5b-periods/1", "fd-ct-5b-periods/1", v1["cells"])
p = lambda x, d=2: f"{100 * x:+.{d}f} %"
q = lambda x, d=2: f"{100 * x:.{d}f} %"

print("| Comparison | total | χ²_M | noise, mean of χ²_M | noise, range | version 1: total | version 1: χ²_M |\n|---|---:|---:|---:|---|---:|---:|")
for k, c in new["comparisons"].items():
    n, o = c.get("noise"), v1["comparisons"][k]
    a, r = ("–", "–") if n is None else (f"{n['expected_chi2_M']:.2f}", f"{min(n['draw_chi2_M']):.2f} to {max(n['draw_chi2_M']):.2f}")
    print(f"| `{k}` | {p(c['integral_shift'])} | {c['chi2_M']:.1f} | {a} | {r} | {p(o['integral_shift'])} | {o['chi2_M']:.1f} |")
print("\n| Cell | PB over PA | PC over PA | PC over PB | σ of the block | σ of the noise | σ of M | version 1: σ of the block |\n|---|---:|---:|---:|---:|---:|---:|---:|")
b, o = new["C_PL5D"], v1["C_PL5D"]
for i, cell in enumerate(new["cells"]):
    s = [p(new["comparisons"][f"dr_{k}"]["shift"][i]) for k in ("PB/PA", "PC/PA", "PC/PB")]
    print(f"| {cell} | " + " | ".join(s) + f" | {q(b['sigma_rel'][i])} | {q(b['noise_floor_sigma_rel'][i])} | {q(new['sigma_rel_M'][i])} | {q(o['sigma_rel'][i])} |")
r = [x / y - 1 for x, y in zip(b["sigma_rel"], o["sigma_rel"])]
print(f"\nBlock: rank {b['rank']}; σ median {q(median(b['sigma_rel']))}, range {q(min(b['sigma_rel']))} to {q(max(b['sigma_rel']))}; σ over M's: median {median(b['sigma_ratio_to_M']):.2f}, "
      f"at most {max(b['sigma_ratio_to_M']):.2f}; share of the trace of M plus the block {q(b['trace_share'], 1)}.")
print(f"Version 1: median {q(median(o['sigma_rel']))}, range {q(min(o['sigma_rel']))} to {q(max(o['sigma_rel']))}; at most {max(o['sigma_ratio_to_M']):.2f} of M's; {q(o['trace_share'], 1)} of the trace. "
      f"Version 2's σ over version 1's: {1 + min(r):.2f} to {1 + max(r):.2f}, median {1 + median(r):.2f}.")
below = [c for c, x in zip(new["cells"], b["sigma_ratio_to_noise_floor"]) if x < 1]
print(f"Cells where the block is smaller than the bootstrap noise: {', '.join(below) or 'none'}.")
e = new["constants"]["exposure_share"]
print("Exposure shares: " + ", ".join(f"{k} ({new['constants']['periods'][k]}) {v:.4f}" for k, v in e.items()) + f"; k = {new['constants']['k']:.4f}.")
