#!/usr/bin/env python3
"""EAVAIL139 binding 2, the C-EXACT DIAGNOSTIC (read-only; the director, 2026-12-10, after prod 62979872's DIFFER on
Muon_Energy_MINOS_0 and _1): WHICH of the 7-tuple columns differ between a lateral omnifile and the CV omnifile, in
which tree, by how much and on how many rows.

It reads through eavail139_cexact.py's OWN reader, imported unchanged from beside this file: open_noatime
(O_RDONLY|O_NOATIME|O_NOFOLLOW, no fallback), lstat_rec before and after (a changed mtime, size, ino or dev refuses; a
moved atime is reported), the CV's sha256 pin, read_tree_tuples (the same branch, shape and dtype refusals) and
canonical_rows (-0.0 -> +0.0, one canonical NaN). It re-derives C-EXACT's own multiset digest of each tree, so the
report shows it reproduces the prod receipts' digests before it says anything new.

Per lateral, per tree, per column of the 7-tuple, two comparisons:
- MULTISET (order-free; C-EXACT's own notion, one column at a time): the column's sorted values against the CV's; the
  count of sorted positions that differ, and max |delta| over them. A column whose multiset is equal is not the cause.
- POSITIONAL (row i of the lateral against row i of the CV, both in file order): the count of differing rows, max
  |delta|, max relative |delta|, delta quantiles, and the first EXAMPLES differing rows with both values. Positional
  diffs mean something only if the rows are aligned: the report states, per tree, how many rows are positionally
  equal in every column OTHER than the differing ones (row_alignment), so a reader can tell.
For w_truth, the lateral/CV ratio's quantiles over the differing rows (CV value non-zero) are added.
Per tree, digest_equal says whether C-EXACT's TUPLE multiset digests agree. Column multisets can all be equal while the
tuples differ (values exchanged between rows within one column): the positional comparison and digest_equal show that
case; columns_multiset_differ alone does not (Copilot read, 2026-12-11, MINOR 1).
The report is strict JSON (Copilot read, 2026-12-11, MINOR 2): a non-finite number (a NaN row against a finite one) is
written as the string "nan", "inf" or "-inf", never as a bare NaN.

Nothing is written but the report (O_EXCL, never over an existing file). No other file is opened for writing.

Usage: eavail139_cexact_diag.py --cv CV.root --cv-sha256 HEX --lateral L1.root [--lateral L2.root ...] --out R.json
stdout: ONE JSON object (out, atime_changed, seconds; on a refusal, refused and atime_changed), as binding 2's driver
reads a tool step's stdout; progress lines go to stderr. Exit 0 = the report written; 2 = refused (usage, a pin, a changed file, an existing report, a reader refusal).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eavail139_cexact as cx  # noqa: E402  (C-EXACT's own reader, unchanged)

SCHEMA = "eavail139-cexact-diag/1"
EXAMPLES = 5
QUANTILES = (0.0, 0.001, 0.01, 0.1, 0.5, 0.9, 0.99, 0.999, 1.0)


def read_file(path, want_sha=None) -> dict:
    """{tree: canonical float64 matrix (rows x 7)} through cexact's reader, with its read record appended to
    cx.READS exactly as cexact.digest_file appends it."""
    import uproot
    before = cx.lstat_rec(path)
    with cx.open_noatime(path) as fh:
        sha = cx.sha256_fh(fh) if want_sha else None
        if want_sha and sha != want_sha:
            raise cx.Refused(f"{path}: sha256 {sha} != pinned {want_sha}")
        fh.seek(0)
        f = uproot.open(fh, object_cache=None, array_cache=None)
        out = {tree: cx.canonical_rows(cx.read_tree_tuples(f, tree)) for tree in cx.TREES}
    after = cx.lstat_rec(path)
    bad = [k for k in cx.GUARDED if before[k] != after[k]]
    if bad:
        raise cx.Refused(f"{path}: {bad} changed during the read")
    cx.READS.append({"path": str(path), "opener": "O_NOATIME fileobj + uproot (cexact's reader)", "before": before,
                     "after": after, "atime_changed": before["atime_ns"] != after["atime_ns"], "sha256": sha})
    return out


def num(x) -> float | str:
    """A JSON-safe float: a non-finite value becomes the string 'nan', 'inf' or '-inf'."""
    x = float(x)
    return x if np.isfinite(x) else ("nan" if np.isnan(x) else ("inf" if x > 0 else "-inf"))


def same(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Element-wise equality with the canonical NaN equal to itself."""
    return (a == b) | (np.isnan(a) & np.isnan(b))


def quantiles(x: np.ndarray) -> dict | None:
    x = x[np.isfinite(x)]
    if not x.size:
        return None
    return {str(q): num(v) for q, v in zip(QUANTILES, np.quantile(x, QUANTILES))}


def finite_max(x: np.ndarray) -> float | str:
    """max over the finite values; 'nan' when there is none (every difference is a NaN against a number)."""
    x = x[np.isfinite(x)]
    return num(x.max()) if x.size else "nan"


