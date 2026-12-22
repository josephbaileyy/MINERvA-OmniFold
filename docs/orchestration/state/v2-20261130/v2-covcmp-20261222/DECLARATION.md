# DECLARATION V2-COVCMP (DRAFT rev 4): is the projected 2D result less accurate than the separate 2D result?

**By** tier3-design, 2026-12-22, for the director's binding. Nothing in it has been computed.
**Bound before any file is opened for this test.** It is separate from V2-PROJ and does not hold up that declaration.

**Purpose.** Joseph's choice of 2026-12-22 keeps the five-observable result as the main measurement and has the paper say where its 2D numbers are less accurate. This test decides which bins, if any, that sentence names. It also reports how often the projection's error bars cover the truth.

**Known before writing:** the five-observable result's joint coverage on its sixteen cells and the separate 2D result's joint coverage, both printed in the note; and version 1's difference between the two results on data. The projection's bias and coverage in the muon bins have not been computed, to our knowledge.
Search: bias, closure or coverage near M224, M205, 205 bins or cells, muon grid or muon bins; coverage near projection, projected or summed @ 2ed40309a0de630fe9288f113b01d783c0cf239f

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; opening any file of the separate 2D result's pseudo-experiments; any change to a covariance.

## 1. What is used

- **Fake truths:** the two held-out GENIE tunes, G18 and AR23. Neither is used in the analysis.
- **Projection:** 300 existing pseudo-experiments per tune, in the reading that keeps every detector term (`all`). The covariance is rebuilt at each tune from its 100 flux universes, its band universes and its 2,000 statistical replicas, as V2-F2D section 4.4 defines it (bound 2026-12-09), with the full set of blocks. The other reading (`minus2`) is not opened. These are the December 2026 reruns, made after the completeness fix of KNOWN_ISSUES 113. The note's sixteen-cell counts come from the earlier files, made before it.
- **Separate 2D result:** its existing 300 pseudo-experiments per tune, with the refined estimator that the note prints. They use the same per-event tune weights as the projection's. **Their custodian, cov2d, runs that half** on the definitions below, and hands over only the outputs section 3 names, to the director first. The author of this text opens none of those files. The director allowed this on 2026-12-22. Section 5 says what happens if the files are gone.
- **Not paired.** Each pseudo-experiment draws its own systematic variation, so its truth is its own, and nothing links a 2D draw to a 5D one. Averages over the 300 are compared, never one against one.
- **Mass:** all of these were made with the 135 MeV version. The test is of the method, at 135 MeV.
- **No new unfolding.**

## 2. Bins

- **Comparison:** the 205 reported bins on our own pT edges, where both results can be histogrammed exactly. 109 of them are identical to MINERvA's published bins. The other 96 differ by 0.005 GeV/c at one edge or both.
- **Projection alone:** the same quantities on MINERvA's 205 published bins as well, for the figure.
- **"Reported" on our own edges** means the same (row, column) positions as MINERvA's 205 bins.
- **Both binnings of the projection are summed from the union histograms,** over all of E_avail, q3 and W. The four unreported boxes are included, as in the projection declaration. V2-F2D's maps leave them out, so they are not reused.
- **Seven bins are not judged by rules (a) and (b).** A histogram cannot hold the events with no defined q3 or W, and these pseudo-experiments have no per-event files. The published projection includes those events. In version 1 they carry more than 1% of seven bins, up to 28%: pT 0–0.075 with p∥ 10–15, 15–20, 20–40 and 40–60 GeV/c, and pT 0.075–0.15 with p∥ 15–20, 20–40 and 40–60. The results there are printed. Rules (a) and (b) do not count or name them, and the paper says that the test does not cover them. Rule (c) keeps all 205 bins, as sums of the histograms.
- No bin is added, merged or dropped after a file is opened.

## 3. What is computed, per bin and per tune

With X the unfolded value and T the truth of the same pseudo-experiment. Two steps are drawn at scoring, not unfolded: the lateral shifts and the 1.4% normalization. Bias uses X **before** those two steps, for both results, because they average to zero and would only add noise. Spread and coverage use X **after** them, each as its own bound declaration defines them.

1. **Bias:** b = mean(X − T) / mean(T), over the 300, with its standard error.
2. **Spread:** the standard deviation of X − T over mean(T).
3. **Coverage:** the number of the 300 with |X − T| ≤ σ, where σ is the projection's rebuilt uncertainty in that bin.
4. **Joint coverage:** the number of the 300 whose χ² over all 205 bins lies inside the 68.27% region. It is computed only if V2-F2D section 4.3's conditioning rule holds. Otherwise the readout says "not evaluated".

The projection's noise-free unfold at each tune is printed beside its bias as a check. It decides nothing. The separate 2D result has no noise-free unfold at these tunes.

**Named outputs of the 2D half:** per bin and per tune, the bias, its standard error and the spread. Nothing else.

**The 2D covered count waits.** It needs a 2D covariance rebuilt at each tune, and this text names none. It is produced only after a revision names that covariance by file and sha256. If it is not the one the note prints, Joseph decides first. Rule (a) uses only the biases, so it does not wait.

**Like with like.** Bias is comparable between the two results. Spread and coverage are only shown side by side: the 2D pseudo-experiments vary only the data counts, and the projection's also resample the simulation and the background template.

## 4. Decision rules

**(a) Accuracy, the main question.** Let σ be the projection's uncertainty in the bin at that tune, relative to the truth. In each bin:

| outcome | rule, required at **both** tunes |
|---|---|
| projection less accurate | \|b_5D\| − \|b_2D\| is above 0.25 σ and above 3 combined standard errors |
| projection more accurate | \|b_2D\| − \|b_5D\| is above both |
| no difference seen | anything else |

