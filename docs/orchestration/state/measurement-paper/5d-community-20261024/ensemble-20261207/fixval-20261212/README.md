# The KNOWN_ISSUES 113 fix-validation mode (tier3-design, 2026-12-12)

The director assigned this mode on 2026-12-12 and accepted its design; LR, as the wrapper's owner, co-signs with one
owner read. The spec is ens-build's `ll5d-repin-fixed-20261212/PLAN.md`, on branch `lane/ll5d-repin-fixed-20261212`.

## Why a third mode

At the fixed producer M', a replica divides by the central's completeness c instead of its own c_b. Its v1 product
therefore differs by c_b/c in each fine cell. The validation members fit neither existing mode:
- in reproduction mode, the code guard refuses the fix's files;
- in the reference-free mode, a member would cite the validation that it is itself.

## The code

All of it lives in `nd-unfolding/ensemble/fixval/`, a subdirectory, for two reasons:
- the six ACTIVE logins pin `nd-unfolding/ensemble/*.py` through a non-recursive glob, so new files here re-pin nothing;
- `ens_capture.py`, `ens_ll5d_b.py`, `ensemble_data.py` and `ensemble_common.py` stay byte-identical. Their digests are
  the wrapper digests that every existing validation binds (the director, 2026-12-12).

| file | what it holds |
|---|---|
| `fixval_core.py` | the shared core: the fix's declared files (`ensemble-fix-files/1`, pinned by sha256), the fix-aware code guard, c and c_b as `s5c_unfold.unfold` forms comp, the runtime power check, one product's comparison, the `ensemble-fixval/1` record, and C-SAMECODE for a member that cites a fix validation |
| `ens_ll5d_fix.py` | `ll5d_b`'s entrypoint: `run --fix-validation`, `run --reference-free` (citing a fix validation), and `fixval-check` |
| `ens_data_fix.py` | ENSEMBLE (A)'s entrypoint at the fixed producer: `ensemble_data`, byte-identical, with six recorded swaps (`--fix-validation` or `--reference-free`; section below) |
| `ens_identity.py` | ens-build's `identity_check.py`, byte for byte (sha256 equal to the file at `6c0205ed`) |

`ens_ll5d_b.run` runs unchanged, through `RunMode` subclasses.

## The checks

**`run --fix-validation`.** Exactly one item, run on DEF 135. The `--code-reference` is the member's own v1 product,
and it must be in the pinned 135 release manifest under `--class`.
- The code guard requires every code digest the reference records to be the deploy's. The exceptions are the fix's
  declared files, which must have their declared digests, and at least one recorded file must actually differ.
- The guard's file set is then the M' set.
- The run record says mode `fix-validation` and carries the declared files and this mode's own code digests.

**The completeness forwarding (KNOWN_ISSUES 113 (b2), the director, 2026-12-12).** `s5e_trace.unf_inputs` copies
a fixed key list, so it drops a replica's `COMP_KEY` on every `s5p_numerics.unfold_one` path. The fixed `s5c_unfold.unfold`
refuses a registered replica `w_truth` that arrives without that key.
- Both `run` modes therefore call the writer inside the fix's own `s5c_unfold.completeness_forwarding()`.
- The entrypoint refuses in three cases: the producer has no such context manager, it swaps nothing, or it does not
  restore `unf_inputs` afterwards. The fix's swap is counted per module (an open scope does not re-wrap), so the
  writer's scope must be the outermost.
- Both run records name the swap (`completeness_forwarding`).
- `ens_ll5d_b.py` stays byte-identical. Its C-BIND rows run plain, without the swap.

**`fixval-check`.** It takes rerun-check's slot, which runs in-job on the compute node (`run_ll5d_launch.py:748`).
- It loads the producer under the validation's M' set (LR's read, F1): every saved reference's recorded code digests,
  with the declared files at their declared digests, as ONE set over the references (otherwise it refuses), plus the
  declared files. The record keeps `pinned_code`, `module_origins` and `module_origins_after`. An after-run origin
  failure fails the record.
- What "pinned to M'" covers (LR's re-read). ens_capture's `tracked_origins` checks a module's sha256 only where the set
  names its basename. The set is what the products record (ll5d_b's and ll5d's `code_digests`) plus the declared
  files. So `s5p_numerics` (its `jittered` builds the stat and control MC), `s5e_trace`, and every other module the
  products do not record are bound only by being tracked at their blob in the clean deploy, not by digest. That is the
  same binding as in run mode and in ll5d_b's C-BIND. `s5c_unfold` is a declared file and IS pinned.
- The relocation verdict is the A3 checker's `verify-verdict` on the verdict FILE (`--relocation-verdict`,
  `--relocation-checker`, each with its `--expect-…-sha256`). The checker is run as the launch driver runs it, and
  never re-implemented. The record keeps the verdict, the checker and the pair.
- A malformed manifest line is a STOP, not a traceback.
- The toy's b comes from its product name only; the release manifest pins that name. Only stat products record b
  themselves (`bootstrap_seed`, `jitter_seed`), and those are cross-checked.
- c and c_b come from the member's own unfolding MC, built by the producer's functions at M':
  - stat and control `setA_b<b>`: `s5p_numerics.jittered(inputs, bkg, JITTER_OFFSET + b)`;
  - toy: the nominal inputs;
  - the replica factors are drawn by the producer's `bootstrap_replica` at b.
- The jitter's float32 cast can move a row into another cell. c is computed on the jittered coordinates themselves, the
  ones the unfold binned, and the number of moved cells is recorded.
- On `xsec_flat` it runs `ens_identity.check`, after printing both dtypes. The tolerance the director accepted:
  - c_b > 0: |xs_new − xs_ref·c_b/c| ≤ rtol·|xs_new|, with rtol from the fix PR's dtype table (float64: 1e-12);
  - c_b = 0 < c, or c = 0: xs_new = xs_ref = 0 exactly.
- **Runtime power check** (ens-build): the same identity on the OLD numbers must fail on at least 50% of the class-(a)
  cells. Otherwise c_b/c is trivial, and an unfixed M' would pass.
- Every other array must be equal bit for bit. The meta is compared under rerun_check's rules: PER_RUN keys removed,
  A3's per-run symmetry, and the bound pins pair. The exception is the declared files' code digests, each checked from
  the reference's value to the declared one.

**C-SAMECODE (`fix_samecode_guard`).** A reference-free member that cites a fix validation needs all of the following:
- its done chain: PASS, mode `fix-validation`, DEF 135, the same writer, role, class and wrapper set, and the same
  fixval code;
- one M' file set, and that set must equal the member's deploy;
- an `ensemble-fixval/1` PASS whose rows are exactly the validation's products, each binding the validation's product
  and the release manifest's reference.

**A cited pins pair (LR's ruling R, the director, 2026-12-12).** In a fixval row, a3.pins_pair (the products'
old→new pins) is citable only under these conditions:
- the record's relocation names the bound A3 checker and verdict (`A3_CHECKER_SHA256`, `A3_VERDICT_SHA256`, the
  verdict DECISION-20261210 item 1 binds) and says PASS;
