"""The share of the cross section below E_avail = 0.8 GeV: shift by the unfolding alone, against the uncertainty of the share in version 2.
Test proposed by review after the results had been seen (2026-12-24). usage: python3 -I -B share_below08.py"""
import csv, json, sys
from pathlib import Path
import numpy as np
M = Path(__file__).resolve().parent; D = M.parent/"spectra-errors-20261224"; sys.path.insert(0, str(D))
from spectra_errors import sums
src = (M/"cover_spectra.py").read_text(); NAME = eval(src[src.index("NAME = ")+7:src.index("\nruns = {}")]); ROOT = Path("/home/agent/ibu-chi-data/copyhome/closure-20261222T054338Z/unpacked"); runs = {}
for w in csv.DictReader(open(M.parent/"v2-projection-20261222/CLOSURE-FILES.tsv"), delimiter="\t"):
    if w["class"].startswith("ll5d"): continue
    m = w["member"]; k = NAME[m if m in NAME else m[:-3]]; d = np.load(ROOT/w["path"].split("/josephrb/")[1], allow_pickle=False); e = [d[f"union_edges_{i}"] for i in range(5)]
    runs.setdefault(k, []).append((sums(d["union_xsec"], e)["E_avail"], sums(d["union_xtrue"], e)["E_avail"]))
V = json.loads((M.parent/"science/t1h/in/projection.json").read_text())["views"]["P-Eav"]; f, s = np.array(V["f_B"]), np.array(V["sigma"]); C = np.array(V["correlation"])*np.outer(s, s)
m = np.arange(7) < 4; g = m/f.sum()-f[m].sum()/f.sum()**2; sg = float(np.sqrt(g@C@g)); h = lambda x: x[m].sum()/x.sum()
print(f"version 2: {100*h(f):.1f} +- {100*sg:.1f} %; simulation {100*h(np.array(V['prior_tune_v1'])):.1f} %")
for k, p in runs.items():
    a, b = h(np.mean([u for u, _ in p], 0)), h(np.mean([t for _, t in p], 0)); print(f"{k:14s} unfolded {100*a:.1f} truth {100*b:.1f} shift {100*(a-b):+.2f} points = {(a-b)/sg:+.2f} of the uncertainty")
