# IBUCOV-F close-out: the ibucov-f-run2 listing (step 2 of the removal of `/pscratch/sd/j/josephrb/ibucov-f-run2/`)

**Purpose.** The director ruled on 2026-12-07 that all of `/pscratch/sd/j/josephrb/ibucov-f-run2/` is removed, then the
root itself, by a literal-path manifest. The committed receipts do not name every file under that root (lane logs,
slurm stdout, earlier deploy trees). So the manifest comes from one read-only listing, and this folder holds the
listing's code. The removal package itself (step 3) comes later, on its own GO.

**Nothing here has run.** Before it runs:
1. the director reviews the shas;
2. one second-family read, run by the director (done: the agy read, this revision, and agy's re-read; the director
   CLOSED the package at `e65a2864`, see "The closure");
3. cov2d fences the read set and gives a fresh ack;
4. the director sends its GO to me and to cov2d directly.
The OUT is then committed unread.

## Files

| file | what |
|---|---|
| `ibucovf_run2_list.py` | remote: one walk of the root by descriptor, read-only. Local: `check`, which verifies the output and writes counts only |
| `ibucovf_run2_list.sh` | the connect driver, which is also the launcher: `ibucovf_run2_list.sh <GO sha> <cov2d window token> [--check-only]`. It pins the `.py` by sha256 |
| `test_ibucovf_run2_list.py` | 44 tests, limited to the director's item (f), its review and the agy fixes: nothing outside the root is listed or followed (two swap races included), no regular file is opened (a trap, an `os.open` spy and an audit hook), the output check, and the driver's gates and local wall |
| `mutants_ibucovf_run2_list.py`, `mutation.txt` | 25 targeted mutants run on a temp copy, and their results |
| `reads/agy-20261207/report-agy.txt` | the agy read of the first bytes, verbatim (see "The agy read") |
| `reads/agy-20261207/report-agy-rev2.txt` | agy's re-read of the revision, verbatim (see "The closure") |

## What the connect does, and what it touches

- **One ssh to `saul.nersc.gov`, a Perlmutter login node.** It runs
  `env -i PATH=/usr/bin:/bin timeout -k 10 900 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -` with the `.py` on
  stdin. No CFS path is named or read.
- **The root is fixed in the code:** `/pscratch/sd/j/josephrb/ibucov-f-run2`. The walk takes no path argument.
- **The walk is by descriptor.** Directories are opened; no regular file is.
  - It refuses unless the root is a real directory reached without a symlink: `lstat` plus `realpath(root) == root`.
  - Every open uses `O_RDONLY|O_DIRECTORY|O_NOFOLLOW`. The kernel refuses to open anything that is not a directory,
    and refuses a symlink.
  - The root is opened by its path, and its `fstat` must give the same `st_dev` and `st_ino` as its `lstat`, or the
    walk stops before printing anything.
  - Every subdirectory is opened by its **name**, relative to its parent's descriptor
    (`os.open(name, flags, dir_fd=parent)`). A directory swapped for a symlink after its parent was listed is refused
    by `O_NOFOLLOW`; that is an `ERR` row, counted, and nothing behind the link is listed. A parent swapped after it
    was opened does not redirect its children, because they open through the parent's pinned descriptor.
  - Entries are listed with `os.listdir(fd)` and lstat'ed with `os.lstat(name, dir_fd=fd)`. A symlink's target is
    read with `os.readlink(name, dir_fd=fd)`, which reads the link, not the target. A symlink is never descended.
    (`os.scandir(fd)` is 3.7+, so it is not used.)
  - A directory on another device is listed but not descended.
  - Every `E` path it prints is a normalized path strictly under the root, or the walk stops. An `ERR` path is the
    root or under it.
  - It stops itself at 600 s. The remote `timeout` sends TERM at 900 s and KILL 10 s later. The local driver ends the
    ssh at 960 s (a perl `alarm`, as in `cov2d_fbtars_hpss.sh`).
- **What it moves: the atime of each directory it lists.** The directory read updates it, and every such directory is
  inside `ibucov-f-run2/`. **No regular file is opened, so no file's atime moves.** Nothing is written on NERSC.
- **The output** is one row per entry: kind, size, mtime, nlink, the path (hex-encoded if it is not plain printable
  ASCII), and for a symlink its target. It ends with an `END` row: entries, dirs, errors, xdev, elapsed seconds.
- **One entry that cannot be read does not cost the connect.** A directory that cannot be opened or listed, an entry
  that cannot be lstat'ed, and a symlink whose target cannot be read are each one `ERR` row, counted. The last two
  have no `E` row.
- **The local check** refuses, with a nonzero exit, on any of these:
  - a `ROOT` line that is not this root's, or that lacks exactly five fields with three integers;
  - no single `END` at the end, or `END` counts (entries, dirs, errors, xdev) that do not match the rows;
  - an `E` path that is not under the root, or an `ERR` path that is not the root or under it;
  - an `XDEV` path that is not a listed directory, or that repeats;
  - a repeated `E` path;
  - an entry whose directory is not listed;
  - any malformed line or value: an unknown kind (the empty kind included), a non-integer (an ASCII-digit test, not
    `isdigit`), bad hex, or output that is not UTF-8. A malformed input is a `REFUSED`, never a traceback.
