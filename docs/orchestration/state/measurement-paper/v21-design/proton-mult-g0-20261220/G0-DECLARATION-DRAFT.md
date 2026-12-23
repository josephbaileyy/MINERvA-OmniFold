# G0 declaration: AnaTuple proton-branch fill and generator inputs (tier3-design, 2026-12-20; package 2026-12-21)

**Status: the G0 package, for the director's sha review (due 2026-12-26T18Z). It is not a GO.** Gate G0 of the v2.1
proton-multiplicity program (`../proton-multiplicity-scope-20261219/SCOPE.md`, #2386, the #2393 addendum and the
2026-12-21 PROTON-G3-CONDITIONAL addendum). The director has ruled O1–O5 (section 6). The STOP rules in section 3a
freeze when the director accepts the package sha. Nothing here starts a job: the three NERSC steps (deploy, submit,
fetch) each need their own GO and cov2d window (section 7). The file keeps its draft name because the code and the
mutant harnesses cite it.

**Changed on 2026-12-23, after the first run and before anyone read its numbers.**
- **What was wrong:** section 2 called `MasterAnaDev_BlobNTracks` one number per event. In the files it is a list with
  its own length in each event. The program and its made-up test files had the same mistake, so no test caught it.
- **How it was found:** the first run (job 63756298) stopped at this branch. The committed survey could have shown it: it
  lists `MasterAnaDev_BlobNTracks_sz` (`branches_fhc_mc_1B.json:18145`), and only a list has such a branch.
- **How the first run counts:** as INCOMPLETE. It says nothing about the proton branches (director, 2026-12-23).
- **What had been seen of its output:** no measured number. `run-20261223/WHY-IT-STOPPED.md` lists everything I had
  looked at. The numbers stay closed until this change is on main.
