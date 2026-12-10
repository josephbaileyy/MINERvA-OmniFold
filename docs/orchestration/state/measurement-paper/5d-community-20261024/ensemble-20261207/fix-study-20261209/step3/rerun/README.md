# Fix study step (iii): the ONE rerun of PILOT-FB-S

**By:** the limitation-resolver lane. It authorizes no compute: each connect in `RERUN-PLAN.txt` needs cov2d's
FENCE CLEAR and the compute-director's GO.

## Why

Job 62947303 read **INCOMPLETE** (`../run/receipts/fetch-62947303/`). Round 1 passed every gate, but its wall time,
976 s, tripped the bound runner's projection stop, 3 × w1 > 2,900 s, by 31 s. Prep had already used 609 s of the
3,000 s limit.

## The compute-director's ruling, 2026-12-10 (recorded here as it ruled)

1. **One rerun**, with a derived runner:
   - a fresh root, `pfbs-20261210`; the deploy and stage are reused;
   - `--time 1:15:00`;
   - the projection limit is 3 × w1 ≤ TL − prep − 300 s.
   - **Nothing else changes.** The allowlisted-diff test and a mutant per changed rule check this.
2. **The witness:** the rerun's prep edges and round-1 products must equal 62947303's byte for byte (A0R, the
   E1/E2/E3 bases, E1 j1–4). Where bytes legitimately differ, they are compared by the Q2 rule: arrays bitwise, and
   meta minus a closed list. A mismatch is a STOP. This shows the rerun is a pure repeat, not a second draw, since S3
   has already been computed.
3. **The cap:** step (iii)'s cap is raised from 0.9 to **1.4 node-h**, debited from step (iv)'s 12.

## The files

- `nd-unfolding/sbatch_pfb_s_rerun.sh`: derived from the bound `sbatch_pfb_s.sh` (sha256 `fc135606…`) by
  `nd-unfolding/tests/pfb_s_rerun_derived.py`. The test rebuilds it and requires byte equality. The changed parent
  lines are 1 (a header), 8 (`--time`), 122 (the root), 126 (`JOBT0`, the job's start), 181–182 (the TimeLimit
  preflight) and 266–267 (the projection).
  - The TimeLimit preflight is now a literal `01:15:00`. The bound analyzer's `slurm-limit` hardcodes ≤ 0:50:00, so
    it cannot be used.
  - "prep" in the projection is everything before round 1: preflight, setup and G0. That is conservative.
  - The runner lives outside the deploy (`pfbs-20261210-runner/`). sbatch runs a spool copy, so `$D` stays the bound
    deploy at its pin, clean.
- `nd-unfolding/fb_pilot_s_rerun_read.py`:
  - `read` calls the bound analyzer's `analyze` with `root_declared` = the rerun root. The bound `main()` has no
    argument for it; the output is identical otherwise.
  - `witness` is the director's item 2. `VOLATILE` = slurm_job, slurm_step, seconds_load, seconds_unfold,
    gate_seconds. Sidecars and traces also drop `product_sha256`, because the npz bytes carry zip timestamps. Any
    other difference is listed and is a STOP, including a field that is not in the list but differs legitimately.
    The compute-director rules on those.
- `tests_laptop.txt`: 23 tests, rc 0.
- `mutation.txt`: 14/14 killed:
  - one mutant for each changed runner rule (time, root, TimeLimit, the projection's constant, margin and prep term,
    an extra changed line);
  - eight for the witness and the read.

## Price

- Expected: 609 + 3 × 977 ≈ 3,540 s on one exclusive node, about 1.0 node-h.
- Limit: 1.25 node-h at the 1:15:00 limit, under the 1.4 cap.
- Lane-hours so far: about 1.5.

## The run

- Job 62950872 `pfbs_run`, regular_1: COMPLETED 0:0, 09:30:19–10:27:19Z, 57:00 of 1:15:00, about 0.95 node-h.
  Round 1 PASS at 955 s; all 24 tasks rc 0. Submit receipt: `receipts/r1-sbatch-62950872.txt`.
- R2 (read, witness, fetch): one login connect, 10:49:44–10:50:09Z. read_rc 0, witness_rc 3, tar_rc 0.
  Committed unread: `receipts/fetch-62950872/`. The exact remote line as approved and as sent are
  `r2-remote-template.txt` and `r2-remote-sent.txt` there. Future fetch receipts record the exact command text.

