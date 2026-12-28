#!/usr/bin/env python3
"""The note's version-2 figures, other than the four-way one, drawn from the projection program's committed readout.

    v2_note_figures.py separate2d --out DIR
    v2_note_figures.py projected  --readout DIR --genie DIR_OR_FIGURES_JSON --out DIR

``separate2d`` draws muon_separate_2d.pdf from the committed 2D result and covariance (Q2D below). It holds no projected number.
``projected`` draws the other five from DIR/projection/projection.json and DIR/comparison/comparison.json (OUTPUT-FORMAT.md),
MINERvA's published files and the GENIE 2.12.10 predictions: either from their event files, or, without those, from the binned numbers
that an earlier run wrote into its figures.json (two_p_two_h). Both give the same picture. It computes no projection: every value and uncertainty of ours is
read from the readout. A readout whose status is not PRELIMINARY gives figures stamped with that status.

Every input is named with its sha256 in figures.json, with every plotted number and the 2p2h comparison's numbers.

MEASURES: nothing. CANNOT AUTHORIZE: a projected number, a claim or note text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path

import matplotlib

logging.getLogger("fontTools").setLevel(logging.ERROR)
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
Q2D = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/re2shapes/run2/g2r/outA/cov2d_Q_205.npz",
       "ff66b91d6d2c574a1786b057ce7566e8ed7184700a45b989fa41ae0eb8cb0295")
RELEASE = ("docs/orchestration/state/precharge-20261125/inputs/replay/release.root",
           "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3")
MODEL = ("2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt", "222317522662b7001e8d4fcc155c1ec0b28b85f2cd868ab10206a7e7f6bf8240")
GENIE = json.loads("""{
 "genie_cv": {
  "genie_cv_ana_s202611011.npz": "150af9161bf79e442941271292fdc3b0d9237f19551c972eff53a49df6a6c267",
  "genie_cv_ana_s202611012.npz": "77047ad48c556412053c567f6e9ce8e9d6b6ccce4bffaa717b5c73ce85c27c86",
  "genie_cv_ana_s202611013.npz": "8ed2cf8bfd0a74087158ca5b34b27c34ba2496f9c31cedee376205d61368efee",
  "genie_cv_ana_s202611014.npz": "df00297c675440a92ce224e5680d6bbe3b41f25d5bda4f9ace103300d6e6296a",
  "genie_cv_ana_s202611015.npz": "2ed27e89d623d004ee7b910a3eb29e20e006dd15ff321ea90eeed0f614adf8d3"
 },
 "genie_mec": {
  "genie_mec_ana_s202611011.npz": "adccea4cea50384c14aafb0afba20feaba789d684b9cc4569d572995fa044949",
  "genie_mec_ana_s202611012.npz": "bbd3016ce0097f018b1368e442474f7e11ddf9fdd4da70605cc6065c4aad8c61",
  "genie_mec_ana_s202611013.npz": "a9fa0792b2e4a694b1bc3fe2bf4ab5077a4a276d4968e76369ca532944c78c4d",
  "genie_mec_ana_s202611014.npz": "be1d9414c4385997586b030da6c2b8d4dbac212b12858e2c0658293b00318599",
  "genie_mec_ana_s202611015.npz": "1466e3736f232ae0d081414e40af28d29ce9e139d96bcea6493451cbc2b48c51"
 }
}""")

PT = np.array([0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])      # MINERvA's
OUR_PT = np.array([0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1, 1.25, 1.5, 2.5, 4.5])
PZ = np.array([1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60])
EAV = np.array([0, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 100])
Q3 = np.array([0, 0.2, 0.4, 0.6, 0.8, 1.2, 2, 100])
W = np.array([0, 1.1, 1.4, 1.8, 2.2, 3, 100])
# Filled bins with fewer than 100 simulated events, {bin: events}: hatched, because their values are poorly determined. Counted by
# ens-build on the central's kinematics table before any projected value existed (run-139/bin-counts.json).
FEW = {"M205": {216: 29}, "J-Eav-q3": {14: 39, 22: 87, 31: 36}, "J-Eav-W": {}}
OURS, PRIOR, MEC, GREY, INK = "#c0392b", "#1f5fbf", "#e8833a", "0.62", "0.15"
MAP = "RdBu_r"
DEFINITION = "139"                                                                  # the readout's pion-mass definition


class Stop(Exception):
    pass


def need(ok, why: str) -> None:
    if not ok:
        raise Stop(why)


def pinned(path: Path, want: str, used: dict) -> Path:
    got = hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).is_file() else "no such file"
    need(got == want, f"{path}: {got}, not {want}")
    p = Path(path).resolve()
    used[str(p.relative_to(REPO)) if p.is_relative_to(REPO) else p.name] = got
    return Path(path)


def style() -> None:
    plt.rcParams.update({"font.family": "serif", "mathtext.fontset": "cm", "font.size": 8.5, "axes.labelsize": 9, "axes.linewidth": 0.7,
                         "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.frameon": False, "xtick.major.width": 0.6,
                         "ytick.major.width": 0.6, "errorbar.capsize": 1.5, "pdf.fonttype": 42, "svg.hashsalt": "v2", "figure.dpi": 100})


def save(fig, out: Path, name: str, status: str) -> None:
    if status != "PRELIMINARY" and status != "2D RESULT":
        fig.text(0.5, 0.5, status, ha="center", va="center", rotation=25, fontsize=22, color="0.5", alpha=0.35, zorder=100)
    fig.savefig(out / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(out / f"{name}.png", dpi=170)
    plt.close(fig)


def edge_names(e) -> list[str]:
    return [f"{x:g}" for x in e]


def grid_of(view: dict, key, shape) -> np.ndarray:
    """A two-axis view on its grid, NaN where the readout has no filled bin."""
    g = np.full(int(np.prod(shape)), np.nan)
    g[np.asarray(view["cells"], int)] = np.asarray(view[key] if isinstance(key, str) else key, float)
    return g.reshape(shape)


def filled(view: dict, key: str, n: int) -> np.ndarray:
    return grid_of(view, key, (n,))


def hatch(ax, z, places) -> None:
    """Hatches the unit cells (row, column) of a map; a blank one is refused."""
    for i, j in places:
        need(np.isfinite(z[i, j]), f"a bin to hatch is blank in the readout: row {i}, column {j}")
        ax.add_patch(matplotlib.patches.Rectangle((j, i), 1, 1, fill=False, hatch="////", ec="0.45", lw=0))


def outline(ax, z, places) -> None:
    """One black line, on a wider white one, around each connected group of cells (row, column); a blank cell is refused."""
    group = set(places)
    need(len(group) == len(places), "a bin to outline is listed twice")
    for i, j in sorted(group):
        need(0 <= i < z.shape[0] and 0 <= j < z.shape[1] and np.isfinite(z[i, j]), f"a bin to outline is blank or off the map: row {i}, column {j}")
        for (di, dj), x, y in (((-1, 0), (j, j + 1), (i, i)), ((1, 0), (j, j + 1), (i + 1, i + 1)), ((0, -1), (j, j), (i, i + 1)), ((0, 1), (j + 1, j + 1), (i, i + 1))):
            if (i + di, j + dj) not in group:
                for color, width, order in (("white", 4.0, 5), ("black", 2.0, 6)):
                    ax.plot(x, y, color=color, lw=width, solid_capstyle="projecting", clip_on=False, zorder=order)


def cell_map(ax, z, text, xe, ye, norm, size, few=()) -> object:
    """Equal-sized cells: columns are the x bins, rows the y bins, blank where z is NaN, hatched where the bin number is in ``few``."""
    im = ax.pcolormesh(np.arange(len(xe)), np.arange(len(ye)), np.ma.masked_invalid(z), cmap=MAP, norm=norm, edgecolors="white", linewidth=0.6)
    for (i, j), v in np.ndenumerate(z):
        if np.isfinite(v):
            dark = abs(norm(v) - 0.5) > 0.32
            ax.text(j + 0.5, i + 0.5, text[i][j], ha="center", va="center", fontsize=size, color="white" if dark else INK, linespacing=1.05)
    hatch(ax, z, [divmod(k, z.shape[1]) for k in few])
    for k in few:
        ax.texts[int(np.isfinite(z.flat[:k]).sum())].set_bbox({"boxstyle": "round,pad=0.15", "fc": im.cmap(norm(z.flat[k])), "ec": "none"})
    ax.set_xticks(np.arange(len(xe)), edge_names(xe))
    ax.set_yticks(np.arange(len(ye)), edge_names(ye))
    ax.tick_params(length=2)
    return im


def centred(z, middle: float, least: float, few=()) -> TwoSlopeNorm:
    """A colour scale with its pale midpoint at ``middle`` and equal reach either way, set by the bins that are not in ``few``."""
    d = max(least, float(np.nanmax(np.abs(np.delete(z.ravel(), list(few)) - middle))))
    return TwoSlopeNorm(middle, middle - d, middle + d)


def beyond(z, norm) -> str:
    """The colour bar's pointed ends: a side is pointed if a value lies beyond the scale there."""
    return {(False, False): "neither", (True, False): "min", (False, True): "max", (True, True): "both"}[
        bool(np.nanmin(z) < norm.vmin), bool(np.nanmax(z) > norm.vmax)]


