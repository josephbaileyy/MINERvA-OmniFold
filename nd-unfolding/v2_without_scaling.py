#!/usr/bin/env python3
"""Version 2's second set of uncertainties: the accepted covariance files again, without the scaling (Addition 2 to RULES.md, sha256 in RULE).

    v2_without_scaling.py FOLDER --product-sha256 SHA --controls-sha256 SHA --out NEW_FOLDER

FOLDER is an accepted result (docs/orchestration/state/v2-5d-...). The two sha256 are those of its fd/with-vf/data-product/fd_data_product_vf.json and its
projection/projection/controls.json. Every other file is found and checked through them. NEW_FOLDER gets the same files at the same places, with the same
names and keys, so that a program can read either set by path and sha256:

  fd/with-vf/block/vf_block.npz, .json                 the sixteen cells
  fd/with-vf/data-product/fd_data_product_vf*          the same as JSON and CSV
  projection/projection/projection.npz, .json, controls.json, and muon_blocks.npz if FOLDER has one: every other binning
  without-scaling.json                                 what was made from what, and how far the checks were off

The main result keeps the scaling. In the files made here the three scaling factors are 1: DeltaC_e is zero, C_e_infl is C_e, and every sum that held DeltaC_e has lost it. So a key that ends in
plus_DeltaC_e holds the sum without that term here. In the other binnings the term is W DeltaC_e W^T, with W the share of each sixteen-cell value that lies in a
bin. The projection's file has only its diagonal, so it is made again with v2_projection.py's own functions and compared with that diagonal. Central values,
bins, all other blocks and the statistical replicas are copied. The run fails unless the sixteen cells equal both the sum of their parts and the chain's own
matrix from before the term was added (fd/with-cpl), to 1e-12. It prints names, sha256 and "pass", and no value."""
from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
sys.path.insert(0, str(_ND))
import v2_projection as pj  # noqa: E402
from v2_projection import arrays_of, pinned_bytes, refuse, sha, strict_json  # noqa: E402

fv, uc, va = pj.fv, pj.uc, pj.va
RULE = "a09d60c4a50456db485a1bacdba1b0056d22343401fd15110d90f8c27fb904c2"
BLOCK, PRODUCT, PROJ = "fd/with-vf/block/", "fd/with-vf/data-product/", "projection/projection/"
BEFORE = "fd/with-cpl/data-product/fd_data_product_cpl.json"
TOL, TOL_BINS = 1e-12, 1e-10                                    # the sixteen cells; the other binnings, as v2_projection.py's control 2
SUMS = ("C_resp_plus_DeltaC_e", "C_resp_plus_C_PL5D_plus_DeltaC_e", fv.WITHOUT_F, fv.REPORTED_F)
WHAT = "the second set, without the scaling. The three scaling factors are 1, DeltaC_e is zero, C_e_infl is C_e (Addition 2 to RULES.md). Not the reported covariance"


def packed(a: dict) -> bytes:
    buf = io.BytesIO()
    np.savez_compressed(buf, **a)
    return buf.getvalue()


def off(A, B, scale: float) -> float:
    A, B = np.asarray(A, float), np.asarray(B, float)
    return float(np.abs(A - B).max() / scale) if A.shape == B.shape and np.all(np.isfinite(A)) and np.all(np.isfinite(B)) else float("inf")


def need(ok: bool, why: str) -> None:
    if not ok:
        refuse(why)


# ------------------------------------------------------------------------------------------------- the sixteen cells

