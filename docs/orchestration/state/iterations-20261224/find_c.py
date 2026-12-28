#!/usr/bin/env python3
"""C1: which single change of the simulated reconstruction makes a spectrum possible that gives our counts? Rules: C1-RULES.md beside this file.

    ~/venv-parity/bin/python -I find_c.py --control --out NAME                planted changes in the real simulation; our counts aren't used
    ~/venv-parity/bin/python -I find_c.py --counts CONTROL.json --out NAME    needs a passed control by this program and these rules

Opens the three literal files of T1h's hist_h.py through its load(). Prints sums over whole sets only.
"""
import argparse, csv, hashlib, importlib.util, json, os, sys, time
import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
FITL = os.path.join(HERE, "../t1g/fit_l.py")
FITL_SHA = "9ba2c38ed7cb6c008b12f17a4320898be77ffb8a4f5ef2f79b855f5a1610da36"
if hashlib.sha256(open(FITL, "rb").read()).hexdigest() != FITL_SHA:
    sys.exit("STOP fit_l.py: another sha256")
_s = importlib.util.spec_from_file_location("fit_l", FITL)
T = importlib.util.module_from_spec(_s)
_s.loader.exec_module(T)
F, C, stop = T.F, T.C, T.stop
M, MMU = .939048, .1056584
CASES = [("none", 0.0)] + [(k, s * c) for k in ("eavail", "q0", "both") for c in (.02, .05, .10) for s in (-1, 1)] + [("muon", s * c) for c in (.01, .02) for s in (-1, 1)] \
    + [("spread", .05), ("spread", .10), ("background", .5), ("background", 1.5), ("background", 2.0)] + [(k, s * c) for k in ("sham-p", "sham-t") for c in (.05, .10) for s in (-1, 1)]
MIDDLE = [("none", 0.0)] + [(k, s * .05) for k in ("eavail", "q0", "both") for s in (-1, 1)] + [("muon", -.02), ("muon", .02), ("spread", .05), ("background", .5), ("background", 1.5)] + [(k, s * .05) for k in ("sham-p", "sham-t") for s in (-1, 1)]
PLANTED = [("eavail", .05), ("q0", -.05), ("both", .05)]
SMALL = {"eavail": .05, "q0": .05, "both": .05, "muon": .02, "spread": .05}
TURN = {"sham-p": (1, (1.5, 5, 20)), "sham-t": (0, (.1, .6, 1.5))}       # column (p_par, pT) and where the change is +c, 0 and -c
ROUNDS, STEPS, TIE, SEED = 30, 1500, 1e-2, 20261225
NAMES = ("E_avail x W", "q3", "sixteen cells", "muon bins")


# ---------- the changes
def energies(x):
    """q0, muon energy, and Q2 from the muon, of every event (columns pT, p_par, E_avail, q3, W in GeV)"""
    pt, pz, q3, w = (x[:, k].astype(float) for k in (0, 1, 3, 4))
    q0, e = np.sqrt(w * w + q3 * q3) - M, np.sqrt(pt * pt + pz * pz + MMU ** 2)
    return q0, e, 2 * (e + q0) * (e - pz) - MMU ** 2


def share_consistent(x):
    q0, _, q2 = energies(x)
    d = np.abs(np.maximum(q2, 0) - np.maximum(x[:, 3].astype(float) ** 2 - q0 ** 2, 0))
    ok = np.isfinite(d) & (x[:, 4] > 0)
    return float(np.mean(d[ok] <= np.maximum(1e-3, .01 * np.maximum(q2[ok], 0))))


def slow(kind, x):
    """+1 to -1, turning once and slowly with the muon's p_par or pT: no hadronic energy error is known that follows the muon like this"""
    k, at = TURN[kind]
    return np.cos(np.pi * np.interp(np.log(np.maximum(np.nan_to_num(x[:, k].astype(float)), 1e-3)), np.log(at), (0, .5, 1)))


def change(x, kind, c, rng=None):
    """the reconstructed values with one change; an event with W at 0 or an undefined value keeps its q3 and W"""
    if kind in ("none", "background"):
        return x
    y = np.array(x, float)
    q0, e, _ = energies(y)
    f = 1 + c * (rng.normal(size=len(y)) if kind == "spread" else slow(kind, y) if kind in TURN else 1.0)
    if kind in ("eavail", "both", "spread", "sham-p", "sham-t"):
        y[:, 2] *= f
    if kind == "eavail":
        return y
    if kind == "muon":
        y[:, :2] *= f
        e = np.sqrt(y[:, 0] ** 2 + y[:, 1] ** 2 + MMU ** 2)
    else:
        q0 = np.maximum(q0 * f, 0)
    q2 = np.maximum(2 * (e + q0) * (e - y[:, 1]) - MMU ** 2, 0)
    ok = np.isfinite(q0) & np.isfinite(q2) & (y[:, 4] > 0)
    y[:, 3] = np.where(ok, np.sqrt(np.where(ok, q2 + q0 * q0, 0)), y[:, 3])
    y[:, 4] = np.where(ok, np.sqrt(np.where(ok, np.maximum(M * M + 2 * M * q0 - q2, 0), 0)), y[:, 4])
    return y


