# PTMC re-score under PTMC-BINDING-3 (2026-12-01): ptmc_score.py returned rc 0. Committed before it is interpreted.

**The authority:** the director's GO for one run of
`bash ~/ptmc-score-plan/rescore.sh c89809f636151e9b4f6af3ba63a954c1e3d66ef1`, #1582's merge (PTMC-BINDING-3,
`launch/bound/PINS-B3.json`). It is local; there was no NERSC connect.

**The script** is `rescore.sh.txt`, sha256 `811efa7a79fbee3651e1603c89f53fb77c837a463b76c9648624f68446cac073`. It was checked just before the run (`rescore-sha-check.txt`). Every
pin is read from PINS-B3.json at the merge, or from `tars.sha256`, by command. No thread variables were set or added
(none in the environment).

**The run:** from 2026-12-01T07:19:59Z to 2026-12-01T07:21:27Z. The wrapper's rc is 0 (`rescore-rc.txt`); its stdout and stderr are
`rescore-stdout.txt` and `rescore-stderr.txt`.
- The pins and inputs were verified: `ptmc_score.py` and `make_tree.sh` equal PINS-B3 `own`, the rows equal PINS-B3
  `rows`, and both tars equal `tars.sha256`.
- The outputs were rebuilt in a new empty directory: 207 units, d4, and the tree (`make_tree.txt`).
- **`ptmc_score.py` rc 0** (`score-rc.txt`). Per its docstring, rc 0 means a reading was written.

**The scorer's outputs,** verbatim: `score-rc.txt`, `score-stdout.txt`, `score-stderr.txt`, and `score.json.txt` (the
scorer's `score.json`, sha256 `d8d2c166a0239b82fbb9fd180913377bd72fda315400b76daae7b3aa8ce7140c`).

The rule: whichever rc comes is taken, with no retry and no edit. The reading follows in a separate commit, after
this one.

## The reading (a separate commit, after the outputs above)

All numbers below are copied by script from `score.json.txt`; none is typed.

**Disposition:** `formed`, with primary K = 10. **PTMC-R1 = `marginal`, PTMC-B = `differ`.**

**The controls**, all as the scorer recorded them:
- `C-UNITS`: pass
- `C-PINS`: pass
- `C-CELLS`: pass
- `C-PUB`: pass
- `C-GRID`: pass
- `C-FIX`: pass
- `C-DEN`: pass
- `C-NORM`: pass
- `C-MOVE`: pass
- `C-COUPLE`: pass (p_off_c True, p_R_c True)
- `C-BASE`: pass
- `C-REPOFF`: pass
- `C-DRAW-R`: pass
- `C-D4`: absent [], mismatch [], skipped []
- `C-SHAPE`: pass

**The readings** (T against the replica distribution's q95 and max, at rank 50, Hartlap factor 0.743719):

| reading | T | q95 | max | T/q95 | rank | replicas | reads |
|---|---|---|---|---|---|---|---|
| R_K10 | 128.4904 | 74.9329 | 130.7162 | 1.7147 | 50 | 200 | marginal |
| B_K10 | 129.1308 | 76.8980 | 97.7548 | 1.6792 | 50 | 200 | differ |
| R_K5 | 187.8360 | 76.5934 | 180.6102 | 2.4524 | 50 | 200 | differ |
| B_K5 | 191.8243 | 79.3192 | 102.2782 | 2.4184 | 50 | 200 | differ |

The declaration (`PTMC-DECLARATION.md`), verbatim: "The primary answer is PTMC-R1, the R test alone." K = 5 "is computed
identically and is not primary" and "is reported in the same form. Only K = 10 enters §5."

**The statement the scorer selected:** row 2, verbatim:

> Under R (one shared refinement), the paired test reads marginal, where under the production convention in REF-C2C1's separate-refit protocol, on the same draws, N and rank, it reads differ. The two arms also differ in refinement protocol, so the change of reading is not isolated to the convention.

Its scope, verbatim: "statistical detectability in the retained rank-50 modes, at K = 10".

This reading is the scorer's, formed under the declaration's rules. Nothing here re-classifies it.
