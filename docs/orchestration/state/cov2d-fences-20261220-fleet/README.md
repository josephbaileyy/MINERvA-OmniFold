# cov2d fleet fences of 2026-12-20 (provenance copy; follow-up to cov2d-fences-20261219-fleet)

D01 follow-up item 3, second part (director). These are byte-exact copies of the cov2d fence scripts that were approved and
installed on 2026-12-20 (each a pin-only re-pin of its predecessor, with the director's OK on the sha + diff). They are
records, not installed code: cov2d runs fences only through its fleet `run_fence.sh` table (path + sha).
Every file: prot.txt (9de02274, 36 entries) lines 0 as written and 0 lead-stripped; 72 case-folded forms 0.

| file | sha256 (first 8) | change vs predecessor | gated (window token, by FENCE_OUT) |
|---|---|---|---|
| fence_ll5drerun-r3.2.py (LL5D fence A) | e8067933 | r3.1 e58a336f: CON_SHA ace86a90 -> b7c50dfc (fixed readback launcher, #2356); DIR-OK-FENCE-LL5D-R32-1220 | ACK-COV2D-LL5DSUPPREF-20261220T022620Z |
| fence_f0smoke_fleet-r1.3.4.py | a2033b7a | r1.3.3 ebd9ae99: CON_SHA 9c5532f8 -> fb204aab, FET_SHA 8df9719f -> 0dba8b49; DIR-OK-FENCE-F0-R134-1220 | ACK-COV2D-F0FETCH-20261220T023317Z |
| fence_t0_fleet-r1.7.py | 7aad6ea9 | r1.6 f5ead2f1: CON_SHA c2e8f83d -> 55f985c0, FET_SHA 7cf3089f -> 07aeba64 (#2381); DIR-OK-FENCE-T0-R17-1220 | none: its full-mode run at c89d3172 STOPped (gate 1, FENCE_OUT 2f38753d), superseded by r1.8 |
| fence_t0_fleet-r1.8.py | 9984ca68 | r1.7 7aad6ea9: gate 1's bound-file-moved-at-C check is a NOTE, not a STOP; the 34 SUMS rows == blobs at M gate unchanged (the launcher's own pins gate); DIR-RULING-T0-FENCE-BOUND-AT-M-1220, DIR-OK-FENCE-T0-R18-1220 | ACK-COV2D-FS4T0FULL-20261220T040117Z (FENCE_OUT e1d4e052); the FETCH FULL window to come |

Before use, each re-pin passed a negative check: at a commit with the old pins it STOPs on exactly the changed pin gates.
r1.8's checks: at c89d3172 full CLEAR; a plant that makes one SUMS row differ from its blob at M STOPs on exactly the SUMS gate.
SHA256SUMS lists the full shas.
