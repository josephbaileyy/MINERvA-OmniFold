#!/usr/bin/env python3
"""The figure with the four muon results as ratios to MINERvA's published one, one panel per p_T bin. Needs numpy and matplotlib.

    python reproduction/figures/four_way.py --package DATA_PACKAGE --out NEW_FOLDER

It draws what the data package holds and computes only the ratios; each file is checked against the package's SHA256SUMS.
--muon-only and --ibu name another file of the package for the muon-only OmniFold result or the Bayesian unfolding.
"""
import argparse
import csv
import io
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tables"), str(HERE.parents[1])]
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import technote_style  # noqa: E402,F401  (the note's figure style)
import matplotlib.pyplot as plt  # noqa: E402
from print_tables import Package, replay_arrays  # noqa: E402

PROJECTED = "result-products-muon/muon_values.csv"
MUON_ONLY = "result-products-muon-only/muon_only_values.csv"
IBU = "result-products-ibu/muon_ibu_values.csv"
DENSITY = "d2sigma_dpt_dppar_cm2_per_(GeV/c)2_per_nucleon"
# How the figure looks. key: (legend name, colour, marker, size, place across the bin, as a fraction of its width)
INK, MUTED, BAND, HATCH = "#1a1a1a", "#595959", "#d9d9d9", "#8c8c8c"
SERIES = {"projection": ("Our 5D result", INK, "o", 4.6, 0.5),
          "muon_only": ("Muon-only OmniFold", "#D55E00", "s", 3.8, 0.24),
          "ibu_2d": ("Muon-only IBU", "#0072B2", "^", 4.4, 0.76)}
TRIANGLES = (46, 47)          # the two bins that the note's text points to: cell = p_T index * 16 + p_parallel index
PZ_TICKS = (2, 4, 6, 10, 20)
RATIO_LABEL = "Ratio to MINERvA's result"
FEW = 100          # a bin with fewer simulated events is hatched


def column(rows, cells, name, what):
    by_cell = {int(row["cell_id"]): float(row[name]) for row in rows}
    if len(by_cell) != len(rows) or set(by_cell) != set(cells):
        raise SystemExit(f"{what}: not one row for each reported bin")
    return np.array([by_cell[c] for c in cells])


def edges(ours, low, high, index):
    """The bin edges of one momentum, read from the rows of MINERvA's binning (cell = p_T index * 16 + p_parallel index)."""
    found = {}
    for row in ours:
        i = index(int(row["cell_id"]))
        if found.setdefault(i, (float(row[low]), float(row[high]))) != (float(row[low]), float(row[high])):
            raise SystemExit(f"{PROJECTED}: {low}: two edges for one bin")
    pairs = [found.get(i) for i in range(len(found))]
    if None in pairs or any(a[1] != b[0] for a, b in zip(pairs, pairs[1:])):
        raise SystemExit(f"{PROJECTED}: {low}: the bins are not next to each other")
    return [pairs[0][0]] + [p[1] for p in pairs]