def number(v: float, fmt: str) -> str:
    """A printed value with a true minus sign, and no sign on a value that rounds to zero."""
    s = f"{v:{fmt}}"
    return s.lstrip("-") if float(s) == 0 else s.replace("-", "\u2212")


def reach(*pairs, middle: float = 1.0, pad: float = 0.12) -> tuple[float, float]:
    """Axis limits that hold every value with its bar, and ``middle``. Artists drawn with an offset do not set them."""
    lo = min([middle] + [float(np.nanmin(np.asarray(v) - np.asarray(s))) for v, s in pairs])
    hi = max([middle] + [float(np.nanmax(np.asarray(v) + np.asarray(s))) for v, s in pairs])
    d = pad * max(hi - lo, 1e-3)
    return lo - d, hi + d


def steps(ax, edges, y, **kw) -> None:
    ax.stairs(y, edges, baseline=None, **kw)


# ------------------------------------------------------------------------------------------------------- the separate 2D

def separate2d(out: Path) -> dict:
    """The separate 2D result's two spectra on our own pT edges, with the uncertainty of its covariance."""
    used: dict = {}
    with np.load(pinned(REPO / Q2D[0], Q2D[1], used), allow_pickle=False) as z:
        cells, x, V = z["cells"], z["x"], z["Q"]
    need(len(cells) == 205 and len(set(cells.tolist())) == 205 and np.all(x > 0) and np.abs(V - V.T).max() <= 1e-12 * np.abs(V).max(), "not the 205-bin 2D result")
    ip, iz = cells // 16, cells % 16
    rec = {}
    fig, axes = plt.subplots(2, 2, figsize=(6.5, 3.1), height_ratios=(3, 1), sharex="col")
    for col, (edges, i, other, lab, var) in enumerate(((OUR_PT, ip, np.diff(PZ)[iz], r"$p_T$ (GeV/$c$)", "p_T"),
                                                       (PZ, iz, np.diff(OUR_PT)[ip], r"$p_\parallel$ (GeV/$c$)", r"p_\parallel"))):
        J = np.zeros((edges.size - 1, 205))
        J[i, np.arange(205)] = other
        y, s = J @ x, np.sqrt(np.diag(J @ V @ J.T))
        c, h = (edges[1:] + edges[:-1]) / 2, np.diff(edges) / 2
        top, low = axes[:, col]
        scale = 1e38 if col == 0 else 1e39
        top.errorbar(c, y * scale, s * scale, h, fmt="o", ms=3.2, color=OURS, elinewidth=0.9, capsize=0)
        top.set_ylabel(rf"$d\sigma/d{var}$" + "\n" + rf"($10^{{-{38 + col}}}$ cm$^2$/(GeV/$c$)/nucleon)")
        top.set_ylim(0)
        low.stairs(100 * s / y, edges, color=OURS, lw=1.2)
        low.set_ylim(0, 1.25 * float((100 * s / y).max()))
        low.set_ylabel("Unc. (%)")
        low.set_xlabel(lab)
        rec[["pT", "p_parallel"][col]] = {"edges": edges.tolist(), "value": y.tolist(), "sigma": s.tolist()}
    for ax in axes[:, 1]:
        ax.set_xscale("log")
        ax.set_xlim(1.5, 60)
        ax.set_xticks([2, 5, 10, 20, 50], ["2", "5", "10", "20", "50"])
        ax.minorticks_off()
    axes[0, 0].set_xlim(0, 4.5)
    fig.align_ylabels()
    fig.tight_layout(pad=0.4, w_pad=1.6, h_pad=0.4)
    save(fig, out, "muon_separate_2d", "2D RESULT")
    return {"inputs_sha256": used, "muon_separate_2d": {"unit": "cm^2/(GeV/c)/nucleon", **rec}}


