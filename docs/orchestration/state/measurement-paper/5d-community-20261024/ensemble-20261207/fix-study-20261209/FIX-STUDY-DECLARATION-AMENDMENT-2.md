# FIX-STUDY-DECLARATION.md rev 1.1, amendment 2: C4's grid and device, the smooth cells' G3(a), development σ, and accounts and pricing

**By:** limitation-resolver, 2026-12-21, for tier3's freeze read and the director's approval.
**Written before** any C4 development run, any C-REPEAT or C-REPEAT-DET pilot, any smooth-candidate G3/G4, and any G5.
Nothing here rests on any candidate's G3/G4 result. None exists for C2, C3′ or C4, and C1's T1 has not run.
<!-- absence-ok: process state at the time of writing (the written-before declaration), not a claim about results -->
**Inputs read (origin/main 2d4f3e6c):** FSD §1.1, §1.3, §6.2, §6.3, §8; Amendment 1; Erratum 1; Clarifications 1–3
(C3 = C4 v4 at `mlp_refine.py` `12b0a529…`, `crepeat_det.py` `e1dd9266…`); the integration plan (#2469); tier3's
step walk (`deb2bfaa…`); the M2 rulings of 2026-12-21; cov2d's iris read of 2026-12-21T03:58Z; tier3's freeze read
of draft 215fcdb2 (`8410c3a5…`: R1–R4, N1–N5, all applied here).

## 1. O-C4-1: C4's development grid (closes Clarification 3 §2, first item)
- **Architectures (6):** hidden layers {2, 3} × width {32, 64, 128}. These are §6.2's ranges at their ends and, for
  width, the midpoint.
- **Fixed for every architecture.** Each value is fixed before any run, and none is selected:
  | key | value | one-line reason |
  |---|---|---|
  | lr | 1e-3 | AdamW's library default. With no prior run on this refinement, a default is the least-tuned choice |
  | betas | (0.9, 0.999) | library default, same reason |
  | eps | 1e-8 | library default, same reason |
  | weight_decay | 1e-2 | AdamW's library default. It applies to every parameter, biases included (Clarification 3 §1.3); it is not §6.2's λ |
  | epochs | 20 | a fixed hypothesis value (§6.2): 20 full passes over the refinement's rows; no convergence stop (Clarification 3 §1.4). Its cost is checked by §2's timing fit |
  | batch_size | 4096 | large enough for stable minibatch means on the refinement's rows; small enough for several steps per epoch |
  | seed | 2042 | distinct from the estimator seed 42 and C2's frequency seed 1042 (LR's M2 ruling Q9, 2026-12-21, to ens-build) |
  | threads | 32 | must equal the unfold's --threads, so that the (T0, C4) rows pair with T0's (PAIRED_FIELDS "settings"; FD-STAB queue.tsv:2) |
  | device | "cpu" | §2 below |
- **Selection:** §6.2's development rule, as for C2/C3′ (K1 passes; K2 and K3 not worse than B0).
  **Ties:** fewer parameters. At 5 inputs the six counts are distinct (1,281 / 2,337 / 4,609 / 8,769 / 17,409 /
  33,921), so no further tie rule is needed.
- **D1 reports** each architecture's per-epoch training loss. It is a readout, not a criterion.

## 2. O-C4-2: the device. C4 runs on CPU under C-REPEAT as written (closes Clarification 3 §2, second item)
- **Ruling text:** C4's development, G3/G4 and G5 run in CPU mode (torch device "cpu", float64), as C2's and C3′'s do. The node class is §6's: the CPUs of Perlmutter GPU nodes, charged to m3246_g. CUDA is not used. Its repeat
  requirement is §6.3's C-REPEAT **as written** for C2/C3′, not C-REPEAT-DET. The pins are the CPU fingerprint:
  - cpu_model, the BLAS library name, the Python version, the numpy version, the three thread variables' exact strings;
  - for C4 also: torch_version, sha256 of `torch.__config__.show()` (MKL/oneDNN versions, CPU-capability dispatch),
    `torch.backends.mkldnn.enabled`, torch intra-op and inter-op thread counts, and torch's deterministic-algorithms
    flag.
  - C2 and C3′ use the same CPU fingerprint, without the torch keys.
  - **The harness's compare REQUIRES every pinned key to be equal, threads included** (FLAG-5's lesson). A key that
    is recorded but not compared is not a pin.
