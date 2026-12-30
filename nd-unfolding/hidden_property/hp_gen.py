#!/usr/bin/env python3
"""Step 2 of HIDDEN-PLAN.md: one generator's events in each class and fine cell.

The five observables, the selection and the weights are those of gen_to_xsec5d.py, the program that made the closure truths
(139.57 MeV); its extract functions are called unchanged. This file adds each event's particles. CONTROL: for every selected
event, pT, p-parallel and the available energy worked out here from all its particles must equal that program's. If one event
differs, nothing is written.

Events are counted as generated, without the flux correction of the closure truths and without the extra events above 50 GeV: at
equal pT, p-parallel, q3 and W the neutrino's energy is fixed, so the correction is the same for every class of a fine cell.

MEASURES: the shares of the classes. CANNOT AUTHORIZE: a run, or a change of a number, a method or an uncertainty.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "missed_event"), str(HERE.parent.parent / "3d-unfolding/genie")]
import hp_cost as C  # noqa: E402
import hp_count as H  # noqa: E402

GENERATORS = ("genie_cv", "genie_mec", "nuwro", "gibuu")
CHUNK = 500_000
HYDROGEN = 1000010010
MUON_IDS = (901, 902, 903)                       # gibuu_to_xsec_eavailW.MUON_IDS
NEUTRINO_IDS = (911, 912, 913)
# GiBUU's codes, from its code/database/IdTable.f90 (sha256 67b31fd5..., address in README.md). Strange: the baryons Lambda (32) to Omega
# (55), the charmed Xi_c, Xi_c* and Omega_c (59 to 61), the kaons (110 to 113) and D_s (118 to 121).
GIBUU_STRANGE = (*range(32, 56), 59, 60, 61, *range(110, 114), *range(118, 122))
# Others that can be in a final state, as PDG codes (only what they aren't is used): eta, eta', phi, and the charmed ones, which GiBUU
# leaves undecayed. Its short-lived resonances (2 to 31, rho, sigma, omega, f2) are refused: they would hide protons and pions.
GIBUU_OTHER = {102: 221, 106: 331, 107: 333, 56: 4122, 57: 4212, 58: 4214, 108: 441, 109: 443, 114: 421, 115: -421, 116: 423, 117: -423}
TOL = 1e-9                                       # GeV, for sums in another order
need = H.need


# ------------------------------------------------------------------------------------------- the particles
def eavail(event, pdg, E, n: int) -> np.ndarray:
    """The available energy in GeV from all particles, as in genie_to_xsec3d.eavail_true, at 139.57 MeV."""
    a = np.abs(pdg)
    part = np.where((pdg == 22) | (pdg == 111), E, 0) + np.where(a == 211, E - H.M_PI / 1000, 0) + np.where(pdg == 2212, E - H.M_P / 1000, 0)
    return np.bincount(event, part, n)


def charmed(code: np.ndarray) -> np.ndarray:
    """Hadrons with a charm quark. Only GiBUU leaves them undecayed; the share is for the report."""
    a = np.abs(code)
    return (a > 100) & (a < 100000) & ((a // 10 % 10 == 4) | (a // 100 % 10 == 4) | (a // 1000 % 10 == 4))


def gibuu_code(pid: np.ndarray, charge: np.ndarray) -> np.ndarray:
    """PDG codes for GiBUU's codes and charges. Every strange particle becomes a kaon's code: only its strangeness is used."""
    out = np.zeros(len(pid), np.int64)
    for p, q, code in ((1, 1, 2212), (1, 0, 2112), (1, -1, -2212), (101, 1, 211), (101, -1, -211), (101, 0, 111), (999, 0, 22)):
        out[(pid == p) & (charge == q)] = code
    out[np.isin(pid, GIBUU_STRANGE)] = 321
    for p, code in GIBUU_OTHER.items():
        out[pid == p] = code
    out[np.isin(np.abs(pid), MUON_IDS)] = 13
    out[np.isin(np.abs(pid), NEUTRINO_IDS)] = 14
    need(np.all(out != 0), f"unknown GiBUU codes: {sorted(set(pid[out == 0].tolist()))[:9]}")
    return out


def gibuu_events(files) -> dict:
    """The particles of GiBUU's events, in the order of gen_to_xsec5d.extract_gibuu: file by file, events by run and number."""
    kept, first = [], 0
    pts, pzs = [], []
    for fn in files:
        d = np.atleast_2d(np.loadtxt(fn, comments="#"))
        key = d[:, 0].astype(np.int64) * 10_000_000 + d[:, 1].astype(np.int64)
        names, event = np.unique(key, return_inverse=True)
        event = event.ravel()
        pid, w = d[:, 2].astype(int), d[:, 4]
        mu = np.isin(pid, MUON_IDS)
        pt, pz, wt = np.full(len(names), np.nan), np.full(len(names), np.nan), np.zeros(len(names))
        pt[event[mu]], pz[event[mu]], wt[event[mu]] = np.hypot(d[mu, 9], d[mu, 10]), d[mu, 11], w[mu]
        ok = np.isfinite(pt) & (wt > 0)
        on = ok[event] & (w != 0) & ~mu
        number = np.cumsum(ok) - 1 + first
        kept.append((number[event[on]], gibuu_code(pid[on], d[on, 3].astype(int)), d[on][:, [8, 9, 10, 11]]))
        pts.append(pt[ok])
        pzs.append(pz[ok])
        first += int(ok.sum())
    event, pdg, p4 = (np.concatenate([k[i] for k in kept]) for i in range(3))
    return {"pt": np.concatenate(pts), "pz": np.concatenate(pzs), "event": event, "pdg": pdg, "p4": p4, "hydrogen": np.zeros(first, bool)}


