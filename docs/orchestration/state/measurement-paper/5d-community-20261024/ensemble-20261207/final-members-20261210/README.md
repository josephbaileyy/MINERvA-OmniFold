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
| `check_presubmit_f.py` | new (hand-written, bound in the login's SUMS) | after the preflight, before any sbatch: every declared `--input-root` a directory, every read of a scheduled attempt a regular file, each outside the cov2d fence as declared and as resolved |
| `check_smoke_receipt_f.py` | new (hand-written, pinned by sha256 in the launcher) | a submit's smoke gate, per kind: binds the cited fetch receipt to that kind's two jobs at M (Gates) |
| `check_reval.py` | from F0's re-validation package; its two pins filled by the generator | the re-validation's pass rule; a submit in mode `submit-r` runs it on `smoke-r`'s committed fetch receipt |
| `deploy-exact-patterns.tsv`, `deploy-exact-needs.tsv` | written by `../sparse-deploy-20261220/make_exact_copy.py` | `smoke-r`'s and `submit-r`'s copy: its patterns, and every file it must hold (below) |
| `login_f.sh` | pilot-c `login_c.sh` | the modes; the tables; the five-root check; producer clones also for each table entry's commit (a guard: m6 already runs at the carrier's producer); the bound heredoc, which now also binds the stage receipt; `FLUX_SCHEDULED=0` in place of pilot-c's per-mode flag (no row of this job schedules the flux addendum, and the generator refuses one that does); `submit-p`'s STOP once `submit` has run; the `check_presubmit_f.py` call after the preflight; the SPARSE deploy (below) |
| `fetch_f.sh` | pilot-c `fetch_c.sh` | the kinds' PWs |
| `connect_f.sh` | pilot-c `connect_c.sh` | the modes; the smoke gate, now machine-checked against each smoke's committed fetch receipt (below); the blinding scan's table dirs; `OUTROOT=/Users/josephbailey/lr-data/ensemble-final`, where the launcher writes its evidence |

## Modes

| mode | roster | tables | QOS, TL | PW under `/pscratch/sd/j/josephrb/` | needs in `smoke-pass.txt` |
|---|---|---|---|---|---|
| `smoke` | m5, m6, m7g (1 wave) | smoke-final + carrier | debug, 0:30 | `ensemble-final-smoke-20261211` | — |
| `submit` | m5, m6, m7, m7b, m7g | final-members + carrier | regular, 1:00 | `ensemble-final-20261211` | `smoke PASS M=<M>` |
| `smoke-p` | P | period | debug, 0:30 | `ensemble-final-smoke-p-20261211` | — |
| `p-only` | P | period | regular, 1:00 | `ensemble-final-ponly-20261211` | `smoke-p PASS M=<M>` |
| `submit-p` | m5–m7g and P | final-members + period | regular, 1:00 | `ensemble-final-p-20261211` | both lines |
| `smoke-r` | m5, m6, m7, m4e (1 wave) | reval-members + carrier | debug, 0:30 | `ensemble-final-smoke-reval-20261220` | — |
| `submit-r` | m5, m6, m7, m4e | reval-members + carrier | regular, 1:00 | `ensemble-final-reval-20261220` | `smoke-r PASS M=<M>` |

- Job prefixes are `enspilotf*`, so pilot-c's squeue gate, which refuses any queued `enspilot*` job, covers them.
- The P stage receipt is committed (below), so every mode has its tables. Without a committed receipt the P modes'
  tables are empty strings and they STOP at login (`Separable.test_p_modes_stop_without_a_receipt`).

**The re-validation modes, `smoke-r` and `submit-r` (ibu-chi, DIR-RULING-F0-SAMECODE-REF-1220 (i), 2026-12-20).**
- **Why.** C-SAMECODE per writer needs each F0 writer's PASSING 135 validation at the code the F0 members ran
  (ENSEMBLE-DECLARATION.md :153: "Any other sha is refused"). This pilot's m5, m6 and m7 recorded
  ens_capture.py `fde4651f…`, but F0's 222 members ran `5bd80211…`, the LL5D re-smoke 3 O_NOATIME fix
  (`BOUND_MOVED`, below). The director ruled there is no substitution: re-validate.
- **What.** m5 (s5p_nullexp), m6 (s5n_pseudo) and m7 (pvl_unfold), final-members.json's rows unchanged, in
  `tables/reval-members.json`, with the carrier. The PWs are fresh, and `submit-r` needs `smoke-r PASS` at the same M,
  and `check_reval.py` must pass on that run's receipt.
- **Code.** Launched at an M whose eight code-set files equal F0's. At main 84e664d7 they are byte-identical to
  7ceea281, F0 R2's C: ens_capture 5bd80211, ensemble_common 6ea6b9fe, ensemble_data cbf4d99c, ess_capture 4755681f,
  evw5d f6f5bbb5, ens_s5p_nullexp c18af2de, ens_s5n_pseudo 313e8dcd, ens_pvl_unfold 4acaf5d7.
- **Ran.** `smoke-r`: `smoke-r-run/README.md`. `submit-r`, 2026-12-27: launch `submit-r-run/submit-r-20261227T040846Z`,
  jobs 63988577 (main) and 63988579 (repeat), both COMPLETED 0:0; fetch `submit-r-run/fetch-20261227T085234Z`;
  `check_reval.py` PASS on its `s.out.txt`. m5 has no committed reference identity, as the PASS line says.
- **Then.** The PASS run records give `f0-class-verify-20261219/samecode-validation.json` (writer -> role -> code
  set) and its pin (`make_samecode.py` there), and F0 R3 runs on a new GO. The GO, token and cov2d window for each run come first.

## The exact copy of `smoke-r` and `submit-r` (the director, 2026-12-24)

These two modes don't copy whole folders. They copy exact file patterns, with a cap of their own: 2,033 files and folders
(1,694 measured, +20%). At main 81058456 the copy has 1,767. The other modes keep the folders and the cap below.

- **The lists.** `../sparse-deploy-20261220/make_exact_copy.py` derives both from git: `deploy-exact-patterns.tsv` (27 rows)
  and `deploy-exact-needs.tsv` (155 rows). It refuses an import it can't place. The login binds both files.
- **In the login, before the presubmit and any job:** each of the five copies has exactly its patterns, every needed file is
  a regular file in its copy, and the count is under the cap. A missing file stops the login, which names it.
