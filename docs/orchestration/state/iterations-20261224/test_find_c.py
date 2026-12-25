#!/usr/bin/env python3
"""Tests of find_c.py on made-up events:  ~/venv-parity/bin/python -I test_find_c.py   (opens no event file)"""
import csv, importlib.util, os, sys
import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("find_c", os.path.join(HERE, "find_c.py"))
Q = importlib.util.module_from_spec(s)
s.loader.exec_module(Q)
H, R = Q.C.module("hist_h"), Q.C.module("read_h")
bad = n = 0


def check(name, ok, more=""):
    global bad, n
    n += 1
    bad += not ok
    print("ok   " if ok else "FAIL ", name, more, flush=True)


rng = np.random.default_rng(3)


def event(pt, pz, ea, q0):
    e = np.sqrt(pt ** 2 + pz ** 2 + Q.MMU ** 2)
    q2 = np.maximum(2 * (e + q0) * (e - pz) - Q.MMU ** 2, 0)
    return np.column_stack([pt, pz, ea, np.sqrt(q2 + q0 ** 2), np.sqrt(np.maximum(Q.M ** 2 + 2 * Q.M * q0 - q2, 0))])


K = 1_500_000
pt, pz = np.minimum(rng.gamma(2.2, .28, K), 4.4), np.clip(rng.normal(6, 2.2, K), 1.6, 30)
base = pt ** 2 / 1.9                                                                       # near the quasi-elastic energy transfer
q0 = base + rng.exponential(.9, K) * (rng.random(K) < .75)
ea = np.maximum(q0 * rng.beta(5, 2, K), 0)
true = event(pt, pz, ea, q0)
r = lambda a: rng.normal(1, a, K)
sm = r(.12)
reco = event(pt * r(.03), pz * r(.03), ea * sm * r(.10), q0 * sm * r(.08))
ev = {"reco": reco, "wr": np.full(K, 1.0)}

# ---------- the changes
a = Q.change(reco, "eavail", .05)
check("eavail: only E_avail moves, by 5%", np.array_equal(a[:, [0, 1, 3, 4]], reco[:, [0, 1, 3, 4]]) and np.allclose(a[:, 2], 1.05 * reco[:, 2]))
good = reco[:, 4] > .3
q = Q.energies(reco)[0]
a = Q.change(reco, "q0", -.05)
check("q0: q0 calculated from the new q3 and W is 5% lower; muon and E_avail stay", np.allclose(Q.energies(a)[0][good & (a[:, 4] > 0)], .95 * q[good & (a[:, 4] > 0)], atol=1e-9) and np.array_equal(a[:, :3], reco[:, :3]))
check("q0: the same as an event built with 5% less q0", np.allclose(a[good], event(reco[:, 0], reco[:, 1], reco[:, 2], .95 * q)[good], atol=1e-9))
b = Q.change(reco, "both", .05)
check("both: E_avail and q0", np.allclose(b[:, 2], 1.05 * reco[:, 2]) and np.allclose(b[good], event(reco[:, 0], reco[:, 1], 1.05 * reco[:, 2], 1.05 * q)[good], atol=1e-9))
m = Q.change(reco, "muon", .02)
check("muon: momentum up, q0 and E_avail stay, q3 and W follow", np.allclose(m[good], event(1.02 * reco[:, 0], 1.02 * reco[:, 1], reco[:, 2], q)[good], atol=1e-9))
check("none and background change nothing", Q.change(reco, "none", 0) is reco and Q.change(reco, "background", 2.0) is reco)
z = reco[:5].copy()
z[0, 4], z[1, 3:] = 0, np.nan
check("W at 0 or undefined: q3 and W stay", np.array_equal(Q.change(z, "q0", .1)[:2, 3:], z[:2, 3:], equal_nan=True))
for kind, col, mid in (("sham-p", 1, 5), ("sham-t", 0, .6)):
    v = Q.change(reco, kind, .05)
    f = np.divide(v[:, 2], reco[:, 2], out=np.ones(K), where=reco[:, 2] > 0) - 1
    lo, hi, at = reco[:, col] < .6 * mid, reco[:, col] > 1.8 * mid, np.abs(reco[:, col] / mid - 1) < .01
    check(f"{kind}: up at small, down at large muon momentum, zero in the middle, never beyond 5%", f[lo & (reco[:, 2] > 0)].mean() > .02 and f[hi].mean() < -.02 and abs(f[at].mean()) < .002 and abs(f).max() <= .05 + 1e-9, (round(f[lo].mean(), 3), round(f[hi].mean(), 3)))
    check(f"{kind}: q0 follows with the same factor", np.allclose(Q.energies(v)[0][good & (v[:, 4] > 0) & (reco[:, 2] > 0)], (q * (1 + f))[good & (v[:, 4] > 0) & (reco[:, 2] > 0)], atol=1e-6))
