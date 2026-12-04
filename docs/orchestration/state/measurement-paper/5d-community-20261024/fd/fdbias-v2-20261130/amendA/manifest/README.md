# FDBIAS Amendment A: the ratio manifest and the read layer (2026-12-02; shared by A0-L v2.2 and the adapter package v2.2)

**By** limitation-resolver, under the director's GO of 2026-12-02 (the fix for the tree-wide hash scan; see
`../a0l/run/ERRATUM.md`).

## v2.3: closure_nuwro added (DRAFT, NOT BOUND; package v2.3 step 2)

Under the director's rulings of 2026-12-04 on the closure_nuwro dispatch. The manifest gains an 11th row, closure_nuwro
at `../ratios/L-5D-PV/nuwro.json` (step 1, commit `218146cf`). The ten v2 rows are byte-identical. The director binds
v2.3 as one package with adapter (iii) and A0-L v2.3, which also re-pin `MANIFEST_SHA256` in `../a0l/a0l.py` and
`../adapters/fdbias_core.py`.

| file | sha256 | what changed |
|---|---|---|
| `ratio_manifest.tsv` | `33cf9d5fda1bee1dd44ca5621c66120710b9cbb205339e82bf50623e71a3af9b` | 11 rows; closure_nuwro last. |
| `make_ratio_manifest.py` | `57c6fe8c787f3dce52d0f870911a486750528603961e68641d2b2fbef5194d14` | Adds `closure_row()`. The placed file is read at `218146cf`, and its sha256 must equal three records read at the same commit, each giving exactly one pin: fd_f0_regrade's RATIO line, prep-SHA256SUMS's `./ratios/L-5D-PV/nuwro.json` line, and the fetch record's `nuwro.json` line. fd_f0_regrade.py and prep-SHA256SUMS must be A0-L's pinned bytes. The b5d82620 record's closure pin must equal it too. `--check` compares instead of writing. |
| `test_make_ratio_manifest.py` | `10f07deec094f6acc030e7d917adbf164578f03bfe60a1f3a97b272bb5531d9b` | New, 14 tests: the row on the placed commit; one refusal per source (changed, duplicated, missing, inexact name, unpinned bytes); the record's pin; 11 rows with closure last; the written text equals the committed manifest. Each tampers with one source's real git bytes. |
| `mutants_make_ratio_manifest.py` | `abdee3ee5c60af6d934e0e6453a3d3e0c6b2815091e01502232de6b53fad6285` | New, 11 mutants, each killed only by an assertion failure of its named test, after a baseline (the unmutated copy, run the same way) passes all 14 tests. The copy sits outside the repository and is given `MANIFEST_GEN_REPO`. |
| `test_readset.py` | `26b6f5f05e886c27be11af996b2fa13a341e2f6b3d4f6585472614061aaf81d2` | `MANIFEST_SHA256` re-pinned; the manifest test expects closure_nuwro's row and 1 + 10 allowed paths. |
| `mutants_readset.py` | `373ebf7911f37d825ac7441b619a22b3f2f8dd960e26e8e94b48cbb67195544b` | A baseline first, and the INVALID rule (below); the 42 mutants are unchanged. |
| `test_mutant_runners.py` | `b24c6822be0c51ee5d0328765fb4390bc4f13ef28713af62848123e3a584715f` | New, 4 tests of both runners' verdicts, with no test suite run. |
| `readset.py` | unchanged (`0f80af67…`) | |

**Runner rule (the director, 2026-12-04).** An infrastructure error is never a verdict: a mutant is INVALID, and the campaign stops (exit 3), on an errno-bearing OSError or a full disk in its run's output, a run that did not run exactly the baseline's tests, or an OSError while preparing or running it. The receipts below predate this rule and the step-3 runner changes; they are rerun at the package's final head.

**v2.3 receipts** (`receipts/`), all at head `96711a5c`, tree clean at the end (2026-12-04T05:11:12Z):
- `tests-gen-v2.3.txt`: 14 tests, OK, RC=0.
- `mutants-gen-v2.3.txt`: baseline 14 tests all OK; MUTANTS 11; not killed by their target: 0; anchor errors: 0; RC=0.
- `tests-v2.3.txt`: 26 tests, OK, RC=0.
- `mutants-v2.3.txt`: MUTANTS 42; not killed by their target: 0; anchor errors: 0; RC=0.
- `mutants-gen-v2.3-2afe22aa-NO-BASELINE-ALL-ERRORED.txt`: the first generator mutant run, kept as the record. It
  credited nothing: every test errored in the copy outside the repository, which led to step 2b.

