"""The second count, chosen after the results were seen (review, 2026-12-24): the error divided by the unfolded value, against the same relative uncertainty.
usage: python3 -I -B cover_second.py <folder in> <cover-1.json> <output.json>"""
import json, sys
from pathlib import Path
B = Path(__file__).resolve().parent; argv = sys.argv; RES = Path(argv[3])
src = (B/"cover_spectra.py").read_text(); part = src.split('ORDER = ("nominal"')[0]; sys.argv = [argv[0], argv[1], argv[2], "/dev/null"]
exec(compile(part, "cover_spectra.py", "exec"))         # pinned files, sums, controls 1 and 2, unc()
new = json.loads((B/"spectra-1.json").read_text())["sets"]; out = {}; SETS = ("EW", "J-Eav-q3", "R16", "P-Eav", "P-q3", "P-W")
KEYS = ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu", "W1", "W2", "W3", "stage0c_gibuu", "q3", "closure_nuwro", "nominal", "A7_mnvtune")
for S in SETS:
    cells, s, _, lab, _ = unc(S); out[S] = {}; first = (old if S in old else new)[S]["truths"]; print(f"\n== {S}, {len(s)} bins: declared count (over 1, 2 sigma; largest) | second count (the same) | share of the true cross section beyond 2 sigma, declared | second")
    for k in KEYS:
        u = np.array([a[S][cells] for a, _ in runs[k]]); t = np.array([b[S][cells] for _, b in runs[k]]); e = (u/t-1).mean(0); g = (1-t/u).mean(0); T = t.mean(0)
        need(np.allclose(e, first[k]["e"], atol=1e-12), "declared errors"); q, p = np.abs(e)/s, np.abs(g)/s; h = lambda m: float(T[m].sum()/T.sum())
        o = out[S][k] = dict(first=(int((q > 1).sum()), int((q > 2).sum()), float(q.max())), second=(int((p > 1).sum()), int((p > 2).sum()), float(p.max())), share1=(h(q > 1), h(p > 1)), share2=(h(q > 2), h(p > 2)),
                             worst=[(lab[i], round(float(g[i]/s[i]), 2), round(float(1/(1-g[i])), 2), round(float(100*T[i]/T.sum()), 2)) for i in np.flatnonzero(p > 2)])
        print(f"{k:14s} {o['first'][0]:2d} {o['first'][1]:2d} {o['first'][2]:.3f} | {o['second'][0]:2d} {o['second'][1]:2d} {o['second'][2]:.3f} | {o['share2'][0]:.4f} | {o['share2'][1]:.4f} | beyond 2 sigma (bin, sigma, unfolded/truth, share %): {o['worst']}")
print("\n== E_avail below 0.4, W above 3 GeV, unfolded / truth: the three bins, their sum, its share of the true cross section, truth / simulation, unfolded / simulation"); reg = {}
for k in KEYS:
    u = np.mean([a["EW"].reshape(7, 6)[:3, 5] for a, _ in runs[k]], 0); t = np.mean([b["EW"].reshape(7, 6)[:3, 5] for _, b in runs[k]], 0); tot = np.mean([b["EW"].sum() for _, b in runs[k]]); n = runs["floor"][0][1]["EW"].reshape(7, 6)[:3, 5]
    reg[k] = dict(bins=(u/t).tolist(), all=float(u.sum()/t.sum()), share=float(t.sum()/tot)); print(f"{k:14s} {np.round(u/t, 2).tolist()} {u.sum()/t.sum():.2f} share {100*t.sum()/tot:.2f}% truth/sim {t.sum()/n.sum():.2f} unf/sim {u.sum()/n.sum():.2f}")
i = [5, 11, 17]; v = views["J-Eav-W"]; print("our uncertainty there:", [round(v["sigma"][j]/v["f_B"][j], 3) for j in i], "| our result / simulation, the sum:", round(sum(v["f_B"][j] for j in i)/sum(v["prior_tune_v1"][j] for j in i), 2), "| its share of our result %.2f%%" % (100*sum(v["f_B"][j] for j in i)/sum(v["f_B"])))
RES.write_text(json.dumps(dict(sets=out, region=reg), indent=1) + "\n")
