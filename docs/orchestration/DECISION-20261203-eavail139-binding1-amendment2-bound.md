# DECISION 2026-12-03: EAVAIL139 binding 1, amendment 2 is bound, and the re-run's M is named

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- `EAVAIL139-BINDING-1.md`, sha256 `7f62c8c8…`.
- DECISION-20261202-eavail139-binding1-amendment1-bound, which bound amendment 1, `54c55c1b…`.
- Job `62433042` ended `FAILED|11:0` on 2026-12-02 (19:09:23-19:15:05Z). It STOPped after step A1, because A1's
  receipt reported an atime move on its ROOT-opened omnifile
  `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root`. The receipts are in PR
  #1658.
- cov2d's verdict was NO EXPOSURE. That file is not among the 36 protected paths and is named by none of the 297 atime
  files, and both protected inputs that were read show an unchanged atime.

## What is bound

`EAVAIL139-BINDING-1-AMENDMENT-2.md`, sha256 `92dbbc592fc7be2707d952857bc902e523956edadc91b2242e0114b31647a770`, merged
in PR #1659 (route v). The driver may record and continue past an atime move only on an EXEMPT ROOT read. All four of
these must hold:
- the path is EXACTLY one of binding 1's three declared ROOT-opened omnifiles (`root_unprotected_inputs`);
- the path is not a protected path and does not lie under one. The ancestor test was added after cov2d's 12-02 note,
  given the FLUXU incident;
- the opener is exactly `root_opener`, the patch tool's ROOT_OPENER;
- every GUARDED field (`mtime_ns`, `ctime_ns`, `size`, `ino`, `dev`) is present and equal before and after.

Such a move is RECORDED, as `root_atime_moved` in `steps.json` plus a printed `[b1]` line. Every other atime move is
still a STOP, as is any change to a guarded field. The receipt's `atime_changed` must equal the exempt paths in order,
and stdout's must equal the receipt's. The config schema is `eavail139-b1/2`, and the namespace is NEW:
`/pscratch/sd/j/josephrb/eav139-b1-run2`. `eav139-b1-run1` is left as evidence.

**Reviews:**
- The director read both job.py diffs and the make_config diff.
- cov2d fenced the full config read set (30 paths: run2 0 hits; the 3 omnifiles 0 hits exact, ancestor or atime) and
  re-checked at `cf25774d`.
- Harness 72 passed; mutants 68/68 killed. The new mutants are tied to their cases: exempt-protected, basename,
  prefix, under-protected-dir, no-slash, guarded-ignored, opener-ignored, record-dropped, and config-keys-unchecked.

## The re-run's M

**M = `d5bb450838ffc98e2862a8a705644ee4c700fbec`**, PR #1659's merge commit, on `origin/main`. The director re-hashed
these files at M from git objects:

| file | sha256 |
|---|---|
| `EAVAIL139-BINDING-1-AMENDMENT-2.md` | `92dbbc592fc7be2707d952857bc902e523956edadc91b2242e0114b31647a770` |
| `eavail139_b1_job.py` | `a4a8d8ddac4de51900d158dbef3b63b3981e6c323a43c6ca2476690fe46b66c2` |
| `eavail139_b1_connect.sh` | `cdbda35e1a551b018d8024763179597e55509a9045e5fd20424aeae5ccb629ab` |
| `config.json` | `dc7a0f3cf90f14fa7cd97887c6733fff9ccaa1dc4998c57719d61f7a66321747` |
| `make_config.py` | `1700b60b3a17b33b3568790ae45075f81a233c782911dea32fe73d6009029fc4` |
| `fill_connect.py` | `89559149eb03a98ca41bd6254fa2543db77a5fc21eb9376294512bf0ba3b660a` (unchanged) |
| `protected-list.txt` | `8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79` (unchanged) |
| `eavail139_b1.sbatch.template` | `7a5e9c04c6df0b4c9b33232d00ed812739427d7141acc3295f8bcaec325738ef` (unchanged) |
| `nd-unfolding/eavail139_patch.py` | `52a5eda1…` (unchanged) |
| `EAVAIL139-BINDING-1.md` / `-AMENDMENT-1.md` | `7f62c8c8…` / `54c55c1b…` (unchanged) |

## Conditions for the submit

- A worktree at M, via `new_wt.sh`, with HEAD == M and a clean tree.
- The connect's own `--check-only` passes at M first.
- A fresh cov2d ack through its window.lock wrapper, after cov2d re-verifies at M.
- The director's GO.
- caffeinate, AC power, ServerAlive. The cert is valid to 2026-12-03T23:17:35Z.
- The JobID goes verbatim to cov2d and the director. The fetch afterwards uses the approved `launch_fetch.sh`
  (`b39a9db0`), re-pinned for the new job and M before use.

Binding authorizes nothing by itself.
