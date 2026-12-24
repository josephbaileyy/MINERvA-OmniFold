#!/usr/bin/env python3
"""Reads the output of the first NERSC job (form "first"): T1j (our data), C0 (control) and B4 (fake data). Rules: T1g-RULES.md and T1g-RULES-ADD-1.md beside this file.

    ~/venv-parity/bin/python -I read_c.py --runs DIR --sums SHA256SUMS --sums-sha S --check CHECK.json --check-sha S --code-sha S --out NAME

Opens only the products named in PRODUCTS in DIR, each after its sha256 was found in SUMS, and lists no folder. Everything it needs to know beforehand
is in the rules; B1, B2, B3 and B5 were dropped by the director (no suitable truth), so every sentence says that the method alone wasn't tested.
Writes NAME.json and prints it. No sum is written, and no value of a single bin with fewer than 1000 counts.
"""
import argparse, csv, hashlib, importlib.util, itertools, json, os, sys
import numpy as np
from scipy.optimize import lsq_linear, minimize
from scipy.stats import chi2

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = HERE                                                          # only the tests write somewhere else
SHA = {"T1g-RULES.md": "41ee50bfe5ee16ff1e9d056cf8823ceff2b1feda5469c800bc8ce8d5ded05726", "T1g-RULES-ADD-1.md": "370eb03670b5e17edab2e5c1d0b7c17eec5f2c2f8357109609eda9ad3233d966", "../t1h/hist_h.py": "553c038a1357fc87dbdf314a1bca86ac7ab5670c30dbdf5b3c1afff004d973a2",
       "../t1h/read_h.py": "4e5a30685b64371f66c8f2b185553fc71af6e832aa9a6810fc3be5ffb25293a7", "../t1h/hist-h-1.npz": "605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf",
       "../t1/hist-1.npz": "c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901", "../t1h/in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017"}
SPECIES, SIGNS, RECOIL = ("proton", "meson", "em", "other"), ("m1", "p1"), ("recoil_m4", "recoil_p4")
EIGHT = [f"{s}_{d}" for s in SPECIES for d in SIGNS]
XTALK = ["xtalk_m1", "xtalk_p1"]
PRODUCTS = ["A_zero", *(f"A_{v}" for v in EIGHT + XTALK), "C0", *(f"B4_{v}" for v in EIGHT), *(f"B4_{v}" for v in RECOIL)]
SETS, MAIN, FIVE = ("sixteen cells", "E_avail x W", "muon bins"), ("sixteen cells", "E_avail x W"), ("R02", "R03", "R07", "R10", "R11")
FEW, SEED, PATTERNS, HALF, BLIND, SMALL_K = 1000, 20261224, 2000, .5, .9, .25
SOURCE = {"other": "size from MINERvA's files, no measurement known", "xtalk": "size from MINERvA's files, no measurement known", "recoil": "size: our own choice"}
ALONE = "The method alone wasn't tested here and could produce the misfit too."
UNTESTED = "Untested: neutrons, random noise in the fake data, response errors that depend on energy, resolution, muon response, shape of the simulated background."


def stop(text):
    sys.exit("STOP " + text)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def module(name):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, f"../t1h/{name}.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# ---------- the measure
def misfit(y, f):
    return y / (f * y.sum() / f.sum()) - 1


def size(m, e):
    return float(np.sum((m / e) ** 2))


def limit(n):
    return float(chi2.isf(.0027, n))


