# FDBIAS Amendment A: the per-truth adapter package v2.2, final delta (2026-12-03; for the closure checks and the director's binding)

## v2.3: adapter (iii) for closure_nuwro (DRAFT, NOT BOUND; package v2.3 step 3)

**By** limitation-resolver, 2026-12-04, under the director's rulings of that day: (a) adapter (iii) is the route; (1)
`pvl_lib.row_weight` unchanged, F0b row 3's truth weight and the legacy product's law (the F1 bridge rejected); (2) the
edges equality settled by committed evidence, with the runtime guard kept; (3) a grid mismatch comes back to the
director. Adapters (i) and (ii) are byte-identical to their binding (DECISION-20261203-fdbias-adapters-bound, #1687).
`fdbias_truths.py` (v1, superseded evidence) is not touched.

| file | sha256 | what changed |
|---|---|---|
| `adapter_iii.py` | `76d9e8c192d1a2e84121d21441797b26d11b5ce8fb09cf077849e995ba3ad143` | New. NAME "III", truth closure_nuwro, schema pvl-ratio/1, model pvl_ratio. `weight()` refuses unless the amplitude is 1, the ratio is pvl-ratio/1 with L-5D-PV's axes, and the inputs' edges are `pvl_lib.FINE` axis by axis; then `pvl_lib.row_weight` unchanged. `install()` adds pvl_ratio to `s5n_pseudo.truth_weight` (refusing a second install), and every other name passes through. Pins `pvl_lib.py` `f8a7d2c2…`. |
| `fdbias_core.py` | `ca813e1e2aa74592fa1bdfc46f6977365f03638165605cb1472e1e55ecd523e7` | `KNOWN_ADAPTERS["III"]`; `pin_of` gives closure_nuwro fd_f0_regrade's `RATIO["closure_nuwro"]` (that branch only); `check_modules` requires adapter III's `pvl_lib` to be the loaded module from its pinned path; the scope refuses a pre-installed pvl_ratio dispatch and wraps `truth_weight` when II or III is enabled (marker copied); `MANIFEST_SHA256` re-pinned to manifest v2.3 `33cf9d5f`; `a0l.py` re-pinned to A0-L v2.3. |
| `test_adapter_iii.py` | `b821560dfbec954fd845a60ab8ee4b63f3ae3a6703c7aafd0ba72b2be9e65350` | New, 27 cases: Route (model, schema refusal, needs (iii), the placed file by pin with the exact read set, the other truths' pins unchanged), Weight (an independent per-row lookup over in-grid, out-of-grid, sentinel, non-finite and truth-cut rows; the scope; the experiment's truth; (iii) alone = with (i)+(ii)+(iii)), Guards, Unchanged (the director's test: the routes of all ten other truths, and the weights of the six locally weightable ones, nominal, W2, W3, W1, stage0c_gibuu and A7_mnvtune, are identical with (i)+(ii) and with (i)+(ii)+(iii); the four fine A7 truths are covered by the pass-through test, every other name reaching the original dispatch with identical arguments, and their real weights are A0-N's to check, since their rho files are on pscratch), Scope, and Evidence (the committed truth-control chain's fields). |
| `mutants_adapter_iii.py` | `6fa231e2b62dbe68278e59f18e2a88459873aea1298a3c14811908de368005b3` | New, 22 mutants (13 in adapter (iii), 9 in its core hooks), each killed only by an assertion failure of its named case, after a baseline. `core-iii-schema-widened` was retargeted to `Route.test_open_bound_loads_the_placed_file_by_pin` after the pre-check (see `../precheck-v2.3-4ac42a26/DISPOSITIONS.md`). |
| `mutants_adapters.py` | `1e138eb959f9bcd8e8a9e42a64a98b21ad65321d627beeb77a3e9f06c75c017c` | One anchor re-pointed (`tw-not-wrapped`, to the II-or-III line); a baseline first; the INVALID rule. |
| `test_mutant_runners.py` | `2e2513c5c4ad9ebea33958059499a879d0da4fd7bdd70977e186e5a8fdf13274` | New: 10 tests of both runners' verdicts (round 2 included), with no harness run. |
| `test_adapters.py` | unchanged (`3f46dcdf…`) | It passes on the re-pinned core (`../receipts-v2.3-faeee6de/adapters/harness-v2.3.txt`: 96 OK, 9 skipped). |

**The edges equality, from committed records** (the director accepted it, 2026-12-04; case `Evidence.test_truth_control_chain`):
`../../../receipts-stab-a1r/dry/truth-control.json` (task `stab_control_closure_closure_nuwro`, ratio `38e47eb6…`, C1
32849103 rows with 0 differing, C2 65856 cells bitwise, code `37ff9d02…` = today's `estimator_stability_probe.py`,
whose `pvl_ratio_weight` refuses unless the inputs' edges are `pvl_lib.FINE`); that run's `--npz` is
`of_inputs_5d.npz`, whose pins check (`pins/pins-check.json`, PASS) gives `07fccc1a…` = `s1_assemble.INPUT_NPZ_SHA256`,
the pin fd_1b_toys enforces; both paths load it with `s5c_unfold.load_inputs(a.npz)`.

**Runner rule, round 3** (read v23-1, findings 11 and 12; the director's rulings of 2026-12-04). Every mutant
and baseline run goes through `../unittest_json_shim.py`, which runs the test file (imported, never as __main__) and
writes its exact result as JSON: testsRun and the failing and erroring test ids. `../mutant_verdicts.py` judges each run
on that result, never on stderr text. A run is INVALID, and the campaign stops (exit 3), on: "No space left on device"
or "Disk quota exceeded" anywhere in either stream (no bare token); an exception line `^[\w.]+: \[Errno (-?\d+)\]`
with an infrastructure errno (by symbolic name: EIO, ENOMEM, ENFILE, EMFILE, EFBIG, ENOSPC, EROFS, ENOBUFS, EDQUOT,
EAGAIN) or a negative one, while any other errno line counts nowhere; a missing or malformed result, a testsRun other
than the baseline's, or a return code other than 0 or 1 (a signal included); an ERROR of the named target; free bytes
below 2 GiB or free inodes below 100 000 at any 0.5 s sample; the deadline (600 s per run: each runner cites its measured
baseline wall, three times which is below that floor); or an OSError while preparing or running. A kill is the named
target in the parent's failures. The baseline passes the same checks on both streams; the campaign refuses to start
below 30 GiB or 100 000 inodes free. Limits: a fill that comes and goes between two samples; an infrastructure ENOENT or
EACCES that fails a named test would be credited as a kill. `../test_mutant_verdicts.py` (14 tests) runs real child
processes for the deadline, a signal after a printed tally, and an embedded child FAIL header.

**Receipts:** the first v2.3 receipts at `faeee6de` are CLEAN (`../receipts-v2.3-faeee6de/`, committed at `ce61a023`).
The round-3 runner changes (read v23-1) require them to be rerun at the package's next head.

**Notes.** (1) Enabling (iii) without (ii) newly applies the core's checked `truth_weight` wrapper to direct callers of
`s5n_pseudo.truth_weight` for every model, so such a call can refuse where it returned a weight before; the
unchanged-weight claim is for the checked `Session` path of bound truths (read v23-1, finding 5). (2)
`independent_row_weight` in `test_adapter_iii.py` omits histogramdd's closed right edge and a truth cut; the sampled rows
avoid both, and the same test also compares with `pvl_lib.row_weight` itself.

## v2.2 (the bound record; where the v2.3 section above changes a statement, v2.3 holds)

**By** limitation-resolver, under the director's ruling (b) of 2026-12-02. v2.2 applies the round-3 fixes F1–F11 that
the director put in scope on 2026-12-02 (`../reads/round3/`: codex-school `12af4f9d…`, agy `becfc26c…`; dispositions
in `../reads/round3/DISPOSITIONS.md`), and the final delta G1–G9 after round 4, the last read (`../reads/round4/`:
codex-school `98f2173c…`, agy `8edc3117…`; dispositions in `../reads/round4/DISPOSITIONS.md`). Closure: a delta-only
check by each raising family on its own items, plus the director's read. A0-L (record b5d82620) found:
- native: nominal, W2, W3;
- adapter (i): W1, stage0c_gibuu;
- adapter (ii): the five A7 truths;
- closure_nuwro: UNKNOWN.

The GiBUU family is empty without adapters. **The director binds (i) and (ii) separately, by their own files and
shas.** The build-set weighting for nominal and A7_mnvtune is a separate amendment (option (b1)).

| file | sha256 | role |
|---|---|---|
| `fdbias_core.py` | `d8d3202735afbe5dab4f75ef9f9bdcd4016dff0fd6705a39b2d5bd7ded9e0eac` | The common core. It imports neither adapter, and never `s5p_truths` at module level. It pins both adapter files (`KNOWN_ADAPTERS`). |
| `adapter_i.py` | `7b6aa3756ace8d7e1fb56ef0f4e47bff64930caf571122daa8a178a50dc91ad3` | Adapter (i): W1 and stage0c_gibuu, model `eavail_shape`. It installs nothing. Unchanged since v2. |
| `adapter_ii.py` | `02eeff6af29259854b625df2b4e6a598cfca26c4d1fdec4d26391a48dbfc1f15` | Adapter (ii): the five A7 truths, `coarse_ratio` or `fine_ratio` through `s5p_truths.install` (`40b6506d…`). Unchanged since v2. |
| `test_adapters.py` | `3f46dcdfb771d04e1d3da21a7fb91fd2e0615fbe59eeef3ff3f2909fb454fd0e` | The harness: 96 cases, each with an expected value (`receipts/harness-v2.2-closure.txt`). A refusal test lets any other exception propagate as an ERROR. The guard cases run each in a fresh subprocess, and a child ERROR is re-raised as an ERROR. |
| `mutants_adapters.py` | `4d03e89098f36ee5b43b19cb7d4e356a31e1fb8883bf6e21828e7cb2817df589` | 92 mutants, each killed by an assertion failure of its named target, never by an error (`receipts/mutants-v2.2-closure.txt`). Retired as equivalent, with the reasons in `../reads/round4/DISPOSITIONS.md`: `unknown-adapter-ok` and the conditional-wrap variant. |

The v2.1 receipts (`receipts/*-v2.txt`) and the round-4 input receipts (`receipts/*-v2.2.txt`) stay unchanged,
SUPERSEDED-BY the closure receipts (`receipts/*-v2.2-closure.txt`; the `*-v2.2-final.txt` set at 3aa67373 is kept as
the closure checks' input). Every final receipt (here, `../a0l/receipts/` and
`../manifest/receipts/`) records the same head.

**v1 stays in place, SUPERSEDED-BY v2.** It is evidence: `../a0l/run/ERRATUM.md` cites `fdbias_truths.py` b48cd039,
which is at fed34b33 per `../a0l/run/CODE-AT-COMMIT.md`.

| v1 file (unchanged) | sha256 | SUPERSEDED-BY |
|---|---|---|
| `fdbias_truths.py` | `b48cd039c3d7a20ffb438fc12a7aab4531d3fb0ba09ded14d2822b215323315d` | `fdbias_core.py` + `adapter_i.py` + `adapter_ii.py` |
| `test_fdbias_truths.py` | `8e4f022450cc1c2d0ebdf56332623424908f482f9fe936f0cae6f97285dbd8e9` | `test_adapters.py` |
| `mutants_fdbias_truths.py` | `34a6f5f283ebcee29236538a959f3eb54845c8d40b8b30d3f651baf239927c51` | `mutants_adapters.py` |
| `receipts/harness.txt`, `receipts/mutants.txt` | (v1 receipts) | the v2.2 receipts |

v1 is not to be run or bound.

## What the core guarantees

- **Reads.** `open_bound(truths, adapters)` checks the adapters, a clean tree and the loaded code (below). It reads every
  pinned file through `../manifest/readset.py` from one 40-hex commit (`--no-replace-objects`, `GIT_*` scrubbed): the
  core's pins, `../a0l/a0l.py`, the enabled adapters' own files, and `s5p_truths` if (ii) is enabled. It takes
  fd_f0_regrade's TRUTHS/RATIO/HYP from the verified bytes with A0-L's AST evaluator. That evaluator is compiled from
  a0l.py's verified bytes: only the definitions `a0l.EVALUATOR` names; nothing else of a0l.py runs, and nothing is
  imported. It then loads each ratio from the manifest (`c44a1d75…`) by fd_f0_regrade's pin, parsed from the hashed
  bytes, and checks that the tree is still clean and HEAD is still that commit. The read set is exactly those files.
- **Known adapters only, by identity.** The core reads the adapters once (a generator cannot slip past). Each must match
  the core's table (name, truths, schemas, code pins). It must also be the module object `adapter_i` or `adapter_ii`
  itself, loaded from the core's own directory, with `model_for` and `install` defined in that module. Its file is read
  by the core's pin. An object that copies an adapter's fields, or a module with a replaced `model_for`, is refused.
- **Provenance.** `open_bound` seals each Ratio it creates in a seal record: truth, canonical bytes, canon, path and the
  commit read. A Ratio cannot be re-initialised. `adapted()` refuses any Ratio it did not seal, any whose attributes no
  longer equal its record, and any bound under another truth. It takes every byte from the record. The harness uses
  `synthetic()`, with `allow_synthetic=True`.
- **Read once, read-only snapshot.** `adapted()` reads the caller's mapping exactly once and validates that copy. The
  snapshot is a read-only store of the seal records' canonical bytes. Every call parses a fresh payload and re-checks
  its canonical sha256, so neither editing a returned dict nor replacing the caller's mapping after entry can reach the
  driver.
- **The checked call path.** In the scope, `fd_1b_toys.experiment` and `half_truth` refuse any (truth, ratio) pair that
  is not the bound one, then pass on the snapshot's payload. Nominal must be bound, and comes with None. `truth_model`
  refuses an unbound truth. With (ii), `s5n_pseudo.truth_weight` is wrapped and refuses a ratio that is not one of the
  scope's bound ratios. `Session` supplies ratios itself.
- **SINGLE-THREADED USE ONLY.**
  - Re-entry and nesting are refused.
  - The wrappers, the replacement `truth_model` and `truth_weight`, and every `Session` method refuse other threads.
    They also refuse once their scope has ended (a stale Session or wrapper), including while a newer scope is open.
  - Leaving the scope from another thread restores everything, then refuses.
  - A `from fd_1b_toys import experiment` taken BEFORE entry keeps the unchecked original. Import modules, never their
    attributes. For parallel work, use separate processes.
- **Executable code.**
  - fd_1b_toys, s5n_pseudo and readset must be imported from their pinned paths. For (ii), s5p_truths is also checked:
    the module (ii) installs must be the loaded one.
  - Every loaded module whose file lies in the repository must be tracked.
  - The tree must be clean, and HEAD must be the commit `open_bound` read: at `open_bound`'s end, at entry, and at exit,
    normal or not. On an exception the exit checks still run, and a refusal is chained to it.
  - The code that runs is the worktree's, which equals the committed blobs while clean: that is the limit of the
    guarantee.
- **Fine ratios.** Their ρ arrays are pscratch npz files that `s5p_truths.load_fine_rho` reads directly, hashing and then
  reopening, outside readset. `adapted()` refuses a real fine ratio unless `external_npz="A0-N"`, which declares that the
  caller is leaving readset's guarantee (NERSC, A0-N). <!-- absence-ok: scope of the local harness; the real-rho reads are named A0-N items -->
- **Patched, and restored one attribute at a time on any exit:** `fd_1b_toys.truth_model`, `.experiment`, `.half_truth`;
  `s5n_pseudo.truth_weight` and `.TRUTHS` (only if (ii) is enabled).

- **Round 4's final delta (G1–G9):**
  - C-CLEAN runs `git status` limited to the running code (`CLEAN_PATHSPECS = ("nd-unfolding", amendA)`), so git
    re-hashes no denylisted file.
  - ReadSet accepts only a commit object, and its commit and allowlist are read-only.
  - `adapted()` re-verifies, by pin at the entry HEAD, the code of the adapters it enables. A scope with no sealed
    ratio needs the BoundSet, whose commit must be the entry HEAD. The module scan re-runs at exit, so lazily imported
    modules are checked.
  - The scope refuses entry if s5p's dispatch is already installed. With II enabled, the truth_weight wrapper always
    applies and refuses `None` unless nominal is bound. A synthetic fine ratio naming one of the four real ρ files
    needs `external_npz="A0-N"`.
  - Every exit, including one from another thread, restores the patches, then checks C-CLEAN, HEAD and the module scan.
  - Test-copy mode needs both `FDBIAS_TRUTHS_REPO` and `FDBIAS_TEST_COPY_DIR`, the latter equal to the copy's own
    directory.
- **The last pass (G1b–G8b, `../reads/round4/CLOSURE-GB.md`):**
  - C-CLEAN's pathspecs also cover every loaded repository module file outside the two directories.
  - A no-ratio scope needs a real BoundSet.
  - Pre-installed s5p dispatch is refused for ANY scope.
  - Real-ρ paths are compared normalized.

## Limits (the director's rulings of 2026-12-02 and 2026-12-03)

**Threat model: honest mistakes and drift in a single cooperating process, not an in-process adversary.** A round-4
finding on O1–O6 needs a failure that a non-adversarial caller could cause.
- **O1 An in-process adversary.** Out of scope:
  - `from` aliases taken before entry (of `experiment`, `half_truth` or `truth_model`);
  - functions or modules cached in `sys.modules` before entry from other bytes;
  - `object.__setattr__` on core objects;
  - monkeypatching of the core's own globals.
  The checked path is the `Session` and the wrapped entry points inside the scope.
- **O2 Tampering with `.git` on disk** (objects, grafts, alternates), beyond readset's `--no-replace-objects` and
  `GIT_*` scrubbing.
- **O3 The driver's delegated reads.** fd_1b_toys loads flux, model and detector files itself. They sit outside readset
  by design, under the driver's own pins, and belong to A3's binding.
- **O4 The fine ρ npz hash-then-reopen** in `s5p_truths.load_fine_rho`. Deferred to A0-N (below).
- **O5 The test guards' reach.** Imports (`io.open_code`), loader- or cache-driven code reads, and interpreter-path
  aliases are not intercepted. The guards treat every `os.open` as a read and compare paths by realpath.
- **O7 Stale code in a long-lived process.** Code cached after an edit and revert is not detected. **Every binding
  scope runs in a fresh process**; the A3 runner states and tests that it spawns one.
- **O8 Direct dispatcher calls.** `Session.truth_weight` is the checked path. A direct `s5n_pseudo.truth_weight` call is
  checked only for bound-ratio membership, not for which truth the ratio belongs to.
- **O6 Transitive imports.** These are covered only as far as "every loaded module whose file lies in the repository is
  tracked" and clean+HEAD; anything further is O1.

## A0-N items (NERSC, read-only, under a fresh cov2d ack and the director's GO; checked against cov2d's protected paths first)

The four fine A7 truths' ρ files, computed by command from the committed fine ratios' `rho_npz` fields:

| truth | path | sha256 |
|---|---|---|
| A7_genie_cv | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz` | `124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b` |
| A7_genie_mec | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz` | `2945a15a54dcf71f7ff495555f3cd0efb6c486232c2ddc18d6bbad46579e09b3` |
| A7_nuwro | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz` | `c5e10bd0edf70b8aced95ab8214630998fd1c903683570be30b85e25c12637fd` |
| A7_gibuu | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz` | `d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491b` |

- the real-ρ positive cases;
- reading each npz's bytes once and checking them, which closes `load_fine_rho`'s hash-then-reopen;
- NuWro's zero-ρ cells (`s5p_truths.py:256–258`) checked against the required rows.

Not mutated here: the npz digest check, which lives in the pinned, unedited `s5p_truths.load_fine_rho`.

## Price

Both adapters run inside A3's pilot, as priced in rev 2 §8 (the per-adapter split earlier quoted here was unsourced, and
is withdrawn as in A-P1). CPU budget (the director, 2026-12-02): the m3246 project remainder, 108.2 node-h (receipt in
#1641), shared by every lane. A3's bulk runs on m3246_g, as rev 2 §8 binds (A-P1).

## Later changes

- 2026-12-12 (LR, owner): `test_adapter_iii.py` `Evidence.test_truth_control_chain` reads `estimator_stability_probe.py` at the
  run's pin M_A1 (`receipts-stab-a1r/README.txt` "Code pin M_A1", equal to the `pin=` on the job's first line), not at HEAD. The STOP-race fix
  changes the probe at HEAD, and the truth control's `code_sha256` names the probe the run ran. The file is now sha256
  `6165f3fe5fa74e659e7f9fec7d2172a9b28ef2cd03870a2b2698af4793202c09`; the table above records the reviewed version.
