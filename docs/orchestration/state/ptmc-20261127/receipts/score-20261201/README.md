# PTMC score (2026-12-01): ptmc_score.py returned rc 3, a STOP. Committed before it is interpreted.

**The authority:** the director's GO for S0 (the rows fetch) and S1–S3 (the local score); cov2d's
`ACK-COV2D-PTMCROWS-20261201T014403Z` for S0.

**S0, the rows fetch** (`rows-fetch/`):
- one scp of `$R/stage/{oofvc_rows.npz, join.json, rows.sha256}`, from 01:44:21Z to 01:44:31Z, rc 0;
- the fetched files' shas are in `local-sha256.txt`.

**S1–S3** were run by `score.sh.txt` (sha256 `0cebf92a…`, the version that ran). Every pin in it is read from
`PINS.json` at `b216af90` by command, never typed.

**First run** (`score-run-1-stopped-at-pins.txt`): it STOPped at its very first step, "reading PINS.json". The lookup
split the key `own.ptmc_score.py` on its dots. Nothing had been checked, extracted or run. The fix gives each key
level as its own argument, and the second run (`score-run.txt`) went through:
- the pins read from PINS.json are rows `cbf34bd8…cb03` and join `13674f6d0c12…1a4b`;
- the fetched rows and join equal them, and `rows.sha256` carries the rows pin;
- `ptmc_score.py` and `make_tree.sh` equal PINS `own`;
- both tars equal `tars.sha256`;
- S1 extracted 207 units and d4; S2 built the tree (`make_tree.txt`);
- **S3: `ptmc_score.py` rc 3.** Per its docstring, rc 3 means STOP.json is written and nothing is classified.

**The scorer's outputs,** verbatim: `score-rc.txt`, `score-stdout.txt`, `score-stderr.txt`, and `STOP.json.txt`
(STOP.json). No `score.json` was written.

The rule: whichever rc comes is taken, with no retry and no edit. The STOP is read in a separate commit, after this
one.
