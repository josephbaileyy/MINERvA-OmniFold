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

1. The guard refuses a debug PW. It also refuses a VDIR that is not `verify-<UTC>` directly inside the PW, or whose
   `out/` already exists. It then makes `VDIR/out` itself, exclusively.
2. It takes a census of the PW, skipping VDIR. Each entry is read with `lstat` and recorded as relpath, type, size,
   mtime_ns, inode and mode.
3. It installs `sys.addaudithook`. From then on, any `open` for writing (a mode with w, a, x or +, or flags with
   O_WRONLY, O_RDWR, O_CREAT, O_TRUNC or O_APPEND) is refused unless its realpath is at or under `VDIR/out`. The same
   holds for `os.open` (numpy's `save` and `tofile` go through it) and for `os.remove`, `rename`, `rmdir`, `mkdir`,
   `chmod`, `chown`, `utime`, `truncate`, `symlink`, `link` and `shutil.rmtree`. A descriptor path and any explicit
   `dir_fd` are refused outright. Each refusal raises PermissionError and is recorded.
4. It runs `class_manifest_arrays_a.main`. The printed verifier argv must equal the one the guard computes, exactly.
   It then runs `ensemble_class_verify.main` on it.
5. It takes the census again and writes `out/guard.json` (exclusive).

Exit: **0** both callees returned 0, nothing was blocked, and the census is unchanged; **2** refused (including a
callee refusal or an argv mismatch); **3** the verifier reported INCOMPLETE or FAIL; **4** a write was blocked; **5**
the census changed. When several apply, the highest wins. Outputs: `out/class-manifest.tsv`, `out/class-repeats.tsv`,
`out/class-verify.json` and `out/guard.json`.

**Limits.** A Python audit hook sees only writes made through Python's own layer. A C extension calling `fopen` or
`write(2)` directly is not seen. Neither callee does that: class_manifest uses `Path.open("x")`, and the verifier
uses `open(report, "x")` and `os.unlink` of its own report. The census is the backstop for any route: a product
created, deleted, renamed, resized, touched or re-moded shows up as a STOP (exit 5). A same-size rewrite that also
restores mtime would not show up, and only C code could do one unseen by the hook.

## Gates before the one sbatch (`login_verify.sh`)

1. The arguments are checked. `ENS_DRY_RUN` and Slurm input variables must be absent.
2. The PW is `$P/ensemble-arraysa-<class>-<UTC>`: a real directory, not a debug PW. Its `first`, `main` and
   `repeat` jobs (from its `*.jobid`) have **all ended** in sacct.
3. No `ensvrfy*` job is queued, and no `cov2d*` job is unended.
4. The new `VDIR=<PW>/verify-<UTC>` is made exclusively. From here on, every write is under it.
5. A fresh clone at M' goes into `VDIR/deploy/wrapper`. It must be clean, and `sha256sum -c` of the BOUND block must
   pass.
6. iris: 0.5 node-h must be at most half the m3246_g balance. pscratch headroom must be at least 4 GiB.
7. A private 0500 copy of the bound job script is submitted: `-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive
   --no-requeue -q debug -t 00:30:00 -J ensvrfy_<tag>`, logging to `VDIR/job-%j.out`. It is read back as one record
   with the right name, account, QOS, time limit and one node, and not an array.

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

## Tests

eav139 writes the tests and mutants (fixture PW, a planted write for each hook event, an out-of-process census
change, a debug PW, an argv mismatch, and the script gates, as in arrays-a). They land as commits on this branch.
