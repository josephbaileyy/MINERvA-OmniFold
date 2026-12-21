# KI-113 sizing items (2) and (4): skeleton, before the inputs land (note-exec, 2026-12-21)

Authority: DIR-RULING-IBUCHI-OFFLOAD-1220 (row moved from ibu-chi to note-exec), DIR-RULING-KI113-24-KEEP-1220 (KEEP:
both quantities print or ship in v1). ibu-chi gates: it re-runs both drivers on the same inputs and diffs before the
director sees the PR. Written at origin/main `1854d47f18adb0c79b620f1b74258805f906bf27`.

**No value appears in this file.** Every `⟨slot⟩` is filled only from the drivers' out JSONs of this directory, after the
run, and checked by `../check_items24.py full`. Nothing comes from memory, an earlier draft, or a printed number. No
coverage or closure sentence is worded here (12-19 recusal); if one is needed it goes to tier3-design.

## 1. What each item sizes, and where it prints

| item | quantity (driver) | printed or shipped at | moves with the fix? |
|---|---|---|---|
| (2) | RPD R1 per-playlist sigma_X and sigma_tbar, KI-113-fixed replicas (`item2_rpd.py`) | **Fig. 3** (`fig:runperiod-steps`, p. 14; `sec3_strategy.tex:116-120`), panel (b) after-unfolding bars. The installed PDF and its values are pinned by `check_sec4_receipts.py:1733-1735` (FIG5_DIR, FIG5_VALUES_SHA, FIG5_PDF_SHA). `check_items24.py records` shows the bars are exactly 100 x `fd_rpd.json` R1 sigma_X (V2.3 PASS at the commit above) | bars: yes (sigma only). Points t_X: no (no bootstrap in the central value) |
| (2) | the same sigma_X, in a printed claim | records document `records_r11_trim.tex:267`, "consistent with zero in the early playlists", bound by `check_sec4_receipts.py:1617` `_rpd_playlists` as abs(t_X) < 2 sigma_X for 1A-1F | can flip if sigma_X shrinks: check C2b |
| (2) | Fig. 3 caption claims ("persists at similar magnitude after unfolding", "largest in the middle run periods") and the 1L/1M ranking | `sec3_strategy.tex:119`; `check_sec4_receipts.py:1753` `_fig5_caption`, `:1617` | no: t_X only (C2a) |
| (2) GAP | **Sec. 3.3**'s printed (`rpd-s0` ± `rpd-s0-sigma`) % | `sec3_strategy.tex:114`; also `records_r11_trim.tex:267`; generator `make_values_fived16.py:627` reads `fd_rpd.json` **stage0** s0/sigma0 | **not an output of `item2_rpd.py`.** sigma0 is the RMS of PA/PB period-replica step pairs (`nd-unfolding/fd_rpd.py:501-520`, `run_stage0`). Whether those period replicas took the KI-113 path is not established here: question to ibu-chi/director (§5) |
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

Cited from fs4's receipt directory `receipts/<fetchN-UTC>/` (path: ⟨slot⟩):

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
- **C4** no main-note number depends on V_EW; the item-4 verdict rule is the director's (§5).

## 5. Open before the verdict paragraph (not mine to decide)

1. **Sec. 3.3 `rpd-s0-sigma` (stage 0).** Do the PA/PB period replicas behind sigma0 take the KI-113 path (MC
   w_truth Poisson-resampled with completeness from the resampled weights)? If yes, item (2) as scoped does not cover a
   printed number; that needs a stage-0 driver and inputs not in group c. ibu-chi or the director rules.
2. **Item (4) verdict rule.** No main-note number is computed from V_EW, so "unchanged" cannot mean "unchanged at printed
   precision" as it did for item (1). The director sets the rule (for example, a tolerance on the per-cell sigma_EW
   change and on positive-definiteness of the fixed V_EW) and whether a material change reissues
   `covariance_eavailW.npz` and its identity rows.

## 6. Verdict paragraph (to be filled; the README of `setA-completeness-20261212/` gets the final form)

**Item (2), Fig. 3(b) bars.** With KI-113-fixed replicas, per-playlist sigma_X moves by a factor ⟨slot: min⟩–⟨slot:
max⟩ (`item2_rpd.json` readings.sigma_ratio); sigma_tbar ⟨slot: produced⟩ → ⟨slot: fixed⟩. t_X is unchanged. The
early-playlist claim ⟨slot: HOLDS / FLIPS for …⟩ (C2b). Verdict: ⟨slot: unchanged at the figure's resolution / redraw
with the fixed sigma⟩. Sec. 3.3's stage-0 sigma: ⟨slot: per §5.1⟩.

**Item (4), C_Z's C_stat in V_EW.** sqrt-trace of C_stat ⟨slot: produced⟩ → ⟨slot: fixed⟩ (ratio ⟨slot⟩); per-cell
sigma_EW change ⟨slot: min / median / max⟩ % (largest at row ⟨slot⟩); fixed V_EW smallest/largest eigenvalue ⟨slot⟩.
Verdict under the director's rule: ⟨slot⟩.
