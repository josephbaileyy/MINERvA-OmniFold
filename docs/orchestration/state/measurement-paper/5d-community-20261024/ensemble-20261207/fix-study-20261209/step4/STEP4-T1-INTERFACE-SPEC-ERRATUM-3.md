# STEP4-T1-INTERFACE-SPEC.md, erratum 3 (§6 W-T1d and erratum 2's class 1: T1 on GPU nodes' CPUs)

**STATUS: BOUND 2026-12-19 (DIR-RULING-EW-WITNESS-ACCEPT-20261219):** the node-class witness passed (job 63462610,
3 of 3 bit-equal under :56) and the compute-director accepted it; the measured premise below carries its scope and limits.

**By:** the limitation-resolver lane, the spec's author. **Scoped** by the compute-director on 2026-12-10 (rulings
1–5). The CPU allocation is scarce, and the GPU allocation is not. The spec itself (sha256 `aba4f24a…`) and
errata 1–2 are not edited; this file amends them.

## What changes

The T1 runner and its prep and readout jobs may run on Perlmutter GPU nodes, using only the nodes' CPUs (LightGBM
on CPU; no member uses a GPU). The changes from erratum 2's allowlist (parent `sbatch_fs4_t0.sh` at the sha erratum 4
names, `7d31a1f9…` after the T0 fix #2011; it was `71be2c4f…` when this draft was first written) are the following, and
only these:

1. **Account and node type:** `m3246_g` and `--constraint=gpu`, in place of the parent's `m3246` and
   `--constraint=cpu` (parent lines 2–3).
