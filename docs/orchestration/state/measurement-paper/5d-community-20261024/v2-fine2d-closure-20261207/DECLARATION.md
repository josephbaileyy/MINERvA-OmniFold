# DECLARATION V2-F2D: closure and coverage of the five-observable result on a list of binnings of its fine grid (DRAFT rev 16, 2026-12-08)

**By** the five-observable lane (tier3-design), on the director's word under item 4 of
[`DECISION-20261207b-joseph-one-measurement-per-event-ensemble.md`](../../../../DECISION-20261207b-joseph-one-measurement-per-event-ensemble.md),
which replaces item 4 of
[`DECISION-20261207-joseph-fine-grid-replica-release-scope.md`](../../../../DECISION-20261207-joseph-fine-grid-replica-release-scope.md)
(that file's study at `:46-49`; its limits at `:51-57`, which this draft keeps). For the director's binding.

**Status.** This is the first version-2 study. Joseph asked how long it would take and is willing to start. He may
still stop it.

**Scope: the base test, at the 135 MeV available-energy definition of every saved product.** DECISION-20261207c
also orders four things that this declaration does not cover:
- production at 139.57 MeV as well (O1, `:15-21`);
- the two stabilised-estimator fixes, tested in parallel (O2, `:22-24`);
- an ADDED toy family that draws every covariance block (O3, `:25-26`);
- the rerun of the injection closures (row A6, `:61`).

Each needs its own declaration, or a revision of this one, bound before its numbers are read. The same-seed rules and
the support pin below apply to the saved 135 MeV products only.

**Joseph's decisions of 2026-12-07 (relayed by the director at 21:06Z, recorded as items 2 to 4 of DECISION-20261207b),
which this revision takes as fixed:**
- 2,000 statistical replicas, to be confirmed after the pilot;
- every pseudo-experiment rerun, with the estimator's grid unchanged and an extra histogram on a union grid that
  holds both pT edge sets, so closure and coverage are declared on MINERvA's edges too;
- like-for-like replicas at each held-out tune;
- no per-event weights stored for pseudo-experiments.
The rerun's interface is ibu-chi's ENSEMBLE-DECLARATION.md (PR #1842, revision 4.2 at `94564ffe`, which answers
its five reads and states this lane's lateral-transfer ruling and LL5D's lateral sign). §3.4 lists, by section, the provisions this declaration imports from it.
The binding names the bound revision's sha.

**Revisions.** Rev 1 (c09e883f) was read by codex-school (gpt-6.2-sol). The verdict was REVISE, with 3 BLOCKER, 7
MAJOR and 2 MINOR findings. Rev 2 makes every fix (§11). Rev 3 takes the director's new scope of 2026-12-07 and
Joseph's decisions. Rev 3 (e628c4c9) was read by codex-school: REVISE, with 4 BLOCKER, 5 MAJOR and one MINOR group.
Rev 4 makes every fix (§11). Rev 4 (538581b7) was read by codex-school: REVISE, with 3 BLOCKER, 6 MAJOR and 2
MINOR findings. Rev 5 makes every fix (§11). Rev 5 (2808da74) was read by agy (gemini-4-hydrogen-xhigh), since both
codex accounts were at their limits: REVISE, with 3 BLOCKER, 3 MAJOR and one MINOR group. Rev 6 makes every fix (§11).
Rev 6 (9a346161) was read by codex-school after agy and Grok hit their limits: REVISE, with 3 BLOCKER, 4 MAJOR and one
MINOR group. Rev 7 makes every fix (§11), and adds the director's nine two-dimensional projections (§2.4). Rev 7
(804b4d37) was read by codex-school2: REVISE, with 3 BLOCKER, 3 MAJOR and 2 MINOR findings. Rev 8 makes every fix
(§11). Rev 8 (868ddcc2) was read by codex-school2: REVISE, with 2 BLOCKER, 5 MAJOR and 1 MINOR finding. Rev 9 makes
every fix (§11), under the director's rulings of 2026-12-08 on the receipt schema and the per-run field list. Rev 9
(ea925f30) was read by codex-school2: REVISE, with 1 BLOCKER, 5 MAJOR and 2 MINOR findings. Rev 10 makes every fix
(§11), and cites ENSEMBLE revision 4.1. Rev 10 (73a26144) was read by codex-school2: REVISE, with 1 BLOCKER, 5 MAJOR
and 1 MINOR findings, all in this declaration's scope. Rev 11 makes every fix (§11). Rev 11 (034ac4f7) was read by
codex-school2: REVISE, with 1 BLOCKER, 3 MAJOR and 1 MINOR findings, and 2 of rev 10's findings FIXED. Rev 12 makes
every fix (§11). Rev 12 (1344a19e) was read by codex-school2: REVISE, with no BLOCKER, 3 MAJOR and 3 MINOR findings,
and 2 of rev 11's findings FIXED. Rev 13 makes every fix and cites ENSEMBLE revision 4.2 (§11). Rev 13 (0432c319)
was read by codex-school2: REVISE, with 2 MAJOR and 3 MINOR findings, and 3 of rev 12's findings FIXED. Rev 14
makes every fix (§11). Rev 14 (760f3339) was read by codex-school2: REVISE, with 1 BLOCKER, 1 MAJOR and 4 MINOR
findings, and 1 of rev 13's findings FIXED. Rev 15 makes every fix (§11). Rev 15 (1ff56327) was read by
codex-school2: REVISE, with no BLOCKER, 3 MAJOR and 2 MINOR findings. Under the director's review cap of 2026-12-08
that was the last full read: rev 16 makes every fix in one commit, listed in `DISPOSITIONS-rev15-read.md` beside this
file, with no re-read (§11).

**MEASURES:** nothing.
- No NERSC contact was made for this draft.
- Nothing was staged.
- No pseudo-experiment file was opened or summarized.
- None of the 296 release files in the repository was opened. No projected value was computed.
- Only three things were computed: the cell map's corner (§2.2, from `h2_definition.json`), the role table (§3, from
  the release manifest's text), and the arithmetic of the thresholds (§4).

**CANNOT AUTHORIZE:**
- any connect, staging or run. Each needs its own package, the director's binding and a GO (§7).
- any sentence in the note, the paper or the deposit README. That includes a sentence saying such a test is under
  way (the decision, `:51-57`).
- the wording "passes closure" or "validated" for any result.
- a change to the reported 16-cell covariance, the estimator or any reported number.

**CITABLE FOR:**
- what will be tested, on which files, by which statistics and rules, all fixed before any number is read;
- the rank statement and the two branches of §4.3;
- the searches of §9.

**NOT CITABLE FOR:**
- any closure or coverage result at any binning: none exists;
- any statement that the fine-binned projection has an uncertainty.

## 0. Summary

- **What is tested.** The five-observable result is summed into the bins of each binning on a declared list (§2.4).
  Every binning on the list is a union of bins of the fine grid or of the union grid (§1).
- **Every pseudo-experiment is rerun** with the same seeds, by the ensemble wrappers (§3.4). Every rerun of a saved
  file, a measurement product included, must reproduce the saved file's arrays bitwise (control 9; ENSEMBLE §5,
  C-BIND / C-RERUN). That is a gate whose outcome is not known now. Single precision applies only to the
  measurement's per-event weight columns, which no statistic here reads (§3.4). Each rerun adds a histogram on the
  union grid.
  The graded files are the reruns.
- **The list has 17 binnings:**
  - the 16 reported cells;
  - the fine muon grid on this analysis's pT edges: 14 bins of pT by 16 bins of p∥, so 224 cells;
  - the fine muon grid on MINERvA's published pT edges, also 224 cells, from the union grid;
  - the five one-dimensional projections, onto pT, p∥, E_avail, q3 and W;
  - the nine two-dimensional projections that hold at least one hadronic observable (E_avail, q3, W), the joint
    (E_avail, W) first (row A6 of DECISION-20261207c, by the director's rule of 2026-12-08).
  - Joseph may add or remove a binning before binding (§2.4).
- **Two questions are asked at each binning.**
  - Closure: is the unfolding's mean fractional error, E[(X − T) / T], zero in each bin, at the stated resolution?
  - Coverage: does the one-standard-deviation band contain the truth as often as the fitted additive model of the
    systematics predicts for the delivered covariance (§4.4)?
- **Which bins.** Only bins that pass the analysis's support rule are tested (§2.3). The rule is computed from the
  simulation alone. It is computed before any pseudo-experiment array is decoded.
- **Which pseudo-experiments.**
  - At calibration truths, 220 pseudo-experiments of F0 (the re-grade of the calibration fake data on the 16 cells,
    `FD-F0-DECLARATION.md`) are used. They test closure only.
  - At the two held-out truths, the 1,200 toys of LL5D (the like-for-like coverage test at two held-out tunes,
    `LL5D-DECLARATION.md`) are used. They test closure and coverage.
  - 8,323 of the 8,545 F0 files enter no test (§3.2).
- **The rank question has two branches** (§4.3). Both are fixed here, before any number is read.
  - Branch 50 uses the 50 statistical replicas that exist now.
  - Branch N uses N = 2,000 replicas from the new measurement, with 2,000 statistical replicas also at each
    held-out tune.
  - In each branch, a joint coverage statistic is computed only where its conditioning rule holds. With 50 replicas
    it holds at no binning above 18 bins, so at a fine muon grid only if fewer than 19 of its cells pass support.
- **Outcomes.** Each test family ends PASS, FAIL or INCONCLUSIVE by rules fixed here (§4.6). A FAIL is reported as a
  FAIL. A per-bin closure PASS means no bias was detected at the stated resolution. A joint closure PASS means only
  that Hotelling's test did not reject; it has no stated resolution. A coverage PASS means no under-coverage was
  detected against the fitted additive-model reference. None is a bound.
- **Cost.** This study's own connects stage about 2.1 GB from tape and fetch the reruns' outputs. The reruns' node
  hours belong to the wrapper packages (§8). On the laptop, the matrices and references take one to three hours per
  binning, tune, reading and branch, and grading about two hours per branch (§8). My estimate for the study, without the wrappers, is 3.5 to 5 million
  tokens.

## 1. Terms

| term | meaning here |
|---|---|
| fine grid | the 65,856-bin grid on which every unfold was saved: pT 14 × p∥ 16 × E_avail 7 × q3 7 × W 6 bins (`nd-unfolding/s5p_stage1_inspect.py:37-43`) |
| binning | a partition of Ω into bins, each a union of whole fine bins. The declared list is in §2.4 |
| bin | one element of a binning. B names a binning and K_B the number of its bins that pass support |
| muon cell | one (pT, p∥) bin of the fine grid. There are 224 |
| S1 | the assembly of configuration (e)'s 5D covariance on the 16 reported cells (`S1-REPORT.md`); its file `s1_assembly.npz` holds the central value F, the blocks and C_model_frac (§3.3) |
| F0 | the re-grade of the calibration fake-data products on the 16 cells (`FD-F0-DECLARATION.md`) |
| LL5D | the like-for-like 5D coverage test at the held-out tunes G18 and AR23 (`LL5D-DECLARATION.md`), whose toys and null roles this study regrades. Its base reading `minus2` leaves out the GEANT_Neutron and GEANT_Proton bands; its reading `all` restores those two |
| configuration (e) | the analysis's estimator R (`FD-PLAN.md:132-133`): OmniFold with LightGBM classifiers of 100 trees with at most 8 leaves (`s5n_pseudo.py:60`), 5 iterations, estimator seed 42, deterministic all-row binning, and a negative-weight-refined background whose refinement classifier has 400 trees with at most 31 leaves, at seed + 3. `s1_assemble.py:194-208` checks, in a product's meta, the configuration tag, the iterations, the seed and both classifiers' recorded parameters; the deterministic all-row binning is `FD-PLAN.md:132-133`'s. S1 assembled its covariance on the 16 cells (`S1-REPORT.md:1`) |
| Ω | the reported domain of the 16-cell result: the 63,168 fine bins that the cell map assigns to a cell (`nd-unfolding/s1_assemble.py:103-116`) |
| union grid | the fine grid with its pT axis split at both edge sets: 17 pT bins × 16 p∥ × 7 E_avail × 7 q3 × 6 W = 79,968 bins. Its pT edges are 0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5 GeV. Each rerun writes it as `union_xsec` (and `union_xtrue`), a density like `xsec_flat` (§3.4) |
| Ω_u | Ω on the union grid: the union bins outside the four unreported boxes. Since 0.7 GeV is an edge of both sets, Ω_u is exactly the union bins with pT < 0.7, q3 ≥ 2.0 and W < 1.8 removed: 79,968 − 11 × 16 × 7 × 1 × 3 = 76,272 bins **(arithmetic)** |
| rerun | a pseudo-experiment or replica made again with its recorded arguments and seeds, by an ensemble wrapper around the unchanged writer (§3.4) |
| projection | a bin's value: the sum, over the fine (or union) bins of that bin inside Ω (or Ω_u), of each bin's content `x_f × vol_f` |
| statistical replica | an unfold refit on a resampled input: set A resamples the observed events, the simulation and the background template, and jitters coordinates (`nd-unfolding/s5n_pseudo.py:207-219`, `s5p_numerics.py:79-87`). Their spread gives C_stat. N is their number |
| branch | the replica count a coverage family is built with: branch 50 (the present replicas) or branch N (§4.3) |
| POT | protons on target, the data exposure. Simulated weights are scaled to the data's POT |
| simulation halves | the simulation split in two by event. Some pseudo-experiments unfold with half A at double weight and draw pseudo-data from half B (`FD-PLAN.md:137-138`) |
| universe | one simulation with one systematic parameter shifted to one sampled value. A band is the set of universes of one systematic |
| lateral band | a systematic given as two shifted unfolds of the data (−1σ and +1σ), not as sampled universes |
| pseudo-experiment (PE), toy | an unfold of pseudo-data drawn from a known truth. Its file holds the unfolded result (`xsec_flat`) and the truth (`xtrue_flat`), both on the fine grid |
| calibration truth | a truth built from the analysis's own simulation, or from the generators that define its model spread |
| held-out truth | G18_10a_02_11b or AR23_20i_00_000. These are two GENIE v3 tunes held out of the analysis (`FD-1B-DECLARATION.md:38-39`) |
| data band | at a bin m, σ_m: the square root of the diagonal entry of the data covariance at that binning, built by the release recipe with the new measurement's replicas (§4.5). It is internal, not a reported uncertainty |
| tune band | at a bin m and a held-out tune T, σ_T,m: the same from C_T, the covariance rebuilt at T (§4.4) |
| family | one set of tests that ends in one verdict (§4.6) |

## 2. The binning

### 2.1 The muon cells and the published grid

- The muon cells are the fine grid's pT and p∥ bins, unchanged.
  - pT edges (GeV): 0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5.
  - p∥ edges (GeV): 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0.
- **Three pT edges differ from MINERvA's published two-dimensional grid**
  (`docs/orchestration/state/ibu-chi2-20261123/edges/README.md:1-10`).
  - The first is 0.07 GeV here and 0.075 GeV published.
  - The second is 0.33 GeV here and 0.325 GeV published.
  - The third is 0.47 GeV here and 0.475 GeV published.
- The p∥ edges are the same.
- So the six pT bins on either side of those three edges are not the published bins. They hold 96 muon cells.
- **The published bins are tested too, through the union grid** (§2.4, binning M224-pub). Each published pT bin is a
  sum of whole union pT bins. So is each of this analysis's pT bins.
- The pT projection uses this analysis's edges only.
- No fine bin is merged, split or re-edged. Every binning on the list is a sum of whole fine bins or whole union bins.

### 2.2 The projection is restricted to Ω

- The 16-cell result is defined on Ω only.
- Four of the 32 coarse boxes are unreported: boxes 2, 6, 10 and 14 (`nd-unfolding/pv-ladder/readouts/h2_definition.json`,
  key `unreported_boxes`).
- Together they are the fine bins with pT < 0.7 GeV, q3 ≥ 2.0 GeV and W < 1.8 GeV. There are 2,688 of them.
- So each of the 128 muon cells with pT < 0.7 GeV loses 21 of its 294 fine bins (7 E_avail × 1 q3 × 3 W). No muon
  cell lies wholly outside Ω.
- In the one-dimensional projections the same 2,688 fine bins are left out. They fall in the pT bins below 0.7 GeV,
  in the q3 bin above 2.0 GeV and in the three W bins below 1.8 GeV. No bin of any projection lies wholly outside Ω.
  A left-out fine bin meets all three conditions, and every projection bin also holds fine bins that fail one.
  - This was computed from `h2_definition.json` (sha256 `b6790761…`) with `s1_assemble.fine_map`'s construction. The
    map's sha256 matched `930326a3…`.
- **Every binning sums only the fine bins inside Ω.** At the muon cells it is the reported result summed over its
  hadronic observables. It is not a muon-only cross section over the whole hadronic phase space. A one-dimensional
  projection is likewise the reported result summed over the other four observables, inside Ω.
- The 2D result has a different hadronic domain. No comparison with it is part of this test.

### 2.3 The support rule, and where the support numbers come from

- **The rule** is the one every reported partition passed. A cell is kept only if two sums at the data POT are both
  at least 1000 (`nd-unfolding/s5p_stage1_inspect.py:49`, applied at `:269-276`):
  - the expected reconstructed signal: the reco weights `w_reco` of reco-passing signal events whose
    reconstructed coordinates fall in the cell;
  - the truth-selected weight: the truth weights `w_truth` of truth-passing events whose true coordinates fall in the
    cell.
- The first sum selects on reconstructed coordinates. It can include events whose true coordinates lie outside the
  cell or outside Ω.
- The rule was applied to cells, never to single fine bins. Here it is applied to every bin of every binning on the
  list, each restricted to Ω as in §2.2. A bin of one binning is tested or excluded on its own sums. That does not
  depend on its fate in another binning.
- **The searches found no record of support sums per muon cell** (§9, search 3).
  - V-HALF-R declared a (pT, p∥) candidate on fine cells, its candidate C6. Only its w_truth precondition ran
    (`docs/orchestration/state/2d-closeout/valid-region-20261107/v-half-r/code/receipts/wtruth-20261111/README.md`).
    That precondition computed no per-cell support sum.
  - The printed 2D result reports 205 of these 224 cells (`docs/analysis-note/sec3_strategy.tex:59`). That selection
    is the 2D analysis's own and is not used here.
- **Where they will come from.** The two sums are computed per bin of each binning from the 5D simulation file
  `of_inputs_5d.npz`.
  - Its sha256 is `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f`, and it has 1,548,438,020 B.
  - It is on tape in the `shared_inputs` group of `mnv-at-risk-20261111`, which is tar-verified
    (`fd/retention-20261110/hpss-20261111/README.md:65`, `:76`).
  - The sums are the two calls `s5p_stage1_inspect.sums(cmap, n, fr, w_reco, pass_reco)` and
    `sums(cmap, n, ft, w_truth, pass_truth)`. This is the signal-only form that
    `nd-unfolding/pv-ladder/h2_definition.py:77-87` uses. It needs no background file.
  - **For the fine-grid binnings,** fr and ft are `s5p_stage1_inspect.fine_index` of the `MCreco` and `MCgen`
    coordinates. Each binning's map sends each fine bin inside Ω to its bin and every other fine bin to −1. One pair of
    calls per binning.
  - **For M224-pub, and any binning added on the union grid,** fr and ft are union-grid indices of the same `MCreco`
    and `MCgen` coordinates, converted to float64 as `s5p_stage1_inspect` does (`:256`). They come from an indexer that takes the edge arrays as parameters and keeps
    `fine_index`'s rules (`s5p_stage1_inspect.py:64-74`): C order over (pT, p∥, E_avail, q3, W), −1 for a value
    outside any axis's range, and the last edge of each axis closed. The map sends each union bin inside Ω_u to its
    bin and every other union bin to −1. `sums` addresses that map with those indices
    (`:114-118`), so map and indices are on the same grid.
  - A control comes first: the indexer with the fine edges must equal `fine_index` row by row, on every row.
- **A reproduction control comes first.** The same two calls with the unmasked coarse-box map must reproduce
  `expected_reco_signal` and `truth_selected` for all 32 boxes. The reference is the committed
  `docs/orchestration/state/s5p/stage1/stage1_inspect.json`. `h2_definition.json:21-26` records a zero discrepancy
  for this same reproduction. Here the tolerance is a relative 1e-12. Otherwise STOP.
- **Bins that fail the rule** are excluded from every statistic of their binning. They are listed by binning and bin
  index, with their two sums. They are not merged with neighbours, because a merge would change the binning under
  test. This holds for the 16 cells too.
- **The tested sets are fixed before any pseudo-experiment array is decoded.** (A file may be read as bytes before
  then, for its sha256 only, §6.) The support receipt is committed first.
  For each binning it lists the K_B tested bins and every bin's pair of sums. Each K_B is not known now.
- **The family list is fixed with them.** Which joint families exist depends only on K_B, n and N (§4.2, §4.3). So
  the tool writes both ledgers, closure's (from K_B and n) and coverage's (from K_B and N), with the union bound of
  §4.6, into the same receipt. Whether an existing
  family's statistic is computed also depends on its matrix gates, applied later (§4.6's sequence).

### 2.4 The list of binnings

The director set the first eight binnings on 2026-12-07 and added the nine two-dimensional projections on
2026-12-08. Each binning is a union of fine bins or of union bins. The fine edges are
`nd-unfolding/s5p_stage1_inspect.py:38-44`. M224-pub is on the union grid. Every other row is on the fine grid.

| B | binning | bins before support | bins from |
|---|---|---:|---|
| C16 | the 16 reported cells | 16 | the cell map of `h2_definition.json` (fine map `930326a3…`), as `s1_assemble.fine_map` builds it |
| M224 | the fine muon grid, this analysis's pT edges | 224 | the (pT, p∥) index of each fine bin |
| M224-pub | the fine muon grid, MINERvA's published pT edges (0, 0.075, 0.15, 0.25, 0.325, 0.4, 0.475, 0.55, then as ours); union grid | 224 | the union grid: each published pT bin is one or two union pT bins; summed inside Ω_u |
| P-pT | the pT projection | 14 | the pT index |
| P-p∥ | the p∥ projection | 16 | the p∥ index |
| P-Eav | the E_avail projection: edges 0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100 GeV | 7 | the E_avail index |
| P-q3 | the q3 projection: edges 0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100 GeV | 7 | the q3 index |
| P-W | the W projection: edges 0, 1.1, 1.4, 1.8, 2.2, 3.0, 100 GeV | 6 | the W index |
| J-Eav-W | the joint (E_avail, W) projection | 42 | the (E_avail, W) index |
| J-Eav-q3 | (E_avail, q3) | 49 | the (E_avail, q3) index |
| J-q3-W | (q3, W) | 42 | the (q3, W) index |
| J-pT-Eav | (pT, E_avail) | 98 | the (pT, E_avail) index |
| J-pT-q3 | (pT, q3) | 98 | the (pT, q3) index |
| J-pT-W | (pT, W) | 84 | the (pT, W) index |
| J-pz-Eav | (p∥, E_avail) | 112 | the (p∥, E_avail) index |
| J-pz-q3 | (p∥, q3) | 112 | the (p∥, q3) index |
| J-pz-W | (p∥, W) | 96 | the (p∥, W) index |

