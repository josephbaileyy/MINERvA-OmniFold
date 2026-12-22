# The stand-in weight inside the unfolding: how big is what's left? (fs4-readout)

Asked for in RULING-COMPLETENESS-1222, section 3; due 2026-12-24T18:00Z. No NERSC use. Read by tier3-design, whose corrections are in.

**Every number here is the size of an effect, not a projected result.** All are ratios between two weightings or two unfoldings of the
same thing. No projected value was printed or saved (ruling FS4-RATIOS-1222).

## Answer

**There is a real leftover, and it is small: about 2% of the universe's largest shift in a deliberately extreme case, and too small to
see in three milder ones.** Two things leave one after the extraction divides by c:

| cause | size | what it rests on |
|---|---|---|
| the unfolding's weight varies inside a fine cell | about 2e-4 of the cross section, rms; 2.4e-3 in the worst merged cell | recorded job outputs, with merged cells standing in for real ones |
| the fit that fills in missed events ignores event weights: exact calculation | under 1% of the universe's largest shift in 1,500 random one-variable cases; under 2% in 1,500 random two-variable cases; up to 3.8% for the extreme class | tier3-design's calculation, with invented spectra |
| the same, with the production fit, extreme case | **2.2% of the largest shift** (0.0049 ± 0.0007 of the cross section, in one cell) | 12 synthetic runs; hidden class with weight 2 |
| the same, with the production fit, milder cases | not seen: under about 5% of the shift (one-sided 95%) | 12 synthetic runs; hidden class with weight 1.5, or Flux 0's weights |

- **The production fit's 2.2% is within the range of the exact calculation** for the same hidden class: 1.4% in the median case, 3.8% at
  worst.
- **The 5% limit assumes the leftover follows the shift.** In the exact calculation it mostly doesn't. A leftover in a single cell,
  unrelated to the shift, would show in the milder runs only above about 0.003 of the cross section.
- **Beside the band:** in each bin, a universe's leftover is at most about f times its largest shift in any bin, with f from the table.
  This holds for universes larger than Flux 0 too. Where a band is much smaller than that largest shift, the leftover could be a larger
  part of it, and this note doesn't bound that.

**The ruling's explanation needs a correction.** Its section 3 names stopping after five iterations as the second cause. In the
exact calculation, stopping early leaves nothing by itself; see section 3 here.

## The question

In a weight-only universe, an event that wasn't reconstructed carries the central weight instead of its own. The extraction divides by
the completeness c in each fine cell. What error is left?

## 1. What dividing by c does

If the unfolding gives each fine cell one weight, and the same weight in both runs, dividing by c is exact. That is algebra; a check on
5,119 cells agrees to 2e-16. It doesn't show that the weight is the same in both runs. That is section 3.

## 2. Variation inside a cell

The records hold one weight per fine cell, so the variation inside one can't be read from them. As a proxy I merged neighbouring fine
cells and treated each merged cell as one, using Flux universe 0.

| cells merged | weighted rms | largest |
|---|---|---|
| pairs in pT | 0.5e-4 | 1.4e-3 |
| pairs in p-parallel | 1.3e-4 | 1.8e-3 |
| pairs in W | 1.5e-4 | 2.4e-3 |
| pairs in available energy or q3 | under 0.1e-4 | 2.8e-4 |
| pairs on all five axes | 1.8e-4 | 1.0e-3 |
| groups of four on all five axes | 1.9e-4 | 0.8e-3 |

- Only cells with more than 1e-5 of the total weight are counted.
- Merging by four gives the same size as merging by two. So the proxy doesn't grow with cell width, and it can't be used to argue that
  the effect in real cells is smaller.
- Summed to one dimension, the all-pairs case moves no bin by more than 4.5e-4. This is the size of the effect, not a result.
- For comparison, universe 0's own weight ranges from 0.922 to 1.053 of the central one (5th to 95th percentile of cells with over
  1,000 events).

## 3. The missed events' weight inside the loop

**Where it enters.** Each iteration fits a regression on reconstructed events and uses it to fill in the missed ones. That fit gets no
event weights (`reg.fit(MCgen[pass_reco], new_w[pass_reco])`, omnifold_nn_core.py). The next step averages with weights. If a universe's
weight is correlated with the reconstructed values at fixed truth, the two averages differ. The missed events' weight then sets the mix
between them, so the stand-in changes the answer.

**Exact calculation (tier3-design, `exact-tier3/`).** The same update rules, with every fit replaced by its exact average and one
hidden class of events. All spectra are invented. With one truth variable:
- With a weighted regression, stand-in and real weights agree to better than 1e-6 at 5, 50 and 2,000 iterations.
- With the regression as coded, a leftover appears. In the strongest listed case it is 0.0047 at 5 iterations, 0.0014 at 50 and 0.0001 at
  2,000. By 2,000 it is at most 0.0001 in every listed case, though in two it first rises slightly. So in this calculation, early
  stopping matters only because the regression is unweighted.
- At five iterations, over 1,500 random cases, the largest leftover over the largest shift is 0.04% (median), 0.5% (99th percentile)
  and 0.9% (worst).
- Exact averages leave out the limited flexibility of the real fit. The synthetic runs cover that.

