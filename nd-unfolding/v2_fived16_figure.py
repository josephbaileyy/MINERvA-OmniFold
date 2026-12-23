#!/usr/bin/env python3
"""The note's sixteen-cell figure, fived16_combined.pdf, for version 2 (the 139.57 MeV definition).

    python3 -I nd-unfolding/v2_fived16_figure.py --data-product FILE --data-product-sha256 SHA --stage-g FILE --stage-g-sha256 SHA
                                                 --out NEW_DIR [--values values_fived16.tex]

  (a) the sixteen unfolded integrals f_i with bars sqrt(C_ii), log axis; the smallest and the two largest are printed;
  (b) per cell, (g_i - f_i)/f_i for five predictions, filled markers on hydrocarbon (GENIE, GENIE + MEC, MINERvA Tune v1,
      NuWro) and open on carbon (GiBUU), over grey bands +-sqrt(C_ii)/f_i.

The drawing is version 1's (docs/orchestration/state/2d-closeout/stageF/methods/note-fig910-20261211): given version 1's inputs, and
NuWro marked as on carbon as it was then, it writes version 1's PDF byte for byte (the test does this). What differs:
- all five predictions come from one Stage G readout, the one whose files predictions-reference.json holds. NuWro must be
  labelled there as on hydrocarbon, GiBUU as on carbon, and both in the analysis definitions. Each one's name, file and sha256 are
  copied, in the readout's order, to "predictions" in fived16_combined_values.json, so that the chain can check that the figure and
  the deposit used the same files;
- nothing assumes how the results come out. The printed cells are whichever are smallest and largest. The log axis is 2.5 to 65,
  version 1's, and is widened only if a bar would be cut. A printed value moves to a free side of its point.
These rules were written before the writer had seen any of version 2's sixteen values. One change came after, on 2026-12-23: NuWro is
now the sample run directly on hydrocarbon (docs/orchestration/state/v2-5d-20261222/fd/nuwro-ch-20261223), not the one on carbon.

Before drawing, and with nothing written on a failure: the sha256 of both files; sqrt(diag C) against the data product's own relative
sigma; the readout's f against the data product's; the readout's own g/f - 1; that GiBUU covers exactly the cells below the muon
p_parallel cut. After drawing, every point, bar and band is read back from its artist. With --values, the printed integrals must also
be the ones values_fived16.tex prints. Nothing it prints on the screen holds a result.

MEASURES: nothing. CANNOT AUTHORIZE: a result, a claim or note text.
"""
import argparse
import hashlib
import itertools
import json
import math
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.text  # noqa: E402
import matplotlib.ticker  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
import note_palette as pal  # noqa: E402
import note_print_style as nps  # noqa: E402

NAME = "fived16_combined"
DP_SCHEMA, G_SCHEMA = "fd-data-product-vf/1", "fd-g-readout/2"
COV_KEY = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
COV_WORDS = "C_total + C_resp + C_PL5D + DeltaC_e"
UNIT, FULL = 1e-40, 100.0
CELLS = [f"R{i:02d}" for i in range(16)]
# (readout name, palette identity, marker, hydrocarbon?), in the order they are drawn
SERIES = (("genie_cv", "genie_cv", "v", True), ("genie_mec", "genie_mec", "P", True), ("mnvtune_v1", "tune_v1", "s", True),
          ("nuwro", "nuwro", "^", True), ("gibuu", "gibuu", "D", False))
FIG_NAME = {"genie_cv": "GENIE", "genie_mec": "GENIE + MEC", "nuwro": "NuWro", "gibuu": "GiBUU (C)",
            "mnvtune_v1": "MINERvA Tune v1"}
BAND = "Propagated measurement uncertainty"
ROWS = ("eavail", "q3", "W")
ROW_WORDS = {"eavail": "available energy\n" r"$E_{\mathrm{avail}}$ (GeV)", "q3": "momentum transfer\n" r"$q_3$ (GeV/$c$)",
             "W": "hadronic mass\n" r"$W$ (GeV)"}