- **`summary.json`** holds counts only: entries, kinds, errors, xdev, links, elapsed, and `bytes_by_top`.
  `bytes_by_top` maps each top-level entry name under the root (a directory, a file or a link) to the summed `size`
  of the non-directory entries at or below it. A link's `size` is the length of its target string.
  `links_outside_root` counts links whose target, joined to the link's directory and normalized as text, is neither
  the root nor under it. Nothing is resolved on disk, so a link to the root itself counts as inside.

## The read set, for cov2d's fence

- The directory tree under `/pscratch/sd/j/josephrb/ibucov-f-run2/`: directory opens and reads, plus the lstat and
  readlink of entries.
- On the login node: `/usr/bin/python3` and its standard library, and `env`, `timeout`, `nice` and `ionice`.
- Laptop side: `~/.ssh/nersc-cert.pub` (`ssh-keygen -L`), cov2d's `~/.cov2d/window.lock` (read only), this folder,
  `/usr/bin/perl` (the local wall), and `/Users/josephbailey/ibucov-data/connects/run2-list-<UTC>/`, which is the OUT.

## A listing with errors or xdev is incomplete

If the last line, or `summary.json`, shows `errors` > 0 or `xdev` > 0, the listing is **incomplete**: some entry
could not be listed, or a directory on another device was not descended. **No removal manifest is built from an
incomplete listing without the director's ruling.** The driver's last line prints the three counts (`entries`,
`errors`, `xdev`), so this state is visible without reading the listing.

## Stated limits

- **An uninterruptible wait.** A Lustre metadata call stuck in the kernel (`D` state) cannot be interrupted by the
  walk's alarm, by `timeout`'s TERM or by its KILL. The local wall still ends the ssh at 960 s, so the laptop side
  returns rc 6. The remote process may then linger until the call returns. It only reads, and it opens no file.
- **Concurrent renames by another process.** The descriptor walk refuses symlinks. It does not defend against another
  process renaming a real directory out of the root during the walk. No job writes under this root.

## The remote interpreter

The remote interpreter is `/usr/bin/python3` on the login node.
- The committed survey receipt `../receipts/pscratch-survey-20261130/RECEIPT.md` shows a walker run there on
  2026-11-29 over ssh to saul as `env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -`, rc 0.
  That receipt does not record the interpreter's version.
- The version is recorded in cov2d's committed probe:
  `docs/orchestration/state/2d-closeout/cov2d-noatime-probe-20261201/README.md:122` reads "login and compute use
  `/usr/bin/python3` 3.6.15."
- No Python 3.6 is installed on this laptop, so the tests run under miniconda 3.12.2.
- A test parses the `.py` with `ast.parse(..., feature_version=(3, 6))` and checks that `scandir` does not appear.
  This is a best-effort grammar check, not a run under 3.6.
- The `.py` uses only calls present in 3.6: `os.open`, `os.listdir`, `os.lstat` and `os.readlink` with `dir_fd` or a
  descriptor (all 3.3+ on Linux), `%` formatting, no f-strings and no walrus. The director accepts the remaining risk:
  a refusal on the node costs one connect and reads nothing.

## Gates (local, fail closed)

The driver checks, in order:
- usage: the GO sha is 64 hex, and the token matches `^ACK-COV2D-[A-Z0-9-]+$`;
- **the GO sha equals this script's own sha256**, so the GO is bound to these bytes;
- `ssh` is `/usr/bin/ssh`, and `/usr/bin/perl` exists for the local wall;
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

Then it creates OUT, which must not already exist, and runs the connect, the check, `SHA256SUMS` over OUT's files (its
status is checked), and a last line with the counts.

Exit codes: 0 OK; 2 usage; 3 a local gate (self sha, ssh, perl, power, lid, python, the `.py` pin, the window, OUT);
4 the cert; 6 the connect, the local wall included (rc 142); 7 the output check, `summary.json` or `SHA256SUMS`.

## Tests

`python3 -I -B test_ibucovf_run2_list.py` runs 44 tests, all passing on 2026-12-07 under miniconda 3.12.2.

The walk tests include two swap races, driven by a wrapped `os.open`:
- `stage` is swapped for a symlink to an outside directory just before its open: an `ERR` row, nothing outside is
  listed, and the check passes with one error;
- `out-bulk` is swapped for a symlink to an outside directory that has its own `lane1/` just before `lane1` is opened:
  the real `lane1` is listed through the pinned descriptor, and nothing outside is.

An `os.open` spy checks that every open carries `O_DIRECTORY|O_NOFOLLOW`, that the first is the root by path, and that
every later one is a bare name with a `dir_fd`. An audit hook in a child interpreter aborts on any `open` event
without both flags.

The driver tests run a copy whose constants block points at fakes: ssh, pmset, ioreg, a temporary lock, a throwaway
test cert, and a 3 s wall. They check that:
- a GO-sha mismatch, a bad token, no lock, a lock with another token, or a lapsed `launch_by_utc` each refuse before
  any connect;
