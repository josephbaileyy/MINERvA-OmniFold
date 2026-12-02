# DECISION 2026-12-01 — Lane A, round 4: remove three terminal families (A4a, A4b, A4c) under one new evidence epoch

Signed: director, 2026-12-01

**Recorded by** the director. **Drafted by** minerva-lib from its read-only proposal (base origin/main `056907c2`;
all paths unchanged at `50849266`).

## Authority

- **Joseph, 2026-11-30 (director session be6e903d, 2026-11-30T20:58:43Z / 21:08:55Z).** No record on `main` held this
  exchange, so this record is now its record.
  - **The director's question, verbatim:** "1. The cleanup now: should I scope a Lane A batch for the downtime? If so,
    you'd authorize the new evidence-epoch tag."
  - **Its context, from the same message:** "Lane A cleanup, limited to finished campaigns no v2 lane reads (old PET,
    P4, early campaigns). It can't touch anything that v2's bound packages reference," and "the existing evidence tag
    only covers material up to 08-20. Anything removed now needs a new evidence-epoch tag first."
  - **Joseph's answer, verbatim start:** "1. yes 2. yes, lets give it to codex-school2 and grok to see if they have any
    good edits/additions too." Item 2 answers a different question.
- **`DECISION-20261130c-joseph-relax-reserved-acts.md`** (main `dbf6dcb2`), §2, came later. It made tags and the
  deletion of unused data the director's to decide, with a DECISION record. The authority for this removal is
  therefore both Joseph's answer and the director's decision under 20261130c. §3 keeps the engineering safeguards as practice: a manifest
  and hash before any deletion, merges only at reviewed heads with CI green, and no history rewrite.
- **The plan's 10-step gate** applies in full to each family. Lane B (the publication-results freeze) and Lane C (layout
  moves) stay after publication.

## What is decided

1. **Three families leave `main`:** A4a, A4b and A4c, 369 paths in all. The exact list is
   `docs/POST_PUBLICATION_REORG_A4_PATHS.txt`, LC_ALL=C sorted, sha256
   `e32d7d4a9846f6c6dab9ec0317d623164becf023a28d8f25f1669b2250dd2f68`. That file is committed with the removal.

   | family | contents | files | MB |
   |---|---|---:|---:|
   | A4a | 18 `docs/orchestration/runs/` dirs, Aug–Sep 2026: `agent-A-standard`, `agy-f17b-repair-grade`, `agy-f17b-rgamma2`, `agy-f8b-final-tip`, `agy-f8b-impl-grade`, `agy-f8b-soundness`, `agy-g2-gate-verifier`, `agy-publication-redteam`, `agy-readiness-rerun`, `clausec-rerun-20260821`, `codex-school2-step3-independent-grader`, `gate5-data-only-frozen-377c713`, `gate5-data-only-frozen-abbf7e0`, `gate5-rereview.hywFA5`, `gate5-review.atToYF`, `gate6-reconcile-56834281`, `gate6traj-reconcile-56847059`, `retired-worktree-archive-20260824` | 85 | 0.75 |
   | A4b | 8 `docs/orchestration/state/` dirs: `p3f-hpss-to-cfs-20260818`, `pm-inspection-test-evidence-20260908`, `preflight-20260906-r5`, `preflight-20260907-r5-followup`, `producers-oi126-r5`, `r5-capture-20260910`, `result-20260923-issue26-issue5`, `transport-probe-20260908` | 56 | 2.77 |
   | A4c | `nd-unfolding/pet/final_design/results/{dev3N,s3n,smokeX}`, `nd-unfolding/pet/runtime_runs/20260910`, `nd-unfolding/pet/source_audit_runs/{20260910,20260910-repaired,20260910-repaired-preservation}` | 228 | 14.92 |

   `runs/gate5-data-only-frozen-377c713` is a record about the frozen NERSC worktree. It is not that worktree, which
   stays untouched, as the plan requires.
2. **One annotated tag** covers all three families:
   - **Name:** `evidence/lane-a4-2026-12-0X-<sha8>`.
   - **Target:** the pre-removal `main` commit, which is already on origin, so the tag publishes no new content.
   - **Message:** it names this record.
   - **Push:** only on the director's GO, after this record lands on `main`.
3. **A4d is not now.** A4d is `nd-unfolding/pet/final_design/results/{predecessor_posthoc,step2int}`, 121 files.
   - Its only reader is the deck generator `final_design/slides/make_final_deck.py`.
   - Keeping it costs little, and removing it would risk `test_final_deck_numbers.py` during Ben's read.
