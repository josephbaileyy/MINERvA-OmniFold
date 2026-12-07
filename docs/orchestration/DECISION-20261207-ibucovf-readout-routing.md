# DECISION 2026-12-07: the IBUCOV-F readout record is accepted; where it lives and who may read it

**Signed** by the director, 2026-12-07. Joseph may veto it at any time; he was told the result the same day.

**This record states no grade, count, label or reading of the result.** Those are in the receipt folder only (ruling
4 below).

**Builds on:**
- `IBUCOV-F-DECLARATION.md` (`state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/`): §4 (the
  grades, labels and readings, fixed before the run), §7 (the readout and its thirteen controls; "It goes to the
  director first, COVFIX-blind. It is committed only after the director's routing ruling."), §8 row 10, §12
  (routing is the director's alone), §14 (limits stated with every result);
- DECISION-20261206-ibucovf-binding3-amendment5-m6 (M6 = `6eff18d0`);
- cov2d's condition 3 on IBU-coverage grades, counts and labels;
- Joseph's decision of 2026-12-02 that a result landing before posting is a v1 candidate.

## What happened

- The bulk products were fetched and verified on 2026-12-06 (receipt #1785, merge `229c00a8`).
- **The scale input.** Declaration §8 row 10 reads the MINOS-rescaled input in the readout's fetch. The director ruled
  that the readout uses the committed copy instead,
  `docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz` (sha256 `8912376e…`, the same bytes at
  M6 and on main), with no NERSC connect. This replaces only how the file is read. The ruling is verbatim in the
  receipt README.
- **The readout** ran locally under DIRECTOR-GO-20261207-IBUCOVF-READOUT-ac8e0a8d (launcher sha256 `ac8e0a8d…`), from
  2026-12-07T01:16:07Z to 01:24:30Z, with no NERSC contact. Exit code 0, status OK, empty stderr.
- **The record** is `ibucov_f.json`, sha256
  `92415c61ac8e109076cf1f1e3942fc7e1eff27c7b4d425218b45ad0c50669cba`. The director hashed it and read it at its
  output path before anything was committed.
- **Controls.** All thirteen of §7's controls pass at both tunes, and no tune is INVALID. Two are not named fields of
  the record; the director traced them and tier3-design checked the trace: C-CELLS is enforced at
  `ibucov_f_readout.py:346-348` with the per-unit control set at `:41-44`, and C-MATCH is each null's `match_rel`
  against the tolerance in `nd-unfolding/fd_1b_null.py:83-89`. The receipt README maps every control to its field or
  code line.

## Ruling

1. **The record stands as the IBUCOV-F result.** Its reading is §4's fixed text and nothing more. The sizes the
   record prints decide nothing, as declared.
2. **Where it lives:** `fd/ibu-coverage-f-20261128/receipts/readout-bulk-20261207T011607Z/` (#1792, merge `b11ecb57`):
   the output directory byte for byte, with every `.json` stored as `.json.txt` so that `results_index` copies no
   value; the launcher; `receipt-SHA256SUMS` over the original names and bytes; and a README with both rulings, §14's
   limits and the §4 text for the reading that occurred.
3. **§14's limits are part of the result** and are stated wherever the result is stated.
4. **Nothing outside that folder carries a grade, count, label or the reading:** no PR title or body, commit message,
   CATALOG or OUTCOME row, KNOWN_ISSUES row, registry row, status page, resume note or message to a lane.
5. **Who may read the record:** the director and tier3-design. cov2d holds the COVFIX design and has the start, the
   end and the exit code only; it does not open the folder. tune-generator's read ban already covers the path. The
   other lanes, including the note lanes, are not told the reading. Mechanical tools that walk the tree are fine.
6. **The note.** Nothing enters v1's text, tables or records now. The result is a v1 candidate under Joseph's
   2026-12-02 decision, but printed text is readable by the COVFIX lane. Inclusion therefore waits for COVFIX's seal,
   or for a later ruling that lifts §12 for it. The director routes that proposal.
7. **tier3-design takes no COVFIX work** from now on, because it has read the result.

## Close-out (open)

- **The §7 archive.** The four fetch-bulk tars count as §7's HPSS archive of the per-unit products once cov2d's tape
  copy has read back, on the condition that they contain every file the readout verified. tier3-design's first check
  found all of them present by name and sha256; it is re-run when the removal package is drafted, and the four
  node-side sums files inside the tars are pinned there.
- **Staged copies on pscratch** (`ibucov-f-run2`) are removed only by a separate package: a literal-path manifest, a
  check against the archive before unlink, cov2d's ack and the director's GO, after the list has gone to Joseph.
- **Local kept data** stays until the tape copy has read back; then a literal-path manifest comes to the director.
