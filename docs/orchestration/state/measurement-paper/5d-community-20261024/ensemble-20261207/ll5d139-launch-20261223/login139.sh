#!/bin/bash
# LL5D-139's login step, sent on stdin by connect139.sh. One call submits one kind of job:
#   step   <M> calib|vicheck|gate-g18|gate-ar23 [<calibration PATH:SHA:NPZSHA>]    one CPU node, in a new folder
#   debug  <M> <table sha>                                                         one debug GPU node, in a new debug folder
#   pilot  <M> <table sha> <debug folder>:<sha of debug/launch-run.json>           the census job, then 3 tasks, in a new folder
#   main   <M> <table sha> <debug folder>:<sha> <pilot folder>                     the census job, then 265 tasks, in a new folder
#   repeat <M> <table sha> <main folder> [jobs=K,...]                              68 repeat jobs, each excluding its originals' nodes
#   redo   <M> <table sha> <main folder> tasks=K,...                               tasks that did not finish: old folders moved to set-aside/
#   redo   <M> <table sha> <main folder> jobs=K,...                                the same for repeat jobs
# Order: arguments; no unended job of this test or of cov2d; balance and quota; the deploy (sparse, at M and at the producer M'); the table, made there
# and compared with the sha256 in the GO; the earlier records (login139.py); then sbatch, every job HELD, read back, and released together.
# From the first sbatch on, any way out but the last line cancels what this call submitted. It deletes no file.
P=/pscratch/sd/j/josephrb
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223
OLD=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209
C=nd-unfolding/ensemble/ll5d139
J=ll5d139
CONC=64
EXC=' ExcNodeList=[a-z]'
umask 077
MODE=$1; M=$2; JOBS=(); DONE=
cancel() {
  trap '' PIPE TERM INT HUP
  [ -z "$DONE" ] && [ "${#JOBS[@]}" -gt 0 ] || return 0
  if timeout 60 scancel "${JOBS[@]}"; then echo "cancelled ${JOBS[*]}"; else echo "CANCEL FAILED ${JOBS[*]}: tell cov2d and the director"; fi
  JOBS=()
}
stop() { cancel; echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
trap cancel EXIT
new='[0-9]{8}T[0-9]{6}Z'; list='(0|[1-9][0-9]{0,2})(,(0|[1-9][0-9]{0,2})){0,67}'
ok=
case "$MODE" in
  step)   [[ $3 =~ ^(calib|vicheck)$ && $# -eq 3 ]] && ok=1; [[ $3 =~ ^gate-(g18|ar23)$ && $# -eq 4 && $4 =~ ^$P/[A-Za-z0-9_./-]+:[0-9a-f]{64}:[0-9a-f]{64}$ ]] && ok=1 ;;
  debug)  [ "$#" -eq 3 ] && ok=1 ;;
  pilot)  [ "$#" -eq 4 ] && [[ $4 =~ ^ensemble-debug-$J-$new:[0-9a-f]{64}$ ]] && ok=1 ;;
  main)   [ "$#" -eq 5 ] && [[ $4 =~ ^ensemble-debug-$J-$new:[0-9a-f]{64}$ && $5 =~ ^$J-pilot-$new$ ]] && ok=1 ;;
  repeat) [[ $4 =~ ^$J-main-$new$ ]] && { [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [[ $5 =~ ^jobs=$list$ ]]; }; } && ok=1 ;;
  redo)   [ "$#" -eq 5 ] && [[ $4 =~ ^$J-main-$new$ && $5 =~ ^(jobs|tasks)=$list$ ]] && ok=1 ;;
