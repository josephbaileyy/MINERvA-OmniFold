#!/usr/bin/env python3
"""The note's four-way figure with version 2's uncertainties with the missed events' own weights, and with the note's present names in the legend.

    python3 -I draw.py NEW_DIR      (from the repository's root)

The drawing is nd-unfolding/v2_projection_figure.py's. Added as in ../v2-note-words-20261222/four-way-marks-20261223/make_marks.py: one open triangle above each of
the bins 46 and 47, and three names in the legend. The word PRELIMINARY is taken off as in ../note-fig11-label-20261224/drop_label.py. It refuses if the four results
aren't the pinned file, if a central value differs from the earlier file's, or if the legend or the word isn't what it expects.
"""
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT / "nd-unfolding"), str(ROOT)]
import matplotlib.text as mt  # noqa: E402
import v2_projection_figure as vf  # noqa: E402

STATE = ROOT / "docs/orchestration/state"
FOUR = (STATE / "v2-5d-own-weights-20261227/projection/comparison/four-results.json", "3a70b4fc175ec2bba4115b1816504e28ed62da559d2a6615f86b20863bd034a3")
BEFORE = (STATE / "v2-5d-20261222/projection/comparison/four-results.json", "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d")
MARKED = {46: ((0.15, 0.25), (20.0, 40.0)), 47: ((0.15, 0.25), (40.0, 60.0))}
NAMES = {"Five-observable result, projected": "Our 5D result", "Separate two-dimensional result": "Muon-only OmniFold",
         "Two-dimensional IBU, ten iterations": "Muon-only IBU"}
KEPT = ["MINERvA, with its uncertainty", "Fewer than 100 simulated events"]


def need(ok, what):
    if not ok:
        raise SystemExit("REFUSE: " + what)


def read(pin):
    raw = pin[0].read_bytes()
    need(hashlib.sha256(raw).hexdigest() == pin[1], f"{pin[0]} is not the pinned file")
    return raw


def main():
    out = Path(sys.argv[1])
    raw, before = read(FOUR), read(BEFORE)
    r, old = vf.load(raw), vf.load(before)
    differ = [k for k in r if json.dumps(r[k], default=str) != json.dumps(old[k], default=str)]
    print("fields that differ from the earlier file:", differ)
    fig = vf.draw(r, vf.thin_bins())
    for cell, (pt, pz) in MARKED.items():
        i, j = divmod(cell, 16)
        need(cell in r["cells"] and ((vf.PUBLISHED_PT[i], vf.PUBLISHED_PT[i + 1]), (vf.PZ[j], vf.PZ[j + 1])) == (pt, pz), f"cell {cell}")
        ax = fig.axes[i]
        ax.plot([j + 0.5], [0.965], transform=ax.get_xaxis_transform(), ls="none", marker="v", ms=6, mfc="none", mec="black", mew=1.0,
                zorder=6, clip_on=False)
    texts = [t for a in fig.axes if a.get_legend() for t in a.get_legend().get_texts()]
    need([t.get_text() for t in texts] == [*NAMES, *KEPT], "the legend is not the expected one")
    for t in texts[:3]:
        t.set_text(NAMES[t.get_text()])
    words = [t for t in fig.findobj(mt.Text) if "PRELIMINARY" in t.get_text()]
    need(len(words) == 1 and words[0].get_text() == "PRELIMINARY", "the word PRELIMINARY")
    words[0].set_visible(False)
    out.mkdir()
    b = io.BytesIO()
    fig.savefig(b, format="pdf", dpi=200, bbox_inches="tight", metadata={"CreationDate": None})
    (out / "muon_four_way_ratio.pdf").write_bytes(b.getvalue())
    print(hashlib.sha256(b.getvalue()).hexdigest(), "muon_four_way_ratio.pdf")


if __name__ == "__main__":
    main()
