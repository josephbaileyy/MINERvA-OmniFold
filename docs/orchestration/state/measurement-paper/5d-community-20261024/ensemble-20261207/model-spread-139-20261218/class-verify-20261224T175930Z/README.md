# Class check of the 139 model spread, run on its 60 files (fs4-readout, 24 December 2026)

`../../class-verifier-20261209/class_verify_ms139.py` (sha256 03ceea2d…) ran once on omni-fleet, on a clean copy of the commit in `head.txt`, with the home
copy of the run's files. `review` had read the program first, and all checks of #2901 were green at that commit.

- `class-verify.json.txt` is the program's `class-verify.json`, byte for byte. `class-manifest.tsv` and `class-repeats.tsv` are the lists it checked.
- The paths in the report are those of the clean copy and of the output folder on omni-fleet. Neither is needed later: the lists and their sha256 are here.
- **One attempt before it, at 17:59:21Z, was refused (exit code 2) without a check:** the copy lacked
  `release-finegrid-20261207/RELEASE-MANIFEST.tsv`, because only part of the repository was checked out. The folder was added, and the program ran into new
  folders. Its manifest and its table of repeats were the same in both attempts.
