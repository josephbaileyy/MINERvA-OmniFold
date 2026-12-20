# cov2d purge audit: HPSS coverage of the 36 protected paths (cov2d, 2026-12-06)

**Why.** NERSC purges a pscratch file 56 days after its last access. LR's lstat-only probe (8a873da3) showed three of
cov2d's protected originals reaching that window by 12-27/12-28, and a protected directory's own atime says nothing
about the files under it. The director made this cov2d's priority on 2026-12-06: list the protected directories'
files, find which have an HPSS copy, archive the rest without moving a protected atime, and report what is left.
No file is touched or refreshed to evade the purge. Every read of an original here is O_NOATIME, and each run checks
the originals' atimes after.

## What ran (each on its own director GO, inside a held cov2d window, rev 8b guard CLEAR)

| step | script (sha256) | output (commit) | result |
|---|---|---|---|
| A: stat-only listing of the 27 protected directories | `cov2d_protected_listing.py` `f0346220` | `listing-20261206T135432Z/` (e4eb1557) | 24 roots listed, cap hit in the 25th; guard_trips 0; no directory atime moved |
| B: three protected files, staged O_NOATIME copies, tar + hsi | `cov2d_protected_hpss.sh` `f50c1d9d` | `protected-hpss-20261206T171351Z/` (ba5733b9) | archived and retrieve-verified; the 3 originals' atimes unchanged |
| B′: 8,027 files, 4.78 GB, streamed tar into `hsi put -` | `cov2d_protected_stream_hpss.sh` `da20d814` | `protected-stream-20261206T181015Z/` (8da4464e) | 8027/8027 members equal (own verifier and GNU `tar -tvf`), stream sha equal; 8027/8027 originals unchanged |
| A rev 2: re-listing of all 27, cap 1,000,000, CFS quota | `cov2d_protected_listing.py` `19639515` | `listing-20261206T181445Z/` (f05a00f4) | 27/27 roots, 459,201 rows; guard_trips 0; no directory atime moved |

The HPSS archives:
- `/home/j/josephrb/cov2d-protected-hpss-20261206/cov2d-protected-20261206.tar`: `playlist_flux_audit.root`
  (baseline_flux; its window had opened on 2026-11-22), `fd-1b-staged-20261102/stage1/in/flux_universes.npz`,
  `fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz`.
- `/home/j/josephrb/cov2d-protected-stream-20261206/cov2d-protected-stream-20261206.tar`: the 8,027 files of
  `stream-list.json` (member names are the paths without the leading `/`; restore with `cd / && tar -xf`).

## Coverage of the protected paths whose files reach the window by 2027-01-15

On HPSS, by exact file or member:
- `fd-1b-20261030/pins.json`: in `/home/j/josephrb/fd-1b-20261030/stage2.tar` (2026-11-01; receipts-1b/stage2).
- `fd-1b-inv-20261101/i0/in` (397 files): in `/home/j/josephrb/fd-1b-inv-20261101/i0.tar` (2026-11-01 19:23Z);
  every file's mtime predates the tar. `s1_assembly.npz` is also in B.
- `nd-unfolding/of_inputs_5d.npz` (`07fccc1a…`) and `s5c-20260924/runs/p2/bkg_dump.npz` (`2addac8f…`): in
  `/home/j/josephrb/mnv-at-risk-20261111/shared_inputs.tar` (retention-20261110/hpss-20261111).
- B's three files and B′'s 8,027: `s5p-20260926/bank_detector`, `fd-f1-20261027/f1b3/prep`, 26 of `baseline_flux`'s
  27 files (corrected 2026-12-07: this line said "all of"),
  `cov2d-inputs-20261104`'s five small files, `cov2d-run-20261104` except `pseudo/`, `2d-closeout-re2-20261023/partb/out`
  (with `ER/xsec.root`), the paper-anc `cov_ptpl_minerva_inclusive_6GeV.root`, `cov2d-re2shapes-20261114`,
  `cov2d-g2r-20261112`'s data, and every `ll5d-*` data file.
- Not archived by B or B′: `baseline_flux/flux_integral_universes_MEFHC.root` (6,396 B). The rev-2 listing
  (`listing-20261206T181445Z`) shows 27 files in `baseline_flux`; `stream-list.json` holds 26 of them, and B's
  `playlist_flux_audit.root` is one of the 26. tier3-design's staged copy of this file
  (`ibucov-f-run2/stage/flux_integral_universes_MEFHC.root`, sha256 `5eecae84…` in
  `staged.txt:1`) goes to tape in cov2d's small tape job (`stage5-hpss/`).

Still to archive (B″, a list-only rebuild of B′, planned 2026-12-07): the 537 data files, 3.26 GB, of
`cov2d-re2shapes-20261115`, `cov2d-cr-g2r-20261116` and `cov2d-xk-g2r-20261116` (window from 2027-01-11).

