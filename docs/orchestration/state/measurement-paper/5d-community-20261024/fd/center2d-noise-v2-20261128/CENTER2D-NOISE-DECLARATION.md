# DECLARATION CENTER2D-NOISE: how much of CENTER2D's data-level M is training noise, from three new seed sets of every band but Flux (rev 1; tier3-design, 2026-11-28)

**Under:** Joseph's "sounds good to the b1 plan" (2026-11-28), relayed by the director. The plan is option (b1) of
tier3-design's pricing note of 2026-11-28 (`pricing-center2d-noise-20261128.md`, sha256 `86c1d0c8…`, sent to the
director and not committed). The director's message fixed its scope and added three provisions:
1. **the Flux extension, pre-stated:** Flux's 100 universes at the same three new seeds, paired with b1's X₀ at those
   seeds. It runs later, on a separate GO, with its estimator and pass rules fixed here (§7);
2. **b1's per-seed products archived off pscratch,** so a later Flux run can pair with them (§8);
3. **a same-seed reproduction check first at the extension:** one X₀ and one universe against the stored b1
   products, at the G2R ε floor, before any Flux unfold (§7).

The director also asked this text to fix:
- the extension rule (+2 seed sets if any rank-band jackknife SE exceeds 0.10; §6);
- COVFIX blinding (§11);
- the fence families, with the new job family (§10);
- the re-stage under part B's quota check (§4);
- a `$UNI` purge check folded into the first connect (§4, step 1).

**What this PR authorizes: nothing runs.**
- **Timing (director, 2026-11-28):** the compute runs after COVFIX P1 W1 and PTMC are paid for, and after the
  director has collected geanttw P2–P3's and B3's node-h.
