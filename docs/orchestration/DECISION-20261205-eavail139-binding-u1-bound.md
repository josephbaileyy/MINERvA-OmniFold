# DECISION 2026-12-05: EAVAIL139 binding U1 (the wave-1 reruns) is bound; U-A may submit, and U-B follows P's fetch

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:** DECISION-20261130c, which makes this the director's; and DECISION-20261205-eavail139-binding3-p-bound,
which bound the P job, met CP1, and set CP2 (wave 1 fetched by 2026-12-08 18:00Z).

## What is bound

`EAVAIL139-BINDING-U1.md`, as merged by PR #1734. **M = `1e30cb91cce12a61f03217a01d4e730a791fa4f0`**. The director
re-hashed these files at M from git objects (sha256 prefixes), under `state/v2-20261130/eavail139/binding-u1/`:
- the binding text `EAVAIL139-BINDING-U1.md` `84cb0df2`;
- the driver `eavail139_u1_job.py` `9e1a15fa`, which imports binding 3's reviewed driver unchanged and adds one
  `rerun` kind;
- the bkg rebind tool `eavail139_bkg_rebind.py` `2398410e`, used by U-B only;
- `eavail139_u1.sbatch.template` `4a679cb7`;
- `eavail139_u1_connect.template.sh` `21d2fe00`, and the filled U-A connect `eavail139_u1_connect_ua.sh` `f0b45816`;
- `fill_connect_u1.py` `acca4ef5`, `make_config_u1.py` `576acbb6`;
- the eight U-A configs: lane0 `d7e5623f`, lane1 `22f181a7`, lane2 `e0c2532d`, lane3 `61e7dbe6`, lane4 `b98891bd`,
  lane5 `ad265a75`, lane6 `d4870b89`, lane7 `1f650381`;
- `protected-list.txt` `8573f1f7`.

**U-A** covers 2c Set A, 2c′ O5 and the 2a S1 pilot. It uses only binding 1's fetched products, so it does not wait
for P. Each lane first remakes B5 with B5's own historical producer, `s5c_dump_bkg.py` at fc8d1ee8, against A1, so
that the historical s5p_numerics accepts the pairing.

**U-B** covers 2e on P's mp1 v2 products, and 2f. Its configs are built from the COMMITTED P fetch, and they bind
here only as the builder and its rules; their bytes come to the director, and to cov2d's fence, after P's fetch.
- U-B pairs each patched npz with its unchanged reco-level bkg through `eavail139_bkg_rebind.py`. That tool refuses
  unless the bkg arrays are exactly {bkg_reco, bkg_w, bkg_nd, meta}, with shapes that fit, the source sha is the
  patched npz's own `eavail139_source_sha256`, and the reco-only premise is cited (s5p_input_dumps@c1cba7bf:157, 166,
  181; binding 1's MCreco C-NULL).
- 2f runs job A's exact historical argv at 2c960659. check_v2 is the validation, and fallback (ii) is not used.

Each producer runs at its historical pin from a detached deploy worktree, with its closure at that pin.

## Evidence, and the director's ruling on it

- **Reads.** Three rounds by codex-school2 and agy gemini-4-hydrogen-high.
  - Round 1 found 6 BLOCKERs and 6 MAJORs, all fixed. They included the bkg pairing gap, which became the in-lane B5
    rerun and the rebind tool.
  - Round 2 found 4 BLOCKERs, both families independently, all fixed. Two of them would have broken the run:
    the out dirs were never created, and U-B failed its producer-binding check.
  - In round 3 agy read READY. codex found 1 BLOCKER (an input dir outside the declared reused_dirs) and 2 MAJORs
    (the copy-receipt identity and the rebind's shapes), all fixed with tests and mutants.
- **The director's closure review** of the non-test diff, `5f5fcec4..4e38590d`, found it CLEAN. Under the stop rule
  it stands in for a fourth round.
- **Receipts.** The tests passed (driver 30, rebind 12, connect 11, builder 6), the mutants scored 43/43, and CI was
  rc 0 at 4e38590d and at the merge head 6a4f3df4.
- **cov2d's fence.** U-A's read set is CLEAR at 51f89b9c, and the byte re-check at 4e38590d is CLEAR. The only
  protected relation is FLUXU, via the patch tool's O_NOATIME `copy`. P and U-A have disjoint protected files, so
  running them concurrently is SAFE.
- **Stated limits:** a pre-existing product between the new-dir check and the producer's own check (another writer
  in our own namespace); the agy test-coverage items; rebind run standalone checks pairing, keys and shapes, not the
  arrays' production; and a hand-edited config, which is guarded by the FILES_SHA pins and the byte-identical
  rebuild.

