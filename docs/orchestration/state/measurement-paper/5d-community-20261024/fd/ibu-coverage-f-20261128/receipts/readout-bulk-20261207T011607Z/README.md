# IBUCOV-F bulk readout: OUT readout-bulk-20261207T011607Z

The bound readout (`../../ibucov_f_readout.py`, sha256 `fa0317ec8705f239ca94c987f832f948cd67064c89323affd5770f011fd78433`) ran
locally at M6 `6eff18d03b2749779cb8c8da7e7108c4598f3003` on the fetch-bulk OUT that #1785 committed
(`../connects-20261206/fetch-bulk-20261206T235621Z/`). It made no NERSC contact.

- **GO:** DIRECTOR-GO-20261207-IBUCOVF-READOUT-ac8e0a8d (single use). It followed a `--check-only` run at
  2026-12-07T01:15:36Z (rc 0, empty read-set check), reported to the director.
- **Launcher:** `launcher/launch-readout-bulk-m6.sh`, sha256 `ac8e0a8d4c567a393af9547119d8e8aea5ebbff2c9c4ee60870297b3945795b5`,
  reviewed by the director before it ran. Its gates:
  - `~/ibucovf-M6` is at M6, on `mut/ibucovf-m6-20261206`, and porcelain-clean;
  - readout, core, scale, frozen record and both `blocks_g2r_<T>.npz` are checked by sha;
  - no thread variable is set;
  - python 3.12.2, numpy 1.26.4 and scipy 1.15.2 (the frozen record's env);
  - load < 12 and free disk ≥ 25 GB;
  - the read set equals #1785's receipt file for file: `shasum -c` over 3397 `x/units` files plus `bound.json`, and
    exactly 3397 files in `x/units`.
- **Run:** 2026-12-07T01:16:07Z → 01:24:30Z (`OUT/start_utc.txt`, `OUT/end_utc.txt`). rc 0 (`OUT/rc.txt`, and
  `launcher_rc=0` in `launcher/launcher-stdout.txt`). `OUT/stderr.txt` is empty. The record's status is OK.
- **Record:** `OUT/ibucov_f.json.txt`. Its bytes are the readout's `ibucov_f.json`, sha256
  `92415c61ac8e109076cf1f1e3942fc7e1eff27c7b4d425218b45ad0c50669cba`. The eight null records
  `OUT/ibucov_f.null_<T>_K<K>_<full|red>.json.txt` were each written, and their sha256 printed (`OUT/stdout.txt`),
  before any error was graded. Every printed sha equals its file's sha.

## Files and names

- `OUT/` is the launcher's OUTDIR, `/Users/josephbailey/ibucov-data/readout-bulk-20261207T011607Z/`, copied byte for
  byte. Each `.json` file is renamed `.json.txt` so that `results_index` never copies a value (the ruling below, item 2).
- `OUT/receipt-SHA256SUMS` is the launcher's own extract of #1785's SHA256SUMS at `229c00a8`, sha256
  `e77b21f74a791298c9c416b4133c701ead2cb2309b0c3b323c5c55fe55e14357`. `OUT/readset.raw` and `OUT/readset-SHA256SUMS`
  are the 3398 read-set lines from it. `OUT/readset-check.txt` is the `shasum -c --quiet` output, which is empty.
- `launcher/launcher-stdout.txt` is the launcher's stdout. It was saved locally as `launcher-stdout-run.txt`.
- **`receipt-SHA256SUMS`** (this folder) is this receipt's SHA256SUMS over the ORIGINAL names and bytes: `./OUT/…`
  with `.json`, and `./launcher/launcher-stdout-run.txt`. To check it, map `.json` → `.json.txt` and
  `launcher-stdout-run.txt` → `launcher-stdout.txt`. All 20 lines match the committed bytes.
- Every file is under 5 MB. The largest, `OUT/ibucov_f.json.txt`, is 747,719 B.

## The director's scale ruling (verbatim, 2026-12-07)

RULING on the scale input (declaration §8 row 10, "O_NOATIME, in the readout fetch"): use the committed copy, no connect. Reason: docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz is 8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d both at M6 and on main (my `git show | shasum`), which is the readout's own SCALE_SHA (ibucov_f_readout.py:37, enforced at :389 through pinned()), so the bytes the declaration names are the bytes read; the row's fetch existed to bring those bytes, and a connect that adds nothing is one more NERSC read for no evidence. This replaces the read MODE of row 10 only; the sha pin, the file and everything else in §8 stand. Put this ruling, verbatim with the three shas, in the receipts README, and I cite it in the routing record.

## The director's routing ruling (verbatim, 2026-12-07; declaration §7, §12)

RULING.
1. The record stands as the IBUCOV-F result. Its reading is §4's fixed text and nothing more; the sizes it prints (χ²/ndf, cell lists) are printed and decide nothing, as declared.
2. Commit it now, on a new branch from main, under fd/ibu-coverage-f-20261128/receipts/readout-bulk-20261207T011607Z/: ibucov_f.json as ibucov_f.json.txt and the eight null files as .json.txt (so results_index never copies a value); stdout, stderr, rc, start and end files; the readset files; receipt-SHA256SUMS over the original names and bytes; the launcher at ac8e0a8d. Tell me each file's size first if any is above 5 MB: that one is pinned by digest instead.
3. README contents: my scale ruling verbatim; this ruling verbatim; §14's "Matched / Not matched" limits verbatim (they are stated with every result); §4's "How each reads" text for the reading that occurred, verbatim, with its last bullet; a table mapping each of §7's thirteen controls to the record field or code line that carries it (use my trace above for C-CELLS and C-MATCH, and check it).
4. Nothing outside that directory carries a grade, count, label or the reading: not the PR title or body, not a commit message, not CATALOG, OUTCOME, KNOWN_ISSUES, the results registry, the status page, a resume note or a message to any lane. PR title: "[receipt] IBUCOV-F readout OUT readout-bulk-20261207T011607Z (rc 0, status OK)".
5. Who may read the record: you and me. cov2d has START, END and rc only and does not open that directory (§12: it holds the COVFIX design); tune-generator's ban already covers the path; limitation-resolver, ibu-chi and the note lanes on the VM are not told the reading. Joseph is told by me.
6. The note: nothing enters v1's text, tables or records now. Under Joseph's 12-02 rule the result is a v1 candidate, but printed text is readable by the COVFIX lane, so any inclusion waits for COVFIX's seal or a ruling of mine that lifts §12 for it. That proposal is mine to route; prepare nothing for the note.
7. Kept data: ~/ibucov-data/in/ blocks_g2r copies and the fetch-bulk tars stay until this receipt is merged and the tape copy of the tars (cov2d's W1 step) has read back; then a literal-path manifest to me before anything is removed.

## Comparability and limits (declaration §14, verbatim; stated with every result)

**Matched:** the same 600 toys and truth rows; the same surrogate law with IBU's own Δ_b(T); the same block recipe
and roles, with G2R-corrected universes; the same null construction; and the same §5.2 criteria with IBU's own k_J and
k_c.

**Not matched, by design:**
- **C_model is carried from OmniFold.** That is why the primary comparison is grade R.
- **C08 is remade for IBU,** which is IBU's analogue, not OmniFold's block.
- **The initial score only:** there is no C_run.
- **KI 85 stays open.**
- **Neither method's toys resample the unfolding simulation,** so that limit is shared.

## The reading

The record's `comparison.IBU10.reading` and `comparison.IBU5.reading` are both "THE JOINT UNDER-COVERAGE IS ALSO SEEN
WITH IBU", and `invalid_tunes` is empty at both. K = 5 is printed beside K = 10 and is never chosen between (§4).
Declaration §4, "How each reads, fixed now", for this reading and its last bullet, verbatim:

- **"Also seen with IBU":** a binned IBU, with its covariance built the same way (C_model aside), also fails COV2D's
  joint criterion at both tunes. The failure is then not specific to OmniFold under this test.
- **None of these says which method is right,** or anything about the data's point (CANNOT AUTHORIZE).

## Declaration §7's thirteen controls: where each is carried

Record fields are paths in `OUT/ibucov_f.json.txt`, where `<T>` ∈ {AR23, G18} and `<K>` ∈ {10, 5}. Code lines are in
`../../ibucov_f_readout.py` (`fa0317ec…`) unless another file is named. Each control is a Stop at its tune: a failure
makes that tune INVALID and the record's status STOP. Every tune here is OK.

| # | §7 control | record field | code |
|---|---|---|---|
| 1 | C-COMPLETE | `tunes.<T>.controls.C-COMPLETE` = `{pass: true, units: 566}`; `fetch.pass` true (3396 files) | `verify_fetch` :195-214, `read_unit` :217-247, set at :314 |
| 2 | C-CELLS | not a named field. Each unit's own C-CELLS is in its declared control set, which `read_unit` requires all pass (C-COMPLETE above); the readout's finiteness check at the representative cells, per K, is a Stop | `UNIT_CONTROLS` :41-44, required at :239-241; Stop at :346-348 |
| 3 | C-PSD | `tunes.<T>.K.<K>.psd` = `{pass: true, min_eig, max_eig}` | `core.psd` (`../../ibucov_f_core.py:113`, −1e-12 of the largest eigenvalue); Stop at :358-360 |
| 4 | C-MATCH | not a named field. Each null's `null.match_rel` in `tunes.<T>.K.<K>.null_full` / `null_red`, and in `OUT/ibucov_f.null_*.json.txt`: all eight between 1.55e-16 and 3.38e-16, against a tolerance of 1e-12 | `check_matched`, `nd-unfolding/fd_1b_null.py:83-89` (`MATCH_TOL` :51, Refusal :87-88), called at :112 |
| 5 | C-OF-R | `tunes.<T>.of_controls.C-OF-R` pass; `frozen_of_grade_r_sha256` = `195143e6…`, the binding's | Stop at :409, set at :410 |
| 6 | C-OF-S | `tunes.<T>.of_controls.C-OF-S` pass (printed; it decides nothing) | :147 |
| 7 | C-FLUX | `tunes.<T>.of_controls.C-FLUX` pass | :137 |
| 8 | C-X01 | `tunes.<T>.controls.C-X01` = `{pass: true, tol: 1e-15}` | :334-339 |
| 9 | C-SEED45 | `tunes.<T>.controls.C-SEED45` pass | :327-332 |
| 10 | C-MAP | `tunes.<T>.controls.C-MAP` pass | :316-326 |
| 11 | C-OF-E | `tunes.<T>.of_controls.C-OF-E` pass | :144 |
| 12 | C-IBUB-ID | `tunes.<T>.of_controls.C-IBUB-ID` pass | :135 |
| 13 | C-SEEDS | `tunes.<T>.of_controls.C-SEEDS` pass | :133 |

C-RECON-OF (`tunes.<T>.of_controls.C-RECON-OF`, :139) is a §2 control. The record carries it too, and it passes.

Rows 2 and 4 follow the director's trace in the routing message, checked here against the code and the record. One
correction to that trace: the smallest `match_rel` is 1.55e-16 (AR23, K = 10, full), not 1.6e-16. The pass is
unaffected.
