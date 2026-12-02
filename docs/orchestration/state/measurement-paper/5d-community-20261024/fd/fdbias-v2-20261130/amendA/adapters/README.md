# FDBIAS Amendment A: the per-truth adapter package (2026-12-02; for the two-family read and the director's binding)

**By** limitation-resolver, under the director's ruling (b) of 2026-12-02 and its conditions on monkeypatching. A0-L
(record b5d82620, `run/a0l.json` 1e32b96a) found three native build truths (nominal, W2, W3), two needing adapter (i)
(W1, stage0c_gibuu), five needing adapter (ii) (the A7 truths), and closure_nuwro UNKNOWN. The GiBUU family is empty
without adapters. Nothing in this package changes A0-L's HELD verdict. The director binds the adapters, (i) and (ii)
separately.

| file | sha256 | role |
|---|---|---|
| `fdbias_truths.py` | `b48cd039c3d7a20ffb438fc12a7aab4531d3fb0ba09ded14d2822b215323315d` | the wrapper: `load_ratio` (by pin, hash re-checked, schema per class), `model_for`, `adapted()` (installs, then restores) |
| `test_fdbias_truths.py` | `8e4f022450cc1c2d0ebdf56332623424908f482f9fe936f0cae6f97285dbd8e9` | the harness: 14 cases, each with an expected value (`receipts/harness.txt`) |
| `mutants_fdbias_truths.py` | `34a6f5f283ebcee29236538a959f3eb54845c8d40b8b30d3f651baf239927c51` | 8 mutants, each killed by its own target class (`receipts/mutants.txt`) |

**Imported unchanged (sha256 at this commit):**

| file | sha256 | note |
|---|---|---|
| `fd_1b_toys.py` | `869a65c3…` | byte-unchanged (A1) |
| `s5n_pseudo.py` | `8981f97b…` | |
| `s5p_truths.py` | `40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913` | last changed in `b1e6e3b91` ("[s5p] Review round 2 recorded", 2026-09-27). It is the reviewed s5p code behind the joint-5D result (OI-193, recorded 2026-10-05), whose `install` this package reuses as written |
| `s5e_deform.py` | `6726ff99…` | |
| `s5e_candidate.py` | `bda8c48c…` | |
| `fd_f0_regrade.py` | `0dfa722c…` | the source of every pin |

## Every attribute patched (condition 1)

Patches made by `adapted()`, in this process only, and restored on exit, whether normal or not:
- **`fd_1b_toys.truth_model`:** replaced by a lookup. It answers the adapted truths and delegates every other truth to
  the original function unchanged. `experiment()` and `half_truth()` read it at call time.
- **`s5n_pseudo.truth_weight`:** wrapped by `s5p_truths.install`, adapter (ii) only. That adds `coarse_ratio` and
  `fine_ratio` and delegates every other name to the function it wraps.
- **`s5n_pseudo.TRUTHS`:** extended by `s5p_truths.install`, adapter (ii) only.

Not this package's: `fd_1b_toys.run`'s native `s5e_candidate.install(CONFIG)`. It patches `s5n_pseudo.truth_weight`
(adding `ratio_nd`), `TRUTHS`, `refine_params` and `code_digests`, exactly as every LL5D run already does. The harness
applies it first, as the native baseline.

## What the harness shows (conditions 2–4)

- **Identity:** with both adapters installed, nominal, W2 and W3 give **exactly** (array_equal) the outputs of
  `fd_1b_toys.experiment` without them, in toy mode (seed 4,801,000) and in derivation mode. `truth_model` still
  answers nominal ("nominal", 0.0) and W2/W3 ("ratio_nd", 1.0). Synthetic inputs on the real 5D grid; the committed
  ratios are loaded by pin.
- **Adapter (i):** W1's weight equals `s5n_pseudo.eavail_ratio_weight` on the same ratio exactly, and is non-trivial.
  W1's derivation-mode truth equals `fd_1b_toys.build_full` at that weight.
