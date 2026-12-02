# EAVAIL139 Part 2 code: receipts (2026-12-01)

<!-- absence-ok: states this lane's own order of work (code and its receipts before any binding), not a claim that a result does not exist -->
The code is on `code/eavail139-part2-20261201`. It is not run on NERSC; the binding comes later, with every path
checked against cov2d's full lists.

## Mutation runs (`mutation/`; each on the director's GO, in a clean detached worktree, threads=1)

| run | head | runner | control rc | killed | work clean after | UTC | survivors |
|---|---|---|---|---|---|---|---|
| 4 | `ab08435c973a` | `455a90af8e82` | 0 | 75/75 | True | 2026-12-01T07:17:33Z–2026-12-01T07:49:04Z | — |
| 5 | `7c7eecb0b94e` | `db58651555d0` | 0 | 100/102 | True | 2026-12-01T08:11:28Z–2026-12-01T09:18:36Z | P_SAME_NOOP, P_SAME_UNTYPED |
| 6 | `d80da04cfc43` | `db58651555d0` | 0 | 102/102 | True | 2026-12-01T09:23:27Z–2026-12-01T10:57:05Z | — |
| 7 | `eadd05eb7d3c` | `c47ca580c430` | 0 | 130/130 | True | 2026-12-01T11:48:01Z–2026-12-01T14:00:35Z | — |
| 8 | `a57f3262166d` | `0bd585b1f5c5` | 0 | 173/173 | True | 2026-12-01T14:52:32Z–2026-12-01T18:10:38Z | — |
| 9 | `bec0fa92701d` | `8c4d9a3788de` | 0 | 198/208 as run; 205/208 re-classified | True | 2026-12-01T19:28:15Z–2026-12-02T00:02:07Z | P_FENCE_NPZ_OFF, P_LIST_FD_AFTER_OFF, P_PIN_RECEIPT_OUT_UNCHECKED |
| supp1 | `8baec1b10463` | `ba2735e18332` | 0 | 5/5 | True | 2026-12-02T00:17:03Z–2026-12-02T00:26:44Z | — |

- **Run 4** is SUPERSEDED. It was the code before read 1's fixes; all 75 mutants were killed.
- **Run 5** is SUPERSEDED. Its two survivors were test gaps that read 1's own byte comparison created in `same()`:
  the value branch was reached by no test, and its type by none. d80da04cf adds the tests and leaves the tool and the
  runner unchanged.
