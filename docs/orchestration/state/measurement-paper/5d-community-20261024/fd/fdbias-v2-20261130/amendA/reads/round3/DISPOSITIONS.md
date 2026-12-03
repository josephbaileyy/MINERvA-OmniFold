# Round 3 (package v2.1, head 80ac487e): dispositions (2026-12-02)

**By** limitation-resolver. Reads:
- codex-school `12af4f9d…` (C), gpt-6.2-sol, read-only;
- agy gemini-4-hydrogen-xhigh `becfc26c…` (A), inputs unmodified.

Both said READY AFTER FIXES. Both reports were read in full (C 51 lines, A 85 lines).

**The director's scope ruling (2026-12-02):** F1–F11 in scope as proposed; O1–O6 out of scope, as README limits, under
the threat model "honest mistakes and drift in a single cooperating process, not an in-process adversary"; the cheap
partial fixes for O5 and O6 taken. Round 4 (codex + agy) is the last. After it, a delta-only check by the raising family
plus the director's read; no fifth round.

v2.2's code, tests and mutants are at `80c7e079` (commits `be9b246d`, `00538508`, `80c7e079`). The READMEs and these
dispositions are the next commit, and every v2.2 receipt records that commit's head (F11).

## In scope: fixed

| # | finding | from | fix in v2.2 | regression test / mutant |
|---|---|---|---|---|
| F1 | The core hashes a0l.py, then execs the worktree copy (`spec_from_file_location`) | C Item 2, 3; A Item 1 B2, Item 2.1 | `_regrade_values(a0l_src, regrade_src)` compiles only the EVALUATOR definitions from the verified bytes (no other line runs, nothing is imported). Clean+HEAD is re-checked at `open_bound`'s end | `Pins.test_evaluator_runs_from_the_given_bytes` / `live-evaluator`; `test_evaluator_needs_every_definition`; `Pins.test_open_bound_end_head_check` / `open-bound-end-gone`; `Reads.test_core_never_imports_regrade` (A Item 4) |
| F2 | A sealed Ratio can be re-initialised with another payload | C Item 3.1 | `Ratio.__init__` refuses an initialised object. Seal records (`_Seal`) hold truth, bytes, canon, path, commit and schema. `adapted()` refuses a Ratio whose attributes differ from its record, and takes every byte from the record | `Binding.test_sealed_ratio_cannot_be_reinitialised` / `seal-reinit-ok`; `test_changed_since_sealed_refused` / `seal-compare-gone` |
| F3 | Validation and the snapshot read the mapping twice; the snapshot store is writable | C Item 3.2; A Item 3.4 | `entries = tuple(bound.items())`, read once. `_Snapshot` is slotted and immutable, over a `MappingProxyType` of the seal records' bytes | `test_mapping_is_read_once` / `mapping-read-twice`; `test_snapshot_store_is_read_only` / `store-writable`; `test_snapshot_rechecks_canon` / `canon-recheck-gone` |
| F4 | Matching metadata admits impostors; a generator exhausts itself; II's installer and the check use different module references | C Item 3.3; A Item 3.1, 3.2 | `check_adapters` materialises the tuple and requires: the module object itself, loaded from the core's directory; `model_for` and `install` defined in it; its file read by the core's pin (`KNOWN_ADAPTERS[...]["file"/"sha256"]`). `check_modules` requires `adapter_ii.s5p_truths` to be the loaded `s5p_truths` | `Separate.test_impostor_adapter_refused` / `adapter-identity-unchecked`; `test_replaced_model_for_refused` / `adapter-functions-unchecked`; `test_generator_of_adapters_is_checked` / `adapters-not-materialised`; `test_adapter_enabled_twice_refused` / `adapter-twice-ok` (A Item 4); `Pins.test_adapter_file_pin_refused` / `adapter-file-unpinned`; `test_ii_s5p_truths_must_be_the_loaded_module` / `ii-module-mismatch-ok` |
| F5 | No HEAD check at scope entry or exit; exceptional exit skips C-CLEAN; teardown has no owner check | C Item 1 B4, Item 3.4; A Item 2.2, 3.4 | HEAD must be the seal records' commit at entry and unchanged at exit. Exit C-CLEAN and HEAD also run on an exception, chained to it. Exit from another thread restores, then refuses | `Undo.test_entry_head_must_be_open_bound_commit` / `entry-head-gone`; `test_exit_head_check` / `exit-head-gone`; `test_exit_clean_check_on_exception` / `exit-clean-skipped-on-exception`; `GuardFresh.test_exit_from_other_thread_refused` / `exit-thread-unchecked` |
| F6 | The patched truth_model falls back to the original for an unbound truth | A Item 3.3 | The patched `truth_model` refuses any unbound truth (`truth_model: … is not bound in this scope`) | `Binding.test_truth_model_refuses_unbound_truth` / `truth-model-fallback` |
| F7 | The AST module scanner skips other statements that change HYP/RATIO/TRUTHS; raw KeyError | C Item 2; A Item 2 | `_changes()` refuses, at module level, any statement other than a name's one plain assignment that rebinds, deletes, item- or attribute-assigns, declares global, or calls a method on one of the three (function bodies may read). It also refuses: a walrus inside an assignment; TRUTHS before RATIO; an undefined RATIO key; an unhashable key | `Regrade.test_refuses_*` (augmented, item, annotated, tuple target, delete, method call, global, walrus, order, second assignment, missing name, undefined key, unhashable key, bytes/Ellipsis/List/complex) and `test_function_bodies_may_read_and_call_methods`, each with its own mutant |
| F8 | ReadSet takes a mutable revision and inherits git's environment and replacement objects | C Item 2 | The commit must be 40-hex; git runs with `--no-replace-objects` and with `GIT_*` scrubbed (`readset.git`). `head`/`clean` refuse on a git failure | `GitHygiene.*` (a throwaway repo with `git replace`) / `commit-unchecked`, `git-env-inherited`, `replace-objects-honoured` |
| F9 | II's installed truth_weight is callable with a caller payload, from any thread, after exit | C Item 3.4 | If adapter II installed s5p's dispatch, the core wraps `s5n_pseudo.truth_weight`: live scope, owner thread, and only the scope's bound ratios | `AdapterII.test_truth_weight_refuses_unbound_ratio` / `tw-ratio-unchecked`, `tw-not-wrapped`; `GuardInner.test_other_thread` and `test_stale_session` / `tw-live-unchecked` |
| F10 | Incidental and masked kills; untested properties | C Item 4; A Item 1 B6, M1, Item 4 | (1) `refusal_of` lets any non-Refusal exception propagate as an ERROR, and every runner credits only FAIL. (2) Every flagged mutant was redesigned to break its property silently: `no-pin` (reads unpinned), `extra-scan` (widens the allowlist, then reads), `unbound-truth-served` (serves another truth's payload), `seal-unchecked` (accepts with a fresh record), `ast-ratio-key-default` (`.get`). The rest are asserted by message: `ast-subscript-any-name`, `ast-kwargs-unpack`, `ast-dict-unpacking`, `unknown-adapter-ok`. (3) `GuardFresh` re-raises a child ERROR as an ERROR. `test_nesting` records the inner outcome and asserts it after the outer teardown, so `no-lock` dies on its own assertion. `stale-allowed` targets an old Session on the owner thread during a newer scope. (4) `Boundary.test_survey_reads_only_manifest_paths` runs under Guard, with AGENTS.md allowlisted, so only its log comparison can catch `allowlist-extra-scan`. (5) The guards check git's repo, verb and revision/path, every `os.open`, `subprocess.Popen` and `os.system`, by realpath (adapters' `bypass-subprocess`, `parse-disk-not-verified`). (6) New tests and mutants: backslash and lone-dot in `denied()`; the manifest's header, nominal and short-pin rows; read_pinned returning the hashed buffer; `denied()` over the static allowlist; survey's unpinned-truth refusal; classify's final REJECTED; the s5e_candidate pin; the s5p_truths CODE_PIN; scope entry/exit reading nothing directly; all eight guarded calls in the thread and stale tests | the runners' receipts <!-- absence-ok: the reviewers' finding title, quoted; a list of tests added, not a claim that a result does not exist --> |
| F11 | The adapter mutant receipt was at 171be957, not the harness's head | C Item 4; A Item 1, 4, 5 | All six v2.2 receipts (tests and mutants for readset, A0-L, adapters) record one head | `*/receipts/*-v2.2.txt` |

## Out of scope (README limits, under the director's threat model)

| # | finding | from | disposition |
|---|---|---|---|
| O1 | Pre-entry aliases; direct low-level dispatcher calls; cached modules from other bytes; `object.__setattr__` | C Item 3.4; A Item 3.4 | Out of scope (in-process adversary). The installed truth_weight is nonetheless wrapped (F9), and seal-record comparison (F2) is kept |
| O2 | Git replacement objects, grafts, alternates | C Item 2 | Replacement objects and `GIT_*` closed by F8. On-disk `.git` tampering is out of scope |
| O3 | The driver delegates flux, model and detector loads outside ReadSet | C Item 2 | Out of scope: the driver's own pinned inputs, for A3's binding |
| O4 | The fine npz is hashed then reopened, outside ReadSet | C Item 1 B5, Item 2; A Item 2.3 | Deferred to A0-N (M4), unchanged |
| O5 | Loader- or cache-driven reads, read/write `os.open`, interpreter-path aliases in the guards | C Item 4 | Partial fix: every `os.open` is a hit; paths by realpath. Loader reads are out of scope |
| O6 | Transitive imports unchecked (s5e_candidate, s5c_*, readset…) | A Item 2.2; C Item 2 | Partial fix: readset's path is checked, and every loaded module with a file in the repository must be tracked (`readset.tracked`). With clean+HEAD this ties them to the commit |

## Minor notes taken

- A Item 2 (hygiene): a commit starting with `-` is refused (F8).
- A Item 1 B3: ReadSet's `allow` is a public attribute. It is not in scope: the allowlist widens only through
  `load_manifest`, and `Reads.test_open_bound_read_set_is_exact` checks the read set.

## Not mutated (stated)

- `_regrade_values`'s "every definition present" refusal: removing it leaves a KeyError, which still fails closed. No
  silent mutant exists. The behaviour is tested (`test_evaluator_needs_every_definition`).
- The npz digest check (in the pinned `s5p_truths`; A0-N).
- A0-L's `outside-via-readset` mutant was retired. Its only possible kill was readset's own refusal, which
  `mutants_readset.py` mutates and kills (`outside-check-gone`, `outside-allows-tilde`). `outside-direct-ibucov-data`
  still covers the direct route.
