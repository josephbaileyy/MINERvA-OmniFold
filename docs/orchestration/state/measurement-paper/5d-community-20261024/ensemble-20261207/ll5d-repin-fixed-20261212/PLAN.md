# LL5D re-pin to the KNOWN_ISSUES 113 fixed producer: plan (DRAFT, pins untouched)

The director's rulings (2026-12-12):
- LL5D production numerics run on the fixed producer M' (the KI-113 fix, ibu-chi; not yet written).
- The re-smoke 4 PASS stands as infrastructure validation.
- 5,201 affected tasks become REFERENCE-FREE at M'.
- 361 unaffected tasks stay C-BIND at M', with an added C-BIND test on one central and one block.
- Each affected role gets a reference-based C-SAMECODE validation on 135 at M', with the tolerance stated before the
  run.

Provisional milestones, counted from the fix's merge:
- re-pin PR:head 2026-12-12T22:00Z;
- re-smoke 5 verdict 2026-12-13T02:00Z;
- production submit 2026-12-13T04:00Z.

## Which roles the defect reaches (by code, at LL5D's producer a08982da)

The defect (KNOWN_ISSUES 113): `s5n_pseudo.bootstrap_replica` (:207-219) multiplies `w_truth` by Poisson(1) per MC
row and leaves `denom_nd` as it is. `s5c_unfold.unfold` (:138-143) then forms comp = ofin / denom_nd from the
resampled `w_truth`.

| role (`ll5d_b.run_item`) | path | affected |
|---|---|---|
| toy | `fd_1b_mc.toy_experiment` (:332-338) → `fd_1b_toys.mc_template_streams` (:302-307) → `bootstrap_replica`; unfold `mc._unfold` → `s5n_pseudo.unfold_negweight` → `s5c_unfold.unfold` (`s5n_pseudo.py:330`) | YES |
| stat | `fd_1b_mc.stat_experiment` (:340-349) → `bootstrap_replica`; unfold `_unfold_one64` → `s5p_numerics.unfold_one` → `s5c_unfold.unfold` (`s5p_numerics.py:115`) | YES |
| control `setA_b1` | `stat_experiment(…, None, None, 1)` (`ll5d_b.py:226-227`) | YES |
| central, seed | `mean_experiment`: no stream on `w_truth` | no |
| clipmean | `clipmean_experiment` (`ll5d_b.py:197-211`) = `mean_experiment` plus clipped mass as observed events | no |
| block | `mean_experiment` + `with_mc`: the universe's own `denom_nd` with its own `w_truth` (`fd_1b_mc.py:152-162`) | no |
| controls MaRES_0, Flux_0, GEANT_Pion_0 | `build_data` | no |

Production (`ll5d-package/tables/` at main): 5,562 tasks.
- Affected (5,201): toy 1,200 + stat 100 (`rerun-tasks.tsv`) + stat 3,900 (`stat-new-tasks.tsv`) + control
  `setA_b1` 1.
- Unaffected (361): block 350, central 2, seed 2, clipmean 4, controls 3.

## The fix's form (ibu-chi, 2026-12-12; to be re-checked in the fix's diff at its PR:head)

ONLY the completeness changes. comp_new is the central's c: ofin from the UN-resampled `w_truth`, over the same
un-resampled `denom_nd`. The Poisson streams, and `w_truth`/`w_reco`/`tmpl_w` as given to `omnifold_loop`, are
untouched, so `wpush` and the numerator unf (`s5c_unfold.py:138`) are unchanged. With no replica key the code path
is unchanged, so central, seed, block and clipmean must be bit-identical at M'. That is a required gate of the fix.

## The validation per affected role (C-SAMECODE's reference, D:81-84, D:144, D:650)

D:144: with an estimator fix, C-SAMECODE's reference is the fix's own validation package. The stat role cannot share
set A's 135 validation. Its writer is `ll5d_b` → `stat_experiment` (jittered + `fd_1b_toys.build_full` at T +
`bootstrap_replica`); set A's is `s5p_numerics --construction data --pairs=b:100+b`. Only `bootstrap_replica`,
`s5c_unfold` and what lies below them are shared, and D:650 asks for one validation per class AND role.

Three validation members, each with a v1 reference, run on 135 at M' as re-smoke 5 members. The C-BIND central_T
and clipmean run beside them.

| role | member | v1 reference | xsec_flat dtype |
|---|---|---|---|
| toy | `ll5d_ar23_toy_all_4761060` | LL5D toys (HPSS `toys.tar`) | float64, measured 2026-12-12 (np.load of the local copy, sha256 prefix a6c926f9; 65,856 cells) |
| stat | `ll5d_ar23_stat_1` | LL5D null roles / extras (HPSS) | float64 by code (`np.asarray(xs, float)`, `ll5d_b.py:259`); printed in-job before the check |
| control | `ll5d_data_control_setA_b1` | LL5D extras (HPSS) | float64 by code (`ll5d_b.py:231`); printed in-job before the check |