# One long column of a per-event array, filled by ROOT itself (review's; AsNumpy would make one Python object for each event).
ONE_COLUMN = """
#ifndef HP_ONE_COLUMN
#define HP_ONE_COLUMN
template <class T> std::vector<T> hp_one_column(ROOT::RDF::RNode d, const std::string& c) {
  std::vector<T> out;
  d.Foreach([&](const ROOT::RVec<T>& v) { out.insert(out.end(), v.begin(), v.end()); }, {c});
  return out;
}
#endif
"""


def root_events(files, tree: str, cc: str) -> dict:
    """The particles of the charged-current events in a GENIE gst tree, or in the tree of the same form that
    nuwro_particles.C writes. The only place that needs ROOT."""
    import ROOT
    need(not ROOT.IsImplicitMTEnabled(), "ROOT runs with several threads: the order of the events would be lost")
    ROOT.gInterpreter.Declare(ONE_COLUMN)
    single, long = ("nf", "pxl", "pyl", "pzl", "tgt"), ("pdgf", "Ef", "pxf", "pyf", "pzf")
    col = {k: [] for k in single + long}
    for fn in files:
        d = ROOT.RDataFrame(tree, str(fn)).Filter(cc)
        n, node = d.AsNumpy(list(single)), ROOT.RDF.AsRNode(d)
        for k in single:
            col[k].append(n[k])
        for k in long:
            col[k].append(np.array(ROOT.hp_one_column["int" if k == "pdgf" else "double"](node, k)))
            need(len(col[k][-1]) == n["nf"].sum(), f"{k}: another number of particles than nf says")
    c = {k: np.concatenate(v) for k, v in col.items()}
    return {"pt": np.hypot(c["pxl"], c["pyl"]), "pz": np.asarray(c["pzl"], float), "event": np.repeat(np.arange(len(c["nf"])), c["nf"]),
            "pdg": c["pdgf"].astype(np.int64), "p4": np.column_stack([c[k] for k in long[1:]]).astype(float), "hydrogen": np.asarray(c["tgt"]) == HYDROGEN}


# ------------------------------------------------------------------------------------------- the control
def select(mine: dict, theirs: dict, max_angle: float) -> np.ndarray:
    """The rows of ``mine`` that gen_to_xsec5d selected, after the control; ``theirs`` is its record of the selected events."""
    pt, pz = mine["pt"], mine["pz"]
    e_t, e_z = theirs["edges"][0], theirs["edges"][1]
    on = np.isfinite(pt) & np.isfinite(pz) & (pt >= e_t[0]) & (pt <= e_t[-1]) & (pz >= e_z[0]) & (pz <= e_z[-1])
    on[on] &= np.arctan2(pt[on], pz[on]) < max_angle
    rows = np.flatnonzero(on)
    need(len(rows) == len(theirs["pt"]), f"{len(rows)} events selected here, {len(theirs['pt'])} there")
    ours = eavail(mine["event"], mine["pdg"], mine["p4"][:, 0], len(pt))[rows]
    for k, a in (("pt", pt[rows]), ("pz", pz[rows]), ("eavail", ours)):
        b = np.asarray(theirs[k], float)
        need(np.all(np.abs(a - b) <= TOL * np.maximum(1, np.abs(b))), f"{k} differs from the closure truths' program")
    return rows


