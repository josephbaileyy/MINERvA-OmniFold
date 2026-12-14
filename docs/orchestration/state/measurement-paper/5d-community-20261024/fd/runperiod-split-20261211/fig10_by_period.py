#!/usr/bin/env python3
"""Fig. 10 by run-period group: a descriptive approximation from committed numbers (0 node-h).

The note's Fig. 10 (fig:sixteen-cell-generator-residuals) plots r_i = (g_i - f_i)/f_i, the fractional residual of each
generator prediction g against the full-sample unfolded cell integral f. 5B's period readout gives each period X's
offset g_X,i in the double-ratio sense: the period's unfold over its own MC truth, relative to the exposure-weighted
whole. Given a flux-matched prediction, the period's residual is then approximately

    r_X,i = (1 + r_i) / (1 + g_X,i) - 1.

CITABLE FOR: these approximate per-period residuals and their signs, as computed here from the two pinned files.
NOT CITABLE FOR: a per-period cross section; a significance; anything about the vf result's own periods. 5B's unfolds
are the 2026-10-30 zero-loop (e) unfolds, from before vf, while r comes from the vf-with-E readout.

    fig10_by_period.py --root <repo root> --out <dir>      # writes fig10-by-period.txt

Only the text render is written: a committed JSON of metric values would enter the results index, which the note
prints, and this approximation is not a result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PERIODS_JSON = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/readout/fd_ct_5b_periods.json"
PERIODS_SHA = "a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db"
GENRES_JSON = ("docs/orchestration/state/2d-closeout/stageF/methods/note-vffigs-20261126/runs/genresidual/vf1/out/"
               "fived16_genresidual_values.json")
GENRES_SHA = "bb901af8109066f21c806992f9d32638db418c0ace42badd5d6f183257ed0176"
CELLS = [f"R{i:02d}" for i in range(16)]
HIGH_PT = [f"R{i:02d}" for i in range(8, 16)]  # p_T in [0.7, 4.5) GeV/c (h2_definition.json reporting cells 8-15)
HYDROCARBON = ("genie_cv", "genie_mec", "mnvtune_v1")
PERIODS = ("PA", "PB", "PC")
SCHEMA = "fig10-by-period/1"


class Refused(Exception):
    pass


def load_pinned(root: Path, rel: str, want: str) -> dict:
    p = root / rel
    if p.is_symlink() or not p.is_file():
        raise Refused(f"{rel} is not a regular file")
    data = p.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise Refused(f"{rel} sha256 {got} is not the pinned {want}")
    return json.loads(data)


def period_offsets(doc: dict) -> dict:
    if doc.get("schema") != "fd-ct-5b-periods/1" or doc.get("cells") != CELLS:
        raise Refused("the 5B periods readout does not have the expected schema and 16 cells")
    out = {}
    for x in PERIODS:
        g = doc["g_vs_5A"]["periods"][x]["g_5b"]
        if len(g) != 16:
            raise Refused(f"period {x} has {len(g)} offsets, not 16")
        out[x] = dict(zip(CELLS, (float(v) for v in g)))
    return out


def residuals(doc: dict) -> tuple[dict, dict]:
    series = {s["name"]: s for s in doc.get("series", [])}
    if any(n not in series for n in HYDROCARBON):
        raise Refused(f"the residual file lacks one of {HYDROCARBON}")
    r = {}
    for n in HYDROCARBON:
        rp = series[n]["residual_pct"]
        if sorted(rp) != CELLS:
            raise Refused(f"series {n} does not cover the 16 cells")
        r[n] = {c: float(rp[c]) / 100.0 for c in CELLS}
    sig = doc["relative_sigma_reported_pct"]
    return r, {c: float(sig[c]) / 100.0 for c in CELLS}


def per_period(r: float, g: float) -> float:
    return (1.0 + r) / (1.0 + g) - 1.0


def build(root: Path) -> dict:
    g = period_offsets(load_pinned(root, PERIODS_JSON, PERIODS_SHA))
    r, sigma = residuals(load_pinned(root, GENRES_JSON, GENRES_SHA))
    table, flips = {}, []
    for n in HYDROCARBON:
        table[n] = {"ALL": {c: r[n][c] for c in HIGH_PT}}
        for x in PERIODS:
            table[n][x] = {c: per_period(r[n][c], g[x][c]) for c in HIGH_PT}
            for c in HIGH_PT:
                v = table[n][x][c]
                if v >= 0.0:
                    flips.append({"series": n, "period": x, "cell": c, "residual": v, "over_sigma": v / sigma[c]})
    all_below = {n: {x: all(table[n][x][c] < 0.0 for c in HIGH_PT) for x in ("ALL", *PERIODS)} for n in HYDROCARBON}
    return {"schema": SCHEMA,
            "label": "descriptive approximation from the pre-vf 5B period unfolds; r_X = (1 + r)/(1 + g_X) - 1",
            "inputs": {PERIODS_JSON: PERIODS_SHA, GENRES_JSON: GENRES_SHA},
            "cells": HIGH_PT, "sigma_rel_reported": {c: sigma[c] for c in HIGH_PT},
            "residual": table, "all_below": all_below, "flips": flips}


def render(rec: dict) -> str:
    lines = [f"# {rec['label']}", "# residual % per high-pT cell; ALL is Fig. 10's own value"]
    for n, rows in rec["residual"].items():
        lines.append(f"{n}")
        for x, row in rows.items():
            vals = " ".join(f"{c}:{100 * row[c]:+7.2f}" for c in rec["cells"])
            lines.append(f"  {x:3s} {vals}  all_below={rec['all_below'][n][x]}")
    lines.append(f"flips (residual >= 0): {len(rec['flips'])}")
    for f in rec["flips"]:
        lines.append(f"  {f['series']} {f['period']} {f['cell']}: {100 * f['residual']:+.2f}% "
                     f"({f['over_sigma']:+.3f} sigma_reported)")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        rec = build(a.root)
    except (Refused, KeyError, ValueError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "fig10-by-period.txt").write_text(render(rec))
    print(render(rec), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
