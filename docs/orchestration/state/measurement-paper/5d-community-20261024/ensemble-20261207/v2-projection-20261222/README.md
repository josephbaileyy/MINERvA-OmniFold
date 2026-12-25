# The projection readout of the version-2 result

Owner: ens-build, 2026-12-22. **Status: code and synthetic tests. It has read no version-2 file and holds no version-2 number.**
It follows DECLARATION V2-PROJ rev 2 (sha256 `b73eef13…`, on main since #2589). limitation-resolver reads the code.

| file | what |
|---|---|
| `nd-unfolding/v2_projection.py` | the replay of version 1 (control 6), the empty bins, and the projection with controls 1 to 5 and 7 |
| `nd-unfolding/v2_projection_compare.py` | the declaration's sections 5 and 6, and the numbers of 6a's figure |
| `nd-unfolding/v2_projection_figure.py` | the four two-dimensional results in one figure, with its caption |
| `nd-unfolding/v2_run_zen.py`, `zen-20261222/` | starts a step with OpenBLAS's Zen code, or stops it; and the checks with that setting |
| `nd-unfolding/tests/test_v2_projection.py` | the tests, on made-up members. The real files they read are published or version-1 ones |
| `mutants_v2_projection.py` | the mutation run |
| `mutants-run1-ce63c7c8.txt` | all 137 mutants at ce63c7c8: 133 killed, 4 survived. The tests were then extended to catch those four; the programs didn't change |
| `mutants-run2-4eaff792.txt` | all 137 again at 4eaff792, with the extended tests: all killed |
| `mutants-run3-left-out-share.txt` | after the left-out share was corrected (below): the new mutant, two on committed files, and the five that the test reading the share had killed. All 8 killed. The other 130 are carried over from run 2: one statement of `v2_projection.py` changed, and none of the other program files |
| `mutants-run4-review-fixes.txt` | after the outside review's fixes: the whole list, 166 mutants with 28 new ones (these ran first): all killed |
| `mutants-run5-figure.txt` | after the figure learned to hatch bins with fewer than 100 simulated events: the figure's 16 mutants, 10 of them new: all killed. The other 150 are carried over from run 4: only `v2_projection_figure.py` and the figure's own tests changed |
| `mutants-run6-all-periods-input.txt` | 2026-12-23, after the correction below: the two new mutants, both killed. The other 166 are carried over from runs 4 and 5 |
| `mutants-run7-shares.txt` | 2026-12-23, after the shares were summed directly: the 7 mutants with "share" in their name, two of them new, all killed. The others are carried over |
| `tune_v1_vs_central.py`, `tune-v1-vs-central.txt` | how far Tune v1's union histogram is from the central's: relative differences only |
| `OUTPUT-FORMAT.md` | every output file: keys, units, binnings and their edges, and how blank bins are marked |
| `SHARED-INPUTS.md`, `shared_inputs.py` | the made-up inputs for the comparison with limitation-resolver's program, the limits fixed beforehand, and the script that makes, records and compares |

## The steps, in the declaration's order

**On this machine every real `measure`, comparison and figure is started by `v2_run_zen.py`** (`zen-20261222/README.md`):
`python3 -I -B v2_run_zen.py v2_projection.py measure …`. **Before the first real figure is used, someone looks at it:** the hatching must
be visible next to MINERvA's grey band and hide no point or error bar (the director, 2026-12-22). Its receipt says so.

    python3 v2_projection.py replay  --files DIR --out NEW_DIR                                   # version 1's files, control 6
    python3 v2_projection.py empty   --table TABLE.npz --declaration DECLARATION.md --out NEW_DIR # the bins with no event
    # the director's line "V2-PROJ FIRST NUMBER GO"; commit INPUTS.json and the assembly's inputs file
    python3 v2_projection.py measure --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW_DIR
    # commit controls.json
    python3 v2_projection_compare.py --projection DIR --expect-controls-sha256 SHA --out NEW_DIR
    python3 v2_projection_figure.py  --four-results four-results.json --expect-sha256 SHA --out NEW_DIR

- **`empty` doesn't name the replay.** `measure` names both files and checks them.
- **`measure` exits 3 and writes `controls.json` only,** with no projected value, when one of these fails: control 2 (f, a block or the
  total), 3, 4, 5, 7 or the zero seed block. A failed control 7 gives the ratio of the smallest to the largest eigenvalue, not the eigenvalues.
- **Two controls stop with a message and write nothing** (exit 1): control 1 (a member whose union histogram doesn't re-sum) and the part
  of control 2 on the period truths. The same goes for any input that is refused.
- **Control 6 is the replay's own step.** A replay over its limits writes `replay.json` with `pass: false` and exits 3, and `measure` then
  refuses it (exit 1). `measure` doesn't rely on `pass` alone: it checks the code, version 1's files, the 205 bins and both differences.
- **Three files must be committed:** the GO, the inputs file of `measure` and the assembly's inputs file. The program refuses a file that
  isn't at HEAD of its checkout, or that differs from it. The members they name can be anywhere on the machine: a path may be absolute.
- **The normalization uncertainty must be exactly 0.014,** the declared 1.4%. No control would notice another value, because the assembly
  would have it too.
- **The empty bins are found again from the table** and must be the ones in `empty.json`.
- **It needs exactly 2,000 replicas,** and writes the number as `n_stat`. Only a run whose status is `MADE-UP NUMBERS` may have another
  number. The program itself always writes `PRELIMINARY`, and no option changes that: the tests and `shared_inputs.py` set the other one
  in the code. The compare program refuses a projection whose status isn't its own.
- **`v2_projection_compare.py` runs only on a committed `controls.json`** that holds exactly the controls 1, 2, 3, 4, 5, 7 and `seed`, all
  passed, and on the `projection.json` and `projection.npz` whose digests it gives. It refuses to run twice into one directory.

## A correction before the first real run (2026-12-23)

`measure` would have refused the real truth of all periods together. It expected that truth to come from the central member's event
file. The real one comes from the period inputs' own file of all periods, `b5_ALL_v2.npz` (`68635d04…`), as the declaration says and as
`period-truth-union-20261222/pins.tsv` records. The made-up truth had the central's input too, so no test noticed. The program now pins
the right file, and a test compares the pin with that table. This truth is read for its form only: no projected value uses it.

With the correction, the program's readers accept the real period centrals, the C_resp members, the four model unfolds, the period truths
with control 4, and the central's weights with their table. Checked on 2026-12-23. Nothing was projected or summed, and no value was printed.

## The inputs file of `measure`

`schema` is `v2-projection-inputs/1` and `definition` is `139`. Every other key names a file as `{path, sha256}`, relative to the
inputs file, unless the table says otherwise.

| key | what |
|---|---|
| `first_number_go` | the committed file with the director's line |
| `replay`, `empty` | `replay.json` and `empty.json` from the first two steps |
| `assembly` | `inputs` and `npz`: the sixteen-cell assembly and the inputs file it was made from. Every member is read again from there |
| `central` | `weights` and `table`, as plain paths: their digests are the declaration's, in the program |
| `cresp` | `inputs`, `run` and `npz` of `v2_cresp.py` |
| `run_periods` | `inputs` and `readout` of `v2_run_periods.py` |
| `truths` | `report`, `histograms`, `PA`, `PB`, `PC`, `ALL`: the union-grid truths and the run that made them |
| `models` | for each of the four unfolds, `product` and `side`, as plain paths: their digests are in the program |
| `model_label` | the C_model readout, for its positive control's verdict |
| `inflation` | the npz with `C_e`, `C_e_infl`, `DeltaC_e` and the reported total |
| `completeness_ruling` | `RULING-COMPLETENESS-1222.md`, sha256 `a852a26b…` |

## How the completeness ruling is enforced

- **Weight-only universes** enter only through their union histograms. Each one must re-sum to that member's `xsec_flat` in every
  fine cell, to 1e-12, and the program stops at the first that doesn't. `controls.json` prints the size of c with no limit for them.
- **Per-event weights** are summed for the central member alone. The weights must carry the central's own product identity.
- **`period_PB`:** the two named cells, at the named input and at no larger a value.
- **Everything else** keeps the 1e-3 limit. c is recomputed from the fetched histograms, not taken from their report.
- **The director's test** is `test_a_weight_only_universe_summed_with_completeness_1`, and its mutant is the first in the list.

## The comparison with a second program

limitation-resolver wrote the declaration's arithmetic separately (#2588). Both programs run on one made-up set, `shared-inputs.npz`
(sha256 `4cfad6f1…`, 176 MB, made by `shared_inputs.py make`). Neither side saw the other's code or outputs before its own outputs were
recorded, and the limits were fixed before that (SHARED-INPUTS.md).

**The two agree on the made-up inputs: none of the 206 arrays differs by more than its limit.** Each side ran its own comparison, and each
comparison caught planted differences of 3e-12. The files are limitation-resolver's `check-outputs.npz` (sha256 `945c3ef3…`, commit
971bc236) and ens-build's `ours.npz` (`75f437c1…`), and limitation-resolver's comparison is in commit 47498c4b.

What this doesn't show:

- **It says nothing about real data.** No version-2 file was read.
- **It doesn't cover how the real files are read and pinned,** the order of the controls, or what happens when one fails. The tests and the
  review cover those.
- **It is a weak test along E_avail and q3.** The made-up members barely vary there, so neighbouring bins are almost fully correlated.
- **It didn't show a fault in `left_out_share_other_binnings`.** The share was 1 minus the union histogram's sum over the event sum. On real files
  that would also count the difference between the two routes, which control 3 allows up to 1e-3 per bin. It is now event sums over event
  sums, and a test has the two routes differ. On the shared set only this number changed, by 3e-16; `ours.npz` is now `e441e3f7…`.
  (Later on 2026-12-23 it became one sum over the left-out events: at the real event count the subtraction lost digits. `../v2-remaining-steps-20261223/`.)
- **It doesn't test C_model's reference.** limitation-resolver's program required the Tune v1 unfold to equal the central, and the two are the
  same in the shared set. This program's own tests use a set where they differ.

## What the reader should know

- **The added events** (no true q3 or W) count in f_B for the muon binnings only. They get the fractional uncertainty of the other
  events in their bin, as the declaration says.
- **The seed block must be zero.** If any seed's mean differs, the run stops.
- **C_model divides by Tune v1's own union histogram** (the director's ruling CMODEL-REF-1222), not by the central's. The rule that the two
  are equal bit for bit covers the fine-grid products only, where it holds. On the union grid, 10,954 of the 12,683 filled cells differ,
  by at most 5.0e-8 relative; re-summed to the fine grid, the two agree to 2.9e-14. The cause is not established
  (`tune_v1_vs_central.py`, `tune-v1-vs-central.txt`).
- **The correlation scan is only flagged.** `comparison.json` says whether its eigenvalue condition holds. The scan itself needs a
  statistical and systematic split of version 2's extra blocks, and that split must be declared first.
- **An event in the 224 muon bins but outside the fine grid that has both a true q3 and a true W** is refused, because the declaration
  covers only events that lack one of them. An event outside the 224 muon bins is in no binning.
