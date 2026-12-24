# The four-way figure with triangles above two bins: PRELIMINARY (2026-12-23)

`make_marks.py` draws the committed figure of `v2-5d-20261222/projection/figure/` with its own program, refuses if that isn't the committed PDF byte for byte, and adds one open triangle above each of two bins:
pT 0.15 to 0.25 GeV/c with p∥ 20 to 40 and 40 to 60 GeV/c. There the summed result is less accurate than the separate 2D unfolding in pseudo-experiments (`v2-5d-20261222`, comparison V2-COVCMP; the marks are tier3-design's).
That is the figure installed first (sha256 dbc93f94...).

**New names in the legend (the same day, for the note's one name per result):** the program then renames three entries on the same drawing. "Five-observable result, projected" is now "Our result", "Separate two-dimensional result" is
"Separate 2D unfolding", and "Two-dimensional IBU, ten iterations" is "Our binned IBU". It refuses unless the marked figure is the installed one byte for byte, every changed pixel lies in the three names, and nothing else on the PDF's page
changes. `run-names.txt` is its output: PASS, new PDF sha256 ca56fea5e3758d22c84127e6c2f057eafa435511388c6636ed538e275f814f1b. `run1-refused.txt` is a first run that refused and wrote nothing: the check of the page expected each text on one
line, and the PDF writes a long one on several. Both versions of the program were read by the director before they ran.

    /home/agent/miniconda3/bin/python3 -I make_marks.py NEW_DIR      (matplotlib 3.10.1, numpy 1.26.4)