TICKS = (0.1, 0.3, 0.5, 1, 3, 5, 10, 20, 50, 100, 200, 500, 1000)   # (a)'s printed ticks, those inside its range
GENIE_COLOR = "#9e2f7a"   # a deeper magenta for GENIE (director-note, FIG-910 B2, 2026-12-11); the palette's elsewhere
# Text sizes (Q10, PRD rule of 2026-12-11): every main-line capital at least 2 mm tall at the printed 7.0 in, by the cap
# height of the font it is set in: DejaVu Serif 0.729 of the size (8 pt prints 2.06 mm), Computer Modern math 0.683 (so
# any text with math is 8.5 pt, 2.05 mm). Sub- and superscripts are mathtext's 0.7 of their base. The PDF is measured
# again by tools/measure_caps.py (rewrite-helper's measure_fig_text.py method).
CAP_MM = 2.0
CAP_RATIO = {"text": 0.729, "math": 0.683}
FS = dict(head=8.5, call=8.0, tick=8.0, cut=8.0, row=8.5, leg=8.0, ylab=8.5, panel=9.0)
YLAB = {"a": "cell integral\n" r"$f_i$ ($10^{-40}$" "\n" r"cm$^2$/nucleon)",
        "b": "fractional\ndifference\n" r"$(g_i - f_i)/f_i$ (%)"}


class Stop(Exception):
    """A wrong input. Nothing has been written."""


def need(ok, why):
    if not ok:
        raise Stop(why)


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pinned(path, want):
    raw = path.read_bytes()                                      # read once: what is hashed is what is drawn
    got = hashlib.sha256(raw).hexdigest()
    need(re.fullmatch("[0-9a-f]{64}", want) and got == want, f"{path.name} has sha256 {got}, not the one given")
    return json.loads(raw)


def cond(lo, hi):
    """A cell's range in one observable, with plain < and > glyphs (mathtext's relation spacing made neighbours touch)."""
    if lo == 0 and hi == FULL:
        return "any"
    if lo == 0:
        return f"<{hi:g}"
    if hi == FULL:
        return f">{lo:g}"
    return f"{lo:g}–{hi:g}"


def sf3(v):
    return f"{v:.{max(0, 2 - math.floor(math.log10(abs(v))))}f}"


