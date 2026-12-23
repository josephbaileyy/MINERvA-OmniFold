#!/usr/bin/env python3
# make_fig3b_ki113.py (KI-113 item 2, director-note, 2026-12-21): note-q11a-panels-20261212/tools/make_fig3_col.py with
# one change to what is plotted. Panel (b)'s after-unfolding bars are item2_rpd.json readings.sigma_fixed (the KI-113-fixed
# replicas; setA-completeness-20261212/rebuild/out-20261221, sha-pinned) in place of fd_rpd.json R1 sigma. The points stay
# fd_rpd.json R1 t_X. New checks: item2's t equals R1 t, and its sigma_produced equals R1 sigma, both to rtol 1e-9
# (KI113-ITEM2-REPRO-TOL-1221). collision_check.py is imported from note-q11a-panels-20261212/tools. The rest is unchanged.
# make_fig3_col.py: derived by derive_fig3_col.py (Q11a, note-exec, 2026-12-12) from
# note-fig5-rfinal-20261128/tools/make_fig5_rfinal.py sha256 65b81f5cc9ee35b14eb08d3c6869a9da371924ebb0ea51e7bf2ca4cf30ee048a: drawing block and canvas checks only.
"""Fig. 5 (fig:runperiod-steps), the redesign Joseph approved on 2026-11-28 ("R-final"), from committed records only.

usage: python3 -I make_fig5_rfinal.py <out dir>
Writes runperiod_steps.pdf (no creation date), runperiod_steps.png (preview, 220 dpi), fig5_values.json (every plotted
number and the per-playlist reconstructed steps) and checks.txt; exits 1, writing nothing, if a check fails.

Left: middle (1G-1M) / early (1A-1F), reconstructed: G4's reco_ratio with data statistical bars and bin-width bars
(runperiod_values.json), and the two dashed levels q(1.5-8), q(8-15) that define the step, computed exactly by G4's
own ratio() form on work_proxy.npz (they must reproduce G4's printed step to 1e-9).
Right: per playlist, the step s = q(8-15)/q(1.5-8) - 1 against the early group, before unfolding (reconstructed, from
work_proxy.npz) and after the five-observable unfolding (t_X, fd_rpd.json R1). The reconstructed steps use t_X's
reference form (FD-RPD-DECLARATION.md:405-421): a_Y(R) = sum_R (D - B) / sum_R S (S, B scaled to each playlist's
data POT; summed over p_T), A*_X(R) = sum_Y e_Y a_Y(R) / sum_Y e_Y over the early playlists without X, with e = fd_rpd.json
exposure_share; s_X = [a_X(H)/A*(H)] / [a_X(L)/A*(L)] - 1, L = [1.5, 8), H = [8, 15) GeV/c. sigma: first order, every
a independent (data Poisson, MC sum of squared weights). The pooled-yield form (G4's ratio(), reference = the summed
yields of the early playlists without X) is computed beside it; the two must agree to 0.01 percentage points.
Colours (Joseph, 2026-11-28): before unfolding note_palette reco_data, filled; after unfolding note_palette this_work,
open, its error bars too; the left panel black; the two window fills light greys of clearly different lightness.
Checks: input pins; G4's step reproduced; same-reference against pooled-yield; the palette (this_work red, reco_data
black, fills not mc_background); every text against every marker, line and bar segment and every other text on the
drawn canvas (collision_check.py); the legend inside the 6.5 in canvas; and, after saving, pdffonts (CID TrueType only,
no sans) and the PDF page no wider than 3.4 in.
"""
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE.parents[1] / "note-q11a-panels-20261212/tools"))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

import collision_check as CC  # noqa: E402
import note_palette as npal  # noqa: E402
import note_print_style as nps  # noqa: E402

