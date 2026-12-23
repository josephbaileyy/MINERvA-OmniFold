#!/usr/bin/env python3
"""Turn the fetched histograms into the union-grid period truths, and judge the completeness (period-truth-union-20261222).

    python3 -I -B build_ptruth.py <s.out> <directory with truth_PA.npz .. truth_ALL.npz> <new output directory>

For PA, PB, PC and ALL: control the fetched fine-grid histogram against the committed fine truth, then write
truth_<P>.union.npz in the ensemble side-file form. Each fine cell keeps its own value; only the split between the two
halves of a cut cell is new. For every input it reports the largest |c - 1|, c = truth weight / truth denominator.
Exit 0: all truths written and every class at or below 1e-3. 1: the truths are written, and the completeness is over the limit or
not complete for some class (named in report.json). 3: a control failed, or anything else went wrong: no output directory.
2: usage. The files are made in a temporary directory beside the output, which takes its name only after every control.

What no control here can see: weight put in the wrong half of a cut cell, because the two halves still add up. The pinned remote
script, and its tests against ensemble_common.union_histogram, cover that.

It prints counts, digests and relative differences, never a cross-section value. CANNOT AUTHORIZE: any projected value.
"""
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parents[6] / "nd-unfolding"
sys.path[:0] = [str(ND), str(ND / "ensemble")]
import ensemble_common as common  # noqa: E402
from xsec_nd import extract_cross_section_nd  # noqa: E402

ROOT = "/pscratch/sd/j/josephrb/"
PERIODS = ("PA", "PB", "PC", "ALL")
CLASSES = tuple(f"period_{p}" for p in PERIODS) + ("detector", "bank", "lateral", "cresp")
RTOL = 1e-12            # two summation orders of the same float64 weights
LIMIT = 1e-3            # V2-PROJ section 4, control 4


class Stop(Exception):
    pass


