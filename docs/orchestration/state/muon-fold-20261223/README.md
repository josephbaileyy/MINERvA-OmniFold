# Folding test of the muon results (tests T1 and T1e)

science, 23 December 2026. **PRELIMINARY (not released).**

**The question:** if each muon result is passed through the simulated detector, does it give back the measured muon counts minus background?
Tested: the five-observable result summed over E_avail, q3 and W, the separate 2D result, our IBU and MINERvA's result. Nothing was unfolded again, and no result was changed.

**Read first:** `T1-RESULT.md` (answer, numbers, limits of the conclusion), then `TABLE205.md` (the 205 bins beside version 2's reported uncertainty).

**The same folds in units of version 2's own uncertainty** (27 December), the hadronic ones included: `new-uncertainty/`.

## Runs
| run (23 December) | program and rules | output | reading |
|---|---|---|---|
| first, 19:20Z | `fold-first-run.py.txt`, `T1-RULES-first-run.md` | `fold-1.json` | **none.** Control 7 failed: a planted tilt of 2% gave 1.25, and 2 was required. The rules then allow no reading |
| second and last, 19:28Z | `fold.py`, `T1-RULES.md`, `T1e-RULES.md` | `fold-2.json` | in `T1-RESULT.md` |

- **Between the runs,** the director decided that a failed control 7 only forbids the reading "fits" from G. Test T1e was written then too. Both changes are dated in the rule files. No limit moved.
- Both tests are closed.

## Files
| file | what it is |
|---|---|
| `hist.py` | reads the event files and writes sums per muon bin |
| `fold.py` | folds the results and applies the rules |
| `test_t1.py`, `test_t1.txt` | 133 checks of both programs on made-up events, and their output |
| `sensitivity.py` | the sensitivity table in `T1e-RULES.md` |
| `table205.py`, `table205.tsv`, `table205.log` | program, table and counts for `TABLE205.md`. The summed result has its own event weights here |
| `table205_others.py`, `table205-others.tsv`, `table205-others.log` | the same per bin for three results folded with the 2D response: summed, separate 2D and our IBU. Stops if the last two differ from `table205.log` |

**The summed result, two ways:** 97 bins are off by more than 2 statistical errors with its own event weights, and 87 with the 2D response that the separate 2D result (36) and our IBU (2) use.

**Counting from `table205.tsv`:** use `misfit_pct` against 2 × `stat_error_pct`; that gives the 97 of the log. The column `misfit_over_stat` is rounded to one digit. One bin just above the limit reads 2.0 there, so that column gives 96.

**Kept out of this folder:** `hist-1.npz`, the sums per bin that `fold.py` and `table205.py` read, because some of its sums can hold a single event. It is in the hub (`science/t1/`), sha256
`c61fd6b81c3edaddecddeb0c954d6cd9ce4e4dc31b64f6b063f5e87410ff1901`. "hub/" in the texts means the lanes' shared folder outside this repository.

**Inputs from this repository:** the programs expect copies in a folder `in/` beside them and check their sha256.

| name in `in/` | source under `docs/orchestration/state/` |
|---|---|
| `ibuchi_products.npz` | `ibu-chi2-20261123/evloop/results/ibuchi_products.npz` |
| `vectors.npz` | `ibu-chi2-20261123/priortest/vectors.npz` |
| `projection.json` | `v2-5d-20261222/projection/projection/projection.json` |
| `four-results.json` | `v2-5d-20261222/projection/comparison/four-results.json` |

`sensitivity.py` has the hub's path to `in/` written into it. The paths of the event files are at the top of `hist.py`.

## Second reader
review, 23 December: read the rules, `hist.py` and `fold.py` before the runs, and `table205.py` and `table205_others.py` afterwards. They calculated G, Q and the rows of `table205.tsv` again with their own code.
They asked for weaker wording in `T1-RESULT.md`, which is in.

## Open
**Both files that `hist.py` read are the 135 MeV versions.** Version 2's central run read the 139.57 MeV ones.

**The events:** `of_inputs_5d.npz` 07fccc1a… here, 3fcf34c2… in the central run. The record `v2-20261130/eavail139/binding-u1/EAVAIL139-BINDING-U1.md` (under `docs/orchestration/state/`), line 105, says that the change
leaves every reconstructed column equal, and that its check C-NULL includes MCreco. This is that record's check, not one made here.

**The background:** `bkg_dump.npz` 2addac8f… here, d1ea28f5… in the central run. **Compared on 24 December: events and weights are the same, bit for bit** (`../fold-cleaning-20261224/README.md`). Known before that:
- Both logs name the same source file (omnifile b6d2651c…) and give the same number of events, 621,547, and the same summed weight: `s5c/p2/bkg_dump_step.log` and
  `v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/out/lane4/out/rerun-bkg.stdout.txt`, both under `docs/orchestration/state/`.
- The checksums have to differ: each file stores its partner file's checksum and its own run time.
