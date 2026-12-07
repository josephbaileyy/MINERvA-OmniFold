# IBUCOV-F close-out: the ibucov-f-run2 listing (step 2 of the removal of `/pscratch/sd/j/josephrb/ibucov-f-run2/`)

**Purpose.** The director ruled on 2026-12-07 that all of `/pscratch/sd/j/josephrb/ibucov-f-run2/` is removed, then the
root itself, by a literal-path manifest. The committed receipts do not name every file under that root (lane logs,
slurm stdout, earlier deploy trees). So the manifest comes from one read-only listing, and this folder holds the
listing's code. The removal package itself (step 3) comes later, on its own GO.

**Nothing here has run.** Before it runs:
1. the director reviews the shas;
2. one second-family read, run by the director;
3. cov2d fences the read set and gives a fresh ack;
4. the director sends its GO to me and to cov2d directly.
The OUT is then committed unread.

## Files

| file | what |
|---|---|
| `ibucovf_run2_list.py` | remote: one walk of the root, read-only. Local: `check`, which verifies the output and writes counts only |
| `ibucovf_run2_list.sh` | the connect driver, which is also the launcher: `ibucovf_run2_list.sh <GO sha> <cov2d window token> [--check-only]`. It pins the `.py` by sha256 |
| `mutants_ibucovf_run2_list.py`, `mutation.txt` | 14 targeted mutants run on a temp copy, and their results |
| `test_ibucovf_run2_list.py` | 27 tests, limited to the director's item (f) and its review: nothing outside the root is listed or followed, no file is opened (a trap and an audit hook), the output check, and the driver's GO-sha and window gates |

## What the connect does, and what it touches

- **One ssh to `saul.nersc.gov`, a Perlmutter login node.** It runs
  `env -i PATH=/usr/bin:/bin timeout 900 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -` with the `.py` on stdin.
  No CFS path is named or read.
- **The root is fixed in the code:** `/pscratch/sd/j/josephrb/ibucov-f-run2`. The walk takes no path argument.
- **The walk:**
  - It refuses unless the root is a real directory reached without a symlink: `lstat` plus `realpath(root) == root`.
  - It reads directories with `os.scandir` and lstats every entry (`follow_symlinks=False`).
  - It reads each symlink's target with `os.readlink`, which reads the link, not the target. A symlink is never
    descended.
  - A directory on another device is listed but not descended.
  - Every path it prints must be a normalized path strictly under the root, or the walk stops.
  - It stops itself at 600 s, and the remote `timeout` stops it at 900 s.
- **What it moves: the atime of each directory it lists.** The directory read updates it, and every such directory is
  inside `ibucov-f-run2/`. **No file is opened, so no file's atime moves.** A test traps `open` and `os.open` during
  the walk. Nothing is written on NERSC.
- **The output** is one row per entry: kind, size, mtime, nlink, the path (hex-encoded if it is not plain printable
  ASCII), and for a symlink its target. It ends with an `END` row of counts.
- **The local check** refuses on any of these:
  - no single `END` at the end, or counts that do not match;
  - a path that is not under the root;
  - a repeated path;
  - an entry whose directory is not listed;
  - an unparseable line.
  It writes `summary.json`, with counts and bytes per top-level directory only.

## The read set, for cov2d's fence

- The directory tree under `/pscratch/sd/j/josephrb/ibucov-f-run2/`: directory reads, plus the lstat and readlink of
  entries.
- On the login node: `/usr/bin/python3` and its standard library, and `env`, `timeout`, `nice` and `ionice`.
- Laptop side: `~/.ssh/nersc-cert.pub` (`ssh-keygen -L`), cov2d's `~/.cov2d/window.lock` (read only), this folder,
  and `/Users/josephbailey/ibucov-data/connects/run2-list-<UTC>/`, which is the OUT.

## A listing with errors or xdev is incomplete

If the last line, or `summary.json`, shows `errors` > 0 or `xdev` > 0, the listing is **incomplete**: some entry
could not be listed, or a directory on another device was not descended. **No removal manifest is built from an
incomplete listing without the director's ruling.** The driver's last line prints the three counts (`entries`,
`errors`, `xdev`), so this state is visible without reading the listing.

## The remote interpreter

The remote interpreter is `/usr/bin/python3` on the login node.
- The committed survey receipt `../receipts/pscratch-survey-20261130/RECEIPT.md` shows a script of this shape running
  there on 2026-11-29: an `os.scandir` and `stat(follow_symlinks=False)` walker, run over ssh to saul as
  `env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -`, rc 0. That receipt does not record the
  interpreter's version.
- The version is recorded in cov2d's committed probe:
  `docs/orchestration/state/2d-closeout/cov2d-noatime-probe-20261201/README.md:122` reads "login and compute use
  `/usr/bin/python3` 3.6.15."
- No Python 3.6 is installed on this laptop, so the tests run under miniconda 3.12.2.
- A test parses the `.py` with `ast.parse(..., feature_version=(3, 6))`. This is a best-effort grammar check, not a
  run under 3.6.
- The `.py` uses only 3.6-era features: `os.scandir` as a context manager, `%` formatting, no f-strings and no
  walrus. The director accepts the remaining risk: a syntax refusal on the node costs one connect and reads nothing.

## Gates (local, fail closed)

The driver checks, in order:
- usage: the GO sha is 64 hex, and the token matches `^ACK-COV2D-[A-Z0-9-]+$`;
- **the GO sha equals this script's own sha256**, so the GO is bound to these bytes;
- `ssh` is `/usr/bin/ssh`;
- on AC power;
- the lid is open (`AppleClamshellState = No`);
- `~/miniconda3/bin/python3` exists;
- the `.py` is at its pinned sha256;
- the cert has more than 30 minutes left.

`--check-only` stops there. It needs no window and never connects.

A real run then checks **cov2d's held window**:
- `~/.cov2d/window.lock` holds exactly the line `token=<token>`. This is the gate of `cov2d_fbtars_hpss.sh`; cov2d
  confirmed, from `cov2d-window-guard.sh` `463f6465…`, that it writes this form for any lane's ack and keeps it until
  `cov2d-window-release.sh`.
- Its single `launch_by_utc=` line is a UTC time not yet passed.

Then it creates OUT, which must not already exist, and runs the connect, the check, `SHA256SUMS` over OUT's files, and
a last line with the counts.

Exit codes: 0 OK, 2 usage or power, 3 a local gate, 4 the cert, 6 the connect, 7 the output check.

## Tests

`python3 -I -B test_ibucovf_run2_list.py` runs 27 tests, all passing on 2026-12-07 under miniconda 3.12.2.

The driver tests run a copy whose constants block points at fakes: ssh, pmset, ioreg, a temporary lock and a
throwaway test cert. They check that:
- a GO-sha mismatch, a bad token, no lock, a lock with another token, or a lapsed `launch_by_utc` each refuse before
  any connect;
- `--check-only` needs no lock and never connects;
- a held window connects once and prints the counts.

## Mutants

`mutants_ibucovf_run2_list.py <this folder>` copies the folder to a temporary directory, runs the baseline (rc 0),
then applies each of 14 mutants and runs the tests. A mutated `.py` is re-pinned in the copy's driver, so only the
intended change is tested.

**Final run: 13 of 14 killed** (`mutation.txt`, run 2). Run 1 had 4 survivors, because one check masked another in
the tests. The tests were then isolated: the orphan and `..` cases keep END consistent, and a fake `scandir` drives
the walk's under() check.

The one survivor, "check single-END dropped", is **equivalent**. Any `END` line that is not the last line already
fails as an unparseable line, so dropping the count of END lines changes no outcome.
