#!/usr/bin/env python3
"""Per-bin negative-weight / binned-purity cross-section ratio (App. negweight).

Reads the matched-seed 2D unfolds (hXSec2D) produced by
unfold_2d_omnifold_unbinned.py with --bkg-mode {purity,negweight}, forms the
per-bin ratio, and draws it as a (p_||, p_T) heatmap with the technote diverging
colormap centered at unity. Bins where the purity cross section is negligible
are blanked. Output goes straight into the note's figures/ directory as a PDF.

--print-style (off by default; note-figfonts-20261128) draws the note's print style: note_print_style.apply() (serif
DejaVu Serif, Computer Modern mathtext, TrueType embedding, the paper's sizes) on a canvas of the figure's printed width
(0.7 \textwidth, appB_negweight.tex), with the axis labels in math ($p_\parallel$, $p_T$, GeV/$c$). The data, colour
map, norm and colour bar are the same; the default output is unchanged.
--logx and --pt-max (off by default; the trial of 2026-11-29, Joseph): a logarithmic p_parallel axis with ticks at
round momenta, and the p_T axis cropped at the given value. Only the axes' scale, limits and ticks change; the drawn
mesh (edges, values, colour map, norm) is the same.
--grey-unreported and --label-outlier (off by default; Joseph's approved design of 2026-11-29): the cells the producer
blanks (purity at most 1e-3 of its maximum, the rule above) are drawn light grey by a second mesh beneath the ratio
mesh, so an unreported cell is not mistaken for a ratio near 1; and the most extreme bin carries its deviation from 1
in percent, computed from the plotted array and printed with the minus sign U+2212. That bin is outlined in white
(1.3 pt visible: a 2.6 pt line clipped to the cell, so nothing outside it is covered), and the value is printed with
no leader line, where --label-at puts it: "upper-left" (the empty upper-left of the axes), "below-axes" (under the
tick labels at the axes' left edge, beside the corner bin), or "column-grey" (the nearest grey cell above the bin's
column, p_parallel 1.5-2.5 at p_T 1.0-1.25). The ratio mesh is unchanged.
"""
import sys as _sys
import pathlib as _pathlib
for _a in _pathlib.Path(__file__).resolve().parents:
    if (_a / 'technote_style.py').exists():
        _sys.path.insert(0, str(_a)); break
import technote_style  # noqa: E402  (no titles + consistent colours)

import argparse
import numpy as np
import ROOT

ROOT.gROOT.SetBatch(True)

DEF = "HANDOFF_bkg_negweight/runs"
OUT = ("/pscratch/sd/j/josephrb/MINERvA-OmniFold/docs/analysis-note/"
       "figures/negweight_ratio_2d.pdf")