- **The two-dimensional projections** follow the director's rule for row A6, given in the director's message to this
  lane of 2026-12-08: every pair of the five observables that holds at least one hadronic observable, each on the
  fine grid's own edges, the joint (E_avail, W) first. DECISION-20261207c `:61` approves the projections. It does not
  record the pair rule, the order or the 1 node-h line, which are the director's message's.
  - The hadronic observables are E_avail, q3 and W, the three this declaration sums over at the muon cells (§2.2).
    So the nine pairs are all ten pairs but the muon-only (pT, p∥), which is M224.
  - Each is a union of whole fine bins inside Ω. No two-dimensional bin lies wholly outside Ω, because Ω's corner
    (pT < 0.7, q3 ≥ 2.0, W < 1.8) cuts three observables and each pair fixes at most two.
  - **Cost: no node-hours.** A projection sums arrays that are graded anyway, on the laptop. The figure of about
    0.024 node-h in DECISION-20261207c `:61` is the limitations table's unit for one noise-free closure unfold
    (`limitations-one-measurement-20261207/LIMITATIONS-TABLE.md:113`), the injection reruns of row A6, not a
    projection. Those reruns are outside this declaration (Scope). The director's rule keeps every pair unless the
    cost exceeds 1 node-h, so all nine are kept.
  - The table's order is the binning index i of §4.3's seeds: 0 to L − 1 down the final table at binding. The support
    receipt records each binning's index beside its name.
- L is the number of binnings on the list at binding. It is 17 now.
- **Joseph may add or remove a binning before binding.** The final list must hold at least one binning. An added
  binning must be a union of whole fine bins inside Ω, or of whole union bins inside Ω_u, with at most 224 bins
  before support, its grid marked and its map given in the declaration. The cap keeps every count statement of §4
  true (toy joint closure needs K ≤ 270, branch-N joint coverage K ≤ 1,968). Every rule of §4 then applies to it
  unchanged: its K gates (§4.2, §4.3), its seed index (its row in the final table), and, on the union grid, every
  M224-pub rule (U on the side files, the union sources of F, X̂_T and the endpoints in §4.3's table, the optional
  blocks' omissions and the NuWro lines at the fine-grid binnings only). Controls 4, 5 and 7 use the full 16-cell
  map whether or not C16 stays on the list. The per-family level of §4.6 is 0.01 / L, so it changes with L by that rule
  alone. The numerical examples of §4 and the family ledger of §4.6 are regenerated for the final list before
  binding.
- After binding the list is fixed. A change then needs a revised declaration, bound before any number is read.
- **The 16 cells are already on record.** F0 graded closure there at the calibration truths, and LL5D graded
  coverage there at the held-out truths. This study's 16-cell families use different statistics and levels. They do
  not replace those records. A disagreement is reported as it stands.
- The binnings overlap: each is a different sum of the same files. So their verdicts are strongly dependent.
- M224 and M224-pub share 128 cells exactly: those whose pT bin has no differing edge. Only the 96 cells next to the
  three differing edges differ.

## 3. The inputs

**The graded files are the reruns (§3.4).** Each rerun is made from one saved file, and must reproduce that file's
arrays bitwise (control 9). So the saved files below fix which pseudo-experiments enter, with their truths and seeds. They are
also the references of the same-seed control (§6, control 9).

Every saved input is a row of the release manifest,
[`release-finegrid-20261207/RELEASE-MANIFEST.tsv`](../release-finegrid-20261207/RELEASE-MANIFEST.tsv), or one of the
non-release inputs of §3.3.
- [`INPUTS.tsv`](INPUTS.tsv) gives each of the 10,580 manifest rows its role. Each row carries its manifest line,
  file name, sha256, bytes, location and verification.
- [`make_inputs.py`](make_inputs.py) writes it from the manifest's text alone. It stops unless the role counts below
  hold. `python3 -I make_inputs.py --check` re-derives it.
- Every staged file is hashed against its sha256 when it is staged, and again when the tool opens it.

### 3.1 The roles

| role | files | bytes | what they are | which test |
|---|---:|---:|---|---|
| CAL-CLOSURE | 220 | 40,489,025 | F0 rows 1, 2 and 4: s5e nominal (40), W1, W2, W3 and q3 (20 each); Stage 0c GiBUU (20); A7 `f4` at five truths (16 each) | per-cell closure at calibration truths (§4.1), and joint closure where §4.2's rule holds |
| CAL-DESCRIPTIVE | 2 | 376,987 | F0 row 3: the noise-free NuWro closure and its Tune v1 floor, taken from their F0 rows | printed only (§4.7) |
| HELDOUT-TOY | 1,200 | 421,937,891 | LL5D toys: 300 per reading per held-out tune | closure (§4.1, §4.2) and coverage (§4.4) at held-out truths |
| HELDOUT-NULL | 454 | 76,233,291 | LL5D null roles. Per tune: 226 unfolds that build C_T, and one seed-45 control unfold | C_T at each binning (§4.4) |
| BAND | 254 | 24,624,773 | central (1), C_stat (50), universes (175), laterals (10), C_resp species unfolds (8), C_PL,5D period unfolds and truths (6), the four C_model unfolds (4) | the data band (§4.5), and C_model and the carried laterals inside C_T |
| NOT-USED | 8,450 | 1,552,984,302 | A7 calibration (7,176) and power (1,147); LL5D extras (8); C_seed (80); C_resp cross-talk, zero shift and built matrix (4); C_PL,5D ALL and period bootstrap replicas (32); the model-spread copies of the two closure files, and the built C_model matrix (3) | none (§3.2) |

Of the used files, 1,917 are on tape, with 543,245,218 B.

### 3.2 The truths, and which sets are calibration and which held out

**Calibration truths** (F0's table, `FD-F0-DECLARATION.md:279-288`; FD-PLAN's table, `FD-PLAN.md:140-148`):

| set | n | truth | pseudo-data |
|---|---:|---|---|
| s5e nominal | 40 | the simulation's own truth (MnvTune v1) | Poisson, with background and the refinement; no nuisance draws; half A unfolds, half B makes the pseudo-data |
| s5e W1 | 20 | a NuWro/GENIE reweighting in E_avail | as above |
| s5e W2 | 20 | a GENIE MEC/CV reweighting in (E_avail, W) | as above |
| s5e W3 | 20 | a NuWro/GENIE reweighting in (pT, p∥, E_avail) | as above |
| s5e q3 | 20 | a synthetic q3 tilt within (E_avail, W), amplitude 0.3 | as above |
| Stage 0c GiBUU | 20 | a GiBUU/GENIE shape in E_avail | as above |
| A7 `f4` × 5 | 16 each | MnvTune v1; GENIE 2.12.10 CV; GENIE MEC; NuWro 21.09; GiBUU 2019. Each is a hybrid: the generator's fine-grid shape and rate on the 109 supported J cells, and MnvTune v1 elsewhere | expectation mode: no Poisson and no nuisance draws; 16 half splits per truth |
| NuWro closure, floor | 1 each | the full-5D NuWro/GENIE-CV shape; the Tune v1 truth | noise-free and signal-only, with all of the MC |

**Held-out truths** (`LL5D-DECLARATION.md`, §1 and §3):

| set | n | truth | pseudo-data |
|---|---:|---|---|
| G18, reading `minus2` | 300 | each toy's own truth: a nature drawn about G18 under the systematic model, without GEANT_Neutron and GEANT_Proton | Poisson on the nature's arrays (`LL5D-DECLARATION.md:240-248`). The unfold uses the full nominal simulation. Its MC and background-template weights are resampled Poisson(1) per toy (`nd-unfolding/fd_1b_mc.py:332-338`, `fd_1b_toys.py:302-307`) |
| G18, reading `all` | 300 | the same, with the GEANT_Neutron and GEANT_Proton bands restored | as above |
| AR23, `minus2` and `all` | 300 each | the same at AR23 | as above |

- Each toy's `xtrue_flat` is its own nature's truth (`nd-unfolding/ll5d_b.py`, the `toy` role of `run_item`). So a toy's
  error is taken against the truth it was drawn from.
- The two readings share their seeds and draw streams, so they are correlated (`LL5D-DECLARATION.md:89-94`).
- `minus2` is the primary reading, as in LL5D. `all` is graded beside it.
- The two tunes are held out of the analysis, but they share model ingredients with it and with each other
  (`LL5D-DECLARATION.md:137-148`).

**Why the A7 calibration and power sets are not used** (8,323 files).
- They carry nuisance draws on the pseudo-data source: one flux universe, every interaction band at one universe, and
  four detector bands at ±1. The truth is held fixed against those draws (`nd-unfolding/s5p_nullexp.py:11-30`).
- So their mean residual against the saved truth is the estimator's bias plus an offset from the draws. FD-PLAN
  infers an offset of several percent in the unweighted ensemble, which is not estimator bias (`FD-PLAN.md:243-252`).
  That inference concerns the unweighted ensemble as a whole, not any muon cell.
- F0 used the calibration sets only for an offset control (`FD-PLAN.md:146`, last column). That control failed at the
  16 cells, so F0 left the six power alternatives descriptive and ungraded (`FD-F0-REPORT.md:36-40`, `:144-151`).
- A closure test on these sets would grade the offset. A coverage test on them would compare them with a covariance
  not rebuilt at their truth. LL5D's precheck showed that this is an unlike comparison (`LL5D-DECLARATION.md`, §2).
- **So the premise in the director's brief of 2026-12-07 does not hold for closure.** The brief said each calibration
  truth has over 1,300 pseudo-experiments for at most 224 cells. Those pseudo-experiments carry the nuisance draws
  above. The nuisance-free calibration sets have at most 40 pseudo-experiments, fewer than the cells.
- These files could still measure the A7 nuisance scatter, the offsets and the response to the six alternatives. That
  would need its own declared design (§10, item 1).

**Other files not used.**
- LL5D extras (8): clipped-mean and procedure-control unfolds, internal checks of the LL5D machinery.
- C_seed (80): bitwise equal to the seed-42 files, so the seed block is zero (`S1-REPORT.md:34`).
- The C_resp cross-talk unfolds are built but not summed, and the zero-shift unfold enters only a descriptive ratio
  (`nd-unfolding/build_cresp.py:10-16`, `:181-187`).
- The C_PL,5D ALL unfold and truth, and the 30 period bootstrap replicas, are not in P_rel
  (`nd-unfolding/fd_ct_periods.py:328-340`, `:411-426`).
- The two 16-cell built matrices (`cresp.npz`, `cmodel_5d.npz`) are not needed. Every binning's blocks are built from
  their unfolds, the 16 cells' included (control 4).
- The model-spread copies of the two closure files have the same sha256 as their F0 rows. The F0 rows are the ones
  used.

### 3.3 Inputs that are not release files

| input | pin | use |
|---|---|---|
| `of_inputs_5d.npz` | `07fccc1a…`, 1,548,438,020 B, on tape (§2.3) | the support sums |
| `nd-unfolding/pv-ladder/readouts/h2_definition.json` | `b6790761…`; fine map `930326a3…` | Ω and the 16-cell map |
| `docs/orchestration/state/s5p/stage1/stage1_inspect.json` | as committed | the support reproduction (§2.3) |
| the flux constraint weights, `sorted_NuEConstraint_FHC_RHC_IMD.txt` | `e38ad7d2…` (`s1_assemble.py:46`) | the flux block, at the data and at T |
| the MINOS lateral factors, `minos_rescaled.npz` | `8912376e…` (`s1_assemble.py:45`) | the MINOS lateral endpoints, per fine pT bin, before projection |
| S1's assembly, `s1_assembly.npz` | `db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4`, 119,273 B (`S1-REPORT.md:210-214`; checked by `fd_1b_score.load_s1`, `fd_1b_score.py:58`, `:127-137`); the staged copy in `fd-1b-inv-20261101/i0/in` (`FD-1B-MODED-DECLARATION.md:330`), which `ll5d_b.setup` reads as `<staged>/s1/s1_assembly.npz` (`ll5d_b.py:484-485`); the exact path, `/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz`, and its size are recorded in `fd/receipts-1b/staged/stage1/connect34/stat-before.txt:928` (§7.1) | control 5's F (`s1["f"]`), lateral blocks and C_model_frac, on both sides; S1's lateral blocks for control 5's endpoint check |
| `nd-unfolding/pv-ladder/readouts/cmodel_5d.json` | as committed | control 5's C_model_frac: the first matrix `mc.cmodel_parts(s1_assembly.npz, cmodel_5d.json)` returns, read from S1 and checked against the JSON's shift vectors to 1e-12 (`fd_1b_mc.py:728-738`; called at `ll5d_b.py:489`) |
| the period exposure shares | `fd/readout/fd_ct_5b_periods.json:67-78`, at full precision | C_PL,5D |
| the reported 16-cell covariance | `fd/with-cpl/data-product/fd_data_product_cpl_C_total_plus_C_resp_plus_C_PL5D.csv`, `76730c5b…` | the data-band reproduction (§6) |
| F0's per-experiment table | `ben-b-20261124/selection-20261124/record/selection/fd_f0b_experiments.npz`, `7384c651…`, the retention pin (`fd/fdbias-v2-20261130/o4/README.md:9-17`) | the 16-cell residual reproduction (§6) |

- The release README lists the cell map, the flux weights, the MINOS factors and the exposure shares
  (`release-finegrid-20261207/README.md:208-216`).
- The staging volume is the 1,917 tape files of §3.1, `of_inputs_5d.npz` and `s1_assembly.npz`. That is 1,919
  files and 2,091,802,511 B **(arithmetic, from INPUTS.tsv and the two pins)**.

### 3.4 The reruns

Joseph's decisions are recorded in DECISION-20261207b (items 2 to 5).

**Dtypes.** Every product (`xsec_flat`, `xtrue_flat`) is written by its unchanged writer in that writer's dtype, and a
rerun of a saved file reproduces it bitwise (ENSEMBLE §5, C-BIND / C-RERUN). The side files are float64 (ENSEMBLE
§3.3). Only the measurement's per-event weight columns take a storage dtype: float32 (ENSEMBLE §3.2;
DECISION-20261207b, item 5), unless the pilot's precision check selects float64 (ENSEMBLE §6). The dtype the pilot
selects is recorded in the post-production receipt manifest, and only the producer's C-F, C-FILE, C-SELF, C-FLOW and
C-KEY (3) use that dtype's bounds from ENSEMBLE §5's precision table. No statistic here reads a weight column.

**The binding order: ibu-chi's ENSEMBLE-DECLARATION.md, then `LL5D-AMENDMENT-A2-STAT2000.md`, then
`LL5D-AMENDMENT-A3-NEWPINS.md`, then this declaration.** This declaration's binding names their shas. It cites
ENSEMBLE at revision 4.2 (`94564ffe`) and takes exactly these provisions from them, by section:
- **from ENSEMBLE:**
  - §0.1, the input set at `DEF` = `135` with its pinned input manifest and `input_manifest_sha256`, and its
    code-set rules by mode, as §0.1 assigns them (lines 87-92 and 117-139 at `94564ffe`). A saved-reference member
    runs the code set its saved file records, and its reproduction is C-BIND / C-RERUN (control 9 (a) or (b)). A
    reference-free member (the tune and data replica ids 51-2,000) runs its class's selected code set, whose passing
    135 validation C-SAMECODE names, with C-INPUT and C-REPEAT. ENSEMBLE §6's pilot repeats run in both modes. This
    declaration adds no repeat obligation for saved-reference production: each such member's own C-BIND against its
    saved file is its reproduction witness;
  - §1, each class's roster, entry point, invocation and declared hook counts, and each wrapper's named truth rows;
  - §2, the input read manifest and the reference pins;
  - §3.1, the rows, keys and union-bin coordinates; §3.2, the weight column; §3.3, the side file's members and meta,
    with `product_identity_sha256`, and the lateral law's union form: C-LAT, this lane's transfer after projection
    with the central unfold at T, and the C-SURR gate at the 16 cells;
  - §5, the precision table's bounds by stored dtype, and the controls C-FRESH, C-BIND / C-RERUN (with relocation
    rule (i) and exclusion rule (ii)), C-DRIFT, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-LINK, C-LAT, C-SURR,
    C-UNION (a) and (b), C-COMPLETE, C-IDX and C-READBACK, and its statement that the per-run list is bound in the
    pre-pilot pin manifest;
  - §6, the pilot's members, controls, production packing and verdict, for its 135 MeV legs only: members 1-9 and
    the reference-free leg's `135` member (`data_b51_j151`). The `139` legs belong to the 139.57 MeV production,
    outside this declaration (Scope);
  - §7 items 5 and 6, the reference-free wrapper's `135` mode and the class verifier, with the requirements §0.1 and
    §5 give them;
  - §8, the lateral re-dump's binding test, under which the endpoint dumps' input digests may differ from the saved
    ones while each endpoint's `xsec_flat` reproduces bitwise;
- **the lateral transfer.** ENSEMBLE revision 4.2 §3.3 states this lane's ruling: the transfer after projection, at
  each graded binning, with g = X̂_T / F and X̂_T the central unfold at T, which is LL5D's bound call
  (`ll5d_b.py:431`, `:613`), and C-SURR as a gate at the 16 cells. Grading uses that law (§4.4). A cell-by-cell
  union-grid transfer, which ENSEMBLE may keep as a labelled diagnostic, enters no graded quantity;
- **the lateral sign is LL5D's, for producer and grader alike.** Every surrogate, the producer's C-SURR included, uses
  ε_b · Δ_b, with Δ_b = endpoint 1 − endpoint 0 and ε_b frozen from S1 (§4.4). That is LL5D's own `rm["deltas"]`,
  whose largest-magnitude entry `remade` makes positive (`ll5d_b.py:445-449`). A vanished band contributes zero.
  ENSEMBLE revision 4.2 §3.3 states the same signed form, ε_b Δ_b^∪, frozen from S1, with a vanished band
  contributing zero and C-SURR's reference called as `ll5d_b.py:613` calls it. (Revision 4.1 had the unsigned
  difference. That differs from LL5D for a non-vanishing band whose pivot entry is negative, and for a vanished band
  whose difference cancels at the 16 cells but not at a finer binning, which LL5D and this declaration zero.
  ibu-chi's ENSEMBLE read 5 found all five current pivots positive.) The values of ε_b are pinned before the pilot
  (§4.4). The `ll5d_b`
  wrapper's receipt for each toy, pilot and production, must record C-SURR computed with the pinned ε_b. That receipt obligation is
  this declaration's (here and §6); ENSEMBLE §5's C-SURR row gives the per-toy comparison, and §3.3 puts the
  verdicts in the run record. Three checks are distinct: C-LAT checks the endpoint-ordered difference, so it sees
  the endpoint order; the outer product ¼ Δ_b Δ_bᵀ is unchanged by a reversal; and the signed checks (control 5 (b)
  and C-SURR) test the sign applied to the surrogate;
- **the C-SURR comparison rule,** one rule for the producer's C-SURR and for controls 5 (c) and (d): for each toy,
  the largest |X̂ − X̂_ref| over the 16 cells is at most τ times the largest |X̂_ref|, where X̂_ref is that toy's
  reference surrogate. τ = 1e-12 to begin with. ENSEMBLE revision 4.2 §3.3 makes that a premise the pilot checks
  (input errors of 9e-13 at C-UNION (a) can compose to about 5e-12), and re-declares the bound before production if
  the pilot measures more. A re-declared τ is recorded by the inputs revision before production and replaces 1e-12
  for producer and grader alike. It is never widened at grading. The operand checks keep their own thresholds:
  control 5 (b)'s signed check and 5 (d)'s term-by-term links, C-UNION (a) and C-LAT at 1e-12;
- **the C-SURR pilot.** C-SURR applies to toys only: ENSEMBLE §6's pilot member 8 and every production toy. The
  central-at-T null role (member 9) supplies an operand and has no draws, so C-SURR does not apply to it. The pilot
  toy's comparison has three prerequisites, each authenticated against its pin before the comparison runs: member
  9's side file (x̂_T^∪); the side file of the measurement's data central value (f^∪); and the side files of the 10
  lateral endpoints (Δ_b^∪). The order is:
  1. ENSEMBLE §6's main pilot (members 1-7) passes;
  2. the data central value and the 10 endpoints are made with their side files, each passing C-BIND and C-UNION
     (a). The endpoints may come from ENSEMBLE §8's binding runs, which §8 (iv) makes the lateral class's C-BIND
     run. The central value comes from a separately fenced capture run of its recorded argv, with its own GO. It
     needs no production array, so nothing beyond step 1 is assumed to release it;
  3. LL5D's pilot part (ENSEMBLE §7 item 8, members 8-9) runs, member 9 before member 8's comparison;
  4. C-SURR runs on member 8 with the pinned ε_b.
  The pre-pilot pin manifest fixes the operands' identities and source rules, the pinned ε_b, the comparison and the
  initial τ = 1e-12. A per-toy discrepancy above 1e-12 at the pilot is a pilot measurement pending the final
  verdict, not yet a FAIL. After the pilot and before production, the inputs revision records the actual operand
  files by sha256 and the final τ: 1e-12, or a re-declared value on the measured basis. Member 8's comparison is then
  evaluated again under the final τ, on the same authenticated captures and saved output. Production of the
  `ll5d_b` toys starts only when that evaluation and every other applicable pilot control PASS. A failed
  prerequisite or a failed final comparison is a STOP. The final τ is pinned for every production toy's receipt and
  for grading. ENSEMBLE §6's reference-free leg separately gates the reference-free production (the tune and data
  replicas 51-2,000);
- **from A2:**
  - §2, the scoped `STAT_REPLICAS` override and a fresh output directory per call, with the argument rule as A3
    amends it;
  - §3, the ids, seeds and streams of the tunes' 2 × 2,000 replicas;
  - §4, its controls on the new ids: roster, meta, exit codes and pilot;
- **from A3:**
  - §1, the staged arguments, and the A3 rerun of id 1 as the reference argv for A2's new ids;
  - §§3-5, the staging and its receipt, the new pins and the new sf1 manifest, and the read-only pre-unfold check
    after the deploy;
  - §6, C-RERUN's one changed field, `pins_sha256`, allowed only after the relocation check passes, with the new
    pin for the new ids.

**A2 §6's seed choice** (keep the coinciding jitter and bootstrap seeds above id 50, or make them disjoint) is decided
in A2's binding, before this declaration binds. This declaration takes whichever A2's binding fixes. If the seeds are
kept, A2 §3's bound on their effect is printed beside branch N's verdicts. If they are made disjoint, A2 §6 item 2
requires matching revisions of A2 and ENSEMBLE, and this declaration cites both.

**Who checks what.**
- **The producer** (each wrapper, and the class verifier of ENSEMBLE §7 item 6) runs every control that needs the
  captured rows, the production inputs or the run itself: C-FRESH with the observed hook counts, C-KEY, C-ROW, C-F,
  C-FILE, C-SELF, C-FLOW, C-IDX, C-READBACK, C-UNION (b), C-LAT, C-LINK on the column; C-BIND / C-RERUN, with
  C-DRIFT (which ENSEMBLE §5 defines as C-BIND / C-RERUN and C-F on the production nodes), for saved-reference
  members; C-INPUT, C-SAMECODE and C-REPEAT for reference-free members (above); and, per class, C-COMPLETE. The grader never sees the captured rows, so it cannot rerun them.
