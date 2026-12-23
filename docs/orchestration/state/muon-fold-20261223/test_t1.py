#!/usr/bin/env python3
"""Tests of hist.py and fold.py on made-up events and made-up muon results. Opens no event file. Run: python -I test_t1.py"""
import copy, importlib.util, json, os, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def module(name):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


H, F = module("hist"), module("fold")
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


# ---- hist.py against a slow loop
rng = np.random.default_rng(1)
n, tmp = 4000, tempfile.mkdtemp()
edges5 = [H.PT["old"], H.PZ, np.array([0, .4, 100.]), np.array([0, .8, 100.]), np.array([0, 1.8, 100.])]
gen = np.column_stack([rng.uniform(0, 4.6, n) ** 1.0, rng.uniform(1.4, 61, n), rng.uniform(0, 2, (n, 3))]).astype(np.float32)
gen[0, :2], gen[1, :2], gen[2, :2] = (4.5, 60), (0.0, 1.5), (0.25, 20)                    # values on edges
rec = (gen * rng.normal(1, .1, gen.shape)).astype(np.float32)
sel = rng.random(n) < .6
rec[~sel] = -9999
truth = rng.random(n) < .95                                                                # the others have no true bin, some of them are selected
data = {"MCgen": gen, "MCreco": rec, "pass_reco": sel, "pass_truth": truth, "w_truth": rng.uniform(.1, .3, n), "w_reco": rng.uniform(.1, .3, n),
        "measured": np.column_stack([rng.uniform(0, 4.6, 3000), rng.uniform(1.4, 61, 3000), rng.uniform(-.1, 2, (3000, 3))]).astype(np.float32), "nedges": 5, "flux": np.full(14, 2.0), "n_nucleons": 3.0, "data_pot": 5.0, **{f"edges_{i}": e for i, e in enumerate(edges5)}}
bkg = {"bkg_reco": np.column_stack([rng.uniform(0, 4.6, 500), rng.uniform(1.4, 61, 500), rng.uniform(-.1, 2, (500, 3))]), "bkg_w": rng.uniform(.1, .3, 500)}
push = rng.uniform(.5, 1.5, int(truth.sum()))
wts = {"w": (push * data["w_truth"][truth]).astype(np.float32)}


def files(events=data, background=bkg, weights=wts):
    for k, v in (("events", events), ("background", background), ("weights", weights)):
        H.FILES[k] = os.path.join(tmp, k + ".npz")
        np.savez(H.FILES[k], **v)
        H.SHA[k] = H.sha(H.FILES[k])


files()
ev, bk, w = H.load(True)
got = H.sums(ev, bk, w)


def where(edges, x):
    for i in range(len(edges) - 1):
        if edges[i] <= x < edges[i + 1] or (i == len(edges) - 2 and x == edges[-1]):
            return i
    return None


def bin_(pt, a, b):
    i, j = where(pt, float(a)), where(H.PZ, float(b))
    return None if i is None or j is None else i * 16 + j


