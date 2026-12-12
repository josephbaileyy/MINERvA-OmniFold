#!/usr/bin/env python3
"""Q12 (director-note's work order, Joseph's design, 2026-12-12): Fig. 2 (fig:bkg-residual-note) shows the final
estimator, and the joint-cell strip moves to an appendix figure.

Derived from note-figredraw-20261123/tools/fig_m3_background.py (7429df69, variant P, the installed recipe) and
importing its helpers m3_common.py and jgrid.py unchanged from that directory. The arms:
  purity     deterministic purity control, s5c D1 split_F2 group, 9 experiments    (d1_summary, f5c802e3)
  low-cap    low-capacity refinement control, s5n family N C3_nominal, 60 experiments (s5n_dev, 1ef4096c)
  final      multidimensional refined estimator, s5e candidate R points.nominal, 40 fresh experiments
             (s5e_assess, 84266e30; R = the s5n family N with the refinement at 400 trees / 31 leaves,
             OUTCOME-20260926-s5e-oi192-diagnosis-and-candidate.md :52, :75-79)
All three are nominal-truth, background-inclusive closures on the same 153 functionals (asserted below); each is
opened only after m3_common.load() matches its sha256. Residual = mean over experiments of (unfolded - truth)/truth;
error bar = its standard error; t = mean/se; t_crit = 3.6 (the C3 criterion, read from the s5n receipt).

  fig2_heatmaps.pdf  main text: the 42 (E_avail, W) cells as two heatmaps, purity (left) and final (right), on one
                     zero-centred colour scale; a cell value is bold where its arm's |t| > t_crit (final arm only, as
                     the installed figure bolds only its refinement).
  fig2_cells.pdf     appendix: the 109 joint cells and the total, one row per p_T bin, three arms; a refinement
                     marker (low-cap or final) is filled where |t| > t_crit.

Text sizes follow note-q11a-panels-20261212's floor (every capital at least 2.0 mm at the printed width): 8 pt plain,
8.5 pt mathtext without scripts, 12 pt for text with a sub- or superscript.

  python3 make_fig2_final.py --repo CHECKOUT --outdir DIR
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
FIGREDRAW = HERE.parents[1] / "note-figredraw-20261123" / "tools"
sys.path.insert(0, str(FIGREDRAW))
import jgrid  # noqa: E402
import m3_common as mc  # noqa: E402
from m3_common import plt  # noqa: E402

PLAIN, MATH, SCRIPT, LETTER = 8.0, 8.5, 12.0, 9.0
TITLE = 9.0      # Fig. 2 panel titles
AXLAB = TITLE    # Fig. 2: every axis label and the colour-bar label at the panel-title size (director-note, Q12
                 # 2026-12-12: the 12 pt labels dominated the figure); measured >= 2 mm capitals at 6.5 in by run.sh
LETTER_PAD = 0.04   # in, between a panel letter and its heatmap's top spine (note-q11a-panels-20261212 PAD)
T_CRIT_EXPECTED = 3.6
TITLES = {"purity": "Binned purity subtraction", "final": "Negative-weight subtraction"}
SUBTITLES = {"purity": "9 pseudo-experiments", "final": "40 pseudo-experiments"}
LEGEND = {"purity": "binned purity subtraction (deterministic purity control, 9)",
          "lowcap": "negative weights, low-capacity refinement control (60)",
          "final": "negative weights, multidimensional refined estimator (40)"}
STYLE = {"purity": dict(fmt="o", ms=3.0, col=mc.BLUE), "lowcap": dict(fmt="s", ms=2.8, col=mc.RED),
         "final": dict(fmt="D", ms=2.8, col=mc.GREEN)}


def fmt_res(v: float) -> str:
    """A heatmap cell's printed residual (%): two decimals, a true minus sign (fig_m3_background.fmt_res)."""
    return f"{v:.2f}".replace("-", "−")


