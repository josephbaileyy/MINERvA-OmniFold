#!/usr/bin/env python3
"""Each run's own cross section in MINERvA's 205 reported muon bins, for both unfoldings: A in five variables, B in pT and p-parallel alone.

    python3 -B vectors_205.py --five INPUTS SHA --projection NPZ SHA --projection-json JSON SHA --without NPZ SHA --two INPUTS SHA --replicas N --out NEW_FOLDER

The rule for the difference between the two results (RULE.md, sha256 in RULE) needs every variation of both, run by run: only then does what they share cancel. The covariance
programs read these values but keep only their covariances. This step writes them. It forms no difference and prints no value.

  --five        version 2's inputs file of v2_projection.py (v2-projection-inputs/1), with the 167 runs in which missed events carry their own weights
  --projection  the projection.npz made from it: the values with every event, f, and without those that have no true q3 or W, g
  --projection-json  the projection.json beside it: the bins' shares of events without a true q3 or W
  --without     the same file from the set without the scale factors: A's covariance is made again from the vectors and must equal this one
  --two         the inputs file of cov_2d.py (cov2d-inputs/1). Without its run periods, B has none here either

NEW_FOLDER gets A.npz and B.npz with the same keys, and vectors.json (checksums and controls, no cross section). All values are integrals over a bin in cm^2 per nucleon:
  runs, variations   the names, those of ../runs.tsv without "_b-_j-", and one row of 205 for each: S1_<band>_<i> (event weights), lat_<band>_<i> (muon shifts, the MINOS energy
                     with its flux factor X01), mp1s1_<source>_<m1|p1> (energy response, the four sources of version 2's
                     C_resp; in B all eight are equal), ms139_<tune_v1|genie_mec|nuwro|gibuu> (starting shape)
  central            205; in A version 2's printed values
  replicas, seeds    N x 205, replica b in row b - 1, and N x 2: the seeds of its numbers and of its rounding, read from its own record
  periods, period_truths, exposure   PA, PB, PC: results and truths, 3 x 205, and the exposure shares. In A both lack the events without a true q3 or W. B has none of the
                     three until its truths are home
  cells, flux_weights   the bins' numbers in MINERvA's 14 x 16 grid, and the 100 constraint weights of the variations S1_Flux_0 to 99
  V_without, V_with, added_share   in A only: its full covariance without and with the scale factors, and each bin's share of events without a true q3 or W
  meta               which result, REAL or MADE UP, and the sha256 of the inputs
In A, the 167 variations count the events without a true q3 or W with their own weights, as version 2's covariance does. For every other run A's value is the sum without them, times f / g."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "covariance"))
import cov_2d as c  # noqa: E402
import v2_projection as pj  # noqa: E402

au, ow, sa, uc, va, vc, vp, refuse = c.au, pj.ow, c.sa, c.uc, c.va, pj.vc, c.vp, c.refuse
RULE = "72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6"
CELLS = c.KEEP
GENERATORS = ("tune_v1", *c.GENERATORS)
NAMES = [f"S1_{b}_{i}" for b, n in sorted(sa.EXPECT.items()) for i in range(n)] + [f"lat_{b}_{i}" for b in sa.LATERAL_BANDS for i in (0, 1)] \
    + [f"mp1s1_{s}_{e}" for s in vc.bc.PRIMARY for e in ("m1", "p1")] + [f"ms139_{g}" for g in GENERATORS]
TOL = 1e-10                                                     # v2_projection.py's control 2: |difference| over the two bins' uncertainties


def packed(x: dict, central: np.ndarray, X: np.ndarray, seeds: list, flux_w: np.ndarray, per: tuple | None) -> dict:
    """One side's arrays, once every run is there, finite and positive."""
    if set(x) != set(NAMES):
        refuse(f"the runs are not the declared ones: {sorted(set(x) ^ set(NAMES))[:5]}")
    out = {"runs": np.array(NAMES), "variations": np.array([x[k] for k in NAMES]), "central": central, "replicas": X, "seeds": np.array(seeds, np.int64), "cells": CELLS,
           "flux_weights": flux_w}
    if per is not None:
        out |= {k: np.array([v[P] for P in vp.PER]) for k, v in zip(("periods", "period_truths", "exposure"), per)}
    for k, v in out.items():
        if k not in ("runs", "cells") and not (np.isfinite(v).all() and (v > 0 if k != "flux_weights" else v >= 0).all()):
            refuse(f"{k} has a value that is not finite or not positive")
        if k in ("variations", "central", "replicas", "periods", "period_truths") and v.shape[-1] != CELLS.size:
            refuse(f"{k} has {v.shape[-1]} bins, not {CELLS.size}")
    if np.unique(X, axis=0).shape[0] != X.shape[0]:
        refuse("two replicas are equal")
    return out


