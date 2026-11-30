# Read-only pscratch size survey, 2026-11-29/30

Why: IBUCOV-F's stage stopped at its quota gate (`../connects-20261129/RECEIPT.md`: pscratch 17.96 of
20.00 TiB, staging 0.492 TiB, 92.3% > 90%). Freeing at least 0.452 TiB of unused pscratch, under Joseph's
2026-11-27 authorization, starts from this list of candidates. Nothing was removed.

## Code (director-approved bytes)

| File | sha256 |
|---|---|
| `code/pscratch_survey.py` | 9ca2f1fc8c1f19c8063cff35b7b0bf5adf1babe26fa3981526dc35ca81778c6b |
| `code/pscratch_survey.sh` | 572becca720709f45fd926be2da649a6880907a78980af5def8c28990fc28455 |

The wrapper pins the walker's sha256, needs more than 2 h on the cert, claims OUT with a plain mkdir, and
makes one ssh to saul running `env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -`
with the walker on stdin. The walker makes one serial `os.scandir` pass under `/pscratch/sd/j/josephrb`
with `stat(follow_symlinks=False)` only. It opens no file, follows no symlink and writes nothing on NERSC.
It prints a row per top-level entry and per second-level directory: apparent bytes, file count, newest
mtime and that file. Exit codes: 2 usage, 3 a tampered walker or an existing OUT, 4 the cert, 6 the
connect or a non-zero remote, 7 an output without exactly one final END line or with a row-count mismatch.

Local tests before the run used a fake ssh that ran the walker on a temp tree under a Python audit hook
that fails on any `open` event. The ok run passed with an empty stderr. A walker edited to open one file
was caught (rc 6). An existing OUT gave rc 3, a failed ssh rc 6, truncated output rc 7, a tampered walker
rc 3, and bad usage rc 2. The fake recorded the exact remote command string above.

## The run

One run, under ACK-COV2D-PSSURVEY-20261129T232410Z and the director's GO, which cleared directory atimes
against the committed atime baselines (all list regular files only).

- OUT: `pscratch-survey-20261129T232535Z/`, copied from `~/ibucov-data/connects/`
- Window: 2026-11-29T23:25:35Z to 2026-11-30T00:04:10Z, rc 0
- END line: 3914 rows, 0 errors, 2311 s; `raw.err` and `sorted.err` are empty
- The depth-1 total is 17.977 TiB, against showquota's 17.96 TiB
- `raw.tsv` sha256 ce7a279d7e3c02ab6950b7e442563473bb28fe5b0ba330c63422a6b99238d8cc;
  `sorted.txt` sha256 33f334fdc35206f1cbb7e41c0d8a65be6ab25265fbd497d8a73bc8a6e122a62d

## A fact noted, not verified

`cov2d-inputs-20261104/laterals/` holds 10 files totalling 501.5 GiB. Its newest file is named
`runEventLoopOmniFold_5D_MEFHC_active_Muon_Energy_MINOS_1.root`, as one of IBUCOV-F's ten laterals is, and
the count and total size match the ten CFS laterals purge stat'ed. By the director's ruling, these are
cov2d's protected inputs: they are not read, not digest-checked and not used. The bound stage plan is
unchanged.

`SHA256SUMS` lists every file in this directory.
