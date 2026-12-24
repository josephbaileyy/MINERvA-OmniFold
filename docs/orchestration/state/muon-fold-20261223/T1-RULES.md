# Test 1: limits and meaning, fixed before any event file is opened

science, 23 December 2026. Rules for T1a and T1b of question 1 (hub/science/tests.tsv). When this was written, no event file had been opened, no fold calculated, and O4-CLOSER-TO-TRUTH.md and NAMING-BINS.md not read.
**Not blind:** the shapes of all four results are known, and so are two folds on the old pT edges (IBU 0.51 and MINERvA's result 3.34 per bin).

## What is calculated
"Fold" = pass a true muon spectrum through the simulated detector and get the counts we should have measured.
- **y** = measured counts minus simulated background (N − B), in each reconstructed muon bin.
- **T1a:** f_i = Σ_j M_ij · x_j / x_sim,j. M_ij is the simulated, selected signal from true bin j in reconstructed bin i; x_j is a result, x_sim,j the simulation before unfolding.
  The response is the same for all: the simulation's, with its own hadronic mix. Edges: MINERvA's (0.075, 0.325, 0.475) for summed, separate 2D, IBU and MINERvA.
  In the 19 cells that MINERvA doesn't report, x/x_sim = 1. Their share of each count is printed.
- **T1b:** f_i = the sum of w_reco × (final event weight) over the selected simulated events in reconstructed bin i. This keeps the summed result's own hadronic mix.
- **T1b, second step:** the same, but every event gets the average weight of its fine true muon cell (each bin cut into 8 × 8). The difference between the two steps is the effect of the hadronic mix alone;
  the difference between the second step and T1a is only the variation inside a muon bin.
- **G** = (1/n) Σ (y_i − f_i)² / e_i², over the n reconstructed bins with data.

## Which uncertainties enter (the director's point 1)
| part | in e_i²? | why |
|---|---|---|
| data statistics | yes: N_i | |
| simulation statistics of the fold | yes: the sum of squared event weights | |
| simulation statistics of the background | yes: the sum of squared weights | |
| size of the background, detector response, flux, model | no, held fixed | the unfolding used the same background and the same response, so an error in them can't make its result misfit |

G is also given with data statistics alone. If the two versions give a different reading, the reading is "not decided".
MINERvA's result was made with another response and another counting of signal events (#2799, #2801). It is expected **not** to fit, above all at p∥ 40–60. It is a control, not a finding.

## How good a fit chance and overfitting alone would give (point 2)
- If a result were the truth, G would be 1 ± √(2/n) = 1 ± 0.10 for n = 205.
- All our results were fitted to these same counts. That can only make G **smaller**. So a G well above 1 can't come from overfitting, and the upper limit below holds without knowing how much overfitting there is.
- The other way round, a G below 1 is **no** merit: it is what a fit to the same data gives. Nothing is concluded from how small G is.
- For IBU the level can be calculated: 500 simulated experiments (counts fluctuated around the folded IBU result, each unfolded with 10 iterations). Mean and spread of G are printed.
- For OmniFold it would need new unfoldings of simulated data. Not done here. It would only matter for a reading based on a small G, and there is none.

## Limits
| reading | G |
|---|---|
| **fits** | at most 1.30 (= 1 + 3√(2/n); recalculated if n isn't 205) |
| **not decided** | 1.30 to 2.00 |
| **doesn't fit** | 2.00 or more |

**Can the data tell the two shapes apart at all?** D = (1/n) Σ (f_summed − f_2D)² / e². If D is below 1, "both fit" says nothing about the cause, and the answer is "these data can't tell".

## What each outcome means
**Summed result**

| T1b, own weights | T1a, 2D response | meaning |
|---|---|---|
| doesn't fit | any | The five-observable unfolding doesn't reproduce the muon counts it was given. **Method:** learner (A1), background removal in five variables (A4) or the fitted correction for missed events. The simulated hadron response (A3) isn't needed to explain it, but isn't excluded |
| fits | doesn't fit | The hadronic mix matters for the muon result: **A2 or A3**, if the second step of T1b confirms that the difference comes from the mix. T3 is then the next test |
| fits | fits | The muon data allow the summed shape as well as the others. The unfolding's choices decide between them |
| not decided | any | not decided |
| fits | not decided | not decided |

**Separate 2D result, T1a**

| separate 2D | IBU | meaning |
|---|---|---|
| doesn't fit | fits | OmniFold's own steps are behind 2D against IBU: learner or stopping point (B1), **or** missed events (B2). Test 1 can't separate these two; T1c and T4 can |
| fits | fits | The difference lies in what the muon data don't fix |
| any | doesn't fit | a control has failed: stop |

**Correction to Q1.md and to the T1a row in tests.tsv:** both say that a 2D misfit means the learner (B1). That is too narrow. The final weight is one function of the true variables for selected *and* missed events,
so a poor correction for missed events also shows up as a misfit.

**A misfit isn't yet the cause of the difference.** Its direction must match. One number describes this: α = Σ (y − f_summed)(f_2D − f_summed)/e² ÷ Σ (f_2D − f_summed)²/e².
α near 0: the counts lie at the summed result; near 1: at the separate 2D result. If the summed result doesn't fit but α is below 0.25, the sentence is: "it misfits, but not in the way that explains the difference from the 2D result."
α is a description: both results were fitted to these counts, so it has no significance.

## Controls. If one fails: stop, no reading
1. sha256 of every input.
2. Old edges, committed files only: 3.330 for MINERvA's result and 0.510 for IBU, each to ±0.005. This tests my program against foldtest.py. ibu-chi's error formula is used for this control only.
3. Old edges, from the event file against ibuchi_products.npz: N within 1 per bin; T and M summed over reconstructed bins within 0.23 per bin; B within 1 per bin.
4. The fold of the simulation itself (x = x_sim) equals the direct sum of its selected events, to 1e-9.
5. The recorded simulation column of bins.tsv against T from the event file: the same shape in the 205 bins to 0.1%.
6. IBU on MINERvA's edges fits (G at most 1.30).
7. A planted change must be seen: the folded summed result times a tilt of ±2% over p∥ gives G of 2 or more against itself. If not, the test is too weak for a reading "fits".
8. T1b only: the event weights, summed in the 205 true bins, give back the summed result, to 0.1% per bin in shape.

## Also printed, without a reading
- G of my own IBU after 1 to 20 iterations: a scale for how far each result is from the data.
- G per pT row and per p∥ column; y/f − 1 in the four regions named in RANKING.md; the total Σy/Σf.
- Measured events outside the five-observable window, per muon bin. The five-observable unfolding drops them from the data. In the simulation 428 of 20,404,292 selected events (0.002%) are outside and are kept
  (docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/members/f53.json). If the data lose more than 0.1% in any bin with over 1000 events, I report it as a finding of its own.

## Programs and data
- `hist.py` opens the event files and writes only sums per bin; `review` reads it first. `fold.py` reads only those sums and committed numbers; it is read too.
- Output stays in the hub, in hub/science/t1/. No single event is printed or stored. Nothing goes to Codex, agy or the outgoing filter.
- Version 2 and the 135 MeV files share the muon columns and w_reco: version 2's event file was made from the 135 MeV one "by changing only the true available energy and the completeness denominator"
  (docs/orchestration/state/v2-20261130/weights139-20261223/README.md). This is their record, not my check.
- T1b needs the event weights of version 2's central result. They lie in a closed folder: only with the director's word.

A change to these rules after the first run is written below with time and reason, never by editing the text above.

---
# Changes, dated. None was made after a run: no event file had been opened and no real fold calculated

## 2026-12-23T18:37:07Z, after review's read (hub/review-lane-20261223/REVIEW-science-T1.md)
1. **Separate 2D doesn't fit, IBU fits:** the reading "learner or missed events" holds only if "average weights against T1a (inside a bin)" is below 0.3. That number measures, for the summed result, whether one factor per muon bin
   is good enough for a fold. Otherwise, or without T1b, the reading is "not decided until T1c".
2. **Scale.** G is also printed with each fold scaled to the measured total. If only the scale misfits, the output says so.
3. **Rows and columns** (the director's request): if a result "fits" but single pT rows or p∥ columns are above their own limit 1 + 3√(2/bins), the output names them. IBU's are printed too, because control 6 is only an average.
4. **Corrected:** the committed cross sections are integrals per bin. Controls 5 and 8 therefore compare without dividing by the bin's area, and now include the scale.
5. **Control 1** also covers the sums: fold.py takes them only from the hist.py that was read and from the pinned files.
6. **Control 3** compares the whole response matrix, not only its sums.
7. **New controls:**
   - 9: selected simulated events without a true muon bin are in no fold. Their weight must be at most 0.1% of a bin's counts, or a tenth of its statistical error if that is larger.
   - 10: pT bins with the same outer edges in both edge sets hold the same sums.
   - 11: MINERvA's values equal the published ones, and the totals of MINERvA and of the separate 2D result equal ibu-chi's record, each to 1e-6.
   - 12: my own IBU after 10 iterations gives the committed IBU total to 0.1%.
8. α is "undefined" if the two folds are practically the same.

## 2026-12-23T19:22:37Z, after the first run stopped. Decided by the director (their answer (a) of 23 December)
**What happened:** the first run (hist-1.npz c61fd6b8, fold-1.json 2e7fd6dd) stopped at control 7: the planted tilt gave G = 1.254, and 2 was required. No reading was given.
**What I had seen before this change:** IBU's G (0.511), and three totals in hist.py's log: measured minus background 3,972,575; the summed result with its own weights 3,963,991; with average weights 3,973,439.
G of the other results, D and α were not printed and not looked at.
**Two faults of the rules:** the 2 was set without an estimate. And the heading "If one fails: stop, no reading" disagrees with control 7's own text, "too weak for a reading 'fits'".

1. **If control 7 fails, only the reading "fits" is forbidden** for the summed, the separate 2D and MINERvA's result. It becomes "not decided", also in every line of the tables. "Doesn't fit" stays allowed, at the same limit of 2.00.
   A test that is too weak can miss a misfit, but it can't create one. IBU keeps its limit in control 6. Every other failed control still means: stop.
2. **All limits stay as they are.**
3. fold.py runs once more, on the same sums. Then test 1 is closed, and "not decided" is the answer if it comes out.
4. Also printed: the difference of each fold's total from the measured one with its statistical error, and for control 3 in how many bins the event file and the committed sums differ.

## 2026-12-23T19:27:02Z, after review's third read, before the second run. No limit and no reading of test 1 changes
- For the three summed folds, G is also printed against the counts inside the five-observable window, which the summed result was fitted to. If it would read differently, the report says so.
  Seen before this change, in hist.py's log: the window removes 128 of 4,091,707 measured events.
- Beside the reading "learner or missed events", the output quotes G and the effect inside a bin. review pointed out that the limit of 0.3 is loose, because such distances add as roots.
- If control 7 has failed, the note about single rows and columns no longer says "fits".