def style() -> None:
    mc.style()
    plt.rcParams.update({"font.size": PLAIN, "axes.labelsize": PLAIN, "xtick.labelsize": PLAIN,
                         "ytick.labelsize": PLAIN, "legend.fontsize": PLAIN})


def load(repo: Path) -> dict:
    d1, s5n, s5e = mc.load(repo, "d1_summary"), mc.load(repo, "s5n_dev"), mc.load(repo, "s5e_assess")
    names = d1["functional_names"]
    assert s5n["functional_names"] == names and s5e["functional_names"] == names, "functional lists differ"
    assert len(names) == 153
    g, c3, nom = d1["groups"]["split_F2"], s5n["grid"]["C3_nominal"], s5e["points"]["nominal"]
    assert g["n_experiments"] == 9 and c3["n_experiments"] == 60 and nom["n"] == 40
    assert s5e["candidate"] == "R" and s5e["stage"] == "assessment"
    t_crit = c3["criterion"]["t_crit"]
    assert t_crit == T_CRIT_EXPECTED, t_crit
    arms = {"purity": (g["mean_rel"], g["se_rel"]),
            "lowcap": (c3["per_functional"]["mean_rel"], c3["per_functional"]["se_rel"]),
            "final": (nom["per_functional"]["mean_rel"], nom["per_functional"]["se_rel"])}
    out = {"names": names, "t_crit": t_crit, "val": {}, "se": {}, "fail": {}}
    for k, (m, s) in arms.items():
        m, s = np.asarray(m, np.float64), np.asarray(s, np.float64)
        out["val"][k], out["se"][k] = 100 * m, 100 * s
        if k != "purity":
            t = m / s
            out["fail"][k] = np.abs(t) > t_crit
    # each refinement arm's |t| reproduces its receipt
    t_lc = np.asarray(c3["per_functional"]["mean_rel"]) / np.asarray(c3["per_functional"]["se_rel"])
    assert float(np.max(np.abs(t_lc))) == c3["max_abs_t"] and int(out["fail"]["lowcap"].sum()) == c3["n_abs_t_gt_crit"]
    t_f = np.asarray(nom["per_functional"]["mean_rel"]) / np.asarray(nom["per_functional"]["se_rel"])
    assert float(np.max(np.abs(t_f))) == nom["max_abs_t"] and int(out["fail"]["final"].sum()) == nom["n_abs_t_gt_3.6"]
    out["ew"] = [names.index(f"EW{i}") for i in range(mc.N_EW)]
    out["jj"] = [i for i, n in enumerate(names) if n.startswith("J")]
    out["total"] = names.index("total_integrated")
    assert len(out["jj"]) == 109
    out["receipts"] = {"purity": "s5c/d1/d1_summary.json groups.split_F2",
                       "lowcap": "s5n/stage1/dev_receipt.json grid.C3_nominal",
                       "final": "s5e/cand/assess_receipt.json points.nominal"}
    return out


def check_texts_inside(fig) -> None:
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    for t in fig.findobj(lambda o: hasattr(o, "get_text") and hasattr(o, "get_window_extent")):
        if not t.get_visible() or not t.get_text().strip():
            continue
        bb = t.get_window_extent(r)
        assert bb.x0 >= 0 and bb.y0 >= 0 and bb.x1 <= W and bb.y1 <= H, f"text off the canvas: {t.get_text()!r} {bb} {W}x{H}"


