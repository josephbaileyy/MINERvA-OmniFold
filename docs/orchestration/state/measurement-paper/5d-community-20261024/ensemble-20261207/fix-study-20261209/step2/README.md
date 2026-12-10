# Fix study, step (ii): the divergence test (code, plan, Amendment A1)

**By** the limitation-resolver lane. **Governing text:** `../FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac71495…`),
§1.3 (G0, G1) and §2, bound by `DECISION-20261209f`. Binding authorized no compute; this step runs under the
compute-director's conditional GO of 2026-12-09 (conditions a–e below). **Nothing has run on the cluster.**
<!-- absence-ok: an operational status of this step, not a claim that a result does not exist -->

## The code

| file | role |
|---|---|
| `nd-unfolding/fs_divergence_probe.py` | the tracer, installed over RS1's A0 runner path (`esp.main` control stability), one pair per process |
| `nd-unfolding/fs_divergence_analyze.py` | G0 and G1 from the five traces; copies RS1's base O_NOATIME first |
| `nd-unfolding/sbatch_fs2.sh` | one node, five lanes of 32 threads, then the analysis on the node |
| `nd-unfolding/tests/test_fs_divergence.py` | real LightGBM 4.6.0 unfolds on RS1's fixture; the LightGBM tests skip without it |
| `nd-unfolding/tests/fs_divergence_mutation.py` | the mutants, each killed (baseline first, on a copy): `mutants-fs2.txt`, 17 of 17 |
| `connect/fs2_submit.template.sh` | the submit script's source; `connect/fs2_submit.sh` is generated from it |
| `connect/gen_fs2_connect.py` | fills the template from computed values: blobs and the declaration at a commit, RS1's base pin, and the queue's sha256 from the probe's own `tasks` on the template's inputs |

The bound pipeline modules are byte-equal to RS1's deploy `e306087e` (`git diff --stat e306087e` is empty for them),
and `rounding_mechanism_probe.py` is RS1's bound blob `8465d84f`. So G0 (a) compares like with like.

## Amendment A1 (pre-data, the compute-director's ruling, 2026-12-09)

**G1's structure stage is read in bin space.** Each split's threshold is its bin-space index on the training rows
(`fs_divergence_probe.threshold_bins`: the largest training-row bin index at or below the threshold). Split features,
decision types and the tree topology are compared as declared.
- **Why.** Under the protocol jitter every distinct value moves. LightGBM's bin bounds are midpoints of distinct
  values, so the thresholds in the model text move in their last digits even when every training row keeps its bin
  index. Read literally (§2.2, thresholds at {:.17g}), such a stage reads STRUCTURE-FIRST, "fixed bins cannot be the
  whole fix", whatever the partition does, although fixed bins would freeze exactly those thresholds. The literal
  reading therefore cannot test what G1 is meant to test.
- **What stays.** The declared reading is computed and printed beside it (`reading_declared`), and a value-only
  change is reported per stage (`threshold_values_differ`). Both go into the receipt.
- **When.** Before any data: the run is the same under either definition; only the read differs. The analysis's
  primary reading (`reading`) is `bin_space`, and its record names this amendment (`primary`).

## The run

- **Five unfolds, one wave:** `fs2_base_a` and `fs2_base_b` (the float32 base, `-:-`, separate processes), and
  `fs2_j1`–`fs2_j3` (protocol jitters 1–3), on RS1's stability input (§2.1).
- **The root:** `/pscratch/sd/j/josephrb/fs2-20261209`. **Job name:** `fs2_div`, a new family, so cov2d gets a family
  notice and the connect waits for its ack.
- **The inputs (condition (e)).** The stability npz and bkg are read from the ensemble stage's own copies,
  `/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/{of_inputs_5d,bkg_dump}.npz`. They are the same bytes
  (`07fccc1a…`, `2addac8f…`; `staging-20261208/run-20261208T094415Z/c.out` RECEIPT rows, `equal: true`). The
  originals are on cov2d's protected list (entries 9 and 10), so neither the connect nor the job names them, their
  roots or an ancestor; `tests.Paths` enforces this over the code and connect files and the generated queue (two
  mutants). The submit script reads each input's sha256 O_NOATIME and stops on a mismatch. The third input is
  RS1's pinned base `/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A0/rs1_A0_b-_j-.npz` (`fd9f4b35…`, read O_NOATIME).