def load(dp, g, values=None):
    """The numbers to draw, from the data product and the Stage G readout, checked against each other."""
    need(dp.get("schema") == DP_SCHEMA and dp.get("correlation_of") == COV_KEY, "not the reported data product")
    need([c["cell"] for c in dp["cells"]] == CELLS, "the data product's cells are not R00 to R15")
    f_abs, C = dp["f"], dp["matrices"][COV_KEY]
    need(len(f_abs) == 16 and all(x > 0 for x in f_abs) and all(C[i][i] > 0 for i in range(16)), "a cell without a positive value and variance")
    rel = [math.sqrt(C[i][i]) / f_abs[i] for i in range(16)]
    need(all(abs(rel[i] - dp["relative_sigma"][COV_KEY][i]) < 1e-12 for i in range(16)), "the relative sigma is not the covariance's")
    need(g.get("schema") == G_SCHEMA, "not a Stage G readout")
    names = [p["name"] for p in g["predictions"]]
    need(sorted(names) == sorted(s[0] for s in SERIES), f"the readout's predictions are {names}, not the figure's five")
    pred = dict(zip(names, g["predictions"]))
    cut = min(c["box"]["pz"][1] for c in dp["cells"])
    low = [c["cell"] for c in dp["cells"] if c["box"]["pz"][1] <= cut]
    need(len(low) == 8, "half of the cells are not below the p_parallel cut")
    series = []
    for name, ident, marker, hc in SERIES:
        p = pred[name]
        need(p["reported_covariance"] == COV_WORDS, f"{name}: compared with another covariance")
        if name != "mnvtune_v1":                                 # the prior: the analysis's own simulation, in no generator's definitions
            need("analysis definitions" in p["label"], f"{name}: not labelled as in the analysis definitions")
            on = [t for t in ("; CH, ", "; C12 target; ") if t in p["label"]]
            need(on == (["; CH, "] if hc else ["; C12 target; "]), f"{name}: not labelled as on {'hydrocarbon' if hc else 'carbon'}")
        need(re.fullmatch("[0-9a-f]{64}", p["sha256"]) and p["file"], f"{name}: no file and sha256")
        need(p["cells"] == (low if name == "gibuu" else CELLS), f"{name}: the wrong cells")
        idx = [CELLS.index(c) for c in p["cells"]]
        need(len(p["g"]) == len(idx) and all(p["f"][j] == f_abs[i] for j, i in enumerate(idx)), f"{name}: f is not the data product's")
        r = [(p["g"][j] - f_abs[i]) / f_abs[i] for j, i in enumerate(idx)]
        need(all(abs(r[j] - p["g_over_f_minus_1"][j]) < 1e-12 for j in range(len(idx))), f"{name}: its own g/f - 1 differs")
        series.append({"name": name, "label": FIG_NAME[name], "ident": ident, "marker": marker, "hc": hc, "idx": idx,
                       "res": [100 * x for x in r]})
    f, sig = [x / UNIT for x in f_abs], [math.sqrt(C[i][i]) / UNIT for i in range(16)]
    order = sorted(range(16), key=lambda i: f[i])
    labelled = {CELLS[i]: sf3(f[i]) for i in (*sorted(order[-2:]), order[0])}
    if values is not None:
        tv = {m[1]: m[2] for m in re.finditer(r"\\@namedef\{fv@([^}]+)\}\{([^}]*)\}", values)}
        for n, txt in labelled.items():
            need(tv.get(f"f-{n}") == txt, f"{n}: the values file prints another integral")
    quads = []
    for q in range(4):
        b = {(tuple(c["box"]["pt"]), tuple(c["box"]["pz"])) for c in dp["cells"][4 * q:4 * q + 4]}
        need(len(b) == 1, "four cells in a row are not one muon quadrant")
        quads.append(b.pop())
    return dict(f=f, sig=sig, rel=[100 * v for v in rel], series=series, cells=dp["cells"], quads=quads, labelled=labelled,
                predictions=[{k: p[k] for k in ("name", "file", "sha256")} for p in g["predictions"]])


def mstyle(s):
    kw = pal.style(s["ident"], linestyle="None")
    if s["ident"] == "genie_cv":
        kw["color"] = GENIE_COLOR
    kw["marker"] = s["marker"]
    kw["markeredgecolor"] = kw["color"]
    kw["markerfacecolor"] = kw["color"] if s["hc"] else "white"
    kw["markeredgewidth"] = 0.9 if s["hc"] else 1.25
    return kw


def place(fig, ax, x, f, sig, labelled):
    """Print each value beside its point: right, or left first in the last cell of a quadrant; else above or below its bar. The first
    set of places in which no value touches a point, a bar, a quadrant border or another value is taken."""
    to, r, free = ax.transData.transform, fig.dpi * 2.1 / 72, []                      # r: a marker's radius
    points = [(to((x[k], f[k]))[0], to((x[k], max(f[k] - sig[k], ax.get_ylim()[0])))[1], to((x[k], f[k] + sig[k]))[1]) for k in range(16)]
    borders = [to(((x[4 * q - 1] + x[4 * q]) / 2, f[0]))[0] for q in (1, 2, 3)]
    for n, txt in labelled.items():
        i = CELLS.index(n)
        side = {"right": (x[i] + 0.28, f[i], "left", "center"), "left": (x[i] - 0.28, f[i], "right", "center"),
                "above": (x[i], 1.08 * (f[i] + sig[i]), "center", "bottom"),
                "below": (x[i], max(f[i] - sig[i], 0.5 * f[i]) / 1.08, "center", "top")}
        free.append([])
        for where in (("left", "right") if i % 4 == 3 else ("right", "left")) + ("above", "below"):
            a, b, ha, va = side[where]
            t = ax.text(a, b, txt, ha=ha, va=va, fontsize=FS["call"])
            box = t.get_window_extent(fig.canvas.get_renderer())
            t.remove()
            if (ax.bbox.x0 <= box.x0 and box.x1 <= ax.bbox.x1 and ax.bbox.y0 <= box.y0 and box.y1 <= ax.bbox.y1
                    and not any(box.x0 < px + r and px - r < box.x1 and box.y0 < top and bottom < box.y1 for px, bottom, top in points)
                    and not any(box.x0 <= px <= box.x1 for px in borders)):
                free[-1].append((box, side[where], txt))
    for chosen in itertools.product(*free):
        if not any(a[0].overlaps(b[0]) for a, b in itertools.combinations(chosen, 2)):
            return [ax.text(a, b, txt, ha=ha, va=va, fontsize=FS["call"]) for _, (a, b, ha, va), txt in chosen]
    raise Stop("no free places for the three printed values")


