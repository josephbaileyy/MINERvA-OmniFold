# DECISION 2026-12-07 (b): Joseph directs one measurement, with per-event weights for every replica

Recorded by the director under Joseph's delegation of 2026-11-30 (c). It replaces item 4, and for version 2 only
item 3, of `DECISION-20261207-joseph-fine-grid-replica-release-scope.md`. Joseph's assent at 21:02:09Z and 21:06:33Z
was given to the plan as desk relayed it; he may amend any item below, and an amendment is a new commit.

**His words** (desk transcript, UTC, 2026-12-07; read there by the director; typed to the desk session):
- 20:33:17Z: "how many hours would exact/full error bars be (what's the difference?) note we've been severely
  overestimating how long things take, maybe we should audit this or open a lane that does tracking for this type of
  stuff and develops a better metric. also what about my idea of a coverage/covariance that is unbinned";
- 20:41:26Z: "yes I think ideally we report only one measurement and everything is fully unbinned and I think this is
  doable within a few days";
- 20:48:32Z: "why can't we do pseudo experiments on their pt edges? since we expect this to the full measurement and
  uncertainties shouldn't we try to iron all of the possible limitations out?";
- 20:54:46Z: "sure I don't think we need to worry about hours because I think the reset at year end";
- 21:02:09Z, to the items below as put to him with their defaults: "yeah everything sounds good and I'll need another
  hour until I can give more input to the conclusions and also I think we adopt a plan with timings that we actually
  expect where we will be done by friday or saturday or sunday and since we have so many hours we can do more after
  and complete everything and even though we are trying to publish something this weekend we can always do this
  weekend and next weekend or as soon as everything is done";
- 21:06:33Z: "yeah everything sounds good but if we finish something ahead of time might as well keep going right? we
  can just move everything else ahead. like if the design and test plans finish in a few hours then we maybe can
  start putting stuff in the queue tonight or tomorrow".

## The decision

1. **One measurement.** The five-observable result is the measurement. In version 2 the 2D-only result is a
   cross-check, not a second measurement.
2. **Per-event weights for every replica.** Every unfolding behind the reported covariance is rerun and its per-event
   weights are kept, with the event list stored once. Statistical replicas: 2,000, confirmed after the pilot. For
   each existing replica the new weights must reproduce the saved fine-grid result (exactly in double precision; to a
   stated tolerance in the stored precision).
3. **Pseudo-experiments are rerun**, with the estimator's fine grid unchanged and one extra histogram per unfolding on
   a union muon grid that holds both this analysis's pT edges and MINERvA's. A rerun with the same seed must reproduce
   its saved result. Their per-event weights are not stored; they are regenerated on demand.
4. **Closure and coverage are declared before any number is read**, at: the 16 cells; the fine muon grid on both edge
   sets; the five one-dimensional projections. The like-for-like form uses the same number of replicas at each
   held-out tune.
5. **Storage.** The new products may be written to the project disk above the 3 TB rule for his area, in single
   precision unless the pilot shows that it changes the 16 cells.
6. **Order.** Build the product and run the tests first. The fixes are then chosen by him from the priced limitations
   table, and the allocation left before the allocation year ends (about 2027-01-19) is used for them.
7. **Version 1 is unchanged.** Its text and scope stay as his co-author is reading them, including the one sentence on
   the fine-binned projection that the earlier decision placed.
8. **Timing.** The product and its tests are planned for 2026-12-11 to 12-13. The dates are a ceiling: each step
   starts when the step before it has finished, and the gates between them stay (a declaration read and merged, the
   writers merged, a GO for the pilot, the reproduction controls). Publication this weekend, next weekend or when
   everything is done is his act and his choice.

## What this does not do

- It gives no GO. The pilot, the production and every copy are separate fenced packages with their own approvals.
- It does not publish, and it does not lift the deposit hold of 2026-12-01.
- It does not promise that a test passes. A test that fails is reported as failed. No text may say "passes closure" or
  "validated" for a binning before its read-out is on main.
- It does not change the estimator. A fix that changes it (a bias or scatter correction, a training change) is a new
  decision taken from the limitations table.

## Routing

- The ensemble's design declaration, its writers and the pilot: the ibu-chi lane (it wrote the central per-event
  writer). Closure, coverage and the like-for-like wrapper: the five-observable lane. The pseudo-experiment wrappers
  and the priced limitations table: the limitation-resolver lane. Fences, windows and copies: cov2d.
- The costs quoted to Joseph before this decision: 6.04 CPU node-hours for 256 unfoldings, 0.0236 each
  (`state/measurement-paper/5d-community-20261024/S1-REPORT.md`), a recorded GPU-account timing
  (`state/gpu-timing-20261023/REPORT.md`), and the allocation balances of the 2026-12-05 iris read
  (`DECISION-20261205-ibucovf-binding3-amendment5-bound.md`, `DECISION-20261205-eavail139-binding3-p-bound.md`).
