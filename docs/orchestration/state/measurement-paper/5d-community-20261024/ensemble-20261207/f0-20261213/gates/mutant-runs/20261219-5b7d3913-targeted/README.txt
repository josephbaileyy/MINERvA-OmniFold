Targeted pre-verdict gate mutants at 5b7d3913eb9b47c48f402ba6c7346903512c35c8 (F0 pre-verdict rev 2).

- Runner: gates/mutants_f0_preverdict.py, sha256 5a04b54a226abfd879d3face2b28bbe7be0b63a03594f602a5b1966088290764.
- Where: FLEET slot 1 (ops GO), from a clean detached tree at that head (porcelain 0 before and after; removed after).
  nice 19, BLAS threads 1.
- (a) baseline-only-5b7d3913.txt (sha256 6f0ecac9cc03e80e78fc8e001604e263219c1d41dd5bcb4f5b3128aec454cd76): --only __baseline_only__, started 2026-12-19T05:35:54Z. Result: BASELINE rc=0 OK.
- (b) targeted-5b7d3913.txt (sha256 9a8f1362b4ac6afd7aecc94224254ec00e6be3fb4abb6452080d143b20fcd245): --only with 12 names. python pid 233416, started 2026-12-19T05:37:06Z, ended by 05:45:49Z
  (the waiter's kill -0). Result: BASELINE rc=0 OK; killed=12/12, survivors -.
- The 12 mutants:
  - the 9 survivors of the full run f0-rev2-mut-2 at 37fd34e5 (76/85, ../20261219-37fd34e5-vm/): V3 V10 V12 V37 V38
    V42 V44 V73 V74. Each is killed by the test added at 5b7d3913.
  - V84, V86 and V87, the gate lines changed after 37fd34e5: GATE-RESULT code= and the product-stem refusal.
- Gate mutants are now covered as follows: 76 killed at 37fd34e5, plus these 12 at 5b7d3913, covering all 87 (V1-V87).
  The 76 were not rerun at 5b7d3913. Between the heads, no test was removed; tests were added and test_a_file_path_outside_the_grammar was reshaped. Every mutant anchor
  still resolves at 5b7d3913 (87/87).
