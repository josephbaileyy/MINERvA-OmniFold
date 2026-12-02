# Repository reorganization, Lanes B and C: execution plan (revision 4, final; proposal only)

r1 was drafted 2026-12-02 from main `efdc6178`. r2 answers both independent reads of r1: Grok, APPROVE
WITH CHANGES (12), and codex-school, BLOCK (11). Every finding was checked against the repository
before it was applied. §5 maps each finding to its fix.

r3 answers the confirming reads of r2: Grok, APPROVE WITH CHANGES (4), and codex-school, BLOCK (4). Each item was
checked against the repository first. §6 maps them.

r4 answers the confirming reads of r3: Grok, APPROVE WITH CHANGES (5), and codex-school, BLOCK (4). §7 maps them.
Every round's prompts and reports, from both readers, are committed verbatim beside this plan in `reads/r1/` to
`reads/r4/` (with `SHA256SUMS`). The run logs and input sha256 lists stay outside the repository in
`~/codex-reports/reorg-bc-20261202/reads/`.

Nothing is moved, removed or tagged by this plan. It turns `docs/POST_PUBLICATION_REORG_PLAN.md`'s Lanes B and C,
and the deferred designs recorded there, into steps that can run once the release is ready.

## 0. Governing rules

- **Who decides.** Under DECISION-20261130c, publishing (the arXiv posting, the Zenodo publish, the journal
  submission) and contact with anyone outside the lanes are Joseph's alone. Tags, family decisions and Overleaf syncs
  are the director's. Credentials that need Joseph's password, MFA or Duo, the NERSC cert renewal and the named
  Keychain items need his hands (DECISION-20261130c §4). Other credential operations are not reserved to him.
- **The order, a rule of this plan.** DECISION-20261130c separates tagging from publishing; it does not order them.
  This plan orders them. The publication milestone is the point at which **both** of these are done and verified:
  - Joseph's arXiv v1 posting;
  - Joseph's Zenodo publish of the deposit version he chose.

  Journal submission is a later act of his and does not gate B3. Journal acceptance is an outside outcome and gates
  nothing here. The sequence:
  - B1 and B2 (readiness and preservation) run before publication.
  - Joseph's publishing act comes next.
  - B3 (the tag) comes only after it, so that the tag names the version that was actually posted. A tag pushed earlier
    would claim a "publication-results" identity before there is a publication.
- **Lane C** covers layout moves, only after B3: one coherent family per commit, callers and references updated
  together, wrappers only where nothing byte- or path-checks the old location, PET and FPS last
  (`POST_PUBLICATION_REORG_PLAN.md`, *Lane C*).
- **The 10-step gate** applies to every Lane C family in full (`POST_PUBLICATION_REORG_PLAN.md:29–42`), with an
  exact family decision recorded first. C2 spells out each step.
- **Lane A4's lessons** (DECISION-20261201-lane-a4-compaction, Amendment 1; AGENT-INTERACTION-LOG T16):
  - never truncate a search whose absence of hits is the evidence;
  - reread earlier families' "kept because" records;
  - run each reader test at the working directory its producer uses;
  - require the same exception and missing path before and after, not only the same pass and fail counts.
- **Independent reads** use two model families where possible (DECISION-20261130c §3).

## 1. Lane B: the publication-results freeze, on `note/v1`

