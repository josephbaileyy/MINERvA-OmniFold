# IBUCOV-F full mutation run of binding 3 amendment 4 (rev 3.1): 146/146 killed

This run is the gate the director set for the GPU bulk SUBMIT. The director accepted it on 2026-12-04.

## What ran

- **Checkout:** `~/ibucovf-M4`, detached at `ffda35715caeb75f6745239ea51172bd4c660da6`. That is M⁗, the merge of amendment 4 (#1707).
- **Files, sha256 by command at that checkout:**
  - `gpu-bulk/mutants_ibucovf_gpu.py`: `049f220aff0a0481366bdbf3dc2644b1d0bc7e03805cdce4c249e04d7d917987`
  - `gpu-bulk/test_ibucovf_gpu.py`: `acbb551abfeee662cb1e187a90bf5bbb0d1df86e293edbeb196393898bb5f172`
  - `gpu-bulk/ibucovf_gpu.py`: `b546dedbb47128985a59b507c9b18c3a9a11557c2fa218550cc740046449855d`
- **Names:** `full146-names.txt`, every mutant in the mutants file. The name set equals the file's 146 names, with no duplicates.
- **Runner:** `run_full146.sh`. It deals the names round-robin into three shards (49/49/48) and runs each under `nice -n 10` with every BLAS/OMP thread count set to 1.

## Result

| shard | baseline | start (UTC) | end (UTC) | tally |
|---|---|---|---|---|
| A | suite passes (Layout, Gate, Compare, Driver) | 15:40:20 | 17:48:53 | 49/49 killed |
| B | suite passes (Layout, Gate, Compare, Driver) | 15:40:19 | 17:51:15 | 49/49 killed |
| C | suite passes (Layout, Gate, Compare, Driver) | 15:40:14 | 17:48:23 | 48/48 killed |

- The killed names, sorted, equal the sorted 146-name list: each name was killed exactly once and none survived.
- `grep -c -E 'Errno|No space|INVALID|Traceback'` gives 0 in every log.
- Free disk at the end was 45 GiB. The run started after the 05:15–06:10Z void window, so none of it falls in that window.

## Earlier attempt, not counted

The first launch of this run loaded an older 59-name list, because a `sed` replaced only the first of two occurrences. Its three shards were stopped with `kill -TERM` on their pids. Their logs were empty (0 bytes; stdout to a file is block-buffered), so they are not kept here. The run above is the relaunch with the full list.