With two truth variables, available energy and W (`exact2d.py`), again at five iterations:

| 1,500 random cases each | largest leftover over largest shift: median / 99th percentile / worst |
|---|---|
| hidden classes of random strength | 0.06% / 1.3% / 1.8% |
| the extreme class of the harder case below | 1.4% / 3.3% / 3.8% |
| the extreme class, with a weighted regression | 0 / 0 / 0 |

For the extreme class, the leftover as a fraction of the shift runs from -3.6% to +2.3% and is negative in 54% of the cases.

**Synthetic runs.** The production loop (LightGBM, five iterations) on 100,000 invented events per sample, four seeds for each of three
cases. Each seed was unfolded three times: with the stand-in weights, with the real weights, and with the real weights changed by a
random 1e-4. The third is the control, because the fit moves by about 0.0023 even for that change. Numbers are fractions of the cross
section over the 16 published cells. In these 12 runs the pseudo-data's truth followed the central 139 result divided by the prior, fine cell
by fine cell.

| case | shift of the universe, rms | stand-in minus real, rms | control, rms | largest cell: stand-in / control |
|---|---|---|---|---|
| like Flux 0, plus a random hidden part | 0.0084 | 0.0022 | 0.0025 | 0.0079 / 0.0067 |
| three times Flux 0 | 0.0231 | 0.0025 | 0.0022 | 0.0063 / 0.0052 |
| a hidden interaction class, weight 1.5 | 0.0239 | 0.0022 | 0.0023 | 0.0055 / 0.0058 |

- **The difference is the size of the control in every case,** also after averaging the four seeds (0.0010 to 0.0014, against 0.0012
  to 0.0015).
- **Fraction of the shift left over,** control subtracted: 0.8% ± 2.9%, 2.5% ± 2.4% and 0.9% ± 2.5%. The last two cases together give
  1.7% ± 1.6%, so under 4.8% (one-sided 95%).
- **Of these three, only the third can show this effect.** It needs a hidden class that differs in both response and weight. The first case's hidden
  part is random and unrelated to the reconstructed values.

**The harder case** (`standin-fs4/HARD-PLAN.md`: the two numbers were fixed before the runs, and how to read their size before any output
was opened). Twelve seeds of one case, asked for by tier3-design. The hidden class has universe weight 2, half the reconstruction rate,
and measured available energy and W both 40% low. The pseudo-data's shape is invented.

| quantity | result |
|---|---|
| shift of the universe | 0.143 rms, 0.22 in the largest seed-averaged cell |
| largest difference of c from 1 | 0.21 |
| largest seed-averaged leftover, control subtracted | -0.0049 ± 0.0007 |
| the same, over the largest seed-averaged shift | 2.2% |
| chance of one this large in any of the 16 cells with no effect | 1 in 2,048, the smallest this test can give |
| fraction of the shift left over, all 16 cells | -1.2% ± 0.2% |

- **The leftover is real here.** The plan's reading rule compared its size with the one-variable case (about 0.8%), which would have read
  "more than exact". The two-variable calculation was made after this result was known. It changes the reading to "consistent with exact".
- **Cause:** the size and the sign both fit the unweighted regression alone. That is consistent with it being the cause, not proof: the
  exact calculation didn't use these runs' spectra, and no synthetic run used a weighted regression.
- **Compare only the ratios with the exact calculation.** Its shifts are larger (0.33 to 0.43 rms, against 0.143).
- **The minus sign** means the stand-in weights give a slightly smaller shift than the real ones in this case. The direction depends on the
  spectra and on how the data differ from the simulation, so it can't be assumed for a real universe.
- **How extreme it is:** this universe moves the 16 cells by 14% rms. The Flux-0-like case moves them by 0.8%.

## 4. What this can't show

- How the unfolding's weight varies inside a real fine cell. Section 2 is a proxy and would miss a feature narrower than a cell.
- The real universe unfolded with the real weights. That needs the missed events' true universe weights in the input files.
- Any universe but Flux 0 from the records. It is the only one whose completeness has been measured.
- The real sample. In section 3 the smearing, the positions inside a cell and the hidden classes are invented, the reconstruction rate
  depends only on pT and p-parallel, and 100,000 events is far fewer than in production.
- The change in the flux normalization. The shifts in section 3 leave it out.

## 5. Inputs and code

- **Inputs:** the committed cmodel139 receipt, and the period-truth job's output (ptruth-20261222T092229Z/s.out). The second one's
  checksum is committed and my copy matches it (1affc9c7…), but its arrays are only in ~/fs4-data, not in git.
- **Section 2:** `standin-fs4/records.py`. It now refuses to run, because it sums the version 2 central result over axes
  (FS4-RATIOS-1222).
- **Section 3:** the 12 runs' exact code is kept in `standin-fs4/as-run/` (toy.py.txt, sha256 7ef57f34…). **It isn't to be run before the
  V2-PROJ first-number GO,** because it draws on the central result. The outputs are in `out/`, and the table's numbers in `analyse.txt`
  (made by `analyse.py out`).
- **The harder case** reads no measured result: `hard.sh`, `toy.py`, `analyse_hard.py`. Outputs in `out-hard/`, numbers in `analyse_hard.txt`.
