# v2 assembly: the statistical and systematic covariance of the version-2 result

Owner: ens-build, 2026-12-22, under DIR-RULING V2-ASSEMBLY-1222 and V2-N-1222.
**Status: code and synthetic tests. The member reader has checked 7 real definition 139 side files; the assembler has
computed covariances on synthetic members only, and there is no version-2 number here.** In plumbing mode, which computes none, it and the
checker have read 316 real members (`../v2-plumbing-20261222/`).

| file | what |
|---|---|
| `FORMAT.md` | the specification: the inputs file, the binning, the member checks, every block's formula, the outputs. An independent checker is written from it, not from the code |
| `binning-cells16.json` | the binning of the 16 reporting cells |
| `nd-unfolding/v2_union_cells.py` | the reader: one member's product and union-grid side file, checked, then projected onto a binning |
| `nd-unfolding/v2_s1_assemble.py` | the assembler |
| `nd-unfolding/tests/test_v2_s1_assemble.py` | the tests, on synthetic members only |
| `mutants_v2_assembly.py` | the mutation run; each mutant is one changed line in a temporary copy |
| `mutants-run1.txt` | all 63 mutants: 59 killed, 4 survived |
| `mutants-run2-survivors.txt` | those 4 again, after four tests were added: all killed. The two modules are the same bytes in both runs |
| `mutants-run3-member-names.txt` | the class-manifest reader was then changed: a manifest names the product file, not the bare stem. The 8 mutants on the changed lines: all killed, one of them after its test was extended. With these the script has 67 mutants |
| `mutants-run4-side-arrays.txt` | the reader now accepts extra arrays in a side file, as the closures' have: its 2 mutants, both killed, and the reader's checks on 7 real definition 139 side files |
| `mutants-run5-100.txt` | the whole list, 100 mutants with those of the declared binnings, at 9362b7e5 in three parts: all killed |
| `mutants-run6-mirror.txt` | 2026-12-23: each block's lower triangle is now mirrored (below). This run covers only the 2 mutants of that change: both killed. For the other 100, `mutants-run5-100.txt` stands, on the assembler before this change |

    python3 -I -B nd-unfolding/tests/test_v2_s1_assemble.py
    python3 nd-unfolding/v2_s1_assemble.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out OUT.npz

## What changed from version 1, and what did not

- **The recipe is version 1's** (`../../S1-DECLARATION.md` §2). The block formulas are `s1_assemble.py`'s own functions, and
  that file is unchanged. One test runs `s1_assemble.main` and the new assembler on the same synthetic products with N = 50.
  All 49 blocks and totals agree within |ΔC_ij| ≤ 1e-13 |f_i f_j|.
- **Exact symmetry (2026-12-23).** `mat_cov` is a general matrix product, so a weighted block could differ from its transpose
  in the last digit. The checker requires exactly symmetric totals, and refused the first real assembly for this reason alone. Each
  block's lower triangle is now written over the upper one. No tolerance changed, in the assembler or the checker.
  The earlier joint tests passed because their Flux block was so small that the difference was lost in the sum. A new test runs the
  assembler and the checker together with a Flux block as large as the others.
- **The members** come from class manifests that the class verifier passed, and each value comes from the union-grid side
  file.
- **N, the seeds, the binning and every digest are inputs.** The code holds none of them.
- **The statistical replicas are exactly the released roster's.** The roster, the manifests and b = 1 … N must be one set.
- **C_seed** uses replicas 1-20 at seed 42 from the statistical class. If one is missing, the assembly is refused.

## Projections need a declaration

The binning can be any grid of union edges, which includes MINERvA's published p_T edges, in up to five axes. A `keep` list
names the bins that are reported, and `restrict` cuts on axes that aren't shown (FORMAT.md §2). The code
refuses every such grid until the declaration for it is committed and its sha256 is added to
`v2_union_cells.ACCEPTED_DECLARATIONS`. The one entry is DECLARATION V2-PROJ (rev 2). A declaration also allows
only the binnings it lists: `v2_union_cells.v2_proj_binnings()` holds V2-PROJ's, and a test
checks its 205 bins against two committed records.

No real projected number is computed before the director's line "V2-PROJ FIRST NUMBER GO". The assembler can't check that line;
the projection readout does.

This covers the binnings only. The declaration's central values from per-event weights, its inflation term, its model,
response and run-period blocks on these binnings, and its controls are not in this code.

## Not here yet

- C_resp, the run-period block, V_F and the data product at definition 139: the version-1 builders still carry version-1
  pins.
- The inputs file for the real assembly. It is written when all of set A 139's class manifests exist; `../v2-plumbing-20261222/mk_inputs.py` makes
  the one for a plumbing run.
- A model covariance on any binning but the 16 cells. Until a projection has one, the assembler refuses it.
