# FDBIAS O-4: the noise covariances, and the required check (d') (2026-11-30; NOT RUN)

**By** limitation-resolver, for the director's binding. Declaration: FDBIAS-DECLARATION.md rev 1 (`1c59e3ca…`) §2.4
and open item O-4, with ERRATA-1.md. Ruling: the director, 2026-11-30, after step 0 (d): "(i) goes into the O-4
package as a REQUIRED check … re-run (d) with F1's full noise covariance … BEFORE step 1's estimator is run on F0b."

## No NERSC connect is needed

Rev 1 §2.4 planned one read-only extraction connect for F0's per-experiment table (`fd_f0_experiments.npz`, pscratch
only). Both tables are already committed, byte-equal to the retention pins, by B-SEL's bound login read (2026-11-24):

| table | committed path | sha256 | same bytes elsewhere in the repo |
|---|---|---|---|
| F0/F0b | `ben-b-20261124/selection-20261124/record/selection/fd_f0b_experiments.npz` | `7384c651…` | `fd/receipts-vf/p1/run/run/S/*/fd_f0*_experiments.npz` (6 copies) |
| F1 | `ben-b-20261124/selection-20261124/record/selection/fd_f1_experiments.npz` | `997c7dae…` | `fd/receipts-vf/p1/run/run/S/*/fd_f1_experiments.npz` (4 copies) |

- The pins are the retention archive's (`DECISION-20261029-joseph-retention-archive-a1.md:13`; B-SEL-DECLARATION.md:42-43).
- So the full N_k of §2.4 is local. The F1 table also carries every F0b build truth's rows, `r_<truth>`.
- **O-4's connect is dropped.** §2.4's "primary: the full N_k" stands, read from the committed table. Its next real
  amendment can record this change of source; the bytes are the pinned ones either way.

## The required check (d'), before step 1

`fdbias_dcheck.py` (sha256 `9f14e811…`) repeats step 0's (d) with F1's **full** noise covariance:
- **Inputs:** only F1's held-out rows (`r_F1_genie_v3_g18`, `r_F1_genie_v3_ar23`) are read from the F1 table. No F0b
  build truth's rows are read before this check decides.
- **The statistic,** per tune and LL5D reading: χ² of b_LL5D − b_F1 under cov(E)/300 + (cov(R)/20)·XXᵀ, ndf 16.
  - X: primary, F1's own truth integrals (M16·xtrue_flat of `f1_closure_genie_v3_<T>.npz`, `198205b6…`, `532a6ac0…`).
    Beside it, LL5D's X_T, step 0's rule.
- **p:** a null bootstrap, with each sample centred on its own mean and resampled with replacement (300 and 20 rows),
  covariances re-estimated each time: 20,000 replicates, seeds fixed per evaluation. A 16-dimensional covariance
  estimated from 20 rows makes the χ²₁₆ reference unreliable, so the χ²₁₆ tail is printed beside it and does not decide.
- **Controls:**
  - C-BLIND (declaration `1c59e3ca`);
  - C-PIN on every input, code included (regrade_vf `01fa8ceb`, s1_assemble `b157250a`), and on the committed step-0
    record (`f4040163…`);
  - C-F1: the table reproduces F1's readout bias and noise_sigma to 1e-12;
  - C-STEP0: the diagonal-N χ² with LL5D's X_T reproduces step 0's recorded χ² to 1e-10.
- **The decision,** fixed in the code before any run: **PERSISTS** if p_boot < 0.01 for the primary X at any of the four
  (tune, reading); otherwise **DISSOLVES**.
  - PERSISTS: step 1 stops, and a note with a proposed design amendment goes to the director.
  - DISSOLVES: step 1 proceeds as declared, with both readings recorded.
- **Launch:** `launch_dcheck.sh` (`c7f9b69d…`), the bound `launch_step0.sh` with only its target and code sha changed
  (`receipts/launcher.txt` holds the diff and a `--check-only` pass). Output goes to `run/`, committed before any number
  is read.

## Checks

- `test_fdbias_dcheck.py` (`a98d607f…`): 15 passed (`receipts/tests.txt`).
- `mutants_fdbias_dcheck.py` (`10dff8ce…`): baseline passes, 20/20 killed, each on a temp copy (`receipts/mutation.txt`).

**CANNOT AUTHORIZE:** step 1's run, a bias term, a cause of any disagreement, a coverage statement.

## The run and the decision (2026-11-30)

- One run of `launch_dcheck.sh` under the director's binding and GO: 18:22:47Z to 18:23:06Z, rc 0, stderr empty. The
  record `run/` was committed at 6ebf8cfec before any number in it was read.
- **Controls passed:** C-F1 reproduces F1's bias and noise_sigma with difference 0.0 at both tunes. C-STEP0 reproduces
  step 0's diagonal χ² with difference 0.0 at all four evaluations.
- **DECISION: PERSISTS.** p_boot is 1/20,001 (the floor) at all four evaluations, so **step 1 stops** (the director's
  ruling).

| evaluation | χ² full N, F1's truth X | χ² full N, LL5D's X_T | χ² diag N, X_T (step 0) | null median, 99th pct, max (F1's X) | max \|X_F1/X_T − 1\| |
|---|---:|---:|---:|---|---:|
| g18/minus2 | 575.4 | 391.6 | 303.1 | 16.7, 38.0, 59.8 | 0.092 |
| g18/all | 609.9 | 418.4 | 320.7 | 16.6, 37.2, 68.2 | 0.092 |
| ar23/minus2 | 402.4 | 339.3 | 188.4 | 17.1, 40.0, 69.6 | 0.058 |
| ar23/all | 396.2 | 337.6 | 189.9 | 17.2, 39.4, 75.7 | 0.058 |

The full noise covariance makes the disagreement larger, not smaller.

## Post hoc, descriptive (`posthoc/`, written after the record was read; not part of the bound check)

1. **LL5D's predicted offset of the un-centred draws does not explain it.** Under the (d′) covariance, χ²(o) is
   5,009–11,556 against χ²(d) 338–418, and cos(d, o) is 0.05–0.10.
2. **F1's truth and LL5D's X_T are not the same distribution.**
   - The totals agree (ratio of sums 0.9999 and 1.0000).
   - The per-cell shape differs by up to +9.2% (G18, R11) and +5.8% (AR23, R11), with R03, R07 and R13 at +3–5%. The
     same cells deviate at both tunes.

**CITABLE FOR:** the bound (d′) comparison and its decision. **NOT CITABLE FOR:** a cause of the disagreement, a bias
term, or any coverage statement.