def sixteen(folder: Path, product_sha: str) -> tuple[dict, dict, dict, np.ndarray]:
    """The new files of the block and the product, the checks, the pins that were used, and DeltaC_e."""
    dp = strict_json(pinned_bytes({"path": PRODUCT + "fd_data_product_vf.json", "sha256": product_sha}, folder, "the data product"), "the data product")
    said, pins = dp["inputs_sha256"], {PRODUCT + "fd_data_product_vf.json": product_sha}
    pins.update({BLOCK + "vf_block.npz": said["block_npz"], BLOCK + "vf_block.json": said["block_json"], BEFORE: said["data_product"]})
    blk = arrays_of(folder / BLOCK / "vf_block.npz", said["block_npz"], "the block")
    bj = strict_json(pinned_bytes({"path": BLOCK + "vf_block.json", "sha256": said["block_json"]}, folder, "the block's readout"), "the block's readout")
    was = strict_json(pinned_bytes({"path": BEFORE, "sha256": said["data_product"]}, folder, "the product before the term"), "the product before the term")
    need(list(blk) == ["f", "C_e", "C_e_infl", "DeltaC_e", *SUMS] and bj["npz"]["sha256"] == said["block_npz"], "the block has other keys, or its readout is another one's")
    M = {k: np.array(v, float) for k, v in dp["matrices"].items()}
    need(tuple(M) == fv.PRODUCT_MATRICES and all(fv.same_bits(M[k], blk[k]) for k in M if k in blk) and fv.same_bits(np.array(dp["f"], float), blk["f"]),
         "the data product and the block differ")
    dC = blk["DeltaC_e"]
    need(fv.same_bits(dC, blk["C_e_infl"] - blk["C_e"]), "DeltaC_e isn't C_e_infl - C_e")

    less = {**blk, "C_e_infl": blk["C_e"].copy(), "DeltaC_e": np.zeros_like(dC), **{k: blk[k] - dC for k in SUMS}}
    parts, old = {k: M[k] for k in ("C_e", "C_model_abs", "C_resp", "C_PL5D")}, {k: np.array(v, float) for k, v in was["matrices"].items()}
    want = {"C_resp_plus_DeltaC_e": parts["C_resp"], "C_resp_plus_C_PL5D_plus_DeltaC_e": parts["C_resp"] + parts["C_PL5D"],
            fv.WITHOUT_F: parts["C_e"] + parts["C_model_abs"] + parts["C_resp"], fv.REPORTED_F: sum(parts.values())}
    scale = float(np.abs(np.diag(less[fv.REPORTED_F])).max())
    checks = {"sum of the parts": max(off(less[k], want[k], scale) for k in SUMS),
              "the chain's matrix before the term": max(off(less[fv.REPORTED_F], old[fv.A.REPORTED], scale), off(less[fv.WITHOUT_F], old["C_total_plus_C_resp"], scale))}
    need(fv.same_bits(np.array(was["f"], float), blk["f"]) and all(v <= TOL for v in checks.values()), f"the sixteen cells without the term are not the sum of their parts: {checks}")
    f = blk["f"]
    for k in (fv.WITHOUT_F, fv.REPORTED_F):
        need(fv.symmetric(less[k]) and bool(np.linalg.eigvalsh((less[k] + less[k].T) / 2 / np.outer(f, f)).min() > 0), f"{k} is not symmetric and positive definite")

    rel = {k: np.sqrt(np.diag(v)) / f for k, v in less.items() if k != "f"}
    npz = fv.A.npz_bytes(less)
    block_json = {**bj, "labels": {**bj["labels"], "without_scaling": WHAT}, "npz": {**bj["npz"], "sha256": sha(npz)}, "relative_sigma": {k: rel[k].tolist() for k in bj["relative_sigma"]}}
    out = {BLOCK + "vf_block.npz": npz, BLOCK + "vf_block.json": text(block_json)}
    mats = {k: less.get(k, M[k]) for k in M}
    p = {"f": f, "matrices": mats, "correlation": fv.F.correlation(mats[fv.REPORTED_F]), "relative_sigma": {k: np.sqrt(np.diag(v)) / f for k, v in mats.items()}}
    tables = {n: t.encode() for n, t in fv.product_files(p, dp).items()}
    need(set(tables) == set(dp["files_sha256"]), "the data product has other tables")
    doc = {**dp, "labels": {**dp["labels"], "covariance": WHAT}, "matrices": {k: v.tolist() for k, v in mats.items()}, "correlation": p["correlation"].tolist(),
           "relative_sigma": {k: v.tolist() for k, v in p["relative_sigma"].items()}, "files_sha256": {n: sha(t) for n, t in tables.items()},
           "inputs_sha256": {**said, "block_npz": sha(npz), "block_json": sha(out[BLOCK + "vf_block.json"])}}
    out.update({PRODUCT + n: t for n, t in tables.items()})
    out[PRODUCT + "fd_data_product_vf.json"] = text(doc)
    return out, checks, pins, dC


