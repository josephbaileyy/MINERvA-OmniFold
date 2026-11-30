# PTMC replicas: HELD on a queue estimate (2026-11-30)

**What happened.** After post-pilot's PROCEED (L = 143 min; `../repilot-run/`), the director asked for the replicas
launch request on 2026-11-30. The replicas must end by about 14:00Z, because while a `ptmc_` job is pending or running
cov2d gives no acks to any lane. COVFIX B3 run 8 must launch by 18:02:17Z.

Before submitting, one read-only login session (A) read the balance and asked the scheduler for a start estimate with
the replicas' exact resources. `sbatch --test-only` creates no job.
- **Its ack:** cov2d's `ACK-COV2D-PTMCQEST-20261130T053239Z` (guard rev 2, GUARD CLEAR, 86 rows).
- **Its cert check:** separate and unpiped (`cert.txt`), with 54021 s left at 05:31:55Z.
- **Its command:**
  `ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 saul.nersc.gov "ssh -o BatchMode=yes -o ConnectTimeout=10 login12 'hostname; date -u +%FT%TZ; iris; sbatch --test-only -A m3246 -q regular -C cpu -N 5 --exclusive -t 143 --wrap=true'"`
- **The run:** ssh rc 0, remote at 05:33:09Z on login12, ended 05:33:12Z (`rc.txt`, `end_utc.txt`).

## Output (`iris-out.txt`, verbatim)

```
login12
2026-11-30T05:33:09Z
Project      Charged(user)    Allocated(user)     Charged    Allocated
---------  ---------------  -----------------  ----------  -----------
m3246               2621.7            10000.0     19857.5      20000.0
m3246_g             1296.2            90000.0    156610.0     180000.0
sbatch: Job 62275066 to start at 2026-12-01T10:09:12 a using 1280 processors on nodes nid[004349,004626,006065,006088,006259] in partition regular_milan_ss11
```

**Reading.**
- **The balance.** m3246 has 20000.0 − 19857.5 = 142.5 left. It was 165.7 at 2026-11-29T20:35Z. The user charge went
  from 2621.2 to 2621.7, which fits the pilot's 1964 node-s. m3246_g has 23390.0 left.
- **The estimate.**
  - The estimated start is 2026-12-01T10:09:12 in NERSC's local time (PST, as sacct prints it), which is about
    2026-12-01T18:09Z.
  - That is roughly 36 h after the read, past the 14:00Z deadline and past the cert (2026-11-30T20:32:17Z).
  - `62275066` is the scheduler's would-be job id. `--test-only` submits nothing.

## The ruling (the director, 2026-11-30)

**Option 1: the replicas are HELD.**
- $R, `pilot-post/PROCEED` and `time_limit_minutes` = 143 stay in place.
- `replicas` mode re-derives PROCEED and L from fresh accounting when it submits.
- **Why hold.** A `ptmc_` job pending for about 36 h would freeze cov2d's acks for every lane, and it would outlive the
  cert.
- **No QOS or account change now.** Premium, overrun or m3246_g would change bound bytes, so each would need a new
  package and binding. The director is putting the GPU route to Joseph alongside the shrinking CPU balance.
- **At the next cert.** Re-run the `--test-only` estimate first, and bring it to the director. Submit only if the
  estimated start leaves room for the other lanes.

Nothing was submitted. `iris-err.txt` holds NERSC's login banner.

## Re-estimate at the next session (2026-11-30T17:51Z; `estimate-20261130T1751Z/`)

**Why.** The director's ruling at the next cert: re-run the `--test-only` estimate first. He also asked for two 1-node forms, to see whether node count drives the wait.
- **Ack:** cov2d's `ACK-COV2D-PTMCQEST3-20261130T175048Z` (guard rev 3, sha256 `82915268…`, GUARD CLEAR, 87 matching rows, 1 exempt).
- **GO:** the director's.
- **Cert check:** separate and unpiped (`cert2.txt`). Valid to 2026-12-01T07:12:49, about 13.4 h after 17:51:00Z.
- **The one command:**
  `ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 saul.nersc.gov "ssh -o BatchMode=yes -o ConnectTimeout=10 login12 'hostname; date -u +%FT%TZ; iris; sbatch --test-only -A m3246 -q regular -C cpu -N 5 --exclusive -t 143 --wrap=true; sbatch --test-only -A m3246 -q regular -C cpu -N 1 --exclusive -t 143 --wrap=true; sbatch --test-only -A m3246 -q regular -C cpu -N 1 --exclusive -t 60 --wrap=true'"`
- **The run:** ssh rc 0. Remote at 17:51:12Z on login12, ended 17:51:20Z (`rc.txt`, `end_utc.txt`).
- **Nothing was submitted.** Neither output file contains a "Submitted batch job" line. `sbatch --test-only` prints its estimate on stderr, so the three lines are in `iris-err.txt`, after NERSC's banner.

**Output.** `iris-out.txt` holds the hostname, date and iris. The sbatch lines are from `iris-err.txt:28-30`, verbatim:

```
m3246               2621.7            10000.0     19858.4      20000.0
m3246_g             1296.2            90000.0    156968.2     180000.0
sbatch: Job 62310562 to start at 2026-12-01T15:30:28 a using 1280 processors on nodes nid[004185,004783,004844,004900,004964] in partition regular_milan_ss11
sbatch: Job 62310567 to start at 2026-12-01T15:23:18 a using 256 processors on nodes nid006023 in partition regular_milan_ss11
sbatch: Job 62310568 to start at 2026-12-01T15:23:20 a using 256 processors on nodes nid006023 in partition regular_milan_ss11
```

**Reading.**
- **The balance.**
  - m3246 has 20000.0 − 19858.4 = 141.6 left. It was 142.5 at 05:33Z.
  - m3246_g has 23031.8 left.
- **The estimates.** They are in NERSC's local time (PST), so all three start at about 2026-12-01T23:2xZ, roughly 29.5 h after the read.
  - That is later than the 05:33Z estimate (10:09 PST) and past the cert.
  - The 1-node forms (15:23 PST) are no earlier than the 5-node form (15:30 PST). The partition's backlog drives the wait, not the node count.
- **The ruling (the director, 2026-11-30).** The replicas stay held. Whether a `ptmc_reps` job could get a guard exemption, like `ibucovf_manifest`'s, is with the director and cov2d. Nothing acts on that here.
