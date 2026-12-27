"""review's own recalculation of ENS1's 96 single runs (stage 2). From RULES.md 779f81fa; the bias, its noise and November's limits are written out here again.

    recalc-ens1.py <s.out, the fetched tar> <FILES.sha256> <ens1_stage2.json> <h2_definition.json> <new output file>

The tar is read in place, each file against its sum. If a check fails nothing is written. Prints no number: it writes one JSON file and prints that file's sum.
The map of the sixteen cells is recalc-five.py's, whose sum is checked.
"""
import hashlib
import importlib.util
import io
import json
import math
import sys
import tarfile
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.stats import binom

FIVE = Path(__file__).resolve().parent / "recalc-five.py"
if hashlib.sha256(FIVE.read_bytes()).hexdigest() != "8f8a4dc129c88803b8cf2dd74900316dbe52357735ff7587143232bd74786cab":
    raise SystemExit("STOP before any number: recalc-five.py has another sum")
_s = importlib.util.spec_from_file_location("five", FIVE)
F5 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(F5)
SUMS = {"list": "645138a3be6b08346448a6b0db720bb2929b5d51b599974dc12fbacda3e6710b", "november": "c2ee701d7c23643b257f633410c8416d4ca4e8ce5eb8b8ad38ff3afd244c01fd",
        "cells": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
ROOT, GIBUU, N = "/pscratch/sd/j/josephrb/ens1-a1-20261108/", "stage0c_gibuu", 96


def stop(ok, what):
    if not ok:
        raise SystemExit("STOP before any number: " + what)


def sizes(b, s):
    """rms and maximum of a bias, and their noise to first order with independent cells."""
    r, k = math.sqrt(math.fsum(x * x for x in b) / len(b)), int(np.argmax(np.abs(b)))
    return (r, abs(float(b[k]))), (math.sqrt(math.fsum((x * y / r) ** 2 for x, y in zip(b, s))) / len(b), float(s[k]))


def compare(be, se, bf, sf):
    (re, me), (nre, nme) = sizes(be, se)
    (rf, mf), (nrf, nmf) = sizes(bf, sf)
    lim = 3.6 * math.sqrt(nre ** 2 + nrf ** 2), 3.6 * math.sqrt(nme ** 2 + nmf ** 2)
    return {"rms": re, "rms_control": rf, "delta_rms": lim[0], "max": me, "max_control": mf, "delta_max": lim[1]}, (re - rf > lim[0], me - mf > lim[1])


def part(k):
    """A count of the 96 with its Clopper-Pearson interval, from the binomial tails themselves."""
    lo = 0.0 if k == 0 else brentq(lambda p: binom.sf(k - 1, N, p) - 0.025, 1e-12, 1 - 1e-12, xtol=1e-14)
    hi = 1.0 if k == N else brentq(lambda p: binom.cdf(k, N, p) - 0.025, 1e-12, 1 - 1e-12, xtol=1e-14)
    return {"count": int(k), "share": k / N, "interval95": [lo, hi]}


def main(argv, sums=SUMS):
    stop(len(argv) == 5, "usage: see the top of this file")
    tar, out = Path(argv[0]), Path(argv[4])
    stop(not out.exists(), f"{out} exists")
    raw = {k: Path(p).read_bytes() for k, p in zip(("list", "november", "cells"), argv[1:4])}
    for k, b in raw.items():
        stop(hashlib.sha256(b).hexdigest() == sums[k], f"the {k} file has another sum")
    stop((tar.parent / "s-rc.txt").read_text().split() == ["0"], "the fetch didn't end with 0")
    old = json.loads(raw["november"])
    truths, sf, se = sorted(old["bias"]), np.array(old["s_F"], float), np.array(old["s_E_scaled"], float)
    stop(len(truths) == 17 and GIBUU in truths and sf.shape == se.shape == (16,), "November's result")
    want = dict(reversed(ln.split("  ")) for ln in raw["list"].decode().splitlines())
    name = {f"{ROOT}runs/closure/{t}/ens1_{t}_k{k:03d}_s991000.npz": (t, k) for t in truths for k in range(1, N + 1)}
    name |= {f"{ROOT}refs/runs/control/closure/{t}/stab_control_{t}_s991000.npz": (t, 0) for t in truths}
    stop(set(want) == set(name) and len(want) == 17 * 97, "the list isn't 96 runs and one comparison run for each truth")
    m, vol = F5.cell_map(json.loads(raw["cells"]))
    to = lambda v: np.bincount(m[m >= 0], weights=(v * vol)[m >= 0], minlength=16)
    b, X, Y, spec = {}, {}, {}, {}
    try:
        with tarfile.open(tar, "r:") as fh:
            for f in fh:
                full = ROOT + f.name
                stop(full in name and name[full] not in X and f.isreg(), f"{f.name}: not on the list, or twice")
                data = fh.extractfile(f).read()
                stop(hashlib.sha256(data).hexdigest() == want[full], f"{f.name}: another sum")
                t, k = name[full]
                with np.load(io.BytesIO(data), allow_pickle=False) as z:
                    x, y, meta = np.array(z["xsec_flat"], float), np.array(z["xtrue_flat"], float), json.loads(str(z["meta"]))
                stop(x.shape == y.shape == vol.shape and np.isfinite(x).all() and np.isfinite(y).all(), f"{f.name}: shape or values")
                if k:
                    e = meta["ens1"]
                    stop((e["mode"], e["truth"], e["k"]) == ("closure", t, k) and set(e["moved_rows"].values()) == {0}, f"{f.name}: another run, or an event changed its bin")
                    stop(spec.setdefault(t, y.tobytes()) == y.tobytes(), f"{t}: two true spectra")
                X[t, k], Y[t, k] = to(x), to(y)
    except (tarfile.TarError, EOFError) as err:
        stop(False, f"the tar: {err}")
    stop(len(X) == len(name), "files are missing")
    for t in truths:
        run = np.array([X[t, k] / Y[t, k] - 1 for k in range(1, N + 1)])
        b[t] = run, run.mean(axis=0), X[t, 0] / Y[t, 0] - 1               # one true spectrum: E's bias is the mean bias
        now, worse = compare(b[t][1], se, b[t][2], sf)
        stop(all(abs(v - old["bias"][t][k]) <= 1e-9 * abs(old["bias"][t][k]) for k, v in now.items()) and old["bias"][t]["no_worse"] is (not any(worse)), f"{t}: November's result doesn't come out again")
    rng, res, near = np.random.default_rng(20261226), {}, {}
    pick = rng.integers(0, N, (10_000, N))
    worse_at = np.zeros((17, N), bool)
    for i, t in enumerate(truths):
        run, e, f = b[t]
        c = [compare(e, se, r, sf) for r in run]
        worse_at[i] = [any(w) for _, w in c]
        boot = np.array([sizes(run[p].mean(axis=0), se)[0] for p in pick]) if t == GIBUU else np.stack([(lambda q: (np.sqrt((q ** 2).mean(axis=1)), np.abs(q).max(axis=1)))(np.stack([run[pick[:, j]] for j in range(N)]).mean(axis=0))], axis=0)[0].T
        res[t] = {"november_worse_against": part(int(worse_at[i].sum()))}
        for j, key in enumerate(("rms", "max")):
            v = [sizes(r, sf)[0][j] for r in run]
            ve, vf = sizes(e, se)[0][j], sizes(f, sf)[0][j]
            line = v + [vf]
            near[t, key] = [1 + sum(x < y for x in line) for y in line]
            res[t][key] = {"F_place": near[t, key][-1], "better_than_F": part(sum(x < vf for x in v)), "better_than_E": part(sum(x < ve for x in v)), "F": vf, "E": ve,
                           "smallest": min(v), "p5_p50_p95": [float(np.quantile(v, q)) for q in (.05, .5, .95)], "largest": max(v), "mean": math.fsum(v) / N, "sd": float(np.std(v, ddof=1)),
                           "sd_assumed_for_F": sizes(f, sf)[1][j], "E_sd_bootstrap": float(np.std(boot[:, j], ddof=1)), "worse_in_this_measure": int(sum(w[j] for _, w in c))}
    other = {}
    for key in ("rms", "max"):
        for kind, hit in (("good", lambda p: p <= 4), ("bad", lambda p: p >= 94)):
            n = [sum(hit(near[t, key][j]) for t in truths if t != GIBUU) for j in range(N + 1)]
            other[f"{key}_{kind}"] = {"F": n[-1], "largest_of_the_96": max(n[:-1]), "F_above_all": n[-1] > max(n[:-1])}
    p, s = res[GIBUU]["rms"]["F_place"], res[GIBUU]["november_worse_against"]["share"]
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "case": "unusually good" if p <= 4 else "unusually bad" if p >= 94 else "ordinary",
                       "number_4": "below 10%" if s < .1 else "above 90%" if s > .9 else "10% to 90%", "one_or_more_of_17": part(int(worse_at.any(axis=0).sum())), "other_16": other, "truths": res}, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
