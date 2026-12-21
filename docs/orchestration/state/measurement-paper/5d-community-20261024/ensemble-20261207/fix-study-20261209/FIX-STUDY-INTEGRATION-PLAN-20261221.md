# Fix study: integration plan for the smooth candidates (C2, C3′, C4)

**By:** limitation-resolver (LR), 2026-12-21, for the director, in response to tier3's freeze checklist FLAGs 1–5
(`hub/tier3-freeze-checklist-20261221/CHECKLIST-C2-C3P-C4.md`, sha256 `c8350747…`). Main is at `1854d47f`.
**Status:** ACCEPTED as the direction (DIR-RULING-FIXSTUDY-INTEGRATION-1221). Hub draft sha256 `14655980…`.
Nothing here has run. Owners as ruled: M1 and M2 ens-build; M3 and M4 fs4-readout, after its T1 package; M5 assigned
when it's time; M6 = crepeat_det generalized. Every Codex/agy prompt goes to the director with its sha before posting.
§2 is the AMENDMENT DRAFT for pricing, which tier3 freeze-reads with A2. The +50% smooth-fit cap until M1's timing is
accepted. The row "Estimator choice decided" is re-dated to 2027-01-05T18:00Z, "after C1 G5 verdict + M1–M6 frozen".
**Written before any result exists for C2, C3′ or C4** (none has been configured, developed or run). Under A1, nothing
here rests on another candidate's G3 or G4 result.

## 0. What the code does today (re-read at `1854d47f`)

- The 5-D pseudo-data path refines in `nd-unfolding/s5n_pseudo.py:274`. That line calls
  `u2d.refine_stay_positive(feat, signed_w, estimator="lgbm", …)`, which dispatches to
  `_make_bkg_classifier` (`2d-unfolding/unfold_2d_omnifold_unbinned.py:381`), and that accepts only exact, hist,
  xgb and lgbm. The installs are `fs4_t0_entry.py:55` `INSTALLS = ("B0", "R")`, `s5e_candidate.install`
  (`s5e_candidate.py:36`) and `estimator_stability_probe.install` (`:252`).
- Nothing on main imports `srff_refine`, `spl_refine`, `mlp_refine` or `crepeat_det`, apart from their own tests
  and `crepeat_det`→`mlp_refine`. I confirm tier3's FLAG 1.
- The step-(iv) runners and readouts that exist are C1's or T0's: `fs4_t0_queue.py` (305 lines),
  `fs4_t0_entry.py` (442), `fs4t1_manifest.py` (644), `fs4t1_readout.py` (553), `fs4_readout.py` (489).

## 1. The pieces

