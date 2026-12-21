# G0 declaration, DRAFT: AnaTuple proton-branch fill and generator inputs (tier3-design, 2026-12-20)

**Status: DRAFT, not an ask.** This is pull-forward preparation for gate G0 of the v2.1 proton-multiplicity program
(`../proton-multiplicity-scope-20261219/SCOPE.md`, #2386 plus the #2393 addendum). It starts no job, no read and no
NERSC action. The SCOPE rule stands: "G0 comes to the director as its own package when v2.1 opens". Until then this file
stays a draft, and its STOP rules are proposals, not frozen. The package still needs a producer script, tests, mutants
and a sha (SCOPE §5). Section 5 lists what is not done.

Every repo citation below is checked by `check_citations.py` (in `../../../cresp-axis-check-20261219/`) against
`citations.tsv` in this directory. Its output is `citations-check.txt`.

## 1. What G0 must answer

From the SCOPE G0 row: "Do the AnaTuple proton branches hold real values for our selected events, in all 12 playlists?
Where do the raw generator inputs live after the 12-17/18 purges?". Any unfilled branch means STOP.

The checks come from two places:
- T3 §2 names three items as "Not yet verified":
  - whether the branches are filled for our selected events;
  - array length, which the survey JSON does not give;
  - whether 2B–1P match 1B.

  T3 says "Phase 0 checks all three" (T3 :57-62).
- LR §3 asks where the raw generator inputs live after the purges: "Phase 0's first check" (LR :46-47).

## 2. The branches checked

The 20 branches below, taken from the 1B survey (`branches_fhc_mc_1B.json`, `branches_fhc_data_1B.json`), tree
`MasterAnaDev`. Each name and type was read from the JSON, not typed from memory. The data file has all of them except
`truth_N_proton`.

| group | branches (type) |
|---|---|
| leading candidate (scalar) | `MasterAnaDev_proton_score`, `_score1`, `_score2`, `_T_fromdEdx`, `_P_fromdEdx`, `_theta`, `_calib_energy` (Double_t); `MasterAnaDev_proton_prongType` (Int_t) |
| secondary candidates (array + `_sz`) | `MasterAnaDev_sec_protons_proton_scores`, `_proton_scores1`, `_T_fromdEdx` (Double_t[]); `MasterAnaDev_sec_protons_prongType` (Int_t[]); each with its `_sz` (Int_t) |
| track counts (scalar) | `VertexTrackMultiplicity`, `multiplicity`, `MasterAnaDev_BlobNTracks` (Int_t) |
| truth, MC only | `truth_N_proton` (Int_t) |

The upstream systematic-shift branches (`*_score1_{Birks_bias, …}`) are left out of G0. Phase 3 needs them, and G0
would only double its own output to cover them. **Proposed:** phase 3's own declaration checks them.

## 3. The checks and their STOP rules (proposed)

**G0-A. Presence and schema, all 12 playlists (metadata only).**
- For one MC and one data AnaTuple per playlist, the input file exists. Its tree `MasterAnaDev` lists every branch in §2
  with the surveyed type.
- This reads only the file's header and branch list (TTree::GetListOfBranches), and no events. So all 12 playlists cost
  about one connect, not 12 playlist passes.
- STOP: any file is absent, any branch is missing, or any type differs. The output names the playlist and the branch.

**G0-B. Fill on selected events, playlist 1B, MC and data.** For each scalar branch, over the selected events, record:
- n_selected;
- n_nonfinite;
- the number of distinct values;
- the three most frequent values with their counts;
- min and max over the events not at the most frequent value.

STOP rules:
- any n_nonfinite > 0;
- a branch takes a single value on every selected event (constant, so not filled).

The fraction of events at the most frequent value is **reported, not graded**. Many selected events legitimately have no
proton candidate, so a default value is expected. Phase 1's declaration decides how defaults are handled, using this
number.

**G0-C. Array lengths, playlist 1B, MC and data.** On every selected event:
- for each array branch, the stored length equals its `_sz` value;
- the four secondary-candidate arrays have equal lengths.

STOP: any mismatch, reported with the count of events affected. The distribution of `_sz` over 0/1/2/3+ is reported.
This settles the survey's third column, which reads 1 for every branch (T3 :59).

**G0-D. Generator inputs (LR §3), listing only.**
- LR supplies a committed list of the raw input paths for the five predictions (GENIE 2.12.10 CV and MEC, Tune v1,
  NuWro, GiBUU).
- G0 checks only that each path exists, and records its size and mtime. No file is opened.
- **Proposed consequence:** an absent input does **not** stop G1, because G1 uses only the MC and data AnaTuples. It is
  carried to G2 as a regeneration cost next to the re-flatten.
- This differs from "Any unfilled branch → STOP", which applies to G0-A to G0-C only. **The director decides it (open
  item O2).**

**Order.** G0-A runs first. If G0-A stops, nothing else runs. G0-D is independent of the others.

### 3a. The STOP rules, by ID (proposed)

This table is the one list of G0's STOP rules. `read_g0.py` starts every STOP reason with the rule's ID, from its
`STOP_RULES` map. `test_read_g0.py` plants one case per rule and checks that the named check stops with that ID. It also
checks that this table, `STOP_RULES` and its own table name the same IDs, each with the same check. A rule added here,
or in the reader, without the other and without a planted case fails the test.

| ID | check | STOP when |
|---|---|---|
| A1 | G0-A | an input file is absent (playlist, sample) |
| A2 | G0-A | a branch of §2 is missing |
| A3 | G0-A | a branch's type differs from the survey |
| A4 | G0-A | a branch row that §2 does not list for that sample (e.g. `truth_N_proton` in data) |
| U1 | G0-U | no selected events for a sample (§4 (a): the dump product is absent or empty) |
| U2 | G0-U | a duplicate identity among the selected events (§4 (b)) |
| U3 | G0-U | a duplicate identity in the AnaTuple (§4 (b)) |
| U4 | G0-U | a selected identity not found in the AnaTuple |
| U5a | G0-U | the selected set's 1B data rows differ from the bkgaware 1B event loop's data rows (EXACT; PROTON-G0-O5-AMEND) |
| U5b | G0-U | the selected set's 1B signal-reco rows with sim_pass != 0 are FEWER than the bkgaware 1B ones (inclusion; PROTON-G0-O5-AMEND-2) |
| U5c | G0-U | the selected set's 1B background rows EXCEED the merge-completeness JSON's plain 1B count (inclusion; -AMEND-2); NOT CHECKABLE (reported, a declared limit) when the JSON is absent or ambiguous |
| B1 | G0-B | a non-finite value |
| B2 | G0-B | one value on every selected event (n_distinct ≤ 1, or the mode's count equals n_sel) |
| B3 | G0-B | a row inconsistent with itself or with G0-U (n_sel differs, or top counts exceed n_sel) |
| C1 | G0-C | a stored array length differs from its `_sz` |
| C2 | G0-C | the four secondary-candidate arrays differ in length |
| C3 | G0-C | a row inconsistent with itself or with G0-U (sz_hist does not sum to n_sel, or n_sel differs) |
| D1 | G0-D | the rows do not match limitation-resolver's list (a wrong path or an extra label) |

These are not STOPs:
- an absent generator input, which is CARRY to G2 (O2);
- a missing row or a nonzero producer rc, which make G0 INCOMPLETE, not PASS.

G0-U applies to design (iii) only. Under design (i) its rules would be replaced when O1 is ruled.

## 4. Producer design (proposed; the choice is the director's, open item O1)

"Selected events" must mean exactly the events the v2 loop selects: `michelcuts.isMCSelected(...)` in the MC
reco-signal loop, the same call in the MC background loop, and `michelcuts.isDataSelected(...)` in the data loop
(`runEventLoopOmniFold.cpp:1152,1447,1587`). The MC selected set is the union of the signal and background reco rows.

**(iii) Preferred: match by event identity, with no event-loop change and no loop pass.**
- The point-cloud dumps already store event identity for every selected row:
  - MC: `mc_run`, `mc_subrun`, `mc_nthEvtInFile`, in the reco-signal tree (`runEventLoopOmniFold.cpp:1033-1035`,
    filled at `:1292-1294`) and in the background tree (`:1390-1392`, filled at `:1512-1514`);
  - data: `ev_run`, `ev_subrun`, `ev_gate` (`:1573`, filled at `:1608-1610`).
- The AnaTuples carry the same identity branches (`branches_fhc_mc_1B.json:20270,20275,20310`;
  `branches_fhc_data_1B.json:18205,18210,18225`).
- The G0 producer therefore reads only the §2 branches and the identity branches from the 1B AnaTuples. It keeps the
  entries whose identity is in the existing dump's selected set. The event selection is never re-implemented.
- **Two things G0 itself must confirm, each with a STOP:**
  - (a) the 1B point-cloud dump product still exists after the 12-17/18 purges, and the sha256 of its event table is
    recorded;
  - (b) the identity is unique among the selected events and in the AnaTuple. A data gate can hold several slices, so
    (`ev_run`, `ev_subrun`, `ev_gate`) may not be unique. On a duplicate, G0-B/C stop for data and fall back to (i).

**(i) Fallback: an env-flagged block in the event loop** (in the form of the existing `MNV101_DUMP_*` switches).
- It accumulates the §2 statistics inside the two selection loops.
- Cost: the T3 phase-0 row, ~0.06 GPU node-h for one playlist, MC + data (T3 :161).
- Risk: it edits the pinned v2 loop. It needs a byte-identity test with the flag unset, and the login-pin re-pin.

**(ii) Rejected:** a standalone macro that re-applies the cuts. It would re-implement the selection, and could drift from
v2.

**Compute.**
- (iii) reads branches, not events through the loop.
- The 1B MC file is 21,456,672,032 bytes (`branches_fhc_mc_1B.json:3`). Reading about 30 branches of its 184,276
  `MasterAnaDev` entries is far below a full pass.
- The target stays the T3 row: one connect, GPU m3246_g. No cost basis for (iii) is measured, so the T3 figure
  (~0.06 GPU node-h) is kept as the ceiling to declare.

## 5. Not done yet (package to-do before any ask)

1. The producer script for the chosen design, run remotely through the approved launcher in the form of the S3 probe
   (`../../5d-community-20261024/fd/s3-gdnu-probe-20261219/`). It needs bounded output, no find or glob, and every
   command under `timeout`.
2. ~~A local reader~~ **Drafted 2026-12-20:** `read_g0.py` grades G0-A, the identity match (G0-U), and G0-B to G0-D
   from an OUT file whose format its docstring proposes. The producer must emit that format. `test_read_g0.py` runs
   23 tests on synthetic OUT files. One of them is table-driven: 20 planted cases, at least one per §3a rule (the
   director's 12-20 request). `mutants_read_g0.py` kills 34/34 (`mutants-out.txt`). Three of those mutants edit only
   the §3a table. The 12 playlists are 1A–1G and
   1L–1P (`3d-unfolding/sbatch_evloop_array_3d.sh:26`). T3 :60's "2B–1P" is read here as "the playlists other than
   1B"; T3 itself is not edited.
3. LR's generator path list (G0-D).
4. Which point-cloud dump product is the 1B selected set for (iii). **First records pass, 2026-12-20:**
   - The only identity-carrying event-loop product found in the records is the **G2 FPS full-event merged omnifile**:
     `nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root`, on the cluster. Its sha256 is
     `9a16331f…`, and `uncertainty-preparation-20261008/b/populations.tsv:10` marks it "AVAILABLE (different
     selection)".
   - It was run with `MNV101_FULL_PHASE_SPACE=1` from a binary built at source `486e53e`
     (`VALIDATION_LEDGER.md:1940-1943`, for its 1A validation).
   - FPS turns off only the truth phase-space cuts (`runEventLoopOmniFold.cpp:1728-1741`). In principle, then, the
     data rows and the union of MC signal and background reco rows could equal v2's selected set. Two things are not
     established:
     - populations.tsv's "different selection", which is stated against the 2D omnifile;
     - any change to the reco cuts since `486e53e`.
   - So (iii) on this product needs an extra G0-U check against v2's own row counts for 1B:
     - data rows must be exactly equal;
     - the MC reco-selected union must be exactly equal.

     A mismatch sends G0 to (i). Whether the product survived the 12-17/18 purges is G0-U (a). **Open item O5.**
5. Whether the NERSC side has an uproot- or ROOT-capable python for (iii). The S3 probe used only shell tools.

## 6. Open items for the director

- **O1.** Producer design (iii), with (i) as the fallback (§4).
- **O2.** Whether an absent generator input stops G0 or is carried to G2 (§3, G0-D).
- **O3.** Whether the systematic-shift branches stay out of G0 and go to phase 3 (§2).
- **O5.** Design (iii) can use only the G2 FPS product (§5 item 4). Its selection must equal v2's to the row (the
  extra G0-U count check), and it predates the current loop source. If the director would rather not depend on that,
  (i) becomes the primary design, at the T3 phase-0 cost.
- **O4.** The SCOPE G0 row says "all 12 playlists". T3's phase-0 row says "1 playlist". This draft resolves the two as
  all 12 for presence and schema (G0-A, metadata only) and 1B for fill and lengths (G0-B/C). Confirm or widen.
