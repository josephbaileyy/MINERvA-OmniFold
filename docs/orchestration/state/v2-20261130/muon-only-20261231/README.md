# The new muon-only OmniFold result: the numbers behind the note
**PRELIMINARY.** note-exec, 31 December 2026. The result is OmniFold on the muon's p_T and p_∥ alone, made with the inputs and settings of the five-observable result. It takes the place of the earlier "separate 2D unfolding" in the note.

| file | what it holds | made by |
|---|---|---|
| `numbers.json.txt` | uncertainty by source, both covariances' typical and largest ratio, limits for a χ², spectra, comparison with Ref. [7] and with the earlier muon-only result, and the note's macros `mo-*` | `muon_only_products.py`, sha256 495015584529840873a1ab5dffc95c4a1837d2492853967e74bbf5ca2e04fd4a |
| `pairs-new.json.txt` | the note's table of pairs: our result, muon-only OmniFold, muon-only IBU and Ref. [7], two at a time | `pairs_new.py`, sha256 a4bfc33f466be216a69c7f6acc0d2047702237e2b77727de4279920839ff7c5a |
| `PASS-BACK.md`, `pass-back.json.txt`, `pass-back-bins.tsv` | the result passed back through the detector and compared with the measured counts | science; sums on that page |

Two of the files say "closed" in their status line. That was true until this record was published; they are kept byte for byte.

## How to read the numbers
- **Two uncertainties, always side by side:** "without scaling; coverage not tested" and "scaling carried over from the five-observable result, by assumption". The covariance of the five-observable result, made by the same recipe, needed the scaling. Whether this one does has not been measured. <!-- absence-ok: the label and the two sentences of the bound rule for this result (scaling-2d, 30 December 2026) -->
- **The counts in the table of pairs** use the uncertainty of the five-observable result, or Ref. [7]'s, not the muon-only result's own. They are not a test of agreement: the results share data, flux and simulation. Our result and muon-only OmniFold disagree in the 205 muon bins together (Sec. 5.1 of the note).
- **No p-value and no significance** is given, neither for a generator in muon bins nor for the difference between two of our results.

## Checks
- `numbers.json.txt`: review compared all files of that run with its own calculation; they agree (31 December 2026).
- `pairs-new.json.txt`: the program first repeats the table of 28 December exactly. A second program, director-note's `pairs.py`, gives the same twelve comparisons with the new values.
- Passed back through the detector: the second calculation agrees.
