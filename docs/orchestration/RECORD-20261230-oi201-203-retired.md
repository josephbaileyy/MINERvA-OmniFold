# RECORD — OI-201, OI-202 and OI-203 retired: each one's closing condition was met on 2026-11-06 (2026-12-30)

**By** the director-assistant lane, on ops' request. It is not the owner of these rows. It takes effect only if the
director merges it. Measured at `origin/main` `f06396e8b5924a89d3fc6aa9a1d38304a1a47ae4`.

**Why.** The three rows still read `ACTIVE`, with next steps that have since been taken. An agy read of
`docs/OPEN_ITEMS.md` (2026-12-29, unchecked) named them; each was then checked against its own outcome record.

**Changes no** result, receipt, published value or note sentence. It moves three rows from `active` to `retired`.

## OI-201 — retired, stage 1 ended by a STOP

- **Closing condition** (`work-items.tsv`): *"stage 1's coverage receipt is merged, or a STOP ends it"*.
- **Met:** a STOP ended it.
  [`OUTCOME-20261106-1b-stage1-receipt-stop.md`](OUTCOME-20261106-1b-stage1-receipt-stop.md): the receipt stops on §2b,
  and stage 1 ends under rule (iii), unrepaired. The later stages of binding 3 do not run.

## OI-202 — retired, the read is merged

- **Closing condition:** *"the read's readout or STOP receipt is merged"*.
- **Met:** [`OUTCOME-20261106-ref-g1-r1-differ.md`](OUTCOME-20261106-ref-g1-r1-differ.md), on the read merged by #820
  (merged 2026-11-06T05:53:26Z).

## OI-203 — retired, step two's read is merged

- **Closing condition:** *"step two's read receipt is merged, or a STOP"*.
- **Met:** [`OUTCOME-20261106-ref-c2c1-read.md`](OUTCOME-20261106-ref-c2c1-read.md); the read is #844
  (merged 2026-11-06T15:12:55Z).

## Not decided here

- Each outcome record's own "licenses" and "does not license" parts stay in force. Nothing here permits any text.
- The OI-202 outcome record puts one question to Joseph (whether the dependence on the unfolding method enters as an
  uncertainty, a stated limitation, or both). Joseph answered it on 2026-11-08: a stated limitation
  ([`DECISION-20261108-joseph-note-framing-and-estimator-dependence.md`](DECISION-20261108-joseph-note-framing-and-estimator-dependence.md),
  item 3).
- OI-201: after this stop, a new 5D coverage test was declared, on Joseph's word
  ([`DECISION-20261108-joseph-5d-coverage-and-parallel-studies.md`](DECISION-20261108-joseph-5d-coverage-and-parallel-studies.md),
  item 1). Retiring OI-201 says nothing about that test.
- OI-200 is not covered: it was not checked here.
