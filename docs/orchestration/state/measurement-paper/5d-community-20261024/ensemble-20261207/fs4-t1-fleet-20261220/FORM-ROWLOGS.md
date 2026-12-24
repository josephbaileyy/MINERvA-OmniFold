# fs4 T1: the failed rows' own logs (one read-only fetch)

Job 63796800 (fs4t1_run_1) failed with exit 1:0 on 2026-12-24. The main fetch
(`receipts/fetch-main-20261224T051751Z`, commit 43a1f45ff5a4d2b6a24ca292843f74828b55c775) names the row but not the reason:

- `fs4_T1R_stability_j50` (node 0, nid001673) ended with exit status 129 after 818 s, at a peak of 43.42 GiB. Its log
  has 288,809 bytes; the finished rows' logs on that node have 3,677 to 3,767.
- `fs4_T1R_stability_j51` (the same node) has no end and an empty time record. Its log has 3,611 bytes.

| Step | Mode line | Token | Families |
|---|---|---|---|
| the two logs | `fetch rowlogs 63796800 2026-12-24T02:16:53Z` | `ACK-COV2D-FS4T1FETCHROWLOGS-…` | `-` |

Command: `bash connect_fs4_t1.sh <launcher sha256> <token> fetch rowlogs 63796800 2026-12-24T02:16:53Z`, with `--check-only` first.

- It reads sacct for that one job, and the two files that `ROWLOGS` in `fetch_t1.sh` names. It writes and deletes nothing at NERSC,
  submits nothing, and opens no product.
- It stops, and brings nothing home, if one of the two is missing or a link, or if they hold more than 20,000,000 bytes together.
- One connection, no retry. The launcher needs 35 minutes left on the key.
- The output is committed before anyone reads it; cov2d's CLEAN comes first.
- The launcher, `fetch_t1.sh` and the tests changed for this. `login_t1.sh`, `putback_t1.sh`, M and every file that computes are unchanged.
- Approved by the director under Joseph's blanket approval, once signed.
