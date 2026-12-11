# verify-arrays-20261211: the class verification of a §7 (A) arrays production PW

ENSEMBLE §7 item 1 (A). The arrays-a package (`../arrays-a-20261210/`) ran the universes class into a production PW. Its
`class_manifest_arrays_a.py` writes the class manifest and repeats tables, and prints the command for the class
verifier (`../class-verifier-20261209/ensemble_class_verify.py`). Neither of them is a launch vehicle. This package
runs both, on NERSC, against one production PW. It writes only into a new `<PW>/verify-<UTC>/`.

The director ruled the vehicle on 2026-12-11 (option 1), with three conditions, each met below:

- **(a) Class-generic.** The class is an argument (`--class`) at every layer: connect, login, job and guard. A
  second §7 class needs only its own class-manifest hook, never a copy of these scripts. Today
  `class_manifest_arrays_a.py` accepts `universes` only, so a second class first extends that hook (an arrays-a
  change, re-pinned here by `fill_verify_pins.py`).
- **(b) Account.** One GPU node, explained in the next section.
- **(c) Write confinement.** All writes stay inside `<PW>/verify-<UTC>/`, and nothing in the PW outside it changes:
  see "Write confinement" below. eav139's tests plant a write attempt for each kind of write and check that the guard
  refuses it.

## Account

The job runs on **m3246_g, the GPU allocation: one node (`-C gpu --gpus-per-node=4 -N 1 --exclusive`), QOS
`debug`, time limit 00:30:00**, using 0.5 node-h at most. The director's reason (2026-12-11): "NOT on CPU: CPU is at
~35 node-h against a 20 floor, and GPU is abundant." The verifier uses no GPU. It hashes files and reads records with
numpy. A GPU node is used only because that allocation has the headroom. The CPU allocation is kept for work that
needs it.

Sizing: the debug smoke's four members held about 132 MB each (the committed debug fetch's MANIFEST,
`../arrays-a-run-20261211/fetch-20261211T024754Z/s.out`). So 175 members plus the repeat witnesses come to tens of
GB, which hashes well inside 30 min. The login refuses if 0.5 node-h is more than half the m3246_g balance
(exact decimal arithmetic, as in arrays-a).

## Files

| file | role |
|---|---|
| `connect_verify.sh` | laptop launcher: one attached connect to saul per call (modes `verify`, `fetch`, each with `--check-only`) |
| `login_verify.sh` | sent as `bash -s <M'> verify <class> <PW name>`: gates, a new VDIR, a fresh clone at M', one sbatch |
| `sbatch_verify.sh` | the job: re-checks the clone and the bound blobs, clears `PYTHON*`, runs the guard with root_6_28's python 3.11 |
| `verify_guard.py` | runs class_manifest then the verifier, in-process, under a write-confining audit hook, with a census before and after |
| `fetch_verify.sh` | sent as `bash -s fetch <PW name> <VDIR name>`: read-only; sacct, the job log, the reports, a manifest |
| `fill_verify_pins.py` | writes the login's BOUND block and the launcher's script pins from the bytes; `--check` fails on drift |
| `connect-vs-arrays-a.diff` | the whole difference between `connect_verify.sh` and arrays-a's `connect_arrays_a.sh` |

`connect_verify.sh` is arrays-a's launcher with its gates unchanged. Every gate is kept: safe_dir, the snapshot
check, the cov2d token, certleft, the step over ssh with `-F /dev/null` and the perl alarm, and the OUT discipline.
Only these differ: the modes, the two scripts it sends and their pins, the OUT root (`~/ibu-chi-data/verify-arrays`),
and the blinding scan's rows. The scan covers every bound row under `/ensemble-20261207/`, because this package binds
files from three sibling directories there. `fill_verify_pins.py` runs the same scan at fill time. Regenerate the
diff with:

    diff -u ../arrays-a-20261210/connect_arrays_a.sh connect_verify.sh > connect-vs-arrays-a.diff

## The pin chain

