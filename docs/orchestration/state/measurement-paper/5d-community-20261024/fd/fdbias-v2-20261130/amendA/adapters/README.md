# FDBIAS Amendment A: the per-truth adapter package v2.1 (2026-12-02; for round-3 reads and the director's binding)

**By** limitation-resolver, under the director's ruling (b) of 2026-12-02. v2.1 applies the round-2 dispositions
(`../reads/round2/DISPOSITIONS.md`, `584ff331…`, accepted), with the director's refinement: fd_f0_regrade's values come
from a fail-closed AST evaluation, never an import. A0-L (record b5d82620) found:
- native: nominal, W2, W3;
- adapter (i): W1, stage0c_gibuu;
- adapter (ii): the five A7 truths;
- closure_nuwro: UNKNOWN.

The GiBUU family is empty without adapters. **The director binds (i) and (ii) separately, by their own files and
shas.** The build-set weighting for nominal and A7_mnvtune is a separate amendment (option (b1)).

| file | sha256 | role |
|---|---|---|
| `fdbias_core.py` | `b63504a6528a23f0189d44862dd719ec26bc3b6b4abef57850f0a045b824c754` | The common core. It imports neither adapter, and never `s5p_truths` at module level. |
| `adapter_i.py` | `7b6aa3756ace8d7e1fb56ef0f4e47bff64930caf571122daa8a178a50dc91ad3` | Adapter (i): W1 and stage0c_gibuu, model `eavail_shape`. It installs nothing. |
| `adapter_ii.py` | `02eeff6af29259854b625df2b4e6a598cfca26c4d1fdec4d26391a48dbfc1f15` | Adapter (ii): the five A7 truths, `coarse_ratio` or `fine_ratio` through `s5p_truths.install` (`40b6506d…`). |
| `test_adapters.py` | `236ed9e7ccb0fd73598413fe098dafa5034bedcf3c7e38ba21013f00ef8ef946` | The harness: 46 cases, each with an expected value. A refusal test turns any other exception into a failure. The four guard cases run each in a fresh subprocess (`receipts/harness-v2.txt`). |
| `mutants_adapters.py` | `51330e20aabe4d32c059302ac4c04e8f60c16a0e49fb5cd4514cc91ec3c42096` | 44 mutants, each killed by an assertion failure of its named target, never by an error (`receipts/mutants-v2.txt`). |

**v1 stays in place, SUPERSEDED-BY v2.1.** It is evidence: `../a0l/run/ERRATUM.md` cites `fdbias_truths.py` b48cd039,
which is at fed34b33 per `../a0l/run/CODE-AT-COMMIT.md`.

| v1 file (unchanged) | sha256 | SUPERSEDED-BY |
|---|---|---|
| `fdbias_truths.py` | `b48cd039c3d7a20ffb438fc12a7aab4531d3fb0ba09ded14d2822b215323315d` | `fdbias_core.py` + `adapter_i.py` + `adapter_ii.py` |
| `test_fdbias_truths.py` | `8e4f022450cc1c2d0ebdf56332623424908f482f9fe936f0cae6f97285dbd8e9` | `test_adapters.py` |
| `mutants_fdbias_truths.py` | `34a6f5f283ebcee29236538a959f3eb54845c8d40b8b30d3f651baf239927c51` | `mutants_adapters.py` |
| `receipts/harness.txt`, `receipts/mutants.txt` | (v1 receipts) | `receipts/harness-v2.txt`, `receipts/mutants-v2.txt` |

v1 is not to be run or bound.

## What the core guarantees, and its limits

- **Reads.** `open_bound(truths, adapters)` checks a clean tree and the imported modules' paths. It reads every pinned
  file through `../manifest/readset.py`: the core's pins, `../a0l/a0l.py`, and `s5p_truths` if (ii) is enabled. It takes
  fd_f0_regrade's TRUTHS/RATIO/HYP from the verified bytes by A0-L's AST evaluator, then loads each ratio from the
  manifest (`c44a1d75…`) by fd_f0_regrade's pin, parsed from the hashed bytes. The read set is exactly those files.
- **Known adapters only.** The core keeps its own table of adapter names, truths, schemas and pins. A module that
  differs in any field (for example extra `CODE_PINS`) is refused.
- **Provenance.** `open_bound` seals each Ratio it creates. `adapted()` refuses any Ratio it did not seal, so a
  hand-built Ratio with recomputed digests is refused. The harness uses `synthetic()`, with `allow_synthetic=True`.
- **Immutable snapshot.** At entry the bound set is copied as canonical bytes. Every call parses a fresh payload and
  re-checks its canonical sha256, so editing a returned dict, or replacing the caller's mapping after entry, cannot
  reach the driver.
- **The checked call path.** In the scope, `fd_1b_toys.experiment` and `half_truth` refuse any (truth, ratio) pair that
  is not the bound one, then pass on the snapshot's payload. Nominal must be bound, and comes with None. `Session`
  supplies ratios itself.
- **SINGLE-THREADED USE ONLY.**
  - Re-entry and nesting are refused.
  - The wrappers, the replacement `truth_model` and every `Session` method refuse other threads, and refuse after the
    scope has ended (stale Sessions or wrappers).
  - A `from fd_1b_toys import experiment` taken BEFORE entry keeps the unchecked original. Import modules, never their
    attributes. For parallel work, use separate processes.
- **Executable code.** fd_1b_toys, s5n_pseudo (and s5p_truths for (ii)) must be imported from their pinned paths. The
  tree must be clean at `open_bound`, at entry and at exit. The code that runs is the worktree's, which equals the
  pinned blobs while clean: that is the limit of the guarantee.
- **Fine ratios.** Their ρ arrays are pscratch npz files that `s5p_truths.load_fine_rho` reads directly, hashing and then
  reopening, outside readset. `adapted()` refuses a real fine ratio unless `external_npz="A0-N"`, which declares that the
  caller is leaving readset's guarantee (NERSC, A0-N). <!-- absence-ok: scope of the local harness; the real-rho reads are named A0-N items -->
- **Patched, and restored one attribute at a time on any exit:** `fd_1b_toys.truth_model`, `.experiment`, `.half_truth`;
  `s5n_pseudo.truth_weight` and `.TRUTHS` (only if (ii) is enabled).

## A0-N items (NERSC, read-only, under a fresh cov2d ack and the director's GO; checked against cov2d's protected paths first)

The four fine A7 truths' ρ files, computed by command from the committed fine ratios' `rho_npz` fields:

| truth | path | sha256 |
|---|---|---|
| A7_genie_cv | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz` | `124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b` |
| A7_genie_mec | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz` | `2945a15a54dcf71f7ff495555f3cd0efb6c486232c2ddc18d6bbad46579e09b3` |
| A7_nuwro | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz` | `c5e10bd0edf70b8aced95ab8214630998fd1c903683570be30b85e25c12637fd` |
| A7_gibuu | `/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz` | `d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491b` |

- the real-ρ positive cases;
- reading each npz's bytes once and checking them, which closes `load_fine_rho`'s hash-then-reopen;
- NuWro's zero-ρ cells (`s5p_truths.py:256–258`) checked against the required rows.

Not mutated here: the npz digest check, which lives in the pinned, unedited `s5p_truths.load_fine_rho`.

## Price

Unchanged. (i) 0.19 node-h and (ii) 0.47 node-h, both shares of A3's pilot. CPU budget (the director, 2026-12-02): the
m3246 project remainder, 108.2 node-h (receipt in #1641), shared by every lane. A3's bulk runs on m3246_g or Delta, per
A-P1.