- 0.25 σ is fixed because a smaller bias adds less than 4% to an error bar in quadrature.
- With 300 pseudo-experiments on each side, 0.25 σ is about 3 combined standard errors if both spreads equal σ. Two results of equal accuracy would then give fewer than 0.001 false bins, treating the two tunes as independent.

**(b) Coverage per bin.** The target is not a fixed 68.27%. It is the probability that the additive model of the uncertainties gives for that bin (V2-F2D section 4.4), estimated from 2,000,000 random vectors and lowered by 3 Monte Carlo standard errors, as there. Section 4a gives the seeds. A bin is **low** if the binomial probability of so few covered pseudo-experiments is below 0.025 / 198 at either tune. If the target is 68.27%, that means 174 or fewer of 300 (58%). The chance to flag a bin that truly covers 60% is 26%, and one that truly covers 55% is 86%.

**(c) Joint coverage.** Low if the binomial probability is below 0.025 at either tune, against the additive model's joint probability, estimated and lowered in the same way. If the target is 68.27%, that means 188 or fewer of 300.

### 4a. Seeds of the coverage targets

| tune | our own edges | MINERvA's edges |
|---|---|---|
| G18 | 4,850,110 | 4,850,120 |
| AR23 | 4,850,210 | 4,850,220 |

## 5. What follows

| result | what the paper does |
|---|---|
| one or more bins where the projection is more accurate | says so beside any less accurate ones, with their number and the largest bias difference. It draws no wider conclusion |
| one or more bins where the projection is less accurate | says that the projected 2D numbers are less accurate there, names the bins, gives the largest bias difference, and marks them in the four-way figure |
| more than 39 of the 198 judged bins (one fifth) | also says so where the muon results are first presented |
| no bin where the projection is less accurate | says that no loss of accuracy was seen at this sensitivity, at 135 MeV |
| one or more judged bins with low coverage | names them, gives the lowest fraction, and says that the error bars are too small there |
| joint coverage low, or not evaluated | says that the covariance gives no calibrated joint significance for the 205 bins. The projection declaration already prints none |
| coverage not low | says that no shortfall was detected at this sensitivity. It does not say that the errors are validated |
| the 2D half cannot be made, for example because its files are gone | (a) is not decided. The paper does not say "less accurate" anywhere. It gives the projection's own bias and coverage, and says that the comparison was not made |

- **Nothing here changes an error bar, a central value, or which result leads.** Widening an error bar would need its own declaration, tested on a truth other than these two.
- The results are printed whatever they are, all 205 bins in one committed table.
- The text always says that the test was made with the 135 MeV version.

## 6. Limits

- Two truths, both GENIE. A different truth can give a different bias.
- **One simulated sample.** Each bias is conditional on it, and no standard error here includes that sample's own statistical fluctuation.
  - In the 2D half, all 300 pseudo-experiments of a tune unfold with the same simulation weights. Any shift from that sample is the same in all of them, so it stays in b_2D as a constant.
  - In the projection, the weights are resampled around the same sample. That averages out the resampling, not the sample's own fluctuation. The projection's noise-free unfold, printed beside its bias, shows what the resampling adds.
  - In both halves, the pseudo-data are made from the same simulated events that the unfolding trains on, so the sample's shift may cancel in part. This test cannot show how much. No committed record we know of bounds it, so the readout says that it is not bounded.
- The pseudo-experiments do not test the detector response or the run periods. The lateral part is carried over from data.
- The added fluctuation term is left out, because its size was measured on these same pseudo-experiments.
- The two tunes are not independent of each other, so agreement between them is weaker than two separate tests.

## 7. Controls (each a STOP)

1. Every file matches its committed sha256 before it is opened, and its class verdict is PASS.
2. The same code, on the sixteen cells, reproduces LL5D's committed `counts` and `joint_count` for `g18/all` and `ar23/all`, exactly (`fd/receipts-ll5d/readout/node/readout-g18.json` and `readout-ar23.json`). For this check only, it uses **LL5D's original files, not the reruns**: its saved fine-grid unfolds, with the pseudo-experiments and statistical replicas 1–50 among them, and the data central value and lateral blocks of `s1_assembly.npz`, as V2-F2D's control 5 does. The reruns cannot reproduce those counts exactly, because the completeness fix changed them. The sixteen-cell counts from the reruns are printed beside, with no verdict.
3. Each union histogram re-sums to its fine histogram, relative 10⁻¹².
4. In the 109 shared bins, the two binnings give the same X and T for each pseudo-experiment, relative 10⁻¹², and the same σ, relative 10⁻⁹. Bias is not compared, because it is a small difference of large sums.
5. On a synthetic set with a known bias of 1 σ in ten bins and none in the rest, made with `numpy.random.default_rng(20261222)`, rule (a) finds the ten and no other. The ten are among the 198 judged bins.

## 8. Order

1. Bound and on main.
2. The file list is written from committed fetch records, with every sha256, and names the verdict file of each class: the pseudo-experiments, the flux and band universes, the 2,000 replicas per tune, the data central value, the lateral endpoints and the C_model unfolds. A class with no PASS verdict is a STOP. Then the copy home, under its own GO, after any version-2 copy.
3. The code is written by someone other than the author of this text, passes controls 1–5, and has one outside read. cov2d runs the same summing and bias functions on the 2D half.
4. One run. The full output is committed before any sentence is written.

The coverage run planned at 139 MeV can repeat the projection's half of this at the same bins, because each of its members will write the same histograms. It gets its own declaration.
