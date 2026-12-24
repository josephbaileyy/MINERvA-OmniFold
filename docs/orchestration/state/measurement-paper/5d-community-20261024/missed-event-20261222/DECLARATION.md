# DECLARATION (DRAFT rev 3): does the weight transfer from detected to missed events work?

**By** bias-plan, 2026-12-22. tier3-design read rev 1 and rev 2, and approved this text once one control was fixed, as it now is (section 10). For the director to bind. Asked for in `ADDENDUM-1.md`.
**CANNOT AUTHORIZE:** a run, a NERSC contact, a change to version 2, a change to the method, or any note text. tier3-design words any closure claim.
Repository facts were read at origin/main `7bbaf911d859`. `P` = `docs/orchestration/state/measurement-paper/5d-community-20261024`. **EST** = my estimate.

## 1. The question

In each iteration, step 1 gives a weight to every simulated event that passes the selection (a **detected** event). A regressor learns that weight from
the five truth observables and predicts one for each event that fails (a **missed** event). The note says that this transfer has not been validated.
It can go wrong in two ways, and each part of this test looks at one:
<!-- absence-ok: reports the note's own sentence, which is why this test is declared; it makes no new claim that a result is missing -->

- **Part A, the fit.** The regressor may not reproduce the detected events' weights at the missed events' truth values.
- **Part B, the assumption.** Missed events may need a different weight from detected events with the same five truth values, because they differ in
  something the regressor doesn't see. Part A can't find this: its truths change the weight only through the five observables.

A third error can look like either one: step 1 itself gives the detected events a wrong weight, and the transfer passes it on. The test separates
this **inherited** error from the transfer's own.

**Known before writing (135 MeV, Tier 3, `P/fd/tier3-20261110/`, readout `b0362c38`).** The numbers are the fraction of the prior-to-truth shift still missing at
the GiBUU truth after five iterations:

| missed events get | detected events get | fraction missing |
|---|---|---|
| the regressor's weights | step 1's weights (the method as used) | 0.125 |
| a weighted regressor's weights | step 1's weights | 0.126 |
| their true weights | step 1's weights | 0.037 |
| their true weights | their true weights (two iterations) | 0.026 |
| **the regressor's weights** | **their true weights** | **not run in Tier 3: this is Part A's main run** |

So the missed events' weights matter, but Tier 3 can't say whether the transfer or step 1 is at fault. I expect mostly step 1, because weighting the
regressor changed nothing. That is a guess, and this test can refute it.

## 2. Part A: what is compared with what

**Setting.** Version 2's five-observable estimator with five iterations, at 139.57 MeV, on noise-free pseudo-data with background, built as in Tier 3.
Half of the simulation makes the pseudo-data, and the other half is unfolded. Every simulated event's true weight `r` is known, missed or not.

**Runs ("arms").** All but OD and CA exist in `nd-unfolding/tier3/t3p_arms.py`.

| arm | detected events | missed events | iterations | used for |
|---|---|---|---|---|
| **B0** | step 1 | regressor | 5 | the method as used |
| **OD** (new) | true weight | regressor | 5 | the transfer alone |
| **CA** (new, GiBUU only) | step 1 | the detected events' mean weight in the same fine truth cell | 5 | how much a perfect transfer would recover |
| MO | step 1 | true weight | 5 | context, no rule |
| OP | true weight | true weight | 2 | context, no rule |

**The two new arms, in the loop's own form.** Each iteration multiplies an event's current push weight `w_push` by a new factor `new_w` to give its pull weight `w_pull`.
- **OD** is OP without the override on missed events. Detected events get `new_w = r / w_push`. The regressor is fitted to those factors as in the loop, and
  missed events get `w_pull = w_push × its prediction`.
- **CA** changes only the missed events. Their `w_pull` is the detected events' mean `w_pull` in the same fine cell, weighted by `w_truth`. Where a fine cell has fewer
  than 20 detected events, or the event lies off the grid, the regressor's value stays. CA uses no true weights.

**Truths.** All four exist at 139.57 MeV:

| truth | file | why |
|---|---|---|
| GiBUU | `eav139-2k-pvl139-20261215/…/L-5D-PV/gibuu.json`, `99b3c379…` | the missed events' weights mattered most here at 135 MeV |
| momentum-transfer tilt | none: `q3_given_eavail_w`, amplitude 0.3 | the contrast: its loss was in step 2 |
| NuWro | same folder, `nuwro.json`, `87c87d69…` | another shape |
| GENIE + MEC | same folder, `genie_mec.json`, `ed06b388…` | another shape |

- **These four are used up.** Earlier studies looked at all of them, so they will never be judging truths in PLAN.md. The coverage run's two truths,
  G18 and AR23, are not used here in any way.
