# Five local originals, removed, and the way back for each

**All five were removed on 2026-12-23 at 20:32:08Z,** by the director's GO-STOREA-FIVE-1223. The copies in the project machine's
protected store are now the only ones on this machine. No folder and no other file was removed.

**CANNOT AUTHORIZE:** another deletion.

| set | file | bytes | sha256 | way back, besides the stored copy |
|---|---|---|---|---|
| cov2d-a1 | `truth_G18.npz` | 542,304 | `8bf3f0c868bfbe7ec5b9330f7bcd5472bac11450ad9ef361a1cb92bd26ba2cd7` | its source at NERSC; also the first half of `s.out` |
| cov2d-a1 | `truth_AR23.npz` | 542,304 | `b3895fbb4a0d5f2f4d4c6a4b385379f35089c1dd9fc47d146317558bb454dca1` | its source at NERSC; also the second half of `s.out` |
| cov2d-a2 | `bins_G18.tsv` | 14,623 | `b33b5ed5f178cffc49e558cb36e5c878c41d370f8e6f18ec1d2b808243cf1a16` | `rebuild_bins.py`, from main |
| cov2d-a2 | `bins_AR23.tsv` | 14,643 | `a72e970ff1df000021be4bf702049f56209e1eff9920be3683e8a90dcd00e918` | `rebuild_bins.py`, from main |
| cov2d-a3 | `s.out` | 1,084,608 | `ade83acdbf5b2314fa89b7e56b3a66d170415c80717c451de5f84a81d0f6cea6` | the two truth files joined, G18 first (checked by hash) |

- **The NERSC sources** were there with these sha256 on 2026-12-22. They haven't been looked at since. The committed
  `null_G18.json` and `null_AR23.json` name the same sha256 (`FILE-LIST.md`).
- **`rebuild_bins.py`** opens neither table and writes nothing. It compares only the sha256. To get the files back, write out
  the bytes it hashes. Its command is at the top of the program.
- **If the comparison ever runs again,** its `--half2d` folder needs the two tables. Make them with `rebuild_bins.py` first.

## The removal

| Check | Result |
|---|---|
| The planted-file test of the protected store, 20:31Z | PASS |
| `rebuild_bins.py` on main (1012cc18) | the approved bytes, 023f96d2 |
| The five originals, right before | each an ordinary file of ours, no link, not open anywhere, with the sha256 above |
| The stored copies, right before and after | 5 of 5 have the sha256 above |
| Who names the old places | the script of the comparison's one run, on main and in the hub; limitation-resolver's note that it was to read the program; cov2d's own notes. All of that work is over. One folder that the search tool leaves out without naming it wasn't searched |
| NERSC window open, fence or check running | none |
| Afterwards | the five are gone, and the eight small text files beside them are unchanged in size and time |

The listings and the output of each check are on the project machine, in cov2d's folder. They hold full paths:

| file | sha256 |
|---|---|
| `before.txt` | `2341a0b30f610fe96df6e53edbfb716a471e3e8ff9324a77921983f465614322` |
| `after.txt` | `a94df5c4276691fec09cfe3d33284a12a1320333953fd000b683f5779ab35c5c` |
| `precheck.txt` | `747f7417e9f4e652e45ae6df64fb6f5284d189b786f4023eb82e819ca6c10970` |
| `after-check.txt` | `f29e270a38edb13c76b7ab0247706af4ceb3699e123f34696166e16cb099845d` |
| `name-search.txt` | `0735ddc9a2293092e6ac961a01d9c5301be29b355103e372f5e3ccb340458e7e` |
| `plant-test.txt` | `9961a5c31b9ebe5510b6a0ba9f49228995d62acbd5e38375f93fc672d9ad97b9` |
