#!/usr/bin/env python3
"""Version 2's quadrant comparison (``cr``): the sixteen cells of the 5D result, summed over E_avail, q3 and W, beside version 1's 2D result.

    v2_cr.py --product PRODUCT.json SHA256 --central CENTRAL.npz SHA256 --tune truth_ALL.npz --out cr139.json

For each of the four (pT, p_par) quadrants it writes the sum over the quadrant's reported cells, plus its unreported boxes at the central
value with an uncertainty of 100% (QA and QB have two each), the 2D result's sum, and their difference. The arithmetic is
fd_gencmp.cmd_overlap's. Three things are different, by the director's rulings of 2026-12-22:

* **Differences only.** No outcome, bound, correlation or significance is formed, and no combined uncertainty.
* **The 2D side is version 1's**: each quadrant's S and sigma from the committed cr.vf.json, which carry over to version 2 because the 2D
  result does. Nothing else of that file is used. If the 2D covariance changes, its four sigmas have to be made again.
* **No 3D side.**

It is made straight from the final product, with and without C_PL5D. So the chain's phase 2 has nothing to swap in it, and a profile leaves
``cr`` out there.

PRODUCT is the data product with V_F (its two matrices are named in MATRICES), CENTRAL the 139 central's fine grid, and truth_ALL.npz
MINERvA Tune v1's 139 truth, for the size of the unreported boxes in the simulation. C0: CENTRAL's integrals over the cells equal PRODUCT's f to 1e-12.

It sums version 2's cells, so on the real files it runs only after the director's go-ahead for the first number.
CANNOT AUTHORIZE: a reading, a claim or paper text.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.append(str(ND))
import fd_g_predictions139 as P  # noqa: E402  (the pin of Tune v1's 139 truth)
import fd_gencmp as G  # noqa: E402
import v2_run_zen as Z  # noqa: E402

LABEL = "PRELIMINARY (not released): differences only, no verdict"
TWO_D = G.FD / "fd/with-vf/p2/cr.vf.json"
TWO_D_SHA256 = "f58bc91280436c83d5cadf8a123c8184d66068f66208ff04a3e89d6cf5d849f1"
MATRICES = {"reported": "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e", "without_C_PL5D": "C_total_plus_C_resp_plus_DeltaC_e"}
CELLS = [f"R{c:02d}" for c in range(G.N_CELLS)]


def stop(why):
    raise SystemExit(f"STOP v2_cr: {why}")


def pinned(path, want) -> bytes:
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != want:
        stop(f"{path} is not the pinned file")
    return data


def product(data: bytes) -> tuple[np.ndarray, dict]:
    """f and the two matrices, checked as fd_gencmp139.v2_result checks them."""
    d = json.loads(data)
    f, R = np.asarray(d["f"], float), {k: np.asarray(d["matrices"][m], float) for k, m in MATRICES.items()}
    if [c["cell"] for c in d["cells"]] != CELLS or f.shape != (G.N_CELLS,) or not (np.isfinite(f).all() and (f > 0).all()):
        stop("the product doesn't hold the sixteen cells in order, with finite positive values")
    for k, m in R.items():
        if m.shape != (G.N_CELLS,) * 2 or not np.isfinite(m).all() or not np.allclose(m, m.T, rtol=0, atol=1e-12 * np.abs(np.diag(m)).max()) \
                or np.linalg.eigvalsh((m + m.T) / 2)[0] <= 0:       # the half eigvalsh doesn't read is summed below too
            stop(f"{MATRICES[k]} is not a finite, symmetric, positive definite 16 x 16 matrix")
    pl = R["reported"] - R["without_C_PL5D"]
    if np.linalg.eigvalsh((pl + pl.T) / 2)[0] < -1e-9 * np.abs(np.diag(R["reported"])).max():
        stop("C_PL5D, the difference of the two matrices, is not positive semidefinite")
    return f, R


def fine(data: bytes, what: str) -> np.ndarray:
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        if "xsec_flat" not in z.files:
            stop(f"{what} has no xsec_flat")
        x = np.asarray(z["xsec_flat"], float)
    if x.shape != (G.N_FINE,) or not np.isfinite(x).all():
        stop(f"{what} is not a finite fine grid of {G.N_FINE} cells")
    return x


def two_d() -> dict:
    """{quadrant: S and sigma} of version 1's 2D result. Nothing else leaves this function."""
    q = json.loads(pinned(TWO_D, TWO_D_SHA256))["quadrants"]
    if set(q) != set(G.QUADRANTS):
        stop("the 2D record has other quadrants")
    return {k: {"S": q[k]["2D"]["S"], "sigma": q[k]["2D"]["sigma"]} for k in G.QUADRANTS}


