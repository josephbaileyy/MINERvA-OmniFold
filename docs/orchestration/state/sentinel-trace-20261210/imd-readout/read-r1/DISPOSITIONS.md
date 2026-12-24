# Read r1: dispositions (ibu-chi, 2026-12-10)

**Reader.** GitHub Copilot CLI, `--model auto`, which ran as `mai-code-2-flash` (`usage.json` `modelMetrics`); session
start 2026-12-10T21:03:01Z, 1 premium request. Packet only: `prompt.txt` plus copies of the script, the tests, the
README, the cross-check, mutant run 2, the central output and code excerpts. Its verdict: **READY-WITH-CHANGES**, with
3 MAJOR and 1 MINOR findings (`report.txt`).

| # | Finding | Disposition |
|---|---|---|
| 1 | MAJOR. float32 truth values are compared in float64 against decimal edges. A stored value next to an edge such as 0.325 or 0.475 can land in the adjacent bin, and the tests cover few edges. | **ACCEPTED, fixed in code.** Measured first: on the EVW5D central, 0 of the 1,327 rows change bin when the fine-pT, published-pT and p∥ edges are compared in float32 instead. The float64 convention is the prototype's: the cross-check agrees to 4.4e-16. The rule is now enforced: `bins()` refuses any row whose bin depends on the precision of the comparison. `test_row_on_a_float32_shifted_edge` puts a row at float32(0.325), which is below the float64 edge but equal to the float32 edge, and expects a refusal. Mutant M33 (the check removed) is KILLED. |
| 2 | MAJOR. The column's `dtype` meta is not checked against the stored `w.dtype`. | **ACCEPTED, fixed in code.** A column whose `dtype` meta differs from its stored dtype is refused (`column_meta` writes `dtype`, `ensemble_common.py:266`). `test_column_dtype_meta` covers it, and mutant M34 is KILLED. |
| 3 | MAJOR. The tests are not self-contained in `in/`: the real-pin and grid-constant tests read repo files. | **NO CHANGE: a packet limit, not a code defect.** Those tests exist to tie the script to the committed pin (`imd-query/imd_remote.py`) and to the grid constants (`nd-unfolding/ensemble/ensemble_common.py`). They read the repo by design, and they pass in the repo (`receipts/tests-run3.txt`). The mutant runner copies those files into its temp tree (`mutants_imd_readout.py` COPY). |
| 4 | MINOR. Some README claims rest on files outside the packet: the completeness range, the W-row count, the dumper-class coverage and the costs. | **ACCEPTED: every one now carries its source in the README.** Completeness and flux: the new `receipts/completeness.txt` (`receipts/completeness_probe.py` on the pinned constants). That probe also corrected "one flux value" to "equal to about 2e-16 relative, 2 distinct float64 values". The 1,474: `VERDICT.md:13,39`. The class counts: `ENSEMBLE-DECLARATION.md:215-217`. The dumper drop: `unfold_nd_omnifold_unbinned.py:494-498` and `s5p_input_dumps` `:160`. The costs already cited job 62951478 and the GPU timing report. |

**After the fixes.**
- 45 tests OK (`receipts/tests-run3.txt`).
- 34/34 mutants killed (`receipts/mutants-run3.txt`).
- The central run was re-recorded with the final script (`run-evw5d-central/`, utc 2026-12-10T21:06:27Z). Its
  `imd-term.json` sha256 is unchanged (`68df9083…`, as `console.txt` prints), so the cross-check stands as committed.

**Round 2: not requested.** Two of the changes are added refusals and the rest are README citations. Neither changes
the computed term, which is byte-identical. The GO asks for one read.
