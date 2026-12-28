#!/usr/bin/env python3
"""Version 2's new covariance, made with the missed events' own weights, beside the one before it. RULES.md (sha256 1a5acd5e...), section 5.

    v2_own_compare.py stay     --cresp OLD NEW --periods OLD NEW
    v2_own_compare.py compare  --assembly OLD NEW --block OLD NEW --projection OLDDIR NEWDIR --out NEW_DIR

``stay``: C_resp (cresp.npz) and the run-period block C_PL,5D (its readout) don't use the 167 variations, so every array of theirs must be the old one,
bit for bit. It prints names, and ends with 1 if one differs.

``compare``: a description, not a test. It has no limit and no verdict, and nothing follows from it for the adoption. ``--block`` is vf_block.npz, which
holds C_e, C_e^infl and C_rep; the projection's folders hold projection.json and projection.npz, the new one also muon_blocks.npz. NEW_DIR gets
comparison.json and comparison.md. It prints their sha256 and no value.
CANNOT AUTHORIZE: a claim, a note text or a release.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parent
sys.path[:0] = [str(ND), str(ND / "b5d")]
import b5d_build as B  # noqa: E402
import fd_vf_addition as V  # noqa: E402
import v2_own_weights as ow  # noqa: E402


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def arrays(p) -> dict:
    with np.load(p, allow_pickle=False) as z:
        return {k: np.array(z[k]) for k in z.files}


def stay(cresp, periods) -> int:
    old, new = map(arrays, cresp)
    p, q = (np.array(json.loads(Path(x).read_text())["C_PL5D"]["C_PL5D_rel"], float) for x in periods)
    names = [k for k in sorted(set(old) | set(new)) if k.startswith("C_resp") or k == "f"]
    bad = [k for k in names if k not in old or k not in new or not V.same_bits(old[k], new[k])] + ([] if V.same_bits(p, q) else ["C_PL5D_rel"])
    print(f"{len(names) + 1} arrays compared: {', '.join([*names, 'C_PL5D_rel'])}")
    print("FAIL, not the old ones: " + ", ".join(bad) if bad or "C_resp" not in names else "PASS, bit for bit")
    return 1 if bad or "C_resp" not in names else 0


def sigma(C) -> np.ndarray:
    return np.sqrt(np.diag(C))


def ratio(new, old) -> list:
    """new / old, None where the old one is zero."""
    return [float(a / b) if b > 0 else None for a, b in zip(new, old)]


def three(x: list) -> dict:
    v = [y for y in x if y is not None]
    return {"smallest": min(v), "median": float(np.median(v)), "largest": max(v)}


def modes(old: np.ndarray, new: np.ndarray) -> list:
    """Each new eigenmode of C_e: its eigenvalue new / old at the same rank, its band of the fluctuation term, and the old band in which most of it lies."""
    (w0, V0), (w1, V1) = B.eig_sorted(old), B.eig_sorted(new)
    band = {i: r + 1 for r, (a, b) in enumerate(B.BANDS) for i in range(a, b)}
    out = []
    for k in range(w1.size):
        share = [float(np.sum((V0[:, a:b].T @ V1[:, k]) ** 2)) for a, b in B.BANDS]
        out.append({"rank": k + 1, "eigenvalue_new_over_old": float(w1[k] / w0[k]), "band": band[k], "old_band_with_most_of_it": int(np.argmax(share)) + 1, "share_there": max(share)})
    return out


def compare(assembly, block, projection) -> dict:
    a0, a1 = map(arrays, assembly)
    b0, b1 = map(arrays, block)
    blocks = json.loads(str(a1["meta"]))["blocks"]
    if not V.same_bits(b1["C_e"], a1["C_e"]) or not V.same_bits(b0["C_e"], a0["C_e"]) or not V.same_bits(a0["f"], a1["f"]):
        raise SystemExit("STOP: a block file isn't of its assembly, or the two assemblies have another central value")
    r0, r1 = b0[V.REPORTED_F], b1[V.REPORTED_F]
    c0, c1 = (r / np.outer(sigma(r), sigma(r)) for r in (r0, r1))
    d = np.abs(c1 - c0)
    i, j = np.unravel_index(np.argmax(d), d.shape)
    again = [k for k in blocks if ow.made_again(k)]
    cells = {"cells": json.loads(str(a1["meta"]))["cells"], "C_rep": ratio(sigma(r1), sigma(r0)), "C_e": ratio(sigma(a1["C_e"]), sigma(a0["C_e"])),
             "blocks": {k: {"new_over_old": ratio(sigma(a1[k]), sigma(a0[k])), "share_of_the_new_variance": (np.diag(a1[k]) / np.diag(r1)).tolist()} for k in again}}
    p0, p1 = (json.loads((Path(x) / "projection.json").read_text())["views"] for x in projection)
    n1, m1 = arrays(Path(projection[1]) / "projection.npz"), arrays(Path(projection[1]) / "muon_blocks.npz")
    bins = {}
    for k in p1:
        if p1[k]["cells"] != p0[k]["cells"] or p1[k]["f_B"] != p0[k]["f_B"]:
            raise SystemExit(f"STOP: {k} has other bins or central values than before")
        x = ratio(p1[k]["sigma"], p0[k]["sigma"])
        bins[k] = {**three(x), "each_bin": x}
        if f"assumed/{k}/V" in m1:
            s, t = sigma(n1[f"{k}/V"]), sigma(m1[f"assumed/{k}/V"])
            bins[k]["events_without_q3_or_W"] = {"what": "uncertainty with their own values / with the old assumption, both with the new weights", **three(ratio(s, t)), "each_bin": ratio(s, t)}
            bins[k]["weights_alone"] = {"what": "uncertainty with the new weights and the old assumption / version 2's", **three(ratio(t, np.array(p0[k]["sigma"])))}
    return {"schema": "v2-own-compare/1", "status": "PRELIMINARY", "what": "a description, not a test: no limit, no verdict (RULES.md, section 5)",
            "sixteen_cells": cells, "correlation_of_C_rep": {"largest_change": float(d[i, j]), "between": [cells["cells"][i], cells["cells"][j]], "old": float(c0[i, j]), "new": float(c1[i, j])},
            "eigenmodes_of_C_e": modes(a0["C_e"], a1["C_e"]), "binnings": bins}


def table(d: dict) -> str:
    c, out = d["sixteen_cells"], ["# Version 2's covariance, new beside old: PRELIMINARY", "", d["what"], "", "| cell | C_rep | C_e | largest change of a block, with its share of the new variance |", "|---|---|---|---|"]
    show = lambda v: "none before" if v is None else f"{v:.4f}"
    for i, name in enumerate(c["cells"]):
        k = max(c["blocks"], key=lambda b: abs((c["blocks"][b]["new_over_old"][i] or 1) - 1))
        out.append(f"| {name} | {show(c['C_rep'][i])} | {show(c['C_e'][i])} | {k}: {show(c['blocks'][k]['new_over_old'][i])}, {c['blocks'][k]['share_of_the_new_variance'][i]:.4f} |")
    r = d["correlation_of_C_rep"]
    out += ["", f"Largest change in the correlation matrix of C_rep: {r['largest_change']:.4f}, {r['between'][0]} with {r['between'][1]} ({r['old']:.4f} before, {r['new']:.4f} now).", "",
            "| eigenmode of C_e | eigenvalue, new / old | band | old band with most of it | share there |", "|---|---|---|---|---|"]
    out += [f"| {m['rank']} | {m['eigenvalue_new_over_old']:.4f} | {m['band']} | {m['old_band_with_most_of_it']} | {m['share_there']:.4f} |" for m in d["eigenmodes_of_C_e"]]
    out += ["", "| binning | smallest | median | largest | the same with the old assumption for the events without a true q3 or W |", "|---|---|---|---|---|"]
    for k, b in d["binnings"].items():
        w = b.get("weights_alone")
        out.append(f"| {k} | {b['smallest']:.4f} | {b['median']:.4f} | {b['largest']:.4f} | " + (f"{w['smallest']:.4f}, {w['median']:.4f}, {w['largest']:.4f} |" if w else "– |"))
    return "\n".join([*out, "", "All ratios are uncertainties, new / old. Every block of every cell is in comparison.json.", ""])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    for step, names in (("stay", ("cresp", "periods")), ("compare", ("assembly", "block", "projection"))):
        p = sub.add_parser(step, allow_abbrev=False)
        for n in names:
            p.add_argument(f"--{n}", nargs=2, required=True, metavar=("OLD", "NEW"))
        if step == "compare":
            p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.step == "stay":
        return stay(a.cresp, a.periods)
    d = compare(a.assembly, a.block, a.projection)
    files = {f"{n}_{w}": sha(p) for n, pair in (("assembly", a.assembly), ("block", a.block)) for w, p in zip(("old", "new"), pair)}
    files |= {f"{x}_{w}": sha(Path(p) / x) for w, p in zip(("old", "new"), a.projection) for x in ("projection.json", "projection.npz")}
    d.update(inputs_sha256=files, code_sha256={Path(m).name: sha(m) for m in (__file__, B.__file__, V.__file__, ow.__file__)})
    a.out.mkdir()
    for name, text in (("comparison.json", json.dumps(d, indent=1, allow_nan=False) + "\n"), ("comparison.md", table(d))):
        with open(a.out / name, "x") as fh:
            fh.write(text)
        print(f"{sha(a.out / name)}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