for name, pt in H.PT.items():
    slow = {k: np.zeros(224) for k in ("N", "N5", "B", "VB", "B5", "T", "S", "TW", "FW", "VFW", "FA", "VFA", "X", "XN")}
    slow["M"], slow["VM"] = np.zeros((224, 224)), np.zeros((224, 224))
    inside = lambda x: all(e[0] <= float(v) < e[-1] for v, e in zip(x, edges5))
    for x in data["measured"]:
        b = bin_(pt, *x[:2])
        if b is not None:
            slow["N"][b] += 1
            slow["N5"][b] += inside(x)
    for x, v in zip(bkg["bkg_reco"], bkg["bkg_w"]):
        b = bin_(pt, *x[:2])
        if b is not None:
            slow["B"][b] += v
            slow["VB"][b] += v * v
            slow["B5"][b] += v * inside(x)
    fp, fz = H.split(pt), H.split(H.PZ)
    rows = [i for i in range(n) if truth[i]]
    up, down, fine = {}, {}, {}
    for r, i in enumerate(rows):
        a, b = where(fp, float(gen[i, 0])), where(fz, float(gen[i, 1]))
        if a is not None and b is not None:
            fine[r] = (a, b)
            up[a, b] = up.get((a, b), 0) + float(wts["w"][r])
            down[a, b] = down.get((a, b), 0) + data["w_truth"][i]
    for r, i in enumerate(rows):
        t = bin_(pt, *gen[i, :2])
        if t is None:
            continue
        slow["T"][t] += data["w_truth"][i]
        slow["TW"][t] += float(wts["w"][r])
        c = bin_(pt, *rec[i, :2]) if sel[i] else None
        if c is None:
            continue
        v = data["w_reco"][i]
        slow["M"][c, t] += v
        slow["VM"][c, t] += v * v
        slow["S"][c] += v
        for k, p in (("FW", float(wts["w"][r]) / data["w_truth"][i]), ("FA", up[fine[r]] / down[fine[r]])):
            slow[k][c] += v * p
            slow["V" + k][c] += (v * p) ** 2
    for i in range(n):
        c = bin_(pt, *rec[i, :2]) if sel[i] else None
        if c is not None and (not truth[i] or bin_(pt, *gen[i, :2]) is None):
            slow["X"][c] += data["w_reco"][i]
            slow["XN"][c] += 1
    for k, v in slow.items():
        check(f"hist {name} {k} equals the slow loop", v.sum() > 0 and np.allclose(got[f"{name}_{k}"], v, rtol=1e-9, atol=1e-9))
check("hist: the window removes some events", got["old_N5"].sum() < got["old_N"].sum())
check("hist: no output has one entry per event", all(v.shape in ((), (14,), (224,), (224, 224)) for v in got.values()))
H.HERE = tmp
H.main(["--out", "h.npz", "--weights"])
z = np.load(os.path.join(tmp, "h.npz"), allow_pickle=False)
check("hist: the file holds the sums", all(np.array_equal(z[k], v) for k, v in got.items()) and set(z.files) == set(got) | {"meta"})
check("hist: refuses an output that exists", stops(lambda: H.main(["--out", "h.npz"]), "exists"))
for x in (os.path.join(tmp, "k.npz"), "../k.npz", "k.txt"):
    check(f"hist: refuses --out {os.path.basename(x)} as a path or another type", stops(lambda: H.main(["--out", x]), "file name"))
for k in ("events", "background", "weights"):
    files()
    H.SHA[k] = "0" * 64
    check(f"hist: refuses another {k} file", stops(lambda: H.load(True), k))
files()
H.SHA["weights"], H.FILES["weights"] = "0" * 64, "/nowhere"
check("hist: without --weights the weights aren't opened", H.load(False)[2] is None)
files(weights={"w": wts["w"][:-1]})
check("hist: refuses weights with another length", stops(lambda: H.load(True), "number of rows"))
x = wts["w"].copy(); x[5] = np.nan
files(weights={"w": x})
check("hist: refuses a weight that isn't finite", stops(lambda: H.load(True), "not finite"))
x = data["measured"].copy(); x[7, 3] = np.nan
files(events={**data, "measured": x})
check("hist: refuses a measured value that isn't finite", stops(lambda: H.load(True), "not finite"))
x = data["w_truth"].copy(); x[np.flatnonzero(truth)[3]] = 0
files(events={**data, "w_truth": x})
check("hist: refuses a weight where w_truth is zero", stops(lambda: H.load(True), "w_truth is zero"))
for k in ("w_truth", "w_reco"):
    x = data[k].copy(); x[9] = -.1
    files(events={**data, k: x})
    check(f"hist: refuses a {k} below zero", stops(lambda: H.load(True), "below zero"))
x = bkg["bkg_w"].copy(); x[9] = -.1
files(background={**bkg, "bkg_w": x})
check("hist: refuses a background weight below zero", stops(lambda: H.load(True), "below zero"))

