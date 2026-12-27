#!/usr/bin/env python3
"""Does version 2 change if the measured available energy is multiplied by 1.67 instead of 1.17? The reading of PLAN.md (sha256 in README.md), sections 4 and 5.

    python3 -I -B read_factor167.py --inputs INPUTS.json --inputs-sha SHA --out RESULT.json

INPUTS.json, made by make_inputs.py: {"read_repeats": PIN, "products": {line: PIN, 8 of them}, "repeats": {"1": PIN, ... "20": PIN}, "control": PIN, "central": PIN,
"errors": [{"name": TEXT, "file": PIN or null}, ...]}, PIN = {"path", "sha256"}. Opens only the files named there, each parsed from the bytes that were hashed.
read_repeats is science's program: its table of the 350 printed bins, its projection and its checks of a product's record are used as they are. The sixteen cells are 16 of
the 350 bins. errors: the first entry decides the case, each further one is printed beside it. file null: the printed total uncertainties; otherwise a table "bin<TAB>
relative total uncertainty" with the same 350 bins.
{"read_repeats", "numbers": PIN of an earlier RESULT.json, "errors"} reads the saved shifts again with other uncertainties and opens no product.

Shift A = line m167 minus the control. Shift B = mean of m167_r1..4 minus version 2's rounding repeats 1..4. s = spread of the 20 repeats (divisor 19).
Prints shifts in percent and in standard deviations. No cross section, and nothing beyond the first case that stops the reading.
"""
import argparse
import hashlib
import io
import json
import os
import types

import numpy as np

LIMIT, NOISE = 0.1, 3.5
LINES = {"c117": (1.17, 1.17, "scaled", None), "m167": (1.67, 1.67, "scaled", None), **{f"m167_r{j}": (1.67, 1.67, "scaled", j) for j in (1, 2, 3, 4)},
         "same_r1": (1.67, 1.67, "stored", 1), "data167": (1.17, 1.67, "scaled", None)}
SAYS = {1: "nothing is read: the control is not version 2's result. To the director",
        2: "the test is blind: the factor in the data alone moves no cell by more than 0.1 standard deviations. No answer",
        3: "with the same events the result still changes, so the factor enters somewhere we have not found. Search for it first; the sizes have no explanation yet",
        4: "the result depends on the factor. Sizes to the director; Joseph decides what follows",
        5: "the test can't tell: a shift reaches 0.1 standard deviations but isn't larger than rounding there",
        6: "a small real effect, from events above 100 GeV",
        7: "version 2 does not change beyond rounding; the largest shift is the limit"}
KEEP = ("A", "B", "D", "s", "g", "printed")


def need(ok, why):
    if not ok:
        raise SystemExit("STOP " + why)


def raw(pin, what):
    with open(pin["path"], "rb") as f:
        b = f.read()
    need(hashlib.sha256(b).hexdigest() == pin["sha256"], f"{what}: another sha256")
    return b


def science(pin):
    m = types.ModuleType("read_repeats")
    m.__file__ = os.path.abspath(pin["path"])
    exec(compile(raw(pin, "read_repeats"), m.__file__, "exec"), m.__dict__)
    return m


def line(R, pin, name):
    """(the result on our grid, how many events the factor moved out of the window)"""
    mc, data, window, j = LINES[name]
    x = R.product(pin, name, j)
    with np.load(io.BytesIO(raw(pin, name)), allow_pickle=False) as z:
        m = json.loads(str(z["meta"]))
    need([m.get(k) for k in ("eavail_factor_mc", "eavail_factor_data", "eavail_window")] == [mc, data, window], f"{name}: another factor or window")
    return x, m["eavail_moved_out"]


def classes(n, sd):
    """Per bin the first of 4, 5, 6, 7 that one of its two shifts meets; 4 and 5 look at each shift by itself."""
    a, b = np.abs(n["A"]), np.abs(n["B"])
    over = np.array([a > NOISE * n["s"] * np.sqrt(2), b > NOISE * n["s"] / np.sqrt(2)])
    big = np.array([a, b]) >= LIMIT * sd
    return np.select([(big & over).any(0), big.any(0), over.any(0)], [4, 5, 6], 7)


def case(n, sd, cells, same):
    if not (np.abs(n["D"]) > LIMIT * sd)[cells].any():
        return 2
    return 3 if not same else int(classes(n, sd)[cells].min())


def errors(R, tab, given):
    """[(name, relative total uncertainty of each bin)]"""
    out = []
    for e in given:
        if e["file"] is None:
            u = np.array([t[2] for t in tab])
        else:
            q = [ln.split("\t") for ln in raw(e["file"], e["name"]).decode().splitlines()]
            need(sorted(r[0] for r in q) == sorted(t[0] for t in tab), f"{e['name']}: not the same 350 bins")
            d = {r[0]: float(r[1]) for r in q}
            u = np.array([d[t[0]] for t in tab])
        need(np.isfinite(u).all() and (u > 0).all(), f"{e['name']}: an uncertainty that isn't above zero")
        out.append((e["name"], u))
    need(out and len({n for n, _ in out}) == len(out), "no uncertainties, or a name twice")
    return out


