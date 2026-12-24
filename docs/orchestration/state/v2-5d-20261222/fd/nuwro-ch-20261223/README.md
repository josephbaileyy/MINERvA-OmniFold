# NuWro run directly on hydrocarbon, for the sixteen regions at 139.57 MeV: PRELIMINARY (2026-12-23)

**PRELIMINARY. Not released.** Joseph agreed on 2026-12-23 that hydrocarbon becomes the main NuWro prediction of the sixteen-region figure.
Fixed before anyone read the numbers (NUWRO-CH-1223): both χ² are printed whatever they are, and GiBUU stays on carbon, labelled.

## Result

| NuWro 21.09, analysis definitions | χ² / 16 | p | shape-only χ² / 15 | p |
|---|---:|---:|---:|---:|
| run directly on hydrocarbon (main) | 88.257 | 5.23e-12 | 73.051 | 1.27e-9 |
| on carbon (as in the figure so far) | 83.518 | 3.84e-11 | 72.635 | 1.51e-9 |

Both use the reported covariance `C_total + C_resp + C_PL5D + DeltaC_e` plus the prediction's own simulation uncertainty.
In all eight regions with p_T above 0.7 GeV/c, all four hydrocarbon predictions (GENIE, GENIE + MEC, MINERvA Tune v1, NuWro) lie below the result.
Below 0.7 GeV/c, NuWro on hydrocarbon lies above the result in R03 (+6.1%) and R07 (+12.4%), and below it in the other six regions.

**Don't quote `fd/gencmp/readout/native.json` for this.** It holds the same prediction, but compared with the covariance before `DeltaC_e` was added
(χ² 122.35 and 102.98). Version 2 reports the comparison in `fd/with-vf/p2/gnat.vf.json`, which is where the numbers above are recorded.

## Files

- `nuwro_ch_values.json`: both predictions and their differences from the result, in the form of `fived16_combined_values.json`; both χ²; the job's record of events and flux weights.
- `fd_g_readout.json`: the readout that the figure and the deposit file are made from, with NuWro's entry on hydrocarbon. The other four entries are unchanged.
  `v2_fived16_figure.py` reads it once NuWro is marked there as hydrocarbon.
- `predictions-reference.json`: the prediction file for the deposit candidate, made from that readout. Nothing in `with-vf/deposit-candidate/` was changed.
- `deposit/predictions-reference.json` (sha256 `f50dbdb6de7ceeb21f18b163b0cc80f3fda4a0617fa2a257dff47006d6b423d0`): the same file for the public package. Three texts differ: GiBUU's `label` has no pointers to our own records,
  `status` says "PRELIMINARY until it is published", and `release` is left out. Every number is unchanged.

## The two questions about the run

- **Flux corrections:** yes, the same as for carbon. The hydrocarbon sample was generated with the same two flux files, gets the same weights on 0.5–50 GeV, and has the same
  addition for 50–100 GeV (same constant). The program compares all of this between the two jobs' records.
- **Lost events:** none. All 128 + 10 files are there with all 2,000,000 + 100,000 events. The report of the generation says that no run was aborted and no replacement seed was used
  (`FD-GENCMP-REPORT.md`, section 2.4).

## Limits

- The covariance's generator term (`C_model_abs`) was made with generator ratios on carbon, also for this comparison.
- There is no earlier hydrocarbon run of NuWro at 139.57 MeV to compare with. The arrays rest on the job's own checks: at 135 MeV every file and array was reproduced bit for bit.

## How it was made and checked

`nd-unfolding/fd_g_nuwro_ch139.py`, started through `v2_run_zen.py` with `OPENBLAS_CORETYPE=Zen` and one thread; a second run gave the same bytes. It integrates the prediction again
from the job's five arrays and stops unless this gives `gnat.vf.json`'s values (to 1e-12) and χ² (to 1e-10), and carbon's χ² from the committed covariance gives Stage G's. A separate
calculation in plain Python with 60 digits, from the committed files only, agrees to 6e-11. Tests: `nd-unfolding/tests/test_fd_g_nuwro_ch139.py`; 20 of 20 broken copies of the program were noticed.

    python3 -I -B nd-unfolding/v2_run_zen.py nd-unfolding/fd_g_nuwro_ch139.py --out NEW_DIR \
      --native /home/agent/ibu-chi-data/copyhome/gencmpN-20261222T081524Z/unpacked/gencmpN139-20261222T073539Z/out/n139 \
      --carbon /home/agent/ibu-chi-data/copyhome/gencmp-20261222T050823Z/unpacked/gencmp139-20261222T044554Z/out

The fourth file it writes, `nuwro_ch_native_ana.npz` (sha256 a05eab3d1160752cc5e041088dd0cb71f3139cddcc10158baa80a979a82eadaf, the prediction on the fine grid), isn't committed. This command makes it again.
