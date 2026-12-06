# REGCOV: does the (b1)/(b2) split carry information beyond the Tune v1 prior?

**Status: UNVERIFIED.**
- Nothing may cite where in W the (b) contrast sits, or a generator's W split (director, 2026-12-05).
- **If the A7 fetch is purged or never runs, the W-structure goes to the v2 list as an open question.**

## The question

- **Where it came from.** In REGCOV v1.4.1 (`../run-2/gen.json`), data over Tune v1 is 1.1938 in (b1) (W in
  [1.8, 2.2)) and 1.1940 in (b2) (W ≥ 2.2), both inside (b) (E_avail ≥ 1.5 GeV).
- **What it could mean.** The unfolding (OmniFold) uses Tune v1 as its prior, so such flatness could be prior retention.
  It could also be data that really have Tune v1's W shape.
- **Both readers of v1.4** (`../reads/r1/`) asked for a cheap first look. Only an alternative-truth closure would settle
  it.

## What is here

| file | what |
|---|---|
| `FETCH-DESIGN.md` | The decisive route: FD-PRR's A7 closures (noise-free, at four generator truths, with the Tune v1 prior), fetched read-only and projected locally. **Design only, and LAST in the NERSC order.** Its read set goes to cov2d only when it is next in that order. |
| `wsplit.py` (sha256 ea7a84ff…) | **The first look**: data over each prediction in each fine W bin inside (b), and split at E_avail = 3 GeV. κ = (f/g in the bin)/(f/g in (b)). Printed only. |
| `test_wsplit.py` | **11 tests** (`receipts/tests-wsplit-1.log`). Commit 08e22ffe's message says "tests 12"; the true count is 11, and the message is left unamended. |
| `mutants_wsplit.py` | 18/18 killed, with a baseline (`receipts/mutants-wsplit-1.log`). |
| `run-wsplit.sh` (sha256 464b8039…) | The launcher. |
| `run-1/` | The first look's record (GO: director 2026-12-05; head 08e22ffe; rc 0), committed before it was read (8178bf27). |

## The first look (run-1): FIRST LOOK ONLY

- **Against Tune v1:**
  - W1 [1.8, 2.2): κ 0.9998;
  - W2 [2.2, 3.0): κ 0.9515 ± 0.0134 (z_within −3.63);
  - W3 [3.0, 100): κ 1.0734 ± 0.0302 (+2.43).
  - z_within is not a calibrated significance.
- **The structure sits at E_avail ≥ 3 GeV:** W2E2 −4.66 and W3E2 +2.57.
- **W2 and W3 offset in (b2).** The flat (b1)/(b2) ratio is therefore not flat at fine-W resolution inside (b2).
- **The first look cannot attribute this structure.** It could be data information. It could also be prior retention
  that varies with W, or migration across the W = 3.0 GeV edge in the unfold. Its covariance also omits the
  prior-shape and run-period terms.
- **The FD-PRR A7 projection is still the route that would settle it.**
- **GiBUU's κ values are record-only.**

### Read r1 (codex-school2 gpt-6.2-sol, `reads/r1/`, committed before it was read as 119a69ee): READY as an internal first look

- **The arithmetic, C-PREV5 and the recombination** to (b), (b1) and (b2) check from the printed numbers.
- **κ ≠ 1 in W2 and W3 is not evidence of data information beyond the prior.** W-dependent partial prior retention,
  migration, finite-iteration bias or fluctuation could each produce it, and the choice of bins was post hoc.
- **The omitted terms.** To bring |z_within| down to 2 would take an added share σ in quadrature of 0.93 percentage
  points for W2 and 0.64 for W3. That is about 2.1% and 1.9% of those shares.
  - The note's whole-cell prior-shape (C_model) relative σ on the reported cells that overlap both E_avail ≥ 3 GeV
    slices (R01, R03, R05, R07, R09, R14, R15) is 0.67–9.38%.
  - That is an order-of-magnitude comparison only, not a propagated share σ. The prior-shape term could plausibly reach
    the threshold, but this does not show that it does.
- **Correlations** (from `V_share_of_b`):
  - W2–W3 −0.099 and W2E2–W3E2 −0.004. These are not strongly anticorrelated; the read prompt's premise that they were
    was wrong.
  - W1 anticorrelates with W3 at −0.81 and with W2 at −0.50.
  - The signs are compatible with migration across W = 3.0 GeV. The field-standard covariance carries migration only
    as fluctuation, not as a mean bias.
- **FD-PRR projection: STILL NEEDED.**
- **Held follow-ups:**
  - zero shares would give NaN in the relative σ;
  - the covariance test reuses `within_b` as its oracle;
  - there is no end-to-end `stage` fixture.

## Rules

- No wording without a JE round.
- The signed rule and "not a calibrated significance" apply to any z quoted.
- GiBUU is quoted only with its full label: support-limited (E_ν < 20 GeV), undecayed charm, and a magnitude-only bound,
  not measured.