- **The receipt schema is bound in the pre-pilot pin manifest** (the director's ruling of 2026-12-08). This
  declaration states only the obligations below; the field list is the manifest's.
- **The pre-pilot pin manifest,** in the inputs revision before the pilot, pins per writer and role: the frozen
  roster, the configuration, the code set with the wrapper's and `ensemble_common`'s sha256s, the input manifest and
  event-table digests, which producer controls apply to that role, the comparator (below), and the receipt's
  schema. The controls are: for a pilot member, ENSEMBLE §6's list for every member and its extra list for the data
  members; for a production member, the controls of its mode (above), the mode-free C-FRESH, C-UNION (a) and (b),
  C-IDX, C-READBACK and C-LINK, and for a data member C-F, C-FILE, C-SELF, C-FLOW, C-KEY and C-ROW; and for every
  `ll5d_b` toy, pilot and production, the signed C-SURR of this section, with its operands' identities and source
  rules, the pinned ε_b, the comparison and the initial τ (the final τ follows the C-SURR pilot). C-SURR does not
  apply to the central-at-T null role, which has no draws.
- **Each member's receipt** names its roster entry (writer, role, item) and the accepted attempt, and binds what that
  attempt observed: role, item, seeds, configuration, code set, `input_manifest_sha256`, the run record's sha256 and
  its outcome (PASS, no STOP.json), the raw product sha256, `product_identity_sha256`, the side file's sha256, for a
  data member its table digest and column sha256, and each applicable producer control's verdict. For an `ll5d_b`
  member it also binds A2 §4's exit verdict (exit 0, or exit 8 with the products checked and `atime-*.json` kept) and
  A3 §6's relocation verdict. A rejected attempt is not the accepted one; its STOP.json does not veto a later
  accepted attempt, but a STOP.json in the accepted attempt's directory is a STOP, or, for an optional member before
  admission, a named omission of its block (§6's failure rule).
- **Each class verifier's output** covers its whole class, not only the members graded here (ENSEMBLE §1 gives the
  response class 11 unfolds and the period class 34, of which this study grades 8 and 3). It binds the frozen roster's
  digest, the accepted attempt of every member of the class, its C-COMPLETE verdict, and, for its reference-free
  members, the C-REPEAT coverage ENSEMBLE §0.1 requires: a repeat witness for every production node or array task
  that produced an accepted reference-free output, and one per writer. For an optional block's class, this output is
  evidence owned by that block (§6's failure rule). The grader authenticates that output by its pinned sha256 and matches each staged member's
  receipt to that member's entry in it: the same accepted attempt. A staged subset smaller than the class is expected.
  A receipt whose attempt is not the one the class output names does not count. Its member then takes its admission
  rule: a STOP if it is required, a named omission if it is in an optional block (§3.5).
- **Completeness has two scopes.** ENSEMBLE's C-COMPLETE checks each class against that class's whole frozen roster,
  which may hold members this study does not use (the response, period and F0 classes, for example). The grader
  requires the C-COMPLETE PASS of every class that supplies a rerun product of §3.5, and checks that its own required
  subset, §3.5's list, is inside those rosters. A saved-only input (§3.5) comes from no class, and needs none.
- **The post-production receipt manifest,** appended by the inputs revision after production, lists every member's
  receipt and every class verifier's output with their sha256s, and the selected column dtype. It is pinned by
  sha256. The second fetch (§7.1) stages the receipts and run records with the products.
- **The grader** verifies each receipt against both manifests and against the files it holds: each file's sha256
  (control 1); the receipt's roster entry, seeds, configuration, code set and input manifest digest against the
  pre-pilot entry; the staged run record's sha256 equal to the receipt's, and its raw product sha256 equal to the
  staged product's; `product_identity_sha256` recomputed from the product (C-LINK); every applicable producer verdict
  PASS, the A2 and A3 verdicts included; each class's C-COMPLETE PASS, roster digest, accepted-attempt set and
  repeat coverage. Then it runs what its
  own inputs support: control 9's comparisons, control 10, control 11 and C-LAT's re-sum. A missing or unpinned
  receipt, a verdict other than PASS, a receipt or run record that belongs to another run or attempt, or a digest
  that does not match is a STOP, except inside an optional block's resolution (§3.5).
- **The pilot must show that the producer's controls bite,** on copies, before production: one data member's column
  with two rows of unequal weight swapped inside one fine cell fails C-KEY (2) while its fine histogram is
  unchanged; and one side file with weight moved between the two slivers of a split bin fails C-UNION (b). If the
  pilot's record does not show both, this declaration grades nothing (STOP).

Every other rule of the reruns is stated here.
- **Who reruns what.**
  - The `ll5d_b` wrapper (limitation-resolver) reruns the 1,200 toys and their 454 null roles, and makes the
    2 × 1,950 new tune replicas of A2.
  - The `s5p_nullexp`, `s5n_pseudo` and `pv-ladder` wrappers (limitation-resolver) rerun the 220 calibration
    pseudo-experiments, the 2 NuWro descriptive products and the 4 C_model unfolds.
  - ibu-chi's writer makes the measurement: its central value, 2,000 replicas, 175 universes and 10 lateral endpoints.
- **The pattern.** Each wrapper runs the writer's `main()` unchanged, with the product's recorded arguments, into a new
  empty output directory. The writer's product is kept untouched.
- **The writer's version.** A rerun of a saved file runs the writer at the version that file records: the code sha256
  in its meta, or the commit its record names. That version need not be main's. For example, the 80 A7 `f4` files
  record `s5p_nullexp.py` `ac929ea7…` or `4cfed582…` (`nd-unfolding/fd_f0_regrade.py:100-102`; `FD-PLAN.md:330-332`),
  while blob `14f7a01186be`, which `git rev-parse a08982da:nd-unfolding/s5p_nullexp.py` names, hashes to
  `789271bb…` (both computed by this lane on 2026-12-08 in its checkout; a reader without the history can check the
  digest from the file's bytes). The commit attribution is this lane's lookup with that command; no rule here
  depends on it.
  - **Before the pilot,** the inputs revision binds, for every saved file: the commit that holds its writer version;
    every module that writer imports at that commit, with its sha256; the runtime (the Python and NumPy versions,
    the LightGBM version for a writer that records it, as `pvl_unfold` does at `pv-ladder/pvl_unfold.py:183-188`,
    every other library version the writer's meta records, and the thread count); the recorded arguments; and the
    writer's comparator (below).
  - A path argument may differ from the recorded one only where ENSEMBLE §5 (i) or (ii) allows it, with that input's
    sha256 checked by the writer or by the wrapper. The `ll5d_b` reruns' paths are A3's.
  - Arrays are compared by name, dtype, shape and bytes. The meta is parsed as JSON and compared key path by key
    path, with only the listed exemptions.
- **One list of per-run fields,** bound in the pre-pilot pin manifest (the director's ruling of 2026-12-08). It
  carries ENSEMBLE §5's six: `slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds` and
  `peak_rss_kib`, a superset of the four LL5D's rerun allowed. A2 §4 (rev 4.2) and A3 §6 cite that list instead of
  listing fields. Beside it, a rerun's meta may differ only by ENSEMBLE §5's two path treatments ((i) a relocation
  from the exact saved spelling to the rerun spelling; (ii) exclusion of a path beside a compared sha256), by §8's
  lateral re-dump input digests, and, for the `ll5d_b` reruns, by the exact old-to-new `pins_sha256` pair, allowed
  only after A3 §6's relocation check passes. Each writer's comparator lists exactly those key paths and its
  relocation table, in the pre-pilot pin manifest. It is never widened after. A key path outside it that differs
  fails control 9 for that file, with the failure rule's outcome (§6), and is reported to the director. `threads`, `numpy_version` and `code_sha256` are compared.
- **The side-file link.** A2 §4 (rev 4.2) and ENSEMBLE §3.3 agree that the side file links to its product by
  `product_identity_sha256`, with the raw product sha256 in `run.json`. Parent conservation is ENSEMBLE §5's C-UNION
  (a), at 1e-12 relative. A2 calls that check its "C-F bound" and defines it so in its terms; ENSEMBLE §5's C-UNION
  (a) governs it. ENSEMBLE's C-F is the weight column's check, which A2's products do not have.
- **The side file.** Each product gets `<product-stem>.union.npz`, with `union_xsec`, and `union_xtrue` where the
  product has `xtrue_flat`. Both are float64 densities of shape (17, 16, 7, 7, 6), C order, beside
  `union_edges_0..4`. The meta is ENSEMBLE §3.3's: `ensemble-union/1`, `definition`, `product_identity_sha256`, the
  fine and union `edges_sha256`, `input_npz_sha256` and `table_sha256` where the writer has them, and the code sha256
  of the wrapper and of `ensemble_common`. It also holds `input_manifest_sha256` in reference-free outputs only:
  ENSEMBLE §0.1 (lines 60-63 at `94564ffe`) leaves it out of the 135 saved-reference mode, which C-BIND,
  `input_npz_sha256` and `table_sha256` identify. In both modes the member's receipt binds the input manifest digest
  (above). **The modes here:** the 1,200 retained LL5D toys and 454 null roles (which ENSEMBLE §1's LL5D row gives
  archived references), the calibration sets, the C_model, NuWro, C_resp and C_PL,5D reruns, and the measurement's
  products that have a saved release file use the saved-reference mode. The tune stat ids 51-2,000 and the
  measurement's replicas 51-2,000 use the reference-free mode. ENSEMBLE §0.1's "coverage toys" in reference-free
  mode are read as the added coverage-toy family (ENSEMBLE §7 item 9), which is outside this declaration. The inputs
  revision records each member's mode. It holds no seed and no per-run field. The raw product sha256 is in the
  member's `run.json`.
- **The split-bin rule** (ibu-chi's message of 2026-12-07), for every writer:
  - **For each array A of a product** (`xsec_flat`, or `xtrue_flat`), the side array is a histogram of exactly the
    rows and weights that the writer summed to make A. For the estimate these are the product's unfolded event
    weights; for the truth, the writer's truth rows and truth weights (for example half B, all of the simulation, or
    a toy's nature).
  - **One coordinate convention for every product:** a row's union bin, and its parent fine bin f, come from its
    unjittered float32 truth coordinates (ENSEMBLE §3.1) by `s5e_trace.flat_index` on the union edges and on the fine
    edges (ENSEMBLE §3.3). This holds for the jittered set-A replicas too. Their jitter (`s5p_numerics.py:79-87`)
    moves no row across a fine edge, since the writer refuses a jitter that does (`:188-191`). It could move a row
    across a union-only edge (0.075, 0.325 or 0.475 GeV), so it is not used. C-IDX checks the fine assignment.
  - Each row carries its parent fine bin's factor for that array, φ_f = A_f vol_f / Σ (the weights of A's rows in f).
    So each daughter takes its parent's completeness and flux, and the daughters of f sum to A_f vol_f.
  - A parent bin that the writer set to zero (a non-positive or non-finite denominator, `nd-unfolding/xsec_nd.py:77-83`)
    gives zero in both daughters. A parent bin with A_f ≠ 0 whose rows of A sum to zero weight has no φ_f: a STOP for
    that product, and the wrapper writes no side file.
  - **Pinned before the pilot,** per extraction path and writer version, by the inputs revision: which rows enter A,
    with their weights and precision, and the source of each (the input file, its digest and the selection), so the
    pilot can rebuild them independently. For example, an LL5D toy's truth is its nature's truth histogram, made through
    the analysis's extraction with its truth mask and reweighting (`ll5d_b.py:267-269`; `fd_1b_toys.py:276-294`;
    `s5n_pseudo.py:170-185`), while its estimate unfolds the nominal MC with resampled weights
    (`fd_1b_mc.py:332-337`). A swapped row source can conserve every parent sum, and C-UNION (b) passes if both of
    its paths receive the same wrong rows (ENSEMBLE §5 supports an independent histogram of the declared captured
    rows, not a check of their source). So the pilot rebuilds each path's rows from the pinned source
    independently, and a deliberate wrong-source substitution must fail it (control 10).
  - **A parent bin whose saved value is zero,** for any reason (a zero denominator, or a cancellation), gives exactly
    zero in both daughters, by construction.
  - Each daughter's integral is divided by its own volume, to store a density.
  - This is a conservative projection of the existing extraction, not a new extraction on MINERvA's edges. The split
    is exact only where completeness and flux are uniform within the parent bin. Using the same rule for estimate and
    truth does not show that the approximation cancels in their difference.
- **No per-event weights are stored for pseudo-experiments.**
- **The inputs revision.** The reruns' outputs, and the product list of §3.5, are added by a revision that appends
  their rows and changes no rule. It is bound before any of them is graded.

### 3.5 The product list, and what each statistic needs

**Required products.** A required product that is missing or fails a control is a STOP for the run.

| products | role in this test | union side file | producer |
|---|---|---|---|
| 220 calibration pseudo-experiments | closure | `union_xsec`, `union_xtrue` | `s5p_nullexp`, `s5n_pseudo`, `pv-ladder` wrappers |
| 1,200 toys | closure, coverage | `union_xsec`, `union_xtrue` | `ll5d_b` wrapper |
| 454 null roles: per tune central, seed-45 control, 175 blocks, stat ids 1-50 | C_T, both branches | `union_xsec` (and `union_xtrue` where the role has it) | `ll5d_b` wrapper |
| 2 × 1,950 tune stat replicas, ids 51-2,000 | C_T, branch N | `union_xsec` | `ll5d_b` wrapper (A2) |
| the data central value | F; the toys' lateral surrogate; the data band | `union_xsec` | ibu-chi's writer |
| 10 data lateral endpoint unfolds | S1's lateral vectors at M224-pub; the data band | `union_xsec` | ibu-chi's writer |
| 4 C_model unfolds | C_model, in C_T and the data band | `union_xsec` | `pv-ladder` wrapper |
| the measurement's 2,000 replicas and 175 universes | the data band (closure resolution) | `union_xsec` | ibu-chi's writer |

**Optional products,** whose absence is handled by a rule fixed now:
- the reruns of the 8 C_resp species unfolds and of the 3 C_PL,5D period unfolds and 3 period truths, with their side
  files. Without them, the M224-pub data band leaves out C_resp and C_PL,5D, and the readout says so. The band then
  only shrinks, which can only make more bins unresolved.
- the 2 NuWro descriptive products' reruns and side files. Without them, the two saved files are read as saved-only
  inputs (below), and §4.7's NuWro lines are printed at the fine-grid binnings only.

**Optional rosters are resolved after the support receipt** (step 3 of §6's order), once control 1 has authenticated
the required inputs and common references as bytes and control 2 has validated the maps, by one rule. A failure
during resolution omits the block; a failure after a block is kept stops the run. For each optional block the tool
runs, on every member, every acceptance check that applies to it, the same ones a required member passes: present
and listed; its sha256 and bytes equal to its pin; its receipt verified against both manifests as §3.4 states (the
roster entry, the accepted attempt, its run record and outcome, the digests, every applicable producer verdict); the
output of the class verifier for its class (C-COMPLETE PASS, roster digest, accepted-attempt set and repeat
coverage, evidence owned by the block, so a missing or failing output omits it), which for the period truths is the
verifier the pre-pilot pin manifest assigns to them; control 9's
comparisons; and control 10's member, conservation and 16-cell checks on its side file. A block whose every member
passes is kept, and is required from then on: a later failure (in
control 6, say) is a STOP. A block with any member failing any of those checks is a named omission: its members leave
the grading roster, which is then frozen, and the readout names the block, the member and the check. Only the
required inputs, the shared prerequisites, the kept blocks and a file that cannot be assigned to any member can cause
a run-wide STOP (§6's failure rule).

**The NuWro pair and the model-spread class.** The 2 NuWro descriptive products are, with the 4 C_model unfolds, the
6 members of ENSEMBLE §1's model-spread class. That class's C-COMPLETE PASS is a hard prerequisite, checked with the
required inputs: its failure is a STOP, because the 4 C_model unfolds are required. Given that PASS, a NuWro rerun
that fails a grader-side admission check (its file, its receipt, control 9 or control 10) is a named omission, and
the saved pair is used instead, as saved-only inputs (below), but only if both saved files pass their pins and
their schema checks. Otherwise §4.7's NuWro lines are omitted, named. They are descriptive and enter no verdict. A
local staging or admission failure of a NuWro file is this rule's; a failure of the model-spread class is a STOP.

**The fine-grid data band's C_resp and C_PL,5D** come, by this declaration's own rule, from the saved release
products at every fine-grid binning,
in both the printed branch-50 band and the measurement's band: the 8 species unfolds, and the 3 period unfolds with
their 3 truths, read as saved-only inputs. C_resp is absolute, Σ d_s d_sᵀ with d_s = (U x_s(+1) − U x_s(−1)) / 2,
so it needs no F. C_PL,5D's relative P_rel comes from the saved period files, and its absolute block is
diag(F) P_rel diag(F) with the band's own F: the saved central value in the branch-50 band, and ibu-chi's central
value in the measurement's band (the formulas are `release-finegrid-20261207/README.md:191-204`'s). The reruns, if kept, are used only
at M224-pub.
- The 50 saved data replicas need no side file. The branch-50 data band is printed at the fine-grid binnings only.
- If they are produced, the C_resp and C_PL,5D reruns are class (a) reruns of their saved files (control 9), and their
  extraction paths, the period-truth writer's included, join control 10's pilot.

**Saved-only inputs** are read as saved, with no rerun and no side file: the release's central value, 10 lateral
endpoints, 175 universes and replicas 1-50, its C_resp and C_PL,5D inputs (for control 4 and every fine-grid data
band), `s1_assembly.npz` (§3.3), and the 2 NuWro descriptive files when their reruns are not kept. Each passes
control 1 (sha256 and bytes, the NuWro files against their F0 rows) and the schema the inputs revision lists for it.
Control 9's side-file rule does not apply to them.

**A partial optional block is left out whole.** An optional block enters the M224-pub band only with its complete
roster: all 8 C_resp species unfolds, or all 3 C_PL,5D period unfolds with their 3 truths. A member that fails a
resolution check leaves the block out, by the rule above. No block is formed from part of its roster.

**The period-truth writer** (`s5p_mc_truth_pred.py`) is a histogram writer, not an unfold. Its rerun, if made, is
bound in the pre-pilot pin manifest with: its invocation (`--npz`, `--expect-npz-sha256`, `--out`,
`s5p_mc_truth_pred.py:28-34`); zero unfold hooks; its truth rows, the truth-passing rows at `w_truth`; and a
comparator on its `meta_json` (not `meta`), parsed as JSON, with `npz` (a path, beside the compared `npz_sha256`)
under ENSEMBLE §5's treatment (ii) (`:53-55`). Its truth rows and weights are `s5p_mc_truth_pred.py:39-45`'s, and its
output members `:56-58`'s; the recorded invocation, with each period's pinned input, is
`fd_ct_period_inputs.py:286-291`. Its `product_identity_sha256` is ENSEMBLE §0.1's and §3.3's: the hash of its
non-meta arrays and its parsed `meta_json` (its metadata) with only the per-run fields removed. The `npz` path stays
in it. The path exemption applies only when a rerun is compared with its saved reference (control 9 (a)). The same
calculation is made at write, at readback, by the class verifier and by the grader, and the pre-pilot pin manifest
pins its recipe. It has no weight column, so C-KEY, C-ROW and C-F do not apply. Its readback and receipt follow §3.4. The three period truths are
members of the optional C_PL,5D block's roster, and the class verifier that the pin manifest assigns to them checks
their completeness. Its side file's `union_xsec` is the period truth T_P in the period ratio at M224-pub.

**A missing required product stops the single grading run** (§4.3), in either branch.

- **C_seed.** The seed reruns' `xsec_flat` arrays are bitwise equal to the seed-42 products; their meta differ
  (`S1-REPORT.md:34`, `:314-322`). So seed spread was zero in the saved fine arrays. No union arrays exist for the seed
  products, so the block is left out at M224-pub, as at every binning. The toys do not sample the estimator seed.

## 4. The statistics

**Every statistic below is computed for each binning B on the list, separately and by the same code.** Only U, K and
the tested bins change from one binning to the next.

**Notation.**
- B is a binning of §2.4. m indexes its K = K_B tested bins.
- U is the K × 65,856 matrix whose entry (m, f) is `vol_f` when fine bin f lies in bin m and inside Ω. Otherwise it
  is 0. For a file's `x`, X = U x is its projection.
- For M224-pub, and any binning added on the union grid, U is K × 79,968 on the union grid, with `vol_f` of the
  union bins inside Ω_u. It acts on `union_xsec` and `union_xtrue` in place of `xsec_flat` and `xtrue_flat`. Every
  other binning uses the fine arrays.
- **Two forms of U at the 16 cells.** Grading uses the support-masked U, whose rows are the tested cells. Controls
  4, 5 and 7 use the full 16-cell U, all 16 rows whatever support removes, because they reproduce records made on
  all 16 cells.
- α = 0.01 / L is the level of each family (§4.6). With L = 17 it is 5.88 × 10⁻⁴.
- For pseudo-experiment i, X_i = U x_i(`xsec_flat`) and T_i = U x_i(`xtrue_flat`).
- For the toys, X_i first gets LL5D's lateral and normalization surrogate (§4.4). The draws are the ones recorded in
  each toy's meta.
- The relative residual is r_i,m = X_i,m / T_i,m − 1.
- **The estimand is the mean fractional error, E[(X − T) / T].** At the held-out tunes T varies from toy to toy. There
  it differs from the mean error E[X − T] divided by a fixed truth.

**Error rates are nominal.** The t, F and binomial references below are exact only for independent residuals of the
stated form: Gaussian for t and F, Bernoulli for the binomial test. The small calibration sets are 16 or 20 half
splits of one simulation. The toys combine discrete nuisance draws, Poisson counts, clipping and a ratio to a
fluctuating truth. So every quoted error rate is nominal. No resampling calibration is added.

### 4.1 Per-cell closure

For each binning, for each set of §3.2 with n pseudo-experiments, in each tested bin m:
- b_m is the mean of r_i,m over i: the bias.
- s_m is the standard deviation of r_i,m over i (ddof 1): the pseudo-experiment spread.
- d_m = b_m / s_m is **the bias in units of the pseudo-experiment spread.** It is printed.
- z_m = √n · b_m / s_m is the bias in units of its own standard error. Its reference is Student's t with n − 1
  degrees of freedom. Its two-sided p-value is p_m.
- **The test** is Holm's step-down procedure over the K bins, at a family-wise error rate of α. A bin is rejected
  when Holm rejects it.
- **The resolution** is δ_m = t* · s_m / √n, with t* = `scipy.stats.t.isf(α / (2K), n − 1)`.
  - δ_m is the strictest Holm threshold in bias units. A true bias of δ_m would be rejected at Holm's first step with
    a probability of about one half (under the Gaussian model).
  - A bin is **resolved** if δ_m ≤ ρ_m. Here ρ_m is the relative band at the bin: σ_m / F_m at a calibration truth
    (§4.5), and σ_T,m / X̂_T,m at a held-out tune (§4.4). Both are fixed numbers, with the inputs pinned in §4.3's
    table. Neither uses a toy's own truth.
  - The resolution is a sensitivity diagnostic computed from the sample. It is not a confidence bound, and it says
    nothing about the power of the joint test.
  - At α = 0.01/17, t*/√n is **(arithmetic)**:

    | K | n = 16 | n = 20 | n = 40 | n = 300 |
    |---:|---:|---:|---:|---:|
    | 224 | 1.82 | 1.47 | 0.87 | 0.28 |
    | 112 | 1.72 | 1.40 | 0.83 | 0.27 |
    | 98 or 96 | 1.70 | 1.38 | 0.83 | 0.27 |
    | 84 | 1.68 | 1.37 | 0.82 | 0.26 |
    | 49 | 1.60 | 1.31 | 0.79 | 0.26 |
    | 42 | 1.58 | 1.30 | 0.78 | 0.26 |
    | 16 | 1.44 | 1.20 | 0.74 | 0.24 |
    | 14 | 1.43 | 1.18 | 0.73 | 0.24 |
    | 7 | 1.33 | 1.11 | 0.69 | 0.23 |
    | 6 | 1.31 | 1.10 | 0.69 | 0.23 |

- **The sets** are the 11 CAL-CLOSURE sets and, at each held-out tune, each reading (four sets of 300).
- For the A7 `f4` sets the spread is the scatter of 16 half splits in expectation mode. It is not a data-like spread.
- For the s5e and Stage 0c sets the spread is Poisson plus half-split scatter, with no systematic draws.
- For the toys the spread includes the drawn systematics.
- The t statistic uses no covariance of the data or of C_T. The verdict does, through the resolution rule. Closure is
  graded once, with the inputs of §4.3's table.

### 4.2 Joint closure, with the pseudo-experiments' own covariance

- **The statistic** is Hotelling's T² = n · b̄ᵀ S⁻¹ b̄. Here b̄ is the K-vector of the b_m, and S is the K × K sample
  covariance of the r_i (ddof 1).
- Its reference is F_H = (n − K) / (K (n − 1)) · T², with K and n − K degrees of freedom. Its p-value is p_joint.
- **The conditioning rule.** T² is computed for a set at a binning only if both hold:
  - n − K ≥ 30;
  - the smallest eigenvalue of the sample correlation matrix of the r_i is at least 1e-10 times its largest.
  - A set and binning that fail the first condition get no joint closure family. That is known from K and n alone,
    before any pseudo-experiment array is decoded (§2.3).
  - A set and binning that meet the first condition and fail the second are INCONCLUSIVE. No regularized or reduced
    substitute is computed.
- The F_H reference is exact for Gaussian residuals before the gate. Conditional on passing the gate it need not be F.
  This is part of the nominal-rate statement above.
- **Where the first condition can hold** **(arithmetic)**:
  - the four toy sets (n = 300) at every binning, since K ≤ 224 leaves n − K ≥ 76;
  - the s5e nominal set (n = 40) at any binning with K ≤ 10: as printed, P-Eav, P-q3 and P-W, and any other binning
    whose support leaves at most 10 bins;
  - no set of 16 or 20 pseudo-experiments, at any binning.
- **The test:** FAIL if p_joint < α.

### 4.3 The rank question, in two branches

**The rank bounds.**
- A covariance built from N vectors by a mean-centred formula has rank at most N − 1. One outer product has rank at
  most one (`release-finegrid-20261207/README.md:235-250`).
- **The data covariance** built from the release files has rank at most 201 at any binning **(arithmetic)**.
  - C_e is at most 192: C_stat 49, the 38 bands 137, the laterals 5, C_norm 1, and C_seed 0.
  - C_model adds at most 3, C_resp 4 and C_PL,5D 2 (same README, `:247`).
- **C_T at a held-out tune** has rank at most 195 at any binning **(arithmetic, from the unfold counts at
  `LL5D-DECLARATION.md:282-303`)**.
  - The parts are C_stat(T) 49, flux 99, the 33 interaction bands 34, the 4 detector bands 4, the carried laterals
    5, C_norm 1, and C_model 3.
  - In the `minus2` reading it is at most 193.
- With N statistical replicas, C_stat contributes at most N − 1 in place of 49.
- **The bounds are not the binding limit.** Below them the matrix may be invertible, but its stat part rests on N
  replicas. The noise of a sample covariance enters its inverse. For a pure sample covariance (ddof 1) of N Gaussian
  vectors in K bins, the inverse is biased high on average by the factor (N − 1) / (N − K − 2). That is the mean of an
  inverse Wishart matrix. The tool's tests check it by simulation (§7.2). C_T is not a pure sample covariance, so that
  factor is a guide only.

**The joint coverage statistic, in either branch.** At binning B, held-out tune T and reading r:
- χ²_i = e_iᵀ C_T⁻¹ e_i, with e_i = X̂_i − T_i the toy's error after the surrogate of §4.4.
- The toy is inside if χ²_i ≤ the χ² quantile at P0 = erf(1/√2) with K degrees of freedom. This is LL5D's region
  (`nd-unfolding/fd_1b_null.py:42`, `:109-126`). LL5D takes the degrees of freedom from the numerical rank. Here the
  conditioning rule below requires full rank, so they are K. c_J is the number of toys inside, out of 300.
- **The reference holds the delivered C_T fixed.** The test compares the toys' joint coverage with what the fitted
  additive model of §4.4 predicts for this one matrix. All 300 toys are scored against it, so under that model the
  count is binomial with the model's probability q(T) of landing inside.
  - q(T) is estimated from 2,000,000 error vectors of the additive model, with C_T fixed.
  - q_used is that estimate minus 3 Monte Carlo standard errors, clipped to [0, 1], as LL5D did
    (`fd_1b_null.py:18-20`, `:145-148`).
- **The test:** FAIL if P(Binomial(300, q_used) ≤ c_J) < α. It is a nominal plug-in test: q_used is an estimate, so
  the level is not guaranteed. The tool's tests check its size near the count boundaries (§7.2). Over-coverage is
  printed only.
- **A FAIL can come from the stat block's estimation noise** as well as from a wrong model. The diagnostic below
  gives the tail expected under Gaussian noise in that block. It does not split an observed FAIL into causes, and it
  cannot un-FAIL a family.
- **Its conditioning rule.** The statistic is computed only if all three hold:
  - N − K − 2 ≥ 30, with N the statistical replicas at T;
  - C_T has full numerical rank K, counting the eigenvalues above 1e-12 of the largest (LL5D's cut,
    `LL5D-DECLARATION.md:451`);
  - the smallest eigenvalue of C_T's correlation matrix is at least 1e-10 times its largest.
  - A binning and branch that fail the first condition get no joint coverage family. That is known from K and N
    alone.
  - Meeting the first and failing another makes the family INCONCLUSIVE. No regularized or reduced substitute is
    computed.
- **Printed beside, with no verdict: the estimation-noise tail.** This is the small-sample correction of the
  inverse, as a diagnostic. It is a Gaussian approximation to the noise of the stat block.
  - Matrices ℓ = 1 to 1,000: N vectors are drawn from a Gaussian with covariance C_stat(T). Their sample covariance
    (ddof 1) replaces C_stat(T) in C_T, giving C_T*(ℓ).
  - For each matrix, 20,000 error vectors are drawn from the additive model with the delivered C_stat(T).
    q(C_T*(ℓ)) is their joint content against C_T*(ℓ), and π_m(C_T*(ℓ)) their content in bin m against its diagonal,
    each formed only where §4.6's sequence allows it.
  - A matrix enters the joint diagnostic only if it passes the same full-rank and correlation-eigenvalue rules as
    C_T. The joint tail's divisor is the number that pass. If none pass, the joint diagnostic is omitted, with the
    count.
  - The per-bin diagnostic uses all 1,000 matrices, since it needs only their diagonals. It is omitted in a bin that
    cannot be graded (σ_T,m not positive and finite). In a gradable bin, a simulated matrix whose diagonal entry
    there is zero is left out of that bin's average, and the per-bin divisor is printed. A non-finite entry in a
    simulated matrix is a STOP, as for every built matrix (§4.6). If all
    1,000 are left out, that bin's tail is omitted, with divisor 0. The per-bin diagnostic is computed for the
    gradable bins whether or not a joint family exists, and whether or not it is eligible.
  - These probabilities are frozen, with their sha256, in step 5 of §6's order, before any toy error is formed.
  - After grading, the joint tail is the mean over the passing matrices of P(Binomial(300, q(C_T*(ℓ))) ≤ c_J). The
    per-bin tails are formed the same way from c_m. They average binomial tails, not contents, because the 300 toys
    share one matrix.
  - The standard error across matrices is printed. The bias from estimating each probability from 20,000 vectors,
    through the non-linear tail, is not corrected. The tail's distribution under its own reference is checked in the
    tool's tests, not assumed.
  - Also printed: the Hartlap-scaled statistic χ²_i (N − K − 2) / (N − 1).
- **Seeds.** `ll5d.NULL_SEED` is a table keyed by tune and reading (`nd-unfolding/ll5d.py:82`). For tune and reading
  k, binning index i (its row in §2.4's final table, 0 to L − 1) and branch j (0 for branch 50, 1 for N), the stream
  root is
  `numpy.random.SeedSequence(entropy=[ll5d.NULL_SEED[k], i, j])`. Its `spawn(3)` gives three children:
  - child 0 gives the fixed reference's integer seed, `int(child.generate_state(1, numpy.uint32)[0])`;
  - child 1 feeds `numpy.random.default_rng`, which draws the 1,000 matrices in order;
  - child 2 feeds `numpy.random.default_rng`, which draws the error vectors in blocks of 20,000, block ℓ for matrix ℓ.
  - A root exists for every (k, i, j), whether or not a family runs there. The roots are recorded in the support
    receipt before any toy error is formed.

**Grading runs once, after every required product of §3.5 exists** and the inputs revision is bound. Closure and both
branches' coverage come from the same run. So branch 50 is not reported before branch N's products arrive. Each
statistic's inputs are fixed here:

| statistic | inputs |
|---|---|
| closure at a calibration truth, per-cell and joint | each CAL-CLOSURE rerun's estimate and truth (its side file at M224-pub) |
| the toys' errors, for closure and coverage | each toy's estimate and truth; the data central value F; the central unfold at T for X̂_T; S1's lateral block at the 16 cells for the signs; the data lateral endpoints for δ_b; the toy's draws s_b, z |
| C_T at T and reading r, branch 50 | the tune's central, seed-45 control and 175 blocks; stat ids 1-50; the data lateral endpoints and F; C_model from the 4 C_model unfolds |
| C_T at T and reading r, branch N | the same, with stat ids 1-2,000 |
| closure resolution at a calibration truth, ρ_m = σ_m / F_m | the data band of §4.5 from the measurement (2,000 replicas) |
| closure resolution at a held-out tune and reading, ρ_m = σ_T,m / X̂_T,m | C_T of branch N at that tune and reading |
| coverage, branch 50 or N | C_T of that branch at that tune and reading |
| control 4 | the saved release files, by the release recipe (the 50 replicas) |
| control 5 | `remade`'s inputs: S1 from `s1_assembly.npz`, the full 16-cell U, the flux weights, C_model_frac, and LL5D's saved null roles at T (the central and seed-45 unfolds, the 175 blocks and stat ids 1-50, from `null_roles.tar`); the saved endpoint files for its endpoint check; for (c), each saved toy's full 16-cell raw projection and recorded draws s_b, z (from `toys.tar`); for (d), the side files of each toy, of the LL5D central at T, of the measurement's central value and of the 10 endpoints |
| controls 1-3 and 6-11 | the inputs named in §6 |
| printed: the data band at the fine-grid binnings, branch 50 | the saved release files |
| printed: coverage of the data band | the measurement's data band (2,000 replicas) |

- **The sources of F and of the lateral endpoints** are fixed per use:

  | use | F | lateral endpoints x_b(0), x_b(1) |
  |---|---|---|
  | control 5 (a)-(c), the strict LL5D reproduction | S1's saved F, `s1["f"]` from `s1_assembly.npz` | `remade` takes S1's saved lateral blocks; the endpoint check uses the saved release endpoint files |
  | control 5 (d), the union path at the 16 cells | the union side file of ibu-chi's central value (f^∪) | the union side files of ibu-chi's endpoints (Δ_b^∪) |
  | the graded C_T (its g = X̂_T / F) and the toys' lateral surrogate, at every binning on the fine grid | the saved release central value | the saved release endpoint files |
  | the same at M224-pub | the union side file of ibu-chi's central value | the union side files of ibu-chi's endpoints |
  | the calibration resolution ρ_m = σ_m / F_m, at every binning | ibu-chi's central value | ibu-chi's endpoints, inside σ_m (§4.5) |
  | the printed branch-50 data band | the saved release central value | the saved release endpoint files |

  - At M224-pub no saved union array exists, so ibu-chi's products are the only source. Their fine-grid arrays must
    reproduce the saved ones (control 9 (b)).
  - The calibration ratio takes σ_m and F_m from the same measurement, so a single-precision difference between the
    new and the saved central value cannot enter it unevenly.
- So closure is one grade, with one fixed F and fixed bands. Changing the coverage branch cannot change it.

**Branch 50: the replicas LL5D used.**
- C_T's stat block is the sample covariance of LL5D's 50 stat-replica unfolds at T, as reruns that reproduce the saved
  files. Every other block is the same as in branch N.
- The first condition reads K ≤ 18. So a joint coverage family exists at any binning whose K is at most 18: as
  printed, C16, P-pT, P-p∥, P-Eav, P-q3 and P-W, and also either muon grid or any two-dimensional projection whose
  support leaves at most 18 bins.
- **At either fine muon grid the branch-50 joint coverage family is ineligible if K > 18**, as the rule gives.
- Per-cell coverage (§4.4) is graded at every binning.
- A data band from the released 50 replicas is printed at the fine-grid binnings only.

**Branch N: the new measurement, N = 2,000.**
- It uses the 2,000 statistical replicas of the data, and 2,000 statistical replicas at each held-out tune, G18 and
  AR23. **This is the like-for-like form: C_T must rest on as many replicas as the data covariance.** Joseph fixed
  N = 2,000 on 2026-12-07, to be confirmed after the pilot (DECISION-20261207b, item 2).
- Those unfolds are planned, not yet made. The ones at the tunes come from the `ll5d_b` wrapper (§3.4). Their replica
  ids, bootstrap and jitter streams, and the tune's Poisson realization are fixed by `LL5D-AMENDMENT-A2-STAT2000.md`
  §3. A2 §2 lifts `ll5d_b`'s `STAT_REPLICAS` limit (`nd-unfolding/ll5d_b.py:63`, `:253-256`) by a scoped attribute
  override, without changing a byte of it. Under A2, ids 1 to 50 are LL5D's own replicas, rerun. The data's replicas follow ibu-chi's declaration. This
  declaration cites both at their bound shas and does not restate their seeds.
- **Its controls**, before any toy error is read in branch N:
  - the counts: exactly 2,000 replicas at the data and at each tune, with the amendment's ids. Otherwise branch N is a
    STOP;
  - every replica has the recorded configuration (e) and its declared seed;
  - ids 1 to 50 at each tune must reproduce LL5D's saved files under control 9 (a): arrays bitwise, and meta under
    the `ll5d_b` comparator, with A3's pins pair. A failure is a STOP. Branch N always uses its 2,000 whole;
  - `ll5d_b.remade` reads only ids 1 to 50, so control 5 runs it unchanged on LL5D's saved null roles only (stat ids
    1 to 50 among them, from `null_roles.tar`), not on their reruns. For branch N
    the tool forms the stat block itself, as the sample covariance (ddof 1) of the 2,000, and checks that every other
    block equals branch 50's.
- The first condition reads K ≤ N − 32 = 1,968. So a joint coverage family exists at every binning on the list,
  both fine muon grids included.
- The factor (N − K − 2) / (N − 1) at K = 224 is 0.887 **(arithmetic)**.

**In both branches** the joint coverage of the reported data covariance itself is outside the test, because the data
has no known truth. The like-for-like test is of C_T, rebuilt at each held-out truth with the same recipe and replica
count.

### 4.4 Per-cell coverage at the held-out tunes

**The tune band is like-for-like.** At each held-out tune T, and for each binning, C_T is rebuilt by LL5D's recipe
(`nd-unfolding/ll5d_b.py`, `remade`; `LL5D-DECLARATION.md:282-303`), with that binning's U:
- X̂_T is the central unfold at T. `remade` checks with `np.array_equal` that its projection equals the seed-45
  unfold's, for the one U it is given (`ll5d_b.py:431-433`); control 5 gives it the 16-cell U only. So control 11
  checks the equality on every grid: `xsec_flat` inside Ω, and `union_xsec` inside Ω_u.
- flux: the 100 flux-universe unfolds, weighted by the flux constraint;
- interaction and detector: one block per band, over that band's universe unfolds;
- stat: the sample covariance (ddof 1) of the statistical-replica unfolds at T: 50 in branch 50, N in branch N;
- normalization: (0.014 X̂_T)(0.014 X̂_T)ᵀ;
- C_model_abs(T) = diag(X̂_T) C_model diag(X̂_T), with C_model the fractional block at that binning (§4.5);
- the laterals carried: C_lat,b(T) = (v_b ∘ g)(v_b ∘ g)ᵀ, with g = X̂_T / F.
- `minus2` uses C_T without the GEANT_Neutron and GEANT_Proton blocks. `all` uses the full C_T.

**The lateral vectors keep LL5D's sign.**
- For lateral band b, δ_b is the fine-grid difference of its data endpoints, x_b(1) − x_b(0). For the MINOS band the
  factors of §3.3 are applied per fine pT bin before the difference.
- At the 16 cells LL5D takes v = B[:, k] / √B[k, k], where B is S1's lateral block and k the first index of its
  largest diagonal entry (`ll5d_b.py:443-451`). That v equals ε_b · U₁₆ δ_b / 2, with ε_b = +1 or −1.
- At every binning v_b = ε_b · U δ_b / 2, with the same ε_b.
- **A vanished block.** If B[k, k] = 0, S1's 16-cell block for band b is zero and fixes no sign. Then v_b is zero at
  EVERY binning, as in LL5D, even where δ_b is non-zero in finer bins (a cancellation inside the 16 cells can hide
  a fine-grid difference). No ε_b is formed for it. Control 5 (b)'s endpoint check then requires the band's full
  16-cell Δ_b to be exactly zero, entry by entry. That direct check is this declaration's own. `lateral_deltas`
  compares only the outer product with S1's zero block (rtol 1e-10, atol 0, `fd_1b_score.py:176-178`), which a tiny
  non-zero Δ_b whose square underflows would pass. §7.2's fixture uses the same exact-zero rule. The readout names such a band and prints, per
  binning, the largest |U δ_b| / 2 it leaves out.
- **ε_b is bound before the pilot, and checked by the grader.** The inputs revision computes it with control 5 (b)'s
  reference script, from S1's vector v and Δ_ref (the authenticated saved endpoints in their recorded order, endpoint
  1 minus endpoint 0), as the sign that makes ε_b · Δ_ref / 2 equal v, and pins each band's ε_b, and the list of
  vanished bands, in the pre-pilot pin manifest. The producer's C-SURR uses those pinned values at the pilot and for
  every production toy. At step 3 of §6's order the grader recomputes ε_b independently, by the same reference
  script on its own authenticated inputs, and requires it, and the vanished-band list, to equal the pinned values;
  otherwise STOP. Grading then reads the checked ε_b; it never re-derives it.
- At M224-pub, δ_b is the difference of the two endpoints' union histograms (§3.5). For the MINOS band each union bin
  takes the factor of its parent fine pT bin.
- So a toy's lateral draw moves the same fine-grid difference in the same direction at every binning.
- **The surrogate** is LL5D's: X̂_i = (X_raw,i + Σ_b s_b,i · v_b ∘ g) × (1 + 0.014 z_i), with s_b,i and z_i from the
  toy's meta (`nd-unfolding/fd_1b_score.py:249-257`, as called at `ll5d_b.py:593-614`, where the lateral term is
  s_b · Δ_b · g / 2 with Δ_b = 2 v_b). A band with no ε_b (a vanished band) has v_b = 0 and contributes nothing to
  the sum, here and in control 5 (c) and (d).
- **The transfer is applied after projection, at each binning:** g = U x̂_T / U f, with x̂_T the central unfold at T
  and f the data central value, both projected on that binning's U. LL5D passes the central unfold, not the truth
  (`ll5d_b.py:431`, `:613`). At M224-pub x̂_T and f are the two products' `union_xsec`. At C16, on LL5D's strict S1
  inputs, the grading code's surrogate must equal `fd_1b_score.surrogate`'s for every toy (control 5 (c)), and so
  must the surrogate built from the union side files (control 5 (d), ENSEMBLE's C-SURR). So the match is tested, not
  argued. ENSEMBLE revision 4.2 §3.3 states the same transfer, with LL5D's ε_b (§3.4).

**The reference is the additive model, with C_T held fixed.**
- The question is whether the band covers as often as the additive model of the systematics predicts, not whether it reaches a fixed
  68.27 %. With discrete nuisance draws the two differ (`LL5D-DECLARATION.md:444-467`).
- **The additive model** is LL5D's null: each drawn band an independent centred discrete shift at T, from that
  reading's bands only, plus one Gaussian for stat, normalization and C_model_abs(T). `fd_1b_null.check_matched`
  checks at 1e-12 that its covariance equals C_T.
- It is a model of the covariance, not of the toys' generator. The toys compose the weights before unfolding, clip
  negative terms, and take each nature's own truth (`ll5d_b.py:138-146`, `:263-273`). Their lateral and normalization
  effects are applied after unfolding, as a shift and a scale (`fd_1b_score.py:249-257`). They do not draw C_model
  (`LL5D-DECLARATION.md:268-272`). The model's laws are `nd-unfolding/fd_1b_null.py:83-106`. Equal covariances do not make
  the coverage probabilities equal.
- In each tested bin, π_m(T) is the model's probability that |e_m| ≤ σ_T,m. It is estimated from the same 2,000,000
  error vectors as q(T), with C_T fixed. π_used,m is that estimate minus 3 Monte Carlo standard errors, clipped to
  [0, 1], as in LL5D.
- **The per-bin path needs no inversion.** The tool draws the vectors and counts |e_m| ≤ σ_T,m directly. It does not
  call `fd_1b_null.null_contents`, which always forms the joint χ² (`fd_1b_null.py:109-126`). Where `null_contents`
  can run, the tool's per-bin contents must equal its `p_cell` for the same seed, which needs the same chunks of
  `fd_1b_null.CHUNK` = 100,000 vectors (`fd_1b_null.py:50`, `:118-123`). This also covers K = 1.
- **Printed beside:** the per-bin estimation-noise tails of §4.3.
- **LL5D's clip annotations are specific to its 16 cells** (`LL5D-DECLARATION.md:462-481`). Here the clipped masses
  are printed for the fine-grid binnings only (§4.7). They qualify no verdict.

**The statistic.**
- For toy i and bin m, t_i,m = (X̂_i,m − T_i,m) / σ_T,m, with σ_T,m = √(C_T)_mm.
- The toy is covered in bin m if |t_i,m| ≤ 1. The number of covered toys is c_m, out of n = 300.

**The test.**
- In each bin, the one-sided p-value of under-coverage is P(Binomial(300, π_used,m) ≤ c_m). It is a nominal plug-in
  test, as in §4.3.
- Holm's procedure runs over the K bins, at a family-wise error rate of α.
- At π_used,m = 0.6827 and α = 0.01/17, Holm's first step rejects a bin if c_m is at most **(exact binomial,
  arithmetic)**:

  | K | c_m at most | covered fraction | chance of rejection at a true coverage of 0.60 |
  |---:|---:|---:|---:|
  | 224 | 166 | 0.553 | 0.06 |
  | 112 | 167 | 0.557 | 0.07 |
  | 98, 96 or 84 | 168 | 0.560 | 0.09 |
  | 49 or 42 | 169 | 0.563 | 0.11 |
  | 16 or 14 | 171 | 0.570 | 0.16 |
  | 7 or 6 | 173 | 0.577 | 0.22 |

- **So a coverage PASS means no under-coverage was detected against the additive-model reference, at this level and
  resolution, for this C_T.**
- The joint test of §4.3 at α rejects when c_J ≤ 177 at q_used = P0, a fraction of 0.590. Its chance of rejection
  at a true joint content of 0.60 is 0.38 **(arithmetic)**.
- Over-coverage is printed. It carries no verdict.
- C_resp and C_PL,5D are not in C_T, because the toys do not draw them (`LL5D-DECLARATION.md:268-272`).
- The verdict covers this C_T, these sampled natures and these surrogates only.

### 4.5 The data band at each binning

- The data covariance is built at each binning by the release README's block recipe with that U
  (`release-finegrid-20261207/README.md:159-206`). The README specifies the released 50 replicas. The new
  replicas' production is pinned by ibu-chi's measurement declaration, cited by the inputs revision. Here the stat block
  uses the new measurement's 2,000 replicas; the universes, laterals and central value are the measurement's products;
  C_model comes from the 4 C_model reruns; and C_resp and C_PL,5D come from the saved products at the fine-grid
  binnings and from the kept reruns at M224-pub (§3.5). It is C_e + C_model_abs + C_resp + C_PL,5D, with
  F = U x(central). It is an internal diagnostic.
- Control 4 runs the same code on the saved release files at the 16 cells.
  - The MINOS lateral factors are applied per fine pT bin before U.
  - C_model's ratios need U x_0 > 0 in every tested bin. Where the C_PL,5D block is used, its ratios need U T_P > 0
    and a positive weighted period mean. A tested bin that fails is a STOP. It is checked in step 5 of §6's order,
    before any division and any residual. A C_PL,5D block left out by §3.5's optional rule is not checked.
- **It enters only** the resolution of §4.1 at calibration truths (ρ_m = σ_m / F_m), and the printed ratios of
  §4.7.
- It is not a reported uncertainty. It appears only in the internal receipt and readout (§7.3), and nowhere else.

### 4.6 Verdicts and multiplicity

**Each family ends in one verdict. FAIL takes precedence over INCONCLUSIVE, and INCONCLUSIVE over PASS.**
- **FAIL:** a bin is rejected (§4.1, §4.4), or a joint test rejects (§4.2, §4.3).
- **INCONCLUSIVE:** no FAIL, and at least one of three things.
  - A tested bin is unresolved (§4.1).
  - A tested bin cannot be graded (below).
  - A joint family's conditioning rule fails after its first condition holds (§4.2, §4.3).
- **PASS:** neither. A per-cell closure PASS means no bias was detected at the stated resolution. A joint closure PASS
  means only that Hotelling's test did not reject at α; it carries no resolution. A coverage PASS is scoped as in
  §4.4. None is a bound.
- **A FAIL is reported as a FAIL.** It is not softened, re-binned, re-run or explained away in the readout. Any later
  look at its cause is a separate, declared study.

**Edge cases, all fixed now.**
- K = 0 at a binning: that binning has no families, and the readout lists it. No grading matrix, reference or
  diagnostic is built for it. Controls 4, 5 and 7 still run on the full 16-cell map. The other binnings go on.
- **The sequence at K ≥ 1** (K = 1 included, with 1 × 1 matrices), for each binning, branch, tune and reading, in
  this order. Nothing in a later step is computed if an earlier step rules it out. Step 1 is written with the
  support receipt. Steps 2-5 concern coverage. They run at step 5 of §6's order, before any toy error or residual,
  and freeze the reference probabilities and the simulated-matrix probabilities with their divisors. Step 6 runs
  after scoring. Joint closure applies its sample-correlation gate (§4.2) after its residuals are formed.
  1. **The family ledger,** from K, n and N alone, in the support receipt: the per-bin families, and a joint family
     wherever its count gate holds: closure's n − K ≥ 30, with n the pseudo-experiments of the set, and coverage's
     N − K − 2 ≥ 30, with N the statistical replicas of the branch. It fixes the union bound and depends on no
     matrix. A joint family whose count gate fails is absent. The closure ledger does not depend on the coverage
     branch.
  2. **C_T** is built and checked finite (otherwise STOP). The gradable bins are those with σ_T,m positive and finite.
  3. **The marginal reference.** If at least one bin is gradable, the 2,000,000 vectors are drawn, and π_m(T) is
     formed for the gradable bins only. If none is, the per-bin coverage family is INCONCLUSIVE: no reference is
     drawn, no per-bin diagnostic is formed, and `check_matched` is not called (below).
  4. **The joint gates on the delivered matrix.** For a joint family that exists, C_T's full-rank and
     correlation-eigenvalue rules are applied. A matrix with a zero diagonal entry has no correlation matrix, and
     fails the correlation rule before anything is divided by that entry. If either fails (an all-zero C_T fails
     both), the family is
     INCONCLUSIVE, and neither q(T) nor any joint diagnostic is computed. Only if both pass is q(T) formed, from the
     same draws.
  5. **The estimation-noise diagnostic** (§4.3). If step 3 found no gradable bin and step 4 left no joint statistic,
     no simulated matrix is drawn. Otherwise each simulated matrix C_T*(ℓ) is checked for a non-finite entry first
     (STOP). Per-bin contents are formed for the gradable bins only; a matrix whose diagonal entry is zero in a
     gradable bin leaves that bin's average. Joint contents are formed only if step 4 passed, and each matrix must pass
     the full-rank and correlation-eigenvalue rules before its joint content is computed; a matrix that fails leaves
     the joint average.
  6. **After scoring, the tails.** A per-bin tail is formed for each gradable bin, from its observed count, over a
     non-empty average. It is omitted, with the reason, for an ungradable bin or a divisor of 0. The joint tail is
     formed only if step 4 passed, the joint statistic was scored, and at least one simulated matrix passed its
     gates.
- A non-finite entry in any built matrix (C_T, the data band, a reference's Gaussian part) or in any simulated
  matrix of §4.3's diagnostic is a STOP. Control 6 makes every input finite first, so it can come only from the
  build itself.
- A non-finite estimate or truth in any tested bin of any used file is a STOP.
- A truth projection T_i,m ≤ 0 in a tested bin is a STOP (as F0's control 8).
- F_m ≤ 0 or X̂_T,m ≤ 0 in a tested bin is a STOP.
- **Closure:** a bin whose spread s_m is zero or non-finite cannot be graded. It is given p = 1 and listed as
  ungradable.
- **Closure resolution:** a tested bin whose band (σ_m at a calibration truth, σ_T,m at a held-out tune) is not
  positive and finite has no resolution. It is unresolved, so its family is at best INCONCLUSIVE. Its closure test
  still runs.
- **Coverage:** a bin whose σ_T,m is not positive and finite cannot be graded. It is given p = 1 and listed as
  ungradable. If every bin is ungradable, the per-bin coverage family is INCONCLUSIVE, no reference is drawn, and
  `fd_1b_null.check_matched` (which divides by the largest |C_T| entry, `fd_1b_null.py:83-89`) is not called. C_T is
  a sum of positive semi-definite blocks, so its diagonal is not negative, and it is finite (the STOP above). A zero diagonal entry does not stop the reference: the additive model draws its error vectors from its
  laws as usual (`fd_1b_null.py:83-106` draws from a positive semi-definite Gaussian part), the bin's count and π_m
  are not formed, and the other bins are graded from the same draws.
- Holm's divisor stays K. An ungradable bin still counts.
- Where a joint closure family exists (its first condition holds), a zero or non-finite spread in any bin makes it
  INCONCLUSIVE, since its correlation matrix is undefined.
- A printed-beside quantity is omitted, with the reason, only if: it needs an input that failed; or it needs the
  joint statistic and the joint family is ineligible or INCONCLUSIVE (then neither c_J nor χ²_i exists, so the joint
  estimation-noise tail and the Hartlap-scaled statistic are omitted); or its average is empty (divisor 0). The
  per-bin quantities, the per-bin estimation-noise tails included, are printed for the gradable bins with a
  non-empty average, whether or not a joint family exists.
  Every other printed-beside quantity is printed.
- A printed ratio or pull whose denominator is zero, non-finite or invalid (a zero spread, an invalid band) is printed
  as "undefined", with the reason.
- An ineligible joint family (its first condition fails) has no verdict. The readout lists it as ineligible, and it is
  not in the family ledger.
- A rejection needs p strictly below its threshold. The conditioning gates and the resolution pass at equality.

**The level.** Every family is tested at α = 0.01 / L, with L the number of binnings at binding. With L = 17, α =
5.88 × 10⁻⁴.
- Holm's procedure applies within each per-cell family. It holds under any dependence between bins.
- Nothing else is corrected across families. Each verdict is read as its own.

**The families per binning, at the K values in the second column** (`minus2` is primary; the toy families of
`all` are beside):

| binning | K at most | closure, calibration: per-cell + joint | closure, toys: per-cell + joint | coverage, branch 50: per-cell + joint | primary in branch 50 | coverage, branch N: per-cell + joint |
|---|---:|---|---|---|---:|---|
| C16 | 16 | 11 + 0 | 2 + 2 | 2 + 2 | 19 | 2 + 2 |
| M224 | 224 | 11 + 0 | 2 + 2 | 2 + 0 | 17 | 2 + 2 |
| M224-pub | 224 | 11 + 0 | 2 + 2 | 2 + 0 | 17 | 2 + 2 |
| P-pT | 14 | 11 + 0 | 2 + 2 | 2 + 2 | 19 | 2 + 2 |
| P-p∥ | 16 | 11 + 0 | 2 + 2 | 2 + 2 | 19 | 2 + 2 |
| P-Eav | 7 | 11 + 1 | 2 + 2 | 2 + 2 | 20 | 2 + 2 |
| P-q3 | 7 | 11 + 1 | 2 + 2 | 2 + 2 | 20 | 2 + 2 |
| P-W | 6 | 11 + 1 | 2 + 2 | 2 + 2 | 20 | 2 + 2 |
| each of the 9 two-dimensional projections | 42 to 112 | 11 + 0 | 2 + 2 | 2 + 0 | 17 each, 153 in all | 2 + 2 |
| **total, primary** (`minus2` and calibration) | | | | | **304** | **68** |

- The calibration joint family is the s5e nominal set where K ≤ 10. The "2" columns are G18 and AR23.
- In this scenario the beside families number 114 for branch 50 and 68 more for branch N. The gates allow up to 136
  before branch N.
- **The table is a scenario, not a maximum.** A smaller K can add families: a calibration joint family at any binning
  with K ≤ 10 (14 binnings could gain one), and branch-50 joint coverage at any binning with K ≤ 18 (the two muon
  grids and the nine two-dimensional projections could gain two each). The declared gates allow at most 340 primary
  families before branch N and 408 with it **(arithmetic: 20 and 24 per binning)**.
- The support receipt writes the actual family ledger. The union bound is computed for that ledger only.
- Suppose every primary null hypothesis were true and every test exact. Then the chance of at least one false FAIL
  among the primary families (`minus2` and calibration) would be at most 340 × 0.01/17 = 0.20 without branch N's
  families, and at most 408 × 0.01/17 = 0.24 with them (the union bound, **arithmetic**; any bound is capped at one).
  These are primary-only bounds. Across both readings the ceilings are 476 and 612 families, and the bounds 0.28 and
  0.36 **(arithmetic)**. The study as a whole has no 1 % error rate.
- With two held-out tunes there is no rate across generator truths. There is a per-bin coverage rate within each
  tune, reading, binning and branch.

### 4.7 Printed beside, with no verdict

Per binning:
- per set and bin: b_m, s_m, d_m, and b_m / ρ_m (the bias in units of the relative band);
- for the NuWro closure and its floor: b_m and b_m / ρ_m;
- per held-out set: the covered fraction at |t| ≤ 2 against the additive model's content at |e_m| ≤ 2 σ_T,m, from the
  same 2,000,000 vectors as π_m(T), the covered fractions against
  the fixed 68.27 % and 95.45 %, the pull mean and the pull standard deviation;
- per held-out set: the estimation-noise tails of §4.3 and §4.4 with their Monte Carlo errors, and the
  Hartlap-scaled joint statistic;
- per held-out set: coverage of the data band σ_m in place of σ_T,m. This is an unlike comparison, since the band
  belongs to the data, not to T. It is printed only;
- per toy, for the fine-grid binnings only: LL5D's clipped masses (`clip_reco_fine`, `clip_truth_wt_fine`,
  `clip_tdw_fine`) summed over each bin's fine bins inside Ω. They are already bin sums, so no volume weight is
  applied. They exist only on the fine grid, so M224-pub has none;
- the numerical rank and the condition number of the data covariance and of each C_T, in each branch;
- the support receipt (§2.3).

## 5. What the test cannot show

<!-- absence-ok: each item states the scope of this test's own design (what it will not test), not that a result elsewhere does not exist -->
- **No per-event weights for pseudo-experiments** (Joseph's decision). The test covers only binnings of whole fine or
  union bins, and only the 17 on the list.
- **Nothing finer than the union grid,** and no binning whose bins are not unions of its bins.
- **The seeds carry no spread.** The seed reruns' `xsec_flat` arrays are bitwise equal to the seed-42 files'; their
  meta differ (`S1-REPORT.md:34`, `:314-322`). So seed spread was zero in the saved fine arrays. It is left out at
  M224-pub, where no seed arrays exist. The
  toys use one estimator seed, 42 (`LL5D-DECLARATION.md:162`, `:247`). The seed-45 control at T checks it
  (`:298`). So no spread from the estimator seed is
  in any pseudo-experiment spread or in any band.
- **No joint coverage at a fine muon grid in branch 50 if its K > 18** (§4.3). Branch N tests it only when its 2,000-replica
  unfolds exist at the data and at both tunes.
- **Branch N tests C_T at 2,000 replicas.** It does not test the measurement's per-event weights themselves.
- **No joint test across binnings.** Each binning is graded on its own.
- **No coverage at the calibration truths,** because no covariance was rebuilt there (§3.2).
- **No rate across generator truths,** with two held-out tunes.
- **C_resp and C_PL,5D are outside the coverage test.** The lateral block is carried and enters the toys through a
  surrogate. The normalization enters through a surrogate (`LL5D-DECLARATION.md:159-160`, `:248`).
- **The calibration sets unfold with half of the MC** (`FD-PLAN.md:137-138`). The data result uses all of it. Their
  bias includes the half-MC part.
- **The toys' pseudo-data and their unfolding share one simulation bank.** The per-toy Poisson(1) resampling of the
  unfolding weights puts MC statistical scatter into the toys' spread. A fluctuation of the bank itself is common to
  pseudo-data and response, and would not appear **(inference)**.
- **The four unreported boxes are outside Ω** (§2.2). The test says nothing about them.
- **On MINERvA's edges, a split pT bin takes its parent fine bin's completeness and flux** (§3.4). For the data this
  is exact only where both are uniform within the parent bin. The test does not measure that approximation.
- **The coverage reference is an additive model of C_T,** not the toys' generator (§4.4).
- **A PASS at these truths says nothing about other truths,** and nothing about the data's true cross section.

## 6. Controls and stops

Each check below states its condition; its outcome is the failure rule here. On a STOP the tool refuses, writing
nothing past the failed step, and the STOP is reported unrepaired to the director. A named omission removes its
block, or the NuWro lines, and the run continues.

**The failure rule, for every control,** applied in this order. Every control, 1, 9 and 10 included, reports a
failed check to this rule; none decides its own outcome.
- (i) **Identify first.** Before any record is set aside, the post-production receipt manifest is authenticated by
  its pinned sha256, then each receipt by the sha256 that manifest lists, and each class verifier's output by its
  pin. A fetched record is a rejected attempt's only if an authenticated receipt of the same member names it so; it
  is then set aside, unread, and vetoes nothing. A class verifier's output binds accepted attempts and names no
  rejection. Every other file is assigned by the path and roster mapping that the inputs revision supplies: to a
  required input; to a member of an ordinary optional block (its product, side file, receipt or run record); to the
  NuWro rule (iv) (the NuWro reruns' files and the 2 saved NuWro files); or, for a class verifier's output, to the
  block whose class it verifies (the model-spread class's output is a shared prerequisite). The mapping assigns a
  member's files even when its receipt or listing is missing. Missing, corrupt or conflicting attempt evidence for
  a file takes its owner's outcome below.
- (ii) **STOP:** a failure of a required input, of a shared prerequisite (the common references, the maps, the
  support reproduction, the model-spread class's PASS), or of a file the mapping assigns to nothing.
- (iii) **Omit, during admission at step 3:** a failure of any check on a file assigned to an ordinary optional block
  (C_resp, C_PL,5D): its listing, count and digest, its receipt and run record (a STOP.json in its accepted attempt
  included), a missing receipt beside a failed attempt's record of the same member, its class verifier's output, and
  controls 9 and 10 on it. The block is a named omission, and no later check runs on its files.
- (iv) **NuWro, during admission:** after the model-spread class has passed, a failure of any admission check on a
  NuWro rerun file goes to §3.5's saved-pair check: the saved pair is used if both saved files pass their pins and
  schemas, and otherwise the descriptive lines are omitted, named. Neither is a STOP. For a NuWro file, this rule
  takes precedence over every clause elsewhere (§3.4, §3.5, controls 1, 9 and 10, and the comparator) that names an
  omission of an optional block.
- (v) **STOP, after the roster freezes:** any failure on a kept input, required or in a kept block.

1. **Inputs,** in phases (§6's order). Each file's sha256 must equal its INPUTS.tsv row or its §3.3 pin, and the
   counts per set must equal §3.2.
   - **Global or block-local.** Each fetched file is identified, by the path and roster entry the inputs revision
     binds for it, either with an optional block (its member, or that member's receipt, run record or side file) or
     with the required inputs. A failure of a block-local file (missing, unlisted, listed twice, a wrong count, a
     wrong digest, or a record no authenticated receipt names) belongs to that block's admission at step 3, and omits
     the block. Only a failure of a file identified with the required inputs, or of one identified with nothing, is a
     global STOP.
   - **Rejected attempts' records are set aside, unread.** A fetched file is such a record if an authenticated
     receipt of the same member names it as a rejected attempt's (the failure rule (i)). A record of an optional
     member whose receipt is missing or corrupt is block-local, and goes with that block.
   - **(a) At step 1,** every required file and common reference, apart from the 2 saved NuWro files: digests,
     listing and the required sets' counts. A missing, repeated or failing one is a STOP.
   - **(b) At step 3,** each optional block's files, inside that block's admission (§3.5): digests, listing, the
     block's count, receipts, controls 9 and 10. A missing or failing file omits its block.
   - **(c) At step 3,** after the model-spread class PASS, the NuWro reruns and, if they are not kept, the 2 saved
     NuWro files, by §3.5's NuWro rule. Neither leads to a STOP.
2. **The maps.** Ω's fine map has sha256 `930326a3…`. Each binning's map is built independently from its grid's
   indices (§2.4).
   - For every fine-grid binning, the sum of all its rows, before any bin is masked, equals the 16-cell map's row
     sum, column by column: `vol_f` inside Ω and 0 outside.
   - For M224-pub, the same holds on the union grid with Ω_u and the union volumes.
   - Through the union-to-parent relation, every union bin inside Ω_u has its parent fine bin inside Ω, and the union
     volumes of each parent's daughters sum to the parent's volume.
   - Every grid bin inside its Ω lies in exactly one bin of each binning on that grid.
3. **Support reproduction** (§2.3).
4. **The data band at the 16 cells.** The same code with the full 16-cell U must reproduce the reported covariance
   CSV of §3.3. The tolerance is 1e-10 of its largest absolute entry, element by element.
5. **C_T at the 16 cells, on identical inputs.** At each tune and reading, the tool's build with the full 16-cell U,
   fed exactly `remade`'s inputs, must equal `ll5d_b.remade`'s output to 1e-12 of the largest absolute entry
   (`ll5d_b.py:426-456`, with its inputs set up at `:484-490`). Both sides take:
   - S1 from `s1_assembly.npz` (§3.3), read by `fd_1b_score.load_s1`: its F, `s1["f"]`, and its lateral blocks;
   - U = `functional_matrix(fine_map(h2_definition.json))`, all 16 rows;
   - the flux weights, `flux_weights` of the flux constraint (§3.3);
   - C_model_frac, from `mc.cmodel_parts(s1_assembly.npz, cmodel_5d.json)`;
   - LL5D's saved null roles at T, from `null_roles.tar` (§7.1): the central and seed-45 unfolds, the 175 blocks and
     stat ids 1-50. These are the saved files, not their reruns.
   **(a)** This covers C_T, the laws and the lateral vectors. It checks the tool's code, not the new measurement.
   - **(b) The endpoint check.** The saved endpoint files are authenticated by control 1 against the release
     manifest, which here takes the place of the historical lateral manifest that `fd_1b_score.lateral_deltas` reads.
     The MINOS factors are applied per fine pT bin by `s1_assemble.x01_scale`, which refuses unless the factors were
     made for the 5D flux (`s1_assemble.py:152-158`). The caller authenticates `of_inputs_5d.npz` and reads that flux
     from it (`fd_1b_score.py:163-166`); here it is the staged, pinned copy. The full
     16-cell U then gives Δ_b, in the recorded endpoint order. ¼ Δ_b Δ_bᵀ must equal S1's block `lat:b` to 1e-10
     relative, as in `lateral_deltas` (`fd_1b_score.py:160-177`). That outer product cannot see a sign, so the sign
     is checked separately, with two independent calculations. The reference Δ_ref is formed by a short reference
     script in the tool's package, separate from the grading code, from the authenticated saved endpoints in their
     historical order (endpoint 1 minus endpoint 0); ε_b is frozen from Δ_ref and S1 (§4.4). The grading code then
     forms its own Δ_b, and ε_b · Δ_b / 2 must equal `remade`'s v_b to 1e-12 of its largest entry. Three checks are
     distinct here: C-LAT and the ordered difference see the endpoint order; the outer product ¼ Δ_b Δ_bᵀ does not
     change under a sign flip; the signed check sees the sign. A grading path that reverses an endpoint order changes
     ε_b · Δ_b / 2 by 2 |v_b|, which this check rejects whenever that exceeds its tolerance, since ε_b comes from
     Δ_ref and does not follow the reversal. A vanished block takes §4.4's zero rule, with no ε_b.
   - **(c) The surrogate at C16, on the strict inputs** (LL5D's own operands). For every toy, the
     grading code's surrogate on the full 16-cell U must equal the reference `fd_1b_score.surrogate(X_raw, draws,
     rm["deltas"], s1["f"], rm["X_T"])`, called exactly as `ll5d_b.py:613` calls it, with `rm` = `remade`'s output
     and its `f` = `s1["f"]` (`ll5d_b.py:678`).
     Both sides take the toy's raw projection U₁₆ x(`xsec_flat`), its recorded draws s_b and z, `remade`'s X_T and
     S1's F (`s1["f"]`). The lateral shifts differ by design: the reference uses LL5D's own `rm["deltas"]`, whose
     largest-magnitude entry `remade` makes positive (`ll5d_b.py:445-449`); the grading code uses its own
     ε_b · Δ_b, from endpoint 1 minus endpoint 0. For a band whose pivot entry is negative, a surrogate built without
     the right ε_b differs from the reference by twice that band's shift, which the comparison rejects whenever it
     exceeds the tolerance; §7.2's isolated, visible negative-pivot fixture makes it do so (ibu-chi's ENSEMBLE read
     5, 2026-12-08). C-LAT, on the endpoint-ordered difference, cannot tell which sign a surrogate applied. The bound
     is §3.4's C-SURR comparison rule. So the transfer after projection (§4.4)
     is tested against LL5D's code on the strict S1 inputs, not argued.
   - **(d) The surrogate at C16, on the union ingredients** (ENSEMBLE §3.3's and §5's C-SURR). The grading path that
     consumes side files runs on U∪₁₆, the 16-cell map of the union grid (each union bin takes the cell of its parent
     fine bin; the union pT edges include every fine edge, so each union bin lies inside one fine bin, §2.1). Its
     operands are: the toy's `union_xsec`; x̂_T^∪, the `union_xsec` of the LL5D role-`central`
     item-`T` product; f^∪, the `union_xsec` of the measurement's central value; Δ_b^∪ from the 10 endpoints' side
     files, endpoint 1 minus endpoint 0, with the MINOS pair rescaled by its parent fine pT bin's X01 factor; and the
     toy's recorded s_b and z. Its X̂ = (U∪₁₆ x_raw^∪ + Σ_b s_b ε_b (U∪₁₆ Δ_b^∪) ∘ (U∪₁₆ x̂_T^∪ / U∪₁₆ f^∪) / 2)
     (1 + 0.014 z), in which a band with no ε_b contributes zero, must equal (c)'s reference for that toy, under
     §3.4's C-SURR comparison rule. The link to the
     strict reference is checked term by term first, each to 1e-12 relative:
     - U∪₁₆ x_raw^∪ against U₁₆ x(`xsec_flat`) (C-UNION (a));
     - U∪₁₆ x̂_T^∪ against `rm["X_T"]`;
     - U∪₁₆ f^∪ against `s1["f"]`. S1 computed that from the saved central file (`s1_assemble.py:310-313`; its
       digest at `:49` is the release manifest's row 52), which the measurement's central value reproduces under
       control 9 (b);
     - U∪₁₆ Δ_b^∪ against Δ_ref (C-LAT).
     The lateral term carries ε_b, LL5D's sign (§3.4), so a band whose pivot entry is negative moves the toy as LL5D
     moves it. A transfer applied before projection, or a wrong central input, fails when it changes an operand or
     the final surrogate by more than the tolerance; different sources can share a 16-cell projection, and an early
     transfer's change can cancel inside a cell. The fixtures of §7.2 make those changes detectable, with: an isolated negative-pivot band on the union path; an early transfer built so that its change
     does not cancel inside the cell; and a distinguishable tune truth put in place of x̂_T^∪, and another data
     central in place of f^∪. Both this check and the producer's C-SURR verdict are required. The producer's verdict
     comes from the pilot toy's record and each production toy's receipt, computed with the pinned ε_b under the
     C-SURR pilot's final τ (§3.4). Either failing is a STOP.
   - Parts (a), (b) and (c) take saved files only: S1, the saved release central value and endpoints, and LL5D's
     saved toys and null roles (`toys.tar` and `null_roles.tar`, §7.1), whose raw projections and recorded draws
     (c) uses. So no weight column and no new product can make them fail. Part (d) consumes the new side files, and can fail on
     them. The graded C16 path is not claimed to reproduce
     `remade`: its F is the saved central value's projection and its C_model comes from the 4 C_model reruns. The
     largest relative differences between those operands and S1's (F against `s1["f"]`, C_model_frac against S1's)
     are printed beside, with no verdict.
6. **Denominators and signs,** before any residual: C_model's and C_PL,5D's denominators (§4.5), F_m > 0, X̂_T,m > 0,
   T_i,m > 0, and finite estimates and truths in every tested bin (§4.6). It runs on the projections, before any
   division: `remade` divides by F while it builds C_T. Each check applies only where its input is consumed. The edge
   cases that need residuals (zero spreads) are applied when the residuals are formed, in step 7.
7. **The F0 residuals at the 16 cells.** After items 1-6 (item 3 runs at step 2 of the order below), and before any
   other residual is formed, the CAL-CLOSURE files projected on the full 16-cell U must reproduce F0's per-experiment
   table (§3.3). Rows are matched by set and seed. The tolerance is a relative 1e-12.
- Items 4, 5 (a)-(c) and 7 reproduce numbers already on record or already computable. They read no new 16-cell
  quantity. Item 5 (d) reads the new side files at the 16 cells only to reproduce LL5D's surrogate, a number already
  computable; it forms no residual.
8. **Branch N's controls** (§4.3), before any toy error is read in branch N.
9. **Same seed, by role.** Whether each rerun reproduces its saved file is a gate whose outcome is not known now.
   - **The schema per writer and role.** For `ll5d_b` (`nd-unfolding/ll5d_b.py:215-282`):

     | role | arrays in the product |
     |---|---|
     | `central`, `seed`, `block` | `xsec_flat`, `xtrue_flat` (`:239-252`) |
     | `stat` | `xsec_flat` only (`:253-260`) |
     | `toy` | `xsec_flat`, `xtrue_flat`, and the nature record's three arrays `clip_reco_fine`, `clip_truth_wt_fine` and `clip_tdw_fine` (`:261-274`, `:173-175`) |
     | `clipmean` (not graded) | `xsec_flat`, `xtrue_flat` (`:275-282`) |
     | `control` (not graded) | `xsec_flat` only (`:223-233`) |

     For every other writer (`s5p_nullexp`, `s5n_pseudo`, `pvl_unfold`, `s5p_numerics`, `s5p_universe`, the C_PL,5D
     period-truth writer, and ibu-chi's writer), the inputs revision lists the array names and meta keys of each saved
     file's writer version, and the control checks them as listed. The C_PL,5D period truths keep their `meta_json`.
   - **(a) Wrapper reruns of saved files** (the LL5D toys and null roles, the calibration sets, the C_model unfolds).
     Every array of the saved file must be equal in name, shape, dtype and bytes, the toys' clipping arrays included.
     The meta is compared by the bound comparator of its writer and role (§3.4): equal apart from the one per-run
     list, the declared path treatments (for example `pvl_unfold`'s `ratio_file` beside its compared sha256, or the
     period-truth writer's `meta_json` `npz` path), and, for an `ll5d_b` rerun, the exact old-to-new `pins_sha256`
     pair, accepted only with A3 §6's relocation verdict PASS in its receipt. A per-run key present on either side
     must be present on both (A3 §6), and the pins pair must be exactly the bound one even when the receipt says
     PASS. So `code_sha256` must equal the saved
     file's, which holds because the writer runs at the saved file's version (§3.4). For the toys the meta includes
     the lateral draws s_b and the normalization draw z.
   - **(b) The measurement's products that have a saved release file:** the central value, the 10 lateral endpoints,
     the 175 universes, and replicas 1-50. They come from ibu-chi's wrapper around the unchanged writers (ENSEMBLE
     §1). Three checks, in order:
     - **identity:** the product's role, its item (central, universe tag, endpoint, replica id), its seeds, and its
       input and configuration digests equal ibu-chi's bound roster and the pre-pilot pin manifest;
     - **the weights,** from the producer's receipt (§3.4, who checks what): ENSEMBLE §5's C-KEY, C-ROW, C-F, C-FILE,
       C-SELF, C-FLOW and C-READBACK passed. So the stored weight column, at its pilot-selected dtype, rebuilds the
       product's histogram, and a permutation of weight rows fails C-KEY, including a swap of two rows of unequal weight
       within one fine bin, which the fine histogram cannot see (a union histogram can, if the two rows lie on opposite sides of a shifted edge)
       (the row-alignment control, DECISION-20261207c `:65`). The grader verifies the receipt; it
       cannot rerun these;
     - **reproduction:** ENSEMBLE §5's C-BIND. The product's non-meta arrays equal the saved file's bitwise, with
       dtype and shape, and its meta is equal under the writer's comparator (§3.4). For the endpoints, §8's binding
       test allows the new dump digests (ENSEMBLE §8 (iv)). The float32 bounds apply to the weight column only.
   - **(c) Products with no saved file:** the tune stat ids 51-2,000, checked by A2 §4, and the measurement's
     replicas 51-2,000. Both pass the identity check of (b) against their bound roster, seeds and pins. A2's new ids'
     `pins_sha256` must equal both the bound new pins digest and that of the same tune's passing id-1 rerun (A3 §6).
     The
     measurement's replicas also pass the weight checks of (b). Both sets are reference-free, so both pass ENSEMBLE
     §0.1's C-SAMECODE, C-INPUT and C-REPEAT (its repeat coverage per node and per writer, from the class verifier's
     output), from the receipt. In both, the code digests must equal those of products of the same writer that
     passed (a) or (b), and every array is finite.
   - **The side file's meta** (§3.4) is checked against the run's pins: its `product_identity_sha256` against the
     product beside it, recomputed by the grader (C-LINK), and its code and input digests against the pre-pilot pin
     manifest, by mode: `input_manifest_sha256` is required in a reference-free member's side file and absent from a
     saved-reference member's (ENSEMBLE §0.1). The receipt's input manifest digest is checked in both modes.
   - **Provenance.** `ll5d_b.run_unfold` skips an item whose product already exists (`ll5d_b.py:309-311`). So each
     product must come from a fresh write into a new empty directory (C-FRESH, from the receipt). On a resume, an
     existing product counts only if its side file exists, its `run.json` names that product's raw sha256, the side
     file's `product_identity_sha256` matches the product, and all pass this control. Otherwise this control fails,
     with the failure rule's outcome.
   - **The side file must be the one for the product it sits beside,** as staged: its `product_identity_sha256`
     equals the grader's recomputation from that product, and the member's `run.json` names the product's raw
     sha256. A mismatch fails this control, with the failure rule's outcome.
   - Each (saved product, rerun product, side file) triple, or (product, side file) pair where nothing was saved, is
     pinned by sha256 in the inputs revision. A missing side file, a STOP.json in the accepted attempt's directory, or
     a triple or pair not on the list fails this control, with the outcome of the failure rule above (a STOP, or for
     an optional member before admission, a named omission). The records of a rejected attempt that the fetch brings
     are not inputs: the receipt names that attempt as rejected, and they veto nothing.
10. **The union grid,** rerun by the grader in two scopes: during admission, on the side files of the admission
    roster (the required inputs and every optional block still under admission); after the roster freezes, on the
    frozen roster's side files. A side file of an omitted block is not checked again. It is ENSEMBLE §5's C-UNION
    (a), at its bound. A failure's outcome is the failure rule's: for an optional member's side file before
    admission, a named omission of its block.
    - **First, the members.** `union_edges_0..4` must equal §1's union pT edges and the fine p∥, E_avail, q3 and W
      edges of `s5p_stage1_inspect.py:38-44` (ENSEMBLE §3.3). `union_xsec` (and `union_xtrue`) must be C order,
      float64 and shape (17, 16, 7, 7, 6).
    - **Parent conservation.** For every product with a side file, `union_xsec` (and `union_xtrue` where the role has
      a truth), times the union volumes and summed over each parent fine bin's daughters, must equal `xsec_flat` (and
      `xtrue_flat`) times the fine volume, bin by bin: |sum − parent| ≤ 1e-12 |parent|. The bound is the same for every
      product, whatever the writer's dtype: the side file is float64, and the product is compared as written. Where
      the parent fine bin is zero, both daughters must be exactly zero.
    - **The 16 reported cells.** The side file summed inside Ω_u on the full 16-cell map must equal the product
      summed inside Ω, cell by cell, to 1e-12 of the largest absolute cell (so a cell near zero by cancellation has a
      defined bound). It is an additional check with its own bound. Conservation does not imply it: the parent
      bounds limit the summed error by the sum of the absolute parent contributions, which can exceed a cell's
      absolute value when signed contributions cancel. It also shows a mask error.
    - **The independent published-bin check** is C-UNION (b). It needs the captured rows, so it runs in the producer
      on every side file, and the grader verifies its PASS in the receipt (§3.4).
    - **The lateral re-sum.** For each endpoint pair, the grader re-forms Δ_b^∪ from the endpoints' `union_xsec`, with
      the MINOS factor of each union bin's parent fine pT bin, and checks that it re-sums on the full 16-cell map to
      control 5's Δ_b, to 1e-12 of the largest absolute entry of that Δ_b (ENSEMBLE §5's C-LAT). Δ_b is formed in
      step 3 of the order, before this check.
    - Parent conservation and the 16-cell check cannot see weight moved between the two daughters of a split bin;
      C-UNION (b), the producer's independent published-bin histogram, tests the split. So the wrappers' package must
      include an independent event-level histogram of the daughters, before production. It runs on one pilot product
      for each distinct extraction path: each `ll5d_b` role that writes a truth, the stat role, each calibration
      writer, both paths of `pvl_unfold` (the signal-only closure path if its products are made, and the refined
      C_model path), and the measurement's central, replica, universe and lateral products.
    - **The same pilot reproduces one A7 `f4` file of each recorded `s5p_nullexp.py` version** (`ac929ea7…` and
      `4cfed582…`), each with its side file and its daughter histogram, before production. A version with no
      passing pilot file is a STOP for its files.
    - **The row source.** For each pilot path, an independent script rebuilds the rows of each array from the source
      pinned before the pilot (§3.4) and must match the side file. A deliberate wrong-source substitution (for an LL5D
      toy, the nominal truth in place of its nature's) must fail it.
    - **A row at a shifted edge.** The pilot includes a row whose float32 pT lies on one side of 0.075, 0.325 or
      0.475 GeV and whose jittered pT lies on the other. Its stored daughter must be the one its unjittered
      coordinate gives (§3.4).
    - **The within-cell correction** at the three shifted pT edges (DECISION-20261207c `:64`; LIMITATIONS-TABLE.md row
      B12, `:143`) is the pilot's own separate measurement, with its own record: φ_f's change between neighbouring pT
      cells at each of the three edges, and, in one pseudo-experiment, each sliver pair's unfolded-to-true ratio
      against its unsplit parent cell's. The pseudo-experiment is chosen, and recorded in the pre-pilot pin manifest,
      before its sliver ratios are seen. C-UNION (b) can reject a changed split of the same captured rows, but neither
      it nor conservation can test whether the parent's correction is uniform inside the cell. It qualifies no
      verdict here, and is printed beside M224-pub.
11. **The seed control on every grid.** At each tune, the central unfold's `xsec_flat` must equal the seed-45 unfold's
    bitwise inside Ω, and its `union_xsec` must equal theirs bitwise inside Ω_u. This covers every binning's
    projection, which `remade`'s 16-cell check (`ll5d_b.py:431-433`) does not. A failure is a STOP, like every other
    control.

**The order.**
1. The receipts and class verifier outputs that name attempts are authenticated (the failure rule (i)); a failure
   on one assigned to an optional block is that block's, at step 3. Then rejected attempts' records are set aside;
   control 1 (a) (the required inputs, the common references included) and control 2 (the maps). Before the support receipt is
   committed, a pseudo-experiment file is read only as bytes, for its sha256; no array in it is decoded.
2. Control 3 (the support reproduction) and §2.3's indexer check (the union indexer with the fine edges equals
   `fine_index` on every row). Only then is the support receipt written and committed, with the stream roots of
   §4.3.
3. The model-spread class's C-COMPLETE PASS is checked (§3.5); its failure is a STOP. The optional rosters are
   resolved, with control 1 (b) and every other acceptance check of each optional member (§3.5), and the NuWro
   products by control 1 (c), whose saved pair passes its pins and schemas before it is selected. The grading
   roster is then frozen. Control 1's schema check on the required saved-only references. Control 5 (b)'s reference Δ_ref and the frozen ε_b are formed from the saved endpoints and
   S1, and the endpoint check runs. Then the required members' receipts are verified against both manifests (§3.4),
   and controls 9 and 10 run on the frozen roster: every required input triple and pair, and each kept optional
   block's, re-run in this pass. No matrix or residual uses an input
   before it passes.
4. Control 11, once per tune and grid, on the two authenticated seed roles.
5. Every input is projected at every binning: on the support-masked U for grading, and on the full 16-cell U for
   controls 4, 5 and 7. Control 6 checks finiteness, signs and denominators on the projections, before any division.
   Control 6's denominators are also checked on the full 16-cell cells wherever controls 4, 5 and 7 divide, even in
   a cell that support excludes from grading. Then the data band and each C_T are built for both branches, with
   controls 4, 5 (a), (c) and (d), and 8, and steps 2-5 of §4.6's sequence freeze the reference probabilities and
   the simulated-matrix probabilities with their divisors. The probabilities, divisors, matrices and sha256s that
   exist are written and committed, with the reason for each reference or simulation that was skipped. No toy error and
   no residual has been formed.
6. Control 7 forms the 16-cell residuals of the CAL-CLOSURE files, on the full 16-cell U.
7. Only then is any residual formed for grading, at any binning. The zero-spread edge cases of §4.6 apply here.
   After scoring, step 6 of §4.6's sequence forms the tails.

## 7. The plan after binding

### 7.1 The staging connect, its own fenced package

- **What:** the 1,919 saved files of §3.3, 2,091,802,511 B. They are the same-seed references, the support input and
  S1's assembly.
  - From `mnv-at-risk-20261111`: F0 rows 1-4 out of `f0b.tar`; `central.tar`; 30 of `cstat.tar`; 6 of `cpl.tar`;
    and `of_inputs_5d.npz` out of `shared_inputs`. These groups are tar-verified, not re-read member by member.
  - From `mnv-ll5d-unfolds-r2-20261116`: `toys.tar` and `null_roles.tar`, every member re-read.
  - From `mnv-rsn-inputs-20261111`: the four C_model unfolds, every member re-read.
  - From scratch: `s1_assembly.npz` at `/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in/s1/`
    (`fd/receipts-1b/staged/stage1/connect34/stat-before.txt:928`), hashed against its pin (§3.3) before it leaves
    NERSC.
- **A second fetch** brings the reruns' products and side files after they are made, with every member's receipt
  and `run.json`, any STOP.json, and each class verifier's output (§3.4). It is part of the same package if they exist
  at binding, and its own package otherwise.
- **How:** htar extracts to scratch, never to CFS. Each staged file is hashed against its pin before it leaves NERSC.
  It is hashed again on arrival.
- **Fence:** cov2d's fence and ack, and the director's GO, come before the connect.
- **Its package** holds the driver, its tests and a second-family read. Its sha goes to the director before it runs.

### 7.2 The grading tool

- `nd-unfolding/v2_f2d_grade.py`, with tests on synthetic fixtures. Size and power are tested separately.
  - Size: null fixtures give a FAIL rate no higher than the declared level.
  - Power: a planted bias well above the resolution gives FAIL; planted under-coverage gives FAIL.
  - A non-positive σ_T,m gives an ungradable coverage bin: INCONCLUSIVE when no other bin is rejected, and FAIL when
    another, valid bin of the family is rejected (§4.6). Likewise an unresolved closure bin gives INCONCLUSIVE alone,
    and FAIL beside a rejected closure bin, whose test still runs.
  - The diagnostics: an empty simulated average is omitted with divisor 0; an ineligible or INCONCLUSIVE joint family
    omits only the joint diagnostics, and the per-bin path still runs where a bin is gradable; with no gradable bin
    there is no marginal reference and no per-bin diagnostic; a zero diagonal of C_T leaves the other bins' reference
    unchanged.
  - The optional rosters: an absent, a partial and a failed optional block each give a named omission and no STOP;
    so do an optional member whose run record belongs to another attempt and one whose class verifier fails. A
    failure in a kept block after resolution gives a STOP. A model-spread class failure is a STOP; a NuWro rerun that
    fails admission brings in the saved pair; a saved NuWro file that then fails its pin or its schema omits the
    NuWro lines. A corrupt digest in an optional member gives a named omission at step 3, not a STOP at step 1, and
    so does an unlisted or doubly listed file of an optional block. A missing optional receipt beside a failed
    attempt's record of the same member omits that block. A fetched record that a receipt names as a rejected
    attempt's is set aside; an unlisted file identified with the required inputs, or with nothing, is a STOP. ε_b
    recomputed by the grader that differs from the pinned value is a STOP. A comparator key-path mismatch, a failed
    resume and a missing class verifier output each omit an optional block before admission, and each is a STOP on
    a kept input. Control 10 does not check an omitted block's side file again. A production toy's receipt whose
    C-SURR verdict uses a τ other than the pinned final τ is a STOP.
  - The union side files: a row at a float32 coordinate within half an ulp of a union-only pT edge is placed by its
    unjittered coordinate; a parent-conservation miss above 1e-12, a wrong edge member, and a side file paired with
    another product's identity are refused.
  - The receipts: a missing, unpinned or non-PASS producer receipt is a STOP; so is a correctly hashed product and
    side file with a receipt from another run (another roster entry or raw sha256). Inside an optional block's
    resolution, each of these is a named omission instead: a missing receipt, a wrapper STOP.json, invalid side-file
    contents, each in its own fixture, and a later failure of a kept member, which is a STOP.
  - Control 5: on synthetic S1 inputs, the tool's build equals `remade`'s; with ε_b frozen, a grading path that
    reverses an endpoint order fails the endpoint check; a vanished block passes only with an exactly zero 16-cell Δ_b, and fails with any non-zero entry; the tool's
    C16 surrogate equals `fd_1b_score.surrogate`'s, called with LL5D's `rm["deltas"]`; an isolated band whose pivot
    entry is negative, with a visible shift, passes only with ε_b = −1; and the union path of 5 (d), on union
    ingredients whose transfer ratio X̂_T / F differs between the slivers of one cell, passes, while the same
    ingredients transferred before projection fail, with the change built not to cancel inside the cell; on the
    union path, an isolated negative-pivot band passes only with ε_b = −1, and a distinguishable tune truth in
    place of x̂_T^∪, or another data central in place of f^∪, fails.
  - K = 0 builds no grading matrix; K = 1 grades a 1 × 1 matrix when its bin is gradable, and gives INCONCLUSIVE
    with no reference when it is not; a non-finite built or simulated matrix is a STOP;
    an all-zero C_T gives an INCONCLUSIVE per-bin coverage family with no reference drawn.
  - Control 9 (a): a correctly relocated `ll5d_b` rerun (the exact pins pair, relocation verdict PASS) passes; the
    same pins substitution without a PASS relocation verdict is a STOP; so are a wrong pins pair with a receipt that
    says PASS, and a rerun missing a per-run key its reference holds; an authentic product and receipt with a run
    record from a different attempt is a STOP; a rejected attempt with a STOP.json followed by a valid accepted retry
    passes; and class evidence for the same roster from a different set of attempts or nodes is a STOP.
  - The sequence of §4.6: a family with a gradable marginal bin and an existing joint family that fails a matrix gate
    grades the per-bin family, gives a joint INCONCLUSIVE, and computes neither q(T) nor a joint diagnostic.
  - Each conditioning rule: no family when its first condition fails; INCONCLUSIVE when another condition fails.
  - The family list and its union bound follow from K, n and N alone, for every binning.
  - The inverse-bias factor (N − 1) / (N − K − 2) is reproduced by simulation within its Monte Carlo error.
  - The per-bin path: its contents equal `fd_1b_null.null_contents`' `p_cell` for the same seed where that function
    runs, and it runs at K = 1 when its bin is gradable. The joint content equals `null_contents`' joint content. The estimation-noise
    diagnostic tends to the fixed reference when N is very large.
  - The plug-in test's size: sets of 300 toys drawn from the additive model with C_T exact give a FAIL rate no higher
    than the level within Monte Carlo error, with the true content chosen so that the threshold count sits at, just
    above and just below a count boundary.
  - The diagnostic's tail: for sets that share one estimated covariance, its distribution is compared with its own
    discrete reference distribution, not with a uniform one. The Monte Carlo precision of the tail is checked near
    the printed values.
  - The union indexer, built from edge arrays, reproduces `fine_index` row by row on the fine edges.
  - Holm's procedure matches an independent implementation. The t, F and binomial p-values match scipy.
  - The support boundary at 1000, Ω's corner, each binning's map, the lateral sign, every edge case and every
    control's refusal.
- Mutants: each rule dropped or loosened must be killed by a test.
- A second-family read of the code. The code's sha goes to the director before it runs.
- A separate support script runs first, on the simulation file only (§2.3).

### 7.3 The read-out order

1. The support receipt is committed. Then step 5 of §6's order commits its complete record in the receipt folder:
   the probabilities, divisors, matrices and sha256s that exist, and the reason for each reference or simulation
   that was skipped. That record exists even when no matrix is drawn. Scoring starts only after that commit.
2. One run of the grading tool, both branches. Its output is committed unread.
3. **The director reads first:** the control lines, then the table of verdicts, binning by binning (at most 408
   primary, by §4.6).
4. A second-family reader checks the readout against this declaration.
5. Only then are the per-cell numbers and the printed-beside outputs read.
6. Any wording is Joseph's decision. Nothing goes into the note before it.

## 8. Cost

- **Connects:** one staging connect (§7.1). It may run as two sessions, stage-and-hash then fetch, under one GO.
- **NERSC compute for this study:** 0 node-hours. htar and hashing only.
- **The reruns' compute belongs to the wrapper packages.** For orientation, at the recorded 0.028559 GPU node-h per
  unfold (`state/gpu-timing-20261023/REPORT.md:70`), the `ll5d_b` wrapper's 1,654 toys and null roles are about 47
  GPU node-h. They already include the 100 tune stat ids 1-50, so A2's added work is the 3,900 ids 51-2,000, about
  111 GPU node-h **(arithmetic)**. A toy unfold with resampled MC
  weights may cost more than that record's unit.
- **Laptop:**
  - support from 32.8 million simulation rows: a few minutes;
  - the matrices, the fixed references (2,000,000 vectors) and the diagnostics (1,000 matrices × 20,000 vectors),
    per binning, tune, reading and branch: one to three hours;
  - grading at 17 binnings: about two hours per branch, scaled from rev 6's one hour at eight binnings (no measured
    basis). The required products before side files are 7,964: the toys, null roles, tune stat replicas and
    calibration files of §3.5 are 5,774 (1,200 + 454 + 3,900 + 220), and the measurement's and C_model products
    2,190 (1 + 2,000 + 175 + 10 + 4), most of about 0.5 MB;
  - the mutation campaign: a few hours. It goes to the director first.
- **Disk:** about 2.1 GB staged, plus the outputs.
- **Tokens (my estimate):**
  - this declaration and its reads: 0.7 million;
  - the tool, its tests, mutants and read: 1.8 to 2.8 million;
  - the staging package and the connect: 0.8 to 1.2 million;
  - the two read-outs: 0.3 million;
  - **in all, about 3.5 to 5 million.**
- **Hours (my estimate; no measured basis):**
  - machine: the staging connect about 1 h; laptop grading about 2 h per branch; the mutation campaign a few hours;
  - lane-hours at gates: the tool, its tests, mutants and read about 10 to 16; the staging package and its read about
    6 to 8; each read-out about 2;
  - waiting: the binding, cov2d's fence and the GO before the connect; for branch N, the ensemble and the 2N unfolds
    at the tunes.

## 9. Searches

All at main `c539875867909e222510852ed131d202ec67ba0a`.

1. **A completed or declared test of this kind**, in `docs/orchestration/CATALOG.md`, `OUTCOME*` and `DECISION-*.md`
   (289 files): (closure|coverage) within 80 characters of (fine-2D|fine 2D|fine two-dimensional|205 cells|224
   cells|14 × 16|65,856|fine grid|fine-grid|fine muon|fine-binned|projection|projected), either order. It found 10 lines.
   - CATALOG.md:286 and DECISION-20261207-joseph-fine-grid-replica-release-scope.md:7, :44-46 are the decision.
     Line 7 records Joseph's question. Line 27 records that closure and coverage are on record only at the 16 cells,
     and lines 44-45 carry the scoped searches.
   - CATALOG.md:577, :700 and :701 (line numbers at the search's commit) carry the word "projection" or "projected"
     in a dry-run or node-hour line: line 577 a projection gate, lines 700 and 701 a cap with a projected
     node-hour figure.
   - DECISION-PACKET-20260918-scalar5d-publication-blockers.md:37 says what an earlier covariance did not license.
     Its line 517 is a proposed support fraction.
   - None is a completed or declared closure or coverage test at this binning.
   - **Re-run at main `a08982da`** (291 files): 14 lines. The four new ones are CATALOG.md:287 and
     DECISION-20261207b:36, which record the decision that orders this test, and DECISION-20261207c:61 and :103, a
     choice-sheet line (row A6, §10 item 6) and a list of inherent limits. The other ten are the lines above, three
     CATALOG lines moved by two. Still none is a completed closure or coverage test at this binning.
   - Search: (closure|coverage) within 80 characters of (fine-2D|fine 2D|fine two-dimensional|205 cells|224 cells|14 × 16|65,856|fine grid|fine-grid|fine muon|fine-binned|projection|projected) (CATALOG.md, OUTCOME*, DECISION-*.md) @ c539875867909e222510852ed131d202ec67ba0a: 10 lines, none such a test.
2. **The same pattern in the note** (`docs/analysis-note/**/*.tex`, 56 files). It found 13 lines.
   - `sec5_xsec.tex:159` concerns central values formed on MINERvA's published muon grid. It says they have "not
     been tested for closure at that binning". That grid is now M224-pub on the list. The note is not edited.
   - `sec3_strategy.tex:180` and `records_noteapp_statmethods.tex:336` are source comments on the 2D result's 205 bins.
   - The others are other studies' projections (16-cell, (E_avail, W), PET) or the results index.
   - None is a test of this kind.
   - Search: the same pattern (docs/analysis-note/**/*.tex) @ c539875867909e222510852ed131d202ec67ba0a: 13 lines, none such a test.
3. **Support numbers per fine muon cell**, in the same files plus the note (345 files): (support|supported|
   expected_reco_signal|truth_selected|truth_sel) within 100 characters of (fine muon|14 × 16|224|C6|fine-2D|205
   bins|205 cells), either order. It found 2 lines, CATALOG.md:463 and :476. Both are the V-HALF-R design, whose
   build did not run (§2.3).
   - Search: (support|supported|expected_reco_signal|truth_selected|truth_sel) within 100 characters of (fine muon|14 × 16|224|C6|fine-2D|205 bins|205 cells) (CATALOG.md, OUTCOME*, DECISION-*.md, docs/analysis-note/**/*.tex) @ c539875867909e222510852ed131d202ec67ba0a: 2 lines, the V-HALF-R design only.

## 10. Left to the director

1. **The A7 sets.** A separate declared design could use the 8,323 nuisance-drawn files. It could measure the A7
   nuisance scatter, the offsets and the response to the six power alternatives at the muon cells. F0's offset
   correction for the alternatives failed its control at the 16 cells (`FD-F0-REPORT.md:36-40`). Carrying that
   correction to the other binnings would first need its own justification there. It would add 1.5 GB of
   staging. **I recommend leaving it out of this study.**
2. **A CATALOG row.** None is added, because the decision bars any statement that the test is under way. The director
   decides whether a row for a draft declaration fits that bar.
3. **Who reads the verdict table first** (§7.3). It is the director, unless the director names another reader.
4. **The list of binnings** (§2.4). Joseph may add or remove one before binding. The level follows as 0.01 / L.
   A pT projection on MINERvA's edges would be one possible addition.
5. **The level.** I chose 0.01 / L per family so that the primary union bound (the `minus2` and calibration
   families) over the whole list stays near rev 2's 0.17 for one binning (0.20 here, at the 340-family primary
   ceiling before branch N). The cost is resolution: at a fine muon grid, a
   bin under-covering at 0.60 is caught 6 % of the time, against 16 % at 0.01 **(exact binomial, arithmetic)**. The
   other choice is 0.01 per family, whose union bound over the same ceiling is 3.40, so it gives no bound at all once
   capped at one. I recommend 0.01 / L.
6. **Row A6 of DECISION-20261207c** takes its default, yes: "Add the joint (available energy, W) and other hadronic
   2D projections to the declared binnings, and rerun the injection closures". **DONE in rev 7 for the projections,
   by the director's rule of 2026-12-08** (§2.4): the nine pairs that hold a hadronic observable, so L = 17. The
   injection closures are outside this declaration (Scope, at the top).
7. **The union-grid transfer of the lateral surrogate. DONE.** This lane ruled on 2026-12-08, under ENSEMBLE §10,
   for the transfer after projection at each graded binning with the central unfold at T, which is LL5D's bound call.
   The director endorsed it, and ENSEMBLE revision 4.1 §3.3 states it with C-SURR as a gate. Its equality with LL5D's
   surrogate at C16 is tested, not argued: on the strict S1 inputs (control 5 (c)) and on the union side files
   (control 5 (d)), with LL5D's sign, which ENSEMBLE revision 4.2 §3.3 states (§3.4).

## 11. Revisions

### In rev 16

Rev 15 (1ff56327) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T05:28Z to 05:31Z) against ENSEMBLE revision 4.2.
VERDICT REVISE, with no BLOCKER, 3 MAJOR and 2 MINOR findings, all in this declaration's scope. It marked rev 14's
findings 3, 4 and 6 FIXED, and 1, 2 and 5 PARTLY. Under the director's review cap (2026-12-08), this was the last full
read: every finding is fixed in this one commit, with no re-read. `DISPOSITIONS-rev15-read.md`, beside this file, lists
each finding, its fix and the lines changed. In short:

1. MAJOR, the C-SURR pilot gate. The data central is a separately fenced capture run. The pre-pilot manifest fixes the
   operands' identities, ε_b, the comparison and the initial τ; an excess is a pilot measurement pending the final τ,
   recorded before production, under which the saved evidence is evaluated again; a failed prerequisite or final
   comparison is a STOP. The reference-free leg gates reference-free production.
2. MAJOR, the failure rule. Receipts are authenticated through the receipt manifest before any record is set aside,
   and only a receipt of the same member names a rejection. The NuWro files, the 2 saved ones included, belong to
   rule (iv), which takes precedence. The second pass of controls 9 and 10 names the frozen roster. Only a STOP
   refuses.
3. MAJOR, controls by mode. ENSEMBLE §6's list applies to pilot members; production takes its mode's controls plus
   the mode-free ones. C-DRIFT goes with C-BIND / C-RERUN. Both reference-free replica sets pass C-SAMECODE, C-INPUT
   and C-REPEAT.
4. MINOR. The exact-zero check of a vanished band's Δ_b is this declaration's own; `fd_1b_score.py:176-178` checks the
   outer product (rev 15's §11 entry below overstated that source). A band with no ε_b contributes zero.
5. MINOR. The row swap is of unequal weights. Only conservation and the 16-cell check are blind to a moved split;
   C-UNION (b) tests it.

### In rev 15

Rev 14 (760f3339) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T05:15Z to 05:18Z) against ENSEMBLE revision 4.2.
VERDICT REVISE, with 1 BLOCKER, 1 MAJOR and 4 MINOR findings, all in this declaration's scope. It marked rev 13's
finding 5 (modes) FIXED, and 1-4 PARTLY. Each rev 14 finding and its fix:

1. BLOCKER, the C-SURR pilot. §3.4 now applies C-SURR to toys only (pilot member 8 and the production toys); the
   central-at-T role supplies an operand. The pilot toy's comparison requires the authenticated central-at-T, data
   central and 10 endpoint side files, made in a stated order (the main pilot, then the central value and the
   endpoints, which §8's binding runs may capture, then LL5D's pilot part). A discrepancy above 1e-12 leads to a
   re-declared τ before production, under which the pilot comparison is evaluated again and must PASS. The same τ
   is pinned for production receipts and grading.
2. MAJOR, failure ordering. §6's failure rule is now ordered: receipts and class outputs that name attempts are
   authenticated before any record is set aside; required inputs, shared prerequisites and unassigned files STOP;
   an ordinary optional block's failure during admission omits it, its class verifier's output being evidence it
   owns; NuWro failures after the model-spread PASS go to the saved-pair check; after the freeze, a kept input's
   failure STOPs. Controls 1, 9 and 10 and the comparator report to it. Control 10 has two scopes, the admission
   roster and the frozen roster.
3. MINOR, lateral wording. Branch N's line names LL5D's saved null roles. The F-and-endpoints table labels the strict
   and union rows. §3.4 separates C-LAT (endpoint order), the outer product (reversal-invariant) and the signed
   checks (the sign). One vanished-band rule, exact zero by `lateral_deltas`' comparator (`fd_1b_score.py:176-178`),
   holds in §4.4, control 5 (b) and the fixture.
4. MINOR, read-out order. §7.3 commits step 5's complete record, skip reasons included, before scoring.
5. MINOR, controls by mode. §3.4 assigns C-BIND / C-RERUN to saved-reference members and C-SAMECODE, C-INPUT and
   C-REPEAT to reference-free ones (ENSEMBLE §0.1, lines 87-92 and 117-139). No extra repeat obligation is laid on
   saved-reference production; the class verifier's per-node coverage covers reference-free members.
6. MINOR, overstatements. A within-fine-cell row swap is invisible to the fine histogram only. Control 10's 16-cell
   comparison is an additional check with its own bound.

### In rev 14

Rev 13 (0432c319) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T05:08Z to 05:12Z) against ENSEMBLE revision 4.2.
VERDICT REVISE, with 2 MAJOR and 3 MINOR findings, all in this declaration's scope. It marked rev 12's findings 2
(the side-file contract), 3 (the sign before the pilot) and 6 (attribution) FIXED, and 1, 4 and 5 PARTLY. Each rev 13
finding and its fix:

1. MAJOR, failure outcomes. §6 opens with one failure rule: required inputs, shared prerequisites and unassignable
   files STOP; an optional member's failure before admission omits its block; rejected attempts' records are set
   aside; a kept member's failure STOPs; NuWro follows §3.5. §3.4's STOP.json rule, §3.5, control 9 and control 10
   cite it.
2. MAJOR, one C-SURR rule. §3.4 states the per-toy comparison once, for producer and grader, with τ = 1e-12 at the
   start and the scale named. A τ that ENSEMBLE re-declares before production replaces it for both. The operand checks
   keep their own thresholds. Controls 5 (c) and (d) cite it, and the pre-pilot pin manifest lists signed C-SURR for
   the `ll5d_b` members.
3. MINOR, the sequence. Step 1 names both count gates. The closure ledger is independent of the coverage branch. The
   pre-scoring commit records what exists, with reasons for what was skipped. "Before any pseudo-experiment array is
   decoded" is used throughout.
4. MINOR, strict inputs. The input table and control 5's operand list name LL5D's saved null roles and saved toys.
   The ordered-difference, outer-product and signed checks are told apart, and rejection is stated against the
   tolerances.
5. MINOR, modes. The retained LL5D toys and null roles, and the other products with saved files, are saved-reference;
   the new tune and data replica ids are reference-free.

### In rev 13

Rev 12 (1344a19e) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T05:01Z to 05:05Z). VERDICT REVISE, with no
BLOCKER, 3 MAJOR and 3 MINOR findings, all in this declaration's scope. It marked rev 11's findings 3 (whole-class
evidence) and 5 (references) FIXED, and 1, 2 and 4 PARTLY. ENSEMBLE revision 4.2 (`94564ffe`, PR #1842) was pushed
after the read: it states LL5D's signed lateral form in §3.3 and §5, worded as this lane proposed. Each rev 12
finding and its fix:

1. MAJOR, optional intake. Each fetched file is identified with an optional block or with the required inputs. A
   block-local failure (listing, count, digest, an unnamed record) belongs to that block's admission. Only a failure
   identified with the required inputs, or with nothing, is global. The saved NuWro pair passes pins and schemas
   before it is selected, and the later schema check covers required references only. Fixtures were added.
2. MAJOR, the side-file contract. `input_manifest_sha256` is required in reference-free side files and absent from
   saved-reference ones, as ENSEMBLE §0.1 states. The receipt binds the input manifest digest in both modes.
3. MAJOR, the sign before the pilot. ε_b and the vanished-band list are computed by the reference script and pinned
   in the pre-pilot pin manifest. The producer uses them at the pilot and in production, and the grader recomputes
   them and requires equality. The 4.1/LL5D difference is qualified for vanished bands. ENSEMBLE 4.2 now states the
   signed form.
4. MINOR, strict inputs. Control 5 (a)-(c) take saved files only, LL5D's saved toys and null roles included. The
   substitution checks are described as detecting changes above the tolerance.
5. MINOR, the sequence. The receipt holds both ledgers. Steps 2-5 are coverage's, and joint closure gates after its
   residuals. No simulated matrix is drawn when neither diagnostic can use one. The repeated K = 1 fixture is
   qualified. Before the receipt, no pseudo-experiment array is decoded.
6. MINOR, attribution. The signed receipt obligation is this declaration's. ENSEMBLE §5 gives the per-toy
   comparison, and §3.3 the run record's verdicts.

### In rev 12

Rev 11 (034ac4f7) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T04:53Z to 04:56Z). VERDICT REVISE, with 1
BLOCKER, 3 MAJOR and 1 MINOR findings, all in this declaration's scope. It marked rev 10's findings 4 (branch N and
the comparator) and 5 (the period-truth identity) FIXED, and 1, 2, 3, 6 and 7 PARTLY. Each rev 11 finding and its fix:

1. BLOCKER, the lateral sign in C-SURR. ENSEMBLE §3.3's formula takes the endpoint-ordered difference with no sign;
   LL5D's `rm["deltas"]` makes the pivot entry positive. §3.4 now binds LL5D's sign, ε_b, for every surrogate, the
   producer's C-SURR included, and records ibu-chi's report that today's five pivots are positive, with the signed
   form queued for ENSEMBLE's next revision. C-LAT stays on the endpoint-ordered difference. 5 (d)'s fixtures add a
   negative-pivot band, an early transfer that does not cancel, and substituted centrals. The strict checks (a)-(c)
   are now told apart from (d), which reads new side files and can fail on them.
2. MAJOR, phases. Control 1 runs in phases. Rejected attempts' records are set aside first. Required files and
   common references are checked at step 1, optional members inside their admission at step 3, and the NuWro files
   after the model-spread class PASS. The saved NuWro pair is used only if both pass pin and schema. Saved-only
   inputs need no class. Fixtures were added.
3. MAJOR, whole-class evidence. The class verifier's output covers the whole class, and each staged member's receipt
   is matched to its entry there. A smaller staged subset is expected. A mismatch takes the member's admission rule.
4. MAJOR, timing. The support receipt records only the ledger of families; matrix gates decide later whether a
   statistic is computed. Steps 2-5 of §4.6's sequence freeze probabilities before any toy error, and step 6 forms
   the tails after scoring. With no gradable bin there is no marginal reference or diagnostic. A zero diagonal fails
   the correlation gate before any division. The K = 1 and diagnostic fixtures are qualified.
5. MINOR, references. The meta check's scope is stated, and the all-row binning is attributed to `FD-PLAN.md`. The
   exact S1 path is cited from `fd/receipts-1b/staged/stage1/connect34/stat-before.txt:928`.

### In rev 11

Rev 10 (73a26144) was read by codex-school2 (gpt-6.2-sol, 2026-12-08), against ENSEMBLE revision 4.1, A2 rev 4.2 and A3
rev 3. VERDICT REVISE, with 1 BLOCKER, 5 MAJOR and 1 MINOR findings, all in this declaration's scope. Of rev 9's eight
findings it marked 1 FIXED and 7 PARTLY. Each rev 10 finding and its fix:

1. BLOCKER, the union-grid surrogate. Control 5 (d) runs the grading path on the union side files at the 16 cells and
   compares it with `fd_1b_score.surrogate` on LL5D's operands at 1e-12. It checks each union term against its strict
   counterpart first, the data central through S1's digest. The producer's C-SURR and the grader's check are both
   required. A fixture makes a transfer before projection fail. 5 (c) stays as the strict-input check.
2. MAJOR, optional admission. Resolution now runs every acceptance check of an optional member: its receipt against
   both manifests, and its class verifier, including the period truths' verifier. The model-spread class PASS is a hard
   prerequisite. A failing NuWro rerun brings in the saved pair, and a failing saved file omits the NuWro lines.
   Control 1's missing-file rule and the order follow.
3. MAJOR, the accepted attempt. Control 9's STOP.json rule is the accepted attempt's. A rejected attempt's records
   veto nothing. The class verifier binds the accepted attempts it covered, and the grader requires them to equal the
   receipts'. Fixtures were added.
4. MAJOR, branch N and the comparator. Branch N's ids 1-50 reproduce under control 9 (a), not as whole files. Per-run
   keys must be present on both sides; A3 rev 4 made that rule symmetric. A wrong pins pair fails even with a PASS
   receipt. The new ids' pins digest equals both the bound one and the id-1 rerun's.
5. MAJOR, the period-truth identity. `product_identity_sha256` keeps the `npz` path, and removes only the per-run
   fields. The path exemption is the saved-reference comparison's only.
6. MAJOR, the numerical sequence. §4.6 states it once, in six steps: ledger, C_T, marginal reference, joint gates,
   diagnostic, printed tails. §4.3, the omission rule and the order cite it. A fixture was added.
7. MINOR, references. Configuration (e) has trees with at most 8 and 31 leaves (`s5n_pseudo.py:60`,
   `s1_assemble.py:194-208`), not a depth. The X01 claim cites `fd_1b_score.py:163-166` too, and the strict operands
   cite `ll5d_b.py:678`. The blob's commit attribution is stated as this lane's lookup. The reader also suggested
   citing the REGRADE declaration for `s1_assembly.npz`'s historical path. That file is outside this lane's read
   scope. The path stays cited from `FD-1B-MODED-DECLARATION.md:330` and `ll5d_b.py:484-485`, and the digest from
   §3.3's pin.

### In rev 10

Rev 9 (ea925f30) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T04:17Z to 04:23Z), against ENSEMBLE revision 4.
VERDICT REVISE, with 1 BLOCKER, 5 MAJOR and 2 MINOR findings, the last of them in the inputs revision's scope only. Of
rev 8's eight findings it marked 1 FIXED (the added binnings) and 7 PARTLY. ENSEMBLE revision 4.1 (`ebb37a1a`, PR
#1842) was pushed during the read; it states this lane's lateral-transfer ruling with C-SURR, and the director's
per-run list ruling. Each rev 9 finding and its fix:

1. BLOCKER, control 9 (a) against the comparator. 9 (a) now invokes the bound writer-and-role comparator: the one
   per-run list, the declared path treatments, and the `ll5d_b` pins pair only with a PASS relocation verdict.
   Fixtures test both.
2. MAJOR, the receipts. The receipt names the accepted attempt and binds its run record and outcome, and for `ll5d_b`
   A2's exit verdict and A3's relocation verdict. The class verifier binds the repeat coverage ENSEMBLE §0.1
   requires. A STOP.json vetoes only the accepted attempt. A run record from another attempt is a STOP, with a
   fixture.
3. MAJOR, optional resolution. It runs after control 1, control 2 and the support receipt, and then freezes the
   grading roster. The model-spread class's PASS is required, with the NuWro pair inside it, and the NuWro grader-side
   checks follow the optional rule. The period truths join the C_PL,5D roster, with an assigned verifier.
4. MAJOR, control 5. An independent reference script forms Δ_ref and freezes ε_b; the grading code's Δ_b is checked
   against it. 5 (c) names its operands and scale, and is ENSEMBLE's C-SURR. Its reference takes LL5D's own
   `rm["deltas"]`, as ibu-chi's ENSEMBLE read 5 asked, so a sign convention that differs from `remade`'s fails. The
   C16 claim is scoped to the strict S1 inputs.
5. MAJOR, side-file rules. A2's "C-F bound" is ENSEMBLE §5's C-UNION (a), which governs. The column dtype is the
   pilot's choice throughout. The period-truth writer's identity, readback and receipt are stated, with no weight
   column. The B12 sentence is corrected.
6. MAJOR, numerical paths. A non-finite simulated or built matrix is a STOP, and a zero simulated diagonal leaves its
   bin. An all-zero C_T gives INCONCLUSIVE with no reference and no `check_matched` call. q(T) is computed only where
   a joint family is eligible. Fixtures were added.
7. MINOR, citations. `ll5d_b.py:484-485`, `:489` and `:484-490`, and `fd_1b_mc.py:728-738` (rev 9 misread its
   own slices). The truth-writer lines and the period invocation are cited. The blob's provenance is stated.
   Configuration (e) is defined from `FD-PLAN.md:132-133`. §0 separates the three kinds of PASS. The B12
   pseudo-experiment is chosen before its ratios are seen.
8. MINOR, inputs revision only. `make_inputs.py`'s descriptions of the saved C_resp and C_PL,5D files now name the
   fine-grid data bands too, and INPUTS.tsv is regenerated (roles and counts unchanged).

### In rev 9

Rev 8 (868ddcc2) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T04:02Z to 04:07Z). VERDICT REVISE, with 2
BLOCKER, 5 MAJOR and 1 MINOR finding. Of rev 7's eight findings it marked all 8 PARTLY. The director ruled on
2026-12-08: the receipt's field list is bound in the inputs revision's pre-pilot pin manifest, and this declaration
states only the obligations; one list of per-run fields, in that manifest, carrying ENSEMBLE §5's six; and the C16
match of the lateral transfer needs a test. The binding bar is ACCEPT WITH MINOR, or REVISE with every open item in
the inputs revision's scope. Each rev 8 finding and its fix:

1. BLOCKER, the grader's inputs. Each member's receipt names its roster entry and binds the observed role, item,
   seeds, configuration, code set, input manifest digest, raw product, identity, side file, table, column, repeat
   witness and control verdicts. Which producer controls apply is pinned per role. Column C-LINK, C-INPUT and
   C-SAMECODE are the producer's. The second fetch stages the receipts and run records. A receipt from another run
   is a STOP, and has a fixture.
2. BLOCKER, the imports. One per-run list in the pin manifest, with ENSEMBLE's six. A2 rev 4.2 §4 and A3 §6 cite it.
   The `ll5d_b` pin change is the exact old-to-new pair after A3 §6's relocation check. The side-file link is
   `product_identity_sha256` in both A2 rev 4.2 and ENSEMBLE. The side-file meta carries `input_manifest_sha256`.
   New members take their class's selected code set. The pilot's float64 column fallback is honoured. C-COMPLETE's
   class scope is separated from the grader's subset. The pilot import is scoped to the 135 MeV legs, with the
   reference-free `135` member. ENSEMBLE §7 items 5 and 6 are imported.
3. MAJOR, the union checks. The pilot rebuilds each path's rows from the pinned source, and a wrong-source
   substitution must fail. B12's two quantities are stated. The shifted-edge row crosses a union-only edge under
   jitter. Each tolerance has a stated scale and zero rule. A zero parent gives zero daughters by construction.
4. MAJOR, control 5's sign. ε_b is frozen in step 3 from S1 and the ordered saved endpoints, and grading reads it.
   The vanished block has a zero-Δ check with no ε. The MINOS path names `x01_scale`'s flux check and the release
   manifest's role. Control 5 (c) tests the C16 surrogate against `fd_1b_score.surrogate`. The graded C16 path is
   not claimed to reproduce `remade`; its operand differences are printed.
5. MAJOR, optional blocks. One resolution rule runs every per-file check before control 1; kept blocks are required.
   §4.5 matches the saved-only rule. The period-truth writer is bound (invocation, no hooks, truth rows, `meta_json`
   comparator). The NuWro pair takes the same rule, with the saved fallback.
6. MAJOR, the order. The saved-only schema check, Δ_b and ε_b come before control 10. Before the support receipt,
   pseudo-experiment files are read only as bytes. K = 0, K = 1 and non-finite matrices are defined. The joint spread
   rule applies only where the family exists. Denominators are checked on the full 16 cells where controls divide.
7. MAJOR, added binnings. The list must be non-empty. An addition has at most 224 bins, a marked grid, and every
   M224-pub rule on the union grid. Controls 4, 5 and 7 run on the full 16-cell map regardless.
8. MINOR, citations. The 0.024 node-h unit is cited to LIMITATIONS-TABLE.md:113. The S1 copy is cited to
   `FD-1B-MODED-DECLARATION.md:330` and `ll5d_b.py:483`, and C_model_frac to `fd_1b_mc.py:726-737`. The blob is
   tied to the commit by the named `git rev-parse`. Library versions follow each writer's meta. The C-UNION (b)
   claim is narrowed. The hours' unit, configuration (e) and the `all` reading are defined.

### In rev 8

Rev 7 (804b4d37) was read by codex-school2 (gpt-6.2-sol, 2026-12-08T03:42Z to 03:47Z). VERDICT REVISE, with 3
BLOCKER, 3 MAJOR and 2 MINOR findings. Of rev 6's eight findings it marked 1 FIXED and 7 PARTLY. It confirmed every
L = 17 threshold, the family ledger and INPUTS.tsv byte for byte. Each rev 7 finding and its fix:

1. BLOCKER, the grader's evidence for the measurement's weights. §3.4 now says who checks what. The producer runs
   every control that needs the captured rows. The pre-pilot pin manifest binds roster, configuration, code set,
   input, table, comparator and receipt schema. The post-production receipt manifest binds each member's raw product,
   identity, side-file and column digests and its control verdicts. The grader verifies the receipts and runs what
   its inputs support. The pilot must show C-KEY (2) failing on a within-cell swap of unequal weights, and C-UNION (b)
   failing on a moved sliver weight. §3.4's Dtypes paragraph separates the float32 weight column from the products,
   which reproduce bitwise under C-BIND. §0 and §3 are corrected to match.
2. BLOCKER, the union conventions. Every product uses ENSEMBLE §3.1's unjittered float32 truth coordinates, for both
   the union bin and the parent fine bin. Lateral law: ENSEMBLE revision 4 §3.3 now has LL5D's endpoint difference.
   Its cell-by-cell transfer with the truth is overridden for grading by §4.4's transfer after projection with the
   central unfold at T (§3.4, §10 item 7). Control 10 is C-UNION (a) at 1e-12 relative for every product, with the
   16-cell agreement and the lateral re-sum stated. C-UNION (b) runs in the producer on every side file. The pilot
   tests a row at a shifted edge and carries DECISION-20261207c `:64`'s within-cell measurement separately.
3. BLOCKER, control 5's inputs. `s1_assembly.npz` (`db000707…`, 119,273 B, its scratch source) is in §3.3 and §7.1,
   with `cmodel_5d.json`. Control 5 names both sides' operands: S1's F and lateral blocks, the full 16-cell U, the
   flux weights, C_model_frac and branch 50's tune products. A new endpoint check tests the saved endpoint files'
   Δ_b and signed v_b against S1. A band whose 16-cell block vanishes has v_b = 0 at every binning, and the readout
   names it.
4. MAJOR, the import trace. §3.4 cites ENSEMBLE revision 4 by section: §0.1, §1, §2, §3.1-§3.3, §5's bounds and
   controls (C-DRIFT, C-LINK and C-LAT included), §6 and §8. It cites A2 §6 item 2 for disjoint seeds, and A3 §1,
   §§3-5 and §6. The per-run fields are exactly ENSEMBLE's six plus the declared treatments, in one comparator per
   writer that never widens. The side-file meta is ENSEMBLE §3.3's, with no seeds. The runtime includes LightGBM
   where recorded. The pre-pilot pin manifest and the post-production receipt manifest are named.
5. MAJOR, the optional products. Optional rosters are resolved before control 1: a failed block is a named omission,
   and a kept block is required. The fine-grid data bands take C_resp and C_PL,5D from the saved products, with each
   band's own F in diag(F) P_rel diag(F). The NuWro files have a saved-only path. The period denominators are
   checked only where that block is used. Fixtures were added.
6. MAJOR, the preflight and edge cases. Control 3 and the indexer check run before the support receipt. The full
   16-cell U serves controls 4, 5 and 7, the masked U grading. Fixtures cover mixed verdicts. An empty simulated
   average is omitted with divisor 0. The joint-only omission leaves the per-bin path. A zero C_T diagonal leaves the
   other bins' reference unchanged.
7. MINOR, the binning rule and labels. Seed indices come from the final table. The grid is marked. The K gates are
   stated for every binning. The bounds are labelled primary, with the both-readings figures. Closure is described as
   mean fractional error. S1, F0 and LL5D are defined.
8. MINOR, attributions and costs. The 0.22 node-h projection charge is removed: 0.024 node-h prices an injection
   closure unfold, not a projection. The pair rule is the director's message of 2026-12-08, and the list's dates are
   stated. The `789271bb…` digest is attributed to blob `14f7a01186be`. The truth-row and edge citations are
   replaced. The 7,964 products are split into 5,774 and 2,190. §0's hours match §8's.

### In rev 7

Rev 6 (9a346161) was read by codex-school (gpt-6.2-sol, 2026-12-07T23:59:06Z to 2026-12-08T00:02:02Z), after agy
(429) and Grok (free-plan limit) failed to run. Report sha256 `bf7a3441…`, kept outside the repository with its prompt.
VERDICT REVISE. Of rev 5's seven findings it marked 2 FIXED and 5 PARTLY. Each rev 6 finding and its fix:

1. BLOCKER, the measurement's identity. Control 9 (b) now checks identity (role, item, seeds, input and configuration
   digests against ibu-chi's bound roster and pins), then the weights by ENSEMBLE §5's C-KEY, C-ROW, C-F and
   C-READBACK (a row permutation fails, a swap within one fine bin included), then reproduction. Class (c) takes the
   identity check, and the measurement's replicas the weight checks too. The side file's input and wrapper digests are
   checked against the run's pins. §3.4 imports those controls by name. The bitwise wording of §0 and §3 is qualified.
2. BLOCKER, the historical writers. Before the pilot the inputs revision binds, per saved file: the writer commit,
   every imported module's sha256, the runtime, the recorded arguments and the exact exempt key paths. Path
   substitutions are only ENSEMBLE §5 (i) or (ii)'s. Arrays are compared by name, dtype, shape and bytes, and the meta
   as parsed JSON. The pilot reproduces one A7 file of EACH recorded version, with its side file and daughter
   histogram.
3. BLOCKER, control 5. It now runs on exactly `remade`'s inputs (S1's saved lateral block and saved F), so it checks
   the tool's code, not the new measurement. §4.3 tabulates the source of F and of the lateral endpoints for each use.
   The graded C_T on the fine grid takes the saved F and endpoints; M224-pub takes ibu-chi's side files; the
   calibration ratio takes σ_m and F_m both from ibu-chi's measurement.
4. MAJOR, the imports. The order is ENSEMBLE, A2, A3, then this declaration. A2 §2, §3 and §4 are imported by name.
   A2 §6's seed choice is decided in A2's binding, before this one. The truth rows, weights, coordinates and precision
   are pinned per extraction path and version before the pilot. The side file's edge arrays are ENSEMBLE §3's and must
   equal §1's edges. A zero row-weight sum under a non-zero parent is a STOP.
5. MAJOR, saved-only and optional inputs. §3.5 lists the saved-only inputs and their checks. A partial optional block
   is left out whole. The optional reruns, if made, are class (a), and their extraction paths join the pilot. A missing
   required product stops the single grading run.
6. MAJOR, the order. Maps (control 2) now come before the support receipt and control 11. Control 11 runs once per
   tune and grid after authentication. Control 6 runs on the projections before any division. §7.2's fixture follows
   §4.6's split between closure and coverage. Undefined printed ratios are printed as "undefined", an ineligible joint
   family has no verdict, and a simulated diagonal that is not positive is left out of that bin's average.
7. MAJOR, scope. The text is labelled the 135 MeV base test. It names what it leaves to other declarations: 139.57 MeV
   (O1), the estimator fixes (O2), the all-block toy family (O3), the injection closures (A6). The A6 projections are
   added here (below).
8. MINOR. A2 §2 is cited for the override and A2 §3 for the streams. Main's `s5p_nullexp.py` digest is computed at
   `a08982da`. "After a pilot" now reads "to be confirmed after the pilot". π_used,m and q_used label the threshold
   examples. The cost separates A2's 3,900 added ids (about 111 GPU node-h) and counts the 7,964 required products.

**A6, by the director's rule (2026-12-08):** the nine pairs that hold a hadronic observable, on the fine grid's edges,
(E_avail, W) first. L = 17 and α = 0.01/17. The t* table, Holm's thresholds, the joint threshold, the family ledger
(304 primary in branch 50 and 68 in branch N in the scenario; at most 340 and 408) and the union bound (still 0.20 and
0.24) are recomputed **(arithmetic, from scipy at the stated α; the L = 8 values reproduce rev 6's tables)**. The cost
is 9 × 0.024 node-h.

### In rev 6

Rev 5 (2808da74) was read by agy (gemini-4-hydrogen-xhigh, 2026-12-07T22:49:37Z to 23:02:31Z; codex-school had no
credit and codex-school2 had reached its limit). Report kept outside the repository with its prompt. VERDICT REVISE.
Each finding and its fix:

1. BLOCKER, the measurement's precision. Control 9 now has three classes: (a) wrapper reruns, bitwise; (b) the
   measurement's products with a saved file, compared on `xsec_flat` exactly in float64 or within ibu-chi's stated
   single-precision tolerance, with no meta comparison; (c) products with no saved file. F's source is fixed per grid
   (§4.3).
2. BLOCKER, the external texts. §3.4 states the binding order and the four things taken from ENSEMBLE-DECLARATION and
   A2. The split-bin rule is stated for every writer, and the per-run fields are fixed here.
3. BLOCKER, the writer versions. A rerun runs the writer version its saved file records (the A7 `f4` files record
   older `s5p_nullexp.py` versions), and `code_sha256` is compared. The other writers' schemas are listed by the
   inputs revision. The pilot reproduces one A7 `f4` file first (§3.4, §6).
4. MAJOR, control 11. It checks the central and seed-45 unfolds bitwise on Ω and Ω_u, so every binning; `remade`'s
   check is described as 16-cell only. Its failure is an ordinary STOP (§4.4, §6).
5. MAJOR, the edge cases. Closure, closure resolution and coverage have separate rules. An INCONCLUSIVE joint family
   omits its noise tail and Hartlap statistic; the per-bin diagnostic is omitted in an ungradable bin (§4.3, §4.6).
6. MAJOR, the order and table. Control 6 holds only denominators, signs and finiteness; zero-spread cases apply in
   step 5. Step 2 covers pairs. Both `pvl_unfold` paths are in the pilot list. §4.3's table adds calibration closure
   and the controls, and `make_inputs.py`'s lateral, universe and replica descriptions are corrected.
7. MINOR. The `clipmean` row and exact `ll5d_b` ranges; §9 re-run at main `a08982da`; "its bin" in §2.3 and the float64
   coordinates; π_used,m; `fd_1b_null.CHUNK`; `ll5d_b.py:138-146`, `S1-REPORT.md:314-322`, `LL5D-DECLARATION.md:298`,
   `s1_assemble.py:103-116`.

Also new: §10 item 6, DECISION-20261207c's row A6 (hadronic 2D projections), left for the director to name.

### In rev 5

Rev 4 (538581b7) was read by codex-school (gpt-6.2-sol): report sha256 `29caec3d…`, 2026-12-07T21:25:11Z to
21:29:11Z, rc 0, VERDICT REVISE. The report is kept outside the repository with its prompt. Each finding and its fix:

1. BLOCKER, the product list. §3.5 now names each required product's producer, side-file keys and consumer, with
   the 50 saved data replicas and the NuWro products placed. Omissions are declared now as optional products, and
   STOP is kept for a required product. The header and §3.4 cite DECISION-20261207b, and the inputs revision cites
   both declarations at their bound shas.
2. BLOCKER, the split-bin rule. §3.4 states each writer's histograms, the parent's factor φ_f and zero mask, the
   density per daughter, and the coordinates and jitter the writer used. It calls the rule a conservative projection,
   and says that using it for both estimate and truth does not show that the approximation cancels.
3. BLOCKER, controls 9 and 10. Control 9 binds a schema per writer and role (`ll5d_b.py:215-282`: central, seed and
   block do write `xtrue_flat`), rules with and without a saved counterpart, fresh writes or a verified pair on
   resume, and the side file's product sha. Control 10 requires exact zeros under a zero parent and uses the
   interface's C-F bounds elsewhere. The daughter pilot runs once per extraction path. Control 11 is the union-grid
   seed check, a STOP for M224-pub only (§6; rev 6 makes it a full STOP on every grid).
4. MAJOR, the plug-in's level. The coverage tests are called nominal plug-in tests against the fitted additive model
   for the delivered C_T. Their size near the count boundaries is tested (§4.3, §4.4, §7.2).
5. MAJOR, the diagnostic. Its matrices pass the same rank and correlation gates as C_T, with the divisor and the
   no-pass case fixed. The per-bin diagnostic runs where no joint family exists. Its probabilities are frozen before
   grading. Its tail is checked against its own discrete reference (§4.3, §7.2).
6. MAJOR, the seeds. Each root is a `SeedSequence` on the entropy vector [`ll5d.NULL_SEED[k]`, i, j], with the
   children, generator, word conversion and blocks pinned, for every (k, i, j). The replica ids and their streams are
   in `LL5D-AMENDMENT-A2-STAT2000.md` (§4.3).
7. MAJOR, the inputs per statistic. §4.3's table names every statistic's products, controls 4 and 5 included. The
   one-run rule delays branch 50's report until branch N's products exist. §7.3 points to §6's step 3.
8. MAJOR, the edge cases. The per-bin reference is drawn directly, with no inversion, and runs at K = 1. An invalid
   data band leaves a bin unresolved. The denominators are checked after the triples and before any residual. Joint
   closure has its own PASS wording. The 2σ benchmark is the additive model's. The omission rule is scoped (§4.4,
   §4.5, §4.6, §4.7, §6).
9. MAJOR, the support indices. §2.3 now indexes `MCreco` and `MCgen` on the union grid for M224-pub, with the indexer's
   rules pinned, and maps union bins to published cells before `sums`.
10. MINOR, the family arithmetic. 60 is a scenario count; the beside count can reach 64. The branch-50 muon grid
    exclusion is conditional on K > 18 in §0 and §5. §10 item 5 uses 0.20 and 1.60.
11. MINOR, citations and wording: the README recipe through `:206`; `S1-REPORT.md:34` and `:316-322` for the seed
    arrays; `ll5d_b.py:263-273` and `LL5D-DECLARATION.md:268-272` for the toys; the post-unfolding surrogate; §9's
    CATALOG lines at the search's commit; the data band called internal; joint closure in §3.1's role table; F_H
    and π_m as distinct symbols.

### In rev 4

Rev 3 (e628c4c9) was read by codex-school (gpt-6.2-sol): report sha256 `4be80091…`, 2026-12-07T21:12:43Z to
21:17:03Z, rc 0, VERDICT REVISE. The report is kept outside the repository with its prompt. Each finding and its fix:

1. BLOCKER, the coverage reference. The 300 toys share one covariance, so a mean content in one binomial is wrong.
   The reference now holds the delivered C_T fixed (LL5D's plug-in, minus 3 Monte Carlo errors). The estimation-noise
   version is printed beside as an average of binomial tails (§4.3, §4.4).
2. BLOCKER, the split pT bins. The union histogram is a projection of the existing extraction, with the parent bin's
   completeness and flux, as ENSEMBLE-DECLARATION §3 defines. The caveat is stated once (§3.5) and in §5.
3. BLOCKER, the published-edge producers. A producer-to-consumer list is bound before grading, with a rule for a
   missing producer. C_seed is left out at M224-pub (§3.5).
4. BLOCKER, the branches. Grading runs once, with every statistic's F, band and replicas pinned (§4.3's table). The
   branch-N replica ids belong to a separate `ll5d_b` amendment. Control 5 runs `remade` on branch 50 only, and the
   branch-N stat block is formed and checked separately.
5. MAJOR, the reruns' controls. Control 9 is role-specific, with the meta draws and pinned triples. Controls 1, 9
   and 10 run before any matrix. An event-level pilot check is required of the wrappers (§6).
6. MAJOR, the union maps. Control 2 checks each grid on its own and through the union-to-parent relation. The union
   indexer is tested against `fine_index`. Clipped masses are fine-grid only (§4.7).
7. MAJOR, the family count. The table is a scenario. The gates allow at most 160 and 192 primary families, so the
   union bounds are 0.20 and 0.24. The beside count is 60 (§4.6).
8. MAJOR, the reference's meaning. It is named the additive model, with what it does not reproduce. PASS is scoped
   (§4.4, §5).
9. MAJOR, the edge cases. The per-cell reference needs no inversion. Zero spreads, K = 0, omitted diagnostics, the
   seed mapping and the resolution's meaning are fixed (§4.1, §4.3, §4.6).
10. MINOR, citations and labels: `s1_assemble.py:45-46` swapped, P0 = erf(1/√2), `ll5d_b.py:431-433` and
    `:443-451`, the README recipe lines, LL5D's seed and normalization lines, the decision's lines 7, 27 and 44-45,
    `sec5_xsec.tex:159`, set A's definition, and the role descriptions in `make_inputs.py`.

### In rev 3

The director's scope of 2026-12-07, and Joseph's decisions relayed at 21:06Z (2,000 replicas; every pseudo-experiment
rerun with a union-grid histogram; like-for-like replicas at the tunes; no per-event weights for pseudo-experiments):
1. **The binnings are a list** (§2.4): the 16 cells, the fine muon grid on both pT edge sets, and the five
   one-dimensional projections.
   Every statistic is written per binning (§4). The support rule is applied per bin of each binning (§2.3). Control 2
   checks every map (§6).
2. **The rank question has two branches** (§4.3). Branch 50 uses the present replicas. Branch N uses 2,000 replicas
   at the data and at each held-out tune. Each has a joint coverage statistic where its conditioning rule holds. Its
   reference includes the estimation noise of the stat block, by simulation. The per-cell reference does too (§4.4).
3. **Joint closure** is now computed wherever its conditioning rule holds, at calibration truths included (§4.2).
   Rev 2 ruled it out at every calibration truth. The rule now decides.
4. **The level** is 0.01 / L per family (§4.6, §10 item 5). The thresholds of §4.1 and §4.4 are recomputed.
5. **The graded files are reruns** that reproduce the saved files bitwise and add the union histogram (§3.4).
   Controls 9 and 10 are added (§6).
6. Cost, read-out order and limits are updated (§5, §7, §8). Hours replace working days.
7. Revs 2 and 3 have not had a second read.

### In rev 2

Rev 1 was read by codex-school (gpt-6.2-sol): report sha256 `6dd9d923…`, 2026-12-07T20:12:37Z to 20:17:27Z, rc 0,
VERDICT REVISE. The report is kept outside the repository with its prompt. Each finding and its fix:

1. BLOCKER, the map control. A muon cell spans several of the 16 cells. Control 2 now compares the column sums of the
   two independently built maps.
2. BLOCKER, the C_T reference. The LL5D readouts hold no 16 × 16 matrix. Control 5 now compares with
   `ll5d_b.remade` on the same files. Control 7 now cites F0's committed per-experiment table and runs after the
   matrices are frozen. Control 4 names the source CSV and a tolerance.
3. BLOCKER, the support call. `mc_properties` needs a background file. §2.3 now uses the two signal-only `sums` calls,
   and says that the reco sum selects on reco coordinates.
4. MAJOR, the references. Error rates are now called nominal. The estimand is named.
5. MAJOR, the resolution. A PASS is now "no departure detected at the stated resolution". The `f4` FAIL sentence is
   removed. The band scales are fixed numbers. The tests check size and power separately.
6. MAJOR, the held-out construction. The lateral sign, the MINOS factors and the seed check are pinned. The
   resampling of the unfolding weights is stated, and the limit is corrected. The clipped masses take no volume
   weight.
7. MAJOR, the coverage target. The reference is now LL5D's draw-matched content. The fixed 68.27 % is printed beside.
   The resolution is stated, and the verdict's scope.
8. MAJOR, the edge cases. These are now fixed in §4.6: STOP against ungradable, Holm's divisor, equality and
   precedence.
9. MAJOR, the A7 rationale. This now rests on the failed offset control and on the draws, not on a rank. The premise
   is attributed to the director's brief, not to the decision.
10. MAJOR, the inputs. The descriptive rows come from their F0 rows. The null roles are 226 plus one control. The
    non-release inputs are listed in §3.3.
11. MINOR, the rank wording. It now says "at most", and no joint coverage statistic is computed for any K, as a design
    choice. The rank cut is stated. "No coverage rate" becomes "no rate across generator truths".
12. MINOR, the citations. The decision link, `sec3_strategy.tex:59`, `build_cresp.py:10-16`, the decision packet's line
    517, `sec5_xsec.tex:159` (a different grid), the V-HALF-R wording, the two bands and the terms of §1 are fixed.