ST = "docs/orchestration/state"
G4 = f"{ST}/2d-closeout/stageF/methods/methods-short-20261109/lrows-g/g4-runperiod"
PINS = {
    "runperiod_values": (f"{G4}/runperiod_values.json", "f63074b1d8af178f6a1b14b48f5fb23ea42610e0a75c2c07d8b59b5e93ce0386"),
    "work_proxy": (f"{G4}/inputs/work_proxy.npz", "42ce788bb28919c098041f14b5a4fb8b22aca06aa7f962ca38dd398149f23621"),
    "proxy_meta": (f"{ST}/2d-closeout/playlist-spread-20261014/coverage/outputs/proxy_hists_meta.json",
                   "a71186e1c950f2059a1364ec61e3af4ebdf1bd74205f9cf7e0119862a351b9dd"),
    "fd_rpd": (f"{ST}/measurement-paper/5d-community-20261024/fd/receipts-rpd/run/readout/fd_rpd.json",
               "c0b06cfd2d11d99fc9226d054e68b951231f5d02e81ea3abc80cf7f89b624658"),
    "item2_rpd": (f"{ST}/measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/rebuild/"
                  "out-20261221/item2_rpd.json", "6c853bb44790f6a6f4839b5521ef2f047ad2c5fbad3ff9d15366bba4fa1568da"),
}
PL = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
EARLY, MIDDLE = PL[:6], PL[6:9]
FILL_LO, FILL_HI = "#F0F0F0", "#DCDCDC"   # the two window fills (no palette identity: backgrounds, not data)
OUT = Path(sys.argv[1])
FAIL = []
LOG = []


