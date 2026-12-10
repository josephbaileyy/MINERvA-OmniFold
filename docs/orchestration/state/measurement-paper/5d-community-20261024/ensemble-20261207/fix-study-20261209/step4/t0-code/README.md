# Fix study step (iv), the T0 code: W1–W3 (tier3-design)

**What this is.** The code for step (iv)'s T0 cells, W1–W3 of `../STEP4-T0-INTERFACE-SPEC.md` (§3, the §9 rulings)
and its AMENDMENT-1 (§A: one unfold per row, the multi-node debug runner, the full run's readout prerequisite).
W4 and W5, the pairing manifest and the readout, are fs4-readout's (`fs4_manifest.py`, `fs4_readout.py`), in their
own PR. This code authorizes no compute. The compute-director binds it and GOs each submit.

**No bound file is edited.** Each change sits in a new file and rebinds names the bound code resolves at call time.
`tests/test_fs4_t0.py` pins the runner's parent, `sbatch_fd_stab.sh`, at `8fbfb703…`.

## The files

| file | what it is |
|---|---|
| `nd-unfolding/fs4_t0_entry.py` | the entry point of every new row (W1, W2, the witnesses) |
| `nd-unfolding/fs4_t0_queue.py` | the queue generator (W3): `queue.tsv`, `smoke.tsv`, `truth-control.tsv`, `shard-8-0..7.tsv`, `shard-1-0.tsv`, `products.tsv` |
| `nd-unfolding/fs4_t0_queue.sha256` | those 13 files' sha256s, made at the GO root `/pscratch/sd/j/josephrb/fs4-20261210`; the job reads only files that match it |
| `nd-unfolding/sbatch_fs4_t0.sh` | the job (W3): `sbatch_fd_stab.sh` with only `tests/fs4_t0_derived.py`'s lines changed |
| `nd-unfolding/tests/fs4_t0_derived.py` | that table, and the derivation the test replays byte for byte |
| `nd-unfolding/tests/test_fs4_t0.py` | spec §4 tests 1–4, 7 and 8 |
| `nd-unfolding/tests/fs4_t0_mutation.py` | the mutation check: each test named by a mutant it must kill, or exempt with its reason |

### W1: the B0 install (`fs4_t0_entry.py --install B0`)

- The bound runners call `s5e_candidate.install(a.config)` with `"R"`, since argparse allows nothing else. Inside the call, the
  rebound install installs `B0`.
- On the C3 rows, `s5e_candidate.py --candidate B0` must match `--install`.
- The install must run exactly once before the product is written, or the write refuses.
- The cell's B factor is `meta["code_sha256"]["candidate"]`. Under B0, `meta["config"]` still reads `"R"`; a test
  records this trap.

### W2: the signal-only expectation closure (`--signal-only`)

- `s5n_pseudo.build_pseudo` gets `no_background=True` inside `s5p_nullexp.build`'s expectation branch only; any other
  call refuses.
- The write refuses unless the product reads no background events and no refinement.

### The witnesses: `meta["fs4"]`, one block on every new product

| key | what it holds |
|---|---|
| `install`, `install_calls` | the install and the number of times it was called |
| `refine_fits` | every refinement classifier's parameters, through `s5n_pseudo.recorded_classifier` |
| `signal_only` | true on the E_sig rows only |
| `opened`, `opened_roots` | every file opened under the staged bank and detector roots (an audit hook) |
| `entry`, `code_sha256` | the entry kind, and this module's and `relocation.json`'s digests |

The hook refuses any open, listing or chdir at or under an original root: relocation's two original roots and the
detector dump's parent, and each original input with its directory. It checks each path as named and with symlinks
resolved, and resolves a listing by descriptor (an unreadable descriptor refuses). Every forbidden string is built at
run time from `relocation.json` and the FD-STAB queue's own lines, both pinned by sha256; the builder fails closed
(each input named by exactly one absolute path). No file here has a literal copy.

The truth control runs through `fs4_t0_entry.py --audit-only`: the same hook, with no rebinding, and a record of what
it opened (`log-smoke/truth-control.fs4.json`).

**The (T0,R) witnesses** run through `fs4_t0_entry.py --install R` like every new row. Under R the install is the
bound one, so W1 changes nothing for them; the entry gives them the audit block every new product carries.

### W3: the queue

There are **117 one-unfold rows**: (T0,B0) S 52, B 18, C3 40 and E_sig 1, plus (T0,R) E_sig 1 and five witnesses.

- **The witnesses:** S j1 and j4, B nominal (= `E_bkg^R`), and C3 s800000 and s800004.
- **The smoke** is 8 rows, first in the queue: the five witnesses, both E_sig, and the B0 S j1.
- **Splitting:** each row is its committed source row with only §2.3's columns changed. The pairs and the seeds are
  split one per row (AMENDMENT-1 §A(1)).
- **The shards:** the other 109 rows go to two shard sets, longest first. `shard-8-0..7` holds 8 disjoint
  shards, one per node. `shard-1-0` holds all 109, for the 1-node fallback.

### W3: the job

- **The smoke:** the header default, debug QOS, 1 node, 0:30. The truth control runs first, on the bound
  closure_nuwro line at the staged paths, then the 8 rows.
- **The full run:** `--qos=regular --nodes=8 --time=0:45`, set at submit, with `regular 00:45:00` as the job's
  sixth and seventh arguments. This is the compute-director's ruling of
  2026-12-10, since on job 62947303's ratios the full run projects to 27.1 min, over debug's 25-min margin. It
  refuses without the smoke's DONE and without READOUT rc 0, and accepts 8 nodes or 1 and nothing else.
- **The 1-node fallback** is this job at `--nodes=1` on `shard-1-0`. It is the one-node runner that AMENDMENT-1's
  fallback names: the same lanes, queue and gate. `sbatch_fd_stab.sh` itself cannot run this queue, because it
  requires its own dry mode's `dry.tsv` and `log-dry`.
- **The lanes:** the bound xargs/gate pipeline, byte for byte, in one `srun` step per node, with that node's shard,
  its log and a cap of CAP_LEFT/n.
- **The job's own limits** (LR's read). Before anything is written, the job refuses unless:
  - `CAP_LEFT` is a positive decimal;
  - the queue files in OUT match `fs4_t0_queue.sha256`;
  - Slurm's readback (`scontrol show job`) shows the mode's QOS (smoke `debug` or `debug_*`; full the GO's, the
    sixth argument, or `<qos>_*`) and TimeLimit (smoke `00:30:00`; full the GO's, the seventh argument);
  - CAP_LEFT/n × 3600 fits TimeLimit less the time already spent and a readout reserve (300 s smoke, 600 s full;
    no measured basis yet, and the smoke's readout log times it).

  The cap check runs again at T0, after the truth control, and STOPs there if it no longer fits.
- **Fail-closed checks the parent lacks:** a failed `git status` counts as a dirty deploy; a failed products
  SHA256SUMS fails the run.
- **A readout rc other than 0 fails the job** (sacct reads FAILED). The full run still refuses without READOUT = 0.
- **Threads:** the lanes unset `SLURM_CPUS_PER_TASK`. A C3 row, which names no `--threads`, then gets
  s5n_pseudo's default of 32, as in s5e's own 32-CPU steps.
- **The CPU check:** each node's step must see the batch step's `nproc`.
- **The last step:** fs4-readout's manifest and readout, with argv as that lane fixed it; their rc is written to
  READOUT.

## Premises the local tests cannot settle

The smoke on Perlmutter settles each of these.

1. **The srun step.** `srun --cpus-per-task=$(nproc) --cpu-bind=none --exclusive` gives a step the whole node. The job
   checks it per node (rc 7). How fast 8 × 32 threads run inside the step is measured by the smoke's wall time. If
   that projects the full run past 0:45 at 8 nodes, the full run takes 1:00. The 1-node fallback is used only if
   8 nodes are refused, or if the smoke's times are far over the projection.
2. **The opened files.** On real inputs, the closures open only pinned relocation entries. On the fixture,
   `--no-nuisance` opens only `cv.npz`. The 32 staged-unpinned files are listed by the bound globs, never opened.
3. **Grouping does not change bytes.** One unfold per row reproduces a product made inside a committed group:
   the smoke's j4 and s800004 witnesses.

## The two reads of `ebc8c111` and their dispositions

LR (CHANGES REQUESTED, bound by the director) and a codex-school second read (gpt-6.2-sol, packet-only: 6 BLOCKERS,
3 MAJOR, 2 MINOR) are disposed of in `DISPOSITIONS.txt`; the second read's records are in `read-codex-school-1/`.
Each fix has a test and a mutant that removes it, killed by that test.

## Receipts

`receipts.sh <head> <source> <venv python> <out>`, at the code commit, from a clean clone.

| file | what it shows |
|---|---|
| `tests_lightgbm.txt` | the 63 tests OK under Python 3.12.2, numpy 2.2.6, lightgbm 4.6.0 |
| `tests_laptop.txt` | the 63 tests OK under Python 3.12.2, numpy 1.26.4, no lightgbm |
| `tests_s1_inventory.txt` | `tests/test_uq_remediation.py` (the S1 inventory) OK: 237 tests, 2 skipped |
| `mutation.txt` | the unmutated suite OK in the mirror (63 tests); 69 of 69 mutants killed by their named tests; `MUTATION CHECK :: PASS` |
| `syntax.txt` | `bash -n` on the job and each Python file parsed at the 3.9 grammar, exit 0; the clone left clean |
| `queue.txt` | the generator at the GO root: 117 rows, smoke 8, shard sets 8 (14,14,14,14,13,13,13,14) and 1 (109); each output's sha256, and all 13 OK against `nd-unfolding/fs4_t0_queue.sha256` |
| `pycache.txt` | no `__pycache__` in the clone after the direct test runs |

All seven are at code head `e349ae16`, the fix round. The earlier set, at `ac981b79` (43 tests, 43/43 mutants), is in
this file's history; the run before it, at `8d645815`, found 4 mutants surviving by test attribution.
