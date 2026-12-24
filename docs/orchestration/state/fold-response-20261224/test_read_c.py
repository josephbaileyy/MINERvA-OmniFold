#!/usr/bin/env python3
"""Tests of read_c.py on made-up sums:  ~/venv-parity/bin/python -I test_read_c.py   (opens no event file and no output of a job)"""
import copy, csv, hashlib, importlib.util, json, os, sys, tempfile
import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("read_c", os.path.join(HERE, "read_c.py"))
Q = importlib.util.module_from_spec(s)
s.loader.exec_module(Q)
H, R = Q.module("hist_h"), Q.module("read_h")
rows = list(csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv"))))
bad = n = 0


def check(name, ok, more=""):
    global bad, n
    n += 1
    bad += not ok
    print("ok   " if ok else "FAIL ", name, more, flush=True)


def stops(f, text, *a, **k):
    try:
        f(*a, **k)
    except SystemExit as e:
        return text in str(e)
    return False


rng = np.random.default_rng(8)
q = lambda *k: rng.normal(size=k)
E, W, T, Z, P3 = (np.arange(k) for k in (7, 6, 2, 2, 7))


def bump(e, w, a):
    """a change that is large near one E_avail and W bin and falls off on both sides"""
    v = a * (np.exp(-(E[:, None] - e) ** 2 / .8) * np.exp(-(W[None, :] - w) ** 2 / .8) - np.exp(-(E[:, None] - e) ** 2 / .8) * np.exp(-(W[None, :] - w - 2) ** 2 / .8))
    return np.broadcast_to(v[None, None, :, None, :], (2, 2, 7, 7, 6)).ravel().copy()


G = {"proton": bump(4, 1, .06), "meson": bump(5, 3, .06), "em": bump(3, 2, .06), "other": bump(2, 0, .06)}
GM = {k: .03 * np.sin(np.arange(224) / (3 + i)) for i, k in enumerate(G)}
F0, M0 = np.full(1176, 3000.) * np.exp(.3 * q(1176)), np.full(224, 16000.)
odd = np.where(np.indices((2, 2, 7, 7, 6)).sum(0).ravel() % 2, 1., -1.) * 0
rest = bump(5, 1, .05) + bump(1, 3, .05)
both = lambda name, b, m: {f"{name}_box": b, f"{name}_muon": m}


def job(z, left=0., zb=None, amount=1., bend=0.):
    """sums of a whole job. Our data differ from the fold by z times the four changes plus left times something else; zb: the same for B4's patterns; amount: size of all changes"""
    d, dm = 1 + sum(z[k] * G[k] for k in G) + left * rest, 1 + sum(z[k] * GM[k] for k in G) + left * .03 * np.cos(np.arange(224) / 2)
    P = {}
    for v in ["zero"] + Q.EIGHT + Q.XTALK:
        k, sg = v.rsplit("_", 1) if v != "zero" else ("proton", "0")
        t = {"m1": -1, "p1": 1, "0": 0}[sg] * amount
        g, gm = (G[k], GM[k]) if k in G else (0 * F0, 0 * M0)
        f, fm = F0 * (1 + t * g + bend * t ** 2 * np.abs(g)), M0 * (1 + t * gm)
        P[f"A_{v}"] = {**both("reco_push", f, fm), **both("reco_push2", f * .2, fm * .2), **both("bkg", F0 * .03, M0 * .03), **both("bkg2", F0 * .01, M0 * .01), **both("data", F0 * d + F0 * .03, M0 * dm + M0 * .03)}
    five = lambda x: np.stack([x * .9] * 4 + [x])
    for v in ["C0"] + [f"B4_{x}" for x in Q.EIGHT] + [f"B4_{x}" for x in Q.RECOIL]:
        k, sg = v[3:].rsplit("_", 1) if v != "C0" else ("proton", "0")
        t = {"m1": -1, "p1": 1, "0": 0, "m4": -1, "p4": 1}[sg] * amount
        g, gm = (G[k], GM[k]) if k in G else (rest * (sg != "0"), 0 * M0)
        c = (zb or {}).get(k, 1.)
        P[v] = {**both("reco_push", five(F0), five(M0)), **both("reco_fake", F0 * (1 + t * c * g), M0 * (1 + t * c * gm)), **both("reco_true", F0, M0)}
    a = P["A_zero"]
    return P, {"N": a["data_box"], "B": a["bkg_box"], "F": a["reco_push_box"]}, {"minerva_N": a["data_muon"], "minerva_B": a["bkg_muon"], "minerva_FW": a["reco_push_muon"]}


go = lambda P, h, t: Q.run(H, R, rows, P, h, t)
main = lambda o: o["MAIN SENTENCE"]
Z1 = {"proton": 1.2, "meson": -.8, "em": .6, "other": 1.}

# ---------- the measure and the limits
check("limit: 36.2 for 16 bins", round(Q.limit(16), 1) == 36.2)
check("word: at the limit, just below, chance too large", [Q.word(*x) for x in ((.5, .2, .3), (.4999, .2, .3), (.3, .2, .3), (.2999, .2, .3), (.2, .2, .3), (.1999, .2, .3), (.6, .5, .67), (.67, .5, .67), (.95, .8, .901))]
      == ["explains at least half", "explains a part", "explains a part", "can't tell", "can't tell", "no sign", "can't tell", "explains at least half", "can't tell"])
P, h, t = job(Z1)
S = Q.Sets(H, R, rows, P["A_zero"])
check("sets: 16, 42 and 224 used bins", [int(S.use[k].sum()) for k in Q.SETS] == [16, 42, 224])
b16 = R.grids(rows)[0]["sixteen"][0]
y, f, v2, b2 = (np.array([P["A_zero"][x + "_box"][b16 == i].sum() for i in range(16)]) for x in ("data", "reco_push", "reco_push2", "bkg2"))
check("sets: errors as in T1h", np.allclose(S.e["sixteen cells"], np.sqrt(y + v2 + b2) / f))
S.weight = {k: S.add(P["A_zero"], "data", k) for k in Q.SETS}
pt = S.patterns("E_avail x W", 100.)
check("patterns: 2000, size and total right, the same with the same seed", pt.shape == (2000, 42) and np.allclose([Q.size(p, S.e["E_avail x W"]) for p in pt[:50]], 100) and np.allclose(pt @ S.weight["E_avail x W"], 0, atol=1e-6 * S.weight["E_avail x W"].sum()) and np.array_equal(pt, S.patterns("E_avail x W", 100.)))
a, b = pt.reshape(-1, 7, 6)[:, 3, 2], pt.reshape(-1, 7, 6)[:, 3, 3]
check("patterns: neighbours are alike, bins far apart aren't", np.corrcoef(a, b)[0, 1] > .6 and abs(np.corrcoef(a, pt.reshape(-1, 7, 6)[:, 6, 5])[0, 1]) < .3)

# ---------- whole job: explains, doesn't, at the limit
o = go(P, h, t)
r = {x: {k: o["tests"][x][k]["reading"] for k in Q.SETS} for x in ("T1j", "B4")}
E1 = "explains at least half"
check("planted response: T1j finds the planted z", all(abs(o["tests"]["T1j"]["E_avail x W"]["z"][k] - Z1[k]) < .15 for k in Z1), o["tests"]["T1j"]["E_avail x W"]["z"])
check("planted response: B4 finds them with the same sign", all(abs(o["tests"]["B4"]["E_avail x W"]["z"][k] - Z1[k]) < .15 for k in Z1), o["tests"]["B4"]["E_avail x W"]["z"])
print("        chance limits:", {k: o["tests"]["T1j"][k]["chance: 95% and 99% of smooth patterns stay below"] for k in Q.SETS})
check("planted response: both explain it, and the main sentence says so with what wasn't tested", r["T1j"]["E_avail x W"] == r["B4"]["E_avail x W"] == r["T1j"]["sixteen cells"] == E1 and main(o).startswith("A wrong hadron response can explain at least half") and Q.ALONE in main(o) and "random noise" in main(o) and "no measurement known" in main(o))
none = {k: 0. for k in G}
o = go(*job(none, left=1.5))
check("something else: no main sentence that the response explains it", not main(o).startswith(("A wrong", "A hint")), (main(o)[:90], [o["tests"][x][k]["share explained"] for x in ("T1j", "B4") for k in Q.MAIN]))
Q_half = Q.HALF
o1 = go(*job(Z1, left=.6))
sh = o1["tests"]["T1j"]["E_avail x W"]["share explained"]
c = o1["tests"]["T1j"]["E_avail x W"]["chance: 95% and 99% of smooth patterns stay below"]
Q.HALF = sh + .02
low = go(*job(Z1, left=.6))["tests"]["T1j"]["E_avail x W"]["reading"]
Q.HALF = sh - .02
high = go(*job(Z1, left=.6))["tests"]["T1j"]["E_avail x W"]["reading"]
Q.HALF = Q_half
check("at the limit: just above explains, just below only a part", c[1] < sh - .02 and (low, high) == ("explains a part", E1), (sh, c))

# ---------- conditions of the main sentence
o = go(*job({**Z1, "proton": 1.8}, zb={"proton": 3.}))
check("z of T1j and B4 don't agree: no main sentence", "don't agree" in main(o), (o["z of T1j and B4 agree"], main(o)[:80]))
check("agree: difference above 1, or opposite signs above 0.5", [Q.agree({"em": a}, {"em": b}) for a, b in ((1, 0), (1, -.01), (.6, -.4), (.51, -.49), (.55, -.45), (.4, -.6), (.51, -.52))] == [True, False, True, True, True, True, False])
A, B, C_, D_ = E1, "explains a part", "no sign", "can't tell"
two = lambda x: dict.fromkeys(Q.MAIN, x)
yes, ag = {"T1j": 1., "B4": 1.}, two(True)
table = {(A, A): "A wrong hadron response can explain at least half", (A, C_): "Contradiction", (C_, A): "Contradiction", (A, B): "A hint", (A, D_): "A hint", (D_, A): "A hint", (B, B): "A wrong response can explain a part", (C_, C_): "The four particles",
         (B, C_): "Can't tell", (D_, D_): "Can't tell", (C_, D_): "Can't tell"}
check("sentence: every row of the table", all(Q.sentence(two(a), two(b), yes, ag).startswith(v) for (a, b), v in table.items()))
check("sentence: crossed share below half, sets that differ, chance above 90%", "don't explain at least half" in Q.sentence(two(A), two(A), {"T1j": .49, "B4": 1.}, ag) and "read differently" in Q.sentence({Q.MAIN[0]: A, Q.MAIN[1]: B}, two(A), yes, ag)
      and "chance alone" in Q.sentence({Q.MAIN[0]: "blind", Q.MAIN[1]: A}, two(A), yes, ag))
check("sentence: whenever one test explains at least half and the other isn't 'no sign', the z must agree; a contradiction stays one", all("don't agree" in Q.sentence(two(a), two(b), yes, {Q.MAIN[0]: True, Q.MAIN[1]: False}) for a, b in ((A, A), (A, B), (B, A), (A, D_), (D_, A), (B, B))) and Q.sentence(two(A), two(C_), yes, two(False)).startswith("Contradiction"))
check("sentence: a missing test never gives a sentence", all(Q.sentence(x, y, yes, ag).startswith("No main sentence") for x, y in ((None, two(C_)), (two(C_), None), (None, None))))

check("no sign: says how large a share could hide, and when a view says very little", "about 40%" in Q.seen(.4) and "very little" not in Q.seen(.4) and "about 70%" in Q.seen(.7) and "very little" in Q.seen(.7) and "too small" in Q.seen(None))
quiet = {k: (G[k].copy(), GM[k].copy()) for k in G}
wave = np.broadcast_to(np.cos(np.arange(7) * 1.3)[None, None, None, :, None], (2, 2, 7, 7, 6)).ravel()       # changes that depend on q3 only, a misfit that doesn't
for i, k in enumerate(G):
    G[k] = .05 * np.broadcast_to(np.cos(np.pi * (np.arange(7) + .5) * (i + 1) / 7)[None, None, None, :, None], (2, 2, 7, 7, 6)).ravel() + (.02 * np.broadcast_to(((-1.) ** (np.arange(7)[:, None] * (i + 1) + np.arange(6)[None, :]))[None, None, :, None, :], (2, 2, 7, 7, 6)).ravel())
o = go(*job(none, left=1.5))
got = [(n, k) for n in ("T1j", "B4") for k in Q.MAIN if o["tests"][n][k]["reading"] == "no sign"]
check("no sign in a whole job: the main sentence carries the size for exactly these views", bool(got) and all((f"{n}, {k}: " in main(o)) == ((n, k) in got) for n in ("T1j", "B4") for k in Q.MAIN), got)
for k, v in quiet.items():
    G[k], GM[k] = v

# ---------- missing parts, controls
P, h, t = job(Z1)
for gone, part in (("B4_em_p1", "B4"), ("C0", "B4"), ("A_meson_m1", "T1j")):
    p = {k: v for k, v in P.items() if k != gone}
    o = go(p, h, t)
    check(f"{gone} missing: {part} isn't read, the other one is, no main sentence, never 'no sign'", o["tests"][part].startswith("not read") and isinstance(o["tests"]["T1j" if part == "B4" else "B4"], dict) and main(o).startswith("No main sentence: a part is missing") and "no sign" not in str(o["tests"][part]) + str(o["muon bins, on their own"][part]))
o = go({k: v for k, v in P.items() if "xtalk" not in k and "recoil" not in k}, h, t)
check("cross-talk and whole recoil missing: everything else is read", main(o).startswith("A wrong hadron response") and o["every response alone, no reading"]["B4_recoil_p4"] == "missing")
p = copy.deepcopy(P)
p["C0"]["reco_push_box"][-1] = F0 * (1 + rest)
o = go(p, h, t)
check("C outside its limit: B4 isn't read and there is no main sentence", "control 3" in o["tests"]["B4"] and main(o).startswith("No main sentence"))
p = copy.deepcopy(P)
p["C0"]["reco_true_box"] = F0 * (1 + 1e-6)
check("a perfect unfolding that doesn't fit: B4 isn't read", "control 4" in go(p, h, t)["tests"]["B4"])
h2 = {**h, "F": h["F"] * (1 + rest)}
o = go(P, h2, t)
check("control 2: another misfit than T1h's is said in the main sentence", "these files only" in main(o) and "FOR THESE FILES ONLY" in o["holds"])
o = go(*job(Z1, bend=.8))
check("control 5: changes that don't add up aren't read", any("control 5" in o["tests"]["T1j"][k]["reading"] for k in Q.MAIN) and main(o).startswith("No main sentence"))
o = go(*job({**Z1, "proton": 3.5}))
check("a z at the limit of 2 is named", any("proton" in x for x in o["z at the limit of two standard deviations"]))
keep = G["em"].copy(), GM["em"].copy()
G["em"], GM["em"] = keep[0] * 1e-3, keep[1] * 1e-3
o = go(*job({**Z1, "em": 0.}))
check("a particle with a tiny effect drops out alone", o["tests"]["T1j"]["E_avail x W"]["particles left out as too small"] == ["em"] and "em" not in o["tests"]["B4"]["E_avail x W"]["z"] and main(o).startswith("A wrong hadron response"))
G["em"], GM["em"] = keep

# ---------- files
CODE = "c" * 64


def save(d, P, form="first", good=True, code=CODE, change=None):
    os.makedirs(d)
    lines = []
    for k, v in P.items():
        meta = {"schema": "cause-run/1", "product": k, "task": {"id": k}, "code_sha256": {"nd-unfolding/cause_run/cause_run.py": code}, "input_sha256": {"npz_zero": "a" * 64}}
        if change and change[0] == k:
            meta.update(change[1])
        np.savez(os.path.join(d, k + ".npz"), meta=json.dumps(meta), **v)
        lines.append(f"{Q.sha(os.path.join(d, k + '.npz'))}  {k}.npz")
    c = {"schema": "cause-run/1", "form": form, "pass": good, "failed": [] if good else ["C0: record"]}
    return c, {x.split()[1]: x.split()[0] for x in lines}


with tempfile.TemporaryDirectory() as tmp:
    c, sums = save(tmp + "/a", P)
    got = Q.load(tmp + "/a", c, sums, CODE)
    check("load: all products, the same numbers", set(got) == set(Q.PRODUCTS) and np.array_equal(got["B4_em_p1"]["reco_fake_box"], P["B4_em_p1"]["reco_fake_box"]))
    check("load: refuses the wrong form", all(stops(Q.load, "not the output of the first form", tmp + "/a", {**c, "form": x}, sums, CODE) for x in ("all", "second")))
    check("load: refuses a failed check of the job", stops(Q.load, "own check failed", tmp + "/a", {**c, "pass": False, "failed": ["x"]}, sums, CODE))
    check("load: refuses another sha256", stops(Q.load, "C0: another sha256", tmp + "/a", c, {**sums, "C0.npz": "0" * 64}, CODE))
    check("load: refuses a file that isn't in the list", stops(Q.load, "isn't in the list", tmp + "/a", c, {k: v for k, v in sums.items() if k != "C0.npz"}, CODE))
    check("load: refuses another program", stops(Q.load, "another program", tmp + "/a", c, sums, "d" * 64))
    c, sums = save(tmp + "/b", P, change=("A_em_p1", {"input_sha256": {"npz_zero": "b" * 64}}))
    check("load: refuses another input file in one product", stops(Q.load, "another version of npz_zero", tmp + "/b", c, sums, CODE))
    c, sums = save(tmp + "/c", P, change=("C0", {"product": "B1"}))
    check("load: refuses a product under another name", stops(Q.load, "another record", tmp + "/c", c, sums, CODE))
    c, sums = save(tmp + "/d", {k: v for k, v in P.items() if k != "A_zero"})
    check("load: stops without our data with the normal response", stops(Q.load, "nothing can be read", tmp + "/d", c, sums, CODE))
    # the whole program, on files laid out as the job leaves them
    J = tmp + "/job"
    c, sums = save(J + "/runs", P)
    os.makedirs(J + "/log")
    with open(J + "/log/SHA256SUMS", "w") as f:
        f.write("".join(f"{v}  runs/{k}\n" for k, v in sums.items()))
    with open(J + "/log/check.json", "w") as f:
        json.dump(c, f)
    Q.OUT = tmp
    arg = lambda **k: [x for a, b in {"runs": J + "/runs", "sums": J + "/log/SHA256SUMS", "sums-sha": Q.sha(J + "/log/SHA256SUMS"), "check": J + "/log/check.json", "check-sha": Q.sha(J + "/log/check.json"), "code-sha": CODE, "out": "read", **k}.items() for x in ("--" + a, b)]
    keep_out, sys.stdout = sys.stdout, open(os.devnull, "w")
    Q.main(arg())
    sys.stdout = keep_out
    o = json.load(open(tmp + "/read.json"))
    check("main: reads the job's own layout and writes the result", o["rules_sha256"] == Q.SHA["T1g-RULES.md"] and o["addendum_1_sha256"] == Q.sha(os.path.join(HERE, "T1g-RULES-ADD-1.md")) and isinstance(o["tests"]["T1j"], dict) and isinstance(o["tests"]["B4"], dict) and Q.ALONE in main(o))
    check("main: the result holds no sums", not any(x in json.dumps(o) for x in ("data_box", "reco_push")))
    check("main: refuses a second run under the same name, and another sha256 of the list or the check", stops(Q.main, "new name", arg()) and stops(Q.main, "list of sha256", arg(out="r2", **{"sums-sha": "0" * 64})) and stops(Q.main, "job's check", arg(out="r2", **{"check-sha": "0" * 64})))
print(f"{n - bad} of {n} ok")
sys.exit(bool(bad))
