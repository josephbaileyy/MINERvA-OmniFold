# A3R16 AMENDMENT 1: R4 read against A3's prespecified rounding tolerances (DRAFT, 2026-11-28)

**By** ibu-chi, at the director's request, for Joseph's decision (H07). **It takes effect only if** Joseph says yes,
this file is committed, and the director's binding addendum names its sha, all **before** A3R16's analysis runs. If
any of the three comes after the analysis has printed R4, this amendment is void, and R4 stays descriptive as bound.

**What it changes:** one rule is added over a reading A3R16 already computes. No code byte changes. Every sha bound in
A3R16-BINDING-1.md (M = 76c8e371b3362e6fadd56307b9342c3dadff3d4f) stays as bound: the declaration, the wrapper, the
remote helper, the verifier, the analysis, its tests, mutants and power script, and the pseudo-data reader. The
controls (C-PIN, C-INPUT, C-A3, C-CENTRAL, C-FINITE), the run, the fetch and the readings R1–R4 are unchanged.
<!-- absence-ok: scoping statement of what this amendment changes or covers, not a claim that a result or study does not exist -->

## 1. The rule

**V1 (the rounding-tolerance test on R00–R15).** From the analysis record's `R4_over_sigma_data` (A3R16-DECLARATION
§3, R4: per cell, d_c = max over the two jitters of |Δ_jc| / σ_data,c, with σ_data,c the SD (ddof 1) over the 100 data
bootstraps of (M16 · f_boot)_c):

- **PASS** iff `median ≤ 0.3` **and** `max ≤ 1.0`;
- **FAIL** otherwise.
- The bars are s5e contract amendment 3's `criteria.rounding_median_max_sigma` (0.3) and
  `criteria.rounding_max_sigma` (1.0), in `docs/orchestration/state/s5e/contract-amendment-3-candidate-R-and-assessment.json`,
  the same tolerances the note's 153-functional A3 test used. They are compared with the record's float values,
  unrounded.
- V1 is computed only if every A3R16 control passes. If the analysis refuses, there is no V1.
<!-- absence-ok: scoping statement of what this amendment changes or covers, not a claim that a result or study does not exist -->

**How V1 is written.** A3R16's code is unchanged, so V1 is computed after the run from the committed record by this
command, and its one output line goes into the receipt beside the record:

```
python3 -I -c 'import json,sys; r=json.load(open(sys.argv[1]))["readings"]["R4_over_sigma_data"]; print("V1", "PASS" if r["median"] <= 0.3 and r["max"] <= 1.0 else "FAIL", repr(r["median"]), repr(r["max"]), r["argmax"])' <OUT_JSON>
```

The key path is the record's own: a3r16_analyze.py at M writes `record["readings"]["R4_over_sigma_data"]` as `summarize(dc)`, a dict with `median`, `max` and `argmax`.

## 2. What V1 is and is not

- It **is** A3's two rounding tolerances, with A3's perturbations (the two data jitters) and A3's σ (the data
  bootstrap), scored on the 16 reported cells instead of A3's 153 functionals.
- It **does not** include A3's third sub-criterion (seed and permutation movement ≤ 0.05 pseudo-data σ). That needs
  files outside A3R16's 103 pins and its own declaration.
<!-- absence-ok: scoping statement of what this amendment changes or covers, not a claim that a result or study does not exist -->
- It **is** one draw: a maximum over two perturbations, as A3's was (A3R16-DECLARATION §4, first caveat).
- It **cannot authorize** any note wording, estimator or covariance change, or coverage statement. The sentence
  "The sixteen reported cells were not tested directly" changes only by Joseph's wording, after V1 exists.
- The readings R1–R4 and the pseudo-data reading stay descriptive. R2 (σ_tot) and R3 (% of f) carry no bar.

## 3. Sequence on 2026-11-29 (the director's rule)

1. Joseph answers. Yes: this file is committed unchanged (its sha is in the director's binding addendum). No, or no
   answer by 16:00Z: this file is not committed, and A3R16 runs as bound.
2. Then cov2d's fresh ack, the fence, the cert check and the director's GO, as A3R16-BINDING-1.md states.
3. One fetch, the analysis, then V1 by the command above. The record, V1's line and the readings go to the director
   first.
