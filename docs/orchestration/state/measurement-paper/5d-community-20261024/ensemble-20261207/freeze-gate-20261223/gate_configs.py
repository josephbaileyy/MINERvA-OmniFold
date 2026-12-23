#!/usr/bin/env python3
"""Freeze gate, step 0: the three "gate only" configuration files, from the real simulated background. NOT RUN YET.

    python3 -I -B gate_configs.py --nd ND_FOLDER --npz PATH:SHA256 --bkg PATH:SHA256 (--knots-only | --out NEW_DIR)

From the npz it reads only the members nedges and edges_*, never an observed row. From the background dump it reads bkg_reco and bkg_w
(simulation). The rows are those the programs use: inside the window, weight above zero, unweighted.
--knots-only writes nothing and prints one line for the 8 axis knots and one for the 4 pair knots: "distinct" or "TIED".
--out writes c2.json, c3p.json and c4.json and prints their sha256. It never prints a number from the files.
Exit 0: done. Exit 1: knots are tied (clarification 2: C3P stops, to the director). Exit 2: refused.
"""
import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np

# D 64 and c 1e-3 are the approved design's (FREEZE-GATE-DESIGN.md); C3P takes the same c, C4 the smallest network with the middle width.
C2 = dict(D=64, c=1e-3, seed=1042, tol=1e-10, max_iter=3000, threads=32)
C3P = dict(c=1e-3, tol=1e-10, max_iter=3000, threads=32)
C4 = dict(n_hidden=2, width=64)


def pinned(spec: str) -> Path:
    path, _, sha = spec.rpartition(":")
    with open(path, "rb") as fh:
        if hashlib.file_digest(fh, "sha256").hexdigest() != sha:
            raise SystemExit(2)
    return Path(path)


def template(npz: Path, bkg: Path, smooth) -> np.ndarray:
    with np.load(npz, allow_pickle=False) as z:
        edges = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    with np.load(bkg, allow_pickle=False) as z:
        reco, w = z["bkg_reco"], z["bkg_w"]
    inside = np.ones(len(reco), bool)
    for k, e in enumerate(edges):                      # s5n_pseudo.fid_mask
        inside &= (reco[:, k] >= e[0]) & (reco[:, k] < e[-1])
    return smooth.template_rows({"tmpl": reco[inside], "tmpl_w": np.asarray(w[inside], float)})[0]


def tied(feat: np.ndarray, spl_refine, count: int) -> bool:
    try:
        spl_refine.template_knots(feat, count)
        return False
    except spl_refine.SPLRefusal as exc:
        if "increasing" not in str(exc):               # another refusal is not a tie
            raise
        return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--nd", type=Path, required=True)
    ap.add_argument("--npz", type=pinned, required=True)
    ap.add_argument("--bkg", type=pinned, required=True)
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--knots-only", action="store_true")
    how.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(a.nd))
    import smooth_candidate as smooth

    feat = template(a.npz, a.bkg, smooth)
    ties = {"axis (8)": tied(feat, smooth.spl_refine, 8), "pair (4)": tied(feat, smooth.spl_refine, 4)}
    for name, t in ties.items():
        print(name, "knots:", "TIED" if t else "distinct")
    if a.knots_only:
        return int(any(ties.values()))
    a.out.mkdir()                                      # refuses an existing folder
    docs = {"c2": smooth.build_c2_manifest(feat, smooth.N_ROWS, **C2), "c4": smooth.build_c4_manifest(feat, **C4)}
    if not any(ties.values()):
        docs["c3p"] = smooth.build_c3p_manifest(feat, smooth.N_ROWS, **C3P)
    for name, doc in sorted(docs.items()):
        smooth.write_manifest(doc, a.out / f"{name}.json")
        print(hashlib.sha256((a.out / f"{name}.json").read_bytes()).hexdigest(), f"{name}.json")
    return int(any(ties.values()))


if __name__ == "__main__":
    sys.exit(main())