**The identity** (`identity_check.py`): per fine cell, xs_new == xs_ref · c_b / c. Since
xs = unf · 1e4 / (comp · flux · N · POT · vol) (`xsec_nd.py:79-83`), both sides equal unf · 1e4 / (c · flux · N ·
POT · vol). c and c_b are recomputed on CPU from the member's own experiment and b, with ibu-chi's
`rebuild_lib.Input.ratio` bound by commit once #2108 merges.

**The tolerance**, stated before the run and ACCEPTED by the director:
- (a) c_b > 0: |xs_new − xs_ref·c_b/c| ≤ rtol·|xs_new|, with rtol from the fix PR's table by dtype (float64: 1e-12).
  A dtype outside the table refuses.
- (b) c_b = 0 < c: xs_new = xs_ref = 0 exactly.
- (c) c = 0: the same, exactly.
- (d) Each class's cell count and max_rel over (a) are reported.

Then C-REPEAT runs on another node. The identity proves the GPU training reproduced bit for bit, and that the only
change is the fix's completeness. It is also the fix's own C-SAMECODE reference check: one shared test (the
director).

`identity_check.py` has 7 tests, and its 11 in-memory mutants are all killed (`mutants-identity-run1.txt`; also under
PYTHONHASHSEED 1, 2 and 3).

## OPEN for the wrapper owner (blocks re-smoke 5)

The validation members fit neither of `ens_ll5d_b`'s two run modes.
- **Reproduction:** the code guard requires the member's code to equal the reference's. At M' the fix's files differ
  from the v1 reference's code by design, so it refuses.
- **Reference-free:** C-SAMECODE needs a passing validation DONE, and these members ARE that validation. Circular.

A third mode is needed, "fix validation":
- compare against the v1 reference through `identity_check.check` instead of `rerun-check`;
- the code guard allows a delta ONLY in the fix's declared files (`s5n_pseudo.py`, `s5c_unfold.py`, `s5e_trace.py`,
  whatever the fix PR declares), with every other code sha equal to the reference's;
- its DONE record is the C-SAMECODE reference that the reference-free members cite (`--validation`).

`ens_ll5d_b` takes the shared reference-free options (`ens_capture.RUN_USAGE`, `RunMode`), but no LL5D member has run
reference-free yet. The refree leg drove `ensemble_data`.

## The re-pin, once the fix merges at M'

1. `ll5d-launch-20261209/ll5d_login.sh`: `PRODUCER=M'`. Regenerate the launch tables at M'
   (`make_launch_tables.py --producer M'`).
2. The member sets:
   - `rerun` becomes 361 C-BIND (`rerun-check`, unchanged), and a C-BIND test on one central and one block at M' is
     added;
   - the 1,300 affected reruns plus `setA_b1` and the 3,900 new stat ids become set `refree`, citing their role's
     validation DONE;
   - the three validation members become set `validation` (the mode above).
3. Re-fill every ACTIVE login package's pins (`check_login_pins --rev`). The pilot part's `PRODUCER` moves too.
4. Tests, mutants, one read, hosted CI, PR:head. Then re-smoke 5 at M' (a GO and a cov2d window), then production.

## The fix-validation mode: tier3-design's design (owner per the director; LR co-signs; PR:head 20:00Z; DRAFT)

- **Where.** A NEW subdirectory, `nd-unfolding/ensemble/fixval/`, with entrypoint `ens_ll5d_fix.py`.
  `ens_capture.py`, `ens_ll5d_b.py`, `ensemble_data.py` and `ensemble_common.py` stay byte-identical. Six ACTIVE logins
  pin `nd-unfolding/ensemble/*.py` with a non-recursive glob, so they need no re-pin. This re-pin adds `fixval/*.py` to
  ll5d-launch's SUMS explicitly.
- **Validation members:** `ens_ll5d_fix.py run --fix-validation --definition 135 --producer-repo M' --code-reference
  <refs>/…/<member>.npz --fix-files F --expect-fix-files-sha256 H -- unfold <writer argv>`.
  - F (`ensemble-fix-files/1`) is filled from the fix PR, never typed.
  - The code guard accepts a delta only in F's files, each at its declared sha.
- **The check,** in rerun-check's slot (in-job, on the compute node): `ens_ll5d_fix.py fixval-check …` writes
  `ensemble-fixval/1`, whose rows carry identity_check's record.
- **c and c_b.** Computed with the producer's own functions at M':
  - stat/control: `s5p_numerics.jittered(inputs, bkg, 100 + b)`. c and c_b are binned on these jittered
    coordinates, the ones the unfold itself binned, so a row the float32 cast moves across an edge is binned where the
    unfold binned it. The record keeps `cells_moved_by_jitter`, with no refusal. A refusal was proposed while c came
    from the raw npz, and was withdrawn once c was computed on the jittered coordinates (tier3, accepted by
    ens-build). c from the wrong role's MC fails the identity (`test_the_wrong_mc_for_a_role_fails`).
  - toy: the nominal inputs.
  - c_b: pm from `bootstrap_replica` on a stub, at stream b + 10,000,000.
