# DECLARATION V2-PROJ (rev 2): 2D, 3D, 4D and (E_avail, W) views of the version-2 five-observable result

**By** tier3-design, 2026-12-22, under the director's ruling V2-PROJECTION-DECLARE. For the director's binding.
**It must be bound, and its commit on main, before any version-2 projected value or covariance is computed.**
No version-2 projected number is made without the director's line "V2-PROJ FIRST NUMBER GO", even after binding.
It amends no bound file. It uses ENSEMBLE-DECLARATION §3.3's saved histograms at their default (parent-cell factors), and it does not use that section's sliver-completeness option. V2-F2D and B2C5 keep their own scope.

**Known before this was written (135 MeV, version 1):**
- the projection's central values on MINERvA's edges and their differences from MINERvA and from the separate 2D result (`proj5d-published-20261207`, `proj5d-published-r2-20261210`);
- version 1's Sec. 5.1 and 5.2 numbers;
- the 16-cell covariance.
So "fixed in advance" means before version-2 numbers. It does not mean blind. In particular, measured against MINERvA's uncertainties, version 1 would have missed section 6's limits: 22 of the 205 bins differ from the separate 2D result by more than that uncertainty. At the highest pT, version 1's projection is 11.9% above MINERvA and the separate result is 3.7% above. Section 6 uses our own uncertainty instead, and version 1's count against that is not known.

**Which result leads.** Joseph chose this on 2026-12-22, before any version-2 projected number existed and knowing the version-1 outcome above: the five-observable result is the main measurement, and the 2D numbers come from it (`DECISION-20261222-joseph-5d-main-measurement.md`). Joseph can change this until the first projected number exists.

**CANNOT AUTHORIZE:** any run, fetch or NERSC contact; any note text; any claim of coverage; any choice on the separate 2D covariance.

## 1. Binnings

| name | bins | edges |
|---|---|---|
| M205 | the 205 reported (pT, p∥) bins | MINERvA's published edges |
| P-pT, P-p∥ | sums of M205's bin integrals | the same |
| P-Eav, P-q3, P-W | 7, 7, 6 | the fine edges |
| J-Eav-q3, J-Eav-W | 49, 42 | the fine edges |
| LR | 2: q3 0.4–0.6 and q3 0.6–1.2 GeV/c, each with E_avail 0–0.4 GeV and p∥ < 20 GeV/c | the whole fine cells that match MINERvA's published low-recoil grid; written out here, so no script chooses them |
| TOT | 1 | the sum of M205 |

- Each bin is a union of whole bins of the two-edge ("union") grid. Any other binning needs a revision, bound first. One further sum is allowed, from P-Eav's own f and V: the share of the cross section with E_avail below 0.8 GeV (its first four bins). Its uncertainty is propagated through the ratio with P-Eav's full V, because the numerator and the total are correlated.
- **Quadrant comparison (`cr`).** Sums of whole reported cells into the four muon quadrants are allowed, taken from the sixteen-cell f and its total covariance. They are reported as differences only, with no verdict, and they also wait for the first-number GO.
- **Region.** M205, P-pT, P-p∥ and TOT are sums over the 205 reported muon bins and over all of q3, W and E_avail. P-Eav, P-q3, P-W, J-Eav-q3 and J-Eav-W sum over the whole muon range, all 224 bins. LR covers only its own two cells.
- The 19 muon bins that MINERvA does not report lie outside the 20-degree limit and have zero prior content (2D prior, d2b7013a…), so the first two regions should hold the same cross section. Control 5 tests this at 139.57 MeV.
- LR has no reported-cell mask. `compare_ascencio_fullcov.py` is not used: it reads version-1 files.
- The four unreported boxes are included. In the prior they hold a fraction 3 × 10⁻⁸ of the weight. The 16-cell result leaves them out.
- **Empty bins.** A bin is empty if no event of the central member's kinematics table falls in it. That table holds the true coordinates and prior weight of every event that passes the truth selection. Empty bins are shown blank and enter no matrix. The code writes the list for each binning, with its sha256, before it reads any unfolded value.

## 2. Central value f_B

- **M205, P-pT, P-p∥, TOT:** summed from the central member's per-event weights by each event's true pT and p∥, in float64. Events with no defined true q3 or W are **included**. The factor per event is 1 / (flux × nucleons × exposure), with completeness 1. The flux is that of the event's parent fine pT bin, from `phi_cv` in the assembler's X01 file. Its digest must equal `flux_cv_sha256` in the central union file's meta. A mismatch is a STOP.
- **All other binnings:** summed from the central member's union histogram, g_B. Events without a defined q3 or W have no bin there and are left out. The readout prints the share left out.
- For M205 the readout prints f_B and g_B side by side, with the share of each bin that the added events carry. In version 1 that share reached 28% in one bin (pT 0–0.075, p∥ 20–40 GeV/c).
- A bin with g_B = 0 is shown blank and enters no matrix, whatever f_B is.

