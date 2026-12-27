# The joint muon test and the shared scaling: the program

By limitation-resolver, 26 December 2026. **State: written and tested on made-up numbers. It has read no pseudo-experiment.**

**CITABLE FOR:** what the program calculates and how it was tested.
**NOT CITABLE FOR:** any result, uncertainty, or sentence in the note.

V2-COVCMP found that the joint region of the 205 muon bins holds the truth in none of 300 pseudo-experiments, at either GENIE tune (135 MeV version). The bound plan (`muon-bins-plan-20261226/PLAN.md`, sha256 cea8f5ebdb85a5886ad15f7b448fd1a4df18d7b4aa20dfc59cd64c43abb1be56) asks three things:

- **A.** Are the unfolded values shifted on average, or do they scatter more than the matrix says?
- **B.** Does the test also fail with the terms that V2-COVCMP left out: the scaling, the detector response, and the run periods?
- **C.** Is the scaling shared rightly among bins that are finer than the sixteen cells?

**What no outcome does:** change an error bar, a factor or a rule, or say anything about the 139.57 MeV version.

## The files

| file | what it is |
|---|---|
| `nd-unfolding/v2_muon_joint.py` | the arithmetic; opens no file |
| `nd-unfolding/v2_muon_joint_run.py` | the one run: controls, reading, the three parts, output |
| `nd-unfolding/tests/test_v2_muon_joint.py`, `test_v2_muon_joint_run.py` | 15 tests of the arithmetic, 3 of the run on made-up files |
| `mutate.py`, `mutants.txt` | faults planted one at a time |
| `try_terms.py`, `try-terms-runs.txt` | the 139.57 MeV part alone, without a pseudo-experiment, and its four runs |
| `run_once.sh` | starts the one run, and refuses a second |
| `preflight.py` | called by `run_once.sh`: every other file that the run reads is there, at its sum |

It reads the pseudo-experiments, universes and replicas with V2-COVCMP's own functions, each file at its sum. The covariance is the same matrix. Nothing is unfolded.

## What stops it, with nothing written

1. A file that isn't at its sum, or isn't the member it should be.
2. V2-COVCMP's printed bias or uncertainty doesn't come back in every muon bin (relative 1e-9), or its joint count doesn't.
3. Shift and scatter don't add up to the average χ² (relative 1e-10).
4. The shared scaling doesn't give the scaling itself in the sixteen cells, or a cell isn't shared out completely (1e-12).
5. On made-up numbers with a planted shift, scatter, both and neither, part A says something else. Or part C doesn't name exactly the two bins between which variance was moved.
6. The response and run-period terms don't give the uncertainties that version 2 published for them, on MINERvA's bin edges (relative 1e-9).

Standard output has counts and sums only. The values go into a closed folder.

## Choices that the plan leaves open

1. **B's two terms from the 139.57 MeV version.** At 135 MeV, the copies at home have these terms in the sixteen cells only. So the program makes them from version 2's own members, on our bin edges, as fractions. The output says so.
2. **"No excess".** Part A's table has no word for a χ² that is as expected. The program says "no excess" below three standard errors of the average. With none of 300 inside the region this can't occur; it is needed for the made-up case with nothing planted.
3. **The angle between the shifts** of the two tunes is taken between the average differences in units of each bin's own uncertainty.
4. **The scaling's own directions:** in part B, D uses the eigenvectors of the cells' whole statistical and systematic part. In part C, D₀ uses those of the drawn terms.
5. **How the scaling is shared inside a cell** is printed twice for each of the sixteen cells: for the cell as a whole, and summed over the parts of the muon bins inside it. If the extra scatter moves the cell up and down together, the scaling fits both. If it moves events between the bins, the sum shows more scatter than was added.
6. **Bins tested in part C:** 198 muon bins and the 96 hadronic bins that aren't on the committed list of empty ones. The limits don't depend on this number.

## Tests

The run's tests build every file in its real format from made-up numbers, run the program, and calculate each part again by plain sums. 24 faults were planted one at a time, among them the wrong terms in the scaling, MINERvA's bin edges in place of ours, and each limit changed. The tests caught 22. A new test catches one of the other two; the last one changes nothing.

## Before the run

1. The reader whom the director named has read the two programs at 2eab60de and says yes. What came out of it is `preflight.py`: a sparse checkout looks clean to git even when files are missing, so the run could have used up its one start.
2. `try_terms.py` ran on 26 December, with the director's yes. It passes: both terms give the uncertainties that version 2 published, to 2e-13 (limit 1e-9). Three earlier starts stopped because the sparse checkout lacked public files that only the closed lists name. `run_once.sh check` now runs `preflight.py` and this trial first, in the run's own checkout.
3. Control 3's limit is safe from rounding: V2-COVCMP's committed output gives 3.1e-6 for the smallest over the largest eigenvalue, at both tunes. The reader saw rounding come near the limit only below 1e-6.
4. The director opens the reruns for one run.
5. The run takes about five minutes on our own computer. The director opens the output first.
