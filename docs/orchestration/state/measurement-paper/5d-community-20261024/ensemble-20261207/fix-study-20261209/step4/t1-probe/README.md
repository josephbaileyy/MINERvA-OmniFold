# Fix study step (iv), T1: the prep-cost probe

**What it is for.** The compute-director's direction of 2026-12-10: measure prep's threading on the real set build
before the T1 runner (W-T1d) is written, and design a separate parallel prep job, 8 per node, in debug if it fits.
T1 has 59 member preps (STEP4-T1-INTERFACE-SPEC.md §2; the S member reuses step (iii)'s set in place). The GO
prices them at the upper bound, 59 × 609 s / 8 lanes = 1.25 node-h, until a measured T1 prep exists.

**What is measured now, and what is not.**
- Measured: step (iii)'s job 62947303 took 609 s from sacct Start (2026-12-09T22:47:38 PT) to its first task's start
  (`../../step3/run/receipts/fetch-62947303/root/logs/E1_-.start`). That covers env setup, the input digests, the
  load, the base construction and the build of 3 sets × 4 roles.
- Not measured: the split by set or by role, the CPU / wall ratio, and the peak RSS. No step (iii) receipt times the
  prep's phases.

**The probe.** It runs eight copies of step (iii)'s S-member prep at once on one debug node: `fb_pilot_s.main prep`,
unchanged, on the same stability input. Each copy builds **set E1 only**, as a T1 member prep does. Two changes, both
made by rebinding names the bound code resolves at call time (no bound file is edited):
- the build is handed `{"E1": E.SETS["E1"]}`;
- each phase is timed, wall and CPU: the digests, the npz load, the construction, the role matrices, the build, and
  each (role, feature) placement.

Each copy's record also holds its CPU / wall (near 1 means single-threaded), its peak RSS (`VmHWM`), and the most
threads it ran. It also compares each built E1 role file with step (iii)'s set at `pfbs-20261210/edges`, whose
INDEX is at sha256 `8c9e81f5…`. Equal files mean the measured build is the real one. The probe's edges are used by
nothing.

| file | is |
|---|---|
| `nd-unfolding/fs4_t1_prep_probe.py` | `run` starts N `child` copies at once and writes `<root>/probe.json`. |
| `nd-unfolding/sbatch_fs4_t1_prep_probe.sh` | One debug node, 0:30, 8 copies. Before anything is read, it refuses: outside Slurm; on a QOS other than debug/debug_*; on a TimeLimit other than 00:30:00; on another pin or a modified or untracked file in the deploy; on an existing root; when the reference INDEX is not at its sha256. It reads only the staged inputs (`ensemble-stage-20261208/inputs`). |
| `nd-unfolding/tests/test_fs4_t1_prep_probe.py` | 20 tests. On step (iii)'s synthetic experiment: the E1-only build equals a full build's E1 files; every role and feature is timed; the rebindings are restored; the digest, load and construction are timed; the copies run concurrently; a failed or unequal copy fails the run; a reference INDEX not at its pin fails the comparison. On the job: each refusal, with stubs, including an untracked file. |
| `nd-unfolding/tests/fs4_t1_prep_probe_mutation.py` | 25 mutants. 24 are killed by their named test. 1 is exempt with its reason: a failed `git status` reads as dirty, which is the T0 job's form. |

**Cost and fence (for the GO request, after this merges at M).**
- Cost: 1 debug node, `--time=00:30:00`, so at most 0.5 node-h. Step (iii)'s 609 s for 3 sets suggests about 10–15
  min with 8 copies, so about 0.2–0.25 node-h.
- Writes only under a new root, `/pscratch/sd/j/josephrb/fs4-t1probe-20261210`, plus the job's `.out` beside it.
- Reads the staged npz and bkg, the deploy, and `pfbs-20261210/edges/INDEX.json` with its E1 files (read only).
- Job name `fs4_t1_prepprobe`, in family `fs4_`, whose notice is acked. The chain plan (deploy, then sbatch, then a
  start+10 status, then the fetch of `probe.json`, the children's records and the `.out`) is committed to its run
  branch before C1.

## Receipts (clean clone at `f6b6f17d`, `receipts.sh`)

| file | result |
|---|---|
| `tests_lightgbm.txt` | 20 tests OK, LightGBM 4.6.0 |
| `tests_laptop.txt` | 20 tests OK |
| `mutation.txt` | `MUTATION CHECK :: PASS (25 mutations)` |
| `tests_s1_inventory.txt` | 237 OK (2 skipped). `sbatch_fs4_t1_prep_probe.sh` is classified OUT-OF-SCOPE; OUT-OF-SCOPE goes 127 → 128, NEITHER 335 → 336 |
| `tests_t0_paths.txt` | 11 OK: T0's path test (STEP4-T0 test 3) over every step (iv) file, these included. At `a4f557bf` two mutants and one assertion named original paths literally; `f6b6f17d` builds them at run time from the bound records |
| `syntax.txt` | `bash -n` on the job; 3 files parsed at the 3.9 grammar; clone status 0 lines |
| `pycache.txt` | 0 `__pycache__` directories |

## The second read

One read: Copilot CLI, model `gpt-6-luna` (from its usage record), of the probe at `0478efce`. The prompt, the report
and the run record are in `read-copilot-1/`. It found 3 MAJOR and 3 MINOR; each is fixed with a test and a mutant, or
documented (the nested timings). See `DISPOSITIONS.txt`.

- The run passes only if every copy compared equal with the reference, and the comparison is required.
- Untracked files in the deploy refuse.
- Each copy checks the reference INDEX against its pin, on the same bytes it compares with.