# ---------- the search with the muon spectrum inside
def grid_pairs(a, b):
    i = np.arange(a * b).reshape(a, b)
    p = np.vstack([np.column_stack([i[1:].ravel(), i[:-1].ravel()]), np.column_stack([i[:, 1:].ravel(), i[:, :-1].ravel()])])
    return np.vstack([p, p[:, ::-1]])


def rows_of(who, J, w, S, box, mu):
    """sums per used bin of every set and factor, in units of the uncertainty"""
    A, Amu = T.matrix(box, who, w, J, S["nbox"]), T.matrix(mu, who, w, J, 224)
    r = {k: np.stack([A[b == i].sum(0) for i in np.flatnonzero(u)]) for k, (b, n, u) in S["sets"].items()}
    r["muon bins"] = Amu[S["um"]]
    return np.vstack([r[k] / S["sig"][k][:, None] for k in NAMES])


def best(S, f, true_mu, wr, box, mu, start=None):
    """factors m(muon bin) and x(joint bin), an event has their product. Every round solves for both at once with the product made linear around the present point, and goes only as far as the true misfit falls"""
    nx, mw = f["J"], np.where(true_mu >= 0, true_mu, 224)
    pairs = np.vstack([f["pairs"], grid_pairs(14, 16) + nx])
    share = np.concatenate([f["share"], np.bincount(mw, wr, 225) / wr.sum()])
    want = np.concatenate([S["y"][k] / S["sig"][k] for k in NAMES])
    ends = np.cumsum([0] + [len(S["y"][k]) for k in NAMES])
    at = lambda z: rows_of(f["who"], nx, wr * z[nx:][mw], S, box, mu)
    z = np.ones(nx + 225) if start is None else np.clip(np.exp(np.random.default_rng(start).normal(0, .12, nx + 225)), .7, 1.4)
    Bx = at(z)
    fold = Bx @ z[:nx]
    q, trace, slow = float(np.sum((fold - want) ** 2)), [], 0
    for _ in range(ROUNDS):
        B = np.hstack([Bx, rows_of(mw, 225, wr * z[f["who"]], S, box, mu)])
        P, new = T.Search(B, want + fold, share, pairs, z), z
        for wall in T.WALLS:
            new = P.solve(new, TIE, wall, STEPS)
        for t in (1, .5, .25, .1, .03):
            y = z + t * (new - z)
            By = at(y)
            fy = By @ y[:nx]
            qy = float(np.sum((fy - want) ** 2))
            if qy < q:
                break
        else:
            trace.append(round(q, 1))
            break
        slow = slow + 1 if qy > .99 * q else 0
        z, Bx, fold, q = y, By, fy, qy
        trace.append(round(q, 1))
        if slow == 2 or q < 1:
            break
    jump = T.Search(np.zeros((1, len(z))), np.zeros(1), share, pairs, 1.0).jump(z)
    if jump > T.JUMP * T.TOL:
        stop("a jump beyond the limit")
    X = {k: float(np.sum((fold - want)[a:b] ** 2)) for k, a, b in zip(NAMES, ends, ends[1:])}
    return {"Q": round(q, 1), "X": {k: round(v, 1) for k, v in X.items()}, "fits": all(X[k] <= S["L"][k] for k in NAMES), "Q after every round": trace, "ended": "slow" if slow == 2 else "reached" if q < 1 else "no better step" if len(trace) < ROUNDS else "all rounds used", "largest jump": round(jump, 3), **spread_of(z[f["who"]] * z[nx:][mw], wr)}


def spread_of(g, w):
    """the range of the events' factors (the product m x) and the share of the simulated weight outside 1/3 to 3"""
    return {"product, smallest and largest": [round(float(g.min()), 2), round(float(g.max()), 2)], "share outside 1/3 to 3, %": round(100 * float(w[(g < 1 / 3) | (g > 3)].sum() / w.sum()), 3)}


def wanted(S0, y):
    """S0 with the wanted sums y; uncertainties stay relative, as in T1l"""
    return {**S0, "y": y, "sig": {k: S0["err"][k] * np.abs(y[k]) for k in NAMES}}