**Expected red until the rest of package v2.3 lands.** The A0-L and adapter suites pin the v2.2 manifest
(`c44a1d75…` at `a0l.py:45`, `fdbias_core.py:81`), so they refuse the v2.3 manifest at this head. Their closure_nuwro
expectations (`test_a0l.py:42` UNKNOWN-NOT-COMMITTED; `test_adapters.py:618`; `test_fdbias_truths.py:190`) change with
A0-L v2.3's ADAPTER-III class and adapter (iii). No PR opens until the package is complete.

## v2.2

| file | sha256 | what it is |
|---|---|---|
| `ratio_manifest.tsv` | `c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29` | The 10 build truths' ratio files: truth, path, sha256. nominal has none ("-"). closure_nuwro is absent, because its ratio is not committed (A0-N reads it). |
| `make_ratio_manifest.py` | `cc6e80dd6e9d9c60ae43f63a30432efd03055fdb84d92a2e74ffd8cfe1376fce` | Writes the manifest from record b5d82620's `committed_paths`. It reads only those paths, with `git show b00fac6e:`, and requires each sha256 to equal the record's pin. All 9 paths are unchanged since b00fac6e (`git diff --quiet`, rc 0). |
| `readset.py` | `0f80af67c14f222d253058ac0688609a05fe783a420e1a0b15333291cd50dedd` | The read layer. Every read is `git show <fixed commit>:<path>` from a full 40-hex commit, with `--no-replace-objects` and every `GIT_*` variable scrubbed (v2.2, F8); `head`, `clean` and `tracked` use the same call. Round 4: the commit must be a commit object (`cat-file -t`), `commit` and `allow` are read-only (G3), and `clean(repo, pathspecs)` runs a pathspec-limited `git status`, refusing a pathspec that is or holds a denylisted prefix (G2); the pathspecs are materialised once and glob or magic pathspecs are refused (G2b). The allowlist is primary: any path not in it is refused before git runs. The denylist is secondary: absolute paths, `~`, `..`, noncanonical spellings (`./`, `//`, a trailing `/`, `.` components), and the director's 10 prefixes of 2026-12-02. A refused read never invokes git. Every read is logged. |
| `test_readset.py` | `037b6cdb5d997f455b9260f56dc0d5f08922bca906ebfea75a1791187b49bac7` | 26 tests (`receipts/tests-v2.2-closure.txt`). New in v2.2: the 40-hex commit, inherited `GIT_*` variables, `git replace` in a throwaway repository, backslash and lone-dot spellings, and read_pinned returning the buffer it hashed. Deny and outside cases read against an empty commit in a throwaway repository, so a broken check still reads no bytes. Round 4 adds the commit-object check, read-only attributes, the pathspec-limited C-CLEAN and its pathspec refusals, and every git-failure refusal. Also tested: no git call before any refusal, and reads coming from the given commit (b00fac6e's a0l.py is v1's 7f7e1c48, not HEAD's). |
| `mutants_readset.py` | `f52647bfbf778a00f3d3aa27615d74a7b6ced0b7ce91c58446e0595564a4a9c9` | 42 mutants, each killed by an assertion failure of its named target test (`receipts/mutants-v2.2-closure.txt`): one per denylist family (its prefix deleted), plus outside-repo, allowlist, pin, log, manifest, canonical spelling, git-before-check and fixed commit; v2.2 adds backslash, lone dot, commit check, inherited git environment, replacement objects, a second read in read_pinned, and the manifest's header, nominal and short-pin rows; round 4 adds the commit type, read-only attributes, the C-CLEAN pathspecs (scoped, refused, non-empty), and the git-failure and missing-in-commit refusals. |

**The denylist's source.** The director's message to limitation-resolver of 2026-12-02. The last two repo prefixes are
a conservative superset for this test only, and they do not change tune-generator's ban. To be re-pinned to the
director's tracked ban record when it lands.

The v2 receipts (`receipts/tests.txt`, `receipts/mutants.txt`) and the v2.2 receipts (round 4's inputs) stay unchanged,
SUPERSEDED-BY the closure receipts (`receipts/*-v2.2-closure.txt`; the `*-v2.2-final.txt` set is kept as the closure
checks' input).
