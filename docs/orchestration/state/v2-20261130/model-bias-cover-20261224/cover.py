"""Remaining error at known truths against version 2's reported uncertainty. Rules: RULES.md (sha below)."""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np
H = Path.home() / "director-tools/hub"; M = Path(sys.argv[1]); BP = Path(sys.argv[2]); OUT = Path(sys.argv[3])
PIN = {H/"model-bias-cover-20261224/RULES.md": "ef49e940910df7194428eea1bc008aec240fa234b27d2de47796b4ad0c8ed00e", M/"vf139.csv": sys.argv[4], M/"vf135.csv": sys.argv[5],
       H/"science/t1h/in/projection.json": "e673fd94", H/"science/it/operands.npz": "61c32477", BP/"prr.json": "9238f22b", BP/"f0b.json": "5f542830"}
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def need(ok, what):
    if not ok: raise SystemExit("STOP: " + what)
for p, s in PIN.items(): need(sha(p).startswith(s), f"sha256 of {p}")
ROOT = Path("/home/agent/ibu-chi-data/copyhome/closure-20261222T054338Z/unpacked")
FINE_E = [0,.1,.2,.4,.8,1.5,3,100]; FINE_W = [0,1.1,1.4,1.8,2.2,3,100]
h2 = json.loads((BP/"h2.json").read_text())
# --- cell maps on the union grid (axes pT, p_par, E_avail, q3, W)
def maps(edges):
    c = [0.5*(e[1:]+e[:-1]) for e in edges]; g = np.meshgrid(*c, indexing="ij")
    vol = np.ones([len(x) for x in c])
    for k, e in enumerate(edges): vol = vol*np.diff(e).reshape([-1 if i == k else 1 for i in range(5)])
    for k, x in ((0,.7),(1,4.5),(2,.8),(3,2.),(4,1.8)): need(np.isclose(edges[k], x).any(), "H2 edge")
    need(np.allclose(edges[2], FINE_E) and np.allclose(edges[4], FINE_W), "E_avail, W edges")
    box = np.zeros(vol.shape, int)
    for k, x in ((0,.7),(1,4.5),(2,.8),(3,2.),(4,1.8)): box = 2*box + (g[k] > x)
    r = np.asarray(h2["h2_to_reporting_cell"])[box]
    ew = 6*np.digitize(g[2], FINE_E[1:-1]) + np.digitize(g[4], FINE_W[1:-1])
    return vol, r.ravel(), ew.ravel()
def project(x, m):
    vol, r, ew = m; y = (np.nan_to_num(x)*vol).ravel()
    return np.concatenate([np.bincount(ew, y, 42), np.bincount(r[r >= 0], y[r >= 0], 16)])
NAMES = {("nominal_a0","800"):"nominal", ("eavail_shape_a1","801"):"stage0c_gibuu", ("eavail_shape_a1","803"):"W1", ("ratio_nd_a1","804"):"W2",
         ("ratio_nd_a1","805"):"W3", ("q3_given_eavail_w_a0.3","802"):"q3", ("f4_genie_cv_half","970"):"A7_genie_cv", ("f4_genie_mec_half","970"):"A7_genie_mec",
         ("f4_nuwro_cv_half","970"):"A7_nuwro", ("f4_gibuu_cv_half","970"):"A7_gibuu", ("f4_mnvtune_half","970"):"A7_mnvtune"}
rows = list(csv.DictReader(open(H/"v2-projection-20261222/CLOSURE-FILES.tsv"), delimiter="\t")); runs = {}; cache = {}
for w in rows:
    if w["class"].startswith("ll5d"): continue            # G18, AR23: closed
    mem = w["member"]
    name = {"L-5D-PV_e_closure_nuwro":"closure_nuwro", "L-5D-PV_e_closure_tune_v1":"floor"}.get(mem)
    if name is None:
        a, s = mem.rsplit("_s", 1); name = NAMES.get((a, s[:3])); need(name, "unknown member " + mem)
    p = ROOT/w["path"].split("/josephrb/")[1]; b = p.read_bytes()
    need(hashlib.sha256(b).hexdigest() == w["sha256"], "sha256 of " + mem)
    d = np.load(p, allow_pickle=False); meta = json.loads(str(d["meta"]))
    need(meta["definition"] == "135" and meta["input_npz_sha256"].startswith("07fccc1a"), "version of " + mem)
    e = [d[f"union_edges_{k}"] for k in range(5)]; key = b"".join(x.tobytes() for x in e)
    m = cache.setdefault(key, None) or cache.__setitem__(key, maps(e)) or cache[key]
    runs.setdefault(name, []).append((project(d["union_xsec"], m), project(d["union_xtrue"], m)))