def heatmaps(D: dict, repo: Path, outdir: Path) -> dict:
    names, ew = D["names"], D["ew"]
    nE, nW = len(mc.EAVAIL_EDGES) - 1, mc.N_W
    W_IN, H_IN = 6.5, 3.08
    fig = plt.figure(figsize=(W_IN, H_IN))

    def box(x0, y0, w, h):
        return fig.add_axes([x0 / W_IN, y0 / H_IN, w / W_IN, h / H_IN])

    vmax = math.ceil(2 * float(max(np.max(np.abs(D["val"][k][ew])) for k in ("purity", "final")))) / 2
    norm, cmap = Normalize(-vmax, vmax), plt.get_cmap("PuOr_r")
    x0, hw, gap, hy0, hh = 0.98, 2.24, 0.30, 0.56, 1.95
    axes = {"purity": box(x0, hy0, hw, hh), "final": box(x0 + hw + gap, hy0, hw, hh)}
    cb = box(x0 + 2 * hw + gap + 0.12, hy0, 0.1, hh)
    dump = {"schema": "note-q12-fig2-heatmaps/1", "t_crit": D["t_crit"], "receipts": D["receipts"],
            "heatmap_scale": {"cmap": cmap.name, "vmin": -vmax, "vmax": vmax}, "heatmaps": {},
            "ew_decoding": jgrid.verify_ew(repo, names, mc.EAVAIL_EDGES, mc.W_EDGES)}
    meshes = {}
    for ser, ax in axes.items():
        vals, errs = D["val"][ser], D["se"][ser]
        fail = D["fail"].get(ser, np.zeros(len(names), bool))
        arr = np.empty((nE, nW))
        for k in range(mc.N_EW):
            arr[k // nW, k % nW] = vals[ew[k]]
        m = ax.pcolormesh(np.arange(nW + 1), np.arange(nE + 1), arr, cmap=cmap, norm=norm, edgecolors="white",
                          linewidth=0.4)
        m.set_gid(f"heat:{ser}")
        meshes[ser] = m
        cells = []
        for k in range(mc.N_EW):
            iE, iW = divmod(k, nW)
            v = float(vals[ew[k]])
            bold = ser == "final" and bool(fail[ew[k]])
            txt = ax.text(iW + 0.5, iE + 0.5, fmt_res(v), ha="center", va="center", fontsize=PLAIN,
                          fontweight="bold" if bold else "normal", color="white" if abs(v) > 0.55 * vmax else "black")
            cells.append({"name": names[ew[k]], "iE": iE, "iW": iW, "value": v, "err": float(errs[ew[k]]),
                          "text": txt.get_text(), "bold": bold})
        dump["heatmaps"][ser] = cells
        ax.set_xlim(0, nW)
        ax.set_ylim(0, nE)
        ax.set_xticks(range(nW + 1))
        ax.set_xticklabels([f"{e:g}" for e in mc.W_EDGES], fontsize=PLAIN)
        ax.set_yticks(range(nE + 1))
        ax.set_yticklabels([f"{e:g}" for e in mc.EAVAIL_EDGES] if ser == "purity" else [], fontsize=PLAIN)
        ax.tick_params(length=2, pad=1.5)
        ax.set_xlabel(r"$W$ (GeV), bin edges", fontsize=AXLAB, labelpad=4.0)
        ax.text(0.5, 1.0 + 0.24 / hh, TITLES[ser], transform=ax.transAxes, ha="center", va="bottom", fontsize=TITLE)
        ax.text(0.5, 1.0 + 0.06 / hh, SUBTITLES[ser], transform=ax.transAxes, ha="center", va="bottom",
                fontsize=PLAIN, color="0.25")
        for sp in ax.spines.values():
            sp.set_linewidth(0.5)
    # no subscript, so every glyph is drawn at 9 pt and every span measures >= 2 mm (director-note 2026-12-12: the Q11
    # rule counts scripts); the caption still defines the (E_avail, W) plane
    axes["purity"].set_ylabel("Available energy (GeV), bin edges", fontsize=AXLAB, labelpad=2)
    for ser, m in meshes.items():   # the colour arrays are the receipts' residuals, bit for bit
        got = np.asarray(m.get_array(), np.float64).reshape(-1)
        assert got.tobytes() == np.asarray(D["val"][ser][ew], np.float64).tobytes(), f"{ser}: colour array"
        assert m.norm is norm
    cbar = fig.colorbar(meshes["purity"], cax=cb)
    cbar.set_ticks([-4, -2, 0, 2, 4])
    cbar.ax.tick_params(labelsize=PLAIN, length=2, pad=1.5)
    cbar.outline.set_linewidth(0.5)
    cbar.set_label("(unfolded − truth)/truth (%)", fontsize=AXLAB, labelpad=2)
    dump["panel_letters"] = letters(fig, axes, cb)
    n_bold = sum(c["bold"] for c in dump["heatmaps"]["final"])
    n_fail_ew = int(D["fail"]["final"][ew].sum())
    assert n_bold == n_fail_ew
    dump["final_bold_cells"] = n_bold
    check_texts_inside(fig)
    mc.save(fig, outdir, "fig2_heatmaps")
    return dump


def letters(fig, axes: dict, cb) -> list:
    """Q12 change 1 (Q11's rule, as in Figs. 3, 6 and 9): (a) and (b) at each heatmap's top-left, on the title line, left
    of the centred title. Refuse unless each letter lies in its own panel's column (split midway between the two
    heatmaps), is nearer its own heatmap than the other heatmap or the colour bar (tight boxes, labels included), and
    overlaps no other text."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    out, placed = [], {}
    for lab, ser in (("a", "purity"), ("b", "final")):
        ax = axes[ser]
        placed[lab] = ax.text(0.0, 1.0 + LETTER_PAD / ax.get_position().height / fig.get_figheight(), f"({lab})",
                              transform=ax.transAxes, ha="left", va="bottom", fontsize=LETTER, gid=f"panel-{lab}")
    fig.canvas.draw()
    pa, pb = axes["purity"].get_window_extent(r), axes["final"].get_window_extent(r)
    mid = (pa.x1 + pb.x0) / 2
    cols = {"a": (fig.bbox.x0, mid), "b": (mid, cb.get_window_extent(r).x0)}

    def gap(a, b):
        dx = max(0.0, b.x0 - a.x1, a.x0 - b.x1)
        dy = max(0.0, b.y0 - a.y1, a.y0 - b.y1)
        return math.hypot(dx, dy)
    others = [t for t in fig.findobj(lambda o: hasattr(o, "get_text") and hasattr(o, "get_window_extent"))
              if t.get_visible() and t.get_text().strip() and t not in placed.values()]
    for lab, ser in (("a", "purity"), ("b", "final")):
        bb = placed[lab].get_window_extent(r)
        lo, hi = cols[lab]
        if not (lo <= bb.x0 and bb.x1 <= hi):
            raise SystemExit(f"FAIL: ({lab}) outside its panel's column: {bb.x0:.1f}-{bb.x1:.1f} not in {lo:.1f}-{hi:.1f}")
        own = axes[ser]
        d_own = gap(bb, own.get_window_extent(r))
        d_other = min(gap(bb, a.get_tightbbox(r)) for a in (*axes.values(), cb) if a is not own)
        if not d_own < d_other:
            raise SystemExit(f"FAIL: ({lab}) is {d_own:.1f} px from its heatmap but {d_other:.1f} px from another axes")
        hit = [t.get_text() for t in others
               if min(bb.x1, t.get_window_extent(r).x1) - max(bb.x0, t.get_window_extent(r).x0) > 0.5
               and min(bb.y1, t.get_window_extent(r).y1) - max(bb.y0, t.get_window_extent(r).y0) > 0.5]
        if hit:
            raise SystemExit(f"FAIL: ({lab}) overlaps {hit}")
        out.append(f"({lab}) {d_own / fig.dpi:.3f} in from its heatmap, {d_other / fig.dpi:.3f} in from the nearest "
                   f"other axes; in its column")
    print("panel letters: " + "; ".join(out))
    return out


def cells(D: dict, repo: Path, outdir: Path) -> dict:
    names, jj = D["names"], D["jj"]
    jn = [names[i] for i in jj]
    dec = jgrid.verify(repo, names)
    E = jgrid.edges(repo)
    blk = jgrid.blocks(jn)
    rows = sorted({b[0] for b in blk})
    assert len(rows) == 3
    per_row = {r: [b for b in blk if b[0] == r] for r in rows}
    span = {r: (per_row[r][0][2], per_row[r][-1][3]) for r in rows}
    nslot = max(k1 - k0 + 1 for k0, k1 in span.values()) + 2   # + the total, one slot apart, on the last row
    W_IN, H_IN = 6.5, 6.4
    fig = plt.figure(figsize=(W_IN, H_IN))

    def box(x0, y0, w, h):
        return fig.add_axes([x0 / W_IN, y0 / H_IN, w / W_IN, h / H_IN])

    ax_x0, ax_w, ax_h = 0.62, 5.70, 1.30
    ys = [4.10, 2.30, 0.50]
    YLIM = (-2.5, 3.2)
    OFF = {"purity": -0.27, "lowcap": 0.0, "final": 0.27}
    dump = {"schema": "note-q12-fig2-cells/1", "t_crit": D["t_crit"], "receipts": D["receipts"], "series": [],
            "j_decoding": dec}
    axes = []
    for r, y0 in zip(rows, ys):
        ax = box(ax_x0, y0, ax_w, ax_h)
        axes.append(ax)
        k0, k1 = span[r]
        last = r == rows[-1]
        loc = list(range(k0, k1 + 1))
        xs = np.array([float(k - k0) for k in loc])
        ax.set_ylim(*YLIM)
        ax.set_xlim(-0.8, nslot - 1 + 0.8)
        for b, (ipt, ipz, b0, b1) in enumerate(per_row[r]):
            if b % 2 == 0:
                ax.axvspan(b0 - k0 - 0.5, b1 - k0 + 0.5, color="0.92", lw=0, zorder=0)
        ax.axhline(0, color="k", lw=0.6)
        ticks = [((b0 + b1) / 2 - k0) for _, _, b0, b1 in per_row[r]]
        labels = [jgrid.rng(E["pz"], ipz) for _, ipz, _, _ in per_row[r]]
        idx_sets = {"j": [jj[k] for k in loc]}
        if last:
            xt = float(nslot - 1)
            ax.axvline(xt - 1.0, color="0.45", lw=0.7, zorder=0.5)
            ticks.append(xt)
            labels.append("total")
        for ser in ("purity", "lowcap", "final"):
            st = STYLE[ser]
            groups = [(True, [])] if ser == "purity" else [(True, []), (False, [])]
            idx_all = idx_sets["j"] + ([D["total"]] if last else [])
            x_all = list(xs) + ([xt] if last else [])
            for filled, _ in groups:
                pick = [(x, i) for x, i in zip(x_all, idx_all)
                        if ser == "purity" or bool(D["fail"][ser][i]) == filled]
                if not pick:
                    continue
                px = np.array([p[0] for p in pick]) + OFF[ser]
                pi = [p[1] for p in pick]
                v, e = D["val"][ser][pi], D["se"][ser][pi]
                kw = dict(fmt=st["fmt"], ms=st["ms"], color=st["col"], lw=0.7)
                if not filled:
                    kw.update(mfc="white", mec=st["col"], mew=0.7)
                ax.errorbar(px, v, e, **kw)
                assert np.all(v - e >= YLIM[0]) and np.all(v + e <= YLIM[1]), f"{ser} row {r}: clipped"
                dump["series"].append({"series": ser, "row": int(r), "filled": filled,
                                       "points": [{"name": names[i], "x": float(x), "y": float(y), "err": float(s)}
                                                  for i, x, y, s in zip(pi, px, v, e)]})
        ax.set_xticks(ticks)
        ax.set_xticklabels(labels, fontsize=PLAIN)
        ax.tick_params(axis="x", length=0, pad=2.5)
        ax.set_yticks([-2, -1, 0, 1, 2, 3])
        ax.text(0.0, 1.0 + 0.05 / ax_h, rf"$p_T$ {jgrid.rng(E['pt'], r)} GeV/$c$", transform=ax.transAxes,
                ha="left", va="bottom", fontsize=SCRIPT)
        for sp in ax.spines.values():
            sp.set_linewidth(0.5)
    axes[-1].set_xlabel(r"$p_\parallel$ bin (GeV/$c$)", fontsize=SCRIPT, labelpad=2)
    fig.text(0.12 / W_IN, (ys[-1] + ys[0] + ax_h) / 2 / H_IN, "(unfolded − truth)/truth (%)", rotation=90,
             ha="center", va="center", fontsize=PLAIN)
    hs = [Line2D([], [], ls="none", marker=STYLE[k]["fmt"], ms=3.4, color=STYLE[k]["col"])
          for k in ("purity", "lowcap", "final")]
    hk = [Line2D([], [], ls="none", marker="s", ms=3.2, color="0.3"),
          Line2D([], [], ls="none", marker="s", ms=3.2, color="0.3", mfc="white", mew=0.7)]
    t = D["t_crit"]
    fig.legend(hs + hk, [LEGEND[k] for k in ("purity", "lowcap", "final")]
               + [f"refinements: filled |t| > {t:g}", f"open |t| ≤ {t:g}"],
               loc="upper left", bbox_to_anchor=(ax_x0 / W_IN, 1.0 - 0.04 / H_IN), ncol=2, frameon=False,
               fontsize=PLAIN, handletextpad=0.4, borderaxespad=0.0, labelspacing=0.3, columnspacing=1.0)
    # every plotted point is a receipt value, bit for bit, and every functional except EW* appears once per arm
    for ser in ("purity", "lowcap", "final"):
        pts = [p for s in dump["series"] if s["series"] == ser for p in s["points"]]
        got = sorted(p["name"] for p in pts)
        assert got == sorted(jn + ["total_integrated"]), f"{ser}: plotted set"
        for p in pts:
            i = names.index(p["name"])
            assert p["y"] == float(D["val"][ser][i]) and p["err"] == float(D["se"][ser][i])
    dump["fail_counts"] = {k: {"plotted_filled": int(sum(len(s["points"]) for s in dump["series"]
                                                         if s["series"] == k and s["filled"])),
                               "receipt_all_153": int(D["fail"][k].sum()),
                               "ew_not_plotted_here": int(D["fail"][k][D["ew"]].sum()),
                               "ew_all_ones": bool(D["fail"][k][names.index("EW_all_ones")])}
                           for k in ("lowcap", "final")}
    for k, c in dump["fail_counts"].items():
        assert c["plotted_filled"] + c["ew_not_plotted_here"] + c["ew_all_ones"] == c["receipt_all_153"], (k, c)
    check_texts_inside(fig)
    mc.save(fig, outdir, "fig2_cells")
    return dump


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--outdir", type=Path, required=True)
    a = ap.parse_args()
    style()
    D = load(a.repo)
    nums = {"final_ew_max_abs_pct": round(float(np.max(np.abs(D["val"]["final"][D["ew"]]))), 4),
            "final_highw_abs_pct": [round(float(abs(D["val"]["final"][D["names"].index(f"EW{6 * k + 5}")])), 4)
                                    for k in range(7)],
            "final_j_max_abs_pct": round(float(np.max(np.abs(D["val"]["final"][D["jj"]]))), 4),
            "final_total_pct": round(float(D["val"]["final"][D["total"]]), 4),
            "final_n_abs_t_gt_crit": int(D["fail"]["final"].sum()),
            "lowcap_j_max_abs_pct": round(float(np.max(np.abs(D["val"]["lowcap"][D["jj"]]))), 4)}
    h = heatmaps(D, a.repo, a.outdir)
    c = cells(D, a.repo, a.outdir)
    (a.outdir / "fig2_numbers.json").write_text(json.dumps(nums, indent=1) + "\n")
    (a.outdir / "fig2_heatmaps_data.json").write_text(json.dumps(h, indent=1) + "\n")
    (a.outdir / "fig2_cells_data.json").write_text(json.dumps(c, indent=1) + "\n")
    print(json.dumps(nums))


if __name__ == "__main__":
    main()
