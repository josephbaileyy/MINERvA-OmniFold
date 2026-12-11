#!/usr/bin/env python3
"""EAVAIL139 binding 2, the RELEASE check of one WITHHELD Muon_Energy_MINOS band (read-only; the director, 2026-12-11,
EAVAIL139-BINDING-2.md 10.11). It measures what the C-EXACT erratum needs before the band's v2 product is released.

It reads through eavail139_cexact.py's OWN reader, imported unchanged from beside this file, as the diagnostic did:
open_noatime, lstat_rec before and after (a changed mtime, size, ino or dev refuses), the CV's sha256 pin,
read_tree_tuples and canonical_rows. Then, in this order:

1. REPRODUCTION GATE (before any count). Each tree's C-EXACT multiset digest and row count, for the CV and for the
   lateral, must equal the pinned values (--expect-digest, all four required: the diag's and production's digests).
2. ROW ALIGNMENT, per tree. The lateral and the CV have the same shape, and the six columns other than w_truth are
   positionally equal on every row (the canonical NaN equal to itself). A per-row ratio means something only then:
   a misaligned tree's report holds its alignment and no weight count or ratio (read r1).
3. COUNTS, per tree, for w_truth of the lateral AND of the CV: rows, finite, positive (finite and > 0), zero,
   negative, NaN, +inf, -inf.
4. THE PER-ROW RATIO, per tree: lateral w_truth / CV w_truth on EVERY row, computed directly (finite positive operands
   can still overflow on division). Counted: finite, inside [0.90, 1.10] (BOUNDS, inclusive), outside, non-finite;
   the minimum and maximum over the finite ratios, and over the rows where the two differ. The latter, rounded to 5
   decimals, must equal --expect-extremes (the diag's committed q0.0 and q1.0).
5. THE PRODUCT, only once the reproduction gate holds (read r1: nothing is read or counted before it): the v2 npz
   is read with the same O_NOATIME opener, hashed against --npz-sha256, and its w_truth array, which must have a real
   numeric dtype (a complex, bool or object array refuses), counted as in 3. When the gate fails, npz_w_truth is null.

PASS when 1 and 2 hold and, in both trees, every w_truth of the lateral and of the CV is finite and positive, every
ratio is finite and inside BOUNDS, and the extremes reproduce; and when the npz's w_truth is all finite and positive.
Anything else is FAIL. The report is strict JSON (non-finite numbers are the strings "nan", "inf", "-inf").

Nothing is written but the report (O_EXCL|O_NOFOLLOW, never over an existing file).

Usage: eavail139_release_ratio.py --cv CV.root --cv-sha256 HEX --lateral L.root --npz V2.npz --npz-sha256 HEX
         --expect-digest TREE ROLE SHA ROWS (x4: both trees, roles cv and lateral) --expect-extremes MIN MAX --out R.json
stdout: ONE JSON object (out, verdict, atime_changed, seconds; on a refusal, refused and atime_changed), as binding 2's
driver reads a tool step's stdout; progress lines go to stderr.
Exit 0 = PASS (report written); 3 = FAIL (report written); 2 = refused (usage, a pin, a changed file, an existing
report, a reader refusal; no report).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eavail139_cexact as cx  # noqa: E402  (C-EXACT's own reader, unchanged)

SCHEMA = "eavail139-release-ratio/1"
BOUNDS = (0.90, 1.10)
ROLES = ("cv", "lateral")
W = cx.TUPLE.index("w_truth")
HEX64 = re.compile(r"[0-9a-f]{64}")
FIVE = re.compile(r"[0-9]+\.[0-9]{5}")


def read_file(path, want_sha=None) -> dict:
    """{tree: canonical float64 matrix (rows x 7)}, exactly as eavail139_cexact_diag.read_file reads it."""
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


def read_npz_w(path, want_sha) -> np.ndarray:
    """The product's w_truth, read from the bytes that were hashed (one O_NOATIME open)."""
    before = cx.lstat_rec(path)
    with cx.open_noatime(path) as fh:
        sha = cx.sha256_fh(fh)
        if sha != want_sha:
            raise cx.Refused(f"{path}: sha256 {sha} != pinned {want_sha}")
        fh.seek(0)
        data = fh.read()
    if hashlib.sha256(data).hexdigest() != want_sha:
        raise cx.Refused(f"{path}: the bytes read for the arrays are not the hashed bytes")
    with np.load(io.BytesIO(data), allow_pickle=False) as z:
        if "w_truth" not in z.files:
            raise cx.Refused(f"{path}: no w_truth array")
        raw = z["w_truth"]
        if raw.dtype.kind not in "fiu":               # read r1 (MINOR): a complex/bool/object array is not a weight
            raise cx.Refused(f"{path}: w_truth dtype {raw.dtype} is not real numeric")
        w = np.asarray(raw, dtype=np.float64).ravel()
    after = cx.lstat_rec(path)
    bad = [k for k in cx.GUARDED if before[k] != after[k]]
    if bad:
        raise cx.Refused(f"{path}: {bad} changed during the read")
    cx.READS.append({"path": str(path), "opener": "O_NOATIME fileobj, whole-file read, numpy.load", "before": before,
                     "after": after, "atime_changed": before["atime_ns"] != after["atime_ns"], "sha256": sha})
    return w


