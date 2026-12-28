# The injected W shape at 139.57 MeV: grade of the one run

**PRELIMINARY. Simulation only.** Closed to the COVFIX and tune-generator lanes, in the hub and here.

**Rules:** `../w-injection-139-20261223/DECLARATION.md` (sha256 `b83a50beefa678d1f57ad8d936ecdd1c8a33e869e5a7c2120c850d635d26dc49`), bound on 23 December 2026, before the run.

**Run:** job 63796451, once, no repeat, 0.31 node-hours (limit 0.5). The launch package is `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/winj139-20261223/`.

| file | what it is |
|---|---|
| `GRADE.md` | the grade, as the program printed it |
| `grade_winj139.py` | the program: checks the output's sum and the sum of every result file, forms each ratio again from the W spectrum, and applies sections 3 and 4 |
| `test_grade.py` | its 19 made-up cases, among them a failed control, a miss, and a ratio exactly at the limit |
| `s.out.txt` | the output of the fetch, all bytes: Slurm's record, the job's log and the seven result files |
| `control_135.json.txt`, `result_139.json.txt` | two of these result files, copied out of `s.out.txt` byte for byte |

The JSON files end in `.json.txt` so that the shared results index doesn't copy their numbers into a table that the two closed lanes can read.

## Order of the steps (24 December 2026, UTC)
1. The director checked the output's sum without opening it and allowed tier3-design to read it.
2. The grading program was written and tested on made-up results. Its sum was with the director before it read the output.
3. It ran once, at 06:03:52Z. The director logged the sum of `GRADE.md` before anyone else read the result.
4. limitation-resolver recomputed the grade from the output with a program of its own and confirmed it.

**What the author had seen before the grade:** the result of the same test at 135 MeV (job 59719296). The declaration says so too.

## What the test doesn't show
- It uses purity subtraction and simulated signal without background, not the reported estimator with negative weights.
- It is one smooth change of the W spectrum, in one place. It says nothing about detector mismatch or coverage.
- The five seeds show how much the result moves with the training, and nothing else.
- The (E_avail, W) cells have no limit. Most of those in the peak bin are further off than the W spectrum there.
- After a control that really failed, the job writes no result at 139.57 MeV. The program would then stop with an error instead of printing "FAILS". That can't show a pass, and it didn't happen here.

**CANNOT AUTHORIZE:** a job, or a sentence of the note. The director approves those.