## 3. Covariance V_B

- **Members:** the version-2 classes only, each with its class verdict: central, 2,000 statistical replicas, 175 universes, 10 lateral endpoints, the C_resp species and the run periods, plus the four data-prior model unfolds. No version-1 product enters. A missing class is a STOP. No block is left out silently.
- **Pins:** the projection reads the same committed input manifest, at the same sha256, as the version-2 sixteen-cell assembly. That manifest names each file's sha256 and the class verdict it comes from. It adds only these:

| input | pin |
|---|---|
| central per-event weights | `data_b-_j-.w.npz` `db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5` (`central139-20261222/README.md`) |
| the central member's kinematics table: true coordinates and prior weights | `of_inputs_5d_v2.table.npz` `a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e`. It must equal the `table_sha256` in the weight file's header, whose `input_npz_sha256` must be `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f` |
| central union histogram | `data_b-_j-.union.npz` `72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16`, the same row |
| each run period's own simulated truth T_X (PA, PB, PC and ALL) **on the union grid** | fs4-readout's files, made from the same period inputs as the period class. **The sha256 values are added to the pin table when the files land. Without them this is a STOP** |
| the exposure shares e_X | the values the sixteen-cell assembly uses, read at full precision from the file it pins |
| the four data-prior model unfolds | products: `cmodel139-20261222/files.tsv`. Union histograms: the four `ms139` rows `L-5D-PV_e_{tune_v1,genie_mec,nuwro,gibuu}.union.npz` in `copyhome-20261222/files.tsv`. Used under the director's rule CMODEL5D-139-1222 |
| union histograms of the C_resp species and of the run periods' data unfolds X_X | the accepted class manifests. **The sha256 values are added to the pin table from there. A missing one is a STOP** |
| version-1 replay only (control 6) | `weights.npz` `0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6`, `constants.npz` `d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01`, `constants.json` `8f009d828163161418e94997428c80a8c723fa3a015fcb63165861aa3312c3aa`, from `proj5d-published-r2-20261210/INPUTS-MANIFEST.tsv` |
| separate 2D result, MINERvA's edges | `er.root` `5171c7b8ecacda6090e242349dd622218c1c38885c60ef8b91027033a8c4b780`, from `ibu-chi2-20261123/tier1/units/e` |
| 2D IBU | `tier1/signed/signed_data.npz` `d2b7013ad2c3ca883cf639585ac3661ff52d291db32f770087599b82728a30c1` |
| MINERvA's result and covariance | the published file that `tier1/signed` staged, `6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3` |
| MINERvA's low-recoil table | `748afa9235f7e06b6415f213109106011ea6afa70ba8738d30e90c78a2fbde5a` |

  A file that differs from its pin is a STOP.
- **Recipe:** S1's, with the binning's own matrix U_B on the union histograms: statistics as a sample covariance (ddof 1); bands mean-centred with 1/N, flux with the constrained weights; laterals from the endpoint difference, with each MINOS endpoint rescaled by its X01 factor in the parent pT bin before the difference; normalization 1.4%; C_model, C_resp and C_PL,5D by their own formulas. C_PL,5D uses r_X = X_X / T_X at the binning itself, with both parts from union histograms. A binning where any T_X is zero in a filled bin is a STOP.
- **Seed block.** It is computed from the seed class, added and reported. It is expected to be exactly zero, as in version 1. A non-zero value goes to the director before use, and leaving a non-zero block out is a STOP.
- **C_model's label** (PASS, FAIL or NOT_POWERED) is printed wherever the block is reported. The block is used whatever the label says, as that rule fixes.
- **Inflation.** Let ΔC = C_e^infl − C_e on the sixteen cells. V_B gains W ΔC Wᵀ, with W_{b,R} = g(b ∩ R) / g(R). The added variance of a cell is treated as fully correlated inside it and spread by content. At the sixteen cells W is the identity. The four unreported boxes have no entry in W, so their content gets no inflation.
- **Rescaling for M205, P-pT, P-p∥ and TOT:** V_B is multiplied on both sides by diag(f_B / g_B), so that it is the same fractional covariance around f_B. This gives the added events the fractional uncertainty of the others in their bin. That is an assumption, and the readout says so where it prints the added share.
- **Reported:** V_B, its correlation matrix, and each block's own uncertainty per bin.

## 4. Controls (each a STOP)