def sums(H, S0, x, w):
    b = H.total(H.box(x), w)
    out = {k: H.total(m, b, n)[u] for k, (m, n, u) in S0["sets"].items()}
    out["muon bins"] = H.total(C.muon(H, x), w, 224)[S0["um"]]
    return out


def again(kind, q, done):
    return kind == "none" or q <= .5 * done["none +0.00"]["Q"]


def scan(H, S0, f, true_mu, ev, y_of, cases):
    """y_of(kind, c): the wanted sums for this case"""
    out = {}
    for kind, c in cases:
        t0, z = time.time(), change(ev["reco"], kind, c, np.random.default_rng(SEED))
        fit = lambda start: best(wanted(S0, y_of(kind, c)), f, true_mu, ev["wr"], H.box(z), C.muon(H, z), start)
        r = fit(None)
        if again(kind, r["Q"], out):                                     # a second search from a random start; the better one counts
            r2 = fit(SEED)
            both = [r["Q"], r2["Q"]]
            r = {**(r2 if r2["Q"] < r["Q"] else r), "Q from 1 and from a random start": both}
        out[f"{kind} {c:+.2f}"] = {**r, "seconds": round(time.time() - t0)}
        print(f"{kind} {c:+.2f}: done, {time.time() - t0:.0f} s", file=sys.stderr, flush=True)
    q = out["none +0.00"]["Q"]
    for r in out.values():
        r["gain"] = round(1 - r["Q"] / q, 3) if q > 0 else 0.0
    return out


# ---------- readings
def hits(cases):
    """the cases that make the counts possible: every X at most L. Shams apart"""
    ok = [k for k, r in cases.items() if r["fits"] and not k.startswith("none")]
    return [k for k in ok if not k.startswith("sham")], [k for k in ok if k.startswith("sham")]


def flexible(cases, found):
    """a sham does nearly as well as the best of the cases found"""
    return min(r["Q"] for k, r in cases.items() if k.startswith("sham")) < 2 * min(cases[k]["Q"] for k in found)


def control_reading(name, cases):
    kind, c = name
    found, shams = hits(cases)
    if cases["none +0.00"]["fits"]:
        return "invisible"
    if f"{kind} {c:+.2f}" not in found:
        return "the search doesn't work"
    if shams or flexible(cases, [f"{kind} {c:+.2f}"]):
        return "too flexible: a change that can't be the cause does nearly as well"
    others = sorted({k.split()[0] for k in found} - {kind})
    return "separable" if not others else "found, but also: " + ", ".join(others)


def reading(cases, control):
    if cases["none +0.00"]["fits"]:
        hidden = sorted(k for k, v in control.items() if v == "invisible")
        return "a spectrum gives our counts with the simulation as it is: the cause can be the method, or an error that the spectrum hides" + (" (invisible in the control: " + ", ".join(hidden) + ")" if hidden else "")
    found, shams = hits(cases)
    chance = "can't tell: a change that can't be the cause does nearly as well"
    if shams:
        return chance
    if found:
        if flexible(cases, found):
            return chance
        near = sorted({k.split()[0] for k in found if abs(float(k.split()[1])) <= SMALL.get(k.split()[0], -1) + 1e-9})
        if len(near) == 1 and control.get(near[0]) == "separable" and {k.split()[0] for k in found} == set(near):
            return "points to this change: " + near[0]
        if near:
            return "an error of this kind can explain it, which one is open: " + ", ".join(sorted({k.split()[0] for k in found}))
        return "only a change of a size without a known reason would do it: " + ", ".join(sorted({k.split()[0] for k in found}))
    gains = {k: r["gain"] for k, r in cases.items() if not k.startswith(("sham", "none"))}
    if max(gains.values()) >= .8:
        if flexible(cases, [max(gains, key=gains.get)]):
            return chance
        return "reduces the misfit most, but doesn't explain it: " + ", ".join(sorted({k.split()[0] for k, v in gains.items() if v >= .8}))
    return "no simple change of this kind explains it" if max(gains.values()) < .5 else "can't tell"


# ---------- runs
def prepare(H, R, h, t, rows):
    sets, err, L, _ = T.sets_of(H, R, h, rows)
    um = t["minerva_N"] >= T.FEW
    err["muon bins"] = (np.sqrt(t["minerva_N"] + t["minerva_VB"] + t["minerva_VFW"]) / np.maximum(t["minerva_FW"], 1e-9))[um]
    L["muon bins"] = F.limit(int(um.sum()))
    return {"sets": sets, "err": err, "L": L, "um": um, "nbox": H.NBOX}


