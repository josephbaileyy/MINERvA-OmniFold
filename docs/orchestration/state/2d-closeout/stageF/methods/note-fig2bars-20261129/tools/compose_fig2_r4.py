#!/usr/bin/env python3
"""Fig. 2 (fig:xsec: MEFHC_5iter_xsec_proj_pt, _proj_pz): covariance bars (Joseph's option (A) with plain ratio panels,
2026-11-29, via the director; note-fig2bars-20261129).

usage (as compose_fig2_r3.py: under remap_anc.py, optionally capture_palette.py, in figenv/rootmpl3108):
  FIG2_R4_JSON=<record.json> FIG2_R3_JSON=<r3 record> FIG2_ROUND_JSON=<r2 record> \
    python3 remap_anc.py <anc> compose_fig2_r4.py <xsec = tier1/units/e/er.root> <anc> <out>
V(2D) and our grid are read from this checkout: fd/receipts-cov2d/g2r/re2shapes/run2/g2r/outA/cov2d_Q_205.npz (byte-
equal in Q, x and cells to the deposit draft's result_2d.npz) and ibu-chi2-20261123/tier1/units/old/er.root.

Runs note-figround3-20261121/tools/compose_fig2_r3.py (the installed recipe) unchanged, with one more wrapper under it,
so at each projection's first save, after every earlier edit:
- upper panel, this work: the vertical bars (and their caps) become sqrt(diag(J V(2D) Jᵀ)) from fig2bars_lib.our_bars:
  V(2D) = cov2d_Q_205.npz's Q on its 205 cells (V_prior is not read); p∥ exact; in pT the bins with a moved edge take
  V(2D)'s fractional σ from the our-edge bin, applied to E's value, the others exact;
- upper panel, published: bars from TotalCovariance projected with the published J and widths
  (fig2bars_lib.published_bars; compare_to_paper_fullcov's tmatrix_to_numpy and flatten_th2d, reported_cells'
  th2d_edges), drawn as a new errorbar with no marker, in the published points' colour, under this work's bars;
- the presentation Joseph approved on 2026-11-29 (codex-school2's three suggestions, via the director):
  - side by side in the upper panels: MINERvA's markers and bars drawn OFFSET_PT points left of the bin centre, ours
    OFFSET_PT points right, by a display translation (matplotlib ScaledTranslation). The x data stay exactly the bin
    centres. A fixed display offset, not codex's 10% of the bin width: on these linear axes 10% is 0.15-0.4 pt in 22 of
    the 30 bins, a fraction of the 2.2 pt marker (the director's ruling (i));
  - ours as open red circles; the upper horizontal (bin-width) bars and their caps removed; the ratio panels keep
    their points centred with their bin-width spans;
  - the solid blue prior drawn PRIOR_LW points wide under the DASHED_LW-point dashed black published prediction, so
    the blue shows; the legend reads "Tune v1 (OmniFold prior)" and "Tune v1 (published prediction)";
- Joseph's option (ii) of 2026-11-29 (via the director), after the legend preview: codex-school2's sizing (markers
  MS_THIS and MS_PUB, OFFSET_PT 1.5, the prior PRIOR_LW, a grey unity line); p∥ on a log axis with Fig. 19's range and
  ticks (the upper and ratio panels share it); no legend in the axes, which on the log axis has no clean place (every
  location covers plotted vertices). The legend is its own file, LEGEND_FILE.pdf (and .png): a frameless 2x2 strip on
  a page exactly \\textwidth wide, which the note sets at width=\\textwidth above the two panels, so it prints 1:1;
  its font is the panels' legend size times the p∥ page's print scale (0.49\\textwidth over the saved p∥ PDF's
  MediaBox width), so it prints at the size the panels' text prints at;
- ratio panel: central values only; the vertical bars and their caps are removed. The y range is
  compose_fig2_pubratio.py's rule with the points only (fig2bars_lib.ratio_half_range); if that equals the current
  range, nothing else changes.
Every input is pinned by sha256 (PIN). Checks (each failure stops the run, exit 1 with "r4: ..."):
- the markers: this work's points equal J_E x_E to 1e-12, the published points J_pub x_pub to 1e-12, both at the bin
  centres of E's grid;
- the positive controls: the width-weighted total's fractional σ rounds to values.tex's \\uqIntegral (V(2D)) and
  \\uqPaperIntegral (published), at its printed precision;
- full/diag > 1 in every bin of both panels' bars (recorded);
- the upper panel's top (the director's ruling 2): the producer's own rule, 1.05 x the largest plotted value
  (plot_2d_cross_section.py autoscales with set_ylim(bottom=0)), must reproduce the current top to 1e-12 before the
  edit; after it, the top is 1.05 x the new largest value (bar ends included), and every bar end must lie in the range;
- every artist present before keeps its data (x and y), except this work's upper vertical bars and their two y caps
  (changed), this work's upper horizontal bars and two x caps (removed) and the ratio panel's vertical bars and their
  two y caps (removed); the only new artists are the published bars. Each offset artist's drawn position is checked to
  be its data position plus exactly ±OFFSET_PT points in x and 0 in y;
- r3's legend check (the legend covers no plotted vertex), extended to bar segments; r3's text-overlap check;
- no glyph off the page. The page is the saved one (savefig bbox_inches="tight"), which on the installed figure
  already reaches past the canvas: three labels of the pT figure and two of the p∥ figure lie partly outside the
  canvas, inside the page. So: every drawn text inside the tight bounding box; no text outside the canvas that was
  not already there, at the same place; and the tight bounding box unchanged by the edit
  (page_ok: in the log p∥ figure the width may change, x0, y0 and the height may not; the director's rule).
"""
import json
import os
import re
import runpy
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
METHODS = HERE.parents[1]
REPO = HERE.parents[7]
sys.path.insert(0, str(METHODS / "note-figpass-20261119/tools"))
import compose_tier2 as ct  # noqa: E402
sys.path.insert(0, str(HERE))
import fig2bars_lib as L  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import StepPatch  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from matplotlib.transforms import ScaledTranslation  # noqa: E402