The bound files are `sbatch_verify.sh`, `verify_guard.py`, `class_manifest_arrays_a.py`,
`ensemble_class_verify.py`, and the roster the verifier pins (`release-finegrid-20261207/RELEASE-MANIFEST.tsv`). The
chain runs: their sha256 -> the login's BOUND heredoc (checked by the login, then again by the job) -> the sha256 of
`login_verify.sh` and `fetch_verify.sh` in `connect_verify.sh` -> the sha256 of `connect_verify.sh`, named in the GO.
After any edit:

    python3 -B fill_verify_pins.py && python3 -B fill_verify_pins.py --check

## Write confinement (`verify_guard.py`)

The guard's docstring is the full specification. In short:

1. **Refusals.** The guard refuses a debug PW, a PW or VDIR given as a symlink, a VDIR that is not `verify-<UTC>`
   directly inside the PW, and an existing `out/`. It closes every inherited descriptor above 2.
2. **Census.** It takes a census of the PW: the root and every entry except VDIR, read with `lstat`. Each row holds
   type, size, mtime, **ctime**, inode, mode, uid, gid and link count. A scan error is fatal. ctime cannot be set from
   user space, so any write, chmod, link or xattr change to an entry shows, even if mtime is restored.
3. **Hook.** It installs `sys.addaudithook` before the callees, or numpy, are imported. A write is allowed only when
   the path is absolute and its directory entry is at or under `VDIR/out`. The entry is the resolved parent plus the
   final name, so a symlink is judged as itself, not by its target. A write-mode open of a symlink, or of a file with
   more than one link, is refused. The covered events are `open` and `os.open` (any write mode or flag), `remove`,
   `rename`/`replace`, `rmdir`, `mkdir`, `chmod`, `chown`, `utime`, `truncate`, `symlink`, `link` and
   `shutil.rmtree`. Refused outright:
   - a descriptor path, or an explicit `dir_fd`;
   - xattr changes;
   - process launch (the verifier's `ensemble_common` calls reach no `subprocess`; checked on its call graph);
   - `ctypes` once the callees are loaded. numpy's import calls `ctypes.dlopen(None)`; ctypes events during the import
     are allowed and listed in `guard.json` (`load_events_allowed`).
4. **Callees.** The guard makes `out/` and runs class_manifest. It then hashes `out/class-manifest.tsv` and
   `out/class-repeats.tsv` itself and builds the verifier argv from those fixed names. class_manifest's printed JSON
   line and command must match it exactly. Then it runs the verifier. A callee exception, `SystemExit` included, is
   recorded as a refusal, and the guard still takes the second census.
5. **Record.** It takes the census again and writes `out/guard.json` (exclusive). Only then does it print the verdict
   line.

Exit: **0** both callees returned 0, nothing was blocked, the census is unchanged, and `guard.json` was written;
**2** refused (including a callee refusal or exception, an argv mismatch, or `guard.json` not written); **3** the
verifier reported INCOMPLETE or FAIL; **4** a refused event was attempted and blocked; **5** the census changed or
could not complete. When several apply, the highest wins. Outputs: `out/class-manifest.tsv`, `out/class-repeats.tsv`,
`out/class-verify.json` and `out/guard.json`.

**Limits.** This is confinement inside a cooperating process, not an OS sandbox. The callees are this repo's own
reviewed code, and the hook turns any write attempt they make into evidence and a refusal. The hook cannot see:

- `os.mkfifo` and `os.mknod`, which CPython 3.11 does not audit;
- C code that writes through `write(2)` or a descriptor opened before the hook. None is inherited: descriptors above
  2 are closed.

The census is the backstop for every such route. Anything created, deleted, renamed, resized, rewritten, re-moded or
relinked in the PW changes a row (ctime included), and the result is exit 5. A write outside the PW and outside VDIR
by unaudited C code is not covered by either check. Neither callee contains such code, and an OS-level read-only
view (Landlock, or a read-only bind mount) is not available to a batch job here without new tooling. The job's numpy
version probe (`sbatch_verify.sh`) runs before the guard's first census, from inside VDIR, and only imports numpy.

## Gates before the one sbatch (`login_verify.sh`)

1. The arguments are checked. `ENS_DRY_RUN`, Slurm input variables, `SLURM_CLUSTERS` and `SLURM_CONF` must be
   absent. `GIT_*` variables are unset before the clone.
2. The PW is `$P/ensemble-arraysa-<class>-<UTC>`: a real directory, not a debug PW. Its `first`, `main` and
   `repeat` jobs (three distinct ids, from plain `*.jobid` files) have **all ended** in sacct. Every row must belong
   to one of the three ids and carry that job's name (`ensarra_{first,main,rep}_<tag>`). Each id must have rows, no
   row may be a pending range, and main and repeat must show the same task indexes.
3. No `ensvrfy*` job is queued, and no `cov2d*` job is unended.
4. The new `VDIR=<PW>/verify-<UTC>` is made exclusively. From here on, every write is under it.
5. A fresh clone at M' goes into `VDIR/deploy/wrapper`. It must be clean, and `sha256sum -c` of the BOUND block must
   pass.
6. iris: 0.5 node-h must be at most half the m3246_g balance. pscratch headroom must be at least 4 GiB.
7. A private 0500 copy of the bound job script is submitted **held**: `--hold -A m3246_g -C gpu --gpus-per-node=4
   -N 1 --exclusive --no-requeue -q debug -t 00:30:00 -J ensvrfy_<tag>`, logging to `VDIR/job-%j.out`. sbatch must
   print a bare job id; a cluster suffix stops. The job is read back as one record: the right name, account, QOS and
   time limit, one node, not an array, `TresPerNode=gres/gpu:4` (the form the arrays-a receipts show), and PENDING
   held. Only then is it released.

SUBMITTED is published last, through arrays-a's `publish`. Any exit before then cancels the job.

## Running it

Each step runs only on the director's GO, which names the launcher sha256, the mode, M', the class and the PW, inside
a cov2d window. The job family `ensvrfy*` is new: cov2d notifies the fenced lanes before its first window. Run
`curl -sI https://github.com` first, then the `--check-only` form, then the real call:

    bash connect_verify.sh <launcher sha256> <token> verify <M'> universes ensemble-arraysa-universes-<UTC> [--check-only]
    bash connect_verify.sh <launcher sha256> <token> fetch ensemble-arraysa-universes-<UTC> verify-<UTC> [--check-only]

Commit the OUT unread (`git add -f`, because `*.out` is gitignored), then read it. A failed verification gets
evidence first, never a rerun into the same VDIR: the guard refuses an existing `out/`, and each verify makes a new
VDIR.

## Read 1 (codex-school gpt-6.2-sol, high, at 34bc17b3): NOT GO-READY. Dispositions

Fixed in this package:
- the guard: entry-based checks (symlinks judged as themselves, hard-linked targets refused, relative write paths
  refused); the hook installed before the imports; process launch, xattr and post-import ctypes refused;
  descriptors closed; a fail-closed census with ctime, uid, gid, nlink and the root; argv built from fixed names and
  independently hashed; callee exceptions contained, the second census always taken, and the verdict printed after
  guard.json;
- the login: the strict three-job sacct gate; the held submit with a GPU read-back; `SLURM_CLUSTERS`/`SLURM_CONF`
  refused; `GIT_*` unset;
- `ensemble_common.py` bound; the blinding scan covers every bound row and single-quoted literals;
- the pins computed on raw bytes, with CR refused;
- the class regex widened (`C_seed`-style names);
- the fetch: newline names refused, I/O errors told apart from policy skips, the `cat` status checked, non-regular
  entries listed.

Inherited from arrays-a unchanged (that launcher passed six reads and ran in production). Listed for the director:
- **The GO tuple.** The launcher binds its own sha256 and the cov2d token, not the M', class or PW arguments. The
  operator copies those from the GO verbatim, as with arrays-a.
- **Fetch time-of-check to time-of-use.** `plain()` checks a path, then `sha256sum` and `cat` open it again. VDIR is
  written only by this package's own job, which has ended by fetch time.
- **Blinding of record-driven paths.** class_manifest opens table and plan paths named by the PW's own records
  without a runtime `.tape` check. Those records were written by the bound arrays-a code at M. A runtime check is an
  arrays-a change.
- **Concurrent invocations.** Two concurrent invocations are excluded by the queue gate (no `ensvrfy*` job) and by
  cov2d's one-connect-per-token window, not by a unique run id.

## Tests

eav139 writes the tests and mutants (fixture PW, a planted write for each hook event, an out-of-process census
change, a debug PW, an argv mismatch, and the script gates, as in arrays-a). They land as commits on this branch.
