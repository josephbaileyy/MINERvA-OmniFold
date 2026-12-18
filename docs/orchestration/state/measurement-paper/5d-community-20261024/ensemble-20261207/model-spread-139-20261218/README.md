# Model spread at definition 139 (reference-free re-bind)

Owner: limitation-resolver (DIR-RULING-MS139-VALIDATION-1218, condition (d)). This package authorizes nothing. Each
smoke and submit needs its own director GO naming the launcher sha256 and the merge commit M, inside a cov2d window.

## What it is

The class `model spread` (6 members, pv-ladder `tasks.tsv:26-31`) is re-run at Eavail definition 139 in the
wrapper's reference-free mode. `make_ms139.py`'s docstring is the specification. In short, each 139 row is the
135 row of `../model-spread-b-20261211/tables/model-spread.json` with these changes:

- the wrapper head is `--reference-free --definition 139` plus the eight options, and has no `--code-reference` or
  `--class`;
- `--npz` is `eav139-b1-run2/out/of_inputs_5d_v2.npz` and `--bkg` is `eav139-u1a/lane4/out/bkg/bkg_dump.npz`, both
  at their `inputs-139.json` pins;
- `--ratio` is the 2k prep's `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/<vertex>.json`, at its digest in the
  2k fetch receipt.

The validation (C-SAMECODE) is the 135 model-spread run itself: `ms_genie_mec` for the four data rows and
`ms_closure_nuwro` for the two closures. Its rerun-check is the 135 fetch's RERUN-CHECK section
(`../model-spread-b-20261211/fetch_ms.sh`).

## Two PRs (the director, 2026-12-18)

1. **PR 1** contains the generator, `ms139-inputs.json` (ensemble-inputs/1, 6 entries) and
   `rosters/model-spread-139.tsv` (ensemble-roster/1, 6 rows). There is no `validation-135.txt`, so no tables or
   job files exist and nothing here can launch. `--check` refuses if any job file appears.
2. **PR 2** comes after the 135 verdict. It contains the committed 135 submit fetch receipt, `validation-135.txt`
   (one line: that receipt's directory) and the regenerated package. The diff holds only generated files. The
   generator reads every pin from bytes the receipt prints. It reads the `s.out` in order: each FILE section is
   exactly its declared byte count plus a newline, consumed whole, so nothing inside a printed file counts as a
   line of the fetch. The fetch must end rc 0, and its header (before any `== ` section) must name one `main job`.
   It holds one `== RERUN-CHECK <UTC>` section. That stamp must fall between the fetch's `start=` and `end=`, and
   the section's own lines must be exactly `rerun <att> rc=0` for every 135 row, in table order. For each of the
   six rows (C-BIND-CLASS), the rerun-check's FILE section has the MANIFEST row's digest and size and hashes to it.
   It must be a PASS ensemble-rerun/1 of the main-pass product the MANIFEST lists, against the row's 135
   reference. Every comparator field must agree: one row checked, members and every array equal, meta equal
   minus PER_RUN, path content and comparator rules passed, no pins relocation. Each validation's done marker is
   the one main-pass marker of the `main job`. It is printed, ensemble-capture/1 and PASS, of the MANIFEST's
   product. Its run record is printed too, at the marker's and the MANIFEST's digest, and is a PASS of that same
   Slurm job. A rerun that did not complete, or left an empty record, makes the fetch end rc 3. Every file has
   exactly one FILE section: the fetch prints the run record once, in its per-attempt loop, and the done marker
   once, in the RERUN-CHECK section. `RealFetch` in `test_ms139.py` runs the real `fetch_ms.sh` on a fake 135 PW
   whose attempts were written by `ens_capture.finish_run`, and the generator must accept what that fetch prints.
   (Mutant run 3 at `fefc1625` found the run record printed twice, which the generator refused.)

## Commands

    python3 -I -B make_ms139.py [--check]      # from the repository checkout
    python3 -I -B test_ms139.py

The 139 job names are `enspilotn_{main,repeat}` (submit) and `enspilotns_{main,repeat}` (smoke). The work dirs are
`/pscratch/sd/j/josephrb/ensemble-ms139-20261218` and `…/ensemble-ms139-smoke-20261218`. The runner always runs
the carrier's make-table step, so these jobs read `ensemble-stage-20261208` and sit on cov2d's R2-LL5D reader side
(guard r14.3, 2026-12-18). The 139 run reads the 135 run's PW (`ensemble-ms-20261212`: its done markers and
`rerun/`), so that PW must stay until the 139 verdict.

## Consumers (DIR-RULING-MS139-NO-RENAME-1218)

The 139 products keep the 135 stems (`L-5D-PV_e_<x>.npz`). Every consumer that looks them up by file name pins
the 135 digests, so a 135/139 mix fails closed: `nd-unfolding/pv-ladder/build_cmodel5d.py:55-60` and its
`load_products`, `nd-unfolding/rsn/rsn_cmodel.py:149`, `nd-unfolding/fd_f0_regrade.py:571`,
`nd-unfolding/bsel/bsel_select.py:55-58`, and `ens_capture.release_products`, which refuses one name at two digests.
**Condition D03: any future 139 C_model build must use its own 139 pin set and its own products dir, never the 135
expect dict.**

## Constraints

- **Code freeze** (ruling condition (b)): `test_ms139.py` `Freeze` pins the wrapper code set that `code_digests`
  records. A changed byte voids the 135 validation. Lift the pin only with the director's word, after the 139 run.
- The producer is `ee299e10` in both tables.
