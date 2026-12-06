# REGCOV v1.4 and v1.4.1: state, decisions and follow-ups

This section was moved verbatim from `../README.md`, which stays byte-identical to main, sha256 100a01e9…. The note's
R11 record (#1748) pins that file. Paths below are relative to `shape/`, as in the original.

## v1.4 and v1.4.1 (generator comparisons, the (b) split, the recoil controls; `gen/`)

- **The records.**
  - `gen/run-1/` is v1.4: regen 2faf232b, committed 6ff91fbc.
  - `gen/run-2/` is v1.4.1: regen 4cab3aba, committed 6a3ddcca.
    - It adds the read r1 items D1–D7.
    - C-RUN1 passed, with exactly the declared changes: `label`, `nuwro_note` and `c_prev3`.
    - An independent full recursive diff of run-1 against run-2 is a committed receipt: `gen/receipts/run_diff.py`
      (sha256 da419d06…) and `gen/receipts/run-diff-1.log`. It finds 21 differences: the 18 declared ones, plus the
      provenance fields `argv`, `code_sha256` and `schema`, with 0 undeclared. Every number and class is unchanged.
    - **Accepted** by the director (2026-12-05) as the v1.4 record. That committed diff closes read r2's comparator
      blocker for run-2.
- **The reads.** `gen/reads/r1/` (two families) and `gen/reads/r2/` (the codex-school2 delta read).
- **The (b1)/(b2) split's information content beyond the Tune v1 prior is UNVERIFIED.**
  - Nothing may cite where in W the (b) contrast sits, or a generator's W split.
  - The decisive route is FD-PRR's A7 closures, projected locally (`gen/split/FETCH-DESIGN.md`).
    - It is a design only and last in the NERSC order.
    - Its read set goes to cov2d only when it is next in that order.
  - A local per-W-bin f/g diagnostic, a first look that does not settle prior retention, comes after v1.4.1. Its sha
    goes to the director first.
- **Quoting GiBUU** (director, 2026-12-05):
  - In records and lane text: yes, always with the full label (support-limited below 20 GeV, undecayed charm, and the
    magnitude-only bound with its assumptions).
  - In printed note text: not yet. Only if JE has a need, as a draft to the director with that disclosure.
  - On the status page and in messages to Joseph: no.
  - It never decides wording.
- **(c1)** goes to JE's App. D batch as context only, beside its raw comparison. It depends on (a) going into App. D
  (OI-210).
- **Follow-ups for the next touch of regen.py** (from read r2, director 12-05). They are label and control hardening
  only: no number changes and no rerun just for them.
  - The `gib_charm_bound_rel` label should read: "a bound on the magnitude, of either sign; an upper bound, not
    measured; not a bound on z_shape". It should also state the assumptions:
    - nonnegative, fixed event weights (the committed harm_b grid has no negative cell, which is consistent with that
      but does not prove it);
    - fixed membership for the non-charm events;
    - W and q3 come from the lepton, so they are unchanged by the decay (there is no event-level receipt);
    - the coefficient is 7.90e-3 + 3.4e-6 (the in-grid total's shift), rounded up to 7.91e-3.
    - The same coefficient bounds the absolute share change, and coefficient/ρ bounds the relative one.
  - Rename `charm_changed_fraction_of_in_grid_rate` to the bound coefficient, naming its denominator: harm_b's in-grid
    rate.
  - C-RUN1's "compared" text should name the `gen` block. The top-level provenance fields change by design.
  - C-RUN1's exemption should match full paths, not key names at any depth. Exempted fields must stay present and stay
    strings, and `c_prev3.tolerance_rel` should be compared. Tests are needed for deletion or type change under the
    exemption.
  - `rank_at_most` is reported but not enforced by the inherited `regshape.psd` (a v1.2 follow-up already held).
- **Earlier v1.3 follow-ups, still held:**
  - species_block's SystemExit outside the try;
  - no stage-level test in regresp;
  - no C-PSD or sqrt_var mutants;
  - prev_check and c_norm not recorded in resp.json.
