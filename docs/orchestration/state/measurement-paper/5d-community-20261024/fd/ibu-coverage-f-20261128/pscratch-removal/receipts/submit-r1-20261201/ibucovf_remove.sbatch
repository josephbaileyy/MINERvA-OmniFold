#!/bin/bash
#SBATCH -J ibucovf_remove
#SBATCH -A m3246
#SBATCH -q xfer
#SBATCH -C cron
#SBATCH -t 24:00:00
#SBATCH --mem=4G
#SBATCH --licenses=scratch,cfs
#SBATCH --no-requeue
#SBATCH --export=NONE
#SBATCH -o /pscratch/sd/j/josephrb/ibucovf-removal-r1/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/ibucovf-removal-r1/job-%j.err
set -u
export PATH=/usr/bin:/bin
test -d /pscratch/sd/j/josephrb/ibucovf-removal-r1 && test ! -L /pscratch/sd/j/josephrb/ibucovf-removal-r1 || exit 3
cd /pscratch/sd/j/josephrb/ibucovf-removal-r1 || exit 3
printf '%s  %s\n%s  %s\n%s  %s\n%s  %s\n' 679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245 ibucovf_remove_job.py 8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7 removal-config.json 2039fb9791a7de84bbb64f9287ee7812ba5f5f4b32950864e82f7bce2ab2d152 removal-list.tsv 3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec summary.json | sha256sum -c --strict --quiet || exit 3
/usr/bin/python3 -V
env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B /pscratch/sd/j/josephrb/ibucovf-removal-r1/ibucovf_remove_job.py /pscratch/sd/j/josephrb/ibucovf-removal-r1/removal-config.json /pscratch/sd/j/josephrb/ibucovf-removal-r1/removal-list.tsv /pscratch/sd/j/josephrb/ibucovf-removal-r1/summary.json /pscratch/sd/j/josephrb/ibucovf-removal-r1/out
rc=$?
echo "JOB-RC $rc"
# 0 (every item COMPLETE) and 8 (some item INCOMPLETE or STOPPED, its log complete) both end the job COMPLETED 0:0,
# so the fetch saves the log either way; any other code fails the job
[ "$rc" = 0 ] || [ "$rc" = 8 ]