- **Runtime power check.** `identity_check.check(xs_ref, xs_ref, c_b, c)` must FAIL on ≥ 50% of class (a), and the
  record keeps n_a and the median |c_b/c − 1|. Otherwise c_b/c is trivial and a fix that never applied could pass:
  with c_b == c and xs_new == xs_ref, the identity holds trivially.
- **Reference-free members:** `ens_ll5d_fix.py run --reference-free … --validation <fix DONE> --validation-rerun
  <fixval JSON>`. `ens_ll5d_b.py`'s own reference-free path refuses that pair, as it should.
- **`identity_check.py`** moves to `fixval/ens_identity.py`, byte-for-byte with its tests and mutants. This
  directory's copy is dropped in the re-pin PR, so one version remains.

## The member-set split (built now; independent of M')

`member-sets.tsv` is built by `split_sets.py --rev <main>` from the committed `ll5d-package` task tables. It gives
every one of the 5,562 tasks exactly one set:

| set | count | roles |
|---|---|---|
| `validation` | 3 | toy `ll5d_ar23_toy_all_4761060`, stat `ll5d_ar23_stat_1`, control `ll5d_data_control_setA_b1` (all reruns with a v1 reference) |
| `refree` | 5,198 | stat 3,999 (99 reruns + 3,900 new), toy 1,199 |
| `cbind` | 361 | block 350, central 2, seed 2, clipmean 4, controls MaRES_0 / Flux_0 / GEANT_Pion_0 |

The 5,198 reference-free tasks plus the 3 validation members are the 5,201 affected tasks.

Checks:
- 10 tests (`test_split_sets.py`).
- 9 in-memory mutants, all killed (`mutants-split-run1.txt`). In the first run two survived: their tests' edits were
  refused earlier by the length check. Those tests now keep the table length.

At M', the launch-table generator reads this file in place of its single `rerun`/`new` split.

## The restructured fix: a runtime swap (ibu-chi; the director's ruling b2)

`s5e_trace.py`, `s5p_numerics.py`, `xsec_nd.py`, `s5p_stage1_inspect.py`, `ensemble_data.py` and
`ensemble_common.py` stay byte-identical. ensemble_data's make-table hash-pins the first, third and fourth of these
(`ensemble_data.py:546`, `:1297-1299`).

How the fix works:
- The completeness key is re-attached after `s5e_trace.unf_inputs` by `with s5c_unfold.completeness_forwarding():`.
- A detector makes `s5c_unfold.unfold` refuse a registered replica `w_truth` that arrives without the key.

For LL5D:
- `ens_ll5d_b` runs `ll5d_b.main` in-process (`ens_ll5d_b.py:5`). The swap therefore wraps that call in tier3's
  `fixval/ens_ll5d_fix.py`, for both the validation and the reference-free runs.
- Without the swap, stat (`ll5d_b.py:257-258`) and control `setA_b1` (`:227`) refuse at M'.
- The 361 C-BIND members run plain `ens_ll5d_b` without the swap. Re-smoke 5 tests this on central_T and clipmean.
- CLOSED (ibu-chi, then checked against the code at a08982da):
  - Off replicas, the swap is a no-op. It adds the key only if the experiment carries it. The detector fires only on
    an array registered by `mark_replica`, which `bootstrap_replica`, `s5c_pseudo.run_bootstrap` and
    `fd_xcov.replica_external` write.
  - The toy needs no swap. `unfold_negweight` builds its own `unf_in` and forwards the key itself.
  - No C-BIND member makes a registered replica:
    - central, seed and block: `fd_1b_mc.mean_experiment` :325-330 → `build_full(expectation=True)`.
    - clipmean: built on `mean_experiment`.
    - The other three controls: `ll5d_b.py:230` compose → `build_data`.
    - The only replica makers on LL5D's path are `stat_experiment` :349 and `mc_template_streams` (called at
      `fd_1b_toys.py:345`). Both belong to validation or reference-free rows, which run with the swap.
    - `member-sets.tsv` has 0 C-BIND rows with role stat or item `setA_b1`.

## Relocation receipt (the director's ruling, 2026-12-12)

LL5D's in-job fixval rows always carry the old→new pins pair. Under ens_capture's "caller's word" rule, which
`fix_samecode_guard` keeps, that pair cannot be cited on the CLI verdict alone.

The director ruled in principle:
- A relocation RECEIPT is bound by sha256 and re-hashed by the guard; LR co-signs.
- tier3 builds it in the B-mode PR or a follow-up, by 2026-12-12T21:00Z.
- This re-pin binds it.

The ll5d-pilot-part package went FROZEN in #2115, before the fix merges. The re-pin re-activates it, or a successor,
at M'.
