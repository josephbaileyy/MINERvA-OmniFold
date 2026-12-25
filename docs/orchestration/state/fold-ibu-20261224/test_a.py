#!/usr/bin/env python3
"""Tests of a.py on made-up events; opens no event file.   python -I test_a.py"""
import copy, importlib.util, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("a_prog", os.path.join(HERE, "a.py"))
A = importlib.util.module_from_spec(s); s.loader.exec_module(A)
bad = []


def check(name, ok, more=""):
    print("ok   " if ok else "FAIL ", name, more, flush=True)
    bad.extend([] if ok else [name])


g1, cfg, lib = A.committed()
ibu1, T = g1.ibu1, A.t1h()
H = T.H
edges = [np.array(lib.s1.FINE[a], float) for a in lib.s1.AXES]
rng = np.random.default_rng(20261224)
n = 400000


def draw(n):
    q3 = rng.gamma(2.2, .45, n)
    return np.stack([rng.gamma(2.5, .25, n), 1.5 + rng.gamma(2, 1.8, n), q3 * rng.beta(1.2, 2, n) * 1.6, q3, .9 + rng.gamma(2, .45, n)], 1)


gen = draw(n)
gen[:300, 3] = np.nan                                                    # undefined true q3, as in the real file
reco = np.where(np.isnan(gen), .5, gen) * rng.normal(1, .12, gen.shape)
passed = rng.random(n) < .65
wt = rng.uniform(.5, 1.5, n)
shape = tuple(len(e) - 1 for e in edges)
tf = lib.prod.s5e_trace.flat_index(gen, edges)
denom = np.bincount(tf[tf >= 0], weights=wt[tf >= 0], minlength=int(np.prod(shape))).reshape(shape) * 1.25
inputs = {"MCgen": gen, "MCreco": reco, "pass_reco": passed, "pass_truth": np.ones(n, bool), "w_truth": wt, "w_reco": wt * .97, "denom_nd": denom, "flux": np.linspace(1e-4, 2e-4, shape[0]), "data_pot": 1e20, "n_nucleons": 1e30, "edges": edges}
bkg = {"bkg_reco": draw(20000) * 1.05, "bkg_w": np.full(20000, .3)}
coarse, _ = lib.s1.coarse_map(lib.s1.H2_EDGES)
plant = np.append(np.exp(.3 * np.sin(np.arange(32))), 1.0)
true_cell = np.where(tf >= 0, coarse[tf], 32)
take = passed & (rng.random(n) < .97 * wt * plant[true_cell] / 2.4)     # measured events from the planted truth, at 1/2.4 of the simulation
inputs["measured"] = np.concatenate([reco[take], bkg["bkg_reco"][rng.random(20000) < .3]])
contract = json.load(open(os.path.join(A.CODE, lib.ibu1_cfg["contract"]["path"])))
world = g1.worlds(lib, cfg, inputs, contract)[1]
check("32 true cells", world.n_coarse == 32)

F, cell, fold = A.unfold(g1, lib, world, inputs, bkg)
half = g1.full_half(n, inputs["w_truth"], inputs["w_reco"])
arr, _ = g1.unfold_experiment(world, half, lib.s5n.build_data(inputs, bkg), [1, 5])
check("the caught result is REF-G1's own at five iterations", np.array_equal(arr["F_fold"][1], F) and np.abs(arr["F_fold"][0] / F - 1).max() > 1e-3)
fe = A.factors(world, cell[world.coarse_of])
u = np.bincount(tf[tf >= 0], weights=(wt * fe)[tf >= 0], minlength=world.n_fine)
xs = lambda c: ibu1.extract(world, c, np.bincount(tf[tf >= 0], weights=wt[tf >= 0], minlength=world.n_fine).astype(float))
check("the factors give the sixteen cross sections", np.abs(xs(u) / F - 1).max() < 1e-12)
check("events without a true bin keep factor 1", np.all(fe[tf < 0] == 1) and (tf < 0).sum() >= 300)
ok = world.rflat >= 0
mine = np.bincount(world.rflat[ok], weights=(inputs["w_reco"] * fe)[ok], minlength=world.n_fine)
check("event weights give the IBU's own fold", np.abs(mine - fold).max() / fold.max() < 1e-9, float(np.abs(mine - fold).max() / fold.max()))
_, c20, _ = A.unfold(g1, lib, world, inputs, bkg, 20)
e5, e20 = (np.std(np.log((c * 2.4 / plant[:32])[np.isfinite(plant[:32]) & (c > 0)][:])) for c in (cell, c20))
big = np.bincount(true_cell, minlength=33)[:32] > 3000
check("planted factors come back in the large cells", np.abs(c20[big] * 2.4 / plant[:32][big] - 1).max() < .12, round(float(np.abs(c20[big] * 2.4 / plant[:32][big] - 1).max()), 3))

