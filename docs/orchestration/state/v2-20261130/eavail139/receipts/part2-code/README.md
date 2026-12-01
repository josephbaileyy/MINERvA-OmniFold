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

- **Run 4** is SUPERSEDED. It was the code before read 1's fixes; all 75 mutants were killed.
- **Run 5** is SUPERSEDED. Its two survivors were test gaps that read 1's own byte comparison created in `same()`:
  the value branch was reached by no test, and its type by none. d80da04cf adds the tests and leaves the tool and the
  runner unchanged.
- **Run 6** is the receipt: 102 of 102 with a clean control. The runner's docstring lists what is not mutated, and why.

## Linux (`linux/`)

The in-process read-guard tests were run in python:3.12.16-slim-bookworm with the real O_NOATIME (0x40000), at each
code head. macOS has no O_NOATIME, so there the tests stand the flag in, and `test_the_tool_refuses_without_o_noatime`
checks that the tool itself refuses. The first run at 7c7eecb0b found the ctime-tick limit (`reads/read1/DISPOSITIONS.txt`,
F2); `guard-7c7eecb0b.txt` is the run after the test waits past the tick.

## Read 1 (`reads/read1/`)

codex-school (14 findings) and Grok (12 findings) ran from a copied-inputs directory. `DISPOSITIONS.txt` records each
finding as fixed, ruled on by the director, or accepted:
- (a) an atime change is reported, not refused (cov2d's term (b)3);
- (b) the MC_npip gap is a documented limit, and the receipt records `npip_as_read`;
- the ctime-tick limit.

cov2d (12-01, at origin/main 50849266) found none of the three ROOT-read omnifiles protected or atime-named. Read 2
follows.