1. **Fine sums:** each member's union histogram re-sums to its fine histogram, relative 10⁻¹².
2. **Sixteen cells:** the same code at the sixteen cells reproduces the version-2 reported f, relative 10⁻¹⁰, and every block and the total to |ΔC_ij| ≤ 10⁻¹⁰ · √(C_ii · C_jj), with C the total covariance. The union-grid T_X re-sum to the fine-grid ones, relative 10⁻¹².
3. **Two routes:** at M205, per-event sums without the added events equal g_B to 10⁻³ in every bin with more than 10⁻⁵ of the total.
4. **Completeness, per class:** for one member of each class, and for all four run-period inputs, the largest |c − 1| over fine cells with content. Above 10⁻³, the class goes to the director before use.
5. **Consistency:** in g_B, P-pT, P-p∥ and TOT from M205 equal their direct sums, relative 10⁻¹². The 19 unreported muon bins hold at most 10⁻⁹ of the total, and P-Eav, P-q3, P-W, J-Eav-q3 and J-Eav-W each sum to TOT within 10⁻⁹. LR is not part of this control. f_B is not either, because its extra events have no q3 or W.
6. **Version-1 replay,** before any version-2 file is opened. It uses version 1's own definitions, not section 2's:
   - **the 205 values:** the per-event sum on `weights.npz`, with each event divided by its fine cell's completeness, over events in version 1's `good` cells only. That leaves out the events with no defined q3 or W. It reproduces `proj5d-published-r2-20261210/proj5d-out.json`'s 205 values, relative 10⁻⁹;
   - **the added events:** the share of each bin carried by the left-out events reproduces `dropped_share` in that record's `sentinel-out.json`, by that record's definition, to an absolute difference of 10⁻⁹, because the share can be exactly zero.
   - Completeness and the event selection are arguments of the one summing function, so version 1 and version 2 run the same code. The replay tests the event binning and the M205 sums. It does not test the union-histogram route or any covariance. Controls 1–3 and 5 do that on version-2 files.
7. **Matrices:** V_B and ΔC are each symmetric and finite, with no eigenvalue below −10⁻¹² of their largest.

## 5. Comparison statistics

**With MINERvA, at M205:**
- the ratio of integrals; the ratio per bin; the share of bins within 10%; the mean and spread of differences in units of MINERvA's uncertainty;
- the distance per bin, dᵀC⁻¹d / 205, with MINERvA's full covariance, as a description only. The note already gives it for the separate 2D result and for our 2D IBU;
- **shape-only χ².** Bin integrals are divided by their sum. The covariance is propagated through that division. The bin with the largest f_B is then dropped, for both covariances. That removes the single null direction. χ² does not depend on which bin is dropped, but the eigenvalue test below does, so the bin is fixed here. It has one fewer degree of freedom than the number of filled bins: 204 if none of the 205 is empty. "204" below means that number.
  - **Primary:** MINERvA's covariance.
  - **Secondary:** ours, printed only if all of these hold for the reduced matrix in correlation form:
    1. smallest over largest eigenvalue at least 10⁻¹⁰;
    2. the **calibrated** χ² changes by at most 10% when the statistical block is built from replicas 1–1,000 alone, and from 1,001–2,000 alone.
  - **Calibration.** Only the statistical block is sampled, so the usual factor for a fully sampled matrix is wrong here. Instead: take the assembled matrix as the truth, and keep every other block fixed, ΔC included. Draw N Gaussian vectors from its statistical block, rebuild the matrix, and recompute χ² for the observed difference. ρ_N is the mean of that χ² over 1,000 draws, divided by χ² with the assembled matrix. The calibrated χ² is χ²/ρ_N, with ρ_2000 for all replicas and ρ_1000 for each half. The statistical block is first projected to the 204 shape bins. Each draw is N rows of 204 standard normals times the transposed lower Cholesky factor of that block, drawn as one `standard_normal((N, 204))` call per draw, in float64. The generator is `numpy.random.default_rng(20261222)`, started afresh for ρ_2000 and again for ρ_1000. A repeat on another machine is compared to 10⁻¹⁰ relative, not bit for bit.
  - Synthetic check before binding (K = 204, statistical share of the variance 0, 0.2, 0.5 and 1; 12 trials each): the calibrated χ² is within 1% of the true one on average, where the plain χ² is up to 11% high. The halves pass in 47 of 48 trials.
  - The readout prints the plain and the calibrated χ², both labelled.
  - If either fails, the readout prints "not evaluated: the matrix is too nearly singular", with the eigenvalue ratio, and no number.
- No truncation, smoothing or pseudo-inverse replaces a failed test.
- **No p-value and no significance.** The correlation between the two results is not known.
- The scan over an assumed correlation uses version 1's code and is run only if both covariances pass test 1.

