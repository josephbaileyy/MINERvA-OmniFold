# Binned IBU in five observables on the measured data (Task L, sections 5 and 7)

The same variations and replicas as our result in five observables, with binned IBU in the chosen grid, for the comparison in MINERvA's 205 muon bins. The rules were bound by the director on
30 December 2026: RULES.md 88951abc7d99b161c1e02772c5bba12921c152abf1525a02a7b71b285282ab15.

| Step | What | Node-hours at most |
|---|---|---|
| `trial` | one variation of each of the six kinds, the central value, replicas 1-3 | 0.5 |
| `main` | the other 194 variations, replicas 4-2000 | 2.5 |

Each step is one node of m5425 and needs its own signed line, from 16 January 2027. `main` starts only after a trial in which every run passed.

- **Programs:** `nd-unfolding/ibu_5d/ibu5_data.py` for the runs, `ibu5_read.py` at home. The first one names the chosen grid and the sum of the file with the choice; that file isn't in the repository. As long as `C` is zero, no launcher exists.
- **`variations.tsv`:** the 2D list (`../ibu2d-20261230`) without the three response runs that our result doesn't have. Event weights and generators are the same rows; shifted muons, energy
  response and run periods get version 2's files in five observables, from `one_program/inputs.json`. These 21 files lack the events without a true q3 or W, so their numbers of events are
  smaller than in the 2D list; they come from the record of the job that made the files in two observables (`inputs2d-20261226`), which counted both.
- **`mk_ibu5d.py`** writes all scripts from those of the 2D package, so its checks stay; `--check` compares.
- **Tests:** `tests/test_ibu5d.py` (8), among them the programs' own tests in a folder with the listed files alone; 27 planted faults in `tests/mutants_ibu5d.py`.
- **After the trial:** time and memory go to the director before `main` is signed.
