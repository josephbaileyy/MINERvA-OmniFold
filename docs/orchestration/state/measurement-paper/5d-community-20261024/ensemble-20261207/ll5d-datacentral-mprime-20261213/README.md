# LL5D data-central check at M' (fs4-readout lane)

This package re-runs the LL5D data central (RS4's `data-central` row, main + repeat) with the producer at M'
(`ens_ll5d_cbind.MPRIME`, the #2116 merge). It checks that the five producer modules changed since RS4 leave the
unfolded arrays unchanged. Every number below is computed by `make_dc.py` or recorded in `tables/code-delta.json`.
Re-measure them there; do not copy them from here.

## Why a new entrypoint

`ensemble_data.py`'s C-BIND mode pins each producer module to the REFERENCE's `meta.code_sha256`, which is the RS4
producer's code. At M', five modules differ (`tables/code-delta.json` `files`), so a plain C-BIND re-run stops at
C-PINS. The director ruled design (1):

- `ensemble_data.py` is NOT modified. `ens_data_delta.py` imports it and replaces three module globals:
  `code_pins` (the five re-pins), `check_binding` (normalization + verdict) and `publish_verdict` (record fields).
  All other C-BIND checks run unchanged. `test_dc.Install` checks that `ensemble_data.py` equals HEAD.
- The five triples (path, old sha256, M' sha256) are COMPUTED by `make_dc.py` from `git show <commit>:<path>`.
  Each old sha256 is checked equal to the reference code RS4 recorded. The unchanged modules are listed with
  old == new.
- `ens_data_delta.py` refuses:
  - a sixth differing digest, or a reference `.py` key set that is not the table's;
  - a reference pin that is off the table's old sha;
  - a deploy file whose sha256 is not the M' sha, a missing file, or a symlink;
  - a table whose sha256 is not `--expect-code-delta-sha256`;
  - a producer HEAD that is not `new_commit`. In that case it stops with rc 8 before installing anything.

## Verdict (director's amended (e))

`check_binding` prints one `DELTA-VERDICT` line for each product (main and repeat):

- (i) `arrays=`: the identity of the non-meta arrays, remade vs saved. It must be equal.
- (ii) `normalized=`: the product identity after normalization. It must equal `--expect-identity`, which is RS4's
  `4c989589…` (`tables/code-delta.json` `rs4`, s.out lines 2098 main and 4196 repeat).
- (iii) `raw_differs=`: the raw identity. It is recorded and expected to differ, because the meta carries the code
  digests.

PASS = (i) AND (ii), for main AND repeat. The normalizer (`fixval_core._meta_code_normalized`, by import) changes
only `meta.code_sha256`'s five delta keys. Each key is first checked equal to its M' sha and then replaced by its
old sha. The key set must equal RS4's, and any other meta difference fails. `publish_verdict` adds
`controls["C-DELTA-VERDICT"]` and `record["code_delta"]`, and fails when the raw identity does not equal the record's
`product_identity_sha256`.

RS4 chain: RS4's own C-BIND passed against this reference. Its main and repeat agree on the union and the w column
(s.out 69-70 == 125-126), and both report identity `4c989589…`. So (ii) ties the M' product to RS4's.

## Launch

- Driver: pilot-c's frozen `run_pilot_c.py` (S1–S6 and S8; S7 dropped: S2–S9 have no subject with one attempt).
  Run mode only.
- Jobs: 2 (main + repeat) × 1 GPU node × TL 00:45:00 = 1.5 GPU node-h. The values are at `login_dc.sh:42` (`run)`
  line) and `login_dc.sh:144` (`SB=`).
- Job prefix `ensdcm`; PW `/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213`.
- `check_input_roots_dc.py` is `check_input_roots_p.py` plus one rule: the command
  `[ens_data_delta.py, opts…, "--", argv…]` is checked as `[ensemble_data.py, argv…]`. It refuses unless there is
  exactly one `--`.

## Files

| file | role |
|---|---|
| `ens_data_delta.py` | the entrypoint (hand-written) |
| `make_dc.py` | generator: `--check`, `--write`, `--out DIR` |
| `tables/code-delta.json`, `tables/SHA256SUMS` | generated, committed |
| `tables/dc-members.json` | generated at the login (`make_dc.py --out`), NOT committed |
| `check_input_roots_dc.py`, `sbatch_dc.sh`, `login_dc.sh`, `fetch_dc.sh`, `connect_dc.sh` | generated from the pilot part's, committed |
| `test_dc.py` | tests: real `code_pins`/`verify_pins`/`check_binding`/`publish_verdict`, 1-byte and 1-ULP variants |
| `mutants_dc.py` | mutant runner on a shared clone (VM only) |

Commands:

    python3 -I -B make_dc.py --check
    python3 -B -m unittest test_dc
    python3 -I -B mutants_dc.py --clone DIR --head SHA      # on the VM, via hub/vm_campaign.sh

## Known limits

- `s5p_numerics.py` at M' imports `s5p_truths`. It has no `meta.code_sha256` key, so no pin binds it; only the clean
  deploy at M' does.
- Two of the five delta modules (`s5p_numerics.py`, `unfold_2d_omnifold_unbinned.py`) changed through commits other
  than KI-113 between the old commit and M'. The check covers all five together; it cannot attribute a difference to
  one of them.
- (i) compares the remade arrays with the saved tape reference. RS4's identity enters only through (ii).
- The bound file rows include `nd-unfolding/ensemble/*.py` and `fixval/*.py` at the bytes of the trial head. A main
  merge that moves either set needs `make_dc.py --write` and the tests to be rerun.