def control(H, S0, ev, bk, gen, true_mu):
    """made-up counts: the changed signal with another spectrum plus the changed background. Every case then subtracts its own background, as with our counts"""
    g = T.plant(H, gen)["P5"]
    f, out, words = T.fineness(H, gen, ev["wr"], ev["wr"], H.box(ev["reco"]), 2), {}, {}
    for kind, c in PLANTED:
        s, b = sums(H, S0, change(ev["reco"], kind, c), ev["wr"] * g), sums(H, S0, change(bk["bkg_reco"], kind, c), bk["bkg_w"])
        r = scan(H, S0, f, true_mu, ev, minus_background(H, S0, bk, {k: s[k] + b[k] for k in NAMES}), MIDDLE)
        out[f"planted {kind} {c:+.2f}"], words[kind] = r, control_reading((kind, c), r)
    return {"passed": "the search doesn't work" not in words.values(), "kinds": words, "cases": out}


def minus_background(H, S0, bk, N):
    def y_of(kind, c):
        b = sums(H, S0, change(bk["bkg_reco"], kind, c, np.random.default_rng(SEED + 1)), bk["bkg_w"] * (c if kind == "background" else 1.0))
        return {k: N[k] - b[k] for k in NAMES}
    return y_of


def counts(H, S0, ev, bk, gen, true_mu, con):
    y_of = minus_background(H, S0, bk, sums(H, S0, ev["measured"], np.ones(len(ev["measured"]))))
    box = H.box(ev["reco"])
    first = scan(H, S0, T.fineness(H, gen, ev["wr"], ev["wr"], box, 2), true_mu, ev, y_of, CASES)
    top = [("none", 0.0)] + [max(((k, c) for k, c in CASES if k == q), key=lambda v: first[f"{v[0]} {v[1]:+.2f}"]["gain"]) for q in ("eavail", "q0", "both", "muon", "spread", "background")]
    second = scan(H, S0, T.fineness(H, gen, ev["wr"], ev["wr"], box, 4), true_mu, ev, y_of, top)
    return {"reading": reading(first, con), "invisible in the control, so not excluded": [k for k, v in con.items() if v == "invisible"], "control": con, "fineness 2": first, "fineness 4, no reading of its own": second}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    q = p.add_mutually_exclusive_group(required=True)
    q.add_argument("--control", action="store_true")
    q.add_argument("--counts", metavar="CONTROL.json")
    a = p.parse_args(argv)
    path = os.path.join(HERE, a.out + ".json")
    if a.out != os.path.basename(a.out) or os.path.lexists(path):
        stop("--out is a new name without a path")
    sha = lambda f: hashlib.sha256(open(f, "rb").read()).hexdigest()
    head = {"status": "PRELIMINARY", "program_sha256": sha(os.path.abspath(__file__)), "rules_sha256": sha(os.path.join(HERE, "C1-RULES.md"))}
    con = None
    if a.counts:
        con = json.load(open(os.path.join(HERE, os.path.basename(a.counts))))
        if con.get("schema") != "science-c1-control/1" or con.get("passed") is not True or any(con[k] != head[k] for k in ("program_sha256", "rules_sha256")):
            stop("no passed control by this program and these rules")
    for k, v in C.SHA.items():
        if C.sha(k) != v:
            stop(f"{k}: another sha256")
    H, R = C.module("hist_h"), C.module("read_h")
    ev, bk, _ = H.load()
    with np.load(H.FILES["events"], allow_pickle=False) as z:
        gen = z["MCgen"][ev["pick"]]
    good = {"signal": share_consistent(ev["reco"]), "background": share_consistent(bk["bkg_reco"])}
    if min(good.values()) < .999:
        stop(f"check 0: q0, q3, W and the muon don't belong together: {good}")
    T1G = os.path.join(HERE, "../t1g")
    h, t = (dict(np.load(os.path.join(T1G, x), allow_pickle=False)) for x in ("../t1h/hist-h-1.npz", "../t1/hist-1.npz"))
    S0 = prepare(H, R, h, t, list(csv.DictReader(open(os.path.join(T1G, "../t1h/in/cells.csv")))))
    true_mu = C.muon(H, gen)
    res = {"schema": "science-c1-control/1", **control(H, S0, ev, bk, gen, true_mu)} if a.control else {"schema": "science-c1/1", **counts(H, S0, ev, bk, gen, true_mu, con["kinds"])}
    text = json.dumps({**res, **head, "check 0: share of events whose q0, q3, W and muon belong together": good, "share of events with W at 0 or undefined, unchanged in q3 and W and not in check 0": {k: float(np.mean(~(x[:, 4] > 0))) for k, x in (("signal", ev["reco"]), ("background", bk["bkg_reco"]))}, "limits L": S0["L"]}, indent=1)
    with open(path, "x") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
