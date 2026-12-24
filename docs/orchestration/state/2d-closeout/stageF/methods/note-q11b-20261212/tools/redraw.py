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


def run_installed(recipe, args, expected_sha, edits, *, select_panels=None,
                  run_recipe=runpy.run_path, legacy_pages=None):
    """Defer the requested PDFs until their typography is ready, then save through capture_palette."""
    if hashlib.sha256(recipe.read_bytes()).hexdigest() != expected_sha:
        raise SystemExit(f"Q11b: installed recipe digest differs for {recipe}")
    save = Figure.savefig
    jobs = {}

    def remember(fig, filename, *args, **kwargs):
        if isinstance(filename, (str, Path)) and Path(filename).stem in edits:
            path = Path(filename)
            if path.suffix == ".png":
                return  # The laptop driver consumes only the checked PDFs.
            if path.suffix != ".pdf" or path.stem in jobs:
                raise RuntimeError(f"Q11b expected one PDF save for {path.stem}, got {path}")
            if legacy_pages is not None:
                # r5 computed the old PDF page with the PDF renderer already.
                box = kwargs["bbox_inches"]
                legacy_pages[path] = (72 * box.width, 72 * box.height)
            jobs[path.stem] = (fig, path, args, kwargs)
            return
        return save(fig, filename, *args, **kwargs)

    argv = sys.argv
    Figure.savefig = remember
    try:
        sys.argv = [str(recipe), *args]
        run_recipe(str(recipe), run_name="__main__")
    finally:
        sys.argv = argv
        Figure.savefig = save

    if jobs.keys() != edits.keys():
        raise RuntimeError(f"Q11b expected {sorted(edits)}, got PDF save requests for {sorted(jobs)}")
    for stem, (width, tags, clearance) in edits.items():
        fig, path, args, kwargs = jobs[stem]
        panels = select_panels(fig, tags) if select_panels else [(fig.axes[i], tag) for i, tag in tags]
        resize(fig, width, panels, clearance)
        save(fig, path, *args, **dict(kwargs, bbox_inches="tight", pad_inches=PAD_IN))
