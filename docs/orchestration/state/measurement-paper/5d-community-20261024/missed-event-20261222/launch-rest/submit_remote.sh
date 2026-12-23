#!/bin/bash
# The missed-event test at 139.57 MeV, after its first run: the login step for the main job (81 unfolds) or Part B (no unfold), sent on stdin
# as `bash -s submit <PW name> <main|partb>`. It works in the first run's folder PW and its clone; it makes no clone and no new folder.
# In order, all before the first write: the queue against the fence, cov2d's jobs, the m5425 balance and the scratch room; the first run's
# folder, clone, lists and records, and that its own submit got past the two test files; for the main job, that the dry job ended well. Then the job's own Python; ONE held job (one CPU node),
# read back, then released. Any failure from sbatch on cancels that job, by name if sbatch gave no number. Nothing is deleted. No input or
# product is opened here. Derived from launch/submit_head.sh and launch/submit_tail.sh.
P=/pscratch/sd/j/josephrb
C=703c9f778904a23216364220fce3546fd636316c         # the clone's commit, as in the first run
CODE_SHA=f7acfae67b22e375e19213e4637a3ad668e13f9acc9c5dea357cd4417864ffba   # launch/code.sha256, which the first run left in PW
FENCE_SHA=e87389df58075c77fac882dcbb48d3b25cceae03e200cb3358130a7a5fc0fe01  # launch/fence.txt, likewise: the job reads it in PW/run
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
ENV_WANT="python 3.11.14 numpy 1.26.4 lightgbm 4.6.0"
ACC=m5425
NEED_KIB=8388608; NEED_INODES=700                  # room for main and Part B together, since both may be in the queue: 8 GiB and 700 files
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch: 18.4 TiB and 9,200,000 files, this run included
FENCE="cov2d small139 purity139"                   # fence.txt's names
umask 077
[ "$#" -eq 3 ] && [ "$1" = submit ] && [[ $2 =~ ^met139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: submit <PW name> <main|partb>"; exit 2; }
case "$3" in   # this job's limit and node-hours; the job of this test that may be in the queue beside it
  main)  TL=03:00:00; NODE_H=3; BESIDE=met_partb ;;
  partb) TL=01:00:00; NODE_H=1; BESIDE=met_main ;;
  *) echo "STOP usage: submit <PW name> <main|partb>"; exit 2 ;;
esac
M=$3; J=met_$M; PW=$P/$2; W=$PW/code; OUT=$PW/run; JOB=; SENT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|GIT_*|PYTHON*|MET_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW job=$J"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names or with met_, except the one job that may run beside this
  local sq hit
  sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ';' <<< "$sq")]"
  hit=$(awk -v b="$BESIDE" 'NR == FNR { if ($1 != "") p[++n] = $1; next } $2 == b { next }
    { for (i = 1; i <= n; i++) if (index($2, p[i]) == 1) { print; break } }' <(printf '%s\n' $FENCE met_) - <<< "$sq") || stop "the fence check"
  [ -z "$hit" ] || stop "fenced jobs are queued or running: $(tr '\n' ';' <<< "$hit")"
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"
# The first run's folder, as it left it.
for x in "$PW" "$W" "$OUT" "$PW/logs" "$PW/tmp"; do [ -d "$x" ] && [ ! -L "$x" ] || stop "no folder $x"; done
old=$(compgen -G "$P/met139-*/job-$M.jobid"; compgen -G "$P/met139-*/run/log-$M")   # in any folder of this test, not only in this one
[ -z "$old" ] || stop "this job was submitted before: $(tr '\n' ' ' <<< "$old")"
[[ $(cat "$PW/job.jobid" 2>&1) =~ ^[0-9]+$ ]] || stop "no $PW/job.jobid: the first run's submit writes it only after both test files passed here"
is() { local s; s=$(sha256sum < "$1") && [ "${s%% *}" = "$2" ]; }
is "$PW/code.sha256" "$CODE_SHA" || stop "$PW/code.sha256 is not the first run's"
is "$OUT/fence.txt" "$FENCE_SHA" || stop "$OUT/fence.txt is not the first run's"
clean() {   # clean <when>: the clone is at C, holds exactly the pinned files, and nothing else was written into it
  local h st n
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain --ignored --untracked-files=all) || stop "could not read the clone"
  [ "$h" = "$C" ] && [ -z "$st" ] || stop "$1: the clone is not clean at $C: $st"
  ( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || stop "$1: a code file is not the pinned one"
  n=$(cd "$W" && find . -path ./.git -prune -o -type f -print | wc -l) && [ "$n" -eq "$(wc -l < "$PW/code.sha256")" ] || stop "$1: the clone holds [$n] files"
}
clean "before"
if [ "$M" = main ]; then   # sbatch_met.sh asks for the same again, before it writes
  [ -s "$OUT/log-dry/DONE" ] && [ ! -e "$OUT/log-dry/STOP" ] && [ ! -e "$OUT/log-dry/FAILED" ] && [ -s "$OUT/stage.json" ] || stop "the dry job did not end well"
  n=0; while IFS=$'\t' read -r t _; do case "$t" in ''|'#'*) continue ;; esac
    [ -s "$OUT/log-dry/$t.end" ] || stop "the dry job's task $t never ended"; n=$((n + 1)); done < "$OUT/queues/dry.tsv"
  [ "$n" -eq 8 ] && [ "$(grep -vc '^#' "$OUT/queues/main.tsv")" = 81 ] || stop "the queues are not 8 and 81 tasks"
else
  [ ! -e "$OUT/partb" ] || stop "$OUT/partb exists"
fi
export SCRATCH=$PW   # setup_salloc_env.sh sets TMPDIR to $SCRATCH/tmp, here and in the job (--export=ALL)
nopy() { echo "== the setup's log"; tail -n 100 "$PW/logs/env-$M-$1.log"; echo "== END"; stop "$2"; }
job_env() { source "$W/setup_salloc_env.sh" > "$PW/logs/env-$M-$1.log" 2>&1; [ "$(python3 -c 'import sys; print(sys.prefix)')" = "$ENVP" ]; }
env=$(job_env versions && python3 -c 'import sys, numpy, scipy, lightgbm; print("python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)') \
  || nopy versions "the job's Python is not $ENVP's, or lacks numpy, scipy or lightgbm"
echo "$env"
[ "$env" = "$ENV_WANT" ] || stop "the environment is not version 2's central's: $ENV_WANT"
lim=$( job_env limit && cd "$W" && python3 -B nd-unfolding/missed_event/met_probe.py limit "$M" ) && [ "0$lim" = "$TL" ] || nopy limit "met_probe.py's limit is [$lim], not $TL"
clean "before the submission"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/nd-unfolding/missed_event/sbatch_met.sh" "$M" "$W" "$C" "$OUT") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
( set -C; echo "$JOB" > "$PW/job-$M.jobid" ) || stop "job-$M.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular CPU node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