def load(package, muon_only=MUON_ONLY, ibu=IBU):
    """The arrays of the figure, each a ratio to MINERvA's result, over MINERvA's reported bins."""
    ref = replay_arrays(package)
    reported = ref["mask_reported"] > 0
    cells = [int(c) for c in np.flatnonzero(reported)]
    paper = ref["paper_v"][reported]
    ours = package.rows(PROJECTED, ",")
    area = ((column(ours, cells, "pT_high_GeV_per_c", PROJECTED) - column(ours, cells, "pT_low_GeV_per_c", PROJECTED))
            * (column(ours, cells, "pparallel_high_GeV_per_c", PROJECTED) - column(ours, cells, "pparallel_low_GeV_per_c", PROJECTED)))
    events = column(ours, cells, "simulated_events", PROJECTED)
    r = {"cells": np.array(cells), "thin": [c for c, n in zip(cells, events) if 0 < n < FEW],
         "pt_edges": edges(ours, "pT_low_GeV_per_c", "pT_high_GeV_per_c", lambda c: c // 16),
         "pz_edges": edges(ours, "pparallel_low_GeV_per_c", "pparallel_high_GeV_per_c", lambda c: c % 16),
         "minerva_sigma": np.sqrt(np.diag(ref["cov_total"])[reported]) / paper,
         "projection": column(ours, cells, "value_cm2_per_nucleon", PROJECTED) / area / paper,
         "projection_sigma": column(ours, cells, "sigma_cm2_per_nucleon", PROJECTED) / area / paper,
         "muon_only": column(package.rows(muon_only, ","), cells, DENSITY, muon_only) / paper,
         "ibu_2d": column(package.rows(ibu, ","), cells, DENSITY, ibu) / paper}
    for name in ("minerva_sigma", "projection", "projection_sigma", "muon_only", "ibu_2d"):
        if r[name].shape != (len(cells),) or not np.isfinite(r[name]).all() or (r[name] <= 0).any():
            raise SystemExit(f"{name}: a value is missing, not finite or not positive")
    return r


def draw(r):
    pt_edges, pz_edges = r["pt_edges"], r["pz_edges"]
    ticks = [pz_edges.index(e) for e in PZ_TICKS]
    pt, pz = np.divmod(r["cells"], 16)
    centres = np.concatenate([r[k] for k in SERIES] + [1 - r["minerva_sigma"], 1 + r["minerva_sigma"]])
    pad = 0.06 * np.ptp(centres)
    fig, axes = plt.subplots(4, 4, figsize=(11, 9.2), sharex=True, sharey=True, gridspec_kw={"wspace": 0.05, "hspace": 0.08})
    for i, ax in enumerate(axes.flat[:14]):
        at = pt == i
        j = pz[at]
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#ececec", lw=0.6)
        ax.bar(j, 2 * r["minerva_sigma"][at], 1, bottom=1 - r["minerva_sigma"][at], align="edge", color=BAND, lw=0)
        for c in (c for c in r["thin"] if c // 16 == i):              # the panel's whole height, behind the results
            ax.axvspan(c % 16, c % 16 + 1, fc="none", ec=HATCH, hatch="////", lw=0, zorder=1.5)
        ax.axhline(1, color=MUTED, lw=0.9)
        for k, (name, colour, marker, size, place) in SERIES.items():
            x = j + place
            if k == "projection":
                ax.errorbar(x, r[k][at], yerr=r["projection_sigma"][at], fmt="none", ecolor=colour, elinewidth=1.1, zorder=3)
            ax.plot(x, r[k][at], ls="none", marker=marker, ms=size, mfc=colour, mec="white", mew=0.5, zorder=5 if k == "projection" else 4)
        ax.text(0.04, 0.93, rf"${pt_edges[i]:g} < p_T < {pt_edges[i + 1]:g}$", transform=ax.transAxes, va="top", fontsize=9, color=INK)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=MUTED, labelcolor=INK, labelsize=8.5)
    ax = axes[0, 0]
    ax.set_xlim(0, 16)
    ax.set_xticks(ticks, [f"{pz_edges[t]:g}" for t in ticks])
    ax.set_ylim(centres.min() - pad, centres.max() + 3 * pad)      # room for the panel's label
    for a in axes.flat[10:14]:
        a.tick_params(labelbottom=True)
    for a in axes.flat[14:]:
        a.set_axis_off()
    keys = [plt.Line2D([], [], color=c, marker=m, ms=s + 1.5, mec="white", mew=0.5, ls="-" if k == "projection" else "none", lw=1.1)
            for k, (_, c, m, s, _) in SERIES.items()]
    keys += [plt.Rectangle((0, 0), 1, 1, color=BAND, lw=0), plt.Rectangle((0, 0), 1, 1, fc="none", ec=HATCH, hatch="////", lw=0)]
    axes[3, 2].legend(keys, [s[0] for s in SERIES.values()] + ["MINERvA, with its uncertainty", f"Fewer than {FEW} simulated events"],
                      loc="center left", bbox_to_anchor=(0.12, 0.5), frameon=False, fontsize=10, labelcolor=INK)
    fig.supxlabel(r"Muon longitudinal momentum $p_\parallel$ (GeV/$c$); $p_T$ in GeV/$c$", y=0.045, fontsize=11, color=INK)
    fig.supylabel(RATIO_LABEL, x=0.075, fontsize=11, color=INK)
    for cell in TRIANGLES:
        i, j = divmod(cell, 16)
        ax = axes.flat[i]
        ax.plot([j + 0.5], [0.965], transform=ax.get_xaxis_transform(), ls="none", marker="v", ms=6, mfc="none", mec="black", mew=1.0,
                zorder=6, clip_on=False)
    return fig


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--package", type=Path, required=True, help="the unpacked data package")
    p.add_argument("--muon-only", default=MUON_ONLY, help="the muon-only OmniFold result's file in the package")
    p.add_argument("--ibu", default=IBU, help="the Bayesian unfolding's file in the package")
    p.add_argument("--out", type=Path, required=True, help="a new folder")
    a = p.parse_args(argv)
    fig = draw(load(Package(a.package), a.muon_only, a.ibu))
    a.out.mkdir(parents=True)
    for kind, meta in (("png", {"Software": None}), ("pdf", {"CreationDate": None})):
        b = io.BytesIO()
        fig.savefig(b, format=kind, dpi=200, bbox_inches="tight", metadata=meta)
        (a.out / f"muon_four_way_ratio.{kind}").write_bytes(b.getvalue())
    plt.close(fig)
    print(f"muon_four_way_ratio.pdf and .png are in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
