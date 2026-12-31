#!/usr/bin/env python3
"""Which rows of a saved background file count as signal by rule R, and where their true muon is. For part 2 of the 2D IBU plan (section 3).

    moved_rows.py --report CHECK.json --targets TARGETS.tsv --out moved-rows.npz 1A=/.../1A.root ... 1P=/.../1P.root

**Rule R:** a selected background event is signal if it is a muon-neutrino CC event with 0 <= true pT < 4.5 and 1.5 <= true p-parallel < 60 GeV/c. Everything else
stays background, also the same kind of event with a true muon outside that range.

The files 1A to 1P are moved_dump's, one for each run period. CHECK.json is check_moved.py's report on all twelve together: it must say "pass", not be partial, and name
these very files by their sha256. TARGETS.tsv has the columns name, version, path, sha256: one line for each background file that an unfolding reads. ``version``
is ``central`` or the name of a shifted muon version, and says which rows of moved_dump's files the target must consist of.

**Matching.** A target holds the rows of whole run periods, one after the other, in the order in which they were read. So each period's rows (measured pT and p-parallel in
the target's own number format, in moved_dump's order, after the target's own cuts) must be found as one block, the blocks must fill the target, and the weights must be the same up to
one factor for the whole file, the exposure. Then row i of the target is a known event, and its true muon is taken from moved_dump's file. A target that doesn't match gets no
table, and an unfolding that asks for it stops: for the detector-response versions that is the check that the plan asks for. Exit 0: every target has its table; 1: some don't.

The output holds, for each target: rows (row numbers), true (pT, p-parallel). It prints counts and sums of weights, no cross section."""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "moved_pass")]
import check_moved as cm  # noqa: E402

SCHEMA, SAME = "moved-rows/1", 1e-12
COLUMNS = ["name", "version", "path", "sha256"]
NEEDED = [*(f"reco_{a}" for a in cm.AXES), "w_reco", "true_pt", "true_pz", "nu_pdg", "current"]


def is_signal(t):
    """Rule R with its exact edges: the lower one belongs to the range, the upper one doesn't."""
    ok = (t["nu_pdg"] == 14) & (t["current"] == 1)
    for a, (lo, hi) in zip(cm.AXES, cm.RANGE):
        ok &= (t[f"true_{a}"] >= lo) & (t[f"true_{a}"] < hi)
    return ok


def kept(t, axes):
    """The rows that a background file with ``axes`` measured variables holds: all of them finite, the weight in [0, 1e6), the muon in the closed range."""
    ok = np.isfinite(np.column_stack([t[f"reco_{a}"] for a in cm.AXES[:axes]])).all(1) & np.isfinite(t["w_reco"]) & (t["w_reco"] >= 0) & (t["w_reco"] < 1e6)
    for a, (lo, hi) in zip(cm.AXES, cm.RANGE):
        ok &= (t[f"reco_{a}"] >= lo) & (t[f"reco_{a}"] <= hi)
    return ok


def match(reco, w, parts):
    """The periods in the target's order and the exposure factor, or (None, why). ``parts``: {period: (measured, weights)} of the rows it may hold."""
    at, order, left = 0, [], dict(parts)
    while at < len(reco):
        here = [p for p, (x, _) in left.items() if len(x) and np.array_equal(reco[at:at + len(x)], x)]
        if len(here) != 1:
            return None, f"{len(here)} periods fit at row {at} of {len(reco)}"
        order.append(here[0])
        at += len(left.pop(here[0])[0])
    if not order:
        return None, "the file is empty"
    mine = np.concatenate([parts[p][1] for p in order])
    if not np.array_equal(mine > 0, w > 0) or not (mine > 0).any():
        return None, "other rows have no weight"
    f = w[mine > 0] / mine[mine > 0]
    if not f.max() - f.min() <= SAME * f.max():
        return None, f"the weights' ratio goes from {f.min()!r} to {f.max()!r}"
    return order, float(np.median(f))