def num(x) -> float | str:
    x = float(x)
    return x if np.isfinite(x) else ("nan" if np.isnan(x) else ("inf" if x > 0 else "-inf"))


def same(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a == b) | (np.isnan(a) & np.isnan(b))


def counts(w: np.ndarray) -> dict:
    fin = np.isfinite(w)
    return {"rows": int(w.size), "finite": int(fin.sum()), "positive": int((fin & (w > 0)).sum()),
            "zero": int((w == 0).sum()), "negative": int((fin & (w < 0)).sum()), "nan": int(np.isnan(w).sum()),
            "posinf": int(np.isposinf(w).sum()), "neginf": int(np.isneginf(w).sum())}


def all_finite_positive(c: dict) -> bool:
    return c["rows"] > 0 and c["positive"] == c["rows"]


def extremes(x: np.ndarray) -> dict:
    x = x[np.isfinite(x)]
    return {"n": int(x.size), "min": num(x.min()) if x.size else None, "max": num(x.max()) if x.size else None}


def tree_report(cv: np.ndarray, lat: np.ndarray) -> dict:
    rep = {"shape": {"cv": list(cv.shape), "lateral": list(lat.shape)}}
    if cv.shape != lat.shape:
        rep.update({"aligned": False, "why": "the shapes differ"})
        return rep
    others = [j for j in range(len(cx.TUPLE)) if j != W]
    row_eq = np.ones(cv.shape[0], bool)
    for j in others:
        row_eq &= same(cv[:, j], lat[:, j])
    rep["alignment"] = {"columns_compared": [cx.TUPLE[j] for j in others],
                        "rows_equal_in_all_of_them": int(row_eq.sum())}
    rep["aligned"] = bool(row_eq.all())
    if not rep["aligned"]:                            # read r1 (BLOCKER): no weight count or ratio on misaligned rows
        return rep
    wc, wl = cv[:, W], lat[:, W]
    rep["w_truth"] = {"cv": counts(wc), "lateral": counts(wl)}
    with np.errstate(all="ignore"):
        r = wl / wc
    fin = np.isfinite(r)
    inb = fin & (r >= BOUNDS[0]) & (r <= BOUNDS[1])
    diff = ~same(wc, wl)
    rep["ratio"] = {"rows": int(r.size), "finite": int(fin.sum()), "non_finite": int((~fin).sum()),
                    "inside_bounds": int(inb.sum()), "outside_bounds": int((fin & ~inb).sum()),
                    "bounds": list(BOUNDS), "all_rows": extremes(r), "rows_differing": int(diff.sum()),
                    "differing_rows": extremes(r[diff])}
    return rep