**Readiness needs Joseph's deposit choice first.** DECISION-20261201-v1-include-ptmc records an open choice for his
publish step: point to the repository records for the §3.1 test receipts, as v1 does, or respin one combined deposit
carrying C2C1, OOFVC and PTMC. He deferred it ("we can alwyas update the deposit … lets hold to do it all in two
weeks or whenever ben is done"). No lane respins, builds or uploads before he says so. The Zenodo readiness check
(B1.4, B1.6) therefore runs against the package he selects. Until he selects one, B1 is a dry run, and its result is
a readiness report, not a ready verdict. Readiness is bound to the governing requirements, not to a printed-note test:
- **Packet P7** of `docs/PUBLICATION_COMPLETION_RUNBOOK.md`: the note, primer, figures, tables and release manifests
  updated only from committed summaries and the validation ledger.
- **The runbook's independent final audit:** an independent verifier confirms its list, including that explicit final
  5D, 4D, FPS and PET adoption packets exist, and that every scientific claim is committed with its canonical
  evidence. The audit is recorded, or a governing disposition of its scope is recorded instead.

B1.5's links from printed values to records are necessary, but not sufficient.

**Target.** The posted v1 is built from branch `note/v1`, not `main`
(`docs/orchestration/DECISION-20261201-overleaf-v1-baseline.md`). v1 closed on main at `dbf6dcb2`. Main carries v2
text. Overleaf is the v1 copy. A new Ben edit on Overleaf goes back to Git by separate PRs to `note/v1` and to
`main`, and Git-to-Overleaf uses the three-way sync from `note/v1`. A main-only
change enters v1 only by a v1-inclusion decision, such as `DECISION-20261201-v1-include-ptmc.md`, which specifies its
own checks (including `limitations_export --check` and its receipt test). Every Lane B step
names the commit `V`, the reviewed head of `note/v1` that is posted.

### B1. Candidate readiness, before publication (each checked by command)

1. **The source closure of `V`.** Record:
   - the pushed `note/v1` commit `V` and the Overleaf revision (the sync log in
     `~/codex-reports/note-measurement/HANDOFF-overleaf.md`; port any Ben edit first);
   - **The synced Overleaf source against `V`.** The untransformed `.fls` closure of `main_note`, every figure and
     both bibliographies, as they stand on Overleaf, compared byte for byte with `V`.

   - **The transformed submission payload, frozen separately.** `build_all.sh --export-deposit` flattens the TeX, strips
     bibliography comments and builds inside the export directory, so it cannot equal Git by design. Freeze a file
     inventory (sorted per-file sha256, plus its digest) of the exact payload Joseph will submit, after its build
     cleanup. This inventory, not Git, is what B3.1 compares his submission against. It is presented to Joseph as a
     checklist item; the lanes never submit.

   PDF-text equality is a build comparison only. It is not the identity.
2. **The documents build from a clean checkout of `V`.** All four targets (note, primer, records, PET note; the
   short paper was retired 2026-11-21) build, with:
   - the posting-readiness gate (`check_posting_ready.py`), which plain `build_all.sh` does not run;
   - `check_note_records.py`, all PASS:
     - `pin`, which verifies that a full commit is reachable as an ancestor of the canonical checkout, then checks the
       tags, numbers and headings at that commit;
     - `entry-numbers --check`, the freshness check;
     - `entry-numbers --check-aux`, after the build.

     The `\recentry` calls are in the note's build closure. `records_entry_numbers.tex` defines the macro and the
     generated numbers, and `app_provenance.tex` supplies the tags.
   - SEC4-RECEIPTS, `make_values_*.py --check`, `check_frozen_numbers.py`, and the containment checks.
3. **The open-item state.** No release hold may be open in:
   - `docs/OPEN_ITEMS.md`, where the hold is in the `blocker` column;
   - `docs/CURRENT_WORK.md`, a bounded generated queue, so its source register is read, not only the view;
   - the RC11 inventory's open items: the package README's weight sections, ORCIDs, Ben's approval, the fixed
     release-commit link.

   Each hold needs evidence of closure or a recorded disposition that says why it no longer blocks. A DECISION that
   merely carries an item does not close it. Contact with Ben or any coauthor is Joseph's.
4. **Supported reproduction, with exit codes and verdicts compared.**
   - **s5p:** the supported run is tiers **A, B and D**; tier C is declared not run (`reproduction/s5p/README.md`).
     Require exit 0, and compare row outcomes, declared differences and non-grades with the committed fresh and
     relocated reports. Pin the full-history checkout, the environment, the input roots, the 2026-10-06 pins and the
     independent compare report. The independent report is a separate config operand, so it goes into B2's inventory
     and is re-rooted too.
   - **The release verifier:** run the packaged `code/verify_rc.py` from the extracted release root, not
     `publication/release/verify_rc.py`, which is its source.
   - **The rc11 replay:** `rc11/verify_rc11_replay.sh` logs a failed stage and can still exit 0 when control reaches
     its final `cd`. Its only early exit is `exit 9` when it cannot enter the extracted directory. Require, for Python 3.11 and 3.12 each:
     unpack, venv and pip rc 0; both `SHA256SUMS` exit codes 0; the verifier's exit code 0; and `VERIFY: PASS`. Better still, patch the wrapper to propagate the first failure, in its own reviewed change.
   - **The staged deposit, before Joseph's act (B1.6):** see below. `make_upload_manifest.py --check` alone compares
     generated text against the ref name `origin/main`, takes RC10 as a comparison input and never reads Joseph's
     weight copies, so it cannot bind `V` or the deposit.
5. **The canonical records land.** Every result the posted note prints ties to a committed record, through the
   quoted-value-to-artifact tie that the publication runbook (Packet P7) and OI-130 require. The `values*.tex`
   generator pins resolve, and SEC4-RECEIPTS passes.
6. **The staged public files, before Joseph's act.**
   - **Zenodo:** hash the complete staged file set of the package Joseph selected, the weights included, against a
     frozen upload inventory. The inventory is a committed list of file, sha256 and bytes. It is presented to Joseph
     as a checklist for his act; the lanes never upload or publish.
   - **Citations:** every release-critical public citation resolves before it is published, including the deposit
     README's fixed release-commit link, which must name a commit on origin.
   - **Records outside the deposit:** some v1 receipts are in Git but not in RC11 (the v1-inclusion decision). The
     inventory records that these are cited by repository path, and B3 confirms that those paths resolve on origin.

### B2. Fingerprint and preserve the untracked products, before publication

1. **A closed inventory, not a note-only extract.** Union, at `V`:
   - the note's inputs and result summaries: generator pins, SEC4 receipts, app_provenance records;
   - the deposit (the package Joseph selects) and both weight sets, each bound to its own committed receipt and
     preservation route:
     - EVW2D at `~/evw2d-deposit-20261126/out/` (UPLOAD-MANIFEST §G, 2D);
     - EVW5D at `~/evw5d-deposit-20261125-r2/evw5d/` (§G, 5D).

     Each holds its own `weights.npz`, with different sizes and digests. EVW5D's is not the `EXEMPT_BARE`
     `weights.npz`, which is EVW2D's run receipt.
   - the declared inputs and source routes of the supported replay (s5p's declared inventory: 401 lane-measured
     inputs and the tier-D file set);
   - the untracked products named in committed `SHA256SUMS*`, in receipt digest fields, and in product-path lists.

   Parse the actual manifests and receipt schemas, including compressed records. Reconcile each row as tracked,
   independently preserved, or unresolved. Absence from an extractor's output is not evidence of absence.
   `EXEMPT_BARE`'s 15 triples pin receipt *text*. Of them, only `weights.npz` (EVW2D) and `cov2d_Q_205.npz`
   (CENTER2D) name untracked products, and their bytes' digests come from those receipts' own SHA256SUMS. The other
   13 are key tokens, not files. CENTER2D's 16 fetched files are held outside the repo under a director-controlled
   retention rule, so list which remain required before any retirement.
2. **The inventory format.** Each row of `fingerprints.tsv` records:
   - the canonical source identity;
   - the expected and measured sha256;
   - the size;
   - the exact durable destination, meaning a path, or the HPSS archive and member;
   - the recovery route.

   Generate holder-specific check files (one `sha256sum -c` input per destination path set), and HPSS member lists
   checked for exact membership.
3. **Preservation.** Each required product gets a durable copy off scratch: CFS or HPSS for cluster products, and
   Joseph's deposit store for the package.
   - Reuse the copies already verified under `publication/release/preservation/`. That record distinguishes AnaTuple
     identities, copied data and the 10.5 TB simulation set kept by checksum only. Decide what the supported tier
     needs on those terms. The record establishes the retention rule and the recorded copy, not current custody, so check
   custody now.
   - Preserve or recreate symlink targets.
   - Check capacity and retention.
4. **Verification of every row.** Hash every destination file, and stream and hash every required HPSS member. A
   sample restore is an extra test, not the proof. Then re-run the supported reproduction with inputs re-rooted to
   the durable copies, the independent report included. The no-fallback requirement needs a trace, and today's
   scanner is not enough:
   - It checks only `scope.py`'s four `RECORDED_ROOTS`. The independent report sits under a fifth scratch prefix,
     `/pscratch/sd/j/josephrb/s5p-parallel-recompute/`. The committed relocated report
     (`reproduction/s5p/reports/reloc-3a80aa74/`) read that original route while its `trace-scan.json` showed 0
     recorded-root touches.
   - So the proof must show an observed read from the preserved independent-report route, and reject any read under
     the original report prefix as well as the four roots. The scanner is extended to do this, in its own reviewed
     change, before the proof counts.
5. **NERSC operations** follow the A4 pattern:
   - a bound script committed in git, with its sha;
   - cov2d's guard and ack token;
   - an explicit path list with no glob over protected roots, and `git --no-optional-locks`;
   - per-binding limits and exact operands;
   - sums of returned outputs recorded before reading;
   - science inputs: the exact source operands and permissions are bound before access, and the permitted reads are
     hashed before they are accepted or copied;
   - the cert, which is Joseph's.

### B3. The tag, after Joseph's publishing act

1. **Before the GO:**
   - **The posted bytes match the approved candidate.**
     - The source Joseph submitted to arXiv hashes to B1.1's export digest. Joseph supplies the submitted tarball,
       or the arXiv source download is used.
     - The published arXiv version's PDF is retained, its sha256 recorded, and its text compared with the build as a
       check.
     - The published Zenodo version's file set and hashes equal B1.6's frozen upload inventory.
   - **A DECISION records** the version-specific arXiv and Zenodo identifiers, `V`, and the B1–B2 evidence.
   - `V` and its whole ancestry must be on origin. In a fresh full clone, every release-critical commit-and-path
     citation (the note's records, the deposit README, UPLOAD-MANIFEST) resolves. Objects held only in a local bundle
     do not satisfy a publication citation: any such citation needs a pushed anchor, which is the director's call. A
     never-pushed stand-in commit is never pushed.
2. **The tag:** annotated `publication-results-YYYY-MM-DD` on `V`. Its message names the DECISION, the identifiers
   and `fingerprints.tsv`'s sha. It is pushed on the director's GO only, and alone. Afterwards, the tag object and the
   peeled target that origin returns (`git ls-remote`, with `^{}`) are compared for equality with the approved local
   annotated tag object and with `V`. Capturing them is not enough.
3. **The epoch,** with the full A4 set:
   - the full-tree inventory;
   - `origin-refs.txt`;
   - the branch, worktree and status snapshots;
   - the path, blob and digest inventory;
   - the all-ref bundle after the push, plus `bundle verify`, kept as an internal artifact;
   - the cited-commit reachability audit, plus a check that the bundle actually carries every internal object needed
     for recovery (A4 anchored no-ref commits under local refs that were never pushed). Internal bundle objects are
     kept distinct from the public citations that B3.1 verifies.
   - fresh-GitHub and bundle-only restore proofs;
   - the NERSC copy, by bound script, with a restore check on NERSC;
   - `fingerprints.tsv` and B2's proofs;
   - `RECOVERY.md` and `SHA256SUMS`.
4. **If science changes later:** the candidate identity is replaced by a reviewed successor tag and version. The
   final citations and the historical evidence stay recoverable, with no force-push and no history rewrite.
5. **Lane B moves and removes nothing.**

## 2. Lane C: layout moves and removals, after B3

### C0. The constraints, measured at `efdc6178`

**Hash bindings.** The inventory is 181 unique `(path, sha256)` rows, `4231194a…`.

| area | unique bound paths (raw receipt-pair occurrences) |
|---|---|
| `docs/orchestration` | 56 (79): 49 under `state/`, 7 top-level |
| `nd-unfolding/pet` | 46 (76), plus 17 shell and 3 python pins whose *targets* are PET; PET is also the *source* of 19 shell and 3 python occurrences |
| `2d-unfolding/playlist_manifests` | 24 (32) |
| `nd-unfolding/g2_fullevent` | 21 (41) |
| `nd-unfolding/tests` | 10 |
| `nd-unfolding/products` | 6 (59) |
| `omnifold_nn` | 3 |
| 15 single paths | `2d-unfolding/HANDOFF_bkg_negweight/hpss_recover_negweight.sh`, `2d-unfolding/minerva_paper_anc/{bin_mapping.txt,data_result_ptpl_2D_minerva_inclusive_6GeV.txt}`, `2d-unfolding/unfold_2d_omnifold_unbinned.py`, `3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job`, `measurement-paper/phase1/mp2/mp2_s1_dump.py`, `nd-unfolding/active_universe_5d/{fps/covariance/fps_publication_manifest.json,standard/candidate/std_component_manifest.json}`, `nd-unfolding/{adopt_unified_5d.py,s5e_analyze_candidate.py,sbatch_stamp_verify.sh}`, `nd-unfolding/pv-ladder/readouts/h2_definition.json`, `nd-unfolding/uq_5d/sbatch_digest_quoted_products.sh`, `setup_salloc_env.sh` (one path, pinned by 18 receipts; it names no analysis directory), `unbinned_unfolding/python/omnifold.py` |

`verify_hash_bindings.py` localizes each bound path in the tree. A row drops from the inventory when the receipt's
recorded path no longer localizes to a tracked file, so moving a bound target with no file left at the old path
drops its row. The design checks both outcomes: a move with the old path surviving, and one without. **A path map is necessary but not sufficient.** Any Lane C change that touches a bound target or source
needs a reviewed design covering every identity the verifier and tests enforce:
- the canonical inventory key, whether it stays the old path or deliberately changes;
- source-keyed drift waivers (`KNOWN_PREEXISTING`), and collectors' directory scopes;
- shell compare sites and the declared unwalked constants, and Python floors;
- the namespace field pins (44 in the current snapshot; the enforced floor is 30);
- frozen-receipt coverage;
- the 12 negative-control fixture paths and their hashes;
- `test_hash_bindings.py`'s reviewed revision quartets. Those resolve at their recorded revision and path, so a
  same-byte move of the target does not break them; a moved source can.
- receipt-artifact citations (`verify_receipt_artifacts.py`), including `EXEMPT_BARE`;
- unpaired role-keyed code digests, which are reported but not compared;
- independently checked bytes, such as the deck's source hashes.

The design must show before-and-after coverage deltas, with controls for vanished sources, missing or changed
targets, collisions and wrong bytes. A map plus a new expected count cannot silently waive any of these.

**Other constraints:**
- **The S1 launcher inventory** (`nd-unfolding/tests/s1_neither_inventory.tsv`) is keyed by path. A launcher move
  carries its row in the same commit.
- **s5p byte- and path-scope.** `reproduction/s5p/scope.py` `PRODUCER_FILES` requires byte identity at fixed checkout
  paths. That covers `3d-unfolding/genie/` (`gen5d_*` ×4, `run_gen5d_supplement.sh`, `compare_mec_eavail.py`,
  `mode_decomp_eavail.py`) and `nd-unfolding/s5p_{pairdiff,prefreeze,envelope,stage2_analyze,robust_labels,missing_sensitivity}.py`.
  Tier D reads the historical deploy blob and the checkout file at the *same relative path*, so neither a wrapper nor
  a move preserves it. These stay in place unless a separately reviewed migration proves both locations with
  unchanged bytes and reruns the affected tiers.
- **Frozen records' imports.** These import `2d-unfolding/uq` modules by name:
  - seven frozen records (the earlier census);
  - the stage-B grouped readout and the P4 and P5 diagnostics;
  - `compare_to_paper_fullcov.py`, `plot_2d_cross_section.py` and `re2/partc/re2c_run.sh`;
  - `plot_uncertainty_fig6_7_style.py`, a note figure producer;
  - KI-85's `ki85_compare.py`, which loads the literal `analyze_uq.py` through a guarded loader with a path-keyed
    expected digest. A wrapper at the old path would break strict replay.
- **Cluster paths.** Launchers and receipts name `/pscratch/sd/j/josephrb/MINERvA-OmniFold/<path>`. Cluster
  checkouts keep the old paths until they are re-checked-out, and receipts stay historical.
- **Filenames are provenance.** A moved or removed file keeps a discovery row from its old path, and
  `git show <tag>:<old-path>` is the citation. Immutable records keep their old wording, so the router must cover
  them.

### C1. Candidate families, in order (each under the full gate, each with its own family decision)

| # | family | paths | readers and blockers | proposal |
|---|---|---|---|---|
| C1 | Stage-1-era 2D launchers | `2d-unfolding/sbatch_analyze_MEFHC_final.sh`, `sbatch_analyze_MEFHC_universes.sh` | **No code caller**, by the untruncated scan in r1's reads. **Citations:** `AUDIT-FINDINGS-20260731.md:654`, `POST_PUBLICATION_REORG_PLAN.md:609–610`, the Sep-09 `commit_inventory.json`, four stage-F `f6-driver-p1/*2d-unfolding.sha256` inventories, the regenA4 `a4b_tree_check*.out` receipts, the REF-C2C1 rename ledgers, `next-preparation-20261009/structure/REPORT.md:56`, `uncertainty-preparation-20261008/d/dependencies.tsv:6`, `RUNS.tsv:230`, and the IBUB removal records `receipts-ibub/rm-ibub-20261123/inventory.txt:252,387` and `session.out.txt:258,393`, all records whose bytes stay historical. **What they do:** the final launcher writes `uq/uq_covariance.root` and `uq/universe_stage2_MEFHC/`; the universes launcher reads `uq_covariance.root` as optional input and writes universe-stage outputs; their shared universe glob mixes sweeps. | **Removal**, to its own family epoch on the actual main base (C2.1), on an exact family decision. The scan is re-run at that base. |
| C2 | A4d and the **full** deck | `final_design/results/{predecessor_posthoc,step2int}` (121 files) and only the full deck's own pieces in `slides/`, scoped file by file | **Measured 2026-12-02:** without A4d, 2 of the 4 `test_final_deck_numbers.py` cases fail. These are the full deck's two cases; the summary deck's two still pass. `slides/` has 11 tracked files in total: each deck has its own TeX, PDF, claim index and number record, and the generator `make_final_deck.py` and the parameterized test module are shared and must stay available to the summary deck. `make_final_deck.py:53–54` and the deck tex open or cite A4d. `summarize_dev.py` names `posthoc2/` only as a supplied-root template, so it does not open A4d. | **Keep.** Recorded by DECISION-20261201-lane-a4-compaction, Amendment 2 (director, 2026-12-02), with its deck-test receipts in `state/lane-a4-20261201/a4d-deck-test/`. If retirement is ever chosen, it is the one named exception to C7's PET-last rule, made by its own exact family decision. It needs all of: an exact director-approved scope; a disposition of the summary deck, whose 2 tests must keep passing; the surviving `posthoc2/` recovery mapping; a demonstrated `DEV_TABLES` rebuild from the right epochs, with the documented baseline differences; and the dated handoff's routes to the deck evidence preserved. |
| C3 | `nd-unfolding/` flat root, by sub-family | 482 root files: 269 `.py`, 129 `sbatch_*.sh` | `sys.path` inserts and S1 inventory rows; the bound root files `adopt_unified_5d.py`, `s5e_analyze_candidate.py` and `sbatch_stamp_verify.sh`; receipts citing launcher names; cluster checkouts | **Exclude** the six s5p `PRODUCER_FILES`, tier D's frozen modules and their import closure, and every PET- and FPS-coupled root file (FPS launchers and helpers such as `sbatch_fps_active_lateral_chain.sh` and `fps_build_publication_manifest.py`; they go with C7). For the remaining sub-families (for example `z_*`, `p4_*`, `uq_*`), move with an import-compat package or wrappers, each wrapper exercised as its real caller uses it (import, CLI, sbatch). Bound files need the C0 design. A design read comes first. |
| C4 | `gen5d` family | `3d-unfolding/genie/gen5d_{flux_reweight,flux_supplement,mode_components,to_rootpreds}.py`, `run_gen5d_supplement.sh` | s5p's byte- and path-scope (C0); `repro_s5p.py:561` imports and `:719` launches; the live `gen5d_v3.py` inserts its own directory (`:45–46`) and imports `gen5d_flux_reweight` (`:113`, `:130`, `:227`); the frozen `cap_share.py` imports from a scratch export, which must keep its route | **Do not move** (the earlier deferred design's recommendation). If ever reconsidered, follow that design: the destination `nd-unfolding/gen5d/` with the five basenames kept; no wrapper; `scope.py`, `repro_s5p.py` and `test_repro_s5p.py` updated in the same commit, with producer bytes unchanged; the README layout line and the CATALOG and plan discovery rows follow as the design's later step; a route for `gen5d_v3.py`; s5p tiers A, B and D before and after. |
| C5 | 2D `uq/` modules | `2d-unfolding/uq/{analyze_uq,analyze_universes,_ours_only_chi2,reported_cells}.py` | all the C0 importers, plus KI-85's digest-guarded loader | **Do not move.** If ever reconsidered, the KI-85 guard first needs an approved migration. Then test the real CLI calls and the full exported names, and run `test_reported_cells.py` and `test_final_rollup_full_refusal.py`. |
| C6 | `docs/orchestration/` top level: a router, plus an **allowlist** archive | 805 top-level files; `state/` (25,120) stays | 167 top-level files are classed `ARCHIVAL` (164 terminal, 3 superseded). The class is a generator default and is unsafe as a selector: it covers the tracked `.gitignore`, which governs live paths under `state/` and `runs/`, and the hash-bound `PREDECLARATION-20260815-oi126-push-vs-extraction.md`. The note's records print original paths. `state/` readers include `p4_evidence.py`'s `merged-input-hashes` read and the binding verifier; `tests/conftest.py` only cites a receipt in a comment. | An **exactly reviewed allowlist** of terminal documents. It keeps operational files (`.gitignore`, generators, verifiers), files with inbound readers, and bound files. If the PREDECLARATION is ever moved, it gets the C0 design, and its receipt stays unchanged. Override keys, canonical successors, generated indexes, relative links and the root `orchestration` alias are reconciled. |
| C7 | PET and FPS (last) | `nd-unfolding/pet` (5,217 files), `nd-unfolding/uq_fps`, the `active_universe_5d/fps` manifest and receipt tree, and the FPS flat-root scripts | 46 unique bound PET paths plus 20 pins; EAVAIL139's `test_eavail139_sites.py` and IBUCOV-F's `test_ibucovf_manifest.py` read PET paths; PET's own banks, final results, scalar readers and test inventory; the PET note | **Last.** Only after the v2 lanes that read PET close, and with the C0 design. PET and FPS paths are excluded from every earlier batch, except a C2 retirement made by its own exact family decision. |

### C2. Method for every family

1. **The family decision**, recorded by the director, names the exact scope and **its own pushed epoch**. The B3 tag
   cannot serve: it fixes the `note/v1` tree, and main differs from `note/v1` by design (the v1 baseline and the
   selective v1 copies). Each family therefore gets an annotated evidence tag on the actual pre-change main commit,
   with the A4 epoch set. It is pushed before any change. Before mutation, each candidate's blob id and sha256 at that
   base are compared with the epoch, and the family is held if the comparison fails. The B3 publication identity stays
   separate and is never moved.
2. **The untruncated reader scan.** One search per path, leaf token and basename over every file, with each search's
   hit count recorded in a ledger and every hit read. It covers:
   - built paths: `os.path.join`, `Path /`, f-strings, shell variables and globs, each expanded in the ledger;
   - records consumed by code, by looking up each hit record's own readers;
   - Markdown links;
   - **consumers that enumerate rather than name.** A consumer that lists a directory or matches a pattern never names
     the candidate. Examples: `test_uq_remediation.py`'s S1 discovery and composition pins (`:3576–3580`,
     `:3779–3790`, `:3927–3930`), and the flat-root `sbatch_*.sh` marker scan. Each enumerator is run with the
     change (and the wrappers) in place, and its exact-set result recorded.
   - indirect machine-readable records, compressed records, and symlinks;
   - earlier families' "kept because" sentences;
   - dirty tracked and untracked files in all local worktrees;
   - queued jobs, writers and their resolved inputs and checkouts, including frozen non-git directories, checked
     read-only by bound script on NERSC.
