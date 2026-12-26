# deploy-cleanup-debug-20261226: remove a finished test's folder

The director's order of 26 December 2026. **First the read-only LIST on its own GO, then its facts in a small PR, then the DELETE on its own GO.** **Done:** the list ran on 26 December, and so did the delete,
once (`receipts/delete-20261226T181243Z`): exit code 0, `PRECHECK OK` and `REMOVED`, in 68 seconds. Nothing here is started again.

| | |
|---|---|
| goes | `/pscratch/sd/j/josephrb/ensemble-debug-arraysa-universes-20261211T022921Z`, all of it |
| what it is | the small test of 11 December, with four of the 175 variations, before their production run at 135 MeV |
| size | 79,177 files and folders (`receipts/list-20261226T134151Z/s.out.txt`), as in the listing of 12 December; 5.0 GB |
| nothing reads it | `confirm-20261226.txt`: ens-build's word and cov2d's |
| two checkouts | `deploy/wrapper` at 87277f09, a clone from GitHub, and its worktree `deploy/producer-4231b14d…`: 79,108 entries with `deploy` itself |
| the test's output | `debug`: 56 entries, 1.7 GB. Also `logs` 5, `job` 2, `tables` 2, and 4 at the top, counting the folder itself |
| **stays** | **`ensemble-arraysa-universes-20261211T033148Z`: the production run. The name is nearly the same** |

## Why the test's output isn't needed

- Its verdict, Slurm records and receipt are on main (`../arrays-a-run-20261211/debug-verdict-20261211.txt`). All four variations passed.
- The production run made all 175 variations itself, these four included. A copy of it is on tape, and the check of that copy passed (`../copy-20261209/runs/universes-hpss/hpss-check/verdict.txt`).
- Only the submission of the production run read the receipt inside the folder, on 11 December.
- **`references.tsv`:** the eight files on main (405de2cf) that name the folder, each with its reason. All are records. Limit: the search tool leaves out some folders with closed results.

## What the two programs check

Both hold the same block of checks, and a test compares it. The list prints the facts; the delete makes them again and stops at any difference to the committed list.

- **Outside the two checkouts** every file is known by name and size: 45 files and 26 folders, from the fetch of 11 December. A new, missing or grown file is named.
- **In each checkout:** the commit; every path that isn't the commit's, except Python cache files; commits that GitHub doesn't have.
- **Worktrees:** exactly the one inside the folder.
- **From outside:** links into the folder, among the entries of our scratch space and one level down in the `ensemble-*` folders. Also checkouts there that borrow its git objects. A link that lies deeper isn't seen: a
  search through all nine million files would take too long (cov2d).
- **Rights:** per part, how many entries aren't ours, or are folders that we can't write to.

**Whatever the list says, the delete also stops** if one of these isn't clean (`MUST` in `delete_deploy.sh`). The production folder is on its KEEP list, checked at the start and again right before the one `rm`.

**What neither sees:** a file whose change someone told git to ignore (`assume-unchanged`). No record shows that anyone did.

**If the delete breaks off half way,** it can't finish the rest, because the facts no longer fit. The rest then needs a new list and a new read. It has 900 seconds, for the facts again and the removal.

## Tests

- `test_cleanup.py`: 28 tests on a made-up scratch space, with a real clone and its worktree.
- `mutants_debug.py`: 50 planted faults, each must be found by the test named for it (`mutants.txt`).
- The launcher differs from `../deploy-cleanup-fs4-20261225`'s only in comments and the two pins; a test compares them.
- **Reader:** `review`.