own = np.exp(.2 * np.cos(np.arange(world.n_fine)))
base_u = np.bincount(tf[tf >= 0], weights=wt[tf >= 0], minlength=world.n_fine)
comp = np.divide(base_u.reshape(shape), denom, out=np.zeros(shape), where=denom > 0)
xsec = world.prod.xsec_nd.extract_cross_section_nd((base_u * own).reshape(shape), comp, inputs["flux"], 1e20, 1e30, edges)[0].ravel()
r = A.ours(ibu1, world, inputs, xsec)
check("our result over the simulation comes back in every fine bin", np.allclose(r[base_u > 0], own[base_u > 0], rtol=1e-12) and np.all(r[base_u == 0] == 1))

import csv
rows = list(csv.DictReader(open(A.FILES["cells"])))
sets, _, ix = T.grids(rows)
sets.update(T.spectra(ix, json.load(open(A.FILES["views"]))["views"]))
b = H.box(reco); b[~passed] = -1
scale = 40.
base = {"S": H.total(b, inputs["w_reco"] * scale), "VS": H.total(b, inputs["w_reco"] ** 2 * scale), "B": np.zeros(H.NBOX), "VB": np.zeros(H.NBOX)}
sums = A.box_sums(H, b, inputs["w_reco"] * scale, fe, world.tflat); sums["VF"] = sums["VF"] / scale
check("U holds the events without a true bin", 0 < sums["U"].sum() < .01 * sums["F"].sum())
res, ctl = A.compare(T, sets, {**base, "N": np.round(sums["F"])}, sums)
check("equal counts: nothing missed, every set fits", A.missed(res) == {"sixteen": 0, "spectra": 0} and all(v["reading"] == "fits" for v in res.values()))
w2 = sums["F"].copy(); w2[sets["sixteen"][0] == 5] *= 1.6
res, _ = A.compare(T, sets, {**base, "N": np.round(w2)}, sums)
check("one cell 60% too high: one of the sixteen", A.missed(res)["sixteen"] == 1 and res["sixteen"]["above the whole"] == ["R05"], A.missed(res))
sig5 = sets["sixteen"][2][5]
w3 = sums["F"].copy(); w3[sets["sixteen"][0] == 5] *= 1 + .75 * sig5
res, _ = A.compare(T, sets, {**base, "N": np.round(w3)}, sums)
check("one cell at 3/4 of its uncertainty: above half, not above the whole", A.missed(res)["sixteen"] == 0 and A.missed(res, "above half of the reported uncertainty")["sixteen"] == 1, (A.missed(res), round(float(sig5), 3)))
check("which: names, set by set", A.which(res, "above half of the reported uncertainty")["sixteen"] == ["R05"] and set(A.which(res)) == set(sets))
ref = {"F": H.total(b, inputs["w_reco"] * fe), "VF": H.total(b, (inputs["w_reco"] * fe) ** 2)}
flat = {"F": H.total(b, inputs["w_reco"]), "VF": H.total(b, inputs["w_reco"] ** 2)}
check("control 4a: passes with the right sums, sees a missing factor in F and in VF", max(A.direct(H, b, inputs["w_reco"], fe, ref)) < 1e-12 and min(A.direct(H, b, inputs["w_reco"], fe, flat)) > 1e-3)
check("sentences", A.sentences(dict(A=1, B=5, C=2, D=2)) == ["Inside these wide bins, its spectra keep the shape of the simulation.", "Agreement with the counts does not show which of the two is closer to the truth."] and A.sentences(dict(A=2, B=2, C=2, D=2)) == [] and len(A.sentences(dict(A=2, B=2, C=None, D=None))) == 1)

