# PSCRATCH-REMOVAL-BINDING: the director's binding of the pscratch removal

The director's binding of the package in this directory, written by tier3-design. It covers run 1 (submit, then
fetch). Each connect needs its own cov2d ack and director GO.

## Authority

- **Joseph, 2026-11-27, to the director:** "you can remove things that are unused". This was his answer on the
  pending scratch-removal list: a manifest with sha256 first, then removal by literal path only.
- **Joseph, 2026-11-30, to the director:** "yes lets do it", for exactly this set. Each item was subject to a reader
  check and a hash-vs-CFS manifest:
  - `nd-unfolding/active_universe_5d/standard/merged`, with its verified CFS copy `2d-closeout-stageC-inputs-20261012`;
  - `pet-final-design-20260925`;
  - `pet-improvement-20260922`.
- **DECISION-20261130c:** data deletion is the director's call. Joseph gets a one-line FYI before the submit, and it is
  not a hold.
- **The manifest** (`../pscratch-manifest/receipts/fetch-20261130T200328Z/`, job 62306686) found all three items
  ELIGIBLE, with 0 problems.

## What is bound

**M** = `de6d541d3b86bdd6802a6bebea97b838209482e7`, the merge of #1580. The director accepted the package at its head `f247c886`. The sha256s at M are
computed with `git show <M>:<path> | shasum -a 256`:

- `pscratch-removal/ibucovf_remove_job.py` `679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245`
- `pscratch-removal/ibucovf_remove_check.py` `3be46c431cec2398f05b99039f2b2f217ab8302e1809851244a86b12352d8e88`
- `pscratch-removal/build_removal_list.py` `ca33c484313848d2a156f2fd4b19f972605def493397d737836c9f7f97267875`
- `pscratch-removal/ibucovf_remove.template.sh` `eca909b8e743f78315d8ecdc2ac79223871fa89dbc8772eb5384bc4e3497ac8c`
- `pscratch-removal/ibucovf_remove.sh` `562a2d8fc52239b278debd7f09be5dd67f2b9556e5d731b2034bedb85988fdf4`
- `pscratch-removal/make_driver.py` `b9756ff945d08a11f292684952eacfbf423c074ba8a302c69a9dbeef2bd7bb39`
- `pscratch-removal/removal-config.json` `8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7`
- `pscratch-removal/removal-list.tsv.gz` `47b397e302a5e41d680e5d86dfc6c6a0b5eb8ae6caf1915695400eb5af3de90b`
- `pscratch-manifest/receipts/fetch-20261130T200328Z/out/summary.json` `3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec`
- `ibucov_f_decide.py` `b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34`
- `ibucov_f_jobs.py` `0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327`

The pins inside the driver are:
- `ibucov_f_decide.py` `b1f2a8dc…` and `ibucov_f_jobs.py` `0c921e3b…`;
- the committed fetch receipt's `summary.json` `3eb12432…`;
- the uncompressed list `2039fb9791a7de84bbb64f9287ee7812ba5f5f4b32950864e82f7bce2ab2d152`.

## The items

| item | scratch (removed) | CFS (kept, read-only) | files | links | dirs | bytes |
|---|---|---|---|---|---|---|
| pet-final-design-20260925 | `/pscratch/sd/j/josephrb/pet-final-design-20260925` | `…/pet-studies-20261006/pet-final-design-20260925` | 338,284 | 62 | 28,763 | 348,916,031,687 |
| pet-improvement-20260922 | `/pscratch/sd/j/josephrb/pet-improvement-20260922` | `…/pet-studies-20261006/pet-improvement-20260922` | 131,248 | 44 | 13,815 | 40,457,232,097 |
| active_universe_5d_standard_merged | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged` | `…/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged` | 20 | 0 | 0 | 538,449,139,091 |

The total is 0.844 TiB. The CFS prefix `…` is `/global/cfs/cdirs/m3246/josephrb`.

**EAVAIL139 Part 2** (ibu-chi) reads the CFS copy of `active_universe_5d_standard_merged`, never the pscratch one
(the director's ruling). ibu-chi's #1574 inventory lists the CFS path. After the removal, tier3-design sends ibu-chi
that item's final status.

## The T11 check (condition 1)

This was done before cov2d's ack, at main `de6d541d3b86bdd6802a6bebea97b838209482e7`, which is M (first run at `b57c0d6d`, with the same result).
- **Protected paths.** The 36 `cov2d_protected_paths` in
  `rpd-reco/d2s0e1-20261127/production-config.ready.json` were tested as prefixes against the three scratch
  directories and their three CFS copies: equal, under and above. There were 0 overlaps.
- **Atime files.** Every tracked file on main with "atime" in its name was searched for each item's names and both
  CFS parents: `pet-final-design-20260925`, `pet-improvement-20260922`, `active_universe_5d/standard/merged`,
  `active_universe_5d_standard_merged`, `pet-studies-20261006` and `2d-closeout-stageC-inputs-20261012`. That is 195
  files, a superset of cov2d's 131. There were 0 hits.

## The open item, accepted

Read 4 was the review cap. Its error-path fixes (the fsync inside the NOTREACHED recovery and the atomic submit lock)
and its MINORs are verified by tests and mutants only (run 5, 91/91), not by a fifth read. The director accepted
this on 2026-12-01, given the cap and because the deletion core never moved across the four reads.

## The connects

From a clean, detached checkout of M:

    IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log IBUCOVF_REMOVE_RUN=1 \
      /bin/bash <M>/…/pscratch-removal/ibucovf_remove.sh submit /Users/josephbailey/ibucov-data/connects/remove-submit-<UTC> M
    IBUCOVF_LOG=… IBUCOVF_REMOVE_RUN=1 /bin/bash <M>/…/pscratch-removal/ibucovf_remove.sh fetch JOBID /Users/josephbailey/ibucov-data/connects/remove-fetch-<UTC> M

- **Submit:** in a quiet window the director picks, when no ack is outstanding and no other lane connect is queued.
  It needs cov2d's ack (tokens cite guard `9989b902`, with no exemption) and the director's GO, with at least 2 h of
  cert. The job is `ibucovf_remove`: account m3246, QOS xfer, 24 h limit, `--no-requeue`, `--export=NONE`.
- **Fetch:** only after cov2d's guard shows the job terminal, on its own ack and GO.
- **Stops:** any refusal after contact is reported to the director. Exit 8 from the fetch is a valid result (some item
  not COMPLETE), and every KEEP goes to the director.

**Not covered:** any second run (each needs its own binding addendum and GO), any write outside the run's namespace,
and any CFS write.

## The check-only at M

From the clean, detached checkout `/Users/josephbailey/ibucovf-remove-M` at M, under the ssh stubs, `submit ... --check-only`
with `IBUCOVF_REMOVE_RUN=1` (exit 0), verbatim:

    local gates passed: job 679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245, check 3be46c431cec2398f05b99039f2b2f217ab8302e1809851244a86b12352d8e88, config 8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7, list.gz 47b397e302a5e41d680e5d86dfc6c6a0b5eb8ae6caf1915695400eb5af3de90b, summary 3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec, run 1, M de6d541d3b86bdd6802a6bebea97b838209482e7
    cert: 56856 s left
    check-only: every local gate passed; no connect made

No OUT directory and no submit lock were left behind.
