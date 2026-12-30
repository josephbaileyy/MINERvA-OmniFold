# Binned IBU on simulated data with a known truth, amendment 3: the other five truths

**By** ibu-chi, 30 December 2026, for the director's task of the same day. **In force only once the director has bound it by this file's sha256,** after `review` has read it and the program.
It adds to `RULES.md` (sha256 `7720c4426709e30482b53335be182e598ea95fa5bf7337d468368dfb373c9f43`), amendment 1 (`e9d69ee8edaa02eabe39fc71cbe53117dc432a174236571d0bb9bce1fe490bcd`) and amendment 2 (`9be78e98a3aa03f2cd88eaeb2b1fa5ccd5321b8e080eda744cdc8384955d27bc`). They and the bound program keep their bytes.

**Simulation only. CANNOT AUTHORIZE:** a job, opening a file, or a sentence of the note outside the ones below.

**Unchanged:** the method, bins, iterations (five is the primary number), the limits (p < 0.01, or |z| > 2 in a cell), the generators left out, and the controls, as far as they apply to these truths.

## What I knew before writing this
- **All 135 MeV results** of binned IBU and OmniFold at these five truths. With the reported uncertainty, IBU exceeds the limits only at `closure_nuwro`; with the smaller one also at `W3` and `stage0c_gibuu`.
- **OmniFold's grades at 139.57 MeV:** they were read before this was written, and I count as knowing them.
- **Not known to me:** any 139.57 MeV result of binned IBU at these five truths. Nobody has made one. <!-- absence-ok: this author's own knowledge at the time of writing, not a claim that no such result exists -->
- **All five are run,** whatever they showed at 135 MeV. The text reports all five or none.

## The truths
| truth | changes the prior by | in | simulated data | left out of the model spread |
|---|---|---|---|---|
| `stage0c_gibuu` | GiBUU over GENIE without MEC | available energy | halves, split 818000 | GiBUU |
| `W1` | NuWro over GENIE without MEC | available energy | halves, split 818100 | NuWro |
| `W2` | GENIE with MEC over GENIE without | available energy, W | halves, split 818200 | GENIE with MEC |
| `W3` | NuWro over GENIE without MEC | p_T, p_∥, available energy | halves, split 818300 | NuWro |
| `closure_nuwro` | NuWro over GENIE without MEC | all five observables | all of the simulation on both sides, no background | NuWro |

**Ratio files,** each checked by the program:

| truth | file | sha256 |
|---|---|---|
| `stage0c_gibuu` | `eavail-ratio-gibuu-over-genie-def139.json` | `216ec78db1feecc704982f804af6991dd6e3e41202743f5616b3a3fbe647ce7c` |
| `W1` | `w1-nuwro-over-genie-eavail-def139.json` | `ff55827429afbcd30f84e7c1c3f6c156098a83f166cdd49fdd2d922aca70b7db` |
| `W2` | `w2-genie-mec-over-cv-eavailW-def139.json` | `3d210c75c157d19f67c021a3da52a95a80aaa8e8ecd21b6896687e26bd49794e` |
| `W3` | `w3-nuwro-over-genie-pt-pz-eavail-def139.json` | `09ba8e3f131658ec5cbbacbd2f0aafdcdc6292688867aa75ac7159443fe6ebb2` |
| `closure_nuwro` | `nuwro.json` | `87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0` |

They are the five of `closure139-20261222/shapes-ratios.sha256`. The event file and the background file are those of `RULES.md`.

## Two differences from the first six truths
**1. OmniFold's runs at the four shapes have statistical fluctuations.** Its grade there is the mean of 20 pseudo-experiments, each with its own split. IBU is run once, at the first of these splits, without fluctuations, as `RULES.md` fixes for IBU. So:
- IBU's data are not OmniFold's event by event. They are the average of what OmniFold's first pseudo-experiment draws from.
- **OmniFold's word comes only from its committed grade.** The program makes no grade of OmniFold.
- The sizes of the two methods' biases are not compared here, and neither are their missing fractions. Readings 1 to 3 of `RULES.md` stay with GiBUU and the tilt.
- IBU's grade contains the chance of one split, and OmniFold's mean has less of it. The record says so.

**2. `closure_nuwro` uses all of the simulation on both sides,** as OmniFold's one file for this truth does. November's IBU used halves for it. Control 2 covers both forms.

## The program
`nd-unfolding/ibu_truths139/more_truths139.py`, sha256 `747079ed969b413c215149cfb775a83c22174a7005018f1340569e88257c0ab4`. It uses the bound `ibu_truths139.py` (`aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f`) unchanged and refuses any other. Tested on made-up events only, also against a textbook unfolding event by event; its tests notice all 45 planted faults (`mutants_more.py`).

