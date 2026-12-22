# Staging the periods139 KI-113 fix validation's member (copy spec, ibu-chi, 2026-12-22)

**Ruling:** the director's ruling of 2026-12-22 on the periods139 KI-113 rerun plan (staging, item 1; director.md).
**Who stages:** cov2d alone opens the source directory `fd-ct-5b-20261030` and makes the copies, in its own window. That
directory is on ops' keep-list (`~/director-tools/hub/ops-nersc-cleanup-20261219/keep-list.txt`, line 71); it is not on
cov2d's protected list.
The director gives the stage its GO on this file's sha256. ibu-chi worked from committed records only and opened nothing.

This spec says only what must exist afterwards, with which bytes. The copy method, the window and the choice between the
two sources of file 3 are cov2d's.

## What it is for

The periods139 rerun (30 bootstrap members, KNOWN_ISSUES 113) needs one PASSING DEF 135 fix validation of class
`C_PL,5D` (`nd-unfolding/ensemble/ensemble_data.py:1020-1022`). Its member is `5b_PC_b3001_j-`: the task line is
`fd/receipts-ct/5b/5b-periods-steps.tsv`, step `ct5b_unfold_PC_b3001`. Its child argv takes `lat_npz` and `lat_bkg` from
`fd/receipts-ct/5b/run/inputs/check_PC.json`. The wrapper refuses a read outside its `--input-root`s, and the reference is
one of those reads, so all three files are staged side by side.

## Destination

`D = /pscratch/sd/j/josephrb/ensemble-periodsfix-stage-20261222`

- `D` is a NEW directory, created with a `mkdir` that fails if it exists. Nothing else is written there.
- cov2d confirms before the GO that `D` overlaps none of its protected paths.

## The three files

| # | file under `D` | sha256 | bytes |
|---|---|---|---|
| 1 | `lat_PC.npz` | `1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2` | 270,149,780 |
| 2 | `lat_PC_bkg.npz` | `69c3114448d8e69dbe30915cbae3b98cb5aeb852e125018ed787af52e607e6d5` | 5,363,360 |
| 3 | `5b_PC_b3001_j-.npz` | `dc2e887f5dc2bf58162c93db26d7e9b92f6d53e596dde6eb365d64969eb23ba3` | 86,570 |

**Sources**

- Files 1 and 2: `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/` under the same names. Digests:
  `check_PC.json` `files.lat_npz` and `files.lat_bkg`. Sizes: `stage0fetch-20261212/tables/stage4.json`.
- File 3, cov2d's choice of:
  - `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/PC/5b_PC_b3001_j-.npz` (`fd/receipts-ct/5b/run/preserve/INVENTORY.sha256:41`), or
  - tape: `/home/j/josephrb/mnv-at-risk-20261111/cpl.tar`, member
    `pscratch/sd/j/josephrb/fd-ct-5b-20261030/unf/PC/5b_PC_b3001_j-.npz` (`RELEASE-MANIFEST.tsv`, `C_PL,5D`, set PC, which
    also holds the digest and size). Retrieve it with `hsi get` of the tar to a scratch name, then Python `tarfile`,
    never `htar`, as `final-members-20261210/PERIOD-STAGE-SPEC.md` does.

**File 3 has no staged copy on record.** Its digest appears only in inventories, manifests, readouts and
`stage0fetch-20261212`'s run-4 table and pins, and that package's README records run 4 as merged, with no run.
Search: `git grep -l -F dc2e887f5dc2bf58162c93db26d7e9b92f6d53e596dde6eb365d64969eb23ba3 -- docs/orchestration` (8 files) @ 37e4e5a1c2196f651c4532573d4a1c843de1bb51

For files 1 and 2 this was not checked: many records name their digests, and those records were not read for a copy
elsewhere. `lat_PC_bkg.npz` under `ensemble-rebind139-20261217T082416Z` is a different, rebound file, not a copy of file 2.

**For each file, in this order:**

1. hash the source, and refuse if its sha256 or size differs from the table;
2. write the copy exclusively (never over an existing file), as an independent copy: no hard link, no symlink;
3. set mode `0444`;
4. re-hash the copy after the write, and refuse if its sha256 or size differs.

On any refusal, stop and delete nothing. The sources are read only: nothing under `fd-ct-5b-20261030` is written, moved,
renamed or re-moded.

## The receipt (committed; the validation's table is generated from it)

- One line per file, in the format of `staging-20261208/run-20261208T094415Z/c.out`:
  `RECEIPT<TAB><abs path><TAB><bytes><TAB><mtime_ns><TAB><sha256>`. The mtime_ns is the copy's, read with `os.stat` after
  the chmod.
- One line per file with the source path and the source's sha256 as hashed in step 1.
- One line `META<TAB><json>`: file 3's `meta`, exactly as
  `python3 -I -c 'import json, numpy, sys; print(json.dumps(json.loads(str(numpy.load(sys.argv[1], allow_pickle=False)["meta"])), sort_keys=True))' D/5b_PC_b3001_j-.npz`
  prints. The table generator takes the member's reference code digests and input pins from it.
- `ls -la --time-style=full-iso D` after the chmods.

## What waits on it

The validation class's table is generated from the committed receipt, so its debug run waits on this stage. The code and
tests for the class do not. `D` is kept until the rerun's class verdict is committed.
