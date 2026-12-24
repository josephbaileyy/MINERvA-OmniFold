"""The bins outlined in the note's two two-dimensional plots, and GiBUU's low-recoil shares without rounding.
Rule (the director's suggestion, 2026-12-24, after the results had been seen; the same for both plots): a bin is outlined if the error is more than twice version 2's
uncertainty with NuWro AND with the GiBUU hybrid as the truth, in the count around the result (mean over the runs of 1 - truth/unfolded, over the relative uncertainty).
usage: python3 -I -B mark_bins.py <marks.json>"""
import csv, json, sys
from pathlib import Path
import numpy as np
M = Path(__file__).resolve().parent; sys.path.insert(0, str(M.parent/"spectra-errors-20261224"))
from spectra_errors import EDGES, sums
src = (M/"cover_spectra.py").read_text(); NAME = eval(src[src.index("NAME = ")+7:src.index("\nruns = {}")]); ROOT = Path("/home/agent/ibu-chi-data/copyhome/closure-20261222T054338Z/unpacked"); runs = {}
for w in csv.DictReader(open(M.parent/"v2-projection-20261222/CLOSURE-FILES.tsv"), delimiter="\t"):
    if w["class"].startswith("ll5d"): continue
    m = w["member"]; k = NAME[m if m in NAME else m[:-3]]
    if k not in ("A7_nuwro", "A7_gibuu"): continue
    d = np.load(ROOT/w["path"].split("/josephrb/")[1], allow_pickle=False); e = [d[f"union_edges_{i}"] for i in range(5)]; runs.setdefault(k, []).append((sums(d["union_xsec"], e), sums(d["union_xtrue"], e)))
if {k: len(v) for k, v in runs.items()} != {"A7_nuwro": 16, "A7_gibuu": 16}: raise SystemExit("STOP: not 16 runs each")
VV = json.loads((M.parent/"science/t1h/in/projection.json").read_text())["views"]; out = {"rule": "error more than twice the reported uncertainty with NuWro and with the GiBUU hybrid as the truth, relative to the unfolded value", "edges": {}}
def name(a, i, u): e = EDGES[a]; return f"{a} {e[i]:g}-{e[i+1]:g} {u}"
for v, s, x, u in (("J-Eav-W", "E_avail,W", "W", "GeV"), ("J-Eav-q3", "E_avail,q3", "q3", "GeV/c")):
    V = VV[v]; c = np.array(V["cells"]); r = np.array(V["sigma"])/np.array(V["f_B"]); n = len(EDGES[x])-1; q = {k: np.mean([1-b[s][c]/a[s][c] for a, b in p], 0)/r for k, p in runs.items()}; f = {k: np.mean([a[s][c] for a, _ in p], 0)/np.mean([b[s][c] for _, b in p], 0) for k, p in runs.items()}
    both = np.min([np.abs(q[k]) for k in q], 0) > 2; one = (np.max([np.abs(q[k]) for k in q], 0) > 2) & ~both; out[v] = [int(i) for i in c[both]]; out["edges"][v] = [[name("E_avail", i//n, "GeV"), name(x, i % n, u)] for i in c[both]]
    for t, m in (("outlined", both), ("only one of the two, not outlined", one)):
        print(f"== {v}: {t}: {int(m.sum())}")
        for i in np.flatnonzero(m): print(f"  bin {c[i]:2d}  {name('E_avail', c[i]//n, 'GeV'):20s} {name(x, c[i] % n, u):18s} error in sigma: NuWro {q['A7_nuwro'][i]:+.2f}, GiBUU {q['A7_gibuu'][i]:+.2f}; unfolded/truth {f['A7_nuwro'][i]:.2f}, {f['A7_gibuu'][i]:.2f}; closest to the limit of 2: {min(abs(abs(q[k][i])-2) for k in q):.2f}")
V = VV["J-Eav-q3"]; c = np.array(V["cells"]); f, s = np.array(V["f_B"]), np.array(V["sigma"]); C = np.array(V["correlation"])*np.outer(s, s); print("== shares at E_avail below 0.4 GeV, shift by the unfolding over the uncertainty of the share")
for t, b in (("q3 0.4-0.6 GeV/c", [2, 9, 16]), ("q3 0.6-1.2 GeV/c", [3, 4, 10, 11, 17, 18])):
    m = np.isin(c, b); g = m/f.sum()-f[m].sum()/f.sum()**2; sg = np.sqrt(g@C@g); h = lambda x: x[b].sum()/x.sum()
    print(" ", t, ", ".join(f"{k}: {(h(np.mean([a['E_avail,q3'] for a, _ in p], 0))-h(np.mean([d['E_avail,q3'] for _, d in p], 0)))/sg:+.4f}" for k, p in runs.items()))
Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n")
