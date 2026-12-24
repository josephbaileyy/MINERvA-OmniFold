# STEP4-T1-INTERFACE-SPEC.md, erratum 4 (§6 W-T1d: the runner's parent after the T0 fix)

**STATUS: ACCEPTED** by the compute-director, DIR-RULING-FS-ERRATUM4-20261214 (2026-12-14). **By:** the
limitation-resolver lane, the spec's author, 2026-12-14. The spec (sha256 `aba4f24a…`) and errata 1–3 are not edited; this file amends erratum 2.

## Why

Erratum 2 derives the T1 runner from **`sbatch_fs4_t0.sh` "as bound in #1975 and proven by T0's smoke, job
62955291"**. Those are the bytes with sha256 `71be2c4f20608b89…`, which `nd-unfolding/tests/fs4_t1_derived.py:14`
pins on #1990 (head `8e834520`).

T0's full run with those bytes, job 62963719, FAILED. The T0 fix (#2011, merge `12e811f2`, 2026-12-11) changed
`sbatch_fs4_t0.sh` to sha256 `7d31a1f9d53dfcf246cc96a54fc87cc9e9c9e25131488a847633d20a0e4b4af9`
(`step4/t0-fix/README.md`). The changes:
- **Placement:** each node step is placed by host name and checks its host and CPU count.
- **Synchronisation:** a barrier holds the node steps until every one has started, and one node's STOP stops every
  node.
- **Smoke:** it runs on 2 nodes with `smoke-<n>-<k>` shards and the per-node `.end` glob.

T0's rerun runs these bytes. A T1 runner derived from the old parent would lack the fixes for the failure T0 hit. It
would also break the spec's premise that T1 is T0's bound job plus only the allowlisted lines, because T1 − T0 would
then also contain the T0 fix.

## What changes

1. **The parent.** In erratum 2, "`sbatch_fs4_t0.sh`, as bound in #1975 and proven by T0's smoke, job 62955291"
   becomes "**`sbatch_fs4_t0.sh` as bound in #2011, sha256 `7d31a1f9…`, and proven by the T0 rerun's smoke (fix-study
   step B)**". The allowlist test (erratum 2's first condition) diffs against that sha.
2. **The allowlist classes are unchanged** (erratum 2 classes 1–5, plus erratum 3's five if it binds). The T0 fix's
   lines are the parent's, not T1 changes, so the derivation must inherit all of them, and no class may remove one. The
   re-derived `fs4_t1_derived.py` must show its changed-row count against the new parent.
3. **The binding order.**
   - T1's GO needs the T0 rerun's smoke (step B) to have PASSED on these exact parent bytes.
   - T1's runner bytes are bound only after that smoke. This takes the place of erratum 2's "proven by job 62955291".
   - If step B fails and the T0 bytes change again, this erratum's sha changes with them, by a new erratum. It is never
     silently re-pinned.
4. **The T1 code that imports T0 modules** (`fs4_t1_entry.py` imports `fs4_t0_entry`; `fs4_t1_queue.py` imports
   `fs4_t0_entry` and `fs4_t0_queue`; the runner test imports these and `fs4_t0_full`) runs against the post-#2011
   modules. Its suites and mutation files need a fresh fleet BASELINE at the re-derived head
   (DIR-RULING-MIRROR-FLEETPOWER-20261214), with NOT APPLIED reported apart from killed.

## Not changed

- The step (iii) credit, the T1 rows, the gates, the cap and the readout's home.
- Erratum 3, which stays UNBOUND. Its parent reference follows this erratum: see erratum 3's revision note.