def table(reco, w, trees):
    """(rows, true, facts) of one target, or (None, None, why)."""
    if reco.ndim != 2 or reco.shape[1] not in (2, 5) or len(w) != len(reco):
        return None, None, f"the file's rows have the shape {reco.shape}"
    ok = {p: kept(t, reco.shape[1]) for p, t in trees.items()}
    parts = {p: (np.column_stack([t[f"reco_{a}"][ok[p]] for a in cm.AXES[:reco.shape[1]]]).astype(reco.dtype), t["w_reco"][ok[p]]) for p, t in trees.items()}
    order, f = match(reco, w, parts)
    if order is None:
        return None, None, f
    col = {k: np.concatenate([trees[p][k][ok[p]] for p in order]) for k in ("true_pt", "true_pz", "nu_pdg", "current")}
    rows = np.flatnonzero(is_signal(col))
    true = np.column_stack([col["true_pt"], col["true_pz"]])[rows].astype(np.float64)
    return rows.astype(np.int64), true, {"rows": len(reco), "signal": int(rows.size), "periods": order, "exposure": f, "weight": float(w.sum()), "signal_weight": float(w[rows].sum())}


def shifted(files, version):
    """The rows of one shifted muon version, period by period; None if moved_dump has no version of that name."""
    out = {}
    for p, path in files.items():
        names = cm.values(path, ["lateral_names"])[0].split(",")
        if names.count(version) != 1:
            return None
        t = cm.tree(path, "lat", [*NEEDED, "u"])
        mine = t["u"] == names.index(version)
        out[p] = {k: v[mine] for k, v in t.items()}
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--targets", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    files, report = dict(x.split("=", 1) for x in a.files), json.loads(a.report.read_text())
    if report.get("pass") is not True or report.get("partial") is not False:
        cm.stop("the counting files' own check hasn't passed for all run periods together")
    if a.out.exists():
        cm.stop(f"{a.out} exists")
    with open(a.targets, encoding="utf-8") as fh:
        targets = list(csv.DictReader(fh, delimiter="\t"))
    if not targets or list(targets[0]) != COLUMNS or len({t["sha256"] for t in targets}) != len(targets) or len({t["name"] for t in targets}) != len(targets):
        cm.stop(f"{a.targets} needs the columns {COLUMNS}, and each file once")
    if set(files) != set(report["bkg"]["first_row"]) or len(files) != len(a.files):
        cm.stop(f"the report is about {sorted(report['bkg']['first_row'])}, not {sorted(files)}")
    sums = {}
    for path in files.values():
        cm.read(path, sums, report["sha256"])                    # stops if the file isn't the one that was checked
    trees, arrays, facts, missing = {"central": {p: cm.tree(f, "bkg", NEEDED) for p, f in files.items()}}, {}, {}, []
    for t in targets:
        if t["version"] not in trees:
            trees[t["version"]] = shifted(files, t["version"])
        if trees[t["version"]] is None:
            cm.stop(f"the counting files have no version {t['version']}")
        with np.load(cm.read(t["path"], sums, {t["path"]: t["sha256"]}), allow_pickle=False) as z:
            rows, true, what = table(z["bkg_reco"], np.asarray(z["bkg_w"], float), trees[t["version"]])
        if rows is None:
            missing.append(t["name"])
            print(f"{t['name']}: NO TABLE: {what}", flush=True)
            continue
        arrays |= {f"{t['sha256']}/rows": rows, f"{t['sha256']}/true": true}
        facts[t["sha256"]] = {"name": t["name"], "version": t["version"], **what}
        print(f"{t['name']}: {what['signal']} of {what['rows']} rows are signal, {what['signal_weight']:.1f} of {what['weight']:.1f} by weight", flush=True)
    meta = {"schema": SCHEMA, "rule": "R: numu CC, 0 <= true pT < 4.5, 1.5 <= true p-parallel < 60 GeV/c", "report_sha256": cm.hashlib.sha256(a.report.read_bytes()).hexdigest(),
            "counting_files": {p: sums[str(f)] for p, f in files.items()}, "targets": facts, "without_table": missing}
    with open(a.out, "xb") as fh:
        np.savez_compressed(fh, meta=np.array(json.dumps(meta)), **arrays)
    print(f"{len(facts)} of {len(targets)} files have a table; {a.out} {cm.hashlib.sha256(a.out.read_bytes()).hexdigest()}")
    return int(bool(missing))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
