# setA validation reader: 18 named mutants at a5b15923 (2026-12-22, ibu-chi)

**16 KILLED, 2 SURVIVED.** Neither survivor is a fault in setA's reader. In each half all 3 controls survived, as they
should, the skip gate was OK and the baselines had 0 failures. Each half ended rc 1, because of its survivor.

- Run: `tests/mutants_arrays_a.py` at `a5b159236b47fa16a5600fd3a43348148a054431`, two processes of 9, ended
  2026-12-22T07:14:51Z. Full output: `half-a-out.txt`, `half-b-out.txt`.
- At main `6ab62fbf`, the mutated file `make_arrays_a_tables.py` (sha256 `4049325d...`) and `check_packing_arrays_a.py`
  (`8c7b3abc...`) are byte-identical to that commit's. Line numbers below are for both.

| mutant | result |
|---|---|
| `SA139-gen-attempt-only-any` | KILLED |
| `SA139-gen-attempt-node-any` | KILLED |
| `SA139-gen-bitwise-listed-any` | KILLED |
| `XR2521-D1-files-any` | KILLED |
| `XR2521-D1-hex-any` | SURVIVED |
| `XR2521-D2-manifest-any` | KILLED |
| `XR2521-D4-attempts-crash` | KILLED |
| `XR2521-D6-deploy-is-commit` | KILLED |
| `XR2521-D8-job-main-only` | KILLED |
| `SA139-gen-attempt-checks-any-r2` | KILLED |
| `SA139-gen-bitwise-empty-ok` | KILLED |
| `KI155-chain-refusal-swallowed` | KILLED |
| `XR2521-D1-product-any` | KILLED |
| `XR2521-D1-product-extra-ok` | KILLED |
| `XR2521-D3-node-any` | KILLED |
| `XR2521-D5-py-spelling` | KILLED |
| `XR2521-D6-seeds139-deploy-is-commit` | SURVIVED |
| `XR2521-D7-rehash-stage1-only` | KILLED |

## Survivor 1, `XR2521-D1-hex-any`: equivalent

It removes `isinstance(v[0], str) and HEX64_RE.fullmatch(v[0])` from setA_validation's check of the digests C-REPEAT
compared (`make_arrays_a_tables.py:1453-1455`). What is left forces the same thing:

1. `:1452-1453` the compared files must be exactly the member's column and union files.
2. `:1455` `listed.get(r) == v[0]`: each digest must equal that file's entry in the member's SHA256SUMS (and `v[0] == v[1]`).
3. `check_packing_arrays_a.py:782` (`member_chain`, called at `make_arrays_a_tables.py:1444`): SHA256SUMS must list exactly
   the four files a PASS writes, both of these among them, so `listed.get(r)` is never None.
4. `check_packing_arrays_a.py:609` (`parse_sums`): every listed digest must be 64 hex digits.

So a value the removed check would refuse can't equal a listed digest. It is now in `EXPECTED_SURVIVORS` with this reason.

## Survivor 2, `XR2521-D6-seeds139-deploy-is-commit`: a gap in the seeds tests

It makes **seeds139_validation** read the wrapper's digests at the build's commit instead of the deploy's. The code is
right; the tests put both at one commit, so they could not tell. setA's own version, `XR2521-D6-deploy-is-commit`, was KILLED.

The new test, `tests/test_seeds139.py` `Builder.test_the_deploys_wrapper_must_be_this_commits_with_the_fix`, puts the
deploy at another commit. Direct check, at main `6ab62fbf` plus this test (NOT the mutant runner):

| `make_arrays_a_tables.py` | result | output |
|---|---|---|
| as committed, `4049325d...` | OK, rc 0 | `d6-direct-clean.txt` |
| the mutant planted, `5421e934...` (the digest half b recorded for it) | FAILED, all 4 cases, rc 1 | `d6-direct-mutant.txt` |

The file was then restored to `4049325d...`. The runner's own pass over both survivors follows in ops' next free slot.
