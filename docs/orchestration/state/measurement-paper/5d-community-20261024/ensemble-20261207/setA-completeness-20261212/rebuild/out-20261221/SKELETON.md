# KI-113 sizing items (2) and (4): skeleton, before the inputs land (note-exec, 2026-12-21)

Authority: DIR-RULING-IBUCHI-OFFLOAD-1220 (row moved from ibu-chi to note-exec), DIR-RULING-KI113-24-KEEP-1220 (KEEP:
both quantities print or ship in v1). ibu-chi gates: it re-runs both drivers on the same inputs and diffs before the
director sees the PR. Written at origin/main `1854d47f18adb0c79b620f1b74258805f906bf27`.

**Filled 2026-12-21 after the run** (§§2, 5.4, 6), by a script reading this directory's out JSONs; `check_items24.py full`
PASS (`check_items24_full.stdout.txt`). As written before the run: every `⟨slot⟩` is filled only from the drivers' out JSONs of this directory, after the
run, and checked by `../check_items24.py full`. Nothing comes from memory, an earlier draft, or a printed number. No
coverage or closure sentence is worded here (12-19 recusal); if one is needed it goes to tier3-design.

## 1. What each item sizes, and where it prints

| item | quantity (driver) | printed or shipped at | moves with the fix? |
|---|---|---|---|
| (2) | RPD R1 per-playlist sigma_X and sigma_tbar, KI-113-fixed replicas (`item2_rpd.py`) | **Fig. 3** (`fig:runperiod-steps`, p. 14; `sec3_strategy.tex:116-120`), panel (b) after-unfolding bars. The installed PDF and its values are pinned by `check_sec4_receipts.py:1733-1735` (FIG5_DIR, FIG5_VALUES_SHA, FIG5_PDF_SHA). `check_items24.py records` shows the bars are exactly 100 x `fd_rpd.json` R1 sigma_X (V2.3 PASS at the commit above) | bars: yes (sigma only). Points t_X: no (no bootstrap in the central value) |
| (2) | the same sigma_X, in a printed claim | records document `records_r11_trim.tex:267`, "consistent with zero in the early playlists", bound by `check_sec4_receipts.py:1617` `_rpd_playlists` as abs(t_X) < 2 sigma_X for 1A-1F | can flip if sigma_X shrinks: check C2b |
| (2) | Fig. 3 caption claims ("persists at similar magnitude after unfolding", "largest in the middle run periods") and the 1L/1M ranking | `sec3_strategy.tex:119`; `check_sec4_receipts.py:1753` `_fig5_caption`, `:1617` | no: t_X only (C2a) |
| (2) GAP | **Sec. 3.3**'s printed (`rpd-s0` ± `rpd-s0-sigma`) % | `sec3_strategy.tex:114`; also `records_r11_trim.tex:267`; generator `make_values_fived16.py:627` reads `fd_rpd.json` **stage0** s0/sigma0 | **not an output of `item2_rpd.py`.** sigma0 is the RMS of PA/PB period-replica step pairs (`nd-unfolding/fd_rpd.py:501-520`, `run_stage0`). Whether those period replicas took the KI-113 path: ibu-chi determines (§5.1, DIR-RULING-KI113-S0-GAP-1221) |
| (4) | C_Z's C_stat block, the 100 `bootstrap_nd.py` replicas, projected: dV_EW = M dC_stat M^T (`item4_cz.py`) | shipped: `docs/analysis-note/release-package-20260922/covariance_eavailW.npz` (`C_eavailW`). The deposit is named at **App. A** (`appD_reproducibility.tex:23`, V_EW deposited, no number). No main-note number is computed from V_EW: **Fig. 7** (`fig:eavailWexcess`, p. 20) says "no reported uncertainty" (`sec5_xsec.tex:70`) | the shipped file, only if it is reissued |
| (4) | records-document identity rows that would change on a reissue | `app_release_records.tex:26-32` (V_EW digest, bytes, lambda_min, lambda_max, condition number, sqrt-trace, job), `:17` (V_Z sqrt-trace, assembling revision, producing job) | only on a reissue |

