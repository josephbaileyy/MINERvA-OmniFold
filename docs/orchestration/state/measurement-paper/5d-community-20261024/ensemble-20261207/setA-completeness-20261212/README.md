# 5D set-A completeness measurement (ibu-chi, 2026-12-12)

Director's request of 2026-12-12 (MILESTONE "5D set-A completeness measurement report ibu-chi 2026-12-12T12:00Z"),
items (i)–(v). It follows the KI-84 reach read `../arrays-a-20261210/reads/read-cs139-ki84/` (branch
`lane/centralstat-139-20261212`). That read found that none of the 6 commits abdc88c5..4231b14d changes a central or
set-A number. It also found that set A's own ND bootstrap divides a resampled numerator by an un-resampled `denom_nd`.
No fix is made here. 0 node-hours: all of this ran on the laptop.

## The defect's form

`s5n_pseudo.bootstrap_replica` (s5n_pseudo.py:207-219) multiplies `w_truth` and `w_reco` by one Poisson(1) draw per MC
row, from `default_rng(b + 10_000_000)`. `denom_nd` passes through unchanged. The extraction then forms
`comp = hist(w_truth[pass_truth]) / denom_nd` from the replica's resampled `w_truth` (s5c_unfold.py:138-143,
s5e_trace.py:111-116) and divides by it (xsec_nd.py:79). Each replica therefore divides by its own `c_b`. This is
KI-84's pre-fix structure (KNOWN_ISSUES.md:74). KI-84's fix (bb4b0b6f) changed only the 2D driver.

## (i) Earlier records

No 5D record measures `c_b` or a bootstrapped completeness. Searched: CATALOG.md, OUTCOME-*.md and
VALIDATION_LEDGER.md, for `denom_nd`, `collect_truth_denom_nd`, `c_b` and completeness near 5D, nd, s5, replica or
bootstrap. The central c is recorded twice:

- DECISION-20261126-joseph-evw5d-completeness-option-a-scratch-kept-sec3.md:10-17 (CATALOG:478) gives "c = 1 by
  construction" (the denominator is the saved rows). It reports 32 of 65,856 fine cells off by more than 1e-5, at most
  4.1e-4, from float32/float64 edge binning.
- OUTCOME-20260925-s5c-tier-s-futility-fail.md:78-79 says "review round 4 measured completeness ≈ 1".

KNOWN_ISSUES 84 states that "5D coverage [is] not tested".

## (ii) Central c on U-A's input

The input is `of_inputs_5d_v2.npz`. U-A's `--expect-npz-sha256` is 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f.
The local copy is `~/eavail139-draft/binding1/connects/fetch-run2-20261203/out/of_inputs_5d_v2.npz`, and the script
hashes it and refuses on a mismatch.

- 32,849,103 MC rows, all of them `pass_truth`.
- Fine grid 14×16×7×7×6 = 65,856 cells, of which 10,693 have `denom_nd > 0`.
- c ranges from 0.99957 to 1.00039; max |c−1| = 4.33e-4; 33 cells have |c−1| > 1e-5.
- So c is 1, the Phase-17 case.
- This input (v2) differs from the one the 11-26 decision used: 33 cells against its 32, max 4.33e-4 against its 4.1e-4.

## (iii) Replica c_b on the fine grid

Seeds b = 1, 2, 3 (lane 0), 21, 25 (lane 4) and 50 (lane 5). The table is in KI-84's format. Statistics are over the
10,693 cells with `denom_nd > 0`.

