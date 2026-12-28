# Version 2's new covariance, with the missed events' own weights

**State:** the programs are written and tested. The control on version 2's own members is described at the end. The 180 runs of `../runs` are home and checked, and
review has read the programs. `GO.md` holds the director's lines for the one real run; they count once the director has merged them. The folder holds no value.

**Rules:** `RULES.md`, sha256 `1a5acd5ea50bacdb924e941736e8e30467afcd3288f61db4466110aeedefb204` (pull request #3006). In short: the 167 weight-only variations get new members, everything else stays,
the new covariance is adopted whatever it shows, and only a failed check stops it.

## What is made again

| Part of the covariance | New? | Check |
|---|---|---|
| the 34 blocks of the 167 variations (32 model bands, 2p2h, flux), in the sixteen cells | yes | limitation-resolver's own program (RULES.md, section 4) |
| the other blocks of the sixteen cells, and f | no | bit for bit version 2's (`v2_own_weights.py`) |
| C_resp and C_PL,5D | made again, because their records name the assembly | bit for bit version 2's (`v2_own_compare.py stay`) |
| C_e^infl and C_rep | yes, by the same rules | limitation-resolver's own program |
| the four muon binnings and their total | the 34 blocks now come from the new members' own values; the rest is scaled as before | control 8 of `v2_projection.py`; limitation-resolver's own program |

**The 2,801 events without a true q3 or W** get their own part in the 34 blocks. All other terms keep the assumption that they vary like the rest. Both ways are kept side by side
(`muon_blocks.npz`, with the old way under `assumed/`).

The muon bins mix two precisions: for the 167 variations the sums of the 2,801 events use the weights before they are rounded to float32, and for the central value the weights as stored. The effect is at most 6e-8 of these events' own part (director, 27 December 2026).

## The steps

1. `check_runs.py` in `../runs` passes for both steps and writes a `members.tsv` for each.
2. `mk_own.py` takes the files that the covariance needs out of the runs' archives, each at its sha256 in `members.tsv`, and writes `own.json`.
3. The director puts a file on main with the two lines that `run_cov.py` asks for. One of them holds the sha256 of `real_run.py`, `real-inputs.json` and `own.json`, so it says which new members it is for.
4. `run_cov.py --members new` makes a closed folder from the newest main and runs version 2's own chain in it: the assembler, the converter, C_resp, the run periods, `real_run.py`'s stages,
   the projection with its comparisons and figure, and last the comparison with the covariance before (RULES.md, section 5). It prints names, exit codes, times and sha256, and no value.
5. limitation-resolver calculates the same from the same members with a program of its own. Until the two agree, nobody opens a value.

**A step that doesn't end with 0 stops everything.** Nothing is repaired or run again in the same folder.

**Where the results go:** `docs/orchestration/state/v2-5d-own-weights-20261227/`, with version 2's file names and formats. Version 2's folder stays as it is.

**The projection's old checker is left out of the real run.** It scales the 34 muon blocks as version 2 did, so it can't check blocks that come from the new members' own values. limitation-resolver's program
takes its place. In the control nothing is new, so the checker runs there.

## What stops it (`nd-unfolding/v2_own_weights.py`)

- A run's file doesn't name its own run, product, weight files or flux universe. All five names are compared with `members.tsv` and with the product's own header, so two swapped files can't pass.
- A new product equals version 2's old one although the match says that weights change, or differs although nothing changes. In 8 variations nothing can change: EtaNCEL, MaNCEL, NormDISCC and NormNCRES, both directions each. The program
  prints how many products are equal, with their names.
- f, or a block that isn't made again, differs from version 2's in one bit.
- Tune v1's file doesn't give version 2's central sums again (control 8).

## Files

| File | What it is |
|---|---|
| `run_cov.py` | the launch script: the whole chain in one closed folder |
| `mk_own.py` | takes the runs' files out of the archives and writes the block `own_weights` of the assembly's inputs file |
| `check_old.py` | the control's last step: every number and every yes/no equal, bit for bit, to version 2's folder on main. Texts that differ are counted by kind |
| `sparse.txt` | the folders that the closed clone checks out |
| `test_run_cov.py`, `test_mk_own.py` | their tests. The programs' own tests are `nd-unfolding/tests/test_v2_own_weights.py` and `test_v2_own_compare.py` |

## The control

`run_cov.py --members old` runs the same chain on version 2's own members. It must give every number of version 2's folder again, bit for bit. It did, on 27 December 2026, from commit 03aa4f101092836b8b1765efedb2c8a7b39699b0
(04:17Z to 04:24Z, every step with exit code 0, the old checker included): 233 files that both folders hold, 7,898,537 numbers and 8,593 yes/no or empty values compared, none differs. The covariance tables of the sixteen cells are equal byte for byte.

The comparison was run three times, always on the results of that one run. As first written, `check_old.py` said FAIL with 545 differences. All of them were in the records and none in a result: folder names inside keys, durations, counts of the keys a search went through, and the
sha256 of `v2_own_weights.py`, which version 2 didn't have. After that it was changed to compare the same file with the same file in spite of the folder's name, and to set the other three aside on a line of their own (51 of them). review then found that a changed
yes/no value would have passed and that texts were counted without saying what they are. The third comparison repairs both.

2,373 texts differ: 1,298 name the same file in the other folder, 983 are sha256, 78 times and 12 commits. The other two are paths in `projection/inputs.json.txt`: the control read its own new assembly file, and its
copy of the assembly's inputs file (same sha256) has another name.

24 files are only in version 2's folder. They were made later by programs of their own (the correlation scan, the flux study, the note's figures, NuWro's CH prediction, CR139 and the supplement tables of the deposit), and this chain doesn't make them.

Receipts in `control-20261227/`: `control-log.txt` (the run, with the first comparison at its end), `steps.tsv` (every step with exit code and sha256 of its output), `check-old.txt` (the third comparison).