# ----------------------------------------------------------------------------------------------------- the projected ones

def minerva(used: dict) -> dict:
    """MINERvA's bin integrals, their covariance and its own Tune v1 prediction, on the 224 muon bins, pT x 16 + p||."""
    import uproot
    area = np.outer(np.diff(PT), np.diff(PZ)).ravel()
    with uproot.open(pinned(REPO / RELEASE[0], RELEASE[1], used)) as f:
        h = f["pt_pl_cross_section"]
        need(np.array_equal(h.axis(0).edges(), PZ) and np.array_equal(h.axis(1).edges(), PT), "MINERvA's edges")
        v = np.asarray(h.values(), float).T.ravel()
        T = np.asarray(f["TotalCovariance"].member("fElements"), float).reshape(224, 224)
    need(np.array_equal(np.diag(T) > 0, v > 0) and int((v > 0).sum()) == 205, "MINERvA's 205 reported bins")
    m = np.zeros(224)
    for line in pinned(REPO / MODEL[0], MODEL[1], used).read_text().split("\n")[1:]:
        if line.strip():
            pz, pt, x = line.replace(",", " ").split()[:3]
            m[(int(pt) - 1) * 16 + int(pz) - 1] = float(x)
    need(np.array_equal(m > 0, v > 0), "MINERvA's prediction is not on its 205 bins")
    return {"f": v * area, "V": T * np.outer(area, area), "tune": m * area}