# ---- fold.py on made-up muon results
real = F.committed()
cells = real["four-results.json"]["cells"]
F.TOYS = 20
bend = np.log(np.sqrt(F.PZ[F.IZ] * F.PZ[F.IZ + 1]))
bend = (bend - bend.mean()) / np.abs(bend - bend.mean()).max()


EDGE = np.array(sorted(set(H.PT["old"]) | set(H.PT["minerva"])))                              # the narrow strips that both edge sets are made of
STRIPS = len(EDGE) - 1
JOIN = {}
for name_, pt_ in H.PT.items():
    row = np.searchsorted(pt_, EDGE[:-1], side="right") - 1
    JOIN[name_] = np.kron(np.eye(14)[row].T, np.eye(16))                                     # [bin, strip bin]
old_controls = F.old_controls


def world(summed, two, ibu_, minerva, own=None, average=None, scale=1.0):
    """Made-up committed results and sums, both edge sets from the same strips. Each argument is a result over the simulation in 224 bins; the counts follow the simulation."""
    r, d, h = np.random.default_rng(3), copy.deepcopy(real), {"flux": np.full(14, 2.0), "exposure": np.array(3e39)}
    m = 16 * STRIPS
    T = 4e4 * scale * (1 + .5 * np.cos(np.arange(m)))
    M = .6 * (.8 * np.eye(m) + .1 * np.eye(m, k=1) + .1 * np.eye(m, k=-1)) * T
    B = np.full(m, 5.0)
    N = r.poisson(M.sum(1) + B).astype(float)
    for e, J in JOIN.items():
        g = {"N": J @ N, "N5": J @ N, "B": J @ B, "VB": J @ B * .2, "B5": J @ B, "T": J @ T, "M": J @ M @ J.T, "VM": J @ M @ J.T * .2, "S": J @ M.sum(1), "X": np.zeros(224), "XN": np.zeros(224)}
        if own is not None:
            a, b = (JOIN["minerva"].T @ x for x in (own, average))
            g.update(TW=J @ (T * (JOIN["minerva"].T @ summed)), FW=J @ (M @ a), VFW=J @ (M @ a ** 2) * .2, FA=J @ (M @ b), VFA=J @ (M @ b ** 2) * .2)
        h.update({f"{e}_{k}": v for k, v in g.items()})
    d["ibuchi_products.npz"].update(BASE_N=h["old_N"].copy(), BASE_B=h["old_B"].copy(), BASE_M=h["old_M"].copy(), T=h["old_T"].copy())
    c, sim = np.array(cells), h["minerva_T"] * 1e4 / (2.0 * 3e39)
    d["projection.json"]["views"]["M205"].update(prior_tune_v1=list(sim[c]), f_B=list((sim * summed)[c]))
    d["four-results.json"].update(projection=list((summed / minerva)[c]), separate_2d=list((two / minerva)[c]), ibu_2d=list((ibu_ / minerva)[c]))
    d["vectors.npz"]["pub"] = sim * minerva / F.AREA
    F.TOTALS = {"separate 2D": float((sim * two)[c].sum()), "MINERvA": float((sim * minerva)[c].sum())}
    F.old_controls = lambda d_: old_controls({**real, **({"vectors.npz": d_["broken"]} if "broken" in d_ else {})})      # control 2 always on the committed numbers
    return d, h


one = np.ones(224)
inner = lambda a: np.where(np.isin(np.arange(224), cells), 1 + a * bend, 1)
bad, near = inner(.10), inner(.001)
r = F.analyse(*world(bad, near, near, bad, own=bad, average=bad))
for k, v in r["controls"].items():
    check(f"fold: control {k} passes in a sound case", v[0])
