"""The count of cover.py for the hadronic spectra. Rules: RULES.md and RULES-SPECTRA.md.
usage: python3 -I -B cover_spectra.py <folder in> <cover-1.json> <output.json>"""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; H = Path.home()/"director-tools/hub"; IN, OLD, OUT = map(Path, sys.argv[1:4])
def need(ok, what):
    if not ok: raise SystemExit("STOP: " + what)
sha = lambda b: hashlib.sha256(b).hexdigest()
PJ, OP = H/"science/t1h/in/projection.json", H/"science/it/operands.npz"
PIN = {HERE/"RULES.md": "ef49e940910df7194428eea1bc008aec240fa234b27d2de47796b4ad0c8ed00e", HERE/"RULES-SPECTRA.md": "27bcd4ebbc8e89b24688115f7c48bc35359107c129c160658778aca1e66d40e7",
       PJ: "e673fd94", OP: "61c32477", IN/"vf139.csv": "e92a6c23cb3ce1b860c0d5e9fc9f383cd5de60093ff8388b4d57e5e182e6fc24", IN/"h2.json": "b6790761", OLD: "257031ddb4626b471b2c0a270f79b9b98b4d68dbdb046d98d69cb1eb73b95d5e"}
for p, s in PIN.items(): need(sha(p.read_bytes()).startswith(s), f"sha256 of {p}")
ROOT = Path("/home/agent/ibu-chi-data/copyhome/closure-20261222T054338Z/unpacked"); LIST = H/"v2-projection-20261222/CLOSURE-FILES.tsv"
E_E, E_Q, E_W = [0,.1,.2,.4,.8,1.5,3,100], [0,.2,.4,.6,.8,1.2,2,100], [0,1.1,1.4,1.8,2.2,3,100]
h2 = np.asarray(json.loads((IN/"h2.json").read_text())["h2_to_reporting_cell"]); store = {}
def grid(e):
    key = b"".join(x.tobytes() for x in e)
    if key not in store:
        need(np.allclose(e[2], E_E) and np.allclose(e[3], E_Q) and np.allclose(e[4], E_W), "edges")
        vol = np.ones(1)
        for x in e: vol = np.multiply.outer(vol, np.diff(x))
        mid = np.meshgrid(*[(x[1:]+x[:-1])/2 for x in e], indexing="ij"); box = 0
        for m, cut in zip(mid, (.7, 4.5, .8, 2., 1.8)): box = 2*box + (m > cut)
        store[key] = vol[0], h2[box].ravel()
    return store[key]
def sums(x, e):
    vol, r = grid(e); y = np.nan_to_num(x)*vol; h = y.sum((0, 1))
    return {"P-Eav": h.sum((1, 2)), "P-q3": h.sum((0, 2)), "P-W": h.sum((0, 1)), "J-Eav-q3": h.sum(2).ravel(), "EW": h.sum(1).ravel(), "R16": np.bincount(r[r >= 0], y.ravel()[r >= 0], 16)}
NAME = {"nominal_a0_s800":"nominal", "eavail_shape_a1_s801":"stage0c_gibuu", "eavail_shape_a1_s803":"W1", "ratio_nd_a1_s804":"W2", "ratio_nd_a1_s805":"W3", "q3_given_eavail_w_a0.3_s802":"q3",
        "f4_genie_cv_half_s970":"A7_genie_cv", "f4_genie_mec_half_s970":"A7_genie_mec", "f4_nuwro_cv_half_s970":"A7_nuwro", "f4_gibuu_cv_half_s970":"A7_gibuu", "f4_mnvtune_half_s970":"A7_mnvtune",
        "L-5D-PV_e_closure_nuwro":"closure_nuwro", "L-5D-PV_e_closure_tune_v1":"floor"}
runs = {}
for w in csv.DictReader(open(LIST), delimiter="\t"):
    if w["class"].startswith("ll5d"): continue      # G18, AR23 stay closed
    m = w["member"]; k = NAME[m if m in NAME else m[:-3]]; p = ROOT/w["path"].split("/josephrb/")[1]; need(sha(p.read_bytes()) == w["sha256"], "sha256 of " + m)
    d = np.load(p, allow_pickle=False); meta = json.loads(str(d["meta"])); need(meta["definition"] == "135" and meta["input_npz_sha256"].startswith("07fccc1a"), "version of " + m)
    e = [d[f"union_edges_{i}"] for i in range(5)]; runs.setdefault(k, []).append((sums(d["union_xsec"], e), sums(d["union_xtrue"], e)))