- **Why:**
  - It keeps all three smooth candidates on one node class and one repeat harness. That class is the one T0's and
    T1's rows ran on (T0 FULL job 63514793: 8 GPU nodes, CPU-mode lanes).
  - It avoids the CUDA route's open pins (GPU model, driver, library) and its cross-node determinism risk, which is
    general knowledge and unmeasured here (§6.3).
    <!-- absence-ok: restates FSD §6.3's scoping of the CUDA route, which this amendment does not use -->
  - **Considered and not chosen: C4 on the A100s (CUDA, C-REPEAT-DET).** Running on GPU nodes in CPU mode already
    spends the expiring m3246_g hours (ACCOUNT-ROUTING-1221). CUDA would add the crepeat_det thread-pin edit, a
    re-freeze of C4's harness, and a pilot whose failure makes C4 NOT ADOPTABLE (§6.3). Its speed gain does not
    move the choice date: development is bounded by M2 and the C2/C3′ runs.
- **§6.3 is amended:** after its "S-MLP on GPU" paragraph, add: "**S-MLP on CPU** (float64, deterministic algorithms
  on): C-REPEAT as written, as for C2 and C3′. Its C-REPEAT pilot must pass on the node class C4 runs on before its
  G3. If it fails, S-MLP is NOT ADOPTABLE. The replay exclusion above is unchanged." The sentence "C-REPEAT-DET is
  the only route this declaration accepts" then reads "for S-MLP on GPU".
- **What this replaces:** §1.1 row C4's prerequisite "its C-REPEAT-DET pilot (§6.3) has passed before its G3", and
  Amendment 1 item 3, both become "its CPU C-REPEAT pilot (§3) has passed on the node class it runs on". The GPU
  route is **not used** by this study. So the GPU-route thread-pin edit to `crepeat_det.compare()` (step walk C4-2;
  plan §3(a)) is not needed, and `crepeat_det.py` stays frozen at `e1dd9266…`.
- **Cost check before development, for pricing only:** one timing fit, 3 × 128, 20 epochs. It runs on the refinement
  rows of ONE pseudo-data development experiment, never data, in the pinned frame (32 threads, on C4's development
  node class), under an ops slot and a director GO. It reports **seconds only**; no loss or output is read. If those
  seconds put C4 over the §6 line plus the +50% cap, the director rules on epochs or batch size **before** any C4
  development run, as an amendment resting on seconds alone.

## 3. A2(a): the repeat harness for C2, C3′ and C4-on-CPU
- **Harness:** a new file `2d-unfolding/crepeat_smooth.py` (M6 part 1). Writer task 0015 was dropped; M6 v1.1 is
  re-posted after the OVERLAP-FIX (SRFF-OVERLAP-1221) lands, with the new srff/spl pins and §2's full key list. It
  imports from `crepeat_det` and does not edit it:
  - a fixed candidate registry;
  - pinned CPU fingerprint keys as in §2;
  - fresh-process and cross-node modes, where a cpu_model mismatch reads NOT COMPARABLE.
- This harness serves as C2's and C3′'s G7 C-REPEAT pilot and as C4's prerequisite pilot. Each pilot runs on the node
  class the candidate's G3/G4 runs on.

## 4. A2(b): G3(a) for the smooth cells
- §1.3's G3(a) names "the effective-partition witnesses of §3.5", which are fixed-edge witnesses. For a (T0, smooth)
  cell they do not apply: the cell has no fixed bins.
