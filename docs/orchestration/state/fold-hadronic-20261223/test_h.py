#!/usr/bin/env python3
"""Tests of hist_h.py and read_h.py on made-up events and made-up sums. Opens no event file. Run: python -I test_h.py"""
import csv, importlib.util, json, os, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("read_h", os.path.join(HERE, "read_h.py"))
R = importlib.util.module_from_spec(s)
s.loader.exec_module(R)
H = R.H
OK = []


def check(name, good):
    OK.append(bool(good))
    print(("ok    " if good else "FAIL  ") + name)


def stops(f, text):
    try:
        f()
    except SystemExit as e:
        return text in str(e)
    return False


rng = np.random.default_rng(3)
ROWS = list(csv.DictReader(open(os.path.join(HERE, "in/cells.csv"))))
VIEWS = json.load(open(os.path.join(HERE, "in/projection.json")))["views"]

# ---- boxes
x = np.array([[0, 1.5, 0, 0, 0], [.7, 4.5, .1, .2, 1.1], [.69999, 4.49999, 99.9, 99.9, 99.9], [4.5, 2, 1, 1, 1], [1, 60, 1, 1, 1], [1, 2, 1, np.nan, 1], [1, 2, 1, 1, -9999], [1, 2, 100, 1, 1], [1, 1.49, 1, 1, 1]], float)
b = H.box(x)
check("box: lower edges belong to the bin", b[0] == 0 and b[1] == np.ravel_multi_index((1, 1, 1, 1, 1), H.SHAPE))
check("box: last bin of every variable", b[2] == np.ravel_multi_index((0, 0, 6, 6, 5), H.SHAPE))
check("box: upper edges, nan and -9999 are in no box", (b[3:] == -1).all())
f32 = np.array([[1, 2, np.float32(.4), np.float32(.6), np.float32(1.4)]], np.float32)
check("box: float32 values are compared exactly, as the unfolding does", H.box(f32)[0] == np.ravel_multi_index((1, 0) + tuple(int(np.searchsorted(H.EDGES[k], float(f32[0, k]), side="right") - 1) for k in (2, 3, 4)), H.SHAPE))
o = H.outside(b, x, np.arange(1., 10))
check("outside: muon in T1's bins or not (T1 includes the last upper edges)", o.tolist() == [4 + 5 + 6 + 7 + 8, 9])


# ---- events against a plain loop
def events(n=4000, nd=3000, nb=500):
    draw = lambda m: np.column_stack([rng.uniform(0, 4.6, m), rng.uniform(1.4, 61, m), rng.exponential(.8, m), rng.exponential(1.2, m), rng.uniform(.5, 4, m)])
    gen, reco = draw(n), None
    reco = gen * rng.normal(1, .1, gen.shape)
    gen[::50, 3] = -9999
    reco[::70, 4] = np.nan
    truth, sel = np.ones(n, bool), rng.random(n) < .6
    wt = rng.uniform(.1, .3, n)
    wt[:5] = 0
    w = wt * rng.uniform(.5, 1.5, n)
    return dict(MCgen=gen.astype(np.float32), MCreco=reco.astype(np.float32), pass_truth=truth, pass_reco=sel, w_truth=wt, w_reco=wt * rng.uniform(.8, 1.2, n), measured=draw(nd).astype(np.float32)), dict(bkg_reco=draw(nb).astype(np.float32), bkg_w=rng.uniform(0, .3, nb)), w


raw, bk, w = events()
tmp = tempfile.mkdtemp()
grid = {"edges_0": np.array([0, .55, .7, .85, 4.5]), "edges_1": np.array([1.5, 3.5, 4.5, 6, 60]), "edges_2": H.EDGES[2], "edges_3": H.EDGES[3], "edges_4": H.EDGES[4], "nedges": 5}


def files(ev=raw, bkg=bk, own=w, g=grid):
    for k, d in (("events", {**ev, **g}), ("background", bkg), ("weights", {"w": own})):
        H.FILES[k] = os.path.join(tmp, k + ".npz")
        np.savez(H.FILES[k], **d)
        H.SHA[k] = H.sha(H.FILES[k])


