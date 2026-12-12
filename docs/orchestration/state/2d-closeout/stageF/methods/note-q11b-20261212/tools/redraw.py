"""Apply Q11b text edits after the installed recipe has completed its own checks."""

import hashlib
from pathlib import Path
import re
import runpy
import sys

from matplotlib.figure import Figure
from matplotlib.text import Text

sys.path.insert(0, str(Path(__file__).resolve().parents[8] / "publication/release/figs"))
try:
    from make_figs import check_panel_letters
finally:
    sys.path.pop(0)


SERIF_PT = 8.2
MATH_PT = 8.7
SCRIPT_BASE_PT = 12.4  # MathText's single-level scripts use 0.7 times the base size.
PANEL_PT = 9.0
PAD_IN = 0.05


def font_floor(string):
    math = re.findall(r"\$([^$]+)\$", string)
    if any("^" in part or "_" in part for part in math):
        return SCRIPT_BASE_PT
    return MATH_PT if math else SERIF_PT


def separate_projection_labels(fig, renderer):
    """Clear the ratio label if larger math scripts lengthen the spectrum label."""
    top, bottom = fig.axes
    upper_box = top.yaxis.label.get_window_extent(renderer)
    lower_box = bottom.yaxis.label.get_window_extent(renderer)
    if upper_box.overlaps(lower_box):
        x, y = top.transAxes.inverted().transform(top.yaxis.label.get_transform().transform(
            top.yaxis.label.get_position()))
        gap = renderer.points_to_pixels(2)
        shift = (lower_box.y1 - upper_box.y0 + gap) / top.bbox.height
        top.yaxis.set_label_coords(x, y + shift)
        fig.canvas.draw()


def resize(fig, width, panels, clearance):
    """Fit printed font floors to the new tight page, without repacking the plots."""
    letters = [ax.annotate(tag, (0, 1), xycoords="axes fraction", xytext=(0, clearance),
                           textcoords="offset points", va="bottom", fontfamily="DejaVu Serif")
               for ax, tag in panels]
    fig.canvas.draw()
    texts = [(t, t.get_fontsize()) for t in fig.findobj(Text) if t.get_visible() and t.get_text().strip()]
    renderer = fig.canvas.get_renderer()
    for _ in range(12):
        page = fig.get_tightbbox(renderer).padded(PAD_IN)
        scale = width / page.width
        for t, old in texts:
            value = t.get_text()
            size = PANEL_PT / scale if t in letters else max(old, font_floor(value) / scale)
            t.set_fontsize(size)
        fig.canvas.draw()
        if abs(fig.get_tightbbox(renderer).padded(PAD_IN).width - page.width) < 0.0001:
            break
    else:
        raise RuntimeError("Q11b font sizing did not converge")
    if len(fig.axes) == 2 and fig.axes[0].get_shared_x_axes().joined(*fig.axes):
        separate_projection_labels(fig, renderer)
    check_panel_letters(fig, letters)


def run_installed(recipe, args, expected_sha, edits, *, select_panels=None):
    """Retain the final saves, then redraw from the retained figures using the capture hook."""
    if hashlib.sha256(recipe.read_bytes()).hexdigest() != expected_sha:
        raise SystemExit(f"Q11b: installed recipe digest differs for {recipe}")
    save = Figure.savefig
    jobs = {}

    def remember(fig, filename, *args, **kwargs):
        if isinstance(filename, (str, Path)) and Path(filename).stem in edits:
            path = Path(filename)
            jobs[path] = (fig, args, kwargs)
            # The installed recipes still need their files for page checks. A stream
            # save bypasses capture_palette's filename hook until after the resize.
            options = dict(kwargs)
            options["format"] = options.get("format") or path.suffix.lstrip(".")
            with path.open("wb") as stream:
                return save(fig, stream, *args, **options)
        return save(fig, filename, *args, **kwargs)

    argv = sys.argv
    Figure.savefig = remember
    try:
        sys.argv = [str(recipe), *args]
        runpy.run_path(str(recipe), run_name="__main__")
    finally:
        sys.argv = argv
        Figure.savefig = save

    pdfs = {path.stem for path in jobs if path.suffix == ".pdf"}
    if pdfs != set(edits):
        raise RuntimeError(f"Q11b expected {sorted(edits)}, captured {sorted(pdfs)}")
    if len({path.name for path in jobs}) != len(jobs):
        raise RuntimeError("Q11b found multiple output paths with the same capture filename")
    for stem, (width, tags, clearance) in edits.items():
        paths = [path for path in jobs if path.stem == stem]
        fig = jobs[paths[0]][0]
        panels = select_panels(fig, tags) if select_panels else [(fig.axes[i], tag) for i, tag in tags]
        resize(fig, width, panels, clearance)
        for path in paths:
            saved_fig, args, kwargs = jobs[path]
            if saved_fig is not fig:
                raise RuntimeError(f"Q11b found different figures for {stem}")
            save(fig, path, *args, **dict(kwargs, bbox_inches="tight", pad_inches=PAD_IN))