4. **Conditions on the removal PR:**
   - **Step 7 checks two machine-read citers of A4a members.** `docs/orchestration/RUNS.tsv` has 36 rows whose output
     field names an A4a dir (the July–August MIG-* and agy rows). It is read by `generate_live_state.py` and its
     tests. The rows stay as history, and step 7 shows that no reader resolves those paths. `docs/orchestration/state/sessions.json` is read by `agentctl.py`.
   - **Four live docs get a `git show <tag>:<path>` line:**
     - `docs/OPEN_ITEMS.md`;
     - `.agents/skills/README.md`;
     - `nd-unfolding/pm_inspection/README.md`;
     - `nd-unfolding/Z_CONSTRUCTION_PLAN.md`.
   - **A3-style two-line tag notes** go in the historical readers of A4c:
     - `final_design/dev/summarize_dev.py` (dev3N);
     - `final_design/dev/n2_table.py` (s3n; its S-N2 rebuild becomes a rebuild from the tag);
     - `state/next-preparation-20261009/pet/{check_independent,reduce_saved}.py` (s3n).

     None of these is hash- or blob-pinned. This must be rechecked at the removal head.
   - **A dependent test edit, stated in the PR as a scope change and not a weakening:**
     - the 10 OUT-OF-SCOPE rows of `nd-unfolding/tests/s1_neither_inventory.tsv` that name A4c launchers are removed;
     - `test_uq_remediation.py`'s composition and `CLASSIFIED_SINCE` go 132 → 122, because those launchers no longer
       exist.
   - **Dated records keep their bytes.** That includes receipts, pscratch survey listings, the IBUB and REF-C2C1
     rename ledgers, and `commit_inventory.json`. `MANIFEST.tsv` and `RESULTS-INDEX.tsv` are regenerated.
   - **Discovery route:**
     - a stub README at each removed root that has surviving siblings;
     - a *Family A4* section in `CATALOG.md`;
     - a section in `POST_PUBLICATION_REORG_PLAN.md`.

## The step-2 evidence this rests on

- **Reference scan.** ripgrep over a `git archive` of `056907c2`. It used 55,736 literal path and basename patterns
  across 141 candidate units. Each PET leaf name was also searched as a bare token in code, to catch constructed
  paths, and every hit was read.
  - No code, test, hash-pin or build reader of any A4a, A4b or A4c path exists in `main`.
  - `direct_token_comparison/reproduce_evidence.py` names `source_audit_runs/20260910-repaired`. It reads it with
    `git show 57b707b7:<path>`, so it does not depend on the tree.
  - `test_step2_ensemble.py` reads `configs/dev3N/`, not `results/dev3N/`.
- **Hash bindings.** A lister reusing `verify_hash_bindings.py`'s own collectors reproduced the live inventory: 181
  receipt rows, `4231194a…f0f9`, equal to the constants.
  - No A4 path is a bound file or the source receipt of a binding.
  - Two runs dirs were left out of A4a for exactly that reason: `stamp-reconcile-56695424` and
    `pet-typed-semantic-evidence-20260901`.
- **Worktrees.** None of the 7 local worktrees has an edit under an A4 path.
- **Open until the NERSC step:** `squeue --me` and the status of the scratch checkouts.

## Not proposed, and why

- **The rest of PET:**
  - Two v2 lanes read it. EAVAIL139's `test_eavail139_sites.py` reads `improvement_campaign/phase_{a,b}` and
    `configuration_comparison`. IBUCOV-F's `test_ibucovf_manifest.py` reads `final_design/resources`.
  - It has hash pins (`direct_token_comparison`, `configuration_comparison/receipts`, `final_design/banks`,
    `phase_b`).
  - Banks, decks, scalar and tests read `results/final`.
  - The note's `sec_pet_campaigns.tex` cites the tree.
- **Standard P4:**
  - `runs/standard-p4-verifier` is read at runtime by `nd-unfolding/p4_check_verifier_token.py`, and
    `run_p4_standard.sh` hard-gates on it.
  - It is on the protected surface.
- **Gregor:**
  - What remains is one reference `.md` plus the `pet2` adapters that PET code and tests import.
  - The branch content is already at `evidence/prepublication-excluded-gregor-b65f9ff2`.
- **`state/s5{c,e,n,p}` and `nd-unfolding/g2_fullevent`:** read by code and bound. `reproduction/s5p` is protected.
- **`docs/ben-research-presentation`:** it is Ben's, and it is left alone.

The honest scale: 369 files is about 1% of the tracked tree. The weight is live v1 and v2 evidence:
`state/measurement-paper` has about 12.7k files and `state/2d-closeout` about 7.8k. For Ben's read, the separate "start
here" guide is the larger help.

## The evidence epoch and the recovery proofs

1. **Local:** `~/local-research/evidence-epochs/lane-a4-2026-12-0X-<sha8>/`. It holds:
   - `full-tree-ls-tree.txt` and its sha256;
   - `origin-refs.txt`;
   - `local-branch-inventory.tsv`, `local-worktrees.txt` and `local-worktree-status.tsv`;
   - `family-blobs.tsv` (path, blob, sha256 for all 369);
   - `repository-all.bundle` (`git bundle create --all`, after the tag push) and `bundle-verify.txt`;
   - `cited-commit-reachability.txt`. Every resolved short sha in the tree must be reachable from a pushed ref.
   - `RECOVERY.md` and `SHA256SUMS`.
2. **Proofs:**
   - **Remote:** a fresh GitHub clone at the tag restores all 369 paths with matching sha256.
   - **Bundle:** an offline clone from the bundle does the same.
   - **After the removal:** both are repeated.
