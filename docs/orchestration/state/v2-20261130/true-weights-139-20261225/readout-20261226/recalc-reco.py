"""review's own recalculation of two detector-level numbers of TRUE-WEIGHTS-139 (its amendment 1, section 1).

    recalc-reco.py <unpacked PW folder> <sha256 of products-first.sha256> <-tilt> <new output file>

B0, first split, both truths, after five iterations: rho_R1 (step 1's weights, folded, against the pseudo-data) and rho_R2 (the unfolded truth, folded).
rho = -sum(b d)/sum(d d) over the cells with |d| >= 0.01, d = (D - F_prior)/F_prior, b = (F - D)/F_prior: recalc-repeats.py's rho, whose file is checked by its sum.
Opens the two lists and the two products, each against its sum. Prints no value: it writes one JSON file and prints that file's sum.
"""
import hashlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import numpy as np

REP = Path(__file__).resolve().parent / "recalc-repeats.py"
if hashlib.sha256(REP.read_bytes()).hexdigest() != "a3a37c44c815e90b88aba5412b1162125d756077ba2694f6f92aed0de0082d32":
    raise SystemExit("STOP before any number: recalc-repeats.py has another sum")
_s = importlib.util.spec_from_file_location("rep", REP)
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)
stop, SPLIT, K = R.stop, R.SPLITS[0], 50


def one(path, want, truth):
    with np.load(io.BytesIO(R.read(path, want)), allow_pickle=False) as z:
        a = {k: np.array(z[k], float) for k in ("R16_pull", "R16_push", "R16_D", "R16_prior")}
        meta = json.loads(str(z["meta"]))
    t3 = meta["tier3"]
    stop((t3["arm"], t3["truth"], t3["iters"], meta["iters"], meta["pseudo_seed"], meta["split_key"]) == ("B0", truth, K, K, SPLIT, R.half_b(1, SPLIT)[1]), f"{path.name}: its record names another run")
    stop(set(t3["rules_sha256"].values()) == R.RULES, f"{path.name}: other rules")
    stop(meta["input_npz_sha256"] == R.PIN["events"] and meta["bkg_dump_sha256"] == R.PIN["background"], f"{path.name}: another event or background file")
    stop(a["R16_pull"].shape == a["R16_push"].shape == (K, 16) and a["R16_D"].shape == a["R16_prior"].shape == (16,) and all(np.isfinite(v).all() for v in a.values()), f"{path.name}: shape or values")
    stop((a["R16_prior"] > 0).all() and (a["R16_D"] > 0).all(), f"{path.name}: an empty detector-level cell")
    d, p = a["R16_D"], a["R16_prior"]
    out = {"rho_R1": R.rho(a["R16_pull"][4], d, p), "rho_R2": R.rho(a["R16_push"][4], d, p), "cells_with_a_change_of_1_percent": int((np.abs(d / p - 1) >= 0.01).sum())}
    return out | {"below_0.05": {k: abs(out[k]) < 0.05 for k in ("rho_R1", "rho_R2")}}


def main(argv):
    stop(len(argv) == 4, "usage: see the top of this file")
    root, out = Path(argv[0]), Path(argv[3])
    stop(not out.exists(), f"{out} exists")
    res = {}
    for job, truth, want in (("first", R.GIBUU, argv[1]), ("tilt", R.TILT, argv[2])):
        have = R.listing(R.read(root / f"products-{job}.sha256", want), job)
        name = f"run/runs/B0/{truth}/t3p_B0_{truth}_s{SPLIT}.npz"
        stop(name in have, f"the list of {job} doesn't name {name}")
        res[truth] = one(root / name, have[name], truth)
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "after_iterations": 5, "B0": res}, indent=1) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
