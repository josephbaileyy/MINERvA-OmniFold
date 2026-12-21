# Fix study, clarification 3: C4's objective, weight decay and pins (§6.2, §6.3), and the second read of C4 v4

**By:** the tier3-design lane, 2026-12-20, for ops' freeze-read request under DIR-RULING-C4V4-EDIT-1220. It follows
clarifications 1 (#2460, C2) and 2 (#2464, C3′), the route DIR-OK-C2-CLARIFICATION-ROUTE-1220 accepted.

**Applies to:** `FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac714959105b9fa…`), §6.2 ("S-MLP, the reference") and
§6.3 (C-REPEAT-DET), candidate C4.
**Code read:** branch `lane/c4v4-smlp-20261220` at `bf39a3cdc051df9a0fbd97a41f3d9473c1f4a27b` (base main `b1597994`),
in `2d-unfolding/`:

| file | sha256 |
|---|---|
| `mlp_refine.py` | `12b0a529adf87232ad26d226b84c205ddc28dcd8c229bb7ea5ae14ae9ba32e3a` |
| `crepeat_det.py` | `e1dd92662add4a40792dfdc33c12988ed31bb55e6220c38ec6ab08762be22f6b` |
| `test_mlp_refine.py` | `befa3040818626dbf0c514fc5b0bbef44727e29afe3c950ef862192c67a0a2b7` |
| `test_crepeat_det.py` | `159a1dcf2e8fd702cb4fc8af5ad741c048d4b99ae00e72f7473a884ee6912b3a` |

**Written before any C4 development run, C-REPEAT-DET pilot, G3 read or result.** It changes no gate, refusal or
C-REPEAT premise.

## 1. What §6.2 and §6.3 leave open, and the binding reading

§6.2 says: "S-MLP, the reference: 2–3 hidden layers, 32–128 wide, SiLU, AdamW, BCE with logits. These are review #2's
settings, held as hypotheses. It is adoptable only under §6.3."

The code fixes the following (`mlp_refine.py:8-13`, `:141-143`, `:217-257`), and this reading binds:

1. **Objective:** each minibatch S minimizes (1/|S|) Σ_{i∈S} v_i · BCEWithLogits_i.
   - Labels are y = (signed_w > 0).
   - v_i = |w_i| / mean|w|, taken over the whole fit set, not per batch.
   - This is the same per-row objective as clarification 1 §2, written as a batch mean.
2. **Inputs are standardized by pinned template mean and SD,** as for C2: z = (feat − mean)/sd, with mean and sd
   pinned inputs the module takes as given, as C2's are.
3. **Weight decay is AdamW's decoupled decay on every parameter, biases included** (limitation-resolver's ruling,
   disclosed at `mlp_refine.py:13`). It is a separate hyperparameter, not §6.2's λ.
   - Unlike C2 and C3′, C4 has no unpenalized intercept when weight_decay > 0.
   - So the identity Σ|w|(2g − 1) = Σ signed_w, which holds when nothing is clipped, is not guaranteed for C4. It is
     also not guaranteed at a finite epoch count with minibatches. G4's bias readings must not assume it.
4. **Training is a fixed schedule:** seeded initialization (`torch.manual_seed`), a seeded CPU permutation generator
   for the minibatch order, a fixed number of epochs, AdamW with amsgrad off and foreach off, float64 throughout.
   - There is no convergence criterion and no cap refusal. §6.2's "same solver … refusals" applies to C3′, not to
     S-MLP.
   - A non-finite loss or logit refuses.
5. **The refinement transform is T0's,** as in clarification 1 §3: g clipped to [10⁻⁶, 1 − 10⁻⁶] and w̃ = |w|·max(0,
   2g − 1). Zero-weight rows must be dropped before the call; the module refuses them (`:217-219`).

## 2. Two open items for the director (not decided here; they bind development and G3 entry, not this code)

- **O-C4-1: C4's development grid.** §6.2 gives layers (2–3) and width (32–128) as hypotheses. It gives no values or
  grid for lr, betas, eps, weight decay, epochs, batch size or the seed. C2 and C3′ have a declared grid, and C4 does
  not. The development runs need a declared grid, written before they run, with the §6.2 development rule and a tie
  rule. This record does not choose one.
