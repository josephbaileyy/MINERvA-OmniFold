#!/usr/bin/env python3
"""The four-way figure with triangles above two bins (tier3-design, V2-COVCMP, text 2). PRELIMINARY.

    python3 -I make_marks.py NEW_DIR      (from the repository's root)

It draws ens-build's committed figure with ens-build's own program, refuses if that is not the committed file byte for byte,
and then adds one open black triangle at the top edge above each of the bins 46 and 47.
"""
import hashlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "nd-unfolding"), str(ROOT)]
import v2_projection_figure as vf  # noqa: E402

FOUR = ROOT / "docs/orchestration/state/v2-5d-20261222/projection/comparison/four-results.json"
FOUR_SHA = "17b405c0ddd560e9fa2caab525e6d245b0c584b9ecbac1c2a909f702a05ca52d"
BASE_PDF = "dd648570bc7e63ebe86a3eb764d5c55578f48ea306245ba650cb359d11b8f502"
MARKED = {46: ((0.15, 0.25), (20.0, 40.0)), 47: ((0.15, 0.25), (40.0, 60.0))}   # cell: its pT and p_parallel edges


def render(fig, kind):
    b = io.BytesIO()
    fig.savefig(b, format=kind, dpi=200, bbox_inches="tight", metadata={"pdf": {"CreationDate": None}, "png": {"Software": None}}[kind])
    return b.getvalue()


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
    out.mkdir()
    for kind in ("pdf", "png"):
        b = render(fig, kind)
        (out / f"muon_four_way_ratio.{kind}").write_bytes(b)
        print(hashlib.sha256(b).hexdigest(), f"muon_four_way_ratio.{kind}")


if __name__ == "__main__":
    main()
