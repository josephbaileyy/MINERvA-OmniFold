# An independent checker of the sixteen-cell assembly

**Status: code and synthetic tests. In plumbing mode, which computes no covariance, it has also read 316 real version-2 members
(`../v2-plumbing-20261222/`): PASS.** Codex wrote the checker and its tests from
`../v2-assembly-20261222/FORMAT.md` and a short supplement on two file formats, without seeing the assembler (`nd-unfolding/v2_s1_assemble.py`). ens-build, who wrote the
assembler, read all of it, ran it, and made two small changes (below).

    python3 check_v2_assembly.py --inputs INPUTS.json --expect-inputs-sha256 SHA --assembly ASSEMBLY.npz \
        --expect-assembly-sha256 SHA --out NEW.json

It recomputes every array of the assembly from the members, compares each with the assembler's, and writes a record. In plumbing mode
(FORMAT.md section 6), `--assembly` names the assembler's plumbing JSON: the checker runs every member check, compares the counts, and
computes no covariance.

Exit 0: every array and the metadata pass. Exit 1: a refusal or a difference, with its reason. Exit 2: the record exists already.

| file | what |
|---|---|
| `check_v2_assembly.py` | the checker. Codex delivered it as `7b8efac0…` (task v2-checker-5) |
| `test_check_v2_assembly.py` | its 158 tests. Delivered as `35693b66…` |
| `review-runs.txt` | the runs of the review |

**What ens-build changed in Codex's files:**

- **A plumbing run with no member at all is refused,** with a test. Codex's version passed it with counts of 0, although it had checked nothing.
- **The tests read the definition file from `nd-unfolding/pv-ladder/readouts/`.** In round 4 they read a copy from Codex's workspace.

## What the review checked

- **Plumbing mode.** On part of the synthetic ensemble, the assembler and the checker agree in 12 cases: 6 that both accept, 3 that both
  refuse, and 3 where the assembler's JSON is altered and the checker refuses it. All 16 faults planted in the new code are caught.
- **Assembly mode didn't change.** The two synthetic runs below give the same lines as before plumbing mode was added. The union grid now
  comes from the first member read; in assembly mode that is still the central, which `CLASSES` puts first and which is required.
- **Shared recomputation.** The `test_compare_*` cases recompute once and share the result. Before plumbing mode was added, they
  caught five faults planted in the recomputation and three in the comparison. A fourth, an extra array that passes, is caught by its own test.
- **The assembler's synthetic ensemble, definitions 139 and 135.** The good assembly passes, with the same result for both. 13 of 16 faults planted in the assembler are caught
  by name, as are all 9 faults in the inputs. Of the other three, two stop the assembler itself, and "cells outside kept" changes a line that only
  grid binnings use, so the sixteen cells stay right.
- **Number types.** The checker requires float64 for `xsec_flat` and for the absolute model matrix. All 285 products of the definition 135
  release have it, and so does the definition 139 `cmodel_5d_139.npz`. The first 50 definition 139 replicas, the seeds,
  the universes, the laterals and the central have it too (`../v2-plumbing-20261222/`).
- **Codex's readings of FORMAT.md:** `shape` is covered by the product identity, and `not_included` is a list of strings. Both are right.

## Limits

- **It refuses every grid binning.** Its list of approved declarations is empty, so it checks the sixteen cells only. The projections have
  their own check.
- **It is not independent of the assembler in two places,** as its own record says: the product identity and the `ensemble-inputs/1`
  form were described from the module that defines them.