- **Approvals still needed:** a code PR, mutation testing (after the director's load check), the director's binding,
  cov2d's ack and a GO. None is asked for yet.

**This text is fixed before any number below is computed.** Its sha256 goes to the director, who reviews and merges
it. Nothing is tuned on the output.

**MEASURES:** at the data, for the 42 non-Flux bands of the reported 2D covariance C_new:
- the seed-averaged part Σ b̄ b̄ᵀ of CENTER2D's M = Σ b bᵀ;
- the training-noise part Σ Cov_seed(b);
- both by CENTER2D's own readings (R1, R3), with a jackknife SE over seed sets.

Flux enters as an upper bound until the extension runs. All of it is descriptive.

**CANNOT AUTHORIZE:**
- any change to a covariance or to its centring convention (Joseph's, and it would interact with COVFIX);
- any note, paper or Overleaf text;
- a coverage statement;
- calling Σ b̄ b̄ᵀ "physical response asymmetry." b̄ is the seed average of the offset. It also holds any effect of the
  method that does not depend on the seed, for example a regularization difference between a universe unfold and the
  nominal one. This study separates seed noise only;
- the Flux extension or the +2 extension: each needs its own GO (§6, §7);
- any removal on NERSC, which is a separate confirmation (§4, step 8).

**Paths and blobs.** `fd/` paths are under `docs/orchestration/state/measurement-paper/5d-community-20261024/`. Every
committed file below was read at origin/main `6e5494f72c6c0805eec5d50c7513fa29f71c055d`. Each sha256 is of the file's
bytes, computed with `shasum -a 256`.

## 1. The quantity and the estimators

**One realization** s is one full seed set:
- X₀⁽ˢ⁾: E_R's argv at `--seed s`;
- every non-Flux universe and lateral at `--seed s`.

They share the seed, as at seed 42 (CENTER2D §4).

**Per band**, on E_R's 205 cells. Each product's vector is `hXSec2D` flattened in C order at `rep`, the rule of
`re2c_rollup.Cells.vec` that `g2r_readout` used for `data_g2r.npz`'s rows (`re2c_rollup.py:173-175`; `g2r_readout.py:309`, written at `:315-316`):
- **weight band:** b⁽ˢ⁾ = mean_i X_i⁽ˢ⁾ − X₀⁽ˢ⁾ (weight 1 for every non-Flux band, as in `wcov`);
- **lateral:** the same over its two S3 unfolds. Muon_Energy_MINOS uses the X01-rescaled vectors
  minos_x⁽ˢ⁾[u] = (H_u⁽ˢ⁾ ⊙ scale[u][:, None]).ravel(C)[rep], with `scale` from `minos_rescaled.npz` (CENTER2D §3).

**The set B42:** the 42 bands of CENTER2D's 43 other than Flux:
- 37 weight bands, 75 universes (2p2h has 3);
- the 5 laterals, 10 unfolds.

**The realizations used for every decision: the new seeds only.** s ∈ {s₁, s₂, s₃}, so K′ = 3, or K′ = 5 after the
+2 extension (§6).
- **Why seed 42 is left out.** This study was chosen after seed 42's M was read as APPRECIABLE. Conditional on that
  observed b⁽⁴²⁾, a U-statistic that includes it is pulled toward it: at K = 4,
  E[Ŝ | b⁽⁴²⁾] = ½ b̄b̄ᵀ + ¼ (b⁽⁴²⁾ b̄ᵀ + b̄ b⁽⁴²⁾ᵀ) (Grok read, 2026-11-28). The new seeds are drawn independently
  of that selection, so on them Ŝ is unbiased conditionally as well.
- **What seed 42 is still used for:**
  - the K = 4 estimates including realization 42, printed as a secondary column only;
  - the comparison R3(Ŝ)/R3(M_B42⁽⁴²⁾);
  - controls C-REPRO42 and C-REC42.
- **A change from the approved plan, accepted by the director (2026-11-28, ruling 1).** The plan said K = 4 including
  seed 42. The runs, scope and price are unchanged; only which realizations enter the decision changes.

**The estimators,** for each band b and summed over B42, with K the number of realizations used (K′ for decisions):

| quantity | estimator |
|---|---|
| seed-averaged term Σ b̄ b̄ᵀ | Ŝ = Σ_b (1/(K(K−1))) Σ_{s≠t} b⁽ˢ⁾ b⁽ᵗ⁾ᵀ, unbiased for i.i.d. realizations of one recipe; Ŝ need not be positive semi-definite |
| expected M, E_seed[Σ b bᵀ] | M̄ = Σ_b (1/K) Σ_s b⁽ˢ⁾ b⁽ˢ⁾ᵀ |
| noise term Σ Cov_seed(b) | N̂ = M̄ − Ŝ, which is exactly the unbiased (1/(K−1)) sample covariance of b⁽ˢ⁾ over s, summed over bands |

- Each estimator is computed per band and then summed. The cross-band correlation that X₀'s shared noise brings
  enters the SE through the jackknife (§5), not the point values.
- **Flux, until §7 runs:**
  - b̄b̄ᵀ_Flux is positive semi-definite, and R1 and the R3 rank-band means are linear in the matrix (U, Λ fixed from
    C_new). So in expectation, Ŝ gives lower bounds on Σ_all b̄ b̄ᵀ's R1 and R3. That holds even though Ŝ need not be
    positive semi-definite.
  - The largest r_k and ε are not linear, so no bound applies to them.
  - Ŝ⁺ = Ŝ + M_Flux⁽⁴²⁾ uses CENTER2D's measured seed-42 Flux term. E[b bᵀ] ≽ b̄b̄ᵀ holds only while Flux is random.
    Once M_Flux⁽⁴²⁾ is observed, it can fall on either side (CENTER2D §4), so Ŝ⁺ is **not** an upper bound. It is
    printed only as a sensitivity column, and no label is decided on it (§5).
  - CENTER2D's record puts Flux at 0.020 / 0.026 / 0.028 of M's rank-band means (`R5.per_band`).

## 2. What runs: b1

**Seeds.** s₁ = 1042, s₂ = 2042, s₃ = 3042. The +2 extension (§6) uses s₄ = 4042 and s₅ = 5042.
- `re2_driver.py` gives `--seed s` to classifier 1, s + 1 to classifier 2, s + 2 to the regressor
  (`re2_driver.py:2345-2348`) and s + 3 to the refinement (`:2275-2276`). So realization s uses {s, …, s + 3}.
- These sets are disjoint from each other and from seed 42's {42, …, 45}.
- They are also disjoint from part B's S4 panel (42–57), from COVFIX N3's 9_300_000–9_300_049
  (COVFIX-DECLARATION.md:551) and from every other estimator-seed range COVFIX fixes. The code PR checks that last
  claim against COVFIX's committed seed table.
- No `--bootstrap-seed` is given, as at seed 42.

**Runs per seed set:** 86. Each is the seed-42 row's argv with only `--seed` changed (control C-ARGV):

| kind | count | argv source | CPUs |
|---|---:|---|---:|
| X₀ | 1 | `partb_runs.tsv` row `ER` (J1.1) | 64 |
| weight universe | 75 | `partb_runs.tsv` J2 rows, every band but Flux, plus G2R's `--miss-map $MAP` (`g2r_jobs.py:64`), as G2R's `A_*` runs | 128 |
| lateral | 10 | `partb_runs.tsv` J3 rows `S3_<L>` | 128 |

- `partb_runs.tsv` is `526b70e0cda78ef476f921d817ff264f67f1b8844b241ca4e65083a196a1127b`.
- b1 is 3 × 86 = 258 runs, plus the 3 reproduction runs of §4 step 3.

**The code.** A clean deploy at the bound commit. The 19 files G2R bound (`fd/receipts-cov2d/g2r/D_Ua/job_bound-*.sha256.txt`)
are byte-identical on origin/main `6e5494f7` to G2R's deploy `401733bc…`. That was checked file by file with
`shasum -a 256` for this text, and covers `re2_driver.py` (`e226daf3…`), `omnifold.py` (`e9623412…`), `g2r.py` and
`partb_runs.tsv`. Control C-DEPLOY re-checks them on the deployed tree.

**The threads:** part B's lane configuration, as G2R ran it: 128-CPU lanes, two to a node; X₀ at 64.
- **The thread exports:** `g2r_env.sh:42` (`b3ad1d04…`): `OMP_NUM_THREADS=64 MKL_NUM_THREADS=1
  OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1`. `g2r_job.sbatch:17` sources it.
- **Steps 3 and 4,** and the Flux extension, source that same file and use the same `srun -c` per kind as G2R. Each
  job log records its exports and `-c`, and control C-ENV compares them with G2R's job logs.

**The inputs:**

| input | path | digest |
|---|---|---|
| `$UNI` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root` (171,117,087,867 B) | `220c479e…` (part B `inputs.stat`) |
| `$MC` | `…/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root` | `d40aea69…` (`re2_env.sh`) |
| `$FLUXU` | `…/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` | `5eecae84…` (`re2_env.sh`) |
| `$MAP` | `/pscratch/sd/j/josephrb/cov2d-g2r-20261112/prepare/g2r_map.npz` | `956531e3…` (`g2r_prepare.json`) |
| `$CV` (staged) | from `/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root` | `43f8cc16…` |
| `$ACT/<10 laterals>` (staged) | from `/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged/` | part B `inputs.stat`, e.g. BeamAngleX_0 `38b9fc30…` |

**The NuE constraint file.** G2R's connect logs stat `sorted_NuEConstraint_FHC_RHC_IMD.txt` as "stat only; not a …
input" (`g2r/AR23_Ua/README.md:29`). `grep -rn NuEConstraint 2d-unfolding/re2/` finds it only in
`partc/re2c_export_cov.py:57`, which no run here calls. The code PR repeats this check on the deployed tree, together
with a `SetNuEConstraint` grep of every module the job imports.

## 3. Where the realization-42 inputs come from

**Already committed** (each read only after its sha256 matches):
- `rep` and `w_flux` from `fd/receipts-cov2d/readout/AR23/blocks_AR23.npz` (`abaebaea…`);
- CENTER2D's record `fd/center2d-v2-20261128/run/center2d.json` (`b90070e1…`), for control C-REC42.

**Local:** E_R's `xsec.root` at `/Users/josephbailey/c2eff-data/c2eff-run1/files/inputs/001_xsec.root`, `a5c13fc3…`.

**Re-read from pscratch at step 1** (this study's fetch list: CENTER2D's data-side files without its two tune blocks, by the same digests):
- `data_g2r.npz` (`3b8cc7ce…`): `C_new` and the 37 non-Flux `band__<b>` plus `band__Flux`;
- `cov2d_Q_205.npz` (`7153b194…`): `x`;
- the 10 `S3_<L>/xsec.root`;
- `minos_rescaled.npz` (`8912376e…`);
- S5_R (`631cf255…`), for C-REC42's lateral chain.

CENTER2D removed its local copies on 2026-11-28, after its receipt.

**Also read at step 1,** for C-VEC: two G2R seed-42 products from `g2r/readout/data/products.tsv.txt`:
- `A_MaRES_0` (`cf83ef47…`);
- `A_2p2h_0` (`021a56ef…`).

## 4. The order (each step after the first contact is under the binding; any STOP after contact is terminal)

**Step 1, the first connect (one login node, read-only).** In order:
1. the cert, the fence (§10) and LR told START;
2. a **purge check:** a stat (no open) of every pscratch input of §2 and §3. Its record holds size, mtime, inode and
   atime for each;
3. one O_RDONLY|O_NOATIME|O_NOFOLLOW tar stream of §3's 16 files, with same-process before and after stats, as
   CENTER2D's reader did. They are verified on the laptop against the committed digests;
4. LR told END.

Notes:
- A missing or mismatched input is a STOP. It goes to the director with the list, and nothing is submitted.
- The record prints each input's last atime. Lustre atime is per-client and lazy, so it is reported, never used to
  order reads.
- Step 1 makes realization 42 safe on the laptop before any compute, so a purge between the steps cannot cost it.

**Step 2, the re-stage.** On a DTN: copy `$CV` and the 10 laterals (504 G) from CFS into this campaign's namespace
`/pscratch/sd/j/josephrb/c2dnoise-<UTC date>/inputs/`, and hash each copy against its declared digest. This is part
B's `re2b_dtn_hash.sh` procedure (RE2-PARTB-REPORT §3).
- **Part B's quota rule (B9):** `showquota` before staging, with the projected use after staging ≤ 90 %. Otherwise
  STOP.
- Nothing is written to CFS.

**Step 3, the reproduction job (1 node, limit 01:00:00).** Three runs at seed 42 with the deployed code, each compared
on the laptop with its stored seed-42 product:
- E_R, against part B's `ER/xsec.root` (`a5c13fc3…`);
- MaRES:0 with `--miss-map $MAP`, against G2R's `A_MaRES_0` (`cf83ef47…`);
- `S3_MuonEnergyMINOS0`, against part B's (`47616036…`).

**The rule** (control C-REPRO42), for each pair, on `hXSec2D`:
- the per-cell maximum relative difference is ≤ 1e-8, RE-2's bound equality rule (RE2-DECLARATION.md:42; G2R's
  `ENVTEST_TOL`);
- and ε ≤ 1e-9. Here ε is G2R's reading (‖Λ^{-1/2} Uᵀ ΔM U Λ^{-1/2}‖₂ on C_new's retained ranks) of the change in
  CENTER2D's seed-42 M when the rerun replaces the stored product.

A failure is a STOP before any seed-set job.
- C-REPRO42 tests three rows, one of each kind (X₀, an override universe, a lateral). It is not a proof for all 86.
  C-DEPLOY, C-ARGV, C-ENV, C-MAP and C-SEED cover the rest by construction.
- The 1e-9 threshold is set against G2R's measured floor, ε = 2.587e-10. That floor is the change in Q_R when the
  override-off Flux:23 and MaRES:0 reruns are substituted (`data_g2r.json` `floor`; `g2r_readout.py:113-125`). It
  is not a same-recipe change in CENTER2D's M; it is cited as the reference scale only.

**Step 4, the seed-set jobs.** Six one-node jobs, two per seed set, 43 runs each in two lanes.
- **The limits:** COV2D's `limit_of` rule (`cov2d_jobs.py:62-64`: 1.25 × (longest lane + 300 s), rounded up to the
  minute) applied to part B's `est_s` (ER 866 s, universe 1,150 s, lateral 1,678 s). Packed greedily, the longest lane
  is 26,356 s, so the limit is 09:16:00.
- **The expected wall:** about 5.3 h, at the measured rates.
- Each submission passes the fence and the charge gate. The gate prices every unfinished attempt at its limit, as G2R's
  `gate` does.
- Job name family: `c2dnoise_` (§10).
- Outputs go to `c2dnoise-<date>/out/<label>/xsec.root`. Each job writes its own SHA256SUMS on the node.

**Step 5, the readout connect.** One O_NOATIME tar stream of the 258 products and the node SHA256SUMS. Verified as in
step 1. sacct for outcomes; squeue only inside the fence.

**Step 6, the analysis (laptop, seconds; OMP/OpenBLAS threads = 1).** §5's readings and labels and §9's controls, then
the record `c2dnoise.json`.

**Step 7, the archive** (§8).

**Step 8, the staged inputs.** `c2dnoise-<date>/inputs/` is removed only after the archive is verified, under part
B's B9 conditions: stat against the DTN record, one ledger row per file, literal paths. It also needs the director's
confirmation at that time. The products and the namespace's records are not removed.

## 5. The readings and the labels (fixed here)

**The basis:** C = C_new = U Λ Uᵀ (`numpy.linalg.eigh`), with retained ranks above 1e-12 of the largest. ndf = 205 in
CENTER2D's record. Rank bands are 1–73, 74–139 and 140–ndf.

**Readings,** for each of Ŝ, M̄ and N̂ on the new seeds (K′); the sensitivity column Ŝ⁺; the secondary K = 4
column with seed 42; and the seed-42 term M_B42⁽⁴²⁾:
- **R1:** tr(·)/tr(C);
- **R3:** the rank-band means of r_k = u_kᵀ (·) u_k / λ_k, the overall mean, and the largest r_k with its rank. The
  largest r_k is descriptive; no label uses it;
- **R5, per band:** each band's R1 and R3 values, with the top five by each;
- **the noise share per rank band:** f = R3(N̂)/R3(M̄) on the new seeds, with its SE. Also printed:
  R3(Ŝ)/R3(M_B42⁽⁴²⁾), i.e. how much of the seed-42 reading the seed-averaged term carries.

**The SE: delete-one-seed-set jackknife over the K′ new seeds.**
- For each reading θ, θ₍₋ⱼ₎ is computed with new seed j left out, for each j of the K′.
- SE = √((K′−1)/K′ · Σ_j (θ₍₋ⱼ₎ − θ̄₍.₎)²).
- At K′ = 3 each leave-one-out keeps 2 realizations, so its U-statistic (one cross pair) is defined.
- Whole seed sets are deleted because the bands share X₀⁽ˢ⁾.

**The critical value:** c = t_{0.975, K′−1}, which is 4.303 at K′ = 3 and 2.776 at K′ = 5. Grok's read noted that
z = 2 on so few seed sets labels too often. The director ruled for t, not a fixed tolerance (2026-11-28, ruling 3).

**The labels of b1 (before the Flux extension):**

| label of the 42 bands' Σ b̄ b̄ᵀ | rule |
|---|---|
| **APPRECIABLE** | in some rank band, R3(Ŝ) − c·SE ≥ 0.10. Ŝ omits Flux's non-negative term, so this holds for all 43 bands in expectation |
| **BELOW THE BAR, FLUX PENDING** | in every rank band, R3(Ŝ) + c·SE < 0.10 |
| **UNRESOLVED** | neither |

- No NEGLIGIBLE or INTERMEDIATE label is given at b1. Flux's seed-averaged term is not bounded from above by any
  record in hand. Ŝ⁺ is printed as a sensitivity column only.
- UNRESOLVED prints the point values and their SEs. It prints no point label, so it can't be quoted as a decision.

**The labels after the Flux extension (§7),** on Ŝ_all = Ŝ + Ŝ_Flux with the same SE rule:

| label | rule |
|---|---|
| **APPRECIABLE** | in some rank band, R3(Ŝ_all) − c·SE ≥ 0.10 |
| **NEGLIGIBLE** | R1(Ŝ_all) + c·SE < 0.01 **and** in every rank band R3(Ŝ_all) + c·SE < 0.10 |
| **INTERMEDIATE** | in every rank band R3(Ŝ_all) + c·SE < 0.10, but R1(Ŝ_all) + c·SE ≥ 0.01 |
| **UNRESOLVED** | none of the above (point values and SEs only) |

**How each reads, fixed now:**
- **APPRECIABLE:** after averaging over training seeds, nominal centring would still add at least 10 % on average in
  some rank band, beyond c·SE.
- **BELOW THE BAR, FLUX PENDING:** the 42 non-Flux bands' seed-averaged term is under 10 % on average in every rank
  band, beyond c·SE. Whether the seed-42 reading is training noise as a whole waits for Flux.
- **NEGLIGIBLE (after Flux):** the seed-averaged term is below CENTER2D's NEGLIGIBLE bars beyond c·SE. The seed-42
  APPRECIABLE reading is then training noise, to that precision.
- **INTERMEDIATE (after Flux):** visible in the trace, but under 10 % on average in every rank band.
- **UNRESOLVED:** the seeds run cannot place it.

None of these licenses a cause beyond seed noise (CANNOT AUTHORIZE).

## 6. The +2 extension (pre-stated; runs only on a director GO)

**Trigger:** at K′ = 3, any rank-band jackknife SE of R3(Ŝ) > 0.10.

**What runs:** two more seed sets, s₄ = 4042 and s₅ = 5042. They are b1's 86 runs each, under the same deploy, fence,
gate and controls (172 runs). The readings and labels are then recomputed at K′ = 5.

**What it costs:** 21.5 node-h expected. The hold is 4 jobs at the 09:16:00 limit, 37.1 node-h.

**The order:**
- The trigger and the SEs go to the director, who decides the GO on the balance at that time.
- Without the GO, the K′ = 3 result is reported with "extension triggered, not run".
- At most one extension. If an SE still exceeds 0.10 at K′ = 5, the result is reported as it stands; the label rules
  above already handle it.

## 7. The Flux extension (provisions 1 and 3; runs only on a separate GO)

**What runs:** Flux's 100 universes (`partb_runs.tsv` J2 Flux rows plus `--miss-map $MAP`) at b1's new seeds. They
pair with b1's archived X₀⁽ˢ⁾ (§8).
- **Normally s₁, s₂ and s₃:** 300 runs in 7 jobs, at 35.7 node-h expected and 62.3 held (7 limits of 08:54:00).
- **Also s₄ and s₅, if the +2 extension ran:** 500 runs, at 59.5 expected and 102.0 held (12 limits of 08:30:00).
  That way Flux and the other bands share one set of seeds, and the jackknife is a plain delete-one over them.
- **This is the only departure from provision 1's "same three new seeds"** (accepted by the director, 2026-11-28,
  ruling 4). It applies only if the +2 extension ran. Grok's read flagged that a union jackknife, with Flux held fixed
  under two of the deletions, understates the SE.

**First, the reproduction check** (provision 3). One job (limit 00:31:00; 0.4 expected, 0.5 held) runs two unfolds at
s₁ with the then-deployed code:
- E_R at s₁, against b1's stored X₀⁽ˢ¹⁾ product;
- MaRES:0 at s₁, against b1's stored product.

Both must pass C-REPRO42's rule against their stored b1 products: per-cell maximum relative difference ≤ 1e-8, and ε
≤ 1e-9 for the change in b1's realization-s₁ M. A failure is a STOP before any Flux unfold.

**The estimator:**
- b_Flux⁽ˢ⁾ = Σ_i w_i X_{Flux,i}⁽ˢ⁾ / Σ_i w_i − X₀⁽ˢ⁾, with w the 100 constraint weights `w_flux` of
  `blocks_AR23.npz`, over the new seeds;
- Ŝ_Flux = (1/(K′(K′−1))) Σ_{s≠t} b_Flux⁽ˢ⁾ b_Flux⁽ᵗ⁾ᵀ, with K′ the same new seeds as Ŝ;
- **the combined estimate:** Ŝ_all = Ŝ + Ŝ_Flux. The labels after Flux are decided on it (§5), with the
  delete-one-seed jackknife taken over the same K′ seeds for the sum;
- realization 42's Flux term (CENTER2D's `band__Flux` with X₀ = `cov2d_Q_205.npz` `x`) enters only the secondary
  column and control C-REC42-FLUX.

**The pass rules** (each a STOP):
- the reproduction check above;
- C-FLUX: Σw = 211.01200325082078 and n_eff = 19.060534772246488, exactly, as CENTER2D's C-FLUX;
- C-REC42-FLUX: realization 42's Flux R3 rank-band means and R1 reproduce CENTER2D's `R5.per_band.Flux` within C-REC42's
  tolerance;
- C-ENV, C-MAP, C-SEED, and every product control of §9.

The b1 label stays printed beside the label after Flux.

## 8. The archive (provision 2)

**What is archived, after step 5 verifies:** every b1 product (258 `xsec.root`, about 62 KB each, about 16 MB
together), the three reproduction products, the node SHA256SUMS, and the step-1 fetch of realization 42 (16 files,
about 21 MB).

**Where, two copies, both off pscratch:**
1. **HPSS:** one bundle `c2dnoise-b1-<date>.tar` under `/home/j/josephrb/mnv-c2dnoise-b1-<date>/`, following RE-2
   part C's C14 procedure (RE2-PARTC-REPORT §10):
   - `put -c on`, then migrate;
   - `ls -V` at the tape level;
   - `hashverify -R`;
   - a recovery into a fresh directory with every member re-hashed;
   - the negative controls.
2. **The laptop:** `/Users/josephbailey/c2dnoise-data/b1/`, with the same SHA256SUMS.

**What is committed:**
- the SHA256SUMS, the bundle's sha256 and member list, and the recovery log;
- `c2dnoise.json` (readings, controls and labels). It is committed only after the director has seen it and ruled on its routing (§11).

**The per-seed 205-vectors are not committed** (director, 2026-11-28, ruling 5). They are X03-kind, COVFIX-relevant
numbers, and the repository is readable by every lane. The Flux extension pairs from the archived copies. This also
follows G2R's practice of committing data products by digest only.

**Retention:** both copies are kept until the Flux extension has run or Joseph has closed it. Removing either needs his
authorization.

## 9. Controls (each a STOP, recorded unrepaired)

| control | what it checks |
|---|---|
| C-PIN | every committed and fetched input by sha256 before it is read |
| C-DEPLOY | the deployed tree's copies of G2R's 19 bound files equal their bound sha256; porcelain clean |
| C-ARGV | each run's argv equals its seed-42 row's argv (plus `--miss-map $MAP` for universes) with only `--seed` changed; the run table has 86 rows per seed set with no duplicate label |
| C-SEED | the random_state sets {s, …, s + 3} of all realizations are pairwise disjoint (§2); and each product's own provenance records the `random_state` values its argv implies (read back, as part B's B10 confirmed seed + 3 for the refinement, RE2-DECLARATION-B.md:720) |
| C-ENV | each job's recorded thread exports equal `g2r_env.sh:42`'s, and its `srun -c` per kind equals G2R's (§2) |
| C-MAP | every universe job's preflight checks `$MAP` against `956531e3…`, as G2R's job does (`g2r_job.sbatch:27`, `--map-sha`) |
| C-REPRO42 | §4 step 3 |
| C-OUT | every run's sacct State COMPLETED, ExitCode 0:0; every product's node sha256 equals the fetched copy's |
| C-PROD | each product's `hXSec2D` exists, is finite, and is > 0 on all 205 `rep` cells |
| C-VEC | `h.ravel(C)[rep]` of `A_MaRES_0` and `A_2p2h_0` equals `data_g2r.npz`'s rows bit for bit (CENTER2D's C-X0 rule), and of E_R's `xsec.root` equals `cov2d_Q_205.npz` `x` (CENTER2D's C-X0) |
| C-SEEDTOOK | for each new seed, X₀⁽ˢ⁾ is not bitwise equal to X₀⁽⁴²⁾ or to another seed's |
| C-REC42 | realization 42's per-band R1 and R3 rank-band means reproduce CENTER2D's `R5.per_band` for all 42 bands, and their sum its totals less Flux. Each value must lie within 1e-10 × max(\|ref\|, 1e-12 × the largest band's value): relative for ordinary bands, absolute at roundoff. NormDISCC's readings are about 1e-20 |
| C-ALG | M̄ − Ŝ − N̂ = 0 to 1e-12 of ‖M̄‖; Ŝ and N̂ are symmetric; N̂ is positive semi-definite to −1e-12 of its largest eigenvalue |
| C-ADD | the per-band R1 and R3 values sum to the totals (linear) |
| C-FINITE | the record serializes with no non-finite number; otherwise it becomes a STOP record |

**Tests in the code PR:** every estimator on synthetic realizations with a known b̄ and a known noise covariance, where
Ŝ and N̂ recover them within their sampling error, and the jackknife SE is checked against the empirical scatter.

## 10. The fence, atime and purge

**The fenced families:** cov2d*, t2a*, rpd*, precharge_c, geanttw_, oofvc_, covfix_, ibuchi_, ptmc_, rdx_, center2d*,
and any family the director adds at the GO.
- **The new family `c2dnoise_`:** the director's GO has to reach every fenced lane before the first submission.
- **The rule:** at step 1 and at each submission, sacct (no `-s`; refuse unless the State is terminal; CENTER2D's
  `center2d_fence.py` rule) and squeue for those families. The fence refuses on any non-terminal row of a foreign
  family, and on any `c2dnoise_` row not in this campaign's own submission log.

**Atime.** The step-1 and step-5 reads are O_NOATIME. The unfold jobs are not declared O_NOATIME.
- G2R's envtest job, which ran an unfold, left `$UNI`'s atime at its run time (`g2r/prepare/README.md:30-31`).
- cov2d's condition B (atime-snapshot families) is therefore met by the fence: no job is submitted while a fenced
  atime-snapshot family is pending or running.
- cov2d's ack decides whether that is enough.

**Purge.** Step 1's stat records each input's atime. With an 8-week window, the last recorded atimes give the
following end dates. Step 1 re-measures each; none is assumed:
- realization 42's files: 2026-11-14 and 2026-11-16 (CENTER2D `fetch/MANIFEST.tsv`), so about 2027-01-09 and
  2027-01-11;
- `$UNI` and `$MAP`: 2026-11-13, so about 2027-01-08;
- the P5 per-playlist files: 2026-10-14, so about 2026-12-09. They are needed only to rebuild `$MAP`.

If `$MAP` is gone at step 1, that is a STOP, and a G2R-style prepare (≤ 1 node-h) comes back as a costed ask.

## 11. COVFIX independence and blinding

- **No input, reading, interim number or record of this study goes to tune-generator or to the COVFIX lane.**
  Results go to the director only, who routes anything COVFIX-relevant. That repeats CENTER2D §9 and cov2d's
  condition 3.
- **COVFIX's bound inputs are not touched:** K0 = Q_rep, the c08 seed block at estimator seed 42
  (COVFIX-DECLARATION.md:727), and N3's seed arm (:551).
- **These runs** read the real data and universe omnifiles, write only to their own namespace, and use disjoint
  seeds (§2).
- **What this measures:** the seed average and the seed covariance of the band offsets b at the data. The single-shift
  seed SD on part B's S4(ii) panel (S5_R `numbers.x03`; the README errata of `fd/center2d-v2-20261128/`) is the
  nearest existing figure. RE2-DECLARATION-B.md:462 calls J7's X03 "reported, not-added". That is why the result is COVFIX-relevant and why it is routed only through the director.

## 12. Price and cap (from the measured rates)

| item | unfolds | expected (node-h) | held at submission (node-h) |
|---|---:|---:|---:|
| step 3, reproduction job | 3 | 0.7 (one node, about 40 min) | 0.8 (limit 00:49:00) |
| step 4, b1, three seed sets | 258 | 32.2 | 6 × 09:16:00 = 55.6 |
| steps 1 and 5, reads; step 6, analysis | 0 | 0 | 0 |
| **b1 total** | **261** | **32.9** | **56.4** |
| +2 extension (§6), if GO'd | 172 | 21.5 | 37.1 |
| Flux extension (§7), if GO'd | 302 (502 after the +2) | 36.1 (59.9) | 62.8 (102.5) |

**The rates:**
- weight universe 0.1190: G2R's D_Ua–D_Ud elapsed, 21.06 node-h over 177 run steps (175 universes plus the 2 override-off reruns);
- lateral 0.1715 (part B J3);
- X₀ 0.084: part B J1's charge of 0.2528, split over its 3 runs.

**The cap:**
- b1's cap is 60 node-h, its own, above its 56.4 held. The gate counts every unfinished `c2dnoise_` attempt at its limit.
- The two extensions each carry their own cap at their GO.
- The m3246 balance was 242.9 node-h at 14:14Z on 2026-11-28. The director schedules against it after COVFIX P1 W1
  and PTMC.

## 13. For the director

**Read for this declaration** (at origin/main `6e5494f7`):
- CENTER2D's declaration, README and `run/center2d.json` (R1, R3, R5 `per_band`, R6, `noise_statement`);
- S5_R `s5.json` `numbers.x03`; RE2-PARTC-REPORT §10 and lines 597–611; RE2-DECLARATION-B.md:462 and :720;
- RE2-PARTB-REPORT §§1, 3, 5; `partb_runs.tsv`; `partb_readout/steps.psv`; `preflight/inputs.stat`, `dtn.log`,
  `quota_before.txt`; `re2_env.sh` and `re2b_env.sh` (inputs and digests);
- COV2D-G2R-DECLARATION §§3, 7; the G2R D_U* READMEs, the `prepare` README, the `envtest` README (atime lines),
  `readout/README.md`, `data_g2r.json` `floor`, `products.tsv.txt` rows, and `D_Ua/job_bound-*.sha256.txt`;
- `g2r_jobs.py` (constants and the run-table construction);
- `re2_driver.py` seed handling (lines 2275–2348);
- COVFIX-DECLARATION.md lines 422, 551, 594 and 727 only.

**The director's rulings (2026-11-28):**
1. decisions use K′ = 3, the new seeds only; seed 42 enters only the secondary K = 4 column (§1);
2. the b1 labels are APPRECIABLE, BELOW THE BAR, FLUX PENDING, and UNRESOLVED, with no NEGLIGIBLE or INTERMEDIATE
   before Flux is measured. Ŝ⁺ is a sensitivity column only (§5);
3. c = t_{0.975, K′−1} (§5);
4. Flux runs at all five new seeds if the +2 extension ran, the only departure from provision 1 (§7);
5. the archive is HPSS (C14) plus the local copy, with SHA256SUMS committed and no per-seed vectors committed (§8).
   `c2dnoise.json`'s routing is ruled after the director has seen it;
6. the Grok prompt and report are committed under `reads/grok-20261128/`.

**Still open before the code PR:** the seeds (§2).

**Changes after the independent read** (Grok, 2026-11-28; `reads/grok-20261128/`). Applied:
- the selection-conditional bias, by deciding on the new seeds only;
- Ŝ⁺ demoted to a sensitivity column, with no NEGLIGIBLE or INTERMEDIATE label before Flux;
- the t critical value;
- equal seeds for Flux;
- the thread, `$MAP` and `random_state` controls (C-ENV, C-MAP, C-SEED);
- limits from `limit_of`, and the cap raised to 60;
- the per-step rate over 177 steps;
- C-REC42's roundoff floor;
- UNRESOLVED without a point label;
- the results commit gated on the director;
- the X03 wording and three citation fixes.
