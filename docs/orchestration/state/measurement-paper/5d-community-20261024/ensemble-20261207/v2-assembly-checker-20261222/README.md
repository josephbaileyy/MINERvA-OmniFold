# An independent checker of the sixteen-cell assembly

**Status: code and synthetic tests. It has read no version-2 file.** Codex wrote the checker and its tests from
`../v2-assembly-20261222/FORMAT.md` and a short supplement on two file formats, without seeing the assembler (`nd-unfolding/v2_s1_assemble.py`). ens-build, who wrote the
assembler, read all of it, ran it, and changed one path in the tests.

    python3 check_v2_assembly.py --inputs INPUTS.json --expect-inputs-sha256 SHA --assembly ASSEMBLY.npz \
        --expect-assembly-sha256 SHA --out NEW.json

It recomputes every array of the assembly from the members, compares each with the assembler's, and writes a record. Exit 0: every array and
the metadata pass. Exit 1: a refusal or a difference, with its reason. Exit 2: the record exists already.

| file | what |
|---|---|
| `check_v2_assembly.py` | the checker, as Codex delivered it (sha256 `da4e08aa…`) |
| `test_check_v2_assembly.py` | its 139 tests. Delivered as `448d7f36…`; the definition file is now read from `nd-unfolding/pv-ladder/readouts/` |
| `review-runs.txt` | the runs of the review |

## What the review checked

- **Shared recomputation.** The `test_compare_*` cases recompute once and share the result. They still catch faults in both halves: five planted
  in the recomputation and three in the comparison. A fourth, an extra array that passes, is caught by its own test.
- **The assembler's synthetic ensemble, definition 139.** The good assembly passes. 13 of 16 faults planted in the assembler are caught
  by name, as are all 9 faults in the inputs. Of the other three, two stop the assembler itself, and "cells outside kept" changes a line that only
  grid binnings use, so the sixteen cells stay right.
- **Number types.** The checker requires float64 for `xsec_flat` and for the absolute model matrix. All 285 products of the definition 135
  release have it, and so does the definition 139 `cmodel_5d_139.npz`. The definition 139 replicas come from the same writer, and
  their first batch will confirm it.
- **Codex's three readings of FORMAT.md:** `shape` is covered by the product identity, and `not_included` is a list of strings. Both are right.
  The third is the first limit below.

## Limits

- **It refuses plumbing mode.** An inputs file with `"mode": "plumbing"` stops at "mode mismatch". FORMAT.md section 6 lets a class be
  incomplete there, so the checker needs that mode before it can read a single batch.
- **It refuses every grid binning.** Its list of approved declarations is empty, so it checks the sixteen cells only. The projections have
  their own check.
- **It is not independent of the assembler in two places,** as its own record says: the product identity and the `ensemble-inputs/1`
  form were described from the module that defines them.