def load(path, hname="hXSec2D"):
    f = ROOT.TFile.Open(path, "READ")
    if not f or f.IsZombie():
        raise RuntimeError(f"Could not open {path}")
    h = f.Get(hname)
    if not h:
        raise RuntimeError(f"Missing {hname} in {path}")
    nx, ny = h.GetNbinsX(), h.GetNbinsY()
    arr = np.array([[h.GetBinContent(ix + 1, iy + 1)
                     for iy in range(ny)] for ix in range(nx)], dtype=float)
    xedges = np.array([h.GetXaxis().GetBinLowEdge(i + 1) for i in range(nx)]
                      + [h.GetXaxis().GetBinUpEdge(nx)], dtype=float)
    yedges = np.array([h.GetYaxis().GetBinLowEdge(i + 1) for i in range(ny)]
                      + [h.GetYaxis().GetBinUpEdge(ny)], dtype=float)
    f.Close()
    return arr, xedges, yedges  # arr[ipt, ipz], x=pT edges, y=pz edges


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--est", default="hist", help="estimator tag (hist|exact)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--print-style", action="store_true",
                    help="the note's print style (note_print_style.py); off by default")
    ap.add_argument("--logx", action="store_true", help="logarithmic p_parallel axis (off by default)")
    ap.add_argument("--pt-max", type=float, default=None, help="crop the p_T axis at this value (GeV/c)")
    ap.add_argument("--grey-unreported", action="store_true", help="draw the blanked cells light grey (off by default)")
    ap.add_argument("--label-outlier", action="store_true", help="label the most extreme bin with its deviation")
    ap.add_argument("--label-at", choices=("upper-left", "below-axes", "column-grey"), default="upper-left")
    args = ap.parse_args()

    pur, ptx, pzy = load(f"{DEF}/2d_xsec_purity_seed{args.seed}_{args.est}5.root")
    neg, _, _ = load(f"{DEF}/2d_xsec_negweight_seed{args.seed}_{args.est}5.root")

    floor = 1e-3 * pur.max()
    ratio = np.where(pur > floor, neg / np.where(pur > floor, pur, 1.0), np.nan)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm

    if args.print_style:
        import note_print_style as nps   # at the repository root, on sys.path with technote_style
        nps.apply()

    # arr is [ipt, ipz]; plot p_|| (pz) on x, p_T on y.
    fig, ax = plt.subplots(figsize=(4.8, 3.8) if not args.print_style else nps.figsize(0.7, 3.8 / 4.8))
    # per-bin deviations are ~0.5-2% RMS (worst single bin -12.6%), so a +-15%
    # window rendered as an all-white map; +-2% puts the typical sub-percent
    # deviations at half-scale (clearly red/blue) and lets the few larger bins
    # saturate into the colorbar's extend arrows
    norm = TwoSlopeNorm(vmin=0.98, vcenter=1.0, vmax=1.02)
    mesh = ax.pcolormesh(pzy, ptx, np.ma.masked_invalid(ratio),
                         cmap=technote_style.DIV_CMAP, norm=norm,
                         shading="flat")
    if args.grey_unreported:   # the producer's own blanking rule, beneath the ratio mesh (zorder 1)
        from matplotlib.colors import ListedColormap
        unreported = ~(pur > floor)
        ax.pcolormesh(pzy, ptx, np.ma.masked_where(~unreported, np.ones_like(pur)), cmap=ListedColormap(["0.82"]),
                      shading="flat", zorder=0.5, edgecolors="face", linewidth=0)   # no seams between grey cells
    if args.label_outlier:   # the bin farthest from 1, its value from the plotted array
        i, j = np.unravel_index(np.nanargmax(np.abs(ratio - 1.0)), ratio.shape)
        txt = f"{100 * (ratio[i, j] - 1):.1f}%".replace("-", "\u2212")
        from matplotlib.patches import Rectangle
        cell = dict(xy=(pzy[j], ptx[i]), width=pzy[j + 1] - pzy[j], height=ptx[i + 1] - ptx[i])
        clip = Rectangle(**cell, transform=ax.transData, fill=False, visible=False)
        ax.add_patch(clip)
        box = Rectangle(**cell, fill=False, edgecolor="white", linewidth=2.6, zorder=3, gid="outlier-outline")
        ax.add_patch(box)
        box.set_clip_path(clip)   # half of the 2.6 pt line, 1.3 pt, shows, all of it inside the cell
        if args.label_at == "upper-left":
            ax.text(0.035, 0.80, f"outlined: {txt}", transform=ax.transAxes, ha="left", va="center", gid="outlier-label")
        elif args.label_at == "below-axes":   # under the tick labels, at the axes' left edge (the corner bin's side)
            ax.text(0.0, -0.13, f"outlined: {txt}", transform=ax.transAxes, ha="left", va="top", gid="outlier-label")
        else:   # the grey cell at p_T 1.0-1.25 above the bin's column (grey from p_par 1.5 to 2.5 there)
            ax.text(1.55, 1.125, txt, transform=ax.transData, ha="left", va="center", gid="outlier-label")
        print(f"[outlier] p_T {ptx[i]:g}-{ptx[i + 1]:g}, p_par {pzy[j]:g}-{pzy[j + 1]:g}: ratio {ratio[i, j]:.6f}, label {txt}")
    ax.set_xlim(pzy[0], pzy[-1])
    ax.set_ylim(ptx[0], ptx[-1] if args.pt_max is None else args.pt_max)
    if not args.print_style:
        ax.set_xlabel(r"p$_{||}$ (GeV/c)", fontsize=13)
        ax.set_ylabel(r"p$_T$ (GeV/c)", fontsize=13)
        ax.tick_params(axis="both", which="major", direction="in",
                       length=6, width=1.0, labelsize=11)
    else:   # the print style's sizes (PRINT_RC) and math labels
        ax.set_xlabel(r"$p_\parallel$ (GeV/$c$)")
        ax.set_ylabel(r"$p_T$ (GeV/$c$)")
        ax.tick_params(axis="both", which="major", direction="in", length=4, width=0.6)
    ax.minorticks_on()
    if args.logx:   # round momenta as major ticks on the log axis, unlabelled minors
        from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter
        ax.set_xscale("log")
        ticks = [t for t in (2, 3, 5, 10, 20, 40, 60) if pzy[0] <= t <= pzy[-1]]   # 1.5 would meet the p_T "0.0" at the corner
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))   # each label from its own tick
        ax.xaxis.set_minor_formatter(NullFormatter())

    cbar = fig.colorbar(mesh, ax=ax, pad=0.035, fraction=0.055,
                        extend="both")
    if not args.print_style:
        cbar.set_label("negative-weight / binned purity", fontsize=12)
        cbar.ax.tick_params(direction="in", length=4, labelsize=10)
    else:
        cbar.set_label("negative-weight / binned purity")
        cbar.ax.tick_params(direction="in", length=3)

    fig.tight_layout()
    fig.savefig(args.out, dpi=220)
    n_ok = int(np.isfinite(ratio).sum())
    print(f"[OK] wrote {args.out}  ({n_ok} populated bins, "
          f"median={np.nanmedian(ratio):.4f}, "
          f"min={np.nanmin(ratio):.4f}, max={np.nanmax(ratio):.4f})")


if __name__ == "__main__":
    main()