check("check 0: right for events that belong together, wrong otherwise", Q.share_consistent(reco) > .999 and Q.share_consistent(np.column_stack([reco[:, :3], 1.1 * reco[:, 3], reco[:, 4]])) < .5)
check("36 cases and 16 in the control, each once", len(Q.CASES) == len(set(Q.CASES)) == 36 and len(set(Q.MIDDLE)) == 16 and set(Q.MIDDLE) <= set(Q.CASES))

# ---------- the search on made-up events
box, mu = H.box(reco), Q.C.muon(H, reco)
tot, w = (lambda i, k=1176: H.total(i, None, k)), ev["wr"]
big = 3.0                                                                                       # the made-up counts are as exact as three times as many events
h = {"N": big * tot(box), "B": 0 * tot(box), "VB": 0 * tot(box), "F": big * tot(box), "VF": big * tot(box)}
t = {"minerva_N": big * tot(mu, 224), "minerva_VB": 0 * tot(mu, 224), "minerva_FW": big * tot(mu, 224), "minerva_VFW": big * tot(mu, 224)}
S0 = Q.prepare(H, R, h, t, list(csv.DictReader(open(os.path.join(HERE, "../t1h/in/cells.csv")))))
true_mu, gen = Q.C.muon(H, true), true.astype(np.float32)
fine = Q.T.fineness(H, gen, w, w, box, 2)
g = Q.T.plant(H, gen)["P5"]
y = Q.sums(H, S0, reco, w * g)
out = Q.best(Q.wanted(S0, y), fine, true_mu, w, box, mu)
check("another spectrum, nothing changed: found, every set fits", out["fits"], (out["Q"], round(sum(S0["L"].values()))))
check("the misfit falls from round to round", all(b <= a * 1.001 for a, b in zip(out["Q after every round"], out["Q after every round"][1:])), out["Q after every round"][:8])
cases = [("none", 0.0), ("q0", -.05), ("eavail", .05), ("muon", .02)]
y = Q.sums(H, S0, Q.change(reco, "q0", -.05), w * g)
r1 = Q.scan(H, S0, fine, true_mu, ev, lambda *_: y, cases)
print("        planted q0 -5%:", {k: (v["Q"], v["gain"]) for k, v in r1.items()})
check("planted q0 -5%: this case fits", r1["q0 -0.05"]["fits"])
for kind, c, more in (("both", .10, [("both", .10), ("sham-p", -.05), ("sham-t", .05)]),):
    y2 = Q.sums(H, S0, Q.change(reco, kind, c), w * g)
    r2 = Q.scan(H, S0, fine, true_mu, ev, lambda *_: y2, [("none", 0.0)] + more)
    print(f"        planted {kind} {c:+.2f}:", {k: (v["Q"], v["fits"], v.get("Q from 1 and from a random start")) for k, v in r2.items()})
    if more:
        check("planted both +10%: the right one fits", r2["both +0.10"]["fits"])
