# ENSEMBLE §8 lateral re-dump package (ens-build, 2026-12-09)

This package implements §8 of ENSEMBLE-DECLARATION.md (rev 4.4). **Nothing here has run.**

Running it needs these, in order:
1. this package merged at M;
2. the director's GO naming `connect_latredump.sh`'s sha256, the mode and M;
3. a separate, unpiped cert check;
4. a fresh cov2d ack (window token), for the path list below.

The ten lateral-endpoint dumps were deleted on 2026-09-27 (§8). This package re-makes them from the CFS copies of the
ten merged ROOT files, re-unfolds each under the data wrapper, and repeats the re-unfolds on another node:

| job | account, node | TL | what |
|---|---|---|---|
| `enslat_dump` | `m3246`, 1 CPU node `--exclusive` | 01:15 | ten `s5p_input_dumps.py lateral` dumps, in waves of ≤ 4 `srun --exact -n1 -c 64 --mem 110G`; tests (i)–(iii) |
| `enslat_main` | `m3246_g`, 1 GPU node `--exclusive` | 01:30 | ten kinematics tables (`--make-table`), then the ten re-unfolds under `ensemble_data.py`, waves of ≤ 4 `-c 32 --mem 56G`; test (iv) |
| `enslat_repeat` | `m3246_g`, 1 GPU node, **not the main job's node** | 01:30 | the ten re-unfolds again; C-REPEAT |

Each job waits for the one before it (`afterany`), and each pass refuses at once unless its predecessor's record
is a PASS over the same table.

## The binding tests, as §8 states them

- **(i)** The dumper exits 0. It does so only after its own CV checks (`same("measured …")` and `same("flux", …)`,
  `s5p_input_dumps.py:164-166`). The digests it prints must equal the measured ones, and the background npz's meta
  must name the new signal npz.
- **(ii)** The new signal npz sha256 against the latunf pin (`s3-latunfold-tasks.tsv:2-11 --expect-npz-sha256`):
  **measured and reported (`test_ii.equal`), never required.**
- **(iii)** The background npz sha256 against its pin. It is expected to differ (its meta holds the omnifile path and
  the seconds), so it is reported and bound by (iv).
- **(iv)** The wrapper's verdict is PASS and its C-BIND passed: `xsec_flat` and `shape` bit for bit against the
  committed `s1/readout/s1_assembly/lat_<E>_b-_j-.npz`. The only input pins it relaxed are the lateral class's
  (`input_npz_sha256`, `bkg_dump_sha256`), and each is now exactly the measured digest.
- **C-REPEAT** (declaration §6). The main job's tables and argv files are re-hashed. Each product pair passes
  `ensemble_common.check_rerun`, and every column and side file is equal bit for bit. Two distinct jobs, on two
  distinct nodes.

A failed endpoint is reported, never repaired or retried. Exit 0 means all passed; 2 means a refusal before work;
3 means a failed endpoint.

## Decisions this package rests on

- **F1, the `--mcfile`** (the director, 2026-12-09). The dumper's default (`s5p_input_dumps.py:202`, the same line
  at the producer) is `INPUTS.tsv:733` (`runEventLoopMC_MEFHC.root`, 5,143 B, `d40aea69…`). Its pscratch original
  is cov2d-protected, so the package reads the CFS copy that
  `fd/receipts-ref-c2c1/step2/stage/stage.json` verifies at the same digest (cov2d, 2026-12-09).
- **F2, the code** (the director, 2026-12-09). The producer is `c1cba7bfb214a82abde5580c72c9ef3c4704e73f`, the deploy
  of `s3-cpu.q` that ran nine of the ten historical dumps (job 58939604, 2026-09-27). It reproduces every `.py`
  digest the ten lateral references record, and it holds the wrapper's ess `CODE_SHA` pins (`s5p_stage1_inspect`,
  `s5e_trace`, `xsec_nd`). The dumper's `lateral()` path is the same at `0d624616`, `c1cba7bf` and main.
- **The CFS read** (cov2d, 2026-12-09). The ten active ROOT files are not protected, and a direct compute × CFS read
  is not forbidden. So the dump steps read them in place: no 539 GB stage. Each step records a before/after
  `os.stat` of its source (`source_atime_moved`), as cov2d recommends: a record, not a gate. login × CFS is never
  used, and the preflight never touches CFS.
- **`--cv-npz`**: the staged copy `…/ensemble-stage-20261208/inputs/of_inputs_5d.npz` (`07fccc1a…`). Its receipt
  row (`staging-20261208/run-20261208T094415Z/c.out`) gives the size and mtime_ns the preflight checks by `lstat`.
  The pscratch original is protected.

## Files

