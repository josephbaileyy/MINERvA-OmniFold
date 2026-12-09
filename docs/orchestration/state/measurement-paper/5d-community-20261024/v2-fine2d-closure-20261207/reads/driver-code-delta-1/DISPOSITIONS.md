# V2-F2D driver: dispositions of the ONE delta read (reads/driver-code-delta-1)

The delta read ran on codex-school (gpt-6.2-sol, read-only) against e8c70e109. Its verdict was **REVISE**, with 4 new
BLOCKERs and 1 MAJOR. The prior items stood at 1 RESOLVED, 8 PARTLY and 1 NOT RESOLVED.

**The director's ruling** (under the cap rule): no further read. The fix list was approved as written: B1–B4, M, #1,
#2, #3, #8, #9 in §4.6's order, and #10's executable fence. The conditions:
- each BLOCKER and the MAJOR gets the reader's own reproduction as a STOP test;
- each test is red at e8c70e10 and green after, with a killed mutant;
- this file names each item, its reproduction and its test;
- #10's fence leaves score unable to run until a bound manifest record exists, with a test that proves it.

**Evidence.** All of it is in this directory.
- `redgreen-red.txt`: the 23 `DeltaRead` tests run against the modules at e8c70e109, whose shas the file lists (the
  grader is the noted 61d9133c…). 19 fail, every BLOCKER's and the MAJOR's among them. 4 pass, as designed:
  - guards that the fixes keep: `test_c16_passes_all_zero`, `test_a_malformed_required_file_still_stops`,
    `test_q_is_formed_from_the_same_draws`;
  - #8's test-gap check.
  The probe marks the support file INVALID in this run: its tests load the worktree's grader, which differs now.
- `redgreen-red-before-module-edits.txt`: the first red run. No module had been edited yet, so the worktree's
  grader was still 61d9133c…, and its support result counts: #8's test passes at e8c70e10. It predates three tests
  added later (`test_a_link_to_an_older_version_of_the_path_is_refused`,
  `test_a_symlinked_directory_over_a_mapped_path_goes_to_its_owner`, `test_the_grader_forms_only_the_masked_bins`);
  `redgreen-red.txt` has those three red.
- `redgreen-green.txt`: the 23 tests at the fix head, all passing. Every probe is valid, and the module shas are
  listed.
- `full-suites.txt`: the eight V2-F2D test files at the fix head: 231 passed. One RuntimeWarning, from
  `Coverage::test_matrix_report` at grader line 259, is in code this commit does not change.
- `mutants.txt`, `mutants-followup.txt`: the mutant campaign, baseline first, and its follow-up.
- `delta1-redgreen.py.txt`, `delta1-mut.py.txt`: the two harnesses.

Both red/green runs use one harness, `delta1-redgreen.py`: a temp tree, with the modules under test as real copies.
A probe checks where each `v2_f2d_*` module loads from. One pre-existing import chain (ll5d → 2d-unfolding/re2 …)
puts the worktree's `nd-unfolding` first on `sys.path`. Because of it, the support tests load `v2_f2d_grade.py` from
the worktree. The probe accepts that only when the worktree's bytes equal the tree's copy, and the record says so.
The mutant harness refuses a mutated module loaded from outside the tree.

All test names below are in class `DeltaRead` of `nd-unfolding/tests/test_v2_f2d_<module>.py`.

## The new defects

