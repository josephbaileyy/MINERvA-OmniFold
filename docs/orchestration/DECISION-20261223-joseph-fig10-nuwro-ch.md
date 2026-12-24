# DECISION 2026-12-23: Joseph lets Fig. 10 use NuWro on hydrocarbon

**Recorded by** director-note, from Joseph's own message in director-note's session on 2026-12-23.

## The question and the answer
- **Asked:** in the comparison with the sixteen regions (Fig. 10), may the note use NuWro run directly on hydrocarbon, the detector's material, instead of on pure carbon? The director and director-note both recommended yes.
- **Joseph:** "and yes you can switch fig 10"

## The new sentences
Joseph was shown the six sentences of the abstract, Sec. 1 and Sec. 2, old beside new, with both chi-squared values and the new figure, and asked whether they are OK.
**Joseph, 2026-12-23 (recorded 11:48Z):** "1. yes but how was this overlooked before?" The six sentences go into the note word for word:

1. Before: Consistent with the trend reported by MINERvA, all three hydrocarbon predictions lie below our central values at high muon transverse momentum in each of the eight regions studied there.
   After: Consistent with the trend reported by MINERvA, all four hydrocarbon predictions lie below our central values at high muon transverse momentum in each of the eight regions studied there.
2. Before: NuWro 21.09~\cite{Golan:2012wx} and the transport model GiBUU 2019~\cite{Buss:2011mx} are generated on carbon with their quasielastic, resonant, deep-inelastic, and multinucleon channels.
   After: NuWro 21.09~\cite{Golan:2012wx} and the transport model GiBUU 2019~\cite{Buss:2011mx} are generated with their quasielastic, resonant, deep-inelastic, and multinucleon channels, NuWro on hydrocarbon and GiBUU on carbon.
3. Before: Because the data are per nucleon of hydrocarbon (CH), the NuWro and GiBUU comparisons differ in target as well as in model.
   After: Because the data are per nucleon of hydrocarbon (CH), the GiBUU comparison differs in target as well as in model.
4. Before: For closure tests, we reweight the Tune~v1 simulation to reproduce the predictions of GENIE with MEC, NuWro, and GiBUU in turn (Sec.~\ref{sec:fived16-fd}).
   After: For closure tests, we reweight the Tune~v1 simulation to reproduce the predictions of GENIE with MEC, GiBUU, and a separate NuWro 21.09 sample generated on carbon, in turn (Sec.~\ref{sec:fived16-fd}).
5. Before: This allows us to compare the result with a variety of physics models, including GENIE 2.12.10~\cite{Andreopoulos:2009rq} without and with the Valencia meson-exchange current (MEC) contribution~\cite{Nieves:2011pp}, MINERvA Tune v1~\cite{MINERvA:2021owq}, and, on carbon, NuWro 21.09~\cite{Golan:2012wx} and GiBUU 2019~\cite{Buss:2011mx}.
   After: This allows us to compare the result with a variety of physics models, including GENIE 2.12.10~\cite{Andreopoulos:2009rq} without and with the Valencia meson-exchange current (MEC) contribution~\cite{Nieves:2011pp}, MINERvA Tune v1~\cite{MINERvA:2021owq}, NuWro 21.09~\cite{Golan:2012wx}, and, on carbon, GiBUU 2019~\cite{Buss:2011mx}.
6. Before: All three hydrocarbon generator predictions lie below the unfolded integrals in every high-$p_T$ cell, although the per-cell differences carry no calibrated significance.
   After: All four hydrocarbon generator predictions lie below the unfolded integrals in every high-$p_T$ cell, although the per-cell differences carry no calibrated significance.

## What it changes
Item 30 of `DECISION-20261116-joseph-paper-batch.md` ("the carbon predictions are primary") no longer holds for NuWro in version 2 of the note.
- **NuWro:** the direct hydrocarbon run at 139.57 MeV is the main prediction.
- **GiBUU stays on carbon,** labelled. Its hydrogen sample failed a check.
- **A limit that stays:** the part of our uncertainty that comes from the spread between generators still uses carbon predictions.

## Why carbon was used before
A referee found that the separate hydrogen samples had lost events in aborted runs. The direct hydrocarbon run had no such losses, so that objection does not apply to it (the director, 2026-12-23).

## Fixed before the new comparison was read
- Hydrocarbon is the main NuWro prediction, and both chi-squared values, for hydrocarbon and for carbon, are printed whatever they are.
- The wording rule, logged by the director at 2026-12-23T10:33:30Z: if NuWro lies below our result in all eight high-pT regions, "all three hydrocarbon predictions" becomes "all four". Otherwise the sentences name the predictions for which it holds.

## The three chi-squared values for NuWro in the sixteen regions (version 2's covariance)
| NuWro | chi2 / 16 | use |
|---|---|---|
| run directly on hydrocarbon | 88.257 | main, printed |
| carbon | 83.518 | printed |
| carbon plus the separate hydrogen sample | 83.773 | not printed |

Source of the first two: PR #2794, `fd/nuwro-ch-20261223/nuwro_ch_values.json`, sha256 40a3206d9add7bbde2b4c5cd3cb1b81902b725017695ed61b417e1ed89253508. The third is from the director's message of 2026-12-23.

**Who saw what, and when**
- **83.8, the third value:** the director had it in their notes as "NuWro" before proposing the switch, and took it for carbon. director-note read it at 2026-12-23T11:02Z, in a report that did not say which version it was.
- **NuWro on hydrocarbon in bins of longitudinal momentum** (0.64 to 0.77 of our result at 10 to 60 GeV/c): both read it in the same report. director-note did so at 11:02Z.
- **88.257, the main value,** and NuWro's sixteen values: neither had read them when the rules were fixed. director-note read them in infra-247's record after it was committed.
- The direct run was chosen because of the referee's point about aborted runs in the hydrogen sample. Its chi-squared is higher than carbon's, but this does not show that it fits worse: the two values differ by 4.7, and the statistics of the two separate samples give that difference a standard deviation of 7.2. Adding hydrogen to the same carbon sample changes chi-squared by 0.25 +- 0.8 (PR #2795, `docs/orchestration/state/v2-5d-20261222/fd/nuwro-chi2-differences-20261223/`).

**The result by the rule:** NuWro on hydrocarbon lies below our result in all eight high-pT regions, by 12.5 % to 28.0 %.

## What changes in the note
The figure of the sixteen regions and its caption, the abstract, Secs. 1, 2 and 5.3, the conclusions, and the prediction file of the deposit.
The pins of the frozen text in `check_sec4_receipts.py` moved with this record.
