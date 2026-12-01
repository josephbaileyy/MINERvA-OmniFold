# PTMC post and fetch (2026-12-01): charged 9.2422 node-h, 403 D4 products, both tars verified

These receipts were committed **before the score was read** (the director's order). The score and readout follow, at
the bound step, with their own command brought to the director first.

## post (`post/`)

**The authority:**
- PTMC-BINDING-2 (`b216af90`) and the director's GO;
- cov2d's `ACK-COV2D-PTMCPOST2-20261201T011650Z` (guard `6318606d…`, GUARD CLEAR, exempt
  `62317100|ptmc_reps|COMPLETED`);
- the cert checked separately and unpiped (`post/cert.txt`). It was a new cert, valid to 2026-12-01T22:20:40.

**The command,** once, from the clean `~/ptmc-run-b2` at `b216af90` (`ptmc_launch.sh 74e6111d…`,
`ptmc_remote.sh 815b1034…`):
`cd ~/ptmc-run-b2 && mkdir ~/ptmc-sessions/o-post && bash 2d-unfolding/ptmc/launch/bound/ptmc_launch.sh post ~/ptmc-sessions/o-post login12`

**What it printed** (`post/session-out.txt`; the launcher's echo is `post/launch-stdout.txt`):
- the tool at M′ `337f84c5`, staged sha `815b1034`, and an activation check on login12 from 01:17:32Z;
- **sacct,** verbatim (`session-out.txt`). This agrees with cov2d's COMPLETED line, so there was no STOP:
  ```
  62150363|ptmc_pilot|FAILED|1:0|4|2|2026-11-28T14:26:00|2026-11-28T14:26:04
  62251875|ptmc_pilot|COMPLETED|0:0|982|2|2026-11-29T20:42:28|2026-11-29T20:58:50
  62317100|ptmc_reps|COMPLETED|0:0|6260|5|2026-11-30T22:01:08|2026-11-30T23:45:28
  ```
- **`charged_node_h=9.2422`.** The director recomputed it: 4×2 + 982×2 + 6260×5 = 33,272 s. It is within §7's
  12.5 node-h cap and under the 11.5 STOP. The replicas used 6,260 s of their 143 min (8,580 s).
- **`staged 403 products, 0 absent`.** `ptmc_stage_d4.products()` lists:
  - `c2_central`;
  - `c2_replica_b1..200`;
  - `000_cov_ptpl`;
  - `{001..201}_xsec.root` (`range(1, N + 2)`).

  That makes 1 + 200 + 1 + 201 = 403. **A LOW:** the tool's docstring names only 000 and 001. It is noted here,
  and the tool is not changed now (the director).
- **cov2d's checks** of `ref-c2c1-20261106` covered every staged product. Nothing at or above that directory is a
  protected path. Fragment searches of the 131 atime files for "read-2/inputs", "read-2", "_xsec.root" and "ref-c2c1"
  each returned 0 (cov2d, 2026-12-01).
- `post done 2026-12-01T01:19:04Z`; script rc 0, ssh rc 0. It wrote only under `$R`.

## fetch (`fetch/`)

**The authority:** the director's GO and cov2d's `ACK-COV2D-PTMCFETCH-20261201T012846Z`. The cert was checked
separately and unpiped (`fetch/cert.txt`).

**The command,** once:
`cd ~/ptmc-run-b2 && mkdir ~/ptmc-sessions/p-fetch && bash 2d-unfolding/ptmc/launch/bound/ptmc_launch.sh fetch ~/ptmc-sessions/p-fetch`

**What it printed** (`fetch/launch-stdout.txt`):
- the scp of `tars.sha256`, `post.tar.gz` and `d4.tar.gz` each returned rc 0;
- both tars equal the remote digests;
- it ended at 01:30:09Z, rc 0.

| file | sha256 (from `tars.sha256` = local `shasum`, `fetch/local-sha256.txt`) | bytes |
|---|---|---:|
| `post.tar.gz` | `7485cf69bb424287be778ced390801d151738c4b59cf364f232cfe14dab4f79a` | 778,637,946 |
| `d4.tar.gz` | `38cecfaf503a53ff37c66a868e36d8cc517ee709133a7015a0f8aa02fee9d604` | 18,778,006 |

**The tars are not committed** (779 MB). They are at `~/ptmc-sessions/p-fetch/` on the analysis Mac, under the
digests above, and the `$R` originals remain on pscratch.
