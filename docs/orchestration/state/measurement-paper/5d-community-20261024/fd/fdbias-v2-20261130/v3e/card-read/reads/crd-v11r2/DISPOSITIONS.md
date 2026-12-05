# Read crd-v11r2 (codex-school2, gpt-6.2-sol): dispositions, round 3

**By** limitation-resolver, 2026-12-04. The round-2 read (`codex-report.txt`, committed unread at `1212ffe9`) ended:
`ITEMS: ITEM 1: 2, 4, 5 | ITEM 2: 2, 4, 5, 9, 10, 11, 12 | ITEM 3: CLEAN` / `VERDICT: NOT READY`.
The director ruled the same day.

| # | tag | point | disposition (the director's ruling) |
|---|---|---|---|
| 1 | OK | round-1 point 3 fixed | none |
| 2 | BLOCKER | `tree_bindings` misses `ast.arg` and a star import | ACCEPTED. Parameters of any kind and any `from x import *` count as bindings; mutants `tree-param`, `tree-star-import`. |
| 3 | MINOR | L13's "unreachable" | ACCEPTED: "in a stable fixture"; a replacement between walks is L1-type. |
| 4 | BLOCKER | the bare `ENOSPC` token invalidates an ENOENT line naming `/tmp/ENOSPC` | ACCEPTED. Dropped; only the two phrases and the errno set remain; a test for that line. |
| 5 | BLOCKER | inode exhaustion and a hidden quota are invisible to the byte floor | ACCEPTED. The monitor samples free inodes (statvfs f_favail) with a 100 000 floor beside the byte floor; the baseline's least free bytes and inodes are printed in the receipt. A hidden user quota is a stated limit (L11). |
| 6, 8 | OK | round-1 points 10 and 12 fixed | none |
| 7 | MINOR | README: not every fixture uses the install layout | ACCEPTED, reworded. |
| 9 | BLOCKER | `restore_modes()` chmods through a swapped link or a hard link | ACCEPTED. Directory modes only, `follow_symlinks=False`, links skipped, in `restore_modes()`, the LOCKED loop and the runner's `remove_own()`. A link swapped in inside the harness's own tree is a stated limit under L1 (L15). |
| 10, 12 | BLOCKER | `remove_leftover()` trusts a path pattern; the monitored and actual temporary filesystems can differ | ACCEPTED (replacing the anchored pattern). Each harness run gets a runner-allocated parent (mkdtemp in the runner's own work directory) as TMPDIR; the monitor watches that filesystem; leftovers are judged only inside it; the runner removes only its own directory. `HARNESS_TMP_RE` and the /tmp count are retired; the receipts script allocates each step's TMPDIR and records `runner-dir entries after: N`. |
| 11 | BLOCKER | cleanup failure can earn credit | ACCEPTED in full: exactly one terminal CLEANUP record as the last line; leftovers resolved before the verdict (an unexpected one is INVALID); a signal return code is INVALID; for `restore-modes-gone`, exactly one LEFTOVER naming the one entry in the runner's directory. |
| 13 | MINOR | gate and timeout diagnostics | ACCEPTED: the gate prints the sample it judged; the baseline's TimeoutExpired is reported; the runner owns and removes the parent even if a timeout pre-empts the harness's finalizer. |
| 14 | OK | receipts reconcile | none |
| 15 | MINOR | receipt headers omit `nice -n 10` and `-B` | ACCEPTED: the headers show the exact command. |

**The director's STOP RULE for package (b)**, recorded here as ruled: round 3 of the read is a delta closure. After it,
any finding confined to runner or harness scaffolding that cannot turn a defect in crd-remote, validate or connect into a
false PASS is recorded as a stated limit, with no further receipts rerun. Only a finding that could pass a defective bound
product reopens the code.