bk = {"bkg_reco": reco[:200000], "bkg_w": np.full(200000, .5)}
sig, bg = (Q.sums(H, S0, *v) for v in ((reco, w * g), (bk["bkg_reco"], bk["bkg_w"])))
y_of = Q.minus_background(H, S0, bk, {k: sig[k] + bg[k] for k in Q.NAMES})
check("control: the background is added and subtracted again; x 0.5 leaves half of it", all(np.allclose(y_of("none", 0.)[k], sig[k]) and np.allclose(y_of("background", .5)[k], sig[k] + .5 * bg[k]) for k in Q.NAMES))
a, v = np.array([.2, 1., 4.]), np.array([1., 7., 2.])
check("range of the product and share outside", Q.spread_of(a, v) == {"product, smallest and largest": [.2, 4.], "share outside 1/3 to 3, %": 30.})
again = Q.scan(H, S0, fine, true_mu, ev, lambda *_: y, cases[:1])
check("the same run gives the same numbers", all(again[k]["Q"] == r1[k]["Q"] for k in again))
check("no sum in the output, only misfits", set(r1["none +0.00"]) == {"Q", "X", "fits", "Q after every round", "ended", "largest jump", "seconds", "gain", "product, smallest and largest", "share outside 1/3 to 3, %", "Q from 1 and from a random start"})

# ---------- readings
def mk(none=1000., fits=False, sham=900., **k):                                                   # name_m05=(Q, fits)
    one = lambda q, ok: {"Q": q, "gain": 1 - q / none, "fits": ok}
    return {"none +0.00": one(none, fits), "sham-p +0.05": one(sham, sham < 100), **{a.replace("_m", " -0.").replace("_p", " +0."): one(*v) for a, v in k.items()}}


sep = {"q0": "separable", "both": "separable", "eavail": "invisible"}
Y, N_ = True, False
rows = [(mk(fits=Y, q0_m05=(10., Y)), "a spectrum gives our counts with the simulation as it is: the cause can be the method, or an error that the spectrum hides (invisible in the control: eavail)"), (mk(q0_m05=(150., Y)), "points to this change: q0"), (mk(eavail_p05=(150., Y)), "an error of this kind can explain it, which one is open: eavail"),
        (mk(muon_p02=(90., Y)), "an error of this kind can explain it"), (mk(spread_p05=(90., Y)), "an error of this kind can explain it"), (mk(q0_m05=(150., Y), both_m02=(180., Y)), "an error of this kind can explain it, which one is open: both, q0"),
        (mk(q0_m05=(150., Y), both_p10=(180., Y)), "an error of this kind can explain it, which one is open: both, q0"), (mk(q0_m10=(150., Y), q0_m05=(400., N_)), "only a change of a size without a known reason would do it: q0"),
        (mk(background_p50=(100., Y)), "only a change of a size without a known reason would do it: background"), (mk(q0_m05=(150., N_)), "reduces the misfit most, but doesn't explain it: q0"),
        (mk(q0_m05=(180., N_), sham=170.), "can't tell: a change that can't be"), (mk(q0_m05=(600., N_), sham=90.), "can't tell: a change that can't be"), (mk(q0_m05=(180., N_), sham=370.), "reduces the misfit most"),
        (mk(q0_m05=(600., N_)), "no simple change"), (mk(q0_m05=(400., N_)), "can't tell"), (mk(q0_m05=(150., Y), sham=250.), "can't tell: a change that can't be"), (mk(q0_m05=(20., Y), sham=90.), "can't tell: a change that can't be")]
got = [Q.reading(c, sep) for c, _ in rows]
check("readings: every row of the table", all(a.startswith(b) for a, (_, b) in zip(got, rows)), [a for a, (_, b) in zip(got, rows) if not a.startswith(b)])
check("control: separable, also others, invisible, doesn't work, too flexible twice", [Q.control_reading(("q0", -.05), c).split(":")[0] for c in (mk(q0_m05=(10., Y)), mk(q0_m05=(10., Y), both_m05=(50., Y)), mk(fits=Y, q0_m05=(1., Y)), mk(q0_m05=(150., N_)), mk(q0_m05=(100., Y), sham=150.), mk(q0_m05=(10., Y), sham=90.))]
      == ["separable", "found, but also", "invisible", "the search doesn't work", "too flexible", "too flexible"])
try:
    Q.main(["--counts", "C1-RULES.md", "--out", "x"])
    no = False
except (SystemExit, ValueError):
    no = True
check("main: no run with our counts without a passed control", no and not os.path.exists(os.path.join(HERE, "x.json")))
print(f"{n - bad} of {n} ok")
sys.exit(bool(bad))
