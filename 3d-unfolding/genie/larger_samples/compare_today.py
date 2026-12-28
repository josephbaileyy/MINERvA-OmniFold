#!/usr/bin/env python3
"""The larger samples against today's, before anybody compares them with data (declaration of the larger generator samples, section 5).

    compare_today.py --today TODAY_gen.npz --out NEW.json slice.npz slice.npz slice.npz

The three slices of one generator come from `fill_sums.py merge`, TODAY_gen.npz from nd-unfolding/fd_gencmp_rebuild.py (definition `gen`). Checks:
  complete   every slice with at most 2 % of its pieces missing
  energies   the sampling tests that `merge` made
  types      whole numbers of events, GENIE's weights are events x the slice's factor, and no weight without an event (`fill` has checked that types add up)
  total      the cross section in all bins together, within 3 combined standard errors or within 0.5 %, whichever is more
  spectra    for each of the five variables chi2 of the single spectrum with the statistical errors of both samples; bins with fewer than 25 events in
             today's sample are merged with their neighbour; the probability must be at least 0.001
Prints PASS or FAIL for each check, and no cross section. Exit 0: all passed. 1: one failed, or the files don't belong together.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

AXES = ("pt", "pz", "eavail", "q3", "W")
SLICES = {"nuwro": [[0.5, 10], [10, 50], [50, 100]]}
GENIE_SLICES = [[0, 10], [10, 50], [50, 100]]
MIN_EVENTS, P_MIN, MAX_MISSING = 25, 0.001, 0.02


def chi2_sf(x, k):
    from scipy.stats import chi2
    return float(chi2.sf(x, k))


def groups(events):
    """Bin -> group: neighbours are merged from the left until a group has MIN_EVENTS; what is left at the end joins the last group."""
    out, g, n = [], 0, 0
    for x in events:
        out.append(g)
        n += x
        if n >= MIN_EVENTS:
            g, n = g + 1, 0
    return np.minimum(out, max(g - 1, 0))


def spectrum(new, new_v, old, old_v, events):
    g = groups(events)
    a, b, va, vb = (np.bincount(g, x) for x in (new, old, new_v, old_v))
    chi2 = float(np.sum((a - b) ** 2 / (va + vb)))
    return {"chi2": chi2, "bins": int(a.size), "p": chi2_sf(chi2, a.size), "largest_pull": float(np.max(np.abs(a - b) / np.sqrt(va + vb)))}


def load_slices(paths):
    files = []
    for p in paths:
        with np.load(p, allow_pickle=False) as z:
            files.append(({k: z[k] for k in ("events", "sum_w", "sum_w2")}, json.loads(str(z["meta"]))))
    files.sort(key=lambda f: f[1]["slice_GeV"])
    generator = {f[1]["generator"] for f in files}
    if len(generator) != 1 or [f[1]["slice_GeV"] for f in files] != SLICES.get(min(generator), GENIE_SLICES) or len({json.dumps([f[1]["program_sha256"], f[1]["edges"]]) for f in files}) != 1:
        raise SystemExit("STOP not the three slices of one generator, made by one program")
    return generator.pop(), files


def checks(generator, files, today, edges):
    shape = tuple(len(e) - 1 for e in edges)
    volume = np.ones(())
    for e in edges:
        volume = np.multiply.outer(volume, np.diff(e))
    old, old_v, old_n = today["xsec_flat"].reshape(shape) * volume, today["sumw2_flat"].reshape(shape) * volume ** 2, today["nevt_flat"].reshape(shape)
    i = files[0][1]["definitions"].index("gen")
    new, new_v = (sum(f[0][k][i].sum(axis=0) for f in files).reshape(shape) for k in ("sum_w", "sum_w2"))
    rows = [(f"complete {m['slice_GeV']}", m["pieces_planned"] - m["pieces"] <= MAX_MISSING * m["pieces_planned"], {"pieces": m["pieces"], "planned": m["pieces_planned"]}) for _, m in files]
    rows += [(f"energies {m['slice_GeV']} {t['population']}", bool(t["pass"]), {}) for _, m in files for t in m["sampling_tests"]]
    for a, m in files:
        factor = m["factor"]
        good = np.array_equal(a["events"], np.rint(a["events"])) and (generator == "nuwro" or np.allclose(a["sum_w"], a["events"] * factor, rtol=1e-12, atol=0))
        rows.append((f"types {m['slice_GeV']}", bool(good and ((a["sum_w"] > 0) == (a["events"] > 0)).all() and len(m["types"]) == a["events"].shape[1]), {}))
    a, b, error = new.sum(), old.sum(), float(np.sqrt(new_v.sum() + old_v.sum()))
    rows.append(("total", bool(abs(a - b) <= max(3 * error, 0.005 * b)), {"relative_difference": float(a / b - 1), "combined_relative_error": error / float(b)}))
    for k, name in enumerate(AXES):
        other = tuple(j for j in range(len(AXES)) if j != k)
        s = spectrum(*(x.sum(axis=other) for x in (new, new_v, old, old_v, old_n)))
        rows.append((f"spectrum {name}", s["p"] >= P_MIN, s))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--today", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("slices", nargs=3, type=Path)
    a = ap.parse_args(argv)
    generator, files = load_slices(a.slices)
    with np.load(a.today, allow_pickle=False) as z:
        today, meta = {k: np.asarray(z[k], float) for k in ("xsec_flat", "sumw2_flat", "nevt_flat")}, json.loads(str(z["meta_json"]))
    want = {"nuwro": "nuwro_CHnative"}.get(generator, generator)
    if (meta.get("sample"), meta.get("variant")) != (want, "gen"):
        raise SystemExit(f"STOP {a.today.name} is {meta.get('sample')} {meta.get('variant')}, not {want} gen")
    rows = checks(generator, files, today, [np.asarray(files[0][1]["edges"][k], float) for k in AXES])
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (a.today, *a.slices, Path(__file__))}
    with open(a.out, "x") as f:
        json.dump({"generator": generator, "files_sha256": sha, "checks": [{"check": n, "pass": g, **d} for n, g, d in rows]}, f, indent=1)
        f.write("\n")
    for name, good, d in rows:
        print("PASS" if good else "FAIL", name, " ".join(f"{k}={v:.3g}" for k, v in d.items()))
    return int(not all(g for _, g, _ in rows))


if __name__ == "__main__":
    sys.exit(main())