- **Price note.** §8 charged 0.25 CPU node-h for this step. The compute-director approved **0.333 node-h**
  (`--time=00:20:00`, one exclusive CPU node) on 2026-12-09 for the bin dumps plus the in-job read (base-model
  rescoring of 16 stages × 3 pairs), on top of the unfolds' 408–657 s: a timeout would cost more than the 0.083 over.
- **The deploy is M,** the merge commit of this step's PR on main (the director's condition (a)), not a branch pin.
  `connect/fs2_launch.sh <submit sha256> <M>` runs `connect/fs2_submit.sh` on a login node with M as its argument.
  The 6 code and connect sha256s at M go to the director before the connect.
  - The Mac side refuses unless the submit script has the sha256 sent, M is 40 hex, and NERSC's status API reports
    Perlmutter `active`.
  - On the login node the submit script refuses (fail closed) on any of these:
    - an `fs2_div` job present, or the root existing;
    - any `cov2d-*` job queued or running;
    - the price above half the iris balance;
    - a staged input or RS1's base not at its pin (sha256 read O_NOATIME);
    - a dirty deploy, M not on `origin/main`, a blob or the declaration off its pin;
    - a queue other than the one computed on the laptop;
    - the analysis not importing;
    - an environment other than RS1's (python 3.11.14, lightgbm 4.6.0, scipy 1.16.3, numpy 1.26.4);
    - a failing `sbatch --test-only` smoke;
    - a TimeLimit other than `00:20:00`.

## The debug-QOS fallback (the compute-director, 2026-12-10)

The first submission, job 62939335 at M `93efb0d2` (root `/pscratch/sd/j/josephrb/fs2-20261209`), queued under
`regular` (`regular_1`) with a test-only start estimate of 2026-12-11 09:55 PT. The fallback resubmits the same job
under `debug`, which on Perlmutter CPU allows 0.5 h, 8 nodes, 5 submitted and 2 running, at charge factor 1, the same as
`regular` (docs.nersc.gov/jobs/policy, "QOS Limits and Charges").
- **The change is in the submit script only.** It passes `--qos=$QOS` (`QOS=debug`) to both sbatch calls; the command
  line overrides `sbatch_fs2.sh`'s `#SBATCH --qos=regular`, so the job script's bytes and every bound blob are
  unchanged. After the sbatch, scontrol's QOS must read `debug` or `debug_<suffix>` (Perlmutter showed `regular` as
  `regular_1`) beside the TimeLimit, or the job is cancelled at once.
- **A new root,** `/pscratch/sd/j/josephrb/fs2-debug-20261210`, because the first root exists and the submit script
  refuses an existing root. The queue's sha256 changes with it.
- **Inside a cov2d window (cov2d's rule, 2026-12-10).** The first job was not in cov2d's registry, so every cov2d
  window refused on it, and the director cancelled it (`receipts/cancel-62939335.txt`). The resubmit runs only inside a
  window cov2d holds: `fs2_launch.sh <submit sha256> <M> <token>` refuses a missing or malformed `ACK-COV2D-…` token
  before any network step, the submit script refuses it again and writes it to the connect log, and the log carries
  scontrol's `JobId=<id> JobName=fs2_div` line, which cov2d's `release --register` cites.
- **Never two `fs2_div` jobs at once:** the submit script still refuses while any `fs2_div` job is queued or running,
  so 62939335 must be cancelled (under the director's GO) before this one is submitted.
- The rule (the director): if the +10 min `squeue --start` still estimates more than about 3 h out, this variant goes
  to the director; if the estimate falls below about 3 h, 62939335 stays queued and this variant is dropped.

## The GO's conditions (the compute-director, 2026-12-09)

- (a) A1 and the price note committed, then hosted record-checks SUCCESS at that exact head, the merge through the
  director, and the deploy from M with the shas re-measured at M.
- (b) cov2d's ack of the `fs2_div` family notice before the connect: at M, cov2d runs its path fence over the
  connect, sbatch and entry-point shas against its protected list and replies CLEAR or REFUSED.
- (c) The smoke list above, fail closed, with the TimeLimit checked against `00:20:00`.
- (d) A status check at start + 10 min. cov2d is told the job id after the sbatch.
- (e) cov2d's condition A, as the director ruled on 2026-12-09: the staged copies, never the originals (above).

## After the job

The receipt goes under `step2/receipts/`: the connect log, the job's `log/` (SHA256SUMS, DONE or FAILED),
`read/fs2-read.json` and `sacct`. G0 and G1 (bin space, with the declared reading beside it) are reported to the
director against §1.3. Step (iii) is submitted only if G0 reads HOLDS.