PROJ = ("MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz")
R3 = METHODS / "note-figround3-20261121/tools/compose_fig2_r3.py"
PAPER = "cov_ptpl_minerva_inclusive_6GeV.root"
PIN = {
    "e": "5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780",          # tier1/units/e/er.root (E, Fig. 2's markers)
    "old": "13cf436d982384d9ea437adbdf7cf08195ea372790df16554a52fbd6d4beb3b4",      # tier1/units/old/er.root (our grid, the grid V(2D) is on)
    "v2d": "ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295",      # cov2d_Q_205.npz (Q = V(2D))
    "paper": "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3",  # cov_ptpl_minerva_inclusive_6GeV.root (remap_anc.COV_SHA)
}
PUB_CAP_SCALE = 1.6   # the published bars' caps are 1.6 times this work's
# codex-school2's sizing, adopted by the director for Joseph's legend preview (2026-11-29): markers 3.5-4 pt, offset
# ±1.5 pt, the blue prior 1.6 pt under the 0.9 pt dashed black, a grey unity line in the ratio panels
OFFSET_PT = 1.5       # side-by-side display offset of each series from the bin centre (points); 1.2 under ruling (i)
MS_THIS, MS_PUB = 4.0, 3.5   # upper-panel marker sizes (points): this work's open circle, the published square
PRIOR_LW, DASHED_LW = 1.6, 0.9   # the prior's step width, under the dashed published prediction's (checked to be 0.9)
UNITY_GREY = "0.5"    # the ratio panels' dashed line at 1
# Joseph's option (ii), 2026-11-29: no legend in the axes; one frameless 2x2 legend strip, its own file, at \textwidth
TEXTWIDTH_IN = 6.5    # letter paper, preamble.tex's geometry margin=1in
PANEL_FRAC = 0.49     # sec3_twod.tex: each projection at width=0.49\textwidth
LEGEND_FILE = "MEFHC_5iter_xsec_proj_legend"   # installed beside the panels; the note sets it at width=\textwidth
LEGEND_PAD_IN = 0.02  # the legend page's pad above and below the legend (inches)
# the log p∥ axis (Joseph, 2026-11-29, "lets try log for both fig 2 and fig 12", via the director): the p∥ figure's
# upper and ratio panels share one log x axis, with the x range and major ticks of Fig. 19's p∥ panel
# (note-fig18-20261121/tools/compose_fig18.py: PANELS' p∥ range and LOG_TICKS, read from its source, not copied)
LOG_PZ = True
FIG19 = METHODS / "note-fig18-20261121/tools/compose_fig18.py"
LEGEND_BEFORE = ["This work (OmniFold)", "Published (PRD 104, 092007)", "MINERvA Tune v1 prior",
                 "MINERvA Tune v1\npublished prediction"]
LEGEND_AFTER = ["This work (OmniFold)", "Published (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
                "Tune v1 (published prediction)"]
DONE = {}
LEG = {}


def stop(msg):
    raise SystemExit(f"r4: {msg}")


def macro(name):
    t = (REPO / "docs/analysis-note/values.tex").read_text()
    m = re.findall(r"\\newcommand\{\\%s\}\{([0-9.]+)\}" % name, t)
    if len(m) != 1:
        stop(f"values.tex defines \\{name} {len(m)} times")
    return m[0]


argv = sys.argv[1:]
if len(argv) != 3:
    stop("usage: compose_fig2_r4.py <xsec> <anc> <out>")
XSEC, ANC = Path(argv[0]), Path(argv[1])
PATHS = {"e": XSEC, "old": REPO / "docs/orchestration/state/ibu-chi2-20261123/tier1/units/old/er.root",
         "v2d": REPO / ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/"
                        "re2shapes/run2/g2r/outA/cov2d_Q_205.npz"),
         "paper": ANC / PAPER}