Accuracy note on scope: KNOWN_ISSUES 113's "Printed v1 quantities under sizing" (`KNOWN_ISSUES.md:103`) lists *C_e's stat
block*: S1's C_stat, set A, sized by `item_ce.py` in #2130, unchanged. Item (4) is a different block, C_Z's C_stat from
`bootstrap_nd.py`, which KI-113 lists under "Other affected producers" (it feeds `covariance_eavailW.npz`). The KEEP
ruling covers it because it ships in v1.

## 2. Inputs, and the receipt fields that will be cited

Fetch: fs4-readout's stage0fetch package (`ensemble-20261207/stage0fetch-20261212/`), run-2 table `tables/stage2.json`,
groups `rpd` (396 members = `fetch-group-c-rpd.tsv`) and `rb` (100 = `res_boot_1..100`). Both are loose groups
(`recv_stage0.py:71-72`): a PARTIAL verdict means unstaged files, and both drivers refuse on any missing file.

Cited from fs4's receipt directory `receipts/<fetchN-UTC>/` (path: `receipts/fetch2-20261221T072707Z/recv.json` on branch `receipts/stage0fetch-fetch2-20261221` @ `e84173d40d6e133f1b7eab7a45867d5808f05fd3`, sha256 `4bc7c673c1953eecfb35fa50719d4b739e58ced0df9e9e636949c0c0732d7a28`; verdict PASS, 496 files):

| field | from | used for |
|---|---|---|
| `schema`, `verdict` (must be `PASS`), `remote_verdict`, `remote_unstaged` (must be empty) | `recv.json` | R1 |
| `bad`, `held_unpublished`, `incomplete` (all absent or empty) | `recv.json` | R1 |
| `received[].dest`, `.sha256`, `.bytes`, `.pinned` for every `rpd/` and `rb/` dest; `files`, `bytes`, `end` | `recv.json` | R2, R3, R5 |
| `remote-RECEIPT.json`, `remote-SHA256SUMS` digests | same directory | provenance line of the run record |
| the job id, window and fence | fs4's receipt + the director's GO line | run record |

Pins that exist: the 12 `lat_<X>.npz` (`fetch-group-c-rpd.tsv` = `SHA256SUMS.rpd_dumps`, R2/R4 PASS at the commit
above) and `res_boot_1.npz` (stage-2 table; `item4_cz.py` C-PIN prefix). Every other member is `pinned: false`; its
integrity is the drivers' C-REPRO (unfixed readings reproduce the committed records exactly).

Local inputs already present: `~/ibu-chi-data/ki113-rebuild/stage0/of_inputs_5d.npz` (item 4's grid input, sha256 to be
re-measured against `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f`, the value in
`out-20261212/run-record.txt`). Interpreter: `~/miniconda3/bin/python` (3.12.16, numpy 1.26.4; #2130's run used numpy
1.26.4).

## 3. Run plan (after the fetch lands; ~1 lane-hour)

1. Read each driver's `main()` path again at the run commit; record `sha256` of `item2_rpd.py`, `item4_cz.py`,
   `rebuild_lib.py`, `check_items24.py`.
2. `check_items24.py records <repo>`: must PASS before anything runs.
3. `item2_rpd.py <repo> ~/ibu-chi-data/ki113-rebuild/rpd out-<date>/item2_rpd.json` (stdout to `item2_rpd.stdout.txt`).
4. `item4_cz.py <repo> ~/ibu-chi-data/ki113-rebuild/rb ~/ibu-chi-data/ki113-rebuild/stage0/of_inputs_5d.npz <full sha>
   out-<date>/item4_cz.json` (stdout to `item4_cz.stdout.txt`).
   Item (5), once fs4's group (e) lands (42 files: 33 unfolds, 3 truths, 3 lat, 3 lat_bkg):
   `item5_s0.py <repo> <e_dir> out-<date>/item5_s0.json`. Pins come from 5B's INVENTORY.sha256 and the check receipts.
   If PC is partial, the run gives stage 0 only, five_b is NOT SIZED, and the missing files are named.
   Tests: `test_item5_s0.py` (12, synthetic, numpy).
