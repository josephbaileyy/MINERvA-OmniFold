#!/usr/bin/env python3
"""Fig. 5 typography over the pinned r3 map and histogram recipe."""

from pathlib import Path
import sys

from matplotlib.collections import QuadMesh
from matplotlib.container import BarContainer
from matplotlib.patches import Rectangle

from redraw import run_installed


R3 = Path(__file__).resolve().parents[2] / "note-figround3-20261121/tools/compose_fig3_r3.py"
R3_SHA = "c19395108f2d530246c00f00c11d95675ae10077e643318defb2a043aa17fd08"


def pull_panels(fig, tags):
    def unique_panel(matches, role):
        if len(matches) != 1:
            raise RuntimeError(f"Q11b Fig. 5 expected one {role} axes, found {len(matches)}")
        ax, = matches
        if getattr(ax, "_colorbar", None) is not None or ax.get_label() == "<colorbar>":
            raise RuntimeError(f"Q11b Fig. 5 {role} axes is a colour bar")
        return ax

    plot_axes = [ax for ax in fig.axes if getattr(ax, "_colorbar", None) is None
                 and ax.get_label() != "<colorbar>"]
    # r3's installed map is an AxesImage (imshow). Also accept a mesh on a plot axes.
    map_ax = unique_panel([ax for ax in plot_axes if ax.images
                           or any(isinstance(c, QuadMesh) for c in ax.collections)], "map")
    hist_ax = unique_panel([ax for ax in fig.axes if any(
        isinstance(c, BarContainer) and c.patches and all(isinstance(p, Rectangle) for p in c.patches)
        for c in ax.containers)], "histogram")
    if map_ax is hist_ax:
        raise RuntimeError("Q11b Fig. 5 map and histogram share an axes")
    return list(zip((map_ax, hist_ax), tags, strict=True))


if __name__ == "__main__":
    run_installed(R3, sys.argv[1:], R3_SHA, {"MEFHC_5iter_pull_full": (7.0, ("(a)", "(b)"), 5)},
                  select_panels=pull_panels)
