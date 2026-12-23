"""KI-113 exact rebuild: shared machinery (ibu-chi, 2026-12-12).

Identity (second read reads/read-sa-1 item 3, exact on common support): a replica's fine-cell product with the
central completeness is   y_fixed = y_produced * c_b / c   where
    c   = hist(MCgen[pass_truth], w_truth) / denom_nd                (s5c_unfold.py:136-143)
    c_b = hist(MCgen[pass_truth], w_truth * pm_b) / denom_nd,   pm_b = default_rng(b + 10_000_000).poisson(1.0, N)
over the experiment's MC rows (N = all rows for a data/no-split experiment). Cells with denom_nd <= 0 or c == 0 keep
the produced value (both extractions mask them); a cell with c_b == 0 < c must have y == 0 (no weighted rows), and
any violation is REFUSED rather than patched.

Only experiments whose MC rows are the whole input are supported: s5p-numerics/1 with construction "data", and
s5n/s5c bootstraps whose meta shows no split. Anything else is refused.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


class Refused(Exception):
    pass


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 24), b""):
            h.update(blk)
    return h.hexdigest()


def index_unique(root, pattern: str = "*.npz") -> dict:
    """Files under root matching pattern, by basename. A basename seen twice (e.g. a fetch's cross-check copies) is
    refused, naming both paths, so which copy fed a result is never an unrecorded choice (note-exec, 2026-12-21, at
    ibu-chi's gate)."""
    found: dict = {}
    for q in sorted(Path(root).rglob(pattern)):
        if q.name in found:
            raise Refused(f"{q.name} occurs twice: {found[q.name]} and {q}")
        found[q.name] = q
    return found


class Input:
    """One input npz: per-row fine-cell index of pass_truth rows, central c."""

    def __init__(self, path, expect_sha256: str):
        got = sha256(path)
        if got != expect_sha256:
            raise Refused(f"input {path}: sha256 {got} is not {expect_sha256}")
        self.sha = got
        d = np.load(path, allow_pickle=True)
        self.edges = [np.asarray(d[f"edges_{i}"], float) for i in range(int(d["nedges"]))]
        self.shape = tuple(len(e) - 1 for e in self.edges)
        self.ncell = int(np.prod(self.shape))
        wt = np.asarray(d["w_truth"], float)
        self.N = wt.shape[0]
        pt = np.asarray(d["pass_truth"]).astype(bool)
        mc = d["MCgen"]
        samp = np.column_stack([mc[pt, i] for i in range(mc.shape[1])])
        ok = np.ones(samp.shape[0], bool)
        parts = []
        for k, e in enumerate(self.edges):
            j = np.searchsorted(e, samp[:, k], side="right") - 1
            j[samp[:, k] == e[-1]] = len(e) - 2
            ok &= (j >= 0) & (j < len(e) - 1)
            parts.append(j)
        self.rows = np.flatnonzero(pt)[ok]                    # input-row index of each binned row
        self.cell = np.ravel_multi_index([p[ok] for p in parts], self.shape)
        self.w = wt[self.rows]
        self.dn = np.asarray(d["denom_nd"], float).ravel()
        if self.dn.size != self.ncell:
            raise Refused("denom_nd does not match the grid")
        ofin = np.bincount(self.cell, weights=self.w, minlength=self.ncell)
        ref, _ = np.histogramdd(samp, bins=self.edges, weights=wt[pt])
        if not np.allclose(ofin, ref.ravel(), rtol=1e-12, atol=0):
            raise Refused("bincount cell index disagrees with histogramdd")
        self.nz = self.dn > 0
        self.c = np.zeros(self.ncell)
        self.c[self.nz] = ofin[self.nz] / self.dn[self.nz]
        self.valid = self.nz & (self.c > 0)

    def ratio(self, b: int) -> np.ndarray:
        pm = np.random.default_rng(b + 10_000_000).poisson(1.0, self.N).astype(float)
        num = np.bincount(self.cell, weights=self.w * pm[self.rows], minlength=self.ncell)
        cb = np.zeros(self.ncell)
        cb[self.nz] = num[self.nz] / self.dn[self.nz]
        r = np.ones(self.ncell)
        r[self.valid] = cb[self.valid] / self.c[self.valid]
        return r


def product_meta(path) -> dict:
    z = np.load(path, allow_pickle=True)
    return json.loads(str(z["meta"]))


def check_full_row_bootstrap(meta: dict, path, inp: Input) -> int:
    """The replica's bootstrap seed, after refusing any experiment that is not the whole input."""
    b = meta.get("bootstrap_seed")
    if b in (None, "None"):
        raise Refused(f"{path}: not a bootstrap replica")
    if str(meta.get("input_npz_sha256")) != inp.sha:
        raise Refused(f"{path}: made on input {meta.get('input_npz_sha256')}, not {inp.sha}")
    schema = meta.get("schema")
    if schema == "s5p-numerics/1":
        if meta.get("construction") != "data":
            raise Refused(f"{path}: s5p construction {meta.get('construction')!r} is not data")
    elif schema == "s5n-unfold/1":
        # s5n_pseudo --data --bootstrap-seeds: bootstrap_replica(build_data(inputs, bkg), b); build_data keeps the
        # full MC rows in input order, so the replica's pm_b is the one Input.ratio draws
        if (meta.get("data") is not True or any(meta.get(k) not in (None, "None")
                                                for k in ("pseudo_seed", "split_key", "permute_seed", "truth"))):
            raise Refused(f"{path}: s5n-unfold/1 is not a whole-input --data bootstrap")
    elif schema == "s5c-pseudo-boot/1":
        if meta.get("split_key") not in (None, "None"):
            raise Refused(f"{path}: s5c bootstrap on a split experiment (split_key {meta.get('split_key')})")
    else:
        if meta.get("construction") != "data" or meta.get("split_key") not in (None, "None"):
            raise Refused(f"{path}: schema {schema!r} construction {meta.get('construction')!r} "
                          f"split {meta.get('split_key')!r}: not a whole-input data experiment")
    return int(b)


def fixed_product(path, inp: Input) -> tuple[np.ndarray, dict]:
    meta = product_meta(path)
    b = check_full_row_bootstrap(meta, path, inp)
    y = np.asarray(np.load(path, allow_pickle=True)["xsec_flat"], float)
    if y.size != inp.ncell:
        raise Refused(f"{path}: xsec_flat has {y.size} cells, not {inp.ncell}")
    r = inp.ratio(b)
    zero_cb = inp.valid & (r == 0)
    if np.any(y[zero_cb] != 0):
        raise Refused(f"{path}: {int(np.count_nonzero(y[zero_cb]))} cells have c_b = 0 but a nonzero product")
    return y * r, {"bootstrap_seed": b, "cells_cb_zero": int(zero_cb.sum()),
                   "max_abs_ratio_minus_1": float(np.abs(r[inp.valid] - 1).max())}


def write_like(src, dst, xsec_flat: np.ndarray) -> None:
    """A copy of product src with xsec_flat replaced (every other member byte-identical)."""
    z = np.load(src, allow_pickle=True)
    out = {k: z[k] for k in z.files}
    if out["xsec_flat"].shape != xsec_flat.shape:
        raise Refused("shape changed")
    out["xsec_flat"] = xsec_flat.astype(out["xsec_flat"].dtype)
    np.savez_compressed(dst, **out)
