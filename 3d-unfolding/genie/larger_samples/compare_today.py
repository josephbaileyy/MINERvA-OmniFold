#!/usr/bin/env python3
"""The larger samples against today's, before anybody compares them with data (declaration of the larger generator samples, section 5).

    compare_today.py --today TODAY_gen.npz TODAY_ana.npz --out NEW.json slice.npz slice.npz slice.npz

The three slices of one generator come from `fill_sums.py merge`, today's two files from nd-unfolding/fd_gencmp_rebuild.py, one for each definition. Checks:
  complete   every slice with at most 2 % of its pieces missing
  energies   the tests of the neutrino energies that `merge` made, every group of events of this generator
  types      whole numbers of events, none negative; GENIE's weights are events x the slice's factor, and their squares events x its square; for NuWro no sum of
             squares below (sum of weights)^2/events; no weight without an event (`fill` has checked that types add up)
  total      for both definitions the cross section in all bins together, within 3 combined standard errors or within 0.5 %, whichever is more
  spectra    for both definitions chi2 of the five single spectra and of two double ones (pT with p_par, E_avail with W), with the statistical errors of both
             samples; bins with fewer than 25 events in today's sample are merged with their neighbour; the probability must be at least 0.001. One common
             factor is fitted, so only the shape counts: `total` has tested the size, and NuWro's own error of its size is the same in all bins
Prints PASS or FAIL for each check, and no cross section. The last line is the statistical error of all bins with p_par above 15 GeV/c, today's and the new one. Exit 0: all passed. 1: one failed, or the files don't belong together.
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
ENERGIES = {"genie_cv": ["CC without 2p2h"], "genie_mec": ["CC without 2p2h", "CC 2p2h"], "nuwro": ["all CC", "CC RES/DIS", "CC QEL/COH/MEC"]}
SAME = ("program_sha256", "flux_sha256", "graphs_sha256", "seed_of_the_directions", "definitions", "types", "edges")          # in all three slices
SPECTRA = ((0,), (1,), (2,), (3,), (4,), (0, 1), (2, 4))
HIGH_PZ = 15.0
# Today's samples at 139.57 MeV: definition `gen`, and `ana` with the first of its five draws of directions.
TODAY = {"genie_cv": ("9519a2af35752d83ae5e7415ef27406ca040aea455a82d9e47d3800cf517da27", "150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267"),
         "genie_mec": ("1085905b54e8989f3b90b2087e18b61c681bfa7e3d3a340e8b1f7102bd1fec45", "adccea4cea50384c14aafb0afba20feaba789d684b9cc4569d572995fa044949"),
         "nuwro": ("63fcc149890bbfb222e47b7847b50bb709fe0b9fe2da143a158abfd539e8ac5f", "e641981b3febf1da45fdf5d671450cd53bb5788ea5f9fc3aed722542c4f2cffe")}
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
    v = va + vb
    b = b * (np.sum(a * b / v) / np.sum(b * b / v))
    chi2 = float(np.sum((a - b) ** 2 / v))
    return {"chi2": chi2, "bins": int(a.size), "p": chi2_sf(chi2, a.size - 1) if a.size > 1 else 1.0, "largest_pull": float(np.max(np.abs(a - b) / np.sqrt(v)))}


def load_slices(paths):
    files = []
    for p in paths:
        with np.load(p, allow_pickle=False) as z:
            files.append(({k: z[k] for k in ("events", "sum_w", "sum_w2")}, json.loads(str(z["meta"]))))
    files.sort(key=lambda f: f[1]["slice_GeV"])
    generator = {f[1]["generator"] for f in files}
    if len(generator) != 1 or [f[1]["slice_GeV"] for f in files] != SLICES.get(min(generator), GENIE_SLICES) or len({json.dumps([f[1][k] for k in SAME]) for f in files}) != 1:
        raise SystemExit("STOP not the three slices of one generator, made by one program from the same inputs")
    generator = generator.pop()
    for _, m in files:
        if [t["population"] for t in m["sampling_tests"]] != ENERGIES[generator]:
            raise SystemExit(f"STOP {m['slice_GeV']}: the energies weren't tested for {ENERGIES[generator]}")
    return generator, files


def checks(generator, files, today, edges):
    shape = tuple(len(e) - 1 for e in edges)
    volume = np.ones(())
    for e in edges:
        volume = np.multiply.outer(volume, np.diff(e))
    rows = [(f"complete {m['slice_GeV']}", m["pieces_planned"] - m["pieces"] <= MAX_MISSING * m["pieces_planned"], {"pieces": m["pieces"], "planned": m["pieces_planned"]}) for _, m in files]
    rows += [(f"energies {m['slice_GeV']} {t['population']}", bool(t["pass"]), {}) for _, m in files for t in m["sampling_tests"]]
    for a, m in files:
        factor = m["factor"]
        n, w, w2 = (a[k] for k in ("events", "sum_w", "sum_w2"))
        good = np.array_equal(n, np.rint(n)) and (n >= 0).all() and ((w > 0) == (n > 0)).all() and ((w2 > 0) == (n > 0)).all() and (w2 * n >= w * w * (1 - 1e-9)).all()
        if generator != "nuwro":
            good = good and np.allclose(w, n * factor, rtol=1e-12, atol=0) and np.allclose(w2, n * factor ** 2, rtol=1e-12, atol=0)
        rows.append((f"types {m['slice_GeV']}", bool(good and len(m["types"]) == n.shape[1]), {}))
    for i, definition in enumerate(files[0][1]["definitions"]):
        t = today[definition]
        old, old_v, old_n = t["xsec_flat"].reshape(shape) * volume, t["sumw2_flat"].reshape(shape) * volume ** 2, t["nevt_flat"].reshape(shape)
        new, new_v = (sum(f[0][k][i].sum(axis=0) for f in files).reshape(shape) for k in ("sum_w", "sum_w2"))
        a, b, error = new.sum(), old.sum(), float(np.sqrt(new_v.sum() + old_v.sum()))
        rows.append((f"total {definition}", bool(abs(a - b) <= max(3 * error, 0.005 * b)), {"relative_difference": float(a / b - 1), "combined_relative_error": error / float(b)}))
        for axes in SPECTRA:
            other = tuple(j for j in range(len(AXES)) if j not in axes)
            s = spectrum(*(x.sum(axis=other).reshape(-1) for x in (new, new_v, old, old_v, old_n)))
            rows.append((f"spectrum {definition} {' x '.join(AXES[j] for j in axes)}", s["p"] >= P_MIN, s))
        if definition == "gen":
            high = np.asarray(edges[1][:-1]) >= HIGH_PZ
            better = {k: float(np.sqrt(v[:, high].sum()) / x[:, high].sum()) for k, x, v in (("today", old, old_v), ("new", new, new_v))}
    return rows, better


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--today", type=Path, nargs=2, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("slices", nargs=3, type=Path)
    a = ap.parse_args(argv)
    generator, files = load_slices(a.slices)
    today = {}
    for path, definition, sha in zip(a.today, ("gen", "ana"), TODAY[generator]):
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise SystemExit(f"STOP {path.name} isn't today's {generator} {definition}")
        with np.load(path, allow_pickle=False) as z:
            today[definition] = {k: np.asarray(z[k], float) for k in ("xsec_flat", "sumw2_flat", "nevt_flat")}
    rows, better = checks(generator, files, today, [np.asarray(files[0][1]["edges"][k], float) for k in AXES])
    sha = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (*a.today, *a.slices, Path(__file__))}
    with open(a.out, "x") as f:
        json.dump({"generator": generator, "files_sha256": sha, "statistical_error_above_15_GeV_pz": better, "checks": [{"check": n, "pass": g, **d} for n, g, d in rows]}, f, indent=1)
        f.write("\n")
    for name, good, d in rows:
        print("PASS" if good else "FAIL", name, " ".join(f"{k}={v:.3g}" for k, v in d.items()))
    print("statistical error above p_par = 15 GeV/c:", " ".join(f"{k}={v:.3g}" for k, v in better.items()))
    return int(not all(g for _, g, _ in rows))


if __name__ == "__main__":
    sys.exit(main())
