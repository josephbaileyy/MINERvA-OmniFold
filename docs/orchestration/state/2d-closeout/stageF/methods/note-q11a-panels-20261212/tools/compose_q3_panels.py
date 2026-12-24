#!/usr/bin/env python3
"""Q11a (note-exec, 2026-12-12): Fig. 6 (fig:q3excess) with panel letters and every glyph >= 2.0 mm at its natural width.

usage: python3 compose_q3_panels.py <compose_q3_steps.py> <producer> [args with --from-arrays <npz>]

This runs note-stepedges-20261121's compose_q3_steps.py (and through it note-q3fig-20261121's compose_q3_labels.py and
the producer) unchanged. It installs its own Figure.savefig wrapper first, so compose_q3_steps' wrapper, installed after
it, calls it last, just before the real save. So every earlier edit and check runs as installed. At that save:
- Font floor. The canvas is the note's 6.5 in, and the figure is included at its natural width. Every visible text with
  capitals below 2.0 mm is raised:
  - plain DejaVu Serif text to 8.0 pt (cap 0.729: 2.06 mm);
  - mathtext without scripts to 8.5 pt (Computer Modern, cap 0.683: 2.05 mm);
  - mathtext with a sub- or superscript to 12.0 pt, because a script prints at 0.7 of its base (8.4 pt, 2.02 mm).
  A size already above its floor is left alone.
- Panel letters at 9 pt. "(a)" for the joint map (axes 0) sits at the canvas's left edge, level with the map's top.
  "(b)" for the q3 marginal (axes 1) and "(c)" for the E_avail marginal (axes 2) sit directly above their own axes'
  upper-left corners. The marginals' top comes down far enough that the letters sit at least one line below the
  map's x label.
Checks (each failure stops the run):
- the three data axes are found by their positions;
- after the edits, no text lies outside the canvas;
- no two texts overlap, among the tick labels, axis labels, colour-bar label and letters;
- each lower letter lies in its own panel's column, nearer its own axes than any other axes or its labels, and at
  least one x-label line below the map's x label;
- every drawn artist other than text is untouched (the capture wrapper outside this layer compares the arrays).
"""
import math
import os
import re
import runpy
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.text import Text  # noqa: E402

PLAIN, MATH, SCRIPT, LETTER = 8.0, 8.5, 12.0, 9.0
MARGIN = 0.03   # in, kept between every text and the canvas edge
PAD = 0.04      # in, between a lower panel letter and its axes' top spine
STAMP = "MINERvA ME FHC,"   # the exposure stamp: strip_stamp.py removes it after the save, so it is not overlap-checked
_inner = Figure.savefig


def floor(t: Text) -> float:
    s = t.get_text()
    if "$" not in s:
        return PLAIN
    math = "".join(re.findall(r"\$([^$]*)\$", s))
    return SCRIPT if re.search(r"[_^]", math) else MATH