| b | c_b min | c_b max | max \|c_b/c−1\| | median | p90 | cells >5% | cells >10% | denom-weighted RMS | max over cells with ≥100 rows (6,786) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 4.00 | 3.00 | 3.37% | 32.8% | 4358 | 2862 | 2.05% | 0.499 |
| 2 | 0 | 6.00 | 5.00 | 3.36% | 32.2% | 4365 | 2846 | 2.03% | 0.293 |
| 3 | 0 | 5.16 | 4.16 | 3.50% | 32.0% | 4441 | 2898 | 2.07% | 0.489 |
| 21 | 0 | 4.00 | 3.00 | 3.34% | 32.7% | 4380 | 2869 | 1.99% | 0.327 |
| 25 | 0 | 5.00 | 4.00 | 3.49% | 33.4% | 4494 | 2909 | 2.07% | 0.324 |
| 50 | 0 | 4.17 | 3.17 | 3.33% | 32.2% | 4394 | 2850 | 2.02% | 0.355 |

For comparison, KI-84 in 2D: VL162 replicas had c ranging over 0.940–1.154 in boot1–3, and 0.450–1.581 over all 300.
On the 5D fine grid, c_b is much wider, because many cells hold few MC rows.

### On the sixteen H2 cells

`cells_cterm.py` uses S1's own cell matrix, `s1_assemble.functional_matrix(fine_map(h2_definition.json))`, with
h2_definition sha b6790761…. The fine-cell weights x come from a central 5D product:
`~/evw5d-deposit-20261125-r2/evw5d/product/data_b-_j-.npz`, on input 07fccc1a… and bkg 2addac8f…, which are S1's
inputs. By KI-84's identity, a replica unfolded with the central c differs from the one actually produced by the
factor c_b/c in each fine cell. So the term the replicas divide out is
δ_k,b = (U·(x·c_b/c))_k / (U·x)_k − 1, taken over b = 1..50.

| cell | SD of δ | S1 σ_stat (rel) | ratio | S1 σ_C_e (rel) | proxy σ_stat factor | proxy σ_C_e change |
|---|---|---|---|---|---|---|
| R00 | 0.00061 | 0.00202 | 0.30 | 0.0677 | [0.70, 1.30] | ≤0.031% |
| R01 | 0.00049 | 0.00230 | 0.21 | 0.0666 | [0.79, 1.21] | ≤0.028% |
| R02 | 0.00117 | 0.00327 | 0.36 | 0.0765 | [0.64, 1.36] | ≤0.077% |
| R03 | 0.00137 | 0.00326 | 0.42 | 0.0827 | [0.58, 1.42] | ≤0.079% |
| R04 | 0.00056 | 0.00139 | 0.41 | 0.0405 | [0.59, 1.41] | ≤0.057% |
| R05 | 0.00104 | 0.00368 | 0.28 | 0.0548 | [0.72, 1.28] | ≤0.145% |
| R06 | 0.00111 | 0.00332 | 0.34 | 0.0461 | [0.66, 1.34] | ≤0.204% |
| R07 | 0.00213 | 0.00298 | 0.71 | 0.0702 | [0.29, 1.71] | ≤0.174% |
| R08 | 0.00093 | 0.00215 | 0.43 | 0.0486 | [0.57, 1.43] | ≤0.103% |
| R09 | 0.00051 | 0.00185 | 0.28 | 0.0487 | [0.72, 1.28] | ≤0.045% |
| R10 | 0.00105 | 0.00249 | 0.42 | 0.0710 | [0.58, 1.42] | ≤0.063% |
| R11 | 0.00103 | 0.00309 | 0.33 | 0.0742 | [0.67, 1.33] | ≤0.068% |
| R12 | 0.00075 | 0.00182 | 0.41 | 0.0623 | [0.59, 1.41] | ≤0.042% |
| R13 | 0.00103 | 0.00282 | 0.37 | 0.0847 | [0.63, 1.37] | ≤0.048% |
| R14 | 0.00054 | 0.00163 | 0.33 | 0.0487 | [0.67, 1.33] | ≤0.043% |
| R15 | 0.00080 | 0.00216 | 0.37 | 0.0613 | [0.63, 1.37] | ≤0.055% |

