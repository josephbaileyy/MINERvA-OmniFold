# Amendment 1 to the normalization test: version 2's new uncertainty (DRAFT, 28 December 2026)

Not bound. The director binds it before the test's job runs. None of the four unfoldings exists yet, so nobody knows what they give.

**Why.** `DECLARATION.md`, point 3, compares each change with "the reported total uncertainty of version 2" and names the covariance of 23 December. Since 27 December version 2 has a new one, in which the missed
events carry each variation's own weights (`docs/orchestration/state/v2-5d-own-weights-20261227/`). The director's rule for it asks for every number twice: with the scaling, which is version 2's main uncertainty,
and without it.

**What changes.**
- **Point 3, the uncertainty:** the new one with the scaling, `fd/with-vf/deposit-candidate/covariance.csv`, sha256 `0a11564d748e463c6f76d96ddd65bc6570ec397ee0a7c901ae690747589c52fb`.
- **Point 4, the limit:** the same words and the same tenth. **The set with the scaling alone decides.**
- **New: the second reading,** in the same sitting and with the same program: the uncertainty without the scaling, `fd/with-cpl/deposit-candidate/covariance.csv`, sha256
  `d4e25a6a8c6506ff5d84af8fdd0a4998d8416cb9b74c825429cb3a9a37d37f70`. It is printed and goes into the record. If the limit gives another outcome there, the note's text says so.

**What stays.** The question, the four unfoldings, the controls, the limit's size, one reading and one run. Version 2's central value is the same as before, and the sixteen reported values are equal in all three sets.
The job at NERSC doesn't read the covariance, so its scripts and their pinned commit don't change.

**Program:** `nd-unfolding/prior_norm/norm_read.py` takes the second folder as `--second`, pins both sets and refuses if their sixteen values differ. Tests: `test_prior_norm.py`, eight, on made-up numbers.