def covariance(a: dict) -> np.ndarray:
    """One side's covariance without scale factors, made from its vectors by version 2's formulas."""
    x, f, ff = dict(zip(a["runs"].tolist(), a["variations"])), a["central"], np.outer(a["central"], a["central"])
    V = np.cov(a["replicas"], rowvar=False, ddof=1) + c.NORMALIZATION ** 2 * ff
    for band, n in sa.EXPECT.items():
        V = V + sa.mat_cov(np.array([x[f"S1_{band}_{i}"] for i in range(n)]), a["flux_weights"] if band == sa.FLUX else None)
    for name in [f"lat_{b}_{{}}" for b in sa.LATERAL_BANDS]:
        V = V + sa.mat_cov(np.array([x[name.format(i)] for i in (0, 1)]))
    for s in vc.bc.PRIMARY:
        V = V + sa.mat_cov(np.array([x[f"mp1s1_{s}_{e}"] for e in ("m1", "p1")]))
    S = np.array([x[f"ms139_{g}"] / x["ms139_tune_v1"] - 1 for g in GENERATORS[1:]])
    V = V + S.T @ S * ff
    if "periods" in a:
        V = V + au.p_block(dict(zip(vp.PER, a["periods"] / a["period_truths"])), dict(zip(vp.PER, a["exposure"].tolist())))[0] * ff
    return V


# ------------------------------------------------------------------------------------------------------------------ A

def five(inputs: dict, base: Path, projection: dict, view: dict, without: dict) -> tuple[dict, dict]:
    """A, read by version 2's own readers onto the 205 bins."""
    pj.exact_keys(inputs, pj.KEYS, "the five-variable inputs file")
    asm = inputs["assembly"]
    d = va.check_inputs(pj.strict_json(pj.pinned_bytes(asm["inputs"], base, "the assembly's inputs"), "the assembly's inputs"))
    at, spec = (base / asm["inputs"]["path"]).parent, d["classes"]["universe"].get("own_weights")
    if not spec:
        refuse("these are not the inputs with the missed events' own weights")
    if not np.array_equal(projection["M205/cells"], CELLS) or any(not np.array_equal(projection[f"M205/{k}"], without[f"M205/{k}"]) for k in ("f", "g", "cells")):
        refuse("the two projections are not on the 205 reported bins, or not of one central value")
    if view["cells"] != CELLS.tolist() or not np.array_equal(view["f_B"], projection["M205/f"]):
        refuse("projection.json is not the projection's")
    declared = uc.v2_proj_binnings()["M205"]
    muon = uc.grid("M205", declared["edges"], "integral", CELLS.tolist())
    pins = va.pins_of(d["input_manifests"], at, "139")
    have = {k: va.load_class(k, d["classes"][k], at, "139") for k in va.CLASSES}
    va.check_members(d, have)
    if have["central"][0][va.CENTRAL]["side_sha256"] != pj.PINS["central_union"]:
        refuse("the central value is not version 2's")
    x, _, _ = va.read_all(d, at, muon, have, pins)
    g, f = x[va.CENTRAL], projection["M205/f"]
    off_g = pj.rel_max(g, projection["M205/g"])
    if not off_g <= 1e-12:
        refuse(f"the central value is not the projection's: {off_g:.1e}")
    scale, out = f / projection["M205/g"], {}
    own, _, _ = ow.muon_vectors(spec, at, have["universe"][0], "139", uc.grid("M224", declared["edges"], "integral"))
    for band, n in sa.EXPECT.items():
        for i in range(n):
            k = f"{d['universe_tag']}_{band}_{i}"
            out[f"S1_{band}_{i}"] = own[k][CELLS] if ow.made_again("C_band_" + band) else x[k] * scale
    out |= {f"lat_{b}_{i}": x[f"lat_{b}_{i}_b-_j-"] * scale for b in sa.LATERAL_BANDS for i in (0, 1)}
    rows, _ = pj.cresp_rows(inputs["cresp"], base, asm["npz"]["sha256"])
    out |= {f"mp1s1_{k}": v * scale for k, v in pj.member_vectors(rows, muon, "C_resp")[0].items()}
    models = {v: (base / inputs["models"][v]["product"], p, base / inputs["models"][v]["side"], s) for v, (p, s) in pj.MODELS.items()}
    out |= {f"ms139_{k}": v * scale for k, v in pj.member_vectors(models, muon, "model")[0].items()}
    rows, readout, i_per, at_per = pj.period_rows(inputs["run_periods"], base, asm["npz"]["sha256"], inputs["cresp"]["npz"]["sha256"])
    per = pj.member_vectors(rows, muon, "run period")[0]
    truth, _ = pj.truth_vectors(inputs["truths"], base, muon, readout, i_per, at_per)
    stems = [va.data_stem("data", b) for b in range(1, d["n_stat"] + 1)]
    X, seeds = np.array([x[k] for k in stems]) * scale, []
    for k in stems:
        row = have["stat"][0][k]
        m = pj.meta_of(pj.arrays_of(row["product"], row["product_sha256"], k), k)
        seeds.append((m["bootstrap_seed"], m["jitter_seed"]))
    a = packed(out, f, X, seeds, va.flux_weights(pj.pinned_bytes(d["flux_constraint"], at, "the flux constraint file")),
               (per, truth, vp.exposure_shares(pj.pinned_bytes(i_per["exposure"], at_per, "the exposure readout"))))
    if d["normalization_fraction"] != c.NORMALIZATION:
        refuse("another normalization uncertainty")
    said = {"covariance_max_over_sigma": pj.scaled_max(covariance(a), without["M205/V"], without["M205/V"]), "replicas_max_rel": pj.rel_max(X, projection["M205/X_stat"]),
            "central_max_rel": off_g}
    if not said["covariance_max_over_sigma"] <= TOL or not said["replicas_max_rel"] <= 1e-12:
        refuse(f"version 2's covariance does not come out again from the vectors: {said}")
    return a | {"V_without": without["M205/V"], "V_with": projection["M205/V"], "added_share": np.asarray(view["added_share"], np.float64)}, said


