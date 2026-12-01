# cov2d O_NOATIME probe (2026-12-01)

On 2026-12-01 an `O_RDONLY|O_NOATIME|O_NOFOLLOW` read from a saul login node moved the atime of a cov2d-protected CFS
file (`../cov2d-condb-guard-20261128/INCIDENT-20261201-CV-ATIME.md`). The director froze every read of the 36
protected paths and gave cov2d this diagnostic. Bindings that read protected paths cite this probe's table.

The probe never touches a protected path. Every file it reads is one it created minutes earlier, from the login node,
under three roots that must not exist beforehand:

- `/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201`
- `/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201`
- `/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201`, the destination for `ibucov_f_remote.py`'s copies.
  Its `NS_PREFIX` is `/pscratch/sd/j/josephrb/ibucov-f-`.

None of the three is equal to, under or above any of the 36 `cov2d_protected_paths`.

## What it measures

The table covers node type (login, DTN, compute) × filesystem (CFS, pscratch) × code path. For each pair of node type
and filesystem there are four 4 MiB random files. Setup sets each file's atime back to 2026-10-01T00:00:00Z, which is
older than its mtime and more than 24 h old, so relatime cannot hide an update. Each file is read once, by one path:

| file | code path | interpreter (as in production) |
|---|---|---|
| `ctrl.bin` | plain `O_RDONLY`, the positive control: it must move the atime, or a pass on that pair proves nothing | `/usr/bin/python3` |
| `own.bin` | `noatime_probe.py read-own`: `O_RDONLY\|O_NOATIME\|O_NOFOLLOW` | `/usr/bin/python3` |
| `ibucovf.bin` | `ibucov_f_remote.py` (sha256 38eb4099…, IBUCOV-F M ac6d6257) `stage`, its own bytes on stdin, as `ibucov_f_connect.sh:116-118` runs it | `/usr/bin/python3` (3.6 on DTN) |
| `ibuchi.bin` | `eavail139_patch.read_noatime` (sha256 9a502665…, ibu-chi's commit eadd05eb), as ibu-chi's invocation of 2026-12-01 runs it | root_6_28's python (3.7+ and numpy) |

Each row records:
- the lstat before the read and immediately after it;
- an lstat 30 s later;
- a final lstat from the login node after every node has run (the sweep, for cross-client visibility);
- the open's errno;
- the reader's uid against the file's owner;
- `findmnt -T` for each root.

## Verdicts (`table.tsv`)

- **SAFE**: no lstat moved, and the pair's positive control moved.
- **UNSAFE**: any lstat moved, or the helper reported a moved atime.
- **REFUSED**: the open failed (an errno, such as EPERM for a non-owner), or the helper refused for another reason.
  The production code refuses there too, so the pair can't be used, but nothing was read.
- **INCONCLUSIVE**: nothing moved, but neither did the control, so this pair can't show an update.
- **NOT-RUN**: the interpreter isn't on that node.
- **INVALID**: the before-read atimes aren't the setup value.

## Running it

`noatime-probe-connect.sh <new-out-dir> <code-dir>` does everything, one ssh session per step. `<code-dir>` holds
the six files at the pins inside the script. The steps are:

1. guard rev 5 from origin/main, which must print CLEAR;
2. deploy and re-hash remotely;
3. setup on the login node (every file on CFS and pscratch is created from the login node);
4. the login probe;
5. the DTN probe (dtn01);
6. `sbatch` the compute probe: job `cov2dprobe`, m3246 CPU, debug, 1 node, 5 min, cap 0.083 node-h. The job writes
   nothing to CFS;
7. wait for it to be terminal, using sacct in one session, at most 40 min;
8. fetch its stdout;
9. the login sweep;
10. the guard again;
11. cleanup from the login node, by exact name only. Anything unexpected is left in place and reported as LEFT.

The driver then classifies the results locally. It reads no protected path, so the compute job needs no guard family.

## Tests (no NERSC contact)

- `harness.sh` runs `harness-inner.sh` in throwaway containers with tmpfs at `/pscratch` and `/global`. Receipt:
  `harness.txt`, 38 + 13 checks. The cases are:
  - real code on one node, giving SAFE on both filesystems;
  - mutants that drop O_NOATIME from each of the three code paths, giving UNSAFE;
  - a non-owner reader (uid 65534), whose O_NOATIME open fails with EPERM, giving REFUSED;
  - a doctored control that doesn't move, turning SAFE into INCONCLUSIVE;
  - setup refusing an existing root;
  - read-own refusing a non-probe file;
  - cleanup leaving and reporting an unknown file;
  - the probe and remote.py under Python 3.6.
- `e2e-stub.sh` runs the whole driver against one container, using stub `ssh`, `sbatch` and `sacct`. Receipt:
  `e2e-stub-run.txt`: 24 rows, 6 DETECTED and 18 SAFE on tmpfs, cleanup left nothing, and the driver exited 0.
