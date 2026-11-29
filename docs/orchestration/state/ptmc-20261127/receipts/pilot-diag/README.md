# PTMC: why pilot job 62150363 failed (2026-11-29)

**The result.** The pilot failed at startup because of `set -u` in `pilot.sbatch`. Its line 16 sets
`set -u -o pipefail`, and lines 36-39 then source the conda hook and run `conda activate root_6_28`. One of that
environment's activation scripts reads a variable that isn't set, and under nounset bash exits at once with status 1:

```
/global/homes/j/josephrb/.conda/envs/root_6_28/etc/conda/activate.d/activate-binutils_linux-64.sh: line 68: ADDR2LINE: unbound variable
```

The guard `|| refuse "conda activate"` never runs, since `refuse` would have exited 2. The job did nothing after the
activation.

## The record

| what | value | file |
|---|---|---|
| submit | 2026-11-28T14:18:09Z, login12, the launcher's `pilot` mode | [`pilot-submit-session-out.txt`](pilot-submit-session-out.txt) |
| accounting | `FAILED`, exit `1:0`, elapsed 4 s, start 14:26:00Z, end 14:26:04Z on 11-28 (sacct prints NERSC's zone, PST; the line shows 06:26) | [`sacct-20261129T1343Z.txt`](sacct-20261129T1343Z.txt) |
| when it was seen | 2026-11-29T13:43:15Z, by the scheduled post check (one sacct connect, ControlPath=none) | the same |
| the job's stderr | the single `ADDR2LINE: unbound variable` line above, 136 bytes, mtime 06:26:04 -0800 = 14:26:04Z | [`fetch-out.txt`](fetch-out.txt) |
| the job's stdout | 0 bytes: no `[ptmc_pilot] start` line | the same |
| what it left in `$R` | `units`, `tmp`, `logs/pilot-62150363`, `pilot-post` and `claims/post-pilot` are all absent | the same |

The fixed column order of the sacct line is `JobID|JobName|State|Elapsed|ExitCode|Start|End`.

**Why the harness missed it.** `harness_remote.sh:94` replaces conda with a stub
(`conda() { return ${CONDA_RC:-0}; }`), so the real activation scripts never ran under nounset. The batch scripts
that did work leave `-u` off around activation: `2d-unfolding/oofvc/launch/units.sbatch:14` and
`docs/orchestration/state/ibu-chi2-20261123/tier1/t1.sbatch:14` use `set -o pipefail`. The same failure, with a
different variable, is already noted in `2d-unfolding/sbatch_validate_1A_corrected.sh:13-15`.

**The same defect in the login-node script.** `ptmc_remote.sh` sets `set -u` (line 15) and calls conda in its
`activate()` (line 110). So `post-pilot`, `replicas` and `post` would abort the same way, after taking their one-shot
claim. That's why `post-pilot` was not run on this job: `ptmc_pilot_post.py`'s `decide()` would give STOP anyway,
since `job_completed` needs state COMPLETED and exit 0:0, and the claim would have been spent for nothing.
<!-- absence-ok: records this lane's operational decision not to invoke post-pilot on a failed job (the director's ruling), not a claim that a result or study does not exist -->

## The fetch that read the logs

- **What it was.** [`ptmc_logfetch.sh.txt`](ptmc_logfetch.sh.txt) is a copy of `ptmc_logfetch.sh`, sha256
  `8d77e1d3bfb49df2390c548befb8a04722f3d9ac00dfe02252bd9eff95f07d29`. It made one ssh connect (ControlPath=none,
  BatchMode) to a Perlmutter login node.
- **What it did.** It ran `head -c 65536` of the two Slurm logs and `ls -la` of `logs/`, and a stat-only `test -e`
  on five paths. It wrote nothing on NERSC and ran no PTMC code and no python.
- **Its cert check.** It checks the cert itself: `ssh-keygen -L` goes to a file, its status is checked on its own (no
  pipe), and it needs at least 20 min left. See [`cert.txt`](cert.txt) and [`console.txt`](console.txt).
- **Before it ran.** It was tested with a stub `ssh` and stub `ssh-keygen` on PATH, with no connect. The cases: not a
  directory, a non-empty directory, a missing cert, 10 min left, an unparseable cert, `logs/` absent, and the normal
  case. Each refusal exits non-zero, and `ssh` is never called on a cert refusal.
- **Approval.** The director read the wrapper and hashed it. cov2d acked under condition (b), guard rev 2:
  `ACK-COV2D-PTMCLOG-20261129T142654Z`. The director then gave the GO.
- **The run.** It ran once, ssh rc 0, ending 2026-11-29T14:27:56Z ([`end_utc.txt`](end_utc.txt)). cov2d was told
  the end time, and the ack is spent. [`fetch-err.txt`](fetch-err.txt) is empty.
- **atime.** The two `head -c` reads updated the access time of `pilot_62150363.err` and `pilot_62150363.out`. These
  are this lane's Slurm logs, not protected inputs.

## What comes next (not done here)

The re-pilot is a separate, later package. It goes to Joseph through the director, with this diagnosis. It needs:
- `set +u` around the conda hook and activation (with `set -u` after) in `pilot.sbatch`, `replicas.sbatch` and
  `ptmc_remote.sh`'s `activate()`;
- a harness conda stub that reads a variable that isn't set;
- a ruling on `$R/claims`: `claims/pilot` is spent and `claims/post-pilot` is not.

Its node-hours re-spend the pilot's, within the committed 12.5.