check("fold: a bent result doesn't fit, a true one does", r["folds"]["summed"]["reads"] == "doesn't fit" and r["folds"]["IBU"]["reads"] == "fits" and .6 < r["folds"]["IBU"]["G"] < 1.3)
check("fold: own weights misfit -> method", r["reading"]["summed"].startswith("method") and "not in the way" not in r["reading"]["summed"])
check("fold: alpha is near 1 when the counts lie at the 2D result", abs(r["alpha (0 = at the summed result, 1 = at the separate 2D result)"]["summed"] - 1) < .1)
check("fold: the scale of IBU steps has 20 entries", len(r["scale: G of my own IBU after k iterations"]) == 20)
r = F.analyse(*world(bad, near, near, bad, own=near, average=bad))
check("fold: own weights fit, T1a and average don't -> hadronic mix", r["reading"]["summed"].startswith("hadronic mix"))
r = F.analyse(*world(bad, near, near, bad, own=near, average=near))
check("fold: the average weights don't confirm -> not decided", r["reading"]["summed"].startswith("not decided"))
r = F.analyse(*world(bad, near, near, bad))
check("fold: without weights no reading for the summed result", "No reading without T1b" in r["reading"]["summed"] and "8 event weights give the summed result" not in r["controls"])
r = F.analyse(*world(near, near, near, bad, own=near, average=near))
check("fold: equal results -> these data can't tell", r["reading"]["summed"] == "these data can't tell")
r = F.analyse(*world(near, bad, near, bad, own=near, average=near))
check("fold: 2D misfits -> learner or missed events", r["reading"]["separate 2D"].startswith("OmniFold's own steps") and r["reading"]["summed"] == "the counts allow both shapes")
other = inner(.10) * np.where(F.IP == 5, .93, 1)
r = F.analyse(*world(other, inner(.30), near, bad, own=np.where(F.IP == 5, .95, 1), average=near))
check("fold: a misfit in another direction is said so", "not in the way" in r["reading"]["summed"])
r = F.analyse(*world(near * 1.03, near * 1.03, near, bad, own=near * 1.03, average=near * 1.03))
check("fold: a misfit in scale alone is said openly", r["folds"]["summed, own weights"]["reads"] == "doesn't fit" and "only the scale" in r["folds"]["summed, own weights"].get("NOTE", ""))
check("fold: alpha is undefined between two equal folds", r["alpha (0 = at the summed result, 1 = at the separate 2D result)"]["summed"] is None)
r = F.analyse(*world(near, bad, near, bad))
check("fold: 2D misfits without T1b -> not decided until T1c", r["reading"]["separate 2D"].startswith("not decided until T1c"))
r = F.analyse(*world(near, bad, near, bad, own=near, average=bad))
check("fold: 2D misfits, but the shape inside a bin matters -> not decided until T1c", r["reading"]["separate 2D"].startswith("not decided until T1c"))
spot = np.where(F.IZ == 3, .984, 1.0)
r = F.analyse(*world(spot, near, near, bad, own=spot, average=spot))
s = r["folds"]["summed"]
check("fold: a misfit in one column under a total that fits is said openly", s["reads"] == "fits" and "p|| 3-3.5" in s.get("NOTE", ""))
check("reading: limits", F.read(1.29, 1.2, 205) == "fits" and F.read(1.31, 1.31, 205) == "not decided" and F.read(2, 2, 205) == "doesn't fit" and F.read(1.2, 1.4, 205) == "not decided")

# ---- every control must stop the reading
base = world(bad, near, near, bad, own=bad, average=bad)


def broken(name, change):
    d, h = copy.deepcopy(base)
    change(d, h)
    r = F.analyse(d, h)
    failed = [k.split()[0] for k, v in r["controls"].items() if not v[0]]
    check(f"fold: control {name} stops a planted fault", name in failed and str(r["reading"]).startswith("STOP") and "folds" not in r)


def add(key, i, by):
    def f(d, h):
        h[key][i] += by
    return f


def times(key, i, by):
    def f(d, h):
        h[key][i] *= by
    return f


def flip(d, h):
    h["old_M"] = h["old_M"][::-1]


def swap(d, h):
    """An error in a MINERvA edge that no committed sum shows: strip counts in the wrong pT bin."""
    h["minerva_N"] = np.roll(h["minerva_N"], 16)


