#!/usr/bin/env python3
"""Fig. 2 (fig:xsec: MEFHC_5iter_xsec_proj_pt, _proj_pz, _proj_legend): Ref. [7] is no longer called "published"
(Joseph, 2026-11-29, via rewrite-helper and the director). Labels only.

Runs the installed recipe's last wrapper, note-fig2bars-20261129/tools/compose_fig2_r4.py, unchanged (its sha256 is
checked), with two changes:
- the ratio panels' y label "This work /\\npublished" (note-figround-20261121's compose_fig2_round.py) reads
  "This work /\\nMINERvA". A save hook placed under r4's (so every earlier edit, r4's included, has run) sets that one
  text and nothing else. The page is kept: each save (PDF and PNG) goes on the tight page r4's label gives for that
  format, found by a dry run of the same save with r4's label and passed as an explicit box. "MINERvA" has no
  descender, so the rotated label's own tight page is about 0.003 in narrower; re-tightening would change the page
  and, through the p∥ page's print scale, the legend's font. The hook checks that the new label's tight page lies
  inside r4's and that the label overlaps no other text;
- the legend strip is rewritten with r4's own write_legend (the same handles, the same font size r4 computed from the
  p∥ page's print scale, the same \\textwidth page, 2 columns) with "Published (PRD 104, 092007)" reading
  "MINERvA (PRD 104, 092007)" and "Tune v1 (published prediction)" reading "Tune v1 (PRD 104, 092007)".

usage (as compose_fig2_r4.py): compose_fig2_r5.py <xsec> <anc> <out>; FIG2_R5_JSON names the record to write.
"""
import hashlib
import io
import json
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
METHODS = HERE.parents[1]
R4 = METHODS / "note-fig2bars-20261129/tools/compose_fig2_r4.py"
R4_SHA = "a8c2525ce1754e04e8ee7a9838bbb89a1d1928e3b4187ebf5fb6087755631df7"  # the installed r4 (note-fig2bars-20261129, #1513)
sys.path.insert(0, str(METHODS / "note-figpass-20261119/tools"))
import compose_tier2 as ct  # noqa: E402

PROJ = ("MEFHC_5iter_xsec_proj_pt", "MEFHC_5iter_xsec_proj_pz")
Y_OLD, Y_NEW = "This work /\npublished", "This work /\nMINERvA"
LEGEND_R4 = ["This work (OmniFold)", "Published (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
             "Tune v1 (published prediction)"]
LEGEND_R5 = ["This work (OmniFold)", "MINERvA (PRD 104, 092007)", "Tune v1 (OmniFold prior)",
             "Tune v1 (PRD 104, 092007)"]
DONE = {}


def stop(msg):
    raise SystemExit(f"r5: {msg}")


def saved_page(fig, fname, k):
    """The page savefig(fname, **k) uses with bbox_inches="tight": a dry run of the same save into memory, recording
    the box Figure.get_tightbbox returns there (savefig computes it with the output format's own renderer), padded by
    pad_inches. Returned in inches."""
    got = []
    orig = fig.get_tightbbox

    def cap(*a, **kw):
        bb = orig(*a, **kw)
        got.append(bb)
        return bb
    fmt = k.get("format") or Path(str(fname)).suffix.lstrip(".")
    fig.get_tightbbox = cap
    try:
        _save(fig, io.BytesIO(), **dict(k, format=fmt))
    finally:
        del fig.get_tightbbox
    if len(got) != 1:
        stop(f"the dry run computed {len(got)} tight boxes, not 1")
    return got[0].padded(k["pad_inches"])


def label(fig, stem):
    hits = [t for t in fig.findobj(lambda a: hasattr(a, "get_text")) if t.get_text() in (Y_OLD, Y_NEW)]
    if len(hits) != 1:
        stop(f"{stem}: {len(hits)} texts read {Y_OLD!r} or {Y_NEW!r}, not 1")
    return hits[0]


