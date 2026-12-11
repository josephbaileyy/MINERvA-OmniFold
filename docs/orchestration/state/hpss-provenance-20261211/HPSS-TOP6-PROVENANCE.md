# HPSS top six archives: provenance and dependence (decision support, 2026-12-11)

**By** eav139, for the director, who takes the allocation-or-deletion choice to Joseph.

**Why.** HPSS is at 541.1 of 549.8 GB. The sizes below are cov2d's `du` listing (PR #2074), as relayed by the
director; that listing was not opened here. The four `cov2d-*` archives are excluded: cov2d keeps them.

**Method.**
- Read-only, against committed records at origin/main `f8e1f800`.
- No cluster contact, and no cov2d-protected path or receipt opened.
- Consumers were searched two ways: by sha256 prefix, and by file name, across code and records.

**NOT a proposal to delete anything.** The director's recommendation to Joseph is to request more allocation, with
no deletion by default.

**Result: all six are NEEDED.** No deletion candidate remains among them. A first version of this table, sent by
message, named two quoted-products files (≈219 GB) as unconsumed. That rested on a search by sha256 only. A search
by file name shows that both are read by current code (row 1), and the message was corrected the same hour.

| archive (GB) | preserves | created by | printed or bound dependence | other copy | call |
|---|---|---|---|---|---|
| `mnv-quoted-products-20260812` (322; 36 per-file objects) | the 36 files the 2026-08-12 publication quoted | `nd-unfolding/uq_5d/sbatch_hpss_protect_quoted_products.sh:11-16`, under `AUTHORIZATION-20260812-hpss-copy-and-delegation.md`; hashverify 36/36 in `RECEIPT-20260820-oi50-hashverify.md:1,152` | see the row 1 notes | none recorded; the CFS move proposed in the 08-12 addendum was deferred (`RECEIPT-20260812-hpss-space-audit.md`) | **NEEDED** |
| `mnv-5d-s1-inputs-20261024` (74) | the S1 universe weight bank (701 files, `bank_sweep_5d_bkgaware`) and detector dump (33), one tar `cc8353f7…` | `5DC/S1-PRESERVE-REPORT.md:1,62` (`5DC/S1-BINDING.md:98`); `CATALOG.md:343` | `5DC/REF-G1-DECLARATION.md:246` names it the verified copy; v1 stays at 135 MeV (`DECISION-20261206-eavail139-v1-stays-135-o5-diagnostic.md`), and this is v1's bank | pscratch only, purge-exposed (`5DC/FD-GENCMP-XCOV-SCOPING.md:210-211`) | **NEEDED** |
| `mnv-scalar5d-solecopy-20260925` (51) | the nine scalar-5D objects that had no other copy (see the row 3 notes) | `RECEIPT-20260925-d3-hpss-backup-of-nine-sole-copy-objects.md:1,23-24` (Joseph's D3) | printed claims trace to these bytes: `docs/publication/audit-20261008/CLAIM-TABLE-20261008.tsv:86` (U02, s_proj, from the graded pair) and `:89` (U05, `\pinnedBandsSqrtTr`, from `950f8cb1`); they are also the adopted trunk's rebuild inputs (`HANDOFF-20260924-preparation-for-scalar5d-campaign.md:40-44`) | none recorded; the originals were pscratch sole copies on 09-25, and their presence now is unmeasured | **NEEDED** |
| `mnv-ensemble-copy-20261211` (26) | the v2 universes class: 175 members, 1,572 files, 25.80 GB (ENS-COPY DONE, sums `d549a9ab…`) | `5DC/ensemble-20261207/copy-20261209/copy-specs.json:475`; the README's three phases. The HPSS-phase receipt is not on main yet | `5DC/ensemble-20261207/ENSEMBLE-DECLARATION.md` §7.3 requires the pscratch → CFS → HPSS chain | **yes**: CFS `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/`. This archive is the declared second copy | **NEEDED** |
| `mnv-5d-ct-3b-inputs-20261028` (22) | 42 npz (MP-1 S1 lateral and unf, W2b lateral and unf), tar `32c8b826…` | `5DC/FD-CT-PRESERVE-REPORT.md:1-27` (the director's ruling (2), 2026-10-28); `CATALOG.md:392` | **bound**: the v2 ENSEMBLE C_resp roster is `5DC/fd/receipts-ct/preserve/INVENTORY.sha256:23-33` (`5DC/ensemble-20261207/ENSEMBLE-DECLARATION.md:216`), and `:325-327` names its members as reference bytes; `5DC/FD-PSCRATCH-RETENTION-PROPOSAL.md:81` marks it the copy to keep | pscratch only, expiring | **NEEDED** |
| `mnv-at-risk-20261111` (12) | 10 group tars, 8,846 at-risk inputs (see the row 6 notes) | `5DC/fd/retention-20261110/hpss-20261111/README.md:1-12` (Joseph's 11-11 decision) | **bound**: `5DC/ensemble-20261207/ENSEMBLE-DECLARATION.md:325-326` cites "central product on tape (…/mnv-at-risk-20261111/central.tar, `RELEASE-MANIFEST.tsv:52`, `fb5cc679…`; it has no Git copy)"; the v2 final-members period stage reads `cpl.tar` (`5DC/ensemble-20261207/final-members-20261210/period-stage-20261210/stage_periods_login.py:36`) | none for `central`; the other groups were at-risk on pscratch by definition | **NEEDED** |
Search: mnv-quoted-products-20260812; mnv-5d-s1-inputs-20261024; mnv-scalar5d-solecopy-20260925; mnv-ensemble-copy-20261211; mnv-5d-ct-3b-inputs-20261028; mnv-at-risk-20261111; 950f8cb15c5a0bd7; 361090f94446260f; 7e4636a33e490f48; cc8353f7; afaaedaf; b51cda11; runEventLoopOmniFold_5D_MEFHC_universes_full.root; runEventLoopOmniFold_PC_MEFHC.root @ f8e1f800f30752c5abb1d2d518b32c0af9e5e12d

Paths without a directory prefix are under `docs/orchestration/`. `5DC/` is
`docs/orchestration/state/measurement-paper/5d-community-20261024/`.

## Row notes

**Row 1, quoted-products: what depends on it.**
- `docs/analysis-note/check_sec4_receipts.py` pins `state/quoted-products-digests-56760314.json`. That is a committed
  record, so deleting the bytes would leave the pin passing while its protection claim went stale.
- `RECOVERY-MANIFEST-20260924-preparation-epoch.md:81`: the adopted trunk's input `parent` (`4f168e83…`) is
  restore-tested from this archive.
- The three largest objects hold 80.9% of the archive. Each is read by current code:
  - `runEventLoopOmniFold_5D_MEFHC_universes_full.root` (170.0 GB, `afaaedaf…`, without background awareness) is a v2
    input. It is EAVAIL139 binding 1's `UFULL`
    (`state/v2-20261130/eavail139/binding1/make_config.py:28`) and step A1 in
    `state/v2-20261130/eavail139/inventory/eavail139_inventory.py:45,54`. It is also the default `--omnifile` of
    `nd-unfolding/eavailW_covariance.py:146`, and the PET lateral-band scripts read it.
  - `runEventLoopOmniFold_PC_MEFHC.root` (49.2 GB, `b51cda11…`) is read by
    `nd-unfolding/pet/dump_pointcloud_inputs.py` and `nd-unfolding/pet/sbatch_pc_downstream.sh`.
  - `uq_5d/universe_stage2_5d_bkgaware/uq_universe_5d_covariance_combined_bkgaware.root` (41.4 GB, `9f7b2f55…`) is
    named by 34 records, including the decision support for the adopted 5D covariance.

**Row 3, scalar5d solecopy: the nine objects.**
- the graded pair's `z-cv` and `z-mean` (`361090f9…`, `7e4636a3…`);
- `std_final5_candidate.root` (`950f8cb1…`, 42.3 GB);
- `uq_cov_mlsplit_5d` and `uq_cov_stat_5d`;
- `unified_throw_cov_5d`;
- the pilot's `z-mean`.

**Row 6, at-risk: the ten groups.** zero_loops, cpl, s1_cmodel_cresp_tables, f0b, rpd_dumps, central, cstat,
tier3_inputs, shared_inputs and prr.

## Limits

- "Other copy: none recorded" means that no committed record names one. It is not a scan of CFS or HPSS.
- Code outside the repository was not searched.
- cov2d's listing was taken as given for the sizes. This record does not re-measure HPSS usage, which `hpssquota`
  is known to report with a lag (`5DC/FD-CT-PRESERVE-REPORT.md` §3).