def muon_projections(P: dict, M: dict, out: Path, status: str) -> dict:
    rec, idx = {}, np.arange(224)
    for tag, view, edges, which, xlab, var, scale in (("pt", "P-pT", PT, idx // 16, r"$p_T$ (GeV/$c$)", "p_T", 38),
                                                      ("pz", "P-pz", PZ, idx % 16, r"$p_\parallel$ (GeV/$c$)", r"p_\parallel", 39)):
        n = edges.size - 1
        w, c = np.diff(edges), (edges[1:] + edges[:-1]) / 2
        S = (which[None, :] == np.arange(n)[:, None]).astype(float)
        mv, ms, mt = S @ M["f"] / w, np.sqrt(np.diag(S @ M["V"] @ S.T)) / w, S @ M["tune"] / w
        f, s, prior = (filled(P[view], k, n) / w for k in ("f_B", "sigma", "prior_tune_v1"))
        k = 10.0 ** scale
        fig, (top, low) = plt.subplots(2, 1, figsize=(3.18, 2.78), height_ratios=(3, 1), sharex=True)
        steps(top, edges, prior * k, color=PRIOR, lw=1.5)
        steps(top, edges, mt * k, color="black", lw=0.9, ls="--")
        nudge = matplotlib.transforms.ScaledTranslation(1.6 / 72, 0, fig.dpi_scale_trans)
        top.errorbar(c, mv * k, ms * k, fmt="s", ms=3.0, color="black", elinewidth=0.9, transform=top.transData - nudge)
        top.errorbar(c, f * k, s * k, fmt="o", ms=3.4, color=OURS, mfc="white", elinewidth=0.9, transform=top.transData + nudge)
        top.set_ylim(0, 1.05 * np.nanmax([np.nanmax((mv + ms) * k), np.nanmax((f + s) * k), np.nanmax(prior * k), mt.max() * k]))
        top.set_ylabel(rf"$d\sigma/d{var}$" + "\n" + rf"($10^{{-{scale}}}$ cm$^2$/(GeV/$c$)/nucleon)", fontsize=7.6)
        low.axhline(1, color="0.5", lw=0.7, ls="--")
        low.errorbar(c, f / mv, xerr=w / 2, fmt="o", ms=2.8, color=OURS, elinewidth=0.9, capsize=0)
        low.set_ylabel("This work /\nMINERvA", fontsize=7.6)
        low.set_xlabel(xlab)
        low.margins(y=0.18)
        if tag == "pz":
            low.set_xscale("log")
            low.set_xticks([2, 5, 10, 20, 50], ["2", "5", "10", "20", "50"])
            low.minorticks_off()
        low.set_xlim(edges[0], edges[-1])
        fig.align_ylabels()
        fig.tight_layout(pad=0.3, h_pad=0.3)
        save(fig, out, f"MEFHC_5iter_xsec_proj_{tag}", status)
        rec[view] = {"edges": edges.tolist(), "ours": f.tolist(), "sigma": s.tolist(), "minerva": mv.tolist(), "minerva_sigma": ms.tolist(),
                     "prior": prior.tolist(), "minerva_tune_v1": mt.tolist(), "ratio": (f / mv).tolist()}
    fig = plt.figure(figsize=(6.5, 0.39))
    L = matplotlib.lines.Line2D
    h = [L([], [], marker="s", ms=3.6, color="black", lw=0.9), L([], [], marker="o", ms=4, color=OURS, mfc="white", lw=0.9),
         L([], [], color=PRIOR, lw=1.5), L([], [], color="black", lw=0.9, ls="--")]
    fig.legend(h, ["MINERvA", "This work, five-observable result", "Tune v1 (OmniFold prior)", "Tune v1 (published prediction)"], ncol=2,
               loc="center", borderaxespad=0, labelspacing=0.3, columnspacing=3)
    fig.savefig(out / "MEFHC_5iter_xsec_proj_legend.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(out / "MEFHC_5iter_xsec_proj_legend.png", dpi=170)
    plt.close(fig)
    return rec


def difference_map(P: dict, C: dict, out: Path, status: str) -> dict:
    d = C["with_minerva_M205"]["difference_over_minerva_sigma"]
    each = np.asarray(d["each"], float)
    need(each.size == len(P["M205"]["cells"]), "one difference per filled M205 bin")
    z = grid_of(P["M205"], each, (14, 16)).T
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.5, 2.75), width_ratios=(1.35, 1))
    few = [divmod(k, 16)[::-1] for k in FEW["M205"]]                                # (row, column): p|| up, pT across
    norm = centred(z, 0.0, 3.0, [i * z.shape[1] + j for i, j in few])
    im = a.pcolormesh(np.arange(15), np.arange(17), np.ma.masked_invalid(z), cmap=MAP, norm=norm)
    hatch(a, z, few)
    pick = [0, 2, 5, 7, 9, 11, 14]
    a.set_xticks(pick, [f"{PT[i]:g}" for i in pick])
    a.set_yticks(np.arange(0, 17, 2), [f"{x:g}" for x in PZ[::2]])
    a.set_xlabel(r"$p_T$ (GeV/$c$), bin edges")
    a.set_ylabel(r"$p_\parallel$ (GeV/$c$), bin edges")
    fig.colorbar(im, ax=a, pad=0.02, extend=beyond(z, norm)).set_label("(This work − MINERvA) /\nMINERvA's uncertainty")
    r = max(3.0, float(np.abs(each).max()))                                         # every bin, the hatched one too
    b.hist(each, bins=np.linspace(-r, r, 41), color="#4a7fb5", edgecolor="white", linewidth=0.4)
    b.axvline(0, color=INK, lw=0.8, ls="--")
    b.set_xlim(-r, r)
    b.set_xlabel("(This work − MINERvA) /\nMINERvA's uncertainty")
    b.set_ylabel("Bins")
    fig.tight_layout(pad=0.4, w_pad=1.2)
    save(fig, out, "MEFHC_5iter_pull_full", status)
    return {"mean": d["mean"], "spread": d["spread"], "bins": int(each.size), "largest": float(np.abs(each).max()),
            "hatched_bins_simulated_events": FEW["M205"]}


