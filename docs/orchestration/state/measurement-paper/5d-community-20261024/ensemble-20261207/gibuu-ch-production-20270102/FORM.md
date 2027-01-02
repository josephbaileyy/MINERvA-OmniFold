# GiBUU CH production request

**Unsigned.** Additions 1 through 5, and the director's line of 2 January 09:56 UTC on protons within 6 fm. Compute-prep reading → limitation-resolver pull request → closed box → fence → director signature.

## Preconditions

- [ ] Bind the pilot judgment and fine-pair input pins in `settings.json`. The job checks the two whole fine logs and verifies T3 and T4 before using the fine grid. No fallback is authorized.
- [ ] The pilot's whole-log reading has none of `ERROR opening`, `Fortran runtime error` or `forrtl: severe`, and confirms the normal final `STOP:` stamp. The boundary reading shows no jump. Bind the reading alongside the judgment before signing.
- [ ] Every pilot T6 share above 1% has been brought to the director.
- [ ] Pilot observations and labeled resource estimates with their bases are filled in `settings.json`. The generated launcher, submit, fetch and bundle hashes below match the closed-box reading.
- [ ] The requested window and budget are signed and the one-job reservation is clear. Verify the whole-node queue and held readback on the runner side. Science has confirmed T6 and the zero-weight row limits (T6-ANSWER.md, `bdae2b5d934d15cfafa7c43333494a659d2a11f98e133b75c429abd06116a9e4`).

## Request

| Field | Value |
|---|---|
| Main commit | ____________________ |
| Pilot receipt and decision | ____________________ |
| Conditional judgment time | ____________________ UTC |
| Grid condition | 0.1 GeV if the fine pilot passes the node gate |
| Window | ____________________ UTC to ____________________ UTC |
| Fence receipt | ____________________ |
| Submitter | limitation-resolver |
| Production signature | ____________________ |
| Account and queue | m5425, regular whole CPU node |
| Requested bound | 1 node, 01:30:00, 1.5 node-hours maximum, one job, no automatic retry |

Target date follows the pilot judgment and the director’s window. The original target is 9 January 2027 at 18:00 UTC if the pilot passed by 6 January, otherwise 18 January. Record the signed window above.

| Pilot time bounds and production estimates | Carbon | Hydrogen |
|---|---:|---:|
| Pilot upper bound in seconds per selected task | 409 | 109 |
| Estimated peak memory per task (KiB) | 8,388,608 | 2,097,152 |
| Estimated peak node disk per task (KiB) | 1,900,000 | 1,900,000 |
| Estimated retained output per task (KiB) | 28,000 | 24,000 |

| Derived or measured quantity | Value |
|---|---:|
| Measured shared input copy size (KiB, rounded up) | 46,757 |
| Estimated production overhead (s) | 300 |
| Expected total and twice expected total (s) | 2,563 / 5,126 |
| Node memory, node disk and scratch requirements (KiB) | ____ / ____ / ____ |
| Actual submitted, started and ended (UTC) | ____ / ____ / ____ |
| Actual peak memory and node-hours | ____ / ____ |

The reported whole-batch MaxRSS is 12,213,832 KiB. Per-task peak memory, per-task disk and isolated overhead were not measured in the pilot. <!-- absence-ok: says which quantities the small test recorded, not that a result doesn't exist --> Keep the receipt observations and resource values distinct. The task times must fit at twice their upper bounds within each wave and the allocation. The job checks free memory against the doubled estimates for task memory and temporary space together, and separately checks temporary space, target filesystem space and quota. It records observed values and compares them to the estimates after each wave. Carbon uses tasks 4001–4080 at 4,000 ensembles, 16 logical CPUs per task, 16 tasks per wave and a limit of 840 seconds per wave. Hydrogen uses tasks 4101–4180 at 48,000 ensembles, one logical CPU per task, in two waves of 40 with a limit of 240 seconds per wave. The overhead allowance is 600 seconds. All waves at their limits plus that allowance take 5,280 of the 5,400 seconds. One GiBUU Run per task, seed `7919 × task + 12345`, frozen physics and 0–100 GeV. The draft simulation time settings are in `settings.json`, pending any further ruling from science.

| Signed SHA-256 | Value |
|---|---|
| settings.json | ____________________ |
| limits.json | ____________________ |
| job.sh | ____________________ |
| submit_remote.sh | ____________________ |
| fetch_remote.sh | ____________________ |
| connect_gibuuchprod.sh | ____________________ |
| SHA256SUMS | ____________________ |

## After termination

`Submitted` means the line `SUBMITTED` with a job number. A successful exit by itself is insufficient because an interrupted connection can exit successfully with no job. Record one terminal fetch and its exit, hashes and accounting. Exit 5 and `pilot_gate.json` identify a failed pilot check before any production event. Exit 6 and `wave_resources.jsonl` report a resource stop. The final JSON includes T6 for each new target and the one old carbon reference. Whole-log readings and signed moments are part of the job JSON. A failed condition or a jump in either target stops use. Bring any carbon run with no negative event, any forbidden negative event, and the diagnostic flags to the director. Record the separate home comparison with old carbon below 20 GeV. No production signature or submit follows from this form alone.

The runner records the real times and memory in the fillable form. Before opening a report for use, check the terminal accounting, checksums and `stop_use`.
