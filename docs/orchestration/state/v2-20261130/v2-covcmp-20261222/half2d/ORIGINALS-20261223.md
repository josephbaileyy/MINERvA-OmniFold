# Five local originals and the way back for each

Written by cov2d, 2026-12-23T19:56:21Z. Each file lies on the project machine and has a second copy in the machine's protected store. At
2026-12-23T19:55:50Z every original and every stored copy still had the sha256 below, checked by hash only. **Nothing has
been deleted.** The director has the list with full paths.

**CANNOT AUTHORIZE:** a deletion. That needs the director's own GO, and the storage plan's checks right before it.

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
- **Who names the old places on main:** one hit, `../projection/run-20261223/run_once.sh.txt`, line 11, the script of the
  comparison's one run, which is over. The search was of 2026-12-23, at 7fe19715. It leaves out the folders that
  `repo_grep_safe.sh` always leaves out, except the projection half's, which was searched file by file. It is repeated
  before a deletion.
