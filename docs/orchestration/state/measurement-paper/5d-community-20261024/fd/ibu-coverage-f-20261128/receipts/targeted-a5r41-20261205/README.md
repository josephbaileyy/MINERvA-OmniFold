# IBUCOV-F amendment 5 rev 4.1: targeted mutation run, 7/7 killed

**By** tier3-design, 2026-12-05. This is one of the two targeted runs the director set as binding condition (1) for amendment 5.

- **What ran:** the 5 mutants new in rev 4.1 and the 2 re-anchored to the `GPU_SINCE` window ([`a5r41-names.txt`](a5r41-names.txt)), in two shards, by [`run_a5r41_targeted.sh`](run_a5r41_targeted.sh) (nice 10, BLAS/OMP threads 1).
- **Where:** a separate clean checkout (`~/ibucovf-M41`) at `49e6105ffdf10118412e316b05c758140f5030a4`. The runner refuses any other head or a dirty tree. Pinned files (sha256 at that head):
  - `mutants_ibucovf_bulk.py` `46945df3baab4b24ffcab2816c33ba94733aed2be9a9acd0c38e5f9f7728f709`
  - `test_ibucovf_bulk.py` `c4e877bd2e09bde39403cd884ae240518757e14027a028a51ba4b090fb42a7aa`
  - `ibucovf_bulk.py` `f24548fea47ce10cdadb10fe12656db49d2bcbf0306f2f8525f025bd5a679cac`
  - `ibucovf_bulk_connect.template.sh` `3061f85aded6c4da804d26642c85cc561f9a3457123209495649849cd46326fd`
- **Rule:** a mutant counts as killed only if every test ran and none was skipped. An import, setup, timeout (3600 s) or mirror failure counts as BROKEN, not killed. Each shard first runs the unmutated suite as a baseline.
- **Result:**
  - Shard A: the baseline passed (81 tests, none skipped). 4/4 killed, 06:20:57Z to 07:29:41Z.
  - Shard B: the baseline passed. 3/3 killed, 06:21:13Z to 07:22:44Z.
  - Neither log has a SURVIVED, BROKEN, INVALID, Errno, "No space" or Traceback line.
- The logs are copied verbatim ([`mutation-a5r41-A.txt`](mutation-a5r41-A.txt), [`mutation-a5r41-B.txt`](mutation-a5r41-B.txt)). [`SHA256SUMS`](SHA256SUMS) covers every file here except itself and this README.

It is CITABLE FOR "the rev 4.1 tests kill these 7 mutants at 49e6105f", and NOT CITABLE FOR the full 171 + 152 run, which happens at M5 and gates the bulk submit.