def drawn_xticks(ax):
    """The drawn x tick labels of ax (r3's filter: a tick label counts only if drawn)."""
    return [tk.label1.get_text() for tk in ax.xaxis._update_ticks() if tk.label1.get_visible() and tk.label1.get_text()]


def fig19_log_axis():
    """(x range, major ticks) of Fig. 19's p∥ panel, from compose_fig18.py's literals."""
    import ast
    vals = {}
    for n in ast.parse(FIG19.read_text()).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and getattr(n.targets[0], "id", None) in ("PANELS", "LOG_TICKS"):
            vals[n.targets[0].id] = ast.literal_eval(n.value)
    logs = [pn for pn in vals.get("PANELS", ()) if pn[4] == "log"]
    if len(logs) != 1 or "LOG_TICKS" not in vals or "p_\\parallel" not in logs[0][0]:
        stop(f"{FIG19.name}: no single log p∥ panel with LOG_TICKS")
    return tuple(float(v) for v in logs[0][3]), tuple(float(v) for v in vals["LOG_TICKS"])


HEADROOM = 1.05       # plot_2d_cross_section.py's autoscale margin (0.05 of [0, max]), confirmed on the current figure
for k, p in PATHS.items():
    if not p.is_file():
        stop(f"input {k} ({p}) is missing")
    if L.sha256(p) != PIN[k]:
        stop(f"input {k} ({p}) is not {PIN[k]}")


def inputs():
    """Everything the bars need, read once at the first save (the producers have imported ROOT and the loaders)."""
    import ROOT
    sys.path.insert(0, str(REPO / "2d-unfolding"))
    sys.path.insert(0, str(REPO / "2d-unfolding/uq"))
    import compare_to_paper_fullcov as cpf
    from reported_cells import th2d_edges

    def ours(path):
        f = ROOT.TFile.Open(str(path))
        h = f.Get("hXSec2D")
        pt, pz = th2d_edges(h)
        v = cpf.flatten_ours(h)
        f.Close()
        return np.asarray(pt, float), np.asarray(pz, float), v

    z = np.load(PATHS["v2d"])
    cells, x, V = z["cells"], z["x"], z["Q"]
    opt, opz, vo = ours(PATHS["old"])
    ept, epz, ve = ours(PATHS["e"])
    off = np.setdiff1d(np.arange(224), cells)
    if np.any(ve[off] != 0) or np.any(vo[off] != 0):
        stop("an unreported cell is nonzero in an er.root")
    if np.max(np.abs(vo[cells] / x - 1)) > 1e-9:
        stop("units/old/er.root's cells are not V(2D)'s x (the pairing of V with its cells)")
    f = ROOT.TFile.Open(str(PATHS["paper"]))
    T = cpf.tmatrix_to_numpy(f.Get("TotalCovariance"))
    S = cpf.tmatrix_to_numpy(f.Get("StatOnlyCovariance"))
    h = f.Get("pt_pl_cross_section")
    data_v = cpf.flatten_th2d(h)
    ppt, ppz = (np.asarray(a, float) for a in th2d_edges(h))
    f.Close()
    mask = np.diag(S) > 0
    if int(mask.sum()) != 205 or not np.array_equal(np.where(mask)[0], np.sort(cells)):
        stop("the published reported mask is not V(2D)'s 205 cells")
    ctl = {"uqIntegral": (L.integral_frac(cells, x, V, opt, opz), macro("uqIntegral")),
           "uqPaperIntegral": (L.integral_frac(np.where(mask)[0], data_v[mask], T[np.ix_(mask, mask)], ppt, ppz),
                               macro("uqPaperIntegral"))}
    for k, (val, printed) in ctl.items():
        nd = len(printed.split(".")[1]) if "." in printed else 0
        if f"{100 * val:.{nd}f}" != printed:
            stop(f"positive control {k}: {100 * val:.4f}% does not print as {printed}")
    out = {"controls": {k: {"value_percent": 100 * v, "printed": p} for k, (v, p) in ctl.items()}, "axes": {}}
    for axis in ("pt", "pz"):
        o = L.our_bars(axis, cells, x, V, opt, opz, cells, ve[cells], ept, epz)
        p = L.published_bars(axis, data_v, mask, T, ppt, ppz)
        for name, r in (("ours", o["full_over_diag"]), ("published", p["full_over_diag"])):
            if not np.all(r > 1):
                stop(f"{axis} {name}: full/diag is not > 1 in every bin ({r.min():.3f})")
        out["axes"][axis] = {"ours": o, "pub": p, "edges": (ept if axis == "pt" else epz)}
    return out


IN = {}


