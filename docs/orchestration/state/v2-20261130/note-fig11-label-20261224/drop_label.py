#!/usr/bin/env python3
"""The four-way figure for the release: the installed one without the word PRELIMINARY.

    python3 -I drop_label.py NEW_DIR      (from the repository's root)

It repeats make_marks.py's drawing, refuses if that isn't the installed figure byte for byte, takes the one text PRELIMINARY off
the same drawing, and refuses unless every pixel that changes lies in that text's box and the PDF's page loses exactly that text.
"""
import hashlib
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SRC = ROOT / "docs/orchestration/state/v2-20261130/v2-note-words-20261222/four-way-marks-20261223/make_marks.py"
SRC_SHA = "586633317205865303e0de2846dd541aa1f4f9dad408f913db7ac9875ae9c694"
INSTALLED = "ca56fea5e3758d22c84127e6c2f057eafa435511388c6636ed538e275f814f1b"
WORD = "PRELIMINARY"


def main():
    out = Path(sys.argv[1])
    if hashlib.sha256(SRC.read_bytes()).hexdigest() != SRC_SHA:
        raise SystemExit("REFUSE: make_marks.py is not the committed one")
    spec = importlib.util.spec_from_file_location("make_marks", SRC)
    mm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mm)
    import matplotlib.text as mt
    np, kept = mm.np, {}
    draw = mm.vf.draw
    mm.vf.draw = lambda *a: kept.setdefault("fig", draw(*a))       # the drawing that make_marks.py works on
    tmp = out.with_name(out.name + ".marks")
    sys.argv = [str(SRC), str(tmp)]
    mm.main()
    fig = kept["fig"]
    if hashlib.sha256((tmp / "muon_four_way_ratio.pdf").read_bytes()).hexdigest() != INSTALLED:
        raise SystemExit("REFUSE: the drawing is not the installed figure")
    words = [t for t in fig.findobj(mt.Text) if WORD in t.get_text()]
    if len(words) != 1 or words[0].get_text() != WORD:
        raise SystemExit(f"REFUSE: {[t.get_text() for t in words]}")
    old_pdf, old_px, box = mm.render(fig, "pdf"), mm.pixels(fig), words[0].get_window_extent()
    words[0].set_alpha(0)                                          # keeps the page's size, which follows the texts
    words[0].set_visible(False)
    new_pdf, new_px = mm.render(fig, "pdf"), mm.pixels(fig)
    y, x = np.nonzero((old_px != new_px).any(axis=2))
    y = old_px.shape[0] - 1 - y
    inside = (x >= box.x0 - 2) & (x <= box.x1 + 2) & (y >= box.y0 - 2) & (y <= box.y1 + 2)
    if not len(x) or not inside.all():
        raise SystemExit(f"REFUSE: {len(x)} pixels changed, {int((~inside).sum())} of them outside the word")
    (_, old), (_, new) = mm.page(old_pdf), mm.page(new_pdf)
    gone = [t for t in old if t not in new]
    if len(old) != len(new) + 1 or len(gone) != 1 or [t for t in old if t != gone[0]] != new or mm.box(old_pdf) != mm.box(new_pdf):
        raise SystemExit(f"REFUSE: texts {len(old)} -> {len(new)}, gone {gone}, page size {mm.box(old_pdf)} -> {mm.box(new_pdf)}")
    out.mkdir()
    for kind in ("pdf", "png"):
        b = mm.render(fig, kind)
        (out / f"muon_four_way_ratio.{kind}").write_bytes(b)
        print(hashlib.sha256(b).hexdigest(), f"muon_four_way_ratio.{kind}")
    print(f"only the word differs: {len(x)} pixels, all in its box; the page lost this text: {' '.join(gone[0].split())}")


if __name__ == "__main__":
    main()