def loop():
    keys = ("N", "B", "VB", "S", "VS", "F", "VF", "U")
    o = {k: np.zeros(H.NBOX) for k in keys}
    out = {k: [0., 0.] for k in ("N", "B", "F", "S")}

    def where(v):
        i = 0
        for k in range(5):
            y = float(v[k])
            j = [q for q in range(H.SHAPE[k]) if H.EDGES[k][q] <= y < H.EDGES[k][q + 1]]
            if not j:
                return -1, not (0 <= v[0] <= 4.5 and 1.5 <= v[1] <= 60)
            i = i * H.SHAPE[k] + j[0]
        return i, False

    for v in raw["measured"]:
        i, far = where(v)
        if i < 0:
            out["N"][far] += 1
        else:
            o["N"][i] += 1
    for v, q in zip(bk["bkg_reco"], bk["bkg_w"]):
        i, far = where(v)
        if i < 0:
            out["B"][far] += q
        else:
            o["B"][i] += q
            o["VB"][i] += q * q
    for j in np.flatnonzero(raw["pass_reco"]):
        i, far = where(raw["MCreco"][j])
        q = raw["w_reco"][j]
        p = q * (w[j] / raw["w_truth"][j] if raw["w_truth"][j] > 0 else 0)
        t = raw["MCgen"][j]
        if i < 0:
            out["F"][far] += p
            out["S"][far] += 1
        else:
            o["S"][i] += q
            o["VS"][i] += q * q
            o["F"][i] += p
            o["VF"][i] += p * p
            if not (0 <= t[3] < 100 and 0 <= t[4] < 100):
                o["U"][i] += p
    return o, out


files()
ev, bg, ww = H.load()
got = H.sums(ev, bg, ww)
want, far = loop()
for k in want:
    check(f"sums: {k} as in a plain loop", np.allclose(got[k], want[k], rtol=1e-12, atol=1e-12))
for k in far:
    check(f"sums: {k}_out as in a plain loop", np.allclose(got[k + "_out"], far[k]))
check("sums: events with an undefined true q3 are in the fold", got["U"].sum() > 0 and got["U"].sum() < got["F"].sum())
flat = H.sums(ev, bg, ev["wt"] * 1.25)
check("sums: with one weight for all, own and average folds are 1.25 x the simulation", np.allclose(flat["F"], 1.25 * flat["S"]) and np.allclose(flat["A"].sum(), 1.25 * flat["S"].sum(), rtol=.2))
inside = (raw["MCgen"][:, 0] <= 4.5) & (raw["MCgen"][:, 1] <= 60) & (raw["MCgen"][:, 1] >= 1.5) & (raw["MCgen"][:, 0] >= 0)
only = H.sums({**ev, "wt": np.where(inside, ev["wt"], 0), "wr": np.where(inside[ev["pick"]], ev["wr"], 0)}, bg, np.where(inside, ev["wt"] * 1.25, 0))
check("sums: the average weight is exact if all weights are equal", np.allclose(only["A"], 1.25 * only["S"]))

# ---- load refuses
keep = dict(H.SHA)
H.SHA["events"] = "0" * 64
check("load: refuses another file", stops(H.load, "another sha256"))
H.SHA.update(keep)
files(g={**grid, "edges_2": np.array([0, .1, .2, .4, .9, 1.5, 3, 100])})
check("load: refuses a grid without one of the edges (control 3)", stops(H.load, "control 3"))
files(g={**grid, "edges_4": np.array([0, 1.1, 1.4, 1.8, 2.2, 3, 90])})
check("load: refuses a grid with another end (control 3)", stops(H.load, "control 3"))
files(g={**grid, "edges_3": np.append(H.EDGES[3], 200.)})
check("load: refuses a grid that goes on beyond the last edge (control 3)", stops(H.load, "control 3"))
files(own=w[:-1])
check("load: refuses another number of weights", stops(H.load, "another number of rows"))
files(own=np.where(np.arange(len(w)) == 9, np.nan, w))
check("load: refuses a weight that is not finite", stops(H.load, "not finite"))
files(own=np.where(np.arange(len(w)) < 5, 1., w))
check("load: refuses a weight where w_truth is zero", stops(H.load, "not zero where"))
files(bkg={**bk, "bkg_w": -bk["bkg_w"]})
check("load: refuses a negative background weight", stops(H.load, "below zero"))
files()

