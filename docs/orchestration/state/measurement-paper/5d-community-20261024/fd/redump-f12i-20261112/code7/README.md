# RDX code7: the stand-in ROOT in `test_rdx.py` (receipt)

**By** session tier3-design, for the director's ticket of 2026-11-30 (found by ibu-chi).

**The defect.** `test_rdx.py` installed a stand-in `ROOT` module whenever `ROOT` was not already in
`sys.modules`, even when real PyROOT was importable. In the same pytest process, `nd-unfolding/tests/test_fd_rpd.py`'s
`RootPaths` tests then got stand-in values and failed: `test_loop_pots_reads_the_loops_parameters`, both
`test_run_flux_*`, and `test_write_and_read_flux_round_trip`. Alone, they pass. With PyROOT 6.36.000, running both
modules in one process on `origin/main` gave "4 failed, 159 passed".

**The fix.** `ensure_root()` keeps an already-loaded `ROOT`, uses the real module when `import ROOT` succeeds, and
installs the stand-in (marked `RDX_STAND_IN`) only on `ImportError`. No RDX source other than the test file and its
mutation harness changes.

| file | sha256 |
|---|---|
| `nd-unfolding/rdx/test_rdx.py` | `1bae8723034543354b0efc6c566be5b57a8b091491e930afa716615cbc7429af` |
| `nd-unfolding/rdx/rdx_mutation.py` | `005fc1771bd5236fc7cddc94ea62f6330d41174e2350699ac5a0ea9a56ce6521` |

## Evidence

- `tests_pyroot_combined.txt`: both modules in one process under PyROOT, 166 passed and 1 skipped (the earlier
  failures pass).
- `tests.txt`: `test_rdx.py` without PyROOT, 42 tests, OK (1 skipped: the PyROOT-only check).
- `mutation.txt`: 54 of 54 killed, each by its named test. `EXPECTED_TESTS` is now 42. There are three new mutants:
  - the stand-in installed even when ROOT imports;
  - a loaded ROOT imported again;
  - the stand-in unmarked.

  Dropping the stand-in's registration breaks the module's own import without PyROOT, so no single test names it.
  It surfaced as a module error in a first run, which is why that mutant was replaced by "the stand-in unmarked".
  The same run showed `assertTrue(got.RDX_STAND_IN)` passing on any `_Any` (an `_Any` is truthy). The check is
  now `assertIs(..., True)`.
