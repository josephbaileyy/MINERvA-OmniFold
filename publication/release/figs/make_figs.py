#!/usr/bin/env python3
"""Regenerate the article's Figs. 1-3 from the released arrays (numpy + matplotlib only).

Same quantities as the committed producers (2d-unfolding/compare_to_models.py, compare_to_paper_fullcov.py,
nd-unfolding/excess_eavail_W.py, 3d-unfolding/genie/overlay_eavailW_band.py). Since 2026-10-08 the article prints
this script's output directly (docs/analysis-note/figures/paper_fig1_validation.pdf, paper_fig2_joint.pdf and
paper_fig3_generators.pdf are copies of fig1_validation.pdf, fig2_joint_localization.pdf and
fig3_generator_context.pdf), so a release built from this version regenerates the printed figures, not only
their quantities.
Fig. 1's bottom-right panel is the histogram of the 205 standardized bin differences r_i of its residual map (bins
0.25 wide, one centred on zero, the full range), with their count, mean and standard deviation (Joseph's version B',
DECISION-20261116-joseph-paper-batch.md item 15). The two median relative uncertainties it printed before are in the
article's caption. --values is still read (macro uqMedian) and passed to fig1(), which no longer draws it.

  python3 make_figs.py --npz fig_arrays.npz --outdir figs_out [--values values.tex]
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

GENS = ("GENIE-CV", "GENIE+MEC", "NuWro", "GiBUU")


def grid(vec, mask, n_pt=14, n_pz=16):
    g = np.full((n_pt, n_pz), np.nan)
    idx = np.where(mask)[0]
    g[idx // n_pz, idx % n_pz] = vec[idx]
    return g


def projections(vec, mask, pt_e, pz_e):
    g = np.nan_to_num(grid(vec, mask))
    return (g * np.diff(pz_e)[None, :]).sum(1), (g * np.diff(pt_e)[:, None]).sum(0)


LABEL = {"GENIE-CV": "GENIE CV", "GENIE+MEC": "GENIE + MEC", "NuWro": "NuWro 21.09", "GiBUU": "GiBUU 2019"}
COLORS = {"GENIE-CV": "#2a78d6", "GENIE+MEC": "#eb6834", "NuWro": "#1baf7a", "GiBUU": "#4a3aa7"}
PUBLISHED = "Published (PRD 104, 092007)"
PDF_META = {"CreationDate": None}  # no timestamp: the same versions give the same bytes


def style() -> None:
    """Journal-size type: the figures are drawn at the width they are printed."""
    plt.rcParams.update({"font.family": "serif", "mathtext.fontset": "cm", "font.size": 8,
                         "axes.labelsize": 8.5, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                         "legend.fontsize": 7.5, "axes.linewidth": 0.6, "pdf.fonttype": 42})


def projection_jacobians(mask, pt_e, pz_e, n_pt=14, n_pz=16):
    """Linear maps from the flattened 2D density vector to its p_T and p_parallel projections."""
    j_pt, j_pz = np.zeros((n_pt, n_pt * n_pz)), np.zeros((n_pz, n_pt * n_pz))
    for k in np.where(mask)[0]:
        i, j = divmod(k, n_pz)
        j_pt[i, k] = np.diff(pz_e)[j]
        j_pz[j, k] = np.diff(pt_e)[i]
    return j_pt, j_pz


def edge_ticks(ax, axis, edges, every=2):
    """Equal-size cells on an index axis, labelled with the physical bin edges."""
    pos = np.arange(len(edges))
    keep = [i for i in pos if i % every == 0 or i == pos[-1]]
    lab = [f"{edges[i]:g}" for i in keep]
    (ax.set_xticks if axis == "x" else ax.set_yticks)(keep)
    (ax.set_xticklabels if axis == "x" else ax.set_yticklabels)(lab, rotation=0)


def fig1(z, out: Path, uq_median: str | None = None):
    """Two-dimensional reproduction: p_T and p_parallel projections with ratios to the published result and its
    uncertainty band, the published-sigma residual map on the reported grid, and the histogram of its residuals.
    uq_median is accepted and not drawn (version B')."""
    m = z["mask_reported"].astype(bool)
    pt_e, pz_e = z["pt_edges"], z["pz_edges"]
    cov = z["cov_total"]
    # Optional (2026-10-11): `cov_ours`, this analysis's total covariance on the same 224-bin grid (zero
    # outside the reported mask). When present, the OmniFold curve gets its own +-1 sigma band; arrays
    # without it draw exactly as before.
    cov_o = z["cov_ours"] if "cov_ours" in z.files else None
    j_pt, j_pz = projection_jacobians(m, pt_e, pz_e)
    fig = plt.figure(figsize=(7.0, 6.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[2.0, 0.9], hspace=0.08, wspace=0.28,
                          left=0.08, right=0.97, top=0.985, bottom=0.53)
    gb = fig.add_gridspec(1, 2, wspace=0.28, left=0.08, right=0.97, top=0.43, bottom=0.07)
    panels = ((j_pt, pt_e, r"$p_T$ (GeV/$c$)", 1e-38, r"$d\sigma/dp_T$ ($10^{-38}$ cm$^2$ (GeV/$c$)$^{-1}$ nucleon$^{-1}$)", "linear"),
              (j_pz, pz_e, r"$p_\parallel$ (GeV/$c$)", 1e-39, r"$d\sigma/dp_\parallel$ ($10^{-39}$ cm$^2$ (GeV/$c$)$^{-1}$ nucleon$^{-1}$)", "log"))
    for col, (jac, edges, xlab, unit, ylab, xscale) in enumerate(panels):
        top = fig.add_subplot(gs[0, col]); bot = fig.add_subplot(gs[1, col], sharex=top)
        pub = jac @ z["paper_v"]; sig = np.sqrt(np.diag(jac @ cov @ jac.T))
        ours = jac @ z["ours_v"]; tune = jac @ z["tune_v1_v"]
        top.stairs((pub + sig) / unit, edges, baseline=(pub - sig) / unit, fill=True, color="0.82", lw=0,
                   label=r"Published $\pm1\sigma$")
        top.stairs(pub / unit, edges, color="k", lw=1.4, label=PUBLISHED)
        if cov_o is not None:
            sig_o = np.sqrt(np.diag(jac @ cov_o @ jac.T))
            top.stairs((ours + sig_o) / unit, edges, baseline=(ours - sig_o) / unit, fill=True,
                       color="#c0392b", alpha=0.22, lw=0, label=r"This work $\pm1\sigma$")
        top.stairs(ours / unit, edges, color="#c0392b", lw=1.2, ls="--", label="This work (OmniFold)")
        top.stairs(tune / unit, edges, color="#2a78d6", lw=1.0, label="MINERvA Tune v1")
        top.set_ylabel(ylab, fontsize=7.5); top.set_ylim(bottom=0); top.tick_params(labelbottom=False)
        rel = sig / pub
        bot.stairs(1 + rel, edges, baseline=1 - rel, fill=True, color="0.82", lw=0)
        if cov_o is not None:
            bot.stairs((ours + sig_o) / pub, edges, baseline=(ours - sig_o) / pub, fill=True,
                       color="#c0392b", alpha=0.22, lw=0)
        bot.axhline(1.0, color="k", lw=0.8)
        bot.stairs(ours / pub, edges, color="#c0392b", lw=1.2, ls="--", baseline=None)
        bot.stairs(tune / pub, edges, color="#2a78d6", lw=1.0, baseline=None)
        bot.set_ylim(0.7, 1.3); bot.set_ylabel("ratio to\npublished", fontsize=7.5); bot.set_xlabel(xlab)
        top.set_xscale(xscale); top.set_xlim(edges[0], edges[-1])
        if xscale == "log":
            bot.set_xticks([2, 3, 5, 10, 20, 40, 60]); bot.set_xticklabels(["2", "3", "5", "10", "20", "40", "60"])
            bot.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        if col == 0:
            top.legend(frameon=False, loc="upper right")
    # residual map on the reported grid (equal-size cells, physical edges as labels)
    ax = fig.add_subplot(gb[0, 0])
    d = np.sqrt(np.where(np.diag(cov) > 0, np.diag(cov), np.nan))
    pull = (z["ours_v"] - z["paper_v"]) / d
    g = grid(np.where(m, pull, np.nan), m)
    lim = 3.0
    im = ax.pcolormesh(np.arange(15), np.arange(17), g.T, cmap="RdBu_r", vmin=-lim, vmax=lim, shading="flat")
    ax.set_facecolor("0.93")
    edge_ticks(ax, "x", pt_e); edge_ticks(ax, "y", pz_e)
    ax.set_xlabel(r"$p_T$ (GeV/$c$), bin edges"); ax.set_ylabel(r"$p_\parallel$ (GeV/$c$), bin edges")
    cb = fig.colorbar(im, ax=ax, pad=0.02, fraction=0.06)
    cb.ax.set_title(r"$r_i$", fontsize=8)
    # the distribution of the r_i, in place of the text panel (version B')
    hx = fig.add_subplot(gb[0, 1])
    p = pull[m]
    w = 0.25
    lo = w * (np.floor(p.min() / w - 0.5) + 0.5); hi = w * (np.ceil(p.max() / w + 0.5) - 0.5)
    bins = np.arange(min(lo, -3 - w / 2), max(hi, 3 + w / 2) + 1e-9, w)
    hx.hist(p, bins=bins, histtype="stepfilled", color="#c0392b", alpha=0.35, edgecolor="#c0392b", lw=1.0)
    hx.axvline(0, color="k", lw=0.6)
    hx.set_xlim(bins[0], bins[-1]); hx.set_ylim(bottom=0)
    hx.set_xlabel(r"Standardized bin difference $r_i$"); hx.set_ylabel("Number of reported bins")
    hx.text(0.97, 0.96, f"{m.sum()} bins\nmean {p.mean():.3f}\nSD {p.std():.3f}", transform=hx.transAxes,
            ha="right", va="top", fontsize=8)
    fig.savefig(out / "fig1_validation.pdf", metadata=PDF_META); plt.close(fig)


def joint_data(z):
    """Bin edges and the two joint maps, in the order drawn by both layouts."""
    ee, we = z["eavail_edges"], z["W_edges"]
    area = np.outer(np.diff(ee), np.diff(we))
    ratio = z["hData2D"] / np.where(z["hGenCV2D"] > 0, z["hGenCV2D"], np.nan)
    diff = (z["hData2D"] - z["hGenCV2D"]) * area / 1e-40
    return ee, we, ratio, diff


def joint_cell_text(value, fmt, lo, hi):
    value = 0.0 if abs(value) < 0.05 and fmt == "{:.1f}" else value
    strong = abs((value - (lo + hi) / 2) / ((hi - lo) / 2)) > 0.6
    return fmt.format(value).replace("-", "\u2212"), "w" if strong else "k"


def fig2(z, out: Path):
    """Joint (E_avail, W) central value relative to MINERvA Tune v1: per-cell ratio and cell-integrated difference,
    stacked for a single column, with each cell's value printed."""
    ee, we, ratio, diff = joint_data(z)
    fig, axs = plt.subplots(2, 1, figsize=(3.4, 5.4), gridspec_kw={"hspace": 0.32, "left": 0.17, "right": 0.86,
                                                                   "top": 0.98, "bottom": 0.08})
    vmax = float(np.ceil(np.nanmax(np.abs(diff))))
    diff_label = "purity diagnostic $-$ MINERvA Tune v1\nprior per cell " r"($10^{-40}$ cm$^2$/nucleon)"
    spec = ((ratio, "RdBu_r", 0.5, 1.5, "purity diagnostic /\nMINERvA Tune v1 prior", "{:.2f}"),
            (diff, "RdBu_r", -vmax, vmax, diff_label, "{:.1f}"))
    for ax, (val, cmap, lo, hi, clab, fmt) in zip(axs, spec):
        im = ax.pcolormesh(np.arange(len(we)), np.arange(len(ee)), val, cmap=cmap, vmin=lo, vmax=hi, shading="flat")
        for i in range(val.shape[0]):
            for j in range(val.shape[1]):
                v = val[i, j]
                if np.isfinite(v):
                    label, color = joint_cell_text(v, fmt, lo, hi)
                    ax.text(j + 0.5, i + 0.5, label, ha="center", va="center", fontsize=6.3, color=color)
        ax.set_xticks(np.arange(len(we))); ax.set_xticklabels([f"{x:g}" for x in we])
        ax.set_yticks(np.arange(len(ee))); ax.set_yticklabels([f"{x:g}" for x in ee])
        ax.set_xlabel(r"$W$ (GeV), bin edges"); ax.set_ylabel(r"$E_{\mathrm{avail}}$ (GeV), bin edges")
        cb = fig.colorbar(im, ax=ax, pad=0.03, fraction=0.07)
        cb.set_label(clab, fontsize=7, labelpad=2 if ax is axs[1] else None)
        cb.ax.tick_params(labelsize=6.5)
    fig.savefig(out / "fig2_joint_localization.pdf", metadata=PDF_META); plt.close(fig)


WIDE_TEXT_PT = 8.2
WIDE_CELL_PT = 8.3
WIDE_MATH_PT = 8.7
WIDE_SCRIPT_BASE_PT = 12.4  # MathText applies its 0.7 scale to subscripts and superscripts.
WIDE_PANEL_PT = 9.0


def check_panel_letters(fig, letters):
    """Reject panel letters that touch plot rectangles, drawn ticks or unclipped data."""
    from matplotlib.collections import LineCollection

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    obstacles = []
    for ax in fig.axes:
        if not ax.get_visible():
            continue
        obstacles.append(("axes box", ax.bbox))
        if ax.axison:
            for axis in (ax.xaxis, ax.yaxis):
                if axis.get_visible():
                    for tick in axis._update_ticks():
                        for mark in (tick.tick1line, tick.tick2line):
                            if mark.get_visible() and mark.get_markersize() > 0:
                                obstacles.append(("tick mark", mark.get_window_extent(renderer)))
        for artist in (*ax.lines, *ax.patches, *ax.images, *ax.collections):
            if not artist.get_visible() or artist.get_clip_on():
                continue
            if isinstance(artist, LineCollection):
                pad = renderer.points_to_pixels(max(artist.get_linewidths()) / 2)
                for path in artist.get_paths():
                    if len(path.vertices):
                        obstacles.append(("unclipped line collection",
                                          path.get_extents(artist.get_transform()).padded(pad)))
            else:
                obstacles.append(("unclipped data", artist.get_window_extent(renderer)))

    for letter in letters:
        box = letter.get_window_extent(renderer)
        for name, extent in obstacles:
            if np.isfinite(extent.extents).all() and box.overlaps(extent):
                raise RuntimeError(f"Q11b panel letter {letter.get_text()} intersects a {name}")


def fig2_wide(z, out: Path):
    """Draw the joint maps side by side on a 7-inch PDF page."""
    ee, we, ratio, diff = joint_data(z)
    vmax = float(np.ceil(np.nanmax(np.abs(diff))))
    specs = (
        (ratio, 0.5, 1.5, "{:.2f}", "purity diagnostic /\nMINERvA Tune v1 prior", WIDE_TEXT_PT),
        (diff, -vmax, vmax, "{:.1f}",
         "purity diagnostic $-$ MINERvA Tune v1\nprior per cell " r"($10^{-40}$ cm$^2$/nucleon)", WIDE_SCRIPT_BASE_PT),
    )
    with plt.rc_context({"font.family": "DejaVu Serif", "mathtext.fontset": "cm", "pdf.fonttype": 42,
                         "font.size": WIDE_TEXT_PT, "xtick.labelsize": WIDE_TEXT_PT,
                         "ytick.labelsize": WIDE_TEXT_PT}):
        fig, axs = plt.subplots(1, 2, figsize=(7.0, 4.25), gridspec_kw={
            "left": 0.095, "right": 0.865, "bottom": 0.13, "top": 0.90, "wspace": 0.72})
        letters = []
        for ax, panel, (values, lo, hi, fmt, clab, label_pt) in zip(axs, ("(a)", "(b)"), specs):
            im = ax.pcolormesh(np.arange(len(we)), np.arange(len(ee)), values,
                               cmap="RdBu_r", vmin=lo, vmax=hi, shading="flat")
            for (i, j), value in np.ndenumerate(values):
                if np.isfinite(value):
                    label, color = joint_cell_text(value, fmt, lo, hi)
                    ax.text(j + 0.5, i + 0.5, label, ha="center", va="center", fontsize=WIDE_CELL_PT, color=color)
            ax.set_xticks(np.arange(len(we)), [f"{x:g}" for x in we])
            ax.set_yticks(np.arange(len(ee)), [f"{x:g}" for x in ee])
            ax.set_xlabel(r"$W$ (GeV), bin edges", fontsize=WIDE_MATH_PT)
            ax.set_ylabel(r"$E_{\mathrm{avail}}$ (GeV), bin edges", fontsize=WIDE_SCRIPT_BASE_PT)
            cb = fig.colorbar(im, ax=ax, pad=0.03, fraction=0.07)
            cb.set_label(clab, fontsize=label_pt, labelpad=2 if ax is axs[1] else None)
            letters.append(ax.annotate(panel, (0, 1), xycoords="axes fraction", xytext=(0, 5),
                                       textcoords="offset points", va="bottom", fontsize=WIDE_PANEL_PT))
        try:
            check_panel_letters(fig, letters)
            fig.savefig(out / "paper_fig2_joint_wide.pdf", metadata=PDF_META)
        finally:
            plt.close(fig)


def fig3(z, out: Path, name: str = "fig3_generator_context.pdf"):
    """The article's Fig. 3: unfolded E_avail and W projections (overflow bins omitted) with the four generator
    predictions, and the data-to-prediction ratio below each, so the quoted 7-39% shortfalls are visible."""
    ee, we = z["eavail_edges"], z["W_edges"]
    dea, dw = np.diff(ee)[:, None], np.diff(we)[None, :]
    fig, axs = plt.subplots(2, 2, figsize=(6.0, 4.1), sharex="col",
                            gridspec_kw={"height_ratios": [2.2, 1.0], "hspace": 0.06, "wspace": 0.48})
    ylab = r"cm$^2$ GeV$^{-1}$ nucleon$^{-1}$"
    for j, (edges, proj, lab, ytop) in enumerate((
            (ee, lambda a: (a * dw).sum(1), r"$E_{\mathrm{avail}}$ (GeV)", r"$d\sigma/dE_{\mathrm{avail}}$ (" + ylab + ")"),
            (we, lambda a: (a * dea).sum(0), r"$W$ (GeV)", r"$d\sigma/dW$ (" + ylab + ")"))):
        e = edges[:-1]                      # bin edges without the overflow bin
        c = 0.5 * (e[:-1] + e[1:])
        d = proj(z["hData2D"])[:-1]
        top, bot = axs[0, j], axs[1, j]
        for g in GENS:
            pg = proj(z[f"gen_{g}"])[:-1]
            top.stairs(pg, e, lw=1.4, color=COLORS[g], label=LABEL[g], baseline=None)
            bot.stairs(d / pg, e, lw=1.4, color=COLORS[g], baseline=None)
        top.plot(c, d, "o", color="#0b0b0b", ms=3.8, label="data (unfolded)", zorder=5)
        bot.axhline(1.0, color="0.5", lw=0.8)
        top.set_yscale("log"); top.set_ylabel(ytop)
        bot.set_ylabel("data / prediction"); bot.set_xlabel(lab)
        bot.set_ylim(0.8, 1.9)
    axs[0, 0].legend(frameon=False)
    fig.savefig(out / name, bbox_inches="tight", metadata=PDF_META); plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--values", type=Path, default=None, help="values.tex (its \\uqMedian is read, not drawn)")
    ap.add_argument("--fig2-wide", action="store_true", help="write only paper_fig2_joint_wide.pdf")
    a = ap.parse_args(argv)
    uq = None
    if a.values:
        m = re.search(r"\\newcommand\{\\uqMedian\}\{([^}]*)\}", a.values.read_text())
        uq = m.group(1) if m else None
    a.outdir.mkdir(parents=True, exist_ok=True)
    style()
    z = np.load(a.npz, allow_pickle=False)
    if a.fig2_wide:
        fig2_wide(z, a.outdir)
        print("wrote paper_fig2_joint_wide.pdf")
        return 0
    fig1(z, a.outdir, uq); fig2(z, a.outdir); fig3(z, a.outdir)
    print("wrote", sorted(p.name for p in a.outdir.glob("fig*.pdf")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