# ---- grids
sets, hits, ix = R.grids(ROWS)
check("grids: 16 cells, no overlap, 1176 boxes", len(sets["sixteen"][1]) == 16 and hits.max() == 1 and H.NBOX == 1176)
i = np.ravel_multi_index((0, 0, 6, 6, 5), H.SHAPE), np.ravel_multi_index((1, 0, 0, 6, 0), H.SHAPE), np.ravel_multi_index((0, 1, 3, 6, 2), H.SHAPE), np.ravel_multi_index((1, 1, 5, 5, 0), H.SHAPE)
check("grids: four boxes by hand (R01, R08, none, R15)", [int(sets["sixteen"][0][k]) for k in i] == [1, 8, -1, 15])
sets.update(R.spectra(ix, VIEWS))
check("spectra: numbers of bins", [len(sets[k][1]) for k in R.SPECTRA] == [42, 7, 7, 6])
j = np.ravel_multi_index((1, 0, 3, 2, 4), H.SHAPE)
check("spectra: one box by hand", sets["E_avail x W"][1][sets["E_avail x W"][0][j]] == "eavail 0.4-0.8, W 2.2-3" and sets["q3"][1][sets["q3"][0][j]] == "q3 0.4-0.6")
check("spectra: uncertainties belong to the right bin", abs(sets["E_avail"][2][0] - VIEWS["P-Eav"]["sigma"][0] / VIEWS["P-Eav"]["f_B"][0]) < 1e-15)
check("limits: as in the rules", [round(R.limit(n), 1) for n in (6, 7, 16, 42)] == [20.1, 21.8, 36.2, 72.0] and round(R.limit(5), 1) == 18.2)
z = np.random.default_rng(8)
check("limits: chance above is 0.27% (4 million draws)", all(abs((z.chisquare(k, 4000000) > R.limit(k)).mean() - .0027) < 1e-4 for k in (6, 7, 16, 42)))

# ---- readings on made-up sums: about 4 million counts, like the data
shape = np.zeros(H.NBOX)
for (name, (axes, view)) in R.SPECTRA.items():
    if name == "E_avail x W":
        shape = np.array(VIEWS[view]["f_B"])[sets[name][0]]
shape = shape * np.array([.3, .2, .3, .2])[ix[0] * 2 + ix[1]] * np.array([.05, .08, .1, .1, .17, .2, .3])[ix[3]]
F0 = 3.85e6 * shape / shape.sum()


def made(change=1., noise=True, seed=5, **more):
    r = np.random.default_rng(seed)
    B = .03 * F0
    N = r.poisson(F0 * change + B).astype(float) if noise else F0 * change + B
    sim = F0 / (1 + .25 * np.sin(ix[2] + 2 * ix[4] + ix[3])) / 1.12
    h = {"N": N, "B": B, "VB": .2 * B, "F": F0.copy(), "VF": .2 * F0, "S": sim, "VS": .2 * sim, "A": F0 * 1.02, "VA": .2 * F0, "U": 1e-4 * F0, **{k + "_out": np.array([3., 1.]) for k in "NBFS"}}
    h.update(more)
    return h


def run(h, t1=None):
    t1 = t1 or {"minerva_N": np.array([h["N"].sum() + h["N_out"][0]]), "minerva_B": np.array([h["B"].sum() + h["B_out"][0]]), "minerva_FW": np.array([h["F"].sum() + h["F_out"][0]])}
    return R.analyse(h, t1, ROWS, VIEWS)