class Sets:
    """the three sets of bins; the used bins and the errors come from our data with the normal response"""

    def __init__(self, H, R, rows, zero):
        b16, self.cells, _ = R.grids(rows)[0]["sixteen"]
        ix = np.indices(H.SHAPE).reshape(5, -1)
        self.shape, self.b16, self.maps = H.SHAPE, b16, {"sixteen cells": (b16, 16), "E_avail x W": (ix[2] * 6 + ix[4], 42)}
        self.data_box = zero["data_box"]
        self.use = {k: self.add(zero, "data", k, True) >= FEW for k in MAIN}
        self.use["muon bins"] = zero["data_muon"] > 0
        a = lambda n, k: self.add(zero, n, k)
        self.e = {k: np.sqrt(a("data", k) + a("bkg2", k) + a("reco_push2", k)) / a("reco_push", k) for k in SETS}
        self.L = {k: limit(int(self.use[k].sum())) for k in SETS}
        if not all(self.use["sixteen cells"]):
            stop("one of the sixteen cells has fewer than 1000 counts")

    def add(self, p, name, k, whole=False):
        """a sum of product p in set k, last iteration if there are several"""
        v = np.asarray(p[f"{name}_{'muon' if k == 'muon bins' else 'box'}"], float)
        v = v[-1] if v.ndim == 2 else v
        if k != "muon bins":
            b, n = self.maps[k]
            v = np.bincount(b[b >= 0], v[b >= 0], n)
        return v if whole else v[self.use[k]]

    def patterns(self, k, X):
        """PATTERNS random smooth misfits of size X: normal random numbers, one per bin, smoothed with exp(-d^2 / 2), total taken out"""
        rng = np.random.default_rng(SEED)
        shape = {"sixteen cells": self.shape, "E_avail x W": (7, 6), "muon bins": (14, 16)}[k]
        z = rng.normal(size=(PATTERNS, *shape))
        for a, n in enumerate(shape):
            d = np.arange(n)[:, None] - np.arange(n)[None, :]
            z = np.moveaxis(np.tensordot(z, np.exp(-d ** 2 / 2), axes=([a + 1], [0])), -1, a + 1)
        z = z.reshape(PATTERNS, -1)
        if k == "sixteen cells":
            keep, w = self.b16 >= 0, self.data_box
            up = np.stack([np.bincount(self.b16[keep], (v * w)[keep], 16) for v in z])
            z = up / np.bincount(self.b16[keep], w[keep], 16)
        else:
            z = z[:, self.use[k]]
        w = 1 / self.e[k] ** 2
        n = self.weight[k]
        z = z - (z @ n)[:, None] / n.sum()
        return z * np.sqrt(X / (z ** 2 @ w))[:, None]


# ---------- the combination of the four particles
def fit(m, D, e, top):
    """z within +-top that makes m + sum z D smallest; the share of m's X that goes away"""
    z = lsq_linear((D / e).T, -m / e, bounds=(-top, top), method="bvls").x if len(D) else np.zeros(0)
    return z, 1 - size(m + z @ D if len(D) else m, e) / size(m, e)


def fit_square(m, D, K, sign, e, top):
    """the same with the square term, m + sign * sum(z D + z^2 K); D is given as in fit (sign included), started from every corner, the middle and the linear answer"""
    f = lambda z: size(m + z @ D + sign * (z ** 2) @ K, e)
    first = fit(m, D, e, top)[0]
    starts = [first] + [np.array(c, float) for c in itertools.product((-top, 0, top), repeat=len(D))]
    best = min((minimize(f, s, method="L-BFGS-B", bounds=[(-top, top)] * len(D)) for s in sorted(starts, key=f)[:12]), key=lambda o: o.fun)
    return best.x, 1 - best.fun / size(m, e)


def word(share, c95, c99):
    if c99 > BLIND:
        return "can't tell"
    if share >= max(HALF, c99):
        return "explains at least half"
    if share >= c99:
        return "explains a part"
    return "no sign" if share < c95 else "can't tell"


def seen(c95):
    """what "no sign" leaves open (addendum 1)"""
    if c95 is None:
        return "the four changes are too small to matter here"
    text = f"a share of up to about {100 * c95:.0f}% can't be told apart from chance"
    return text + (", so this view says very little: it wouldn't have recognised a response that explains half" if c95 > HALF else "")


