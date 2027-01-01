# deploy-cleanup-three-20261229: remove three finished places on scratch

The director's order of 28 December 2026. **First the read-only LIST on its own GO, then its facts in a small PR, then the DELETE on its own GO.** The list ran on 31 December 2026 and ended well (`receipts/list-20261231T195424Z`, 77 s); its facts are in `delete_deploy.sh`. Nothing has been deleted. **Neither step runs while a job named `ll5d139*` runs:** both read links' targets. Reading a link's target moves the link's access time, and those jobs stop if that of an input moves. No script checks this, so both signed lines must say it. The delete makes the list's facts again and stops at any difference.

All three lie below `/pscratch/sd/j/josephrb`.

| name here | what goes | what it is | entries |
|---|---|---|---|
| `resmoke2` | `ensemble-ll5d-pilot-part-resmoke2-20261211/deploy`, **only this folder** | the code copy of a trial that failed on 11 December: a full clone at e52c0a88 and two worktrees | 106,022 on 12 December |
| `smoke-r` | `ensemble-final-smoke-reval-20261220`, all of it | the short test of 26 December, before the repeat of four F0 calculations | 84 files (2.8 GB), 51 folders with the checkouts' five; the code copy had 1,784 entries at its start |
| `submit-r` | `ensemble-final-reval-20261220`, all of it | that repeat, 27 December | the same numbers |

**What stays:** the other 105 entries of the first run (its products, references, tables, logs), and every folder with nearly the same name. They are on the KEEP list of `delete_deploy.sh`.

## What is lost

- **Of the first place:** nothing that GitHub doesn't have, if the list finds no own commits and no other files. The logs on main name paths in it.
- **Of the other two:** the arrays. Main keeps their sums, sizes, logs, run records and verdicts (`../final-members-20261210/smoke-r-run`, `submit-r-run`), not the arrays themselves. To have them again, someone would have to run the job again.
- **A side effect:** the launcher of these runs stops if the folder exists. Once it's gone, only the missing GO prevents a second run.

**Nobody reads them:** `references.tsv` gives a reason for each of the 21 files on main (f50d35fd530a6938883eccfc2679641677a647bf) that name one of the places. None is a program that opens them for later work. The 16 open pull requests add no file. Limit: the search tool leaves out some folders with closed results. ens-build's and cov2d's words: `confirm-20270101.txt`.

## What the list found

| place | entries | not ours or not writable | other paths, own commits, links or borrowed objects from outside |
|---|---|---|---|
| `resmoke2` | 106,022, and 105 that stay | 0 | 0 |
| `smoke-r` | 1,914 | 0 | 0 |
| `submit-r` | 1,914 | 0 | 0 |

It looked into 201 run folders and counted 469 others by name only. By their names, none of these is newer than 10 December 2026, so they are older than the three places (cov2d, `confirm-20270101.txt`).

**Still open before the removal:** cov2d's word on links from the NERSC home and on queued jobs, and the two places' lines on ops' keep list.

## What the two programs check

Both hold the same block of checks, and a test compares it. The list prints the facts for each place, and goes on if one can't be read. The delete makes them again and stops at any difference to the committed list.

- **Outside the checkouts** of `smoke-r` and `submit-r`, every file is known by name and size, from their fetches. In the first place only the three checkouts may lie. A new, missing or grown file is named.
- **In each of the 13 checkouts:** the commit; every path that isn't the commit's, except Python cache files; commits that GitHub doesn't have, by what the clone itself knows of GitHub's branches and tags. A clone with a git filter of its own fails, because `git status` would run that filter.
- **Worktrees:** exactly the known ones, all inside the place.
- **Links into the place:** among the entries of our scratch space, one level down in the run folders named below and in their `deploy/`, and at any depth in the 105 entries of the first run that stay.
- **Borrowed git objects:** checkouts in those run folders that use the place's, also as a copied worktree of its clone: at the top, one level down, and in `deploy/`. They are found by the run's folder name, because `deploy` alone would fit every run.
- **The run folders for these two looks** (`LOOK` in the shared block): `ensemble-*`, `fs4-*`, `eav139-*`, and every name with a date from 11 December 2026 on, because the oldest of the three places was made that day. cov2d compared these patterns with its list of protected folders on 29 December: they match none of them. A changed pattern needs a new comparison.
- **What the two looks leave out:** folders without such a date or with an earlier one, anything deeper, checkouts without a `.git` (bare ones), and our NERSC home. A folder that is itself a link is neither entered nor counted; if it leads into one of the places, it counts as a link. The list prints only how many folders it looked into and how many not.
- **What they couldn't read** is counted (`UNREAD`), without its name. The delete stops unless it's 0.
- **What stays of the first run:** 105 entries, with a digest of their names, sizes and link texts. The delete compares it again after the removal.
- **Rights:** per part, how many entries aren't ours, or are folders that we can't write to. The folder that holds the place is checked too (`PARENT`): if it were shut, the removal would empty the place and then fail.

**The delete checks all places before the first removal.** Whatever the list says, it also stops if one of these isn't clean (`must()` in `delete_deploy.sh`). If the list rules a place out, it leaves `TARGETS`, and its lines leave `FACTS`. KEEP is checked at the start and again right before each `rm`.

**What neither sees:** a file whose change someone told git to ignore (`assume-unchanged`). In the sparse checkouts of the two later runs, a file outside the chosen set counts only if it's there.

**If the delete breaks off half way,** it can't finish the rest, because the facts no longer fit. The rest then needs a new list and a new read. It has 900 seconds, for the facts and the removals. The cleanup of 26 December took 68 seconds for 79,177 entries.

## Tests

- `test_cleanup.py`: 46 tests on a made-up scratch space, with a real clone and its worktrees for each place.
- `mutants_three.py`: 96 planted faults, each must be found by the test named for it (`mutants.txt`).
- The launcher differs from `../deploy-cleanup-debug-20261226`'s only in comments and the two pins; a test compares them.
- **Reader:** `review`.