def column_report(name: str, cv: np.ndarray, lat: np.ndarray) -> dict:
    scv, slat = np.sort(cv), np.sort(lat)               # NaN sorts last in both
    ms = ~same(scv, slat)
    eq = same(cv, lat)
    idx = np.flatnonzero(~eq)
    d = lat[idx] - cv[idx]
    rep = {"multiset_equal": not ms.any(), "multiset_positions_differ": int(ms.sum()),
           "multiset_max_abs_delta": finite_max(np.abs(slat[ms] - scv[ms])) if ms.any() else 0.0,
           "positional_rows_differ": int(idx.size),
           "positional_rows_nan_against_a_number": int((np.isnan(cv[idx]) != np.isnan(lat[idx])).sum()),
           "positional_max_abs_delta": finite_max(np.abs(d)) if idx.size else 0.0,
           "positional_max_rel_delta": (finite_max(np.abs(d) / np.maximum(np.abs(cv[idx]), 1e-300))
                                        if idx.size else 0.0),
           "positional_delta_quantiles": quantiles(d) if idx.size else None,
           "nan_rows": {"cv": int(np.isnan(cv).sum()), "lateral": int(np.isnan(lat).sum())},
           "examples": [{"row": int(i), "cv": num(cv[i]), "lateral": num(lat[i])} for i in idx[:EXAMPLES]]}
    if name == "w_truth" and idx.size:
        nz = idx[cv[idx] != 0]
        rep["ratio_lateral_over_cv_quantiles"] = quantiles(lat[nz] / cv[nz]) if nz.size else None
    return rep


def tree_report(cv: np.ndarray, lat: np.ndarray) -> dict:
    if cv.shape != lat.shape:
        return {"rows": {"cv": int(cv.shape[0]), "lateral": int(lat.shape[0])}, "shape_differs": True}
    cols = {name: column_report(name, cv[:, j], lat[:, j]) for j, name in enumerate(cx.TUPLE)}
    differing = [n for n, r in cols.items() if r["positional_rows_differ"]]
    others = [j for j, n in enumerate(cx.TUPLE) if n not in differing]
    row_eq = np.ones(cv.shape[0], bool)
    for j in others:
        row_eq &= same(cv[:, j], lat[:, j])
    any_diff = np.zeros(cv.shape[0], bool)
    for j, n in enumerate(cx.TUPLE):
        if n in differing:
            any_diff |= ~same(cv[:, j], lat[:, j])
    dig = {"cv": cx.multiset_digest(cv), "lateral": cx.multiset_digest(lat)}
    return {"rows": int(cv.shape[0]), "shape_differs": False,
            "digest": dig, "digest_equal": dig["cv"] == dig["lateral"],
            "columns_multiset_differ": [n for n, r in cols.items() if not r["multiset_equal"]],
            "columns_positional_differ": differing,
            "rows_differing_in_any_column": int(any_diff.sum()),
            "row_alignment": {"columns_compared": [cx.TUPLE[j] for j in others],
                              "rows_equal_in_all_of_them": int(row_eq.sum())},
            "columns": cols}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cv", required=True)
    ap.add_argument("--cv-sha256", required=True)
    ap.add_argument("--lateral", required=True, action="append")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cx.READS.clear()
    t0 = time.time()
    try:
        if os.path.lexists(a.out):
            raise cx.Refused(f"the report {a.out} exists")
        if not (len(a.cv_sha256) == 64 and all(c in "0123456789abcdef" for c in a.cv_sha256)):
            raise cx.Refused("--cv-sha256 is not 64 lowercase hex")
        if len(set(a.lateral)) != len(a.lateral) or a.cv in a.lateral:
            raise cx.Refused("a lateral is repeated or is the CV")
        cv = read_file(a.cv, want_sha=a.cv_sha256)
        within_cv = {"trees_positionally_identical": bool(cv[cx.TREES[0]].shape == cv[cx.TREES[1]].shape and
                                                          same(cv[cx.TREES[0]], cv[cx.TREES[1]]).all())}
        laterals = {}
        for path in a.lateral:
            t1 = time.time()
            lat = read_file(path)
            laterals[path] = {tree: tree_report(cv[tree], lat[tree]) for tree in cx.TREES}
            laterals[path]["seconds"] = round(time.time() - t1, 1)
            del lat
            print(json.dumps({"lateral": path, **{t: {"digest": laterals[path][t].get("digest", {}).get("lateral"),
                                                      "multiset_differ": laterals[path][t].get("columns_multiset_differ"),
                                                      "positional_differ": laterals[path][t].get("columns_positional_differ")}
                                                   for t in cx.TREES}}), file=sys.stderr, flush=True)
    except (cx.Refused, OSError) as e:
        print(json.dumps({"refused": str(e), "atime_changed": [r["path"] for r in cx.READS if r["atime_changed"]]}))
        return 2
    here = Path(__file__).resolve().parent
    body = {"schema": SCHEMA, "mode": "cexact-diagnostic", "tuple": list(cx.TUPLE), "trees": list(cx.TREES),
            "cv": a.cv, "cv_sha256": a.cv_sha256, "cv_digest": {t: cx.multiset_digest(cv[t]) for t in cx.TREES},
            "cv_within": within_cv, "laterals": laterals, "reads": cx.READS,
            "atime_changed": [r["path"] for r in cx.READS if r["atime_changed"]],
            "code_sha256": hashlib.sha256((here / Path(__file__).name).read_bytes()).hexdigest(),
            "reader_sha256": hashlib.sha256((here / "eavail139_cexact.py").read_bytes()).hexdigest(),
            "seconds": round(time.time() - t0, 1)}
    data = json.dumps(body, indent=1, sort_keys=True, allow_nan=False) + "\n"
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as fo:
        fo.write(data)
    print(json.dumps({"out": a.out, "atime_changed": body["atime_changed"], "seconds": body["seconds"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
