# IBUCOV-F amendment 5 rev 4.2: targeted mutation run, 4/4 killed

**By** tier3-design, 2026-12-05. These are the four mutants the rev-4 targeted run left: two SURVIVED and two BROKEN by a hang (`../targeted-a5r4-20261205/`). Rev 4.2 is a change to the test file only, accepted by the director.

- **What ran:** `t-cancel-confirm`, `t-committed-sd-off`, `b-read-regular` and `t-log-check-off` ([`a5r42-names.txt`](a5r42-names.txt)).
  - They ran in two shards, one hanging mutant in each, by [`run_a5r42_targeted.sh`](run_a5r42_targeted.sh) (nice 10, BLAS/OMP threads 1).
  - No other mutation runner was live.
- **Where:** a separate clean checkout (`~/ibucovf-M42`) at `2577ebdf11d89ba75561ecd44a6b16ab39e960e5`. Pinned files (sha256):
  - `test_ibucovf_bulk.py` `0235151c03544642818d4e61ac064ecdb411a1b8332fbab97095ffb465398627`
  - `mutants_ibucovf_bulk.py` `46945df3baab4b24ffcab2816c33ba94733aed2be9a9acd0c38e5f9f7728f709`
  - `ibucovf_bulk.py` `f24548fea47ce10cdadb10fe12656db49d2bcbf0306f2f8525f025bd5a679cac`
  - `ibucovf_bulk_connect.template.sh` `3061f85aded6c4da804d26642c85cc561f9a3457123209495649849cd46326fd`
- **Rule:** the runner's usual rule. A mutant counts as killed only if every test ran and none was skipped. A timeout or mirror failure is BROKEN.
- **Result:**
  - Both baselines passed (83 tests, none skipped). These are the suite run for rev 4.2.
  - Shard A: 2/2 killed, 16:03:07Z to 16:50:45Z.
  - Shard B: 2/2 killed, 16:03:12Z to 16:50:16Z.
  - The two former hangs are now killed within the run, through the test suite's 900 s wall on each driver call.
- The logs are copied verbatim. [`SHA256SUMS`](SHA256SUMS) covers every file here except itself and this README.

It is CITABLE FOR "rev 4.2's tests kill the four mutants rev 4 left", and NOT CITABLE FOR the full 171 + 152 run, which happens at M5 and gates the bulk submit.
