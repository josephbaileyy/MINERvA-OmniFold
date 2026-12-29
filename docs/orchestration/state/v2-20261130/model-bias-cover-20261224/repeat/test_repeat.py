"""usage: python3 -I -B test_repeat.py EMPTY_FOLDER.  Today's files give today's bytes; twice the uncertainty gives half of every error in units of it; fifteen faults are refused."""
import copy, csv, hashlib, io, json, re, subprocess, sys
from pathlib import Path
import numpy as np
B = Path(__file__).resolve().parent; T = Path(sys.argv[1]); H = Path("/home/agent/director-tools/hub"); O = H/"model-bias-cover-20261224"; P, C = H/"science/t1h/in/projection.json", O/"in/vf139.csv"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(); n = 0
def run(p, c, name, ps=None, cs=None):
    r = subprocess.run([sys.executable, "-I", "-B", str(B/"repeat.py"), "--projection", str(p), "--projection-sha256", ps or sha(p), "--cells", str(c), "--cells-sha256", cs or sha(c), "--out", str(T/name)], capture_output=True, text=True); return r.returncode, r.stderr
def ok(x, what):
    global n
    if not x: raise SystemExit("FAILED: " + what)
    n += 1; print("ok:", what)
V, R = json.loads(P.read_text()), list(csv.DictReader(open(C)))
def files(name, fp=lambda v: None, fc=lambda r: None):
    v, r = copy.deepcopy(V), copy.deepcopy(R); fp(v["views"]); fc(r); p, c = T/(name+".json"), T/(name+".csv"); p.write_text(json.dumps(v)); s = io.StringIO(); w = csv.DictWriter(s, list(R[0]), lineterminator="\n"); w.writeheader(); w.writerows(r); c.write_text(s.getvalue()); return p, c
ok(run(P, C, "today")[0] == 0, "today's files run"); j = json.loads((T/"today/RUN.json").read_text()); ok(len(j["outputs"]) == 14 and sorted(j["same bytes as on 24 December"]) == sorted(j["outputs"]) and j["cell columns that differ from today's"] == [], "all 14 outputs have the bytes of 24 December")
def twice(v):
    for x in v.values():
        if "sigma" in x and isinstance(x["sigma"], list): x["sigma"] = [2*s for s in x["sigma"]]; x["sigma_by_block"] = {k: [2*s for s in y] for k, y in x["sigma_by_block"].items()}
def twice_c(r):
    for x in r:
        for k in x:
            if k.startswith("rel_sigma"): x[k] = repr(2*float(x[k]))
ok(run(*files("twice", twice, twice_c), "double")[0] == 0, "twice the uncertainty runs")
a, b = (json.loads((T/f/"cover-1.json").read_text())["sets"] for f in ("today", "double"))
ok(all(np.allclose(np.array(a[S]["truths"][k]["e_over_sigma"]), 2*np.array(b[S]["truths"][k]["e_over_sigma"]), rtol=1e-12) and a[S]["truths"][k]["e"] == b[S]["truths"][k]["e"] for S in a for k in a[S]["truths"]), "cover: half of each error, the errors themselves unchanged")
ok(all(b[S]["truths"][k]["n1"] == a[S]["truths"][k]["n2"] for S in a for k in a[S]["truths"]), "cover: bins beyond 1 sigma are those that were beyond 2")
a, b = (json.loads((T/f/"spectra-1.json").read_text())["sets"] for f in ("today", "double")); ok(all(abs(a[S]["truths"][k]["worst"]-2*b[S]["truths"][k]["worst"]) < 1e-9 for S in a for k in a[S]["truths"]), "spectra: half")
a, b = (json.loads((T/f/"second-1.json").read_text())["sets"] for f in ("today", "double")); ok(all(abs(a[S][k][w][2]-2*b[S][k][w][2]) < 1e-9 and a[S][k][w][1] == b[S][k][w][0] and a[S][k]["share2"] == b[S][k]["share1"] for S in a for k in a[S] for w in ("first", "second")), "second: half, and the shares of the cross section follow")
num = lambda f, t, pat: [float(x) for x in re.findall(pat, (T/f/t).read_text())]
for t, pat, d in (("share-below08-1.txt", r"= ([+-][\d.]+) of the unc", .011), ("mark-bins-1.txt", r"A7_\w+: ([+-][\d.]+)", 2e-4), ("prior-shift-1.txt", r"in relative uncertainties ([\d.]+) \(", .011), ("after-result-1.txt", r"worst ([\d.]+)", .011), ("after-thin-1.txt", r"largest ([\d.]+)", .011)):
    x, y = num("today", t, pat), num("double", t, pat); ok(len(x) == len(y) > 0 and all(abs(p-2*q) <= 2*d for p, q in zip(x, y)), f"{t}: half ({len(x)} numbers)")
