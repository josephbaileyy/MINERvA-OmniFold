#!/usr/bin/env python3
"""Fig. 8 (fig:modedecomp, mode_decomp_mec_eavail_central.pdf) with a ratio panel (Q13, note-exec, 2026-12-16).

usage: python3 -I -B make_fig8_ratio.py --repo <worktree> --outdir <dir> --labels A|B
       (figvenv: python 3.11.2, matplotlib 3.10.8, the version the family4 pickles were written by)

1. Runs the installed recipe, note-figpass-20261119/tools/compose_family4.py, unchanged on the committed family4
   pickles (sha256-checked by restyle_family4.load), and takes its figure at its first savefig, before anything is
   written.
2. Removes the "MINERvA ME FHC, 1.06 x 10^21 POT" figure text. The installed recipe removes the same text after
   saving, with note-figround-20261121/tools/strip_stamp.py; here the artist is removed and must exist exactly once.
3. Reads the producer's arrays from the figure: the refined 3D points (the ErrorbarContainer "unfolded data"), the
   GENIE CV as the bottom of the "data - GENIE-CV" outline (compose_family4 proves it equals Fig. 21's CV bars), and
   the Valencia MEC addition (compose_family4's copied
   rectangles). It refuses unless:
   - the points sit at the log's bin centres, every outline and MEC bar lies inside its bin, and the MEC bars start
     at the CV;
   - every plotted bin's data, CV and MEC round to f_redraw3d.log's modedecomp and mec tables (RE-1 run 2, P3; the
     log is opened only at its pinned sha256) at the log's printed precision. The log's "CV+MEC" column is mec_tot,
     a separate Default+CCMEC run; the figure stacks mec_only on the CV, so the lower panel divides by the plotted
     CV + mec_only, the tops of the orange bars.
4. Adds a lower panel on the same 0-3 GeV axis: the refined 3D result divided by GENIE (dark grey) and by
   GENIE + Valencia MEC (orange), with a unity line. The points sit at the bin centres; the two series are drawn
   OFFSET_PT points left and right by a display translation, and the data stay at the centres. The upper panel's
   artists are unchanged; its x tick labels and x label move to the lower panel.
5. Labels: A keeps the units on the axes, with every axis label at SCRIPT pt (scripts at >= 8 pt); B draws plain-text
   axis labels at the figure's label size, and the units go to the caption.
6. Lays the figure out at fixed inch positions, rebuilds the figure legend with the two ratio entries (3 x 3), checks
   that every text lies inside the canvas, and saves fig8_ratio.pdf, .png and fig8_ratio_data.json.
"""
import argparse
import hashlib
import json
import re
import runpy
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.transforms import ScaledTranslation  # noqa: E402

METHODS = "docs/orchestration/state/2d-closeout/stageF/methods"
COMPOSE = f"{METHODS}/note-figpass-20261119/tools/compose_family4.py"
PICKLES = f"{METHODS}/note-figstyle-20261113/runs/family4/pickles"
LOG = f"{METHODS}/re1/run2/f/new/f_redraw3d.log"
LOG_SHA = "d6a6fafbbe546226086bcb3b090f4cbf1c61213d04e4aaf870e4108edf84df57"   # check_sec4 Q2_LOG_SHA
STAMP = r"MINERvA ME FHC, $1.06\times10^{21}$ POT"
DATA, CV_MODES = "unfolded data", ("GENIE-CV QE", "GENIE-CV RES", "GENIE-CV DIS", "GENIE-CV COH")
GAP = "data $-$ GENIE-CV (2p2h-shaped gap)"
MEC = "+ Valencia MEC (2p2h)"
XMAX = 3.0

W_IN = 6.5
SCRIPT = 12.0          # Q11 floor for text with scripts: a 0.7 script is then >= 8 pt
PLAIN_LABEL = 9.3      # restyle_family4's SIZE_LABEL, the installed figure's axis labels
OFFSET_PT = 2.5
R_YLIM, R_YTICKS = (0.85, 1.45), (0.9, 1.0, 1.1, 1.2, 1.3, 1.4)
GENIE_GREY = "0.30"
M_H, R_H = 1.80, 0.80   # in: the upper and ratio panels' heights (labels B, 3.885 in; README.md: 3.585 in keeps 28 pp
#                          but cramps the ratio panel's ticks, so 29 pp per director-note's 12-17 rule)
# labels B drops the unit from the axis; the caption carries it, so the run stops unless the replaced label is this one
UNIT_YLABEL = "$d\\sigma/dE_{\\rm avail}$\n($10^{-38}$ cm$^2$/GeV/nucleon)"
UNIT_CAPTION = r"$10^{-38}\,\mathrm{cm}^2$ per GeV per nucleon"   # the caption's wording of UNIT_YLABEL's unit
LINESPACING = 1.45   # two-line axis labels: no two text spans may intersect (checks_q12.py pdftext)


