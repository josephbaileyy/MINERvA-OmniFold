# STEP4-T1-INTERFACE-SPEC.md, erratum 2 (§6 W-T1d: the runner's parent, and the readout's home)

**By:** the limitation-resolver lane, the spec's author. **Ruled** 2026-12-10, in answer to tier3-design while
building W-T1d. **Accepted** by the compute-director on 2026-12-10, with the conditions below. The readout's home is
the compute-director's own ruling. The spec itself (sha256 `aba4f24a…`) is not edited; this file amends it.

**§6 W-T1d's sentence "The runner derives from `sbatch_pfb_s.sh`" is replaced.** The T1 runner derives from
**`sbatch_fs4_t0.sh`**, as bound in #1975 and proven by T0's smoke, job 62955291.
- **Why:** `sbatch_pfb_s.sh` is step (iii)'s one-node job: a stage dir, round-1 and round-2 gates, the smoke-INDEX
  reproduction and `PFB_LOCAL_TEST`, almost all specific to step (iii).
- `sbatch_fs4_t0.sh` already runs 8- or 1-node shards on 8 lanes through the bound gate at CAP_LEFT/n. It reads back
  QOS and TimeLimit, sha-checks the queue files, and runs the readout under a reserve, with a failing exit.

**The allowlisted change classes:**
1. the debug QOS, time and node count;
2. the run job's shard, at most 64 rows;
3. a new **prep** mode: the member preps (59 builds and S's in-place reuse), then the serial `members` compose, then
   prep's own DONE. Every run job refuses without that DONE and without `members.json` at its committed sha;
4. the root and the job family (`fs4t1_`);
5. the entry, manifest and readout names (`fs4_t1_entry.py`, `fs4t1_manifest.py`, `fs4t1_readout.py`).

The bound gate is called as in T0. The README names the per-unfold basis its projection uses for T1 rows.

**The compute-director's conditions:**
- **The allowlist is enforced in code.** A test diffs the T1 runner against `sbatch_fs4_t0.sh` at its bound sha and
  fails on any hunk outside these classes. A mutant plants an unlisted change, and the test kills it.
- **The readout's home is a SEPARATE readout job.** It runs on 1 debug node and is submitted with
  `--dependency=afterok` on every run job.
  - No run job writes READOUT.
  - The readout job refuses unless prep's DONE, `members.json` at its committed sha and every run job's DONE are
    present and sha-matched, with no STOP or FAILED.
  - It keeps the reserve and the failing exit.
  - **Why:** shards can finish in any order. A readout in the last shard's job would either wait inside a paid
    allocation or turn a slow shard into a false failure. With afterok the scheduler does the ordering, and a failed
    shard leaves the readout DependencyNeverSatisfied, so it never runs.
  - Its time is counted in the T1 price.
