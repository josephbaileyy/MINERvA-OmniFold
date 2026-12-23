# fs4 T1 rerun: the GO form (T1 erratum 7)

Each line needs its own GO from the director, a cov2d fence CLEAR and a window token. Each is one connect, run with
`--check-only` first, and **never retried: after a failure of any kind the next try needs a new GO**. A GO line names the
launcher's sha256 and M, both from commands:

```
shasum -a 256 connect_fs4_t1.sh
/usr/bin/python3 -B make_t1_fleet.py --check        # OK, and DEPLOY_M in it is M
```

Command: `bash connect_fs4_t1.sh <launcher sha256> <token> <mode and arguments>`.

**Before every step**
- `hub/NERSC-STOP` is not there, and the step's kind is in the day's `hub/nersc-daily/PLAN-*.md`.
- cov2d's fence at this launcher's sha256 is CLEAR, and its room sum still holds with every other lane's reservation.
- The fs4-readout lane runs it, and adds the row to `hub/nersc-daily/DONE.tsv` straight after.
- Approved by the director under Joseph's blanket approval.

**Last starts under the key that is valid until 2026-12-24T02:03:39Z** (cov2d, 2026-12-23): deploy and pilot
2026-12-23T23:30Z, any fetch 2026-12-24T01:15Z. The pilot runs for at most 1:15 after it starts, and the wait in the queue comes
on top. A pilot that can't be fetched by then is fetched first with the next key.

**New files on pscratch, at most.** Account of every job: m3246_g (GPU).

| step | files | space | what stays |
|---|---|---|---|
| deploy | 3,750 (the script stops above that) | 1.5 GiB | the deploy, for the pilot and the rerun |
| pilot | 1,500 | 0.5 GiB | its records and console, and the logs of failed rows |
| the rerun's six jobs, with the queue | 12,000 | 3 GiB | the products, until they are fetched and cleaned up |

**The limit** (the director, 2026-12-23, for these three steps only): at most 9,200,000 files and 18.4 TiB on pscratch, with
30,000 files kept spare below that. Each step reads `showquota` afresh and stops before it writes anything if the reading plus
one display unit, its own row above and the spare files go over. The script can't see what other lanes have
reserved; cov2d's room sum does that.

## Part 1: the pilot (at most 1.25 node-h)

| # | step | mode and arguments | token family | families= |
|---|---|---|---|---|
| 1 | the deploy, which the rerun uses too | `deploy <M>` | `ACK-COV2D-FS4T1DEPLOY-…` | `-` |
| 2 | the pilot | `pilot <M>` | `ACK-COV2D-FS4T1PILOT-…` | `fs4t1_pilot` |
| 3 | its records | `fetch pilot <id> <since>` | `ACK-COV2D-FS4T1FETCHPILOT-…` | `-` |
| 4 | **only if** the job has ended and `records/DELETED` is missing or `products/` is still there | `pilot-clean <M>` | `ACK-COV2D-FS4T1PILOTCLEAN-…` | `-` |

**Step 2's exact line**, as the login script sends it (no shell setting reaches the job):

```
/usr/bin/env -i HOME=/global/homes/j/josephrb PATH=/usr/bin:/bin T0_LANES=8 sbatch \
  -A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue -N 1 -q regular --time=01:15:00 \
  --job-name=fs4t1_pilot --output=/pscratch/sd/j/josephrb/fs4-t1-pilot-20261222_%j.out \
  /pscratch/sd/j/josephrb/fs4-t1-20261222-deploy/nd-unfolding/sbatch_fs4_t1_pilot.sh \
  /pscratch/sd/j/josephrb/fs4-t1-20261222-deploy <M> /pscratch/sd/j/josephrb/fs4-t1-pilot-20261222
```

**Step 4 changes files at NERSC and submits nothing.** Its GO line says so. It deletes
`/pscratch/sd/j/josephrb/fs4-t1-pilot-20261222/products`, unread, and nothing else. It refuses unless sacct shows the one
pilot job, ended. Logs of rows that
didn't end with exit status 0 stay there, unopened.

**Known risk, accepted by the director on 2026-12-22:** the pilot is the first run of the real entry with its two changed
paths, because prep's sets are at NERSC only. If it fails there, at most 1.25 node-h are lost, and there is no retry without a
new GO.

**Products are deleted unread.** The pilot deletes its own `products/` at the end. If it was killed first, step 4 deletes what is
left, also unread. Nobody opens a pilot product.

**What the pilot decides:** t = (longest row + 77 s) × 1.016.

| pilot result | then |
|---|---|
| t ≤ 2,160 s | run jobs of 0:45, ceiling 32 |
| t ≤ 2,970 s | run jobs of 1:00, ceiling 38 |
| longer, or a row fails | STOP to the director |
| a class over its declared peak | a new queue, a new deploy, and this form again |

## Part 2: the rerun (after the pilot's receipt is committed)

| # | step | mode and arguments | token family | families= |
|---|---|---|---|---|
| 5 | the queue at the fresh root | `queue <M>` | `ACK-COV2D-FS4T1QUEUE-…` | `-` |
| 6 | **only if** a check named missing at-risk files | `putback <M>` | `ACK-COV2D-FS4T1PUTBACK-…` | `-` |
| 7 | t1-go.txt committed, then the six jobs | `submit <M>` | `ACK-COV2D-FS4T1SUBMIT-…` | the six job names |
| 8 | the results | `fetch main <six ids> <since>` | `ACK-COV2D-FS4T1FETCHMAIN-…` | `-` |

The submit checks the 121 at-risk files itself, before any job. If it names missing ones, nothing was submitted: step 6,
then step 7 again under a new GO line.

**Step 6 changes files at NERSC and submits nothing.** Its GO line says so. It can write at most 121 files and 22,082,630
bytes on pscratch, and only the ones that are gone.

The fallback pair (`submit-fallback`, `fetch fallback`) needs the director's ruling and its own lines.