ok(json.loads((T/"double/marks.json").read_text()) != json.loads((T/"today/marks.json").read_text()), "the list of outlined bins follows")
s1, s2 = ((T/f/"sentences-2.txt").read_text().split("uncertainty of the shares ")[1].split("\n")[0] for f in ("today", "double")); u, w = ([float(x) for x in re.findall(r": ([\d.]+)", s)] for s in (s1, s2)); ok(len(u) == 3 and all(abs(2*x-y) < 3e-4 for x, y in zip(u, w)), "sentences: twice the uncertainty of the three shares")
def bump(v, k): v["J-Eav-q3"][k][4] *= 1+1e-12
F = [("central value", lambda v: bump(v, "f_B"), None, "f_B"), ("prior", lambda v: bump(v, "prior_tune_v1"), None, "prior_tune_v1"), ("label", lambda v: v["P-W"]["labels"].__setitem__(0, "x"), None, "labels"), ("bins", lambda v: v["J-Eav-W"]["cells"].pop(), None, "cells"),
     ("parts don't add up", lambda v: v["P-Eav"]["sigma"].__setitem__(2, 2*v["P-Eav"]["sigma"][2]), None, "add up"), ("correlation not symmetric", lambda v: v["P-q3"]["correlation"][0].__setitem__(1, .123), None, "correlation"),
     ("no starting-shape term", lambda v: v["P-W"]["sigma_by_block"].pop("C_model"), None, "starting-shape"), ("cell's central value", None, lambda r: r[3].__setitem__("f", "1e-39"), "f of"), ("cell's edge", None, lambda r: r[3].__setitem__("W_hi", "99"), "W_hi")]
for name, fp, fc, word in F:
    c, e = run(*files("fault", fp or (lambda v: None), fc or (lambda r: None)), "fault"); ok(c == 1 and "STOP" in e and word in e and not (T/"fault").exists(), "refused: " + name)
c, e = run(P, C, "fault", ps="0"*64); ok(c == 1 and "sha256" in e, "refused: wrong sum"); c, e = run(P, C, "today"); ok(c == 1 and "exists" in e, "refused: folder exists")
none = {v: [] for v in ("P-Eav", "P-q3", "P-W", "J-Eav-W", "J-Eav-q3")}; ok(j["parts of the uncertainty that differ from today's"] == none, "today's files: no part differs")
k = json.loads((T/"double/RUN.json").read_text()); ok(all(sorted(n for n, y in V["views"][v]["sigma_by_block"].items() if any(y)) == x for v, x in k["parts of the uncertainty that differ from today's"].items()) and len(k["cell columns that differ from today's"]) == 8, "twice: every part that isn't zero (seed is) and all eight columns differ")
def flux(v):
    for x in none:
        b = v[x]["sigma_by_block"]; b["flux"] = [1.1*s for s in b["flux"]]; v[x]["sigma"] = [sum(y[i]**2 for y in b.values())**.5 for i in range(len(b["flux"]))]
fp, fc = files("flux", flux, twice_c); ok(run(fp, fc, "flux")[0] == 0 and set(map(tuple, json.loads((T/"flux/RUN.json").read_text())["parts of the uncertainty that differ from today's"].values())) == {("flux",)}, "only the flux part changed: named alone")
for a, b, what in ((fp, C, "new projection with today's cells"), (P, fc, "today's projection with new cells")): c, e = run(a, b, "fault"); ok(c == 1 and "one of the two" in e and not (T/"fault").exists(), "refused: " + what)
S = json.loads((B/"old-sums.json").read_text()); G = T/"changed"; G.mkdir(); (G/"repeat.py").write_bytes((B/"repeat.py").read_bytes())
for name in [x for x in S if x.startswith("../")]:
    (G/"old-sums.json").write_text(json.dumps(S | {name: "0"*64})); r = subprocess.run([sys.executable, "-I", "-B", str(G/"repeat.py"), "--projection", str(P), "--projection-sha256", sha(P), "--cells", str(C), "--cells-sha256", sha(C), "--out", str(T/"fault")], capture_output=True, text=True)
    ok(r.returncode == 1 and "sha256 of" in r.stderr and Path(name).name in r.stderr and not (T/"fault").exists(), "refused: another " + Path(name).name)
print(n, "checks pass")