esac
[ -n "$ok" ] && [[ $M =~ ^[0-9a-f]{40}$ ]] && { [ "$MODE" = step ] || [[ $3 =~ ^[0-9a-f]{64}$ ]]; } || { echo "STOP usage: see the top of login139.sh"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the login environment"
for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;; esac; done
# each mode's largest node-hours (jobs x time limit), scratch and new files
ACC=m3246_g; NEED_KIB=5242880; NEED_INODES=8000
case "$MODE" in
  step)   ACC=m3246; TL=31:00:00; NODE_H=31
          [ "$3" = calib ] && { TL=05:00:00; NODE_H=5; }; [ "$3" = vicheck ] && { TL=01:00:00; NODE_H=1; } ;;
  debug)  TL=00:30:00; NODE_H=0.5 ;;
  pilot)  TL=00:45:00; NODE_H=2.75 ;;
  main)   TL=00:45:00; NODE_H=199.25; NEED_KIB=12582912; NEED_INODES=25000 ;;
  repeat) TL=00:45:00; NODE_H=51 ;;
  redo)   TL=00:45:00; n=${5//[^,]/}; NODE_H=$(awk -v n="${#n}" 'BEGIN{print 0.75 * (n + 1)}') ;;
esac
TS=$(date -u +%Y%m%dT%H%M%SZ)
case "$MODE" in
  step) PW=$P/$J-$3-$TS ;; debug) PW=$P/ensemble-debug-$J-$TS ;; pilot|main) PW=$P/$J-$MODE-$TS ;; *) PW=$P/$4; [ -d "$PW" ] && [ ! -L "$PW" ] || stop "no $PW" ;;
esac
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW node_h_at_most=$NODE_H"
sq=$(squeue --all --me -h -o '%i %j %T') || stop "squeue failed"
echo "squeue: [$(tr '\n' ';' <<< "$sq")]"
awk -v j="$J" 'index($2, j) == 1 {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v a="$ACC" -v n="$NODE_H" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "quota: $q"
awk -v k="$NEED_KIB" -v n="$NEED_INODES" 'NR == 1 && NF >= 8 {gsub(/\*/, ""); ok = ($2 ~ /^[0-9]+$/ && $6 ~ /^[0-9]+$/ && $3 > 0 && $7 > 0 && $3 - $2 >= k && 10 * ($6 + n) <= 9 * $7)} END {exit !ok}' <<< "$q" \
  || stop "pscratch: under $NEED_KIB KiB free, or $NEED_INODES more files pass 90% of the file quota, or the quota is unreadable"
W=$PW/deploy/wrapper; PROD=$PW/deploy/producer-$PRODUCER
if [ "$MODE" = repeat ] || [ "$MODE" = redo ]; then
  exec > >(trap '' TERM; exec tee -a "$PW/logs/login-$MODE-$TS.log") 2>&1
else
  mkdir "$PW" && mkdir "$PW/logs" || stop "could not make $PW"
  exec > >(trap '' TERM; exec tee -a "$PW/logs/login-$MODE-$TS.log") 2>&1
  echo "M=$M mode=$MODE PW=$PW"
  [ "$MODE" != debug ] || printf '{"schema": "ensemble-debug-pw/1", "package": "ll5d139", "M": "%s"}\n' "$M" > "$PW/ENS-DEBUG-PW.json" || stop "the debug marker"
  git clone --quiet --filter=blob:none --no-checkout "$URL" "$W" || stop "clone"
  { git -C "$W" show "$M:$OLD/sparse-paths.txt" | grep -v '^#' && git -C "$W" show "$M:$OLD/sparse-required.txt" | grep -v '^#' | sed 's#^#/#' && \
    git -C "$W" show "$M:$OLD/sparse-wrapper.txt" | grep -v '^#' | sed 's#^#/#' && git -C "$W" show "$M:$HERE/sparse139.txt" | grep -v '^#' | sed 's#^#/#'; } \
    > "$PW/sparse-set.txt" || stop "the sparse set at M"
  git -C "$W" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" && git -C "$W" checkout --quiet --detach "$M" || stop "checkout $M"
  git -C "$W" worktree add --quiet --no-checkout --detach "$PROD" "$PRODUCER" && git -C "$PROD" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" \
    && git -C "$PROD" reset --quiet --hard "$PRODUCER" || stop "the producer checkout"
fi
for d in "$W $M" "$PROD $PRODUCER"; do
  h=$(git -C "${d% *}" rev-parse HEAD) && st=$(git -C "${d% *}" status --porcelain) || stop "git in ${d% *}"
  echo "${d% *} head=$h porcelain=[$st]"; [ "$h" = "${d#* }" ] && [ -z "$st" ] || stop "${d% *} is not clean at ${d#* }"