- **This GiBUU truth is not the note's.** It is the prior times GiBUU over GENIE. The note's hybrid takes GiBUU over the prior in each fine cell, and I
  found no 139.57 MeV file for it. The result therefore describes the transfer, not the note's GiBUU number.

**Splits.** Eight ways of halving the simulation: Tier 3's five seeds (991000, 994001–994004) and three new ones (994005–994007, after a collision search).
The spread between splits measures the test's own noise.

**Quantities,** from `w_pull` at iteration 5, in each of the sixteen cells `c`, as a percentage of the cell's true cross section. They must use `w_pull`: in OD only the
detected events' pull weights are exact. The same quantities are printed at every iteration, with no rule.
- **E_OD:** summed weight given to missed events in OD, minus their summed true weight. Detected events are exact here, so this is all transfer error.
- **In B0,** the same error is split exactly, one fine truth cell at a time. `m` is the mean weight given, `t` the mean true weight, D detected and M missed:
  - **transfer** = (m_M − m_D) − (t_M − t_D). The second bracket is a real difference, not an error: the tilt's true weight varies inside a fine cell.
  - **inherited** = m_D − t_D
  - The two add up to m_M − t_M, the whole error.
  - **unsupported:** the whole error in fine cells with fewer than 20 detected events, where there is nothing to compare with.

  All four means use the simulation's own event weights (`w_truth`), because step 2 averages with them.
- **Beside each error,** its size over the cell's total uncertainty at 135 MeV (`fd_f0b_readout.json`, `b9db935a…`), labelled "135 MeV" in the output, with no rule.

## 3. Part B: what is compared with what

No unfolding. The simulation carries 67 interaction-model variations, and each changes event weights through things the regressor doesn't see, such as
the interaction type. For each variation and fine truth cell:
- **detected:** the variation's summed weight over the central one, for detected events;
- **missed:** the same ratio for missed events, from the truth totals minus the detected sums.

**B_u** is the detected ratio minus the missed ratio, weighted by the missed events and summed over each of the sixteen cells, as a percentage of the cell's
cross section. It is the error a perfect fit would still make if that variation were the truth.

**Version 2's covariance already carries this cost for these 67 variations.** Each one is unfolded with its own weights and its own truth totals (`s5p_universe.py`,
`universe_inputs`). Its shift therefore contains the change in efficiency, which to first order is B_u with the opposite sign. So Part B asks how much the assumption
costs, not whether an uncertainty is missing.

- **Why totals:** a missed event in the input file carries the central weight in every variation (`KNOWN_ISSUES.md` row 114 describes the same stand-in in
  2D). The truth totals (`tdw`) carry the real weights, so missed sums must come from those.
- **Inputs:** `bank_v2/` and its patched `cv.npz` (`a91ada46…`), pinned in `P/ensemble-20261207/inputs-139-20261211/inputs-139.json`.
- **B_tot:** the variations of one parameter are averaged in square, then the parameters are added in quadrature.
- Fine cells with fewer than 20 detected events are left out, and the missed weight they hold is printed.
- **Printed beside, no rule:** each variation's error over its shift.

**Part B's error bar.** The truth arrays hold one weight per event, so the missed events' sums of squares are the truth events' sums minus the detected events' sums.
- In each fine cell, with central weight `w`, varied weight `w_u` and ratio `R = Σw_u / Σw`, the variance of a ratio is `Σ(w_u − R·w)² / (Σw)²`. It is computed for detected and for missed events,
  and the two are added.
- If a missed sum of squares comes out negative, the truth events' full sum is used instead. That is larger. Such cells are counted and printed.
- **Noise raises B_tot,** because it is a sum of squares. The expected noise is subtracted from B_tot² (never below zero), and both values are printed.
- The variations share events, so their noises are taken as fully correlated. That gives the largest error bar on B_tot.

## 4. The three outcomes, fixed now

**The limit is 1% of a cell's cross section.** The smallest cell uncertainty at 135 MeV was 4.14% (`P/FD-F0b-REPORT.md` section 7, before the detector-response term). An error of 1%
added in quadrature makes that 4.26%, so it widens no error bar by more than 3%.

**Error bars.** Part A: Student t with 7 degrees of freedom over the eight splits, at 5% shared over 128 readings (16 cells × 4 truths × {E_OD, B0's transfer
part}). The half-width is 2.24 times the split-to-split spread. Part B: section 3's error bar, at 5% shared over the 16 cells (2.95 standard errors).

**Two separate verdicts.** Part A tests the code. Part B tests the physics assumption. They are never merged into one.

