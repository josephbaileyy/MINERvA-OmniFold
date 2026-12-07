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
| `ibucovf_run2_list.sh` | the connect driver, which is also the launcher. It takes `--check-only` and pins the `.py` by sha256 |
| `test_ibucovf_run2_list.py` | 16 tests, limited to the director's item (f): nothing outside the root is listed or followed, no file is opened, and the output check |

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
- Laptop side: `~/.ssh/nersc-cert.pub` (`ssh-keygen -L`), this folder, and
  `/Users/josephbailey/ibucov-data/connects/run2-list-<UTC>/`, which is the OUT.

## Gates (local, fail closed)

The driver checks, in order:
- usage;
- `ssh` is `/usr/bin/ssh`;
- on AC power;
- the lid is open (`AppleClamshellState = No`);
- `~/miniconda3/bin/python3` exists;
- the `.py` is at its pinned sha256;
- the cert has more than 30 minutes left.

`--check-only` stops there. A real run creates OUT, which must not already exist, and then runs the connect, the check
and `SHA256SUMS` over OUT's files.

Exit codes: 0 OK, 2 usage or power, 3 a local gate, 4 the cert, 6 the connect, 7 the output check.

## Tests

`python3 -I -B test_ibucovf_run2_list.py` runs 16 tests, all passing on 2026-12-07.
