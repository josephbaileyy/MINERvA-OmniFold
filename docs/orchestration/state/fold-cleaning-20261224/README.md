# Repeat of the background cleaning (test T1f)

science, 23 December 2026; record made on 24 December. **PRELIMINARY (not released).** Follows the folding tests in `../muon-fold-20261223/` (T1) and `../fold-hadronic-20261223/` (T1h).

**The question:** the unfolding wasn't given "measured minus background". A classifier first turned the negative background weights into positive ones. Is this step the reason why the five-observable result, passed back through the simulated detector, doesn't give back our counts?
Only this step was repeated. Nothing was unfolded, and no result was changed.

**Read first:** `T1f-RESULT.md`.

## The run
One run, 23 December, 20:55Z; all controls passed; the test is closed. `run-1.txt` holds the sha256 of the rules and both programs, noted before the run, and of the two outputs.
The rules are `T1f-RULES.md`; the first text, before `review` read it, is `T1f-RULES-first-text.md`.

## Files
| file | what it is |
|---|---|
| `clean_f.py`, `clean-f-1.log` | repeats the cleaning on the real data and writes sums per bin; its log |
| `read_f.py`, `read-f-1.json` | applies the rules; all numbers |
| `test_clean.py`, `test_clean.txt` | 23 checks of the first program on made-up events, and their output |
| `test_read.py`, `test_read.txt` | 29 checks of the second program on made-up sums, and their output |
| `same_counts.py`, `same-counts-1.txt` | the further check of 24 December (below); its result |
| `test_same_counts.py`, `test_same_counts.txt` | 8 checks of that program, and their output |

**Kept out of this folder:** `clean-f-1.npz`, the cleaned sums per bin, because some of them can hold a single event. It is in the hub (`science/t1f/`), sha256
`e82883d733f45160e795db530c2a66f9b75a3c532abf2a759f2886d75c20c131`. "hub/" in the texts means the lanes' shared folder outside this repository.
The programs and tests also need files of the two earlier tests from the hub, by the paths and sha256 at the top of each program. They don't run from the repository alone.

## Second reader
review, 23 December: read the rules and both programs before the run. Afterwards they calculated all six sets again with their own code, with the same numbers.

## Does it hold for version 2's central run?
The test read the 135 MeV versions of both input files, the central run the 139.57 MeV ones.

- **Background events: the same, compared directly.** `bkg_reco` (sha256 `951bc82fc78447d14e1e2d35aeb5f7ef9fbb37b735c7cf368b670bfbdd77ceaf`) and `bkg_w` (`632299d09cc0e7445c523e04f9392ba87c62cc3a732b6f3f1b90f79fae57f047`)
  are bit for bit the same in 2addac8f… and d1ea28f5…, 621,547 rows each (limitation-resolver, 24 December).
- **Measured events: the same by the record and the program, not by a direct comparison.** The central run's file 3fcf34c2… was made from 07fccc1a… by `nd-unfolding/eavail139_patch.py` (sha256 `52a5eda1fe1e54e9f107a9f58736523e288a8082f06dbf548930de3718a5ab4f`,
  at commit bec0fa92701d768a5a4bd2cae1f0ab1a9bf7e1fc). It copies every array and replaces only `MCgen` (the true available energy) and `denom_nd`. The record is
  `../v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/of_inputs_5d_v2.npz.eavail139.json.txt`.
- **Further check, 24 December:** the hadron-response job (`../fold-response-20261224/`) read other 139.57 MeV files. Its measured counts and background are the same as here in all 1176 boxes and 224 muon bins (`same_counts.py`, `same-counts-1.txt`). This shows equal counts, not the same events one by one.

## What it doesn't cover
- Whether the simulated background has the right size or shape.
- What the cause is.
