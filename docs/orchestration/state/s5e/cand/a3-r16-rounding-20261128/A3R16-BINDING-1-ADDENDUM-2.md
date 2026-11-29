# A3R16-BINDING-1, addendum 2: AMENDMENT-2 (C-A3's cross-platform tolerance) and one analysis rerun

This is the director's addendum to `A3R16-BINDING-1.md` and its addendum 1. It binds `A3R16-AMENDMENT-2.md` and the
analysis bytes it changes, and authorizes one rerun of the analysis on the data already fetched. No new connect is made.

**What happened.**
- **The fetch.** The A3R16 session ran under the director's GO on 2026-11-29: one fetch, 14:24:20Z to 14:25:04Z, 103
  files verified against their 11-09 pins, under ACK-COV2D-A3R16-20261129T142336Z. The data are on the laptop at
  `~/a3r16-data/run1`.
- **The refusal.** The analysis refused at control C-A3: `total_integrated` differed from the committed value by
  1.58e-12 relative, against the declared 1e-12.
- **What was not computed.** No reading (R1–R4) was computed and no record was written, so AMENDMENT-1's void clause
  is not triggered.
  <!-- absence-ok: this run's own state, read from the analysis console (receipts/ca3-diag/run1-analyze-console.txt), not a claim that a result does not exist elsewhere -->

- **The diagnostic.** A local diagnostic, scope-limited (no M16, no R1–R4) and approved by the director, found:
  - every implied value-level difference is within 2 eps;
  - the A3 summary statistics agree with the committed ones to about 1e-15, with the same argmax;
  - the cause is consistent with the reduction order differing between platforms (NERSC x86_64 and the laptop
    arm64), amplified by cancellation.
  - Its receipts are in `receipts/ca3-diag/`.

**What is bound.** AMENDMENT-2 merged in #1497 at main `575394b16e7ce86fb80763bed617d9b21bf78a58` (**M2**). The director
computed each sha256 with `git show 575394b1:… | shasum -a 256`:
- `A3R16-AMENDMENT-2.md` `2c6a2de9e64eaf482df4d598a629e042c431eecc2ae7fa155e6e45589905ff17`;
- `a3r16_analyze.py` `f3550596f7ff479abb9bd16d9b41cc74192c07641110780193ce4139257d9596`, replacing 037d80e1;
- `test_a3r16.py` `1d0def7bcc0ec69d150accdf5eca5b4e3f8c7fbadfc3c46263ad2e392946f454` (38 tests OK);
- `mutants_a3r16.py` `ddca1a1e26f79f51a47d65ee7908cc3b437ca0d834c3831c951220bfec1aabce` (39 of 39 killed);
- `power_a3r16.py` `cbb9e2010139699e59c5085b8c9d63755375c7f3954ce3675a12366b85aabe6c` (unchanged; POWER OK 4);
- `A3R16-AMENDMENT-1.md` `fe484f392e6157595bf243cbe2302138f565e04351b73834a05ef2f7e85ed1da` (unchanged, still in
  force).

**The change.**
- `RTOL_A3 = 1e-10`, for C-A3's per-functional check and for its summary check only.
- C-CENTRAL stays at `RTOL = 1e-12`. If C-CENTRAL refuses on the rerun, that is another STOP, not a widening.
- The director reviewed the full diff, which has 4 hunks.

**What the GO covers.**
1. From a clean, detached checkout of M2, at threads 1: run `a3r16_analyze.py` once on `~/a3r16-data/run1`, writing to a
   NEW record path. There is no fetch, connect or ack, because nothing touches NERSC.
2. If, and only if, the analysis prints OK: V1, by AMENDMENT-1's unchanged one-line command, on that record.
3. The record, V1's line and the readings go to the director first, then into a receipt PR.

**Not covered:**
- a second analysis run after a refusal;
- any change to the readings, V1's bars or the fetched data;
- any note wording. The sec5:112 sentence changes only by Joseph's wording, after V1 exists.