def edit(fig):
    if getattr(fig, "_q11a_panels", False):   # the producer saves the PDF and the PNG preview: edit once
        return
    fig._q11a_panels = True
    data = [ax for ax in fig.axes if ax.get_label() != "<colorbar>"]
    if len(data) < 3:
        raise SystemExit(f"FAIL: expected the map and two marginals, found {len(data)} axes")
    pos = [ax.get_position() for ax in data[:3]]
    # axes 0 is the map (upper); axes 1 and 2 are the marginals (lower, left then right)
    if not (pos[0].y0 > pos[1].y1 and pos[0].y0 > pos[2].y1 and pos[1].x0 < pos[2].x0):
        raise SystemExit(f"FAIL: axes order is not map / q3 / E_avail: {pos}")
    raised, placed = [], []
    for t in fig.findobj(Text):
        if t.get_visible() and t.get_text().strip() and not t.get_text().startswith(STAMP):
            need = floor(t)
            if t.get_fontsize() < need - 1e-9:
                raised.append((t.get_text()[:30], round(t.get_fontsize(), 2), need))
                t.set_fontsize(need)
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    fb = fig.bbox

    def drawn():
        """Visible, non-empty texts with a finite extent (tick labels outside the view have none)."""
        out = []
        for t in fig.findobj(Text):
            if t.get_visible() and t.get_text().strip():
                b = t.get_window_extent(r)
                if all(map(math.isfinite, b.extents)):
                    out.append((t, b))
        return out

    # the larger lower x labels may cross the canvas bottom: raise the two marginals' bottom edge (their top stays) by
    # just enough to keep every text MARGIN inside
    low = min(b.y0 for _, b in drawn())
    lift = max(0.0, (MARGIN * fig.dpi - (low - fb.y0)) / fb.height)
    if lift:
        for ax in data[1:3]:
            p = ax.get_position()
            ax.set_position([p.x0, p.y0 + lift, p.width, p.height - lift])
        fig.canvas.draw()
    # (a) at the canvas's left edge, level with the map's top spine (the stamp above it is removed by strip_stamp).
    # (b), (c) directly above their own axes' upper-left corner (left edge on the spine, PAD above it). The marginals'
    # top comes down until the letters clear the map's x label by at least one line of that label (director-note,
    # 2026-12-12: the letters had sat on the x label's baseline, reading as part of it).
    p = data[0].get_position()
    fig.text(MARGIN * fig.dpi / fb.width, p.y1, "(a)", ha="left", va="top", fontsize=LETTER, gid="panel-a")
    xl = data[0].xaxis.label.get_window_extent(r)
    letter_h = Text(0, 0, "(b)", fontsize=LETTER, figure=fig).get_window_extent(r).height
    top = xl.y0 - xl.height - letter_h - PAD * fig.dpi        # px: the highest the marginals' top may be
    shrink = max(0.0, max(ax.get_window_extent(r).y1 for ax in data[1:3]) - top) / fb.height
    if shrink:
        for ax in data[1:3]:
            q = ax.get_position()
            ax.set_position([q.x0, q.y0, q.width, q.height - shrink])
        fig.canvas.draw()
    letters = {}
    for ax, lab in zip(data[1:3], "bc"):
        q = ax.get_position()
        letters[lab] = fig.text(q.x0, q.y1 + PAD * fig.dpi / fb.height, f"({lab})", ha="left", va="bottom",
                                fontsize=LETTER, gid=f"panel-{lab}")
    fig.canvas.draw()
    # each letter: inside its own panel's column (left or right of the gap between the marginals), nearer its own axes
    # than any other axes or its labels, and at least one x-label line below the map's x label
    mid = (data[1].get_tightbbox(r).x1 + data[2].get_tightbbox(r).x0) / 2
    cols = {"b": (fb.x0, mid), "c": (mid, fb.x1)}

    def gap(a, b):
        dx = max(0.0, b.x0 - a.x1, a.x0 - b.x1)
        dy = max(0.0, b.y0 - a.y1, a.y0 - b.y1)
        return math.hypot(dx, dy)
    xl = data[0].xaxis.label.get_window_extent(r)
    for (lab, t), own in zip(letters.items(), data[1:3]):
        bb = t.get_window_extent(r)
        lo, hi = cols[lab]
        if not (lo <= bb.x0 and bb.x1 <= hi):
            raise SystemExit(f"FAIL: ({lab}) outside its panel's column: {bb.x0:.1f}-{bb.x1:.1f} not in {lo:.1f}-{hi:.1f}")
        d_own = gap(bb, own.get_window_extent(r))
        d_other = min(gap(bb, ax.get_tightbbox(r)) for ax in data[:3] if ax is not own)
        if not d_own < d_other:
            raise SystemExit(f"FAIL: ({lab}) is {d_own:.1f} px from its axes but {d_other:.1f} px from another's")
        if xl.y0 - bb.y1 < xl.height - 1e-6:
            raise SystemExit(f"FAIL: ({lab}) is {xl.y0 - bb.y1:.1f} px below the map's x label, under one line "
                             f"({xl.height:.1f} px)")
        placed.append(f"({lab}) {d_own / fig.dpi:.3f} in from its axes, {d_other / fig.dpi:.3f} in from the nearest "
                      f"other; {(xl.y0 - bb.y1) / fig.dpi:.3f} in below the map's x label (one line {xl.height / fig.dpi:.3f} in)")
    texts = [t for t, _ in drawn()]
    outside = [t.get_text() for t, b in drawn() if b.x0 < fb.x0 or b.x1 > fb.x1 or b.y0 < fb.y0 or b.y1 > fb.y1]
    if outside:
        raise SystemExit(f"FAIL: texts outside the canvas: {outside}")
    # cell values inside the map are drawn on the cells, not against each other; compare every other pair
    bbs = [(t.get_text(), b) for t, b in drawn() if not t.get_text().startswith(STAMP)]
    over = [(a, b) for i, (a, ba) in enumerate(bbs) for (b, bb) in bbs[i + 1:]
            if ba.overlaps(bb) and ba.width * ba.height > 0 and bb.width * bb.height > 0
            and min(ba.x1, bb.x1) - max(ba.x0, bb.x0) > 0.5 and min(ba.y1, bb.y1) - max(ba.y0, bb.y0) > 0.5]
    if over:
        raise SystemExit(f"FAIL: overlapping texts: {over[:8]} ({len(over)})")
    out = os.environ.get("Q3PANELS_LOG")
    if out:
        Path(out).write_text("\n".join(f"raised {a!r}: {s} -> {n} pt" for a, s, n in raised)
                             + f"\nmarginals lifted by {lift * fb.height / fig.dpi:.3f} in\nmarginals' top lowered by {shrink * fb.height / fig.dpi:.3f} in\n"
                             + "\n".join(placed) + f"\nletters: a, b, c\ntexts: {len(texts)}; outside 0; overlaps 0\n")


def savefig(self, fname, *a, **k):
    edit(self)
    return _inner(self, fname, *a, **k)


Figure.savefig = savefig
steps = Path(sys.argv[1]).resolve()
sys.argv = [str(steps), *sys.argv[2:]]
runpy.run_path(str(steps), run_name="__main__")
