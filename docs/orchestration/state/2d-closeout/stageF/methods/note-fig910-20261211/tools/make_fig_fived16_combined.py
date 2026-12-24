#!/usr/bin/env python3
"""The note's combined sixteen-cell figure (fig:fived16-headline = panel (a), fig:sixteen-cell-generator-residuals =
panel (b)): FIG-910 variant B2, which replaces Figs. fived16-headline and sixteen-cell-generator-residuals with one
full-width figure on a shared cell axis (Joseph's go of 2026-12-11, via director-note, Q10). Presentation only: no new
number is computed beyond what the two producers it replaces compute.

usage: python3 -I make_fig_fived16_combined.py [--out DIR] [--repo DIR]

  (a) the sixteen unfolded integrals f_i with bars sqrt(V(5D)_ii), on the installed headline's log axis (2.5-65), with
      the smallest (R07) and the two largest (R04, R14) printed;
  (b) per cell, (g_i - f_i)/f_i for the five predictions of tab:fived16-gen, filled markers on hydrocarbon and open on
      carbon, over grey bands +-sqrt(V(5D)_ii)/f_i ("Propagated measurement uncertainty");
  below (b), the cells' E_avail, q3 and W ranges once; above (a), each muon quadrant's pT and p_par range.

Inputs and checks are the two installed producers' own (note-vffigs-20261126/tools/make_fig_fived16_headline.py and
make_fig_fived16_genresidual.py, as relabelled by note-figlabels-20261129), copied:
  dp    fd/with-vf/data-product/fd_data_product_vf.json   sha256 prefix 1a37b082 (make_values_fived16.py READOUTS)
  g     fd/with-vf/readout/vf-with-E/fd_g_readout.json    sha256 prefix 7034a08e
  gdefs fd/with-vf/p2/gdefs.vf.json                       sha256 prefix 6c202b08b5d9ed0b
and docs/analysis-note/values_fived16.tex (regenerated and --checked by the build). Before drawing (any failure writes
nothing): sqrt(diag) of the reported matrix equals the record's relative sigma times f; every readout's f equals the
data product's, cell by cell; each readout's own g/f - 1 equals (g - f)/f computed here; the printed per-cell
(g - f)/f of GENIE, GENIE + MEC and Tune v1 (g-<p>-gf-R<nn>) and the NuWro and GiBUU carbon total chi2 equal
values_fived16.tex; GiBUU's cells are exactly those below p_par = h2-mid-pz, which are R00-R03 and R08-R11; the three
printed integrals equal f-R04, f-R07 and f-R14 of values_fived16.tex and are the two largest and the smallest.
After drawing: every plotted point, bar and band is read back from its artist and asserted equal (identity check);
every capital is at least 2 mm tall at the printed 7.0 in by its font's cap height (CAP_RATIO; the PRD rule of
2026-12-11), sub- and superscripts aside; the legend lies inside the canvas; no two neighbouring cut values touch; the
y labels (horizontal, in the left margin) clear the tick labels; the row labels clear the cut values; the 3.21 callout
ends left of R07's point. B2 as approved, except (the PRD rule): text set with math is 8.5 pt, not 8, and the two y
labels are horizontal in the left margin (a rotated label's superscripts measured as main text, at 1.57 mm). Outputs (to --out, default ../figs): fived16_combined.pdf (no creation date, so reruns are byte-identical),
fived16_combined.png (preview, not installed) and fived16_combined_values.json (every plotted number, the inputs' paths
and sha256, the versions, the checks).
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--out", type=Path, default=HERE.parent / "figs")
ap.add_argument("--repo", type=Path, help="tree the inputs are read from (default: this repo)")
A = ap.parse_args()
REPO = (A.repo or HERE.parents[7]).resolve()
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
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024"
INPUTS = {"dp": (f"{FD}/fd/with-vf/data-product/fd_data_product_vf.json", "1a37b082"),
          "g": (f"{FD}/fd/with-vf/readout/vf-with-E/fd_g_readout.json", "7034a08e"),
          "gdefs": (f"{FD}/fd/with-vf/p2/gdefs.vf.json", "6c202b08b5d9ed0b")}
VALUES = "docs/analysis-note/values_fived16.tex"
COV_KEY = "C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e"
UNIT, FULL = 1e-40, 100.0
CELLS = [f"R{i:02d}" for i in range(16)]
GIBUU_CELLS = CELLS[0:4] + CELLS[8:12]   # the caption names them
# (readout name, values key, palette identity, marker, source, hydrocarbon?)
SERIES = (("genie_cv", "gcv", "genie_cv", "v", "g", True),
          ("genie_mec", "gmec", "genie_mec", "P", "g", True),
          ("mnvtune_v1", "tune", "tune_v1", "s", "g", True),
          ("nuwro", "nuwro", "nuwro", "^", "gdefs", False),
          ("gibuu", "gibuu", "gibuu", "D", "gdefs", False))
FIG_NAME = {"genie_cv": "GENIE", "genie_mec": "GENIE + MEC", "nuwro": "NuWro (C)", "gibuu": "GiBUU (C)",
            "mnvtune_v1": "MINERvA Tune v1"}
BAND = "Propagated measurement uncertainty"
ROWS = ("eavail", "q3", "W")
ROW_WORDS = {"eavail": "available energy\n" r"$E_{\mathrm{avail}}$ (GeV)", "q3": "momentum transfer\n" r"$q_3$ (GeV/$c$)",
             "W": "hadronic mass\n" r"$W$ (GeV)"}
LABELLED = ("R04", "R14", "R07")   # printed in (a); each equals its f-R<nn> in values_fived16.tex (asserted)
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


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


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


def load():
    d, digests = {}, {}
    for k, (rel, pin) in INPUTS.items():
        p = REPO / rel
        digests[k] = sha256(p)
        if not digests[k].startswith(pin):
            raise SystemExit(f"REFUSE: {rel} has sha256 {digests[k]}, not the pinned {pin}")
        d[k] = json.loads(p.read_text())
    tv = {m.group(1): m.group(2).replace("~", " ") for m in
          re.finditer(r"\\@namedef\{fv@([^}]+)\}\{([^}]*)\}", (REPO / VALUES).read_text(encoding="utf-8"))}
    dp = d["dp"]
    assert dp["schema"] == "fd-data-product-vf/1" and dp["correlation_of"] == COV_KEY
    assert [c["cell"] for c in dp["cells"]] == CELLS
    f_abs = dp["f"]
    C = dp["matrices"][COV_KEY]
    f = [x / UNIT for x in f_abs]
    sig = [math.sqrt(C[i][i]) / UNIT for i in range(16)]
    rel_sig = [math.sqrt(C[i][i]) / f_abs[i] for i in range(16)]
    assert all(abs(rel_sig[i] - dp["relative_sigma"][COV_KEY][i]) < 1e-12 for i in range(16)), "relative sigma"
    assert d["g"]["schema"] == "fd-g-readout/2" and d["gdefs"]["schema"] == "fd-gencmp-defs/1"
    gpred = {p["name"]: p for p in d["g"]["predictions"]}
    assert all(p["reported_covariance"] == "C_total + C_resp + C_PL5D + DeltaC_e" for p in gpred.values())
    low = [c["cell"] for c in dp["cells"] if c["box"]["pz"][1] <= float(tv["h2-mid-pz"])]
    assert low == GIBUU_CELLS, low
    series = []
    for name, key, ident, marker, src, hc in SERIES:
        if src == "g":
            rec = gpred[name]
            g, cells, own, fr = rec["g"], rec["cells"], rec["g_over_f_minus_1"], rec["f"]
        else:
            ad = d["gdefs"]["generators"][name]["carbon"]["analysis_definitions"]
            rec = ad["chi2"]["reported"]
            g, cells, own, fr = rec["g"], rec["cells"], rec["g_over_f_minus_1"], rec["f"]
            assert g == ad["g"]
            assert f"{rec['total']['chi2']:.2f}" == tv[f"g-{key}-carbon-total-chi2"], name
            assert rec["total"]["matrix"] == "C_total + C_resp + C_PL5D + DeltaC_e + V_g"
        assert cells == (low if name == "gibuu" else CELLS), f"{name}: cells {cells}"
        idx = [CELLS.index(c) for c in cells]
        assert all(fr[j] == f_abs[i] for j, i in enumerate(idx)), f"{name}: f differs from the data product's"
        r = [(g[j] - f_abs[i]) / f_abs[i] for j, i in enumerate(idx)]
        assert all(abs(r[j] - own[j]) < 1e-12 for j in range(len(idx))), f"{name}: own g/f - 1 differs"
        if src == "g":
            for j, i in enumerate(idx):
                pk = f"g-{key}-gf-{CELLS[i]}"
                assert f"{100 * r[j]:.1f}" == tv[pk], pk
        assert tv[f"gs-label-{key}"].split()[0] == FIG_NAME[name].split()[0], name
        assert (src == "g") == hc
        series.append({"name": name, "label": FIG_NAME[name], "ident": ident, "marker": marker, "hc": hc, "idx": idx,
                       "res": [100 * x for x in r]})
    labelled = {n: sf3(f[CELLS.index(n)]) for n in LABELLED}
    for n, txt in labelled.items():
        assert txt == tv[f"f-{n}"], (n, txt, tv[f"f-{n}"])
    assert sorted(sorted(range(16), key=lambda i: -f[i])[:2]) == sorted(CELLS.index(n) for n in ("R04", "R14"))
    assert min(range(16), key=lambda i: f[i]) == CELLS.index("R07")
    quads = []
    for q in range(4):
        b = {(tuple(c["box"]["pt"]), tuple(c["box"]["pz"])) for c in dp["cells"][4 * q:4 * q + 4]}
        assert len(b) == 1
        quads.append(b.pop())
    return dict(f=f, sig=sig, rel=[100 * v for v in rel_sig], series=series, cells=dp["cells"], quads=quads,
                labelled=labelled, digests=digests)


def mstyle(s):
    kw = pal.style(s["ident"], linestyle="None")
    if s["ident"] == "genie_cv":
        kw["color"] = GENIE_COLOR
    kw["marker"] = s["marker"]
    kw["markeredgecolor"] = kw["color"]
    kw["markerfacecolor"] = kw["color"] if s["hc"] else "white"
    kw["markeredgewidth"] = 0.9 if s["hc"] else 1.25
    return kw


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
    axa.set_ylim(2.5, 65.0)
    axa.set_yticks([3, 5, 10, 20, 50])
    axa.set_yticklabels(["3", "5", "10", "20", "50"])
    axa.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    lo, hi = axa.get_ylim()
    assert all(f[i] - sig[i] >= lo and f[i] + sig[i] <= hi for i in range(16)), "a bar is clipped"
    for n, txt in D["labelled"].items():
        i = CELLS.index(n)
        if n == "R07":   # left of its point, clear of the quadrant divider on its right
            axa.text(x[i] - 0.28, f[i], txt, ha="right", va="center", fontsize=FS["call"])
        else:
            axa.text(x[i] + 0.28, f[i], txt, ha="left", va="center", fontsize=FS["call"])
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
    calls = {t.get_text() for t in axa.texts} & set(D["labelled"].values())
    assert calls == set(D["labelled"].values()), calls
    def cap_mm(tx):
        return tx.get_fontsize() * CAP_RATIO["math" if "$" in tx.get_text() else "text"] * 25.4 / 72
    small = [(tx.get_text(), tx.get_fontsize(), round(cap_mm(tx), 3)) for tx in fig.findobj(matplotlib.text.Text)
             if tx.get_text() and cap_mm(tx) < CAP_MM]
    assert not small, f"capitals under {CAP_MM} mm: {small[:5]}"
    call = [t for t in axa.texts if t.get_text() == D["labelled"]["R07"]]
    assert len(call) == 1
    xdiv = axa.transData.transform(((x[7] + x[8]) / 2, 1.0))[0]
    assert call[0].get_window_extent().x1 < axa.transData.transform((x[7], f[7]))[0] < xdiv
    return fig, H, x


def main():
    D = load()
    fig, H, x = draw(D)
    A.out.mkdir(parents=True, exist_ok=True)
    fig.savefig(A.out / f"{NAME}.pdf", metadata={"CreationDate": None})
    fig.savefig(A.out / f"{NAME}.png", dpi=220)
    plt.close(fig)
    vals = {"schema": "note-fived16-combined/1", "figure": f"{NAME}.pdf", "pdf_sha256": sha256(A.out / f"{NAME}.pdf"), "size_in": [7.0, round(H, 3)],
            # digests under bytes_digest_sha256, as the retired producers' values files hold them: a record of what was
            # read, not a live binding of the repo's receipt-binding inventory
            "inputs": {k: {"path": INPUTS[k][0], "bytes_digest_sha256": D["digests"][k]} for k in INPUTS},
            "printed_values_file": {"path": VALUES, "bytes_digest_sha256": sha256(REPO / VALUES)},
            "versions": {"python": sys.version.split()[0], "matplotlib": matplotlib.__version__},
            "covariance": COV_KEY, "cells": CELLS, "x": x,
            "f_1e-40": dict(zip(CELLS, D["f"])), "sigma_1e-40": dict(zip(CELLS, D["sig"])),
            # (b)'s band half-heights and residuals, keyed as fived16_genresidual_values.json keys them
            "relative_sigma_reported_pct": dict(zip(CELLS, D["rel"])), "printed": D["labelled"],
            "series": [{"name": s["name"], "label": s["label"], "hydrocarbon": s["hc"],
                        "residual_pct": {CELLS[i]: v for i, v in zip(s["idx"], s["res"])}} for s in D["series"]],
            "checks": "the two producers' input checks; GiBUU cells = R00-R03, R08-R11; printed integrals = values_fived16.tex; "
                      "identity check on every plotted artist; capitals >= 2 mm at 7.0 in; legend inside; cut values apart; "
                      "y and row labels clear; 3.21 left of R07"}
    (A.out / f"{NAME}_values.json").write_text(json.dumps(vals, indent=1) + "\n")
    print("wrote", A.out / f"{NAME}.pdf", sha256(A.out / f"{NAME}.pdf"))


if __name__ == "__main__":
    main()