def quadrant(Q: dict, f, R: dict, boxes: dict, share_tune: float, d2: dict) -> dict:
    a = np.zeros(G.N_CELLS)
    a[Q["cells"]] = 1.0
    add, box2 = sum(boxes.values()), sum(v ** 2 for v in boxes.values())
    s = float(a @ f) + add
    sig = {k: float(np.sqrt(a @ m @ a + box2)) for k, m in R.items()}
    return {"cells": [CELLS[c] for c in Q["cells"]], "S16": s, "sigma16_reported": sig["reported"],
            "sigma16_without_C_PL5D": sig["without_C_PL5D"], "unreported_boxes_central": boxes,
            "unreported_share_central": add / s, "unreported_share_MnvTune": share_tune,
            "label": "includes unreported boxes at their central value, +-100%" if boxes else "complete",
            "2D": {**d2, "d": s - d2["S"], "d_pct": 100 * (s / d2["S"] - 1)}}


def quadrants(f, R: dict, x, tune, d2: dict) -> dict:
    defn = json.loads(pinned(G.DEFINITION, G.sa.DEFINITION_SHA256))
    qc = G.quadrant_cells(defn)
    if any(qc[q]["cells"] != Q["cells"] or qc[q]["unreported"] != Q["unreported"] or len(qc[q]["boxes"]) != 8 for q, Q in G.QUADRANTS.items()):
        stop("the definition's quadrants are not fd_gencmp.QUADRANTS")
    if not np.allclose(G.cell_matrix() @ x, f, rtol=G.TOL, atol=0):
        stop("C0: the central's integrals over the sixteen cells are not the product's f")
    cmap, _ = G.sa.s1.coarse_map(G.sa.s1.H2_EDGES)
    vol = G.sa.s1.fine_volume()
    box = {k: {b: float((v * vol)[cmap == b].sum()) for b in range(32)} for k, v in (("central", x), ("tune", tune))}
    out = {}
    for q, Q in G.QUADRANTS.items():
        open_ = Q["unreported"]
        share = sum(box["tune"][b] for b in open_) / sum(box["tune"][b] for b in qc[q]["boxes"]) if open_ else 0.0
        out[q] = quadrant(Q, f, R, {str(b): box["central"][b] for b in open_}, share, d2[q])
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("product", "central"):
        ap.add_argument(f"--{k}", nargs=2, required=True, metavar=("FILE", "SHA256"))
    for k in ("tune", "out"):
        ap.add_argument(f"--{k}", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        stop(f"{a.out} exists already")
    f, R = product(pinned(*a.product))
    rows = quadrants(f, R, fine(pinned(*a.central), "the central"), fine(pinned(a.tune, P.TUNE_SHA256), "Tune v1"), two_d())
    rec = {"schema": "v2-cr/1", "def": "139", "status": LABEL, "quadrants": rows, "matrices": MATRICES,
           "inputs": {"product": a.product[1], "central": a.central[1], "tune": P.TUNE_SHA256, "two_d": TWO_D_SHA256,
                      "definition": G.sa.DEFINITION_SHA256},
           "openblas": {f"{Path(p).parent.name}/{Path(p).name}": dict(zip(("version", "core", "threads"), v)) for p, v in Z.cores().items()},
           "code_sha256": {Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                           for p in (__file__, G.__file__, G.fg.__file__, G.sa.__file__, G.sa.s1.__file__)}}
    part = a.out.with_name(a.out.name + ".part")
    with open(part, "x") as fh:
        fh.write(json.dumps(rec, indent=1) + "\n")
    try:
        os.link(part, a.out)                                               # unlike a rename, this never replaces a file made meanwhile
    except FileExistsError:
        stop(f"{a.out} exists already")
    finally:
        os.unlink(part)
    print("PASS v2_cr: four quadrants written,", hashlib.sha256(a.out.read_bytes()).hexdigest())      # no number is printed
    return 0


if __name__ == "__main__":
    sys.exit(main())
