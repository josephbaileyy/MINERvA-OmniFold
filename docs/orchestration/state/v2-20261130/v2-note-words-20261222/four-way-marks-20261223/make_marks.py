#!/usr/bin/env python3
"""The four-way figure with triangles above two bins (tier3-design, V2-COVCMP, text 2) and the note's names in the legend. PRELIMINARY.

    python3 -I make_marks.py NEW_DIR      (from the repository's root)

It draws ens-build's committed figure with ens-build's own program, refuses if that is not the committed file byte for byte,
and then adds one open black triangle at the top edge above each of the bins 46 and 47. That figure must be the one installed on
2026-12-23, byte for byte. Then it changes three names in the legend, on the same drawing, and refuses unless every pixel that
changes lies in the legend's text and the PDF's page changes in exactly three pieces of text, each in its old place and font.
"""
import hashlib
import io
import re
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "nd-unfolding"), str(ROOT)]
import numpy as np  # noqa: E402
import v2_projection_figure as vf  # noqa: E402

FOUR = ROOT / "docs/orchestration/state/v2-5d-20261222/projection/comparison/four-results.json"
FOUR_SHA = "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"
BASE_PDF = "dd648570bc7e63ebe86a3eb764d5c55578f48ea306245ba650cb359d11b8f502"
MARKED = {46: ((0.15, 0.25), (20.0, 40.0)), 47: ((0.15, 0.25), (40.0, 60.0))}   # cell: its pT and p_parallel edges
MARKED_PDF = "dbc93f944ef98c624415210469a75f35027c27280c460b4764b449b3397df5ab"   # with the triangles and the old names
NAMES = {"Five-observable result, projected": "Our result", "Separate two-dimensional result": "Separate 2D unfolding",
         "Two-dimensional IBU, ten iterations": "Our binned IBU"}
KEPT = ["MINERvA, with its uncertainty", "Fewer than 100 simulated events"]


def render(fig, kind):
    b = io.BytesIO()
    fig.savefig(b, format=kind, dpi=200, bbox_inches="tight", metadata={"pdf": {"CreationDate": None}, "png": {"Software": None}}[kind])
    return b.getvalue()


def pixels(fig):
    """The whole canvas as RGBA, not cropped, so that two drawings can be compared pixel by pixel."""
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba()).copy()


def page(pdf):
    """The PDF's page, its one content stream that draws text, as (everything else, the pieces of text). A piece runs from BT to ET."""
    found = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S):
        try:
            s = zlib.decompress(m[1])
        except zlib.error:
            continue
        if b"BT\n" in s:
            found.append(s)
    if len(found) != 1:
        raise SystemExit(f"REFUSE: {len(found)} page streams, not one")
    s = found[0].decode("latin-1")
    piece = re.compile(r"^BT\n.*?^ET$", re.S | re.M)
    return piece.sub("TEXT", s), piece.findall(s)


def box(pdf):
    return re.findall(rb"/MediaBox \[[^]]*\]", pdf)


def rename(fig):
    """Change the three names on this drawing. Returns the new PDF after the checks that nothing else changed."""
    texts = [t for a in fig.axes if a.get_legend() for t in a.get_legend().get_texts()]
    if [t.get_text() for t in texts] != [*NAMES, *KEPT]:
        raise SystemExit("REFUSE: the legend is not the expected one")
    old_pdf, old_px = render(fig, "pdf"), pixels(fig)
    boxes = [t.get_window_extent() for t in texts[:3]]
    for t in texts[:3]:
        t.set_text(NAMES[t.get_text()])
    new_pdf, new_px = render(fig, "pdf"), pixels(fig)
    boxes += [t.get_window_extent() for t in texts[:3]]
    y, x = np.nonzero((old_px != new_px).any(axis=2))
    y = old_px.shape[0] - 1 - y                               # pixel rows count from the top, the boxes from the bottom
    inside = np.zeros(len(x), bool)
    for b in boxes:
        inside |= (x >= b.x0 - 2) & (x <= b.x1 + 2) & (y >= b.y0 - 2) & (y <= b.y1 + 2)
    if not len(x) or not inside.all():
        raise SystemExit(f"REFUSE: {len(x)} pixels changed, {int((~inside).sum())} of them outside the three names")
    (rest, old), (new_rest, new) = page(old_pdf), page(new_pdf)
    changed = [(a, b) for a, b in zip(old, new) if a != b]
    place = [[re.findall(r"^.* (?:Tf|Td|Tm)$", s, re.M) for s in p] for p in changed]
    if rest != new_rest or len(old) != len(new) or len(changed) != 3 or any(not a or a != b for a, b in place) or box(old_pdf) != box(new_pdf):
        raise SystemExit(f"REFUSE: the PDF's page changed in more than three names: rest the same {rest == new_rest}, texts {len(old)} -> {len(new)}, "
                         f"{len(changed)} changed, places {place}, page size {box(old_pdf)} -> {box(new_pdf)}")
    print(f"only the three names differ: {len(x)} pixels, all in the names' boxes; 3 of the page's {len(old)} texts, each in its old place and "
          "font; everything else on the page and its size are the same")
    for a, b in changed:
        print("  -", " ".join(a.split()), "\n  +", " ".join(b.split()))
    return new_pdf


def main():
    out = Path(sys.argv[1])
    raw = FOUR.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FOUR_SHA:
        raise SystemExit("REFUSE: the four results are not the pinned file")
    r = vf.load(raw)
    fig = vf.draw(r, vf.thin_bins())
    got = hashlib.sha256(render(fig, "pdf")).hexdigest()
    if got != BASE_PDF:
        raise SystemExit(f"REFUSE: without the triangles the figure is {got}, not the committed one")
    for cell, (pt, pz) in MARKED.items():
        i, j = divmod(cell, 16)
        edges = ((vf.PUBLISHED_PT[i], vf.PUBLISHED_PT[i + 1]), (vf.PZ[j], vf.PZ[j + 1]))
        if cell not in r["cells"] or edges != (pt, pz):
            raise SystemExit(f"REFUSE: cell {cell} is {edges}")
        ax = fig.axes[i]
        ax.plot([j + 0.5], [0.965], transform=ax.get_xaxis_transform(), ls="none", marker="v", ms=6, mfc="none", mec="black", mew=1.0,
                zorder=6, clip_on=False)
    got = hashlib.sha256(render(fig, "pdf")).hexdigest()
    if got != MARKED_PDF:
        raise SystemExit(f"REFUSE: with the triangles the figure is {got}, not the installed one")
    if rename(fig) != render(fig, "pdf"):
        raise SystemExit("REFUSE: two renderings of the same drawing differ")
    out.mkdir()
    for kind in ("pdf", "png"):
        b = render(fig, kind)
        (out / f"muon_four_way_ratio.{kind}").write_bytes(b)
        print(hashlib.sha256(b).hexdigest(), f"muon_four_way_ratio.{kind}")


if __name__ == "__main__":
    main()
