# verify-arrays-20261211: the class verification of a §7 (A) arrays production PW

ENSEMBLE §7 item 1 (A). The arrays-a package (`../arrays-a-20261210/`) ran the universes class into a production PW. Its
`class_manifest_arrays_a.py` writes the class manifest and repeats tables, and prints the command for the class
verifier (`../class-verifier-20261209/ensemble_class_verify.py`). Neither of them is a launch vehicle. This package
runs both, on NERSC, against one production PW. It writes only into a new `<PW>/verify-<UTC>/`.

The director ruled the vehicle on 2026-12-11 (option 1), with three conditions, each met below:

- **(a) Class-generic.** The class is an argument at every layer: positional in connect, login and job, and
  `--class` in the guard. A second §7 class needs only its own class-manifest hook, never a copy of these scripts.
  A new class first extends `class_manifest_arrays_a.py` (an arrays-a change, re-pinned here by `fill_verify_pins.py`)
  and then the login's `SUPPORTED` list. Until then the login refuses the class before any sbatch. `SUPPORTED` lists
  universes, seeds, laterals139, periods139 and seeds139 (2026-12-20), universes139 and setA139, and set A's batches
  setA139b2, setA139b3 and setA139b4 (2026-12-22; the roster-keyed section below).
- **(b) Account.** One GPU node, explained in the next section.
- **(c) Write confinement.** All writes stay inside `<PW>/verify-<UTC>/`, and nothing in the PW outside it changes:
  see "Write confinement" below. eav139's tests plant a write attempt for each kind of write and check that the guard
  refuses it. A native-style write (a subprocess, or `os.open` with `O_WRONLY`) on a locked product must fail with
  EACCES.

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
| `connect_verify.sh` | laptop launcher: one attached connect to saul per call (modes `verify`, `second-reader`, `ll5d-rerun`, `latredump`, `f0`, `fetch`, each with `--check-only`) |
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
   directly inside the PW, and an existing `out/`. It closes every inherited descriptor above 2 (from the kernel's
   own fd list).