d = run(made())
check("true result: every control passes, every set fits", all(v[0] for v in d["controls"].values()) and all(v["reading"] == "fits" and v["size"] is None for v in d["sets"].values()) and len(d["meaning"]) == 1 and "only in the finer muon bins" in d["meaning"][0])
x2 = np.array([[run(made(seed=s))["sets"][k]["chi2"] for k in d["sets"]] for s in range(40)])
n = np.array([v["n"] for v in d["sets"].values()])
check("true result: chi2 near n x (data and background share of e2)", (np.abs(x2.mean(0) / n - 1.03 / 1.236) < .12).all())
d = run(made(1.0022))
check("0.22% more everywhere: no set reads a misfit of its shape", all(v["reading"] in ("fits", "only the total misses", "not decided") for v in d["sets"].values()))
d = run(made(1.02))
check("2% more everywhere: only the total misses", all(v["reading"] == "only the total misses" and v["size"] is None for v in d["sets"].values()) and all("the total of this set misses, by" in x for x in d["meaning"]))
cell = sets["sixteen"][0]
d = run(made(np.where(cell == 12, 1.03, 1.)))
m = d["sets"]["sixteen"]
check("3% in R12: doesn't fit, small, right cell and sign", m["reading"] == "doesn't fit" and m["size"] == R.BELOW and m["largest misfit"]["bin"] == "R12" and abs(m["largest misfit"]["misfit, %"] - 3) < .7 and "less than half" in d["meaning"][0] and "known muon misfit" in d["meaning"][1])
sg = sets["sixteen"][2]
d = run(made(np.where(cell == 12, 1 - .75 * sg[12], 1.)))
m = d["sets"]["sixteen"]
check("0.75 sigma below in R12: medium", m["size"] == R.HALF and m["above half of the reported uncertainty"] == ["R12"] and m["above the whole"] == [] and m["largest misfit"]["misfit, %"] < 0 and d["meaning"][0].endswith(R.HALF))
d = run(made(np.where(cell == 12, 1 + 1.5 * sg[12], 1.)))
m = d["sets"]["sixteen"]
share = 100 * made(np.where(cell == 12, 1 + 1.5 * sg[12], 1.))["N"][cell == 12].sum() / made(np.where(cell == 12, 1 + 1.5 * sg[12], 1.))["N"][cell >= 0].sum()
check("1.5 sigma in R12: large, with its share of the counts", m["size"] == R.WHOLE and m["above the whole"] == ["R12"] and abs(m["share of the counts above half and above the whole, %"][1] - share) < .01)
flip = np.where(ix[0] == 0, 1, -1) * np.where(ix[1] == 0, 1, -1)
eav = F0.reshape(H.SHAPE)
up = np.where(ix[4] == 0, 1.02, 1.)
d = run(made(up))
check("2% in the first W bin: W and E_avail x W don't fit", d["sets"]["W"]["reading"] == "doesn't fit" and d["sets"]["W"]["largest misfit"]["bin"] == "W 0-1.1" and d["sets"]["E_avail x W"]["reading"] == "doesn't fit")
c16 = np.zeros(H.NBOX)
for i in range(16):                                              # a change of E_avail that cancels within each cell
    a = cell == i
    v = np.where(ix[2][a] % 2 == 0, 1., -1.)
    p, q = F0[a][v > 0].sum(), F0[a][v < 0].sum()
    c16[a] = np.where(v > 0, .02 * min(1, q / p) if p > 0 and q > 0 else 0, -.02 * min(1, p / q) if p > 0 and q > 0 else 0)
d = run(made(1 + c16))
check("a change that cancels in the cells: sixteen fit, E_avail doesn't", d["sets"]["sixteen"]["reading"] == "fits" and d["sets"]["E_avail"]["reading"] == "doesn't fit" and "cancels in the cells" in d["meaning"][0] and any(x.startswith("E_avail: doesn't fit, ") for x in d["meaning"]))

# the limits themselves, without noise
def exact(target, name="q3"):
    bins, names, _ = sets[name]
    h = made(noise=False)
    f, nn = H.total(bins, h["F"], len(names)), H.total(bins, h["N"], len(names))
    sgn = np.where(np.arange(len(names)) % 2, -1., 1.)
    lo, hi = 0., .1
    for _ in range(60):
        mid = (lo + hi) / 2
        t = made(1 + mid * sgn[bins], noise=False)
        g = {k: H.total(bins, t[k], len(names)) for k in ("N", "B", "VB", "F", "VF")}
        lo, hi = (mid, hi) if R.chi2(g["N"] - g["B"], g["F"], g["N"] + g["VB"] + g["VF"]) < target else (lo, mid)
    return run(made(1 + lo * sgn[bins], noise=False))["sets"][name]


L = R.limit(7)
check("limit: just below 2 L is not decided, with its reason", (lambda r: r["reading"] == "not decided" and "between" in r["why not decided"] and r["size"] is None)(exact(1.98 * L)))
check("limit: just above 2 L doesn't fit", exact(2.02 * L)["reading"] == "doesn't fit")
check("limit: fits, but not with data statistics alone: not decided, with its reason", (lambda r: r["reading"] == "not decided" and "statistics alone" in r["why not decided"])(exact(.95 * L)))
check("limit: well below L fits", exact(.7 * L)["reading"] == "fits")

# size: a bin above the limit but within 3 e is not counted
mm, ee, ss = np.array([.10, .10, .01]), np.array([.05, .01, .01]), np.array([.08, .08, .08])
s_, o_ = R.size(mm, ee, ss, np.array([1., 1., 2.]), ["a", "b", "c"])
check("size: within 3 e is not counted, but printed", s_ == R.WHOLE and o_["above the whole"] == ["b"] and o_["above half, above the whole, but within 3 e (not counted)"] == [1, 1] and o_["share of the counts above half and above the whole, %"] == [25.0, 25.0] and o_["above 2 e"] == 1)

