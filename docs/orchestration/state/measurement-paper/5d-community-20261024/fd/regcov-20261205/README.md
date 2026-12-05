# REGCOV: a field-standard covariance for two unions of fine cells (2026-12-05)

**Status: accepted by the director (12-05), v1.1.** Both read families are READY (`reads/r2/`). Joseph's item came
through the director, and the limitation-resolver lane built it. Local CPU, 0 node-h, plus one read-only fetch of 32
files.

## What it is

A field-standard covariance is built from statistical bootstrap replicas plus systematic universes, laterals,
normalization and seeds, as MINERvA uses them. It omits the inflation, response and run-period terms of the reported
covariance (which includes no bias term; see `regions-2/CAVEAT-NOTE.md`), and it has no coverage test. It is built for four unions of fine five-dimensional cells:
<!-- absence-ok: scoping of this item (the director's 12-05 order: no coverage check is scheduled), not a claim that a result does not exist -->
- (a) E_avail ∈ [0, 0.4) GeV × q3 ∈ [0.4, 1.2) GeV/c, with all W;
- (b) E_avail ≥ 1.5 GeV × W ≥ 1.8 GeV, with all q3;
- (a1) and (a2), which split (a) at q3 = 0.6.

The build uses S1's own functions (`nd-unfolding/s1_assemble.py`) on S1's fine vectors. It compares the regions with
MINERvA Tune v1 and NuWro (CH).

## The records

- **Design.** `DESIGN.md` (sha256 `45a9aa90…`), approved 12-05 with three choices: (b) as above, the fetch, and the
  two predictions.
- **The fetch.** `fetch/`: the list, the fence and the connector package. One launch under cov2d's
  `ACK-COV2D-REGCOV-20261205T104107Z` gave `RCF-EXIT rc=0 transcript=VALID verdict=PASS err-bytes=0`. The 32 files are
  committed in full at `fetch/run-1/out-rcf.ugPCte/files/`: the central, replicas b21–b50 and Tune v1's fine truth,
  pins 32/32.
- **v1.** `crep/` and `regions/`. Read r1 (`reads/r1/`) found the issues v1.1 closes.
- **v1.1.**
  - Code: `regcov.py` `aee4c9cd…`, `run-regcov.sh` `da419e43…`, 19 tests (`receipts/tests-regcov-2.log`).
  - `crep-2/`: C-REP passes. Every group, and C_e, reproduces S1's recorded relative σ to ≤ 4.9e-14, and the central
    reproduces DP's f to 4.4e-16.
  - `regions-2/`: the result. It is identical to v1's `regions/` on every regional number.
  - Read r2 (`reads/r2/`): READY from codex-school2 (gpt-6.2-sol) and agy (gemini-4-hydrogen-high).

## The result (`regions-2/regions.json`)

| region | f (cm²/nucleon) | field-standard σ | z vs Tune v1 | z vs NuWro (CH) |
|---|---|---|---|---|
| (a) | 5.562e-39 | 4.42% | +2.49 | +4.45 |
| (b) | 1.166e-38 | 4.43% | +3.67 | +3.23 |
| (a1) | 2.102e-39 | 4.45% | +1.96 | +3.77 |
| (a2) | 3.459e-39 | 4.81% | +2.59 | +4.45 |

- z = (f − g)/√(σ² + V_g), where V_g is the prediction's finite-simulation variance.
- Flux is about 66% of the variance in (a) and (b).
- The 4 × 4 has rank at most 3, since (a) = (a1) + (a2). This run's rank is 3, so at most three of the regions may
  enter an inversion.

**Wording limits (the director, binding):**
- the only claims allowed are that the data lie above the printed predictions (see the definitions section below),
  "a low-recoil discrepancy" for (a) and "a kinematic excess" for (b);
- never "multinucleon deficit" or "DIS";
- the field-standard caveat governs every z;
- the z values are not calibrated significances.

The note sentence goes through JE as R11 and binds to this file on main.

## Kinematic definitions of the predictions (the director's ruling, 12-05; presentation only, no rerun)

- **MINERvA Tune v1** (`fetch/run-1/out-rcf.ugPCte/files/mnvtune_v1_xsec5d.npz`, meta "analysis MC truth, w_truth") is
  in the analysis definitions, the same as the unfolded result.
- **NuWro 21.09 on hydrocarbon** (`phase1/mp3b/runA/out_r2/build_k1/nuwro_CH_xsec5d_full.npz`) is built as
  (12/13) C12 + (1/13) H per fine cell (`phase1/mp3b/REPORT.md:1, :13, :27-28`). It is in the generator's own kinematic
  definitions:
  - W uses the converter's fixed nucleon mass M_n = 0.939565, not the struck-nucleon mass (its `meta_json.definitions.W`);
  - θ_μ comes from atan2(pT, p∥), with no beam-direction offset.
- **Presentation (the director):**
  - Region (a) prints z against Tune v1 and against NuWro, labelled exactly "NuWro 21.09 on hydrocarbon, in the
    generator's own kinematic definitions". (a) has no W cut, and the angle difference is small on the GENCMP evidence
    (≤ 0.07σ per sixteen cell).
  - Region (b) prints z against Tune v1 ONLY. Its W ≥ 1.8 boundary sits on the definition that differs, and the shift
    there is unquantified.
  - The record keeps every value; `regions.regions.b.z_nuwro_ch` is not printed.
- The design did not state the predictions' definitions, and reads r1 and r2 did not flag it. JE's R11 question found it.

## Follow-up list (codex-school2, read r2; the director, 12-05: not a v1.2)

These are fail-visible or path-stability issues. None affects the committed records, which were made on a fixed path in
a stable worktree, with both predictions passing.
1. `psd_check` could accept a small negative diagonal that then gives NaN in `sqrt`. Check the diagonal ≥ 0 before σ.
2. The rank note should read "rank at most 3".
3. `prediction()`: the shape field is `int()`-truncated (14.9 would pass as 14). Missing `edges_*` or `shape` keys raise
   `KeyError` rather than `Stop`.
4. `check_crep` runs git before the sha check, so an out-of-repo path gives `ValueError` rather than `Stop`. It also
   hashes and parses in separate reads. Read once, then hash and parse the same bytes.
5. `run-regcov.sh`: a failed `date` inside the rc.txt `echo` is not propagated.
6. There is no dedicated wrong-schema test and no launcher packaging-failure test.
7. `regcov.py`'s caveat string (and so `regions.caveat` in `crep-2`/`regions-2`) says "without the inflation, bias, …
   terms", which wrongly implies a bias term in the reported covariance. The correct reading is in
   `regions-2/CAVEAT-NOTE.md` (the director, 12-05). Fix the string at the next code change; the records are not
   regenerated for it.
