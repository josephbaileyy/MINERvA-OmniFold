# Active-tree compaction and post-publication reorganization

Two different operations share this plan. Do not infer publication completion from active-tree
compaction.

## Evidence boundary now in force

The complete committed pre-compaction tree is frozen at:

`evidence/prepublication-2026-08-20-0b329e8a`

That pushed annotated tag points to `0b329e8ae8482e6334a68faf947fc80ae7265ac9`. A full-tree inventory,
all-ref bundle, ref/worktree/job snapshots, cited-commit reachability report, and fresh-clone recovery
proofs are stored outside the repository at both:

- local: `/Users/josephbailey/local-research/evidence-epochs/prepublication-2026-08-20-0b329e8a/`
- NERSC: `/global/homes/j/josephrb/evidence/repository-epochs/prepublication-2026-08-20-0b329e8a/`

The bundle SHA-256 is `9d4c6806f97781c1da27a45337ad5429c05c43f48346174e41a17b30afa80dc2`.
This is an evidence epoch, not a publication-results tag and not scientific adoption.

## Lane A — active-tree compaction, authorized now

`main` may retain current science, supported reproduction, publication source, active tests, exact
live receipts, compact canonical records, and a searchable historical router. Complete pre-freeze
chronology and terminal campaign machinery may live only at the evidence tag when every removal
family passes the following gate:

1. Enumerate exact paths; do not act on an unresolved glob.
2. Confirm no dirty worktree, live writer, queued job, runtime reader, test, import, hash pin, or
   publication build depends on those paths in `main`.
3. Separate references internal to the removed family from references in surviving files.
4. Prove every path exists at the pushed evidence tag and restore a representative sample with a
   matching digest.
5. Make each surviving reference resolve locally or name the evidence tag and historical path.
6. Keep a compact old-path/identifier discovery route.
7. Run affected lint, tests, dry runs, and all three publication builds from a clean checkout.
8. Verify scientific products and build outputs are unchanged when the family can affect them.
9. Obtain read-only independent review of the family-scoped diff.
10. Record before/after tracked-file, Markdown-file, and Markdown-line counts.

Pre-freeze RUN_LOG text may be replaced at its canonical path by an evidence-tag pointer, final-summary
route, and post-freeze chronology. A cited pre-freeze script may leave `main` under the same gate; its
tag and old path become the citation. Do not leave path-shaped prose that silently resolves to a
different current file.

Compaction commits contain no physics-method change, product promotion, compute launch, history
rewrite, or unrelated refactor. The evidence tag and external bundle are immutable inputs, not targets.

## Protected active surface

Retain unless an exact later review proves otherwise:

- `AGENTS.md`, `CLAUDE.md`, current generated queue/playbook sources and guards;
- `VALIDATION_LEDGER.md`, active `KNOWN_ISSUES.md`, `docs/OPEN_ITEMS.md`, and current claims;
- supported 2D, 3D, scalar N-D, PET, FPS, and standard-P4 source/launch/test paths;
- `docs/analysis-note/` source and build-critical inputs;
- current STATUS files and compact canonical RUN_LOG paths;
- exact receipts read by retained code or governing a live gate;
- cluster-frozen worktrees and outputs used by live job `57266000_0`.

*Superseded 2026-10-07 (see* Lane A closure and A2 *below): the job clause is stale
(`orchestration/LIVE-STATE.md:34` records `57266000_[0-0]` FAILED), and the release surfaces are added.*

The live job executes from `/pscratch/sd/j/josephrb/gate5-data-only-frozen-377c713`; compaction of local
`main` must never rewrite or delete that frozen worktree or its `gate5-do-g2` outputs.

## Lane B — publication-results freeze, later

Create `publication-results-YYYY-MM-DD` only after publication blockers close, required product
summaries and canonical records land, ignored heavy artifacts are fingerprinted and preserved, supported
reproduction passes, and note/primer/paper build from a clean checkout. If science changes after a
candidate tag, review and replace the tag; never relabel this prepublication evidence epoch as final.

## Lane C — layout moves, only after publication freeze

Directory moves and abstractions remain post-publication work. Move one coherent family per commit,
update callers and references together, retain compatibility wrappers for external entry points, and
run family fixtures plus all three document builds. PET and FPS move last. Do not build a universal
dimensional driver or combine distinct masks, resources, defaults, and provenance behind implicit flags.

## Completion criteria

Active-tree compaction is complete only when:

- the tree has at most 950 tracked files, 200 Markdown files, and 45,000 Markdown lines, or a failed
  removal gate demonstrates why the target cannot safely be reached;
  *(numeric targets retired 2026-10-07 under the failed-gate clause; see* Lane A closure and A2 *below)*
- every historical lookup resolves through the evidence tag and old path;
- no supported runtime, test, publication input, or active gate loses a dependency;
- a fresh clone passes the repository checks and all three publication builds;
- independent reviewers approve every removal family;
- the final counts and recovery commands are recorded without promoting a scientific result.

## Compaction outcome — 2026-08-20

The evidence boundary and seven reviewed removal families reduced the active tree from 2,481 tracked
files, 640 Markdown files, and 126,234 Markdown lines to **1,446 tracked files, 197 Markdown files,
and **43,427 Markdown lines**. The Markdown gates are met *(no longer true as of 2026-10-07; see*
Lane A closure and A2 *below)*. The 950-file gate is not met, and
the failed-removal evidence below is the completion condition allowed by this plan; the count was
not forced by weakening an active gate.

- The current orchestration surface has 319 files: 199 machine/guard artifacts, 32 live records,
  87 archival records with surviving consumers, and one dead compatibility path. The exact live
  receipt inventory remains 117 path/hash bindings at digest
  `7586d636e6c4cde2af89e075d12d02633d21acc6709f796417ba25c37d5eec0c` *(superseded 2026-10-07: 144
  bindings at `f9dab8dd…`; see* Lane A closure and A2 *below)*.
- The old launcher survey named 64 root N-D launchers unreferenced as of 2026-08-12. A current audit
  found 17 had since acquired tests, policies, status routes, or current scientific consumers; those
  stayed. The independently reviewed 47-path remainder moved to the evidence tag.
- The remaining N-D tree has 734 files, including 89 test/fixture files and 141 flat-root shell
  launchers. Exact consumer scans of the remaining archival Markdown and orchestration state
  surfaces found active open-item, receipt, code, test, or quarantine dependencies on nearly every
  further candidate. Shallow absence of a caller was not treated as proof that a standalone
  scientific CLI was unsupported.
- Reaching 950 would require at least 496 additional deletions. The remaining conservative
  no-consumer scans are orders of magnitude smaller than that and include active standalone
  diagnostics when inspected by name. Therefore another size-driven family would require changing
  the supported reproduction surface, deleting current evidence, or weakening guards—none is
  authorized by Lane A.

Historical recovery remains:

```bash
git show evidence/prepublication-2026-08-20-0b329e8a:<old-path>
git grep '<identifier>' evidence/prepublication-2026-08-20-0b329e8a --
```

This outcome is active-tree hygiene only. It creates no publication-results freeze and promotes no
scientific result.

## Lane A closure and A2, 2026-10-07

**Decision (Joseph, 2026-10-07 UTC, verbatim):** "Close Lane A + do A2 (Recommended)". That option's text, as
answered, was: "Record the target-unreachable completion, fix the plan's stale clauses, and remove the 27
archival records (A2). They are already preserved under the 09-24 snapshot tag. Full checks and
independent review. Then the paper pass." This admits the second epoch as A2's removal boundary.

**Evidence epochs.** Two pushed epochs now exist. `evidence/prepublication-2026-08-20-0b329e8a`, above,
is one. The other is **`evidence/preparation-2026-09-24-bf34a12c`**: tag object `6bb0af34…`, commit
`bf34a12cff9a2f06f0a3f1c516628085565eef60`. Its bundle and recovery proofs are in
[`orchestration/RECOVERY-MANIFEST-20260924-preparation-epoch.md`](orchestration/RECOVERY-MANIFEST-20260924-preparation-epoch.md).
Only Joseph's 2026-09-24 authorization admitted it as a removal boundary, for the families reviewed
then, and his 2026-10-07 decision does the same for A2. Any further family needs its own owner
authorization, as does any material that neither epoch contains.

**Family A2: 25 ARCHIVAL/terminal `docs/orchestration` records.** The read-only reassessment at
`381dc8b7` proposed 27 records. Two left the family because surviving records cite them by short
identifier:
- `CHECK-20260911-…` at `CORRECTION-20260921-seed-effect-larger-ensemble-corollary-withdrawn.md:189`;
- `COSTMODEL-20260911-…` at `HANDOFF-20260921-gbdt-remaining.md:199`.