3. **Reference classes.** References are sorted into internal, surviving live, and historical. Surviving live
   references must resolve, and immutable records get a local router entry.
4. **The constraint check** against C0, including the binding design wherever a bound target or source is touched.
5. **For a move:**
   - the path map is committed, and every caller is updated in the same commit;
   - a wrapper is allowed only where no byte- or path-scope forbids it, and is exercised as the real caller uses it
     (import, CLI, launcher, scheduler semantics);
   - each old entry point gets a recovery test;
   - discovery rows run from old to new.

   A map entry alone preserves no caller.
6. **For a removal:** every path is at the epoch, restore proofs come from GitHub and from a bundle, and the discovery
   route is in place.
7. **Checks from clean checkouts before and after,** attached to the reviewed head and rechecked after any rebase:
   - record-checks (all steps);
   - affected lint, fixtures, dry runs and normal entry points;
   - **The merge gate.** Green CI and an independent read are required on the exact head being merged. Any new
     commit, whether a rebase, a merge of main or a fix, invalidates both, and the affected checks and the read are
     run again.
   - the family's own tests and every reader test wherever it lives, in the normal suite and at the working directory
     its producer uses (for example `final_design/` for the provenance gate). Test IDs, skips and failures are
     retained under the same environment. The same exception and missing path must appear before and after, not only
     the same counts.
   - `build_all.sh` with all four `pdftotext` digests, plus a comparison of the scientific products;
   - the affected reproduction tiers, with identical verdicts.
