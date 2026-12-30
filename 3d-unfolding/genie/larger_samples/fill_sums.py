#!/usr/bin/env python3
"""The larger GENIE and NuWro samples as sums in the 65,856 fine bins, by reaction type (declaration of the larger generator samples, sections 3 to 5).

    fill_sums.py fill  --generator G --slice LO HI --piece K --flat flat.root --asked N --pools FOLDER --seed S --out piece.npz
    fill_sums.py merge --generator G --slice LO HI --planned P --flux flux_phi_t.json --graphs xsec_graphs_to_100GeV.root --out slice.npz piece.npz [...]

G is genie_cv, genie_mec or nuwro. `fill` reads the flat file of one generator process. Which events count, and their pT, p_par, E_avail, q3 and W, come from the
functions that made today's samples (nd-unfolding/fd_gencmp_rebuild.py), in two definitions:
  gen   neutrino along the axis, the generator's own W
  ana   muon angle from the beam axis with one drawn neutrino direction for each event, W with the struck nucleon's mass, W^2 < 0 left out
The draws depend only on S, the generator, the slice and the piece. `merge` adds the pieces of one slice and gives every event its weight:
  genie_cv   S/N, S = int flux x sigma_CC dE / whole flux over the slice, N = charged-current events made
  genie_mec  the same S, N = charged-current events that aren't 2p2h (the table's total holds no 2p2h)
  nuwro      NuWro's weight x the slice's share of the flux / all events
It writes sum_w and sum_w2 (cm^2 for each nucleon in the bin, not divided by its width) and events, each with the axes (definition, type, bin), and prints
the test of the neutrino energies: today's (gen5d_flux_reweight.sampling_test) with a second way to pass, see `judge`. Exit 0: written. Any other: STOP, nothing written.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "nd-unfolding"))
import fd_gencmp_rebuild as R  # noqa: E402
import slice_flux  # noqa: E402

GENERATORS = ("genie_cv", "genie_mec", "nuwro")
DEFINITIONS = ("gen", "ana")
TYPES = ("qe", "2p2h", "resonance", "dis", "coherent", "other")
FLAGS = ("qel", "mec", "res", "dis", "coh")                     # GENIE's flags of the first five types
DYN = {0: 0, 8: 1, 2: 2, 4: 3, 6: 4}                            # NuWro's channel code -> type (event1.h of nuwro_21.09.1); all others: 5
NUWRO = ("cc", "pt", "pz", "eavail", "W", "weight", "Enu", "q0", "q3", "hitnuc", "dyn")
MAX_MISSING = 0.02
P_MIN = 0.001


def stop(why):
    raise SystemExit("STOP " + why)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analysis():
    """gen_to_xsec5d of this checkout: the bins, the phase space and the readers of today's samples."""
    g5 = R.gfr.load_g5(str(REPO))
    if (g5.g3d.MASS_PI_PM, int(np.prod(g5.SHAPE))) != (0.13957, R.N_FINE):
        stop("the charged pion's mass or the number of bins isn't today's")
    return g5


def types_genie(d):
    f = np.array([np.asarray(d[k]).astype(bool) for k in FLAGS])
    if np.any(f.sum(axis=0) > 1):
        stop(f"{int(np.sum(f.sum(axis=0) > 1))} events have two of the flags {' '.join(FLAGS)}")
    return np.where(f.any(axis=0), f.argmax(axis=0), 5)


def types_nuwro(dyn):
    t = np.full(np.asarray(dyn).size, 5)
    for code, k in DYN.items():
        t[np.asarray(dyn) == code] = k
    return t


def read(ROOT, g5, generator, flat):
    """(the events as fd_gencmp_rebuild takes them, their types, their weights before `merge`, the events that `merge` divides by)"""
    if generator == "nuwro":
        d = {k: np.asarray(v) for k, v in ROOT.RDataFrame("nuwro_obs", flat).AsNumpy(list(NUWRO)).items()}
        part = R.nuwro_part("", d, g5, None, {})
        return part, types_nuwro(d["dyn"]), np.asarray(d["weight"], float), np.ones(part.n, bool)
    d = ROOT.RDataFrame("gst", flat).Define("eav5d", g5.EAVAIL_CPP).AsNumpy(R.mp5.RAW + ["qel", "res", "dis", "coh"])
    part, t = R.genie_part("", d, g5, None, {}), types_genie(d)
    if not part.info["nu_along_z"]:
        stop("a neutrino that doesn't fly along the axis")
    return part, t, np.ones(part.n), part.cc & (t != 1) if generator == "genie_mec" else part.cc


