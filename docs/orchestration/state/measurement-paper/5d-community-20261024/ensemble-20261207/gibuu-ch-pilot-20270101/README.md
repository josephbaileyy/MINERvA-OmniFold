# GiBUU CH pilot

Prepared for independent reading under ORDER-20 and additions 1 through 3. DIFFERENCE.patch gives the changes from gibuu-ch-pilot-2, excluding the checksum manifest and this patch itself. **Unsigned and unrun on NERSC.** FORM.md identifies the exact scripts. CHANGES.md gives the physics conventions and differences from the draft. PRODUCTION.md is a separate proposal.

## Offline checks

Run in this directory with Bash, Linux utilities and Python 3.11. Set TMPDIR to an existing writable private directory. The tests delete their own temporary trees.

```sh
sha256sum -c SHA256SUMS
python3 -IB build.py --check
for f in *.sh; do bash -n "$f" || exit 1; done
python3 -IB test_pilot.py
python3 -IB test_connector.py
```

The first suite uses invented events, a mock 238-file tree, a four-process rendezvous and fake Slurm commands. The second replaces the transport, machine, repository and certificate checks with local fixtures before invoking a disposable copy. It has no socket test. <!-- absence-ok: describes this package's own test_connector.py, not a search of the repository --> TESTS.txt records the local run. Regenerating with build.py without --check changes the launch files if any template or sent input changed. Such edits require updated hashes and fresh readings.

## Handoff

Science checks grids, cards and limits. Review checks the launch code and runs its own isolated test. Cov2d checks the fence. Only limitation-resolver handles a separately signed submit and terminal fetch through the pinned connector. This package grants no access or approval.

The scratch folder is gibuuch-YYYYMMDDTHHMMSSZ. Queued and running jobs, a nonzero ElapsedRaw in 14 days of accounting and the atomic .gibuuch-registered reservation guard against re-entry. A receipt from a cancelled hold with zero elapsed time alone does not block a separately authorized corrected version. The reservation is taken immediately before release. A failed readback cancels without reserving. An uncertain release leaves the reservation in place. Never retry automatically. Escalate cancellation or accounting uncertainty to the director. Keep raw events on scratch. Fetch prints the job logs, digests, pilot.json, log tails and accounting after termination. A nonzero job or fetch exit requires investigation. A failed grid can coexist with a valid pair. Check both grids, the T6 alerts and the T7 boundary counts. No passing pair ends work.

The JSON records up to 20 matching lines per log under probe.log_findings and each task's T1.log_findings, with file and one-based line number. A later exact match still counts for T1. Probe log matches never stop the job. A failed probe leaves a diagnostic JSON with no grids. No decision can be made from that file.

## Limits of verification

No live connection, scheduler, actual GiBUU, CVMFS, ROOT environment or experimental data was used. The main unknown is whether v2019 accepts the external paths, 1000 or 200 lines and the full range. Packed-file access depends on node access times. Neither real resource margins nor the site's accounting retention, held-state fields, fleet paths or credential configuration were verified. The connector inherits the carbon launcher's environment assumptions. Review them on the runner side before any signature. The original gencmp139 test dependency was absent, so the local tests cover the applicable behavior independently.