def times_list(name, by):
    def f(d, h):
        d["four-results.json"][name] = [x * by for x in d["four-results.json"][name]]
    return f


broken("2", lambda d, h: d.update(broken={**real["vectors.npz"], "ur10": real["vectors.npz"]["ur10"] * 1.01}))
for key, i, by in (("old_N", 20, 2), ("old_B", 20, 2), ("old_T", 20, .5), ("old_M", (20, 20), .5)):
    broken("3", add(key, i, by))
broken("3", flip)
broken("4", times("minerva_S", 40, 1.0001))
broken("5", times("minerva_T", 40, 1.01))
broken("5", lambda d, h: h.update(exposure=h["exposure"] * 1.01))
broken("6", lambda d, h: d["four-results.json"].update(ibu_2d=list(np.array(d["four-results.json"]["ibu_2d"]) * (1 + .1 * bend[np.array(cells)]))))
d, h = copy.deepcopy(base)
h["minerva_VB"] = h["minerva_VB"] * 1e4
r = F.analyse(d, h)
check("fold: a failed control 7 doesn't stop, but no result except IBU may read fits", not r["controls"]["7 a tilt of 2% is seen"][0] and "folds" in r and "too weak" in r["NOTE"]
      and all(v["reads"] != "fits" for k, v in r["folds"].items() if k != "IBU") and r["folds"]["separate 2D"]["reads"] == F.WEAK and r["folds"]["IBU"]["reads"] == "fits" and r["reading"]["separate 2D"] == "not decided")
broken("8", times("minerva_TW", 40, 1.01))
broken("8", lambda d, h: h.update(minerva_TW=h["minerva_TW"] * 1.01))
broken("9", add("minerva_X", 40, 500.0))
broken("10", swap)
broken("10", add("minerva_M", (40, 41), .5))
broken("11", times_list("separate_2d", 1.01))
broken("11", lambda d, h: d["vectors.npz"].update(pub=d["vectors.npz"]["pub"] * 1.01))
broken("12", times_list("ibu_2d", 1.002))
d, h = copy.deepcopy(base)
h["minerva_X"][40] = 1.0
check("fold: a single lost event doesn't stop the run", F.analyse(d, h)["controls"]["9 selected events without a true bin"][0])
good = {"program_sha256": F.HIST["program_sha256"], "weights": True, "inputs_sha256": {k: F.HIST[k] for k in ("events", "background", "weights")}}
F.pinned(good)
check("fold: the pinned hist.py is the one beside it", F.HIST["program_sha256"] == H.sha(os.path.join(HERE, "hist.py")))
check("fold: the pinned inputs are hist.py's", {k: F.HIST[k] for k in ("events", "background", "weights")} == module("hist").SHA)
for name, x in (("another program", {**good, "program_sha256": "0"}), ("another input", {**good, "inputs_sha256": {**good["inputs_sha256"], "events": "0"}}), ("weights not named", {**good, "weights": False}), ("no record", {})):
    check(f"fold: refuses sums with {name}", stops(lambda: F.pinned(x), "another program or other files"))
for x in (["--hist", "/tmp/a.npz", "--out", "a.json"], ["--hist", "a.npz", "--out", "/tmp/a.json"], ["--hist", "a.npz", "--out", "a.py"]):
    check("fold: refuses a path or another type", stops(lambda: F.main(x), "file names"))
