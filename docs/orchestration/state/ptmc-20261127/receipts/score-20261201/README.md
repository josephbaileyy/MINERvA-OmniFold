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

## The reading (a separate commit, after the outputs above)

**The STOP** is `C-D4: the committed central marker's sha256` (`STOP.json.txt`, with no traceback). It comes from
`ptmc_score.py:356`:
`need(sha256(repo / CENTRAL_MARKER) == CONST["CENTRAL_MARKER_SHA"], ...)`.

**Why it fired. It is a defect in the scorer's constant, not in the data.**
- `CENTRAL_MARKER` is the committed `fd/receipts-ref-c2c1/step2/units-centrals/c2_central.done`. Its own bytes hash
  to `ec421654571aa9b883cdc4f18e0b2cec88270b5dbb78a21538b7e5c4c35fc534`:
  - in this checkout, as the git object at `b216af90`, at M `ace6e555`, and at its only commit `ae416a1f0`;
  - c2-efficiency's fetch manifest records the same value for `c2_central.done`.
- `CONST["CENTRAL_MARKER_SHA"]` is `929d0e78…43b76f4`. That is the sha256 of `c2_central.npz`, which the marker
  *records inside itself* under its `"sha256"` key. It is what IBUB, IBUKT and c2-efficiency pin for the npz.
- The intended meaning is the marker file's own bytes. The scorer's fixture test sets `CENTRAL_MARKER_SHA` to
  `sha(marker_dir / "units-centrals" / "c2_central.done")` (`test_ptmc_score.py:255`). Because that test patches
  `CONST`, the real value was never exercised against the real marker. The binding's self-checks covered
  `check_bytes`, not `ref_markers`.
- **The data are intact.** The staged `d4/c2_central.npz` hashes to `929d0e78…`, exactly the value the marker records.

**What follows.**
- The scorer failed closed as designed: no reading, nothing classified.
- A fix sets `CENTRAL_MARKER_SHA` to `ec421654…`. That changes `ptmc_score.py`'s bytes and so its PINS `own` value,
  which needs a new binding with its own review before any re-score. That is the director's decision.
- Nothing else in the run is in question:
  - S0's checks, the tars and the 207 units passed;
  - the scorer stops at its first failed control, so it is not known whether a later control would also fail.
