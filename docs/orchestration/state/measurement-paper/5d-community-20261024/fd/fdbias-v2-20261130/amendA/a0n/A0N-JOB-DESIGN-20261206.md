# A0-N paired recompute: the batch job (DESIGN, 2026-12-06; NOT RUN, NOT BOUND)

**By** limitation-resolver. **Approved as a design** by the director on 2026-12-06, after their closure review of §7 v3
(`../../AMENDMENT-A-S7-PAIRED-DRAFT-20261206.md`). The approval covers the parent-load deviation and adds three items.
A binding note is the director's. cov2d's fence and ack come before any connect.

## Shape

| | |
|---|---|
| Job | one debug job `fdb_a0n` (a new job-name family): `-A m3246 -q debug -C cpu -N 1 --exclusive -t 00:30:00 --no-requeue` |
| Cost | about 10 min expected; holds 0.5 node-h at most |
| Environment | the root_6_28 conda env, in binding 1's proven activate form (job 62487548, python 3.11.14); threads = 1; Python and NumPy versions recorded |
| Code | a deploy clone at M (a merge on origin/main) in a new job root `/pscratch/sd/j/josephrb/fdb-a0n-run1` (mkdir, never -p) |
| Driver | `a0n_job.py`, running `recompute.py` (§7 v3) on today's producer functions |
| Connect | `connect-a0n-job.sh` (filled from its template by `fill_connect_job.py`), eavail139 b3p's pattern: submit and fetch modes |

## Run order (driver)

1. **Import.** threads=1 is set before NumPy loads. The parent sets the `fork` start method explicitly (addition 3),
   installs the fence, and only then imports NumPy and the producers.
2. **Preflight.** It reads `readset-job.tsv` and `replay.json`, and plans the groups. Stat-only atimes of every input
   go into `atime.json` (before).
3. **Inputs**, once in the parent (the deviation, approved). The children fork after the load and share the arrays
   copy-on-write. So there is one read of the 1.5 GB file, one TOCTOU bracket, and about 12× less memory.
4. **Canary.** One worker per truth runs on its first product in readset order: the lowest seed, and the closure's
   single product. If ANY canary is not PASS (FAIL, refused, missing or an error), the run STOPS. The canary rows are
   written as results, each non-PASS canary prints `[STOP] canary …`, and the job prints `RESULT canary-stop`.
5. **Full.** One worker per truth runs on its remaining products, with nominal split in two (12 workers). r is
   computed once per truth, since it does not depend on the seed.
6. **Self-wall.** At `--wall-s 1500` the job prints `RESULT wall-stop` with the rows it has.

### Condition 1: TOCTOU on the inputs (the director's closure review)

- `lstat`: (dev, ino, size, mtime_ns, ctime_ns) recorded; the file must be regular with nlink 1.
- `open(O_RDONLY | O_NOFOLLOW | O_NOATIME)`; O_NOATIME is required on the job (`--require-noatime`). `fstat` must equal
  `lstat`.
- sha256 streamed through that fd must equal replay's pin, `07fccc1a…`. The npy header scan follows.
- seek 0. `s5c_unfold.load_inputs` and `pvl_lib.npz_axes` read through the **same file object**.
- `fstat` and `lstat` again: any change, or nlink ≠ 1, refuses.

### Condition 2: why pickle is needed

- `nn_dump_inputs.py:101` writes `axes=np.array(names, dtype=object)`, and `pvl_lib.npz_axes` (`pvl_lib.py:58`) reads
  `z["axes"]`. `allow_pickle=False` therefore raises on that member.
- Before any decode, every npy header in the zip is scanned, which reads no data and no pickle. The scan refuses unless
  `axes` is the only object-dtype member, and every member that `s5c_unfold.load_inputs` reads (`s5c_unfold.py:99-100`,
  plus `edges_*`) has a plain dtype.
- So `s5c_unfold.load_inputs`' own `allow_pickle=True` (`s5c_unfold.py:98`) unpickles nothing. The one unpickle is
  `axes`, after the pin and inside the bracket.
- `s5p_truths.load_fine_rho` already uses `allow_pickle=False`.

### The fence (a sys.addaudithook)

- `open`, `os.listdir` and `os.scandir` are refused outside these sets:
  - the declared input paths, exactly (readset-job.tsv rows, plus `/dev/null`, which multiprocessing's child bootstrap
    opens);
  - the deploy tree, the driver's own directory (inside the deploy tree on the job), `sys.prefix`, `sys.base_prefix` and
    `sys.exec_prefix`;
  - `NS/tmp`.
- Writes are allowed only under `NS/out` and `NS/tmp`. A write to any other path, including a declared input, refuses.
- A trip is written through an inherited fd to `fence-trips.log`, raises PermissionError, and ends the job as
  `RESULT fence-stop`, with the `[STOP] fence: …` lines.
- **Addition 3.** Every forked child proves the hook is live in itself before it touches a product. An open of a probe
  path must be refused by the fence, not by the filesystem; otherwise the child writes a STOP and exits 3.
- Tests: a forked child that tries an undeclared open trips the fence. A child with no hook refuses to run. An
  undeclared fine-ρ read (its readset row removed) ends the job as fence-stop.

## Read set (for cov2d)

`readset-job.tsv` (206 rows) is built by `make_readset_job.py` from committed sources only:
- the 201 products and the 4 fine-ρ rows of `readset.tsv`, verbatim. `readset.tsv` itself is unchanged; it stays pinned
  by part 1's connect;
