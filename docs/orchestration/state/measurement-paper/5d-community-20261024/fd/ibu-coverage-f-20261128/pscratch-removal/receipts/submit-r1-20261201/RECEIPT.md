# ibucovf_remove: submit run 1 (2026-12-01), job 62342870

- **Authority:** `../../PSCRATCH-REMOVAL-BINDING.md` (#1581, merged `4047a360`) at M =
  `de6d541d3b86bdd6802a6bebea97b838209482e7`; cov2d's ACK-COV2D-RMSUB1-20261201T063929Z (guard rev 5 `9989b902`,
  GUARD CLEAR, no exemption); and the director's GO, in the quiet window the director opened. START and END went to
  cov2d and LR. The director sent Joseph an FYI before the submit (DECISION-20261130c: not a hold).
- **Before the run:**
  - the cert was checked unpiped (valid to 2026-12-01T22:20:40);
  - the shell had `/usr/bin/ssh` and no stubs;
  - the checkout `/Users/josephbailey/ibucovf-remove-M` was clean at M;
  - no submit lock was present.
- **Command:**

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log IBUCOVF_REMOVE_RUN=1 /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-removal/ibucovf_remove.sh \
        submit /Users/josephbailey/ibucov-data/connects/remove-submit-20261201T065340Z de6d541d3b86bdd6802a6bebea97b838209482e7

- **Stdout, verbatim** (exit 0):

      local gates passed: job 679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245, check 3be46c431cec2398f05b99039f2b2f217ab8302e1809851244a86b12352d8e88, config 8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7, list.gz 47b397e302a5e41d680e5d86dfc6c6a0b5eb8ae6caf1915695400eb5af3de90b, summary 3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec, run 1, M de6d541d3b86bdd6802a6bebea97b838209482e7
      cert: 55618 s left
      fence clear at 06:53:50Z
      submitted job 62342870
      ibucovf_remove submit OK: 2026-12-01T06:53:41Z to 2026-12-01T06:54:36Z

## The files (byte copies of the submit directory, plus the submission log)

- `fence.txt`: GO, fence clear. `squeue.txt` is empty, so no `ibucovf_remove` was queued or running.
- `canonical.txt` is empty: all six item directories and the namespace's parent are canonical.
- `test-only.txt`: accepted. The estimated start was 2026-12-08, a backfill estimate.
- `remote-sha.txt`: the job `679b367d…`, config `8a46f33e…`, list `2039fb97…`, summary `3eb12432…` and script `c04c4ac8…`,
  each equal to the local pin and the local script.
- `jobid.txt`: `62342870`.
- Every `.err` and `put-*` file is empty.
- `submission-log.txt`: the log after the submit (`62342870 86400 ibucovf_remove`). The submit lock was released.
- **Not copied:** the uncompressed `removal-list.tsv` (97,474,906 bytes, sha256 `2039fb97…`). It is the committed
  `../../removal-list.tsv.gz` decompressed, and the remote sha256 equals it.

`SHA256SUMS` covers every file here except itself. The `.err` files are added with `git add -f`.

**Next:** the fetch comes only once cov2d's guard shows 62342870 terminal, on its own ack and the director's GO.
