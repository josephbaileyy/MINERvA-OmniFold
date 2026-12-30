#!/usr/bin/env python3
"""Tests of b.py on made-up events; opens no event file.   python -I test_b.py PART   (PART 1, 2 and 3 can run at the same time; all three belong to the tests)"""
import contextlib, csv, hashlib, importlib.util, io, json, os, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("b_prog", os.path.join(HERE, "b.py"))
B = importlib.util.module_from_spec(s); s.loader.exec_module(B)
bad = []
PART = sys.argv[1]
if PART not in ("1", "2", "3"):
    sys.exit("PART is 1, 2 or 3")


def check(name, ok, more=""):
    print("ok   " if ok else "FAIL ", name, more, flush=True)
    bad.extend([] if ok else [name])


# ---------- small pieces
check("outcomes 1 to 4", [B.outcome(*x) for x in (((1, 2), (2, 2)), ((2, 1), (2, 2)), ((0, 0), (2, 2)), ((2, 11), (2, 2)), ((3, 2), (2, 2)), ((2, 2), (2, 2)), ((0, 0), (0, 0)), ((1, 5), (2, 2)), ((3, 0), (2, 2)))] == [1, 1, 1, 2, 2, 3, 3, 4, 4])
one = lambda m, e, sig: {"sixteen": (np.array([True]), np.array([m]), np.array([e]), np.array([sig]))}
name = {"sixteen": (None, ["R00"], None)}
check("missed: needs both limits, either sign", [int(B.misses(one(*x))["sixteen"][0]) for x in ((.11, .01, .1), (-.11, .01, .1), (.11, .04, .1), (.09, .01, .1))] == [1, 1, 0, 0])
check("within 2%: both sides, both limits", [len(B.close(one(*x), name)) for x in ((.101, .01, .1), (.099, .01, .1), (.103, .01, .1), (.097, .01, .1), (.1, .0335, .05), (.0, .01, .1))] == [1, 1, 0, 0, 1, 0])
x = [np.array([0., 1, 3]), np.array([10., 20])]
check("one point in every fine bin, last variable fastest", B.middles(x).tolist() == [[.5, 15], [2, 15]] and B.middles([x[1], x[0]]).tolist() == [[15, .5], [15, 2]])

# ---------- made-up events, as in the tests of 24 December, with three empty true cells
A, T = B.module("a_prog", B.FILES["a.py"]), B.module("read_h", B.FILES["t1h program"])
H = T.H
ref, cfg, lib = B.committed()
ibu1 = ref.ibu1
edges = [np.array(lib.s1.FINE[a], float) for a in lib.s1.AXES]
shape = tuple(len(e) - 1 for e in edges)
rng = np.random.default_rng(20261228)
n = 400000


def draw(n):
    q3 = rng.gamma(2.2, .45, n)
    return np.stack([rng.gamma(2.5, .25, n), 1.5 + rng.gamma(2, 1.8, n), q3 * rng.beta(1.2, 2, n) * 1.6, q3, .9 + rng.gamma(2, .45, n)], 1)


gen = draw(n)
gen[:300, 3] = np.nan
coarse, _ = lib.s1.coarse_map(lib.s1.H2_EDGES)
tf = lib.prod.s5e_trace.flat_index(gen, edges)
stay = ~np.isin(np.where(tf >= 0, coarse[tf], 32), [3, 17, 30])
gen, tf = gen[stay], tf[stay]; n = len(gen)
reco = np.where(np.isnan(gen), .5, gen) * rng.normal(1, .12, gen.shape)
passed = rng.random(n) < .65
wt = rng.uniform(.5, 1.5, n) * 40                                        # large weights: enough counts in most boxes
denom = np.bincount(tf[tf >= 0], weights=wt[tf >= 0], minlength=int(np.prod(shape))).reshape(shape) * 1.25
truth = np.where(tf >= 0, np.exp(.25 * np.sin(3 * np.nan_to_num(gen[:, 2])) + .2 * np.cos(2 * gen[:, 4])), 1.0)     # changes inside the wide bins too
bkg = {"bkg_reco": draw(20000) * 1.05, "bkg_w": np.full(20000, 3.)}
inputs = {"MCgen": gen, "MCreco": reco, "pass_reco": passed, "pass_truth": np.ones(n, bool), "w_truth": wt, "w_reco": wt * .97, "denom_nd": denom, "flux": np.linspace(1e-4, 2e-4, shape[0]), "data_pot": 1e20, "n_nucleons": 1e30, "edges": edges}
rows = passed.nonzero()[0]
inputs["measured"] = np.concatenate([np.repeat(reco[rows], rng.poisson((wt * .97 * truth)[rows]), 0), np.repeat(bkg["bkg_reco"], rng.poisson(3, 20000), 0)])
contract = json.load(open(os.path.join(B.CODE, lib.ibu1_cfg["contract"]["path"])))
world = ref.worlds(lib, cfg, inputs, contract)[1]
check("the fine bins lie inside the boxes, and their order is the committed one", (H.box(B.middles(edges)) >= 0).all() and np.array_equal(lib.prod.s5e_trace.flat_index(B.middles(edges), edges), np.arange(world.n_fine)))

