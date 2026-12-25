#!/usr/bin/env python3
"""Tests on made-up events. Opens no event file and no result."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import step1 as t
bad = []


def ok(name, v):
    print("ok  " if v else "FAIL", name); bad.extend([] if v else [name])


def stops(f):
    try:
        f()
    except SystemExit as e:
        return "STOP" in str(e)
    return False


a, b = [np.array([0, 0, 0, 1, 2, 2]), np.array([0, 0, 0, 0, 0, 0])], [np.array([0, 1, 1, 2, 3]), np.zeros(5, int)]
f, lost = t.counting(a, np.array([1., 1, 2, 1, 1, 1]), b, np.array([8., 1, 1, 5, 5]), few=2)
ok("counting: fine cells where there are enough, else the coarse cell", np.allclose(f, [2, 2, 2, 20 / 7, 2.5, 2.5], atol=0, rtol=1e-12))
ok("counting: measured weight without simulation", abs(lost - 5 / 20) < 1e-12)
f, _ = t.counting(a, np.ones(6), b, np.ones(5), few=100); ok("counting: too few everywhere gives 1", (f == 1).all())
e = [np.array([0., 1, 2])] * 5
l = t.levels(np.array([[.5, .5, .5, .5, .5], [1.5, .5, 1, .5, 1.9]]), e)
ok("levels: cell numbers", [q.tolist() for q in l] == [[0, 16 + 4 + 1], [0, 4 + 1], [0, 2 + 1]])
g = np.random.default_rng(0); w = g.uniform(.5, 1.5, 1000); rows = np.arange(500)
q = t.pick(np.random.default_rng(1), rows, w, 40, 40.); ok("controls: number, weight, no event twice, only allowed rows", len(set(q)) == 40 and abs(w[q].sum() / 40 - 1) < .02 and q.max() < 500)
ok("controls: two seeds, two choices", set(q) != set(t.pick(np.random.default_rng(2), rows, w, 40, 40.)))
ok("controls: an impossible weight or no event stops", stops(lambda: t.pick(np.random.default_rng(1), rows[:50], w, 40, 400.)) and stops(lambda: t.pick(g, rows, w, 0, 1.)))
N = 60000                                                               # a small chain: perfect detector, a change trees can learn
x = np.stack([g.gamma(2.5, .25, N), 1.5 + g.gamma(2, 1.8, N), g.gamma(1, .3, N), g.gamma(1.5, .4, N), 1 + g.gamma(1, .8, N)], 1)
w = g.uniform(.1, .2, N); sel = g.random(N) < .7; r = np.where(x[:, 0] > .6, 1.4, .8); A, B = np.arange(N) < N // 2, np.arange(N) >= N // 2
m = B & sel; seen = []
s1 = lambda v: t.trees(2, x[A & sel], v, x[m], w[m] * r[m])
n = t.unfold(2, s1, x[A], w[A], w[A], sel[A], lambda p, q: seen.append((p.copy(), q.copy())), 3)
ok("chain: three iterations, learns the change within 2% on both sides", len(seen) == 3 and all(abs(np.average(seen[-1][1][k], weights=w[A][k]) / v - 1) < .02 for k, v in ((x[A][:, 0] > .6, 1.4), (x[A][:, 0] <= .6, .8))))
ok("chain: direction measured / simulated", np.corrcoef(seen[-1][1], r[A])[0, 1] > .95)
s0 = []; t.unfold(2, lambda v: t.trees(2, x[A & sel], v, x[A & sel], w[A & sel]), x[A], w[A], w[A], sel[A], lambda p, q: s0.append(q), 1)
ok("chain: nothing to learn gives 1", np.abs(s0[0] - 1).max() < 1e-3)
ok("step 1 below zero stops", stops(lambda: t.unfold(2, lambda v: -np.ones(len(v)), x[A], w[A], w[A], sel[A], lambda p, q: None, 1)))
ok("parts: window has the four runs, main has no S of GiBUU", t.PARTS["window"][0] == [("A7_gibuu", k) for k in ("S", "Sprime", "K1", "K2")] and len(t.PARTS["main"][0]) == 8)
ok("parts: further controls K3 to K10, each with its own seed", [k for _, k in t.PARTS["more"][0]] == [f"K{i}" for i in range(3, 11)] and sorted(t.CONTROLS.values()) == list(range(1, 11)))
print("FAILED" if bad else "all tests pass", bad); sys.exit(bool(bad))
