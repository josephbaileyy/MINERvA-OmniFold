# FDBIAS Amendment A: the ratio manifest and the read layer (2026-12-02; shared by A0-L v2.2 and the adapter package v2.2)

**By** limitation-resolver, under the director's GO of 2026-12-02 (the fix for the tree-wide hash scan; see
`../a0l/run/ERRATUM.md`).

| file | sha256 | what it is |
|---|---|---|
| `ratio_manifest.tsv` | `c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29` | The 10 build truths' ratio files: truth, path, sha256. nominal has none ("-"). closure_nuwro is absent, because its ratio is not committed (A0-N reads it). |
| `make_ratio_manifest.py` | `cc6e80dd6e9d9c60ae43f63a30432efd03055fdb84d92a2e74ffd8cfe1376fce` | Writes the manifest from record b5d82620's `committed_paths`. It reads only those paths, with `git show b00fac6e:`, and requires each sha256 to equal the record's pin. All 9 paths are unchanged since b00fac6e (`git diff --quiet`, rc 0). |
| `readset.py` | `6586e7c85dda6cd8e1eabc8e2e7b9c2eaf7dc0595781913c9944e7a26bd4f27d` | The read layer. Every read is `git show <fixed commit>:<path>` from a full 40-hex commit, with `--no-replace-objects` and every `GIT_*` variable scrubbed (v2.2, F8); `head`, `clean` and `tracked` use the same call. The allowlist is primary: any path not in it is refused before git runs. The denylist is secondary: absolute paths, `~`, `..`, noncanonical spellings (`./`, `//`, a trailing `/`, `.` components), and the director's 10 prefixes of 2026-12-02. A refused read never invokes git. Every read is logged. |
| `test_readset.py` | `89b7e352db8693f3f2aed553c4707d875b1a6c3e0786a5c552639d40aa300a6e` | 17 tests (`receipts/tests-v2.2.txt`). New in v2.2: the 40-hex commit, inherited `GIT_*` variables, `git replace` in a throwaway repository, backslash and lone-dot spellings, and read_pinned returning the buffer it hashed. Deny and outside cases read against git's empty tree, so a broken check still reads no bytes. Also tested: no git call before any refusal, and reads coming from the given commit (b00fac6e's a0l.py is v1's 7f7e1c48, not HEAD's). |
| `mutants_readset.py` | `7a9bef9047e0f5e0552dcd27e10f954af63597cdfc360c5fca8a181eb2e53565` | 31 mutants, each killed by an assertion failure of its named target test (`receipts/mutants-v2.2.txt`): one per denylist family (its prefix deleted), plus outside-repo, allowlist, pin, log, manifest, canonical spelling, git-before-check and fixed commit; v2.2 adds backslash, lone dot, commit check, inherited git environment, replacement objects, a second read in read_pinned, and the manifest's header, nominal and short-pin rows. |

**The denylist's source.** The director's message to limitation-resolver of 2026-12-02. The last two repo prefixes are
a conservative superset for this test only, and they do not change tune-generator's ban. To be re-pinned to the
director's tracked ban record when it lands.

The v2 receipts (`receipts/tests.txt`, `receipts/mutants.txt`) stay unchanged, SUPERSEDED-BY the v2.2 receipts.
