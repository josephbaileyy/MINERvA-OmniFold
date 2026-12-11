# Fix study, step (iv), the T1 cells: STEP4-T1, the interface spec for the code lane (CONDITIONAL on G2)

**By:** the limitation-resolver lane, which owns it. It was written early, at the compute-director's request of
2026-12-10, so that it is ready when step (iii) reads. This spec authorizes no compute and binds no code. The code is
bound by the compute-director and runs under its own GO.

**Governing text:**
- `../FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac71495…`; `DECISION-20261209f`). Its authorities are:
  - §1.3 (G2's routes, G3, G4);
  - §3.4 (edge sets per member);
  - §3.5 (the witnesses on every T1 fit);
  - §4 (cells, pairing and reuse, readings);
  - §8 (price).
- `../FIX-STUDY-DECLARATION-ERRATUM-1.md` (G4(c) binds on 22 functionals; the compute-director's ruling of
  2026-12-10, as corrected the same day). It is restated in §5 below.
- `STEP4-T0-INTERFACE-SPEC.md` and its §9 rulings. T1 reuses its inputs, rows, manifest, witness equality (Q2), row
  identity (Q3), staged paths (§2.1–2.2) and readout code. Only what differs is written here.
- Step (iii)'s code at `2741a8b0`: `fb_pilot_s.py` and the bound PILOT-FB files. T1 uses step (iii)'s install. It is
  not a new placement.

Where these disagree, the declaration wins. Report the disagreement to the compute-director; do not resolve it in
code.

## 0. When T1 runs: by G2's reading (declaration §1.3)

| G2 (step (iii), PILOT-FB §5.2 outcome) | T1 |
|---|---|
| **OPTION A** or **OPTION B** | **runs**: C1 continues to G3 |
| **OPTION C** or **OPTION D** | **runs**: C1 continues to G3. C2 opens in parallel (its own spec, the backup arm; out of scope here) |
| **NO OPTION STATEMENT**, **NOT A REMEDY**, **NOT AN OPTION AS DECLARED**, **INFEASIBLE** | **does not run**: C1 stops. (T1,B0) has no consumer without C1; the no-criterion T-contrasts are not run alone. The outcome goes to the compute-director as a readout, and it rules on what is next (CONFIRMED 2026-12-10, before G2 read) |
| **INPUTS CHANGED**, **RUN REFUSED**, **INCOMPLETE**, **NOT REPRODUCED**, **JITTER NOT APPLIED**, **PREMISE FAILED (G2, G3, identity)**, **INVALID** | **held**: the compute-director rules (one rerun of (iii), or the end of C1) |
<!-- absence-ok: a conditional routing rule (T1 is not submitted on these G2 readings), not a claim that a result does not exist -->

- G1 read INPUT-CROSSING-FIRST, so "if G1 held (iv)" does not apply (`../step2/receipts/run-62941560/`).
- The code, its tests and the binding read may be done before G2 reads. A T1 **submission** needs G2 at one of the
  four "runs" outcomes, by its committed receipt, plus the T1 GO.

## 1. The cells and the policy

| cell | is | estimators |
|---|---|---|
| **(T1, R)** | **C1** | PILOT-FB-S fixed edges on every LightGBM model; refinement R (400/31); OmniFold at F2 (100/8) |
| **(T1, B0)** | the factor cell | the same fixed edges; refinement B0 (100/8), through T0's W1 |

**The edge policy is E1's**: `fb_pilot_edges.SETS["E1"]`, `max_bin` 255, `offset` 0.0. This is the PILOT-FB-S arm
that carries the jitters. E2 and E3 are S3's policy variants. Under OPTION B or D (POLICY-SENSITIVE) the policy is
still E1, and S3's sensitivity is reported beside the reading, as a contrast only. **CONFIRMED by the
compute-director on 2026-12-10, before G2 read** (step (iii)'s job 62947303 had not started), so it was not chosen
after the result.

**Placement and witnesses are step (iii)'s, unchanged:**
- `fb_pilot_s.place_s` (B_k and N from each role's simulation rows);
- `fb_pilot_s`'s run rebindings: the z record on every fit; the `pfb_s` block, with D-STRAD potential and realized
  counts;
- PILOT-FB's gate sidecar (G2, G3(a)–(c), identity) on every product;
- O3 (LightGBM 4.6.0).

These are §3.5's witnesses on every T1 fit. A failed witness makes its product PREMISE FAILED; the gate it feeds reads
INVALID.

## 2. Edge sets: one per member (declaration §3.4)

- **A member** is a distinct pair (simulation digest, observed-coordinate digest). The digest is of the
  `float64` C-order bytes of the role's simulation rows, and of its observed rows at count > 0.
- **Building:** a member's set is built ONCE, from its unjittered, unresampled base construction, by
  `fb_pilot_s prep`'s rule, before any fit of that member. Every jitter and seed probe of the member reuses it, and it
  is never rebuilt.
- **Which members the code finds:** the code computes the member digest for every row and builds one set per
  distinct digest. This spec does not assume a count:
  - the S family is one member (the stability input), so all 52 rows reuse one set;
  - each C3 experiment is expected to be its own member (Poisson counts differ, so its count > 0 rows differ);
  - B's 18 closures and `E_sig` are each a member unless their digests coincide.
- **The S member's set may be step (iii)'s E1 set:** the same input, at step (iii)'s root
  `/pscratch/sd/j/josephrb/pfbs-20261209/edges/` (`../step3/run/`). It is reused only if its member digest is equal and it is at
  its INDEX.json sha256. Otherwise it is rebuilt.
- **INDEX:** each set's INDEX.json is step (iii)'s format (`schema` `pfb-edges/1`, `variant` `pfb-s-edges/1`), plus
  the member digest. One top-level `members.json` maps every row to its set, and the run path refuses a row whose
  member's set is missing.

## 3. The rows

The rows are T0's source rows (`STEP4-T0-INTERFACE-SPEC.md` §1, §2.3) with the same staged inputs and column rules.
Each row adds its member's `--edges` and the cell's entry point:

| family | (T1, R) | (T1, B0) |
|---|---:|---:|
| S (base + jitters 1–51) | 52, **less step (iii)'s credited E1 base + jitters 1–20** (§4), plus 1 witness | 52 |
| B (18 closures; `nominal` = `E_bkg`, T0 §9 Q1) | 18 | 18 |
| C3 (seeds 800000–800039) | 40 | 40 |
| `E_sig` | 1 | 1 |
| **new unfolds** | **91** with the step (iii) credit, 111 without | **111** |

**Total: 202 new unfolds** with the credit, **222** without. Declaration §8 priced 341 for all of (iv); T0's 115
plus T1's 222 is 337, inside it.

**The writer chains:** the S rows go through `fb_pilot_s run` (`s5p_numerics`). The B and E rows go through
`s5p_nullexp`, and the C3 rows through `s5e_candidate`/`s5n_pseudo`. `fb_pilot_s`'s install rebinds
`fb_pilot_probe.install`, `role_matrices`, `make_estimators`, `recorded_classifier` and `write_product` for the
probe's `s5p_numerics` path only. **W-T1a**, below, is the code that brings the same rebindings to the other two
chains.

## 4. Credit for step (iii)'s products (declaration §4.2)

(T1,R)'s S family overlaps step (iii): PILOT-FB-S's E1 base and jitters 1–20 are (T1,R) stability products on the
same input. They are credited only if all of §4.2 holds:
- each sha256 is in step (iii)'s committed run SUMS;
- each pairing-manifest row equals the T1 row (T0 §9 Q3), including the jitter-seed definition. Step (iii)'s
  jitters are RS1's protocol seeds, so their equality to FD-STAB's jitter `j` must be shown, not assumed;
- one product (the E1 base) is rerun at the bound T1 code and is bitwise equal (T0 §9 Q2).

If any fails, the 21 are rerun. That is the 222 line.

## 5. The readings (C1)

**G3 (per §1.3):**
- (a) validity: §3.5's witnesses on every T1 fit, and J on every jittered product;
- (b) informativeness: from T0's readout ((T0,R) fails FD-STAB's bars);
- (c) C1's FD-STAB statistic on (T1,R)'s S family: 25 disjoint jitter pairs, mean median ≤ 0.3 and mean max ≤ 1.0
  pseudo-σ.

**G4 (per §1.3):**
- (a) (T1,R) is no worse than (T0,R) at all 17 F0b truths, by FD-STAB §5.2's floor, with `s_control` from (T0,R);
- (b) C3 (s5e A1) on (T1,R)'s 40.
- **(c) THE REPAIR, AS AMENDED BY ERRATUM 1:** in **every one of 22 functionals**, |b_bkg(T1,R)| / |b_bkg(T1,B0)| ≤ 0.2.
  - b_bkg = X(`E_bkg`)/X(`E_sig`) − 1 per functional.
  - The 22 are the union of the 11 SUPPORTED cells of J85..J107 (J85, J88, J89, J90, J91, J93, J94, J97, J98, J106,
    J107) and s5e's committed worst list (`state/s5e/diag/diag_receipt.json`, `D7.refcap_effect_on_b0_worst_cells`,
    12). J93 is in both. J86, J87, J92, J95, J96 and J99–J105 are not supported cells, so they have no functional.
  - A zero denominator reads INVALID.
  - The set is the committed constant T0's readout defines, with its 22-member resolvability test. The readout also reports each
    set separately.

**Contrasts, with no criterion** (§4.3): R's repair at T0 and at T1 and their difference; T's stability gain at B0
and at R; each T1 base's shift from its T0 base, in pseudo-σ.

**Routes:**
- G3 PASS → G4.
- G3 FAIL (c) → C1 stops.
- G3 UNINFORMATIVE → the route stops.
- G4 PASS → G5.
- G4 FAIL (a) → C1 stops.
- G4 FAIL (b) or (c) with (a) passing → C1 stops, unless Joseph authorizes an exception. The compute-director
  records his choice.

## 6. The code to write

- **W-T1a, the fixed-edge install on all three chains.** It extends step (iii)'s install so that `s5p_nullexp`'s
  closures and `s5e_candidate`'s experiments train every LightGBM model on the row's member set, with the same
  rebindings and records. No bound file is edited.
  - If a chain builds its estimators where `fb_pilot_s`'s rebinding cannot reach, stop. Report it to the
    compute-director.
- **W-T1b, the member prep:** the digests, one set per member, `members.json`, and the step (iii) E1-set reuse check.
- **W-T1c, (T1,B0):** T0's W1 composed with W-T1a. Both witnesses are on every fit: the refinement-identity
  parameters, and §3.5's.
- **W-T1d, the runner and queue (debug QOS where it fits):**
  - **The QOS:** debug allows 0:30 per job, at most 8 nodes, 2 running and 5 submitted.
  - **MEASURED in step (iii)** (job 62947303, `../step3/run/receipts/fetch-62947303/`, 8 lanes on 1 node):
    - fixed-edge unfolds with the witnesses took 526–791 s (mean 651);
    - the gate captures were 159–192 s of each jittered unfold, 25–30%, not the +15% this spec first assumed;
    - one wave of 8 took **976 s** wall (start to last end);
    - prep (G0) took **609 s** on the compute node, for 3 edge sets × 4 roles.
  - **The layout:** 202 rows on 7–8 nodes × 8 lanes is one wave of ≤ 64 per job, so 4 run jobs. Each is about
    16.3 min for the wave plus its members' prep (about 203 s per set, if sets build serially).
  - **The rule:** a debug job is used only if its projected wall time leaves ≥ 5 min of the 0:30 (the compute-director's
    rule for T0, 2026-12-10). One wave plus one member's prep is about 20 min, which fits. One wave plus three
    sets' prep is about 26.5 min, which does not.
  - **The fallback:** if prep per member does not fit a 0:30 job with its run, a separate debug prep job builds every
    member's set first (one wave), and the run jobs follow it. If neither fits, it is regular QOS, as in step (iii).
  - The runner derives from `sbatch_pfb_s.sh`, with step (iii)'s allowlisted-diff test. Its changes are the QOS, the
    time, the node count, the queue slice, and the root and family.
- **W-T1e, the readout:** T0's W4/W5 code, run on the T1 cells, plus G3(c) and G4(a)–(c) above.

## 7. Required tests (each with a mutant that the test kills)

1. **Edges act on every chain:** a closure fixture and a C3 fixture each train with the member's forced bounds. G3(a)
   and (b) hold on every fit. Mutant: one chain's install skipped.
2. **The member rule:** two rows with equal digests share one set, and unequal digests get two. A jittered row reuses
   its base's set and never rebuilds. Mutants: the set rebuilt per row; the digest taken over the jittered rows.
3. **The step (iii) credit:** credited only if the SUMS, the manifest row and the bitwise witness all hold. A
   jitter-definition mismatch blocks it. Mutant: the jitter field dropped from the row comparison.
4. **(T1,B0):** B0's refinement parameters and fixed edges, on every fit. Mutant: W1 not composed.
5. **G4(c)'s set:** 22 members, each resolving in `estimator_stability_analyze.functionals`, every one required.
   Mutants: the set narrowed to either source; "every" weakened to a median.
6. **The runner** (derived): the allowlisted diff, and the debug QOS readback (`QOS` or `QOS_*`, TimeLimit equal).
   Mutants: one allowed change reverted, and one line outside the list.
7. **Paths:** T0's test 3, unchanged, over the T1 files.

## 8. Price

- **Machine, as first priced:** 202 × 0.022828 × 1.15 = 5.30 CPU node-h (222 → 5.83).
- **Machine, at step (iii)'s measured wave** (976 s per 8 unfolds on one node, 0.0339 node-h per unfold):
  **6.85 node-h** for 202, **7.52** for 222, plus member prep.
- **Against step (iv)'s cap of 12:**
  - (iii)'s raised cap, 1.4, is debited from it (the compute-director, 2026-12-10);
  - T0 priced at 3.02. If T0's unfolds run as much slower than FD-STAB's as step (iii)'s control did (526 s against
    416 s), T0 is about 3.8.
  - So 12 − 1.4 − 3.8 − 6.85 ≈ 0. T1 sits AT the cap before prep, and the 222 line is over it. **The compute-director
    rules on the cap before the T1 GO.**
- **Lane-hours (estimates, no measured basis for W-T1a):**
  - W-T1a–e with tests, mutants and receipts: 8–12 h;
  - the binding read: about 1.5 h.
- **Wall time on debug:** 4 run jobs, 2 at a time, about 2 × (16.3 min + prep), plus the queue. On regular: one
  job's queue wait, unknown (step (iii)'s wait is the first measurement).

## 9. Out of scope

- C2, C3′ and C4 (their own spec, the backup arm, declaration §6);
- G5 and the data edge-prep step (§3.4);
- step (v);
- any bound file;
- the note.
