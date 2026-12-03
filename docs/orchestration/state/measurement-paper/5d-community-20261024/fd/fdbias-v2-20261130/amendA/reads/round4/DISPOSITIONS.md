# Round 4 (package v2.2, receipts head 6373232f): dispositions (2026-12-03)

**By** limitation-resolver. Reads (round 4 was the last):
- codex-school `98f2173c…` (C), gpt-6.2-sol, read-only;
- agy gemini-4-hydrogen-xhigh `8edc3117…` (A), inputs unmodified.

Both said READY AFTER FIXES, and both reports were read in full (C 47 lines, A 103 lines).

**The director's scope ruling (2026-12-03):** G1–G9 in scope, as proposed. O7 and O8 out of scope, as README limits.
The closure: a delta-only check by each raising family on its own items, plus the director's read. There is no fifth
round.

The final delta's code, tests and mutants are commits `6308f089`…`fc264f06`. The READMEs and these dispositions are
the next commit, and every receipt records that commit's head (G9).

## In scope: fixed

| # | finding | from | fix | regression test / mutant |
|---|---|---|---|---|
| G1 | The module scanner misses nested stores and method calls, aliasing, import/def/class/except/match bindings, module-level calls, and same-line order | C Item 2; A Item 2 | Stores and method calls are checked at the ROOT of any chain, anywhere. Any non-plain binding of the names is refused. At module level, any other read of the names, and any call of globals/vars/locals/exec/eval/compile/setattr/delattr/__import__ or of a local function or class, is refused. An `if __name__ == "__main__":` block is not scanned. Order is by statement position. a0l.py is re-pinned in the core | `Regrade.test_refuses_*`, `test_function_bodies_may_read`, `test_main_block_is_not_scanned`, `test_assignment_values_may_read_ratio`, `test_refuses_same_line_reversal`; one `scan-*` mutant per rule, each against a fixture that only that rule refuses |
| G2 | `clean()` ran a repository-wide `git status`, which can re-hash a stat-changed DENYLISTED file | C Item 2 | `readset.clean(repo, pathspecs)` runs `git status` limited to its pathspecs, and refuses one that is, or contains, a denylisted prefix. A0-L and the core use `("nd-unfolding", amendA)`. Both guards require exactly those pathspecs | `Clean.*` / `clean-unscoped`, `clean-pathspec-unchecked`, `clean-empty-ok`; `Controls.test_clean_pathspecs_are_the_running_code` / `clean-pathspecs-widened` |
| G3 | ReadSet accepts a tree id, and its commit is writable | C Item 2 | `git cat-file -t` must say `commit`. `commit`, `allow` and `repo` are read-only; the allowlist widens only through `load_manifest` | `CommitIdentity.*` / `commit-type-unchecked`, `commit-writable` |
| G4 | A scope can enable code whose pins were never checked; a nominal-only scope loses the commit; a lazy import escapes the module scan | C Item 3 | `adapted()` re-verifies its enabled code (`scope_pins`) by pin at the entry HEAD. A scope with no sealed ratio needs the BoundSet, whose commit must be the entry HEAD. The module scan re-runs at exit | `Pins.test_scope_reverifies_its_enabled_pins` / `scope-pins-unverified`; `test_nominal_only_scope_needs_the_boundset` / `nominal-only-unchecked`; `Undo.test_exit_rechecks_loaded_modules` / `exit-modules-unchecked` <!-- absence-ok: the reviewers' finding about unchecked pins, quoted; not a claim that a result does not exist --> |
| G5 | Pre-installed s5p dispatch skips the wrapper; ratio=None passes with nominal unbound; a synthetic fixture from a real fine JSON escapes the A0-N gate | C Item 3; A Item 3 | The scope refuses entry if `_s5p_truths` is already installed. The wrapper applies whenever II is enabled, and refuses None unless nominal is bound. A synthetic fine ratio whose rho_npz path or sha is one of the four real ρ files (`REAL_RHO`) needs `external_npz="A0-N"` | `GuardFresh.test_preinstalled_s5p_refused_fresh` / `preinstalled-s5p-ok`; `AdapterII.test_truth_weight_refuses_none_without_nominal` / `tw-none-ok`; `test_synthetic_fine_naming_real_rho_refused` / `synthetic-real-rho-ok`, `synthetic-real-rho-by-path-only` |
| G6 | An exit from another thread skips the repository checks | C Item 3 | After restoring, C-CLEAN, HEAD and the module scan run on every exit, including from another thread; then the other-thread refusal | `GuardFresh.test_exit_from_other_thread_still_checks_the_tree_refused` / `other-thread-skips-checks` |
| G7 | A leftover FDBIAS_TRUTHS_REPO alone disables the HERE check | A Item 2 | Test-copy mode needs FDBIAS_TEST_COPY_DIR equal to the copy's own resolved directory too. The mutant runner sets both | `Pins.test_test_copy_needs_both_variables` / `test-copy-one-variable`; `test_core_outside_its_directory_refused` / `here-unchecked` |
| G8 | Attribution and coverage | C Item 4; A Items 1, 4 | Fixtures that the mutated evaluator accepts: `dict(**{"a": 1})`, `HYP["W1"]`, a tuple-key slice. `unknown-adapter-ok` uses the real module under NAME "III". `unbound-*` target `s.ratio`. `payload-shared` targets two independent reads. Thread-test worker exceptions re-raise on the test thread. Both guards check that git's operands are EXPECT_HEAD and allowlisted paths. New tests and mutants: open_bound start/end C-CLEAN, entry C-CLEAN, multi-commit, each table field, install origin, duplicate evaluator definitions, the evaluator sentinel (no other top-level code runs), exit HEAD on an exception, core-never-imports, the F7 annotated/tuple/delete/unhashable forms, survey's nominal manifest fallback, and readset's git-failure and missing-in-commit refusals. The test-name slip in DISPOSITIONS-round3 (`test_function_bodies_may_read_and_call_methods`) is corrected here: the tests are `test_function_bodies_may_read` and `test_refuses_a_method_call_in_a_function` | the receipts |
| G9 | Fresh receipts at one head | C, A | All six receipts at the final head | `*/receipts/*-v2.2-final.txt` |

## Equivalent mutants retired (stated)

- `ast-dict-unpacking` and `ast-walrus-unscanned`. With either check removed, the expression evaluator's default
  refusal still refuses every such input.
- `unknown-adapter-ok`. Without the name check, every later `KNOWN_ADAPTERS[a.NAME]` lookup (scope_pins, the routes,
  the schemas) raises KeyError for an unknown NAME, so no input is accepted; the test still asserts the name refusal.
- The truth_weight "wrap only if install changed it" variant. With the pre-install refusal (G5), the wrapper always
  applies when II is enabled.

## Out of scope (README limits, the director's ruling)

- **O7 (C):** stale code cached in a long-lived process after an edit and revert. Every binding scope runs in a fresh
  process. The A3 runner must state, and test, that it spawns one. No load-time digests.
- **O8 (C):** direct `s5n_pseudo.truth_weight` calls are checked for bound-ratio membership only. Truth association is
  enforced on `Session.truth_weight`, the checked path.
