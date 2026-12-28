#!/bin/bash
# The interaction types of the simulated signal in the sixteen regions: one small job in the shared queue, sent by submit_remote.sh.
#   job.sh <run folder> <sha256 of code/SHA256SUMS>
# It reads the permanent copies of the twelve S1 files and of version 2's central event table, holds each to its sha256, and writes one table into its run folder. It leaves
# run/DONE or run/STOP; without either it was cut short.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
COPY=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209
S1=$COPY/permanent-mp2-s1-20261228/measurement-paper/phase1/mp2/s1
TABLE=$COPY/permanent139-2to5-20261226/ensemble-refree-leg-20261211/main/table/of_inputs_5d_v2.table.npz
TABLE_SHA=a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e
PW=$1; SUMS=$2
umask 077
C=$PW/code; R=$PW/run
end() { echo "$2" >> "$R/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
[ "$#" -eq 2 ] && [ -d "$R" ] && [ -d "$C" ] || { echo "STOP usage, or no run folder"; exit 2; }
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || end STOP "not inside a job"
trap 'end STOP "signal"' TERM INT
s=$(sha256sum < "$C/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$C" && sha256sum -c --quiet --strict SHA256SUMS) || end STOP "a file of the package differs"
unset "${!PYTHON@}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONUNBUFFERED=1
echo "host=$(hostname) job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
[ -d "$S1" ] && [ -f "$TABLE" ] || end STOP "a permanent copy isn't there"
"$PY" -s -B "$C/int_types.py" "$S1" "$C/s1.sha256" "$TABLE" "$TABLE_SHA" "$C/regions.npz" "$R/types.json" > "$R/types.log" 2>&1
rc=$?
[ "$rc" -eq 0 ] && [[ $(tail -n 1 "$R/types.log") == "DONE "* ]] || end STOP "int_types.py, rc=$rc: $(tail -n 1 "$R/types.log")"
end DONE "job=$SLURM_JOB_ID"