# ---------- true cells without simulated events, as in the real file (the first start stopped there)
gone = [3, 17, 30]
stay = ~np.isin(true_cell, gone)
few = {**inputs, **{k: inputs[k][stay] for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")}}
few["denom_nd"] = np.bincount(tf[stay & (tf >= 0)], weights=wt[stay & (tf >= 0)], minlength=world.n_fine).reshape(shape) * 1.25
sw = g1.worlds(lib, cfg, few, contract)[1]
F3, cell3, fold3 = A.unfold(g1, lib, sw, few, bkg)
fe3 = A.factors(sw, cell3[sw.coarse_of]); ok3 = sw.rflat >= 0
there = np.bincount(true_cell[stay], minlength=33)[:32] > 0
check("empty true cells: 32 factors, 1 in the empty ones", len(cell3) == 32 and not there[gone].any() and np.all(cell3[~there] == 1) and np.all(cell3[there] != 1), int((~there).sum()))
check("empty true cells: event weights give the IBU's own fold", np.abs(np.bincount(sw.rflat[ok3], weights=(few["w_reco"] * fe3)[ok3], minlength=sw.n_fine) - fold3).max() / fold3.max() < 1e-9)
u3 = np.bincount(sw.tflat[sw.tflat >= 0], weights=few["w_truth"][sw.tflat >= 0], minlength=sw.n_fine)
check("empty true cells: the factors give the sixteen cross sections", np.abs(ibu1.extract(sw, u3 * cell3[sw.coarse_of], u3) - F3).max() / F3.max() < 1e-12)

# ---------- the whole program from start to finish, on the made-up events with empty cells
import contextlib, io, sys, tempfile
with tempfile.TemporaryDirectory() as tmp:
    path = lambda x: os.path.join(tmp, x)
    A.HERE, A.sha, names = tmp, (lambda p: next((A.SHA[k] for k in A.FILES if A.FILES[k] == p), "made up")), dict(A.FILES)
    b3 = H.box(few["MCreco"]); b3[~few["pass_reco"]] = -1
    push = A.factors(sw, own)
    s4 = A.box_sums(H, b3, few["w_reco"], push, sw.tflat)
    bw, br = bkg["bkg_w"], H.box(bkg["bkg_reco"])
    t1 = {"N": H.total(H.box(few["measured"])), "B": H.total(br, bw), "VB": H.total(br, bw ** 2), "S": H.total(b3, few["w_reco"]), "VS": H.total(b3, few["w_reco"] ** 2), "F": s4["F"], "VF": s4["VF"]}
    np.savez(path("sums.npz"), **t1)
    ours3 = np.where(u3 > 0, sw.prod.xsec_nd.extract_cross_section_nd((u3 * own).reshape(shape), np.divide(u3.reshape(shape), few["denom_nd"], out=np.zeros(shape), where=few["denom_nd"] > 0), few["flux"], 1e20, 1e30, edges)[0].ravel(), 0)
    np.savez(path("ours.npz"), xsec_flat=ours3); np.savez(path("w.npz"), w=few["w_truth"] * push)
    json.dump({"printed_beside_R1": {"every_k_and_variant_delta_over_e": {"fold_K5": (F3 / (sw.U @ ours3) - 1).tolist()}}}, open(path("readout.json"), "w"))
    res4, _ = A.compare(T, sets, {k: t1[k] for k in ("N", "B", "VB", "S", "VS")}, s4)
    json.dump({"sets": res4}, open(path("result.json"), "w"), default=float)
    A.FILES.update({"t1h sums": path("sums.npz"), "ours": path("ours.npz"), "weights": path("w.npz"), "readout": path("readout.json"), "t1h result": path("result.json")})
    ibu1.load_inputs, one = (lambda *a: (few, bkg)), T.one
    T.one = lambda *a: (one(*a)[0], [(True,)])                              # control 5 needs the real number of events; T1h's tests cover it
    A.t1h, A.committed, sys.argv = (lambda: T), (lambda: (g1, cfg, lib)), ["a.py", "--out", "x.json"]
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            A.main()
        end = json.load(open(path("x.json")))
        t = end["for the sentence"]; four = A.missed(res4)
        check("the whole program runs, all controls pass, averaging allowed", t["C"] is not None and len(np.load(path("x.npz"))["factor"]) == 32, t)
        check("the whole program: C and D are those of our planted result", (t["C"], t["D"]) == (four["sixteen"], four["spectra"]))
        check("the whole program: the number of cells with events is recorded", end["true cells with simulated events"] == int(there.sum()))
    except (SystemExit, Exception) as e:
        check("the whole program runs", False, (repr(e), said.getvalue()[:1500]))
print("FAILED: " + ", ".join(bad) if bad else "all tests passed")