def shifts(R, tab, p):
    """The numbers of the reading, or None if the control isn't version 2's result."""
    need(set(p["products"]) == set(LINES) and set(p["repeats"]) == {str(j) for j in range(1, 21)}, "not the 8 lines and 20 repeats")
    pins = [q["sha256"] for q in (*p["products"].values(), *p["repeats"].values(), p["control"], p["central"])]
    need(len(set(pins)) == len(pins), "a file is named twice")
    central = R.product(p["central"], "the central")
    need(np.array_equal(central, R.product(p["control"], "the old control", None)), "the old control isn't version 2's central result")
    x, moved = {}, {}
    for k in LINES:
        x[k], moved[k] = line(R, p["products"][k], k)
    if not np.array_equal(x["c117"], central):
        return None
    rep = {j: R.product(p["repeats"][str(j)], f"repeat {j}", j) for j in range(1, 21)}
    need(len({v.tobytes() for v in rep.values()}) == 20, "two repeats are the same")

    def P(v):
        return R.project(v, tab)
    g = P(central)
    n = {"A": P(x["m167"]) - g, "B": np.mean([P(x[f"m167_r{j}"]) - P(rep[j]) for j in (1, 2, 3, 4)], axis=0), "D": P(x["data167"]) - g,
         "s": np.std([P(v) for v in rep.values()], axis=0, ddof=1), "g": g, "printed": np.array([t[2] for t in tab])}
    need((g > 0).all() and (n["s"] > 0).all() and all(np.isfinite(v).all() for v in n.values()), "a bin without cross section or spread")
    return {"n": n, "same": bool(np.array_equal(x["same_r1"], rep[1])), "same_cells": int((x["same_r1"] != rep[1]).sum()), "moved": moved}


def show(res, names, cells, given, decide):
    """Print one reading; returns its case."""
    n, (title, u) = res["n"], given
    sd = u * n["g"]
    c = case(n, sd, cells, res["same"])
    print(f"\n{'CASE' if decide else 'beside it, with other uncertainties, case'} {c}: {SAYS[c]}\nuncertainties: {title}")
    print(f"the factor in the data alone moves the sixteen cells by at most {np.max(np.abs(n['D'] / sd)[cells]):.3g} standard deviations")
    if c == 2:
        return c
    print(f"same events, rounding repeat 1: {'equal in every cell of our grid' if res['same'] else str(res['same_cells']) + ' cells of our grid differ'}")
    k = classes(n, sd)
    print("| cell | A, % | A, sd | B, % | B, sd | rounding s, % | class |\n|---|---|---|---|---|---|---|")
    for i in np.flatnonzero(cells):
        a, b, s = (100 * n[q][i] / n["g"][i] for q in "ABs")
        print(f"| {names[i].split(' ')[1]} | {a:+.3f} | {n['A'][i] / sd[i]:+.4f} | {b:+.3f} | {n['B'][i] / sd[i]:+.4f} | {s:.3f} | {k[i]} |")
    for what, m in (("sixteen cells", cells), (f"all {len(names)} printed bins, which don't decide the case", np.ones(len(names), bool))):
        big = {q: int(np.argmax(np.where(m, np.abs(n[q]) / sd, -1))) for q in "AB"}
        print(f"{what}: " + ", ".join(f"{int((k[m] == v).sum())} of class {v}" for v in (4, 5, 6, 7)) + " | largest " + ", ".join(
            f"{q} {n[q][i] / sd[i]:+.4f} sd ({100 * n[q][i] / n['g'][i]:+.3f}%) in {names[i]}" for q, i in big.items()))
    return c


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k in ("inputs", "inputs-sha", "out"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args(argv)
    need(not os.path.lexists(a.out), "the output exists")
    p = json.loads(raw({"path": a.inputs, "sha256": a.inputs_sha}, "the inputs file"))
    fresh = {"read_repeats", "products", "repeats", "control", "central", "errors"}
    need(set(p) in (fresh, {"read_repeats", "numbers", "errors"}), "the inputs file has another form")
    R = science(p["read_repeats"])
    tab = R.table()
    names = [t[0] for t in tab]
    cells = np.array([n.startswith("cells16 ") for n in names])
    need(len(names) == len(set(names)) and cells.sum() == 16 and all(t[3] for t, c in zip(tab, cells) if c), "not sixteen cells with exact edges")
    given = errors(R, tab, p["errors"])
    if "numbers" in p:
        old = json.loads(raw(p["numbers"], "the earlier result"))
        need(old["bins"] == names and old["case"] != 1, "the earlier result has other bins, or nothing was read")
        res = {**old, "n": {k: np.array(old["n"][k]) for k in KEEP}}
        print("the saved shifts, no product opened")
    else:
        res = shifts(R, tab, p)
    if res is None:
        print(f"CASE 1: {SAYS[1]}")
        out = {"case": 1}
    else:
        print("the control is version 2's central result in every cell | events moved above 100 GeV by 1.67: "
              + ", ".join(f"{k} {v}" for k, v in res["moved"]["m167"].items()))
        got = [show(res, names, cells, e, i == 0) for i, e in enumerate(given)]
        out = {"case": got[0], "cases": dict(zip((n for n, _ in given), got, strict=True)), "bins": names, "same": res["same"], "same_cells": res["same_cells"],
               "moved": res["moved"], "n": {k: res["n"][k].tolist() for k in KEEP}}
    out.update(status="PRELIMINARY", inputs_sha256=a.inputs_sha)
    with open(a.out, "x") as f:
        f.write(json.dumps(out, indent=1) + "\n")
    with open(a.out, "rb") as f:
        print(f"\n{a.out} {hashlib.sha256(f.read()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