8. **Coverage demonstration, once, before the first family runs.** On a disposable tree, remove A4's known-read
   directories (`results/s3n`, `results/dev3N`). The scan and gate above must find `run_final.sh`, `run_look1.sh`,
   the `seed_runs` of `results/final/evidence_look1.json`, `evidence_look1_provisional.json` and
   `coverage_dev/evidence_final.json`, `pgc_fetch.py`, `pgc_dev_paired.py`, and the failing `test_pfd_provenance_gate.py`
   (from `final_design/`) and `test_pet_q.py`. A miss means the method is not ready.
9. **Then:**
   - a two-family read of the family diff;
   - the three before-and-after counts (tracked files, Markdown files, Markdown lines);
   - the gate record in `POST_PUBLICATION_REORG_PLAN.md`.

### C3. Recovery proof (each family)

- A fresh GitHub clone at the post-change commit, with the family's epoch tag, restores every old path with matching
  sha256.
- A bundle-only clone does the same.
- For a move, every old import or launch path resolves through its exercised wrapper or a reviewed migration.
- `git show <tag>:<old-path>` works for each discovery row.

## 3. What can be done now

**Now, before publication:**
- B1 and B2 against the current `note/v1` head, as a dry run. The result is a readiness report, not a ready verdict,
  until Joseph selects the deposit package. Nothing is tagged.
