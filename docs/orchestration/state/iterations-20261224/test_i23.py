#!/usr/bin/env python3
"""Tests of i23.py on made-up numbers; opens no event file and no readout.   python -I test_i23.py"""
import importlib.util, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("i23", os.path.join(HERE, "i23.py")); I = importlib.util.module_from_spec(s); s.loader.exec_module(I)
bad = []


def check(name, ok, more=""):
    print("ok   " if ok else "FAIL ", name, more); bad.extend([] if ok else [name])


r = np.random.default_rng(5); n = 200000
x = np.stack([r.uniform(0, 4.5, n), r.uniform(1.5, 60, n), r.uniform(0, 3, n), r.uniform(0, 3, n), r.uniform(0, 3, n)], 1)
x[0], x[1, 3], x[2, 0] = [4.5, 60, 100, 100, 100], np.nan, 5.
c = I.cell(x, I.H2)
check("cells: last edge inside, undefined and outside -1", c[0] == 31 and c[1] == -1 and c[2] == -1 and c.max() == 31)
y = x[7]; want = 0
for k, e in enumerate(I.H2): want = want * 2 + int(y[k] >= e[1])
check("cells: order pT, p_par, E_avail, q3, W", c[7] == want)
w, box = r.uniform(.5, 1.5, n), r.integers(-1, 1176, n); ratio = r.uniform(.5, 1.5, 32)
A = I.response(c, box, w, 32); ok = box >= 0
check("the fold is the sum of event weight times factor; events without a cell keep 1", np.allclose(I.folded(A, ratio), np.bincount(box[ok], (w * np.append(ratio, 1.)[c])[ok], 1176)))
bins = np.arange(1176) % 16; prior = np.full(32, 2.); truth = prior * r.uniform(.6, 1.4, 32)
steps = np.stack([truth + (prior - truth) * .5 ** k for k in range(1, 41)]); err = np.full(16, .001)
X = I.misfits(A, bins, 16, np.ones(16, bool), err, steps, truth, prior)
check("each iteration halves the error: X falls by 4, and by 4^15 from 5 to 20", abs(X[1] / X[0] - .25) < 1e-9 and abs(X[20] / X[5] * 4 ** 15 - 1) < 1e-6 and len(X) == 41)
mk = lambda a, b, zero=1000.: [zero] * 5 + [a] + [0] * 14 + [b]
R = lambda *v: I.reading2({str(i): mk(*q) for i, q in enumerate(v)}, 36.)
check("I2 readings", [R((100, 50), (100, 40), (100, 10), (100, 99)), R((100, 80), (100, 90), (100, 150), (100, 1)), R((100, 60), (100, 40), (100, 90), (100, 10)), R((30, 1), (30, 1), (100, 1), (100, 1)), R((100, 1, 50.), (100, 1), (100, 1), (100, 1))]
      == ["for these truths, five iterations stop early", "more iterations don't help for these truths", "depends on the truth", "too few truths miss", "for these truths, five iterations stop early"])
dep = r.normal(0, .1, 205); d = 1 / (1 + dep) - 1; noise = lambda: r.normal(0, .01, (5, 205))
rho, good = I.left_over({"omnifold": .3 * d + noise(), "ibu5": .1 * d + noise(), "ibu10": .02 * d + noise()}, dep)
check("I3: planted shares left over come back", all(abs(rho[k].mean() - v) < .01 for k, v in (("omnifold", .3), ("ibu5", .1), ("ibu10", .02))), {k: round(float(v.mean()), 3) for k, v in rho.items()})
check("I3: the fit describes nearly all of OmniFold's errors here", good["omnifold"] > .9, round(good["omnifold"], 2))
est = (1 + dep) ** -1 * .3 + .7                                             # a result that kept 30% of the simulation, over the truth
check("I3: the formula for the error of a result that went part of the way", np.allclose(est - 1, .3 * d))
m, se = I.paired(rho["omnifold"], rho["ibu5"]); check("I3: the paired difference", abs(m - .2) < .01 and 0 < se < .01, (round(m, 3), round(se, 4)))
check("I3 readings", [I.reading3(dict(enumerate(v))) for v in ([(.2, .01)] * 3 + [(0, .01)], [(.04, .001)] * 4, [(.2, .1)] * 4, [(.2, .01)] * 2 + [(0, .01)] * 2)]
      == ["with a known truth, OmniFold gets less far than IBU in the same five iterations", "no sign that OmniFold lags", "can't tell", "depends on the truth"])
check("I3 readings: IBU lags; both ways; one weak truth", [I.reading3(dict(enumerate(v))) for v in ([(-.2, .01)] * 4, [(-.2, .01)] * 2 + [(.2, .01)] * 2, [(0, .001)] * 3 + [(.04, .01)])]
      == ["with a known truth, IBU gets less far than OmniFold in the same five iterations", "depends on the truth", "can't tell"])
far = np.array([[1., 70, .5, 1, 1.5], [1., 10, .5, 1, 1.5]])
check("I2: an event outside the muon range has no E_avail x W cell", list(I.inside(I.cell(far[:, [2, 4]], (I.EA, I.W)), I.cell(far, I.H2)) >= 0) == [False, True])
print("FAILED: " + ", ".join(bad) if bad else "all tests passed")