def text(doc: dict) -> bytes:
    return (json.dumps(doc, indent=1, allow_nan=False) + "\n").encode()


# ------------------------------------------------------------------------------------------------- the other binnings

def projected_term(folder: Path, inputs_sha: str, block_sha: str, dC: np.ndarray, a: dict) -> dict:
    """W DeltaC_e W^T in the bins of every view, from the central value's own histogram. The bins and values must be the ones in the projection's file."""
    d = strict_json(pinned_bytes({"path": "projection/inputs.json.txt", "sha256": inputs_sha}, folder, "the projection's inputs file"), "the projection's inputs file")
    base = folder / "projection"
    need(d["inflation"]["sha256"] == block_sha, "the projection was made with another block")
    d_asm = va.check_inputs(strict_json(pinned_bytes(d["assembly"]["inputs"], base, "the assembly's inputs"), "the assembly's inputs"))
    at = (base / d["assembly"]["inputs"]["path"]).parent
    definition = pinned_bytes(d_asm["h2_definition"], at, "the H2 definition")
    cells16 = uc.cells16("cells16", definition, d_asm["h2_definition"]["fine_map_sha256"])
    ten, lists = pj.binning_files(d["empty"], base, d_asm, definition)
    stack = pj.Stack([cells16, *ten])
    m = va.load_class("central", d_asm["classes"]["central"], at, "139")[0][va.CENTRAL]
    need(m["side_sha256"] == pj.PINS["central_union"], "the central's union histogram is not the declared one")
    u = uc.read_member(va.CENTRAL, m["product"], m["product_sha256"], m["side"], m["side_sha256"], "139")["union_xsec"]
    g = stack.project(u)
    filled = g > 0
    place, out = stack.slices(filled), {}
    W = pj.overlap(stack, cells16, u.ravel(order="C") * uc.union_volume())[filled]
    need(np.array_equal(W[:16], np.eye(16)), "the sixteen cells don't lie on themselves")
    T = W @ dC @ W.T
    for b, i, j in zip(ten, stack.start[1:], stack.start[2:]):
        own, k = filled[i:j], b.name
        need(np.array_equal(lists["cells"][k][own], a[f"{k}/cells"]) and np.array_equal(g[i:j][own], a[f"{k}/g"]), f"{k}: other bins or values than in the projection's file")
        out[k] = T[place[k], place[k]]
    return out


