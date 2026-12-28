#!/bin/bash
# The copy of version 2's 62 input files, one xfer job: job.sh <run folder> first|repeat <sha256 of code/SHA256SUMS>, sent by submit_remote.sh.
# It checks the four files beside it against their sums and starts copy_inputs.py, which does all reading and writing outside the run folder.
# It leaves run/DONE or run/STOP; if both are missing after the job's end, the job was cut short. Nothing here starts it again.
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
SRC=/pscratch/sd/j/josephrb
DEST=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/inputs139-20261227
PW=$1; RUN=$2; SUMS=$3
umask 027
end() { echo "$2" > "$PW/run/$1"; echo "$1 $2"; echo "end=$(date -u +%FT%TZ)"; [ "$1" = DONE ] && exit 0; exit 2; }
echo "host=$(hostname) job=$SLURM_JOB_ID run=$RUN start=$(date -u +%FT%TZ)"
[ "$#" -eq 3 ] && [ -d "$PW/run" ] && [ -d "$PW/code" ] || { echo "STOP usage: <run folder> first|repeat <sha256>"; exit 2; }
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || end STOP "not inside a job"
s=$(sha256sum < "$PW/code/SHA256SUMS") && [ "${s%% *}" = "$SUMS" ] || end STOP "code/SHA256SUMS is not the submitted one"
(cd "$PW/code" && sha256sum -c --strict SHA256SUMS) || end STOP "a file of the package differs"
list=$(awk '$2 == "files.tsv" {print $1}' "$PW/code/SHA256SUMS")
unset "${!PYTHON@}"
"$PY" -I -B -S "$PW/code/copy_inputs.py" "$RUN" "$PW/code/files.tsv" "$list" "$SRC" "$DEST" "$PW/run" "$SLURM_JOB_ID" > "$PW/run/copy.log" 2> "$PW/run/copy.err"
rc=$?
last=$(tail -n 1 "$PW/run/copy.log")
[ "$rc" -eq 0 ] && [[ $last == "DONE files="* ]] && end DONE "job=$SLURM_JOB_ID ${last#DONE }"
end STOP "job=$SLURM_JOB_ID rc=$rc $last"
