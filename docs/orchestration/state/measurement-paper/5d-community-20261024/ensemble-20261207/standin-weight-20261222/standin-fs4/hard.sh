#!/bin/bash
# the harder case: 12 seeds of one scenario, 2 at a time, on two CPU threads ($1), idle class, nice 19, hard stop 40 min; START/END rows in mutant-slots.txt
S=/tmp/claude-1000/s/721481938215/scratchpad/standin; L=/home/agent/director-tools/hub/mutant-slots.txt; O=/home/agent/director-tools/hub/v2-completeness-20261222/standin-fs4/out-hard; N=100000; CPUS=${1:?two CPU threads, e.g. 6,7}
[ "$(df -B1 --output=avail / | tail -1)" -ge 28000000000 ] || { echo "disk under 28e9"; exit 3; }
mkdir -p $O; export S O N; printf 'START\tfs4-readout\tsynthetic unfolding, the harder case, 12 runs, 2 at a time, CPU threads '$CPUS' only, idle class, hard stop 40 min, pid %s. START %s\n' $$ "$(date -u +%FT%TZ)" >> $L
export R=/home/agent/wt-fs4-ptruth T=/Users/josephbailey/fs4-data/ptruth/ptruth-20261222T092229Z/s.out
export C=$(ls $R/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/cmodel139-20261222/receipts/*/s.out.txt)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=$S/lib PYTHONDONTWRITEBYTECODE=1
printf '%s\n' hard:1 hard:2 hard:3 hard:4 hard:5 hard:6 hard:7 hard:8 hard:9 hard:10 hard:11 hard:12 | timeout -k 10 2400 taskset -c $CPUS chrt -i 0 nice -n 19 xargs -P2 -I{} bash -c 'j={}; /Users/josephbailey/miniconda3/bin/python3 /home/agent/director-tools/hub/v2-completeness-20261222/standin-fs4/toy.py $T - $R ${j%:*} ${j#*:} $N > $O/${j%:*}-${j#*:}.txt 2> $O/${j%:*}-${j#*:}.err.txt'
rc=$?; printf 'END\tfs4-readout\tsynthetic unfolding, the harder case, rc %s. END %s\n' $rc "$(date -u +%FT%TZ)" >> $L; echo "rc=$rc"; grep -l leftover16 $O/*.txt | wc -l
