# S18 check (2): the reco-E_avail scale 1.17 against our simulation (limitation-resolver, 2026-12-14)

**What it is:** the script and self-test for check (2) of the S18 scoping (Ben's question about the 1.17 in reco
E_avail). The director accepted the scoping on 2026-12-14 and asked for this script and its planted-k self-test now,
with no NERSC action. **It authorizes no read.** The real read needs its own director GO, after the fix-study A/B/E/F
work and LL5D, with the input's protected status checked with cov2d first. A login × CFS read is banned.

## Why it is non-circular

`CVUniverse::NewEavail()` returns `(tracker + ECAL recoil − muon fuzz) × 1.17`
(`MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:185-193`). In the event loop it feeds only the stored reco
columns. `sim_eavail` is that value for reco-passing signal rows and −9999 otherwise. The truth `MC_eavail`
(`GetEAvailableTrue()`) is untouched (`docs/orchestration/PLAN-20260923-issue26-issue5-studies.md` §1.1). So
`raw = sim_eavail / 1.17` is exact and carries no information about 1.17, and `k = MC_eavail / raw` is the
calorimetric scale our simulation implies for our selection.

A k near 1.17 shows that the factor is consistent with our MC for our selection. It does **not** show how 1.17 was
derived. That history is a separate question, and asking Mehreen or Ben Messerly is Joseph's act.

## The readout (declared here, before any real read)

| quantity | definition |
|---|---|
| primary `k_sum` | Σ w·t / Σ w·r over the used rows: E[t] / E[r] |
| profiles | per bin of TRUE E_avail and per bin of RAW (reco / 1.17), on the reporting edges [0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100] GeV: rows, Σw, `k_sum`, the through-origin fit Σ w·t·r / Σ w·r², and the weighted median and mean of t/r |
| slope | a weighted least-squares line of the true-bin `k_sum` against the bins' weighted mean t, over bins with t < 1.5 GeV. This tests 2312.16631's "constant scale factor independent of visible energy" |
| second weight | the global block repeated with the other weight (`w_reco` if the run used `w_truth`) |

**It is descriptive.** No pass/fail band against 1.17 is declared. The report states `k_sum / 1.17 − 1`. True-bin
profiles of t/r carry the resolution's regression bias, while the raw-bin `k_sum` is the calibration in the usual
sense. Both are reported, and neither is chosen after the fact.

**Used rows:** finite values; `sim_pass` true; `sim_eavail` > −9000; the weight in [0, 1e4); the truth (pT, p∥) box
[0, 4.5] × [1.5, 60] GeV/c with θμ < 20° (the same box as `eavail-switch-pricing-20261031/step0/eavail_step0.py`
`select()`); t ≥ 0 and raw > 0. Each excluded row is counted under the first rule it fails.

**Caveats, stated up front:**
- k is MC-derived by nature, as the factor is.
- Truth excludes neutrons, but reco sees their deposits, so k depends on the generator's neutron fraction.
- No data-side check is possible without truth. That is C_resp's domain.

## The input (for the GO)

- **File:** the 5D omnifile `runEventLoopOmniFold_5D_MEFHC.root`, sha256 `b6d2651c…`
  (`eavail_step0.py` `OMNI_SHA` = `mp2_s1_dump.py` `OMNI5D_SHA`). One file, so the POT scale cancels in every
  ratio.
- **Branch premise (real evidence):** tree `mc_signal_reco` carries `MC`, `MC_pz`, `MC_eavail`, `sim_eavail`,
  `sim_pass`, `w_truth` and `w_reco` in all 12 playlists' event-loop files
  (`measurement-paper/5d-community-20261024/fd/runperiod-loc-20261110/ii-a-inventory/cluster/inventory.json`). The
  script refuses with exit 3 if any of them is missing.
- **Before the GO:** the file's presence (purge), its sha256, and its protected status with cov2d. The read is
  O_NOATIME. A moved atime or mtime is a STOP (exit 4).

