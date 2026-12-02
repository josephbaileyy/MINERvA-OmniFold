# s5p's eavailW_band pin and the note's current figure (2026-12-02)

The director ruled on 2026-12-02 (option c): s5p's tier A and tier B read s5p's own stage-7 `eavailW_band.pdf` from its
git blob at `f5ed4704` (pin `555c5f1e…`, unchanged), not from the checkout. The checkout copy has been the note's later
drawing since 2026-11-15:
- 11-15: the figstyle restyle, drawn from pre-repair arrays;
- 11-17: the palette restyle;
- 11-20: the redraw from the repaired predictions with ratio panels (`337be2a3`);
- then the stamp removal (`9e71e493`).

`check_eavailw_current.sh` is the note figure's own regeneration check. It regenerates the current figure from its
committed inputs, the four s5p repaired predictions (sha-matched to the s5p archive) and the family5 data arrays, through
both recorded producers, and compares each step bitwise:
- the redraw against the git blob at `c4204502`;
- the stamp removal against `make_figures.sh`'s `install_current_fig` digest and the installed file.

Its result is `check_eavailw_current.txt`: **CHECK PASS**, both steps EQUAL. It ran on macOS with figenv/rootmpl3108
(ROOT, matplotlib) and figenv/pdfedit (pikepdf) as named in the two records' CHECKS files. It needs those environments,
so it is not part of CI.