- **Files whose absence the run would treat as normal.** All 132 such places in the code are judged one by one in
  `../f0-reval-copy-20261224/VERDICTS.tsv`. Two concern files of the copy; the generator refuses a list without them.
- **`submit-r` waits for `smoke-r`'s result.** The launcher runs `check_reval.py` on the committed receipt. A run that ended
  well but didn't reproduce the reference is refused.
- **The launcher** refuses while the fleet's NERSC stop file exists.

After a change to a bound file or a table: `git add`, `make_final_c.py`, `git add`, `make_exact_copy.py`, `git add`,
`make_final_c.py`, until both `--check` are clean. `make_final_c.py` needs a python with numpy.

**Tests.** `ExactCopy` and `SmokeGate` in `test_final_c.py`; `ExactCopy` in `../sparse-deploy-20261220/test_sparse_deploy.py`;
`../sparse-deploy-20261220/trace_exact_copy.py` runs the code in a real copy of this kind and lists every file it looks for.

## Sparse deploy (ibu-chi, DIR-RULING-F0-REVAL-INODES-1220 (B), 2026-12-20)

**Why.** pscratch inodes are the binding quota. The full deploy (a full clone plus a full worktree per producer) was
83,069 inodes at M for `smoke-r`, and login_f had no cap. The design is DIR-OK-SPARSE-DEPLOY-DESIGN-1220's, as
arrays-a's login has it (`../sparse-deploy-20261220/README.md`).

**What `make_final_c.sparse_login` changes in login_f.sh** (this package's login only; make_ms, which reuses
`login_src`, keeps its full clone):
- a `git --version` gate: 2.36 or later, else STOP before the clone;
- the CONE blocks, the exact bytes of `deploy-cone-wrapper.txt` and `deploy-cone-producer.txt`, both bound in SUMS;
- `git clone --no-checkout`, then `sparse-checkout set --cone --no-sparse-index --stdin` with the wrapper cone, then
  the checkout; `sparse-checkout list` must equal the cone and `index.sparse` be `false`;
- after the bound check, `cmp` of each CONE block against the clone's committed cone file;
- each producer worktree `--no-checkout`, with its OWN cone (the producer cone) set before its checkout, and the
  same list/index.sparse check;
- `find "$DD" -xdev | wc -l` at most `DEPLOY_INODE_CAP`, after the producers and before the presubmit, the preflight
  and any sbatch.

