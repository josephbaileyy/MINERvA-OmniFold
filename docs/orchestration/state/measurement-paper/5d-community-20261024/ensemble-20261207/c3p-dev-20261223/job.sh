#!/bin/bash
# C3P's development runs K1 (c3p-dev-20261223): job.sh <ROOT> <stage>, on exclusive GPU nodes in CPU mode, m3246_g.
#   smoke   the six rows of queue/smoke.tsv on one node, one lane each: exit code, peak memory, time and overlap test of each class
#   main    every row of queue/queue.tsv that has no result yet; redo1 to redo9: the same again, for rows that time or memory cut off
# Every row goes through `smooth_rest.py --candidate C3P dev run-row`. A lane takes the next free row by making its folder, so no row starts twice in a stage.
# Two minutes before the time limit the rows still running are ended, so that the records are always written.
# A row has a result if it ended with 0 and its product is there, or if it recorded a max_iter refusal. Anything else: STOP, no new row.
# No number of a result is printed or put in a record: until K1 is complete only exit code, peak, time, refusal and overlap test are read.
umask 077; ulimit -c 0
ROOT=$1; STAGE=$2; WHAT=${3:-job}
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
ENV_WANT="python 3.11.14 numpy 1.26.4 scipy 1.16.3 lightgbm 4.6.0"      # scipy: the version the freeze gate ran with
THREADS=32
[[ $ROOT =~ ^/pscratch/sd/j/josephrb/c3pdev-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$ROOT" ] && [[ $STAGE =~ ^(smoke|main|redo[1-9])$ ]] || { echo "STOP usage [$*]"; exit 2; }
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
    /usr/bin/time -v -o "$r/time" python3 -B nd-unfolding/smooth_rest.py --candidate C3P dev run-row --queue "$ROOT/queue/queue.tsv:$QUEUE_SHA" --row "$id" > "$r/stdout" 2> "$r/stderr" < /dev/null
    rc=$?; date +%s > "$r/end"; echo "$rc" > "$r/rc"
    { [ "$rc" -eq 0 ] && [ -f "$out" ]; } || { [ "$rc" -eq 1 ] && [ -f "$out.refused.json" ]; } || [ "$(date +%s)" -ge "$CUT" ] \
      || echo "row $id ended with $rc and no result" >> "$S/STOP"
  done < "$S/todo.tsv"
  exit 0
fi
if [ "$WHAT" = node ]; then for _ in $(seq "$LANES"); do bash "$ROOT/job.sh" "$ROOT" "$STAGE" lane & done; wait; exit 0; fi

LANES=$4; NODES=$5; RESERVE=$6   # rows at once on a node, nodes, and for each class (records.py ORDER) the seconds before the limit after which none of its rows starts
[ "$WHAT" = job ] && [[ $LANES =~ ^[1-8]$ ]] && [[ $NODES =~ ^[1-9][0-9]?$ ]] && [[ $RESERVE =~ ^[1-9][0-9]*(,[1-9][0-9]*){5}$ ]] || { echo "STOP usage [$*]"; exit 2; }
export HOME=/global/homes/j/josephrb
NCPU=$(cpus)
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} stage=$STAGE lanes=$LANES nodes=$NODES cpus=$NCPU start=$(date -u +%FT%TZ)"
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || { echo "STOP not in a Slurm job"; exit 2; }
end=$(squeue -h -j "$SLURM_JOB_ID" -o %e) && end=$(date -d "$end" +%s) && [[ $end =~ ^[0-9]+$ ]] || { echo "STOP no end time from Slurm"; exit 2; }
cd "$ROOT" && mkdir "$S" "$S/rows" "$S/tmp" || { echo "STOP mkdir $S: a stage runs once"; exit 2; }
date +%s > "$S/began"
sha256sum -c --quiet --strict sent.sha256 || { echo "STOP a sent file changed"; exit 2; }
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "STOP conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TMPDIR=$S/tmp OMP_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || { echo "STOP python3 is not $ENVP's"; exit 2; }
env=$(python3 -I -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "scipy", scipy.__version__, "lightgbm", lightgbm.__version__)') \
  || { echo "STOP numpy, scipy or lightgbm does not import"; exit 2; }
echo "$env"; [ "$env" = "$ENV_WANT" ] || { echo "STOP the environment is not $ENV_WANT"; exit 2; }
( cd repo/nd-unfolding && python3 -B -c 'import s5n_pseudo; s5n_pseudo.load_u2d()' ) > /dev/null || { echo "STOP B0's refinement does not load (it needs ROOT)"; exit 2; }
if [ "$STAGE" = smoke ]; then   # the five configurations again, from the staged inputs; the sent ones are used, never these
  IFS=$'\t' read -r -a m < manifests.args
  ( cd repo && python3 -B nd-unfolding/smooth_rest.py --candidate C3P dev manifests "${m[@]//@ROOT@/$ROOT}" --out "$S/again" ) > /dev/null || { echo "STOP the configurations could not be made again"; exit 2; }
  ( cd "$S/again" && sha256sum -c --quiet --strict "$ROOT/C3P-CONFIGS.sha256" ) || { echo "STOP a configuration made here differs from the sent one: to the director"; exit 2; }
  echo "CONFIGURATIONS the same, bit for bit"
fi
python3 -I -B records.py todo "$ROOT" "$STAGE" "$RESERVE" || { echo "STOP no list of rows"; exit 2; }
QUEUE_SHA=$(sha256sum < queue/queue.tsv); QUEUE_SHA=${QUEUE_SHA%% *}; END=$end; CUT=$((end - 120)); left=$((CUT - $(date +%s)))
export QUEUE_SHA END CUT LANES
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
echo "C3P-DEV $STAGE rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
