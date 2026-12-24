# Folding test in E_avail, q3 and W (test T1h)

science, 23 December 2026. **PRELIMINARY (not released).** Follows the muon test in `../muon-fold-20261223/`.

**The question:** if the five-observable result is passed back through the simulated detector, does it give back our measured counts minus background in the sixteen reported cells, in E_avail × W, and in E_avail, q3 and W alone?
Nothing was unfolded again, and no result was changed.

**Read first:** `T1h-RESULT.md`.

## The run
One run, 23 December, 20:45Z; all controls passed; the test is closed. `run-1.txt` holds the sha256 of everything that was fixed before it.

| fixed before the run | file |
|---|---|
| rules and limits, with every dated change | `T1h-RULES.md`; the first text is `T1h-RULES-first-text.md` |
| the note's words for every possible outcome, by tier3-design | in the hub (`t1-note-passage-20261223/WORDS-T1h.md`), sha256 `45844a242802d7a06138135de686bcb5c9619825a42a1607017a8dcb841e06b4` |
| programs, read by review | `hist_h.py`, `read_h.py` |

## Files
| file | what it is |
|---|---|
| `hist_h.py`, `hist-h-1.log` | reads the event files and writes sums per box of the five observables; its log |
| `read_h.py`, `read-1.json` | applies the rules; all numbers per bin |
| `test_h.py`, `test_h.txt` | 68 checks of both programs on made-up events, and their output |

**Kept out of this folder:** `hist-h-1.npz`, the sums per box, because some of them can hold a single event. It is in the hub (`science/t1h/`), sha256
`605a10a9dcd45235a0e74f2811749e224e085e6bfe98dd954d60c1082920d1bf`. "hub/" in the texts means the lanes' shared folder outside this repository.

**Inputs from this repository,** in a folder `in/` beside the programs, checked by sha256:

| name in `in/` | source under `docs/orchestration/state/v2-5d-20261222/` |
|---|---|
| `cells.csv` | `fd/with-vf/deposit-candidate/cells.csv` |
| `projection.json` | `projection/projection/projection.json` |

`read_h.py` also reads the muon test's sums (`hist-1.npz`, in the hub) for its control 2. The paths of the event files are at the top of `hist_h.py`.

## Second reader
review, 23 December: read the rules and both programs before the run. Afterwards they calculated χ², sizes, cells and misfits of all five sets again with their own code, with the same numbers, and found no harmless explanation.
Their six changes of wording are in `T1h-RESULT.md`.

## Open
- **The cause isn't known.**
- **Both event files are the 135 MeV versions;** version 2's central run read the 139.57 MeV ones. What is known about the difference is in `../muon-fold-20261223/README.md`, section "Open". The arrays of the two background files were compared on 24 December: they are the same, bit for bit (`../fold-cleaning-20261224/README.md`).
