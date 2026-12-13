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
- the six ACTIVE logins pin `nd-unfolding/ensemble/*.py` through a non-recursive glob, so new files here re-pin none
  of them. The exception is ll5d-launch: since #2118, its `fill_ll5d_pins.py` also globs `fixval/*.py`, so a new
  file here re-pins ll5d-launch;
- `ens_capture.py`, `ens_ll5d_b.py`, `ensemble_data.py` and `ensemble_common.py` stay byte-identical. Their digests are
  the wrapper digests that every existing validation binds (the director, 2026-12-12).

| file | what it holds |
|---|---|
| `fixval_core.py` | the shared core: the fix's declared files (`ensemble-fix-files/1`, pinned by sha256), the fix-aware code guard, c and c_b as `s5c_unfold.unfold` forms comp, the runtime power check, one product's comparison, the `ensemble-fixval/1` record, and C-SAMECODE for a member that cites a fix validation |
| `ens_ll5d_fix.py` | `ll5d_b`'s entrypoint: `run --fix-validation`, `run --reference-free` (citing a fix validation), and `fixval-check` |
| `ens_data_fix.py` | ENSEMBLE (A)'s entrypoint at the fixed producer: `ensemble_data`, byte-identical, with six recorded swaps (`--fix-validation` or `--reference-free`; section below) |
| `ens_identity.py` | ens-build's `identity_check.py`, byte for byte (sha256 equal to the file at `6c0205ed`) |
| `ens_ll5d_cbind.py` | C-BIND across the fix's code delta for the roles the fix does not reach: `run` and `cbind-check` (section below) |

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
- `nd-unfolding/tests/test_ens_data_fix.py` (`ens_data_fix.py`, 57 tests);
- `mutants_fixval.py` here: 196 mutants and 2 controls (ens_data_fix's are the EDF-*), run on the hub VM
  (`vm_campaign.sh`; with `--overlay-ref <head> --overlay` the four M' files). Receipts sit beside it:
  `vm-mutants-fixval-9a1a7240.txt` (147/150); its three EDF-5 survivors are killed at `a2613a11` (dry edf-r6b).
  `vm-mutants-fixval-7d226338.txt` (edf-r9, 194/199 after the delta read's fixes). Three survivors were equivalent
  and are dropped: the target loop's code-object, defaults and globals clauses, which `_frozen_globals` repeats for
  every top-level function. Two were test gaps, now closed: wrong bytes at the release location, and a non-target
  default (`main`). `vm-mutants-fixval-fbdf806a.txt` (edf-r10 at that head): 196/196 killed, both controls
  survived.

## Reads

`reads/read1-arrays-a-fixval-*`: the HIGH read at `c9310456` (codex-school2, gpt-6.2-sol, high; REVISE). Its
prompt, report, run record, packet sums and the dispositions of all eleven findings are in that directory.

`reads/read2-arrays-a-delta-*`: the review cap's ONE delta read of read 1's BLOCKERs at `ddd7b13a` (codex-school2,
gpt-6.2-sol, high; REVISE: B1, B2, B3, M7, M10 and a MINOR). The fixes and the dispositions follow the director's
ruling (2): B1 is closed by the runner's recorded task digest (`after_run`, and swap 6's snapshot check); B2 by
the namespace check (`_frozen_globals`); B3's two concrete bits are fixed and its re-pinned forged chain is
dispositioned under ensemble_data's trust model; M10 is left to the first real member. No further read.

## C-BIND across the code delta (`ens_ll5d_cbind.py`)

The director ruled this on 2026-12-12 as option A. Every (role, item) the fix does not reach reruns at M' and must
reproduce its v1 product **bit for bit**. `fix_reaches` says which: toy and stat on every item, control on `setA_b1`
only (`FIX_ITEMS`, whose roles must be `ens_ll5d_fix.FIX_ROLES`). So the controls `MaRES_0`, `Flux_0` and
`GEANT_Pion_0` take route cbind (ens-build's read r2, BLOCKER 1). A test pins it to `split_sets.py`'s committed
`member-sets.tsv`: a product is cbind's exactly when the fix does not reach it. Three producer files changed between M'^1 `e58e6db7`
and M' `a4fde1d9`. `CODE_DELTA` is exactly the ruled triples (path, M'^1 sha256, M' sha256). Each blob is also named
by its git blob id, so the run never reads a blob at M'^1. That matters because NERSC's producer is a worktree of a
blob-less, sparse clone, and only `git ls-tree` is safe there (ens-build).

- **`run`** uses `ens_ll5d_b`'s reproduction argv under another script, with `--class` required. It refuses:
  - DEF ≠ 135;
  - a writer `--item` or an expected product the fix reaches, or a writer `--role` other than the mode's;
  - a product or reference that is not a `--class` product of the 135 release manifest;
  - a reference that is not the release's bytes.
- `cbind_code_guard` checks the deploy first:
  - it must be M' `a4fde1d9`, checked out clean (`git status`, no blob read), with no assume-unchanged entry and the
    three allowance files materialized (`git ls-files -v` tag H);
  - its three files must be the M' blobs (sha256 and blob id), tracked once each;
  - M'^1's tree must name the M'^1 blobs there.
  Every digest a reference records equals the deploy's, except the allowance basenames, which must be the M'^1 sha256.
  Aliases (`x.py` and `prefix:x.py`) must agree.
- `loaded_delta` runs after the producer import and again after the writer. Every loaded producer module must be M'^1's
  blob at its path, except the three paths (at their M' blob), and none may be a symlink.
  - #2116 also changed `nd-unfolding/fd_xcov.py`, which no cbind role loads. If a cbind run ever loads it, the run refuses.
  - The post-writer verdict is written beside this process's own done marker (`<stem>.cbind-after.json`).
- No completeness forwarding is installed. A cbind role registers no replica `w_truth`, and if one ever did, the fixed
  unfold refuses.
- `run` alone certifies nothing. **`cbind-check`** gives the C-BIND verdict. It takes rerun-check's flags and writes
  `ensemble-cbind/1`:
  - each manifest row must be the pinned release's own (name, sha256), of a (role, item) the fix does not reach;
  - in `--remade`, passing cbind runs must have recorded each product's sha256, with their class among the product's
    release classes and passing pre- and post-writer `loaded_delta` records. Each product must be one the run's own
    writer argv names (truth, role, items), at the digest its done marker lists;
  - every non-meta array is equal in dtype, shape and bytes (`ensemble_common.check_rerun`), with no tolerance;
  - the meta is strict, except for PER_RUN, the A3 pins pair, and `code_sha256`, which may differ only on allowance
    basenames (saved at M'^1, remade at M');
  - the remade set must equal the manifest's;
  - rc 0 PASS, 9 otherwise.
- Read records: `reads/cbind-read-1/` (REVISE, 3 BLOCKER, 7 MAJOR at fb7b0845) and `reads/cbind-read-2-delta/` (the
  review cap's one delta read at 38a73d64), each with the prompt, the report, the run record and the dispositions.
  The delta read's two residues (`run`'s .done is not the verdict; a hand-forged done chain) are dispositioned there.
  `reads/cbind-control-read-1/` is the narrow delta read of the control-items change (REVISE, one MAJOR: `cbind_row`
  now requires the remade basename to be the saved one).
- Tests are in `nd-unfolding/tests/test_ens_ll5d_cbind.py`:
  - synthetic two-commit producers, including a blob-less sparse clone whose origin has been deleted;
  - `RealConstant`, which checks the shipped triples against this repository's history;
  - a check that `ens_ll5d_b.py`, `ens_capture.py`, `ens_ll5d_fix.py` and `fixval_core.py` are byte-unchanged;
  - `FixReaches` (the predicate against `member-sets.tsv`) and `Check.test_every_role_one_ulp`: the three cbind
    controls pass identical and fail one ULP; toy, stat and control `setA_b1` refuse with or without it.
- Mutants are in `mutants_cbind.py` here, run on the hub VM. Receipts: `vm-mutants-cbind-<head>.txt`; the last,
  at 0ea9aca1 (the control-items change), killed 95/95 with both controls surviving.

## LANE 2's producer P'' (`producer_ki113.py`)

The director's ruling (1) of 2026-12-12. LANE 2 validates #2116 in isolation on P'': abdc88c5, the producer that every
repo-local C_stat set A reference records, plus #2116's four declared files at their M' (a4fde1d9) blobs and modes.

- `producer_ki113.py build` makes P'' from git objects alone: abdc88c5's tree in a private index, four
  `update-index --cacheinfo` entries, `write-tree`, and `commit-tree` with abdc88c5 as the only parent and a fixed
  identity and date. The same objects give the same commit, `1a08792570e688c0ff428a5d0c57848559b49531`. It is pushed
  as the new tag `producer-abdc88c5-ki113`, which is never forced or moved.
- `producer_ki113.py check [--expect SHA]` fails closed unless:
  - each M' blob's sha256 is `fix-files-ki113.json`'s digest;
  - `git diff --raw abdc88c5 P''` names exactly the four declared paths, at their M' blob and mode, so every other
    path's blob and mode are abdc88c5's;
  - `git diff abdc88c5 P''` on s5c_pseudo.py, s5c_unfold.py and s5n_pseudo.py is byte for byte `git diff M'^1 M'` on
    them, #2116's own hunks, because abdc88c5 holds each at its M'^1 blob.
- **The one stated exception** (the director, 2026-12-12): `fd_xcov.py` is absent at abdc88c5. a293dc3de added it
  later, and #2116 changed it by two lines. P'' adds it WHOLE at its M' blob 184231be, because the fix's code guard
  (`fix_code_guard`) needs every declared file tracked once at its declared digest. The check asserts that this
  exception is exactly `ADDED_WHOLE`, that its status is A, and that no tracked file at abdc88c5 names `fd_xcov`, so
  nothing there can import it.
- **Known limit.** LANE 2 validates #2116 in isolation. M''s other code delta, 3669be38's `s5p_truths`
  (`s5p_numerics.py` 9d7c1232 → 7ad8ca0f at M'), is not on P''. For the data path it is covered by fs4-readout's
  data-central check at M' (normalized identity), which is cross-referenced here and not re-tested.
- **`producer_ki113.py` ignores replace refs.** Every git call runs with `--no-replace-objects`, and a grafts file
  refuses (read 3, MINOR).
- **Read 3** (`reads/read3-setA-lane2-*`, codex-school2 gpt-6.2-sol high, on 83bcda64) returned REVISE: 1 BLOCKER,
  1 MAJOR, 1 MINOR. All three were confirmed and fixed (`read3-setA-lane2-dispositions.txt`):
  - BLOCKER: the setA debug PW name failed `DEBUG_PW`, which now lists the class names;
  - MAJOR: `check_table` now binds each referenced member's cmd to the fields it checked;
  - MINOR: the replace-ref fix above.
  The mutants that 83bcda64's setA gates had made INVALID are re-targeted, and setA-dropped mutants are added.
- **Read 4** (`reads/read4-setA-lane2-delta-*`) was the review cap's one delta read. It returned REVISE with no
  BLOCKER: read 3's BLOCKER is closed. It raised one MAJOR and two MINORs:
  - MAJOR: an alternate pinned argv path. `--argv-json` must now be exactly the generator's attempt file.
  - MINOR: the debug guard accepted another class's debug PW. It now requires this class's.
  - MINOR: coverage. The `--x=v` forms are tested; the producer's git cases are recorded by demonstration.
  No further read follows, per the review cap.
