# The FINAL-MEMBERS job (limitation-resolver, 2026-12-10)

**What it is.** limitation-resolver's members of ENSEMBLE §6's final same-code pilot:
- m5, m6, m7, each with `--class closure and coverage (F0, 8,545)`;
- m7b and m7g, class `model spread`;
- the run-period member **P**, `5b_ALL_b-_j-`, class `C_PL,5D`.

**Assignment and rulings (the director, 2026-12-10):**
- R3 assigned the job.
- R2: P goes through the launcher→child route.
- P is separable; it can also run alone.
- The read is codex-school's.

**This job stands between F0, the model spread and the periods and their array GO.** pilot-c already covers
s5p_numerics and s5p_universe (R1).

## What runs, and what this package adds

**On the node:** pilot-c's code, unchanged:
- `../pilot-c-20261209/run_pilot_c.py`;
- `sbatch_c.sh`;
- the pilot's `pilot_refs.py`;
- the rows of `../repilot-lr-20261209/tables/final-members.json`, in place.

`make_final_c.py` writes the rest. Each file is derived from a pilot-c file by asserted substitutions, and
`test_final_c.py` holds every changed line to a per-file allowlist (`DerivedDiffs`).

| file | from | what differs |
|---|---|---|
| `tables/carrier-members.json` | pilot-c `tables/pilot-members.json` | no attempts; a fifth `--input-root`. `run_pilot` needs exactly one table entry and one fence per job, and final-members.json has neither. |
| `tables/smoke-final.json` | `final-members.json` | m5, m6 and m7g only, with m7g moved to wave 2, so the smoke is one wave |
| `tables/period-members.json`, `tables/attempts/mP/argv.json` | generated only from the committed `period-stage/receipt.txt` | P's attempt and its own table step (below) |
| `check_input_roots_f.py` | pilot-c `check_input_roots.py` | ROOTS gains `ensemble-stage-20261208/inputs-periods` |
| `login_f.sh` | pilot-c `login_c.sh` | the modes; the tables; the five-root check; producer clones also for each table entry's commit (a guard: m6 already runs at the carrier's producer); the bound heredoc, which now also binds the stage receipt; `FLUX_SCHEDULED=0` in place of pilot-c's per-mode flag (no row of this job schedules the flux addendum, and the generator refuses one that does) |
| `fetch_f.sh` | pilot-c `fetch_c.sh` | the kinds' PWs |
| `connect_f.sh` | pilot-c `connect_c.sh` | the modes; the smoke-pass lines each submit needs; the blinding scan's table dirs; `OUTROOT=/Users/josephbailey/lr-data/ensemble-final`, where the launcher writes its evidence |

## Modes

| mode | roster | tables | QOS, TL | PW under `/pscratch/sd/j/josephrb/` | needs in `smoke-pass.txt` |
|---|---|---|---|---|---|
| `smoke` | m5, m6, m7g (1 wave) | smoke-final + carrier | debug, 0:30 | `ensemble-final-smoke-20261211` | — |
| `submit` | m5, m6, m7, m7b, m7g | final-members + carrier | regular, 1:00 | `ensemble-final-20261211` | `smoke PASS M=<M>` |
| `smoke-p` | P | period | debug, 0:30 | `ensemble-final-smoke-p-20261211` | — |
| `p-only` | P | period | regular, 1:00 | `ensemble-final-ponly-20261211` | `smoke-p PASS M=<M>` |
| `submit-p` | m5–m7g and P | final-members + period | regular, 1:00 | `ensemble-final-p-20261211` | both lines |

- Job prefixes are `enspilotf*`, so pilot-c's squeue gate, which refuses any queued `enspilot*` job, covers them.
- The P stage receipt is committed (below), so every mode has its tables. Without a committed receipt the P modes'
  tables are empty strings and they STOP at login (`Separable.test_p_modes_stop_without_a_receipt`).

**Use `p-only` if `submit` has already passed** (the director), not `submit-p`, which reruns m5–m7g.

**Same-M rule (pilot-c's).** A submit needs its smoke(s) at the SAME M. The receipt landed before any smoke ran, so
every mode runs at the M of this package's final commit. A smoke that must be re-run at a new M needs a fresh PW,
which takes a regenerated package, as pilot-c's re-smoke did (each mode's PW is refused once it exists).

## P, the run-period member (R2)

