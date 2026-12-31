#!/bin/bash
# Test A at 139.57 MeV, one run: only with the reviewed files, at least 18 GB available, hard stop after 60 minutes
cd "$(dirname "$0")"; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
echo "2dccea4abf626b18b00fbb5ddfd993329567c010b5aabf483d23b75a496b30d4  b.py
127ba8d68f9130594b3bd0b87ee5f18ea8107c7a44d56f51b04d979391ec8e23  B-RULES.md" | sha256sum -c --quiet || exit 1
[ -e run-b-1.txt ] && { echo "it has run already"; exit 1; }
[ "$(awk '/MemAvailable/{print int($2/1e6)}' /proc/meminfo)" -ge 18 ] || { echo "less than 18 GB available"; exit 1; }
S=~/director-tools/hub/mutant-slots.txt
printf '%s\tSTART\tscience\ttest A at 139.57 MeV, 1 thread, nice 19, stop after 60 min\n' "$(date -u +%FT%TZ)" >> $S
/usr/bin/time -v timeout 3600 nice -n 19 ~/venv-parity/bin/python -I b.py --out b-1.json > run-b-1.txt 2> run-b-1.err; rc=$?
printf '%s\tEND\tscience\ttest A at 139.57 MeV, rc %s\n' "$(date -u +%FT%TZ)" $rc >> $S
echo "rc $rc"; grep -E "Elapsed|Maximum resident" run-b-1.err
