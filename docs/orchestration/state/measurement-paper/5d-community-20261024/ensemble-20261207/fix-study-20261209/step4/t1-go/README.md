# Fix study step (iv), the T1 cells: the GO request (in preparation)

**By:** the limitation-resolver lane. This file collects the T1 GO request as its parts land. It authorizes no
compute; the compute-director GOs each submit. The contract is `../STEP4-T1-INTERFACE-SPEC.md`.

**Status, 2026-12-24:** the code is done and all of T1's rows are computed. What is left is the readout; its steps are in
`../../../fs4-t1-fleet-20261220/FORM-READOUT.md`. The text below is the record of the request.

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

### T1 spec erratum E1: E_sig's edge set (now `../STEP4-T1-INTERFACE-SPEC-ERRATUM-1.md`) (the limitation-resolver's ruling, accepted by the compute-director before any T1 product existed)

- **The gap.** E_sig is the signal-only closure (T0 W2): no background and no refinement, so its base construction
  has n_tmpl = 0. Step (iii)'s placement rule cannot build the ref role, because `fb_pilot_s.place_s` raises
  Infeasible on an empty reference population (`fb_pilot_s.py:89-90`). The bound gates would read PREMISE FAILED with
  missing role "ref". Spec §2 assumed every member builds all four roles.
- **The ruling.**
  - E_sig's member set builds the three loop roles (clf1, clf2, reg) by the bound rule. Its ref role is recorded as
    "not fitted: signal-only, n_tmpl 0".
  - The T1 gate wrapper accepts `missing_roles == ["ref"]` **exactly**, only on a row whose role is E_sig, and only
    when T0's signal-only witness held (builds 1, `pseudo_background_events` 0.0, `refinement.ran` False,
    `n_template_rows` 0).
  - Every existing gate entry (G2, G3(a)–(c) and identity on clf1, clf2 and reg) must still pass. Every other row
    keeps the bound rule: all four roles present.
  - Each part has a test, and a mutant the test kills: the exception widened to any row; a superset check in place of
    the exact list; the signal-only witness dropped.
- **Rejected:**
  - (b) E_sig using the nominal closure's set: their observed rows differ, so it breaks the member rule.
  - (c) dropping E_sig from T1: G4(c)'s b_bkg = X(E_bkg)/X(E_sig) − 1 needs E_sig in both T1 cells.
- **Also accepted, with no erratum:** the T1 S rows j21–j51 fall outside PILOT-FB's E1 pair list (base + 1–20).
  W-T1a widens only the pair check, to base + 1–51, with a test, a "widened to any" mutant, and a test that j21–j51
  use the same jitter definition as 1–20. Every other RS1 rule stays bound.

### T1 spec erratum E2: the runner's parent and the readout's home (`../STEP4-T1-INTERFACE-SPEC-ERRATUM-2.md`)

- **The parent.** The T1 runner derives from `sbatch_fs4_t0.sh` (bound in #1975, proven by smoke 62955291), not
  `sbatch_pfb_s.sh`. It has five allowlisted change classes, enforced by a diff test against the parent's bound sha,
  with a mutant that plants an unlisted change.
- **Prep** is its own mode with its own DONE. Every run job refuses without it and without `members.json` at its sha.
- **The readout** is a SEPARATE 1-node debug job, submitted with `--dependency=afterok` on every run job. It refuses
  unless every shard's DONE is present and sha-matched. This is the compute-director's ruling.
- **Price:** the readout job's time is a T1 price item.
- **Re-parented by E4 (below):** the parent is now #2011's bytes.

### T1 spec erratum E4: the parent after the T0 fix (`../STEP4-T1-INTERFACE-SPEC-ERRATUM-4.md`)

**ACCEPTED by the compute-director, DIR-RULING-FS-ERRATUM4-20261214 (2026-12-14).**
- **The parent** is `sbatch_fs4_t0.sh` as bound in #2011, sha256 `7d31a1f9…` (it was #1975's `71be2c4f…`). It is
  proven by the T0 rerun's smoke (step B).
- **Binding:** T1's runner is bound only after B passes. Any later change to T0's bytes needs a new erratum.
- **Inheritance:** E2's allowlist classes are unchanged, and the derivation inherits every T0-fix line.
- **Baselines:** fresh fleet baselines for the T1 suites and mutants (DIR-RULING-MIRROR-FLEETPOWER-20261214).

### T1 spec erratum E3: T1 on GPU nodes' CPUs (`../STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md`): BOUND 2026-12-19

- **Status:** bound. The node-class witness (job 63462610) passed, and the compute-director accepted it on 2026-12-19
  (DIR-RULING-EW-WITNESS-ACCEPT-20261219). T1 ran on GPU nodes' CPUs.
- **The witness: option (a), DIR-RULING-FS-ERRATUM4-20261214.** Each row runs from a deploy matching its reference's
  `code_sha256`, NOW, in parallel with steps A–D.
- **The witness does NOT test the T0 fix.** Host placement, the barrier, the staging hook and the relocation map are
  T0's, and step B's smoke proves them. The witness holds the code fixed and varies only the node class.

### Prep

- The compute-director's direction: measure prep's threading on the real set build before W-T1d, and design for
  parallel prep, 8 per node, in its own debug job if it fits.
- **The risk it answers:** 60 member sets (S, 18 B, E_sig, 40 C3) at step (iii)'s measured ~203 s per set cost about
  3.4 node-h if built serially on one node, against about 0.4 at 8 per node.
- A projection over 15 is a STOP to the compute-director, as ruled.
- **Measured basis (tier3-design, 2026-12-10).**
  - Step (iii)'s 609.37 s runs from sacct Start to the first task's start. It covers setup, digests, load, base
    construction and `build_edges` over 3 sets × 4 roles. The split per set and per role is not measured.
    <!-- absence-ok: the granularity of job 62947303's receipts (prep.log.txt is one JSON line; slurm .out has no prep stamp), as checked by tier3-design; not a claim that a result does not exist -->
  - Prep is effectively single-threaded: numpy sort, searchsorted and gap scans, with no LightGBM. So 8 run per node,
    one per lane.
  - 59 preps (S is reused in place): **0.42 node-h** if the 609 s is per set (203 s each), **1.25 node-h** if it is
    per member (609 s each).
  - **The GO prices the upper bound, 1.25,** until a measured T1 prep exists. Each prep receipt records seconds per
    phase.
- **Layout:** a separate prep job, 59 preps on 64 lanes (≤609 s plus setup), fits debug. Prep inside each member's
  run task (prep plus two rows, about 1,300–1,900 s per lane) does not fit debug's 0:30 with spec §6's 5-min margin.
  It is a fallback only if T1 goes to regular QOS anyway.
- **Running estimate:** 202 rows × 0.0339 = 6.85, plus prep ≤ 1.25, gives ≈ 8.1 node-h for T1. That is against
  15 − 1.4 − T0's measured use.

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
