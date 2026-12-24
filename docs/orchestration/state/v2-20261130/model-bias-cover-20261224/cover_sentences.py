"""Rules: RULES-SENTENCES.md. usage: python3 -I -B cover_sentences.py <folder in> <cover-1.json> <bin-counts.json> <output.json>"""
import json, sys
from pathlib import Path
B = Path(__file__).resolve().parent; argv = sys.argv; COUNTS, OUT = Path(argv[3]), Path(argv[4])
part = (B/"cover_spectra.py").read_text().split("views = json.loads(PJ")[0]; sys.argv = [argv[0], argv[1], argv[2], "/dev/null"]
exec(compile(part, "cover_spectra.py", "exec")); OUT = Path(argv[4])         # the pinned files, the 222 sums and controls 1 and 2 of cover_spectra.py
need(sha((B/"RULES-SENTENCES.md").read_bytes()) == "b2f731841cfb697ac8b831676b837ebb5628db6bbf9d8a6fafaaa33e1eb0f861", "sha256 of RULES-SENTENCES.md")
V = json.loads(PJ.read_text())["views"]; EQ, EW = V["J-Eav-q3"], V["J-Eav-W"]; THIN = (14, 22, 31)
def full(v, key, n): x = np.zeros(n); x[v["cells"]] = v[key]; return x
D = {"EW": full(EW, "f_B", 42).reshape(7, 6), "EQ": full(EQ, "f_B", 49).reshape(7, 7)}; P = {"EW": full(EW, "prior_tune_v1", 42).reshape(7, 6), "EQ": full(EQ, "prior_tune_v1", 49).reshape(7, 7)}
def cov(v, n): c = np.zeros((n, n)); i = np.array(v["cells"]); s = np.array(v["sigma"]); c[np.ix_(i, i)] = np.array(v["correlation"])*np.outer(s, s); return c
CQ, CW = cov(EQ, 49), cov(EW, 42)
sim = runs["floor"][0][1]; S0 = {"EW": sim["EW"].reshape(7, 6), "EQ": sim["J-Eav-q3"].reshape(7, 7)}
row = [j for j in range(7) if P["EQ"][3, j] > 0 and 21+j not in THIN]
def trend(q, p, rel=None):
    x = q["EQ"][3, row]/p["EQ"][3, row]; d = np.diff(x); a, b = 21+row[0], 21+row[-1]
    ca = CQ[a, a]/D["EQ"][3, row[0]]**2*x[0]**2; cb = CQ[b, b]/D["EQ"][3, row[-1]]**2*x[-1]**2; cab = CQ[a, b]/(D["EQ"][3, row[0]]*D["EQ"][3, row[-1]])*x[0]*x[-1]
    clear = abs(x[-1]-x[0]) > 2*np.sqrt(max(0., ca+cb-2*cab)); return x, ("rises" if (d > 0).all() and clear else "falls" if (d < 0).all() and clear else "no clear trend")
def quantities(q, p, wbin, high):
    w, w0, e, e0 = q["EW"], p["EW"], q["EQ"], p["EQ"]; x, _ = trend(q, p); sh = lambda a, b, m, n: m.sum()/a.sum() - n.sum()/b.sum()
    return {"A1": x[-1]-x[0], "A2": x[0]-1, "A3": w[:3].sum()/w0[:3].sum()-1, "A4": w[:3, wbin].sum()/w0[:3, wbin].sum()-1, "A5": w[high]/w0[high]-1,
            "A6": sh(w, w0, w[5:, 3:], w0[5:, 3:]), "A7a": sh(e, e0, e[:3, 2:3], e0[:3, 2:3]), "A7b": sh(e, e0, e[:3, 3:5], e0[:3, 3:5])}
