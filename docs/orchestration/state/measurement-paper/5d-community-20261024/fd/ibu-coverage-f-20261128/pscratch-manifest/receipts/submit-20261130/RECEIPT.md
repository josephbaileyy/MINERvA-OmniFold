# ibucovf_manifest: the submit (2026-11-30)

- **Authority.** The director's binding of M = `5c4568d9f0664bbbcd2e1d2f84496a7507de44c5` (the merge of PR #1537),
  cov2d's ACK-COV2D-IBUCOVFMANIFEST-20261130T164944Z (guard rev 3, GUARD CLEAR, launch by 17:49:44Z), LR START, and
  the director's GO. LR END followed.
- **Command.** One run, from a clean detached checkout at M, in a shell with `/usr/bin/ssh` and no stubs:

      IBUCOVF_LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log /bin/bash \
        <M>/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/pscratch-manifest/ibucovf_manifest.sh \
        submit /Users/josephbailey/ibucov-data/connects/manifest-submit-20261130T165041Z 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5

- **Stdout, verbatim** (exit 0):

      local gates passed: job ad368da50b336bfcf9c6764ade7d6f422e59f8b12ffc2c1b3b53ee85a8e05b3f, check 6fa575811262ee96615b76559f07cc8330f67c153005414b2050a8f1d195c32a, config 56ccc8026757a1a09818e73f7b79a458ba16b5b05a3ba0423be20e002b59a4e0, decide b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34, jobs 0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327, M 5c4568d9f0664bbbcd2e1d2f84496a7507de44c5
      cert: 51726 s left
      fence clear at 16:50:50Z
      submitted job 62306686
      ibucovf_manifest submit OK: 2026-11-30T16:50:42Z to 2026-11-30T16:51:21Z

- **Job.** Slurm job **62306686**, `ibucovf_manifest`: account m3246, QOS xfer, `-C cron`, 24 h limit,
  `--no-requeue`, `--export=NONE`. Namespace `/pscratch/sd/j/josephrb/ibucovf-manifest-20261130`.

## The files (byte copies of the submit directory, plus the submission log)

| File | Written by | Content |
|---|---|---|
| `code.txt` | the driver | the pinned sha256s, M, and the wrapper's own sha256 (`a1c699b0…`) |
| `sacct.txt`, `sacct.err` | the fence's `sacct -X -n -P -u josephrb -S now-14days` | 14 days of rows; no error |
| `squeue.txt`, `squeue.err` | the fence's `squeue -h -u josephrb -o '%i\|%j\|%T'` | empty: nothing queued; no error |
| `fence.txt` | `ibucov_f_decide.py fence` | `GO: fence clear` |
| `canonical.txt` | the remote canonical-path check of every configured path and the namespace parent | empty (pass) |
| `ibucovf_manifest.sbatch` | the driver | the job script, sha256 `342f47c5…` |
| `test-only.txt` | `sbatch --test-only` of that script | accepted; estimated start 2026-12-07T16:04:57 (cron partition) |
| `put-job.txt`, `put-config.txt`, `put-sbatch.txt` | the three uploads into the new namespace | empty (no error) |
| `remote-sha.txt` | `sha256sum` on the remote | the job, config and script, equal to the local pins and the local script |
| `submit.err`, `jobid.txt` | `sbatch --parsable` | no error; `62306686` |
| `start_utc.txt`, `end_utc.txt` | the driver | 16:50:42Z, 16:51:21Z |
| `submission-log.txt` | a copy of `~/ibucov-data/ibucovf-submissions.log` after the submit | `62306686 86400 ibucovf_manifest` |

The `.err` files are added with `git add -f` (the repository's `.gitignore` drops them). `SHA256SUMS` covers every
file here except itself; the copies were checked against the originals with `shasum -a 256 -c`.

## What follows

The fetch is a separate read-only connect, one per cert at most, each on its own cov2d ack and director GO, after
cov2d's pin of 62306686 merges: `sacct` for 62306686, and the fetch only if it is `COMPLETED 0:0`; if it is pending
or running, the state is recorded and the connect exits.
