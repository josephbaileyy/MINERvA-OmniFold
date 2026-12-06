# REGCOV split: fetching FD-PRR's alternative-truth closures for the (b1)/(b2) question (design only, 2026-12-05)

**By** limitation-resolver, for the director, cov2d and a GO. **Nothing is written to run, and NERSC is not touched.**
The director ruled on 2026-12-05 that this is to be scoped now as a fetch design only. It is **LAST** in the NERSC
order, after IBUCOV-F's smoke and bulk, P, U-A and binding 2. No region-specific wording depends on it, because neither
(b1) nor (b2) crosses ±2. Until the fetch is committed and read, the record keeps "split information beyond the Tune
prior: UNVERIFIED" (`run-2/gen.json` `split_information_beyond_tune_prior`).

## 1. The question and why these files answer it

- **The question:** does the unfolded (b1)/(b2) split carry data information beyond the Tune v1 prior's W shape? Data
  over Tune v1 is 1.1938 in (b1) and 1.1940 in (b2) (`run-1/gen.json`).
- **What answers it:** FD-PRR's B0 closures (`FD-PRR-DECLARATION.md`; binding 1).
  - They are noise-free and background-inclusive, at split 991000.
  - Each unfolds pseudo-data drawn from a generator-shaped truth with the Tune v1 prior.
  - Each product holds the unfolded fine vector and its truth: `xsec_flat` and `xtrue_flat`
    (`nd-unfolding/s5p_nullexp.py:353`).
  - Projecting both onto (b1), (b2) and (b) measures how much of each truth's split departure from Tune v1 the unfold
    recovers.
  - The A7_mnvtune product (truth = Tune v1) is the reference.
- **What the committed readout cannot do:** it is graded on R00–R15 on the H2 truth grid. That grid's W edges are
  [0, 1.8, 100] (`nd-unfolding/s5p_stage1_inspect.py` `H2_EDGES`), so it cannot resolve W = 2.2.
- **The injected-W closure does not cover (b).** Its bump is at W = 1.23 GeV, and (b)'s W bins had zero injection
  (`OUTCOME-20261013-5d-injected-w-closure-pass.md`).

## 2. The read set: 9 files, each pinned

**OUT = `/pscratch/sd/j/josephrb/fd-prr-20261108`.** This path is derived from the producer, not from memory:
- the driver's OUT argument, set in the submit script
  (`fd/receipts-prr/misc/cluster/logs/prr_misc_submit.sh:33`, `OUT=/pscratch/sd/j/josephrb/fd-prr-20261108`);
- each task's runner `--out`, `$OUT/runs/B0/<truth>`, in the queue (`fd/receipts-prr/dry/cluster/queues/misc.tsv:14,15,20,21`
  and `dry.tsv` for A7_gibuu);
- the file name, from the runner's `target = a.out / f"{a.tag}_s{seed}.npz"` with `--tag prr_B0_<truth>`
  (`nd-unfolding/s5p_nullexp.py:312`);
- the pins, from the driver's post step, `( cd "$OUT" && find runs … | xargs -0 sha256sum ) > "$L/SHA256SUMS"`
  (`nd-unfolding/prior_retention/sbatch_prr.sh:138`), committed as `fd/receipts-prr/misc/cluster/log-misc/SHA256SUMS`
  (lines 1–3 and 8–9; the seed-floor files are lines 4–7).

| # | remote path (under OUT) | sha256 (committed pin) | role |
|---|---|---|---|
| 1 | `runs/B0/A7_mnvtune/prr_B0_A7_mnvtune_s991000.npz` | `4636e54634990c7b…` | the reference (truth = Tune v1) |
| 2 | `runs/B0/A7_nuwro/prr_B0_A7_nuwro_s991000.npz` | `5ff9180f6b235460…` | alternative truth |
| 3 | `runs/B0/A7_genie_cv/prr_B0_A7_genie_cv_s991000.npz` | `b0dc3d5491d1efaf…` | alternative truth |
| 4 | `runs/B0/A7_genie_mec/prr_B0_A7_genie_mec_s991000.npz` | `082223d1dc2ad803…` | alternative truth |
| 5 | `runs/B0/A7_gibuu/prr_B0_A7_gibuu_s991000.npz` | `e2f2b4d4bb4dfeff…` | alternative truth |
| 6–9 | `runs/B0/A7_gibuu/prr_B0_A7_gibuu_s99400{1,2,3,4}.npz` | `88595b8f…`, `cbc6189b…`, `ee16a00d…`, `ea248ea1…` | FD-PRR's split floor: seed-to-seed scatter at one truth |