5. `check_items24.py full <repo> <recv.json> ~/ibu-chi-data/ki113-rebuild <item2 json> <item4 json> <input npz> <sha>`
   to `check_items24.stdout.txt`; every R/V line must PASS.
6. `run-record.txt` in #2130's form (code sha, argv, env, start/end UTC, rc, stderr bytes, receipt path). The output
   directory is renamed to the run date if it is not 2026-12-21.
7. MANIFEST rows (`generate_manifest.py`), commit, PR:head to ibu-chi.

Any run over 2 minutes gets an ops slot GO first (START/END rows).

## 4. Consistency checks (`../check_items24.py`; `--self-test`: 21/21 planted defects caught)

- **R1** recv.json is `stage0fetch-recv/1`, verdict PASS; no `bad`, `held_unpublished` or `incomplete`.
- **R2** the received `rpd/` and `rb/` dests are exactly the stage-2 table's; the table's rpd group is the tsv row for
  row; rb is `res_boot_1..100`.
- **R3** every received file, re-hashed here, has recv.json's sha256 and bytes.
- **R4** pins hold: 12 lat files = tsv = `SHA256SUMS.rpd_dumps`; `res_boot_1` = the table's pin.
- **R5** item 4's `replica_sha256` = recv.json for all 100; the grid input is at the given sha256.
- **V2.1/V2.2** item 2's controls (C-INPUT 12 playlists, C-REPRO); its unfixed t_X, sigma_X = `fd_rpd.json` R1 (rtol
  1e-12), the record pinned by `check_sec4_receipts.py` RPD_SHA.
- **V2.3** `fig5_values.json` (FIG5_VALUES_SHA): Fig. 3(b)'s points and bars = 100 x R1 t_X, sigma_X. **PASS now.**
- **V4.1** item 4's C-PIN (100), C-GRID, C-UNITS < 0.10, and C-REPRO's sqrt-trace prints as KNOWN_ISSUES 113's.
- **V4.2** item 4's released sigma_EW and row index = sqrt(diag) and `row_index` of the committed
  `covariance_eavailW.npz`, read here without numpy.
- **C2a** Fig. 3 caption and ranking claims: t-only, HOLD by construction once V2.2 passes.
- **C2b** "consistent with zero in the early playlists" re-evaluated with sigma_fixed: HOLDS / FLIPS (which playlists).
- **GAP2** Sec. 3.3's `rpd-s0-sigma` reported as NOT SIZED by item 2.
- **C4** no main-note number depends on V_EW. The verdict follows §5.2: max |Δσ_EW|/σ_EW, the Frobenius ratio and the PSD test, computed by `../item4_rule.py`; the comparison with the reproduction floor is added once the floor route is set (§5.3).

## 5. Rulings (director, 2026-12-21)

1. **Sec. 3.3 `rpd-s0-sigma` (DIR-RULING-KI113-S0-GAP-1221).** Out of item (2)'s scope; not note-exec's to size.
   ibu-chi determines, read-only and citing code lines, whether the PA/PB period replicas behind
   `fd_rpd.py:501-520`'s sigma0 took the KI-113 path.
   - If they did, that becomes KI-113 item (5), which ibu-chi scopes and dates, and item (2)'s paragraph states that
     it does not cover `sec3_strategy.tex:114`.
   - If they did not, ibu-chi's evidence line goes into this receipt.
   - **ibu-chi's determination (2026-12-21): affected.** Its evidence (cited, not re-read here):
     - `fd_rpd.py:504-509`: sigma0 is the RMS of the PA/PB replica-pair steps over `cp.BOOT`;
     - `fd_ct_periods.py:56-59, 154-163`: s5p-numerics/1 data replicas with bootstrap_seed b, which go
       through `s5p_numerics:199-200` to `s5n_pseudo.bootstrap_replica`;
     - `fd_ct_periods.py:455-457`: denom_nd is left unchanged.
     **RULED, DIR-RULING-KI113-ITEM5-1221:** this becomes KI-113 item (5), owned by note-exec with ibu-chi as the gate.
     - Driver `rebuild/item5_s0.py`, to ibu-chi's spec: C-INPUT, C-REPRO at rtol 1e-12, and the printed check at
       `sec3_strategy.tex:114`. It also sizes five_b_block (PA/PB/PC).
     - Inputs come from a separate fs4 group (e) fetch, under its own GO, after the s0f fetch.
     - The driver and its tests may land before the inputs do.