All code follows one route: **Codex writer (codex-school or codex-school2) → agy cross-review → LR Claude check →
tier3 freeze read**. That last read is required, because the code produces gate evidence (checklist §9.2: "new code
needs its own freeze read before its outputs count"). Every gate or test byte goes to the director as diff + sha before
it runs. Every mutant run needs an ops slot.

Each size is lane-h for writer, review and check together, excluding queue waits. They are estimates, with no
measured basis.

| id | what | owner (proposed) | size | depends on |
|---|---|---|---|---|
| **M1** | **Hybrid wiring.** A new candidate install per module (`C2`, `C3P`, `C4`) in the 5-D path, beside B0/R, in this order: C2, then C3′, then C4. Each install has to do four things. (a) Read the frozen config manifest (F1/F2/F3) and refuse if any sha differs. (b) Compute mean/sd, and C3′'s knots, from template rows only (CL1 §1, CL2 §1). (c) Drop zero-weight rows before the call (CL1 §3, CL2 §2, CL3 §1.5). (d) Call `refine_stay_positive_{srff,spl,mlp}` and write the per-fit refinement-identity witness (module sha, config hash, threads, frac_clipped). B0/R paths stay byte-identical, and a test proves it. | ens-build (wrote C2 v3, knows the modules) | 8–12 | none |
| **M2** | **Development runner.** It runs §6.2's grid × s5e's development rule (`contract-amendment-3…json` `development`: K1 700000–700019 with B0 paired, K2 701000–701019, K3 702000–702019). It produces the D1 table, applies D2 (`development_exit_change.for_R` form), applies D3's tie rule (C2: smaller D, then larger λ; C3′: larger λ; C4: per A2), and writes the selected row as the F manifest. It also provides a queue generator for the GO, with one unfold per row (STEP4-T0 A1 item 1 form). | ens-build | 8–10 | M1 |
| **M3** | **Smooth-cell step-(iv) runner.** The (T0, smooth) cell on §4.1's shared inputs. It needs a §4.2 pairing manifest (every row paired; only the cell factor differs) and the identity-witness writer from M1. It reuses T0's prep and lane machinery where possible, adapting `fs4_t0_queue.py` and `fs4t1_manifest.py`'s pairing rather than writing new ones. | fs4-readout (built T0/T1 runners) | 10–14 | M1 |
| **M4** | **Smooth-cell readout.** A sibling of `fs4t1_readout.py`, not a branch inside it. It drops the fixed-edge witnesses (§3.5 n/a, see A2 (b)). It takes G4(c)'s denominator as (T0,B0)'s b_bkg from T0 FULL (`df6817b8…`, E1's 22 functionals). It checks the smooth identity witness on every fit (F4), runs G3(c)'s 25 disjoint jitter pairs, and covers G4(a) at 17 truths and G4(b) s5e A1/C3 on 40. | fs4-readout | 8–12 | M3 |
| **M5** | **G5 driver** for the hybrid: 3 data + 4 pseudo-data unfolds, s5p's 183 functionals (`0daa7cd8…`), A3's bars, plus the seed and permutation probes. It is order-gated: C2's trial waits until C1 has stopped (A1). It goes on the data path, so it also needs the hybrid's data-side install (the M1 pattern on the data driver). | ens-build or fs4-readout (whoever finishes M1/M3 first) | 6–8 | M1, a G4 PASS (to run; the code can come earlier) |
| **M6** | **G7 package** (ENSEMBLE §0.1, for 135 and 139.57). This includes a fresh-process + cross-node repeat harness for C2/C3′. I propose generalizing `crepeat_det.py`'s worker/compare to take a module and spec (C4 stays the first user), rather than writing a second harness. It adds a CPU fingerprint (CPU model, BLAS, thread env) as pinned keys for C2/C3′ and for C4-on-CPU (see A2 (a)). | tier3-design reads; author by Codex; owner TBD by director | 8–12 (harness 4–6 of it) | M1; runs only at G7 |

**Order.** Code: M1 → M2 → M3 → M4 → M5 → M6. Within each piece, C2 comes first, then C3′, then C4. Each piece
lands C2 support first and adds the others as small follow-ups. Runs: development and G3/G4 run in parallel for all candidates, and with C1
(A1; see §4). Only G5, then G7, keeps C1 → C2 → C3′ → C4.

**One shortcut that does not change any outcome:** M1's C2 install and M2 can be written against the C2 manifest
schema before M3 and M4 exist. Development (D) needs only M1 and M2, so development runs can start before M3 and
M4 are frozen.

## 2. Pricing: which development rule governs

**The facts.** §8 prices "40 development" unfolds per smooth candidate (`FIX-STUDY-DECLARATION.md` §8, backup-arm row:
40 + 52 + 18 + 40 + 2 = 152). The rule §6.2 actually names is s5e's development rule, which is 20 seeds × K1/K2/K3 =
**60 candidate unfolds per configuration**. B0's paired reference is reusable across configurations. A correction
to the director's framing: the 152 already includes the 40 development unfolds. The non-development part is 112
per candidate: G3's 52, and G4's 18 + 40 + 2. G5 is separate (3 data + 4 pseudo), and G7 is priced in its own
declaration.

**Proposal: the rule as declared governs (§6.2 → s5e's development rule), and an amendment corrects §8's price.**
- Shrinking the development set would change the selection rule's power after the fact. That is a real amendment to
  §6.2, so it needs its own justification. The price error is §8's, not the rule's.
- In the same amendment, add one execution clause: **run K2 and K3 only for configurations that pass K1.** A
  configuration that fails K1 is ineligible whatever K2 and K3 say (D2), so the selected row cannot change. The D1
  table records "K2/K3 not run: K1 failed" for those rows, and tier3's D1 "grid is complete" then reads complete
  under that clause. Price at the worst case, when every configuration passes K1.

**NERSC node-h, at §8's CPU unit** (0.022828 node-h per pseudo-data unfold; ×1.15 = 0.026252):

| candidate | development | G3 + G4 | unfolds | CPU node-h at +15% | §8 had |
|---|---:|---:|---:|---:|---:|
| C2 (9 configs) | 540 | 112 | 652 | **17.12** | 3.99 |
| C3′ (3 configs) | 180 | 112 | 292 | **7.67** | 3.99 |
| C4 (6 architectures) | 360 | 112 | 472 | **12.39** (CPU unit, provisional) | 3.99 |
| **total** | 1,080 | 336 | 1,416 | **37.17** | 11.97 |

- B0's K1 reference: 20 unfolds once (0.53 node-h), unless s5e's existing K1 B0 products pass §4.2's reuse
  checks. In that case they cost 0.
- G5 is unchanged: 0.5 GPU node-h charged per candidate.
- **Caveat: the unit excludes the smooth fit's own time.** The unit is measured for the existing lgbm refinement. An
  L-BFGS fit at D = 256 on production rows, or an MLP fit, may add materially per unfold. M1's host timing must
  measure the refinement seconds at production rows before the development GO. Until then, I propose a cap of
  +50% on the table above (C2 25.7, C3′ 11.5), with C4 priced from A2's timing run.
- If the total, or any single GO, exceeds what the allocation can carry, that is a NERSC request and goes to Joseph.
  I have not checked the allocation balance.

## 3. What goes into Amendment 2 (C4) from this

- **(a) Thread pin: yes, a code change before the pilot.** `crepeat_det.compare()` compares only `PINNED_KEYS`
  (gpu_model, driver_version, torch_cuda_build, cudnn_version, torch_version) and the six flags. It records the
  OMP/OPENBLAS/MKL env without comparing it, and never records `torch.get_num_threads()` (tier3 FLAG 5). On the CPU
  route, the fingerprint must record `torch.get_num_threads()`, `torch.get_num_interop_threads()`, the three env
  values and the CPU model, and `compare()` must require them equal to the pin. That is a small Codex edit to
  `crepeat_det.py` and its test, plus a freeze read. If A2 picks GPU, the edit is still advisable but not blocking.
  If M6 generalizes the harness, this edit lands there once.
- **(b) tier3's §3.5 reading, stated explicitly:** for the (T0, smooth) cell, G3(a) = every product finite + every
  σ_j finite and > 0 + J on every jittered product + the refinement-identity witness on every fit. §3.5's
  effective-partition witnesses bind graded T1 (fixed-bin) products and do not apply. A2 states this as a
  clarification, since it touches the C2/C3′ route as well. tier3 may prefer it in its own clarification, and I'll
  follow that.

## 4. Dates (estimates; re-dated for parallel runs per the director's correction, Amendment 1 line 29)

**Runs are not serialized.** NERSC development and G3/G4 for C2, C3′ and C4 run in parallel with each other and with
C1, as soon as each candidate's code exists: M1 and M2 for development, plus M3 and M4 for G3/G4. Only G5, then G7,
keeps the order C1 → C2 → C3′ → C4, once per candidate. "C2 first" in §1 is the order of code-writing only.

| when (UTC, estimate) | what |
|---|---|
| 22T06:00Z | the T1 request and GO line (C1's critical path) |
| 22T12:00Z | A2 draft and the §2 pricing amendment draft, to tier3 |
| 23T–24T | M1: C2 install, with C3′ and C4 installs as follow-ups in the same piece about half a day later |
| 24T–25T | M2, then **all three development GOs in parallel** (after the allocation check; C4 also needs A2 approved) |
| 26T–27T | M3 and M4 frozen, then **G3/G4 for all three in parallel**. C4's G3 also waits on its C-REPEAT-DET pilot |
| about 28T | G3/G4 verdicts for C2, C3′ and C4 |
| C1's own route | T1 runs about 22T; C1's G3/G4 verdict about 23T; C1's G5 next, after its data fence and GO |

**Earliest "Estimator choice decided", with parallel runs:**
- **If C1 passes G5:** the choice is C1, about 24T–26T. It is bounded by C1's G5 and its G7 package, not by M1–M6. I
  have not verified the state of C1's G7 package; it is priced in its own declaration.
  <!-- absence-ok: scope of what LR checked for this estimate, not a claim that the package is missing -->
- **If C1 stops:** C2's G5 can start about 29T, right after its G4 PASS. G7 needs M6, which is written in parallel with
  M3 and M4. The earliest choice is **2026-12-31T18:00Z**, if C2 passes. Each later candidate adds about 1 day for its
  G5, since their G3/G4 ran in parallel.
- The 2027-01-05 date in the row has about 5 days of margin over that path, for review loops and the holidays. I
  propose the row read **2026-12-31T18:00Z (earliest, parallel runs; 2027-01-05 with margin)**, with its note:
  "after C1 G5 verdict; for a smooth candidate, M1–M6 frozen".
