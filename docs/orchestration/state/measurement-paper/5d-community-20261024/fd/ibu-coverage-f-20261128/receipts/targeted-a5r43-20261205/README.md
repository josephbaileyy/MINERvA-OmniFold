# IBUCOV-F amendment 5 rev 4.3: targeted mutation run, 3/3 killed

**By** tier3-design, 2026-12-05/06. Rev 4.3 is the director's option (A) after the M5 GPU smoke's `--check-only` refused before any contact.

- **The refusal.** The bound M5 code's `parse_log` capped every logged row at `MAX_LIMIT_S = 43200`. The real submission log has two rows that ask 86400: CPU jobs 62306686 and 62342870. So log-check refused it: `limit 86400 is outside 1..43200`.
- **The fix.** `parse_log` now checks rows already logged against `LOG_MAX_LIMIT_S = 172800`, a sanity bound above every recorded row. `MAX_LIMIT_S = 43200` still applies to the plan and to `log_append`. The ledger is not edited or filtered.
- **Tests** (`test_ibucovf_bulk.py`, class `BulkRev43`):
  - The real log's 5 lines are copied verbatim as a RECORDED fixture, with sha256 `6a21c96b21903e1ff425472132a83311316490f6b7febdbda0f36a39f8f02501`. Log-check gives rc 0 on them.
  - A row asking 172801 is refused.
  - `log_append` still refuses 43260 and 86400 and leaves the file unchanged. It accepts 43200.
- **What ran:** the three mutants in [`a5r43-names.txt`](a5r43-names.txt).
  - `a43-log-cap` sets `LOG_MAX_LIMIT_S` to 43200.
  - `a43-append-cap` widens `log_append`'s cap to `LOG_MAX_LIMIT_S`.
  - `b-log-limit-off` drops `parse_log`'s limit check. It is re-anchored on the new line.
- **Where:** `~/ibucovf-a5r43-wt` on `code/ibucovf-a5r43-20261205`. The mutants ran on the tree committed at `8ea69f31`, the suites at `4288435c`. The only difference between the two is the runner's `CLASSES` line, which no test reads.
- **Pinned files (sha256):**
  - `ibucovf_bulk.py` `eb006ca05ed17f20622d3f1fbc25d0af52b6647f6f528402c1dcd090d34ad919`
  - `test_ibucovf_bulk.py` `7141f877413dcb97051824cc62cc71a19028efe0e49f893bafad6578915abe2f`
  - `mutants_ibucovf_bulk.py` `f2565daaa11eb8aa489acae263a05f7e91d5c51d2304c64cec3caa0a98c1941d`
  - `ibucovf_bulk_connect.sh` `1eadc3343f560b71964e879dd1a07c925f3bca379b43784a06faeeca89c446c8` (BULK_SHA regenerated to `eb006ca0`)
  - `ibucovf_bulk_connect.template.sh` `3061f85aded6c4da804d26642c85cc561f9a3457123209495649849cd46326fd` (unchanged)
- **Commands:** [`run-commands.txt`](run-commands.txt).
- **Result:**
  - Bulk suite: `Ran 86 tests`, `OK` ([`suite-bulk-a5r43.txt`](suite-bulk-a5r43.txt)).
  - GPU suite: `Ran 93 tests`, `OK` ([`suite-gpu-a5r43.txt`](suite-gpu-a5r43.txt)).
  - Mutants: the baseline passed (Bulk, BulkRev2, BulkDriver, BulkRev43; 86 tests, none skipped), then `end 2026-12-06T00:30:27Z: 3/3 killed` ([`mutation-a5r43.txt`](mutation-a5r43.txt)).
- **First attempt, refused:** the runner refused (CLASS-LIST) before any mutant ran, because its `CLASSES` lacked the new `BulkRev43` ([`mutation-a5r43-refused-classlist.txt`](mutation-a5r43-refused-classlist.txt)).
  - The fix adds `BulkRev43` to `CLASSES`; `MUTANTS` is unchanged.
  - The director accepted it after the fact, with a process note: the sha should have reached them before the re-run.
- **Gate option A1 (the director's condition):** every one of the 51 + 15 M5 gate mutants must keep the same entry, and its anchor must occur exactly once at M6, in a span rev 4.3 did not change.
  - [`anchor_check_m6.py`](anchor_check_m6.py) parses `MUTANTS` with `ast` at both revisions. It compares each entry and counts the anchor in the target file at each. It reports the anchor's line and whether its span at M6 overlaps a line rev 4.3 changed.
  - Against the merged head `603a21e0`: `TOTAL 66 mutants; 0 need a rerun at M6`, rc 0 ([`anchor-check-603a21e0.txt`](anchor-check-603a21e0.txt)). The same run at `4288435c` has identical lines ([`anchor-check-4288435c.txt`](anchor-check-4288435c.txt)).
  - Negative control: `b-log-limit-off` gives `same=False M5n=0 M6n=1 line 0->368 overlap=True RERUN`, rc 1 ([`anchor-check-negative-603a21e0.txt`](anchor-check-negative-603a21e0.txt)).
  - The gate names are in [`../gate-a5m5-20261205/`](../gate-a5m5-20261205/).
- The logs are copied verbatim. [`SHA256SUMS`](SHA256SUMS) covers every file here except itself and this README.

It is CITABLE FOR "rev 4.3's tests kill its three targeted mutants, and the M5 gate's 66 anchors are unchanged at the rev 4.3 head". It is NOT CITABLE FOR the gate's own result, which is recorded in `../gate-a5m5-20261205/`.