- **The route.** P runs `ensemble_data.py --writer s5p_numerics`.
  - Its class is not a flag. The frozen roster row gives it: `RELEASE-MANIFEST.tsv:334`, C_PL,5D, `573effcb…`,
    95,555 B.
  - Its producer argv is the child argv that `fd_ct_period_inputs.run_unfold` itself builds. `make_final_c.py`
    loads that module from the 5B deploy's blob (`2c960659`), parses the step row
    `fd/receipts-ct/5b/5b-inputs-steps.tsv:6` with its own `build_args`, and reads HEAD's `check_ALL.json`. Only the
    function's process and file effects are stubbed.
  - The argv then gets two changes: the receipt's two inputs are re-pointed to the staged copies, and `--out` becomes
    `$OUT/product`. The generator refuses unless the result equals, token for token, HEAD's B-roster literal child
    line (`drafts/B-roster.txt:27`) so re-pointed; the test checks the same against the spec's literal paths.
- **Its inputs and reference** are staged beside each other in a fresh `ensemble-stage-20261208/inputs-periods`
  (`PERIOD-STAGE-SPEC.md`, `44ac9a21…`).
  - cov2d staged them under the director's GO DIR-GO-PERIODSTAGE-20261210 (22:35:57Z). The receipt is
    `period-stage-20261210/run-20261210T223530Z/RECEIPT.txt` (`e9875c58…`), merged here from
    `run/period-stage-20261210` @ `ab9fc716` on the director's instruction.
  - The generator reads the receipt only as HEAD's blob. It refuses an untracked or modified working copy, and any
    blob other than the pinned `e9875c58…`. The login's SUMS binds the receipt, so the clone at M must carry it.
  - The wrapper refuses reads outside its allowed roots, and `--reference` counts as a read. So the reference is
    staged with the inputs, not fetched to `refs/`.
- **The generator's other refusals.** It refuses P unless:
  - the receipt's three staged digests are the spec's;
  - the argv's input pins equal the reference META's (C-PINS);
  - every `*.py` code digest in META hashes so at `2c960659` (ten files);
  - the wrapper's make-table code pins (`s5e_trace.py`, `s5p_stage1_inspect.py`, `xsec_nd.py`, against HEAD's
    `ess_capture.CODE_SHA`) hold at `2c960659`. They do, as they do at the carrier's and m1's producers.
- **Its table entry** is its own table step, made from P's argv at producer `2c960659`.
  - The kinematics table follows the input npz, and `lat_ALL.npz` is not m1's `of_inputs_5d.npz`.

## Cost (EST)

Measured basis, pilot-c's submit (job 62947820, sacct): m5 458 s, m6 367 s, m7 792 s, the table step 18 s.

- **`submit`:** wave 2 is {m5, m6, m7}, wave 3 is {m7b, m7g}. That is about 1,620 s a pass, assuming m7b and m7g take
  about m7's 792 s.
- **`submit-p`:** P joins wave 2 (4 lanes). Assumed about m1's 770 s, the same input size; this is an assumption,
  not a measurement.
- **Margin:** TL 1:00 is about 2.2× either.
- **Charge:** the reservation is 2 × 1 node × 1 h = 2.0 GPU node-h. The expected charge is about 0.95 GPU node-h.
- **Smokes:** each smoke is one wave of at most about 800 s under debug's TL 0:30, reserving 1.0 GPU node-h.
- **The cap gate:** pilot-c's, unchanged. The reservation must be at most half the m3246_g balance (iris).

## Gates

These are pilot-c's, unchanged, in the order its README gives. Additions:
- the five-root input check at login;
- a submit's smoke-pass lines;
- the P modes' STOP without a receipt.

The preflight `lstat`s every read of every attempt before any sbatch. That includes m7g's `genie_mec.json` and
m5's `rho-genie_cv-F.npz`, which §6 asks to be checked before the submit. The wrappers then check their sha256 at
run time.

## Evidence (this directory)

| file | what |
|---|---|
| `check.txt` | `make_final_c.py --check`: OK |
| `tests.txt` | 32 tests, OK |
| `mutants.txt` | baseline 32 of 32; **31 of 31** mutants killed, each by its named test; the package restored byte for byte, and `--check` OK after |
| `syntax.txt` | `bash -n` on the three scripts; Python 3.9 parses every `.py` |

These ran at the commit that added the read-1 fixes, on a clean tree (named in each file). The tests call git, so
they run in the checkout, not in an archive. Four mutants die by ERROR, not FAIL: each is a refusal raised by design
(`run_pilot_c.load_tables` on a bad roster, or the generator's own refusal under the test's build).