r = H.box(reco); r[~passed] = -1
wr = inputs["w_reco"]
base = {"N": H.total(H.box(inputs["measured"])), "B": H.total(H.box(bkg["bkg_reco"]), bkg["bkg_w"]), "VB": H.total(H.box(bkg["bkg_reco"]), bkg["bkg_w"] ** 2), "S": H.total(r, wr), "VS": H.total(r, wr ** 2)}
sets = {}
for k in B.SETS:
    sets[k], _, ix = T.grids(list(csv.DictReader(open(B.FILES[k + ", cells"]))))
    sets[k].update(T.spectra(ix, json.load(open(B.FILES[k + ", views"]))["views"]))
check("four spectra and the sixteen cells, two different uncertainties", list(sets["with"]) == ["sixteen", "E_avail x W", "E_avail", "q3", "W"] and not np.allclose(sets["with"]["sixteen"][2], sets["without"]["sixteen"][2]))
ours = A.box_sums(H, r, wr, truth, world.tflat)
shifted = {**ours, "F": ours["F"] * np.exp(.35 * np.sin(np.arange(H.NBOX)))}
for label, fold in (("our result", ours), ("a shifted fold", shifted)):
    res, _ = A.compare(T, sets["with"], base, fold)
    m = B.misses(B.look(T, sets["with"], base, fold))
    check(f"the second count gives T1h's own names: {label}", {k: sorted(sets["with"][k][1][i] for i in np.flatnonzero(m[k])) for k in m} == A.which(res), B.two(m))
check("the shifted fold misses something", sum(B.two(m)) > 3)


# ---------- the whole program, once as it should be and with planted faults
def whole(tmp, change=None):
    """runs main() on the made-up events in an own folder; change(files) plants a fault. Returns (what it printed or its stop, the result or None)"""
    path = lambda x: os.path.join(tmp, x)
    ev, bk = dict(inputs), dict(bkg)
    w = wt * truth
    F, _, _ = A.unfold(ref, lib, world, inputs, bkg)
    u = np.bincount(tf[tf >= 0], weights=wt[tf >= 0], minlength=world.n_fine)
    mine = ibu1.extract(world, np.bincount(tf[tf >= 0], weights=w[tf >= 0], minlength=world.n_fine), u)
    res, _ = A.compare(T, sets["with"], base, ours)
    f = {"sums": {**base, "F": ours["F"], "VF": ours["VF"]}, "delta": F / mine - 1, "own": w.copy(), "known": res, "printed": list(A.missed(res).values()), "ev": ev, "bk": bk, "cells": mine}
    if change:
        change(f)
    np.savez(path("sums.npz"), **f["sums"]); np.savez(path("w.npz"), w=f["own"])
    json.dump({"printed_beside_R1": {"every_k_and_variant_delta_over_e": {"fold_K5": f["delta"].tolist()}}}, open(path("readout.json"), "w"))
    json.dump({"sets": f["known"]}, open(path("result.json"), "w"), default=float)
    files = {}
    for k in B.SETS:                                                     # the real tables with made-up central values; the uncertainties stay
        rows = list(csv.DictReader(open(KEEP["FILES"][k + ", cells"])))
        for q, v in zip(rows, f["cells"]):
            rel = float(q["sigma_cm2_per_nucleon"]) / float(q["f_cm2_per_nucleon"])
            q["f_cm2_per_nucleon"], q["sigma_cm2_per_nucleon"] = repr(float(v)), repr(float(v * rel))
        with open(path(k + ".csv"), "w") as g:
            c = csv.DictWriter(g, rows[0]); c.writeheader(); c.writerows(rows)
        files[k + ", cells"] = path(k + ".csv")
    B.HERE, B.REPEATS = tmp, 60
    B.FILES = {**KEEP["FILES"], **files, "t1h sums": path("sums.npz"), "t1h result": path("result.json"), "readout": path("readout.json")}
    B.sha = lambda p: next((B.SHA[k] for k in B.FILES if B.FILES[k] == p), "made up")
    B.PRINTED = dict(zip(("sixteen", "spectra"), f["printed"]))
    B.load, B.committed = (lambda lib: (f["ev"], f["bk"], f["own"])), (lambda: (ref, cfg, lib))
    B.made_up.__defaults__ = (60,)
    def module(name, p):
        m = KEEP["module"](name, p)
        if name == "read_h":
            real = m.one
            m.one = lambda *a: (real(*a)[0], [(True,)])                   # control 5 needs the real number of events; T1h's own tests cover it
        return m
    B.module, sys.argv, said = module, ["b.py", "--out", "x.json"], io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            B.main()
        return said.getvalue(), json.load(open(path("x.json")))
    except SystemExit as e:
        return str(e) + " | " + said.getvalue()[-900:], None