**The cones** (each the smallest that holds what `sparse_deploy.required("final-wrapper")` and
`producer_required(rev, "final")` derive):
- wrapper: this package, pilot-20261208, pilot-c-20261209, repilot-lr-20261209/tables, the carrier's two staging
  receipt dirs, the fence's dir (fd/rpd-reco/p0e1-20261126), release-finegrid-20261207 (ens_capture.RELEASE, read by
  C-NOREF), fd/with-cpl/data-product (ess_capture.REPO's `dp`), docs/orchestration/state/s5p/ratios/nullsF (m4e's
  `--hypothesis {W}/...`, F0's base: DIR-RULING-M4E-HYPOTHESIS-ROOT-1220), nd-unfolding and 2d-unfolding;
- producer: nd-unfolding and 2d-unfolding (ens_capture.producer_first walks them whole), and
  docs/orchestration/state/s5p/ratios/nullsF (m5's `--hypothesis {PROD}/...`, read by C-INPUT).

**The cap.** 38000 = the worst mode, `submit-p` at 28477 inodes, + 30% (37020), rounded up to the thousand. Measured
at e632fa10 by `sparse_deploy.py measure` (`../sparse-deploy-20261220/receipts/measure-e632fa108f1501cd9ea218a08dde4f064e5891bd.txt`):

| mode | deploy | wrapper | producers |
|---|---|---|---|
| `submit`, `smoke` | 20700 | 9088 | 4f5a613f 2049, abdc88c5 1983, ee299e10 7579 |
| `submit-p` | 28477 | 9098 | 2c960659 7767, 4f5a613f 2049, abdc88c5 1983, ee299e10 7579 |
| `p-only`, `smoke-p` | 16836 | 9068 | 2c960659 7767 |
| `submit-r`, `smoke-r` (by folders, until 2026-12-24) | 22730 | 9098 | 4f5a613f 2049, 66cf3129 2020, abdc88c5 1983, ee299e10 7579 |

**Tests.** `SparseDeploy` in `test_final_c.py` runs the WHOLE login in mode `smoke` with real git against a shared
bare clone (M = HEAD), fake Slurm, iris and lfs binaries, and a PYL shim that stubs the three steps that read
pscratch or HPSS. The deploy passes under the cap and reaches sbatch, and every clone and worktree is
`--no-checkout`. It STOPs before the presubmit and any sbatch on each of: a cap under the count; an empty CONE block;
a CONE block that is not the committed cone; a sparse index; a producer given the wrapper's cone; a git older than
2.36 or unreadable. The cone derivation's T1-T3 and budget are in `../sparse-deploy-20261220/test_sparse_deploy.py`.
Mutants: six in `mutants_final_c.py`, plus `cone-final-wrapper-drop-release` and `t1-joined-literals-dropped` in
`mutants_sparse.py`.

**Use `p-only` if `submit` has already passed** (the director), not `submit-p`, which would rerun m5–m7g: the login
refuses `submit-p` once `submit`'s PW exists.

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

These are pilot-c's, unchanged, in the order its README gives, with these changes:
- the five-root input check at login;
- **the smoke gate, machine-checked** (the director's ruling on read 1, finding 2; delta reads 2 to 5). The launcher
  resolves HEAD once. For each smoke kind a submit needs, it runs `check_smoke_receipt_f.py` (pinned by sha256) on
  that one commit, with the kind's job prefix, PW, roster and committed tables; the working tree is not read. HEAD's
  `smoke-pass.txt` must hold exactly one line
  `<kind> PASS M=<M> RECEIPT=<repo path of the smoke's fetch s.out> SHA256=<its sha256>`, and the cited receipt
  must be a blob with that sha256. The receipt is parsed in `fetch_f.sh`'s order, each `== FILE … bytes=<n>`
  section read as exactly `<n>` bytes:
  1. the host line, then `main job <id>` and `repeat job <id>`, two distinct ids;
  2. `== sacct <main>,<repeat>`, sacct's column header, then only rows of ten fields belonging to the two jobs or
     their steps, every one `COMPLETED|0:0` except `.extern`, which can lag (earlier receipts show it RUNNING and
     CANCELLED). Each job has exactly one top-level row, `<id>|<prefix>_<pass>|…`;
  3. the leading FILE sections, which must hold both job logs, both `pilot-run.json` and `c-repeat.json`; then the
     per-attempt FILE and TAIL sections, whose text is free;
  4. one `== MANIFEST` header (a last TAIL without a final newline runs into it), one row per path, then the last
     line `end=… rc=0`. `fetch_f.sh`'s `fail()` sets rc 3, so rc 0 means it printed no `FETCH-ERROR`.

  Every FILE section is under the PW, appears once, re-hashes to its sha256, and has that sha256 and size in the
  MANIFEST. Each log opens with its own job's `job=<id> pass=<pass>` line. Its second line, and its only head line,
  is `wrapper head=<M> porcelain=[]`. Its wave tokens are exactly the roster, each `<attempt>=rc0`. It has
  `pilot <pass>: PASS`, one `run_pilot rc=0` line, and no FAIL verdict; the repeat's log also has `C-REPEAT PASS`.
  Each `pilot-run.json` records its pass and job, `pass_all` true (the boolean), the kind's tables as deployed,
  and exactly the roster, each attempt at rc 0 with verdict PASS. `c-repeat.json` records pass true, and each
  attempt pass true for the two jobs with steps exactly `[[0, "PASS"], [0, "PASS"]]` (`false` or `0.0` is not 0). The checker prints the two job ids, and the
  launcher refuses a job that serves two kinds.

  Positive control on real data: pilot-c's re-smoke 2 fetch (`pilot-c-run-20261209/re2fetch-20261210T051040Z/s.out`)
  passes with pilot-c's prefix, PW, roster, M and its two tables. It refuses with a short roster or one table
  missing. Commit the fetch's bytes unchanged: a receipt converted to CRLF refuses. The check cannot tell a genuine
  fetch from a consistent fabrication; a human commits the receipt unread, as the ruling provides. The check runs
  on the laptop, where HEAD carries the receipt, not in the login, which clones M, which predates the smoke. The
  director accepted that placement on 2026-12-11;
- the P modes' STOP without a receipt, and `submit-p`'s STOP once `submit` has run;
- `check_presubmit_f.py` before the preflight (delta reads 1 to 6). It runs first because the preflight `lstat`s
  reads fenced only by their declared spelling. The runner only `lstat`s unreceipted reads, and
  its fence compares the declared spelling. So the login also requires, for the mode's tables and roster:
  - every read of a scheduled attempt is a regular file after following links: m7g's `genie_mec.json` (§6's
    `stat` before the submit), m5's `rho-genie_cv-F.npz`, and the rest. A dangling link fails;
  - every declared `--input-root`, in either the `--input-root PATH` or the `--input-root=PATH` form, is a
    directory;
  - each of those paths lies outside the cov2d fence, both as declared and as resolved. The fence is the job's one
    `fence` entry, read through the runner's own `fence_roots` and `fenced`, so the script names no protected path.
    Each fence root counts both as spelled and as resolved.

  Alias spellings outside the fence pass, as the wrapper accepts them. The wrappers resolve, fence and hash what
  they open.

## Evidence (this directory)

| file | what |
|---|---|
| `check.txt` | `make_final_c.py --check`: OK |
| `tests.txt` | 94 tests, OK, 1 skipped on macOS (the case-sensitive membership test; it runs on the VM) (at `eb572c61`) |
| `mutants.txt` | baseline 94 of 94; **135 of 135** mutants killed, each by its named test; the package restored byte for byte, and `--check` OK after (at `6b7f6a6d`) |
| `vm-gnu.txt` | the fetch tests on the hub VM with the real GNU tools (`FETCH_TEST_REQUIRE_GNU=1`; GNU sed and coreutils for the wrappers). The last run: `FetchFailClosed`, `FetchRealPLayout`, `FetchTails`, `DerivedDiffs`, 44 of 44, 0 skipped, under bash 5.2.15, findutils 4.9.0, coreutils 9.1 (at `6b7f6a6d`); runs 1-5 are the earlier revisions |
| `syntax.txt` | `bash -n` on the three scripts; Python 3.9 parses every `.py` |

These ran at the commit that merged main, on a clean tree (named in each file). The tests call git, so
they run in the checkout, not in an archive. Four mutants die by ERROR, not FAIL: each is a refusal raised by design
(`run_pilot_c.load_tables` on a bad roster, or the generator's own refusal under the test's build). One more,
"a MANIFEST row prints a control character", is labelled ERROR only because the runner labels FAIL on exactly
`failures=1` and its test fails in four subtests. Re-run in a scratch worktree at `1ce482a8`, it gives
`FAILED (failures=4)`: assertion failures, with no error.

**Off-package change:** `docs/orchestration/verify_receipt_artifacts.py` pins one more bare-token exemption, the
same kind final-members.json and pilot-c's smoke table carry. It is the pair (`tables/smoke-final.json` at
`a179bbdf…`, `.union.npz`): the side-file glob's tail, a cluster product, not a deliverable. File sha256
`1e318d633069bc622563a16fb41766af9337d5f267fad92ff1bb03750a110b1f`. **APPROVED by the director (2026-12-10).** (P's
table carries `product/ensemble-union/*.union.npz`, which the checker resolves by path; it needs no pin.)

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
- **Put to the director:**
  - (2) The smoke-pass line was a committed attestation only. NOT accepted: it is now machine-checked (Gates).
  - (6) The queue and balance checks hold no lock across concurrent launches. ACCEPTED as pilot-c's: one launch
    per GO, and the GO names one mode.
  - (8) Workers start with `-B`, not `-I`. ACCEPTED as pilot-c's: the validated reference ran so, and a change would
    break parity.
  - (7, rest) A dangling `genie_mec.json` link passed `lstat`. Fixed after the delta read (below).

## Delta read 1 (codex-school, gpt-6.2-sol, high, over `f5ae5c9a..f58b6d70`): FIX-BEFORE-SUBMIT; what changed

The implementer's restatement. The reader reproduced P's JSON byte for byte from the packet's inputs, loaded all five
rosters with the runner, and matched the argv, the staged rows and the ten code digests. Seven findings:

- **Fixed:**
  - (1) HEAD's step row and B-roster line could drift together. Both texts are now pinned by digest. P's
    `--config`, `--iters`, `--construction`, `--estimator-seed` and `--threads` must equal the reference META's.
  - (3) m7g's `genie_mec.json` gets §6's `stat`, with links refused, in `check_presubmit_f.py`.
  - (4) The carrier's fifth root could be absent at launch. The presubmit check refuses a missing or linked root
    before any sbatch.
  - (5) `submit-p` after `submit` reran m5–m7g. The login refuses it.
- **Not changed:**
  - (2) An argv changed between the preflight and the table worker. This is inherited: the clone at M is checked
    against SUMS at login and for `porcelain=[]` at each pass's start, and a change needs the clone edited mid-job.
  - (6) The pre-stage baseline. The receipt is committed, so that state cannot recur here.
    `Separable.test_p_modes_stop_without_a_receipt` builds it.
  - (7) Flux by the gate label only. m5 reads every bank column, `Flux_*` included, so a token rule would refuse
    m5. No row of this job is a flux member (the director's rosters).

## Files (sha256)

| file | sha256 |
|---|---|
| `make_final_c.py` | `efa8a4e29d01b7baa7ede8c47d66d8a88aeffba381ed94333cb686c5184c3c8b` |
| `test_final_c.py` | `b16c42b8fe3e48f479de36039e0cd19a64a4db9988a436758f0278ba5d788cee` |
| `mutants_final_c.py` | `5a35974f3a054febebaf75f05162c1adcf93625f4dd2dd3ab4f332ed3a2ff45b` |
| `check_input_roots_f.py` | `a5a78fd207b2629602591b300d217bde6217ed52cb90e456e10fc3a272280f21` |
| `check_presubmit_f.py` | `8b6b84c2331f352fede358a1fed3610c2c985318979e94c7bff41f6b74b8a77a` |
| `check_smoke_receipt_f.py` | `b3963fcdbed64a2e77a30fd68c48d333c6dd1cf9c2dbbad510bcbe6cac08ccf7` |
| `login_f.sh` | `c74f6a6e78a3372a3856718cda8cb773e874f6d06323dfafffee75840c3aa453` |
| `fetch_f.sh` | `1e469e5a850ce663130bc417274b62cd1ef50957eddb6a5704c081c847878c70` |
| `connect_f.sh` (the launcher the GO names) | `442fb1599809720b4cba0741bacbfb8bb3e46229323fef8b6b66fe4197e53fac` |
| `deploy-cone-wrapper.txt` | `dcc8615f64f9f5e7f8bb55798decbebd82ea1a56f7ffef41a01faaa4ac3523a7` |
| `deploy-cone-producer.txt` | `2e327f4372069d8f28612663a4f6ee9ee1498e419fab59851d7acb7eb0f6942f` |
| `deploy-exact-patterns.tsv` | `4f6376ccbdd38b0d87f26a8aa4a5e9e2c36531ead4b17c8602aae727d08188a9` |
| `deploy-exact-needs.tsv` | `aaf2920ae4f64f2093b78c73f5eadbadea9faa1565aaccc542578df2a550907f` |
| `check_reval.py` | `5303cb43db5f5daf38cb9e6558780e3a31b5f2f23089b1e8d9a9686d86f69101` |
| `test_check_reval.py` | `551ba39a50a592778033e56e5d860bf13cc6bfe8d72140acf6b45c9b243caf19` |
| `tables/carrier-members.json` | `736dec9d45632bb533323670491d7dd8dec60456268781c69f2a077971cb423a` |
| `tables/smoke-final.json` | `a179bbdf124afddcb44a505f34a2d7abc834fe3a69183c77142b2ec5dcbe0dbf` |
| `tables/period-members.json` | `fdedfe2e6fc290b9aabee68eb812f187908024a703bc1f844462b52e2c0f9c68` |
| `tables/attempts/mP/argv.json` | `a782092341ce648482a9199c06a0a25d2d610c8c210403ea7f5ec35bc0be3420` |
| `PERIOD-STAGE-SPEC.md` | `44ac9a21b74fe01681287580e51918ef00cd0c9c10e6f49c39767957725f85a9` |
| `period-stage-20261210/run-20261210T223530Z/RECEIPT.txt` (cov2d's) | `e9875c582df5a9946ed15ab67d2725a99601b33f07a5a50fdbde573a7e327d6d` |

## Delta read 2 (codex-school, gpt-6.2-sol, high, over `f58b6d70..92ae87eb`): BLOCK; what changed

The implementer's restatement. Seven findings:

- **Fixed:**
  - (1, BLOCKER) The smoke gate grepped across the whole receipt, so loose verdict lines, a repeat at another M,
    or one blob serving both kinds could pass. `check_smoke_receipt_f.py` now binds each verdict to its job (Gates).
    Every way the reader got past the gate is now a refusal case in
    `SmokeGate.test_the_receipt_binds_each_verdict_to_its_job`. The parser passes pilot-c's real receipt.
  - (2) The presubmit's realpath equality could refuse alias spellings, which the wrapper accepts. Now only the leaf
    must not be a link, and roots must be directories.
  - (4) `submit-p`'s STOP said "submit has run" when only its PW existed. It now says exactly that, and names
    p-only or a regeneration. Refusing on the PW stays deliberate: it costs no compute, and the director names the
    mode in each GO.
- **Not changed** (the reader judged (5) to (7) deferrable):
  - (3) The carrier declares the fifth root. It exists, and the presubmit stops before any allocation if it ever
    does not.
  - (5) The argv re-read: as for delta read 1 (2).
  - (6) Pre-stage coverage.
  - (7) Flux by label.

## Delta read 3 (codex-school, gpt-6.2-sol, high, over `92ae87eb..9f6312ba`): BLOCK; what changed

The implementer's restatement. Six findings:

- (1, BLOCKER) Job ids and accounting were matched anywhere in the receipt, so a TAIL could supply them. Fixed:
  ids come only from the header lines, rows only from the sacct section, exactly one top-level row per id.
- (2, BLOCKER) A clean head line could be appended to a log at another M. The run records were not read, and a
  token like `m5=rc1=rc0` passed. Fixed: the head is the log's second line and its only one, both records are
  checked, and wave tokens must be exactly `<attempt>=rc0`.
- (3) Payload text could become framing or a fetch error. Fixed: FILE sections are read by their byte counts.
- (4) The presubmit refused a leaf alias to a regular file, and did not fence resolved paths. Fixed: the alias
  passes, and each path is fenced as declared and as resolved, through the runner's functions.
- (5) `submit-p`'s STOP advised p-only on the PW's existence alone. Fixed: the STOP no longer advises.
- (6) HEAD was resolved once per kind. Fixed: once for the whole gate.

## Delta read 4 (codex-school, gpt-6.2-sol, high, over `9f6312ba..31adb58d`): cut off; what changed

The read printed its probe results, then stopped on the provider's content filter before writing a verdict. The
implementer's restatement of those results:

- The run records were read only in part. `pass_all: 1` passed, because `1 == True` in Python. A failed attempt
  inside `pilot-run.json` or `c-repeat.json`, a C-REPEAT for other jobs, and a run on other tables all passed.
  Fixed: all four refuse.
- The sacct section was not bounded. A second `== sacct` line could hide a FAILED row, a FILE section could split
  the rows, and a row could have four fields. Fixed: the receipt is parsed in `fetch_f.sh`'s order.
- The MANIFEST was not read. Fixed: every FILE section needs its own MANIFEST row, with the same sha256 and size.
- A required section could come after a TAIL, or after the end line. Fixed: required sections must be among the
  leading FILE sections, and the end line must be the receipt's last line.
- A TAIL holding non-UTF-8 bytes, or a `FETCH-ERROR`-looking line, was refused. Fixed: TAIL text is free; rc 0
  stands for "no FETCH-ERROR".

## Delta read 5 (codex-school, gpt-6.2-sol, high, over `31adb58d..c465c69b`): BLOCK; what changed

The implementer's restatement. Five findings:

- **Fixed:**
  - (1, BLOCKER) Two receipts, each consistent, could reuse the same two jobs for both kinds. The checker now
    prints its job ids, and the launcher refuses a job that serves two kinds.
  - (2, BLOCKER) A FAILED step row in sacct, or a C-REPEAT step at STOP, passed. Every sacct row must now be
    `COMPLETED|0:0`; pilot-c's real passing smoke has all its step rows so. Each C-REPEAT attempt's steps must be
    `[[0, "PASS"], [0, "PASS"]]`.
  - (3, part) A last TAIL without a final newline runs into the MANIFEST header; that receipt was refused, and now
    passes. A path listed twice in the MANIFEST now refuses.
  - (4) A fence root that is itself an alias, and `--input-root=PATH`, were not handled. Both are now.
  - (5) `submit-p`'s STOP now prints the recorded job ids (or none), and leaves the choice to the director's GO.
- **Not changed:**
  - (3, rest) A TAIL line that is a literal, well-formed FILE header still frames. The final kinds' jobs print no
    such line.
  - A `FETCH-ERROR` line inside the TAIL region with rc 0 cannot come from `fetch_f.sh`, whose `fail()` sets rc 3.
  - `p-only` is not made to depend on a verified same-M completion: the director names the mode in each GO.

## Delta read 6 (codex-school, gpt-6.2-sol, high, over `c465c69b..08151451`): FIX-BEFORE-SUBMIT; what changed

The implementer's restatement. The reader classed each finding by whether an unedited fetch could hit it:

- **Fixed:**
  - (1, a real fetch) An `.extern` step row that lags the job refused the receipt. `.extern` is now exempt from
    the COMPLETED rule; the jobs, `.batch` and the workload steps are not.
  - (3, a real login) The preflight `lstat`s reads before the presubmit fences their resolved spelling. The
    presubmit now runs before the preflight. It still resolves links, which `lstat`s the target.
  - (4, an edited receipt only) A second MANIFEST header now refuses.
  - (5, an edited receipt only) A C-REPEAT step rc of `false` or `0.0` now refuses.
- **Not changed:**
  - (2) A TAIL line that is a literal, well-formed FILE header with a matching byte count still frames. TAIL output
    has no length to frame by. Nothing on the job side prints `== FILE`: only the fetch scripts and the tests do.
  - (4, rest) A `FETCH-ERROR` line inside the TAIL region with rc 0: `fetch_f.sh`'s `fail()` sets rc 3.

## Merging main (2026-12-11, `d613a117`): one bound blob moved

Since the last merge (`e43c6d7b`), main changed one of pilot-c's bound blobs: `nd-unfolding/ensemble/ens_ll5d_lat.py`,
by #2004's C-LAT read-1 fixes (`839f79ba`). The login binds blobs at M, so without the merge a submit would STOP on
"bound blobs differ". After the merge, the generator refused, because it requires each of pilot-c's bound blobs to
be its file in the checkout. `make_final_c.py`'s `BOUND_MOVED` now names that one move, from pilot-c's `4b974887…`
to main's `a9b41ee6…`; any other drift still refuses (`Generator.test_only_the_named_bound_blob_moved`). No
module on the final roster's path imports `ens_ll5d_lat.py`; it is bound only as part of the deployed wrapper. The
login's SUMS changed in that one line.

## Registered ACTIVE in `docs/orchestration/login-pins.txt`

`connect_f.sh` is an ACTIVE entry there, so `check_login_pins.py` holds this login's 40 SUMS pins current at every
commit. A PR that moves a blob this login pins is red until the package is regenerated (`make_final_c.py`, with
any moved pilot-c blob named in `BOUND_MOVED`), or moved to FROZEN with a reason once the job has run.

## The fetch tails every err (the director's (c), 2026-12-11)

tier3-design's launcher inventory found LL5D defect (c) here as well. `fetch_f.sh` tailed `logs/<attempt>.err` only for
attempts whose directory exists. An attempt that stops before making its directory leaves only its `.err`, and that
`.err` was never fetched. This is how the cause of the LL5D data-central failure was lost (ens-build's `ec4d28f0` fixed
the same defect in `fetch_part.sh`).

- **The change.** `make_final_c.py`'s `fetch_src` makes the attempt loop record each name it tails. After the loop,
  every `<pass>/logs/*.err` that was not tailed gets tailed, labelled `(not tailed above)`, with its `.out` if one
  exists. The names are recorded in a plain string rather than inferred from a directory test, so `logs/table.err`
  and similar files are never skipped. A string also works in bash 3.2, which has no associative arrays.
- **Regenerated.** `fetch_f.sh` and `connect_f.sh` (its `SF_SHA`). `login_f.sh` is unchanged: it binds no fetch
  file. No bound blob moved.
- **Tests (`FetchTails`).**
  - The real bash runs the generated fetch on a local PW. The PW holds a never-started attempt's `.err` (with its
    `.out`), an attempt's own `.err`, an `.err` beside the skipped `table/` directory, and the repeat pass's
    never-started `.err`. Each is tailed exactly once.
  - The TAIL sections the real bash printed are then fed through `check_smoke_receipt_f.py`'s parser inside a smoke
    receipt.
  - `DerivedDiffs` allowlists exactly the new lines. Two new mutants revert the change: one drops the loop, the other
    stops the recording.
- **Where production runs.** The jobs stay at M `07d8a932` (#2010), the code that was fenced and smoked. Three things
  are checked at the submit's M argument, not at the laptop's HEAD: the launcher's pins (`connect_f.sh`, REPORT-12),
  the smoke gate (`check_smoke_receipt_f.py`) and `smoke-pass.txt`. The submit is launched from a HEAD that carries
  this change, so its GO names the new `connect_f.sh` sha and M `07d8a932`. Moving the jobs to a new M would need a
  new smoke at that M.

## The fetch fails closed (tier3's F4, 2026-12-11)

tier3's F4 found three fail-opens that `fetch_f.sh` 6d579bb7 inherited from pilot-c. The production fetch was
cleared by a compensating check on its committed OUT (`../final-members-run-20261211/check-fetch-out/`). The director
ruled that the port lands before the fetch's next use. The P member's fetches (smoke-p, p-only) are that next use.

- **The change.** `make_final_c.py`'s `fetch_src` applies a second set of substitutions. Each case below prints a
  `FETCH-ERROR` line (rc 3) instead of passing silently:
  - (1) A pass (`main`, `repeat`), `ensemble-union`, `product` or `product/ensemble-union` path is a link or not a
    directory. Before, the globs missed it silently.
  - (2) A name holds an ASCII control character. It is reported escaped and never printed raw, in FILE headers,
    MANIFEST rows, attempt reports and TAIL headers.
    - The check runs in the C locale whatever the login locale: the laptop check's policy is bytes below 0x20 plus
      0x7f, and `printf %q` then escapes every byte above 0x7e.
    - The MANIFEST reads NUL-ended `find` records `<path>\t<size>`, sorted by `sort -z` in the same order as
      before, and splits each at its last tab.
    - find's and sort's rcs arrive as a last record (`//rc <find> <sort>`) that no relative path can be.
  - (3) `sha256sum` or `stat` fails, or prints no 64-hex digest or no decimal size. Before, an empty field printed
    with rc 0.
  - A FILE section's path holds a symbolic link below PW. Its header, body and MANIFEST row must name one regular
    file. An attempt directory that is a link is reported, not walked.
  - A `tail` fails, or the last-byte probe (`tail -c 1 | od`) fails; its error starts a line.
  - A `.jobid` file is a link, not a regular file, empty (the login's `echo "$id" > file` failed after creating
    it; an ABSENT file is still a partial submit), or not one job id and an optional newline. It is read once,
    through `od` (`$( )` drops a NUL, so `1<NUL>2` read as job 12), and `od`'s status is checked.
  - `logs/` or `logs-table/` is a symbolic link, or a TAIL's own file is one (its text would come from outside PW).
    Only `table/` may be a link.
  - An expected FILE (a `run.json`, `STOP.json`, ...) exists but is not a regular file.
  - A name holds a space: the smoke parser reads paths as `\S+`.
  - A partial `sacct` or `cat` output before a failure: the FETCH-ERROR starts its own line.
- **No section header from log text.** A TAIL line that starts with `==` is printed with a `|` in front, so a
  log line never reads as a FILE or TAIL header. TAIL bodies are never decoded, so no parser changes. The smoke
  parser finds the MANIFEST header by its ending, so a log line carrying that whole header text still counts as
  a second MANIFEST header, and the parser refuses the receipt ("2 MANIFEST headers, not one"): that case fails
  safe, not open (read 5).
  The three committed fetch receipts (pilot-c's submit fetch, final-members' `fetch-20261211T073740Z` and
  `fetch-20261211T094714Z`) have no such line, and no name with a space.
- **A TAIL ends on a newline.** A log whose last line has no newline no longer runs into the next header. A log
  that ends on one gets nothing added.
- **TAILED matches whole names.** Entries are newline-delimited, and no name reaching TAILED holds a control
  character. Before, the `|` delimiter let an attempt named `a|` hide `logs/a.err`.
- **Verdicts are not judged here.** The first build also required every attempt directory to hold a nested
  `RUN-*.json` or `STOP-*.json`. The delta read showed that this is wrong for the next use:
  - P's record is `<attempt>/run.json` (`tables/period-members.json`);
  - an early stop writes `<attempt>/STOP.json`;
  - a wrapper that dies leaves neither (`run_pilot_c.read_record` then gives STOP).

  Every P attempt would have been a false FETCH-ERROR. Defect (1) is closed by the directory checks alone. The
  roster-aware laptop gates judge verdicts.
- **Regenerated.** `fetch_f.sh` and `connect_f.sh` (its `SF_SHA`). `login_f.sh` is unchanged: it binds no fetch
  file. No bound blob moved.
- **Tests (`FetchFailClosed`, 35; one runs only on a case-sensitive file system, the VM's).**
  - The real bash runs the generated fetch on a local PW, behind wrappers for `sha256sum`, `stat`, `find`, `sort`
    and `sacct`. Each wrapper takes only the argv form the fetch uses (anything else exits 99). It fails on demand,
    including a tool that prints a valid-looking value and then exits non-zero. Otherwise it runs the real GNU tool
    when PATH has one. Without one it emulates the GNU form (macOS has no `stat -c`).
  - With `FETCH_TEST_REQUIRE_GNU=1` a wrapper refuses to emulate (exit 98). The VM run sets it, so that run used the
    real GNU tools throughout.
  - A clean PW, a missing pass, and attempts with a top-level `run.json`, a top-level `STOP.json` or no record give
    rc 0. The clean MANIFEST equals an independent walk, has no duplicate rows, comes in bytewise order under
    `LC_ALL=C`, and the laptop-side compensating check passes it.
  - Each defect case gives its FETCH-ERROR and rc 3. No row or header names a bad file raw.
  - `DerivedDiffs` allowlists exactly the changed lines (`FETCH_ERR_LINES`, `FETCH_F4_LINES`).
- **A real P layout (`FetchRealPLayout`; the director asked for it).** The test rebuilds a PW from a committed receipt:
  pilot-c's submit fetch, `../pilot-c-run-20261209/submit-fetch-20261210T093229Z/s.out` (sha256 pinned in the
  test).
  - Every MANIFEST path is planted. FILE sections get their real bytes.
  - The receipt's m1-* attempts have P's layout: a top-level `run.json` with `product/` beside it, and no nested
    RUN or STOP.
  - The new fetch prints no FETCH-ERROR. It prints the same FILE sections with the same digests, and the same
    MANIFEST paths.
  - A mutant that restores the first build's nested-RUN/STOP rule is killed by this test.
- **Mutants (50 new, 135 in all).** Each reverts one fail-closed line, and its named test kills it. The
  missing-rc-record check has one too: the `sort` wrapper can kill its parent shell, the process substitution, before
  the rc record is written.

### The delta read (codex-school2, gpt-6.2-sol, medium; codex-school was out of credits): NO-GO; what changed

| # | finding | disposition |
|---|---|---|
| 1 | a TAIL without a final newline swallows the next header; a failed tail | **fixed**: `tailf` |
| 2 | symbolic links make a FILE section disagree with its MANIFEST row | **fixed**: links on a FILE path, union, pass or attempt directory are FETCH-ERRORs. The production OUT had none: all 40 FILE sections are MANIFEST rows. |
| 3 | a regular file at a pass path; a regular file or a dot-name at an attempt | **fixed** for the pass path. The fetch does not know the roster. A missing or hidden attempt is the roster-aware gates' finding, and a regular file there is a MANIFEST row. |
| 4 | the nested-RUN/STOP rule rejects valid receipts | **fixed**: the rule is withdrawn (see above). Nested `product/ensemble-union/RUN-*.json` stays outside the inherited globs: a new FILE section changes the receipt format, which is not a fail-closed fix. It is listed in the MANIFEST either way. |
| 5 | `|` in an attempt name hides another's TAIL | **fixed**: whole-name match |
| 6 | concurrent writes during the fetch | **not a fetch change**: a fetch runs after its jobs end (its sacct section shows their states). A FILE body is framed by its header's bytes and digest, so the laptop check catches a body that changed mid-read. |
| 7 | the control-name check depends on the locale | **fixed**: C locale, ASCII policy |
| 8 | the failed-tool tests also pass when only the rc checks are removed; no row-order test | **fixed**: valid-value-then-rc-1 fixtures, rc-check mutants, the C-locale order test |

### The HIGH read (codex-school2, gpt-6.2-sol, high, at `cae1ca31`): NO-GO; what changed (rev 3)

The report is in `read-f4-delta2/`. Dispositions:

| # | finding | disposition |
|---|---|---|
| 1 | a TAIL ending in NUL swallows the next header (`$( )` drops the NUL); a failed `tail -c 1` is ignored | **fixed**: `tailf` reads the last byte through `od` and checks the probe's status; a failed `tail -n` puts its FETCH-ERROR on its own line |
| 2 | PW itself a symbolic link: `find` does not descend a link at its start point, so the FILEs print and the MANIFEST is empty | **fixed**: a linked PW is a STOP (rc 2), before any section. PW is a fixed path per mode in the script, so the reader's LF-ended-PW case cannot arise. |
| 3 | a dangling link (or a link to a directory) at a FILE candidate is skipped by `-f` | **fixed**: each FILE candidate is shown when it is a regular file or a link, and `show` reports the link |
| 4 | a linked reserved directory (`table/`) is a false FETCH-ERROR; dot-names; auxiliary paths with a `product` file | **fixed** for the order: the reserved-name skip comes before the link check. **Not changed** for the rest: no roster name starts with `.`, and the fetch does not know the roster; a hidden or auxiliary path stays a MANIFEST row, and the roster-aware laptop gates judge the attempts. |
| 5 | `product/ensemble-union/RUN-*.json` is not a FILE section | **not changed**: no table the launcher passes uses it. Their `record` fields: `ensemble-union/RUN-*` (8 rows, in `repilot-lr-20261209/tables/final-members.json` and `tables/smoke-final.json`), `run.json` (1, `tables/period-members.json`); `tables/carrier-members.json` has no attempts. Such a file is a MANIFEST row either way. |
| 6 | TAIL text can forge a `== FILE` header that a receipt reader trusts | **fixed in rev 5** (read 4 showed the containment argument below was wrong: the smoke checker accepts a forged section). Rev 3's text, kept for the record: **known limitation, reported to the director**: closing it frames or escapes TAIL bodies, which changes the receipt format and the pinned parsers (`check_smoke_receipt_f.py`, the compensating check). A forged header needs a log line written by the job itself, and the smoke gate still requires each FILE section to re-hash to its header's digest and to match a MANIFEST row (Gates). |
| 7 | a NUL in a `.jobid` file makes `$( )` read another job id | **not changed**: the login writes those files from sbatch's own output; a fetch reads them after its jobs end |
| 8 | `xpg_echo` / `nocasematch` from the login break headers and TAILED membership | **fixed**: the fetch turns both off first (`shopt -u xpg_echo nocasematch`); the test turns them on through `BASH_ENV`, which a non-interactive `bash -s` reads in 3.2 and 5.x |
| 9 | test gaps: a linked pass (only the `-L` arm), a linked PW, a NUL-ended TAIL, a failing `tail -c 1` | **fixed**: five new tests and eight new mutants (each revert above). The missing-rc-record case has no mutant (see Mutants). |

### The gap-closure read (codex-school2, gpt-6.2-sol, medium, at `8386cae5`): NO-GO; what changed (rev 4)

The report is in `read-f4-delta3/`. It found three new defects in rev 3, and it judged five of read 2's nine OPEN.

| finding | disposition |
|---|---|
| NEW BLOCKER: `od`'s status is discarded (only `tail -c 1`'s was read) | **fixed**: both statuses of the probe pipeline are checked; an `od` wrapper fails on demand |
| NEW MAJOR: a failed probe after a TAIL without a final newline joins the FETCH-ERROR to its last line | **fixed**: the probe's error is preceded by a newline, as a failed `tail -n` already was |
| NEW MAJOR: rev 3's order lets a linked `logs-table/` (or `logs/`) supply TAILs from outside PW with rc 0 | **fixed**: only `table/` is skipped before the link check; `logs/` and `logs-table/` are reported as links |
| read 2 #1 (failed probe on an unterminated TAIL) | **fixed**, as the second row |
| read 2 #4 (an auxiliary `main/notes/product` regular file gives rc 3) | **not changed**: in the three committed fetch receipts (pilot-c's submit fetch, and final-members' `fetch-20261211T073740Z` and `fetch-20261211T094714Z`), every directory in a pass is an attempt, `logs/`, `logs-table/` or `table/`. A stray directory gives a false FETCH-ERROR, which fails on the safe side: the fetch is re-read, never passed. |
| read 2 #6 (TAIL text forging a FILE header) | **fixed in rev 5**: TAIL lines that start with `==` are prefixed |
| read 2 #7 (a NUL in a `.jobid` file) | **fixed** rather than disposed: the raw bytes are checked before use (`tr -d '0-9\n' \| wc -c`). **Correction (rev 5):** this row said both statuses were read; only `tr`'s was, and the file was read twice. Rev 5 reads it once, through `od`. |
| read 2 #8 (a test of the `main/A` vs `logs/a.err` TAIL membership case) | **partly fixed**: the option reset now comes first, before the kind is matched (`SMOKE-P` under `nocasematch` is a STOP; tested). The membership case cannot be planted portably: on a case-insensitive file system (macOS) `logs/A.err` and `logs/a.err` are one file. The same one-line reset covers both cases, and the `TABLE` case kills the nocasematch mutant. |
| read 2 #9 (a test of a lost rc record) | **fixed**: the `sort` wrapper kills the process substitution before its rc record; test and mutant. The order-test point (a format revert can fail at a wrapper first) is not changed: such a revert still fails the test. |

The real-layout test (`FetchRealPLayout`) now plants the receipt's two `.jobid` files with the job ids the receipt
prints. They re-hash to the receipt's MANIFEST rows (asserted). A placeholder there would now be a FETCH-ERROR.

### The HIGH read of rev 4 (codex-school2, gpt-6.2-sol, high, at `74b04343`, read 4): NO-GO; what changed (rev 5)

The report is in `read-f4-delta4/`. After it, the director ruled (stopping rule E06): read 5 (HIGH, on rev 5) is the
last. A new finding there is fixed with a test and a mutant, with no further read, if it is a fail-open on real
behaviour (real NERSC tools, real outputs, plausible output of our own jobs). It goes to KNOWN_ISSUES if it needs a
hypothetical partial tool failure or adversarial content from a same-account writer.

| # | finding | disposition |
|---|---|---|
| 1 | the job id is read twice; a partial read, a linked `.jobid` or two ids mislead; `wc`'s status is unread | **fixed**: one read through `od`, status checked; a link, a non-regular file or anything but digits and one optional newline is a FETCH-ERROR |
| 2 | a TAIL's own file that is a symbolic link prints outside text with rc 0 | **fixed**: `tailf` refuses a link |
| 3 | an expected record that is not a regular file (a directory at `run.json`) disappears with rc 0 | **fixed**: each FILE candidate that exists is shown, and `show` refuses a non-regular file |
| 4 | a name with a space: printed, but the smoke parser (`\S+`) cannot read it | **fixed**: a space joins the name check |
| 5 | TAIL text forges a FILE section that the smoke checker accepts | **fixed**: a TAIL line that starts with `==` is prefixed with `\|` (the director: a job's own stderr could plausibly hold such a line) |
| 6 | a stray regular `main/notes/product` gives a repeatable false FETCH-ERROR | **known limitation, ACCEPTED by the director (2026-12-11)**: it fails safe. Every directory in a pass of the three committed receipts is an attempt, `logs/`, `logs-table/` or `table/`. |
| 7 | a partial `sacct` or `cat` output runs into its FETCH-ERROR | **fixed**: a newline first |
| disp. | read 2 #8: the case-sensitive membership case can be tested on GNU | **fixed**: a test that runs where the file system keeps `A.err` and `a.err` apart (the VM), skipped on macOS; the `TABLE` case still kills the nocasematch mutant locally |
| disp. | `logs/` has no fixture of its own | **fixed**: the linked-log test covers `logs/` as well |

### The last read (codex-school2, gpt-6.2-sol, high, at `f8fc138a`, read 5): NO-GO on one class (i) finding; what changed (rev 6)

The report is in `read-f4-delta5/`. It found read 4's findings 1-5 and 7 CLOSED and 6 ACCEPTED. Under the stopping
rule, its new findings are classified, and no further read follows:

| new finding | class | disposition |
|---|---|---|
| an existing but empty `.jobid` passes as a partial submit (rc 0) | (i) real: the login's `echo "$id" > file` can fail after creating the file, e.g. on a full scratch quota | **fixed** with a test and a mutant: an existing file must hold one job id; an absent file is still a partial submit (tested both ways) |
| the TAIL-escape mutant dies at the `cat` wrapper (it refused a stdin `cat`), not at the escape assertion | (ii) NIT | **fixed**: the wrapper takes `cat` on stdin, so the mutant reaches the escape assertion |
| the README said no log line can read as a MANIFEST header | (ii) NIT | **fixed** (wording): the smoke parser matches that header by its ending and refuses a second one, which fails safe |

## Commands (laptop, from this directory, on the director's GO for the launcher's sha and the mode)

    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> smoke <M> [--check-only]
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> fetch smoke
    # commit the fetch, then commit smoke-pass.txt with the line
    #   smoke PASS M=<M> RECEIPT=<repo path of that fetch's s.out> SHA256=<its sha256>
    # then:
    ./connect_f.sh <sha256 of connect_f.sh> <cov2d window token> submit <M>
    # P: the same with smoke-p (its own line), then p-only; submit-p is for a job where submit is not used

## Open

- **FIXED here: m4e's `--hypothesis` was not in its producer** (a defect in merged #2452, found by the sparse deploy's
  derivation and caught before any run: GO-F0-REVAL-SMOKER-1220 was suspended, so no NERSC job read it;
  DIR-RULING-M4E-HYPOTHESIS-ROOT-1220). F0 row 4 names `docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json`
  relative to its job's cwd, the wrapper checkout (f0_gates.py:887). #2452's row4() copied m5's
  `{PROD}/<that path>`, and m4e's producer 66cf3129 has no `nullsF/` (only `nullsJ/`). Its option check stripped
  `{PROD}/` before comparing, which hid the change of root. Now row4() compares at F0's resolution base, gives m4e
  `{W}/<that path>` in its cmd and reads (the same bytes, blob 4799a403, digest 8c37f545, at F0's 7ceea281 and here),
  and `ResolutionBase` checks every member of every table, and the live generator's, at its own base.

- #2046: no further read (the director's stopping rule E06: read 5 was the last; its one class (i) finding is fixed
  in rev 6 with a test and a mutant).

- Delta read 2 (codex-school, gpt-6.2-sol, high) over the smoke-gate ruling and the delta-read-1 fixes.
- C-COMPLETE on this job's roster, and the class validation it feeds: the reference-free leg (§6) is not part of this
  package.