def rounded(x) -> str | None:
    return None if not isinstance(x, float) else f"{x:.5f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    ap.add_argument("--cv", required=True)
    ap.add_argument("--cv-sha256", required=True)
    ap.add_argument("--lateral", required=True)
    ap.add_argument("--npz", required=True)
    ap.add_argument("--npz-sha256", required=True)
    ap.add_argument("--expect-digest", nargs=4, action="append", required=True, metavar=("TREE", "ROLE", "SHA", "ROWS"))
    ap.add_argument("--expect-extremes", nargs=2, required=True, metavar=("MIN", "MAX"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cx.READS.clear()
    t0 = time.time()
    try:
        if os.path.lexists(a.out):
            raise cx.Refused(f"the report {a.out} exists")
        for name, v in (("--cv-sha256", a.cv_sha256), ("--npz-sha256", a.npz_sha256)):
            if not HEX64.fullmatch(v):
                raise cx.Refused(f"{name} is not 64 lowercase hex")
        if len({a.cv, a.lateral, a.npz}) != 3:
            raise cx.Refused("--cv, --lateral and --npz are not three different paths")
        want = {}
        for tree, role, sha, rows in a.expect_digest:
            if tree not in cx.TREES or role not in ROLES or not HEX64.fullmatch(sha) or not rows.isdigit() \
                    or (tree, role) in want:
                raise cx.Refused(f"--expect-digest {tree} {role} {sha} {rows} is not a new (tree, role, sha, rows)")
            want[(tree, role)] = {"rows": int(rows), "sha256": sha}
        if len(want) != len(cx.TREES) * len(ROLES):
            raise cx.Refused("--expect-digest must name both trees for both roles")
        if not all(FIVE.fullmatch(x) for x in a.expect_extremes):
            raise cx.Refused("--expect-extremes needs two numbers with exactly 5 decimals")
        cv = read_file(a.cv, want_sha=a.cv_sha256)
        lat = read_file(a.lateral)
        print(json.dumps({"read": [a.cv, a.lateral], "seconds": round(time.time() - t0, 1)}), file=sys.stderr,
              flush=True)
    except (cx.Refused, OSError, ValueError) as e:
        print(json.dumps({"refused": str(e), "atime_changed": [r["path"] for r in cx.READS if r["atime_changed"]]}))
        return 2
    fails = []
    digests = {}
    for tree in cx.TREES:
        for role, m in (("cv", cv[tree]), ("lateral", lat[tree])):
            got = cx.multiset_digest(m)
            digests[f"{tree}:{role}"] = got
            if got != want[(tree, role)]:
                fails.append(f"reproduction: {tree} {role} digest {got} is not the pinned {want[(tree, role)]}")
    trees = {}
    if not fails:                                         # no count is reported before the gate holds
        for tree in cx.TREES:
            rep = tree_report(cv[tree], lat[tree])
            trees[tree] = rep
            if not rep["aligned"]:
                fails.append(f"{tree}: rows are not aligned ({rep.get('why') or rep['alignment']})")
                continue
            for role in ROLES:
                if not all_finite_positive(rep["w_truth"][role]):
                    fails.append(f"{tree}: {role} w_truth is not finite and positive on every row: "
                                 f"{rep['w_truth'][role]}")
            ra = rep["ratio"]
            if ra["finite"] != ra["rows"] or ra["inside_bounds"] != ra["rows"]:
                fails.append(f"{tree}: ratio finite {ra['finite']}, inside {BOUNDS} {ra['inside_bounds']}, "
                             f"of {ra['rows']} rows")
            dr = ra["differing_rows"]
            got_ext = [rounded(dr["min"]), rounded(dr["max"])]
            ra["differing_rows_rounded_5"] = got_ext
            if got_ext != list(a.expect_extremes):
                fails.append(f"{tree}: the differing rows' ratio extremes {got_ext} are not the diag's "
                             f"{list(a.expect_extremes)}")
    npz_c = None
    if not any(f.startswith("reproduction:") for f in fails):   # read r1 (BLOCKER): the npz is read and counted
        try:                                                     # only after the reproduction gate holds
            npz_c = counts(read_npz_w(a.npz, a.npz_sha256))
        except (cx.Refused, OSError, ValueError) as e:
            print(json.dumps({"refused": str(e),
                              "atime_changed": [r["path"] for r in cx.READS if r["atime_changed"]]}))
            return 2
        if not all_finite_positive(npz_c):
            fails.append(f"npz: w_truth is not finite and positive on every row: {npz_c}")
    verdict = "PASS" if not fails else "FAIL"
    here = Path(__file__).resolve().parent
    body = {"schema": SCHEMA, "mode": "release-ratio", "verdict": verdict, "fails": fails,
            "tuple": list(cx.TUPLE), "trees_read": list(cx.TREES), "bounds": list(BOUNDS),
            "cv": a.cv, "cv_sha256": a.cv_sha256, "lateral": a.lateral, "npz": a.npz, "npz_sha256": a.npz_sha256,
            "expect_digest": {f"{t}:{r}": v for (t, r), v in sorted(want.items())},
            "expect_extremes": list(a.expect_extremes), "digests": digests,
            "reproduced": not any(f.startswith("reproduction:") for f in fails),
            "trees": trees, "npz_w_truth": npz_c, "reads": cx.READS,
            "atime_changed": [r["path"] for r in cx.READS if r["atime_changed"]],
            "code_sha256": hashlib.sha256((here / Path(__file__).name).read_bytes()).hexdigest(),
            "reader_sha256": hashlib.sha256((here / "eavail139_cexact.py").read_bytes()).hexdigest(),
            "seconds": round(time.time() - t0, 1)}
    data = json.dumps(body, indent=1, sort_keys=True, allow_nan=False) + "\n"
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as fo:
        fo.write(data)
    print(json.dumps({"out": a.out, "verdict": verdict, "atime_changed": body["atime_changed"],
                      "seconds": body["seconds"]}))
    return 0 if verdict == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