def q3_figure(P: dict, out: Path, status: str, marked=()) -> dict:
    J = P["J-Eav-q3"]
    z = grid_of(J, "ratio_to_prior", (7, 7))
    fig = plt.figure(figsize=(6.5, 5.0))
    gs = fig.add_gridspec(2, 2, height_ratios=(1.55, 1))
    a = fig.add_subplot(gs[0, :])
    few = FEW["J-Eav-q3"]
    norm = centred(z, 1.0, 0.1, few)
    im = cell_map(a, z, [[f"{v:.2f}" for v in row] for row in z], Q3, EAV, norm, 8.5, few)
    outline(a, z, [divmod(k, 7) for k in marked])
    a.set_xlabel(r"$q_3$ (GeV/$c$), bin edges")
    a.set_ylabel(r"$E_{\rm avail}$ (GeV), bin edges")
    fig.colorbar(im, ax=a, pad=0.015, extend=beyond(z, norm)).set_label("This work / Tune v1 prior")
    a.set_title("(a)", loc="left", fontsize=9)
    for k, (view, edges, lab) in enumerate((("P-q3", Q3, r"$q_3$ (GeV/$c$), bin edges"), ("P-Eav", EAV, r"$E_{\rm avail}$ (GeV), bin edges"))):
        ax, x = fig.add_subplot(gs[1, k]), np.arange(7) + 0.5
        r, s = filled(P[view], "ratio_to_prior", 7), filled(P[view], "ratio_to_prior_sigma", 7)
        ax.axhline(1, color="0.5", lw=0.8, ls="--")
        ax.errorbar(x, r, s, 0.5, fmt="o", ms=3.6, color=OURS, elinewidth=1.0, capsize=0)
        ax.set_xticks(np.arange(8), edge_names(edges))
        ax.set_xlim(0, 7)
        ax.set_xlabel(lab)
        ax.set_ylabel("This work /\nTune v1 prior")
        ax.set_title(f"({'bc'[k]})", loc="left", fontsize=9)
    fig.tight_layout(pad=0.4, h_pad=0.8, w_pad=1.4)
    save(fig, out, "q3_excess_projection", status)
    return {"map_rows_are_E_avail": np.where(np.isfinite(z), z, None).tolist(), "blank_cells": int(np.isnan(z).sum()),
            "hatched_bins_simulated_events": few} | ({"outlined_bins": list(marked)} if marked else {})