## Order

The NERSC order is cov2d's, as the director adopted it on 12-05:
1. IBUCOV-F's bulk submit, then guard rev 7.
2. The P submit.
3. Guard rev 7.1, which exempts P's id for U-A's submit window only.
4. The U-A submit.
5. Guard rev 7.2, which drops that exemption.

U-B's fill and fence come after P's fetch. Each submit needs the director's GO, a single-use cov2d ack, AC, and an ON
block with no OFF gap before its fetch. CP2 is unchanged. If it misses, v1 keeps 135 MeV for the affected results.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.

## Amendment note, 2026-12-07: the exempt-P form of the U-A connect is bound (PR #1760)

**Signed** by the director, 2026-12-07T00:26:17Z. This is the note that DECISION-20261206-eavail139-v1-stays-135-o5-diagnostic,
item 4, said would bind the U1 amendment when #1760 merged.

**What is bound.** PR #1760 merged at `f614fe8b71a49d13b308af576fa3f8287d5f0f01` (2026-12-07T00:22:02Z). The director
re-hashed these two files at that commit (sha256), under `state/v2-20261130/eavail139/binding-u1/`:
- `eavail139_u1_connect.template.sh` `c1a77f0397e4c3249abdf7a2df650edf74c704aaab930eb13c10187ccc23febf`
  (it replaces `21d2fe00`);
- the filled U-A connect `eavail139_u1_connect_ua.sh`
  `f1802032fb46a73f82c2297f0130b9c1bb9423070d4ae0fa4f4ef786b79da759` (it replaces `f0b45816`).
Both are byte-identical to the reviewed head `0a287f96` (`git diff 0a287f96 f614fe8b` on the two paths is empty).
Every other file of binding U1 is unchanged.

**What the amendment does** (the director's ruling (b), 2026-12-06). U-A's connect may run while binding 3's P job is
queued or running, by naming P as an exempt pair:
- `EAV139_EXEMPT_JOBS` may hold at most one `eav139_` pair, named exactly `eav139_b3p`. Any other `eav139_` name
  (`eav139_u1a` included) or a second pair refuses. Foreign pairs work as before.
- The pair's job id must be the submission log's single `eav139_b3p` row, checked again before the second fence.
- `EAV139_COV2D_ACK_FILE` must be a regular file, not a symlink, that carries cov2d's ack id and the pair at word
  boundaries. Its sha goes into `code.txt` and a copy into OUT.

**Evidence.**
- The director's closure review of the non-test diff: CLEAN (2026-12-06T03:24Z).
- cov2d's re-fence of `f1802032` at head `0a287f96`: CLEAR (2026-12-06T03:26Z).
- Tests: `TestExemptP`, 12 cases on the real submission-log rows (`test-fixtures/eav139-log-20261206/`); the full
  `test_connect_u1.py`, 23 OK.
- Mutants: `mutants_u1_exempt_p.py`, 10 of 10 killed in a throwaway clone. The first run left 2 survivors; both were
  test defects, fixed and disclosed in the receipts (`receipts/local-20261206-exempt-p/`).
- Local CI at `0a287f96`: 46 steps, 0 failed. Hosted record-checks passed at the merged head `1e07b5ba`.
- Disclosure: the merge of main into the branch (`1e07b5ba`, a MANIFEST-only conflict) was committed in a shell whose
  `python3` was 3.14.6, not the usual 3.12.2. ibu-chi re-ran `generate_manifest.py --check --at-sha HEAD` and the
  pre-commit checks under 3.12.2 at that head: both pass.

**Scope.** This is for future concurrency only. U-A was submitted, ran and was fetched on the bound connect
`f0b45816`, after P had ended, so no result depends on the amended connect. A later use still needs the director's GO
and cov2d's single-use ack. Under cov2d's guard rev 9 (installed 2026-12-07T00:04Z), every unended job of ours refuses
a window unless its exact id and name are in the guard's own list, so the connect's exemption does not by itself open
a window: cov2d must also list the pair.

Binding authorizes nothing by itself.