| outcome | Part A | Part B |
|---|---|---|
| **works** | all 128 readings lie within ±1%, error bar included | B_tot plus its error bar is below 1% in all 16 cells |
| **doesn't** | at least one reading lies beyond ±1% by more than its error bar | B_tot minus its error bar is above 1% in at least one cell |
| **can't tell** | anything else | anything else |

- **Unsupported cells:** if a cell's unsupported missed events hold more than 1% of its cross section, its B0 reading and its Part B reading count as
  "can't tell", unless they already read "doesn't".
- **A failed control (section 6) means no reading** of that part, whatever the numbers say.

**One more reading, not part of the verdict: would a perfect transfer help at GiBUU?** The part of B0's missed-event error that CA removes is
`S = Σ (E_B0 − E_CA)·E_B0 / Σ E_B0²`, summed over the sixteen cells, for each split. With a 95% t interval over the eight splits:
- above one half: "a better transfer recovers most of it";
- below one half: "a better transfer recovers less than half";
- otherwise: "not resolved".

If B0's missed-event error at GiBUU is under 0.5% rms, S is not read, and the report says that the note's GiBUU loss was not tested.
Why an arm is needed: a transfer error in one iteration feeds step 1 in the next, so part of what looks inherited can come from the transfer. The split alone can't settle this.
<!-- absence-ok: fixes what the report will say in that case; it does not claim that a result is missing -->

**Can the test tell?** Simulated with Gaussian noise. Columns 2 to 4 are for one reading at the full correction (4,000 trials). The last is for all 128 together (2,000 trials, readings independent):

| split-to-split spread | true error 0.5%: reads "works" | true error 1.5%: reads "doesn't" | true error 2%: reads "doesn't" | no true error anywhere: Part A reads "works" |
|---|---|---|---|---|
| 0.1% | 100% | 100% | 100% | 100% |
| 0.2% | 69% | 70% | 100% | 98% |
| 0.3% | 24% | 25% | 95% | 0% |

The spread per cell isn't on record. EST 0.1% to 0.2%: the known rounding noise is 0.2% per finer cell on real data, and larger at GiBUU (`KNOWN_ISSUES.md` row 80). If it is 0.3% or
more, Part A can't read "works" even if the transfer is perfect. It can still find an error of 2%. No splits are added after reading.

## 5. What each outcome leads to

| outcome | next step |
|---|---|
| A works, and a better transfer recovers less than half | the loss at missed events comes mostly from step 1. PLAN.md looks at step 1 and the starting simulation |
| A works, and a better transfer recovers most of it | small transfer errors build up over the iterations. The cell average is then worth a declared test on fresh truths |
| A works, S not resolved or not read | reported as such |
| A fails | the regressor is worth changing (weighted fit, more trees, cell averages). Any change needs its own declaration and fresh truths |
| B works | at the size of these variations, the assumption costs under 1% |
| B fails | the assumption costs more than 1% at this size, and the covariance carries that cost. **No uncertainty is added for these variations: that would count it twice.** What stays open is whether nature differs from the simulation by more than they do. More inputs could lower the cost, under their own declaration |
| can't tell (either part) | reported with its spread. A larger test needs a new declaration |

No outcome changes a version 2 number. The full result is committed whatever it shows.

## 6. Controls

- **Same estimator:** B0 traced equals an untraced run of the same task, bit for bit. Tier 3's checks on every iteration stay on.
- **OD does what it says:** detected events' `w_pull` equals `r` to 1e-12 at every iteration, and the regressor's own prediction is used unchanged on missed events.
- **CA does what it says:** in every supported cell, m_M − m_D is zero to 1e-12. (The transfer part itself is then −(t_M − t_D), which is zero only where the true weight is constant in the cell.) The missed weight left to the regressor is printed.
- **No false alarm:** B0 at the nominal truth on all eight splits gives transfer parts within ±1%, error bars included.
- **It can see a fault:** the reader is fed a B0 file and an OD file, each with its missed weights raised by 2% of one cell's cross section, and must report 2% there in both. This tests the reader, with no extra unfold.
- **Sums close:** transfer + inherited + unsupported equals the whole error to 1e-10.
- **Part B:** detected plus missed central weight equals the stored truth total in every fine cell to 1e-3 (4.3e-4 is the largest difference on record), and no
  central missed sum is negative. Two variations are known to hold a few negative weights (LowQ2_1, HighQ2_1); they are kept, and any negative missed sum is counted and printed.
- **139.57 MeV:** each input matches its pin, and the ratio files name 0.13957 as their pion mass through the step that made them.

## 7. Cost

