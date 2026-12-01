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