- The C0 binding-identity design, which needs its own design read.
- C1's reader scan.

**After Joseph's publishing act:** B3 runs first, then the Lane C families.

## 4. What r2 does not decide

- Joseph's deposit choice (repository records, or one combined respin), and its timing. They are his, and B1.4 and
  B1.6 wait on them.
- Whether C2, C3, C6 or C7 run at all. Each needs its own exact family decision.

## 5. The findings of the r1 reads and their r2 dispositions

| # | source | finding | r2 |
|---|---|---|---|
| 1 | codex B1 | readiness gated after the act it gates; a DECISION "carrying" is not closure | §0 order; B1 and B2 before publication; B1.3 requires evidence of closure |
| 2 | codex B2 | the posted source is `note/v1`; text equality is not identity; four targets; posting-readiness and records checks | §1 target `V`; B1.1, B1.2 |
| 3 | codex B3 | replay commands can accept failure | B1.4 (tiers A/B/D, packaged verifier, wrapper exit codes, deposit bytes) |
| 4 | codex B4 | note-only enumeration; EXEMPT_BARE pins text | B2.1 |
| 5 | codex B5 | `fingerprints.tsv` not checkable; sample is not proof | B2.2–B2.4 |
| 6 | codex B6 | tag exposure, bundle-only objects, missing A4 epoch parts | B3.1–B3.4 |
| 7 | codex B7 | method does not implement the 10-step gate | C2 rewritten step by step |
| 8 | codex B8 | path map covers one identity of many | C0 binding design |
| 9 | codex B9 | C2 too broad; summary deck | C1 row C2 |
| 10 | codex B10 | C3 and C7 overlap; s5p scope | C0 s5p scope; C3 exclusions; C7 scope |
| 11 | codex B11 | ARCHIVAL selector unsafe | C6 allowlist |
| 12 | codex SF / Grok 1 | binding counts are raw pairs | C0 table |
| 13 | codex SF / Grok 3 | C1 "cited only" | C1 citation list |
| 14 | codex SF | gen5d_v3 importer, cap_share route | C4 |
| 15 | codex SF | more uq consumers; KI-85 digest loader | C0, C5 |
| 16 | codex SF / Grok 11 | cwd rule; same exception and path | §0, C2.7 |
| 17 | Grok 2 | `setup_salloc_env.sh` is not a flat-root reader | C0 table note; removed from C3 |
| 18 | Grok 4 | EXEMPT_BARE has 2 products, 13 tokens | B2.1 |
| 19 | Grok 5 | the S1 inventory path | C0 |
| 20 | Grok 6 | `\recentry` location | B1.2 |
| 21 | Grok 7 | no blocker flag | B1.3 (`blocker` column) |
| 22 | Grok 8 | C6 readers; bound PREDECLARATION | C6 |
| 23 | Grok 9, 10, 12 | `summarize_dev` reader; the order is this plan's rule; the C3 `s5*` wrappers | C1 row C2; §0; C0 and C3 |