## Files

| file | what |
|---|---|
| `eavail_k_check.py` | the script. `run --omni FILE --omni-sha256 HEX --out NEWDIR [--weight w_truth\|w_reco]` writes `NEWDIR/k-check.json` (dir 0700). Exit codes: 0 OK; 2 OUT exists; 3 sha256, tree or branch; 4 atime or mtime moved |
| `test_eavail_k_check.py` | 12 tests. Planted k = 1.30 recovered to ±0.005. **Non-circularity:** k ∈ {0.95, 1.17, 1.30, 1.60} planted under the stored 1.17, and each recovered as planted. Flat true-bin profiles and a ~0 slope for a constant k; a planted slope of 0.10 per GeV recovered; weights enter; every exclusion rule counts its rows, and poisoned rows (k = 50) never leak; the real read path on a ROOT file in the omnifile's layout (uproot): end to end, a wrong sha256, a missing branch, and an existing OUT |
| `tests.txt` | the suite's output at the commit |

**Cost of the real read:** about 7 columns × ~33M rows of one file. That is seconds to minutes on one dtn or
compute step, below 0.05 CPU node-h. Lane time after the GO: about 3 h (run, receipt, read).

## 2026-12-24: the same readout on version 2's event file

**Decision:** the director, K117-LOCAL-1224. The readout above stays word for word: primary number, profiles, slope, exclusions, and "descriptive".
`eavail_k_check.py` is unchanged (`386419d6…`) and does the whole analysis. Only the reading part is new: `k_check_v2_events.py`, with
`test_k_check_v2_events.py`. **It runs once, and only after `review`'s written yes that names its sha256 and the columns.**

- **File:** version 2's event file at home, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`. It is the older dump of
  `nd-unfolding/sbatch_nn_dump_5d.sh`, in which `nd-unfolding/eavail139_patch.py --rows legacy` changed the true E_avail and `denom_nd` only
  (receipt: `v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203`). Its true E_avail uses a charged-pion mass of 139.57 MeV. The 5D
  omnifile above uses 135 MeV.
- **Order of the columns:** pT, p∥, E_avail, q3, W, from the dump's `--axes eavail,q3,W` (`eavail139/binding1/EAVAIL139-BINDING-1.md`, line 76).
- **Columns read, simulation only:** true pT, true p∥ and true E_avail (columns 0 to 2 of `MCgen`), reconstructed E_avail (column 2 of `MCreco`),
  `pass_reco`, `pass_truth`, `w_truth`, `w_reco`. q3 and W lie in the same two arrays; they pass through the unzipping buffer and are not kept.
  Every other array is refused by name.
- **The rows are not the same as those named above:**
  - `pass_reco` is `sim_pass` and also asks for finite reconstructed pT and p∥ inside the reported ranges (`read_signal_legacy` in
    `eavail139_patch.py`). Reconstructed events outside the ranges are therefore missing here.
  - Values that are not finite are stored as -9999. A reconstructed E_avail like that is counted under `sim_eavail_sentinel`, a true one under
    `truth_negative`, and a true pT or p∥ under `outside_truth_box`. None is used, as in the declared readout; only the names of the counts differ.
  - The 2,801 events whose true q3 or W is not finite (KNOWN_ISSUES 76) are in the file and are used, also as in the declared readout.
  - The file holds only events inside the true or the reconstructed ranges. The readout uses only events inside the true ranges, so this changes
    nothing beyond the count of all rows.
  - Both weights carry one common exposure factor, which cancels in every ratio.
  - pT, p∥ and E_avail are stored in single precision.
- **`pass_truth`** enters no number. It is compared with the readout's own true ranges, and the differences are counted (`box_check`).
- **Before the approval,** limitation-resolver opened the file once and printed the names, types and shapes of all its arrays, the two data arrays
  included. No value was read. The program doesn't depend on it: the layout also follows from `eavail139_patch.py`.

## The run on version 2's event file (2026-12-24)

