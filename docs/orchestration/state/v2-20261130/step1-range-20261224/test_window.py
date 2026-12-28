#!/usr/bin/env python3
"""Tests on made-up events. Opens no event file."""
import contextlib, io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import window as t
bad = []


def ok(name, v):
    print("ok  " if v else "FAIL", name); bad.extend([] if v else [name])


def run(d, **kw):
    f, b = os.path.join(d, "e.npz"), os.path.join(d, "b.tsv")
    s = {"sha": t.sha(f), "bins-sha": t.sha(b), **kw}
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            t.main(["--events", f, "--bins", b, "--sha", s["sha"], "--bins-sha", s["bins-sha"]])
        return out.getvalue()
    except SystemExit as e:
        return str(e)


g = np.random.default_rng(1); N = 5000
gen = g.random((N, 3)) * 2; reco = gen.copy(); keep = g.random(N) < .7; w = g.uniform(.5, 1.5, N); wt = g.uniform(.5, 1.5, N)
far = np.flatnonzero(keep & (gen[:, 0] < 1))[:20]                     # 20 events with first true value below 1, all outside
reco[far[:15], 1] = 2.0; reco[far[15:19], 2] = -1; reco[far[19], 0] = np.nan      # the last edge itself is outside
miss = np.flatnonzero(~keep)[:30]; reco[miss] = -9                    # missed events never count as outside
off = np.flatnonzero(keep & (gen[:, 0] < 1))[20:40]; gen[off, 2] = 7.  # 20 selected events with a true value outside the grid
off2 = np.flatnonzero(keep & (gen[:, 0] < 1))[40:45]; gen[off2, 2] = np.nan; gen[far[0], 2] = np.nan
edges = [np.array([0., 1, 2])] * 3
low = keep & (gen[:, 0] < 1); grid = gen[:, 2] < 2
want_g, want_a = w[far[1:]].sum() / w[low & grid].sum(), w[far].sum() / w[low].sum(); want = max(want_g, want_a)
out = np.zeros(N, bool); out[far] = True
with tempfile.TemporaryDirectory() as d:
    def save(table, **kw):
        arr = dict(MCgen=gen, MCreco=reco, pass_reco=keep, pass_truth=np.ones(N, bool), w_reco=w, w_truth=wt, nedges=3, **{f"edges_{i}": e for i, e in enumerate(edges)},
                   measured=np.array([{"no": 1}], dtype=object))      # can't be loaded without pickle: reading it would stop the program
        arr.update(kw); np.savez(os.path.join(d, "e.npz"), **arr)
        with open(os.path.join(d, "b.tsv"), "w") as f:
            f.write("\n".join("\t".join(map(str, r)) for r in [t.HEAD] + table) + "\n")
    row = lambda b, lo, hi, s, y=("", ""): ["x", b, lo, hi, "", "", *y, "", "", "", "", s]
    line = lambda o, b: next(q for q in o.split("\n") if q.startswith(f"x\t{b}\t")).split("\t")
    save([row("low", 0, 1, want / .09), row("high", 1, 2, .001)]); o = run(d)
    ok("share right, below the limit; measured never read", line(o, "low")[2] == f"{want:.2e}" and "d < 0.1 sigma in all 2 bins" in o)
    try:
        with np.load(os.path.join(d, "e.npz"), allow_pickle=False) as z: z["measured"]
        ok("the measured array of the test can't be loaded", False)
    except ValueError:
        ok("the measured array of the test can't be loaded", True)
    ok("20 events outside; 15 above, fewer than 10 for four and none", "window 20;" in o and "'observable 1 above': 15" in o and "'observable 2 below': 'fewer than 10'" in o and "'observable 0 below': 0" in o)
    ok("not a number is outside and counted", "aren't numbers: fewer than 10" in o)
    ok("true values outside the grid counted", "grid: 26 selected events, fewer than 10 of them" in o)
    loss = sum(wt[c].sum() * w[c & keep & out].sum() / w[c & keep].sum() for i in (0, 1) for j in (0, 1) for c in [grid & (gen[:, 0] < 1) & (gen[:, 1] // 1 == i) & (gen[:, 2] // 1 == j)])
    e = loss / wt[(gen[:, 0] < 1) & grid].sum()
    ok("missed events included, cell by cell", line(o, "low")[5] == f"{e / (want / .09):.2e}")
    save([row("low", 0, 1, want / .11), row("high", 1, 2, .001)]); ok("above the limit is named", "in 1 bins: ['x low']" in run(d))
    q = keep & (gen[:, 0] < 1) & (gen[:, 2] < 1)
    save([row("a", 0, 1, "", (0, 1)), row("b", 5, 6, .1)]); o = run(d)
    ok("a cut on a later observable counts only events inside the grid; no uncertainty; empty bin", line(o, "a")[2] == f"{w[q & out].sum() / w[q].sum():.2e}" and "without an uncertainty, no reading: ['x a']" in o and "no reading: ['x b']" in o and "all 0 bins" in o)
    save([row("a", .3, .85, .5)]); q = keep & (gen[:, 0] >= .3) & (gen[:, 0] < .85)
    ok("edges that aren't the grid's", line(run(d), "a")[2] == f"{max(w[q & out].sum() / w[q].sum(), w[q & out & grid].sum() / w[q & grid].sum()):.2e}")
    save([["x", "a", 0, 1, 0, 1, *[""] * 6, .5]]); q = low & (gen[:, 1] < 1)
    ok("two cuts act together", line(run(d), "a")[2] == f"{max(w[q & out].sum() / w[q].sum(), w[q & out & grid].sum() / w[q & grid].sum()):.2e}")
    ok("another sum stops", "STOP event file" in run(d, sha="0") and "STOP table" in run(d, **{"bins-sha": "0"}))
    save([row("a", 0, 1, .1), row("a", 1, 2, .1)]); ok("a bin twice stops", "STOP" in run(d))
    save([["x", "a", 0, "", *[""] * 8, .1]]); ok("half a cut stops", "STOP" in run(d))
    save([row("a", 1, 0, .1)]); ok("wrong edges stop", "STOP" in run(d))
    save([["x", "a", "", "", "", "", "", "", 0, 1, "", "", .1]]); ok("an axis too many stops", "STOP" in run(d))
    save([row("a", 0, 1, .1)], w_reco=-w); ok("negative weights stop", "STOP" in run(d))
    pt = np.ones(N, bool); pt[far[:12]] = False
    save([row("low", 0, 1, .5)], pass_truth=pt); ok("selected without true signal left out and counted", "(and 12 without" in run(d))
print("FAILED" if bad else "all tests pass", bad); sys.exit(bool(bad))
