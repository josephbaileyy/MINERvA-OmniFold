#!/usr/bin/env python3
"""The package's comparison files, from our own readouts. They let a user check newbins.py.

    python3 mk_comparison.py PROJECTION.npz SHA PROJECTION.json SHA S1_ASSEMBLY.json SHA BLOCK.npz SHA \\
                             PROJECTION.npz SHA PROJECTION.json SHA S1_ASSEMBLY.json SHA BLOCK.npz SHA CONSTANTS.json OUT_DIR

The first four files are the result with the scaling, the next four the one without it.
OUT_DIR gets, for each binning, <name>.json with the edges for --edges and <name>.npz: `bins` (which of the program's bins ours are, in its order), f, V_total,
V_without_scaling and sigma_<source>. The sixteen cells need no edges. Whatever two of the readouts both hold has to agree; no value is printed.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

PT = [0.0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5]         # our published p_T edges; the fine grid's are slightly different
VIEWS = {"M205": ("pt_pz", ("pt", "pz")), "P-pT": ("pt", ("pt",)), "P-pz": ("pz", ("pz",)), "TOT": ("total", ()), "P-Eav": ("eavail", ("eavail",)), "P-q3": ("q3", ("q3",)),
         "P-W": ("W", ("W",)), "J-Eav-q3": ("eavail_q3", ("eavail", "q3")), "J-Eav-W": ("eavail_W", ("eavail", "W"))}
SOURCE = {"stat": "statistics", "flux": "flux", "interaction": "interaction", "detector": "detector", "lateral": "shifted_kinematics", "C_resp": "response",
          "normalization": "normalization", "C_model": "starting_shape", "C_PL5D": "run_periods", "inflation": "scaling"}


def stop(msg: str):
    raise SystemExit(f"mk_comparison: {msg}")


def pinned(path: str, digest: str) -> bytes:
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        stop(f"{path}: another checksum")
    return raw


def total_of(sigma: dict) -> np.ndarray:
    return np.sqrt(sum(v ** 2 for v in sigma.values()))


def make(npz, views: dict, s1: dict, block, fine: dict) -> dict[str, tuple[dict | None, dict]]:
    out = {}
    for view, (name, axes) in VIEWS.items():
        v = views[view]
        if set(v["sigma_by_block"]) != {*SOURCE, "seed"} or any(v["sigma_by_block"]["seed"]):
            stop(f"{view}: other sources than expected")
        f, V = npz[f"{view}/f"], npz[f"{view}/V"]
        sigma = {SOURCE[k]: np.array(x) for k, x in v["sigma_by_block"].items() if k != "seed"}
        if not (np.array_equal(f, v["f_B"]) and np.array_equal(npz[f"{view}/cells"], v["cells"]) and np.allclose(total_of(sigma), np.sqrt(np.diag(V)), rtol=1e-12, atol=0)):
            stop(f"{view}: its two files, or its sources and its total, disagree")
        edges = {a: PT if a == "pt" else fine[a] for a in axes} or {"pt": [PT[0], PT[-1]]}
        out[name] = edges, {"bins": np.array(v["cells"]), "f": f, "V_total": V, **{f"sigma_{k}": x for k, x in sigma.items()}}
    f, V = npz["f16"], npz["C16_total"]
    rel = {SOURCE[k]: np.array(x) * f for k, x in s1["relative_sigma"].items() if k in SOURCE}
    d = block["DeltaC_e"]
    resp = block["C_resp_plus_DeltaC_e"] - d
    per = block["C_resp_plus_C_PL5D_plus_DeltaC_e"] - block["C_resp_plus_DeltaC_e"]
    rel |= {"response": np.sqrt(np.diag(resp)), "run_periods": np.sqrt(np.diag(per)), "scaling": np.sqrt(np.diag(d))}
    if set(rel) != set(SOURCE.values()) or any(s1["relative_sigma"]["seed"]):
        stop(f"the sixteen cells: other sources than expected: {sorted(rel)}")
    if not (np.allclose(f, block["f"], rtol=1e-12, atol=0) and np.allclose(V, block["C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"], rtol=0, atol=1e-10 * np.diag(V).min())
            and np.allclose(total_of(rel), np.sqrt(np.diag(V)), rtol=1e-10, atol=0)):
        stop("the sixteen cells: the readouts, or the sources and the total, disagree")
    out["sixteen"] = None, {"bins": np.arange(16), "f": f, "V_total": V, **{f"sigma_{k}": x for k, x in rel.items()}}
    return out


def both(scaled: dict, plain: dict) -> dict:
    """The files of the result with the scaling, each with V_without_scaling from the other. The two may differ by the scaling alone."""
    for name, (edges, x) in scaled.items():
        y = plain[name][1]
        same = [k for k in x if k not in ("V_total", "sigma_scaling")]
        if plain[name][0] != edges or any(not np.allclose(x[k], y[k], rtol=1e-12, atol=0) for k in same) or np.any(y["sigma_scaling"]):
            stop(f"{name}: the results with and without the scaling differ in more than the scaling")
        d = np.diag(x["V_total"])
        if not np.allclose(np.diag(y["V_total"]) + x["sigma_scaling"] ** 2, d, rtol=1e-10, atol=0):
            stop(f"{name}: the scaling isn't the difference between the two")
        x["V_without_scaling"] = y["V_total"]
    return scaled


def main(a: list[str]) -> int:
    if len(a) != 18:
        stop("see the first lines of this file for the call")
    fine, sets = json.loads(Path(a[16]).read_text())["fine_edges"], []
    for b in (a[:8], a[8:16]):
        raw = [pinned(p, s) for p, s in zip(b[0::2], b[1::2])]
        npz, block = (np.load(io.BytesIO(raw[i]), allow_pickle=False) for i in (0, 3))
        sets.append(make(npz, json.loads(raw[1])["views"], json.loads(raw[2]), block, fine))
    files = both(*sets)
    out = Path(a[17])
    out.mkdir()
    for name, (edges, arrays) in files.items():
        if edges:
            (out / f"{name}.json").write_text(json.dumps(edges) + "\n")
        np.savez(out / f"{name}.npz", **arrays)
        print(f"{name}: {arrays['bins'].size} bins")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