def projection(folder: Path, controls_sha: str, block_sha: str, dC: np.ndarray, new16: np.ndarray) -> tuple[dict, dict, dict]:
    c = strict_json(pinned_bytes({"path": PROJ + "controls.json", "sha256": controls_sha}, folder, "the projection's controls"), "the projection's controls")
    need(c.get("schema") == "v2-projection-controls/1" and c.get("pass") is True and c.get("failed") == [], "the projection's controls did not all pass")
    said = c["outputs_sha256"]
    need(set(said) in ({"projection.npz", "projection.json"}, {"projection.npz", "projection.json", "muon_blocks.npz"}), "the projection has other files")
    a = arrays_of(folder / PROJ / "projection.npz", said["projection.npz"], "the projection")
    doc = strict_json(pinned_bytes({"path": PROJ + "projection.json", "sha256": said["projection.json"]}, folder, "the projection's readout"), "the projection's readout")
    single = arrays_of(folder / PROJ / "muon_blocks.npz", said["muon_blocks.npz"], "the muon blocks") if "muon_blocks.npz" in said else {}
    need(doc["inputs_file_sha256"] == c["inputs_file_sha256"], "the projection's readout is of other inputs")
    term = projected_term(folder, c["inputs_file_sha256"], block_sha, dC, a)
    need(set(term) == set(doc["views"]), "the projection has other views")
    checks = {"diagonal of the term": 0.0}
    a["C16_total"] = a["C16_total"] - dC
    checks["the sixteen cells in both files"] = pj.scaled_max(a["C16_total"], new16, new16)
    for k, v in doc["views"].items():
        s = a[f"{k}/f"] / a[f"{k}/g"] if k in pj.MUON else np.ones(a[f"{k}/f"].size)
        add, V = term[k] * np.outer(s, s), a[f"{k}/V"]
        checks["diagonal of the term"] = max(checks["diagonal of the term"], *(
            float(np.max(np.abs(np.array(v[n]["inflation"]) ** 2 - np.diag(add)) / np.diag(V))) for n in ("sigma_by_block", "sigma_of_each_block")))
        a[f"{k}/V"] = V = V - add
        if f"assumed/{k}/V" in single:
            single[f"assumed/{k}/V"] = single[f"assumed/{k}/V"] - add
        need(not (why := pj.matrix_problem(V)), f"{k} without the term: {why}")
        sig = np.sqrt(np.diag(V))
        v.update(sigma=sig.tolist(), correlation=(V / np.outer(sig, sig)).tolist())
        for n in ("sigma_by_block", "sigma_of_each_block"):
            v[n]["inflation"] = [0.0] * sig.size
            total = np.sqrt(sum(np.array(x) ** 2 for x in v[n].values()))
            checks["the blocks' squares"] = max(checks.get("the blocks' squares", 0.0), float(np.max(np.abs(total / sig - 1))))
        if "ratio_to_prior_sigma" in v:
            v["ratio_to_prior_sigma"] = (sig / np.array(v["prior_tune_v1"])).tolist()
        if "neighbours" in v:
            v["neighbours"] = pj.neighbours(a[f"{k}/cells"], tuple(len(e) - 1 for e in uc.v2_proj_binnings()[k]["edges"].values()), V)
    need(all(x <= TOL_BINS for x in checks.values()), f"the other binnings without the term: {checks}")
    doc["notes"] = {**doc["notes"], "inflation": WHAT}
    files = {PROJ + "projection.npz": packed(a), PROJ + "projection.json": pj.dump(doc), **({PROJ + "muon_blocks.npz": packed(single)} if single else {})}
    files[PROJ + "controls.json"] = pj.dump({**c, "outputs_sha256": {n.removeprefix(PROJ): sha(v) for n, v in files.items()}, "without_scaling": {"what": WHAT, "made_from_controls_sha256": controls_sha}})
    return files, checks, {PROJ + "controls.json": controls_sha, "projection/inputs.json.txt": c["inputs_file_sha256"], **{PROJ + n: s for n, s in said.items()}}


def make(folder: Path, product_sha: str, controls_sha: str, out: Path) -> dict:
    folder, out = Path(folder).resolve(), Path(out).resolve()
    need(not os.path.lexists(out), f"{out} exists")
    files, one, pins, dC = sixteen(folder, product_sha)
    new16 = np.array(json.loads(files[PRODUCT + "fd_data_product_vf.json"])["matrices"][fv.REPORTED_F])
    more, two, pins2 = projection(folder, controls_sha, pins[BLOCK + "vf_block.npz"], dC, new16)
    files.update(more)
    files["without-scaling.json"] = text({"schema": "v2-without-scaling/1", "status": pj.STATUS, "what": WHAT, "rule_sha256": RULE, "made_from_sha256": {**pins, **pins2},
                               "checks": {"sixteen cells, largest difference over the largest variance": one, "other binnings, largest difference relative to the variance": two,
                                          "limits": [TOL, TOL_BINS]},
                               "outputs_sha256": {n: sha(v) for n, v in files.items()}, "code_sha256": {Path(__file__).name: sha(Path(__file__).read_bytes()), **pj.code_digests()}})
    tmp = Path(tempfile.mkdtemp(prefix=".v2-without-", dir=out.parent))
    try:
        for n, raw in files.items():
            (tmp / n).parent.mkdir(parents=True, exist_ok=True)
            va.write_new(tmp / n, raw)
        tmp.chmod(0o755)
        tmp.rename(out)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return {n: sha(v) for n, v in files.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--product-sha256", required=True)
    ap.add_argument("--controls-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    for n, s in make(a.folder, a.product_sha256, a.controls_sha256, a.out).items():
        print(s, n)
    print("pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