def places(q, p):
    r = q["EW"]/p["EW"]; k = int(np.argmax(r[5:])); return int(np.argmax((q["EW"]-p["EW"])[:3].sum(0))), (5+k//6, k % 6)
wb, hi = places(D, P); data = quantities(D, P, wb, hi); xd, td = trend(D, P)
def sharesig(m, c, f):
    g = m.ravel()/f.sum() - (m*f).sum()/f.sum()**2; return float(np.sqrt(g @ c @ g))
mask = lambda n, a, b: (lambda z: (z.__setitem__((a, b), 1.), z)[1])(np.zeros((7, n)))
unc = {"A6": sharesig(mask(6, slice(5, 7), slice(3, 6)), CW, D["EW"]), "A7a": sharesig(mask(7, slice(0, 3), slice(2, 3)), CQ, D["EQ"]), "A7b": sharesig(mask(7, slice(0, 3), slice(3, 5)), CQ, D["EQ"])}
print("data: row q3 bins", row, "ratios", np.round(xd, 3).tolist(), td, "| W bin of the difference", wb, "| largest above 1.5 GeV", hi, "\neffects", {k: round(float(v), 4) for k, v in data.items()}, "\nuncertainty of the shares", {k: round(v, 4) for k, v in unc.items()})
R = {}; mean = lambda k, i: {"EW": np.mean([r[i]["EW"] for r in runs[k]], 0).reshape(7, 6), "EQ": np.mean([r[i]["J-Eav-q3"] for r in runs[k]], 0).reshape(7, 7)}
for k in ("nominal", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu", "W1", "W2", "W3", "stage0c_gibuu", "q3", "closure_nuwro"):
    u, t = mean(k, 0), mean(k, 1); a, b = quantities(u, S0, wb, hi), quantities(t, S0, wb, hi); (xu, tu), (xt, tt) = trend(u, S0), trend(t, S0); pu, pt = places(u, S0), places(t, S0)
    R[k] = dict(error={q: float(a[q]-b[q]) for q in a}, truth={q: float(b[q]) for q in b}, trend=(tu, tt), place_low=(pu[0], pt[0]), place_high=(pu[1], pt[1]), row_unf=xu.tolist(), row_true=xt.tolist())
    print(f"{k:14s} errors", {q: round(v, 3) for q, v in R[k]["error"].items()}, "| trend unf/true:", tu, "/", tt, "| places", pu, pt)
need(all(abs(v) < .01 for v in R["nominal"]["error"].values()), "unchanged simulation")
nine = [k for k in R if k not in ("nominal", "closure_nuwro")]; read = {}
for q in data:
    A = unc[q] if q in unc else abs(data[q]); f = lambda ks: (lambda m: "stands" if m <= A/2 else "weakened" if m < A else "NOT SAFE")(max(abs(R[k]["error"][q]) for k in ks))
    read[q] = dict(size=float(A), all=f(nine), without_gibuu=f([k for k in nine if "gibuu" not in k]), over={k: round(abs(R[k]["error"][q])/A, 2) for k in R if k != "nominal"}); print(q, read[q])
cnt = json.loads(COUNTS.read_text())["views"]["J-Eav-q3"]["events"]
print("\nC. GENIE"); BL = list(EQ["sigma_by_block"]); rel = lambda v, b: np.array(v["sigma_by_block"][b])/np.array(v["f_B"]); sq, sw = np.array(EQ["sigma"])/np.array(EQ["f_B"]), np.array(EW["sigma"])/np.array(EW["f_B"]); C = {}
for k in ("A7_genie_cv", "A7_genie_mec"):
    i = np.array(EQ["cells"]); e = np.mean([(u["J-Eav-q3"][i]/t["J-Eav-q3"][i]-1) for u, t in runs[k]], 0); w = np.mean([(u["EW"]/t["EW"]-1) for u, t in runs[k]], 0); m = np.abs(e) > sq
    C[k] = dict(err=(float(np.median(np.abs(e[m]))), float(np.median(np.abs(w)))), sig=(float(np.median(sq[m])), float(np.median(sw))), blocks={b: (float(np.median(rel(EQ, b)[m])), float(np.median(rel(EW, b)))) for b in BL}); c = C[k]
    print(k, "median error, missed bins / E_avail x W: %.3f %.3f" % c["err"], "-> large" if c["err"][0] > 1.5*c["err"][1] else "-> not large", "| median sigma %.3f %.3f" % c["sig"], "-> small" if c["sig"][0] < c["sig"][1]/1.5 else "-> not small", "\n   parts", {b: (round(x, 3), round(y, 3)) for b, (x, y) in c["blocks"].items()})
print("\nD. missed bins of (E_avail, q3)"); ev = {int(a): int(b) for a, b in cnt.items()}; i = np.array(EQ["cells"]); DD = {}
for k in ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu"):
    e = np.mean([(u["J-Eav-q3"][i]/t["J-Eav-q3"][i]-1) for u, t in runs[k]], 0); t = np.mean([t["J-Eav-q3"][i] for _, t in runs[k]], 0); m = np.flatnonzero(np.abs(e) > sq); o = [x for x in m if i[x] not in THIN]
    DD[k] = [(int(i[x]), float(e[x]), float(sq[x]), float(t[x]/t.sum()), ev[int(i[x])]) for x in m]; print(f"{k}: {len(m)} bins with {t[m].sum()/t.sum():.3f} of the cross section; not hatched {len(o)} with {t[o].sum()/t.sum():.3f}")
    for c, a, s, h, n in DD[k]: print(f"   E_avail {E_E[c//7]}-{E_E[c//7+1]}, q3 {E_Q[c%7]}-{E_Q[c%7+1]}: error {100*a:+.1f}%, sigma {100*s:.1f}%, {a/s:+.2f}, share {100*h:.2f}%, events {n}{' HATCHED' if c in THIN else ''}")
rs = lambda v, c: float(v["sigma"][v["cells"].index(c)]/v["prior_tune_v1"][v["cells"].index(c)])
print("\nbeside: our uncertainty of the ratio in A2 %.3f, in A5 %.3f; ratios to the uncertainty of the effect: A2 %.2f, A5 %.2f" % (rs(EQ, 21+row[0]), rs(EW, 6*hi[0]+hi[1]), abs(data["A2"])/rs(EQ, 21+row[0]), abs(data["A5"])/rs(EW, 6*hi[0]+hi[1])))
print("shares, ours and the simulation's: A6 %.3f %.3f" % (D["EW"][5:, 3:].sum()/D["EW"].sum(), P["EW"][5:, 3:].sum()/P["EW"].sum()))
print("E_avail 0.8-1.5, q3 0.8-1.2, truth / simulation and unfolded / simulation:", {k: (round(float(mean(k, 1)["EQ"][4, 4]/S0["EQ"][4, 4]), 2), round(float(mean(k, 0)["EQ"][4, 4]/S0["EQ"][4, 4]), 2)) for k in nine}, "| our data", round(float(D["EQ"][4, 4]/P["EQ"][4, 4]), 2))
print("another place than the truth's: low", sum(R[k]["place_low"][0] != R[k]["place_low"][1] for k in nine), "high", sum(R[k]["place_high"][0] != R[k]["place_high"][1] for k in nine), "of", len(nine))
OUT.write_text(json.dumps(dict(data={k: float(v) for k, v in data.items()}, trend=td, row=xd.tolist(), read=read, truths=R, genie=C, missed=DD), indent=1, default=int) + "\n")
