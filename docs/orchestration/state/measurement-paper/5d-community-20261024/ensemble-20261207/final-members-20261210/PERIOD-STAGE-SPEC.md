# Staging the final-members job's period member P (copy spec, limitation-resolver, 2026-12-10)

**Ruling:** the director's ruling of 2026-12-10 on the final-members plan (R2). P is the run-period member `5b_ALL_b-_j-`
(class `C_PL,5D`).
**Who stages:** cov2d stages it, in a window, as ENSEMBLE §2.1 rows 1155–1156 say ("copy needed: in cov2d's
package"). The director gives the stage its GO on this file's sha256.

This spec only says what must exist afterwards, with which bytes. The copy method, the window, and the choice between
the two named sources are cov2d's.

## Why these files

- P runs `ensemble_data.py --writer s5p_numerics`. Its argv is the child `s5p_numerics` argv that
  `fd_ct_period_inputs.run_unfold` builds from the committed `fd/receipts-ct/5b/run/inputs/check_ALL.json`
  (`fd_ct_period_inputs.py:316-324`). The child reads that receipt's `lat_npz` and `lat_bkg`.
- The member's class comes from the frozen roster: `release-finegrid-20261207/RELEASE-MANIFEST.tsv:334` (C_PL,5D,
  `5b_ALL_b-_j-.npz`, `573effcb…`, 95,555 B, on tape in `cpl.tar`).
- The wrapper refuses any read outside its `--input-root`s, and its `--reference` is one of those reads. So the
  reference is staged beside the inputs. It is not fetched to the job's `refs/` directory.

## Destination

`D = /pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods`

- `D` is a NEW directory, created with a `mkdir` that fails if it exists.
- It sits inside the `ensemble-stage-20261208` namespace, which cov2d confirmed overlaps none of its protected paths
  (ENSEMBLE §6, "What follows the first pilot's failure").
- Nothing else is written there.

## The three files

| # | file under `D` | sha256 | bytes | source (cov2d's choice where two are named) |
|---|---|---|---|---|
| 1 | `lat_ALL.npz` | `6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f` | 1,548,311,762 | the ALL period dump (`INPUTS.tsv:1155`), OR MP-1's `lat_zero.npz` (`INPUTS.tsv:765`). The two are byte-equal: `check_ALL.json` `all_vs_mp1_zero.lat_npz_bytes_equal` is true, with `mp1_sha256.lat_npz` equal to this digest. |
| 2 | `lat_ALL_bkg.npz` | `a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef` | 28,494,515 | the ALL period background dump (`INPUTS.tsv:1156`; `check_ALL.json` `files.lat_bkg`). It is NOT MP-1's `lat_zero_bkg.npz`, which is `f09727d0…`. |
| 3 | `5b_ALL_b-_j-.npz` | `573effcbb1f7b350c55fba89fe007066df2dd01dc4ae665d2d55cfbda3192bab` | 95,555 | tape: `/home/j/josephrb/mnv-at-risk-20261111/cpl.tar`, member `pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/ALL/5b_ALL_b-_j-.npz` (`RELEASE-MANIFEST.tsv:334`). Retrieve it as `pilot_refs.py` does: `hsi get` of the tar to a scratch name, then Python `tarfile`, never `htar`. |

**For each file:**
- write it exclusively;
- set mode `0444`;
- re-hash it from the copy after the write;
- refuse, deleting nothing, if the size or sha256 differs.

## The receipt (committed, then the table is generated from it)

- One line per file, in the staging receipt's format (`staging-20261208/run-20261208T094415Z/c.out`):
  `RECEIPT<TAB><abs path><TAB><bytes><TAB><mtime_ns><TAB><sha256>`.
  The mtime_ns is the copy's, read with `os.stat` after the chmod, because the wrapper checks receipted reads by size
  and mtime_ns.
- One line `META<TAB><json>`: file 3's `meta`, exactly as
  `python3 -I -c 'import json, numpy, sys; print(json.dumps(json.loads(str(numpy.load(sys.argv[1], allow_pickle=False)["meta"])), sort_keys=True))' D/5b_ALL_b-_j-.npz`
  prints. The table generator takes P's code digests and input pins from it. The run's code guard re-checks them
  against the producer clone.
- `ls -la --time-style=full-iso D` after the chmods.

## What waits on what

- m5–m7g do not need this stage. They run without P (the `submit` roster).
- P's table (`tables/period-members.json`) is generated from the committed receipt, and the generator refuses
  without it. So the `submit-p` roster and its smoke wait for this stage and its receipt.
