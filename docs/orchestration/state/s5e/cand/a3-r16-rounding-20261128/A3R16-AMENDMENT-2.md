# A3R16 AMENDMENT 2: C-A3's reproduction tolerance across platforms (DRAFT, 2026-11-29)

**By** ibu-chi, at the director's request (option 1 of the C-A3 diagnostic). **It takes effect only if** this file and
the three changed package files are committed and the director's binding addendum names their shas, all **before**
the analysis is rerun. The readings R1–R4 have never been computed: the first analysis refused at C-A3, before any
reading, and wrote no record. So this changes a control's tolerance while the readings are unseen.
<!-- absence-ok: states the prespecification fact that no reading was computed before this amendment, not a claim that a study does not exist -->

## 1. What happened

- **The fetch.** It ran once on the director's GO, 2026-11-29T14:24:20Z to 14:25:04Z, rc 0: `A3R16 FETCH OK: 103
  files`, `fetch.tar` sha256 `3d8aae57f070b4baa7438e5409afdb41fdc1005cf34d6949bb7c026d8b79126a`. cov2d's ack was
  `ACK-COV2D-A3R16-20261129T142336Z`.
- **The analysis.** It ran once, threads 1, from the clean detached checkout of M =
  `76c8e371b3362e6fadd56307b9342c3dadff3d4f`, and exited 9 with:
  ```
  A3R16-REFUSED: Refused: C-A3: total_integrated differs from the committed value by 1.5791144899822419e-12 relative
  ```
  C-PIN and C-INPUT passed first, so the 103 fetched files equal their 2026-11-09 pins by sha256 and size.
- **The data.** It stays on the laptop, verified, in the fetch's `MANIFEST.tsv` and `SHA256SUMS`. Nothing is fetched
  again.

## 2. The diagnostic

On the director's GO, `a3r16_ca3_diag.py` ran once. Its files:

| file | sha256 |
|---|---|
| `a3r16_ca3_diag.py` | `d5fe0e8dd84a3f47397964ad5ccd9fab438ea0911ec35329d4966f72426e2506` |
| `test_scope.py` | `9596e828d8507439932ebb1e833294d34ab5ba746ed9ed3ac2639d2355d80936` |
| `diag.out.txt` | `ebb7381ff0c5e9f707c3e237df5d80b0a31ded9fc50fb11059450cb72ca5491a` |

All three are in `receipts/ca3-diag/`, with the two scripts stored as `.py.txt`.

**How it was scoped.**
- It re-executed only C-A3's producer lines (`s5e_analyze_candidate.py:147, 148, 150, 151`) on the verified bytes,
  with c_a3's namespace.
- It never imported `a3r16_analyze` or `s1_assemble`, and it refused if either appeared in `sys.modules`. A syntax-tree
  test refused M16 and every readings name.
- It computed nothing from M16 and none of R1–R4.

**What it found** (`diag.out.txt`, verbatim):

```
summary median laptop 0.7829505732456182 committed 0.7829505732456221 rel 4.963e-15
summary max laptop 2.583778919728439 committed 2.5837789197284393 rel 1.719e-16
summary argmax laptop J145 committed J145
exactly equal 1/153; over RTOL 1e-12: 1; over 1e-11: 0; over 1e-10: 0
rel_diff max 1.579e-12 (total_integrated), median 3.564e-14
amplification min 6.204e+01 median 4.227e+02 max 5.549e+03 (J228)
implied f-level rel diff max 4.322e-16 (J216), median 1.451e-16
corr(log rel_diff, log amplification) over the 152 non-exact: 0.265
python 3.12.2 numpy 1.26.4
```

- **What the numbers mean.** The amplification is |f_up| / |f_jit* − f_up|. The implied f-level difference is
  rel_diff / amplification.
- **Its size.** At most 1.95 eps (eps = 2.22e-16), median 0.65 eps, and none of the 153 above 2 eps. These are
  last-bit differences in the functionals.
- **Where it shows.** The five largest rel_diffs all have high amplification. The correlation is weak (0.27), because
  the last-bit factor varies per functional between 0 and 2 eps. The amplification sets the scale; it is not a tight
  fit.
- **The cause.** The committed values came from NERSC (x86_64, python 3.11.14, numpy 1.26.4, threads 1). The laptop is
  arm64 (python 3.12.2, numpy 1.26.4 with openblas64, threads 1). The numpy version and thread count are equal. What
  differs is the platform's floating-point reduction order in `U @ f` and in the bootstrap SD. A difference of nearly
  equal functionals then magnifies it.
- **What it rules out.** There is no sign of an input or code difference. Such a difference would show far above eps,
  and C-INPUT and the producer's line-text sha both held.

## 3. The change

- **The constant.** `a3r16_analyze.py` gets `RTOL_A3 = 1e-10`, and C-A3 uses it for its 153 per-functional
  comparisons and for its median and max comparisons against the receipt. The argmax must still match exactly.
- **The function.** `close()` takes the tolerance as an argument. Its default stays `RTOL = 1e-12`.
- **C-CENTRAL is unchanged.** It still checks M16 · f_up against the data product's f to 1e-12.
- **The record.** It now carries C-A3's `rtol` beside `exactly_equal` and `max_rel_diff`.
- **No other byte changes.** The wrapper, the remote helper, the verifier, the readings, PINS, the pseudo-data reader
  and the declaration's readings all stay as they are.

**Why 1e-10.**
- This run's own maxima give 2 eps × 5549 ≈ 2.5e-12, and the observed maximum is 1.58e-12. That leaves about 40×
  margin.
- C-INPUT already pins the inputs byte for byte. So C-A3's role is to show that the producer reproduces on this
  platform.
- A code or semantic change moves the functionals by orders of magnitude more than 1e-10. The power test's 1e-9
  perturbation of a committed value is still refused.

**If C-CENTRAL refuses on the rerun.** That is another fail-closed STOP. It is not a reason to widen C-CENTRAL: that
needs its own diagnostic and amendment. C-CENTRAL's product has no cancellation, so a few eps is expected, which is
about 1000× inside 1e-12.

## 4. The tests, mutants and power

| file | change | result |
|---|---|---|
| `test_a3r16.py` | C-A3 refused at 1e-9 (was 1e-11); new: per-functional accepted at 1e-11 (record written, `rtol` 1e-10, max_rel_diff in (5e-12, 2e-11)); receipt summary refused at 1e-9; summary accepted at 1e-11. C-CENTRAL's 1e-11 refusal kept | `Ran 38 tests … OK` |
| `mutants_a3r16.py` | new: `A3-rtol-1e-8`, `A3-rtol-1e-12`, `A3-compare-default`, `A3-summary-default`, `A3-summary-off`, `A-close-ignores-rtol`. Kept: `A-rtol` and `A-rtol-1e-10` (now C-CENTRAL's) | `MUTANTS: 39 of 39 killed` |
| `power_a3r16.py` | unchanged | `POWER OK 4` |

The receipts are `receipts/test_a3r16.txt`, `receipts/mutation.txt` and `receipts/power-test.txt`.

## 5. The rerun

1. The director's binding addendum names this file's sha and the three package shas.
2. Then **one** rerun of the analysis on the same `~/a3r16-data/run1`, threads 1, from a clean detached checkout of
   that addendum's merge commit (not M). It writes a new record path that doesn't exist yet. No connect, no fetch and
   no cov2d ack are needed.
3. If it prints `A3R16 OK`: V1 by AMENDMENT-1's command (unchanged), and the director gets the output, R2/R3/R4 and
   V1's line first, as before. If it refuses: STOP, and the director gets the output.

AMENDMENT-1 stays in force. Its void clause triggers only if R4 was printed before its addendum, and R4 has never been
printed.
<!-- absence-ok: states that R4 was not computed before this amendment (the prespecification fact), not a claim that a study does not exist -->