2. **Item (4) rule (DIR-RULING-KI113-ITEM4-RULE-1221).** No invented tolerance.
   - The floor is the producer's reproduction floor, measured by re-running the UNFIXED `bootstrap_nd.py` path at the
     same seeds; if the path is deterministic, the floor is bitwise.
   - "Unchanged" means the fixed V_EW is within that floor of the shipped `covariance_eavailW.npz`, cell by cell.
   - Reported: max |Δσ_EW|/σ_EW, the Frobenius ratio ‖V_fixed − V_shipped‖_F / ‖V_shipped‖_F, and the minimum
     eigenvalue of V_fixed against the PSD test min eig ≥ −1e-12·trace.
   - Beyond the floor is material, and the shipped file needs reissue. Reissuing a deposited file is a PUBLISH act and
     goes to Joseph first. This PR prepares it and publishes nothing.
   - Existing evidence on the floor: OI-160's one-replica reproduction (`docs/orchestration/state/oi160-reproduction-20261029/`,
     REPORT.md, `run/out/readout.json`, NERSC job 60484242) re-ran this unfixed path at seed 1 on the same input
     (sha256 07fccc1a…).
     - `K1_A1_equals_A2` is false: the path is **not** bitwise-deterministic.
     - `describe.A1_vs_A2` and `describe.A1_vs_S_top` record the per-cell differences.
     - REPORT.md is NOT CITABLE FOR any replica other than seed 1.
   - The route for the 100-seed floor (a NERSC re-run, or the seed-1 measurement) is the director's choice; see §5.3.
3. **Floor route: (b) (DIR-RULING-KI113-ITEM4-FLOOR-1221).**
   - Per-replica floor eps: OI-160's `describe.A1_vs_A2.max_rel_diff_union_nonzero`, read by `item4_rule.py` from the
     sha-pinned readout.json.
   - It is propagated to a per-cell sigma_EW bound: floor_rel_j = 2 eps sqrt(N/(N-1)) max_b (M|x_b|)_j / sigma_j.
     `test_item4_rule.py` checks it against random and adversarial perturbations.
   - Guard: if max |Δσ_EW|/σ_EW < 1e-8, the verdict prints UNDECIDED-FLOOR, and the director then rules on a measured
     re-run (option (a); CPU balance 0, so it would also need Joseph).
   - Caveat in the receipt and in the verdict: "floor measured at seed 1 only (OI-160 REPORT not citable for other seeds)".

### 5.4 Item (2)'s C-REPRO bound: relaxed post hoc (KI113-ITEM2-REPRO-TOL-1221, amendments 1 and 2)

The bound set in advance was rtol 1e-12 on the unfixed t_X, sigma_X and tbar against `fd_rpd.json` R1. Run 1
(07:37:17Z) refused at 1A sigma (-1.22e-11). A read-only diagnostic then gave the full table below, and 1C t
(-1.381e-12) exceeded the 1e-12 that amendment 1 had kept for t. The run was STOPPED, and no bound was changed by
note-exec. The director then ruled amendment 2: t, sigma, tbar and sigma_tbar all at rtol 1e-9. This is
`fd_rpd.five_b_block`'s precedent value, not a value picked to clear 1.38e-12. It is disclosed as a post-hoc change.
Run 2 (07:52:58Z, `item2_rpd.py` eff58fc1) reproduced the same deviations byte for byte and passed.

