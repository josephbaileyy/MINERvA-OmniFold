#!/usr/bin/env python3
"""Fig. 5 typography over the pinned r3 map and histogram recipe."""

from pathlib import Path
import sys

from redraw import run_installed


R3 = Path(__file__).resolve().parents[2] / "note-figround3-20261121/tools/compose_fig3_r3.py"
R3_SHA = "c19395108f2d530246c00f00c11d95675ae10077e643318defb2a043aa17fd08"

if __name__ == "__main__":
    run_installed(R3, sys.argv[1:], R3_SHA, {"MEFHC_5iter_pull_full": (7.0, [(0, "(a)"), (1, "(b)")], 5)})
