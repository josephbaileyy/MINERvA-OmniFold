#!/usr/bin/env python3
"""Run capture_palette with original array dtypes and direct legend saves included."""

from collections import Counter
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg

METHODS = Path(__file__).resolve().parents[2]
CAPTURE = METHODS / "note-figstyle-20261117/tools/capture_palette.py"
sys.path.insert(0, str(METHODS / "fig-restyle-20261031/tools"))
import artists

LEGEND = "MEFHC_5iter_xsec_proj_legend.pdf"


class CapturedArrays(dict):
    """The standard palette arrays and the same artist fields before normalization."""

    def __init__(self, arrays, raw):
        super().__init__(arrays)
        self.raw = raw


def collect(fig):
    # Refresh text transforms on Agg after the PDF backend restores the canvas.
    fig.canvas.draw()
    arrays, index = original_collect(fig)
    raw = {}
    for i, (_, _, _, fields, _) in enumerate([*artists.items(fig), *artists.hist_inputs(fig)]):
        for key, value in sorted(fields.items()):
            if isinstance(value, str):
                continue
            name = f"i{i}.{key}"
            raw[name] = np.asarray(value)
            if np.ma.isMaskedArray(value):
                raw[name + ".mask"] = np.ma.getmaskarray(value)
    if raw.keys() != arrays.keys():
        raise ValueError("Q11b: raw and normalized capture members differ")
    return CapturedArrays(arrays, raw), index


def write(stem, arrays, index):
    original_write(stem, arrays, index)
    np.savez(f"{stem}.raw.npz", **arrays.raw)


def capture_direct_legend(out, canvas, filename, *args, **kwargs):
    result = original_print(canvas, filename, *args, **kwargs)
    if isinstance(filename, (str, Path)) and Path(filename).name == LEGEND:
        fig = canvas.figure
        stem = out / LEGEND
        arrays, index = artists.collect(fig)
        artists.write(stem, arrays, index)
        # The driver also requires byte identity apart from the PDF date for this strip.
        stem.with_suffix(".pdf.texts").write_text(json.dumps({
            "size_in": fig.get_size_inches().tolist(),
            "texts": artists.texts(fig),
            "text_overlaps": [],
        }, indent=1) + "\n")
    return result


def main():
    global original_collect, original_write, original_print
    original_collect = artists.collect
    original_write = artists.write
    original_print = FigureCanvasAgg.print_figure
    out = Path(sys.argv[1])
    expected = Counter(os.environ.get("Q11B_SINGLE_SAVE", "").split())
    saved = Counter()
    captured = Counter()

    def print_figure(canvas, filename, *args, **kwargs):
        if isinstance(filename, (str, Path)) and (name := Path(filename).name) in expected:
            saved[name] += 1
            if saved[name] != 1:
                raise RuntimeError(f"Q11b {name}: more than one PDF save")
        return capture_direct_legend(out, canvas, filename, *args, **kwargs)

    def capture_write(stem, arrays, index):
        name = Path(stem).name
        if name in expected:
            captured[name] += 1
            if captured[name] != 1:
                raise RuntimeError(f"Q11b {name}: more than one palette capture")
        write(stem, arrays, index)

    sys.argv[0] = str(CAPTURE)
    with (patch.object(artists, "collect", collect), patch.object(artists, "write", capture_write),
          patch.object(FigureCanvasAgg, "print_figure", print_figure)):
        try:
            runpy.run_path(str(CAPTURE), run_name="__main__")
        except SystemExit as exit_status:
            if exit_status.code not in (None, 0):
                raise
    if saved != expected or captured != expected:
        raise RuntimeError(f"Q11b expected one save and capture each for {sorted(expected)}; "
                           f"saved {dict(saved)}, captured {dict(captured)}")
    for name in expected:
        print(f"Q11b {name}: one PDF save and one palette capture")


if __name__ == "__main__":
    main()
