# Fix study step (iv), the T1 cells: the GO request (in preparation)

**By:** the limitation-resolver lane. This file collects the T1 GO request as its parts land. It authorizes no
compute; the compute-director GOs each submit. The contract is `../STEP4-T1-INTERFACE-SPEC.md`.

**Status:** IN PREPARATION. The code is being built: W-T1a–d by tier3-design, W-T1e by fs4-readout. The request is
completed, and sent, after T0's smoke passes.

## Why T1 runs

- **G2** (step (iii), PILOT-FB §5.2 read unchanged on the rerun, job 62950872) is **OPTION B**, row 5: S1 REMOVED,
  S2 STAB_PASS, S3 POLICY-SENSITIVE (`../../step3/rerun/README.md`). The compute-director accepted it on 2026-12-10.
- **G1** read INPUT-CROSSING-FIRST, so its "if G1 held (iv)" clause does not apply. C1 continues to G3 with no
  release needed.
- **The edge policy** is E1's, as confirmed before G2 read (spec §1). S3's policy sensitivity is reported beside the
  reading, as a contrast only.

## The compute-director's rulings, 2026-12-10 (recorded here as it ruled)

### The cap

- **Step (iv)'s cap is 15 CPU node-h**, raised from 12.
- **A T1 projection over 15 in total, with prep, is a STOP to the compute-director.** It is never resolved by
  silently trimming rows.
- **The debits:** step (iii)'s ruled cap of 1.4 (about 1.3 used: 62947303 about 0.35, 62950872 about 0.95), and T0
  at its **measured** use, not its limits, once the smoke and the full run report. The compute-director expects
  T0's full run at about 4 node-h on 8 nodes, which leaves about 9 for T1.

### The step (iii) credit (spec §4): the limitation-resolver's rulings, accepted by the compute-director

- **(A) Which run is credited.** The 21 products (E1 base and jitters 1–20) are credited from the rerun,
  job 62950872, at `/pscratch/sd/j/josephrb/pfbs-20261210`. They are pinned by #1970's
  `step3/rerun/receipts/fetch-62950872/root/logs/SHA256SUMS`, read by a committed sha. Job 62947303 holds round 1 only
  and credits nothing. The code refuses until #1970 is on main.
- **(B) The witness compare is strict.** Credit requires the (T1,R) S member to reuse
  `/pscratch/sd/j/josephrb/pfbs-20261210/edges/` **in place**: read-only, at its INDEX.json sha, never copied or
  rebuilt. Then the credited products' `forcedbins_filename` and `pilot_fb.edges_index_sha256` are identical strings.
  - **The meta compare** is T0's Q2 closed list, plus the timing keys under the compute-director's step (iii) rule
    ("volatile = timing"): `refinement.seconds` and `pilot_fb.gate_seconds`. The T1 wrapper's own block is excluded
    by name, as T0's `meta["fs4"]` is (AMENDMENT-1 §B L1).
  - **Anything else that differs is unequal**, so there is no credit and T1 runs the 222 line. The same holds if the
    member digest does not allow in-place reuse.
  - **No path content-compare rule.** The root-substitution rule applied only to the step (iii) rerun's witness, as
    the compute-director confirmed.
- **(C) The jitter definition, "shown equal."** Step (iii)'s jitters use RS1's protocol seeds, FD-STAB's use `j`. For
  each credited `j`, the step (iii) product and FD-STAB's committed control/stability `j` product (read by its pin)
  must have equal values of:
  - `jitter_seed`, `jitter_mode` and `coords`;
  - `row_identity`, including the input digests;
  - `code_sha256["s5e_trace.py"]` and `code_sha256["s5p_numerics.py"]`.

  Any inequality blocks the credit. The readout records the compared fields per `j`, so "shown" is an artifact, not
  a pass bit.

## Reads for cov2d's fence (collected as the code lands)

- **G4(b)'s absolute sigma** (W-T1e, fs4-readout): exactly
  `/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/dev/sigma/boot_b{1..100}.npz`, 100 files.
  - Each is read once, O_NOATIME, by the bound `s5e_analyze_candidate.sigma_from(boot_dir, U, 1, 100)` through a
    rebound `np.load`. No other path under that root is opened.
  - The list is fixed by the pinned amendment 3's `development.K5.bootstrap_seeds` = [1, 100].
  - The readout does this read, not the manifest. A missing file makes G4(b) INVALID, which goes to the
    compute-director. The tie is a bit-exact recompute of all 153 `sigma_rel_pct` against the pinned assess_receipt,
    and the readout records each file's sha256.
- **The S member's edge set** (W-T1b): `/pscratch/sd/j/josephrb/pfbs-20261210/edges/`, read-only, in place (ruling B).

## Still to come

- The W-T1a–e packages, each with the limitation-resolver's binding read, and ibu-chi's second read (Copilot CLI).
- T0's smoke and full-run measured charges, and the T1 price at T0's measured per-unfold rate, against the cap above.
- The GO line: deploy, root, the readback values, and the queue-file sha check.