The producer ran the gate at `0a95bf87`. After the branch was rebased onto `6800a754` (PRs #37 and #5),
the independent reviewer re-ran steps 1–8 and 10 on the rebased head. The results were identical, except
for the counts in step 10:

1. **Enumeration.** The list is exact. Each path is named in the 25-row discovery table in
   [`orchestration/CATALOG.md`](orchestration/CATALOG.md), *Lane A family A2*.
2. **Dependency scan.** `git grep -a` over every tracked file at `0a95bf87` (9,206 files) searched for
   each full stem, each type-date prefix and distinctive fragments. Surviving references appear only in:
   `MANIFEST.tsv` and `MANIFEST-overrides.tsv`; `CATALOG-ARCHIVE-scalar5d.md` (17 link rows); and the
   historical `docs/sep-09-presentation/…/commit_inventory.json`, a measurement output frozen at revision
   `901f2c64` whose digest no tracked file pins. No file is a hash-pin source or target. No path is read by
   code, a test or a publication build. The reviewer re-scanned all 9,205 files at the rebased head,
   including PRs #37 and #5, and found no live reference. It also found that none of the 43 local
   worktrees has a dirty edit to these paths or an untracked file citing them. The 4 queued cluster jobs run
   from a separate checkout and read a different record.
3. **Internal references.** One family member cites another (`VERDICT-20260820-lanec-remedy-a-FAIL.md:15`, now at
   `evidence/preparation-2026-09-24-bf34a12c`).
4. **Present at the tags.** 21 paths are byte-identical at `bf34a12c` and 4 at `0b329e8a`, checked with
   `git rev-parse <tag>:<path>` against the head blob. All 25 were restored with `git show` and matched
   by sha256.
5. **Surviving references resolve.** The 17 `CATALOG-ARCHIVE-scalar5d.md` rows now read
   `` `git show <tag>:<path>` `` instead of a relative link. Override rows were removed and `MANIFEST.tsv`
   regenerated. `commit_inventory.json` is a frozen historical inventory and stays as it was.
6. **Discovery route.** The 25-row path→tag table in `CATALOG.md`.
7. **Checks.** Pre-commit (13 checks), `generate_manifest.py --check`, `verify_hash_bindings.py`,
   `control_plane_lint.py`, `live_doc_indexed.py --check --unrowed`, and the withdrawal-completeness
   check with its self-test all pass. On main, `generate_manifest.py --check` was already OUT OF DATE
   before the change.
   - The `docs/orchestration` tests plus `test_hash_bindings.py` show the same pass/fail set before
     and after: 981 passed and 23 failed, with an identical failure set. The failures are environment-bound tests (`test_wakerctl`,
     `test_watch_slurm_array_resume`, `test_usagectl`, `test_deploy_oi135_watcher_swap`) that also fail
     on main.
   - `probe-20260922-seven-gates.sh` refuses outside the main checkout ("not on main"), so it was not
     run.
8. **Products unchanged.** `build_all.sh` was run from clean checkouts of `0a95bf87` and of the
   removal commit. Both give PASS (containment strict; 0 of 29 struck literals) at 123 / 9 / 9 pages.
   The `docs/analysis-note` source trees are identical, and the `pdftotext` digests of all three PDFs
   match.
9. **Independent review.** A fresh read-only reviewer examined the family-scoped diff on the rebased head
   (`5d3f4e32`). Verdict: **APPROVE WITH CHANGES**. It found nothing blocking and six should-fix items,
   all about the accuracy and scoping of this section; they were applied before the merge. The removal
   family itself passed every gate step.
10. **Counts.**

| | tracked files | Markdown files | Markdown lines |
|---|---:|---:|---:|
| before A2, producer's run (`0a95bf87`) | 9,206 | 824 | 206,497 |
| before A2, rebased base (`6800a754`) | 9,230 | 828 | 207,468 |
| after A2 (removal commit on `6800a754`) | 9,205 | 803 | 202,790 |

The removal is −25 files, −25 Markdown files and −4,678 Markdown lines on either base. This section adds
about 100 lines.

**Lane A completion: the targets cannot be reached safely.** This follows the completion clause above:
"or a failed removal gate demonstrates why the target cannot safely be reached".
- The read-only reassessment (`381dc8b7`) found the gate-passing families total about 1% of the tree.
  A2 is one of them. The other, `nd-unfolding/pet/runtime_runs` (48 files), sits at no epoch and needs a
  new one.
- The PET study trees and all campaign state, s5p included, are read by code, tests, hash pins,
  `reproduction/s5p` or the release candidates. They therefore fail step 2.
- LIVE/open orchestration records alone total 297 Markdown files and 89,379 lines at `381dc8b7`
  (307 and 91,992 at the rebased head).
- The realistic floor at `381dc8b7` was therefore about 9,100 files, 785 Markdown files and 198,000 Markdown
  lines. It rises as live lanes add records.
- The 950 / 200 / 45,000 targets are retired as targets. File counts are diagnostics, not deletion
  quotas (`orchestration/DRAFT-preservation-and-stabilization-session-prompts.md:246-247`).
- Lane A is closed. A future family needs its own exact authorization and, if its paths are post-09-24,
  a new evidence epoch.

**Stale facts in this plan, corrected here; earlier text is kept as written:**
- **The live job.** The "live job `57266000_0`" clause under *Protected active surface* is superseded.
  The generated `orchestration/LIVE-STATE.md:34` records `57266000_[0-0]` as `ERROR: FAILED=1`, measured
  2026-09-21T05:24:49Z on `login27`. That is a record citation; the scheduler was not queried for this
  closure. The frozen worktree `/pscratch/sd/j/josephrb/gate5-data-only-frozen-377c713` and its outputs
  are still not compaction targets.
- **Bindings.** The 2026-08-20 outcome's "117 path/hash bindings at digest `7586d636…`" is now **144
  receipt bindings, inventory sha256 `f9dab8dd…`** (`verify_hash_bindings.py`, ALL BINDINGS INTACT, at the
  A2 commit).
- **Markdown gates.** The 2026-08-20 outcome's "The Markdown gates are met" no longer holds: 803 files
  and 202,790 lines after A2 on `6800a754`.
- **Release surfaces.** These are added to the *Protected active surface*: `publication/`,
  `docs/publication/`, `reproduction/s5p/`, and `publication/release/verify_rc.py` with the release
  candidates it verifies.
- **Lane B.** Its `publication-results-YYYY-MM-DD` tag is a reserved act. `DECISION-20261006`: "Public
  deposit, release tagging, submission, and any additional scientific work remain separately
  authorized." Lane B's rules are otherwise unchanged.

## Second simplification pass, 2026-10-07 (documentation only; one family proposed)

Run from `origin/main` `e2cf8a4e` in an isolated worktree. Lane A stays closed, and this pass removes nothing. It
changes no scientific claim, grade, gate or publication source.

**Authority.** Joseph's 2026-10-07 instruction to this session asked for a second simplification pass from
`origin/main`. Its first priority is to reconcile stale current-work and lifecycle records against committed
terminal outcomes. It authorizes reversible documentation improvements, and archival removals only after a proposal
is approved. The six retired backlog rows keep `migration-carried-forward` in their `authority` column, and `OI-193` keeps its
authorization link. This instruction, recorded here, is the authority for all seven retirements. The prose owner of five of the rows is Joseph
(OI-140, OI-141, OI-147, OI-149, OI-187). To reverse a retirement, restore the row from `e2cf8a4e`, with its queue, promotion and terminal criterion, and
run `control_plane_lint.py --write`.

**Lifecycle records reconciled with committed terminal outcomes.**
- **Register.** `OI-193` is retired. Its terminal criterion, "campaign final-disposition record committed and
  pushed", is met by `DELIVERY-20261006-s5p-campaign-terminal.md` (`9984a5fd`). Its `OPEN_ITEMS.md` row now reads
  CLOSED and routes to that record. Six unassigned backlog rows are also retired, each because its own record states
  the outcome: `OI-140` ("VERIFICATION LANDED", with the remainder moved to `OI-147`), `OI-141` ("FIXED AND LANDED"),
  `OI-145` ("REPINNED"), `OI-147` ("COMPLETE"), `OI-149` ("FIXED AND LANDED") and `OI-187` ("RULED … BY JOSEPH").
  The views were regenerated with `control_plane_lint.py --write`, and the current-work list went from 14 rows to 13.
- **Residuals that do not travel with the retired rows.**
  - `OI-145`: its remaining checker failure belongs to `OI-148`, which stays active.
  - `OI-147` and `OI-149`: they hand their residual to the B1 pause's *expiry* clause (c) and the B1 lift. Both
    are routed to `DECISION-20260822-joseph-b1-lift-and-clause-c.md`. This is not the §6.4 clause (c) disposed of on
    2026-09-20.
  - `OI-187`: its ruling has two halves. Half (a), "upgrade, not a submission blocker", is complete. Half (b) is a
    standing posture: *"keep the covariance work going"*. It was later amended conditionally (`R5`,
    `DECISION-20260902-joseph-rules-cause7-cause3-and-the-stop.md`), then modified "for this article only" by item 1 of
    `docs/publication/DECISION-20261006-joseph-publication-approvals.md`. After retirement it lives in
    `DECISION-20260901-joseph-oi187-upgrade-not-blocker.md`, which stays LIVE and is routed from `CATALOG.md`, and
    in that 2026-10-06 decision. No active register row carries it.
- **Handoffs.** Six concluded orchestration handoffs are now `ARCHIVAL terminal` in `MANIFEST-overrides.tsv`, each
  with a `canonical_successor`: 0925 negweight, 0926 precision completion, 0928 s5p parallel tasks, 0929 s5p cold
  start, 0929 seed-gap correction and 1005 2D coverage. No document bytes changed.
- **Kept LIVE.** Four handoffs stay `LIVE` because each still holds items tracked nowhere else: 0924 preparation
  (D1–D11), 0928 s5p recompute (two LOWs owed), and the 0921/0922 GBDT pair (see the 2026-09-24 recovery
  manifest). The remaining s5p harness, tier-D and note-sync handoffs are current.
- **Router.** `CATALOG.md`'s scalar-5D "start here" row and its "what is authorized next" row had still routed to
  the 2026-09-24 preparation handoff. Both now point to the terminal delivery and to `docs/CURRENT_WORK.md`.
- **Left for owners.** These items are partly done, and their owners must decide them:
  - `OI-127`, `OI-128`, `OI-129`, `OI-70`, `OI-73`, `OI-125`, `OI-173`;
  - `OI-131(b)`: discharged by measurement on 2026-08-20, but the lint gives a leaf row no retirement except
    deletion;
  - `LIVE-STATE.md`, generated 2026-09-21, which has never routed `OI-193`; regenerating it is held under `OI-73`.

**Compact entry points added.**
- `nd-unfolding/pet/README.md`: one table that names where each of the six completed PET campaign directories ends.
- `reproduction/s5p/README.md`: which of the five committed reports is current, which is history, and where each
  is recorded. Two of them are 9,417 lines, the longest Markdown in the tree.

**Size by dependency.** Tracked content totals 452.6 MB in 9,213 files. `nd-unfolding/pet` alone is 332.2 MB in
6,003 files. A read-only classification of its campaign subtrees found:
- **P (reproduction/publication):** none. No reproduction or publication build reads them. The two PET figures in
  the note are byte copies.
- **R/T (runtime readers and tests):** the code that reads them is PET's own, and none of it is outside
  `nd-unfolding/pet`. Bank building and the decks read `final_design/results/final`, `predecessor_posthoc`,
  `step2int`, `improvement_campaign/{confirm,phase_*}` and `gbdt_comparison/results`, and tests cover them. The
  runners and a test that requires 500 or more committed configs matched to `runs/*.tsv` read `configs/*`. These
  configs are regenerable by `freeze/make_stage_manifests.py`, but removing them is a test migration, not an
  archival.
- **H (hash bindings):** `configuration_comparison/receipts` and `direct_token_comparison/local_validation` are the
  only sources of inventory rows in `verify_hash_bindings.py` (144 at `f9dab8dd…`).
  `direct_token_comparison/execution_runs` is asserted by `test_hash_bindings.py`.
- **C (citations only):** `final_design/results/{dev1,dev2S,dev2Q,dev2P,dev2L,dev2T,s3p,s3p_new}` (674 files),
  `source_audit_runs` (64) and `runtime_runs/20260910` (48).

None of these PET subtrees exists at either evidence epoch. Any removal therefore needs a new epoch and Joseph's
authorization (Lane A closure, above).

### HISTORICAL, SUPERSEDED — the A3 proposal as written before authorization; executed 2026-10-07, see *Family A3 executed*

Original heading, preserved: *Proposed family A3 — PET final-design development and sizing outputs (NOT authorized; not executed)*

*Superseded 2026-10-07: authorized and executed the same day; see* Family A3 executed *below.*

- **Paths.** The exact list is [`POST_PUBLICATION_REORG_A3_PATHS.txt`](POST_PUBLICATION_REORG_A3_PATHS.txt): 674
  paths, sha256 `149ee290…e2b9`, from `git ls-files` at `e2cf8a4e`. They are 668 JSON and 6 TXT files, 47.5 MB, and
  no Markdown. By directory: dev1 273, dev2S 97, dev2Q 65, dev2P 65, dev2L 65, dev2T 33, s3p 44, s3p_new 32.
- **What depends on them.**
  - No runtime import, test, publication build, manifest row or hash-binding row.
  - Their producer is `final_design/results/harvest.sh`. It copies stage outputs from Perlmutter into
    `results/<stage>/` in a checkout, and it stays.
  - Three siblings in `results/` are excluded:
    - `dev3N` is read by `gbdt_comparison/pgc_*.py`, and by `summarize_dev.py` too;
    - `s3n` is read by `analysis/run_final.sh` and `run_look1.sh`;
    - `smokeX` is a 2026-09-26 smoke record with its own Markdown, and it was not classified.
  - The family is an *indirect reproduction input* for two dev summaries. After removal, both are rebuilt from the
    tag rather than from main:
    - `dev/summarize_dev.py --root` reads the dev directories and builds `dev/DEV_TABLES-*.json`. It also reads
      `dev3N/` and the predecessor post-hoc files, which both stay. The script globs `posthoc2/` under `--root`,
      but the committed files are in `predecessor_posthoc/`, so the rebuild needs a `--root` that maps one to the
      other. Its `dev3X` source is not in the tree. The 2026-09-27 table is pinned in
      `slides/deck_numbers.json`. The review rebuilt it from the committed inputs at `e2cf8a4e`, with
      `--ks 2,3,4,5,6`. All 144 populated cells are identical, but the bytes differ (`62e226ae…` against the pinned
      `eb7a7eb6…`). The pinned file carries empty `L128H2E16` entries in four tables, and committed `dev2L/` holds
      no such runs, so the pinned table was built from scratch rather than from these files. This difference
      exists before any removal.
    - `dev/n2_table.py --scores` reads the `S3P-*` score files, which are in `s3p/`, for the S-N2 screen in
      `dev/SCREENS-*.json`.
  - The prose citations are `final_design/DEVELOPMENT-20260926.md:9`, `PROTOCOL-20260925.md:320,596`,
    `sizing/SIZING-20260926.md:5` and `HANDOFF-pet-final-design.md:115`. The last of these names a scratch path.
- **Dry run.** A throwaway worktree at `e2cf8a4e` was checked with the 674 paths removed and again without the
  removal. The results were identical:
  - `verify_hash_bindings.py`: ALL BINDINGS INTACT.
  - `verify_receipt_artifacts.py`: the same pinned inventory, `49916d28…`.
  - `generate_manifest.py`: byte-identical output.
  - pytest over `final_design`, `gbdt_comparison`, `generator_diagnosis` and `nd-unfolding/tests/test_hash_bindings.py`,
    run locally on macOS with Python 3.12:
    - 308 passed, 9 skipped, and the same 4 failures, which also fail on unmodified main;
    - the 4 are in `test_pfd_build_evidence`, `test_pfd_provenance_gate` and `test_step2_ensemble` (×2);
    - the reviewer's environment gave 309/9/3, with `test_pfd_build_evidence` passing.

    The comparison that matters is the before/after failure set in one environment.
  - None of the 40 local worktrees has a dirty edit under these directories. Cluster checkouts were not
    inspected.
- **Preservation and recovery.**
  1. Push an annotated tag `evidence/simplification-2026-10-07-<sha>` at the pre-removal main commit.
  2. Write an all-ref bundle and its sha256 to new sibling directories named after the new tag. Place them beside
     the 2026-08-20 epoch directories named at the top of this plan, which are immutable and not targets.
  3. In a fresh clone, restore all 674 paths with `git show <tag>:<path>` and match each sha256.
  4. From a checkout of the tag, rebuild `DEV_TABLES-20260927.json`. Expect every populated cell to equal the
     pinned file, not a byte match; the known difference is recorded above. Then rebuild the S-N2 values in
     `SCREENS-20260927.json`. Record any input that does not resolve, rather than proceeding.
- **Consumer changes, in the removal commit.**
  - Add one `final_design/results/README.md` stub, the old-path discovery route. It names the tag, the list file and
    the `git show` command.
  - Add one line to each of `summarize_dev.py`'s and `n2_table.py`'s usage docstrings naming the tag as the inputs'
    source.
  - The dated records keep their bytes.
- **Expected reduction.** −673 tracked files net (−674, plus the stub) and −47.5 MB. Markdown grows by one file
  and about 10 lines. As a reference, `e2cf8a4e` has 9,213 files, 804 Markdown files and 203,166 Markdown lines.
  Step 10 records the real counts at the removal's own base.
- **Validation.**
  - Run gate steps 1–10 above on the rebased head.
  - Re-run the dry-run set and expect the same failure set.
  - `build_all.sh`: the three `pdftotext` digests must not change.
  - Run `squeue` to confirm that no queued job writes into the repository paths. PET jobs write to `$B` on scratch.
  - Run `git status` in the cluster checkouts to confirm that none has a dirty edit under these directories.
  - Have one independent read-only reviewer check the family diff.

The other two citation-only subtrees, `source_audit_runs` and `runtime_runs`, could join A3 under the same epoch.
They are left out because `source_audit_runs` carries a manifest consumer row (`preserve.py`) and
`reproduce_evidence.py` reads it at a pinned revision; each needs its own check.

### Family A3 executed, 2026-10-07

**Decision (Joseph, 2026-10-07, verbatim):** "Merge PR #41, then execute A3 under a new evidence tag".

PR #41 was merged at its reviewed head `1e377eaf` as `fc97eaf9`. The proposal above is the specification. Each gate
step was run against `fc97eaf9`, the pre-removal main:

1. **Enumeration.** At `fc97eaf9`, `git ls-tree` over the eight directories gives exactly the 674 paths in
   [`POST_PUBLICATION_REORG_A3_PATHS.txt`](POST_PUBLICATION_REORG_A3_PATHS.txt), sha256 `149ee290…e2b9`. Nothing
   under them changed between `e2cf8a4e` and `fc97eaf9`.
2. **Dependencies.**
   - No tracked or untracked edit under the eight directories in any of the 39 local worktrees.
   - On NERSC (2026-10-07T21:11Z, `login07`), `squeue --me` returned 0 jobs.
   - The five scratch checkouts that contain the tree are clean under these directories. No `harvest`, `keep_busy`
     or `pfd` process was running on that login node; other login nodes were not inspected.
   - The proposal's consumer classification stands: no code, test, manifest or hash-binding reader.
3. **Internal references.** Only the producer `harvest.sh`, which stays.
4. **Preservation.**
   - **Tag.** Annotated tag `evidence/simplification-2026-10-07-fc97eaf9`, tag object `48a16c16…`, commit
     `fc97eaf9`. It was pushed before the removal.
   - **Bundle.** `repository-all.bundle` (289,789,560 B, `git bundle verify` okay) sits with ref and worktree
     snapshots, `a3-blobs.tsv` (path, blob id and sha256 for all 674), `RECOVERY.md` and `SHA256SUMS`. They are in
     new sibling directories `simplification-2026-10-07-fc97eaf9/`, under the local `evidence-epochs/` and under
     NERSC `evidence/repository-epochs/`. The NERSC copy passes `sha256sum -c`. The earlier epoch directories were
     not touched.
   - **Recovery.** All 674 paths were restored with matching sha256 three ways: from the bundle alone (locally),
     from the bundle alone on NERSC, and from a fresh clone of GitHub.
   - **Derived rebuilds, from a clean worktree of the tag:**
     - `DEV_TABLES-20260927.json`: every populated cell equal; the only differing leaves are the 65 known
       `L128H2E16` placeholders.
     - The S-N2 values in `SCREENS-20260927.json`: all seven numeric values reproduce exactly. H2S1 and L128S1 come
       from `s3p/` at the tag; the other five come from `s3n/`, which stays.

     Proofs: `derived-rebuild-proof.txt` in both epoch directories.
5. **Surviving references.**
   - The dated records keep their bytes.
   - New stub `nd-unfolding/pet/final_design/results/README.md` names the tag, the list and the recovery commands.
   - `summarize_dev.py` and `n2_table.py` each gained a two-line docstring note naming the tag. Neither file is
     hash- or blob-pinned.
6. **Discovery.** The stub; the *Family A3* subsection of `CATALOG.md`; and this record.
7. **Checks, on the removal tree against `fc97eaf9`.**
   - `verify_hash_bindings.py`: ALL BINDINGS INTACT, 144 receipt bindings at `f9dab8dd…`, the same as before.
   - `verify_receipt_artifacts.py`: the same pinned inventory, `49916d28…`.
   - `control_plane_lint.py` and `live_doc_indexed.py --check` pass, and so does the withdrawal-completeness check.
   - `generate_manifest.py` was regenerated. Its changes are line counts and inbound counts from the new stub and the
     CATALOG lines.
   - Pytest over `final_design`, `gbdt_comparison`, `generator_diagnosis` and `test_hash_bindings.py`: 308 passed,
     9 skipped, 4 failed, both before (a clean worktree of the tag) and after, with an identical failure set. The
     reviewer's environment gave 309 / 9 / 3 at both `fc97eaf9` and `0e55c19e`, with `test_pfd_build_evidence`
     passing there; the invariance holds in both environments.
   - `docs/orchestration` tests: 948 passed and 23 failed, before and after, with an identical failure set. The
     failures are the environment-bound `test_wakerctl` (17), `test_deploy_oi135_watcher_swap` (3),
     `test_watch_slurm_array_resume` (2) and `test_usagectl` (1).
   - Local macOS, Python 3.12.
8. **Products unchanged.** Before: `build_all.sh` on a clean worktree of the tag gives PASS (strict containment,
   0 of 29 struck literals) at 123 / 9 / 9 pages. The `pdftotext` sha256 prefixes are note `56865a04…`, primer
   `11b21c1f…` and paper `dd521150…`. The first run hit the known biber PAR-cache failure on the pristine tree, and
   purging the temp cache cleared it.

   After: `build_all.sh` on a clean worktree of the removal commit `0e55c19e` gives PASS (strict, tree clean, 0 of
   29 struck literals) at 123 / 9 / 9 pages, and all three `pdftotext` digests are identical. The
   `docs/analysis-note` sources are byte-identical between `fc97eaf9` and `0e55c19e`.
9. **Independent review.** One fresh read-only reviewer examined `0e55c19e` and returned **APPROVE WITH CHANGES**.
   - It re-verified: the deleted set equals the list exactly; all 674 blobs match at the tag; the epoch checksums
     pass locally and on NERSC; the bundle verifies; there is no surviving consumer; and the checks and discovery
     links work.
   - Nothing was blocking. It made one should-fix, to complete steps 8–10, and three notes: the environment-dependent
     test counts, the placement and wording of the docstring note, and a recovery line for the CATALOG entry.
   - All four were applied in the follow-up commit.
10. **Counts.**

| | tracked files | Markdown files | Markdown lines | tracked bytes |
|---|---:|---:|---:|---:|
| before A3 (`fc97eaf9`) | 9,214 | 804 | 203,328 | 452.63 MB |
| after A3 (removal commit `0e55c19e`) | 8,541 | 805 | 203,426 | 405.14 MB |

The removal is −674 files and −47.49 MB. The new stub adds one Markdown file. The record, the stub and the CATALOG
lines add 98 Markdown lines, against an estimate of about 10 that counted only the stub.

## Uncertainty preparation, lane D, 2026-10-09 (deferred designs only; nothing moved or removed)

This section was written from base `f8e2bf85` under the uncertainty-preparation plan
(`orchestration/PLAN-20261008-uncertainty-investigation-preparation.md`). It moves nothing, removes
nothing and asks for no authorization. Lane C (layout moves only after the publication freeze) and the
family-specific authority rule under *Lane A closure and A2* still govern. Lane D's measurements and
dispositions are in `orchestration/state/uncertainty-preparation-20261008/d/`.

### Deferred move design: the s5p generator-prediction family in `3d-unfolding/genie/`

**Why it is a navigation problem.** These files compute the 5D generator predictions for s5p
(`OI-193`, terminal). They live in a 3D directory, beside 3D generator code with similar names.
`README.md` now says what they are. That routing is the improvement made now; the move stays deferred.

**Exact paths.** These five, all added on or after 2026-09-27 (`e13caf87`):
`3d-unfolding/genie/gen5d_flux_reweight.py`, `gen5d_flux_supplement.py`, `gen5d_mode_components.py`,
`gen5d_to_rootpreds.py` and `run_gen5d_supplement.sh`. The `gen5d_*` glob misses the fifth.

**Consumers in `main` at `f8e2bf85`.**
- *Runtime and reproduction.*
  - `reproduction/s5p/scope.py` `PRODUCER_FILES` requires all five to be byte-identical at these
    checkout paths to the copies that ran.
  - `reproduction/s5p/repro_s5p.py` launches `3d-unfolding/genie/gen5d_to_rootpreds.py` by path (line 719).
    It also imports that file after inserting `3d-unfolding/genie` on `sys.path` (lines 561-562).
- *Imports within the family.* `gen5d_flux_supplement` and `gen5d_mode_components` import
  `gen5d_flux_reweight`. `gen5d_mode_components` also imports `gen5d_flux_supplement` and
  `gen5d_to_rootpreds`.
- *Other importer.* The frozen record `orchestration/state/note-capgap-20261003/cap_share.py`.
- *Tests.* `reproduction/s5p/tests/test_repro_s5p.py`.
- *Recorded digests (receipts; never edited).* These record the five files' digests:
  - `state/s5p/gen5d/gen5d-fluxfix{,-2,-3}.json`;
  - `state/s5p/stage7/generator-context/*`;
  - `state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt`;
  - the committed `reproduction/s5p/reports/*`.
  None of these files is in `verify_hash_bindings.py`'s inventory: ALL BINDINGS INTACT, with no
  `gen5d` binding.
- *Publication.* `docs/analysis-note/redraw_central_only.py` cites the family in comments and
  reads its receipts. Nothing under `publication/` names any of the five code paths, but
  `publication/release/figs/export_fig_arrays.py` and `publication/w2/design/*.json` read the
  family's cluster products (`/pscratch/.../s5p-20260926/gen5d*/*.npz`). A code move does not
  change those paths.

**Evidence epochs.** All five are absent at `evidence/prepublication-2026-08-20-0b329e8a` and
`evidence/preparation-2026-09-24-bf34a12c`. All five are byte-identical at
`evidence/simplification-2026-10-07-fc97eaf9` (`git rev-parse <tag>:<path>` against `HEAD`). That
tag was admitted as a removal boundary **for A3 only**, and that authority does not transfer.

**Intended destination, if a move is ever authorized.** `nd-unfolding/gen5d/`, keeping the five
basenames so that the family's own imports survive unchanged.

**Compatibility contract.** A wrapper left at the old path would change the bytes there, which
`scope.py` compares to the recorded copies. So no wrapper can keep both the old path and its bytes.
Any move must instead:
- repoint `scope.py`'s `PRODUCER_FILES` and `repro_s5p.py`'s two references in the same commit;
- leave every receipt's recorded path as a historical citation, recoverable with `git show <tag>:<path>`;
- keep a discovery row from each old path to its new path.

**Preconditions.**
- The publication-results freeze (Lane B), because `reproduction/s5p/` is a protected release surface.
- A new pushed evidence epoch containing the five paths, or Joseph's explicit admission of an existing
  epoch for this family.
- Joseph's family-specific authorization.
- The s5p reproduction tiers that `reproduction/s5p/README.md` names as current, re-run from a clean
  checkout before and after, with an identical report verdict.
- All three document builds, with unchanged `pdftotext` digests.

**Migration sequence, each step reviewable on its own.**
1. Record the authorization and the epoch, and restore the five paths from the tag by sha256.
2. In one commit, move the five files and update `scope.py`, `repro_s5p.py` and its test. Change no
   other bytes. Run the s5p harness and its tests before and after.
3. Add the discovery row (here and in `CATALOG.md`) and update `README.md`'s layout line.
4. Have one read-only reviewer check the family diff.

**Recommendation now: do not move.** The README route already removes the misdirection. A move costs
a reproduction re-run and a protected-surface edit, and it buys only a better location.

### Not a removal candidate: `2d-unfolding/sbatch_final_rollup_full.sh`, `2d-unfolding/uq/final_rollup_full.sh`

These are no longer the route to the quoted 2D combined covariance; `uq/rollup_vl170_adoption.sh`
is (`2d-unfolding/2D_OMNIFOLD_REFERENCE.md`, "Which script produced the quoted 2D uncertainty"). They
stay for two reasons:
- step (a) of `final_rollup_full.sh` produced the ML covariance
  `uq/seedscan_lgbm_ml/uq_covariance_ml.root`, which the current rollup reads;
- its step (c) and (d) outputs in `uq/universe_stage2_MEFHC_full/` are untracked cluster files
  that `2d-unfolding/PLOT_GUIDE.md` still cites.

Documentation now marks them superseded. No removal is proposed.

## Next preparation, Session 3 (structure), 2026-10-09 (move constraints and one removal candidate; nothing moved or removed)

This section is written from base `5ac9706a`. It moves nothing, removes nothing and asks for no
authorization. Lane C (layout moves only after the publication freeze) and the family-specific
authority rule under *Lane A closure and A2* still govern. The session's code changes, measurements and
deferred code patches are in `orchestration/state/next-preparation-20261009/structure/REPORT.md`. Lane
D's s5p `gen5d` design above is unchanged and remains the discovery route for that family.

### Move constraint: the 2D covariance modules in `2d-unfolding/uq/`

**Exact paths.** `2d-unfolding/uq/analyze_uq.py`, `uq/analyze_universes.py`, `uq/_ours_only_chi2.py`
and, from this session, `uq/reported_cells.py`. The first three import the fourth as a sibling.

**Inbound imports that a move breaks.** Each of these puts `2d-unfolding/uq` (on Perlmutter, the
hardcoded `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/uq`) at `sys.path[0]` and imports
by module name:
- `analyze_uq`, for `th2_to_array`, `th1_to_array`, `PT_EDGES` and `PZ_EDGES`, from six frozen
  records: `state/ki84-adopt-20261006/{purity_datastream_check,recompute_2d_budget}.py`,
  `state/ki84-rebuild-20261006/{boot_spreads_vl170,compare_ki84_band,predict_ki84}.py` and
  `state/note-boot-20261003/boot_spreads.py`. The live
  `uq/coverage_fixed_truth/ki85_compare.py` imports it the same way.
- `_ours_only_chi2`, for `flatten_paper` and `tmatrix_to_numpy`, from the frozen
  `state/uqpaper-median-20261006/paper_median.py`.
- `analyze_universes`, for `CATEGORY_ORDER` and `category_for_band`, from
  `uq/plot_uncertainty_fig6_7_style.py`, a note figure producer.

**Launchers that name the paths.** `uq/rollup_vl170_adoption.sh` (the adopted VL172 chain),
`uq/final_rollup_full.sh`, `sbatch_analyze_MEFHC_{final,universes}.sh`, `uq/run_split_analysis.sh`
and `HANDOFF_bkg_negweight/run_negweight_covariance_analysis.sh`.

**Hash and reproduction constraints.** No current-bytes digest of these files is verifier-checked.
`analyze_universes.py` is pinned at revision `901f2c64` by `nd-unfolding/tests/test_hash_bindings.py`,
which a move does not break. The frozen records are byte-frozen (Goal 2 of the next-preparation
dispatch), so they cannot be repointed. Their imports must keep resolving at the old directory.

**Compatibility contract, if Lane C ever moves `uq/`.** No byte-scope applies to these modules, so a
re-exporting wrapper at each old path is possible. Each of the four old paths keeps a module that
re-exports every name listed above, and `reported_cells.py` stays importable as a sibling of all
three.

**Recovery test.** In a clean checkout at the post-move commit, for each frozen record, import its
module from the old directory with that directory at `sys.path[0]` and resolve every attribute the
record uses. `2d-unfolding/tests/test_reported_cells.py`
(`test_producers_keep_the_names_their_importers_use`) is the static form of this check; extend it to
the wrappers.

**Migration sequence.**
1. Authorization and the evidence epoch.
2. Move plus wrappers in one commit.
3. The recovery test, plus `test_reported_cells.py` and `test_final_rollup_full_refusal.py`.
4. One read-only review.

**Recommendation: do not move.** The directory is the de facto import contract of seven frozen
records.

### Removal candidate, not proposed: the Stage-1-era 2D analysis launchers

**Exact paths.** `2d-unfolding/sbatch_analyze_MEFHC_final.sh` and
`2d-unfolding/sbatch_analyze_MEFHC_universes.sh`.

**Why they are a hazard.**
- Their universe glob `uq/2d_xsec_MEFHC_5iter_lgbm_uni_*.root` also matches the later full sweep's
  `uni_full_*` files, so the two sweeps mix whenever both are on disk.
- They write `uq/uq_covariance.root` and `uq/universe_stage2_MEFHC/` in place, without a refusal.
- Neither output is a quoted or sha-pinned product
  (`state/ki84-adopt-20261006/sha256sums_2d-unfolding_uq.txt` lists neither).

**Inbound references.** No code calls either script. They are cited only by
`orchestration/AUDIT-FINDINGS-20260731.md:654` and the Sep-09 talk's `commit_inventory.json`.

**Disposition.**
- Keep both files; removal needs family-specific authority and an evidence epoch.
- They are not edited in this session: the lane's file allowance went to the two families recorded in
  its report.
- A prospective guard would be the same refusal as `uq/final_rollup_full.sh`'s. It is listed in that
  report's backlog.

## Family short paper, 2026-11-21

**Decision (Joseph, 2026-11-21, verbatim):** "yes I also authorize the short paper removal". Typed to the director
session and relayed from it; received by 2026-11-21T15:39:05Z. It answers the authorization text of
`SHORT-PAPER-REMOVAL-LIST-20261121.md` §5 (journal-editor's removal list, kept outside the repository), which reads:

> I authorize the removal family "short paper (main_paper.tex)" from `main` and from the note's working branches:
> `docs/analysis-note/main_paper.tex`, `docs/analysis-note/paper_body.tex`, and the figures
> `docs/analysis-note/figures/paper_fig1_validation.pdf`, `docs/analysis-note/figures/fd_g_fig_ratio.pdf` and
> `docs/analysis-note/figures/paper_fig_deformation.pdf`, together with the dependent edits listed in
> SHORT-PAPER-REMOVAL-LIST-20261121.md §2. This is conditional on: the evidence tag
> `evidence/short-paper-retired-<sha8>` being pushed first; the recovery test of §4 passing; all builds and the note's
> gates passing from a clean checkout after the removal; and a read-only independent review of the family's diff. The
> branch `origin/draft/methods-short-20261109` is kept as the paper's archive and is not deleted. The short paper will
> not be submitted.

This admits a new evidence epoch, the tag below, as this family's removal boundary on the rewrite branch
`rewrite/journal-voice-20261121`. On `main` the family's `paper_fig1_validation.pdf` is a different blob (`8da728fd66`
against `c0096d456b` here), so a removal there needs its own tag on `main`'s parent.

1. **Enumeration.** The family is the five paths above: the files that the `\input` and `\includegraphics` closure of
   `main_paper.tex` reaches and that no other driver (`main_note`, `main_primer`, `main_records`, `pet_note`) reaches,
   measured at `a54f255e9`. Outside the family: the bibliography (`technote.bib`, `publication.bib`), the shared
   `values*.tex`, `figures/methods_m3/fig_m3_deformation.py` (a numbers source of the records), the archived
   `archive/2026-08-23-pre-restructure/main_paper.pdf`, `main_primer.tex`, and the three paper-named crops that
   `make_figures.sh` still writes (`paper_validation_residual.pdf`, `paper_eavailW_generators.pdf`,
   `paper_joint_localization.pdf`).
2. **Dependency scan.** `git grep -a` over every tracked file at `a54f255e9` for the five basenames. Runtime readers,
   tests and pins, each changed in the removal commit:
   - `build_all.sh`: the target list and the pending-placeholder loop.
   - `test_build_all.py`: its target list and fixtures. The stale-product and strike cases that used the paper now
     use the primer, another outward build.
   - `check_dead_containment.py`: `BUILDS`, which must equal the drivers on disk.
   - `check_sec4_receipts.py` and its test: five checks read printed values from `paper_body.tex`. Each now binds the
     same receipt value where it still prints:
     - the statistical block median in the note's Table `tab:uq` (`sec3_twod.tex`);
     - the high-$W$ regularization bias and the earlier estimator's lowest 68% coverage in `sec4_higherdim.tex`;
     - the withheld-shape range and "about half of the cells" in `primer_body.tex`.
     
     SEC4-RECEIPTS stays at 17/17, and its self-test rejects 21 perturbations.
   - `make_figures.sh`: the install of the paper's Fig. 1.
   - `make_values_fived16.py`:
     - the `fd_g_fig_ratio.pdf` pin;
     - the paper's five listed-truth sentences (four in `paper_body.tex` and its abstract's in `main_paper.tex`);
     - five self-test plants on those sentences: four now plant in the note's `sec_q3_fived16.tex`, and the plant on
       the paper's only "ctotal" sentence is dropped with it. The note prints no sentence of that kind.

     The note's abstract sentence of the same check had already been removed by the journal-voice rewrite
     (`4b784728d`), so `--check` failed at `a54f255e9` independently of this family. The entry was removed here and,
     independently, on the rewrite branch at `78aa1a5e2`; the merge keeps one removal.
   - `tools/registry/check_registry.py`: `DRIVERS`, `POSTED_DRIVERS` and two self-test fixtures. The conflict fixture
     had cited an empty line of `paper_body.tex`, so that case fired on a malformed citation. It now cites a
     one-line fixture and fires on the conflict itself.
   - `tools/registry/results_index.py`: `POSTED` and a fixture.
   - `docs/orchestration/registry/ALIASES.tsv` (two rows) and `ATTRIBUTION.tsv` (one row): re-cited from
     `paper_body.tex:56` to `records_r07_statistics.tex:467`. That line names the joint-test estimator, its
     deterministic LightGBM training and its 400-tree, 31-leaf refinement. `records_estimators.tex` is regenerated.
   
   Everything else that names the paper is prose or a frozen record, with two exceptions.
   - `2d-unfolding/re2/partc/re2c_values.py` resolves the `N/` rows of `re2c_values_spec.tsv`, several of which
     name `paper_body.tex` and `main_paper.tex`. That spec is the input of the completed RE-2 part C run, pinned by
     sha256 (`51319f67…`) in its preflight record `…/re2/run/partc_a3/a3_30.sha256`, so it is not retargeted.
     Its two spec-resolution tests in `test_re2c.py` already failed at the parent, on `sec_execsummary.tex`
     (deleted in `8e1fc41a5`), and fail the same way after the removal.
   - `docs/orchestration/oi130_quoted_value_inventory.py` lists `main_paper.tex` among its builds. It runs with rc 0
     before and after, and no gate invokes it.
   Unchanged: about 60 comment mentions in the note's sources, `docs/ben-research-presentation/*.json`,
   `docs/sep-09-presentation/…/commit_inventory.json`, receipts such as `receipts/2d-c04-adopt-20261012/RUN.txt`,
   the state tools and ledgers under `docs/orchestration/state/`, `publication/release/figs/*.py` comments,
   `2d-unfolding/re2/re2_inventory.py` (which reads `build_all.sh`'s target list) and the KNOWN_ISSUES rows.
3. **Internal references.** `main_paper.tex` inputs `paper_body.tex`, and `paper_body.tex` includes the three figures.
4. **Evidence tag and recovery.** The tag **`evidence/short-paper-retired-a54f255e`** was pushed before the removal
   commit. It is tag object `21a9b0cf60f0a6d1…`, on commit `a54f255e92cb2232fe038b497870de23b40f0e58`. Each of the five
   paths is blob-identical at the tag and at the parent, and restores by `git show` to the same sha256. The
   restored figures match the digests the tooling pinned: Fig. 1 `1ead58a2…` and `fd_g_fig_ratio.pdf` `6214ed78…`.
   From a `git archive` of the tag, `main_note` and then `main_paper` (build_all's order) build with rc 0, 0 errors,
   0 multiply defined and 13 pages. Two references stay undefined: `N-sec:eavailw-generators` and
   `N-app:response-mismatch`. They are note labels that the journal-voice rewrite removed; the paper was not updated
   after 2026-11-16, and these are its state at the parent, not an effect of the removal. The branch then merged the
   rewrite head `d4b3a32a8`, at which the five blobs are still identical to the tag's. The logs are in
   `orchestration/receipts/short-paper-removal-20261121/` (`RECOVERY.txt`, `BLOBS-AT-d4b3a32a8.txt`).
5. **Surviving references resolve.** The note's `README.md` names the tag, the old paths and the development branch.
   The remaining mentions are historical, as the plan allows, and stay as written.
6. **Discovery route.**
   - `git show evidence/short-paper-retired-a54f255e:<old-path>`;
   - this section;
   - `docs/analysis-note/README.md`, *Retired: the short paper*;
   - `docs/orchestration/CATALOG.md` § Frozen pre-compaction evidence, *Family short paper*;
   - the paper's development branch `origin/draft/methods-short-20261109` (`5bbb9d269` by `git rev-parse` when this was written; the removal list's `5c7589bb5` is an ancestor), which is
     kept.
7. **Checks, from clean checkouts** of the merged parent `d4b3a32a8` and of the removal head `0f114c8e5`.
   - Identical at both heads, all PASS or rc 0: pre-commit (21 checks), `verify_hash_bindings.py`,
     `control_plane_lint.py`, `live_doc_indexed.py --check --unrowed`, `check_registry.py`, `results_index.py --check`,
     SEC4-RECEIPTS 17/17 and its self-test (21 perturbations), `make_values_fived16.py --check` and `--self-test`, and
     the containment self-test.
   - Failing identically at both heads: `generate_manifest.py --check` is OUT OF DATE.
   - The test failure sets are the same before and after:
     - `test_build_all.py`, `test_check_sec4_receipts.py` and `tools/registry`: 2 of 131;
     - the `nd-unfolding` hash-binding and `fd_g` figure tests: 2 of 171;
     - `test_re2c.py`: 2 of 25 (step 2);
     - `docs/orchestration`: pytest's collection fails with INTERNALERROR at both heads.
   
   `build_all.sh` stops at both heads at RECORDS-MOVE (`check_note_records.py` P8, unlisted citation drops), before
   any LaTeX. Its four targets were therefore built directly with latexmk. Logs: `orchestration/receipts/short-paper-removal-20261121/` (`GATES-*.txt`,
   `TESTS.txt`).
8. **Products unchanged.** `main_note` (62 pages), `main_primer` (16) and `pet_note` (26) build with 0 errors,
   0 undefined and 0 multiply defined references at both heads, and their `pdftotext` digests are identical.
   `main_records` (144 pages, 0/0/0) differs only in the two estimator-registry citation cells
   (`paper_body.tex:56` to `records_r07_statistics.tex:467`) and the table reflow they cause (`BUILDS.txt`).
9. **Independent review**, read-only, of the branch diff against `d4b3a32a8`: Grok 4.7 and Gemini 3.8 Flash
   (`REVIEW-*.txt`).
   - Both verdicts: **APPROVE WITH CHANGES**.
   - Neither found a weakened gate or a wrong test. Both confirmed that the rebound checks read the same receipt
     quantities at the same or a stricter tolerance.
   - Grok asked that the RE-2 spec rows and the OI-130 inventory be shown not to read the removed files. One of them
     does: `re2c_values.py`. Its tests already failed at the parent, and the two exceptions are now in step 2.
   - An earlier Gemini read of `9fe7bae0a` asked for the CATALOG router and a wider capacity-alias pattern, both done
     in `0f114c8e5`.
   - The changes were applied in this record's commit:
     - the two exceptions in step 2;
     - the recovery logs in the repository;
     - steps 7–10;
     - the branch-tip wording;
     - the stale routers in the root `README.md`, in `AGENTS.md` and in a `build_all.sh` comment.
   - Declined:
     - Gemini's reading that `5c7589bb5` is the branch tip (it is an ancestor);
     - Grok's NIT that the primer sentence now bound by the withheld-shape checks drops the paper's qualifiers. The
       checks bind the same numbers and band, and the primer's wording is its own.
10. **Counts** (`COUNTS.txt`):

| | tracked files | Markdown files | Markdown lines |
|---|---:|---:|---:|
| before, merged parent `d4b3a32a8` | 28,142 | 2,286 | 433,936 |
| after, removal head `0f114c8e5` | 28,137 | 2,286 | 434,032 |

The removal is −5 files: two `.tex` files and three PDFs, none of them Markdown. The Markdown lines added are this
section, the CATALOG entry and the README paragraph. The record's own commit adds the 9 files of
`orchestration/receipts/short-paper-removal-20261121/`.

## Family short paper, 2026-11-21 (main)

**Decision (Joseph, 2026-11-21, verbatim):** "yes I also authorize the short paper removal". Typed to the director
session and relayed from it; received by 2026-11-21T15:39:05Z. It answers the authorization text of the removal list
(journal-editor's `SHORT-PAPER-REMOVAL-LIST-20261121.md` §5, kept outside the repository), which covers "`main` and
the note's working branches" on these conditions:
- the evidence tag is pushed first;
- the recovery test passes;
- all builds and the note's gates pass from a clean checkout after the removal;
- a read-only independent review of the family's diff is done;
- the branch `origin/draft/methods-short-20261109` is kept.

The rewrite branch's removal, with its full gate record, is recorded on that branch, in this file's section *Family
short paper, 2026-11-21*, under the tag `evidence/short-paper-retired-a54f255e`. This section records the same family
on `main`. `main`'s `figures/paper_fig1_validation.pdf` is a different blob (`8da728fd66`, sha256 `71a2ea48…`, RE-2
part C amendment 3's redraw), so `main` has its own tag.

1. **Enumeration.** The same five paths: `docs/analysis-note/main_paper.tex`, `paper_body.tex`, and
   `figures/paper_fig1_validation.pdf`, `fd_g_fig_ratio.pdf` and `paper_fig_deformation.pdf`. These are the files that
   the `\input` and `\includegraphics` closure of `main_paper.tex` reaches and that no other driver reaches, measured
   at `45402896`.
2. **Dependency scan** at `45402896`. The runtime readers are the rewrite branch's, at `main`'s own lines; each is
   changed in the removal commit:
   - `build_all.sh` and `test_build_all.py`: the targets and fixtures. The stale-product and strike cases now use the
     primer.
   - `check_dead_containment.py`: `BUILDS`.
   - `check_sec4_receipts.py` and its test. The five paper checks now bind the same receipt values where `main`'s note
     and primer print them:
     - the statistical block median in `sec_results.tex`'s uncertainty table;
     - the high-$W$ regularization bias in `sec_validation.tex`'s validation table;
     - the earlier estimator's lowest 68% coverage in `sec_5d.tex`'s sec:coverage-5d;
     - the withheld-shape range and "about half of the cells" in `primer_body.tex`.

     SEC4-RECEIPTS stays at 17/17, and its self-test rejects 21 perturbations.
   - `make_figures.sh`: the Fig. 1 install.
   - `make_values_fived16.py`:
     - the `fd_g_fig_ratio.pdf` pin;
     - the paper's five listed-truth sentences;
     - five plants: four now plant in `sec_fived16.tex` and `main_note.tex`, and the "ctotal" plant is dropped with
       the paper's only sentence of that kind.

     `--check` passes with 5 sentences, and `--self-test` passes.
   - `tools/registry/check_registry.py` and `results_index.py`: the drivers and fixtures.
   - `ALIASES.tsv` (two rows) and `ATTRIBUTION.tsv` (one row): re-cited from `paper_body.tex:56` to `sec_joint.tex:43`,
     the same line text as the rewrite branch's `records_r07_statistics.tex:467` (digest `dd51cdc382e8b520`). The
     capacity pattern also matches "has".
   
   Two mentions are not prose:
   - `2d-unfolding/re2/partc/re2c_values.py` (line 151) opens the file named by each `N/` row of
     `re2c_values_spec.tsv`. Twelve rows name `paper_body.tex` or `main_paper.tex`.
     - The spec is pinned by sha256 (`51319f67…`) in the completed RE-2 part C run's preflight record
       `…/re2/run/partc_a3/a3_30.sha256`. `re2c_values.py` and `test_re2c.py` are pinned in the RE-2 binding
       amendments (`RE2-BINDING-C-AMENDMENT-2.md`, `-3.md`). None of the three is changed.
     - The two spec-resolution tests in `test_re2c.py` already fail at the parent, on an AssertionError: the schema
       run returns rc 3, because 238 of the spec's 250 rows no longer match what the sources print (the twelve paper
       rows among them; the spec predates later value updates). After the removal the same two tests fail earlier, on
       a FileNotFoundError for `paper_body.tex` at the first retired row (spec line 202), before any return code.
     - pytest reports the same two failures at both heads, but the cause changes. No gate runs this test file.
     - A test-only dependent edit (skip rows whose source is a retired family path) would change a pinned file, so it
       is left to the director.
   - `oi130_quoted_value_inventory.py` names `main_paper.tex`; no gate runs it.
   
   `records_estimators.tex` is regenerated: its two citation cells for `e-R-joint-test` now name `sec_joint.tex:43`.
   `nd-unfolding/gbdt_model_dependence/build_evidence.json` holds digests of an earlier `main_paper.tex` and
   `paper_body.tex` as a frozen build record, which nothing reads by path. Everything else is prose or a frozen record.
3. **Internal references.** `main_paper.tex` inputs `paper_body.tex`, and `paper_body.tex` includes the three figures.
4. **Evidence tag and recovery.** The tag **`evidence/short-paper-retired-45402896`** (tag object `d047d5b37663…`, on
   commit `45402896173d7c6f42f211840712b931c9809aed`) was pushed before the removal commit.
   - Each of the five paths is blob-identical at the tag and at the parent, and restores to the same sha256: Fig. 1
     `71a2ea48…`, `fd_g_fig_ratio.pdf` `6214ed78…`.
   - From a `git archive` of the tag, `main_note` and then `main_paper` build with rc 0, 0 errors, 0 undefined
     references, 0 multiply defined labels and 13 pages.
5. **Surviving references resolve.** The note's `README.md` names this tag, the old paths and the development branch.
   The root `README.md` and `AGENTS.md` no longer route to `main_paper.tex`. The remaining mentions are historical.
6. **Discovery route.**
   - `git show evidence/short-paper-retired-45402896:<old-path>`;
   - this section;
   - `docs/analysis-note/README.md`, *Retired: the short paper*;
   - `docs/orchestration/CATALOG.md` § Frozen pre-compaction evidence, *Family short paper*;
   - the kept branch `origin/draft/methods-short-20261109`.

   The recovery log is `orchestration/receipts/short-paper-removal-main-20261121/``RECOVERY.txt`.
7. **Checks, from clean checkouts** of `45402896` and `f07cdb80b`. Logs: `orchestration/receipts/short-paper-removal-main-20261121/` (`GATES-*.txt`, `TESTS.txt`).
   - The same at both heads, PASS or rc 0:
     - pre-commit (21 checks);
     - `generate_manifest.py --check`, `verify_hash_bindings.py`, `control_plane_lint.py` and
       `live_doc_indexed.py --check --unrowed`;
     - `check_registry.py` and `results_index.py --check`;
     - SEC4-RECEIPTS 17/17 and its self-test (21 perturbations);
     - `make_values_fived16.py --check` and `--self-test`;
     - the containment self-test;
     - `build_all.sh`, rc 0 at both heads.
   - `test_build_all.py`, `test_check_sec4_receipts.py` and `tools/registry`: 130 of 130 pass at both heads.
   - The same failure sets before and after:
     - the `nd-unfolding` hash-binding and `fd_g` figure tests: 2 of 171;
     - `test_re2c.py`: 2 of 25, with the change of cause in step 2;
     - `docs/orchestration`: pytest's collection fails with INTERNALERROR.
8. **Products unchanged.** Built directly with latexmk at both heads (`BUILDS.txt`):
   - `main_note` (137 pages), `main_primer` (15) and `pet_note` (26) build with 0 errors, 0 undefined and 0 multiply
     defined references at both heads, and their `pdftotext` digests are identical.
   - `main_records` (60 pages, 0/0/0) differs only in the two estimator-registry citation cells, `paper_body.tex:56`
     to `sec_joint.tex:43`.
9. **Independent review**, read-only, of the family diff `45402896..f07cdb80b`: Grok 4.7 and Gemini 3.8 Flash
   (`REVIEW-*.txt`).
   - Both verdicts: **BLOCK**, on one point: the RE-2 spec reader. They found that the record misstated the tests'
     failure after the removal. Step 2 now states the change of cause; the pinned spec, code and test are not changed,
     and that choice is the director's.
   - **Resolved by the director (2026-11-21):** the BLOCK is accepted as recorded. The two tests already fail at
     `45402896`, where 238 of the 250 spec rows are stale. A change in the cause of an existing failure does not weaken
     a gate, and a skip edit to the pinned test would. The stale RE-2 spec goes on the follow-up list; it is not fixed
     here.
   - Neither found a weakened gate or a wrong test. Both confirmed the rebound checks read the same receipt
     quantities at the same or a stricter tolerance.
   - Their other findings were applied in this record's commit:
     - steps 7–10, and the logs in the repository;
     - the root `README.md` tree comment ("all three builds") and its containment sentence (strikes reach only the
       records document and the PET note);
     - the `records_estimators.tex` regeneration in step 2.
10. **Counts** (`COUNTS.txt`):

| | tracked files | Markdown files | Markdown lines |
|---|---:|---:|---:|
| before, `45402896` | 27,017 | 2,282 | 433,226 |
| after, removal `f07cdb80b` | 27,012 | 2,282 | 433,313 |

The removal is −5 files: two `.tex` files and three PDFs, none of them Markdown. The record's own commit adds the 8
files of `orchestration/receipts/short-paper-removal-main-20261121/`.

## Family A4, 2026-12-01

**Decision.** [`orchestration/DECISION-20261201-lane-a4-compaction.md`](orchestration/DECISION-20261201-lane-a4-compaction.md),
signed by the director (#1587), and its Amendment 1, signed in #1592.
- **Authority:** Joseph's 2026-11-30 "1. yes" (director session be6e903d) and DECISION-20261130c, which made the tag and
  the removals the director's call.
- **Families**, 256 paths:
  - **A4a:** 18 Aug–Sep `orchestration/runs/` directories (85 files).
  - **A4b:** 8 Aug–Sep `orchestration/state/` directories (56 files).
  - **A4c:** `final_design/results/smokeX`, `runtime_runs/20260910` and `source_audit_runs/{20260910,20260910-repaired,20260910-repaired-preservation}`
    (115 files).
- **Kept:**
  - Amendment 1 kept `results/dev3N` and `results/s3n`, which were in the first list of 369, because they have live
    readers (step 2).
  - A4d (`final_design/results/{predecessor_posthoc,step2int}`) is "not now".

1. **Enumeration.** The list is [`POST_PUBLICATION_REORG_A4_PATHS.txt`](POST_PUBLICATION_REORG_A4_PATHS.txt), sha256
   `ade97132…6ab0`. All 256 paths exist at the pre-removal `main`, `6717315f`.
2. **Dependencies.**
   - **The first scan missed readers.** A ripgrep scan at `056907c2` used 55,736 path and basename patterns, plus a
     bare-token code search per PET leaf name. That bare-token search was piped through `head -12`, which hid two
     readers of `s3n`. Both step-9 readers found those readers, and those of `dev3N`, before merge: Gemini as BLOCK,
     Grok as should-fix. The A3 record had already kept `s3n` for the same reason. The readers are listed in
     Amendment 1.
   - **Untruncated rescan.** The whole scan was then rerun untruncated over the PR head: one search per removed
     directory's leaf token, run over every file. Every hit was read. The counts per search:

| family | token | hit lines | files |
|---|---|---:|---:|
| A4a | `clausec-rerun-20260821` | 260 | 20 |
| A4a | `agy-g2-gate-verifier` | 189 | 24 |
| A4a | `agy-publication-redteam` | 343 | 22 |
| A4a | `gate5-rereview.hywFA5` | 12 | 8 |
| A4a | `agy-f17b-repair-grade` | 13 | 9 |
| A4a | `retired-worktree-archive-20260824` | 27 | 11 |
| A4a | `codex-school2-step3-independent-grader` | 13 | 9 |
| A4a | `agy-readiness-rerun` | 39 | 11 |
| A4a | `agy-f8b-impl-grade` | 43 | 12 |
| A4a | `agy-f17b-rgamma2` | 40 | 9 |
| A4a | `agy-f8b-final-tip` | 36 | 12 |
| A4a | `agy-f8b-soundness` | 27 | 12 |
| A4a | `gate5-review.atToYF` | 19 | 8 |
| A4a | `gate5-data-only-frozen-377c713` | 44 | 16 |
| A4a | `agent-A-standard` | 86 | 22 |
| A4a | `gate6-reconcile-56834281` | 36 | 20 |
| A4a | `gate5-data-only-frozen-abbf7e0` | 16 | 8 |
| A4a | `gate6traj-reconcile-56847059` | 52 | 33 |
| A4b | `preflight-20260906-r5` | 84 | 17 |
| A4b | `preflight-20260907-r5-followup` | 33 | 11 |
| A4b | `r5-capture-20260910` | 14 | 10 |
| A4b | `producers-oi126-r5` | 76 | 11 |
| A4b | `result-20260923-issue26-issue5` | 105 | 10 |
| A4b | `p3f-hpss-to-cfs-20260818` | 63 | 9 |
| A4b | `transport-probe-20260908` | 43 | 11 |
| A4b | `pm-inspection-test-evidence-20260908` | 14 | 9 |
| A4c | `smokeX` | 51 | 17 |
| A4c | `runtime_runs` | 315 | 18 |
| A4c | `source_audit_runs` | 430 | 20 |
| A4c | `20260910-repaired` | 235 | 15 |
| A4c | `20260910-repaired-preservation` | 35 | 11 |
| A4c | `/20260910/ in code` | 0 | — |

   - **Code hits.** 11 code files hit. Each is a comment, a docstring, a name that a test asserts is absent, or a
     NERSC `/pscratch` path:
     - `verify_f8b_attestation.py` and its test only compare the attestation path they are given;
     - four gate6 launchers (NERSC `/pscratch` defaults) and two launcher tests that assert a gate6 directory name is
     absent from their sources;
     - `gate2_queue_hedge_controller.sh` (a UUID name);
     - `reproduce_evidence.py` (`git show` at a pinned commit);
     - `test_uq_remediation.py`.
   - **Record files read by code.** 46 record files hit. Some of them are read by code: `RUNS.tsv`, `sessions.json`,
     and the gate3, gate4 and gate5 receipts. Those readers give identical results at both heads: `verify_receipt_artifacts`
     reports 0 missing and the same pinned inventory `49916d28…`. `test_cstat_data_only_predicates`,
     `test_b1_normalization_fix` and `test_pet_nominal_gate4_validator` show 369 passed and 1 failed at both heads, with
     the same pre-existing failure. The RUNS and sessions readers' tests pass 75 of 75. None resolves a removed path.
   - **Markdown.** 73 Markdown files hit, all prose. Two kinds of relative link pointed into a removed directory:
     - `OPEN_ITEMS.md`'s OI-131 `[evidence]` link to `state/p3f-hpss-to-cfs-20260818/` now points to that directory at
       `6717315f` on GitHub.
     - Four dated PET records, `nd-unfolding/pet/SOURCE_AUDIT_*-20260910.md`, link into `source_audit_runs/`. Dated
       records keep their bytes. The stub `source_audit_runs/README.md` names the tag.
   - **Hash bindings, at both heads:** 181 rows, `4231194a…`, ALL BINDINGS INTACT.
   - **Disclosed role-keyed producer pins.** Neither is gated, the receipts keep their bytes, and both producers are
     byte-identical at the tag:
     - `orchestration/state/RECEIPT-20260824-oi126-c-permutation-ensemble.json`, `run_provenance.producer_sha256`
       `823efe1e…cffe`. Check it with `git show evidence/lane-a4-2026-12-01-6717315f:docs/orchestration/state/producers-oi126-r5/c_perm_ensemble.PRE-5MEMBER.py | shasum -a 256`.
     - `orchestration/state/RECEIPT-20260824-oi126-c-permutation-ensemble-5member.json`, per-member `producer_sha256`
       `6546e599…930b`. Check it with `git show evidence/lane-a4-2026-12-01-6717315f:docs/orchestration/state/producers-oi126-r5/c_perm_ensemble.py | shasum -a 256`.
   - **Local worktrees.** None of them has an edit under an A4 path.
   - **NERSC** (2026-12-01T11:39Z, `login24`, cov2d ack `ACK-COV2D-LANEA4-20261201T113738Z`, recorded in the epoch's
     `nersc-ack.txt`):
     - `squeue --me` returned 0 jobs.
     - The 27 recorded scratch checkouts were scanned read-only with `git --no-optional-locks status --porcelain
       --untracked-files=no` over the A4 pathspecs. 24 were checked and none has an A4-path change. That includes the
       shared `MINERvA-OmniFold`, which contains 6 of cov2d's protected paths; no pathspec overlaps them, which the
       script checks at run time.
     - 3 have no `.git` and were not scanned: `MINERvA-OmniFold-fe`, `MINERvA-OmniFold-s5p` and
       `gate5-data-only-frozen-377c713`. The frozen gate5 path is a plain directory, not a git worktree. Nothing here
       touched it.
     - That scan's pathspecs covered the first list, a superset of this one.
     - The bound scripts are on branch `lane/lanea4-nersc-20261201` at `8f0f992a`, in
       `orchestration/state/lane-a4-20261201/nersc/` (`checks/nersc-branch-ls-remote.txt`). The returned outputs and their sums (`NERSC-OUTPUTS.SHA256`) are
       in the epoch directory.
3. **Internal references.** Family members cite one another (the agy VERDICT chain in A4a, the r5 preflight and
   follow-up in A4b, the source-audit manifests in A4c). Those references leave with the family.
4. **Evidence tag and recovery.**
   - **Tag:** annotated `evidence/lane-a4-2026-12-01-6717315f`, tag object `e3d20b17…`, on `6717315f`. It was pushed before the removal.
   - **Epoch:** `~/local-research/evidence-epochs/lane-a4-2026-12-01-6717315f/`, with a copy on NERSC at
     `/global/homes/j/josephrb/evidence/repository-epochs/lane-a4-2026-12-01-6717315f/`.
   - **Restores:** all 369 paths of the first list, a superset of the 256, were restored with matching sha256 three
     ways: from a fresh GitHub clone, from the bundle alone locally, and from the bundle alone on NERSC (`sha256sum -c`
     17/17).
   - **The two kept directories:** the 113 files of `dev3N` and `s3n` were put back from the tag byte-identical. Their
     blob ids at the PR head equal the tag's: 113 of 113 (`checks/kept-113-blob-check.txt`).
   - **Cited-commit audit:** the tagged tree cites 6,102 commits. 5,978 are reachable from pushed refs and 124 only
     from local refs, all in the bundle. 31 resolved to commits that no ref reached. They are anchored at local refs
     `refs/preserved/lane-a4-20261201/cited-*`, which were not pushed, and the bundle carries them.
5. **Surviving references.**
   - **Live docs:** four now name the tag: `OPEN_ITEMS.md` (two rows plus the OI-131 link), `.agents/skills/README.md`,
     `nd-unfolding/pm_inspection/README.md` and `nd-unfolding/Z_CONSTRUCTION_PLAN.md`.
   - **No reader of the 256 needed a note.** `summarize_dev.py` and `n2_table.py` were restored to their pre-removal
     bytes, because their directories stay. The immutable next-preparation readers read `s3n`, which stays.
   - **Dated records** keep their bytes, including records that quote A4 file digests.
   - **Scope change, not a weakening:** the 10 OUT-OF-SCOPE launcher rows of A4c leave
     `nd-unfolding/tests/s1_neither_inventory.tsv` with their files. `test_uq_remediation.py` goes from 132 to 122
     OUT-OF-SCOPE and from 340 to 330 NEITHER, with `REMOVED_WITH_A4C = 10`.
6. **Discovery route.**
   - `git show evidence/lane-a4-2026-12-01-6717315f:<old-path>`;
   - `CATALOG.md` *Family A4*;
   - stubs: `orchestration/runs/REMOVED-LANE-A4.md`, `orchestration/state/REMOVED-LANE-A4.md`,
     `nd-unfolding/pet/runtime_runs/README.md`, `nd-unfolding/pet/source_audit_runs/README.md`, and the *A4c* section
     of `nd-unfolding/pet/final_design/results/README.md`;
   - this section.
7. **Checks.** These are from clean detached worktrees: before is the pre-removal `6717315f`; after is the amended
   head `0e96d98b`, merged with main `12b29b02`. The logs are in `~/codex-reports/lane-a4-20261201/checks/`, under
   `before/` and `after2/`, with the 369-path head's in-place runs in `head369/` and its other runs in `after/`.
   - **CI:** every run step of `record-checks.yml`: 45/45 PASS at both heads.
   - **Hash bindings:** 181 rows, `4231194a…`, ALL BINDINGS INTACT at both heads.
   - **PET pytest** (`final_design`, `gbdt_comparison`, `generator_diagnosis`, `test_hash_bindings.py`, run from
     `nd-unfolding/pet/`): 309 passed, 3 failed, 9 skipped at both heads, with an identical failure set. The
     failures are `test_pfd_provenance_gate::test_committed_evidence_is_bound_end_to_end`, which fails from this
     directory on a `results/final/scored_fb/` path, and two in `test_step2_ensemble`.
   - **Run from their own directories:** `final_design/analysis/test_pfd_provenance_gate.py` gave 4 passed at both
     heads, and `state/next-preparation-20261009/pet/test_pet_q.py` gave 14 passed at both heads
     (`{before,after2}/pfd-provenance-inplace.txt`, `test_pet_q-inplace.txt`). On the 369-path head `60a8cee5` they gave
     3 passed / 1 failed and 12 passed / 2 failed (`head369/`), which is why Amendment 1 exists.
   - **Narrowed `nd-unfolding/tests`:** `test_typed_descriptor_source_audit`, `test_typed_token_comparison`,
     `test_token_packing_preflight`, `test_eavail139_sites`, `test_hash_bindings` and `test_uq_remediation` gave 373
     passed and 2 skipped at both heads.
     - The full suite was stopped at 24% after an hour on the before head; a full run on both heads would have taken
       several hours each. That partial log was overwritten by the narrowed run and is not retained. It was narrowed, as agreed with the director, to the files that read A4 paths or launchers.
     - The receipt readers from step 2 (`test_cstat_data_only_predicates`, `test_b1_normalization_fix`,
       `test_pet_nominal_gate4_validator`) gave 369 passed and 1 failed at both heads, with the same failure,
       `MainGuardPosition::test_every_test_module_has_its_main_guard_last` (`{before,after2}/receipt-readers-pytest.txt`).
   - **The readers of `RUNS.tsv` and `sessions.json`** (`test_generate_live_state*.py` ×3, `test_agentctl.py`): 75
     passed at both heads.
   - **`docs/orchestration`:**
     - Collecting the whole directory fails with the same pre-existing INTERNALERROR at both heads
       (`state/2d-closeout/stageC/production/evidence/smoke/test_launch.py:641`).
     - The top-level `test_*.py` files gave 929 passed and 26 failed at both heads, with an identical failure set:
       `test_wakerctl` (17), `test_deploy_oi135_watcher_swap` (3), `test_verify_receipt_artifacts` (3),
       `test_watch_slurm_array_resume` (2) and `test_usagectl` (1).
     - On the 369-path head, one run also showed an ERROR in `test_whose_row_clean_merge.py`
       (`after/orchestration-toplevel-pytest.txt`). Its guard reports the shared `.git/config` sha changing mid-run;
       other lanes were adding branch sections. A first isolated rerun repeated the ERROR, with the guard again
       reporting a config change (`after/whose-row-rerun.txt`). A second rerun, with the config's mtime recorded
       unchanged around each run, gave 55 passed at both heads (`whose-row-rerun2-summary.txt`,
       `{before,after}/whose-row-rerun2.txt`). The amended head's top-level run showed no ERROR.
   - **The checkout was left clean** at both heads.
8. **Products unchanged.** `build_all.sh` returns rc 0 at both heads. `main_note` is 70 pages, `main_primer` 16,
   `main_records` 146 and `pet_note` 26. All four `pdftotext` digests are identical to the before head's.
9. **Independent review.** There were two rounds, each read by Gemini (`gemini-4-hydrogen-xhigh`) and Grok
   (`grok-4.7`) on separate read-only copies, with input hashes unchanged after each read. All four reports and their
   prompts are kept verbatim in
   [`orchestration/receipts/lane-a4-removal-20261201/`](orchestration/receipts/lane-a4-removal-20261201/README.md).
   - **Round 1, on the 369-path head `60a8cee5`.** Gemini gave BLOCK (2 blocking) and Grok gave APPROVE WITH CHANGES
     (3 should-fix).
     - Both found live readers of `results/s3n` and `results/dev3N` (step 2). The response was Amendment 1, which
       restored both directories and reran the whole step-2 scan untruncated.
     - The other findings were corrected in this record: the narrowed suite's 2 skipped, the wording of the
       `whose_row` reruns, the evidence for the NERSC identifiers, the placeholder, and the counts at the final head.
   - **Round 2, on the amended head `8acbc8c9`.** Gemini gave APPROVE WITH CHANGES (3 should-fix) and Grok gave
     APPROVE WITH CHANGES (7 should-fix).
     - Neither found a reader, a wrong deletion or a weakened gate. Both confirmed that the deleted set equals the
       256-path list, that the tag and pointers resolve, and that the CI, PET, nd, readers, orchestration and build
       results match at both heads.
     - Their should-fixes were claims that the supplied logs did not witness. Each was either witnessed by a log
       produced by command or reworded:
       - the receipt-reader result (`{before,after2}/receipt-readers-pytest.txt`);
       - the before and 369-head in-place runs (`before/` and `head369/`);
       - the counts (`checks/counts.txt`);
       - the kept-directory blob check (`checks/kept-113-blob-check.txt`);
       - the NERSC branch (`checks/nersc-branch-ls-remote.txt`);
       - the `whose_row` narrative, now cited to its logs without the unlogged time;
       - the full-suite stop, now stated as not retained;
       - the `results/` path of the provenance failure;
       - the launcher wording in step 2.
10. **Counts.**

| | tracked files | Markdown files | Markdown lines | tracked bytes |
|---|---:|---:|---:|---:|
| before, merge base `12b29b02` (`checks/counts.txt`) | 33,801 | 2,798 | 483,442 | 1,219.44 MB |
| after, `0e96d98b` | 33,550 | 2,778 | 480,439 | 1,211.83 MB |

The change is −256 removed and +5 added (the path list and four stubs), so −251 tracked files. Markdown is −24 removed
and +4 stubs. These counts are before the step-9 record commit.

## Lanes B and C: the execution plan (2026-12-02; a plan only, no removals)

The execution plan for Lane B (the publication-results freeze) and Lane C (layout moves and removals) is
[`orchestration/state/reorg-bc-20261202/PLAN-lanes-B-C.md`](orchestration/state/reorg-bc-20261202/PLAN-lanes-B-C.md).
- **The target.** Lane B targets `note/v1`'s reviewed head, not `main`.
- **The order.** Readiness and preservation (B1, B2) run before publication. The `publication-results` tag (B3) comes
  only after Joseph's arXiv v1 posting and Zenodo publish are both done and verified, the director's ruling of
  2026-12-02. Journal submission does not gate B3.
- **Lane C.** Every Lane C family needs its own exact family decision and its own pushed evidence epoch on the actual
  `main` base, under this plan's 10-step gate.
- **The reads.** Four rounds of independent reads (Grok and codex-school; the fourth was the last under the director's
  cap) ended APPROVE WITH CHANGES from both, with no blocking item. Their prompts and reports are committed in
  `reads/r1/` to `reads/r4/`.
- **Nothing is moved, removed or tagged by it.**