def count(mine: dict, theirs: dict, edges, max_angle: float) -> dict:
    """The tables: the main property on all six grids, once more without hydrogen, and the single properties."""
    rows = select(mine, theirs, max_angle)
    weight = np.asarray(theirs.get("weight_raw", np.ones(len(rows))), float)
    coords = np.column_stack([np.asarray(theirs[a], float) for a in H.AXES])
    number = np.full(len(mine["pt"]), -1, np.int64)
    number[rows] = np.arange(len(rows))
    at = number[mine["event"]]
    order = np.flatnonzero(at >= 0)
    order = order[np.argsort(at[order], kind="stable")]
    ends = np.searchsorted(at[order], np.arange(0, len(rows) + CHUNK, CHUNK).clip(max=len(rows)))
    klass, share = {k: np.empty(len(rows), np.int64) for k in H.PROPERTIES}, dict.fromkeys(("full_list", "neutral_pion_stored", "photon_stored", "nucleus_listed", "charm_listed"), 0.0)
    charm = np.zeros(len(rows), bool)
    for i, start in enumerate(range(0, len(rows), CHUNK)):
        n, pick = min(CHUNK, len(rows) - start), order[ends[i]:ends[i + 1]]
        P, size = H.listed(at[pick] - start, mine["pdg"][pick], 1000 * mine["p4"][pick], n)
        for k, v in H.classes(P).items():
            klass[k][start:start + n] = v
        w, code = weight[start:start + n], np.rint(P[..., 4]).astype(np.int64)
        for k, on in (("full_list", size >= H.SLOTS), ("neutral_pion_stored", (code == 111).any(1)), ("photon_stored", (code == 22).any(1)),
                      ("nucleus_listed", (np.abs(code) > 10**9).any(1)), ("charm_listed", charmed(code).any(1))):
            share[k] += w[on].sum()
        charm[start:start + n] = charmed(code).any(1)
    out, light = {}, mine["hydrogen"][rows]
    for g in ("base", *H.AXES):
        e, old = H.halved(edges, None if g == "base" else g)
        cell = H.fine(coords, e)
        for name, w_on in (("main", np.ones(len(rows), bool)), ("main-without-hydrogen", ~light)):
            if name == "main" or light.any():
                out |= {f"{name}/{g}/{k}": v for k, v in H.generator_table(np.where(w_on, cell, -1), klass["main"], weight, len(old), C.N_CLASS).items()}
        if g == "base":
            on = charm & (cell >= 0)
            out["charm/base/w"] = np.bincount(cell[on], weight[on], len(old))   # for the report: its share in each of the sixteen cells
            for p, n_class in H.PROPERTIES.items():
                if p != "main":
                    out |= {f"{p}/base/{k}": v for k, v in H.generator_table(cell, klass[p], weight, len(old), n_class).items()}
    return {"tables": out, "record": {"events": len(rows), "on_hydrogen": int(light.sum()), "weight_shares": {k: float(v / weight.sum()) for k, v in share.items()}}}


# ------------------------------------------------------------------------------------------- the program
def pinned(listing: Path) -> list[Path]:
    """The files of a list "sha256  path", each checked. They are the job's own copies (hp_inputs.py): ROOT and loadtxt move access times."""
    import met_partb as B
    rows = [x.split(None, 1) for x in listing.read_text().splitlines() if x.strip()]
    need(rows and all(len(r) == 2 for r in rows), "the list of files can't be read")
    for sha, path in rows:
        B.require_sha(Path(path.strip()), sha)
    return [Path(p.strip()) for _, p in rows]


def read(generator: str, files: list[Path], flats: list[Path]) -> tuple[dict, dict, list, float]:
    """This generator's particles, and gen_to_xsec5d's record of the same events."""
    import gen_to_xsec5d as G
    edges = [np.asarray(G.EDGES[a], float) for a in H.AXES]
    if generator == "gibuu":
        mine, theirs = gibuu_events(files), G.extract_gibuu([str(f) for f in files])[0]
    elif generator == "nuwro":
        mine, theirs = root_events(files, "nuwro_particles", "cc == 1"), G.extract_nuwro([str(f) for f in flats], [str(f) for f in flats])[0]
    else:
        need(len(files) == 1, "GENIE has one file")
        genie = [str(files[0].parent / x) for x in ("xsec_graphs.root", "flux_mefhc_numu.root")]
        mine = root_events(files, "gst", "cc")
        theirs = G.extract_genie(str(files[0]), generator == "genie_mec", genie[0], genie[1], "flux_numu", 0)[0]
    return mine, {**theirs, "edges": edges}, edges, G.u3d.u2d.MAX_MUON_THETA_RAD


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hp_gen.py", allow_abbrev=False)
    ap.add_argument("--generator", choices=GENERATORS, required=True)
    ap.add_argument("--files", type=Path, required=True, help='a list "sha256  path"')
    ap.add_argument("--flat", type=Path, help="NuWro: the list of its flat files, in the same order")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists: the tables are written once")
        need((a.flat is not None) == (a.generator == "nuwro"), "--flat goes with nuwro, and only with it")
        files, flats = pinned(a.files), pinned(a.flat) if a.flat else []
        mine, theirs, edges, angle = read(a.generator, files, flats)
        r = count(mine, theirs, edges, angle)
        rec = {"schema": "hidden-property-generator/1", "generator": a.generator, **r["record"], "files": a.files.read_text().split("\n"),
               "code_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in ("hp_gen.py", "hp_count.py", "hp_cost.py")}}
        with tempfile.NamedTemporaryFile(dir=a.out.parent, prefix=a.out.name + ".partial-", delete=False) as f:
            np.savez_compressed(f, record=json.dumps(rec), **r["tables"])
        Path(f.name).rename(a.out)
    except (C.Refused, ValueError, OSError, KeyError) as e:
        print(f"refusing: {e if isinstance(e, C.Refused) else type(e).__name__}", file=sys.stderr)
        return 2
    print(f"written: {a.out}; control passes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