# ------------------------------------------------------------------------------------------------------------------ B

def seeds_of(d: dict, base: Path) -> list:
    """The seeds of every replica's numbers and of its rounding, 1 to N, from its own record, which also has to say that the numbers are the five-variable replica's, event by event.
    ``read_runs`` has checked the archives and that the record is this replica's."""
    got = {}
    for part in d["parts"]:
        with tarfile.open(fileobj=io.BytesIO(c.pinned_bytes(part["tar"], base, "an archive"))) as t:
            for m in t.getmembers():
                if m.isfile() and re.fullmatch(r"data_b\d+_j\d+/record\.json", m.name):
                    rec = c.strict_json(t.extractfile(m).read(), m.name)
                    r, pair = rec["replica"], [a for a in rec["writer_argv"] if a.startswith("--pairs=")]
                    if r.get("paired_with_five_variables") is not True or len(pair) != 1:
                        refuse(f"{m.name}: not paired with the five-variable replica")
                    got[r["replica"]] = (r["seeds"]["data"], int(pair[0].rpartition(":")[2]))
    return [got[b] for b in range(1, d["replicas"] + 1)]


def two(d: dict, base: Path) -> tuple[dict, dict]:
    """B, read by cov_2d.py's own readers and with its checks."""
    pj.exact_keys(d, c.KEYS, "the inputs file of the 2D covariance")
    rec = c.strict_json(c.pinned_bytes(d["central"]["record"], base, "the central record"), "the central record")
    c.good(rec, "the central value")
    f = c.bins(c.side_of(c.pinned_bytes(d["central"]["side"], base, "the central side file"), rec, "the central value"))
    x, X, side, counts = c.read_runs(d, base)
    c.generators(x, f)                                          # Tune v1 is the central value, bit for bit
    if not all(np.array_equal(v, x["mp1s1_zero_b-_j-"]) for k, v in x.items() if k.startswith("mp1s1_")):
        refuse("a detector response for E_avail changes the result in pT and p-parallel")
    _, factor = va.x01_factors(c.pinned_bytes(d["x01"], base, "X01"))
    out = {k: v for k, v in x.items() if k.startswith("S1_")}
    for b in sa.LATERAL_BANDS:
        for i in (0, 1):
            k = f"lat_{b}_{i}_b-_j-"
            out[f"lat_{b}_{i}"] = c.bins(side[k] * factor[i][c.own_parent()][:, None]) if b == sa.MINOS else x[k]
    out |= {f"mp1s1_{s}_{e}": x[f"mp1s1_{s}_{e}_b-_j-"] for s in vc.bc.PRIMARY for e in ("m1", "p1")} | {f"ms139_{g}": x[f"ms139_{g}"] for g in GENERATORS}
    on, per = np.isin(c.KEEP, CELLS), None
    said = {"runs": {k: v for k, v in counts.items() if type(v) is int}}
    if d["periods"] is not None:
        truth, shares, said["periods"] = c.period_truths(d["periods"], base, counts["simulated events of the periods"])
        per = ({P: x[f"5b_{P}_b-_j-"][on] for P in vp.PER}, {P: truth[P][on] for P in vp.PER}, shares)
    return packed({k: v[on] for k, v in out.items()}, f[on], X[:, on], seeds_of(d, base), va.flux_weights(c.pinned_bytes(d["flux_constraint"], base, "the flux constraint file")), per), said