| playlist | 1A | 1B | 1C | 1D | 1E | 1F | 1G | 1L | 1M | 1N | 1O | 1P |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| t rel dev | -4.91e-14 | -1.21e-13 | -1.38e-12 | -0.00e+00 | -0.00e+00 | +5.90e-14 | +0.00e+00 | +8.99e-15 | +2.53e-15 | +9.67e-15 | +2.02e-14 | +1.88e-14 |
| sigma rel dev | -1.22e-11 | +1.04e-12 | +2.92e-11 | +3.72e-11 | -1.79e-11 | +9.44e-13 | +2.79e-12 | -5.15e-11 | -1.53e-11 | -6.99e-12 | -1.46e-11 | -1.01e-11 |

tbar +3.38e-15; sigma_tbar +5.03e-12 (from `item2_rpd.json` controls.C-REPRO.rel_dev).

<!-- absence-ok: a statement about one code block at a named sha, checkable by reading it, not a claim that a result does not exist -->
Two corrections ride on this. (a) The C-REPRO block at `52e57bdd` (`item2_rpd.py:81-86`) compared t, sigma and tbar but
never sigma_tbar, although its docstring (`:10`) listed it. It is checked now. (b) `check_items24.py` V2.2 held its own copy of the 1e-12 bound, which refused run 2 until it was
aligned to the ruling (director sha OK, DIR-OK-KI113-CHECK-REISSUE-1221).

**Limitation.** C-REPRO catches gross corruption. `../test_item2_repro.py` scales one 1A replica by (1+1e-6). That is
refused, but only through sigma 1F (-6.153e-09) and 1N (-1.792e-09), about 6x the bound. 1A's own sigma moves by
less than 1e-9. A subtle corruption of one replica can therefore pass on its own playlist. The replica-integrity guard
is the sha256 check against `recv.json` (check_items24 R1-R4), not C-REPRO.

## 6. Verdict paragraph (to be filled; the README of `setA-completeness-20261212/` gets the final form)

**Item (2), Fig. 3(b) bars.** With KI-113-fixed replicas, per-playlist sigma_X moves by a factor 0.8839 (1C)–1.1150
(1P) (`item2_rpd.json` readings.sigma_ratio); in the plotted percent, 1C 1.030 → 0.910 and 1P 1.077 → 1.200. sigma_tbar 5.3710e-03 → 5.1272e-03. t_X is unchanged. The
early-playlist claim HOLDS (C2b; largest |t_X|/sigma_X,fixed among 1A–1F is 1.43, 1D, against 2). Verdict: the bars move
(factor 0.884–1.115) but no claim flips. The bars are exactly 100 × sigma_X (V2.3). The Fig. 3(b) redraw is NOT in this PR:
it goes to director-note as a separate accuracy correction once this PR is gated (KI113-GUARDS-1221). C-REPRO ran at rtol 1e-9, relaxed post hoc from the
1e-12 set in advance (§5.4). Item (2) does not cover Sec. 3.3's stage-0 sigma (`sec3_strategy.tex:114`), which ibu-chi found KI-113-affected
(§5.1). KI-113 item (5) covers it (DIR-RULING-KI113-ITEM5-1221).

**Item (4), C_Z's C_stat in V_EW.**
- sqrt-trace of C_stat: 1.8063e-39 → 4.5252e-39 (×2.505).
- max |Δσ_EW|/σ_EW: 0.01315 (row 11); per-cell change -0.039% to +1.315%, median +0.019%.
- Frobenius ratio: 6.602e-05.
- V_fixed min eigenvalue: 2.653e-91 against −1e-12·trace = -1.985e-89 (PSD yes); shipped min eigenvalue 4.359e-92.
- Reproduction floor: floor_rel max 2.11e-10 from eps 3.0e-12 (route (b), §5.3); floor measured at seed 1 only (OI-160 REPORT not citable for other seeds).
- Verdict: material. The reissue is prepared in this PR (`reissue-prepared/`, `../item4_reissue.py`) and goes to Joseph
  as a publish act; it is not published.
- On a reissue, the records document's V_EW identity rows (`app_release_records.tex:26-32`: digest, bytes, lambda_min,
  lambda_max, condition number, sqrt-trace, job) must be updated. That is a separate note change, after Joseph's word. V_EW's
  own sqrt-trace barely moves (`run-record.txt`), but the digest, bytes and lambda_min do change.
