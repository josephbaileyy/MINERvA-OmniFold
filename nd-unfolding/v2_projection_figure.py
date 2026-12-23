#!/usr/bin/env python3
"""The four two-dimensional results in one figure: DECLARATION V2-PROJ (rev 2), section 6a.

    python3 v2_projection_figure.py --four-results FILE --expect-sha256 SHA --out NEW_DIR

FILE is ``v2_projection_compare.py``'s ``four-results.json``. NEW_DIR gets the figure (PNG and PDF) and ``caption.txt``, which
holds what section 6a says the caption must say. Nothing is computed here: the figure draws the file's numbers, as ratios to
MINERvA's result, one panel per pT bin. A bin with fewer than 100 simulated events is hatched; ``COUNTS``, the committed count of
events, says which, and no result does. CANNOT AUTHORIZE: publishing the figure, or a statement of agreement.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
for _p in (str(_ND), str(_ND.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import technote_style  # noqa: E402,F401  (the note's figure style)
import matplotlib.pyplot as plt  # noqa: E402
import v2_projection as pj  # noqa: E402
from v2_union_cells import FIRST_REPORTED_PZ, PUBLISHED_PT, UNION_EDGES, pinned_bytes, refuse, strict_json  # noqa: E402

PZ = [float(e) for e in UNION_EDGES[1]]                      # drawn with equal widths, and labelled at these edges
TICKS = [PZ.index(e) for e in (2, 4, 6, 10, 20)]
CELLS = [16 * i + j for i, f in enumerate(FIRST_REPORTED_PZ) for j in range(f, 16)]
VALUES = ("minerva_sigma", "projection", "projection_sigma", "separate_2d", "ibu_2d")
INK, MUTED, BAND, HATCH = "#1a1a1a", "#595959", "#d9d9d9", "#8c8c8c"
COUNTS = {"path": "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139/bin-counts.json",
          "sha256": "f0d2be217bf62ba93fd2c9cf43a8880f11c45d384a8b3d9b6ca7cf3a8fd4deae"}
# key: (legend name, colour, marker, size, place across the bin, as a fraction of its width)
SERIES = {"projection": ("Five-observable result, projected", INK, "o", 4.6, 0.5),
          "separate_2d": ("Separate two-dimensional result", "#D55E00", "s", 3.8, 0.24),
          "ibu_2d": ("Two-dimensional IBU, ten iterations", "#0072B2", "^", 4.4, 0.76)}
CAPTION = """\
Four results for the muon transverse and longitudinal momentum, as ratios to MINERvA's published result. Each panel is one of
MINERvA's transverse-momentum bins; the longitudinal-momentum bins are drawn with equal widths. The grey band is MINERvA's own uncertainty. The black points are the projection of the
five-observable measurement, which is the main result, with its total uncertainty. The separate two-dimensional result and the
two-dimensional iterative Bayesian unfolding (IBU, ten iterations) are drawn as central values only. The separate result has no
bars here because its covariance exists only on our own transverse-momentum edges, which differ from MINERvA's at three places
(0.07, 0.33 and 0.47 against 0.075, 0.325 and 0.475 GeV/c); the figure of that result on our own edges shows it with its
uncertainty. The four results share data, and three of them also share simulation, so their differences are not independent and
none of them is a significance. The hatched bin holds fewer than 100 simulated events, so our three results there are poorly
determined. A bar that reaches the edge of a panel continues beyond it.
"""


def thin_bins() -> list[int]:
    """The M205 bins to hatch, from the committed count of simulated events in the central's kinematics table."""
    d = strict_json(pinned_bytes(COUNTS, _ND.parent, "the count of simulated events"), "the count of simulated events")
    n = d["views"]["M205"]["events"]
    if (d.get("schema"), d.get("table_sha256")) != ("v2-projection-bin-counts/1", pj.PINS["table"]) or [int(c) for c in n] != CELLS:
        refuse("the count of simulated events is not the declared table's, on MINERvA's reported bins")
    return [int(c) for c, k in n.items() if 0 < k < 100]