2. **QOS:** `gpu_debug` where a job fits (the parent's rule: projected wall leaves ≥ 5 min), otherwise `gpu_regular`.
   The QOS and TimeLimit readback stays as the parent's: the readback QOS equals the GO's QOS, or that name with a
   suffix, and the TimeLimit is equal.
3. **Lanes:** `P=4` per node, in place of 8. FIX-STUDY-DECLARATION §2.1's **32 threads per unfold is kept**: 4 × 32
   uses a GPU node's 128 hardware threads. Per-lane memory is also unchanged (256 GB / 4 against 512 GB / 8). The
   parent's `NCPU=$(nproc)` check stays.
4. **`--gres=none` on every srun step,** so that no step holds the node's GPUs. This is the LL5D lesson (PR #1993):
   a GRES-less step in a GPU job takes `gres/gpu=4`.
5. **Shards:** a run job holds at most 4 × its node count rows.

The allowlist diff test (erratum 2's condition) adds these five classes, each with a mutant that plants a change
outside them. A GPU-free scan over T1's entry, manifest, readout and the bound modules they run (pilot-c's
`gpu_free.py`, as LL5D used it) must give GPU-FREE PASS.

## Accounting (the compute-director's ruling 4)

GPU node-h are tracked separately and do **not** count against step (iv)'s 30 CPU node-h. T1's GPU ceiling is
**30 GPU node-h**, covering prep, run and readout jobs and any fallback rerun of step (iii)'s 21. A projection over
it is a STOP to the compute-director, never a cut in rows.

## The node-class witness (the compute-director's ruling 2): required before this erratum binds

**Why:** T1's rows pair with T0's rows, which run on CPU nodes. G4(a) and the §4.3 contrasts read T1 − T0. If the
node class moves bits, the T factor is confounded with node type. Declaration §6.3 makes this a premise to measure:
"Deterministic reductions for a fixed thread count and BLAS library are a premise to measure, not to assume." The
step (iii) credit needs no new rule. Its witness, the E1 base rerun on T1's own nodes, already fails closed if bits
move; the 21 are then rerun.

**The job:** a separate, small `gpu_debug` job, 1 node, before T1's GO. It is not part of the T1 package. tier3-design
builds it, the limitation-resolver does the owner read, cov2d fences it and the compute-director GOs it. It never
delays T0's rerun.

**The rows:** three, one per T1 chain, run as 3 of 4 concurrent lanes at 32 threads:
- step (iii)'s E1 base (s5p_numerics with fixed edges), against step (iii)'s pinned base (SUMS `88e6c2bc…`);
- one closure (s5p_nullexp) and one C3 row (s5n_pseudo), each against a CPU-node product of job 62963719 that has its
  `.end` and its line in that run's `log-full/SHA256SUMS`.

**The compare:** the bound one (Q2's closed list plus ruling B's two timing keys), with arrays compared bit for bit.
Q2 excludes `code_sha256`, so the witness must also show that every code file a row's reference recorded in its
`code_sha256` is byte-identical at the witness's deploy. Otherwise a code difference could hide inside the compare.

**Each row runs from its reference's code (revision 2026-12-14).**
- **The problem:** the two 62963719 references record `fs4_t0_entry.py` in `meta.fs4.code_sha256` (`fs4_t0_entry.py:255`,
  `:376`), and the T0 fix #2011 changed that file. So a witness deployed at today's main would fail the identity check
  above by construction.
- **The rule:** each row runs from a deploy whose files match every entry of ITS reference's `code_sha256`, byte for
  byte. That is 62963719's deploy commit for the closure and C3 rows, and step (iii)'s for the E1 base.
  - One job may hold two deploys.
  - The record lists each row's deploy commit and the matched digests.
  - A row whose reference digests no committed tree reproduces is a STOP to the compute-director. It is never
    compared.
- **What it tests:** this holds the code fixed and varies only the node class, the witness's question.
- **What it does not test:** the T0 fix's own changes, which are placement, the barrier, the staging hook and the
  relocation map. Those are T0's, proven by the T0 rerun's smoke. They change no input byte, because each staged copy
  is pinned at its original's `rho_npz` sha256 (`t0-fix/README.md`, `ratio-relocation.json`), and they do not enter
  the unfold's arithmetic.
  The measured premise's scope says so.
- **The alternative** is references from the T0 rerun (step C) at the new code. It is exact for the new code, but the
  witness then waits for step C, about 10 h later on T1's GPU path. **The compute-director chose per-row deploys, now
  (DIR-RULING-FS-ERRATUM4-20261214).** The witness README must state that the witness does not test the T0 fix.

**The record:** `lscpu` (model name), `nproc`, and the lightgbm, numpy and BLAS (`numpy.show_config()`) versions,
on the witness node and as the references recorded them where available.

**Outcomes:**
- All three are bit-equal: this erratum is offered for binding, and the measured premise below is filled in.
- Any difference: T1 stays on CPU nodes, and the compute-director decides then whether T0 moves too.

## The measured premise (declaration §6.3): filled in only if the witness passes

**Filled in 2026-12-19** under DIR-RULING-EW-WITNESS-ACCEPT-20261219: the compute-director accepted the witness at
PR:head #2352 `111a91d8` (merged `1d890217`). The receipts are #2349 (merged `1fd14d81`).
- The fetch receipt is `e-witness/receipts/fetch-20261219T060631Z/` (committed unread, `c1154b44`).
- The reads and their reconciliation are in `e-witness/reads/`: read1, read2 (delta) and `reconciliation-20261219.txt`.

- **Witness job:** 63462610 (`ew_witness`, `gpu_debug`, 1 node).
- **Rows and references:**
  - `fs4_T0B0_C3_s800008`: `/pscratch/sd/j/josephrb/fs4-20261210/runs/T0B0/c3/nominal_a0_s800008.npz`, sha256
    `824b1a9448432032116ef058a77294b077e042113b2b5fcbf81275174a736561`;
  - `fs4_T0B0_B_closure_nuwro`: `/pscratch/sd/j/josephrb/fs4-20261210/runs/T0B0/closure/closure_nuwro/fs4_T0B0_closure_nuwro_s991000.npz`,
    sha256 `7fa64150fe29881cda7971d570010378bb57ae18c88efd5ff90a91af72241e8d`;
  - `E1_-`: `/pscratch/sd/j/josephrb/pfbs-20261210/runs/E1/pfb_E1_b-_j-.npz`, sha256
    `95f5a9b62a29881ab26d8f9421f8275e4cee8f90261d9f0ee76a5b936a6417d2`.
- **Result:** 3 of 3 bit-equal under the bound compare (:56): arrays bit for bit plus Q2's closed list and ruling B's two
  timing keys. The pre step (`pre.json` step 3) separately shows code identity for every reference `code_sha256` entry.
- **Scope**, as the ruling states it: one gpu_debug node class, AMD EPYC 7763, nproc 128; the library versions recorded;
  32 threads per unfold, 4 lanes per node (3 used); each row at its reference code (t0 rows ce85acbe, E1 2741a8b0).
  Nothing about other node classes, library versions, thread counts, or the T0 fix (left to T0's rerun smoke).
  - The library versions recorded are in the receipt's `root/e-witness-20261218/node.txt`, for both lane environments:
    Python 3.11.14 (conda-forge), numpy 1.26.4 (BLAS 3.9.0 per `numpy.show_config()`), lightgbm 4.6.0.
  - This premise also says nothing about code other than the unfold's arithmetic modules recorded in each reference's
    `code_sha256`.
- **Limits**, as the ruling records them: thread count/affinity configured, not measured; no independent replay
  (products not fetched; the compare and digests were recorded by the job before fetch); excluded contents unverified
  (fs4 subtree, E1 .pfb.json sidecar, archive framing); inputs other than the 13 E1 edges files record-only; two
  setup-script "No such file" lines per row with rc 0.