## 6. The findings of the r2 confirming reads and their r3 dispositions

| # | source | finding | r3 |
|---|---|---|---|
| 1 | codex B1 | no determinate release gate; the deposit choice; adoption evidence | §0 milestone (arXiv v1 and Zenodo, both verified); §1 deposit choice and readiness; §3, §4 |
| 2 | codex B2 | the posted bytes could differ from the candidate | B1.1 export digest; B1.6 staged file set and citations; B3.1 posted-byte checks |
| 3 | codex B3 / Grok 1 | EVW5D's path | B2.1 (both sets, each bound to its receipt) |
| 4 | codex B4 | Lane C has no epoch on main's actual bytes | C2.1 per-family epoch on the pre-change main; C1 row C1; C3 |
| 5 | Grok 2 / codex | the A4d attribution | C1 row C2 (this plan's proposal; the recorded "not now"); the C7 exception |
| 6 | Grok 3 / codex | IBUB citations | C1 row C1 |
| 7 | Grok 4 / codex | consumers that enumerate | C2.2 enumerators |
| 8 | codex | the coverage demonstration on A4's known readers | C2.8 |
| 9 | codex | credential scope; the `entry-numbers` commands; the v1-sync wording; rc11 exit nuance; tag-object capture; bundle internals; the independent report operand; the relocation trace; custody; field-pin floor; unpaired role digests; test IDs; the `gen5d` migration detail and line numbers | §0, B1.1, B1.2, B1.4, B2.3–B2.4, B3.2–B3.3, C0, C1 row C4, C2.7 |

## 7. The findings of the r3 confirming reads and their r4 dispositions

| # | source | finding | r4 |
|---|---|---|---|
| 1 | codex B1 / Grok 3 | readiness bound to a printed-note test | §1 readiness: P7 and the independent final audit (adoption packets) |
| 2 | codex B2 | the B1.1 operand: the Overleaf closure versus the transformed payload | B1.1: the Overleaf source compared with `V`; the export payload frozen separately for B3.1 |
| 3 | codex B3 | the merge gate on the exact head | C2.7 merge gate |
| 4 | codex B4 | the trace misses the independent report's prefix | B2.4: scanner extension and an observed read of the preserved route |
| 5 | Grok 1 / codex | `slides/` count scope | C1 row C2 |
| 6 | Grok 2 / codex | the A4d agreement had no source | now recorded: DECISION-20261201-lane-a4-compaction Amendment 2, cited |
| 7 | Grok 4 | gen5d README and CATALOG on the design's later step | C1 row C4 |
| 8 | Grok 5 | name all three `seed_runs` JSONs | C2.8 |
| 9 | codex | rc11 `exit 9` scope; remote tag-object equality; the row-drop condition; the model metadata source | B1.4, B3.2, C0, preamble |

## 8. The round-4 confirming reads (the last round, under the director's cap)

Grok: APPROVE WITH CHANGES (2). codex-school: APPROVE WITH CHANGES (2). No blocking item remains. Both asked for the
same two fixes, applied in this final text: cite Amendment 2 directly rather than a PR number, and give the read
logs' location instead of model ids written into the plan.