**The 9.2 node-hours check out, but they are for another design.** The job records give 50.357 node-hours for 1,649 unfolds at 135 MeV, so 0.0305 each and 9.16 for 300 noisy
pseudo-experiments per truth (`P/fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`, summed again today). That is about 37 for four truths. A bias test doesn't need the noise.

| job | contents | expected (EST) | time limit |
|---|---|---|---|
| dry | copying inputs; 8 unfolds: GiBUU B0 and OD on two splits, CA, OP, the untraced B0, nominal B0 | 0.4 node-h | 0:45 |
| main | the other 81 unfolds | 1.8 | 3:00 |
| Part B | reads about 18 GB, no unfold | 0.3 | 1:00 |
| **total** | 89 unfolds: 64 (B0, OD) + 8 CA + 8 nominal + 4 MO + 4 OP + 1 untraced | **about 2.5** | **cap 4.75** |

- **Basis:** 527 s mean and 611 s at most for a five-iteration unfold of this kind, 8 at once on a CPU node (measured, Tier 3 declaration section 9.1). Tracing adds
  about 13% (4,112 s against 3,636 s at 50 iterations). OP took 347 s. The limits use 900 s per unfold.
- **Memory:** 13.9 GB per unfold at most (measured), so eight fit on a node.
- **Account:** CPU, m5425. **Files:** EST under 1,000 for products and logs, plus a sparse checkout of about 7,000. A full checkout would be about 60,000.

## 8. Code, order and reading

- **Codex drafts it** from the bound text: the OD and CA arms, sums per fine cell for detected and missed events, the task list at 139.57 MeV, the Part B reader and the final
  reader, with tests. New files only. The Tier 3 files stay as they are, because their hashes are pinned.
- **A reader who isn't the author** checks the inputs, code and job table. The launch script goes to the director. The run has its own form, fence and GO.
- **Order:** dry job, its controls, then the main job. Part B can run at any time.
- **One read,** after every job has finished and the bound text is unchanged. Nothing is read from a partial set.

## 9. What it can't show

- Anything about real data, or about truths unlike these four and these 67 variations. The variations are the simulation's own model uncertainties, so they are mostly small shifts.
- How a particular better regressor would do. CA shows only what a perfect cell average gives at one truth. Nor whether the note's GiBUU hybrid loses its shift the same way.
- **The regressor learns from half of the simulation here, and from all of it in version 2.** Version 2's own transfer error could be somewhat smaller.
- The effect of a wrong detector simulation: pseudo-data and unfolding share one.
- The eight splits reuse the same simulated events, so their spread leaves out the finite size of the whole sample.
<!-- absence-ok: this section lists the test's own limits; it does not claim that a result is missing -->

## 10. tier3-design's answers to rev 1 (2026-12-22)

| question | answer | where |
|---|---|---|
| is 1% the right limit? | yes, argued from the smallest cell uncertainty | section 4 |
| is this GiBUU truth acceptable? | yes, if the report says when the note's GiBUU loss was not tested | section 4 |
| is Part B judged at the variations' own size, with the error over the shift printed and no rule? | yes | section 3 |
<!-- absence-ok: quotes a condition on the report's wording; it does not claim that a result is missing -->

**Changes it asked for:** the exact split (section 2); OD in the loop's own form (section 2); the CA arm (sections 2, 4 and 5); separate verdicts and no double counting (sections 3 to 5);
Part B's error bar and noise (section 3). I checked the split, OD and the covariance point against the code before writing them in.
**Rev 2:** approved after one fix to CA's control (section 6). It read the text only: the code still needs its own reader.
**The coverage run's truths are final:** G18 and AR23 only.

## 11. The director's conditions at binding (2026-12-22)

The director bound rev 3 at sha256 `d04a281f7a2410edb0ebd8468160aa10bd6eeb7b93bb5e5f9b4beb4427ed6a24`. Everything above this section is that text, unchanged. Where they differ, this section governs.

1. **Nominal control (section 6, "No false alarm").** It fails only if a nominal reading lies beyond ±1% by more than its error bar. If a nominal reading is just "can't tell", Part A
   can't read "works", but a "doesn't" still stands.
2. **Nothing is seen early.** The dry job and the controls print only pass or fail, counts, times and the largest control deviation. No error quantity and no split-to-split spread is
   printed or read before the one read. The limits, splits, truths and 20-event threshold don't change after the dry job.
   - What follows from this for the fault test in section 6: before the one read, it runs on made-up files, not on this run's products.
3. **Completeness (section 6, "Part B").** The 1e-3 limit stays. A fine cell above it is a stop, reported to the director. It is not a cell to leave out.
4. **New seeds (section 2).** The code's pull request shows the collision search. If a seed is taken, the next free one is used, chosen before any run.
5. **Order.** The bound text is committed in a records-only pull request before the code is approved.