def check(name, ok, detail=""):
    LOG.append(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        FAIL.append(name)


def load(key):
    rel, want = PINS[key]
    b = (REPO / rel).read_bytes()
    got = hashlib.sha256(b).hexdigest()
    if got != want:
        raise SystemExit(f"REFUSE: {rel} has sha256 {got}, not the pinned {want}")
    return b


rp = json.loads(load("runperiod_values"))
rpd = json.loads(load("fd_rpd"))
item2 = json.loads(load("item2_rpd"))["readings"]
meta = json.loads(load("proxy_meta"))
import io  # noqa: E402

z = np.load(io.BytesIO(load("work_proxy")), allow_pickle=False)
LOG.append("# inputs: " + "; ".join(f"{k} {v[1][:12]}" for k, v in PINS.items()))
e = np.asarray(z["edges__ana__pz"], float)
assert e.tolist() == rp["pz_edges_GeV"]
k = {p: meta[p]["pot_data"] / meta[p]["pot_mc"] for p in PL}
L = (e[:-1] >= 1.5) & (e[1:] <= 8.0)
H = (e[:-1] >= 8.0) & (e[1:] <= 15.0)
ex = rpd["exposure_share"]


def sums(group, sel):
    D = sum(z[f"{p}__ana__D"].sum(0)[sel].sum() for p in group)
    S = sum(k[p] * z[f"{p}__ana__S"].sum(0)[sel].sum() for p in group)
    B = sum(k[p] * z[f"{p}__ana__B"].sum(0)[sel].sum() for p in group)
    S2 = sum(k[p] ** 2 * z[f"{p}__ana__S2"].sum(0)[sel].sum() for p in group)
    B2 = sum(k[p] ** 2 * z[f"{p}__ana__B2"].sum(0)[sel].sum() for p in group)
    return D, S, B, S2, B2


def a_sig(group, sel):
    D, S, B, S2, B2 = sums(group, sel)
    a = (D - B) / S
    return a, math.sqrt(D / S**2 + B2 / S**2 + a**2 * S2 / S**2)


A = {(p, r): a_sig([p], sel) for p in PL for r, sel in (("L", L), ("H", H))}


def step_same_ref(x, v=None):
    v = v or {kk: vv[0] for kk, vv in A.items()}
    ref = [y for y in EARLY if y != x]
    Ar = {r: sum(ex[y] * v[(y, r)] for y in ref) / sum(ex[y] for y in ref) for r in ("L", "H")}
    return (v[(x, "H")] / Ar["H"]) / (v[(x, "L")] / Ar["L"]) - 1


def step_pooled(x):
    ref = [y for y in EARLY if y != x]
    return (a_sig([x], H)[0] / a_sig(ref, H)[0]) / (a_sig([x], L)[0] / a_sig(ref, L)[0]) - 1


reco, reco_s, pooled = [], [], []
for x in PL:
    s0 = step_same_ref(x)
    base = {kk: vv[0] for kk, vv in A.items()}
    var = 0.0
    for kk, (a, sa) in A.items():
        b = dict(base)
        b[kk] = a * (1 + 1e-6)
        var += ((step_same_ref(x, b) - s0) / (1e-6 * a) * sa) ** 2
    reco.append(100 * s0)
    reco_s.append(100 * math.sqrt(var))
    pooled.append(100 * step_pooled(x))
diff = [r - p for r, p in zip(reco, pooled)]
check("same-reference against pooled-yield reconstructed steps", max(abs(d) for d in diff) <= 0.01,
      f"max |difference| {max(abs(d) for d in diff):.4f} percentage points")
ut = [100 * rpd["R1"]["t"][p] for p in PL]
check("item2_rpd.json t equals fd_rpd.json R1 t (rtol 1e-9)",
      item2["playlists"] == PL and all(abs(item2["t"][p] / rpd["R1"]["t"][p] - 1) <= 1e-9 for p in PL),
      f"max rel {max(abs(item2['t'][p] / rpd['R1']['t'][p] - 1) for p in PL):.2e}")
check("item2_rpd.json sigma_produced equals fd_rpd.json R1 sigma (rtol 1e-9)",
      all(abs(item2["sigma_produced"][p] / rpd["R1"]["sigma"][p] - 1) <= 1e-9 for p in PL),
      f"max rel {max(abs(item2['sigma_produced'][p] / rpd['R1']['sigma'][p] - 1) for p in PL):.2e}")
us = [100 * item2["sigma_fixed"][p] for p in PL]
lev = {r: a_sig(MIDDLE, sel)[0] / a_sig(EARLY, sel)[0] for r, sel in (("L", L), ("H", H))}
q = rp["panels"]["PB"]
check("G4's printed middle step reproduced by the dashed levels", abs(100 * (lev["H"] / lev["L"] - 1) - q["reco_step_pct"]) < 1e-9,
      f"{100 * (lev['H'] / lev['L'] - 1):.6f} vs {q['reco_step_pct']:.6f} %")

# ---------------------------------------------------------------- draw
nps.apply()
RED, BLACK = npal.color("this_work"), npal.color("reco_data")
RECO = dict(color=BLACK, marker="o", markersize=4, markerfacecolor=BLACK, linestyle="None", elinewidth=0.8, capsize=0)
UNF = dict(color=RED, ecolor=RED, marker="s", markersize=4, markerfacecolor="white", markeredgecolor=RED,
           linestyle="None", elinewidth=0.8, capsize=0)
gm = np.sqrt(e[:-1] * e[1:])
W_IN = 3.4   # Q11a: PRD column width; the panels are stacked, (a) above (b)
fig, (axl, axr) = plt.subplots(2, 1, figsize=(W_IN, 4.75), gridspec_kw={"height_ratios": [1.0, 1.1], "hspace": 0.62})
fig.subplots_adjust(left=0.175, right=0.975, top=0.945, bottom=0.165)   # every text inside the 3.4 in canvas (checked)
for (a, b), c in (((1.5, 8.0), FILL_LO), ((8.0, 15.0), FILL_HI)):
    axl.axvspan(a, b, color=c, lw=0, zorder=0)
axl.axhline(1.0, color="0.6", lw=0.6, zorder=1)
for (a, b), y in (((1.5, 8.0), lev["L"]), ((8.0, 15.0), lev["H"])):
    axl.plot([a, b], [y, y], color=BLACK, lw=1.1, ls=(0, (4, 2.5)), zorder=2, gid="level")
axl.text(2.75, lev["L"] - 0.0055, "1.5–8", ha="center", va="top", fontsize=8.0, color=BLACK)
axl.text(15.6, lev["H"], "8–15", ha="left", va="center", fontsize=8.0, color=BLACK)
eb_l = axl.errorbar(gm, q["reco_ratio"], xerr=[gm - e[:-1], e[1:] - gm], yerr=q["reco_data_stat"], zorder=3,
                    **{**RECO, "markersize": 3.2})
axl.set_xscale("log")
axl.set_xlim(1.4, 64)
axl.set_xticks([2, 5, 8, 15, 30, 60])
axl.set_xticklabels(["2", "5", "8", "15", "30", "60"])
axl.minorticks_off()
axl.set_ylim(0.93, 1.08)
axl.set_xlabel(r"$p_\parallel$ (GeV/$c$)")
axl.set_ylabel("ratio to early (1A–1F)")
axl.set_title("Middle / early · reconstructed", fontsize=8.5)
axl.text(-0.20, 1.04, "(a)", transform=axl.transAxes, ha="left", va="bottom", fontsize=9.0)
x = np.arange(12)
axr.axhline(0, color="0.5", lw=0.6, zorder=1)
for xs in (5.5, 8.5):
    axr.axvline(xs, color="0.55", lw=0.6, zorder=0)
eb_r = axr.errorbar(x - 0.12, reco, yerr=reco_s, zorder=3, **RECO)
eb_u = axr.errorbar(x + 0.12, ut, yerr=us, zorder=3, **UNF)
axr.set_xticks(x)
axr.set_xticklabels(PL)
axr.set_xlim(-0.5, 11.5)
axr.set_ylim(-3, 11.5)
for (a, b), nm in zip(((0, 5), (6, 8), (9, 11)), ("Early", "Middle", "Late")):
    axr.text((a + b) / 2, 0.97, nm, transform=axr.get_xaxis_transform(), ha="center", va="top", fontsize=8.0)
axr.set_ylabel(r"$s$ (%)")
axr.set_title(r"$s = q(8\text{–}15)\,/\,q(1.5\text{–}8) - 1$", fontsize=8.5)
axr.text(-0.20, 1.04, "(b)", transform=axr.transAxes, ha="left", va="bottom", fontsize=9.0)
hl = [Line2D([], [], color=BLACK, marker="o", markersize=4, markerfacecolor=BLACK, linestyle="None"),
      Line2D([], [], color=RED, marker="s", markersize=4, markerfacecolor="white", markeredgecolor=RED, linestyle="None")]
leg = axr.legend(hl, ["before unfolding", "after five-observable unfolding"], loc="upper center", bbox_to_anchor=(0.42, -0.17),
                 ncol=1, frameon=False, fontsize=8.0, handletextpad=0.4, borderaxespad=0.3, labelspacing=0.25)

# ---------------------------------------------------------------- checks before saving
red_mk = to_hex(eb_u.lines[0].get_markeredgecolor())
red_bar = to_hex(eb_u.lines[2][0].get_color()[0])
blk = {to_hex(eb_r.lines[0].get_markerfacecolor()), to_hex(eb_l.lines[0].get_markerfacecolor()),
       to_hex(eb_r.lines[2][0].get_color()[0]), to_hex(eb_l.lines[2][0].get_color()[0])}
check("palette: after-unfolding markers and bars are note_palette this_work",
      red_mk == red_bar == to_hex(npal.color("this_work")), f"marker edge {red_mk}, bars {red_bar}, this_work {npal.color('this_work')}")
check("palette: before-unfolding and left-panel points are note_palette reco_data", blk == {to_hex(npal.color("reco_data"))},
      str(sorted(blk)))
check("palette: window fills are two distinct light greys, neither mc_background",
      FILL_LO.lower() != FILL_HI.lower() and to_hex(npal.color("mc_background")) not in {to_hex(FILL_LO), to_hex(FILL_HI)},
      f"{FILL_LO}, {FILL_HI}; mc_background {npal.color('mc_background')}")
fig.set_dpi(220)
rep = CC.check(fig)
LOG.append(rep["text"].rstrip())
check("collision check (text against markers, lines, bars and text)", not rep["collisions"], f"{len(rep['collisions'])} collisions")
r = fig.canvas.get_renderer()
lb, fb = leg.get_window_extent(r), fig.bbox
check("legend inside the 3.4 in canvas", lb.x0 >= fb.x0 and lb.x1 <= fb.x1 and lb.y0 >= fb.y0 and lb.y1 <= fb.y1,
      f"legend x {lb.x0 / fig.dpi:.2f}-{lb.x1 / fig.dpi:.2f} in, y {lb.y0 / fig.dpi:.2f}-{lb.y1 / fig.dpi:.2f} in "
      f"of {fb.x1 / fig.dpi:.2f} x {fb.y1 / fig.dpi:.2f} in")
outside = []
for ax in fig.axes:
    for t in list(ax.texts) + [ax.title, ax.xaxis.label, ax.yaxis.label] + list(ax.get_xticklabels()) + list(ax.get_yticklabels()):
        if t.get_visible() and t.get_text().strip():
            bb = t.get_window_extent(r)
            if bb.x0 < fb.x0 or bb.x1 > fb.x1 or bb.y0 < fb.y0 or bb.y1 > fb.y1:
                outside.append(t.get_text())
check("every text inside the canvas (the PDF is saved at the canvas, not cropped)", not outside, str(outside))
if FAIL:
    print("\n".join(LOG) + f"\nCHECKS :: FAIL ({FAIL})")
    sys.exit(1)
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / "runperiod_steps.pdf", metadata={"CreationDate": None})
fig.savefig(OUT / "runperiod_steps.png", dpi=220)
fonts = subprocess.run(["pdffonts", str(OUT / "runperiod_steps.pdf")], capture_output=True, text=True).stdout.splitlines()[2:]
ft = [(l.split()[0].split("+")[-1], " ".join(l.split()[1:3])) for l in fonts if l.strip()]
check("fonts: CID TrueType only, no sans", bool(ft) and all(t == "CID TrueType" and "Sans" not in f for f, t in ft),
      ", ".join(f"{f} {t}" for f, t in ft))
