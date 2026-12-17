# D01 sweep: whole-file digest compares of a FRESHLY WRITTEN ROOT/npz against a frozen digest (DIR-RULING-ORDER3-R11-20261217 2d)

limitation-resolver, 2026-12-17, at main 68d5cca0 (read-only; no run).

**Question:** after job 63352965, does any other launch package compare the whole-file sha256 of a ROOT or npz file that
its own job WRITES against a frozen or recorded digest, expecting equality? A fresh file's bytes can differ when its
content is equal. ROOT headers carry a creation time and UUID; `np.savez` zip entries carry the write time. Such a
check could never pass.

**Scope:** every package with an ACTIVE row in `docs/orchestration/login-pins.txt` (16 dirs, order3 excluded), plus
binding-2k and the T0 code/fix dirs. That covers order2/2k, T0 (fs4-t0-fleet, t0-code, t0-fix), F0 (launch, gates),
fs4, LL5D (launch, datacentral), arrays-a, verify-arrays, copy, refree, stage0fetch, tapestage, final-members,
model-spread-b, laterals139-rebind, e-witness and potread. Files: 139 `.sh/.py/.sbatch/.template` files, excluding
receipts, reads, tests and mutants.

**Method:**
- Grep the digest comparisons: `sha256sum … = / !=`, `sha256(…) ==/!=`, `hexdigest() ==/!=`, `--expect-*-sha256`,
  `cmp -s`, and `got != want`-style comparisons. That gives 335 hits.
- Classify each hit by what is hashed: an input or reference file (staged, committed or copied), a code file, a job
  script copy, a text record, or a file the job itself wrote.

**Result: no hit of the order3 class.**
- **Shell side:** every `sha256sum` comparison pins a committed or copied input:
  - the job script copy ("the job script copy is not the bound one");
  - tables;
  - fetched files hashed for the record only.
- **Python side:** the comparisons are input or code identity:
  - `--expect-npz/bkg/reference/roster/manifest-sha256` on files that already exist;
  - the e-witness reference and code identity, `e_witness.py:207,221,237`;
  - stage/tape copies against their manifest, where a copy is byte-for-byte;
  - receipt and spec pins.
- **Where a package re-runs a computation and compares the fresh output**, it compares CONTENT, not file bytes:
  - ensemble C-REPEAT: `refree-leg/run_refree.py:686` → `common.read_npz_hashed` + `check_rerun` (per array, with
    "meta_equal_minus_per_run"); the same in `pilot-c/run_pilot_c.py:321`, `lateral-redump/run_latredump.py:701` and
    `class-verifier/ensemble_class_verify.py:598`;
  - LL5D datacentral: `ens_data_delta.py:242,253,263`, `product_identity_sha256` over the arrays without `meta`;
  - laterals139 rebind: `rebind_139.py:255`, the tool's record names `arrays_byte_identical`, and `out_sha256` is the
    digest of the file just written, read back once.
- **Text outputs regenerated and compared by digest:** `ll5d-launch/make_launch_tables.py:374-377`, regenerated pins
  and manifest text against the generator stdout record. Text is deterministic. These ran on real outputs; they are
  not file-format containers.

**Real-input status:** the ensemble array-level compares have run on real outputs (the C-REPEAT records in the
packages' receipts). This sweep looked for an UNEXERCISED fresh-file digest compare and found none.

**Limits:**
- This is a pattern sweep, not a proof. A comparison spelled in a way none of the patterns catch would be missed.
- Packages outside login-pins' ACTIVE list (FROZEN or retired) were not swept.
- Re-checked at main 549443fe (2026-12-17T13:38Z): between 68d5cca0 and 549443fe no ACTIVE row in login-pins.txt changed,
  and the only changed .sh/.py outside tests, mutants, receipts and reads is docs/orchestration/check_outside_reads.py,
  which is not a launch package. The result stands.