Copied to the project disk (CFS) on 2026-12-07, under Joseph's word ("you can do it on CFS", "the CFS is fine too";
`docs/orchestration/DECISION-20261207-cfs-copy-three-sets.md`, CATALOG row 285). These were listed here as "Waiting on
Joseph" until 2026-12-07. Each copy is verified by sha256 against its source, and no protected atime moved:
- **Set 1**, the twelve 2D per-playlist universe files (171,136,616,965 bytes), at
  `/global/cfs/cdirs/m3246/josephrb/universes-2d-per-playlist-20261207/`. A verify-only second pass from another login
  node confirmed it. Records: `cfs-set1/copy-20261207T043503Z/` and `cfs-set1/copy-20261207T044411Z/`.
- **Set 2**, `2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root` (171,117,087,867 bytes). It was copied
  from tier3-design's sha-pinned stage copy (`220c479e…`), so the protected original was not opened. It is at
  `/global/cfs/cdirs/m3246/josephrb/universes-2d-merge-20261207/`, and a verify-only second pass from another login
  node confirmed it. Records: `cfs-set2/copy-20261207T182249Z/` and `cfs-set2/copy-20261207T183146Z/`.
- **Set 3**, `nd-unfolding/bank_sweep_5d_bkgaware` (701 files, 71,581,937,610 bytes), at
  `/global/cfs/cdirs/m3246/josephrb/bank-sweep-5d-bkgaware-20261207/`. Each file was re-read on CFS and compared with
  its source sha256 in the same connect; there was no second-node pass. Record: `cfs-set3/copy-20261207T124607Z/`.

The HPSS quota read 464 of 512 GiB at 12-06. CFS m3246 read 90.51 of 100.00 TiB at 12-06 18:14Z
(`listing-20261206T181445Z/quota.txt`), before the three copies, which add about 414 GB.

Accepted at risk, with the director's default (Joseph may veto):
- `cov2d-run-20261104/pseudo/` (1,520 files, 93.3 GB): regenerable, recipe below.
- `cov2d-inputs-20261104/runEventLoopOmniFold_MEFHC.root` (2.14 GB): a staged copy of the CFS original
  `/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root`, which CFS
  does not purge.
- Every `deploy*` clone under the protected directories (including all of `cov2d-g2r-deploy-j1`): git checkouts,
  recreated by cloning at the commit their campaign records.

Search: the HPSS records were found by `git grep` at main 636085bf over every committed file mentioning `HTAR`,
`htar `, `hsi `, `hashverify` or `/home/j/josephrb/` (400 files), for each protected path in absolute and
P-relative form and for each root's basename in tar/htar/hsi commands; plus the retention archive's ten manifests.

## Regenerating `cov2d-run-20261104/pseudo/` if it is lost

The pseudo-data were written by COV2D's pseudo-data jobs, one per truth, from fixed seeds:
- **G18:** job 60848251 (`cov2d-pseudo_G18`), deploy at M `cb31611ca8b96ed2d1eeb809fda7236e56645863`, 2.41 node-h;
  301 natures (300 toys and the realization). Receipts and record: `fd/receipts-cov2d/pseudo/G18/` (`pseudo_b.json`
  `230f6918…`).
- **AR23:** job 60889690 (`cov2d-pseudo_AR23`, the A2 rerun), deploy at M
  `a60547692df5f963e428cdfe4661fc51ab785b7b`, 2.53 node-h; 301 natures, the realization at seed 5,731,000. Receipts and
  record: `fd/receipts-cov2d/pseudo/AR23/` (`pseudo_b.json` `d50ef13a…`).
- **How:** the bound connect and submit scripts in those receipt folders, at the same M, with the same staged inputs
  (their sha256 pins are in the records), about 5 node-h in all at regular QOS.
- **What would change:** ROOT writes timestamps into each file, so regenerated files are equal in content but not
  byte for byte. Every pin of a pseudo-data file would have to be re-recorded: the two `pseudo_b.json` records; the
  COV2D and G2R receipts that pin `data_5731000.root` and `data_5721000.root`; and IBUCOV-F's `config.json`
  (`inputs/data/AR23` `7f2b1e71…`, `inputs/data/G18` `82c33320…`) with its staged copies.

## Files here

- The scripts, tests and mutation drivers for A, B and B′, with their receipts (`test-*.out.txt`, `mutants-*.txt`).
  B and B′ list their declared expected survivors with reasons.
- `stream-list.json` and `make_stream_script.py`, which rebuilds `cov2d_protected_stream_hpss.sh` byte for byte.
- One folder per connect's output, committed before it was read. Each 70–83 MB `listing.json` is stored gzipped with
  the raw bytes' sha256.

protected-listing (connect_protected_listing.sh, cov2d_protected_listing.py): CLOSED 2026-12-19 (DIR D01 sweep e1cc7882): laptop-only; refuses on the fleet at pmset; it reads the NERSC cert, so never port it as is. Revival = a new fleet rev with a check-only against the real window.lock first.
