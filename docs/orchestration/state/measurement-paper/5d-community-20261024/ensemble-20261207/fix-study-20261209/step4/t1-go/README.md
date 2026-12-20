# Fix study step (iv), the T1 cells: the GO request

**By:** the limitation-resolver lane. This file collects the T1 GO request as its parts land. It authorizes no
compute; the compute-director GOs each submit. The contract is `../STEP4-T1-INTERFACE-SPEC.md`.

**Status (2026-12-20, origin/main `84e664d7`): the code is DONE; the request is being completed.** The director made T1
the critical path for any estimator fix (DIR-RULING-FIX-STUDY-G3-1220). This README had read "in preparation" since
2026-12-14 while its inputs landed; that lag is the limitation-resolver's.

| part | owner | state |
|---|---|---|
| W-T1a–d: entry, members, runner, queue | tier3-design | **DONE.** #1990, merged 2026-12-16 (`368335da`). Re-derived by erratum E5 onto the parent `sbatch_fs4_t0.sh` sha256 `b5db39b9…` (#2225), which is main's T0 runner today. Two binding reads; mutants 147 = 145 killed, 2 exempt, 0 survived (`../t1-code/receipts-e5-914eeee7/`). |
| W-T1e: manifest and readout | fs4-readout | **DONE.** #1987, merged 2026-12-10, after the limitation-resolver's delta read PASS at `c7ac159a`. |
| E3: T1 on GPU nodes | limitation-resolver | **BOUND 2026-12-19** (DIR-RULING-EW-WITNESS-ACCEPT-20261219; witness job 63462610). See the E3 section below. |
| the request: price, fit, GO line, fence | limitation-resolver | **IN PROGRESS.** Below: T0's measured charges, the fit check and the price. Still to come: erratum 6's re-derive (tier3), cov2d's fence (asked 2026-12-20), the second read (infra-247), and the GO line. Target: request and GO line by 2026-12-21T12:00Z. |

**The path (DIR-RULING-T1-PATH-1220).** T1 binds to main's bytes on the parent `b5db39b9`, the bytes T0's full run
used, so the 2×2 compares like with like. #2230 (KI-136, which changes T0's bytes) does not enter T0's or T1's path
before T1 is read. If it merges sooner, T1 stays pinned to `b5db39b9`.

## T0's measured charges (GPU nodes, from the T0 records)

| job | what | nodes, QOS | elapsed | GPU node-h |
|---|---|---|---|---|
| 63392854 | T0 A2 smoke | 2, gpu_debug | 26m05s | ≈ 0.87 |
| 63514793 | T0 FULL | 8, gpu_regular (TL 1:10, DIR-RULING-T0-FULL-SHAPE-1218) | 28m43s (04:13:13–04:41:56Z) | ≈ 3.83 |

T0 FULL's run block (`../t0-readout-20261217/first-results-full-63514793.txt`):
- 101 rows, at a mean of 909 s per row.
- Per-node maximum row time 1186–1320 s; the overall maximum is 1319.6 s (node-7).
- 43 s from job start to the first lane start, and 10 s from the last lane end to job end.

The smoke's slowest unfold was 1364 s.

## The fit check: one T1 row per lane against the 0:30 shape

- **Rows per lane.** `fs4_t1_queue.py` puts 8 rows on each node's 8 lanes, so every T1 job runs one row per lane:
  - run 0–2: 64 rows on 8 nodes;
  - run 3: 10 rows on 2 nodes;
  - fallback: 20 rows on 3 nodes;
  - prep: 60 rows on 8 nodes.
- **Budget.** TimeLimit 1800 s less `RESERVE_S` 300 (`sbatch_fs4_t1.sh:59`) = 1500 s.
- **Need.** 43 + 1320 + 10 = 1373 s, a headroom of 127 s (8.5%). On the smoke's 1364 s, the need is 1417 s (83 s, 5.5%).
- **Prep.** ≤ 609 s per row, so it fits easily.
- **Not in these numbers:**
  - T1 has 202 rows, against T0's 101 measured, so its slowest row should come out above T0's.
  - Each row also installs its member set and writes the product block.
  - A row over about 1447 s is a Slurm kill: it fails an 8-node job (about 4 GPU node-h) and stops the afterok chain.
- **RULED: DIR-RULING-T1-SHAPE-1220, erratum 6** (`../STEP4-T1-INTERFACE-SPEC-ERRATUM-6.md`). The run jobs go to
  gpu_regular, TL 0:45, still one row per lane; prep and readout stay debug 0:30. The budget becomes 2347 s against
  the 1364 s maximum (72% headroom). tier3 re-derives; then one binding read (infra-247), mutants and merge. The
  erratum also asks tier3 to verify the gate's per-node cap (0.3 node-h in the current chain plan).

## The price (GPU node-h, against E3's T1 ceiling of 30)

- **Expected,** at 909 s per row:
  - each 8-node run job is about 8 × (43 + 909 + 10) s ≈ 2.1 GPU node-h, scaled by its row count;
  - prep is at most 1.25 (t1-probe's upper bound);
  - the readout is at most 0.5;
  - **total ≈ 12.**
- **The bound the charge guard enforces** (the sum of TimeLimit × nodes):
  - at debug 0:30: 4.0 + 3 × 4.0 + 1.0 + 0.5 = **17.5**;
  - at regular 0:45 for the run jobs: 4.0 + 3 × 6.0 + 1.5 + 0.5 = **24.0**;
  - both are ≤ 30. TL 1:10 would bound at about 34.7, over the ceiling.
- A projection over the ceiling is a STOP to the compute-director, never a silent trim (the 2026-12-10 ruling).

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

**Bound by DIR-RULING-EW-WITNESS-ACCEPT-20261219.** The node-class witness passed: job 63462610, 3 of 3 bit-equal. GPU node-h are tracked apart from step (iv)'s CPU cap, and T1's GPU ceiling is 30 GPU node-h (prep, run, readout and any fallback rerun). The 2026-12-14 text below is kept as history.

- **Status:** it binds only after the node-class witness passes and the compute-director accepts it. Until then T1
  runs on CPU nodes.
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