**CORRECTED by the second read (`reads/read-sa-1/`): the last two columns are a PROXY, not a bound.** The interval
σ_stat,fixed ∈ [|σ−σ_e|, σ+σ_e] is valid for the true additive shift e_b = [U(y_b ⊙ (r_b−1))]_k / f_k, with r_b = c_b/c
and y_b each replica's own fine-cell product. δ substitutes the central x for y_b (and v2's c_b for v1's), which drops
U[(y_b − x) ⊙ (r_b − 1)]; the supplied files do not determine that term's size. The exact fixed σ_stat needs the 50 v1
replica products and v1's input (Stage 0 inventory; HPSS `mnv-5d-stage0-inputs-20261023/stage0-inputs.tar`), then
y_b^fixed = y_b · c_b/c and S1's own U and np.cov (ddof 1).

What this does not settle:
- It is not the corrected band. Computing that needs the 50 replica products and their covariance with δ, and none of
  those products is on the laptop. KI-84's 2D fix moved σ by a median ×1.179.
- c_b comes from the v2 input (U-A), while x and S1 use the v1 input. The two inputs share the MC rows' structure, but
  the cell-level numbers for v1 are an approximation.
- Off-diagonal elements are not bounded here. S1's stat block is 0.096% of the trace of v1's FRACTIONAL sixteen-cell
  C_total (`s1_assembly.json` `trace_share.stat` = 0.000956); that caps no individual off-diagonal element or its change.
- x (file sha256 83436d15…) is not S1's central (fb5cc679…); the two spectra are not shown equal.

## (iv) What a fix would touch (no fix made)

The same pattern as KI-84 applies. The replica would keep the un-resampled `w_truth` for the completeness numerator,
so that c_b = c, while `unf` keeps the resampled weights. The sites involved:

- `nd-unfolding/s5n_pseudo.py:207-219` `bootstrap_replica`: carry the central `w_truth`, e.g. as `w_truth_cv`.
- `nd-unfolding/s5c_unfold.py:138-143` (`unfold`), and `nd-unfolding/s5e_trace.py:111-116` (`xs_from_push`), :288,
  and :391: build the completeness from `w_truth_cv` when it is present.
- `s5n_pseudo.py:180-183` (`true_xsec`) is NOT affected: it uses the pseudo-truth of half-sample B, with no bootstrap.

These callers of `bootstrap_replica` would inherit the change: `s5p_numerics.py:200` (set A, and v1's S1 C_stat),
`s5n_pseudo.py:483`, `fd_1b_mc.py:349`, `fd_1b_toys.py:305`, `ibu1/ibu1.py:428`, and `ref_g1/ref_g1.py:273` and :281.

Pins:
- Login scripts that bind these files: `arrays-a-20261210/login_arrays_a.sh`, `final-members-20261210/login_f.sh`,
  `ll5d-pilot-part-20261210/login_part.sh`, `model-spread-b-20261211/login_ms.sh`, `pilot-c-20261209/login_c.sh` and
  `refree-leg-20261210/login_refree.sh`.
- Their producers are fixed git commits (for example PRODUCER=4231b14d), so a fix on main does not change any
  in-flight package. A set-A rerun would need a new producer commit, its tables and logins, and a re-pin.
- Receipt inventories that pin the current shas (s5c_unfold 510d749a, s5e_trace c47e9dd3, s5n_pseudo 8981f97b) stay
  valid as records of what ran.

## (v) Does v1 use this path?

Yes, for the 5D statistical block.

- S1's C_stat is "s5p study N set A: data_b{1..50}_j{101..150}.npz, 50 refit-per-replica data bootstrap replicas
  with jitter". Sources: S1-DECLARATION.md:66 and :127 (`--data-dir $P/s5p-20260926/runs/s2/num/data`), and
  nd-unfolding/s1_assemble.py:11 and :316-321.
- That is `s5p_numerics --construction data` → `bootstrap_replica` → `s5c_unfold`/`s5e_trace`.
- The ND files on that path had their current bytes before 2026-09-26 (s5n_pseudo 09-25, s5e_trace 09-25,
  s5c_unfold 09-24, xsec_nd 06-03), so set A in s5p-20260926 ran the asymmetric code.
- The note's own words: records_r05_sixteen.tex:37 ("$C_e$ sums the statistical bootstrap … 50 replicas, each of which
  refits the whole unfolding …"), and `\fvval{s1-stat-replicas}` = 50 (make_values_fived16.py:989, from
  `s1/readout/s1_assembly.json`).