- **Adapter (ii):**
  - A7_mnvtune's weight equals `s5p_truths.hypothesis_weight` exactly.
  - A synthetic coarse ratio with the committed file's structure and a non-trivial ρ exercises the `coarse_ratio`
    path. It is labelled synthetic.
  - The four fine truths map to `fine_ratio`.
- **Pins:** each ratio loads by its fd_f0_regrade pin and its hash is re-checked. These are refused:
  - a tampered pin;
  - the wrong schema;
  - closure_nuwro, which is not committed;
  - an adapter (ii) truth with only (i) enabled. With only (i) enabled, s5p's truths are not installed.
- **Undo:** after exit, and after an exception inside the context, all three attributes are the exact original
  objects. A fresh process importing the modules sees no patch.

## Findings for the director

1. **A7_mnvtune is nominal under this construction (KEPT, as bound; the director, 2026-12-02).**
   - Its committed hypothesis (`null-mnvtune_v1-J.json`, sha256 `ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76`)
     is MnvTune v1 over itself, with ρ = 1 in all 243 cells. Its weight is exactly 1, the same truth as nominal.
   - **The degeneracy is inherited from F0.** F0 used the same pin:
     - `fd_f0_regrade.py:135`, `dict(name="A7_mnvtune", row=4, group="prior", own=None, f4="mnvtune", d16="mnvtune_v1", cal="MnvTune_v1")`;
     - `:103`, `HYP = {"mnvtune_v1": "ceea00e7…"`, the file's computed sha256;
     - `:611`, `spec_of[t["name"]] = ("f4", {"hyp": HYP[t["d16"]]})`.

     In F0 the member differed from nominal only by construction (expectation-mode f4 products, against nominal's
     Poisson row-1 products).
   - Under Amendment A both members are nuisance-drawn toys at r = 1, on different seed slots. They are two
     independent ensembles of the same truth, so they have the same expectation.
   - The amendment's build set is bound (§2, "The build set and families are unchanged (§2.1, O-6)"), so this package
     cannot change it.
   - Whether a ρ = 1 member double-weights nominal in the GENIE family's statistic is put to the readers. The lines
     that combine members are amendment §2 line 125, `M_f^raw = (1/n_f) Σ_k (b_k b_kᵀ − N_k)`, and rev 1 §2.1–2.3
     (`FDBIAS-DECLARATION.md:142`, "each member gets an equal share"; `:171`; `:183`, C_bias = Σ_f M_f).
   - Any fix would be a separate, read amendment to the build set, ruled by the director.
2. **The four fine A7 truths need pscratch files.**
   - Their ρ arrays are in `ratio["rho_npz"]`, pinned pscratch npz files (for example
     `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz`, `124e7261…`).
   - **This local package is bound on its synthetic and coarse checks only.** Adapter (ii)'s fine path is
     "synthetic-verified only" until the real-ρ positive cases run.
   - Those cases go into A0-N's connect as named items (read-only, the 4 rho_npz paths listed), under a fresh cov2d
     ack on guard rev 5 and the director's GO. They are checked against cov2d's protected-path list first.

## Price

| adapter | truths | local | NERSC |
|---|---|---|---|
| **(i)** `eavail_shape` | W1, stage0c_gibuu | code, harness and mutants done | none extra; the real-input check rides A3's pilot: 2 truths × 3 items = 6 items, **0.19 node-h** |
| **(ii)** s5p coarse/fine | A7_mnvtune (coarse); A7_genie_cv, A7_genie_mec, A7_nuwro, A7_gibuu (fine) | code, harness and mutants done; the coarse positive case is local | a read-only truth-side read of the 4 pinned `rho_npz` files (it could join A0-N's connect), then positive cases and the pilot: 5 truths × 3 items = 15 items, **0.47 node-h** |

Neither adapter changes A3's inventory (2N + 4 items per retained truth) or §8's price per truth. Enabling (i) without
(ii) leaves the GiBUU family as stage0c_gibuu alone, and GENIE and NuWro without their A7 members.