`k_check_v2_events.py` (`d21ab95f…`) ran once, after `review`'s written yes: exit code 0, 84 seconds. The output is
`v2-run-20261224/k-check-v2.json.txt` (`ae35208ecf7538c6e9a8b383bdbd65240b9fae48a4311410a5e6486b3ebb43a6`), byte for byte. **PRELIMINARY, simulation only.**

**The primary number, `k_sum`, is 1.672, 43% above 1.17.** With `w_reco` it is 1.673. The run used 20,401,970 of 32,849,103 rows: 12,444,811 were
not reconstructed and 2,322 had no positive reconstructed E_avail. The true ranges agree with the file's `pass_truth` in every reconstructed row.

| E_avail bin (GeV) | 0 to 0.1 | 0.1 to 0.2 | 0.2 to 0.4 | 0.4 to 0.8 | 0.8 to 1.5 | 1.5 to 3 | above 3 |
|---|---|---|---|---|---|---|---|
| `k_sum`, bins of reconstructed E_avail / 1.17 | 1.472 | 1.590 | 1.550 | 1.572 | 1.614 | 1.658 | 1.775 |
| median of true / reconstructed, same bins | 1.067 | 1.154 | 1.237 | 1.349 | 1.484 | 1.541 | 1.671 |
| `k_sum`, bins of true E_avail | 0.223 | 0.708 | 0.897 | 1.139 | 1.377 | 1.638 | 2.006 |

Over all rows, the median is 1.360, the mean 1.599 and the through-origin fit 1.707. The slope of the true-bin `k_sum` below 1.5 GeV is 0.85 per GeV, with
an intercept of 0.53.

**What this says:**
- In our simulation, 1.17 does not bring the reconstructed E_avail to the true E_avail on average. With the factor included, the sum of the true values is
  still 1.43 times the sum of the reconstructed ones.
- The ratio is not constant. The rise in bins of true E_avail is partly an effect of the resolution, as said above; the bins of reconstructed E_avail vary too.
- This is no error of the unfolded result by itself. The factor is the same in data and simulation, and the unfolding takes the relation between
  reconstructed and true E_avail from the simulation. How little the result moves when the factor changes in both was measured in
  `docs/orchestration/RESULT-20260923-issue26-issue5.md`: a median of 0.54 to 0.67% over the fine five-dimensional bins.

**What it does not say:** how 1.17 was chosen, or whether the simulated response is right. The September study does not cover a difference in response between
data and simulation; there, a change in the data alone moved the result much more.

**Where 1.17 comes from (looked up 2026-12-24):** we found no derivation.
- MINERvA's public code sets `Eavailable_scale = 1.17` in `calculators/LowRecoilFunctions.h` and `calculators/LowRecoilPionFunctions.h`, without a comment on its
  origin. The history of the first file starts in July 2021 with an "initial commit".
- arXiv:2312.16631v2, Sec. IV.2: E_avail "is estimated (see Eq. 4) by summing up visible energies in the tracker and ECAL and applying a constant scale factor
  independent of visible energy". It gives no value and no sample.
- arXiv:1511.05944 and arXiv:2110.13372 say that the tracker and the ECAL are summed. A search of their text found no scale factor for E_avail.
- E. Miltenberger's master's thesis (Minnesota, 2015, FERMILAB-MASTERS-2015-02, pp. 67-69) used the same two regions, "with the passive material correction
  applied to it and a factor of 1.12 to produce an unbiased estimator". That is a similar factor with a stated purpose, in an earlier study at low momentum
  transfer. It is not our 1.17, and we do not know that the two are related.

## The second readout: events with q3 below 1.2 GeV (declared 2026-12-24, before its run)

