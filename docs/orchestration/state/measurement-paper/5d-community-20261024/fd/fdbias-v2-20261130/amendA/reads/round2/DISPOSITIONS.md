# A0-L + adapter package v2: dispositions of the round-2 reads (2026-12-02)

**By** limitation-resolver. Reads: codex-school `8c556ca4…` (C) and Grok `8108c876…` (G), both on #1644 at `6abd5839`.
The director's rulings of 2026-12-02 apply:
- verify fd_f0_regrade's values from the verified bytes, never a live import, with a drift test;
- "unbound-ok" is NOT equivalent: fix it and mutate it;
- provenance from the verified loader, immutable snapshots, stale Sessions refused;
- the lock mutants run in fresh processes.

Every finding is ACCEPTED unless marked. "→" gives what v2.1 does.

## The read boundary

| # | finding | from | disposition |
|---|---|---|---|
| B1 | A leading `./` (and other noncanonical spellings) survives `denied()` | C, G | → `denied()` refuses any path not equal to its own normalised posix form: a leading `./`, `//`, a trailing `/`, empty or `.` components. A test and a mutant |
| B2 | fd_f0_regrade's TRUTHS/RATIO/HYP come from a live (possibly cached) import, not the hashed bytes | C, G | → **the values are evaluated from the git-show bytes that C-PIN hashed**, by a restricted AST evaluator that admits only literals, tuples, dicts, `dict(...)` with keyword literals and `RATIO[<const>]`. Nothing is executed and no import runs. This is stricter than the approved exec of the bytes into a fresh module, which would still run fd_f0_regrade's own imports (`s1_assemble`, …) from the worktree. **For the director to confirm.** A drift test asserts that the evaluated values equal the production import's values. A0-L no longer imports fd_f0_regrade at all |
| B3 | The core accepts any adapter's `CODE_PINS`, so a caller-supplied adapter widens the allowlist | C | → the core holds its own table of adapter pins by NAME (I: none; II: s5p_truths `40b6506d…`) and refuses an adapter whose name or pins differ |
| B4 | Executable dependencies (fd_1b_toys, s5n_pseudo, s5p_truths) are live imports | C, G | PARTLY: the code that runs is necessarily the imported code. → each imported module's `__file__` must resolve to its pinned repository path, and C-CLEAN is checked at `open_bound`, at scope entry and at exit, so tracked files equal the pinned blobs throughout. Documented as the limit of the guarantee |
| B5 | The fine `rho_npz` is opened outside readset (hash, then reopen) | C, G | → **an explicit phase boundary**: `adapted()` refuses a real (non-synthetic) fine ratio unless the caller passes `external_npz="A0-N"`. That is documented as leaving readset's guarantee, for NERSC under A0-N. The 4 `rho_npz` paths are listed in the README, computed by command from the committed fine ratio JSONs |
| B6 | The boundary tests could pass a broken boundary: (i) no assertion that git is not called before a refusal; (ii) the fixed-commit test compares HEAD with HEAD; (iii) `os.open` and subprocess reads escape the guard; (iv) the adapter Reads expectations come from production objects, and `_load` drops hits on error | C, G | → (i) a git-call counter in refusal tests. (ii) a ReadSet pinned to b00fac6e reads `amendA/a0l/a0l.py` and must get v1's bytes (7f7e1c48), not HEAD's. (iii) the guard also patches `os.open` and records every subprocess argv; only `git show/rev-parse/status` are allowed. (iv) an independent literal expected read set; `_load` keeps hits |

## A0-L v2.1

| # | finding | from | disposition |
|---|---|---|---|
| A1 | Nominal is classified without its build label, and a pinned nominal raises a manifest error instead of the documented REJECTED | C | → `classify(name, model, schema, found, pinned)`: NATIVE-nominal needs label = model = "nominal" and no pin. `survey()` emits REJECTED per truth rather than raising. Tested through `survey()` |
| A2 | Survey assertions omit model, pin and schema | C | → the full per-truth record (model, pin, path, schema, verdict) is asserted against independent expected values |
| A3 | No mutants for end C-CLEAN, the HEAD check, log == allow, manifest-vs-regrade pin agreement | C, G | → a mutant each, each with a target test |

## Adapters v2.1

| # | finding | from | disposition |
|---|---|---|---|
| D1 | A forged `Ratio` (W1's label, path and sha; GiBUU's data; recomputed canon) passes | C | → `Ratio` objects carry a loader seal: `open_bound` registers (truth, canon, frozen bytes) in a module-private registry, and `adapted()` refuses any Ratio not in it. Synthetic ratios get their own harness-only seal |
| D2 | `bound` is mutable after entry; `Session.ratio()` returns a shared mutable payload | C | → `adapted()` snapshots the bound set at entry into a private, immutable store (canonical JSON bytes). Each call gets a fresh parse, so a caller's edits cannot reach the driver, and the wrappers consult only the snapshot |
| D3 | `Session.truth_weight` skips the canon check ("unbound-ok" is not equivalent) | C, G | → it runs the same pair check as `experiment()` and uses the snapshot. **The "equivalent by design" label is removed**, and the mutant runs with its own target |
| D4 | An unbound nominal (None) passes | C | → nominal must be in the bound set to be used |
| D5 | A stale Session works after exit | C | → each scope has an id. A Session refuses when its scope is no longer the open one |
| D6 | The thread guard does not cover the patched `truth_model` | G | → the replacement `truth_model` checks the owner thread too |
| D7 | Aliases: a pre-entry `from fd_1b_toys import experiment` skips the canon check | G, C | → documented in the docstring and README, with the stale-Session rule |
| D8 | `test_fine_truths_map_to_fine_ratio` covers only A7_genie_cv | C | → all four fine truths |

## Mutation attribution

| # | finding | from | disposition |
|---|---|---|---|
| M1 | The runners credit FAIL or ERROR, so a masking error counts as a kill | C | → the runners credit only FAIL (an assertion failure) on the target. Targets that expect an exception catch it and assert its message |
| M2 | `no-lock` and `lock-not-released` poison the shared process | C | → the guard tests run in fresh subprocesses, one per test |
| M3 | Missing mutants: git-before-refusal, commit pinning, `./`, the experiment and half_truth wrapper removals, scope expiry, post-entry mapping or payload change, per-attribute restoration (×5), the truth_model thread check, the truth_weight canon recheck, unbound nominal, AST-vs-import drift | C, G | → one each, with a named target |
| M4 | The fine-loader digest-skipping mutant | C | NOT ADOPTED: the digest check is in `s5p_truths.load_fine_rho`, pinned and unedited, so it cannot be mutated here. It is an A0-N item (B5) |

## Carried, not changed here

- C's ITEM-1 "A7 weighting": decided separately (build-set option (b1), the director, 2026-12-02).
- The A0-L re-run still needs a fresh GO.
