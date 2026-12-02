# FDBIAS Amendment A: the ratio manifest and the read layer (2026-12-02; shared by A0-L v2 and the adapter package v2)

**By** limitation-resolver, under the director's GO of 2026-12-02 (the fix for the tree-wide hash scan; see
`../a0l/run/ERRATUM.md`).

| file | sha256 | what it is |
|---|---|---|
| `ratio_manifest.tsv` | `c44a1d7544c0368dedbce48e031b10c3f201c0d3e88462680aaed5a6ef0b4f29` | The 10 build truths' ratio files: truth, path, sha256. nominal has none ("-"). closure_nuwro is absent, because its ratio is not committed (A0-N reads it). |
| `make_ratio_manifest.py` | `cc6e80dd6e9d9c60ae43f63a30432efd03055fdb84d92a2e74ffd8cfe1376fce` | Writes the manifest from record b5d82620's `committed_paths`. It reads only those paths, with `git show b00fac6e:`, and requires each sha256 to equal the record's pin. All 9 paths are unchanged since b00fac6e (`git diff --quiet`, rc 0). |
| `readset.py` | `7312bf5e5465e70262583eeda9d300c00937fb2e4c4c102669ccf8b5a6458a59` | The read layer. Every read is `git show <fixed commit>:<path>`. The allowlist is primary: any path not in it is refused before git runs. The denylist is secondary: absolute paths, `~`, `..`, noncanonical spellings (`./`, `//`, a trailing `/`, `.` components), and the director's 10 prefixes of 2026-12-02. A refused read never invokes git. Every read is logged. |
| `test_readset.py` | `6a16283ad1892ce1d35405b6f15716556832b6f8f63ccf711534097d0a19d4fd` | 13 tests (`receipts/tests.txt`). Deny and outside cases read against git's empty tree, so a broken check still reads no bytes. Also tested: no git call before any refusal, and reads coming from the given commit (b00fac6e's a0l.py is v1's 7f7e1c48, not HEAD's). |
| `mutants_readset.py` | `4cfaf8a98bb6b992359750648341ec017db86ee21da077fe8de80378ca28d7d0` | 22 mutants, each killed by an assertion failure of its named target test (`receipts/mutants.txt`): one per denylist family (its prefix deleted), plus outside-repo, allowlist, pin, log, manifest, canonical spelling, git-before-check and fixed commit. |

**The denylist's source.** The director's message to limitation-resolver of 2026-12-02. The last two repo prefixes are
a conservative superset for this test only, and they do not change tune-generator's ban. To be re-pinned to the
director's tracked ban record when it lands.
