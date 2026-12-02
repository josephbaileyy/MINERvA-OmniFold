# FDBIAS Amendment A: the ratio manifest and the read layer (2026-12-02; shared by A0-L v2 and the adapter package v2)

**By** limitation-resolver, under the director's GO of 2026-12-02 (the fix for the tree-wide hash scan; see
`../a0l/run/ERRATUM.md`).

| file | sha256 | what it is |
|---|---|---|
| `ratio_manifest.tsv` | `c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29` | The 10 build truths' ratio files: truth, path, sha256. nominal has none ("-"). closure_nuwro is absent, because its ratio is not committed (A0-N reads it). |
| `make_ratio_manifest.py` | `cc6e80dd6e9d9c60ae43f63a30432efd03055fdb84d92a2e74ffd8cfe1376fce` | Writes the manifest from record b5d82620's `committed_paths`. It reads only those paths, with `git show b00fac6e:`, and requires each sha256 to equal the record's pin. All 9 paths are unchanged since b00fac6e (`git diff --quiet`, rc 0). |
| `readset.py` | `c82a173a5f5a5b8fd24d445a2cba9c540eed3a840932032fddf7c0017fdac5e2` | The read layer. Every read is `git show <fixed commit>:<path>`. The allowlist is primary: any path not in it is refused before git runs. The denylist is secondary: absolute paths, `~`, `..`, and the director's 10 prefixes of 2026-12-02. Every read is logged. |
| `test_readset.py` | `7207cb35f1c0c3bd6ac98b616db2139b7024cfa908b2cdbf2df6d70aa1915277` | 10 tests (`receipts/tests.txt`). Deny and outside cases read against git's empty tree, so a broken check still reads no bytes. |
| `mutants_readset.py` | `1cf15b57d0389bd64b49a32a1d61a27bd5ccf0cd33a4436d0b11e0944321e7a1` | 19 mutants, each killed by its named target test (`receipts/mutants.txt`): one per denylist family (its prefix deleted), plus outside-repo, allowlist, pin, log and manifest. |

**The denylist's source.** The director's message to limitation-resolver of 2026-12-02. The last two repo prefixes are
a conservative superset for this test only, and they do not change tune-generator's ban. To be re-pinned to the
director's tracked ban record when it lands.
