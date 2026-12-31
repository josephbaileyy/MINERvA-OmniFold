# The closure files of T1 and T0, home

**State, 31 December 2026:** written and tested locally; nothing has run at NERSC. The step and its limits are in [`FORM.md`](FORM.md).

The closure tests of the T1 and T0 runs left 72 files on scratch: two cells in each run, 18 truths each with the nominal one. NERSC may purge a file 56 days
after its last access. For T0R's 18 files that day was 31 December 2026; for the others it is 14 or 20 February 2027. All 72 were there on 31 December, 20:41Z
([`../w-products-20270102`](../w-products-20270102/README.md), whose step read their sizes and dates). The director decided the same day to bring all of them home.

| file | what |
|---|---|
| `files.tsv` | sha256, size, cell and path. The sums are those that the two readouts recorded in their manifests: T0's of 20 December (a test compares them) and T1's of 26 December. The sizes and paths are from the step of 31 December |
| `home_head.sh`, `home_tail.sh` | the sources of `home_remote.sh`, the script that is sent; from `../w-products-20270102`. **New:** one list in place of two, and a missing or differing file no longer stops the others |
| `mk_wclosures.py` | writes `home_remote.sh` and `connect_wclosures.sh`; `--check` compares them |
| `connect_wclosures.sh` | the launcher that ran on 31 December, with another heading, output folder and script checksum: six lines. `diff` the two |
| `unpack.py` | unpacks the tar here, only if it holds exactly the files that the log calls OK, at their recorded sums |
| `faults.txt` | the output of `tests/plant_faults.py` |

**Tests:** `python3 -B tests/test_wclosures.py`, 17 tests on made-up files. 37 planted faults: 35 caught; the other 2 change nothing, because a second check stops
the same case (named in `faults.txt`). The fault run first tests the package as it is, which must pass.

**Cannot authorize:** a connect, a copy of any other file, or a deletion.
