# 2a admission at 139.57 MeV (S1 pilot): G3 products + G4 matched CV, evaluated locally

**Status:** RUN 2026-12-08 at code head `d1ffc8674f5e365b371c1c58bbec8ee4c17d4ea3`: **ALL PASS** (16 lines, rc 0; `receipts/run-20261208/`). G3 passes 7/7 universes and G4 passes bitwise. These are the gates the director's 2026-12-08 (c) ruling names for 2a's admission while G2 is deferred; recording the admission, and any 2b decision, is the director's.
**Owner:** the eav139 lane. **Governing rulings:** the director, 2026-12-08 (c) and (d), below.

## 1. What is decided

- **G2 is DEFERRED** (the director, 2026-12-08 (c)): it stays as defined (central == data_R == P5 bitwise) and is
  evaluated only once 139.57 data_R and P5 references exist. It is not redefined here. **Until then, 2a's admission
  rests on G4 plus the products gate (G3).** RE-1 having no 139.57 route is the director's separate scoping item.
- **G4 package approved** (2026-12-08 (d)), described then as a NERSC read needing a cov2d fence and a GO. It
  needs neither: every input is in the U-A fetch on the laptop (§2), so no NERSC contact is made.
- **A correction to the eav139 lane's 2026-12-08 notes:** the G4 package does NOT run the unchanged
  `s1_controls.py cv`. Its `check_meta` pins the 135 inputs (`of_inputs_5d.npz` 07fccc1a, `bkg_dump.npz`
  2addac8f). At 139.57 every `check_meta` call therefore fails with "input digests": the unchanged products gate
  fails each universe, and the unchanged cv gate stops at the CV control's meta before it reaches O5. This gate calls
  the same functions with the 139.57 pins (§3).

## 2. Inputs

All from U-A (job 62732369), fetched 2026-12-06 by the connect committed at 827d2f1d. The products are not
committed. Their rows are in `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt` (sha256, bytes, path).

| role | fetch path | lane / step |
|---|---|---|
| G4 CV control | `out/lane6/out/s1_pilot_0/S1_CV.npz` | 6 / s1_pilot_0 |
| G4 central (2c′'s O5) | `out/lane4/out/o5/data_b-_j-.npz` | 4 / o5 |
| G3 universes (the 135 pilot's lines 1–7) | `out/lane6/out/s1_pilot_{1,2,3}/S1_{Flux_0,Flux_99,2p2h_0}.npz`, `out/lane7/out/s1_pilot_{4..7}/S1_{MaCCQE_1,FrAbs_pi_0,MinosEfficiency_0,GEANT_Neutron_1}.npz` | 6 and 7 |
| backgrounds | `out/lane{4,6,7}/out/bkg/bkg_dump.npz` | 4, 6, 7 |

The fetch lives at `~/eavail139-draft/u1a/connects/fetch-20261206/` (ibu-chi's, read-only). The run reads a copy
of the 12 files, each re-hashed against the manifest before it is opened.

## 3. The gate: `eavail139_2a_gates.py --fetch <dir holding ./out>`

It is `s1_controls.py`'s `products` and `cv`, through the same `s1_assemble` functions, with four substitutions:

1. **Input pins:** each product must name A1 (`of_inputs_5d_v2.npz`, read from binding 1's run2 manifest) and its
   own lane's U-A background re-dump (sha from the fetch manifest). The 135 pins are restored after each call.
2. **Backgrounds:** U-A re-dumped the background once per lane, and the shas differ because the meta records
   `seconds`. Lanes 4, 6 and 7 must have bitwise-equal `bkg_reco`/`bkg_w`/`bkg_nd` with equal dtypes, metas equal
   apart from `seconds`, and `npz_sha256` = A1. This is what makes "the CV control's background" (lane 6) and
   "central's background" (lane 4) the same input.
3. **Weight files:** each universe's `bank_weight_sha256` must equal its lane config's verify step for that file
   (binding 1 run2's `bank_v2` / `bank_detector_v2`). That sha must also be the one the lane measured
   (`steps.json`: sha256 == expect).
4. **Central:** at 135 G2 pinned central's sha. Here O5 is pinned by the fetch manifest, and its meta must pass
   `check_meta` as a seed-42, config-R, 5-iteration data unfold of A1 with lane 4's background.

Unchanged from s1: `check_universe` (estimator, refinement, weight-file keys, the Flux universe's own flux, 2801
sentinel rows), `gate_finite` (65,856 finite, non-negative entries), and G4's `np.array_equal` on `xsec_flat`.

**Stricter than s1** (added after read r1, `reads/r1/DISPOSITIONS.txt`):

- Each of the 12 products is opened only after its sha matches the fetch manifest. A missing, symlinked or
  mismatched product REFUSES the whole run, where s1 reported a missing universe and continued.
- Each universe's meta must name the universe its path names. Every weight digest it records must be a sha256 with
  a reference: `check_universe` compares a missing reference as `None`.
- The CV control must be the flagged CV universe (`universe` = CV, `universe_info.cv_control` true).
- Both G4 arrays must be stored as float64 (65,856,) with identical bytes. The background arrays are compared by
  dtype, shape and bytes, so +0.0 and −0.0 differ.
- A malformed record or product REFUSES with its reason instead of exiting on a traceback.

Output is PASS/FAIL/REFUSED lines, never a value (the H2 rule). Earlier PASS lines may precede a final STOP. The
admission result is the last line plus the exit status: 0 only after `ALL PASS`. **Assumptions:** one serial run
(`pins()` is not re-entrant) on read-only local copies that nothing rewrites between the sha check and the load.

**MEASURES:** the two gates on the fetched pilot products. **CANNOT AUTHORIZE:** 2b, G2, or any claim.

## 4. Review evidence

- `test_eavail139_2a_gates.py`: 29 tests. Five read the committed records: pins, A1, manifest rows, the pilot table
  vs `tasks-pilot.tsv` and the lane configs' rerun steps, and the weight maps. Twenty-four build a synthetic world and
  check that each failure is refused. Receipt: `receipts/test_run.txt`.
- `mutants_2a_gates.py`: 30 mutants in a temporary copy, baseline first. A kill is a named test failing; a
  loader error counts as BROKEN, not killed. Receipt: `receipts/mutants.txt`.
- One second-family read (codex-school, gpt-6.2-sol): `reads/r1/`, REVISE with 0 BLOCKERs, 3 MAJOR and 3 MINOR,
  all fixed or stated (`reads/r1/DISPOSITIONS.txt`).

## 5. Run

```
python3 -B docs/orchestration/state/v2-20261130/eavail139/admission-2a/eavail139_2a_gates.py --fetch <copy>
```
run at the committed head, with stdout, rc, the head sha and the UTC time written to `receipts/run-<date>/`.