# few counts, events in no box, controls
d = run(made())
low = d["sets"]["E_avail x W"]
check("bins below 1000 counts are left out and named", low["n"] + len(low["bins left out (below 1000 counts)"]) == 42 and len(low["bins left out (below 1000 counts)"]) > 0 and min(v[4] for v in low["[bin, misfit %, e %, reported %, counts]"]) >= 1000)
d = run(made(N_out=np.array([5000., 0])))
check("more than 0.1% of the counts in no box: not decided, with its reason", all(v["reading"] == "not decided" and "in no bin" in v["why not decided"] for v in d["sets"].values()))
d = run(made(N_out=np.array([3000., 0])))
check("less than 0.1% in no box: read", d["sets"]["sixteen"]["reading"] == "fits")
h = made()
good = {"minerva_N": np.array([h["N"].sum() + 3]), "minerva_B": np.array([h["B"].sum() + 3]), "minerva_FW": np.array([h["F"].sum() + 3])}
for k, bad in (("minerva_N", 1.), ("minerva_B", .01), ("minerva_FW", .1)):
    d = run(h, {**good, k: good[k] + bad})
    check(f"control 2: another {k} stops", d["meaning"][0].startswith("STOP") and "sets" not in d)
d = run(made(S=F0 / 1.12, VS=.2 * F0))
check("control 5: a simulation that fits stops", d["meaning"][0].startswith("STOP") and not d["controls"]["5 the simulation misfits: sixteen"][0])
h = {k: (v * .02 if not k.endswith("_out") else v * 0) for k, v in made(noise=False).items()}
d = run(h)
check("control 6: too few counts to see 1% stops", d["meaning"][0].startswith("STOP") and not d["controls"]["6 a planted 1% is seen: E_avail x W"][0])
gap = [r for r in ROWS if r["cell"] != "R05"]
d = R.analyse(made(), {"minerva_N": good["minerva_N"], "minerva_B": good["minerva_B"], "minerva_FW": good["minerva_FW"]}, gap, VIEWS)
check("control 4: a missing cell stops", not d["controls"]["4 sixteen cells and four unreported boxes cover the grid once"][0] and d["meaning"][0].startswith("STOP"))
d = run(made(np.where(cell < 0, 1.5, 1.)))
check("the four unreported boxes: printed, no reading", 45 < d["the four unreported boxes together, no reading"]["misfit, %"] < 55 or d["the four unreported boxes together, no reading"]["counts"] < 10)

# meanings that aren't covered above
def fake(r, s, others, t=.22):
    one = lambda a, b: {"reading": a, "size": b, "counts over fold - 1, all used bins, %": t}
    return R.meaning({"sixteen": one(r, s), **{k: one(*o) for k, o in zip(R.SPECTRA, others)}})


F_, X_, N_, T_ = ("fits", None), ("doesn't fit", R.WHOLE), ("not decided", None), ("only the total misses", None)
d = fake("fits", None, [F_, N_, F_, F_])
check("meaning: sixteen fit, another set not decided", d[0] == "the misfit doesn't appear in the reported cells" and "E_avail: not decided" in d)
d = fake("doesn't fit", R.BELOW, [F_, X_, F_, F_])
check("meaning: sixteen below sigma/2, but another set above sigma: named", "less than half" in d[0] and "E_avail: doesn't fit, above sigma" in d)
check("meaning: sixteen not decided", "don't tell" in fake("not decided", None, [X_, F_, F_, F_])[0] and "E_avail x W: doesn't fit, above sigma" in fake("not decided", None, [X_, F_, F_, F_]))
check("meaning: sixteen above sigma", fake("doesn't fit", R.WHOLE, [F_] * 4)[0].endswith("above sigma"))
check("meaning: the known 0.22% and another total", "nothing new" in fake("only the total misses", None, [F_] * 4)[0] and "by 0.6%" in fake("only the total misses", None, [F_] * 4, .6)[0] and "by -0.22%" in fake("only the total misses", None, [T_] * 4, -.22)[1])

# ---- the output files
H.HERE = tmp
H.main(["--out", "h.npz"])
z = np.load(os.path.join(tmp, "h.npz"), allow_pickle=False)
check("main: the file holds the sums and the sha256 of its inputs", np.allclose(z["F"], want["F"]) and json.loads(str(z["meta"]))["inputs_sha256"] == H.SHA)
check("main: refuses an output that exists", stops(lambda: H.main(["--out", "h.npz"]), "exists"))
check("main: refuses a path", stops(lambda: H.main(["--out", "../h.npz"]), "file name") and stops(lambda: H.main(["--out", "h.txt"]), "file name"))
check("read: refuses a path", stops(lambda: R.main(["--hist", "../h.npz", "--out", "a.json"]), "file name"))
print(f"{sum(OK)} of {len(OK)} ok")
sys.exit(not all(OK))
