# cov2d fleet fences that gated the 2026-12-19 windows (provenance copy)

D01 follow-up item 3 (director). These are byte-exact copies of the cov2d fence scripts (and one plant set) at the shas
that produced the FENCE_OUT of each 2026-12-19 window below. They are records, not installed code: cov2d runs fences
only through its fleet `run_fence.sh` table (path + sha). LL5D fence B is deliberately NOT here.
Every file: prot.txt (9de02274, 36 entries) lines 0 as written and 0 lead-stripped; 72 case-folded forms 0.

| file | sha256 (first 8) | gated (window token, by FENCE_OUT) |
|---|---|---|
| fence_arrays_a_fleet-r4.3.3.py | a9dc9f0b | ACK-COV2D-P139SUBMIT-20261219T061701Z, ACK-COV2D-P139FETCH-20261219T130152Z, ACK-COV2D-SEEDSDEBUG-20261219T130600Z, ACK-COV2D-SEEDSDBGFETCH-20261219T134957Z, ACK-COV2D-SEEDSSUBMIT-20261219T135515Z, ACK-COV2D-SEEDSFETCH-20261219T183852Z |
| plants_arrays_a-r4.3.3.py | b2b69f9a | none directly: the plant set that tested r4.3.3 before those windows |
| fence_ew-r2.3.py | 27dbefee | ACK-COV2D-EWSUBMIT-20261219T015958Z, ACK-COV2D-EWFETCH-20261219T060600Z |
| fence_ms_fleet-r1.2.py | aeaa38d1 | ACK-COV2D-MS135SMOKE-20261219T152253Z, ACK-COV2D-MS135FETCH-20261219T155957Z |
| fence_ll5drerun-r3.1.py (LL5D fence A) | e58a336f | ACK-COV2D-LL5DSETNEWENDFETCH-20261219T012135Z, ACK-COV2D-LL5DSUPPSUB-20261219T061022Z |

Windows were matched to fences by the FENCE_OUT sha recorded in the window ledger's OPEN row. Two pairs of FENCE_OUTs
are byte-identical (deterministic output), so SEEDSDBGFETCH and MS135FETCH match an identical earlier/later copy.
SHA256SUMS lists the full shas.