- RC12 deposits that C_e as `V_stat_syst` (`sixteen-cell/C_e.csv`) and C_rep as `V_5D`
  (release-zenodo-20261127/rc12/README.md:30-33). RC12 only renames.
- C_seed, the per-seed mean of replicas 1–20, uses the same replica b at every seed, so the same c_b applies at every
  seed. That does NOT make the seed main effect insensitive: the change in a seed-mean difference contains
  U[(y_s,b − y_t,b) ⊙ (r_b − 1)], which equal projected means do not cancel (second read, item 6). The v1 value is 0 in
  every cell (`trace_share.seed` = 0).

Size in v1: S1's σ_stat is 2.9–7.2% of σ_C_e per cell, and 0.096% of the fractional C_total trace. The proxy in (iii)
moves the sixteen-cell σ_C_e by at most 0.20% (R06), but the second read REFUTED it as a bound: the size of the
corrected v1 band is UNDETERMINED until the exact rebuild above is done. The note-side list of
printed claims that rest on C_e (agreement within uncertainties, generator χ²) is director-note's half of (v).

## Commands

The environment for both: `TMPDIR=$(getconf DARWIN_USER_TEMP_DIR)ic/t`, `OMP_NUM_THREADS=1`,
`OPENBLAS_NUM_THREADS=1`, run with `nice -n 19 ~/miniconda3/bin/python3 -I -B`.

    measure_cb.py <of_inputs_5d_v2.npz> 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f cb.json 1,2,3,21,25,50
    cells_cterm.py <repo> <of_inputs_5d_v2.npz> <evw5d data_b-_j-.npz> <s1/readout/s1_assembly.json> cells.json

- `measure_cb.py`: rc 0, 27.5 s, 2.67 GB RSS. Its bincount cell index is asserted equal to `histogramdd`
  (rtol 1e-12).
- `cells_cterm.py`: rc 0. Its outputs are `cb.json`, `cells.json` and `*.stdout.txt`.

## Side finding: U-A's background dumps are not byte-reproducible (KNOWN_ISSUES 115)

U-A's eight lanes ran `s5c_dump_bkg.py` with one argv, and the dumps came out as five different files. The source is
the fetch manifest, `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt`, lines 2, 13, 24, 35, 46, 53, 59 and 64:

- lane0: `6c7bebc5`
- lane1: `61f1da35`
- lanes 2 and 4: `d1ea28f5`
- lanes 3, 5 and 6: `18f3088b`
- lane7: `024cbac8`

Sizes are 16,017,221 or 16,017,222 B. Nobody has checked whether the arrays differ. For 139, set A and the central both
read lane 4's dump, `d1ea28f5`, pinned by sha256 (the director's ruling, 2026-12-12).

## KI-113 sizing items (2) and (4) (note-exec, 2026-12-21)

Run and verdicts: `rebuild/out-20261221/SKELETON.md` §6, with `run-record.txt` and the drivers' out JSONs beside it. Item (2)
(Fig. 3(b) bars): the bars move (sigma_X factor 0.884-1.115) but no claim flips; the redraw is a separate accuracy correction
via director-note after the gate. C-REPRO was relaxed
post hoc to rtol 1e-9 by director ruling (§5.4 there). Item (4) (C_Z's C_stat in the shipped `covariance_eavailW.npz`):
material against the seed-1 reproduction floor. The candidate reissue is in `rebuild/out-20261221/reissue-prepared/`,
PREPARED, NOT PUBLISHED (a publish act for Joseph). Item (5) (Sec. 3.3's stage-0 sigma) is pending fs4's group (e).
