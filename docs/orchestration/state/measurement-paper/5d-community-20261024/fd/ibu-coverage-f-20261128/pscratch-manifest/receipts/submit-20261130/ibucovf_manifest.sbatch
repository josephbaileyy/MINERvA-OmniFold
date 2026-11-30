#!/bin/bash
#SBATCH -J ibucovf_manifest
#SBATCH -A m3246
#SBATCH -q xfer
#SBATCH -C cron
#SBATCH -t 24:00:00
#SBATCH --mem=4G
#SBATCH --licenses=scratch,cfs
#SBATCH --no-requeue
#SBATCH --export=NONE
#SBATCH -o /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/job-%j.err
set -u
export PATH=/usr/bin:/bin
test -d /pscratch/sd/j/josephrb/ibucovf-manifest-20261130 && test ! -L /pscratch/sd/j/josephrb/ibucovf-manifest-20261130 || exit 3
cd /pscratch/sd/j/josephrb/ibucovf-manifest-20261130 || exit 3
printf '%s  %s\n%s  %s\n' ad368da50b336bfcf9c6764ade7d6f422e59f8b12ffc2c1b3b53ee85a8e05b3f ibucovf_manifest_job.py 56ccc8026757a1a09818e73f7b79a458ba16b5b05a3ba0423be20e002b59a4e0 config.json | sha256sum -c --strict --quiet || exit 3
/usr/bin/python3 -V
exec env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/ibucovf_manifest_job.py /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/config.json /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/out