need(sum(map(len, runs.values())) == 222 and len(runs) == 13, "222 files, 13 groups")
c1 = 0.
for u in (x for v in runs.values() for pair in v for x in pair):
    ew, eq = u["EW"].reshape(7, 6), u["J-Eav-q3"].reshape(7, 7)
    for a, b in ((ew.sum(1), u["P-Eav"]), (ew.sum(0), u["P-W"]), (eq.sum(1), u["P-Eav"]), (eq.sum(0), u["P-q3"])): c1 = max(c1, float(np.abs(a/b-1).max()))
need(c1 < 1e-12, f"controls 1 and 2: {c1}")
views = json.loads(PJ.read_text())["views"]; op = np.load(OP, allow_pickle=False); old = json.loads(OLD.read_text())["sets"]
def unc(name):
    if name == "R16":
        c = list(csv.DictReader(open(IN/"vf139.csv"))); g = lambda k: np.array([float(x[k]) for x in c])
        return np.arange(16), g("rel_sigma_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"), g("rel_sigma_C_model_abs"), [x["cell"] for x in c], None
    v = views["J-Eav-W" if name == "EW" else name]; f = np.array(v["f_B"]); return np.array(v["cells"]), np.array(v["sigma"])/f, np.array(v["sigma_by_block"]["C_model"])/f, v["labels"], (f, np.array(v["prior_tune_v1"]))
def lim(n): return int(.32*n), int(.05*n)
def reading(a, b, n): return "covered" if a == 0 else "normal" if a <= lim(n)[0] and b <= lim(n)[1] else "NOT"
def dist(t, s): return float(np.median(np.abs(t/s-1))), float(.5*np.abs(t/t.sum()-s/s.sum()).sum())
ORDER = ("nominal","W1","W2","W3","q3","stage0c_gibuu","A7_genie_cv","A7_genie_mec","A7_nuwro","A7_gibuu","A7_mnvtune","closure_nuwro"); out = {"rules": {p.name: s for p, s in PIN.items() if p.suffix == ".md"}, "sets": {}}
for S in ("EW", "R16", "P-Eav", "P-q3", "P-W", "J-Eav-q3"):
    cells, s, mo, lab, data = unc(S); n = len(s); R = {}
    for k in ORDER:
        r = np.array([u[S][cells]/t[S][cells]-1 for u, t in runs[k]]); e = r.mean(0); se = r.std(0, ddof=1)/np.sqrt(len(r)) if len(r) > 1 else 0*e; q = np.abs(e)/s; c = lambda x, y: (int((x > y).sum()), int((x > 2*y).sum()))
        T = np.mean([t[S][cells] for _, t in runs[k]], 0); a, b = c(np.abs(e), s)
        R[k] = dict(e=e.tolist(), n1=a, n2=b, reading=reading(a, b, n), worst=float(q.max()), med=float(np.median(np.abs(e))), low=c(np.maximum(np.abs(e)-se, 0), s), nomodel=c(np.abs(e), np.sqrt(s*s-mo*mo)), model=c(np.abs(e), mo), dist=dist(T, runs["floor"][0][1][S][cells]), beyond=[(lab[i], round(float(e[i]/s[i]), 2)) for i in np.flatnonzero(q > 1)])
    if S in old:
        need(all((R[k]["n1"], R[k]["n2"]) == (old[S]["truths"][k]["n1"], old[S]["truths"][k]["n2"]) and np.allclose(R[k]["e"], old[S]["truths"][k]["e"], atol=1e-12) for k in ORDER), "control 3 in " + S); continue
    need(R["nominal"]["n1"] == 0, "control 4 in " + S); D = {"139": dist(*data)}
    if S in ("P-Eav", "P-W"): ax = 1 if S == "P-Eav" else 0; D["135"] = dist(op["CV"][:42].reshape(7, 6).sum(ax), op["trace_nominal_truth"][:42].reshape(7, 6).sum(ax))
    out["sets"][S] = dict(n=n, limits=lim(n), labels=lab, sigma=s.tolist(), model=mo.tolist(), data=D, truths=R)
    print(f"\n== {S}: {n} bins, limits {lim(n)}. sigma median {np.median(s):.3f} ({s.min():.3f}-{s.max():.3f}); model term median {np.median(mo):.3f}, share of sigma {np.median(mo/s):.2f}\n   data D, S: { {k: [round(x, 4) for x in v] for k, v in D.items()} }")
    for k in ORDER: z = R[k]; print(f"{k:14s} {z['n1']:2d} {z['n2']:2d} {z['reading']:8s} med|e| {z['med']:.4f} worst {z['worst']:.2f} | -1se {z['low']} | no model {z['nomodel']} | model only {z['model']} | D {z['dist'][0]:.3f} S {z['dist'][1]:.4f} | {z['beyond']}")
print("\ncontrols pass; largest difference in controls 1 and 2:", c1); OUT.write_text(json.dumps(out, indent=1) + "\n")
