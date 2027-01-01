# Uncertainty of the binned IBU in pT and p∥ (2D)

The same variations and replicas as OmniFold's 2D result (`../unfold2d-20261226`), with a binned iterative Bayesian unfolding (IBU) in place of OmniFold: ten iterations, 14×16 bins with
205 reported, background subtracted. The plan was bound by the director on 30 December 2026 (sha256 b9ffef4c248a2d0f2accaff24884c7846f8e2690ab397d1cc02d995fcf92cab0).

| Step | What | Node-hours at most |
|---|---|---|
| `trial` | one variation of each of the six kinds, the central value, replicas 1–3 | 0.5 |
| `part1` | the other 197 variations, replicas 4–2000 | 1.0 |

Each step is one node of m5425 and needs its own signed line. `part1` starts only after a trial in which every run passed.

- **Programs:** `nd-unfolding/ibu_2d/ibu2.py`. It lets OmniFold's program prepare each run and takes over just before the unfolding, so both methods get the same events, weights and Poisson numbers.
  `ibu2_pairs.py` checks at home, from the records alone, that every run has its OmniFold partner.
- **`variations.tsv`:** OmniFold's list without the check in five variables, the replicas of the run periods and the replica pattern, which `ibu2.py` reads itself.
- **`mk_ibu2d.py`** writes the login, fetch and launcher scripts from those of OmniFold's step `rest`; `--check` compares.
- **At home:** `unpack_ibu2d.py` checks every file of a fetch against its sha256. The outputs stay unread until all checks of the plan's section 5 have passed.
- **Tests:** `tests/test_ibu2d.py` (7) and 21 planted faults in `tests/mutants_ibu2d.py`; for the program `test_ibu2.py` (12), `test_ibu2_cov.py` (6, with OmniFold's covariance program) and
  `test_ibu2_pairs.py` (8), and 56 planted faults in `mutants_ibu2.py`.

A second starting shape, in which moved events keep the ratio 1, and the counting used for the published result (part 2) aren't in these two steps.
