# CFS copy B: the run under DIRECTOR-GO-20261208-CFSB-36af8aa3

**Outcome.** Both launches ended `CFS-FDCT5B DONE files=20 bytes=15932943152 atime_moved=0`, with ssh rc 0 and an empty
stderr. The 20 fd-ct-5b run-period inputs are now on the project disk at
`/global/cfs/cdirs/m3246/josephrb/fd-ct-5b-20261030-inputs-20261207/{dumps,merged}/`.

**The two launches.** Both ran from a clean checkout at M = 36af8aa30b398a2a97e35df7fd1f12f8ecfed8f4, with launcher
741fe366 and script e80c8332, inside window ACK-COV2D-CFSB-20261208.

| OUT | node | UTC | result |
|---|---|---|---|
| `../copy-20261208T045110Z/` | login01 | 04:51:10 to 04:51:48 | 20 copied, each source sha256 == pin == CFS re-read |
| `../copy-20261208T045331Z/` | login34 | 04:53:31 to 04:53:48 | 20 resume-skips, each re-hashed, sha256 equal to the copy run |

The verification ran on a second login node, as the director's 12-07 ruling asks. Each OUT was committed (51f8baf6,
55257fa8) before its content was read.

**Files here.**
- `fence-at-M.txt`: the fence at M, CLEAR. Its one atime-named hit is eavail139's binding-3 `atime.txt`, which is NAMED.
- `wrapper-cfsb.log.txt`, `guard-out.txt`: the window guard, CLEAR.
- `check-only.txt`: the launcher's check-only pass, with no connect made.
- `launch1.txt`, `launch2.txt`: the launcher's stdout for each launch.
- `release-20261208.txt`: the window release.
- `commit_out.sh`: the helper that copied each OUT byte for byte (`cmp`) and committed it unread.

**Notes.**
- The four `dumps/nn_{ALL,PA,PB,PC}.npz` have the same size and sha256 as the matching `lat_*.npz`. That was already in
  the pins, which come from eavail139's inventory. It is a property of the sources, not of the copy.
- No `cfsb.*` snapshot was left in TMPDIR after either launch, so the EXIT trap worked. <!-- absence-ok: ls of the TMPDIR glob after each launch returned no match -->
  Before the run I removed eight leftovers, all dated 00:30Z. They came from the rev-2 mutant runs: seven held the
  committed script and one held a mutant's.
- `commit_out.sh` as first run passed several paths to `git check-ignore -q`, which takes only one, so the check
  errored for the first OUT. Each file was still confirmed tracked with `git ls-files --error-unmatch`. The helper
  then checked each file separately for the second OUT, and that is the copy kept here.