3. **NERSC:** `/global/homes/j/josephrb/evidence/repository-epochs/<name>/`.
   - The bundle and `SHA256SUMS` are copied one file at a time, then checked with `sha256sum -c`.
   - The 369 paths are restored from the bundle on NERSC.
   - `squeue --me` and the scratch-checkout status are recorded.
   - It runs as a bound script with its sha256, queued after N2 and the IBUCOV-F removal fetch in cov2d's queue. If
     the cert expires first, it waits for the next one; the local steps don't.
4. **Per family, steps 7–10 from clean checkouts of the pre-removal and removal commits:**
   - pre-commit;
   - `generate_manifest.py --check`, `verify_hash_bindings.py`, `control_plane_lint.py` and
     `live_doc_indexed.py --check --unrowed`;
   - the record-checks suites, `docs/orchestration` pytest and the PET pytest, with the same pass/fail set before and
     after;
   - `build_all.sh` with `pdftotext` digests unchanged;
   - one family-scoped independent read, from two model families where possible;
   - the tracked-file, Markdown-file and Markdown-line counts before and after.

## Not decided here

- No publication-results tag.
- No scientific result is promoted.
- No Lane C move.
- Nothing about A4d beyond "not now".
- Nothing about any family not named above.

## Amendment 1 (2026-12-01)

Signed: director, 2026-12-01

The text above stands as written. This amendment reduces A4c.

- **A4c is reduced.** `nd-unfolding/pet/final_design/results/dev3N` (65 files) and `results/s3n` (48 files) are kept
  on `main`. A4c is now `results/smokeX`, `runtime_runs/20260910` and `source_audit_runs/20260910*`, 115 files. The
  families total 256 paths: A4a 85, A4b 56 and A4c 115.
- **The new path list** is `docs/POST_PUBLICATION_REORG_A4_PATHS.txt`, sha256
  `ade9713258950251ed5c87fc68695eb754b7e55986d29c07e2c709e387ad6ab0`. It replaces the 369-path list named above. The tag
  `evidence/lane-a4-2026-12-01-6717315f` is unchanged. It holds every path of both lists.
- **The readers that keep them:**
  - `s3n`: `nd-unfolding/pet/final_design/analysis/run_final.sh:14` and `run_look1.sh:11` (`SEEDS=results/s3n`, passed
    to `build_evidence.py`; without it, N2 is silently INCOMPLETE); the `seed_runs` of `results/final/evidence_look1.json`,
    `evidence_look1_provisional.json` and `coverage_dev/evidence_final.json`, read by `analysis/decide.py` and
    `analysis/test_pfd_provenance_gate.py`; and the immutable `state/next-preparation-20261009/pet/check_independent.py`
    and `reduce_saved.py`, which `test_pet_q.py` runs.
  - `dev3N`: `nd-unfolding/pet/gbdt_comparison/pgc_fetch.py:40,62` and `pgc_dev_paired.py:38,76`.
  - Measured with `dev3N` and `s3n` removed: `test_pfd_provenance_gate.py`, run from `final_design/`, gave 3 passed and 1
    failed (4 passed before); `test_pet_q.py` gave 12 passed and 2 failed (14 passed before).
- **The miss and its cause.** The step-2 bare-token code search for these leaf names was piped through `head -12`, which
  hid `run_final.sh` and `run_look1.sh`. The A3 record had already kept `s3n` for that reason, and the proposal did not
  reread it. Both step-9 readers found the readers: Gemini as BLOCK, Grok as should-fix. The whole step-2 scan was then
  rerun untruncated, with each search's hit count recorded and every hit read. It found no other reader of the 256
  paths.

## Amendment 2 (2026-12-02)

Signed: director, 2026-12-02

The text above stands as written. This amendment replaces A4d's "not now" with a decision.

- **A4d is kept.** It is `nd-unfolding/pet/final_design/results/{predecessor_posthoc,step2int}`: 121 files, 10.14 MB.
  The director decided this on 2026-12-02.
- **The measured reason.** `nd-unfolding/pet/final_design/slides/test_final_deck_numbers.py` was run in a clean
  worktree of main `efdc6178`. It gives 4 passed with A4d present, and 2 failed and 2 passed with A4d moved aside.
  The failing cases are `test_every_number_recomputes_from_its_source` and `test_sources_unchanged_since_generation`,
  both on the full deck's `deck_numbers.json`, which recomputes its numbers from these files. The summary deck's two
  cases still passed. The logs are committed as receipts in `state/lane-a4-20261201/a4d-deck-test/`
  (`deck-test-with-a4d.txt`, `deck-test-without-a4d.txt`, and their `SHA256SUMS`). The worktree was restored clean
  afterwards.
- **Where it goes.** If A4d is ever retired, that happens in Lane C's post-publication deck retirement
  (`docs/POST_PUBLICATION_REORG_PLAN.md`, *Lane C*), under its own exact family decision. The summary deck's two tests
  must keep passing.
