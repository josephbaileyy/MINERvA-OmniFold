#!/usr/bin/env python3
"""Version 2's 20 rounding repeats against its printed statistical uncertainty, for the 350 printed bins. Rules: RULES-4.md and its addition.

    python -I read_repeats.py --inputs INPUTS.json --inputs-sha SHA --out NAME.json

INPUTS.json: {"repeats": {"1": PIN, ... "20": PIN}, "control": PIN, "central": PIN, "replicas": null or [PIN, ... 2000]}, PIN = {"path", "sha256"}.
Opens only the files named there, read-only, each parsed from the bytes that were hashed. Prints no cross section. Every control stops the program
before a number of this test is printed.
d = standard deviation of the 20 repeats (divisor 19) / central value / printed relative total uncertainty; s = statistical / total uncertainty.
Bins whose pT edge differs between our grid and the printed one (102): the grid bin with the nearly equal edges; s there from the replicas on our own
grid if INPUTS.json names them, otherwise the printed s."""
import argparse, csv, hashlib, io, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SHA = {"bins.tsv": "102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba",
       "compare-stat-350.json": "a8b4449471148d076fcb5560aed958babebe7b5f78a755be4607da6f3162e44a",
       "in/projection.json": "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
       "in/cells.csv": "6a4a4430f4f96014e6fa5163a81943a6481f87a05046666d9db27547d0443017"}
INPUT = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"                     # version 2's event file
GRID = [np.array(g, float) for g in ([0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
        [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100])]
SHAPE = tuple(len(g) - 1 for g in GRID)
FIRST = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 5, 8]                                           # first reported p_parallel bin per pT bin
LIMIT, REPEATS, REPLICAS = 1.69, 20, 2000
MUON = ("M205", "P-pT", "P-pz", "TOT")


