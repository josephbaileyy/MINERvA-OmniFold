# Test A at 139.57 MeV: our 5D binned IBU, passed back through the simulated detector
science, 28 December 2026. Director's yes: 28 December. **For `review`; not run.** No event file of version 2 has been opened for this. It takes the place of the 135 MeV test of 24 December (../a/A-RULES.md); what isn't named here is as there.

**What I know already**
- Our own result misses 2 of the sixteen cells (R10, R11) and 2 bins of the spectra. The new uncertainties, with and without the scaling, change neither the number nor the names (../newcov/RESULT.md). So I expect a = b = 2 with both.
- At 135 MeV the IBU missed 2 cells and 11 bins.
- The IBU's sixteen cells against ours at 139.57 MeV (ibu-chi's readout, on main).
- I expect the IBU to miss more bins of the spectra than our result, because of its wide bins.
- No pass-back number of the IBU at 139.57 MeV.

## Question
How many of the sixteen cells and of the 61 bins of the spectra (E_avail x W 41, E_avail 7, q3 7, W 6) does this IBU miss, and how many does our result miss, against the same counts?

## What is compared
- **IBU:** REF-G1-139's central result, main variant `fold`, five iterations, 32 true cells (three hold no simulated events), committed code 817c4da2, unchanged. It is made once more, because its 32 true cells weren't saved. Every simulated event gets its cell's factor. Events without a true bin keep 1, as in the IBU's own prediction.
- **Our result:** version 2's central weights, **event by event**. At 135 MeV only averaged factors were possible.
- **Counts, background, boxes, sets:** T1h's, with T1h's own program. Bins below 1000 counts are left out.
- **"Missed":** the misfit is larger than the reported uncertainty of **our** result **and** larger than 3 statistical errors. The same rule for both.
- **Uncertainty:** version 2's new one. With the scaling: main numbers A, B, a, b. Without: A', B', a', b'.

## Controls
| | control | if it fails |
|---|---|---|
| 1 | counts, background and simulation in every box are T1h's; the fine reconstructed bins add up to the boxes | no result |
| 2a | the IBU's sixteen cells are ibu-chi's: our cells x (1 + `fold_K5`), each within 1e-6 | no result |
| 2b | our sixteen cells, calculated from the weights, are the published ones, within 1e-6 | no result |
| 3 | the event factors give the IBU's own prediction in every fine bin, to 1e-9 of the largest | no result |
| 4 | our weights give T1h's fold and its sum of squares in every box, to 1e-9 of the largest | no result |
| 5 | the simulation before unfolding misfits, and a planted 1% is seen, in every set | no result |
| 6 | a second count, without T1h's functions, gives the same cells and bins by name | no result |
| 7 | the short way used for made-up counts gives the same factors and folds as the long way | no result |
| 8 | our own result misses the same 2 cells and 2 bins as before, by name, with both uncertainties | no IBU number is printed; the director is told first |

2a needs no closed file: ibu-chi's `central.npz` stays closed. T1h used the 135 MeV event file for our result. So control 4 also shows whether version 2's file has the same reconstructed values and weights in the same order.

## Made-up counts: how many does such an IBU miss when nothing is wrong?
1000 times, counts are drawn (Poisson) in every fine reconstructed bin from a known truth, unfolded with the same IBU and compared in the same way. Seed 13957. Response and background are exactly right in this test.
- **Truth 1, the main one: our own result.** It differs from the simulation inside the wide bins too. So this shows what two true bins per observable cost, together with the events outside the true grid, which the IBU leaves at 1.
- **Truth 2: the simulation itself.** Then the IBU starts at the truth, and it should miss about nothing.

**Reading, for cells and bins separately, with truth 1:**
| the real A or B | meaning |
|---|---|
| not above the 97.5% point of the 1000 repeats | this IBU can miss as many when nothing is wrong. The misses are no sign of a fault in the simulation or in the data |
| above it | it misses more than its wide bins explain **for this truth**. Another truth could cost more, so this is a hint and names no cause |

**Cells and bins that both results miss are named first.** The made-up counts hold no misfit between data and simulation beyond our result, so a count above the 97.5% point says something about the IBU only as far as our result doesn't miss the same cells or bins.

**Limits of this test:** the made-up counts come from the same simulated events as the response, so the statistical error of the simulation doesn't show. Our result is only one possible truth, and it is the one that we compare with. For this reason its own misses on made-up counts are zero by construction and aren't printed.

## What the note says
director-note's page, version 3, written before the run: `/tmp/claude-1000/s/531983000863/scratchpad/moves/SEC53-IBU-BACK-3.md`, sha256 3b50c97559c3c9f72da81fa12d7115301e96411f8e7de2d2642b865caecc558e. The four counts A, B, a, b stand side by side in the note, in the same two sentences **whatever comes out,** also where the IBU misses fewer than our result. The note doesn't say in words which matches better.

**The record does.** The program prints a number for it, with and without the scaling:
- 1: the IBU misses fewer in cells or bins, and not more in the other;
- 2: the IBU misses more in one, and not fewer in the other;
- 3: both counts are equal;
- 4: one count is better for the IBU, the other for our result.

It also names every bin whose status would change if a limit moved by 2%. The numbers of the made-up counts change none of the note's sentences; they go into the record.

## What it can't show
- Which result is closer to the truth, or which method is better.
- How much the agreement in the sixteen cells is worth: both were fitted to these counts.
- Why the IBU misses, beyond the reading above.
- Anything about other binned IBUs.

## Run
**One run,** on this machine, one thread, stopped after 60 minutes; at least 18 GB must be available. No NERSC. The 32 factors stay private. The program stops before any number if a file has another sha256.
**It needs the director's line** for two files, opened by this program only:
- events: `/home/agent/ibu-chi-data/copyhome/events139-unpacked/of_inputs_5d_v2.npz`, sha256 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f
- background: `/home/agent/ibu-chi-data/ki113-rebuild/stage0/bkg_dump.npz`, sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955. This is the 135 MeV file. Its two arrays used here are byte for byte version 2's (d1ea28f5...), and the program checks the sha256 of each.

Our weights (db5882b8...) are already allowed. If a control fails, or it isn't done by 4 January, the 135 MeV sentences stay. If ibu-chi's second calculation from 31 December changes the sixteen cells, this test is repeated under a new line.