def state(fig):
    """id(artist) -> (axes index, kind, bytes of its data), for every child of every axes that draws data."""
    s = {}
    for i, ax in enumerate(fig.axes):
        for a in ax.get_children():
            if isinstance(a, Line2D):
                s[id(a)] = (i, "line", np.asarray(a.get_xydata(), float).tobytes(), a)
            elif isinstance(a, LineCollection):
                s[id(a)] = (i, "lc", b"".join(np.asarray(g, float).tobytes() for g in a.get_segments()), a)
            elif isinstance(a, StepPatch):
                d = a.get_data()
                s[id(a)] = (i, "step", np.asarray(d.values, float).tobytes() + np.asarray(d.edges, float).tobytes(), a)
    return s


def texts_and_overlaps(fig, top, rend):
    """r3's text-overlap check, verbatim in substance."""
    tl, dr = set(), set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            for tk in axis.get_major_ticks() + axis.get_minor_ticks():
                tl.update((id(tk.label1), id(tk.label2)))
            for tk in axis._update_ticks():
                dr.update(id(lab) for lab in (tk.label1, tk.label2) if lab.get_visible())
    ts = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text() and (id(t) not in tl or id(t) in dr)]
    lg = top.get_legend()
    legt = set(id(t) for t in lg.get_texts()) if lg else set()
    bbs = [(t, t.get_window_extent(rend)) for t in ts]
    ov = [(a.get_text(), b.get_text()) for i, (a, ba) in enumerate(bbs) for b, bb in bbs[i + 1:]
          if ba.overlaps(bb) and not (id(a) in legt and id(b) in legt)]
    return bbs, ov


def legend_hits(top, rend):
    """r3's legend check, with bar segments and caps counted as plotted vertices."""
    leg = top.get_legend()
    if leg is None:
        return 0
    lb = leg.get_window_extent(rend)
    pts = []
    for a in top.get_children():
        if not a.get_visible():
            continue
        if isinstance(a, Line2D) and a.get_transform().contains_branch_seperately(top.transData)[0]:
            pts.append(a.get_transform().transform(np.asarray(a.get_xydata(), float)))
        elif isinstance(a, LineCollection):
            for g in a.get_segments():
                pts.append(a.get_transform().transform(np.asarray(g, float)))
        elif isinstance(a, StepPatch):
            d = a.get_data(); e, v = np.asarray(d.edges, float), np.asarray(d.values, float)
            pts.append(top.transData.transform(np.column_stack([np.repeat(e, 2)[1:-1], np.repeat(v, 2)])))
    return sum(int(((p[:, 0] >= lb.x0) & (p[:, 0] <= lb.x1) & (p[:, 1] >= lb.y0) & (p[:, 1] <= lb.y1)).sum())
               for p in pts)


def ymax(ax):
    """The largest plotted y on ax: lines in data coordinates, bar segments, steps."""
    m = -np.inf
    for a in ax.get_children():
        if isinstance(a, Line2D) and a.get_transform().contains_branch_seperately(ax.transData)[1]:
            y = np.asarray(a.get_ydata(), float)
            if y.size:
                m = max(m, float(np.max(y)))
        elif isinstance(a, LineCollection):
            for g in a.get_segments():
                m = max(m, float(np.max(np.asarray(g, float)[:, 1])))
        elif isinstance(a, StepPatch):
            m = max(m, float(np.max(np.asarray(a.get_data().values, float))))
    return m


def off_canvas(fig, rend):
    """(string, rounded extent) of each DRAWN text (r3's filter: tick labels only if drawn) partly outside the
    canvas."""
    W, H = fig.bbox.width, fig.bbox.height
    bbs, _ = texts_and_overlaps(fig, fig.axes[0], rend)
    return [(t.get_text(), tuple(round(v, 6) for v in b.bounds)) for t, b in bbs
            if b.x0 < 0 or b.y0 < 0 or b.x1 > W or b.y1 > H]


def split_caps(caps):
    """errorbar's caplines: two x caps ('|') and two y caps ('_')."""
    xc = [c for c in caps if c.get_marker() == "|"]
    yc = [c for c in caps if c.get_marker() == "_"]
    if len(xc) != 2 or len(yc) != 2 or len(caps) != 4:
        stop(f"caps are not two '|' and two '_': {[c.get_marker() for c in caps]}")
    return xc, yc