done
TABLE=-
if [ "$MODE" != step ]; then
  if [ ! -d "$PW/tables" ]; then
    (cd "$W" && "$PYL" -I -B "$C/table139.py" --producer-repo "$PROD" --out "$PW/tables") || stop "the table"
  fi
  s=$(sha256sum "$PW/tables/table139.json") && [ "${s%% *}" = "$3" ] || stop "the table is ${s%% *}, not the GO's $3"
  TABLE=$PW/tables/table139.json:$3
  L=("$PYL" -I -B "$W/$C/login139.py")
fi
if [ "$MODE" = pilot ] || [ "$MODE" = main ]; then
  "${L[@]}" debug-ok --table "$TABLE" --head "$M" --receipt "$P/${4%:*}/debug/launch-run.json:${4##*:}" || stop "the debug run"
fi
[ "$MODE" != main ] || "${L[@]}" pilot-ok --table "$TABLE" --pw "$P/$5" || stop "the pilot"
JOB=$PW/job139-$TS-$$.sh
git -C "$W" show "$M:$HERE/job139.sh" > "$JOB" && chmod 0500 "$JOB" || stop "the job script"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue --kill-on-invalid-dep=yes --licenses=scratch --hold)
[ "$MODE" != step ] || SB=(-A m3246 -C cpu -N 1 --exclusive --no-requeue --kill-on-invalid-dep=yes --licenses=scratch --hold)
submit() {   # submit <name> <qos> <time limit> <indices of an array, or -> <more sbatch options, or -> <job script arguments>: sets ID
  local name=$1 qos=$2 tl=$3 arr=$4 more=$5 kv o=(); shift 5
  [ "$arr" = - ] || o+=(--array="$arr%$CONC"); [ "$more" = - ] || o+=("$more")
  ID=$(sbatch --parsable "${SB[@]}" -q "$qos" -t "$tl" -J "$name" -o "$PW/logs/%x_%A_%a.out" "${o[@]}" "$JOB" "$PW" "$M" "$@") || stop "sbatch $name"
  ID=${ID%%;*}
  [[ $ID =~ ^[0-9]+$ ]] || { timeout 20 scancel -u josephrb -n "$name"; stop "sbatch $name printed [$ID]"; }
  JOBS+=("$ID"); echo "$ID $name" >> "$PW/jobs.txt" || stop "jobs.txt"
  kv=" $(scontrol show job "$ID" | tr '\n' ' ') " || stop "scontrol show $ID"
  for w in "JobName=$name" "Account=${SB[1]}" "TimeLimit=$tl" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $ID does not show $w"; done
  [[ $kv == *" QOS=$qos "* || $kv == *" QOS=gpu_$qos "* ]] || stop "job $ID is not in $qos"
  if [[ $more == --exclude=* ]]; then [[ $kv =~ $EXC ]] || stop "job $ID shows no excluded node"; fi
  echo "job $ID $name $qos $tl array=$arr $more"
}
case "$MODE" in
  step)  submit "${J}_$3" regular "$TL" - - step 0 - "$3" ${4:+"$4"} ;;
  debug) submit "${J}_debug" debug "$TL" - - debug 0 "$TABLE" ;;
  pilot|main)
    n=2; [ "$MODE" = pilot ] || n=264
    submit "${J}_first" regular 00:30:00 - - first 0 "$TABLE"
    submit "${J}_$MODE" regular "$TL" "0-$n" "--dependency=afterok:$ID" "$MODE" array "$TABLE" ;;
  redo)
    "${L[@]}" set-aside --table "$TABLE" --pw "$PW" "--${5%%=*}" "${5#*=}" || stop "set-aside" ;;&
  redo) if [ "${5%%=*}" = tasks ]; then submit "${J}_main" regular "$TL" "${5#*=}" - main array "$TABLE"; fi ;;&
  repeat|redo)
    if [ "$MODE" = repeat ] || [ "${5%%=*}" = jobs ]; then
      rows=$("${L[@]}" nodes --table "$TABLE" --pw "$PW" ${5:+--jobs "${5#*=}"}) && [ -n "$rows" ] || stop "the repeats' nodes"
      while IFS=$'\t' read -r k ns; do submit "${J}_repeat" regular "$TL" - "--exclude=$ns" repeat "$k" "$TABLE" < /dev/null; done <<< "$rows"
    fi ;;
esac
scontrol release "${JOBS[@]}" || stop "release"
echo "SUBMITTED mode=$MODE jobs=${JOBS[*]} PW=$PW"
DONE=1
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
