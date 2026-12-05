#!/usr/bin/env python3
"""EAVAIL139 binding 2, C-EXACT for the laterals (V1 declaration r4 section 4, "each endpoint's multiset equals the CV
omnifile's"): the 7-tuple multiset of mc_signal_reco and of mc_truth_denom in a lateral omnifile must equal the CV
omnifile's, tree by tree.

The 7-tuple is (MC, MC_pz, MC_eavail, MC_q3, MC_W, MC_npip, w_truth). The match is TUPLE IDENTITY: the binding fixes,
before any run, that these truth trees carry no event key (mc_run, mc_subrun, mc_nthEvtInFile). A tree that does
carry one refuses, since the binding assumed otherwise.

The multiset digest: the rows as float64, -0.0 made +0.0 and every NaN made one canonical NaN, are lexsorted
(column 0 first) and the sorted matrix's little-endian bytes are hashed with sha256, with the row count. Two trees
have equal multisets if and only if their digests are equal (up to sha256 collision).

Reads: each file is opened O_RDONLY|O_NOATIME|O_NOFOLLOW (no fallback) and handed to uproot as a file object; lstat
before and after. A moved atime is reported in atime_changed (the driver STOPs on it); a changed mtime, size, ino or
dev refuses.

Usage: eavail139_cexact.py --lateral L.root --cv CV.root --cv-sha256 HEX --out RECEIPT.json
stdout: one JSON object with atime_changed, verdict and the digests. Exit 0 = EQUAL, 3 = DIFFER, 2 = refused (usage,
a missing branch, an empty tree, an event-key branch, a pin, an existing receipt).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat as stat_mod
import sys
import time

import numpy as np

SCHEMA = "eavail139-cexact/1"
TUPLE = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "MC_npip", "w_truth")
TREES = ("mc_signal_reco", "mc_truth_denom")
EVENT_KEY = ("mc_run", "mc_subrun", "mc_nthEvtInFile")
GUARDED = ("mtime_ns", "size", "ino", "dev")
READS = []


class Refused(Exception):
    pass


def lstat_rec(path) -> dict:
    st = os.lstat(path)
    if not stat_mod.S_ISREG(st.st_mode):
        raise Refused(f"{path}: not a regular file")
    return {"atime_ns": st.st_atime_ns, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
            "size": st.st_size, "ino": st.st_ino, "dev": st.st_dev}


def open_noatime(path):
    na = getattr(os, "O_NOATIME", None)
    if na is None:
        raise Refused("O_NOATIME is not available on this platform; no fallback")
    fd = os.open(path, os.O_RDONLY | na | os.O_NOFOLLOW)
    return os.fdopen(fd, "rb")


def sha256_fh(fh) -> str:
    h = hashlib.sha256()
    for b in iter(lambda: fh.read(1 << 24), b""):
        h.update(b)
    return h.hexdigest()


def canonical_rows(cols) -> np.ndarray:
    """Stack the tuple columns as float64 rows; -0.0 -> +0.0, every NaN -> the one canonical NaN."""
    m = np.column_stack([np.asarray(c, np.float64) for c in cols])
    m = m + 0.0                                    # -0.0 + 0.0 == +0.0
    m[np.isnan(m)] = np.float64("nan")
    return m


def multiset_digest(m: np.ndarray) -> dict:
    if m.ndim != 2 or m.shape[1] != len(TUPLE):
        raise Refused(f"tuple matrix has shape {m.shape}")
    if m.shape[0] == 0:
        raise Refused("an empty tree")
    # lexsort keys: last key is primary, so pass columns reversed; NaN sorts last and consistently (canonical NaN)
    order = np.lexsort(tuple(m[:, j] for j in reversed(range(m.shape[1]))))
    s = np.ascontiguousarray(m[order]).astype("<f8")
    h = hashlib.sha256()
    h.update(str(m.shape[0]).encode() + b"\n")
    h.update(s.tobytes())
    return {"rows": int(m.shape[0]), "sha256": h.hexdigest()}


def read_tree_tuples(f, tree):
    if tree not in f:
        raise Refused(f"no tree {tree}")
    t = f[tree]
    have = set(t.keys())
    keys = [k for k in EVENT_KEY if k in have]
    if keys:
        raise Refused(f"{tree} carries event-key branches {keys}; the binding fixed tuple identity")
    miss = [b for b in TUPLE if b not in have]
    if miss:
        raise Refused(f"{tree} lacks {miss}")
    a = t.arrays(list(TUPLE), library="np")
    n = int(t.num_entries)
    cols = []
    for b in TUPLE:
        x = np.asarray(a[b])
        # M9 (read b2-r1): one scalar per entry, and a lossless float64 cast
        if x.ndim != 1 or x.shape[0] != n:
            raise Refused(f"{tree}.{b} has shape {x.shape}, not ({n},): not one scalar per entry")
        # M9 (read b2-r2): the range is taken in the column's own dtype and compared as Python ints, so uint64 values
        # near 2**64 never wrap through an int64 cast (and int64's minimum has no abs overflow)
        if x.dtype.kind in "iu" and x.size and (int(x.max()) >= 2**53 or int(x.min()) <= -(2**53)):
            raise Refused(f"{tree}.{b}: an integer at or beyond 2**53 in magnitude would not survive the float64 cast")
        if x.dtype.kind not in "iufb":
            raise Refused(f"{tree}.{b} has dtype {x.dtype}, not a numeric scalar")
        cols.append(x)
    return cols


def digest_file(path, want_sha=None) -> dict:
    import uproot
    before = lstat_rec(path)
    with open_noatime(path) as fh:
        sha = sha256_fh(fh) if want_sha else None
        if want_sha and sha != want_sha:
            raise Refused(f"{path}: sha256 {sha} != pinned {want_sha}")
        fh.seek(0)
        f = uproot.open(fh, object_cache=None, array_cache=None)
        out = {tree: multiset_digest(canonical_rows(read_tree_tuples(f, tree))) for tree in TREES}
    after = lstat_rec(path)
    bad = [k for k in GUARDED if before[k] != after[k]]
    if bad:
        raise Refused(f"{path}: {bad} changed during the read")
    READS.append({"path": str(path), "opener": "O_NOATIME fileobj + uproot", "before": before, "after": after,
                  "atime_changed": before["atime_ns"] != after["atime_ns"], "sha256": sha})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lateral", required=True)
    ap.add_argument("--cv", required=True)
    ap.add_argument("--cv-sha256", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    READS.clear()
    t0 = time.time()
    try:
        if os.path.lexists(a.out):
            raise Refused(f"the receipt {a.out} exists")
        if not (len(a.cv_sha256) == 64 and all(c in "0123456789abcdef" for c in a.cv_sha256)):
            raise Refused("--cv-sha256 is not 64 lowercase hex")
        cv = digest_file(a.cv, want_sha=a.cv_sha256)
        lat = digest_file(a.lateral)
    except (Refused, OSError) as e:
        print(json.dumps({"refused": str(e), "atime_changed": [r["path"] for r in READS if r["atime_changed"]]}))
        return 2
    equal = all(cv[t] == lat[t] for t in TREES)
    body = {"schema": SCHEMA, "mode": "cexact", "identity": "tuple identity", "tuple": list(TUPLE),
            "lateral": a.lateral, "cv": a.cv, "cv_sha256": a.cv_sha256, "cv_digest": cv, "lateral_digest": lat,
            "verdict": "EQUAL" if equal else "DIFFER", "reads": READS,
            "atime_changed": [r["path"] for r in READS if r["atime_changed"]],
            "code_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
            "seconds": round(time.time() - t0, 1)}
    data = json.dumps(body, indent=1, sort_keys=True) + "\n"
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as fo:
        fo.write(data)
    print(json.dumps({"verdict": body["verdict"], "out": a.out, "atime_changed": body["atime_changed"],
                      "cv_digest": cv, "lateral_digest": lat}))
    return 0 if equal else 3


if __name__ == "__main__":
    sys.exit(main())
