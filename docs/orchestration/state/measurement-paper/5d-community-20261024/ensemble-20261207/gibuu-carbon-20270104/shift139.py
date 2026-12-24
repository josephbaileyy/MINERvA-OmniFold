#!/usr/bin/env python3
"""GiBUU's carbon prediction with the DIS loss added back to E_avail (gibuu-carbon-20270104):  shift139.py <PW> <losses.npz>

Runs gencmp139-20261222's rebuild139.py for gibuu_C12, unchanged (its own bit-for-bit control included), and keeps the events it
read, with each event's production_ID. Then it fills the same product again, with the same five beam directions:
  C0  nothing added. Must equal the product just written, bit for bit; otherwise nothing is written.
  C1  every DIS event gets a loss measured on carbon.   C2  the same with hydrogen's.
A loss is drawn, by event weight, from the measured DIS events in the same eighth of E_nu - E_mu; a negative one counts as 0.
All of it goes into E_avail: the largest effect. pT, p_par, q3 and W use only the muon and E_nu and stay as they are.
Writes <PW>/out/shift139.npz (the five-direction mean of each case) and shift139.json.
Exit: 0, 3 a control failed, or the rebuild's own code.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

DIS, N_BINS, DRAW_SEED = 34, 8, 2027010401
SEEN = {}


def event_production(d, muon_ids):
    """production_ID per event, for the events and in the order that gibuu_entries keeps (muon present, weight > 0)."""
    d = np.atleast_2d(d)
    key = d[:, 0].astype(np.int64) * 10_000_000 + d[:, 1].astype(np.int64)
    u, inv = np.unique(key, return_inverse=True)
    lep = np.isin(d[:, 2].astype(int), muon_ids)
    prod, w, has = np.zeros(u.size, int), np.zeros(u.size), np.zeros(u.size, bool)
    prod[inv[lep]], w[inv[lep]], has[inv[lep]] = d[lep, 13].astype(int), d[lep, 4], True
    return prod[has & (w > 0)]


def prod_file(tmp, path):
    return Path(tmp) / f"prod-{hashlib.sha256(path.encode()).hexdigest()[:24]}.npy"


def install(R, tmp):
    """Watch the frozen module without changing a value: each wrapper returns exactly what the original returned."""
    entries, job, part, assemble, files = R.gibuu_entries, R._gibuu_job, R.gibuu_part, R.assemble, R.sample_files
    last = {}

    def gibuu_entries(g5, d):
        last["prod"] = event_production(d, g5.gibew.MUON_IDS)
        return entries(g5, d)

    def _gibuu_job(j):
        out = job(j)
        if last["prod"].size != out[1]["w"].size:
            raise SystemExit("REFUSED: production_ID and the events differ in number")
        np.save(prod_file(tmp, j[0]), last["prod"])
        return out
    _gibuu_job.__module__, _gibuu_job.__qualname__ = job.__module__, job.__qualname__      # so that the pool can name it

    def gibuu_part(*a):
        SEEN["part_args"] = a
        return part(*a)

    def assemble_(sample, parts, var, pools, cache):
        r = assemble(sample, parts, var, pools, cache)
        SEEN.setdefault("written", {})[var.name] = (var, r[0], r[1], r[2])
        SEEN["pools"], SEEN["cache"] = pools or SEEN.get("pools"), cache
        return r

    def sample_files(ctx, name):
        SEEN["files"] = files(ctx, name)
        return SEEN["files"]
    R.gibuu_entries, R._gibuu_job, R.gibuu_part, R.assemble, R.sample_files = gibuu_entries, _gibuu_job, gibuu_part, assemble_, sample_files
    return part, assemble


def draw(nu, loss, loss_nu, loss_w, rng):
    """One loss per event: from the measured events in the same eighth (by weight) of E_nu - E_mu. Negative counts as 0."""
    o = np.argsort(loss_nu, kind="stable")
    c = np.cumsum(loss_w[o]) / loss_w.sum()
    edges = loss_nu[o][np.searchsorted(c, np.arange(1, N_BINS) / N_BINS)]
    b, lb = np.searchsorted(edges, nu), np.searchsorted(edges, loss_nu)          # an event on an edge stays below it
    out = np.zeros(nu.size)
    for k in range(N_BINS):
        m, src = b == k, np.flatnonzero(lb == k)
        if m.any():
            if src.size < 20:
                raise SystemExit(f"REFUSED: only {src.size} measured losses in part {k}")
            out[m] = loss[rng.choice(src, size=int(m.sum()), p=loss_w[src] / loss_w[src].sum())]
    return np.maximum(out, 0.0)


def refill(part, assemble, ea):
    """The five-direction analysis products with this E_avail."""
    a = list(SEEN["part_args"])
    a[1] = {**a[1], "eavail": ea}
    p = part(*a)
    return {n: assemble("gibuu_C12", [p], var, SEEN["pools"], SEEN["cache"])[:3]
            for n, (var, *_) in SEEN["written"].items() if n.startswith("ana_s")}


def shifted(part, assemble, tmp, losses):
    e = SEEN["part_args"][1]
    prod = np.concatenate([np.load(prod_file(tmp, p)) for p in SEEN["files"]["main"]])
    if prod.size != e["w"].size:
        raise SystemExit("REFUSED: production_ID and the events differ in number")
    dis = prod == DIS
    info = {"n_events": int(prod.size), "n_DIS": int(dis.sum()), "DIS_weight_share": float(e["w"][dis].sum() / e["w"].sum()), "cases": {}}
    cases = {"C0": np.zeros(prod.size)}
    for name, t in (("C1", "C12"), ("C2", "H")):
        if t == "C12" and not bool(losses["carbon_usable"]):
            info["cases"][name] = "not made: the carbon control is too wide"
            continue
        add = np.zeros(prod.size)
        add[dis] = draw((e["enu"] - e["emu"])[dis], losses[f"{t}_loss"], losses[f"{t}_nu"], losses[f"{t}_w"],
                        np.random.default_rng([DRAW_SEED, int(name[1])]))
        cases[name] = add
    out = {}
    for name, add in cases.items():
        got = refill(part, assemble, e["eavail"] + add)
        if len(got) != 5:
            raise SystemExit(f"REFUSED: {len(got)} beam directions, not 5")
        if name == "C0":
            same = all(np.array_equal(a, b) for n, r in got.items() for a, b in zip(r, SEEN["written"][n][1:]))
            info["C0_bitwise"] = bool(same)
            if not same:
                return None, info
        out[f"{name}_xsec"] = np.mean([r[0] for r in got.values()], axis=0)
        out[f"{name}_sumw2"] = np.mean([r[1] for r in got.values()], axis=0)
        info["cases"][name] = {"added_MeV_median_over_DIS": float(1000 * np.median(add[dis])), "added_MeV_mean_over_DIS": float(1000 * add[dis].mean())}
    return out, info


def main(pw, losses_path, nproc=64):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(pw) / "code/nd-unfolding"))
    sys.path.insert(0, str(Path(pw)))
    import fd_gencmp_rebuild as R
    import rebuild139 as W
    tmp = Path(pw) / "tmp/prod"
    tmp.mkdir(parents=True)
    part, assemble = install(R, str(tmp))
    rc = W.main(pw, nproc=nproc, samples="gibuu_C12")
    if rc:
        print(f"STOP the rebuild ended with {rc}")
        return rc
    with np.load(losses_path, allow_pickle=False) as z:
        losses = {k: z[k] for k in z.files}
    out, info = shifted(part, assemble, str(tmp), losses)
    with open(Path(pw) / "out/shift139.json", "x") as fh:
        json.dump(info, fh, indent=1)
    print("SHIFT139", json.dumps(info))
    if out is None:
        print("STOP C0 is not the rebuilt product")
        return 3
    np.savez_compressed(Path(pw) / "out/shift139.npz", **out)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: shift139.py <PW> <losses.npz>")
    sys.exit(main(sys.argv[1], sys.argv[2]))
