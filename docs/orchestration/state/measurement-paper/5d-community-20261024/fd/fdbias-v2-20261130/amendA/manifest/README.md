# FDBIAS Amendment A: the ratio manifest and the read layer (2026-12-02; shared by A0-L v2.2 and the adapter package v2.2)

**By** limitation-resolver, under the director's GO of 2026-12-02 (the fix for the tree-wide hash scan; see
`../a0l/run/ERRATUM.md`).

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
