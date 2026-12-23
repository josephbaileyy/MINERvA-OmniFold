"""collision_check.py: text against drawn artists on the rendered canvas (Fig. 5 R-final).

check(fig) draws the figure, then tests every visible text placed in or around an axes (ax.texts, legend texts, the
axes titles, axis labels and tick labels) against
  - every marker (a square of the marker's size plus its edge width, at each plotted point),
  - every line and error-bar segment (Line2D polylines, including axhline/axvline, and LineCollection segments,
    such as error bars and bin-width bars), padded by half the line width,
  - every other text.
A collision is any overlap of more than PAD display pixels (one pixel by default). Fills (axvspan) are backgrounds and are
not obstacles. Legend handles are the legend's own and are skipped as obstacles for the legend's own texts.
Returns {"collisions": [...], "text": report}. Segments are tested exactly (segment against rectangle).
"""
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

PAD = 1.0


def _seg_hits_box(p, q, b):
    """Liang-Barsky: does segment p->q meet rectangle b = (x0, y0, x1, y1)?"""
    x0, y0, x1, y1 = b
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def _box(bb, pad):
    return (bb.x0 + pad, bb.y0 + pad, bb.x1 - pad, bb.y1 - pad)


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def check(fig, pad=PAD):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    px = fig.dpi / 72.0
    texts, obstacles = [], []
    for ax in fig.axes:
        name = ax.get_title() or ax.get_ylabel()
        leg = ax.get_legend()
        own = []
        for t in list(ax.texts) + ([ax.title, ax.xaxis.label, ax.yaxis.label]) + \
                list(ax.get_xticklabels()) + list(ax.get_yticklabels()) + (list(leg.get_texts()) if leg else []):
            if t.get_visible() and t.get_text().strip():
                own.append(t)
                texts.append((name, t))
        for ln in ax.lines:
            if not ln.get_visible():
                continue
            xy = ln.get_transform().transform(ln.get_xydata())
            hw = max(ln.get_linewidth() * px / 2, 0.5)
            if ln.get_linestyle() not in ("None", "", " ") and len(xy) > 1:
                for i in range(len(xy) - 1):
                    obstacles.append((name, f"line {ln.get_gid() or ln.get_label()}", "seg", (xy[i], xy[i + 1], hw)))
            if ln.get_marker() not in (None, "None", "", " "):
                h = (ln.get_markersize() * px + ln.get_markeredgewidth() * px) / 2
                for x, y in xy:
                    obstacles.append((name, f"marker {ln.get_label()}", "box", (x - h, y - h, x + h, y + h)))
        for c in ax.collections:
            if isinstance(c, LineCollection) and c.get_visible():
                tr = c.get_transform()
                hw = max(float(np.max(c.get_linewidths())) * px / 2, 0.5)
                for seg in c.get_segments():
                    d = tr.transform(np.asarray(seg))
                    for i in range(len(d) - 1):
                        obstacles.append((name, "errorbar/bin bar", "seg", (d[i], d[i + 1], hw)))
    for t in fig.texts:
        if t.get_visible() and t.get_text().strip():
            texts.append((None, t))
    hits = []
    tboxes = [(n, t, _box(t.get_window_extent(r), pad)) for n, t in texts]
    for n, t, b in tboxes:
        for on, kind, typ, geo in obstacles:
            if on != n:
                continue
            if typ == "box":
                if _overlap(b, geo):
                    hits.append((n, t.get_text(), kind))
            else:
                p, q, hw = geo
                bb = (b[0] - hw, b[1] - hw, b[2] + hw, b[3] + hw)
                if _seg_hits_box(p, q, bb):
                    hits.append((n, t.get_text(), kind))
    for i, (n1, t1, b1) in enumerate(tboxes):
        for n2, t2, b2 in tboxes[i + 1:]:
            if _overlap(b1, b2):
                hits.append((n1, t1.get_text(), f"text {t2.get_text()!r}"))
    uniq = sorted(set(hits), key=str)
    lines = [f"COLLISION-CHECK: {len(tboxes)} texts against {len(obstacles)} artist pieces (markers, line and bar "
             f"segments) and each other, pad {pad} px at {fig.dpi:.0f} dpi"]
    lines += [f"  HIT  [{n}] {txt!r} x {kind}" for n, txt, kind in uniq]
    lines.append(f"COLLISION-CHECK :: {'PASS' if not uniq else 'FAIL'} ({len(uniq)} collisions)")
    return {"collisions": uniq, "text": "\n".join(lines) + "\n"}