| file | what |
|---|---|
| `make_latredump_tables.py` | writes `tables/latredump.json` from files committed at `--commit` only (`git show`). It refuses unless: the dump and latunf task lines have exactly the recorded operands; the CFS, merged-input and inventory sha256s agree; the `--mcfile` default, INPUTS row and stage record agree; the receipt row, roster row, references and code set agree; and no path lies under the fence |
| `run_latredump.py` | the job driver: preflight, dump, dump-one, main, repeat (its docstring states each) |
| `sbatch_latredump.sh` | the job script. It checks the deploy (the wrapper is clean at M and its bound blobs match; exactly one clean producer worktree), the main job's exclusion of its node from the repeat job, the environment (Python 3.11; `import ROOT` on the dump pass), and then runs the driver |
| `latredump_login.sh` | the login submit (the gates below) |
| `latredump_fetch.sh` | the login fetch. It is read-only: job ids, sacct, logs, the run records, `c-repeat.json`, per-endpoint records, and a manifest. No npz |
| `connect_latredump.sh` | the laptop launcher: `pilot-20261208/connect_pilot.sh` with names-only changes (a test enforces the diff) |
| `fill_pins.py` | fills, or `--check`s, the table pin, the producer and the bound blobs in the login script, and the two script digests in the launcher |
| `test_latredump.py`, `mutants_latredump.py` | the tests (83), and the mutants each of which they must kill (141 at this head: the 118 of the 96-run's set, the delta read and cov2d's two reviews; IR1–IR4 and the rest of the --input-root fix; P1–P2, K1–K14 and J12 for the --gres=none fix; `--only` runs a subset) |
| `check_packing.py` | the fetch's packing check: no step of an `enslat_*` job holds `gres/gpu`, and each wave's steps start within 5 s (run 2's section below) |
| `gresfix-20261210/` | the --gres=none fix's receipts: `red-at-main.txt`, `packing-run2.txt`, `gpu_free_latredump.py`, `gpu-free-latredump.txt` and `read-copilot-1/` |
| `mutants-latredump.txt` | run 1, at `40d20ecf` (35 tests): baseline PASS, 62 of 81 killed, 19 survived. Each line names the tests that failed |
| `mutants-latredump-survivors.txt` | the 19 survivors re-run at `37f8b34a` (41 tests), after the tests were strengthened: baseline PASS, 19 of 19 killed. The full 96-mutant run at the final head is GO from the director (one process, nice 19, load < 12) |
| `mutants-latredump-final.txt` | the full 81-mutant run at `c36758aa` (41 tests), BEFORE read 1's fixes: baseline PASS, 81 of 81 killed. Superseded by the 96-mutant run below |
| `mutants-latredump-96.txt` (`-96-head.txt`) | all 96 mutants at `7413dea8` (53 tests), after read 1's fixes: baseline PASS, 93 of 96 killed; R37, R38 and R39 SURVIVED |
| `mutants-latredump-96-survivors.txt` (`-survivors-head.txt`) | R37–R39 re-run at `86045f32` (54 tests), after the tests were strengthened: baseline PASS, 3 of 3 killed, each by its intended test |
| `mutants-latredump-final35.txt` (`-final35-head.txt`) | the 35 mutants new or re-anchored since the 96-run, at `fa1f8277` (67 tests; the director's GO, one job, nice 19): baseline PASS, 35 of 35 killed. R38, R41, R45, R51 and R53 (a read past `open_input`) are killed by `test_every_read_goes_through_open_input` alone, which is that test's purpose |
| `binding-delta.txt` | the receipt-binding inventory delta, 192 → 203, and the dumper's revision pin, with their power tests |

## After codex-school read 1 (`read-codex-school-1/`, at `c36758aa`: NOT READY)

1. **BLOCKER, login preflight touches CFS.** A path under `/global/cfs`, the table's CFS directory or the `--mcfile`
   is fenced by its spelling only in the preflight (no realpath, stat or open); `dump-one` fences it again with
   realpath on the compute node. Test: `test_the_login_preflight_never_looks_up_a_cfs_path`; mutants R36, R37.
2. **BLOCKER, bitwise C-BIND.** (iv) requires the wrapper's PASS with `captured_equals_remade` and
   `captured_shape_equals_remade` true, relaxed pins EXACTLY the lateral pins that changed (each committed → measured),
   AND the driver's own comparison of the one product's `xsec_flat` and `shape` with the committed reference (dtype,
   shape, bytes). Test: a product one ULP off with the wrapper saying PASS fails (`FAKE_ULP`); mutants R11–R14, R32, R39.
3. **MAJOR, shell gates fail open.** The squeue and sacct filters' own status is checked; both iris fields must be
   numbers; a failed `scancel` is reported, never `cancelled`; the fetch never prints an empty digest (FETCH-ERROR,
   rc 3). An unreadable cert gives −1 s and the connect refuses (exit 4, tested). Mutants L7, L8, L20–L22, F1, F2.
   **Residual, not fixed:** the launcher's `certleft` still reads `ssh-keygen -L` through a pipe, so an ssh-keygen that
   fails AFTER printing a parseable `Valid:` line passes. The launcher is line-for-line the pilot's (a test enforces
   it). The line is printed only from a cert ssh-keygen parsed, and the gate it feeds is the cert's own expiry.
4. **MAJOR, repeat after a failed main.** The repeat refuses before any GPU work unless the main record is a PASS
   (pass_all, every step rc 0 and (iv) PASS). The main job reads back its exclusion from the repeat job (expanded
   with `scontrol show hostnames`); if the update fails or the read-back lacks its node, it cancels the repeat
   (`STOP-REPEAT`). Mutants R35, J7, J8.
5. **MAJOR, paths opened without a fence at use.** `dump-one` fences every path it touches, with realpath; its argv
   must be `lateral` with exactly the pinned source, `--cv-npz`, `--mcfile` and outputs (also checked at preflight, by
   spelling). Main lstats each dump output (a regular file) and fences it before hashing. Mutants R33, R34, R37, R38.
6. **MINOR, fetch digest.** As 3.
- **The 96-run's survivors (R37–R39), fixed at `86045f32`.**
  - R37: the realpath-fence test asserted only "protected" in the error, which a failed read of the path
    `.../into-protected/...` also carried. It now asserts the fence's own refusal, and that the row has no
    `fence_checked` or `source_before`.
  - R38: no test made a dump output resolve into the fence. `test_dump_outputs_are_fenced_with_realpath_before_they_are_opened`
    links the dumps directory into a protected path (dangling, so nothing is made under cov2d's real roots).
    The main pass must refuse with the fence's message, rc 2.
  - R39: the fake wrapper's shape flag was always true. `FAKE_WRAP_SHAPE` sets it false for one endpoint, and
    test (iv) must fail exactly that endpoint.
- **Q4, G8.** It was killed only by an IndexError. `test_a_duplicated_roster_row_refuses` now kills it by a FAIL of
  the refusal itself.

## After codex-school delta read 2 (`read-codex-school-2/`, at `c44694e7`: NOT READY) and cov2d's two fence reviews

The delta read found two BLOCKERs and three lesser defects (fixed at `34f8cf2d`). cov2d's review of that fix found one
BLOCKER and two MAJORs (fixed at `5bd6270b`), and its re-review found two more defects (fixed at `6df31554`). cov2d
reproduced each of its findings. The design that came out of the three rounds:

- **One path resolution: `walk`.** It is used IN PLACE of `realpath` and `resolve()`:
  - It resolves one component at a time, checking each spelling against the CFS prefixes BEFORE that component is
    lstat-ed.
  - It reads a link (`readlink`, never followed) and walks its target the same way.
  - Past a missing component it goes on by spelling alone, with no lookup, still refusing a CFS spelling. Python's
    `realpath` steps over a missing component and looks up what follows; cov2d's fixture was
    `missing/../../<CFS>/x`.
  - Any `..` component in a path it is given is refused (`no_dotdot`): abspath collapses `..` by spelling, while the
    kernel resolves the links before it.
  - A relative path is joined to the working directory, never collapsed.
  - CFS has two spellings, `/global/cfs` and NERSC's read-only DVS mount `/dvs_ro/cfs`. **Open:** whether any other
    CFS alias is visible on a login node is not confirmed. A second mount point is caught only by its spelling.
- **One way to open a file: `open_input`.** It works in this order:
  1. the fence and the `.tape` rule on the path's spelling and on its walk;
  2. no link in the final position;
  3. every component present;
  4. `lstat` regular;
  5. `os.open(O_NOFOLLOW)` and `fstat` regular.

  It covers every read, at login and on the compute nodes:
  - the table, the fence, the dumper and code set, the roster and references, and the checkout files;
  - the CV receipt (the walk's own `lstat`);
  - the CFS sources on the compute node, the dumper log and the bkg meta;
  - the dump records and the pass records;
  - the record-named argv and table paths, which must also lie under the main pass's root;
  - the made tables, the products, the reference, and C-REPEAT's npz and side files.

  `test_every_read_goes_through_open_input` (AST) fails on any other read form in `run_latredump.py`, and on
  `realpath` or `resolve()` in the login code.
- **A directory is checked before it is listed.**
  - `<E>` passes `checked_dir` (fenced, not a link, a directory) before `run.json` or a product is read.
  - A pattern's directory part must be literal, and passes `checked_dir` before anything in it is listed. Only the
    final component is globbed, inside the walked directory. Before this, a linked `product/ensemble-columns` was
    listed behind a `.tape` link before the open refused it.
- **cov2d's OK at `6df31554`, with two MINORs, hardened at the next commit.** A pattern may not start with `/` (it
  would escape its pass root), and its leaf must be one plain component (no `**`). The table's three patterns are
  neither. **Noted, not changed:** a relative argv token would be fenced against the driver's working directory, while
  the dumper runs in the producer clone. No table token is relative today.
- **Lesser fixes (delta read):**
  - C-BIND flags must be `is True` (JSON `1` is refused).
  - `dump-one` hashes outputs only after rc 0.
  - The job script never trusts a failed read-back's output, and stops main when the repeat can be neither excluded
    nor cancelled.
  - The fetch takes `sha256sum`'s and `sort`'s own status.
- **The lookup trap** used by the login tests patches `os.path.realpath`, `os.stat`, `os.lstat`, `builtins.open`,
  `os.open` and `os.readlink`. The delta read noted that `Path.read_bytes` bypasses `builtins.open`; the driver no
  longer calls it, and the AST test keeps it out.
- **Residual, unchanged:** the launcher's `certleft` reads `ssh-keygen -L` through a pipe, as item 3 of read 1
  states.

Tests: 67, all OK. Mutants: 118 in total, adding to the 96-run's set:
- R40–R45, J9–J11, F3 and F4 for the delta read. R44 is its "most important missing mutant", a tolerant `same_bits`.
- R46–R53 for cov2d's review. R46 is cov2d's own: the walk ending at a missing component.
- R54–R58 for the re-review and its two MINORs.
- 13 re-anchored to the new code.

With the `..` refusal in place, putting `abspath` back is equivalent; R54 removes the refusal itself.

The 35-mutant run at `fa1f8277`: baseline PASS, 35 of 35 killed (`mutants-latredump-final35.txt`).

## Commands

    python3 -I make_latredump_tables.py --repo <checkout> --commit 6ed069ba66f9cc38341a490faf4c588f012bf850 \
        --producer c1cba7bfb214a82abde5580c72c9ef3c4704e73f --out tables      # refuses if the table exists
    python3 -I make_latredump_tables.py --repo <checkout> --commit 6ed069ba… --producer c1cba7bf… --check tables
    python3 -I fill_pins.py [--check]
    python3 -B test_latredump.py
    python3 -B mutants_latredump.py [--jobs 1] [--only R8 ...]   # on mirrors, never the live tree
    connect_latredump.sh <its sha256> <cov2d token> submit <M> [--check-only]
    connect_latredump.sh <its sha256> <cov2d token> fetch [--check-only]
    python3 -I -B check_packing.py <fetch>/s.out tables/latredump.json     # on every fetch OUT; a FAIL is a STOP

## Layout on NERSC

`PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210`, reserved by an exclusive `mkdir`:
- `deploy/wrapper`: a clone at M, porcelain empty, with the bound blobs (`bound.sha256`);
- `deploy/producer-c1cba7bf…`: one detached worktree at the producer commit, clean;
- `job/sbatch_latredump.sh`: the private, verified copy of the job script that Slurm runs;
- `dump/`: `dumps/lat_<E>{,_bkg}.npz`, `records/<E>.json`, the dumper's import-guard inventory, logs, and `dump-run.json`;
- `main/`: `inputs/<E>/argv.json` (the latunf template with the new digests, written once), `table/`, one `--out` per
  endpoint, and `main-run.json`;
- `repeat/`: one `--out` per endpoint, `repeat-run.json`, and `c-repeat.json`;
- `dump.jobid`, `main.jobid`, `repeat.jobid`, `logs/` (`login.log` among them).

## Gates (login, in order; each refuses with STOP)

1. M is 40 hex, and the pins are filled. An existing PW is refused, as is a queued `enslat_` job (squeue) or an
   unended cov2d job (sacct `-S now-14days`).
2. iris, CPU (`m3246`): both the charged and the allocated fields must be numbers (else STOP: awk would read `n/a`
   as 0). The balance less this submit's `THIS_CPU` = 1.25 node-h must be at least `CPU_RESERVE` = 20.
   That is the brief's cap: about 53 node-h left, 20 reserved. GPU (`m3246_g`): `THIS_GPU` = 3.0 must be at most
   half the balance.
3. `lfs quota`: the pscratch headroom must be at least `NEED_KIB` = 40 GiB (see Scratch).
4. The deploy: a fresh clone at M, clean, with the bound blobs; the table's digest and its producer; the producer
   worktree, clean.
5. The preflight (`run_latredump.py --pass preflight`). It checks: the table; the ten endpoints in order; the
   dumper and code digests at the producer; the roster; the references; every path tested against the 36 fenced
   paths and for a `.tape` component before it is touched; each source inside the CFS copy directory; and the
   staged `--cv-npz` by size and mtime_ns.
6. sbatch of the private, verified job script. The dump job is held, and its id is written at once. Then main
   (`afterany:dump`), then repeat (`afterany:main`). Every TimeLimit is read back, and then the dump job is
   released. A failure once any job id exists cancels every job submitted; a failed `scancel` prints `CANCEL FAILED`
   with its rc, never `cancelled`.

## Cost (EST, hours)

- **CPU, `enslat_dump`:** reserved 1 node × 1.25 h = **1.25 node-h** (the gate's `THIS_CPU`). The measured basis is
  the nine historical dumps in job 58939604: 0.430 node-h charged (`state/s5p/diag/meter-measure-batch1-report-20260930T1947Z.json`,
  `s5p_latdump`), and 710 s mean per dump (EAV139 `MEMO-1…:71`). At four lanes the job runs three waves (4, 4, 2).
  Each wave is a dump (~710 s) plus the source hash (54 GB from CFS, unmeasured), so the job takes ≈ 0.7 h, or
  ≈ 0.7 node-h charged. §8's 0.5 node-h assumed perfect packing. The reads come from CFS, not pscratch, so they may
  be slower; the 1.25-h limit leaves ≈ 1.8× headroom.
  <!-- absence-ok: a costing statement about which inputs this estimate measured, not a claim that a result does not exist -->
- **GPU, `enslat_main` and `enslat_repeat`:** reserved 2 × 1 node × 1.5 h = **3.0 GPU node-h** (`THIS_GPU`). The
  measured basis is a configuration (e) unfold: 0.028559 GPU node-h (411 s median, packed 4 × 32), with a step wall
  of 507–528 s (`state/gpu-timing-20261023/REPORT.md`). So ten re-unfolds take 3 waves × ~520 s ≈ 0.43 h per pass.
  The main job adds the ten table steps, which are unmeasured here. Expected: ≈ 0.6 + 0.45 GPU node-h. §8's
  0.29 GPU node-h is the packed unfold time alone.
  <!-- absence-ok: a costing statement about which steps the timing basis covers, not a claim that a result does not exist -->
- **Wall:** ≈ 1.8 h of machine time in sequence, plus queue waits.

## Scratch (corrected from §8's ≈ 12 GB)

§8's ≈ 12 GB covers the ten dump pairs only. This package also writes the ten kinematics tables (≈ the dumps' size,
EST), two passes × ten re-unfold products with their columns and side files, and the deploy (one clone and one
worktree). EST ≈ 30 GB. The login gate requires 40 GiB of headroom (`NEED_KIB`). The dump bytes are `unrecorded` in
`INPUTS.tsv:778-797`, so the pass's records measure them.

## The path list for cov2d's fence

Reads, on compute only:
- the ten sources under `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/`
  (`runEventLoopOmniFold_5D_MEFHC_active_<E>.root`, each opened by its full literal path, with no listing or glob);
- `/global/cfs/cdirs/m3246/josephrb/minerva-shutdown-stage/fig_products/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root`;
- `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz` (the login preflight also `lstat`s it).

Writes: everything under `PW=/pscratch/sd/j/josephrb/ensemble-latredump-20261210/`. `setup_salloc_env.sh` also sets
`TMPDIR=$SCRATCH/tmp` (`/pscratch/sd/j/josephrb/tmp`) for the job steps.

Environment, read: `/global/homes/j/josephrb/.conda/envs/root_6_28/` (the login preflight's Python and the jobs'
environment) and `/global/common/software/nersc/pe/conda/24.10.0/`.

Never: login × CFS, HPSS, `.tape`, or any of the 36 protected paths. The generator and the preflight both refuse a
fenced path.

## Overlap to know about

EAVAIL139 binding 2 (ibu-chi; it has not run) also re-dumps these ten endpoints at `c1cba7bf` from the same CFS
files. Its C-NULL *requires* the new signal npz to equal the latunf pin, where §8 (ii) only measures it. The two are
separate packages, each with its own GO.
<!-- absence-ok: the run state of a peer's scheduled package, stated so the director can order the two GOs -->

**Order and hold (the director, 2026-12-09).** §8 runs first. Binding 2 is asked to consume §8's dumps by sha instead
of re-dumping. The 20 dump files `PW/dump/dumps/lat_<E>{,_bkg}.npz` STAY on scratch after this package's fetch, until
eav139 binding 2's production fetch is committed and eav139 sends a recorded ack. No step of this package deletes them.
Any later purge of `PW` must check for that ack first, by its commit. NERSC's own scratch purge is the one exposure:
eav139's fetch must land within the scratch retention window.
**The ack is recorded (2026-12-22):** commit `5165a39b1c0dddb9cf7f38712666df3bae57c477`,
`docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/s8-dumps-ack.txt`. Any purge still needs its own GO.
<!-- absence-ok: a statement about this package's own steps, not a claim that a result does not exist -->

## Commit-gate rulings needed

- `verify_hash_bindings.py`'s receipt-binding inventory: this package's delta (192 → 203: the roster and the ten
  references that `tables/latredump.json` pins) was ACCEPTED by the director on 2026-12-09. Main had moved to 194 (LR's
  re-pilot tables), so at the PR:head merge it was re-counted on main: 194 → 205 (`af10353b`), the same eleven ADDED,
  nothing removed or repointed (`binding-delta.txt`).
- `test_hash_bindings.py`: the dumper's revision pin joins `REVIEWED_REVISION_PINNED`, and `REVIEWED_NARROWING_COST`
  goes 23 → 24.

The inventory delta is ruled (above). The `test_hash_bindings.py` change is PENDING the director's ruling, as rulings
(a) and the second ruling were for the pilot. The enumeration and
the power tests are in `binding-delta.txt`.

## Run 1 stopped; the --input-root fix and run 2 (2026-12-10)

**Run 1** was submitted at M `40cd9479`, with `PW=…/ensemble-latredump-20261209`.
- The dump job 62943841 PASSED: 10/10 steps rc 0, 20 dumps.
- The main job 62943843 then exited 3:0 after 57 s. All ten `table-<E>` steps exited 8 with `ensemble_data: STOP: a named read lies outside the allowed roots (out-root, wrapper, producer, --input-root): …/dump/dumps/lat_<E>.npz`.
- Receipts: `fetch-20261210T051307Z/` and `fetch-20261210T075901Z/` on `run/latredump-submit-40cd9479`.

**Cause.** ensemble_data's allowed-roots guard (177549ab2) lets a step read only under:
- its `--out-root`;
- the wrapper and the producer;
- the `--table` directory;
- each `--input-root`.

`run_latredump.wrapper_cmd` passed no `--input-root`. Two kinds of read were therefore refused:
- the dumps each argv names (`--npz`, `--bkg`, under `PW/dump/dumps`);
- on the repeat, main's `argv.json` (under `PW/main/inputs`).

The tests missed it because `test_latredump.py` ran a fake wrapper that never made that check.

**Fix.**
- `input_roots(a)` adds `--input-root PW/dump/dumps` to every wrapper command. On the repeat it also adds `--input-root PW/main/inputs`.
- `test_latredump.RealWrapperRoots` runs the whole chain on the fake world and records each argv the driver handed the wrapper. It then replays each argv through the REAL `ensemble_data.main`, with `ess.PROTECTED` set to the world, until its `check_reads_within` returns.
  - It was RED at 40cd9479: 30/30 argvs. The 20 main argvs stopped on the dumps and the 10 repeat argvs on main's argv.json (`inputroot-fix-20261210/red-at-40cd9479.txt`, made by `red_mirror.py`).
  - It is GREEN at the fix.
- Mutants IR1–IR4: 4/4 killed, each by RealWrapperRoots (`mutants-latredump-inputroot-run1.txt`; the run started before commit 0607b3c9, and the files it tested are unchanged in that commit).

**Run 2** runs in a NEW `PW=…/ensemble-latredump-20261210` (the director's ruling, option A): a full dump → main → repeat. The run-1 PW is left untouched: eav139 binding 2 reads its dumps, and the hold above still applies to it.

**Sweep (the director's ruling).** `inputroot-fix-20261210/sweep_real_roots.py` replays every committed ensemble_data command on main through the real check, in a mapped `/pscratch` tree (`sweep-real-roots-run2.txt`, hardened after read 1).
- pilot-c: all 8 entries PASS (`pilot-members.json`: the table step and m1–m4; `smoke-members.json`: the table step and m1).
- The FROZEN pre-guard tables STOP as jobs 62899491/2 did (`pilot-20261208`, `repilot-lr`'s table step). This shows the replay catches the defect.
- The `ens_*` wrappers (m5–m7) are not ensemble_data entries: they install no read guard.

**Read 1 (codex-school2, gpt-6.2-sol, high): NOT READY, on the evidence, not the fix.** The report is `inputroot-fix-20261210/read-1/`. The reader found the roots covered for the table step, the main member and the repeat member, and no missing-directory race. Its remaining points, and what was done:
- *Run-time opens under the installed audit hook are not proven by a replay that stops at the static check.* This is accepted as a residual. Its only evidence is from a real node: pilot-c re-smoke 2 (jobs 62944610/62944612, `smoke-pass.txt`) ran the same `ensemble_data.py` blob (`cbf4d99c…`) and the same `setup_salloc_env.sh` (`ea3c6998…`, TMPDIR on /pscratch), with writer s5p_numerics, under the guard, to PASS in both passes.
  - Its producer differs from §8's (`abdc88c5`, against `c1cba7bf`), but `s5c_unfold.py` is identical (`510d749a…`).
  - §8's `s5p_numerics.main` reads only `--npz` and `--bkg` (both now roots). It gets no `--eavail-ratio`.
  - If run 2's main still stops, it stops at once, before any GPU work, and the job is not retried.
- *Gaps in the sweep's mapping and counting* (bare `/pscratch`; `/global/cfs` as protected; `--opt={W}/…`; the working tree against HEAD; zero ACTIVE replays counting as success; other ensemble_data spellings). All are fixed in the sweep script and re-run as run2: the results are unchanged.
- *`red_mirror.py` did not enforce its own result.* It now exits 0 only if 30/30 subtests fail on the roots STOP.
- Mutants IR1–IR4: 4/4 killed, each by RealWrapperRoots (`mutants-latredump-inputroot-run1.txt`; the run started before commit 0607b3c9, and the files it tested are unchanged in that commit).

## Run 2 stopped on the GPU packing; the --gres=none fix and run 3 (2026-12-10)

**Run 2.** GO DIR-GO-LATREDUMP2-20261210, PW `ensemble-latredump-20261210`, M 041f54df.
- Dump 62951478 COMPLETED 0:0, PASS, 09:50:00–10:43:37Z. Its three waves of steps each started together (spread 0 s).
- Main 62951480 started at 11:18:30Z on nid001221.
- Fetch #3 (`run2-fetch-20261210T113106Z/`, 5481c4bf on `run/latredump2-submit-041f54df`) showed `gres/gpu:a100=4` in the AllocTRES of every step. As a result:
  - the ten table steps ran one at a time, 16–17 s each;
  - member BeamAngleX_0 ran alone from 11:22:06Z.
- Ten members in series would have left at most 518 s each before the 01:30 TL. So the director cancelled main and repeat (DIR-GO-LATREDUMP2-CANCEL-20261210):
  - cov2d ran `scancel 62951480 62951483` at 11:38:33–11:38:51Z;
  - main ended CANCELLED at 11:38:41Z after 00:20:11;
  - repeat never started;
  - the dump and the PW are untouched.
- The receipt is `run2-cancel-20261210T113827Z/s.out` at 4d16a223. cov2d committed it on `run/fs4-t0-smoke-receipts-20261210`, and it lands from there; it is not copied here.

**Cause.** An srun step with no GRES option inherits all four of the job's GPUs, so srun holds each step until the one before it ends. pilot-c's smoke 62927881 found this on 2026-12-09 and fixed it in pilot-c's own package (`make_pilot_c.py` GRES_NONE, `check_packing.py`). This package's `SRUN_GPU` never had the option, and its tests replaced srun by nothing, so the defect could not show locally.

**Fix.**
- `SRUN_GPU` ends in `--gres=none`, and `parse()` refuses a non-empty GPU step launcher without it.
- No step uses a GPU: the GPU-free scan below. pilot-c's re-smoke 2 also PASSED with `--gres=none` on the same wrapper.
- The dump job's launcher (`SRUN_DUMP`, a CPU job with no GRES) is unchanged; run 2's dump waves started with a spread of 0 s.
- The PW is now `ensemble-latredump-20261210b`, because the login refuses a PW that exists. Run 2's PW holds its dumps.

**`check_packing.py`** is the fetch check the director asked for:
- no step of an `enslat_*` job holds `gres/gpu`;
- each wave (the table's endpoints in order, LANES at a time: dump steps; `table-*` then member steps in main; member steps in repeat) is either absent or complete;
- the starts within a complete wave spread ≤ 5 s;
- a COMPLETED job has every wave.

Run it on every fetch OUT:

    python3 -I -B check_packing.py <fetch>/s.out tables/latredump.json     # 0 PASS, 1 FAIL, 2 unreadable or nothing checked

A FAIL at any fetch is a STOP to the director. On run 2's fetches (`gresfix-20261210/packing-run2.txt`):
- #2 gives PASS (the dump's three waves);
- #3 gives FAIL: 11 steps hold GPUs, the table waves spread 51, 50 and 17 s, and member wave 1 is partial.

**Tests.** The new tests are `GpuSteps` (4, with read 1's) and `Packing` (11).
- `GpuSteps` covers: the default launcher; the refusal; and that every main and repeat step runs under `--gres=none`, logged by a fake srun.
- `Packing` uses synthetic sacct blocks: a packed run; a step holding GPUs; the 5 s boundary; a partial wave; run 2's serialized shape; a missing wave; a foreign step; nothing to check.
- RED at the pre-fix driver: 5 failures in `GpuSteps` (`gresfix-20261210/red-at-main.txt`).
- GPU-free: pilot-c's `gpu_free.py`, run unchanged over §8's producer c1cba7bf and the `s5p_numerics` writer by `gresfix-20261210/gpu_free_latredump.py`: GPU-FREE PASS, 0 unallowed findings (`gresfix-20261210/gpu-free-latredump.txt`).
- Mutants P1–P2 and K1–K10 are all killed (`mutants-latredump-gres-run1.txt`).

**TL arithmetic (run 3).** There is no measured lateral member time. BeamAngleX_0 was still running 542 s in at fetch #3, and the cancel readback has no step rows, so its full time is unknown. The budget uses pilot-c's measured member times, 756–840 s at 4 lanes, and states the break-even.

| job | TL | measured or assumed | at M = 840 s | break-even member time |
|---|---|---|---|---|
| main | 01:30:00 = 5400 s | start to first step 40 s (run 2); 3 table waves × 17 s = 51 s (run 2); 3 member waves (4, 4, 2) × M; after the waves ≤ 300 s (not measured; budget) | 40 + 51 + 2520 + 300 = 2911 s (54 %) | M ≤ (5400 − 391) / 3 = 1669 s = 1.99 × 840 |
| repeat | 01:30:00 = 5400 s | 40 s + 3 × M + C-REPEAT and record ≤ 300 s | 2860 s (53 %) | M ≤ 1686 s |
| dump | 01:15:00 = 4500 s | unchanged; run 2 measured 3217 s (waves 824, 886, 1432 s) | 3217 s (71 %) | — |

The reserve is the same as run 2's: CPU 1.25 node-h, GPU 3 node-h (2 jobs × 1.5 h TL), pscratch 43 GB, CFS 0.

### Read 1 of the --gres=none fix (Copilot, `gresfix-20261210/read-copilot-1/`: NOT READY), and what changed

The reader was the Copilot CLI with `--model auto`, which ran gpt-6-luna (0.66 AI credits, 1 premium request). The packet was taken at `b058bc9e`.

- **MAJOR 1: an empty `--srun-gpu-json '[]'` passes `parse()`.** `[]` is the tests' no-op launcher, and it runs the step without srun. It cannot reach the node: the bound job script calls the driver once per pass with no launcher option. Fix: `test_the_job_script_runs_the_driver_with_its_default_launchers` pins this, and mutant J12 (the job script empties the GPU launcher) checks the test kills it.
- **MAJOR 2: a FAILED or CANCELLED job with one packed wave printed PACKING PASS.** Fixed: a wave with no step is a FAIL in any job that has ended. Only a live job (RUNNING, COMPLETING, …) reports it as not reached. Covered by test `test_a_missing_wave_fails_in_every_ended_job` and mutants K4 and K14.
- **MINOR 3: a fetch can land between two lanes of one wave.** `waves()` starts its lanes one after another, so a fetch can see only some of a wave's steps. Fixed: in a live job, a partial wave whose steps are each at most 5 s old (ElapsedRaw) is reported as starting and checks nothing; anything older is still a FAIL. Run 2's lone BeamAngleX_0, 542 s old, stays a FAIL. Covered by test `test_a_wave_caught_starting_checks_nothing` and mutants K11–K13.
- The reader confirmed that the main and repeat passes share the default launcher, that the dump launcher is separate, and that `Unknown` starts and the batch and extern rows are handled.
- Mutants P1–P2, K1–K14 and J12: run 2 (`mutants-latredump-gres-run2.txt`, 17): baseline PASS, 16 killed, K12 SURVIVED, because the ended-job case also had missing waves, so it failed for another reason. The test gained an ended job whose only fault is a young partial wave; run 3 (`mutants-latredump-gres-run3.txt`: K11–K13) killed all 3. `mutants-latredump-gres-run1.txt` is the 12-mutant run before this read.

## Run 3 passed; this package is FROZEN (2026-12-10)

Run 3 used GO `DIR-GO-LATREDUMP3-20261210` at M `153429a9`, with cov2d fence `63ad22f5` (CLEAR). It was submitted 16:21:01–16:22:47Z with rc 0 (`run3-20261210T162101Z/`). The PW was `ensemble-latredump-20261210b`.

| job | id | sacct | elapsed / TL | prediction above |
|---|---|---|---|---|
| enslat_dump | 62963094 | COMPLETED 0:0 | 2990 s / 4500 s (66 %) | 3217 s (run 2) |
| enslat_main | 62963095 | COMPLETED 0:0 | 2614 s / 5400 s (48 %) | 2911 s |
| enslat_repeat | 62963096 | COMPLETED 0:0 | 2529 s / 5400 s (47 %) | 2860 s |

Source: `run3-fetch-20261210T204139Z/s.out` lines 7, 20 and 43. The job logs in the same file say `dump: PASS` (:65), `main: PASS` (:162), `C-REPEAT PASS` and `repeat: PASS` (:295–296).

- **Packing: PASS.** `run3-check-packing.txt` holds each invocation, its stdout and its rc for all three run-3 fetches. The two early fetches found every job PENDING (`PACKING NOT CHECKED`, rc 2). The final fetch printed `PACKING PASS` (rc 0) over 12 waves, each with a start spread of 0 s. Every member step's AllocTRES is `cpu=32,mem=56G,node=1`; `gres/gpu` appears only on the job, batch and extern rows.
- **The first measured lateral member time.** sacct ElapsedRaw of the non-table member steps:
  - main: n = 10, 787–839 s, median 808 s, mean 809.5 s;
  - repeat: n = 10, 804–827 s, median 812 s.
  Both are about half of the break-even M above (≤ 1669 s and ≤ 1686 s).
- **The live start+10 fetches were missed.** Start checks ran every 30 min, so the dump's start+10 (17:15:46Z) fell between them. Then the lane was capped while main and repeat ran. Packing was checked after the run ended, from the sacct records, which keep each step's AllocTRES and start time. The director's rule for future runs: schedule the start+10 check at the job's start time, not on a fixed cadence.
- **`JobHeldUser` in sacct's Reason for the dump is expected.** `latredump_login.sh` submits the dump with `sbatch --hold` and runs `scontrol release` once the other two jobs are in. sacct keeps the submit-time reason, while squeue shows the current one.

Receipts for all three runs are on main through this PR. Run 2's cancel receipt stays at `4d16a223` on cov2d's `run/fs4-t0-smoke-receipts-20261210` (`run2-cancel-20261210T113827Z/s.out`) and is cited here, not copied. `docs/orchestration/login-pins.txt` now lists this package as FROZEN. The run-1 PW (`ensemble-latredump-20261209/dump`) is held for eav139 through its binding-2 production run.
