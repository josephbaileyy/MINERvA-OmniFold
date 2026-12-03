# Round 4, the last pass (G1b–G8b): closure table for the director's read (2026-12-03)

**By** limitation-resolver. Both closure checks of the final delta (3aa67373) said NOT CLOSED:
- codex-school `5e87367f…` on G1, G2, G4, G5 and G8;
- agy `52f088f4…` on G1 and G5, plus the extra-scan and scan-store/method attributions.

The director ruled G1b–G8b IN, as the last pass. There is no second reader check: the director binds on their own read
of the delta, plus the receipts.

Each item below gives its file and line at the final head, and the test or mutant that kills its removal. Every mutant
is credited only for an assertion FAILURE of its named target, and every one was killed in the trial at `cf19de04`
(readset 42/42, A0-L 83/83, adapters 92/92). The final receipts are `*/receipts/*-v2.2-closure.txt`, all at one head.

| item | raised by | fix (file:line at the final head) | test / mutant |
|---|---|---|---|
| G1b: `__main__` exemption ignores the operator | C, A | `a0l/a0l.py:181`, exactly one `==` | `Regrade.test_refuses_a_store_under_not_main` / `scan-main-any-op` |
| G1b: decorators, defaults and annotations exempted with the function body | C, A | `a0l/a0l.py:169`, only `body` is deferred; `:166`, decorator allowlist `{"staticmethod"}` (`:134`) | `test_refuses_a_read_in_a_default` / `scan-def-header-deferred`; `test_refuses_a_decorator` / `scan-decorator-ok`; `test_class_staticmethod_is_allowed` / `scan-decorator-allowlist-empty` |
| G1b: unlisted statements; `g = f; g()`, lambdas, nested defs | A | `a0l/a0l.py:178`, statement allowlist (`:133`); `:163`, bare-name call allowlist (`:132`), which replaces the local-def and forbidden lists | `test_refuses_a_for_at_module_level`, `test_refuses_a_module_level_augmented_assignment` / `scan-statement-allowlist-gone`; `test_refuses_calling_a_local_function_at_module_level`, `test_refuses_calling_a_lambda_at_module_level` / `scan-call-allowlist-gone`; `test_refuses_globals_at_module_level` / `scan-call-allowlist-widened` |
| G2b: glob or magic pathspecs; a one-shot iterator leaves status repository-wide | C | `manifest/readset.py:173`, glob or magic refused; `:185`, materialised once | `Clean.test_clean_refuses_glob_and_magic_pathspecs` / `clean-glob-ok`; `test_clean_checks_what_git_receives` / `clean-iterator-consumed` |
| G4b: a dirty tracked module outside nd-unfolding/amendA | C | `adapters/fdbias_core.py:268-272`, `clean_pathspecs()` adds every loaded repository module file outside the two directories, used by every C-CLEAN | `Pins.test_clean_covers_loaded_modules_outside_the_dirs` / `clean-pathspecs-dirs-only` |
| G4b: any mapping with `commit` passes the no-ratio check | C | `adapters/fdbias_core.py:463`, `isinstance(bound, BoundSet)` | `Pins.test_no_ratio_scope_needs_a_real_boundset` / `boundset-lookalike-ok` |
| G5b: pre-installed s5p dispatch allowed in non-II scopes | C, A | `adapters/fdbias_core.py:469`, refused for ANY scope | `GuardFresh.test_preinstalled_s5p_refused_fresh` (II, I and native scopes) / `preinstalled-gated-on-ii`, `preinstalled-s5p-ok` |
| G5b: real-ρ path compared as raw strings | C | `adapters/fdbias_core.py:452`, `os.path.normpath` | `AdapterII.test_synthetic_fine_naming_real_rho_by_another_spelling_refused` / `real-rho-raw-path` |
| G8b: `extra-scan` crashed on read-only `allow` | C, A | `adapters/mutants_adapters.py`, `extra-scan` widens through `object.__setattr__` and then reads | `Reads.test_open_bound_read_set_is_exact` (the read-set comparison) |
| G8b: scan-store-ok/scan-method-ok were message kills | C, A | `a0l/mutants_a0l.py`: both disable their rule outright and target function-body fixtures, where only that rule applies | `test_refuses_a_nested_store_in_a_function`, `test_refuses_a_method_call_in_a_function` |
| G8b: CODE_PINS mutant reached the identity refusal | C | `adapters/test_adapters.py:566`, the real adapter_i module with widened CODE_PINS | `Separate.test_widened_adapter_pins_refused` / `known-adapter-pins-unchecked` |
| G8b: `payload-shared` decided by an earlier test's cache | C | `adapters/test_adapters.py:1046`, moved into GuardInner; `:1140`, runs in a fresh process | `GuardFresh.test_two_reads_are_independent_fresh` / `payload-shared` |

Consequential change: the statement allowlist now refuses a top-level AugAssign, AnnAssign or Delete before the store
rule can. Those store-rule tests therefore use function-body fixtures (`test_refuses_augmented_assignment`,
`test_refuses_annotated_rebinding`, `test_refuses_delete`). `scan-annotated-ok` and `scan-tuple-target-ok` skip their
node kinds in the walk.

## The measured fd_f0_regrade lists (G1b's allowlists)

The file `nd-unfolding/fd_f0_regrade.py`, sha256 `0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2`
(its pin), was measured with `python3 -I measure-regrade-calls.py nd-unfolding/fd_f0_regrade.py`. The script follows
below. Module level means everything except a function's or lambda's body, with the `if __name__ == "__main__":` block
skipped. The output, verbatim:

```
bare-name calls: {'Path': [62], 'dict': [122, 124, 126, 128, 130, 132, 134, 135, 136, 138, 140, 141, 142, 143, 144, 145, 146, 147], 'range': [153], 'str': [63, 64], 'tuple': [153]}
decorators: {'staticmethod': [271, 276]}
statement forms: ['Assign', 'ClassDef', 'Expr', 'FunctionDef', 'If', 'Import', 'ImportFrom']
```

These are exactly `module_calls`, `module_decorators` and `module_statements` (`a0l/a0l.py:132-134`).

```python
"""Measure fd_f0_regrade.py's module-level bare-name calls, decorators and statement forms (the G1b allowlists).
Module level = everything except a function's or lambda's body; the `if __name__ == "__main__":` block is skipped."""
import ast, sys
src = open(sys.argv[1]).read()
tree = ast.parse(src)
calls, decorators = {}, {}
def walk(n, deferred):
    if not deferred:
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            calls.setdefault(n.func.id, []).append(n.lineno)
        for d in getattr(n, "decorator_list", ()):
            decorators.setdefault(ast.unparse(d), []).append(d.lineno)
    for field, value in ast.iter_fields(n):
        d2 = deferred or (field == "body" and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))
        for c in (value if isinstance(value, list) else [value]):
            if isinstance(c, ast.AST):
                walk(c, d2)
for s in tree.body:
    if isinstance(s, ast.If) and isinstance(s.test, ast.Compare) and getattr(s.test.left, "id", "") == "__name__" \
            and len(s.test.ops) == 1 and isinstance(s.test.ops[0], ast.Eq):
        continue
    walk(s, False)
print("bare-name calls:", {k: v for k, v in sorted(calls.items())})
print("decorators:", {k: v for k, v in sorted(decorators.items())})
print("statement forms:", sorted({type(s).__name__ for s in tree.body}))
```