KEEP = {"FILES": dict(B.FILES), "module": B.module}
with tempfile.TemporaryDirectory() as tmp:
    said, end = whole(tmp) if PART == "1" else ("", None)
    if PART == "1":
        check("the whole program runs and all controls pass", end is not None, said[:900] if end is None else "")
    if end:
        ways, made = end["missed [regions, bins of the spectra]"], end["made-up counts, nothing wrong"]
        print("     ", ways, json.dumps(made)[:900])
        check("32 factors saved, 29 true cells with events", len(np.load(os.path.join(tmp, "x.npz"))["factor"]) == 32 and end["true cells with simulated events"] == 29)
        check("the outcome follows from the counts", end["outcome of director-note's page"] == {k: B.outcome(ways[f"IBU, {k}"], ways[f"ours, {k}"]) for k in B.SETS})
        check("the simulation as the truth: the IBU misses nothing on the mean counts", made["the simulation as the truth"]["with"]["on the mean counts [cells, bins]"] == [0, 0])
        real, mean = ways["IBU, with"], made["our result as the truth"]["with"]
        check("the counts were drawn from our result as the truth: the real misses lie in the range of the made-up ones", all(lo - 1 <= v <= hi + 1 for v, (lo, hi) in zip(real, mean["middle 95%"])), (real, mean["middle 95%"]))
        check("no T1h description, no private number in the result", "factor" not in end and "description, muon weights only" not in json.dumps(end))


def fault(part, name, change, word):
    if PART != part:
        return
    with tempfile.TemporaryDirectory() as tmp:
        said, end = whole(tmp, change)
        check(f"stops: {name}", end is None and word in said and not os.path.exists(os.path.join(tmp, "x.json")) and "missed [regions" not in said, said[:160])


def set_(d, k, v): d[k] = v
def failing(n): return f'"{n}": false'
fault("2", "our weights in another order", lambda f: set_(f, "own", np.roll(f["own"], 1)), failing("4"))
fault("2", "one factor in the committed cells off by 1e-5", lambda f: set_(f, "delta", f["delta"] + 1e-5 * (np.arange(16) == 7)), failing("2a"))
fault("2", "our printed cells off by 1e-5", lambda f: set_(f, "cells", f["cells"] * (1 + 1e-5 * (np.arange(16) == 7))), failing("2b"))
fault("2", "one measured event missing", lambda f: set_(f["ev"], "measured", f["ev"]["measured"][1:]), failing("1"))
fault("3", "background weights 0.1% higher", lambda f: set_(f["bk"], "bkg_w", f["bk"]["bkg_w"] * 1.001), failing("1"))
fault("3", "our result misses another number than printed", lambda f: set_(f, "printed", [f["printed"][0] + 1, f["printed"][1]]), "tell the director first")
fault("3", "our result misses other bins than T1h", lambda f: f["known"]["q3"].update({"above the whole": ["q3 9-10"]}), "tell the director first")
print("FAILED: " + "; ".join(bad) if bad else f"part {PART}: all tests passed")
sys.exit(bool(bad))