def need(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def raw(path, sha, what):
    with open(path, "rb") as f:
        b = f.read()
    need(hashlib.sha256(b).hexdigest() == sha, f"{what}: another sha256")
    return b


def product(pin, what, jitter=False):
    """The result on our grid, flat. jitter: a seed, None for the control, False for a file whose record isn't read."""
    with np.load(io.BytesIO(raw(pin["path"], pin["sha256"], what)), allow_pickle=False) as z:
        x = np.array(z["xsec_flat"], float)
        need(x.shape == (int(np.prod(SHAPE)),) and np.isfinite(x).all(), f"{what}: shape, or a value that isn't finite")
        if "shape" in z.files:
            need(tuple(int(v) for v in z["shape"]) == SHAPE, f"{what}: another grid")
        if jitter is not False:
            m = json.loads(str(z["meta"]))
            got = [m.get(k, "missing") for k in ("jitter_seed", "bootstrap_seed", "construction", "iters", "config", "input_npz_sha256")]
            need(got == [jitter, None, "data", 5, "R", INPUT], f"{what}: its record says something else")
    return x


def table():
    """name, block of grid cells, relative total uncertainty, exact edges or not."""
    out = []
    for q in csv.reader(io.StringIO(raw(os.path.join(HERE, "bins.tsv"), SHA["bins.tsv"], "bins.tsv").decode()), delimiter="\t"):
        if q[-1].replace("e-", "").replace(".", "").isdigit():
            block, exact = [], True
            for k in range(5):
                lo, hi = q[2 + 2 * k], q[3 + 2 * k]
                if lo == "":
                    block.append(slice(None)); continue
                lo, hi = float(lo), float(hi); c = (GRID[k][1:] + GRID[k][:-1]) / 2
                i = np.flatnonzero((c >= lo) & (c < hi))
                need(len(i) > 0, f"no cell between {lo} and {hi}")
                block.append(slice(int(i[0]), int(i[-1]) + 1))
                exact &= lo == GRID[k][i[0]] and hi == GRID[k][i[-1] + 1]
            out.append((f"{q[0]} {q[1]}", tuple(block), float(q[-1]), bool(exact)))
    return out


def project(x, tab):
    """The integral over each printed bin; pT, p_parallel and the total over the 205 reported muon bins only."""
    y = x.reshape(SHAPE)
    for k, g in enumerate(GRID):
        y = y * np.diff(g).reshape([-1 if a == k else 1 for a in range(5)])
    keep = (np.arange(16)[None, :] >= np.array(FIRST)[:, None])[:, :, None, None, None]
    z = y * keep
    return np.array([(z if n.split(" ")[0] in MUON else y)[b].sum() for n, b, _, _ in tab])


def printed(tab):
    """Version 2's central value per bin without the events that have no true q3 or W."""
    views = json.loads(raw(os.path.join(HERE, "in", "projection.json"), SHA["in/projection.json"], "projection.json"))["views"]
    v = {}
    for k, q in views.items():
        mine = [n for n, _, _, _ in tab if n.split(" ")[0] == k]
        g = q["g_B"] if k in MUON else q["f_B"]
        need(len(mine) == len(g), f"{k}: number of bins"); v.update(zip(mine, g))
    for q in csv.DictReader(io.StringIO(raw(os.path.join(HERE, "in", "cells.csv"), SHA["in/cells.csv"], "cells.csv").decode())):
        v[f"cells16 {q['cell']}"] = float(q["f_cm2_per_nucleon"])
    return np.array([v[n] for n, _, _, _ in tab])


def reading(d, s, names):
    """The rules' sentence and the bins with d > s."""
    over = [n for n, a, b in zip(names, d, s) if a > b]
    if not over:
        return "in version 2, the reaction to rounding is no larger than the printed statistical uncertainty, whose replicas repeat it", over
    if np.all(d <= LIMIT * s):
        return "compatible with it, given only 20 repeats", over
    return "NO CONCLUSION: d above 1.69 s somewhere; to the director at once", over


def main():
    ap = argparse.ArgumentParser()
    for k in ("inputs", "inputs-sha", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    out = os.path.join(HERE, a.out)
    need(not os.path.exists(out), "the output exists")
    tab = table(); names = [t[0] for t in tab]; sig = np.array([t[2] for t in tab]); exact = np.array([t[3] for t in tab])
    need(len(tab) == len(set(names)) == 350 and exact.sum() == 248, f"{len(tab)} bins, {exact.sum()} exact")
    old = json.loads(raw(os.path.join(HERE, "compare-stat-350.json"), SHA["compare-stat-350.json"], "compare-stat-350.json"))
    need([q[0] for q in old["bins"]] == names, "another order of the bins")
    r, s = (np.array([q[i] for q in old["bins"]]) for i in (1, 2))
    p = json.loads(raw(a.inputs, a.inputs_sha, "the inputs file"))
    need(set(p) == {"repeats", "control", "central", "replicas"} and set(p["repeats"]) == {str(i) for i in range(1, REPEATS + 1)}, "not exactly 20 repeats, a control, a central and the replicas")
    need(len({q["sha256"] for q in p["repeats"].values()} | {p["control"]["sha256"]}) == REPEATS + 1, "a file is named twice")
    central, control = product(p["central"], "the central"), product(p["control"], "the control", None)
    need(np.array_equal(central, control), f"the control isn't version 2's central result: {int((central != control).sum())} cells differ")
    g = project(central, tab)
    need((g > 0).all(), "a bin without cross section")
    need(np.allclose(g[exact], printed(tab)[exact], rtol=1e-9, atol=0), "the projection doesn't give version 2's printed values in the exact bins")
    x = np.array([project(product(p["repeats"][str(i)], f"repeat {i}", i), tab) for i in range(1, REPEATS + 1)])
    need(len({v.tobytes() for v in x}) == REPEATS, "two repeats are the same")
    way = "printed s, the nearly equal bin"
    if p["replicas"] is not None:
        need(len(p["replicas"]) == len({q["sha256"] for q in p["replicas"]}) == REPLICAS, "not 2,000 different replicas")
        z = np.array([project(product(q, f"replica {i}"), tab) for i, q in enumerate(p["replicas"])])
        own = np.std(z, axis=0, ddof=1) / g / sig
        need(np.allclose(own[exact], s[exact], rtol=1e-6, atol=0), "the replicas don't give the printed statistical uncertainty in the exact bins")
        s = np.where(exact, s, own); way = "s from the replicas on our own grid"
    d = np.std(x, axis=0, ddof=1) / g / sig
    need(np.isfinite(d).all() and (d > 0).all() and (s > 0).all(), "a d or s that isn't above zero")
    print("controls passed: 20 repeats; the control is version 2's central result in every cell; printed values in the 248 exact bins | the 102 others:", way)
    word, over = reading(d, s, names)
    word248, over248 = reading(d[exact], s[exact], np.array(names)[exact])
    print(f"READING, 350 bins: {word} | d > s in {len(over)}, largest d/s {np.max(d / s):.3f}")
    print(f"READING, 248 exact bins: {word248} | d > s in {len(over248)}, largest d/s {np.max((d / s)[exact]):.3f}")
    spec = np.array([n.split(" ")[0] for n in names])
    for k in dict.fromkeys(spec):
        q = (d / s)[spec == k]
        print(f"{k} {len(q)} bins | d/s median {np.median(q):.3f} largest {q.max():.3f} | d > s in {int((q > 1).sum())}")
    print("| bin with d > s | d | s | d/s | edges |\n|---|---|---|---|---|")
    for i in sorted((names.index(n) for n in over), key=lambda i: -d[i] / s[i]):
        print(f"| {names[i]} | {d[i]:.3f} | {s[i]:.3f} | {d[i] / s[i]:.2f} | {'exact' if exact[i] else 'nearly equal'} |")
    j = [names.index(n) for n in old["over"]]
    print(f"beside it, no reading: in the {len(j)} bins with r > s, d/r median {np.median(d[j] / r[j]):.3f}, smallest {np.min(d[j] / r[j]):.3f}, largest {np.max(d[j] / r[j]):.3f}; d > r in {int((d[j] > r[j]).sum())}")
    with open(out, "w") as f:
        json.dump({"inputs": a.inputs_sha, "way": way, "reading 350": word, "reading 248": word248, "over": over, "bins": [[n, float(u), float(v), float(w), bool(e)] for n, u, v, w, e in zip(names, d, s, r, exact)]}, f)
    print(a.out, hashlib.sha256(open(out, "rb").read()).hexdigest())


if __name__ == "__main__":
    main()
