# deploy-cleanup-fs4-20261225: remove T0's finished code copy

The director's order of 2026-12-25 (plan line 54, planned for 28 December). It frees files for the joint tests' main run. **First the read-only LIST on its own
GO, then its counts in a small PR, then the DELETE on its own GO.** **Done:** the list ran on 26 December, and so did the delete, once (`receipts/delete-20261226T035557Z`): exit code 0, `PRECHECK OK` and `REMOVED`. Nothing here is started again.

| | |
|---|---|
| goes | `/pscratch/sd/j/josephrb/fs4-20261210b-deploy`, all of it: the folder itself is the clone |
| commit | `c235a9d139955c2219603e7d44bb41c2f09b901a`, on main |
| made by | `../fs4-t0-fleet-20261214/receipts/deploy-20261217T132728Z/s.out.txt`: a plain clone, clean, 2.0G |
| files and folders | 57,376: 51,565 files and 5,811 folders (`receipts/list-20261226T022024Z/s.out.txt`). 57,375 in the listing of 19 December |
| the files add up | 51,513 of the commit + 28 in git's own folder + 24 Python cache files = 51,565 |
| git's own folder | 28 files. A fresh clone has about 30 |
| **stays** | **`/pscratch/sd/j/josephrb/fs4-20261210b`: T0's results. The same name without `-deploy`** |

## What the list prints and when the delete stops

- **Everything that isn't in the commit, by name.** Only two things are allowed besides the commit's files: git's own folder and Python cache files
  (`__pycache__/*.pyc`). `git status` compares the rest with the commit: changed, missing, added and ignored files. Empty folders, pipes and the like, which git doesn't
  report, are looked for separately. The list prints up to 2,000 such paths and their full number.
- **The delete checks the same again and stops before removing anything** if there is even one such path, whatever the list said. It also stops if the files, folders or
  `git status` lines differ in number from the committed list, if the commit differs, or if a folder isn't ours or isn't writable. It never changes permissions.
- **Two more stops, for work that would be lost without a trace among the files:** commits or stashes in the clone that its remote doesn't have, and other folders that are
  worktrees of it.
- **If the list names any other path:** stop, and send the names to fs4-readout and cov2d.

## The mix-up with T0's results

- Paths are compared whole; no wildcard is used. The only `rm` takes the one pinned path.
- T0's results are on the script's KEEP list, checked before everything else and again right before the `rm`.
- Tests plant exactly this mix-up. In the hardest one, a clone at the right commit with the right counts lies at the results' path: only KEEP can tell, and it stops. Without KEEP
  the same test shows that the folder would be gone. Links in either direction stop too. In every test that deletes, the results stay byte for byte.

## Changes to the last version

The three scripts are `../deploy-cleanup-20261220`'s rev 10; `vs-rev10.diff` is the whole difference, and a test takes it back to rev 10's bytes. **The launcher differs only in comments
and the two sums.** In the other two:
- The folder itself is the clone (before: a `deploy` folder with a wrapper and producers), so the folder goes too.
- New: the other paths by name, own commits, worktrees; the list now also counts git's own folder and switches off a repository's own `fsmonitor` helper, as the delete already did.
- KEEP has one more line. Its six old lines and its check are unchanged.

Rev 10's six folders are separate and don't wait for this, nor this for them.

## Who reads the folder

- **`references.tsv`:** every file on main at bf0d6c7d that names the folder, in full or as `$OUT-deploy`. All are records or plans of T0, or its launch script, which has run.
- **The owner's word:** `fs4-confirm-20261225.txt`.
- **Limit of the search:** the search tool leaves out some folders with results that are closed to this lane. fs4-readout checked the scripts on main itself.
- **What the list can't see:** a file whose change someone told git to ignore (`assume-unchanged`, `skip-worktree`). No record shows that anyone did.

## Tests

- `test_cleanup.py`: 45 tests on a real clone in a temporary folder.
- `mutants_fs4.py`: 48 planted faults; each must be found by the test named for it. Result: `mutants.txt`.
- The launcher is FROZEN in `login-pins.txt`, as rev 10's is; its tests run through `launch_suites.py`.
- **Reader:** `review`.
