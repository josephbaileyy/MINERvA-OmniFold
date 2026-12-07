# GAP-CLOSED: the model-spread products have verified off-scratch copies (2026-12-07)

**By** tier3-design, from committed records at main `976e879bc5ca0e8a316a3177dcbd43975ab4137e`, with no NERSC contact.
The director checked it by command and ruled the gap closed on 2026-12-07.

**The gap** is the one named in item 1 of
[`DECISION-20261207-joseph-fine-grid-replica-release-scope.md`](../../../../DECISION-20261207-joseph-fine-grid-replica-release-scope.md):
"the products behind the five-observable model-spread block have no off-scratch copy on record".

## The six pins

`nd-unfolding/pv-ladder/build_cmodel5d.py:55-60` pins the six L-5D-PV products C_model,5D is built from:

| product | sha256 |
|---|---|
| `L-5D-PV_e_tune_v1` | `dbe9a95e746fba127811182e9a352f6dc243d78ff699e803611b5deedbcb0f4f` |
| `L-5D-PV_e_genie_mec` | `bdff9193b04f17c4aa9d97e7d9c26221b03dc8c9b0d2376cd775e6b195b749c5` |
| `L-5D-PV_e_nuwro` | `caf6eee726ddb128d26cf74fad2a2b4e69273607a2a0e1e4a48750766bddc66f` |
| `L-5D-PV_e_gibuu` | `bdf331570daeb3dc56d6096e2c39ca3e7a6091339680eb58034ee9a14c82f3c3` |
| `L-5D-PV_e_closure_nuwro` | `fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182` |
| `L-5D-PV_e_closure_tune_v1` | `eb3e218866dd36e093c85e85a791f8dd8de1491f4ad0694924644b01c8e55f08` |

## The two manifests and the two README lines

1. **The six products.**
   - Each pin occurs once in
     `fd/referee-sensitivity-20261111/hpss/run-20261112/manifests/SHA256SUMS.pvl_products`, lines 13-18, against its
     path `/pscratch/sd/j/josephrb/pv-ladder-20261024/products/<name>.npz`.
   - The copy is on HPSS at `/home/j/josephrb/mnv-rsn-inputs-20261111/pvl_products.tar`.
   - `fd/referee-sensitivity-20261111/hpss/run-20261112/README.md:7` reads: "ARCHIVE PASS: all three groups archived,
     hash-verified and every member re-read from HPSS".
   - Lines 13-15 add: "Every source's sha256, read once by O_NOATIME, equals its committed pin ... Every member re-read
     from HPSS equals its manifest line and its pin ... hashverify is OK for each tar".
2. **The built C_model,5D.**
   - `cmodel_5d.npz`, sha256 `3008d8f6b1f295cdd648f14e1ab2c20d864ce054a19f97e90e1620d22484e882`
     (`state/measurement-scoping/pv-ladder/BUILD-REPORT.md:94`), is line 1 of
     `fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.s1_cmodel_cresp_tables`.
   - The copy is on HPSS at `/home/j/josephrb/mnv-at-risk-20261111/s1_cmodel_cresp_tables.tar`.
   - `fd/retention-20261110/hpss-20261111/README.md:10` reads: "ARCHIVE PASS: all ten groups archived, hash-verified
     and retrieval-checked".
   - That archive's verification is weaker than the first one's. Each tar passed htar CRC verify and hsi hashverify,
     but only the manifest and the group's one smallest file were retrieved (`:50-53`). The record is "NOT CITABLE
     FOR ... a full retrieval test" (`:96-98`).
   - So this file is "on tape, tar-verified with one member re-read". The six products above are "on tape, every
     member re-read".

The two closure products are also in the same group's `f0b.tar` (`SHA256SUMS.f0b`).

**Not citable for:** a tested restore to scratch, or HPSS residency at any later date. Neither record covers those.

## P5 has a copy in git

P5 is `k1_p5_rerun.npz`, sha256 `e36f3b25459e068cec9dba941f7b3aea8f48c6e22c931fde7c9d315e7b1e8de2`, 95,311 B, the pin
at `build_cmodel5d.py:53`. It is tracked in the repository at
`fd/receipts-f1/run/cluster/f1b3/prep/k1_p5_rerun.npz`, with that sha256 and size (by command at `976e879b`).
- Its cell integrals enter the builder's absolute C_model, through `nominal_control`, and are required to equal
  tune_v1's bitwise (`build_cmodel5d.py:216-223`). They do not enter the fractional C_model.
- The first draft of this receipt said P5 had no verified off-scratch copy and was used only as a control. Both were
  wrong; agy's read of the draft found them.
- The director withdrew the ruling that P5 joins a copy package (2026-12-07).

## The miss

My first records reply to the director (2026-12-07, for Joseph) said that I had found no off-pscratch copy record for
these products. That was wrong, and the decision's gap clause rests on it.

Why I missed them:
- I looked for a copy under the at-risk archive, `mnv-at-risk-20261111`.
- `fd/retention-20261110/AT-RISK.md` §3 lists "V-HALF-R's pv-ladder C_model products, beyond those F0b reads" as
  not covered. I read that as "no copy" without searching further.
- I did not search the committed HPSS manifests for the six sha256 pins. That one search finds the referee-sensitivity
  archive of 2026-11-12, which this lane itself ran.

The rule I apply from now on: an absence-of-copy claim is checked by searching every committed file for the file's
sha256 pins (`git grep` of the sha256 over the whole tree), not by the path or one record's scope. The P5 error
in this receipt's first draft is the same miss again: a sha256 search finds the git copy.