- the guard re-hashes the committed files and RE-RUNS `verify-verdict` on them with the record's pair;
- the row's saved and remade pins equal that pair, and its own pass is True.
A PASS-shaped verdict at any other sha refuses, and so does every pins pair without that binding.
`ens_capture.py` is unchanged. The fix's declared files are bound separately: the record's `fix` must be the validation
run's.

Each guard accepts only its own pair: `ens_capture.samecode_guard` refuses a fix validation, and this guard refuses a
reproduction validation.

## ENSEMBLE (A) at the fixed producer (`ens_data_fix.py`)

At M' an MC-bootstrap replica (`s5p_numerics --pairs b:j` with a bootstrap seed: the seeds class, centralstat139's
set A) divides by the central's completeness, kept under `s5c_unfold.COMP_KEY`. The frozen `ensemble_data` recomputes
completeness from the replica's resampled `w_truth`, so its C-GRID refuses such a member. `ensemble_data.py`,
`ensemble_common.py` and `evw5d.py` stay byte-identical. `ens_data_fix.py` swaps six of their functions at runtime,
each only after checking that the target is the pinned file's own function (its code object equals the one compiled
from the pinned bytes, with the pinned defaults, no closure and ensemble_data's globals), and records the swaps:

1. `row_operands`: with COMP_KEY, the prior is `s5c_unfold.completeness_weights(d)[mask]`; without it, the original.
2. `capture_unfold`: the original inside `completeness_forwarding()`, keeping the unfold input for swap 5.
3. `wrapper_code_digests`: adds `fixval/*.py`, so `validation_code` binds a reference-free member only to a
   validation that ran through this module.
4. `code_pins` (`--fix-validation`): the reference's digests with the fix's declared files (`fix_code_guard`).
5. `check_binding` (`--fix-validation`): identity on `xsec_flat` plus the runtime power check, `check_rerun` for the
   rest. c and c_b come from the captured input and are recomputed on CPU from the member's own MC (the pinned
   `--npz`, jittered at j; the MC stream at b). The member's argv is read once before ensemble_data runs, and the
   `--npz` and `--bkg` bytes are hashed against it. The comp key, the mask, the MC rows and the replica weights must
   each agree by dtype, shape and bits, and c and c_b exactly, or the member refuses. The capture must equal the
   remade product in bits and shape.
6. `validation_code` (`--reference-free`): the member must be one data pair with a bootstrap seed; the cited
   validation must be a fix validation of THIS fix; its reference must be one product of the pinned 135 release,
   read from the repo at its sha256, whose recorded code map equals the validation's; and the code set it executed
   must equal swap 4's M' set on that committed reference.

Before anything is probed or opened, `main()` runs ensemble_data's own fence on `--fix-files` and `--out`, then its
`absent()` on `--out`. An inner `--make-table` refuses (it is a preparation step for plain `ensemble_data`).

```
ens_data_fix.py (--fix-validation | --reference-free) --fix-files F --expect-fix-files-sha256 S -- <ensemble_data argv>
```

The seeds class of `../arrays-a-20261210/` runs every member this way (`fix-files-ki113.json`).

## Tests and mutants

- `nd-unfolding/tests/test_ens_ll5d_fix.py`;
- `nd-unfolding/tests/test_ens_identity.py`, ens-build's 7 tests;
- `nd-unfolding/tests/test_ens_data_fix.py` (`ens_data_fix.py`, 43 tests);
- `mutants_fixval.py` here: 172 mutants and 2 controls (ens_data_fix's are the EDF-*), run on the hub VM
  (`vm_campaign.sh`; with `--overlay-ref <head> --overlay` the four M' files). Receipts sit beside it:
  `vm-mutants-fixval-9a1a7240.txt` (147/150); its three EDF-5 survivors are killed at `a2613a11` (dry edf-r6b).

## Reads

`reads/read1-arrays-a-fixval-*`: the HIGH read at `c9310456` (codex-school2, gpt-6.2-sol, high; REVISE). Its
prompt, report, run record, packet sums and the dispositions of all eleven findings are in that directory.