def joint_figure(P: dict, out: Path, status: str, marked=()) -> dict:
    """Two panels of exactly half the page each: the note cuts the file in half."""
    J = P["J-Eav-W"]
    r, s = grid_of(J, "ratio_to_prior", (7, 6)), grid_of(J, "ratio_to_prior_sigma", (7, 6))
    d = (grid_of(J, "f_B", (7, 6)) - grid_of(J, "prior_tune_v1", (7, 6))) * 1e40
    ds = grid_of(J, "sigma", (7, 6)) * 1e40
    few = FEW["J-Eav-W"]
    HW, HH = 3.75, 2.95
    fig = plt.figure(figsize=(HW, 2 * HH))
    def two(a, b, fmt):
        return [[f"{number(v, fmt)}\n±{e:{fmt}}" for v, e in zip(x, y)] for x, y in zip(a, b)]
    for k, (z, t, norm, lab) in enumerate(((r, two(r, s, ".2f"), centred(r, 1.0, 0.1, few), "This work / Tune v1 prior"),
                                           (d, two(d, ds, ".1f"), centred(d, 0.0, 1.0, few), "This work − Tune v1 prior\n($10^{-40}$ cm$^2$/nucleon)"))):
        y0 = (1 - k) * 0.5
        ax = fig.add_axes((0.14, y0 + 0.075, 0.585, 0.405))
        im = cell_map(ax, z, t, W, EAV, norm, 6.6, few)
        outline(ax, z, [divmod(k, 6) for k in marked])
        ax.set_xlabel(r"$W$ (GeV), bin edges")
        ax.set_ylabel(r"$E_{\rm avail}$ (GeV), bin edges")
        fig.colorbar(im, cax=fig.add_axes((0.745, y0 + 0.075, 0.027, 0.405)), extend=beyond(z, norm)).set_label(lab)
    save(fig, out, "paper_fig2_joint", status)
    return {"ratio": np.where(np.isfinite(r), r, None).tolist(), "difference_1e-40": np.where(np.isfinite(d), d, None).tolist(),
            "hatched_bins_simulated_events": few} | ({"outlined_bins": list(marked)} if marked else {})


def genie_eavail(folder: Path, sample: str, used: dict) -> tuple[np.ndarray, np.ndarray]:
    """GENIE 2.12.10's bin integrals in E_avail, the mean of the five draws of the neutrino axis, and their spread (ddof 1)."""
    volume = 1.0
    for e in (OUR_PT, PZ, EAV, Q3, W):
        volume = np.multiply.outer(volume, np.diff(e))
    got = []
    for name, sha in GENIE[sample].items():
        with np.load(pinned(folder / name, sha, used), allow_pickle=False) as z:
            got.append((z["xsec_flat"].reshape(volume.shape) * volume).sum(axis=(0, 1, 3, 4)))
    need(len(got) == 5, "five draws")
    return np.mean(got, axis=0), np.std(got, axis=0, ddof=1)