def fix(fig, stem):
    if not IN:
        IN.update(inputs())
    axis = "pt" if stem.endswith("_pt") else "pz"
    A = IN["axes"][axis]
    if len(fig.axes) != 2:
        stop(f"{stem}: {len(fig.axes)} axes")
    top, bot = fig.axes
    fig.canvas.draw(); rend = fig.canvas.get_renderer()
    tight0 = fig.get_tightbbox(rend).bounds
    off0 = off_canvas(fig, rend)
    before = state(fig)
    lo, hi0 = top.get_ylim()
    m0 = ymax(top)
    if lo != 0 or abs(hi0 / (HEADROOM * m0) - 1) > 1e-12:
        stop(f"{stem}: the producer's top rule does not reproduce the current range ({lo}, {hi0}) from max {m0}")
    edges = np.asarray(A["edges"], float); cen = 0.5 * (edges[:-1] + edges[1:])
    # --- this work, upper panel
    xf, f, _xe, _ye, c = ct.eb(top, ct.THIS)
    o = A["ours"]
    if not (np.allclose(xf, cen, rtol=0, atol=1e-12) and np.max(np.abs(f / o["y_e"] - 1)) <= 1e-12):
        stop(f"{stem}: this work's markers are not J_E x_E at E's bin centres")
    _line, caps, cols = c.lines
    if len(cols) != 2:
        stop(f"{stem}: this work's errorbar has {len(cols)} bar collections")
    vy = cols[1]
    if not all(abs(g[0][0] - g[1][0]) < 1e-12 for g in vy.get_segments()):
        stop(f"{stem}: this work's second bar collection is not the vertical one")
    s = o["sigma"]
    vy.set_segments([np.array([[cen[i], f[i] - s[i]], [cen[i], f[i] + s[i]]]) for i in range(len(f))])
    xc, yc = split_caps(caps)
    for cp in yc:
        y0 = np.asarray(cp.get_ydata(), float)
        cp.set_ydata(np.where(y0 < f, f - s, f + s))
    changed = {id(vy), id(yc[0]), id(yc[1])}
    # side by side: no upper x-bars, open circles, a display offset to the right
    hx = cols[0]
    if not all(abs(g[0][1] - g[1][1]) < 1e-300 for g in hx.get_segments()):
        stop(f"{stem}: this work's first bar collection is not the horizontal one")
    removed_top = {id(hx), id(xc[0]), id(xc[1])}
    for a in (hx, *xc):
        a.remove()
    c.has_xerr = False
    mline = c.lines[0]
    mline.set_markerfacecolor("none")
    ms_before = {"this_work": float(mline.get_markersize())}
    mline.set_markersize(MS_THIS)

    def shifted(sign):
        return top.transData + ScaledTranslation(sign * OFFSET_PT / 72.0, 0, fig.dpi_scale_trans)
    for a in (mline, vy, *yc):
        a.set_transform(shifted(+1))
    # --- published, upper panel
    pub = [ln for ln in top.lines if ln.get_label() == ct.PUB]
    if len(pub) != 1:
        stop(f"{stem}: {len(pub)} published lines")
    xp, yp = np.asarray(pub[0].get_xdata(), float), np.asarray(pub[0].get_ydata(), float)
    p = A["pub"]
    if not (np.allclose(xp, cen, rtol=0, atol=1e-12) and np.max(np.abs(yp / p["y"] - 1)) <= 1e-12):
        stop(f"{stem}: the published markers are not J_pub x_pub at the bin centres")
    hi = HEADROOM * max(ymax(top), float(np.max(yp + p["sigma"])))
    top.set_ylim(lo, hi)
    for name, y, e in (("this work", f, s), ("published", yp, p["sigma"])):
        if np.any(y - e < lo) or np.any(y + e > hi):
            stop(f"{stem}: a {name} bar leaves the upper panel's y range ({lo}, {hi})")
    col = pub[0].get_markeredgecolor()
    ms_before["published"] = float(pub[0].get_markersize())
    pub[0].set_markersize(MS_PUB)
    ebp = top.errorbar(xp, yp, yerr=p["sigma"], fmt="none", ecolor=col, elinewidth=float(vy.get_linewidth()[0]),
                       capsize=PUB_CAP_SCALE * yc[0].get_markersize() / 2, capthick=yc[0].get_markeredgewidth(),
                       zorder=min(vy.get_zorder(), pub[0].get_zorder()) - 0.05, label="_published_bars")
    new_ok = {id(a) for a in ebp.lines[1]} | {id(a) for a in ebp.lines[2]}
    for a in (pub[0], *ebp.lines[1], *ebp.lines[2]):
        a.set_transform(shifted(-1))
    # the prior under the dashed published prediction, wider, and the legend's two Tune v1 strings
    prior = [q for q in top.patches if isinstance(q, StepPatch) and q.get_label() == ct.TUNE]
    anc = [ln for ln in top.lines if ln.get_label() == ct.ANC_NEW]
    if len(prior) != 1 or len(anc) != 1:
        stop(f"{stem}: {len(prior)} priors, {len(anc)} published predictions")
    if not anc[0].get_zorder() > prior[0].get_zorder():
        stop(f"{stem}: the dashed published prediction is not above the prior")
    lw_prior_before, lw_dash = float(prior[0].get_linewidth()), float(anc[0].get_linewidth())
    if abs(lw_dash - DASHED_LW) > 1e-12:
        stop(f"{stem}: the dashed published prediction is {lw_dash} pt, not {DASHED_LW}")
    prior[0].set_linewidth(PRIOR_LW)
    leg = top.get_legend()
    legend_rec = None
    if leg is not None:
        labels = [tx.get_text() for tx in leg.get_texts()]
        if labels != LEGEND_BEFORE:
            stop(f"{stem}: legend {labels}, not {LEGEND_BEFORE}")
        kw = {"loc": leg._loc, "frameon": leg.get_frame_on(), "ncol": leg._ncols,
              "fontsize": leg.get_texts()[0].get_fontsize()}
        leg.remove()
        legend_rec = {"before": LEGEND_BEFORE, "after": LEGEND_AFTER, "kw": {k: str(v) for k, v in kw.items()},
                      "placement": f"none in the axes; the legend is {LEGEND_FILE}.pdf"}
        LEG.update(handles=[c, pub[0], prior[0], anc[0]], fontsize=float(kw["fontsize"]))
    # --- ratio panel: central values only
    if len(bot.containers) != 1:
        stop(f"{stem}: {len(bot.containers)} errorbar containers in the ratio panel")
    rline, rcaps, rcols = bot.containers[0].lines
    if len(rcols) != 2:
        stop(f"{stem}: the ratio errorbar has {len(rcols)} bar collections")
    rvy = rcols[1]
    _rxc, ryc = split_caps(rcaps)
    r = np.asarray(rline.get_ydata(), float)
    if np.max(np.abs(r - f / yp)) > 1e-12 * np.max(np.abs(r)):
        stop(f"{stem}: the ratio points are not this work / published")
    removed = {id(rvy), id(ryc[0]), id(ryc[1])} | removed_top
    for a in (rvy, *ryc):
        a.remove()
    unity = [ln for ln in bot.lines if ln.get_linestyle() == "--" and np.all(np.asarray(ln.get_ydata(), float) == 1.0)]
    if len(unity) != 1:
        stop(f"{stem}: {len(unity)} dashed unity lines in the ratio panel")
    unity_before = str(unity[0].get_color())
    unity[0].set_color(UNITY_GREY)
    half_now = 1 - bot.get_ylim()[0]
    half = L.ratio_half_range(r)
    ylim_note = "unchanged"
    if abs(half - half_now) > 1e-12 or abs(bot.get_ylim()[1] - 1 - half_now) > 1e-12:
        stop(f"{stem}: the points-only range rule gives ±{half}, not the current ±{half_now}; a tick change is not "
             "implemented here (it would replace the round's sized tick labels)")
    # --- the log p∥ axis: one x axis shared by the two panels, Fig. 19's range and major ticks, no minor ticks
    xscale_rec = None
    if axis == "pz" and LOG_PZ:
        from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator, ScalarFormatter
        if not top.get_shared_x_axes().joined(top, bot):
            stop(f"{stem}: the upper and ratio panels do not share x")
        xr, ticks = fig19_log_axis()
        xl0 = tuple(float(v) for v in bot.get_xlim())
        xt0 = drawn_xticks(bot)
        if not (np.allclose(xl0, (edges[0], edges[-1]), rtol=0, atol=1e-12)
                and np.allclose(xr, (edges[0], edges[-1]), rtol=0, atol=1e-12)):
            stop(f"{stem}: the p∥ range {xl0} or Fig. 19's {xr} is not the edges' ({edges[0]}, {edges[-1]})")
        bot.set_xscale("log")
        bot.set_xlim(*xr)
        bot.xaxis.set_major_locator(FixedLocator(ticks))
        bot.xaxis.set_major_formatter(ScalarFormatter())
        bot.xaxis.set_minor_locator(NullLocator())
        bot.xaxis.set_minor_formatter(NullFormatter())
        for ax in (top, bot):
            if ax.get_xscale() != "log" or tuple(ax.get_xlim()) != xr:
                stop(f"{stem}: axes {fig.axes.index(ax)} is {ax.get_xscale()} on {ax.get_xlim()}, not log on {xr}")
        xscale_rec = {"scale": "log", "xlim_before": list(xl0), "xlim": list(xr), "major_ticks": list(ticks),
                      "from": str(FIG19.relative_to(REPO)), "from_sha256": L.sha256(FIG19),
                      "x_tick_labels_before": xt0}
    # --- the identity check
    after = state(fig)
    for k, (i, kind, b, a) in before.items():
        if k in removed:
            if k in after:
                stop(f"{stem}: a removed bar is still drawn")
            continue
        if k not in after:
            stop(f"{stem}: an artist disappeared ({kind} on axes {i})")
        if k not in changed and after[k][2] != b:
            stop(f"{stem}: a datum changed ({kind} on axes {i}, label {a.get_label()!r})")
    extra = set(after) - set(before)
    if extra != new_ok:
        stop(f"{stem}: unexpected new artists ({len(extra - new_ok)}) or missing published bars ({len(new_ok - extra)})")
    # --- the offsets, as drawn
    fig.canvas.draw(); rend = fig.canvas.get_renderer()
    want = OFFSET_PT * fig.dpi / 72.0
    for name, arts, sign in (("this work", (mline, vy, *yc), +1), ("published", (pub[0], *ebp.lines[1], *ebp.lines[2]), -1)):
        for a in arts:
            d = a.get_transform().transform([[cen[0], f[0]]]) - top.transData.transform([[cen[0], f[0]]])
            if abs(d[0][0] - sign * want) > 1e-9 or abs(d[0][1]) > 1e-9:
                stop(f"{stem}: a {name} artist is drawn {d[0]} px from its data, not ({sign * want}, 0)")
    if str(mline.get_markerfacecolor()).lower() != "none":
        stop(f"{stem}: this work's markers are not open ({mline.get_markerfacecolor()!r})")
    # --- legend, overlaps, page
    hit = legend_hits(top, rend)
    if hit:
        stop(f"{stem}: the legend covers {hit} plotted vertices")
    bbs, ov = texts_and_overlaps(fig, top, rend)
    if ov:
        stop(f"{stem}: texts overlap: {ov}")
    tight1 = fig.get_tightbbox(rend).bounds
    # the page: unchanged, except that the log p∥ figure's width may change (the director's ruling, 2026-11-29: the
    # linear axis's "60" tick label hung past the right spine); x0, y0 and the height stay, the width is recorded
    if xscale_rec is not None and len(bot.xaxis.get_minorticklocs()):
        stop(f"{stem}: the log p∥ axis draws minor ticks at {list(bot.xaxis.get_minorticklocs())}")
    if not page_ok(tight0, tight1, xscale_rec is not None):
        stop(f"{stem}: the saved page changed ({tight0} -> {tight1})")
    off1 = off_canvas(fig, rend)
    if not set(off1) <= set(off0):
        stop(f"{stem}: new or moved glyphs off the canvas: {sorted(set(off1) - set(off0))}")
    px = fig.dpi_scale_trans.transform([[tight1[0], tight1[1]], [tight1[0] + tight1[2], tight1[1] + tight1[3]]])
    outside = [t.get_text() for t, b in bbs if b.x0 < px[0][0] - 1e-6 or b.y0 < px[0][1] - 1e-6
               or b.x1 > px[1][0] + 1e-6 or b.y1 > px[1][1] + 1e-6]
    if outside:
        stop(f"{stem}: glyphs off the saved page: {outside}")
    DONE[stem] = {
        "axis": axis, "edges": edges.tolist(),
        "this_work": {"y": f.tolist(), "sigma": s.tolist(), "frac": (s / f).tolist(), "rule": o["rule"],
                      "moved_bins": o["moved"], "v2d_frac_on_our_grid": o["frac"].tolist(),
                      "full_over_diag": o["full_over_diag"].tolist()},
        "published": {"y": yp.tolist(), "sigma": p["sigma"].tolist(), "frac": (p["sigma"] / yp).tolist(),
                      "full_over_diag": p["full_over_diag"].tolist(), "cap_scale": PUB_CAP_SCALE},
        "ratio": {"points": r.tolist(), "half_range": half, "ylim": ylim_note, "removed": ["vertical bars", "2 y caps"]},
        "upper_ylim_before": [lo, hi0], "upper_ylim": [lo, hi], "headroom": HEADROOM, "tight_bbox": list(tight1),
        "off_canvas_inside_page": [list(o) for o in off1], "legend_hits": hit, "texts_checked": len(bbs),
        "tight_bbox_before": list(tight0), "x_tick_labels": drawn_xticks(bot),
        "x_minor_tick_locs": [float(v) for v in bot.xaxis.get_minorticklocs()],   # measured after the final draw
        "top_axes_in_page_in": [float(v) for v in (top.get_window_extent(rend).x0 / fig.dpi - tight1[0],
                                                   top.get_window_extent(rend).y0 / fig.dpi - tight1[1],
                                                   top.get_window_extent(rend).x1 / fig.dpi - tight1[0],
                                                   top.get_window_extent(rend).y1 / fig.dpi - tight1[1])],
        "presentation": {"offset_pt": OFFSET_PT, "offset_px_at_dpi": want, "published": "left", "this_work": "right",
                         "offset_reason": "a fixed display offset: 10% of the bin width is 0.15-0.4 pt in 22 of 30 "
                                          "bins on these linear axes, a fraction of the 2.2 pt marker (ruling (i))",
                         "this_work_marker": "open circle", "upper_x_bars": "removed",
                         "prior_linewidth": [lw_prior_before, float(prior[0].get_linewidth())],
                         "marker_size_before": ms_before, "marker_size": {"this_work": MS_THIS, "published": MS_PUB},
                         "unity_line_colour": [unity_before, UNITY_GREY],
                         "dashed_linewidth": lw_dash, "legend": legend_rec, "x_axis": xscale_rec},
    }