- the bank row is dropped;
- one new inputs row: `/pscratch/sd/j/josephrb/fd-prr-20261108/stage/of_inputs_5d.npz` at `07fccc1a…`, from FD-PRR's
  `receipts-prr/dry/cluster/stage.json` (`files[].copy`). The FD-PRR cap jobs loaded it with
  `--expect-npz-sha256 07fccc1a…`.

How each row is read:

| Input | How | atime |
|---|---|---|
| 200 products | `recompute.read_product`: O_NOATIME, pin, then `xtrue_flat` and `meta` only | unchanged |
| closure_nuwro | strict-A (nlink 1; O_NOATIME with no fallback; atime must be unchanged) | unchanged |
| of_inputs_5d.npz (staged) | the bracket above, O_NOATIME | unchanged |
| 4 fine-ρ npz | the producer's `load_fine_rho` (its own digest check; no O_NOATIME) | **moves**: declared, unprotected, recorded before and after in `atime.json`. A welcome side effect (director): it resets their purge clock |

- `job_fence_check.py` runs `make_readset.fence` on the 206 rows: cov2d's 36 protected paths gave 0 hits, and the 296
  tracked atime-named files gave 0 hits.
- The relations are the same as part 1's: one accepted traversal (`s5p-20260926` above `s5p-20260926/bank_detector`),
  and the closure's strict-A agreement (REF-G1, 2026-12-06).
- **New family, addition 2:** `fdb_a0n` must be known to cov2d's guard, either as a fenced family to exempt while it
  runs or as foreign. This is raised with cov2d at fence time. The submit fence takes cov2d's exact exemptions
  (`FDB_A0N_EXEMPT_JOBS`, id:name pairs); no `fdb_a0n` job can be exempted.

## The connect

### submit

1. **Local gates:**
   - 32 binding files at their filled shas: the A0-N files, the 8 producer modules the recompute imports, and the 10
     ratio and hypothesis sources;
   - M is HEAD, the tree is clean, and M is on origin/main;
   - `readset-job.tsv` and `replay.json` rebuild byte for byte;
   - `job_fence_check.py` gives 0 hits;
   - the cov2d ack and the director's GO ids are present.
2. **Power:** AC, or battery ≥ 40% with the lid open.
3. **Cert:** valid now, with more than 1 h left.
4. **Fences:** caffeinate starts, and every ssh call re-checks it. The queue fence (cov2d's exemptions only) and the
   unlogged-`fdb_a0n` fence must both be clear.
5. **Quota:** showquota, with NEED_BYTES = the deploy clone bound plus a 16 MiB pad.
6. **Inputs:** no path component is a symlink and nothing is missing.
7. **Purge age:** stat-only atimes; an input within 7 days of the 56-day window refuses.
8. **Job script:** `sbatch --test-only`.
9. **Job root:** created with out/ and tmp/, and the deploy clone at M.
10. **Remote check:** the sbatch and the binding list are written, and every binding file's sha256 is checked
    remotely.
11. **CPU balance (addition 1):** `timeout 120 iris` runs in this submit's session. It refuses if 0.5 > (Allocated −
    Charged) − 20.
12. **Submit:** the queue fence runs again, then `sbatch --parsable`, and the job is logged.

### fetch

1. The sacct rows, job.out and job.err.
2. Every `[STOP]` line is printed verbatim for cov2d and the director.
3. A tar of out/'s top-level small files, with each member checked.
4. A STOP exits 8 after the extract.
5. Otherwise the job must be one COMPLETED 0:0 `debug` m3246 `fdb_a0n` row. All 65 debug rows in the repo record QOS
   `debug`.
6. SHA256SUMS must verify the four required files. `preflight.json` must name the job. `fence-trips.log` must be empty.
   The RESULT line must agree with the summary, as `ok` or `fail`.

## Timing (hard)

The purge-age gate counts from the input atimes part 1's stat probe recorded
(`probe-run-1/out-probe.BpbAmj/probe.json`). The oldest are three fine-ρ npz at **2026-11-09 13:28Z**, so the gate
refuses from **2026-12-28 13:28Z**, and their purge window is 2027-01-04.

The staged input npz was not in that probe. The connect's own purge-age listing shows its atime, and it is read
O_NOATIME, so this job does not refresh it. **Connect by about 12-24**, as already planned. A slip past about 12-26
needs the fine-ρ files and the inputs preserved first.

## Outputs (NS/out; no arrays)

- `a0n-recompute.jsonl`:
  - one row per product: truth, seed, path, phase, verdict, and §7's scalar details (bins out of tolerance, first
    failing bin, mask mismatches, sum difference, integrals out), or a refusal reason;
  - one row per truth;
  - a summary.
- `preflight.json` (job, host, versions, start method, threads, inputs record), `atime.json`, `fence-trips.log` and
  `SHA256SUMS`.
- stdout carries the `[STOP]` lines and exactly one `RESULT` line, one of: ok, fail, canary-stop, fence-stop,
  wall-stop or refused.

## Evidence (local, synthetic)

- `test_a0n_job.py`: driver end to end on a synthetic schema, the bracket, the header scan, plan(), and the fence.
- `test_connect_a0n_job.py`: the filled connect against stub ssh, pmset and ioreg, from a sparse clone.
- `mutants_a0n_job.py`: the mutant receipt.
- Receipts are under `receipts/`.

## Limits

- The 139.57 production pass is out of scope (§7:262-263).
- A completed run with a FAIL truth is a result (`RESULT fail`), not a STOP. Only a canary failure stops the run (§7 v3
  step 8).
- The fence covers Python-level opens. C-level opens (dlopen of shared libraries under the env) are not audited events.
