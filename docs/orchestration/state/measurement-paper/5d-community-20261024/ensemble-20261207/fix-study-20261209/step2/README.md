# Fix study, step (ii): the divergence test (code, plan and GO items)

**By** the limitation-resolver lane. **Governing text:** `../FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac71495…`),
§1.3 (G0, G1) and §2, bound by `DECISION-20261209f`. Binding authorized no compute; this step runs only under the
compute-director's GO. **Nothing has run on the cluster.**
<!-- absence-ok: an operational status of this step, not a claim that a result does not exist -->

## The code, at `b316464d4650b95b32b849b87489749bdab85b80`

| file | role |
|---|---|
| `nd-unfolding/fs_divergence_probe.py` | the tracer, installed over RS1's A0 runner path (`esp.main` control stability), one pair per process |
| `nd-unfolding/fs_divergence_analyze.py` | G0 and G1 from the five traces; copies RS1's base O_NOATIME first |
| `nd-unfolding/sbatch_fs2.sh` | one node, five lanes of 32 threads, then the analysis on the node |
| `nd-unfolding/tests/test_fs_divergence.py` | 35 tests, real LightGBM 4.6.0 unfolds on RS1's fixture (27 skip without LightGBM) |
| `nd-unfolding/tests/fs_divergence_mutation.py` | 10 mutants, all killed (baseline first, on a copy) |

The bound pipeline modules are byte-equal to RS1's deploy `e306087e` (`git diff --stat e306087e` is empty for them),
and `rounding_mechanism_probe.py` is RS1's bound blob `8465d84f`. So G0 (a) compares like with like.

## The run

- **Five unfolds, one wave:** `fs2_base_a` and `fs2_base_b` (the float32 base, `-:-`, separate processes), and
  `fs2_j1`–`fs2_j3` (protocol jitters 1–3), on RS1's stability input (§2.1).
- **The root:** `/pscratch/sd/j/josephrb/fs2-20261209`. **Job name:** `fs2_div` (a new family: the GO must reach every
  fenced lane, cov2d included). It reads no COV2D input. Its inputs are the stability npz/bkg and RS1's pinned base
  `/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A0/rs1_A0_b-_j-.npz` (`fd9f4b35…`, read O_NOATIME).
- **Time and charge:** `--time=00:20:00` on one exclusive CPU node, i.e. **0.333 node-h charged**. That is above
  §8's 0.25: the in-job read (base-model rescoring of 16 stages × 3 pairs) and the bin dumps are added to the
  unfolds' 408–657 s. If the director holds 0.25, the time becomes `00:15:00`, a one-line change with a new sha.
- **The connect:** `connect/fs2_launch.sh` (sha256 `2fc0946246500dc8d4218a08f4a969882a0cffb11b54864f458b36a59add9941`) runs `connect/fs2_submit.sh` (sha256 `dfa18dfc09d7672bd047e5ef0d6f3bdc26e1111028ee76113dfa7de0b06dbb22`) with
  argument `dfa18dfc09d7672bd047e5ef0d6f3bdc26e1111028ee76113dfa7de0b06dbb22`.
  - The Mac side refuses unless the submit script has that sha256 and NERSC's status API reports Perlmutter `active`.
  - On the login node, the submit script refuses (fail closed) on any of these:
    - an `fs2_div` job present, or the root existing;
    - any `cov2d-*` job queued or running;
    - the price above half the iris balance;
    - RS1's base not at its pin;
    - a dirty deploy, a blob or the declaration off its pin;
    - a queue other than the one computed here (`0b726743…`);
    - the analysis not importing;
    - an environment other than RS1's (python 3.11.14, lightgbm 4.6.0, scipy 1.16.3, numpy 1.26.4);
    - a failing `sbatch --test-only` smoke;
    - a TimeLimit other than `00:20:00`.

## What the director rules with the GO

1. **The time:** 0.333 node-h (`00:20:00`, recommended), or 0.25 (`00:15:00`).
2. **G1's structure definition.** Under the protocol jitter, every distinct value moves, so LightGBM's bin bounds
   (midpoints of distinct values) and hence the thresholds in the model text move in their last digits even when
   every training row keeps its bin index. Read literally (§2.2, thresholds at {:.17g}), such a stage reads
   STRUCTURE-FIRST, "fixed bins cannot be the whole fix", although fixed bins would freeze those thresholds.
   - The code records both readings: `declared` and `bin_space`. In `bin_space`, each threshold is its bin-space
     index on the training rows, and a value-only change is reported as `threshold_values_differ`.
   - **Recommended:** G1 reads `bin_space`, with `declared` printed beside it.
   - **Default if no ruling:** `declared`, as bound.
   - The run is the same either way; only the read differs.

## After the job

A status check at start + 10 min. The receipt goes under `step2/receipts/`: the connect log, the job's
`log/` (SHA256SUMS, DONE or FAILED), `read/fs2-read.json` and `sacct`. G0 and G1 are reported to the director against
§1.3. Step (iii) is submitted only if G0 reads HOLDS.
