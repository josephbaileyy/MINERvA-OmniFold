import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, read_runs as r, window as t
T = t.read_table(r.BINS); shape = [len(g) - 1 for g in r.GRID]; bad = []
def ok(n, v): print("ok  " if v else "FAIL", n); bad.extend([] if v else [n])
hit = {}
for s, b, ax, _ in T:
    hit.setdefault(s, np.zeros(shape))[r.block(ax)] += 1
ok("every spectrum but the muon, (E_avail, q3), low-recoil and sixteen cells covers the grid once", all((hit[s] == 1).all() for s in hit if s not in ("M205", "cells16", "J-Eav-q3", "LR")))
ok("(E_avail, q3): 34 of 49 bins, once", hit["J-Eav-q3"].max() == 1 and hit["J-Eav-q3"][0, 0, :, :, 0].sum() == 34)
ok("the 205 muon bins: each cell at most once, 205 of 224 columns", hit["M205"].max() == 1 and hit["M205"][:, :, 0, 0, 0].sum() == 205)
ok("the sixteen cells: no grid cell twice", hit["cells16"].max() == 1)
print("share of the grid's cells in the sixteen cells", hit["cells16"].mean())
one = np.ones(int(np.prod(shape))); g = np.random.default_rng(0)
low = {"S": one, "Sprime": one * 1.001, "K1": one, "K2": one}
word = lambda q: r.read(r.shifts(q, T), T)["reading"]
ok("below the limit", word(low) == "the whole effect, direct and indirect, is below the limit")
x = r.shifts(low, T); k = [n for n, q in enumerate(T) if q[0] == "TOT"][0]
ok("size and sign of a shift", abs(x["Sprime"][k] - .001 / T[k][3]) < 1e-9)
up = {**low, "Sprime": one * .98}; ok("above the limit with two controls: more controls first", word(up).startswith("above the limit somewhere"))
ten = {**up, **{q: one * 1.001 for q in r.MORE}}; ok("ten controls, all smaller", word(ten) == "above the limit and above the controls")
ok("ten controls, one larger", word({**ten, "K7": one * 1.03}) == "above the limit, within the controls")
def stops(f):
    try: f()
    except SystemExit as e: return "STOP" in str(e)
    return False
ok("three controls stop", stops(lambda: word({**up, "K3": one})))
low2 = {q[1]: r.block(q[2]) for q in T if q[0] == "LR"}
ok("the two low-recoil bins", low2 == {"0": (slice(0, 14), slice(0, 14), slice(0, 3), slice(2, 3), slice(None)), "1": (slice(0, 14), slice(0, 14), slice(0, 3), slice(3, 5), slice(None))} or print(low2))
print("FAILED" if bad else "all tests pass", bad); sys.exit(bool(bad))
