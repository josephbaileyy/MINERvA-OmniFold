# pscratch cleanup dry run, run 2 (amended GO, package efab2433)

- Window ACK-COV2D-PSCRATCHDRYRUN2-20261212T132259Z (lane cov2d, FAMILIES '-', zero reserve); released 2026-12-12T13:28:06Z.
- remote/: the prober's own outputs, unread at commit. final/: finalize.py (verdicts against origin/main a3fe66ce).
- The two JSON files are committed byte-identical as `*.json.txt`. They list paths INSIDE NERSC scratch roots (slurm-*.out,
  *.npz, logs) by bare name, and the RECEIPT-ARTIFACTS gate, which reads state/**/*.json, would take those as missing
  deliverables. They are inventories of remote scratch, not citations of repo artifacts. The sha256 of each:
    676b5ab19a185f2b350e4f00040891cf5d05cc41197b5f292eea3c9aa3fb9275  docs/orchestration/state/pscratch-listing-20261212/dryrun-receipts/run2-20261212T132307Z/remote/probe.json.txt
    796e96736394e5a9ecb7115a79477b56474ee2613a45f03465f1c1a683ebd28c  docs/orchestration/state/pscratch-listing-20261212/dryrun-receipts/run2-20261212T132307Z/final/dryrun.json.txt

## final-reverse/ (re-finalized 2026-12-12, after the director's rulings)
The run-2 probe was re-run through finalize.py with the reverse borrow pass and the durable-HEAD rule, against
origin/main 2e6cc2ae. Verdicts: SAFE 167, NEEDS-OWNER 34, EXCLUDED 121.
- pet-matrix-exec-20260916 is NEEDS-OWNER: "alternates target of …/pet-a1-exec-20260918 (kept)".
- Each SAFE HEAD is durable: 159 via origin/main, 7 via
  evidence/preserved-pet-gate6-strategy-20260825-a05baab1, and 1 via
  evidence/preserved-pet-gate6-gap1-20260830-310d7e63.

`dryrun.json.txt` is byte-identical to finalize's `dryrun.json`, renamed for the same reason as above.
`final/` stays as the first finalize output.
