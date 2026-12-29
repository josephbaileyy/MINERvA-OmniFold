# The runs' own values for the difference between the two results

**State:** written and tested on made-up runs, waiting for review. It has not run on the real files. This folder holds no value. <!-- absence-ok: the author's own statement about a program that is new in this commit; its first real run waits for the director -->

**Why:** the note compares two results in MINERvA's 205 reported muon bins: A, unfolded in five variables and summed, and B, unfolded in pT and p∥ alone. They share data, simulation and most uncertainties.
The rule for this comparison (loop-tests, bound by the director on 29 December 2026, sha256 72ed213fcea54bd6c7d935152752b1a9e952adcefc4232275a52d07b6b8073c6) takes the difference run by run, so that what is shared cancels.
The two covariance programs read each run's values but keep only covariances. This step writes the values, the same runs in the same order for both. **It forms no difference and prints no value.**

## What it writes

`A.npz` and `B.npz` with the same names inside, and `vectors.json` with checksums and checks. All values are integrals over a bin, in cm² per nucleon.

| Name | Size | What |
|---|---|---|
| `runs`, `variations` | 197, 197 x 205 | 175 weights, 10 muon shifts, 8 energy responses, 4 starting shapes; the names of `../runs.tsv` without `_b-_j-` |
| `central` | 205 | the result; for A version 2's printed one |
| `replicas`, `seeds` | N x 205, N x 2 | replica b in row b − 1, and the seeds of its numbers and of its rounding |
| `periods`, `period_truths`, `exposure` | 3 x 205, 3 x 205, 3 | results, truths and exposure shares of PA, PB, PC; missing in B until its truths are home |
| `cells`, `flux_weights` | 205, 100 | the bins' numbers in MINERvA's 14 x 16 grid; the weights of the flux constraint |
| `V_without`, `V_with`, `added_share` | A only | version 2's covariance without and with the scale factors, and each bin's share of events without a true q3 or W |
| `meta` | – | which result, REAL or MADE UP, and the inputs' checksums |

**The events without a true q3 or W** (2,801 simulated ones) are in B by themselves. In A, the 167 variations of the flux and the interaction model count them with their own weights, as version 2's covariance does. Every other run of A is
the sum without them, times the central ratio with and without. A's `periods` and `period_truths` both lack them.

**The MINOS shifts** contain their flux factor X01 on both sides.

## What it checks

- A's covariance is made again from the values and must equal version 2's without the scale factors, within 1e-10 of the uncertainties. The replicas must equal version 2's within 1e-12.
- B passes every check of `../covariance/cov_2d.py`, whose readers it uses. The eight energy responses must equal their reference bit for bit.
- Both sides have the same runs, bins, flux weights and exposure shares, and replica b has the seeds b and 100 + b on both. Each record of B must say that its replica is paired with the five-variable one.
- Every value is finite and positive, and no two replicas are equal.

If a check fails, it stops with the reason and writes nothing.

## How to run it

`python3 -B vectors_205.py --five INPUTS SHA --projection NPZ SHA --projection-json JSON SHA --without NPZ SHA --two INPUTS SHA --replicas N --out NEW_FOLDER`; the program's first lines say what each file is. The tests: `python3 -B test_vectors_205.py`.

**Who may open the result:** nobody, until the director names them. The two files stay on our machine.