def binned_genie(path: Path, f: np.ndarray, s: np.ndarray, status: str, used: dict) -> tuple:
    """The same four arrays from an earlier run's figures.json, which must have been drawn from the same values of ours."""
    raw = path.read_bytes()
    d = json.loads(raw)
    need(d.get("schema") == "v2-note-figures/1" and d.get("what") == "projected" and d.get("status") == status, f"{path.name} isn't a figures.json of this readout's kind")
    n = d["two_p_two_h"]
    need(n["unit"] == "cm^2/nucleon per bin" and n["ours"] == f.tolist() and n["sigma"] == s.tolist(), f"{path.name} was drawn from another readout")
    got = [np.asarray(n[k], float) for k in ("genie", "genie_axis_draw_spread", "genie_mec", "genie_mec_axis_draw_spread")]
    need(all(a.shape == f.shape and np.all(np.isfinite(a)) for a in got), f"{path.name}: the GENIE numbers are malformed")
    used[path.name] = hashlib.sha256(raw).hexdigest()
    return (got[0], got[1]), (got[2], got[3])


def mec_figure(P: dict, genie: Path, used: dict, out: Path, status: str) -> dict:
    v = P["P-Eav"]
    need(v["cells"] == list(range(7)), "an E_avail bin is blank")
    f, s = np.asarray(v["f_B"], float), np.asarray(v["sigma"], float)
    (cv, cv_mc), (tot, tot_mc) = (binned_genie(genie, f, s, status, used) if genie.is_file()
                                  else (genie_eavail(genie, "genie_cv", used), genie_eavail(genie, "genie_mec", used)))
    w, c = np.diff(EAV), (EAV[1:] + EAV[:-1]) / 2
    show, k = slice(0, 6), 1e38
    fig, (top, low) = plt.subplots(2, 1, figsize=(6.5, 3.9), height_ratios=(1.9, 1), sharex=True)
    e = EAV[:7]
    top.stairs((cv / w * k)[show], e, fill=True, color="0.80")
    top.stairs((cv / w * k)[show], e, color="0.35", lw=1.0, label="GENIE 2.12.10")
    top.stairs((tot / w * k)[show], e, baseline=(cv / w * k)[show], fill=True, color=MEC, label="+ Valencia 2p2h")
    for i in range(6):                                                              # the gap before 2p2h, one box per bin
        lo, hi = sorted(((cv / w * k)[i], (f / w * k)[i]))
        inset = 0.012 * w[i]
        top.add_patch(matplotlib.patches.Rectangle((e[i] + inset, lo), w[i] - 2 * inset, hi - lo, fill=False, ec=OURS, lw=0.9,
                                                   label="This work − GENIE 2.12.10" if i == 0 else None))
    top.errorbar(c[show], (f / w * k)[show], (s / w * k)[show], fmt="o", ms=4, color=OURS, elinewidth=1.1, label="This work, five-observable result")
    top.set_ylim(0, 1.12 * float(max(((f + s) / w * k)[show].max(), (tot / w * k)[show].max())))
    top.set_ylabel("Cross section")
    top.legend(loc="upper right")
    low.axhline(1, color="0.5", lw=0.8, ls="--")
    nudge = matplotlib.transforms.ScaledTranslation(2.5 / 72, 0, fig.dpi_scale_trans)
    for p, col, mk, sign, lab in ((cv, "0.35", "s", -1, "This work / GENIE"), (tot, MEC, "D", 1, "This work / (GENIE + 2p2h)")):
        low.errorbar(c[show], (f / p)[show], (s / p)[show], fmt=mk, ms=3.6, color=col, elinewidth=1.0, label=lab,
                     transform=low.transData + nudge if sign > 0 else low.transData - nudge)
    lo, hi = reach(*((f[show] / p[show], s[show] / p[show]) for p in (cv, tot)))
    low.set_ylim(lo, hi + 0.28 * (hi - lo))
    low.legend(loc="upper right", ncol=2)
    low.set_ylabel("This work /\nprediction")
    low.set_xlabel(r"$E_{\rm avail}$ (GeV)")
    low.set_xlim(0, 3)
    fig.align_ylabels()
    fig.tight_layout(pad=0.4, h_pad=0.4)
    save(fig, out, "mode_decomp_mec_eavail_central", status)
    b = slice(0, 3)                                                                 # E_avail below 0.4 GeV
    excess, remaining = 100 * (f / cv - 1)[b], 100 * (f / tot - 1)[b]
    share = float((tot - cv)[b].sum() / (f - cv)[b].sum())
    top_bin = int(np.argmax(remaining))
    why_not = [why for ok, why in ((np.all(f[b] > cv[b]), "ours is not above GENIE 2.12.10 in all three bins"),
                                   (0 <= share <= 1, "the share closed is not between 0 and 100%")) if not ok]
    return {"unit": "cm^2/nucleon per bin", "ours": f.tolist(), "sigma": s.tolist(), "genie": cv.tolist(), "genie_mec": tot.tolist(),
            "genie_axis_draw_spread": cv_mc.tolist(), "genie_mec_axis_draw_spread": tot_mc.tolist(),
            "below_0.4_GeV": {
                "sentences_hold": not why_not, "why_not": why_not,
                "excess_percent_each": excess.tolist(), "smallest_excess_percent": float(excess.min()), "largest_excess_percent": float(excess.max()),
                "share_closed_percent": 100 * share,
                "share_closed_percent_NOT_FOR_THE_NOTE_sum_of_dsigma_dE": 100 * float(((tot - cv) / w)[b].sum() / ((f - cv) / w)[b].sum()),
                "largest_remaining_gap": {"bin_edges_GeV": EAV[top_bin:top_bin + 2].tolist(), "percent": float(remaining[top_bin])}},
            "share_of_ours_in_3_to_100_GeV_percent": 100 * float(f[6] / f.sum())}


