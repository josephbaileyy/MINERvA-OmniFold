# seedcheck-20261130: receipts for the test-only change to test_ll5d's seed-collision check

The change is in `nd-unfolding/tests/test_ll5d.py`, in `Seeds.test_no_other_tracked_file_uses_the_seed_range` and its
positive-control test:
- `PRODUCT_NAME_PATTERN` exempts a seed-range token only inside an LL5D product name (`ll5d_*_<seed>.npz`) on the same
  line, matched one for one.
- `REVIEWED_SEED_RANGE_HITS` lists 10 exact `path:line:token` hits, each with its reason. The regrade's 4 are asserted
  equal to `ll5d.NULL_SEED`.

cov2d ruled it a **test-only change outside the binding** (2026-11-30, via the director).

**The binding is unchanged.** LL5D-BINDING-2 (addendum A1a.2) binds `tests/test_ll5d.py` at sha256 `6fa5510e…` as merged
at M_A1a.2 = `639ef907`. That stays the bound file. Main's file now differs from it (`abb00a08…` at the receipts'
commit). No code checks the bound digest: `git grep 6fa5510e` finds it only in LL5D records.

cov2d's conditions, met by these receipts. All were made by `mk-seedcheck-receipts.sh` from a clean detached checkout of
`24a313c1` (porcelain 0 before and after), python 3.12.2, numpy 1.26.4, one thread:

| receipt | result |
|---|---|
| `test_ll5d-numpy126-seed0.txt` (PYTHONHASHSEED=0) | Ran 82 tests, OK |
| `test_ll5d-numpy126-seed17.txt` (PYTHONHASHSEED=17) | Ran 82 tests, OK |
| `test_ll5d_b-numpy126-seed0.txt` | Ran 29 tests, OK |
| `ll5d_a1a_mutation.txt` | UNMUTATED PASS tests=82 expected=82; ALL-KILLED, 58 of 58 |

Each receipt's header carries the sha256 of `ll5d.py`, `ll5d_b.py`, `fd_1b_c2.py`, both test files and the mutation
script. `ll5d.py` is still the bound `2b0224c6…`.