## Controls. If one fails, there is no reading of any of the five
1. The sha256 of every input and of every program file that computes a number.
2. **The same code at 135 MeV:** the five truths in halves at split 991000, for all nine numbers of iterations, and `closure_nuwro` with all of the simulation after five. Missing fraction, RMS bias and, for the last one, the median bias agree with November's committed readouts to 1e-9 (relative). These results are known, so the output may be read at once.
3. **The same simulated data as OmniFold's file** for each truth, to 1e-12 (relative): the true cross section in every bin; for the four shapes, the sizes of both halves of signal and background, the template's weight, and the expected numbers of signal and background events; for `closure_nuwro`, the number of rows. The fluctuated numbers of events aren't compared, because IBU's data have no fluctuations.
4. Every number is finite, and every true cell is above zero.

## The grade
- **Uncertainty:** version 2's new covariance, by the `GRADE-SHAPES` line of 27 December in `ADDED-LINES.md`. With the scaling: `910a17fa1e25359f793b9415a8e9a2e927b43b9b7244c44933a93b6247674ee7`. Without it: `c8ff16e97e78836ec66af6e1f6a95538a3d43936ef3ff9a7fbd7bf09a2de3240`. Shifts: `473206c8a67e2b579dd37c794bd978e8961ab0d9b8e96f60a3f120e51c03bffc`. Both grades are made in one reading.
- **OmniFold's committed grades** must have been made with these same three files. The program checks it.
- **IBU's noise term is zero,** as for the first six truths.

## What the note may say
**These sentences replace sentence 6 of amendment 1.** "Stands out" is amendment 2's condition, with the scaling. The names are those of `FIVE-SHAPES-AMENDMENT-1.md`, shortened after their first mention.

**A. With the scaling,** one sentence for each group that isn't empty:

| IBU | OmniFold | sentence |
|---|---|---|
| stands out | doesn't | "{Names} {stands / stand} out with IBU, but not with OmniFold." |
| stands out | stands out | "{Names} {stands / stand} out with both methods." |
| doesn't | stands out | "{Names} {stands / stand} out with OmniFold, but not with IBU." |
| doesn't | doesn't | all five: "None of the five other truths stands out with either method." Some: "The other {number} of these truths stand out with neither method." One left: "The other truth stands out with neither method." |

**Always, if one of the four shapes** (`stage0c_gibuu`, `W1`, `W2`, `W3`) stands out with only one of the two methods, with or without the scaling. It follows directly after A if they differ with the scaling, and directly after B if they differ only without it:
"For four of these truths, OmniFold's bias is the average over 20 simulated experiments, while IBU's comes from a single one without statistical fluctuations, so a different outcome alone does not show that one method is better."

**B. Without the scaling,** only where IBU's verdict is different, after that: "Without the scaling, {name} {stands out / does not stand out} with IBU." A difference of OmniFold's own verdict is already said where the note gives its grades.

**C. The probability:** if a truth stands out with IBU, sentence P of amendment 2 holds for it as well.

- **Sentence 5 of amendment 1 stays:** IBU has no uncertainty of its own in this test.
- **Three of the five are ratios of NuWro to GENIE.** They are never counted as separate confirmations.
- **Not allowed, whatever comes out:** that one method is better, a cause, a comparison of the sizes of the biases, or that a difference from 135 MeV is an effect of the pion mass.
- **The whole table goes into the record,** whatever it shows.

**If it isn't read and recalculated in time for the release, or a control fails:** sentence 6 of amendment 1 stays, with "135 MeV", where the director has allowed it to stand. The five then follow in the next version.

## Order
1. `review` reads this text and the program. The director binds both by sha256 and names the files that the run may open.
2. Control 2, then one run of `unfold` into the closed folder, by ibu-chi. It prints no result. Its sha256 goes to the director. A run is repeated only after a machine fault that left no output.
3. The director's one line in `BOUND-3.md`: `IBU-TRUTHS139-MORE READ <date> mine <sha256> grades <sha256>`. "grades" is OmniFold's committed `result.json` of the reading `shapes` with the new covariance.
4. One reading, run by tier3-design, because ibu-chi still has limits of its own to fix for the same sixteen cells (interval test, S296). It is a run of a fixed program; the words above are not tier3-design's to change. **ibu-chi hears nothing of the result, from tier3-design or `review`, until those limits are bound** (director, 30 December). If the sentences go into the note earlier, tier3-design hands them to director-note.
5. `review` recalculates with its own program. Both must agree before anything goes into the note.

**Price:** minutes on this machine, one process, no contact with NERSC.