**With MINERvA, at P-pT and P-p∥:** the ratio per bin, and the number of the 30 bins in which f_B is closer to MINERvA than to the prior.
- The prior is Tune v1 at 139.57 MeV, summed from the pinned kinematics table's prior weights over the same 205 bins, with the same factor as f_B.
- A bin counts if |f_B − MINERvA| < |f_B − prior|. It is a count only, with no significance.

**With MINERvA's low-recoil result, at LR:** the ratio per bin with both uncertainties shown. No combined χ².

**With predictions:** ratios only. Any χ² against a prediction falls under B2C5.

## 6. Agreement check with the separate 2D result

This compares our two results with each other. It is not a pass or fail of the measurement. The projection f at M205 is compared with the separate 2D central value on MINERvA's edges (`er.root`). With d the difference and σ the projection's total uncertainty from section 3, the two **agree** if all three hold:
- (a) the integrals agree within 0.5%;
- (b) at most 10 of the 205 bins have |d| > σ;
- (c) no bin has |d| > 2σ.

**What follows.** The five-observable result leads in every case. The check changes only what the text says:

| outcome | what the note says |
|---|---|
| all three hold | the two results agree within the limits, with the three numbers |
| any one is missed | the two results differ by more than the limits, with the three numbers and where the bins are. The gap is shown in the four-way figure |

- The limits are not changed after the result is seen, and the gap is never turned into an extra uncertainty.
- **Less accurate bins.** The note says that the projection is less accurate somewhere only if the fake-data comparison shows it, under its own declaration. Any added uncertainty would come from there. Until then the note says that this has not been tested. <!-- absence-ok: a rule for the note's wording, not a claim that a result does not exist -->
- **Why these limits.** The two results share data, flux and detector model, so a difference comparable to the quoted uncertainty would be a method effect that the uncertainty does not contain. σ includes flux and normalization, which both results share, so (b) and (c) are easier to meet than a comparison on the independent parts alone would be.

## 6a. The four two-dimensional results in one figure

Joseph asked for the four results together. One figure on the M205 bins, as ratios to MINERvA's result:

| result | drawn as |
|---|---|
| MINERvA | 1, with its own uncertainty |
| the projection, f_B | central values with V_B's uncertainty |
| our separate 2D result | central values only |
| our 2D IBU | central values only: refined target, **ten iterations** (`refined_xsec`, `ks` = 10) |

- **Ten iterations** is the number the note uses for its 2D IBU, and MINERvA's own. It was chosen before any version-2 number. Five iterations lie closer to MINERvA (χ²/205 of 0.395 against 0.538 at 135 MeV, where the 2D result does not depend on the pion mass), so the choice does not favour agreement.
- **No bars on the separate 2D result.** Its covariance exists only on our own pT edges, which differ from MINERvA's at three places (0.07, 0.33 and 0.47 against 0.075, 0.325 and 0.475 GeV/c), and moving it would be new work. The caption says this, and points to the figure that shows the result with its uncertainty on our own edges. It says nothing about whether that covariance should change.
- **The five-observable result leads** (section 6). The other three are comparisons.
- The caption says that the four results share data, and three of them also share simulation, so their differences are not independent and none is a significance.

## 7. What may be said

- The uncertainties of these views are the five-observable result's, summed. Their coverage has not been tested at these binnings. The sixteen-cell test was made at 135 MeV, has not been made at 139.57 MeV, and does not carry over to other binnings.
  Search: coverage near projection, projected, summed, 205 bins, M205 or M224; 139, 139.57 or DEF 139 near coverage, pseudo-experiment or LL5D @ 2ed40309a0de630fe9288f113b01d783c0cf239f
- The starting-shape term's control was judged on the 27 base cells, not here.
- The band factors behind the inflation come from pseudo-experiments run on the 135 MeV version of this analysis. We expect the effect of the pion mass on them to largely cancel, and have not measured it.
  Search: phi, V_F or fluctuation_block near 139 @ 2ed40309a0de630fe9288f113b01d783c0cf239f

## 8. Order

1. This text is bound and on main.
2. The code passes control 6, its tests and one outside read. Control 6's three version-1 files are copied to our own disk first, under their own GO, if they are not there already. The author of the code is not the author of this text.
3. The inputs are copied to our own disk under their own GO and window: the version-2 classes' union histograms, and section 3's extra inputs. Three of those are the central member's weight file, kinematics table and union histogram, pinned above. The sums run here, not at NERSC.
4. The director's line "V2-PROJ FIRST NUMBER GO".
5. Controls 1–5 and 7, committed before section 5 or 6 is computed.
6. Section 6, then sections 5 and 6a, each run once. The full output is committed whatever it shows.