def combine(S, k, m0, base, up, down, sign):
    """one test in one set. m0: our data's misfit; base, up, down: misfits without a change and with each particle's; sign +1 for T1j, -1 for B4"""
    e, L = S.e[k], S.L[k]
    D = {s: (up[s] - down[s]) / 2 for s in SPECIES}
    K = {s: (up[s] + down[s]) / 2 - base for s in SPECIES}
    small = [s for s in SPECIES if size(D[s], e) < L]
    rest = [s for s in SPECIES if s not in small]
    bent = {s: round(float(np.sqrt(size(K[s], e) / size(D[s], e))), 3) for s in rest}
    out = {"particles left out as too small": small, "how far the changes don't add up (at most 0.25)": bent}
    if not rest:
        return {**out, "reading": "no sign", "share explained": 0.0, "z": {}, "what no sign leaves open": seen(None)}
    if any(v > SMALL_K for v in bent.values()):
        return {**out, "reading": "not read: the changes don't add up (control 5)", "z": {}}
    A, B = np.stack([sign * D[s] for s in rest]), np.stack([K[s] for s in rest])
    z, share = fit(m0, A, e, 2.0)
    chance = np.array([fit(p, A, e, 2.0)[1] for p in S.patterns(k, size(m0, e))])
    c95, c99 = (float(np.quantile(chance, q)) for q in (.95, .99))
    zs, shares = fit_square(m0, A, B, sign, e, 2.0)
    r, rs = word(share, c95, c99), word(shares, c95, c99)
    one = fit(m0, A, e, 1.0)
    name = lambda v: {s: round(float(x), 2) for s, x in zip(rest, v)}
    if r == rs == "no sign":
        out["what no sign leaves open"] = seen(c95)
    return {**out, "reading": r if r == rs else "can't tell", "share explained": round(share, 4), "chance: 95% and 99% of smooth patterns stay below": [round(c95, 4), round(c99, 4)], "z": name(z),
            "z at the limit of 2": [s for s, x in zip(rest, z) if abs(abs(x) - 2) < 1e-6], "with the square term: reading, share, z": [rs, round(shares, 4), name(zs)],
            "with at most one standard deviation: share, z": [round(one[1], 4), name(one[0])], "X before and after": [round(size(m0, e), 1), round((1 - share) * size(m0, e), 1)],
            "_raw": {"z": dict(zip(rest, z)), "A": dict(zip(rest, A))}}


def agree(a, b):
    """do the z of T1j and B4 agree? only particles that are in both"""
    both = [s for s in SPECIES if s in a and s in b]
    return bool(both) and all(abs(a[s] - b[s]) <= 1 and not (a[s] * b[s] < 0 and min(abs(a[s]), abs(b[s])) > .5) for s in both)


def sentence(T, B, crossed, z_agree):
    """T, B: readings of T1j and B4 per main set (None: not read); crossed: share in E_avail x W with the z of the sixteen cells, per test; z_agree: per main set"""
    if any(x is None for x in (T, B)):
        return "No main sentence: a part is missing or its control failed."
    if any(v == "blind" for v in (*T.values(), *B.values())):
        return "No main sentence about the response: chance alone can explain more than 90% in one of the two main sets."
    if any(v.startswith("not read") for v in (*T.values(), *B.values())):
        return "No main sentence: the combination couldn't be read in one of the two main sets."
    if len(set(T.values())) > 1 or len(set(B.values())) > 1:
        return "No main sentence: the two main sets read differently. Each set is described."
    t, b, E, P, N = T[MAIN[0]], B[MAIN[0]], "explains at least half", "explains a part", "no sign"
    if (t == E and crossed["T1j"] < HALF) or (b == E and crossed["B4"] < HALF):
        return "No main sentence: the changes found in the sixteen cells don't explain at least half in E_avail x W."
    if (t == b == P or (E in (t, b) and N not in (t, b))) and not all(z_agree.values()):
        return "No main sentence: the changes z of T1j and B4 don't agree."
    if t == b == E:
        return "A wrong hadron response can explain at least half of the misfit, with changes of the size z."
    if {t, b} == {E, N}:
        return "Contradiction about the response: the two views don't agree. Can't tell."
    if E in (t, b):
        return "A hint of the response, not more."
    if t == b == P:
        return "A wrong response can explain a part."
    if t == b == N:
        return "The four particles within two standard deviations explain no more of the misfit than chance patterns would."
    return "Can't tell."


