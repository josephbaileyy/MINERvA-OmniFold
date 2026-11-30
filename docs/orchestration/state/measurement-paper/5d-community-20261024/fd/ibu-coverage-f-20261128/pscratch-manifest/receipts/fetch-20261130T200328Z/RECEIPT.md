# ibucovf_manifest: the fetch (2026-11-30), job 62306686 COMPLETED, every item ELIGIBLE

- **Authority.** The director's exception, 20:02Z: second connect of the cert, allowed because the job was terminal
  per cov2d's guard. cov2d's ACK-COV2D-MFETCH2-20261130T200259Z (guard rev 4 `0fb862c8…`, GUARD CLEAR, exempt row
  `62306686|ibucovf_manifest|COMPLETED`), and the director's GO. START and END went to cov2d and LR. This cert's
  first connect was status connect 1 (`../status-20261130T181410Z/`).
- **Command.** One run from the clean detached checkout at M = `5c4568d9f0664bbbcd2e1d2f84496a7507de44c5` (driver
  `a1c699b0…`), in a shell with `/usr/bin/ssh` and no stubs:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-manifest/ibucovf_manifest.sh \
        fetch 62306686 /Users/josephbailey/ibucov-data/connects/manifest-fetch-20261130T200328Z 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5

- **Stdout, verbatim** (exit 0):

      local gates passed: job ad368da50b336bfcf9c6764ade7d6f422e59f8b12ffc2c1b3b53ee85a8e05b3f, check 6fa575811262ee96615b76559f07cc8330f67c153005414b2050a8f1d195c32a, config 56ccc8026757a1a09818e73f7b79a458ba16b5b05a3ba0423be20e002b59a4e0, decide b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34, jobs 0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327, M 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5
      cert: 40159 s left
      pet-final-design-20260925 ELIGIBLE regular=338284 links=62 other=0 unlisted_matched=0 bytes=348916031687 (non-dir entries 338346 = regular + links + other)
      pet-improvement-20260922 ELIGIBLE regular=131248 links=44 other=0 unlisted_matched=0 bytes=40457232097 (non-dir entries 131292 = regular + links + other)
      active_universe_5d_standard_merged ELIGIBLE regular=20 links=0 other=0 unlisted_matched=10 bytes=538449139091 (non-dir entries 20 = regular + links + other)
      RECHECK AGREES: every item ELIGIBLE
      ibucovf_manifest fetch OK: 2026-11-30T20:03:29Z to 2026-11-30T20:05:26Z

## The job

The sacct row, verbatim: `62306686|ibucovf_manifest|COMPLETED|0:0|8246|billing=2,cpu=2,mem=4G,node=1|xfer|m3246`.
It charged 0 node-h (xfer). Its RESULT line names all three items ELIGIBLE, and `job.err` is empty. `summary.json`'s
`elapsed_s` is 8238 (2.29 h).

| item | regular | links | dirs | bytes | CFS manifest |
|---|---|---|---|---|---|
| pet-final-design-20260925 | 338,284 | 62 | 28,763 | 348,916,031,687 | 338,284 files, `6b19c3cb…` = committed |
| pet-improvement-20260922 | 131,248 | 44 | 13,815 | 40,457,232,097 | 131,248 files, `97fa0811…` = committed |
| active_universe_5d_standard_merged | 20 | 0 | 0 | 538,449,139,091 | 10 files, `73775251…` = committed; 10 more matched unlisted (hash-cfs) |

- Total: 927,822,402,875 bytes (0.844 TiB).
- On CFS, every count equals the scratch count.
- For each PET item, non-dir entries minus manifest files is exactly the committed link count: 338,346 = 338,284 + 62,
  and 131,292 = 131,248 + 44. Each link is verified by its target on both sides against the CFS link list and its twin.

## What is committed here, and what is not

The receipt was ruled by the director, 2026-11-30.
- **Committed:** the driver's files (`code.txt`, the UTC stamps, `sacct-job.txt`, the job's stdout and stderr, the
  `.err` files, `extract.txt`, `check.txt`). From `out/`: `summary.json`, `SHA256SUMS`, every `problems`, `unlisted`
  and link-list file, and all of active_universe's files. The `.out` and `.err` files are added with `git add -f`.
- **Not committed:** each PET item's six large per-item files. These are `entries.tsv`, `cfs.entries.tsv`,
  `scratch.sha256`, `cfs.sha256`, `cfs.manifest` and `cfs.manifest.twin`, 19–58 MB each and about 455 MB in all, plus
  `out.tar` (`1e5da8d7…`). Each is pinned by its digest in the committed `out/SHA256SUMS` (the job's own, `bccc5cbc…`)
  and in `ALL-FILES.sha256` (every file of the connect directory, 45 files, including `out.tar`).
- **The two local copies of the whole connect directory**, each checked with `shasum -a 256 -c` against
  `ALL-FILES.sha256` (0 mismatches) and `out/SHA256SUMS` (0 mismatches):
  - `/Users/josephbailey/ibucov-data/connects/manifest-fetch-20261130T200328Z/`
  - `/Users/josephbailey/director-tools/archives/ibucovf-manifest-20261130/`

The removal list built from these files is committed gzip'd with the removal package, and the removal config pins
both its digests.
