# DECISION 2026-12-07 (c): Joseph's choices from the limitations table of the one-measurement plan

Recorded by the director. Builds on `DECISION-20261207b-joseph-one-measurement-per-event-ensemble.md`. The table is
limitation-resolver's (PR #1832, `state/measurement-paper/5d-community-20261024/limitations-one-measurement-20261207/
LIMITATIONS-TABLE.md`). The director put a one-page choice sheet to him through the desk session, with a recommendation
and a default on every line; it is reproduced below exactly as sent.

**His words** (desk transcript, UTC, 2026-12-07; read there by the director):
- 21:36:22Z: "O1 - lets try using the true 139 value right? can we get it in for v1? but of course if it's not
  expensive to do both then let's do both / O2 let's test both I suppose / O3 yes";
- 21:36:54Z, to the lines left open with him: "defaults sound good I think".

## The decision

1. **O1, available-energy definition.** Version 2's one measurement is produced with BOTH definitions, 135 MeV and
   139.57 MeV (cost about 390 GPU-account node-hours each, by the table's draft pricing; the pilot measures it). The
   pilot and the writers' exact-reproduction validation run on 135 MeV, the definition of every saved product. If the
   139.57 MeV inputs are ready by 2026-12-09T20:00Z, production runs on 139.57 first; otherwise on 135 first.
   **Version 1 stays at 135 MeV** (DECISION-20261206-eavail139-v1-stays-135-o5-diagnostic): his question "can we get it
   in for v1?" was answered no on 2026-12-07 (every v1 number would change after his co-author's read, the 139.57
   inputs are not all made, and mixing definitions is forbidden).
2. **O2, the stabilised estimator.** Both fixes are tested in parallel with the base production: the tie-preserving
   training (rows A9, B5) and the higher-capacity refinement (row B20). Whether version 2 uses either is decided at the
   2026-12-11 decision point; if yes, the affected production is rerun with it.
3. **O3.** Coverage toys that draw every covariance block (run-period, response, neutron/proton transport added) are an
   ADDED toy family after the base reruns. The base reruns are unchanged.
4. **Every other line of the sheet takes its default as printed below**, including: A15 (the legacy 3D/4D and purity
   results) is decided with the version 2 outline; A13 (asking MINERvA for matched universes) is NOT now, no outside
   contact is made, and it stays open for him to raise.

## What this does not do

- It gives no GO, and it does not publish.
- It does not bind any declaration: each yes line enters the ensemble or the closure-and-coverage declaration and is
  bound there, after its read.
- It promises no test result; the bias term (row A3) and its test may fail.

## The choice sheet as sent (2026-12-07, about 21:33Z)


Source: limitation-resolver's table, PR #1832 (head 56be92d6),
`docs/orchestration/state/measurement-paper/5d-community-20261024/limitations-one-measurement-20261207/LIMITATIONS-TABLE.md`.
Row labels (A1, B4, C3 ...) are the table's. Costs are the table's: node-hours from records where it names one,
lane-hours are that lane's own estimates (its estimate for the table itself ran 7 times high). Every "yes/no" is
yours; the column "director" is my recommendation and the default if you say nothing.

## Three choices that change the ORDER of the campaign (please answer these first)

| # | Choice | Why it matters | Director |
|---|---|---|---|
| O1 | Which available-energy definition does the one measurement use: 135 MeV (as version 1) or 139.57 MeV (your 11-30 decision for version 2)? (row A11) | Every replica and every pseudo-experiment depends on it. The saved results that the reruns must reproduce exactly are all 135. The 139.57 inputs are not all made yet (the job that makes them failed on 12-06 and is being revised). | Pilot and writer validation on 135 (exact reproduction). Production on 139.57 if its inputs are ready by Wednesday midday PT; otherwise production on 135 first and a second production on 139.57 later (about 390 node-hours, about a day of machine; the hours exist). ibu-chi to price the 139.57 inputs tonight. |
| O2 | Stabilised estimator (rows A9, B20): test a tie-preserving version of the training, and the higher-capacity refinement, BEFORE the production, or after? | It changes the estimator. If adopted, everything is rerun with it. The rounding failures the note records come from this. | Run the base production now on the present estimator (it gives the validated machinery and the baseline). Test the stabilised estimator in parallel (about 5 to 7 node-hours; lane-hours not on record). Decide at Friday's decision point whether version 2 uses it; if yes, one more production. |
| O3 | Should every coverage toy draw EVERY covariance block (run-period, response, neutron/proton transport added) (row A4)? | It makes the coverage test honest about the additive covariance, but those are new toys with no saved reference. | Yes, as an ADDED toy family after the base reruns (about 0 extra node-hours inside the campaign; 4 to 6 lane-hours). Do not change the base reruns. |

## In this campaign, cheap: director recommends YES to all

| Row | Yes/no line | Cost |
|---|---|---|
| A1 | Save per-event weights for every data-side unfolding | decided (2,000 replicas after the pilot) |
| A2, B14 | Declare closure and coverage on MINERvA's published grid as well as ours | in the declaration now; 1 to 2 lane-h |
| A6 | Add the joint (available energy, W) and other hadronic 2D projections to the declared binnings, and rerun the injection closures | 0.024 node-h each; 3 to 5 lane-h |
| A17 | Declare every grading rule before any rerun product is read | 2 to 4 lane-h |
| B2, C5 | Grade every chi-square at a declared binning against its own simulated null, and print each binning's condition number; claim coverage only at declared binnings | about 0 node-h; 2 to 4 lane-h |
| B12, C3 | Have the pilot measure the within-cell correction at the three shifted pT edges, and extend the shifted-edge check to a pseudo-experiment | 0 node-h beyond the pilot; 1 to 2 lane-h |
| C1, C2 | Bind the drift and row-alignment controls (no production until the pilot reproduces exactly on the production nodes at the stored precision; a test that permutes rows must fail) | in the declaration |
| C4 | State that the 16-cell inflation applies only at the 16 cells; no inflation is released for other binnings | wording |
| C6 | Check project-disk and tape quotas against the largest case (346 GB) before anything is written | one quota read (already in tonight's listing connect) |
| C7 | Put the correlated-weights rule and a worked covariance example in the usage README | 2 to 3 lane-h |
| A12 | Publish per-fine-bin support, masks and migration diagnostics | at most 0.5 node-h; 3 to 5 lane-h |
| B3 | Throw more universes for the sampled bands (flux uses the first 100 now) | about 0.024 node-h each |
| B23 | Drop the exploratory fine-grid flux block from the release once per-event replicas exist | 0 |

## In this campaign, after the base product (do not block Friday): director recommends YES

| Row | Yes/no line | Cost |
|---|---|---|
| B4 | Add one further GENIE v3 tune (not the two held-out ones) to the model block, raising its rank from 3 to 4 | about 1.4 node-h; 6 to 10 lane-h |
| A10, A11 | Add a recoil-energy-scale band and the plus/minus 10% available-energy-scale band | about 0.05 node-h each; 2 to 8 lane-h |
| A8 | Report an IBU-versus-OmniFold algorithm term beside the covariance | under 5 node-h (not on record); 4 to 6 lane-h |
| A5 | Run a declared, paired run-period scale check with the bootstrap-noise correction (the cause stays unknown) | about 0.024 node-h per unfold; 4 to 8 lane-h |
| A7 | Run a declared missed-event (acceptance-transfer) closure test | 9.2 node-h per truth; 6 to 10 lane-h |
| A16 | Measure the hybrid generator tests' false-rejection rate and power | 9 to 20 node-h; 6 to 10 lane-h |

## The large one: outcome not assured

| Row | Yes/no line | Cost | Director |
|---|---|---|---|
| A3 (and section D) | Grade coverage only on truths not used to build the covariance, and include the bias term built at the declared binnings, only if its test on two fresh families passes | 208 node-h (bias term) + 77 (its test) + 9.2 per fresh truth; 30 to 50 lane-h; held until an amendment is bound after the 12-07 coverage failure | Yes, as the main work of next week. This is the row that decides whether the intervals cover. |

## Open-ended investigations (no bounded cost): your call, none recommended before the product exists

- A14: one investigation of the four unexplained features (2D shape difference, high-p-parallel excess, flux gap, low-recoil excess).
- B19: the high-p-parallel efficiency difference from the published one (0.747 against 0.861 at 40 to 60 GeV). If you open one, I would open this first: it bears directly on the comparison with MINERvA.
- B21: regenerate GiBUU above 20 GeV.

## Yours alone

- A13: ask MINERvA for matched universes (outside contact). It is the only route to a calibrated difference test.
- A15: remove the legacy 3D/4D and purity results from the paper, or keep them as descriptive. Default: decide with the version 2 outline.

## What no rerun or design removes (the table's INHERENT rows, in short)

The 65,856-bin grid stays singular; rank-1 two-point and lateral bands; coverage is shown only against the truths
tested; finite data; the same-data correlation with MINERvA; weights tied to this simulated sample; one detector
simulation; the observable definitions (W carries no independent detector information); prior retention; the unknown
cause of the run-period step; choices already made after seeing data.

## Rough total if every "yes" above is taken

Base campaign about 390 node-hours (table's figure, from the declaration's draft pricing; the pilot measures it).
The added rows: about 300 to 350 node-hours, of which the bias term and its test are 285. Lane-hours by the lanes'
own estimates: about 90 to 150, which today's record suggests is several times too high.