def wrapped(self, fname, *a, **k):
    stem = Path(str(fname)).name.split(".")[0]
    if stem in PROJ and stem not in DONE:
        fix(self, stem)
        import matplotlib
        pad = k.get("pad_inches", matplotlib.rcParams["savefig.pad_inches"])
        if k.get("bbox_inches") != "tight" or not isinstance(pad, (int, float)):
            stop(f"{stem}: saved with bbox_inches={k.get('bbox_inches')!r}, pad_inches={pad!r}")
        DONE[stem]["pad_inches"] = float(pad)
    return _save(self, fname, *a, **k)


def page_ok(t0, t1, log_x):
    """The page rule: the saved page (x0, y0, width, height in inches) unchanged to 1e-9, except that with the log p∥
    axis the width may change (the director's ruling, 2026-11-29: the linear axis's "60" tick label hung past the right
    spine); x0, y0 and the height stay."""
    same = [0, 1, 3] if log_x else [0, 1, 2, 3]
    return bool(np.allclose(np.take(t0, same), np.take(t1, same), rtol=0, atol=1e-9))


def mediabox_pt(pdf):
    """(width, height) in points of a matplotlib PDF's page, from its MediaBox."""
    m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]", Path(pdf).read_bytes())
    if not m:
        stop(f"{pdf}: no MediaBox")
    return float(m.group(1)), float(m.group(2))