def need(ok, what):
    if not ok:
        raise Stop(what)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rel(a, b):
    """Largest relative difference; the zero cells must agree exactly."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    need(a.shape == b.shape, f"shapes {a.shape} and {b.shape}")
    nz = b != 0
    need(not np.any(a[~nz]), "a cell is filled on one side only")
    return float(np.max(np.abs(a[nz] / b[nz] - 1))) if nz.any() else 0.0


def read_tar(path):
    """The members that arrived whole. A stop on the far side can cut the stream after the last whole member."""
    got = {}
    try:
        with tarfile.open(path, mode="r|") as t:
            for m in t:
                raw = t.extractfile(m).read() if m.isreg() else b""
                need(m.isreg() and m.name not in got and len(raw) == m.size, f"tar member {m.name!r}")
                got[m.name] = raw
    except (tarfile.ReadError, EOFError) as e:
        print(f"NOTE: the tar ends early: {e}")
    return got


def pins():
    out = {}
    for ln in (HERE / "pins.tsv").read_text().splitlines():
        name, _, digest, path = ln.split("\t")
        out.setdefault(name, []).append((ROOT + path, digest))
    return out


def member(got, meta, name, want):
    raw = got.get(name + ".npz")
    need(raw is not None and name in meta, f"{name}: not in the fetch")
    m = meta[name]
    need(sha(raw) == m["sha256"], f"{name}: the member's bytes are not the ones its record names")
    need(sorted((f["path"], f["sha256"]) for f in m["files"]) == sorted(want), f"{name}: made from other files than the pins")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        a = {k: np.array(z[k]) for k in z.files}
    edges = [a[f"edges_{i}"] for i in range(5)]
    ue = common.union_edges(edges)
    need(np.array_equal(a["union_pt"], ue[0]), f"{name}: union pT edges")
    parent = common.union_to_fine_pt(ue, edges)
    for k in ("sumw", "sumw2", "n"):                       # the two grids hold the same rows
        s = np.zeros(a["fine_" + k].shape)
        np.add.at(s, parent, a["union_" + k])
        r = rel(s, a["fine_" + k])
        need(r <= RTOL if k != "n" else r == 0, f"{name}: union {k} re-sums to the fine one only to {r:.3e}")
    return a, edges, ue, parent


def completeness(a):
    """c over the cells with a truth denominator. Weight in a cell without one has no c, so it counts as over the limit."""
    n, d = a["fine_sumw"], a["denom_nd"]
    need(n.shape == d.shape and np.all(np.isfinite(d)), "truth denominator")
    c = n[d > 0] / d[d > 0]
    lost = int(np.sum((d <= 0) & (n != 0)))
    worst = float(np.max(np.abs(c - 1)))
    return {"max_abs_c_minus_1": worst, "cells": int(c.size), "cells_over_1e-5": int(np.sum(np.abs(c - 1) > 1e-5)),
            "cells_with_weight_and_no_denominator": lost, "limit": LIMIT, "within_limit": bool(worst <= LIMIT and lost == 0)}


def period(p, a, edges, ue, parent, source, truth_raw, tool_sha):
    with np.load(io.BytesIO(truth_raw), allow_pickle=False) as z:
        t = {k: np.array(z[k]) for k in z.files}
    m = json.loads(str(t["meta_json"]))
    need((m.get("schema"), m.get("npz"), m.get("npz_sha256")) == ("s5p-mc-truth-pred/1", *source), f"{p}: the truth is not this npz's")
    need(m.get("code_sha256") == tool_sha, f"{p}: the truth is not by this checkout's s5p_mc_truth_pred.py")
    shape = a["fine_sumw"].shape
    need(tuple(t["shape"]) == shape and all(np.array_equal(t[f"edges_{ax}"], e) for ax, e in zip(("pt", "pz", "eavail", "q3", "W"), edges)),
         f"{p}: the truth's grid")
    xs = t["xsec_flat"].reshape(shape)
    # the tool's own steps, from the fetched histograms: the committed truth must come back
    d = a["denom_nd"]
    comp = np.divide(a["fine_sumw"], d, out=np.zeros(shape), where=d > 0)
    again, _ = extract_cross_section_nd(a["fine_sumw"], comp, a["flux"], float(a["data_pot"]), float(a["n_nucleons"]), edges)
    r = {"rows_equal": bool(np.array_equal(t["nevt_flat"].reshape(shape), a["fine_n"])), "xsec_max_rel": rel(again, xs)}
    need(r["rows_equal"] and r["xsec_max_rel"] <= RTOL, f"{p}: the committed fine truth is not reproduced: {r}")
    # each half of a cut cell gets the cell's value times its share of the cell's weight (ensemble_common.union_histogram)
    vf, vu = common.volume(edges), common.volume(ue)
    need(not np.any((xs != 0) & (a["fine_sumw"] == 0)), f"{p}: a cell has a value and no weight")
    phi = np.divide(xs * vf, a["fine_sumw"], out=np.zeros(shape), where=xs != 0)
    H = a["union_sumw"] * phi[parent] / vu
    meta = {"schema": common.SCHEMA_UNION, "definition": "139", "period": p, "what": "MC truth (Tune v1), s5p_mc_truth_pred.py split at MINERvA's pT edges",
            "product_identity_sha256": common.product_identity_sha256(t, meta_field="meta_json"), "product_sha256": sha(truth_raw),
            "input_npz_sha256": source[1], "fine_edges_sha256": common.edges_sha256(edges), "union_edges_sha256": common.edges_sha256(ue),
            "code_sha256": {"build_ptruth.py": common.sha256_file(Path(__file__).resolve()), "fetch_ptruth.sh": common.sha256_file(HERE / "fetch_ptruth.sh"),
                            "ensemble_common.py": common.sha256_file(ND / "ensemble/ensemble_common.py")}}
    return {**{f"union_edges_{i}": e for i, e in enumerate(ue)}, "union_xsec": H, "meta": np.array(json.dumps(meta, sort_keys=True))}, xs, r


def build(tar, truth_dir, final, out):
    got, want = read_tar(tar), pins()
    need("truths.json" in got, "the fetch ended before its four period members were complete")
    last = json.loads(got.get("result.json", got["truths.json"]))
    need(json.loads(got["truths.json"])["members"] == {k: v for k, v in last["members"].items() if k.startswith("period_")},
         "the two member records differ")
    tool = common.sha256_file(ND / "s5p_mc_truth_pred.py")
    files, rep = {}, {"tar_sha256": sha(tar.read_bytes()), "fetch_failed": last["failed"], "truths": {}, "completeness": {}}
    exposure = {}
    for ln in (HERE / "truths.tsv").read_text().splitlines():
        p, digest, size = ln.split("\t")
        name = f"period_{p}"
        raw = (truth_dir / f"truth_{p}.npz").read_bytes()
        need((sha(raw), len(raw)) == (digest, int(size)), f"truth_{p}.npz is not the committed file")
        a, edges, ue, parent = member(got, last["members"], name, want[name])
        side, xs, r = period(p, a, edges, ue, parent, want[name][0], raw, tool)
        files[p] = (side, xs, edges, raw)
        rep["truths"][p] = r
        rep["completeness"][name] = completeness(a)
        need(np.ptp(a["flux"]) <= 1e-9 * np.mean(a["flux"]), f"{p}: the flux varies with pT")
        exposure[p] = float(a["data_pot"]) * float(np.mean(a["flux"]))
    need(tuple(files) == PERIODS, "truths.tsv")
    r = sum(exposure[p] for p in PERIODS[:3]) / exposure["ALL"] - 1
    rep["exposure_sum_over_all_minus_1"] = r
    need(abs(r) <= 1e-9, f"the three periods' exposures sum to ALL's only to {r:.3e}")
    for name in CLASSES[4:]:
        if name in last["members"]:
            rep["completeness"][name] = completeness(member(got, last["members"], name, want[name])[0])
    for p, (side, xs, edges, raw) in files.items():
        path = out / f"truth_{p}.union.npz"
        digest = common.write_npz_x(path, side)
        d2, back = common.read_npz_hashed(path)            # the controls run on the file as read back
        c = common.check_union(back["union_xsec"], [back[f"union_edges_{i}"] for i in range(5)], xs, edges)
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            common.check_product_link(json.loads(str(back["meta"])), {k: np.array(z[k]) for k in z.files}, "meta_json")
        need(d2 == digest and c["pass"], f"{p}: C-UNION (a) {c}")
        rep["truths"][p].update(union_sha256=digest, c_union_a=c)
    missing = [n for n in CLASSES if n not in rep["completeness"]]
    over = [n for n, c in rep["completeness"].items() if not c["within_limit"]]
    rep.update(completeness_not_measured=missing, completeness_over_limit=over)
    common.write_json_atomic(out / "report.json", rep)
    need(not final.exists(), f"{final} exists")
    os.rename(out, final)
    for p in PERIODS:
        print(f"TRUTH {p} {rep['truths'][p]['union_sha256']} fine reproduced to {rep['truths'][p]['xsec_max_rel']:.2e}, "
              f"union re-sums to {rep['truths'][p]['c_union_a']['max_rel']:.2e}")
    for n, c in rep["completeness"].items():
        print(f"COMPLETENESS {n} max|c-1| = {c['max_abs_c_minus_1']:.3e} over {c['cells']} cells, {c['cells_with_weight_and_no_denominator']} "
              f"without a denominator: {'OK' if c['within_limit'] else 'OVER THE LIMIT'}")
    print(f"RESULT truths=4 completeness: over={over} not measured={missing}")
    return 1 if over or missing else 0


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    tar, truth_dir, final = map(Path, argv)
    tmp = final.with_name(f"{final.name}.partial-{os.getpid()}")
    made = False
    try:
        need(not final.exists(), f"{final} exists")
        tmp.mkdir()
        made = True
        return build(tar, truth_dir, final, tmp)
    except Exception as e:                       # a missing file or a damaged npz is a stop too: Python's own exit code is 1
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    finally:
        if made and tmp.exists():
            shutil.rmtree(tmp)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