def log_tables(repo):
    raw = (repo / LOG).read_bytes()
    if hashlib.sha256(raw).hexdigest() != LOG_SHA:
        raise SystemExit("fig8: f_redraw3d.log is not the pinned one")
    s = raw.decode()
    md = s.split("===== modedecomp =====", 1)[1].split("[integrated", 1)[0]
    mec = s.split("===== mec =====", 1)[1].split("[integrated", 1)[0]
    rmd = re.findall(r"^\s+(\d)\s+\[([0-9.]+),([0-9.]+)\)\s+(\S+)\s+(\S+)\s", md, re.M)
    rmec = re.findall(r"^\s+(\d)\s+\[\s*([0-9.]+),\s*([0-9.]+)\)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s", mec, re.M)
    if len(rmd) != 7 or len(rmec) != 7:
        raise SystemExit(f"fig8: log tables have {len(rmd)} / {len(rmec)} rows, want 7 / 7")
    return ([(float(a), float(b), d, c) for _, a, b, d, c in rmd],
            [(float(a), float(b), d, c, cm, m) for _, a, b, d, c, cm, m in rmec])


def take_figure(repo):
    got = {}

    def cap(self, *a, **k):
        got.setdefault("fig", self)
    old = Figure.savefig
    Figure.savefig = cap
    argv = sys.argv
    try:
        sys.argv = ["compose_family4.py", str(repo / PICKLES), str(Path.cwd() / "compose-unwritten")]
        runpy.run_path(str(repo / COMPOSE), run_name="__main__")
    finally:
        Figure.savefig, sys.argv = old, argv
    return got["fig"]


def arrays(fig, md):
    """The plotted bins (x < XMAX): edges from the log, the refined 3D points, the CV and the MEC addition."""
    ax = fig.axes[0]
    cont = {c.get_label(): c for c in ax.containers}
    for need in CV_MODES + (GAP, DATA):
        if need not in cont:
            raise SystemExit(f"fig8: no container {need!r}")
    edges = [(a, b) for a, b, _, _ in md if b <= XMAX + 1e-12]
    n = len(edges)
    lo, hi = np.array([e[0] for e in edges]), np.array([e[1] for e in edges])
    line = cont[DATA].lines[0]
    xd, yd = np.asarray(line.get_xdata(), float), np.asarray(line.get_ydata(), float)
    sel = xd < XMAX
    xd, yd = xd[sel], yd[sel]
    if len(xd) != n or not np.allclose(xd, (lo + hi) / 2, rtol=0, atol=1e-12):
        raise SystemExit(f"fig8: refined 3D points at {xd}, the log's bin centres {(lo + hi) / 2}")
    # the CV is the bottom of the data - GENIE-CV outline: compose_family4 proves it equals Fig. 21's CV bars
    # (relative 1e-12). The four plotted GENIE modes need not sum to it (GENIE's other channels are not drawn).
    gap = sorted(cont[GAP].patches, key=lambda r: r.get_x())
    if len(gap) != n:
        raise SystemExit(f"fig8: {len(gap)} outline bars for {n} plotted bins")
    for r, a, b in zip(gap, lo, hi):
        if not (a - 1e-12 <= r.get_x() and r.get_x() + r.get_width() <= b + 1e-12):
            raise SystemExit(f"fig8: outline bar at {r.get_x()} is not inside [{a}, {b})")
    cv = np.array([r.get_y() for r in gap])
    modes = np.sum([[r.get_height() for r in sorted(cont[m].patches, key=lambda r: r.get_x())][:n] for m in CV_MODES],
                   axis=0)
    if np.any(modes > cv * (1 + 1e-12)):
        raise SystemExit("fig8: the plotted GENIE modes exceed the CV")
    contained = {id(p) for c in ax.containers for p in getattr(c, "patches", [])}
    first = [p for p in ax.patches if p.get_label() == MEC]
    if len(first) != 1:
        raise SystemExit(f"fig8: {len(first)} patches labelled {MEC!r}")
    fc = first[0].get_facecolor()
    mecr = sorted((p for p in ax.patches if id(p) not in contained and isinstance(p, Rectangle)
                   and p.get_facecolor() == fc), key=lambda r: r.get_x())
    mec = np.zeros(n)
    for p in mecr:
        k = [i for i in range(n) if lo[i] - 1e-12 <= p.get_x() and p.get_x() + p.get_width() <= hi[i] + 1e-12]
        if len(k) != 1 and p.get_x() < XMAX:
            raise SystemExit(f"fig8: MEC bar at {p.get_x()} lies in {len(k)} plotted bins")
        if k:
            if abs(p.get_y() / cv[k[0]] - 1) > 1e-12:
                raise SystemExit(f"fig8: MEC bar in bin {k[0]} does not start at the CV")
            mec[k[0]] += p.get_height()
    return ax, lo, hi - lo, xd, yd, cv, mec, first[0]