- Each smooth cell's G3(a) is:
  - every product finite;
  - every σ_j finite and > 0;
  - J on every jittered product;
  - the refinement-identity witness on every fit (candidate, module sha, config sha, threads, n_rows_measured, and
    frac_clipped; M1's identity keys).
- The data edge-prep and D-STRAD steps do not apply to smooth candidates. That is **tier3's Clarification 4** (B13),
  `FIX-STUDY-DECLARATION-CLARIFICATION-4.md`, PR #2479, cited here and not restated.

## 5. Development rule: one substitution, declared before any run (amends §6.2's development rule only)
- In K1's C3 pull arm (|mean pull| > 0.5 ∧ |t| > 3), the per-functional σ for **every** smooth configuration is B0's
  s5n 200-replica σ: `docs/orchestration/state/s5n/stage1/dev_receipt.json` key `sigma` (153 entries, its
  `sigma_replicas` = 200), sha256 `1ef4096c39e2cfb2ded7d7e70c649eebcea09fbd0b31dca97e7b9d16c9878526`. That is the
  object s5e amendment 3's `development.B0_reference` names ("s5n 200-replica sigma"). It replaces "the candidate's
  own K5". It is committed on main, so it needs no fence entry.
- **Why:**
  - it is one absolute bias bar across all configurations;
  - K5 runs only for the selected row (M2 ruling Q3).
- The selected row's own K5 σ then re-reads its K1 C3, **reported beside the selection, not gating it**. D1 shows
  the selected row's pull arm under both σ.
- **Untouched:** G4(b)'s σ (s5e's K5, recomputed by `sigma_from` and tied to `84266e30…`) and every gate in §1.3.
- The t-arm does not depend on σ.
- The σ source is one pinned input, path plus sha, in M2's prep.json.

## 6. Accounts and pricing (ACCOUNT-ROUTING-1221, Joseph via the director, 2026-12-21)
- **Routing:** GPU-node work charges m3246_g first (cov2d 03:58Z: 10,363.3 node-h left), then m5425. The
  allocation-year end date and m5425's CPU/GPU split are not yet read (cov2d), so nothing here is priced on them. CPU-node work charges m5425 (9,748.3 left). Every GO names its account.
- **Default for the smooth arm: GPU nodes in CPU mode, on m3246_g** (§2), at T0 FULL's measured charged unit, 0.037910
  GPU node-h per unfold (job 63514793; plan §2b):

| candidate | development | G3 + G4 | unfolds | GPU node-h, charged unit | with +50% smooth-fit cap |
|---|---:|---:|---:|---:|---:|
| C2 (9 configs) | 540 | 112 | 652 | 24.72 | 37.08 |
| C3′ (3 configs) | 180 | 112 | 292 | 11.07 | 16.60 |
| C4 (6 architectures) | 360 | 112 | 472 | 17.89 | 26.84 (until §2's timing fit) |
| **total** | 1,080 | 336 | 1,416 | **53.68** | **80.52** |

- **Fallback, m5425 CPU nodes**, at §8's CPU unit (+15%): 37.17 node-h, 55.76 with the cap (unrounded: C2 25.67,
  C3′ 11.50, C4 18.59). Use it only if GPU-node
  queue or charging blocks the default. A candidate's node class is chosen once, before its development GO, and its
  C-REPEAT pilot runs on that class (§3).
- Plus B0's K1 reference: 20 unfolds (0.76 GPU node-h, or 0.53 CPU), if s5e's products fail §4.2 reuse. K2/K3 run
  only for configurations that pass K1.
- **Fit:** the worst case, 80.52, is 0.8% of m3246_g's remainder.
- **G5:** 0.5 GPU node-h charged per candidate, including C1's (A6), on m3246_g.

## 7. Gaps recorded (from tier3's step walk; the plan gains a row for each)
- **M5-C1**, C1's data path: (a) writer 0019 (data edge-prep and the D-STRAD count); (b) the G5 data-unfold driver,
  using c1-config/2 with data and probe800000 edge shas.
- **M5-READ**, the shared G5 readout: writer 0020, per FSD erratum 2. It grades 180, not 183. The plan's M5 line
  changes to match.
- **M7-C1**, C1's G7 package, and **a G7 declaration**: owner LR. It is off the choice path
  (FIXSTUDY-CHOICE-GATE-1221).

## 8. What this amendment does not change
- Every gate's bars, precedence and outcomes.
- The G5 order C1 → C2 → C3′ → C4, and Amendment 1's parallel G3/G4.
- C2's and C3′'s grids.
- Joseph's G4 exception.
- Erratum 2's 180.