# ---------- reading
def run(H, R, rows, P, t1h, t1):
    S = Sets(H, R, rows, P["A_zero"])
    S.weight = {k: S.add(P["A_zero"], "data", k) - S.add(P["A_zero"], "bkg", k) for k in SETS}
    mine = lambda n, k: misfit(S.add(P[n], "data", k) - S.add(P[n], "bkg", k), S.add(P[n], "reco_push", k))
    fake = lambda n, k: misfit(S.add(P[n], "reco_fake", k), S.add(P[n], "reco_push", k))
    old = {"data_box": t1h["N"], "bkg_box": t1h["B"], "reco_push_box": t1h["F"], "data_muon": t1["minerva_N"], "bkg_muon": t1["minerva_B"], "reco_push_muon": t1["minerva_FW"]}
    m0, out = {k: mine("A_zero", k) for k in SETS}, {}
    known = {k: misfit(S.add(old, "data", k) - S.add(old, "bkg", k), S.add(old, "reco_push", k)) for k in SETS}
    c2 = {k: float(np.sqrt(size(m0[k] - known[k], S.e[k]) / size(known[k], S.e[k]))) for k in SETS}
    carries = max(c2.values()) <= .1
    out["control 2: difference from T1h and T1, % (at most 10)"] = {k: round(100 * v, 2) for k, v in c2.items()}
    out["holds"] = "also for T1h's result" if carries else "FOR THESE FILES ONLY: our misfit here isn't T1h's (control 2)"
    has = lambda names: all(n in P for n in names)
    why = {}
    if not has([f"A_{v}" for v in EIGHT]):
        why["T1j"] = "not read: a result is missing"
    if "C0" not in P:
        why["B4"] = "not read: the control C is missing"
    else:
        c = P["C0"]
        for x in ("box", "muon"):
            if not np.allclose(c[f"reco_fake_{x}"], c[f"reco_true_{x}"], rtol=1e-9, atol=0):
                why["B4"] = "not read: a perfect unfolding doesn't give the fake counts (control 4)"
        X = {k: size(fake("C0", k), S.e[k]) for k in SETS}
        out["control 3: X of C, limit"] = {k: [round(X[k], 2), round(S.L[k], 1)] for k in SETS}
        if any(X[k] > S.L[k] for k in SETS):
            why["B4"] = "not read: the control C doesn't fit (control 3)"
        elif "B4" not in why and not has([f"B4_{v}" for v in EIGHT]):
            why["B4"] = "not read: a result is missing"
    tests = {}
    for name, get, base, sign in (("T1j", lambda v, k: mine(f"A_{v}", k), "A_zero", 1), ("B4", lambda v, k: fake(f"B4_{v}", k), "C0", -1)):
        if name in why:
            tests[name] = None
            continue
        b = m0 if name == "T1j" else {k: fake("C0", k) for k in SETS}
        tests[name] = {k: combine(S, k, m0[k], b[k], {s: get(f"{s}_p1", k) for s in SPECIES}, {s: get(f"{s}_m1", k) for s in SPECIES}, sign) for k in SETS}
    crossed, words = {}, {}
    for name, r in tests.items():
        if r is None:
            words[name] = None
            continue
        a, b = (r[k].get("_raw") for k in MAIN)
        if a:                                               # the z of the sixteen cells, unchanged, in E_avail x W; a particle that is too small there still counts
            g = (lambda v: mine(f"A_{v}", MAIN[1])) if name == "T1j" else (lambda v: fake(f"B4_{v}", MAIN[1]))
            s = 1 if name == "T1j" else -1
            m = m0[MAIN[1]] + sum(z * s * (g(f"{q}_p1") - g(f"{q}_m1")) / 2 for q, z in a["z"].items())
            crossed[name] = 1 - size(m, S.e[MAIN[1]]) / size(m0[MAIN[1]], S.e[MAIN[1]])
        else:
            crossed[name] = 0.0
        key = "chance: 95% and 99% of smooth patterns stay below"
        words[name] = {k: "blind" if key in r[k] and r[k][key][1] > BLIND else r[k]["reading"] for k in MAIN}
    z_agree = {k: bool(tests["T1j"] and tests["B4"]) and agree(tests["T1j"][k].get("_raw", {"z": {}})["z"], tests["B4"][k].get("_raw", {"z": {}})["z"]) for k in MAIN}
    main = sentence(words["T1j"], words["B4"], crossed, z_agree)
    used = {s for r in tests.values() if r for k in MAIN for s in r[k]["z"]}
    open_ = [f"{n}, {k}: {r[k]['what no sign leaves open']}." for n, r in tests.items() if r for k in MAIN if "what no sign leaves open" in r[k]]
    out["MAIN SENTENCE"] = " ".join([main, *open_, ALONE, UNTESTED] + ([f"Other: {SOURCE['other']}."] if "other" in used else []) + ([] if carries else ["This holds for these files only, not for T1h's result."]))
    limits = [f"{n}, {k}: {', '.join(r[k]['z at the limit of 2'])}" for n, r in tests.items() if r for k in SETS if r[k].get("z at the limit of 2")]
    out["z at the limit of two standard deviations"] = limits or "none"
    out["the changes of the sixteen cells, unchanged in E_avail x W: share explained"] = {k: round(v, 4) for k, v in crossed.items()}
    out["z of T1j and B4 agree"] = z_agree
    out["muon bins, on their own"] = {n: r["muon bins"]["reading"] if r else why[n] for n, r in tests.items()}
    out["tests"] = {n: {k: {a: b for a, b in v.items() if a != "_raw"} for k, v in r.items()} if r else why[n] for n, r in tests.items()}
    i5 = [S.cells.index(c) for c in FIVE]
    single = {}
    for n in PRODUCTS:
        if n not in P:
            single[n] = "missing"
            continue
        a = n.startswith("A_")
        m = {k: (mine if a else fake)(n, k) for k in SETS}
        y = S.add(P[n], "data", "E_avail x W").sum() - S.add(P[n], "bkg", "E_avail x W").sum() if a else S.add(P[n], "reco_fake", "E_avail x W").sum()
        single[n] = {"X": {k: round(size(m[k], S.e[k]), 1) for k in SETS}, "misfit, % in " + ", ".join(FIVE): [round(100 * float(m["sixteen cells"][i]), 2) for i in i5],
                     "total against the fold, %": round(100 * float(y / S.add(P[n], "reco_push", "E_avail x W").sum() - 1), 3)}
        for w, text in SOURCE.items():
            if w in n:
                single[n]["size"] = text
    out["every response alone, no reading"] = single
    out["limits L"] = {k: round(S.L[k], 1) for k in SETS}
    out["dropped"] = "B1, B2, B3 and B5: no suitable truth (T1l), decided by the director on 23 December 2026"
    return out


