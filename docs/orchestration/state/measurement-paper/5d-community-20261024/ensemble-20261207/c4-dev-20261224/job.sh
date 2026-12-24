#!/bin/bash
# C4's development runs K1 (c4-dev-20261224): job.sh <ROOT> <stage>, on exclusive GPU nodes in CPU mode, m3246_g.
#   smoke   the four rows of queue/smoke.tsv on one node, one lane each: exit code, peak memory, time and overlap test of each class
#   main    every row of queue/queue.tsv that has no result yet; redo1 to redo9: the same again, for rows that time or memory cut off
# Every row goes through `smooth_rest.py --candidate C4 dev run-row`. A lane takes the next free row by making its folder, so no row starts twice in a stage.
# Two minutes before the time limit the rows still running are ended, so that the records are always written.
# A row has a result if it ended with 0 and its product is there, for a network with its loss file, or if it recorded a refusal for a non-finite loss.
# Anything else: STOP, no new row. No number of a result and no loss is printed or put in a record: until K1 is complete only exit code, peak, time
# and refusal are read. Only the networks' rows see the torch folder; B0's run as in C2's and C3P's jobs.
umask 077; ulimit -c 0
ROOT=$1; STAGE=$2; WHAT=${3:-job}
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3 lightgbm 4.6.0"      # scipy: the version the freeze gate ran with
TORCH=/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311
TORCH_WANT="torch 2.16.0+cpu sympy 1.14.0 mpmath 1.3.0"
TORCH_LIST=75e17777f8d19b263b2b4644b849cdd00d9c098fda09d0e5e8499b4b5eaa5f45      # of FILES.sha256, the list of the 4,585 installed files
THREADS=32
[[ $ROOT =~ ^/pscratch/sd/j/josephrb/c4dev-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$ROOT" ] && [[ $STAGE =~ ^(smoke|main|redo[1-9])$ ]] || { echo "STOP usage [$*]"; exit 2; }
S=$ROOT/$STAGE
cpus() { env -u OMP_NUM_THREADS -u OMP_THREAD_LIMIT nproc; }     # nproc answers OMP_NUM_THREADS if that is set

if [ "$WHAT" = lane ]; then     # one lane: rows until none is free, the time is up, or something stopped
  n=$(cpus); [ "$n" -ge "$THREADS" ] || { echo "a lane on $(hostname) may use $n CPUs, not $THREADS" >> "$S/STOP"; exit 0; }
  cd "$ROOT/repo" || exit 2
  while IFS=$'\t' read -r id out spare; do
    [ ! -e "$S/STOP" ] || exit 0
    r=$S/rows/$id
    [ ! -e "$r" ] || continue
    [ "$(date +%s)" -le $((END - spare)) ] || continue     # too late for a row of this class; a shorter one may still fit, the rest goes to a redo
    mkdir "$r" 2> /dev/null || continue
    echo "$(hostname) $n" > "$r/cpus"; date +%s > "$r/start"
    net=(env "PYTHONPATH=$TORCH" ${DYNAMIC:+"MKL_DYNAMIC=$DYNAMIC"}); [[ $id != B0_* ]] || net=()
    "${net[@]}" /usr/bin/time -v -o "$r/time" python3 -B nd-unfolding/smooth_rest.py --candidate C4 dev run-row --queue "$ROOT/queue/queue.tsv:$QUEUE_SHA" --row "$id" > "$r/stdout" 2> "$r/stderr" < /dev/null
    rc=$?; date +%s > "$r/end"; echo "$rc" > "$r/rc"
    { [ "$rc" -eq 0 ] && [ -f "$out" ]; } || { [ "$rc" -eq 1 ] && [ -f "$out.refused.json" ]; } || [ "$(date +%s)" -ge "$CUT" ] \
      || echo "row $id ended with $rc and no result" >> "$S/STOP"
  done < "$S/todo.tsv"
  exit 0
fi
if [ "$WHAT" = node ]; then for _ in $(seq "$LANES"); do bash "$ROOT/job.sh" "$ROOT" "$STAGE" lane & done; wait; exit 0; fi

LANES=$4; NODES=$5; RESERVE=$6   # rows at once on a node, nodes, and for each class (records.py ORDER) the seconds before the limit after which none of its rows starts
[ "$WHAT" = job ] && [[ $LANES =~ ^[1-8]$ ]] && [[ $NODES =~ ^[1-9][0-9]?$ ]] && [[ $RESERVE =~ ^[1-9][0-9]*(,[1-9][0-9]*){6}$ ]] || { echo "STOP usage [$*]"; exit 2; }
export HOME=/global/homes/j/josephrb
NCPU=$(cpus)
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} stage=$STAGE lanes=$LANES nodes=$NODES cpus=$NCPU start=$(date -u +%FT%TZ)"
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || { echo "STOP not in a Slurm job"; exit 2; }
end=$(squeue -h -j "$SLURM_JOB_ID" -o %e) && end=$(date -d "$end" +%s) && [[ $end =~ ^[0-9]+$ ]] || { echo "STOP no end time from Slurm"; exit 2; }
cd "$ROOT" && mkdir "$S" "$S/rows" "$S/tmp" || { echo "STOP mkdir $S: a stage runs once"; exit 2; }
date +%s > "$S/began"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE MKL_DYNAMIC OMP_DYNAMIC KMP_AFFINITY GOMP_CPU_AFFINITY OMP_PROC_BIND OMP_PLACES
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$S/tmp OMP_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, scipy or lightgbm does not import"; exit 2; }
echo "$env"; [ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }
( cd repo/nd-unfolding && python3 -B -c 'import s5n_pseudo; s5n_pseudo.load_u2d()' ) > /dev/null || { echo "STOP B0's refinement does not load (it needs ROOT)"; exit 2; }
[ -d "$TORCH" ] && [ ! -L "$TORCH" ] || { echo "STOP no $TORCH: torch is not installed"; exit 2; }
odd=$(find "$TORCH" ! -type f ! -type d) && [ -z "$odd" ] || { echo "STOP the torch folder holds something that is neither a file nor a folder"; exit 2; }     # the list sees files only
list=$(set -o pipefail; cd "$TORCH" && find . -type f -printf '%P\0' | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum) || { echo "STOP the torch folder can't be read"; exit 2; }
[ "${list%% *}" = "$TORCH_LIST" ] || { echo "STOP the torch folder is not the installed one"; exit 2; }
have=$(PYTHONPATH=$TORCH python3 -c 'import torch; from importlib.metadata import version as v; print("torch", torch.__version__, "sympy", v("sympy"), "mpmath", v("mpmath"))') || { echo "STOP torch does not import"; exit 2; }
echo "$have"; [ "$have" = "$TORCH_WANT" ] || { echo "STOP the torch folder does not have $TORCH_WANT"; exit 2; }
threads() { env "PYTHONPATH=$TORCH" "$@" python3 -c 'import torch; print(torch.get_num_threads())'; }
DYNAMIC=; n=$(threads); echo "torch.get_num_threads() = $n without MKL_DYNAMIC"       # ruling C4-THREADS-1222; at NERSC it was 32 in the timing fit
if [ "$n" != "$THREADS" ]; then
  DYNAMIC=FALSE; n=$(threads MKL_DYNAMIC=FALSE); echo "torch.get_num_threads() = $n with MKL_DYNAMIC=FALSE"
  [ "$n" = "$THREADS" ] || { echo "STOP torch uses $n threads, not $THREADS: to the director"; exit 2; }
fi
echo "$env $have threads $n MKL_DYNAMIC ${DYNAMIC:-not set}; sha256 of the torch folder's list of files ${list%% *}" > "$S/software"
if [ "$STAGE" = smoke ]; then   # the six configurations again, from the staged inputs; the sent ones are used, never these
  IFS=$'\t' read -r -a m < manifests.args
  ( cd repo && python3 -B nd-unfolding/smooth_rest.py --candidate C4 dev manifests "${m[@]//@ROOT@/$ROOT}" --out "$S/again" ) > /dev/null || { echo "STOP the configurations could not be made again"; exit 2; }
  ( cd "$S/again" && sha256sum -c --quiet --strict "$ROOT/C4-CONFIGS.sha256" ) || { echo "STOP a configuration made here differs from the sent one: to the director"; exit 2; }
  echo "CONFIGURATIONS the same, bit for bit"
fi
python3 -I -B records.py todo "$ROOT" "$STAGE" "$RESERVE" || { echo "STOP no list of rows"; exit 2; }
QUEUE_SHA=$(sha256sum < queue/queue.tsv); QUEUE_SHA=${QUEUE_SHA%% *}; END=$end; CUT=$((end - 120)); left=$((CUT - $(date +%s)))
export QUEUE_SHA END CUT LANES DYNAMIC
[ "$left" -gt 0 ] || { echo "STOP no time left"; exit 2; }
hosts=($(scontrol show hostnames "$SLURM_JOB_NODELIST")); [ "${#hosts[@]}" -eq "$NODES" ] || { echo "STOP ${#hosts[@]} hosts, not $NODES"; exit 2; }
[ -s "$S/todo.tsv" ] || hosts=()          # every row has a result already: only the list is missing
for h in "${hosts[@]}"; do
  { timeout -k 60 "$left" srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --gres=none --nodelist="$h" bash "$ROOT/job.sh" "$ROOT" "$STAGE" node; rc=$?
    [ "$rc" -eq 0 ] || [ "$(date +%s)" -ge "$CUT" ] || echo "the step on $h failed with $rc" >> "$S/STOP"; } &
done; wait
echo "rows ended $(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || echo "a sent file changed during the job" >> "$S/STOP"
python3 -I -B records.py end "$ROOT" "$STAGE" "$NODES"; rc=$?
echo "C4-DEV $STAGE rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
