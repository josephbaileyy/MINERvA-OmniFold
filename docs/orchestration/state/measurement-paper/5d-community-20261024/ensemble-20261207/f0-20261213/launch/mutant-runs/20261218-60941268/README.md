# F0 fetch-bind + PARAMS (#2326) mutant run, 2026-12-18

- **Head:** H = 60941268f16dbf33c153ad6d1bce0c7465995094, the PR head before these receipts. Tree porcelain 0 before and after ("TREE clean at H after the run").
- **Slot:** ops FLEET slot 2 GO (16:3xZ), with both conditions met. The driver sha and diff went to the director before START, and the director returned DIR-OK-F0-FETCHBIND-CHAIN. The D17 dry run was accepted in lieu, on three grounds: the parent chain ran clean today, the diff is constants only, and the baseline at exact H was green.
- **Driver:** `chain-60941268.sh.txt`, sha256 83c2c8a68f9e167d1044e5b103345d61da5f9967bfc383c5facbbdc1b099bece, pid 3429478. It is `20261218-149162e1-plus-94b3de67/chain-94b3de67.sh.txt` with only H, ONLY, O and the launch stop changed. It ran one python at a time, serial, nice 19, BLAS 1.
- **Slot log:** `slot-log-60941268.txt`.

| step | window (UTC) | result | output |
|---|---|---|---|
| gates full (168) | 16:32:26–17:17:37 | BASELINE rc=0, `MUTANTS killed=168/168 survivors=-` | `../../../gates/mutant-runs/20261218-60941268/gates-full-run-60941268.txt` |
| launch --only V1,V2,V3,P3,P4 | 17:17:38–17:50:36 | LIVE rc=0, BASELINE rc=0, `MUTANTS killed=5/5 survivors=-` | `launch-only5-run-60941268.txt` |

**Why only these five launch mutants:** they are the production fetch/params mutants whose tests use `fetch_text`, the fixture this PR changed. No launch code changed: login_f0.sh and connect_f0.sh differ from M 3a2ecdca only in the re-pinned BOUND and SL_SHA lines. The connect suite was not changed.
