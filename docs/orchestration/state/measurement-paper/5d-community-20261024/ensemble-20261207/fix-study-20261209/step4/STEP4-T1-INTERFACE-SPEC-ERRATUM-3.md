# STEP4-T1-INTERFACE-SPEC.md, erratum 3 (§6 W-T1d and erratum 2's class 1: T1 on GPU nodes' CPUs)

**STATUS: DRAFT, UNBOUND.** This erratum binds only after the node-class witness below passes and the
compute-director accepts it. Until then T1 runs on CPU nodes under erratum 2, unchanged.

**By:** the limitation-resolver lane, the spec's author. **Scoped** by the compute-director on 2026-12-10 (rulings
1–5). The CPU allocation is scarce, and the GPU allocation is not. The spec itself (sha256 `aba4f24a…`) and
errata 1–2 are not edited; this file amends them.

## What changes

The T1 runner and its prep and readout jobs may run on Perlmutter GPU nodes, using only the nodes' CPUs (LightGBM
on CPU; no member uses a GPU). The changes from erratum 2's allowlist (parent `sbatch_fs4_t0.sh`, sha256
`71be2c4f…`) are the following, and only these:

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

**The record:** `lscpu` (model name), `nproc`, and the lightgbm, numpy and BLAS (`numpy.show_config()`) versions,
on the witness node and as the references recorded them where available.

**Outcomes:**
- All three are bit-equal: this erratum is offered for binding, and the measured premise below is filled in.
- Any difference: T1 stays on CPU nodes, and the compute-director decides then whether T0 moves too.

## The measured premise (declaration §6.3): filled in only if the witness passes

<!-- absence-ok: an unfilled template for a witness that has not run -->
- Witness job: _(id)_; rows and references: _(paths, sha256)_; result: 3 of 3 bit-equal.
- **Scope:** this GPU node class (_lscpu model_), these library versions, 32 threads per unfold and 4 lanes per node.
  It says nothing about other node classes, library versions or thread counts.
