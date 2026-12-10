# STEP3-INTERFACE-SPEC.md, erratum 2 (§2: the copy-connect pair becomes derived files)

**By:** the limitation-resolver lane, the spec's author. On 2026-12-10 the compute-director accepted this erratum
and the allowed changes listed here exactly. The spec itself (sha256 `e285c049…`) is not edited; this file amends
it, after erratum 1.

**The gap.** `sbatch_pfb_s.sh`'s preflight requires the stage to hold RS1's 21 A0 products (`a0-refs/`) and the σ
receipt, copied there by the copy-connect (its header, lines 16-18). PILOT-FB's copy-connect is
`pfb_copy_remote.py` plus `pfb_copy_launch.sh`. At `20194483`, the remote hard-codes
`STAGE_DECLARED = "/pscratch/sd/j/josephrb/pfb-20261117-stage"` (line 48), its fence regex (line 79) names `pfb_`
but not `pfbs_`, and the launcher pins the remote by name and sha256 (line 18). §2 listed three derived files and
missed these two.

**§2, the derived job files, gains two:**
- `pfb_s_copy_remote.py`, from `pfb_copy_remote.py`;
- `pfb_s_copy_launch.sh`, from `pfb_copy_launch.sh`.

Each has an allowlisted diff test against its bound parent and a mutant that changes a line outside the allowlist.
**The allowed changes are exactly these:**
1. `STAGE_DECLARED` becomes `/pscratch/sd/j/josephrb/pfbs-20261209-stage` (the root, in §2's terms);
2. the fence regex gains `pfbs_` (the family);
3. the launcher's `SHA` pin becomes the derived remote's sha256. The launcher's reference to the remote's file name
   becomes `pfb_s_copy_remote.py`; this is §2's "entry point";
4. usage and documentation text naming the files, the stage or the family.

Nothing else changes. In particular, RS1's A0 source, its pins, the σ receipt's source and sha, the sacct fence and
the deploy prefix stay the parent's.