def load(runs, check, sums, code):
    """the products, each only with the sha256 in sums and the right record"""
    if check.get("schema") != "cause-run/1" or check.get("form") != "first":
        stop("not the output of the first form")
    if check.get("pass") is not True:
        stop("the job's own check failed: " + "; ".join(check.get("failed", [])))
    P, seen = {}, {}
    for n in PRODUCTS:
        path = os.path.join(runs, n + ".npz")
        if n + ".npz" not in sums:
            if os.path.lexists(path):
                stop(f"{n}: there is a file, but it isn't in the list of sha256")
            continue
        if sha(path) != sums[n + ".npz"]:
            stop(f"{n}: another sha256")
        with np.load(path, allow_pickle=False) as z:
            p = {k: z[k] for k in z.files}
        meta = json.loads(str(p.pop("meta")))
        if meta["schema"] != "cause-run/1" or meta["product"] != n or meta["task"]["id"] != n:
            stop(f"{n}: another record")
        if not all(np.all(np.isfinite(v)) for v in p.values()):
            stop(f"{n}: a value that isn't finite")
        if meta["code_sha256"].get("nd-unfolding/cause_run/cause_run.py") != code:
            stop(f"{n}: made by another program")
        for what in ("code_sha256", "input_sha256"):                 # every step names the files it used itself; the same file must have the same sha256 everywhere
            for k, v in meta[what].items():
                if seen.setdefault((what, k), v) != v:
                    stop(f"{n}: another version of {k} than in the other products")
        P[n] = p
    if "A_zero" not in P:
        stop("our data with the normal response are missing: nothing can be read")
    return P


def main(argv=None):
    p = argparse.ArgumentParser()
    for a in ("--runs", "--sums", "--sums-sha", "--check", "--check-sha", "--code-sha", "--out"):
        p.add_argument(a, required=True)
    a = p.parse_args(argv)
    if a.out != os.path.basename(a.out) or os.path.lexists(os.path.join(OUT, a.out + ".json")):
        stop("--out is a new name without a path")
    for k, v in SHA.items():
        if sha(os.path.join(HERE, k)) != v:
            stop(f"{k}: another sha256")
    if sha(a.sums) != a.sums_sha:
        stop("the list of sha256 is another one")
    sums = {os.path.basename(x.split(maxsplit=1)[1].strip().lstrip("*")): x.split()[0] for x in open(a.sums) if x.strip()}
    if sha(a.check) != a.check_sha:
        stop("the job's check has another sha256")
    P = load(a.runs, json.load(open(a.check)), sums, a.code_sha)
    H, R = module("hist_h"), module("read_h")
    n = lambda x: dict(np.load(os.path.join(HERE, x), allow_pickle=False))
    out = {"schema": "science-t1g-read/1", "status": "PRELIMINARY", "program_sha256": sha(os.path.abspath(__file__)), "rules_sha256": SHA["T1g-RULES.md"], "addendum_1_sha256": SHA["T1g-RULES-ADD-1.md"], "sums_sha256": a.sums_sha,
           **run(H, R, list(csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv")))), P, n("../t1h/hist-h-1.npz"), n("../t1/hist-1.npz"))}
    text = json.dumps(out, indent=1)
    with open(os.path.join(OUT, a.out + ".json"), "x") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