def bins_to_outline(path: Path | None, used: dict) -> dict:
    """{view: bin numbers} from a file {"J-Eav-W": [...], "J-Eav-q3": [...]}; its other keys are notes. No file: no outline."""
    if path is None:
        return {"J-Eav-W": [], "J-Eav-q3": []}
    raw = path.read_bytes()
    used[path.name] = hashlib.sha256(raw).hexdigest()
    d = {k: json.loads(raw)[k] for k in ("J-Eav-W", "J-Eav-q3")}
    need(all(type(b) is int for v in d.values() for b in v) and all(d.values()), "the bins to outline must be whole numbers, some for each figure")
    return d


def projected(readout: Path, genie: Path, out: Path, marks: Path | None = None) -> dict:
    used: dict = {}
    mark = bins_to_outline(marks, used)
    files = {n: readout / n for n in ("projection/projection.json", "projection/controls.json", "comparison/comparison.json")}
    raw = {n: p.read_bytes() for n, p in files.items()}                             # read once: what is hashed is what is drawn
    docs, sha = {n: json.loads(b) for n, b in raw.items()}, {n: hashlib.sha256(b).hexdigest() for n, b in raw.items()}
    control = docs["projection/controls.json"]
    need(control["pass"] is True and not control["failed"], "the readout's controls did not pass")
    need(control["outputs_sha256"]["projection.json"] == sha["projection/projection.json"], "projection.json is not the one its controls passed on")
    need(docs["comparison/comparison.json"].get("controls_sha256") == sha["projection/controls.json"], "comparison.json was made from another projection")
    definition = docs["projection/projection.json"].get("definition")
    need(definition == DEFINITION, f"the projection's definition is {definition!r}, not {DEFINITION!r}")
    status = {d["status"] for d in docs.values()}
    need(len(status) == 1, f"the readout's files have different statuses: {sorted(status)}")
    status = status.pop()
    need(status in ("PRELIMINARY", "MADE-UP NUMBERS"), f"unknown status {status!r}")
    used |= sha
    P, C, M = docs["projection/projection.json"]["views"], docs["comparison/comparison.json"], minerva(used)
    return {"status": status, "muon_projections": muon_projections(P, M, out, status), "difference_map": difference_map(P, C, out, status),
            "q3": q3_figure(P, out, status, mark["J-Eav-q3"]), "eavail_W": joint_figure(P, out, status, mark["J-Eav-W"]), "two_p_two_h": mec_figure(P, genie, used, out, status),
            "inputs_sha256": used}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("what", choices=("separate2d", "projected"))
    p.add_argument("--readout", type=Path)
    p.add_argument("--genie", type=Path, help="the folder with GENIE's ten event files, or an earlier run's figures.json with their binned numbers")
    p.add_argument("--outline", type=Path, help="a JSON file with the bins to outline in the two maps of available energy")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    if a.what == "projected" and not (a.readout and a.genie):
        p.error("projected needs --readout and --genie")
    a.out.mkdir(parents=True, exist_ok=False)
    style()
    try:
        rec = separate2d(a.out) if a.what == "separate2d" else projected(a.readout, a.genie, a.out, a.outline)
    except Stop as e:
        print(f"STOP: {e}")
        return 3
    rec = {"schema": "v2-note-figures/1", "what": a.what, **rec, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "matplotlib": matplotlib.__version__}
    (a.out / "figures.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{a.what}: {len(list(a.out.glob('*.pdf')))} PDF files in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
