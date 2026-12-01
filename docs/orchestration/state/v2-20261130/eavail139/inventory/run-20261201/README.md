# EAVAIL139 Part 1 inventory: the run of 2026-12-01 (raw output, committed before it is read in detail)

**The authority:**
- the director's GO on the script's sha256 `a99c5d51cf8b82add5acfc0f07f04c4e56c44c1de17cbe2d6a6ae4f3b8c09738`, at
  `a6ab0e5b` (#1572);
- cov2d's `ACK-COV2D-EAVP1-20261201T013027Z` (guard `6318606d…`, GUARD CLEAR, its path list re-checked clean);
- the cert checked separately and unpiped (`cert.txt`).

**The script.** It was extracted from the git object at `a6ab0e5b` into a new empty directory, and its sha was
re-checked immediately before the run. `script-as-run.py.txt` holds the same bytes, sha `a99c5d51`.

**The command,** once:
`ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 dtn01.nersc.gov 'env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -' < eavail139_inventory.py > inventory.jsonl 2> inventory-err.txt`

**The run:**
- dtn01.nersc.gov, from 01:31:24Z to 01:33:49Z (`start_utc.txt`, `end_utc.txt`);
- ssh rc 0 and script exit 0 (`rc.txt`); `inventory-err.txt` is empty;
- `inventory.jsonl` has 54 lines: a header, 52 entries and an end line, which reads `"failed": 0`.

**cov2d's terms, checked at END:**
- 0 records have `"ok": false`;
- all 6 PROTECTED entries have policy `protected`;
- none of them, and none of their directory entries, has a sha256 or `"hashed": true`.

**The first hashed file:** `runEventLoopOmniFold_5D_MEFHC.root`, 4,825,716,683 B in 4.5 s, about 1.07 GB/s.

The detailed reading (which inputs exist, recorded shas against the measured ones, and sizes for Part 2) follows in a
separate commit.

## The reading (a separate commit, after the raw output above)

`summary.txt` has one line per entry: the size, the entry count, how many files were hashed, the policy, and any
recorded-sha comparison. It was derived from `inventory.jsonl` by a short script; the jsonl is the record.

- **Every one of the 52 entries exists**, and none failed.
- **Recorded shas checked in the script, all matching:**
  - `runEventLoopOmniFold_5D_MEFHC.root` (`b6d2651c…`);
  - RE-1's 3D and 4D omnifiles (`7db0c27c…`, `5a1a7b9d…`);
  - `minos_rescaled.npz` (`8912376e…`).
- **Against committed manifests.** 386 files were hashed in all. 78 of them are named in a committed sha manifest:
  - `receipts-ct/preserve/INVENTORY.sha256` and its 5B and F1 counterparts;
  - sf1's `inputs-sha256.txt`;
  - RE-1's `SHA256SUMS.inputs`.

  All 78 match, with 0 mismatches.
- **Sizes for Part 2** (lstat; not hashed where the policy says so):

  | input | size |
  |---|---:|
  | `…_universes_full.root` (the npz's producer) | 169.97 GB |
  | `…_universes_full_bkgaware.root` (the bank's and the detector's source) | 171.12 GB |
  | `bank_sweep_5d_bkgaware/` (protected; 701 files) | **71.58 GB**, the copy under cov2d's terms |
  | `bank_detector/` (protected; 33 files) | 2.13 GB |
  | CFS laterals (21 entries: the 10 omnifiles and their logs and sums) | 538.45 GB |
  | MP-1 lateral npz (22) / merged (11) | 17.34 / 53.25 GB |
  | 5B merged / dumps | 9.68 / 6.25 GB |
  | W2b lateral / merged | 4.73 / 14.52 GB |

- **The protected entries.** All six were handled lstat-only, and none was hashed. `f1b3/prep/` has 4 entries, 2 of
  them files; `2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root` exists.
- **Rate.** The first file hashed at about 1.07 GB/s on dtn01, and the whole run took 2 min 25 s.