def write_legend(handles, labels, fontsize, stem):
    """The frameless 2x2 legend strip on a page exactly TEXTWIDTH_IN wide (centred; LEGEND_PAD_IN above and below),
    saved as stem.pdf and stem.png through its own canvas (not Figure.savefig, which the recipe wraps). Refuses unless
    the legend fits the width and the PDF's MediaBox is TEXTWIDTH_IN x the page height in points."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.transforms import Bbox
    f = Figure(figsize=(TEXTWIDTH_IN, 1.0))
    FigureCanvasAgg(f)
    lg = f.legend(handles, labels, loc="center", ncol=2, frameon=False, fontsize=fontsize)
    f.canvas.draw()
    bb = lg.get_window_extent(f.canvas.get_renderer()).transformed(f.dpi_scale_trans.inverted())
    if bb.x0 < 0 or bb.x1 > TEXTWIDTH_IN:
        stop(f"the legend strip ({bb.width:.3f} in) does not fit {TEXTWIDTH_IN} in")
    page = Bbox([[0.0, bb.y0 - LEGEND_PAD_IN], [TEXTWIDTH_IN, bb.y1 + LEGEND_PAD_IN]])
    f.canvas.print_figure(f"{stem}.pdf", bbox_inches=page)
    f.canvas.print_figure(f"{stem}.png", dpi=300, bbox_inches=page)
    mb = mediabox_pt(f"{stem}.pdf")
    if abs(mb[0] - 72 * TEXTWIDTH_IN) > 1e-6 or abs(mb[1] - 72 * page.height) > 1e-6:
        stop(f"{stem}.pdf's MediaBox is {mb}, not {72 * TEXTWIDTH_IN} x {72 * page.height}")
    return {"file": Path(stem).name, "ncol": 2, "frameon": False, "labels": list(labels), "fontsize": fontsize,
            "page_in": [TEXTWIDTH_IN, page.height], "mediabox_pt": list(mb),
            "legend_bbox_in": list(bb.bounds), "pad_in": LEGEND_PAD_IN}


_save = ct._inner
ct._inner = wrapped          # compose_fig2_r3.py wraps this in turn, so its edits (and every earlier one) run first
sys.argv = [str(R3), *argv]
runpy.run_path(str(R3), run_name="__main__")
if set(DONE) != set(PROJ):
    stop(f"fixed {sorted(DONE)}, not both projections")
if not LEG:
    stop("no legend handles were taken from the p∥ figure")
# the p∥ page's print scale: the note sets the saved PDF page (its MediaBox, not Agg's tight box) at 0.49\textwidth
pz_page = mediabox_pt(Path(argv[2]) / "MEFHC_5iter_xsec_proj_pz.pdf")
scale = PANEL_FRAC * TEXTWIDTH_IN * 72 / pz_page[0]
legend = write_legend(LEG["handles"], LEGEND_AFTER, LEG["fontsize"] * scale, str(Path(argv[2]) / LEGEND_FILE))
legend.update({"panel_fontsize": LEG["fontsize"], "p∥_print_scale": scale, "p∥_page_pt": list(pz_page),
               "note": f"\\includegraphics[width=\\textwidth]{{{LEGEND_FILE}}} above the two panels"})
rec = {"pins": PIN, "inputs": {k: str(v) for k, v in PATHS.items()}, "controls": IN["controls"], "figures": DONE,
       "legend_file": legend}
if os.environ.get("FIG2_R4_JSON"):
    Path(os.environ["FIG2_R4_JSON"]).write_text(json.dumps(rec, indent=1) + "\n")
print(f"[compose_fig2_r4] {len(DONE)} projections: V(2D) and published bars; ratio panels without bars")