- `--check-only` needs no lock and never connects;
- a held window connects once and prints the counts;
- a hung ssh is ended by the local wall with rc 6 and no OK line.

## Mutants

`mutants_ibucovf_run2_list.py <this folder>` copies the folder to a temporary directory, runs the baseline (rc 0, or
it stops), then applies each mutant and runs the tests. A mutated `.py` is re-pinned in the copy's driver, so only the
intended change is tested.

**Final run: 24 of 25 killed** (`mutation.txt`, run 3). Runs 1 and 2 were on the first bytes. Run 3 adds the
director's four (`O_NOFOLLOW` dropped; the `dir_fd` open replaced by a path open; the xdev `END` check dropped; the
`ERR`-path under() check dropped) and the other fixes' mutants.

The one survivor, "check single-END dropped", is **equivalent**. Any `END` line that is not the last line already
fails as an unparseable line, so dropping the count of END lines changes no outcome.

## The agy read

The director ruled one second-family read. agy ran it (`gemini-4-hydrogen-high`, 2026-12-07T04:36:00Z to 04:39:50Z,
rc 0) on a packet of the first bytes (`.py` `5f3949b2…`, `.sh` `08cf71bc…`, README `679c7119…`). The prompt is
`03878ba13914baf1fa486b3f011e68e4d69b6f7d6c5919bdd8413c0af8ae7840` and the run script
`be9288044899a31333cf0c716aa44c475f2e96795c7599d611126eabea469a5d`; both stay in `~/second-reads/run2-list-20261207/`.
The report is `reads/agy-20261207/report-agy.txt`
(`b996e14eb77edcf5c0ba38f775211d7274b6ba8f883556bc1ecd9d2402d39d9b`), verdict REVISE. Its line links point into that
local packet.

The director ruled one revision of nine items. Each is fixed in these bytes:
1. the walk is by descriptor (above), with the swap-race tests;
2. `END` carries the xdev count, and the check requires it to equal the `XDEV` rows;
3. an unreadable link is one `ERR` row and no `E` row;
4. `ERR` and `XDEV` paths are checked against the root, an `XDEV` path must be a listed directory, and the `ROOT`
   line's fields are checked;
5. `KINDS` is a tuple, so the empty kind is refused;
6. `timeout -k 10 900` remotely, and a 960 s local wall around the ssh. The `D`-state point is a stated limit;
7. the `SHA256SUMS` status is checked, and the exit codes are regrouped so the header and the code agree;
8. every malformed input is a `REFUSED`, numbers use an ASCII-digit test, and a link to the root itself is not
   counted as outside;
9. the `bytes_by_top` wording.

The report's point that the README named test and mutant files absent from the folder concerns the packet, which
carried only the three reviewed files. Those files are in this folder.

## The closure

The director ran agy's re-read: `gemini-4-hydrogen-high`, 2026-12-07T04:53:24Z to 04:55:53Z, rc 0. It read the three
files at `e65a2864`, both diffs and the first report. The report is `reads/agy-20261207/report-agy-rev2.txt`
(`99d2db12afec22c133c682e147210faa32d15b10d8204fed907293a9be798cf9`). The prompt is
`e4cf6c9aea79e54030ce929222c9f076174a854e174dbaaac5ffe4e58934e0e4` and the run script
`82bad875997d31fb2593a65d03a214a3169985e2ee28948d19cbb074812d508e`; both stay in
`~/second-reads/run2-list-rev2-20261207/`.
- Q1: all eight first-report defects fixed, SOUND.
- Q2: the descriptor walk, SOUND. Nothing outside the opened tree is listed under any symlink swap, every call is valid
  in Python 3.6, and no regular file is opened.
- Q3: the local wall, SOUND.
- Q4: no new defect, SOUND.
- Last line: ACCEPT WITH MINOR.

The director ruled no code change for either minor:
1. `walk()` does not close the open directory descriptors in `frames` before a `SystemExit` unwinds. The process
   exits, and the kernel closes them.
2. The `.sh` header's list of exit-3 gates omits perl, while the code exits 3 for a missing `/usr/bin/perl`. The `.sh`
   bytes stay as they are, and **this README is the reference for the exit codes** (see "Gates").

The director also read `listing()` and `walk()` itself and accepted them.

**The package is CLOSED at `e65a286423835a2c7e643dbe195be5bf49748789`** (the director, 2026-12-07). The director
hashed all three files from that commit:
- `ibucovf_run2_list.py` `3f623b5dde814985d72f16f8d5640cb87e2d7bf25f5e8c3799f76efc34d8663e`;
- `ibucovf_run2_list.sh` `fbacea3c7509dba2d190da52e1011812ecdb17d545e96a4f99f57257cf038dd5`, which is the GO sha;
- the README `cc2d80ad…`, which this section supersedes.

No byte of the `.py` or the `.sh` changes from here; a changed byte goes back to the director first. The launch line
is `ibucovf_run2_list.sh <GO sha> <cov2d window token> [--check-only]`, after cov2d's fence and fresh ack and the
director's GO to me and to cov2d directly.