| Item | The reader's reproduction | Fix | Test (red at e8c70e10 → green) |
|---|---|---|---|
| **B1 BLOCKER**: an interrupted check admits an unchecked block | An `OSError` raised in the first `C_resp` callback and caught; the other choices resolved; all eight unchecked `C_resp` members froze; a retry was refused as a duplicate | `resolve_block` runs every check first (`_check_block`). It records the block as resolved only once every check has returned, so a check that raises leaves the block open. The freeze then STOPs on it, and a retry runs every check again | admit: `test_an_interrupted_check_leaves_its_block_unresolved` |
| **B2 BLOCKER**: a malformed mapped optional path is a global STOP | A symlink at a saved NuWro path stopped step 1 | `stage_listing` returns the non-regular entries apart. `control_1a` names a step-3 path (mapped, or a deferred row's) that is not a regular file, or sits under a symlinked directory, in `record["malformed"]`, and does not hand it on. Step 3 finds no file there, so the owner's rule decides it (§6: a block's omission; the NuWro saved-pair rule). Any other non-regular entry is still a STOP, a step-1 file's included. The supplied test that expected the global refusal now uses an unmapped symlink | stage: `test_a_symlink_at_a_saved_nuwro_path_goes_to_its_owner`, `test_a_malformed_mapped_rerun_file_goes_to_its_owner`, `test_a_symlinked_directory_over_a_mapped_path_goes_to_its_owner`; the STOP kept: `test_a_malformed_required_file_still_stops` |
| **B3 BLOCKER**: an unreadable subtree escapes the inventory | A directory-enumeration `PermissionError` over a subtree holding an unassigned file; control 1(a) returned PASS | `os.walk(..., onerror=_unreadable)`: a directory that cannot be listed is a STOP | stage: `test_an_unreadable_subtree_stops` (a real mode-0 directory, no mock) |
| **B4 BLOCKER**: C16 passes an infinite discrepancy | Finite densities that pass parent conservation and overflow only the fine C16 sum; `pass=True` with `max_abs` and `scale` both inf | `pass` needs a finite `scale` and `worst <= rtol * scale`. With a finite scale, that also bounds `worst` | grade: `test_c16_refuses_an_infinite_discrepancy`. The fixture is three fine bins of one cell at one split parent pT, at +M, +M, −M with M = 0.9e308. Every density and the control 10 check are finite; the fine sum overflows and the union sum does not. At e8c70e10 it reproduces `pass=True, max_abs=inf, scale=inf` exactly. `test_c16_passes_all_zero` is a guard |
| **M MAJOR**: C-LAT ignores surplus endpoints | A third, all-NaN endpoint appended to a valid non-MINOS pair; the same passing result | Exactly 2 endpoints per band, or a Refusal | grade: `test_c_lat_refuses_a_surplus_endpoint` (3 endpoints, and 1) |

## The prior items

| Item | The reader's finding | Fix | Test |
|---|---|---|---|
| **#1** | A support result of all-null values was recorded; a prepare receipt with its whole `result` removed still let score run | The writer refuses any REQUIRED key that is missing or null. The reader (`_committed_record`) refuses, for every record in the chain, a `result` that is not a dict or that lacks a REQUIRED key or holds one as null | driver: `test_null_values_are_refused_at_write`, `test_a_predecessor_without_its_result_is_refused` (dropped, null, partial), `test_a_null_support_result_is_refused_down_the_chain` |
| **#2** | Cited git commit and blob ids were checked for syntax only; forty zeros passed | `v2_f2d_gate.require_cited`: the cited head must be an ancestor of HEAD (an invented or unknown id is not), and `head:path` must be the cited blob. The driver also requires the cited blob to equal the predecessor's committed blob | driver: `test_forged_git_ids_in_a_link_are_refused` (zeros, zero head, zero blob, another file's blob, a commit without the record), `test_a_link_to_a_commit_off_the_history_is_refused`, `test_a_link_to_an_older_version_of_the_path_is_refused` |
| **#3** | A mapped file with a rejected attempt id was set aside without receipt evidence naming that record | A file is set aside only if its path lies in the attempt directory the authenticated receipt names as rejected: `reruns/<class>/<attempt>/…`, the pin manifest's attempt id. `in_attempt` refuses empty, `.` and `..` components. A record the mapping places in an attempt it does not sit in stays with its owner | admit: `test_a_record_set_aside_must_sit_in_the_rejected_attempt` |
| **#8** | No by-hand test of the M224-pub union assignment | A test only: M224-pub's sums against a by-hand assignment to the published pT bins (edges written in the test, not taken from the grader). Rows on and just below each published edge (0.075, 0.325, 0.475) and each shifted edge (0.07, 0.33, 0.47), on Omega's cuts and in the excluded corner | support: `test_m224_pub_on_the_published_edges_by_hand`. It passes at e8c70e10 too: a gap in the tests, not a defect |
| **#9** | §4.6 forms the marginals before the joint gates, and contents only for gradable bins; the code gated first and masked computed contents afterwards. The reader rejected both rebuttals | The rebuttals are withdrawn. Step 3 calls `fixed_reference(..., joint=False, gradable=…)`, which forms per-bin contents for the gradable bins only (an ungradable bin is NaN, nothing of it formed). Step 4 then applies the gates. If they pass, `joint_reference` forms q(T) from the same draws: it regenerates them bitwise from step 3's seed and chunks. `noise_diagnostic` takes the same mask. The STOP on a finite ungradable content stays | sequence: `test_the_marginal_reference_comes_before_the_joint_gates`, `test_ungradable_contents_are_never_formed` (error vectors whose ungradable column fails if any content is formed from it), `test_q_is_formed_from_the_same_draws` (q and p against an independent pass), `test_the_grader_forms_only_the_masked_bins` |
| **#10** | No executable fence stopped score before the manifest adapter lands | `v2_f2d_driver.BOUND_MANIFEST` is None. Score refuses to start, before the gate and the body, until it names the bound pin-manifest record (path, sha256), committed with those bytes. Setting it is a change to the driver file, whose sha goes to the director. The score record cites the manifest's gate result | driver: `test_score_is_fenced_until_a_bound_manifest_exists` (unset; wrong sha256; edited on disk), `test_the_score_record_cites_the_bound_manifest`. The other tests set `BOUND_MANIFEST` to a committed file in their temp repository |

**Items 4–7 PARTLY.** Their remaining text is the deferral to the adapter, and #10's fence now holds it. Their new
defects are B1 (#4), B2 and B3 (#5), and B4 (#6). #7 has no new defect. Its period-truth identity is ens-build's
#1907, whose cross-check against this branch's `v2_f2d_side.py` (sha 2540e3bb…, unchanged in this commit) came back
ALL EQUAL. That receipt is in #1907, at identity-meta-field-20261209/xcheck-v2f2d/.

## Mutants

30 mutants were valid; 29 were killed and 1 is declared equivalent. Every BLOCKER and the MAJOR has a killed
mutant that restores the defect:
- B1: "resolution recorded before the checks";
- B2: "a malformed step-3 path is a STOP" and "a symlinked dir over a step-3 path is a STOP";
- B3: "os.walk without onerror";
- B4: "C16 passes an infinite scale";
- M: "C-LAT takes surplus endpoints" and "takes any endpoint count".

`mutants.txt` ran 29 definitions and killed 26. The other three were rerun in `mutants-followup.txt`, which killed 3
of 3:
- "B2 any odd entry is malformed, never a STOP": its anchor matched twice, so it was skipped. It was given a unique
  anchor and rerun.
- "#9 reference mask shape unchecked": its first form inserted code after the shape check, so it mutated nothing.
  It now deletes the check, and a twin does the same for the diagnostic's check.
- **"#9 diagnostic not given the gradable mask": EQUIVALENT.** A bin that C_T cannot grade has C_rest's and
  C_stat's diagonal entries both zero, since both matrices are positive semidefinite. Every simulated matrix's
  sample variance there is then exactly zero, and `noise_diagnostic` already leaves such a bin unformed. The mask
  makes §4.6's "for the gradable bins only" explicit. `test_the_grader_forms_only_the_masked_bins` exercises it
  directly on a bin of positive variance, and the sequence's STOP on a finite ungradable content stays behind it.

Both campaigns ran on the same module shas, which `mutants.txt` lists at its end:
- admit b23e3239…
- stage 4451fa00…
- grade ed2a2d1f…
- driver 917ed8ba…
- gate 0a88195f…
- sequence 15689bcc…

Support (bb3f5b4f…) and side (2540e3bb…) are unchanged.
