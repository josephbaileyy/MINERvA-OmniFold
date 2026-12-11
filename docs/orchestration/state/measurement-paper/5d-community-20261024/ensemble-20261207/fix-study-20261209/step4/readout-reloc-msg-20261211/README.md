# fs4-readout: the relocation-message fix (2026-12-11)

A follow-up of #2016. When an opened file has no pinned digest, `nd-unfolding/fs4_readout.py` (`opened_problems`)
now says it is "not a relocation.json or ratio-relocation.json entry". It used to name only relocation.json, but
the staged map takes digests from both files: `staged_map` reads relocation.json with pins.json, and `add_ratios`
reads ratio-relocation.json. The test that pins the message (`test_a_file_opened_outside_the_map_fails`) is updated.
No logic changed.

Receipts in `receipts-41b837ac/`, each from a clean clone at 41b837ac by `receipts.sh`:
- `tests_readout.txt`: `test_fs4_readout.py`, 121 tests OK.
- `mutation_readout.txt`: change-only, as the SLOT GO set it. The director dropped the full 270-mutant campaign for
  a one-line message fix, and it is re-run only if a later change touches the readout's logic. The record has:
  - the runner's unmutated baseline: 121 OK;
  - the 8 mutants of `opened_problems`, the function that holds the touched line: 8/8 killed;
  - the touched line reverted to the old message in the throwaway clone: the test that pins the message fails.

The t0-fix receipts (`../t0-fix/receipts-*`) record the files at their own heads and are unchanged.