info = subprocess.run(["pdfinfo", str(OUT / "runperiod_steps.pdf")], capture_output=True, text=True).stdout
w_pt = float(info.split("Page size:")[1].split("x")[0])
check("PDF page no wider than 3.4 in", w_pt <= 6.5 * 72 + 1e-6, f"{w_pt:.2f} pt")
vals = {"schema": "fig5-rfinal-values/1",
        "definition": "s = q(8-15)/q(1.5-8) - 1, q = the data/MC ratio of yields integrated over the p_parallel range (GeV/c)",
        "reference_form": "A*_X = exposure-weighted (fd_rpd exposure_share) mean of the early playlists' a_Y, X left out "
                          "(FD-RPD-DECLARATION.md:405-421); a_Y = sum(D - B)/sum(S), POT-scaled, summed over p_T",
        "reco_step_pct": dict(zip(PL, reco)), "reco_step_sigma_pct": dict(zip(PL, reco_s)),
        "reco_step_pct_pooled_yield": dict(zip(PL, pooled)), "same_minus_pooled_pct": dict(zip(PL, diff)),
        "unfolded_t_pct": dict(zip(PL, ut)), "unfolded_sigma_pct": dict(zip(PL, us)),
        "middle_reco_levels": lev, "middle_reco_step_pct": 100 * (lev["H"] / lev["L"] - 1),
        "left_panel": {"pz_edges_GeV": e.tolist(), "reco_ratio": q["reco_ratio"], "reco_data_stat": q["reco_data_stat"]},
        "inputs_sha256": {k2: v[1] for k2, v in PINS.items()},
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(OUT / "fig5_values.json").write_text(json.dumps(vals, indent=1) + "\n")
status = "PASS" if not FAIL else f"FAIL ({FAIL})"
(OUT / "checks.txt").write_text("\n".join(LOG) + f"\nCHECKS :: {status}\n")
print("\n".join(LOG) + f"\nCHECKS :: {status}")
sys.exit(1 if FAIL else 0)
