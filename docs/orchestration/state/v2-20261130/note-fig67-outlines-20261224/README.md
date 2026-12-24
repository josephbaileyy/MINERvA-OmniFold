# Figs. 6 and 7 of the note with outlined bins: PRELIMINARY (2026-12-24)

The two figures of `v2-5d-20261222/projection/note-figures/`, drawn by the same program from the same inputs, with an outline around the bins listed in `../model-bias-cover-20261224/marks.json`. Those bins, their rule and their wording are tier3-design's; Joseph asked for the mark on 2026-12-24. The outline changes no number in the figures.

    /home/agent/miniconda3/bin/python3 nd-unfolding/v2_note_figures.py projected \
        --readout docs/orchestration/state/v2-5d-20261222/projection --genie GENIE_DIR \
        --outline docs/orchestration/state/v2-20261130/model-bias-cover-20261224/marks.json --out NEW_DIR

`GENIE_DIR` holds the rebuilt GENIE reference files; their sha256 are in `figures.json.txt`, with those of all other inputs, the program and the outlined bins.

- `paper_fig2_joint.pdf` fb5ccf0d3b9bf151747aff77ce5896f41a167048863694f6bddbcd5f9143cd8d
- `q3_excess_projection.pdf` 65ca5664dba43def305bd75ed4afade485b6c3bfcc77c83e674e68cb0b321c70

The program draws seven files. The other five came out byte for byte as they are installed. Without `--outline`, all seven do. `nd-unfolding/tests/test_v2_note_figures.py` tests the option.
