# test_z_precursor stale-pin fix (2026-12-15)

Owner: power-predicate. A test-only change to `nd-unfolding/tests/test_z_precursor.py`. No producer, launcher or
bound file changed.

## Classification (sent to the director; accepted)

At main 13579c78 the file ran 123 tests with failures=17. There were three stale expectations, no environment cause
and no real defect:

- **F1.** Two post-run `find … -name '*.npz' … | sha256sum > SHA256SUMS` listings are new `*.npz` launcher lines:
  `sbatch_fd_stab.sh` (since 741c21b3) and `sbatch_fs4_t0.sh` (since 495dcd54). They select no input.
- **F2.** The launcher count went from 13 to 15. F1 hid this.
- **F3.** 16 modules (19 call sites) use iterdir/rglob/scandir. None imports a temp-writer or names a slab stem.

## The fix

- **RECEIPT class.** `receipt_listing` accepts only a checksum listing:
  - a `find … -name '<pat>'` first stage with no `-exec`;
  - only `sort` stages in the middle;
  - an `(xargs [-0]) sha256sum` last stage;
  - a redirect to a SHA256SUMS or `/receipts/` target;
  - no substitution, `;` or `&&`.

  The launcher set of the class is pinned.
- **Narrowed idiom check.** A module that calls iterdir/rglob/scandir must not import a temp-writer or name a slab
  stem. The temp-writers are derived from the AST. The caller set is pinned (`IDIOM_CALLERS`, with reasons).
- Plant tests run both ways for both guards.

## Mutation (ops slot GOs; `mutants_z_precursor_pins.py`)

| run | head | result | receipt |
|---|---|---|---|
| 1 | a147a680c74be87f1dec2e45b5990296f95ac6d9 | 10 killed, 2 survived (rsubst, rfind) | `mutants-run1.txt`, `mutants-run1-arm.txt` |
| 2 | 5cf12f8657f5a519f147fb342f164ed6f7334928 | **12 killed, 0 survived, 0 invalid** | `mutants-run2.txt`, `mutants-run2-arm.txt` |

Run 1's survivors were masked: every planted bad line also failed a second check. Run 2 adds five lines, each of
which fails only one check. The baseline-only passes are in `baseline-only-run{1,2}.txt` (clone = live, 125 tests, 0
skips). The run-2 arm script is in `arm_zpm2.sh.txt` (sha256 56d7a243f1a266cc250c20d20559b9bd6b8b1b0e7f57f261534d8ee7d3621648).

## Open

None.