- **What changed:**
  - The branch is read as a list, and its entries are graded by the same rules as before.
  - One rule is new: a list branch without any entry in the graded events is not usable (B4, the director's rule).
  - The program first compares the shape of every branch it will read with the file's own description, and prints all
    differences at once (G0-S).
  - A branch with another shape than expected gets no graded line, even if it could be read, so it can't cause a STOP
    (the review of #2827). If the match of the events needs it, the whole sample gets none.
  - The four secondary-candidate arrays must be lists, in every file (the director). The part of C1 for arrays of a
    fixed size is gone: such an array is now a difference in shape.
  - A branch that can't be read no longer stops the other branches.
  - The made-up files take their shapes from the survey (`survey_shapes.tsv`), not from the program.
- **What did not change:** the other STOP rules. Three of them now cover more, because the branch became a list: B3, C1
  and C3 also apply to it, and A2 to A4 also to its `_sz`.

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

The 21 branches below, taken from the 1B survey (`branches_fhc_mc_1B.json`, `branches_fhc_data_1B.json`), tree
`MasterAnaDev`. Each name and type was read from the JSON, not typed from memory. The data file has all of them except
`truth_N_proton`.

| group | branches (type) |
|---|---|
| leading candidate (scalar) | `MasterAnaDev_proton_score`, `_score1`, `_score2`, `_T_fromdEdx`, `_P_fromdEdx`, `_theta`, `_calib_energy` (Double_t); `MasterAnaDev_proton_prongType` (Int_t) |
| secondary candidates (array + `_sz`) | `MasterAnaDev_sec_protons_proton_scores`, `_proton_scores1`, `_T_fromdEdx` (Double_t[]); `MasterAnaDev_sec_protons_prongType` (Int_t[]); each with its `_sz` (Int_t) |
| track counts (scalar) | `VertexTrackMultiplicity`, `multiplicity` (Int_t) |
| tracks per blob (list + `_sz`) | `MasterAnaDev_BlobNTracks` (Int_t[]), with its `_sz` (Int_t); its length has nothing to do with the secondary candidates' |
| truth, MC only | `truth_N_proton` (Int_t) |

The upstream systematic-shift branches (`*_score1_{Birks_bias, …}`) are left out of G0. Phase 3 needs them, and G0
would only double its own output to cover them. **Ruled (O3):** G3's declaration checks them.

## 3. The checks and their STOP rules (frozen when the director accepts the package sha)

**G0-S. Shapes, before anything else (metadata only).**
- For every 1B AnaTuple, the first AnaTuple of each other playlist (the files of G0-A), the selected set and the
  bkgaware reference, the program compares each branch whose entries it
  reads with the form it expects: one number per event, a list with its own `_sz` (the list branch and the four
  secondary-candidate arrays), or the vertex's four numbers.
- It prints every difference in one go, then one line with the counts. It goes on whatever it finds.
- A difference makes G0 INCOMPLETE. It is not a STOP: it says that the program or a file is not as expected, and nothing
  about whether a branch is filled. The generator files are not opened for this.
- **Nothing is graded from a branch with a difference:** it gets no B, V or C line, because a count of it could look like
  an unfilled branch. If the match of the events needs it (an identity, the vertex, a branch of the selected set), its
  whole sample gets no line, and without the reference's `sim_pass` there is no reference count. The same holds for a
  file that couldn't be read for the comparison. A difference in another playlist makes G0 INCOMPLETE too, but takes
  away none of 1B's lines.
- **Two cases stay STOPs of G0-A, as declared:** a branch of section 2 that is missing (A2), also a list's `_sz`, and a
  branch with more than one leaf (A3). A list branch stored as one number has no `_sz` and therefore stops by A2.

**G0-A. Presence and schema, all 12 playlists (metadata only).**
- For one MC and one data AnaTuple per playlist, the input file exists. Its tree `MasterAnaDev` lists every branch in §2
  with the surveyed type.
- This reads only the file's header and branch list (TTree::GetListOfBranches), and no events. So all 12 playlists cost
  about one connect, not 12 playlist passes.
- STOP: any file is absent, any branch is missing, or any type differs. The output names the playlist and the branch.

**Which data rows are graded (director, 2026-12-23).** The data identity (`ev_run`, `ev_subrun`, `ev_gate`) names a
beam gate, not an event. In the selected file, 212,677 gates hold 433,304 of the 4,119,797 data rows, up to 5 each.
In 1B it is 6,428 of 75,192 rows (`EVENT_IDENTITY_JOIN_CONTRACT.md` section 8; `EVENT_IDENTITY_AUDIT_PLAYLISTS.json`).
MC identities have no repeats. So G0-B and G0-C grade a selected data row only in these two cases:
1. **Alone in its gate:** the gate has exactly one selected row and exactly one AnaTuple row.
2. **By vertex:** exactly one AnaTuple row of the gate has exactly the row's reconstructed vertex (x, y and z, compared
   as stored), and no other selected row of the gate has it. The event loop copies the vertex from the AnaTuple's `vtx`
   without changing it (`CVUniverse.h:117-122`, `runEventLoopOmniFold.cpp:1605-1606`).

Every other selected data row is left out. The reader prints how many were graded, as a number and a percentage, and how
many were left out for each reason.
- **Check on the match:** rows alone in their gate should have their AnaTuple row's vertex. If some do and more than 1%
  do not, G0 stops (U7). If none does, the two files don't store the vertex alike. Then case 2 is not used, and only
  rows alone in their gate are graded. If no row at all is alone in its gate, this check has nothing to compare. Case 2 is
  then used without it, and U7 can't stop. The reader's count of rows alone in their gate is then 0.
- **Floor:** G0 stops if fewer than a quarter of the selected data rows can be graded (U6).
- **Limit:** the graded data rows lean towards gates with fewer events. With case 1 alone, about half of the 1B rows
  would be graded. That is an estimate: it takes 7.8 AnaTuple rows per selected row, from one data run of 1A, and
  independent events in a gate. G0-B and G0-C therefore say that the branches are filled for the graded rows. They
  say nothing about the rows left out.

**G0-B. Fill on selected events, playlist 1B, MC and data.** For each scalar branch, over the selected events (data: the
graded rows), record:
- n_selected;
- n_nonfinite;
- the number of distinct values;
- the three most frequent values with their counts;
- min and max over the events not at the most frequent value.

For the list branch, the same numbers are taken over all entries of the lists of the graded events. The number of
entries and the distribution of the lists' lengths are recorded as well (the V line).

STOP rules:
- any n_nonfinite > 0;
- a branch takes a single value on every selected event (constant, so not filled); for the list branch, on every entry;
- a list branch has no entry at all in the graded events (B4). Empty lists in some events are normal.

The fraction of events at the most frequent value is **reported, not graded**. Many selected events legitimately have no
proton candidate, so a default value is expected. Phase 1's declaration decides how defaults are handled, using this
number.

**G0-C. Array lengths, playlist 1B, MC and data.** On every selected event (data: every graded row):
- for the list branch and each of the four secondary-candidate arrays, the stored length equals its `_sz` value;
- the four secondary-candidate arrays have equal lengths.

Which form each array has in the first file of each playlist is reported on an L line (kind, capacity, count branch). L
lines are not graded. In 1B, an array that is not a list is a difference in shape (G0-S).

STOP: any mismatch, reported with the count of events affected. The distribution of `_sz` over 0/1/2/3+ is reported.
This settles the survey's third column, which reads 1 for every branch (T3 :59).

**G0-D. Generator inputs (LR §3), listing only.**
- LR supplies a committed list of the raw input paths for the five predictions (GENIE 2.12.10 CV and MEC, Tune v1,
  NuWro, GiBUU).
- LR's list is `generators.tsv`. It has 94 rows: LR's 14 files and, since 2026-12-23, the 80 GiBUU event files one by
  one. LR's row named their directory, at which the producer stops (found by cov2d), and a directory can outlive its
  files. `test_generators.py` checks that each path is the file that its source line names.
- G0 checks only that each path exists, and records its size and mtime, with exactly one `os.lstat` per path (cov2d: these are atime-evidence paths). Nothing is opened, read or listed, and no symlink is followed: a symlink is not a regular file and stops D.
- **Ruled (O2):** an absent input does **not** stop G0 or G1, because G1 uses only the MC and data AnaTuples. It is
  CARRY to G3, as a cost next to the re-flatten.
- The H line says which kind of CARRY. Every listed path but one also has a copy in the 12-06 HPSS tar
  (`eav139-a9-raw-20261206d.tar`; its written size is `hpss-stdout.txt:84`). The one is GiBUU's job card, which is in git
  (`3d-unfolding/genie/`; the header of `generators.tsv` leaves that out). The login lists the tar's directory once
  with `hsi`, read-only. If the tar is there at that size, an absent input reads CARRY with a known HPSS source.
  Otherwise it reads CARRY as a REGENERATION.

**Order.** The reader grades G0-A first; if G0-A stops, nothing else is graded. The producer tries
every playlist, sample, branch and reference on its own. If one fails, its line is missing, a note says why, the others
go on, and G0 reads INCOMPLETE. Only what the match itself needs (the selected set and the identity branches) stops a
whole sample. G0-D is independent of the others.

### 3a. The STOP rules, by ID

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
| U2 | G0-U | a duplicate identity among the selected MC events (§4 (b)); in data, repeats are counted, not graded |
| U3 | G0-U | a duplicate identity in the MC AnaTuple (§4 (b)); in data, repeats are counted, not graded |
| U4 | G0-U | a selected identity (data: a gate) not found in the AnaTuple |
| U5a | G0-U | the selected set's 1B data rows differ from the bkgaware 1B event loop's data rows (EXACT; PROTON-G0-O5-AMEND) |
| U5b | G0-U | the selected set's 1B signal-reco rows with sim_pass != 0 are FEWER than the bkgaware 1B ones (inclusion; PROTON-G0-O5-AMEND-2) |
| U5c | G0-U | the selected set's 1B background rows EXCEED the merge-completeness JSON's plain 1B count (inclusion; -AMEND-2); NOT CHECKABLE (reported, a declared limit) when the JSON is absent or ambiguous |
| U6 | G0-U | fewer than a quarter of the selected data rows can be graded |
| U7 | G0-U | some data rows alone in their gate have their AnaTuple row's vertex, and more than 1% of them do not |
| B1 | G0-B | a non-finite value |
| B2 | G0-B | one value on every graded event, or for a list branch on every entry (n_distinct ≤ 1, or the mode's count equals the number of events or entries) |
| B3 | G0-B | a row inconsistent with itself or with G0-U (n_sel is not the number of graded rows, top counts exceed the number of events or entries, or the number of entries does not fit the lengths) |
| B4 | G0-B | a list branch without any entry in the graded events |
| C1 | G0-C | the stored length of the list branch or of a secondary-candidate array differs from its `_sz` |
| C2 | G0-C | the four secondary-candidate arrays differ in length |
| C3 | G0-C | a row inconsistent with itself or with G0-U (sz_hist does not sum to n_sel, or n_sel is not the number of graded rows) |
| D1 | G0-D | the rows do not match limitation-resolver's list (a wrong path or an extra label) |

These are not STOPs:
- an absent generator input, which is CARRY to G3 (O2);
- a missing row, a branch shape other than the expected one (G0-S), a nonzero producer rc, an absent bkgaware reference, R rows inconsistent with U, or a G row inconsistent
  with U, which make G0 INCOMPLETE, not PASS (if a STOP rule of the table applies as well, the verdict is STOP);
- the G0-U-REPORT row (section 4), which is reported and never gates.

**What a STOP means for the design.** A U5a, U5b or U5c STOP sends G0 to design (i), as ruled (section 4). Any other
STOP is a G0 result: a branch is unfilled or malformed, and the SCOPE rule "Any unfilled branch → STOP" applies.

## 4. Producer design (ruled: O1 design (iii), with (i) as the fallback)

"Selected events" must mean exactly the events the v2 loop selects: `michelcuts.isMCSelected(...)` in the MC
reco-signal loop, the same call in the MC background loop, and `michelcuts.isDataSelected(...)` in the data loop
(`runEventLoopOmniFold.cpp:1152,1447,1587`). The MC selected set is the union of the signal and background reco rows.

**(iii) The design: match by event identity, with no event-loop change and no loop pass.**
- The point-cloud dumps store event identity for every selected row:
  - MC: `mc_run`, `mc_subrun`, `mc_nthEvtInFile`, in the reco-signal tree (`runEventLoopOmniFold.cpp:1033-1035`,
    filled at `:1292-1294`) and in the background tree (`:1390-1392`, filled at `:1512-1514`);
  - data: `ev_run`, `ev_subrun`, `ev_gate` (`:1573`, filled at `:1608-1610`).
- The AnaTuples carry the same identity branches (`branches_fhc_mc_1B.json:20270,20275,20310`;
  `branches_fhc_data_1B.json:18205,18210,18225`).
- `g0_produce.py` reads only the §2 branches, the identity branches and, for data, `vtx` from the 1B AnaTuples. It
  keeps the MC entries whose identity is in the selected set, and the data entries that section 3 says are graded. The
  event selection is never re-implemented.
- The selected set's MC rows are `mc_signal_reco` rows with `sim_pass != 0` (`sim_pass = passesReco`, `:1175`), plus
  every `mc_background` row (written only for selected events, `:1447`). Data rows are every `data` row. Each tree is
  restricted to the runs named in 1B's committed manifests.
- uproot reads each tree's highest cycle, as ROOT does (event-loop files carry AutoSave cycles:
  `AUDIT-FINDINGS-20260820.md:264-270`).

**The selected set: the G2 FPS merged omnifile.**
- It is the only identity-carrying event-loop product in the records (records pass of 2026-12-20; LR's
  `V2-1B-SOURCE.md`, sha 0e20ce03: no 5-D file has identity branches recorded).
- Path, sha256 and size: `G2_MEFHC_MERGE_RECEIPT.json:26-28` (sha256 `9a16331f…`, 113,496,440,965 B). It was run with
  `MNV101_FULL_PHASE_SPACE=1`, from a binary built at source `486e53e`.
- Two things G0 itself confirms:
  - (a) the product still exists after the 12-17/18 purges. If it is absent, the producer grades no selected event and G0
    reads INCOMPLETE. U records its full sha256, which can be compared with the receipt's. The comparison is reported, not
    graded.
  - (b) the MC identity is unique among the selected events and in the AnaTuple (U2, U3). The data identity is not:
    a gate can hold several events. Section 3 says which data rows are graded.

**U5: the selected set against v2's selection (PROTON-G0-O5-AMEND and -AMEND-2, 2026-12-21).** No v2 1B count was ever
committed (LR, `V2-1B-SOURCE.md`). So the job measures its references itself:
- **the bkgaware 1B event loop on CFS**, `/global/cfs/cdirs/m3246/josephrb/eventloop-5d-bkgaware-preservation-20261101/
  runEventLoopOmniFold_5D_1B_universes_full_bkgaware.root`: its `data` rows and its `mc_signal_reco` rows with
  `sim_pass != 0`. In 1A the plain and bkgaware files agree on both (LR, `V2-1B-SOURCE.md`). It is read on the compute
  node, inside the job. G0 uses only its counts, and reads it once in full for its sha256.
- **the merge-completeness JSON**, the one `.json` in `/pscratch/sd/j/josephrb/mnv-5d-merge-completeness`, if it
  survived: its single integer under a key path naming `1B` and `mc_background`, the plain 1B background count.

The FPS product's truth phase space keeps only the fiducial cuts. The muon-angle and muon-momentum truth cuts are off
(`runEventLoopOmniFold.cpp:1722-1741`). `mc_signal_reco` keeps a row only if it is signal and in that phase space
(`:1135`, `:1182-1198`), and `mc_background` takes the selected rows that are not (`:1454-1456`). So FPS moves every
reco-selected CC event whose truth muon is outside v2's acceptance from background into signal. Its signal and
background counts cannot equal v2's, even with an identical reco selection. The rules are therefore:
- **U5a, EXACT:** FPS 1B data rows = bkgaware 1B data rows. Data selection has no truth term, so this is the exact
  test of reco-cut drift between `486e53e` and v2's source.
- **U5b, inclusion:** FPS sim_pass signal-reco rows ≥ bkgaware's. With the same reco selection, v2's signal rows are a
  subset of FPS's.
- **U5c, inclusion:** FPS background rows ≤ the JSON's plain count, when the JSON is found. With the same reco
  selection, FPS's background is a subset of v2's. When the JSON is absent, ambiguous or too large, U5c is NOT
  CHECKABLE, reported and declared as a limit.
- **Any U5a, U5b or U5c violation sends G0 to design (i).**
- **Reported, never graded (G0-U-REPORT):** FPS − bkgaware signal rows, FPS − plain background rows, and, when the
  JSON is found, the union difference FPS (sig + bkg) − (bkgaware sig + plain bkg). The union difference shows the
  truth-tree key-gate edge events (`:1185-1198`), which can leave the two unions unequal.

**Declared limit of G0's selected set.** G0-B and G0-C's MC statistics are taken over FPS's reco-selected union. Its
split into signal and background is wider than v2's (`runEventLoopOmniFold.cpp:1722-1741`). The split does not
matter for reco-level AnaTuple branch fill. The union itself may differ from v2's by the key-gate edge events, and the
reported union difference measures that. The U5 checks use counts, not identities, so the inclusions are necessary,
not sufficient. U5a is the exact guard.

**(i) The fallback: an env-flagged block in the event loop** (in the form of the existing `MNV101_DUMP_*` switches).
- It accumulates the §2 statistics inside the two selection loops.
- Cost: the T3 phase-0 row, ~0.06 GPU node-h for one playlist, MC + data (T3 :161).
- Risk: it edits the pinned v2 loop. It needs a byte-identity test with the flag unset, and the login-pin re-pin.

**(ii) Rejected:** a standalone macro that re-applies the cuts. It would re-implement the selection, and could drift from
v2.

## 5. The package

All files are in this directory, on PR #2411.

| file | what it is | checked by |
|---|---|---|
| `g0_produce.py` | the producer (section 4): S, A, L, U, G, B, V, R, C, D and H lines | `test_g0_produce.py` (75 tests on uproot-written files); `mutants_g0_produce.py` (96 mutants; result and head in `mutants-produce-out.txt`) |
| `read_g0.py` | the reader: grades the OUT file against section 3a | `test_read_g0.py` (43 tests, at least one planted case per rule); `mutants_read_g0.py` (81 mutants; result and head in `mutants-read-out.txt`) |
| `generators.tsv` | LR's G0-D list, 94 rows with source lines (section 3, G0-D) | `test_generators.py` |
| `connect_g0.sh` | the gated driver: deploy, submit, fetch | `test_g0_fleet.py` (62 tests); `mutants_g0_fleet.py` (93/93 killed at da8c3878; since then the pins and, on 2026-12-23, the sparse deploy and the NERSC-STOP gate changed, with three more mutants; `mutants-fleet-out.txt`) |
| `login_g0.sh`, `sbatch_g0.sh`, `fetch_g0.sh` | the login, job and fetch scripts | the same |
| `make_g0_fleet.py` | fills the pins: 27 bound files (producer, generators.tsv, job script, the 24 playlist manifests) | `--check`; `check_login_pins.py` (login-pins.txt ACTIVE) |
| `citations.tsv`, `citations-check.txt` | this file's repo citations | `check_citations.py` |
| `survey_shapes.tsv` | type and shape of every AnaTuple branch the producer reads, from the committed 1B survey; the made-up test files are built from it | `test_generators.py` |
| `test_generators.py` | the test of the two lists (4 tests; standard library only) | – |
| `tests-out.txt` | the output of the four test suites, with exit codes and skips | – |

The driver is `step4/e-witness`'s, adapted. Its gates, step, fetch pass check, job re-exec and guards are that
package's code. The fleet tests run the login, fetch and job scripts locally with fake Slurm, hsi and python. The job
script's in-Slurm readback branch (node count, job name, QOS, TimeLimit) is read, not tested. The login's tested
readback guards the same four fields before the job can start. The director accepted this (G0-MUTANT-HARNESSES-1221).

The 12 playlists are 1A–1G and 1L–1P (`3d-unfolding/sbatch_evloop_array_3d.sh:26`). T3 :60's "2B–1P" is read here as
"the playlists other than 1B"; T3 itself is not edited.

## 6. Rulings (director, 2026-12-21)

- **O1 (PROTON-G0-OPTIONS):** design (iii), with (i) as the fallback.
- **O2:** an absent generator input is CARRY to G3, not a G0 STOP.
- **O3:** the systematic-shift branches go to G3's declaration.
- **O4:** all 12 playlists for presence and schema (G0-A, metadata only); 1B for fill and lengths (G0-B, G0-C).
- **O5**, as amended twice:
  - first: the FPS omnifile serves only on exact count equality with v2's own 1B counts;
  - **PROTON-G0-O5-AMEND** (option B): no v2 1B count was ever committed, so the job measures the references itself
    (bkgaware 1B on CFS, the merge JSON). The bkgaware read happens on the compute node inside the job, and cov2d's
    fence decides whether the path is protected;
  - **PROTON-G0-O5-AMEND-2** (option B′): U5a EXACT; U5b and U5c the inclusions of section 4; any violation means (i);
    the differences and the union difference reported; the wider-split limit declared with the `:1722-1741` citation.

- **The data gates (2026-12-23):** the director's review of db465bdd found that U2 and U3 would stop on every data
  sample, because a data identity names a gate. Ruled: grade data only where the event is certain, print what is left out, keep
  the stop on a missing gate. The match by vertex is tier3-design's addition. The director accepted it with the floor of
  a quarter (U6) and the 1% check (U7).

## 7. NERSC steps, the cov2d fence and the cost

**M** is a commit on origin/main that carries this package: the login refuses an M that is not on origin/main. So
#2411 merges before the first GO. Each step is its own GO naming `connect_g0.sh`'s sha256 and the mode, in its own
cov2d window. Nothing chains.

| step | what it does on NERSC | token family | window families |
|---|---|---|---|
| deploy | login node: sparse clone at M into the deploy dir (this package and the playlist manifests only), at most 300 files and directories, check the 27 bound files, create the stage dir | `ACK-COV2D-G0DEPLOY-` | `-` |
| submit | login node: check the deploy, create W, one read-only `hsi -q "ls -l <tar dir>"` into W, one sbatch with Slurm's readback | `ACK-COV2D-G0SUBMIT-` | `g0_proton` |
| fetch | login node, read-only: sacct, a listing, a tar of the fixed list | `ACK-COV2D-G0FETCH-` | `-` |

The first run's three directories (`protonmult-g0-20261224`, `-deploy`, `-stage`) stay as they are. The second run has its
own names, and goes through a new form, cov2d's fence and the director's signature again.

**Paths for cov2d's fence bound set.** Writes, all new directories:
- `/pscratch/sd/j/josephrb/protonmult-g0-r2-deploy` (the deploy: 106 files and directories, 0.8 GB, measured on
  the fleet with a clone from GitHub; a full clone would be 57,805 files, and scratch is near its file limit)
- `/pscratch/sd/j/josephrb/protonmult-g0-r2-stage` (Slurm's out/err)
- `/pscratch/sd/j/josephrb/protonmult-g0-r2` (W: `hsi-ls.txt`, `g0.out`, `logs/`, `SHA256SUMS`, `status.json`)

Reads, by the job on the compute node unless marked:
- the 12 playlists' first AnaTuples, headers only, and every 1B AnaTuple (11 MC, 47 data), all under
  `/pscratch/sd/j/josephrb/minerva/minerva_large_files/`, as the committed manifests in
  `2d-unfolding/playlist_manifests/` name them;
- the selected set, `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root`,
  the identity and `sim_pass` branches and, for data, `vtx_reco_x`, `vtx_reco_y` and `vtx_reco_z`, plus one full read
  for its sha256;
- the bkgaware 1B file on CFS (section 4; 3.75 GB, the size of its scratch copy in `step0-stat-transcript.txt:8`). G0
  uses only its counts, but it also reads the file once in full, for its sha256. **The director asked for this path to
  be in the fence's bound set: cov2d decides whether it is protected;**
- `/pscratch/sd/j/josephrb/mnv-5d-merge-completeness` (a listing, and the one JSON if it is alone);
- the 94 generator paths in `generators.tsv`, one `os.lstat` each (`g0_produce.py` `g0_d`), nothing else;
- (login node, submit) the HPSS directory `/home/j/josephrb/mnv-eav139-a9-hpss-20261206`, one `hsi ls -l`.

**Compute and cost.** One job: `g0_proton`, 1 GPU node, m3246_g, gpu_debug (requested as `-C gpu -q debug`), 00:30:00,
one process (no GPU use). The largest single cost is the selected set's sha256 over 113.5 GB, an estimated 3–6 min
on one stream. The rest is a few GB of branch reads. Declared ceiling: the 30-minute wall, 0.5 GPU node-h. This
replaces the T3 phase-0 figure (~0.06 GPU node-h), which had no full-file hash; I expect well under the ceiling.
