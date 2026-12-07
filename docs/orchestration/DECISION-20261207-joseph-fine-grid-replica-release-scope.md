# DECISION 2026-12-07: Joseph adds the fine-grid per-replica set to the deposit update; a fine-binned projection is version 2

**Decided** by Joseph, 2026-12-07, in the desk session; relayed by desk and verified by the director in the desk
transcript. Recorded by the director.

**His words** (desk transcript, UTC):
- 06:38:05Z, on a closure test of a fine-binned projection of the five-observable result: "how long would closure
  take and I suppose we can always say it agrees with 2d omnifold which passes and we are doing the closure on this
  result now or whatever would be accurate";
- 06:52:26Z, on per-event replica weights as the primary uncertainty product: "yes it feels this is what we shouldve
  been doing and then closure and coverage can be binned down do whatever people want to use it for and if they want
  certain conditions to be satisfied";
- 08:05:56Z: "I mean I guess it doesn't hurt to add more to the release for now right?";
- 08:24:57Z, to desk's proposed wording of the decision below: "sure".

## What the records showed first

From the five-observable lane's records survey of 2026-12-07 (no NERSC contact; spot-checked by the director) and the
note director's page from the printed note:

- Per-event weights were never kept for any replica. Every replica writer saved the unfolded result on the fine
  five-observable grid (65,856 bins) before it was summed into the 16 cells. `nd-unfolding/s5p_stage1_inspect.py`:37-43
  gives the fine edges; 285 such files are in the repo under
  `state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/`.
- The fine grid's two muon axes are this analysis's own 2D grid. It differs from the published grid at three pT
  edges (0.07, 0.33, 0.47 here; 0.075, 0.325, 0.475 published; `state/ibu-chi2-20261123/edges/README.md`).
- Closure and coverage of the five-observable result are on record only at the 16 cells.
- The printed note does not say the 2D result "passes" without qualification: it passes the signal-only closure
  tests, its joint intervals fall short at both held-out tunes, and the coverage of its covariance is stated as
  unvalidated.

## The decision

1. **The deposit update gains the fine-grid per-replica set** (about 2.1 GB by the lane's survey, every file
   hash-pinned), with a usage README. It is added only after one gap is closed: the products behind the
   five-observable model-spread block have no off-scratch copy on record.
2. **The README must state:** which ensemble each file comes from; how to combine them into a covariance; that the
   full fine-grid covariance is singular or badly conditioned with 50 statistical and 5 seed replicas; that coverage
   is tested only at the 16 cells; and the three pT-edge differences from the published grid.
3. **The v1 text stays as it is**, plus one sentence on the status of a fine-binned projection, placed by the note
   lane: its central value can be formed from the deposited weights, it has no reported uncertainty, it has not been
   tested for closure at that binning, and it is not reported. A sentence promising the release of item 1 is written
   only after the gap is closed.
   Search: closure|coverage near 205 cells; fine-2D; fine muon; 14 x 16; 5D projection closure (CATALOG.md, OUTCOME*, DECISION-*.md) @ 6347ec40: 0 lines.
   Search: closure|coverage near fine grid; 65,856 (CATALOG.md) @ 6347ec40: 2 rows (:460 a draft declaration, :554 an effective-sample-size receipt), neither one such a test.
4. **Version 2:** a closure and coverage test of the five-observable result projected to the fine 2D binning is the
   first version-2 study, and its declaration settles the rank question before any number is read. The per-event
   ensemble as the primary uncertainty product is costed as version-2 design (the lane's estimate: new writers,
   about 320 CPU node-hours, 0.8 to 1.4 TB).

## What this does not do

- It starts no run and authorizes no NERSC contact. Staging files from tape, and copying the model-spread products,
  are separate fenced packages with their own approvals.
- It does not publish. The deposit stays held under Joseph's decision of 2026-12-01, and uploading it is his act.
- It does not allow the wording "passes closure" or "validated" for the 2D result, or any statement that a closure
  test of the fine-binned projection is under way.

## Routing

- The five-observable lane (tier3-design): the gap, then the release manifest and the README draft, read by a second
  family, then to the director.
- The note director: the sentence of item 3.