n = {k: len(v) for k, v in runs.items()}
need(sum(n.values()) == 222 and n["nominal"] == 40 and all(n[k] == 20 for k in ("W1","W2","W3","q3","stage0c_gibuu")) and all(n[k] == 16 for k in n if k.startswith("A7")), f"counts {n}")
op = np.load(H/"science/it/operands.npz", allow_pickle=False); rep = op["reported"][:42].astype(bool); need(list(np.flatnonzero(~rep)) == [11, 36, 37], "three bins below the old limit"); few = np.flatnonzero(~rep); rep = np.ones(42, bool)
E, SE, T = {}, {}, {}
for k, v in runs.items():
    with np.errstate(divide="ignore", invalid="ignore"): r = np.array([u/t - 1 for u, t in v])
    E[k] = r.mean(0); SE[k] = r.std(0, ddof=1)/np.sqrt(len(r)) if len(r) > 1 else 0*r[0]; T[k] = np.mean([t for _, t in v], 0)
f0b = {t["name"]: t for t in json.loads((BP/"f0b.json").read_text())["truths"]}
c2 = {k: float(np.abs(E[k][42:] - np.asarray(f0b[k]["bias"])).max()) for k in E if k in f0b}
print("control 2: largest difference to F0b", max(c2.values()), "over", len(c2), "truths"); need(len(c2) == 12 and max(c2.values()) < 1e-9, f"F0b not reproduced {c2}")
# --- uncertainties, relative
def cellsig(p):
    c = list(csv.DictReader(open(p))); need([x["cell"] for x in c] == [f"R{i:02d}" for i in range(16)], "cell order")
    return tuple(np.array([float(x[k]) for x in c]) for k in ("rel_sigma_C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "rel_sigma_C_model_abs"))
s16, m16 = cellsig(M/"vf139.csv"); s135, m135 = cellsig(M/"vf135.csv")
v = json.loads((H/"science/t1h/in/projection.json").read_text())["views"]["J-Eav-W"]; need(v["cells"] == list(range(42)), "J-Eav-W cells")
f = np.array(v["f_B"]); sEW = np.array(v["sigma"])/f; mEW = np.array(v["sigma_by_block"]["C_model"])/f
need(np.allclose(sum(np.square(x) for x in v["sigma_by_block"].values()), np.square(v["sigma"]), rtol=1e-9), "blocks add up")
labels = v["labels"]
def reading(a, b, n):
    if a == 0: return "covered"
    return "normal" if a <= (13 if n == 42 else 5) and b <= (2 if n == 42 else 0) else "NOT"
def count(e, s): r = np.abs(e)/s; return int((r > 1).sum()), int((r > 2).sum())
SETS = {"EW": (np.r_[rep, np.zeros(16, bool)], sEW[rep], mEW[rep]), "R16": (np.r_[np.zeros(42, bool), np.ones(16, bool)], s16, m16)}
# control 4
for S, (_, s, _) in SETS.items():
    e = 0*s; e[1] = -1.5*s[1]; e[2] = 2.5*s[2]; need(count(e, s) == (2, 1), "planted errors")
for S, (sel, s, _) in SETS.items(): need(count(E["nominal"][sel], s) == (0, 0), "control 3: unchanged simulation, " + S)
print("controls 1, 3, 4 pass")
sim = T["floor"]; cv = {"R16": None}
CV, N0 = op["CV"], op["trace_nominal_truth"]
names = list(map(str, op["names"])); H2C = np.asarray(h2["h2_to_reporting_cell"])
r16 = lambda x: np.bincount(H2C[H2C >= 0], x[151:183][H2C >= 0], 16)
print("cross-check of the simulation, largest |file/B1 - 1|: EW", np.abs(sim[:42][rep]/N0[:42][rep]-1).max(), " R16", np.abs(sim[42:]/r16(N0)-1).max())
DATA = {"EW": (CV[:42][rep], N0[:42][rep]), "R16": (r16(CV), r16(N0))}
def dist(t, s): return float(np.median(np.abs(t/s-1))), float(.5*np.abs(t/t.sum()-s/s.sum()).sum())
out = {"rules": sha(H/"model-bias-cover-20261224/RULES.md"), "n": n, "sets": {}}
for S, (sel, s, m) in SETS.items():
    nc = len(s); nomod = np.sqrt(s*s - m*m); Dd, Sd = dist(*DATA[S])
    print(f"\n== {S}: {nc} cells. sigma median {np.median(s):.3f} ({s.min():.3f}-{s.max():.3f}); model term median {np.median(m):.3f} ({m.min():.3f}-{m.max():.3f}); model/sigma median {np.median(m/s):.2f}; model is over half of sigma^2 in {int((m*m > .5*s*s).sum())}")
    print(f"   data: D {Dd:.3f} S {Sd:.4f}")
    print("truth           med|e|  max|e|  med|e|/s  max|e|/s | >1s >2s reading | -1se | no model | model only >1 >2, med | D     S     dist    | scaled")
    R = {}
    for k in ("nominal","W1","W2","W3","q3","stage0c_gibuu","A7_genie_cv","A7_genie_mec","A7_nuwro","A7_gibuu","A7_mnvtune","closure_nuwro"):
        e, se = E[k][sel], SE[k][sel]; a, b = count(e, s); lo = np.maximum(np.abs(e)-se, 0)
        D, Sh = dist(T[k][sel], sim[sel]); far = "farther" if D > Dd and Sh > Sd else "nearer" if D < Dd and Sh < Sd else "similar"
        sc = min(1., Dd/D) if D > 0 else 1.; q = np.abs(e)/s; mo = count(e, m)
        R[k] = dict(e=e.tolist(), se=se.tolist(), e_over_sigma=(e/s).tolist(), n1=a, n2=b, reading=reading(a, b, nc), low=count(lo, s), nomodel=count(e, nomod), model_only=mo, e_over_model=(e/m).tolist(),
                    D=D, S=Sh, dist=far, scale=sc, scaled=count(sc*e, s), lean_same_side=int((np.sign(e) == np.sign(sim[sel]/T[k][sel]-1)).sum()), beyond=[int(i) for i in np.flatnonzero(q > 1)])
        z = R[k]
        if S == 'EW': z['n_without_few'] = [int((np.delete(q, few) > x).sum()) for x in (1, 2)]
        print(f"{k:14s} {np.median(np.abs(e)):7.4f} {np.abs(e).max():7.4f} {np.median(q):8.2f} {q.max():8.2f}  | {a:2d} {b:2d} {z['reading']:8s}| {z['low'][0]:2d} {z['low'][1]:2d} | {z['nomodel'][0]:2d} {z['nomodel'][1]:2d} | {mo[0]:2d} {mo[1]:2d} {reading(*mo,nc):8s} {np.median(np.abs(e)/m):6.2f} | {D:.3f} {Sh:.4f} {far:8s}| x{sc:.2f} {z['scaled'][0]:2d} {z['scaled'][1]:2d} {reading(*z['scaled'],nc)}" + (f" | without 3: {z['n_without_few']}" if S == 'EW' else ''))
    lab = [labels[i] for i in np.flatnonzero(rep)] if S == "EW" else [f"R{i:02d}" for i in range(16)]
    out["sets"][S] = dict(labels=lab, sigma=s.tolist(), model=m.tolist(), data_D=Dd, data_S=Sd, truths=R)
    for k in R:
        if R[k]["beyond"]: print("  beyond", k, [(lab[i], round(R[k]["e_over_sigma"][i], 2)) for i in R[k]["beyond"]])
print("\n== sixteen cells with the 135 MeV version's own uncertainties"); q = s16/s135
print(f"   sigma(139)/sigma(135): median {np.median(q):.3f}, {q.min():.3f}-{q.max():.3f}; model term ratio median {np.median(m16/m135):.3f}, {(m16/m135).min():.3f}-{(m16/m135).max():.3f}")
o135 = {k: (count(E[k][42:], s135), count(E[k][42:], m135)) for k in E if k != "floor"}; print("  ", o135)
out["own135"] = o135; out["sigma_ratio"] = q.tolist()
print("\n== IBU, sixteen cells, noise-free, five iterations: rms of the error (OmniFold, IBU, ratio)"); prr = json.loads((BP/"prr.json").read_text()); I = {}
for k in E:
    a, b = prr["table"].get(f"B0/{k}/s991000"), prr["ibu"].get(f"K5/{k}/s991000")
    if a and b: x, y = a["rms_b"], b["rms_b"]; I[k] = (x, y); print(f"   {k:14s} {x:.4f} {y:.4f} {y/x:5.2f} ", "IBU better" if y < .9*x else "IBU worse" if y > 1.1*x else "alike")
out["ibu"] = I
print("\n== control 5: EW, F0 against B1's file after five iterations: median |e| (F0, B1), correlation")
for k, t in (("W3","w3"),("stage0c_gibuu","gibuu"),("W1","w1"),("q3","q3")):
    a = E[k][:42][rep]; b = (op[f"trace_b0_{t}"][4]/op[f"trace_b0_{t}_truth"]-1)[:42][rep]
    print(f"   {k:14s} {np.median(np.abs(a)):.4f} {np.median(np.abs(b)):.4f} {np.corrcoef(a,b)[0,1]:.3f}  beyond sigma with B1's: {count(b, sEW[rep])}")
OUT.write_text(json.dumps(out, indent=1) + "\n")