**Off-package change:** `docs/orchestration/verify_receipt_artifacts.py` pins one more bare-token exemption, the
same kind final-members.json and pilot-c's smoke table carry. It is the pair (`tables/smoke-final.json` at
`a179bbdf…`, `.union.npz`): the side-file glob's tail, a cluster product, not a deliverable. File sha256
`1e318d63…`. (P's table carries `product/ensemble-union/*.union.npz`, which the checker resolves by path; it needs
no pin.)
**For the director's approval** with this package.

## Second read 1 (codex-school, gpt-6.2-sol, high, at `f5ae5c9a`, on a packet): BLOCK; what changed

The implementer's restatement. Eleven findings:

- **Fixed:**
  - (4) The receipt was read from the working tree and never bound. It is now HEAD's blob, pinned and bound.
  - (5) The launcher and `check_ALL.json` were read from the working tree. They are now the deploy's and HEAD's
    blobs, and the B-roster anchor is a generator refusal, not only a test.
  - (7) Whether P's table step passes the wrapper's code pins: measured 3 of 3 at `2c960659`, now a refusal.
  - (9) The suite asserted that P was absent. It now follows the receipt's state.
  - (10, in part) The reference test now reads the `--reference` the wrapper is given. The flux and carrier tests
    now die for their stated reason.
  - (11) FLUX and OUTROOT are documented, and a flux row refuses.
- **Overtaken:**
  - (1) A missing fifth root would stop the table step. The stage has since created it.
  - (3) The same-M collision after a late receipt. The receipt landed before any smoke.
- **Inherited from pilot-c's approved gates, unchanged and put to the director:**
  - (2) The smoke-pass line is a committed attestation, not machine-checked evidence.
  - (6) The queue and balance checks hold no lock across concurrent launches (one launch per GO).
  - (8) Workers start with `-B`, not `-I`.
  - (7, rest) A dangling `genie_mec.json` symlink passes `lstat`; the wrapper's sha check stops it at run time.

## Files (sha256)

| file | sha256 |
|---|---|
| `make_final_c.py` | `ca022dd0968a0c61fbaf2e3b26bacf76ac803c1329a1028f682d3b8cc415a1f0` |
| `test_final_c.py` | `7f6f6327d0e849dac8ff445e64bced205dc2a030301bd35dc3e2d6518f6cbd3e` |
| `mutants_final_c.py` | `90f9601a1989b8aab25083979174892ea0d037a6776f9e4460c12c74c0857e0e` |
| `check_input_roots_f.py` | `a5a78fd207b2629602591b300d217bde6217ed52cb90e456e10fc3a272280f21` |
| `login_f.sh` | `0a02608da1f1a4ae8955980cdbd95ce3e4afdcefb3485e1f3c7dda7d0c61f139` |
| `fetch_f.sh` | `16d7078d57f1f7774a17d0b6f79a92751eed3a5e642bf67af8fa5aa3d7f16f80` |
| `connect_f.sh` (the launcher the GO names) | `197c31a1d9f92d4b922e8a31ea966ff894aa78f02d768b9823c2a74eeacbae68` |
| `tables/carrier-members.json` | `736dec9d45632bb533323670491d7dd8dec60456268781c69f2a077971cb423a` |
| `tables/smoke-final.json` | `a179bbdf124afddcb44a505f34a2d7abc834fe3a69183c77142b2ec5dcbe0dbf` |
| `tables/period-members.json` | `fdedfe2e6fc290b9aabee68eb812f187908024a703bc1f844462b52e2c0f9c68` |
| `tables/attempts/mP/argv.json` | `a782092341ce648482a9199c06a0a25d2d610c8c210403ea7f5ec35bc0be3420` |
| `PERIOD-STAGE-SPEC.md` | `44ac9a21b74fe01681287580e51918ef00cd0c9c10e6f49c39767957725f85a9` |
| `period-stage-20261210/run-20261210T223530Z/RECEIPT.txt` (cov2d's) | `e9875c582df5a9946ed15ab67d2725a99601b33f07a5a50fdbde573a7e327d6d` |

## Commands (laptop, from this directory, on the director's GO for the launcher's sha and the mode)

    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> smoke <M> [--check-only]
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> fetch smoke
    # commit the fetch and the line "smoke PASS M=<M>" in smoke-pass.txt, then:
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> submit <M>
    # P: the same with smoke-p ("smoke-p PASS M=<M>"), then p-only; or, both smokes passed, submit-p

## Open

- A delta read of the read-1 fixes (codex-school, gpt-6.2-sol, high).
- C-COMPLETE on this job's roster, and the class validation it feeds: the reference-free leg (§6) is not part of this
  package.
