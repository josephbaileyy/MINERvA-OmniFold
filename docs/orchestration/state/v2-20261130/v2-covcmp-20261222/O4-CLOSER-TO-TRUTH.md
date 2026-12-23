# O4: the words for each outcome of the fake-data test V2-COVCMP

By tier3-design, for director-note. Written before the test was run: no result of it exists on main.
<!-- Search: V2-COVCMP, v2-covcmp, more_than_one_fifth (repo_grep_safe over docs and nd-unfolding; listings of v2-covcmp-20261222/half2d and projection): programs, declaration and file lists only @ 6bd3d1878a000a9bf6a7676b3c7f1565bf0cf126 (comment line added by director-note) -->
**What I had seen when I wrote this:** some 139.57 MeV central values of the five-observable result, in some of the sixteen cells. I had seen no output of this test. The test uses only pseudo-experiments made with the 135 MeV version, and its rules were bound before this text (declaration 18dce403…, sections 4 and 5).
Text read at 97ea1aa1234ee893d1eae255691f8b9bc4297df6. Until the test's output is committed, every sentence in the text stays as it is.

**Where the numbers come from:** `readout.json`, field `reading`, and `bins-own.tsv`.
- L = number of bins in `less_accurate`, M = number in `more_accurate`, C = number in `low_coverage`.
- D_L and D_M = `largest_difference_less` and `largest_difference_more`, times 100, with one decimal (two if that gives 0.0).
- F = `lowest_fraction`, times 100, rounded to a whole percent.
- **The lists hold positions among the 205 reported bins, counted from 0, not cell numbers.** Take the edges from that row of `bins-own.tsv`.
- **[bins]:** up to six bins are named by their edges, in GeV/c. With more than six, the sentence points elsewhere: for less accurate bins, "marked in Fig.~\ref{fig:muon-four-way}"; for more accurate bins and for bins of low coverage, "listed in Table~\ref{…}", a small table in the appendix that names them all by their edges (the director's ruling; `NAMING-BINS.md` beside the declaration). The committed table lists every bin in either case.
- With a count of 1, use the singular.

## 1. sec5_xsec.tex:36, `vp-PASSAGE-closer-to-truth`

**Every outcome starts with:**
> We tested which of the two is closer to the truth with pseudo-experiments made with the \SI{135}{MeV} version of this analysis, at two GENIE tunes that the analysis does not use. We call one result less accurate in a bin if, at both tunes, the size of its mean bias exceeds the other's by more than a quarter of the summed result's uncertainty and by more than three standard errors.

**Then one of:**

| Outcome | Sentence |
|---|---|
| L = 0, M = 0 | "In the 198 bins tested, we see no difference in accuracy at this sensitivity." |
| L > 0, M = 0 | "The summed five-observable result is less accurate in L of the 198 bins tested ([bins]), by up to $D_L\%$ of the cross section. It is more accurate in none." |
| L = 0, M > 0 | "The summed five-observable result is more accurate in M of the 198 bins tested ([bins]), by up to $D_M\%$ of the cross section, and we see no bin where it is less accurate." |
| L > 0, M > 0 | "The summed five-observable result is less accurate in L of the 198 bins tested ([bins]), by up to $D_L\%$ of the cross section, and more accurate in M ([bins]), by up to $D_M\%$." |

**Every outcome ends with:**
> The other seven bins are not judged, because these pseudo-experiments leave out events with no defined $q_3$ or $W$, which matter there. All the pseudo-experiments share one simulated sample, and we have not bounded the bias this adds. The test does not show which result is closer to the truth in the data.

**If the comparison is not made** (the program stops, or the 2D tables can't be made): keep today's sentence, "We have not tested which of the two is closer to the truth." The declaration also asks for the projection's own bias and coverage in that case. The program gives no output without the 2D tables, so that would need a new decision.
<!-- absence-ok: words fixed in advance for the note, or a rule for them; not a claim that a result does not exist (comment line added by director-note) -->

**If L is above 39** (`more_than_one_fifth`), add this where the muon results are first presented:
> In pseudo-experiments made with the \SI{135}{MeV} version of this analysis, this result is less accurate than our separate 2D unfolding in L of the 198 bins tested (Sec.~\ref{sec:results-benchmarks}).

**Caption of Fig.~\ref{fig:muon-four-way}, if L > 0:** "[Marked] bins are those where the summed result is less accurate than the separate 2D unfolding in pseudo-experiments (Sec.~\ref{sec:results-benchmarks}). That test used our own $p_T$ edges, three of which differ slightly from those used here."

## 2. Coverage: the same test makes three other sentences untrue

**sec4_closure.tex:3, `vp-PASSAGE-summed-closure`,** becomes this, followed by one line from each table:
> We have not tested closure or coverage of the hadronic spectra summed from the five-observable result. For the muon cross section summed from it, we ran 300 pseudo-experiments with the \SI{135}{MeV} version at each of two GENIE tunes that the analysis does not use.
<!-- absence-ok: words fixed in advance for the note, or a rule for them; not a claim that a result does not exist (comment line added by director-note) -->

| Single bins | Sentence |
|---|---|
| C = 0 | "We detect no shortfall in the coverage of single bins at this sensitivity." |
| C > 0 | "In C of the 198 bins tested ([bins]), the error bars are too small: at one or both tunes they cover the truth less often than our error model predicts, in the worst case in $F\%$ of the pseudo-experiments." |

| All 205 bins together (`joint_coverage`) | Sentence |
|---|---|
| low | "The joint coverage of all 205 bins falls short, so the covariance gives no calibrated joint significance." |
| not evaluated | "We could not evaluate the joint coverage of all 205 bins, because the covariance is too close to singular, so it gives no calibrated joint significance." |
| not low | "We detect no shortfall in the joint coverage of all 205 bins at this sensitivity. This does not validate the errors." |

If C = 0 and the joint coverage is not low, print "This does not validate the errors." once, at the end.
For C > 0 with more than six bins, [bins] points to the appendix table, not to the figure. The figure marks only the less accurate bins.

**sec3_strategy.tex:49,** "because its coverage has not been tested in these bins" becomes:
<!-- absence-ok: words fixed in advance for the note, or a rule for them; not a claim that a result does not exist (comment line added by director-note) -->

| `joint_coverage` | Words |
|---|---|
| low | "because its joint coverage falls short in pseudo-experiments made with the \SI{135}{MeV} version" |
| not evaluated | "because we could not evaluate its joint coverage" |
| not low | "because its coverage has been tested only at two tunes, with the \SI{135}{MeV} version" |

The next sentence then begins "The coverage tests of the separate 2D unfolding and of the sixteen cells both fall short", without "we did make".

**sec6_conclusions.tex:9,** "Their coverage has not been tested" becomes "The coverage of the hadronic spectra has not been tested, and that of the muon cross section has been tested only with the \SI{135}{MeV} version". If C > 0 or the joint coverage is low, add ", and falls short there".
<!-- absence-ok: words fixed in advance for the note, or a rule for them; not a claim that a result does not exist (comment line added by director-note) -->

**The comment under sec6_conclusions.tex:9** quotes the projection declaration on coverage "at these binnings". It needs a dated line naming this test.

**These stay true:** sec3_strategy.tex:52 and sec5_xsec.tex:57 (hadronic spectra only), and sec4_closure.tex:17 ("these tests").

## 3. Never say, whatever comes out

- that either result is "validated", or that no difference seen means equal accuracy;
- that the test was made at 139.57 MeV;
- that an error bar, a central value or the leading result changes because of it.
