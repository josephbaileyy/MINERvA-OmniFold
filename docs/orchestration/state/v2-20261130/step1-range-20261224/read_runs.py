#!/usr/bin/env python3
"""Reads the four runs of ../step1/step1.py --part window. Rules: RULES-2.md.   python -I read_runs.py --runs FILE.npz --sha SHA [--more FILE.npz --more-sha SHA] --out NAME.json"""
import argparse, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import window as t
BINS, BINS_SHA = os.path.join(HERE, "bins.tsv"), "102fd6ccbeb439557f647e876306aec559957940483d786c4921b8f6100d7fba"
GRID = [[0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5], [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
        [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
PROGRAM = "f9f22e9fb3b2a000f724ee2c0660e39642d7df87dd4afdb25c752ab75480edf6"
LIMIT, FOUR, MORE = .1, ("S", "Sprime", "K1", "K2"), tuple(f"K{i}" for i in range(3, 11))


def block(ax):
    """Grid cells whose centre lies in the printed bin."""
    s = [slice(None)] * 5
    for k, a, b in ax:
        c = (np.array(GRID[k][1:]) + np.array(GRID[k][:-1])) / 2
        i = np.flatnonzero((c >= a) & (c < b))
        t.need(len(i) > 0, f"no cell between {a} and {b}")
        s[k] = slice(int(i[0]), int(i[-1]) + 1)
    return tuple(s)


def shifts(run, table):
    """x per run: {name: [(run - S) / S / sigma per bin]}"""
    shape = [len(g) - 1 for g in GRID]
    v = {k: np.array([run[k].reshape(shape)[block(ax)].sum() for _, _, ax, _ in table]) for k in run}
    sig = np.array([s for _, _, _, s in table], float)
    t.need(np.isfinite(sig).all() and (v["S"] > 0).all(), "a bin without uncertainty or without cross section")
    return {k: (v[k] - v["S"]) / v["S"] / sig for k in run if k != "S"}


def read(x, table):
    """x: shifts of Sprime and of two controls, or of all ten."""
    spec = np.array([s for s, _, _, _ in table])
    big = [f"{table[i][0]} {table[i][1]}" for i in range(len(table)) if abs(x["Sprime"][i]) > LIMIT]
    M = {k: float(np.abs(v).max()) for k, v in x.items()}
    controls = [v for k, v in M.items() if k != "Sprime"]
    t.need(len(controls) in (2, 10), "two controls or ten")
    if not big:
        word = "the whole effect, direct and indirect, is below the limit"
    elif len(controls) == 2:
        word = "above the limit somewhere: the eight further controls run before anything else is read"
    else:
        word = "above the limit and above the controls" if M["Sprime"] > max(controls) else "above the limit, within the controls"
    return {"reading": word, "bins above the limit": big, "largest per run": M,
            "spectra": {s: {"bins": int((spec == s).sum()), **{k: {"largest": float(np.abs(v[spec == s]).max()), "rms": float(np.sqrt(np.mean(v[spec == s] ** 2))), "bins above the limit": int((np.abs(v[spec == s]) > LIMIT).sum())} for k, v in x.items()}} for s in dict.fromkeys(spec)}}


def load(path, sha, part, runs):
    t.need(t.sha(path) == sha, f"{path}: another sha256")
    with np.load(path, allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
        t.need(meta["part"] == part and meta["complete"] and all(f"A7_gibuu {k}" in meta["notes"] for k in runs), f"{part}: the runs aren't complete")
        t.need(meta["program"] == PROGRAM and meta["rules"] == t.sha(os.path.join(HERE, "RULES-2.md")), f"{part}: another program or other rules")
        return {k: z[f"A7_gibuu_{k}_push"] for k in runs}, {k: meta["notes"][f"A7_gibuu {k}"] for k in runs}


def main():
    ap = argparse.ArgumentParser()
    for k in ("runs", "sha", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--more"); ap.add_argument("--more-sha")
    a = ap.parse_args()
    out = os.path.join(HERE, a.out)
    t.need(t.sha(BINS) == BINS_SHA and not os.path.exists(out), "the table has another sha256, or the output exists")
    table = t.read_table(BINS)
    push, notes = load(a.runs, a.sha, "window", FOUR)
    if a.more:
        p, n = load(a.more, a.more_sha, "more", MORE)
        push.update(p); notes.update(n)
    left = [n for k, n in notes.items() if k != "S"]
    weight = notes["Sprime"]["their weight"]
    t.need(notes["S"]["selected, treated as missed"] == 0 and len({n["selected, treated as missed"] for n in left}) == 1 and all(abs(n["their weight"] / weight - 1) < .02 for n in left), "control 4")
    x = [shifts({k: v[i] for k, v in push.items()}, table) for i in range(5)]
    res = [read(v, table) for v in x]
    with open(out, "w") as f:
        json.dump({"runs": a.sha, "more": a.more_sha, "bins": BINS_SHA, "iteration 5": res[-1], "every iteration": res, "x": {k: v.tolist() for k, v in x[-1].items()}, "names": [f"{s} {b}" for s, b, _, _ in table]}, f, indent=1)
    print("READING", res[-1]["reading"], "| bins above the limit", res[-1]["bins above the limit"])
    print("largest |x| over all bins", {k: round(v, 4) for k, v in res[-1]["largest per run"].items()})
    for s, v in res[-1]["spectra"].items():
        print(s, v["bins"], *[f"| {k} {q['largest']:.3f} rms {q['rms']:.3f}" for k, q in v.items() if k != "bins"])
    print(a.out, t.sha(out))


if __name__ == "__main__":
    main()