def fill(g5, generator, name, part, types, weights, pools, seed):
    """{array: values} in the axes (definition, type, bin). A type's sums must add up to those of all events."""
    part.name = name
    edges = [g5.EDGES[a] for a in g5.AXES]
    out = {k: np.zeros((len(DEFINITIONS), len(TYPES), R.N_FINE)) for k in ("events", "sum_w", "sum_w2")}
    dropped = []
    for i, definition in enumerate(DEFINITIONS):
        n, phi = (None, None) if definition == "gen" else R.directions("larger-" + generator, part, seed, pools)
        keep, cols, counts = R.select(part, n, phi, definition)
        dropped.append(counts["n_W2_negative_dropped"])
        x, w, t = [cols[a] for a in g5.AXES], weights[keep], types[keep]
        for key, v in (("events", None), ("sum_w", w), ("sum_w2", w * w)):
            for k in range(len(TYPES)):
                m = t == k
                out[key][i, k] = g5.hist([a[m] for a in x], None if v is None else v[m], edges).reshape(-1)
            whole, parts = g5.hist(x, v, edges).reshape(-1), out[key][i].sum(axis=0)
            if not (np.array_equal(whole, parts) if v is None else np.allclose(whole, parts, rtol=1e-12, atol=0)):
                stop(f"the types don't add up to all events ({definition}, {key})")
    return {**out, "dropped": np.array(dropped)}


def slice_name(generator, lo, hi):
    if (lo, hi) not in ((slice_flux.NUWRO_FIRST if generator == "nuwro" else slice_flux.SLICES[0]), *slice_flux.SLICES[1:]):
        stop(f"{lo:g} to {hi:g} GeV isn't a slice of {generator}")
    return f"{lo:g}-{hi:g}"


def cmd_fill(a):
    name = slice_name(a.generator, *a.slice)
    ROOT, g5 = R.gfr.import_root(), analysis()
    # 1.6 GB in all: one copy in the node's memory for all processes
    pools = [np.load(a.pools / f"pool_b{b}.npy", mmap_mode="r", allow_pickle=False) for b in range(len(R.kin.ENU_BINS_GEV) - 1)]
    part, types, weights, population = read(ROOT, g5, a.generator, str(a.flat))
    if part.n != a.asked:
        stop(f"{part.n} events, not {a.asked}")
    if not (np.isfinite(weights).all() and (weights > 0).all()):
        stop("a weight that isn't above zero")
    out = fill(g5, a.generator, f"{name}:{a.piece}", part, types, weights, pools, a.seed)
    label = [a.generator, name, str(a.seed), str(a.piece)]
    with open(a.out, "xb") as f:
        np.savez_compressed(f, **out, label=np.array(label), made=part.n, cc=int(part.cc.sum()), population=int(population.sum()), weight_mean=weights.mean(),
                            enu=part.enu[part.cc], enu_type=types[part.cc].astype(np.int8))
    print("piece", *label, "events", part.n, "charged-current", int(part.cc.sum()), "in the bins", *(int(x) for x in out["events"].sum(axis=(1, 2))))