d = copy.deepcopy(real)
d["four-results.json"]["cells"] = d["four-results.json"]["cells"][::-1]
check("fold: refuses results in another order", stops(lambda: F.results(d), "differ"))
# ---- T1e, the smooth patterns
rng = np.random.default_rng(9)
use = np.isin(np.arange(224), cells)
f0, e0 = 1e4 * (1.5 + np.sin(np.arange(224))), 1.3e4 * (1.5 + np.sin(np.arange(224)))
X1 = np.column_stack([np.ones(224), *F.PATTERN.values()])[use] * f0[use, None]
for k in range(3):                                                                         # Q against numpy's least squares: chi2 without the patterns minus chi2 with them
    x = f0 * (.01 * rng.normal() + .01 * rng.normal(size=224))
    z = x[use] / np.sqrt(e0[use])
    chi = [float(np.sum((z - A @ np.linalg.lstsq(A, z, rcond=None)[0]) ** 2)) for A in (X1[:, :1] / np.sqrt(e0[use, None]), X1 / np.sqrt(e0[use, None]))]
    check("T1e: Q is the fall of chi2 when the patterns are added", np.isclose(F.size(x, f0, e0, use), chi[0] - chi[1], rtol=1e-6))
check("T1e: a change of the total alone gives Q = 0", F.size(.03 * f0, f0, e0, use) < 1e-6)
q = [F.size(rng.normal(0, np.sqrt(e0)), f0, e0, use) for _ in range(3000)]
check("T1e: noise gives 5 on average, above 18.2 rarely", abs(np.mean(q) - 5) < .3 and np.mean(np.array(q) > F.FITS) < .008)
check("T1e: limits", F.read_smooth(18.2, 18) == "fits" and F.read_smooth(18.3, 18.3) == "not decided" and F.read_smooth(36.4, 40) == "doesn't fit" and F.read_smooth(18, 19) == "not decided")
S = "T1e, smooth patterns"
sm = lambda *a, **k: F.analyse(*world(*a, scale=20, **k))[S]
p2 = lambda a: np.where(use, 1 + a * F.PATTERN["pT"], 1)
r = sm(p2(.02), one, one, bad, own=p2(.02), average=p2(.02))
check("T1e: own weights misfit in the direction of 2D", r["reading"]["summed"].endswith("at least half of the smooth difference from the 2D result goes with it") and abs(r["alpha_s, its error"]["summed, own weights"][0] - 1) < .2)
r = sm(p2(.02), p2(.08), one, bad, own=p2(.02), average=p2(.02))
check("T1e: own weights misfit away from 2D", r["reading"]["summed"].endswith("isn't in the direction of the 2D result"))
r = sm(p2(.02), p2(-.035), one, bad, own=p2(.02), average=p2(.02))
check("T1e: a part", "a part of" in r["reading"]["summed"] and .25 <= r["alpha_s, its error"]["summed, own weights"][0] < .5)
r = sm(p2(.02), p2(.0201), one, bad, own=p2(.02), average=p2(.02))
check("T1e: alpha_s isn't used between two close folds", "isn't used" in r["reading"]["summed"])
r = sm(p2(.02), one, one, bad, own=one, average=p2(.02))
check("T1e: hadronic mix", r["reading"]["summed"].startswith("hadronic mix") and r["reading"]["separate 2D"].startswith("the two don't differ"))
r = sm(p2(.02), one, one, bad, own=one, average=one)
check("T1e: average weights don't confirm -> not decided", r["reading"]["summed"] == "not decided")
r = sm(one, one, one, bad, own=one, average=one)
check("T1e: equal folds -> can't tell", r["reading"]["summed"].startswith("the two don't differ"))
r = sm(one, p2(.02), one, bad, own=one, average=one)
check("T1e: 2D misfits -> learner or missed events", r["reading"]["separate 2D"].startswith("OmniFold's own steps") and r["reading"]["summed"] == "the summed result fits; the separate 2D result: doesn't fit")
r = sm(one, p2(.02), one, bad, own=one, average=p2(.02))
check("T1e: 2D misfits, inside a bin matters -> not decided until T1c", r["reading"]["separate 2D"].startswith("not decided until T1c"))
r = sm(one, p2(.02), one, bad)
check("T1e: without T1b", r["reading"]["summed"] == "no reading without T1b" and r["reading"]["separate 2D"].startswith("not decided until T1c"))
r = F.smooth_test(np.where(use, 1e4, 0.), np.where(use, 1e4, 0.), {k: 1e4 * (p2(.03) if k == "IBU" else one) for k in ("summed", "separate 2D", "IBU")}, {k: np.ones(224) for k in ("summed", "separate 2D", "IBU")}, use, np.where(use, 1e4, 0.), np.where(use, 1e4, 0.))
check("T1e: IBU misfits -> stop", r["reading"].startswith("STOP") and "Q" not in r)
r = F.smooth_test(np.where(use, 1e2, 0.), np.where(use, 1e2, 0.), {k: 1e2 * one for k in ("summed", "separate 2D", "IBU")}, {k: np.ones(224) for k in ("summed", "separate 2D", "IBU")}, use, np.where(use, 1e2, 0.), np.where(use, 1e2, 0.))
check("T1e: too few counts to see 2% -> stop", r["reading"].startswith("STOP") and not r["controls"]["E2 planted changes of 2% are seen"][0])