def check_log(lo, wd, yd, cv, mec, md, mc):
    for i in range(len(lo)):
        _, _, d, c = md[i]
        if f"{yd[i]:.3e}" != d or f"{cv[i]:.3e}" != c:
            raise SystemExit(f"fig8: bin {i}: data {yd[i]:.3e} / CV {cv[i]:.3e} vs modedecomp {d} / {c}")
        _, _, d2, c2, cm2, m2 = mc[i]
        # the log's "CV+MEC" column is mec_tot, the separate Default+CCMEC GENIE run (compare_mec_eavail.py:58); the
        # figure stacks mec_only on the CV (:103-106), so the MEC bars are checked against the MEC column only
        if f"{yd[i]:.2e}" != d2 or f"{cv[i]:.2e}" != c2 or f"{mec[i]:.1e}" != m2:
            raise SystemExit(f"fig8: bin {i}: data/CV/MEC {yd[i]:.2e} {cv[i]:.2e} {mec[i]:.1e} vs mec {d2} {c2} {m2}")


def inside(fig):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    undrawn = set()   # tick labels of ticks outside the view interval keep a Text but are not drawn
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            lo, hi = sorted(axis.get_view_interval())
            for tick, loc in zip(axis.get_major_ticks(), axis.get_majorticklocs()):
                if not (lo - 1e-9 * abs(hi - lo) <= loc <= hi + 1e-9 * abs(hi - lo)):
                    undrawn |= {id(tick.label1), id(tick.label2)}
    for t in fig.findobj(plt.Text):
        if not t.get_visible() or not t.get_text().strip() or id(t) in undrawn:
            continue
        bb = t.get_window_extent(r)
        if bb.x0 < -0.5 or bb.y0 < -0.5 or bb.x1 > W + 0.5 or bb.y1 > H + 0.5:
            raise SystemExit(f"fig8: text {t.get_text()!r} leaves the canvas: {bb.bounds}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--labels", choices=("A", "B"), required=True)
    a = ap.parse_args()
    repo, out = Path(a.repo).resolve(), Path(a.outdir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    md, mc = log_tables(repo)
    fig = take_figure(repo)
    st = [t for t in fig.texts if t.get_text() == STAMP]
    if len(st) != 1 or len(fig.texts) != 1:
        raise SystemExit(f"fig8: figure texts {[t.get_text() for t in fig.texts]}, want the stamp once")
    st[0].remove()
    ax, lo, wd, xd, yd, cv, mec, mec_patch = arrays(fig, md)
    check_log(lo, wd, yd, cv, mec, md, mc)
    keep = np.ones(len(lo), bool)
    r_cv, r_mec = yd / cv, yd / (cv + mec)
    xc = xd

    # layout, in inches (left, bottom, width, height); the legend band is restyle_family4's rule
    leg = fig.legends[0]
    handles, labels = list(leg.legend_handles), [t.get_text() for t in leg.get_texts()]
    # the old legend's proxy for the refined 3D ErrorbarContainer does not draw again; give the container itself
    k = [i for i, t in enumerate(labels) if t == "refined 3D (this work)"]
    if len(k) != 1:
        raise SystemExit(f"fig8: legend entries {labels}")
    handles[k[0]] = next(c for c in ax.containers if c.get_label() == DATA)
    leg_fs = leg.get_texts()[0].get_fontsize()
    leg.remove()
    tick_fs = ax.get_xticklabels()[0].get_fontsize()
    lab_fs = SCRIPT if a.labels == "A" else PLAIN_LABEL
    rows = 3
    band = rows * 1.45 * leg_fs / 72 + 0.06
    left = 0.98 if a.labels == "A" else 0.86
    right = 0.12
    r_bot = band + 0.20 + 0.16 + lab_fs / 72 * 1.25
    r_h, gap, m_h, top = R_H, 0.07, M_H, 0.12
    H = r_bot + r_h + gap + m_h + top
    fig.set_size_inches(W_IN, H)
    wid = W_IN - left - right
    ax.set_position([left / W_IN, (r_bot + r_h + gap) / H, wid / W_IN, m_h / H])
    rax = fig.add_axes([left / W_IN, r_bot / H, wid / W_IN, r_h / H], sharex=ax)

    # the upper panel's x tick labels and label move down
    xlabel_math = ax.get_xlabel()
    ax.set_xlabel("")
    ax.tick_params(axis="x", labelbottom=False)
    for side in ("top", "right"):
        rax.spines[side].set_visible(ax.spines[side].get_visible())
    rax.tick_params(axis="both", which="both", direction=ax.xaxis.get_tick_params().get("direction", "out"),
                    labelsize=tick_fs)
    rax.set_xlim(ax.get_xlim())
    rax.set_ylim(*R_YLIM)
    rax.set_yticks(R_YTICKS)
    rax.axhline(1.0, color="0.55", lw=0.8, zorder=1)
    ms = cont_ms = None
    dl = next(c for c in ax.containers if c.get_label() == DATA).lines[0]
    ms = dl.get_markersize()
    tr = rax.transData
    off = lambda pt: tr + ScaledTranslation(pt / 72, 0, fig.dpi_scale_trans)  # noqa: E731
    mec_fc, mec_ec = mec_patch.get_facecolor(), mec_patch.get_edgecolor()
    l1, = rax.plot(xc, r_cv, ls="none", marker="o", ms=ms, color=GENIE_GREY, transform=off(-OFFSET_PT), zorder=3,
                   label="refined 3D / GENIE")
    l2, = rax.plot(xc, r_mec, ls="none", marker="o", ms=ms, mfc=mec_fc[:3], mec=GENIE_GREY if mec_ec[3] == 0 else
                   mec_ec, mew=0.6, transform=off(+OFFSET_PT), zorder=3, label="refined 3D / (GENIE + MEC)")
    if a.labels == "A":
        ax.set_ylabel(ax.get_ylabel(), fontsize=SCRIPT)
        rax.set_xlabel(xlabel_math, fontsize=SCRIPT)
        rax.set_ylabel("refined 3D\n/ prediction", fontsize=SCRIPT)
    else:
        if ax.get_ylabel() != UNIT_YLABEL:
            raise SystemExit(f"fig8: upper y label {ax.get_ylabel()!r}, want {UNIT_YLABEL!r} (the caption's unit)")
        ax.set_ylabel("Cross section", fontsize=PLAIN_LABEL)
        rax.set_xlabel("Available energy (GeV)", fontsize=PLAIN_LABEL)
        rax.set_ylabel("refined 3D\n/ prediction", fontsize=PLAIN_LABEL)
    for t in (ax.yaxis.label, rax.yaxis.label, rax.xaxis.label):
        t.set_fontfamily("serif")
        t.set_math_fontfamily("cm")
        t.set_linespacing(LINESPACING)
    for t in rax.get_xticklabels() + rax.get_yticklabels():
        t.set_fontfamily("serif")
    fig.align_ylabels([ax, rax])
    fig.legend(handles + [l1, l2], labels + ["refined 3D / GENIE", "refined 3D / (GENIE + MEC)"], loc="lower center",
               ncol=3, frameon=False, fontsize=leg_fs, bbox_to_anchor=(0.5, 0.0), handlelength=1.6, columnspacing=1.0)
    inside(fig)
    fig.savefig(out / "fig8_ratio.pdf")
    fig.savefig(out / "fig8_ratio.png", dpi=200)
    rec = {"labels": a.labels, "size_in": [W_IN, round(H, 4)], "log": LOG, "log_sha256": LOG_SHA,
           "replaced_ylabel": UNIT_YLABEL if a.labels == "B" else None,
           "caption_unit": UNIT_CAPTION if a.labels == "B" else None,
           "bins": [[float(x), float(x + w)] for x, w in zip(lo[keep], wd[keep])],
           "refined3d": [float(v) for v in yd[keep]], "genie_cv": [float(v) for v in cv[keep]],
           "valencia_mec": [float(v) for v in mec[keep]],
           "ratio_genie": [float(v) for v in r_cv], "ratio_genie_mec": [float(v) for v in r_mec],
           "plotted_ratio_genie": [float(v) for v in l1.get_ydata()],
           "plotted_ratio_genie_mec": [float(v) for v in l2.get_ydata()]}
    if rec["plotted_ratio_genie"] != rec["ratio_genie"] or rec["plotted_ratio_genie_mec"] != rec["ratio_genie_mec"]:
        raise SystemExit("fig8: the plotted ratios are not the computed ones")
    (out / "fig8_ratio_data.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"fig8: labels {a.labels}, {W_IN} x {H:.3f} in; ratio/GENIE " + ", ".join(f"{v:.3f}" for v in r_cv)
          + "; ratio/(GENIE+MEC) " + ", ".join(f"{v:.3f}" for v in r_mec))


if __name__ == "__main__":
    main()