## The compute-director's ruling on the witness STOP, 2026-12-10 (recorded here as it ruled)

The witness (`receipts/fetch-62950872/root/pfbs-witness-62950872.json`) returned STOP with 36 diff lines. The director
classified that committed file and ruled **the witness satisfied; no further connect**:

- **Class (i), `refinement.seconds`:** wall time. It is volatile by nature and was left off the VOLATILE list by
  oversight.
- **Class (ii), `forcedbins_filename`:** equal after substituting `pfbs-20261209` → `pfbs-20261210`. That is the run
  root, the one change the rerun was required to make.
- **The rule:** volatile = timing; paths are compared after root substitution.
- **The classification:** 36/36 classified (8 in class (i), 28 in class (ii)), 0 other. Every array is bitwise equal,
  all 13 edges files are equal, and no other meta field differs. The rerun is a pure repeat in the sense the ruling's
  item 2 required. This was decided on the committed file by a fixed rule, independent of any G2 content.
- **Disclosure:** the read's one-line stdout summary went to the line's stderr, so the lane saw its first ~200
  characters before this ruling. The director ruled that this changes nothing.

`classify_witness_diffs.py` reproduces the classification. Its output on the committed file, in
`classify_witness_diffs.txt`:

    {"witness": "STOP", "compared": 29, "diffs": 36, "i": 8, "ii": 28, "OTHER": 0}

The script exits 0. As a positive control, the same file with two added lines, a path that differs beyond the root
(`E1_clf1` vs `E1_clf2`) and a non-volatile meta change (`iters 5 != 6`), gives OTHER 2 and exits 1.

## G2: PILOT-FB §5.2 outcome, read unchanged (`receipts/fetch-62950872/root/pfbs-read-62950872.json`)

**The gates, in precedence order, all clear:**

- INPUTS CHANGED: missing, unreadable and foreign files are all empty.
- RUN REFUSED: none.
- INFEASIBLE: `edges.g0.json` absent.
- INCOMPLETE: `done: true`, round 1 PASS at 955 s, all 24 tasks rc 0, 57:00 of 1:15:00.
- NOT REPRODUCED, JITTER NOT APPLIED, PREMISE FAILED (G2, G3, identity) and INVALID: every per-product gate list is
  empty (J, G2, G3, identity, binding, z), and INVALID S1/S2/S3 are empty.

**The readings:**

| reading | value | numbers |
|---|---|---|
| S1 | **REMOVED** (band R) | M 0.0, 90 % interval [0.0, 0.0], 0 excluded; E1's 20 jitters bitwise equal to the base |
| S2 | **STAB_PASS** | mean median 0.0, mean max 0.0 |
| S3 | **POLICY-SENSITIVE** | median 0.784 (> 0.3), max 6.06 (> 1.0) pseudo-data σ; place median 0.556, max 6.06; res median 0.706, max 5.30 |

**Outcome: row 5, OPTION B.** The statement, verbatim from the read: "On this pseudo-experiment, fixing every LightGBM
model's bin edges once, from the unperturbed inputs, reduces the rounding spread to at most 10 % of (e)'s (S1 band R).
The result depends on the tested binning policy: S3's median 0.784 beyond 0.3 and maximum 6.06 beyond 1.0 in
pseudo-data σ (placement alone: S3-place, median 0.556, maximum 6.06; resolution: S3-res, median 0.706, maximum 5.3)."

Its limits, verbatim: "one pseudo-experiment and 20 jitters; the remedy's removal measured for E1 only; three tested
policies are a sample, not a bound, and E3 also changes resolution; admissibility is against this protocol's jitter
only; bias, coverage and the data result are untested; each next step (bias at the F0b truths, coverage, a data run)
is declared separately".
<!-- absence-ok: a verbatim quote of the bound analyzer's §5.2 limits text, a scoping statement about this pilot, not a claim that a result does not exist -->

**Per the fix-study declaration's G2 row** (`FIX-STUDY-DECLARATION.md:112`): OPTION A or B means C1 continues to G3.
The row's last clause also applies: if G1 held (iv), C1 continues only on the director's release, whatever G2 reads.
