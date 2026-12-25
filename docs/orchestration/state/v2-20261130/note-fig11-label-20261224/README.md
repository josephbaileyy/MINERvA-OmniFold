# The note's four-way figure without the word PRELIMINARY (2026-12-24)

For the release. `drop_label.py` repeats the drawing of `../v2-note-words-20261222/four-way-marks-20261223/make_marks.py`, refuses if that isn't the installed figure (ca56fea5...) byte for byte, and takes the one word off the same drawing. It refuses unless every pixel that changes lies in the word's box and the page loses exactly that text.

    /home/agent/miniconda3/bin/python3 -I drop_label.py NEW_DIR      (matplotlib 3.10.1, numpy 1.26.4)

Result: 418 pixels, all in the word's box; `muon_four_way_ratio.pdf` 4dfe127ea81b54f86b4a9b77fa6dd5c43bc55688eb21b196906350d56516c953.