def draw(D):
    nps.apply()
    W = 7.0
    L, R = 1.40, 0.08
    leg_h, head_h = 0.42, 0.46
    ha = 1.55
    hb = round(1.3 * ha, 3)
    gap, tick_h, rstep = 0.10, 0.22, 0.30
    table_h = 3 * rstep + 0.08
    H = 0.06 + table_h + tick_h + hb + gap + ha + head_h + leg_h
    fig = plt.figure(figsize=(W, H))
    yb = 0.06 + table_h + tick_h
    ya = yb + hb + gap
    axb = fig.add_axes([L / W, yb / H, (W - L - R) / W, hb / H])
    axa = fig.add_axes([L / W, ya / H, (W - L - R) / W, ha / H], sharex=axb)
    x = [i + 0.7 * (i // 4) for i in range(16)]
    axb.set_xlim(x[0] - 0.8, x[-1] + 0.8)
    f, sig = D["f"], D["sig"]
    # quadrant shading and dividers, through both panels, the header band and the table
    trb, tra = axb.get_xaxis_transform(), axa.get_xaxis_transform()
    tab_bot = -(tick_h + table_h) / hb
    head_top = 1.0 + (head_h - 0.02) / ha
    for q in range(4):
        if q % 2 == 0:
            s0 = axb.get_xlim()[0] if q == 0 else (x[4 * q - 1] + x[4 * q]) / 2
            s1 = axb.get_xlim()[1] if q == 3 else (x[4 * q + 3] + x[4 * q + 4]) / 2
            for ax, lo, hi in ((axb, tab_bot, 1.0), (axa, 0.0, head_top)):
                ax.add_patch(Rectangle((s0, lo), s1 - s0, hi - lo, transform=ax.get_xaxis_transform(), color="0.94",
                                       lw=0, zorder=0, clip_on=False))
        if q > 0:
            xs = (x[4 * q - 1] + x[4 * q]) / 2
            axb.plot([xs, xs], [tab_bot, 1.0], transform=trb, color="0.6", lw=0.6, clip_on=False, zorder=0.5)
            axa.plot([xs, xs], [0.0, head_top], transform=tra, color="0.6", lw=0.6, clip_on=False, zorder=0.5)
        (pt0, pt1), (pz0, pz1) = D["quads"][q]
        axa.text((x[4 * q] + x[4 * q + 3]) / 2, 1.0 + 0.04 / ha,
                 rf"$p_T$ {pt0:g}–{pt1:g}, $p_\parallel$ {pz0:g}–{pz1:g}" + "\n(GeV/$c$)", transform=tra, ha="center",
                 va="bottom", fontsize=FS["head"])
    # (a) the sixteen integrals, on the installed headline's log axis
    col = pal.style("this_work", linestyle="None")
    eb = axa.errorbar(x, f, yerr=sig, capsize=2.2, elinewidth=0.9, markersize=4.2, zorder=4, **dict(col))
    axa.set_yscale("log")
    lo, hi = min(f[i] - sig[i] for i in range(16)), max(f[i] + sig[i] for i in range(16))
    lo = lo if lo > 0 else min(f) / 3                            # a bar that reaches zero runs off a log axis; its point does not
    axa.set_ylim(2.5 if lo >= 2.5 else 0.85 * lo, 65.0 if hi <= 65.0 else 1.15 * hi)
    ticks = [t for t in TICKS if axa.get_ylim()[0] <= t <= axa.get_ylim()[1]]
    axa.set_yticks(ticks)
    axa.set_yticklabels([f"{t:g}" for t in ticks])
    axa.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    calls = place(fig, axa, x, f, sig, D["labelled"])
    axa.tick_params(axis="x", labelbottom=False, length=0)
    # (b) the generator fractional differences
    hw = 0.42
    bars = []
    for i in range(16):
        s = D["rel"][i]
        r = Rectangle((x[i] - hw, -s), 2 * hw, 2 * s, facecolor="0.80", edgecolor="none", zorder=1)
        axb.add_patch(r)
        bars.append(r)
    axb.axhline(0, color="0.25", lw=0.7, zorder=2)
    offs = [-0.30, -0.15, 0.0, 0.15, 0.30]
    arts = []
    for s, dx in zip(D["series"], offs):
        (ln,) = axb.plot([x[i] + dx for i in s["idx"]], s["res"], markersize=4.1, zorder=3, label=s["label"], **mstyle(s))
        arts.append((s, ln, dx))
    rlo = min(min(s["res"]) for s in D["series"])
    rhi = max(max(s["res"]) for s in D["series"])
    smax = max(D["rel"])
    axb.set_ylim(min(rlo, -smax) - 5, max(rhi, smax) + 5)
    axb.set_xticks(x)
    axb.set_xticklabels(CELLS, fontsize=FS["tick"])
    axb.tick_params(axis="x", length=0, pad=2)
    # y labels horizontal in the left margin, as the cell-definition rows are (a rotated label's scripts read as main text)
    ylabs = []
    for ax, k, y0, h in ((axa, "a", ya, ha), (axb, "b", yb, hb)):
        ax.tick_params(axis="both", labelsize=FS["tick"])
        ylabs.append((ax, fig.text(0.06 / W, (y0 + h / 2) / H, YLAB[k], ha="left", va="center", fontsize=FS["ylab"],
                                   linespacing=1.05)))
    for ax, lab in ((axa, "(a)"), (axb, "(b)")):
        ax.text(0.006, 0.97, lab, transform=ax.transAxes, ha="left", va="top", fontsize=FS["panel"], fontweight="bold",
                zorder=6, bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.85))
    # the cell-definition rows, once
    row_y = [-(tick_h + 0.16 + rstep * k) / hb for k in range(3)]
    for key, y in zip(ROWS, row_y):
        fig.text(0.06 / W, (yb + y * hb) / H, ROW_WORDS[key], ha="left", va="center", fontsize=FS["row"], linespacing=1.0)
        for xi, c in zip(x, D["cells"]):
            axb.text(xi, y, cond(*c["box"][key]), transform=trb, ha="center", va="center", fontsize=FS["cut"])
    # one legend for both panels
    handles = [Line2D([], [], **dict(col), label="This work"),
               *[ln for _, ln, _ in arts], Patch(facecolor="0.80", edgecolor="none", label=BAND)]
    fig.legend(handles=handles, labels=[h.get_label() for h in handles], ncol=4, fontsize=FS["leg"], frameon=False,
               loc="upper center", bbox_to_anchor=(0.5, 1.0), handletextpad=0.3, columnspacing=0.8, borderaxespad=0.15)
    # layout checks: the legend inside the canvas, no two neighbouring cut values touching
    fig.canvas.draw()
    bb = fig.legends[0].get_window_extent()
    assert bb.x0 >= 0 and bb.x1 <= fig.bbox.x1, ("legend clipped", bb)
    cut_texts = sorted((t for t in axb.texts if t.get_position()[1] < 0),
                       key=lambda t: (t.get_position()[1], t.get_position()[0]))
    assert len(cut_texts) == 48
    for a_, b_ in zip(cut_texts, cut_texts[1:]):
        if a_.get_position()[1] == b_.get_position()[1]:
            assert a_.get_window_extent().x1 + 2 <= b_.get_window_extent().x0, ("cut values touch", a_.get_text(), b_.get_text())
    # the margin labels clear of the y tick labels and of the first column of cut values
    for ax, tl in ylabs:
        ticks = [lb.get_window_extent() for lb in ax.get_yticklabels() if lb.get_text() and lb.get_visible()]
        assert ticks and tl.get_window_extent().x1 + 2 <= min(b.x0 for b in ticks), ("y label meets ticks", tl.get_text())
    first_cut = min(t.get_window_extent().x0 for t in cut_texts)
    for t in fig.texts:
        if t.get_text() in ROW_WORDS.values():
            assert t.get_window_extent().x1 + 2 <= first_cut, ("row label meets the cut values", t.get_text())
    # identity check: every plotted number read back from its artist
    line, barl = eb.lines[0], eb.lines[2][0]
    assert list(line.get_ydata()) == f and list(line.get_xdata()) == x
    segs = barl.get_segments()
    assert len(segs) == 16
    assert all(abs((sg[1][1] - sg[0][1]) / 2 - sig[i]) <= 1e-12 * sig[i] for i, sg in enumerate(segs))
    for s, ln, dx in arts:
        assert list(ln.get_ydata()) == s["res"] and list(ln.get_xdata()) == [x[i] + dx for i in s["idx"]]
        assert (ln.get_markerfacecolor() == "white") == (not s["hc"]), s["name"]
    for i, r in enumerate(bars):
        h = D["rel"][i]
        assert abs(r.get_y() + h) <= 1e-12 * h and abs(r.get_height() - 2 * h) <= 1e-12 * h
    assert [t.get_text() for t in calls] == list(D["labelled"].values())
    def cap_mm(tx):
        return tx.get_fontsize() * CAP_RATIO["math" if "$" in tx.get_text() else "text"] * 25.4 / 72
    small = [(tx.get_text(), tx.get_fontsize(), round(cap_mm(tx), 3)) for tx in fig.findobj(matplotlib.text.Text)
             if tx.get_text() and cap_mm(tx) < CAP_MM]
    assert not small, f"capitals under {CAP_MM} mm: {small[:5]}"
    return fig, H, x


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for k in ("data-product", "stage-g"):
        ap.add_argument(f"--{k}", type=Path, required=True)
        ap.add_argument(f"--{k}-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True, help="a new directory")
    ap.add_argument("--values", type=Path, help="values_fived16.tex, whose printed integrals must be the figure's")
    a = ap.parse_args(argv)
    try:
        need(not a.out.exists(), f"{a.out} exists")
        D = load(pinned(a.data_product, a.data_product_sha256), pinned(a.stage_g, a.stage_g_sha256),
                 a.values.read_text(encoding="utf-8") if a.values else None)
        fig, H, x = draw(D)
    except Stop as e:
        print(f"STOP: {e}")
        return 3
    a.out.mkdir(parents=True)
    fig.savefig(a.out / f"{NAME}.pdf", metadata={"CreationDate": None})
    fig.savefig(a.out / f"{NAME}.png", dpi=220)
    plt.close(fig)
    vals = {"schema": "v2-fived16-combined/1", "status": "PRELIMINARY", "figure": f"{NAME}.pdf", "pdf_sha256": sha256(a.out / f"{NAME}.pdf"),
            "size_in": [7.0, round(H, 3)],
            "inputs": {"data_product": {"path": str(a.data_product), "bytes_digest_sha256": a.data_product_sha256},
                       "stage_g": {"path": str(a.stage_g), "bytes_digest_sha256": a.stage_g_sha256}},
            "predictions": D["predictions"],                     # copied from the readout, in its order
            "values_file_checked": sha256(a.values) if a.values else None,
            "script_sha256": sha256(Path(__file__)), "versions": {"python": sys.version.split()[0], "matplotlib": matplotlib.__version__},
            "covariance": COV_KEY, "cells": CELLS, "x": x,
            "f_1e-40": dict(zip(CELLS, D["f"])), "sigma_1e-40": dict(zip(CELLS, D["sig"])),
            "relative_sigma_reported_pct": dict(zip(CELLS, D["rel"])), "printed": D["labelled"],
            "series": [{"name": s["name"], "label": s["label"], "hydrocarbon": s["hc"],
                        "residual_pct": {CELLS[i]: v for i, v in zip(s["idx"], s["res"])}} for s in D["series"]]}
    (a.out / f"{NAME}_values.json").write_text(json.dumps(vals, indent=1) + "\n")
    print("wrote", a.out / f"{NAME}.pdf", vals["pdf_sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
