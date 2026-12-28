"""CLOSURE-139, the five generator truths: review's own recalculation of the grades (DECLARATION.md sections 4 and 7, FIVE-TRUTHS.md).

    recalc-five.py <root of the 80 files> <list of 80> <cpl_block.npz> <vf_block.npz> <cmodel_5d_139.json> <h2_definition.json> <new output file>

Opens those files only, each against its sum. Forms the sixteen cells only. Prints no value: it writes one JSON file and prints that file's sum.
Every stop comes before a grade exists. Written from the texts on main, not from read_grades.py.
"""
import hashlib
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

SUMS = {"list": "33a2954b61e6577b8d8aac441b2b13c185929783ccfb4b931947afe0f284122b",
        "without": "49d031a700552e3b613b30cf21100a9076beb0693a64d547866374066608d22b",
        "with": "c3261d16e17b067cc40218abf3b9d5c89d28da599f457c16f7c9bba5a7ff2e8b",
        "shifts": "473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc",
        "cells": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
KEY = {"without": "C_total_plus_C_resp_plus_C_PL5D", "with": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"}
# truth: first seed, generator left out for the grade, generator left out beside it (None: nothing; "-": no second line)
TRUTHS = {"mnvtune_v1": (2170000, None, "-"), "genie_cv": (2170100, None, "genie_mec"), "genie_mec": (2170200, "genie_mec", None),
          "nuwro_cv": (2170300, "nuwro", None), "gibuu_cv": (2170400, "gibuu", None)}
FINE = [[0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5],
        [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60],
        [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]]
CUT = [.7, 4.5, .8, 2.0, 1.8]                                    # the one inner edge of each axis of the 32 boxes


def stop(ok, what):
    if not ok:
        raise SystemExit("STOP before any grade: " + what)


def read(path, want):
    raw = Path(path).read_bytes()
    stop(hashlib.sha256(raw).hexdigest() == want, f"{Path(path).name} has another sum")
    return raw


def cell_map(definition):
    """Each fine bin's cell 0 to 15, or -1; and its volume. Bins in C order over pT, p-parallel, E_avail, q3, W."""
    low = np.meshgrid(*[np.array(e[:-1], float) for e in FINE], indexing="ij")
    box = np.zeros(low[0].shape, int)
    for x, c in zip(low, CUT):
        box = 2 * box + (x >= c)
    to = np.array(definition["h2_to_reporting_cell"])
    stop(to.shape == (32,) and sorted(set(to.tolist())) == list(range(-1, 16)), "the map from boxes to cells")
    vol = np.ones(low[0].shape)
    for w in np.meshgrid(*[np.diff(np.array(e, float)) for e in FINE], indexing="ij"):
        vol = vol * w
    m = to[box].ravel()
    if "fine_map_sha256_int32le" in definition:                  # the definition's own sum of this map
        stop(hashlib.sha256(m.astype("<i4").tobytes()).hexdigest() == definition["fine_map_sha256_int32le"], "my map of the fine bins isn't the definition's")
    return m, vol.ravel()


def tail(x):
    """P(chi-squared with 16 degrees of freedom > x)"""
    return math.exp(-x / 2) * math.fsum((x / 2) ** i / math.factorial(i) for i in range(8))


def grade(b, N, C):
    T = C + N
    z = b / np.sqrt(np.diag(T))
    chi2 = float(b @ np.linalg.solve(T, b))
    p = tail(chi2)
    far = [int(i) for i in np.flatnonzero(np.abs(z) > 2)]
    k = int(np.argmax(np.abs(z)))
    return {"z": z.tolist(), "chi2": chi2, "p": p, "largest_abs_z": float(abs(z[k])), "its_cell": k, "cells_beyond_2": far, "exceeds": bool(far or p < 0.01)}


def main(argv, sums=SUMS):
    root, lst, fwo, fwi, fsh, fde, out = map(Path, argv)
    stop(not out.exists(), f"{out} exists")
    rows = [ln.split("  ") for ln in read(lst, sums["list"]).decode().splitlines()]
    want = {f"run/pairs/{t}-half/pair_{t}_half_s{s0 + i}.npz" for t, (s0, _, _) in TRUTHS.items() for i in range(16)}
    stop(len(rows) == 80 and {n for _, n in rows} == want, "the list isn't the 80 declared files")
    sha = {n: h for h, n in rows}
    m, vol = cell_map(json.loads(read(fde, sums["cells"])))
    # the covariances, relative to version 2's central values
    cov, f0, model = {}, None, {}
    for name, path in (("without", fwo), ("with", fwi)):
        with np.load(io.BytesIO(read(path, sums[name])), allow_pickle=False) as z:
            stop(KEY[name] in z.files and "f" in z.files, f"{name}: a key is missing, it has {z.files}")
            f, C = (np.array(z[k], float) for k in ("f", KEY[name]))
            M = np.array(z["C_model_abs"], float) if "C_model_abs" in z.files else None
        stop(f.shape == (16,) and C.shape == (16, 16) and np.isfinite(C).all() and (f > 0).all() and np.allclose(C, C.T, rtol=1e-9, atol=0), f"{name}: shape or values")
        stop(f0 is None or np.array_equal(f, f0), "the two files' central values differ")
        f0, cov[name] = f, C / np.outer(f, f)
        if M is not None:
            model[name] = M / np.outer(f, f)
        print(f"{name}: model spread {'in the file, compared with the shifts' if M is not None else 'not in the file, not compared'}")
    sh = json.loads(read(fsh, sums["shifts"]))
    names = [v if isinstance(v, str) else v.get("name") for v in sh["vertices"]]
    s = dict(zip(names, np.array(sh["S"], float)))
    stop(sorted(s) == ["genie_mec", "gibuu", "nuwro"] and all(v.shape == (16,) for v in s.values()), f"the shifts' names are {names}")
    made = sum(np.outer(v, v) for v in s.values())
    for name in cov:
        stop(name not in model or np.abs(made - model[name]).max() < 1e-9 * np.abs(made).max(), f"{name}: its model spread isn't the sum of the three shifts")
        for g in s:
            stop(np.linalg.eigvalsh(cov[name] - np.outer(s[g], s[g])).min() > 0, f"{name} without {g} isn't positive")
        stop(0.01 < np.sqrt(np.diag(cov[name])).min() and np.sqrt(np.diag(cov[name])).max() < 1, f"{name}: the uncertainties aren't relative ones")
    stop(np.linalg.eigvalsh(cov["with"] - cov["without"]).min() > -1e-9, "the added term isn't a covariance")
    # the 80 files
    r = {}
    for t, (s0, _, _) in TRUTHS.items():
        r[t] = np.zeros((16, 16))
        for i in range(16):
            n = f"run/pairs/{t}-half/pair_{t}_half_s{s0 + i}.npz"
            with np.load(io.BytesIO(read(root / n, sha[n])), allow_pickle=False) as z:
                x, y = np.array(z["xsec_flat"], float), np.array(z["xtrue_flat"], float)
            stop(x.shape == y.shape == vol.shape and np.isfinite(x).all() and np.isfinite(y).all(), n)
            X, Y = (np.bincount(m[m >= 0], weights=(v * vol)[m >= 0], minlength=16) for v in (x, y))
            stop((Y > 0).all(), n + ": an empty truth cell")
            r[t][i] = X / Y - 1
    res = {}
    for t, (_, own, beside) in TRUTHS.items():
        b = r[t].mean(axis=0)
        d = r[t] - b
        N = d.T @ d / 15 / 16
        res[t] = {"b": b.tolist(), "standard_error": np.sqrt(np.diag(N)).tolist(), "grade_leaves_out": own}
        for name, C in cov.items():
            less = lambda g: C - np.outer(s[g], s[g]) if g else C  # noqa: E731
            res[t][name] = {"grade": grade(b, N, less(own))}
            if beside != "-":
                res[t][name]["beside"] = grade(b, N, less(beside)) | {"leaves_out": beside}
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "truths": res}, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
