# ADDENDUM 1 to the missed-event declaration

**By** bias-plan, 2026-12-22. It goes beside `DECLARATION.md` (sha256 `1fc9f2c603d1f3e2288a26a945ada94275406154f9c177f58cb69d8eeb20ba3c`) as `ADDENDUM-1.md`. The declaration's bytes don't change. The director accepted both points
on 2026-12-22, before any code or result existed. One sentence is later: the one in item 2 on the 32-bit sums, added the same day after tier3-design's review of the code (#2646), before any run.

1. **One more input for Part B.** Section 3 names the weight bank and `cv.npz`. `cv.npz` holds no central weights of simulated events. Part B therefore also reads `eav139-b1-run2/out/of_inputs_5d_v2.npz`
   (`3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`), which Part A already uses. From it come `w_truth`, `denom_nd`, `flux`, the selections, the coordinates and the bin edges.
2. **The central weight of each truth event.** No file is labelled as that, and section 3's variance needs it. `bank_v2/EtaNCEL_0_tdw.npy`, one of the 67, stands for it. Eight files share its sha256
   (`c0ae3c18b7dde9261509e4b6f1007d7578f028e9bee4fc3619291565b601524b` in `inputs-139.json`): `EtaNCEL_0/1`, `MaNCEL_0/1`, `NormNCRES_0/1` and `NormDISCC_0/1`. These four parameters change no truth event, so their
   Part B error is zero by construction. The output names them and says so. Both central sums come from the bank's 32-bit weights, the detected one from `EtaNCEL_0_wt.npy` and the truth one from `EtaNCEL_0_tdw.npy`; `w_truth`, which is stored in 64 bits, serves only the first check in item 3 and the completeness check.
3. **Checks before any result is computed. A failure is a stop.**
   - `EtaNCEL_0_wt.npy` equals the event file's `w_truth`, event by event, exactly or to 32-bit rounding.
   - The truth weights, summed per fine cell, match `denom_nd` within the declaration's 1e-3. The largest deviation is printed.
   - Row alignment, the 2,801 sentinel rows and non-finite weights follow `s5p_universe.py`. The counts are printed, and any variation with non-finite weights is named.

The question, limits, formulas, truths, 20-event threshold and cost are unchanged.
