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

- **Run 4** is SUPERSEDED. It was the code before read 1's fixes; all 75 mutants were killed.
- **Run 5** is SUPERSEDED. Its two survivors were test gaps that read 1's own byte comparison created in `same()`:
  the value branch was reached by no test, and its type by none. d80da04cf adds the tests and leaves the tool and the
  runner unchanged.
- **Run 6** is SUPERSEDED by read 2's fixes. It killed 102 of 102 with a clean control.
- **Run 7** is SUPERSEDED by read 3's fixes. It killed 130 of 130 at eadd05eb7 with a clean control.
- **Run 8** is the receipt: 173 of 173 at a57f3262, after read 3's fixes, with a clean control (142 tests), at nice 19.
  The runner's docstring lists what is not mutated, and why.

## Linux (`linux/`)

The in-process read-guard tests were run in python:3.12.16-slim-bookworm with the real O_NOATIME (0x40000), at each
code head. macOS has no O_NOATIME, so there the tests stand the flag in, and `test_the_tool_refuses_without_o_noatime`
checks that the tool itself refuses. The first run at 7c7eecb0b found the ctime-tick limit (`reads/read1/DISPOSITIONS.txt`,
F2); `guard-7c7eecb0b.txt` is the run after the test waits past the tick.
`guard-eadd05eb7.txt` (46 passed) is the run at the head after read 2's fixes.
`guard-a57f3262.txt` (72 passed) is the run at the head after read 3's fixes.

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
Read 4, the last of the cap, follows.