# ------------------------------------------------------------------------------------------------------------------ both

def together(a: dict, b: dict, n: int) -> None:
    """What the pairing needs: the same runs in the same order, the same number of replicas, bins, flux weights and, where there, exposure shares."""
    for k in ("runs", "cells", "flux_weights"):
        if not np.array_equal(a[k], b[k]):
            refuse(f"the two sides have different {k}")
    if a["replicas"].shape != (n, CELLS.size) or b["replicas"].shape != (n, CELLS.size):
        refuse(f"{a['replicas'].shape[0]} and {b['replicas'].shape[0]} replicas, not {n} on both sides")
    want = np.arange(1, n + 1)[:, None] + [0, 100]
    if not np.array_equal(a["seeds"], want) or not np.array_equal(b["seeds"], want):
        refuse("the replicas' seeds are not b and 100 + b on both sides")
    if "exposure" in b and np.abs(a["exposure"] - b["exposure"]).max() > 1e-12:
        refuse("the two sides have different exposure shares")


def npz(a: dict) -> bytes:
    buf = io.BytesIO()
    np.savez(buf, **a)
    return buf.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for k in ("five", "projection", "projection-json", "without", "two"):
        ap.add_argument("--" + k, nargs=2, required=True, metavar=("FILE", "SHA"))
    ap.add_argument("--replicas", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    names = ("five", "projection", "projection_json", "without", "two")
    given, base = {k: (Path(getattr(a, k)[0]).resolve(), getattr(a, k)[1]) for k in names}, Path("/")
    raw = {k: c.pinned_bytes({"path": str(p), "sha256": s}, base, k) for k, (p, s) in given.items()}
    A, said_a = five(c.strict_json(raw["five"], "five"), given["five"][0].parent, c.arrays(raw["projection"]),
                     c.strict_json(raw["projection_json"], "projection.json")["views"]["M205"], c.arrays(raw["without"]))
    B, said_b = two(c.strict_json(raw["two"], "two"), given["two"][0].parent)
    together(A, B, a.replicas)
    status, sums = "MADE UP" if pj.STATUS == pj.MADE_UP else "REAL", {k: s for k, (_, s) in given.items()}
    files = {name: npz(x | {"meta": np.array(json.dumps({"schema": "vectors-205/1", "result": what, "status": status, "rule": RULE, "inputs_sha256": sums}))})
             for name, x, what in (("A.npz", A, "five variables"), ("B.npz", B, "muon only"))}
    doc = {"schema": "vectors-205/1", "status": status, "state": "closed: the director says who may open the two files", "rule": RULE, "inputs_sha256": sums,
           "code_sha256": {Path(m).name: hashlib.sha256(Path(m).read_bytes()).hexdigest() for m in (__file__, c.__file__, pj.__file__)}, "replicas": a.replicas,
           "runs": len(NAMES), "periods_in_B": "periods" in B, "A": said_a, "B": said_b, "files_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}}
    files["vectors.json"] = pj.dump(pj.finite(doc))
    for name, digest in pj.write_dir(a.out, files).items():
        print(digest, a.out / name)
    a.out.chmod(0o700)
    print(f"pass: {len(NAMES)} runs and {a.replicas} replicas on both sides; run periods {'on both sides' if 'periods' in B else 'in A only'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
