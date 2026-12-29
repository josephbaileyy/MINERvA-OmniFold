#!/usr/bin/env python3
"""Step 1 of HIDDEN-PLAN.md with ADDENDUM-2.md: our simulation's detected and missed events in each class and fine cell.

Reads two files and nothing else: December's event file (everything but the particles) and the particle file (the list, and the
numbers for the match). Both are opened without moving their access time, checked by sha256 first, and must be unchanged at the
end. No measured data are read: the particle file holds some, and only the six arrays named in PARTICLE_ARRAYS are opened.

MEASURES: the tables that hp_cost.py turns into costs. CANNOT AUTHORIZE: a run, or a change of a number or a method.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "missed_event")]
import hp_cost as C  # noqa: E402
import hp_count as H  # noqa: E402
import met_partb as B  # noqa: E402  (December's: pinned opening, grid and reporting cells)

EVENT_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
PARTICLE_SHA256 = "fa6b3463160242164a2c6506c787d09194d0715d2bd64e24dba771c8f2a29625"
N_EVENTS, N_PARTICLE_ROWS = 32_849_103, 49_152_885
PARTICLE_ARRAYS = ("truth_scalars", "pass_truth", "num_part", "part_gen", "hasFullEventSchema", "fullPhaseSpace")
CHUNK = 1 << 20
GRIDS = ("base", *H.AXES)
need = H.need


def array(z, name: str, shape: tuple, kind: str) -> np.ndarray:
    a = z[name]
    need(a.shape == shape and a.dtype.kind in kind, f"{name} isn't an array of shape {shape}")
    return a


def rows_of(z, name: str, shape: tuple, chunk: int):
    """The rows of one array of an npz file, part by part, without holding it whole."""
    with z.zip.open(name + ".npy") as f:
        need(np.lib.format.read_magic(f) == (1, 0), f"{name}: another format")
        got, fortran, dtype = np.lib.format.read_array_header_1_0(f)
        need(got == shape and not fortran and dtype == np.float32, f"{name} isn't a 32-bit array of shape {shape}")
        size = dtype.itemsize * int(np.prod(shape[1:]))
        for start in range(0, shape[0], chunk):
            n = min(chunk, shape[0] - start)
            raw = f.read(n * size)
            need(len(raw) == n * size, f"{name} ends too early")
            yield start, np.frombuffer(raw, dtype).reshape(n, *shape[1:])
        need(f.read(1) == b"", f"{name} is longer than its header says")


def december(path: Path, edges: list[np.ndarray], n: int) -> dict:
    """December's events: selection, flag, weight, five observables; and each fine cell's completeness, checked as there."""
    shape = tuple(len(e) - 1 for e in edges)
    with B.open_original(path) as f, np.load(f, allow_pickle=False) as z:
        for i, e in enumerate(edges):
            got = z[f"edges_{i}"]
            need(got.shape == e.shape and np.array_equal(got, e.astype(got.dtype)), f"edges_{i} isn't the reporting grid's")
        gen = array(z, "MCgen", (n, 5), "f")
        need(gen.dtype == np.float32, "MCgen isn't stored in 32 bits")
        sel, det = (array(z, k, (n,), "biu") for k in ("pass_truth", "pass_reco"))
        need(all(np.isin(x, (0, 1)).all() for x in (sel, det)), "a selection flag isn't 0 or 1")
        weight = array(z, "w_truth", (n,), "f").astype(float)
        denom = array(z, "denom_nd", shape, "f").astype(float).ravel()
        flux = array(z, "flux", (shape[0],), "f").astype(float)
    rows = np.flatnonzero(sel)
    gen, det, weight = gen[rows], det[rows].astype(bool), weight[rows]
    need(np.all(np.isfinite(weight)) and np.all(weight >= 0) and np.all(np.isfinite(flux) & (flux > 0)), "a weight or the flux is invalid")
    cell = H.fine(gen, edges)
    got = np.bincount(cell[cell >= 0], weight[cell >= 0], len(denom))
    need(np.all((got > 0) == (denom > 0)), "a fine cell is empty in the events or in the denominator only")
    completeness = np.divide(got, denom, out=np.ones(len(denom)), where=denom > 0)
    need(np.abs(completeness - 1).max() <= 1e-3, "the events don't add up to December's fine cells")
    return {"gen": gen, "detected": det, "weight": weight, "flux": flux, "completeness": completeness}


def count(event: Path, particles: Path, edges, cells, n_events: int, n_rows: int, chunk: int = CHUNK) -> dict:
    """The tables of all grids and properties. ``cells``: the fine cell's reporting cell, -1 outside."""
    D = december(event, edges, n_events)
    gen, out = D["gen"], {}
    with B.open_original(particles) as f, np.load(f, allow_pickle=False) as z:
        need(int(z["num_part"]) == H.SLOTS and int(z["hasFullEventSchema"]) == 1 and int(z["fullPhaseSpace"]) == 1, "not the particle file")
        scalars = array(z, "truth_scalars", (n_rows, 4), "f")
        there = np.flatnonzero(array(z, "pass_truth", (n_rows,), "b"))
        s = scalars[there]
        found = H.match(H.keys(gen[:, 0], gen[:, 1], gen[:, 3]), H.keys(s[:, 0], s[:, 1], s[:, 3]))
        mine = np.full(n_rows, -1, np.int64)                       # each particle row's event of December's
        mine[there[found[found >= 0]]] = np.flatnonzero(found >= 0)
        stored = scalars[:, 2].copy()
        del scalars, s
        grids = {g: H.halved(edges, None if g == "base" else g) for g in GRIDS}
        fine = {g: H.fine(gen, e) for g, (e, _) in grids.items()}
        T = {("main", g): H.Simulation(len(old), C.N_CLASS) for g, (_, old) in grids.items()}
        T |= {(p, "base"): H.Simulation(len(cells), k) for p, k in H.PROPERTIES.items() if p != "main"}
        checks, beam, full, listed = [], None, 0.0, np.zeros(4)
        for start, P in rows_of(z, "part_gen", (n_rows, H.SLOTS, 5), chunk):
            at = np.flatnonzero(mine[start:start + len(P)] >= 0)
            if not len(at):
                continue
            i, P = mine[start + at], P[at]
            w, d = D["weight"][i], D["detected"][i]
            if beam is None:
                beam = H.beam_direction(P, w)                      # the first part has a million events: good to 0.1 degrees
            checks.append(H.check_match(P, stored[start + at], gen[i, 2]))
            k, code = H.classes(P, beam), np.rint(P[..., 4]).astype(np.int64)
            full += w[code[:, -1] != 0].sum()
            listed += [w.sum(), w[(code == 111).any(1)].sum(), w[(code == 22).any(1)].sum(), w[(np.abs(code) > 10**9).any(1)].sum()]
            for (p, g), t in T.items():
                t.add(fine[g][i], k[p], w, d, np.ones(len(i), bool))
    lost = np.flatnonzero(found < 0)
    for (p, g), t in T.items():
        t.add(fine[g][lost], np.zeros(len(lost), int), D["weight"][lost], D["detected"][lost], np.zeros(len(lost), bool))
    ctl = H.controls(checks) if checks else {"pass": False}
    for (p, g), t in T.items():
        for side in ("det", "miss"):
            for x, v in getattr(t, side).items():
                out[f"{p}/{g}/{side}/{x}"] = v
        out[f"{p}/{g}/unmatched"] = t.unmatched
        whole = sum(getattr(t, side)["w"].sum(1) for side in ("det", "miss")) + t.unmatched.sum(1)
        old = grids[g][1]
        want = np.bincount(fine["base"][fine["base"] >= 0], D["weight"][fine["base"] >= 0], len(cells))
        need(np.allclose(np.bincount(old, whole, len(cells)), want, rtol=1e-9, atol=0), f"{p}/{g}: the counted weights aren't all events'")
    for g, (_, old) in grids.items():
        out[f"cell/{g}"], out[f"unit/{g}"] = H.cells_and_units(old, cells, D["flux"], D["completeness"])
    c, u = cells, out["unit/base"]
    b = T["main", "base"]
    both = (b.det["w"] + b.miss["w"]).sum(1)
    of = lambda x: np.bincount(c[c >= 0], (u * x)[c >= 0], 16)  # noqa: E731
    n_all, n_ok = (np.bincount(c[f0[q]], minlength=16) for f0, q in ((fine["base"], (fine["base"] >= 0) & (np.append(c, -1)[fine["base"]] >= 0) & m)
                                                                     for m in (True, found >= 0)))
    record = {"controls": ctl, "events": len(gen), "matched": int((found >= 0).sum()), "beam": None if beam is None else beam.tolist(),
              "matched_events_by_cell": (n_ok / n_all).tolist(), "matched_weight_by_cell": (of(both) / of(both + b.unmatched.sum(1))).tolist(),
              "nothing_detected_percent_by_cell": H.nothing_detected(b.det, b.miss, b.unmatched, u, c).tolist(),
              "weight_shares": dict(zip(("full_list", "neutral_pion_stored", "photon_stored", "nucleus_listed"), (np.r_[full, listed[1:]] / max(listed[0], 1e-300)).tolist()))}
    return {"tables": out if ctl["pass"] else {}, "record": record}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="hp_sim.py", allow_abbrev=False)
    for o in ("--event", "--particles", "--definition", "--out"):
        ap.add_argument(o, type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists: the tables are written once")
        cells, edges, _, code, h2 = B.study_grid(a.definition)
        before = {p: B.file_state(p) for p in (a.event, a.particles)}
        B.require_sha(a.event, EVENT_SHA256, B.open_original)
        B.require_sha(a.particles, PARTICLE_SHA256, B.open_original)
        r = count(a.event, a.particles, [np.asarray(e, float) for e in edges], np.asarray(cells), N_EVENTS, N_PARTICLE_ROWS)
        moved = B.check_unmoved(before)
        own = {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in ("hp_sim.py", "hp_count.py", "hp_cost.py")}
        rec = {"schema": "hidden-property-simulation/1", **r["record"], "input_sha256": {"event": EVENT_SHA256, "particles": PARTICLE_SHA256, "definition": h2},
               "code_sha256": {**code, **own}, "atime_moved": moved}
        with tempfile.NamedTemporaryFile(dir=a.out.parent, prefix=a.out.name + ".partial-", delete=False) as f:
            np.savez_compressed(f, record=json.dumps(rec), **r["tables"])
        Path(f.name).rename(a.out)
    except (C.Refused, ValueError, OSError, KeyError, zipfile.BadZipFile) as e:
        print(f"refusing: {e if isinstance(e, C.Refused) else type(e).__name__}", file=sys.stderr)
        return 2
    print(f"written: {a.out}; controls {'pass' if rec['controls']['pass'] else 'FAIL: no tables were written'}")
    return 0 if rec["controls"]["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
