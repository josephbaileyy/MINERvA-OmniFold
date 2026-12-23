# IBU trace: where the last 0.2 sits (steps 2 and 3)

**State, 2026-12-23: done.** The one run was made and is read in `RESULT.md`: with both counting changes the last 0.2 is spread out, and neither check removes it. `COUNTING-2021.md` says how the 2021 paper counted; it was written before the run. Output and record: `run/`.

- `PLAN.md`: the plan, approved by the director on 2026-12-23, with one dated addition (1,000 sets of random reading errors for Fig. 5).
- `trace2d.py`: reads three committed files at pinned sha256s (the November run's records, the published result, the paper's Fig. 5 as read from the PDF). No NERSC, no unfolding.
  - `--controls` prints only the known totals. Without it, everything in the plan is printed as JSON. If a control fails, nothing per bin is printed (exit 8); a wrong input file exits 7.
- `tests/test_trace2d.py`: 20 tests, on made-up results except for the controls. `tests/mutants_trace2d.py` plants 32 faults one at a time; its output is `tests/mutants-result.txt`.

**Controls on the real files, run now:** 0.538050, 0.195451, 0.365770 and 0.205305 are reproduced, and so are 0.472880 and 0.331373 for 5 and 15 iterations, each to 1e-9.

Fig. 5 leaves 19 cells blank. The script stops if one of them is among the 205 published cells.

    python3 -I -B trace2d.py --controls
    python3 -B tests/test_trace2d.py
