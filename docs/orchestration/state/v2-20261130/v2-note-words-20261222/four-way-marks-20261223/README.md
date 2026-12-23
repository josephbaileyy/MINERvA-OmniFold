# The four-way figure with triangles above two bins: PRELIMINARY (2026-12-23)

`make_marks.py` draws the committed figure of `v2-5d-20261222/projection/figure/` with its own program, refuses if that isn't the committed PDF byte for byte, and adds one open triangle above each of two bins:
pT 0.15 to 0.25 GeV/c with p∥ 20 to 40 and 40 to 60 GeV/c. There the summed result is less accurate than the separate 2D unfolding in pseudo-experiments (`v2-5d-20261222`, comparison V2-COVCMP; the marks are tier3-design's).
Nothing else in the figure changes.

    /home/agent/miniconda3/bin/python3 -I make_marks.py NEW_DIR      (matplotlib 3.10.1, numpy 1.26.4)