- **Run 6** is SUPERSEDED by read 2's fixes. It killed 102 of 102 with a clean control.
- **Run 7** is SUPERSEDED by read 3's fixes. It killed 130 of 130 at eadd05eb7 with a clean control.
- **Run 8** is SUPERSEDED by read 4's fixes. It killed 173 of 173 at a57f3262 with a clean control (142 tests).
- **Run 9**, at bec0fa92 after read 4's fixes, killed 198 of 208 as run. Its 7 INVALIDs were kills recorded as setUpClass
  errors (the pins file is now the fixture's first guarded read), which the failure-only kill rule did not count.
  `eavail139_reclassify.py` (82fea098; the director's 12-01 ruling) re-classified the committed record with no re-run:
  205/208, 0 INVALID, 3 SURVIVED (`run9/run9-reclassified.json.txt`, 9b6b8136). The 3 survivors were test gaps:
  - P_FENCE_NPZ_OFF: npz mode's `out.parent.mkdir` is fenced only by the line before it;
  - P_LIST_FD_AFTER_OFF: the closing lstat's message also matched;
  - P_PIN_RECEIPT_OUT_UNCHECKED: a fixture overwrote its own receipt file, so the "another path" case refused on mode.
  8baec1b1 adds tests for them, splits that fixture, and adds P_FENCE_COPY_OFF (209 mutants); the patch is unchanged
  (52a5eda1).
- **Supplementary run 1** (`supp1/`), at 8baec1b1, re-ran exactly the 3 findings, P_FENCE_COPY_OFF and
  P_PIN_RECEIPT_MODE_UNCHECKED (the one mutant run 9 killed in the split test). It killed 5 of 5, each with kind
  failure in its own test, with a clean control (169 tests).
- **The receipt for the binding** is the 204 run-9 mutants not re-run (re-classified, at test sha daecf97b) plus supp1's
  5 (at test sha 18df3917): 209 distinct, the runner's whole list. The runner's docstring lists what is not mutated,
  and why.

## Linux (`linux/`)

The in-process read-guard tests were run in python:3.12.16-slim-bookworm with the real O_NOATIME (0x40000), at each
code head. macOS has no O_NOATIME, so there the tests stand the flag in, and `test_the_tool_refuses_without_o_noatime`
checks that the tool itself refuses. The first run at 7c7eecb0b found the ctime-tick limit (`reads/read1/DISPOSITIONS.txt`,
F2); `guard-7c7eecb0b.txt` is the run after the test waits past the tick.
`guard-eadd05eb7.txt` (46 passed) is the run at the head after read 2's fixes.
`guard-a57f3262.txt` (72 passed) is the run at the head after read 3's fixes.
`guard-8baec1b1.txt` (96 passed) is the run at the head after read 4's fixes and run 9's tests.

## Read 1 (`reads/read1/`)

codex-school (14 findings) and Grok (12 findings) ran from a copied-inputs directory. `DISPOSITIONS.txt` records each
finding as fixed, ruled on by the director, or accepted:
- (a) an atime change is reported, not refused (cov2d's term (b)3);
- (b) the MC_npip gap is a documented limit, and the receipt records `npip_as_read`;
- the ctime-tick limit.

cov2d (12-01, at origin/main 50849266) found none of the three ROOT-read omnifiles protected or atime-named.

## Read 2 (`reads/read2/`)

codex-school (gpt-6.2-sol, high: 8 MAJOR, 9 MINOR) and Grok (grok-4.7, high: 1 MAJOR, 6 MINOR, 3 NIT) read f6446839
from a copied-inputs directory; both said NOT READY. `DISPOSITIONS.txt` records R2-A to R2-O and the director's
rulings; the fixes are eadd05eb7.

## Read 3 (`reads/read3/`)

codex-school (gpt-6.2-sol, high: 5 MAJOR, 8 MINOR) and Grok (grok-4.7, high: 2 MAJOR, 3 MINOR, 2 NIT) read 9a502665;
both said NOT READY. `DISPOSITIONS.txt` records R3-A to R3-N, the director's rulings (one stated residual class for
races that need a concurrent writer under our own output dirs or in the omnifile's path; the post-publication
re-hash), the fixes as made, and the appendix of the class's instances. The fixes are a57f3262. `read_noatime` and
its call path are byte-unchanged (inspect-level sha256 at 9a502665 and 72840d46; cov2d verified it independently).
Read 4, the last of the cap, is `reads/read4/`.

## Read 4 (`reads/read4/`)

The last read of the cap: codex-school and Grok read a57f3262 (patch 72840d46, `inputs.sha256.txt`). `DISPOSITIONS.txt` records R4-1 to R4-14,
the director's two sets of rulings, and the fixes as made (7cff9d3e, bec0fa92). By the director's ruling there is no
read 5. A scoped codex-school verification of the R4 diff follows before the binding.

## Scoped verification of read 4's fixes (`reads/verify-r4/`)

This is not a fifth read. codex-school (gpt-6.2-sol, high) checked only the R4 diff (6dfa41b8..bec0fa92) and the run-9
test diff (bec0fa92..8baec1b1), and returned NOT VERIFIED (9 MAJOR as labelled). `DISPOSITIONS.txt` records each
finding as checked against the code, and the director's rulings (12-02):
- no code fix round: the patch stays 52a5eda1;
- V-a, V-c, V-g and V-j are covered by binding 1's in-job pre-flight on every planned path (absolute, no '//',
  realpath equal, code files regular with nlink 1, receipt "out" equal to the planned path), with harness cases and
  mutants in the driver;
- V-b, V-d, V-e and V-f are accepted residuals; V-f adds a required driver check of each receipt's sha against the
  producing step's stdout;
- the code fixes, V-h/V-i, V-k/V-l and the section 3 gaps are on the follow-up list.
