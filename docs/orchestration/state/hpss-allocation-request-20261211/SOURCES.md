# Sources for DRAFT-NERSC-HPSS-REQUEST.md (for the director; not sent to NERSC)

The draft was written by ibu-chi on 2026-12-11, at the director's request, from committed records at origin/main `2b2306ef`.
Joseph sends it; this lane only drafted it. Paths without a prefix are under `docs/orchestration/`, and `5DC/` is
`docs/orchestration/state/measurement-paper/5d-community-20261024/`.

## 1. Current use and history (`hpssquota` prints; the date is the print's own date where it carries one, otherwise the commit date)

| GiB | date | file:line |
|---|---|---|
| 1.03 TiB (206.5%) | 2026-08-12 | `RECEIPT-20260812-hpss-space-audit.md:187` |
| 300.17 | 2026-08-21 | `state/negweight-hpss-20260821/quota_before.txt:7` |
| 300.20 | 2026-09-25 (measured 06:07:48Z, `:1`) | `state/s5c/allocation-measurement-20260925.txt:56` |
| 350.90 | 2026-10-14 | `state/2d-closeout/preservation-20261014/outputs/showquota_hpss.txt:7` |
| 449.25 | 2026-11-02 | `5DC/fd/gencmp-e2/rerun1/hpss/quota-before.txt:6` |
| 460.23 | 2026-11-11 | `5DC/fd/referee-sensitivity-20261111/hpss/run-20261112/cluster/logs/quota-before.txt:6` |
| 461.27 | 2026-11-25 | `5DC/fd/evw5d-20261125/receipts/attempt2-hpss/hpss/quota-before.txt:6` |
| 464.00 | 2026-12-06 | `state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt:25` |
| 479.92 | 2026-12-11, 18:51Z, before job 63027160 | `5DC/ensemble-20261207/copy-20261209/runs/universes-hpss/universes-hpss-fetch-20261211T190357Z/s.out:89` |
| + 24.03 (25,801,000,960 B) | the universes archive, written 2026-12-11 | the same `s.out:113` (`hsi ls -l` after the rename) |

- The quota-after print of that job equals its quota-before print, so the accounting lags: `hpss-check/README.md`
  Notes, in the same `runs/universes-hpss/`. 479.92 + 24.03 = 503.95 GiB is **arithmetic**, not a print.
- The director's four history points (10-14 350.9, 11-02 449.3, 11-11 460.2, 11-25 461.3) match rows 4–7.
- Excluded by the read-ban filter: every print under a path containing `cov2d`. No cov2d-protected path is cited.

## 2. Nothing to delete

eav139's `state/hpss-provenance-20261211/HPSS-TOP6-PROVENANCE.md`, **PR #2075, MERGED** at
`628df3446e10d7b2a8251c3a68208ed02b1c9fee`. Its blob there (`c365ef13…`) equals the one at the PR head `7d2e010f`
that this draft was written from:
- `:16`: "all six are NEEDED";
- `:22-27`: the six rows (322 + 74 + 51 + 26 + 22 + 12 = 507 GB). The "other copy" column: rows 1, 3 and 6 have
  none recorded; rows 2 and 5 are pscratch only; row 4 is on CFS.
- `:5`: the 541.1 GB total, which is cov2d's `du` listing as relayed by the director. The draft uses it only as
  "541 GB in use", and it agrees with 503.95 GiB = 541.1 GB.
- Its stated limits are at `:61-66`.

## 3. Projection (`sizes.py` gives `sizes.txt`; every size is derived from a committed measurement)

The measured basis is the universes class archive, from the committed list (list.tsv in
`5DC/ensemble-20261207/copy-20261209/runs/universes-list/universes-list-fetch-20261211T125750Z/s.out:64`, sha256
`7a33c66e…`):
- 186 weight columns of 131,399,136 B each;
- 755,530 B of other evidence per column;
- a union side file of 646,600 B;
- the central table of 1,215,420,643 B (`:72`).

The declaration (`5DC/ensemble-20261207/ENSEMBLE-DECLARATION.md`) agrees: a column is 0.1314 GB (`:421`), and a
table is at most 1.2154 GB (`:406`).

**Two rows per reproduced class** (the director, 2026-12-11): a 135 reproduction (C-REPEAT against the stored
references) and a 139 production, each of the same size. `ENSEMBLE-DECLARATION.md:166-176` lists 139.57 inputs for
every class below (central, stat, seeds, universes, laterals, C_resp, run periods). The universes 135 reproduction ran
(DEF 135 on the 135 inputs: its table's argv `of_inputs_5d.npz` `07fccc1a…`, no `--definition`, so
`ensemble_data.py:53` DEFAULT_DEFINITION "135") and is the 24.03 GiB archive, so it sits in "now"; only its 139
production is projected. Stat's 1,950 is the decided addition (one row). The (B) re-runs and tune side files are one
row each, as before.

| row | count, file:line | how the size is formed |
|---|---|---|
| universes (139 production only) | 175, `:214` | 175 × per-column + 1 table |
| central | 1, `ENSEMBLE-DECLARATION.md:211` | 1 × per-column + 1 table |
| stat, set A now | 50, `:212` | 50 × per-column + 1 table |
| stat, set A added | 1,950 (2,000 after the pilot, Joseph), `:212` | 1,950 × per-column |
| seeds | 80, `:213` | 80 × per-column + 1 table |
| laterals | 10, `:215`; one table per dump, `:403-404` | 10 × per-column + 10 tables (upper bound) |
| C_resp | 11, `:216` | 11 × per-column + 11 tables (upper bound) |
| run periods | 34, `:217`; 4 tables, `:403` | 34 × per-column + 4 tables (upper bound) |
| (B) re-runs | 10,211 deduplicated, `:244` (F0 8,545 + model spread + LL5D 1,662, `:218-224`) | 10,211 union side files + F0 products 1,581,514,109 B (`5DC/fd/retention-20261110/hpss-20261111/README.md:60`) + LL5D products ≤ 503,722,891 B (`5DC/fd/receipts-ll5d/hpss-u/README.md:3`) |
| held-out tune side files | 4,000, `:546-547` | 2.56 GB as stated there |

**Assumptions**, each stated in the draft or here:
- Every class with an (A) column archives the same per-column evidence as the universes class.
- The central-table classes each carry one copy of the table, as the universes archive did.
- The lateral, C_resp and period tables are at the stated bound.

**UNKNOWN** (no record gives a size), named in the draft:
- the coverage-toy family (`:550`, priced in its own package);
- the number of C-REPEAT witnesses per class (the universes class had 11 for 175, i.e. 186 columns);
- the products of the 4 model-spread data-prior unfolds.

## 4. Request

503.95 + 382.3 = 886.3 GiB. × 1.25 = 1,108 GiB, which is requested as 1,280 GiB (the director's ruling, 2026-12-11;
`sizes.txt`, last line; `sizes.py` asserts the padded need is within the ask). The margin covers the UNKNOWN rows and
the accounting lag. The earlier draft (305.1 / 809.0 / 1,011 → 1,024 GiB) counted each class once and omitted the 139
productions; the director's fact check found it.

## What the draft leaves out

It names no person, has no blinded number, and cites no cov2d-protected material. The NERSC username and the
signature are placeholders for Joseph.