2. **Write lock** (the director's ruling, 2026-12-11). It clears every write bit on the PW root and on every entry
   below it, except VDIR, which it never enters, and symlinks, which chmod would follow. Ordinary permission bits
   then refuse open-for-write, unlink, rename and create, even from native code and for the owner (EACCES). The job
   never restores the bits: the products stay read-only as deliverables. `guard.json` records how many entries
   changed (`write_lock_changed`). A first pass lists every entry, and a non-directory with more than one link
   refuses the whole lock before any change, since its other name may lie outside the PW. On a PW an earlier verification locked, the login reopens the root alone
   (`chmod u+w`) for its one `mkdir` of the new VDIR, then relocks it at once. The relock is armed before the
   reopen, and every way out (stop, TERM, INT, HUP, EXIT) relocks. A failed relock stops, with a warning to relock
   by hand. Nothing below the root is touched.
3. **Census.** It takes a census of the PW: the root and every entry except VDIR, read with `lstat`. Each row holds
   type, size, mtime, **ctime**, inode, mode, uid, gid and link count. A scan error is fatal. ctime cannot be set from
   user space, so any write, chmod, link or xattr change to an entry shows, even if mtime is restored.
4. **Hook.** It installs `sys.addaudithook` before the callees, or numpy, are imported. A write is allowed only when
   the path is absolute and its directory entry is at or under `VDIR/out`. The entry is the resolved parent plus the
   final name, so a symlink is judged as itself, not by its target. A write-mode open of a symlink, or of a file with
   more than one link, is refused. The covered events are `open` and `os.open` (any write mode or flag), `remove`,
   `rename`/`replace`, `rmdir`, `mkdir`, `chmod`, `chown`, `utime`, `truncate`, `symlink` and
   `shutil.rmtree`. Refused outright:
   - `os.link` (a link's source could be an inode outside the PW; neither callee links);
   - a descriptor path, or an explicit `dir_fd`;
   - xattr changes;
   - process launch (the verifier's `ensemble_common` calls reach no `subprocess`; checked on its call graph);
   - `ctypes` once the callees are loaded. numpy's import calls `ctypes.dlopen(None)`; ctypes events during the import
     are allowed and listed in `guard.json` (`load_events_allowed`).
5. **Callees.** The guard makes `out/` and runs class_manifest. It then hashes `out/class-manifest.tsv` and
   `out/class-repeats.tsv` itself and builds the verifier argv from those fixed names. class_manifest's printed JSON
   line and command must match it exactly. Then it runs the verifier. A callee exception, `SystemExit` included, is
   recorded as a refusal, and the guard still takes the second census.
6. **Record.** It takes the census again and writes `out/guard.json` (exclusive). Only then does it print the verdict
   line.

Exit: **0** both callees returned 0, nothing was blocked, the census is unchanged, and `guard.json` was written;
**2** refused (including a callee refusal or exception, an argv mismatch, or `guard.json` not written); **3** the
verifier reported INCOMPLETE or FAIL; **4** a refused event was attempted and blocked; **5** the census changed or
could not complete. When several apply, the highest wins. Outputs: `out/class-manifest.tsv`, `out/class-repeats.tsv`,
`out/class-verify.json` and `out/guard.json`.

**Limits.** Three layers stand between the job and the products:
- **The write lock** (OS permission bits). It holds for native code, subprocesses and anything else that runs as
  this user.
- **The hook.** It turns a Python-level write attempt anywhere outside `VDIR/out` into evidence and a refusal. It
  cannot see `os.mkfifo` and `os.mknod` (CPython 3.11 does not audit them), or C code writing through `write(2)`.
- **The census.** Any change to the PW (ctime included) is exit 5.

The remaining residual (the director, 2026-12-11) is **a native write outside both the PW and VDIR**. Neither the
lock nor the census covers it, and the hook covers it only at the Python level. Neither callee contains native write
code. The census is taken after the lock, so its ctime baseline includes the lock's own chmods. The job's version
probe (`sbatch_verify.sh`) runs with `-S` and imports nothing, from inside VDIR, before the guard.

### The roster-keyed 139 classes: one admitted git launch (DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218)

universes139, setA139, laterals139, periods139 and seeds139 are reference-free and roster-keyed, so the release verifier refuses
their rows. Their verifier is fs4-readout's `class_verify_roster139.py --kind A` (bound; it imports the bound
`ensemble_class_verify.py` and `ensemble_common.py`). `class_manifest_arrays_a.py` prints its argv; the guard rebuilds
that argv from its own read of the preflight's table and calls it in-process. Its C-PINS check runs
`git ls-files -s -z -- <roster>`, which the guard's hook would refuse, so the director ruled (A) with three additions:
- exactly ONE `subprocess.Popen` is admitted: read_tracked's argv, computed by the guard, executable `git`, no cwd or
  env, only while the verifier's main runs; any other launch, a second one, exec, spawn or fork is refused (exit 4);
- git is pinned before the hook (`shutil.which`, resolved, recorded); PATH is set to its directory and the admitted
  launch must find the same binary; GIT_OPTIONAL_LOCKS=0, GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL=/dev/null; a clone
  whose `.git/config` sets core.fsmonitor, core.hooksPath, an alias or an include refuses (exit 2) before any callee;
- the clone's `.git/index` (sha256, mtime_ns) and the names in `.git` are snapshotted before the callees and compared
  after: a change is a STOP (exit 5);
- the child's rc and output byte counts are recorded in guard.json (`git_launch.runs`), through a recording proxy for
  the verifier module's `subprocess` (no verifier byte changes); a nonzero rc is the verifier's refusal (exit 2).
A roster not in the checkout (setA139 at M) makes the hook print a `VERIFIER: ... waits` line, which the guard refuses.
Reads r139-1 and r139-2 (codex-school, 2026-12-18) hardened this:
- the permit opens only while the verifier's main runs (never while the callees load, never from class_manifest); the
  first attempt closes it before any lookup, and a concurrent second attempt is refused as well (read r139-2); a PASS
  needs exactly one admitted launch and one recorded run;
- the argv must be plain `str` objects; a callee may not add an audit hook (`sys.addaudithook` is refused);
- an inherited `GIT_*` variable refuses before any callee unless it holds the guard's own value (the login exports
  `GIT_CONFIG_NOSYSTEM=1` and `GIT_CONFIG_GLOBAL=/dev/null` for its clone, and sbatch passes them on; read r139-2), at
  the launch the `GIT_*` variables must be exactly the guard's three, and a callee's `os.putenv`/`os.unsetenv` of a
  `GIT_*` variable or PATH is refused (the child inherits the native environment);
- the config check refuses a byte-order mark, any `worktree` key, a section header that shares its line (git reads
  a header right after another's `]`; read r139-3), and a `commondir` or `config.worktree` file, whose names the
  launch itself checks again;
- the snapshot adds `.git/config` and `.git/HEAD`, and reads each file's stat and bytes from one non-blocking,
  no-follow descriptor; it is taken first, and the config scan reads the bytes it hashed (a change between them
  refuses) and the names it listed;
- the guard's pin reader refuses symlinked or non-regular preflight/table files, a non-object table, non-string
  digests, and empty or `.` path segments, as the hook does; the hook checks the pins before writing either manifest.
Residuals (not closed by this rev, stated so a reader does not assume them): CPython's `_posixsubprocess.fork_exec`
raises no audit event of its own, so a callee calling it directly would launch without the permit (true of every
mode; the callees are bound bytes, and neither calls it); the audit event does not expose `preexec_fn`; the pinned
git binary could be replaced at its path between the pin and the exec (a write to its directory, which may be any
absolute PATH directory, a writable one included); a change to `os.environ`'s PATH alone that still resolves the same
git is accepted (the child's native PATH is unchanged, and the executable is the pinned one); the
snapshot sees persistent changes to the index, config, HEAD and `.git` names, not other refs or the work tree; the
manifest rollback is best effort (a failed unlink can leave a file, and the run is then a NOT PASS; a kill between
the two creates can leave a file with no guard verdict at all; the hook's docstrings word the cleanup as
unconditional, and it is best effort as stated here); C code could change the native environment. The
login's `SUPPORTED` list named only universes and seeds; adding a roster-keyed class there is its own rollout
step, after its table and landing. **That step is taken for laterals139, periods139 and seeds139**
(DIR-RULING-CLASS-ADMISSION-TO-EAV139-1220, eav139, 2026-12-20). `SUPPORTED` lists them, and a `case` sets their tag
from run_arrays_a.job_names' `job_tag` (l39, p39, s39). `${CLS:0:3}` would give lat/per/see, which names none of their
jobs, so the login's sacct check would STOP. Their verify jobs are `ensvrfy_l39`, `ensvrfy_p39` and `ensvrfy_s39`, a
new job-name family for the fences. `tests/test_scripts_roster139.py` runs the login's argument, preflight and sacct
blocks on each class's REAL fetched records (`../arrays-a-run-20261211/fetch-{20261218T152426Z,20261219T130251Z,
20261220T020920Z}/s.out`). It also shows that the three-letter tag would have stopped every class.
**universes139 and setA139 (the director's order of 2026-12-22, eav139)** are now listed too, with tags u39 and a39, so
their verify jobs are `ensvrfy_u39` and `ensvrfy_a39`. universes139's cases run on its fetched production records
(`fetch-20261221T172333Z/s.out.txt`). setA139 has no production PW yet, so its preflight and sacct cases run on
records the test makes to its 50-member shape; they are re-run on its real fetch before its first verify GO. cresp139
still STOPs: its own hook certifies it.
**The verifier's R1 rule (ROSTER139-R1-A-1222, 2026-12-22, eav139).** The bound `class_verify_roster139.py` used to
refuse every roster row that shares a release file name, which is every member of laterals139, periods139, seeds139
and universes139, so a verify of any of them would have ended REFUSED. None had run. It now allows the overlap within
the same class and checks that no product is the 135 file; see `../class-verifier-20261209/README.md`. Its new digest
moves the login's and the launcher's pins, so a GO written against the earlier launcher does not start this one.
Real input: `real-input-roster139-20261218/` (check_free on committed 139 records, record code identical to M).
The verify deploy must be a commit holding these files (never M 68273e62, whose two verifier files differ).

**setA139b2, setA139b3 and setA139b4 (set A's added replicas, eav139, 2026-12-22)** are listed too, with tags a39b2,
a39b3 and a39b4 from `run_arrays_a.py`. The guard and the manifest hook already admit them (#2560). The login's own
job-name rule allowed a tag of at most three characters and would have stopped `ensvrfy_a39b2` before its sbatch, so it
now allows five. The batches have no production PW yet, so their preflight and sacct cases run on made records at their
real sizes: 640, 640 and 670 members, in 40, 40 and 42 tasks of 16, as batch 1 ran. **Time:** the guard took
68 s for laterals139 (10 members, 71,496 files in the PW), 60 s for set A's batch 1 (50, 19,604), 161 s for seeds139
(80, 116,549), 161 s for universes139 (175, 26,308) and 163 s for the 135 universes (175, 81,475; job 63000716). Fits
on members and files give 6 to 9 minutes for a batch, and universes139's time per member about 10, inside the job's
30-minute limit. A batch's PW
should hold under 30,000 files: a deploy of fixed size, about 19,100, and the runs. Before b2's GO, put its real file
count in the form and check the login's lock step against it.

## Gates before the one sbatch (`login_verify.sh`)

1. The arguments are checked, and the class must be in the login's `SUPPORTED` list. `ENS_DRY_RUN`, Slurm input
   variables, `SLURM_CLUSTERS`, `SLURM_CONF` and `SLURM_CONF_SERVER` must be absent. `GIT_*` variables are unset,
   and the clone runs with no system or user git config and no hooks.
2. The PW is `$P/ensemble-arraysa-<class>-<UTC>`: a real directory, not a debug PW. Its `first`, `main` and
   `repeat` jobs (three distinct ids, from plain single-link `*.jobid` files) have **all ended** in sacct. Every row
   must belong to one of the three ids, carry that job's name (`ensarra_{first,main,rep}_<tag>`) and be ended. No
   row may be a pending range. `first` must be exactly one bare row. main and repeat must each show exactly one row
   per task 0..n_tasks−1, with n_tasks taken from the PW's own `preflight/preflight.json` (a PASS).
3. No `ensvrfy*` job is queued, and no `cov2d*` job is unended.
4. The new `VDIR=<PW>/verify-<UTC>` is made exclusively, mode 0700. From here on, every write is under it (on a
   locked PW, the root's reopen-and-relock above is the one exception).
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
- **The GO tuple.** The launcher binds its own sha256 and the cov2d token, not its other arguments. The operator
  copies the mode, M', class and PW (verify) or the mode, PW and **VDIR** (fetch) from the GO verbatim, as with
  arrays-a.
- **Fetch time-of-check to time-of-use.** `plain()` checks a path, then `sha256sum` and `cat` open it again. The fetch
  itself does not refuse a running job. Only the login (before the job) and the job write in VDIR, so the race
  exists only if a fetch runs while the job runs. The operator fetches only after cov2d reports the job ENDED.
- **Blinding of record-driven paths.** class_manifest opens table and plan paths named by the PW's own records
  without a runtime `.tape` check. Those records were written by the bound arrays-a code at M. A runtime check is an
  arrays-a change.
- **Concurrent invocations.** The queue gate (no `ensvrfy*` job) is check-then-act, and the launcher checks the
  window token without consuming it. Serialization is external: cov2d holds one window per GO, for one connect.
  Likewise an `sbatch` interrupted after the controller accepted the job but before its id came back leaves only a
  name-based cancel. cov2d's status check after the window is the backstop.

## Read 2 (codex-school gpt-6.2-sol, medium, at e1d085fc): NOT GO-READY. Dispositions

Fixed:
- the guard: `..` components refused; symlink and multi-link leaves refused for chmod, chown, utime and truncate
  too; every inherited fd closed (kernel list); the loading window narrowed to exactly `ctypes.dlopen(None)`; hook
  registration proved by a sentinel event; a scandir/lstat census that fails closed (os.walk could misfile an
  entry); the second census in a `finally`; a non-object JSON line handled; exit precedence recomputed after the
  `guard.json` write (a blocked open is 4); a failed first census is 5; byte-safe row digests; python and numpy
  versions recorded;
- the login: n_tasks-exact sacct gate (6 planted cases), one bare first row, single-link jobid files,
  `SLURM_CONF_SERVER` refused, VDIR 0700, git config and hooks isolated, unsupported classes refused before sbatch;
- the job: the version probe with `-S` and no imports;
- the fetch: row `printf` failures counted, `%q` paths;
- the pins: CR check, hash and compare on one read per file.

Ruled by the director (2026-12-11): OS-level confinement is hook plus census **plus the write lock** (above). The
residual is a native write outside both the PW and VDIR.

Still open, with reasons: the hash-and-scan in the launcher reads each bound file twice (inherited, laptop-local
checkout); `Features=gpu` is not asserted at read-back, because no committed receipt shows the field's form (the
job's `-C gpu` is in the bound argv, and `TresPerNode=gres/gpu:4` is asserted).

## Read 3 (codex-school gpt-6.2-sol, high, at d1243289): NOT GO-READY. Dispositions

Fixed:
- the lock pre-scans and refuses a multiply linked file before any change; `os.link` is refused outright;
- the login's root reopen is armed before the chmod and relocked on every way out; a failed relock stops;
- a cluster-suffixed sbatch reply is never cancelled by its bare id (the job stays held, and the message says how to
  cancel it);
- the read-back is ONE `scontrol` record that must also carry `JobId=<id>`, `TresPerNode=gres/gpu:4` and the held
  state;
- the preflight gate checks the record's class and that `n_tasks == ceil(n_members / members_per_task)`
  (175 / 16 → 11 in the real record), with `n_tasks ≤ 1000`;
- the guard's stdout relay and summary print cannot skip the second census; `mkdir(out)` is inside the protected
  region; a partial `guard.json` is removed;
- the fetch's `plain()` stats every component: 2 is a lookup error (rc 3) and 3 is absent, never a skip; skipped and
  error paths print `%q`;
- the filler hashes and scans one read of each bound file; the BOUND heredoc's write status is checked.

Accepted residuals (stated, not changed):
- **Python site start-up before the guard.** The guard and the login's small python checks run with `-I -B` but
  not `-S`, because numpy lives in the
  env's site-packages. A `.pth` or `sitecustomize` in root_6_28 runs before the lock and the census. That env is the
  one arrays-a produced every product with, always with site start-up on; `-S` plus a hand-added path would be a new
  configuration on NERSC.
- **Release before publication.** After `scontrol release` the job may start, and lock the PW, before the login's
  SUBMITTED line is out. A failed publication then cancels a job that may have locked some entries. The lock is
  idempotent, the products stay readable as deliverables, and the next verification relocks.
- **Record-named dependencies.** The class-manifest hook reads the table and plan paths named in the PW's own records
  (in production `PW/tables`, `PW/deploy/wrapper`, `PW/first`, all inside the locked tree). Pinning them to fixed
  PW-relative locations is an arrays-a change (the same item as the inherited record-driven blinding).
- **A race between the lock's lstat and its chmod.** Only this job writes the PW, and a `verify-*` directory is
  written only by its own job.
- **Grouped sacct rows.** No `sacct --array`: a grouped row (`_[a-b]`) refuses, so the gate fails closed.
- **A forged but self-consistent preflight.** A PASS record rewritten to, for example, 175 members, 175 per task and
  1 task would let one visible task per array pass the "ended" gate. The gate exists to see the jobs ENDED. The
  verdict on completeness is the verifier's own C-COMPLETE, which counts members against the roster, so an
  understated task count cannot yield a PASS.

Run time (read 3's estimate): the main pass reads about 46 GB (products hashed twice), which needs about 39 MB/s
inside the 30-min debug limit. pscratch does far more on a healthy day, but no production margin has been measured.
A TIMEOUT is a refusal with evidence (the job log, an incomplete out/), never a wrong verdict.

## Read 4 (codex-school gpt-6.2-sol, medium, at 2df006de): NOT GO-READY. Dispositions

Fixed:
- the login's relock is decided by the root's mode bits (`stat -c %a & 0222`), not by `-w`. It is disarmed only once
  the mode shows no write bit, and the log line comes after the relock;
- a cluster-suffixed reply also clears the name-based cancel, so no same-name local job can be hit;
- the held-job read-back requires each key (JobId, TresPerNode, JobState, Reason, JobName, Account, QOS, TimeLimit,
  NumNodes) to appear exactly once in the record, so a free-text field cannot supply a token. A real committed
  `scontrol show job` record (ibub run 61924744) shows each of these keys at most once;
- `guard.json` is published atomically: a temporary name, fsync, one rename, never over an existing report, and only
  into an `out/` this run created. The exit is computed before any diagnostic, every print is guarded, and the
  streams are flushed before `os._exit`, so a lost reader cannot turn exit 2 into 120 (checked with a closed pipe);
- the fetch treats a stat failure as "absent" only when the message ENDS in ENOENT's text;
- the filler refuses a carriage return in any bound file, from the same buffers it hashes.

Accepted residuals added above: the login's python checks under site start-up; a forged but self-consistent
preflight.

## Read 5 (codex-school gpt-6.2-sol, high, at ec28f8de): NOT GO-READY (one MAJOR). Dispositions

Fixed:
- **the GPU gate (MAJOR):** a record without `TresPerNode` whose Comment carried the token could pass. The read-back
  now refuses any record that carries a `Comment`, `AdminComment` or `SystemComment` field: this package never sets
  one, and the real committed record (ibub run 61924744) shows none when unset. It also still requires
  `TresPerNode=gres/gpu:4` exactly once. The remaining fields are this package's own job name (regex-bound) and
  paths (built from regex-bound names);
- only a well-formed cluster-suffixed reply (`<id>;<cluster>`) clears the name-based cancel; any other malformed
  reply keeps it;
- the report's temporary file is removed only if this run created it; the no-overwrite check runs just before the
  rename (one writer per VDIR, stated in the guard's docstring);
- the argv-mismatch diagnosis goes through the guarded writer (it is also in `guard.json` as `argv_mismatch`);
  argparse usage errors pass through the same flush-and-exit path.

Accepted: a job log that vanishes between the fetch's glob and its read is omitted silently. The fetch runs after
the job has ENDED, when nothing writes VDIR.

## Read 6 (codex-school gpt-6.2-sol, medium, at 79337896): NOT GO-READY (the read-5 MAJOR PARTIAL). Dispositions

- **The GPU gate:** Slurm's free-text `Extra` field could also carry the token. `Extra`, `Container` and
  `ContainerID` are now refused alongside the three comment fields. Accepted residual (corrected in read 7 below): a free-text field this
  package never sets carrying `TresPerNode=gres/gpu:4`. The GPU request itself is the bound
  sbatch argv (`--gpus-per-node=4` in `SB`); the read-back confirms it, it does not create it. Read 6 confirmed from
  Slurm 25.11.8's source that the ordinary held record for this exact submission carries `TresPerNode=gres/gpu:4`
  and no comment field, so the rule does not refuse a real job.
- **The malformed-reply message:** a well-formed `<id>;<cluster>` reply gets the manual-cancel instruction; any other
  malformed reply says the name-based cancel runs.
- **The report race:** accepted. The no-overwrite check precedes the write, and only one writer exists per VDIR.
- The temporary-file ownership and the guarded diagnostics and argparse exit are CLOSED.

## Read 7 (codex-school2 gpt-6.2-sol, medium, at 52e3e1c9): NOT GO-READY (the GPU read-back still PARTIAL)

codex-school ran out of credits at 05:53Z before producing a report. Read 7 ran on codex-school2 with the same
packet, model and effort.

- **The GPU read-back:** a denylist cannot close this: read 7 put the token in `WorkDir` or `StdIn`. The read-back now
  PARSES the record instead of searching it:
  - a line that starts with a whole-line free-text field (`Command`, `SubmitLine`, `WorkDir`, `StdIn`, `StdOut`,
    `StdErr`) never enters the token parse, and only `SubmitLine` may hold whitespace;
  - every other line is split into `Key=value` tokens; a comment-type field (`Comment`, `AdminComment`,
    `SystemComment`, `Extra`, `Container`, `ContainerID`) or a whole-line field inside a token line refuses;
  - JobId, TresPerNode, JobState, Reason, JobName, Account, QOS, TimeLimit and NumNodes must each occur exactly once,
    and each is compared by exact value; an `ArrayJobId` or `ArrayTaskId` refuses.

  Tested with the real `jobcheck` function on fixtures built from the real committed ibub record (61924744), with a
  stubbed `scontrol`. The held 4-GPU record (including a bare `NtasksPerTRES:0` token, which yields no key) passes.
  The token in WorkDir (with or without a space), in StdIn, Comment or Extra, a two-GPU request with the token in a
  Comment, a duplicate TresPerNode and an array record all stop.
- **Correction to read 6's residual:** it said only an admin could set such a field. That was wrong: the job owner
  can update a pending job. The residual is now narrower: a whole line forged by a NEWLINE written into a field of
  this job. That takes an `scontrol update` on this account's own held job in the seconds between `sbatch` and the
  read-back, or an admin. The GPU request itself is the bound sbatch argv (`--gpus-per-node=4`).
- No committed receipt shows Slurm's `--json` output on Perlmutter, so a JSON read-back would rest on a
  premise with no receipt behind it; the line parse uses only shapes seen in a real committed record.
  Search: (scontrol|squeue|sacct)...--json in *.sh/*.py, and "tres_per_node" anywhere: no hits @ 52e3e1c96edf954a2b35533d06281590ab703d46
## Read 8 (codex-school2 gpt-6.2-sol, medium, at 82cc9d39): NOT GO-READY (the GPU read-back still PARTIAL)

The first attempt was refused by the reader service's content filter ("flagged for possible cybersecurity risk") and
produced no report. The retry used the same packet, model, effort and questions in plain code-review wording
(read-r8/reader.txt).

- **The GPU read-back, scoped:** read 8 put the token in `MailUser`, a field the job owner may set and that Slurm prints
  inline next to `MailType`. Slurm's text record cannot be parsed unambiguously against a value the job owner chose.
  A check against the job owner is also not the read-back's purpose. Whoever can set this job's `MailUser` (this
  account, or an admin) can also change its GPU request with `scontrol update` after the release while the job is still pending, or
  submit any job at all. So no pre-release read-back can be a boundary against the account holder.

  The read-back checks what Slurm made of the BOUND submission: id, GPUs per node, held state, name, account, QOS,
  time limit, node count, not an array. Every field this package leaves to Slurm is assumed to keep the value Slurm or the site's submission policy
  gives it at submission. The
  accepted residual is therefore: a text field of this job, set by this account or an admin between `sbatch` and the
  read-back, imitating a checked field. That covers MailUser, a newline in any text field, and anything similar.
  The read-6 and read-7 wording above is superseded by this.
- **The working directory** is now explicit: `--chdir "$VDIR"`, with VDIR required to be a plain absolute path
  (`^/[A-Za-z0-9_./-]+$`) before the submission. This closes read 8's submission-time route through an implicit
  current directory, and its MINOR about a WorkDir containing a space.
- Read 8 confirmed from Slurm 25.11.8's source that the parser accepts the ordinary held record for this submission,
  and that a refused sentinel returns 2.

- **eav139's guard tests (55, macOS; 2 Linux-only skips):** its finding 1 is fixed: a hook registered earlier that
  raises on the sentinel event now gives exit 2 (refused), not an uncaught traceback.

## Read 9 (codex-school2 gpt-6.2-sol, medium, at 25cbd918): GO-READY

- The GPU check is ACCEPTED under the read-8 scope. `--chdir` is correct: Slurm starts the script in the existing
  VDIR, and the script's own `cd "$VDIR"` enters it again.
- The MINOR ("after the release" needs "while the job is still pending") and the NIT (defaults are an assumption
  about the submission environment, including site policy) are applied above.

## The second-reader mode (§7 item 2 on a verified class; LR, 2026-12-11)

**What and why.**
- The §7 second reader (`../second-reader-20261211/second_reader.py`) runs on a class that this package already
  verified.
- On the universes class it gives an independent second verdict, beside the class verifier's PASS: job 63000716,
  fetch 140d8e84, the director's ruling ee2f4ed5.
- The interface was agreed by ibu-chi (owner of this package) and LR. The director approved it as plan rev 2.
- It is ONE new job at a new M with an extended bound set, so it needs its own GO, cov2d fence and window.
- The verify mode's behavior does not change. Its tests (`tests/test_verify_guard.py`, `tests/test_scripts_verify.py`)
  pass unchanged. One shared prerequisite is new: the bound set (both modes) now includes `second_reader.py` and
  `h2_definition.json`, so a verify submission also refuses if either is missing or drifted in the clone. Both are
  tracked at M, so this refuses only a clone that is not at M (first read, finding 8: documented, not split).

**The chain.**
- connect: `connect_verify.sh <sha> <token> second-reader <M'> <class> <PW name> <earlier VDIR> <manifest sha256>
  <table file name> <table sha256> [--check-only]`.
- login: `bash -s <M'> second-reader …`.
- job: `sbatch_verify.sh <PW> <M'> <class> <VDIR> second-reader <earlier VDIR> <manifest sha256> <table> <table
  sha256>`.
- guard: `verify_guard.py … --mode second-reader --manifest <PW>/<earlier VDIR>/out/class-manifest.tsv
  --expect-manifest-sha256 … --table <PW>/first/table/<table> --expect-table-sha256 …`.
- Each layer checks the arguments by shape. The guard checks the files themselves.

**The guard, in order** (verify_guard.py's docstring, "--mode second-reader"):
1. **The lock scope.** An earlier verification locked every PW entry except its own VDIR (lock() skips only the
   current VDIR). That earlier VDIR stays writable, and so does its `deploy/wrapper` clone. This run's lock
   therefore changes the entries inside it, and that is expected. The scope is judged inside lock(), after its
   listing pass and BEFORE any chmod (first read, finding 3), through the `LOCK_SCOPE` hook. An EARLIER VDIR is a
   real directory (lstat) directly in the PW, named `verify-<UTC>`, whose name sorts before this run's VDIR. Any
   entry with a write bit outside such a dir, the PW root included, means the PW was unlocked: the run refuses with
   exit 2 and nothing is changed, so a retry refuses again. (ibu-chi's first form, "assert write_lock_changed ==
   0", would refuse every honest run.)
2. **The pinned inputs.** They are checked after lock + census, so the lock and the census cover them to the end:
   - the manifest is `<PW>/<earlier verify-UTC>/out/class-manifest.tsv`, never this run's VDIR;
   - the table is `<PW>/first/table/<name>.table.npz`;
   - each has no symlinked component, is a regular file with one link, and matches the GO's sha256 (hashed via
     O_NOFOLLOW).
3. **The reader runs in-process under the same hook.** Its argv is fixed: `--manifest M --expect-manifest-sha256 S
   --root PW --kind A --definition <clone>/nd-unfolding/pv-ladder/readouts/h2_definition.json --tables T --out
   VDIR/out/second-reader.json --verdicts-only`. Before the call it must match a fixed template (flag order,
   `--kind A`, `--verdicts-only` once and last) and its values must equal those rebuilt from the command line alone
   (`argv_values_ok`), or the run refuses (exit 2; first read, finding 5; read 2). guard.json
   (verify-arrays-guard-second-reader/1) records the argv, both sha256s, the reader's rc, and the lock's changes per
   earlier VDIR.
4. **The record is checked against the argv** (first read, findings 4 to 6). After the second census,
   `second-reader.json` is read once through an O_NOFOLLOW descriptor and must be the record of THIS argv: schema
   `ensemble-second-reader/1 class`; manifest path and sha256; root; kind A; the definition path; values omitted;
   every table entry the GO's table path with the GO's sha256, exactly one on a pass; pass, failed and n_members
   consistent with the members and with the reader's rc; the members exactly the pinned manifest's member column
   (taken from the bytes the guard hashed), n_members an int. The open is identity-checked (fstat vs lstat).
   `second_reader.load_npz` hashes the bytes it parses, so the GO table digest is checked on the parsed bytes: wrong
   bytes can never PASS. Any problem is recorded (`second_reader_json_problem`) and contributes exit 2 (a reader
   exit 1 stays 3, flagged); it never masks a census 5.
- **Exits:**
  - 0: the reader passed every member and wrote a record that passes step 4;
  - 3: the reader reported a failed or refused member or class;
  - 2: any other result;
  - 4 and 5: as in the verify mode.

**The login.**
- Before the mkdir: the earlier VDIR, its `out/`, `first/` and `first/table/` must be plain directories, and the
  manifest and the table plain single-link files. The manifest must have the GO's sha256.
- These checks run before the mkdir so that a refusal leaves no new directory in the PW. ibu-chi's copy list pins
  the exact skipped VDIR names.
- The job is `ensvrfy_sr`, inside cov2d's ensvrfy* ACK. It runs on m3246_g, gpu_debug, TL 00:30:00, one node.
- The fetch adds `out/second-reader.json` (verdicts only) to its FILE list.

**For the universes class:**
- PW `ensemble-arraysa-universes-20261211T033148Z`;
- earlier VDIR `verify-20261211T071438Z`;
- manifest sha256 `f05244e39a20eee3a852a666b795cd49e14cead5dbfeff1bccc3979fd46e807c` (the 140d8e84 fetch, s.out
  l.13);
- table `of_inputs_5d.table.npz`, sha256 `217e3d38ba93dfe5b39ec3dc923fc7ab416a5d7fbf7085121fab1b747cb4a16b`
  (`../arrays-a-run-20261211/fetch-20261211T051000Z/s.out` l.275), 1,215,420,643 B (l.17195).

**Expected cost.** Job 1's guard read about 46 GB in 163 s. The reader reads under 23 GB plus the table, so expect
about 2–3 min against the 30-min TL: at most 0.5 GPU node-h reserved, about 0.05–0.1 used.

**Two conditions from the director (2026-12-11).**
- (1) This job and ibu-chi's copy LIST must never be live together on this PW. cov2d's fence sequences them.
  - The zero-change order is the copy LIST first, then this job.
  - If this job goes first, its new VDIR name (from its SUBMITTED line) must join the copy row's pinned skip names.
- (2) Because this touches the bound verify_guard.py, eav139's suite and mutants run at this head. The first read
  is HIGH.

**Tests and mutants (this mode).**
- `tests/test_verify_guard_second_reader.py`: 43 tests (29 before the first read, 38 at read 2, 42 at read 3). They include the REAL second_reader.py on a fixture PW
  written by the reader's own test helper (PASS 2/2; a changed product gives exit 3).
- `tests/test_scripts_second_reader.py`: 14 tests, on the real text of the login, sbatch and connect blocks.
- `tests/mutants_verify_guard_second_reader.py`: 31 guard mutants.
  - Run at 0c2f4ac9: 27 killed, 1 expected survivor, 3 gaps. The gaps were closed by tests at 58fbef49, where the
    recheck killed 3 of 3.
  - The expected survivor is O_NOFOLLOW: the lstat walk refuses a symlink first.
  - Receipts: `tests/mutants-sr-guard-*.tsv`.
  - Since then (eb3485c2 onward), on ibu-chi's review of 6b4acc68:
    - eav139's anchors are restored verbatim, so its 103 guard mutants apply again;
    - the inputs are opened O_NONBLOCK with an fstat identity check (NIT 2);
    - the H2 definition gets an lstat walk (NIT 3).
    - Mutants were added for each change: 35 in all, the fstat identity one an expected race-only survivor.
    - The full re-run receipt is `tests/mutants-sr-guard-results-20261211-rerun.tsv`.
  - After the first read: 55 mutants. The two race-only survivors are now killed by in-process tests that observe
    the open flags and feed a different fstat identity. One expected survivor is declared:
    argv-template-call-dropped, reachable only through a second fault in reader_argv. The receipt is
    `tests/mutants-sr-guard-results-20261211-read1.tsv` (at 2b001f59: 52 killed, 1 expected, 2 gaps in the argv
    template's unit cases, closed by sharper cases).
  - After read 3: 65 mutants (63 after read 2); two declared survivors (argv-template-call-dropped, argv-values-call-dropped: each
    reachable only through a second fault in reader_argv; both functions are tested directly). Receipt
    `tests/mutants-sr-guard-results-20261211-read3.tsv`: at 86181374 (the code of the final head), 65 mutants, 63
    killed, 2 expected, 0 gaps. A b1dffac8 run was stopped at 48/63 when read 3 changed the code; it found one gap
    (argv-template-last-unchecked), closed by a test before the final run. It is not committed.
- `tests/mutants_scripts_second_reader.py`: the shell mutants (receipt `tests/mutants-sr-scripts-*.tsv`).
- **Condition (2) at the final head (eav139, ff17fe24):** all four suites OK; guard mutants 103 → 95 killed,
  8 expected, 0 gaps; script mutants 30 → 27 killed, 3 expected, 0 gaps. Receipt `tests/eav139-final-head-20261211.txt`.

### Second-reader read 1 (codex-school2 gpt-6.2-sol, high, at e69d965f): NO-GO (5 blockers). Dispositions

The verbatim report is `read-sr1/report.txt`, and the reader and packet are in `read-sr1/reader.txt`. codex-school
was out of credits, so the read ran on codex-school2. Each finding was checked against the code first.

1. **Network open in the hook (BLOCKER as filed): PRE-EXISTING, not fixed here.** The guard's charter is write
   confinement (§"Write confinement"). It never claimed network isolation, and the verify mode, read 9 times,
   behaves the same. My read prompt said "no-network", which was my error in the premise, not the guard's claim.
   Network does not change the census or the verdict. Raised to the director as a scope question for both modes.
2. **The census skips the whole new VDIR (BLOCKER as filed): PRE-EXISTING.** The same holds in the verify mode
   (deploy/, job/ and login.log live there). The documented backstop for unaudited routes (`os.mkfifo`) is the
   census of the PW; the VDIR is the job's own scratch. Not fixed here; raised with 1.
3. **The lock changes before the scope decision: FIXED.** See step 1 above. The attribution is tightened
   (directory, earlier name). The pathname chmod after lstat is pre-existing lock() behavior (eav139), unchanged.
4. **The table digest is checked on another read: FIXED by step 4.** The GO digest is now checked on the bytes the
   reader parsed. Also, both inputs lie under this run's lock and census: the earlier VDIR is relocked by this
   run's lock.
5. **No independent argv check: FIXED** (the template before the call, the record after it).
6. **Report presence is enough / lookup can mask 5: FIXED** (step 4; one guarded read).
7. **A login FIFO swap can stall the login: ACCEPTED.** The pre-mkdir check refuses a non-regular manifest first,
   and only a swap in the gap stalls, bounded by the launcher's timeout (1500 s). Nothing is written, since it is
   before the mkdir.
8. **Verify depends on the reader's assets: DOCUMENTED** (above).
9. **The survivors are testable: FIXED** (Units tests; mutants input-nonblock-dropped and lock-scope-judged-after-chmod
   added; census-failure handling is covered by test_a_census_stop_is_not_masked_by_a_bad_record).
10. **The reader source pin ends before import: PRE-EXISTING.** The verifier is loaded the same way from the same
    clone. Raised with 1.

### Second-reader read 2 (codex-school2 gpt-6.2-sol, medium, at 2b001f59): NO-GO (2 residuals). Dispositions

Verbatim: `read-sr2/report.txt`. Read 2 agreed 1, 2 and 10 are PRE-EXISTING (ibu-chi agrees; a separate verify-mode
change at a new M), and CLOSED 7 and 8.
- **5, 6, 9 PARTIAL: CLOSED here.** argv values rebuilt from the command line (`argv_values_ok`); the member roster
  from the pinned manifest's hashed bytes; n_members an int, not a bool; a refused class needs a string reason; the
  record's open is fstat identity-checked (read 2's new SHOULD-FIX); a CensusError in the second census is tested
  (exit 5); the argv-template unit cases sharpened. The README NIT (invalid record "contributes" 2) is applied.
- **R3, the lock's pathname chmod after lstat (residual of 3): TO THE DIRECTOR.** lock() is eav139's code, shared
  with the verify mode; second-reader mode newly applies it to the writable earlier VDIR. A swap needs a concurrent
  writer in the PW during the lock pass, which condition (1) and cov2d's fence exclude. The fix (fd-based fchmod
  with identity checks) belongs to the verify-mode change above.
- **R4, the reader reopening the table (residual of 4): TO THE DIRECTOR.** Wrong bytes can reach np.load
  (allow_pickle=False) but cannot PASS (step 4). The fix needs second_reader.py to check the digest before parsing,
  but its sha 234fff20 is pinned by fetch_control.sh and validated by the D3 positive control on real data.

**The director's ruling (director-bailey, 2026-12-11; received by LR before 10:01Z): R3 and R4 ACCEPTED for this single run.**
- R3 falls under the race class: condition (1) and cov2d's fence exclude any concurrent writer.
- R4 fails CLOSED: wrong bytes cannot PASS, because the parsed-bytes sha must equal the GO's. Keeping second_reader.py
  at 234fff20, with its D3 positive-control link, is the right trade.
- Items (1), (2) and (10), plus R3's fd-based fchmod, go on the verify package's post-run fix list (owner ibu-chi).
  They are NOT part of this PR.

### Second-reader read 3 (codex-school gpt-6.2-sol, medium, scoped to 2b001f59..b1dffac8): NO-GO (1 blocker). Dispositions

Verbatim: `read-sr3/report.txt`. The director's rule: no read 3 if nothing in the code changed after read 2;
otherwise one MEDIUM read scoped to that diff. This is that read.
- **BLOCKER: a GO-digest manifest that is not UTF-8 turned the reader's class refusal (3) into a guard refusal
  (2): FIXED.** The roster becomes "unavailable" (`[None]`) and the reader runs and refuses the class (exit 3). Any
  full member record is then rejected (contributes 2). Test:
  test_a_non_utf8_manifest_lets_the_reader_refuse_the_class. This cannot arise for this GO's manifest (f05244e3
  parsed in job 63000716), but the exit is now right.
- **SHOULD-FIX: argv_values_ok resolved PW and VDIR a second time: FIXED.** It takes run()'s single resolution.
- **NIT: an fstat exception leaked the record's descriptor: FIXED** (fdopen owns it before fstat).
- **NIT: the CensusError test depends on permissions: ACCEPTED.** The runner is unprivileged macOS; the test
  asserts census_error is set and census_after absent, so a privileged runner would fail it loudly, never pass it
  silently.
- Read 3 confirmed that the roster check matches the real reader's member keys, and that MANIFEST_MEMBERS is fresh
  on every path to report_problem.

## The ll5d-rerun mode (the LL5D rerun set's class verdict; LR, 2026-12-11)

**What and why.**
- ll5d-launch's `run_ll5d_launch.class_gate` reads `rerun_class_pass`: a committed `ensemble-ll5d-class/1` record
  with verdict PASS for set rerun, on the launch's table, producer and code. Its producer is
  `../ll5d-class-verify-20261211/verify_ll5d_class.py`. It runs `ensemble_class_verify.main` once for each of the
  three roster classes the set spans (LL5D toys 1200, LL5D null roles 454, LL5D extras 8; 1662 in all), and it
  re-reads each member's C-RERUN result.
- The director confirmed its scope and chose run option (a) on 2026-12-11: "an ll5d-rerun mode in verify-arrays.
  It's one reviewed launcher, the ensvrfy family, and the re-pin of connect_verify is expected."
- It is ONE new job at a new M with an extended bound set (`verify_ll5d_class.py` joins it). It needs its own GO,
  cov2d fence and window.
- The verify and second-reader modes behave as before. Their tests pass unchanged. The bound set now also holds
  `verify_ll5d_class.py`, so every mode refuses a clone where that file is missing or has drifted. It is tracked at
  M.

**The chain.**
- connect: `connect_verify.sh <sha> <token> ll5d-rerun <M'> <PW name> <plan sha256> [--check-only]`. Fetch now also
  accepts an `ensemble-ll5d-rerun-<UTC>` PW name.
- login: `bash -s <M'> ll5d-rerun rerun <PW name> <plan sha256>`.
- job: `sbatch_verify.sh <PW> <M'> rerun <VDIR> ll5d-rerun <plan sha256>`.
- guard: `verify_guard.py --pw PW --class rerun --vdir VDIR --mode ll5d-rerun --expect-plan-sha256 <plan sha256>`.
- `<plan sha256>` is the sha256 of the committed submit plan, named in the GO.

**The login's changes** (the other gates are as in verify mode):
- The PW is `$P/ensemble-ll5d-rerun-<UTC>` and the set must be `rerun`.
- Its three jobs are ll5d_login.sh's `ensll5d_rerun_first`, `ensll5d_rerun_main` and `ensll5d_rerun_repeat`. All
  must have ended and be accounted in sacct, with main and repeat showing exactly the tasks `0..n_tasks-1` from the
  preflight.
- The preflight record has no class field. It must be an `ensemble-ll5d-run/1` PASS of set rerun whose
  `plan.sha256` is the GO's, with a consistent `plan_summary.n_tasks`. arrays-a's 1000-task cap does not apply:
  run_ll5d_launch derives n_tasks from the table with no cap (1662 tasks at one member per task). Verify mode keeps
  the cap.
- The job is `ensvrfy_l5r`, and SUBMITTED reads `SUBMITTED ll5d-rerun=<id> …`.

**The guard** (verify_guard.py's docstring, "--mode ll5d-rerun"):
- Only this mode takes an `ensemble-ll5d-rerun-<UTC>` PW, and this mode takes no other kind.
- The lock, the census, the hook, the atomic guard.json and the exit rules are those of verify mode.
- The callee runs in process with a fixed argv: `--pw PW --expect-plan-sha256 SHA --out VDIR/out/ll5d`. The class
  verifier is loaded first, inside the load window, so numpy's single `ctypes.dlopen(None)` happens there. The
  callee's own load of that module then runs from the import cache.
- After the second census, `out/ll5d/ll5d-class.json` is read once (O_NOFOLLOW, one link, the same inode as its
  lstat) and must be the record of that argv. Its checks:
  - its bytes are the ones the callee wrote in this process: the sha256 and path in the verifier module's `WRITTEN`,
    which `run` fills from `write_x` (a well-formed record another process put there is refused);
  - schema `ensemble-ll5d-class/1` and set rerun;
  - a verdict that agrees with the return code (PASS with 0; INCOMPLETE or FAIL with 3);
  - the GO's plan sha256 and this PW's name;
  - the callee's own SCOPE_LIMIT line;
  - a 64-hex `table_sha256`, a 40-hex `producer_commit`, and a non-empty `code` whose values are all 64-hex (the
    three fields `run_ll5d_launch.class_gate` compares);
  - exactly the three classes, with each class's manifest, repeats and report sha256 re-hashed from
    `out/ll5d/<slug>/`.
- guard.json (`verify-arrays-guard-ll5d-rerun/1`) records the argv, the callee's return code, and the sha256 of
  ll5d-class.json.
- Exit 0 means PASS. 3 means INCOMPLETE or FAIL. 2 is a refusal, an exception or an invalid record. 4 and 5 are as
  in verify mode.

**The scope limit.** It is printed by the callee and kept in ll5d-class.json:
"SCOPE: C-UNION (a)/(b) and C-IDX are writer- and driver-attested, not re-derived ((B) stores no rows column);
C-LINK is recomputed by the class verifier; C-RERUN results are re-read and bound here."

**Account.** As in verify mode: one GPU node of m3246_g, QOS debug, TL 00:30:00, 0.5 node-h at most.
- Measured basis: the universes verification (job 63000716, fetch `../verify-arrays-run-20261211/fetch-20261211T074107Z/`)
  took 167 s and locked 81,105 entries.
- The LL5D references total 0.50 GB (RELEASE-MANIFEST's `bytes` for the three LL5D classes). Hashing is therefore
  small next to the census.
- An LL5D PW's entry count is an estimate, not a measurement: the deploy clone plus about ten entries per member.
  That is expected to be the same order as the universes PW.

**Open before a GO** (each a premise without real-input evidence yet; ll5d-rerun read 1, finding 9, kept all three
and extended them):
1. **The real-input test.** The director asked for a test that parses the committed fetch OUT of ens-build's LL5D
   re-smoke 2 (launch-run.json fields, the rerun layout, the `<step>.jobid` files). It must fail if a field the
   class verdict relies on is absent or renamed. It must also check, on those real records, the sacct rows the
   login accounts (names, task rows), the filled plan's sha256, and its packing (`members_per_task`, `n_tasks`). No
   such OUT is on main as of this commit. The test lands when it is committed.
2. **Hard links in an LL5D PW.** The lock refuses a file with more than one link (exit 2, nothing changed). The
   universes PW had none. The check is the link count of every entry in the lock's whole scope (the PW, its
   deploy clone included), not only the records the verifier reads. Whether an LL5D PW has any is not yet observed.
3. **The committed ref, through class_gate.** class_gate reads ll5d-class.json from a commit. The fetch prints its
   FILE section (sha256, bytes, content). The committed copy must be cut from that section by its byte count and
   re-hash to both the section's sha256 and guard.json's `ll5d_class_sha256`. Then `class_gate` must accept it on
   the intended `new` deploy, with the table sha256 and code digests computed independently from that deploy.
   That extraction step is not written yet.

**Tests.** `tests/test_verify_guard_ll5d.py` has 30 cases:
- stub-callee cases: the clean path, every return code, each planted record fault, writes and ctypes blocked, a
  planted guard.json, and the usage and PW-name refusals;
- in-process unit tests of `read_plain`, `exit_code_l5` and `ll5d_problem`;
- two REAL-callee cases. These run the real `verify_ll5d_class.py`, `ensemble_class_verify.py` and
  `ensemble_common.py` under the guard, on test_verify_ll5d_class's production-PW fixture: a PASS, and the callee's
  own refusal of a wrong plan sha. The one changed byte range is the class verifier's ROSTER_SHA line in the sandbox
  copy, set to the fixture roster's digest.

`tests/test_scripts_ll5d.py` has 26 cases. They run the shipped text cut from the four scripts: the arguments and PW
names, the preflight's inline python (schema, set, plan, the task cap per mode), the sacct accounting, the job name
and sbatch arguments, the guard arguments, the remote command, fetch's name rule, and fetch's real FILE loop over a
planted LL5D VDIR (each class file printed once with its own sha256 and bytes; a hard-linked one SKIPPED). Mutants: `tests/mutants_verify_guard_ll5d.py` and
`tests/mutants_scripts_ll5d.py`, with results under `tests/`.


### ll5d-rerun read 1 (codex-school2 gpt-6.2-sol, high, at 84ee6718): NOT GO-READY (4 blockers). Dispositions

The read is committed verbatim in `read-l5r1/` (report.txt, prompt.txt, reader.txt). File names below are in the
two packages: this one and `../ll5d-class-verify-20261211/`.

1. **BLOCKER, C-RERUN binding: symlinked parents, the Slurm ids.** FIXED in verify_ll5d_class.py.
   - Every record, table and plan must be a path inside the PW with no `..` and no symlink at any component below
     the PW root (`below`).
   - The three `<step>.jobid` files must hold distinct decimal ids. The first record's `slurm_job` and every main
     and repeat record's `array_job` must be those ids.
   - Not fixable here (RESIDUE): a digest of the driver's own attestation. The verifier cannot add one to records
     the driver already wrote.
2. **BLOCKER, C-SAMECODE accepts an omission.** FIXED. The side code must hold every SIDE_REQUIRED file (the six
   ens_capture keys). The files both sets name must include SHARED_REQUIRED (the four nd-unfolding/ensemble files
   the driver's CODE_FILES name). Before, only a mismatch failed.
3. **BLOCKER, the guard accepts a substituted record.** PARTLY FIXED. `ll5d_problem` now also requires a 40-hex
   producer_commit and 64-hex code values, the fields class_gate compares. RESIDUE: a writer racing between the
   callee's return and the guard's read is the class of the earlier PRE-EXISTING-AGREED census finding (the census
   excludes VDIR). The guard's single read, inode match and re-hash of each class file bound what it records.
4. **BLOCKER, a record that contradicts itself.** FIXED. A main record's attempts must be exactly its members, each
   naming itself, and `pass_all` must be exactly "every attempt rc 0 with verdict PASS" (run_members' rule). A repeat
   record must be `pass_all`, its attempt and `c_repeat.attempts` exactly the witness, and the attempt itself
   driver-attested. Each case refuses.
5. **MAJOR, zero members read as FAIL.** FIXED. With no member in any class there is no side code to compare. That
   is INCOMPLETE (members missing), not a C-SAMECODE failure. An observed code disagreement still fails.
6. **MAJOR, the login caps tasks at 1000.** FIXED. In ll5d-rerun mode the cap is gone (the driver sets none) and
   the preflight's schema must be `ensemble-ll5d-run/1`. Verify mode keeps the cap.
7. **MAJOR, plain-file reads.** FIXED in the verifier: O_NONBLOCK with O_NOFOLLOW, then fstat for a regular file,
   so a FIFO refuses without blocking (tested under an alarm). RESIDUE: fetch's check-then-read by pathname is
   inherited from arrays-a's fetch. A file swapped between the header and the `cat` shows on the laptop: the
   extraction (Open item 3) re-hashes each section's bytes against its header sha256, and the class files against
   the digests in ll5d-class.json.
8. **MAJOR, tests miss the handoff.**
   - FIXED: class_gate is now tested without a mock, on a wrapper holding the driver's CODE_FILES. It refuses a
     changed byte, another producer and another table.
   - FIXED: the fixture's launch code is `run_ll5d_launch.code_digests` itself.
   - FIXED: a constants test ties XTRUE_ROLES, the controls, the product pattern and the hex pattern to the driver,
     ens_ll5d_b and make_launch_tables.
   - FIXED: fetch's FILE loop is run for real.
   - RESIDUE: the whole fetch needs GNU find, so it is still not run here. The C-RERUN and C-REPEAT records stay
     hand-built until the real-input test (Open item 1) replaces them with driver-emitted ones.
9. **MAJOR, the Open items.** KEPT and EXTENDED as finding 9 asks: sacct rows, plan digest and packing; link counts
   across the whole lock scope; extraction through class_gate on the `new` deploy.


### ll5d-rerun read 2 (codex-school2 gpt-6.2-sol, high, at 3e2ebd0f): NOT GO-READY (no new BLOCKER or MAJOR). Dispositions

Committed verbatim in `read-l5r2/`. A gap-closure read of read 1: findings 2, 5, 6 and 9 CLOSED; 1, 3, 4, 7 and 8
PARTIAL; one NEW MINOR. Under ops' E06 rule, the next read is a scoped HIGH and the LAST for this PR.

- **1 (PARTIAL): Slurm binding and the path walk.**
  - RESIDUE, the job ids: login checks the three ids it read in sacct, and the verifier re-reads the `.jobid`
    files later. Between the two, only ll5d_login.sh's own ended jobs have written the PW. From the guard's lock
    on, the PW is write-locked (lock() clears write bits on every entry outside VDIR), so the files cannot change
    while the verifier runs.
  - RESIDUE, the walk: `below` lstats the components, then opens by pathname. Under the guard the components sit
    in write-locked directories, so no entry can be renamed or replaced between the two. The standalone CLI has
    no lock; it is a laptop and test tool, not the production path.
  - The comparator digest: the reader agrees it is correctly bounded driver residue.
- **3 (PARTIAL → FIXED): substituted guard output.** The verifier module now records `WRITTEN` (the record's path
  and `write_x`'s sha256 of the bytes). The guard captures that dict when it loads the module. `ll5d_problem`
  refuses a record whose bytes or path differ: a substitution, a missing WRITTEN, another path. The class-file
  digests inside the record are then the verifier's own, and the guard re-hashes each class file against them.
  Tests: the stub cases `substitute`, `no_written`, `written_path`; the real-callee PASS under the guard. Mutants:
  l5-written-unchecked, l5-written-path-unchecked, l5-written-not-captured, written record not kept.
- **4 (PARTIAL → FIXED): the c_repeat row.** The witness's own `c_repeat.attempts` row (run_pilot.c_repeat's) must
  have `pass` true and `jobs` equal to the main and repeat records' own `slurm_job`. Before, only its key was
  checked. Tests: pass false, null and absent; other jobs. Two mutants.
- **7 (PARTIAL): fetch.** RESIDUE as dispositioned in read 1 (inherited from arrays-a). The reader's added worry, a
  FIFO swapped in before the `cat`, is bounded: connect runs the fetch under `timeout -k 10 900`, and the
  laptop's extraction re-hashes each section against its header.
- **8 (PARTIAL).**
  - FIXED: the required lists are now pinned exactly. SIDE_REQUIRED must equal the keys the wrapper's
    code_digests writes, and SHARED_REQUIRED the driver's nd-unfolding/ensemble CODE_FILES. Both are also pinned
    as literals, so a shared omission or a shrunk list fails.
  - RESIDUE until real inputs: the hand-built C-RERUN and C-REPEAT records (Open item 1); the sbatch and
    publication script tests, which cut text rather than run the scripts end to end (a full run needs NERSC's
    sbatch and the clone); the whole fetch on a GNU host.
- **NEW 1 (MINOR) → FIXED: an ancestor symlink.** `main` canonicalizes the PW once (`os.path.realpath`), as
  run_ll5d_launch resolves the PW and records resolved table and plan paths. `below` still refuses any symlink
  below the PW root. The test fixture now writes canonical paths as the driver does. A new test passes `--pw`
  through a symlinked ancestor. Mutant: pw not canonical in main.


### ll5d-rerun read 3 (codex-school2 gpt-6.2-sol, high, scoped to 3e2ebd0f..3432ea2a): GO-READY. Disposition

Committed verbatim in `read-l5r3/`. The last read for this PR (ops' E06 rule). Items 1, 2, 4 and 6 CLOSED; 3 and 5
PARTIAL, through finding 1 and the stated residue bounds (which the reader confirmed true from the code).
- **Finding 1 (MINOR) → FIXED, with no new read (E06):** the standalone CLI resolved a `--pw` that was itself a symlink,
  so an earlier PW name pointing at a complete PW from the same plan could PASS that other PW. `main` now refuses a
  symlinked `--pw` before resolving it, as verify_guard.py already did; an ancestor symlink still resolves. Test:
  test_main_refuses_a_pw_that_is_itself_a_symlink. Mutant: symlinked pw leaf followed.
- **A mutant survivor at 3432ea2a, closed with it:** `c_repeat attempts unchecked` (72 of 73 killed). The new row check
  refuses a wrong key; an EXTRA row beside the witness's reaches only the keys check, so the new test plants one:
  test_a_c_repeat_with_an_extra_row_refuses.


### ll5d-rerun mutation receipts (final head fe3f0fa9)

- Local (macOS, ops' SLOT): `tests/mutants-{scripts_ll5d,scripts_verify,scripts_second_reader,verify_guard_ll5d}-results-20261211-fe3f0fa9.tsv`
  (39/39; 27 + 3 expected; 20/20; 53/53) and `../ll5d-class-verify-20261211/mutation-at-fe3f0fa9.txt` (74/74).
- VM (Linux, `tests/vm-mutants-3432ea2a.txt`): the verify-mode guard set and the second-reader guard set at 3432ea2a,
  whose verify_guard.py and guard runners are byte-identical at fe3f0fa9:
  `tests/mutants-guard-results-20261211-vm-3432ea2a.tsv` (96 killed, 6 expected, 1 gap) and
  `tests/mutants-sr-guard-results-20261211-vm-3432ea2a.tsv` (63 killed, 2 expected, 0 gaps).
- The VM gap and what it showed. The expected-survivor table was written for macOS.
  - `refused-event-dropped:os.chflags` survived on Linux, which has no `os.chflags`: its test skips there. macOS
    kills it (`mutants-guard-results-20261211-full.tsv`).
  - `refused-event-dropped:os.removexattr` was listed as expected with "macOS os has no removexattr". It survived on
    Linux too, where the call exists: the suite planted only setxattr. That gap predates this PR (the census would still see a
    removal through ctime).
  - Fix (verify_guard.py unchanged): `test_an_xattr_removal_is_blocked`; and the table is now platform-aware. The
    setxattr and removexattr entries are expected only where os lacks them, chflags only where os lacks it, and
    close-inherited-bounded only on macOS. A targeted run of those four on both platforms at the fix's head is in
    `tests/platform-mutants-*.txt`.

## The latredump mode (the laterals class from §8 run 3's PW; the director's ruling, 2026-12-11)

The laterals class (C_lat, 10 members) was not made by the (A) arrays. It was captured by the §8 lateral re-dump's
run 3 (`../lateral-redump-20261209/`, README "Run 3 passed"): PW `ensemble-latredump-20261210b`, jobs 62963094
(enslat_dump), 62963095 (enslat_main) and 62963096 (enslat_repeat). Every endpoint passed its (iv) C-BIND and its
C-REPEAT. Its re-unfolds ran under `ensemble_data.py`, so each endpoint's directory has the (A) layout the class
verifier reads, but at `main/<endpoint>` and `repeat/<endpoint>`, not at `<pass>/task-N/<name>`. So this mode keeps
verify mode's guard and verifier, and swaps only the class-manifest hook.

- connect: `connect_verify.sh <sha> <token> latredump <M'> [--check-only]` (class and PW fixed). Fetch also accepts
  the PW name `ensemble-latredump-20261210b`.
- login: `bash -s <M'> latredump laterals ensemble-latredump-20261210b`.
- job: `sbatch_verify.sh /pscratch/sd/j/josephrb/ensemble-latredump-20261210b <M'> laterals <VDIR> latredump`.
- guard: `verify_guard.py --pw PW --class laterals --vdir VDIR --mode latredump`.

**The login**, changed from verify mode:
- The class must be `laterals` and the PW exactly `ensemble-latredump-20261210b`.
- The job ids come from plain, single-link `dump.jobid`, `main.jobid` and `repeat.jobid` (latredump_login.sh writes
  them), and must be run 3's own 62963094, 62963095 and 62963096, in that order (read 1, finding 2). sacct must show exactly one bare row per id (run 3 ran no arrays), named `enslat_dump`, `enslat_main` and
  `enslat_repeat`, and each must be `COMPLETED`. The check was replayed on run 3's real rows (from the committed
  fetch) and on planted cases: a TIMEOUT, an extra row, a missing row, a renamed job and swapped ids all refuse.
- No arrays-a preflight record is read. The hook pins run 3's records instead (below).
- The job is `ensvrfy_lat`, and SUBMITTED reads `SUBMITTED latredump=<id> …`.

**The hook** (`class_manifest_latredump.py`, bound): the PW must resolve to exactly
`/pscratch/sd/j/josephrb/ensemble-latredump-20261210b`. It reads only the driver's records and the endpoint
directories' own records, and every file it reads is pinned to the committed run-3 fetch
(`../lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out`):
- `main/main-run.json`, `repeat/repeat-run.json` and `repeat/c-repeat.json`;
- the table at `deploy/wrapper/.../tables/latredump.json`, at latredump_login.sh's TSPEC sha256;
- each of the 20 endpoint directories' `ensemble_data.done`, `SHA256SUMS` and `run.json` (60 pins, generated from
  the fetch's blocks, each re-hashed).

Each file is read once, through descriptors walked from `/`. Every component of the PW, and of the path below it, is
opened relative to its parent's descriptor (O_DIRECTORY | O_NOFOLLOW), and the leaf O_NOFOLLOW | O_NONBLOCK. So no
symlink at any level, even one swapped in mid-read, is followed. The leaf must be a regular file with one link, and
the bytes hashed are the bytes parsed. Every descriptor taken is closed.

Both run records must be passing passes over that table (as their pscratch path). The C-REPEAT record must pass.
The table must have exactly 10 unique endpoints, and every record must name exactly those. The main and repeat
jobs must be two different named jobs. For each endpoint, in table order:
- both steps rc 0 with (iv) PASS;
- two different named nodes, matching the C-REPEAT row's nodes and jobs;
- a C-REPEAT row that passes;
- each pass's `run.json` names that pass's job (62963095 or 62963096) and the endpoint's node;
- each done marker's side file and column are at the digests C-REPEAT compared bitwise.

It writes one manifest row (member = the table's reference file name, at its pinned sha256, attempt
`main/<endpoint>`) and one witness row (attempt `repeat/<endpoint>`). The files and printed lines are exactly
class_manifest_arrays_a's, so the guard's argv check, the verifier call, guard.json (plus `"mode": "latredump"` and
the hook's path) and the exit codes are verify mode's.

**The guard:** this mode takes only the resolved PW `/pscratch/sd/j/josephrb/ensemble-latredump-20261210b` and
class `laterals`. No other mode takes a PW of that name. Other modes keep their own class rules, so a later laterals
second read is not blocked here.

**Local evidence** (not a substitute for the real run):
- The hook ran on a PW built from run 3's committed records, with its 60 real `run.json`, `ensemble_data.done` and
  `SHA256SUMS` files, all re-hashed against the fetch. Result: 10 members and 10 witnesses, and the manifest's
  (member, reference_sha256) pairs EQUAL the frozen roster's 10 `laterals` rows.
- The guard ran end to end on a mock PW in this mode: hook rc 0, argv check matched, verifier ran, census
  unchanged, nothing blocked. The members failed there only because that mock's products were placeholder bytes.
- The existing suites pass after the change: test_verify_guard 54 (3 skipped), test_scripts_verify 20,
  test_scripts_ll5d 26, test_scripts_second_reader 14, test_verify_guard_ll5d 30, test_verify_guard_second_reader
  43. The new mode's own tests and mutants are tier3-design's.

**Open before a GO:** the verifier's per-member checks have not yet been run on run 3's real products. They run
only on NERSC, and this mode's job is that run. The guard's write lock also locks run 3's PW, which only reads
follow (the copy). <!-- absence-ok: the scope of a pending job (this mode's own run), not a claim that a result does not exist -->

### latredump read 1 (codex-school2 gpt-6.2-sol, high, at 6e1a2bcf): NOT GO-READY. Dispositions

The record is in `read-lat1/`. It confirmed the three record pins, the table path and sha256, the launcher pins and
the connect → login → sbatch → guard argv chain.

1. **BLOCKER, substituted endpoint evidence.** FIXED. Every endpoint directory's done marker, SHA256SUMS and
   run.json is pinned to the fetch (60 pins). Each run.json must name its pass's job and the endpoint's node. The
   markers' side and column digests must equal C-REPEAT's bitwise pairs. Replayed on copies of a PW holding run 3's
   real files: the reader's union-digest edit, a repeat run.json naming the main job, and a done marker copied from
   another endpoint all refuse (exit 2).
2. **MAJOR, the login built its expected ids from the files it checks.** FIXED. dump/main/repeat.jobid must hold
   62963094, 62963095 and 62963096, in that order.
3. **MAJOR, a PW of the same name elsewhere.** FIXED. The guard and the hook compare the resolved path with
   `/pscratch/sd/j/josephrb/ensemble-latredump-20261210b`. Replayed: the guard refuses the laptop mock before its
   lock (the PW root's mode is unchanged).
4. **MAJOR, unsafe reads.** FIXED. `read_pinned`: no symlinked directory below the PW, the leaf opened O_NOFOLLOW |
   O_NONBLOCK, a regular single-link file, one read hashed and parsed. Replayed: a FIFO record, a symlinked
   `deploy/` and a hard-linked done marker each refuse at once (none hangs).
5. **MAJOR, the reruns layout accepts latredump-shaped attempts.** PRE-EXISTING, not in this delta. The reruns
   layout has never checked attempt shapes: at e08ea6ad the only shape check was arrays-a's. This change adds a
   check for latredump and leaves reruns as it was (see the copy README's reruns RESIDUAL, read 4). <!-- absence-ok: a code-history statement (git show e08ea6ad of ensemble_copy_list.py: one shape check, arrays-a), not a result claim -->
6. **MAJOR, the class gate changed second-reader.** FIXED. Only `--mode latredump` requires class `laterals`.
   Replayed: `--mode second-reader --class laterals` passes argument validation again.
7. **MINOR, SUBMITTED said verify.** FIXED. It is now `SUBMITTED latredump=<id> …`.
8. **MINOR, stale login pin in connect-vs-arrays-a.diff.** FIXED. The diff is regenerated after the last pin fill.
9. **MINOR, the copy README said "was verified".** FIXED. It now says the verification is pending.

After the fixes, the guard ran end to end from a scratch copy of this tree with only the two PW-path constants
pointed at the mock: hook rc 0, census unchanged, 0 blocked. The verifier passed the real done markers and
SHA256SUMS, and stopped only at the product files, which are not in the fetch.

### latredump read 2 (codex-school2 gpt-6.2-sol, high, closure at c24bfaa8): NOT GO-READY. Dispositions

The record is in `read-lat2/`. Read-1 findings 1, 2, 3, 6, 7, 8 and 9 are CLOSED. All 3 record pins and 60
endpoint pins matched the real bytes. The reader then ran the hook under the guard's audit callback: 10 rows and 10
witnesses, with 0 blocked events.

- **Read-1 #4 PARTIAL, and new MAJOR: a parent directory swapped to a symlink between its lstat and the next lookup.**
  FIXED as the reader proposed. `read_pinned` now walks descriptors:
  - the PW is opened O_DIRECTORY | O_NOFOLLOW;
  - each component is opened relative to its parent's descriptor (O_DIRECTORY | O_NOFOLLOW);
  - the leaf is opened O_NOFOLLOW | O_NONBLOCK.

  These are read-only opens, which the guard's hook admits (it checks dir_fd on write-path events only;
  verify_guard.hook). Replayed: the six attack cases still refuse with none hanging, and a symlinked `deploy/` now
  fails at its own open (ENOTDIR). The good case gives a byte-identical manifest. The guard ran end to end under its
  real hook from a scratch copy, with only the PW constants pointed at the mock: hook rc 0, 0 blocked, census
  unchanged, and the verifier stopped only at the absent product files.
- **Read-1 #5 (reruns accepts latredump-shaped attempts): kept as PRE-EXISTING, not changed here.** Evidence:
  `git show e08ea6ad:<copy-20261209>/ensemble_copy_list.py` has exactly one attempt-shape check, at line 334
  (`if not ATTEMPT_ARRAYS_A.fullmatch(att)`), inside `if a.layout == "arrays-a":`. reruns attempts have never been
  shape-checked, and their tree is not write-locked by design (the copy README's reruns RESIDUAL, read 4). A row's
  layout is fixed by the bound, reviewed copy-specs.json (copy_spec.row must equal --layout). So run 3's PW is listed
  under reruns only if a reviewed specs row says so, and its row will say latredump. Adding a reruns shape rule
  would change the reruns contract of every rerun class. It is reported to the director as a copy-package item, not
  folded into this delta. <!-- absence-ok: a code-history statement (git show e08ea6ad), not a result claim -->

### latredump read 3 (codex-school2 gpt-6.2-sol, high, scoped closure at 7ef4189c): NOT GO-READY. Dispositions

The record is in `read-lat3/`. The reader confirmed:
- CPython 3.11 audits `os.open(..., dir_fd=...)` as `open(<relative name>, None, flags)`, and read-only flags miss
  the guard's write mask. Run 3's reads produced 246 opens and 0 blocked events.
- All 63 pins matched.
- The FIFO, hard-link and same-bytes checks are sound.

1. **MAJOR, an ancestor symlink above the PW.** FIXED. `read_pinned` walks from `/`: every component of the
   resolved PW is opened relative to its parent with O_NOFOLLOW. Replayed: a planted ancestor symlink refuses
   (ENOTDIR at the link), and the good case is byte-identical.
2. **MINOR, cleanup could stop early.** FIXED. Every close is attempted even if one raises. Replayed: 50 digest
   mismatches leave 0 extra open descriptors.
3. **Read-1 #5 disposition, rejected for want of the baseline source.** Here is that source, `git show
   e08ea6ad:copy-20261209/ensemble_copy_list.py`:

       299:    if a.layout == "arrays-a":                 (the --root is --stage rule)
       330:    if a.layout == "arrays-a":                 (the attempt-shape block)
       334:            if not ATTEMPT_ARRAYS_A.fullmatch(att):
       343:    arrays = a.layout == "arrays-a"
       346:    files = census(root_abs, protected, skip, a.skipped, locked=arrays)

   Tracing `--layout reruns` with an attempt `main/BeamAngleX_0` at e08ea6ad: line 299 false, so --root must lie
   under --stage; line 330 false, so no shape check; line 343 gives arrays False, so the census runs with
   locked=False. That is the reader's observed behavior, at the baseline.

   This delta changes only those three conditions, to `a.layout in PW_LAYOUTS` with PW_LAYOUTS = {arrays-a,
   latredump}. For `reruns` each evaluates exactly as before. `git diff e08ea6ad HEAD` of the file has no other code
   change: the rest is docstrings, the new constants and messages. So the reruns path is the baseline's, and the
   finding stays PRE-EXISTING. It is reported to the director as a copy-package item (whether reruns should refuse
   PW-shaped attempts). <!-- absence-ok: a code-history trace (git show e08ea6ad; git diff e08ea6ad HEAD), not a result claim -->

### latredump read 4 (codex-school2 gpt-6.2-sol, high, final scoped closure at 6fb1e9c8). Dispositions

The record is in `read-lat4/`. The reader's verdict is NOT GO-READY on two MINORs only:
- The ancestor symlink race is CLOSED.
- The read-1 #5 PRE-EXISTING disposition is ACCEPTED. The reader traced `--layout reruns` with `main/BeamAngleX_0`
  through the baseline (lines 299, 330, 346) and the current file (306, 337, 353): the same branches, and an
  identical replay.
- All 63 pins pass, with 0 audit blocks, 0 leaked descriptors and the FIFO refused.

1. **MINOR, a descriptor lost if the list append raises MemoryError.** FIXED as the reader prescribed: every slot is
   allocated before the first open, and each fd is assigned to its slot.
2. **MINOR, a permission regression.** Opening each ancestor O_RDONLY needs read permission, where a path lookup
   needs only search permission (for example on a 0711 `/pscratch/sd/<x>`). FIXED as the reader prescribed: the
   directory walk uses `O_PATH | O_DIRECTORY | O_NOFOLLOW` where the platform has O_PATH (Linux, the job's node), and
   `O_RDONLY | O_DIRECTORY | O_NOFOLLOW` where it does not (macOS, these tests). The leaf keeps O_RDONLY |
   O_NOFOLLOW | O_NONBLOCK. O_PATH is not in the guard's write mask. The O_PATH branch cannot run on this laptop, so
   tier3 is asked to exercise it on the Linux VM: a non-root user under a 0711 ancestor, plus the symlinked-component
   cases. The job's own run is the final check.

tier3's GAP (a done marker not tied to its own directory's run.json and SHA256SUMS pins) is CLOSED: the marker's
`products["run.json"]` and `sha256sums_sha256` must equal that directory's pins. tier3's expected-failure test for
it now passes as a plain test.

## The f0 mode (F0 rows 1-4, scoped; DIR-RULING-F0-VERDICT-SCOPE-1219; fs4-readout, 2026-12-19)

**What and why.**
- The F0 class verdict CONSUMES eav139's pre-verdict gate result, bound by its receipt's digest and per-member digests.
  It does not re-derive that result (the director's ruling 2, 2026-12-19). The gate covers rows 1-4, 222 of the
  release class's 8,545 members. So the verdict is scoped: SCOPED_PASS or SCOPED_INCOMPLETE for "rows 1-4 (222 of
  8,545)", never a verdict on the F0 class and never a bare PASS.
- The director's launch ruling: it launches from this package's login, as a new `f0` mode because the argv differs.
  It uses the same NERSC path and verify_guard as the arrays-a and LL5D verdicts.
- The callee is `../f0-class-verify-20261219/verify_f0_class.py` (its README and docstring). It builds the class
  manifest and input table from the PW's `out-gpu-<m>/` layout and runs the consumer
  `../class-verifier-20261209/class_verify_f0.py` in `--scope rows`. Both files join the bound set
  (`fill_verify_pins.py`: 13 files), so every mode refuses a clone where either is missing or has drifted.

**The chain.**
- connect: `connect_verify.sh <sha> <token> f0 <M'> <PW name> <gate dir> <gate sha256> [--check-only]`. Fetch also
  accepts an `eav139-f0-submit-<UTC>` PW name. For an F0 VDIR it prints `out/f0/{f0-class.json, class-verify.json,
  class-manifest.tsv, class-inputs.tsv}`.
- login: `bash -s <M'> f0 f0 <PW name> <gate dir> <gate sha256>`.
- job: `sbatch_verify.sh <PW> <M'> f0 <VDIR> f0 <gate dir> <gate sha256>`.
- guard: `verify_guard.py --pw PW --class f0 --vdir VDIR --mode f0 --gate-dir <gate dir> --expect-gate-sha256 <sha>`.
- `<gate dir>` is `preverdict-run-<YYYYMMDD>`, with at most one `-<a-z>` suffix (exactly
  `^preverdict-run-[0-9]{8}(-[a-z])?$` in the connect, login and sbatch, and the same names by `fullmatch` in
  `verify_guard.F0_GATE_DIR_RE` and `verify_f0_class.GATE_DIR_RE`; DIR-RULING-F0-GATEDIR-SUFFIX-1220, for
  `preverdict-run-20261220-b`). `<gate sha256>` is the sha256 of the committed receipt
  `../f0-20261213/gates/<gate dir>/out.txt` at M', named in the GO.

**The login's changes** (the other gates are as in verify mode):
- The class must be `f0`. The PW is `$P/eav139-f0-submit-<UTC>` (login_f0.sh step 4). The gate dir and sha are
  checked for form.
- The PW's jobs are the lines of its plain, single-link `jobids.txt`, each `<id> eav139_f0p_<name>` with each id
  once. sacct must give exactly one bare row per listed job, under its listed name, in an ended state. Any end
  passes the login, but each job not COMPLETED is printed as a named `FINDING <id> <name> <state>` ("none" when all
  are COMPLETED; the director, 2026-12-19, (a)). In the verdict step, a PASS receipt cannot hold such a job.
  R-FETCH makes jobids.txt exactly the submit's pairs, and R-ROSTER binds each pair to members. R-JOB then fails a
  member unless its job's sacct rows are all COMPLETED 0:0. The consumer refuses any receipt that is not a PASS
  (`test_class_verify_f0`: `test_a_gate_fail_is_refused`, `test_the_gate_s_own_lines_around_the_block`).
- **What replaces the preflight** (the director, (b)). In the other modes, the PW's preflight record protects two
  things: it ties the PW to the planned run (its class, or the GO's plan sha256), and it gives the task count that
  the login's sacct accounting checks. In f0, the gate receipt at the GO's sha256 does both. R-FETCH binds the
  submit's preflight, census and plan line, and R-ROSTER rebuilds the plan at M. The jobs are bound as above, and
  the callee requires the submit receipt to name `PW=<this PW>`. No `*.jobid` files are read.
- The job is `ensvrfy_f0`, and SUBMITTED reads `SUBMITTED f0=<id> …`.

**The guard** (verify_guard.py's docstring, "--mode f0"):
- Only this mode takes an `eav139-f0-submit-<UTC>` PW, and this mode takes no other kind. `--gate-dir` and
  `--expect-gate-sha256` come together and only with `--mode f0 --class f0`. No git setup is done.
- The lock, the census, the hook, the atomic guard.json and the exit rules are those of ll5d-rerun mode.
- The callee runs in process with a fixed argv: `--pw PW --gate-dir D --expect-gate-sha256 SHA --out VDIR/out/f0`.
  The release verifier and the callee are loaded inside the load window (numpy's import happens there).
- After the second census, `out/f0/f0-class.json` is read once (O_NOFOLLOW) and must be the record of that argv:
  - its bytes are the ones the callee wrote in this process (its `WRITTEN`);
  - schema `ensemble-f0-class/1` and mode `f0-gate-rows`;
  - a verdict that is the token for the return code (SCOPED_PASS with 0, SCOPED_INCOMPLETE with 3), and an equal
    `consumer_rc`;
  - this PW's name, the GO's gate sha256 and the receipt's exact repo path (`…/f0-20261213/gates/<gate dir>/out.txt`);
  - the callee's own SCOPE_LIMIT and a "rows …" claim;
  - the manifest, inputs and report sha256 re-hashed from `out/f0/`.
- guard.json (`verify-arrays-guard-f0/1`) and the summary line say SCOPED_PASS on exit 0 and NOT PASS otherwise.
  Exit 3 is SCOPED_INCOMPLETE. 2 is a refusal, an exception or an invalid record. 4 and 5 are as in verify mode.

**Review.** ibu-chi read the guard diff at 0d8877b7 (2026-12-19) and found NO DEFECTS. Its 15 one-line mutants found
four test gaps, all now closed by tests:
- another mode given one f0 argument;
- the guard's own gate-sha check;
- `consumer_rc` disagreeing with the verdict;
- a bool return code.
Its optional tightening is taken too: the gate path is matched exactly, not by suffix.

**Account.** As in verify mode: one GPU node of m3246_g, QOS debug, TL 00:30:00, 0.5 node-h at most.

**Open before a GO.**
- The verify connect GO comes after the second F0 fetch AND eav139's final gate sha (the director, 2026-12-19). The
  receipt must be a verdict=PASS gate run. The committed rev-3 receipt is a FAIL, which the consumer refuses at G1.
- Not measured: the F0 PW's entry count (the deploy clone plus at least seven files per member for 222 members) and the
  bytes the release checks hash (products and sides of 222 members). The 0.5 node-h cap rests on the universes basis.
- The login's f0-mode sha and diff go to the director before any run, and the guard f0 mutants need a director OK
  by runner sha before they run.

## Tests

eav139 writes the tests and mutants (fixture PW, a planted write for each hook event, an out-of-process census
change, a debug PW, an argv mismatch, and the script gates, as in arrays-a). They land as commits on this branch.
The f0 mode's are fs4-readout's: `tests/test_verify_guard_f0.py` (the guard: stub cases and the real chain end to end)
and `tests/test_scripts_f0.py` (the login, sbatch, connect and fetch f0 code, cut from the shipped scripts).

### F0 PR-2 mutation receipts (#2373, 2026-12-19)

Runners `tests/mutants_verify_guard_f0.py` (harness mutants_verify_guard) and `tests/mutants_scripts_f0.py` (harness
mutants_scripts_second_reader), run in FLEET slot 1 under the director's OK by runner sha:

- Run 1 (`f0g-pr2-mut-1`, at 9918f4bf): STOP. The guard runner's baseline failed in its archive copy, because
  RealCallee's fixture chain imports nd-unfolding/evw5d and reads nd-unfolding/ess_e (the runner now archives both).
  The scripts runner killed 57/58; the survivor, login-jobids-empty-ok, is equivalent and is now declared in the
  docstring.
- Run 2 (`f0g-pr2-mut-2`, at 78628338): scripts 57/57. Guard 53/55, with two survivors, each now killed by a test
  ported from the ll5d suite: f0-load-window-never-closes (test_ctypes_after_the_load_is_blocked_exit_4) and
  f0-exit-not-recomputed (test_a_planted_guard_json_makes_the_exit_2).
- Run 3 (`f0g-pr2-mut-3`, at ef2cfdd4): guard 55/55 and scripts 57/57, baselines 0/0 before and after:
  `tests/mutants-f0-guard-results-20261219-ef2cfdd4.tsv` and `tests/mutants-f0-scripts-results-20261219-ef2cfdd4.tsv`.
  The re-anchored sibling mutants below also ran (`--only`). Console:
  `tests/mutants-f0-pr2-run3-console-20261219-ef2cfdd4.txt`.

## D01: the mutant runners' fleet-power mirror and baseline census (tier3-design, 2026-12-15)

The director's D01 assigned this package's 7 runners to tier3-design, due 12-16. Their census rows are in
`state/fleet-power-census-20261214/census.tsv`. Each runner built a `git archive` mirror without
`docs/orchestration/fleet-power/` (DIR-RULING-MIRROR-FLEETPOWER-20261214), and none had a baseline-only mode. The fix
follows the copy runner's (#2174) and lives in one helper, `tests/d01_census.py`, which the four harnesses call.
The four harnesses are mutants_scripts_verify, mutants_scripts_second_reader (+ mutants_scripts_ll5d),
mutants_verify_guard (+ mutants_verify_guard_ll5d and mutants_verify_guard_second_reader) and mutants_latredump.

- **The mirror carries `fleet-power/` whole.** The archive adds that directory. `fleet_power_whole()` stops the run
  (exit 2) unless the mirror holds exactly the files `git ls-tree` lists there at the rev.
- **The baseline is censused** (DIR-RULING-POWER-SKIP-20261214). After the unmutated suite passes, each suite runs
  directly (giving its "Ran N") and then under unittest's loader, in the mirror and in the live package dir. The run
  stops BAD (exit 2) in three cases:
  - "Ran N" is not the loader's count;
  - a test skips on the fleet power predicate;
  - the mirror's skips (test id, reason) differ from the live dir's.
  A census line is printed per suite, with its skip reasons.
- **`--baseline-only`** stops after the censused baseline (exit 0 on PASS). latredump censuses all three suites in
  this mode.
- **Six stale anchors were re-anchored.** They had not applied since the latredump mode (6e1a2bcf, 12-11) extended the
  lines they target, so those two runners stopped before any baseline. Each mutant keeps its meaning:
  - mutants_scripts_ll5d: login-ll5d-count-any, connect-fetch-ll5d-any, connect-fetch-ll5d-refused, fetch-ll5d-any
    and fetch-ll5d-refused;
  - mutants_verify_guard_second_reader: verify-mode-accepts-sr-args, now `a.mode in ("verify", "latredump")`.
- `tests/test_d01_census.py`: 14 tests of the helper on planted repos and suites.
- **F0 PR-2 sweep (#2373, 2026-12-19).** Every runner was put through `--check` at the PR head, and four did not apply:
  - mutants_verify_guard_ll5d: f0_callee and f0_problem repeat ll5d text, so l5-load-window-never-closes,
    l5-load-window-not-opened, l5-problem-escapes and l5-digest-of-nothing each found 2 sites. Their anchors now carry
    ll5d-only context.
  - mutants_latredump: the f0 PW clause moved Z-control-FT, CN-fetch-refuses-lat-pw and FT-refuses-lat-pw (each found 0).
  - mutants_scripts_ll5d: fetch-class-files-dropped (0); it now drops the loop's ll5d line.
  - mutants_verify_guard_second_reader: argv-kind-B found 2 from roster-139's 29051ef71 (12-18) on; it is now anchored
    on `"--root", str(pw)`. The runner also archives nd-unfolding/writer_temp.py, which s5n_pseudo imports since #2371
    (KI-117). Without it the baseline STOPs (run 3).
  Each mutant keeps its meaning. At ef2cfdd4 the re-anchored ones gave: guard_ll5d 4/4, latredump 2/2 with
  Z-control-FT surviving as a control, scripts_ll5d 1/1
  (`tests/mutants-{verify_guard_ll5d,latredump,scripts_ll5d}-reanchor-results-20261219-ef2cfdd4.tsv`). The full
  second_reader runner then ran at 60550c2c (run 4, `f0g-pr2-mut-4`): 63/65 killed, the 2 declared survivors
  (argv-template-call-dropped, argv-values-call-dropped), 0 gaps, census Ran 43
  (`tests/mutants-sr-guard-results-20261219-60550c2c.tsv`). That run also re-measures the second-reader mode over
  roster-139's changes to the shared hook/call/run code (50f6240b to bd871069), which this runner could not run on
  until this fix.
- **`--check` at 60550c2c:** latredump 83, scripts_f0 57, scripts_ll5d 39, scripts_second_reader 20, scripts_verify 30,
  verify_guard 163, verify_guard_f0 55, verify_guard_ll5d 54, verify_guard_second_reader 65 apply.
- **`--check` at 93b0d63f:** latredump 83, scripts_ll5d 39, scripts_second_reader 20, scripts_verify 30,
  verify_guard 103, verify_guard_ll5d 53, verify_guard_second_reader 65 apply.
- **Receipts** (ops GO, slot 1, 13:05–13:10Z, at 947256da), in `tests/d01-run1-947256da/`:
  - all 7 baseline-only runs PASS: latredump Ran 63/26/22, scripts_ll5d 26, scripts_second_reader 14, scripts_verify 20,
    verify_guard 63, verify_guard_ll5d 30, verify_guard_second_reader 43, each equal to the loader count;
  - power skips 0. The one skip is test_verify_guard's "no os.chflags on this platform" (Linux), the same in mirror
    and live;
  - the six re-anchored mutants: 6/6 killed by test failures.

## Sparse deploy (DIR-OK-SPARSE-DEPLOY-DESIGN-1220, 2026-12-20)

The login deploys a cone-mode sparse checkout. It needs git 2.36 or later (else STOP), uses no sparse index, and reads its cone from `deploy-cone.txt`, which is bound and filled into the CONE block. An inode cap (`DEPLOY_INODE_CAP`) STOPs before any sbatch. The design, the measurements, the tests (T1-T4), the mutants and the receipts are in `../sparse-deploy-20261220/README.md`.

## Ten folders and a list of needed paths (the director, 2026-12-24)

**Why.** The copy took all of ensemble-20261207, which grew. At main 45865fd463664363b42acddb3bf42f19dcaa1d77 it was
12,048 files and folders, over the login's limit of 12,000, so the next verification would have stopped before its job.
`deploy-cone.txt` now names the ten folders the job reads: 2,768 files and folders at that commit. The limit is 4,000.

**The list.** `deploy-needs.txt` holds every path the job reads. `../sparse-deploy-20261220/make_deploy_needs.py` derives
it from the bound files, their imports, the guard's constants, the class tables' rosters and the tracked files a program
names beside itself; nobody edits it. The program refuses, with the name, an import that leads out of the ten folders or
is found nowhere. So a new import of that kind also fails GitHub's checks. The list is a bound file. After the checkout and before any job, the login stops with the names of the listed paths that the copy
lacks. In f0 mode it also looks for the gate receipt the GO names, which no list can hold. A file that isn't committed
yet isn't on the list: `samecode-validation.json` joins it with its commit, and until then f0 refuses in the job.

**After a change** to a bound file, an import or a class table: `git add` it, run `make_deploy_needs.py`, `git add` the
list, then run `fill_verify_pins.py`. `tests/test_deploy_needs.py` runs in GitHub's checks and fails on a stale list, a
needed path outside the ten folders, or a copy over the limit.

**Every launch that uses `login_verify.sh`.** Only `connect_verify.sh` sends it. Its modes:

| mode | classes | what it reads in the copy besides the guard and its hook | in the list |
|---|---|---|---|
| `verify` | universes, seeds | `ensemble_class_verify.py`, the release roster | yes |
| `verify` | laterals139, seeds139, universes139, setA139, setA139b2 to b4 | `class_verify_roster139.py`, the class's roster | yes |
| `verify` | periods139, periods139r | the same, and the part file | yes |
| `second-reader` | the same classes | `second_reader.py`, `h2_definition.json` | yes |
| `ll5d-rerun` | rerun | `verify_ll5d_class.py` | yes |
| `latredump` | laterals | `class_manifest_latredump.py`; run 3's records are in its own run folder | yes |
| `f0` | f0 | `verify_f0_class.py`, `class_verify_f0.py`, all of `f0-20261213` | yes |

Three launchers carry lines copied from this login as text and make their own code copy. Nothing changes for them:
`laterals139-rebind-20261215/login_rebind.sh` (from a pinned older version), and `submit_remote.sh` in
`purity139-20261222` and in `small139-20261222`, each with its own `cone.txt`.

**Evidence.** `t4_sparse_suites.py --cone verify --trace` replays 17 test files in a copy of the ten folders plus test
fixtures and traces every program they start. A file opened by its full path outside the ten folders, by anything but a
test, fails the run. With `--drop FOLDER` the same run fails and names what is missing. `tests/mutants_deploy_needs.py` plants faults in
the login's check, the list and the derivation. The receipts are in `../sparse-deploy-20261220/receipts/`.

## The run periods are verified in parts (PERIODS-PARTS-1222, eav139, 2026-12-22)

**Why.** The roster class C_PL,5D has 33 members on two code sets. The 3 centrals keep their run, `periods139`. The 30
replicas are rerun at the KNOWN_ISSUES 113 fix as `periods139r`. Verified whole, `periods139` would pass its 30 replicas
without the fix. So each run is verified for its own members only, and `class_join_roster139.py` joins the two reports.

**The part files.** `parts/periods139.json` and `parts/periods139r.json` (`ensemble-class-part/1`) each name the class, the
roster, the run folder, the part's members (3 centrals, 30 replicas), and their validation, producer commit and code set.
Every value is the committed table's, except the run folder's name, which is the production fetch's or submit's
(`tests/test_periods_parts.py`; it also checks that the two parts are the class and share no member). They name cluster
products, so `verify_receipt_artifacts.py` holds an exemption at each sha256: a changed file needs a new one from the
director.

**Who refuses what.**
- **The hook** (`class_manifest_arrays_a.py --part PART.json --expect-part-sha256 SHA`): `periods139` and `periods139r`
  need the option and no other class takes it. It reads and judges every record as before, then writes only the part's
  members and their witnesses. A member the run lacks refuses. It prints the part, its sha256 and how many members and
  witnesses it left out.
- **The guard:** finds the part file itself (`PART_FILES`) and passes it to the hook and to the verifier. Without one it
  stops before the write lock. The hook's printed command must carry the same part, and `guard.json` records it.
- **The login:** the part file is a bound file. For these two classes the login stops before any job if the file isn't
  bound or names another run folder.

**periods139r** came in one change, once its production run had a folder: its part file, its `PART_FILES` entry, its bound
row, its exemptions, and its class and job tag (`p39r`) in the login. A run-period class without a part file still
refuses. The rerun is verified only after its production has ended and been accepted.
Mutants at b0c2f8934e6dc5f0e7d4110c01158b87b967f054: 50 of 50 here and 41 of 41 of the login's class list killed
(`tests/mutants-periods_parts-results-20261222b.txt`, `tests/mutants-scripts_roster139-results-20261222b.txt`).

**Tests and mutants:** `PeriodsHook` in `../arrays-a-20261210/tests/test_class_manifest_arrays_a.py`, `PartSandbox`,
`PartSandboxRerun`, `PartlessSandbox` and `WholeClassTakesNoPart` in `tests/test_verify_guard.py`, `tests/test_periods_parts.py`, and the
runner `tests/mutants_periods_parts.py`.

## One config file in the clone (L39's failed verify, eav139, 2026-12-22)

**What failed.** The L39 verify (job 63674962) ended FAILED 2:0 after 55 s, before any member was checked:
`STOP: Refused: the clone's .git/config sets 'worktree': refused before the one git launch`
(`../arrays-a-run-20261211/l39-fetch-20261222T094858Z/` on run/eav139-ls39-20261222, commit db7d8566). The guard refuses a
second git config, which it does not read. The login's own `git sparse-checkout set` turns on
`extensions.worktreeConfig` and writes `.git/config.worktree`. So every verify of `laterals139`, `seeds139`, `setA139`,
`periods139` or `universes139` through the sparse login would have stopped there. The other modes skip that check.

**The change is in `login_verify.sh` only** (the director's ruling, 2026-12-22; the guard is unchanged):
- right after the checkout it logs `config.worktree`, copies its three settings to `.git/config`, unsets
  `extensions.worktreeConfig` and removes the file;
- the existing checks (clean at M', the cone, `index.sparse`) now run on the rewritten clone;
- before any sbatch it stops if `.git/config` names a worktree, or if `.git` has `config.worktree` or `commondir`. This
  runs under NERSC's own git, which a local test can't stand in for.

**Tests.** `tests/test_login_sparse_config.py` runs the login's own lines with real git and gives the clone to the guard's
real `git_setup`: admitted as shipped, and refused with L39's exact message on the old lines. Mutants:
`tests/mutants_login_sparse_config.py`, one or more per new line.