def flux_of(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != slice_flux.FLUX_SHA256:
        stop("the flux isn't the committed one")
    j = json.loads(raw)
    return np.asarray(j["edges"], float), np.asarray(j["content"], float)


def factor(generator, edges, content, lo, hi, sigma, made, population):
    """What each event's weight is multiplied by."""
    inside = slice_flux.contents(edges, content, lo, hi)
    if generator == "nuwro":
        return float(inside.sum() / content.sum() / made)
    return float(np.sum(inside / np.diff(edges) * sigma.bin_integrals(edges)) / content.sum() / population)


def judge(t, limit):
    """Today's rule asks for a probability of 0.001. The expected energies are only nearly right: inside an energy bin NuWro's cross section, and that of 2p2h or
    quasi-elastic events, isn't GENIE's total. With ten times today's events such small differences alone would fail. So a chi2 also passes if the
    energies are off by at most `limit`: the root mean square of (made - expected)/expected over the events, without chance: sqrt((chi2 - ndf)/events)."""
    parts = {"across the bins": t["across_bins_content_proportional"], "inside the bins": t["within_bin_uniform_x_sigma"]}
    off = {k: float(np.sqrt(max(0.0, x["chi2"] - x["ndf"]) / max(t["n_events"], 1))) for k, x in parts.items()}
    good = all(x["p"] is None or x["p"] >= P_MIN or off[k] <= limit for k, x in parts.items())
    return {**t, "pass_by_probability_alone": t["pass"], "relative_deviation": off, "limit": limit, "pass": bool(good and t["n_outside_generation_bins"] == 0)}


def sampling(generator, enu, types, edges, content, lo, hi, sigma):
    """The test of the neutrino energies for the same groups of events as in gen5d_flux_supplement.cmd_supplement. 1 % for all events together, 3 % for a part of
    them, whose own cross section grows in another way: about 0.6 to 1.4 % for a constant one. A flux read wrongly gives 7 % and more."""
    inside = slice_flux.contents(edges, content, lo, hi)
    groups = ([("all CC", types >= 0, False, 0.01), ("CC RES/DIS", (types == 2) | (types == 3), False, 0.03), ("CC QEL/COH/MEC", (types != 2) & (types != 3), False, 0.03)]
              if generator == "nuwro" else [("CC without 2p2h", types != 1, True, 0.01)] + ([("CC 2p2h", types == 1, False, 0.03)] if generator == "genie_mec" else []))
    return [judge(R.gfr.sampling_test(enu[m], edges, inside, lo, hi, sigma, strict, label), limit) for label, m, strict, limit in groups]


def cmd_merge(a):
    name = slice_name(a.generator, *a.slice)
    missing = a.planned - len(a.pieces)
    if missing < 0 or missing > MAX_MISSING * a.planned:
        stop(f"{len(a.pieces)} pieces of {a.planned}")
    total, enu, types, means, seen = {}, [], [], [], set()
    for p in a.pieces:
        with np.load(p, allow_pickle=False) as z:
            generator, piece_slice, seed, k = z["label"].tolist()
            if (generator, piece_slice) != (a.generator, name) or k in seen or (seen and seed != first):
                stop(f"{p} is piece {k} of {generator} {piece_slice} with seed {seed}: another sample, or twice")
            first = seed
            seen.add(k)
            for key in ("events", "sum_w", "sum_w2", "dropped", "made", "cc", "population"):
                total[key] = total.get(key, 0) + z[key]
            total["weight"] = total.get("weight", 0.0) + float(z["weight_mean"]) * int(z["made"])
            means.append(float(z["weight_mean"]))
            enu.append(z["enu"])
            types.append(z["enu_type"])
    edges, content = flux_of(a.flux)
    sigma = R.gfr.SigmaCC(R.gfr.import_root(), str(a.graphs), "CH")
    ends = [float(g.GetX()[g.GetN() - 1]) for g in sigma.graphs]         # one for each nucleus
    if min(ends) < slice_flux.SLICES[-1][1] - 1e-6:
        stop(f"the cross-section tables end at {ends} GeV")
    f = factor(a.generator, edges, content, *a.slice, sigma, int(total["made"]), int(total["population"]))
    tests = sampling(a.generator, np.concatenate(enu), np.concatenate(types), edges, content, *a.slice, sigma)
    meta = {"generator": a.generator, "slice_GeV": list(a.slice), "seed_of_the_directions": int(first), "pieces": len(seen), "pieces_planned": a.planned,
            "made": int(total["made"]), "charged_current": int(total["cc"]), "population": int(total["population"]), "factor": f,
            "cross_section_of_the_slice_cm2": f * (total["weight"] if a.generator == "nuwro" else int(total["cc"])),
            "mean_weight_of_each_piece": means, "dropped_W2_negative": dict(zip(DEFINITIONS, (int(x) for x in total["dropped"]))), "definitions": DEFINITIONS, "types": TYPES, "edges": {k: v.tolist() for k, v in analysis().EDGES.items()},
            "flux_sha256": slice_flux.FLUX_SHA256, "graphs_sha256": sha256(a.graphs), "program_sha256": sha256(__file__), "sampling_tests": tests}
    with open(a.out, "xb") as h:
        np.savez_compressed(h, events=total["events"], sum_w=total["sum_w"] * f, sum_w2=total["sum_w2"] * f * f, meta=json.dumps(meta))
    for t in tests:
        print("sampling", a.generator, name, t["population"], "PASS" if t["pass"] else "FAIL")
    print("slice", a.generator, name, "pieces", len(seen), "of", a.planned, "events", int(total["made"]))


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="mode", required=True)
    for mode in ("fill", "merge"):
        p = sub.add_parser(mode, allow_abbrev=False)
        p.add_argument("--generator", choices=GENERATORS, required=True)
        p.add_argument("--slice", nargs=2, type=float, required=True)
        p.add_argument("--out", type=Path, required=True)
        if mode == "fill":
            p.add_argument("--piece", type=int, required=True)
            p.add_argument("--flat", type=Path, required=True)
            p.add_argument("--asked", type=int, required=True)
            p.add_argument("--pools", type=Path, required=True)
            p.add_argument("--seed", type=int, required=True)
        else:
            p.add_argument("--planned", type=int, required=True)
            p.add_argument("--flux", type=Path, required=True)
            p.add_argument("--graphs", type=Path, required=True)
            p.add_argument("pieces", nargs="+", type=Path)
    a = ap.parse_args(argv)
    a.slice = tuple(a.slice)
    (cmd_fill if a.mode == "fill" else cmd_merge)(a)


if __name__ == "__main__":
    main()
