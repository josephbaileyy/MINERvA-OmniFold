#!/usr/bin/env python3
"""The starting-normalization test, step 1: the weight files of its four unfolds (DECLARATION.md, section 2).

    norm_weights.py --npz NPZ --bkg BKG --out NEW_FOLDER

Each arm is written as a detector-type universe, which s5p_universe.py reads unchanged (--weights-dir NEW_FOLDER --universes Norm:0,...):
{tag}_wt.npy, {tag}_wr.npy (signal weights), {tag}_denom_nd.npy (truth totals), {tag}_bkgw.npy (background weights), all float64.

    Norm_0   x 1       the central value again
    Norm_1   x 0.8
    Norm_2   x 1.25
    Norm_3   x 1, and each event's weight x (1 + 1e-4 u), u uniform in [-1, 1): the fit's own noise

The factor multiplies w_truth, w_reco and denom_nd. The background stays as it is: it isn't part of the starting simulation's signal. For Norm_3
the truth totals follow the changed weights fine cell by fine cell, so its completeness is the central one. Reads no measured event.
CANNOT AUTHORIZE: a run or a claim."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

NPZ_SHA256 = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
BKG_SHA256 = "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"
SCALES = {"Norm_0": 1.0, "Norm_1": 0.8, "Norm_2": 1.25, "Norm_3": 1.0}
NOISE_ARM, NOISE_SIZE, NOISE_SEED = "Norm_3", 1e-4, 20270102
SCHEMA = "prior-norm-weights/1"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def signal_weights(d: dict, tag: str) -> dict[str, np.ndarray]:
    """One arm's w_truth, w_reco and denom_nd."""
    a = SCALES[tag]
    wt, wr, dn = (np.asarray(d[k], np.float64) for k in ("w_truth", "w_reco", "denom_nd"))
    if tag != NOISE_ARM:
        return {"wt": a * wt, "wr": a * wr, "denom_nd": a * dn}
    g = 1.0 + NOISE_SIZE * np.random.default_rng(NOISE_SEED).uniform(-1.0, 1.0, wt.shape[0])
    m = np.asarray(d["pass_truth"], bool)
    gen = np.asarray(d["MCgen"])[m]
    of0, _ = np.histogramdd(gen, bins=d["edges"], weights=wt[m])
    of1, _ = np.histogramdd(gen, bins=d["edges"], weights=(wt * g)[m])
    ratio = np.divide(of1, of0, out=np.ones_like(of0), where=of0 > 0)
    return {"wt": wt * g, "wr": wr * g, "denom_nd": dn * ratio}


def check(d: dict, bkg_w: np.ndarray) -> None:
    for name in ("w_truth", "w_reco", "denom_nd"):
        if not np.all(np.isfinite(d[name])) or np.any(np.asarray(d[name]) < 0):
            raise SystemExit(f"STOP: {name} has a negative or non-finite entry")     # s5p_universe would turn NaN into 0 silently
    if not np.all(np.isfinite(bkg_w)):
        raise SystemExit("STOP: a background weight is not finite")
    if np.asarray(d["w_truth"]).shape != np.asarray(d["w_reco"]).shape:
        raise SystemExit("STOP: w_truth and w_reco differ in length")


def write_all(d: dict, bkg_w: np.ndarray, out: Path) -> dict[str, str]:
    check(d, bkg_w)
    out.mkdir(mode=0o700)                                                              # refuses a folder that exists
    digests = {}
    for tag in SCALES:
        for key, arr in {**signal_weights(d, tag), "bkgw": np.asarray(bkg_w, np.float64)}.items():
            f = out / f"{tag}_{key}.npy"
            with open(f, "xb") as fh:
                np.save(fh, arr)
            digests[f.name] = sha256(f)
    return digests


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--bkg", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for path, want in ((a.npz, NPZ_SHA256), (a.bkg, BKG_SHA256)):
        got = sha256(path)
        if got != want:
            raise SystemExit(f"STOP: {path.name} is {got}, not {want}")
    with np.load(a.npz, allow_pickle=True) as z:
        d = {k: z[k] for k in ("w_truth", "w_reco", "denom_nd", "pass_truth", "MCgen")}
        d["edges"] = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    with np.load(a.bkg, allow_pickle=True) as z:
        bkg_w = z["bkg_w"]
    digests = write_all(d, bkg_w, a.out)
    record = {"schema": SCHEMA, "npz_sha256": NPZ_SHA256, "bkg_sha256": BKG_SHA256, "scales": SCALES,
              "noise": {"arm": NOISE_ARM, "size": NOISE_SIZE, "seed": NOISE_SEED}, "numpy": np.__version__,
              "code_sha256": sha256(Path(__file__).resolve()), "files": digests}
    with open(a.out / "weights.json", "x") as fh:
        fh.write(json.dumps(record, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"files": len(digests), "weights_json_sha256": sha256(a.out / "weights.json")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