def load(raw: bytes) -> dict:
    d = strict_json(raw, "the four results")
    if (d.get("schema"), d.get("section"), d.get("ratios_to"), d.get("ibu_iterations")) != ("v2-projection-four-results/1", "6a", "MINERvA's result", 10):
        refuse("this is not section 6a's file")
    cells = d["cells"]
    if not cells or cells != sorted(set(cells)) or not set(cells) <= set(CELLS):
        refuse("the bins are not MINERvA's reported bins, in order")
    v = {k: np.asarray(d[k], dtype=float) for k in VALUES}
    if any(x.shape != (len(cells),) or not np.isfinite(x).all() or (x <= 0).any() for x in v.values()):
        refuse("a value is missing, not finite or not positive")
    return {"cells": np.asarray(cells), "status": d["status"], **v}


def draw(r: dict, thin: list[int]):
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
        for c in (c for c in thin if c // 16 == i):              # the panel's whole height, behind the results
            ax.axvspan(c % 16, c % 16 + 1, fc="none", ec=HATCH, hatch="////", lw=0, zorder=1.5)
        ax.axhline(1, color=MUTED, lw=0.9)
        for k, (name, colour, marker, size, place) in SERIES.items():
            x = j + place
            if k == "projection":
                ax.errorbar(x, r[k][at], yerr=r["projection_sigma"][at], fmt="none", ecolor=colour, elinewidth=1.1, zorder=3)
            ax.plot(x, r[k][at], ls="none", marker=marker, ms=size, mfc=colour, mec="white", mew=0.5, zorder=5 if k == "projection" else 4)
        ax.text(0.04, 0.93, rf"${PUBLISHED_PT[i]:g} < p_T < {PUBLISHED_PT[i + 1]:g}$", transform=ax.transAxes, va="top", fontsize=9, color=INK)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=MUTED, labelcolor=INK, labelsize=8.5)
    ax = axes[0, 0]
    ax.set_xlim(0, 16)
    ax.set_xticks(TICKS, [f"{PZ[t]:g}" for t in TICKS])
    ax.set_ylim(centres.min() - pad, centres.max() + 3 * pad)      # room for the panel's label
    for a in axes.flat[10:14]:
        a.tick_params(labelbottom=True)
    for a in axes.flat[14:]:
        a.set_axis_off()
    keys = [plt.Line2D([], [], color=c, marker=m, ms=s + 1.5, mec="white", mew=0.5, ls="-" if k == "projection" else "none", lw=1.1)
            for k, (_, c, m, s, _) in SERIES.items()]
    keys += [plt.Rectangle((0, 0), 1, 1, color=BAND, lw=0), plt.Rectangle((0, 0), 1, 1, fc="none", ec=HATCH, hatch="////", lw=0)]
    axes[3, 2].legend(keys, [s[0] for s in SERIES.values()] + ["MINERvA, with its uncertainty", "Fewer than 100 simulated events"], loc="center left", bbox_to_anchor=(0.12, 0.5),
                      frameon=False, fontsize=10, labelcolor=INK, title=r["status"], title_fontsize=9, alignment="left")
    fig.supxlabel(r"Muon longitudinal momentum $p_\parallel$ (GeV/$c$); $p_T$ in GeV/$c$", y=0.045, fontsize=11, color=INK)
    fig.supylabel("Ratio to MINERvA's result", x=0.075, fontsize=11, color=INK)
    return fig


def run(path: Path, expect_sha256: str, out: Path) -> dict:
    r = load(pinned_bytes({"path": str(path), "sha256": expect_sha256}, Path.cwd(), "the four results"))
    fig, files = draw(r, thin_bins()), {}
    for kind, meta in (("png", {"Software": None}), ("pdf", {"CreationDate": None})):
        b = io.BytesIO()
        fig.savefig(b, format=kind, dpi=200, bbox_inches="tight", metadata=meta)
        files[f"muon_four_way_ratio.{kind}"] = b.getvalue()
    plt.close(fig)
    return pj.write_dir(out, {**files, "caption.txt": CAPTION.encode()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--four-results", type=Path, required=True)
    ap.add_argument("--expect-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    print(json.dumps({"wrote": run(a.four_results, a.expect_sha256, a.out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
