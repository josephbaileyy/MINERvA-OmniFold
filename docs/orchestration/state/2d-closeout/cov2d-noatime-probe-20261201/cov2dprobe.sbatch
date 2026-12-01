#!/bin/bash
#SBATCH -A m3246
#SBATCH -q debug
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH -t 00:05:00
#SBATCH -J cov2dprobe
#SBATCH --no-requeue
#SBATCH -o /pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201/out/compute-%j.out
# cov2d O_NOATIME probe, compute-node part (director's GO 2026-12-01; cap 0.1 node-h: 1 node x 5 min = 0.083).
# It only reads and stats the compute label's probe files; it writes nothing to CFS. remote.py's copy goes under the
# pscratch probe namespace, and the rows go to this job's stdout on pscratch.
bash /pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201/code/probe-node.sh compute
