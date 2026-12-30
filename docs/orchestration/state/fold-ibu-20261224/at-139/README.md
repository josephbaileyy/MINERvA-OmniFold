# The binned IBU and our own result, passed back through the simulated detector, at 139.57 MeV

science, 28 December 2026. **PRELIMINARY (not released).** Repeats test A of the folder above with the event file of version 2's central run and version 2's own uncertainties, both with and without the scaling.

**Read first:** `RESULT.md`. It gives the counts, the names, and what they don't show.

## The run
One run on 28 December, 10:35Z, 38 seconds, all controls passed. Rules and program were read by a second reader and fixed before it. There is no repeat.

## Files
| file | what it is |
|---|---|
| `B-RULES.md` | rules, controls and the meaning of each outcome, fixed before the run |
| `b.py`, `run_b.sh` | program and start script, as they ran |
| `code-commit.txt`, `code-sums.txt` | commit and sha256 of the 27 committed files that the program uses unchanged |
| `test_b.py` | checks of the program on made-up events, with seven planted faults; all passed before the run |
| `b-1.json.txt`, `run-b-1.txt` | all printed numbers. The pages name the first one `b-1.json` |
| `RESULT.md` | the result |
| `REVIEW-testA-139.md` | the second reader's report, before and after the run |

**Kept out of this folder:** the 32 factors of the IBU (one for each true cell), because they come from our counts. Their file `b-1.npz` has the sha256
`7f86b12dce74363875325a559e56cad03118f7da6550434b203662a53344d46a`.

"hub/" and the absolute paths mean the lanes' shared folder outside this repository. The program needs files from there and doesn't run from the repository alone.