**This readout was decided after the first result.** The director asked for it on 24 December and allowed the two q3 columns ("MCgen and MCreco column 3 are
allowed for this"). MINERvA's second low-recoil measurement (arXiv:2110.13372) covers q3 below 1.2 GeV. In the first result, the medians in the low bins of
reconstructed E_avail lie close to 1.17 and the ratios of sums don't. So 1.17 may fit a typical event at low recoil. That is a guess, and this tests it.

- **Program:** `k_check_v2_lowq3.py`, with `test_k_check_v2_lowq3.py`. It imports `k_check_v2_events.py` (`d21ab95f…`) and through it `eavail_k_check.py`
  (`386419d6…`), both unchanged. **It runs once, and only after `review`'s written yes that names its sha256 and the columns.**
- **Columns:** the eight of the first run, and true q3 (column 3 of `MCgen`) and reconstructed q3 (column 3 of `MCreco`), both in GeV. W is not kept.
- **Selections:** the first run's rows with true q3 in [0, 1.2) GeV, and, separately, those with reconstructed q3 in [0, 1.2) GeV. The program stops unless it
  first finds the first run's 20,401,970 rows again.
- **Numbers:** for each selection the whole declared readout: `k_sum`, medians, means, the profiles in both kinds of bins, and the slope.

**"Close to 1.17" means within 5% of it, 1.1115 to 1.2285.** The rule looks at two numbers per selection, `k_sum` (the average) and the median of true over
reconstructed E_avail:

| outcome | reading |
|---|---|
| A: `k_sum` close in both selections | at low q3, 1.17 is close to the average that our simulation gives (said also if the median isn't close) |
| B: `k_sum` close in neither, the median close in both | 1.17 is close to the median event at low q3, but not to the average |
| C: neither number close in either selection | 1.17 is close neither to the average nor to the median at low q3 |
| D: one number close in one selection only | it depends on which q3 selects the events, and the answer names the selection |

The 5% is limitation-resolver's choice, made knowing the first result. The factor of 1.12 in the 2015 thesis named above lies 4% below 1.17, so a smaller
band would treat two factors from similar studies as different. **No outcome shows how 1.17 was chosen,** and none changes the factor, version 2 or its uncertainties.
Selecting on true q3 and selecting on reconstructed q3 bias the ratio in different ways, which is why both are given.

### Its run (2026-12-24)

`k_check_v2_lowq3.py` (`f70e6252…`) ran once, after `review`'s written yes: exit code 0, 158 seconds. The output is
`v2-lowq3-run-20261224/k-check-v2-lowq3.json.txt` (`28d4c63a6bce4a69298bbdc6bbb636fb77ecb39c35d839beb323b16dfbd28640`), byte for byte. **PRELIMINARY,
simulation only, decided after the first result.** The first run's 20,401,970 rows were found again.

| events | rows used | `k_sum` | median | mean |
|---|---|---|---|---|
| **true q3 below 1.2 GeV** | 8,615,212 | **1.175, close to 1.17** | 1.141, close | 1.272 |
| **reconstructed q3 below 1.2 GeV** | 8,024,286 | **1.302, not close** | 1.161, close | 1.341 |
| all (first run) | 20,401,970 | 1.672 | 1.360 | 1.599 |

**The reading by the rule is D: for the average, the answer depends on which q3 selects the events.** It is close to 1.17 with true q3 and not with reconstructed
q3. The median is close in both. The 5% that counts as close was chosen knowing the first result.

- **So 1.17 fits our simulation much better at low q3 than over all events.** That agrees with a factor set for low-recoil events, but does not show it.
- **The 1.175 is partly a cancellation.** With true q3 below 1.2 GeV, `k_sum` is 1.27 to 1.34 in the three bins of reconstructed E_avail / 1.17 below 0.4 GeV,
  1.15 from 0.4 to 0.8 GeV and 0.67 or less above. A few events with far too much reconstructed energy (1.2% of the weight) pull the average down. The
  selection on reconstructed q3 removes nearly all of them.
- **The ratio is not constant at low q3 either:** in bins of true E_avail, it rises from 0.55 to 1.54 (true q3) and from 0.61 to 2.06 below 1.5 GeV (reconstructed q3).
