# V_Z at E_avail 139 for v2.1: estimator declaration (route R) — DRAFT

Owner eav139. Drafted 2026-12-21, before any v2.1 V_Z number exists.

**Status:** draft for tier3-design's second read. It runs nothing and asks for no GO. No real member has been read by
the rollup.

**What it carries out:** `docs/orchestration/DECISION-20261220-director-vz139-route-and-fig8-cresp.md` §1, conditions
1–4: route R, a new estimator, declared before the rollup runs.

**Open for the second read:** three choices, Q1–Q3 in §6. Each has a recommendation, and the draft is written to it.

## Aliases

| alias | path |
|---|---|
| RULING | `docs/orchestration/DECISION-20261220-director-vz139-route-and-fig8-cresp.md` |
| PRICE | `docs/orchestration/state/v2-20261130/eavail139/vz139-pricing-20261213/VZ139-PRICING.md` |
| ENS | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/` |
| FWA | `docs/orchestration/state/fluxwgt-audit-20261202/codex-school-report.txt` |
| ROLLUP | `nd-unfolding/vz139_rollup.py`, tests `nd-unfolding/tests/test_vz139_rollup.py` |

## 1. What is declared

The v2.1 V_Z keeps the 135 assembly's form (`nd-unfolding/z_assembly.py`, `assemble`):

    V_Z = D_g (sum of V) D_g + sum of R + sum of A + C_stat + C_ml

- V is the 13 vertical bands, R the residual bands, A the 5 lateral bands.
- D_g is the diagonal inflation from the joint throws.
- The donors change: v2's 139 classes fill the roles, with v2's own band recipe
  (`nd-unfolding/s1_assemble.py`, `nd-unfolding/build_cresp.py`) kept on the full reported support.

It is a **new estimator**. A comparison with the 135 V_Z is a cross-check and is never called a reproduction.

It is not v2's total covariance either. As in the 135 V_Z, C_model,5D and the run-period block C_PL,5D have no role.

## 2. Role map

| role `z_build` reads | 135 donor | v2.1 donor at 139 | same quantity? |
|---|---|---|---|
| central (`hXSecND_flat`) | the 135 fine-grid central | class central (1) | same role, v2's estimator |
| support CS, vertical | background-aware universe sweep, 13 bands | class universes (175) | same bank family, background refit per universe; **Flux differs** (§3) |
| support CS, residual | the same sweep, 27 bands | class universes, the normalization formula, class C_resp | **the set changes** (§3) |
| active S | 5 lateral bands | class laterals (10 = 5 × 2 endpoints) | same role; `Muon_Energy_MINOS` gets the X01 rescale |
| stat | 100 bootstrap replicas | class stat, set A (50) | same form (mean-centred, N−1); refit per replica, with input jitter |
| ml | 24 random 80% training splits | class seeds (80) with set A's b1–b20 | **a different quantity** (§4, Q1) |
| parent G | a stamp in the receipt | the 139 inputs' lineage | no numbers are read from G |
| throw, null | the September joint throws | **not filled by any v2 class**: a 139 precursor (§5) | open, PRICE [S1] |

`z_build.py` records G as `parent_candidate` with its lineage unverified. It is not a donor of numbers, so v2.1 only has
to name the 139 inputs there.

**Route F:** no role needs it under the recommendations below. The ruling's candidate, CS, does not need it: v2's
universes run on `bank_sweep_5d_bkgaware` and refit the signed background sample in every universe.

## 3. The bands

**Vertical, 13.** All 13 names of `adopt_unified_5d.VERT_BANDS` are in v2's roster.
- Each is mean-centred with divisor N, the 135 rule (`analyze_universes_5d.py`).
- **Flux is the exception.** v2 weights the 100 universes by the ν-e + IMD constraint (C04, KI 95). The 135 V_Z did
  not (FWA, "September fine-grid purity build", items 2–3). v2.1 uses the weights.

**Residual, 30.** The 135 contract pins 27 names (`z_contract.RESIDUAL_BANDS`). v2.1 changes that set in two ways:
- **`Rvp1pi` is removed.** Its weights are byte-identical to `Rvn1pi`'s (KI 92), so the 135 set counted one shift twice.
  v2 does not run it. This is a repair, not a gap.
- **Four response bands are added:** `Resp_proton`, `Resp_meson`, `Resp_em`, `Resp_other`. This is RULING §1
  condition 3. Each is the half-span outer product of its ±1σ members, as in `build_cresp.py`. Cross-talk is written
  beside the donors and is not summed. The `zero` member is admitted but enters no block.

`__Normalization_flat` stays, by its formula: the outer product of 0.014 × central. No members are needed.

**Lateral, 5.** The two-endpoint mean-centred form. The MINOS band is rescaled per p_T bin before centring (X01, KI 96).
The code refuses if the X01 factors were made for a different flux than the 139 inputs'.

**Counts:** 13 + 30 + 5 = 48 bands, against 45 at 135. `z_contract` pins 45, 27 and the names, so it refuses these files
today, and a test asserts that. The contract change is a separate PR after the second read. It must leave the 135
contract as it is.

## 4. stat and ml

- **stat:** the N−1 covariance of the 50 set-A replicas.
- **ml:** v2's estimator-seed main effect. That is the N−1 covariance over seeds 42, 45, 48, 51 and 54 of the mean of
  replicas b1–b20. Seed 42's replicas are set A's own b1–b20.

**These two `ml` quantities are not the same.** The 135 block refits on 24 random 80% subsets of the training sample.
Its producer says why (`nd-unfolding/seedscan_split.py`): at those settings the result is nearly deterministic in the
seed alone, so changing only the seed does not expose the training variance. The seeds class changes only the seed. It
may therefore be smaller than the 135 block for a reason that is not an improvement. Only 5 seeds enter, so its rank is
at most 4.

## 5. Throw and null: conditions on the 139 precursor

No v2 class fills these roles, and the 139 bank dump is still PRICE [S1]. The precursor must meet three conditions
before a V_Z is assembled:

1. **One flux law.** The 135 throws draw the flux universe uniformly, and their Flux block is unweighted
   (`unified_throw_cov.py`, `rng.integers(n_flux)`; FWA item 2). With the §3 bands, g would come from one flux law and
   multiply bands made with another. See Q2.
2. **One background treatment, or a stated difference.** The throw kernel passes the bank's fixed `measured_weights` to
   every throw (`unified_throw_cov_5d.py`). v2's members refit the background each time. The [S1] package must say which
   measured weights its bank holds and compare the kernel's classifier settings with configuration R's. This draft has
   not checked either.
3. **One support.** `z_build` requires the null's mask to equal `central > 0`. If the two differ, the build stops. The
   support is not trimmed to make them agree.

## 6. Choices for the second read

| # | question | recommendation | alternative |
|---|---|---|---|
| Q1 | What fills `ml`? | The seeds class, labelled "estimator-seed effect", never "ML-split". It is v2's own recipe, and v2 ships no ML-split block. The size difference from the 135 block is reported in the cross-check. | Route F for this role only: a 24-member split scan at 139. 24 × 0.0323 = 0.78 GPU node-h (EST, PRICE's pilot-c basis). A split option would first have to be written for configuration R. |
| Q2 | Which flux law do the throws use? | The constraint weights in both places: draw the universe with probability proportional to its weight, and weight the Flux block. This is a code change with tests in the [S1] package. | Keep the uniform draw and state the mismatch as a known limitation. |
| Q3 | Where does C_resp enter? | As four uninflated residual bands. The throws do not vary the response, so g carries no information about it. | A sixth named term in `assemble`. The number is the same, but shared 135 code changes. |

If Q1 is answered with the split scan, §2, §4 and ROLLUP change, and this declaration is re-read.

## 7. The code, and what stops it running early

ROLLUP writes `central`, `support`, `active`, `stat`, `ml` and `beside` as npz files, plus `rollup.json` with every
digest. `z_build.py` reads npz donors directly.

- **The roster:** one TSV row per member, 327 in all, with the product's sha256 and its two input digests. The sets must
  equal §2's exactly. Each member's estimator settings, seed, replica and universe name are read from its own metadata.
- **The gate:** a run is real if it binds the 139 inputs (`of_inputs_5d_v2.npz`) anywhere, whatever the caller says. A
  real run refuses without a record of tier3-design's ACCEPT that names this file's sha256. Changing this file therefore
  voids the ACCEPT.
- **The tests** use synthetic members only. They recompute every block by a separate formula, read the files back
  through `z_build`'s own reader, and exercise each refusal.

## 8. Before the rollup runs on real members

1. tier3-design's ACCEPT of this file.
2. A committed class verdict for every class in the roster. As of 2026-12-21:

| class | state on `main` |
|---|---|
| universes139, laterals139, seeds139 | production verdict PASS (`ENS/arrays-a-run-20261211/`); class admission not yet run |
| setA139, cresp139 | no production verdict |
| central | the 139 product exists (ENS `ENSEMBLE-DECLARATION.md`, "139.57 MeV references"). Ruled on 2026-12-22 (CENTRAL139-1222): the refree-leg member r1, once a record PR confirms its inputs, code and shas |
<!-- absence-ok: a dated status of the run-record directory ENS/arrays-a-run-20261211, listed at origin/main 840791ed -->

3. The contract PR of §3.
4. A cost for [S2]. At the 135 support (10,694 rows) one matrix is 0.91 GB, so the donor files come to about 52 GB. The
   139 row count and the run time are measured in [S2]'s first step, before its GO form.
5. A cov2d window and the director's GO.

**If the fix study adopts a fix,** the 139 classes are rerun. The roster then comes from the rerun. ROLLUP refuses
members whose estimator settings differ from configuration R's, so a changed estimator needs a changed declaration.

## 9. What the cross-check will report

These are fixed now, before any number is seen. All are on the bins both supports share, with the counts of unshared
bins stated:
- the median and the 5–95% range of σ(v2.1) / σ(135), in total and for each of V, R, A, stat and ml;
- the same with Flux unweighted, with `Rvp1pi`'s double count restored, and without the response bands, so each declared
  change is separated;
- the distribution of g.

None of these is a gate, and none can change the declaration.
