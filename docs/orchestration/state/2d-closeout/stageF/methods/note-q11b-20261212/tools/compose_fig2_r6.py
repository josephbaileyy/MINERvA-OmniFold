#!/usr/bin/env python3
"""Fig. 4 typography over the pinned r5 recipe, which also writes the legend strip."""

from pathlib import Path
import sys

from redraw import run_installed

R5 = Path(__file__).resolve().parents[2] / "note-fig2labels-20261130/tools/compose_fig2_r5.py"
R5_SHA = "6a0e9793d203e019a52e96c3cfdd102b42f0805948faef1978bf38508bf757e1"
PANELS = {
    "MEFHC_5iter_xsec_proj_pt": (3.43, [(0, "(a)")], 17),
    "MEFHC_5iter_xsec_proj_pz": (3.43, [(0, "(b)")], 17),
}


if __name__ == "__main__":
    run_installed(R5, sys.argv[1:], R5_SHA, PANELS)