def bare(own, summed, mean, two, y5=None, n=3e5):
    """The smooth test on noiseless counts: every fold is n times a factor, the counts are n."""
    y = np.where(use, n, 0.)
    f = {"summed": summed, "separate 2D": two, "IBU": one, "summed, own weights": own, "summed, average weights": mean}
    k = y if y5 is None else y * y5
    return F.smooth_test(y, y, {a: n * b for a, b in f.items()}, {a: np.ones(224) for a in f}, use, k, k)


r = bare(one, one, one, p2(.03))
check("T1e: 'allow both' needs a separate 2D result that fits", r["Q"]["separate 2D"]["reads"] == "doesn't fit" and "both" not in r["reading"]["summed"])
lose = p2(-.01)
r = bare(lose, lose, lose, one, y5=lose)
check("T1e: a loss outside the window can't read method", r["Q"]["summed, own weights"]["reads"] == "not decided: the window" and r["reading"]["summed"] == "not decided" and r["Q"]["summed, own weights"]["Q, counts inside the window"] < 1)
unit = np.sqrt(bare(one, one, one, p2(.01))["Q"]["separate 2D"]["Q"])                        # sqrt(Q) for a change of 1%
r = bare(one, p2(.01 * 2.9 / unit), one, p2(.01 * 6.2 / unit))
check("T1e: a misfit that the shape inside a bin could make -> not decided until T1c", r["Q"]["separate 2D"]["reads"] == "doesn't fit" and r["distance between folds"]["summed: average weights, T1a (inside a bin)"] < 9 and r["reading"]["separate 2D"].startswith("not decided until T1c"))
r = bare(one, p2(.01 * 1.0 / unit), one, p2(.01 * 6.2 / unit))
check("T1e: a small effect inside a bin -> own steps", r["reading"]["separate 2D"].startswith("OmniFold's own steps"))
r = bare(p2(.01 * 4.2 / unit), p2(.01 * 6.2 / unit), p2(.01 * 6.2 / unit), one)
check("T1e: a small step isn't the hadronic mix", r["Q"]["summed, own weights"]["reads"] == "fits" and r["Q"]["summed, average weights"]["reads"] == "doesn't fit" and r["reading"]["summed"] == "not decided")
r = bare(p2(.01 * 6.2 / unit), one, one, p2(-.01 * 2.66 / unit))
check("T1e: the class of alpha_s must hold within two errors", r["reading"]["summed"].endswith("isn't decided") and r["alpha_s, its error"]["summed, own weights"][0] > .5)
a, b = r["alpha_s, its error"]["summed, own weights"]
check("T1e: the error of alpha_s is 1 over the distance", abs(b * 8.86 - 1) < .02)
r = F.analyse(*world(near, near, near, bad, own=near, average=near))
check("fold: G is also printed for the counts inside the window", "G, counts inside the five-observable window" in r["folds"]["summed, own weights"] and "G, counts inside the five-observable window" not in r["folds"]["IBU"])
print(f"{sum(OK)} of {len(OK)} ok")
sys.exit(0 if all(OK) else 1)