- **O-C4-2: the device, and C-REPEAT-DET on CPU.**
  - §6.3 defines C-REPEAT-DET for S-MLP on GPU: deterministic mode, pinned to one GPU model, driver and library
    version.
  - The module and harness also run on CPU, where the GPU fields read "none". The fresh-process repeat's tests run
    on CPU only (torch 2.16.0+cpu here; no GPU build on omni-fleet).
  - Two choices are open:
    - whether a C4 run may use the CPU, and if so under which route (C-REPEAT as written, as for C2/C3′, or
      C-REPEAT-DET with gpu_model "none");
    - which GPU model the GPU route pins.
  - Either way the device is a spec key, and it is in every receipt's hashed spec (`crepeat_det.py:30-41`).

## 3. Conditions on the C-REPEAT-DET pilot (harness scope, not blocking this freeze)

- **The harness compares three outputs bit for bit** (w_refined, g, frac_clipped), as the code says
  (`crepeat_det.py:7-8`). It compares them across two fresh processes on one machine (`:379-415`), against that
  run's own fingerprint. The cross-node witness and the full artifact check are C-REPEAT's, outside this harness.
- **What `compare` pins** (`:43`, `:333-336`): gpu_model, driver_version, torch_cuda_build, cudnn_version and
  torch_version, plus the six determinism flags.
  - It records but does not compare the three thread variables (`:161-163`), and it records no torch intra-op
    thread count, Python version or numpy version.
  - A thread difference still fails closed, because the output sha256s must match.
  - For a CPU route, the pilot's pin should add the torch thread count. MINOR.

## 4. The second read of C4 v4 at bf39a3cd: PASS for freeze

- **§6.2 item by item.**
  - The structure matches: hidden layers ∈ {2, 3} and width ∈ [32, 128] (other values refuse), SiLU, AdamW,
    BCE with logits, labels signed_w > 0 with weights |signed_w|.
- **§6.3 item by item.**
  - Deterministic mode is set and read back: `use_deterministic_algorithms(True, warn_only=False)`, cudnn
    deterministic on and benchmark off, TF32 off for matmul and cudnn.
  - On CUDA, CUBLAS_WORKSPACE_CONFIG ∈ {`:4096:8`, `:16:8`} is checked at import and again at the call, and CUDA must
    not be initialized at import.
- **Commit 2 (bf39a3cd), read line by line.** The receipt test now builds its fingerprint with explicit
  determinism flags, and uses the real `fingerprint("cpu")` only for the key-set assertion. This removes the
  order dependence (host 1's failure). Two blank lines are dropped. No source module changes.
- **Re-run (tier3, omni-fleet).** From `git archive bf39a3cd`, all four shas re-hashed as above. venv-torch-cpu
  (Python 3.12.16, torch 2.16.0+cpu, numpy 1.26.4), all three thread variables = 1, nice 19:
  - `test_mlp_refine.py`: "Ran 14 tests in 11.595s / OK";
  - `test_crepeat_det.py`: "Ran 7 tests in 5.619s / OK";
  - both rc 0, agreeing with ops' host runs.
- **The discrimination point: g bounded pointwise in the 1-D density test** (`test_mlp_refine.py:361-381`).
  - Re-derived. g_true = (2 + x)/(3 + x) runs 0.66722–0.74969 on the grid, so the best constant misses by 0.04123,
    more than the 0.03 bound.
  - Probe: with the model's input zeroed in training and evaluation (a flat g), the bound fails at 0.04706.
  - The aggregate check is full-batch (batch 200 = n) with weight decay 0, so the output bias's stationarity forces
    it. It is a convergence check, not a shape check.
  - NIT: its comment calls it "a separate, stricter requirement". It does not say the bias forces it.
- **Other mutants (scratch copy):**

  | mutant | failing tests |
  |---|---|
  | raw weights (no mean-one) | the objective fixture and the density test |
  | ReLU for SiLU | the structure test |
  | the sum loss for the batch mean | the objective fixture |
  | weight decay not passed to AdamW | the structure test |
  | layers built in float32 and cast to float64 | none: survives, as expected, since only the initial draw's rounding changes and training stays float64 |

**Verdict:** C4 v4 at `bf39a3cd` may be frozen with the four shas above, under the reading in §1.
- O-C4-1 and O-C4-2 are the director's. They must be settled before C4's development runs and C-REPEAT-DET pilot.
- §3's MINOR goes to the pilot's pin.
- Per Amendment 1 (#2456, if merged as drafted), C4 enters G3 only after that pilot passes.