def hook(self, fname, *a, **k):
    stem = Path(str(fname)).name.split(".")[0]
    if stem not in PROJ:
        return _save(self, fname, *a, **k)
    import matplotlib
    if a:
        stop(f"{stem}: positional savefig arguments {a}")
    kk = dict(k)
    kk.setdefault("pad_inches", matplotlib.rcParams["savefig.pad_inches"])
    if kk.get("bbox_inches") != "tight":
        stop(f"{stem}: r4 saves with bbox_inches={kk.get('bbox_inches')!r}, not 'tight'")
    t = label(self, stem)
    style = (t.get_fontsize(), t.get_rotation(), t.get_ha(), t.get_va(), t.get_color(), tuple(t.get_fontfamily()))
    t.set_text(Y_OLD)
    page = saved_page(self, fname, kk)          # r4's page, with r4's label, for this format
    pos_old = tuple(t.get_position())           # laid out by that draw
    t.set_text(Y_NEW)
    inner = saved_page(self, fname, kk)         # the tight page the new label alone would give
    pos_new = tuple(t.get_position())
    if (t.get_fontsize(), t.get_rotation(), t.get_ha(), t.get_va(), t.get_color(),
            tuple(t.get_fontfamily())) != style or pos_new != pos_old:
        stop(f"{stem}: the label's style or drawn position changed ({pos_old} -> {pos_new})")
    if not (inner.x0 >= page.x0 - 1e-9 and inner.y0 >= page.y0 - 1e-9 and inner.x1 <= page.x1 + 1e-9
            and inner.y1 <= page.y1 + 1e-9):
        stop(f"{stem}: the relabelled figure's tight page {inner.bounds} is not inside r4's {page.bounds}")
    self.canvas.draw()
    rend = self.canvas.get_renderer()
    nb = t.get_window_extent(rend)
    others = [(o.get_text(), o.get_window_extent(rend)) for o in self.findobj(
        lambda x: hasattr(x, "get_text") and hasattr(x, "get_window_extent")) if o is not t and o.get_visible()
        and o.get_text().strip()]
    over = [s for s, bb in others if bb.overlaps(nb)]
    if over:
        stop(f"{stem}: the new label overlaps {over}")
    fmt = k.get("format") or Path(str(fname)).suffix.lstrip(".")
    DONE.setdefault(stem, {"y_label": {"before": Y_OLD, "after": Y_NEW, "fontsize": style[0],
                                       "rotation": style[1]}, "pages": {}})
    DONE[stem]["pages"][fmt] = {"page_in": list(page.bounds), "tight_page_new_label_in": list(inner.bounds),
                                "label_position": list(pos_new), "label_bbox_px": list(nb.bounds),
                                "figure_dpi": float(self.dpi), "save_dpi": k.get("dpi")}
    return _save(self, fname, **dict(k, bbox_inches=page))


argv = sys.argv[1:]
if len(argv) != 3:
    stop("usage: compose_fig2_r5.py <xsec> <anc> <out>")
r4_sha = hashlib.sha256(R4.read_bytes()).hexdigest()
if r4_sha != R4_SHA:
    stop(f"{R4} is {r4_sha}, not the installed r4 {R4_SHA}")
_save = ct._inner
ct._inner = hook            # r4 wraps this in turn (and r3 wraps r4), so every earlier edit runs first
sys.argv = [str(R4), *argv]
g = runpy.run_path(str(R4), run_name="__main__")
if set(DONE) != set(PROJ):
    stop(f"relabelled {sorted(DONE)}, not both projections")
if list(g["LEGEND_AFTER"]) != LEGEND_R4:
    stop(f"r4's legend is {g['LEGEND_AFTER']}, not {LEGEND_R4}")
fontsize = g["LEG"]["fontsize"] * g["scale"]
legend = g["write_legend"](g["LEG"]["handles"], LEGEND_R5, fontsize, str(Path(argv[2]) / g["LEGEND_FILE"]))
legend.update({"labels_r4": LEGEND_R4, "panel_fontsize": g["LEG"]["fontsize"], "p∥_print_scale": g["scale"]})
rec = {"r4": str(R4.relative_to(METHODS)), "r4_file_digest": r4_sha, "figures": DONE, "legend_file": legend}
if os.environ.get("FIG2_R5_JSON"):
    Path(os.environ["FIG2_R5_JSON"]).write_text(json.dumps(rec, indent=1) + "\n")
print(f"[compose_fig2_r5] {len(DONE)} ratio labels \"This work / MINERvA\"; legend strip relabelled")