- The full 64-hex pins are read from the committed SHA256SUMS by the fetch script itself, never typed.
- Each file is two float vectors of length 65,856 plus a JSON meta, about 1 MB, so the total is about 9 MB.
- **Optional (ask):** the same five truths at another level, for example K10 or C400, would show the split's
  sensitivity to the estimator. They are not in the default set.

## 3. Fence (checked locally, 2026-12-05, against origin/main)

- **The 36 protected paths:** `cov2d_protected_paths` in `fd/rpd-reco/flux4-20261126/production-config.ready.json`.
  - That list is identical to d2s0e1's and p0e1's (the sorted-list sha256 starts `bc1f9b029208da3f` in all three).
  - Each target was tested for equality with a protected path, for lying under one, for a protected path lying under
    it, and for a protected path being one of its ancestors. **0 hits.**
- **The atime-snapshot files:** all 296 tracked files under `docs/orchestration` with "atime" in the name were grepped
  for `fd-prr-20261108`. **0 hits.**
- **What else the remote step touches:** nothing beyond the 9 files and their parent directories, which are stat'ed
  only. There are no CFS paths, no login×CFS reads, and no Slurm job.
- **The fetch script will carry its own test,** run before its sha is sent:
  - it re-derives every remote path from the three producer lines above and asserts equality;
  - it re-runs the protected-path and atime checks.
  - cov2d gets the full read set, all 9 paths plus the 4 parent directories, for its own check and ack.

## 4. Existence and purge (pscratch purges unread files)

- The products were written 2026-11-09, by jobs 61022062, 61030122 and others. pscratch's purge may have removed them.
- **The remote step's first action, for each file, is a stat:** existence, size, mtime.
  - Any file absent: the step records ABSENT for it and copies nothing for it.
  - If either the reference (#1) or every alternative truth (#2–#5) is absent, the split stays **UNVERIFIED and no
    rerun is proposed** (director).
- **Present files are copied read-only to the laptop.** One `scp`/`rsync --checksum` session pulls the 9 files into a
  fresh local directory. Each file's sha256 is checked against its pin locally, and a mismatch stops the step.
- **Atime:** reading moves these files' atime. None is protected or atime-snapshotted (§3), so this is allowed. cov2d
  confirms it in its ack.

## 5. The local arithmetic (reviewable; a separate script, its sha to the director before it runs)

For each truth h and the reference ref (A7_mnvtune), on the fetched vectors:
- **Row integrals.** Take the fine-volume-weighted rows of `regen.py` (`extra_rows`, with (b) = (b1) + (b2), and T),
  checking C-COLS (shape and length 65,856) first. Form
  - X_h,R = U_R · xtrue_h (truth) and X̂_h,R = U_R · xsec_h (unfolded), for R ∈ {b1, b2, b, T};
  - the same for ref.
- **The split statistic.** Let s = X_b1 / X_b, the (b1) share of (b), for the truth and for the unfolded vector.
  - The truth departure is Δ_h = s_h,true − s_ref,true.
  - The recovered departure is Δ̂_h = s_h,unf − s_ref,unf.
  - The recovered fraction is κ_h = Δ̂_h / Δ_h.
  - κ ≈ 1 means the split follows the data's truth. κ ≈ 0 means it returns the prior's split.
- **The floor.** Apply the same to A7_gibuu's five seeds, 991000 and 994001–4, and print the spread of κ_gibuu.
- **Also printed:** f/g per truth in (b1) and (b2), and the per-fine-W-bin recovery inside (b), at W [1.8, 2.2),
  [2.2, 3.0) and [3.0, 100), split at E_avail = 3.0.
- **Labels.**
  - These are noise-free closures at four generator truths, with one estimator configuration (B0 = (e)) and one split.
  - They are evidence about the estimator's split sensitivity, not a coverage statement.
  - They carry no uncertainty on the data.
  - No wording follows without a JE round.
  - "UNVERIFIED" is replaced only by what κ shows, and the director words that.

## 6. Price and order

- **Cost:** 0 node-h. One short login-node session for stat and copy, about 9 MB.
- **Before it runs:** cov2d's fence and ack on the full read set, the director's GO, AC power with the lid open, and
  launch-by inside a NERSC window that does not span a laptop-off gap.
- **Order: LAST,** after IBUCOV-F's smoke and bulk, P, U-A and binding 2 (director, 2026-12-05).
- **Credentials:** the NERSC certificate in force (it expires 2026-12-06 06:24Z) is renewed by Joseph. This lane never
  handles credentials.

**MEASURES:** whether the 5D estimator recovers generator-truth departures of the (b1)/(b2) split from Tune v1, in
noise-free closures.

**CANNOT AUTHORIZE:**
- a data uncertainty;
- a coverage statement;
- where in W the data's (b) contrast sits;
- any generator's W split being disfavoured;
- DIS wording.
